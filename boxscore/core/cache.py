"""단기 TTL 기반 로컬 요청 절감 캐시 (영구 원문 적재 금지 정책 준수)."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from boxscore.core.constants import SHORT_CACHE_TTL_SECONDS


def get_cache_dir() -> Path:
    """운영체제별 사용자 캐시 디렉터리를 반환 (BOXSCORE_CACHE_DIR 환경변수로 재정의 가능)."""
    explicit = os.environ.get("BOXSCORE_CACHE_DIR", "").strip()
    if explicit:
        return Path(explicit).expanduser()

    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg_cache:
        return Path(xdg_cache).expanduser() / "boxscore"

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "boxscore" / "Cache"

    return Path.home() / ".cache" / "boxscore"


DB_PATH = get_cache_dir() / "mlb_cache.sqlite3"


class LocalCache:
    """중복 API 요청을 줄이기 위한 단기 TTL 로컬 캐시 (최대 24시간 보관 후 자동 만료)."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (get_cache_dir() / "mlb_cache.sqlite3")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._memory: dict[str, tuple[float, Any]] = {}
        self._init_db()

    def _init_db(self) -> None:
        now = time.time()
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS cache_entries (
                        cache_key TEXT PRIMARY KEY,
                        payload TEXT NOT NULL,
                        expires_at REAL NOT NULL
                    )
                    """
                )
                # 시작 시 만료된 단기 캐시 자동 정리
                conn.execute("DELETE FROM cache_entries WHERE expires_at <= ?", (now,))
                conn.commit()

    def get(self, key: str) -> Any | None:
        now = time.time()
        with self._lock:
            mem = self._memory.get(key)
            if mem is not None:
                expires_at, val = mem
                if expires_at > now:
                    return val
                self._memory.pop(key, None)

            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute(
                    "SELECT payload, expires_at FROM cache_entries WHERE cache_key = ?",
                    (key,),
                ).fetchone()
                if not row:
                    return None
                payload, expires_at = row
                if expires_at is None or expires_at <= now:
                    conn.execute("DELETE FROM cache_entries WHERE cache_key = ?", (key,))
                    conn.commit()
                    return None
                val = json.loads(payload)
                self._memory[key] = (expires_at, val)
                return val

    def set(self, key: str, value: Any, ttl_seconds: int = SHORT_CACHE_TTL_SECONDS) -> None:
        # 최대 24시간 상한 적용 (원문 영구 아카이빙 방지)
        bounded_ttl = min(max(int(ttl_seconds), 30), SHORT_CACHE_TTL_SECONDS)
        expires_at = time.time() + bounded_ttl
        serialized = json.dumps(value, ensure_ascii=False)
        with self._lock:
            self._memory[key] = (expires_at, value)
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO cache_entries (cache_key, payload, expires_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        payload = excluded.payload,
                        expires_at = excluded.expires_at
                    """,
                    (key, serialized, expires_at),
                )
                conn.commit()

    def delete_prefix(self, prefix: str) -> None:
        with self._lock:
            for k in [k for k in self._memory if k.startswith(prefix)]:
                self._memory.pop(k, None)
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM cache_entries WHERE cache_key LIKE ?", (f"{prefix}%",))
                conn.commit()

    def clear(self) -> int:
        """모든 로컬 캐시 항목 삭제 후 삭제 건수 반환."""
        with self._lock:
            self._memory.clear()
            with sqlite3.connect(self.db_path) as conn:
                cur = conn.execute("DELETE FROM cache_entries")
                deleted = cur.rowcount or 0
                conn.commit()
            return deleted

    def stats(self) -> dict[str, Any]:
        """현재 로컬 캐시 파일 경로 및 유효 항목 수 반환."""
        now = time.time()
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                total = conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
                active = conn.execute(
                    "SELECT COUNT(*) FROM cache_entries WHERE expires_at > ?",
                    (now,),
                ).fetchone()[0]
        size_bytes = self.db_path.stat().st_size if self.db_path.exists() else 0
        return {
            "path": str(self.db_path),
            "total_entries": total,
            "active_entries": active,
            "size_bytes": size_bytes,
            "max_ttl_seconds": SHORT_CACHE_TTL_SECONDS,
        }


cache = LocalCache()

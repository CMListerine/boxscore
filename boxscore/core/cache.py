"""단기 TTL 기반 로컬 요청 절감 캐시 (영구 원문 적재 금지 · 소유자 전용 권한 · 용량 상한 적용)."""

from __future__ import annotations

import json
import os
import sqlite3
import stat
import threading
import time
from pathlib import Path
from typing import Any

from boxscore.core.constants import SHORT_CACHE_TTL_SECONDS

MAX_MEMORY_ENTRIES = 128
MAX_DB_ENTRIES = 500


def get_cache_dir() -> Path:
    """운영체제별 사용자 캐시 디렉터리를 반환 (BOXSCORE_CACHE_DIR 환경변수로 재정의 가능)."""
    explicit = os.environ.get("BOXSCORE_CACHE_DIR", "").strip()
    if explicit:
        if "\x00" in explicit:
            raise ValueError("BOXSCORE_CACHE_DIR에 널 바이트를 포함할 수 없습니다.")
        return Path(explicit).expanduser()

    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg_cache:
        return Path(xdg_cache).expanduser() / "boxscore"

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            return Path(local_app_data) / "boxscore" / "Cache"

    return Path.home() / ".cache" / "boxscore"


def _ensure_secure_dir(path: Path) -> None:
    """심볼릭 링크 리다이렉션을 차단하고 디렉터리 권한을 0700(소유자 전용)으로 제한."""
    if path.is_symlink():
        raise PermissionError(f"심볼릭 링크 캐시 디렉터리는 허용되지 않습니다: {path}")
    path.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise PermissionError(f"심볼릭 링크 캐시 디렉터리는 허용되지 않습니다: {path}")
    if os.name != "nt":
        try:
            os.chmod(path, stat.S_IRWXU)  # 0o700
        except OSError:
            pass


def _ensure_secure_file(path: Path) -> None:
    """심볼릭 링크 DB 파일을 차단하고 파일 권한을 0600(소유자 읽기/쓰기 전용)으로 제한."""
    if path.is_symlink():
        raise PermissionError(f"심볼릭 링크 캐시 파일은 허용되지 않습니다: {path}")
    if path.exists() and os.name != "nt":
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0o600
        except OSError:
            pass


def _escape_like_prefix(prefix: str) -> str:
    return prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


DB_PATH = get_cache_dir() / "mlb_cache.sqlite3"


class LocalCache:
    """중복 API 요청을 줄이기 위한 단기 TTL 로컬 캐시 (최대 24시간 보관 · 항목 수 상한 적용)."""

    def __init__(
        self,
        db_path: Path | None = None,
        max_memory_entries: int = MAX_MEMORY_ENTRIES,
        max_db_entries: int = MAX_DB_ENTRIES,
    ) -> None:
        self.db_path = db_path or (get_cache_dir() / "mlb_cache.sqlite3")
        self.max_memory_entries = max(1, int(max_memory_entries))
        self.max_db_entries = max(1, int(max_db_entries))
        _ensure_secure_dir(self.db_path.parent)
        _ensure_secure_file(self.db_path)
        self._lock = threading.RLock()
        self._memory: dict[str, tuple[float, Any]] = {}
        self._init_db()

    def _init_db(self) -> None:
        now = time.time()
        with self._lock:
            _ensure_secure_file(self.db_path)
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
                self._trim_db_locked(conn)
                conn.commit()
            _ensure_secure_file(self.db_path)

    def _trim_memory_locked(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._memory.items() if exp <= now]
        for k in expired:
            self._memory.pop(k, None)
        overflow = len(self._memory) - self.max_memory_entries
        if overflow > 0:
            oldest = sorted(self._memory.items(), key=lambda kv: kv[1][0])[:overflow]
            for k, _ in oldest:
                self._memory.pop(k, None)

    def _trim_db_locked(self, conn: sqlite3.Connection) -> None:
        count = conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
        overflow = count - self.max_db_entries
        if overflow > 0:
            conn.execute(
                """
                DELETE FROM cache_entries
                WHERE cache_key IN (
                    SELECT cache_key FROM cache_entries
                    ORDER BY expires_at ASC
                    LIMIT ?
                )
                """,
                (overflow,),
            )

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
                self._trim_memory_locked(now)
                return val

    def set(self, key: str, value: Any, ttl_seconds: int = SHORT_CACHE_TTL_SECONDS) -> None:
        # 최대 24시간 상한 적용 (원문 영구 아카이빙 방지)
        now = time.time()
        bounded_ttl = min(max(int(ttl_seconds), 30), SHORT_CACHE_TTL_SECONDS)
        expires_at = now + bounded_ttl
        serialized = json.dumps(value, ensure_ascii=False)
        with self._lock:
            self._memory[key] = (expires_at, value)
            self._trim_memory_locked(now)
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
                conn.execute("DELETE FROM cache_entries WHERE expires_at <= ?", (now,))
                self._trim_db_locked(conn)
                conn.commit()
            _ensure_secure_file(self.db_path)

    def delete_prefix(self, prefix: str) -> None:
        escaped = _escape_like_prefix(prefix)
        with self._lock:
            for k in [k for k in self._memory if k.startswith(prefix)]:
                self._memory.pop(k, None)
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "DELETE FROM cache_entries WHERE cache_key LIKE ? ESCAPE '\\'",
                    (f"{escaped}%",),
                )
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
            "max_db_entries": self.max_db_entries,
            "size_bytes": size_bytes,
            "max_ttl_seconds": SHORT_CACHE_TTL_SECONDS,
        }


cache = LocalCache()

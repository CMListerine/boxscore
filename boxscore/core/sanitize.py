"""외부 API 문자열 정제(간접 프롬프트·마크다운 인젝션 방어) 및 공통 Fail-Closed 입력 검증."""

from __future__ import annotations

import datetime
import re
from typing import Any

# 제어 문자(C0/C1) 및 양방향 텍스트 제어/제로폭 문자 제거
_CONTROL_AND_BIDI_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]"
)
_WHITESPACE_RE = re.compile(r"[\r\n\t\s]+")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

MIN_SEASON_YEAR = 2020
MAX_SEASON_YEAR = 2035
MAX_GAME_ID = 99_999_999
MAX_PLAYER_ID = 99_999_999


class InputError(ValueError):
    """클라이언트에 전달할 수 있는 입력값·조회 조건 오류."""


def sanitize_text(value: Any, max_len: int = 120) -> str:
    """외부 API 문자열을 단일 줄 안전 텍스트로 정규화 (제어/bidi/개행 제거 + 길이 제한)."""
    if value is None:
        return ""
    s = str(value)
    s = _CONTROL_AND_BIDI_RE.sub("", s)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    if len(s) > max_len:
        s = s[:max_len].rstrip()
    return s


def escape_md_inline(value: Any, max_len: int = 120) -> str:
    """외부 문자열을 마크다운 표·불릿에 안전하게 삽입할 수 있도록 정제 및 이스케이프."""
    s = sanitize_text(value, max_len=max_len)
    if not s:
        return ""
    # 백슬래시를 가장 먼저 이스케이프한 뒤 마크다운/HTML 제어 문자 이스케이프
    s = s.replace("\\", "\\\\")
    s = s.replace("`", "\\`")
    s = s.replace("|", "\\|")
    s = s.replace("[", "\\[").replace("]", "\\]")
    s = s.replace("<", "&lt;").replace(">", "&gt;")
    return s


def validate_season(season: int) -> int:
    if isinstance(season, bool) or not isinstance(season, int) or not (MIN_SEASON_YEAR <= season <= MAX_SEASON_YEAR):
        raise InputError(
            f"season은 {MIN_SEASON_YEAR}~{MAX_SEASON_YEAR} 사이의 정수여야 합니다 (입력값: {season})."
        )
    return season


def validate_game_id(game_id: int) -> int:
    if isinstance(game_id, bool) or not isinstance(game_id, int) or not (1 <= game_id <= MAX_GAME_ID):
        raise InputError(f"유효하지 않은 game_id입니다: {game_id}")
    return game_id


def validate_player_id(player_id: int) -> int:
    if isinstance(player_id, bool) or not isinstance(player_id, int) or not (1 <= player_id <= MAX_PLAYER_ID):
        raise InputError(f"유효하지 않은 player_id입니다: {player_id}")
    return player_id


def validate_int_range(name: str, value: int, min_val: int, max_val: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not (min_val <= value <= max_val):
        raise InputError(f"{name}은(는) {min_val}~{max_val} 사이의 정수여야 합니다 (입력값: {value}).")
    return value


def validate_text_len(name: str, value: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise InputError(f"{name}은(는) 문자열이어야 합니다.")
    if len(value) > max_len or _CONTROL_AND_BIDI_RE.search(value) or any(ch in value for ch in "\r\n\t"):
        raise InputError(f"{name}은(는) 제어 문자 없이 최대 {max_len}자까지 허용됩니다.")
    cleaned = sanitize_text(value, max_len=max_len)
    if not cleaned:
        raise InputError(f"{name} 값이 비어 있습니다.")
    return cleaned


def validate_date_str(date_str: str) -> str:
    s = validate_text_len("date", date_str, 10)
    if not _DATE_RE.match(s):
        raise InputError(f"날짜 형식은 YYYY-MM-DD여야 합니다 (입력값: '{date_str}').")
    try:
        parsed = datetime.date.fromisoformat(s)
    except ValueError:
        raise InputError("존재하지 않는 날짜입니다.") from None
    validate_season(parsed.year)
    return s


def validate_bool(name: str, value: bool) -> bool:
    if not isinstance(value, bool):
        raise InputError(f"{name}은(는) 참 또는 거짓이어야 합니다.")
    return value


def validate_choice(name: str, value: str, choices: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in choices:
        raise InputError(f"{name}은(는) {', '.join(choices)} 중 하나여야 합니다.")
    return value


def validate_game_type(game_type: str) -> str:
    return validate_choice("game_type", game_type, ("R", "S"))


def validate_player_list(players: list[str]) -> list[str]:
    if not isinstance(players, list) or not 2 <= len(players) <= 4:
        raise InputError("비교할 선수는 2~4명을 지정하세요.")
    return [validate_text_len("player", player, 80) for player in players]


def validate_favorites(name: str, raw: str) -> list[str]:
    if not raw:
        return []
    if len(raw) > 810 or raw.count(",") >= 10:
        raise InputError(f"{name}에는 최대 10개만 지정할 수 있습니다.")
    return [validate_text_len(name, item.strip(), 80) for item in raw.split(",")]


def validate_season_override(raw: str) -> int:
    if not re.fullmatch("[0-9]{4}", raw):
        raise InputError("BOXSCORE_SEASON_YEAR는 네 자리 시즌 연도여야 합니다.")
    return validate_season(int(raw))

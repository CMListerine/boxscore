"""요청마다 기본 시즌을 정한다. 개막일 등 MLB 일정 정보만 최대 하루 캐시한다."""

from __future__ import annotations

import datetime
import os
from typing import Any
from zoneinfo import ZoneInfo

import statsapi

from boxscore.core.cache import cache
from boxscore.core.constants import SHORT_CACHE_TTL_SECONDS
from boxscore.core.sanitize import (
    validate_date_str,
    validate_game_type,
    validate_season,
    validate_season_override,
)


def mlb_today() -> datetime.date:
    """경기일과 개막일 비교에는 MLB 동부 시각을 쓴다."""
    return datetime.datetime.now(ZoneInfo("America/New_York")).date()


def season_calendar(year: int) -> dict[str, str]:
    year = validate_season(year)
    key = f"calendar:{year}"
    saved = cache.get(key)
    if saved is not None:
        return saved
    seasons = statsapi.get("season", {"seasonId": str(year), "sportId": 1}).get("seasons", [])
    calendar = {}
    for entry in seasons:
        if str(entry.get("seasonId", year)) != str(year):
            continue
        for field in ("regularSeasonStartDate", "regularSeasonEndDate", "postSeasonEndDate",
                      "springStartDate", "springEndDate", "allStarDate"):
            value = entry.get(field)
            if isinstance(value, str) and value.startswith(f"{year}-"):
                try:
                    calendar[field] = validate_date_str(value)
                except ValueError:
                    continue
        break
    if not calendar.get("regularSeasonStartDate") or not calendar.get("regularSeasonEndDate"):
        raise RuntimeError("MLB 정규시즌 일정을 확인할 수 없습니다.")
    cache.set(key, calendar, ttl_seconds=SHORT_CACHE_TTL_SECONDS)
    return calendar


def resolve_season(season: int | None, game_type: str = "R", *, upcoming: bool = False, include_playoffs: bool = False) -> int:
    """명시한 연도와 환경변수를 우선하고, 시범경기·예정 경기는 이전 시즌으로 되돌리지 않는다."""
    validate_game_type(game_type)
    if season is not None:
        return validate_season(season)
    override = os.environ.get("BOXSCORE_SEASON_YEAR")
    if override:
        return validate_season_override(override)
    today = mlb_today()
    # 한국에서는 새해가 미국보다 먼저 시작된다. 시즌 후보 연도는 사용자 달력을 따른다.
    year = validate_season(datetime.date.today().year)
    if upcoming:
        calendar = season_calendar(year)
        end = calendar.get("postSeasonEndDate") if include_playoffs else None
        if game_type == "S":
            end = calendar.get("springEndDate")
        return validate_season(year + 1) if today.isoformat() > (end or calendar["regularSeasonEndDate"]) else year
    if game_type == "S":
        return year
    if today.isoformat() < season_calendar(year)["regularSeasonStartDate"]:
        return validate_season(year - 1)
    return year


def with_season_note(data: dict[str, Any], requested_season: int | None) -> dict[str, Any]:
    """자동 선택 안내가 명시적 시즌 조회나 공유 통계 캐시에 섞이지 않도록 별도로 붙인다."""
    if requested_season is None and not os.environ.get("BOXSCORE_SEASON_YEAR"):
        year = datetime.date.today().year
        if data["season"] < year:
            return {**data, "season_note": f"{year} 정규시즌 개막 전이라 직전 시즌({data['season']}) 기록을 표시합니다."}
    return data

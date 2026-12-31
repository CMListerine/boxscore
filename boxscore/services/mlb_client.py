"""toddrob99/MLB-StatsAPI 래퍼 서비스 — HTTP 타임아웃, 보수적 동시성(non-bulk), refresh 쿨다운 및 단기 TTL 캐시."""

from __future__ import annotations

import atexit
import datetime
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import statsapi

from boxscore.core.cache import cache
from boxscore.core.constants import (
    DIVISION_META,
    DIVISION_ORDER,
    FACTUAL_BOX_INFO_LABELS,
    HITTING_LEADER_CATEGORIES,
    KOREAN_PLAYERS,
    LEGAL_NOTICE,
    LIVE_CACHE_TTL_SECONDS,
    PITCHING_LEADER_CATEGORIES,
    PLAYER_KO_NAMES,
    SHORT_CACHE_TTL_SECONDS,
    STANDINGS_CACHE_TTL_SECONDS,
    TEAMS_META,
    get_team_meta,
    resolve_known_player_id,
    resolve_leader_category,
    resolve_team_id,
    strip_accents,
)
from boxscore.core.sanitize import (
    InputError,
    sanitize_text,
    validate_bool,
    validate_choice,
    validate_date_str,
    validate_favorites,
    validate_game_type,
    validate_player_list,
    validate_game_id,
    validate_int_range,
    validate_player_id,
    validate_season,
    validate_text_len,
)
from boxscore.services import DEFAULT_HTTP_TIMEOUT as DEFAULT_HTTP_TIMEOUT
from boxscore.services import player_form, schedule
from boxscore.services.season import mlb_today, resolve_season, season_calendar, with_season_note
from boxscore.services.summarizer import (
    FINAL_STATUSES,
    LIVE_STATUSES,
    analyze_game,
    appearance_lines,
    classify_scoring_event_ko,
    format_full_boxscore,
)

# refresh=True 반복 호출 시 최소 쿨다운(초) — non-bulk 원칙 및 자가 과부하 방지
REFRESH_COOLDOWN_SECONDS = 30

# 보수적 동시성 제한 (non-bulk 이용 원칙 준수)
_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="boxscore-mlb")
atexit.register(_EXECUTOR.shutdown, wait=False)

_REFRESH_LOCK = threading.Lock()
_LAST_REFRESH_AT: dict[str, float] = {}


def _should_bypass_cache(cache_key: str, refresh: bool) -> bool:
    """refresh=True라도 쿨다운(30초) 내 반복 강제 갱신은 차단해 캐시를 재사용."""
    if not refresh:
        return False
    now = time.monotonic()
    with _REFRESH_LOCK:
        last = _LAST_REFRESH_AT.get(cache_key)
        if last is not None and (now - last) < REFRESH_COOLDOWN_SECONDS:
            return False
        _LAST_REFRESH_AT[cache_key] = now
        # 메모리 누적 방지: 오래된 타임스탬프 정리
        if len(_LAST_REFRESH_AT) > 256:
            cutoff = now - REFRESH_COOLDOWN_SECONDS * 2
            for k in [k for k, ts in _LAST_REFRESH_AT.items() if ts < cutoff]:
                _LAST_REFRESH_AT.pop(k, None)
        return True


def _sanitize_box_for_cache(box: dict[str, Any] | None) -> dict[str, Any] | None:
    """디스크 캐시 전 허용된 사실 경기 정보만 남기고 비허용 서술형 노트 제거."""
    if not isinstance(box, dict):
        return None
    # boxscore_data에는 원본 playerInfo, 경기 노트, 홈/원정 로스터 등도 들어 있다.
    # 요약과 관심 선수 계산에 필요한 열만 남긴다.
    counts = ("ab", "r", "h", "doubles", "triples", "hr", "rbi", "sb", "bb", "k", "lob", "er", "p", "s")
    rates = ("ip", "avg", "obp", "slg", "ops", "era")

    def stats(row: dict[str, Any]) -> dict[str, Any]:
        result = {key: _safe_int(row[key]) for key in counts if key in row}
        for key in rates:
            value = sanitize_text(row.get(key), 12)
            if value and re.fullmatch(r"[0-9.]+|-\.--|INF", value):
                result[key] = value
        return result

    sanitized: dict[str, Any] = {}
    for side in ("away", "home"):
        for kind in ("Batters", "Pitchers"):
            players = []
            for row in box.get(side + kind) or []:
                if not isinstance(row, dict) or not _safe_int(row.get("personId")):
                    continue
                player = stats(row)
                player.update(personId=_safe_int(row["personId"]), name=sanitize_text(row.get("name"), 60))
                if kind == "Batters":
                    player.update(position=sanitize_text(row.get("position"), 16),
                                  battingOrder=sanitize_text(row.get("battingOrder"), 8),
                                  substitution=row.get("substitution") is True)
                else:
                    note = sanitize_text(row.get("note"), 32)
                    if re.fullmatch(r"\((?:W|L|S|H|BS)(?:, ?[0-9]+(?:-[0-9]+)?)?\)", note):
                        player["note"] = note
                players.append(player)
            sanitized[side + kind] = players
        for kind in ("BattingTotals", "PitchingTotals"):
            sanitized[side + kind] = stats(box.get(side + kind) or {})
    raw_info = box.get("gameBoxInfo")
    if isinstance(raw_info, list):
        sanitized["gameBoxInfo"] = [
            {"label": item["label"], "value": sanitize_text(item.get("value"), max_len=100)}
            for item in raw_info
            if isinstance(item, dict) and item.get("label") in FACTUAL_BOX_INFO_LABELS and item.get("value")
        ]
    return sanitized


def _sanitize_scoring_for_cache(scoring: dict[str, Any] | None) -> dict[str, Any] | None:
    """디스크 캐시 전 MLBAM 영문 원문 중계 문장(description)을 제거하고 한국어 사실 분류만 보존."""
    if not isinstance(scoring, dict):
        return None
    raw_plays = scoring.get("plays") or []
    cleaned_plays: list[dict[str, Any]] = []
    prev_away = 0
    prev_home = 0
    for play in raw_plays:
        if not isinstance(play, dict):
            continue
        res = play.get("result") or {}
        abt = play.get("about") or {}
        try:
            a_sc = int(res.get("awayScore", prev_away))
        except (ValueError, TypeError):
            a_sc = prev_away
        try:
            h_sc = int(res.get("homeScore", prev_home))
        except (ValueError, TypeError):
            h_sc = prev_home
        runs_added = max(1, (a_sc - prev_away) + (h_sc - prev_home))
        event_ko = classify_scoring_event_ko(str(res.get("description", "")), runs_added)
        cleaned_plays.append(
            {
                "about": {
                    "inning": _safe_int(abt.get("inning"), 1),
                    "halfInning": "top" if abt.get("halfInning") == "top" else "bottom",
                },
                "result": {
                    "awayScore": a_sc,
                    "homeScore": h_sc,
                    "event_ko": event_ko,
                },
            }
        )
        prev_away, prev_home = a_sc, h_sc
    return {"plays": cleaned_plays}


def _fetch_schedule_with_linescores(date_str: str, game_type: str | None = None) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    """한 번의 schedule 요청으로 경기 정보와 이닝별 점수를 함께 받는다."""
    params = {"gameTypes": game_type} if game_type else {}
    return schedule.fetch_schedule(date=date_str, **params)


def _fetch_game_artifacts(game_id: int, is_final: bool) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """단일 경기의 정제된 boxscore와 scoring(원문 문장 제외)을 단기 TTL 캐시 우선 조회."""
    cache_key = f"game_stats_v3:{game_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached.get("box"), cached.get("scoring")

    raw_box: dict[str, Any] | None = None
    raw_scoring: dict[str, Any] | None = None
    try:
        raw_box = statsapi.boxscore_data(game_id)
    except Exception:
        raw_box = None
    try:
        raw_scoring = statsapi.game_scoring_play_data(game_id)
    except Exception:
        raw_scoring = None

    clean_box = _sanitize_box_for_cache(raw_box)
    clean_scoring = _sanitize_scoring_for_cache(raw_scoring)

    if clean_box is not None or clean_scoring is not None:
        ttl = SHORT_CACHE_TTL_SECONDS if is_final else LIVE_CACHE_TTL_SECONDS
        cache.set(cache_key, {"box": clean_box, "scoring": clean_scoring}, ttl_seconds=ttl)
    return clean_box, clean_scoring


def _get_active_season_dates(season: int, game_type: str | None = None) -> list[str]:
    """인접 경기일용 날짜만 받는다. 전체 경기 데이터는 요청하지 않는다."""
    season = validate_season(season)
    types = validate_game_type(game_type) if game_type is not None else "R,F,D,L,W,A"
    cache_key = f"season_dates:{season}:{types}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    raw = statsapi.get("schedule", {
        "season": season, "gameTypes": types, "sportId": 1, "fields": "dates,date,totalGames",
    })
    dates = set()
    for entry in raw.get("dates", []):
        if entry.get("totalGames", 0) > 0:
            try:
                value = validate_date_str(entry.get("date"))
            except ValueError:
                continue
            if value.startswith(f"{season}-"):
                dates.add(value)
    result = sorted(dates)
    cache.set(cache_key, result, ttl_seconds=21600 if result else 300)
    return result


def get_meta(game_type: str | None = None) -> dict[str, Any]:
    """시즌 실제 일정, 기본 경기일, 팀·선수 목록 및 이용 고지."""
    if game_type is not None:
        validate_game_type(game_type)
    season = resolve_season(None, game_type or "R")
    today = mlb_today().isoformat()
    calendar = season_calendar(season)
    dates = _get_active_season_dates(season, game_type)
    spring = game_type == "S"
    start = calendar.get("springStartDate" if spring else "regularSeasonStartDate")
    end = calendar.get("springEndDate" if spring else "regularSeasonEndDate")
    if spring and dates:
        start, end = dates[0], dates[-1]
    if not start or not end:
        raise RuntimeError("MLB 경기 일정을 확인할 수 없습니다.")

    label = "시범경기" if spring else "정규시즌"
    if today in dates:
        default_date, note = today, f"MLB 경기일({today}) 경기 기준"
    elif today < start:
        default_date = dates[0] if dates else start
        note = f"{season} {label} 첫 경기일({default_date}) 기준입니다."
    elif today > (dates[-1] if dates else end):
        default_date = max((d for d in dates if d <= end), default=end)
        note = f"MLB 경기일({today})은 일정이 없어 {season} {label} 최종일({default_date}) 기준입니다."
    else:
        default_date = max((d for d in dates if d < today), default=start)
        note = f"MLB 경기일({today})은 일정이 없어 직전 경기일({default_date}) 기준입니다."
    quick_dates = []
    for day, title in ((start, f"{label} 개막전"), (end, f"{label} 최종일"),
                       (calendar.get("allStarDate") if game_type is None else None, "올스타전")):
        if day:
            quick_dates.append({"date": day, "label": title, "sub": f"{int(day[5:7])}/{int(day[-2:])}"})
    teams_list = [get_team_meta(tid) for tid in sorted(TEAMS_META, key=lambda i: TEAMS_META[i]["name_ko"])]
    data = with_season_note({
        "season": season,
        "season_start": start,
        "season_end": end if game_type else calendar.get("postSeasonEndDate", end),
        "today": datetime.date.today().isoformat(),
        "mlb_date": today,
        "default_date": default_date,
        "default_date_note": note,
        "quick_dates": quick_dates,
        "divisions": [DIVISION_META[d] for d in DIVISION_ORDER],
        "teams": teams_list,
        "korean_players": [{"person_id": pid, "name_ko": name} for pid, name in KOREAN_PLAYERS.items()],
        "hitting_categories": HITTING_LEADER_CATEGORIES,
        "pitching_categories": PITCHING_LEADER_CATEGORIES,
        "legal_notice": LEGAL_NOTICE,
    }, None)
    if "season_note" in data:
        data["default_date_note"] = f"{data['season_note']} {note}"
    return data


def _find_adjacent_dates(date_str: str, game_type: str | None) -> tuple[str | None, str | None]:
    try:
        dates = _get_active_season_dates(int(date_str[:4]), game_type)
    except Exception:
        # 보조 인덱스가 없어도 요청한 날짜의 실제 경기 결과를 제공한다.
        return None, None
    return max((d for d in dates if d < date_str), default=None), min((d for d in dates if d > date_str), default=None)


def _favorite_ids() -> tuple[list[int], list[int]]:
    teams = validate_favorites("BOXSCORE_FAVORITE_TEAMS", os.getenv("BOXSCORE_FAVORITE_TEAMS", ""))
    players = validate_favorites("BOXSCORE_FAVORITE_PLAYERS", os.getenv("BOXSCORE_FAVORITE_PLAYERS", ""))
    player_ids = []
    for player in players:
        pid = resolve_known_player_id(player)
        if pid is None:
            raise InputError("BOXSCORE_FAVORITE_PLAYERS에는 등록된 선수 별칭이나 MLB 선수 ID를 지정하세요.")
        player_ids.append(pid)
    return [resolve_team_id(t) for t in teams], player_ids


def _prioritize_favorites(data: dict[str, Any], team_ids: list[int], player_ids: list[int]) -> None:
    """응답 복사본에서만 관심 설정을 적용해 설정 변경 시에도 캐시를 공유한다."""
    appearances = data.pop("_appearances", [])
    if not team_ids and not player_ids:
        return
    visible = {g["game_id"] for g in data["games"]}
    matches = [row for row in appearances if row["game_id"] in visible and row["person_id"] in player_ids]
    data["favorite_players"] = sorted(matches, key=lambda row: player_ids.index(row["person_id"]))
    ranks = {team_id: i for i, team_id in enumerate(team_ids)}
    by_player = {row["game_id"] for row in matches}

    def priority(game: dict[str, Any]) -> int:
        other = len(team_ids) + 1
        return min(ranks.get(game["away"]["id"], other), ranks.get(game["home"]["id"], other),
                   len(team_ids) if game["game_id"] in by_player else other)

    for key in ("games", "issues"):
        data[key] = sorted(data[key], key=priority)
    data["favorite_game_ids"] = [g["game_id"] for g in data["games"] if priority(g) <= len(team_ids)]


def get_daily_summary(
    date_str: str | None = None,
    refresh: bool = False,
    korean_only: bool = False,
    game_type: str | None = None,
) -> dict[str, Any]:
    """특정 날짜(미지정 시 기본 경기일)의 전체 경기 박스스코어 분석, 팀별 요점, 이슈 경기 순위 반환."""
    resolved_note: str | None = None
    validate_bool("refresh", refresh)
    validate_bool("korean_only", korean_only)
    if game_type is not None:
        validate_game_type(game_type)
    team_ids, player_ids = _favorite_ids()
    if date_str is None or date_str == "today":
        meta = get_meta(game_type)
        target_date = meta["default_date"]
        resolved_note = meta["default_date_note"]
    else:
        target_date = validate_date_str(date_str)

    cache_key = f"daily_v3:{target_date}:{game_type}"
    payload: dict[str, Any] | None = None
    if not _should_bypass_cache(cache_key, refresh):
        payload = cache.get(cache_key)

    if payload is None:
        sched, linescores = _fetch_schedule_with_linescores(target_date, game_type)
        date_type = "S" if sched and all(g["game_type"] == "S" for g in sched) else game_type
        prev_date, next_date = _find_adjacent_dates(target_date, date_type)

        if not sched:
            payload = {
                "date": target_date,
                "prev_date": prev_date,
                "next_date": next_date,
                "total_games": 0,
                "final_games": 0,
                "total_hrs": 0,
                "daily_highlights": {
                    "top_batter": None,
                    "top_pitcher": None,
                    "korean_players": [],
                },
                "issues": [],
                "games": [],
            }
            cache.set(cache_key, payload, ttl_seconds=300)
        else:
            futures = {}
            for g in sched:
                gid = g["game_id"]
                is_final = g.get("status") in FINAL_STATUSES
                if is_final or g.get("status") in LIVE_STATUSES:
                    futures[_EXECUTOR.submit(_fetch_game_artifacts, gid, is_final)] = gid

            artifacts: dict[int, tuple[dict[str, Any] | None, dict[str, Any] | None]] = {}
            for fut in as_completed(futures):
                gid = futures[fut]
                try:
                    artifacts[gid] = fut.result()
                except Exception:
                    artifacts[gid] = (None, None)

            analyzed_games: list[dict[str, Any]] = []
            appearances: list[dict[str, Any]] = []
            for g in sched:
                gid = g["game_id"]
                box, scoring = artifacts.get(gid, (None, None))
                ls = linescores.get(gid)
                game = analyze_game(g, box, ls, scoring)
                analyzed_games.append(game)
                appearances.extend(appearance_lines(game, box))

            issues = sorted(
                analyzed_games,
                key=lambda x: (x["issue_score"], x["away"]["score"] + x["home"]["score"]),
                reverse=True,
            )

            best_batter: dict[str, Any] | None = None
            best_pitcher: dict[str, Any] | None = None
            korean_watch: list[dict[str, Any]] = []

            for g in analyzed_games:
                for recap in (g["away_recap"], g["home_recap"]):
                    bm = recap.get("batting_mvp")
                    if bm and (best_batter is None or bm["impact"] > best_batter["impact"]):
                        best_batter = {
                            **bm,
                            "team_ko": recap["short_ko"],
                            "team_abbr": recap["abbr"],
                            "game_id": g["game_id"],
                        }
                    pm = recap.get("pitching_mvp")
                    if pm and (best_pitcher is None or pm["score"] > best_pitcher["score"]):
                        best_pitcher = {
                            **pm,
                            "team_ko": recap["short_ko"],
                            "team_abbr": recap["abbr"],
                            "game_id": g["game_id"],
                        }
                    for kp in recap.get("korean_players", []):
                        korean_watch.append(
                            {
                                **kp,
                                "team_ko": recap["short_ko"],
                                "team_abbr": recap["abbr"],
                                "game_id": g["game_id"],
                            }
                        )

            all_final = all(g["is_final"] for g in analyzed_games) and len(analyzed_games) > 0
            payload = {
                "date": target_date,
                "prev_date": prev_date,
                "next_date": next_date,
                "total_games": len(analyzed_games),
                "final_games": sum(1 for g in analyzed_games if g["is_final"]),
                "total_hrs": sum(g["total_hrs"] for g in analyzed_games),
                "daily_highlights": {
                    "top_batter": best_batter,
                    "top_pitcher": best_pitcher,
                    "korean_players": korean_watch,
                },
                "_appearances": appearances,
                "issues": issues,
                "games": analyzed_games,
            }
            cache.set(cache_key, payload, ttl_seconds=SHORT_CACHE_TTL_SECONDS if all_final else LIVE_CACHE_TTL_SECONDS)

    result = dict(payload)
    if resolved_note:
        result["date_note"] = resolved_note
    if korean_only:
        ko_games = [g for g in result["games"] if g.get("korean_players")]
        ko_issues = [g for g in result["issues"] if g.get("korean_players")]
        result["games"] = ko_games
        result["issues"] = ko_issues
        result["filtered_korean_only"] = True
    _prioritize_favorites(result, team_ids, player_ids)
    return result


def get_game_detail(game_id: int) -> dict[str, Any]:
    """단일 경기의 전체 박스스코어, 라인스코어, 사실 기반 한국어 득점 흐름 및 팀별 요점 반환."""
    game_id = validate_game_id(game_id)
    cache_key = f"game_detail_v3:{game_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    sched, linescores = schedule.fetch_schedule(gamePk=game_id)
    if not sched:
        raise InputError(f"경기(game_id={game_id})를 찾을 수 없습니다.")
    game_sched = sched[0]
    is_final = game_sched.get("status") in FINAL_STATUSES

    box, scoring = None, None
    if is_final or game_sched.get("status") in LIVE_STATUSES:
        box, scoring = _fetch_game_artifacts(game_id, is_final)
    linescore = linescores.get(game_id)

    summary = analyze_game(game_sched, box, linescore, scoring)
    detail = format_full_boxscore(summary, box, scoring)

    cache.set(cache_key, detail, ttl_seconds=SHORT_CACHE_TTL_SECONDS if is_final else LIVE_CACHE_TTL_SECONDS)
    return detail


def get_standings(
    season: int | None = None,
    view: str = "all",
    league: str = "all",
    refresh: bool = False,
) -> dict[str, Any]:
    """시즌 지구별 / 와일드카드 / 전체 순위 데이터 조회."""
    validate_choice("view", view, ("all", "divisions", "wildcard", "overall"))
    validate_choice("league", league, ("all", "AL", "NL"))
    validate_bool("refresh", refresh)
    requested_season = season
    season = resolve_season(season)
    cache_key = f"standings:{season}"
    base: dict[str, Any] | None = None
    if not _should_bypass_cache(cache_key, refresh):
        base = cache.get(cache_key)

    if base is None:
        raw = statsapi.get(
            "standings",
            {
                "leagueId": "103,104",
                "season": season,
                "standingsTypes": "regularSeason",
                "hydrate": "team",
            },
        )

        divisions_map: dict[int, list[dict[str, Any]]] = {}
        all_teams: list[dict[str, Any]] = []

        for rec in raw.get("records", []):
            div_id = rec.get("division", {}).get("id")
            div_info = DIVISION_META.get(div_id, {"id": div_id, "league": "PRO", "name_ko": "-", "league_ko": "-"})
            div_rows: list[dict[str, Any]] = []
            for tr in rec.get("teamRecords", []):
                team = tr.get("team", {})
                tid = team.get("id")
                meta = get_team_meta(
                    tid,
                    sanitize_text(team.get("name", ""), max_len=60),
                    sanitize_text(team.get("abbreviation", ""), max_len=10),
                )
                splits = {
                    s.get("type"): f"{s.get('wins', 0)}-{s.get('losses', 0)}"
                    for s in tr.get("records", {}).get("splitRecords", [])
                }
                row = {
                    "team_id": tid,
                    "abbr": meta["abbr"],
                    "name": meta["name"],
                    "name_ko": meta["name_ko"],
                    "short_ko": meta["short_ko"],
                    "league": div_info["league"],
                    "league_ko": div_info["league_ko"],
                    "division_id": div_id,
                    "division_ko": div_info["name_ko"],
                    "div_rank": int(tr.get("divisionRank", 0) or 0),
                    "league_rank": int(tr.get("leagueRank", 0) or 0),
                    "sport_rank": int(tr.get("sportRank", 0) or 0),
                    "w": int(tr.get("wins", 0) or 0),
                    "l": int(tr.get("losses", 0) or 0),
                    "pct": sanitize_text(tr.get("winningPercentage", ".000"), max_len=10),
                    "pct_num": float(tr.get("winningPercentage", "0") or 0),
                    "gb": sanitize_text(tr.get("divisionGamesBack", "-"), max_len=10),
                    "wc_gb": sanitize_text(tr.get("wildCardGamesBack", "-"), max_len=10),
                    "wc_rank": sanitize_text(tr.get("wildCardRank", "-"), max_len=10),
                    "streak": sanitize_text(tr.get("streak", {}).get("streakCode", "-"), max_len=12),
                    "l10": sanitize_text(splits.get("lastTen", "-"), max_len=12),
                    "home": sanitize_text(splits.get("home", "-"), max_len=12),
                    "away": sanitize_text(splits.get("away", "-"), max_len=12),
                    "rs": int(tr.get("runsScored", 0) or 0),
                    "ra": int(tr.get("runsAllowed", 0) or 0),
                    "diff": int(tr.get("runDifferential", 0) or 0),
                    "clinch": sanitize_text(tr.get("clinchIndicator", ""), max_len=8),
                    "division_leader": bool(tr.get("divisionLeader", False)),
                    "has_wildcard": bool(tr.get("hasWildcard", False)),
                }
                div_rows.append(row)
                all_teams.append(row)
            divisions_map[div_id] = div_rows

        divisions = [
            {
                **DIVISION_META[div_id],
                "teams": divisions_map.get(div_id, []),
            }
            for div_id in DIVISION_ORDER
            if div_id in divisions_map
        ]

        wildcard = {
            "AL": sorted(
                [t for t in all_teams if t["league"] == "AL" and not t["division_leader"]],
                key=lambda x: (-x["pct_num"], -x["w"], x["l"]),
            ),
            "NL": sorted(
                [t for t in all_teams if t["league"] == "NL" and not t["division_leader"]],
                key=lambda x: (-x["pct_num"], -x["w"], x["l"]),
            ),
        }

        overall = sorted(all_teams, key=lambda x: (-x["pct_num"], -x["diff"], -x["w"]))

        base = {
            "season": season,
            "divisions": divisions,
            "wildcard": wildcard,
            "overall": overall,
            "by_team": {str(t["team_id"]): t for t in all_teams},
        }
        cache.set(cache_key, base, ttl_seconds=STANDINGS_CACHE_TTL_SECONDS)

    norm_league = league.upper()
    norm_view = view

    divisions_out = base["divisions"]
    wildcard_out = base["wildcard"]
    overall_out = base["overall"]
    if norm_league in ("AL", "NL"):
        divisions_out = [d for d in divisions_out if d["league"] == norm_league]
        wildcard_out = {norm_league: wildcard_out.get(norm_league, [])}
        overall_out = [t for t in overall_out if t["league"] == norm_league]

    payload: dict[str, Any] = {
        "season": season,
        "view": norm_view,
        "league": norm_league,
    }
    if norm_view in ("all", "divisions"):
        payload["divisions"] = divisions_out
    if norm_view in ("all", "wildcard"):
        payload["wildcard"] = wildcard_out
    if norm_view in ("all", "overall"):
        payload["overall"] = overall_out
    if norm_view == "all" and norm_league == "ALL":
        payload["by_team"] = base["by_team"]
    return with_season_note(payload, requested_season)


def get_leaders(
    season: int | None = None,
    group: str = "hitting",
    league: str = "all",
    category: str | None = None,
    limit: int = 10,
    refresh: bool = False,
) -> dict[str, Any]:
    """시즌 타자/투수 개인별 부문 순위 (전체 / AL / NL, 선택적 단일 부문 필터)."""
    validate_bool("refresh", refresh)
    validate_choice("group", group, ("hitting", "pitching"))
    validate_choice("league", league, ("all", "AL", "NL"))
    requested_season = season
    validated_limit = validate_int_range("limit", limit, 3, 50)
    validated_cat = validate_text_len("category", category, 40) if category is not None else None

    norm_group = group
    norm_league = league.upper()
    selected_cat = resolve_leader_category(validated_cat, norm_group) if validated_cat else None

    season = resolve_season(season)
    cache_key = f"leaders:{season}:{norm_group}:{norm_league}:{validated_limit}"
    base: dict[str, Any] | None = None
    if not _should_bypass_cache(cache_key, refresh):
        base = cache.get(cache_key)

    if base is None:
        cats = PITCHING_LEADER_CATEGORIES if norm_group == "pitching" else HITTING_LEADER_CATEGORIES
        params: dict[str, Any] = {
            "leaderCategories": ",".join(c["key"] for c in cats),
            "season": season,
            "limit": validated_limit,
            "sportId": 1,
            "statGroup": norm_group,
        }
        if norm_league == "AL":
            params["leagueId"] = 103
        elif norm_league == "NL":
            params["leagueId"] = 104

        raw = statsapi.get("stats_leaders", params)
        by_api_key: dict[str, list[dict[str, Any]]] = {}
        for entry in raw.get("leagueLeaders", []):
            cat_name = entry.get("leaderCategory", "")
            rows: list[dict[str, Any]] = []
            for item in entry.get("leaders", []):
                person = item.get("person", {})
                team = item.get("team", {})
                pid = int(person.get("id", 0) or 0)
                tid = int(team.get("id", 0) or 0)
                tmeta = get_team_meta(tid, sanitize_text(team.get("name", ""), max_len=60))
                ko_name = KOREAN_PLAYERS.get(pid)
                rows.append(
                    {
                        "rank": item.get("rank"),
                        "value": sanitize_text(item.get("value", ""), max_len=20),
                        "person_id": pid,
                        "name": sanitize_text(person.get("fullName", ""), max_len=60),
                        "name_ko": ko_name,
                        "is_korean": ko_name is not None,
                        "team_id": tid,
                        "team_abbr": tmeta["abbr"],
                        "team_ko": tmeta["short_ko"],
                        "league": sanitize_text(item.get("league", {}).get("name", tmeta["league"]), max_len=30),
                    }
                )
            by_api_key[cat_name] = rows

        categories_payload = []
        for c in cats:
            leaders_list = by_api_key.get(c["api_key"]) or by_api_key.get(c["key"]) or []
            categories_payload.append(
                {
                    "key": c["key"],
                    "label": c["label"],
                    "abbr": c["abbr"],
                    "champion": leaders_list[0] if leaders_list else None,
                    "leaders": leaders_list,
                }
            )

        base = {
            "season": season,
            "group": norm_group,
            "league": norm_league,
            "limit": validated_limit,
            "categories": categories_payload,
        }
        cache.set(cache_key, base, ttl_seconds=STANDINGS_CACHE_TTL_SECONDS)

    if selected_cat is not None:
        base = {
            **base,
            "categories": [c for c in base["categories"] if c["key"] == selected_cat["key"]],
        }
    return with_season_note(base, requested_season)


def _fetch_team_season_profile(team_id: int, season: int) -> dict[str, Any]:
    """팀의 시즌 팀 타격/투구 스탯 + 주요 타자·투수 Top 6 추출."""
    cache_key = f"team_profile:{season}:{team_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    hitting_stat: dict[str, Any] = {}
    pitching_stat: dict[str, Any] = {}
    top_hitters: list[dict[str, Any]] = []
    top_pitchers: list[dict[str, Any]] = []

    try:
        hs = statsapi.get(
            "teams_stats",
            {"season": season, "sportIds": 1, "stats": "season", "group": "hitting", "teamIds": team_id},
        )
        if hs.get("stats") and hs["stats"][0].get("splits"):
            hitting_stat = hs["stats"][0]["splits"][0].get("stat", {})
    except Exception:
        pass

    try:
        ps = statsapi.get(
            "teams_stats",
            {"season": season, "sportIds": 1, "stats": "season", "group": "pitching", "teamIds": team_id},
        )
        if ps.get("stats") and ps["stats"][0].get("splits"):
            pitching_stat = ps["stats"][0]["splits"][0].get("stat", {})
    except Exception:
        pass

    try:
        roster_raw = statsapi.get(
            "team_roster",
            {
                "teamId": team_id,
                "season": season,
                "rosterType": "fullSeason",
                "hydrate": f"person(stats(type=season,season={season},group=[hitting,pitching]))",
            },
        )
        hitters_buf = []
        pitchers_buf = []
        for entry in roster_raw.get("roster", []):
            person = entry.get("person", {})
            pid = int(person.get("id", 0) or 0)
            pos = sanitize_text(entry.get("position", {}).get("abbreviation", ""), max_len=16)
            ko_name = KOREAN_PLAYERS.get(pid)
            full_name = sanitize_text(person.get("fullName", ""), max_len=60)
            for st_block in person.get("stats", []):
                grp = st_block.get("group", {}).get("displayName", "")
                splits = st_block.get("splits", [])
                if not splits:
                    continue
                stat = splits[0].get("stat", {})
                if grp == "hitting" and int(stat.get("plateAppearances", 0) or 0) >= 150:
                    hitters_buf.append(
                        {
                            "person_id": pid,
                            "name": full_name,
                            "name_ko": ko_name,
                            "position": pos,
                            "avg": sanitize_text(stat.get("avg", ".000"), max_len=12),
                            "hr": int(stat.get("homeRuns", 0) or 0),
                            "rbi": int(stat.get("rbi", 0) or 0),
                            "ops": sanitize_text(stat.get("ops", ".000"), max_len=12),
                            "ops_num": float(stat.get("ops", "0") or 0),
                            "sb": int(stat.get("stolenBases", 0) or 0),
                        }
                    )
                elif grp == "pitching" and float(stat.get("inningsPitched", "0") or 0) >= 40:
                    pitchers_buf.append(
                        {
                            "person_id": pid,
                            "name": full_name,
                            "name_ko": ko_name,
                            "position": pos,
                            "era": sanitize_text(stat.get("era", "-"), max_len=12),
                            "era_num": float(stat.get("era", "99") or 99),
                            "w": int(stat.get("wins", 0) or 0),
                            "l": int(stat.get("losses", 0) or 0),
                            "so": int(stat.get("strikeOuts", 0) or 0),
                            "sv": int(stat.get("saves", 0) or 0),
                            "ip": sanitize_text(stat.get("inningsPitched", "0.0"), max_len=12),
                            "whip": sanitize_text(stat.get("whip", "-"), max_len=12),
                        }
                    )
        top_hitters = sorted(hitters_buf, key=lambda x: (-x["ops_num"], -x["hr"]))[:6]
        top_pitchers = sorted(pitchers_buf, key=lambda x: (x["era_num"], -x["so"]))[:6]
    except Exception:
        pass

    profile = {
        "hitting": {
            "avg": sanitize_text(hitting_stat.get("avg", "-"), max_len=12),
            "ops": sanitize_text(hitting_stat.get("ops", "-"), max_len=12),
            "hr": hitting_stat.get("homeRuns", 0),
            "runs": hitting_stat.get("runs", 0),
            "hits": hitting_stat.get("hits", 0),
            "sb": hitting_stat.get("stolenBases", 0),
        },
        "pitching": {
            "era": sanitize_text(pitching_stat.get("era", "-"), max_len=12),
            "whip": sanitize_text(pitching_stat.get("whip", "-"), max_len=12),
            "so": pitching_stat.get("strikeOuts", 0),
            "saves": pitching_stat.get("saves", 0),
            "shutouts": pitching_stat.get("shutouts", 0),
        },
        "top_hitters": top_hitters,
        "top_pitchers": top_pitchers,
    }
    cache.set(cache_key, profile, ttl_seconds=1800)
    return profile


def get_postseason(season: int | None = None, refresh: bool = False) -> dict[str, Any]:
    validate_bool("refresh", refresh)
    year = resolve_season(season)
    key = f"postseason:{year}"
    data = None if _should_bypass_cache(key, refresh) else cache.get(key)
    if data is None:
        data = schedule.postseason(year)
        cache.set(key, data, ttl_seconds=LIVE_CACHE_TTL_SECONDS)
    return with_season_note(data, season)


def _team_id(value: str | int) -> int:
    if isinstance(value, int):
        return resolve_team_id(validate_int_range("team", value, 1, 999))
    return resolve_team_id(validate_text_len("team", value, 80))


def compare_teams(
    team: str | int,
    opponent: str | int,
    season: int | None = None,
    refresh: bool = False,
    game_type: str = "R",
) -> dict[str, Any]:
    validate_bool("refresh", refresh)
    team_id, opponent_id = _team_id(team), _team_id(opponent)
    if team_id == opponent_id:
        raise InputError("상대전적은 서로 다른 두 구단을 지정하세요.")
    year = resolve_season(season, game_type)
    key = f"head_to_head:{year}:{game_type}:{team_id}:{opponent_id}"
    data = None if _should_bypass_cache(key, refresh) else cache.get(key)
    if data is None:
        data = schedule.head_to_head(team_id, opponent_id, year, game_type)
        cache.set(key, data, ttl_seconds=STANDINGS_CACHE_TTL_SECONDS)
    return with_season_note(data, season)


def get_team_recaps(
    team: int | str,
    season: int | None = None,
    month: int | None = None,
    limit: int | None = None,
    include_upcoming: bool = False,
    game_type: str | None = None,
) -> dict[str, Any]:
    """예정 경기 옵션은 선발 프리뷰만 조회한다. 종료 경기 리캡은 기본 10경기다."""
    team_id = _team_id(team)
    team_meta = get_team_meta(team_id)
    validate_bool("include_upcoming", include_upcoming)
    if game_type is not None:
        validate_game_type(game_type)
    if month is not None:
        month = validate_int_range("month", month, 2, 11)
    target_limit = (5 if include_upcoming else 10) if limit is None else validate_int_range(
        "limit", limit, 1, 5 if include_upcoming else 15
    )
    requested_season = season
    season = resolve_season(
        season, game_type or "R", upcoming=include_upcoming, include_playoffs=game_type is None,
    )
    if include_upcoming:
        key = f"upcoming:{season}:{team_id}:{month}:{game_type}:{mlb_today()}"
        upcoming = cache.get(key)
        if upcoming is None:
            upcoming = schedule.upcoming(team_id, season, month, game_type, 5)
            cache.set(key, upcoming, ttl_seconds=LIVE_CACHE_TTL_SECONDS)
        return {"season": season, "team": team_meta, "month": month, "game_type": game_type,
                "upcoming": upcoming[:target_limit]}

    standing_row, profile = None, {}
    if game_type != "S":
        standings = get_standings(season=season, view="all", league="all")
        standing_row = standings.get("by_team", {}).get(str(team_id))
        profile = _fetch_team_season_profile(team_id, season=season)

    params: dict[str, Any] = {"season": season, "teamId": team_id, "gameTypes": game_type or "R,F,D,L,W"}
    if month is not None:
        params["startDate"] = f"{season}-{month:02d}-01"
        params["endDate"] = (datetime.date(season, month + 1, 1) - datetime.timedelta(days=1)).isoformat()
    sched_cache_key = f"team_sched_v3:{season}:{team_id}:{month}:{game_type}"
    sched = cache.get(sched_cache_key)
    if sched is None:
        games, linescores = schedule.fetch_schedule(**params)
        sched = [{**g, "linescore": linescores.get(g["game_id"])} for g in games if g["status"] in FINAL_STATUSES]
        cache.set(sched_cache_key, sched, ttl_seconds=STANDINGS_CACHE_TTL_SECONDS)
    selected_games = sched[-target_limit:][::-1]

    def _build_one(g: dict[str, Any]) -> dict[str, Any]:
        gid = g["game_id"]
        box, scoring = _fetch_game_artifacts(gid, True)
        analyzed = analyze_game(g, box, g.get("linescore"), scoring)
        is_home = analyzed["home"]["id"] == team_id
        team_recap = analyzed["home_recap"] if is_home else analyzed["away_recap"]
        opp_info = analyzed["away"] if is_home else analyzed["home"]
        team_score = analyzed["home"]["score"] if is_home else analyzed["away"]["score"]
        opp_score = analyzed["away"]["score"] if is_home else analyzed["home"]["score"]
        return {
            "game_id": gid,
            "game_date": analyzed["game_date"],
            "game_datetime": analyzed["game_datetime"],
            "game_datetime_kst": analyzed["game_datetime_kst"],
            "game_type_ko": analyzed["game_type_ko"],
            "is_home": is_home,
            "home_away_label": "홈" if is_home else "원정",
            "team_score": team_score,
            "opp_score": opp_score,
            "opponent": {
                "id": opp_info["id"],
                "abbr": opp_info["abbr"],
                "name_ko": opp_info["name_ko"],
                "short_ko": opp_info["short_ko"],
            },
            "issue_tags": analyzed["issue_tags"],
            "recap": team_recap,
            "linescore": analyzed["linescore"],
        }

    futures = [_EXECUTOR.submit(_build_one, g) for g in selected_games]
    recap_items: list[dict[str, Any]] = []
    for fut in futures:
        try:
            recap_items.append(fut.result())
        except Exception:
            pass

    return with_season_note({
        "season": season,
        "month": month,
        "game_type": game_type,
        "team": team_meta,
        "standing": standing_row,
        "profile": profile,
        "total_games_in_range": len(sched),
        "recaps": recap_items,
    }, requested_season)


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(val)
    except (ValueError, TypeError, OverflowError):
        return default


def _fetch_season_players_index(season: int) -> list[dict[str, Any]]:
    """특정 시즌 MLB 등록 선수 최소 인덱스 조회 (단기 TTL 캐시, 사진·서술 텍스트 미포함)."""
    cache_key = f"season_players:{season}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    raw = statsapi.get(
        "sports_players",
        {
            "season": season,
            "sportId": 1,
            "fields": "people,id,fullName,firstName,lastName,currentTeam,id,primaryPosition,abbreviation",
        },
    )
    index: list[dict[str, Any]] = []
    for p in raw.get("people", []):
        pid = _safe_int(p.get("id"))
        if pid <= 0:
            continue
        full_name = sanitize_text(p.get("fullName", ""), max_len=80)
        if not full_name:
            continue
        last_name = sanitize_text(p.get("lastName", ""), max_len=40)
        team_id = _safe_int((p.get("currentTeam") or {}).get("id"))
        pos = sanitize_text((p.get("primaryPosition") or {}).get("abbreviation", ""), max_len=12)
        index.append(
            {
                "id": pid,
                "full_name": full_name,
                "norm_name": strip_accents(full_name),
                "last_norm": strip_accents(last_name),
                "team_id": team_id,
                "pos": pos,
            }
        )
    cache.set(cache_key, index, ttl_seconds=SHORT_CACHE_TTL_SECONDS)
    return index


def _search_players_in_index(query: str, index: list[dict[str, Any]]) -> list[dict[str, Any]]:
    norm_q = strip_accents(query).replace(".", " ").replace("-", " ")
    tokens = [t for t in norm_q.split() if t]
    if not tokens:
        return []
    compact_q = "".join(tokens)

    # 1차: 전체 이름 정확 일치
    exact = [
        p
        for p in index
        if p["norm_name"].replace(".", "").replace("-", "").replace(" ", "") == compact_q
    ]
    if exact:
        return exact

    # 2차: 모든 토큰 포함 매칭
    matched: list[dict[str, Any]] = []
    for p in index:
        haystack = p["norm_name"].replace(".", " ").replace("-", " ")
        if all(tok in haystack for tok in tokens):
            matched.append(p)

    # 단일 성(lastName) 검색 시 성 정확 일치가 유일하면 우선 채택
    if len(matched) > 1 and len(tokens) == 1:
        exact_last = [p for p in matched if p["last_norm"] == tokens[0]]
        if len(exact_last) == 1:
            return exact_last
    return matched


def _resolve_player_id(player: int | str, season: int) -> int:
    """선수 ID, 한글 별칭, 영문 이름을 MLB personId로 해석."""
    known = resolve_known_player_id(player)
    if known is not None:
        return known

    raw = sanitize_text(player, max_len=80)
    if raw.endswith("선수") and len(raw) > 2:
        raw = raw[:-2].strip()

    matches = _search_players_in_index(raw, _fetch_season_players_index(season))

    if len(matches) == 1:
        return validate_player_id(matches[0]["id"])
    if len(matches) > 1:
        opts = ", ".join(
            f"{m['full_name']} ({get_team_meta(m['team_id'])['abbr']}, ID: {m['id']})"
            if m["team_id"]
            else f"{m['full_name']} (ID: {m['id']})"
            for m in matches[:5]
        )
        raise InputError(
            f"'{raw}'에 해당하는 선수가 여러 명입니다: {opts}. 영문 전체 이름 또는 선수 ID로 입력해 주세요."
        )

    raise InputError(
        f"'{raw}'에 해당하는 MLB 선수를 찾을 수 없습니다. "
        "영문 이름(예: Shohei Ohtani, Aaron Judge), 주요 한글명(예: 오타니, 이정후) 또는 선수 ID(예: 660271)를 입력해 주세요."
    )


def _extract_hitting_stat(stat: dict[str, Any]) -> dict[str, Any]:
    return {
        "g": _safe_int(stat.get("gamesPlayed")),
        "pa": _safe_int(stat.get("plateAppearances")),
        "ab": _safe_int(stat.get("atBats")),
        "r": _safe_int(stat.get("runs")),
        "h": _safe_int(stat.get("hits")),
        "doubles": _safe_int(stat.get("doubles")),
        "triples": _safe_int(stat.get("triples")),
        "hr": _safe_int(stat.get("homeRuns")),
        "rbi": _safe_int(stat.get("rbi")),
        "sb": _safe_int(stat.get("stolenBases")),
        "cs": _safe_int(stat.get("caughtStealing")),
        "sb_pct": sanitize_text(stat.get("stolenBasePercentage", "-"), max_len=12),
        "bb": _safe_int(stat.get("baseOnBalls")),
        "ibb": _safe_int(stat.get("intentionalWalks")),
        "hbp": _safe_int(stat.get("hitByPitch")),
        "so": _safe_int(stat.get("strikeOuts")),
        "gidp": _safe_int(stat.get("groundIntoDoublePlay")),
        "tb": _safe_int(stat.get("totalBases")),
        "avg": sanitize_text(stat.get("avg", ".000"), max_len=12),
        "obp": sanitize_text(stat.get("obp", ".000"), max_len=12),
        "slg": sanitize_text(stat.get("slg", ".000"), max_len=12),
        "ops": sanitize_text(stat.get("ops", ".000"), max_len=12),
        "babip": sanitize_text(stat.get("babip", "-"), max_len=12),
        "ab_per_hr": sanitize_text(stat.get("atBatsPerHomeRun", "-"), max_len=12),
    }


def _extract_pitching_stat(stat: dict[str, Any]) -> dict[str, Any]:
    return {
        "g": _safe_int(stat.get("gamesPlayed")),
        "gs": _safe_int(stat.get("gamesStarted")),
        "w": _safe_int(stat.get("wins")),
        "l": _safe_int(stat.get("losses")),
        "win_pct": sanitize_text(stat.get("winPercentage", "-"), max_len=12),
        "sv": _safe_int(stat.get("saves")),
        "svo": _safe_int(stat.get("saveOpportunities")),
        "hld": _safe_int(stat.get("holds")),
        "bs": _safe_int(stat.get("blownSaves")),
        "cg": _safe_int(stat.get("completeGames")),
        "sho": _safe_int(stat.get("shutouts")),
        "era": sanitize_text(stat.get("era", "-"), max_len=12),
        "ip": sanitize_text(stat.get("inningsPitched", "0.0"), max_len=12),
        "h": _safe_int(stat.get("hits")),
        "r": _safe_int(stat.get("runs")),
        "er": _safe_int(stat.get("earnedRuns")),
        "hr": _safe_int(stat.get("homeRuns")),
        "bb": _safe_int(stat.get("baseOnBalls")),
        "ibb": _safe_int(stat.get("intentionalWalks")),
        "hbp": _safe_int(stat.get("hitBatsmen") if stat.get("hitBatsmen") is not None else stat.get("hitByPitch")),
        "so": _safe_int(stat.get("strikeOuts")),
        "whip": sanitize_text(stat.get("whip", "-"), max_len=12),
        "baa": sanitize_text(stat.get("avg", "-"), max_len=12),
        "obp": sanitize_text(stat.get("obp", "-"), max_len=12),
        "slg": sanitize_text(stat.get("slg", "-"), max_len=12),
        "ops": sanitize_text(stat.get("ops", "-"), max_len=12),
        "k_per_9": sanitize_text(stat.get("strikeoutsPer9Inn", "-"), max_len=12),
        "bb_per_9": sanitize_text(stat.get("walksPer9Inn", "-"), max_len=12),
        "k_bb": sanitize_text(stat.get("strikeoutWalkRatio", "-"), max_len=12),
        "h_per_9": sanitize_text(stat.get("hitsPer9Inn", "-"), max_len=12),
        "hr_per_9": sanitize_text(stat.get("homeRunsPer9", "-"), max_len=12),
        "pitches": _safe_int(stat.get("numberOfPitches")),
        "strikes": _safe_int(stat.get("strikes")),
        "strike_pct": sanitize_text(stat.get("strikePercentage", "-"), max_len=12),
        "pitches_per_ip": sanitize_text(stat.get("pitchesPerInning", "-"), max_len=12),
        "wp": _safe_int(stat.get("wildPitches")),
        "bk": _safe_int(stat.get("balks")),
    }


def _select_season_split(
    splits: list[dict[str, Any]],
    game_type: str,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """해당 경기 유형의 합계 split과 소속팀 목록을 추출 (시즌 중 트레이드 대응)."""
    matching = [sp for sp in splits if sp.get("gameType") == game_type]
    if not matching and game_type == "R":
        matching = [sp for sp in splits if not sp.get("gameType")]
    if not matching:
        return None, []

    teams: list[dict[str, Any]] = []
    seen_team_ids: set[int] = set()
    for sp in matching:
        t = sp.get("team")
        if isinstance(t, dict) and t.get("id"):
            tid = _safe_int(t.get("id"))
            if tid and tid not in seen_team_ids:
                seen_team_ids.add(tid)
                tmeta = get_team_meta(tid, sanitize_text(t.get("name", ""), max_len=60))
                teams.append(
                    {
                        "id": tid,
                        "abbr": str(tmeta["abbr"]),
                        "name_ko": str(tmeta["name_ko"]),
                        "short_ko": str(tmeta["short_ko"]),
                    }
                )

    # 트레이드 선수(numTeams 포함 또는 team 없는 합계 행)가 있으면 합계 split 우선 선택
    total_split = next((sp for sp in matching if sp.get("numTeams")), None)
    if total_split is None and len(matching) > 1:
        total_split = next((sp for sp in matching if not sp.get("team")), None)
    if total_split is None:
        total_split = matching[0]

    return total_split, teams


def _game_log(
    rows: list[dict[str, Any]], group: str, game_type: str, limit: int,
) -> list[dict[str, Any]]:
    """시즌 누적 비율과 중계 요약은 제외하고 실제 출전 경기별 기록만 남긴다."""
    games = []
    # 같은 날짜 더블헤더는 API의 차전 순서를 역순으로 유지한다.
    for row in reversed(rows):
        if row.get("gameType", "R") != game_type:
            continue
        stat = row["stat"]
        if not _safe_int(stat.get("gamesPlayed", 1)):
            continue
        try:
            date = validate_date_str(row.get("date"))
            game_id = validate_game_id((row.get("game") or {}).get("gamePk"))
        except ValueError:
            continue
        if group == "hitting":
            hitting = _extract_hitting_stat(stat)
            counts = {k: hitting[k] for k in ("pa", "ab", "h", "r", "hr", "rbi", "sb", "bb", "so", "hbp", "tb")}
            counts["sf"] = _safe_int(stat.get("sacFlies"))
            if stat.get("totalBases") is None:
                counts["tb"] = hitting["h"] + hitting["doubles"] + 2 * hitting["triples"] + 3 * hitting["hr"]
        else:
            pitching = _extract_pitching_stat(stat)
            counts = {k: pitching[k] for k in ("ip", "h", "r", "er", "hr", "bb", "so", "w", "l", "sv", "pitches")}
        opponent_id = _safe_int((row.get("opponent") or {}).get("id"))
        games.append({
            "date": date,
            "game_id": game_id,
            "opponent": get_team_meta(opponent_id)["abbr"] if opponent_id else "-",
            "is_home": row.get("isHome") if isinstance(row.get("isHome"), bool) else None,
            "stat": counts,
        })
    games.sort(key=lambda game: game["date"], reverse=True)
    return games[:limit]


def _player_summary(
    person_id: int,
    person: dict[str, Any],
    season: int,
    game_type: str,
    postseason: bool,
    log_limit: int,
    splits: bool,
) -> dict[str, Any]:
    """선수별 승격·트레이드·투타 겸업을 고려해 시즌, 일지, 상황별 통계를 분리한다."""
    blocks: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for block in person.get("stats") or []:
        group = (block.get("group") or {}).get("displayName")
        kind = (block.get("type") or {}).get("displayName", "season")
        if group not in ("hitting", "pitching") or kind not in ("season", "gameLog", "statSplits"):
            continue
        blocks.setdefault((group, kind), []).extend(
            row for row in block.get("splits") or []
            if str(row.get("season", season)) == str(season) and isinstance(row.get("stat"), dict)
        )

    current = person.get("currentTeam") or {}
    cur_id = _safe_int(current.get("id"))
    cur_team = get_team_meta(
        cur_id,
        sanitize_text(current.get("name"), max_len=60),
        sanitize_text(current.get("abbreviation"), max_len=12),
    ) if cur_id else None
    position = person.get("primaryPosition") or {}
    profile = {
        "person_id": person_id,
        "full_name": sanitize_text(person.get("fullName"), max_len=80),
        "name_ko": PLAYER_KO_NAMES.get(person_id),
        "is_korean": person_id in KOREAN_PLAYERS,
        "primary_number": sanitize_text(person.get("primaryNumber"), max_len=8),
        "position": sanitize_text(position.get("abbreviation"), max_len=12),
        "position_name": sanitize_text(position.get("name"), max_len=40),
        "bat_side": sanitize_text((person.get("batSide") or {}).get("code"), max_len=4),
        "pitch_hand": sanitize_text((person.get("pitchHand") or {}).get("code"), max_len=4),
        "age": _safe_int(person.get("currentAge")) or None,
        "active": person.get("active") is True,
        "current_team": {k: cur_team[k] for k in ("id", "abbr", "name_ko", "short_ko")} if cur_team else None,
    }
    payload: dict[str, Any] = {
        "season": season,
        "game_type": game_type,
        "include_postseason": postseason,
        "player": profile,
        "regular_season": None,
        "postseason": None,
    }
    extractors = {"hitting": _extract_hitting_stat, "pitching": _extract_pitching_stat}
    sections = {game_type: "spring_training" if game_type == "S" else "regular_season"}
    if postseason:
        sections["P"] = "postseason"
    for code, section in sections.items():
        totals: dict[str, Any] = {"teams": [], "hitting": None, "pitching": None}
        for group, extract in extractors.items():
            row, teams = _select_season_split(blocks.get((group, "season"), []), code)
            if row:
                totals[group] = extract(row["stat"])
                totals["teams"].extend(team for team in teams if team not in totals["teams"])
                if code == game_type and row["stat"].get("age") is not None:
                    profile["age"] = _safe_int(row["stat"]["age"])
        payload[section] = totals

    if log_limit:
        payload["recent"] = {
            group: _game_log(blocks.get((group, "gameLog"), []), group, game_type, log_limit)
            for group in extractors
        }
    if splits:
        payload["splits"] = {"hitting": [], "pitching": []}
        for group, extract in extractors.items():
            rows = blocks.get((group, "statSplits"), [])
            for code, label in player_form.SPLIT_LABELS.items():
                matching = [r for r in rows if (r.get("split") or {}).get("code") == code]
                row, _ = _select_season_split(matching, game_type)
                if row:
                    if group == "pitching" and code in ("vl", "vr"):
                        label = "좌타자 상대" if code == "vl" else "우타자 상대"
                    payload["splits"][group].append({"code": code, "label": label, "stat": extract(row["stat"])})
    return payload


def _get_people(
    ids: list[int],
    season: int,
    game_type: str,
    refresh: bool,
    *,
    postseason: bool = False,
    log_limit: int = 0,
    splits: bool = False,
    allow_missing: bool = False,
) -> list[dict[str, Any]]:
    """조회 순서와 화면에 표시할 경기 수가 달라도 동일한 people 요청의 캐시를 재사용한다."""
    canonical = ",".join(map(str, sorted(ids)))
    key = f"people:{season}:{game_type}:{int(postseason)}:{log_limit}:{int(splits)}:{canonical}"
    saved = None if _should_bypass_cache(key, refresh) else cache.get(key)
    if saved is None:
        raw = statsapi.get("people", {
            "personIds": ids[0] if len(ids) == 1 else canonical,
            "hydrate": player_form.hydrate(season, game_type, postseason, log_limit, splits),
        })
        people = {_safe_int(p.get("id")): p for p in raw.get("people") or []}
        saved = {
            str(pid): _player_summary(pid, people[pid], season, game_type, postseason, log_limit, splits)
            for pid in ids if pid in people
        }
        ttl = SHORT_CACHE_TTL_SECONDS if season < datetime.date.today().year else STANDINGS_CACHE_TTL_SECONDS
        if saved:
            cache.set(key, saved, ttl_seconds=ttl)
    result = []
    for pid in ids:
        if str(pid) in saved:
            result.append(saved[str(pid)])
        elif allow_missing:
            # 명단에서 빠진 선수도 현황판에 남긴다. 부상·휴식 등 결장 원인은 추정하지 않는다.
            missing = _player_summary(pid, {}, season, game_type, postseason, log_limit, splits)
            missing["unavailable"] = True
            result.append(missing)
        else:
            raise InputError(f"선수 ID {pid} 정보를 MLB Stats API에서 찾을 수 없습니다.")
    return result


def get_player_stats(
    player: int | str,
    season: int | None = None,
    include_postseason: bool = True,
    refresh: bool = False,
    recent: int | None = None,
    splits: bool = False,
    game_type: str = "R",
) -> dict[str, Any]:
    """시즌 성적과 선택한 출전 일지·상황별 성적을 단일 people 요청으로 조회한다."""
    if isinstance(player, str):
        player = validate_text_len("player", player, 80)
    else:
        player = validate_player_id(player)
    if recent is not None:
        recent = validate_int_range("recent", recent, 1, 15)
    validate_bool("include_postseason", include_postseason)
    validate_bool("refresh", refresh)
    validate_bool("splits", splits)
    requested_season = season
    season = resolve_season(season, game_type)
    person_id = _resolve_player_id(player, season)
    # MLB API는 [R,P] statSplits에 서로 다른 경기 유형을 같은 코드로 중복 표기하기도 한다.
    postseason = include_postseason and game_type == "R" and not splits
    [data] = _get_people(
        [person_id], season, game_type, refresh,
        postseason=postseason, log_limit=15 if recent else 0, splits=splits,
    )
    result = dict(data)
    if recent:
        result["recent"] = {group: games[:recent] for group, games in data["recent"].items()}
        result["pace"] = {group: player_form.recent_form(games, group) for group, games in data["recent"].items()}
    if splits and include_postseason and game_type == "R":
        result["postseason_note"] = "상황별 성적은 정규시즌 기준입니다. 포스트시즌 합계는 스플릿 옵션을 빼고 조회하세요."
    return with_season_note(result, requested_season)


def get_koreans(
    season: int | None = None, refresh: bool = False, game_type: str = "R",
) -> dict[str, Any]:
    """추적 명단의 시즌 성적과 투타별 마지막 출전을 한 번에 조회한다."""
    validate_bool("refresh", refresh)
    year = resolve_season(season, game_type)
    players = _get_people(list(KOREAN_PLAYERS), year, game_type, refresh, log_limit=1, allow_missing=True)
    return with_season_note({"season": year, "game_type": game_type, "players": players}, season)


def compare_players(
    players: list[str], season: int | None = None, refresh: bool = False, game_type: str = "R",
) -> dict[str, Any]:
    """서로 다른 2~4명의 투타 성적을 입력 순서대로 반환한다."""
    players = validate_player_list(players)
    validate_bool("refresh", refresh)
    year = resolve_season(season, game_type)
    ids = [_resolve_player_id(player, year) for player in players]
    if len(ids) != len(set(ids)):
        raise InputError("같은 선수를 두 번 비교할 수 없습니다.")
    comparisons = _get_people(ids, year, game_type, refresh)
    return with_season_note({"season": year, "game_type": game_type, "players": comparisons}, season)

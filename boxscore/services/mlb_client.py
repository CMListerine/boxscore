"""toddrob99/MLB-StatsAPI 래퍼 서비스 — HTTP 타임아웃, 보수적 동시성(non-bulk), refresh 쿨다운 및 단기 TTL 캐시."""

from __future__ import annotations

import atexit
import datetime
import functools
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import statsapi

from boxscore.core.cache import cache
from boxscore.core.constants import (
    DEFAULT_FALLBACK_DATE,
    DIVISION_META,
    DIVISION_ORDER,
    FACTUAL_BOX_INFO_LABELS,
    HITTING_LEADER_CATEGORIES,
    KOREAN_PLAYERS,
    LEGAL_NOTICE,
    LIVE_CACHE_TTL_SECONDS,
    PITCHING_LEADER_CATEGORIES,
    PLAYER_KO_NAMES,
    QUICK_DATES,
    SEASON_END,
    SEASON_START,
    SEASON_YEAR,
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
    sanitize_text,
    validate_date_str,
    validate_game_id,
    validate_int_range,
    validate_player_id,
    validate_season,
    validate_text_len,
)
from boxscore.services.summarizer import (
    FINAL_STATUSES,
    analyze_game,
    classify_scoring_event_ko,
    format_full_boxscore,
)

# 모든 MLB Stats API HTTP 호출에 강제 적용할 (connect, read) 타임아웃(초)
DEFAULT_HTTP_TIMEOUT: tuple[int, int] = (5, 15)
# refresh=True 반복 호출 시 최소 쿨다운(초) — non-bulk 원칙 및 자가 과부하 방지
REFRESH_COOLDOWN_SECONDS = 30

# 보수적 동시성 제한 (non-bulk 이용 원칙 준수)
_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="boxscore-mlb")
atexit.register(_EXECUTOR.shutdown, wait=False)

_REFRESH_LOCK = threading.Lock()
_LAST_REFRESH_AT: dict[str, float] = {}


def _install_statsapi_timeout() -> None:
    """statsapi.get()에 기본 HTTP 타임아웃(5s connect / 15s read)을 멱등적으로 주입."""
    if getattr(statsapi.get, "_boxscore_timeout_wrapped", False):
        return
    orig_get = statsapi.get

    @functools.wraps(orig_get)
    def _timed_get(endpoint: str, params: dict[str, Any] | None = None, force: bool = False, *, request_kwargs: dict[str, Any] | None = None) -> Any:
        merged_kwargs: dict[str, Any] = {"timeout": DEFAULT_HTTP_TIMEOUT}
        if request_kwargs:
            merged_kwargs.update(request_kwargs)
        return orig_get(endpoint, params or {}, force=force, request_kwargs=merged_kwargs)

    setattr(_timed_get, "_boxscore_timeout_wrapped", True)
    statsapi.get = _timed_get


_install_statsapi_timeout()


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
    sanitized = dict(box)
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
                    "inning": abt.get("inning"),
                    "halfInning": abt.get("halfInning", ""),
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


def _fetch_schedule_with_linescores(date_str: str) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    """statsapi.schedule + hydrate된 linescore 맵을 조회."""
    sched = statsapi.schedule(date=date_str)
    linescores: dict[int, dict[str, Any]] = {}
    try:
        raw = statsapi.get(
            "schedule",
            {"date": date_str, "sportId": 1, "hydrate": "linescore"},
        )
        for d in raw.get("dates", []):
            for g in d.get("games", []):
                pk = g.get("gamePk")
                if pk and g.get("linescore"):
                    linescores[int(pk)] = g["linescore"]
    except Exception:
        pass
    return sched, linescores


def _fetch_game_artifacts(game_id: int, is_final: bool) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """단일 경기의 정제된 boxscore와 scoring(원문 문장 제외)을 단기 TTL 캐시 우선 조회."""
    cache_key = f"game_raw:{game_id}"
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


def _get_active_season_dates(season: int = SEASON_YEAR) -> list[str]:
    """해당 시즌 경기가 있는 날짜 목록(정렬됨)을 단기 캐시."""
    season = validate_season(season)
    cache_key = f"season_dates:{season}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        raw = statsapi.get(
            "schedule",
            {
                "startDate": f"{season}-03-01",
                "endDate": f"{season}-11-10",
                "sportId": 1,
                "fields": "dates,date,totalGames",
            },
        )
        dates = sorted(
            d["date"]
            for d in raw.get("dates", [])
            if d.get("totalGames", 0) > 0 and d.get("date")
        )
        if dates:
            cache.set(cache_key, dates, ttl_seconds=3600 * 6)
            return dates
    except Exception:
        pass
    return []


def get_meta() -> dict[str, Any]:
    """시즌 메타, 기본 날짜, 30개 팀 목록, 코리안 리거, 리더 부문 및 법적 고지 반환."""
    today = datetime.date.today().isoformat()
    active_dates = _get_active_season_dates(SEASON_YEAR)

    if today in active_dates:
        default_date = today
        default_date_note = f"오늘({today}) 경기 기준"
    else:
        default_date = DEFAULT_FALLBACK_DATE
        default_date_note = (
            f"오늘({today})은 정규 일정이 없어 {SEASON_YEAR} 정규시즌 최종일({DEFAULT_FALLBACK_DATE}) 기준으로 표시합니다."
        )

    teams_list = [get_team_meta(tid) for tid in sorted(TEAMS_META.keys(), key=lambda i: TEAMS_META[i]["name_ko"])]
    return {
        "season": SEASON_YEAR,
        "season_start": SEASON_START,
        "season_end": SEASON_END,
        "today": today,
        "default_date": default_date,
        "default_date_note": default_date_note,
        "quick_dates": QUICK_DATES,
        "divisions": [DIVISION_META[d] for d in DIVISION_ORDER],
        "teams": teams_list,
        "korean_players": [{"person_id": pid, "name_ko": name} for pid, name in KOREAN_PLAYERS.items()],
        "hitting_categories": HITTING_LEADER_CATEGORIES,
        "pitching_categories": PITCHING_LEADER_CATEGORIES,
        "legal_notice": LEGAL_NOTICE,
    }


def _find_adjacent_dates(date_str: str) -> tuple[str | None, str | None]:
    year = int(date_str[:4])
    dates = _get_active_season_dates(year)
    if not dates:
        try:
            dt = datetime.date.fromisoformat(date_str)
            return (dt - datetime.timedelta(days=1)).isoformat(), (dt + datetime.timedelta(days=1)).isoformat()
        except ValueError:
            return None, None
    prev_d = None
    next_d = None
    for d in dates:
        if d < date_str:
            prev_d = d
        elif d > date_str:
            next_d = d
            break
    return prev_d, next_d


def get_daily_summary(
    date_str: str | None = None,
    refresh: bool = False,
    korean_only: bool = False,
) -> dict[str, Any]:
    """특정 날짜(미지정 시 기본 경기일)의 전체 경기 박스스코어 분석, 팀별 요점, 이슈 경기 순위 반환."""
    resolved_note: str | None = None
    if not date_str or date_str.strip().lower() == "today":
        meta = get_meta()
        target_date = meta["default_date"]
        resolved_note = meta["default_date_note"]
    else:
        target_date = validate_date_str(date_str)

    cache_key = f"daily_summary:{target_date}"
    payload: dict[str, Any] | None = None
    if not _should_bypass_cache(cache_key, refresh):
        payload = cache.get(cache_key)

    if payload is None:
        sched, linescores = _fetch_schedule_with_linescores(target_date)
        prev_date, next_date = _find_adjacent_dates(target_date)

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
                if is_final or g.get("status") in {"In Progress", "Warmup", "Delayed", "Manager challenge"}:
                    futures[_EXECUTOR.submit(_fetch_game_artifacts, gid, is_final)] = gid

            artifacts: dict[int, tuple[dict[str, Any] | None, dict[str, Any] | None]] = {}
            for fut in as_completed(futures):
                gid = futures[fut]
                try:
                    artifacts[gid] = fut.result()
                except Exception:
                    artifacts[gid] = (None, None)

            analyzed_games: list[dict[str, Any]] = []
            for g in sched:
                gid = g["game_id"]
                box, scoring = artifacts.get(gid, (None, None))
                ls = linescores.get(gid)
                analyzed_games.append(analyze_game(g, box, ls, scoring))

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
    return result


def get_game_detail(game_id: int) -> dict[str, Any]:
    """단일 경기의 전체 박스스코어, 라인스코어, 사실 기반 한국어 득점 흐름 및 팀별 요점 반환."""
    game_id = validate_game_id(game_id)
    cache_key = f"game_detail:{game_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    sched = statsapi.schedule(game_id=game_id)
    if not sched:
        raise ValueError(f"경기(game_id={game_id})를 찾을 수 없습니다.")
    game_sched = sched[0]
    is_final = game_sched.get("status") in FINAL_STATUSES

    box, scoring = _fetch_game_artifacts(game_id, is_final)
    linescore = None
    try:
        linescore = statsapi.get("game_linescore", {"gamePk": game_id})
    except Exception:
        linescore = None

    summary = analyze_game(game_sched, box, linescore, scoring)
    detail = format_full_boxscore(summary, box, scoring)

    cache.set(cache_key, detail, ttl_seconds=SHORT_CACHE_TTL_SECONDS if is_final else LIVE_CACHE_TTL_SECONDS)
    return detail


def get_standings(
    season: int = SEASON_YEAR,
    view: str = "all",
    league: str = "all",
    refresh: bool = False,
) -> dict[str, Any]:
    """시즌 지구별 / 와일드카드 / 전체 순위 데이터 조회."""
    season = validate_season(season)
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

    norm_league = league.upper() if league.upper() in ("AL", "NL") else "ALL"
    norm_view = view.lower() if view.lower() in ("all", "divisions", "wildcard", "overall") else "all"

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
    return payload


def get_leaders(
    season: int = SEASON_YEAR,
    group: str = "hitting",
    league: str = "all",
    category: str | None = None,
    limit: int = 10,
    refresh: bool = False,
) -> dict[str, Any]:
    """시즌 타자/투수 개인별 부문 순위 (전체 / AL / NL, 선택적 단일 부문 필터)."""
    season = validate_season(season)
    validated_limit = validate_int_range("limit", limit, 3, 50)
    validated_cat = validate_text_len("category", category, 40) if category is not None else None

    norm_group = "pitching" if group.lower() == "pitching" else "hitting"
    norm_league = league.upper() if league.upper() in ("AL", "NL") else "ALL"
    selected_cat = resolve_leader_category(validated_cat, norm_group) if validated_cat else None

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
        return {
            **base,
            "categories": [c for c in base["categories"] if c["key"] == selected_cat["key"]],
        }
    return base


def _fetch_team_season_profile(team_id: int, season: int = SEASON_YEAR) -> dict[str, Any]:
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


def get_team_recaps(
    team: int | str,
    season: int = SEASON_YEAR,
    month: int | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """특정 팀(ID/약어/한글명/영문명)의 시즌 성적, 핵심 선수, 경기별 박스스코어 요점 타임라인."""
    if isinstance(team, str):
        team = validate_text_len("team", team, 80)
    season = validate_season(season)
    target_limit = validate_int_range("limit", limit, 1, 15)
    if month is not None:
        month = validate_int_range("month", month, 3, 10)

    team_id = resolve_team_id(team)
    team_meta = get_team_meta(team_id)
    standings = get_standings(season=season, view="all", league="all")
    standing_row = standings.get("by_team", {}).get(str(team_id))
    profile = _fetch_team_season_profile(team_id, season=season)

    if month is not None:
        start_d = f"{season}-{month:02d}-01"
        if month == 10:
            end_d = f"{season}-10-31"
        else:
            next_m = datetime.date(season, month + 1, 1) - datetime.timedelta(days=1)
            end_d = next_m.isoformat()
    else:
        start_d = f"{season}-03-20"
        end_d = f"{season}-11-05"

    sched_cache_key = f"team_sched:{season}:{team_id}:{start_d}:{end_d}"
    sched = cache.get(sched_cache_key)
    if sched is None:
        sched = statsapi.schedule(start_date=start_d, end_date=end_d, team=team_id)
        cache.set(sched_cache_key, sched, ttl_seconds=STANDINGS_CACHE_TTL_SECONDS)

    final_games = [g for g in sched if g.get("status") in FINAL_STATUSES]
    selected_games = list(reversed(final_games))[:target_limit]

    def _build_one(g: dict[str, Any]) -> dict[str, Any]:
        gid = g["game_id"]
        box, scoring = _fetch_game_artifacts(gid, True)
        ls_key = f"linescore:{gid}"
        ls = cache.get(ls_key)
        if ls is None:
            try:
                ls = statsapi.get("game_linescore", {"gamePk": gid})
                cache.set(ls_key, ls, ttl_seconds=SHORT_CACHE_TTL_SECONDS)
            except Exception:
                ls = None
        analyzed = analyze_game(g, box, ls, scoring)
        is_home = analyzed["home"]["id"] == team_id
        team_recap = analyzed["home_recap"] if is_home else analyzed["away_recap"]
        opp_info = analyzed["away"] if is_home else analyzed["home"]
        team_score = analyzed["home"]["score"] if is_home else analyzed["away"]["score"]
        opp_score = analyzed["away"]["score"] if is_home else analyzed["home"]["score"]
        return {
            "game_id": gid,
            "game_date": analyzed["game_date"],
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

    return {
        "season": season,
        "month": month,
        "team": team_meta,
        "standing": standing_row,
        "profile": profile,
        "total_games_in_range": len(final_games),
        "recaps": recap_items,
    }


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(val)
    except (ValueError, TypeError):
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
    if not matches and season != SEASON_YEAR:
        matches = _search_players_in_index(raw, _fetch_season_players_index(SEASON_YEAR))

    if len(matches) == 1:
        return int(matches[0]["id"])
    if len(matches) > 1:
        opts = ", ".join(
            f"{m['full_name']} ({get_team_meta(m['team_id'])['abbr']}, ID: {m['id']})"
            if m["team_id"]
            else f"{m['full_name']} (ID: {m['id']})"
            for m in matches[:5]
        )
        raise ValueError(
            f"'{raw}'에 해당하는 선수가 여러 명입니다: {opts}. 영문 전체 이름 또는 선수 ID로 입력해 주세요."
        )

    raise ValueError(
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
    """특정 gameType('R' 또는 'P')의 시즌 합계 split과 소속팀 목록을 추출 (시즌 중 트레이드 대응)."""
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


def get_player_stats(
    player: int | str,
    season: int = SEASON_YEAR,
    include_postseason: bool = True,
    refresh: bool = False,
) -> dict[str, Any]:
    """특정 선수의 시즌 타자·투수 성적(정규시즌 + 선택적 포스트시즌)을 단일 hydrated API 호출로 조회."""
    if isinstance(player, str):
        validated_player: int | str = validate_text_len("player", player, 80)
    else:
        validated_player = validate_player_id(player)
    season = validate_season(season)
    inc_ps = bool(include_postseason)

    person_id = _resolve_player_id(validated_player, season)
    cache_key = f"player_stats:{person_id}:{season}:{int(inc_ps)}"
    if not _should_bypass_cache(cache_key, refresh):
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    game_types = "[R,P]" if inc_ps else "R"
    hydrate = f"currentTeam,stats(group=[hitting,pitching],type=season,season={season},gameType={game_types})"
    raw = statsapi.get("people", {"personIds": person_id, "hydrate": hydrate})
    people = raw.get("people") or []
    if not people:
        raise ValueError(f"선수 ID {person_id} 정보를 MLB Stats API에서 찾을 수 없습니다.")

    person = people[0]
    full_name = sanitize_text(person.get("fullName", ""), max_len=80)
    name_ko = PLAYER_KO_NAMES.get(person_id)
    is_korean = person_id in KOREAN_PLAYERS

    cur_team_raw = person.get("currentTeam") or {}
    cur_team_id = _safe_int(cur_team_raw.get("id"))
    current_team = (
        {
            "id": cur_team_id,
            "abbr": str(get_team_meta(cur_team_id)["abbr"]),
            "name_ko": str(get_team_meta(cur_team_id)["name_ko"]),
            "short_ko": str(get_team_meta(cur_team_id)["short_ko"]),
        }
        if cur_team_id
        else None
    )

    pos_raw = person.get("primaryPosition") or {}
    bat_side = sanitize_text((person.get("batSide") or {}).get("code", ""), max_len=4)
    pitch_hand = sanitize_text((person.get("pitchHand") or {}).get("code", ""), max_len=4)

    reg_hitting: dict[str, Any] | None = None
    reg_pitching: dict[str, Any] | None = None
    ps_hitting: dict[str, Any] | None = None
    ps_pitching: dict[str, Any] | None = None
    reg_teams: list[dict[str, Any]] = []
    ps_teams: list[dict[str, Any]] = []
    season_age: int | None = None

    def _merge_teams(dst: list[dict[str, Any]], src: list[dict[str, Any]]) -> None:
        existing = {t["id"] for t in dst}
        for t in src:
            if t["id"] not in existing:
                dst.append(t)
                existing.add(t["id"])

    for st_block in person.get("stats", []):
        grp = (st_block.get("group") or {}).get("displayName", "").lower()
        splits = st_block.get("splits") or []
        if grp == "hitting":
            sp_r, teams_r = _select_season_split(splits, "R")
            if sp_r and isinstance(sp_r.get("stat"), dict):
                reg_hitting = _extract_hitting_stat(sp_r["stat"])
                _merge_teams(reg_teams, teams_r)
                if season_age is None and sp_r["stat"].get("age") is not None:
                    season_age = _safe_int(sp_r["stat"].get("age"))
            if inc_ps:
                sp_p, teams_p = _select_season_split(splits, "P")
                if sp_p and isinstance(sp_p.get("stat"), dict):
                    ps_hitting = _extract_hitting_stat(sp_p["stat"])
                    _merge_teams(ps_teams, teams_p)
        elif grp == "pitching":
            sp_r, teams_r = _select_season_split(splits, "R")
            if sp_r and isinstance(sp_r.get("stat"), dict):
                reg_pitching = _extract_pitching_stat(sp_r["stat"])
                _merge_teams(reg_teams, teams_r)
                if season_age is None and sp_r["stat"].get("age") is not None:
                    season_age = _safe_int(sp_r["stat"].get("age"))
            if inc_ps:
                sp_p, teams_p = _select_season_split(splits, "P")
                if sp_p and isinstance(sp_p.get("stat"), dict):
                    ps_pitching = _extract_pitching_stat(sp_p["stat"])
                    _merge_teams(ps_teams, teams_p)

    if season_age is None and person.get("currentAge") is not None:
        season_age = _safe_int(person.get("currentAge"))

    payload: dict[str, Any] = {
        "season": season,
        "include_postseason": inc_ps,
        "player": {
            "person_id": person_id,
            "full_name": full_name,
            "name_ko": name_ko,
            "is_korean": is_korean,
            "primary_number": sanitize_text(person.get("primaryNumber", ""), max_len=8),
            "position": sanitize_text(pos_raw.get("abbreviation", ""), max_len=12),
            "position_name": sanitize_text(pos_raw.get("name", ""), max_len=40),
            "bat_side": bat_side,
            "pitch_hand": pitch_hand,
            "age": season_age,
            "active": bool(person.get("active", False)),
            "current_team": current_team,
        },
        "regular_season": {
            "teams": reg_teams,
            "hitting": reg_hitting,
            "pitching": reg_pitching,
        },
        "postseason": (
            {
                "teams": ps_teams,
                "hitting": ps_hitting,
                "pitching": ps_pitching,
            }
            if inc_ps
            else None
        ),
    }

    ttl = SHORT_CACHE_TTL_SECONDS if season < SEASON_YEAR else STANDINGS_CACHE_TTL_SECONDS
    cache.set(cache_key, payload, ttl_seconds=ttl)
    return payload

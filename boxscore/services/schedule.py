"""MLB 일정 한 번으로 경기·라인스코어·예고 선발과 시리즈 전적을 구성한다."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Any

import statsapi

from boxscore.core.constants import GAME_TYPE_LABELS, TEAMS_META, get_team_meta
from boxscore.core.sanitize import MAX_GAME_ID, sanitize_text
from boxscore.services.season import mlb_today as _today_mlb
from boxscore.services.summarizer import FINAL_STATUSES

_KST = timezone(timedelta(hours=9))
_ROUNDS = ("F", "D", "L", "W")
_SIDES = ("away", "home")
# 필요한 사실 필드만 요청한다. stats는 예고 선발 조회에서만 사용한다.
_GAME_FIELDS = (
    "dates,date,games,gamePk,gameDate,officialDate,gameType,status,detailedState,startTimeTBD,"
    "teams,away,home,team,id,name,score,seriesGameNumber,gamesInSeries,gameNumber,venue"
)
_DECISION_FIELDS = ",decisions,winner,loser,save,fullName"
_PITCHER_FIELDS = ",probablePitcher,fullName,stats,type,group,displayName,wins,losses,era"
_LINE_FIELDS = ",linescore,innings,num,runs,hits,errors,leftOnBase"


def to_kst(utc_string: str) -> str:
    """시차가 명시된 시각만 날짜를 포함한 한국 시각으로 변환한다."""
    try:
        moment = datetime.fromisoformat(utc_string)
        if moment.tzinfo is not None:
            return moment.astimezone(_KST).strftime("%Y-%m-%d %H:%M KST")
    except (TypeError, ValueError, OverflowError):
        pass
    return ""


def _number(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_GAME_ID:
        return value
    if isinstance(value, str) and len(value) <= 8 and value.isascii() and value.isdigit():
        return int(value)
    return None


def _pitching(pitcher: dict[str, Any]) -> dict[str, Any]:
    """gameLog의 당일 승패 대신 시즌 투구 기록만 선택한다."""
    for block in pitcher.get("stats") or []:
        if (block.get("group") or {}).get("displayName") != "pitching":
            continue
        if (block.get("type") or {}).get("displayName") not in ("statsSingleSeason", "season"):
            continue
        stat = block.get("stats") or {}
        return {
            "wins": _number(stat.get("wins")),
            "losses": _number(stat.get("losses")),
            "era": sanitize_text(stat.get("era"), 8),
        }
    return {}


def _linescore(raw: dict[str, Any]) -> dict[str, Any]:
    teams = raw.get("teams") or {}
    return {
        "innings": [
            {
                "num": _number(inn.get("num")),
                **{side: {"runs": _number((inn.get(side) or {}).get("runs"))} for side in _SIDES},
            }
            for inn in raw.get("innings") or []
        ],
        "teams": {
            side: {
                key: _number((teams.get(side) or {}).get(key)) or 0
                for key in ("runs", "hits", "errors", "leftOnBase")
            }
            for side in _SIDES
        },
    }


def _flatten(raw: dict[str, Any], day: str, pitcher_stats: bool) -> dict[str, Any] | None:
    game_id = _number(raw.get("gamePk"))
    if not game_id:
        return None
    status = raw.get("status") or {}
    # 시각 미확정 경기에도 gameDate에 임시 시각이 올 수 있다.
    utc = "" if status.get("startTimeTBD") else sanitize_text(raw.get("gameDate"), 32)
    kst = to_kst(utc)
    game = {
        "game_id": game_id,
        "game_date": sanitize_text(day or raw.get("officialDate"), 10),
        "game_datetime": utc if kst else "",
        "game_datetime_kst": kst,
        "game_type": sanitize_text(raw.get("gameType"), 4),
        "status": sanitize_text(status.get("detailedState"), 40),
        "venue_name": sanitize_text((raw.get("venue") or {}).get("name"), 80),
        "series_game_number": _number(raw.get("seriesGameNumber")),
        "games_in_series": _number(raw.get("gamesInSeries")),
        "game_num": _number(raw.get("gameNumber")) or 1,
    }
    for side in _SIDES:
        entry = (raw.get("teams") or {}).get(side) or {}
        team = entry.get("team") or {}
        pitcher = entry.get("probablePitcher") or {}
        game[f"{side}_id"] = _number(team.get("id")) or 0
        game[f"{side}_name"] = sanitize_text(team.get("name"), 80)
        game[f"{side}_score"] = _number(entry.get("score"))
        game[f"{side}_probable_pitcher"] = sanitize_text(pitcher.get("fullName"), 60)
        if pitcher_stats:
            game[f"{side}_pitcher_stats"] = _pitching(pitcher)
    decisions = raw.get("decisions") or {}
    for role, key in (("winning", "winner"), ("losing", "loser"), ("save", "save")):
        game[f"{role}_pitcher"] = sanitize_text((decisions.get(key) or {}).get("fullName"), 60)
    return game


def fetch_schedule(
    *, pitcher_stats: bool = False, **params: Any,
) -> tuple[list[dict[str, Any]], dict[int, dict[str, Any]]]:
    """검증된 일정 조회 조건을 받아 statsapi.schedule 호환 필드와 라인스코어 맵을 함께 반환한다."""
    fields = _GAME_FIELDS + _DECISION_FIELDS + _LINE_FIELDS
    fields += _PITCHER_FIELDS if pitcher_stats else ",probablePitcher"
    raw = statsapi.get("schedule", {
        "sportId": 1,
        "hydrate": "linescore,decisions,probablePitcher" + (",stats" if pitcher_stats else ""),
        "fields": fields,
        **params,
    })
    games: dict[int, dict[str, Any]] = {}
    scores: dict[int, dict[str, Any]] = {}
    game_types = set(params["gameTypes"].split(",")) if params.get("gameTypes") else None
    for day in raw.get("dates") or []:
        for item in day.get("games") or []:
            game = _flatten(item, day.get("date"), pitcher_stats)
            if not game or (game_types and game["game_type"] not in game_types):
                continue
            gid = game["game_id"]
            if params.get("gamePk") and gid != params["gamePk"]:
                continue
            if params.get("teamId") and params["teamId"] not in (game["away_id"], game["home_id"]):
                continue
            # 서스펜디드 경기가 재개일에 다시 나타나더라도 결과는 한 번만 센다.
            if gid in games and games[gid]["status"] in FINAL_STATUSES:
                continue
            games[gid] = game
            if item.get("linescore"):
                scores[gid] = _linescore(item["linescore"])
    ordered = sorted(games.values(), key=lambda g: (g["game_date"], g["game_datetime"], g["game_num"]))
    return ordered, scores


def _match(game: dict[str, Any]) -> dict[str, Any]:
    """대진표와 상대전적에 필요한 사실만 선택한다."""
    keys = (
        "game_id", "game_date", "game_datetime", "game_datetime_kst",
        "game_type", "status", "away_score", "home_score",
    )
    match = {key: game[key] for key in keys}
    for side in _SIDES:
        match[side] = get_team_meta(game[f"{side}_id"], game[f"{side}_name"])["abbr"]
    return match


def _scored(game: dict[str, Any]) -> bool:
    return (
        game["status"] in FINAL_STATUSES
        and game["away_score"] is not None and game["home_score"] is not None
    )


def postseason(season: int) -> dict[str, Any]:
    """차전마다 홈·원정이 바뀌어도 같은 라운드와 두 팀은 한 시리즈다."""
    games, _ = fetch_schedule(season=season, gameTypes=",".join(_ROUNDS), fields=_GAME_FIELDS, hydrate="")
    defaults = {"F": 1 if season == 2021 else 3, "D": 5, "L": 7, "W": 7}
    series: dict[tuple[str, int, int], dict[str, Any]] = {}
    for game in games:
        away, home = game["away_id"], game["home_id"]
        if away not in TEAMS_META or home not in TEAMS_META or away == home:
            continue
        if game["status"] in ("Cancelled", "Canceled", "Postponed"):
            continue
        stage = game["game_type"]
        key = stage, min(away, home), max(away, home)
        if key not in series:
            first = TEAMS_META[away]
            series[key] = {
                "game_type": stage,
                "round": GAME_TYPE_LABELS[stage],
                "league": first["league"] if stage != "W" else "MLB",
                "best_of": game["games_in_series"] or defaults[stage],
                "wins": {first["abbr"]: 0, TEAMS_META[home]["abbr"]: 0},
                "winner": None,
                "games": [],
            }
        entry = series[key]
        match = _match(game)
        match["game_number"] = game["series_game_number"] or len(entry["games"]) + 1
        entry["games"].append(match)
        if _scored(game) and game["away_score"] != game["home_score"]:
            winner = match["away"] if game["away_score"] > game["home_score"] else match["home"]
            entry["wins"][winner] += 1
            if entry["wins"][winner] > entry["best_of"] // 2:
                entry["winner"] = winner
    ordered = sorted(series.values(), key=lambda s: (_ROUNDS.index(s["game_type"]), s["league"]))
    return {"season": season, "series": ordered}


def upcoming(
    team_id: int, season: int, month: int | None, game_type: str | None, limit: int,
) -> list[dict[str, Any]]:
    """선발별 추가 호출 없이 한 구단의 다음 경기와 양 팀 선발 성적을 조회한다."""
    start = max(_today_mlb(), date(season, month or 1, 1))
    end = date(season, month or 12, calendar.monthrange(season, month or 12)[1])
    if start > end:
        return []
    games, _ = fetch_schedule(
        teamId=team_id, season=season, startDate=start.isoformat(), endDate=end.isoformat(),
        gameTypes=game_type or "R,F,D,L,W", pitcher_stats=True, hydrate="probablePitcher,stats",
        fields=_GAME_FIELDS + _PITCHER_FIELDS,
    )
    result = []
    for game in games:
        if game["status"] not in ("Scheduled", "Pre-Game", "Warmup"):
            continue
        if game["away_id"] not in TEAMS_META or game["home_id"] not in TEAMS_META:
            continue
        if not start.isoformat() <= game["game_date"] <= end.isoformat():
            continue
        match = _match(game)
        match["venue"] = game["venue_name"]
        for side in _SIDES:
            match[f"{side}_probable_pitcher"] = game[f"{side}_probable_pitcher"]
            match[f"{side}_pitcher_stats"] = game[f"{side}_pitcher_stats"]
        result.append(match)
        if len(result) >= limit:
            break
    return result


def head_to_head(team_id: int, opponent_id: int, season: int, game_type: str) -> dict[str, Any]:
    """첫 구단 관점으로 맞대결 승패·득실점을 집계하고 최근 5경기를 요약한다."""
    games, _ = fetch_schedule(
        teamId=team_id, opponentId=opponent_id, season=season, gameTypes=game_type,
        fields=_GAME_FIELDS + _DECISION_FIELDS, hydrate="decisions",
    )
    wins = losses = ties = runs_for = runs_against = 0
    recent = []
    for game in reversed(games):
        if {game["away_id"], game["home_id"]} != {team_id, opponent_id} or not _scored(game):
            continue
        scored, allowed = game["away_score"], game["home_score"]
        if game["home_id"] == team_id:
            scored, allowed = allowed, scored
        runs_for += scored
        runs_against += allowed
        wins += scored > allowed
        losses += scored < allowed
        ties += scored == allowed
        if len(recent) < 5:
            match = _match(game)
            match["result"] = "승" if scored > allowed else "패" if scored < allowed else "무"
            match["winning_pitcher"] = game["winning_pitcher"]
            match["save_pitcher"] = game["save_pitcher"]
            recent.append(match)
    return {
        "season": season, "game_type": game_type,
        "team": get_team_meta(team_id), "opponent": get_team_meta(opponent_id),
        "wins": wins, "losses": losses, "ties": ties, "games_played": wins + losses + ties,
        "runs_for": runs_for, "runs_against": runs_against, "recent_games": recent,
    }

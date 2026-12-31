"""포스트시즌·예정 경기·구단 간 상대전적을 한국어 표로 표시한다."""

from __future__ import annotations

from typing import Any

from boxscore.core.constants import GAME_TYPE_LABELS
from boxscore.core.sanitize import escape_md_inline as _md
from boxscore.services.summarizer import FINAL_STATUSES


def _matchup(game: dict[str, Any]) -> str:
    away, home = game["away_score"], game["home_score"]
    score = f"{away} - {home}" if away is not None and home is not None else "vs"
    return f"{_md(game['away'])} {score} {_md(game['home'])}"


def _time(game: dict[str, Any]) -> str:
    return _md(game["game_datetime_kst"] or "미정")


def _record(series: dict[str, Any]) -> str:
    (first, a), (second, b) = series["wins"].items()
    return f"{_md(first)} {a} - {b} {_md(second)}"


def format_postseason_md(data: dict[str, Any]) -> str:
    lines = [f"# {data['season']} MLB 포스트시즌 대진표"]
    if not data["series"]:
        return "\n".join(lines + ["", "확정된 포스트시즌 대진이 없습니다."])

    lines.extend(["", "| 단계 | 시리즈 전적 | 승리 팀 |", "|---|---|---|"])
    for series in data["series"]:
        stage = f"{_md(series['league'])} {_md(series['round'])}"
        lines.append(f"| {stage} | **{_record(series)}** | {_md(series['winner'] or '미정')} |")

    for series in data["series"]:
        lines.extend([
            "", f"## {_md(series['league'])} {_md(series['round'])} · {_record(series)}", "",
            "| 차전 | MLB 경기일 | 한국 시각 | 원정 - 홈 | 상태 | game_id |",
            "|---:|---|---|---|---|---|",
        ])
        for game in series["games"]:
            state = "종료" if game["status"] in FINAL_STATUSES else _md(game["status"])
            lines.append(
                f"| {game['game_number']} | {_md(game['game_date'])} | {_time(game)} | "
                f"{_matchup(game)} | {state} | `{game['game_id']}` |"
            )
    return "\n".join(lines)


def _pitcher(game: dict[str, Any], side: str) -> str:
    name = game[f"{side}_probable_pitcher"]
    if not name:
        return "미정"
    stat = game[f"{side}_pitcher_stats"]
    record = []
    if stat.get("wins") is not None and stat.get("losses") is not None:
        record.append(f"{stat['wins']}승 {stat['losses']}패")
    if stat.get("era"):
        record.append(f"ERA {_md(stat['era'])}")
    return f"{_md(name)} ({', '.join(record)})" if record else _md(name)


def format_upcoming_md(data: dict[str, Any]) -> str:
    team = data["team"]
    lines = [f"# {_md(team['name_ko'])} · {data['season']} 예정 경기와 예고 선발"]
    if not data["upcoming"]:
        return "\n".join(lines + ["", "조회 기간에 예정된 경기가 없습니다."])

    lines.extend([
        "", "| MLB 경기일 | 한국 시각 | 구분 | 원정 | 원정 선발 | 홈 | 홈 선발 | 구장 | game_id |",
        "|---|---|---|---|---|---|---|---|---|",
    ])
    for game in data["upcoming"]:
        stage = GAME_TYPE_LABELS.get(game["game_type"], "-")
        lines.append(
            f"| {_md(game['game_date'])} | {_time(game)} | {stage} | {_md(game['away'])} | "
            f"{_pitcher(game, 'away')} | {_md(game['home'])} | {_pitcher(game, 'home')} | "
            f"{_md(game['venue'] or '-')} | `{game['game_id']}` |"
        )
    lines.extend(["", "예고 선발과 경기 시작 시각은 변경될 수 있습니다."])
    return "\n".join(lines)


def format_head_to_head_md(data: dict[str, Any]) -> str:
    team, opponent = _md(data["team"]["abbr"]), _md(data["opponent"]["abbr"])
    stage = GAME_TYPE_LABELS.get(data["game_type"], "")
    lines = [f"# {data['season']} {stage} 상대전적 · {team} vs {opponent}", ""]
    if not data["games_played"]:
        return "\n".join(lines + ["두 팀의 종료된 맞대결이 없습니다."])
    lines.extend([
        f"**{team}** 기준 {data['games_played']}경기 {data['wins']}승 {data['losses']}패 "
        f"{data['ties']}무 · {data['runs_for']}득점 {data['runs_against']}실점",
        "", f"## 최근 맞대결 {len(data['recent_games'])}경기", "",
        f"| MLB 경기일 | 한국 시각 | 원정 - 홈 | {team} 결과 | 승리 투수 | 세이브 | game_id |",
        "|---|---|---|---|---|---|---|",
    ])
    for game in data["recent_games"]:
        lines.append(
            f"| {_md(game['game_date'])} | {_time(game)} | {_matchup(game)} | {_md(game['result'])} | "
            f"{_md(game['winning_pitcher'] or '-')} | {_md(game['save_pitcher'] or '-')} | `{game['game_id']}` |"
        )
    return "\n".join(lines)

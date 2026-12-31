"""선수별 단일 조회 옵션과 경기 단위 기록으로 산출하는 최근 성적."""

from __future__ import annotations

from typing import Any

from boxscore.services.summarizer import ip_to_outs, outs_to_ip

SPLIT_LABELS = {
    "vl": "좌완 상대",
    "vr": "우완 상대",
    "h": "홈",
    "a": "원정",
    "risp": "득점권",
    **{str(month): f"{month}월" for month in range(2, 11)},
}


def hydrate(season: int, game_type: str, postseason: bool, log_limit: int, splits: bool) -> str:
    """한 stats 블록으로 묶고, gameLog는 최신 출전 기록만 요청한다."""
    kinds = ["season"]
    options = ""
    if splits:
        kinds.append("statSplits")
        options += f",sitCodes=[{','.join(SPLIT_LABELS)}]"
    if log_limit:
        kinds.append("gameLog")
        options += f",limit={log_limit},sortStat=date,order=desc"
    stat_type = f"[{','.join(kinds)}]" if len(kinds) > 1 else "season"
    game_types = "[R,P]" if postseason else game_type
    return (
        f"currentTeam,stats(group=[hitting,pitching],type={stat_type},"
        f"season={season},gameType={game_types}{options})"
    )


def _rate(value: float) -> str:
    return f"{value:.3f}".removeprefix("0")


def recent_form(games: list[dict[str, Any]], group: str) -> list[dict[str, Any]]:
    """일지의 비율은 누적치이므로 타수와 아웃 수 등 개별 경기 수치로 다시 계산한다."""
    windows = []
    for limit in (7, 15):
        rows = [game["stat"] for game in games[:limit]]
        if not rows:
            break
        keys = (
            ("ab", "h", "hr", "rbi", "sb", "bb", "so", "hbp", "sf", "tb")
            if group == "hitting"
            else ("h", "er", "bb", "so", "w", "l", "sv")
        )
        totals = {key: sum(row[key] for row in rows) for key in keys}
        result = {"window": limit, "g": len(rows), **totals}
        if group == "hitting":
            ab = totals["ab"]
            free = totals["bb"] + totals["hbp"]
            denom = ab + free + totals["sf"]
            obp = (totals["h"] + free) / denom if denom else None
            slg = totals["tb"] / ab if ab else None
            result.update(
                avg=_rate(totals["h"] / ab) if ab else "-",
                obp=_rate(obp) if obp is not None else "-",
                slg=_rate(slg) if slg is not None else "-",
                ops=_rate(obp + slg) if obp is not None and slg is not None else "-",
            )
        else:
            outs = sum(ip_to_outs(row["ip"]) for row in rows)
            result.update(
                ip=outs_to_ip(outs),
                era=f"{totals['er'] * 27 / outs:.2f}" if outs else "-",
                whip=f"{(totals['h'] + totals['bb']) * 3 / outs:.2f}" if outs else "-",
            )
        windows.append(result)
    return windows

"""박스스코어·라인스코어 순수 경기 수치 기반 자체 한국어 팀별 요점 정리 및 이슈 분석 엔진.

저작권 보호 및 간접 프롬프트 인젝션 방어를 위해 MLBAM 영문 원문 중계 문장(description)이나
서술형 노트는 외부로 재게시·저장하지 않으며, 모든 외부 API 문자열을 정제한 뒤 순수 사실 데이터만으로
한국어 요약을 생성합니다.
"""

from __future__ import annotations

from typing import Any

from boxscore.core.constants import (
    FACTUAL_BOX_INFO_LABELS,
    GAME_TYPE_LABELS,
    KOREAN_PLAYERS,
    get_team_meta,
)
from boxscore.core.sanitize import sanitize_text

FINAL_STATUSES = {"Final", "Game Over", "Completed Early", "Final: Tied"}
LIVE_STATUSES = {"In Progress", "Warmup", "Delayed", "Manager challenge"}


def _clean_api_str(value: Any, max_len: int = 80) -> str:
    """외부 MLB API 문자열 정제 (줄바꿈/제어문자/마크다운·HTML 주입 문자 제거)."""
    s = sanitize_text(value, max_len=max_len)
    if not s:
        return ""
    for ch in ("|", "`", "[", "]", "<", ">"):
        s = s.replace(ch, "")
    return sanitize_text(s, max_len=max_len)


def _to_int(val: Any, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return default


def ip_to_outs(ip_str: Any) -> int:
    """'6.2' 같은 투구 이닝 문자열을 아웃 카운트(20)로 변환."""
    s = str(ip_str or "0").strip()
    if "." in s:
        whole, frac = s.split(".", 1)
        return _to_int(whole) * 3 + _to_int(frac[:1])
    return _to_int(s) * 3


def outs_to_ip(outs: int) -> str:
    """아웃 카운트를 '6.2' 이닝 표기 문자열로 변환."""
    if outs <= 0:
        return "0.0"
    return f"{outs // 3}.{outs % 3}"


def _ro(word: str) -> str:
    """한국어 받침에 맞춰 '으로'/'로' 조사 선택 (ㄹ 받침 및 받침 없음 -> '로')."""
    if not word:
        return "로"
    ch = word[-1]
    code = ord(ch)
    if 0xAC00 <= code <= 0xD7A3:
        jong = (code - 0xAC00) % 28
        return "로" if (jong == 0 or jong == 8) else "으로"
    return "로"


def classify_scoring_event_ko(raw_desc: str, runs_added: int) -> str:
    """원문 문장을 재게시하지 않고 순수 경기 이벤트 유형만 한국어 사실 분류로 변환."""
    d = (raw_desc or "").lower()
    if "grand slam" in d:
        return "만루홈런"
    if "homers" in d or "home run" in d:
        return f"{runs_added}점 홈런" if runs_added >= 2 else "솔로 홈런"
    if "triples" in d:
        return "3루타 적시타"
    if "doubles" in d:
        return "2루타 적시타"
    if "singles" in d:
        return "적시 안타"
    if "sacrifice fly" in d or "sac fly" in d:
        return "희생플라이"
    if "sacrifice bunt" in d or "sac bunt" in d:
        return "희생번트"
    if "walks" in d:
        return "밀어내기 볼넷"
    if "hit by pitch" in d:
        return "밀어내기 사구"
    if "wild pitch" in d:
        return "폭투"
    if "passed ball" in d:
        return "포일"
    if "balk" in d:
        return "보크"
    if "error" in d:
        return "상대 실책"
    if "fielder's choice" in d or "force" in d:
        return "야수선택"
    if "grounds out" in d or "groundout" in d or "double play" in d:
        return "내야 땅볼"
    return "득점 플레이"


def clean_batters(raw_batters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """boxscore_data의 awayBatters/homeBatters에서 헤더 행을 제거하고 수치만 구조화."""
    rows: list[dict[str, Any]] = []
    for row in raw_batters or []:
        pid = _to_int(row.get("personId"))
        if pid == 0:
            continue
        ab = _to_int(row.get("ab"))
        r = _to_int(row.get("r"))
        h = _to_int(row.get("h"))
        doubles = _to_int(row.get("doubles"))
        triples = _to_int(row.get("triples"))
        hr = _to_int(row.get("hr"))
        rbi = _to_int(row.get("rbi"))
        sb = _to_int(row.get("sb"))
        bb = _to_int(row.get("bb"))
        k = _to_int(row.get("k"))
        lob = _to_int(row.get("lob"))
        safe_name = _clean_api_str(row.get("name", ""), max_len=60)
        ko_name = KOREAN_PLAYERS.get(pid)
        impact = hr * 3.8 + rbi * 1.6 + h * 1.4 + doubles * 0.7 + triples * 1.2 + r * 0.8 + bb * 0.6 + sb * 0.7
        rows.append(
            {
                "person_id": pid,
                "name": safe_name,
                "name_ko": ko_name,
                "display_name": f"{ko_name} ({safe_name})" if ko_name else safe_name,
                "position": _clean_api_str(row.get("position", ""), max_len=16),
                "batting_order": _clean_api_str(row.get("battingOrder", ""), max_len=8),
                "substitution": bool(row.get("substitution", False)),
                "ab": ab,
                "r": r,
                "h": h,
                "doubles": doubles,
                "triples": triples,
                "hr": hr,
                "rbi": rbi,
                "sb": sb,
                "bb": bb,
                "k": k,
                "lob": lob,
                "avg": _clean_api_str(row.get("avg", ""), max_len=12),
                "obp": _clean_api_str(row.get("obp", ""), max_len=12),
                "slg": _clean_api_str(row.get("slg", ""), max_len=12),
                "ops": _clean_api_str(row.get("ops", ""), max_len=12),
                "is_korean": ko_name is not None,
                "impact": round(impact, 2),
            }
        )
    return rows


def clean_pitchers(raw_pitchers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """boxscore_data의 awayPitchers/homePitchers에서 헤더 행을 제거하고 수치만 구조화."""
    rows: list[dict[str, Any]] = []
    for row in raw_pitchers or []:
        pid = _to_int(row.get("personId"))
        if pid == 0:
            continue
        ip = _clean_api_str(row.get("ip", "0.0"), max_len=8) or "0.0"
        outs = ip_to_outs(ip)
        h = _to_int(row.get("h"))
        r = _to_int(row.get("r"))
        er = _to_int(row.get("er"))
        bb = _to_int(row.get("bb"))
        k = _to_int(row.get("k"))
        hr = _to_int(row.get("hr"))
        p = _to_int(row.get("p"))
        s = _to_int(row.get("s"))
        safe_name = _clean_api_str(row.get("name", ""), max_len=60)
        ko_name = KOREAN_PLAYERS.get(pid)
        pitch_score = outs * 1.15 + k * 1.3 - er * 3.0 - h * 0.7 - bb * 0.7 - hr * 1.5
        rows.append(
            {
                "person_id": pid,
                "name": safe_name,
                "name_ko": ko_name,
                "display_name": f"{ko_name} ({safe_name})" if ko_name else safe_name,
                "is_starter": len(rows) == 0,
                "ip": ip,
                "outs": outs,
                "h": h,
                "r": r,
                "er": er,
                "bb": bb,
                "k": k,
                "hr": hr,
                "pitches": p,
                "strikes": s,
                "era": _clean_api_str(row.get("era", ""), max_len=12),
                "note": _clean_api_str(row.get("note", ""), max_len=32),
                "is_korean": ko_name is not None,
                "score": round(pitch_score, 2),
            }
        )
    return rows


def _format_batter_line(b: dict[str, Any]) -> str:
    parts = [f"{b['ab']}타수 {b['h']}안타"]
    extras = []
    if b["hr"] > 0:
        extras.append(f"{b['hr']}홈런")
    if b["triples"] > 0:
        extras.append(f"3루타 {b['triples']}")
    if b["doubles"] > 0:
        extras.append(f"2루타 {b['doubles']}")
    if extras:
        parts[0] += f"({', '.join(extras)})"
    if b["rbi"] > 0:
        parts.append(f"{b['rbi']}타점")
    if b["r"] > 0 and b["rbi"] == 0:
        parts.append(f"{b['r']}득점")
    if b["bb"] > 0:
        parts.append(f"{b['bb']}볼넷")
    if b["sb"] > 0:
        parts.append(f"{b['sb']}도루")
    return " ".join(parts)


def _format_pitcher_line(p: dict[str, Any]) -> str:
    er_txt = (
        "무실점"
        if p["er"] == 0 and p["r"] == 0
        else (f"무자책({p['r']}실점)" if p["er"] == 0 else f"{p['er']}자책")
    )
    return f"{p['ip']}이닝 {p['h']}피안타 {p['k']}탈삼진 {p['bb']}볼넷 {er_txt}"


def appearance_lines(game: dict[str, Any], box: dict[str, Any] | None) -> list[dict[str, Any]]:
    """데일리 관심 선수용 출전 요약. 추가 선수 조회 없이 당일 타석·등판만 표시한다."""
    rows = []
    for side in ("away", "home"):
        for key, role, clean, render in (
            ("Batters", "타자", clean_batters, _format_batter_line),
            ("Pitchers", "투수", clean_pitchers, _format_pitcher_line),
        ):
            for row in clean((box or {}).get(side + key, [])):
                rows.append({"person_id": row["person_id"], "name": row["display_name"],
                             "game_id": game["game_id"], "team": game[side]["abbr"],
                             "role": role, "line": render(row)})
    return rows


def _extract_linescore_summary(linescore: dict[str, Any] | None) -> dict[str, Any]:
    if not linescore:
        return {
            "innings": [],
            "away": {"r": 0, "h": 0, "e": 0, "lob": 0},
            "home": {"r": 0, "h": 0, "e": 0, "lob": 0},
            "total_innings": 0,
        }
    innings = []
    for inn in linescore.get("innings", []):
        innings.append(
            {
                "num": inn.get("num"),
                "away": inn.get("away", {}).get("runs"),
                "home": inn.get("home", {}).get("runs"),
            }
        )
    teams = linescore.get("teams", {})
    away_t = teams.get("away", {})
    home_t = teams.get("home", {})
    return {
        "innings": innings,
        "total_innings": len(innings),
        "away": {
            "r": away_t.get("runs", 0),
            "h": away_t.get("hits", 0),
            "e": away_t.get("errors", 0),
            "lob": away_t.get("leftOnBase", 0),
        },
        "home": {
            "r": home_t.get("runs", 0),
            "h": home_t.get("hits", 0),
            "e": home_t.get("errors", 0),
            "lob": home_t.get("leftOnBase", 0),
        },
    }


def _analyze_scoring_flow(
    scoring_plays: list[dict[str, Any]],
    linescore_summary: dict[str, Any],
    away_score: int,
    home_score: int,
    is_final: bool,
) -> dict[str, Any]:
    """득점 시점·점수 변화 수치로 끝내기, 역전, 빅이닝, 결승 이닝을 파악."""
    away_max_deficit = 0
    home_max_deficit = 0
    away_trailed_late = False
    home_trailed_late = False
    walk_off = False
    winning_inning: int | None = None
    winning_half: str | None = None

    prev_away = 0
    prev_home = 0
    for play in scoring_plays:
        res = play.get("result", {})
        abt = play.get("about", {})
        a_sc = _to_int(res.get("awayScore"), prev_away)
        h_sc = _to_int(res.get("homeScore"), prev_home)
        inn = _to_int(abt.get("inning"), 1)
        half = abt.get("halfInning", "")

        if h_sc > a_sc:
            away_max_deficit = max(away_max_deficit, h_sc - a_sc)
            if inn >= 7:
                away_trailed_late = True
        elif a_sc > h_sc:
            home_max_deficit = max(home_max_deficit, a_sc - h_sc)
            if inn >= 7:
                home_trailed_late = True

        prev_leader = "away" if prev_away > prev_home else ("home" if prev_home > prev_away else "tie")
        curr_leader = "away" if a_sc > h_sc else ("home" if h_sc > a_sc else "tie")
        if curr_leader != "tie" and curr_leader != prev_leader:
            winning_inning = inn
            winning_half = half

        prev_away, prev_home = a_sc, h_sc

    if is_final and home_score > away_score and scoring_plays:
        last_play = scoring_plays[-1]
        last_inn = _to_int(last_play.get("about", {}).get("inning"), 0)
        last_half = last_play.get("about", {}).get("halfInning", "")
        if last_inn >= 9 and last_half == "bottom":
            if len(scoring_plays) >= 2:
                prev_res = scoring_plays[-2].get("result", {})
                before_a = _to_int(prev_res.get("awayScore"))
                before_h = _to_int(prev_res.get("homeScore"))
            else:
                before_a, before_h = 0, 0
            if before_h <= before_a:
                walk_off = True

    away_big_innings: list[tuple[int, int]] = []
    home_big_innings: list[tuple[int, int]] = []
    for inn in linescore_summary.get("innings", []):
        num = inn.get("num")
        a_r = _to_int(inn.get("away"), 0)
        h_r = _to_int(inn.get("home"), 0)
        if a_r >= 3:
            away_big_innings.append((num, a_r))
        if h_r >= 3:
            home_big_innings.append((num, h_r))

    comeback_team: str | None = None
    comeback_deficit = 0
    if is_final:
        if away_score > home_score and (away_max_deficit >= 2 or away_trailed_late):
            comeback_team = "away"
            comeback_deficit = away_max_deficit
        elif home_score > away_score and (home_max_deficit >= 2 or home_trailed_late):
            comeback_team = "home"
            comeback_deficit = home_max_deficit

    return {
        "walk_off": walk_off,
        "comeback_team": comeback_team,
        "comeback_deficit": comeback_deficit,
        "away_big_innings": away_big_innings,
        "home_big_innings": home_big_innings,
        "winning_inning": winning_inning,
        "winning_half": winning_half,
        "total_innings": linescore_summary.get("total_innings", 9),
    }


def _build_team_recap(
    side: str,
    team_meta: dict[str, Any],
    opp_meta: dict[str, Any],
    score: int,
    opp_score: int,
    batters: list[dict[str, Any]],
    pitchers: list[dict[str, Any]],
    batting_totals: dict[str, Any],
    pitching_totals: dict[str, Any],
    flow: dict[str, Any],
    is_final: bool,
    status: str,
    team_lob: int | None = None,
) -> dict[str, Any]:
    """단일 팀의 박스스코어 수치 기반 자체 한국어 요점 정리 생성."""
    won = is_final and score > opp_score
    lost = is_final and score < opp_score
    result_code = "W" if won else ("L" if lost else ("LIVE" if status in LIVE_STATUSES else "SCH"))
    result_ko = "승" if won else ("패" if lost else ("진행중" if result_code == "LIVE" else "예정"))

    if is_final and score == opp_score:
        result_code, result_ko = "T", "무승부"
    if not batters and not pitchers:
        return {
            "side": side,
            "team_id": team_meta["id"],
            "team_ko": team_meta["name_ko"],
            "short_ko": team_meta["short_ko"],
            "abbr": team_meta["abbr"],
            "result": result_code,
            "result_ko": result_ko,
            "headline": f"{opp_meta['short_ko']}전 {result_ko} ({status})",
            "bullets": [] if is_final else [{"category": "일정", "text": "경기 개시 후 박스스코어 수치를 바탕으로 팀별 요점이 자동 정리됩니다."}],
            "batting_mvp": None,
            "pitching_mvp": None,
            "korean_players": [],
            "team_stats": {"r": score, "h": 0, "hr": 0, "bb": 0, "k": 0, "lob": 0},
        }

    total_h = _to_int(batting_totals.get("h"))
    total_hr = _to_int(batting_totals.get("hr"))
    total_bb = _to_int(batting_totals.get("bb"))
    total_k = _to_int(batting_totals.get("k"))
    total_lob = team_lob if team_lob is not None else _to_int(batting_totals.get("lob"))

    sorted_batters = sorted(batters, key=lambda x: (x["impact"], x["h"], x["rbi"]), reverse=True)
    top_batter = sorted_batters[0] if sorted_batters and sorted_batters[0]["impact"] > 0 else None
    hr_batters = [b for b in batters if b["hr"] > 0]
    multi_hitters = [b for b in batters if b["h"] >= 2]

    starter = pitchers[0] if pitchers else None
    relievers = pitchers[1:] if len(pitchers) > 1 else []
    sorted_pitchers = sorted(pitchers, key=lambda x: (x["score"], x["outs"]), reverse=True)
    top_pitcher = sorted_pitchers[0] if sorted_pitchers else None

    starter_outs = starter["outs"] if starter else 0
    starter_qs = starter is not None and starter_outs >= 18 and starter["er"] <= 3
    starter_gem = starter is not None and (
        (starter_outs >= 21 and starter["er"] <= 1)
        or (starter_outs >= 18 and starter["er"] == 0)
        or (starter["k"] >= 9 and starter["er"] <= 2)
    )
    starter_early = starter is not None and starter_outs < 12 and starter["er"] >= 3

    bp_outs = sum(p["outs"] for p in relievers)
    bp_er = sum(p["er"] for p in relievers)
    bp_r = sum(p["r"] for p in relievers)
    bp_h = sum(p["h"] for p in relievers)
    bp_k = sum(p["k"] for p in relievers)
    bp_ip = outs_to_ip(bp_outs)

    big_innings = flow["away_big_innings"] if side == "away" else flow["home_big_innings"]
    opp_big_innings = flow["home_big_innings"] if side == "away" else flow["away_big_innings"]
    is_walkoff_winner = flow["walk_off"] and side == "home"
    is_walkoff_loser = flow["walk_off"] and side == "away"
    is_comeback_winner = flow["comeback_team"] == side
    is_comeback_loser = flow["comeback_team"] is not None and flow["comeback_team"] != side

    if won:
        if is_walkoff_winner:
            headline = f"{flow['total_innings']}회말 짜릿한 끝내기 승리"
            if top_batter:
                headline += f" — {top_batter['name']} {_format_batter_line(top_batter)}"
        elif is_comeback_winner:
            def_txt = f"{flow['comeback_deficit']}점 차 열세 뒤집은 " if flow["comeback_deficit"] >= 2 else "후반 "
            headline = f"{def_txt}역전승, {score}-{opp_score}로 {opp_meta['short_ko']} 제압"
        elif opp_score == 0:
            if starter_gem and starter:
                headline = f"{starter['name']} {starter['ip']}이닝 무실점 역투 앞세워 {score}-0 완봉승"
            else:
                headline = f"마운드 합작 무실점 봉쇄로 {score}-0 완봉승"
        elif starter_gem and starter and total_hr >= 2:
            headline = f"{starter['name']} 호투 + 홈런 {total_hr}방 폭발로 {score}-{opp_score} 완승"
        elif starter_gem and starter:
            headline = f"선발 {starter['name']} {starter['ip']}이닝 {starter['er']}자책 {starter['k']}K 에이스급 호투로 승리"
        elif total_hr >= 3 or score >= 8:
            headline = f"장단 {total_h}안타·{total_hr}홈런 화력 폭발, {score}-{opp_score} 대승"
        elif bp_outs >= 9 and bp_er == 0:
            headline = f"불펜 {bp_ip}이닝 무실점 철벽 계투로 {score}-{opp_score} 승리 지켜내"
        else:
            headline = f"{opp_meta['short_ko']}전 {score}-{opp_score} 승리 ({total_h}안타·{total_hr}홈런)"
    elif lost:
        if is_walkoff_loser:
            headline = f"{flow['total_innings']}회말 끝내기 허용하며 {score}-{opp_score} 아쉬운 석패"
        elif is_comeback_loser:
            headline = f"리드 지키지 못한 역전패 ({score}-{opp_score}), 뒷심·불펜 점검 과제"
        elif score == 0:
            headline = f"타선 {total_h}안타 침묵 속 0-{opp_score} 영봉패"
        elif starter_early and starter:
            headline = f"선발 {starter['name']} {starter['ip']}이닝 {starter['er']}자책 조기 강판 여파로 {score}-{opp_score} 패배"
        elif bp_er >= 3:
            headline = f"불펜진 {bp_er}자책 흔들리며 {score}-{opp_score} 패배"
        elif abs(score - opp_score) == 1:
            headline = f"1점 차 접전 끝 {score}-{opp_score} 석패 (잔루 {total_lob}개)"
        else:
            headline = f"{opp_meta['short_ko']}에 {score}-{opp_score} 패배 (팀 {total_h}안타)"
    elif is_final:
        headline = f"{opp_meta['short_ko']}전 {score}-{opp_score} 무승부"
    else:
        headline = f"{opp_meta['short_ko']}전 {score}-{opp_score} 진행 중"

    bullets: list[dict[str, str]] = []

    if total_h == 0:
        bullets.append({"category": "타선", "text": f"팀 노히트로 공격 실마리를 찾지 못함 (삼진 {total_k}개, 볼넷 {total_bb}개)."})
    else:
        off_parts = [f"팀 {total_h}안타"]
        if total_hr > 0:
            hr_names = ", ".join(
                f"{b['name']}({b['hr']}호)" if b["hr"] > 1 else b["name"] for b in hr_batters[:3]
            )
            off_parts.append(f"홈런 {total_hr}방({hr_names})")
        if top_batter and top_batter["h"] >= 1:
            verb = (
                "맹활약"
                if (top_batter["hr"] >= 2 or top_batter["h"] >= 3 or top_batter["rbi"] >= 3)
                else ("활약" if (top_batter["hr"] >= 1 or top_batter["h"] >= 2 or top_batter["rbi"] >= 2) else ("기여" if won else "분전"))
            )
            off_parts.append(f"{top_batter['name']} {_format_batter_line(top_batter)} {verb}")
        elif len(multi_hitters) >= 2:
            mh_names = ", ".join(b["name"] for b in multi_hitters[:3])
            off_parts.append(f"{mh_names} 멀티히트")

        if score <= 2 and total_lob >= 7:
            off_parts.append(f"잔루 {total_lob}개로 득점권 응집력 아쉬움")
        elif total_bb >= 5:
            off_parts.append(f"볼넷 {total_bb}개 얻어내며 출루 압박")
        bullets.append({"category": "타선", "text": " · ".join(off_parts) + "."})

    if starter:
        s_tag = ""
        if starter_gem:
            s_tag = " [에이스급 호투]"
        elif starter_qs:
            s_tag = " [QS 달성]"
        elif starter_early:
            s_tag = " [조기 강판]"
        pitch_str = f" (투구수 {starter['pitches']}구)" if starter["pitches"] > 0 else ""
        bullets.append(
            {
                "category": "선발",
                "text": f"{starter['name']} {_format_pitcher_line(starter)}{pitch_str}{s_tag}.",
            }
        )

    if relievers:
        if bp_er == 0 and bp_r == 0:
            bp_eval = "무실점 완벽 계투"
        elif bp_er == 0:
            bp_eval = f"무자책({bp_r}실점) 선방"
        elif bp_er >= 3:
            bp_eval = f"{bp_er}자책 허용하며 흔들림"
        else:
            bp_eval = f"{bp_er}자책 허용"
        save_note = next((p["name"] for p in relievers if "(S" in (p.get("note") or "")), None)
        sv_txt = f", {save_note} 세이브" if save_note else ""
        bullets.append(
            {
                "category": "불펜",
                "text": f"구원 {len(relievers)}명 합산 {bp_ip}이닝 {bp_h}피안타 {bp_k}탈삼진 — {bp_eval}{sv_txt}.",
            }
        )

    if is_walkoff_winner:
        bullets.append({"category": "승부처", "text": f"{flow['total_innings']}회말 마지막 공격에서 결승점을 뽑아내며 극적인 끝내기 승리 완성."})
    elif is_walkoff_loser:
        bullets.append({"category": "승부처", "text": f"{flow['total_innings']}회말 끝내기 실점을 막지 못하며 뼈아픈 패배."})
    elif big_innings:
        bi_txt = ", ".join(f"{inn}회 {runs}득점" for inn, runs in big_innings[:2])
        bullets.append({"category": "승부처", "text": f"{bi_txt} 빅이닝으로 경기 흐름을 장악."})
    elif opp_big_innings and lost:
        obi_txt = ", ".join(f"{inn}회 {runs}실점" for inn, runs in opp_big_innings[:2])
        bullets.append({"category": "승부처", "text": f"{obi_txt} 대량 실점 이닝을 극복하지 못함."})
    elif flow["winning_inning"] and won:
        half_ko = "초" if flow["winning_half"] == "top" else "말"
        bullets.append({"category": "승부처", "text": f"{flow['winning_inning']}회{half_ko} 결승 리드를 잡은 뒤 끝까지 우위를 지켜냄."})

    korean_entries: list[dict[str, Any]] = []
    for b in batters:
        if b["is_korean"]:
            line = _format_batter_line(b)
            korean_entries.append({"person_id": b["person_id"], "name_ko": b["name_ko"], "role": "타자", "line": line})
            bullets.append({"category": "코리안리거", "text": f"🇰🇷 {b['name_ko']} ({b['position']}) {line} (시즌 타율 {b['avg']}, OPS {b['ops']})."})
    for p in pitchers:
        if p["is_korean"]:
            line = _format_pitcher_line(p)
            korean_entries.append({"person_id": p["person_id"], "name_ko": p["name_ko"], "role": "투수", "line": line})
            bullets.append({"category": "코리안리거", "text": f"🇰🇷 {p['name_ko']} {line} (시즌 ERA {p['era']})."})

    return {
        "side": side,
        "team_id": team_meta["id"],
        "team_ko": team_meta["name_ko"],
        "short_ko": team_meta["short_ko"],
        "abbr": team_meta["abbr"],
        "result": result_code,
        "result_ko": result_ko,
        "headline": headline,
        "bullets": bullets,
        "batting_mvp": (
            {
                "person_id": top_batter["person_id"],
                "name": top_batter["name"],
                "name_ko": top_batter["name_ko"],
                "position": top_batter["position"],
                "line": _format_batter_line(top_batter),
                "impact": top_batter["impact"],
                "hr": top_batter["hr"],
                "rbi": top_batter["rbi"],
                "h": top_batter["h"],
                "ab": top_batter["ab"],
            }
            if top_batter
            else None
        ),
        "pitching_mvp": (
            {
                "person_id": top_pitcher["person_id"],
                "name": top_pitcher["name"],
                "name_ko": top_pitcher["name_ko"],
                "line": _format_pitcher_line(top_pitcher),
                "score": top_pitcher["score"],
                "ip": top_pitcher["ip"],
                "er": top_pitcher["er"],
                "k": top_pitcher["k"],
            }
            if top_pitcher
            else None
        ),
        "korean_players": korean_entries,
        "team_stats": {
            "r": score,
            "h": total_h,
            "hr": total_hr,
            "bb": total_bb,
            "k": total_k,
            "lob": total_lob,
        },
    }


def analyze_game(
    game_sched: dict[str, Any],
    box: dict[str, Any] | None,
    linescore: dict[str, Any] | None,
    scoring: dict[str, Any] | None,
) -> dict[str, Any]:
    """단일 경기의 전체 스코어, 이슈 점수/태그, 원정·홈 팀별 요점을 생성."""
    game_id = game_sched["game_id"]
    status = _clean_api_str(game_sched.get("status", ""), max_len=40)
    is_final = status in FINAL_STATUSES
    is_live = status in LIVE_STATUSES
    game_type = _clean_api_str(game_sched.get("game_type", "R"), max_len=8) or "R"

    away_meta = get_team_meta(game_sched["away_id"], _clean_api_str(game_sched.get("away_name", "")))
    home_meta = get_team_meta(game_sched["home_id"], _clean_api_str(game_sched.get("home_name", "")))

    away_score = _to_int(game_sched.get("away_score"), 0)
    home_score = _to_int(game_sched.get("home_score"), 0)

    ls_summary = _extract_linescore_summary(linescore)
    if ls_summary["total_innings"] > 0 and (away_score == 0 and home_score == 0):
        away_score = _to_int(ls_summary["away"]["r"], away_score)
        home_score = _to_int(ls_summary["home"]["r"], home_score)

    scoring_plays = (scoring or {}).get("plays", [])
    flow = _analyze_scoring_flow(scoring_plays, ls_summary, away_score, home_score, is_final)

    away_batters = clean_batters((box or {}).get("awayBatters", []))
    home_batters = clean_batters((box or {}).get("homeBatters", []))
    away_pitchers = clean_pitchers((box or {}).get("awayPitchers", []))
    home_pitchers = clean_pitchers((box or {}).get("homePitchers", []))

    away_bt = (box or {}).get("awayBattingTotals", {})
    home_bt = (box or {}).get("homeBattingTotals", {})
    away_pt = (box or {}).get("awayPitchingTotals", {})
    home_pt = (box or {}).get("homePitchingTotals", {})

    away_recap = _build_team_recap(
        "away", away_meta, home_meta, away_score, home_score,
        away_batters, away_pitchers, away_bt, away_pt, flow, is_final, status,
        team_lob=ls_summary["away"]["lob"] if ls_summary["total_innings"] > 0 else None,
    )
    home_recap = _build_team_recap(
        "home", home_meta, away_meta, home_score, away_score,
        home_batters, home_pitchers, home_bt, home_pt, flow, is_final, status,
        team_lob=ls_summary["home"]["lob"] if ls_summary["total_innings"] > 0 else None,
    )

    issue_score = 0
    issue_tags: list[dict[str, str]] = []
    reasons: list[str] = []

    if game_type in ("W", "L", "D", "F"):
        pts = 35 if game_type == "W" else 22
        issue_score += pts
        issue_tags.append({"label": GAME_TYPE_LABELS.get(game_type, "포스트시즌"), "tone": "gold"})
        reasons.append(f"{GAME_TYPE_LABELS.get(game_type, '포스트시즌')} 빅매치")

    if flow["walk_off"]:
        issue_score += 42
        issue_tags.append({"label": "끝내기 승부", "tone": "red"})
        reasons.append(f"{flow['total_innings']}회말 극적인 끝내기 승리")

    if flow["total_innings"] >= 10:
        issue_score += 24 + (flow["total_innings"] - 10) * 4
        issue_tags.append({"label": f"연장 {flow['total_innings']}회", "tone": "red"})
        reasons.append(f"{flow['total_innings']}회까지 이어진 연장 혈투")

    if flow["comeback_team"]:
        winner_name = away_meta["short_ko"] if flow["comeback_team"] == "away" else home_meta["short_ko"]
        issue_score += 22 + min(flow["comeback_deficit"] * 4, 20)
        issue_tags.append({"label": "역전극", "tone": "amber"})
        if flow["comeback_deficit"] >= 2:
            reasons.append(f"{winner_name}, {flow['comeback_deficit']}점 차 열세를 뒤집은 역전승")
        else:
            reasons.append(f"{winner_name}의 후반 역전극")

    total_runs = away_score + home_score
    total_hrs = _to_int(away_bt.get("hr")) + _to_int(home_bt.get("hr"))
    run_diff = abs(away_score - home_score)

    if is_final and run_diff == 1 and not flow["walk_off"]:
        issue_score += 14
        issue_tags.append({"label": "1점차 접전", "tone": "blue"})
        reasons.append("끝까지 긴장감 넘친 1점 차 박빙 승부")

    if total_runs >= 13 or total_hrs >= 5:
        issue_score += 18 + min((total_runs - 12) * 2, 14)
        issue_tags.append({"label": "화력 난타전", "tone": "amber"})
        reasons.append(f"양 팀 합산 {total_runs}득점·{total_hrs}홈런 대폭발")
    elif is_final and run_diff > 0 and (away_score == 0 or home_score == 0):
        issue_score += 14
        issue_tags.append({"label": "완봉승", "tone": "green"})
        shutout_team = away_meta["short_ko"] if home_score == 0 else home_meta["short_ko"]
        reasons.append(f"{shutout_team} 마운드의 완벽한 영봉승")
    elif is_final and total_runs <= 3:
        issue_score += 13
        issue_tags.append({"label": "투수전", "tone": "blue"})
        reasons.append(f"양 팀 합산 {total_runs}득점 팽팽한 투수전")

    all_batters = away_batters + home_batters
    monster_batters = [b for b in all_batters if b["hr"] >= 2 or b["h"] >= 4 or b["rbi"] >= 4]
    if monster_batters:
        mb = sorted(monster_batters, key=lambda x: x["impact"], reverse=True)[0]
        issue_score += 20
        tag_label = f"{mb['hr']}홈런 폭발" if mb["hr"] >= 2 else (f"{mb['rbi']}타점 맹타" if mb["rbi"] >= 4 else f"{mb['h']}안타 폭발")
        issue_tags.append({"label": tag_label, "tone": "red"})
        reasons.append(f"{mb['name']} {_format_batter_line(mb)}")

    all_starters = [p for p in (away_pitchers[:1] + home_pitchers[:1])]
    gem_starters = [p for p in all_starters if (p["outs"] >= 21 and p["er"] <= 1) or p["k"] >= 10]
    if gem_starters:
        gp = sorted(gem_starters, key=lambda x: x["score"], reverse=True)[0]
        issue_score += 18
        tag_label = f"{gp['k']}K 탈삼진쇼" if gp["k"] >= 10 else "선발 역투"
        issue_tags.append({"label": tag_label, "tone": "green"})
        reasons.append(f"{gp['name']} {_format_pitcher_line(gp)}")

    ko_all = away_recap["korean_players"] + home_recap["korean_players"]
    if ko_all:
        issue_score += 16
        ko_names = ", ".join(k["name_ko"] for k in ko_all[:2])
        issue_tags.append({"label": f"🇰🇷 {ko_names}", "tone": "korea"})
        reasons.append(f"코리안 리거 {ko_all[0]['name_ko']} 출전 ({ko_all[0]['line']})")

    if not issue_tags and is_final:
        issue_tags.append({"label": GAME_TYPE_LABELS.get(game_type, "경기 종료"), "tone": "neutral"})

    issue_level = "HOT" if issue_score >= 45 else ("MAJOR" if issue_score >= 28 else ("NOTABLE" if issue_score >= 15 else "NORMAL"))

    winner_side = "away" if (is_final and away_score > home_score) else ("home" if (is_final and home_score > away_score) else None)
    if winner_side == "away":
        issue_headline = f"{away_meta['short_ko']}, {home_meta['short_ko']} 원정서 {away_score}-{home_score} 승 — {away_recap['headline']}"
    elif winner_side == "home":
        issue_headline = f"{home_meta['short_ko']}, {away_meta['short_ko']} 꺾고 {home_score}-{away_score} 승 — {home_recap['headline']}"
    else:
        issue_headline = f"{away_meta['short_ko']} @ {home_meta['short_ko']} ({status})"

    return {
        "game_id": game_id,
        "game_date": _clean_api_str(game_sched.get("game_date", ""), max_len=16),
        "game_datetime": _clean_api_str(game_sched.get("game_datetime", ""), max_len=32),
        "game_datetime_kst": _clean_api_str(game_sched.get("game_datetime_kst", ""), max_len=32),
        "game_type": game_type,
        "game_type_ko": GAME_TYPE_LABELS.get(game_type, "정규시즌"),
        "status": status,
        "is_final": is_final,
        "is_live": is_live,
        "venue": _clean_api_str(game_sched.get("venue_name", ""), max_len=80),
        "away": {
            **away_meta,
            "score": away_score,
            "is_winner": winner_side == "away",
            "probable_pitcher": _clean_api_str(game_sched.get("away_probable_pitcher", ""), max_len=60),
        },
        "home": {
            **home_meta,
            "score": home_score,
            "is_winner": winner_side == "home",
            "probable_pitcher": _clean_api_str(game_sched.get("home_probable_pitcher", ""), max_len=60),
        },
        "decisions": {
            "winner": _clean_api_str(game_sched.get("winning_pitcher", ""), max_len=60),
            "loser": _clean_api_str(game_sched.get("losing_pitcher", ""), max_len=60),
            "save": _clean_api_str(game_sched.get("save_pitcher", ""), max_len=60),
        },
        "linescore": ls_summary,
        "total_hrs": total_hrs,
        "issue_score": issue_score,
        "issue_level": issue_level,
        "issue_tags": issue_tags[:4],
        "issue_headline": issue_headline,
        "issue_reasons": reasons[:3],
        "away_recap": away_recap,
        "home_recap": home_recap,
        "korean_players": ko_all,
    }


def format_full_boxscore(
    game_summary: dict[str, Any],
    box: dict[str, Any] | None,
    scoring: dict[str, Any] | None,
) -> dict[str, Any]:
    """단일 경기 전체 박스스코어 + 원문 문장 없이 사실 기반 한국어 득점 흐름 생성."""
    away_batters = clean_batters((box or {}).get("awayBatters", []))
    home_batters = clean_batters((box or {}).get("homeBatters", []))
    away_pitchers = clean_pitchers((box or {}).get("awayPitchers", []))
    home_pitchers = clean_pitchers((box or {}).get("homePitchers", []))

    scoring_timeline: list[dict[str, Any]] = []
    plays = (scoring or {}).get("plays", [])
    prev_away = 0
    prev_home = 0
    away_short = game_summary["away"]["short_ko"]
    home_short = game_summary["home"]["short_ko"]

    for idx, play in enumerate(plays):
        res = play.get("result", {})
        abt = play.get("about", {})
        half = abt.get("halfInning", "")
        inning = _to_int(abt.get("inning"), 1)
        a_sc = _to_int(res.get("awayScore"), prev_away)
        h_sc = _to_int(res.get("homeScore"), prev_home)
        runs_added = max(1, (a_sc - prev_away) + (h_sc - prev_home))

        is_away_scoring = half == "top"
        team_name = away_short if is_away_scoring else home_short
        event_ko = _clean_api_str(res.get("event_ko"), max_len=24) or classify_scoring_event_ko(
            res.get("description", ""), runs_added
        )

        is_last = idx == len(plays) - 1
        if prev_away == 0 and prev_home == 0:
            situation = "선취점"
        elif (
            is_last
            and not is_away_scoring
            and inning >= 9
            and game_summary.get("is_final")
            and h_sc > a_sc
            and prev_home <= prev_away
        ):
            situation = "끝내기"
        elif a_sc == h_sc:
            situation = "동점"
        elif (is_away_scoring and prev_away <= prev_home and a_sc > h_sc) or (
            not is_away_scoring and prev_home <= prev_away and h_sc > a_sc
        ):
            situation = "역전"
        else:
            situation = "추가점"

        summary_ko = f"{team_name}, {event_ko}{_ro(event_ko)} {runs_added}득점 ({situation})"
        scoring_timeline.append(
            {
                "inning": inning,
                "half": half,
                "half_ko": "초" if half == "top" else "말",
                "team_side": "away" if is_away_scoring else "home",
                "event_ko": event_ko,
                "situation": situation,
                "runs_added": runs_added,
                "summary_ko": summary_ko,
                "away_score": a_sc,
                "home_score": h_sc,
            }
        )
        prev_away, prev_home = a_sc, h_sc

    # 사실 정보만 선택적으로 추출 및 문자열 정제 (영문 서술 노트 제외)
    game_info = [
        {
            "label": FACTUAL_BOX_INFO_LABELS[item["label"]],
            "value": _clean_api_str(item["value"], max_len=100),
        }
        for item in ((box or {}).get("gameBoxInfo") or [])
        if item.get("label") in FACTUAL_BOX_INFO_LABELS and _clean_api_str(item.get("value"), max_len=100)
    ]

    return {
        **game_summary,
        "boxscore": {
            "away_batters": away_batters,
            "home_batters": home_batters,
            "away_batting_totals": (box or {}).get("awayBattingTotals", {}),
            "home_batting_totals": (box or {}).get("homeBattingTotals", {}),
            "away_pitchers": away_pitchers,
            "home_pitchers": home_pitchers,
            "away_pitching_totals": (box or {}).get("awayPitchingTotals", {}),
            "home_pitching_totals": (box or {}).get("homePitchingTotals", {}),
            "game_info": game_info,
        },
        "scoring_plays": scoring_timeline,
    }

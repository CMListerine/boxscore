"""CLI 및 에이전트 출력용 한국어 마크다운 포매터 (외부 문자열 인젝션 이스케이프 적용)."""

from __future__ import annotations

from typing import Any

from boxscore.core.sanitize import escape_md_inline, sanitize_text


def _md(value: Any, max_len: int = 120) -> str:
    return escape_md_inline(value, max_len=max_len)


def _line(value: Any, max_len: int = 240) -> str:
    return sanitize_text(value, max_len=max_len)


def format_meta_md(meta: dict[str, Any]) -> str:
    lines: list[str] = [
        f"# boxscore — {meta['season']} MLB 메타 정보",
        "",
        f"- **시즌**: {meta['season']} ({_md(meta['season_start'])} ~ {_md(meta['season_end'])})",
        f"- **오늘 날짜**: {_md(meta['today'])}",
        f"- **기본 조회일**: `{_md(meta['default_date'])}` ({_line(meta['default_date_note'])})",
        "",
        "## 주요 날짜 바로가기",
    ]
    for q in meta.get("quick_dates", []):
        lines.append(f"- `{_md(q['date'])}` — {_md(q['label'])} ({_md(q['sub'])})")

    lines.extend(["", "## 코리안 리거 추적 목록"])
    ko_str = ", ".join(f"{_md(p['name_ko'])} (`{p['person_id']}`)" for p in meta.get("korean_players", []))
    lines.append(f"- {ko_str}")

    lines.extend(["", "## 30개 구단 약어/ID 목록", "| 약어 | 구단명 | 지구 | 팀 ID |", "|---|---|---|---|"])
    for t in meta.get("teams", []):
        lines.append(f"| `{_md(t['abbr'])}` | {_md(t['name_ko'])} ({_md(t['short_ko'])}) | {_md(t['division_ko'])} | `{t['id']}` |")

    legal = meta.get("legal_notice", {})
    if legal:
        lines.extend(
            [
                "",
                "## 이용 안내",
                f"- {_line(legal.get('disclaimer_ko', ''))}",
                f"- {_line(legal.get('data_terms_ko', ''))}",
                f"- 라이선스: {_md(legal.get('license', 'GPL-3.0-or-later'))} / {_md(legal.get('oss_notice_ko', ''))}",
            ]
        )
    return "\n".join(lines)


def format_daily_md(data: dict[str, Any], top_issues: int = 5) -> str:
    date_str = _md(data.get("date", ""))
    lines: list[str] = [f"# MLB 데일리 박스스코어 요점 정리 ({date_str})"]
    if data.get("date_note"):
        lines.append(f"> {_line(data['date_note'])}")
    if data.get("filtered_korean_only"):
        lines.append("> 🇰🇷 코리안 리거 출전 경기만 필터링되었습니다.")

    total_games = data.get("total_games", 0)
    final_games = data.get("final_games", 0)
    total_hrs = data.get("total_hrs", 0)
    prev_d = _md(data.get("prev_date") or "-")
    next_d = _md(data.get("next_date") or "-")
    lines.extend(
        [
            "",
            f"- **경기 현황**: 총 {total_games}경기 (종료 {final_games}경기) · 전체 홈런 {total_hrs}개",
            f"- **인접 경기일**: 이전 `{prev_d}` / 다음 `{next_d}`",
        ]
    )

    games = data.get("games", [])
    issues = data.get("issues", [])
    if not games:
        lines.extend(["", "해당 날짜에 표시할 경기가 없습니다."])
        return "\n".join(lines)

    hl = data.get("daily_highlights", {})
    tb = hl.get("top_batter")
    tp = hl.get("top_pitcher")
    ko_list = hl.get("korean_players", [])

    lines.extend(["", "## 데일리 하이라이트"])
    if tb:
        ko_tag = f" ({_md(tb['name_ko'])})" if tb.get("name_ko") else ""
        lines.append(
            f"- **오늘의 타자**: {_md(tb['name'])}{ko_tag} [{_md(tb['team_abbr'])}] — "
            f"{_line(tb['line'])} (`game_id: {tb['game_id']}`)"
        )
    if tp:
        ko_tag = f" ({_md(tp['name_ko'])})" if tp.get("name_ko") else ""
        lines.append(
            f"- **오늘의 투수**: {_md(tp['name'])}{ko_tag} [{_md(tp['team_abbr'])}] — "
            f"{_line(tp['line'])} (`game_id: {tp['game_id']}`)"
        )
    if ko_list:
        lines.append("- **🇰🇷 코리안 리거 출전**:")
        for kp in ko_list:
            lines.append(
                f"  - **{_md(kp['name_ko'])}** ({_md(kp['team_ko'])}, {_md(kp['role'])}): "
                f"{_line(kp['line'])} (`game_id: {kp['game_id']}`)"
            )
    else:
        lines.append("- **🇰🇷 코리안 리거**: 출전 기록 없음")

    # 이슈 경기 TOP N
    top_n = max(1, min(int(top_issues), len(issues)))
    lines.extend(["", f"## 이슈 경기 TOP {top_n}"])
    for idx, g in enumerate(issues[:top_n], start=1):
        tags = " ".join(f"`{_md(t['label'])}`" for t in g.get("issue_tags", []))
        away = g["away"]
        home = g["home"]
        lines.append(
            f"\n### {idx}. {_md(away['short_ko'])} {away['score']} - {home['score']} {_md(home['short_ko'])} "
            f"({_md(g['status'])}, `game_id: {g['game_id']}`)"
        )
        if tags:
            lines.append(f"- **태그**: {tags} (이슈 점수: {g['issue_score']})")
        if g.get("issue_headline"):
            lines.append(f"- **핵심**: {_line(g['issue_headline'])}")

        for side_label, recap in (("원정", g["away_recap"]), ("홈", g["home_recap"])):
            lines.append(
                f"- **{side_label} · {_md(recap['short_ko'])} ({_md(recap['result_ko'])})**: {_line(recap['headline'])}"
            )
            for b in recap.get("bullets", [])[:4]:
                lines.append(f"  - [{_md(b['category'])}] {_line(b['text'])}")

    # 전체 스코어보드 표
    lines.extend(
        [
            "",
            "## 전체 스코어보드",
            "| Game ID | 원정 | 점수 | 홈 | 상태 | 주요 태그 |",
            "|---|---|---:|---|---|---|",
        ]
    )
    for g in games:
        away = g["away"]
        home = g["home"]
        score_txt = f"{away['score']} - {home['score']}"
        tags = ", ".join(_md(t["label"]) for t in g.get("issue_tags", [])[:3]) or "-"
        lines.append(
            f"| `{g['game_id']}` | {_md(away['short_ko'])} ({_md(away['abbr'])}) | **{score_txt}** | "
            f"{_md(home['short_ko'])} ({_md(home['abbr'])}) | {_md(g['status'])} | {tags} |"
        )

    return "\n".join(lines)


def format_game_detail_md(detail: dict[str, Any]) -> str:
    away = detail["away"]
    home = detail["home"]
    lines: list[str] = [
        f"# {_md(away['name_ko'])} ({_md(away['abbr'])}) {away['score']} - {home['score']} "
        f"{_md(home['name_ko'])} ({_md(home['abbr'])})",
        "",
        f"- **날짜**: {_md(detail.get('game_date', '-'))} · **구분**: {_md(detail.get('game_type_ko', '정규시즌'))} · "
        f"**상태**: {_md(detail.get('status', '-'))}",
        f"- **구장**: {_md(detail.get('venue', '-'))} · **Game ID**: `{detail['game_id']}`",
    ]
    dec = detail.get("decisions", {})
    dec_parts = []
    if dec.get("winner"):
        dec_parts.append(f"승: {_md(dec['winner'])}")
    if dec.get("loser"):
        dec_parts.append(f"패: {_md(dec['loser'])}")
    if dec.get("save"):
        dec_parts.append(f"세: {_md(dec['save'])}")
    if dec_parts:
        lines.append(f"- **투수 결정**: {' / '.join(dec_parts)}")

    # 이닝별 라인스코어
    ls = detail.get("linescore", {})
    innings = ls.get("innings", [])
    if innings:
        header_cols = ["팀"] + [str(i["num"]) for i in innings] + ["R", "H", "E"]
        sep_cols = ["---"] + ["---:"] * (len(innings) + 3)
        away_row = [_md(away["abbr"])] + [str("-" if i["away"] is None else i["away"]) for i in innings] + [
            str(ls["away"]["r"]),
            str(ls["away"]["h"]),
            str(ls["away"]["e"]),
        ]
        home_row = [_md(home["abbr"])] + [str("-" if i["home"] is None else i["home"]) for i in innings] + [
            str(ls["home"]["r"]),
            str(ls["home"]["h"]),
            str(ls["home"]["e"]),
        ]
        lines.extend(
            [
                "",
                "## 이닝별 라인스코어",
                "| " + " | ".join(header_cols) + " |",
                "| " + " | ".join(sep_cols) + " |",
                "| " + " | ".join(away_row) + " |",
                "| " + " | ".join(home_row) + " |",
            ]
        )

    # 팀별 요점 정리
    lines.extend(["", "## 팀별 요점 정리"])
    for label, recap in (("원정", detail["away_recap"]), ("홈", detail["home_recap"])):
        lines.append(f"\n### {label} · {_md(recap['team_ko'])} ({_md(recap['result_ko'])})")
        lines.append(f"- **요약**: {_line(recap['headline'])}")
        for b in recap.get("bullets", []):
            lines.append(f"- **[{_md(b['category'])}]** {_line(b['text'])}")

    # 사실 기반 득점 흐름
    scoring_plays = detail.get("scoring_plays", [])
    if scoring_plays:
        lines.extend(["", "## 득점 흐름 (사실 기반 요약)"])
        for sp in scoring_plays:
            lines.append(
                f"- **{sp['inning']}회{_md(sp['half_ko'])}** ({sp['away_score']}-{sp['home_score']}): {_line(sp['summary_ko'])}"
            )

    # 풀 박스스코어
    box = detail.get("boxscore", {})
    for side_title, batters, totals, pitchers in (
        (
            f"{_md(away['name_ko'])} ({_md(away['abbr'])})",
            box.get("away_batters", []),
            box.get("away_batting_totals", {}),
            box.get("away_pitchers", []),
        ),
        (
            f"{_md(home['name_ko'])} ({_md(home['abbr'])})",
            box.get("home_batters", []),
            box.get("home_batting_totals", {}),
            box.get("home_pitchers", []),
        ),
    ):
        lines.extend(["", f"## {side_title} 박스스코어"])
        if batters:
            lines.extend(
                [
                    "### 타자",
                    "| 선수 | 포지션 | AB | R | H | HR | RBI | BB | K | AVG | OPS |",
                    "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
                ]
            )
            for b in batters:
                prefix = "↳ " if b.get("substitution") else ""
                ko_mark = " 🇰🇷" if b.get("is_korean") else ""
                lines.append(
                    f"| {prefix}{_md(b['display_name'])}{ko_mark} | {_md(b['position'])} | "
                    f"{b['ab']} | {b['r']} | {b['h']} | {b['hr']} | {b['rbi']} | {b['bb']} | {b['k']} | "
                    f"{_md(b['avg'])} | {_md(b['ops'])} |"
                )
            if totals:
                lines.append(
                    f"| **합계** | - | **{totals.get('ab', '')}** | **{totals.get('r', '')}** | "
                    f"**{totals.get('h', '')}** | **{totals.get('hr', '')}** | **{totals.get('rbi', '')}** | "
                    f"**{totals.get('bb', '')}** | **{totals.get('k', '')}** | - | - |"
                )

        if pitchers:
            lines.extend(
                [
                    "",
                    "### 투수",
                    "| 선수 | IP | H | R | ER | BB | K | HR | 투구수 | ERA | 비고 |",
                    "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
                ]
            )
            for p in pitchers:
                ko_mark = " 🇰🇷" if p.get("is_korean") else ""
                pitches = str(p["pitches"]) if p.get("pitches") else "-"
                lines.append(
                    f"| {_md(p['display_name'])}{ko_mark} | {_md(p['ip'])} | {p['h']} | {p['r']} | {p['er']} | "
                    f"{p['bb']} | {p['k']} | {p['hr']} | {pitches} | {_md(p['era'])} | {_md(p.get('note') or '-')} |"
                )

    game_info = box.get("game_info", [])
    if game_info:
        lines.extend(["", "## 경기 참고 정보"])
        for info in game_info:
            lines.append(f"- **{_md(info['label'])}**: {_md(info['value'])}")

    return "\n".join(lines)


def format_standings_md(data: dict[str, Any]) -> str:
    season = data.get("season", "")
    league = _md(data.get("league", "ALL"))
    lines: list[str] = [f"# {season} MLB 팀 순위 ({league})"]

    if "divisions" in data:
        lines.extend(["", "## 지구별 순위"])
        for div in data["divisions"]:
            lines.extend(
                [
                    "",
                    f"### {_md(div['name_ko'])} ({_md(div['name'])})",
                    "| 순위 | 팀 | 승 | 패 | 승률 | 게임차 | L10 | 연속 | 득실차 |",
                    "|---:|---|---:|---:|---:|---:|---|---|---:|",
                ]
            )
            for t in div.get("teams", []):
                clinch = f" ({_md(t['clinch'])})" if t.get("clinch") else ""
                diff_str = f"+{t['diff']}" if t["diff"] > 0 else str(t["diff"])
                lines.append(
                    f"| {t['div_rank']} | {_md(t['name_ko'])} (`{_md(t['abbr'])}`){clinch} | "
                    f"{t['w']} | {t['l']} | {_md(t['pct'])} | {_md(t['gb'])} | {_md(t['l10'])} | {_md(t['streak'])} | {diff_str} |"
                )

    if "wildcard" in data:
        lines.extend(["", "## 와일드카드 순위"])
        for lg, rows in data["wildcard"].items():
            lines.extend(
                [
                    "",
                    f"### {_md(lg)} 와일드카드",
                    "| 순위 | 팀 | 승 | 패 | 승률 | WC 게임차 | L10 | 연속 |",
                    "|---:|---|---:|---:|---:|---:|---|---|",
                ]
            )
            for idx, t in enumerate(rows[:8], start=1):
                mark = "★ " if idx <= 3 else ""
                lines.append(
                    f"| {idx} | {mark}{_md(t['name_ko'])} (`{_md(t['abbr'])}`) | "
                    f"{t['w']} | {t['l']} | {_md(t['pct'])} | {_md(t['wc_gb'])} | {_md(t['l10'])} | {_md(t['streak'])} |"
                )

    if "overall" in data:
        lines.extend(
            [
                "",
                "## 통합 순위",
                "| 순위 | 팀 | 지구 | 승 | 패 | 승률 | 득실차 | L10 |",
                "|---:|---|---|---:|---:|---:|---:|---|",
            ]
        )
        for idx, t in enumerate(data["overall"], start=1):
            diff_str = f"+{t['diff']}" if t["diff"] > 0 else str(t["diff"])
            lines.append(
                f"| {idx} | {_md(t['name_ko'])} (`{_md(t['abbr'])}`) | {_md(t['division_ko'])} | "
                f"{t['w']} | {t['l']} | {_md(t['pct'])} | {diff_str} | {_md(t['l10'])} |"
            )

    return "\n".join(lines)


def format_leaders_md(data: dict[str, Any]) -> str:
    season = data.get("season", "")
    group_ko = "투수" if data.get("group") == "pitching" else "타자"
    league = _md(data.get("league", "ALL"))
    lines: list[str] = [f"# {season} MLB 개인 순위 — {group_ko} ({league})"]

    for cat in data.get("categories", []):
        lines.extend(
            [
                "",
                f"## {_md(cat['label'])} ({_md(cat['abbr'])})",
                "| 순위 | 선수 | 팀 | 기록 |",
                "|---:|---|---|---:|",
            ]
        )
        for row in cat.get("leaders", []):
            name = (
                f"{_md(row['name_ko'])} ({_md(row['name'])}) 🇰🇷"
                if row.get("is_korean")
                else _md(row["name"])
            )
            lines.append(
                f"| {row['rank']} | {name} | {_md(row['team_ko'])} (`{_md(row['team_abbr'])}`) | **{_md(row['value'])}** |"
            )

    return "\n".join(lines)


def format_team_recaps_md(data: dict[str, Any]) -> str:
    team = data["team"]
    season = data.get("season", "")
    month_txt = f" ({data['month']}월)" if data.get("month") else ""
    lines: list[str] = [f"# {_md(team['name_ko'])} (`{_md(team['abbr'])}`) — {season} 시즌 팀 리캡{month_txt}"]

    st = data.get("standing")
    if st:
        diff_str = f"+{st['diff']}" if st["diff"] > 0 else str(st["diff"])
        lines.extend(
            [
                "",
                "## 시즌 성적",
                f"- **지구**: {_md(st['division_ko'])} {st['div_rank']}위 (게임차 {_md(st['gb'])})",
                f"- **전적**: {st['w']}승 {st['l']}패 (승률 {_md(st['pct'])}, 득실차 {diff_str})",
                f"- **최근 흐름**: L10 {_md(st['l10'])} · 연속 {_md(st['streak'])} · 홈 {_md(st['home'])} / 원정 {_md(st['away'])}",
            ]
        )

    profile = data.get("profile", {})
    hit = profile.get("hitting", {})
    pit = profile.get("pitching", {})
    if hit or pit:
        lines.extend(
            [
                "",
                "## 팀 주요 스탯",
                f"- **타격**: 타율 {_md(hit.get('avg', '-'))} · OPS {_md(hit.get('ops', '-'))} · 홈런 {hit.get('hr', 0)} · 득점 {hit.get('runs', 0)} · 도루 {hit.get('sb', 0)}",
                f"- **투구**: ERA {_md(pit.get('era', '-'))} · WHIP {_md(pit.get('whip', '-'))} · 탈삼진 {pit.get('so', 0)} · 세이브 {pit.get('saves', 0)} · 완봉 {pit.get('shutouts', 0)}",
            ]
        )

    top_hitters = profile.get("top_hitters", [])
    if top_hitters:
        lines.extend(
            [
                "",
                "### 핵심 타자 TOP 6",
                "| 선수 | 포지션 | AVG | OPS | HR | RBI | SB |",
                "|---|---|---:|---:|---:|---:|---:|",
            ]
        )
        for p in top_hitters:
            name = f"{_md(p['name_ko'])} ({_md(p['name'])}) 🇰🇷" if p.get("name_ko") else _md(p["name"])
            lines.append(
                f"| {name} | {_md(p['position'])} | {_md(p['avg'])} | {_md(p['ops'])} | {p['hr']} | {p['rbi']} | {p['sb']} |"
            )

    top_pitchers = profile.get("top_pitchers", [])
    if top_pitchers:
        lines.extend(
            [
                "",
                "### 핵심 투수 TOP 6",
                "| 선수 | ERA | WHIP | 승-패 | SV | IP | SO |",
                "|---|---:|---:|---|---:|---:|---:|",
            ]
        )
        for p in top_pitchers:
            name = f"{_md(p['name_ko'])} ({_md(p['name'])}) 🇰🇷" if p.get("name_ko") else _md(p["name"])
            lines.append(
                f"| {name} | {_md(p['era'])} | {_md(p['whip'])} | {p['w']}-{p['l']} | {p['sv']} | {_md(p['ip'])} | {p['so']} |"
            )

    recaps = data.get("recaps", [])
    lines.extend(["", f"## 경기별 박스스코어 요점 타임라인 (총 {data.get('total_games_in_range', 0)}경기 중 최근 {len(recaps)}경기)"])
    if not recaps:
        lines.append("- 조회 기간 내 종료된 경기가 없습니다.")
    for item in recaps:
        opp = item["opponent"]
        recap = item["recap"]
        tags = " ".join(f"`{_md(t['label'])}`" for t in item.get("issue_tags", [])[:3])
        lines.append(
            f"\n### {_md(item['game_date'])} ({_md(item['home_away_label'])}) vs {_md(opp['short_ko'])} ({_md(opp['abbr'])}) — "
            f"{item['team_score']}:{item['opp_score']} **{_md(recap['result_ko'])}** (`game_id: {item['game_id']}`)"
        )
        if tags:
            lines.append(f"- **태그**: {tags}")
        lines.append(f"- **요약**: {_line(recap['headline'])}")
        for b in recap.get("bullets", []):
            lines.append(f"  - [{_md(b['category'])}] {_line(b['text'])}")

    return "\n".join(lines)

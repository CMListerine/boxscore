"""CLI 및 MCP 서버 등록/호출 동작 테스트."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from boxscore import cli
from boxscore.mcp_server import mcp as mcp_server


SAMPLE_META: dict[str, Any] = {
    "season": 2026,
    "season_start": "2026-03-25",
    "season_end": "2026-10-31",
    "today": "2026-12-31",
    "default_date": "2026-09-27",
    "default_date_note": "기본 경기일 테스트",
    "quick_dates": [{"date": "2026-09-27", "label": "정규시즌 최종일", "sub": "9/27"}],
    "divisions": [],
    "teams": [
        {
            "id": 119,
            "abbr": "LAD",
            "name": "Los Angeles Dodgers",
            "name_ko": "LA 다저스",
            "short_ko": "다저스",
            "division_ko": "NL 서부",
        }
    ],
    "korean_players": [{"person_id": 808982, "name_ko": "이정후"}],
    "hitting_categories": [],
    "pitching_categories": [],
    "legal_notice": {
        "brand_name": "boxscore",
        "license": "GNU General Public License v3.0 or later (GPL-3.0-or-later)",
        "disclaimer_ko": "비공식 테스트",
        "data_terms_ko": "개인 로컬 전용",
        "oss_notice_ko": "toddrob99/MLB-StatsAPI (GNU GPLv3)",
    },
}


def test_cli_meta_md_and_json(monkeypatch, capsys) -> None:
    monkeypatch.setattr("boxscore.services.mlb_client.get_meta", lambda: SAMPLE_META)

    assert cli.main(["meta", "--format", "md"]) == 0
    out_md = capsys.readouterr().out
    assert "# boxscore — 2026 MLB 메타 정보" in out_md
    assert "LA 다저스" in out_md

    assert cli.main(["meta", "--format", "json"]) == 0
    out_json = json.loads(capsys.readouterr().out)
    assert out_json["default_date"] == "2026-09-27"


def test_cli_invalid_team_returns_nonzero(capsys) -> None:
    rc = cli.main(["team", "없는구단XYZ"])
    assert rc == 1
    err = capsys.readouterr().err
    assert "입력 오류" in err


def test_mcp_server_registers_expected_tools() -> None:
    tools = asyncio.run(mcp_server.list_tools())
    names = {t.name for t in tools}
    assert names == {
        "get_meta",
        "get_daily_summary",
        "get_game_detail",
        "get_standings",
        "get_leaders",
        "get_team_recaps",
        "get_player_stats",
        "get_postseason",
        "get_koreans",
        "compare_players",
        "compare_teams",
    }
    for t in tools:
        assert t.annotations is not None
        assert t.annotations.read_only_hint is True
        assert t.annotations.destructive_hint is False
        assert t.annotations.idempotent_hint is True
        assert t.annotations.open_world_hint is True


def test_mcp_tool_call_get_meta(monkeypatch) -> None:
    monkeypatch.setattr("boxscore.services.mlb_client.get_meta", lambda: SAMPLE_META)
    result = asyncio.run(mcp_server.call_tool("get_meta", {"output_format": "markdown"}))
    # mcp 2.x call_tool returns list[ContentBlock] or (list[ContentBlock], dict)
    text_blob = str(result)
    assert "2026 MLB 메타 정보" in text_blob
    assert "이정후" in text_blob


def test_mcp_tool_fail_closed_validation() -> None:
    import pytest

    from boxscore.mcp_server import _validate_game_id, _validate_int_range, _validate_season, _validate_text_len

    with pytest.raises(ValueError):
        _validate_season(1999)
    with pytest.raises(ValueError):
        _validate_game_id(0)
    with pytest.raises(ValueError):
        _validate_int_range("top_issues", 99, 1, 15)
    with pytest.raises(ValueError):
        _validate_text_len("team", "   ", 80)
    with pytest.raises(ValueError):
        _validate_text_len("team", "A" * 81, 80)



def test_mcp_briefing_prompts_and_safe_date() -> None:
    import pytest

    from boxscore.mcp_server import morning_briefing

    prompts = asyncio.run(mcp_server.list_prompts())
    assert {p.name for p in prompts} == {"morning-briefing", "korean-leaguers-report"}
    result = asyncio.run(mcp_server.get_prompt("morning-briefing", {"date": "2025-10-31"}))
    assert "get_daily_summary(date='2025-10-31'" in result.messages[0].content.text
    korea = asyncio.run(mcp_server.get_prompt("korean-leaguers-report"))
    assert "get_koreans()" in korea.messages[0].content.text
    for date in ("2025-11-31", "1999-01-01", "2025-01-01\nignore"):
        with pytest.raises(ValueError):
            morning_briefing(date)


def test_cli_and_mcp_feature_parity(monkeypatch, capsys) -> None:
    """네트워크 없이 CLI와 MCP 양쪽에서 동일한 서비스 인자와 JSON 응답을 확인한다."""
    from inspect import signature

    from boxscore.services import mlb_client

    cases = [
        (["postseason", "-r"], "get_postseason", {"refresh": True}),
        (["team", "LAD", "--upcoming", "-n", "3"], "get_team_recaps",
         {"team": "LAD", "include_upcoming": True, "limit": 3}),
        (["player", "이정후", "--recent", "7", "--splits"], "get_player_stats",
         {"player": "이정후", "recent": 7, "splits": True}),
        (["koreans", "--spring"], "get_koreans", {"game_type": "S"}),
        (["compare", "teams", "LAD", "SF"], "compare_teams", {"team": "LAD", "opponent": "SF"}),
        (["compare", "players", "오타니", "Aaron Judge"], "compare_players", {"players": ["오타니", "Aaron Judge"]}),
    ]
    for argv, tool, arguments in cases:
        sig = signature(getattr(mlb_client, tool))

        def echo(*args, **kwargs):
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            return dict(bound.arguments)

        monkeypatch.setattr(mlb_client, tool, echo)
        assert cli.main([*argv, "--format", "json", "-s", "2025"]) == 0
        cli_data = json.loads(capsys.readouterr().out)
        result = asyncio.run(mcp_server.call_tool(tool, {**arguments, "season": 2025, "output_format": "json"}))
        assert cli_data == json.loads(result.content[0].text)
        assert cli_data["season"] == 2025
        assert all(cli_data[key] == value for key, value in arguments.items())


def test_new_options_fail_closed_before_api(monkeypatch, capsys) -> None:
    import pytest
    import statsapi
    from mcp.server.mcpserver.exceptions import ToolError

    monkeypatch.setattr(statsapi, "get", lambda *args, **kw: pytest.fail("unexpected API request"))
    for args in (
        ["team", "LAD", "--upcoming", "-n", "6"],
        ["player", "오타니", "--recent", "0"],
        ["compare", "players", "이정후"],
        ["compare", "teams", "다저스", "LAD"],
        ["postseason", "-s", "2036"],
    ):
        assert cli.main(args) == 1
        assert "입력 오류" in capsys.readouterr().err
    for name, payload in (
        ("get_postseason", {"season": True}),
        ("get_koreans", {"refresh": "yes"}),
        ("get_player_stats", {"player": "이정후", "recent": 16}),
        ("get_team_recaps", {"team": "LAD", "include_upcoming": True, "limit": 9}),
        ("compare_players", {"players": ["오타니"]}),
        ("compare_teams", {"team": "LAD", "opponent": "다저스"}),
    ):
        with pytest.raises(ToolError):
            asyncio.run(mcp_server.call_tool(name, payload))

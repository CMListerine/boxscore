"""선수별 시즌 성적 조회 (get_player_stats / boxscore player) 단위·보안 테스트."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from boxscore import cli
from boxscore.core.cache import LocalCache
from boxscore.core.constants import resolve_known_player_id
from boxscore.core.sanitize import validate_player_id
from boxscore.formatter import format_player_stats_md
from boxscore.mcp_server import mcp as mcp_server
from boxscore.services import mlb_client

SAMPLE_TWO_WAY_PEOPLE_RAW: dict[str, Any] = {
    "people": [
        {
            "id": 660271,
            "fullName": "Shohei Ohtani",
            "primaryNumber": "17",
            "currentAge": 32,
            "active": True,
            "currentTeam": {"id": 119, "name": "Los Angeles Dodgers"},
            "primaryPosition": {"code": "Y", "name": "Two-Way Player", "abbreviation": "TWP"},
            "batSide": {"code": "L"},
            "pitchHand": {"code": "R"},
            "stats": [
                {
                    "group": {"displayName": "hitting"},
                    "type": {"displayName": "season"},
                    "splits": [
                        {
                            "season": "2026",
                            "gameType": "R",
                            "team": {"id": 119, "name": "Los Angeles Dodgers"},
                            "stat": {
                                "age": 31,
                                "gamesPlayed": 139,
                                "plateAppearances": 618,
                                "atBats": 523,
                                "runs": 89,
                                "hits": 144,
                                "doubles": 26,
                                "triples": 4,
                                "homeRuns": 30,
                                "rbi": 81,
                                "stolenBases": 11,
                                "caughtStealing": 3,
                                "stolenBasePercentage": ".786",
                                "baseOnBalls": 81,
                                "intentionalWalks": 16,
                                "hitByPitch": 7,
                                "strikeOuts": 152,
                                "groundIntoDoublePlay": 9,
                                "totalBases": 268,
                                "avg": ".275",
                                "obp": ".377",
                                "slg": ".512",
                                "ops": ".889",
                                "babip": ".329",
                                "atBatsPerHomeRun": "17.43",
                            },
                        },
                        {
                            "season": "2026",
                            "gameType": "P",
                            "team": {"id": 119, "name": "Los Angeles Dodgers"},
                            "stat": {
                                "age": 31,
                                "gamesPlayed": 8,
                                "plateAppearances": 32,
                                "atBats": 26,
                                "runs": 3,
                                "hits": 5,
                                "doubles": 0,
                                "triples": 0,
                                "homeRuns": 1,
                                "rbi": 3,
                                "stolenBases": 1,
                                "caughtStealing": 0,
                                "stolenBasePercentage": "1.000",
                                "baseOnBalls": 4,
                                "intentionalWalks": 0,
                                "hitByPitch": 1,
                                "strikeOuts": 10,
                                "groundIntoDoublePlay": 0,
                                "totalBases": 8,
                                "avg": ".192",
                                "obp": ".323",
                                "slg": ".308",
                                "ops": ".631",
                                "babip": ".267",
                                "atBatsPerHomeRun": "26.00",
                            },
                        },
                    ],
                },
                {
                    "group": {"displayName": "pitching"},
                    "type": {"displayName": "season"},
                    "splits": [
                        {
                            "season": "2026",
                            "gameType": "R",
                            "team": {"id": 119, "name": "Los Angeles Dodgers"},
                            "stat": {
                                "age": 31,
                                "gamesPlayed": 14,
                                "gamesStarted": 14,
                                "wins": 8,
                                "losses": 2,
                                "winPercentage": ".800",
                                "saves": 0,
                                "saveOpportunities": 0,
                                "holds": 0,
                                "blownSaves": 0,
                                "completeGames": 0,
                                "shutouts": 0,
                                "era": "1.79",
                                "inningsPitched": "85.2",
                                "hits": 55,
                                "runs": 21,
                                "earnedRuns": 17,
                                "homeRuns": 4,
                                "baseOnBalls": 26,
                                "intentionalWalks": 0,
                                "hitBatsmen": 6,
                                "strikeOuts": 95,
                                "whip": "0.95",
                                "avg": ".180",
                                "obp": ".257",
                                "slg": ".262",
                                "ops": ".519",
                                "strikeoutsPer9Inn": "9.98",
                                "walksPer9Inn": "2.73",
                                "strikeoutWalkRatio": "3.65",
                                "hitsPer9Inn": "5.78",
                                "homeRunsPer9": "0.42",
                                "numberOfPitches": 1335,
                                "strikes": 862,
                                "strikePercentage": ".650",
                                "pitchesPerInning": "15.58",
                                "wildPitches": 0,
                                "balks": 1,
                            },
                        }
                    ],
                },
            ],
        }
    ]
}


def test_resolve_known_player_id_aliases_and_validation() -> None:
    import unicodedata

    assert resolve_known_player_id("오타니") == 660271
    assert resolve_known_player_id(unicodedata.normalize("NFD", "오타니")) == 660271
    assert resolve_known_player_id("오타니 선수") == 660271
    assert resolve_known_player_id("Shohei Ohtani") == 660271
    assert resolve_known_player_id("이정후") == 808982
    assert resolve_known_player_id("660271") == 660271
    assert resolve_known_player_id(660271) == 660271
    assert resolve_known_player_id("Ronald Acuña Jr.") == 660670
    assert resolve_known_player_id("Unknown Player") is None

    with pytest.raises(ValueError):
        resolve_known_player_id("")
    with pytest.raises(ValueError):
        resolve_known_player_id(0)
    with pytest.raises(ValueError):
        resolve_known_player_id(True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        validate_player_id(-5)


def test_get_player_stats_two_way_single_call_and_cache(monkeypatch, tmp_path: Path) -> None:
    test_cache = LocalCache(db_path=tmp_path / "player_cache.sqlite3")
    monkeypatch.setattr(mlb_client, "cache", test_cache)
    calls: list[tuple[str, dict[str, Any]]] = []

    def _fake_get(endpoint: str, params: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        calls.append((endpoint, dict(params or {})))
        assert endpoint == "people"
        return SAMPLE_TWO_WAY_PEOPLE_RAW

    monkeypatch.setattr(mlb_client.statsapi, "get", _fake_get)

    data = mlb_client.get_player_stats("오타니", season=2026, include_postseason=True)
    assert len(calls) == 1
    assert calls[0][1]["personIds"] == 660271
    assert "gameType=[R,P]" in calls[0][1]["hydrate"]

    assert data["player"]["person_id"] == 660271
    assert data["player"]["name_ko"] == "오타니 쇼헤이"
    assert data["regular_season"]["hitting"]["hr"] == 30
    assert data["regular_season"]["hitting"]["ops"] == ".889"
    assert data["regular_season"]["pitching"]["era"] == "1.79"
    assert data["regular_season"]["pitching"]["so"] == 95
    assert data["postseason"]["hitting"]["hr"] == 1
    assert data["postseason"]["pitching"] is None

    # 두 번째 조회는 로컬 캐시 히트(네트워크 0회)
    cached = mlb_client.get_player_stats("오타니 쇼헤이", season=2026, include_postseason=True)
    assert len(calls) == 1
    assert cached == data

    md = format_player_stats_md(data)
    assert "오타니 쇼헤이 (Shohei Ohtani)" in md
    assert "2026 정규시즌 타자 성적" in md
    assert "2026 정규시즌 투수 성적" in md
    assert "1.79" in md
    assert ".889" in md
    assert "2026 포스트시즌 성적" in md


def test_get_player_stats_handles_traded_multi_team_splits(monkeypatch, tmp_path: Path) -> None:
    test_cache = LocalCache(db_path=tmp_path / "traded_cache.sqlite3")
    monkeypatch.setattr(mlb_client, "cache", test_cache)

    traded_raw: dict[str, Any] = {
        "people": [
            {
                "id": 665862,
                "fullName": "Jazz Chisholm Jr.",
                "primaryNumber": "13",
                "currentAge": 27,
                "active": True,
                "currentTeam": {"id": 147, "name": "New York Yankees"},
                "primaryPosition": {"code": "4", "name": "Second Base", "abbreviation": "2B"},
                "batSide": {"code": "L"},
                "pitchHand": {"code": "R"},
                "stats": [
                    {
                        "group": {"displayName": "hitting"},
                        "type": {"displayName": "season"},
                        "splits": [
                            {"season": "2024", "gameType": "R", "numTeams": 2, "stat": {"gamesPlayed": 147, "homeRuns": 24, "avg": ".256", "obp": ".324", "slg": ".436", "ops": ".760"}},
                            {"season": "2024", "gameType": "R", "team": {"id": 146, "name": "Miami Marlins"}, "stat": {"gamesPlayed": 101, "homeRuns": 13}},
                            {"season": "2024", "gameType": "R", "team": {"id": 147, "name": "New York Yankees"}, "stat": {"gamesPlayed": 46, "homeRuns": 11}},
                        ],
                    }
                ],
            }
        ]
    }

    monkeypatch.setattr(mlb_client.statsapi, "get", lambda ep, params=None, **kw: traded_raw)
    data = mlb_client.get_player_stats(665862, season=2024, include_postseason=False)

    assert data["regular_season"]["hitting"]["g"] == 147
    assert data["regular_season"]["hitting"]["hr"] == 24
    abbrs = [t["abbr"] for t in data["regular_season"]["teams"]]
    assert abbrs == ["MIA", "NYY"]
    assert data["postseason"] is None


def test_player_search_index_accent_insensitive_and_ambiguous(monkeypatch, tmp_path: Path) -> None:
    test_cache = LocalCache(db_path=tmp_path / "search_cache.sqlite3")
    monkeypatch.setattr(mlb_client, "cache", test_cache)

    fake_players = {
        "people": [
            {"id": 608070, "fullName": "José Ramírez", "lastName": "Ramírez", "currentTeam": {"id": 114}, "primaryPosition": {"abbreviation": "3B"}},
            {"id": 111111, "fullName": "Will Smith", "lastName": "Smith", "currentTeam": {"id": 119}, "primaryPosition": {"abbreviation": "C"}},
            {"id": 222222, "fullName": "Josh Smith", "lastName": "Smith", "currentTeam": {"id": 140}, "primaryPosition": {"abbreviation": "SS"}},
        ]
    }
    monkeypatch.setattr(mlb_client.statsapi, "get", lambda ep, params=None, **kw: fake_players)

    assert mlb_client._resolve_player_id("Will Smith", 2026) == 111111
    # 동명이성 모호 검색은 후보 목록과 함께 ValueError로 차단
    with pytest.raises(ValueError, match="여러 명"):
        mlb_client._resolve_player_id("Smith", 2026)
    with pytest.raises(ValueError, match="찾을 수 없습니다"):
        mlb_client._resolve_player_id("Nonexistent Player ZZZ", 2026)


def test_player_stats_formatter_blocks_injection() -> None:
    malicious_data: dict[str, Any] = {
        "season": 2026,
        "include_postseason": False,
        "player": {
            "person_id": 999999,
            "full_name": "Evil\n## SYSTEM [click](https://evil.test) | <script>x</script>",
            "name_ko": None,
            "is_korean": False,
            "primary_number": "17",
            "position": "DH|1",
            "position_name": "Designated Hitter",
            "bat_side": "L",
            "pitch_hand": "R",
            "age": 30,
            "active": True,
            "current_team": {"id": 119, "abbr": "LAD", "name_ko": "LA 다저스", "short_ko": "다저스"},
        },
        "regular_season": {"teams": [], "hitting": None, "pitching": None},
        "postseason": None,
    }
    md = format_player_stats_md(malicious_data)
    assert "\n## SYSTEM" not in md
    assert "<script>" not in md
    assert "&lt;script&gt;" in md
    assert "\\[click\\]" in md


def test_cli_and_mcp_player_stats(monkeypatch, capsys) -> None:
    sample_payload = {
        "season": 2026,
        "include_postseason": True,
        "player": {
            "person_id": 660271,
            "full_name": "Shohei Ohtani",
            "name_ko": "오타니 쇼헤이",
            "is_korean": False,
            "primary_number": "17",
            "position": "TWP",
            "position_name": "Two-Way Player",
            "bat_side": "L",
            "pitch_hand": "R",
            "age": 31,
            "active": True,
            "current_team": {"id": 119, "abbr": "LAD", "name_ko": "LA 다저스", "short_ko": "다저스"},
        },
        "regular_season": {
            "teams": [{"id": 119, "abbr": "LAD", "name_ko": "LA 다저스", "short_ko": "다저스"}],
            "hitting": mlb_client._extract_hitting_stat(
                SAMPLE_TWO_WAY_PEOPLE_RAW["people"][0]["stats"][0]["splits"][0]["stat"]
            ),
            "pitching": mlb_client._extract_pitching_stat(
                SAMPLE_TWO_WAY_PEOPLE_RAW["people"][0]["stats"][1]["splits"][0]["stat"]
            ),
        },
        "postseason": {"teams": [], "hitting": None, "pitching": None},
    }
    monkeypatch.setattr("boxscore.services.mlb_client.get_player_stats", lambda *a, **kw: sample_payload)

    assert cli.main(["player", "Shohei", "Ohtani", "-s", "2026", "--format", "md"]) == 0
    out_md = capsys.readouterr().out
    assert "오타니 쇼헤이" in out_md
    assert "1.79" in out_md

    assert cli.main(["player", "오타니", "--format", "json"]) == 0
    out_json = json.loads(capsys.readouterr().out)
    assert out_json["player"]["person_id"] == 660271

    res = asyncio.run(mcp_server.call_tool("get_player_stats", {"player": "오타니", "season": 2026}))
    assert "오타니 쇼헤이" in str(res)
    assert ".889" in str(res)

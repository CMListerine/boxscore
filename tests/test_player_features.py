"""선수 일지·상황별 성적·코리안 리거 현황·선수 비교의 오프라인 회귀 테스트."""

import json

import pytest

from boxscore.core.cache import LocalCache
from boxscore.core.constants import KOREAN_PLAYERS
from boxscore.formatter import format_koreans_md, format_player_comparison_md, format_player_stats_md
from boxscore.services import mlb_client


@pytest.fixture
def people(monkeypatch, tmp_path):
    records, calls = [], []
    monkeypatch.setattr(mlb_client, "cache", LocalCache(tmp_path / "players.sqlite"))
    monkeypatch.setattr(mlb_client, "_LAST_REFRESH_AT", {})

    def fake_get(endpoint, params):
        assert endpoint == "people"
        calls.append(params)
        return {"people": records}

    monkeypatch.setattr(mlb_client.statsapi, "get", fake_get)
    return records, calls


def block(kind, rows, group="hitting"):
    return {"group": {"displayName": group}, "type": {"displayName": kind}, "splits": rows}


def game(day, stats, game_type="R"):
    return {
        "season": "2025", "gameType": game_type, "date": f"2025-04-{day:02}",
        "game": {"gamePk": 1000 + day}, "opponent": {"id": 137},
        "stat": {**stats, "summary": "unwanted narrative"}, "isHome": False,
    }


def test_single_hydration_filters_games_and_separates_splits_from_season(people):
    records, calls = people
    logs = [
        game(i, {"atBats": 4, "hits": 1, "homeRuns": 1, "baseOnBalls": 1, "sacFlies": 1})
        for i in range(1, 17)
    ]
    logs.append(game(17, {"hits": 8}, "W"))
    logs.append(game(18, {"gamesPlayed": 0}))
    rows = [
        {"split": {"code": code, "description": "unwanted narrative"}, "gameType": "R",
         "team": {"id": 137}, "stat": {"gamesPlayed": 3, "avg": ".333"}}
        for code in ("vl", "vr", "h", "a", "risp", "4", "malicious")
    ]
    rows.extend([
        {"split": {"code": "h"}, "gameType": "R", "numTeams": 2, "stat": {"gamesPlayed": 6}},
        {"split": {"code": "a"}, "gameType": "P", "stat": {"gamesPlayed": 99}},
    ])
    records.append({"id": 660271, "fullName": "Ohtani", "stats": [
        block("season", [{"gameType": "R", "stat": {"gamesPlayed": 45}}]),
        block("gameLog", logs),
        block("statSplits", rows),
    ]})
    data = mlb_client.get_player_stats("오타니", 2025, recent=2, splits=True)
    assert len(calls) == 1 and calls[0]["personIds"] == 660271
    hydrate = calls[0]["hydrate"]
    assert all(token in hydrate for token in ("season", "gameLog", "statSplits", "risp", "limit=15", "gameType=R"))
    assert "postseason_note" in data and data["postseason"] is None
    assert data["regular_season"]["hitting"]["g"] == 45
    assert [row["game_id"] for row in data["recent"]["hitting"]] == [1016, 1015]
    pace = data["pace"]["hitting"]
    assert [(p["g"], p["hr"]) for p in pace] == [(7, 7), (15, 15)]
    assert pace[0]["avg"] == ".250" and pace[0]["obp"] == ".333" and pace[0]["ops"] == "1.333"
    splits = {row["label"]: row["stat"]["g"] for row in data["splits"]["hitting"]}
    assert splits == {"좌완 상대": 3, "우완 상대": 3, "홈": 6, "원정": 3, "득점권": 3, "4월": 3}
    md = format_player_stats_md(data)
    assert "최근 7경기" in md and "최근 15경기" in md and "득점권" in md and "포스트시즌 합계" in md
    assert "unwanted narrative" not in json.dumps(data)
    # Changing a display limit does not issue another request or mutate the shared cache.
    more = mlb_client.get_player_stats("660271", 2025, recent=8, splits=True, include_postseason=False)
    assert "postseason_note" not in more
    assert len(calls) == 1 and len(more["recent"]["hitting"]) == 8


def test_recent_pitching_uses_outs_and_keeps_postseason_totals(people):
    records, calls = people
    records.append({"id": 660271, "stats": [
        block("season", [{"gameType": "P", "stat": {"gamesPlayed": 4}}], "pitching"),
        block("gameLog", [
            game(1, {"inningsPitched": "2.2", "hits": 2, "earnedRuns": 1}),
            game(2, {"inningsPitched": "0.1", "baseOnBalls": 1}),
            game(3, {"inningsPitched": "9.0"}, "P"),
        ], "pitching"),
    ]})
    data = mlb_client.get_player_stats("오타니", 2025, recent=1)
    assert "gameType=[R,P]" in calls[0]["hydrate"]
    assert data["postseason"]["pitching"]["g"] == 4
    assert data["recent"]["pitching"][0]["stat"]["ip"] == "0.1"
    pace = data["pace"]["pitching"][0]
    assert (pace["ip"], pace["era"], pace["whip"]) == ("3.0", "3.00", "1.00")
    assert "투수 최근 경기 일지" in format_player_stats_md(data)


def test_spring_training_stat_label_and_empty_logs(people):
    records, calls = people
    records.append({"id": 660271, "stats": [block("season", [
        {"gameType": "S", "stat": {"gamesPlayed": 7}},
        {"gameType": "R", "stat": {"gamesPlayed": 100}},
    ])]})
    data = mlb_client.get_player_stats("오타니", 2025, recent=1, game_type="S")
    assert "gameType=S" in calls[0]["hydrate"]
    assert data["regular_season"] is None and data["postseason"] is None
    assert data["spring_training"]["hitting"]["g"] == 7
    md = format_player_stats_md(data)
    assert "시범경기" in md and "최근 출전 기록이 없습니다." in md and "정규시즌" not in md


def test_koreans_one_request_preserves_absent_players_and_refresh_cooldown(people):
    records, calls = people
    records.extend([
        {"id": 808970, "currentTeam": {"id": 1960, "name": "A|B\n<script>"}},
        {"id": 673490, "currentTeam": {"id": 144}},
        {"id": 808982, "stats": [
            block("season", [{"gameType": "R", "team": {"id": 137}, "stat": {"gamesPlayed": 20}}]),
            block("gameLog", [game(1, {"hits": 2}), game(2, {"atBats": 4, "hits": 3})]),
        ]},
    ])
    data = mlb_client.get_koreans(2025, refresh=True)
    assert data == mlb_client.get_koreans(2025, refresh=True)
    assert len(calls) == 1 and "limit=1" in calls[0]["hydrate"]
    assert set(map(int, calls[0]["personIds"].split(","))) == set(KOREAN_PLAYERS)
    assert [entry["player"]["person_id"] for entry in data["players"]] == list(KOREAN_PLAYERS)
    md = format_koreans_md(data)
    assert "4타수 3안타" in md and "2025-04-01" not in md and "2025-04-02" in md
    assert "현재 ATL" in md and "출전 기록 없음" in md and "정보 없음" in md
    assert "현재 A\\|B" in md and "<script>" not in md
    assert all(name in md for name in KOREAN_PLAYERS.values())


def test_comparison_is_ordered_escaped_and_shared(people):
    records, calls = people
    records.extend([
        {"id": 100123, "fullName": "A|B\n<script>", "stats": [
            block("season", [{"gameType": "R", "stat": {"homeRuns": 11}}]),
        ]},
        {"id": 660271, "stats": [
            block("season", [{"gameType": "R", "stat": {"era": "2.11"}}], "pitching"),
        ]},
    ])
    result = mlb_client.compare_players(["오타니", "100123"], 2025)
    md = format_player_comparison_md(result)
    assert md.index("오타니") < md.index("A\\|B") and "<script>" not in md
    assert "타자 HR | - | 11" in md and "투수 ERA | 2.11 | -" in md
    reverse = mlb_client.compare_players(["100123", "660271"], 2025)
    assert reverse["players"] == result["players"][::-1]
    assert len(calls) == 1 and calls[0]["personIds"] == "100123,660271"
    assert "gameLog" not in calls[0]["hydrate"]


@pytest.mark.parametrize("kwargs", [
    {"recent": 0}, {"recent": 16}, {"recent": True}, {"splits": 1}, {"game_type": "P"},
    {"include_postseason": "false"}, {"refresh": "yes"},
])
def test_player_validation_before_network(people, kwargs):
    with pytest.raises(ValueError):
        mlb_client.get_player_stats("오타니", 2025, **kwargs)
    assert not people[1]


@pytest.mark.parametrize("players", [
    ["저지"], ["저지", "오타니", "이정후", "김혜성", "김하성"], ["오타니", "660271"],
    ["", "저지"], ["저지", 123], ["오타니", "a" * 81],
])
def test_player_comparison_rejects_bad_input_before_network(people, players):
    with pytest.raises(ValueError):
        mlb_client.compare_players(players, 2025)
    assert not people[1]

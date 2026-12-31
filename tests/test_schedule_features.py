"""일정 한 번 조회·시리즈 집계·예고 선발·상대전적 회귀 테스트."""

from __future__ import annotations

from datetime import date

import pytest
import statsapi

from boxscore.core.constants import get_team_meta
from boxscore.schedule_formatter import format_head_to_head_md, format_postseason_md, format_upcoming_md
from boxscore.services import schedule


def _game(pk, away=119, home=137, score=(3, 2), kind="R", status="Final"):
    return {
        "gamePk": pk,
        "gameDate": f"2025-10-{pk:02d}T23:10:00Z",
        "officialDate": f"2025-10-{pk:02d}",
        "gameType": kind,
        "status": {"detailedState": status, "startTimeTBD": False},
        "teams": {
            "away": {"team": {"id": away}, "score": score[0]},
            "home": {"team": {"id": home}, "score": score[1]},
        },
    }


def _mock_schedule(monkeypatch, games):
    calls = []

    def fake_get(endpoint, params):
        assert endpoint == "schedule"
        calls.append(params)
        return {"dates": [{"date": g["officialDate"], "games": [g]} for g in games]}

    monkeypatch.setattr(statsapi, "get", fake_get)
    return calls


def test_schedule_one_call_with_decisions_and_sanitized_linescore(monkeypatch):
    game = _game(1)
    game["decisions"] = {"winner": {"fullName": "Pitcher\nA"}, "save": {"fullName": "B"}}
    game["linescore"] = {
        "innings": [{"num": 9, "away": {"runs": 2}, "home": {}}],
        "teams": {"away": {"runs": 3, "hits": 8, "errors": 0, "leftOnBase": 4}},
        "description": "REMOVE_ME",
    }
    game["teams"]["home"]["probablePitcher"] = {"fullName": "P", "note": "REMOVE_ME"}
    calls = _mock_schedule(monkeypatch, [game, _game(2)])
    games, scores = schedule.fetch_schedule(gamePk=1)
    assert len(calls) == 1
    assert set(calls[0]["hydrate"].split(",")) == {"linescore", "probablePitcher", "decisions"}
    assert len(games) == 1
    assert games[0]["winning_pitcher"] == "Pitcher A"
    assert games[0]["save_pitcher"] == "B"
    assert games[0]["home_probable_pitcher"] == "P"
    assert games[0]["game_datetime_kst"] == "2025-10-02 08:10 KST"
    assert scores[1]["teams"]["away"] == {"runs": 3, "hits": 8, "errors": 0, "leftOnBase": 4}
    assert scores[1]["innings"][0]["home"]["runs"] is None
    assert "REMOVE_ME" not in str((games, scores))


@pytest.mark.parametrize("utc", ["", "2025-03-01T00:00:00", "invalid", None])
def test_no_invented_kst_for_unknown_time(utc):
    assert schedule.to_kst(utc) == ""


def test_postseason_order_series_wins_and_scheduled_game(monkeypatch):
    first = _game(1, kind="F")
    second = _game(2, 137, 119, (0, 4), "F")
    second["seriesGameNumber"] = 2
    calls = _mock_schedule(monkeypatch, [
        _game(7, 119, 141, (None, None), "W", "Scheduled"),
        _game(6, 119, 141, (1, 5), "W", "In Progress"),
        _game(5, 119, 141, (0, 1), "W"),
        _game(4, 119, 141, (0, 0), "W", "Cancelled"),
        _game(3, 109, 158, kind="F"),
        second, first, first, _game(8, kind="R"),
    ])
    data = schedule.postseason(2025)
    assert len(calls) == 1 and calls[0]["gameTypes"] == "F,D,L,W"
    first_round, other_pair, ws = data["series"]
    assert first_round["wins"] == {"LAD": 2, "SF": 0}
    assert first_round["winner"] == "LAD"
    assert other_pair["winner"] is None
    assert ws["wins"] == {"LAD": 0, "TOR": 1}
    assert [g["game_id"] for g in ws["games"]] == [5, 6, 7]
    assert [g["game_number"] for g in first_round["games"]] == [1, 2]
    md = format_postseason_md(data)
    assert "월드시리즈" in md and "LAD 2 - 0 SF" in md and "LAD vs TOR" in md
    assert "2025-10-08 08:10 KST" in md and "`7`" in md


def test_upcoming_selects_season_pitching_ignores_tba_time_and_obeys_limit(monkeypatch):
    monkeypatch.setattr(schedule, "_today_mlb", lambda: date(2025, 10, 2))
    first = _game(3, status="Pre-Game")
    stats = {
        "group": {"displayName": "pitching"}, "type": {"displayName": "statsSingleSeason"},
        "stats": {"wins": 7, "losses": 0, "era": "2.01", "note": "REMOVE_ME"},
    }
    first["teams"]["away"]["probablePitcher"] = {
        "fullName": "A | B\n[C]",
        "stats": [
            {**stats, "type": {"displayName": "gameLog"}, "stats": {"wins": 1}},
            {**stats, "group": {"displayName": "hitting"}, "stats": {}},
            stats,
        ],
    }
    second = _game(4, kind="F", status="Scheduled")
    second["status"]["startTimeTBD"] = True
    calls = _mock_schedule(monkeypatch, [
        _game(6, status="Scheduled"), _game(1, status="Scheduled"), second,
        _game(2, status="Postponed"), _game(2, status="In Progress"), first,
    ])
    games = schedule.upcoming(119, 2025, 10, None, 2)
    assert len(calls) == 1 and "stats" in calls[0]["hydrate"]
    assert calls[0]["startDate"] == "2025-10-02" and calls[0]["endDate"] == "2025-10-31"
    assert [g["game_id"] for g in games] == [3, 4]
    assert games[0]["away_pitcher_stats"] == {"wins": 7, "losses": 0, "era": "2.01"}
    assert games[1]["game_datetime_kst"] == games[1]["game_datetime"] == ""
    assert "REMOVE_ME" not in str(games)
    md = format_upcoming_md({"team": get_team_meta(119), "season": 2025, "upcoming": games})
    assert "7승 0패, ERA 2.01" in md and "미정" in md
    assert r"A \| B \[C\]" in md and "와일드카드" in md
    assert schedule.upcoming(119, 2025, 9, "R", 3) == []
    assert len(calls) == 1


def test_head_to_head_uses_requesting_team_perspective_and_only_completed_games(monkeypatch):
    calls = _mock_schedule(monkeypatch, [
        _game(1, 137, 119, (4, 1)), _game(2, 119, 137, (2, 2)),
        _game(3, 119, 137, (0, 5), status="In Progress"), _game(4, 119, 141),
        _game(5, kind="S"), _game(6, score=(None, 2)), _game(7), _game(7),
        _game(8), _game(9), _game(10),
    ])
    data = schedule.head_to_head(119, 137, 2025, "R")
    assert len(calls) == 1 and calls[0]["teamId"] == 119 and calls[0]["opponentId"] == 137
    assert (data["wins"], data["losses"], data["ties"]) == (4, 1, 1)
    assert (data["runs_for"], data["runs_against"]) == (15, 14)
    assert [g["game_id"] for g in data["recent_games"]] == [10, 9, 8, 7, 2]
    assert "4승 1패 1무" in format_head_to_head_md(data)


def test_empty_matchups(monkeypatch):
    _mock_schedule(monkeypatch, [])
    assert "없습니다" in format_postseason_md(schedule.postseason(2025))
    assert "없습니다" in format_head_to_head_md(schedule.head_to_head(119, 137, 2025, "S"))


def test_public_wrappers_cache_preview_and_apply_postseason_refresh_cooldown(monkeypatch, tmp_path):
    from boxscore.core.cache import LocalCache
    from boxscore.services import mlb_client

    monkeypatch.setattr(mlb_client, "cache", LocalCache(tmp_path / "test.sqlite3"))
    monkeypatch.setattr(mlb_client, "_LAST_REFRESH_AT", {})
    monkeypatch.setattr(schedule, "_today_mlb", lambda: date(2025, 3, 1))
    calls = _mock_schedule(monkeypatch, [
        _game(1, kind="F"), _game(2, status="Scheduled"), _game(3, status="Scheduled"),
    ])
    assert len(mlb_client.get_team_recaps("LAD", 2025, include_upcoming=True, limit=1)["upcoming"]) == 1
    assert len(mlb_client.get_team_recaps(119, 2025, include_upcoming=True)["upcoming"]) == 2
    assert len(calls) == 1
    for refresh in [False, False, True, True]:
        assert mlb_client.get_postseason(2025, refresh)["series"][0]["wins"] == {"LAD": 1, "SF": 0}
    assert len(calls) == 3
    with pytest.raises(ValueError):
        mlb_client.compare_teams("LAD", "다저스", 2025)
    with pytest.raises(ValueError):
        mlb_client.get_team_recaps("LAD", 2025, include_upcoming=True, limit=6)
    assert len(calls) == 3

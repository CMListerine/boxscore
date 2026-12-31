"""개막일, MLB 경기일, 맞춤 데일리 정렬·캐시와 일정 단일 조회 검증."""

import datetime
import json

import pytest

from boxscore.core.cache import LocalCache
from boxscore.formatter import format_daily_md, format_game_detail_md, render_output
from boxscore.services import mlb_client as client
from boxscore.services import season


@pytest.fixture
def env(monkeypatch, tmp_path):
    for key in ("BOXSCORE_SEASON_YEAR", "BOXSCORE_FAVORITE_PLAYERS", "BOXSCORE_FAVORITE_TEAMS"):
        monkeypatch.delenv(key, raising=False)
    cache = LocalCache(tmp_path / "schedule.sqlite3")
    monkeypatch.setattr(client, "cache", cache)
    monkeypatch.setattr(season, "cache", cache)
    events = []
    days = {"local": "2027-01-01", "mlb": "2026-12-31"}

    class LocalDay(datetime.date):
        @classmethod
        def today(cls):
            return cls.fromisoformat(days["local"])

    def mlb_day():
        return LocalDay.fromisoformat(days["mlb"])

    monkeypatch.setattr(datetime, "date", LocalDay)
    monkeypatch.setattr(season, "mlb_today", mlb_day)
    monkeypatch.setattr(client, "mlb_today", mlb_day)

    def fake_get(endpoint, params):
        events.append((endpoint, params))
        if endpoint == "season":
            year = params["seasonId"]
            return {"seasons": [{
                "seasonId": year,
                "regularSeasonStartDate": f"{year}-03-18",
                "regularSeasonEndDate": f"{year}-09-28",
                "springStartDate": f"{year}-02-20",
                "springEndDate": f"{year}-03-17",
                "postSeasonEndDate": f"{year}-11-02",
            }]}
        if endpoint == "standings":
            return {"records": []}
        assert endpoint == "schedule"
        if "gamePk" in params:
            return {"dates": [{"date": "2026-09-28", "games": [_game(5, 119, 137, "Scheduled")]}]}
        if "date" in params:
            return {"dates": [{"date": params["date"], "games": [_game(1, 111, 147), _game(2, 119, 137)]}]}
        if params["gameTypes"] == "S":
            dates = ["02-20", "02-21", "03-17"]
        else:
            dates = ["03-18", "03-20", "09-28", "10-01"]
        return {"dates": [{"date": f"{params['season']}-{day}", "totalGames": 2} for day in dates]}

    monkeypatch.setattr(client.statsapi, "get", fake_get)
    return days, events


def _game(pk, away, home, status="Final"):
    return {
        "gamePk": pk, "gameType": "R", "gameDate": "2026-09-28T23:10:00Z",
        "status": {"detailedState": status},
        "teams": {"away": {"team": {"id": away}, "score": 3}, "home": {"team": {"id": home}, "score": 1}},
    }


def test_opening_day_switches_in_a_running_server_and_season_cache_has_no_notes(env):
    days, events = env
    data = client.get_standings()
    assert data["season"] == 2026 and "개막 전" in data["season_note"]
    assert "개막 전" in render_output(data, "markdown", lambda d: "결과")
    assert "season_note" not in client.get_standings(season=2026)
    days.update(local="2027-03-18", mlb="2027-03-17")
    assert season.resolve_season(None) == 2026
    assert season.resolve_season(None, "S") == 2027
    days.update(mlb="2027-03-18")
    assert season.resolve_season(None) == 2027
    assert season.resolve_season(None, "S", upcoming=True) == 2028
    days.update(local="2027-10-01", mlb="2027-10-01")
    assert season.resolve_season(None, "R", upcoming=True) == 2028
    assert season.resolve_season(None, upcoming=True, include_playoffs=True) == 2027
    assert [ep for ep, _ in events].count("season") == 1


def test_meta_offseason_rest_day_and_spring(env):
    days, _ = env
    meta = client.get_meta()
    assert meta["default_date"] == "2026-09-28" and "개막 전" in meta["default_date_note"]
    assert meta["today"] == "2027-01-01" and meta["mlb_date"] == "2026-12-31"
    assert meta["season_start"] == "2026-03-18" and meta["season_end"] == "2026-11-02"
    days.update(local="2027-03-20", mlb="2027-03-19")
    assert client.get_meta()["default_date"] == "2027-03-18"
    days.update(local="2027-02-22", mlb="2027-02-21")
    assert client.get_meta("S")["default_date"] == "2027-02-21"


def test_explicit_season_and_validated_environment_override_skip_calendar(monkeypatch, env):
    _, events = env
    monkeypatch.setenv("BOXSCORE_SEASON_YEAR", "2024")
    assert season.resolve_season(None) == 2024
    assert season.resolve_season(2023) == 2023
    assert "season_note" not in season.with_season_note({"season": 2024}, None)
    monkeypatch.setenv("BOXSCORE_SEASON_YEAR", "202X")
    with pytest.raises(ValueError):
        season.resolve_season(None)
    assert not events


def test_daily_favorites_applied_after_cache_and_korean_filter(env, monkeypatch):
    _, events = env

    def artifacts(game_id, final):
        return ({"awayBatters": [{"name": "Lee" if game_id == 2 else "A", "ab": 3, "h": 1,
                                  "personId": 808982 if game_id == 2 else 100}]}, None)

    monkeypatch.setattr(client, "_fetch_game_artifacts", artifacts)
    date = "2026-09-28"
    original = client.get_daily_summary(date)
    assert original["games"][0]["game_id"] == 1
    assert original["games"][1]["game_datetime_kst"] == "2026-09-29 08:10 KST"
    monkeypatch.setenv("BOXSCORE_FAVORITE_PLAYERS", "이정후")
    favorite = client.get_daily_summary(date)
    assert favorite["games"][0]["game_id"] == 2
    assert favorite["favorite_players"][0]["line"] == "3타수 1안타"
    assert "_appearances" not in json.dumps(favorite)
    assert "관심 경기" in format_daily_md(favorite)
    monkeypatch.setenv("BOXSCORE_FAVORITE_TEAMS", "BOS")
    assert client.get_daily_summary(date)["games"][0]["game_id"] == 1
    filtered = client.get_daily_summary(date, korean_only=True)
    assert filtered["favorite_game_ids"] == [2]
    assert len(filtered["games"]) == len(filtered["issues"]) == 1
    monkeypatch.delenv("BOXSCORE_FAVORITE_TEAMS")
    monkeypatch.delenv("BOXSCORE_FAVORITE_PLAYERS")
    assert client.get_daily_summary(date) == original
    assert len([p for ep, p in events if ep == "schedule" and p.get("date") == date]) == 1


def test_scheduled_game_detail_skips_unavailable_boxscore(env, monkeypatch):
    _, events = env
    monkeypatch.setattr(client, "_fetch_game_artifacts", lambda *a: pytest.fail("unexpected boxscore request"))
    detail = client.get_game_detail(5)
    assert len(events) == 1 and events[0][1]["gamePk"] == 5
    md = format_game_detail_md(detail)
    assert "08:10 KST" in md and " vs " in md


@pytest.mark.parametrize("key,value", [
    ("BOXSCORE_FAVORITE_TEAMS", "BOS,,LAD"),
    ("BOXSCORE_FAVORITE_TEAMS", ",".join(["LAD"] * 11)),
    ("BOXSCORE_FAVORITE_PLAYERS", "000000"),
    ("BOXSCORE_FAVORITE_PLAYERS", "unknown"),
])
def test_invalid_favorites_do_not_trigger_requests(key, value, env, monkeypatch):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        client.get_daily_summary("2026-09-28")
    assert not env[1]

"""boxscore 핵심 상수·캐시·요약 엔진 단위 테스트."""

from __future__ import annotations

from pathlib import Path

import pytest

from boxscore.core.cache import LocalCache
from boxscore.core.constants import (
    SHORT_CACHE_TTL_SECONDS,
    resolve_leader_category,
    resolve_team_id,
)
from boxscore.services.summarizer import analyze_game, format_full_boxscore, ip_to_outs, outs_to_ip


def test_resolve_team_id_variants() -> None:
    assert resolve_team_id(119) == 119
    assert resolve_team_id("119") == 119
    assert resolve_team_id("LAD") == 119
    assert resolve_team_id("lad") == 119
    assert resolve_team_id("다저스") == 119
    assert resolve_team_id("LA 다저스") == 119
    assert resolve_team_id("Dodgers") == 119
    assert resolve_team_id("SF") == 137
    assert resolve_team_id("자이언츠") == 137
    assert resolve_team_id("샌프란") == 137
    assert resolve_team_id("OAK") == 133
    assert resolve_team_id("ARI") == 109

    with pytest.raises(ValueError):
        resolve_team_id("존재하지않는팀")


def test_resolve_leader_category_variants() -> None:
    assert resolve_leader_category("HR", "hitting")["key"] == "homeRuns"
    assert resolve_leader_category("홈런", "hitting")["key"] == "homeRuns"
    assert resolve_leader_category("타율", "hitting")["key"] == "battingAverage"
    assert resolve_leader_category("ERA", "pitching")["key"] == "earnedRunAverage"
    assert resolve_leader_category("탈삼진", "pitching")["key"] == "strikeouts"
    assert resolve_leader_category("K", "pitching")["key"] == "strikeouts"

    with pytest.raises(ValueError):
        resolve_leader_category("ERA", "hitting")


def test_ip_outs_roundtrip() -> None:
    assert ip_to_outs("6.2") == 20
    assert ip_to_outs("7.0") == 21
    assert outs_to_ip(20) == "6.2"
    assert outs_to_ip(0) == "0.0"


def test_local_cache_ttl_bound_and_clear(tmp_path: Path) -> None:
    c = LocalCache(db_path=tmp_path / "test_cache.sqlite3")
    c.set("k1", {"ok": True}, ttl_seconds=9999999)
    assert c.get("k1") == {"ok": True}
    st = c.stats()
    assert st["active_entries"] == 1
    assert st["max_ttl_seconds"] == SHORT_CACHE_TTL_SECONDS
    deleted = c.clear()
    assert deleted == 1
    assert c.get("k1") is None


def test_analyze_game_walkoff_korean_and_no_raw_mlbam_text() -> None:
    sched = {
        "game_id": 999001,
        "game_date": "2026-09-27",
        "game_datetime": "2026-09-27T19:10:00Z",
        "game_type": "R",
        "status": "Final",
        "venue_name": "Oracle Park",
        "away_id": 119,
        "away_name": "Los Angeles Dodgers",
        "home_id": 137,
        "home_name": "San Francisco Giants",
        "away_score": 2,
        "home_score": 3,
        "winning_pitcher": "C. Doval",
        "losing_pitcher": "E. Phillips",
        "save_pitcher": "",
    }
    raw_english_desc = "Jung Hoo Lee homers (18) on a fly ball to right field. Walk-off win!"
    scoring = {
        "plays": [
            {
                "about": {"inning": 3, "halfInning": "top"},
                "result": {"awayScore": 2, "homeScore": 0, "description": "Shohei Ohtani homers (50) to center field."},
            },
            {
                "about": {"inning": 7, "halfInning": "bottom"},
                "result": {"awayScore": 2, "homeScore": 2, "description": "Matt Chapman doubles to left field."},
            },
            {
                "about": {"inning": 9, "halfInning": "bottom"},
                "result": {"awayScore": 2, "homeScore": 3, "description": raw_english_desc},
            },
        ]
    }
    linescore = {
        "innings": [
            {"num": i, "away": {"runs": 2 if i == 3 else 0}, "home": {"runs": 2 if i == 7 else (1 if i == 9 else 0)}}
            for i in range(1, 10)
        ],
        "teams": {
            "away": {"runs": 2, "hits": 6, "errors": 0, "leftOnBase": 5},
            "home": {"runs": 3, "hits": 8, "errors": 0, "leftOnBase": 6},
        },
    }
    box = {
        "awayBatters": [
            {"personId": 0, "name": "Batters"},
            {"personId": 660271, "name": "Shohei Ohtani", "position": "DH", "ab": 4, "r": 1, "h": 2, "doubles": 0, "triples": 0, "hr": 1, "rbi": 2, "sb": 0, "bb": 0, "k": 1, "lob": 1, "avg": ".310", "obp": ".390", "slg": ".640", "ops": "1.030"},
        ],
        "homeBatters": [
            {"personId": 0, "name": "Batters"},
            {"personId": 808982, "name": "Jung Hoo Lee", "position": "CF", "ab": 4, "r": 1, "h": 2, "doubles": 0, "triples": 0, "hr": 1, "rbi": 1, "sb": 0, "bb": 0, "k": 0, "lob": 0, "avg": ".295", "obp": ".360", "slg": ".470", "ops": ".830"},
        ],
        "awayPitchers": [
            {"personId": 0, "name": "Pitchers"},
            {"personId": 1001, "name": "Starter A", "ip": "6.0", "h": 4, "r": 0, "er": 0, "bb": 1, "k": 8, "hr": 0, "p": 92, "s": 61, "era": "2.80", "note": ""},
            {"personId": 1002, "name": "E. Phillips", "ip": "2.1", "h": 4, "r": 3, "er": 3, "bb": 1, "k": 2, "hr": 1, "p": 35, "s": 22, "era": "3.40", "note": "(L, 2-3)"},
        ],
        "homePitchers": [
            {"personId": 0, "name": "Pitchers"},
            {"personId": 2001, "name": "Logan Webb", "ip": "7.0", "h": 5, "r": 2, "er": 2, "bb": 1, "k": 7, "hr": 1, "p": 98, "s": 68, "era": "3.10", "note": ""},
            {"personId": 2002, "name": "C. Doval", "ip": "2.0", "h": 1, "r": 0, "er": 0, "bb": 0, "k": 3, "hr": 0, "p": 24, "s": 18, "era": "2.50", "note": "(W, 4-1)"},
        ],
        "awayBattingTotals": {"ab": 32, "r": 2, "h": 6, "hr": 1, "rbi": 2, "bb": 1, "k": 10, "lob": 5},
        "homeBattingTotals": {"ab": 34, "r": 3, "h": 8, "hr": 1, "rbi": 3, "bb": 2, "k": 10, "lob": 6},
        "awayPitchingTotals": {},
        "homePitchingTotals": {},
        "gameBoxInfo": [
            {"label": "Venue", "value": "Oracle Park"},
            {"label": "Weather", "value": "64 degrees, Clear"},
            {"label": "NarrativeNote", "value": "MLBAM proprietary prose should be stripped"},
        ],
    }

    summary = analyze_game(sched, box, linescore, scoring)
    tag_labels = [t["label"] for t in summary["issue_tags"]]
    assert "끝내기 승부" in tag_labels
    assert "역전극" in tag_labels
    assert any("이정후" in lbl for lbl in tag_labels)
    assert summary["issue_level"] == "HOT"

    detail = format_full_boxscore(summary, box, scoring)
    # 원문 영문 중계 문장이나 비허용 서술 노트가 결과에 포함되지 않았는지 검증
    serialized = str(detail)
    assert raw_english_desc not in serialized
    assert "MLBAM proprietary prose" not in serialized
    assert detail["scoring_plays"][-1]["situation"] == "끝내기"
    assert detail["scoring_plays"][-1]["event_ko"] == "솔로 홈런"
    assert [i["label"] for i in detail["boxscore"]["game_info"]] == ["구장", "날씨"]

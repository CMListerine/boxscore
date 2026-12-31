"""boxscore CLI — 비공식 개인용 메이저리그(MLB) 박스스코어 요점 정리 명령행 인터페이스."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Sequence

from boxscore import __version__
from boxscore.core.cache import cache
from boxscore.core.constants import SEASON_YEAR
from boxscore.core.sanitize import validate_int_range
from boxscore.formatter import (
    format_daily_md,
    format_game_detail_md,
    format_leaders_md,
    format_meta_md,
    format_player_stats_md,
    format_standings_md,
    format_team_recaps_md,
)
from boxscore.services import mlb_client


def _emit(data: dict[str, Any], fmt: str, md_renderer: Any) -> None:
    if fmt == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(md_renderer(data))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="boxscore",
        description="비공식 개인용 메이저리그(MLB) 박스스코어 요점 정리 CLI 및 MCP 서버 (GPLv3)",
    )
    parser.add_argument("-V", "--version", action="version", version=f"boxscore {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # meta
    p_meta = subparsers.add_parser("meta", help="시즌 메타, 기본 경기일, 30개 구단 약어/ID 목록 조회")
    p_meta.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # daily
    p_daily = subparsers.add_parser("daily", help="특정 날짜의 이슈 경기, 코리안 리거 활약, 스코어보드 요약")
    p_daily.add_argument("--date", "-d", default=None, help="경기 날짜 (YYYY-MM-DD, 생략 시 기본 경기일)")
    p_daily.add_argument("--top", "-n", type=int, default=5, help="상세 출력할 상위 이슈 경기 수 (기본: 5)")
    p_daily.add_argument("--korean-only", "-k", action="store_true", help="코리안 리거 출전 경기만 필터링")
    p_daily.add_argument("--refresh", "-r", action="store_true", help="로컬 캐시 무시하고 새로 조회")
    p_daily.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # game
    p_game = subparsers.add_parser("game", help="단일 경기 풀 박스스코어 및 한국어 득점 흐름 조회")
    p_game.add_argument("game_id", type=int, help="MLB 경기 고유 ID (예: 776123)")
    p_game.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # standings
    p_stand = subparsers.add_parser("standings", help="지구별 / 와일드카드 / 통합 팀 순위 조회")
    p_stand.add_argument("--season", "-s", type=int, default=SEASON_YEAR, help=f"시즌 연도 (기본: {SEASON_YEAR})")
    p_stand.add_argument(
        "--view",
        choices=("divisions", "wildcard", "overall", "all"),
        default="divisions",
        help="순위 보기 종류 (기본: divisions)",
    )
    p_stand.add_argument("--league", "-l", choices=("all", "AL", "NL"), default="all", help="리그 필터 (기본: all)")
    p_stand.add_argument("--refresh", "-r", action="store_true", help="로컬 캐시 무시하고 새로 조회")
    p_stand.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # leaders
    p_lead = subparsers.add_parser("leaders", help="타자 / 투수 개인 부문별 순위 조회")
    p_lead.add_argument("--group", "-g", choices=("hitting", "pitching"), default="hitting", help="타자/투수 (기본: hitting)")
    p_lead.add_argument("--league", "-l", choices=("all", "AL", "NL"), default="all", help="리그 필터 (기본: all)")
    p_lead.add_argument("--category", "-c", default=None, help="특정 부문 필터 (예: HR, 홈런, AVG, ERA, SO)")
    p_lead.add_argument("--limit", "-n", type=int, default=10, help="부문별 출력 인원 (3~50, 기본: 10)")
    p_lead.add_argument("--season", "-s", type=int, default=SEASON_YEAR, help=f"시즌 연도 (기본: {SEASON_YEAR})")
    p_lead.add_argument("--refresh", "-r", action="store_true", help="로컬 캐시 무시하고 새로 조회")
    p_lead.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # team
    p_team = subparsers.add_parser("team", help="특정 구단 시즌 성적 및 최근 경기 박스스코어 리캡")
    p_team.add_argument("team", help="구단 약어(LAD, SF), 한글명(다저스, 샌프란시스코), 영문명 또는 팀 ID")
    p_team.add_argument("--season", "-s", type=int, default=SEASON_YEAR, help=f"시즌 연도 (기본: {SEASON_YEAR})")
    p_team.add_argument("--month", "-m", type=int, default=None, help="특정 월 필터 (3~10)")
    p_team.add_argument("--limit", "-n", type=int, default=10, help="최근 경기 수 (1~15, 기본: 10)")
    p_team.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # player
    p_player = subparsers.add_parser("player", help="특정 선수의 시즌 타자·투수 성적 조회 (정규시즌·포스트시즌)")
    p_player.add_argument("player", nargs="+", help="선수명(오타니, 이정후, Shohei Ohtani) 또는 MLB 선수 ID(660271)")
    p_player.add_argument("--season", "-s", type=int, default=SEASON_YEAR, help=f"시즌 연도 (기본: {SEASON_YEAR})")
    p_player.add_argument("--no-postseason", action="store_true", help="포스트시즌 기록 제외")
    p_player.add_argument("--refresh", "-r", action="store_true", help="로컬 캐시 무시하고 새로 조회")
    p_player.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # cache
    p_cache = subparsers.add_parser("cache", help="로컬 단기 TTL 캐시 상태 확인 또는 초기화")
    p_cache.add_argument("action", choices=("stats", "clear"), nargs="?", default="stats", help="동작 (기본: stats)")

    # mcp
    subparsers.add_parser("mcp", help="stdio MCP 서버 실행 (boxscore-mcp와 동일)")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "mcp":
            from boxscore.mcp_server import main as run_mcp

            run_mcp()
            return 0

        if args.command == "cache":
            if args.action == "clear":
                deleted = cache.clear()
                print(f"로컬 캐시 {deleted}건을 삭제했습니다. ({cache.db_path})")
            else:
                st = cache.stats()
                print(json.dumps(st, ensure_ascii=False, indent=2))
            return 0

        if args.command == "meta":
            data = mlb_client.get_meta()
            _emit(data, args.format, format_meta_md)
            return 0

        if args.command == "daily":
            top_n = validate_int_range("top", args.top, 1, 15)
            data = mlb_client.get_daily_summary(
                date_str=args.date,
                refresh=args.refresh,
                korean_only=args.korean_only,
            )
            _emit(data, args.format, lambda d: format_daily_md(d, top_issues=top_n))
            return 0

        if args.command == "game":
            data = mlb_client.get_game_detail(args.game_id)
            _emit(data, args.format, format_game_detail_md)
            return 0

        if args.command == "standings":
            data = mlb_client.get_standings(
                season=args.season,
                view=args.view,
                league=args.league,
                refresh=args.refresh,
            )
            _emit(data, args.format, format_standings_md)
            return 0

        if args.command == "leaders":
            data = mlb_client.get_leaders(
                season=args.season,
                group=args.group,
                league=args.league,
                category=args.category,
                limit=args.limit,
                refresh=args.refresh,
            )
            _emit(data, args.format, format_leaders_md)
            return 0

        if args.command == "team":
            data = mlb_client.get_team_recaps(
                team=args.team,
                season=args.season,
                month=args.month,
                limit=args.limit,
            )
            _emit(data, args.format, format_team_recaps_md)
            return 0

        if args.command == "player":
            player_query = " ".join(args.player)
            data = mlb_client.get_player_stats(
                player=player_query,
                season=args.season,
                include_postseason=not args.no_postseason,
                refresh=args.refresh,
            )
            _emit(data, args.format, format_player_stats_md)
            return 0

    except ValueError as exc:
        print(f"입력 오류: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"MLB 데이터 조회 실패: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

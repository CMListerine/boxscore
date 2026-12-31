"""boxscore CLI — 비공식 개인용 메이저리그(MLB) 박스스코어 요점 정리 명령행 인터페이스."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Sequence

from boxscore import __version__
from boxscore.core.cache import cache
from boxscore.core.sanitize import validate_int_range
from boxscore.formatter import (
    format_daily_md,
    format_game_detail_md,
    format_koreans_md,
    format_leaders_md,
    format_player_comparison_md,
    render_output,
    format_meta_md,
    format_player_stats_md,
    format_standings_md,
    format_team_recaps_md,
)
from boxscore.schedule_formatter import format_head_to_head_md, format_postseason_md
from boxscore.services import mlb_client


def _emit(data: dict[str, Any], fmt: str, md_renderer: Any) -> None:
    print(render_output(data, fmt, md_renderer))


def _season_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--season", "-s", type=int, help="시즌 연도 (생략 시 개막 전에는 직전 시즌)")


def _spring_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--spring", action="store_true", help="시범경기만 조회")


def _report_args(parser: argparse.ArgumentParser) -> None:
    _season_arg(parser)
    parser.add_argument("--refresh", "-r", action="store_true", help="새로 조회 (30초 쿨다운)")
    parser.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")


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

    _spring_arg(p_daily)

    # game
    p_game = subparsers.add_parser("game", help="단일 경기 풀 박스스코어 및 한국어 득점 흐름 조회")
    p_game.add_argument("game_id", type=int, help="MLB 경기 고유 ID (예: 776123)")
    p_game.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    # standings
    p_stand = subparsers.add_parser("standings", help="지구별 / 와일드카드 / 통합 팀 순위 조회")
    _report_args(p_stand)
    p_stand.add_argument(
        "--view",
        choices=("divisions", "wildcard", "overall", "all"),
        default="divisions",
        help="순위 보기 종류 (기본: divisions)",
    )
    p_stand.add_argument("--league", "-l", choices=("all", "AL", "NL"), default="all", help="리그 필터 (기본: all)")

    # leaders
    p_lead = subparsers.add_parser("leaders", help="타자 / 투수 개인 부문별 순위 조회")
    p_lead.add_argument("--group", "-g", choices=("hitting", "pitching"), default="hitting", help="타자/투수 (기본: hitting)")
    p_lead.add_argument("--league", "-l", choices=("all", "AL", "NL"), default="all", help="리그 필터 (기본: all)")
    p_lead.add_argument("--category", "-c", default=None, help="특정 부문 필터 (예: HR, 홈런, AVG, ERA, SO)")
    p_lead.add_argument("--limit", "-n", type=int, default=10, help="부문별 출력 인원 (3~50, 기본: 10)")
    _report_args(p_lead)

    # team
    p_team = subparsers.add_parser("team", help="특정 구단 시즌 성적 및 최근 경기 박스스코어 리캡")
    p_team.add_argument("team", help="구단 약어(LAD, SF), 한글명(다저스, 샌프란시스코), 영문명 또는 팀 ID")
    _season_arg(p_team)
    p_team.add_argument("--month", "-m", type=int, default=None, help="특정 월 필터 (2~11)")
    p_team.add_argument("--limit", "-n", type=int, help="최근 1~15경기(기본 10), 예정 1~5경기(기본 5)")
    p_team.add_argument("--format", choices=("md", "json"), default="md", help="출력 형식 (기본: md)")

    p_team.add_argument("--upcoming", action="store_true", help="예정 경기와 예고 선발만 조회")
    _spring_arg(p_team)

    # player
    p_player = subparsers.add_parser("player", help="특정 선수의 시즌 타자·투수 성적 조회 (정규시즌·포스트시즌)")
    p_player.add_argument("player", nargs="+", help="선수명(오타니, 이정후, Shohei Ohtani) 또는 MLB 선수 ID(660271)")
    _report_args(p_player)
    p_player.add_argument("--no-postseason", action="store_true", help="포스트시즌 기록 제외")

    p_player.add_argument("--recent", type=int, metavar="N", help="최근 1~15경기 일지와 7·15경기 성적")
    p_player.add_argument("--splits", action="store_true", help="좌우·홈/원정·득점권·월별 기록 (포스트시즌 제외)")
    _spring_arg(p_player)

    p_post = subparsers.add_parser("postseason", help="포스트시즌 시리즈 전적과 차전별 스코어")
    _report_args(p_post)

    p_koreans = subparsers.add_parser("koreans", help="코리안 리거 시즌 성적과 마지막 출전 기록")
    _report_args(p_koreans)
    _spring_arg(p_koreans)

    p_compare = subparsers.add_parser("compare", help="선수 2~4명 비교 또는 두 팀의 상대전적")
    compare = p_compare.add_subparsers(dest="kind", required=True)
    players = compare.add_parser("players", help="선수별 시즌 성적 비교")
    players.add_argument("players", nargs="+", help='선수 이름 또는 ID (공백이 있는 이름은 따옴표로 묶기)')
    teams = compare.add_parser("teams", help="두 팀의 상대전적과 최근 맞대결")
    teams.add_argument("team", help="기준 구단")
    teams.add_argument("opponent", help="상대 구단")
    for command in (players, teams):
        _report_args(command)
        _spring_arg(command)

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
                game_type="S" if args.spring else None,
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
                include_upcoming=args.upcoming,
                game_type="S" if args.spring else None,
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
                recent=args.recent,
                splits=args.splits,
                game_type="S" if args.spring else "R",
                refresh=args.refresh,
            )
            _emit(data, args.format, format_player_stats_md)
            return 0

        if args.command == "postseason":
            data = mlb_client.get_postseason(args.season, args.refresh)
            _emit(data, args.format, format_postseason_md)
            return 0

        if args.command in ("koreans", "compare"):
            game_type = "S" if args.spring else "R"
            if args.command == "koreans":
                data = mlb_client.get_koreans(args.season, args.refresh, game_type)
                _emit(data, args.format, format_koreans_md)
            elif args.kind == "players":
                data = mlb_client.compare_players(args.players, args.season, args.refresh, game_type)
                _emit(data, args.format, format_player_comparison_md)
            else:
                data = mlb_client.compare_teams(args.team, args.opponent, args.season, args.refresh, game_type)
                _emit(data, args.format, format_head_to_head_md)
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

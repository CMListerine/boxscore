"""boxscore MCP 서버 (stdio) — 비공식 개인용 MLB 박스스코어 요점 정리 도구."""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import Any, Callable, Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import StrictBool, StrictInt

from boxscore import __version__
from boxscore.core.sanitize import (
    InputError,
    validate_date_str,
    validate_game_id,
    validate_int_range,
    validate_season,
    validate_text_len,
)
from boxscore.formatter import (
    format_daily_md,
    format_game_detail_md,
    format_koreans_md,
    format_leaders_md,
    format_meta_md,
    format_player_comparison_md,
    format_player_stats_md,
    format_standings_md,
    format_team_recaps_md,
    render_output,
)
from boxscore.schedule_formatter import format_head_to_head_md, format_postseason_md
from boxscore.services import mlb_client

# stdio JSON-RPC 스트림 보호를 위해 모든 로그는 stderr로만 출력
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="[boxscore-mcp] %(levelname)s: %(message)s",
)
logger = logging.getLogger("boxscore.mcp_server")

READ_ONLY_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)

SERVER_INSTRUCTIONS = (
    "비공식·비상업 개인 로컬용 메이저리그(MLB) 박스스코어 요점 정리 서버(boxscore)입니다. "
    "모든 도구는 읽기 전용(read-only)이며 순수 경기 통계 수치 기반 한국어 요약만 반환합니다. "
    "MLBAM 공식 로고·선수 사진·영문 원문 중계 문장은 사용하지 않습니다. "
    "날짜를 생략하면 오늘 경기(정규 일정이 없으면 시즌 기본 경기일)를 자동 선택합니다. "
    "개막 전에는 직전 시즌을 기본으로 사용합니다. 예정 경기는 include_upcoming=True, 시범경기는 game_type='S'로 요청하세요. "
    "포스트시즌 대진은 get_postseason, 코리안 리거 전체는 get_koreans, 맞비교는 compare_players 또는 compare_teams를 사용하세요. "
    "팀 조회 시에는 팀 ID(119), 약어(LAD, SF), 한글명(다저스, 샌프란시스코), 영문명(Dodgers)을 모두 사용할 수 있으며, "
    "선수 성적 조회(get_player_stats)는 한글명(오타니, 이정후), 영문명(Shohei Ohtani), 선수 ID(660271)를 모두 지원합니다."
)

mcp = MCPServer(
    name="boxscore",
    title="boxscore — 비공식 개인용 MLB 박스스코어 요점 정리",
    description="MLB 경기 박스스코어 분석, 이슈 경기, 코리안 리거 활약, 팀별 리캡 및 순위 조회 MCP 서버",
    instructions=SERVER_INSTRUCTIONS,
    version=__version__,
)


def _optional_season(season: int | None) -> int | None:
    return validate_season(season) if season is not None else None


async def _call_service(tool_name: str, func: Callable[..., Any], *args: Any) -> Any:
    """업스트림 예외의 내부 세부정보(경로/프록시/스택)를 클라이언트에 노출하지 않고 stderr로만 기록."""
    try:
        return await asyncio.to_thread(func, *args)
    except InputError:
        raise
    except Exception as exc:
        logger.warning("%s failed (%s)", tool_name, type(exc).__name__)
        raise RuntimeError(
            "MLB 데이터 조회 중 일시적인 네트워크 또는 업스트림 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
        ) from None


# 하위 호환 테스트 참조용 별칭
_validate_season = validate_season
_validate_game_id = validate_game_id
_validate_int_range = validate_int_range
_validate_text_len = validate_text_len


@mcp.tool(
    title="MLB 시즌 메타 및 구단 목록 조회",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_meta(
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """시즌 정보, 오늘/기본 경기일, 30개 구단 ID·약어·한글명, 코리안 리거 목록 및 이용 고지를 반환합니다."""
    meta = await _call_service("get_meta", mlb_client.get_meta)
    return render_output(meta, output_format, format_meta_md)


@mcp.tool(
    title="데일리 MLB 이슈 경기 및 스코어보드 요약",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_daily_summary(
    date: str | None = None,
    korean_only: StrictBool = False,
    top_issues: StrictInt = 5,
    refresh: StrictBool = False,
    output_format: Literal["markdown", "json"] = "markdown",
    game_type: Literal["R", "S"] | None = None,
) -> str:
    """특정 날짜(YYYY-MM-DD, 생략 시 기본 경기일)의 MLB 이슈 경기 순위, 팀별 요점, 코리안 리거 활약 및 전체 스코어보드를 반환합니다.

    Args:
        date: 조회할 경기 날짜 (YYYY-MM-DD). 생략하거나 'today' 입력 시 오늘 경기(일정 없으면 시즌 기본일)를 사용합니다.
        game_type: 생략 시 해당 날짜의 전체 경기, R은 정규시즌, S는 시범경기만 조회합니다.
        korean_only: True이면 코리안 리거가 출전한 경기만 필터링합니다.
        top_issues: 상세 요점을 포함할 상위 이슈 경기 수 (1~15, 기본값 5).
        refresh: True이면 로컬 단기 캐시를 건너뛰고 최신 데이터를 다시 조회합니다 (30초 쿨다운 적용).
        output_format: 'markdown'(기본, 토큰 효율적) 또는 'json'.
    """
    validated_top = validate_int_range("top_issues", top_issues, 1, 15)
    validated_date = validate_text_len("date", date, 16) if date is not None else None
    data = await _call_service(
        "get_daily_summary",
        mlb_client.get_daily_summary,
        validated_date,
        refresh,
        korean_only,
        game_type,
    )
    return render_output(data, output_format, lambda d: format_daily_md(d, top_issues=validated_top))


@mcp.tool(
    title="단일 경기 풀 박스스코어 및 득점 흐름",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_game_detail(
    game_id: StrictInt,
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """특정 game_id의 전체 타자/투수 박스스코어, 이닝별 라인스코어, 팀별 요점 정리 및 사실 기반 한국어 득점 흐름을 반환합니다.

    Args:
        game_id: MLB 경기 고유 ID (get_daily_summary 또는 get_team_recaps 결과에서 확인 가능).
        output_format: 'markdown'(기본) 또는 'json'.
    """
    validated_id = validate_game_id(game_id)
    detail = await _call_service("get_game_detail", mlb_client.get_game_detail, validated_id)
    return render_output(detail, output_format, format_game_detail_md)


@mcp.tool(
    title="MLB 팀 순위 조회 (지구별·와일드카드·통합)",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_standings(
    season: StrictInt | None = None,
    view: Literal["divisions", "wildcard", "overall", "all"] = "divisions",
    league: Literal["all", "AL", "NL"] = "all",
    refresh: StrictBool = False,
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """MLB 지구별 순위, 와일드카드 순위 또는 전체 통합 순위를 반환합니다.

    Args:
        season: 시즌 연도 (2020~2035, 생략 시 개막 전에는 직전 시즌).
        view: 'divisions'(지구별, 기본), 'wildcard'(와일드카드), 'overall'(통합), 'all'(전체).
        league: 'all'(양 리그), 'AL'(아메리칸리그), 'NL'(내셔널리그).
        refresh: True이면 캐시를 무시하고 새로 조회합니다 (30초 쿨다운 적용).
        output_format: 'markdown'(기본) 또는 'json'.
    """
    validated_season = _optional_season(season)
    data = await _call_service("get_standings", mlb_client.get_standings, validated_season, view, league, refresh)
    return render_output(data, output_format, format_standings_md)


@mcp.tool(
    title="MLB 개인 부문별 순위 (타자·투수 리더보드)",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_leaders(
    group: Literal["hitting", "pitching"] = "hitting",
    league: Literal["all", "AL", "NL"] = "all",
    category: str | None = None,
    limit: StrictInt = 10,
    season: StrictInt | None = None,
    refresh: StrictBool = False,
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """시즌 타자/투수 개인 부문별 리더보드를 반환합니다.

    Args:
        group: 'hitting'(타자) 또는 'pitching'(투수).
        league: 'all'(전체), 'AL', 'NL'.
        category: 특정 부문만 조회할 때 지정 (예: 'HR', '홈런', 'AVG', '타율', 'OPS', 'ERA', 'SO', '탈삼진', 'SV'). 생략 시 전체 부문 조회.
        limit: 부문별 표시 인원 (3~50, 기본값 10).
        season: 시즌 연도 (2020~2035, 생략 시 개막 전에는 직전 시즌).
        refresh: True이면 캐시를 무시하고 새로 조회합니다 (30초 쿨다운 적용).
        output_format: 'markdown'(기본) 또는 'json'.
    """
    validated_season = _optional_season(season)
    validated_limit = validate_int_range("limit", limit, 3, 50)
    validated_cat = validate_text_len("category", category, 40) if category is not None else None
    data = await _call_service(
        "get_leaders",
        mlb_client.get_leaders,
        validated_season,
        group,
        league,
        validated_cat,
        validated_limit,
        refresh,
    )
    return render_output(data, output_format, format_leaders_md)


@mcp.tool(
    title="팀별 시즌 성적 및 최근 경기 박스스코어 리캡",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_team_recaps(
    team: str,
    season: StrictInt | None = None,
    month: StrictInt | None = None,
    limit: StrictInt | None = None,
    output_format: Literal["markdown", "json"] = "markdown",
    include_upcoming: StrictBool = False,
    game_type: Literal["R", "S"] | None = None,
) -> str:
    """구단의 시즌 성적과 최근 경기 리캡 또는 예정 경기와 양 팀 예고 선발을 한국 시각과 함께 반환합니다.

    Args:
        team: 구단 식별자 — 약어(LAD, SF, NYY), 한글명(다저스, 샌프란시스코, 양키스), 영문명(Dodgers), 팀 ID(119) 모두 지원.
        season: 시즌 연도 (2020~2035, 생략 시 개막 전에는 직전 시즌).
        month: 특정 월 필터 (2~11). 생략 시 시즌 최근 경기 기준.
        limit: 최근 종료 경기는 1~15개(기본 10), 예정 경기는 1~5개(기본 5).
        include_upcoming: True이면 리캡 대신 예정 경기와 선발 매치업을 조회합니다. 시즌 생략 시 다가오는 일정을 사용합니다.
        game_type: R은 정규시즌, S는 시범경기, 생략 시 정규시즌과 포스트시즌.
        output_format: 'markdown'(기본) 또는 'json'.
    """
    validated_team = validate_text_len("team", team, 80)
    validated_season = _optional_season(season)
    validated_limit = validate_int_range("limit", limit, 1, 5 if include_upcoming else 15) if limit is not None else None
    validated_month = validate_int_range("month", month, 2, 11) if month is not None else None
    data = await _call_service(
        "get_team_recaps",
        mlb_client.get_team_recaps,
        validated_team,
        validated_season,
        validated_month,
        validated_limit,
        include_upcoming,
        game_type,
    )
    return render_output(data, output_format, format_team_recaps_md)


@mcp.tool(
    title="선수별 시즌 타자·투수 성적 조회",
    annotations=READ_ONLY_ANNOTATIONS,
)
async def get_player_stats(
    player: str,
    season: StrictInt | None = None,
    include_postseason: StrictBool = True,
    refresh: StrictBool = False,
    output_format: Literal["markdown", "json"] = "markdown",
    recent: StrictInt | None = None,
    splits: StrictBool = False,
    game_type: Literal["R", "S"] = "R",
) -> str:
    """특정 MLB 선수의 시즌 타자·투수 성적(정규시즌 및 선택적 포스트시즌)을 단발 호출로 조회합니다.

    Args:
        player: 선수 식별자 — 주요 한글명(오타니, 이정후, 애런 저지), 영문명(Shohei Ohtani, Aaron Judge), MLB 선수 ID(660271) 지원.
        season: 시즌 연도 (2020~2035, 생략 시 개막 전에는 직전 시즌).
        include_postseason: 정규시즌 조회 시 포스트시즌 합계도 포함합니다. splits=True이면 제외됩니다.
        recent: 타격과 투구 각각 최근 1~15경기 일지와 최근 7·15경기 성적.
        splits: 좌우 상대, 홈·원정, 득점권, 월별 성적을 표시합니다.
        game_type: R은 정규시즌, S는 시범경기.
        refresh: True이면 로컬 단기 캐시를 건너뛰고 최신 데이터를 다시 조회합니다 (30초 쿨다운 적용).
        output_format: 'markdown'(기본, 토큰 효율적) 또는 'json'.
    """
    validated_player = validate_text_len("player", player, 80)
    validated_season = _optional_season(season)
    data = await _call_service(
        "get_player_stats",
        mlb_client.get_player_stats,
        validated_player,
        validated_season,
        include_postseason,
        refresh,
        recent,
        splits,
        game_type,
    )
    return render_output(data, output_format, format_player_stats_md)


@mcp.tool(title="MLB 포스트시즌 대진표와 차전별 스코어", annotations=READ_ONLY_ANNOTATIONS)
async def get_postseason(
    season: StrictInt | None = None,
    refresh: StrictBool = False,
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """지정한 시즌(2020~2035)의 와일드카드부터 월드시리즈까지 시리즈 전적, 차전별 점수와 game_id를 조회합니다."""
    data = await _call_service("get_postseason", mlb_client.get_postseason, _optional_season(season), refresh)
    return render_output(data, output_format, format_postseason_md)


@mcp.tool(title="코리안 리거 시즌 현황판", annotations=READ_ONLY_ANNOTATIONS)
async def get_koreans(
    season: StrictInt | None = None,
    refresh: StrictBool = False,
    game_type: Literal["R", "S"] = "R",
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """추적 명단 전원의 소속팀과 정규시즌(R) 또는 시범경기(S) 성적, 마지막 출전 기록을 조회합니다."""
    data = await _call_service("get_koreans", mlb_client.get_koreans, _optional_season(season), refresh, game_type)
    return render_output(data, output_format, format_koreans_md)


@mcp.tool(title="선수 2~4명 시즌 성적 비교", annotations=READ_ONLY_ANNOTATIONS)
async def compare_players(
    players: list[str],
    season: StrictInt | None = None,
    refresh: StrictBool = False,
    game_type: Literal["R", "S"] = "R",
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """선수 이름이나 ID 문자열 2~4개를 받아 정규시즌(R) 또는 시범경기(S) 타격·투구 성적을 비교합니다."""
    data = await _call_service(
        "compare_players", mlb_client.compare_players, players, _optional_season(season), refresh, game_type,
    )
    return render_output(data, output_format, format_player_comparison_md)


@mcp.tool(title="두 구단 시즌 상대전적", annotations=READ_ONLY_ANNOTATIONS)
async def compare_teams(
    team: str,
    opponent: str,
    season: StrictInt | None = None,
    refresh: StrictBool = False,
    game_type: Literal["R", "S"] = "R",
    output_format: Literal["markdown", "json"] = "markdown",
) -> str:
    """첫 구단(team) 기준 상대 구단(opponent)과 정규시즌(R) 또는 시범경기(S) 승패·득실점 및 최근 5경기를 조회합니다."""
    data = await _call_service(
        "compare_teams", mlb_client.compare_teams, team, opponent, _optional_season(season), refresh, game_type,
    )
    return render_output(data, output_format, format_head_to_head_md)


@mcp.prompt(name="morning-briefing", title="MLB 모닝 브리핑")
def morning_briefing(date: str | None = None) -> str:
    """경기일(YYYY-MM-DD)을 지정하거나 기본 경기일로 한국어 브리핑을 만듭니다."""
    day = validate_date_str(date) if date is not None else "today"
    return (
        f"get_daily_summary(date='{day}', top_issues=5)를 한 번 호출해 한국어로 요약하세요. "
        "실제 조회일과 비시즌 안내를 먼저 밝히고, 관심 경기와 선수, 코리안 리거, 주요 승부처와 나머지 스코어를 정리하세요. "
        "예정 경기는 한국 시간과 함께 구분하고 제공된 통계만 사용하세요."
    )


@mcp.prompt(name="korean-leaguers-report", title="코리안 리거 리포트")
def korean_leaguers_report() -> str:
    """코리안 리거의 최근 출전 기록과 시즌 성적을 함께 정리합니다."""
    return (
        "get_koreans()를 한 번 호출해 조회 시즌과 자동 선택 안내를 밝히고, "
        "각 선수의 소속팀, 최근 출전일과 경기 기록, 타격·투구 시즌 성적을 한국어 표로 정리하세요. "
        "기록이 없는 선수도 포함하고 결장 사유를 추정하지 마세요."
    )


def main() -> None:
    """stdio 전송으로 boxscore MCP 서버를 실행합니다."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

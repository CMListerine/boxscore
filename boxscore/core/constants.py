"""MLB 시즌 상수, 30개 구단 메타데이터, 코리안 리거, 리더 부문 및 팀/카테고리 해석 유틸.

주의: MLB 공식 구단 로고(mlbstatic.com) 및 선수 사진 URL을 일절 포함하지 않습니다.
"""

from __future__ import annotations

import os
import unicodedata
from typing import Any


def _load_season_year() -> int:
    raw = os.environ.get("BOXSCORE_SEASON_YEAR", "2026").strip()
    try:
        year = int(raw)
        if 2020 <= year <= 2035:
            return year
    except ValueError:
        pass
    return 2026


SEASON_YEAR = _load_season_year()
SEASON_START = f"{SEASON_YEAR}-03-25"
SEASON_END = f"{SEASON_YEAR}-10-31"
DEFAULT_FALLBACK_DATE = f"{SEASON_YEAR}-09-27"  # 정규시즌 최종일 기준 기본 폴백

# 비대량·단기 캐시 정책: 영구 DB 적재 없이 최대 24시간 단기 캐시만 유지
SHORT_CACHE_TTL_SECONDS = 86400
LIVE_CACHE_TTL_SECONDS = 60
STANDINGS_CACHE_TTL_SECONDS = 900

LEGAL_NOTICE: dict[str, str] = {
    "brand_name": "boxscore",
    "license": "GNU General Public License v3.0 or later (GPL-3.0-or-later)",
    "disclaimer_ko": (
        "본 프로젝트(boxscore)는 개인 학습 및 경기 기록 분석을 위한 비공식·비상업 로컬 CLI/MCP 도구이며, "
        "Major League Baseball(MLB), MLB Advanced Media, L.P.(MLBAM) 및 각 구단과 어떠한 제휴·후원 관계도 없습니다."
    ),
    "data_terms_ko": (
        "경기 통계 수치는 개인·비상업·비대량 이용 범위 내에서 MLB Stats API를 참조하며 "
        f"(Copyright {SEASON_YEAR} MLB Advanced Media, L.P.), "
        "공식 구단 로고·선수 사진·영문 원문 중계 문장은 사용하지 않습니다."
    ),
    "terms_url": "http://gdx.mlb.com/components/copyright.txt",
    "oss_notice_ko": "오픈소스 래퍼: toddrob99/MLB-StatsAPI (GNU GPLv3)",
}

QUICK_DATES = [
    {"date": f"{SEASON_YEAR}-09-27", "label": "정규시즌 최종일", "sub": "9/27"},
    {"date": f"{SEASON_YEAR}-10-28", "label": "월드시리즈", "sub": "10/28"},
    {"date": f"{SEASON_YEAR}-07-04", "label": "독립기념일", "sub": "7/4"},
    {"date": f"{SEASON_YEAR}-03-26", "label": "개막전", "sub": "3/26"},
]

DIVISION_META: dict[int, dict[str, str | int]] = {
    201: {"id": 201, "league_id": 103, "league": "AL", "league_ko": "아메리칸리그", "name": "AL East", "name_ko": "AL 동부"},
    202: {"id": 202, "league_id": 103, "league": "AL", "league_ko": "아메리칸리그", "name": "AL Central", "name_ko": "AL 중부"},
    200: {"id": 200, "league_id": 103, "league": "AL", "league_ko": "아메리칸리그", "name": "AL West", "name_ko": "AL 서부"},
    204: {"id": 204, "league_id": 104, "league": "NL", "league_ko": "내셔널리그", "name": "NL East", "name_ko": "NL 동부"},
    205: {"id": 205, "league_id": 104, "league": "NL", "league_ko": "내셔널리그", "name": "NL Central", "name_ko": "NL 중부"},
    203: {"id": 203, "league_id": 104, "league": "NL", "league_ko": "내셔널리그", "name": "NL West", "name_ko": "NL 서부"},
}

DIVISION_ORDER = [201, 202, 200, 204, 205, 203]

# 30개 구단 메타데이터 (공식 로고 URL·상표 이미지 미포함)
TEAMS_META: dict[int, dict[str, str | int]] = {
    108: {"id": 108, "abbr": "LAA", "name": "Los Angeles Angels", "name_ko": "LA 에인절스", "short_ko": "에인절스", "league_id": 103, "league": "AL", "division_id": 200, "division_ko": "AL 서부"},
    109: {"id": 109, "abbr": "AZ", "name": "Arizona Diamondbacks", "name_ko": "애리조나 다이아몬드백스", "short_ko": "애리조나", "league_id": 104, "league": "NL", "division_id": 203, "division_ko": "NL 서부"},
    110: {"id": 110, "abbr": "BAL", "name": "Baltimore Orioles", "name_ko": "볼티모어 오리올스", "short_ko": "볼티모어", "league_id": 103, "league": "AL", "division_id": 201, "division_ko": "AL 동부"},
    111: {"id": 111, "abbr": "BOS", "name": "Boston Red Sox", "name_ko": "보스턴 레드삭스", "short_ko": "보스턴", "league_id": 103, "league": "AL", "division_id": 201, "division_ko": "AL 동부"},
    112: {"id": 112, "abbr": "CHC", "name": "Chicago Cubs", "name_ko": "시카고 컵스", "short_ko": "컵스", "league_id": 104, "league": "NL", "division_id": 205, "division_ko": "NL 중부"},
    113: {"id": 113, "abbr": "CIN", "name": "Cincinnati Reds", "name_ko": "신시내티 레즈", "short_ko": "신시내티", "league_id": 104, "league": "NL", "division_id": 205, "division_ko": "NL 중부"},
    114: {"id": 114, "abbr": "CLE", "name": "Cleveland Guardians", "name_ko": "클리블랜드 가디언스", "short_ko": "클리블랜드", "league_id": 103, "league": "AL", "division_id": 202, "division_ko": "AL 중부"},
    115: {"id": 115, "abbr": "COL", "name": "Colorado Rockies", "name_ko": "콜로라도 로키스", "short_ko": "콜로라도", "league_id": 104, "league": "NL", "division_id": 203, "division_ko": "NL 서부"},
    116: {"id": 116, "abbr": "DET", "name": "Detroit Tigers", "name_ko": "디트로이트 타이거스", "short_ko": "디트로이트", "league_id": 103, "league": "AL", "division_id": 202, "division_ko": "AL 중부"},
    117: {"id": 117, "abbr": "HOU", "name": "Houston Astros", "name_ko": "휴스턴 애스트로스", "short_ko": "휴스턴", "league_id": 103, "league": "AL", "division_id": 200, "division_ko": "AL 서부"},
    118: {"id": 118, "abbr": "KC", "name": "Kansas City Royals", "name_ko": "캔자스시티 로열스", "short_ko": "캔자스시티", "league_id": 103, "league": "AL", "division_id": 202, "division_ko": "AL 중부"},
    119: {"id": 119, "abbr": "LAD", "name": "Los Angeles Dodgers", "name_ko": "LA 다저스", "short_ko": "다저스", "league_id": 104, "league": "NL", "division_id": 203, "division_ko": "NL 서부"},
    120: {"id": 120, "abbr": "WSH", "name": "Washington Nationals", "name_ko": "워싱턴 내셔널스", "short_ko": "워싱턴", "league_id": 104, "league": "NL", "division_id": 204, "division_ko": "NL 동부"},
    121: {"id": 121, "abbr": "NYM", "name": "New York Mets", "name_ko": "뉴욕 메츠", "short_ko": "메츠", "league_id": 104, "league": "NL", "division_id": 204, "division_ko": "NL 동부"},
    133: {"id": 133, "abbr": "ATH", "name": "Athletics", "name_ko": "애슬레틱스", "short_ko": "애슬레틱스", "league_id": 103, "league": "AL", "division_id": 200, "division_ko": "AL 서부"},
    134: {"id": 134, "abbr": "PIT", "name": "Pittsburgh Pirates", "name_ko": "피츠버그 파이리츠", "short_ko": "피츠버그", "league_id": 104, "league": "NL", "division_id": 205, "division_ko": "NL 중부"},
    135: {"id": 135, "abbr": "SD", "name": "San Diego Padres", "name_ko": "샌디에이고 파드리스", "short_ko": "샌디에이고", "league_id": 104, "league": "NL", "division_id": 203, "division_ko": "NL 서부"},
    136: {"id": 136, "abbr": "SEA", "name": "Seattle Mariners", "name_ko": "시애틀 매리너스", "short_ko": "시애틀", "league_id": 103, "league": "AL", "division_id": 200, "division_ko": "AL 서부"},
    137: {"id": 137, "abbr": "SF", "name": "San Francisco Giants", "name_ko": "샌프란시스코 자이언츠", "short_ko": "샌프란시스코", "league_id": 104, "league": "NL", "division_id": 203, "division_ko": "NL 서부"},
    138: {"id": 138, "abbr": "STL", "name": "St. Louis Cardinals", "name_ko": "세인트루이스 카디널스", "short_ko": "세인트루이스", "league_id": 104, "league": "NL", "division_id": 205, "division_ko": "NL 중부"},
    139: {"id": 139, "abbr": "TB", "name": "Tampa Bay Rays", "name_ko": "탬파베이 레이스", "short_ko": "탬파베이", "league_id": 103, "league": "AL", "division_id": 201, "division_ko": "AL 동부"},
    140: {"id": 140, "abbr": "TEX", "name": "Texas Rangers", "name_ko": "텍사스 레인저스", "short_ko": "텍사스", "league_id": 103, "league": "AL", "division_id": 200, "division_ko": "AL 서부"},
    141: {"id": 141, "abbr": "TOR", "name": "Toronto Blue Jays", "name_ko": "토론토 블루제이스", "short_ko": "토론토", "league_id": 103, "league": "AL", "division_id": 201, "division_ko": "AL 동부"},
    142: {"id": 142, "abbr": "MIN", "name": "Minnesota Twins", "name_ko": "미네소타 트윈스", "short_ko": "미네소타", "league_id": 103, "league": "AL", "division_id": 202, "division_ko": "AL 중부"},
    143: {"id": 143, "abbr": "PHI", "name": "Philadelphia Phillies", "name_ko": "필라델피아 필리스", "short_ko": "필라델피아", "league_id": 104, "league": "NL", "division_id": 204, "division_ko": "NL 동부"},
    144: {"id": 144, "abbr": "ATL", "name": "Atlanta Braves", "name_ko": "애틀랜타 브레이브스", "short_ko": "애틀랜타", "league_id": 104, "league": "NL", "division_id": 204, "division_ko": "NL 동부"},
    145: {"id": 145, "abbr": "CWS", "name": "Chicago White Sox", "name_ko": "시카고 화이트삭스", "short_ko": "화이트삭스", "league_id": 103, "league": "AL", "division_id": 202, "division_ko": "AL 중부"},
    146: {"id": 146, "abbr": "MIA", "name": "Miami Marlins", "name_ko": "마이애미 말린스", "short_ko": "마이애미", "league_id": 104, "league": "NL", "division_id": 204, "division_ko": "NL 동부"},
    147: {"id": 147, "abbr": "NYY", "name": "New York Yankees", "name_ko": "뉴욕 양키스", "short_ko": "양키스", "league_id": 103, "league": "AL", "division_id": 201, "division_ko": "AL 동부"},
    158: {"id": 158, "abbr": "MIL", "name": "Milwaukee Brewers", "name_ko": "밀워키 브루어스", "short_ko": "밀워키", "league_id": 104, "league": "NL", "division_id": 205, "division_ko": "NL 중부"},
}

# 흔히 쓰이는 영문/한글 별칭 매핑
TEAM_ALIASES: dict[str, int] = {
    "ari": 109,
    "dbacks": 109,
    "diamondbacks": 109,
    "다이아몬드백스": 109,
    "디백스": 109,
    "oak": 133,
    "오클랜드": 133,
    "어슬레틱스": 133,
    "wsn": 120,
    "was": 120,
    "nats": 120,
    "내셔널스": 120,
    "chw": 145,
    "whitesox": 145,
    "화삭": 145,
    "kcr": 118,
    "로열스": 118,
    "sdp": 135,
    "파드리스": 135,
    "샌디": 135,
    "sfg": 137,
    "자이언츠": 137,
    "샌프란": 137,
    "tbr": 139,
    "레이스": 139,
    "레드삭스": 111,
    "오리올스": 110,
    "가디언스": 114,
    "로키스": 115,
    "타이거스": 116,
    "애스트로스": 117,
    "파이리츠": 134,
    "매리너스": 136,
    "카디널스": 138,
    "레인저스": 140,
    "블루제이스": 141,
    "트윈스": 142,
    "필리스": 143,
    "브레이브스": 144,
    "말린스": 146,
    "브루어스": 158,
    "레즈": 113,
    "la다저스": 119,
    "엘에이다저스": 119,
    "la에인절스": 108,
    "뉴욕양키스": 147,
    "뉴욕메츠": 121,
}

# 코리안 리거 선수 ID 매핑
KOREAN_PLAYERS: dict[int, str] = {
    808982: "이정후",
    673490: "김하성",
    808975: "김혜성",
    678225: "배지환",
    823550: "송성문",
    808970: "고우석",
}

# 자주 조회되는 주요 MLB 선수 한글/영문 별칭 -> MLB personId 매핑 (API 검색 왕복 생략용)
PLAYER_ALIASES: dict[str, int] = {
    # 코리안 리거 영문/한글 변형
    "junghoolee": 808982,
    "leejunghoo": 808982,
    "haseongkim": 673490,
    "kimhaseong": 673490,
    "hyeseongkim": 808975,
    "kimhyeseong": 808975,
    "jihwanbae": 678225,
    "baejihwan": 678225,
    "sungmunsong": 823550,
    "songsungmun": 823550,
    "woosukgo": 808970,
    "gowoosuk": 808970,
    # 주요 MLB 스타 (검증된 MLB Stats API personId)
    "오타니": 660271,
    "오타니쇼헤이": 660271,
    "쇼헤이오타니": 660271,
    "ohtani": 660271,
    "shoheiohtani": 660271,
    "저지": 592450,
    "애런저지": 592450,
    "아론저지": 592450,
    "judge": 592450,
    "aaronjudge": 592450,
    "소토": 665742,
    "후안소토": 665742,
    "soto": 665742,
    "juansoto": 665742,
    "베츠": 605141,
    "무키베츠": 605141,
    "betts": 605141,
    "mookiebetts": 605141,
    "프리먼": 518692,
    "프레디프리먼": 518692,
    "freeman": 518692,
    "freddiefreeman": 518692,
    "야마모토": 808967,
    "야마모토요시노부": 808967,
    "yamamoto": 808967,
    "yoshinobuyamamoto": 808967,
    "이마나가": 684007,
    "이마나가쇼타": 684007,
    "imanaga": 684007,
    "shotaimanaga": 684007,
    "다르빗슈": 506433,
    "다르빗슈유": 506433,
    "darvish": 506433,
    "yudarvish": 506433,
    "사사키": 808963,
    "사사키로키": 808963,
    "sasaki": 808963,
    "rokisasaki": 808963,
    "스즈키세이야": 673548,
    "세이야": 673548,
    "seiyasuzuki": 673548,
    "요시다": 807799,
    "요시다마사타카": 807799,
    "masatakayoshida": 807799,
    "센가": 673540,
    "센가코다이": 673540,
    "senga": 673540,
    "kodaisenga": 673540,
    "스킨스": 694973,
    "폴스킨스": 694973,
    "skenes": 694973,
    "paulskenes": 694973,
    "스쿠발": 669373,
    "타릭스쿠발": 669373,
    "skubal": 669373,
    "tarikskubal": 669373,
    "스넬": 605483,
    "블레이크스넬": 605483,
    "snell": 605483,
    "blakesnell": 605483,
    "트라우트": 545361,
    "마이크트라우트": 545361,
    "trout": 545361,
    "miketrout": 545361,
    "하퍼": 547180,
    "브라이스하퍼": 547180,
    "harper": 547180,
    "bryceharper": 547180,
    "아쿠냐": 660670,
    "로날드아쿠냐": 660670,
    "acuna": 660670,
    "ronaldacuna": 660670,
    "ronaldacunajr": 660670,
    "타티스": 665487,
    "페르난도타티스": 665487,
    "tatis": 665487,
    "fernandotatis": 665487,
    "fernandotatisjr": 665487,
    "마차도": 592518,
    "매니마차도": 592518,
    "machado": 592518,
    "mannymachado": 592518,
    "린도어": 596019,
    "프란시스코린도어": 596019,
    "lindor": 596019,
    "franciscolindor": 596019,
    "위트": 677951,
    "바비위트": 677951,
    "바비위트주니어": 677951,
    "bobbywitt": 677951,
    "bobbywittjr": 677951,
    "헨더슨": 683002,
    "거너헨더슨": 683002,
    "gunnarhenderson": 683002,
    "게레로": 665489,
    "블라디미르게레로": 665489,
    "블라디미르게레로주니어": 665489,
    "vladimirguerrero": 665489,
    "vladimirguerrerojr": 665489,
    "알바레즈": 670541,
    "요르단알바레즈": 670541,
    "yordanalvarez": 670541,
    "라미레즈": 608070,
    "호세라미레즈": 608070,
    "joseramirez": 608070,
    "콜": 543037,
    "게릿콜": 543037,
    "gerritcole": 543037,
    "디그롬": 594798,
    "제이콥디그롬": 594798,
    "degrom": 594798,
    "jacobdegrom": 594798,
    "휠러": 554430,
    "잭휠러": 554430,
    "zackwheeler": 554430,
    "세일": 519242,
    "크리스세일": 519242,
    "chrissale": 519242,
    "번스": 669203,
    "코빈번스": 669203,
    "corbinburnes": 669203,
    "프리드": 608331,
    "맥스프리드": 608331,
    "maxfried": 608331,
    "글래스나우": 607192,
    "타일러글래스나우": 607192,
    "glasnow": 607192,
    "tylerglasnow": 607192,
    "커쇼": 477132,
    "클레이튼커쇼": 477132,
    "kershaw": 477132,
    "claytonkershaw": 477132,
    "델라크루즈": 682829,
    "엘리델라크루즈": 682829,
    "ellydelacruz": 682829,
    "터커": 663656,
    "카일터커": 663656,
    "kyletucker": 663656,
    "알론소": 624413,
    "피트알론소": 624413,
    "petealonso": 624413,
    "시거": 608369,
    "코리시거": 608369,
    "coreyseager": 608369,
    "캐롤": 682998,
    "코빈캐롤": 682998,
    "corbincarroll": 682998,
    "훌리오로드리게스": 677594,
    "juliorodriguez": 677594,
    "롤리": 663728,
    "칼롤리": 663728,
    "calraleigh": 663728,
}

# 한국어 표기 지원 (코리안 리거 외 주요 스타 포함)
PLAYER_KO_NAMES: dict[int, str] = {
    **KOREAN_PLAYERS,
    660271: "오타니 쇼헤이",
    592450: "애런 저지",
    665742: "후안 소토",
    605141: "무키 베츠",
    518692: "프레디 프리먼",
    808967: "야마모토 요시노부",
    684007: "이마나가 쇼타",
    506433: "다르빗슈 유",
    808963: "사사키 로키",
    673548: "스즈키 세이야",
    807799: "요시다 마사타카",
    673540: "센가 코다이",
    694973: "폴 스킨스",
    669373: "타릭 스쿠발",
    605483: "블레이크 스넬",
    545361: "마이크 트라우트",
    547180: "브라이스 하퍼",
    660670: "로날드 아쿠냐 주니어",
    665487: "페르난도 타티스 주니어",
    592518: "매니 마차도",
    596019: "프란시스코 린도어",
    677951: "바비 위트 주니어",
    683002: "거너 헨더슨",
    665489: "블라디미르 게레로 주니어",
    670541: "요르단 알바레즈",
    608070: "호세 라미레즈",
    543037: "게릿 콜",
    594798: "제이콥 디그롬",
    554430: "잭 휠러",
    519242: "크리스 세일",
    669203: "코빈 번스",
    608331: "맥스 프리드",
    607192: "타일러 글래스나우",
    477132: "클레이튼 커쇼",
    682829: "엘리 데 라 크루즈",
    663656: "카일 터커",
    624413: "피트 알론소",
    608369: "코리 시거",
    682998: "코빈 캐롤",
    677594: "훌리오 로드리게스",
    663728: "칼 롤리",
}

HITTING_LEADER_CATEGORIES = [
    {"key": "homeRuns", "label": "홈런", "abbr": "HR", "api_key": "homeRuns"},
    {"key": "battingAverage", "label": "타율", "abbr": "AVG", "api_key": "battingAverage"},
    {"key": "runsBattedIn", "label": "타점", "abbr": "RBI", "api_key": "runsBattedIn"},
    {"key": "onBasePlusSlugging", "label": "OPS", "abbr": "OPS", "api_key": "onBasePlusSlugging"},
    {"key": "hits", "label": "안타", "abbr": "H", "api_key": "hits"},
    {"key": "stolenBases", "label": "도루", "abbr": "SB", "api_key": "stolenBases"},
    {"key": "runs", "label": "득점", "abbr": "R", "api_key": "runs"},
    {"key": "sluggingPercentage", "label": "장타율", "abbr": "SLG", "api_key": "sluggingPercentage"},
    {"key": "onBasePercentage", "label": "출루율", "abbr": "OBP", "api_key": "onBasePercentage"},
]

PITCHING_LEADER_CATEGORIES = [
    {"key": "earnedRunAverage", "label": "평균자책점", "abbr": "ERA", "api_key": "earnedRunAverage"},
    {"key": "wins", "label": "다승", "abbr": "W", "api_key": "wins"},
    {"key": "strikeouts", "label": "탈삼진", "abbr": "SO", "api_key": "strikeouts"},
    {"key": "saves", "label": "세이브", "abbr": "SV", "api_key": "saves"},
    {"key": "whip", "label": "WHIP", "abbr": "WHIP", "api_key": "walksAndHitsPerInningPitched"},
    {"key": "inningsPitched", "label": "이닝", "abbr": "IP", "api_key": "inningsPitched"},
]

GAME_TYPE_LABELS: dict[str, str] = {
    "R": "정규시즌",
    "F": "와일드카드",
    "D": "디비전시리즈",
    "L": "챔피언십시리즈",
    "W": "월드시리즈",
    "S": "시범경기",
    "A": "올스타전",
}

# 경기 참고 정보 중 사실 수치만 허용 (서술형 영문 노트 제외)
FACTUAL_BOX_INFO_LABELS: dict[str, str] = {
    "Venue": "구장",
    "Att": "관중",
    "T": "경기 시간",
    "First pitch": "개시 시각",
    "Weather": "날씨",
    "Wind": "바람",
}


def get_team_meta(team_id: int, fallback_name: str = "", fallback_abbr: str = "") -> dict[str, str | int]:
    meta = TEAMS_META.get(team_id)
    if meta:
        return dict(meta)
    return {
        "id": team_id,
        "abbr": fallback_abbr or "PRO",
        "name": fallback_name or f"Team {team_id}",
        "name_ko": fallback_name or f"팀 {team_id}",
        "short_ko": fallback_abbr or fallback_name or f"팀 {team_id}",
        "league_id": 0,
        "league": "PRO",
        "division_id": 0,
        "division_ko": "-",
    }


def resolve_team_id(team: int | str) -> int:
    """팀 ID, 영문 약어(LAD), 한글명(다저스/LA 다저스), 영문명(Dodgers)을 MLB 팀 ID로 변환."""
    if isinstance(team, int):
        if team in TEAMS_META:
            return team
        raise ValueError(f"알 수 없는 MLB 팀 ID입니다: {team}")

    raw = str(team or "").strip()
    if not raw:
        raise ValueError("팀 이름, 약어(예: LAD, SF) 또는 팀 ID(예: 119)를 입력하세요.")

    if raw.isdigit():
        tid = int(raw)
        if tid in TEAMS_META:
            return tid
        raise ValueError(f"알 수 없는 MLB 팀 ID입니다: {tid}")

    norm = raw.lower()
    compact = norm.replace(" ", "").replace("-", "").replace(".", "")

    if compact in TEAM_ALIASES:
        return TEAM_ALIASES[compact]

    # 1차: 정확 일치 (abbr, short_ko, name_ko, name)
    for tid, meta in TEAMS_META.items():
        candidates = (
            str(meta["abbr"]).lower(),
            str(meta["short_ko"]).lower(),
            str(meta["name_ko"]).lower(),
            str(meta["name_ko"]).lower().replace(" ", ""),
            str(meta["name"]).lower(),
            str(meta["name"]).lower().replace(" ", ""),
        )
        if norm in candidates or compact in candidates:
            return tid

    # 2차: 부분 문자열 일치 (유일하게 매칭될 때만 허용)
    matches: list[tuple[int, dict[str, Any]]] = []
    for tid, meta in TEAMS_META.items():
        haystack = " ".join(
            [
                str(meta["abbr"]).lower(),
                str(meta["short_ko"]).lower(),
                str(meta["name_ko"]).lower(),
                str(meta["name"]).lower(),
            ]
        )
        if norm in haystack or compact in haystack.replace(" ", ""):
            matches.append((tid, meta))

    if len(matches) == 1:
        return matches[0][0]
    if len(matches) > 1:
        options = ", ".join(f"{m['name_ko']}({m['abbr']})" for _, m in matches[:5])
        raise ValueError(f"'{raw}'에 해당하는 팀이 여러 개입니다: {options}. 더 구체적으로 입력해 주세요.")

    raise ValueError(
        f"'{raw}'에 해당하는 MLB 구단을 찾을 수 없습니다. "
        "예: LAD, SF, 다저스, 샌프란시스코, Yankees, 119"
    )


def resolve_leader_category(category: str | None, group: str = "hitting") -> dict[str, str] | None:
    """부문 코드(homeRuns), 약어(HR), 한글명(홈런)을 표준 카테고리 dict로 변환."""
    if not category:
        return None

    cats = PITCHING_LEADER_CATEGORIES if group == "pitching" else HITTING_LEADER_CATEGORIES
    norm = category.strip().lower()
    extra_aliases = {
        "k": "strikeouts",
        "so": "strikeouts",
        "삼진": "strikeouts",
        "방어율": "earnedRunAverage",
        "자책점": "earnedRunAverage",
        "승": "wins",
        "승수": "wins",
        "세이브": "saves",
        "타율": "battingAverage",
        "홈런": "homeRuns",
        "타점": "runsBattedIn",
        "도루": "stolenBases",
        "안타": "hits",
        "득점": "runs",
    }
    target_key = extra_aliases.get(norm)

    for c in cats:
        if target_key and c["key"] == target_key:
            return c
        if norm in (c["key"].lower(), c["abbr"].lower(), c["label"].lower(), c["api_key"].lower()):
            return c

    available = ", ".join(f"{c['abbr']}({c['label']})" for c in cats)
    raise ValueError(f"'{category}'는 {group} 부문에 없는 항목입니다. 가능 항목: {available}")


def strip_accents(text: str) -> str:
    """라틴 발음 구별 기호(ñ, é, í 등)를 제거하고 한글은 NFC 완성형으로 정규화해 소문자 반환."""
    stripped = "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    )
    return unicodedata.normalize("NFC", stripped).lower()


def resolve_known_player_id(player: int | str) -> int | None:
    """정수 ID, 숫자 문자열, 코리안 리거, 주요 선수 한글/영문 별칭을 MLB personId로 즉시 변환.

    정적 매핑에 없는 영문 이름 등은 None을 반환해 상위 서비스가 API 검색을 수행하도록 위임합니다.
    """
    if isinstance(player, bool):
        raise ValueError(f"유효하지 않은 선수 식별자입니다: {player}")
    if isinstance(player, int):
        if 1 <= player <= 99_999_999:
            return player
        raise ValueError(f"유효하지 않은 MLB 선수 ID입니다: {player}")

    raw = str(player or "").strip()
    if not raw:
        raise ValueError("선수 이름(예: 오타니, 이정후, Aaron Judge) 또는 선수 ID(예: 660271)를 입력하세요.")

    if raw.isdigit():
        pid = int(raw)
        if 1 <= pid <= 99_999_999:
            return pid
        raise ValueError(f"유효하지 않은 MLB 선수 ID입니다: {pid}")

    # 한글 끝의 '선수' 접미사 허용 (예: '오타니 선수' -> '오타니')
    cleaned = raw
    if cleaned.endswith("선수") and len(cleaned) > 2:
        cleaned = cleaned[:-2].strip()

    compact = strip_accents(cleaned).replace(" ", "").replace("-", "").replace(".", "").replace("'", "")
    if not compact:
        raise ValueError("선수 이름 또는 선수 ID를 입력하세요.")

    # 1) 코리안 리거 한글명 매칭
    for pid, ko_name in KOREAN_PLAYERS.items():
        if compact == ko_name.replace(" ", ""):
            return pid

    # 2) 주요 선수 한글/영문 별칭 매칭
    if compact in PLAYER_ALIASES:
        return PLAYER_ALIASES[compact]

    return None

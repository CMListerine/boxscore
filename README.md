# boxscore — 비공식 개인용 MLB 박스스코어 요점 정리 CLI · MCP · Agent Skill

**한국어** | [English](./README.en.md) | [日本語](./README.ja.md) | [ภาษาไทย](./README.th.md) | [Tiếng Việt](./README.vi.md) | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

[toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI)를 활용해 메이저리그(MLB) 경기의 박스스코어·이닝 점수 수치를 자동 분석하고 **팀별 데일리 요점 정리**를 제공하는 **로컬 개인용** **CLI · MCP 서버 · Agent Skill** 패키지입니다.

---

## 주요 기능

- **데일리 이슈 경기 분석 (`daily`)**: 끝내기, 연장전, 역전극, 화력 난타전, 완봉/투수전, 멀티홈런, 코리안 리거 출전 여부를 자동 점수화해 핵심 이슈 순으로 양 팀 요점을 정리합니다.
- **단일 경기 풀 박스스코어 (`game`)**: 타자/투수 전체 박스스코어, 이닝별 라인스코어, 팀별 상세 요점, 순수 경기 수치 기반 한국어 득점 흐름을 제공합니다.
- **팀별 시즌 리캡 (`team`)**: 팀 약어(`LAD`, `SF`), 한글명(`다저스`, `샌프란시스코`), 영문명(`Dodgers`), 팀 ID(`119`) 어느 것으로나 30개 구단의 시즌 성적, 핵심 타자/투수 TOP 6, 경기별 요점 타임라인을 조회합니다.
- **선수별 시즌 성적 (`player`)**: 한글명(`오타니`, `이정후`), 영문명(`Shohei Ohtani`), 선수 ID(`660271`)로 특정 선수의 정규시즌·포스트시즌 타자/투수 성적을 단일 API 요청으로 빠르게 조회합니다.
- **팀 순위 (`standings`)**: 지구별 / 와일드카드 / 전체 통합 순위 (AL/NL 필터 지원).
- **개인 순위 (`leaders`)**: 타자(HR·AVG·RBI·OPS·H·SB 등) / 투수(ERA·W·SO·SV·WHIP·IP) 부문별 리더보드 (특정 부문 필터 지원).
- **단기 TTL 로컬 캐시 (`cache`)**: 중복 API 요청을 줄이기 위해 사용자 캐시 폴더(`~/.cache/boxscore/mlb_cache.sqlite3`)에 최대 24시간 단기 캐시만 유지합니다.

---

## 요구 사항

- Python 3.11 이상
- [`uv`](https://docs.astral.sh/uv/) (권장) 또는 `pip` / `pipx`

---

## 설치 및 빠른 시작

### 1) 설치 없이 바로 실행 (`uvx` 권장)

```bash
# 오늘(또는 기본 경기일) MLB 이슈 경기 요약
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily

# 코리안 리거 출전 경기만 보기
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily -k

# 특정 구단 최근 경기 리캡 (약어·한글명·영문명 모두 가능)
uvx --from git+https://github.com/CMListerine/boxscore boxscore team 다저스
```

### 2) 전역 CLI로 설치

```bash
# uv tool 사용 시
uv tool install git+https://github.com/CMListerine/boxscore

# 또는 저장소 클론 후 로컬 설치
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv && uv pip install --python .venv/bin/python -e .
```

---

## CLI 사용 예시

```bash
# 기본 경기일 데일리 요점 정리 (마크다운)
boxscore daily

# 특정 날짜 + 상위 이슈 3경기 + JSON 출력
boxscore daily --date 2026-09-27 --top 3 --format json

# 코리안 리거 출전 경기만 필터링
boxscore daily --date 2026-09-27 --korean-only

# 단일 경기 전체 박스스코어 & 득점 흐름 (game_id는 daily/team 결과에서 확인)
boxscore game 823164

# 팀별 시즌 성적 및 9월 경기 리캡
boxscore team SF --month 9 --limit 5
boxscore team 다저스

# 특정 선수 시즌 타자·투수 성적 (정규시즌 + 포스트시즌)
boxscore player 오타니 --season 2026
boxscore player "Aaron Judge" --no-postseason

# 팀 순위 (divisions / wildcard / overall / all)
boxscore standings --view divisions
boxscore standings --view wildcard --league NL

# 개인 순위 (부문 약어·한글명 지원)
boxscore leaders --group hitting --category 홈런 --limit 10
boxscore leaders --group pitching --category ERA --league AL

# 시즌 메타 및 30개 구단 약어/ID 목록
boxscore meta

# 로컬 캐시 상태 확인 및 초기화
boxscore cache stats
boxscore cache clear
```

---

## MCP 서버 설정 (Antigravity, Claude Desktop, Cursor, Claude Code 등)

`boxscore`는 표준 **로컬 stdio MCP 서버**(`boxscore-mcp` 또는 `boxscore mcp`)를 제공합니다. 클라이언트 MCP 설정 파일(예: `~/.gemini/config/mcp_config.json`, `claude_desktop_config.json`, `.cursor/mcp.json`)에 아래를 추가하세요.

```json
{
  "mcpServers": {
    "boxscore": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/CMListerine/boxscore",
        "boxscore-mcp"
      ]
    }
  }
}
```

로컬에 이미 설치했다면 `"command": "boxscore-mcp", "args": []`로 더 빠르게 실행할 수 있습니다.

### 제공 MCP 도구 (모두 읽기 전용)

| 도구명 | 권한 | 설명 |
|---|---|---|
| `get_meta` | Read-Only | 시즌 메타, 기본 경기일, 30개 구단 약어/ID, 코리안 리거 목록, 이용 고지 |
| `get_daily_summary` | Read-Only | 특정일(생략 시 기본일) 이슈 경기 순위, 팀별 요점, 코리안 리거 활약, 스코어보드 |
| `get_game_detail` | Read-Only | 단일 경기 풀 박스스코어, 라인스코어, 팀별 요점, 사실 기반 한국어 득점 흐름 |
| `get_standings` | Read-Only | 지구별 / 와일드카드 / 통합 팀 순위 (AL/NL 필터) |
| `get_leaders` | Read-Only | 타자 / 투수 개인 부문별 리더보드 (특정 부문 필터 지원) |
| `get_team_recaps` | Read-Only | 특정 구단(약어·한글명·영문명·ID) 시즌 성적, 핵심 선수 TOP 6, 경기별 리캡 |
| `get_player_stats` | Read-Only | 특정 선수(한글명·영문명·ID) 시즌 타자·투수 성적 (정규시즌·포스트시즌) |

> **보안 안내**: 모든 MCP 도구에는 `read_only_hint=True` / `destructive_hint=False` 어노테이션이 적용되어 있으며, 실제 코드에서도 로컬 `stdio` 전용·엄격한 입력 검증(Fail-Closed)·읽기 전용 조회만 허용합니다. 자세한 위협 모델과 취약점 제보 절차는 [SECURITY.md](./SECURITY.md)를 참고하세요.

---

## Agent Skill (`skills/boxscore/SKILL.md`)

이 저장소는 표준 Agent Skill([skills/boxscore/SKILL.md](./skills/boxscore/SKILL.md))을 포함합니다.

- **MCP + Skill 조합**: `boxscore` MCP 서버가 연결되어 있으면 도구를 직접 호출하고, `SKILL.md`에 정의된 데일리 모닝 브리핑·코리안 리거 리포트·MLBAM 약관 준수 가이드라인에 맞춰 정리합니다.
- **CLI 단독 폴백**: MCP 서버를 따로 등록하지 않은 코딩 에이전트 환경에서는 `SKILL.md`를 보고 `boxscore` CLI(또는 `uvx`)를 실행해 동일하게 브리핑합니다.

### 스킬 설치 예시

```bash
# skills CLI 사용 시
npx skills add CMListerine/boxscore

# 또는 에이전트 스킬 폴더로 직접 복사 (예: Antigravity / 공통 .agents)
cp -r skills/boxscore ~/.agents/skills/boxscore
```

---

## 환경변수 (선택)

| 변수명 | 기본값 | 설명 |
|---|---|---|
| `BOXSCORE_SEASON_YEAR` | `2026` | 기본 조회 시즌 연도 |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | 로컬 단기 TTL 캐시 저장 경로 |

---

## 개발, 테스트 및 GitHub 거버넌스

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
```

- **자동 검증 (CI)**: [.github/workflows/ci.yml](./.github/workflows/ci.yml) — Python 3.11~3.13 테스트·빌드·stdio MCP 핸드셰이크, 공개 MCP 정책 가드(`stdout` 오염·위험 호출·금지 URL·버전 동기화 검사), `pip-audit` 의존성 감사
- **보안 정책**: [SECURITY.md](./SECURITY.md) · **기여 가이드**: [CONTRIBUTING.md](./CONTRIBUTING.md) · **에이전트/저장소 규칙**: [AGENTS.md](./AGENTS.md) · **행동 강령**: [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)
- **MCP Registry 매니페스트**: [server.json](./server.json) (`io.github.CMListerine/boxscore`)

---

## 라이선스 및 이용 범위 안내 (중요)

- **오픈소스 라이선스**: 본 프로젝트는 **GNU General Public License v3.0 or later (GPL-3.0-or-later)** 라이선스로 배포됩니다. 자세한 내용은 [LICENSE](./LICENSE)를 참고하세요. (`toddrob99/MLB-StatsAPI` GPLv3 라이브러리 사용)
- **비공식·비상업 개인용 프로젝트**: 본 프로젝트는 Major League Baseball(MLB), MLB Advanced Media, L.P.(MLBAM) 및 각 구단과 어떠한 제휴·후원 관계도 없습니다.
- **MLB Stats API 이용 약관 준수**:
  - MLBAM 약관([copyright.txt](http://gdx.mlb.com/components/copyright.txt))에 따라 **개인적·비상업적·비대량(individual, non-commercial, non-bulk)** 로컬 용도로만 사용해야 합니다.
  - 상표권 및 저작권 침해 예방을 위해 **MLB 공식 구단 로고(`mlbstatic.com`)**, **선수 사진**, **MLBAM 영문 원문 중계 문장(`description`)**을 일절 사용하지 않으며, 순수 사실 통계 수치 기반 한국어 요약만 생성합니다.
  - 로컬 캐시(`mlb_cache.sqlite3`)는 원문 영구 적재를 피하고 중복 요청을 줄이기 위한 **단기 TTL(최대 24시간)**로만 유지되며 동시 요청 수를 보수적으로 제한(최대 4)합니다.
  - 공용 웹 서비스·상업적 운영에는 무료 MLB Stats API 대신 MLB 공식 라이선스 데이터 벤더와 별도 계약이 필요합니다.

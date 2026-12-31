---
name: boxscore
description: >-
  비공식 개인용 메이저리그(MLB) 박스스코어 요점 정리, 이슈 경기, 코리안 리거 활약,
  특정 선수 시즌 타자·투수 성적, 팀별 리캡, 지구/와일드카드 순위 및 개인 리더보드를 조회해 한국어로 브리핑합니다.
  사용자가 오늘 또는 특정 날짜의 MLB 경기 요약, 이슈 경기, 박스스코어, 득점 흐름,
  코리안 리거(이정후·김하성·김혜성·배지환·송성문·고우석)나 오타니·저지 등 특정 선수의 시즌 타자·투수 성적,
  특정 구단 최근 흐름, MLB 팀 순위나 타자/투수 개인 순위를 물을 때 사용하세요.
---

# boxscore — MLB 박스스코어 요점 정리 스킬

개인·비상업 로컬 환경에서 MLB Stats API의 순수 경기 수치를 분석해 한국어 야구 브리핑을 제공합니다.

## 1. 실행 방식 선택 (MCP 우선, CLI 폴백)

1. **MCP 도구가 연결되어 있는 경우 (우선 사용)**:
   `boxscore` MCP 서버의 도구(`get_daily_summary`, `get_game_detail`, `get_player_stats`, `get_team_recaps`, `get_standings`, `get_leaders`, `get_meta`)를 직접 호출합니다.
2. **MCP 도구가 없는 경우 (CLI 폴백)**:
   터미널에서 `boxscore` CLI를 실행합니다. 로컬에 설치되어 있지 않다면 `uvx`로 즉시 실행합니다.

```bash
# 로컬 설치된 경우
boxscore <subcommand> [options]

# 미설치 환경 (uvx 원라인)
uvx --from git+https://github.com/CMListerine/boxscore boxscore <subcommand> [options]
```

## 2. 요청별 도구 / CLI 매핑

| 사용자 요청 | MCP 도구 | CLI 명령 |
|---|---|---|
| 오늘 / 특정일 MLB 요약·이슈 경기 | `get_daily_summary(date=None, top_issues=5)` | `boxscore daily [--date YYYY-MM-DD] [--top 5]` |
| 코리안 리거 활약만 모아보기 | `get_daily_summary(date=..., korean_only=True)` | `boxscore daily [--date YYYY-MM-DD] -k` |
| 특정 경기 풀 박스스코어·득점 흐름 | `get_game_detail(game_id=...)` | `boxscore game <GAME_ID>` |
| 특정 선수 시즌 타자·투수 성적 (정규·PS) | `get_player_stats(player="오타니", season=2026)` | `boxscore player 오타니 [-s 2026]` |
| 특정 팀 시즌 성적·최근 경기 리캡 | `get_team_recaps(team="다저스", month=None, limit=10)` | `boxscore team 다저스 [--month 9] [--limit 10]` |
| 지구별 / 와일드카드 / 통합 팀 순위 | `get_standings(view="divisions", league="all")` | `boxscore standings [--view wildcard] [--league NL]` |
| 타자 / 투수 개인 부문 순위 | `get_leaders(group="hitting", category="HR", limit=10)` | `boxscore leaders [-g pitching] [-c ERA] [-l AL]` |
| 시즌 기본일·30개 구단 약어/ID 확인 | `get_meta()` | `boxscore meta` |

> **팁**
> - `date`를 생략하면 오늘 경기(정규 일정이 없는 비시즌/휴식일이면 시즌 기본 경기일)를 자동 선택합니다.
> - `team` 인자는 팀 ID(`119`), 약어(`LAD`, `SF`), 한글명(`다저스`, `샌프란시스코`), 영문명(`Dodgers`)을 모두 인식합니다.
> - `player` 인자는 주요 한글명(`오타니`, `이정후`, `애런 저지`), 영문명(`Shohei Ohtani`), 선수 ID(`660271`)를 모두 인식하며, 투타 겸업 선수의 타자·투수 성적과 포스트시즌 기록을 단 1회 요청으로 조회합니다.
> - `category` 인자는 약어(`HR`, `AVG`, `ERA`, `SO`)와 한글명(`홈런`, `타율`, `평균자책점`, `탈삼진`)을 모두 인식합니다.
> - 구조화된 수치 계산이 필요할 때만 `output_format="json"` (CLI: `--format json`)을 사용하세요. 기본 `markdown` 출력이 토큰 효율이 훨씬 높습니다.
> - **단발 조회 원칙 (응답 속도 최적화)**: `boxscore` 도구는 공식 MLB Stats API 수치를 직접 반환하므로, 결과가 정상 조회되었다면 별도 웹 검색이나 `gameLog` 추가 검증 턴을 반복하지 말고 즉시 브리핑을 작성하세요.

## 3. 브리핑 작성 절차

### A. 데일리 MLB 모닝 브리핑 ("오늘 MLB 요약해 줘")
1. `get_daily_summary()` (또는 `boxscore daily`) 호출.
2. 아래 순서로 간결하게 한국어 브리핑 구성:
   - **오늘의 하이라이트**: 타자 MVP, 투수 MVP, 🇰🇷 코리안 리거 출전 성적
   - **이슈 경기 TOP 3~5**: 끝내기·연장·역전극·난타전·완봉 등 태그와 함께 양 팀 핵심 요점 요약
   - **전체 스코어보드**: 나머지 경기 결과 한눈에 정리
   - 비시즌/휴식일이라 기본 폴백 날짜가 조회된 경우 `date_note`를 상단에 명시

### B. 특정 경기 심층 분석 ("어제 다저스 경기 박스스코어 자세히")
1. `game_id`를 모르면 `get_daily_summary(date=...)` 또는 `get_team_recaps(team="다저스", limit=3)`으로 `game_id`를 먼저 확인.
2. `get_game_detail(game_id=...)` 호출.
3. 이닝별 라인스코어 → 승부처·득점 흐름 → 핵심 타자/투수 기록 → 불펜 운용 순으로 정리.

### C. 코리안 리거 리포트 ("이정후·김혜성 오늘 어땠어?")
1. `get_daily_summary(korean_only=True)`로 해당 날짜 출전 기록을 먼저 확인.
2. 시즌 누적 성적이 필요하면 `get_player_stats(player="이정후")`로 단발 조회하고, 소속팀 최근 흐름이 필요하면 `get_team_recaps(team=...)` 추가 조회.

### D. 특정 선수 시즌 성적 ("오타니 2026 투수·타자 성적 알려줘")
1. `get_player_stats(player="오타니", season=2026)` (또는 `boxscore player 오타니 -s 2026`) 1회 호출로 정규시즌 타자/투수 성적과 포스트시즌 기록을 한꺼번에 조회.
2. 추가 웹 검색이나 별도 교차 검증 없이 반환된 공식 통계를 그대로 깔끔하게 브리핑.

## 4. 준수 사항 (중요)

- **비공식·개인용 범위 준수**: MLB, MLBAM 및 각 구단과 무관한 개인 로컬 도구임을 전제로 합니다.
- **저작권·상표권 보호**: MLB 공식 구단 로고(`mlbstatic.com`), 선수 사진 URL, MLBAM 영문 원문 중계 문장을 임의로 삽입하거나 재게시하지 말고, 도구가 제공하는 순수 통계 수치 기반 한국어 요약만 사용합니다.
- **비대량 요청 원칙**: 수십 일 치 날짜를 반복 루프로 한꺼번에 조회하지 말고, 사용자가 요청한 날짜·팀·경기만 단건으로 조회합니다.

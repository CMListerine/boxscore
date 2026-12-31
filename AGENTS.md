# AGENTS.md — `boxscore` 공개 MCP 저장소 규칙

이 저장소(`https://github.com/CMListerine/boxscore`)에서 작업하는 모든 기여자와 AI 코딩 에이전트는 아래 규칙을 반드시 준수해야 합니다.

## 1. 공개 MCP 보안 및 아키텍처 규칙

- **로컬 stdio 전용 & 읽기 전용(Read-Only) 경계 유지**:
  - 모든 MCP 도구는 `ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=True)`를 명시해야 합니다.
  - 인증 없는 원격 HTTP/SSE 서버 바인딩이나 파일 수정·외부 명령 실행 도구를 추가하지 않습니다.
- **stdio `stdout` 위생 엄수**:
  - `boxscore/mcp_server.py`와 MCP 실행 경로에서는 `print()` 등 `stdout` 출력을 절대 사용하지 않습니다. 로그는 `sys.stderr`로만 기록합니다.
- **Fail-Closed 입력 검증**:
  - LLM이 전달하는 모든 MCP 도구 인자는 신뢰하지 않고, 범위·형식·길이를 결정적 코드로 엄격히 검증해 잘못된 입력은 `ValueError`로 차단합니다.
- **인젝션 및 위험 호출 금지**:
  - `subprocess`, `os.system`, `os.popen`, `eval`, `exec` 사용 금지.
  - SQLite 쿼리는 반드시 파라미터 바인딩(`?`)만 사용합니다.
  - API 키, 토큰, 인증 정보를 코드·테스트·문서에 하드코딩하거나 토큰 패스스루(token passthrough)를 구현하지 않습니다.

## 2. MLBAM 약관 및 저작권·상표권 규칙

- **개인·비상업·비대량(non-bulk) 원칙 유지**:
  - 로컬 캐시 상한(`SHORT_CACHE_TTL_SECONDS = 86400`, 최대 24시간)을 늘리거나 영구 아카이빙 DB로 바꾸지 않습니다.
  - 동시 요청 제한(`ThreadPoolExecutor(max_workers=4)`)을 무리하게 확대하지 않습니다.
- **금지 자산 및 원문 재게시 금지**:
  - MLB 공식 구단 로고(`mlbstatic.com`), 선수 사진 URL을 코드·문서·출력에 포함하지 않습니다.
  - MLBAM 영문 원문 중계 문장(`description`)이나 서술형 노트를 그대로 반환·저장하지 않으며, 사실 통계 기반의 정형 한국어 분류/요약만 생성합니다. (이는 간접 프롬프트 인젝션 방어선 역할도 합니다.)

## 3. 라이선스 및 릴리스 동기화 규칙

- 본 저장소는 **GNU GPLv3 (`GPL-3.0-or-later`)** 라이선스를 따릅니다 (`toddrob99/MLB-StatsAPI` 의존성 포함).
- 버전 번호 변경 시 다음 3곳을 반드시 함께 동기화합니다:
  1. `pyproject.toml` (`project.version`)
  2. `boxscore/__init__.py` (`__version__`)
  3. `server.json` (`version` 및 `packages[*].version`)
- 커밋·PR 전 반드시 `.venv/bin/pytest -v` 및 `uv build` 통과를 확인합니다.

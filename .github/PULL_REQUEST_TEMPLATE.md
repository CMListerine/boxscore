## 변경 요약
<!-- 무엇을 왜 변경했는지 간결하게 적어주세요. -->

## 변경 유형
- [ ] 버그 수정 (Bug fix)
- [ ] 기능 추가 (Feature)
- [ ] MCP 도구 / 스키마 변경
- [ ] Agent Skill (`SKILL.md`) 또는 문서 개선
- [ ] 보안 / 리팩터링 / 테스트

## 공개 MCP & 컴플라이언스 체크리스트 (필수)
- [ ] `.venv/bin/pytest -v` 및 `uv build`가 로컬에서 통과했습니다.
- [ ] 모든 MCP 도구는 **읽기 전용**(`read_only_hint=True`, `destructive_hint=False`)이며 입력 파라미터를 엄격히 검증합니다.
- [ ] `boxscore/mcp_server.py`에서 `stdout` 출력(`print`)을 사용하지 않았습니다(로그는 `stderr` 전용).
- [ ] API 키·토큰·개인정보 등 민감 정보가 코드/테스트에 포함되지 않았습니다.
- [ ] MLB 공식 로고(`mlbstatic.com`), 선수 사진, MLBAM 영문 원문 중계 문장(`description`)을 추가하지 않았습니다.
- [ ] 단기 캐시 상한(최대 24시간) 및 보수적 동시성 제한(non-bulk)을 유지했습니다.
- [ ] 변경 사항이 **GNU GPLv3** 라이선스와 호환됩니다.
- [ ] 버전이 변경된 경우 `pyproject.toml`, `boxscore/__init__.py`, `server.json`을 함께 동기화했습니다.

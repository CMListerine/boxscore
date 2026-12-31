# 보안 정책 (Security Policy)

## 지원 버전

| 버전 | 보안 업데이트 지원 |
|---|---|
| `0.1.x` (`main`) | ✅ 지원 |

## 보안 모델 및 위협 경계 (Public MCP Threat Model)

`boxscore`는 사용자 본인 PC에서 실행되는 **로컬 stdio 전용 · 읽기 전용(Read-Only) MCP 서버 및 CLI**입니다.

1. **전송 경계 (`stdio` 전용)**:
   - 네트워크 포트를 열지 않으며 원격 HTTP/SSE 엔드포인트를 노출하지 않습니다.
   - 로컬 `stdio` 프로세스는 실행 사용자와 동일한 OS 권한으로 동작하므로, 신뢰하는 MCP 클라이언트 환경(또는 필요 시 컨테이너/샌드박스)에서 실행하는 것을 권장합니다.
2. **도구 권한 경계 (Read-Only) & 로컬 캐시 하드닝**:
   - 제공하는 6개 MCP 도구는 모두 공개 MLB Stats API 조회 전용이며, 로컬 소스 파일 수정·외부 프로세스 실행·계정 변경을 수행하지 않습니다.
   - 모든 도구에는 `read_only_hint=True`, `destructive_hint=False` 어노테이션이 부여되어 있으며, 파일 쓰기는 사용자 캐시 디렉터리(`~/.cache/boxscore/mlb_cache.sqlite3`)의 단기 TTL 캐시 1곳으로만 제한됩니다.
   - 로컬 캐시는 POSIX 환경에서 **디렉터리 `0700` / SQLite 파일 `0600`(소유자 전용)** 권한을 강제하고 심볼릭 링크 리다이렉션을 차단하며, 메모리(최대 128건)·디스크(최대 500건)·TTL(최대 24시간) 상한을 적용합니다.
3. **입력 검증, 인젝션 방어 & 예외 마스킹**:
   - CLI와 MCP 모두 공통 Fail-Closed 검증(`boxscore/core/sanitize.py`)으로 인자 형식·범위·길이를 엄격히 검증합니다.
   - 로컬 SQLite 캐시는 100% 파라미터 바인딩(`?`) 및 `LIKE` 와일드카드 이스케이프만 사용하며, `subprocess` / `os.system` / `eval` / `exec`를 전혀 사용하지 않습니다.
   - 외부 MLB API에서 내려오는 문자열(`venue`, 선수명, `note`, `gameBoxInfo` 등)은 제어 문자·양방향(bidi) 제어 문자·개행 및 마크다운/HTML 제어 문자를 정제·이스케이프하며, MLBAM 영문 원문 중계 문장(`description`)은 캐시 저장 전 단계에서 제거해 **간접 프롬프트·마크다운 인젝션** 노출면을 최소화합니다.
   - MCP 도구의 예기치 않은 업스트림 오류는 상세 원인을 `stderr`에만 기록하고, 클라이언트에는 내부 경로·프록시·URL이 노출되지 않는 정제된 메시지만 반환합니다.
4. **가용성 & 비대량 보호 (DoS / Rate Limiting)**:
   - 모든 MLB Stats API HTTP 요청에 연결 5초 / 응답 15초 타임아웃(`timeout=(5, 15)`)을 강제 적용해 워커 스레드 고갈(Hang)을 방지합니다.
   - `refresh=True` 연속 호출에는 동일 캐시 키 기준 30초 쿨다운을 적용해 재시도 루프로 인한 과도한 API 호출을 차단합니다.
5. **비밀값 미수집 & 공급망 보안 (Supply Chain)**:
   - 본 프로젝트는 API 키, 사용자 인증 토큰, 개인정보를 요구·저장·전송하지 않으며 토큰 패스스루(Token Passthrough)를 수행하지 않습니다.
   - CI 워크플로의 모든 GitHub Actions는 40자리 커밋 SHA로 고정되어 있으며, `pip-audit` 및 Dependabot 보안 업데이트가 활성화되어 있습니다.
   - 보안이 중요한 환경에서 `uvx`로 실행할 때는 가변 브랜치 대신 특정 릴리스 태그로 고정 실행하는 것을 권장합니다:
     ```bash
     uvx --from git+https://github.com/CMListerine/boxscore@v0.1.0 boxscore-mcp
     ```

## 취약점 제보 방법 (Responsible Disclosure)

보안 취약점을 발견하신 경우 **공개 GitHub Issue로 등록하지 마시고**, 아래 비공개 경로로 제보해 주세요.

- **GitHub Private Vulnerability Reporting**: [Security Advisory 작성](https://github.com/CMListerine/boxscore/security/advisories/new)

제보 시 다음 정보를 함께 남겨주시면 신속한 분석에 도움이 됩니다:
- 문제 요약 및 영향 범위 (CLI / MCP 서버 / 의존성)
- 재현 단계 또는 최소 PoC
- 사용 중인 OS, Python 버전, `boxscore --version`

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
2. **도구 권한 경계 (Read-Only)**:
   - 제공하는 6개 MCP 도구는 모두 공개 MLB Stats API 조회 전용이며, 로컬 소스 파일 수정·외부 프로세스 실행·계정 변경을 수행하지 않습니다.
   - 모든 도구에는 `read_only_hint=True`, `destructive_hint=False` 어노테이션이 부여되어 있으며, 실제 코드에서도 파일 쓰기는 사용자 캐시 디렉터리(`~/.cache/boxscore/mlb_cache.sqlite3`)의 단기 TTL 캐시 1곳으로만 제한됩니다.
3. **입력 검증 & 인젝션 방어**:
   - 모든 MCP 도구 인자(`date`, `game_id`, `season`, `month`, `limit`, `team`, `category`)는 결정적 코드로 형식·범위·길이를 검증합니다(Fail-Closed).
   - 로컬 SQLite 캐시는 파라미터 바인딩(`?`)만 사용하며, `subprocess` / `os.system` / `eval` / `exec`를 전혀 사용하지 않습니다.
   - 외부 API에서 오는 자유 서술형 텍스트(MLBAM 영문 중계 문장 등)를 LLM 컨텍스트에 그대로 전달하지 않고 정형 수치·분류만 반환하여 **간접 프롬프트 인젝션(Indirect Prompt Injection)** 노출면을 최소화합니다.
4. **비밀값 및 개인정보 미수집**:
   - 본 프로젝트는 API 키, 사용자 인증 토큰, 개인정보를 요구·저장·전송하지 않으며 토큰 패스스루(Token Passthrough)를 수행하지 않습니다.

## 취약점 제보 방법 (Responsible Disclosure)

보안 취약점을 발견하신 경우 **공개 GitHub Issue로 등록하지 마시고**, 아래 비공개 경로로 제보해 주세요.

- **GitHub Private Vulnerability Reporting**: [Security Advisory 작성](https://github.com/CMListerine/boxscore/security/advisories/new)

제보 시 다음 정보를 함께 남겨주시면 신속한 분석에 도움이 됩니다:
- 문제 요약 및 영향 범위 (CLI / MCP 서버 / 의존성)
- 재현 단계 또는 최소 PoC
- 사용 중인 OS, Python 버전, `boxscore --version`

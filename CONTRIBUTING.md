# 기여 가이드 (Contributing to `boxscore`)

`boxscore` 프로젝트에 관심을 가져주셔서 감사합니다! 본 프로젝트는 **GNU GPLv3** 라이선스 하에 개인·비상업 로컬용 MLB 박스스코어 CLI · MCP 서버 · Agent Skill을 제공합니다.

## 로컬 개발 환경 설정

```bash
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
```

## 공개 MCP 기여 규칙 (필수)

PR을 생성하기 전에 아래 항목을 모두 확인해 주세요.

1. **테스트 및 빌드 통과**:
   ```bash
   .venv/bin/pytest -v
   uv build
   ```
2. **MCP 보안·위생 준수**:
   - 모든 MCP 도구는 **읽기 전용**과 엄격한 입력 검증(Fail-Closed)을 유지해야 합니다.
   - `boxscore/mcp_server.py`에서는 `stdout` 출력(`print`)을 금지합니다. 로그는 `sys.stderr`만 사용합니다.
   - `subprocess`, `os.system`, `eval`, `exec` 및 시크릿 하드코딩을 금지합니다.
3. **MLBAM 이용 약관 준수**:
   - MLB 공식 구단 로고(`mlbstatic.com`), 선수 사진, MLBAM 영문 원문 중계 문장(`description`)을 추가하지 마세요.
   - 단기 캐시 상한(최대 24시간) 및 보수적 동시성 제한(최대 4)을 유지하세요.
4. **버전 동기화**:
   - 릴리스 버전을 올릴 때 `pyproject.toml`, `boxscore/__init__.py`, `server.json`의 버전을 동일하게 맞춰주세요.
5. **라이선스**:
   - 모든 기여 코드는 저장소의 **GNU General Public License v3.0 or later (GPL-3.0-or-later)** 조건으로 배포됩니다.

## GitHub 저장소 보호 규칙 (관리자용)

저장소 관리자는 `.github/rulesets/main-protection.json`을 참고해 GitHub의 `main` 브랜치 보호 규칙(Ruleset)을 활성화할 수 있습니다.

```bash
gh api --method POST \
  repos/CMListerine/boxscore/rulesets \
  --input .github/rulesets/main-protection.json
```

또한 GitHub 저장소의 **Settings → Code security**에서 다음 옵션을 켜두는 것을 권장합니다:
- Private vulnerability reporting
- Dependabot alerts & Dependabot security updates
- Secret scanning & Push protection

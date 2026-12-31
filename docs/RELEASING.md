# boxscore 릴리스

[배포 워크플로](../.github/workflows/release.yml)는 `CMListerine/boxscore`에서 새 버전 태그를 푸시할 때 실행됩니다. PyPI에 패키지를 먼저 올리고, 업로드한 파일과 빌드 산출물의 SHA-256이 일치하면 공식 MCP Registry에 `server.json`을 등록합니다. MCP 서버는 사용자 컴퓨터에서 stdio로 실행됩니다.

## 최초 설정

1. GitHub 저장소의 **Settings → Environments**에서 `pypi`와 `mcp-registry` 환경을 만듭니다. 배포 대상은 `v*.*.*` 태그로 제한하고 필요한 경우 검토자를 지정합니다. 태그 생성 권한도 릴리스 담당자로 제한하는 것을 권장합니다.
2. PyPI 계정의 [Publishing 설정](https://pypi.org/manage/account/publishing/)에서 [신규 프로젝트용 Trusted Publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)를 등록합니다. 이미 관리 중인 프로젝트라면 해당 프로젝트의 Publishing 설정에서 등록합니다. 등록만으로 프로젝트 이름이 예약되지는 않습니다.

   | PyPI 입력 항목 | 값 |
   | --- | --- |
   | Project name | `boxscore` |
   | Owner | `CMListerine` |
   | Repository name | `boxscore` |
   | Workflow name | `release.yml` |
   | Environment name | `pypi` |

3. [MCP Registry의 PyPI 소유권 검증](https://modelcontextprotocol.io/registry/package-types)에 필요한 `<!-- mcp-name: io.github.CMListerine/boxscore -->` 주석을 `README.md`에 한 줄로 유지합니다. PyPI 프로젝트 설명에 이 주석이 포함되어야 합니다.

게시 작업은 각각 [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/)과 [MCP Registry GitHub OIDC](https://modelcontextprotocol.io/registry/github-actions)를 사용합니다. API 토큰을 저장소에 등록할 필요가 없습니다. 빌드 작업에는 게시 권한이 없으며 게시 작업은 빌드된 파일을 사용합니다.

## 버전별 절차

1. `pyproject.toml`, `boxscore/__init__.py`, `server.json`의 최상위 버전과 각 패키지 버전을 맞춥니다.
2. `.venv/bin/pytest -v`와 `uv build`를 실행하고 변경 사항을 `main`에 병합합니다.
3. 배포할 커밋에서 `v`와 프로젝트 버전을 붙인 새 태그를 푸시합니다. 예를 들어 버전이 `0.3.0`이면 태그는 `v0.3.0`입니다. 워크플로는 해당 커밋이 `main` 이력에 있는지, 태그가 프로젝트 버전과 일치하는지 확인합니다.
4. GitHub Actions에서 두 게시 작업의 성공 여부를 확인합니다. 배포된 버전으로 아래 명령과 MCP 클라이언트의 초기 연결을 확인합니다.

   ```sh
   uvx boxscore@0.3.0 --version
   uvx boxscore@0.3.0 mcp
   ```

`boxscore-mcp` 실행 파일을 직접 지정하는 경우 패키지 이름을 함께 전달합니다. 예를 들어 `uvx --from boxscore==0.3.0 boxscore-mcp`로 시작할 수 있습니다.

## 실패 시 확인 사항

- PyPI 인증이 실패하면 프로젝트 소유권, 저장소 이름, 워크플로 파일 이름, 환경 이름이 위 설정과 일치하는지 확인합니다.
- PyPI 게시 후 색인 지연이나 Registry 일시 오류로 마지막 작업만 실패하면 원래 실행의 **Re-run failed jobs**를 선택합니다. 이미 게시한 배포 파일을 덮어쓰지 않습니다. 배포 파일 자체를 수정해야 한다면 새 버전을 사용합니다.
- `mcp-publisher`를 갱신할 때는 [공식 릴리스](https://github.com/modelcontextprotocol/registry/releases)의 버전과 Linux AMD64 압축 파일 SHA-256을 함께 바꿉니다. Sigstore 서명 검증과 GitHub Actions의 40자 커밋 고정을 유지합니다.

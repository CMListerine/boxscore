"""릴리스 전에 PyPI 설명, 실행 명령, MCP Registry 메타데이터의 일치를 확인한다."""

import json
import tomllib
from pathlib import Path

from boxscore import __version__


ROOT = Path(__file__).resolve().parents[1]


def test_pypi_description_proves_mcp_package_ownership() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    server = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
    readme = (ROOT / project["readme"]).read_text(encoding="utf-8")
    assert f'<!-- mcp-name: {server["name"]} -->' in readme.splitlines()
    assert server["version"] == project["version"] == __version__

    # Registry 클라이언트는 "uvx boxscore@<version> mcp"로 stdio 서버를 실행한다.
    (package,) = server["packages"]
    assert package["registryType"] == "pypi"
    assert package["identifier"] == project["name"] == "boxscore"
    assert package["version"] == __version__
    assert package["runtimeHint"] == "uvx"
    assert package["packageArguments"] == [{"type": "positional", "value": "mcp"}]
    assert package["transport"] == {"type": "stdio"}
    assert project["scripts"][project["name"]] == "boxscore.cli:main"
    assert project["scripts"]["boxscore-mcp"] == "boxscore.mcp_server:main"

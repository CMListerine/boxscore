"""MLB Stats API wrapper and factual Korean boxscore summarizer services."""

import functools
from typing import Any

import statsapi

DEFAULT_HTTP_TIMEOUT: tuple[int, int] = (5, 15)


def _install_statsapi_timeout() -> None:
    """statsapi.get()에 기본 HTTP 타임아웃(5s connect / 15s read)을 멱등적으로 주입."""
    if getattr(statsapi.get, "_boxscore_timeout_wrapped", False):
        return
    orig_get = statsapi.get

    @functools.wraps(orig_get)
    def _timed_get(endpoint: str, params: dict[str, Any] | None = None, force: bool = False, *, request_kwargs: dict[str, Any] | None = None) -> Any:
        merged_kwargs: dict[str, Any] = {"timeout": DEFAULT_HTTP_TIMEOUT}
        if request_kwargs:
            merged_kwargs.update(request_kwargs)
        return orig_get(endpoint, params or {}, force=force, request_kwargs=merged_kwargs)

    setattr(_timed_get, "_boxscore_timeout_wrapped", True)
    statsapi.get = _timed_get


_install_statsapi_timeout()

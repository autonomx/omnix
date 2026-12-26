"""The music service as a ``MusicEngine``: what the workers and the gateway use to make takes.

Audio travels as bytes, so the service may run on another machine. ``OMNIX_MUSIC_URL`` names it.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .contracts import (
    EngineHealth,
    EngineNotReady,
    EngineRun,
    EngineUnavailable,
    MusicEngine,
    RunStatus,
)

NOT_SET_UP = "The music service isn't set up on this computer."
NOT_ANSWERING = "The music service isn't answering."
_ANSWER_SECONDS = 10
_AUDIO_SECONDS = 300


def music_service_url() -> str:
    from app.runtime.config import get_runtime_config

    endpoint = get_runtime_config().music
    return endpoint.url.rstrip("/") if endpoint is not None else ""


class MusicServiceEngine:
    def __init__(self, base_url: str | None = None, http: Any = None) -> None:
        from app.runtime.http_client import shared_http_client

        self.base_url = (base_url if base_url is not None else music_service_url()).rstrip("/")
        self.http = http or shared_http_client("music-service")

    def _call(self, method: str, path: str, *, timeout: float = _ANSWER_SECONDS, **options: Any) -> Any:
        from app.security.service_token import service_headers

        if not self.base_url:
            raise EngineUnavailable(NOT_SET_UP)
        headers = {**service_headers(), **options.pop("headers", {})}
        try:
            response = self.http.request(method, self.base_url + path, headers=headers, timeout=timeout, retry=False,
                                         **options)
        except Exception as exc:
            raise EngineUnavailable(NOT_ANSWERING) from exc
        if response.status_code == 409:
            raise EngineNotReady("The music engine isn't loaded.")
        if response.status_code >= 400:
            raise EngineUnavailable(f"The music service refused the request ({response.status_code}).")
        return response

    def _run_path(self, key: str, part: str = "") -> str:
        return f"/runs/{quote(key, safe='')}{part}"

    def health(self) -> EngineHealth:
        return EngineHealth.model_validate(self._call("GET", "/health").json())

    def start(self, run: EngineRun, source: Path | None, *, turn: int) -> RunStatus:
        if source is not None:
            self._call("PUT", self._run_path(run.key, "/source"), content=source.read_bytes(), timeout=_AUDIO_SECONDS,
                       headers={"Content-Type": "application/octet-stream"})
        route = "/analyze" if run.operation == "analyze" else "/generate"
        return RunStatus.model_validate(
            self._call("POST", route, json={"turn": turn, "run": run.model_dump(mode="json")}).json())

    def run(self, key: str) -> RunStatus:
        return RunStatus.model_validate(self._call("GET", self._run_path(key)).json())

    def fetch(self, key: str, to: Path) -> None:
        response = self._call("GET", self._run_path(key, "/audio"), timeout=_AUDIO_SECONDS)
        to.parent.mkdir(parents=True, exist_ok=True)
        to.write_bytes(response.content)

    def collected(self, key: str) -> None:
        self._call("DELETE", self._run_path(key, "/audio"))

    def cancel(self, key: str) -> None:
        self._call("DELETE", self._run_path(key))


engine_factory: Callable[[], MusicEngine] = MusicServiceEngine


def default_engine() -> MusicEngine:
    return engine_factory()


__all__ = ["MusicServiceEngine", "default_engine", "music_service_url"]

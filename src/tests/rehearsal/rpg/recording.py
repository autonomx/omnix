"""Recording for the model gates and the playthrough suite (takes-inspector-pacing-settings.md, 2.2 to 2.4).

Every gate's model calls are recorded, and the records must equal the calls the wrapper counted. ``--prompts DIR``
writes them whole; ``--canaries`` plants a token in every secret of each campaign launched and fails the run when one
reaches a prompt. A canary run measures leaks only: its tokens change the world's text, so its scores are not the
gate's.
"""
from __future__ import annotations

import argparse
import functools
import json
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from app.apps.rpg.foundation.model_calls import ModelBoundary
from app.apps.rpg.foundation.model_records import prompts_written_to, recording_required
from tests.rehearsal.rpg.canaries import Planted, leaks, plant, text_matches

SETTLE_SECONDS = 30.0  # for a held reply or a job still writing when the run ends
_PLANTED: list[Planted] = []


class CanaryLeak(AssertionError):
    """A secret of the world reached a model's prompt."""


@contextmanager
def recorded(*, prompts: str | Path | None = None, case: str = "", canaries: bool = False) -> Iterator[Any]:
    """The enclosed run's model calls recorded, and (``canaries``) scanned whole for the world's secrets."""
    planted = Planted()
    if canaries:
        _PLANTED.append(planted)
    try:
        with (prompts_written_to(prompts, case=case, settle_s=SETTLE_SECONDS) if prompts
              else recording_required(settle_s=SETTLE_SECONDS)) as recording:
            yield recording
    finally:
        if canaries:
            _PLANTED.remove(planted)
    if not canaries:
        return
    found = leaks(recording.records, planted)
    for row in [*(row for row in found if row.expected), *text_matches(recording.records, planted)]:
        print(f"protected text in a prompt: {row}", file=sys.stderr)
    told = [row for row in found if not row.expected]
    if told:
        raise CanaryLeak(f"{len(told)} protected fields reached a prompt: " + "; ".join(map(str, told[:20])))
    if recording.records and not planted.fields:
        raise CanaryLeak("no canary was planted: the run proves nothing")


def plant_campaign(session_id: str) -> None:
    """A launched campaign's secrets marked, inside a canary run; nothing otherwise."""
    if not _PLANTED:
        return
    from app.apps.rpg.session.service import load_session, save_session

    save_session(plant(load_session(session_id), _PLANTED[-1]), compact=False)


def recorded_writer(write: Callable[[Mapping[str, Any]], Any]) -> Callable[[Mapping[str, Any]], Any]:
    """A scripted narrative writer whose payload is recorded as the real writer's request is."""
    from app.apps.rpg.foundation.model_records import describe_messages
    from app.apps.rpg.narration.narrative_provider import _PROMPT_1

    class Scripted:
        provider_name = "scripted"

        def chat_completion(self, messages: Any, **_: Any) -> Any:
            return SimpleNamespace(content=write(self.payload), model="scripted")

    def call(payload: Mapping[str, Any]) -> Any:
        provider = Scripted()
        provider.payload = payload
        describe_messages(_PROMPT_1, payload)
        messages = [{"role": "system", "content": _PROMPT_1.text},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False, sort_keys=True)}]
        return ModelBoundary(provider, counted=False).chat_completion(messages=messages).content

    return call


def add_recording_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--prompts", type=Path, help="write every model call's record, whole, as JSON under this folder")
    parser.add_argument("--canaries", action="store_true",
                        help="mark every secret of the world and fail if one reaches a prompt (a leak run: its scores "
                             "are not the gate's)")


def gate_recorded(main: Callable[..., Any]) -> Callable[..., Any]:
    """A model gate's ``main`` with its calls recorded, as its ``add_recording_options`` ask."""

    @functools.wraps(main)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        argv = args[0] if args and isinstance(args[0], list) else kwargs.get("argv")
        options = argparse.ArgumentParser(add_help=False)
        add_recording_options(options)
        known, _ = options.parse_known_args(argv if argv is not None else sys.argv[1:])
        with recorded(prompts=known.prompts, canaries=known.canaries):
            return main(*args, **kwargs)

    return wrapped


__all__ = ["CanaryLeak", "add_recording_options", "gate_recorded", "plant_campaign", "recorded", "recorded_writer"]

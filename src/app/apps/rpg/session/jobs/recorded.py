"""A job's model calls, recorded with its campaign (takes-inspector-pacing-settings.md, part 2).

``recorded`` wraps a job handler so the prompt inspector ties its calls to the campaign and the revision the job
follows; the record's insert names the turn at that revision.
"""
from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from app.apps.rpg.foundation.model_records import recording_scope

_CAMPAIGN, _REVISION = ("session_id", "campaign_id"), ("revision", "birth_revision")


def recorded(run: Callable[[Any], Any]) -> Callable[[Any], Any]:
    @wraps(run)
    def in_campaign(job: Any) -> Any:
        def named(names: tuple[str, ...]) -> Any:
            return next((value for name in names if (value := getattr(job.input, name, None)) is not None), None)

        with recording_scope(campaign_id=named(_CAMPAIGN), revision=named(_REVISION)):
            return run(job)

    return in_campaign


__all__ = ["recorded"]

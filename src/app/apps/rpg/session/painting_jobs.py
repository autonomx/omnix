"""What a painting a player asked for has come to: the state of its image job, in the few words the pages know
(docs/rpg/design/opening-screen.md, 2.6; docs/rpg/design/looks.md, "A picture of the player's own")."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.genesis.worlds.world_images import job_asset_id

PAINTER = "image:flux_klein"  # the only local model that can follow a drawing (Q-1099)
NONE, WAITING, PAINTING, READY, FAILED = "none", "queued", "painting", "ready", "failed"

NO_REASON = "The picture couldn't be painted."
_REASONS = {
    "image_model_not_downloaded": "The image model isn't downloaded.",
    "image_service_unreachable": "The image service isn't running.",
    "image_generation_disabled": "Image generation is off.",
    "image_memory_short": "There isn't enough free memory for the image model.",
}


def job_state(job_id: str) -> tuple[str, str, str]:
    """A job's state, its picture and why it failed. A cancelled job isn't a failed one: it is as if none was made."""
    from app.jobs import default_job_store

    job = default_job_store().get_job(job_id) if job_id else None
    if job is None:
        return NONE, "", ""
    status = str(getattr(job.status, "value", job.status))
    if status in ("queued", "retrying", "waiting", "paused"):
        return WAITING, "", ""
    if status == "canceled":
        return NONE, "", ""
    asset_id = job_asset_id(job) if status == "completed" else None
    if asset_id:
        return READY, asset_id, ""
    if status in ("completed", "failed", "stale"):
        return FAILED, "", reason_of(job.error)
    return PAINTING, "", ""


def reason_of(error: Any) -> str:
    """What the page may say of a failure: one of a short list, with the numbers the service gave for memory."""
    code, words = str(getattr(error, "code", "") or ""), str(getattr(error, "message", "") or "")
    if code not in _REASONS:
        return NO_REASON
    return _REASONS[code] if not words or words == code else words


def give_up(job_id: str, *, reason: str) -> None:
    """Cancel a job that still waits; one that is being painted finishes, and its picture has nowhere to go."""
    from app.jobs import default_job_store
    from app.jobs.models import CancelJobRequest

    if job_state(job_id)[0] == WAITING:
        default_job_store().request_cancel(job_id, CancelJobRequest(reason=reason))


__all__ = ["FAILED", "NONE", "NO_REASON", "PAINTER", "PAINTING", "READY", "WAITING", "give_up", "job_state", "reason_of"]

"""What the RPG's routes share: reading a request's body and answering a domain error."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError


def request_object(value: object) -> Mapping[str, Any]:
    """The request's body as a JSON object; anything else is refused with 422."""
    if not isinstance(value, Mapping):
        raise HTTPException(
            status_code=422,
            detail={"ok": False, "error": "request_body_must_be_object"},
        )
    return value


def expected_draft(payload: Mapping[str, Any]) -> tuple[int, str]:
    """The draft revision and content hash a change to a world is made against; 422 without both."""
    revision = int(payload.get("expected_draft_revision") or 0)
    content_hash = str(payload.get("expected_content_hash") or "").strip()
    if revision < 1 or not content_hash:
        raise HTTPException(
            status_code=422,
            detail={
                "ok": False,
                "error": "expected_draft_revision_and_content_hash_required",
            },
        )
    return revision, content_hash


def raise_domain_error(exc: Exception) -> None:
    """Answer a service's error: a missing thing is 404, a refused value 409 (a pydantic error too, by its text)."""
    if isinstance(exc, KeyError):
        raise HTTPException(
            status_code=404,
            detail={"ok": False, "error": str(exc).strip("'")},
        ) from exc
    if isinstance(exc, ValueError):
        raise HTTPException(
            status_code=409,
            detail={"ok": False, "error": str(exc)},
        ) from exc
    raise exc


def raise_domain_or_shape_error(exc: Exception) -> None:
    """``raise_domain_error`` for a route whose clients read a wrongly shaped value's own findings, as 422."""
    if isinstance(exc, ValidationError):
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    raise_domain_error(exc)


__all__ = ["expected_draft", "raise_domain_error", "raise_domain_or_shape_error", "request_object"]

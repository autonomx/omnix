"""World Forge's old stories for a world (docs/rpg/design/finds-and-old-stories.md, section 10): a new world's, written
once at the end of World Forge, and the one an author asks for on the play-sections page.

A new world's are kept with it and written into each publication (``forged_old_stories``). An author's proposal is kept
nowhere: they read it, change it and save it with the page, or don't.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l

from .contracts import WorldRevisionDocument
from .forged_old_stories import FORGED_KEY, forged_stories, with_forged
from app.apps.rpg.genesis.worlds.map_atlas_source import atlas_inputs_from_revision
from .old_story_drafting import draft_old_stories
from .old_story_prompts import KINDS, Ask, OldStoryUnavailable
from .play_section_publication import authored_play_sections
from .progression_authoring import TreeWorldNotFound, _inputs, _write_metadata
from .world_play_sections import with_play_sections

STORIES_OF_A_NEW_WORLD = 2
_LOGGER = logging.getLogger(__name__)


def _state(world: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(world.get("metadata")).get(FORGED_KEY))


def _kinds(world: Mapping[str, Any]) -> list[str]:
    """The kinds of story World Forge was asked for in this world already."""
    return [kind for kind in _l(_state(world).get("kinds")) if isinstance(kind, str) and kind in KINDS]


def old_stories_attempted(world: Mapping[str, Any]) -> bool:
    return bool(_state(world))


def old_stories_left(world: Mapping[str, Any]) -> int:
    """How many of a new world's stories are still to be tried."""
    return _left(_state(world))


def _record(world_id: str, change: Callable[[dict[str, Any]], dict[str, Any]], database: Any | None) -> dict[str, Any]:
    """``change`` made to what is kept at the time of writing, so that no step loses what another wrote."""
    kept: dict[str, Any] = {}

    def write(metadata: dict[str, Any]) -> dict[str, Any]:
        kept.update(change(_d(metadata.get(FORGED_KEY))))
        return {**metadata, FORGED_KEY: dict(kept)}

    _write_metadata(world_id, write, database=database)
    return kept


def _left(state: Mapping[str, Any]) -> int:
    left = state.get("left")
    return left if isinstance(left, int) and not isinstance(left, bool) else 0


def mark_old_stories_pending(world_id: str, *, database: Any | None = None) -> bool:
    """World Forge's first step of them: marked, so that the wizard can say so before the (slow) calls. Returns whether
    it was; best effort."""
    try:
        _record(world_id, lambda _: {"left": STORIES_OF_A_NEW_WORLD, "stories": [], "refused": []}, database)
        return True
    except Exception:  # noqa: BLE001 - a world without old stories still launches
        _LOGGER.warning("rpg_world_old_stories_unmarked world=%s", world_id, exc_info=True)
        return False


def make_next_old_story(world_id: str, *, ask: Ask | None = None, database: Any | None = None) -> int:
    """One more old story of a new world, tried once: best effort, and its state says why there is none. Returns how
    many are left to try."""
    made: dict[str, Any] = {}
    error = ""
    try:
        world, document = _inputs(world_id, database)
        revision = WorldRevisionDocument.model_validate(document)
        for forged in forged_stories(world):  # the next one is written knowing of them
            revision = revision.model_copy(update={"canon": with_forged(revision.canon, forged)})
        made = draft_old_stories(revision, world, count=1, overview=_overview(world, document), ask=ask, kinds=_kinds(world))
    except OldStoryUnavailable as exc:
        _LOGGER.info("rpg_world_old_story_skipped world=%s reason=%s", world_id, exc)
        error = str(exc)[:300] or type(exc).__name__
    except Exception as exc:  # noqa: BLE001 - a failed story never fails the world
        _LOGGER.warning("rpg_world_old_story_failed world=%s", world_id, exc_info=True)
        error = type(exc).__name__

    def after(state: dict[str, Any]) -> dict[str, Any]:
        if error:
            return {**state, "left": 0, "error": error}
        return {"left": max(0, _left(state) - 1), "stories": [*_l(state.get("stories")), *made["stories"]],
                "refused": [*_l(state.get("refused")), *made["refused"]],
                "kinds": [*_l(state.get("kinds")), *made["kinds"][len(_kinds(world)):]],
                "route": {key: str(made["route"].get(key) or "") for key in ("provider", "model")}}

    try:
        return _left(_record(world_id, after, database))
    except Exception:  # noqa: BLE001
        _LOGGER.warning("rpg_world_old_story_unrecorded world=%s", world_id, exc_info=True)
        return 0


def propose_old_story(world_id: str, *, ask: Ask | None = None, database: Any | None = None) -> dict[str, Any]:
    """An old story written for a published world and its author's saved draft, for them to change and save:
    ``{"proposal": {"story", "texts", "place_finds"} or None, "refused": why there is none}``."""
    try:
        world, document = _inputs(world_id, database)
    except TreeWorldNotFound as exc:
        raise KeyError(f"world_not_found:{world_id}") from exc
    if not document:
        raise ValueError(f"world_play_sections_need_a_published_revision:{world_id}")
    revision = WorldRevisionDocument.model_validate(document)
    draft = authored_play_sections(world)
    if draft is not None:
        revision = revision.model_copy(update={"canon": with_play_sections(revision.canon, draft)})
    made = draft_old_stories(revision, world, count=1, overview=_overview(world, document), ask=ask, kinds=_kinds(world))
    return {"ok": True, "world_id": world_id, "proposal": next(iter(made["stories"]), None),
            "refused": next((row["why"] for row in made["refused"]), "")}


def _overview(world: Mapping[str, Any], document: Mapping[str, Any]) -> str:
    return atlas_inputs_from_revision(document, genre=str(world.get("genre") or ""))[1].genre


__all__ = ["STORIES_OF_A_NEW_WORLD", "make_next_old_story", "mark_old_stories_pending", "old_stories_attempted",
           "old_stories_left", "propose_old_story"]

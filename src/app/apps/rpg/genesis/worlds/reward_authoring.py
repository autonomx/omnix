"""World Forge saying what a world's quests give (docs/rpg/design/after-hollowmere-plan.md, 5): of a new world's, once
at the end of World Forge, a quest at a time; and of one quest, when its author asks on the play-sections page.

A new world's are kept with it and written into each publication (``forged_rewards``). An author's proposal is kept
nowhere: they read it, change it and save it with the page, or don't.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.genesis.worlds.map_atlas_source import atlas_inputs_from_revision

from .contracts import WorldRevisionDocument
from .forge_call import Ask
from .forged_rewards import FORGED_KEY, forged_rewards, with_rewards
from .play_section_publication import authored_play_sections
from .progression_authoring import TreeWorldNotFound, _inputs, _write_metadata
from .reward_drafting import draft_rewards, quests_to_draft
from .reward_prompts import RewardsUnavailable
from .topic_entries import with_edited_rewards
from .world_play_sections import with_play_sections

_LOGGER = logging.getLogger(__name__)


def _state(world: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(world.get("metadata")).get(FORGED_KEY))


def rewards_attempted(world: Mapping[str, Any]) -> bool:
    return bool(_state(world))


def rewards_left(world: Mapping[str, Any]) -> list[str]:
    """The quests of a new world whose rewards are still to be tried."""
    return _left(_state(world))


def _left(state: Mapping[str, Any]) -> list[str]:
    return [row for row in _l(state.get("left")) if isinstance(row, str) and row]


def _record(world_id: str, change: Callable[[dict[str, Any]], dict[str, Any]], database: Any | None) -> dict[str, Any]:
    """``change`` made to what is kept at the time of writing, so that no step loses what another wrote."""
    kept: dict[str, Any] = {}

    def write(metadata: dict[str, Any]) -> dict[str, Any]:
        kept.update(change(_d(metadata.get(FORGED_KEY))))
        return {**metadata, FORGED_KEY: dict(kept)}

    _write_metadata(world_id, write, database=database)
    return kept


def mark_rewards_pending(world_id: str, *, database: Any | None = None) -> bool:
    """World Forge's first step of them: the quests to be asked of, marked, so that the wizard can say so before the
    (slow) calls. Returns whether there are any; best effort."""
    try:
        world, document = _inputs(world_id, database)
        canon: Mapping[str, Any] = WorldRevisionDocument.model_validate(document).canon
        for drafted in forged_rewards(world):  # what an earlier try made stays
            canon = with_rewards(canon, drafted)
        left = quests_to_draft(canon)
        _record(world_id, lambda state: {"left": left, "quests": _l(state.get("quests")), "refused": []}, database)
        return bool(left)
    except Exception:  # noqa: BLE001 - a world whose rewards are only words still launches
        _LOGGER.warning("rpg_world_rewards_unmarked world=%s", world_id, exc_info=True)
        return False


def make_next_rewards(world_id: str, *, ask: Ask | None = None, database: Any | None = None) -> list[str]:
    """One more quest's rewards of a new world, tried once: best effort, and its state says why there are none. Returns
    the quests left to try."""
    made: dict[str, Any] = {}
    error = quest_id = ""
    try:
        world, document = _inputs(world_id, database)
        if not (left := rewards_left(world)):
            return []
        quest_id = left[0]
        revision = WorldRevisionDocument.model_validate(document)
        for drafted in forged_rewards(world):  # the next is held against a world that has them
            revision = revision.model_copy(update={"canon": with_rewards(revision.canon, drafted)})
        made = draft_rewards(revision, world, quest_id, overview=_overview(world, document), ask=ask)
    except RewardsUnavailable as exc:
        _LOGGER.info("rpg_world_rewards_skipped world=%s reason=%s", world_id, exc)
        error = str(exc)[:300] or type(exc).__name__
    except Exception as exc:  # noqa: BLE001 - a quest's rewards never fail the world
        _LOGGER.warning("rpg_world_rewards_failed world=%s quest=%s", world_id, quest_id, exc_info=True)
        error = type(exc).__name__

    def after(state: dict[str, Any]) -> dict[str, Any]:
        if error:
            return {**state, "left": [], "error": error}
        proposal, route = made["proposal"], {key: str(made["route"].get(key) or "") for key in ("provider", "model")}
        return {"left": [row for row in _left(state) if row != quest_id],
                "quests": [*_l(state.get("quests")), *([proposal] if proposal else [])],
                "refused": [*_l(state.get("refused")), *([{"quest_id": quest_id, "why": made["refused"]}] if made["refused"] else [])],
                "route": route if any(route.values()) else _d(state.get("route"))}

    try:
        return _left(_record(world_id, after, database))
    except Exception:  # noqa: BLE001
        _LOGGER.warning("rpg_world_rewards_unrecorded world=%s", world_id, exc_info=True)
        return []


def propose_rewards(world_id: str, quest_id: str, *, ask: Ask | None = None, database: Any | None = None) -> dict[str, Any]:
    """What one quest of a published world gives, held against its author's saved draft, for them to read, change and
    save: ``{"proposal": {"quest_id", "promises", "sets", "fact_effects"} or None, "refused": what of it could not be}``."""
    try:
        world, document = _inputs(world_id, database)
    except TreeWorldNotFound as exc:
        raise KeyError(f"world_not_found:{world_id}") from exc
    if not document:
        raise ValueError(f"world_play_sections_need_a_published_revision:{world_id}")
    revision = WorldRevisionDocument.model_validate(document)
    canon, draft = _as_edited(world_id, revision.canon, database), authored_play_sections(world)
    if draft is not None:
        canon = with_play_sections(canon, draft)
    revision = revision.model_copy(update={"canon": canon})
    made = draft_rewards(revision, world, quest_id, overview=_overview(world, document), ask=ask)
    proposal = made["proposal"]
    return {"ok": True, "world_id": world_id, "quest_id": quest_id, "refused": made["refused"],
            "proposal": {"sets": [], "fact_effects": [], **proposal} if proposal else None}


def _as_edited(world_id: str, canon: Mapping[str, Any], database: Any | None) -> dict[str, Any]:
    from app.persistence.unit_of_work import unit_of_work
    from app.security.tenant_context import current_tenant

    with unit_of_work(database) as work:
        edited = with_edited_rewards(work, current_tenant(), world_id, canon)
        work.rollback()
    return edited


def _overview(world: Mapping[str, Any], document: Mapping[str, Any]) -> str:
    return atlas_inputs_from_revision(document, genre=str(world.get("genre") or ""))[1].genre


__all__ = ["make_next_rewards", "mark_rewards_pending", "propose_rewards", "rewards_attempted", "rewards_left"]

"""The extras of a published world, made by one press: its maps, growth tree, main story, old stories and what its
quests give.

A world made on the World Forge page is published without them; the New Game wizard's worlds get them from
``forge.wizard_world``. The same makers are called here, in the same order, off the request. Each keeps its own state
in the world's metadata, so what is there is read from the world, and a press goes on from what is missing. What waits
for its author (a draft nobody adopted) is never made over. Without an extra a world plays on what stands in for it.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from threading import Lock
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l
from app.apps.rpg.rules.arc.setup import MAIN_STORY_KEY

from . import main_story_drafting, map_atlas_authoring, old_story_authoring, progression_authoring, reward_authoring
from .forged_old_stories import FORGED_KEY, forged_stories
from .forged_rewards import FORGED_KEY as REWARDS_KEY, forged_rewards, with_rewards
from .launch_repair_service import prepare_opening_scenarios_for_launch
from .lifecycle_service import require_world_writable
from .map_atlas_source import ATLAS_KEY
from .map_interior_authoring import design_model_available
from .play_section_publication import PLAY_SECTIONS_KEY
from .progression_authoring import TREE_KEY, _inputs
from .reward_drafting import quests_to_draft
from .scenery_authoring import request_world_scenery
from .world_adoption import require_adopted_if_shared

MISSING, QUEUED, MAKING, MADE, FAILED, WAITING = "missing", "queued", "making", "made", "failed", "waiting"
EXTRAS = {"maps": "Maps", "progression": "Growth tree", "main_story": "Main story", "old_stories": "Old stories",
          "rewards": "Quest rewards"}
_NO_MODEL = ("no_world_forge_model", "deterministic_route", "provider_unavailable", "model_unavailable")
_LOGGER = logging.getLogger(__name__)
_MAKERS = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rpg-world-extras")
_LOCK = Lock()
# The worlds being worked on in this process: which extras were asked for, and the one being made ("" while it waits).
_RUNNING: dict[tuple[str, str], dict[str, Any]] = {}


class ExtrasRefused(ValueError):
    """Extras that can't start: ``no_model``, or ``world_not_published``."""


def _reason(error: Any) -> str:
    """Why an extra wasn't made, as a word the page can put into a sentence."""
    text = str(error or "")
    return "model_unavailable" if text.startswith(_NO_MODEL) else "not_made"


def _drafted(metadata: Mapping[str, Any], key: str, proposal_key: str, part: str) -> tuple[str, str]:
    """A map atlas or a growth tree: adopted, a draft waiting for its author, failed, or not there."""
    proposal = _d(metadata.get(proposal_key))
    if metadata.get(key):
        return MADE, ""
    if proposal.get(part):
        return WAITING, ""
    return (FAILED, _reason(proposal["error"])) if proposal.get("error") else (MISSING, "")


def _main_story(metadata: Mapping[str, Any]) -> tuple[str, str]:
    state = _d(metadata.get(main_story_drafting.PROPOSAL_KEY))
    if metadata.get(MAIN_STORY_KEY):
        return MADE, ""
    # A story that was made and is gone was taken out by its author: it can be asked for again, and nothing failed.
    return (FAILED, _reason(state.get("error"))) if state.get("made") is False else (MISSING, "")


def _old_stories(world: Mapping[str, Any], canon: Mapping[str, Any]) -> tuple[str, str]:
    state = _d(_d(world.get("metadata")).get(FORGED_KEY))
    if _l(canon.get("old_stories")) or (forged_stories(world) and not old_story_authoring.old_stories_left(world)):
        return MADE, ""
    if state and not old_story_authoring.old_stories_left(world):
        return FAILED, _reason(state.get("error"))
    return MISSING, ""


def _rewards(world: Mapping[str, Any], canon: Mapping[str, Any]) -> tuple[str, str]:
    state = _d(_d(world.get("metadata")).get(REWARDS_KEY))
    for drafted in forged_rewards(world):
        canon = with_rewards(canon, drafted)
    if not quests_to_draft(canon):
        return MADE, ""
    if state and not reward_authoring.rewards_left(world):
        return FAILED, _reason(state.get("error"))
    return MISSING, ""


def _own_quests(metadata: Mapping[str, Any]) -> bool:
    """Whether the world's author has quests of their own on the play-sections page, which says what those lack: what is
    drafted here never goes into them."""
    return _d(_d(metadata.get(PLAY_SECTIONS_KEY)).get("document")).get("quests") is not None


def extras_of(world: Mapping[str, Any], document: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """Where each extra of a world stands (and why one failed), from the world and its newest revision. Pure."""
    metadata = _d(world.get("metadata"))
    return {
        "maps": _drafted(metadata, ATLAS_KEY, map_atlas_authoring.PROPOSAL_KEY, "atlas"),
        "progression": _drafted(metadata, TREE_KEY, progression_authoring.PROPOSAL_KEY, "tree"),
        "main_story": _main_story(metadata),
        "old_stories": _old_stories(world, _d(document.get("canon"))),
        **({} if _own_quests(metadata) else {"rewards": _rewards(world, _d(document.get("canon")))}),
    }


def _workspace() -> str:
    from app.security.tenant_context import current_tenant

    return str(current_tenant().workspace_id)


def _state(world_id: str, world: Mapping[str, Any], document: Mapping[str, Any]) -> dict[str, Any]:
    with _LOCK:
        running = dict(_RUNNING.get((_workspace(), world_id)) or {})
    items = []
    for item_id, (status, reason) in extras_of(world, document).items():
        if item_id == running.get("item"):
            status, reason = MAKING, ""
        elif item_id in running.get("queued", ()):
            status, reason = QUEUED, ""
        items.append({"id": item_id, "label": EXTRAS[item_id], "status": status, "reason": reason})
    return {"ok": True, "world_id": world_id, "published": bool(document), "running": bool(running), "items": items}


def world_extras_state(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """Each extra of a world and where it stands. ``TreeWorldNotFound`` for a world that isn't this workspace's."""
    return _state(world_id, *_inputs(world_id, database))


def start_world_extras(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """Make what a published world hasn't got, off this request. A press while they are being made changes nothing.
    ``ExtrasRefused`` when it can't start; ``ValueError`` for an archived world, or a shared one not adopted yet."""
    from app.persistence.unit_of_work import unit_of_work
    from app.security.tenant_context import current_tenant

    world, document = _inputs(world_id, database)
    if not document:
        raise ExtrasRefused("world_not_published")
    require_adopted_if_shared(world)
    with unit_of_work(database) as work:
        require_world_writable(work, current_tenant(), world_id)
        work.rollback()
    wanted = [item_id for item_id, (status, _) in extras_of(world, document).items() if status in {MISSING, FAILED}]
    if wanted:
        if not design_model_available():
            raise ExtrasRefused("no_model")
        key = (_workspace(), world_id)
        with _LOCK:
            fresh = key not in _RUNNING
            if fresh:
                _RUNNING[key] = {"item": "", "queued": tuple(wanted)}
        if fresh:
            try:
                _MAKERS.submit(copy_context().run, _make, key, world_id, tuple(wanted), database)
            except RuntimeError:  # the process is shutting down
                with _LOCK:
                    _RUNNING.pop(key, None)
                raise
    return _state(world_id, world, document)


def _make(key: tuple[str, str], world_id: str, wanted: tuple[str, ...], database: Any | None) -> None:
    """The makers, one after another. Each is best effort and keeps why it made nothing, so one never stops the next."""
    try:
        for index, item_id in enumerate(wanted):
            with _LOCK:
                _RUNNING[key] = {"item": item_id, "queued": wanted[index + 1:]}
            _make_one(item_id, world_id, database)
        _refresh_openings(world_id, database)
    except Exception:  # noqa: BLE001 - nobody waits for this thread: what was made stays, and the rest can be asked for
        _LOGGER.warning("rpg_world_extras_stopped world=%s", world_id, exc_info=True)
    finally:
        with _LOCK:
            _RUNNING.pop(key, None)


def _make_one(item_id: str, world_id: str, database: Any | None) -> None:
    if item_id == "maps":
        map_atlas_authoring.make_world_atlas(world_id, database=database)
        request_world_scenery(world_id, database=database)
    elif item_id == "progression":
        progression_authoring.make_world_tree(world_id, database=database)
    elif item_id == "main_story":
        main_story_drafting.make_world_main_story(world_id, database=database)
    elif item_id == "rewards":
        world, _ = _inputs(world_id, database)
        if reward_authoring.rewards_left(world) or reward_authoring.mark_rewards_pending(world_id, database=database):
            while reward_authoring.make_next_rewards(world_id, database=database):
                pass
    else:
        world, _ = _inputs(world_id, database)
        left = old_story_authoring.old_stories_left(world)
        if not left and old_story_authoring.mark_old_stories_pending(world_id, database=database):
            left = old_story_authoring.STORIES_OF_A_NEW_WORLD
        for _ in range(left):  # one is written, read by somebody who isn't told it, and judged at a time
            if not old_story_authoring.make_next_old_story(world_id, database=database):
                break


def _refresh_openings(world_id: str, database: Any | None) -> None:
    """The openings on a revision that has the old stories: the launch repair writes one when what a publication would
    hold has changed. Only for a world whose newest run is published (or a bundle's): for any other the preparation
    would start or wait on a generation, and the next publication has the stories."""
    from app.persistence.unit_of_work import unit_of_work
    from app.security.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id) or {}
        runs = work.world_library.list_generation_runs(context, world_id=world_id, limit=1)
        work.rollback()
    if str(world.get("source_mode") or "") == "imported" or (runs and str(runs[0].get("status") or "") == "ready"):
        prepare_opening_scenarios_for_launch(world_id, database=database)


__all__ = ["EXTRAS", "ExtrasRefused", "extras_of", "start_world_extras", "world_extras_state"]

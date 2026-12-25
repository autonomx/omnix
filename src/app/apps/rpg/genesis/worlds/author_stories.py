"""A world author's own stories (docs/rpg/design/director-quests.md, An author's story in a campaign; Q-35, Q-36).

An author writes a brief on World Forge's Stories page; the director's writer makes a draft of it
(``session/director_drafts.py``), checked against a new campaign of the world's latest revision (``trial_document``).
Accepted, it is saved in the world's metadata under ``director_stories``, a key only these functions write: never in
the canon, so no lore, prompt, Hermes view or player view reads its truth, endings or later chapters. The world's
bundle carries its metadata, so a story travels with the world and in the community catalog (Q-36); a world's made
people do not (Q-27).

A campaign created from the world folds its stories at creation (``fold_author_stories``), before its first save, as
a world's opening quests are made then (Q-35): each is checked against that campaign, its people, places and things
invented with the campaign's ids, and held until its giver is with the hero; one refused there is left out of that
campaign. Campaigns already running do not get it. Its reward is set when it is offered, at the hero's level then.
"""
from __future__ import annotations

import copy
import logging
from collections.abc import Callable, Mapping
from types import SimpleNamespace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.genesis.worlds.lifecycle_service import require_world_writable
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics
from app.apps.rpg.rules.quest import director as _director

_LOGGER = logging.getLogger(__name__)
STORIES_KEY = "director_stories"  # world metadata: the author's saved stories (reserved: only these routes write it)
MAX_STORIES = 24
# The text an author may edit in a preview (a name stays: ids are made from names); structure changes only by
# regenerating.
EDITABLE = frozenset({"title", "premise", "stakes", "summary", "label", "told", "description", "rumour", "text"})


class WorldNotFound(KeyError):
    pass


def _metadata(world: Mapping[str, Any]) -> dict[str, Any]:
    return dict(_d(world.get("metadata")))


def stories_of(world: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The author's saved stories, in the order they were saved."""
    return [_d(row) for row in _l(_metadata(world).get(STORIES_KEY)) if _s(_d(row).get("key"))][:MAX_STORIES]


def world_and_revision(world_id: str, database: Any | None) -> tuple[dict[str, Any], dict[str, Any]]:
    from app.persistence.unit_of_work import unit_of_work
    from app.security.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        row = work.world_scenarios.latest_world_revision(context, world_id) if world else None
        work.rollback()
    if world is None:
        raise WorldNotFound(world_id)
    return dict(world), _d(_d(row).get("document"))


def trial_document_of(revision: Mapping[str, Any], *, starting_location_id: str = "") -> dict[str, Any]:
    """A new campaign of the revision, as far as a story's check reads one: the world's people, places, things and
    creatures, a hero of level 1, no quests and no facts."""
    from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model

    source = SimpleNamespace(canon=_d(revision.get("canon")), topology=_d(revision.get("topology")),
                             entity_manifest=_d(revision.get("entity_manifest")))
    scenario = SimpleNamespace(starting_location_id=starting_location_id)
    return {"manifest": {"id": "trial", "session_id": "trial"},
            "simulation_state": {"world_model": session_world_model(source, scenario),
                                 "campaign_mechanics": {"creatures": bestiary_mechanics(source)},
                                 "player_state": {"level": 1}, "quest_state": {"quests": []}, "world_facts": {},
                                 "environment": {"absolute_minutes": 0}}}


def trial_document(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    _, revision = world_and_revision(world_id, database)
    if not revision:
        raise WorldNotFound(f"{world_id}: no published revision")
    return trial_document_of(revision)


def _draft_of(story: Mapping[str, Any]) -> dict[str, Any]:
    return {"draft_id": _s(story.get("key")), "director": "author", "brief": _s(story.get("brief")),
            "options": _d(story.get("options")), "secret": _d(_d(story.get("options")).get("secret")),
            "package": _d(story.get("package")), "points": _l(story.get("points"))}


def check_story(document: Mapping[str, Any], story: Mapping[str, Any]) -> _director.Checked:
    return _director.check_director(document, _draft_of(story))


def _write_metadata(world_id: str, change: Callable[[dict[str, Any]], dict[str, Any]], *, database: Any | None) -> None:
    from app.persistence.unit_of_work import unit_of_work
    from app.security.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work(database) as work:
        try:
            world = require_world_writable(work, context, world_id)
        except KeyError as exc:
            raise WorldNotFound(world_id) from exc
        work.world_scenarios.replace_world_metadata(context, world_id, change(_metadata(world)))
        work.commit()


def edited(package: Mapping[str, Any], edits: list[Mapping[str, Any]]) -> dict[str, Any]:
    """The package with an author's text edits (each a ``path`` of keys and indexes to a text field, and its
    ``text``); an edit to anything but text raises ``ValueError``."""
    result = copy.deepcopy(dict(package))
    for edit in edits[:200]:
        path, text = _l(_d(edit).get("path")), _s(_d(edit).get("text")).strip()
        if not path or not isinstance(path[-1], str) or path[-1] not in EDITABLE or not text:
            raise ValueError("director_edit_not_text")
        node: Any = result
        for step in path[:-1]:
            if isinstance(node, dict) and isinstance(step, str) and step in node:
                node = node[step]
            elif isinstance(node, list) and isinstance(step, int) and 0 <= step < len(node):
                node = node[step]
            else:
                raise ValueError("director_edit_path_invalid")
        if not isinstance(node, dict) or not isinstance(node.get(path[-1]), str):
            raise ValueError("director_edit_path_invalid")
        node[path[-1]] = text[:600]
    return result


def save_story(world_id: str, row: Mapping[str, Any], *, database: Any | None = None) -> dict[str, Any]:
    """An author's accepted draft saved into the world, checked against a new campaign of its latest revision first,
    so a refusal is the author's to fix. Saving it again replaces it."""
    world, revision = world_and_revision(world_id, database)
    story = {"key": _s(row.get("draft_id")), "brief": _s(row.get("brief")), "options": _d(row.get("options")),
             "package": _d(row.get("package")), "points": _l(_d(row.get("report")).get("points")),
             "title": _s(_d(row.get("package")).get("title"))}
    checked = check_story(trial_document_of(revision), story)  # Refused propagates: the author's to fix

    def change(metadata: dict[str, Any]) -> dict[str, Any]:  # on the row as locked, so two saves keep both
        kept = [other for other in stories_of({"metadata": metadata}) if other["key"] != story["key"]]
        if len(kept) >= MAX_STORIES:
            raise ValueError(f"director_stories_full:{MAX_STORIES}")
        return {**metadata, STORIES_KEY: [*kept, story]}

    _write_metadata(world_id, change, database=database)
    return {"key": story["key"], "title": story["title"], "placed": checked.placed}


def remove_story(world_id: str, key: str, *, database: Any | None = None) -> bool:
    removed: list[bool] = []

    def change(metadata: dict[str, Any]) -> dict[str, Any]:  # on the row as locked
        held = stories_of({"metadata": metadata})
        kept = [story for story in held if story["key"] != key]
        removed.append(len(kept) < len(held))
        return {**metadata, STORIES_KEY: kept}

    _write_metadata(world_id, change, database=database)
    return bool(removed and removed[0])


def story_fits(trial: Mapping[str, Any], story: Mapping[str, Any]) -> str:
    """Why a saved story no longer fits the world's latest revision (``trial``, its ``trial_document_of``; "" when it
    does): checked when the Stories page is read, so a later edit to the world (a giver deleted, a place renamed) is
    the author's to see and fix."""
    try:
        check_story(trial, story)
    except _director.Refused as exc:
        return exc.reason
    return ""


def fold_author_stories(session: dict[str, Any], world: Mapping[str, Any]) -> dict[str, Any]:
    """A new campaign's author stories, folded at its creation (Q-35): each checked against the campaign and reduced
    into it, held until its giver is with the hero; one that does not fit this campaign is left out of it."""
    for story in stories_of(world):
        try:
            checked = check_story(session, story)
            session, _ = reduce(session, checked.changes)
        except (_director.Refused, ChangeRejected) as exc:
            _LOGGER.info("rpg_author_story_left_out story=%s reason=%s", story.get("key"), exc)
    return session


__all__ = ["EDITABLE", "MAX_STORIES", "STORIES_KEY", "WorldNotFound", "check_story", "edited", "fold_author_stories",
           "remove_story", "save_story", "stories_of", "story_fits", "trial_document", "trial_document_of",
           "world_and_revision"]

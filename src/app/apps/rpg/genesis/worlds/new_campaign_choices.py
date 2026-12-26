"""What *New campaign* asks (docs/rpg/design/opening-screen.md, 1.4): which world, where it begins, and who the hero is.

Looking changes nothing: the starter world is read from its bundle, installed or not, and stands first in the list. A
campaign of any world's opening can start with one of the opening's ready-made heroes (``launch_opening``).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from types import SimpleNamespace
from typing import Any

from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant

from .builtin_worlds import STARTER, ensure_builtin_world, installed_world_id, launch_option, world_source
from app.apps.rpg.genesis.worlds.published_places import location_label
from .ready_heroes import shown_heroes
from .world_adoption import require_adopted_if_shared, shared_world_state
from .world_scenery import covers_with_scenery
from app.apps.rpg.rules.places.scenery import plain_scene
from app.apps.rpg.rules.places.scenery_pieces import pieces_for
from app.apps.rpg.world.map_atlas import art_style_of_genre

_WORLDS_SHOWN = 200
_LINE_LENGTH = 160
# The starter world as it is installed, whichever content it had then: its id is the bundle's name and twelve digits.
_STARTER_ID = re.compile(rf"world:{re.escape(STARTER.bundle)}-[0-9a-f]{{12}}")


class OpeningNotFound(KeyError):
    """The world or the opening isn't there to begin in."""


def world_choices(*, database: Any | None = None) -> list[dict[str, Any]]:
    """The worlds a campaign can begin in, the starter world first, then those last worked on. ``state``: ``ready``,
    ``adopt`` (made in another Omnix, not yet looked through here) or ``prepare`` (no opening is published)."""
    context = current_tenant()
    with unit_of_work(database) as work:
        rows = work.world_scenarios.list_worlds(context, limit=_WORLDS_SHOWN)
        published = {str(row["world_id"]) for row in work.world_library.iter_scenarios(context)
                     if row.get("status") == "published"}
        work.rollback()
    choices = [_world(installed_world_id(STARTER), world_source(STARTER)["world"], "ready")]
    for row in rows:
        world_id = str(row["id"])
        if row.get("status") == "archived" or _STARTER_ID.fullmatch(world_id):
            continue
        choices.append(_world(world_id, row, _state(row, world_id in published)))
    return covers_with_scenery(choices, database=database)


def opening_choices(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """A world's published openings with their ready-made heroes, the recommended one first and one already under way
    last. ``OpeningNotFound`` when there is no such world."""
    if world_id == installed_world_id(STARTER):
        source = world_source(STARTER)
        world, documents = source["world"], source["scenarios"]
        return _openings(_world(world_id, world, "ready"), world, [
            ({"id": row["scenario_id"], **row}, row, _place(source["revision"], row)) for row in documents])
    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        if world is None or world.get("status") == "archived":
            raise OpeningNotFound(world_id)
        scenarios = sorted((row for row in work.world_library.iter_scenarios(context, world_id=world_id)
                            if row.get("status") == "published"), key=lambda row: (row["created_at"], str(row["id"])))
        stored: dict[int, Mapping[str, Any]] = {}
        found = []
        for row in scenarios:
            document = _launchable(work, context, world_id, str(row["id"]))
            if document is None:
                continue
            revision = int(document["world_revision"])
            if revision not in stored:
                stored[revision] = dict((work.world_scenarios.get_world_revision(context, world_id, revision) or {})
                                        .get("document") or {})
            found.append((row, document, _place(stored[revision], document)))
        work.rollback()
    shown = covers_with_scenery([_world(world_id, world, _state(world, bool(found)))], database=database)[0]
    return _openings(shown, world, found)


def ready_opening(world_id: str, scenario_id: str, *, database: Any | None = None) -> str:
    """The id of the opening's scenario in this workspace, its world there to begin a campaign in. The starter world is
    installed the first time it is needed; its openings are named by the bundle until then, and get ids of their own
    here (as every imported world's), so one is found by its title."""
    context = current_tenant()
    if world_id == installed_world_id(STARTER):
        title = next((row["title"] for row in world_source(STARTER)["scenarios"] if row["scenario_id"] == scenario_id), None)
        if title is None:
            raise OpeningNotFound(scenario_id)
        ensure_builtin_world(STARTER, database=database)
    else:
        title = None
        with unit_of_work(database) as work:
            world = work.world_scenarios.get_world(context, world_id)
            work.rollback()
        if world is None:
            raise OpeningNotFound(world_id)
        require_adopted_if_shared(world)
    with unit_of_work(database) as work:
        found = next((str(row["id"]) for row in work.world_library.iter_scenarios(context, world_id=world_id)
                      if (row["title"] == title if title else str(row["id"]) == scenario_id)), None)
        work.rollback()
    if found is None:
        raise OpeningNotFound(scenario_id)
    return found


def launch_opening(world_id: str, scenario_id: str, hero_id: str, *, sessions: Any, session_id: str,
                   gameplay: Mapping[str, Any] | None = None, features: Mapping[str, Any] | None = None,
                   choices: Mapping[str, Any] | None = None, database: Any | None = None) -> dict[str, Any]:
    """The opening of that world begun by one of its ready-made heroes, as the campaign ``session_id``."""
    scenario_id = ready_opening(world_id, scenario_id, database=database)
    with unit_of_work(database) as work:
        document = _launchable(work, current_tenant(), world_id, scenario_id)
        work.rollback()
    if document is None:
        raise OpeningNotFound(scenario_id)
    return launch_option(document, hero_id, sessions=sessions, database=database, session_id=session_id,
                         gameplay=gameplay, features=features, choices=choices)


def _launchable(work: Any, context: Any, world_id: str, scenario_id: str) -> dict[str, Any] | None:
    """The opening's newest revision, if the world's release under it is certified for a launch."""
    revisions = work.world_library.list_scenario_revisions(context, scenario_id)
    if not revisions:
        return None
    document = dict(revisions[0]["document"])
    release = work.world_scenarios.get_world_release(
        context, world_id, int(document["world_revision"]), int(document.get("compatible_release") or 0))
    certified = dict((release or {}).get("document") or {}).get("certification") or {}
    return document if certified.get("launch_ready") else None


def _state(world: Mapping[str, Any], has_openings: bool) -> str:
    shared = shared_world_state(world)
    if shared["shared"] and not shared["adopted"]:
        return "adopt"
    return "ready" if has_openings else "prepare"


def _world(world_id: str, world: Mapping[str, Any], state: str) -> dict[str, Any]:
    style = art_style_of_genre(str(world.get("genre") or ""))
    metadata = dict(world.get("metadata") or {})
    scene = {**plain_scene(style).as_row(), **dict(metadata.get("cover") or {})}
    return {"id": world_id, "title": str(world.get("title") or ""), "line": _line(str(world.get("description") or "")),
            "genre": str(world.get("genre") or ""), "style": style, "state": state,
            "scene": scene, "scenery": pieces_for(metadata.get("scenery"), scene["ground"]),
            "picture": str(metadata.get("cover_image_asset_id") or "")}


def _line(description: str) -> str:
    """The description's first sentence, cut at a word when it is a long one."""
    first = re.split(r"(?<=[.!?])\s", " ".join(description.split()), maxsplit=1)[0]
    if len(first) <= _LINE_LENGTH:
        return first
    return first[:_LINE_LENGTH].rsplit(" ", 1)[0].rstrip(",;:—–-") + "…"


def _place(revision: Mapping[str, Any], scenario: Mapping[str, Any]) -> str:
    """The name of the place an opening begins at, as the campaign will call it."""
    world = SimpleNamespace(**{part: revision.get(part) for part in ("canon", "topology", "entity_manifest")})
    return location_label(world, str(scenario.get("starting_location_id") or ""))


def _openings(world: dict[str, Any], row: Mapping[str, Any],
              found: Iterable[tuple[Mapping[str, Any], Mapping[str, Any], str]]) -> dict[str, Any]:
    """The answer for a world: each opening from its row (title, description), its revision and its place's name."""
    default = str(dict(row.get("metadata") or {}).get("default_scenario_id") or "")
    openings = []
    for scenario, document, place in found:
        resources = dict(document.get("starting_resources") or {})
        level = resources.get("level") or dict(resources.get("stats") or {}).get("level") or 1
        metadata = dict(scenario.get("metadata") or {})
        openings.append({
            "id": str(scenario["id"]), "title": str(scenario.get("title") or ""),
            "description": str(scenario.get("description") or ""),
            "place": place, "level": int(level),
            "recommended": metadata.get("recommended") == "new campaign",
            "under_way": bool(metadata.get("preset_id")),
            # Only heroes written to be chosen: an option without a sentence is a note to the author.
            "heroes": shown_heroes(row, [option for option in document.get("protagonist_options") or ()
                                         if option.get("sentence")])})
    if openings and not any(opening["recommended"] for opening in openings):
        next((opening for opening in openings if opening["id"] == default), openings[0])["recommended"] = True
    openings.sort(key=lambda opening: (not opening["recommended"], opening["under_way"]))
    return {"world": world, "openings": openings}


__all__ = ["OpeningNotFound", "launch_opening", "opening_choices", "ready_opening", "world_choices"]

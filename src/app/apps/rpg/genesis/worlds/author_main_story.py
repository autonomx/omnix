"""A world author's main story (docs/rpg/design/main-story.md, "What the world's author writes"; Q-91, Q-99).

World Forge's Stories page writes one main story for a world: its title, premise and question, the force behind it
(one of the world's factions, people or pressures), the opening quests that play as its prologue, the epic facts its
finale may set (each one the world's fact effects answer) and an optional tone. It is checked against the world's
latest revision (``rules/arc/setup.checked_main_story``) and saved in the world's metadata under ``main_story``, a
key only these functions write. The bundle carries the world's metadata, so the arc travels with the world. A
campaign created from the world checks it again against the release it launches from, and begins its main thread
with it (``published_launch``); campaigns already running do not get it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.arc.setup import MAIN_STORY_KEY, ArcRefused, canon_id, checked_main_story

from .author_stories import WorldNotFound, _metadata, _write_metadata, world_and_revision
from .hidden_checks import waits_for_a_story
from .lore_sections import lore_rows
from .ward_checks import stops_in

_FORCE_FAMILIES = (("factions", "group"), ("groups", "group"), ("characters", "person"), ("npcs", "person"),
                   ("people", "person"), ("pressures", "pressure"))


def story_canon(canon: Mapping[str, Any], revision: Any = None) -> dict[str, Any]:
    """The canon a main story is checked against: a world written as lore keeps its groups, people and quests in its
    lore, so they are read as authored, else from it (``lore_rows``). The quests that can't open a
    story are named too (``stopped``): those that wait for an old one and, with the revision it is published in, those a
    ward stops."""
    return {**canon, **{family: lore_rows(canon, family) for family in ("groups", "characters", "quests")},
            "stopped": {**(stops_in(revision) if revision is not None else {}), **waits_for_a_story(canon)}}


def _choices(canon: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What the form offers: the world's possible forces, its quests, and the facts its fact effects answer."""
    forces = [{"id": canon_id(row), "name": _s(_d(row).get("name")) or _s(_d(row).get("title")) or canon_id(row),
               "kind": kind}
              for family, kind in _FORCE_FAMILIES for row in _l(canon.get(family)) if canon_id(row)]
    quests = [{"id": _s(_d(row).get("id")),
               "title": _s(_d(row).get("title")) or _s(_d(row).get("name")) or _s(_d(row).get("id"))}
              for row in _l(canon.get("quests")) if _s(_d(row).get("id"))]
    facts = sorted({_s(key) for row in _l(canon.get("fact_effects")) for key in _d(_d(row).get("when")) if _s(key)})
    return {"forces": forces, "quests": quests, "facts": [{"id": fact} for fact in facts]}


def main_story_page(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """The world's main story as saved, whether it still fits the latest revision, and what the form may name."""
    world, revision = world_and_revision(world_id, database)
    saved = _d(_metadata(world).get(MAIN_STORY_KEY))
    canon = story_canon(_d(revision.get("canon")), revision)
    problem = ""
    if saved and revision:
        try:
            checked_main_story(saved, canon)
        except ArcRefused as exc:
            problem = str(exc)
    elif saved:
        problem = "the world is not published"
    return {"world_id": world_id, "published": bool(revision), "main_story": saved or None, "problem": problem,
            "choices": _choices(canon) if revision else {"forces": [], "quests": [], "facts": []}}


def save_main_story(world_id: str, raw: Mapping[str, Any], *, database: Any | None = None) -> dict[str, Any]:
    """The author's main story, checked against the world's latest revision and saved (``ValueError`` why not)."""
    world, revision = world_and_revision(world_id, database)
    if not revision:
        raise ValueError("world_not_published")
    if "openings" not in raw:  # the form edits the default opening; each opening's own (Q-144) stays as saved
        raw = {**raw, "openings": _d(_d(_metadata(world).get(MAIN_STORY_KEY)).get("openings"))}
    try:
        story = checked_main_story(raw, story_canon(_d(revision.get("canon")), revision))
    except ArcRefused as exc:
        raise ValueError(f"main_story_refused:{exc}") from exc
    _write_metadata(world_id, lambda metadata: {**metadata, MAIN_STORY_KEY: story}, database=database)
    return story


def remove_main_story(world_id: str, *, database: Any | None = None) -> bool:
    removed = False

    def change(metadata: dict[str, Any]) -> dict[str, Any]:  # on the row as locked
        nonlocal removed
        removed = MAIN_STORY_KEY in metadata
        return {key: value for key, value in metadata.items() if key != MAIN_STORY_KEY}

    _write_metadata(world_id, change, database=database)
    return removed


__all__ = ["WorldNotFound", "main_story_page", "remove_main_story", "save_main_story", "story_canon"]

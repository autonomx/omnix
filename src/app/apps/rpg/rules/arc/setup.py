"""A campaign's main story at its creation (docs/rpg/design/main-story.md, 1; Q-91, Q-96, Q-101, Q-118). Pure.

A world may carry one main story in its metadata (``main_story``: title, premise, question, force, opening quests,
epic facts, tone); the create-campaign wizard may carry the player's premise, which replaces it (Q-96). Either begins
the campaign's main thread before its first save: the author's with its throughline (act 1 is asked for when the
prologue ends), the premise's ``forming`` (its first call writes the throughline and act 1). While a main thread
runs, the opening's own story seeds do not undo the small start (Q-118): only the intro quests, the arc's opening
quests and the seed the player picked enter the log; a seed with no giver waits on the thread (``withheld``) and is
offered after act 1 ends, the first turn the hero is at one of its places.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ArcJobWanted, ArcStarted, QuestOffered, StateChange

MAIN_STORY_KEY = "main_story"  # world metadata: the author's main story (reserved: only its routes write it)
PREMISE_MOST = 1000
OPENINGS_MOST = 12  # a world's openings with their own way into the main story
MAIN_THREAD = "main-1"


class ArcRefused(ValueError):
    """Why an author's main story does not fit."""


def canon_id(row: Any) -> str:
    """A canon row's id: a pressure's is its ``pressure_id``."""
    return _s(_d(row).get("id")) or _s(_d(row).get("pressure_id"))


def checked_main_story(raw: Mapping[str, Any], canon: Mapping[str, Any]) -> dict[str, Any]:
    """An author's main story, checked against the world's canon (World Forge's Stories page; publication checks
    every id): the title, premise and question; the force, one of the world's factions, people or pressures; the
    opening quests (and, by opening, its own: ``openings``, Q-144) and epic facts the world has; an optional tone."""
    def text(key: str, most: int) -> str:
        return _s(raw.get(key)).strip()[:most]

    title, premise, question = text("title", 120), text("premise", 600), text("question", 300)
    if not title or not premise or not question:
        raise ArcRefused("a main story has a title, a premise and a question")
    ids = {canon_id(row): family for family in ("factions", "groups", "characters", "npcs", "people", "pressures")
           for row in _l(canon.get(family)) if canon_id(row)}
    force = _d(raw.get("force"))
    force_id = _s(force.get("id"))
    if force_id not in ids:
        raise ArcRefused(f"the force {force_id!r} is none of the world's factions, people or pressures")
    quests = {_s(_d(row).get("id")) for row in _l(canon.get("quests"))}
    # The quests a ward stops, where the world has any (powers.md, 10): a player may never have the power that opens it.
    stopped = _d(canon.get("stopped"))
    opening = [_s(quest) for quest in _l(raw.get("opening")) if _s(quest)]
    if any(quest not in quests for quest in opening):
        raise ArcRefused("an opening quest is none of the world's quests")
    if held := next((quest for quest in opening if quest in stopped), ""):
        raise ArcRefused(f"the opening quest {held!r} cannot be done: {_s(stopped[held])}, and there is no other way to it")
    # Each of the world's openings may have its own way in, at its own place (Q-144): its scenario's id, then quests.
    # World Forge's form does not edit them, so a quest the world no longer has is dropped, not refused: a stale one
    # never blocks the form's save or the story at launch, and an opening left with none starts on ``opening``.
    stored = _d(raw.get("openings"))
    kept = {key: own for key in sorted(_s(key) for key in stored if _s(key))
            if (own := [_s(quest) for quest in _l(stored.get(key)) if _s(quest) in quests and _s(quest) not in stopped])}
    openings = dict(list(kept.items())[:OPENINGS_MOST])
    facts = {_s(key) for row in _l(canon.get("fact_effects")) for key in _d(_d(row).get("when"))}
    epic = [_s(fact) for fact in _l(raw.get("epic_facts")) if _s(fact)]
    if any(fact not in facts for fact in epic):
        raise ArcRefused("an epic fact is one the world's fact effects answer")
    return {"title": title, "premise": premise, "question": question,
            "force": {"id": force_id, "kind": {"factions": "group", "groups": "group", "characters": "person",
                                                "npcs": "person", "people": "person",
                                                "pressures": "pressure"}[ids[force_id]],
                      "aims": _s(force.get("aims"))[:300], "hidden_aims": _s(force.get("hidden_aims"))[:300]},
            "opening": opening, **({"openings": openings} if openings else {}), "epic_facts": epic,
            **({"tone": text("tone", 200)} if text("tone", 200) else {})}


def for_opening(main_story: Mapping[str, Any], scenario_id: str, world_segment: str = "") -> dict[str, Any]:
    """A checked main story as one opening begins it (Q-144): that opening's own first quests, where the story names
    them, in place of its default ``opening``. A scenario is named by its id. A bundle's import rewrites the keys with
    its scenarios' ids; a scenario made from a lore opening (``launch_repair_service._opening_scenario_id``) is
    ``scenario:<opening>``, qualified by its own world as ``scenario:<world_segment>:<opening>`` when another world
    holds that id, and only that form, qualified by the launching world's own segment, also matches its unqualified
    key: an authored scenario that merely shares an opening's slug never does."""
    openings = _d(main_story.get("openings"))
    parts = scenario_id.split(":")
    qualified = len(parts) == 3 and parts[0] == "scenario" and bool(world_segment) and parts[1] == world_segment
    own = _l(openings.get(scenario_id)) or (_l(openings.get(f"scenario:{parts[2]}")) if qualified else [])
    return {**main_story, "opening": [_s(quest) for quest in own if _s(quest)]} if own else dict(main_story)


def clean_premise(value: Any) -> str:
    """The player's premise, as untrusted text: trimmed to its limit (Q-96)."""
    return " ".join(_s(value).split())[:PREMISE_MOST]


def begin_main_story(simulation: Mapping[str, Any], *, main_story: Mapping[str, Any] | None, premise: str,
                     withheld: Sequence[str] = (), revision: int = 0) -> list[StateChange]:
    """The changes that begin a new campaign's main thread, or none (no arc, no premise)."""
    from app.apps.rpg.rules.routines import START_MINUTE, clock

    # A new campaign's clock is set by its first world tick; until then it stands at the start (9:00 on day one).
    now = clock(simulation) if _d(simulation.get("environment")).get("absolute_minutes") is not None else START_MINUTE
    epic = [_s(fact) for fact in _l(_d(main_story).get("epic_facts")) if _s(fact)]
    common = {"main": True, "started_minute": now, **({"withheld": list(withheld)} if withheld else {})}
    if premise:  # the premise replaces the author's arc (Q-96); its opening quests stay ordinary world quests
        return [ArcStarted(thread_id=MAIN_THREAD, source="premise",
                           thread={**common, "status": "forming", "premise_given": premise[:PREMISE_MOST],
                                   "throughline": {}, "epic_facts": epic}),
                ArcJobWanted(thread_id=MAIN_THREAD, job="start", act=1, revision=revision, minute=now)]
    if not main_story:
        return []
    force = dict(_d(main_story.get("force")))
    from app.apps.rpg.foundation.state.arc_book import force_name

    force["name"] = force_name(simulation, _s(force.get("id"))) or _s(force.get("name"))
    throughline = {key: main_story[key] for key in ("title", "premise", "question", "tone") if main_story.get(key)}
    throughline.update(force=force, epic_facts=epic)
    opening = [_s(quest) for quest in _l(main_story.get("opening")) if _s(quest)]
    changes: list[StateChange] = [ArcStarted(thread_id=MAIN_THREAD, source="author",
                                             thread={**common, "throughline": throughline, "opening": opening})]
    if not opening:  # no prologue: act 1 is asked for at once
        changes.append(ArcJobWanted(thread_id=MAIN_THREAD, job="act", act=1, revision=revision, minute=now))
    return changes


def withheld_offers(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A seed held back with no giver (Q-118), offered once: from the turn after the main thread's act 1 ended (or
    the thread itself did, as when the player lets it go), the first turn the hero is at one of its places."""
    from app.apps.rpg.foundation.state.arc_book import threads
    from app.apps.rpg.rules.finds import quests_waiting
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    world = _d(_sections.world_model_of(simulation))
    logged = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    logged |= quests_waiting(simulation)  # an old story opens these, whatever becomes of the main one
    changes: list[StateChange] = []
    lines: list[str] = []
    for row in threads(simulation):
        if row.get("main") is not True or not _l(row.get("withheld")):
            continue
        ended = _s(row.get("status")) not in {"forming", "running", "stalled", "dormant"}
        if not ended and not any(_s(_d(entry).get("kind")) == "act" for entry in _l(row.get("record"))):
            continue  # act 1 has not ended yet (a main story let go, or ended, holds nothing back)
        for quest_id in map(_s, _l(row.get("withheld"))):
            quest = _d(_d(world.get("quests")).get(quest_id))
            if quest_id in logged or not quest or here not in {_s(place) for place in _l(quest.get("locations"))}:
                continue
            changes.append(QuestOffered(quest_id=quest_id, npc_id="world", quest={**quest, "status": "available"}))
            lines.append(f"A new quest is open to you: {_s(quest.get('title')) or quest_id}.")
    return changes, lines


__all__ = ["ArcRefused", "MAIN_STORY_KEY", "MAIN_THREAD", "OPENINGS_MOST", "PREMISE_MOST", "begin_main_story", "canon_id",
           "checked_main_story", "clean_premise", "for_opening", "withheld_offers"]

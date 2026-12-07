"""Leads: where a game master's story starts (docs/rpg/design/dynamic-quests.md, 1). Pure.

A lead comes only from what the rules already decided, never from anyone's wording: the hero **pledged** help on one
of the speaker's topics the reading named (a goal of theirs, or something they know), or the dialogue plan shared a
piece of knowledge its author (or an earlier story) marked as a **hook**. The turn that makes it records it
(``LeadNoted``); a story job is queued for it after that turn commits. At most one lead a turn, a pledge before a
reveal, and none at all while another is pending, in a fight, to someone protected (a companion, or someone a quest
the hero took up needs: a quest still on offer protects no one here) or hidden, on a topic an open
quest already has, when the plan offered one of the world's quests (it does for a goal one of them answers), when the
world's author switched stories off, or past the limits (``rules/quest/story.py``).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    KnowledgeShared,
    LeadNoted,
    QuestOffered,
    QUEST_ENDED,
    RumourHeard,
    StateChange,
)


def lead_id(revision: int, npc_id: str) -> str:
    """A lead's id holds the revision that noted it: revisions never go back, so a story written for an undone turn
    names a lead the new timeline does not have (``rewind.md``)."""
    return f"lead:{int(revision)}:{npc_id}"


def _facts_of(world: Mapping[str, Any], npc_id: str) -> dict[str, dict[str, Any]]:
    return {_s(_d(fact).get("fact_id")): _d(fact) for entry in _l(world.get("knowledge"))
            if _s(_d(entry).get("npc_id")) == npc_id for fact in _l(_d(entry).get("facts")) if _s(_d(fact).get("fact_id"))}


def _goal_ids(world: Mapping[str, Any], npc_id: str) -> set[str]:
    return {f"goal:{_s(_d(goal).get('goal_id'))}" for routine in _l(world.get("routines"))
            if _s(_d(routine).get("npc_id")) == npc_id for goal in _l(_d(routine).get("goals"))
            if _s(_d(goal).get("goal_id")) and _d(goal).get("hidden") is not True}


def _open_topics(simulation: Mapping[str, Any]) -> set[str]:
    return {_s(_d(row).get("lead_topic")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
            if _s(_d(row).get("lead_topic")) and _s(_d(row).get("status")) not in QUEST_ENDED}


def note_lead(simulation: Mapping[str, Any], npc_id: str, changes: Sequence[StateChange], *, pledge: bool,
              topics: Sequence[str], revision: int) -> list[StateChange]:
    """The lead this conversation makes, if any (section 1)."""
    from app.apps.rpg.rules.direction import allows, protected
    from app.apps.rpg.rules.hero_knowledge import world_entries
    from app.apps.rpg.rules.player.requests import MAX_ACTIVE_STORIES
    from app.apps.rpg.rules.quest.director import under_way as _under_way
    from app.apps.rpg.rules.quest.story import generation_on, pending_lead, stories_today, STORIES_PER_DAY
    from app.apps.rpg.rules.routines import clock

    if not npc_id or not generation_on(simulation) or pending_lead(simulation) is not None:
        return []
    person = world_entries(simulation).get(npc_id)
    if (person is None or person.get("hidden") is True or person.get("secret") is True
            or npc_id in protected(simulation, offers=False)):
        return []
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return []
    # The plan offered one of the world's quests (it does when the line asks about a goal one of them answers):
    # that answers the speaker before a story would.
    if any(isinstance(change, QuestOffered) for change in changes):
        return []
    # Counted as accepting one counts them: a player's held director quest is taken already.
    under_way = sum(1 for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))) if _under_way(row))
    if under_way >= MAX_ACTIVE_STORIES or stories_today(simulation) >= STORIES_PER_DAY:
        return []
    if allows(simulation, "story"):  # the day's game-master events are used up: its package would be refused
        return []
    world = _d(_sections.world_model_of(simulation))
    known = _facts_of(world, npc_id)
    taken = _open_topics(simulation)
    topic, kind = "", "pledge"
    if pledge:
        mine = _goal_ids(world, npc_id) | {fact_id for fact_id, fact in known.items() if _s(fact.get("shares")) != "never"}
        topic = next((_s(asked) for asked in topics if _s(asked) in mine and _s(asked) not in taken), "")
    if not topic:
        kind = "reveal"
        shared = [change.fact_id for change in changes if isinstance(change, KnowledgeShared) and change.npc_id == npc_id]
        heard = [change.rumour_id for change in changes if isinstance(change, RumourHeard)]  # a rumour told of a hook
        topic = next((fact_id for fact_id in [*shared, *heard]
                      if known.get(fact_id, {}).get("hook") is True and fact_id not in taken), "")
    if not topic:
        return []
    return [LeadNoted(lead_id=lead_id(revision, npc_id), npc_id=npc_id, topic=topic, kind=kind,  # type: ignore[arg-type]
                      minute=clock(simulation))]


__all__ = ["lead_id", "note_lead"]

"""Affection: how drawn someone is to the hero (docs/rpg/design/party.md, 10; Q-174, Q-176 to Q-181).

A consequence step after the members' bond (``party_deeds``), deriving its changes only from the turn's committed
changes. It writes no bond. Each source moves a person's affection by its own amount under its own cap, so shared
experience counts, not repetition:

- the hero's ``flirting``: +3 when it lands on a soft spot, -3 on a sore one, +1 when it lands neither way (read
  from the exchange's manner, as no ``MannerLanded`` is emitted for it); once a day per person;
- a conversation with a member at bond ``friend`` or above: +2, once a day;
- a fight won side by side, both standing at the end (bond's ``fought_beside``): +1, once a day;
- a gift that suited them (a gift's bond move): +2, once a day;
- a deed a member saw: half the deed's bond move, rounded toward zero, both ways, +3 / -5 a turn;
- their own story: +3 for each step, +10 at its end, -10 if the hero abandons it.

Above these, a day's gains total at most +8 per person; losses have no daily limit. Only someone open to a romance
(``profiles.open_to_romance``) is moved, and nothing moves while the campaign's romance setting is Off. Affection is
the person's, not the party's: joining, leaving and waiting never touch it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.affection import gained_today
from app.apps.rpg.foundation.state.bond import FRIEND, at_least
from app.apps.rpg.foundation.state.changes import (
    AffectionChanged,
    DialogueExchanged,
    MannerLanded,
    QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
    StateChange,
)

FLIRT, TALK, FIGHT, GIFT, DEED = "flirt", "talk", "fight", "gift", "deed"
STORY_STEP, STORY_END, STORY_ABANDONED = "story_step", "story_end", "story_abandoned"
ONCE_A_DAY = frozenset({FLIRT, TALK, FIGHT, GIFT})
FLIRT_SOFT, FLIRT_PLAIN, FLIRT_SORE = 3, 1, -3
TALK_AFFECTION, FIGHT_AFFECTION, GIFT_AFFECTION = 2, 1, 2
STEP_AFFECTION, END_AFFECTION, ABANDONED_AFFECTION = 3, 10, -10
DEED_UP, DEED_DOWN = 3, -5  # half of bond's +6 / -10 a turn
DAY_MOST = 8  # a day's gains per person, all sources together


def _relation(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return _d(_d(simulation.get("relationship_state")).get(npc_id))


def _personal(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Each personal story in the log, by quest id: whose it is."""
    from app.apps.rpg.rules.party.stories import personal_of

    quests = [_d(row) for row in _d(_sections.quest_state_of(simulation)).get("quests") or ()]
    return {_s(row.get("quest_id") or row.get("id")): personal_of(row) for row in quests if personal_of(row)}


def sources(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> dict[str, list[tuple[str, int]]]:
    """What the turn's committed changes offer each person's affection, before the caps: (source, move) in order."""
    from app.apps.rpg.rules.party.deeds import DEED as DEED_BOND
    from app.apps.rpg.rules.party.members import active_members, bond

    members = {_s(row.get("npc_id")) for row in active_members(simulation)}
    flirted = {change.npc_id: change for change in changes
               if isinstance(change, MannerLanded) and change.manner == "flirting"}
    stories = _personal(simulation)
    found: dict[str, list[tuple[str, int]]] = {}
    deeds: dict[str, int] = {}

    def add(npc_id: str, source: str, move: int) -> None:
        if npc_id and move:
            found.setdefault(npc_id, []).append((source, move))

    for change in changes:
        if isinstance(change, MannerLanded) and change.manner == "flirting":
            add(change.npc_id, FLIRT, FLIRT_SOFT if change.points > 0 else FLIRT_SORE)
        elif isinstance(change, DialogueExchanged):
            if change.manner == "flirting" and change.npc_id not in flirted:
                add(change.npc_id, FLIRT, FLIRT_PLAIN)
            if change.npc_id in members and at_least(bond(simulation, change.npc_id), FRIEND):
                add(change.npc_id, TALK, TALK_AFFECTION)
        elif isinstance(change, RegardChanged):
            if change.reason == "fought_beside":
                add(change.npc_id, FIGHT, FIGHT_AFFECTION)
            elif change.reason.startswith("gift:") and change.delta > 0:
                add(change.npc_id, GIFT, GIFT_AFFECTION)
            elif change.reason == DEED_BOND and change.deed:
                deeds[change.npc_id] = deeds.get(change.npc_id, 0) + int(change.delta / 2)  # toward zero
        elif isinstance(change, QuestStepCompleted) and change.quest_id in stories:
            add(stories[change.quest_id], STORY_STEP, STEP_AFFECTION)
        elif isinstance(change, QuestStatusChanged) and change.quest_id in stories:
            if change.status == "completed":
                add(stories[change.quest_id], STORY_END, END_AFFECTION)
            elif change.status == "abandoned":
                add(stories[change.quest_id], STORY_ABANDONED, ABANDONED_AFFECTION)
    for npc_id, move in deeds.items():
        add(npc_id, DEED, max(DEED_DOWN, min(DEED_UP, move)))
    return found


def romance_consequences(simulation: Mapping[str, Any],
                         changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The turn's affection moves (``simulation`` as the turn leaves it, after the members' bond), each source once a
    day where it is capped so, a day's gains at most +8 a person."""
    from app.apps.rpg.rules.dialogue.profiles import open_to_romance, profile_of
    from app.apps.rpg.rules.people_memory import today
    from app.apps.rpg.rules.settings import romance_on

    if not romance_on(simulation):
        return [], []
    day = today(simulation)
    made: list[StateChange] = []
    for npc_id, moves in sources(simulation, changes).items():
        if not open_to_romance(profile_of(simulation, npc_id)):
            continue
        name = (_s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("name"))
                or _s(_d(_d(_sections.npc_index_of(simulation)).get(npc_id)).get("name")) or npc_id)
        gained, counted = gained_today(_relation(simulation, npc_id), day)
        counted = set(counted)
        for source, move in moves:
            if source in ONCE_A_DAY and source in counted:
                continue
            if move > 0:
                move = min(move, DAY_MOST - gained)
                if move <= 0:
                    continue
                gained += move
            counted.add(source)
            made.append(AffectionChanged(npc_id=npc_id, name=name, delta=move, reason=source, day=day))
    return made, []


__all__ = ["ABANDONED_AFFECTION", "DAY_MOST", "DEED", "DEED_DOWN", "DEED_UP", "END_AFFECTION", "FIGHT",
           "FIGHT_AFFECTION", "FLIRT", "FLIRT_PLAIN", "FLIRT_SOFT", "FLIRT_SORE", "GIFT", "GIFT_AFFECTION", "ONCE_A_DAY",
           "STEP_AFFECTION", "STORY_ABANDONED", "STORY_END", "STORY_STEP", "TALK", "TALK_AFFECTION", "romance_consequences",
           "sources"]

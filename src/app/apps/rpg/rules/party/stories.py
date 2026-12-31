"""Their own story (party.md, 7). Pure.

Each member has one **personal story**: a story quest with ``personal_of`` naming them, given by them. An author's
comes first: a person's ``personal_story`` names one of the world's quests, offered as theirs. Otherwise the game
master writes one: the rule notes a lead of kind ``personal`` and the story job writes it from the member's public
profile (``narration/game_master/story_call``), folded by ``rules/quest/story.fold_story``. Either opens the first
time the member's bond is at ``friend`` or above, one at a time across the party, and a written one only where the
author left the game master's stories on (Q-37) and the day's limits allow (it waits for a later turn otherwise).

A personal story counts toward no limit of the stories under way (``rules/quest/limits.under_way``). Each of its
steps the hero sees through moves the member's bond +5 (``personal_step``, inside the turn's cap); its completion
+10 (``personal_story``, outside it), and its ending says whether they stay (a hireling is offered to stay without
pay) or stay behind (they leave with ``their_story``, on good terms). Nothing is read from anyone's wording.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.bond import FRIEND, at_least
from app.apps.rpg.foundation.state.changes import (
    QUEST_ENDED,
    CaptiveFreed,
    CompanionDied,
    CompanionFlagged,
    CompanionLeft,
    LeadNoted,
    QuestOffered,
    QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules.consequences import quest_open, quest_shut, world_facts
from app.apps.rpg.rules.direction import allows
from app.apps.rpg.rules.party.join import home
from app.apps.rpg.rules.party.members import bond
from app.apps.rpg.foundation.state.party_book import active_members, all_members, held_members, member, person
from app.apps.rpg.rules.quest.layers import served
from app.apps.rpg.rules.quest.leads import lead_id
from app.apps.rpg.rules.quest.story import (
    STORIES_PER_DAY, ending_fact, generation_on, leads, pending_lead, stories_today,
)
from app.apps.rpg.rules.routines import MINUTES_PER_DAY
from app.apps.rpg.foundation.state.reads import hero_location, place_name, quest_rows as _logged

STEP_BOND, END_BOND = 5, 10  # party.md, 2
STEP, END = "personal_step", "personal_story"  # the bond moves' reasons; END stands outside the turn's cap
STAYS_BEHIND = "stays_behind"  # an ending's ``member``: they stay behind; anything else, they stay
PERSONAL = "personal"  # the lead's kind and topic


def personal_of(quest: Mapping[str, Any]) -> str:
    return _s(quest.get("personal_of"))


def whose(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """Whose own story a quest in the log is: the one it was offered as, else the person the world says it is the
    story of. A story the hero was given another way, before its person was a friend, is theirs all the same."""
    held = personal_of(quest)
    if held:
        return held
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return next((npc_id for npc_id, row in sorted(people.items())
                 if quest_id and _s(_d(row).get("personal_story")) == quest_id), "")


def open_story(simulation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The party's personal story under way or on offer, if any (one at a time): one of someone still in the party.
    A story whose member left stays in the log, the hero's to finish or not, and holds no one else's back."""
    members = {_s(row.get("npc_id")) for row in all_members(simulation)}
    return next((row for row in _logged(simulation)
                 if whose(simulation, row) in members and _s(row.get("status")) not in QUEST_ENDED), None)


def _lead_open(simulation: Mapping[str, Any]) -> bool:
    return any(_s(row.get("kind")) == PERSONAL and _s(row.get("status")) == "pending" for row in leads(simulation).values())


def had_story(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether they have had their story: one in the log (however it went), or a lead for it written or pending. A
    lead whose job failed is tried again on a later day."""
    from app.apps.rpg.rules.routines import clock

    if any(whose(simulation, row) == npc_id for row in _logged(simulation)):
        return True
    today = clock(simulation) // MINUTES_PER_DAY
    return any(_s(row.get("kind")) == PERSONAL and _s(row.get("npc_id")) == npc_id
               and (_s(row.get("status")) in {"pending", "story"} or int(row.get("minute") or 0) // MINUTES_PER_DAY == today)
               for row in leads(simulation).values())


def authored(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, dict[str, Any]] | None:
    """Their author's story: the world's quest their ``personal_story`` names, not in the log yet. None once what
    happened has ruled it out: another may be written for them then."""
    quest_id = _s(person(simulation, npc_id).get("personal_story"))
    quest = _d(_d(_d(_sections.world_model_of(simulation)).get("quests")).get(quest_id))
    if not quest_id or not quest or any(quest_id in (_s(row.get("quest_id")), _s(row.get("id"))) for row in _logged(simulation)):
        return None
    if quest_shut(simulation, {**quest, "quest_id": quest_id}):
        return None
    return quest_id, quest


def _ending_member(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> str:
    """What the ending taken says of the member: an ending's ``member`` (a written story), else the quest's own (an
    author's)."""
    taken = _s(_d(world_facts(simulation).get(ending_fact(_s(quest.get("quest_id"))))).get("value"))
    ending = next((_d(row) for row in _l(quest.get("endings")) if _s(_d(row).get("key")) == taken), {})
    return _s(ending.get("member") or quest.get("member"))


def _moves(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """Steps seen through and a story completed: the member's bond, and whether they stay."""
    quests = {_s(row.get("quest_id") or row.get("id")): row for row in _logged(simulation) if whose(simulation, row)}
    made: list[StateChange] = []
    lines: list[str] = []
    held = held_members(simulation)
    for change in changes:
        if isinstance(change, CaptiveFreed) and change.how != "dead":  # what a story that ended meanwhile left open
            row = member(simulation, change.npc_id)
            own = next((one for one in quests.values() if personal_of(one) == change.npc_id
                        and _s(one.get("status")) == "completed"), None)
            if row is not None and own is not None and change.npc_id not in held:
                after, said = _what_then(simulation, own, row)
                made += after
                lines += said if after else []
            continue
        quest = quests.get(getattr(change, "quest_id", ""))
        if quest is None:
            continue
        npc_id = whose(simulation, quest)
        row = member(simulation, npc_id)
        if row is None:  # they are no longer of the party
            continue
        name = _s(row.get("name")) or npc_id
        if isinstance(change, QuestStepCompleted):
            made.append(RegardChanged(npc_id=npc_id, name=name, delta=STEP_BOND, reason=STEP))
        elif isinstance(change, QuestStatusChanged) and change.status == "completed" and served(quest):
            made.append(RegardChanged(npc_id=npc_id, name=name, delta=END_BOND, reason=END))
            if npc_id not in held:  # while they are held, the rest waits for the turn that frees them
                after, said = _what_then(simulation, quest, row)
                made += after
                lines += said
    return made, lines


def _what_then(simulation: Mapping[str, Any], quest: Mapping[str, Any], row: Mapping[str, Any]
               ) -> tuple[list[StateChange], list[str]]:
    """What a member does once their own story is over: they stay behind, offer to stay unpaid, or go on as before."""
    npc_id = personal_of(quest)
    name = _s(row.get("name")) or npc_id
    if _ending_member(simulation, quest) == STAYS_BEHIND:
        goes = home(simulation, npc_id)
        # told "stays here" at the pit's head, they were on their way to the next town by the following turn
        where = ("stays here" if goes in ("", hero_location(simulation)) or place_name(simulation, goes) == goes
                 else f"goes home to {place_name(simulation, goes)}")
        return ([CompanionLeft(npc_id=npc_id, reason="their_story", home_id=goes)],
                [f"With their story behind them, {name} {where}, and parts from you as a friend. "
                 f"You can ask them to travel with you again."])
    if _s(row.get("kind")) == "hireling" and row.get("offer_made") is not True:
        return ([CompanionFlagged(npc_id=npc_id, offer_made=True)],
                [f"{name} offers to stay on without pay, as a companion, if you'll have them."])
    return [], [f"{name} is glad of what you did for them, and stays at your side."]


def _without_one(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The members at ``friend`` who have had no story of their own, in the party's order."""
    return [row for row in active_members(simulation) if at_least(bond(simulation, _s(row.get("npc_id"))), FRIEND)
            and not had_story(simulation, _s(row.get("npc_id")))]


def awaiting(simulation: Mapping[str, Any]) -> str:
    """The member whose own story the game master is to write next ("" when none is): the day's events leave it a place
    (``direction.allows``)."""
    if (not generation_on(simulation) or open_story(simulation) is not None or _lead_open(simulation)
            or stories_today(simulation) >= STORIES_PER_DAY):
        return ""
    return next((_s(row.get("npc_id")) for row in _without_one(simulation)
                 if authored(simulation, _s(row.get("npc_id"))) is None), "")


def _opening(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
             revision: int) -> tuple[list[StateChange], list[str]]:
    """The first member at ``friend`` with no story yet: their author's, offered, or a lead for the game master's."""
    from app.apps.rpg.rules.routines import clock

    if open_story(simulation) is not None or _lead_open(simulation):
        return [], []
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return [], []
    if any(isinstance(change, (LeadNoted, QuestOffered)) for change in changes):
        return [], []  # one new thing a turn; the conversation's lead or offer first
    leaving = {change.npc_id for change in changes if isinstance(change, CompanionLeft)}
    for row in _without_one(simulation):
        npc_id = _s(row.get("npc_id"))
        if npc_id in leaving:
            continue
        name = _s(row.get("name")) or npc_id
        own = authored(simulation, npc_id)
        if own is not None:
            quest_id, quest = own
            if not quest_open(simulation, {**quest, "quest_id": quest_id}):
                continue  # theirs waits, for a fact or an old story: nothing else is told in its place meanwhile
            return ([QuestOffered(quest_id=quest_id, npc_id=npc_id,
                                  quest={**quest, "status": "available", "personal_of": npc_id, "giver_id": npc_id})],
                    [f"{name} has something of their own to ask of you: {_s(quest.get('title')) or quest_id}."])
        if (not generation_on(simulation) or pending_lead(simulation) is not None
                or stories_today(simulation) >= STORIES_PER_DAY or allows(simulation, "story")):
            return [], []  # no story written here, or not today: the next turn looks again
        return [LeadNoted(lead_id=lead_id(revision, npc_id), npc_id=npc_id, topic=PERSONAL, kind=PERSONAL,  # type: ignore[arg-type]
                          minute=clock(simulation))], []
    return [], []


def personal_stories(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                     revision: int) -> tuple[list[StateChange], list[str]]:
    """The turn's step for personal stories (``simulation`` as the turn leaves it): bond for what the hero saw
    through, a story's ending for its member, and a story opened for the first member at ``friend`` without one. A
    member who died has their open story closed (``failed``, party.md, 4)."""
    died = {change.npc_id for change in changes if isinstance(change, CompanionDied)}
    closed: list[StateChange] = [QuestStatusChanged(quest_id=_s(row.get("quest_id") or row.get("id")), status="failed")
                                 for row in _logged(simulation) if personal_of(row) in died
                                 and _s(row.get("status")) not in QUEST_ENDED]  # a member who died: theirs closes
    if closed or not all_members(simulation):
        return closed, []
    made, lines = _moves(simulation, changes)
    if made:
        return made, lines
    return _opening(simulation, changes, revision=revision)


__all__ = ["END", "END_BOND", "PERSONAL", "STAYS_BEHIND", "STEP", "STEP_BOND", "authored", "awaiting", "had_story",
           "open_story", "personal_of", "personal_stories", "whose"]

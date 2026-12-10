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

**Stages**, each moved only by code. ``interested`` comes by itself at affection 20 (not within 30 days of an ending),
and goes again below it. The hero's ``romance`` reading asks (``ask``): ``courting`` at affection 40 and bond
``friend``; ``committed`` at 80, bond ``devoted``, an active member, and their own story ended and not abandoned (or,
where none can exist for them, 30 days ``together``). ``together`` comes only with a romance scene at camp (part c).
A partner outside the active party goes no further than ``courting``. Otherwise the answer is "not yet", with the
reason. **Endings:** the hero parts (``part``); they end it when affection falls below 20 while ``courting`` or more,
or after a breaking deed. A member whose bond is then below ``friend`` leaves (``heartbreak``); one still at
``friend`` stays, hurt. It cannot start again for 30 days.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.affection import affection_held, gained_today, romance_held
from app.apps.rpg.foundation.state.bond import DEVOTED, FRIEND, at_least
from app.apps.rpg.foundation.state.changes import (
    AffectionChanged,
    CompanionLeft,
    DialogueExchanged,
    MannerLanded,
    QuestStatusChanged,
    QuestStepCompleted,
    RegardChanged,
    RomanceEnded,
    RomanceStageChanged,
    StateChange,
)
from app.apps.rpg.rules.player.requests import RequestOutcome

FLIRT, TALK, FIGHT, GIFT, DEED = "flirt", "talk", "fight", "gift", "deed"
STORY_STEP, STORY_END, STORY_ABANDONED = "story_step", "story_end", "story_abandoned"
ONCE_A_DAY = frozenset({FLIRT, TALK, FIGHT, GIFT})
FLIRT_SOFT, FLIRT_PLAIN, FLIRT_SORE = 3, 1, -3
TALK_AFFECTION, FIGHT_AFFECTION, GIFT_AFFECTION = 2, 1, 2
STEP_AFFECTION, END_AFFECTION, ABANDONED_AFFECTION = 3, 10, -10
DEED_UP, DEED_DOWN = 3, -5  # half of bond's +6 / -10 a turn
DAY_MOST = 8  # a day's gains per person, all sources together
INTERESTED_AT, COURTING_AT, TOGETHER_AT, COMMITTED_AT = 20, 40, 60, 80
ENDS_BELOW = 20  # affection below this ends a romance at courting or more
COOLDOWN_DAYS = 30  # after an ending, before it can start again
TOGETHER_DAYS = 30  # together this long stands in for a story that can't exist
PAST = ("courting", "together", "committed")  # the stages a romance can end from by affection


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


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.party.members import person

    return _s(person(simulation, npc_id).get("name")) or npc_id


def stage_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(romance_held(_relation(simulation, npc_id)).get("stage")) or "none"


def _affection(simulation: Mapping[str, Any], npc_id: str) -> int:
    return affection_held(_relation(simulation, npc_id))


def _today(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.people_memory import today

    return today(simulation)


def _story_behind(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why a vow waits on their own story, or "" when it doesn't: their story ended and not abandoned, or none can
    exist for them (no author's, and the author left the game master's stories off) and they have been ``together``
    30 days."""
    from app.apps.rpg.rules.party.members import person
    from app.apps.rpg.rules.party.stories import personal_of
    from app.apps.rpg.rules.quest.story import generation_on

    quests = [_d(row) for row in _d(_sections.quest_state_of(simulation)).get("quests") or ()
              if personal_of(_d(row)) == npc_id]
    if any(_s(row.get("status")) == "completed" for row in quests):
        return ""
    if any(_s(row.get("status")) == "abandoned" for row in quests):
        return "you abandoned what they asked of you"
    if quests or generation_on(simulation) or _s(person(simulation, npc_id).get("personal_story")):
        return "what they carry of their own is not behind them yet"
    since = int(romance_held(_relation(simulation, npc_id)).get("since") or 0)
    return "" if _today(simulation) - since >= TOGETHER_DAYS else "you have not been together long enough"


def ask(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """The hero asks ``npc_id`` for more (the ``romance`` reading's ``ask``): courting from ``interested``, a vow from
    ``together``. Code decides: yes, or not yet with the reason."""
    from app.apps.rpg.rules.dialogue.profiles import open_to_romance, profile_of
    from app.apps.rpg.rules.party.members import active_members, bond
    from app.apps.rpg.rules.settings import romance_on

    name = _name(simulation, npc_id)
    if not romance_on(simulation):
        return RequestOutcome(lines=["Romance is off in this campaign's settings."], refused=True, minutes=0)
    present = set(_s(row) for row in _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ())
    active = {_s(row.get("npc_id")) for row in active_members(simulation)}
    if npc_id not in present and npc_id not in active:
        return RequestOutcome(lines=[f"{name} is not here to ask."], refused=True, minutes=0)
    if not open_to_romance(profile_of(simulation, npc_id)):
        return RequestOutcome(lines=[f"{name} turns you down: they are not open to that, with you or anyone."])
    stage, affection, trust, day = stage_of(simulation, npc_id), _affection(simulation, npc_id), bond(
        simulation, npc_id), _today(simulation)

    def not_yet(reason: str) -> RequestOutcome:
        return RequestOutcome(lines=[f"{name} is not ready for that: {reason}."])

    if stage == "none":
        until = int(romance_held(_relation(simulation, npc_id)).get("until") or 0)
        return not_yet("it is too soon after it ended" if day < until else "they don't feel that way about you")
    if stage == "interested":
        if not at_least(trust, FRIEND):
            return not_yet("they don't know you well enough yet")
        if affection < COURTING_AT:
            return not_yet("they aren't sure of their feelings yet")
        return RequestOutcome([RomanceStageChanged(npc_id=npc_id, name=name, stage="courting", day=day)],
                              [f"{name} says yes: the two of you are courting now."])
    if stage == "courting":
        if npc_id not in active:
            return not_yet("it can go no further while they are not travelling with you")
        return not_yet("it will grow in its own time, in quiet moments together")
    if stage == "together":
        reason = ("it can go no further while they are not travelling with you" if npc_id not in active
                  else "they don't feel that sure yet" if affection < COMMITTED_AT
                  else "their trust in you is not that deep yet" if not at_least(trust, DEVOTED)
                  else _story_behind(simulation, npc_id))
        if reason:
            return not_yet(reason)
        return RequestOutcome([RomanceStageChanged(npc_id=npc_id, name=name, stage="committed", day=day)],
                              [f"{name} takes your vow, and gives you theirs, in the way of their people."])
    return RequestOutcome(lines=[f"{name} is already bound to you."], refused=True, minutes=0)


def _ending(simulation: Mapping[str, Any], npc_id: str, *, by: str, reason: str,
            leaving: set[str] | None = None) -> tuple[list[StateChange], list[str]]:
    """A romance ended: it cannot start again for 30 days; a member whose bond is below ``friend`` leaves."""
    from app.apps.rpg.rules.party.join import home
    from app.apps.rpg.rules.party.members import bond, member

    name, day = _name(simulation, npc_id), _today(simulation)
    made: list[StateChange] = [RomanceEnded(npc_id=npc_id, name=name, by=by, reason=reason, day=day,
                                            until=day + COOLDOWN_DAYS)]
    if member(simulation, npc_id) is None or npc_id in (leaving or set()):
        return made, []
    if not at_least(bond(simulation, npc_id), FRIEND):
        made.append(CompanionLeft(npc_id=npc_id, reason="heartbreak", home_id=home(simulation, npc_id)))
        return made, [f"{name} can't stay with you after this, and leaves your party."]
    return made, [f"{name} stays with you, but it hurts, and they don't hide it."]


def part(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """The hero ends a romance with ``npc_id`` (the ``romance`` reading's ``part``)."""
    name = _name(simulation, npc_id)
    if stage_of(simulation, npc_id) == "none":
        return RequestOutcome(lines=[f"There is no romance between you and {name} to end."], refused=True, minutes=0)
    made, lines = _ending(simulation, npc_id, by="hero", reason="parted")
    return RequestOutcome(made, [f"You end it with {name}.", *lines])


def romance_consequences(simulation: Mapping[str, Any],
                         changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The turn's affection moves (``simulation`` as the turn leaves it, after the members' bond), each source once a
    day where it is capped so, a day's gains at most +8 a person; then the stages that follow from them: interest
    come or gone, and a romance ended by falling affection or a breaking deed."""
    from app.apps.rpg.rules.dialogue.profiles import open_to_romance, profile_of
    from app.apps.rpg.rules.party.deeds import BREAKING_DEED
    from app.apps.rpg.rules.settings import romance_on

    if not romance_on(simulation):
        return [], []
    day = _today(simulation)
    made: list[StateChange] = []
    lines: list[str] = []
    moved: dict[str, int] = {}
    for npc_id, moves in sources(simulation, changes).items():
        if not open_to_romance(profile_of(simulation, npc_id)):
            continue
        name = _name(simulation, npc_id)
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
            moved[npc_id] = moved.get(npc_id, 0) + move
            made.append(AffectionChanged(npc_id=npc_id, name=name, delta=move, reason=source, day=day))
    broken = {change.npc_id for change in changes if isinstance(change, RegardChanged) and change.reason == BREAKING_DEED}
    leaving = {change.npc_id for change in changes if isinstance(change, CompanionLeft)}
    for npc_id in dict.fromkeys([*moved, *broken]):
        stage = stage_of(simulation, npc_id)
        affection = max(0, min(100, _affection(simulation, npc_id) + moved.get(npc_id, 0)))
        if stage in PAST and (npc_id in broken or affection < ENDS_BELOW):
            ended, said = _ending(simulation, npc_id, by="them",
                                  reason="breaking_deed" if npc_id in broken else "affection", leaving=leaving)
            made += ended
            lines += [f"{_name(simulation, npc_id)} ends what was between you.", *said]
        elif stage == "interested" and affection < INTERESTED_AT:
            made.append(RomanceStageChanged(npc_id=npc_id, name=_name(simulation, npc_id), stage="none", day=day))
        elif (stage == "none" and affection >= INTERESTED_AT and open_to_romance(profile_of(simulation, npc_id))
              and day >= int(romance_held(_relation(simulation, npc_id)).get("until") or 0)):
            made.append(RomanceStageChanged(npc_id=npc_id, name=_name(simulation, npc_id), stage="interested", day=day))
            lines.append(f"{_name(simulation, npc_id)} has grown fond of you.")
    return made, lines


__all__ = ["ABANDONED_AFFECTION", "COMMITTED_AT", "COOLDOWN_DAYS", "COURTING_AT", "DAY_MOST", "DEED", "DEED_DOWN",
           "DEED_UP", "END_AFFECTION", "ENDS_BELOW", "FIGHT", "INTERESTED_AT", "TOGETHER_AT", "TOGETHER_DAYS", "ask",
           "part", "stage_of",
           "FIGHT_AFFECTION", "FLIRT", "FLIRT_PLAIN", "FLIRT_SOFT", "FLIRT_SORE", "GIFT", "GIFT_AFFECTION", "ONCE_A_DAY",
           "STEP_AFFECTION", "STORY_ABANDONED", "STORY_END", "STORY_STEP", "TALK", "TALK_AFFECTION", "romance_consequences",
           "sources"]

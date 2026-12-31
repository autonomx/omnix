"""Affection: how drawn someone is to the hero (docs/rpg/design/party.md, 10; Q-174, Q-176 to Q-181).

A consequence step after the members' bond (``party_deeds``), deriving its changes only from the turn's committed
changes. It writes no bond. Each source moves a person's affection by its own amount under its own cap, so shared
experience counts, not repetition:

- the hero's ``flirting``: +3 when it lands on a soft spot, -3 on a sore one, +1 when it lands neither way (read
  from the exchange's manner, as no ``MannerLanded`` is emitted for it); once a day per person;
- a conversation with a member at bond ``friend`` or above: +2, once a day;
- a fight won side by side, both standing at the end (bond's ``fought_beside``): +1, once a day;
- a gift that suited them (a gift's bond move): +2, once a day;
- a quiet moment together, for someone ``courting`` or more: a camp scene, or a night's rest or a journey's end with
  someone the hero has talked with since the day before (``_quiet_hour``): +3, once a day;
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

**The camp's one call.** At a rest or a journey's end, a pending romance scene goes before the members' banter (which
``party_deeds`` then leaves out): the stage reached since the last scene, or ``together`` itself, which comes only
with its scene (affection 60, bond ``friend``, travelling with the hero). It is told to the narrator as the turn's one
party speaker, and waits when a member already spoke this turn. **Jealousy needs knowledge:** an exclusive partner
(``courting`` or more) who is there when the hero flirts with someone else, moves another romance a stage, or has
another's scene, keeps a ``saw_romance`` memory and pays once for each thing seen: affection -15, bond -4 (a deed
against loyalty, under the turn's cap; the scene is chosen after ``party_deeds``, so this step emits it), and their
pair's regard -10 when both are members.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship
from app.apps.rpg.foundation.state.affection import QUIET_DAY, affection_held, gained_today, romance_held
from app.apps.rpg.foundation.state.bond import DEVOTED, FRIEND, at_least
from app.apps.rpg.foundation.state.changes import (
    AffectionChanged, CompanionFlagged, CompanionLeft, DialogueExchanged, MannerLanded, MemoryNoted,
    PairRegardChanged, PartyReacted, QuestStatusChanged, QuestStepCompleted, RegardChanged, RomanceEnded,
    RomanceScene, RomanceStageChanged, StateChange,
)
from app.apps.rpg.foundation.state.changes_days import QUIET_EVERY, DayPassed
from app.apps.rpg.foundation.state.kin import of_their_blood, vow_refused
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.dialogue.profiles import is_exclusive, open_to_romance
from app.apps.rpg.rules.intrigue.as_seen import show_first
from app.apps.rpg.rules.party.deeds import BREAKING_DEED, CAP_DOWN, DEED as DEED_BOND, STANDALONE, _home, _tiered
from app.apps.rpg.rules.party.join import home
from app.apps.rpg.rules.party.pairs import regard
from app.apps.rpg.rules.party.stories import authored, whose
from app.apps.rpg.rules.party.voice import occasion
from app.apps.rpg.rules.people_memory import IMPORTANCE, SAW_ROMANCE, memories_of, memory_id, today
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.foundation.state.party_book import active_members, held_members, member, person
from app.apps.rpg.rules.quest.layers import served
from app.apps.rpg.rules.quest.story import generation_on
from app.apps.rpg.rules.settings import memory_per_person, romance_on

FLIRT, TALK, FIGHT, GIFT, DEED, QUIET = "flirt", "talk", "fight", "gift", "deed", "quiet"
STORY_STEP, STORY_END, STORY_ABANDONED = "story_step", "story_end", "story_abandoned"
ONCE_A_DAY = frozenset({FLIRT, TALK, FIGHT, GIFT, QUIET, QUIET_DAY})
FLIRT_SOFT, FLIRT_PLAIN, FLIRT_SORE = 3, 1, -3
TALK_AFFECTION, FIGHT_AFFECTION, GIFT_AFFECTION, QUIET_AFFECTION = 2, 1, 2, 3
STEP_AFFECTION, END_AFFECTION, ABANDONED_AFFECTION = 3, 10, -10
DEED_UP, DEED_DOWN = 3, -5  # half of bond's +6 / -10 a turn
DAY_MOST = 8  # a day's gains per person, all sources together
INTERESTED_AT, COURTING_AT, TOGETHER_AT, COMMITTED_AT = 20, 40, 60, 80
NEARLY = 6  # this far short of a stage, they say they are nearly sure: a day or two of being together
ENDS_BELOW = 20  # affection below this ends a romance at courting or more
COOLDOWN_DAYS = 30  # after an ending, before it can start again
TOGETHER_DAYS = 30  # together this long stands in for a story that can't exist
PAST = ("courting", "together", "committed")  # the stages a romance can end from by affection
JEALOUSY, JEALOUS_BOND, JEALOUS_PAIR = -15, -4, -10
SEEN = "romance_seen"  # the deed of jealousy's bond move, judged against loyalty


def _relation(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return _d(_d(simulation.get("relationship_state")).get(npc_id))


def _personal(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Each personal story in the log, by quest id: whose it is."""
    quests = [_d(row) for row in _d(_sections.quest_state_of(simulation)).get("quests") or ()]
    return {_s(row.get("quest_id") or row.get("id")): npc_id for row in quests if (npc_id := whose(simulation, row))}


def sources(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> dict[str, list[tuple[str, int]]]:
    """What the turn's committed changes offer each person's affection, before the caps: (source, move) in order."""
    from app.apps.rpg.rules.party.members import bond

    members = {_s(row.get("npc_id")) for row in active_members(simulation)}
    flirted = {change.npc_id: change for change in changes
               if isinstance(change, MannerLanded) and change.manner == "flirting"}
    stories = _personal(simulation)
    helped = {_s(row.get("quest_id") or row.get("id"))
              for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))) if served(row)}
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
            elif change.reason == DEED_BOND and change.deed and change.deed != SEEN:  # jealousy has its own
                deeds[change.npc_id] = deeds.get(change.npc_id, 0) + int(change.delta / 2)  # toward zero
        elif isinstance(change, QuestStepCompleted) and change.quest_id in stories:
            add(stories[change.quest_id], STORY_STEP, STEP_AFFECTION)
        elif isinstance(change, QuestStatusChanged) and change.quest_id in stories:
            if change.status == "completed" and change.quest_id in helped:
                add(stories[change.quest_id], STORY_END, END_AFFECTION)
            elif change.status == "abandoned":
                add(stories[change.quest_id], STORY_ABANDONED, ABANDONED_AFFECTION)
    for npc_id, move in deeds.items():
        add(npc_id, DEED, max(DEED_DOWN, min(DEED_UP, move)))
    return found


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(person(simulation, npc_id).get("name")) or npc_id


def stage_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(romance_held(_relation(simulation, npc_id)).get("stage")) or "none"


def _affection(simulation: Mapping[str, Any], npc_id: str) -> int:
    return affection_held(_relation(simulation, npc_id))


def _today(simulation: Mapping[str, Any]) -> int:
    return today(simulation)


_BEHIND = frozenset({"completed", "failed", "expired"})  # their own story is over, well or badly; the hero didn't give it up


def _story_behind(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why a vow waits on their own story, or "" when it doesn't: their story ended and not abandoned (it may have
    failed), or none can exist for them (no author's, or one ruled out by what happened, and the author left the game
    master's stories off) and they have been ``together`` 30 days."""
    quests = [_d(row) for row in _d(_sections.quest_state_of(simulation)).get("quests") or ()
              if whose(simulation, _d(row)) == npc_id]
    if any(_s(row.get("status")) in _BEHIND for row in quests):
        return ""
    if any(_s(row.get("status")) == "abandoned" for row in quests):
        return "you abandoned what they asked of you"
    if quests or generation_on(simulation) or authored(simulation, npc_id) is not None:
        return "what they carry of their own is not behind them yet"
    since = int(romance_held(_relation(simulation, npc_id)).get("since") or 0)
    return "" if _today(simulation) - since >= TOGETHER_DAYS else "you have not been together long enough"


def wed_elsewhere(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the hero is wed to someone other than ``npc_id``: a wed hero courts no one past ``interested``
    (family.md, section 6, Q-381)."""
    partner = kinship.current_partner(simulation, kinship.HERO)
    return bool(partner) and partner != npc_id and kinship.partner_tie(
        simulation, kinship.HERO, partner).get("state") == "wed"


def _could_grow(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a romance with the hero can grow in ``npc_id`` at all: open to one by their profile, no child or youth
    (family.md, 4), and none of the hero's own family."""
    from app.apps.rpg.foundation.state.kinship import is_minor
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return (open_to_romance(profile_of(simulation, npc_id)) and not is_minor(simulation, npc_id)
            and not of_their_blood(simulation, npc_id))


def _how_sure(affection: int, wanted: int) -> str:
    """What a "not yet" tells of how near their feelings are, and what brings them nearer. It said the same a day short
    as weeks short, so the player couldn't tell whether to ask again tomorrow."""
    if wanted - affection <= NEARLY:
        return "they are nearly sure; a day or two more like these, and ask again"
    return ("they aren't that sure of their feelings yet; honest talk, quiet evenings, dangers shared and what you do "
            "for others will tell them")


def ask(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """The hero asks ``npc_id`` for more (the ``romance`` reading's ``ask``): courting from ``interested``, a vow from
    ``together``. Code decides: yes, or not yet with the reason."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.rules.party.members import bond

    name = _name(simulation, npc_id)
    if not romance_on(simulation):
        return RequestOutcome(lines=["Romance is off in this campaign's settings."], refused=True, minutes=0)
    present = set(_s(row) for row in _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ())
    active = {_s(row.get("npc_id")) for row in active_members(simulation)}
    if npc_id not in present and npc_id not in active:
        return RequestOutcome(lines=[f"{name} is not here to ask."], refused=True, minutes=0)
    kin = of_their_blood(simulation, npc_id)
    if kin:
        return RequestOutcome(lines=[f"{name} is your {kin.replace('_', ' ')}: nothing of that kind can be between "
                                     "you."], refused=True, minutes=0)
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, npc_id):
        return RequestOutcome(lines=[stranger], refused=True, minutes=0)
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
        if wed_elsewhere(simulation, npc_id):
            return not_yet("you are married, and it goes no further than this while you are")
        if not at_least(trust, FRIEND):
            return not_yet("they don't know you well enough yet")
        if affection < COURTING_AT:
            return not_yet(_how_sure(affection, COURTING_AT))
        return RequestOutcome([RomanceStageChanged(npc_id=npc_id, name=name, stage="courting", day=day)],
                              [f"{name} says yes: the two of you are courting now."])
    if stage == "courting":
        if npc_id not in active:
            return not_yet("it can go no further while they are not travelling with you")
        return not_yet("it will grow in its own time, in quiet moments together")
    if stage == "together":
        reason = ("it can go no further while they are not travelling with you" if npc_id not in active
                  else _how_sure(affection, COMMITTED_AT) if affection < COMMITTED_AT
                  else "their trust in you is not that deep yet" if not at_least(trust, DEVOTED)
                  else _story_behind(simulation, npc_id) or vow_refused(simulation, npc_id))
        if reason:
            return not_yet(reason)
        return RequestOutcome([RomanceStageChanged(npc_id=npc_id, name=name, stage="committed", day=day)],
                              [f"{name} takes your vow, and gives you theirs, in the way of their people."])
    return RequestOutcome(lines=[f"{name} is already bound to you."], refused=True, minutes=0)


def _ending(simulation: Mapping[str, Any], npc_id: str, *, by: str, reason: str,
            leaving: set[str] | None = None, bond_moved: int = 0) -> tuple[list[StateChange], list[str]]:
    """A romance ended: it cannot start again for 30 days; a member whose bond is below ``friend`` leaves (with
    ``bond_moved``, this step's own bond moves, not yet in ``simulation``)."""
    from app.apps.rpg.rules.party.members import bond

    name, day = _name(simulation, npc_id), _today(simulation)
    made: list[StateChange] = [RomanceEnded(npc_id=npc_id, name=name, by=by, reason=reason, day=day,  # type: ignore[arg-type]
                                            until=day + COOLDOWN_DAYS)]
    if member(simulation, npc_id) is None or npc_id in (leaving or set()) or npc_id in held_members(simulation):
        return made, []
    if not at_least(bond(simulation, npc_id) + bond_moved, FRIEND):
        made.append(CompanionLeft(npc_id=npc_id, reason="heartbreak", home_id=home(simulation, npc_id)))
        return made, [f"{name} can't stay with you after this, and leaves your party."]
    return made, [f"{name} stays with you, but it hurts, and they don't hide it."]


ending = _ending  # family's end of a marriage ends the romance the same way (family.md, section 6, Q-404)


def part(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """The hero ends a romance with ``npc_id`` (the ``romance`` reading's ``part``): one at ``courting`` or more.
    Someone only drawn to the hero has no romance to end (``interested`` is not one), and nothing begins or ends
    while romance is off."""
    name = _name(simulation, npc_id)
    if not romance_on(simulation):
        return RequestOutcome(lines=["Romance is off in this campaign's settings."], refused=True, minutes=0)
    present = set(_s(row) for row in _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ())
    if npc_id not in present and npc_id not in {_s(row.get("npc_id")) for row in active_members(simulation)}:
        return RequestOutcome(lines=[f"{name} is not here to tell."], refused=True, minutes=0)
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, npc_id):
        return RequestOutcome(lines=[stranger], refused=True, minutes=0)
    if stage_of(simulation, npc_id) not in PAST:
        return RequestOutcome(lines=[f"There is no romance between you and {name} to end."], refused=True, minutes=0)
    made, lines = _ending(simulation, npc_id, by="hero", reason="parted")
    return RequestOutcome(made, [f"You end it with {name}.", *lines])


def scene_due(simulation: Mapping[str, Any], changes: Sequence[StateChange],
              moved: Mapping[str, int] | None = None) -> tuple[str, str] | None:
    """The romance scene this turn's camp opportunity holds, if any: (partner, stage). At a rest or a journey's end,
    for the first member travelling with the hero (earliest joined) whose stage has had no scene, or who is courting
    at affection 60 and bond ``friend`` (their scene makes them ``together``). ``moved``: this turn's affection
    moves, not yet in ``simulation``."""
    from app.apps.rpg.rules.party.members import bond

    if not romance_on(simulation) or not occasion(changes):
        return None
    leaving = {change.npc_id for change in changes if isinstance(change, CompanionLeft)}
    for row in active_members(simulation):
        npc_id = _s(row.get("npc_id"))
        if not npc_id or npc_id in leaving:
            continue
        stage = stage_of(simulation, npc_id)
        affection = _affection(simulation, npc_id) + (moved or {}).get(npc_id, 0)
        if (stage == "courting" and affection >= TOGETHER_AT and at_least(bond(simulation, npc_id), FRIEND)
                and not wed_elsewhere(simulation, npc_id)):
            return npc_id, "together"
        if stage in PAST and _s(romance_held(_relation(simulation, npc_id)).get("scene")) != stage:
            return npc_id, stage
    return None


_SCENE_ABOUT = {"courting": "a quiet moment alone with the hero, new to courting and finding their way",
                "together": "a quiet moment alone with the hero, when what is between them becomes plain to both",
                "committed": "a quiet moment alone with the hero, bound to each other by their vow"}


def _scene(simulation: Mapping[str, Any], changes: Sequence[StateChange], day: int) -> tuple[list[StateChange], list[str]]:
    """The pending scene, as the turn's one party speaker; it waits when a member already spoke this turn."""
    if any(isinstance(change, PartyReacted) and change.npc_id for change in changes):
        return [], []
    due = scene_due(simulation, changes)  # as party_deeds decided it (this turn's affection counts from the next)
    if due is None:
        return [], []
    npc_id, stage = due
    name = _name(simulation, npc_id)
    made: list[StateChange] = []
    if stage != stage_of(simulation, npc_id):
        made.append(RomanceStageChanged(npc_id=npc_id, name=name, stage=stage, day=day))  # type: ignore[arg-type]
    made += [RomanceScene(npc_id=npc_id, name=name, stage=stage, day=day),  # type: ignore[arg-type]
             PartyReacted(npc_id=npc_id, scene=stage, about=f"{_SCENE_ABOUT[stage]}, {occasion(changes)}")]
    return made, [f"You and {name} have a quiet moment together."]


def _quiet_hour(simulation: Mapping[str, Any], changes: Sequence[StateChange], day: int) -> str:
    """Who has a quiet hour with the hero at this rest or journey's end, with no scene of its own: the first member
    travelling with them (earliest joined) who is ``courting`` or more, whom the hero has talked with since the day
    before, and who has had none today. A night begun yesterday is counted on the day it ends, so the talk may be
    yesterday's. "" when nobody does. Without it, the way from a couple to a vow was the same two lines every day."""
    if not occasion(changes):
        return ""
    talked = {change.npc_id for change in changes if isinstance(change, DialogueExchanged)}
    away = {change.npc_id for change in changes if isinstance(change, CompanionLeft)} | set(held_members(simulation))
    for row in active_members(simulation):
        npc_id = _s(row.get("npc_id"))
        if not npc_id or npc_id in away or stage_of(simulation, npc_id) not in PAST:
            continue
        kept = _relation(simulation, npc_id)
        if QUIET not in gained_today(kept, day)[1] and (
                npc_id in talked or any(TALK in gained_today(kept, when)[1] for when in (day, day - 1))):
            return npc_id
    return ""


def _seen(simulation: Mapping[str, Any], changes: Sequence[StateChange], day: int) -> list[tuple[str, str, str]]:
    """What of another romance the turn shows anyone there: (whose, the thing's key, how it is remembered)."""
    found: dict[str, tuple[str, str, str]] = {}
    doing = {"courting": "court", "together": "take up with", "committed": "make a vow to"}
    reached = {change.npc_id: (change.stage, change.day) for change in changes
               if isinstance(change, RomanceStageChanged)}

    def since(npc_id: str, stage: str) -> int:
        """The day ``npc_id``'s romance reached ``stage``: a stage and its scene are one thing seen, and a romance
        begun again after an ending is a new one."""
        if reached.get(npc_id, ("", 0))[0] == stage:
            return reached[npc_id][1]
        return int(romance_held(_relation(simulation, npc_id)).get("since") or 0)

    for change in changes:
        if isinstance(change, RomanceStageChanged) and change.stage in PAST:
            thing = (change.npc_id, f"{change.npc_id}:{change.stage}:{change.day}",
                     f"I saw the hero {doing[change.stage]} {_name(simulation, change.npc_id)}.")
        elif isinstance(change, RomanceScene):
            thing = (change.npc_id, f"{change.npc_id}:{change.stage}:{since(change.npc_id, change.stage)}",
                     f"I saw the hero alone with {_name(simulation, change.npc_id)}, closer than friends.")
        elif (isinstance(change, MannerLanded) and change.manner == "flirting") or (
                isinstance(change, DialogueExchanged) and change.manner == "flirting"):
            thing = (change.npc_id, f"{change.npc_id}:flirt:{day}",
                     f"I saw the hero flirt with {_name(simulation, change.npc_id)}.")
        else:
            continue
        found.setdefault(thing[1], thing)
    return list(found.values())


def _jealousy(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, day: int,
              revision: int, whom: Any = None) -> tuple[list[StateChange], dict[str, int], dict[str, int], list[str]]:
    """What exclusive partners there learned of another romance this turn, each thing paid for once: the changes,
    the affection and the bond it cost each, and what is told. One who takes the hero for somebody else sees somebody
    else's courting; one who had seen through the look says so now."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    seen = _seen(simulation, changes, day)
    if not seen:
        return [], {}, {}, []
    there = set(routines.with_hero(simulation)) | set(routines.present_now(simulation)[1])
    members = {_s(row.get("npc_id")) for row in active_members(simulation)}
    partners = [npc_id for npc_id in _d(simulation.get("relationship_state"))
                if npc_id in there and stage_of(simulation, npc_id) in PAST
                and is_exclusive(profile_of(simulation, npc_id))]
    made: list[StateChange] = []
    moved: dict[str, int] = {}
    bonds: dict[str, int] = {}
    pairs: dict[tuple[str, str], int] = {}
    lines: list[str] = []
    for partner in partners:
        taken = whom.of(simulation, partner) if whom is not None else None
        if taken is not None and not taken.openly and not taken.knew:
            continue
        known = {_s(row.get("subject")) for row in memories_of(simulation, partner)
                 if _s(row.get("event")) == SAW_ROMANCE}
        counted = sum(change.delta for change in changes
                      if isinstance(change, RegardChanged) and change.npc_id == partner and change.reason not in STANDALONE)
        name = _name(simulation, partner)
        for other, thing, text in seen:
            if other == partner or thing in known:
                continue
            known.add(thing)
            if taken is not None and taken.knew:
                made += show_first(simulation, partner, whom)
                taken = None
            made += [MemoryNoted(npc_id=partner, memory_id=memory_id(revision, partner, f"{SAW_ROMANCE}:{thing}"),
                                 day=day, kind="saw", subject=thing, event=SAW_ROMANCE, text=text,
                                 importance=IMPORTANCE[SAW_ROMANCE], keep=memory_per_person(simulation)),
                     AffectionChanged(npc_id=partner, name=name, delta=JEALOUSY, reason="jealousy", day=day)]
            moved[partner] = moved.get(partner, 0) + JEALOUSY
            bond_move = max(CAP_DOWN - counted, JEALOUS_BOND)
            if bond_move < 0:
                made.append(RegardChanged(npc_id=partner, name=name, delta=bond_move, reason=DEED_BOND,
                                          deed=SEEN, leaning="loyalty"))
                counted += bond_move
                bonds[partner] = bonds.get(partner, 0) + bond_move
            if partner in members and other in members:
                first, second = sorted((partner, other))
                before = pairs.get((first, second), regard(simulation, first, second))
                pairs[(first, second)] = now = max(-50, before + JEALOUS_PAIR)
                made.append(PairRegardChanged(first=first, second=second, regard=now, delta=now - before, deed=SEEN))
            lines.append(f"{name} saw that, and it hurts them.")
    return made, moved, bonds, lines


def _quiet_days(simulation: Mapping[str, Any], changes: Sequence[StateChange], day: int, had: str) -> list[str]:
    """Who has a whole day let pass with the hero to thank for more affection (after-hollowmere-plan.md, 2): each one
    ``courting`` or more who travels with them, or keeps the home they stay in. Once in seven days for each, so days
    can't be passed to buy a vow; not beside a quiet hour (``had``: who has one now)."""
    if not any(isinstance(change, DayPassed) and change.whole for change in changes):
        return []
    away = {change.npc_id for change in changes if isinstance(change, CompanionLeft)} | set(held_members(simulation))
    here = [_s(row.get("npc_id")) for row in active_members(simulation)]
    house = _d(kinship.family_of(simulation).get("home"))
    if house.get("place") and _s(house.get("place")) == routines.hero_location(simulation):
        here.append(_s(house.get("keeper")))
    found = []
    for npc_id in dict.fromkeys(here):
        kept = _relation(simulation, npc_id)
        last = romance_held(kept).get("quiet_day")
        if (npc_id and npc_id != had and npc_id not in away and stage_of(simulation, npc_id) in PAST
                and QUIET not in gained_today(kept, day)[1]
                and (not isinstance(last, int) or day - last >= QUIET_EVERY)):
            found.append(npc_id)
    return found


_TOLD_STAGE = {"interested": "drawn to the hero: they flirt back", "courting": "courting the hero",
               "together": "together with the hero, a couple", "committed": "bound to the hero by a vow"}
_TOLD_REASON = {FLIRT: "a flirt", TALK: "time talking together", FIGHT: "a fight won side by side", GIFT: "a gift",
                QUIET: "a quiet hour alone with the hero",
                QUIET_DAY: "a quiet day with the hero", DEED: "what the hero did", STORY_STEP: "help with their own story", STORY_END: "their story's end",
                STORY_ABANDONED: "their story abandoned", "jealousy": "seeing the hero with someone else"}


def told(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Where a romance with the hero stands, as the line's writer and the narrator are told it (party.md, 10): the
    stage and for how long, what last moved them, whether they'd want to be the only one and have seen the hero with
    someone else; an ending within its 30 days. Never a number. Empty when there is nothing, or romance is off."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    if not romance_on(simulation):
        return ""
    held = romance_held(_relation(simulation, npc_id))
    stage, day = _s(held.get("stage")), _today(simulation)
    if stage not in _TOLD_STAGE:
        ended = next((row for row in reversed(held["history"]) if row.get("ended")), None)
        if ended is None or day >= int(held.get("until") or 0):
            return ""
        return ("the hero ended what was between them, and it still hurts" if ended.get("ended") == "hero"
                else "they ended what was between them and the hero, not long ago")
    days = max(0, day - int(held.get("since") or 0))
    parts = [f"{_TOLD_STAGE[stage]}, " + ("since today" if not days else f"for {days} day{'s' if days != 1 else ''}")]
    reason = next((_s(row.get("reason")) for row in reversed(held["history"]) if "delta" in row), "")
    if reason in _TOLD_REASON:
        parts.append(f"last moved by {_TOLD_REASON[reason]}")
    parts.append("they'd want to be the only one" if is_exclusive(profile_of(simulation, npc_id))
                 else "they don't ask to be the only one")
    if any(_s(row.get("event")) == SAW_ROMANCE for row in memories_of(simulation, npc_id)):
        parts.append("they have seen the hero with someone else")
    return "; ".join(parts)


def romance_consequences(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                         revision: int = 0, whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """The turn's affection moves (``simulation`` as the turn leaves it, after the members' bond), each source once a
    day where it is capped so, a day's gains at most +8 a person; the camp's pending scene; what exclusive partners
    saw of another romance; then the stages that follow from them: interest come or gone, and a romance ended by
    falling affection or a breaking deed. ``whom``: whom each took the hero for (stealth-and-intrigue.md, 7): nobody
    grows fonder or colder of the hero by what they think somebody else did."""
    if not romance_on(simulation):
        return [], []
    day = _today(simulation)
    made: list[StateChange] = []
    lines: list[str] = []
    moved: dict[str, int] = {}
    days: dict[str, tuple[int, set[str]]] = {}  # each one's gains and counted sources today, this turn's among them

    def felt(npc_id: str, moves: Sequence[tuple[str, int]]) -> bool:
        """What of ``moves`` the caps leave, as changes; whether any of it did."""
        if not _could_grow(simulation, npc_id) or (
                whom is not None and not whom.of(simulation, npc_id).openly):
            return False
        gained, counted = days.get(npc_id) or gained_today(_relation(simulation, npc_id), day)
        counted, before = set(counted), len(made)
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
            made.append(AffectionChanged(npc_id=npc_id, name=_name(simulation, npc_id), delta=move, reason=source,
                                         day=day))
        days[npc_id] = gained, counted
        return len(made) > before

    for npc_id, moves in sources(simulation, changes).items():
        felt(npc_id, moves)
    scened, said = _scene(simulation, changes, day)
    made += scened
    lines += said
    alone = next((change.npc_id for change in scened if isinstance(change, RomanceScene)), "")
    quiet = alone or _quiet_hour(simulation, changes, day)
    if quiet and felt(quiet, [(QUIET, QUIET_AFFECTION)]) and not alone:
        lines.append(f"You and {_name(simulation, quiet)} keep a quiet hour to yourselves.")
    for npc_id in _quiet_days(simulation, changes, day, quiet):
        if felt(npc_id, [(QUIET_DAY, QUIET_AFFECTION)]):
            lines.append(f"You and {_name(simulation, npc_id)} spend a quiet day together.")
    jealous, hurt, bonds, said = _jealousy(simulation, [*changes, *made], day=day, revision=revision, whom=whom)
    made += jealous
    lines += said
    for npc_id, move in hurt.items():
        moved[npc_id] = moved.get(npc_id, 0) + move
    leaving = {change.npc_id for change in changes if isinstance(change, CompanionLeft)}
    tiered, said = _bond_tiers(simulation, bonds, leaving, revision=revision)
    made += tiered
    lines += said
    leaving |= {change.npc_id for change in tiered if isinstance(change, CompanionLeft)}
    broken = {change.npc_id for change in changes if isinstance(change, RegardChanged) and change.reason == BREAKING_DEED}
    for npc_id in dict.fromkeys([*moved, *broken]):
        stage = stage_of(simulation, npc_id)
        affection = max(0, min(100, _affection(simulation, npc_id) + moved.get(npc_id, 0)))
        if stage in PAST and (npc_id in broken or affection < ENDS_BELOW):
            ended, said = _ending(simulation, npc_id, by="them", reason="breaking_deed" if npc_id in broken
                                  else "affection", leaving=leaving, bond_moved=bonds.get(npc_id, 0))
            made += ended
            lines += [f"{_name(simulation, npc_id)} ends what was between you.", *said]
        elif stage == "interested" and affection < INTERESTED_AT:
            made.append(RomanceStageChanged(npc_id=npc_id, name=_name(simulation, npc_id), stage="none", day=day))
        elif (stage == "none" and affection >= INTERESTED_AT and _could_grow(simulation, npc_id)
              and day >= int(romance_held(_relation(simulation, npc_id)).get("until") or 0)):
            made.append(RomanceStageChanged(npc_id=npc_id, name=_name(simulation, npc_id), stage="interested", day=day))
            lines.append(f"{_name(simulation, npc_id)} has grown fond of you.")
    # Someone whose openness was written after a stage was reached (an extension found them closed or taken): the
    # stage goes quietly, with no cooldown and no departure; it was never theirs to have.
    staged = {change.npc_id for change in made if isinstance(change, (RomanceEnded, RomanceStageChanged))}
    for npc_id in _d(simulation.get("relationship_state")):
        if npc_id not in staged and stage_of(simulation, npc_id) != "none" \
                and not _could_grow(simulation, npc_id):
            made.append(RomanceStageChanged(npc_id=npc_id, name=_name(simulation, npc_id), stage="none", day=day))
    return made, lines


def _bond_tiers(simulation: Mapping[str, Any], bonds: Mapping[str, int], leaving: set[str], *,
                revision: int) -> tuple[list[StateChange], list[str]]:
    """What jealousy's bond moves mean for each member's tier, as ``party_deeds`` reads a turn's (that step has run):
    a warning, or leaving."""
    from app.apps.rpg.rules.party.members import bond

    made: list[StateChange] = []
    lines: list[str] = []
    for npc_id, move in bonds.items():
        row = member(simulation, npc_id)
        if row is None or npc_id in leaving or not move or npc_id in held_members(simulation):
            continue
        before = bond(simulation, npc_id)
        flags, gone, said = _tiered(row, before=before, after=max(-100, before + move),
                                    turn=max(1, int(revision)),
                                    name=_name(simulation, npc_id))
        if flags is not None:
            made.append(CompanionFlagged(npc_id=npc_id, **flags))
        if gone:
            made.append(CompanionLeft(npc_id=npc_id, reason="bond", home_id=_home(simulation, npc_id)))
        lines += said
    return made, lines


__all__ = ["ABANDONED_AFFECTION", "COMMITTED_AT", "COOLDOWN_DAYS", "COURTING_AT", "DAY_MOST", "DEED", "DEED_DOWN",
           "DEED_UP", "END_AFFECTION", "ENDS_BELOW", "FIGHT", "INTERESTED_AT", "TOGETHER_AT", "TOGETHER_DAYS", "ask",
           "JEALOUSY", "JEALOUS_BOND", "JEALOUS_PAIR", "SEEN", "ending", "part", "wed_elsewhere", "scene_due", "stage_of", "told",
           "FIGHT_AFFECTION", "FLIRT", "FLIRT_PLAIN", "FLIRT_SOFT", "FLIRT_SORE", "GIFT", "GIFT_AFFECTION", "ONCE_A_DAY",
           "QUIET", "QUIET_AFFECTION", "STEP_AFFECTION", "STORY_ABANDONED", "STORY_END", "STORY_STEP", "TALK", "TALK_AFFECTION", "romance_consequences",
           "sources"]

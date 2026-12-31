"""Joining and leaving the party (party.md, sections 1 and 6).

Asking someone to join is an ask in real-people.md's terms: a ``recruit`` subject the disposition decides
(``rules/dialogue/disposition.decide``), with the party's own refusals first and its own points on willingness. Give
brings a willing person: free with greed 3 or less, else at a wage they ask (a persuade check can waive it). Ask puts
terms on the card: the wage, their favour item, or a persuade check. Refuse says why, and carries no terms.

Pure rules: they read the campaign and say what happens as changes, and the facts to tell. Two consequence steps are
owned here (``session/turn/run.py``). ``recruits_met``, first, before the quests' progress (so a step that wants a
companion sees them this turn): a payment, a check or a gift that meets an open ask to join meets it, and brings its
person. ``join_consequences``, after the asks' step: a quest step done through a way that ``joins`` someone brings
them as a story recruit; a quest ended sends its story recruits home unless they are friends by now.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import shields_of
from app.apps.rpg.foundation.state.changes import (
    AskClosed,
    AskGranted,
    AskMet,
    CaptiveFreed,
    CaptiveLed,
    CheckResolved,
    CompanionJoined,
    CompanionKindChanged,
    CompanionLeft,
    ItemRemoved,
    PurseChanged,
    QuestStatusChanged,
    QuestStepCompleted,
    StateChange,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.brokers.floor import wage as worker_wage
from app.apps.rpg.rules.combat.fighters import member_health, member_level
from app.apps.rpg.rules.dialogue import asks
from app.apps.rpg.rules.dialogue.disposition import Subject, check_difficulty, decide, favour_wanted, sells
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.health.effects import abed
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.intrigue.as_seen import show_first
from app.apps.rpg.rules.intrigue.quests import takes_for_another
from app.apps.rpg.rules.party.deeds import joined_bond, shielded
from app.apps.rpg.rules.party.members import FRIEND
from app.apps.rpg.rules.people_memory import (
    ATTACKED, GIFT, QUEST_DONE, SAW_ATTACK, SAW_KILLING, THREATENED, memories_of, today,
)
from app.apps.rpg.rules.pricing import median_meal
from app.apps.rpg.rules.quest.marks import open_ways, way_marks
from app.apps.rpg.rules.settings import party_size as limit
from app.apps.rpg.foundation.state.party_book import active_members, all_members, held_members, member, person
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.foundation.state.bond import own_trust as trust_of

RECRUIT_SUBJECT = "recruit"  # the one recruit subject a person has: joining the hero (party.md, 1)
RECRUIT_WEIGHT = 2
TIE_POINTS, TIES_MOST = -3, -4  # a tie keeps them in place: -3 each, at most -4
HELPED_POINTS = 2
NOT_YOU_BELOW = -15  # their bond would start in ``leaving`` (party.md, 2)
FREE_GREED_MOST = 3  # greed 3 or less comes free; 4 or more asks a wage
GREEDIEST_STEP = 2  # a willing greed-5 person's wage is waived at +2 difficulty
SHIELDED_DAYS = 30  # an attack on someone they shield, seen, closes asking them for this long (party.md, 6)
# A guard on duty, by their role or their day's activity, as whole words: a bodyguard is for hire, and somebody
# "watching the common room" stands no watch.
ON_GUARD = re.compile(r"\b(?:gate-?)?(?:guard(?:s|ing|ian|sman|swoman|smen)?|watch(?:man|woman|men|women)?|sentry|sentries|wardens?)\b")
_ENDED = frozenset({"completed", "failed", "abandoned", "expired"})
REFUSALS = {  # why they won't, for the narrator and the line writer (they say it in their own words)
    "held": "they are held, and can go nowhere until they are free",
    "after_this_is_done": "a quest of yours still needs them here",
    "not_after_that": "not after what you did",
    "not_their_road": "this is not their road",
    "a_story_first": "not before you have seen something through for them",
    "not_you": "they don't trust you enough to travel with you",
    "unwilling": "they don't want to leave what they have here",
    "conversation_ended": "they won't hear another word from you today",
}


def recruit_subject() -> Any:
    """Joining the hero, as the disposition reads it."""
    return Subject(kind="recruit", subject=RECRUIT_SUBJECT, weight=RECRUIT_WEIGHT, about="joining your party")


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(person(simulation, npc_id).get("name")) or npc_id


# -- what keeps them, and what moves them -------------------------------------------------------------------------


def _routine_place(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, str]:
    """Where their day has them now, and doing what, by their routine alone (("", "") with none)."""
    world = _d(_sections.world_model_of(simulation))
    schedule = routines.days_of(simulation).get(npc_id) or []  # their day as it is now, a new job's included
    now = routines.step_index_at(schedule, routines.clock(simulation))
    step = _d(schedule[now]) if now is not None else {}
    place = _s(step.get("location_id"))
    return (place if place in _d(world.get("locations")) else "", _s(step.get("activity")))


def home(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Where a member who leaves goes (party.md, 6): their routine's place now, else where they live in the world."""
    return _routine_place(simulation, npc_id)[0] or _s(person(simulation, npc_id).get("location_id"))


def ties(simulation: Mapping[str, Any], npc_id: str) -> int:
    """What keeps them in place (party.md, 1): a seller at their stall, a guard on duty, someone with a household they
    shield at this place."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    found = 1 if sells(simulation, npc_id) else 0
    from app.apps.rpg.rules.occupation import role_of

    duty = f"{role_of(simulation, npc_id)} {_routine_place(simulation, npc_id)[1]}".casefold()  # their work now
    found += 1 if ON_GUARD.search(duty) else 0
    place = home(simulation, npc_id)
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    shielded_here = [row for row in shields_of(simulation, npc_id, profile_of(simulation, npc_id).shields)
                     if place and row in people and _s(_d(people[row]).get("location_id")) == place]
    return found + (1 if shielded_here else 0)


def helped(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the hero helped them: a gift they remember, or a quest done for them."""
    return any(_s(row.get("event")) in {GIFT, QUEST_DONE} for row in memories_of(simulation, npc_id))


def recruit_points(simulation: Mapping[str, Any], npc_id: str) -> int:
    """The party's own points on willingness to join: ties (-3 each, at most -4) and help (+2, once). A reason they
    share with the hero's quests is the disposition's goal points already, not counted again."""
    return max(TIES_MOST, TIE_POINTS * ties(simulation, npc_id)) + (HELPED_POINTS if helped(simulation, npc_id) else 0)


def _needed_here(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the current step of one of the hero's running quests needs them where they are: a way through talking
    to them, in a guise or not, or giving to them. Giving a quest alone doesn't tie them: the hero who took it up can take them along."""
    return any(_s(condition.get("talk")) == npc_id
               or (bool(condition.get("give") or condition.get("guise")) and _s(condition.get("target")) == npc_id)
               for way in open_ways(simulation) for condition in way.conditions)


def _after_that(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """The hero attacked or threatened them, as they remember it; or attacked or finished someone they shield in
    their sight in the last 30 days (a member who left over it can be asked again after that: party.md, 6)."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    shields = shields_of(simulation, npc_id, profile_of(simulation, npc_id).shields)
    now = today(simulation)
    return any(_s(row.get("event")) in {ATTACKED, THREATENED}
               or (_s(row.get("event")) in {SAW_ATTACK, SAW_KILLING} and shielded(simulation, shields, _s(row.get("subject")))
                   and now - int(row.get("day") or 0) < SHIELDED_DAYS)
               for row in memories_of(simulation, npc_id))


def _comes_in_a_quest(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a quest of the campaign brings them along itself (a way that ``joins`` them), so asking is not the way."""
    return any(_s(_d(row).get("joins")) == npc_id
               for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
               for step in map(_d, _l(quest.get("steps"))) for row in (step, *_l(step.get("any_of"))))


def _story_done(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the hero has seen a story of theirs through: a quest they gave, or the one that is their own. A world whose
    quests bring nobody along (World Forge writes no such way) had nine people who could never be asked."""
    own = _s(person(simulation, npc_id).get("personal_story"))
    return any(_s(quest.get("status")) == "completed"
               and (_s(quest.get("giver_id") or quest.get("offered_by")) == npc_id
                    or bool(own) and _s(quest.get("quest_id") or quest.get("id")) == own)
               for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))))


def refusal(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The party's own refusal, before any willingness (party.md, 1), or "": the first that holds."""
    if npc_id in captives.held(simulation):  # nobody walks out of a cell by joining (stealth-and-intrigue.md, 15)
        return "held"
    if _needed_here(simulation, npc_id):
        return "after_this_is_done"
    if _after_that(simulation, npc_id):
        return "not_after_that"
    asked_of = _s(person(simulation, npc_id).get("recruitable")).casefold()
    if asked_of == "never" or asked_of == "story" and _comes_in_a_quest(simulation, npc_id):
        return "not_their_road"
    if asked_of == "story" and not _story_done(simulation, npc_id):
        return "a_story_first"
    if trust_of(simulation, npc_id) < NOT_YOU_BELOW:
        return "not_you"
    return ""


# -- what they ask ------------------------------------------------------------------------------------------------


def join_level(simulation: Mapping[str, Any]) -> int:
    """The level a new member joins at: one below the hero's, at least 1 (party.md, 5)."""
    level = _d(_sections.player_state_of(simulation)).get("level")
    return max(1, (level if isinstance(level, int) and not isinstance(level, bool) else 1) - 1)


def wage(simulation: Mapping[str, Any], npc_id: str) -> int:
    """A day's wage in copper: ``greed x (1 + level // 4)`` meals, at least one, at the world's meal price; a broker's
    worker's by their grade (guilds-and-fixers.md, 11)."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    meals = max(1, profile_of(simulation, npc_id).trait("greed") * (1 + join_level(simulation) // 4))
    return worker_wage(simulation, npc_id, meals * median_meal(_d(_sections.world_model_of(simulation))))


def recruit_terms(simulation: Mapping[str, Any], npc_id: str, *, waives: bool = False) -> dict[str, Any]:
    """What they ask to join: the first day's wage, their favour item, or a persuade check aimed at the ask; never
    "buy first". ``waives``: a willing person's wage, which the check waives (at +2 difficulty for greed 5)."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    profile = profile_of(simulation, npc_id)
    difficulty = check_difficulty(simulation, npc_id, recruit_subject(), "persuade", profile)
    pay = wage(simulation, npc_id)
    if waives:
        return {"coin": pay, "wage": pay, "waives": True,
                "checks": {"persuade": difficulty + (GREEDIEST_STEP if profile.trait("greed") >= 5 else 0)}}
    found: dict[str, Any] = {"coin": pay, "wage": pay, "checks": {"persuade": difficulty}}
    favour = favour_wanted(simulation, profile)
    if favour:
        found["favour"] = favour
    return found


# -- asking -------------------------------------------------------------------------------------------------------


def joined(simulation: Mapping[str, Any], npc_id: str, *, kind: str = "companion", pay: int = 0,
           joined_for: str = "") -> CompanionJoined:
    """The join of ``npc_id``, as a companion or as a hireling at ``pay`` a day."""
    found = person(simulation, npc_id)
    hired = kind == "hireling"
    level = member_level(int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    return CompanionJoined(npc_id=npc_id, name=_name(simulation, npc_id), role=_s(found.get("role")) or "companion",
                           kind="hireling" if hired else "companion", wage=pay if hired else 0,
                           joined_for=joined_for, joined_at=routines.clock(simulation), limit=limit(simulation),
                           max_hp=member_health(found, level), level=level)


def _greedy(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return profile_of(simulation, npc_id).trait("greed") > FREE_GREED_MOST


def bonded(simulation: Mapping[str, Any], change: CompanionJoined) -> list[StateChange]:
    """A join, and the once-only move it adds to their trust (party.md, 2): a story recruit's for a quest. Somebody
    the hero was leading out travels as one of the party from now on."""
    led = [CaptiveLed()] if captives.led(simulation) == change.npc_id else []
    return [change, *led, joined_bond(change.npc_id, change.name, kind=change.kind, story=bool(change.joined_for))]


def _comes(simulation: Mapping[str, Any], npc_id: str, *, met: Mapping[str, Any] | None = None,
           way: str = "") -> tuple[list[StateChange], str]:
    """How they come: paid, a hireling at their wage; met by the check that waives the wage, free; else as greed has
    it (a met favour or check brings a greedy person at a wage, with no second check)."""
    ways = _d((met or {}).get("ways"))
    pay = int(ways.get("wage") or 0) or wage(simulation, npc_id)
    name = _name(simulation, npc_id)
    waived = bool(way) and way != "coin" and ways.get("waives") is True
    if way == "coin" or (_greedy(simulation, npc_id) and not waived):
        return (bonded(simulation, joined(simulation, npc_id, kind="hireling", pay=pay)),
                f"{name} joins your party for a wage.")
    return bonded(simulation, joined(simulation, npc_id)), f"{name} joins your party."


def join(simulation: Mapping[str, Any], npc_id: str, *, revision: int = 0) -> RequestOutcome:
    """The hero asks ``npc_id`` to join (party.md, 1)."""
    name = _name(simulation, npc_id)
    present = set(_l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")))
    row = member(simulation, npc_id)
    if row is not None and _s(row.get("kind")) == "hireling" and row.get("offer_made") is True:
        # the hireling's offer to stay without pay, taken up (party.md, 2)
        return RequestOutcome([CompanionKindChanged(npc_id=npc_id, kind="companion")],
                              [f"{name} stays with you, unpaid now, as a companion."])
    if row is not None and _s(row.get("waiting_at")):  # asked to come again (party.md, 3)
        from app.apps.rpg.rules.party.orders import come_back

        return come_back(simulation, npc_id)
    if row is not None:
        return RequestOutcome(lines=[f"{name} already travels with you."], refused=True, minutes=0)
    if npc_id not in present:
        return RequestOutcome(lines=[f"{name} is not here to ask."], refused=True, minutes=0)
    from app.apps.rpg.rules.intrigue.gate import only_knows

    if stranger := only_knows(simulation, npc_id):  # nobody joins somebody who isn't there (stealth-and-intrigue.md, 7)
        return RequestOutcome(lines=[stranger], refused=True, minutes=0)
    if len(active_members(simulation)) >= limit(simulation):  # party_full: no turn; waiting members don't count
        return RequestOutcome(lines=[f"Your party is full; {name} cannot join it."], refused=True, minutes=0)
    why = refusal(simulation, npc_id)
    if why == "held":
        return _refused(name, why)
    held = asks.unresolved_ask(simulation, npc_id, RECRUIT_SUBJECT)
    if held.get("status") == "met":  # met while the party was full, or while they were held: they come now
        came, line = _comes(simulation, npc_id, met=held, way=_s(held.get("met_by")))
        return RequestOutcome([AskGranted(ask_id=_s(held.get("ask_id"))), *came], [line])
    if why:
        return _refused(name, why)
    subject = recruit_subject()
    decision = decide(simulation, npc_id, subject)
    if decision.answer == "brush":
        return _refused(name, "conversation_ended")
    if decision.answer == "cannot":
        return RequestOutcome(lines=[f"{name} is not here to ask."], refused=True, minutes=0)
    if decision.answer == "refuse":
        return _refused(name, "unwilling")
    if decision.answer == "give":
        if not _greedy(simulation, npc_id):
            closed = ([AskClosed(ask_id=decision.close_not_needed, reason="not_needed")]
                      if decision.close_not_needed else [])
            came, line = _comes(simulation, npc_id)
            return RequestOutcome([*closed, *came], [line])
        if held:  # willing, and the wage stands as asked
            return _asking(simulation, name, held, [])
        terms = recruit_terms(simulation, npc_id, waives=True)
        return _asking(simulation, name, {"ways": terms}, asks.made(simulation, npc_id, subject, terms, revision=revision))
    if decision.ask:  # an open ask keeps its terms
        return _asking(simulation, name, decision.ask, [])
    terms = recruit_terms(simulation, npc_id)
    return _asking(simulation, name, {"ways": terms}, asks.made(simulation, npc_id, subject, terms, revision=revision))


def _refused(name: str, why: str) -> RequestOutcome:
    """A refusal: a told turn with no change and no terms; they say why in their own words."""
    return RequestOutcome(lines=[f"{name} won't join you: {REFUSALS[why]}."])


def _asking(simulation: Mapping[str, Any], name: str, row: Mapping[str, Any],
            made: list[StateChange]) -> RequestOutcome:
    """Their terms, said in the world's own money: what coin buys is a day of theirs, and the next is a wage too."""
    ways = _d(row.get("ways"))
    wage_said = f"{coins(int(ways.get('wage') or ways.get('coin') or 0), simulation)} a day"
    if ways.get("waives"):
        line = f"{name} will come, for a wage of {wage_said}, unless you can talk them out of it."
    else:
        favour = _s(_d(ways.get("favour")).get("name"))
        said = [f"for a wage of {wage_said}", *([f"if you bring them {favour}"] if favour else []),
                *(["if you can convince them"] if _d(ways.get("checks")) else [])]
        line = f"{name} would come with you {', or '.join(said)}."
    return RequestOutcome(made, [line])


def leave(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    companion = member(simulation, npc_id)
    name = _name(simulation, npc_id)
    if companion is None:
        return RequestOutcome(lines=[f"{name} is not in your party."], refused=True, minutes=0)
    if npc_id in held_members(simulation):  # nobody leaves while held (stealth-and-intrigue.md, 15)
        return RequestOutcome(lines=[f"{name} is held."], refused=True, minutes=0)

    if abed(simulation, npc_id):  # disease-and-medicine.md, section 8
        return RequestOutcome(lines=[f"{name} is gravely ill: you can't send them away like this. They could wait here, "
                                     "in bed."], refused=True, minutes=0)
    return RequestOutcome([CompanionLeft(npc_id=npc_id, reason="dismissed", home_id=home(simulation, npc_id))],
                          [f"{_s(companion.get('name')) or name} leaves your party."])


# -- the consequence step -----------------------------------------------------------------------------------------


def _room(simulation: Mapping[str, Any]) -> int:
    return limit(simulation) - len(active_members(simulation))


def recruits_met(simulation: Mapping[str, Any], applied: Sequence[StateChange],
                 whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """Open asks to join that the turn met: its payment (``ask:<id>``), a check aimed at the ask that didn't fail, or
    the favour item given to the person. Each is met, and its person comes if the party has room and nobody holds them
    (else the ask waits, met, for the next time the hero asks). One ask met once; by the order of the turn's changes. Nobody comes with
    somebody they take for a stranger: the ask stays open (stealth-and-intrigue.md, 7)."""
    now = routines.clock(simulation)
    found: list[tuple[str, str]] = []
    for change in applied:
        if isinstance(change, PurseChanged) and change.reason.startswith(asks.PAY_REASON) and change.delta_copper < 0:
            found.append((change.reason.removeprefix(asks.PAY_REASON), "coin"))
        elif isinstance(change, CheckResolved) and change.ask_id and change.band != "failure":
            found.append((change.ask_id, change.kind))
        elif isinstance(change, ItemRemoved) and change.to_npc:
            held = asks.unresolved_ask(simulation, change.to_npc, RECRUIT_SUBJECT)
            if _s(_d(_d(held.get("ways")).get("favour")).get("item")) == change.item_id:
                found.append((_s(held.get("ask_id")), "favour"))
    changes: list[StateChange] = []
    lines: list[str] = []
    room = _room(simulation)
    met: set[str] = set()
    not_free = captives.held(simulation) if found else {}
    for ask_id, way in found:
        row = asks.ask(simulation, ask_id)
        if _s(row.get("kind")) != "recruit" or row.get("status") != "open" or asks.why_dead(simulation, row) \
                or ask_id in met:
            continue
        met.add(ask_id)
        npc_id = _s(row.get("npc_id"))
        if takes_for_another(simulation, npc_id, whom):
            continue
        changes += show_first(simulation, npc_id, whom)
        changes.append(AskMet(ask_id=ask_id, way=way, met_at=now))
        if room > 0 and npc_id not in not_free and member(simulation, npc_id) is None:
            came, line = _comes(simulation, npc_id, met=row, way=way)
            changes += [AskGranted(ask_id=ask_id), *came]
            lines.append(line)
            room -= 1
    return changes, lines


def join_consequences(simulation: Mapping[str, Any], applied: Sequence[StateChange],
                      whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """What the turn's quests mean for the party (``simulation`` as the turn leaves it): a step done through a way
    that ``joins`` someone brings them as a story recruit; a quest ended sends home its story recruits who aren't
    friends by now (``story_done``)."""
    changes: list[StateChange] = []
    lines: list[str] = []
    room = _room(simulation)
    coming: set[str] = set()
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    for change in applied:
        if not isinstance(change, QuestStepCompleted):
            continue
        npc_id = _joins(simulation, change)
        if npc_id and npc_id in people and room > 0 and npc_id not in coming and member(simulation, npc_id) is None \
                and npc_id not in captives.held(simulation):
            changes += show_first(simulation, npc_id, whom)
            changes += bonded(simulation, joined(simulation, npc_id, joined_for=change.quest_id))
            lines.append(f"{_name(simulation, npc_id)} joins your party.")
            coming.add(npc_id)
            room -= 1
    ended = {change.quest_id for change in applied if isinstance(change, QuestStatusChanged) and change.status in _ENDED}
    held = held_members(simulation)  # asked when they are free again (stealth-and-intrigue.md, 15)
    freed = {change.npc_id for change in applied if isinstance(change, CaptiveFreed)}
    over = {_s(row.get("quest_id") or row.get("id")) for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
            if _s(row.get("status")) in _ENDED} if freed else set()
    for row in all_members(simulation):
        npc_id = _s(row.get("npc_id"))
        if npc_id in held:
            continue
        done = ended | over if npc_id in freed else ended
        if done and _s(row.get("joined_for")) in done and trust_of(simulation, npc_id) < FRIEND:
            changes.append(CompanionLeft(npc_id=npc_id, reason="story_done", home_id=home(simulation, npc_id)))
            lines.append(f"{_s(row.get('name')) or npc_id} says goodbye: what they came for is done.")
    return changes, lines


def _joins(simulation: Mapping[str, Any], change: QuestStepCompleted) -> str:
    """The person whom the way a step was done through ``joins`` to the party, or ""."""
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        if _s(quest.get("quest_id") or quest.get("id")) != change.quest_id:
            continue
        step = next((_d(row) for row in _l(quest.get("steps")) if _s(_d(row).get("id")) == change.step_id), {})
        return _s(way_marks(step, change.branch or 0).get("joins")) if step else ""
    return ""


__all__ = ["HELPED_POINTS", "RECRUIT_SUBJECT", "RECRUIT_WEIGHT", "REFUSALS", "home", "join", "join_consequences",
           "join_level", "joined", "leave", "recruit_points", "recruits_met", "recruit_subject", "recruit_terms", "refusal", "ties",
           "wage"]

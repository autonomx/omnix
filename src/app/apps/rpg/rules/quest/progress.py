"""Quests of several steps, with branches, deadlines and failure (RQ-5.4; docs/rpg/design/quests.md).

A world may author a quest's ``steps``: stages done in order, each a set of conditions that must all hold, or
``any_of`` alternatives (the branches: either way completes the stage; one written ``{"all_of": [...], "told": ...}``
says what came of it, told when it is taken). A condition is one of ``reach`` a place,
``talk`` to someone (with ``about``: about what the step asks, which the reading judges by meaning and names as the
step it answers, EV-3), ``hold`` an item, ``defeat`` a creature (``count`` of them), pass a ``check`` (its kind, and
a target when named), have a ``companion`` (someone named, or ``anyone``) in the party, ``give`` an item to someone
(``target``, when named), have a world ``fact`` hold a ``value``, or be thought of by someone (``regard``) at least
``at_least`` (dynamic-quests.md, 8). Progress is judged after every turn, against the campaign as the turn leaves it and the turn's
own changes: a stage done advances the quest, the last one completes it and pays its rewards. A quest with a
``deadline_hours`` fails when the time since it was taken up runs out, and its giver trusts the hero less; so does one
whose open step can be done only with somebody who is dead (Q-838). A quest
with no steps advances by its places, as before (``arrival.py``). Pure: it returns the changes.
"""
from __future__ import annotations

import re
from typing import Any, Container, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.rules.broker_ladder import member_at
from app.apps.rpg.rules.consequences import quest_open
from app.apps.rpg.rules.direction import allows, counted
from app.apps.rpg.rules.interactions.gear_items import definition_id_of, made_once, make, unmade
from app.apps.rpg.foundation.state.changes import (
    CheckResolved, CombatAdvanced, DialogueExchanged, FactClaimed, FactSet, ItemPickedUp, ItemRemoved, PersonDelivered, PurseChanged,
    QuestOffered, QuestProgressed, QuestStatusChanged, QuestStepCompleted, RegardChanged, StateChange,
)
from app.apps.rpg.rules import later, routines, spots
from app.apps.rpg.rules import conduct_marks
from app.apps.rpg.rules.intrigue.captives import was_freed
from app.apps.rpg.rules.intrigue.quests import spoken_to_as, stays, too_late, won_t_come
from app.apps.rpg.rules.quest import director, promises, story
from app.apps.rpg.rules.quest.due import due_at, due_told
from app.apps.rpg.rules.quest.layers import kept_from_giver
from app.apps.rpg.rules.quest.marks import one_act, way_marks, way_row, went_with_a_way
from app.apps.rpg.rules.wording import stopped
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.politics_book import ambushed
from app.apps.rpg.foundation.state.party_book import personal_stories as reserved

FAILED_REGARD = -10  # a quest failed costs its giver's trust (quests.md)
# The statuses a quest runs in: set aside by the player, it still runs, for the world keeps going (Q-19).
_RUNNING = frozenset({"active", "inactive"})
ANYONE = "anyone"  # a ``companion`` condition any companion meets
DONE_REGARD = 10  # and one done earns it (the playtest: the captain's contract finished, her regard unmoved)


def giver_thanks(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[StateChange]:
    """The regard a finished quest earns from whoever gave it, when they are one of the world's people."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    giver = _s(quest.get("giver_id") or quest.get("offered_by"))
    if giver not in people or promises.names(quest, person=giver):  # what it pays says itself how much more they trust
        return []
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    return [RegardChanged(npc_id=giver, name=_s(_d(people[giver]).get("name")) or giver, delta=DONE_REGARD,
                          reason=f"completed:{quest_id}")]


def giver_failed(simulation: Mapping[str, Any], quest: Mapping[str, Any], why: str) -> list[RegardChanged]:
    """The regard a quest ended unfinished costs whoever gave it (``FAILED_REGARD``), when they are one of the world's
    people: failed, abandoned, or withdrawn by a broker (guilds-and-fixers.md, 6). Each ending calls it once."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    giver = _s(quest.get("giver_id") or quest.get("offered_by"))
    if giver not in people:
        return []
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    return [RegardChanged(npc_id=giver, name=_s(_d(people[giver]).get("name")) or giver, delta=FAILED_REGARD,
                          reason=f"{why}:{quest_id}")]


def victories(applied: Sequence[StateChange]) -> dict[str, int]:
    """The creatures this turn's won fight felled, by their bestiary id."""
    felled: dict[str, int] = {}
    for change in applied:
        combat = change.combat_state if isinstance(change, CombatAdvanced) else {}
        if combat.get("ended_reason") != "enemy_side_defeated":
            continue
        for row in _d(combat.get("participants")).values():
            row = _d(row)
            if _s(row.get("side")) == "enemy" and _s(row.get("kind")) != "person" and int(row.get("hp") or 0) <= 0:
                key = _s(row.get("definition_id"))
                felled[key] = felled.get(key, 0) + 1
    return felled


def step_address(quest_id: str, step_id: str, way: int) -> str:
    """How a reading names the step a line answers, and the way of it (EV-3)."""
    return f"{quest_id}|{step_id}|{way}"


def _is_given(condition: Mapping[str, Any], change: ItemRemoved) -> bool:
    """Whether this item, handed over, is what a ``give`` asks for, to whom it asks; one that has to be made for the
    quest (``made_for``) is only the piece whose id ends in it (professions.md, 9)."""
    target, made_for = _s(condition.get("target")), _s(condition.get("made_for"))
    if made_for and not change.item_id.endswith(f"!{made_for}"):
        return False
    return bool(change.to_npc and _s(condition.get("give")) in {change.definition_id, change.item_id} - {""}
                and (not target or change.to_npc == target))


def given_for_a_quest(simulation: Mapping[str, Any], applied: Sequence[StateChange], change: ItemRemoved) -> bool:
    """Whether an item handed over this turn is one a quest asked for: by a step the turn completed, or by the one a
    quest under way is now at (the rest of the way may still be to do). Both count: a gift may complete one step by the
    regard it earns and be what the next one asks for."""
    done: dict[str, set[str]] = {}
    for step_done in applied:
        if isinstance(step_done, QuestStepCompleted):
            done.setdefault(step_done.quest_id, set()).add(step_done.step_id)
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        completed = done.get(_s(quest.get("quest_id") or quest.get("id")), set())
        asking = [step for step in steps if _s(step.get("id")) in completed]
        if quest.get("status") in _RUNNING:
            stage = int(_d(quest.get("progress")).get("stage") or 0)
            asking += steps[stage:stage + 1]
        if any((condition.get("give") and _is_given(condition, change))
               or (condition.get("hold") and _handed(way, [change], _s(condition["hold"])))
               for step in asking for way, _ in step_ways(step) for condition in way):
            return True
    return False


def _handed(way: Sequence[Mapping[str, Any]], applied: Sequence[StateChange], wanted: str) -> dict[str, int]:
    """How many of ``wanted`` the hero handed this turn to each person this way has them speak to. A step to bring a
    thing to someone is written ``hold`` it and ``talk`` to them, and handing it over is the bringing: without this,
    the thing left the pack and the step could never be done (the Vesper playthrough: a frame brought to Brother
    Static, who took it and still waited for it)."""
    people = {_s(condition.get("talk") or (condition.get("give") and condition.get("target")))
              for condition in way} - {""}
    handed: dict[str, int] = {}
    for change in applied:
        if (isinstance(change, ItemRemoved) and change.to_npc in people
                and wanted in {change.definition_id, change.item_id} - {""}):
            handed[change.to_npc] = handed.get(change.to_npc, 0) + change.quantity
    return handed


def _holds(condition: Mapping[str, Any], simulation: Mapping[str, Any], applied: Sequence[StateChange],
           counts: Mapping[str, int], address: str = "", gated: bool = False,
           way: Sequence[Mapping[str, Any]] = (), whom: Any = None, bought: bool = False) -> bool:
    if condition.get("reach"):
        return routines.hero_location(simulation) == _s(condition["reach"])
    if condition.get("talk"):
        # ``about``: the step asks something particular of them (asking the innkeeper about the weather is not asking
        # about the rumor): the line answers it when its reading named this step and way, and the plan accepted it
        # (EV-3; no word of the line is matched). A way that needs the person's help (``needs``, real-people.md, 3)
        # holds only on an exchange that carries its address, which the dialogue plan carries only when the person
        # gives, it is arranged, or their ask was met: never on "hello".
        if bought:
            return True  # its price paid, or its holder talked round: the thing changes hands with it (_settled)
        about = [_s(word) for word in (_l(condition.get("about")) or [condition.get("about")]) if _s(word)]
        if not gated and any(_s(condition["talk"]) in _handed(way, applied, _s(row["hold"]))
                             for row in way if row.get("hold")):
            return True  # what the step has the hero bring them, put in their hands, says what it is about
        return any(isinstance(change, DialogueExchanged) and change.npc_id == _s(condition["talk"])
                   and (not (about or gated) or change.step == address)
                   for change in applied)
    if condition.get("guise"):  # said to them while they took the hero for one of these (stealth-and-intrigue.md, 7)

        return spoken_to_as(simulation, applied, _s(condition["guise"]), _s(condition.get("target")), whom)
    if condition.get("freed"):  # one of the world's captives, got out alive (section 15)

        return was_freed(simulation, _s(condition["freed"]))
    if condition.get("hold"):  # ``count``: so many of it at least (a hauled load, world-economy.md 13)
        wanted = _s(condition["hold"])
        held = sum(max(1, int(_d(item).get("qty") or _d(item).get("quantity") or 1))
                   for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))
                   if wanted in {definition_id_of(_d(item)), _s(_d(item).get("item_id") or _d(item).get("id"))})
        held += sum(_handed(way, applied, wanted).values())
        return held >= max(1, int(condition.get("count") or 1))
    if condition.get("defeat"):
        return counts.get(_s(condition["defeat"]), 0) >= max(1, int(condition.get("count") or 1))
    if condition.get("companion"):
        party, who = routines.companions(simulation), _s(condition["companion"])
        return bool(party) if who == ANYONE else who in party
    if condition.get("check"):
        # ``about``: a try made for this quest, as its reading said; hiding from the watch escorts no cart.
        target, meant = _s(condition.get("target")), address.partition("|")[0] if condition.get("about") else ""
        return any(isinstance(change, CheckResolved) and change.kind == _s(condition["check"])
                   and change.band != "failure" and (not target or change.target_id == target)
                   and (not meant or change.subject == meant) for change in applied)
    if condition.get("give"):  # handed to someone this turn: to ``target`` when it names them (dynamic-quests.md, 8)
        return any(isinstance(change, ItemRemoved) and _is_given(condition, change) for change in applied)
    if condition.get("deliver_person"):  # a wanted person taken in to the law, or claimed (crime-and-law.md, 14)
        return any(isinstance(change, PersonDelivered) and change.npc_id == _s(condition["deliver_person"])
                   for change in applied)
    if condition.get("fact"):  # a world fact holds a value (true when none is named)
        wanted = condition.get("value", True)
        return _d(_d(_sections.world_facts_of(simulation)).get(_s(condition["fact"]))).get("value") == wanted
    if condition.get("regard"):  # the person thinks at least this well of the hero
        relation = _d(_d(simulation.get("relationship_state")).get(_s(condition["regard"])))
        return int(relation.get("trust") or relation.get("score") or 0) >= int(condition.get("at_least") or 0)
    if condition.get("report"):  # reported to a broker this turn, for this job (guilds-and-fixers.md, 8)
        return any(getattr(change, "type", "") == "broker_report_requested"
                   and getattr(change, "broker_id", "") == _s(condition["report"])
                   and (not _s(condition.get("job")) or getattr(change, "job_id", "") == _s(condition["job"]))
                   for change in applied)
    if condition.get("member"):  # a member of a broker, at a grade or above (guilds-and-fixers.md, 14)

        return member_at(simulation, _s(condition["member"]), _s(condition.get("grade")))
    if condition.get("ambush"):  # a patrol of an occupied place's garrison, beaten for this quest (politics.md, 14)

        return ambushed(simulation, _s(condition.get("quest"))) is True
    return False


def _settled(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> set[str]:
    """The addresses of the ways whose ask this turn met, by the coin paid for it or by a check that carried. A way
    that hands a thing over is done with that: the hero who pays for a sealed copy is given it, with no second line."""
    rows = _d(_sections.npc_asks_of(simulation))
    met = {_s(change.subject) for change in applied if isinstance(change, CheckResolved) and change.band != "failure"}
    for change in applied:
        if isinstance(change, PurseChanged) and change.reason.startswith("ask:") and change.delta_copper < 0:
            met.add(_s(_d(rows.get(change.reason.removeprefix("ask:"))).get("subject")))
    return met - {""}


def _brought(simulation: Mapping[str, Any], quest: Mapping[str, Any], step: Mapping[str, Any],
             applied: Sequence[StateChange]) -> set[int]:
    """The one way of a story's step taken by handing over what it is about: a thing the story itself gave the hero, put
    in the hands of the person the way has them speak to of it. "Take the writ back to Odalys" asked for a word about the
    writ, and the writ given to her did nothing but leave the pack (the Hollowmere playtest). A way that waits for what
    somebody asks in return (``needs``) isn't taken so, but by the quest's own giver, who asks nothing."""
    if quest.get("story") is not True:
        return set()
    own = {_s(item) for row in _l(quest.get("steps")) for index in range(len(step_ways(_d(row))))
           for item in _l(way_row(_d(row), index).get("gives"))}
    names = {_s(_d(row).get("id")): _s(_d(row).get("name")) for row in _l(_d(_sections.world_model_of(simulation)).get("items"))}
    handed = {(change.to_npc, word) for change in applied if isinstance(change, ItemRemoved) and change.to_npc
              for item in {change.item_id, change.definition_id} & own for word in re.findall(r"\w+", names.get(item, "").casefold())}
    found = {index for index, way, _ in hero_ways(simulation, step) for condition in way if condition.get("talk")
             and (not way_marks(step, index).get("needs") or _s(condition["talk"]) == _s(quest.get("giver_id")))
             and any((_s(condition["talk"]), _s(word).casefold()) in handed for word in _l(condition.get("about")))}
    return found if len(found) == 1 else set()


def _comes_to(simulation: Mapping[str, Any], npc_id: str, place: str) -> bool:
    """Whether anything takes this person to a place: they live there, their day or the world's facts bring them, or
    they travel with the hero."""
    from app.apps.rpg.rules.consequences import moved_people

    if npc_id in routines.companions(simulation):
        return True
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    day = [_s(_d(step).get("location_id")) for step in routines.person_day(simulation, npc_id)]
    return place in {_s(person.get("location_id")), moved_people(simulation).get(npc_id, ("", ""))[0], *day}


def _where_they_are(simulation: Mapping[str, Any], way: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A way that has the hero speak with somebody, try something on them or hand them a thing at a place nothing ever
    takes them to, without the place: it is done where they are. Its writer put them elsewhere, and the way could never
    be taken (the Hollowmere playtest: a camp's foreman to be spoken with at the camp, who lived on the stair below it;
    a runner to be pressed on a stair, who ran his papers in the hall above it)."""
    if not any(condition.get("reach") for condition in way):
        return way
    known = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    people = {_s(condition.get("talk") or ((condition.get("check") or condition.get("give")) and condition.get("target")))
              for condition in way} & set(known)
    return [condition for condition in way if not condition.get("reach")
            or all(_comes_to(simulation, person, _s(condition["reach"])) for person in people)]


def _only_waits(way: Sequence[Mapping[str, Any]]) -> bool:
    """Whether a way asks only where the hero is and what they have: nothing they do on the turn itself."""
    return not any(condition.get(kind) for condition in way
                   for kind in ("talk", "check", "give", "defeat", "guise", "freed", "deliver_person", "report", "ambush"))


def step_ways(step: Mapping[str, Any]) -> list[tuple[list[dict[str, Any]], str]]:
    """A step's ways to be done: each the conditions that must all hold, and what is told when it is taken. What a way
    asks twice of one person it asks once (``marks.one_act``), in a story written before that was checked too."""
    if _l(step.get("any_of")):
        ways = []
        for way in _l(step["any_of"]):
            if isinstance(way, list):
                ways.append(([_d(row) for row in way], ""))
            elif isinstance(way, Mapping) and "all_of" in way:  # a way with its own telling
                ways.append((one_act(way, [_d(row) for row in _l(way.get("all_of"))]), _s(way.get("told"))))
            else:
                ways.append(([_d(way)], ""))
        return ways
    return [(one_act(step, [_d(row) for row in _l(step.get("all_of") or step.get("conditions"))]), _s(step.get("told")))]


def asked_at(simulation: Mapping[str, Any]) -> dict[str, set[str]]:
    """Where the hero's quests under way have people found: person -> the places the first step still to do that names
    them has them at (the open one, or a later one: a story has somebody in the cells before it asks for them). A game
    master's earlier move doesn't keep them from it (``routines.beat_moves``; the Hollowmere playtest: a man the story had in the gate
    cells, sent to the road two days before it was written)."""
    found: dict[str, set[str]] = {}
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        if quest.get("status") not in _RUNNING:
            continue
        stage, named = int(_d(quest.get("progress")).get("stage") or 0), set[str]()
        for step in _l(quest.get("steps"))[stage:]:
            before = set(named)
            for way, _ in step_ways(_d(step)):
                people = {_s(row.get("talk") or ((row.get("check") or row.get("give")) and row.get("target")))
                          for row in way} - {"", "anyone"}
                places = {_s(row["reach"]) for row in way if row.get("reach")}
                for person in people - before if places else ():
                    found.setdefault(person, set()).update(places)
                    named.add(person)
    return found


def asked_for(simulation: Mapping[str, Any]) -> set[str]:
    """Everybody the hero's quests under way still have a talk, a check or a gift for."""
    found: set[str] = set()
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        if quest.get("status") in _RUNNING:
            for step in _l(quest.get("steps"))[int(_d(quest.get("progress")).get("stage") or 0):]:
                found |= {_s(row.get("talk") or ((row.get("check") or row.get("give")) and row.get("target")))
                          for way, _ in step_ways(_d(step)) for row in way}
    return found - {"", "anyone"}


def hero_ways(simulation: Mapping[str, Any], step: Mapping[str, Any]) -> list[tuple[int, list[dict[str, Any]], str]]:
    """The ways of a step open to this hero, each with its place in the step's whole list (``step_address`` finds a way
    by it): every one, but those marked for a conduct that isn't theirs (conduct-and-character.md, 5), and those a
    choice made earlier in the story has closed (``left_behind``). Whatever asks what can be done now asks this;
    ``step_ways`` is for what looks back at a way taken, or ahead."""
    ways = [(index, _where_they_are(simulation, conditions), told) for index, (conditions, told) in enumerate(step_ways(step))
            if conduct_marks.open_to(simulation, way_marks(step, index).get(conduct_marks.MARK))]
    closed = {index: gone for index, conditions, _ in ways if (gone := left_behind(simulation, step, conditions))}
    if ways and len(closed) == len(ways):  # the choices made left nothing to go on by: then none of them is asked for
        left = [(index, [row for row in conditions if row not in closed[index]], told) for index, conditions, told in ways
                if not any(row.get("give") for row in closed[index])]  # what isn't there can't be handed over, though
        return left or ways
    return [way for way in ways if way[0] not in closed]


def left_behind(simulation: Mapping[str, Any], step: Mapping[str, Any],
                conditions: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The story's own facts a way asks for that nothing can set any more, and its things that can't be had any more
    (``marks.went_with_a_way``): a way of an earlier step the hero didn't take would have. Not one a beat of the opposition or a failed try at this step may still bring. The Hollowmere playtest:
    the log told the hero to ask Tamsin about the well, a card sent them to her, and only who had taken another way
    two steps before could have had an answer."""
    unmet = [row for row in conditions if (row.get("fact") or row.get("hold") or row.get("give"))
             and not _holds({"hold": row["give"]} if row.get("give") else row, simulation, (), {})]
    if not unmet:
        return []
    running = [quest for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
               if quest.get("story") is True and quest.get("status") in _RUNNING]
    gone = [row for row in unmet if not row.get("fact") and any(
        went_with_a_way(simulation, quest, step, _s(row.get("hold") or row.get("give"))) for quest in running)]
    unmet = [row for row in unmet if row.get("fact")]
    stories = [f"quest:{_s(quest.get('quest_id'))}:" for quest in running]
    beats = [beat for _, goal in routines.goals(simulation) for beat in map(_d, _l(goal.get("beats")))]
    tries = [_d(_d(way).get("on_failure")) for way in _l(step.get("any_of")) or [step]]
    may_come = {(_s(_d(row).get("fact")), _d(row).get("value", True)) for giving in (*beats, *tries) for row in _l(giving.get("sets"))}
    return gone + [row for row in unmet if (_s(row["fact"]), row.get("value", True)) not in may_come
                   and any(_s(row["fact"]).startswith(own) and _s(row["fact"]) != story.revealed_fact(own[len("quest:"):-1]) for own in stories)]


_CHOICE = re.compile(r"\s*(?:choose|decide)\b", re.IGNORECASE)


def step_is_a_choice(simulation: Mapping[str, Any], step: Mapping[str, Any], *, last: bool = False) -> bool:
    """Whether a step waits for the hero to say what they choose: its words ask it ("Choose to stop or aid the
    gambit"), or it has several ways by talk, each with its own telling. Then only a line that says the choice does
    it; asking about the quest is talk (the Hollowmere playtest: the card "Ask Vosk about The Fork and the Floor"
    chose for the hero, and the quest was over). ``last``: it is the last of a story's act (``ends_an_act``), whose ways
    end it differently whatever they ask: "Ask Maren about The Cups at the Sump" had the boat unloaded, and nothing
    said that the cups could be turned over first. Two people the hero could ask what they know are no sides to choose
    between: "hear Imke out" or "ask Pell at the gate" was called a choice, and her card never did the step."""
    if _CHOICE.match(_s(step.get("summary"))):
        return True
    ways = [(telling, any(condition.get("talk") for condition in way), _s(way_row(step, index).get("needs")) == "information")
            for index, way, telling in hero_ways(simulation, step) if telling]
    told = [telling for telling, talked, _ in ways if talked or last and any(by_talk for _, by_talk, _ in ways)]
    return len(set(told)) > 1 and (last or not all(asks for _, talked, asks in ways if talked))


def only_the_try_is_left(simulation: Mapping[str, Any], way: Sequence[Mapping[str, Any]]) -> bool:
    """Whether a way that tries something on someone waits for that alone: what else it asks, a thing held or a place
    stood at, holds already."""
    rest = [condition for condition in way if not condition.get("check")]
    return len(rest) < len(way) and all((condition.get("hold") or condition.get("reach")) and _holds(condition, simulation, (), {})
                                        for condition in rest)


def ends_an_act(quest: Mapping[str, Any]) -> bool:
    """Whether a story's quest stands at the last step it has."""
    return quest.get("story") is True and int(_d(quest.get("progress")).get("stage") or 0) == len(_l(quest.get("steps"))) - 1


class QuestNotice(str):
    """A quest's progress in the game's own words ("…, step done: … Next: …", "Quest complete: …"): the narrator and
    the journal are told it, and the turn's What changed card shows it, so the chat's story leaves it out
    (docs/rpg/design/storytelling.md, 4)."""

    __slots__ = ()


def _for_this(quest_id: str, simulation: Mapping[str, Any], applied: Sequence[StateChange],
              used: Sequence[StateChange]) -> list[StateChange]:
    """The turn's changes as one quest may count them: a try does one quest's step, not every step that asks for a try
    of its kind at the place (lying for one account opened another quest's vault too). It is for the quest the line
    named (``CheckResolved.subject``), else for the first that asks; ``used`` are those an earlier quest counted."""
    asking = asked_here(simulation)
    return [change for change in applied
            if not isinstance(change, CheckResolved)
            or not (any(change is row for row in used)
                    or change.subject != quest_id and change.kind in asking.get(change.subject, ("", ()))[1])]


def so_far(quest: Mapping[str, Any], counts: Mapping[str, Any], felled: Container[str] | None = None) -> str:
    """How far a quest's open step has got, when it counts and is part done: "1 of 3 so far" ("": nothing to count, or
    none yet). ``felled``: only a count of these."""
    steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
    for part in map(_d, _l(_d(steps[stage]).get("all_of")) if 0 <= stage < len(steps) else ()):
        foe, wanted = _s(part.get("defeat")), int(part.get("count") or 1)
        if 0 < int(counts.get(foe) or 0) < wanted and (felled is None or foe in felled):
            return f"{int(counts[foe])} of {wanted} so far"
    return ""


def quest_progress(simulation: Mapping[str, Any], applied: Sequence[StateChange],
                   rewards: Any, whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """What this turn did to the hero's stepped quests: stages done, quests completed (``rewards(quest)`` pays
    them) or failed, and how to say it. ``whom``: whom each person took the hero for; a way whose person would come
    with the hero isn't taken while they think the hero somebody else (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.intrigue.as_seen import has_dealt

    changes: list[StateChange] = []
    lines: list[str] = []
    felled, settled = victories(applied), _settled(simulation, applied)
    now = routines.clock(simulation)
    facts = _story_facts(simulation)
    turn = applied  # the whole turn's changes
    used: list[StateChange] = []  # and the tries an earlier quest's step counted
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        waiting = quest.get("story") is True and quest.get("status") == "awaiting_chapter"
        if not steps or (quest.get("status") not in _RUNNING and not waiting) or not quest_id:
            continue
        title = _s(quest.get("title")) or quest_id
        failed, late = _failed(quest, now, facts)
        failed = failed or ("" if waiting else too_late(simulation, quest, steps))
        if failed:
            # a deadline that passed while its next chapter was awaited was nobody's to keep (conduct-and-character.md, 3)
            _fail(simulation, quest, facts, failed, changes, lines, cause="time" if late and not waiting else "")
            continue
        if waiting:  # its next chapter is being written: only its deadlines and failure run (section 5)
            continue
        progress = _d(quest.get("progress"))
        applied = _for_this(quest_id, simulation, turn, used)
        stage = int(progress.get("stage") or 0)
        counts = {key: int(value) for key, value in _d(progress.get("counts")).items()}
        for key, amount in felled.items():
            counts[key] = counts.get(key, 0) + amount
        if counts != {key: int(value) for key, value in _d(progress.get("counts")).items()}:
            changes.append(QuestProgressed(quest_id=quest_id, counts=counts))
        first = stage
        branches = _l(progress.get("branches"))  # with this turn's: a reward may be for whoever took a way
        while stage < len(steps):
            ways = step_ways(steps[stage])
            step_id = _s(steps[stage].get("id"))
            gated = [bool(way_marks(steps[stage], index).get("needs")) for index in range(len(ways))]
            bought = {index for index in range(len(ways)) if step_address(quest_id, step_id, index) in settled
                      and _l(way_row(steps[stage], index).get("gives"))} | _brought(simulation, quest, steps[stage], applied)
            branch, staying, fell_to = None, "", False
            for index, way, telling in hero_ways(simulation, steps[stage]):
                if quest.get("story") is True and stage > first and telling and _only_waits(way):
                    continue  # told as something the hero does, so it is not done by the act that opened it
                if way and all(_holds(condition, simulation, applied, counts,
                                      step_address(quest_id, step_id, index), gated[index], way, whom, index in bought)
                               for condition in way):
                    if held := stays(simulation, steps[stage], index, whom):
                        staying = staying or held
                        continue
                    branch = index
                    break
            if branch is None:
                if staying and has_dealt(simulation, applied, staying):
                    lines.append(won_t_come(simulation, staying))
                if stage == first and quest.get("story") is True:  # a failed check of the stage's fails forward
                    fell, said_fell = _failed_forward(quest, steps[stage], simulation, applied, counts, whom)
                    changes.extend(fell)
                    lines.extend(said_fell)
                    branch = _fell_to(steps[stage], fell)
                    fell_to = branch is not None
            if branch is None:
                break
            told = "" if fell_to else ways[branch][1]  # what the failed try led to was told as its own
            tries = {_s(condition["check"]) for condition in ways[branch][0] if condition.get("check")}
            counted = [change for change in applied if isinstance(change, CheckResolved) and change.kind in tries]
            used += counted
            applied = [change for change in applied if not any(change is row for row in counted)]  # one try, one step
            if quest.get("story") is True:  # what the way taken leaves holds for the ending it may select
                way = _l(steps[stage].get("any_of"))
                taken = _d(way[branch]) if way and branch < len(way) else steps[stage]
                facts.update({_s(_d(row).get("fact")): {"value": _d(row).get("value", True)}
                              for row in _l(taken.get("sets")) if _s(_d(row).get("fact")) and not later.is_later(_d(row))})
                if story.is_reveal_way(quest, stage):
                    revealing = story.reveal_changes(simulation, quest)
                    changes.extend(revealing)
                    if revealing:  # the truth is out for an ending this same turn selects
                        facts[story.revealed_fact(quest_id)] = {"value": True}
                changes.extend(_given(simulation, taken))
            else:  # an authored way that hands something over (real-people.md, 3): on the turn it is taken
                changes.extend(_given(simulation, way_row(steps[stage], branch)))
            stage += 1
            following = _s(steps[stage].get("summary")) if stage < len(steps) else ""
            changes.append(QuestStepCompleted(quest_id=quest_id, stage=stage, step_id=_s(steps[stage - 1].get("id")),
                                              branch=branch if len(ways) > 1 else None, next_objective=following))
            if len(ways) > 1:
                branches = [*branches, {"stage": stage - 1, "branch": branch}]
            done = _s(steps[stage - 1].get("summary")) or "a step"
            if told:  # what came of the way taken (an ending's branch: the gate made a guarded bridge)
                lines.append(told)
            if stage < len(steps):  # the last step is told by the quest's completion
                until = due_told({**quest, "progress": {"stage": stage}}, now) if steps[stage].get("deadline_hours") else ""
                lines.append(QuestNotice(f"{title}, step done: {stopped(done)} Next: {stopped(following)}"
                                         + (f" {until}" if until else "")))
        # an order whose shopkeeper died is nobody's failure: ``crafts/orders.turn`` ends it (professions.md, 9)
        dead = (_dead_end(simulation, steps[stage], counts)
                if stage < len(steps) and not isinstance(quest.get("order"), Mapping) else "")
        if dead:  # judged after the turn's own steps: what they gave before they died counts
            _fail(simulation, quest, facts, dead, changes, lines)
            continue
        if stage == first and (tally := so_far(quest, counts, felled)):  # a bounty's kill, and how many are left
            lines.append(QuestNotice(f"{title}: {_s(steps[stage].get('summary')).rstrip('.')}, {tally}."))
        if stage >= len(steps) and stage > int(progress.get("stage") or 0):
            more = quest.get("story") is True and int(quest.get("chapter") or 1) < int(quest.get("chapters") or 1)
            if more and _s(quest.get("director")):
                # A director's quest: its next chapter was written with the rest; it ends only after the last
                # (director-quests.md), unless the stored chapter no longer fits the campaign.
                added = director.next_chapter(simulation, quest, facts)
                if added is not None:
                    changes.append(added)
                    lines.append(QuestNotice(f"{title}, chapter done: {stopped(_s(steps[-1].get('summary')) or 'its last step')} "
                                             f"Next: {stopped(_s(added.steps[0].get('summary')))}"))
                    continue
                lines.append(QuestNotice(f"{title} cannot go on as it was written."))
            elif more and not story.ending_reached(quest, facts):
                # A chapter's end, with the story not at an ending: its next chapter is written from here (section 5).
                changes.append(QuestStatusChanged(quest_id=quest_id, status="awaiting_chapter"))
                lines.append(QuestNotice(f"{title}, chapter done: {stopped(_s(steps[-1].get('summary')) or 'its last step')} "
                                         "What comes next is still to be seen."))
                continue
            if quest.get("story") is True:  # the ending the facts select, its facts and its line (section 5)
                endings, said_end = story.ending_changes(simulation, quest, facts)
                changes.extend(endings)
                lines.extend(said_end)
            changes.append(QuestStatusChanged(quest_id=quest_id, status="completed"))
            brought = sum(sum(_handed(way, applied, _s(condition["hold"])).values())
                          for way, _ in step_ways(steps[-1]) for condition in way if condition.get("hold"))
            ended = {**quest, "progress": {**progress, "stage": stage, "branches": branches}}
            paid, said = rewards({**ended, "handed": brought} if brought else ended)
            changes.extend(paid)
            ended_by = {"stage": stage - 1, "branch": branch}
            if not kept_from_giver({**quest, "progress": {"branches": [ended_by]}}):
                changes.extend(giver_thanks(simulation, ended))
            lines.append(QuestNotice(f"Quest complete: {title}." + (f" {said}" if said else "")))
    return made_once(changes), lines  # a way's gift and a reward naming one unique (``rewarder`` keeps rewards apart)


def _fail(simulation: Mapping[str, Any], quest: Mapping[str, Any], facts: Mapping[str, Mapping[str, Any]], why: str,
          changes: list[StateChange], lines: list[str], cause: str = "") -> None:
    """A quest failed, and why; ``cause``: ``time`` when its time ran out."""
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    if _is_act(quest):  # a failed act still ends: its ending applies, with no reward (main-story.md, 3)
        ended, said_end = story.ending_changes(simulation, quest, facts)
        changes.extend(ended)
        lines.extend(said_end)
    changes.append(QuestStatusChanged(quest_id=quest_id, status="failed", cause=cause))  # type: ignore[arg-type]
    lines.append(f"{_s(quest.get('title')) or quest_id} has failed: {why}.")
    changes.extend(giver_failed(simulation, quest, "failed"))


def _needed(condition: Mapping[str, Any]) -> str:
    """The person a condition can't be met without ("" when it asks for nobody in particular)."""
    if condition.get("give") or condition.get("check"):
        return _s(condition.get("target"))
    return _s(condition.get("talk") or condition.get("companion") or condition.get("regard"))


def _dead_end(simulation: Mapping[str, Any], step: Mapping[str, Any], counts: Mapping[str, int]) -> str:
    """Why a step can't be done any more ("" when it can): every way of it needs somebody who is dead (Q-838). A way
    that needs none of the dead is still a way, and nothing is said of the ones that are shut."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    ways = [way for way, _ in step_ways(step) if way]
    dead = [next((person for condition in way for person in [_needed(condition)]
                  if _d(people.get(person)).get("dead") is True
                  and not _holds(condition, simulation, (), counts)), "") for way in ways]
    if not dead or not all(dead):
        return ""
    names = [_s(_d(people[person]).get("name")) or person for person in dict.fromkeys(dead)]
    if len(names) == 1:
        return f"{names[0]} is dead, and it can't be done without them"
    return f"{', '.join(names[:-1])} and {names[-1]} are dead, and it can't be done without any of them"


def _is_act(quest: Mapping[str, Any]) -> bool:
    return quest.get("story") is True and isinstance(quest.get("arc"), Mapping)


def _given(simulation: Mapping[str, Any], way: Mapping[str, Any]) -> list[StateChange]:
    """A way's ``gives``: the package's own items, into the hero's pack when it is taken (main-story.md, 3). A thing the
    package laid somewhere is that one thing: it comes from there, and one already picked up isn't given again (the
    Hollowmere playtest: the copy-book handed over lay in the yard as well, and the hero could have two)."""
    # The world's items are a list of rows by ``id`` (an invented item is appended there, ``InventionAdded``).
    items = {_s(_d(row).get("id")): _d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("items"))}
    lore = _d(_d(_sections.lore_layer_of(simulation)).get("entries"))
    carried = {_s(_d(row).get("item_id")) for row in _l(_d(_sections.inventory_state_of(_d(
        _sections.player_state_of(simulation)))).get("items"))}
    made: list[StateChange] = []
    for item_id in map(_s, _l(way.get("gives"))):
        row = items.get(item_id) or _d(lore.get(item_id))
        laid = _s(_d(_d(lore.get(item_id)).get("play")).get("location_id"))
        if laid and item_id in carried:
            continue
        if laid and any(_s(lying.get("item_id")) == item_id and not _s(lying.get("owner"))
                        for lying in spots.ground(simulation, laid)):
            made.append(ItemPickedUp(item_id=item_id, location_id=laid))
        elif item_id and unmade(simulation, item_id):
            added = make(simulation, item_id, fallback={"name": _s(row.get("name")) or item_id,
                                                         "type": _s(row.get("type"))})
            made += [added] if added is not None else []
    return made


def _failed_forward(quest: Mapping[str, Any], step: Mapping[str, Any], simulation: Mapping[str, Any],
                    applied: Sequence[StateChange], counts: Mapping[str, int],
                    whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """A story's fail-forward (main-story.md, 3): each way of the current stage with an ``on_failure`` whose check
    failed this turn (its kind and target matching the turn's ``CheckResolved`` of band ``failure``) and whose other
    conditions hold sets its facts and tells its line. The way is not taken."""
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    failures = [change for change in applied if isinstance(change, CheckResolved) and change.band == "failure"]
    if not failures:
        return [], []
    rows = [_d(way) for way in _l(step.get("any_of"))] or [_d(step)]
    changes: list[StateChange] = []
    lines: list[str] = []
    for index, way in enumerate(rows):
        failing = _d(way.get("on_failure"))
        conditions = [_d(row) for row in _l(way.get("all_of"))]
        checks = [condition for condition in conditions if condition.get("check")]
        if not failing or not checks:
            continue
        address = step_address(quest_id, _s(step.get("id")), index)
        matched = any(change.kind == _s(check["check"]) and (not _s(check.get("target")) or change.target_id == _s(check["target"]))
                      for check in checks for change in failures)
        others = all(_holds(condition, simulation, applied, counts, address, whom=whom) for condition in conditions
                     if not condition.get("check"))
        if not matched or not others:
            continue
        made, said = later.sort_rows(simulation, map(_d, _l(failing.get("sets"))), source=f"{quest_id}:on_failure",
                                     known=True)
        changes += made
        lines += later.claims_told(made, said)
        if _s(failing.get("told")):
            lines.append(_s(failing["told"]))
    return changes, lines


def _fell_to(step: Mapping[str, Any], fell: Sequence[StateChange]) -> int | None:
    """The way of a step that a failed try at another brought about: the one whose every fact the failure set. "The
    cups are poured while you are kept back" is the act's other end, and the quest had gone on waiting for somebody to
    choose it (the Hollowmere playtest). A way that hands something over is never taken for the hero."""
    left = {(change.fact_id, change.value) for change in fell if isinstance(change, (FactSet, FactClaimed))}
    for index, way in enumerate(map(_d, _l(step.get("any_of")))):
        sets = {(_s(_d(row).get("fact")), _d(row).get("value", True)) for row in _l(way.get("sets"))}
        if sets and sets <= left and not _l(way.get("gives")):
            return index
    return None


def _story_facts(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(fact): dict(_d(row)) for fact, row in _d(_sections.world_facts_of(simulation)).items()}


def _failed(quest: Mapping[str, Any], now: int, facts: Mapping[str, Mapping[str, Any]]) -> tuple[str, bool]:
    """Why the quest fails now ("" when it does not), and whether that is its time run out: a quest's deadline from
    when it was taken, a story's stage's from its chapter's start, each without the time a flood or a fire kept the
    hero from it (living-nature.md, 4.4; ``quest/due.py``); else its ``fail_when`` facts hold (dynamic-quests.md, 5)."""
    due = due_at(quest)
    if due is not None and now >= due:
        return "the time for it ran out", True
    when = _d(quest.get("fail_when"))
    if when and all(fact in facts and facts[fact].get("value") == value for fact, value in when.items()):
        return "the chance for it is gone", False
    return "", False


def fold_quest_offer(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A quest the game master offers (EV-0): one of the world's, not in the log yet, open to the hero by its facts;
    offered by its giver (or the world), within the day's limit."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    quest_id = _s(payload.get("quest_id"))
    quest = _d(_d(_d(_sections.world_model_of(simulation)).get("quests")).get(quest_id))
    logged = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}
    if not quest:
        return refused(f"no quest {quest_id!r} in this world")
    if quest_id in logged:
        return refused("the hero already has it")
    if not quest_open(simulation, quest):
        return refused("its facts close it")

    if quest_id in reserved(simulation):
        return refused("it is someone's own story, theirs to ask of a friend")  # party.md, 7
    limit = allows(simulation, "quest", answering=_s(payload.get("direction")))
    if limit:
        return refused(limit)
    giver = _s(quest.get("giver_id")) or "world"
    return Folded([QuestOffered(quest_id=quest_id, npc_id=giver, quest={**quest, "status": "available"}),
                   counted(simulation, "quest", answering=_s(payload.get("direction")))])


_TAKEN_ON = "taken"  # the step a line answers when it takes on a quest whose first step is no talk with its giver


def _giver(quest: Mapping[str, Any]) -> str:
    return _s(quest.get("giver_id") or quest.get("offered_by"))


def _offered_step(quest: Mapping[str, Any], steps: Sequence[Mapping[str, Any]], speaker_id: str) -> str:
    """How a line to its giver takes on a quest they offer: by its first step when that is to talk with them (the
    one line does both), else by an address of its own."""
    quest_id = _s(quest.get("quest_id") or quest.get("id"))
    first = _d(steps[0]) if steps else {}
    way = next((index for index, (conditions, _) in enumerate(step_ways(first))
                if any(_s(condition.get("talk")) == speaker_id for condition in conditions)), None) if first else None
    return step_address(quest_id, _TAKEN_ON, 0) if way is None else step_address(quest_id, _s(first.get("id")), way)


def _taking_on(quest: Mapping[str, Any], steps: Sequence[Mapping[str, Any]]) -> str:
    asked = _s(_d(steps[0]).get("summary")) if steps else ""
    asked = asked or _s(quest.get("objective")) or _s(quest.get("summary"))
    return (f"The hero tells them they will take on what they offered: {_s(quest.get('title'))}"
            + (f" ({asked})" if asked else ""))


def taken_on(simulation: Mapping[str, Any], speaker_id: str, step: str) -> str:
    """The quest on offer from ``speaker_id`` that a line answering ``step`` takes on, else none (the Vesper
    playthrough: "I'll find out why the speakers are singing", said to the man who had asked, was only talk)."""
    if not step or step not in {address for address, _ in open_steps(simulation, speaker_id)}:
        return ""
    quest_id = step.split("|", 1)[0]
    return next((quest_id for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
                 if quest.get("status") == "available" and _s(quest.get("quest_id") or quest.get("id")) == quest_id), "")


def told_to(simulation: Mapping[str, Any], quest_id: str, step: str) -> str:
    """Who a line that takes a quest on says it to, when it answers ``step``, the giver's own: they then answer it (the
    Vesper playthrough: "Tell me about that voucher, Dex, I'll take it on" took the quest and left Dex silent)."""
    quest = next((row for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
                  if quest_id and _s(row.get("quest_id") or row.get("id")) == quest_id), {})
    return _giver(quest) if quest and taken_on(simulation, _giver(quest), step) == quest_id else ""


def open_steps(simulation: Mapping[str, Any], speaker_id: str) -> list[tuple[str, str]]:
    """The open steps of the hero's active quests a line to ``speaker_id`` may answer, each way of them (EV-3): its
    address, and what it asks, as the reading is told it (the step's summary, and its ``about``, which describes the
    subject; no word is matched). A step after the first says which quest it is of and what was done before it. A
    quest they offer is among them, for a line that takes it on (``taken_on``)."""
    found: list[tuple[str, str]] = []
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        stage = int(_d(quest.get("progress")).get("stage") or 0)
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        if quest.get("status") == "available" and quest_id and _giver(quest) == speaker_id:
            found.append((_offered_step(quest, steps, speaker_id), _taking_on(quest, steps)))
            continue
        if quest.get("status") not in _RUNNING or stage >= len(steps) or not quest_id:
            continue
        labels = [_s(_d(row).get("label")) for row in (_l(steps[stage].get("any_of")) or [steps[stage]])]
        for index, way, told in hero_ways(simulation, steps[stage]):
            if quest.get("story") is True:  # a story's ways are read by their labels; their tellings stay hidden
                told = labels[index] if index < len(labels) else ""
            talk = next((condition for condition in way if _s(condition.get("talk")) == speaker_id), None)
            if talk is None:
                continue
            about = [_s(word) for word in (_l(talk.get("about")) or [talk.get("about")]) if _s(word)]
            asks = _s(steps[stage].get("summary")) + (
                f" (done by speaking with them about any of: {', '.join(about)})" if about else "")
            if step_is_a_choice(simulation, steps[stage], last=ends_an_act(quest)):
                asks += " (done only by a line that says what the hero chooses, never by one that asks about it)"
            before = _s(steps[stage - 1].get("summary")) if stage else ""
            if before:  # "Tell Odalys what came of it", told in full, was only talk: nothing said what "it" was
                asks += f" [of {_s(quest.get('title'))}, after: {before}]"
            found.append((step_address(quest_id, _s(steps[stage].get("id")), index),
                          asks + (f"; this way: {told}" if told and len(step_ways(steps[stage])) > 1 else "")))
    return found


def check_asked(simulation: Mapping[str, Any], kind: str, quest_id: str = "") -> str:
    """The running quest whose step asks for this check at the place the hero stands in now ("Search the place at
    Lantern Street"), by its title and the step's words, else none: a search of the area there is that search. ``quest_id``: the one the
    try was for, when the line said, before any other that asks for it too."""
    asked = {asker: asks for asker, (asks, checks) in asked_here(simulation).items() if kind in checks}
    asking, asks = (quest_id, asked[quest_id]) if quest_id in asked else next(iter(asked.items()), ("", ""))
    if not asking:
        return ""
    quests = map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
    title = next((_s(quest.get("title")) for quest in quests
                  if _s(quest.get("quest_id") or quest.get("id")) == asking), "") or "what you agreed to do"
    return f"{title}: {asks.rstrip(' .')}" if asks and asks != title else title


def asked_here(simulation: Mapping[str, Any], *, unnamed: bool = False, at: str = "") -> dict[str, tuple[str, tuple[str, ...]]]:
    """What each running quest's open step asks at the place the hero stands in now, by quest: its words, and the
    checks aimed at no one that do it ("Keep the people at the vigil safe": persuade, or intimidate). ``unnamed``:
    only those a line that names no quest does too. ``at``: at that place instead, where the hero is on the way to."""
    if at:
        simulation = {**simulation, "player_state": {**_d(_sections.player_state_of(simulation)), "location_id": at}}
    found: dict[str, tuple[str, tuple[str, ...]]] = {}
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        stage = int(_d(quest.get("progress")).get("stage") or 0)
        if quest.get("status") not in _RUNNING or stage >= len(steps):
            continue
        for _index, way, _told in hero_ways(simulation, steps[stage]):
            others = [condition for condition in way if not condition.get("check")]
            checks = [_s(condition["check"]) for condition in way
                      if condition.get("check") and not condition.get("target")
                      and not (unnamed and condition.get("about"))]
            if (checks and any(condition.get("reach") for condition in others)
                    and all(_holds(condition, simulation, (), {}, "") for condition in others)):
                quest_id = _s(quest.get("quest_id") or quest.get("id"))
                known = found.get(quest_id, ("", ()))[1]
                found[quest_id] = (_s(steps[stage].get("summary")) or _s(quest.get("objective")),
                                   tuple(dict.fromkeys((*known, *checks))))
    return found


def shown_here(simulation: Mapping[str, Any]) -> list[str]:
    """What the running quests' steps told when the hero reached this place, step by step ("The cart stands under
    tarpaulin, its waybill nailed to the tailboard"): it still stands here, for a later look to tell again."""
    here, shown = routines.hero_location(simulation), []
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        for taken in map(_d, _l(_d(quest.get("progress")).get("branches"))) if quest.get("status") in _RUNNING else ():
            stage, branch = int(taken.get("stage") or 0), int(taken.get("branch") or 0)
            ways = step_ways(steps[stage]) if stage < len(steps) else []
            way, told = ways[branch] if branch < len(ways) else ([], "")
            if told and here and any(_s(condition.get("reach")) == here for condition in way):
                shown.append(told)
    return shown


def read_in(simulation: Mapping[str, Any], item_id: str) -> list[str]:
    """What the steps behind the hero tell of a thing they hold, in ways that asked only to hold it, or to bring it
    where they are now ("In the copy-book the weigh column says six lent lives where the waybill says nine"): whoever
    looks it over reads that in it, though the step was done another way."""
    here, found = routines.hero_location(simulation), []
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        done = int(_d(quest.get("progress")).get("stage") or 0) if quest.get("status") in _RUNNING else 0
        found += [told for step in _l(quest.get("steps"))[:done] for way, told in step_ways(_d(step))
                  if told and any(_s(condition.get("hold")) == item_id for condition in way)
                  and all(_s(condition.get("hold")) == item_id or here and _s(condition.get("reach")) == here
                          for condition in way)]
    return found


def try_asked_of(simulation: Mapping[str, Any], kind: str, npc_id: str) -> bool:
    """Whether a running quest's open step is done by this check tried on that person (a step that names no one is
    done by one tried on anybody)."""
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        steps = [_d(step) for step in _l(quest.get("steps"))]
        stage = int(_d(quest.get("progress")).get("stage") or 0)
        if quest.get("status") in _RUNNING and stage < len(steps) and any(
                condition.get("check") == kind and _s(condition.get("target")) in {"", npc_id}
                for _index, way, _told in hero_ways(simulation, steps[stage]) for condition in way):
            return True
    return False


def accepted_step(simulation: Mapping[str, Any], speaker_id: str, step: str) -> str:
    """The step a reading proposed a line answers, accepted only when it is one of ``speaker_id``'s open steps: the
    speaker is its subject, the step is open, and the hero stands where the speaker is (EV-3); else none."""
    return step if step and step in {address for address, _ in open_steps(simulation, speaker_id)} else ""


__all__ = ["ANYONE", "DONE_REGARD", "FAILED_REGARD", "accepted_step", "asked_here", "check_asked", "ends_an_act", "given_for_a_quest", "giver_failed", "fold_quest_offer", "giver_thanks", "hero_ways", "open_steps", "QuestNotice", "quest_progress", "read_in", "shown_here", "so_far", "taken_on", "told_to", "try_asked_of",
           "step_address", "step_is_a_choice", "step_ways", "victories"]

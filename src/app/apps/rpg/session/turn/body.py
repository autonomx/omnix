"""The turn's body step (docs/rpg/design/needs.md): what the turn's time did to the hero's body, between the
resolution and the world's tick.

Every turn that takes time runs it: its minutes by what the hero was doing (a lost fight's last hours unconscious),
through ``rules/survival.elapse``. A turn that steps time itself (travel, waiting, sleeping) has already said what its
time did and gives those minutes as ``stepped``; the step runs only what is left (a fight met on arrival). A death of hunger or thirst ends the turn in the setback (Q-78): its outcome is the
setback's, and its time runs on by the setback's hours. An exhausted hero (fatigue 100, Q-80) sleeps where they are
once no fight holds them.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import DefeatRecorded, StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.reducer import copy_campaign, member_need_words, reduce
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.combat.fighters import hero_hp
from app.apps.rpg.rules.combat.stakes import DEFEAT_HOURS, setback_turn
from app.apps.rpg.rules.meals.feed import feed
from app.apps.rpg.rules.meals.told import Offered, told
from app.apps.rpg.rules.party.supplies import noted
from app.apps.rpg.rules.rest import NIGHT_MINUTES, night
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.settings import eats_unasked
from app.apps.rpg.session.turn.resolved import MINUTES_PER_TICK
from app.apps.rpg.world.map_wayside import is_wayside

BETWEEN_MEALS = 4 * 60  # a stretch of more is lived in pieces, as the road is walked in stops
# What each of the turn's survival profiles is to the body.
ACTIVITY = {"standard_turn": "awake", "wait": "awake", "travel": "road", "rest": "resting", "sleep": "asleep",
            "survival_action": "awake", "journey": "awake", "days_pass": "awake", None: "none"}
# a journey's turn ("journey": its minutes past the road, a fight met on arrival, are awake) never kills (Q-85): the
# forced sleep after it stops where the road's walk would (``survival.elapse``'s "road")


@dataclass(frozen=True)
class BodyStep:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0  # extra minutes the turn runs on by (a setback's hours, a forced sleep)
    died: str = ""
    notices: list[str] = field(default_factory=list)  # the game's own word to the player, no part of the scene
    offered: list[Offered] = field(default_factory=list)  # what one press does about a hunger nothing here feeds


def spans(minutes: int, needs: str | None, changes: list[StateChange]) -> list[tuple[int, str]]:
    """The turn's minutes by what the hero was doing: a lost fight's last hours are spent unconscious (asleep)."""
    activity = ACTIVITY.get(needs, "awake")
    lost = any(isinstance(change, DefeatRecorded) and change.reason == "defeated" for change in changes)
    out = min(minutes, DEFEAT_HOURS * 60) if lost else 0
    return [(span, kind) for span, kind in ((minutes - out, activity), (out, "asleep")) if span > 0]


def lived_through(document: dict[str, Any], *, minutes: int, stepped: int, needs: str | None,
                  changes: list[StateChange], now: int, turn_key: str) -> BodyStep:
    """What a resolved turn's time did to the hero's body (``document`` with its changes applied; ``now`` the clock
    at the turn's start): the minutes past ``stepped`` through the body step; for a turn that stepped all its time
    itself and did not end in a setback, an exhausted hero's forced sleep. The extra minutes (a setback's hours, the
    sleep) come with their own ``TimeAdvanced``."""
    lived = BodyStep()

    # after a journey, or where one stopped on the road, the forced sleep stops where the road's walk would
    here = hero_location(_d(_sections.simulation_state_of(document)))
    stop_at = "spent" if needs == "journey" or is_wayside(here) else ""
    if minutes > stepped:
        lived = body_step(document, spans=spans(minutes - stepped, needs, changes), turn_key=turn_key,
                          now=now + stepped, away=any(isinstance(change, DefeatRecorded) for change in changes),
                          stop_at=stop_at)
    elif minutes and not any(isinstance(change, DefeatRecorded) for change in changes):
        lived = forced_sleep(document, now=now + minutes, turn_key=turn_key, stop_at=stop_at)
    if lived.minutes:
        lived = replace(lived, changes=[*lived.changes, TimeAdvanced(ticks=-(-lived.minutes // MINUTES_PER_TICK),
                                                                     minutes=lived.minutes)])
    if minutes and not any(isinstance(change, DefeatRecorded) for change in [*changes, *lived.changes]):
        lived = _provided_for(document, lived, now=now + minutes + lived.minutes, turn_key=turn_key,
                              passing=needs == "days_pass")
    return lived


def _provided_for(document: dict[str, Any], lived: BodyStep, *, now: int, turn_key: str, passing: bool = False) -> BodyStep:
    """The turn's end, out of a fight: what the hero and those with them ate and drank as a long stretch went on, for a
    day's wait asks more than one could take before it; then a word where nothing here feeds the hero, and where what
    they carry runs low (after-hollowmere-plan.md, 3; party.md, 4)."""
    if in_fight(document):
        return lived
    if lived.changes:
        document, _ = reduce(document, lived.changes)
    document, fed = _fed(document, minutes=0, activity="awake", now=now, roll_key=f"{turn_key}:members:after",
                         passing=passing)
    said = told(_d(_sections.simulation_state_of(document)), now=now)
    if said.changes:
        document, _ = reduce(document, said.changes)
    changes, lines = noted(_d(_sections.simulation_state_of(document)))
    return replace(lived, changes=[*lived.changes, *fed, *said.changes, *changes],
                   lines=[*lived.lines, *said.lines, *lines], notices=said.notices, offered=said.offered)


def in_fight(document: Mapping[str, Any]) -> bool:
    return _d(_sections.combat_state_of(_d(_sections.simulation_state_of(document)))).get("active") is True


def body_step(document: dict[str, Any], *, spans: list[tuple[int, str]], turn_key: str, now: int,
              away: bool = False, stop_at: str = "") -> BodyStep:
    """The body's changes for the turn's spans from ``now`` on the clock, and a death's or a forced sleep's own
    (not after time ``away``: the hero was not playing, or lay unconscious after a defeat, which was their sleep)."""
    changes: list[StateChange] = []
    ran = 0
    fighting = in_fight(document)
    for index, (minutes, activity) in enumerate(spans):
        document, lived = stretch(document, minutes=minutes, activity=activity, now=now + ran, turn_key=turn_key,
                                  segment=f"body{index}", fed_key=f"{turn_key}:members{index}", eats=not fighting and not away,
                                  fighting=fighting)
        changes += lived.changes
        ran += lived.minutes
        if lived.died:
            fell = setback_turn(document, reason=lived.died, now=now + ran, turn_key=turn_key)
            return BodyStep([*changes, *fell.changes], fell.lines, minutes=fell.minutes, died=lived.died)
    if not fighting and not away:
        slept = forced_sleep(document, now=now + ran, turn_key=turn_key, stop_at=stop_at)
        if slept.changes:
            return BodyStep([*changes, *slept.changes], slept.lines, minutes=slept.minutes, died=slept.died)
    return BodyStep(changes)


def stretch(document: dict[str, Any], *, minutes: int, activity: str, now: int, turn_key: str, segment: str,
            fed_key: str, stop_at: str = "", eats: bool = True, fighting: bool = False, passing: bool = False
            ) -> tuple[dict[str, Any], survival.Elapsed]:
    """``minutes`` of the turn's time on the hero's body, and what they and those with them ate and drank for it (unless
    ``eats`` is off): the document after it, and what it did. They eat before it, as much as it asks. A hero who eats
    unasked has more than one meal in a long wait, so theirs is lived in pieces, each with its own; a night is one,
    since nobody eats asleep. ``passing``: whole days go by, in which the hero eats whatever the setting says."""
    whole = not eats or activity in ("asleep", "none") or not (
        passing or eats_unasked(_d(_sections.simulation_state_of(document))))
    lived = survival.Elapsed()
    piece = 0
    document = copy_campaign(document)  # one copy for all its pieces, each written into it
    while True:
        part = minutes - lived.minutes if whole else min(BETWEEN_MEALS, minutes - lived.minutes)
        named = f":{piece}" if piece else ""
        changes: list[StateChange] = []
        if eats:
            document, changes = _fed(document, minutes=part, activity=activity, now=now + lived.minutes,
                                     roll_key=f"{fed_key}{named}", passing=passing, owned=True)
        gone = survival.elapse(_d(_sections.simulation_state_of(document)), now=now + lived.minutes, minutes=part,
                               activity=activity, turn_key=turn_key, segment=f"{segment}{named}", stop_at=stop_at,
                               in_fight=fighting)
        document, _ = reduce(document, gone.changes, owned=True)
        lived = replace(gone, changes=[*lived.changes, *changes, *gone.changes], minutes=lived.minutes + gone.minutes)
        piece += 1
        if gone.stopped or gone.died or not gone.minutes or lived.minutes >= minutes:
            return document, lived


def _fed(document: dict[str, Any], *, minutes: int, activity: str, now: int, roll_key: str, passing: bool = False,
         owned: bool = False) -> tuple[dict[str, Any], list[StateChange]]:
    """What those who eat unasked had before ``minutes`` of it: the document after it (the one given, if it is ``owned``)
    and the changes. No line is made of it (``rules/meals/told.py`` says when there is nothing)."""
    fed = feed(_d(_sections.simulation_state_of(document)), minutes=minutes, activity=activity, now=now,
               roll_key=roll_key, passing=passing).changes
    return (reduce(document, fed, owned=owned)[0], fed) if fed else (document, [])


def forced_sleep(document: dict[str, Any], *, now: int, turn_key: str, stop_at: str = "") -> BodyStep:
    """Q-80: at fatigue 100, with going without's effects on, the hero falls asleep where they are: a camp night.
    A death of hunger or thirst in it is the setback, as in the turn's own time. After a journey (``stop_at``
    "spent") the sleep ends where the road's walk would stop, with its share of the night (none when already there)."""
    simulation = _d(_sections.simulation_state_of(document))
    if (survival.going_without(simulation) <= 0 or survival.body_of(simulation)["fatigue"] < survival.SURVIVAL_MAX
            or in_fight(document)):
        return BodyStep()
    rested = night(simulation, kind="camp", minute=now)
    document, _ = reduce(document, rested.changes)
    lived = survival.elapse(_d(_sections.simulation_state_of(document)), now=now, minutes=NIGHT_MINUTES,
                            activity="asleep", turn_key=turn_key, segment="collapsed", stop_at=stop_at)
    if lived.stopped:
        if not lived.minutes:
            return BodyStep()
        rested = night(simulation, kind="camp", share_of_night=max(1, lived.minutes * 100 // NIGHT_MINUTES),
                       minute=now)
        return BodyStep([*rested.changes, *lived.changes], ["You can go no further and sleep where you stand, "
                                                             "until thirst or hunger wakes you."], minutes=lived.minutes)
    said = ["You can go no further and sleep where you stand."]
    if lived.died:
        document, _ = reduce(document, lived.changes)
        fell = setback_turn(document, reason=lived.died, now=now + lived.minutes, turn_key=turn_key)
        return BodyStep([*rested.changes, *lived.changes, *fell.changes], [*said, *fell.lines],
                        minutes=lived.minutes + fell.minutes, died=lived.died)
    return BodyStep([*rested.changes, *lived.changes], said, minutes=NIGHT_MINUTES)


def body_said(before: Mapping[str, Any], after: Mapping[str, Any], told: Sequence[str] = ()) -> list[str]:
    """How the hero's body stands, in words, when the turn changed it (needs.md): the narrator is told the state,
    never numbers. Nothing when a line of the turn (``told``) ended on those very words: what cut a wait short."""
    was = survival.body_words(_d(_sections.simulation_state_of(before)))
    now = survival.body_words(_d(_sections.simulation_state_of(after)))
    if now == was:
        return []
    if not now:
        # what went, by name: a good meal wearing off said "no longer hungry, thirsty or tired", close to its opposite
        eased = [word for word in was if word != "well fed"]
        return [f"You are no longer {' or '.join(', '.join(eased).rsplit(', ', 1))}." if eased
                else "The good of your last meal has worn off."]
    said = f"ou are {_listed(now)}."
    return [] if any(line.endswith(said) for line in told) else [f"Y{said}"]


_GOING = {"hunger": ("food", "eat"), "thirst": ("water", "drink")}


def drained_said(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    """What going without took of the hero's health, when it is a tenth of it or has just begun: a night's sleep took 66
    of 145 beside a town's free water, told as "parched and weakened"."""
    was, now = (_d(_sections.simulation_state_of(document)) for document in (before, after))
    stages, had = survival.stages(now), survival.stages(was)
    need = next((need for need in ("thirst", "hunger") if stages[need] == 4), "")
    lost, most = hero_hp(was)[0] - hero_hp(now)[0], max(1, hero_hp(now)[1])
    if not need or lost <= 0 or (had[need] == 4 and lost * 10 < most):
        return []
    what, do = _GOING[need]
    free = need == "thirst" and survival.fills_freely(now, hero_location(now))
    return [f"Going without {what} is eating at your health: {do} soon, or you will die of it."
            + (" There is water here for the taking." if free else "")]


def members_said(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    """How a member's body stands, in words, when the turn changed it for the worse or kept it bad (party.md, 4):
    each says so ("Dace is hungry and weary."), never in numbers; one no longer in want says nothing."""
    was = {npc_id: needs for npc_id, _name, needs in survival.member_bodies(_d(_sections.simulation_state_of(before)))}
    lines = []
    for npc_id, name, needs in survival.member_bodies(_d(_sections.simulation_state_of(after))):
        now = member_need_words({"needs": needs})
        if now and now != member_need_words({"needs": was.get(npc_id, {})}):
            lines.append(f"{name} is {_listed(now)}.")
    return lines


def _listed(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


__all__ = ["ACTIVITY", "BodyStep", "body_said", "body_step", "drained_said", "forced_sleep", "in_fight",
           "lived_through", "members_said", "spans", "stretch"]

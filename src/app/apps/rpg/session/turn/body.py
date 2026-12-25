"""The turn's body step (docs/rpg/design/needs.md): what the turn's time did to the hero's body, between the
resolution and the world's tick.

Every turn that takes time runs it: its minutes by what the hero was doing (a lost fight's last hours unconscious),
through ``rules/survival.elapse``. A turn that steps time itself (travel, waiting, sleeping) has already said what its
time did and gives those minutes as ``stepped``; the step runs only what is left (a fight met on arrival). A death of hunger or thirst ends the turn in the setback (Q-78): its outcome is the
setback's, and its time runs on by the setback's hours. An exhausted hero (fatigue 100, Q-80) sleeps where they are
once no fight holds them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import DefeatRecorded, StateChange
from app.apps.rpg.rules import survival

# What each of the turn's survival profiles is to the body.
ACTIVITY = {"standard_turn": "awake", "wait": "awake", "travel": "road", "rest": "resting", "sleep": "asleep",
            "survival_action": "awake", "journey": "awake", None: "none"}
# a journey's turn ("journey": its minutes past the road, a fight met on arrival, are awake) never kills (Q-85): the
# forced sleep after it stops where the road's walk would (``survival.elapse``'s "road")


@dataclass(frozen=True)
class BodyStep:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0  # extra minutes the turn runs on by (a setback's hours, a forced sleep)
    died: str = ""


def spans(minutes: int, needs: str | None, changes: list[StateChange]) -> list[tuple[int, str]]:
    """The turn's minutes by what the hero was doing: a lost fight's last hours are spent unconscious (asleep)."""
    from app.apps.rpg.rules.combat.stakes import DEFEAT_HOURS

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
    from dataclasses import replace

    from app.apps.rpg.foundation.state.changes import TimeAdvanced
    from app.apps.rpg.session.turn.resolution import MINUTES_PER_TICK

    lived = BodyStep()
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.world.map_wayside import is_wayside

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
        after, lines = _provided_for(document, lived.changes, now=now + minutes + lived.minutes, turn_key=turn_key)
        lived = replace(lived, changes=[*lived.changes, *after], lines=[*lived.lines, *lines])
    return lived


def _provided_for(document: dict[str, Any], lived: list[StateChange], *, now: int, turn_key: str
                  ) -> tuple[list[StateChange], list[str]]:
    """The turn's end for the members with the hero (party.md, 4), out of a fight: what they ate and drank as a long
    stretch went on, for a day's wait asks more than one could take before it; then a word where what the party
    carries runs low."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.party.supplies import noted

    if in_fight(document) or not survival.member_bodies(_d(_sections.simulation_state_of(document))):
        return [], []
    if lived:
        document, _ = reduce(document, lived)
    document, fed = members_fed(document, minutes=0, activity="awake", now=now, roll_key=f"{turn_key}:members:after")
    changes, lines = noted(_d(_sections.simulation_state_of(document)))
    return [*fed, *changes], lines


def in_fight(document: Mapping[str, Any]) -> bool:
    return _d(_sections.combat_state_of(_d(_sections.simulation_state_of(document)))).get("active") is True


def body_step(document: dict[str, Any], *, spans: list[tuple[int, str]], turn_key: str, now: int,
              away: bool = False, stop_at: str = "") -> BodyStep:
    """The body's changes for the turn's spans from ``now`` on the clock, and a death's or a forced sleep's own
    (not after time ``away``: the hero was not playing, or lay unconscious after a defeat, which was their sleep)."""
    from app.apps.rpg.foundation.state.reducer import reduce

    changes: list[StateChange] = []
    ran = 0
    fighting = in_fight(document)
    for index, (minutes, activity) in enumerate(spans):
        simulation = _d(_sections.simulation_state_of(document))
        if not fighting and not away:  # the members eat from the pack as they need to (party.md, 4)
            document, fed = members_fed(document, minutes=minutes, activity=activity, now=now + ran,
                                        roll_key=f"{turn_key}:members{index}")
            changes += fed
            simulation = _d(_sections.simulation_state_of(document))
        lived = survival.elapse(simulation, now=now + ran, minutes=minutes, activity=activity, turn_key=turn_key,
                                segment=f"body{index}", in_fight=fighting)
        document, _ = reduce(document, lived.changes)
        changes += lived.changes
        ran += lived.minutes
        if lived.died:
            from app.apps.rpg.rules.combat.stakes import setback_turn

            fell = setback_turn(document, reason=lived.died, now=now + ran, turn_key=turn_key)
            return BodyStep([*changes, *fell.changes], fell.lines, minutes=fell.minutes, died=lived.died)
    if not fighting and not away:
        slept = forced_sleep(document, now=now + ran, turn_key=turn_key, stop_at=stop_at)
        if slept.changes:
            return BodyStep([*changes, *slept.changes], slept.lines, minutes=slept.minutes, died=slept.died)
    return BodyStep(changes)


def members_fed(document: dict[str, Any], *, minutes: int, activity: str, now: int, roll_key: str
                ) -> tuple[dict[str, Any], list[StateChange]]:
    """The members with the hero eat and drink from the pack as a stretch of ``minutes`` asks (party.md, 4): the
    document after it and the changes. No line is made of it: the game says when what they carry runs low
    (``rules/party/supplies.py``)."""
    from app.apps.rpg.foundation.state.reducer import reduce

    fed, _used = survival.provisions(_d(_sections.simulation_state_of(document)), minutes=minutes, activity=activity,
                                     now=now, roll_key=roll_key, hero=False)
    if not fed:
        return document, []
    return reduce(document, fed)[0], fed


def forced_sleep(document: dict[str, Any], *, now: int, turn_key: str, stop_at: str = "") -> BodyStep:
    """Q-80: at fatigue 100, with going without's effects on, the hero falls asleep where they are: a camp night.
    A death of hunger or thirst in it is the setback, as in the turn's own time. After a journey (``stop_at``
    "spent") the sleep ends where the road's walk would stop, with its share of the night (none when already there)."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.rest import NIGHT_MINUTES, night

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
        from app.apps.rpg.rules.combat.stakes import setback_turn

        document, _ = reduce(document, lived.changes)
        fell = setback_turn(document, reason=lived.died, now=now + lived.minutes, turn_key=turn_key)
        return BodyStep([*rested.changes, *lived.changes, *fell.changes], [*said, *fell.lines],
                        minutes=lived.minutes + fell.minutes, died=lived.died)
    return BodyStep([*rested.changes, *lived.changes], said, minutes=NIGHT_MINUTES)


def body_said(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    """How the hero's body stands, in words, when the turn changed it (needs.md): the narrator is told the state,
    never numbers."""
    was = survival.body_words(_d(_sections.simulation_state_of(before)))
    now = survival.body_words(_d(_sections.simulation_state_of(after)))
    if now == was:
        return []
    if not now:
        # what went, by name: a good meal wearing off said "no longer hungry, thirsty or tired", close to its opposite
        eased = [word for word in was if word != "well fed"]
        return [f"You are no longer {' or '.join(', '.join(eased).rsplit(', ', 1))}." if eased
                else "The good of your last meal has worn off."]
    return [f"You are {_listed(now)}."]


_GOING = {"hunger": ("food", "eat"), "thirst": ("water", "drink")}


def drained_said(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    """What going without took of the hero's health, when it is a tenth of it or has just begun: a night's sleep took 66
    of 145 beside a town's free water, told as "parched and weakened"."""
    from app.apps.rpg.rules.combat.fighters import hero_hp
    from app.apps.rpg.rules.routines import hero_location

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
    from app.apps.rpg.foundation.state.reducer import member_need_words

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
           "lived_through", "members_fed", "members_said", "spans"]

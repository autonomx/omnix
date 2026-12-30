"""Who eats and drinks as a stretch of time goes by, without being told to (after-hollowmere-plan.md, 3; needs.md;
party.md, 4).

Before a stretch the hero and the companions with them eat and drink as much as keeps each need below its mark at the
stretch's end, as far as there is anything. The hero does so on the road and while days pass; with "Eat and drink by
yourself" on, everywhere, and sooner. The companions always do. One portion at a time goes to whoever needs it most, so
when there isn't enough nobody goes without while another fills up. A drink is free where water is; else the waterskin,
then cups. Food in a town is a bought meal, where the player lets the purse be used; else the pack's, the lowest quality
first. Nobody eats in a cell, and a fasting hero eats nothing inside the fast's day. Pure: it reads the campaign and
returns changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.state.access import simulation_state_of, world_model_of
from app.apps.rpg.foundation.state.changes import (
    ItemRemoved, MealsEaten, MemberNeedsChanged, NeedsChanged, StateChange, WaterskinChanged,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import larder, survival
from app.apps.rpg.rules.belief.course import fasting
from app.apps.rpg.rules.crime.cells import held as in_a_cell
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.settings import eats_unasked
from app.apps.rpg.rules.survival_body import DAY, member_activity, setting_amount
from .counter import Counter

HERO = larder.HERO
HERO_EATS_AT = 45  # with "Eat and drink by yourself" on: well below the warning, so hunger is never told of a fed hero
MOST_PORTIONS = 20  # for one of them in one stretch, which is at most a few hours or a night


@dataclass(frozen=True)
class Fed:
    changes: list[StateChange] = field(default_factory=list)
    used: dict[str, int] = field(default_factory=dict)  # what was taken from the pack, by name


@dataclass
class _Eater:
    who: str
    mark: int
    to: int  # once they eat or drink, down to here
    activity: str
    had: int = 0


def hero_mark(simulation: Mapping[str, Any]) -> int:
    return HERO_EATS_AT if eats_unasked(simulation) else survival.NEED_WARNING_AT


def feed(simulation: Mapping[str, Any], *, minutes: int, activity: str, now: int, roll_key: str, road: bool = False,
         in_town: bool = False, passing: bool = False, member_activities: Mapping[str, str] | None = None) -> Fed:
    """What the hero and those with them eat and drink before ``minutes`` of ``activity`` from ``now``. ``road``: on a
    journey, from the pack alone, but for a short walk that sets out ``in_town``, where a hero who eats unasked has what
    the town sells first; ``passing``: while days pass."""
    if survival.body_of(simulation).get("enabled") is False or in_a_cell(simulation):
        return Fed()
    unasked = eats_unasked(simulation)
    # Eating changes who eats, never the world: the trial document leaves the world model out (it is the bulk of a
    # campaign, copied at every meal otherwise), and each read sees the world as it is with them as fed so far.
    world = world_model_of(simulation)
    trial = _Trial(simulation, {"simulation_state": {key: value for key, value in simulation.items() if value is not world}})
    here = not road or (in_town and unasked)
    counter = Counter(simulation, open=here)
    free = here and (unasked or passing) and survival.fills_freely(simulation, hero_location(simulation))
    used: dict[str, int] = {}
    dishes: list[str] = []
    for need in survival.WITHOUT:
        if not setting_amount(simulation, need):
            continue
        eaters = [_Eater(npc_id, survival.MEMBER_EATS_AT, survival.MEMBER_DRINKS_TO if need == "thirst" else
                         survival.MEMBER_EATS_AT, member_activity(activity, npc_id, member_activities))
                  for npc_id, _name, _needs in survival.member_bodies(simulation)]
        if (road or passing or unasked) and not (need == "hunger" and fasting(simulation, now)):
            mark = hero_mark(simulation)
            eaters.append(_Eater(HERO, mark, mark, activity))
        while eaters:
            sim = trial.simulation()
            levels = {HERO: int(survival.body_of(sim)[need]),
                      **{npc_id: needs[need] for npc_id, _name, needs in survival.member_bodies(sim)}}
            eaters = [one for one in eaters if _wants(sim, one, need, levels.get(one.who, 0), minutes)]
            if not eaters:
                break
            one = min(eaters, key=lambda row: (-levels[row.who], row.who != HERO, row.who))
            taken, fed, name = _portion(sim, one.who, need, counter, levels[one.who], free)
            if not fed:  # nothing here for this one: the others may still have something
                eaters.remove(one)
                continue
            trial.take([*taken, *_eased(sim, one.who, fed, now=now, roll_key=f"{roll_key}:{need}:{len(trial.changes)}")])
            one.had, one.mark = one.had + 1, one.to
            if name:
                used[name] = used.get(name, 0) + 1
                if fed["quality"] in ("good", "fine") and name not in dishes:
                    dishes.append(name)
    changes = [*trial.changes, *counter.paid()]
    if counter.bought or (dishes and unasked and here):
        changes.append(MealsEaten(day=now // DAY, copper=counter.spent(), dishes=tuple(dishes)))
    return Fed(changes, used)


def _wants(simulation: Mapping[str, Any], one: _Eater, need: str, level: int, minutes: int) -> bool:
    if level <= 0 or one.had >= MOST_PORTIONS:
        return False
    # a companion's rise rounds up, so theirs is looked to a point sooner
    rise = survival.expected_rise(simulation, need, minutes, one.activity) + (0 if one.who == HERO else 1)
    return level + rise >= one.mark


def _portion(simulation: Mapping[str, Any], who: str, need: str, counter: Counter, level: int, free: bool,
             ) -> tuple[list[StateChange], dict[str, Any], str]:
    """One portion for ``who``: what it takes from the pack, what it gives ({} when there is none), and its name when it
    came from the pack."""
    if need == "thirst":
        if free:  # as much as they can hold, and the skins filled from the same water
            return (list(survival.filled(simulation)),
                    {"need": need, "points": level, "quality": "plain", "water": "clean"}, "")
        if draught := survival.waterskin_draught(simulation):
            skin = survival.body_of(simulation)["waterskin"]
            return [WaterskinChanged(draughts=skin["draughts"] - 1, quality=skin["quality"])], draught, "waterskin"
        if not (rows := larder.unasked(simulation, who, need)):
            return [], counter.buy(need), ""
    elif bought := counter.buy(need):  # a town's meal before the pack's, so rations stay for the road (Q-1135)
        return [], bought, ""
    elif not (rows := larder.unasked(simulation, who, need)):
        return [], {}, ""
    item, fed = rows[0]
    key = str(item.get("item_id") or item.get("id") or "")
    return [ItemRemoved(item_id=key, quantity=1)], fed, str(item.get("name") or key)


def _eased(simulation: Mapping[str, Any], who: str, fed: Mapping[str, Any], *, now: int, roll_key: str) -> list[StateChange]:
    """What a portion does for the one who has it. A companion gets no well-fed meal and no sickness of it."""
    if who != HERO:
        return [MemberNeedsChanged.model_validate({"npc_id": who, fed["need"]: -int(fed["points"]), "by": "pack"})]
    eased, _said = survival.eaten(simulation, fed, now=now, roll_key=roll_key, by="pack")
    # A drink had this way isn't the one a line of the player's asks for (second_act.py), so it is marked too.
    return [change.model_copy(update={"by": "pack"}) if isinstance(change, NeedsChanged) else change for change in eased]


class _Trial:
    """The campaign as fed so far."""

    def __init__(self, simulation: Mapping[str, Any], document: dict[str, Any]) -> None:
        self.base, self.document, self.owned = simulation, document, False
        self.changes: list[StateChange] = []

    def simulation(self) -> dict[str, Any]:
        return {**self.base, **simulation_state_of(self.document)}

    def take(self, changes: list[StateChange]) -> None:
        self.document, _ = reduce(self.document, changes, owned=self.owned)
        self.owned = True  # the first reduce made the copy this one owns
        self.changes += changes


__all__ = ["Fed", "HERO_EATS_AT", "feed", "hero_mark"]

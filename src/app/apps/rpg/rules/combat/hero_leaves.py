"""A power of the hero's that only leaves something in the fight (docs/rpg/design/fight-tactics.md, 12): where a barrier
or a hazard would lie, why it can't, and the laying, and the calling of a creature. One that strikes as well is ``hero_acts``', and the ground works out
the squares (``world/tactical_leavings.py``)."""
from __future__ import annotations

from dataclasses import dataclass

from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import afflictions, distance, hero_acts, hero_turn, laying, summoning
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids, participant
from app.apps.rpg.rules.powers import harm
from app.apps.rpg.rules.powers.leavings import ACROSS, DOWN

Cell = tuple[int, int]


@dataclass(frozen=True)
class Place:
    """The squares it would take, or why there are none."""

    cells: tuple[Cell, ...] = ()
    refused: str = ""


def lays(scene: hero_acts.Scene, target_ref: str, effect: FightEffect, *, name: str, price: int, to: Cell | None = None,
         turned: str = "") -> str:
    """It is laid, or why not: refused before anything is spent, and asked first where one of the hero's own side stands
    in what would harm them. ``to``: the square it is centred on; ``turned``: which way a barrier runs."""
    combat = scene.combat
    if afflictions.has(participant(combat, "player"), "silenced"):
        return hero_acts.SILENCED
    if hero_turn.times(combat, f"ability:{name}") >= max(1, effect.a_turn):
        return f"You have used {name} already this turn."
    place = placed(scene, target_ref, effect, name=name, to=to, turned=turned)
    refusal = place.refused or hero_turn.refusal(combat, price)
    if not refusal and effect.leaves and effect.leaves.hazard:
        refusal = hero_acts.asks_first(scene, hero_acts.under_ours(scene, place.cells))
    if refusal:
        return refusal
    hero_turn.pay(combat, price)
    hero_acts.begun(scene, effect, name)
    hero_acts.leaves_there(scene, effect, name, place.cells)
    scene.report["reason"] = "combat_ability"
    hero_acts.settles(scene)
    return ""


def placed(scene: hero_acts.Scene, target_ref: str, effect: FightEffect, *, name: str, to: Cell | None = None,
           turned: str = "") -> Place:
    """The squares it would take from where the hero stands: about the square ``to``, or where it goes by itself, a
    hazard under the foe named or the nearest, a barrier before whoever it shields."""
    leaves, power, combat, ground = effect.leaves, effect.power, scene.combat, scene.ground
    if leaves is not None and leaves.summons:  # with squares or without: it comes beside the hero
        return Place(refused=summoning.why_not(scene.simulation, combat, "player", leaves, name, ground if scene.on_map else None))
    if leaves is None or power is None or not scene.on_map:
        return Place(refused=f"There is no ground marked out in this fight for {name} to lie on.")
    if to is not None and not ground.reaches(to, power.squares):
        return Place(refused="You can't see that square from here, or it lies too far off.")
    if leaves.barrier:
        if to is None:
            return _shields(scene, target_ref, effect, name)
        cells = ground.barrier_on(combat, to, leaves.squares, turned if turned in {ACROSS, DOWN} else ACROSS)
        return Place(tuple(cells), "" if cells else f"{name} can't stand there: that square isn't free.")
    if to is not None:
        return Place(tuple(sorted(laying.squares_on(combat, ground, "player", leaves, "", to=to))))
    foe = _burns(scene, target_ref, effect)
    if not foe:
        return Place(refused=hero_acts.NONE_IN_REACH)
    refusal = hero_acts.gets_there(scene, foe, ranged=power.ranged, squares=power.squares)[0]
    if not refusal and harm.stance(participant(combat, foe), leaves.harm) == "untouched":
        refusal = harm.untouched_words(participant(combat, foe), leaves.harm, hero_acts.called(combat, foe))
    return Place(refused=refusal) if refusal else Place(tuple(sorted(laying.squares_on(combat, ground, "player", leaves, foe))))


def _burns(scene: hero_acts.Scene, target_ref: str, effect: FightEffect) -> str:
    """The foe a hazard goes under when no square is given: the one named, else the nearest it gets to and can touch."""
    combat, ground, power, leaves = scene.combat, scene.ground, effect.power, effect.leaves
    assert power is not None and leaves is not None

    def gets(foe: str) -> bool:
        return not hero_acts.gets_there(scene, foe, ranged=power.ranged, squares=power.squares)[0]

    named = hero_acts.meant(combat, target_ref)
    if named:
        return next(filter(gets, named), named[0])
    foes = [foe for foe in living_enemy_ids(combat) if not distance.waiting(combat, foe)]
    mine = ground.body(combat, "player")
    near = sorted(foes, key=lambda foe: ground.gap(ground.body(combat, foe), mine))
    return next((foe for foe in near if gets(foe) and harm.stance(participant(combat, foe), leaves.harm) != "untouched"),
                near[0] if near else "")


def _shields(scene: hero_acts.Scene, target_ref: str, effect: FightEffect, name: str) -> Place:
    """The place of a barrier nobody chose a square for: before the companion named or the hero, against the foe named
    or the nearest."""
    combat, power, leaves = scene.combat, effect.power, effect.leaves
    assert power is not None and leaves is not None
    ward = hero_acts.ally_named(combat, target_ref)
    foe = "" if ward else next(iter(hero_acts.meant(combat, target_ref)), "")
    cells, why = laying.shielding(combat, scene.ground, "player", leaves, power.squares, ward or foe)
    whom = hero_acts.called(combat, ward) if ward else "you"
    return Place(tuple(cells), {
        "": "", "no_room": f"There is no room for {name}: a foe is before {whom} already.",
        "far": f"The place for {name} is too far off, or you can't see it from here.",
        "no_way": f"No foe has a way to {whom} for {name} to stand in."}.get(why, f"There is no foe for {name} to keep off."))


__all__ = ["Place", "lays", "placed"]

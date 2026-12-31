"""Where the hero could let a power of their own off, and whom it would catch (docs/rpg/design/powers.md, section 4): what
a choice shows before anything is spent. The answers are the fight rule's own (``hero_acts.aimed``), so whoever a choice
names is whoever it strikes. Pure."""
from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.combat import areas, distance, hero_acts, hero_leaves, hero_turn, laying, offers
from app.apps.rpg.rules.fight_core import living_enemy_ids, participant
from app.apps.rpg.rules.powers import harm
from app.apps.rpg.rules.powers.contract import Power
from app.apps.rpg.rules.powers.leavings import ACROSS, DOWN

FOES_SHOWN = 2  # for a power aimed at one, how many it is offered against


@dataclass(frozen=True)
class Aim:
    target: str = ""  # the foe it is aimed at
    to: tuple[int, int] | None = None  # or the square a burst is centred on
    caught: areas.Caught = areas.Caught()
    lies: frozenset[tuple[int, int]] = frozenset()  # the squares of the hazard it leaves (fight-tactics.md, 12)


def _aim(scene: hero_acts.Scene, effect: FightEffect, target: str, to: tuple[int, int] | None = None) -> Aim:
    """The aim and whom it catches, whoever of the hero's own side stands in what it would leave burning among them:
    the hero is asked before either."""
    caught = hero_acts.aimed(scene, target, effect, to=to)
    if caught.refused or not caught.struck:
        return Aim(target, to, caught)
    lies = laying.squares_on(scene.combat, scene.ground if scene.on_map else None, "player", effect.leaves, caught.struck[0], to=to)
    ours = tuple(dict.fromkeys((*caught.ours, *hero_acts.under_ours(scene, lies))))
    return Aim(target, to, replace(caught, ours=ours), lies)


def ways_to_aim(simulation: Mapping[str, Any], effect: FightEffect, ground: Any = None) -> list[Aim]:
    """Where a power aimed at foes would do the most from where the hero stands, the best first; one refused when it can
    be aimed at nobody. For a power at one foe, the first two it can touch; for an area, the aim that catches the most,
    and for a burst also the empty square that catches more."""
    combat, power = _d(_sections.combat_state_of(simulation)), effect.power
    if power is None or not effect.aimed or not power.own:
        return []
    scene = hero_acts.Scene(simulation=simulation, combat=dict(combat), conditions={}, ground=ground)
    tried = [_aim(scene, effect, foe) for foe in living_enemy_ids(dict(combat))]
    good = [aim for aim in tried if not aim.caught.refused]
    if not power.area:
        return good[:FOES_SHOWN] or tried[:1]
    best = sorted(good, key=lambda aim: -_worth(aim.caught))[:1]
    if power.shape == "burst" and scene.on_map:
        apart = _on_squares(scene, effect)
        wider = max(apart, key=lambda aim: _worth(aim.caught), default=None)
        if wider is not None and _worth(wider.caught) > max((_worth(aim.caught) for aim in best), default=0):
            best.append(wider)
    return best or tried[:1]


def _on_squares(scene: hero_acts.Scene, effect: FightEffect) -> list[Aim]:
    """Every square a burst could be put on to catch a foe it can touch."""
    ground = scene.ground
    bodies = ground.bodies(scene.combat)
    squares = sorted({cell for foe in living_enemy_ids(scene.combat) for at in bodies.get(foe, ()) for cell in ground.burst(at)})
    return [way for cell in squares if not (way := _aim(scene, effect, "", cell)).caught.refused]


def on_the_grid(document: Mapping[str, Any], ground: Any, seen: Collection[tuple[int, int]], aiming: str = "") -> dict[str, Any]:
    """What the hero's grid shows of their own powers (docs/rpg/design/fight-tactics.md, 15): each one there is something
    to aim with, that they can pay for now, and what it wants; and, for the one being aimed, whom it reaches of those in
    the squares they see, or the squares it may be put on, each with what it takes and whom it catches."""
    simulation = _d(_sections.simulation_state_of(document))
    combat, prices = dict(_d(_sections.combat_state_of(simulation))), offers.ability_prices(document)
    rows = {_s(row.get("ability_id")): row for row in ability_use.known(document) if _s(row.get("ability_id")) in prices}
    effects = {key: ability_use.in_fight(row) for key, row in rows.items()}
    powers: dict[str, dict[str, Any]] = {
        key: {"id": key, "name": _s(rows[key].get("name")), "price": prices[key], "wants": wants}
        for key, effect in effects.items() if not hero_turn.refusal(combat, prices[key]) and (wants := _wants(effect))}
    shown: dict[str, Any] = {"powers": list(powers.values())}
    if aiming not in powers:
        return shown
    effect, bodies, scene = effects[aiming], ground.bodies(combat), hero_acts.Scene(
        simulation=simulation, combat=combat, conditions={}, ground=ground)
    in_sight = {one for one, body in bodies.items() if not set(body).isdisjoint(seen)}
    if effect.only_leaves:
        shown["aim"] = {"power": aiming, "reaches": [], "squares": _places(scene, effect, powers[aiming]["name"], in_sight, seen)}
        return shown
    if not effect.aimed:  # one that mends
        shown["aim"] = {"power": aiming, "squares": [], "reaches": [
            ground.hero_id if one == "player" else one for one in distance.for_the_hero(combat)
            if one in in_sight and hero_acts.mendable(ground, combat, one, effect) == ""]}
        return shown
    power = effect.power
    if power is None:  # an aimed one always has it
        return shown
    burst = power.shape == "burst"
    ways = _on_squares(scene, effect) if burst else [
        way for foe in living_enemy_ids(combat)
        if foe in in_sight and not (way := _aim(scene, effect, foe)).caught.refused]
    shown["aim"] = {"power": aiming, "reaches": [way.target for way in ways if way.target], "squares": [
        spot for way in ways for spot in _spots(combat, ground, power, way, bodies, in_sight, seen)]}
    return shown


def _spots(combat: Mapping[str, Any], ground: Any, power: Power, way: Aim, bodies: Mapping[str, Collection[tuple[int, int]]],
           in_sight: Collection[str], seen: Collection[tuple[int, int]]) -> list[dict[str, Any]]:
    """What the grid says of the squares an area may be put on: those it would take, of the ones the hero sees, and whom
    it would catch. A foe they don't see isn't given away: a square that catches nobody else isn't offered."""
    if not power.area and not way.lies:
        return []
    caught = replace(way.caught, others=tuple(one for one in way.caught.others if one in in_sight or one in way.caught.ours),
                     passed=tuple(one for one in way.caught.passed if one in in_sight),
                     aimed=way.caught.aimed if way.caught.aimed in in_sight else "")
    if set(caught.struck) <= set(caught.ours):
        return []
    cells = way.lies | (ground.area_of(combat, "player", power.shape, power.squares, target=way.target, to=way.to)[0]
                        if power.area else frozenset())
    return [{"cell": list(cell), "turned": "", "covers": [list(one) for one in sorted(cells) if one in seen],
             "catches": caught_words(combat, power, caught), "party": list(caught.ours)}
            for cell in ([way.to] if way.to else sorted(bodies[way.target])) if cell in seen]


def _places(scene: hero_acts.Scene, effect: FightEffect, name: str, in_sight: Collection[str],
            seen: Collection[tuple[int, int]]) -> list[dict[str, Any]]:
    """The squares that what a power leaves may be put on, a barrier's twice, for the two ways it may run; for each what
    it takes, and for a hazard whom it would lie under (fight-tactics.md, 12)."""
    combat, leaves, power = scene.combat, effect.leaves, effect.power
    assert leaves is not None and power is not None
    bodies, found = scene.ground.bodies(combat), []
    for cell in sorted(seen, key=lambda one: (one[1], one[0])):
        if not scene.ground.reaches(cell, power.squares):
            continue
        for turned in (ACROSS, DOWN) if leaves.barrier else ("",):
            covers = set(hero_leaves.placed(scene, "", effect, name=name, to=cell, turned=turned).cells)
            if not covers:
                continue
            ours = hero_acts.under_ours(scene, covers) if leaves.hazard else ()
            under = tuple(foe for foe in living_enemy_ids(combat) if leaves.hazard and foe in in_sight
                          and not covers.isdisjoint(bodies.get(foe, ()))
                          and harm.stance(participant(combat, foe), leaves.harm) != "untouched")
            said = [f"Lies under {_names(combat, under)}"] if under else []
            found.append({"cell": list(cell), "turned": turned, "covers": [list(one) for one in sorted(covers) if one in seen],
                          "catches": "; ".join([*said, *([hero_acts.standing_in_it(combat, ours)] if ours else [])]),
                          "party": list(ours)})
    return found


def _wants(effect: FightEffect) -> str:
    """What a power is aimed at on the grid: ``somebody`` it mends, or a foe it goes at; a ``square`` a burst or a
    hazard is put on; a square and a ``way`` a barrier runs; "" for one the cards aim, a blow of the weapon in hand or
    one all around the hero."""
    if effect.only_leaves and effect.leaves is not None:
        return "way" if effect.leaves.barrier else "square"
    if effect.aimed and effect.power is not None and effect.power.own:
        return {"burst": "square", "around": ""}.get(effect.power.shape, "somebody")
    return "somebody" if (effect.heal or effect.clears) and not effect.strikes and not effect.aimed else ""


def _worth(caught: areas.Caught) -> int:
    """How much of it lands: two for the one aimed at, one for each other; and one off for each of the hero's own side,
    so that no choice is put before another for catching them."""
    return 2 * bool(caught.aimed) + len(caught.others) - 2 * len(caught.ours)


def caught_words(combat: Mapping[str, Any], power: Power, caught: areas.Caught) -> str:
    """The line under the choice: whom an area catches, who takes half of it, whom it does nothing to, and who of the
    hero's own side stands in it."""
    if caught.refused or not power.area:
        return hero_acts.standing_in_it(combat, caught.ours) if caught.ours else ""
    whole = _names(combat, caught.struck[:1] if caught.aimed else ())
    half = _names(combat, tuple(one for one in caught.others if one not in caught.ours))
    said = f"Catches {whole}" if whole else ""
    if half:
        said = f"{said}, and {half} by half" if said else f"Catches {half} by half"
    passed = _names(combat, caught.passed)
    said = f"{said}; does nothing to {passed}" if passed else said
    return f"{said}; {hero_acts.standing_in_it(combat, caught.ours)}" if caught.ours else said


def _names(combat: Mapping[str, Any], foes: tuple[str, ...]) -> str:
    counted = Counter(hero_acts.called(combat, foe) for foe in foes)
    rows = [name if count == 1 else f"{name.removeprefix('the ')} ×{count}" for name, count in counted.items()]
    return rows[0] if len(rows) == 1 else f"{', '.join(rows[:-1])} and {rows[-1]}" if rows else ""


__all__ = ["Aim", "caught_words", "on_the_grid", "ways_to_aim"]

"""A foe letting off its power in a fight (docs/rpg/design/powers.md, section 7): a quick one within its turn, and one it
prepared as it comes. What each is, and whom it can strike, is ``foe_powers``'; the blow is the fight's own (``blows``)."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.combat import afflictions, distance, foe_powers, ground_harm, laying, shooting
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.combat.fighters import numbers_of
from app.apps.rpg.rules.combat.runtime_core import participant
from app.apps.rpg.rules.combat.tactics import guard_of, steps_in
from app.apps.rpg.rules.powers import risk
from app.apps.rpg.rules.powers.blow import PowerBlow
from app.apps.rpg.rules.powers.leavings import leaves_of


def let_off(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], foe_id: str,
            number: int, struck: Iterable[tuple[str, bool]], blows: list[dict[str, Any]], after: Callable[[], str],
            ground: Any = None, *, middle: tuple[int, int] | None = None, lies: Iterable[tuple[int, int]] = ()) -> str:
    """The power strikes each in ``struck`` (with whether they are only caught beside the one it was aimed at), rolled for
    each by itself; whoever guards the one aimed at takes a single one for them. ``after`` is what comes of each blow
    before the next: how the fight ended, or "". Its rest begins. Whoever it hits it may send back (from the ``middle``
    of a burst, once it has struck everybody), and last it leaves what it leaves on the squares it ``lies`` on."""
    written = foe_powers.powers_of(participant(combat, foe_id))[number]
    power = foe_powers.as_power(written, number)
    foe_powers.rests(combat, foe_id, number)
    hits: list[dict[str, Any]] = []
    accuracy = rolls.term("Accuracy", numbers_of(simulation, combat, foe_id)["accuracy_bonus"])
    first = True
    for target_id, aside in struck:
        if not distance.in_the_fight(participant(combat, target_id)):
            continue
        guard = "" if power.area else guard_of(combat, target_id)
        used = replace(power, condition="") if power.condition == afflictions.STUNNED and (
            guard or target_id) == "player" else power  # nothing takes the player's turn from them
        blow = strike(simulation, combat, conditions, foe_id, guard or target_id, kind="power", ranged=power.ranged,
                      cover=shooting.power_cover(combat, ground, foe_id, guard or target_id, power, aside=aside),
                      braced=steps_in(combat, guard) if guard else 0,
                      power=PowerBlow(used, int(written.get("damage_min") or 0), int(written.get("damage_max") or 0),
                                      terms=[accuracy], aside=aside))
        hits.append({**blow, **({"guarded_by": guard} if guard else {})})
        blows.append(hits[-1])
        if not power.area:
            ground_harm.pushed(simulation, combat, ground, foe_id, hits, power.pushes, blows)
        turned = risk.backlash(simulation, combat, foe_id, power, blow, low=int(written.get("damage_min") or 0),
                               high=int(written.get("damage_max") or 0)) if first else None
        first = False
        if turned:
            blows.append(turned)
            if turned.get("drained"):
                foe_powers.rests(combat, foe_id, number, times=2)
        ended = after()
        if ended:
            return ended
    if power.area and power.pushes:
        ground_harm.pushed(simulation, combat, ground, foe_id, hits, power.pushes, blows, middle=middle)
        ended = after()
        if ended:
            return ended
    laying.lays(simulation, combat, ground, foe_id, power.leaves, power.ability_id, power.name, lies, blows)
    return ""


def comes(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], ground: Any,
          foe_id: str, left: int, blows: list[dict[str, Any]], after: Callable[[], str]) -> tuple[int, str]:
    """What a foe prepared comes: at whom and at which squares it was locked on, if anyone is still there. It pays its
    price either way. The points left, and how the fight ended."""
    row = participant(combat, foe_id)
    struck = foe_powers.struck_when_it_comes(combat, ground, foe_id)
    kept = row.pop("preparing")
    number = int(kept.get("power") or 0)
    left = max(0, left - foe_powers.price_of(foe_powers.powers_of(row)[number]))
    middle, lies = kept.get("middle"), [(int(cell[0]), int(cell[1])) for cell in kept.get("lies") or ()]
    leaves = leaves_of(foe_powers.powers_of(row)[number])
    if struck or lies or leaves is not None and leaves.summons:  # what it leaves comes with nobody in it as well
        return left, let_off(simulation, combat, conditions, foe_id, number, struck, blows, after, ground,
                             middle=(int(middle[0]), int(middle[1])) if middle else None, lies=lies)
    foe_powers.rests(combat, foe_id, number)
    entry = {"kind": "power_spent", "round": int(combat.get("round") or 1), "actor_id": foe_id,
             "power_name": _s(kept.get("name"))}
    combat.setdefault("combat_log", []).append(entry)
    blows.append(entry)
    return left, ""


def quick(simulation: Mapping[str, Any], combat: dict[str, Any], conditions: dict[str, list[dict[str, Any]]], ground: Any,
          foe_id: str, target_id: str, left: int, blows: list[dict[str, Any]],
          after: Callable[[], str]) -> tuple[int | None, str]:
    """The first quick power a foe can use on its target from where it stands, used: the points left, and how the fight
    ended; ``None`` where it has none."""
    number = foe_powers.first(combat, ground, foe_id, target_id, prepared=False, left=left)
    if number is None:
        return None, ""
    written = foe_powers.powers_of(participant(combat, foe_id))[number]
    lies = laying.squares_on(combat, ground, foe_id, leaves_of(written), target_id)
    return left - foe_powers.price_of(written), let_off(
        simulation, combat, conditions, foe_id, number, [(target_id, False)] if foe_powers.strikes(written) else [], blows,
        after, ground, lies=lies)


__all__ = ["comes", "let_off", "quick"]

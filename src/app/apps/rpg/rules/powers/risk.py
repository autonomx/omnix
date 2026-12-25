"""What using a power risks (docs/rpg/design/powers.md, section 9), as its world says (``contract.RISKS``) and while the
campaign's dangers are on. **Backlash**: a natural 1 on the die that aimed it turns part of it on whoever used it, the
hero, a companion or a foe alike; it can come with a hit, and then both happen. It never takes its user below 1 health,
never wounds and leaves no condition; one that does no harm costs its price once more instead (``drained``). A power
that is never rolled can't turn back.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.fight_core import combat_seed, deterministic_roll, hurt, participant
from app.apps.rpg.rules.powers import contract, world

ANSWERS = {contract.BACKLASH: "A 1 on its die turns part of it on you.",
           contract.TRAIL: "Whoever owns the place can follow it back to you."}


def of(simulation: Mapping[str, Any], power: contract.Power) -> str:
    """What one power risks now: its own answer, else its source's; nothing where the campaign has no dangers of power."""
    from app.apps.rpg.rules.settings import power_dangers

    if power.plain or not power_dangers(simulation):
        return contract.NO_RISK
    answer = power.risk or _s(world.source(simulation, power.source).get("risk"))
    return answer if answer in contract.RISKS else contract.NO_RISK


def backlash(simulation: Mapping[str, Any], combat: dict[str, Any], user_id: str, power: contract.Power,
             first: Mapping[str, Any], *, low: int = 0, high: int = 0, price: int = 0) -> dict[str, Any] | None:
    """What a power does to its own user, whose ``first`` blow with it was at the one it was aimed at, or the first an
    area took: half of its own sums (``low`` to ``high`` at its ``price``, and its bonus), without armour and without the
    doubling for foes; half its bonus when a weapon carried it; written on the user and in the fight's log. ``None``
    when it doesn't turn."""
    user = participant(combat, user_id)
    if int(first.get("attack_roll") or 0) != 1 or of(simulation, power) != contract.BACKLASH or not user:
        return None
    row: dict[str, Any] = {"kind": "backlash", "round": int(combat.get("round") or 1), "actor_id": user_id,
                           "power": power.ability_id, "power_name": power.name}
    if not power.strikes:
        row["drained"] = True
    else:
        rolled = 0
        if power.own:
            seed = combat_seed(combat, "power:backlash", _s(_sections.rng_seed_of(simulation)), user_id, power.ability_id, user_id)
            rolled = deterministic_roll(seed, low, max(low, high))
            row["rolled"] = rolled
        does = (points.power_damage(rolled=rolled, points=price or points.FULL, power=power.bonus, aside=True) if power.own
                else power.bonus // 2)
        had = int(user.get("hp") or 0)
        user["hp"] = max(min(had, 1), had - does)
        hurt(combat, user, had - int(user["hp"]))
        row.update(damage_applied=had - int(user["hp"]), target_hp_after=user["hp"])
    combat.setdefault("combat_log", []).append(row)
    return row


def words(simulation: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """What a power's card says it risks; "" for nothing."""
    power = contract.power_of(ability)
    return ANSWERS.get(of(simulation, power), "") if power else ""


def seen_by_all(simulation: Mapping[str, Any], power: contract.Power) -> bool:
    """Whether everyone who is there sees it used, or only one with the same source."""
    return power.harm in contract.OPEN_HARMS or (
        power.shows or _s(_d(world.source(simulation, power.source)).get("shows"))) == contract.OPEN


__all__ = ["ANSWERS", "backlash", "of", "seen_by_all", "words"]

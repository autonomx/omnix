"""What a use of the hero's power costs beside its points and its pool (docs/rpg/design/powers.md, sections 3 and 9): the
things it asks for (``things.py``), its uses in a fight or a day, and, where the world lets its source go beyond the
pool, the health that pays the points it lacks. All of it is paid at once, or none of it. Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ConditionsChanged, HpChanged, StateChange
from app.apps.rpg.rules.combat.fighters import hero_hp, hero_of
from app.apps.rpg.rules.combat.stakes import WOUND_RESTS, WOUNDED, WOUNDED_PENALTY, WOUNDING_SHARE, conditions
from app.apps.rpg.rules.powers import contract, things, world
from app.apps.rpg.rules.routines import clock

HEALTH_A_POINT = 3  # what each point the pool lacks takes of the hero's health


def _simulation(document: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.simulation_state_of(document))


def _row(document: Mapping[str, Any], ability: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_d(_d(document.get("state")).get("ability_state")).get("uses")).get(_s(ability.get("ability_id"))))


def used(document: Mapping[str, Any], ability: Mapping[str, Any]) -> int:
    """How many of its uses are gone: of this fight, or since the last dawn."""
    per, _most = contract.uses_of(ability)
    row, simulation = _row(document, ability), _simulation(document)
    gone = contract.number(row.get("gone")) or 0
    if per == "day":
        return gone if (contract.number(row.get("back_at")) or 0) > clock(simulation) else 0
    if per == "fight":
        combat, begun = _d(_sections.combat_state_of(simulation)), _s(row.get("fight"))
        encounter = _s(combat.get("encounter_id"))
        return gone if combat.get("active") is True and begun and (encounter == begun or encounter.endswith(f":{begun}")) else 0
    return 0


def used_up(document: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """Why it can't be used once more, its uses gone; "" while one is left."""
    per, most = contract.uses_of(ability)
    if not most or used(document, ability) < most:
        return ""
    return (f"You have used {_s(ability.get('name'))} as often as you can today: it comes back at dawn." if per == "day"
            else f"You have used {_s(ability.get('name'))} as often as you can in one fight.")


def one_use(document: Mapping[str, Any], ability: Mapping[str, Any], turn: str) -> dict[str, Any]:
    """One use of it counted, as ``AbilityUsed`` keeps it: until dawn, or for the fight that is on or that this turn
    opens; {} for one that is never counted."""
    per, most = contract.uses_of(ability)
    if not most:
        return {}
    combat = _d(_sections.combat_state_of(_simulation(document)))
    until: int | str = (things.dawn_after(_simulation(document)) if per == "day"
                        else _s(combat.get("encounter_id")) if combat.get("active") is True else turn)
    return {"gone": used(document, ability) + 1, "until": until}


def beyond(document: Mapping[str, Any], ability: Mapping[str, Any], short: int) -> int | None:
    """The health that pays the ``short`` points of the world's own power a use of it lacks; ``None`` where nothing may:
    its source never goes beyond the pool, the campaign's dangers are off, or it mends or gives a pool back, which would
    pay for itself."""
    from app.apps.rpg.rules.settings import power_dangers

    simulation = _simulation(document)
    if (not contract.is_power(ability) or world.source(simulation, _s(ability.get("power"))).get("beyond_pool") is not True
            or not power_dangers(simulation) or any(
                _s(op.get("op")) == "resource_delta" and (contract.number(op.get("amount")) or 0) > 0
                for op in map(_d, _l(ability.get("effect_ops"))))):
        return None
    return short * HEALTH_A_POINT


def survives(document: Mapping[str, Any], health: int) -> bool:
    return hero_hp(_simulation(document))[0] - health >= 1


def paid_in_health(document: Mapping[str, Any], health: int) -> list[StateChange]:
    """That much of the hero's health, and the wound it leaves when a blow as heavy would leave one."""
    simulation = _simulation(document)
    held = conditions(hero_of(simulation))
    changes: list[StateChange] = [HpChanged(delta=-health)]
    if health > hero_hp(simulation)[1] * WOUNDING_SHARE and not any(row.get("kind") == WOUNDED for row in held):
        changes.append(ConditionsChanged(actor_id="player", conditions=(*held, {
            "kind": WOUNDED, "attack_penalty": WOUNDED_PENALTY, "healing_share": 0.5, "rests_left": WOUND_RESTS,
            "until": "healed", "source": "beyond_pool", "actor_id": "player"})))
    return changes


def told(changes: Iterable[StateChange]) -> list[str]:
    """What is said of the health a use took of the hero, among the ``changes`` that paid for it."""
    taken = -sum(change.delta for change in changes if isinstance(change, HpChanged) and change.delta < 0)
    return [f"What you lacked for it comes out of you: {taken} health."] if taken else []


__all__ = ["HEALTH_A_POINT", "beyond", "one_use", "paid_in_health", "survives", "told", "used", "used_up"]

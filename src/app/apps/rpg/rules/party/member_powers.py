"""What powers a companion may have, and when each may be used (docs/rpg/design/powers.md, section 8). One of their picks
may be a power of the world's tree: of a kind their calling may learn, or any of the one source an author gave them
(``power_user``), of a tier their level allows, two at most. Each has two counts, kept apart: one use in each fight,
which the fight's own row keeps, and one a day outside fights, which comes back at dawn. Pure.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.member_path import POWERS_MOST, power_back_at, powers_held
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.party.callings import calling
from app.apps.rpg.rules.party.members import member
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.powers import bond, contract, learning
from app.apps.rpg.rules.routines import clock

# calling: what a power does that they may learn; none of the five trades is a mage's or a healer's (Q-765)
FITS: dict[str, frozenset[str]] = {
    "guard": frozenset({"strikes", "weakens", "shields"}),
    "scout": frozenset({"weakens", "finds"}),
    "guide": frozenset({"finds", "mends"}),
    "merchant": frozenset({"opens", "finds"}),
    "scholar": frozenset({"strikes", "weakens", "finds", "mends", "opens", "shields", "leaves"}),
    "": frozenset({"mends", "weakens"}),
}


def does(ability: Mapping[str, Any]) -> frozenset[str]:
    """What a power does, of the things a calling may learn: ``shields`` is a barrier it leaves on a fight's ground and
    ``leaves`` a hazard, or a creature it calls (fight-tactics.md, 12)."""
    power = contract.power_of(ability)
    if power is None:
        return frozenset()
    heals = any(_s(op.get("op")) == "resource_delta" and _s(op.get("resource")) == "hp" and (contract.number(op.get("amount")) or 0) > 0
                for op in map(_d, _l(ability.get("effect_ops"))))
    found = {"strikes": power.strikes, "weakens": contract.aimed_at_a_foe(ability) and not power.strikes,
             "finds": bool(power.finds), "opens": bool(power.opens), "mends": heals or bool(contract.clears(ability)),
             "shields": power.leaves is not None and power.leaves.barrier,
             "leaves": power.leaves is not None and not power.leaves.barrier}
    return frozenset(name for name, does_it in found.items() if does_it)


def _theirs_to_use(ability: Mapping[str, Any]) -> bool:
    """Whether a companion could use it at all: a power used, not worn or held; that strikes, if it does, by itself and
    not with the hero's weapon; and no plain one and no working, which are the hero's alone (Q-817; powers.md, 10)."""
    power = contract.power_of(ability)
    return (power is not None and not power.plain and not power.working and power.carrier != contract.WEAPON and not _s(ability.get("requires_augment"))
            and _s(ability.get("kind") or "active") == "active" and not held_abilities.uses(ability).sustained)


def open_to(simulation: Mapping[str, Any], row: Mapping[str, Any], tree: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The powers of the world's tree a member could pick now, in the tree's order; none once they hold two."""
    held = {_s(power.get("ability_id")) for power in powers_held(row)}
    if len(held) >= POWERS_MOST:
        return []
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(_s(row.get("npc_id"))))
    source, fits, level = _s(person.get("power_user")), FITS.get(calling(row), FITS[""]), max(1, contract.number(row.get("level")) or 1)

    def allowed(ability: Mapping[str, Any]) -> bool:
        # What the party hasn't found nobody picks; nor a power lent by a faith not theirs, or by a person (Q-816).
        if learning.needs(simulation, _s(ability.get("ability_id"))) or not bond.holds(simulation, ability, _s(row.get("npc_id"))):
            return False
        tier = growth_tree.TIER_LEVEL.get(contract.number(ability.get("tier")) or 1, 1)
        return (_theirs_to_use(ability) and max(tier, contract.number(ability.get("level_required")) or 1) <= level
                and (bool(source) and _s(ability.get("power")) == source or bool(does(ability) & fits)))

    return [ability for ability_id, ability in growth_tree.abilities(tree).items() if ability_id not in held and allowed(ability)]


def held(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """The powers a member of the party has, as the world's tree wrote them."""
    return powers_held(member(simulation, npc_id) or {})


def turned_on_them(simulation: Mapping[str, Any], npc_id: str, ability_id: str) -> bool:
    """Whether a power of theirs turned on them today, so that it is gone in a fight and out of one (powers.md, 9)."""
    uses = _d(_d(member(simulation, npc_id) or {}).get("power_uses"))
    return _d(uses.get(ability_id)).get("turned") is True and used_today(simulation, npc_id, ability_id)


def used_today(simulation: Mapping[str, Any], npc_id: str, ability_id: str) -> bool:
    return power_back_at(member(simulation, npc_id) or {}, ability_id) > clock(simulation)


__all__ = ["FITS", "does", "held", "open_to", "turned_on_them", "used_today"]

"""What the choice of one of the hero's powers says beside its price and its pool (docs/rpg/design/powers.md, section 3):
the things it asks for and whether the hero has them, what is left of its uses, the health it would take, how it is had
and what it risks; and of one they have, why it would do nothing now (fight-tactics.md, 12). Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import summoning
from app.apps.rpg.rules.crime import forbidden
from app.apps.rpg.rules.powers import contract, leavings, paying, risk, things, world

HAD_BY = {contract.STUDY: "Found and studied", contract.GEAR: "Needs what it is worked with", contract.BOND: "Lent, while the bond holds",
          contract.GIFT: "A gift: nobody can teach it"}


def card(document: Mapping[str, Any], ability: Mapping[str, Any]) -> dict[str, Any]:
    """The live part of a power's card; {} for an ability that is no power."""
    if not contract.is_power(ability):
        return {}
    simulation = _d(_sections.simulation_state_of(document))
    per, most = contract.uses_of(ability)
    ways = contract.had_by(ability, world.source(simulation, _s(ability.get("power"))))
    health, risks = ability_use.health_owed(document, ability), risk.words(simulation, ability)
    said = [HAD_BY[way] for way in ways if way in HAD_BY]
    clash = missed(simulation, contract.working_of(ability)[1])
    held = _s(ability.get("ability_id")) in {_s(row.get("ability_id")) for row in ability_use.known(document)}
    refused = ability_use.gives_nothing(document, ability) if held else ""
    called = _calls(simulation, ability)
    law = forbidden.known_law(simulation, contract.power_of(ability), _s(_d(_sections.player_state_of(simulation)).get("location_id")))
    return {**things.carried(simulation, ability), **({"puts_down": called} if called else {}), **({"law": law} if law else {}), **({"refused": refused} if refused else {}),
            **({"uses_per": per, "uses_most": most, "uses_left": max(0, most - paying.used(document, ability))} if most else {}),
            **({"clash": clash} if clash else {}), **({"health": health} if health else {}), **({"had_by": said} if said else {}), **({"risks": risks} if risks else {})}


def _calls(simulation: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """What a summoning says it does, with the name of the creature that comes, which only the world knows; "" for a
    power that calls none (fight-tactics.md, 12)."""
    leaves = leavings.leaves_of(ability)
    if leaves is None or not leaves.summons:
        return ""
    return leavings.told(leaves, creature=summoning.name_of(simulation, leaves.creature))


def missed(simulation: Mapping[str, Any], hours: int) -> str:
    """What a working's choice says before it is made (section 10): that something the hero means to be at comes inside
    its hours, which nothing stops for."""
    from app.apps.rpg.rules.routines import clock
    from app.apps.rpg.rules.undertakings.played import expected_at

    now = clock(simulation)
    expected = expected_at(simulation, now) if hours else None
    return "Something you mean to be at falls in those hours." if expected is not None and expected < now + hours * 60 else ""


def words(document: Mapping[str, Any], ability: Mapping[str, Any]) -> str:
    """The line under a choice in a fight: what a use takes beside points, and what it risks."""
    has = card(document, ability)
    said = [_s(has.get("law")).rstrip("."), f"Uses {has['takes']} {has['supply']} ({has['supply_left']} left)" if "supply" in has else "",
            f"Uses your {has['device']} ({has['device_left']} left until dawn)" if "device" in has else "",
            (f"{has['uses_left']} of {has['uses_most']} left {'today' if has['uses_per'] == 'day' else 'this fight'}" if "uses_most" in has else ""),
            f"Takes {has['health']} of your health" if "health" in has else "", _s(has.get("risks")).rstrip(".")]
    return ". ".join(part for part in said if part)


__all__ = ["card", "missed", "words"]

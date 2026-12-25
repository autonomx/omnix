"""What the hero's powers offer out of a fight (docs/rpg/design/powers.md, section 10): each working that could be begun
here and now, and each ward in reach that one act could open. The choice says its hours, and when something the hero
means to be at falls inside them. A seeking is only ever typed: it could be for anyone the hero knows of."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.powers import contract, wards, workings
from app.apps.rpg.rules.powers.card import missed
from app.apps.rpg.session.turn.suggestions import Suggestion, card

MOST = 3  # of the scene's six


def _targets(simulation: Mapping[str, Any], ability: Mapping[str, Any], power: contract.Power) -> list[tuple[str, str]]:
    """What it could be worked on here, (id, name); ("", "") for one that is worked on nothing."""
    kind = contract.working_of(ability)[0]
    if kind == contract.WARDING:
        return [("", "")]
    if kind == contract.MENDING:
        return workings.mendable(simulation)
    if kind == contract.SEEKING:
        return []
    return [(ward.ward_id, wards.called(simulation, ward)) for ward in wards.in_reach(simulation)
            if ward.source in power.unwards and (kind or power.can_open(ward.strength))]


def power_cards(document: Mapping[str, Any]) -> list[Suggestion]:
    simulation = _d(_sections.simulation_state_of(document))
    offered: list[Suggestion] = []
    for ability in ability_use.known(document):
        power = contract.power_of(ability)
        kind, hours = contract.working_of(ability)
        if power is None or not (kind or power.unwards) or ability_use.not_ready(document, ability):
            continue
        clash = missed(simulation, hours)
        takes = f", {hours} hour{'' if hours == 1 else 's'}" if kind else ""
        for target, name in _targets(simulation, ability, power):
            if kind and workings.begin(document, ability, target)[0] is None:
                continue
            on = f" on {name}" if name else ""
            offered.append(card(f"{power.name}{on}{takes}" + (f": {clash[:1].lower()}{clash[1:].rstrip('.')}" if clash else ""),
                                f"I use {power.name}{on}.", "ability", _s(ability.get("ability_id")), second_target_id=target,
                                group="more"))
    return offered[:MOST]


__all__ = ["MOST", "power_cards"]

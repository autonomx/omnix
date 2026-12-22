"""What follows from powers having been used (powers.md, section 3, step 6): the trail they leave with whoever owns the
place, what a ward that sees there tells its owner, and the law of the place, if somebody noticed. Asked once a turn with everything the party used in it. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.runtime_core import participant
from app.apps.rpg.rules.party import member_powers
from app.apps.rpg.rules.powers import contract, trail, wards
from app.apps.rpg.rules.powers.trail import Use


def after(simulation: Mapping[str, Any], uses: Sequence[Use], *, fighting: bool = False, who: Any = None) -> Any:
    """The changes, lines, arrest and attacker (the law's ``Reaction``) after a turn's uses. ``who``: those there to notice,
    where that isn't whoever is there now (a working's, as it began)."""
    from app.apps.rpg.rules.crime import forbidden
    from app.apps.rpg.rules.crime.steal import Reaction

    left, told = trail.left(simulation, uses)
    saw, felt = wards.saw_powers(simulation, uses, left)
    law = forbidden.used(simulation, uses, fighting=fighting, who=who)
    return Reaction(changes=[*left, *saw, *law.changes], lines=[*told, *felt, *law.lines], arrest=law.arrest, attacker=law.attacker)


def in_fight(simulation: Mapping[str, Any], combat: Mapping[str, Any], hero: contract.Power | None) -> list[Use]:
    """The powers the party used in a turn of a fight, read from the fight's log: ``simulation`` as it stood before, the
    fight as it stands after, and the hero's power, if they used one. What foes use is nobody's offence."""
    from app.apps.rpg.rules.routines import hero_location

    before = _d(_sections.combat_state_of(simulation))
    start = len(_l(before.get("combat_log"))) if before.get("active") is True else 0
    rows = [_d(row) for row in _l(combat.get("combat_log"))[start:]]
    place = hero_location(simulation)
    used = [(npc, power) for row in rows if row.get("kind") == "ability" and row.get("ability_id")
            and (npc := _s(row.get("actor_id")))
            for held in member_powers.held(simulation, npc) if _s(held.get("ability_id")) == row["ability_id"]
            and (power := contract.power_of(held))]

    def at_theirs(user_id: str, power: contract.Power) -> bool:
        for row in rows:
            if row.get("power") != power.ability_id or _s(row.get("actor_id")) != user_id:
                continue
            struck = participant(combat, _s(row.get("target_id")))
            if trail.theirs(simulation, place, _s(struck.get("npc_id")), _s(struck.get("creature_kind"))):
                return True
        return False

    return [Use(user, power, place, on_owner=at_theirs(user, power))
            for user, power in [*([("player", hero)] if hero else []), *used]]


__all__ = ["Use", "after", "in_fight"]

"""A feud's avenger met on the road (docs/rpg/design/family.md, section 5). Pure.

One who swore a feud for a death the hero is blamed for may meet the hero once, where no one lives, on a seeded roll
of the arrival (``family:feud_road``): they come to fight, and can be talked down as any foe can. The avenger is a
person of the world, who stays in it after the fight (wayside's strangers leave it; an avenger is someone). A feud
whose avenger put a price on the hero's head (``means: bounty``, crime's private bounty) acts through its hunters
instead.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import FeudMet, PresenceChanged, StateChange

ROAD_CHANCE = 25  # in a hundred, each arrival where no one lives, while a feud is open and unmet


def open_unmet(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [(feud_id, _d(row)) for feud_id, row in sorted(_d(K.family_of(simulation).get("feuds")).items())
            if _d(row).get("status") == "open" and _d(row).get("met") is None and _d(row).get("means") != "bounty"
            and K.alive(simulation, _s(_d(row).get("avenger"))) and not K.is_minor(simulation, _s(_d(row).get("avenger")))]


def avenger_met(simulation: Mapping[str, Any], *, turn_key: str) -> tuple[list[StateChange], list[str], int] | None:
    """The avenger come to fight where the hero has arrived, or None."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.combat.fighters import person_in_fight
    from app.apps.rpg.rules.wayside import band_rank

    if not routines.is_wild(simulation) or _d(_sections.combat_state_of(simulation)).get("active") is True:
        return None
    from app.apps.rpg.rules.belief.law import sanctuary_held

    if sanctuary_held(simulation, routines.hero_location(simulation), routines.clock(simulation)):
        return None  # an avenger waits outside sanctuary (belief-and-culture.md, 10.1)
    feuds = open_unmet(simulation)
    if not feuds:
        return None
    feud_id, row = feuds[0]
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    if rng_for(seed, K.today(simulation), "family:feud_road", stable_sub_index(f"{feud_id}:{turn_key}")).randrange(
            100) >= ROAD_CHANCE:
        return None
    avenger = _s(row.get("avenger"))
    person = _d(K.people(simulation).get(avenger))
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    met = fight(simulation, action="confront", turn_key=turn_key,
                band=(person_in_fight(avenger, person, rank=band_rank(level)),))
    if met is None or met.refused:
        return None
    here, present = routines.present_now(simulation)
    victim = _s(_d(K.people(simulation).get(_s(row.get("victim")))).get("name")) or "their kin"
    name = _s(person.get("name")) or "Someone"
    return ([FeudMet(feud_id=feud_id, day=K.today(simulation)),
             PresenceChanged(location_id=routines.hero_location(simulation),
                             present_npc_ids=tuple(dict.fromkeys([*present, avenger]))), *met.changes],
            [f"{name} bars the road: they have come for you, for {victim}.", *met.lines], met.minutes)

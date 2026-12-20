"""The context of another person's act (docs/rpg/design/undertakings.md, section 7). Pure.

``crime/notice`` judges an act on one context and reads nothing else of the scene. For the hero it is built where
they stand, now (``notice.hero_scene``). For anyone else it is built here, once, for the place and the minute of the
act: who ``routines.whereabouts`` puts there then (its doers, the hero's party and the hero left out), awake or asleep
by their own day; the law there; the cover of that place's dark and weather at that minute; and each one's **regard for
the doer**, passed in and never read from their trust in the hero: 50 for kin and a partner, -50 for someone with an
open trouble against them, else 0. A burglary two valleys away is never judged by the weather over the hero's head.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N

KIN, AGAINST = 50, -50


def awake_at(simulation: Mapping[str, Any], npc_id: str, minute: int) -> bool:
    """Whether their own day (``routines.days_of``: their work taken since among it) has them awake at ``minute``."""
    from app.apps.rpg.rules import routines

    return _s(routines.step_at(routines.days_of(simulation).get(npc_id) or [], minute).get("state")) != "asleep"


def regard(simulation: Mapping[str, Any], npc_id: str, doer: str) -> int:
    """One person's regard for the doer: kin and a partner trust them, one with an open trouble against them doesn't."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    if doer in K.close_kin(simulation, npc_id):
        return KIN
    if any(_s(row.get("about")) == doer for row in open_of(simulation, npc_id)):
        return AGAINST
    return 0


def there(simulation: Mapping[str, Any], place: str, minute: int, *, since: int | None = None
          ) -> list[str]:
    """Who ``whereabouts`` puts at ``place`` at ``minute``, by id; never the hero's party, who are with the hero."""
    from app.apps.rpg.rules import routines

    party = set(routines.with_hero(simulation))
    found = routines.whereabouts(simulation, minute, since=since)
    return sorted(npc for npc, where in found.items() if where.location_id == place and npc not in party)


def other_scene(simulation: Mapping[str, Any], *, doer: str, doers: Iterable[str], place: str, minute: int,
                victim: str = "", since: int | None = None) -> N.Scene:
    """The context of ``doer``'s act at ``place`` and ``minute``: those there, the victim among them only if they are."""
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    leave_out = {doer, *doers}
    here = [npc for npc in there(simulation, place, minute, since=since) if npc in people and npc not in leave_out]
    victim = victim if victim in here else ""
    awake = tuple(npc for npc in here if npc == victim or awake_at(simulation, npc, minute))
    sleepers = tuple(npc for npc in here if npc != victim and not awake_at(simulation, npc, minute))
    who = N.Present(awake=awake, sleepers=sleepers, victim=victim,
                    victim_asleep=bool(victim) and not awake_at(simulation, victim, minute))
    return N.Scene(doer=doer, place=place, minute=minute, law_id=L.law_at(simulation, place),
                   cover=N.cover(simulation, place, minute), present=who,
                   regard={npc: regard(simulation, npc, doer) for npc in here})


__all__ = ["AGAINST", "KIN", "awake_at", "other_scene", "regard", "there"]

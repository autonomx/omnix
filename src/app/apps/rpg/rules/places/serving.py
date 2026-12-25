"""What a settlement can't do without (docs/rpg/design/building-and-places.md, section 5): which of its buildings give a
bed, healing, a council house or a place to worship. Pure: read from the world, never stored."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules.unfound import came_in_play
from app.apps.rpg.foundation.state.place_condition import building_of

LODGING, HEALING, COUNCIL, WORSHIP = "lodging", "healing", "council", "worship"
KINDS = (LODGING, HEALING, COUNCIL, WORSHIP)
_COUNCIL_WORDS = re.compile(r"\b(council|town|city|moot|senate|parliament)[ -]*(house|hall|chamber)s?\b|\bcourthouse\b",
                            re.IGNORECASE)
_WORSHIP_WORDS = re.compile(r"\b(shrine|temple|chapel|church|cathedral|mosque|synagogue|sanctuary|abbey|monastery)s?\b",
                            re.IGNORECASE)


def _at(simulation: Mapping[str, Any], place_id: str, other: str) -> bool:
    """Whether ``other`` is the building or a room of it."""
    return bool(other) and (other == place_id or building_of(simulation, other) == place_id)


def _lodges(simulation: Mapping[str, Any], place_id: str, row: Mapping[str, Any]) -> bool:
    if LODGING in {_s(service) for service in _l(row.get("services"))}:
        return True
    return any(LODGING in _l(_d(provider).get("service_kinds"))
               and _at(simulation, place_id, _s(_d(provider).get("location_id")))
               for provider in _d(C.world_of(simulation).get("providers")).values())


def kinds_in(simulation: Mapping[str, Any], settlement: str) -> dict[str, list[str]]:
    """The settlement's buildings by what they give of ``KINDS``, whatever their condition."""
    from app.apps.rpg.rules.belief.world import creed_at
    from app.apps.rpg.rules.health.healers import places_in as healing_places

    locations = _d(C.world_of(simulation).get("locations"))
    buildings = C.buildings_of(simulation, settlement)
    healing = set(healing_places(simulation, settlement)) if buildings else set()
    seats = {_s(_d(row).get("seat")) for row in _d(_d(_sections.politics_of(simulation)).get("polities")).values()}
    found: dict[str, list[str]] = {kind: [] for kind in KINDS}
    for place in buildings:
        row = _d(locations.get(place))
        # a name the player gave says nothing of what it is, and an old chapel found behind a wall serves nobody
        name = "" if came_in_play(row) else _s(row.get("name"))
        if _lodges(simulation, place, row):
            found[LODGING].append(place)
        if place in healing:
            found[HEALING].append(place)
        if place in seats or _COUNCIL_WORDS.search(name):
            found[COUNCIL].append(place)
        if creed_at(simulation, place) or _WORSHIP_WORDS.search(name):
            found[WORSHIP].append(place)
    return found


__all__ = ["COUNCIL", "HEALING", "KINDS", "LODGING", "WORSHIP", "kinds_in"]

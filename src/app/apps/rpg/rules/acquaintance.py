"""Who knows whom (docs/rpg/design/undertakings.md, section 7). Pure.

One reading, ``knows(one, other)``: whether ``one`` can put a name to ``other`` (``name``), would know their face
(``face``) or has no idea who they are (``none``). Living in one town isn't enough for a name:

- ``name``: kin, their household (the same written ``household``, or asleep in one building: a whole town is one place
  in places, so its sleepers aren't one household), workmates; a written relationship; an open trouble between them;
  the other sells, heals, keeps the watch or holds an office in their settlement; or both belong to one hamlet or
  village, where everybody knows everybody.
- ``face``: otherwise, when both belong to the same settlement.
- ``none``: a stranger.

In the deepest dark or weather (cover 3) it is one step less, except for kin, household and workmates: there are no
disguises in the game, and if they come, they come here. A tie of social life's, written or moved, is a name too.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K

NAME, FACE, NONE = "name", "face", "none"
KNOWN = (NONE, FACE, NAME)
SMALL = frozenset({"hamlet", "village"})  # where everybody knows everybody
DEEP_COVER = 3
HEALS = re.compile(r"\b(heal|healer|physician|doctor|surgeon|apothecar|herbalist|midwife|leech)", re.IGNORECASE)


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def settlement_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The settlement a person belongs to: where they live, else where they are, else the nearest."""
    from app.apps.rpg.rules.word.reputation import person_settlement

    return person_settlement(simulation, npc_id)


def size_of(simulation: Mapping[str, Any], settlement: str) -> str:
    """A settlement's size as its economy derived it (hamlet to city), else ``town``."""
    from app.apps.rpg.rules.economy.market_trade import economy_of

    row = _d(_d(economy_of(_world(simulation)).get("settlements")).get(settlement))
    return _s(row.get("size")) or "town"


def _sleeps_in(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The building a person's day has them asleep in, or "" (no day, or asleep at no building)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.places import building

    for step in routines.days_of(simulation).get(npc_id) or ():
        place = _s(_d(step).get("location_id"))
        if _s(_d(step).get("state")) == "asleep" and place and building(_world(simulation), place):
            return place
    return ""


def household(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """One household: the same written ``household``, or asleep in one building."""
    people = _d(_world(simulation).get("npcs"))
    written = _s(_d(people.get(one)).get("household"))
    if written and written == _s(_d(people.get(other)).get("household")):
        return True
    where = _sleeps_in(simulation, one)
    return bool(where) and where == _sleeps_in(simulation, other)


def close(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """Kin, household or workmates: those known in any dark."""
    from app.apps.rpg.rules.family.kin import kin_of
    from app.apps.rpg.rules.occupation import workmates

    return (other in K.close_kin(simulation, one) or other in kin_of(simulation, one)
            or household(simulation, one, other) or other in workmates(simulation, one))


def _troubled(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    """An open trouble between them, either way."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    for row in open_of(simulation):
        pair = {_s(row.get("who")), _s(row.get("about"))}
        if pair == {one, other}:
            return True
    return False


def known_in_town(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Someone everybody in their settlement can name: who sells, heals, keeps the watch or holds an office."""
    from app.apps.rpg.rules.crime.law import law_of_guard
    from app.apps.rpg.rules.occupation import role_of
    from app.apps.rpg.rules.politics import state as politics

    world = _world(simulation)
    if npc_id in _d(world.get("providers")) or law_of_guard(world, npc_id) or HEALS.search(role_of(simulation, npc_id)):
        return True
    for polity in politics.polities(simulation).values():
        for office in _d(_d(polity).get("offices")).values():
            if politics.acting(_d(office)) == npc_id:
                return True
    return False


def _named(simulation: Mapping[str, Any], one: str, other: str, same: bool, settlement: str) -> bool:
    from app.apps.rpg.rules.social import ties

    people = _d(_world(simulation).get("npcs"))
    if _s(_d(_d(people.get(one)).get("relationships")).get(other)) or _troubled(simulation, one, other):
        return True
    if ties.row_of(simulation, one, other) or other in ties.authored(simulation, one) \
            or one in ties.authored(simulation, other):
        return True
    if same and (known_in_town(simulation, other) or size_of(simulation, settlement) in SMALL):
        return True
    return False


def knows(simulation: Mapping[str, Any], one: str, other: str, *, cover: int = 0) -> str:
    """Whether ``one`` knows ``other`` by ``name``, by ``face`` or not at all (``none``), under ``cover``."""
    if not one or not other or one == other:
        return NAME if one and one == other else NONE
    if close(simulation, one, other):
        return NAME
    settlement = settlement_of(simulation, one)
    same = bool(settlement) and settlement == settlement_of(simulation, other)
    found = NAME if _named(simulation, one, other, same, settlement) else FACE if same else NONE
    if cover >= DEEP_COVER:
        found = KNOWN[max(0, KNOWN.index(found) - 1)]
    return found


__all__ = ["FACE", "KNOWN", "NAME", "NONE", "close", "household", "known_in_town", "knows", "settlement_of",
           "size_of"]

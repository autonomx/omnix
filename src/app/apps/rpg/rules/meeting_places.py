"""Where one can meet, and how far it is (docs/rpg/design/undertakings.md, section 3, "Meetings"). Pure.

One reading for every meeting and every step done somewhere: what exists (``crime/places.access`` and ``open_at``,
which know a shop's hours and a private home), and three things more: an inn or tavern needs whoever serves there awake
in it; a home needs one of its household awake; and in bad weather a place out of doors doesn't count, unless it offers
lodging, meals or drink.

**Nobody is simply there.** A place must be within ``MEETING_REACH`` minutes by open road of where each comes from and
where each must be next. Two places of one settlement with no road written between them are ``SAME_SETTLEMENT_WAY``
apart; a home that is in no place, as most made people's are, counts as at its settlement's ``anchor``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.unfound import came_in_play, open_places

SERVING = frozenset({"lodging", "meals", "drink", "inn", "tavern", "food", "rooms"})
_BAD_SKIES = frozenset({"rain", "storm", "snow", "blizzard", "dust"})  # of ``weather.SKIES``


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def anchor_of(simulation: Mapping[str, Any], settlement: str) -> str:
    """Where a settlement's market stalls stand: its economy's anchor, else the first of its places by id."""
    from app.apps.rpg.rules.economy.markets import economy_of
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _world(simulation)
    anchor = _s(_d(_d(economy_of(world).get("settlements")).get(settlement)).get("anchor"))
    if anchor:
        return anchor
    return next((place for place, row in sorted(open_places(world).items())
                 if settlement_of(world, place) == settlement and not came_in_play(row)), "")


def settlement_of(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.word.travel import settlement_of as of

    return of(_world(simulation), place) if place else ""


def point(simulation: Mapping[str, Any], place: str, settlement: str) -> str:
    """A place as the ways count it: a home that is in no place is its settlement's anchor."""
    from app.apps.rpg.rules.routines import HOME

    if not place or (place == HOME and HOME not in _d(_world(simulation).get("locations"))):
        return anchor_of(simulation, settlement)
    return place


def way(simulation: Mapping[str, Any], start: str, goal: str) -> int | None:
    """The minutes from one place to another: none for the same place; by the world's roads; ten between two places of
    one settlement with no road written between them; None when nothing joins them."""
    from app.apps.rpg.rules.crime.law import route_minutes

    if start == goal:
        return 0
    if not start or not goal:
        return None
    minutes = route_minutes(_world(simulation), start, goal)
    if minutes is not None:
        return minutes
    one = settlement_of(simulation, start)
    if one and one == settlement_of(simulation, goal):
        return F.SAME_SETTLEMENT_WAY
    return None


def in_reach(simulation: Mapping[str, Any], place: str, ends: Sequence[str]) -> bool:
    """Whether ``place`` is within the meeting's reach of every one of ``ends`` (where each comes from and goes to)."""
    for end in ends:
        minutes = way(simulation, end, place)
        if minutes is None or minutes > F.MEETING_REACH:
            return False
    return True


def bad_weather(simulation: Mapping[str, Any], place: str, minute: int) -> bool:
    from app.apps.rpg.rules import weather

    reading = weather.here(simulation, place, minute)
    return reading.sky in _BAD_SKIES or weather.soaking(reading)


def _serves(place: Mapping[str, Any]) -> bool:
    return bool(SERVING & {_s(kind).casefold() for kind in _l(place.get("services"))})


def open_for(simulation: Mapping[str, Any], place_id: str, minute: int, *, awake: Mapping[str, bool] | None = None
             ) -> bool:
    """Whether a place is open to meet in at ``minute``: a shop in its hours; an inn or tavern with whoever serves there
    awake; a home with one of its household awake; out of doors, not in bad weather unless it serves."""
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.occupation import awake_at, keepers_at
    from app.apps.rpg.rules.places.condition import out_of_use

    world = _world(simulation)
    place = _d(_d(world.get("locations")).get(place_id))
    if not place or out_of_use(simulation, place_id):  # nobody sets a meeting in a ruin (building-and-places.md, 3.2)
        return False
    hour = (int(minute) % 1440) / 60
    kind = P.access(world, place_id)

    def up(npc: str) -> bool:
        return bool(awake.get(npc)) if awake is not None and npc in awake else awake_at(simulation, npc, hour)

    if kind == "shop" and not P.open_at(world, place_id, minute, days=P.days_now(simulation)):
        return False
    if kind == "private" and not any(up(npc) for npc in P.household(world, place_id)):
        return False
    if _serves(place):
        servers = keepers_at(simulation, place_id)  # a keeper who moved away serves here no more; their heir does
        if servers and not any(up(npc) for npc in servers):
            return False
    if not P.building(world, place_id) and not _serves(place) and bad_weather(simulation, place_id, minute):
        return False
    return True


def public_places(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """A settlement's public places, by id."""
    from app.apps.rpg.rules.crime import places as P

    world = _world(simulation)
    return [place for place in sorted(open_places(world))
            if settlement_of(simulation, place) == settlement and P.access(world, place) == "public"]


__all__ = ["SERVING", "anchor_of", "bad_weather", "in_reach", "open_for", "point", "public_places",
           "settlement_of", "way"]

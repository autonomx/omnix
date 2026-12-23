"""A keeper short of coin because the road is choked (docs/rpg/design/life-stories.md, section 5, Q-986 and Q-1008).
Pure.

While trade into a place (``trade_into``) is under what makes shops charge more (``economy/trade.CHOKED_TRADE``), one
keeper of the town at a time may become short of coin, with the road as the recorded cause: on the week's turn, whoever a seeded roll
picks of those who may have an ordinary trouble and have none, and never the same one within ``AGAIN_DAYS`` of the
last. **The road ends it too:** once trade has been back for ``OPEN_DAYS`` in a row the trouble is over, with the road
as what answered it. A plan that was raising the coin, or a friend's help, stops the same day, and all the hero put in
comes back (``undertakings/ending.given_back``). Until then coin, help or time may end it, as any other.

It works for any keeper in any world: where the causal runtime keeps no trade, nothing of this happens.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import RoadWatched, StateChange, TroubleBegan, TroubleSettled
from app.apps.rpg.rules.life_stories.causes import ROAD

OPEN_DAYS = 7  # how long trade must have been back
AGAIN_DAYS = 60  # before the same keeper may be short because of it again


def brought(trouble: Mapping[str, Any]) -> bool:
    """Whether the road is what is behind a trouble."""
    return _s(_d(trouble.get("cause")).get("from")) == ROAD


def _next_to(world: Mapping[str, Any], place: str) -> list[str]:
    """The first place on each road out of the town ``place`` is in."""
    from app.apps.rpg.rules.word.travel import settlement_of

    town, out = settlement_of(world, place), set()
    for row in map(_d, _l(world.get("routes"))):
        ends = (_s(row.get("from")), _s(row.get("to")))
        inside = [town and settlement_of(world, end) == town for end in ends]
        if inside[0] != inside[1]:
            out.add(ends[1] if inside[0] else ends[0])
    return sorted(out)


def trade_into(simulation: Mapping[str, Any], place: str) -> float | None:
    """How well trade reaches ``place``: its own region's trade access, or where that keeps none, the worst of the
    regions the roads out of its town lead into. ``None`` where nothing says."""
    from app.apps.rpg.rules.economy.trade import trade_access

    own = trade_access(simulation, place)
    if own is not None:
        return own
    world = _d(_sections.world_model_of(simulation))
    near = [access for one in _next_to(world, place) if (access := trade_access(simulation, one)) is not None]
    return min(near, default=None)


def _choked(simulation: Mapping[str, Any], place: str) -> bool | None:
    """Whether trade into ``place`` is choked; ``None`` where nothing says."""
    from app.apps.rpg.rules.economy.trade import CHOKED_TRADE

    access = trade_into(simulation, place)
    return None if access is None else access < CHOKED_TRADE


def _ends(simulation: Mapping[str, Any], trouble: Mapping[str, Any], day: int) -> list[StateChange]:
    """Today's look at a trouble the road brought."""
    from app.apps.rpg.rules.undertakings import need

    trouble_id, since = _s(trouble.get("id")), trouble.get("road_open")
    choked = _choked(simulation, _s(_d(trouble.get("cause")).get("place")))
    if choked is None:
        return []
    if choked:  # the days are counted anew
        return [] if since is None else [RoadWatched(trouble_id=trouble_id, day=None)]
    if since is None:
        return [RoadWatched(trouble_id=trouble_id, day=day)]
    if day - int(since) < OPEN_DAYS:
        return []
    return [TroubleSettled(trouble_id=trouble_id, how="answered", day=day,
                           cause={"kind": ROAD, "id": _s(_d(trouble.get("cause")).get("place"))}),
            *need.stopped(simulation, trouble, {need.NOT_NEEDED: True}, day)]


def keepers(simulation: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """Each settlement's keepers, each with the first place they keep, by id."""
    from app.apps.rpg.rules.occupation import keepers_at
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _d(_sections.world_model_of(simulation))
    places = {_s(_d(row).get("location_id")) for row in _d(world.get("providers")).values()} - {""}
    found: dict[str, dict[str, str]] = {}
    for place in sorted(places):
        town = settlement_of(world, place)
        for npc in keepers_at(simulation, place) if town else ():
            found.setdefault(town, {}).setdefault(npc, place)
    return found


def _begins(simulation: Mapping[str, Any], day: int, town: str, kept: Mapping[str, str], may: set[str]
            ) -> list[StateChange]:
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.foundation.state.undertakings_book import ROADS
    from app.apps.rpg.rules.undertakings import figures as F
    from app.apps.rpg.rules.undertakings import troubles as T

    rested = _d(T.section(simulation).get(ROADS))
    burdened = {_s(row.get("who")) for row in T.open_of(simulation)}
    if any(brought(row) and _s(row.get("who")) in kept for row in T.open_of(simulation)):
        return []  # one of them at a time
    fit = [npc for npc, place in sorted(kept.items()) if npc in may and npc not in burdened
           and (npc not in rested or day - int(rested[npc] or 0) >= AGAIN_DAYS) and _choked(simulation, place)]
    if not fit:
        return []
    rng = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, day, "life_stories:road", stable_sub_index(town))
    who = rng.choice(fit)
    return [TroubleBegan(trouble={
        "id": f"trouble:{day}:{who}:road", "who": who, "kind": "short", "about": "",
        "sum": rng.randint(*F.SUM_MEALS) * T._meal(simulation), "cause": {"from": ROAD, "place": kept[who]},
        "since": day})]


def day_of(simulation: Mapping[str, Any], day: int, *, may: set[str], over: frozenset[str] | set[str] = frozenset()
           ) -> list[StateChange]:
    """The road's part of the day's troubles: what it ends (``over`` are settled already today), then on the week's
    turn, who it leaves short. ``may`` are those an ordinary trouble may fall to."""
    from app.apps.rpg.foundation.state.undertakings_book import TROUBLES_OPEN
    from app.apps.rpg.rules.undertakings import choose as C
    from app.apps.rpg.rules.undertakings import troubles as T

    out: list[StateChange] = []
    for row in T.open_of(simulation):
        if brought(row) and _s(row.get("id")) not in over:
            out += _ends(simulation, row, day)
    if day % T._week(simulation):
        return out
    kept, active = keepers(simulation), C.active(simulation)
    for town in sorted(active):
        begun = sum(isinstance(change, TroubleBegan) for change in out)
        if len(T.open_of(simulation)) + begun < TROUBLES_OPEN:
            out += _begins(simulation, day, town, kept.get(town, {}), may)
    return out


__all__ = ["AGAIN_DAYS", "OPEN_DAYS", "brought", "day_of", "keepers", "trade_into"]

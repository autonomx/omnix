"""Places and who may be in them (docs/rpg/design/crime-and-law.md, section 6). Pure.

Whose a place is and what kind of place it is are ``rules/whose_place.py``'s; here, whether it is open now, whether its
lock holds and who is let in.

A shop is locked outside its hours, a private place while no one of its household is there awake, a restricted
place always, a strongbox always; an opened lock (``law.locks``) stays open until its time, and a key the hero carries
(an item whose ``opens`` names the lock) opens it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, law_book as LB
from app.apps.rpg.foundation.state.changes import standing_band
from app.apps.rpg.foundation.state.places_book import OUT_OF_USE, RUINED
from app.apps.rpg.rules.crime import chest, law as L
from app.apps.rpg.foundation.state.reads import place_row as _place
from app.apps.rpg.foundation.state.place_condition import condition_of
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.places import raising
from app.apps.rpg.rules.places.known import known_condition
from app.apps.rpg.rules.whose_place import access, group_of_place, household, owner_of, workers

AUTHORED_ACCESS = ("public", "shop", "private")  # what a world may say of its place: a group's ground takes the group
STRONGBOX = "strongbox:"
ALL_DAY = ((0.0, 24.0),)


def days_now(simulation: Mapping[str, Any]) -> dict[str, list[Any]]:
    """Everyone's day as changed: a shop's hours follow its owner's new work (undertakings.md, section 3)."""
    return routines.days_of(simulation)


def hours(world: Mapping[str, Any], place_id: str, *, days: Mapping[str, Any] | None = None
          ) -> tuple[tuple[float, float], ...]:
    """When a shop is open: the world's ``hours`` (``[[from, to], ...]``), else the waking steps there of its owner and
    of whoever else sells or serves there (a hall was locked over its one archivist's supper, its weigher at the
    scales); all day for an owner with no routine. ``days``: everyone's day as changed (``routines.days_of``), else as
    written."""
    authored = []
    for row in _l(_place(world, place_id).get("hours")):
        span = _l(row)
        try:
            if len(span) == 2:
                authored.append((float(span[0]), float(span[1])))
        except (TypeError, ValueError):
            continue
    if authored:
        return tuple(authored)
    owner, days = owner_of(world, place_id), routines.written_days(world) if days is None else days
    if not _l(days.get(owner)):
        return ALL_DAY
    keepers = dict.fromkeys([owner, *workers(world, place_id)])
    return tuple(dict.fromkeys(
        (float(_d(step).get("from_hour") or 0), float(_d(step).get("to_hour") or 24)) for keeper in keepers
        for step in _l(days.get(keeper))
        if _s(_d(step).get("location_id")) == place_id and _s(_d(step).get("state")) != "asleep"))


def covers_hour(span: tuple[float, float], hour: float) -> bool:
    start, end = span
    return start <= hour < end if start < end else hour >= start or hour < end


def open_at(world: Mapping[str, Any], place_id: str, minute: int, *, days: Mapping[str, Any] | None = None) -> bool:
    """Whether a shop is open at ``minute`` (any other place is never shut by hours); ``days`` as ``hours``."""
    if access(world, place_id) != "shop":
        return True
    hour = (int(minute) % L.MINUTES_PER_DAY) / 60
    return any(covers_hour(span, hour) for span in hours(world, place_id, days=days))


def opens_next(simulation: Mapping[str, Any], place_id: str, minute: int) -> str:
    """The hour a shop shut at ``minute`` opens at ("20:00"), within the day after; "" for one that doesn't."""
    world, days = L.world_of(simulation), days_now(simulation)
    first = (int(minute) // 30 + 1) * 30
    at = next((at for at in range(first, first + L.MINUTES_PER_DAY, 30) if open_at(world, place_id, at, days=days)), None)
    return "" if at is None else f"{at % L.MINUTES_PER_DAY // 60:02d}:{at % 60:02d}"


def home_awake(simulation: Mapping[str, Any], place_id: str) -> list[str]:
    """Those of the household at the place now and awake."""
    from app.apps.rpg.rules.crime.notice import asleep

    world = L.world_of(simulation)
    minute = L.now(simulation)
    where = routines.whereabouts(simulation, minute)
    return [npc for npc in household(world, place_id)
            if getattr(where.get(npc), "location_id", "") == place_id and not asleep(world, npc, minute)]


def strongbox_id(place_id: str) -> str:
    return f"{STRONGBOX}{place_id}"


def strongbox_place(target_id: str) -> str:
    return target_id.removeprefix(STRONGBOX) if target_id.startswith(STRONGBOX) else ""


def has_strongbox(world: Mapping[str, Any], place_id: str) -> bool:
    """A strongbox is one per private place or shop with an owner (section 6)."""
    return access(world, place_id) in {"shop", "private"} and bool(owner_of(world, place_id))


def has_strongbox_at(simulation: Mapping[str, Any], place_id: str) -> bool:
    """A strongbox at the place: a private place's or a shop's, or a settlement's market chest at a public place
    (undertakings.md, section 6)."""
    return has_strongbox(L.world_of(simulation), place_id) or chest.is_chest(simulation, place_id)


def box_owner(simulation: Mapping[str, Any], place_id: str) -> str:
    """Who is wronged when a place's strongbox is opened, and comes to find it: its owner, or a market chest's keeper
    (none for a chest with no keeper; the stall whose coin it holds loses all the same)."""
    world = L.world_of(simulation)
    if has_strongbox(world, place_id):
        return owner_of(world, place_id)
    return chest.keeper_of(simulation, place_id) if chest.is_chest(simulation, place_id) else ""


def key_for(simulation: Mapping[str, Any], target_id: str) -> str:
    """A key the hero carries for the lock: an item whose ``opens`` names it (the place, or its strongbox)."""
    from app.apps.rpg.rules.interactions.items import inventory_items

    for item in inventory_items(simulation):
        opens = _d(item).get("opens")
        named = {_s(opens)} if isinstance(opens, str) else {_s(row) for row in _l(opens)}
        if target_id in named:
            return _s(_d(item).get("name")) or "key"
    return ""


def opened_until(simulation: Mapping[str, Any], target_id: str) -> int:
    value = _d(L.state(simulation).get(LB.LOCKS)).get(target_id)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def is_heros(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a place is a building of the hero's own (building-and-places.md, 9.3)."""
    return raising.is_heros(simulation, place_id)


def shut(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether the lock is shut by its rule, before any opening or key: a strongbox always; a restricted place always;
    a shop outside its hours; a private place while none of its household is there awake."""
    if strongbox_place(target_id):
        return True
    return _shut(simulation, target_id, _condition(simulation, target_id))


def _condition(simulation: Mapping[str, Any], place_id: str) -> str:
    return condition_of(simulation, place_id)


def _shut(simulation: Mapping[str, Any], target_id: str, condition: str) -> bool:
    """``shut`` for a place in ``condition``: a ruin has no door to lock, a place boarded up is always locked
    (building-and-places.md, 3.1)."""
    if condition in OUT_OF_USE:
        return condition != RUINED
    world = L.world_of(simulation)
    kind = access(world, target_id)
    if kind == "restricted":
        return True
    if kind == "shop":
        return not open_at(world, target_id, L.now(simulation), days=days_now(simulation))
    if kind == "private":
        return not home_awake(simulation, target_id)
    return False


def locked(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether the lock holds now: shut by its rule, not opened (``LockOpened``) until later, and no key carried. Never
    the hero's own door."""
    return not is_heros(simulation, target_id) and shut(simulation, target_id) and _holds(simulation, target_id)


def _holds(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether a shut lock holds: not opened until later, and no key carried."""
    if opened_until(simulation, target_id) > L.now(simulation):
        return False
    return not key_for(simulation, target_id)


def let_in(simulation: Mapping[str, Any], place_id: str) -> str:
    """Why the hero may be in a place that isn't open to anyone, or "": one of its household (or, for a restricted
    place, a member of its group) travels with them; an open quest of theirs sends them there; or they stand
    ``trusted`` with its group. A building of their own is theirs to be in, whoever else lives there."""
    if is_heros(simulation, place_id):
        return "household"

    world = L.world_of(simulation)
    party = set(routines.with_hero(simulation))
    kind = access(world, place_id)
    if party & set(household(world, place_id)):
        return "household"
    group = group_of_place(world, place_id)
    if kind == "restricted" and group:
        if any(_s(_d(_d(world.get("npcs")).get(npc)).get("group_id")) == group or L.law_of_guard(world, npc) == f"{L.FACTION}{group}"
               for npc in party):
            return "member"
        standing = _d(_sections.group_standing_of(simulation)).get(group)
        if isinstance(standing, int) and standing_band(standing) == "trusted":
            return "trusted"
    if kind == "restricted":
        from app.apps.rpg.rules.broker_perks import admits

        if admits(simulation, place_id):  # a broker's members let in (guilds-and-fixers.md, 12)
            return "member"
    for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        quest = _d(quest)
        if quest.get("status") == "active" and place_id in {_s(place) for place in _l(quest.get("locations"))}:
            return "quest"
    return ""


def may_be_in(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether the hero may be in the place now (section 6's table)."""
    return _may_be_in(simulation, place_id, _condition(simulation, place_id))


def _may_be_in(simulation: Mapping[str, Any], place_id: str, condition: str) -> bool:
    """``may_be_in`` for a place in ``condition``: a ruin is open ground, a place boarded up is as a closed shop
    (building-and-places.md, 3.1)."""
    if condition in OUT_OF_USE:
        return condition == RUINED or bool(let_in(simulation, place_id))
    world = L.world_of(simulation)
    kind = access(world, place_id)
    if kind == "public" or (kind == "shop" and open_at(world, place_id, L.now(simulation), days=days_now(simulation))):
        return True
    return bool(let_in(simulation, place_id))


def described(world: Mapping[str, Any], place_id: str, condition: str = "") -> str:
    """How the place is named when the hero is asked first: "Orik's home", "Tilda's shop"; one in a ``condition``
    that keeps everyone out by that."""
    name = _s(_place(world, place_id).get("name")) or "this place"
    owner = owner_of(world, place_id)
    who = _s(_d(_d(world.get("npcs")).get(owner)).get("name"))
    kind = access(world, place_id)
    if condition in OUT_OF_USE:
        return f"{f'{who}{chr(39)}s ' if who and kind in ('private', 'shop') else ''}{name}, boarded up and out of use"
    if kind == "private" and who:
        return f"{who}'s home, {name}"
    if kind == "shop" and who:
        return f"{who}'s {name}, shut for the night"
    return name


def mark(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """What the town map shows of a place (section 6): its access, whether it is shut now, and whether its lock
    holds; {} for a public place. As the hero knows it: a place they haven't heard burned is marked by its hours
    (building-and-places.md, 3.5)."""
    condition = known_condition(simulation, place_id)
    kind = access(L.world_of(simulation), place_id)
    if condition == RUINED or (kind == "public" and condition not in OUT_OF_USE):
        return {}
    return {"access": kind, "shut": not _may_be_in(simulation, place_id, condition),
            "locked": _shut(simulation, place_id, condition) and _holds(simulation, place_id)}


__all__ = ["access", "days_now", "described", "group_of_place", "box_owner", "has_strongbox",
           "has_strongbox_at", "home_awake", "hours", "household", "key_for", "let_in", "locked", "mark",
           "may_be_in", "open_at", "opened_until", "opens_next", "owner_of", "shut", "strongbox_id", "strongbox_place"]

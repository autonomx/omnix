"""What no cause but an author's ruins (docs/rpg/design/building-and-places.md, section 5): a place the story needs, the
last of its kind in a settlement, where the hero sleeps, and what its author keeps. Pure, and the only place these are
written. It limits how far a cause goes; it takes nothing out of the pick."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import building_of, out_of_use

QUEST, LAST, HERO, KEPT = "story", "last", "hero", "kept"
WARNED_DAYS = 10  # how long the hero has known of a siege before their own things there are as open to it as any
_OPEN_QUESTS = frozenset({"active", "inactive", "awaiting_chapter", "held", "available"})
_SIEGE_WORD = "war:besieged:"


def strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)


def _building(simulation: Mapping[str, Any], place_id: str) -> str:
    return building_of(simulation, place_id) or place_id


def needed(simulation: Mapping[str, Any]) -> set[str]:
    """The buildings a quest taken up or offered, a story's open act or a fact that waits names, those where somebody
    it names works, and those where somebody is held: in the cells, or by people who are no law."""
    from app.apps.rpg.foundation.state import arc_book as threads
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.crime.wanted import delivered
    from app.apps.rpg.rules.intrigue import captives
    from app.apps.rpg.rules.later import rows_waiting
    from app.apps.rpg.rules.places.authored import _work_place

    world = C.world_of(simulation)
    locations, people = _d(world.get("locations")), _d(world.get("npcs"))
    told: list[Any] = [row for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                       if _s(_d(row).get("status")) in _OPEN_QUESTS]
    told += [threads.current_act(row) for row in threads.unresolved(simulation)]
    told += [row for _, row in rows_waiting(simulation)]
    named = set(strings(told))
    places = {name for name in named if name in locations}
    places |= {_work_place(simulation, npc) for npc in named if npc in people}
    places.add(_s(_d(cells.held(simulation)).get("place_id")))
    places |= {_s(row.get("place_id")) for row in delivered(simulation).values() if row.get("alive") is not False}
    places |= {place for place, _ in captives.places(simulation).values()}
    return {_building(simulation, place) for place in places if place}


def heros(simulation: Mapping[str, Any]) -> set[str]:
    """The buildings the hero sleeps in or keeps their things in."""
    from app.apps.rpg.rules.economy.property import HELD, HOUSE, ROOM, holdings

    return {_building(simulation, place) for row in holdings(simulation).values()
            if _s(row.get("kind")) in {ROOM, HOUSE} and _s(row.get("state")) == HELD and (place := _s(row.get("place_id")))}


def warned(simulation: Mapping[str, Any], settlement: str, day: int) -> bool:
    """Whether the hero has known for ten days of the siege the town is under, or fell to yesterday (section 9.4)."""
    from app.apps.rpg.foundation.state import politics_book as S
    from app.apps.rpg.rules.word import travel as T
    from app.apps.rpg.foundation.state import word_book as word

    world = C.world_of(simulation)
    under = {(_s(_d(row).get("place")), int(_d(row).get("since") or 0)) for row in S.part(simulation, S.SIEGES).values()}
    fallen = {place for war in S.part(simulation, S.WARS).values()
              for place, row in _d(_d(war).get("occupied")).items() if _d(row).get("since") == day - 1}
    for word_id, row in word.part(simulation, word.HEARD).items():
        place, _, since = _s(word_id).removeprefix(_SIEGE_WORD).rpartition(":")
        if (not _s(word_id).startswith(_SIEGE_WORD) or T.unit(world, place) != settlement
                or not (place in fallen or since.isdigit() and (place, int(since)) in under)):
            continue
        if day - int(_d(row).get("day") or 0) >= WARNED_DAYS:
            return True
    return False


def last_of_kind(simulation: Mapping[str, Any], place_id: str, settlement: str) -> bool:
    """Whether nobody else in the settlement still gives a bed, healing, a council house or worship as it does."""
    from app.apps.rpg.rules.places.serving import kinds_in

    for places in kinds_in(simulation, settlement).values():
        still = [place for place in places if not out_of_use(simulation, place)]
        if place_id in still and len(still) == 1:
            return True
    return False


def spared(simulation: Mapping[str, Any], place_id: str, day: int) -> str:
    """Why a place is held to ``damaged`` at most, or ""."""
    from app.apps.rpg.rules.places.authored import place_row

    if place_row(simulation, place_id).get("keeps"):
        return KEPT
    settlement = settlement_at(simulation, place_id)
    if settlement and last_of_kind(simulation, place_id, settlement):
        return LAST
    if place_id in heros(simulation) and not warned(simulation, settlement, day):
        return HERO
    return QUEST if place_id in needed(simulation) else ""


__all__ = ["HERO", "KEPT", "LAST", "QUEST", "WARNED_DAYS", "heros", "last_of_kind", "needed", "spared", "strings", "warned"]

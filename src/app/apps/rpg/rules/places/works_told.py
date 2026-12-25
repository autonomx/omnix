"""A building work in words, for whoever may hear of it (building-and-places.md, sections 13 and 14): how far it is,
what it waits for, who pays and whose hands are at it. Never what a treasury holds, and no number. Pure."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.economy import standing
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.foundation.state.settlements import settlement_at
from app.apps.rpg.foundation.state.place_condition import building_of, place_name
from app.apps.rpg.rules.routines import hero_location

RECENT_DAYS = 30  # how long a work that ended is still spoken of
AT_WORK = range(7, 18)  # the hours of a day hands are at a building
_DOING = {W.REPAIR: "repairs", W.REBUILD: "rebuilding", W.BUILD: "building", W.EXTEND: "building on", W.RAISE: "building",
          W.CLEAR: "clearing the ground"}
_WAITS = {W.COIN: "waiting for coin", W.SIEGE: "stopped by the siege", W.WEATHER: "stopped by the storm",
          W.FESTIVAL: "stopped for the festival"}
_NOT_BEGUN, _COMING = "not begun", "the materials coming in"


def open_at(simulation: Mapping[str, Any], place_id: str) -> tuple[str, dict[str, Any]]:
    """The work open on a place, or on the building it is a room of; ``("", {})`` for none."""
    book = market_trade.book_of(simulation)
    if not place_id or not book.get(_book.WORKS):
        return "", {}
    key = W.open_on(book, place_id) or W.open_on(book, building_of(simulation, place_id))
    return (key, W.open_rows(book)[key]) if key else ("", {})


def is_heros(row: Mapping[str, Any]) -> bool:
    """Whether a work is the hero's own business: they pay for it, own it, or gave to it."""
    return _book.HERO in (_s(row.get("payer")), _s(row.get("for"))) or bool(_d(row.get("given")).get(_book.HERO))


def how_far(row: Mapping[str, Any]) -> str:
    done = W.progress_k(row)
    if not done:
        return _COMING if any(_d(row.get("brought")).values()) else _NOT_BEGUN
    return ("barely begun" if done < 200 else "under way" if done < 400 else "half done" if done < 650 else
            "well along" if done < 850 else "nearly done")


def waits(row: Mapping[str, Any]) -> str:
    """What holds a work up, "" for one that goes on."""
    return _WAITS.get(_s(row.get("late_for")), "") if row.get("late_since") is not None else ""


def who_pays(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    payer = _s(row.get("payer"))
    if payer == _book.HERO:
        return "you"
    if row.get("bee"):
        return "nobody: the neighbours do it with their own hands"
    if payer.startswith(_book.TREASURY_PREFIX):
        return "the council"
    if payer.startswith(_book.HOUSEHOLDS_PREFIX):
        return "the people who live here"
    seller = _d(_d(C.world_of(simulation).get("providers")).get(payer))
    return _s(seller.get("provider_name")) or "its keeper"


def at_work(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Whose hands are at it at this hour."""
    from app.apps.rpg.rules.routines import clock

    if waits(row) or not W.progress_k(row) or clock(simulation) % C.DAY // 60 not in AT_WORK:
        return "nobody just now"
    return "a few of the neighbours" if row.get("bee") else "a crew of hired hands"


def told(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """The open work on a place: ``what`` is being done, how ``far`` it is, what it ``waits`` for, who ``pays`` and
    who is ``at_work`` there; {} for none."""
    key, row = open_at(simulation, place_id)
    if not key:
        return {}
    held = waits(row)
    return {"what": _DOING.get(_s(row.get("kind")), "building"), "far": how_far(row), **({"waits": held} if held else {}),
            "pays": who_pays(simulation, row), "at_work": at_work(simulation, row)}


def stands(simulation: Mapping[str, Any], place_id: str) -> str:
    """How the mending of a place stands, as somebody of the town would end a sentence on it (section 13)."""
    key, row = open_at(simulation, place_id)
    if not key:
        from app.apps.rpg.rules.places.works import task_of

        task = task_of(simulation, place_id)
        council = task is not None and task.payer.startswith(_book.TREASURY_PREFIX)
        return "and the council hasn't begun" if council else "and nobody has begun to mend it"
    if waits(row):
        return f"and the work on it is {waits(row)}"
    far = how_far(row)
    if far in (_NOT_BEGUN, _COMING):
        return "and the work on it hasn't begun" if far == _NOT_BEGUN else "and the work on it is about to begin"
    return f"and the work on it is {far}"


def of_settlement(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The public works of the settlement the hero is in: ``stands`` (each by ``name``, with ``out_of_use`` for one whose
    place can't be used) and the one ``open``; {} where there is none. Nothing of the council's book."""
    from app.apps.rpg.rules.places import public_works

    town = settlement_at(simulation, hero_location(simulation))
    if not town:
        return {}
    stands_there = [{"name": work.name, **({} if work.in_use else {"out_of_use": True})}
                    for work in standing.all_here(simulation, town)]
    row = W.open_rows(market_trade.book_of(simulation)).get(public_works.under_way(simulation, town))
    held = waits(row) if row else ""
    return {**({"town": place_name(simulation, town)} if stands_there or row else {}),
            **({"stands": stands_there} if stands_there else {}),
            **({"open": {"name": _s(row.get("what")), "far": how_far(row), "pays": who_pays(simulation, row),
                         **({"waits": held} if held else {})}} if row else {})}


def paid_by_hero(simulation: Mapping[str, Any]) -> list[str]:
    """The places of the works the hero pays for: the open ones, and those closed this day."""
    from app.apps.rpg.rules.routines import clock

    book = market_trade.book_of(simulation)
    if not book.get(_book.WORKS):
        return []
    today = clock(simulation) // C.DAY
    return sorted({_s(row.get("place_id")) for row in W.rows(book).values()
                   if _s(row.get("payer")) == _book.HERO and _s(row.get("place_id"))
                   and (row.get("state") == W.OPEN or row.get("closed") == today)})


def spoken_of(simulation: Mapping[str, Any]) -> dict[str, tuple[bool, bool]]:
    """The places with a work open or ended in the last thirty days: whether it is done, and whether the hero can know
    how it stands: it is theirs, they are in its settlement, or word of its end reached them."""
    from app.apps.rpg.rules.routines import clock
    from app.apps.rpg.foundation.state.word_book import heard

    book = market_trade.book_of(simulation)
    if not book.get(_book.WORKS):
        return {}
    here = hero_location(simulation)
    town, today = settlement_at(simulation, here), clock(simulation) // C.DAY
    found: dict[str, tuple[bool, bool]] = {}
    for row in W.rows(book).values():
        place, done = _s(row.get("place_id")), row.get("state") == W.DONE
        closed = row.get("closed")
        if not place or row.get("state") == W.ABANDONED or done and not (
                isinstance(closed, int) and today - closed <= RECENT_DAYS):
            continue
        near = here in (place, building_of(simulation, place)) or bool(town) and settlement_at(simulation, place) == town
        knows = is_heros(row) or near or done and bool(heard(simulation, f"place:whole:{place}:{closed}"))
        found[place] = (done, knows)  # the last by number: a place is worked on once at a time
    return found


__all__ = ["RECENT_DAYS", "at_work", "how_far", "is_heros", "open_at", "paid_by_hero", "spoken_of", "stands", "told",
           "waits", "who_pays"]

"""Rides: known by role, named by each world or its era's kit (docs/rpg/design/travel-modes.md, sections 3, 4 and 9).

The rules know a ride only by its **role** (``mount``, ``pack``, ``wagon``, ``vehicle``) and its figures, never by its
name. A world names its rides, or takes its era's **kit**: engine data that names no world. Figures stay inside their
role's **bands**; money is in the world's **meals** (``pricing.median_meal``), turned into whole copper when the
definitions are **resolved** into the campaign (``world_model.travel``), at launch and by version 49's upgrade. A
later change to a kit reaches a running campaign only through a new document version: the rules read a ride's figures
from the campaign's resolved definitions, never from the kit at play time.

A running campaign keeps today's two carriers as rides of its own (``LEGACY``), their figures in copper as they were,
whatever the world's meal.

A ride the hero has is a pack row of its own (one row per ride): ``carry:<ride id>:<n>`` (``n`` from the campaign's
counter, which only rises), its definition ``carry:<ride id>``, and its ``place`` (``with_party``; ``parked`` or
``waiting`` at a ``location_id``), with its marks (fuel, unfed days, storage owed, the nights it spent). Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import permits as _permits

K = 1000
ROLES = ("mount", "pack", "wagon", "vehicle")
SELLERS = ("animals", "vehicles")
UPKEEPS = ("feed", "fuel", "none")
STORAGES = ("stable", "park", "none")
RIDE_PREFIX = "carry:"
HIRED = "_hired"  # a hired ride's definition: its owned one's id with this suffix (``markets.HIRED``)
WITH_PARTY, PARKED, WAITING = "with_party", "parked", "waiting"

# Role bands (section 3), first values: ways; pace, led pace (thousandths); cargo; seats; size; and in meals
# (thousandths): feed a day, price, hire a day.
ROLE_WAYS = {"mount": ("road", "track"), "pack": ("road", "track"), "wagon": ("road",), "vehicle": ("road",)}
BANDS: dict[str, dict[str, tuple[int, int]]] = {
    "mount": {"pace": (300, 700), "cargo": (0, 10), "seats": (0, 1), "size": (2, 4), "feed": (150, 500),
              "price": (15_000, 70_000), "hire": (600, 1_700)},
    "pack": {"pace": (900, 1200), "led_pace": (700, 900), "cargo": (20, 50), "seats": (0, 0), "size": (2, 4),
             "feed": (150, 500), "price": (12_000, 45_000), "hire": (500, 1_400)},
    "wagon": {"pace": (800, 1300), "cargo": (100, 200), "seats": (1, 3), "size": (8, 12), "feed": (150, 500),
              "price": (30_000, 85_000), "hire": (1_000, 2_000)},
    "vehicle": {"pace": (100, 300), "cargo": (20, 100), "seats": (1, 4), "size": (6, 10), "feed": (0, 0),
                "price": (100_000, 340_000), "hire": (2_500, 7_000)},
}
FUEL_BANDS = {"tank": (4, 40), "hours_per_unit": (1, 4)}
# A ride's breakdowns (phase 3, Q-339): per mille for ten operated hours; a kit's wagons and vehicles, never animals.
BREAKDOWN_BAND = (0, 200)
BREAKDOWN_BY_ROLE = {"mount": 0, "pack": 0, "wagon": 10, "vehicle": 20}
BREAKDOWN_HOURS = 10
BROKEN, STOLEN = "broken", "stolen"  # a ride row's marks: it cannot be operated; it was taken in the night
STORAGE_FEE_BAND = (0, 500)  # meals (thousandths) a night

# The era kits (section 4): each ride's figures in meals (thousandths); the storage fees; the tank fuel's name and
# supply. Engine data: no world's names.
_R = dict[str, Any]


def _ride(ride_id: str, name: str, role: str, *, seller: str, pace: int, cargo: int, seats: int, size: int,
          price: int, hire: int, upkeep: str = "feed", feed: int = 0, led_pace: int = 0, tank: int = 0,
          hours_per_unit: int = 0, storage: str = "stable", sheltered: bool = False, ways: tuple[str, ...] = (),
          description: str = "", breakdown: int | None = None) -> _R:
    return {"id": ride_id, "name": name, "description": description, "role": role, "seller": seller,
            "ways": list(ways or ROLE_WAYS[role]), "pace": pace, "led_pace": led_pace, "cargo": cargo, "seats": seats,
            "size": size, "upkeep": upkeep, "feed": feed, "tank": tank, "hours_per_unit": hours_per_unit,
            "price": price, "hire": hire, "storage": storage, "sheltered": sheltered,
            "breakdown": BREAKDOWN_BY_ROLE[role] if breakdown is None else breakdown}


_BICYCLE = _ride("bicycle", "Bicycle", "mount", seller="vehicles", pace=500, cargo=5, seats=0, size=2, price=20_000,
                 hire=700, upkeep="none", storage="none", description="A plain bicycle with a rack behind the seat.")
KITS: dict[str, dict[str, Any]] = {
    "pre_industrial": {
        "rides": [
            _ride("riding_horse", "Riding horse", "mount", seller="animals", pace=600, cargo=10, seats=1, size=3,
                  feed=300, price=40_000, hire=1_200, description="A saddled horse, steady on road and track."),
            _ride("mule", "Mule", "pack", seller="animals", pace=1100, led_pace=800, cargo=40, size=3, feed=250,
                  price=25_000, hire=800, seats=0, description="A sure-footed mule with panniers."),
            _ride("ox_cart", "Ox cart", "wagon", seller="animals", pace=1250, cargo=150, seats=2, size=10, feed=300,
                  price=50_000, hire=1_300, description="A heavy cart behind a patient ox."),
        ],
        "storage_fees": {"stable": 200, "park": 100}, "fuel": {"name": "", "supply": "none"},
        "line_roles": ["coach", "caravan", "boat", "ship", "cab"],
    },
    "industrial": {
        "rides": [
            _ride("horse", "Horse", "mount", seller="animals", pace=600, cargo=10, seats=1, size=3, feed=300,
                  price=40_000, hire=1_200, description="A saddle horse."),
            _BICYCLE,
            _ride("wagon", "Wagon", "wagon", seller="animals", pace=1100, cargo=180, seats=3, size=10, feed=350,
                  price=60_000, hire=1_500, description="A covered wagon and its team."),
        ],
        "storage_fees": {"stable": 200, "park": 100}, "fuel": {"name": "", "supply": "none"},
        "line_roles": ["rail", "coach", "boat", "ship", "air", "cab"],
    },
    "modern": {
        "rides": [
            _BICYCLE,
            _ride("motorbike", "Motorbike", "mount", seller="vehicles", pace=300, cargo=10, seats=1, size=3,
                  price=70_000, hire=1_700, upkeep="fuel", tank=6, hours_per_unit=2, storage="park",
                  description="A road motorbike with a pillion seat."),
            _ride("car", "Car", "vehicle", seller="vehicles", pace=200, cargo=60, seats=4, size=8, price=250_000,
                  hire=5_000, upkeep="fuel", tank=12, hours_per_unit=2, storage="park", sheltered=True,
                  description="A family car."),
            _ride("van", "Van", "vehicle", seller="vehicles", pace=250, cargo=100, seats=2, size=10, price=300_000,
                  hire=6_000, upkeep="fuel", tank=16, hours_per_unit=2, storage="park", sheltered=True,
                  description="A boxy van with room for goods."),
        ],
        "storage_fees": {"stable": 200, "park": 150}, "fuel": {"name": "Petrol", "supply": "plenty"},
        "line_roles": ["coach", "rail", "boat", "air", "cab"],
    },
    "future": {
        "rides": [
            _ride("e_bike", "E-bike", "mount", seller="vehicles", pace=400, cargo=5, seats=0, size=2, price=60_000,
                  hire=1_500, upkeep="fuel", tank=4, hours_per_unit=3, storage="park",
                  description="A folding electric bike."),
            _ride("hover_car", "Hover car", "vehicle", seller="vehicles", pace=150, cargo=40, seats=3, size=7,
                  price=300_000, hire=6_000, upkeep="fuel", tank=20, hours_per_unit=2, storage="park",
                  sheltered=True, description="A compact hover car."),
            _ride("cargo_drone", "Cargo drone", "pack", seller="vehicles", pace=1000, led_pace=800, cargo=40,
                  seats=0, size=2, price=40_000, hire=1_200, upkeep="fuel", tank=8, hours_per_unit=2,
                  storage="park", description="A hovering cargo drone that follows its owner."),
        ],
        "storage_fees": {"stable": 200, "park": 150}, "fuel": {"name": "Charge", "supply": "plenty"},
        "line_roles": ["rail", "air", "cab"],
    },
    "post_collapse": {
        "rides": [
            _BICYCLE,
            _ride("scrap_bike", "Scrap bike", "mount", seller="vehicles", pace=350, cargo=10, seats=1, size=3,
                  price=60_000, hire=1_600, upkeep="fuel", tank=4, hours_per_unit=2, storage="park",
                  description="A motorbike welded together from wrecks."),
            _ride("handcart", "Handcart", "pack", seller="vehicles", pace=1100, cargo=25, seats=0, size=2,
                  price=12_000, hire=500, upkeep="none", storage="none", description="A two-wheeled handcart."),
            _ride("draft_animal", "Draft animal", "wagon", seller="animals", pace=1200, cargo=120, seats=1, size=9,
                  feed=300, price=40_000, hire=1_000, description="A cart behind a hardy draft animal."),
        ],
        "storage_fees": {"stable": 200, "park": 100}, "fuel": {"name": "Fuel", "supply": "scarce"},
        "line_roles": ["caravan", "boat"],
    },
}

# Today's two carriers, kept by every running campaign (section 3, "Legacy rides"): figures in copper, as they were.
LEGACY: dict[str, dict[str, Any]] = {
    "pack_animal": {"id": "pack_animal", "name": "Pack animal", "description": "", "role": "pack",
                    "seller": "animals", "ways": ["road", "track"], "pace": 1100, "led_pace": 0, "cargo": 40,
                    "seats": 0, "size": 3, "upkeep": "feed", "feed": 2, "tank": 0, "hours_per_unit": 0,
                    "price": 150, "hire": 5, "storage": "stable", "sheltered": False, "legacy": True},
    "cart": {"id": "cart", "name": "Cart", "description": "", "role": "wagon", "seller": "animals", "ways": ["road"],
             "pace": 1250, "led_pace": 0, "cargo": 150, "seats": 1, "size": 10, "upkeep": "feed", "feed": 1,
             "tank": 0, "hours_per_unit": 0, "price": 150 * 2, "hire": 8, "storage": "stable", "sheltered": False,
             "legacy": True},
}
LEGACY_STORAGE_FEES = {"stable": 1, "park": 1}  # a running campaign's fees, in copper, where its world names none


def half_up(numerator: int, denominator: int) -> int:
    return (2 * int(numerator) + int(denominator)) // (2 * int(denominator))


def _copper(meals_k: int, meal: int) -> int:
    return max(1, half_up(int(meals_k) * int(meal), K)) if meals_k > 0 else 0


def out_of_band(ride: Mapping[str, Any]) -> list[str]:
    """Why a ride (its figures in meals, thousandths) is outside its role's bands: [] when it is inside."""
    role = _s(ride.get("role"))
    if role not in ROLES:
        return [f"role {role!r} is not one of {', '.join(ROLES)}"]
    wrong = []
    bands = BANDS[role]
    for key, (low, high) in bands.items():
        if key == "led_pace" and not ride.get("led_pace"):
            continue
        if key == "feed" and _s(ride.get("upkeep")) != "feed":
            continue
        value = int(ride.get(key) or 0)
        if not low <= value <= high:
            wrong.append(f"{key} {value} outside {low} to {high}")
    if _s(ride.get("upkeep")) not in UPKEEPS:
        wrong.append("upkeep is not feed, fuel or none")
    if _s(ride.get("upkeep")) == "fuel":
        for key, (low, high) in FUEL_BANDS.items():
            if not low <= int(ride.get(key) or 0) <= high:
                wrong.append(f"{key} outside {low} to {high}")
    if not set(_l(ride.get("ways"))) <= set(ROLE_WAYS[role]) or not _l(ride.get("ways")):
        wrong.append(f"ways outside {', '.join(ROLE_WAYS[role])}")
    if _s(ride.get("storage")) not in STORAGES or _s(ride.get("seller")) not in SELLERS:
        wrong.append("storage or seller unknown")
    breakdown = ride.get("breakdown")
    if breakdown is not None and (not isinstance(breakdown, int) or isinstance(breakdown, bool)
                                  or not BREAKDOWN_BAND[0] <= breakdown <= BREAKDOWN_BAND[1]):
        wrong.append(f"breakdown outside {BREAKDOWN_BAND[0]} to {BREAKDOWN_BAND[1]}")
    return wrong


def resolved(world: Mapping[str, Any], world_model: Mapping[str, Any], *, legacy: bool = False) -> dict[str, Any]:
    """The world's travel definitions resolved into the campaign (section 3, end): its era (``eras.era_of``), its
    rides (the world's own, else its era kit's, the world's renames and removals applied) with their money in whole
    copper at the world's meal, its storage fees and its tank fuel; ``legacy`` adds today's two carriers (a running
    campaign's upgrade). Deterministic: the same world gives the same definitions."""
    from app.apps.rpg.rules.economy.pricing import median_meal
    from app.apps.rpg.rules.eras import era_of

    authored = _d(world.get("travel")) or _d(world_model.get("travel_authored"))
    era = era_of({**dict(world), "travel": authored})
    kit = KITS[era]
    meal = median_meal(world_model)
    own = [_d(row) for row in _l(authored.get("rides")) if _s(_d(row).get("id"))]
    removed = {_s(ride) for ride in _l(authored.get("remove"))}
    renamed = _d(authored.get("rename"))
    rows: list[dict[str, Any]] = []
    for base in kit["rides"]:
        if base["id"] in removed:
            continue
        row = dict(base)
        if _s(renamed.get(base["id"])):
            row["name"] = _s(renamed.get(base["id"]))
        rows.append(row)
    for row in own:  # the world's own rides, added or replacing a kit's of the same id, inside the bands
        if out_of_band(row):
            continue
        rows = [kept for kept in rows if kept["id"] != _s(row.get("id"))] + [{**_ride(
            _s(row["id"]), _s(row.get("name")) or _s(row["id"]), _s(row["role"]), seller=_s(row.get("seller")),
            pace=int(row.get("pace") or 0), cargo=int(row.get("cargo") or 0), seats=int(row.get("seats") or 0),
            size=int(row.get("size") or 0), price=int(row.get("price") or 0), hire=int(row.get("hire") or 0),
            upkeep=_s(row.get("upkeep")) or "feed", feed=int(row.get("feed") or 0),
            led_pace=int(row.get("led_pace") or 0), tank=int(row.get("tank") or 0),
            hours_per_unit=int(row.get("hours_per_unit") or 0), storage=_s(row.get("storage")) or "stable",
            sheltered=row.get("sheltered") is True, ways=tuple(_s(way) for way in _l(row.get("ways"))),
            description=_s(row.get("description")),
            breakdown=row["breakdown"] if isinstance(row.get("breakdown"), int) else None)}]
    rides: dict[str, dict[str, Any]] = {}
    for row in rows:
        rides[row["id"]] = {**row, "feed": _copper(row["feed"], meal) if row["upkeep"] == "feed" else 0,
                            "price": _copper(row["price"], meal), "hire": _copper(row["hire"], meal),
                            "legacy": False}
    if legacy:
        for ride_id, row in LEGACY.items():
            rides.setdefault(ride_id, dict(row))
    fees_meals = {**kit["storage_fees"], **{key: int(value) for key, value in _d(authored.get("storage_fees")).items()
                                            if key in kit["storage_fees"] and isinstance(value, int)}}
    fees = {key: (_copper(value, meal) if value else 0) for key, value in fees_meals.items()}
    fuel = {**kit["fuel"], **{key: value for key, value in _d(authored.get("fuel")).items() if key in ("name", "supply")}}
    return {"version": 1, "era": era, "meal": meal, "rides": dict(sorted(rides.items())), "storage_fees": fees,
            "fuel": {"name": _s(fuel.get("name")), "supply": _s(fuel.get("supply")) or "none",
                     "by_place": {_s(key): _s(value) for key, value in _d(_d(authored.get("fuel")).get("by_place")).items()}},
            "line_roles": list(kit["line_roles"]),
            # its lines (section 10), each of a role its era's kit gives a line, with their published times
            "lines": _lines(authored, world_model, meal, kit["line_roles"]),
            # the permits its roads require (phase 3, Q-338), priced at its meal and sold where the roads begin
            "permits": _permits.resolved(authored, world_model, meal)}


def _lines(authored: Mapping[str, Any], world_model: Mapping[str, Any], meal: int, roles: Any) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.lines import resolved as resolved_lines

    kept = [_d(line) for line in _l(authored.get("lines")) if _s(_d(line).get("role")) in set(roles)]
    return resolved_lines({"lines": kept}, world_model, meal)


# -- reading the campaign -------------------------------------------------------------------------------------------
def travel_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The campaign's resolved travel definitions ({} before they are resolved)."""
    return _d(_d(_sections.world_model_of(simulation)).get("travel"))


def definition_of(simulation: Mapping[str, Any], ride_id: str) -> dict[str, Any]:
    """A ride's resolved figures by its id ({} for none): the campaign's, the legacy carriers' as they were for a
    campaign resolved before them."""
    found = _d(_d(travel_of(simulation).get("rides")).get(ride_id))
    return found or (dict(LEGACY[ride_id]) if ride_id in LEGACY else {})


def ride_id_of(row: Mapping[str, Any]) -> str:
    """The ride a pack row is (its definition ``carry:<ride id>``, hired or owned); "" for any other row."""
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    definition = definition_id_of(row).removesuffix(HIRED)
    if not definition.startswith(RIDE_PREFIX):
        return ""
    return definition.removeprefix(RIDE_PREFIX).split(":", 1)[0]


def is_ride_row(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    ride = ride_id_of(row)
    return bool(ride) and bool(definition_of(simulation, ride))


def ride_rows(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every ride the hero has, wherever it is, in row-id order."""
    player = _d(_sections.player_state_of(simulation))
    rows = [_d(row) for row in _l(_d(_sections.inventory_state_of(player)).get("items"))]
    return sorted((row for row in rows if is_ride_row(simulation, row)), key=lambda row: _s(row.get("item_id")))


def place_of(row: Mapping[str, Any]) -> tuple[str, str]:
    """(where a ride is, the place id): ``with_party`` (""), or ``parked`` / ``waiting`` at a place."""
    kind = _s(row.get("place")) or WITH_PARTY
    return (kind, _s(row.get("place_id"))) if kind in (PARKED, WAITING) else (WITH_PARTY, "")


def rides_told(simulation: Mapping[str, Any]) -> list[str]:
    """The hero's rides and where each stands, as the status tells them (how one left behind is had again)."""
    from app.apps.rpg.rules.economy.carrying import HIRED_UNTIL, is_hired

    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    told = []
    for row in ride_rows(simulation):
        where, place = place_of(row)
        name = _s(row.get("name")) or _s(definition_of(simulation, ride_id_of(row)).get("name"))
        facts = ["with you" if where == WITH_PARTY
                 else f"left at {_s(_d(places.get(place)).get('name')) or place}, to be taken back there"]
        if row.get("broken") is True:
            facts.append("broken down")
        if is_hired(row):
            facts.append(f"yours to use through day {int(row.get(HIRED_UNTIL) or 0) + 1}")
        told.append(f"{name} ({', '.join(facts)})")
    return [f"Your rides: {', '.join(told)}."] if told else []


def rides_with_party(simulation: Mapping[str, Any], *, day: int | None = None) -> list[dict[str, Any]]:
    """The rides with the party (section 9): what capacity, pace, the assignment and the play screen read. A hired
    one counts through its last day (``hired_until``) when ``day`` is given."""
    from app.apps.rpg.rules.economy.carrying import HIRED_UNTIL, is_hired

    found = []
    for row in ride_rows(simulation):
        if place_of(row)[0] != WITH_PARTY:
            continue
        if day is not None and is_hired(row) and int(row.get(HIRED_UNTIL) or 0) < day:
            continue
        found.append(row)
    return found


def per_unit(ride: Mapping[str, Any]) -> int:
    """A powered ride's minutes on one unit of fuel (section 8)."""
    return max(1, int(ride.get("hours_per_unit") or 0) * 60)


def fuel_left(row: Mapping[str, Any], ride: Mapping[str, Any]) -> int:
    """The minutes a powered ride can still run: its units not yet used up, less the minutes run on the one in use.
    A ride without fuel runs without end (``-1``)."""
    if _s(ride.get("upkeep")) != "fuel":
        return -1
    units = int(row.get("fuel_units") or 0)
    return max(0, units * per_unit(ride) - int(row.get("fuel_minutes_used") or 0)) if units > 0 else 0


def burned(row: Mapping[str, Any], ride: Mapping[str, Any], minutes: int) -> tuple[int, int]:
    """A powered ride's tank after ``minutes`` more operated (section 8): (``fuel_units``, ``fuel_minutes_used``).
    A function of the total operated minutes alone; an empty tank is (0, 0)."""
    per = per_unit(ride)
    units = int(row.get("fuel_units") or 0)
    total = int(row.get("fuel_minutes_used") or 0) + max(0, minutes)
    used_up, over = divmod(total, per)
    units = max(0, units - used_up)
    return (units, over) if units > 0 else (0, 0)


def figures_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    return definition_of(simulation, ride_id_of(row))


__all__ = ["BANDS", "HIRED", "K", "KITS", "LEGACY", "PARKED", "RIDE_PREFIX", "ROLES", "ROLE_WAYS", "WAITING",
           "WITH_PARTY", "burned", "definition_of", "figures_of", "fuel_left", "per_unit", "is_ride_row", "out_of_band", "place_of", "resolved",
           "ride_id_of", "ride_rows", "rides_told", "rides_with_party", "travel_of"]

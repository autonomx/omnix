"""What a world's author writes of its buildings (docs/rpg/design/building-and-places.md, section 12): the play section
``place_works``. Pure.

``{"settlements": {id: {plots, public_works: [{kind, place_id?, road?}]}}, "names": {kind: words},
"places": {id: {condition, line, keeps, no_repair}}, "place_outcomes": [{when, place, condition, line, once}]}``,
all of it optional. A settlement's id is a town's or a district's. ``clean`` reads the shape alone; ``findings`` and
``notes`` check it against the world as a launch grounds it; ``held`` is what a launch keeps of a section that no
longer fits (the author may adopt another atlas after the release): the game never stops for it.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.places_book import OUT_OF_USE, SOUND, STEPS
from app.apps.rpg.rules.places import condition as C
from app.apps.rpg.rules import whose_place
from app.apps.rpg.foundation.state.settlements import land_of, settlement_at, settlement_of
from app.apps.rpg.foundation.state.place_condition import building_of

DISTRICT = "district"
SIZES = ("hamlet", "village", "town", "city")
PLOTS = {"hamlet": 2, "village": 3, "town": 4, DISTRICT: 2, "city": 6}  # section 8.1
NAME_MOST, LINE_MOST, OUTCOMES_MOST = 40, 300, 60


@dataclass(frozen=True)
class PublicWork:
    """One kind of public work (section 10.1): the smallest settlement that can have it, and what it takes."""

    kind: str
    name: str
    least: str
    hands: int
    materials: int


PUBLIC_WORKS: dict[str, PublicWork] = {row.kind: row for row in (
    PublicWork("granary", "granary", "village", 150, 150),
    PublicWork("wall", "wall", "village", 500, 600),
    PublicWork("watch_house", "watch house", "village", 120, 120),
    PublicWork("market_hall", "market hall", "town", 250, 250),
    PublicWork("bridge", "bridge", "village", 200, 250),
    PublicWork("school", "school", "town", 180, 150),
    PublicWork("infirmary", "infirmary", "town", 200, 200),
)}
BRIDGE = "bridge"


def _line(value: Any, most: int) -> str | None:
    """One line of words within ``most``, None for anything else."""
    text = value.strip() if isinstance(value, str) else None
    return text if text is not None and len(text) <= most and "\n" not in text and "\r" not in text else None


def clean(raw: Any) -> tuple[dict[str, Any], list[str]]:
    """The section as it reads, with what is wrong in its shape; what is wrong is left out."""
    problems: list[str] = []
    if raw in (None, {}):
        return {}, problems
    if not isinstance(raw, Mapping):
        return {}, ["section"]
    problems += [f"key:{key}" for key in sorted(map(str, set(raw) - {"settlements", "names", "places", "place_outcomes"}))]
    section = {"settlements": _settlements(raw.get("settlements"), problems), "names": _names(raw.get("names"), problems),
               "places": _places(raw.get("places"), problems),
               "place_outcomes": _outcomes(raw.get("place_outcomes"), problems)}
    return {key: value for key, value in section.items() if value}, problems


def _rows(raw: Any, name: str, problems: list[str]) -> list[tuple[str, dict[str, Any]]]:
    if raw is not None and not isinstance(raw, Mapping):
        problems.append(name)
        return []
    kept = []
    for key, row in sorted(_d(raw).items()):
        if not _s(key) or not isinstance(row, Mapping):
            problems.append(f"{name}:{key}")
            continue
        kept.append((str(key), dict(row)))
    return kept


def _settlements(raw: Any, problems: list[str]) -> dict[str, Any]:
    kept: dict[str, Any] = {}
    for key, row in _rows(raw, "settlements", problems):
        made: dict[str, Any] = {}
        plots = row.get("plots")
        if isinstance(plots, int) and not isinstance(plots, bool) and plots >= 0:
            made["plots"] = plots
        elif plots is not None:
            problems.append(f"settlements:{key}:plots")
        works = []
        for work in _l(row.get("public_works")):
            work = _d(work)
            kind = _s(work.get("kind"))
            if kind not in PUBLIC_WORKS or (_s(work.get("road")) and kind != BRIDGE):
                problems.append(f"settlements:{key}:public_works")
                continue
            works.append({"kind": kind, **{name: _s(work.get(name)) for name in ("place_id", "road") if _s(work.get(name))}})
        if row.get("public_works") is not None and not isinstance(row.get("public_works"), list):
            problems.append(f"settlements:{key}:public_works")
        if works:
            made["public_works"] = works
        if made:
            kept[key] = made
    return kept


def _names(raw: Any, problems: list[str]) -> dict[str, str]:
    if raw is not None and not isinstance(raw, Mapping):
        problems.append("names")
    kept = {}
    for kind, words in sorted(_d(raw).items()):
        text = _line(words, NAME_MOST)
        if kind not in PUBLIC_WORKS or not text:
            problems.append(f"names:{kind}")
            continue
        kept[str(kind)] = text
    return kept


def _places(raw: Any, problems: list[str]) -> dict[str, Any]:
    kept: dict[str, Any] = {}
    for key, row in _rows(raw, "places", problems):
        made: dict[str, Any] = {name: True for name in ("keeps", "no_repair") if row.get(name) is True}
        problems += [f"places:{key}:{name}" for name in ("keeps", "no_repair") if row.get(name) not in (None, True, False)]
        condition = row.get("condition")
        if condition in STEPS:
            if condition != SOUND:
                made["condition"] = condition
        elif condition is not None:
            problems.append(f"places:{key}:condition")
        line = _line(row.get("line"), LINE_MOST)
        if line and "condition" in made:
            made["line"] = line
        elif line is None and row.get("line") is not None:
            problems.append(f"places:{key}:line")
        if made:
            kept[key] = made
    return kept


def _outcomes(raw: Any, problems: list[str]) -> list[dict[str, Any]]:
    if raw is not None and not isinstance(raw, list):
        problems.append("place_outcomes")
    rows = _l(raw)
    if len(rows) > OUTCOMES_MOST:
        problems.append("place_outcomes:too_many")
    kept = []
    for index, row in enumerate(rows[:OUTCOMES_MOST]):
        row = _d(row)
        when = {_s(fact): value for fact, value in _d(row.get("when")).items()
                if _s(fact) and isinstance(value, (bool, int, str))}
        line = _line(row.get("line") or "", LINE_MOST)
        wrong = (not when or len(when) != len(_d(row.get("when"))) or not _s(row.get("place"))
                 or row.get("condition") not in STEPS or line is None
                 or row.get("once") not in (None, True, False))
        if wrong:
            problems.append(f"place_outcomes:{index}")
            continue
        kept.append({"when": dict(sorted(when.items())), "place": _s(row.get("place")), "condition": row["condition"],
                     **({"line": line} if line else {}), **({"once": False} if row.get("once") is False else {})})
    return kept


# -- against the world --------------------------------------------------------------------------------------------


def size_of(world: Mapping[str, Any], settlement: str) -> str:
    """A settlement's size by its ground: a town's own (``town`` where none is written), ``district`` for one."""
    row = _d(_d(world.get("locations")).get(settlement))
    if not row:
        return DISTRICT
    size = _s(land_of(row).get("size"))
    return size if size in SIZES else "town"


def big_enough(size: str, kind: str) -> bool:
    """Whether a settlement of this size can have this kind of public work; a district counts as a town."""
    rank = SIZES.index("town" if size == DISTRICT else size)
    return rank >= SIZES.index(PUBLIC_WORKS[kind].least)


def roads_out(world: Mapping[str, Any], settlement: str) -> list[str]:
    """The roads and tracks that leave a settlement, by id: what a bridge or paving could mend."""
    from app.apps.rpg.foundation.core.wayside_spots import route_id_of
    from app.apps.rpg.rules.ways import walkable

    found = set()
    for route in (_d(row) for row in _l(world.get("routes"))):
        ends = {settlement_of(world, _s(route.get(name))) or _s(route.get(name)) for name in ("from", "to")}
        if settlement in ends and len(ends) == 2 and walkable(route):
            found.add(route_id_of(route))
    return sorted(found)


def _as_simulation(world: Mapping[str, Any]) -> dict[str, Any]:
    return {"world_model": dict(world)}


def _wrong(section: Mapping[str, Any], world: Mapping[str, Any]) -> list[tuple[str, tuple[Any, ...]]]:
    """Every row of a clean section that doesn't fit the world: its finding, and where it stands in the section."""
    from app.apps.rpg.rules.word.travel import settlements

    simulation = _as_simulation(world)
    places, towns = _d(world.get("locations")), set(settlements(world))
    found: list[tuple[str, tuple[Any, ...]]] = []
    for settlement, row in _d(section.get("settlements")).items():
        if settlement not in towns:
            found.append((f"play_section_unknown_settlement:place_works:{settlement}", ("settlements", settlement)))
            continue
        size = size_of(world, settlement)
        if int(row.get("plots") or 0) > PLOTS[size] * 2:
            found.append((f"play_section_too_many_plots:place_works:{settlement}", ("settlements", settlement, "plots")))
        seen: set[tuple[str, str]] = set()  # one of a kind, but a bridge on every road
        for index, work in enumerate(_l(row.get("public_works"))):
            kind, at = _s(work.get("kind")), ("settlements", settlement, "public_works", index)
            one = (kind, _s(work.get("road")) if kind == BRIDGE else "")
            if one in seen:
                found.append((f"play_section_work_twice:place_works:{settlement}:{kind}", at))
            seen.add(one)
            if not big_enough(size, kind):
                found.append((f"play_section_work_too_small:place_works:{settlement}:{kind}", at))
            if _s(work.get("place_id")) and _s(work.get("place_id")) not in places:
                found.append((f"play_section_unknown_place:place_works:{_s(work.get('place_id'))}", at))
            elif _s(work.get("place_id")) and settlement_at(simulation, _s(work.get("place_id"))) != settlement:
                found.append((f"play_section_work_elsewhere:place_works:{settlement}:{_s(work.get('place_id'))}", at))
            elif _s(work.get("place_id")) == settlement:
                found.append((f"play_section_not_a_building:place_works:{settlement}", at))
            if kind == BRIDGE and _s(work.get("road")) not in roads_out(world, settlement):
                found.append((f"play_section_work_no_road:place_works:{settlement}", at))
    named = [(place, ("places", place)) for place in _d(section.get("places"))]
    named += [(_s(row.get("place")), ("place_outcomes", index)) for index, row in enumerate(_l(section.get("place_outcomes")))]
    for place, at in named:
        if place not in places:
            found.append((f"play_section_unknown_place:place_works:{place}", at))
        elif not whose_place.is_building(simulation, place):
            found.append((f"play_section_not_a_building:place_works:{place}", at))
    return found


def findings(section: Any, world: Mapping[str, Any]) -> tuple[str, ...]:
    """Everything that refuses a release, as codes."""
    kept, problems = clean(section)
    codes = [f"play_section_invalid:place_works:{problem}" for problem in problems]
    codes += [code for code, _ in _wrong(kept, world)]
    codes += [f"play_section_ruins_a_quest:place_works:{row['place']}:{quest}"
              for row in _l(kept.get("place_outcomes")) if row["condition"] in OUT_OF_USE
              for quest in _quests_ruined(world, row)]
    return tuple(dict.fromkeys(codes))


def _quests_ruined(world: Mapping[str, Any], outcome: Mapping[str, Any]) -> list[str]:
    """The quests that need a place an outcome ruins or shuts: a step is there, or whoever it asks for works or sells
    there. Not the quest that brings the outcome about, nor one that the outcome's own facts forbid."""
    place, when = _s(outcome.get("place")), _d(outcome.get("when"))
    simulation = _as_simulation(world)

    def there(other: str) -> bool:
        return bool(other) and (other == place or building_of(simulation, other) == place)

    ruined = []
    for quest_id, quest in sorted(_d(world.get("quests")).items()):
        quest = _d(quest)
        forbids = _d(quest.get("forbids"))
        if any(fact in forbids and forbids[fact] == value for fact, value in when.items()):
            continue
        parts = [quest.get("steps"), quest.get("layers")]
        if set(when) & set(_written(parts + [quest.get("sets")])):
            continue
        asked = list(_asked(parts))
        # the first step's place is among a quest's ``locations`` as the lore names them
        places = {*map(_s, _l(quest.get("locations"))), *(row["subject"] for row in asked if row["kind"] == "reach")}
        people = {_s(quest.get("giver_id")), *(row["target"] for row in asked if row["kind"] in {"give", "check"}),
                  *(row["subject"] for row in asked if row["kind"] in {"talk", "regard", "companion"})} - {""}
        goods = {row["subject"] for row in asked if row["kind"] == "hold"}
        if (any(there(other) for other in places) or any(there(_work_place(simulation, npc)) for npc in sorted(people))
                or _sold_only(world, goods, there)):
            ruined.append(_s(quest_id))
    return ruined


def _asked(value: Any) -> Iterable[dict[str, str]]:
    """Every condition a quest's steps or layers ask for."""
    if isinstance(value, Mapping):
        if isinstance(value.get("kind"), str) and isinstance(value.get("subject"), str):
            yield {"kind": value["kind"], "subject": value["subject"], "target": _s(value.get("target"))}
        for item in value.values():
            yield from _asked(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _asked(item)


def _written(value: Any) -> Iterable[str]:
    """Every fact a quest's parts write (``sets``)."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key == "sets":
                yield from (_s(_d(row).get("fact")) for row in _l(item))
            yield from _written(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            if isinstance(item, Mapping) and isinstance(item.get("fact"), str) and "value" in item and "kind" not in item:
                yield item["fact"]
            yield from _written(item)


def _work_place(simulation: Mapping[str, Any], npc: str) -> str:
    from app.apps.rpg.rules.occupation import work_of

    work = work_of(simulation, npc)
    return work.place if work is not None else ""


def _sold_only(world: Mapping[str, Any], goods: set[str], there: Any) -> bool:
    """Whether something asked for is sold at the place and nowhere else."""
    if not goods:
        return False
    sold: dict[str, set[bool]] = {}
    for provider, offers in _d(world.get("offers")).items():
        at = there(_s(_d(_d(world.get("providers")).get(provider)).get("location_id")))
        for offer in _l(offers):
            added = {_s(_d(item).get("item_id")) for item in _l(_d(_d(offer).get("effects")).get("items_added"))}
            for item in added & goods:
                sold.setdefault(item, set()).add(at)
    return any(places == {True} for places in sold.values())


def notes(section: Any, world: Mapping[str, Any]) -> tuple[str, ...]:
    """What a release reports without refusing."""
    from app.apps.rpg.rules.places.serving import HEALING, LODGING, kinds_in
    from app.apps.rpg.rules.word.travel import settlements

    kept, _ = clean(section)
    simulation = _as_simulation(world)
    places = _d(kept.get("places"))
    outcomes = _l(kept.get("place_outcomes"))
    codes = [f"play_section_outcome_no_line:place_works:{row['place']}" for row in outcomes
             if row["condition"] != SOUND and not row.get("line")]
    falls = {row["place"] for row in outcomes if row["condition"] in OUT_OF_USE} \
        | {place for place, row in places.items() if row.get("no_repair") or row.get("condition") in OUT_OF_USE}
    kept_whole = {place for place, row in places.items() if row.get("keeps")}
    for settlement in settlements(world):
        buildings = C.buildings_of(simulation, settlement)
        if not buildings:
            codes.append(f"play_section_no_buildings:place_works:{settlement}")
            continue
        if falls & set(buildings):
            serving = kinds_in(simulation, settlement)
            codes += [f"play_section_last_{kind}_falls:place_works:{serving[kind][0]}" for kind in (LODGING, HEALING)
                      if serving[kind] and set(serving[kind]) <= falls]
        if len(kept_whole & set(buildings)) * 2 > len(buildings):
            codes.append(f"play_section_too_many_kept:place_works:{settlement}")
    return tuple(dict.fromkeys(codes))


def held(section: Any, world: Mapping[str, Any]) -> dict[str, Any]:
    """The section as a campaign keeps it: plots down to what the size allows, and without the rows that don't fit
    the world as it was launched."""
    kept, _ = clean(section)
    kept = json.loads(json.dumps(kept))
    gone = dict.fromkeys(tuple(at) for _, at in _wrong(kept, world))  # one row can be wrong twice
    for at in sorted(gone, key=lambda at: at[-1] if isinstance(at[-1], int) else -1, reverse=True):
        part: Any = kept
        for key in at[:-1]:
            part = part.get(key, {}) if isinstance(part, dict) else part
        if at[-1] == "plots":
            part["plots"] = PLOTS[size_of(world, at[1])] * 2
        elif isinstance(part, list):
            if at[-1] < len(part):
                part.pop(at[-1])
        elif isinstance(part, dict):
            part.pop(at[-1], None)
    return {key: value for key, value in kept.items() if value}


def opening(section: Mapping[str, Any], minute: int) -> dict[str, Any]:
    """The rows a campaign begins with for the ruins its author wrote, and that the hero knows of them (3.5): whoever
    lives in a world knows its old ruins."""
    rows = {place: row for place, row in _d(section.get("places")).items() if _s(_d(row).get("condition"))}
    if not rows:
        return {}
    return {"conditions": {place: {"condition": row["condition"], "cause": "author", "by": "", "since": minute // C.DAY,
                                   "was": SOUND, "line": _s(row.get("line"))} for place, row in sorted(rows.items())},
            "hero_knows": {place: {"condition": row["condition"], "minute": minute} for place, row in sorted(rows.items())}}


# -- in play ------------------------------------------------------------------------------------------------------


def section_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own section, as the campaign was launched with it."""
    return _d(C.world_of(simulation).get("place_works"))


def place_row(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """What the author wrote of a building: ``keeps``, ``no_repair``, and how it stood when the campaign began."""
    return _d(_d(section_of(simulation).get("places")).get(place_id))


def outcome_key(row: Mapping[str, Any]) -> str:
    """What tells one outcome from another: its place, its condition and what it waits for."""
    return "|".join([_s(row.get("place")), _s(row.get("condition")),
                     json.dumps(_d(row.get("when")), sort_keys=True, ensure_ascii=False)])


__all__ = ["BRIDGE", "DISTRICT", "PLOTS", "PUBLIC_WORKS", "PublicWork", "SIZES", "big_enough", "clean", "findings",
           "held", "notes", "opening", "outcome_key", "place_row", "roads_out", "section_of", "size_of"]

"""A city with somebody to play with, for the tests of games and contests (leisure.md): Aurelia's, with Orik in it."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from tests.unit.rpg.crafts_world import CITY, _fresh, richer

HORN = "location:t:horn"
ORIK, TOVA = "npc:t:orik", "npc:t:tova"
DICE = {"id": "game:t:bones", "name": "bones", "kind": "chance"}
CARDS = {"id": "game:t:crowns", "name": "a hand of crowns", "kind": "skill", "attribute": "intelligence"}
ARM = {"id": "game:t:arm", "name": "arm-wrestling", "kind": "body", "attribute": "strength"}
BOW = {"id": "game:t:archery", "name": "archery", "kind": "body", "attribute": "dexterity", "weapon": "bow"}
GAMES = [DICE, CARDS, ARM, BOW]
AFTERNOON = 14 * 60  # an hour at which those without work are about


def at(doc: dict[str, Any], minute: int, *, days: int = 0) -> dict[str, Any]:
    """The same document at a minute of its day, ``days`` later, as the world's tick leaves the clock."""
    environment = doc["simulation_state"]["environment"]
    environment["absolute_minutes"] = (environment["absolute_minutes"] // 1440 + days) * 1440 + minute
    return doc


def moved(doc: dict[str, Any], place: str = HORN) -> dict[str, Any]:
    name = doc["simulation_state"]["world_model"]["locations"][place]["name"]
    present = doc["simulation_state"]["present_npc_state"]
    doc = reduce(doc, [c.LocationChanged(location_id=place, location_name=name)])[0]
    doc["simulation_state"]["present_npc_state"] = {**present, "location_id": place}
    return doc


def gaming_city(*, games: list[dict[str, Any]] | None = None, copper: int = 0) -> dict[str, Any]:
    """The hero in the city's tavern with Orik and Tova, who have no work there, and the world's games."""
    doc = _fresh()
    simulation = doc["simulation_state"]
    world = simulation["world_model"]
    world["games"] = [dict(row) for row in (GAMES if games is None else games)]
    world["locations"][HORN] = {"location_id": HORN, "name": "The Horn", "services": ["drink"], "exits": {"out": CITY},
                                "land": {**world["locations"][CITY]["land"]}}
    for who, name in ((ORIK, "Orik"), (TOVA, "Tova")):
        world["npcs"][who] = {"name": name, "role": "carter", "location_id": HORN}
    simulation["present_npc_state"] = {"location_id": HORN, "present_npc_ids": [ORIK, TOVA]}
    doc = at(moved(doc), AFTERNOON)
    return richer(doc, copper) if copper else doc


FAIR = CITY
MORNING, NOON = 9 * 60, 12 * 60
MEDAL = "item:t:ribbon"
PRIZE = {"id": MEDAL, "name": "Ribbon Bow", "type": "weapon", "gear": {"kind": "bow", "rarity": "uncommon"}}


def fair_city(count: int = 9, *, game: str = "game:t:archery", prize: str = "", minute: int = MORNING, copper: int = 0,
              no_work: bool = False) -> dict[str, Any]:
    """The hero at the city's fair on the morning of its festival, with ``count`` grown people living there."""
    from app.apps.rpg.rules.belief import world as W

    doc = moved(gaming_city(copper=copper), FAIR)
    simulation = doc["simulation_state"]
    world = simulation["world_model"]
    for who in [who for who, row in world["npcs"].items() if row.get("location_id") in {CITY, HORN}]:
        del world["npcs"][who]
    for at_ in range(count):
        world["npcs"][f"npc:t:{at_}"] = {"name": f"Runner {'ABCDEFGHIJKLMNOP'[at_]}", "role": "carter", "location_id": CITY}
    world["items"].append(dict(PRIZE))
    day = simulation["environment"]["absolute_minutes"] // 1440
    calendar = W.calendar_of(simulation)
    festival = {"name": "Harvest Fair", "day_of_year": W.day_of_year(calendar, day), "no_work": no_work,
                "contest": {"game": game, **({"prize": prize} if prize else {})}}
    checked, findings = W.checked(
        {"creeds": [], "cultures": [{"id": "plains", "name": "Plainsfolk", "festivals": [festival]}],
         "places": {CITY: {"creeds": {}, "culture": "plains"}}},
        calendar=calendar, locations=world["locations"], regions=[row.get("region_id") for row in world["locations"].values()])
    assert not findings, findings
    world["belief"] = checked
    simulation["present_npc_state"] = {"location_id": CITY, "present_npc_ids": []}
    return at(doc, minute)


__all__ = ["ARM", "BOW", "CARDS", "CITY", "DICE", "FAIR", "GAMES", "HORN", "MEDAL", "ORIK", "TOVA", "at", "fair_city", "gaming_city", "moved",
           "richer"]

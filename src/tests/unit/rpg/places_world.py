"""Aurelia's campaign with a few buildings in Starfall, for the tests of building-and-places.md: Brindle's smithy (with
a loft over it), Orik's inn, a public hall and a barn nobody uses. Each test asks for its own copy."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
TOWN, CITY = "location:aurelia:starfall-village", "location:aurelia:valecourt"
GUILD, GROVE = "location:aurelia:wayfarer-guild", "location:aurelia:arrival-grove"
SMITHY, LOFT, INN, HALL, BARN = "loc:t:smithy", "loc:t:smithy:loft", "loc:t:inn", "loc:t:hall", "loc:t:barn"
BRINDLE, ORIK, MIRI = "npc:brindle-gearwing", "npc:orik-stonewake", "npc:miri-kestrel"
DAY = 1440


def document() -> dict:
    doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    world = doc["simulation_state"]["world_model"]
    ground = {"kind": "building", "setting": "plain", "terrain": "temperate", "settlement": TOWN}

    def put(place: str, name: str, **row: object) -> None:
        world["locations"][place] = {"name": name, "description": f"{name}, of old timber.", "land": dict(ground),
                                     "services": [], "exits": [TOWN], **row}

    put(SMITHY, "Gearwing's Smithy")
    put(LOFT, "The Loft", site_id=SMITHY)
    put(INN, "The Drowsy Mason", services=["lodging", "meal", "drink"])
    put(HALL, "The Moot Hall")
    put(BARN, "The Old Barn")
    region = str(world["locations"][TOWN].get("region_id") or "")
    for place in (SMITHY, LOFT, INN, HALL, BARN) if region else ():
        world["locations"][place]["region_id"] = region
    world["providers"][BRINDLE]["location_id"] = SMITHY
    world["providers"][ORIK]["location_id"] = INN
    for npc, place in ((BRINDLE, SMITHY), (ORIK, INN)):
        world["npcs"][npc]["location_id"] = place
        world["routines"].append({"npc_id": npc, "schedule": [
            {"from_hour": 0, "to_hour": 7, "location_id": place, "activity": "sleeping", "state": "asleep"},
            {"from_hour": 7, "to_hour": 20, "location_id": place, "activity": "working", "state": "working"},
            {"from_hour": 20, "to_hour": 24, "location_id": TOWN, "activity": "talking", "state": "idle"}]})
        doc["simulation_state"]["npc_index"][npc]["location_id"] = place
    return doc


def atlas(doc: dict) -> dict:
    """The world's atlas with Starfall's buildings in the town, as a world's own would have them."""
    from app.apps.rpg.world.map_drawn import atlas_document, drawn_maps

    stored = atlas_document(drawn_maps(doc).atlas)
    roles = {SMITHY: "smithy", INN: "inn", HALL: "hall", BARN: "storehouse"}
    kept = [row for row in stored["places"] if row["location_id"] not in roles]
    return {**stored, "places": [*kept, *({"location_id": place, "kind": "building", "host": TOWN, "role": role}
                                          for place, role in roles.items())]}


def made(doc: dict, *changes) -> dict:
    return reduce(doc, list(changes))[0]


def hurt(doc: dict, place: str, condition: str, cause: str = "fire", **row: object) -> dict:
    return made(doc, c.PlaceConditionChanged(place_id=place, condition=condition, cause=cause, day=3, **row))


def sim(doc: dict) -> dict:
    return doc["simulation_state"]


def at_minute(doc: dict, minute: int) -> dict:
    """The campaign with its clock at ``minute``, and nothing else moved on."""
    environment = {**doc["simulation_state"].get("environment", {}), "absolute_minutes": minute}
    return made(doc, c.WorldTicked(simulation={"environment": environment}))


def day_passed(doc: dict, day: int) -> tuple[dict, list, list[str]]:
    """The campaign a midnight later, as the world's tick has it: the economy's day, then the places'."""
    from app.apps.rpg.rules.economy.world import economy_day
    from app.apps.rpg.rules.places.works import places_day

    moved, lines = economy_day(sim(doc), before=(day - 1) * DAY, after=day * DAY)
    doc = at_minute(made(doc, *moved), day * DAY)
    changes, said = places_day(sim(doc), day)
    return made(doc, *changes), changes, [*lines, *said]


def book(doc: dict) -> dict:
    return sim(doc)["world_economy"]


def works(doc: dict) -> dict:
    return book(doc).get("works", {})


def balanced(doc: dict) -> bool:
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.foundation.state.sections import copper_in

    return coin_book.balanced(book(doc), copper_in(sim(doc)["player_state"]["currency"]))

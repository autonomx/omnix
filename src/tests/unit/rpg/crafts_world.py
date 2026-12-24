"""A city with a smith's forge for the tests of the hero's trades (professions.md): Aurelia's, with things to make."""
from __future__ import annotations

from copy import deepcopy
import gzip
import json
from pathlib import Path
from typing import Any

from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.interactions.gear_items import definition, instance_row
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
CITY = "location:aurelia:valecourt"
SMITH = "npc:brenna"
KNIFE, SWORD, FINE, GRAND = "item:t:knife", "item:t:sword", "item:t:fine-sword", "item:t:grand-sword"
ONE = "item:t:the-one"
_DOCUMENT: list[dict[str, Any]] = []


def _fresh() -> dict[str, Any]:
    if not _DOCUMENT:
        doc = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
        _DOCUMENT.append(reduce(doc, [c.LocationChanged(location_id=CITY, location_name="Valecourt")])[0])
    return deepcopy(_DOCUMENT[0])


def thing(item_id: str, name: str, rarity: str, kind: str = "blade", **more: Any) -> dict[str, Any]:
    return {"id": item_id, "name": name, "type": "weapon", "gear": {"kind": kind, "rarity": rarity, **more}}


def forge_city(*, sells: tuple[str, ...] = (SWORD,), level: str = "master") -> dict[str, Any]:
    """The hero in the city with Brenna, a smith, who sells ``sells``; no trade begun and nothing to tell."""
    doc = _fresh()
    simulation = doc["simulation_state"]
    simulation["crafts"] = {}
    world = simulation["world_model"]
    world["items"] += [thing(KNIFE, "Plain Knife", "common", "knife"), thing(SWORD, "Keen Sword", "uncommon"),
                       thing(FINE, "Bright Sword", "rare"), thing(GRAND, "Grand Sword", "epic"),
                       thing(ONE, "Lone Sword", "rare", unique=True)]
    world["economy"]["goods"]["goods:metal"] = {"group": "metal", "base": 20, "bulk": 1, "spoils_k": 0}
    world["npcs"][SMITH] = {"name": "Brenna", "role": "smith", "location_id": CITY,
                            "trades": [{"trade": "smithing", "level": level}]}
    world["providers"][SMITH] = {"provider_id": SMITH, "provider_name": "Brenna", "location_id": CITY,
                                 "service_kinds": ["repair", "upgrade"]}
    world["offers"][SMITH] = [
        {"offer_id": f"offer:{one}", "name": one, "provider_id": SMITH,
         "price": {"copper": 60 if one == KNIFE else 300}, "effects": {"items_added": [{"item_id": one, "quantity": 1}]}} for one in sells]
    simulation["present_npc_state"] = {"location_id": CITY, "present_npc_ids": [SMITH]}
    return richer(doc)


def richer(doc: dict[str, Any], copper: int = 500_000) -> dict[str, Any]:
    return reduce(doc, [c.PurseChanged(delta_copper=copper, reason="for the test", counterparty="mint:found")])[0]


def give(doc: dict[str, Any], definition_id: str, count: int = 1, *, level: int = 1) -> str:
    """So many of a thing in the hero's pack; its item id."""
    simulation = doc["simulation_state"]
    row = instance_row(simulation, definition(simulation, definition_id), level=level, quantity=count)
    pack = A.inventory_state_of(A.player_state_of(simulation))["items"]
    pack.append(row)
    return row["item_id"]


def goods(doc: dict[str, Any], **units: int) -> dict[str, Any]:
    from app.apps.rpg.rules.crafts import materials

    simulation = doc["simulation_state"]
    return reduce(doc, [materials.good_row(simulation, group, count) for group, count in units.items()])[0]


def trade(doc: dict[str, Any], name: str = "smithing", level: str = "learning", practice: int = 2, **more: Any) -> None:
    doc["simulation_state"].setdefault("crafts", {}).setdefault("trades", {})[name] = {
        "level": level, "practice": practice, **more}


def pattern(doc: dict[str, Any], definition_id: str, how: str = "taught") -> None:
    doc["simulation_state"].setdefault("crafts", {}).setdefault("patterns", {})[definition_id] = {
        "how": how, "from": "", "at": 0}


def next_day(doc: dict[str, Any], minutes: int = 1440) -> dict[str, Any]:
    from app.apps.rpg.rules.routines import clock

    doc = deepcopy(doc)
    doc["simulation_state"]["environment"]["absolute_minutes"] = clock(doc["simulation_state"]) + minutes
    return doc


def balanced(doc: dict[str, Any]) -> bool:
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.foundation.state.sections import copper_in

    simulation = doc["simulation_state"]
    return B.balanced(simulation["world_economy"], copper_in(simulation["player_state"]["currency"]))


__all__ = ["CITY", "FINE", "GRAND", "KNIFE", "ONE", "SMITH", "SWORD", "balanced", "forge_city", "give", "goods",
           "market_trade", "next_day", "pattern", "richer", "thing", "trade"]

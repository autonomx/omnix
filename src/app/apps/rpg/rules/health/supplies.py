"""What treats: bandages, splints and remedies (disease-and-medicine.md, section 5). Gear, never trade goods: their
definitions and each medicine stall's offers of them are added where the market is founded, with their own stock and
daily restock, priced from the medicine group's base. A remedy is a kind's own (``remedy_<kind>``) or plain
(``remedy``).
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules import illness_kits as kits

BANDAGE, SPLINT, REMEDY = "bandage", "splint", "remedy"
MEDICINE = "medicine"  # the economy's group, whose base prices them
STALL_SUFFIX = f":{MEDICINE}"
PRICE_K = {BANDAGE: 250, SPLINT: 500, REMEDY: 1000}  # thousandths of the group's base
STOCK = {BANDAGE: (6, 3), SPLINT: (3, 1), REMEDY: (3, 1)}  # a stall's stock, and what it restocks a day


def remedy_key(kind: str = "") -> str:
    """The definition a kind's own remedy has; the plain one's for none."""
    return f"{REMEDY}_{kind}" if kind else REMEDY


def _base(world: Mapping[str, Any]) -> int:
    goods = [_d(row) for row in _d(_d(world.get("economy")).get("goods")).values() if _d(row).get("group") == MEDICINE]
    return sum(int(row.get("base") or 1) for row in goods) // max(1, len(goods))


def _price(world: Mapping[str, Any], kind: str) -> dict[str, Any]:
    return Purse.of_copper(max(1, F.half_up(_base(world) * PRICE_K[kind], F.K))).model_dump()


def _plain(name: str) -> str:
    """An illness's name without its article, to begin a remedy's."""
    bare = re.sub(r"^(an?|the)\s+", "", name.strip(), flags=re.IGNORECASE)
    return bare[:1].upper() + bare[1:]


def supply_definitions(world: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The supplies' item definitions, a kind's remedy named after the illness in the world's own words."""
    def row(key: str, kind: str, name: str, description: str, **more: Any) -> dict[str, Any]:
        return {"id": key, "name": name, "type": kind, "kind": kind, "origin": "economy", "bulk": 1,
                "description": description, "price": _price(world, kind), **more}

    found = {BANDAGE: row(BANDAGE, BANDAGE, "Bandage", "Clean cloth to dress a wound."),
             SPLINT: row(SPLINT, SPLINT, "Splint", "To set a broken limb or ribs."),
             REMEDY: row(REMEDY, REMEDY, "Plain remedy", "It eases any illness a little.")}
    simulation = {"world_model": world}
    for kind in kits.KITS:
        name = _plain(kits.label(simulation, kind))
        found[remedy_key(kind)] = row(remedy_key(kind), REMEDY, f"{name} remedy", f"Made for one illness: {name}.",
                                      use={"effect": f"{REMEDY}:{kind}"})
    return found


def supply_offers(world: Mapping[str, Any], holder: str) -> list[dict[str, Any]]:
    """A medicine stall's offers of them."""
    return [{"offer_id": f"{holder}:{key}", "offer_key": key, "provider_id": holder, "label": row["name"],
             "service_kind": "shop_goods", "price": dict(row["price"]), "stock": STOCK[row["kind"]][0],
             "restock_per_day": STOCK[row["kind"]][1],
             "effects": {"items_added": [{"item_id": key, "name": row["name"], "quantity": 1, "type": row["kind"]}]}}
            for key, row in supply_definitions(world).items()]


def stall_remedies(world: Mapping[str, Any], settlement: str) -> dict[str, int]:
    """The remedies the settlement's medicine stalls offer, by definition, and what each costs there in coin; none
    where no stall sells medicine."""
    from app.apps.rpg.rules.economy.trade import copper

    found: dict[str, int] = {}
    for provider_id, row in sorted(_d(world.get("providers")).items()):
        if _s(_d(row).get("settlement")) != settlement or not str(provider_id).endswith(STALL_SUFFIX):
            continue
        for offer in _l(_d(world.get("offers")).get(provider_id)):
            key = _s(_d(offer).get("offer_key"))
            if key == REMEDY or key.startswith(f"{REMEDY}_"):
                found.setdefault(key, max(1, copper(_d(_d(offer).get("price")))))
    return found


__all__ = ["BANDAGE", "PRICE_K", "REMEDY", "SPLINT", "STOCK", "remedy_key", "stall_remedies", "supply_definitions",
           "supply_offers"]

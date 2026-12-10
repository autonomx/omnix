"""What a party member's worn gear adds up to (docs/rpg/design/gear-and-items.md, sections 4, 7 and 10). Pure.

Each worn piece is read from its snapshot's progression table at the wearer's level (``gear.row_for``): the hero's
level for the hero's gear, a member's own for a member's. Nothing is written into the document read, and nothing is
added to a weapon: bare hands are the fight's own numbers (``BARE_HANDS``). A worn row with no snapshot yet (made
before definitions, which the upgrade gives every row) is read as its definition would be made now.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.interactions import gear, gear_items

BARE_HANDS = {"damage_min": 1, "damage_max": 1, "accuracy_bonus": 0, "range": 1}
_SUMMED = ("armor", "accuracy_bonus", "defense_bonus", "initiative_bonus", "stealth_penalty")
_WEAPON_ONLY = ("damage_min", "damage_max", "range", "armor_pierce")


def _key(item: Mapping[str, Any]) -> str:
    return _s(item.get("item_id") or item.get("id") or item.get("name"))


def _store(simulation: Mapping[str, Any], actor_id: str) -> tuple[list[dict[str, Any]], dict[str, str], int]:
    """(carried rows, worn slot → item id, the wearer's level) for the hero or a party member."""
    player = _d(_sections.player_state_of(simulation))
    hero_level = max(1, int(player.get("level") or 1))
    if actor_id in {"", "player"}:
        store = _d(_sections.inventory_state_of(player))
        return ([_d(item) for item in _l(store.get("items"))],
                {_s(slot): _s(item) for slot, item in _d(store.get("equipment")).items() if _s(item)}, hero_level)
    for companion in _l(_d(_sections.party_state_of(player)).get("companions")):
        companion = _d(companion)
        if _s(companion.get("npc_id")) == actor_id:
            held = _d(companion.get("inventory"))
            return ([_d(item) for item in _l(held.get("items"))],
                    {_s(slot): _s(item) for slot, item in _d(held.get("equipment")).items() if _s(item)},
                    max(1, int(companion.get("level") or hero_level)))
    return [], {}, hero_level


def gear_of(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """A row's snapshot: its own, else as its definition (or the row itself) would be made now, at the hero's
    level."""
    own = _d(item.get("gear"))
    if own.get("kind"):
        return own
    definition_id = gear_items.definition_id_of(item)
    row = gear_items.definition(simulation, definition_id, fallback={
        "name": _s(item.get("name")), "type": _s(item.get("category") or item.get("type")),
        **({"equipment": _d(item.get("equipment"))} if _d(item.get("equipment")) else {})})
    if not row:
        return {}
    return gear.snapshot(gear_items.made_from(row, level=gear_items.hero_level(simulation)),
                         gear_items.band_of(simulation))


def worn_pieces(simulation: Mapping[str, Any], actor_id: str = "player") -> list[dict[str, Any]]:
    """Each worn piece: its slot, id, definition, name, kind, handling and the numbers it gives the wearer now."""
    items, equipment, level = _store(simulation, actor_id)
    by_id = {_key(item): item for item in items}
    pieces = []
    for slot, item_id in equipment.items():
        item = by_id.get(item_id)
        if item is None:
            continue
        snap = gear_of(simulation, item)
        pieces.append({"slot": slot, "item_id": item_id, "definition_id": _s(snap.get("definition_id")),
                       "name": _s(item.get("name")), "kind": _s(snap.get("kind")),
                       "handling": [_s(word) for word in _l(snap.get("handling"))],
                       "stats": gear.row_for(snap, level)})
    return pieces


def project_equipment_stats(simulation: Mapping[str, Any], *, actor_id: str = "player") -> dict[str, Any]:
    """What a wearer's gear adds up to: the weapon's damage, reach and armour piercing (bare hands without one), and
    the sum of every piece's armour, accuracy, defence, initiative and stealth penalty."""
    pieces = worn_pieces(simulation, actor_id)
    weapon = next((piece for piece in pieces if gear.kind_of(piece["kind"]).family == gear.WEAPON), None)
    stats: dict[str, int] = {key: 0 for key in _SUMMED}
    stats.update(BARE_HANDS)
    stats["armor_pierce"] = 0
    if weapon is not None:
        stats.update({key: int(weapon["stats"].get(key, stats[key])) for key in _WEAPON_ONLY})
    for piece in pieces:
        for key in _SUMMED:
            stats[key] += int(piece["stats"].get(key, 0))
    return {"projected": True, "actor_id": actor_id, "stats": stats, "equipped_items": pieces,
            "handling": list(weapon["handling"]) if weapon else []}


__all__ = ["BARE_HANDS", "gear_of", "project_equipment_stats", "worn_pieces"]

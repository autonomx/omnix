"""What a party member's worn gear adds up to (docs/rpg/design/gear-and-items.md, sections 4, 7 and 10). Pure.

Each worn piece is read from its snapshot's progression table at the wearer's level (``gear.row_for``): the hero's
level for the hero's gear, a member's own for a member's. Nothing is written into the document read, and nothing is
added to a weapon: bare hands are the fight's own numbers (``BARE_HANDS``). A worn row with no snapshot yet (made
before definitions, which the upgrade gives every row) is read as its definition would be made now.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.interactions import gear, gear_items, gear_properties

BARE_HANDS = {"damage_min": 1, "damage_max": 1, "accuracy_bonus": 0, "range": 1}
_SUMMED = ("armor", "accuracy_bonus", "defense_bonus", "initiative_bonus", "stealth_penalty")
_WEAPON_ONLY = ("damage_min", "damage_max", "range", "armor_pierce")
FOCUS_MANA = 10  # a focus held in the tool slot raises mana's factor by a tenth (section 6)
# The tools a rule reads, by the check each helps while carried (section 6, Q-214): +2, +3 at rare and better.
TOOL_HELPS = {"pick_lock": "lockpicks", "climb": "rope", "notice": "spyglass", "recall_lore": "book",
              "medicine": "healer_kit"}
TOOL_HELP, TOOL_HELP_RARE = 2, 3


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
        **{key: item[key] for key in ("equipment", "passes_for") if item.get(key)}})
    if not row:
        return {}
    return gear.snapshot(gear_items.made_from(row, level=gear_items.hero_level(simulation)),
                         gear_items.band_of(simulation))


def item_equipment(item: Mapping[str, Any], wearer_level: int = 0) -> dict[str, Any]:
    """A carried thing's fighting block from its snapshot (gear-and-items.md, 5), for rules that read one piece: its
    handling as ``tags`` and its table's numbers for ``wearer_level`` (its own level when not given), its kind's reach
    among them. Empty for a thing with no snapshot."""
    snap = _d(item.get("gear"))
    if not _s(snap.get("kind")):
        return {}
    level = wearer_level or max(1, int(snap.get("level") or 1))
    return {"tags": [_s(word) for word in _l(snap.get("handling"))],
            "stats": {"range": gear.kind_of(_s(snap["kind"])).range, **gear.row_for(snap, level)}}


def worn_pieces(simulation: Mapping[str, Any], actor_id: str = "player", *,
                worn: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """Each worn piece: its slot, id, definition, name, kind, handling and the numbers it gives the wearer now;
    ``worn``, the slots as a change would leave them, in place of what is worn."""
    level = _store(simulation, actor_id)[2]
    return [{"slot": slot, "item_id": _key(item), "definition_id": _s(snap.get("definition_id")),
             "name": _s(item.get("name")), "kind": _s(snap.get("kind")),
             "handling": [_s(word) for word in _l(snap.get("handling"))],
             "stats": gear.row_for(snap, level), "bonuses": gear.bonuses_for(snap, level),
             "material": _s(snap.get("material")),
             **({"points": snap["points"]} if snap.get("points") else {})}
            for slot, item, snap in worn_snapshots(simulation, actor_id, worn=worn)]


def worn_snapshots(simulation: Mapping[str, Any], actor_id: str = "player", *,
                   worn: Mapping[str, str] | None = None) -> Iterator[tuple[str, dict[str, Any], dict[str, Any]]]:
    """Each worn slot, the thing in it and its snapshot, with nothing worked out: for a rule that asks only what is
    worn."""
    items, equipment, _ = _store(simulation, actor_id)
    if worn is not None:
        equipment = {_s(slot): _s(item) for slot, item in worn.items() if _s(item)}
    by_id = {_key(item): item for item in items}
    for slot, item_id in equipment.items():
        item = by_id.get(item_id)
        if item is not None:
            yield slot, item, gear_of(simulation, item)


def project_equipment_stats(simulation: Mapping[str, Any], *, actor_id: str = "player",
                            worn: Mapping[str, str] | None = None) -> dict[str, Any]:
    """What a wearer's gear adds up to: the weapon's damage, reach and armour piercing (bare hands without one), and
    the sum of every piece's armour, accuracy, defence, initiative and stealth penalty."""
    pieces = worn_pieces(simulation, actor_id, worn=worn)
    weapon = next((piece for piece in pieces if gear.kind_of(piece["kind"]).family == gear.WEAPON), None)
    stats: dict[str, int] = {key: 0 for key in _SUMMED}
    stats.update(BARE_HANDS)
    stats["armor_pierce"] = 0
    if weapon is not None:
        stats.update({key: int(weapon["stats"].get(key, stats[key])) for key in _WEAPON_ONLY})
    checks: dict[str, int] = {}
    reserve: dict[str, int] = {}
    for piece in pieces:  # every worn slot adds (section 5's stacking: one piece a slot)
        for key in _SUMMED:
            stats[key] += int(piece["stats"].get(key, 0))
        for key, value in gear_properties.combat_of(piece["bonuses"]).items():
            stats[key] = stats.get(key, 0) + value
        for key, value in gear_properties.checks_of(piece["bonuses"]).items():
            checks[key] = checks.get(key, 0) + value
        for key, value in gear_properties.reserve_of(piece["bonuses"]).items():
            reserve[key] = reserve.get(key, 0) + value
        if piece["kind"] == "focus" and piece["slot"] == "tool":  # a held focus: mana's factor, its kind's number
            reserve["mana"] = reserve.get("mana", 0) + FOCUS_MANA
    return {"projected": True, "actor_id": actor_id, "stats": stats, "equipped_items": pieces,
            "handling": list(weapon["handling"]) if weapon else [], "checks": checks, "reserve": reserve,
            "material": weapon["material"] if weapon else ""}


def check_bonus(simulation: Mapping[str, Any], kind: str, actor_id: str = "player") -> tuple[int, list[str]]:
    """What worn gear adds to a check of ``kind`` (section 5: the sum of the worn slots), and the pieces that add."""
    pieces = [piece for piece in worn_pieces(simulation, actor_id)
              if gear_properties.checks_of(piece["bonuses"]).get(kind)]
    return (sum(gear_properties.checks_of(piece["bonuses"])[kind] for piece in pieces),
            [piece["name"] for piece in pieces])


def tool_help(simulation: Mapping[str, Any], kind: str) -> tuple[int, str]:
    """The best carried tool's help with a check of ``kind`` and its name (section 5: of tools, only the best)."""
    tool = TOOL_HELPS.get(kind)
    if not tool:
        return 0, ""
    items, _, _ = _store(simulation, "player")
    best = (0, "")
    for item in items:
        snap = gear_of(simulation, item)
        if _s(snap.get("kind")) != tool:
            continue
        help_ = TOOL_HELP_RARE if _s(snap.get("rarity")) in {"rare", "epic", "legendary"} else TOOL_HELP
        if help_ > best[0]:
            best = (help_, _s(item.get("name")) or tool)
    return best


def reserve(simulation: Mapping[str, Any], actor_id: str = "player", *,
            worn: Mapping[str, str] | None = None) -> dict[str, int]:
    """What worn gear adds to each pool's factor, in hundredths (``reserve``, section 5); ``worn`` as above."""
    return dict(project_equipment_stats(simulation, actor_id=actor_id, worn=worn)["reserve"])


__all__ = ["BARE_HANDS", "FOCUS_MANA", "TOOL_HELPS", "check_bonus", "gear_of", "item_equipment", "project_equipment_stats", "reserve",
           "tool_help", "worn_pieces"]

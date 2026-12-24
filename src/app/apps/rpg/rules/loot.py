"""What a creature leaves when it falls (docs/rpg/design/enemies.md, section 11). Pure.

A creature's kind gives its drops: parts of it (a trophy, a material, provisions) by its kind's part words, and coin
for those that carry it. Each part has a definition made when the creature's definition enters the campaign (at
launch, by the upgrade, or with a design), kept in ``world_model.item_definitions`` with origin ``drop``
(gear-and-items.md, section 3), never among the world's own items; its value is on the definition, from the
creature's written level. A rank changes the odds: a young creature drops half as often, a champion leaves one fine
part for certain and may leave a flawless one, a boss leaves a flawless one and its own signature item. An author's
written ``loot`` stays, and the kind's table adds to it. People beaten in a fight still give nothing (combat.md).
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any, Literal, get_args

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

LootType = Literal["coin", "trophy", "material", "provisions", "gear", "consumable", "signature"]
LOOT_TYPES: tuple[str, ...] = get_args(LootType)
# Each kind's parts (section 11's closed list of part words) and the type each is; and whether it carries coin.
KIND_PARTS: dict[str, tuple[tuple[str, str], ...]] = {
    "beast": (("fang", "trophy"), ("pelt", "material"), ("meat", "provisions")),
    "vermin": (("tail", "trophy"),),
    "humanoid": (),
    "undead": (("relic", "trophy"),),
    "construct": (("gears", "material"),),
    "spirit": (("essence", "material"),),
    "elemental": (("essence", "material"),),
    "aberration": (("eye", "trophy"), ("ichor", "material")),
    "plant": (("sap", "material"), ("root", "provisions")),
    "dragon": (("scale", "trophy"),),
}
COIN_KINDS = {"humanoid": 1, "undead": 1, "dragon": 5}  # who carries coin, and how much more (a dragon's hoard)
PART_CHANCE = 0.5  # each part of a normal creature, on its own seeded chance
COIN_CHANCE = 0.6
SHOTS_LEAST, SHOTS_MOST = 2, 8  # what one that shoots may leave of its ammunition (ammunition.md, 6)
COPPER_PER_LEVEL = 2  # a normal creature's whole loot is worth about 2 copper a level (economy.md's prices)
RANK_CHANCE = {"young": 0.5}  # a young creature drops half as often
FINE, FLAWLESS = "fine", "flawless"  # a champion's sure drop, and a boss's (or a champion's on a chance)
GRADE = {FINE: ("Fine", "uncommon", 3), FLAWLESS: ("Flawless", "rare", 6)}  # its word, rarity and value times
CHAMPION_FLAWLESS_CHANCE = 0.25
SIGNATURE_TIMES = 10  # a signature item is worth ten times a normal creature's whole loot


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-") or "creature"


def drop_id(definition_id: str, part: str, grade: str = "") -> str:
    return f"item:drop:{_slug(definition_id.removeprefix('creature:'))}:{part}{f':{grade}' if grade else ''}"


def parts_of(kind: str) -> tuple[tuple[str, str], ...]:
    return KIND_PARTS.get(kind, ())


def drop_definitions(definition_id: str, definition: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The drop definitions of one creature (section 11): each of its kind's parts, and its first part's fine and
    flawless grades; named by the creature and the part ("Wolf Pelt"), valued from its written level."""
    from app.apps.rpg.rules.creature_kinds import kind_of, written_level
    from app.apps.rpg.rules.ranks import one_named

    name = one_named(_s(definition.get("name")) or definition_id)  # one of them fell: "Glass Wasp Gears"
    parts = parts_of(kind_of(definition))
    level = written_level(definition)
    rows: dict[str, dict[str, Any]] = {}
    signature = _s(definition.get("signature_name"))
    if signature:  # a designed master's own item, named by its design (section 11): legendary, one of a kind
        rows[drop_id(definition_id, "signature")] = {**_row(signature, "signature", "legendary",
                                                            COPPER_PER_LEVEL * level * SIGNATURE_TIMES, definition_id),
                                                     "unique": True}
    if not parts:
        return rows
    each = max(1, COPPER_PER_LEVEL * level // len(parts))
    named = _d(definition.get("drop_names"))  # a design's own words for its parts
    said = {part: _s(named.get(part)) or f"{name} {part.capitalize()}" for part, _loot in parts}
    for part, loot in parts:
        rows[drop_id(definition_id, part)] = _row(said[part], loot, "common", each, definition_id)
    first, loot = parts[0]
    for grade, (word, rarity, times) in GRADE.items():
        rows[drop_id(definition_id, first, grade)] = _row(f"{word} {said[first]}", loot, rarity, each * times,
                                                         definition_id)
    return rows


def _row(name: str, loot: str, rarity: str, copper: int, definition_id: str) -> dict[str, Any]:
    return {"name": name, "type": loot, "loot": loot, "rarity": rarity, "price": {"copper": copper},
            "origin": "drop", "creature": definition_id}


def all_drop_definitions(creatures: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for definition_id, definition in sorted(creatures.items()):
        rows.update(drop_definitions(str(definition_id), _d(definition)))
    return rows


def dropped(definition_id: str, definition: Mapping[str, Any], rank: str, roll: Callable[[str], float],
            level: int = 0) -> tuple[list[tuple[str, int]], int]:
    """What one fallen creature leaves (section 11): its author's loot, each of its kind's parts on its chance at its
    rank, a few of the shots it names, a champion's or a boss's graded part, and its coin by the ``level`` it was met at (its written level when
    not given) and its rank; ``roll(key)`` is a seeded number in (0, 1], and a drop
    falls when it is at most its chance (an author's drop keyed by its place in the list, as before). Returns
    ``[(item id, quantity)]`` and copper."""
    from app.apps.rpg.rules.creature_kinds import kind_of, written_level
    from app.apps.rpg.rules.ranks import RANK_TABLE

    items: list[tuple[str, int]] = []
    for index, drop in enumerate(definition.get("loot") or ()):
        drop = _d(drop)
        if _s(drop.get("item_id")) and roll(str(index)) <= float(drop.get("chance") or 0):
            items.append((_s(drop["item_id"]), max(1, int(drop.get("quantity") or 1))))
    kind = kind_of(definition)
    parts = parts_of(kind)
    chance = PART_CHANCE * RANK_CHANCE.get(rank, 1.0)
    items += [(drop_id(definition_id, part), 1) for part, _ in parts if roll(f"part|{part}") <= chance]
    shots = _s(definition.get("ammunition")).casefold()
    if shots and roll("shots") <= chance:  # one that shoots carries its shots, and its nature's aren't any
        more = min(SHOTS_MOST - SHOTS_LEAST, int(roll("how_many_shots") * (SHOTS_MOST - SHOTS_LEAST + 1)))
        items.append((f"ammo:{shots}", SHOTS_LEAST + more))
    if parts and rank == "champion":
        items.append((drop_id(definition_id, parts[0][0], FINE), 1))
        if roll("flawless") <= CHAMPION_FLAWLESS_CHANCE:
            items.append((drop_id(definition_id, parts[0][0], FLAWLESS), 1))
    if parts and rank == "boss":
        items.append((drop_id(definition_id, parts[0][0], FLAWLESS), 1))
    if rank == "boss" and _s(definition.get("signature")):
        items.append((_s(definition["signature"]), 1))
    copper = 0
    if kind in COIN_KINDS and (rank == "boss" or roll("coin") <= COIN_CHANCE * RANK_CHANCE.get(rank, 1.0)):
        copper = round(COPPER_PER_LEVEL * (level if level > 0 else written_level(definition)) * COIN_KINDS[kind]
                       * float(RANK_TABLE.get(rank, RANK_TABLE["normal"])["xp"]))
    return items, max(0, copper)


def merged(drops: Iterable[tuple[str, int]]) -> list[tuple[str, int]]:
    """Drops of one id together, in the order first dropped (two pelts of one definition stack)."""
    counts: dict[str, int] = {}
    for item_id, quantity in drops:
        counts[item_id] = counts.get(item_id, 0) + quantity
    return list(counts.items())


__all__ = ["COIN_KINDS", "KIND_PARTS", "LOOT_TYPES", "LootType", "all_drop_definitions", "drop_definitions",
           "drop_id", "dropped", "merged", "parts_of"]

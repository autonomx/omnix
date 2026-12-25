"""Definitions and instances (docs/rpg/design/gear-and-items.md, section 3): what an item is made from, and making it.

A pure module. A **definition** is a world's item (``world_model.items``, by its ``id``) or one the engine wrote
beside them (``world_model.item_definitions``: the kit, the staples, a town's made goods, a legacy row's); this is
the one reader of ``item_definitions``, and the world's own come first. A definition's kind and rarity are derived
once (``derived``), at launch and by the upgrade, and kept on it as ``gear``; a definition that has none yet is
derived as it is read, the same pure way.

An **instance** is one item in a campaign, made from a definition at a level (``make``): its row carries the
definition's id and its snapshot (``rules/interactions/gear.py``), and its id is the snapshot's.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ItemAdded
from app.apps.rpg.foundation.state.sections import COIN_WORTH, copper_in
from app.apps.rpg.rules.interactions import gear

COPPER = COIN_WORTH
STAPLE_IDS = ("item:ration", "item:coarse-ration", "item:snack", "item:waterskin")
# What a pack row keeps of its definition beside the snapshot: a description, food's and drink's size and quality.
KEPT_FIELDS = ("description", "kcal", "ml", "quality", "food_of", "augment_id", "permit",
               "device_uses", "teaches_powers",  # a permit: the access it gives; a device, a writing (powers.md, 3 and 9)
               "teaches_patterns",  # a writing of makings (professions.md, 4.2)
               "reads", "clue",  # which text it has, and the key it keeps (finds-and-old-stories.md, 3.1)
               "covers", "passes_for", "disguise_kit")  # what hides who somebody is (stealth-and-intrigue.md, 4)


def copper_of(price: Any) -> int:
    if isinstance(price, (int, float)) and not isinstance(price, bool):
        return max(0, int(price))
    return copper_in(price)


def _world(holder: Mapping[str, Any]) -> dict[str, Any]:
    """The world model, from a simulation or given as itself."""
    world = _sections.world_model_of(holder)
    return _d(world) if isinstance(world, Mapping) else _d(holder)


def words_of(world: Mapping[str, Any]) -> dict[str, Any]:
    """A world's own type, name, rarity and property words and its materials (``item_types``, ``item_words``,
    ``item_rarities``, ``property_words``, ``item_materials``), as its world model's ``gear_words`` holds them."""
    words = _d(world.get("gear_words"))
    return {"types": _d(words.get("item_types")), "words": _d(words.get("item_words")),
            "rarities": _d(words.get("item_rarities")), "properties": _d(words.get("property_words")),
            "materials": [_s(name) for name in _l(words.get("item_materials")) if _s(name)]}


def derived(world: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """A definition's kind, rarity, whether it is unique, its own level, its properties (each with where it came
    from) and its material, read once (sections 5 and 10)."""
    from app.apps.rpg.rules.interactions import gear_properties

    words = words_of(world)
    equipment = _d(row.get("equipment"))
    found = gear.classify(_s(row.get("name")), type_word=_s(row.get("type") or row.get("category")),
                          authored_kind=_s(row.get("kind")) if _s(row.get("kind")) in gear.KINDS else "",
                          slot=_s(equipment.get("slot")) or ("body" if _s(row.get("passes_for")) else ""),
                          world_types=words["types"], world_words=words["words"])
    if found.kind == "ammunition":  # shots of a type the world or the engine has; of none, nothing a rule reads
        from app.apps.rpg.rules.interactions.ammunition import named_type

        shots = named_type(world, row)
        return {"kind": "ammunition" if shots else "curio", "rarity": "common", "level": 1,
                **({"ammunition": shots} if shots else {})}
    rarity, unique, _ = gear.rarity_of(_s(row.get("rarity")), words["rarities"])
    unique = unique or "unique" in {_s(word).casefold() for word in _l(row.get("properties"))}
    authored_level = row.get("level")
    out: dict[str, Any] = {"kind": found.kind, "rarity": rarity, "level": gear.own_level(rarity, authored_level)}
    if unique:
        out["unique"] = True
    if isinstance(authored_level, int) and not isinstance(authored_level, bool) and authored_level >= 1:
        out["authored_level"] = min(30, authored_level)
    authored = [_s(word) for word in _l(row.get("properties")) if _s(word)]
    if _s(equipment.get("material")):
        authored.append(f"material:{_s(equipment.get('material')).casefold()}")
    props = gear_properties.derive(
        kind=found.kind, rarity=rarity, unique=unique, name=_s(row.get("name")),
        effect=_s(row.get("effect") or row.get("description")), authored=authored, span=found.span,
        world_words=words["properties"], materials=words["materials"],
        seed=f"{_s(row.get('id'))}:{_s(row.get('name')).casefold()}")
    if props.properties:
        out["properties"] = [{"name": name, "from": source} for name, source in props.properties]
    if props.material:
        out["material"] = props.material
    if props.dropped:
        out["dropped"] = list(props.dropped)
    from app.apps.rpg.rules.interactions import gear_uses

    use = gear_uses.derive(kind=found.kind, name=_s(row.get("name")),
                           effect=_s(row.get("effect") or row.get("description")), authored=row.get("use"))
    if use:
        out["use"] = use
    return out


def authored_points(row: Mapping[str, Any]) -> int | None:
    """What an item's author wrote as its price in points (``points``); None when they wrote none, or none that can
    be one (``price_problem``)."""
    from app.apps.rpg.rules.combat.points import PRICE_LEAST, PRICE_MOST

    value = row.get("points")
    return value if isinstance(value, int) and not isinstance(value, bool) and PRICE_LEAST <= value <= PRICE_MOST else None


def price_problem(row: Mapping[str, Any], *, owed: bool) -> str:
    """What is wrong with an item's price in points (action-points.md, 3): one outside the bounds, or none on a weapon
    or a thing to use where one is ``owed`` (a world that says its things name their prices; whatever is designed in
    play). "" for nothing. ``row`` is a resolved definition, its ``gear`` derived."""
    from app.apps.rpg.rules.combat.points import PRICE_LEAST, PRICE_MOST

    if row.get("points") is not None and authored_points(row) is None:
        return f"its points are a whole number from {PRICE_LEAST} to {PRICE_MOST}"
    if owed and authored_points(row) is None and gear.owes_price(_s(_d(row.get("gear")).get("kind"))):
        return (f"it names no price in points ({PRICE_LEAST} to {PRICE_MOST}): what one blow, shot or use of it costs in "
                "a fight")
    return ""


def properties_of(derived_row: Mapping[str, Any]) -> tuple[str, ...]:
    """A definition's property names, as derived."""
    return tuple(_s(_d(prop).get("name")) for prop in _l(derived_row.get("properties")) if _s(_d(prop).get("name")))


def with_gear(world: Mapping[str, Any], engine_definitions: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """``world`` with each of its items' ``gear`` derived, and ``engine_definitions`` (the kit, the staples) written
    into ``item_definitions`` beside what is there; at launch and by the upgrade."""
    out = dict(world)
    out["items"] = [{**_d(row), "gear": derived(world, _d(row))} if isinstance(row, Mapping) else row
                    for row in world.get("items") or ()]
    held = dict(_d(world.get("item_definitions")))
    for definition_id, row in dict(engine_definitions or {}).items():
        row = {**_d(row), "id": definition_id}
        held.setdefault(definition_id, {**row, "gear": derived(world, row)})
    out["item_definitions"] = held
    return out


def definition(holder: Mapping[str, Any], definition_id: str, fallback: Mapping[str, Any] | None = None
               ) -> dict[str, Any]:
    """The definition ``definition_id`` names: the world's item, else the engine's, else ``fallback`` (a row that
    names its own name and type: a lore entry's item, an augment taken out); {} when there is none."""
    world = _world(holder)
    row = next((_d(row) for row in _l(world.get("items")) if _s(_d(row).get("id")) == definition_id), None)
    if row is None:
        row = _d(_d(world.get("item_definitions")).get(definition_id)) or None
    if row is None:  # the engine's staples, for a campaign whose world model has not been given them
        from app.apps.rpg.rules.economy.staples import staple_definitions

        row = staple_definitions().get(definition_id)
    if row is None and definition_id.startswith("ammo:"):  # a type's shots, likewise
        from app.apps.rpg.rules.interactions.ammunition import definitions

        row = definitions(world).get(definition_id)
    if row is None and definition_id.startswith("goods:"):  # a good of the ground that no market trades
        from app.apps.rpg.rules.economy.markets import GOODS_NAMES, derived_good, plain_good

        group = definition_id.removeprefix("goods:")
        row = plain_good(derived_good(group)) if group in GOODS_NAMES else None
    if row is None and fallback:
        row = {**_d(fallback), "id": definition_id}
    if row is None:
        return {}
    return {**row, "id": definition_id, "gear": _d(row.get("gear")) or derived(world, row)}


def hero_level(holder: Mapping[str, Any]) -> int:
    return max(1, int(_d(_sections.player_state_of(holder)).get("level") or 1))


def band_of(holder: Mapping[str, Any]):
    """The budget's item bands, as the world's table or the derived one has them (``rules/budgets.py``)."""
    from app.apps.rpg.rules.budgets import budget

    world = _world(holder)
    probe = {"world_model": world}
    return lambda level, slot: budget(probe, level).items[slot or "tool"]


def made_from(row: Mapping[str, Any], *, level: int = 0, paid: int = 0, tiers: int = 0,
              floor: Mapping[str, int] | None = None, table: tuple = ()) -> gear.Made:
    """What an instance of ``row`` (a resolved definition) is made from, at ``level`` (where it was made; its
    authored level wins, and with neither its own level)."""
    derived_row = _d(row.get("gear"))
    kind = _s(derived_row.get("kind")) or "curio"
    own = int(derived_row.get("level") or 1)
    authored_level = derived_row.get("authored_level")
    at = int(authored_level) if authored_level else (int(level) if level else own)
    return gear.Made(
        definition_id=_s(row.get("id")), kind=kind, rarity=_s(derived_row.get("rarity")) or "common",
        unique=derived_row.get("unique") is True, level=max(1, at), plus=gear.plus_of(_s(row.get("name"))),
        tiers=tiers, authored=_d(_d(row.get("equipment")).get("stats")),
        price=copper_of(row.get("price") or row.get("price_copper")), paid=max(0, int(paid)),
        floor=dict(floor or {}), refillable=row.get("refillable") is True, table=tuple(table),
        properties=properties_of(derived_row), material=_s(derived_row.get("material")),
        use=_s(_d(derived_row.get("use")).get("effect")), points=authored_points(row) or 0,
        a_turn=max(0, int(row["a_turn"])) if isinstance(row.get("a_turn"), int) else 0,
        ammunition=_s(derived_row.get("ammunition")))


def instance_row(holder: Mapping[str, Any], row: Mapping[str, Any], *, quantity: int = 1, level: int = 0,
                 paid: int = 0, tiers: int = 0, floor: Mapping[str, int] | None = None, table: tuple = ()
                 ) -> dict[str, Any]:
    """A pack row of an instance of ``row`` (a resolved definition): its id, name, count, category, definition and
    snapshot, and what it keeps of its definition."""
    snap = gear.snapshot(made_from(row, level=level, paid=paid, tiers=tiers, floor=floor, table=table),
                         band_of(holder))
    kept = {key: row[key] for key in KEPT_FIELDS if row.get(key) not in (None, "")}
    if "description" not in kept and _s(row.get("effect")):
        kept["description"] = _s(row.get("effect"))
    return {**kept, "item_id": gear.instance_id(snap), "name": _s(row.get("name")) or _s(row.get("id")),
            "qty": max(1, int(quantity)), "category": _s(row.get("type") or row.get("category")),
            "definition_id": _s(row.get("id")), "gear": snap}


def make(holder: Mapping[str, Any], definition_id: str, *, quantity: int = 1, level: int = 0, paid: int = 0,
         fallback: Mapping[str, Any] | None = None, fields: Mapping[str, Any] | None = None,
         made: bool = True) -> ItemAdded | None:
    """An instance of ``definition_id`` made into the pack (section 3), as the change that adds it: at ``level``
    (where it was made: a drop's creature, a quest's, the hero's at a purchase), else the hero's; for ``paid`` copper
    a unit (an offer's own price). None when no definition is found."""
    row = definition(holder, definition_id, fallback)
    if not row:
        return None
    if _d(row.get("gear")).get("unique") is True:
        quantity = 1  # a unique is made once, one of it (section 5)
    stack = instance_row(holder, row, quantity=quantity, level=level or hero_level(holder), paid=paid)
    extra = {key: value for key, value in stack.items()
             if key not in {"item_id", "name", "qty", "category", "definition_id", "gear"}}
    return ItemAdded(item_id=stack["item_id"], name=stack["name"], quantity=stack["qty"], category=stack["category"],
                     fields={**extra, **dict(fields or {})}, definition_id=stack["definition_id"], gear=stack["gear"],
                     made=made)


def made_once(changes: list) -> list:
    """``changes`` less a unique made twice in them (two quests, or a reward list, naming it): the first stays, so the
    reducer never refuses the turn for a second (section 5)."""
    seen: set[str] = set()
    out = []
    for change in changes:
        if isinstance(change, ItemAdded) and change.made and change.gear.get("unique") is True:
            key = change.definition_id or change.item_id
            if key in seen:
                continue
            seen.add(key)
        out.append(change)
    return out


def value_of(holder: Mapping[str, Any], item: Mapping[str, Any]) -> int:
    """What a carried thing is worth, in copper (section 4): its snapshot's value (gear, tools, things used up),
    else its definition's authored price, else a value from the tool band at the definition's own level and rarity."""
    own = int(_d(item.get("gear")).get("value") or 0)
    if own:
        return own
    row = definition(holder, definition_id_of(item), fallback={
        "name": _s(item.get("name")), "type": _s(item.get("category") or item.get("type"))})
    if not row:
        return 0
    made = gear.snapshot(made_from(row, level=hero_level(holder)), band_of(holder))  # as it would be made now
    if made.get("value"):
        return int(made["value"])
    derived_row = _d(row.get("gear"))
    rarity = _s(derived_row.get("rarity")) or "common"
    return copper_of(row.get("price") or row.get("price_copper")) or gear.value_at(
        "", int(derived_row.get("level") or 1), gear.position(rarity, gear.plus_of(_s(row.get("name")))),
        band_of(holder))


def cheapest_offer(holder: Mapping[str, Any], definition_id: str) -> int | None:
    """The lowest unit price any offer in the campaign's world asks for ``definition_id`` (None when none sells it)."""
    prices = []
    for rows in _d(_world(holder).get("offers")).values():
        for offer in rows if isinstance(rows, list) else ():
            for added in _l(_d(_d(offer).get("effects")).get("items_added")):
                added = _d(added)
                if _s(added.get("item_id")) == definition_id:
                    prices.append(copper_of(_d(offer).get("price")) // max(1, int(added.get("quantity") or 1)))
    return min(prices) if prices else None


def made_uniques(holder: Mapping[str, Any]) -> set[str]:
    """The unique definitions this campaign has made (``uniques_made``)."""
    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(holder))))
    return {_s(value) for value in _l(store.get("uniques_made"))}


def unmade(holder: Mapping[str, Any], definition_id: str) -> bool:
    """Whether an instance of ``definition_id`` may be made: never a unique already made."""
    row = definition(holder, definition_id)
    return not (_d(row.get("gear")).get("unique") is True and definition_id in made_uniques(holder))


def definition_id_of(row: Mapping[str, Any]) -> str:
    """The definition a pack or ground row was made from (its own id, for a row made before definitions)."""
    return _s(row.get("definition_id")) or _s(_d(row.get("gear")).get("definition_id")) or _s(
        row.get("item_id") or row.get("id"))


__all__ = ["STAPLE_IDS", "authored_points", "cheapest_offer", "copper_of", "definition", "definition_id_of", "derived", "hero_level", "instance_row",
           "made_once", "make", "made_from", "made_uniques", "price_problem", "unmade", "value_of", "with_gear", "words_of"]

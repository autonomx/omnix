"""A published world's things as the engine reads them: their rows, and the world's own words for them. The world model of
a campaign is built from these, and the checks of a release weigh a recipe with them (docs/rpg/design/professions.md,
section 11). Pure."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text

from .lore_sections import lore_rows
from .published_finds import readable
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping
from app.apps.rpg.rules.crafts.patterns import HOURS_MOST

GEAR_WORDS = frozenset({"item_types", "item_words", "item_rarities", "property_words", "item_materials", "ammunition"})


def taught(value: Any, key: str) -> list[Any]:
    """What a person teaches or a writing holds: ids, or rows (``key`` the id's) with their author's price and hours."""
    rows = [value] if isinstance(value, (str, Mapping)) else value if isinstance(value, list) else []
    return [{name: row[name] for name in (key, "price", "hours") if row.get(name)} if isinstance(row, Mapping) else clean_text(row)
            for row in rows if (clean_text(row.get(key)) if isinstance(row, Mapping) else clean_text(row))]


def taught_patterns(value: Any) -> list[dict[str, Any]]:
    """The makings a person teaches or a writing holds (professions.md, section 4): each its thing, with its author's
    price in copper and hours, a price of nothing among them; more hours than a day's work are a day's work."""
    out = []
    for row in value if isinstance(value, (list, tuple)) else [value]:
        given = _mapping(row) or {"item_id": row}
        figures = {name: given[name] for name, least in (("price", 0), ("hours", 1))
                   if isinstance(given.get(name), int) and not isinstance(given[name], bool) and given[name] >= least}
        if "hours" in figures:
            figures["hours"] = min(HOURS_MOST, figures["hours"])
        if definition_id := clean_text(given.get("item_id")):
            out.append({"item_id": definition_id, **figures})
    return out


def _item(item: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": clean_text(item.get("id")), "name": clean_text(item.get("name")), "type": clean_text(item.get("type")),
        "effect": clean_text(item.get("effect") or item.get("description")),
        # How it is worn or wielded and fights, as the world wrote it (a slot and its numbers): a world's own
        # gear, not only the kinds the engine knows by name.
        **({"equipment": dict(_mapping(item.get("equipment")))} if _mapping(item.get("equipment")) else {}),
        # food's and drink's own quality and size, as authored (needs.md), and what food is made of (living-nature.md, 5.3)
        **{key: item[key] for key in ("quality", "kcal", "ml", "food_of") if isinstance(item.get(key), (str, int))
           and item.get(key)},
        # what its kind, rarity, level and value are read from (gear-and-items.md section 10): a unique stays one
        **{key: item[key] for key in ("rarity", "kind", "level", "price", "price_copper")
           if isinstance(item.get(key), (str, int, dict)) and not isinstance(item.get(key), bool) and item.get(key)},
        # what one blow, shot or use costs in a fight, and how often a turn holds it (action-points.md, 3); how
        # many uses a device holds (powers.md, section 3)
        **{key: item[key] for key in ("points", "a_turn", "device_uses", "disguise_kit")
           if isinstance(item.get(key), int) and not isinstance(item.get(key), bool) and item.get(key)},
        # how many shots a weapon is loaded with (0: it isn't), and what reloading it costs (ammunition.md, 3)
        **{key: item[key] for key in ("holds", "reload")
           if isinstance(item.get(key), int) and not isinstance(item.get(key), bool)},
        # what a weapon shoots, and which type shots are (ammunition.md, 2)
        **({"ammunition": clean_text(item.get("ammunition"))} if clean_text(item.get("ammunition")) else {}),
        # what hides who somebody is: a hood, or the dress of a group or a trade (stealth-and-intrigue.md, 4)
        **({"covers": True} if item.get("covers") is True else {}),
        **({"passes_for": clean_text(item.get("passes_for"))} if clean_text(item.get("passes_for")) else {}),
        # the powers a writing holds (powers.md, section 9)
        **({"teaches_powers": held} if (held := taught(item.get("teaches_powers"), "power")) else {}),
        # the makings a writing holds (professions.md, section 4.2)
        **({"teaches_patterns": held} if (held := taught_patterns(item.get("teaches_patterns"))) else {}),
        # which text it has, and the key it keeps through a campaign (finds-and-old-stories.md, 3.1)
        **readable(item),
        # what using it does, where its author says so (gear-and-items.md section 8)
        **({"use": {"effect": clean_text(_mapping(item["use"]).get("effect"))}}
           if clean_text(_mapping(item.get("use")).get("effect")) else {}),
        **({"permit": clean_text(item.get("permit"))} if clean_text(item.get("permit")) else {}),  # the way it opens
        **({"properties": [clean_text(word) for word in item["properties"] if clean_text(word)]}
           if isinstance(item.get("properties"), list) else {}),
    }


def promised_things(canon: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The things its quests' rewards make up (after-hollowmere-plan.md, 5), each once, as the lore would write them."""
    return list({thing["id"]: {**thing, "use": {"effect": thing.get("use")}} for quest in lore_rows(canon, "quests")
                 for promise in quest.get("promises") or () if (thing := _mapping(_mapping(promise).get("thing"))).get("id")
                 }.values())


def published_items(canon: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Its things as authored, else the lore's (a world written as lore), and those its quests' rewards make up."""
    rows = [_item(item) for item in lore_rows(canon, "items") if clean_text(item.get("id"))]
    written = {row["id"] for row in rows}
    return rows + [_item(thing) for thing in promised_things(canon) if clean_text(thing["id"]) not in written]


def published_words(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own words for its items (gear-and-items.md section 2 and 5): type words, name words, rarity words,
    property words and materials, as its bundle writes them."""
    return {key: value for key, value in _mapping(canon.get("gear_words")).items() if key in GEAR_WORDS}


__all__ = ["GEAR_WORDS", "promised_things", "published_items", "published_words", "taught", "taught_patterns"]

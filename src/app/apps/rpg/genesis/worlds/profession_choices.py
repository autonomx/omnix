"""What the forms of a world's professions choose from: the engine's own lists, as ``{id, name}`` (professions.md, 11)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.rules.crafts import stands, trades as T
from app.apps.rpg.rules.crafts.recipes import STATIONS
from app.apps.rpg.rules.economy.crafting import STATION_NAMES
from app.apps.rpg.rules.interactions import gear_properties as props

from .play_sections_groups import ECONOMY_GROUPS
from .play_sections_professions import GEAR_KINDS, GROUNDS, MAKING_TRADES

_GIVES = {"keen": "keen: a better aim", "swift": "swift: acts sooner", "warding": "warding: harder to hit",
          "quiet": "quiet: helps to sneak", "sense": "sharp senses: helps to notice and search",
          "reserve:mana": "more mana", "reserve:stamina": "more stamina", props.POINTS: "one more point each turn of a fight"}
NONE: dict[str, list[dict[str, str]]] = {key: [] for key in (
    "making_trades", "stations", "goods_groups", "ground_goods", "grounds", "gear_kinds", "properties")}


def _property_name(prop: str) -> str:
    kind, _, of = prop.partition(":")
    words = of.replace("_", " ")
    return _GIVES.get(prop) or {"check": f"helps to {words}", "wards": f"guards against {words}",
                               "resists": f"halves the harm of {words}"}.get(
        kind, prop.replace("_", " "))


def _rows(named: Mapping[str, str]) -> list[dict[str, str]]:
    return [{"id": one, "name": name} for one, name in named.items()]


def profession_choices(canon: Mapping[str, Any]) -> dict[str, list[dict[str, str]]]:
    """Each list in the engine's order. A material is a word of the weapon's (``material:silver``), the world's own too."""
    words = canon.get("gear_words")
    own = words.get("item_materials") if isinstance(words, Mapping) else ()
    materials = dict.fromkeys([*props.MATERIALS, *(str(one) for one in own or () if str(one).strip())])
    return {
        "making_trades": _rows({one: T.WORDS[one] for one in MAKING_TRADES}),
        "stations": _rows({one: STATION_NAMES[one] for one in STATIONS}),
        "goods_groups": _rows({one: one.capitalize() for one in ECONOMY_GROUPS}),
        "ground_goods": _rows({one: one.capitalize() for one in stands.GOODS}),
        "grounds": _rows({one: one for one in GROUNDS}),
        "gear_kinds": _rows({one: one.replace("_", " ") for one in GEAR_KINDS}),
        "properties": _rows({**{one: _property_name(one) for one in props.PROPERTIES if one != "unique"},
                             **{f"material:{one}": f"made of {one} (weapons)" for one in materials}}),
    }


__all__ = ["NONE", "profession_choices"]

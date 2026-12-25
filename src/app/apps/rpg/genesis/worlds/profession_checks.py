"""What a world says of its trades, held against the world (docs/rpg/design/professions.md, section 11). Pure.

``profession_findings`` refuses a release: a recipe, a material or a pattern that names what the world hasn't got, a
recipe for what is never made, one that needs itself, and one that pays more than its goods cost. All of it can be told
from the published world alone. ``measured`` weighs a recipe at every level; ``profession_notes`` asks it for those that
lose. ``uses_professions`` says whether a world has any of it, for the version of its bundle.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.budgets import MAX_LEVEL
from app.apps.rpg.rules.crafts import recipes as R, trades as T
from app.apps.rpg.rules.interactions import gear, gear_properties

from .lore_sections import _KINDS, _of_kind, lore_rows
from .published_items import published_items, published_words, taught_patterns
from .world_play_sections import WorldPlaySections

# A recipe's result is worth at most this many quarters of its inputs (5.1): the economy's rule, not advice.
MOST_WORTH, INPUTS = 4, 5
CARRIED_GOODS = "goods:"


def probe(canon: Mapping[str, Any], sections: WorldPlaySections) -> dict[str, Any]:
    """As much of a campaign as weighing a recipe reads: the world's things, its recipes, and a market where every group
    of goods is traded at the engine's own price, since a published world brings none of its own (8.1)."""
    from app.apps.rpg.rules.economy import markets
    from app.apps.rpg.rules import economy_figures as figures
    from app.apps.rpg.rules.interactions.gear_items import derived

    words = published_words(canon)
    items = [{**item, "gear": derived({"gear_words": words}, item)} for item in published_items(canon)]  # read once
    return {"world_model": {
        "items": items, "gear_words": words, "budgets": canon.get("budgets"),
        "professions": sections.professions.kept(),
        markets.ECONOMY: {"goods": {group: {"group": group, "base": base} for group, base in figures.BASE.items()}}},
        "player_state": {"level": 1}}


def measured(simulation: Mapping[str, Any], definition_id: str) -> list[tuple[int, int, int]]:
    """(level, what comes out is worth, what goes in is worth) for each level a hero can have; [] for a recipe that
    can't be sized at all."""
    out = []
    for level in range(1, MAX_LEVEL + 1):
        at = {**simulation, "player_state": {**_d(simulation.get("player_state")), "level": level}}
        recipe = R.recipe(at, definition_id)
        if "refused" in recipe:
            return []
        inputs = sum(units * recipe["bases"][group] for group, units in recipe["units"].items())
        out.append((level, recipe["worth"], inputs + R.items_worth(at, recipe["items"])))
    return out


def ranges(levels: Iterable[int]) -> str:
    """Levels as an author reads them: "1-3, 7"."""
    runs: list[list[int]] = []
    for level in sorted(levels):
        if runs and level == runs[-1][1] + 1:
            runs[-1][1] = level
        else:
            runs.append([level, level])
    return ", ".join(str(first) if first == last else f"{first}-{last}" for first, last in runs)


def in_a_circle(takes: Mapping[str, Collection[str]]) -> list[str]:
    """The definitions whose recipe needs one of themselves, directly or through others."""
    def needed(start: str) -> set[str]:
        seen: set[str] = set()
        waiting = list(takes.get(start, ()))
        while waiting:
            one = waiting.pop()
            if one not in seen:
                seen.add(one)
                waiting += takes.get(one, ())
        return seen

    return [one for one in takes if one in needed(one)]


def _wrong(simulation: Mapping[str, Any], recipe: Any, has: Any) -> str:
    """What is wrong with one recipe by itself, the first thing: "" for nothing."""
    from app.apps.rpg.rules.interactions import ammunition
    from app.apps.rpg.rules.interactions.gear_items import definition

    made = recipe.makes.item_id
    row = definition(simulation, made)
    derived = _d(row.get("gear"))
    if derived.get("unique") is True:
        return "recipe_for_a_unique"
    if R.is_writing(row):
        return "recipe_for_a_writing"
    if not (recipe.trade or T.trade_of(simulation, made, row)):
        return "recipe_without_a_trade"
    if recipe.makes.quantity > (R.BUNDLES_MOST if _s(derived.get("kind")) == ammunition.KIND else
                                1 if gear.kind_of(_s(derived.get("kind"))).slot else 20):
        return "recipe_makes_too_many"
    if not recipe.goods and any(gear.kind_of(_s(_d(definition(simulation, item.item_id).get("gear")).get("kind"))).slot
                                for item in recipe.items if has(item.item_id)):
        return "recipe_of_gear_alone"  # a piece's worth is its own, and nothing else is there to even it out (5.1)
    return ""


def recipe_findings(simulation: Mapping[str, Any], sections: WorldPlaySections, has: Any) -> list[str]:
    """What is wrong with the world's own recipes, each by itself and all of them together."""
    found: list[str] = []
    recipes = sections.professions.recipes
    twice = {one for one, count in Counter(recipe.makes.item_id for recipe in recipes).items() if count > 1}
    found += [f"play_section_recipe_twice:professions:{one}" for one in twice]
    takes = {recipe.makes.item_id: {item.item_id for item in recipe.items} for recipe in recipes}
    circle = set(in_a_circle(takes))
    found += [f"play_section_recipe_needs_itself:professions:{one}" for one in circle]
    for recipe in recipes:
        named = [recipe.makes.item_id, *(item.item_id for item in recipe.items)]
        unknown = [one for one in named if not has(one)]
        found += [f"play_section_unknown_item:professions:{one}" for one in unknown]
        made = recipe.makes.item_id
        if unknown or made in twice or made in circle:
            continue
        if wrong := _wrong(simulation, recipe, has):
            found.append(f"play_section_{wrong}:professions:{made}")
        elif any(worth * MOST_WORTH > inputs * INPUTS for _, worth, inputs in measured(simulation, made)):
            found.append(f"play_section_recipe_pays_too_much:professions:{made}")
    return found


def _materials(sections: WorldPlaySections, has: Any) -> list[str]:
    materials = sections.professions.materials
    found = [f"play_section_material_twice:professions:{one}"
             for one, count in Counter(row.item_id for row in materials).items() if count > 1]
    for row in materials:
        if not has(row.item_id):
            found.append(f"play_section_unknown_item:professions:{row.item_id}")
        if not gear_properties.known(row.gives) or not all(gear_properties.allowed(kind, row.gives) for kind in row.on):
            found.append(f"play_section_material_gives_nothing:professions:{row.item_id}")
    return found


def _taught(canon: Mapping[str, Any], has: Any) -> list[str]:
    return [f"play_section_unknown_item:teaches_patterns:{_s(row['item_id'])}"
            for section in ("characters", "items") for holder in lore_rows(canon, section)
            for row in taught_patterns(_d(holder).get("teaches_patterns")) if not has(row["item_id"])]


def profession_findings(canon: Mapping[str, Any], sections: WorldPlaySections, *,
                        location_ids: Collection[str]) -> list[str]:
    """What refuses a release, each as ``play_section_<what>:professions:<which>``."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    simulation = probe(canon, sections)

    def has(definition_id: str) -> bool:
        return not definition_id.startswith(CARRIED_GOODS) and bool(definition(simulation, definition_id, fallback={}))

    professions = sections.professions
    places = [row.place for row in professions.yields]
    found = [*recipe_findings(simulation, sections, has), *_materials(sections, has), *_taught(canon, has)]
    found += [f"play_section_yield_twice:professions:{one}" for one, count in Counter(places).items() if count > 1]
    found += [f"play_section_unknown_place:professions:{one}"
              for one in (*places, *(row.place for row in professions.finds if row.place)) if one not in location_ids]
    found += [f"play_section_unknown_item:professions:{thing.item_id}"
              for row in professions.finds for thing in row.things if not has(thing.item_id)]
    return sorted(set(found))


def uses_professions(data: Any) -> bool:
    """Whether a world's exported data has any of it: a section that isn't empty, in its canon or in the editor's draft,
    or a person or a thing that teaches a making. It looks in the rows concerned, not for a word anywhere: lore may have
    a chapter on professions."""
    from .intrigue_checks import rows_of_data

    return _has_section(data) or any(
        row.get("teaches_patterns") and (section in ("characters", "items")
                                          or _of_kind(_s(row.get("kind")), _KINDS["characters"] | _KINDS["items"]))
        for section, row in rows_of_data(data))


def _has_section(value: Any) -> bool:
    if isinstance(value, list):
        return any(_has_section(row) for row in value)
    if not isinstance(value, Mapping):
        return False
    section = value.get("professions")
    if isinstance(section, Mapping) and any(section.get(key) for key in ("trade_words", "recipes", "materials", "yields", "finds")):
        return True
    return any(_has_section(row) for row in value.values() if isinstance(row, (list, Mapping)))


__all__ = ["in_a_circle", "measured", "probe", "profession_findings", "ranges", "recipe_findings", "uses_professions"]

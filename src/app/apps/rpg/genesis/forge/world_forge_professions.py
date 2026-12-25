"""World Forge's trades (docs/rpg/design/professions.md, section 11): the stage that writes a world's things says, with
the thing itself, which trade makes it, what most of it is made of, what it can't be made without, and which makings a
plan or a manual teaches. Publication makes the world's own recipes of that.

What the stage writes is a proposal. ``forged_professions`` holds every recipe and every taught making to the checks an
import is held to (``worlds/profession_checks``), the worth of the thing against its goods at every level among them. One
that fails is dropped and named, never mended by guessing. No model is asked here.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from pydantic import ValidationError

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

USUAL = "usual"  # as things of its kind are: nothing of its own to say
MADE_BY, MAIN, SECOND, WITH, TEACHES = "made_by", "main_good", "second_good", "made_with_ids", "teaches_making_ids"
FIELDS = (MADE_BY, MAIN, SECOND, WITH, TEACHES)
RECIPES_MOST, TAUGHT_MOST = 12, 3
MAKINGS_DROPPED = "makings_dropped"  # where a revision's provenance keeps what was left out
MAIN_SHARE, SECOND_SHARE = 700, 300  # of a recipe's goods, in thousandths
WRITINGS = ("book", "curio", "quest")  # what a plan or a manual plays as: never a weapon or something eaten


def _said(value: Any) -> str:
    """A field's word, "" for what isn't said and for the usual."""
    word = _s(value).strip()
    return "" if word == USUAL else word


def _ids(value: Any) -> list[str]:
    rows = [value] if isinstance(value, str) else value if isinstance(value, (list, tuple)) else []
    return [one for row in rows if (one := _s(row).strip())]


def _goods(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The goods it names; [] for one that names none, whose kind's own are taken then."""
    main, second = _said(row.get(MAIN)), _said(row.get(SECOND))
    if main and second:
        return [{"group": main, "share": MAIN_SHARE}, {"group": second, "share": SECOND_SHARE}]
    return [{"group": one, "share": MAIN_SHARE + SECOND_SHARE} for one in (main or second,) if one]


def _shape_goods(simulation: Mapping[str, Any], definition_id: str) -> list[dict[str, Any]]:
    """The goods of its kind's own shape, for a recipe that names only exact things or nothing at all."""
    from app.apps.rpg.rules.crafts import recipes as R
    from app.apps.rpg.rules.interactions.gear_items import definition

    shape = R.shape_of(definition(simulation, definition_id, fallback={}))
    return [{"group": group, "share": share} for group, share in shape[2].items()] if shape else []


def _recipe(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[Any, str]:
    """The recipe an item's fields say, or why there is none."""
    from app.apps.rpg.genesis.worlds.play_sections_professions import MakingRecipe

    if _s(row.get("rarity")) in ("", "common"):
        return None, "recipe_for_a_common_thing"
    made = _s(row["id"])
    try:
        return MakingRecipe.model_validate({
            "makes": {"item_id": made}, "trade": _said(row.get(MADE_BY)),
            "goods": _goods(row) or _shape_goods(simulation, made),
            "items": [{"item_id": one} for one in _ids(row.get(WITH))]}), ""
    except ValidationError:
        return None, "recipe_unfit"


def _why(finding: str) -> str:
    """A check's own word for what is wrong: ``play_section_<why>:professions:<which>``."""
    return finding.split(":", 1)[0].removeprefix("play_section_")


def _checked(canon: Mapping[str, Any], rows: list[dict[str, Any]], written: Any) -> tuple[list[Any], dict[str, str]]:
    """The recipes that pass, the ones with an exact input first, then the rarer, then by id; and why each other one
    was left out."""
    from app.apps.rpg.genesis.worlds.play_sections_professions import Professions
    from app.apps.rpg.genesis.worlds.profession_checks import in_a_circle, measured, probe, recipe_findings
    from app.apps.rpg.genesis.worlds.world_play_sections import WorldPlaySections
    from app.apps.rpg.rules.interactions.gear import RARITIES
    from app.apps.rpg.rules.interactions.gear_items import definition

    def world(recipes: list[Any]) -> tuple[dict[str, Any], Any]:
        sections = WorldPlaySections(professions=Professions(recipes=tuple(recipes)))
        return {**base, "world_model": {**base["world_model"], "professions": sections.professions.kept()}}, sections

    base = probe(canon, WorldPlaySections())

    def has(definition_id: str) -> bool:
        return bool(definition(base, definition_id, fallback={}))

    kept: dict[str, Any] = {}
    dropped: dict[str, str] = {}
    already = {recipe.makes.item_id for recipe in written}  # what the canon already says of a thing stands
    for row in rows:
        made = _s(row["id"])
        if made in already:
            continue
        recipe, why = _recipe(base, row)
        if recipe is not None:
            simulation, sections = world([recipe])
            found = recipe_findings(simulation, sections, has)
            why = _why(found[0]) if found else "" if measured(simulation, made) else "recipe_unfit"
        if why:
            dropped[made] = why
        else:
            kept[made] = recipe
    circle = in_a_circle({recipe.makes.item_id: {item.item_id for item in recipe.items}
                          for recipe in (*written, *kept.values())})
    for made in [one for one in kept if one in circle]:
        dropped[made] = "recipe_needs_itself"
        del kept[made]
    rarity = {_s(row["id"]): RARITIES.index(_s(row.get("rarity"))) if _s(row.get("rarity")) in RARITIES else 0
              for row in rows}
    ordered = sorted(kept.values(), key=lambda one: (not one.items, -rarity[one.makes.item_id], one.makes.item_id))
    dropped |= {one.makes.item_id: "recipe_one_too_many" for one in ordered[RECIPES_MOST:]}
    return ordered[:RECIPES_MOST], dropped


def _teaches(row: Mapping[str, Any], simulation: Mapping[str, Any], writings: set[str]) -> tuple[list[dict[str, str]], str]:
    """The makings a writing holds, each one that takes learning; and why any of those it names was left out."""
    from app.apps.rpg.rules.crafts import recipes as R

    named = _ids(row.get(TEACHES))
    if _s(row["id"]) not in writings:
        return [], "teaches_and_is_no_writing"
    if len(named) > TAUGHT_MOST or len(set(named)) != len(named):
        return [], "teaches_too_many"
    held = [one for one in named if one not in writings and R.ingredients(simulation, one).get("pattern")]
    return [{"item_id": one} for one in held], "" if len(held) == len(named) else "teaches_what_nobody_learns"


def forged_professions(canon: Mapping[str, Any], world: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """The canon with the recipes and the taught makings its things name, and its era's words for the trades; and what
    was left out, each as ``<item>:<why>``. ``world``: the world's own row, its genre and period with it. The five fields are taken off the things' rows, so the section
    is the only place where it stands. A canon that names nothing gets the words alone."""
    from app.apps.rpg.genesis.worlds.lore_sections import lore_rows
    from app.apps.rpg.genesis.worlds.profession_checks import probe
    from app.apps.rpg.genesis.worlds.world_play_sections import WorldPlaySections, parse_play_sections
    from app.apps.rpg.rules.crafts.words import era_words
    from app.apps.rpg.rules.eras import era_of

    entities = canon.get("entities")
    rows = [_d(row) for row in (entities.values() if isinstance(entities, Mapping) else entities or ())]
    things = {_s(row.get("id")) for row in lore_rows(canon, "items")}
    named = sorted((row for row in rows if _s(row.get("id")) in things), key=lambda row: _s(row.get("id")))
    section = parse_play_sections(canon)[0].professions
    writings = {_s(row["id"]) for row in named if row.get("teaches_patterns")
                or _ids(row.get(TEACHES)) and _s(row.get("item_kind")) in WRITINGS}
    marked: dict[str, Any] = {key: value for key, value in canon.items() if key != "entities"}

    def each(change: Callable[[dict[str, Any]], dict[str, Any]]) -> Any:
        if isinstance(entities, Mapping):
            return {key: change(_d(row)) for key, row in entities.items()}
        return [change(_d(row)) for row in rows]

    # A thing that teaches is a writing from here on, so a recipe for it is refused as one.
    probed = {**marked, "entities": each(lambda row: {**row, "teaches_patterns": [{"item_id": one} for one in _ids(row.get(TEACHES))]}
                                         if _s(row.get("id")) in writings and not row.get("teaches_patterns") else row)}
    recipes, dropped = _checked(probed, [row for row in named if _said(row.get(MADE_BY))], section.recipes)
    section = section.model_copy(update={
        "recipes": (*section.recipes, *recipes),
        "trade_words": {**era_words(era_of({**dict(world), "travel": _d(canon.get("travel"))})), **section.trade_words}})
    simulation = probe(probed, WorldPlaySections(professions=section))
    teaches: dict[str, list[dict[str, str]]] = {}
    for row in named:
        if _ids(row.get(TEACHES)) and not row.get("teaches_patterns"):
            held, why = _teaches(row, simulation, writings)
            if why:
                dropped.setdefault(_s(row["id"]), why)
            if held:
                teaches[_s(row["id"])] = held

    def settled(row: dict[str, Any]) -> dict[str, Any]:
        which = _s(row.get("id"))
        if which not in things:
            return row
        kept = {key: value for key, value in row.items() if key not in FIELDS}
        return {**kept, "teaches_patterns": teaches[which]} if which in teaches else kept

    out = {**canon, "entities": each(settled)} if "entities" in canon else dict(canon)
    if section.written():
        out["professions"] = section.kept()
    return out, [f"{which}:{why}" for which, why in sorted(dropped.items())]


__all__ = ["FIELDS", "MAKINGS_DROPPED", "RECIPES_MOST", "USUAL", "forged_professions"]

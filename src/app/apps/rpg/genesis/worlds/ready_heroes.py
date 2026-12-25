"""The ready-made heroes of an opening (its ``protagonist_options``), as a launch takes them and as the title page shows
them (docs/rpg/design/opening-screen.md, 1.2 and 2.3).

An option names who the hero is (name, pronouns, background, build), what they can do (capabilities, power source, class,
``path`` in the world's growth tree, ``initial_stats``) and what they carry (``gear``, labels as in "trail rations x3" or
"10 silver", and ``starting_items``, the world's own things by id). ``what`` and ``sentence`` are for the player's choice.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.rules.player.growth import path_name, world_tree
from app.apps.rpg.world.looks import hero_look

_PLAYER = ("name", "pronouns", "background", "build", "backstory")
_MADE = ("primary_capability", "secondary_capabilities", "power_source", "generated_class_name", "path", "initial_stats",
         "starting_items")


def hero_request(option: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The option as ``launch_published_scenario`` takes a hero: its ``player`` and its ``new_game``."""
    player = {key: option[key] for key in _PLAYER if option.get(key)}
    made = {key: option[key] for key in _MADE if option.get(key)}
    gear = ", ".join(str(label) for label in option.get("gear") or ())
    if gear:
        made["generated_class_summary"] = "\n".join(
            line for line in (str(option.get("sentence") or ""), f"Starter gear: {gear}") if line)
    return player, {**made, "player": player}


def hero_option(options: Iterable[Mapping[str, Any]], hero_id: str) -> dict[str, Any] | None:
    return next((dict(option) for option in options if str(option.get("id") or "") == hero_id), None)


def shown_heroes(world: Mapping[str, Any], options: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The heroes a player chooses from, each with the look their campaign will give them. ``world`` is the world's row
    or its source: its genre is the art style, and a hero with a ``path`` is dressed by the path's name, their class."""
    from app.apps.rpg.world.map_atlas import art_style_of_genre

    style, tree = art_style_of_genre(str(world.get("genre") or "")), world_tree(world)
    return [_shown(option, tree, style) for option in options if option.get("id") and option.get("name")]


def _shown(option: Mapping[str, Any], tree: Mapping[str, Any] | None, style: str) -> dict[str, Any]:
    path = str(option.get("path") or "")
    hero_class = (path_name(tree, path) if tree and path else "") or str(option.get("generated_class_name") or "")
    sheet = {**{key: option.get(key) for key in _PLAYER}, "class": hero_class,
             "role": option.get("primary_capability")}
    return {"id": str(option["id"]), "name": str(option["name"]), "what": str(option.get("what") or hero_class),
            "sentence": str(option.get("sentence") or option.get("background") or ""),
            "look": hero_look(sheet, style=style)}


__all__ = ["hero_option", "hero_request", "shown_heroes"]

"""A campaign's card on the title screen: where the story stopped, as the hero knows it (opening-screen.md, 2.2).

Computed from the saved document alone, so a card is current while the campaign's revision is. **Whatever is on a card
either raises the campaign's revision when it changes, or isn't on the card**: the title, the turns and the level are
the list's own columns, the last telling has a route of its own. A look and a scene are worked out by code, so a change
to that code changes cards too: ``CARD_VERSION`` goes up when the test of fixed cards says so.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import wayside_spot
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.dialogue.scene import part_of_day
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.foundation.state.place_condition import place_name
from app.apps.rpg.rules.places.scenery import plain_scene, scene_of
from app.apps.rpg.world.looks import campaign_style, hero_look, person_look, style_of

logger = logging.getLogger(__name__)

CARD_VERSION = 1
COMPANIONS_SHOWN = 3
_DAY_MINUTES = 1440


class UnreadableCampaign(ValueError):
    """A saved campaign without what a card is read from: older than the world model, or damaged."""


def card_of(document: Mapping[str, Any]) -> dict[str, Any]:
    """The card of a campaign's document, which the caller has brought to the current version in memory."""
    simulation = _d(_sections.simulation_state_of(document))
    place = weather.hero_place(simulation)
    known = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    if not place or (place not in known and wayside_spot(place) is None):
        raise UnreadableCampaign("the campaign's world has no place where its hero stands")
    style = campaign_style(document)
    minutes = _minutes(simulation)
    return {
        "readable": True, "style": style, "hero": _hero(document, simulation, style),
        "companions": _companions(simulation, style), "place_id": place, "place": _place(simulation, place),
        "day": None if minutes is None else minutes // _DAY_MINUTES + 1,
        "part_of_day": "" if minutes is None else part_of_day(minutes),
        "scene": scene_of(simulation, place, style=style).as_row(),
    }


def plain_card(document: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The card of a campaign that can't be read: its art style's own scene, and nothing said of its hero."""
    try:
        style = campaign_style(document or {})
    except Exception:  # whatever is wrong with the document, the campaign still has its card
        logger.warning("rpg_campaign_style_not_read", exc_info=True)
        style = style_of("")
    return {"readable": False, "style": style, "hero": None, "companions": [], "place_id": "", "place": "", "day": None,
            "part_of_day": "", "scene": plain_scene(style).as_row()}


def _minutes(simulation: Mapping[str, Any]) -> int | None:
    return weather.now(simulation) if weather.environment(simulation).get("absolute_minutes") is not None else None


def _hero(document: Mapping[str, Any], simulation: Mapping[str, Any], style: str) -> dict[str, Any] | None:
    """The hero as their sheet has them, over what the simulation keeps, as on the play screen."""
    sheet = {**_d(_sections.player_state_of(simulation)), **_d(_d(document.get("state")).get("player"))}
    name = _s(sheet.get("name")).strip()
    return {"name": name, "look": hero_look(sheet, style=style)} if name else None


def _companions(simulation: Mapping[str, Any], style: str) -> list[dict[str, Any]]:
    """Who travels with the hero now: nobody told to wait somewhere, and nobody who is held."""
    people = {**_d(_sections.npc_index_of(simulation)), **_d(_d(_sections.world_model_of(simulation)).get("npcs"))}
    shown = []
    for row in active_members(simulation)[:COMPANIONS_SHOWN]:
        npc_id = _s(row.get("npc_id")) or _s(row.get("name"))
        person = _d(people.get(npc_id)) or row
        shown.append({"name": _s(row.get("name")) or _s(person.get("name")),
                      "look": person_look(person, key=npc_id, style=style)})
    return shown


def _place(simulation: Mapping[str, Any], place: str) -> str:
    """The place's name; a spot where a journey stopped, as play names it."""
    spot = wayside_spot(place)
    if spot is None:
        return place_name(simulation, place)
    first, second = (place_name(simulation, end) or end for end in spot.ends)
    return f"The road between {first} and {second}"


__all__ = ["CARD_VERSION", "COMPANIONS_SHOWN", "UnreadableCampaign", "card_of", "plain_card"]

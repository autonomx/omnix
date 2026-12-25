"""Creature types the game master designs ahead of the hero (docs/rpg/design/enemies.md, section 13), off the turn.

A designed creature is a type: the model gives its words and its choices from the closed lists, with a level range;
code checks them (``rules/designs.designed_type``) and makes every number. The area call asks for types when it fills
an area in (and for a region's master with its lair, when the region has none); this module's call tops a region up
when, near the hero, fewer than ``designs.TOP_UP_BELOW`` kinds live there at its band or a wild place there has none,
and takes the player's standing wishes (game-master directions) as its request. Each type is checked here before it
is stored as a ``gm_area`` proposal (``top_up``), and checked again when ``rules/inventions.fold_area_entry`` folds
it in. Nothing here writes the campaign.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.state.reads import campaign_key
from app.apps.rpg.foundation.model_records import attach_kept, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.rules.action_points import BASE, PRICE_LEAST, PRICE_MOST
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
TOP_UP_TIMEOUT_SECONDS = 60.0
TOP_UP_TURNS = 20  # at most one top-up a region every 20 turns (section 13)
TOP_UP_MOST = 3  # types a top-up asks for at once
# What a weapon or a thing to use costs in a fight (action-points.md, 3): whoever designs one says so.
POINTS_RULE = (f"its points, for a weapon or a thing to use, from {PRICE_LEAST} to {PRICE_MOST}: what one blow, shot or use "
               f"costs of a fighter's turn of {BASE} (a knife 2, a pistol 3, a sword, a bow or a potion 4, a rifle 5, a "
               "great weapon 8)")
# How a creature type is written: the area call and the top-up give the same shape. Braces doubled: it is formatted.
TYPE_RULE = (
    "A creature is a type, never its numbers: play is {{\"kind\": one of LISTS.kinds, \"archetype\": one of "
    "LISTS.archetypes, \"group\": one of LISTS.groups, \"behaviour\": one of LISTS.behaviours, \"moves\": one of "
    "LISTS.moves (how it stands in a fight: press goes up to its prey, surround goes for its far side, hold keeps a "
    "place, keep_away shoots and stays out of reach), \"size\": one of LISTS.sizes, \"pace\": one of LISTS.paces, "
    "\"weight\": one of LISTS.weights (how common it is), \"terrains\": [of LISTS.terrains, those of LAND it lives in], \"site_kinds\": "
    "[of LISTS.site_kinds], \"levels\": {{\"low\", \"high\"}} inside BAND, \"traits\": [short words], \"weakness\": "
    "one word, \"resists\": [of LISTS.materials, often none], \"champion_names\": [names a famous one of them is "
    "called], \"drop_names\": {{part word: what that part of it is called}}}}. Code makes its health, damage, "
    "defence, experience, loot and prices: write no number in its words. Make it unlike KINDS_HERE and fit for "
    "the land and its lore.")
_PROMPT = prompt_template(
    "rpg.game_master.creatures", "2",
    "You are the game master of a role-playing campaign, designing kinds of creature for a region before the hero "
    "comes. Design at most WANTED new kinds that live in the REGION, within the world's PALETTE and the region's "
    "lore. WISHES are what the player would like to meet, in their own words: follow one when the region allows, "
    "never as a rule. " + TYPE_RULE + " Name only ids in WORLD. Never tell a secret. Reply with JSON only: "
    "{{\"entries\": [{{\"kind\": \"creature\", \"name\", \"description\", \"play\": {{}}}}]}}. " + WORLD_DATA_RULE
    + "\nREGION: {v0}\nCONTEXT: ",
)


def design_context(document: Mapping[str, Any], region_id: str) -> dict[str, Any]:
    """What a design call is told of a region: the closed lists, its land and band, the kinds that live there."""
    from app.apps.rpg.rules.combat.distance import PACES, SIZE_WORDS
    from app.apps.rpg.rules.combat.habits import HABITS
    from app.apps.rpg.rules.creature_kinds import ARCHETYPES, KINDS
    from app.apps.rpg.rules.designs import (
        BEHAVIOURS, WEIGHT_WORDS, resistible_materials, region_band, region_kinds, region_land,
    )
    from app.apps.rpg.rules.ecology import GROUPS, SITE_KINDS, TERRAINS, definitions
    from app.apps.rpg.rules.loot import KIND_PARTS

    simulation = _d(_sections.simulation_state_of(document))
    lands, sites = region_land(simulation, region_id)
    band = region_band(simulation, region_id)
    rows = definitions(simulation)
    return {"LISTS": {"kinds": list(KINDS), "archetypes": list(ARCHETYPES), "groups": list(GROUPS),
                      "behaviours": list(BEHAVIOURS), "moves": list(HABITS), "sizes": list(SIZE_WORDS),
                      "paces": list(PACES), "weights": list(WEIGHT_WORDS), "terrains": list(TERRAINS),
                      "site_kinds": list(SITE_KINDS), "materials": sorted(resistible_materials(simulation)),
                      "parts": {kind: [part for part, _loot in parts] for kind, parts in KIND_PARTS.items() if parts}},
            "LAND": {"terrains": sorted(lands), "site_kinds": sorted(sites)},
            "BAND": {"low": band[0], "high": band[1]} if band else None,
            "KINDS_HERE": [_s(_d(rows.get(key)).get("name")) for key in region_kinds(simulation, region_id)]}


def checked_type(document: Mapping[str, Any], region_id: str, row: Mapping[str, Any], names: set[str], *,
                 master: bool = False) -> str:
    """Why a designed type is refused before it is stored, or ``""``: a name, new; no secret; code's checks."""
    from app.apps.rpg.rules.consequences import names_a_secret_here
    from app.apps.rpg.rules.designs import designed_type
    from app.apps.rpg.rules.inventions import invention_id

    simulation = _d(_sections.simulation_state_of(document))
    name = _s(row.get("name")).strip()
    if not name or len(name) > 120:
        return "no name"
    if name.casefold() in names:
        return "its name clashes with the world's"
    texts = [name, _s(row.get("description")), json.dumps(_d(row.get("play")), ensure_ascii=False)]
    if any(names_a_secret_here(simulation, text) for text in texts if text):
        return "it names a secret"
    _definition, why = designed_type(simulation, region_id, invention_id(campaign_key(document), name), name,
                                     _s(row.get("description")), _d(row.get("play")), master=master)
    return why


def _parse(raw: str) -> list[dict[str, Any]] | None:
    """The answer's rows; None when it is not the JSON asked for."""
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        rows = _d(json.loads(match.group(0)) if match else {}).get("entries")
    except json.JSONDecodeError:
        return None
    return [_d(row) for row in rows] if isinstance(rows, list) else None


def regions_wanting(document: Mapping[str, Any]) -> list[str]:
    """The regions next to the hero, already filled in, that want a top-up now, or have room and a standing wish;
    none where the world's author forbids designs."""
    from app.apps.rpg.narration.game_master.area_call import near_regions
    from app.apps.rpg.rules.designs import designs_allowed, room_for, wants_top_up
    from app.apps.rpg.rules.direction import standing

    simulation = _d(_sections.simulation_state_of(document))
    filled = _d(_sections.area_detail_of(simulation))
    wished = bool(standing(simulation))
    if not designs_allowed(simulation):
        return []
    return [region for region in near_regions(document) if _l(_d(filled.get(region)).get("entries"))
            and (wants_top_up(simulation, region) or wished and room_for(simulation, region) > 0)]


@model_call("gm_creatures")
def top_up(session_id: str, document: Mapping[str, Any], region_id: str, *, revision: int) -> dict[str, Any]:
    """Ask the game master for new kinds for ``region_id``, check them, and store what passes as proposals."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals
    from app.apps.rpg.narration.game_master.direction_call import _palette
    from app.apps.rpg.rules.contracts import secrets_held
    from app.apps.rpg.rules.designs import TOP_UP_BELOW, kinds_at_band, room_for
    from app.apps.rpg.rules.direction import standing
    from app.apps.rpg.rules.inventions import known_names
    from app.apps.rpg.rules.secrets import for_the_model

    simulation = _d(_sections.simulation_state_of(document))
    if region_id not in regions_wanting(document):
        return {"proposed": 0, "dropped": [], "reason": "the region has its kinds"}
    gateway = build_app_llm_gateway()
    if gateway is None:
        return {"proposed": 0, "dropped": [], "reason": "no model"}
    world = _d(_sections.world_model_of(simulation))
    secrets = list(secrets_held(world.get("npcs")))
    wanted = max(1, min(TOP_UP_MOST, room_for(simulation, region_id),
                        TOP_UP_BELOW - len(kinds_at_band(simulation, region_id))))
    from app.apps.rpg.rules.places.telling import place_read

    places = {place_id: place_read(simulation, place_id, row)
              for place_id, row in _d(world.get("locations")).items() if _s(_d(row).get("region_id")) == region_id
              and not _d(row).get("hidden")}
    context = {"WANTED": wanted, "WORLD": _palette(simulation), **design_context(document, region_id),
               "REGION": for_the_model({"id": region_id, "places": places}, secrets),
               "PALETTE": for_the_model(_d(_d(_d(world.get("gm_guide")).get("areas")).get(region_id)), secrets)}
    wishes = [_s(row.get("text")) for row in standing(simulation) if _s(row.get("text"))]
    if wishes:  # the player's words, as data (game-master-directions.md)
        context["WISHES"] = wishes
    prompt = world_prompt(_PROMPT, context, v0=region_id)
    try:
        raw = gateway.generate(prompt, timeout_s=TOP_UP_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.7, "max_tokens": 1500})
    except Exception:
        logger.warning("rpg_game_master_top_up_failed session=%s region=%s", session_id, region_id, exc_info=True)
        return {"proposed": 0, "dropped": [], "reason": "the model failed"}
    names = known_names(simulation)
    kept, dropped, rows = [], [], _parse(_s(raw))
    for row in (rows or [])[:wanted]:
        why = "only creatures" if _s(row.get("kind")) != "creature" else checked_type(document, region_id, row, names)
        if why:
            dropped.append(f"creature: {why}")
            continue
        names.add(_s(row.get("name")).strip().casefold())
        kept.append(row)
    attach_kept(kept, dropped, read=rows is not None)
    proposals = [Proposal(proposal_id=f"topup:{session_id}:{region_id}:{revision}:{index}", kind="gm_area",
                          source="area", after_revision=revision, reason=f"topping up {region_id}",
                          payload={"area_id": region_id, "entry": row, "top_up": True})
                 for index, row in enumerate(kept)]
    stored = record_proposals(session_id, proposals) if proposals else 0
    return {"proposed": stored, "dropped": dropped, "reason": f"topup:{region_id}"}


__all__ = ["POINTS_RULE", "TOP_UP_TURNS", "TYPE_RULE", "checked_type", "design_context", "regions_wanting", "top_up"]

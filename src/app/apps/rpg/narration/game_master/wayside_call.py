"""The game master's wayside call (docs/rpg/design/encounters.md, Q-86 to Q-90): encounters cast ahead, off the turn.

When the hero arrives somewhere, the regions next to them (their own, and those its roads reach) whose deck lacks an
encounter of a kind the campaign's settings bring are stocked, one job a region and deck state: the game master casts
encounters from the region's lore and the world's palette: a hostile band, travellers, others' fight, a situation,
or one of its own making (a special, played as one of those). It invents people only; creatures, factions and
pressures are the world's (Q-87); it sets no number, reward or outcome, which are code's. Each card is checked here
(``rules/wayside.checked_card``) and stored as a proposal (``gm_wayside``, EV-11) for the next turn to fold in
through ``rules/wayside.fold_card``, which checks it again. Nothing here writes the campaign.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.model_records import attach_kept, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.narration.game_master.direction_call import _palette
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.apps.rpg.rules.checks import CHECK_KINDS
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
from app.apps.rpg.rules.contracts import secrets_held
from app.apps.rpg.rules.ecology import lives_in_region
from app.apps.rpg.rules.places.telling import place_read
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.secrets import for_the_model
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.rules.wayside import MOST_CARDS, checked_card, creatures_live_in, drawn, land_wrong, region_of
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
WAYSIDE_TIMEOUT_SECONDS = 60.0
_PROMPT = prompt_template(
    "rpg.game_master.wayside", "5",
    "You are the game master of a role-playing campaign, casting encounters for the wild roads of a REGION before the "
    "hero travels them: at most WANTED of each kind. Shape each from the REGION's lore and the world's PALETTE, so it "
    "belongs there and keeps the road interesting. A card may be met on any road or at any stop of the REGION: say "
    "nothing of which town, camp or landmark it happens at. Kinds: hostile (a band of 1 to 4 people who bar the way and ask a "
    "toll), traveller (1 or 2 people on the road, who may sell plain wares), skirmish (others fighting: two sides, "
    "each 1 to 3 people, or one side a creature of WORLD with a count of 1 to 3), situation (something in the way to "
    "deal with, with at most one person in it, tried by one of CHECKS), special (an encounter of your own making that "
    "plays as one of those four, its shape). Invent people only: a creature is one of WORLD's creatures, and a "
    "faction or pressure named is one of WORLD's. Never write the hero's actions or what comes of them, never a "
    "number (code sets tolls, prices and strength), never a reward. Each person has a new name, a calling (what they "
    "do) and a line (how they come across). Reply with JSON only: {{\"cards\": [{{\"kind\", \"shape\" (special only), "
    "\"title\", \"told\" (what the hero comes upon, a sentence or two), \"strangers\": [{{\"name\", \"pronouns\" (she/her, he/him or they/them), \"calling\", "
    "\"line\", \"sells\": [{{\"name\", \"kind\": meal|drink|shop_goods, \"value\": cheap|ordinary|dear, "
    "\"description\"}}]}}], \"sides\" (skirmish: two of {{\"name\", \"strangers\"}} or {{\"name\", \"creature_id\", "
    "\"count\"}}, and \"told\" says that many of them), \"check\", \"try\" (what trying is called), \"success\", \"failure\", \"hazard\" (true when failing "
    "hurts) (situation), \"faction_id\", \"pressure_id\" (optional), "
    "\"needs\" (only for an encounter that tells of a flood or of a "
    "wildfire: high_water or fire; it is met only while there is one, and beside the others WANTED)}}]}}. " + WORLD_DATA_RULE
    + "\nREGION: {v0}\nCONTEXT: ",
)


def regions_wanting(document: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    """The regions next to the hero (their own, then those its roads reach) whose deck lacks an encounter of a kind
    the settings bring, and what each lacks."""
    from app.apps.rpg.rules.wayside import wanted

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    here = hero_location(simulation)
    own = region_of(simulation, here)
    places = {here} | {place for place, row in _d(world.get("locations")).items()
                       if own and _s(_d(row).get("region_id")) == own}
    near = [here]
    for route in _l(world.get("routes")):
        start, end = _s(_d(route).get("from")), _s(_d(route).get("to"))
        near += [end] if start in places else [start] if end in places else []
    regions = [region_of(simulation, place) for place in near]
    return {region: lacks for region in dict.fromkeys(regions) if region and (lacks := wanted(simulation, region))}


def _parse(raw: str) -> list[dict[str, Any]] | None:
    """The answer's rows; None when it is not the JSON asked for."""
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        rows = _d(json.loads(match.group(0)) if match else {}).get("cards")
    except json.JSONDecodeError:
        return None
    return [_d(row) for row in rows] if isinstance(rows, list) else None


def checked(document: Mapping[str, Any], region_id: str, rows: list[dict[str, Any]]
            ) -> tuple[list[dict[str, Any]], list[str]]:
    """The cards that pass code's checks, within what the region lacks, and why the others did not."""
    from app.apps.rpg.rules.wayside import wanted

    simulation = _d(_sections.simulation_state_of(document))
    lacks = wanted(simulation, region_id)
    kept, dropped = [], []
    names: set[str] = set()
    for row in rows[:MOST_CARDS]:
        made, why = checked_card(simulation, row)
        people = [_s(_d(person).get("name")).casefold() for person in (
            *_l(made.get("strangers")), *(person for side in _l(made.get("sides")) for person in _l(_d(side).get("strangers"))))]
        if not why and not creatures_live_in(simulation, made, region_id):
            why = "a side's creature lives nowhere in the region"
        why = why or land_wrong(simulation, made, region_id)
        if not why and not made.get("needs") and lacks.get(made["kind"], 0) <= 0:
            why = f"no {made['kind']} encounter is wanted"
        if not why and names & set(people):
            why = "a name another card gave"
        if why:
            dropped.append(f"{_s(row.get('kind')) or '?'}: {why}")
            continue
        if not made.get("needs"):  # it fills no place of the deck's (``wayside_cards.wanted``)
            lacks[made["kind"]] -= 1
        names |= set(people)
        kept.append(made)
    return kept, dropped


@model_call("gm_wayside")
def cast(session_id: str, document: Mapping[str, Any], region_id: str, *, revision: int) -> dict[str, Any]:
    """Ask the game master for ``region_id``'s encounters, check what it casts, and store what passes as proposals."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals
    from app.apps.rpg.rules.wayside import wanted

    gateway = build_app_llm_gateway()
    if gateway is None:
        return {"proposed": 0, "dropped": [], "reason": "no model"}
    simulation = _d(_sections.simulation_state_of(document))
    lacks = wanted(simulation, region_id)
    if not lacks:
        return {"proposed": 0, "dropped": [], "reason": "the region's deck holds what it wants"}
    world = _d(_sections.world_model_of(simulation))
    secrets = list(secrets_held(world.get("npcs")))

    places = {place_id: place_read(simulation, place_id, row)
              for place_id, row in open_places(world).items() if _s(row.get("region_id")) == region_id}

    palette = _palette(simulation)
    palette = {**palette,  # only the creatures that live somewhere in the region (enemies.md, 2)
               "creatures": {creature_id: row for creature_id, row in _d(palette.get("creatures")).items()
                             if lives_in_region(simulation, _d(campaign_creature_definition(simulation, creature_id)),
                                                region_id)},
               "factions": {group_id: _s(_d(row).get("name")) for group_id, row in _d(world.get("groups")).items()},
               "pressures": [_s(_d(row).get("pressure_id")) for row in _l(world.get("pressures"))]}
    context = {"WANTED": lacks, "CHECKS": list(CHECK_KINDS), "WORLD": for_the_model(palette, secrets),
               "REGION": for_the_model({"id": region_id, "places": places}, secrets),
               "PALETTE": for_the_model(_d(_d(_d(world.get("gm_guide")).get("areas")).get(region_id)), secrets)}
    prompt = world_prompt(_PROMPT, context, v0=region_id)
    try:
        raw = gateway.generate(prompt, timeout_s=WAYSIDE_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.8, "max_tokens": 2500})
    except Exception:
        logger.warning("rpg_game_master_wayside_failed session=%s region=%s", session_id, region_id, exc_info=True)
        return {"proposed": 0, "dropped": [], "reason": "the model failed"}
    rows = _parse(_s(raw))
    kept, dropped = checked(document, region_id, rows or [])
    attach_kept(kept, dropped, read=rows is not None)
    dealt = drawn(simulation, region_id)
    proposals = [Proposal(proposal_id=f"wayside:{session_id}:{region_id}:{dealt}:{revision}:{index}", kind="gm_wayside",
                          source="game_master", after_revision=revision, reason=f"encounters for {region_id}",
                          payload={"region_id": region_id, "card_id": f"way:{region_id}:{dealt}:{revision}:{index}",
                                   "card": row})
                 for index, row in enumerate(kept)]
    stored = record_proposals(session_id, proposals) if proposals else 0
    return {"proposed": stored, "dropped": dropped, "reason": f"wayside:{region_id}"}


__all__ = ["cast", "checked", "regions_wanting"]

"""A light person made full when the hero gets involved with them (docs/rpg/design/population.md, 6; roadmap §7 Q-25).

A made person is light (a name, a job, a line, a day) until a turn involves the hero with them (``rules/population.
deepen_triggers``); then the game master's job asks the model for what a full person has: one or two goals, a
secret, and what they know. The answer is stored as a proposal (``gm_deepen``) that the next turn folds in through
``rules/population.fold_deepen``, which checks it. Only the person's public fields and their place's are sent.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
DEEPEN_TIMEOUT_SECONDS = 60.0
_PROMPT = prompt_template(
    "rpg.game_master.deepen", "1",
    "You are the game master of a role-playing campaign. The hero has got involved with PERSON, one of the "
    "ordinary people of a town, known so far only by a line. Make them a full person who fits that line, their "
    "job, their household and their PLACE: one or two things they want (each a goal: a summary and its topics), "
    "one secret of their own (small and personal, never touching the world's great matters), and up to three things "
    "they know and would tell (each a line and its topics). Never contradict the line. Reply with JSON only: "
    "{{\"goals\": [{{\"summary\", \"topics\": []}}], \"secret\": \"\", \"knowledge\": [{{\"text\", \"topics\": []}}]}}. "
    + WORLD_DATA_RULE + "\nPERSON: {v0} (below)\nCONTEXT: ",
)


def _parse(raw: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        return _d(json.loads(match.group(0))) if match else {}
    except json.JSONDecodeError:
        return {}


@model_call("gm_deepen")
def deepen(session_id: str, document: Mapping[str, Any], npc_id: str, *, revision: int) -> dict[str, Any]:
    """Ask the game master to make a light person full, and store the answer as a proposal for the next turn."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals
    from app.apps.rpg.rules.population import is_light

    simulation = _d(_sections.simulation_state_of(document))
    if not is_light(simulation, npc_id):
        return {"proposed": 0, "dropped": [], "reason": "not light"}
    gateway = build_app_llm_gateway()
    if gateway is None:
        return {"proposed": 0, "dropped": [], "reason": "no model"}
    world = _d(_sections.world_model_of(simulation))
    person = _d(_d(world.get("npcs")).get(npc_id))
    place_id = _s(person.get("location_id"))
    from app.apps.rpg.rules.places.telling import place_read

    place = place_read(simulation, place_id, _d(world.get("locations")).get(place_id))
    context = {"PERSON": {key: person.get(key) for key in ("name", "role", "description", "household")},
               "PLACE": place}
    prompt = world_prompt(_PROMPT, context, v0="the one named in PERSON")  # their name only as world data
    try:
        raw = gateway.generate(prompt, timeout_s=DEEPEN_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.7, "max_tokens": 1200})
    except Exception:
        logger.warning("rpg_game_master_deepen_failed session=%s npc=%s", session_id, npc_id, exc_info=True)
        return {"proposed": 0, "dropped": [], "reason": "the model failed"}
    answer = _parse(_s(raw))
    if not (_l(answer.get("goals")) or _s(answer.get("secret")) or _l(answer.get("knowledge"))):
        attach_outcome("malformed", "an empty answer")
        return {"proposed": 0, "dropped": ["an empty answer"], "reason": "the model failed"}
    attach_outcome("accepted")
    proposal = Proposal(proposal_id=f"deepen:{revision}:{session_id}:{npc_id}"[:300], kind="gm_deepen", source="game_master",
                        after_revision=revision, reason=f"{_s(person.get('name'))} becomes a full person",
                        payload={"npc_id": npc_id, "goals": _l(answer.get("goals"))[:2],
                                 "secret": _s(answer.get("secret")), "knowledge": _l(answer.get("knowledge"))[:3]})
    return {"proposed": record_proposals(session_id, [proposal]), "dropped": [], "reason": f"deepen:{npc_id}"}


__all__ = ["deepen"]

"""A herald's proclamation or a soldier's telling of a political moment (docs/rpg/design/politics.md, section 24).

After a commit, each moment the hero would hear told (``rules/politics/tellings.moments``: a decision passed where
they are or by a polity they rule, a battle there or by one) gets one job. It asks the model for two or three
sentences in the world's voice, told from the moment's public facts only, and stores them as a proposal
(``politics_telling``) that the next turn folds in through ``tellings.fold_telling``, which checks its claims by
subject. No vote, private stance or number is sent.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
TELLING_TIMEOUT_SECONDS = 45.0
_PROMPT = prompt_template(
    "rpg.game_master.political_telling", "1",
    "You are the game master of a role-playing campaign. Tell MOMENT as the hero hears it in the street: for a "
    "proclamation, a herald's words announcing what POLITY decided on its issue; for a battle, a soldier's or "
    "townsperson's account of who won at the place. Two or three sentences, in the world's voice. Say only what "
    "MOMENT says: never another outcome, never a number, a count or a day. Reply with the telling only, no quotes "
    "or labels. " + WORLD_DATA_RULE + "\nCONTEXT: ",
)


@model_call("gm_telling")
def tell(session_id: str, document: Mapping[str, Any], moment_id: str, *, revision: int) -> dict[str, Any]:
    """Ask for a telling of the moment, and store it as a proposal for the next turn."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals
    from app.apps.rpg.rules.politics.tellings import moments

    simulation = _d(_sections.simulation_state_of(document))
    moment = next((row for row in moments(simulation) if row["id"] == moment_id), None)
    if moment is None:
        return {"proposed": 0, "dropped": [], "reason": "no such moment"}
    gateway = build_app_llm_gateway()
    if gateway is None:
        return {"proposed": 0, "dropped": [], "reason": "no model"}
    prompt = world_prompt(_PROMPT, {"MOMENT": {key: value for key, value in moment.items() if key != "id"}})
    try:
        raw = gateway.generate(prompt, timeout_s=TELLING_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.8, "max_tokens": 300})
    except Exception:
        logger.warning("rpg_game_master_telling_failed session=%s moment=%s", session_id, moment_id, exc_info=True)
        return {"proposed": 0, "dropped": [], "reason": "the model failed"}
    text = " ".join(_s(raw).strip().strip('"').split())
    attach_outcome("accepted" if text else "malformed")
    if not text:
        return {"proposed": 0, "dropped": ["an empty answer"], "reason": "the model failed"}
    proposal = Proposal(proposal_id=f"telling:{revision}:{session_id}:{moment_id}"[:300], kind="politics_telling",
                        source="game_master", after_revision=revision, reason=f"a telling of {moment['kind']}",
                        payload={"moment": moment_id, "text": text})
    return {"proposed": record_proposals(session_id, [proposal]), "dropped": [], "reason": f"telling:{moment_id}"}


__all__ = ["tell"]

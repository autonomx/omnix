"""The quest log's buttons as turns: a deep quest's question settled, let lie or looked into (deep-quests.md, 4), and a
person's story followed or no longer (life-stories.md, 4)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.request import TurnRequest
from app.apps.rpg.session.turn.resolution import Resolution, resolve_turn


def matter_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A button of the quest log (deep-quests.md, 4): an ending taken, a question let lie, or a loose end looked into.
    The button said first what can't be undone, so it isn't asked again. One that can't be done refuses the request
    with its reason, with no turn taken."""
    from app.apps.rpg.session.turn.run import run_planned_turn

    target = _s(action.get("matter_id"))
    if _d(_sections.combat_state_of(_d(_sections.simulation_state_of(session)))).get("active") is True:
        return {"ok": False, "error": "matter_refused", "status_code": 409,
                "detail": "That can wait until the fight is over."}
    planned = PlannedAction(mechanic="settle", target_id=target, ticks=0, reason=target.partition("|")[0],
                            confirmed=True)
    resolution = resolve_turn(planned, session, "")
    if resolution is None or resolution.refused:
        return {"ok": False, "error": "matter_refused", "status_code": 409,
                "detail": " ".join(resolution.lines) if resolution is not None else "That cannot be done now."}
    reading = IntentCandidate(family="settle", target_id=target, confidence=1.0, reason="log")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def life_story_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """*Follow* on a person's card, or *Stop following* on their story's; no time passes and no model is called. One
    that can't be done refuses the request with its reason, with no turn taken."""
    from app.apps.rpg.rules.life_stories.turns import follow, stop  # the mechanic's owning rule
    from app.apps.rpg.session.turn.run import run_planned_turn

    move = {"follow": follow, "stop": stop}.get(_s(action.get("move")))
    chosen = move(_d(_sections.simulation_state_of(session)), _s(action.get("npc_id"))) if move else None
    if chosen is None or chosen.refused:
        return {"ok": False, "error": "life_story_refused", "status_code": 409,
                "detail": " ".join(chosen.lines) if chosen else "That cannot be done now."}
    resolution = Resolution(chosen.changes, chosen.lines, told=False,
                            action_result={"kind": "life_story", "detail": " ".join(chosen.lines)})
    planned = PlannedAction(mechanic="life_story", ticks=0, reason=_s(action.get("move")))
    reading = IntentCandidate(family="status", confidence=1.0, reason="life_story")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)

"""The prompt inspector's routes (takes-inspector-pacing-settings.md, part 2; Q-558).

Off until the workspace's operator switches it on, since it shows what the game master is sent, what the player must
not know yet included. The switch and the records are ``rpg:admin`` (``app.security.permissions``), and every view is
audited: who, when, which campaign and turn.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.apps.rpg.edge.api.web_contracts import documented
from app.apps.rpg.edge.api.web_contracts_model_calls import (
    RpgModelCallsResponse,
    RpgModelCallTurnsResponse,
    RpgPromptInspectorResponse,
)

_ROUTE_SENTINEL = "_omnix_rpg_model_call_routes_registered"


class RpgPromptInspectorBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


def _operator() -> bool:
    from app.runtime.tenant_context import current_tenant
    from app.security.permissions import has_permission

    return has_permission(current_tenant().roles, "rpg:admin")


def _viewed(session_id: str, turn_id: str, calls: int) -> None:
    from app.security.audit import record

    record("rpg.prompts.view", target_type="rpg_campaign", target_id=session_id,
           details={"turn_id": turn_id, "calls": calls})


def register_rpg_model_call_routes(router: APIRouter, state) -> None:
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)

    @router.get("/api/rpg/prompt-inspector", tags=["rpg-debug"], responses=documented(RpgPromptInspectorResponse))
    def rpg_prompt_inspector() -> dict[str, Any]:
        from app.apps.rpg.foundation.persistence.rpg_model_call_repository import in_unit_of_work
        from app.persistence.runtime import uses_postgresql_runtime

        operator = uses_postgresql_runtime() and _operator()
        enabled = operator and in_unit_of_work(lambda records, context: records.enabled(context))
        return {"ok": True, "enabled": bool(enabled), "operator": operator}

    @router.put("/api/rpg/prompt-inspector", tags=["rpg-debug"], responses=documented(RpgPromptInspectorResponse))
    def rpg_switch_prompt_inspector(request_body: RpgPromptInspectorBody) -> dict[str, Any]:
        """Switched on, it records from then on and recovers nothing earlier; off, it records nothing. What was
        recorded stays until its bounds."""
        from app.apps.rpg.foundation import prompt_inspector
        from app.apps.rpg.foundation.persistence.rpg_model_call_repository import in_unit_of_work
        from app.runtime.tenant_context import current_tenant
        from app.security.audit import record

        in_unit_of_work(lambda records, context: records.switch(context, request_body.enabled), write=True)
        workspace_id = current_tenant().workspace_id
        prompt_inspector.switched(workspace_id, request_body.enabled)
        record("rpg.prompts.switch", target_type="workspace", target_id=workspace_id,
               details={"enabled": request_body.enabled})
        return {"ok": True, "enabled": request_body.enabled, "operator": True}

    @router.get("/api/rpg/sessions/{session_id}/model-calls", tags=["rpg-debug"],
                responses=documented(RpgModelCallTurnsResponse))
    def rpg_model_call_turns(session_id: str) -> dict[str, Any]:
        """The campaign's turns that have recorded calls, newest first, each call named by kind and outcome."""
        from app.apps.rpg.foundation.persistence.rpg_model_call_repository import in_unit_of_work

        turns = in_unit_of_work(lambda records, context: records.turns(context, session_id))
        _viewed(session_id, "", sum(len(turn["calls"]) for turn in turns))
        return {"ok": True, "session_id": session_id, "turns": turns}

    @router.get("/api/rpg/sessions/{session_id}/turns/{turn_id}/model-calls", tags=["rpg-debug"],
                responses=documented(RpgModelCallsResponse))
    def rpg_turn_model_calls(session_id: str, turn_id: str) -> dict[str, Any]:
        """Each model call of a turn, and of the jobs that followed it: its request, parts, reply and outcome."""
        from app.apps.rpg.foundation.persistence.rpg_model_call_repository import in_unit_of_work

        calls = in_unit_of_work(lambda records, context: records.calls(context, session_id, turn_id))
        _viewed(session_id, turn_id, len(calls))
        return {"ok": True, "session_id": session_id, "turn_id": turn_id, "calls": calls}


__all__ = ["register_rpg_model_call_routes"]

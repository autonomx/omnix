"""Clean RPG session launch and save-management gateway routes."""
from __future__ import annotations
from fastapi import APIRouter
from pydantic import JsonValue, RootModel

from app.config.env import env_str as _env_str

import asyncio
import json
import time
import uuid
from typing import Any, Literal

from fastapi import HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import ValidationError

from .rpg_campaign_lore_routes import register_rpg_campaign_lore_routes
from .rpg_narrative_delivery_routes import (
    register_rpg_narrative_delivery_routes,
)
from app.apps.rpg.edge.api.payloads.contest_view import with_contest
from app.apps.rpg.edge.api.payloads.player_view import player_session_view, with_player_session_view
from app.apps.rpg.edge.api.payloads.table_look import table_look
from app.apps.rpg.edge.api.turn_pipeline import character_of_turn, execute_foreground_rpg_turn
from app.apps.rpg.edge.local_dialogue_quality_fixtures import (
    dialogue_benchmark_case, provision_local_dialogue_fixture,
)
from app.apps.rpg.foundation import turn_stream
from app.apps.rpg.narration.narration_drafts import read_narration_draft
from app.apps.rpg.narration.presentation.turn_response import RpgTurnResponse
from app.apps.rpg.rules.ability_use import find
from app.apps.rpg.rules.contracts import settings_catalog as catalog
from app.apps.rpg.rules.player.growth_view import growth_view
from app.apps.rpg.session.ability_coverage import summarize_ability_coverage
from app.apps.rpg.session.around_you import around_you, lines_by_ids, overheard
from app.apps.rpg.session.chronicle_view import chronicle
from app.apps.rpg.session.jobs.game_master_job import fill_areas_at_launch
from app.apps.rpg.session.persistence.campaign_transfer import (
    CampaignTransferRefused, export_campaign, import_campaign,
)
from app.apps.rpg.session.turn.narration_timing import with_narrations
from app.apps.rpg.session.turn.rewind import MAX_SAVE_POINTS
from app.apps.rpg.session.turn.suggestions import offered_now
from app.apps.rpg.world.environment_narration import build_environment_narration_contract
from app.apps.rpg.world.environment_snapshot import place_snapshot as weather_snapshot
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.genesis.forge.pipeline_adapter import create_new_game_from_genesis_payload
from app.apps.rpg.session.loadout import RpgLoadoutActionRequest
from app.apps.rpg.session.new_game import (
    RpgNewGameRequest,
    RpgRenameSessionRequest,
    continue_rpg_session,
    create_new_game_session,
    delete_rpg_session,
    list_rpg_presets,
    rename_rpg_session,
    start_rpg_preset,
)
from app.apps.rpg.session.service import list_session_summaries, load_session

from pydantic import BaseModel as _TypedRequestBaseModel, ConfigDict as _TypedRequestConfigDict, Field
from typing import Any as _TypedRequestAny
from app.apps.rpg.session.service import SESSION_CAMPAIGN_SESSIONS
from app.apps.rpg.edge.api.web_contracts import (
    documented,
    RpgCampaignImportResponse,
    RpgLaunchResponse,
    RpgLoadoutActionResponse,
    RpgPresetListResponse,
    RpgSavePointsResponse,
    RpgSessionListResponse,
    RpgSessionMutationResponse,
    RpgTurnDraftResponse,
    RpgOverheardResponse,
    RpgChronicleResponse,
    RpgTalkLinesResponse,
)
from app.apps.rpg.edge.api.web_contracts_settings import RpgSettingsResponse
from app.apps.rpg.edge.api.route_contracts import (
    TURN_STREAM,
    RpgAbilityCoverageResponse,
    RpgCampaignPackage,
    RpgLocalDialogueFixtureResponse,
)
from app.apps.rpg.foundation.state.reads import is_hardcore

class _TypedRequestModel(_TypedRequestBaseModel):
    model_config = _TypedRequestConfigDict(extra="allow", populate_by_name=True)

class RpgNewGameRequestBody(RpgNewGameRequest):
    genesis: dict[str, Any] | None = None

class RpgJoinedChatter(_TypedRequestModel):
    id: int = Field(ge=1)
    lines: int = Field(ge=1, le=20)

class RpgUndertakingMove(_TypedRequestModel):
    move: str = Field(min_length=1, max_length=40)
    conversation_id: str | None = Field(default=None, max_length=200)
    speakers: list[str] | None = Field(default=None, max_length=2)
    # A move on an undertaking the hero knows of (undertakings.md, section 9): its card's id, and what it is made on.
    undertaking_id: str | None = Field(default=None, max_length=200)
    target: str | None = Field(default=None, max_length=200)
    step: str | None = Field(default=None, max_length=40)
    choice: str | None = Field(default=None, max_length=20)
    price: bool | None = None
    trouble_id: str | None = Field(default=None, max_length=200)  # coin toward a trouble (life-stories.md, 4)
    money: str | None = Field(default=None, max_length=60)

class RpgMatterMove(_TypedRequestModel):
    # A button of a deep quest in the log (deep-quests.md, section 4): the id the log gave it.
    matter_id: str = Field(min_length=1, max_length=400)

class RpgLifeStoryMove(_TypedRequestModel):
    # Whose story the player follows, or follows no longer (life-stories.md, section 4).
    move: Literal["follow", "stop"]
    npc_id: str = Field(min_length=1, max_length=200)

class RpgApplyTurnRequestBody(_TypedRequestModel):
    command: str | dict[str, Any] | None = None
    # A card the player clicked (evolution roadmap EV-9): the reading it carries, played with no model call.
    card: dict[str, Any] | None = None
    # A wish for the story the game master's panel offered, confirmed (EV-0): its kind and value.
    preference: dict[str, Any] | None = None
    # The campaign's settings the Settings panel changed (settings.md): each one's new value.
    settings: dict[str, str] | None = None
    # A direction for the game master from its panel, in the player's words (``text``), or one taken back
    # (``withdraw``: its id); game-master-directions.md.
    direction: dict[str, str] | None = None
    # A choice a story thread offers (main-story.md): ``{thread_id, choice}``, choice one of retry, let_go, begin and
    # decline.
    story: dict[str, str] | None = None
    # The person present the player picked to say a typed line to (their npc id); the line goes to them unless it
    # names someone else.
    addressee: str | None = Field(default=None, max_length=200)
    # An overheard conversation the line joins (ambient-talk.md, 6): its id; the addressee is one of its speakers.
    joining: str | None = Field(default=None, max_length=200)
    # Small talk the line joins (npc-chatter.md, 6): which conversation, and how many of its lines were shown.
    chatter: RpgJoinedChatter | None = None
    # A move about what the world's people are up to (undertakings.md, section 8): ``listen`` to a thread's two
    # (``conversation_id``) or to the two chatter showed lowering their voices (``speakers``).
    undertaking: RpgUndertakingMove | None = None
    # What the hero does about what they found out: an ending taken, a question let lie, a loose end looked into.
    matter: RpgMatterMove | None = None
    life_story: RpgLifeStoryMove | None = None
    # What waits on the player, let go of from the strip above the box (after-hollowmere-plan.md, 1a).
    set_aside: Literal["question", "acts"] | None = None
    player_input: str | dict[str, Any] | None = None
    text: str | dict[str, Any] | None = None
    message: str | dict[str, Any] | None = None

class RpgRewindRequestBody(_TypedRequestModel):
    save_point: str | None = Field(default=None, min_length=1, max_length=80)  # none: undo the last turn


class RpgSavePointRequestBody(_TypedRequestModel):
    name: str = Field(min_length=1, max_length=80)


class RpgResumeRequestBody(_TypedRequestModel):
    elapsed_seconds: int = Field(default=0, ge=0, le=31_536_000)


class RpgLocalDialogueFixtureRequestBody(_TypedRequestModel):
    case_id: _TypedRequestAny = None
    run_id: _TypedRequestAny = None
    session_id: _TypedRequestAny = None


_ROUTE_SENTINEL = "_omnix_rpg_session_routes_registered"
_GENESIS_CONTRACT_VERSION = "rpg_genesis_v2"
_LOCAL_DIALOGUE_FIXTURE_HEADER = "x-omnix-rpg-live-smoke"
DIRECTION_COMMAND = "A direction for the game master."  # a direction turn's line (the web sends the same)
# A move's line, whatever the client sent (undertakings.md, sections 8 and 9): the player's words stay out of the journal.
UNDERTAKING_COMMANDS = {
    "listen": "You listen closer.", "ask_in": "You ask to be let in on it.", "help": "You lend a hand with it.",
    "spoil": "You lend a hand with it.", "advise": "You give your advice on it.", "ask_about": "You ask about it.",
    "warn": "You give a warning.", "inform": "You go to the watch.", "turn": "You try to talk them out of it.",
    "answer_need": "You see to what they need.", "threaten": "You tell them what you know.",
    "leave": "You say you want no more of it.", "answer": "You give your account of it.",
    "be_there": "You mean to be there.", "act": "You go in with them.", "stop": "You step out to stop them.",
    "take_share": "You take your share.", "take_bag": "You take the whole of it.",
    "gift": "You give coin toward what they need.", "lend_for": "You lend coin for what they need.",
    "name_one": "You tell them whom to ask.", "carry": "You ask it for them.",
    "speak_for": "You speak to them on another's behalf.", "bring_together": "You name an hour for the two of them.",
    "take_side": "You take their side.", "pass_on": "You tell them what was said of them."}
UNDERTAKING_COMMAND = UNDERTAKING_COMMANDS["listen"]
# Likewise for what the hero does about a deep quest: by the first part of its id.
MATTER_COMMANDS = {"settle": "You settle it.", "lie": "You let it lie.", "follow": "You mean to look into it.",
                   "take": "You take what is offered."}
SET_ASIDE_COMMANDS = {"question": "Never mind that.", "acts": "Never mind the rest."}
LIFE_STORY_COMMANDS = {"follow": "You follow their story.", "stop": "You stop following their story."}
STREAM_APPEAR_SECONDS = 2.0  # how long a stream route waits for the turn to be taken


class _TruthyZero(int):
    """Preserve explicit seed=0 through legacy truthiness checks."""

    def __new__(cls) -> "_TruthyZero":
        return int.__new__(cls, 0)

    def __bool__(self) -> bool:
        return True


def _raise_for_error(
    payload: dict[str, Any],
    *,
    not_found_errors: set[str] | None = None,
) -> dict[str, Any]:
    if payload.get("ok") is not False:
        return payload
    error = str(payload.get("error") or "rpg_session_error")
    status_code = 404 if error in (not_found_errors or set()) else 400
    raise HTTPException(status_code=status_code, detail=payload)


def _payload_root(payload: dict[str, Any]) -> dict[str, Any]:
    request = payload.get("request")
    return request if isinstance(request, dict) else payload


def _has_genesis_contract(payload: dict[str, Any]) -> bool:
    root = _payload_root(payload)
    genesis = root.get("genesis")
    if isinstance(genesis, dict):
        return True
    return root.get("contract_version") == _GENESIS_CONTRACT_VERSION


def _preserve_seed_zero(request: RpgNewGameRequest) -> RpgNewGameRequest:
    if request.seed == 0 and not bool(request.seed):
        object.__setattr__(request, "seed", _TruthyZero())
    return request


def _create_new_game_from_payload(
    payload: dict[str, Any],
    legacy_request: RpgNewGameRequest | None = None,
) -> dict[str, Any]:
    try:
        if _has_genesis_contract(payload):  # the web client's (``withRpgGenesisContract``)
            created = create_new_game_from_genesis_payload(payload, sessions=SESSION_CAMPAIGN_SESSIONS)
        else:
            request = legacy_request or RpgNewGameRequest.model_validate(payload)
            created = create_new_game_session(_preserve_seed_zero(request))
        if isinstance(created, dict) and created.get("ok") is not False:
            fill_areas_at_launch(str(created.get("session_id") or ""))  # the start's areas, filled in ahead (EV-10)
        return created
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc


def _ability_coverage_payload(state: dict[str, Any]) -> dict[str, Any]:
    report = summarize_ability_coverage(state)
    return report.model_dump(exclude={"observations"})


def _environment_snapshot_from_state(
    state: dict[str, Any],
    simulation: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    # Campaigns launched from a published world before it had a live environment kept a fixed opening snapshot;
    # their `world.environment` still belongs to the new-game template (the Rusty Flagon Tavern), so keep it.
    legacy_snapshot = state.get("environment_snapshot")
    if (
        isinstance(state.get("published_world"), dict)
        and isinstance(legacy_snapshot, dict)
        and legacy_snapshot.get("schema_version") == "rpg_published_opening_environment_v1"
    ):
        return dict(legacy_snapshot)
    world_value = state.get("world")
    world = world_value if isinstance(world_value, dict) else {}
    scene_value = state.get("scene")
    scene = scene_value if isinstance(scene_value, dict) else {}
    context_value = scene.get("environment_context")
    context = context_value if isinstance(context_value, dict) else {}
    # The hero's place, read from its region's timeline (weather-and-seasons.md, 2.1): the weather the rules read.
    if isinstance(simulation, dict) and isinstance(_d(_sections.environment_of(simulation)).get("skies"), dict):
        return weather_snapshot(simulation, context)
    environment = world.get("environment")
    if isinstance(environment, dict) and isinstance(environment.get("skies"), dict):
        return weather_snapshot({"environment": environment}, context)
    return None


def _attach_environment_snapshot_to_session(
    session: dict[str, Any],
) -> dict[str, Any]:
    state = (
        raw_state if isinstance(raw_state := session.get("state"), dict) else None
    )
    if state is None:
        return session
    snapshot = _environment_snapshot_from_state(state, _sections.simulation_state_of(session))
    if snapshot is not None:
        state["environment_snapshot"] = snapshot
        state["environment_narration_contract"] = (
            build_environment_narration_contract(snapshot)
        )
    return session


def _loadout_as_turn(session_id: str, *, command: str, action: dict[str, Any], prefix: str, title: str,
                     kind: str) -> dict[str, Any]:
    """A loadout action as a structured-action turn through the turn pipeline (RQ-2.4), answered as the loadout
    answers: its event, and the campaign as the turn left it. What the rule refuses is a 409 with its words."""
    from app.apps.rpg.edge.api.turn_pipeline import submit_rpg_turn
    from app.apps.rpg.session.service import load_session

    payload = submit_rpg_turn(session_id=session_id, command=command, submission_id=f"{prefix}:{uuid.uuid4().hex}",
                              source="loadout", action={"turn_kind": "structured_action", **action})
    if payload.get("ok") is False:
        detail = {key: value for key, value in payload.items() if key != "status_code"}
        raise HTTPException(status_code=int(payload.get("status_code") or 400), detail=detail)
    outcome = raw_outcome if isinstance(raw_outcome := payload.get("outcome"), dict) else {}
    answer = raw_action_result if isinstance(raw_action_result := outcome.get("action_result"), dict) else {}
    saved = load_session(session_id)
    return {
        "ok": True,
        "session_id": session_id,
        "status": "ready",
        "event": {"title": title, "detail": str(answer.get("detail") or ""), "kind": kind},
        "session": (viewed := player_session_view(saved)),
        "game": viewed.get("state", {}),  # the projected sheet: a story's quests redacted
        **character_of_turn(payload),
    }


_PACK_VERBS = {"use": "use", "equip": "equip", "drop": "drop", "unequip": "take off",
               "hand": "hand over", "take_back": "take back"}  # a member's gear (party.md, 5)
# The growth tree's choice in the player's words, and the event's title (ability-trees.md).
_GROWTH_WORDS = {"skill": ("I put a point in {}.", "Rank up {}"), "ability": ("I learn {}.", "Learn {}"),
                 "attribute": ("I raise my {}.", "Raise {}"), "install": ("I have the {} installed.", "Install {}"),
                 "remove": ("I have the {} taken out.", "Remove {}"), "respec": ("I ask to be retrained.", "Respec"),
                 "learn": ("I ask to be taught {}.", "Be taught {}"),
                 "member": ("{}.", "{}")}  # a member's path pick, worded whole by the card (party.md, 5)


def _loadout_turn(session_id: str, request: Any) -> dict[str, Any]:
    """The play screen's loadout action as its turn: a pack action (the item rule's), an ability used (the ability
    rule's, in a fight or not), the hero's growth (points spent, an augment, a respec), or a hotbar slot set or cleared."""
    action = request.action
    if action in _PACK_VERBS:
        if not request.item_name:
            raise HTTPException(status_code=422, detail={"ok": False, "error": "item_name_required"})
        return _loadout_as_turn(
            session_id, command=f"I {_PACK_VERBS[action]} the {request.item_name}.", prefix="loadout",
            action={"type": "loadout", "action": action, "item_name": request.item_name,
                    **({"target": str(request.target)} if request.target and action in {"hand", "take_back"} else {})},
            title=f"{action.title()} {request.item_name}", kind="inventory")
    ability = str(request.ability_id or request.ability_name or "")
    if action in {"use_ability", "hotbar"}:
        ability = ability or str(request.hotbar_slot if request.hotbar_slot is not None else "")
        name = str(request.ability_name or "")
        if not name:  # a slot is sent by its number: "I use 4." stood in the journal for Talk to the Moth

            name = str((find(_session_or_404(session_id), ability) or {}).get("name") or ability)
        return _loadout_as_turn(
            session_id, command=f"I use {name}.", prefix="ability",
            action={"type": "ability", "ability": ability, "target": str(request.target or "")},
            title=f"Use {name}", kind="ability")
    if action == "let_go":  # of the ability the hero holds (edge-reactions-and-sustain.md, 4.4): no turn, no time
        name = str(request.ability_name or ability)
        return _loadout_as_turn(session_id, command=f"I let go of {name}.", prefix="let-go",
                                action={"type": "let_go", "ability": ability}, title=f"Let go of {name}", kind="ability")
    name = str(request.ability_name or ability)
    if action in {"unlock_ability", "grow"}:  # the growth tree (ability-trees.md): points spent, or a service
        choice = str(request.choice or "") if action == "grow" else f"ability:{ability}"
        if not choice:
            raise HTTPException(status_code=422, detail={"ok": False, "error": "choice_required"})
        said, titled = _GROWTH_WORDS.get(choice.partition(":")[0], ("I grow {}.", "Grow {}"))
        label = str(request.ability_name or choice.partition(":")[2].replace("_", " ")).strip()
        return _loadout_as_turn(
            session_id, command=said.format(label), prefix="grow", action={"type": "grow", "choice": choice},
            title=titled.format(label).strip(), kind="ability_progression")
    slot = str(request.hotbar_slot if request.hotbar_slot is not None else "")
    cleared = action == "remove_hotbar"
    if not cleared and not ability:
        raise HTTPException(status_code=422, detail={"ok": False, "error": "ability_required",
                                                     "message": "Name the ability to put on the hotbar."})
    return _loadout_as_turn(
        session_id, command=f"Hotbar slot {slot}: {'empty' if cleared else name}.", prefix="hotbar",
        action={"type": "hotbar", "slot": slot, "ability": "" if cleared else ability},
        title=f"Hotbar slot {slot}", kind="ability_progression")


def _session_or_404(session_id: str) -> dict[str, Any]:
    from app.apps.rpg.session.service import load_session

    session = load_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
    return session


def _save_points(session_id: str) -> list[dict[str, Any]]:
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    _session_or_404(session_id)
    with unit_of_work() as work:
        points = work.rpg.save_points(current_tenant(), session_id)
        work.rollback()
    return points


def _create_save_point(session_id: str, name: str) -> dict[str, Any]:
    """A save point (rewind.md): at most 20 a campaign, none in hardcore."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    session = _session_or_404(session_id)
    if is_hardcore(session.get("simulation_state") or {}):
        raise HTTPException(status_code=409, detail={"ok": False, "error": "save_points_hardcore",
                                                     "message": "There is no going back in a hardcore campaign."})
    points = _save_points(session_id)
    if len(points) >= MAX_SAVE_POINTS and name not in {point["name"] for point in points}:
        raise HTTPException(status_code=409, detail={"ok": False, "error": "save_points_full",
                                                     "message": f"A campaign keeps at most {MAX_SAVE_POINTS} save points."})
    with unit_of_work() as work:
        point = work.rpg.put_save_point(current_tenant(), campaign_id=session_id, name=name)
        work.commit()
    return {"ok": True, "session_id": session_id, "save_point": point, "save_points": _save_points(session_id)}


def _with_environment_snapshot(
    payload: dict[str, Any],
) -> dict[str, Any]:
    session = (
        raw_session if isinstance(raw_session := payload.get("session"), dict) else None
    )
    state = (
        session.get("state")
        if session and isinstance(session.get("state"), dict)
        else None
    )
    if state is None and isinstance(payload.get("game"), dict):
        state = payload["game"]
    if state is None:
        return payload
    snapshot = _environment_snapshot_from_state(
        state, _sections.simulation_state_of(session) if session else None
    )
    if snapshot is None:
        return payload
    contract = build_environment_narration_contract(snapshot)
    state["environment_snapshot"] = snapshot
    state["environment_narration_contract"] = contract
    payload["environment_snapshot"] = snapshot
    payload["environment_narration_contract"] = contract
    payload["game"] = state
    return payload


def _with_ability_coverage(
    payload: dict[str, Any],
) -> dict[str, Any]:
    session = (
        raw_session if isinstance(raw_session := payload.get("session"), dict) else None
    )
    if not session:
        return payload
    state = (
        raw_state if isinstance(raw_state := session.get("state"), dict) else None
    )
    if not state:
        return payload
    coverage = _ability_coverage_payload(state)
    mechanics = (
        raw_mechanics if isinstance(raw_mechanics := state.get("mechanics"), dict) else {}
    )
    mechanics["ability_coverage_latest"] = coverage
    state["mechanics"] = mechanics
    payload["ability_coverage"] = coverage
    payload["game"] = state
    return payload


def _with_growth_view(payload: dict[str, Any]) -> dict[str, Any]:
    """The tree view's model (ability-trees.md, Q-45): every node owned, buyable or locked with its needs, as the
    rules decide them; read from the whole campaign, before the player's view trims it."""
    session = payload.get("session")
    if isinstance(session, dict):
        payload["growth"] = growth_view(session)
    return payload


def _with_rpg_response_surface(
    payload: dict[str, Any],
) -> dict[str, Any]:
    # The campaign leaves the server as its player may see it (no world secrets, no private canon).
    return with_player_session_view(_with_growth_view(_with_ability_coverage(
        _with_environment_snapshot(payload)
    )))


def _foreground_turn_command(payload: Any) -> str:
    if isinstance(payload, dict):
        value = (
            payload.get("command")
            or payload.get("player_input")
            or payload.get("text")
            or payload.get("message")
        )
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise HTTPException(
        status_code=400,
        detail={"ok": False, "error": "missing_command"},
    )


def _require_local_dialogue_fixture_request(request: Request) -> None:
    client_host = str(request.client.host if request.client else "").strip().casefold()
    loopback_hosts = {"127.0.0.1", "::1", "localhost", "testclient"}
    if client_host not in loopback_hosts:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    if str(_env_str("CI") or "").strip().casefold() in {"1", "true", "yes", "on"}:
        raise HTTPException(status_code=404, detail={"error": "not_found"})
    if request.headers.get(_LOCAL_DIALOGUE_FIXTURE_HEADER) != "1":
        raise HTTPException(
            status_code=403,
            detail={"ok": False, "error": "local_dialogue_fixture_opt_in_required"},
        )


class RpgCampaignImportBody(RootModel[dict[str, JsonValue]]):
    """A campaign's save package, as ``/export`` wrote it; ``import_campaign`` checks what it holds."""


def register_rpg_session_routes(router: APIRouter, state) -> None:
    """Attach the typed RPG session API once."""
    if getattr(state, _ROUTE_SENTINEL, False):
        return
    setattr(state, _ROUTE_SENTINEL, True)
    register_rpg_campaign_lore_routes(router, state)
    register_rpg_narrative_delivery_routes(router, state)

    @router.get("/api/rpg/presets", tags=["rpg-session"], responses=documented(RpgPresetListResponse))
    def rpg_presets() -> dict[str, Any]:
        return list_rpg_presets()

    @router.post("/api/rpg/presets/{preset_id}/start", tags=["rpg-session"], responses=documented(RpgLaunchResponse))
    def rpg_start_preset(preset_id: str) -> dict[str, Any]:
        return _with_rpg_response_surface(
            _raise_for_error(
                start_rpg_preset(preset_id),
                not_found_errors={"unknown_rpg_preset"},
            )
        )

    @router.get("/api/rpg/sessions", tags=["rpg-session"], responses=documented(RpgSessionListResponse))
    def rpg_sessions(
        limit: int = Query(default=100, ge=1, le=500),
    ) -> dict[str, Any]:
        sessions = [
            _attach_environment_snapshot_to_session(session)
            for session in (list_session_summaries(limit=limit) or [])
        ]
        return {"ok": True, "sessions": sessions}

    @router.get("/api/rpg/sessions/{session_id}", tags=["rpg-session"], responses=documented(RpgLaunchResponse))
    def rpg_read_session(session_id: str) -> dict[str, Any]:
        session = load_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404,
                detail={
                    "ok": False,
                    "error": "session_not_found",
                    "session_id": session_id,
                },
            )

        session = dict(with_narrations(session))  # turns narrated after their commit read theirs from the table

        return _with_rpg_response_surface(
            {
                "ok": True,
                "session_id": session_id,
                "session": session,
                "game": session.get("state", {}),
                "around_you": with_contest(around_you(session_id, session), session),  # ambient-talk.md, 5
                "suggestions": offered_now(session),  # until a turn's own come: they live only in the open page
                "table": table_look(session),  # what the play screen dresses itself by (play-screen-look.md, 6.4)
            }
        )

    @router.get(
        "/api/rpg/sessions/{session_id}/ability-coverage",
        tags=["rpg-session"],
        responses=documented(RpgAbilityCoverageResponse),
    )
    def rpg_ability_coverage(session_id: str) -> dict[str, Any]:
        session = load_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404,
                detail={
                    "ok": False,
                    "error": "session_not_found",
                    "session_id": session_id,
                },
            )
        state = (
            raw_state if isinstance(raw_state := session.get("state"), dict) else {}
        )
        return {
            "ok": True,
            "session_id": session_id,
            "ability_coverage": _ability_coverage_payload(state),
        }

    @router.post("/api/rpg/new-game", tags=["rpg-session"], responses=documented(RpgLaunchResponse))
    async def rpg_new_game(
        http_request: Request, request_body: RpgNewGameRequestBody,
    ) -> dict[str, Any]:
        raw_payload = request_body.model_dump(exclude_unset=True, by_alias=True)
        request = RpgNewGameRequest.model_validate(raw_payload)
        return await asyncio.to_thread(
            lambda: _with_rpg_response_surface(
                _create_new_game_from_payload(raw_payload, request)
            )
        )

    @router.post(
        "/api/rpg/sessions/{session_id}/continue",
        tags=["rpg-session"],
        responses=documented(RpgLaunchResponse),
    )
    def rpg_continue_session(session_id: str) -> dict[str, Any]:
        return _with_rpg_response_surface(
            _raise_for_error(
                continue_rpg_session(session_id),
                not_found_errors={"session_not_found"},
            )
        )

    @router.post(
        "/api/rpg/sessions/{session_id}/turn",
        tags=["rpg-session"],
        responses={200: {"model": RpgTurnResponse, "description": "The turn's rpg_turn_response_v2 contract."}},
    )
    async def rpg_apply_turn(
        session_id: str,
        http_request: Request, request_body: RpgApplyTurnRequestBody,
    ) -> Any:
        raw_payload = request_body.model_dump(exclude_unset=True, by_alias=True)
        card = raw_payload.pop("card", None)
        preference = raw_payload.pop("preference", None)
        settings = raw_payload.pop("settings", None)
        direction = raw_payload.pop("direction", None)
        story = raw_payload.pop("story", None)
        addressee = str(raw_payload.pop("addressee", None) or "").strip()
        joining = str(raw_payload.pop("joining", None) or "").strip()
        chatter = raw_payload.pop("chatter", None)
        undertaking = raw_payload.pop("undertaking", None)
        matter = raw_payload.pop("matter", None)
        life_story = raw_payload.pop("life_story", None)
        aside = str(raw_payload.pop("set_aside", None) or "")
        command = _foreground_turn_command(raw_payload)
        if isinstance(preference, dict) and preference:
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=command, request=http_request,
                action={"turn_kind": "structured_action", "type": "preference",
                        "kind": str(preference.get("kind") or ""), "value": str(preference.get("value") or "")})
        if isinstance(direction, dict) and direction:
            # A fixed line, whatever the client sent: the player's words stay out of the journal and later prompts.
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=DIRECTION_COMMAND, request=http_request,
                action={"turn_kind": "structured_action", "type": "direction",
                        "text": str(direction.get("text") or "")[:400], "withdraw": str(direction.get("withdraw") or "")[:80]})
        if isinstance(settings, dict) and settings:
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=command, request=http_request,
                action={"turn_kind": "structured_action", "type": "settings", "settings": dict(settings)})
        if isinstance(story, dict) and story:
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=command, request=http_request,
                action={"turn_kind": "structured_action", "type": "story_arc",
                        "thread_id": str(story.get("thread_id") or "")[:120], "choice": str(story.get("choice") or "")[:20]})
        if isinstance(undertaking, dict) and undertaking:
            move = str(undertaking.get("move") or "")[:40]
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=UNDERTAKING_COMMANDS.get(move, UNDERTAKING_COMMAND),
                request=http_request,
                action={"turn_kind": "structured_action", "type": "undertaking", "move": move,
                        "conversation_id": str(undertaking.get("conversation_id") or "")[:200],
                        "speakers": [str(npc)[:200] for npc in list(undertaking.get("speakers") or [])[:2]],
                        "undertaking_id": str(undertaking.get("undertaking_id") or "")[:200],
                        "target": str(undertaking.get("target") or "")[:200],
                        "step": str(undertaking.get("step") or "")[:40],
                        "choice": str(undertaking.get("choice") or "")[:20],
                        "trouble_id": str(undertaking.get("trouble_id") or "")[:200],
                        "money": str(undertaking.get("money") or "")[:60],
                        "price": undertaking.get("price") is True})
        if isinstance(matter, dict) and matter:
            matter_id = str(matter.get("matter_id") or "")[:400]
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=MATTER_COMMANDS.get(matter_id.partition("|")[0], MATTER_COMMANDS["settle"]),
                request=http_request,
                action={"turn_kind": "structured_action", "type": "matter", "matter_id": matter_id})
        if aside in SET_ASIDE_COMMANDS:
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=SET_ASIDE_COMMANDS[aside], request=http_request,
                action={"turn_kind": "structured_action", "type": "set_aside", "what": aside})
        if isinstance(life_story, dict) and life_story:
            move = str(life_story.get("move") or "")
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=LIFE_STORY_COMMANDS.get(move, ""), request=http_request,
                action={"turn_kind": "structured_action", "type": "life_story", "move": move,
                        "npc_id": str(life_story.get("npc_id") or "")[:200]})
        if isinstance(card, dict) and card:
            return await execute_foreground_rpg_turn(
                session_id=session_id, command=command, request=http_request,
                action={"turn_kind": "structured_action", "type": "card", "card": card})
        return await execute_foreground_rpg_turn(
            session_id=session_id,
            command=command,
            request=http_request,
            action=({"turn_kind": "player_text", "chatter": {"id": int(chatter["id"]), "shown": int(chatter["lines"])}}
                    if isinstance(chatter, dict) and chatter else
                    {"turn_kind": "player_text", "addressee": addressee, **({"joining": joining} if joining else {})}
                    if addressee else None),
        )

    @router.post(
        "/api/rpg/sessions/{session_id}/resume",
        tags=["rpg-session"],
        responses={200: {"model": RpgTurnResponse, "description": "The world_tick turn's rpg_turn_response_v2 contract."}},
    )
    async def rpg_resume_session(
        session_id: str,
        http_request: Request, request_body: RpgResumeRequestBody,
    ) -> Any:
        """The player returns after time away: the world moves on, as a world_tick turn with a recap (RQ-2.7)."""
        return await execute_foreground_rpg_turn(
            session_id=session_id,
            command="",
            request=http_request,
            action={"turn_kind": "world_tick", "elapsed_seconds": request_body.elapsed_seconds},
        )

    @router.post(
        "/api/rpg/sessions/{session_id}/rewind",
        tags=["rpg-session"],
        responses={200: {"model": RpgTurnResponse, "description": "The rewind turn's rpg_turn_response_v2 contract."}},
    )
    async def rpg_rewind_session(
        session_id: str,
        http_request: Request, request_body: RpgRewindRequestBody,
    ) -> Any:
        """Undo the last turn, or return to a save point, as a new revision (rewind.md)."""
        name = (request_body.save_point or "").strip()
        return await execute_foreground_rpg_turn(
            session_id=session_id,
            command=f"I return to {name}." if name else "I undo my last turn.",
            request=http_request,
            action={"turn_kind": "structured_action", "type": "rewind", "save_point": name},
        )

    @router.get("/api/rpg/sessions/{session_id}/settings", tags=["rpg-session"],
                responses=documented(RpgSettingsResponse))
    def rpg_campaign_settings(session_id: str) -> dict[str, Any]:
        """The campaign's settings, by group, with each one's options (settings.md); changing them is a turn."""
        from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

        document = load_session_from_postgres(session_id)
        if document is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "session_not_found"})
        simulation = _sections.simulation_state_of(document)
        return {"ok": True, "session_id": session_id, **catalog(simulation if isinstance(simulation, dict) else {})}

    @router.get("/api/rpg/sessions/{session_id}/save-points", tags=["rpg-session"],
                responses=documented(RpgSavePointsResponse))
    def rpg_list_save_points(session_id: str) -> dict[str, Any]:
        return {"ok": True, "session_id": session_id, "save_points": _save_points(session_id)}

    @router.post("/api/rpg/sessions/{session_id}/save-points", tags=["rpg-session"],
                 responses=documented(RpgSavePointsResponse))
    def rpg_create_save_point(session_id: str, request_body: RpgSavePointRequestBody) -> dict[str, Any]:
        """Name this moment a save point: the campaign's current state, pinned (no turn, no change to the game)."""
        return _create_save_point(session_id, request_body.name.strip())

    @router.delete("/api/rpg/sessions/{session_id}/save-points/{name}", tags=["rpg-session"],
                   responses=documented(RpgSavePointsResponse))
    def rpg_delete_save_point(session_id: str, name: str) -> dict[str, Any]:
        from app.persistence.unit_of_work import unit_of_work
        from app.runtime.tenant_context import current_tenant

        _session_or_404(session_id)
        with unit_of_work() as work:
            deleted = work.rpg.delete_save_point(current_tenant(), campaign_id=session_id, name=name)
            work.commit()
        if not deleted:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "save_point_not_found"})
        return {"ok": True, "session_id": session_id, "save_points": _save_points(session_id)}

    @router.get(
        "/api/rpg/sessions/{session_id}/turn-draft",
        tags=["rpg-session"],
        responses=documented(RpgTurnDraftResponse),
    )
    def rpg_turn_draft(session_id: str, submission_id: str = Query(min_length=1, max_length=200)) -> dict[str, Any]:
        """The narration so far of the caller's own turn in progress, named by its submission id."""
        return read_narration_draft(session_id, submission_id)

    @router.get(
        "/api/rpg/sessions/{session_id}/talk-lines",
        tags=["rpg-session"],
        responses=documented(RpgTalkLinesResponse),
    )
    def rpg_talk_lines(session_id: str, ids: str = Query(default="", max_length=4000)) -> dict[str, Any]:
        """Overheard conversations' lines by id (comma-separated), each with its state; only those the campaign's
        document lists (ambient-talk.md, 5). With no ids, the "Around you" strip itself, which the rail re-reads
        after each turn and while a thread is pending."""
        session = _session_or_404(session_id)
        if not ids.strip():
            return {"ok": True, "lines": {}, "around_you": with_contest(around_you(session_id, session), session)}
        return {"ok": True, "lines": lines_by_ids(session_id, session, ids.split(","))}

    @router.get(
        "/api/rpg/sessions/{session_id}/overheard",
        tags=["rpg-session"],
        responses=documented(RpgOverheardResponse),
    )
    def rpg_overheard(session_id: str) -> dict[str, Any]:
        """The journal's *Overheard*: what the hero overheard, newest first, with lines where written."""
        return {"ok": True, "overheard": overheard(session_id, _session_or_404(session_id))}

    @router.get(
        "/api/rpg/sessions/{session_id}/chronicle",
        tags=["rpg-session"],
        responses=documented(RpgChronicleResponse),
    )
    def rpg_chronicle(session_id: str) -> dict[str, Any]:
        """The journal's *Chronicle* (living-world.md, section 5): the events the hero knows, by season."""
        return {"ok": True, **chronicle(session_id, _session_or_404(session_id))}

    @router.get(
        "/api/rpg/sessions/{session_id}/submissions/{submission_id}/stream",
        tags=["rpg-session"],
        include_in_schema=False,
        responses=TURN_STREAM,
    )
    def rpg_turn_stream(session_id: str, submission_id: str, request: Request,
                        after: int | None = Query(default=None, ge=-1)) -> StreamingResponse:
        """The caller's own turn as it happens (RQ-6.2, roadmap §4.7): ``accepted``, ``days.passing``, ``committed``,
        ``outcome``, ``narration.delta``, ``narration.final`` or ``error``; ``Last-Event-ID`` (or ``after``) resumes."""
        header = str(request.headers.get("last-event-id") or "").strip()
        try:
            cursor = int(header) if header else int(after if after is not None else -1)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"ok": False, "error": "invalid_turn_stream_cursor"}) from exc
        key = turn_stream.stream_key(session_id, submission_id)
        if key is None:
            raise HTTPException(status_code=404, detail={"ok": False, "error": "turn_stream_not_found"})

        def frames():
            deadline = time.monotonic() + STREAM_APPEAR_SECONDS
            while not turn_stream.has_stream(key) and time.monotonic() < deadline:
                time.sleep(0.05)
            if not turn_stream.has_stream(key):
                # Another process took the turn, or its stream has expired: the campaign holds what happened.
                yield "event: error\ndata: " + json.dumps({"error": "turn_stream_not_found"}) + "\n\n"
                return
            for index, name, data in turn_stream.events(key, cursor):
                yield f"id: {index}\nevent: {name}\ndata: {json.dumps(data, ensure_ascii=False, separators=(',', ':'))}\n\n"

        return StreamingResponse(frames(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @router.post(
        "/api/rpg/local-qualification/dialogue-fixture",
        tags=["rpg-session"],
        responses=documented(RpgLocalDialogueFixtureResponse),
    )
    async def rpg_local_dialogue_fixture(http_request: Request, request_body: RpgLocalDialogueFixtureRequestBody) -> dict[str, Any]:
        _require_local_dialogue_fixture_request(http_request)
        payload = request_body.model_dump(exclude_unset=True, by_alias=True)

        try:
            case = dialogue_benchmark_case(str(payload.get("case_id") or ""))
            return await asyncio.to_thread(
                lambda: provision_local_dialogue_fixture(
                    case=case,
                    run_id=str(payload.get("run_id") or ""),
                    session_id=str(payload.get("session_id") or "").strip() or None,
                )
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail={"ok": False, "error": str(exc)},
            ) from exc

    @router.post(
        "/api/rpg/sessions/{session_id}/rename",
        tags=["rpg-session"],
        responses=documented(RpgSessionMutationResponse),
    )
    def rpg_rename_session(
        session_id: str,
        request: RpgRenameSessionRequest,
    ) -> dict[str, Any]:
        name = request.name.strip()
        if not name:
            raise HTTPException(
                status_code=400,
                detail={
                    "ok": False,
                    "error": "missing_session_name",
                    "session_id": session_id,
                },
            )
        return _raise_for_error(
            rename_rpg_session(session_id, name),
            not_found_errors={"session_not_found"},
        )

    @router.post(
        "/api/rpg/sessions/{session_id}/delete",
        tags=["rpg-session"],
        responses=documented(RpgSessionMutationResponse),
    )
    def rpg_delete_session(session_id: str) -> dict[str, Any]:
        return _raise_for_error(
            delete_rpg_session(session_id),
            not_found_errors={"session_not_found"},
        )

    @router.get(
        "/api/rpg/sessions/{session_id}/export",
        tags=["rpg-session"],
        responses=documented(RpgCampaignPackage),
    )
    def rpg_export_session(session_id: str) -> JSONResponse:
        try:
            package = export_campaign(session_id)
        except KeyError as exc:
            raise HTTPException(
                status_code=404, detail={"ok": False, "error": "session_not_found", "session_id": session_id},
            ) from exc
        title = str(dict(dict(package.get("campaign") or {}).get("document") or {}).get("manifest", {}).get("title")
                    or session_id)
        filename = "".join(ch if ch.isalnum() or ch in " -_" else "_" for ch in title).strip() or "campaign"
        return JSONResponse(package, headers={
            "Content-Disposition": f'attachment; filename="{filename}.omnix-campaign.json"',
        })

    @router.post(
        "/api/rpg/sessions/import",
        tags=["rpg-session"],
        responses=documented(RpgCampaignImportResponse),
    )
    def rpg_import_session(package: RpgCampaignImportBody) -> dict[str, Any]:
        try:
            return import_campaign(package.root)
        except CampaignTransferRefused as exc:
            code, _, subject = str(exc).partition(":")
            message = {
                "rpg_campaign_already_in_library": "This campaign is already in your library.",
                "rpg_campaign_world_not_installed": "Its world is not installed here: import the world first.",
                "rpg_campaign_world_not_adopted": "Its world was made elsewhere: adopt it in the world library first.",
                "rpg_campaign_package_without_campaign": "This file holds no campaign.",
            }.get(code, "This campaign could not be imported.")
            raise HTTPException(
                status_code=409, detail={"ok": False, "error": code, "subject": subject, "message": message},
            ) from exc
        except ValueError as exc:  # not a save package this Omnix reads
            raise HTTPException(status_code=422, detail={
                "ok": False, "error": "rpg_campaign_package_invalid", "message": "This file is not an Omnix campaign.",
            }) from exc

    @router.post(
        "/api/rpg/sessions/{session_id}/loadout-action",
        tags=["rpg-session"],
        responses=documented(RpgLoadoutActionResponse),
    )
    def rpg_loadout_action(
        session_id: str,
        request: RpgLoadoutActionRequest,
    ) -> dict[str, Any]:
        return _with_environment_snapshot(_loadout_turn(session_id, request))

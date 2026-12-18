"""A world's designed voices (docs/rpg/design/designed-voices.md; roadmap §7 Q-153..Q-160).

A person of the world, or its narrator, is given a voice of their own: the chat model describes how they sound from
their public canon (never a secret; world text is data in the prompt), and Voice Studio's design engine makes the
voice once, which is listed as castable and kept for the world (``omnix_rpg_world_voices``, migration 0222). Every
campaign of the world then hears that person in it (``voice_cast.cast_for``), unless its player chose a voice by hand
(Q-158). It is presentation, outside the campaign document: no turn and no replay reads it.

Asked for by a button (one speaker or everyone the campaign's Voices panel lists, Q-154, Q-159) or, when the world's
automatic setting is on (the default), for each speaker once they are met (``queue_automatic``, after a turn
commits). Two jobs do the work with the voice platform's steps (``designed_voices``): ``rpg.world_voices.describe``
(the World Forge route's model, up to ten speakers a call) and ``rpg.world_voices.design`` (the design engine, a few
voices a job, so the engine is swapped in once per batch; the job waits for the swap like Voice Studio's own). Only
the install's own people (``voice:clone``) may ask: the voices go into the install's library.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from app.apps.rpg.foundation.model_records import model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

_LOGGER = logging.getLogger(__name__)

DESCRIBE_JOB = "rpg.world_voices.describe"
DESIGN_JOB = "rpg.world_voices.design"
NARRATOR = "narrator"

Writer = Callable[[list[dict[str, Any]], Mapping[str, Any], str], Mapping[str, Any]]


def world_of(document: Mapping[str, Any]) -> str:
    from app.apps.rpg.foundation.state.sections import WorldSection

    return WorldSection.from_document(document).world_id


def may_design(context: Any) -> bool:
    """Only the install's own people make voices: they go into the install's library (like a clone). In a job, the
    workspace's own person decides (``may_design_voices``)."""
    from app.platform.voice.contracts import may_design_voices

    return may_design_voices(context)


def _tenant() -> Any:
    from app.security.tenant_context import current_tenant

    return current_tenant()


def _work(database: Any | None = None) -> Any:
    from app.persistence.unit_of_work import unit_of_work

    return unit_of_work(database)


def _stores(database: Any | None = None) -> Callable[[], Any]:
    """The world voice store in a unit of work that commits when it closes (for the platform's steps)."""
    @contextmanager
    def opened() -> Iterator[Any]:
        with _work(database) as work:
            yield work.rpg_world_voices
            work.commit()

    return opened


# -- asking -------------------------------------------------------------------------------------------------------

def ask(work: Any, context: Any, session_id: str, document: Mapping[str, Any],
        speaker_ids: list[str] | None, *, directions: str | None = None) -> list[str]:
    """A button: queue voices for ``speaker_ids`` (None: everyone the campaign's Voices panel lists), each made
    afresh if it has one, and drop this campaign's own choices for them, so the new voices are heard here once ready.
    ``directions`` (one voice made again, Q-161) are kept with it; None keeps those it has. Returns those queued; the
    caller reads ``asked_at``, commits, then ``enqueue_describe``."""
    from app.apps.rpg.session.voice_cast import speakers

    world_id = world_of(document)
    people = {row["speaker_id"]: row for row in speakers(document)}
    wanted = [people[speaker] for speaker in (speaker_ids if speaker_ids is not None else list(people))
              if speaker in people]
    if not world_id or not wanted:
        return []
    queued = work.rpg_world_voices.ask(context, world_id, [(row["speaker_id"], row["name"]) for row in wanted],
                                       source_id=session_id, again=True, directions=directions)
    work.rpg_voice_cast.forget_choices(context, session_id, [row["speaker_id"] for row in wanted])
    return queued


def wanting(document: Mapping[str, Any], rows: Mapping[str, Mapping[str, Any]]) -> list[dict[str, str]]:
    """The speakers met in the campaign with no voice of the world's asked for yet, or whose last try failed."""
    from app.apps.rpg.session.voice_cast import speakers

    return [row for row in speakers(document)
            if row["speaker_id"] not in rows or _s(_d(rows.get(row["speaker_id"])).get("status")) == "failed"]


def queue_automatic(session_id: str, document: Mapping[str, Any], *, database: Any | None = None,
                    context: Any = None) -> list[str]:
    """Automatic mode (Q-159): the speakers met who have no voice of the world's are queued, when the world's setting
    is on and the player may make voices. After a turn commits, and when the setting is switched on; never fails."""
    world_id = world_of(document)
    context = context if context is not None else _tenant()
    if not world_id or not may_design(context):
        return []
    try:
        with _work(database) as work:
            if not work.rpg_world_voices.automatic(context, world_id):
                work.rollback()
                return []
            missing = wanting(document, work.rpg_world_voices.voices(context, world_id))
            queued = work.rpg_world_voices.ask(context, world_id, [(row["speaker_id"], row["name"]) for row in missing],
                                               source_id=session_id, again=False) if missing else []
            key = work.rpg_world_voices.asked_at(context, world_id) if queued else ""
            work.commit()
        if queued:
            enqueue_describe(world_id, key)
        return queued
    except Exception:
        _LOGGER.warning("rpg_world_voices_queue_failed session=%s", session_id, exc_info=True)
        return []


def enqueue_describe(world_id: str, key: str, *, job_store: Any = None) -> None:
    _enqueue(DESCRIBE_JOB, world_id, key, job_store)


def enqueue_design(world_id: str, key: str, *, job_store: Any = None) -> None:
    _enqueue(DESIGN_JOB, world_id, key, job_store)


def _enqueue(job_type: str, world_id: str, key: str, job_store: Any) -> None:
    """A job for the world, once per ``key``: the time the rows were asked for (``asked_at``), or the job that found
    more waiting than it took. Each job takes every row waiting for its step, up to its batch."""
    from app.jobs.models import CreateJobRequest, ResourceClass
    from app.jobs.store import default_job_store

    store = job_store if job_store is not None else default_job_store()
    store.create_job_once(
        CreateJobRequest(module="rpg", type=job_type, priority=4, input_ref={"world_id": world_id},
                         resource_class=ResourceClass.GPU_TTS if job_type == DESIGN_JOB else ResourceClass.GPU_LLM,
                         input_payload={"world_id": world_id}),
        idempotency_key=f"{job_type}:{world_id}:{key}"[:300],
    )


# -- describing ---------------------------------------------------------------------------------------------------

def _character(row: Mapping[str, Any], document: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """What the model is told of a speaker: their public canon and how they come across (no secret). None when the
    campaign no longer knows them."""
    if row["speaker_id"] == NARRATOR:
        return {"key": NARRATOR, "kind": "narrator", "name": "The narrator"}
    if document is None:
        return None
    from app.apps.rpg.genesis.worlds.person_profile_authoring import person_digest
    from app.apps.rpg.rules.contracts import for_the_model, secrets_held
    from app.apps.rpg.rules.dialogue.profiles import authored_profile

    simulation = _d(_sections.simulation_state_of(document))
    speaker = row["speaker_id"]
    person = _d(person_digest(simulation, speaker).get("person"))
    if not person.get("name"):
        return None
    world = _d(_sections.world_model_of(simulation))
    secrets = [*secrets_held(world.get("npcs")),
               *(_s(entry) for entry in _l(_d(_d(world.get("npcs")).get(speaker)).get("secrets")) if _s(entry))]
    profile = authored_profile(simulation, speaker) or _d(_d(_sections.npc_profiles_of(simulation)).get(speaker))
    shown = {key: _s(profile.get(key))[:400] for key in ("bio", "manner") if _s(profile.get(key))}
    temperament = {key: value for key, value in _d(profile.get("temperament")).items() if isinstance(value, int)}
    extra = for_the_model({**shown, **({"temperament": temperament} if temperament else {})}, secrets)
    return {"key": speaker, "kind": "person", **person, **_d(extra)}


@model_call("voice_descriptions")
def model_writer(characters: list[dict[str, Any]], setting: Mapping[str, Any], refused_because: str) -> Mapping[str, Any]:
    """The World Forge route's model describes the voices (as it writes people's profiles, Q-28)."""
    from app.apps.rpg.genesis.worlds.generation_routing import WorldForgeRouteUnavailableError, resolve_world_forge_route
    from app.platform.voice.contracts import DesignedVoicesUnavailable, describe_voices_with_model
    from app.apps.rpg.foundation.provider_access import provider_for

    try:
        route = resolve_world_forge_route()
    except WorldForgeRouteUnavailableError as exc:
        raise DesignedVoicesUnavailable(f"no model to describe voices: {exc}") from exc
    provider = provider_for(route.provider, counted=False) if not route.is_deterministic else None
    if provider is None:
        raise DesignedVoicesUnavailable(f"no model to describe voices: {route.provider}")
    return describe_voices_with_model(provider, route.provider, route.model, characters, setting, refused_because)


def describe(world_id: str, claim: str, *, writer: Writer | None = None, database: Any | None = None,
             load: Callable[[str], Mapping[str, Any] | None] | None = None) -> dict[str, Any]:
    """The describe job's body: the world's queued speakers described from the campaigns that met them; those
    described wait for the design job, which is queued, and another describe job if more are queued."""
    from app.platform.voice.contracts import describe_claimed_voices

    context = _tenant()
    with _work(database) as work:
        world = work.rpg_world_voices.world(context, world_id)
        work.rollback()
    documents: dict[str, Mapping[str, Any] | None] = {}

    def characters(rows: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        found, refused = {}, {}
        for row in rows:
            source = row["source_id"]
            if source and source not in documents:
                documents[source] = (load or _load_campaign)(source)
            character = _character(row, documents.get(source))
            if character is None:
                refused[row["speaker_id"]] = "the campaign that met them is gone"
            else:
                found[row["speaker_id"]] = character
        return found, refused

    setting = {"title": world.get("title", "")[:200], "genre": world.get("genre", "")[:80],
               "tone": world.get("tone", "")[:120], "about": world.get("description", "")[:600]}
    report = describe_claimed_voices(_stores(database), context, world_id, claim, characters=characters,
                                     setting=setting, writer=writer or model_writer)
    if report["described"]:
        enqueue_design(world_id, f"{claim}:design")
    if report["more"]:
        enqueue_describe(world_id, f"{claim}:more")
    return report


def _load_campaign(campaign_id: str) -> Mapping[str, Any] | None:
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

    return load_session_from_postgres(campaign_id)


# -- designing ----------------------------------------------------------------------------------------------------

def design(job: Any, job_store: Any, world_id: str, *, make: Callable[..., Mapping[str, str]] | None = None,
           database: Any | None = None) -> dict[str, Any]:
    """The design job's body: a few described voices made, each named for the world (``design_claimed_voices``);
    ``TtsEngineNotLoaded`` leaves here while the design engine is not swapped in, and the job waits for it."""
    from app.platform.voice.contracts import design_claimed_voices

    context = _tenant()
    with _work(database) as work:
        label = work.rpg_world_voices.world(context, world_id).get("title", "")
        work.rollback()
    report = design_claimed_voices(_stores(database), context, world_id, job, job_store, label=label, make=make)
    if report["more"]:
        enqueue_design(world_id, f"{job.id}:more")
    return report


def go_back(world_id: str, speaker_id: str, *, database: Any | None = None) -> str:
    """The speaker's previous voice is heard again in every campaign of the world, and the newer one dropped (Q-162).
    Raises ``NoPreviousVoice`` when there is none."""
    from app.platform.voice.contracts import go_back_to_previous_voice

    context = _tenant()
    with _work(database) as work:
        label = work.rpg_world_voices.world(context, world_id).get("title", "")
        work.rollback()
    return go_back_to_previous_voice(_stores(database), context, world_id, speaker_id, label=label)


def fail_held(world_id: str, claim: str, reason: str, *, database: Any | None = None) -> int:
    """The rows a design job held fail with why it stopped (the design engine could not be swapped in)."""
    from app.platform.voice.contracts import fail_held_voices

    return fail_held_voices(_stores(database), _tenant(), world_id, claim, reason)


# -- what the Voices panel shows ----------------------------------------------------------------------------------

def panel(work: Any, context: Any, document: Mapping[str, Any]) -> dict[str, Any]:
    """Where each speaker's designed voice stands, whether the world makes them as people are met, and whether this
    player may ask for them."""
    from app.platform.voice.contracts import designed_voice_panel

    world_id = world_of(document)
    if not world_id:
        return {"available": False, "automatic": False, "may_design": False, "designs": []}
    return {"available": True, "automatic": work.rpg_world_voices.automatic(context, world_id),
            "may_design": may_design(context),
            "designs": designed_voice_panel(work.rpg_world_voices.voices(context, world_id))}


__all__ = [
    "DESCRIBE_JOB", "DESIGN_JOB", "NARRATOR", "ask", "describe", "design", "enqueue_describe", "enqueue_design",
    "fail_held", "go_back", "may_design", "model_writer", "panel", "queue_automatic", "wanting", "world_of",
]

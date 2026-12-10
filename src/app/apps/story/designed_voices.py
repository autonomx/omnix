"""A story's designed voices (docs/rpg/design/designed-voices.md; roadmap §7 Q-153..Q-160).

A character of the project, or its narrator, is given a voice of their own: the Storyteller's chat model describes how
they sound from their role, description and traits, and Voice Studio's design engine makes the voice once, which is
listed as castable and kept for the project (``omnix_story_designed_voices``, migration 0223). In the Storyteller the
project plays the part the world plays in the RPG (Q-155). The cast then gives the character that voice
(``voices._cast``), unless the writer chose one by hand (Q-158).

Asked for by a button (one speaker, or everyone the Voices panel lists, Q-154, Q-159) or, when the project's automatic
setting is on (the default), for each character once they join the cast (``queue_automatic``, after a page is
written or the cast is saved). Two jobs do the work with the voice platform's steps: ``story.voices.describe`` (the
Storyteller's model, up to ten speakers a call) and ``story.voices.design`` (the design engine, a few voices a job; the
job waits for the engine to be swapped in like Voice Studio's own). Only the install's own people (``voice:clone``)
may ask: the voices go into the install's library.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from app.persistence.tenant import TenantContext
from app.persistence.unit_of_work import unit_of_work

from .repository import PostgresStoryDesignedVoiceRepository, PostgresStoryRepository

_LOGGER = logging.getLogger(__name__)

DESCRIBE_JOB = "story.voices.describe"
DESIGN_JOB = "story.voices.design"
NARRATOR = "narrator"
#: What asked for a voice (the rows' ``source_id``).
ASKED_BY_WRITER = "writer"
ASKED_AUTOMATICALLY = "automatic"

Writer = Callable[[list[dict[str, Any]], Mapping[str, Any], str], Mapping[str, Any]]


class VoiceDesignNotAllowed(PermissionError):
    pass


class VoiceDirectionsRefused(ValueError):
    """Directions for more than one voice, or that name someone or ask for a likeness (Q-161)."""


def may_design(context: Any) -> bool:
    """Only the install's own people make voices: they go into the install's library (like a clone). In a job, the
    workspace's own person decides (``may_design_voices``)."""
    from app.platform.voice.contracts import may_design_voices

    return may_design_voices(context)


def _tenant() -> TenantContext:
    from app.runtime.tenant_context import current_tenant

    return current_tenant()


def _stores(database: Any) -> Callable[[], Any]:
    """The project's designed-voice store in a unit of work that commits when it closes (for the platform's steps)."""
    @contextmanager
    def opened() -> Iterator[Any]:
        with unit_of_work(database) as work:
            yield PostgresStoryDesignedVoiceRepository(work.connection)
            work.commit()

    return opened


def _people(repository: PostgresStoryRepository, context: TenantContext, project_id: str) -> list[dict[str, str]]:
    from .voices import _speakers

    return _speakers(repository, context, project_id)


# -- asking -------------------------------------------------------------------------------------------------------

def ask(database: Any, context: TenantContext, project_id: str, speaker_ids: list[str] | None, *,
        directions: str | None = None) -> list[str]:
    """A button: queue voices for ``speaker_ids`` (None: everyone the Voices panel lists), each made afresh if it has
    one, and drop the writer's own choices for them, so the new voices are heard once ready. ``directions`` (one voice
    made again, Q-161) are kept with it; None keeps those it has. Returns those queued."""
    from app.platform.voice.contracts import voice_directions_problem

    from .service import _require

    if not may_design(context):
        raise VoiceDesignNotAllowed("voice_design_not_allowed")
    if directions is not None:
        if speaker_ids is None or len(speaker_ids) != 1:
            raise VoiceDirectionsRefused("voice_directions_need_one_voice")
        if voice_directions_problem(directions):
            raise VoiceDirectionsRefused(voice_directions_problem(directions))
    with unit_of_work(database) as work:
        repository = PostgresStoryRepository(work.connection)
        _require(repository, context, project_id)
        people = {row["speaker_id"]: row for row in _people(repository, context, project_id)}
        wanted = [people[speaker] for speaker in (speaker_ids if speaker_ids is not None else list(people))
                  if speaker in people]
        store = PostgresStoryDesignedVoiceRepository(work.connection)
        queued = store.ask(context, project_id, [(row["speaker_id"], row["name"]) for row in wanted],
                           source_id=ASKED_BY_WRITER, again=True, directions=directions) if wanted else []
        repository.forget_choices(context, project_id, [row["speaker_id"] for row in wanted])
        key = store.asked_at(context, project_id) if queued else ""
        work.commit()
    if queued:
        enqueue_describe(project_id, key)
    return queued


def set_automatic(database: Any, context: TenantContext, project_id: str, automatic: bool) -> None:
    """The project's automatic setting; switched on, the characters without a voice of their own are queued."""
    from .service import _require

    if not may_design(context):
        raise VoiceDesignNotAllowed("voice_design_not_allowed")
    with unit_of_work(database) as work:
        _require(PostgresStoryRepository(work.connection), context, project_id)
        PostgresStoryDesignedVoiceRepository(work.connection).set_automatic(context, project_id, automatic)
        work.commit()
    if automatic:
        queue_automatic(database, context, project_id)


def wanting(people: list[dict[str, str]], rows: Mapping[str, Mapping[str, Any]]) -> list[dict[str, str]]:
    """The speakers with no voice of their own asked for yet, or whose last try failed."""
    return [row for row in people
            if row["speaker_id"] not in rows or str((rows.get(row["speaker_id"]) or {}).get("status")) == "failed"]


def queue_automatic(database: Any, context: TenantContext, project_id: str) -> list[str]:
    """Automatic mode (Q-159): the project's speakers with no voice of their own are queued, when its setting is on
    and the writer may make voices. After a page is written and when the cast is saved; never fails."""
    if not may_design(context):
        return []
    try:
        with unit_of_work(database) as work:
            store = PostgresStoryDesignedVoiceRepository(work.connection)
            if not store.automatic(context, project_id):
                work.rollback()
                return []
            repository = PostgresStoryRepository(work.connection)
            project = repository.project(context, project_id)
            if project is None or project["deleted_at"] is not None:
                work.rollback()
                return []
            missing = wanting(_people(repository, context, project_id), store.voices(context, project_id))
            queued = store.ask(context, project_id, [(row["speaker_id"], row["name"]) for row in missing],
                               source_id=ASKED_AUTOMATICALLY, again=False) if missing else []
            key = store.asked_at(context, project_id) if queued else ""
            work.commit()
        if queued:
            enqueue_describe(project_id, key)
        return queued
    except Exception:
        _LOGGER.warning("story_designed_voices_queue_failed project=%s", project_id, exc_info=True)
        return []


def enqueue_describe(project_id: str, key: str, *, job_store: Any = None) -> None:
    _enqueue(DESCRIBE_JOB, project_id, key, job_store)


def enqueue_design(project_id: str, key: str, *, job_store: Any = None) -> None:
    _enqueue(DESIGN_JOB, project_id, key, job_store)


def _enqueue(job_type: str, project_id: str, key: str, job_store: Any) -> None:
    """A job for the project, once per ``key``: the time the rows were asked for (``asked_at``), or the job that found
    more waiting than it took. Each job takes every row waiting for its step, up to its batch."""
    from app.jobs.models import CreateJobRequest, ResourceClass
    from app.jobs.store import default_job_store

    store = job_store if job_store is not None else default_job_store()
    store.create_job_once(
        CreateJobRequest(module="storyteller", type=job_type, priority=4, input_ref={"project_id": project_id},
                         resource_class=ResourceClass.GPU_TTS if job_type == DESIGN_JOB else ResourceClass.GPU_LLM,
                         input_payload={"project_id": project_id}),
        idempotency_key=f"{job_type}:{project_id}:{key}"[:300],
    )


# -- describing ---------------------------------------------------------------------------------------------------

def _character(speaker_id: str, characters: Mapping[str, Mapping[str, Any]]) -> dict[str, Any] | None:
    """What the model is told of a speaker: the narrator's kind, or the character's role, description and traits as
    the cast holds them. None when the character has left the cast."""
    if speaker_id == NARRATOR:
        return {"key": NARRATOR, "kind": "narrator", "name": "The narrator"}
    character = characters.get(speaker_id)
    if character is None:
        return None
    shown = {"role": str(character.get("role") or "")[:200], "description": str(character.get("description") or "")[:600],
             "traits": [str(trait)[:80] for trait in (character.get("traits") or [])][:12]}
    return {"key": speaker_id, "kind": "person", "name": str(character.get("name") or "")[:200],
            **{key: value for key, value in shown.items() if value}}


def model_writer(characters: list[dict[str, Any]], setting: Mapping[str, Any], refused_because: str) -> Mapping[str, Any]:
    """The Storyteller's own model describes the voices (the model its pages are written with)."""
    from app.platform.voice.contracts import DesignedVoicesUnavailable, describe_voices_with_model
    from app.providers.catalog import provider_id_of
    from app.providers.model_route import model_name_of
    from app.providers.service import get_provider
    from app.settings.effective_defaults import effective_llm_route, load_effective_profile

    provider_id, model_id = effective_llm_route(load_effective_profile(), "storyteller", DESCRIBE_JOB)
    provider_name = provider_id_of(provider_id) or None
    provider = get_provider(provider_name)
    if provider is None:
        raise DesignedVoicesUnavailable(f"no model to describe voices: {provider_id or 'none configured'}")
    return describe_voices_with_model(provider, provider_name or "", model_name_of(model_id) or "", characters,
                                      setting, refused_because)


def describe(project_id: str, claim: str, *, writer: Writer | None = None, database: Any | None = None) -> dict[str, Any]:
    """The describe job's body: the project's queued speakers described from the cast; those described wait for the
    design job, which is queued, and another describe job if more are queued."""
    from app.persistence.database import default_database
    from app.platform.voice.contracts import describe_claimed_voices

    database = database if database is not None else default_database()
    context = _tenant()
    with unit_of_work(database) as work:
        repository = PostgresStoryRepository(work.connection)
        project = repository.project(context, project_id) or {}
        characters = {row["id"]: row for row in repository.characters(context, project_id)}
        work.rollback()

    def described(rows: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        found, refused = {}, {}
        for row in rows:
            character = _character(row["speaker_id"], characters)
            if character is None:
                refused[row["speaker_id"]] = "the character is no longer in the story"
            else:
                found[row["speaker_id"]] = character
        return found, refused

    setting = {"title": str(project.get("title") or "")[:200], "tone": str(project.get("tone") or "")[:120],
               "style": str(project.get("writing_style") or "")[:120], "about": str(project.get("premise") or "")[:600]}
    report = describe_claimed_voices(_stores(database), context, project_id, claim, characters=described,
                                     setting=setting, writer=writer or model_writer)
    if report["described"]:
        enqueue_design(project_id, f"{claim}:design")
    if report["more"]:
        enqueue_describe(project_id, f"{claim}:more")
    return report


# -- designing ----------------------------------------------------------------------------------------------------

def design(job: Any, job_store: Any, project_id: str, *, make: Callable[..., Mapping[str, str]] | None = None,
           database: Any | None = None) -> dict[str, Any]:
    """The design job's body: a few described voices made, each named for the story (``design_claimed_voices``);
    ``TtsEngineNotLoaded`` leaves here while the design engine is not swapped in, and the job waits for it."""
    from app.persistence.database import default_database
    from app.platform.voice.contracts import design_claimed_voices

    database = database if database is not None else default_database()
    context = _tenant()
    with unit_of_work(database) as work:
        project = PostgresStoryRepository(work.connection).project(context, project_id) or {}
        work.rollback()
    label = str(project.get("title") or "").strip() or "Story"
    report = design_claimed_voices(_stores(database), context, project_id, job, job_store, label=label, make=make)
    if report["more"]:
        enqueue_design(project_id, f"{job.id}:more")
    return report


def go_back(database: Any, context: TenantContext, project_id: str, speaker_id: str) -> str:
    """The speaker's previous voice is heard again, and the newer one dropped (Q-162). Raises ``StoryConflict`` when
    there is none to go back to."""
    from app.platform.voice.contracts import NoPreviousVoice, go_back_to_previous_voice

    from .service import StoryConflict, _require

    if not may_design(context):
        raise VoiceDesignNotAllowed("voice_design_not_allowed")
    with unit_of_work(database) as work:
        project = _require(PostgresStoryRepository(work.connection), context, project_id)
        work.rollback()
    label = str(project.get("title") or "").strip() or "Story"
    try:
        return go_back_to_previous_voice(_stores(database), context, project_id, speaker_id, label=label)
    except NoPreviousVoice as exc:
        raise StoryConflict(str(exc)) from exc


def fail_held(project_id: str, claim: str, reason: str, *, database: Any | None = None) -> int:
    """The rows a design job held fail with why it stopped (the design engine could not be swapped in)."""
    from app.persistence.database import default_database
    from app.platform.voice.contracts import fail_held_voices

    return fail_held_voices(_stores(database if database is not None else default_database()), _tenant(), project_id,
                            claim, reason)


# -- what the Voices panel shows ----------------------------------------------------------------------------------

def panel(connection: Any, context: TenantContext, project_id: str) -> dict[str, Any]:
    """Where each speaker's designed voice stands, whether the project makes them as characters join, and whether
    this writer may ask for them."""
    from app.platform.voice.contracts import designed_voice_panel

    store = PostgresStoryDesignedVoiceRepository(connection)
    return {"available": True, "automatic": store.automatic(context, project_id), "may_design": may_design(context),
            "designs": designed_voice_panel(store.voices(context, project_id))}


__all__ = [
    "ASKED_AUTOMATICALLY", "ASKED_BY_WRITER", "DESCRIBE_JOB", "DESIGN_JOB", "NARRATOR", "VoiceDesignNotAllowed",
    "VoiceDirectionsRefused", "ask", "describe", "design", "go_back", "enqueue_describe", "enqueue_design", "fail_held", "may_design", "model_writer", "panel",
    "queue_automatic", "set_automatic", "wanting",
]

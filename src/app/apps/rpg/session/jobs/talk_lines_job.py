"""The lines of an overheard conversation, written after the turn that made it commits (``rpg.talk_lines``;
docs/rpg/design/ambient-talk.md, section 8).

Off the turn's path: no change, no revision. The turn's after-commit hook makes the conversation's row at 0 calls,
then its job, and records the job's id on the row. The job, before **each** model call, reads the campaign and goes on
only while the conversation is still listed (``open``, ``heard`` or ``recent``), then **claims** the call on the row
(at most two in all, whatever retries or duplicate workers do; no row, no call), commits, calls, checks the reply
(``narration/talk_lines.check``) and stores lines that pass (the first stored win). A reply that fails is asked again
once, with the reason. A job that ends without lines closes its row, so the thread shows its gist; then it prunes the
rows the document no longer lists.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as sections, pronouns
from app.apps.rpg.narration.talk_lines import (
    SYSTEM, TIMEOUT_SECONDS as CALL_SECONDS, check, moment_of, prompt, read_reply, sayings, world_words,
)
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.ambient_talk import records
from app.apps.rpg.rules.chatter import hero_called, how_they_speak, naming_the_hero
from app.apps.rpg.rules.contracts import secrets_held
from app.apps.rpg.rules.secrets import for_the_model, names_a_secret, outward
from app.jobs.handlers import JobResult, JobRun, RetryableJobError
from app.jobs.models import CreateJobRequest, ResourceClass

JOB_TYPE = "rpg.talk_lines"
MAX_ATTEMPTS = 2
PRIORITY = 3  # below the game master's jobs queued about the same time: lines are presentation (section 8)
TIMEOUT_SECONDS = 150  # two calls at most
logger = logging.getLogger(__name__)


class RpgTalkLinesJobInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    session_id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1, max_length=200)
    revision: int = Field(ge=0)
    place_id: str = ""
    minute: int = 0
    plan: dict[str, Any] = Field(default_factory=dict)


def job_key(session_id: str, conversation_id: str) -> str:
    """The job's idempotency key names the campaign: ``talk:<revision>:<place>`` repeats across campaigns."""
    return f"{JOB_TYPE}:{session_id}:{conversation_id}"


def queue_lines(session_id: str, result: Mapping[str, Any], revision: int, *, job_store: Any = None) -> list[str]:
    """For each conversation the committed turn made, its row and its job; never fails the turn. The ids queued."""
    queued: list[str] = []
    rows = [row for row in _l(_d(result.get("turn_pipeline")).get("changes"))
            if isinstance(row, Mapping) and row.get("type") == "conversation_heard"]
    for row in rows:
        conversation_id = _s(row.get("conversation_id"))
        if not conversation_id or _d(row.get("plan")).get("hushed") is True:  # lowered voices: no words to write
            continue
        try:
            _queue_one(session_id, conversation_id, revision, _s(row.get("place_id")), int(row.get("minute") or 0),
                       _d(row.get("plan")), job_store=job_store)
            queued.append(conversation_id)
        except Exception:
            logger.warning("rpg_talk_lines_enqueue_failed session=%s conversation=%s", session_id, conversation_id,
                           exc_info=True)
    return queued


def _queue_one(session_id: str, conversation_id: str, revision: int, place_id: str, minute: int,
               plan: Mapping[str, Any], *, job_store: Any = None) -> None:
    from app.jobs.store import default_job_store
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work() as work:  # the row first: a claim never inserts, so a job without its row makes no call
        work.rpg_talk_lines.make(context, session_id, conversation_id, revision=revision, minute=minute)
        work.commit()
    store = job_store if job_store is not None else default_job_store()
    payload = RpgTalkLinesJobInput(session_id=session_id, conversation_id=conversation_id, revision=revision,
                                   place_id=place_id, minute=minute, plan=dict(plan))
    job = store.create_job_once(
        CreateJobRequest(module="rpg", type=JOB_TYPE, resource_class=ResourceClass.GPU_LLM, priority=PRIORITY,
                         input_ref={"session_id": session_id, "conversation_id": conversation_id},
                         input_payload=payload.model_dump(mode="json")),
        idempotency_key=job_key(session_id, conversation_id),
    )
    with unit_of_work() as work:
        work.rpg_talk_lines.set_job(context, session_id, conversation_id, str(job.id))
        work.commit()


def _listed(simulation: Mapping[str, Any]) -> set[str]:
    """The conversations the document lists (``open``, ``heard``, ``recent``): only these are live (section 8)."""
    return {_s(row.get("id")) for row in records(simulation) if _s(row.get("id"))}


def _read(work: Any, context: Any, session_id: str) -> tuple[dict[str, Any], int]:
    """The campaign's committed simulation and revision, read only (not ``load_session_from_postgres``, which merges
    narrations and may upgrade the document)."""
    campaign = work.rpg.get_campaign(context, session_id, read_only=True) or {}
    simulation = _d(sections.simulation_state_of(_d(campaign.get("state"))))
    return simulation, int(campaign.get("revision") or 0)


def _hour(minute: int) -> str:
    hour = (int(minute) % 1440) // 60
    return ("night" if hour < 5 else "early morning" if hour < 8 else "morning" if hour < 12 else
            "afternoon" if hour < 17 else "evening" if hour < 21 else "night")


def _as_they_say(simulation: Mapping[str, Any], plan: Mapping[str, Any]) -> dict[str, Any]:
    """The plan with the hero as the two speak of them, by name or as the stranger: "the hero" is the record's word."""
    called, _ = hero_called(simulation, [_s(npc_id) for npc_id in _l(plan.get("speakers"))])
    must = _d(plan.get("must_say"))
    return {**plan, "gist": naming_the_hero(_s(plan.get("gist")), called),
            "must_say": {**must, "text": naming_the_hero(_s(must.get("text")), called)},
            "may_say": {npc_id: [naming_the_hero(_s(text), called) for text in _l(texts)]
                        for npc_id, texts in _d(plan.get("may_say")).items()}}


def _writing(simulation: Mapping[str, Any], plan: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    """What the writer and the check read of the campaign: public profiles, the place, the secrets, the coins."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    world = _d(sections.world_model_of(simulation))
    secrets = [secret for secret in secrets_held(world.get("npcs")) if secret]
    # What the hero just heard two people keep between them may be the secret of one of them: it is theirs to say here.
    heard = _s(_d(plan.get("must_say")).get("text")) if _s(plan.get("kind")) == "guarded" else ""
    profiles: dict[str, Any] = {}
    speakers = [_s(npc_id) for npc_id in _l(plan.get("speakers"))]
    for npc_id in speakers:
        person = _d(_d(world.get("npcs")).get(npc_id))
        profile = profile_of(simulation, npc_id)
        public = {"pronouns": pronouns.of(person), "role": person.get("role"),
                  "description": outward(_s(person.get("description"))), "bio": profile.bio,
                  "values": list(profile.values), "interests": list(profile.interests), "wants": profile.wants,
                  **how_they_speak(simulation, npc_id, next((npc for npc in speakers if npc != npc_id), ""), secrets)}
        profiles[npc_id] = for_the_model({key: value for key, value in public.items() if value}, secrets)
    place = _s(_d(_d(world.get("locations")).get(place_id)).get("name")) or place_id
    return {"profiles": profiles, "place": place, "coins": tuple(currency.units(world)),
            "secrets": [secret for secret in secrets if not (heard and names_a_secret(heard, [secret]))],
            "words": world_words(world),
            "moment": moment_of(plan, rng_for(int(sections.rng_seed_of(simulation) or 0) % 2**64, 0, "talk_lines:moment",
                                              stable_sub_index("|".join([place_id, _s(plan.get("about")), *speakers])))),
            "voice": for_the_model({"genre": world.get("genre"), "tone": world.get("tone")}, secrets)}


@model_call("talk_lines")
def write_lines(request: RpgTalkLinesJobInput) -> dict[str, Any]:
    """Claim, call, check and store, at most twice; what happened (``written``, or why not)."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    plan = dict(request.plan)
    reason, failure, gateway = "", "", None
    for _ in range(2):
        with unit_of_work() as work:
            simulation, _revision = _read(work, context, request.session_id)
            if request.conversation_id not in _listed(simulation):
                return {"outcome": "not live"}
            gateway = gateway or build_app_llm_gateway()
            if gateway is None:
                return {"outcome": "no model"}
            if work.rpg_talk_lines.claim(context, request.session_id, request.conversation_id) is None:
                return {"outcome": "no call left"}
            work.commit()  # the claim is durable before the call
        writing = _writing(simulation, plan, request.place_id)
        said = _as_they_say(simulation, plan)
        text = prompt(said, profiles=writing["profiles"], place=writing["place"],
                      hour=_hour(request.minute), world_voice=writing["voice"],
                      moment=_s(writing.get("moment")), reason=reason)
        try:
            raw = gateway.generate(text, system=SYSTEM.text, timeout_s=CALL_SECONDS,
                                   provider_options={"temperature": 0.8, "max_tokens": 500})
        except Exception as exc:
            logger.warning("rpg_talk_lines_call_failed conversation=%s", request.conversation_id, exc_info=True)
            reason, failure = "", f"the call failed ({type(exc).__name__})"  # asked again as it was
            continue
        lines = read_reply(_s(raw), plan)
        reason = check(said, lines, sayings=sayings(writing["profiles"]), names=_d(plan.get("names")), place=writing["place"], hour=_hour(request.minute),
                       secrets=writing["secrets"],
                       coins=writing["coins"], world=writing["words"])
        failure = reason
        attach_outcome("refused" if reason else "accepted", reason)
        if reason:
            logger.info("rpg_talk_lines_refused conversation=%s reason=%s", request.conversation_id, reason)
            continue
        with unit_of_work() as work:
            stored = work.rpg_talk_lines.store(context, request.session_id, request.conversation_id, lines)
            work.commit()
        return {"outcome": "written" if stored else "already written"}
    return {"outcome": "refused", "reason": failure}


def _close_and_prune(request: RpgTalkLinesJobInput, *, close: bool) -> None:
    """The row closed when no lines will come, then the rows the document no longer lists, pruned."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    context = current_tenant()
    with unit_of_work() as work:
        if close:
            work.rpg_talk_lines.close(context, request.session_id, request.conversation_id)
        simulation, revision = _read(work, context, request.session_id)
        undone = work.rpg_talk_lines.undone_jobs(context, request.session_id)
        live = work.jobs.live_job_ids(context, undone) if undone else []
        work.rpg_talk_lines.prune(context, request.session_id, revision=revision, listed=sorted(_listed(simulation)),
                                  live_jobs=live)
        work.commit()


def run_talk_lines_job(run: JobRun[RpgTalkLinesJobInput]) -> JobResult:
    request = run.input
    report: dict[str, Any] = {}
    failed = True
    try:
        report = write_lines(request)
        failed = False
    except Exception as exc:
        raise RetryableJobError("rpg_talk_lines_failed", str(exc) or "the conversation's lines failed",
                                details={"conversation_id": request.conversation_id, "attempt": run.attempt}) from exc
    finally:
        # Ended without lines and no attempt follows: the row is closed, so the thread reads its gist (section 8).
        ended = not failed or run.final_attempt
        try:
            if ended:
                _close_and_prune(request, close=report.get("outcome") not in {"written", "already written"})
        except Exception:
            logger.warning("rpg_talk_lines_close_failed conversation=%s", request.conversation_id, exc_info=True)
    return JobResult(output_refs=({"type": "rpg_talk_lines", "module": "rpg", "session_id": request.session_id,
                                   "conversation_id": request.conversation_id, **report},))


__all__ = ["JOB_TYPE", "MAX_ATTEMPTS", "PRIORITY", "RpgTalkLinesJobInput", "TIMEOUT_SECONDS", "job_key", "queue_lines",
           "run_talk_lines_job", "write_lines"]

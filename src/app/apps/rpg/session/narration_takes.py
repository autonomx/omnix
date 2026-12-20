"""Another take of the latest turn's narration (takes-inspector-pacing-settings.md, part 1; Q-553 to Q-557).

The same moment in other words: written from what the turn's first telling was asked for and the evidence it was given,
checked and certified as any narration, and kept beside the turn. It decides nothing. No take makes or removes a
proposal, links a lore entry the first telling did not, or touches the canonical response, its delivery or its
certification; the campaign document never knows of one.

``keep_first_telling`` keeps what a take is written from, once the turn's narration is final. ``ask_for_take`` reserves
the next number and writes it beside the request, its words going to the take's own stream. ``choose_take`` settles
which telling the turn shows, until the next turn's commit fixes it. ``with_chosen_words`` gives a resubmitted turn the
words it shows. The rows and their rules are ``foundation/persistence/rpg_narration_take_repository.py``'s.
"""
from __future__ import annotations

import contextvars
import logging
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.foundation import turn_stream
from app.apps.rpg.foundation.persistence.rpg_narration_take_repository import FIRST_TELLING, LAST_TAKE
from app.apps.rpg.narration.narration_style import STYLES, narration_style_scope, styled_profile
from app.apps.rpg.narration.narrative_engine import (
    CanonicalNarrativeResponse,
    EvidenceBroker,
    InMemoryEvidenceSource,
    InMemoryNarrativeResponseRepository,
    NarrativeEngineService,
    PresentationProfile,
    TurnPresentationRequest,
    stable_hash,
)
from app.apps.rpg.narration.narrative_engine.idempotent_service import request_identity_hash
from app.apps.rpg.narration.narrative_engine.serialization import (
    evidence_record_from_dict,
    presentation_request_from_dict,
)
from app.apps.rpg.session.first_telling import FirstTelling

logger = logging.getLogger(__name__)

REFUSED = {
    "turns_not_kept": "This turn cannot be told again here.",
    "story_moved_on": "The story has moved on: only the latest turn can be told again.",
    "words_of_record": "This turn's words are part of the record, so it cannot be told again.",
    "narration_not_finished": "The storyteller has not finished telling this turn.",
    "turn_in_progress": "A turn is being played; try again when it is done.",
    "take_being_written": "Another take of this turn is being written.",
    "no_takes_left": "This turn has been told as often as it can be.",
    "take_not_ready": "That take is not one the turn can show.",
    "storyteller_failed": "The storyteller could not tell it again, so the turn keeps its words.",
    "take_came_late": "The story moved on before the new take was ready.",
}


class TakeRefused(Exception):
    """A take that may not be asked for or chosen: its code and what the player reads."""

    def __init__(self, code: str) -> None:
        super().__init__(REFUSED[code])
        self.code = code


def take_submission_id(turn_id: str, take: int) -> str:
    """A take's own stream: the turn's ended with its narration (``turn_stream``)."""
    return f"take:{turn_id}:{take}"


def _kept_in_postgresql() -> bool:
    from app.apps.rpg.narration.narrative_repository import narrations_in_postgresql

    return narrations_in_postgresql()


def _in_work(step: Callable[[Any, Any], Any], *, write: bool = False) -> Any:
    """``step(unit of work, tenant)`` in a transaction of its own."""
    from app.apps.rpg.session.persistence.session_records import _context, _database
    from app.persistence.unit_of_work import unit_of_work

    database = _database()
    context = _context(database)
    with unit_of_work(database) as work:
        done = step(work, context)
        if write:
            work.commit()
        else:
            work.rollback()
    return done


# --- the first telling -----------------------------------------------------------------------------------------------

def keep_first_telling(telling: FirstTelling | None, canonical: Mapping[str, Any] | None, *, session_id: str,
                       turn_id: str, revision: int, linked_entry_ids: Iterable[str]) -> bool:
    """Keep what the turn's narration was asked for, so it can be told again while it is the latest turn. Never fails
    the narration: without it the turn has no other take."""
    if telling is None or not isinstance(canonical, Mapping) or not turn_id or not _kept_in_postgresql():
        return False
    identity = str((canonical.get("metadata") or {}).get("request_identity_hash") or "")
    evidence = [record.as_dict() for record in telling.evidence]
    try:
        return bool(_in_work(lambda work, context: work.rpg_narration_takes.keep_request(
            context, campaign_id=session_id, turn_id=turn_id, revision=revision, request=telling.request.as_dict(),
            default_profile=telling.default_profile.value, identity_hash=identity, evidence=evidence,
            evidence_hash=stable_hash(evidence), linked_entry_ids=linked_entry_ids), write=True))
    except Exception:
        logger.warning("rpg_first_telling_not_kept session=%s turn=%s", session_id, turn_id, exc_info=True)
        return False


# --- asking for one --------------------------------------------------------------------------------------------------

def _why_not(work: Any, context: Any, session_id: str, turn_id: str) -> str:
    """Why a turn with no kept request of the latest revision cannot be told again."""
    latest, words_committed = work.rpg_narration_takes.latest_turn(context, session_id)
    if latest != turn_id:
        return "story_moved_on"
    return "words_of_record" if words_committed else "narration_not_finished"


def ask_for_take(session_id: str, turn_id: str, *, style: str = "") -> dict[str, Any]:
    """Reserve the turn's next take and write it beside the request; ``TakeRefused`` when there is none to have,
    ``TurnBudgetExceeded`` when the hour's model budget is spent. ``style``: how much the storyteller writes this
    time, the turn's own when empty."""
    from app.apps.rpg.session.chatter_hold import keep_chatter_away
    from app.apps.rpg.session.persistence.turn_order import holds_off_turns
    from app.apps.rpg.session.turn_budget import require_turn_budget

    if not _kept_in_postgresql():
        raise TakeRefused("turns_not_kept")
    require_turn_budget()
    style = style if style in STYLES else ""

    def reserve(work: Any, context: Any) -> dict[str, Any]:
        if not holds_off_turns(work.connection, context.workspace_id, session_id):
            return {"refused": "turn_in_progress"}
        reserved = work.rpg_narration_takes.reserve(context, campaign_id=session_id, turn_id=turn_id, style=style)
        if reserved.get("refused") == "not_takeable":
            return {"refused": _why_not(work, context, session_id, turn_id)}
        return reserved

    reserved = _in_work(reserve, write=True)
    if reserved.get("refused"):
        raise TakeRefused(str(reserved["refused"]))
    take, revision = int(reserved["take"]), int(reserved["revision"])
    submission_id = take_submission_id(turn_id, take)
    turn_stream.publish(turn_stream.stream_key(session_id, submission_id), "take.started",
                        {"turn_id": turn_id, "take": take, "style": style})
    let_chatter_begin = keep_chatter_away(session_id)  # the player waits for the take, not for small talk

    def write() -> None:
        try:
            _write_and_tell(session_id=session_id, turn_id=turn_id, take=take, revision=revision, style=style)
        finally:
            let_chatter_begin()

    context = contextvars.copy_context()
    try:
        threading.Thread(target=context.run, args=(write,), name=f"rpg-take:{session_id}", daemon=True).start()
    except BaseException:
        let_chatter_begin()
        raise
    return {"turn_id": turn_id, "take": take, "style": style, "submission_id": submission_id,
            "stream_path": f"/api/rpg/sessions/{session_id}/submissions/{submission_id}/stream"}


# --- writing one -----------------------------------------------------------------------------------------------------

def _write_and_tell(*, session_id: str, turn_id: str, take: int, revision: int, style: str) -> None:
    """Write the take, settle its row, and end its stream with its words or with why there are none."""
    from app.apps.rpg.foundation.model_records import recording_scope
    from app.persistence.authority import authority_snapshot_scope

    stream = turn_stream.stream_key(session_id, take_submission_id(turn_id, take))
    code, words = "storyteller_failed", None
    try:
        response = None
        try:
            with authority_snapshot_scope(), \
                    recording_scope(campaign_id=session_id, turn=None, turn_id=turn_id, revision=revision):
                response, words = _written(session_id, turn_id, take, style)
        except Exception as exc:  # the turn keeps the words it shows; the row and the stream say what came of it
            logger.warning("rpg_take_not_written session=%s turn=%s take=%s: %s", session_id, turn_id, take, exc,
                           exc_info=not isinstance(exc, TakeNotWritten))
        status = _finish(session_id, turn_id, take, response)
        code = {"ready": "", "late": "take_came_late", "gone": "take_came_late"}.get(status, "storyteller_failed")
    except Exception:
        logger.warning("rpg_take_not_settled session=%s turn=%s take=%s", session_id, turn_id, take, exc_info=True)
    if code or words is None:
        turn_stream.publish(stream, "take.refused", {"turn_id": turn_id, "take": take, "reason": code,
                                                     "message": REFUSED[code or "storyteller_failed"]})
        return
    turn_stream.publish(stream, "take.final", {"turn_id": turn_id, "take": take, "style": style,
                                               "response_id": words.get("response_id"), "visible_response": words})


class TakeNotWritten(RuntimeError):
    """The writer gave no words of its own for the take, or they did not pass: nothing is published."""


def _finish(session_id: str, turn_id: str, take: int, response: CanonicalNarrativeResponse | None) -> str:
    from app.apps.rpg.session.persistence.turn_order import holds_off_turns

    def finish(work: Any, context: Any) -> str:
        idle = response is None or holds_off_turns(work.connection, context.workspace_id, session_id)
        return str(work.rpg_narration_takes.finish(
            context, campaign_id=session_id, turn_id=turn_id, take=take, idle=idle,
            response=response.as_dict() if response is not None else None,
            content_hash=response.content_hash if response is not None else ""))

    return str(_in_work(finish, write=True))


def _written(session_id: str, turn_id: str, take: int, style: str) -> tuple[CanonicalNarrativeResponse, dict[str, Any]]:
    """The take's response, certified and published through the guard, and its words as the play screen shows them."""
    from app.apps.rpg.narration.lore_links import taken, taken_quotes
    from app.apps.rpg.narration.narrative_engine.certification import certify_narrative_persistence_and_delivery
    from app.apps.rpg.narration.narrative_engine.projections import canonical_consumer_bundle
    from app.apps.rpg.narration.narrative_engine.publisher_guard import publish_canonical_bundle

    kept = _in_work(lambda work, context: work.rpg_narration_takes.request(context, session_id, turn_id, whole=True))
    if kept is None:
        raise TakeNotWritten("the turn's request is gone")
    taken()  # the marks of this take alone link and voice its words
    taken_quotes()
    response = told_again(kept, response_id=f"take:{session_id}:{turn_id}:{take}", style=style)
    if certify_narrative_persistence_and_delivery(response).get("passed") is not True:
        raise TakeNotWritten("the take did not pass its certification")
    bundle, _ = publish_canonical_bundle(canonical_consumer_bundle(response))
    return response, _shown(bundle, session_id, kept["linked_entry_ids"])


def told_again(kept: Mapping[str, Any], *, response_id: str, style: str = "") -> CanonicalNarrativeResponse:
    """A take written from the first telling's kept request and evidence. Raises unless both are what the first
    telling was given, and unless the writer's own words passed: fallback prose is never a take."""
    request: TurnPresentationRequest = presentation_request_from_dict(kept["request"])
    if not kept["identity_hash"] or request_identity_hash(request) != kept["identity_hash"]:
        raise TakeNotWritten("the kept request is not the one the first telling was asked for")
    evidence = [evidence_record_from_dict(row) for row in kept["evidence"]]
    if stable_hash([record.as_dict() for record in evidence]) != kept["evidence_hash"]:
        raise TakeNotWritten("the kept evidence is not what the first telling was given")
    with narration_style_scope(style):
        profile = styled_profile(PresentationProfile(kept["default_profile"])) if style else request.presentation_profile
        asked = replace(request, presentation_profile=profile, metadata={
            **request.metadata, "response_id": response_id, "defer_repository_save": True, "llm_prose_required": True})
        generated = NarrativeEngineService(  # its own empty store: a take never reaches the canonical responses
            evidence_broker=EvidenceBroker([InMemoryEvidenceSource(evidence, source_id="first_telling")]),
            repository=InMemoryNarrativeResponseRepository()).generate(asked)
    written = generated.writer_result
    from app.apps.rpg.narration.narrative_engine.validation import PROVIDER_REQUIRED_FALLBACK

    if (written.fallback_used or (written.writer_result.raw_metadata or {}).get(PROVIDER_REQUIRED_FALLBACK)
            or generated.response.generation.source != "structured_provider"):
        raise TakeNotWritten("the storyteller gave no words of its own")
    return generated.response


def _shown(bundle: Mapping[str, Any], session_id: str, linked_entry_ids: Iterable[str]) -> dict[str, Any]:
    """A telling's words with their lore links: only to what the turn's first telling linked."""
    from app.apps.rpg.narration.lore_links import with_links
    from app.apps.rpg.session.service import load_session

    return with_links(dict(bundle.get("visible_response") or {}), load_session(session_id),
                      only=frozenset(linked_entry_ids))


# --- what there is, and the choice -----------------------------------------------------------------------------------

def takes_of(session_id: str, turn_id: str) -> dict[str, Any]:
    """The turn's tellings for its chooser: whether it can be told again and why not, the one it shows, and each
    telling's words. A turn no longer the latest keeps only its choice."""
    if not _kept_in_postgresql():
        return _view(turn_id, refused="turns_not_kept")

    def read(work: Any, context: Any) -> tuple[Any, ...]:
        takes = work.rpg_narration_takes
        kept = takes.request(context, session_id, turn_id)
        return (kept, _why_not(work, context, session_id, turn_id) if kept is None else "",
                takes.takes(context, session_id, turn_id), takes.choice(context, session_id, turn_id))

    kept, refused, rows, chosen = _in_work(read)
    if kept is None:
        return _view(turn_id, refused=refused, chosen=chosen)
    from app.apps.rpg.narration.chosen_response import first_telling
    from app.apps.rpg.narration.narrative_engine import canonical_response_from_dict
    from app.apps.rpg.narration.narrative_engine.projections import canonical_consumer_bundle

    told = first_telling(session_id, turn_id)
    tellings = [{"take": FIRST_TELLING, "status": "ready", "style": "", "response": told}] if told is not None else []
    tellings += [{**row, "response": canonical_response_from_dict(row["response"]) if row["response"] else None}
                 for row in rows]
    takes = [{"take": row["take"], "status": row["status"], "style": row["style"],
              "visible_response": _shown(canonical_consumer_bundle(row["response"]), session_id,
                                         kept["linked_entry_ids"]) if row["response"] is not None else None}
             for row in tellings]
    last = max((row["take"] for row in rows), default=FIRST_TELLING)
    writing = any(row["status"] == "writing" for row in rows)
    refused = "take_being_written" if writing else "no_takes_left" if last >= LAST_TAKE else ""
    return _view(turn_id, refused=refused, chosen=chosen, left=LAST_TAKE - last, takes=takes)


def _view(turn_id: str, *, refused: str, chosen: int = FIRST_TELLING, left: int = 0,
          takes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"turn_id": turn_id, "can_ask": not refused, "reason": refused, "message": REFUSED.get(refused, ""),
            "chosen": chosen, "left": left, "takes": takes or []}


def choose_take(session_id: str, turn_id: str, take: int) -> dict[str, Any]:
    """Show ``take`` for the turn from now on; ``TakeRefused`` once the next turn has started."""
    from app.apps.rpg.session.persistence.turn_order import holds_off_turns

    if not _kept_in_postgresql():
        raise TakeRefused("turns_not_kept")

    def choose(work: Any, context: Any) -> str:
        # A running turn reads the story so far before it commits: the words it read stay the ones shown.
        if not holds_off_turns(work.connection, context.workspace_id, session_id):
            return "turn_in_progress"
        done = work.rpg_narration_takes.choose(context, campaign_id=session_id, turn_id=turn_id, take=take)
        if done == "not_takeable":
            return _why_not(work, context, session_id, turn_id)
        return "story_moved_on" if done == "fixed" else "" if done == "chosen" else str(done)

    refused = _in_work(choose, write=True)
    if refused:
        raise TakeRefused(refused)
    return takes_of(session_id, turn_id)


# --- a turn resubmitted ----------------------------------------------------------------------------------------------

def with_chosen_words(result: dict[str, Any], *, session_id: str) -> dict[str, Any]:
    """A resubmitted turn answered with the telling it shows. The canonical response stays the first telling's, checked
    and certified before this; only what the player reads is replaced, with the entries that telling may link."""
    turn_id = str(result.get("interaction_id") or "")
    if result.get("idempotent_replay") is not True or not turn_id or not _kept_in_postgresql():
        return result
    linked = _in_work(lambda work, context: work.rpg_narration_takes.linked(context, session_id, turn_id))
    if linked is None:  # its words were committed with it, or were never told again
        return result
    # The record of a turn narrated after its commit does not name its revision, which its proposals are keyed by.
    entry_ids, revision = linked
    result = {**result, "linked_entry_ids": entry_ids, "state_revision": result.get("state_revision") or revision}
    from app.apps.rpg.narration.chosen_response import chosen_takes
    from app.apps.rpg.narration.narrative_engine.projections import (
        canonical_consumer_bundle,
        legacy_response_projection,
    )

    take = chosen_takes(session_id, [turn_id]).get(turn_id)
    if take is None:
        return result
    words = {**legacy_response_projection(take), "narrative_projections": canonical_consumer_bundle(take)}
    result.update(words)
    if isinstance(result.get("result"), Mapping):
        result["result"] = {**result["result"], **words}
    return result


__all__ = ["REFUSED", "TakeNotWritten", "TakeRefused", "ask_for_take", "choose_take", "keep_first_telling",
           "take_submission_id", "takes_of", "told_again", "with_chosen_words"]

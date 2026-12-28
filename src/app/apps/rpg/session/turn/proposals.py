"""Folding proposals in at a turn's load (evolution roadmap EV-11; production roadmap §4.1, step 1).

A turn reads the proposals still pending from earlier revisions (``omnix_rpg_proposals``), passes each through the
rule that owns its kind, and applies what the rule accepts with the reducer before the turn is planned, so the plan
sees it. A proposal no rule owns, or that its rule refuses, is dropped with the reason. The turn reports the set
(``turn_pipeline.proposals``); its commit settles each one while it is still pending and records the folded ones on
the turn row, and replay folds exactly that set in again (``fold_in``), whatever the store holds by then.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field, replace
import importlib
import json
import logging
from typing import Any, Callable, Iterable, Mapping

from pydantic import ValidationError

from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals
from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.proposals import Folded, Proposal
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules.family.safety import refused_proposal
from app.apps.rpg.rules.later import FactPass

logger = logging.getLogger(__name__)

# Each kind of proposal and the rule that owns it ("module:function"): the function reads the campaign and the
# proposal's payload and answers ``Folded``. A kind not named here is dropped. The registry test checks each owner.
FOLD_IN_OWNERS: dict[str, str] = {
    "heard_of": "app.apps.rpg.rules.hero_knowledge:heard_of",
    # The game master's (EV-0): each kind accepted by the rule that owns what it changes.
    "gm_fact": "app.apps.rpg.rules.consequences:fold_fact",
    "gm_complication": "app.apps.rpg.rules.consequences:fold_complication",
    "gm_quest_offer": "app.apps.rpg.rules.quest.progress:fold_quest_offer",
    "gm_move_person": "app.apps.rpg.rules.routines:fold_move",
    "gm_encounter": "app.apps.rpg.rules.combat.encounters:fold_encounter",
    "gm_beat": "app.apps.rpg.rules.routines:fold_beat",  # a person's next beat brought forward (EV-4)
    "gm_rumour": "app.apps.rpg.rules.rumours:fold_rumour",
    # An economic event the game master starts, run by code (docs/rpg/design/world-economy.md, 17).
    "gm_economic_event": "app.apps.rpg.rules.economy.events:fold_event",
    "gm_invent": "app.apps.rpg.rules.inventions:fold_invention",  # part 2: what the story needs and the world lacks
    "gm_area": "app.apps.rpg.rules.inventions:fold_area_entry",  # an area's detail, filled in ahead (EV-10)
    # A story made from a lead, and a story's next chapter (docs/rpg/design/dynamic-quests.md, 3 and 5).
    "gm_story": "app.apps.rpg.rules.quest.story:fold_story",
    "gm_chapter": "app.apps.rpg.rules.quest.story:fold_chapter",
    # A deep quest's next layer, kept until its question opens (docs/rpg/design/deep-quests.md, 5).
    "gm_layer": "app.apps.rpg.rules.quest.writing:fold_layer",
    "gm_life_chapter": "app.apps.rpg.rules.life_stories.telling:fold_chapter",  # life-stories.md, 4
    # A player's own quest, from their brief, accepted from its preview (docs/rpg/design/director-quests.md).
    "director_quest": "app.apps.rpg.rules.quest.director:fold_director",
    # A town's made people, a slice a turn, and a light one made full (docs/rpg/design/population.md, 4 and 6).
    "population": "app.apps.rpg.rules.population:fold_population",
    # A world newborn's name, written off the turn (docs/rpg/design/living-world.md, 4, Q-458).
    "lives_name": "app.apps.rpg.rules.family.lives:fold_name",
    "gm_deepen": "app.apps.rpg.rules.population:fold_deepen",
    # What came of a player's direction (game-master-directions.md): folded after the rest, knowing what folded.
    "gm_direction": "app.apps.rpg.rules.direction:fold_direction",
    # A region's wayside encounters, cast ahead (docs/rpg/design/encounters.md, Q-86 to Q-90).
    "gm_wayside": "app.apps.rpg.rules.wayside:fold_card",
    # A herald's proclamation or a battle's telling, its claims checked by subject (politics.md, section 24).
    "politics_telling": "app.apps.rpg.rules.politics.tellings:fold_telling",
    # Story threads (docs/rpg/design/main-story.md): an act, a force move, a sequel, a premise's first call, and a
    # thread grown from a finished story.
    "gm_arc_act": "app.apps.rpg.rules.arc.acts:fold_act",
    "gm_arc_move": "app.apps.rpg.rules.arc.clock:fold_move",
    "gm_arc_sequel": "app.apps.rpg.rules.arc.choices:fold_sequel",
    "gm_arc_start": "app.apps.rpg.rules.arc.acts:fold_start",
    "gm_thread_grow": "app.apps.rpg.rules.arc.growth:fold_grow",
    "person_profile": "app.apps.rpg.rules.dialogue.profiles:fold_person_profile",  # real-people.md, 1
    # the fields a profile was written without, its leanings (party.md, State)
    "profile_extension": "app.apps.rpg.rules.dialogue.profiles:fold_profile_extension",
    # A broker's prepared story, checked and kept as a draft, and its listings' words (guilds-and-fixers.md, 7).
    "broker_story": "app.apps.rpg.rules.brokers.stories:fold_broker_story",
    "job_words": "app.apps.rpg.rules.brokers.words:fold_job_words",
}
# A turn folds in at most this many of an area's entries, places first, then people, then the rest (EV-10); the
# others stay pending for the turns after.
AREA_ENTRIES_PER_TURN = 10
AREA_BYTES_PER_TURN = 24 * 1024
_AREA_ORDER = {"place": 0, "site": 1, "person": 2}


def _owner(kind: str) -> Callable[[Mapping[str, Any], Mapping[str, Any]], Folded] | None:
    named = FOLD_IN_OWNERS.get(kind)
    if not named:
        return None
    module, function = named.split(":")
    return getattr(importlib.import_module(module), function)


@dataclass(frozen=True)
class FoldRecord:
    """What a turn folded in at its load, and what it dropped."""

    folded: tuple[Proposal, ...] = ()
    dropped: tuple[tuple[Proposal, str], ...] = ()
    changes: tuple[StateChange, ...] = field(default=())
    # What the hero is told of what was folded in (``Folded.told``), told first on the turn: it had happened as the turn
    # began. Never reported: a replay folds the same proposals in again, and is told the same.
    told: tuple[str, ...] = ()
    replayed: bool = False  # folded from a turn row's recorded set, not from the store (``replay_folded``)
    session_id: str = ""
    # the facts as the campaign was loaded, before anything folded in (``FactPass.first``), with what was folded in
    # (delayed-consequences.md, 3; conduct-and-character.md, 6, Q-858); None where no load recorded them. Never
    # reported, and no reason to call a record of nothing something.
    facts: FactPass | None = None

    def facts_of(self, session_id: str, document: Mapping[str, Any]) -> FactPass:
        """The turn's pass over its facts: the load's own, or one from ``document`` for a turn no load began."""
        if self.facts is not None and self.session_id == session_id:
            return self.facts
        return FactPass.after(_d(_sections.simulation_state_of(document)), self.changes)

    def reported(self) -> dict[str, Any]:
        return {"folded": [proposal.recorded() for proposal in self.folded],
                "dropped": [{**proposal.recorded(), "drop_reason": reason} for proposal, reason in self.dropped],
                **({"replayed": True} if self.replayed else {})}

    def __bool__(self) -> bool:
        return bool(self.folded or self.dropped)


def fold_in(document: dict[str, Any], proposals: Iterable[Proposal], *, counted: bool = True
            ) -> tuple[dict[str, Any], FoldRecord]:
    """The document with each proposal its rule accepts applied, in order; pure. An area's entries come at most
    ``AREA_ENTRIES_PER_TURN`` (and ``AREA_BYTES_PER_TURN``) a turn, places first; the rest wait for later turns.
    ``counted``: whether the turn is one of the hero's; a load's or a world tick's is not."""
    folded: list[Proposal] = []
    dropped: list[tuple[Proposal, str]] = []
    changes: list[StateChange] = []
    told: list[str] = []
    for proposal in _capped(list(proposals)):
        owner = _owner(proposal.kind)
        if owner is None:
            dropped.append((proposal, f"no rule owns proposals of the kind {proposal.kind!r}"))
            continue
        payload = proposal.payload

        young = refused_proposal(_d(_sections.simulation_state_of(document)), proposal.kind, payload)
        if young:  # every fold-in refuses a proposal that makes a minor a victim, by ids (family.md, 4, Q-387)
            dropped.append((proposal, young))
            continue
        if proposal.kind == "gm_direction":  # whether the proposals answering the direction folded in, this turn
            answering = payload.get("answered_by") or ()
            if refusals := [why for row, why in dropped if row.proposal_id in answering]:
                # Kept on the recorded proposal: a replay folds only what folded, and must tell the same reason.
                payload = {**payload, "refused": refusals}
                proposal = proposal.model_copy(update={"payload": payload})
            payload = {**payload, "folded": [row.proposal_id for row in folded], "uncounted": not counted}
        try:
            answer = owner(document, payload)
        except (ValidationError, ValueError, TypeError, ArithmeticError) as exc:  # a payload its rule cannot read
            dropped.append((proposal, f"unreadable: {type(exc).__name__}"))
            continue
        if answer.refused:
            dropped.append((proposal, answer.refused))
            continue
        try:
            document, _ = reduce(document, list(answer.changes))
        except ChangeRejected as exc:
            dropped.append((proposal, f"rejected: {exc}"))
            continue
        folded.append(proposal)
        changes.extend(answer.changes)
        told.extend(line for line in answer.told if line not in told)
    return document, FoldRecord(folded=tuple(folded), dropped=tuple(dropped), changes=tuple(changes), told=tuple(told))


def _capped(proposals: list[Proposal]) -> list[Proposal]:
    area = sorted((proposal for proposal in proposals if proposal.kind == "gm_area"),
                  key=lambda proposal: _AREA_ORDER.get(str(_d(proposal.payload.get("entry")).get("kind") or ""), 3))
    taken: list[Any] = []
    size = 0
    for proposal in area[:AREA_ENTRIES_PER_TURN]:
        size += len(json.dumps(dict(proposal.payload), ensure_ascii=False))
        if taken and size > AREA_BYTES_PER_TURN:
            break
        taken.append(proposal)
    chosen = {id(proposal) for proposal in taken}
    # A town's people come a slice a turn (population.md, 7): the lowest slice of the first unit pending.
    people = sorted((proposal for proposal in proposals if proposal.kind == "population"),
                    key=lambda proposal: (proposal.after_revision, int(proposal.payload.get("slice") or 0)))
    return [proposal for proposal in proposals if proposal.kind not in {"gm_area", "population", "gm_direction"}] + \
        [proposal for proposal in area if id(proposal) in chosen] + people[:1] + \
        [proposal for proposal in proposals if proposal.kind == "gm_direction"]  # last: after what answers them


def pending_proposals(session_id: str, document: Mapping[str, Any]) -> list[Proposal]:
    """The proposals pending for the campaign from the revision it stands at or earlier, in folding order."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    revision = int(_d(_sections.runtime_state_of(document)).get("state_revision") or 0)
    with unit_of_work() as work:
        rows = work.rpg_proposals.pending(current_tenant(), session_id, through_revision=revision)
        work.rollback()
    proposals = []
    for row in rows:
        try:
            proposals.append(Proposal.model_validate({key: row[key] for key in Proposal.model_fields}))
        except ValidationError:  # a row the record cannot read is not folded in, and stays for review
            logger.warning("rpg_proposal_unreadable session=%s proposal=%s", session_id, row.get("proposal_id"))
    return proposals


_FOLDED: ContextVar[FoldRecord | None] = ContextVar("RPG_TURN_FOLDED", default=None)


_REPLAY: dict[str, list[Proposal]] = {}  # a campaign's next turn's recorded set, when it is being re-executed
# Whether the turn's own gate read found a proposal pending for its campaign (``note_pending``): a turn with none
# reads no proposals (F2). One recorded after the gate read is folded in by the next turn.
_PENDING: ContextVar[tuple[str, bool] | None] = ContextVar("rpg_proposals_pending", default=None)


def note_pending(session_id: str, pending: bool) -> None:
    """What the turn's gate read found: whether a proposal is pending for ``session_id``."""
    _PENDING.set((session_id, pending))


def replay_folded(session_id: str, recorded: list[Mapping[str, Any]]) -> None:
    """Re-execute the campaign's next turn with ``recorded`` (a turn row's ``folded_proposals_jsonb`` ``folded``) as
    what its load folds in, in place of the store's pending proposals (D1's re-executing replay)."""
    _REPLAY[session_id] = [Proposal.model_validate({key: row[key] for key in Proposal.model_fields if key in row})
                           for row in recorded]


def fold_at_load(session_id: str, document: dict[str, Any], *, counted: bool = True) -> dict[str, Any]:
    """Step 1's fold-in: the turn-start campaign with its pending proposals folded in (or, re-executed, the set its
    turn row recorded); the record is kept for the turn to report (``take_folded``). ``counted``: as ``fold_in``'s."""
    replayed = _REPLAY.pop(session_id, None) if session_id else None
    hint, _ = _PENDING.get(), _PENDING.set(None)  # once a gate read: a later load reads the store again
    none_pending = hint is not None and hint == (session_id, False)
    proposals = (replayed if replayed is not None else [] if none_pending
                 else pending_proposals(session_id, document) if session_id else [])
    facts = FactPass(_d(_sections.simulation_state_of(document)))
    document, record = fold_in(document, proposals, counted=counted) if proposals else (document, FoldRecord())
    facts.note(record.changes)
    _FOLDED.set(replace(record, replayed=replayed is not None, session_id=session_id, facts=facts))
    return document


def take_folded() -> FoldRecord:
    """What this turn's load folded in, once: a second turn in the same context starts from nothing."""
    record = _FOLDED.get()
    _FOLDED.set(None)
    if record is None:  # not "or": a record of nothing folded in is false, and still says what the facts were
        record = FoldRecord()
    return record


def settle_folded(work: Any, context: Any, *, campaign_id: str, turn_id: str, revision: int,
                  reported: Mapping[str, Any]) -> dict[str, Any] | None:
    """At commit: mark each proposal the turn folded in or dropped, while still pending (else the commit fails);
    what the turn row records of it, or None when the turn folded nothing in."""
    folded = [row for row in reported.get("folded") or () if isinstance(row, Mapping)]
    dropped = [row for row in reported.get("dropped") or () if isinstance(row, Mapping)]
    if not folded and not dropped:
        return None
    if reported.get("replayed") is True:  # re-executed from the recorded set: nothing in the store to settle
        return {"folded": folded, "dropped": [str(row["proposal_id"]) for row in dropped]}
    work.rpg_proposals.settle(context, campaign_id=campaign_id, turn_id=turn_id, revision=revision,
                              folded=[str(row["proposal_id"]) for row in folded],
                              dropped=[(str(row["proposal_id"]), str(row.get("drop_reason") or "")) for row in dropped])
    return {"folded": folded, "dropped": [str(row["proposal_id"]) for row in dropped]}


__all__ = ["FOLD_IN_OWNERS", "FoldRecord", "fold_at_load", "fold_in", "note_pending", "pending_proposals",
           "record_proposals", "replay_folded",
           "settle_folded", "take_folded"]

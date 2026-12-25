"""Reductions of what a campaign keeps of what happened: interactions, memories, the journal and talk."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_dict as _d
from .changes import (
    ConversationClosed, ConversationHeard, ConversationJoined, StateChange, DialogueExchanged, JournalWritten,
    MemoryNoted, InteractionPresented, InteractionRecorded, InteractionsReplayed, LifecycleRecorded, MapStateProjected,
)
from .left_behind import TURNS_LEFT_BEHIND, closed
from .reduce_writer import _Writer, ChangeRejected

DIALOGUE_EXCHANGES_KEPT = 8


def apply_records(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """What a campaign keeps of what happened: interactions, the map's state, memories, the journal and talk. ``False`` for a change that is not of these."""
    if isinstance(change, MapStateProjected):
        writer.set(("state", "map_state"), copy_state(change.map_state))
        writer.set(("state", "current_location_id"), change.location_id)
        if isinstance(writer.get(("state", "player")), dict):
            writer.set(("state", "player", "location_id"), change.location_id)
    elif isinstance(change, InteractionRecorded):
        _record_interaction(writer, change.event)
    elif isinstance(change, InteractionsReplayed):
        _replay_interactions(writer, change.events)
    elif isinstance(change, LifecycleRecorded):
        _record_lifecycle(writer, change)
    elif isinstance(change, InteractionPresented):
        _present_interaction(writer, change)
    elif isinstance(change, MemoryNoted):
        _note_memory(writer, change)
    elif isinstance(change, JournalWritten):
        writer.set(("runtime_state", "campaign_calendar"), change.calendar)
        writer.set(("runtime_state", "player_journal"), change.journal)
    elif isinstance(change, DialogueExchanged):
        exchanges = [dict(row) for row in writer.get(("simulation_state", "dialogue", "exchanges", change.npc_id)) or ()
                     if isinstance(row, dict)]
        exchanges.append({"player": change.player_line, "npc": change.npc_line,
                          "tick": int(writer.get(("simulation_state", "tick")) or 0),
                          **({"present": list(change.present)} if change.present else {}),
                          **({"look": dict(change.look)} if change.look else {}),
                          **({"small_talk": change.small_talk.model_dump(mode="json")} if change.small_talk else {})})
        writer.set(("simulation_state", "dialogue", "exchanges", change.npc_id), exchanges[-DIALOGUE_EXCHANGES_KEPT:])
        read = writer.get(("simulation_state", "dialogue", "read"))
        if isinstance(read, dict) and read and read.get("npc_id") != change.npc_id:  # that talk is over (powers.md, 6)
            writer.set(("simulation_state", "dialogue", "read"), {})
        writer.set(("runtime_state", "dialogue_focus"), {"target_id": change.npc_id, "target_name": change.name,
                                                         "tick": int(writer.get(("simulation_state", "tick")) or 0)})
    else:
        return False
    return True


def _note_memory(writer: _Writer, change: MemoryNoted) -> None:
    """One memory of the hero (memory.md): it replaces the one of the same kind, subject and event, joins the list as
    its newest, and the list is cut to ``keep``, least important first and, between equals, oldest first (so a new
    memory less important than all those kept is not kept). Only a person who gains a memory has their list cut."""
    path = ("simulation_state", "people_memory", change.npc_id)
    key = (change.kind, change.subject, change.event, str(change.guise.get("look") or ""))
    rows = [dict(row) for row in writer.get(path) or () if isinstance(row, dict)
            and (row.get("kind"), row.get("subject"), row.get("event", ""), str(_d(row.get("guise")).get("look") or "")) != key]
    rows.append({"memory_id": change.memory_id, "day": change.day, "kind": change.kind, "subject": change.subject,
                 "event": change.event, "text": change.text, "importance": change.importance, "status": change.status,
                 **({"assault": True} if change.assault else {}),
                 **({"guise": dict(change.guise)} if change.guise else {}), **({"knew": True} if change.knew else {})})
    if len(rows) > change.keep:
        ranked = sorted(range(len(rows)), key=lambda index: (-int(rows[index].get("importance") or 0), -index))
        kept = set(ranked[: change.keep])
        rows = [row for index, row in enumerate(rows) if index in kept]
    writer.set(path, rows)


_RUNTIME = ("runtime_state",)
TIMELINE_KEPT, RECENT_INTERACTIONS_KEPT, LIFECYCLES_KEPT = 50, 12, 64


def _kept_last(mapping: dict[str, Any], count: int) -> dict[str, Any]:
    return dict(list(mapping.items())[-count:])


def _show_timeline(writer: _Writer, timeline: dict[str, Any], events: list[dict[str, Any]]) -> None:
    """The timeline written with its events, and the recent and last interactions it shows."""
    timeline["events"] = events
    writer.set(_RUNTIME + ("interaction_timeline",), timeline)
    writer.set(_RUNTIME + ("recent_interactions",), copy_state(events[-RECENT_INTERACTIONS_KEPT:]))
    if events:
        writer.set(_RUNTIME + ("last_interaction",), copy_state(events[-1]))


def _record_interaction(writer: _Writer, event: dict[str, Any]) -> None:
    timeline = dict(writer.get(_RUNTIME + ("interaction_timeline",)) or {})
    events = [copy_state(row) for row in timeline.get("events") or () if isinstance(row, dict)]
    events = [*events, copy_state(event)][-TIMELINE_KEPT:]
    timeline.update(format_version=event.get("format_version") or timeline.get("format_version"),
                    last_sequence=event.get("sequence"), state_revision=event.get("state_revision"))
    writer.set(_RUNTIME + ("interaction_seq",), event.get("sequence"))
    writer.set(_RUNTIME + ("state_revision",), event.get("state_revision"))
    if writer.get(_RUNTIME + (TURNS_LEFT_BEHIND,)):
        writer.set(_RUNTIME + (TURNS_LEFT_BEHIND,), closed(
            writer.get(_RUNTIME) or {}, int(event.get("sequence") or 0), int(events[0].get("sequence") or 0)))
    _show_timeline(writer, timeline, events)


def _replay_interactions(writer: _Writer, replayed: list[dict[str, Any]]) -> None:
    timeline = dict(writer.get(_RUNTIME + ("interaction_timeline",)) or {})
    by_id = {str(row.get("interaction_id") or f"sequence:{row.get('sequence')}"): dict(row)
             for row in timeline.get("events") or () if isinstance(row, dict)}
    for row in replayed:
        by_id[str(row.get("interaction_id") or f"sequence:{row.get('sequence')}")] = dict(row)
    events = sorted(by_id.values(), key=lambda row: int(row.get("sequence") or 0))[-TIMELINE_KEPT:]
    last = events[-1] if events else {}
    sequence = int(last.get("sequence") or timeline.get("last_sequence") or 0)
    revision = int(last.get("state_revision") or timeline.get("state_revision") or 0)
    timeline.update(format_version="rpg_interaction_timeline_v1", last_sequence=sequence, state_revision=revision)
    writer.set(_RUNTIME + ("interaction_seq",), max(int(writer.get(_RUNTIME + ("interaction_seq",)) or 0), sequence))
    writer.set(_RUNTIME + ("state_revision",), max(int(writer.get(_RUNTIME + ("state_revision",)) or 0), revision))
    _show_timeline(writer, timeline, events)


def _record_lifecycle(writer: _Writer, change: LifecycleRecorded) -> None:
    lifecycles = dict(writer.get(_RUNTIME + ("interaction_lifecycles",)) or {})
    lifecycles[change.interaction_id] = copy_state(change.lifecycle)
    writer.set(_RUNTIME + ("interaction_lifecycles",), _kept_last(lifecycles, LIFECYCLES_KEPT))
    if change.turn_id:
        by_turn = dict(writer.get(_RUNTIME + ("interaction_id_by_turn",)) or {})
        by_turn[change.turn_id] = change.interaction_id
        writer.set(_RUNTIME + ("interaction_id_by_turn",), _kept_last(by_turn, LIFECYCLES_KEPT))
    timeline = dict(writer.get(_RUNTIME + ("interaction_timeline",)) or {})
    events = []
    for value in raw_events if isinstance(raw_events := timeline.get("events"), list) else ():
        event = dict(value) if isinstance(value, dict) else {}
        if str(event.get("interaction_id") or "") == change.interaction_id:
            event["lifecycle"] = copy_state(change.lifecycle)
            enrichment = change.lifecycle.get("narration_enrichment")
            if isinstance(enrichment, dict) and enrichment:
                event["narration_enrichment"] = dict(enrichment)
        events.append(event)
    _show_timeline(writer, timeline, events)


def _present_interaction(writer: _Writer, change: InteractionPresented) -> None:
    interactions = writer.get(_RUNTIME + ("recent_interactions",))
    if not isinstance(interactions, list) or not interactions:
        raise ChangeRejected("no recent interaction to present")
    rows = [dict(row) if isinstance(row, dict) else row for row in interactions]
    index = next((at for at in range(len(rows) - 1, -1, -1) if isinstance(rows[at], dict) and (
        (change.turn_id and str(rows[at].get("turn_id") or "") == change.turn_id)
        or (change.response_id and str(rows[at].get("narrative_response_id") or "") == change.response_id))),
        len(rows) - 1)
    if not isinstance(rows[index], dict):
        raise ChangeRejected("the recent interaction is no record")
    rows[index] = {**rows[index], **copy_state(change.fields)}
    writer.set(_RUNTIME + ("recent_interactions",), rows)


# -- talk around the hero (docs/rpg/design/ambient-talk.md, section 8) ---------------------------------------------

_TALK = ("simulation_state", "ambient_talk")
_TALK_CHANGES = (ConversationHeard, ConversationJoined, ConversationClosed)
HEARD_KEPT = 300  # the conversations that gave the hero something, kept for the journal's Overheard
RECENT_KEPT = 20  # the closed conversations that gave the hero nothing, kept for it too
SAID_MINUTES = 7 * 24 * 60  # how long a place remembers what was spoken of there
# A conversation's record once it leaves ``open``: what the journal re-reads from (its lists only the writer and
# joining need, while it is open).
RECORD_FIELDS = ("place", "minute", "speakers", "lead_speaker", "kind", "about", "learns", "gist", "pointer", "lead",
                 "hushed")


def _talk_section(writer: _Writer) -> dict[str, Any]:
    held = writer.get(_TALK)
    return dict(held) if isinstance(held, dict) else {}


def talk_record(conversation_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """A conversation's record, as ``heard`` and ``recent`` keep it."""
    return {"id": conversation_id, **{key: copy_state(row[key]) for key in RECORD_FIELDS if key in row}}


def _ambient_talk(writer: _Writer, change: StateChange) -> None:
    talk = _talk_section(writer)
    opened = {key: dict(row) for key, row in dict(talk.get("open") or {}).items() if isinstance(row, dict)}
    if isinstance(change, ConversationHeard):
        if change.conversation_id in opened:
            raise ChangeRejected(f"{change.conversation_id} is open already")
        row = {"place": change.place_id, "minute": change.minute, **copy_state(change.plan)}
        opened[change.conversation_id] = row
        said = {place: {key: minute for key, minute in dict(kept).items()
                        if isinstance(minute, int) and minute > change.minute - SAID_MINUTES}
                for place, kept in dict(talk.get("said") or {}).items() if isinstance(kept, dict)}
        if change.topic_key:
            said[change.place_id] = {**said.get(change.place_id, {}), change.topic_key: change.minute}
        talk["said"] = {place: kept for place, kept in said.items() if kept}
        if not change.banter:
            talk["last"] = {**dict(talk.get("last") or {}), change.place_id: change.minute}
            talk["passed"] = {**dict(talk.get("passed") or {}), change.place_id: dict(change.passed)}
        if row.get("gave") is True:
            heard = [dict(item) for item in talk.get("heard") or () if isinstance(item, dict)]
            talk["heard"] = [*heard, talk_record(change.conversation_id, row)][-HEARD_KEPT:]
    else:
        row = opened.pop(change.conversation_id, None)
        if row is None:
            raise ChangeRejected(f"no open conversation {change.conversation_id}")
        if row.get("gave") is not True:
            recent = [dict(item) for item in talk.get("recent") or () if isinstance(item, dict)]
            talk["recent"] = [*recent, talk_record(change.conversation_id, row)][-RECENT_KEPT:]
    talk["open"] = opened
    writer.set(_TALK, talk)

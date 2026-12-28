"""Reductions of quests and stories: what the game master adds, the story threads, facts, word and directions."""
from __future__ import annotations

from typing import Any

from . import facts_book as _facts_book
from .changes import (
    QuestPlaceReached, QuestProgressed, QUEST_ENDED, ArcActLinked, ArcCandidateDropped, ArcCandidateKept, ArcCrossed,
    ArcDormant, ArcEnded, ArcFaded, ArcFormed, ArcGroundChanged, ArcJobWanted, ArcMerged, ArcProgressed, ArcRecorded,
    ArcResumed, ArcRetitled, ArcRevealed, ArcSequelAnswered, ArcSequelOffered, ArcStalled, ArcStarted, ArcWoke,
    ArcWoven, ARC_SCOPES, ARC_SIDE_THREADS, ARC_UNRESOLVED, GoalAdded, KnowledgeAdded, LeadNoted, LeadUsed, QuestAdded,
    QuestArchived, QuestChapterAdded, SecretAdded, SecretRevealed, QuestStatusChanged, QuestStepCompleted, QuestTimeHeld,
    StateChange,
    BeatAdvanced, DirectionTracked, EntryMet, RumourHeard, RumourSpread, WordMade, WordTransmitted, WordHushed,
    WordHeard, LieExposed, BoastTried, WordDropped, WordCaravansRead, ChallengerMet, PreferenceNoted, DirectionAnswered,
    DirectionGiven, DirectionWithdrawn, SettingsChanged, KNOWING_RANK, FactClaimed, FactLearned, FactSet,
    KnowledgeShared, QuestOffered, StandingChanged, LaterFactSet, LaterFactSettled, DeedCounted,
)

from .reduce_intrigue import _went
from .reduce_layers import _layered_status, _quest_rows, _write_quests
from .reduce_shown import _show_standing, _show_what_has_changed
from .reduce_table import writes
from .reduce_writer import _DIRECTION, _FACTS, _WORD, _WORLD, _Writer, ChangeRejected

_KNOWN = ("simulation_state", "hero_knowledge", "entries")
_SETTINGS = ("simulation_state", "campaign_rules", "settings")
_OF_A_CHAPTER = frozenset({"awaiting_since_minute", "resumes_as", "chapter_held_minutes"})  # gone with the next one
DAYS_KEPT, SCENES_KEPT, WISHES_KEPT = 7, 20, 8  # the game master's counts kept (EV-0)
# The player's directions kept, the standing ones always, then the latest closed (game-master-directions.md).
DIRECTIONS_KEPT = 12
DIRECTIONS_STANDING_STATUSES = frozenset({"waiting", "taken_up", "could_not"})
LEADS_KEPT = 20  # the leads kept, pending and done (dynamic-quests.md, 1)
_LATER = ("simulation_state", "later_facts")
_GOALS = ("simulation_state", "npc_goal_state")
_RUMOURS = ("simulation_state", "active_rumors")
_LAYER = ("simulation_state", "lore_layer", "entries")
RUMOURS_KEPT, WORD_SHOWN = 40, 12  # the rumours a campaign keeps going about, and those heard the sheet shows (EV-4)


def _lead_revision(lead_id: str) -> int:
    """The revision a lead's id holds (``lead:<revision>:<person>``), 0 when it holds none."""
    parts = str(lead_id).split(":")
    return int(parts[1]) if len(parts) > 2 and parts[1].isdigit() else 0


def _add_knowledge(writer: _Writer, npc_id: str, facts: list[dict[str, Any]]) -> None:
    """Facts added to what ``npc_id`` knows (the world model's ``knowledge``), a fact id once."""
    known = [dict(row) for row in writer.get(_WORLD + ("knowledge",)) or () if isinstance(row, dict)]
    entry = next((row for row in known if row.get("npc_id") == npc_id), None)
    if entry is None:
        entry = {"npc_id": npc_id, "facts": []}
        known.append(entry)
    held = [dict(fact) for fact in entry.get("facts") or () if isinstance(fact, dict)]
    ids = {str(fact.get("fact_id") or "") for fact in held}
    entry["facts"] = [*held, *(fact for fact in facts if str(fact.get("fact_id") or "") not in ids)]
    writer.set(_WORLD + ("knowledge",), known)


# Quests, the leads to them, and what a campaign adds to its story.
@writes(QuestStatusChanged)
def _quest_status_changed(writer: _Writer, change: QuestStatusChanged) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    before = rows[index].get("status")
    rows[index] = _layered_status(rows[index], change)
    environment = writer.get(("simulation_state", "environment"))
    minutes = int((environment.get("absolute_minutes") if isinstance(environment, dict) else None) or 0)
    if change.status == "active" and rows[index].get("accepted_at_minute") is None:
        # When it was taken up, on the campaign clock: a quest's deadline runs from here (quests.md).
        rows[index]["accepted_at_minute"] = minutes
    elif change.status == "available" and rows[index].get("offered_at_minute") is None:
        rows[index]["offered_at_minute"] = minutes  # a held story quest offered: its offer lapses a day from here
    elif change.status in QUEST_ENDED:
        rows[index]["ended_at_minute"] = minutes  # when it ended: the next of a pressure's waits a day from here
    elif change.status == "awaiting_chapter":
        rows[index]["awaiting_since_minute"] = minutes  # a story's next chapter is waited for a day from here
        # A set-aside story may reach a chapter's end too (Q-19): its next chapter comes back set aside.
        rows[index]["resumes_as"] = "inactive" if before == "inactive" else "active"
    _went(rows[index], change.look)
    _write_quests(writer, rows)


@writes(QuestAdded)
def _quest_added(writer: _Writer, change: QuestAdded) -> None:
    quests = writer.get(("simulation_state", "quest_state", "quests"))
    rows = [dict(row) for row in quests] if isinstance(quests, list) else []
    if any(change.quest_id in (row.get("quest_id"), row.get("id")) for row in rows):
        raise ChangeRejected(f"{change.quest_id} is already in the log")
    _write_quests(writer, [*rows, {**change.quest, "quest_id": change.quest_id, "status": "held"}])


@writes(QuestChapterAdded)
def _quest_chapter_added(writer: _Writer, change: QuestChapterAdded) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    row = rows[index]
    if int(row.get("chapter") or 1) + 1 != change.chapter:
        raise ChangeRejected(f"{change.quest_id} is not waiting for chapter {change.chapter}")
    environment = writer.get(("simulation_state", "environment"))
    minutes = int((environment.get("absolute_minutes") if isinstance(environment, dict) else None) or 0)
    steps = [*(dict(step) for step in row.get("steps") or ()), *(dict(step) for step in change.steps)]
    resumes = "inactive" if row.get("resumes_as") == "inactive" else "active"
    if row.get("stored_chapters"):  # a director's quest: the chapter folded leaves those still to come
        row = {**row, "stored_chapters": list(row["stored_chapters"])[1:]}
    rows[index] = {**{key: value for key, value in row.items() if key not in _OF_A_CHAPTER},
                   "steps": steps, "chapter": change.chapter, "chapter_started_at_minute": minutes,
                   "status": resumes if row.get("status") == "awaiting_chapter" else row.get("status"),
                   **({"objective": str(change.steps[0].get("summary") or "")} if change.steps else {})}
    _write_quests(writer, rows)


@writes(LeadNoted, LeadUsed)
def _lead_noted(writer: _Writer, change: LeadNoted | LeadUsed) -> None:
    held = dict(writer.get(_DIRECTION) or {})
    leads = {str(key): dict(value) for key, value in dict(held.get("leads") or {}).items() if isinstance(value, dict)}
    if isinstance(change, LeadNoted):
        leads[change.lead_id] = {"npc_id": change.npc_id, "topic": change.topic, "kind": change.kind,
                                 "minute": change.minute, "status": "pending"}
    else:
        if leads.get(change.lead_id, {}).get("status") != "pending":
            raise ChangeRejected(f"no pending lead {change.lead_id}")
        leads[change.lead_id] = {**leads[change.lead_id], "status": change.outcome,
                                 **({"quest_id": change.quest_id} if change.quest_id else {})}
        if change.outcome == "story" and change.day is not None:  # one new story a day (dynamic-quests.md, 6)
            stories = {str(day): int(count) for day, count in dict(held.get("stories") or {}).items()
                       if int(day) > change.day - DAYS_KEPT}
            stories[str(change.day)] = stories.get(str(change.day), 0) + 1
            held["stories"] = stories
    # The newest kept, by the revision a lead's id holds (a stored document's keys are in JSONB order, not age).
    held["leads"] = dict(sorted(leads.items(), key=lambda item: _lead_revision(item[0]))[-LEADS_KEPT:])
    writer.set(_DIRECTION, held)


@writes(SecretAdded, SecretRevealed)
def _secret_added(writer: _Writer, change: SecretAdded | SecretRevealed) -> None:
    person = writer.get(_WORLD + ("npcs", change.npc_id))
    if not isinstance(person, dict):
        raise ChangeRejected(f"no person {change.npc_id}")
    secrets = [str(row) for row in person.get("secrets") or () if row]
    if isinstance(change, SecretAdded):
        writer.set(_WORLD + ("npcs", change.npc_id), {**person, "secrets": [*secrets, change.secret]})
    else:
        if change.secret not in secrets:
            raise ChangeRejected(f"{change.npc_id} keeps no such secret")
        writer.set(_WORLD + ("npcs", change.npc_id),
                   {**person, "secrets": [secret for secret in secrets if secret != change.secret]})
        layered = writer.get(_LAYER + (change.npc_id,))
        if isinstance(layered, dict) and isinstance(layered.get("row"), dict):  # a story's own keeper
            row = layered["row"]
            writer.set(_LAYER + (change.npc_id,), {**layered, "row": {**row, "secrets": [
                str(secret) for secret in row.get("secrets") or () if secret and secret != change.secret]}})
        _add_knowledge(writer, change.npc_id, [{"fact_id": change.fact_id, "text": change.secret,
                                                 "shares": "freely", "topics": [change.quest_id]}])


@writes(GoalAdded)
def _goal_added(writer: _Writer, change: GoalAdded) -> None:
    if not isinstance(writer.get(_WORLD + ("npcs", change.npc_id)), dict):
        raise ChangeRejected(f"no person {change.npc_id}")
    routines = [dict(row) for row in writer.get(_WORLD + ("routines",)) or () if isinstance(row, dict)]
    mine = next((row for row in routines if row.get("npc_id") == change.npc_id), None)
    if mine is None:
        routines.append({"npc_id": change.npc_id, "schedule": [], "goals": [dict(change.goal)]})
    else:
        mine["goals"] = [*(dict(goal) for goal in mine.get("goals") or () if isinstance(goal, dict)), dict(change.goal)]
    writer.set(_WORLD + ("routines",), routines)


@writes(KnowledgeAdded)
def _knowledge_added(writer: _Writer, change: KnowledgeAdded) -> None:
    if not isinstance(writer.get(_WORLD + ("npcs", change.npc_id)), dict):
        raise ChangeRejected(f"no person {change.npc_id}")
    _add_knowledge(writer, change.npc_id, [dict(fact) for fact in change.facts])


@writes(QuestArchived)
def _quest_archived(writer: _Writer, change: QuestArchived) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    rows[index] = {**rows[index], "archived": change.archived}
    _write_quests(writer, rows)


@writes(QuestStepCompleted)
def _quest_step_completed(writer: _Writer, change: QuestStepCompleted) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    progress = dict(rows[index].get("progress") or {})
    branches = list(progress.get("branches") or [])
    if change.branch is not None:
        branches.append({"stage": change.stage - 1, "branch": change.branch})
    rows[index] = {**rows[index], "progress": {**progress, "stage": change.stage, "branches": branches},
                   **({"objective": change.next_objective} if change.next_objective else {})}
    _write_quests(writer, rows)


@writes(QuestProgressed)
def _quest_progressed(writer: _Writer, change: QuestProgressed) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    rows[index] = {**rows[index], "progress": {**dict(rows[index].get("progress") or {}),
                                               "counts": dict(change.counts)}}
    _write_quests(writer, rows)


@writes(QuestTimeHeld)
def _quest_time_held(writer: _Writer, change: QuestTimeHeld) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    rows[index] = {**rows[index], "held_minutes": int(rows[index].get("held_minutes") or 0) + change.minutes,
                   "chapter_held_minutes": int(rows[index].get("chapter_held_minutes") or 0) + change.chapter_minutes}
    _write_quests(writer, rows)


@writes(QuestPlaceReached)
def _quest_place_reached(writer: _Writer, change: QuestPlaceReached) -> None:
    rows, index = _quest_rows(writer, change.quest_id)
    visited = list(rows[index].get("visited_locations") or [])
    if change.location_id not in visited:
        visited.append(change.location_id)
    rows[index] = {**rows[index], "visited_locations": visited}
    _write_quests(writer, rows)


@writes(QuestOffered)
def _quest_offered(writer: _Writer, change: QuestOffered) -> None:
    quests = writer.get(("simulation_state", "quest_state", "quests"))
    offered_before = isinstance(quests, list) and any(
        isinstance(row, dict) and change.quest_id in (row.get("quest_id"), row.get("id")) for row in quests)
    if not offered_before and change.quest:  # a new quest: its row joins the log
        _write_quests(writer, [*(dict(row) for row in quests or ()), {**change.quest, "quest_id": change.quest_id}])
    rows, index = _quest_rows(writer, change.quest_id)
    rows[index] = {**rows[index], "offered_by": change.npc_id, **({"reward": dict(change.reward)} if change.reward else {})}
    _went(rows[index], change.look or {"look": "hero"})  # a new offer is of how the hero goes now
    _write_quests(writer, rows)


# What is known and said: facts, word, rumours, standing, and the game master's directions.
@writes(KnowledgeShared)
def _knowledge_shared(writer: _Writer, change: KnowledgeShared) -> None:
    known = [str(fact) for fact in writer.get(("simulation_state", "dialogue", "known_facts", change.npc_id)) or ()]
    kept = dict(writer.get(("simulation_state", "dialogue", "overheard")) or {})
    heard = [str(fact) for fact in kept.pop(change.npc_id, None) or ()]
    if change.fact_id not in known:
        writer.set(("simulation_state", "dialogue", "known_facts", change.npc_id), [*known, change.fact_id])
        if change.overheard:  # theirs, and never told: they would ask where it came from
            writer.set(("simulation_state", "dialogue", "overheard"),
                       {**kept, change.npc_id: [*heard, change.fact_id]})
    elif not change.overheard and change.fact_id in heard:  # now they have told it themselves
        left = [fact for fact in heard if fact != change.fact_id]
        writer.set(("simulation_state", "dialogue", "overheard"), {**kept, **({change.npc_id: left} if left else {})})


@writes(EntryMet)
def _entry_met(writer: _Writer, change: EntryMet) -> None:
    held = writer.get(_KNOWN + (change.entry_id,))
    if not isinstance(held, dict) or KNOWING_RANK.get(str(held.get("kind") or ""), 0) < KNOWING_RANK[change.kind]:
        writer.set(_KNOWN + (change.entry_id,), {"kind": change.kind,
                                                  "tick": int(writer.get(("simulation_state", "tick")) or 0)})


@writes(BeatAdvanced)
def _beat_advanced(writer: _Writer, change: BeatAdvanced) -> None:
    held = dict(writer.get(_GOALS + (change.person_id, change.goal_id)) or {})
    beats = [str(beat) for beat in held.get("beats") or ()]
    if change.beat in beats:
        raise ChangeRejected(f"{change.person_id} has already reached {change.beat}")
    held["beats"] = [*beats, change.beat]
    at = change.at_minute if change.at_minute is not None else int(
        writer.get(("simulation_state", "environment", "absolute_minutes")) or 0)
    held.update(day=at // 1440, at=at)
    if change.location_id or change.gone:
        # The move's own minute: a later step that moves nobody gives the goal a new date, not the move.
        held.update(location_id=change.location_id, activity=change.activity, gone=change.gone, moved_at=at)
    writer.set(_GOALS + (change.person_id, change.goal_id), held)


@writes(RumourSpread)
def _rumour_spread(writer: _Writer, change: RumourSpread) -> None:
    rumours = [dict(row) for row in writer.get(_RUMOURS) or () if isinstance(row, dict) and row.get("rumour_id")]
    if any(row["rumour_id"] == change.rumour_id for row in rumours):
        raise ChangeRejected(f"the rumour {change.rumour_id} is already about")
    rumours.append({"rumour_id": change.rumour_id, "place_id": change.place_id, "text_id": change.text_id,
                    "text": change.text, "source": change.source, "heard": False,
                    "day": int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0) // 1440})
    writer.set(_RUMOURS, rumours[-RUMOURS_KEPT:])


@writes(RumourHeard)
def _rumour_heard(writer: _Writer, change: RumourHeard) -> None:
    rumours = [dict(row) for row in writer.get(_RUMOURS) or () if isinstance(row, dict) and row.get("rumour_id")]
    if not any(row["rumour_id"] == change.rumour_id for row in rumours):
        raise ChangeRejected(f"no rumour {change.rumour_id} is about")
    writer.set(_RUMOURS, [{**row, "heard": True} if row["rumour_id"] == change.rumour_id else row
                          for row in rumours])
    if isinstance(writer.get(("state",)), dict):
        heard = dict.fromkeys(str(row.get("text") or "") for row in writer.get(_RUMOURS)
                              if row.get("heard") and row.get("text"))  # a rumour told at two places is one
        writer.set(("state", "word_heard"), list(heard)[-WORD_SHOWN:])


@writes(StandingChanged)
def _standing_changed(writer: _Writer, change: StandingChanged) -> None:
    standing = int(writer.get(("simulation_state", "group_standing", change.group_id)) or 0)
    writer.set(("simulation_state", "group_standing", change.group_id),
               max(-100, min(100, standing + change.delta)))
    _show_standing(writer)


@writes(DirectionTracked)
def _direction_tracked(writer: _Writer, change: DirectionTracked) -> None:
    held = dict(writer.get(_DIRECTION) or {})
    held["last_event_turn"] = max(int(held.get("last_event_turn") or 0), change.last_event_turn)
    if change.day is not None:
        events = {str(day): int(count) for day, count in dict(held.get("events") or {}).items()
                  if int(day) > change.day - DAYS_KEPT}
        events[str(change.day)] = events.get(str(change.day), 0) + 1
        held["events"] = events
    if change.scene_left:
        held["complications"] = {}
    if change.complication_scene:
        scenes = dict(held.get("complications") or {})
        scenes[change.complication_scene] = int(scenes.get(change.complication_scene) or 0) + 1
        held["complications"] = dict(list(scenes.items())[-SCENES_KEPT:])
    for key in ("idle_run", "last_peak_turn", "last_peak_kind"):
        if (value := getattr(change, key)) is not None:
            held[key] = value
    writer.set(_DIRECTION, held)


@writes(PreferenceNoted)
def _preference_noted(writer: _Writer, change: PreferenceNoted) -> None:
    held = dict(writer.get(_DIRECTION) or {})
    kept = [row for row in held.get("wishes") or () if isinstance(row, dict) and row.get("kind") != change.kind]
    writer.set(_DIRECTION, {**held, "wishes": [*kept, {"kind": change.kind, "value": change.value}][-WISHES_KEPT:]})


@writes(DirectionGiven)
def _direction_given(writer: _Writer, change: DirectionGiven) -> None:
    held = dict(writer.get(_DIRECTION) or {})
    rows = [dict(row) for row in held.get("directions") or () if isinstance(row, dict)]
    if any(row.get("id") == change.direction_id for row in rows):
        raise ChangeRejected(f"direction {change.direction_id} is already given")
    rows.append({"id": change.direction_id, "text": change.text, "given_turn": change.turn, "status": "waiting"})
    closed = [row for row in rows if row.get("status") not in DIRECTIONS_STANDING_STATUSES]
    dropped = {id(row) for row in closed[:max(0, len(rows) - DIRECTIONS_KEPT)]}
    writer.set(_DIRECTION, {**held, "directions": [row for row in rows if id(row) not in dropped]})


@writes(DirectionWithdrawn, DirectionAnswered)
def _direction_withdrawn(writer: _Writer, change: DirectionWithdrawn | DirectionAnswered) -> None:
    held = dict(writer.get(_DIRECTION) or {})
    rows = [dict(row) for row in held.get("directions") or () if isinstance(row, dict)]
    row = next((row for row in rows if row.get("id") == change.direction_id), None)
    if row is None or row.get("status") not in DIRECTIONS_STANDING_STATUSES:
        raise ChangeRejected(f"direction {change.direction_id} does not stand")
    if isinstance(change, DirectionWithdrawn):
        row["status"] = "withdrawn"
    else:
        row["status"] = change.status
        row["reason"] = change.reason
        if change.status != "could_not":
            row["taken_turn"] = change.turn
    writer.set(_DIRECTION, {**held, "directions": rows})


@writes(SettingsChanged)
def _settings_changed(writer: _Writer, change: SettingsChanged) -> None:
    """The player's settings (settings.md): the ones named, the rest stand."""
    writer.set(_SETTINGS, {**dict(writer.get(_SETTINGS) or {}), **change.settings})


@writes(FactSet, FactClaimed, FactLearned, LaterFactSet, LaterFactSettled, DeedCounted)
def _fact(writer: _Writer, change: FactSet | FactClaimed | FactLearned | LaterFactSet | LaterFactSettled | DeedCounted) -> None:
    """A world fact written, claimed or learned, and a later one waiting or settled (delayed-consequences.md): every
    write takes the campaign's next number, but a landing, which brings its deed's own."""
    try:
        if isinstance(change, (LaterFactSet, LaterFactSettled, DeedCounted)):
            writer.set(_LATER, _facts_book.apply(writer.get(_LATER) or {}, change))
            return
        held = writer.get(_FACTS + (change.fact_id,))
        if isinstance(change, FactLearned):
            word = writer.get(_WORD + ("words", change.word_id)) if change.word_id else None
            row = _facts_book.learned(held, change, word)
        else:
            order = change.order
            if order is None:
                order = _facts_book.next_order(writer.get(_LATER))
                writer.set(_LATER + (_facts_book.ORDER,), order)
            row = _facts_book.written(held, change, order=order, tick=int(writer.get(("simulation_state", "tick")) or 0))
    except _facts_book.FactsRefused as error:
        raise ChangeRejected(str(error)) from error
    if row != held:
        writer.set(_FACTS + (change.fact_id,), row)
        _show_what_has_changed(writer)


_WORD_CHANGES = (WordMade, WordTransmitted, WordHushed, WordHeard, LieExposed, BoastTried, WordDropped,
                 ChallengerMet, WordCaravansRead)


def _word_part(writer: _Writer, key: str) -> dict[str, Any]:
    held = writer.get(_WORD + (key,))
    return dict(held) if isinstance(held, dict) else {}


@writes(*_WORD_CHANGES)
def _word(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    """A word change (news-and-reputation.md, section 13): the ``word`` section's, and for a hearing the sheet's
    word heard besides."""
    words = _word_part(writer, "words")
    if isinstance(change, WordMade):
        word_id = str(change.word.get("id") or "")
        if not word_id or word_id in words:
            raise ChangeRejected(f"the word {word_id or '(none)'} is already made")
        writer.set(_WORD + ("words", word_id), {
            "transmissions": [], **_facts_book.carried(change.word, writer.get(_FACTS))})
        if change.held:
            writer.set(_WORD + ("held", word_id), dict(change.held))
        if change.due:
            writer.set(_WORD + ("due", word_id), [dict(row) for row in change.due])
    elif isinstance(change, WordTransmitted):
        word = words.get(change.word_id)
        if not isinstance(word, dict):
            raise ChangeRejected(f"no word {change.word_id}")
        sent = [*[dict(row) for row in word.get("transmissions") or () if isinstance(row, dict)], dict(change.transmission)]
        writer.set(_WORD + ("words", change.word_id, "transmissions"), sent)
        if change.released == "held":
            writer.set(_WORD + ("held",), {key: row for key, row in _word_part(writer, "held").items()
                                           if key != change.word_id})
        elif change.released == "due":
            origin, day = change.transmission.get("origin"), change.transmission.get("day")
            due = _word_part(writer, "due")
            left = [row for row in due.get(change.word_id) or () if isinstance(row, dict)
                    and (row.get("settlement") != origin or row.get("day") != day)]
            writer.set(_WORD + ("due",), {key: (left if key == change.word_id else rows) for key, rows in due.items()
                                          if key != change.word_id or left})
    elif isinstance(change, WordHushed):
        held = _word_part(writer, "held")
        if change.word_id not in held:
            raise ChangeRejected(f"the word {change.word_id} is not held")
        writer.set(_WORD + ("held",), {key: row for key, row in held.items() if key != change.word_id})
    elif isinstance(change, WordHeard):
        if change.word_id not in words:
            raise ChangeRejected(f"no word {change.word_id}")
        writer.set(_WORD + ("heard", change.word_id), {"band": change.band, "named": change.named, "day": change.day,
                                                       "settlement": change.settlement, "how": change.how})
        if change.line and isinstance(writer.get(("state",)), dict):
            shown = [str(line) for line in writer.get(("state", "word_heard")) or () if str(line) != change.line]
            writer.set(("state", "word_heard"), [*shown, change.line][-WORD_SHOWN:])
    elif isinstance(change, LieExposed):
        exposed = _word_part(writer, "exposed")
        held = dict(exposed.get(change.lie_id) or {})
        if change.settlement in held and int(held[change.settlement]) <= change.day:
            raise ChangeRejected(f"{change.lie_id} is exposed at {change.settlement} already")
        writer.set(_WORD + ("exposed", change.lie_id), {**held, change.settlement: change.day})
    elif isinstance(change, BoastTried):
        tried = [str(place) for place in _word_part(writer, "tried").get(change.word_id) or ()]
        if change.settlement in tried:
            raise ChangeRejected(f"a boast of {change.word_id} was tried at {change.settlement} already")
        writer.set(_WORD + ("tried", change.word_id), [*tried, change.settlement])
    elif isinstance(change, ChallengerMet):
        met = [day for day in writer.get(_WORD + ("challenged",)) or () if isinstance(day, int)]
        writer.set(_WORD + ("challenged",), [*met, change.day][-4:])
    elif isinstance(change, WordCaravansRead):
        cargo = {key: row for key, row in _word_part(writer, "cargo").items() if key not in set(change.cleared)}
        cargo.update({key: dict(row) for key, row in change.taken.items()})
        writer.set(_WORD + ("brought_through",), change.through)
        writer.set(_WORD + ("cargo",), {key: cargo[key] for key in sorted(cargo)})
    elif isinstance(change, WordDropped):
        gone = set(change.word_ids)
        for key in ("words", "heard", "held", "due", "tried"):
            part = _word_part(writer, key)
            if gone & set(part):
                writer.set(_WORD + (key,), {word_id: row for word_id, row in part.items() if word_id not in gone})


# -- story threads (docs/rpg/design/main-story.md) ----------------------------------------------------------------

_ARC = ("simulation_state", "arc")
ARC_CANDIDATES_KEPT, ARC_RECORD_KEPT = 3, 200  # the newest growths waiting for a slot (section 7); a thread's record
ARC_GROUND_MOST = 10
_ARC_CHANGES = (ArcStarted, ArcFormed, ArcActLinked, ArcRevealed, ArcRetitled, ArcProgressed, ArcGroundChanged,
                ArcRecorded, ArcJobWanted, ArcWoven, ArcCrossed, ArcMerged, ArcCandidateKept, ArcCandidateDropped,
                ArcStalled, ArcResumed, ArcDormant, ArcWoke, ArcFaded, ArcEnded, ArcSequelOffered, ArcSequelAnswered)
_ARC_UNRESOLVED = ARC_UNRESOLVED


def _arc_threads(writer: _Writer) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    held = dict(writer.get(_ARC) or {})
    return held, [dict(row) for row in held.get("threads") or () if isinstance(row, dict)]


def _arc_thread(rows: list[dict[str, Any]], thread_id: str) -> dict[str, Any]:
    row = next((row for row in rows if row.get("id") == thread_id), None)
    if row is None:
        raise ChangeRejected(f"no story thread {thread_id}")
    return row


def _arc_note(row: dict[str, Any], entry: dict[str, Any]) -> None:
    row["record"] = [*(dict(item) for item in row.get("record") or () if isinstance(item, dict)), entry][-ARC_RECORD_KEPT:]


def _arc_done(row: dict[str, Any], *jobs: str) -> None:
    """The jobs a thread no longer waits for."""
    wanted = {str(key): value for key, value in dict(row.get("wanted") or {}).items() if key not in jobs}
    if wanted:
        row["wanted"] = wanted
    else:
        row.pop("wanted", None)


@writes(*_ARC_CHANGES)
def _arc(writer: _Writer, change: StateChange) -> None:  # noqa: C901 - one branch per change type
    """A story thread's change: the ``arc`` section is these changes' alone (main-story.md, State section)."""
    held, rows = _arc_threads(writer)
    if isinstance(change, (ArcCandidateKept, ArcCandidateDropped)):
        candidates = [dict(row) for row in held.get("candidates") or () if isinstance(row, dict)]
        if isinstance(change, ArcCandidateKept):
            quest_id = str(change.candidate.get("quest_id") or "")
            candidates = [*(row for row in candidates if row.get("quest_id") != quest_id), dict(change.candidate)]
        else:
            quest_id = change.quest_id
            candidates = [row for row in candidates if row.get("quest_id") != quest_id]
        # A growth answered (kept, or dropped) no longer waits.
        growing = {str(key): dict(value) for key, value in dict(held.get("growing") or {}).items()
                   if isinstance(value, dict) and value.get("quest_id") != quest_id}
        writer.set(_ARC, {**held, "threads": rows, "candidates": candidates[-ARC_CANDIDATES_KEPT:],
                          **({"growing": growing} if "growing" in held else {})})
        return
    if isinstance(change, ArcJobWanted) and change.job == "grow":  # a growth: the thread it would be does not exist yet
        growing = {str(key): dict(value) for key, value in dict(held.get("growing") or {}).items()}
        growing[change.thread_id] = {"job": "grow", "revision": change.revision, "since_minute": change.minute,
                                     "quest_id": change.quest_id}
        writer.set(_ARC, {**held, "threads": rows, "growing": growing})
        return
    if isinstance(change, ArcStarted):
        if any(row.get("id") == change.thread_id for row in rows):
            raise ChangeRejected(f"story thread {change.thread_id} is already begun")
        main = change.thread.get("main") is True
        if main and any(row.get("main") is True and row.get("status") in _ARC_UNRESOLVED for row in rows):
            raise ChangeRejected("a campaign has one main story at a time")
        if not main and sum(1 for row in rows if row.get("main") is not True
                            and row.get("status") in _ARC_UNRESOLVED) >= ARC_SIDE_THREADS:
            raise ChangeRejected(f"at most {ARC_SIDE_THREADS} story threads beside the main one (Q-111)")
        status = "forming" if change.thread.get("status") == "forming" else "running"
        rows.append({**dict(change.thread), "id": change.thread_id, "source": change.source, "main": main,
                     "status": status, "ground": 0, "moves_fired": [], "revealed": [], "record": [], "acts": [],
                     "notes": [str(note) for note in change.thread.get("notes") or ()][:3]})
        growing = {str(key): value for key, value in dict(held.get("growing") or {}).items() if key != change.thread_id}
        writer.set(_ARC, {**held, "threads": rows, "candidates": list(held.get("candidates") or []),
                          **({"growing": growing} if "growing" in held else {})})
        return
    if isinstance(change, ArcCrossed):
        for thread_id in change.thread_ids:
            _arc_note(_arc_thread(rows, thread_id), {"kind": "crossing", "threads": list(change.thread_ids),
                                                     "through": change.through, "quest_id": change.quest_id,
                                                     "changes": list(change.changes)})
        writer.set(_ARC, {**held, "threads": rows})
        return
    if isinstance(change, ArcMerged):
        merged, into = _arc_thread(rows, change.from_thread), _arc_thread(rows, change.into)
        merged.update(status="merged", merged_into=change.into)
        for key in ("wanted", "act", "failed_days", "stalled_since", "refused"):  # as an ended thread drops them
            merged.pop(key, None)
        _arc_note(into, {"kind": "merge", "from": change.from_thread, "quest_id": change.quest_id})
        writer.set(_ARC, {**held, "threads": rows})
        return
    row = _arc_thread(rows, change.thread_id)  # type: ignore[attr-defined]
    if isinstance(change, ArcFormed):
        if row.get("status") != "forming":
            raise ChangeRejected(f"story thread {change.thread_id} is not forming")
        row.update(status="running", throughline=dict(change.throughline),
                   notes=[str(note) for note in change.notes][:3])
    elif isinstance(change, ArcActLinked):
        if change.scope not in ARC_SCOPES:
            raise ChangeRejected(f"no scope {change.scope}")
        established = str(row.get("scope") or "")
        rank = ARC_SCOPES.index(established) if established in ARC_SCOPES else -1
        row["scope"] = change.scope if ARC_SCOPES.index(change.scope) > rank else established
        acts = [dict(item) for item in row.get("acts") or () if isinstance(item, dict)]
        acts = [item for item in acts if not (change.replaces and int(item.get("act") or 0) == change.act)]
        row["acts"] = [*acts, {"quest_id": change.quest_id, "act": change.act, "scope": change.scope,
                               "title": change.title, "cast": list(change.cast), "places": list(change.places),
                               **({"finale": True} if change.finale else {})}]
        row["act"] = {"quest_id": change.quest_id, "number": change.act, "last_progress_minute": None}
        row["notes"] = [str(note) for note in change.notes][:3]
        row.pop("refused", None)
        _arc_done(row, "act", "start", "sequel")
    elif isinstance(change, ArcRevealed):
        row["revealed"] = list(dict.fromkeys([*(str(part) for part in row.get("revealed") or ()), change.part]))
        if change.part == "link":
            row["link"] = change.link
            if change.title and not row.get("title"):
                row["title"] = change.title
    elif isinstance(change, ArcRetitled):
        if row.get("title") and row.get("title") != change.title:
            row["title_history"] = [*(str(title) for title in row.get("title_history") or ()), str(row["title"])]
        row["title"] = change.title
    elif isinstance(change, ArcProgressed):
        act = dict(row.get("act") or {})
        if act:
            row["act"] = {**act, "last_progress_minute": change.minute}
        row.pop("clock_minute", None)
    elif isinstance(change, ArcGroundChanged):
        row["ground"] = max(0, min(ARC_GROUND_MOST, int(row.get("ground") or 0) + change.delta))
        row["moves_fired"] = sorted({*(int(mark) for mark in row.get("moves_fired") or ()), *change.fired})
        if change.clock:
            row["clock_minute"] = change.minute
        if change.at_cap_since is None:
            row.pop("at_cap_since", None)
        else:
            row["at_cap_since"] = change.at_cap_since
    elif isinstance(change, ArcRecorded):
        entry = dict(change.entry)
        _arc_note(row, entry)
        act = dict(row.get("act") or {})
        if entry.get("kind") in {"act", "interruption"} and act.get("quest_id") == entry.get("quest_id"):
            row.pop("act", None)  # the act is over: the thread points at no ended act
        if entry.get("kind") == "move":
            _arc_done(row, "move")
    elif isinstance(change, ArcJobWanted):
        wanted = {str(key): dict(value) for key, value in dict(row.get("wanted") or {}).items() if isinstance(value, dict)}
        wanted[change.job] = {"act": change.act, "revision": change.revision, "since_minute": change.minute,
                              **({"quest_id": change.quest_id} if change.quest_id else {})}
        row["wanted"] = wanted
    elif isinstance(change, ArcWoven):
        row["woven"] = list(dict.fromkeys([*(str(item) for item in row.get("woven") or ()), change.quest_id]))
    elif isinstance(change, ArcStalled):
        row.update(status="stalled", failed_days=change.failed_days)
        row.setdefault("stalled_since", change.minute)
        if change.refused:  # why the last try was refused, until an act is written
            row["refused"] = change.refused
        else:
            row.pop("refused", None)
    elif isinstance(change, ArcResumed):
        if row.get("status") == "stalled":
            row["status"] = "running" if row.get("throughline") else "forming"
        row.pop("let_go_offered", None)
        row.pop("failed_days", None)
        row.pop("stalled_since", None)
        row.pop("refused", None)
    elif isinstance(change, ArcDormant):
        row.update(status="dormant", dormant_until=dict(change.until), dormant_since=change.minute)
        row.pop("at_cap_since", None)  # dormancy stops the neglect count (section 7)
    elif isinstance(change, ArcWoke):
        if row.get("status") != "dormant":
            raise ChangeRejected(f"story thread {change.thread_id} is not asleep")
        row["status"] = "running"
        row.pop("dormant_until", None)
        row.pop("dormant_since", None)
    elif isinstance(change, (ArcFaded, ArcEnded)):
        if row.get("status") not in _ARC_UNRESOLVED:
            raise ChangeRejected(f"story thread {change.thread_id} has ended already")
        if isinstance(change, ArcFaded):
            row.update(status="faded", faded=change.reason)
        else:
            row.update(status=change.outcome, ending=change.ending)
        for key in ("act", "failed_days", "stalled_since", "refused", "dormant_until", "dormant_since"):
            row.pop(key, None)
        # A move still pending ends with its story; the loss (asked after its ``ArcEnded``) and a sequel may still come.
        _arc_done(row, "act", "start", "grow", "move")
    elif isinstance(change, ArcSequelOffered):
        if row.get("main") is not True or row.get("status") not in {"resolved", "lost"}:
            raise ChangeRejected("a sequel follows an ended main story")
        row["sequel"] = {"offered": change.offer, "throughline": dict(change.sequel), "answered": None}
        _arc_done(row, "sequel")
    elif isinstance(change, ArcSequelAnswered):
        sequel = dict(row.get("sequel") or {})
        if not sequel.get("offered") or sequel.get("answered"):
            raise ChangeRejected("no sequel waits for an answer")
        row["sequel"] = {**sequel, "answered": change.answer}
    writer.set(_ARC, {**held, "threads": rows})

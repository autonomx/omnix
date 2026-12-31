"""A story thread's clock, and its daily step (docs/rpg/design/main-story.md, 4 and 7). Pure.

The force of each thread has ground, 0 to 10. While its act is open (offered or taken up) and no stage of it has
completed for the Story pace's interval, the force gains 1 (``arc_day``, the world tick's daily step). Ground first
reaching 3, 6 and 9 asks the move writer for a move (``fold_move``); below National, or for any side thread, ground
stops at 8 (Q-107, Q-113); a main thread from National up is lost at 10. The daily step also retries a stalled
thread's job, lets a sleeping side thread fade after 30 days (a main thread's next act is written then instead),
lets a side thread neglected at 8 for 14 days fade, writes an author's act 1 when the prologue has run 7 days, and
drops the growths kept too long.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import given_int as _given_int, safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ArcCandidateDropped, ArcEnded, ArcFaded, ArcGroundChanged, ArcJobWanted, ArcRecorded, ArcStalled, ArcWoke,
    FactEffectsAdded, StateChange,
)
from app.apps.rpg.foundation.state import arc_book as _threads
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.foundation.state.reads import clock as _now
from app.apps.rpg.rules import later, story_moves as moves
from app.apps.rpg.rules.direction import BREATH, breathing
from app.apps.rpg.rules.quest import story as _story, story_package as _package
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.settings import NEVER, story_pace_days
from app.apps.rpg.rules.word.travel import nearest_settlement

MINUTES_PER_DAY = _threads.MINUTES_PER_DAY


def stalled(simulation: Mapping[str, Any], row: Mapping[str, Any], *, refused: str = "") -> list[StateChange]:
    """A thread whose writing job failed (section 3): stalled, its clock still, one more failed day counted, and why
    the checks refused what was written, for the next try: the last three tries' reasons, so a mistake mended once
    is not made again for the next one (the 2026-12-09 finale gate). A call that failed (no reason) keeps them."""
    reason = refused.replace(REASONS_APART, " / ")[:380]  # a quoted title's own " | " splits no reason
    reasons = [kept for kept in _s(row.get("refused")).split(REASONS_APART) if kept and kept != reason]
    kept = REASONS_APART.join([*reasons, reason][-3:] if reason else reasons[-3:])
    return [ArcStalled(thread_id=_s(row.get("id")), failed_days=int(row.get("failed_days") or 0) + 1,
                       minute=_now(simulation), refused=kept[-1200:])]


REASONS_APART = " | "  # between a stalled thread's kept reasons


def ground_changes(row: Mapping[str, Any], delta: int, *, minute: int, reason: str, revision: int,
                   clock: bool = False) -> list[StateChange]:
    """The force's ground moved by ``delta`` (held to 0 and the thread's cap): the thresholds it reaches for the first
    time ask for a move; a main thread from National up reaching 10 is lost (section 4)."""
    thread_id = _s(row.get("id"))
    ground, most = int(row.get("ground") or 0), _threads.cap(row)
    after = max(0, min(most, ground + delta))
    if after == ground and not clock:
        return []
    fired_before = {int(mark) for mark in _l(row.get("moves_fired"))}
    fired = [mark for mark in _threads.MOVES_AT if ground < mark <= after and mark not in fired_before]
    since = row.get("at_cap_since")
    at_cap = (since if since is not None and ground >= most else minute) if after >= _threads.SIDE_CAP else None
    changes: list[StateChange] = [ArcGroundChanged(thread_id=thread_id, delta=after - ground, reason=reason[:80],
                                                   fired=fired, at_cap_since=at_cap, minute=minute, clock=clock)]
    if fired:
        changes.append(ArcJobWanted(thread_id=thread_id, job="move", act=max(fired), revision=revision, minute=minute))
    if row.get("main") is True and after >= _threads.LOSS:
        # The force wins (Q-107): the loss is the move writer's last call; a sequel may follow (section 6).
        changes += [ArcEnded(thread_id=thread_id, outcome="lost", ending="The story was lost."),
                    ArcJobWanted(thread_id=thread_id, job="move", act=_threads.LOSS, revision=revision, minute=minute),
                    ArcJobWanted(thread_id=thread_id, job="sequel", act=0, revision=revision, minute=minute)]
    return changes


def _gained(simulation: Mapping[str, Any], row: Mapping[str, Any], after: int, revision: int) -> list[StateChange]:
    """The clock (section 4): +1 for each pace interval an open act went without a stage completed. Between acts,
    while the next is written or held before its offer, it does not run."""
    days = story_pace_days(simulation)
    act = _threads.current_act(row)
    quest = _threads.quest_row(simulation, _s(act.get("quest_id")))
    if days >= NEVER or _s(row.get("status")) != "running" or _s(quest.get("status")) not in _threads.OPEN_ACT:
        return []
    offered = quest.get("offered_at_minute") if quest.get("offered_at_minute") is not None else quest.get("added_at_minute")
    anchor = max(int(act.get("last_progress_minute") or 0), int(offered or 0), int(row.get("clock_minute") or 0))
    interval = days * MINUTES_PER_DAY
    gains = (after - anchor) // interval
    if gains <= 0:
        return []
    return ground_changes(row, min(gains, 10), minute=anchor + gains * interval, reason="clock", revision=revision,
                          clock=True)


def _retry(row: Mapping[str, Any], now: int, revision: int) -> list[StateChange]:
    """A stalled thread's job asked again, once a campaign day (section 3)."""
    wanted = _d(row.get("wanted"))
    job = "start" if "start" in wanted else "act" if "act" in wanted else ""
    if not job:
        return []
    asked = _d(wanted[job])
    if int(asked.get("since_minute") or 0) // MINUTES_PER_DAY >= now // MINUTES_PER_DAY:
        return []
    return [ArcJobWanted(thread_id=_s(row.get("id")), job=job, act=int(asked.get("act") or 0), revision=revision,  # type: ignore[arg-type]
                         minute=now)]


def _reasked(row: Mapping[str, Any], now: int, revision: int) -> list[StateChange]:
    """A job a thread has waited a whole campaign day for, asked again under this turn's revision, so under a new key.
    It covers a job lost to an undone turn (its key used, its proposal gone) and a sequel the model failed to write: a
    model failure never costs the player a story (Q-115). A job still running when it is asked again folds nothing,
    since its revision is no longer the one the thread waits for."""
    changes: list[StateChange] = []
    for job, asked in _d(row.get("wanted")).items():
        asked = _d(asked)
        stale = now >= int(asked.get("since_minute") or 0) + MINUTES_PER_DAY
        if job not in {"act", "start", "move", "sequel"} or int(asked.get("revision") or 0) == revision or not stale:
            continue
        changes.append(ArcJobWanted(thread_id=_s(row.get("id")), job=job, act=int(asked.get("act") or 0),  # type: ignore[arg-type]
                                    revision=revision, minute=now))
    return changes


def prologue_over(simulation: Mapping[str, Any], row: Mapping[str, Any], now: int) -> bool:
    """An author's arc writes its act 1 when the last opening quest ends, however it ends, or 7 days after the
    campaign started, whichever comes first (section 1). A deep quest taken up again after its first ending has ended
    all the same: that ending was the prologue's (deep-quests.md, section 7)."""
    if _threads.act_number(row) or _d(row.get("wanted")).get("act") or _s(row.get("source")) != "author":
        return False
    opening = [_s(quest) for quest in _l(row.get("opening")) if _s(quest)]
    started = int(row.get("started_minute") or 0)
    if now >= started + _threads.PROLOGUE_DAYS * MINUTES_PER_DAY:
        return True
    rows = [_threads.quest_row(simulation, quest) for quest in opening]
    return all(row.get("finished") is True or _s(row.get("status")) in {"completed", "failed", "abandoned", "expired"}
               for row in rows)


def arc_day(simulation: Mapping[str, Any], *, before: int, after: int, revision: int) -> tuple[list[StateChange], list[str]]:
    """The threads' daily step, on each campaign day the world tick crosses."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for row in _threads.threads(simulation):
        if row.get("main") is True and _s(row.get("status")) in {"resolved", "lost"}:
            changes += _reasked(row, after, revision)  # its last move (the loss), its sequel
    for row in _threads.unresolved(simulation):
        thread_id, status = _s(row.get("id")), _s(row.get("status"))
        if status == "stalled":
            changes += _retry(row, after, revision)
            continue
        if status in {"running", "forming"}:
            changes += _reasked(row, after, revision)
        if status == "dormant":
            if after >= int(row.get("dormant_since") or 0) + _threads.DORMANT_DAYS * MINUTES_PER_DAY:
                if row.get("main") is True:  # a main thread never fades this way: its next act comes anyway
                    changes += [ArcWoke(thread_id=thread_id),
                                ArcJobWanted(thread_id=thread_id, job="act", act=_threads.act_number(row) + 1,
                                             revision=revision, minute=after)]
                else:
                    changes.append(ArcFaded(thread_id=thread_id, reason="dormant_expired"))
            continue
        if status == "running" and prologue_over(simulation, row, after):
            changes.append(ArcJobWanted(thread_id=thread_id, job="act", act=1, revision=revision, minute=after))
        gained = _gained(simulation, row, after, revision)
        changes += gained
        if row.get("main") is not True and status == "running":
            changes += _neglected(simulation, row, gained, after)
    changes += _stale_candidates(simulation, after)
    return changes, lines


def _neglected(simulation: Mapping[str, Any], row: Mapping[str, Any], gained: list[StateChange],
               now: int) -> list[StateChange]:
    """A side thread whose ground has stood at 8 for 14 days with no stage of its act completed fades (section 7);
    its moves stay in the world. The 14 days count from the latest of: ground reaching 8, a stage of the act
    completing, and the act's offer, so a stage done at the cap, or a fresh act, starts them again. With no open act
    (one being written, or held before its offer) nothing is neglected."""
    since = row.get("at_cap_since")
    for change in gained:
        if isinstance(change, ArcGroundChanged):
            since = change.at_cap_since
    act = _threads.current_act(row)
    quest = _threads.quest_row(simulation, _s(act.get("quest_id")))
    if since is None or not act or _s(quest.get("status")) not in _threads.OPEN_ACT:
        return []
    offered = quest.get("offered_at_minute") if quest.get("offered_at_minute") is not None else quest.get("added_at_minute")
    anchor = max(int(since), int(act.get("last_progress_minute") or 0), int(offered or 0))
    if now < anchor + _threads.NEGLECT_DAYS * MINUTES_PER_DAY:
        return []
    return [ArcRecorded(thread_id=_s(row.get("id")), entry={"kind": "faded", "reason": "neglected", "minute": now}),
            ArcFaded(thread_id=_s(row.get("id")), reason="neglected")]


def _stale_candidates(simulation: Mapping[str, Any], now: int) -> list[StateChange]:
    """A growth kept more than 30 days, or whose people or places are gone, is dropped (section 7)."""
    world = _d(_sections.world_model_of(simulation))
    known = set(_d(world.get("npcs"))) | set(_d(world.get("locations")))
    dropped: list[StateChange] = []
    for growing in map(_d, _d(_threads.arc_of(simulation).get("growing")).values()):  # a growth never answered
        if now >= int(growing.get("since_minute") or 0) + MINUTES_PER_DAY:
            dropped.append(ArcCandidateDropped(quest_id=_s(growing.get("quest_id"))))
    for candidate in _threads.candidates(simulation):
        old = now > int(candidate.get("kept_at_minute") or 0) + _threads.CANDIDATE_DAYS * MINUTES_PER_DAY
        gone = any(_s(entry) not in known for entry in _l(candidate.get("needs")))
        if old or gone:
            dropped.append(ArcCandidateDropped(quest_id=_s(candidate.get("quest_id"))))
    return dropped


# -- a force move (section 4) ----------------------------------------------------------------------------------------

MOVE_EFFECTS_MOST = 3


def fold_move(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A force move (``gm_arc_move``): a fact the force sets, with fact effects of the kinds the scope table names and
    the established scope allows, and a rumour of it; never closing an act, moving a protected person or touching the
    hero. Folded in, it goes into the record; the loss (ground 10) is its thread's last."""
    from app.apps.rpg.foundation.state.proposals import refused
    from app.apps.rpg.rules.arc.acts import effect_scope
    from app.apps.rpg.rules.direction import protected

    simulation = _d(_sections.simulation_state_of(document))
    row = _threads.thread(simulation, _s(payload.get("thread_id")))
    wanted = _d(_d((row or {}).get("wanted")).get("move"))
    revision = _given_int(payload.get("revision"), -1)
    at = int(wanted.get("act") or 0)
    # An ended thread's only move is its loss: a move still pending when the story ended never lands after it.
    after_its_end = row is not None and _s(row.get("status")) not in _threads.UNRESOLVED and at < _threads.LOSS
    if row is None or not wanted or revision != int(wanted.get("revision") or 0) \
            or int(payload.get("at") or 0) != at or after_its_end:
        return refused("no force move is waited for, or it was asked for in another timeline")
    thread_id = _s(row["id"])
    move = _d(payload.get("move"))
    rumour = _package.text_of(move.get("rumour"), 300)
    name = _s(move.get("fact"))
    if payload.get("failed") is True or not rumour or not _package.LOCAL_FACT.match(name):
        return Folded([ArcRecorded(thread_id=thread_id, entry={"kind": "move", "at": int(wanted.get("act") or 0),
                                                               "failed": True})])
    if breathing(simulation, _sections.played_turns_of(document) + 1):
        # Held, not failed: the thread still waits for its move, and asks for it again a campaign day on (_reasked).
        return refused(BREATH)
    try:
        package = _package.Package(document, f"arc-move:{thread_id}:{revision}")
        guarded = protected(simulation)
        effects: list[dict[str, Any]] = []
        for raw in map(_d, _l(move.get("effects"))[:MOVE_EFFECTS_MOST]):
            effect: dict[str, Any] | None
            if isinstance(raw.get("quest"), Mapping) and _s(_d(raw["quest"]).get("closes")):
                closing = _s(_d(raw["quest"]).get("closes"))
                if _threads.thread_of_quest(simulation, closing) is not None:
                    raise _package.Refused("a force move never closes an act (Q-120)")
            if isinstance(raw.get("whereabouts"), Mapping):
                moved = _d(raw["whereabouts"])
                npc = package.ref(moved.get("npc"), "person")
                if npc in guarded:
                    raise _package.Refused("a force move never moves a protected person")
                if why := moves.refused(simulation, npc, "force", threads=(thread_id,)):
                    raise _package.Refused(why)
                effect = {"whereabouts": {"npc": npc, "location": package.ref(moved.get("location"), "place"),
                                          "activity": _package.text_of(moved.get("activity"), 120)}}
            elif isinstance(raw.get("standing"), Mapping):
                standing = _d(raw["standing"])
                effect = {"standing": {"group": _s(standing.get("group")), "delta": int(standing.get("delta") or 0)}}
                if effect["standing"]["group"] not in _d(_d(_sections.world_model_of(simulation)).get("groups")) \
                        or not 0 < abs(effect["standing"]["delta"]) <= _story.STANDING_MOST:
                    raise _package.Refused("a move's standing names a world's group, by at most 20")
            else:
                effect = _package.act_effect(package, raw)
                if effect is None:
                    raise _package.Refused("a move's effect is one of the scope table's kinds")
            if effect_scope(simulation, effect) > _threads.rank(row.get("scope") or "personal"):
                raise _package.Refused("the move changes more than the story's scope allows")
            effects.append(effect)
        # What the hero hears or sees of the move names no secret, and nothing of the thread the hero has not learned.
        told = [rumour, *_package.texts_of(effects)]
        _package.refuse_secrets(package, told)
        if any(_threads.names_in(text, _threads.unrevealed_names(simulation, row)) for text in told):
            raise _package.Refused("the move names what the hero does not know of the story")
    except (_package.Refused, TypeError, ValueError, ArithmeticError):
        # A move this timeline waits for, refused: a move that did not come, so the thread waits on nothing.
        return Folded([ArcRecorded(thread_id=thread_id, entry={"kind": "move", "at": int(wanted.get("act") or 0),
                                                               "failed": True})])
    fact_id = _threads.thread_fact(thread_id, f"move-{int(wanted.get('act') or 0)}-{name}")
    at = int(wanted.get("act") or 0)
    source = {"quest_id": f"move:{thread_id}:{at}", "thread_id": thread_id}
    changes: list[StateChange] = []
    if effects:
        changes.append(FactEffectsAdded(quest_id=source["quest_id"],
                                        effects=[{"when": {fact_id: True}, **effect, "source": source} for effect in effects]))
    changes += later.write(simulation, fact_id, True, source=f"arc:{thread_id}", told=rumour)[0]
    # The move's word (news-and-reputation.md, section 10, Q-423): its pacing kept, released where the hero is (the
    # nearest settlement by open path when they are in none) on the move's day, heard there at once, travelling out.
    from app.apps.rpg.rules.word.records import told as told_word
    origin = nearest_settlement(simulation, hero_location(simulation))[0] or hero_location(simulation)
    word, heard = told_word(simulation, f"arc:{thread_id}:{at}@{revision}", rumour, [origin], source="arc", weight=4,
                            hero_at=origin)
    changes += word
    changes.append(ArcRecorded(thread_id=thread_id, entry={"kind": "move", "at": at, "rumour": rumour,
                                                            "fact": fact_id,
                                                            **({"loss": True} if at >= _threads.LOSS else {})}))
    return Folded(changes, told=heard)


__all__ = ["arc_day", "fold_move", "ground_changes", "prologue_over", "stalled"]

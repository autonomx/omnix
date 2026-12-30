"""Steps 1-6 of a turn on the pipeline, and the stage that hands it to the commit (RQ-1.4, roadmap §4.1).

``apply_planned_turn_stage`` runs first in the session's turn pipeline. It loads the turn-start campaign, plans
the player's words (the grammar, else one intent call, ``intent.py``), has the mechanic's rule resolve the plan to
changes (``resolution.py``), applies them with the reducer, lets the world tick for the time the turn took, records
the turn in the journal, and leaves the result for the commit and narration stages. A ``world_tick`` turn (the
player's return) and a ``structured_action`` (the play screen's buttons and grid) run here too (RQ-1.4, RQ-3.2).
"""
from __future__ import annotations

import logging
from typing import Any, Callable
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    DialogueExchanged, LocationChanged, StateChange, TimeAdvanced, TurnCounted, TurnPlayed,
)
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE, WITNESSED
from app.apps.rpg.narration.narrative_engine import BeatKind, BeatPurpose
from app.apps.rpg.rules.health.day import next_roll_at
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.rules import contests, held_abilities
from app.apps.rpg.rules.combat.foe_warnings import announced
from app.apps.rpg.rules.intrigue.marks import looks_of
from app.apps.rpg.rules.later import Cause, beside_their_news
from app.apps.rpg.rules.mechanics import MECHANICS
from app.apps.rpg.rules.nature.course import Ahead
from app.apps.rpg.session.chatter_join import join, let_go, overheard
from app.apps.rpg.session.narrative_engine_bridge import publish_fixed_narration
from app.apps.rpg.session.turn import answering, second_act
from app.apps.rpg.session.turn.card_act import card as play_card
from app.apps.rpg.session.turn.dialogue import end_joining, hold_reply, settle_held_reply, start_joining
from app.apps.rpg.session.turn.local_map import on_the_local_map
from app.apps.rpg.session.turn.nature_stop import asked_first
from app.apps.rpg.session.turn.proposals import take_folded
from app.apps.rpg.session.turn.scene import reading_record
from app.apps.rpg.session.turn.asked import Act, Asked, Offered, Refused
from app.apps.rpg.session.turn.seen import before_the_fooled, came_and_went, first_seen, not_yet_written
from app.apps.rpg.session.turn.structured import answered
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.request import TurnRequest
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.resolvers import outcome_lines
from app.apps.rpg.session.turn.roll_offer import offer_card, offer_result, roll_offer
from app.apps.rpg.session.turn.body import body_said, body_step, drained_said, lived_through, members_said
from app.apps.rpg.session.turn.turn_world import TurnWorld
from app.apps.rpg.session.turn.suggestions import fed_cards
from app.apps.rpg.session.turn.world_tick import clock_minute, move_on
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.session.turn.resolved import MINUTES_PER_TICK, Resolution
from .consequences import (
    _journal, _knowledge, _named_to_the_player, _not_said, _offered, _paced, _people_changed, _story, led_to,
    there_at_the_start, told_at_the_start, turn_still_open,
)
from .health_told import health_told, stops_at
from .player_text import card_action as card_action, command_for, plan_player_text, present_addressee
from .told import (
    _chronicled, _reported, _returned_last, _still_waiting, _told_cause, _your_character,
)
from .unfinished import at_the_end
from .turn_start import _load, _refused, keeping_turn_start as keeping_turn_start
from app.apps.rpg.world.map_world_integration import projected_map_state
SOURCE = "rpg_turn_pipeline_v1"
logger = logging.getLogger(__name__)


def run_planned_turn(
    session: dict[str, Any],
    *,
    request: TurnRequest,
    planned: PlannedAction,
    reading: IntentCandidate,
    resolution: Resolution,
    resolve: Callable[[PlannedAction], Resolution | None] | None = None,
    folded: Any = None,
    ahead: Ahead | None = None,
) -> dict[str, Any]:
    """Apply one resolved turn to the turn-start campaign and let the world tick; the result for the commit.

    ``resolve`` resolves the plan again on the same campaign: a wait or a journey whose minutes turn out to hold the
    start of a grave illness is played again up to it, and nothing of the first playing is kept
    (disease-and-medicine.md, section 3). ``folded`` is that second playing's, already taken by the first. ``ahead`` is
    the turn's look at the floods and wildfires to come (living-nature.md, 4.2)."""
    if folded is None:
        folded = take_folded()  # what the load folded in (EV-11): reported with the turn, settled at its commit
    ahead = ahead or Ahead(session)
    resolution = _paced(session, resolution)

    # what those who noticed its acts made of the look they were done in, as the turn found the hero
    looked = looks_of(_d(_sections.simulation_state_of(session)), resolution.changes)
    if looked:
        resolution = replace(resolution, changes=[*resolution.changes, *looked])

    resolution, learned = not_yet_written(session, resolution)

    marked, whom = first_seen(session, resolution.changes)  # whom each person took the hero for, as the action left them
    if marked is not None:
        resolution = replace(resolution, changes=marked)
    # The one copy of the turn-start campaign: from here ``work`` is this turn's own, changed in place, with the facts as
    # the turn found them and what was written since (a copy, for a turn may be played twice). ``session`` stays as the
    # turn found it.
    work = TurnWorld.of(session, folded.facts_of(request.session_id, session).copy())
    began = _d(_sections.simulation_state_of(session))
    # What the load folded in is told first: it had happened as the turn began, whatever the hero then did (Q-1130).
    noted = work.fold(told_at_the_start(session, folded.told, folded.changes,
                                        turn_index=_sections.turn_count_of(session) + 1))
    work.fold(resolution.changes)
    open_turn = turn_still_open(session, work.document)
    if not open_turn and any(isinstance(change, TurnCounted) for change in resolution.changes):
        played = TurnPlayed(played_turns=_sections.played_turns_of(session) + 1)
        resolution = replace(resolution, changes=[*resolution.changes, played])
        work.fold([played])
    tick = int(work.simulation.get("tick") or 0)
    turn_index = _sections.turn_count_of(work.document)
    turn_id = f"turn:{tick}"
    world = work.part()  # the world's own part of the turn, kept apart from what the hero did
    causal: dict[str, Any] = {}
    seen: list[str] = []
    notices: list[str] = []  # the game's own fixed lines, shown word for word beside the story
    # step 6a: what the turn's time did to the hero's body; a setback's hours or a forced sleep run the turn on
    lived = lived_through(work.document, minutes=resolution.minutes, stepped=resolution.stepped, needs=resolution.needs,
                          changes=resolution.changes, now=clock_minute(session), turn_key=turn_id)
    work.fold(lived.changes)
    minutes = resolution.minutes + lived.minutes
    # who saw the turn's deeds, before the world's tick moves anyone (news-and-reputation.md, section 3)
    from app.apps.rpg.rules.word.deeds import witnesses

    witnessed_by = witnesses(began, work.simulation, resolution.changes)
    if minutes:  # the world moves on only when time passed
        road = resolution.stepped if planned.mechanic == "travel" else (  # the journey's minutes (undertakings, 11)
            resolution.minutes if planned.reason == "follow" and resolution.stepped else 0)  # and what led up to it
        causal, seen = move_on(world, minutes=minutes, turn_key=turn_id, on_road=road, ahead=ahead)
        health = causal.pop("health", {})
        stop_at = stops_at(session, planned, resolution, health.get("grave_from")) if resolve is not None else None
        again = resolve(planned.model_copy(update={"stop_at": stop_at})) if stop_at is not None else None
        if again is not None:
            return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=again,
                                    folded=folded, ahead=ahead)
        notices += health.get("notices") or []
    back, back_seen = came_and_went(session, world.document, learned)  # a settlement come back to, a region come into
    if back:
        world.fold(back)
        seen = [*seen, *back_seen]
    # what the hero held or had ready, when the turn's time, a rest or a fall ended it (edge-reactions-and-sustain.md, 4)
    slipped = work.fold(held_abilities.lived(
        work.simulation, [*resolution.changes, *lived.changes],
        resting=planned.mechanic == "rest" and not resolution.refused, counted=not open_turn))
    seen = [*lived.lines, *held_abilities.told(slipped), *body_said(session, work.document, resolution.lines),
            *drained_said(session, work.document), *members_said(session, work.document), *seen]
    applied = [*folded.changes, *resolution.changes, *lived.changes, *slipped, *world.changes]
    after = work.part()  # what it led to
    quest_lines: list[str] = []
    seen_taken = MECHANICS[planned.mechanic].in_the_world and not resolution.refused
    if seen_taken:  # step 5: what it led to
        quest_lines = led_to(after, applied, seen=witnessed_by, start=clock_minute(session), whom=whom, before=began,
                             told=seen)
    elif planned.mechanic != "rewind" and (went_on := [*folded.changes, *lived.changes, *slipped, *world.changes]):
        # the hero did nothing in the world, but what the load folded in and the turn's hours brought still lead
        # somewhere (delayed-consequences.md, 3); a game put back had its effects already. No one's talk is overheard
        # on such a turn (ambient-talk.md, 3: the player's turn in the world only)
        quest_lines = led_to(after, went_on, player=False, whom=whom, before=began, told=seen)
    seen, quest_lines = beside_their_news(seen, quest_lines)
    applied += after.changes
    maps_made: list[dict[str, Any]] = []
    map_events: list[dict[str, Any]] = [resolution.map_event] if resolution.map_event else []
    if seen_taken:  # the grid the hero stands on

        grounded, maps_made, placed = on_the_local_map(
            request.session_id, work.document, moved=any(isinstance(change, LocationChanged) for change in applied),
            pending_map_event=resolution.map_event, turn_key=turn_id)
        map_events += placed  # the hero placed for a fight beginning in a drawn room (Q-66)
        applied += work.fold(grounded)
    # What a foe began to prepare, worded once its squares are known (powers.md, 7).
    warned, warnings = ([], []) if resolution.refused else announced(work.simulation)
    applied += work.fold(warned)
    if planned.mechanic != "rewind":  # what the hero now knows
        applied += _knowledge(work, applied, session=session, met_any=seen_taken)
    # The story's pace (takes-inspector-pacing-settings.md, part 3), for every turn of the hero's: one refused, or
    # that asked back, is play standing still too.
    from app.apps.rpg.rules.direction import pace_tracked

    applied += work.fold(pace_tracked(
        work.simulation, turn_count=_sections.played_turns_of(work.document), mechanic=planned.mechanic,
        refused=resolution.refused, applied=applied, open_turn=open_turn, facts=work.facts.first))

    projected = projected_map_state(work.document)  # the world map the play screen shows, from where the hero now is
    applied += work.fold([projected] if projected is not None else [])
    ailing, told_of = health_told(work.simulation)  # the turn's last step, with minutes or without
    applied += work.fold(ailing)
    notices += told_of
    # On every turn but a rewind (which puts an earlier game back, and in which nothing happened): the world's day may
    # have passed on a refused one, and a death noted by no one is lost.
    if planned.mechanic != "rewind":
        changed_people, told_of = _people_changed(work, session, applied, turn_id=turn_id, facts=work.facts.first)
        applied += changed_people
        notices += told_of
    # who was there, and who missed something in it, for what is told of this turn later (conduct-and-character.md, 1b)
    from app.apps.rpg.rules.noticing import kept

    kept_of_it = kept(work.simulation, applied, witnessed_by)
    guise = before_the_fooled(work.simulation, whom)
    own = [*resolution.lines, *warnings, *seen, *quest_lines]  # what the hero did, the comings and goings, what it led to
    lines = [*folded.told, *own]
    # A question back, a refusal or a hotbar slot (the play screen's, not the hero's doing) is no journal entry.
    # What the hero did in a turn of a fight that goes on is told, and kept, as it ends (action-points.md, 7).
    if planned.mechanic not in {"clarify", "hotbar", "let_go", "set_aside"} and not resolution.refused and not open_turn:
        shown = MECHANICS[planned.mechanic].only_shows or (planned.mechanic, planned.reason) == ("broker", "board")
        journal = _journal(work.document, text=request.text, turn_index=turn_index,
                           summary=" ".join([*warnings, *seen, *quest_lines] if shown else [*own, *notices]),
                           # what a person here is told of it holds no cause: the hero alone knows it
                           story=" ".join([*(line for line in _story(own) if not isinstance(line, Cause)), *_story(notices)]),
                           witnessed=kept_of_it, guise=guise)
        applied += work.fold([journal])
    applied += noted

    document = work.document
    outcome = "clarification_required" if planned.mechanic == "clarify" else "refused" if resolution.refused else "success"
    mechanic, target_id = _named_to_the_player(session, planned, resolution.refused)
    resolved = {
        "ok": True,
        "outcome": outcome,
        "action_type": MECHANICS[mechanic].action,
        "semantic_action_type": MECHANICS[mechanic].action,
        "semantic_family": MECHANICS[mechanic].family,
        "target_id": target_id,
        "summary": " ".join(lines),
        "outcome_lines": lines,
        "turn_id": turn_id,
        "tick": tick,
        "source": SOURCE,
    }
    # What to offer next; the question the turn asked, and what of the player's words it didn't do, kept (unfinished.py).
    ended = at_the_end(
        session, document, planned=planned, reading=reading, resolution=resolution, said=request.text,
        left=second_act.still_left(document, planned, refused=resolution.refused, applied=applied),
        offers=_offered(document, planned, resolution.choices, replies=resolution.replies,
                        replying_to=_s((resolution.speech or {}).get("speaker_id")), written=[*maps_made, *map_events],
                        first=fed_cards(lived.offered)))
    applied += work.fold(ended.changes)
    document, offers = work.document, ended.offers
    notices += [*resolution.notices, *lived.notices, *ended.notices]
    result: dict[str, Any] = {
        "ok": True,
        "session": document,
        "turn_id": turn_id,
        "tick": tick,
        "turn_index": turn_index,
        "player_input": request.text,
        "action_type": resolved["action_type"],
        "semantic_family": resolved["semantic_family"],
        "llm_called": False,
        "llm_purpose": "turn_pipeline",
        "source": SOURCE,
        "resolved_result": resolved,
        "result": dict(resolved),
        "causal_world_runtime": causal,
        "turn_pipeline": {
            "kind": request.kind,
            "mechanic": mechanic,
            "planned": planned.model_dump(mode="json"),
            "intent": reading_record(reading),
            "changes": _reported(applied),
            **({"proposals": folded.reported()} if folded else {}),
            **({"action_result": resolution.action_result} if resolution.action_result else {}),
            # What to offer next, and the hero's rolls as their dice show them (dice.md).
            "presentation": {**offers, "rolls": list(resolution.rolls), **({"notices": notices} if notices else {})},
        },
        **({"map_events": map_events} if map_events else {}),
        **({"map_instances": maps_made} if maps_made else {}),
        **_chronicled(session, document, applied, seen_taken=seen_taken),
        **_your_character(session, document),
        # Moved into the turn's own event at the commit, never sent to the player (interaction_timeline.py).
        **({WITNESSED: kept_of_it} if kept_of_it else {}),
        **({TOLD_GUISE: True} if guise else {}),
        # An exchange of small talk marks its interaction as well (npc-chatter.md, 6).
        **next(({"small_talk": {"with": change.npc_id}} for change in applied
                if isinstance(change, DialogueExchanged) and change.small_talk is not None), {}),
        **_told_cause(lines),
    }
    if resolution.speech:
        # The person's line is written: the narrative engine adopts it as the turn's spoken answer.
        speech = resolution.speech
        resolved["response_mode"] = result["response_mode"] = "dialogue"
        resolved["target_id"] = speech["speaker_id"]
        result["npc"] = {"speaker": speech["speaker"], "speaker_id": speech["speaker_id"], "line": speech["line"],
                         # the other speaker's one added line, in a conversation joined (ambient-talk.md, 6)
                         **({"also": dict(speech["also"])} if speech.get("also") else {})}
        aftermath = " ".join([*folded.told, *seen, *_not_said(_story(quest_lines), str(speech.get("scene") or ""))])
        result["first_call_semantic_advisory"] = {
            "source": "compact_grounded_dialogue_v1",
            "target_id": speech["speaker_id"],
            # What the exchange led to (a quest's step done, who came and went) is said after the line.
            # Their answer is one scene, every quote in it theirs (scene-prose.md, 2).
            "visible_response": {"scene": str(speech.get("scene") or ""), "npc": dict(result["npc"]),
                                 "aftermath": aftermath},
            "first_call_grounding_diagnostics": {
                "provider_called": True, "source": "rpg_turn_pipeline_dialogue_v1",
                **({"written_by_model": False} if speech.get("written_by_model") is False else {})},
        }
        # What the turn shows, as the interaction event stores it at the commit (before the line is adopted as the
        # canonical response): the scene, its quotes and their words.
        from app.apps.rpg.narration.narrative_engine.projections import scene_visible_response

        result["canonical_visible_response"] = scene_visible_response(
            str(speech.get("scene") or ""), dict(result["npc"]), aftermath)
    if not resolution.told:
        # The game asks, or says why not; no model writes it (the narrative engine adopts it as the turn's prose).
        from app.apps.rpg.narration.narrative_engine import BeatKind, BeatPurpose

        asks = planned.mechanic == "clarify"
        if asks:
            result["clarification"] = planned.question
            result["response_mode"] = resolved["response_mode"] = "clarification"
        # A quest's progress is on the What changed card; the chat keeps the rest (a question back keeps it all).
        shown = lines if asks else [*folded.told, *resolution.lines, *warnings, *seen, *_story(quest_lines)]
        result = publish_fixed_narration(
            result, session_id=request.session_id, text=" ".join(shown) or " ".join(lines),
            kind=BeatKind.CLARIFICATION if asks else BeatKind.RESULT,
            purpose=BeatPurpose.CLARIFICATION if asks else BeatPurpose.CONSEQUENCE,
            source=f"rpg_turn_pipeline_{planned.mechanic}_v1")
    return result


# Time away, in campaign ticks: one per five seconds away, at most twelve (the idle catch-up's bounds).
SECONDS_PER_WORLD_TICK = 5
MAX_WORLD_TICKS = 12


def run_world_tick_turn(session: dict[str, Any], *, request: TurnRequest) -> dict[str, Any]:
    """A ``world_tick`` turn (RQ-2.7): the world moves on for the time the player was away, or for the ticks asked
    for (``/spatial-ticks``), and the recap says how.

    The hero did nothing, so no turn is counted and their needs do not rise; the campaign's clock, its people's days
    and its causal pressures advance. The recap is the game's own line, with no model call.
    """
    folded = take_folded()
    seconds = int(request.action.get("elapsed_seconds") or request.elapsed_minutes * 60)
    asked = int(request.action.get("ticks") or 0)
    ticks = min(MAX_WORLD_TICKS, max(0, asked or seconds // SECONDS_PER_WORLD_TICK))
    if not asked:  # time away stops short of what the hero means to be at (undertakings.md, section 11)
        from app.apps.rpg.rules.undertakings.played import expected_at

        now = clock_minute(session)
        # ... and short of a roll nobody was there for: a wound that may turn, a death warned of (Q-743)
        rolled = next_roll_at(_d(_sections.simulation_state_of(session)), now)
        if rolled is not None:
            ticks = min(ticks, max(0, (rolled - now - 1) // MINUTES_PER_TICK))

        state = _d(_sections.simulation_state_of(session))
        for expected in (expected_at(state, now), contests.expected_at(state, now)):
            if expected is not None:
                ticks = min(ticks, max(0, (expected - now) // MINUTES_PER_TICK - 1))
        if contests.window_open(state, now):  # a contest they are entered for doesn't pass them by (leisure.md, 2.6)
            ticks = 0
    changes: list[StateChange] = [TimeAdvanced(ticks=ticks, minutes=ticks * MINUTES_PER_TICK)] if ticks else []
    work = TurnWorld.of(session, folded.facts_of(request.session_id, session))
    noted = work.fold(told_at_the_start(session, folded.told, folded.changes, turn_index=_sections.turn_count_of(session)))
    work.fold(changes)
    changes = [*folded.changes, *noted, *changes]
    tick = int(work.simulation.get("tick") or 0)
    turn_id = f"turn:{tick}:world"
    causal: dict[str, Any] = {}
    seen: list[str] = []
    notices: list[str] = []
    went_on = [*folded.changes]  # what the load folded in and the time brought
    if ticks:
        lived = body_step(work.document, spans=[(ticks * MINUTES_PER_TICK, "none")], turn_key=turn_id,
                          now=clock_minute(session), away=True)  # away, no need rises; effects still run out
        work.fold(lived.changes)
        world = work.part()
        causal, seen = move_on(world, minutes=ticks * MINUTES_PER_TICK, turn_key=turn_id, away=not asked,
                               ahead=Ahead(session))  # exposed only in time the player asked for (Q-743)
        notices += causal.pop("health", {}).get("notices") or []
        # what the hero held ran out while the player was away
        slipped = work.fold(held_abilities.lived(work.simulation, [], resting=False))
        went_on += [*lived.changes, *world.changes, *slipped]
        changes += [*lived.changes, *world.changes, *slipped]
        seen = [*held_abilities.told(slipped), *seen]
    if ticks or went_on:  # a deadline may run out away; what the load folded in leads where it leads
        after = work.part()
        seen, = beside_their_news([*seen, *led_to(after, went_on, player=False, told=seen,
                                                  before=_d(_sections.simulation_state_of(session)))])
        changes += after.changes
    seen = [*folded.told, *seen]  # what the load folded in came first (Q-1130)
    changes += _knowledge(work, changes, session=session)
    ailing, told_of = health_told(work.simulation)
    changes += work.fold(ailing)
    notices += told_of
    changed_people, told_of = _people_changed(work, session, changes, turn_id=turn_id, facts=work.facts.first)
    changes += changed_people
    notices += told_of
    document = work.document
    place = outcome_lines(PlannedAction(mechanic="look"), document)[0].removeprefix("You look around ").rstrip(".")
    waiting = "" if asked else _still_waiting(session, document)
    if asked:
        opening = f"Time passes in {place}."
    elif waiting:  # Q-151: the return tells the moment it interrupts, not that the hero left
        opening = waiting
    else:
        opening = (f"You return to {place}. The world went on while you were away." if ticks
                   else f"You return to {place}; little time has passed.")
    # A return with nothing to tell, the hero not having acted since the last return, adds no line: the recap
    # already in the story stands (the world still moves on).
    recap = "" if not asked and not seen and not notices and _returned_last(session) else " ".join([opening, *seen])
    resolved = {"ok": True, "outcome": "success", "action_type": "world_tick", "semantic_action_type": "world_tick",
                "semantic_family": "world", "summary": recap, "outcome_lines": [recap] if recap else [],
                "turn_id": turn_id,
                "tick": tick, "source": SOURCE, "response_mode": "world_tick"}
    result: dict[str, Any] = {
        "ok": True, "session": document, "turn_id": turn_id, "tick": tick, "player_input": request.text,
        "action_type": "world_tick", "semantic_family": "world", "llm_called": False, "llm_purpose": "turn_pipeline",
        "source": SOURCE, "response_mode": "world_tick", "resolved_result": resolved, "result": dict(resolved),
        "causal_world_runtime": causal, "world_tick": {"elapsed_seconds": seconds, "ticks": ticks},
        "turn_pipeline": {"kind": "world_tick", "mechanic": "world_tick", "changes": _reported(changes),
                          **({"proposals": folded.reported()} if folded else {}),
                          "presentation": {**_offered(document, None), **({"notices": notices} if notices else {})}},
        # a world tick's own turn took no presence: none of its words is the hero's sight (living-world.md, 5)
        **_chronicled(session, document, changes, seen_taken=False),
        **_told_cause(seen),
        **(there_at_the_start(session, work.simulation, changes) if folded.told else {}),
        **_your_character(session, document),
    }

    return publish_fixed_narration(result, session_id=request.session_id, text=recap, kind=BeatKind.NARRATION,
                                   purpose=BeatPurpose.CONTINUATION, source="rpg_turn_pipeline_world_tick_v1")


def structured_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """The turn a structured action makes (``structured.py``); one that cannot be done now refuses the request, with no
    turn taken, and one the player rolls themselves is offered."""
    asked = Asked(session, action, text=_s(ctx.player_input), session_id=_s(ctx.session_id), trace_id=_s(ctx.trace_id))
    act = answered(asked)
    if isinstance(act, Refused):
        return act.answer()
    if isinstance(act, Offered):
        return offer_result(asked.session_id, asked.text, act.offer, trace_id=asked.trace_id)
    request = TurnRequest(kind="structured_action", session_id=asked.session_id, text=asked.text, action=action)
    return run_planned_turn(session, request=request, planned=act.planned, reading=act.reading,
                            resolution=act.resolution, resolve=act.resolve)


def _structured_turn(ctx: Any, action: dict[str, Any]) -> dict[str, Any]:
    """The action on the campaign as stored: the revision the player saw is its only token."""
    session = _load(ctx, fold=action.get("type") != "rewind")
    if not session:
        return {"ok": False, "error": "session_not_found"}
    revision = int(_d(_sections.runtime_state_of(session)).get("state_revision") or 0)
    if action.get("expected_campaign_revision") is not None and int(action["expected_campaign_revision"]) != revision:
        return {"ok": False, "error": "stale_tactical_campaign_revision", "status_code": 409,
                "message": f"expected={action['expected_campaign_revision']}:current={revision}"}
    return structured_turn(ctx, session, action)


def _answered_turn(ctx: Any, session: dict[str, Any], act: Act | Offered, text: str, *, held: Any = None) -> Any:
    """The turn of a line that answers the open question: its choice, played as the card it is."""
    ctx.resolved = True
    if isinstance(act, Offered):
        ctx.result = offer_result(ctx.session_id, text, act.offer, trace_id=_s(ctx.trace_id))
        return ctx
    request = TurnRequest(kind="player_text", session_id=ctx.session_id, text=text)
    ctx.result = run_planned_turn(session, request=request, planned=act.planned, reading=act.reading,
                                  resolution=act.resolution, resolve=act.resolve)
    if held:
        ctx.result["turn_pipeline"]["parallel_reply"] = held
    ctx.result.setdefault("trace_id", ctx.trace_id)
    return ctx


def apply_planned_turn_stage(ctx: Any) -> Any:
    """The session pipeline's first stage: the player's words, a return or a structured action, run on the
    pipeline; anything else is refused, with no turn taken."""
    if ctx.resolved:
        return ctx
    kind = _s(_d(ctx.action).get("turn_kind"))
    if kind == "structured_action":
        ctx.result = _structured_turn(ctx, _d(ctx.action))
        ctx.result.setdefault("trace_id", ctx.trace_id)
        ctx.resolved = True
        return ctx
    if ctx.action and kind not in {"world_tick", "player_text"}:
        return _refused(ctx, "rpg_turn_kind_unknown", 400, f"No turn of the kind {kind or 'unnamed'!r} runs.")
    if kind != "world_tick" and not _s(ctx.player_input).strip():
        return _refused(ctx, "rpg_turn_empty", 400, "Say what your hero does.")
    session = _load(ctx)
    if not session:
        return _refused(ctx, "session_not_found", 404, "No campaign has this id.")
    if kind == "world_tick":
        request = TurnRequest(kind="world_tick", session_id=ctx.session_id, text=_s(ctx.player_input),
                              action=_d(ctx.action))
        ctx.result = run_world_tick_turn(session, request=request)
        ctx.result.setdefault("trace_id", ctx.trace_id)
        ctx.resolved = True
        return ctx

    text = _s(ctx.player_input)
    # Small talk the hero joins (npc-chatter.md, 6): its shown lines, read before anything else, whom it is said to too.
    unheard, speaker = join(session, _s(ctx.session_id), _d(_d(ctx.action).get("chatter")))
    if unheard:
        return _refused(ctx, "rpg_chatter_not_joinable", 409, unheard)
    small_talk = overheard()
    # The person the player picked to say the line to (the play screen's names), if one is here.
    addressee = present_addressee(session, speaker or _s(_d(ctx.action).get("addressee")))
    # Joining a conversation overheard (ambient-talk.md, 6): checked now, not when the button was shown.
    # The joining context is set for this turn alone: let go however the turn ends, a failure here included.
    asked = Asked(session, _d(ctx.action), text=text, session_id=_s(ctx.session_id), trace_id=_s(ctx.trace_id))
    joining = _s(_d(ctx.action).get("joining"))
    try:
        # An answer to the open question that needs no reading (answering.py); not one said into a talk being joined.
        act = answering.in_words(asked, play_card) if not small_talk and not joining else None
        if act is not None and not isinstance(act, Refused):
            let_go()
            return _answered_turn(ctx, session, act, text)
        refused = start_joining(session, _s(ctx.session_id), joining, addressee)
        if not refused:
            hold_reply(session, text, addressee=addressee)  # a conversation under way: written beside the intent call (EV-9)
    except BaseException:
        end_joining()
        let_go()
        raise
    if refused:
        end_joining()
        let_go()
        return _refused(ctx, "rpg_talk_not_joinable", 409, refused)
    try:
        planned, reading = plan_player_text(session, text, addressee=addressee)
        act = answering.as_the_model_read(asked, planned, card_action(reading), play_card)
        resolution = asked_first(planned, reading, session, resolve_turn(planned, session, text)) if act is None else None
    finally:
        held = settle_held_reply()
        end_joining()
        let_go()
    if act is not None and not isinstance(act, Refused):
        return _answered_turn(ctx, session, act, text, held=held)
    offer = roll_offer(session, resolution, offer_card(planned, reading))
    if offer is not None:  # the player rolls it themselves (dice.md): offered, and nothing taken
        ctx.result = offer_result(ctx.session_id, text, offer, trace_id=_s(ctx.trace_id))
        ctx.resolved = True
        return ctx
    request = TurnRequest(kind="player_text", session_id=ctx.session_id, text=text)
    ctx.result = run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution,
                                  resolve=lambda plan: resolve_turn(plan, session, text))
    if small_talk:  # recorded with the turn's command, so a replay has the lines without the table
        ctx.result["small_talk_joined"] = small_talk
    if held:  # how the reply written beside the intent call went: used, or discarded and counted apart (F3)
        ctx.result["turn_pipeline"]["parallel_reply"] = held
    ctx.result.setdefault("trace_id", ctx.trace_id)
    ctx.resolved = True
    return ctx


__all__ = ["apply_planned_turn_stage", "command_for", "plan_player_text", "present_addressee", "run_planned_turn",
           "run_world_tick_turn", "structured_turn"]

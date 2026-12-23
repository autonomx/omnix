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

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import DialogueExchanged, StateChange, TimeAdvanced, TurnCounted, TurnPlayed
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.witnesses import WITNESSED
from app.apps.rpg.rules.intent.reading import IntentCandidate
from app.apps.rpg.rules import held_abilities
from app.apps.rpg.rules.combat.foe_warnings import announced
from app.apps.rpg.rules.later import Cause
from app.apps.rpg.session.turn.scene import reading_record
from app.apps.rpg.session.turn.planning import PlannedAction, plan_action
from app.apps.rpg.session.turn.request import TurnRequest
from app.apps.rpg.session.turn.resolution import MINUTES_PER_TICK, Resolution, free_action, next_turn, resolve_turn, timed_changes
from app.apps.rpg.session.turn.resolvers import outcome_lines
from app.apps.rpg.session.turn.roll_offer import offer_card, offer_result, roll_offer
from app.apps.rpg.session.turn.body import body_said, body_step, lived_through, members_said
from app.apps.rpg.session.turn.world_tick import clock_minute, world_tick
from app.apps.rpg.foundation.state import access as _sections
from .consequences import (
    _journal, _knowledge, _named_to_the_player, _NOTHING_DONE_IN_THE_WORLD, _offered, _paced, _people_changed, _story, turn_consequences,
    turn_still_open,
)
from .health_told import health_told, stops_at
from .matter import life_story_turn, matter_turn
from .player_text import card_action as card_action, command_for, plan_player_text, present_addressee, replace_reading
from .told import (
    _ACTION_TYPE, _chronicled, _FAMILY, _reported, _returned_last, _still_waiting, _told_cause, _your_character,
)
from .turn_start import _load, _refused, keeping_turn_start as keeping_turn_start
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
) -> dict[str, Any]:
    """Apply one resolved turn to the turn-start campaign and let the world tick; the result for the commit.

    ``resolve`` resolves the plan again on the same campaign: a wait or a journey whose minutes turn out to hold the
    start of a grave illness is played again up to it, and nothing of the first playing is kept
    (disease-and-medicine.md, section 3). ``folded`` is that second playing's, already taken by the first."""
    from dataclasses import replace

    from app.apps.rpg.session.turn.proposals import take_folded

    if folded is None:
        folded = take_folded()  # what the load folded in (EV-11): reported with the turn, settled at its commit
    # as the turn found them, and what was written since; its own copy, for a turn may be played twice
    facts = folded.facts_of(request.session_id, session).copy()
    resolution = _paced(session, resolution)
    # The one copy of the turn-start campaign: from here ``document`` is this turn's own, and later steps change it in
    # place (``owned``), as the world's tick and a journey do. ``session`` stays as the turn found it.
    document, _ = reduce(session, resolution.changes)
    facts.note(resolution.changes)
    open_turn = turn_still_open(session, document)
    if not open_turn and any(isinstance(change, TurnCounted) for change in resolution.changes):
        resolution = replace(resolution, changes=[*resolution.changes, TurnPlayed(
            played_turns=_sections.played_turns_of(session) + 1)])
        document, _ = reduce(document, resolution.changes[-1:], owned=True)
    simulation = _d(_sections.simulation_state_of(document))
    tick = int(simulation.get("tick") or 0)
    turn_index = _sections.turn_count_of(document)
    turn_id = f"turn:{tick}"
    tick_changes: list[StateChange] = []
    causal: dict[str, Any] = {}
    seen: list[str] = []
    notices: list[str] = []  # the game's own fixed lines, shown word for word beside the story
    # step 6a: what the turn's time did to the hero's body; a setback's hours or a forced sleep run the turn on
    lived = lived_through(document, minutes=resolution.minutes, stepped=resolution.stepped, needs=resolution.needs,
                          changes=resolution.changes, now=clock_minute(session), turn_key=turn_id)
    if lived.changes:
        document, _ = reduce(document, lived.changes, owned=True)
        facts.note(lived.changes)
    minutes = resolution.minutes + lived.minutes
    # who saw the turn's deeds, before the world's tick moves anyone (news-and-reputation.md, section 3)
    from app.apps.rpg.rules.word.deeds import presence as word_presence

    witnessed_by = word_presence(_d(_sections.simulation_state_of(document)))
    if minutes:  # the world moves on only when time passed
        road = resolution.stepped if planned.mechanic == "travel" else 0  # the journey's minutes (undertakings, 11)
        tick_changes, causal, seen = world_tick(document, minutes=minutes, turn_key=turn_id, on_road=road,
                                                facts=facts)
        health = causal.pop("health", {})
        stop_at = stops_at(session, planned, resolution, health.get("grave_from")) if resolve is not None else None
        again = resolve(planned.model_copy(update={"stop_at": stop_at})) if stop_at is not None else None
        if again is not None:
            return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=again,
                                    folded=folded)
        notices += health.get("notices") or []
        document, _ = reduce(document, tick_changes, owned=True)
    # a settlement left or come back to: what the hero sees had changed among people they met (npc-lives.md, 8)
    from app.apps.rpg.rules.aspirations.back import moved as came_and_went

    back, back_seen = came_and_went(_d(_sections.simulation_state_of(session)),
                                    _d(_sections.simulation_state_of(document)))
    if back:
        document, _ = reduce(document, back, owned=True)
        facts.note(back)
        tick_changes, seen = [*tick_changes, *back], [*seen, *back_seen]
    # what the hero held or had ready, when the turn's time, a rest or a fall ended it (edge-reactions-and-sustain.md, 4)
    slipped = held_abilities.lived(_d(_sections.simulation_state_of(document)), [*resolution.changes, *lived.changes],
                                   resting=planned.mechanic == "rest" and not resolution.refused, counted=not open_turn)
    if slipped:
        document, _ = reduce(document, slipped, owned=True)
        facts.note(slipped)
    seen = [*lived.lines, *held_abilities.told(slipped), *body_said(session, document), *members_said(session, document), *seen]
    applied = [*folded.changes, *resolution.changes, *lived.changes, *slipped, *tick_changes]
    quested: list[StateChange] = []
    quest_lines: list[str] = []
    seen_taken = planned.mechanic not in _NOTHING_DONE_IN_THE_WORLD and not resolution.refused
    if seen_taken:  # step 5: what it led to
        document, quested, quest_lines = turn_consequences(document, applied, seen=witnessed_by,
                                                           start=clock_minute(session), facts=facts,
                                                           before=_d(_sections.simulation_state_of(session)))
    elif planned.mechanic != "rewind" and (went_on := [*folded.changes, *lived.changes, *slipped, *tick_changes]):
        # the hero did nothing in the world, but what the load folded in and the turn's hours brought still lead
        # somewhere (delayed-consequences.md, 3); a game put back had its effects already. No one's talk is overheard
        # on such a turn (ambient-talk.md, 3: the player's turn in the world only)
        document, quested, quest_lines = turn_consequences(document, went_on, player=False, facts=facts,
                                                           before=_d(_sections.simulation_state_of(session)))
    applied += quested
    maps_made: list[dict[str, Any]] = []
    map_events: list[dict[str, Any]] = [resolution.map_event] if resolution.map_event else []
    if planned.mechanic not in _NOTHING_DONE_IN_THE_WORLD and not resolution.refused:  # the grid the hero stands on
        from app.apps.rpg.foundation.state.changes import LocationChanged
        from app.apps.rpg.session.turn.local_map import on_the_local_map

        grounded, maps_made, placed = on_the_local_map(
            request.session_id, document, moved=any(isinstance(change, LocationChanged) for change in applied),
            pending_map_event=resolution.map_event, turn_key=turn_id)
        map_events += placed  # the hero placed for a fight beginning in a drawn room (Q-66)
        if grounded:
            document, _ = reduce(document, grounded, owned=True)
            applied += grounded
    # What a foe began to prepare, worded once its squares are known (powers.md, 7).
    warned, warnings = ([], []) if resolution.refused else announced(_d(_sections.simulation_state_of(document)))
    if warned:
        document, _ = reduce(document, warned, owned=True)
        applied += warned
    if planned.mechanic not in _NOTHING_DONE_IN_THE_WORLD and not resolution.refused:  # what the hero now knows
        document, known = _knowledge(document, applied)
        applied += known
    # The story's pace (takes-inspector-pacing-settings.md, part 3), for every turn of the hero's: one refused, or
    # that asked back, is play standing still too.
    from app.apps.rpg.rules.direction import pace_tracked

    paced = pace_tracked(_d(_sections.simulation_state_of(document)), turn_count=_sections.played_turns_of(document),
                         mechanic=planned.mechanic, refused=resolution.refused, applied=applied, open_turn=open_turn,
                         facts=facts.first)
    if paced:
        document, _ = reduce(document, paced, owned=True)
        applied += paced
    from app.apps.rpg.world.map_world_integration import projected_map_state

    projected = projected_map_state(document)  # the world map the play screen shows, from where the hero now is
    if projected is not None:
        document, _ = reduce(document, [projected], owned=True)
        applied.append(projected)
    document, ailing, told_of = health_told(document)  # the turn's last step, with minutes or without
    applied += ailing
    notices += told_of
    # On every turn but a rewind (which puts an earlier game back, and in which nothing happened): the world's day may
    # have passed on a refused one, and a death noted by no one is lost.
    if planned.mechanic != "rewind":
        document, changed_people, told_of = _people_changed(session, document, applied, turn_id=turn_id, facts=facts.first)
        applied += changed_people
        notices += told_of
    # who was there, and who missed something in it, for what is told of this turn later (conduct-and-character.md, 1b)
    from app.apps.rpg.rules.noticing import kept

    kept_of_it = kept(_d(_sections.simulation_state_of(document)), applied, witnessed_by)
    lines = [*resolution.lines, *warnings, *seen, *quest_lines]  # what the hero did, the comings and goings, what it led to
    # A question back, a refusal or a hotbar slot (the play screen's, not the hero's doing) is no journal entry.
    # What the hero did in a turn of a fight that goes on is told, and kept, as it ends (action-points.md, 7).
    if planned.mechanic not in {"clarify", "hotbar", "let_go"} and not resolution.refused and not open_turn:
        journal = _journal(document, request=request, turn_index=turn_index, summary=" ".join([*lines, *notices]),
                           # what a person here is told of it holds no cause: the hero alone knows it
                           story=" ".join([*(line for line in _story(lines) if not isinstance(line, Cause)), *_story(notices)]),
                           witnessed=kept_of_it)
        document, _ = reduce(document, [journal], owned=True)
        applied.append(journal)

    outcome = "clarification_required" if planned.mechanic == "clarify" else "refused" if resolution.refused else "success"
    mechanic, target_id = _named_to_the_player(session, planned, resolution.refused)
    resolved = {
        "ok": True,
        "outcome": outcome,
        "action_type": _ACTION_TYPE[mechanic],
        "semantic_action_type": _ACTION_TYPE[mechanic],
        "semantic_family": _FAMILY[mechanic],
        "target_id": target_id,
        "summary": " ".join(lines),
        "outcome_lines": lines,
        "turn_id": turn_id,
        "tick": tick,
        "source": SOURCE,
    }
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
            "presentation": {**_offered(document, planned, resolution.choices, replies=resolution.replies,
                                        replying_to=_s((resolution.speech or {}).get("speaker_id")),
                                        written=[*maps_made, *map_events]),
                             "rolls": list(resolution.rolls), **({"notices": notices} if notices else {})},
        },
        **({"map_events": map_events} if map_events else {}),
        **({"map_instances": maps_made} if maps_made else {}),
        **_chronicled(session, document, applied, seen_taken=seen_taken),
        **_your_character(session, document),
        # Moved into the turn's own event at the commit, never sent to the player (interaction_timeline.py).
        **({WITNESSED: kept_of_it} if kept_of_it else {}),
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
        aftermath = " ".join([*seen, *_story(quest_lines)])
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
        from app.apps.rpg.session.narrative_engine_bridge import publish_fixed_narration

        asks = planned.mechanic == "clarify"
        if asks:
            result["clarification"] = planned.question
            result["response_mode"] = resolved["response_mode"] = "clarification"
        # A quest's progress is on the What changed card; the chat keeps the rest (a question back keeps it all).
        shown = lines if asks else [*resolution.lines, *warnings, *seen, *_story(quest_lines)]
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
    from app.apps.rpg.session.turn.proposals import take_folded

    folded = take_folded()
    facts = folded.facts_of(request.session_id, session)
    seconds = int(request.action.get("elapsed_seconds") or request.elapsed_minutes * 60)
    asked = int(request.action.get("ticks") or 0)
    ticks = min(MAX_WORLD_TICKS, max(0, asked or seconds // SECONDS_PER_WORLD_TICK))
    if not asked:  # time away stops short of what the hero means to be at (undertakings.md, section 11)
        from app.apps.rpg.rules.undertakings.played import expected_at

        from app.apps.rpg.rules.health.day import next_roll_at

        now = clock_minute(session)
        # ... and short of a roll nobody was there for: a wound that may turn, a death warned of (Q-743)
        rolled = next_roll_at(_d(_sections.simulation_state_of(session)), now)
        if rolled is not None:
            ticks = min(ticks, max(0, (rolled - now - 1) // MINUTES_PER_TICK))
        expected = expected_at(_d(_sections.simulation_state_of(session)), now)
        if expected is not None:
            ticks = min(ticks, max(0, (expected - now) // MINUTES_PER_TICK - 1))
    changes: list[StateChange] = [TimeAdvanced(ticks=ticks, minutes=ticks * MINUTES_PER_TICK)] if ticks else []
    document, _ = reduce(session, changes)
    changes = [*folded.changes, *changes]
    simulation = _d(_sections.simulation_state_of(document))
    tick = int(simulation.get("tick") or 0)
    turn_id = f"turn:{tick}:world"
    causal: dict[str, Any] = {}
    seen: list[str] = []
    notices: list[str] = []
    tick_changes: list[StateChange] = []
    if ticks:
        lived = body_step(document, spans=[(ticks * MINUTES_PER_TICK, "none")], turn_key=turn_id,
                          now=clock_minute(session), away=True)  # away, no need rises; effects still run out
        document, _ = reduce(document, lived.changes, owned=True)
        changes.extend(lived.changes)
        facts.note(lived.changes)
        tick_changes, causal, seen = world_tick(document, minutes=ticks * MINUTES_PER_TICK, turn_key=turn_id,
                                                away=not asked, facts=facts)  # exposed only in time the player asked for (Q-743)
        notices += causal.pop("health", {}).get("notices") or []
        document, _ = reduce(document, tick_changes, owned=True)
        changes.extend(tick_changes)
        tick_changes = [*lived.changes, *tick_changes]
        slipped = held_abilities.lived(_d(_sections.simulation_state_of(document)), [], resting=False)
        if slipped:  # what the hero held ran out while the player was away
            document, _ = reduce(document, slipped, owned=True)
            changes.extend(slipped)
            facts.note(slipped)
            tick_changes = [*tick_changes, *slipped]
            seen = [*held_abilities.told(slipped), *seen]
    if ticks or folded.changes:  # a deadline may run out away; what the load folded in leads where it leads
        document, quested, quest_lines = turn_consequences(document, [*folded.changes, *tick_changes], player=False,
                                                           facts=facts,
                                                           before=_d(_sections.simulation_state_of(session)))
        changes.extend(quested)
        seen = [*seen, *quest_lines]
    document, known = _knowledge(document, changes)
    changes.extend(known)
    document, ailing, told_of = health_told(document)
    changes.extend(ailing)
    notices += told_of
    document, changed_people, told_of = _people_changed(session, document, changes, turn_id=turn_id, facts=facts.first)
    changes.extend(changed_people)
    notices += told_of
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
        **_your_character(session, document),
    }
    from app.apps.rpg.narration.narrative_engine import BeatKind, BeatPurpose
    from app.apps.rpg.session.narrative_engine_bridge import publish_fixed_narration

    return publish_fixed_narration(result, session_id=request.session_id, text=recap, kind=BeatKind.NARRATION,
                                   purpose=BeatPurpose.CONTINUATION, source="rpg_turn_pipeline_world_tick_v1")


_LOADOUT = {"use": "use_item", "equip": "equip", "drop": "drop", "unequip": "unequip",
            "hand": "equip", "take_back": "unequip"}  # a member's gear: the item rule's (party.md, 5)


def _loadout_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A pack action from the play screen's loadout (use, equip, take off, drop) as a turn: the item rule's, its
    lines the game's own (no model call); what the rule refuses refuses the request, with no turn taken."""
    from app.apps.rpg.rules.interactions.items import (
        ItemOutcome, drop_item, equip_item, hand_to_member, in_a_fight, inventory_items, item_by_name, take_back,
        unequip_item, use_item,
    )
    from dataclasses import replace

    from app.apps.rpg.session.turn.resolution import Resolution, spent_in_a_fight, thrown_at

    verb, member = _s(action.get("action")), _s(action.get("target"))
    mechanic = _LOADOUT[verb]
    turn_key = str(next_turn(session).turn_count)
    rule = {"use": lambda simulation, item_id: use_item(simulation, item_id, turn_key=turn_key), "equip": equip_item, "drop": drop_item, "unequip": unequip_item,
            "hand": lambda simulation, item_id: hand_to_member(simulation, item_id, member),
            "take_back": lambda simulation, item_id: take_back(simulation, item_id, member)}[verb]
    simulation = _d(_sections.simulation_state_of(session))
    # The panel names the stack it shows (its id, or its name as shown), never a line to read.
    item_id = _s(action.get("item_id")) or (_s(action.get("item_name")) if verb == "take_back"  # the member's
                                             else item_by_name(simulation, _s(action.get("item_name"))))
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    waits = in_a_fight(simulation, verb, item_id) if fighting else ""
    if waits:
        return {"ok": False, "error": "loadout_refused", "status_code": 409, "detail": waits}
    threw = thrown_at(session, item_id) if verb == "use" else None  # a bomb, at the foe the fight picks
    outcome = ItemOutcome() if threw is not None else rule(simulation, item_id)
    if outcome.refused:
        return {"ok": False, "error": "loadout_refused", "status_code": 409, "detail": " ".join(outcome.lines)}
    answer = {"kind": "loadout", "action": _s(action.get("action")), "item_name": _s(action.get("item_name")),
              "detail": " ".join(threw.lines if threw is not None else outcome.lines)}
    if fighting or threw is not None:
        # In a fight it costs points, as the same thing said does (action-points.md, 3).
        item = next((row for row in inventory_items(simulation) if _s(row.get("item_id")) == item_id), {})
        resolution = replace(threw or spent_in_a_fight(session, outcome, use=item if verb == "use" else None),
                             action_result=answer)
        if resolution.refused:
            return {"ok": False, "error": "loadout_refused", "status_code": 409, "detail": " ".join(resolution.lines)}
    else:
        resolution = Resolution(
            timed_changes(session, outcome.changes, outcome.minutes), outcome.lines, minutes=outcome.minutes,
            needs="standard_turn" if outcome.minutes else None, told=False, action_result=answer, rolls=outcome.rolls)
    planned = PlannedAction(mechanic=mechanic, ticks=0, reason="loadout")  # type: ignore[arg-type]
    reading = IntentCandidate(family=mechanic, confidence=1.0, reason="loadout")  # type: ignore[arg-type]
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _rewind_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """An undo, or a return to a save point (rewind.md): the earlier revision's game, put back as a new revision;
    what cannot be rewound refuses the request, with no turn taken."""
    from app.apps.rpg.foundation.state.changes import RevisionRestored
    from app.apps.rpg.rules.combat.stakes import is_hardcore
    from app.apps.rpg.session.turn.fighting import way_back
    from app.apps.rpg.session.turn.resolution import Resolution
    from app.apps.rpg.session.turn.rewind import undo_target
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    def refused(detail: str) -> dict[str, Any]:
        return {"ok": False, "error": "rewind_refused", "status_code": 409, "detail": detail}

    if is_hardcore(_d(_sections.simulation_state_of(session))):
        return refused("There is no going back in a hardcore campaign.")
    revision = int(_d(_sections.runtime_state_of(session)).get("state_revision") or 0)
    name = _s(action.get("save_point"))
    context = current_tenant()
    with unit_of_work() as work:
        if name:
            target = next((point["revision"] for point in work.rpg.save_points(context, ctx.session_id)
                           if point["name"] == name), None)
        else:
            target = undo_target(work.rpg.turn_history(context, ctx.session_id), revision)
        earlier = work.rpg.document_at_revision(context, ctx.session_id, target) if target is not None else None
        if earlier is not None:
            from app.apps.rpg.session.campaign_state import upcast_if_outdated

            try:
                earlier = upcast_if_outdated(earlier)  # an earlier version's game, in the shape this one plays
            except ValueError:  # it does not upgrade (a pydantic ValidationError): that moment cannot be rebuilt
                logger.warning("rpg_rewind_revision_not_upgradable session=%s revision=%s", ctx.session_id, target,
                               exc_info=True)
                earlier = None
        work.rollback()
    if target is None:
        return refused(f'There is no save point named "{name}".' if name else "There is no turn to undo.")
    if earlier is None:
        return refused("That moment can no longer be rebuilt from the campaign's history.")
    said = f'You return to the save point "{name}".' if name else "You return to the moment before your last turn."
    resolution = Resolution([RevisionRestored(source_revision=target, document=earlier)], [said], told=False,
                            map_event=way_back(earlier, target),  # the hero's square is the map's, not the document's
                            action_result={"kind": "rewind", "restored_revision": target, "save_point": name,
                                           "detail": said})
    planned = PlannedAction(mechanic="rewind", ticks=0, reason="save_point" if name else "undo")
    reading = IntentCandidate(family="status", confidence=1.0, reason="rewind")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _ability_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """An ability from the play screen's hotbar or ability tree, in a fight or not: the ability rule's turn, its lines
    the game's own; what cannot be used now refuses the request, with no turn taken."""
    from dataclasses import replace

    from app.apps.rpg.session.turn.resolution import resolve_turn

    planned = PlannedAction(mechanic="ability", target_id=_s(action.get("ability")), ticks=0,
                            second_target_id=_s(action.get("target")), reason="hotbar")
    resolution = resolve_turn(planned, session, _s(ctx.player_input))
    if resolution is None or resolution.refused:
        detail = " ".join(resolution.lines) if resolution else "You do not know that ability."
        return {"ok": False, "error": "ability_refused", "status_code": 409, "detail": detail}
    fighting = _d(_sections.combat_state_of(_d(_sections.simulation_state_of(session)))).get("active") is True
    resolution = replace(resolution, told=fighting and resolution.told, action_result={  # the turn it ends is told
        "kind": "ability", "ability": planned.target_id, "detail": " ".join(resolution.lines)})
    reading = IntentCandidate(family="ability", target_id=planned.target_id, confidence=1.0, reason="hotbar")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _let_go_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """What the hero holds, let go of from the play screen: no turn and no time; with nothing held, the request is
    refused."""
    from app.apps.rpg.session.turn.resolution import let_go

    resolution = let_go(session, _s(action.get("ability")))
    if resolution.refused:
        return {"ok": False, "error": "let_go_refused", "status_code": 409, "detail": " ".join(resolution.lines)}
    planned = PlannedAction(mechanic="let_go", target_id=_s(action.get("ability")), ticks=0, reason="button")
    reading = IntentCandidate(family="status", confidence=1.0, reason="let_go")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _spare_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any], npc_id: str) -> dict[str, Any]:
    """Someone who yielded let go by choice, from their card (conduct-and-character.md, 3): a minute, and only them.
    One who hasn't yielded, or isn't here, refuses the request, with no turn taken."""
    from app.apps.rpg.rules.combat.yielded import spare
    from app.apps.rpg.session.turn.resolution import Resolution

    done = spare(_d(_sections.simulation_state_of(session)), npc_id)
    if done is None:
        return {"ok": False, "error": "card_refused", "status_code": 409, "detail": "That cannot be done now."}
    changes, lines, minutes = done
    resolution = Resolution(timed_changes(session, changes, minutes), lines, minutes=minutes, needs="standard_turn",
                            paced=True, action_result={"kind": "spare", "target_id": npc_id,
                                                       "detail": " ".join(lines)})
    planned = PlannedAction(mechanic="spare", target_id=npc_id, ticks=1, reason="card")
    reading = IntentCandidate(family="status", confidence=1.0, reason="spare")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _hotbar_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A hotbar slot given an ability, or cleared, from the play screen: no time passes; what cannot go on the hotbar
    refuses the request, with no turn taken."""
    from app.apps.rpg.rules.ability_use import set_hotbar
    from app.apps.rpg.session.turn.resolution import Resolution

    outcome = set_hotbar(session, _s(action.get("slot")), _s(action.get("ability")))
    if outcome.refused:
        return {"ok": False, "error": "hotbar_refused", "status_code": 409, "detail": " ".join(outcome.lines)}
    resolution = Resolution(outcome.changes, outcome.lines, told=False,
                            action_result={"kind": "hotbar", "slot": _s(action.get("slot")),
                                           "ability": _s(action.get("ability")), "detail": " ".join(outcome.lines)})
    planned = PlannedAction(mechanic="hotbar", ticks=0, reason="hotbar")
    reading = IntentCandidate(family="status", confidence=1.0, reason="hotbar")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _grow_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any], count: int) -> dict[str, Any]:
    """The hero's growth from the play screen's tree (ability-trees.md): points spent on a skill's rank, an ability or
    an attribute, or a service of someone here (an augment installed or taken out, a respec). What cannot be done now
    refuses the request, with what it still needs and no turn taken."""
    from app.apps.rpg.foundation.state.changes import TurnCounted
    from app.apps.rpg.rules.player.progression import spend
    from app.apps.rpg.rules.player.services import resolve as serve
    from app.apps.rpg.rules.powers.learning import learn
    from app.apps.rpg.session.turn.resolution import Resolution, timed_changes

    if _d(_sections.combat_state_of(_d(_sections.simulation_state_of(session)))).get("active") is True:
        # As a line saying it is (``planning._plan``): no growing, and no hour at the ripperdoc's, mid-fight.
        return {"ok": False, "error": "growth_in_a_fight", "status_code": 409,
                "detail": "Not in the middle of a fight: finish it first."}
    choice = _s(action.get("choice")) or (f"ability:{_s(action.get('ability'))}" if action.get("ability") else "")
    learnt = choice.startswith("learn:")  # a power taught by someone here (powers.md, section 9)
    service = learnt or choice.partition(":")[0] in {"install", "remove", "respec"}
    if service:
        served = (learn if learnt else serve)(session, choice)
        refused, lines, detail = served.refused, served.lines, served.detail
    else:
        grown = spend(session, choice)
        refused, lines, detail = grown.refused, grown.lines, grown.detail
    if refused:
        return {"ok": False, "error": "growth_refused", "status_code": 409, "detail": " ".join(lines), "growth": detail}
    kind = "learn_power" if learnt else "growth_service" if service else "growth"
    if service:
        resolution = Resolution(timed_changes(session, served.changes, served.minutes), lines, minutes=served.minutes,
                                told=False, action_result={"kind": kind, **detail, "detail": " ".join(lines)})
    else:
        resolution = Resolution([TurnCounted(turn_count=count), *grown.changes], lines, told=False,
                                action_result={"kind": kind, **detail, "detail": " ".join(lines)})
    planned = PlannedAction(mechanic="learn_power" if learnt else "growth_service" if service else "grow", ticks=0, reason=kind)
    reading = IntentCandidate(family="grow", confidence=1.0, reason=kind)
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _map_travel_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A journey chosen on the world map: the travel rule's, its lines the game's own; a road that cannot be taken
    refuses the request, with no turn taken."""
    from app.apps.rpg.session.turn.resolution import journey, law_around, trespassed
    from app.apps.rpg.session.turn.travel import resolve_travel

    from app.apps.rpg.session.turn.planning import means_fields

    planned = PlannedAction(mechanic="travel", target_id=_s(action.get("location_id")), reason="map_travel",
                            confirmed=action.get("confirm_supplies") is True, **means_fields(action))
    from app.apps.rpg.rules.crime.cells import held
    from app.apps.rpg.rules.crime.trespass import entry

    if held(_d(_sections.simulation_state_of(session))):  # the cells hold the hero (crime-and-law.md, 10)
        return {"ok": False, "error": "map_travel_refused", "status_code": 409,
                "detail": "You are in the cells. Wait out the day, serve the rest, or try to get out."}
    from app.apps.rpg.session.turn import bed

    ill = bed.refusal(session, planned)
    if ill:  # too ill for the road (disease-and-medicine.md, section 8)
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": ill}

    door = entry(_d(_sections.simulation_state_of(session)), planned.target_id)  # crime-and-law.md, 6
    if door is not None:  # locked, or a place the hero may not be: said in words, not chosen on the map
        detail = " ".join(door.lines) + (" Say so if you mean to go in anyway, or to sneak in." if door.ask else "")
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": detail}
    travel = resolve_travel(planned, session)
    if travel.refused and travel.choices:  # asked first (needs.md): the play screen asks, and sends it confirmed
        return {"ok": False, "error": "travel_supplies_confirm", "status_code": 409, "detail": " ".join(travel.lines),
                **({"shortfall": dict(travel.stock), "offered_turn": _sections.turn_count_of(session)}
                   if travel.stock.get("ration") or travel.stock.get("waterskin") else {})}
    if travel.refused:
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": " ".join(travel.lines)}
    from app.apps.rpg.session.turn.world_tick import clock_minute

    door = entry(_d(_sections.simulation_state_of(session)), planned.target_id,
                 arrives=clock_minute(session) + int(travel.minutes or 0))  # shut by the time the road gets there
    if door is not None:
        detail = " ".join(door.lines) + (" Say so if you mean to go in anyway, or to sneak in." if door.ask else "")
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": detail}
    from dataclasses import replace

    from app.apps.rpg.rules.routines import hero_location

    # A visit left behind ends; the law comes first, as on any turn (an arrest waiting, a stop, a report).
    def went(plan: PlannedAction, way: Any) -> Resolution | None:
        done = law_around(plan, session, lambda current: trespassed(current, journey(current, way, told=False), plan))
        if done is None:  # never: a journey always resolves
            return None
        ended, _ = reduce(dict(session), done.changes)  # where the hero is: arrived, or taken in after a death
        return replace(done, action_result={
            "kind": "map_travel", "current_location_id": hero_location(_d(_sections.simulation_state_of(ended))),
            "detail": " ".join(done.lines)})

    resolution = went(planned, travel)
    if resolution is None:
        return {"ok": False, "error": "map_travel_refused", "status_code": 409, "detail": " ".join(travel.lines)}
    reading = IntentCandidate(family="move", target_id=planned.target_id, target_kind="place", confidence=1.0,
                              reason="map_travel")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution,
                            resolve=lambda plan: went(plan, resolve_travel(plan, session)))


def _structured_turn(ctx: Any, action: dict[str, Any]) -> dict[str, Any]:
    """A grid move or attack in a fight (``session/turn/tactical.py``): the campaign revision the player saw is its
    only token; what the fight refuses refuses the request, with no turn taken."""
    from dataclasses import replace

    from app.apps.rpg.session.turn.tactical import GridRefusal, grid_answer, grid_command, map_for_turn
    from app.apps.rpg.world.tactical_spatial import TacticalSpatialError

    session = _load(ctx, fold=action.get("type") != "rewind")
    if not session:
        return {"ok": False, "error": "session_not_found"}
    revision = int(_d(_sections.runtime_state_of(session)).get("state_revision") or 0)
    if action.get("expected_campaign_revision") is not None and int(action["expected_campaign_revision"]) != revision:
        return {"ok": False, "error": "stale_tactical_campaign_revision", "status_code": 409,
                "message": f"expected={action['expected_campaign_revision']}:current={revision}"}
    count = _sections.turn_count_of(session) + 1
    if action.get("type") == "loadout":
        return _loadout_turn(ctx, session, action)
    if action.get("type") == "map_travel":
        return _map_travel_turn(ctx, session, action)
    if action.get("type") == "ability":
        return _ability_turn(ctx, session, action)
    if action.get("type") == "let_go":
        return _let_go_turn(ctx, session, action)
    if action.get("type") == "hotbar":
        return _hotbar_turn(ctx, session, action)
    if action.get("type") in {"grow", "learn"}:
        return _grow_turn(ctx, session, action, count)
    if action.get("type") == "rewind":
        return _rewind_turn(ctx, session, action)
    if action.get("type") == "card":
        return _card_turn(ctx, session, action)
    if action.get("type") == "preference":
        return _preference_turn(ctx, session, action)
    if action.get("type") == "direction":
        return _direction_turn(ctx, session, action)
    if action.get("type") == "settings":
        return _settings_turn(ctx, session, action)
    if action.get("type") == "story_arc":
        return _story_arc_turn(ctx, session, action)
    if action.get("type") == "undertaking":
        return _undertaking_turn(ctx, session, action, count)
    if action.get("type") == "matter":
        return matter_turn(ctx, session, action)
    if action.get("type") == "life_story":
        return life_story_turn(ctx, session, action)
    try:
        _, snapshot = map_for_turn(_s(action.get("map_instance_id")), campaign_id=ctx.session_id)
        turn, resolution = grid_command(session, snapshot, action=action,
                                        command_id=_s(action.get("command_id")) or f"grid:{count}")
    except GridRefusal as exc:
        return {"ok": False, "error": "fight_refused", "status_code": 409, "detail": exc.said,
                **({"asks": list(exc.asks)} if exc.asks else {})}
    except (KeyError, TacticalSpatialError) as exc:
        return {"ok": False, "error": str(exc).strip("'"), "status_code": 404 if isinstance(exc, KeyError) else 409}
    resolution = replace(resolution, action_result=grid_answer(snapshot, action, turn, resolution))
    attacks = action.get("type") == "tactical_attack"
    planned = PlannedAction(mechanic="fight", target_id=_s(action.get("target_id")), ticks=0,
                            reason="grid_attack" if attacks else "grid_move")
    if action.get("type") == "tactical_attack" and action.get("roll_first") is True:
        # The grid's attack, rolled by the player (dice.md): offered first; Roll sends it again without the ask.
        from app.apps.rpg.rules.dice import offered

        shown = offered(resolution.rolls)
        if shown is not None:
            return offer_result(ctx.session_id, _s(ctx.player_input), {**shown, "card": {}}, trace_id=_s(ctx.trace_id))
    reading = IntentCandidate(family="attack" if planned.reason == "grid_attack" else "move",
                              target_id=planned.target_id or None, confidence=1.0, reason=planned.reason)
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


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
    from app.apps.rpg.session.chatter_join import join, let_go, overheard
    from app.apps.rpg.session.turn.dialogue import end_joining, hold_reply, settle_held_reply, start_joining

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
    try:
        refused = start_joining(session, _s(ctx.session_id), _s(_d(ctx.action).get("joining")), addressee)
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
        resolution = resolve_turn(planned, session, text)
    finally:
        held = settle_held_reply()
        end_joining()
        let_go()
    if resolution is None:  # the rule found nothing to do here: the attempt is told, and changes nothing
        planned, resolution = PlannedAction(mechanic="act", ticks=1, reason=f"unresolved:{planned.mechanic}"), free_action(session)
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


def _card_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A card the player clicked (EV-9): the reading it carries, planned directly, with no model call. A card from an
    older turn, or one whose reading the scene cannot take, is refused, with no turn taken."""
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.scene import hero_abilities, scene_view

    card = _d(action.get("card"))
    turn_count = _sections.turn_count_of(session)
    if card.get("offered_turn") is not None and int(card["offered_turn"]) != turn_count:
        return {"ok": False, "error": "stale_card", "status_code": 409,
                "detail": "That choice was offered before your last turn; choose again."}
    simulation = _d(_sections.simulation_state_of(session))
    if _s(card.get("family")) == "spare":  # its own turn: not a reading, so no scene has it
        return _spare_turn(ctx, session, action, _s(card.get("target_id")))
    scene = scene_view(simulation, _d(_sections.runtime_state_of(session)), hero_abilities(session))
    readings = valid_readings([{**card, "confidence": 1.0}], scene)
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    planned = None
    if readings:
        reading = replace_reading(readings[0], reason=readings[0].reason if readings[0].family == "check" else "card")
        planned = plan_action(reading, fighting=fighting)
        if planned is not None and card.get("confirm_supplies") is True:  # asked first, the player went on
            planned = planned.model_copy(update={"confirmed": True})
        if planned is not None and planned.mechanic == "fight" and isinstance(card.get("leaving"), list):
            planned = planned.model_copy(update={"leaving": tuple(map(_s, card["leaving"]))})  # struck as they go
        if planned is not None and planned.mechanic in {"travel", "ride"}:  # the means a card chose (travel-modes, 11)
            from app.apps.rpg.session.turn.planning import means_fields

            planned = planned.model_copy(update=means_fields(card))
        if planned is not None and planned.mechanic == "travel" and card.get("enter") in {"open", "sneak"}:
            planned = planned.model_copy(update={"entering": card["enter"]})  # going in anyway (crime-and-law.md, 6)
        if planned is not None and planned.mechanic == "trade" and _s(card.get("for_journey")):  # stocking up
            planned = planned.model_copy(update={"for_journey": _s(card.get("for_journey"))})
    if not readings or planned is None:
        return {"ok": False, "error": "card_refused", "status_code": 409, "detail": "That cannot be done now."}
    text = _s(ctx.player_input)
    resolution = resolve_turn(planned, session, text)
    if resolution is None:
        planned, resolution = PlannedAction(mechanic="act", ticks=1, reason=f"unresolved:{planned.mechanic}"), free_action(session)
    # A card the player has not rolled yet (a suggestion, an answer) is offered first, as a typed line is (dice.md).
    offer = None if card.get("rolled") is True else roll_offer(session, resolution, offer_card(planned, reading))
    if offer is not None:
        return offer_result(ctx.session_id, text, offer, trace_id=_s(ctx.trace_id))
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=text, action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution,
                            resolve=lambda plan: resolve_turn(plan, session, text))


def _preference_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A wish for the story the game master's panel offered and the player confirmed (EV-0): noted, with no time; one
    the rules do not keep refuses the request, with no turn taken."""
    from app.apps.rpg.rules.direction import note_preference
    from app.apps.rpg.session.turn.resolution import Resolution

    noted = note_preference(_d(_sections.simulation_state_of(session)), _s(action.get("kind")), _s(action.get("value")))
    if noted.refused:
        return {"ok": False, "error": "preference_refused", "status_code": 409, "detail": " ".join(noted.lines)}
    resolution = Resolution(noted.changes, noted.lines, told=False,
                            action_result={"kind": "preference", "detail": " ".join(noted.lines)})
    planned = PlannedAction(mechanic="note_preference", ticks=0, reason=_s(action.get("kind")))
    reading = IntentCandidate(family="status", confidence=1.0, reason="preference")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _direction_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A direction the player gave the game master from its panel, or one they withdrew (game-master-directions.md):
    noted, with no time; the game master is asked after the turn commits. One the rules refuse (empty, too long, too
    many standing, no longer standing) refuses the request, with no turn taken."""
    from app.apps.rpg.rules.direction import give_direction, withdraw_direction
    from app.apps.rpg.session.turn.resolution import Resolution

    simulation = _d(_sections.simulation_state_of(session))
    withdrawn = _s(action.get("withdraw"))
    noted = (withdraw_direction(simulation, withdrawn) if withdrawn
             else give_direction(simulation, _s(action.get("text")), turn=_sections.played_turns_of(session) + 1))
    if noted.refused:
        return {"ok": False, "error": "direction_refused", "status_code": 409, "detail": " ".join(noted.lines)}
    resolution = Resolution(noted.changes, noted.lines, told=False,
                            action_result={"kind": "direction", "detail": " ".join(noted.lines)})
    planned = PlannedAction(mechanic="note_preference", ticks=0, reason="direction")  # a wish for the story, in words
    reading = IntentCandidate(family="status", confidence=1.0, reason="direction")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _settings_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """The campaign's settings changed from the play screen's panel (settings.md): the game's own line, with no
    time and no model call; one the rules refuse (no such setting, nothing new, easier in hardcore) refuses the
    request, with no turn taken."""
    from app.apps.rpg.rules.settings import change  # the mechanic's owning rule
    from app.apps.rpg.session.turn.resolution import Resolution

    changed = change(_d(_sections.simulation_state_of(session)), _d(action.get("settings")))
    if changed.refused:
        return {"ok": False, "error": "settings_refused", "status_code": 409, "detail": " ".join(changed.lines)}
    resolution = Resolution(changed.changes, changed.lines, told=False,
                            action_result={"kind": "settings", "detail": " ".join(changed.lines)})
    planned = PlannedAction(mechanic="settings", ticks=0, reason="settings")
    reading = IntentCandidate(family="status", confidence=1.0, reason="settings")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _story_arc_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any]) -> dict[str, Any]:
    """A choice a story thread offers (main-story.md, 3 and 6): Retry or Let it go, Begin or Decline; no time and no
    model call. One the thread does not offer refuses the request, with no turn taken."""
    from app.apps.rpg.rules.arc.choices import choose  # the mechanic's owning rule
    from app.apps.rpg.session.turn.resolution import Resolution

    revision = int(_sections.state_revision_of(_sections.runtime_state_of(session)) or 0)
    chosen = choose(_d(_sections.simulation_state_of(session)), _s(action.get("thread_id")), _s(action.get("choice")),
                    revision=revision)
    if chosen.refused:
        return {"ok": False, "error": "story_arc_refused", "status_code": 409, "detail": " ".join(chosen.lines)}
    resolution = Resolution(chosen.changes, chosen.lines, told=False,
                            action_result={"kind": "story_arc", "detail": " ".join(chosen.lines)})
    planned = PlannedAction(mechanic="story_arc", ticks=0, reason=_s(action.get("choice")))
    reading = IntentCandidate(family="status", confidence=1.0, reason="story_arc")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


def _undertaking_turn(ctx: Any, session: dict[str, Any], action: dict[str, Any], count: int) -> dict[str, Any]:
    """The hero's move in what someone is up to (undertakings.md, sections 8 and 9): listening closer to two people's
    talk, or one of the moves of section 9 on an undertaking the hero knows of. A move it can't take refuses the
    request with its reason, with no turn taken."""
    from app.apps.rpg.rules.undertakings import figures as F
    from app.apps.rpg.rules.undertakings import giving
    from app.apps.rpg.rules.undertakings.finding import listen  # the mechanic's owning rule
    from app.apps.rpg.rules.undertakings.moves import MOVES, move
    from app.apps.rpg.rules.undertakings.played import MOVES as DAY_MOVES
    from app.apps.rpg.session.turn.resolution import Resolution

    name = _s(action.get("move"))
    simulation = _d(_sections.simulation_state_of(session))
    if name == "listen":
        done = listen(simulation, conversation_id=_s(action.get("conversation_id")),
                      speakers=[_s(npc) for npc in _l(action.get("speakers"))][:2], turn_key=f"turn:{count}")
    elif name in MOVES or name in DAY_MOVES:
        done = move(simulation, name, undertaking_id=_s(action.get("undertaking_id")), target=_s(action.get("target")),
                    step=_s(action.get("step")), choice=_s(action.get("choice")), price=action.get("price") is True,
                    turn_key=f"turn:{count}", money=_s(action.get("money")))
    elif name in giving.MOVES:  # coin for a trouble, by its id
        done = giving.move(simulation, name, trouble_id=_s(action.get("trouble_id")), target=_s(action.get("target")),
                           money=_s(action.get("money")), turn_key=f"turn:{count}")
    else:
        return {"ok": False, "error": "undertaking_refused", "status_code": 409, "detail": "That cannot be done now."}
    if done.refused:
        return {"ok": False, "error": "undertaking_refused", "status_code": 409, "detail": " ".join(done.lines)}
    minutes = F.MOVE_MINUTES[name]
    resolution = Resolution(timed_changes(session, done.changes, minutes), done.lines, minutes=minutes,
                            needs="standard_turn", paced=True, rolls=done.rolls,
                            action_result={"kind": "undertaking", "move": name, "detail": " ".join(done.lines)})
    planned = PlannedAction(mechanic="undertaking", ticks=1, reason=name)
    reading = IntentCandidate(family="status", confidence=1.0, reason="undertaking")
    request = TurnRequest(kind="structured_action", session_id=ctx.session_id, text=_s(ctx.player_input), action=action)
    return run_planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution)


__all__ = ["apply_planned_turn_stage", "command_for", "plan_player_text", "present_addressee", "run_planned_turn",
           "run_world_tick_turn", "turn_consequences"]

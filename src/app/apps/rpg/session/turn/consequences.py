"""What follows from a turn's changes: quests, people, the journal, what is offered and what the story does next."""
from __future__ import annotations

from typing import Any, Mapping, Sequence
from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import JournalWritten, StateChange, TimeAdvanced
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE, WITNESSED
from app.apps.rpg.narration.campaign_journal_runtime import advance_campaign_journal_for_turn
from app.apps.rpg.narration.presentation.outcome_facts import Suggestion
from app.apps.rpg.rules.character import author, events
from app.apps.rpg.rules.combat import hero_turn
from app.apps.rpg.rules.contracts import paced_minutes
from app.apps.rpg.rules.exploration import rooms_cleared
from app.apps.rpg.rules.hero_knowledge import entries_met
from app.apps.rpg.rules.intrigue.as_seen import as_seen, read
from app.apps.rpg.rules.intrigue.hiding import concealed
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.rules.later import Cause, FactPass
from app.apps.rpg.rules.life_stories import turns as life_stories
from app.apps.rpg.rules.noticing import kept
from app.apps.rpg.rules.places.known import learned
from app.apps.rpg.rules.pressures import said_once
from app.apps.rpg.rules.quest.matters import out_of_reach
from app.apps.rpg.rules.quest.progress import QuestNotice
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.secrets import meaning_overlap, meaning_words
from app.apps.rpg.rules.word.deeds import presence
from app.apps.rpg.session.turn.consequence_steps import STEPS, TurnSoFar
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.seen import before_the_fooled
from app.apps.rpg.session.turn.suggestions import choices, dealt, suggestions
from app.apps.rpg.session.turn.turn_world import TurnWorld
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.session.turn.resolved import MINUTES_PER_TICK, Resolution


def _to_do(document: Mapping[str, Any]) -> list[str]:
    """What the hero's quests ask next, the newest first: what the day's journal page ends on."""
    quests = _l(_d(_sections.quest_state_of(_sections.simulation_state_of(document))).get("quests"))
    return [f"{_s(quest.get('title'))}: {_s(quest.get('objective')).rstrip('.')}." for quest in map(_d, reversed(quests))
            if quest.get("status") == "active" and _s(quest.get("title")) and _s(quest.get("objective"))][:2]


def _journal(document: Mapping[str, Any], *, text: str, turn_index: int, summary: str, story: str = "",
             witnessed: Mapping[str, Any] | None = None, guise: bool = False, aside: bool = False) -> JournalWritten:
    """The day's journal with a turn in it: ``text``, the player's own words, and what came of them; or, ``aside``, what
    happened as the turn began."""
    state = _d(document.get("state"))
    runtime_state = advance_campaign_journal_for_turn(
        runtime_state=_d(_sections.runtime_state_of(document)),
        turn_index=turn_index,
        player_input=text,
        # The game's own lines are the day's record (the journal reads a resolved result's summary).
        turn_contract={"player_input": text, "turn_index": turn_index, "resolved_result": {"summary": summary}},
        turn_result={"player_action": text},
        calendar_snapshot=_d(_d(state.get("world")).get("environment") or state.get("environment_snapshot")),
        player_context={
            "personality_profile": _d(state.get("player_personality_profile")),
            "metadata": _d(state.get("metadata")),
            "character_identity": _d(state.get("character_identity")),
        },
        # Where it happened, without quest notices: what a person here is told just happened (real-people.md, 4).
        # With who was there and who missed something in it (conduct-and-character.md, step 1b).
        happened={"place": hero_location(_d(_sections.simulation_state_of(document))), "text": story,
                  WITNESSED: dict(witnessed or {}), TOLD_GUISE: guise},
        to_do=_to_do(document),
        aside=aside,
    )
    return JournalWritten(calendar=_d(_sections.campaign_calendar_of(runtime_state)),
                          journal=_d(_sections.player_journal_of(runtime_state)))


def told_at_the_start(session: Mapping[str, Any], told: Sequence[str], changes: Sequence[StateChange], *,
                      turn_index: int) -> list[StateChange]:
    """The journal's note of what the load folded in and the hero is ``told`` of (Q-1130): it had happened as the turn
    began, so it is noted where they were then (``session``), with who was there, apart from the turn's own entry,
    which a turn refused or time passing doesn't have. The people there and the storyteller know it from then on."""
    if not told:
        return []
    simulation = _d(_sections.simulation_state_of(session))
    return [_journal(session, text="", turn_index=turn_index, summary=" ".join(told), aside=True,
                     story=" ".join(line for line in _story(told) if not isinstance(line, Cause)),
                     witnessed=kept(simulation, changes, presence(simulation)),
                     guise=before_the_fooled(simulation, read(simulation)))]


def there_at_the_start(session: Mapping[str, Any], simulation: Mapping[str, Any],
                       changes: Sequence[StateChange]) -> dict[str, Any]:
    """The marks of a return whose recap tells what the load folded in, for its interaction: who was there for it, so
    that the storyteller and those people have it on the next turns (Q-1130). ``simulation`` as ``changes`` left it."""
    began = _d(_sections.simulation_state_of(session))
    witnessed = kept(simulation, changes, presence(began))
    return {**({WITNESSED: witnessed} if witnessed else {}),
            **({TOLD_GUISE: True} if before_the_fooled(began, read(began)) else {})}


def _offered(document: dict[str, Any], planned: PlannedAction | None, asked: tuple[Any, ...] = (), *,
             replies: tuple[str, ...] = (), replying_to: str = "",
             written: Sequence[Mapping[str, Any]] = (), first: Sequence[Suggestion] = ()) -> dict[str, Any]:
    """What the play screen offers after the turn (RQ-7.3): suggestions from the scene, and the answers to the
    game's question when it asked one. ``replies``: what the hero might say next to ``replying_to`` (an id), who
    just answered (rules/dialogue/replies.py). ``written``: what the turn did to the maps, not yet committed. ``first``: what goes before the scene's own."""
    answers: list[dict[str, Any]] = dealt(document, list(asked))  # a rule's own question (a journey asked first)
    if not answers and planned is not None and planned.mechanic == "clarify":
        answers = (dealt(document, [Suggestion(label=command, command=command, action=dict(action))
                          for command, action in zip(planned.options, planned.option_actions or ({},) * len(planned.options))])
                   if planned.options else dealt(document, choices(document, planned.reason)))
    return {"suggestions": dealt(document, [*first, *suggestions(document, replies=replies, replying_to=replying_to,
                                                                 written=written)]),
            "choices": answers}


def _named_to_the_player(session: Mapping[str, Any], planned: PlannedAction, refused: bool) -> tuple[str, str | None]:
    """The mechanic and target the turn's report names: its own, but for an ending of a deep quest tried in words
    before it can be taken. That there is such an ending stays on the server (deep-quests.md, 6): the turn is the
    hero's own try, at whoever they were speaking to."""
    if (planned.mechanic != "settle" or not refused
            or not out_of_reach(_d(_sections.simulation_state_of(session)), planned.target_id or "")):
        return planned.mechanic, planned.target_id
    focus = _s(_d(_d(_sections.runtime_state_of(session)).get("dialogue_focus")).get("target_id"))
    return "act", focus or None


def _knowledge(work: TurnWorld, applied: Sequence[StateChange], *, session: Mapping[str, Any],
               met_any: bool = True) -> list[StateChange]:
    """What the turn showed the hero, in the record of what they know (``rules/hero_knowledge.py``, EV-1; not on a
    turn in which they did nothing, ``met_any`` false), and what they learned of the world's buildings
    (``rules/places/known.py``), against ``session``, the campaign as the turn found it."""
    simulation = work.simulation
    met: list[StateChange] = [*entries_met(simulation, applied),
                              *rooms_cleared(simulation, applied)] if met_any else []  # a site's room beaten or looted (EV-10)
    return work.fold([*met, *learned(_d(_sections.simulation_state_of(session)), simulation, applied)])


def led_to(work: TurnWorld, applied: Sequence[StateChange], *, player: bool = True, seen: dict[str, Any] | None = None,
           start: int | None = None, before: Mapping[str, Any] | None = None, whom: Reading | None = None,
           told: Sequence[str] = ()) -> list[str]:
    """What the turn led to, in ``work``, a part of the turn with no changes yet (``TurnWorld.part``): each step of
    ``consequence_steps.STEPS`` in its order, its changes written as those they are about saw them
    (stealth-and-intrigue.md, 7) before the next one reads. What is said of them, each line once. The arguments are
    ``TurnSoFar``'s: ``player`` is false in a turn in which the hero did nothing, and ``seen`` is who was there, none
    then or while the hero was away; ``told``, what the turn has already said, which isn't said again with its cause."""
    turn = TurnSoFar(work=work, applied=applied, player=player, seen=seen, start=start, before=before,
                     whom=whom or read(work.simulation), met=concealed(work.simulation) is None,
                     revision=int(_sections.state_revision_of(work.runtime) or 0), told=tuple(told))
    for step in STEPS:
        if step.met and not turn.met:
            continue
        made, said = step.run(turn)
        work.fold(as_seen(work.simulation, made, turn.whom) if made else [], said)
    return said_once(work.lines)


def turn_consequences(document: Mapping[str, Any], applied: list[StateChange], *, facts: FactPass | None = None,
                      **told: Any) -> tuple[dict[str, Any], list[StateChange], list[str]]:
    """:func:`led_to` on a copy of ``document``, which stays as it is: the copy, the changes and the lines."""
    work = TurnWorld.of(document, facts or FactPass.after(_d(_sections.simulation_state_of(document)), applied))
    lines = led_to(work, applied, **told)
    return work.document, work.changes, lines


def _people_changed(work: TurnWorld, session: Mapping[str, Any], applied: Sequence[StateChange], *, turn_id: str,
                    facts: Mapping[str, Any] | None) -> tuple[list[StateChange], list[str]]:
    """Last of the rules in both kinds of turn, over everything in the turn's list of changes (conduct-and-character.md,
    6): what happened to people, noted for the day's rule to look at, and the author's word on whom a fact that came
    to hold has changed, against ``facts``, those the campaign was loaded with. Then the life stories' record, over all
    of it (life-stories.md, 4), with what the player is told of it."""
    before = _d(_sections.simulation_state_of(session))
    made = work.fold([*events.noted(before, work.simulation, applied, turn_id=turn_id),
                      *author.written(work.simulation, facts)])
    told, lines = life_stories.kept(before, work.simulation, [*applied, *made])
    return [*made, *work.fold(told)], lines


def _story(lines: Sequence[str]) -> list[str]:
    """What a turn led to, less the quest notices its What changed card shows (storytelling.md, 4)."""
    return [line for line in lines if not isinstance(line, QuestNotice)]


SAID_ALREADY, SAID_WORDS = 0.6, 6  # of a line's meaning words, held by the answer above it; and a line of so many


def _not_said(lines: Sequence[str], scene: str) -> list[str]:
    """``lines`` less those the speaker's own answer has just said: a step's line tells what they told the hero, and
    under their words it read as the same thing twice. The journal keeps it."""
    return [line for line in lines
            if len(meaning_words(line)) < SAID_WORDS or meaning_overlap(line, scene) < SAID_ALREADY]


def _paced(session: Mapping[str, Any], resolution: Resolution) -> Resolution:
    """An ordinary action's time at the campaign's time pace (settings.md): its minutes, and the ticks of the clock
    it is counted in; a time the action names is as long as it says (``Resolution.paced``)."""
    if not resolution.paced or not resolution.minutes:
        return resolution
    minutes = paced_minutes(_d(_sections.simulation_state_of(session)), resolution.minutes)
    if minutes == resolution.minutes:
        return resolution
    timed = TimeAdvanced(ticks=-(-minutes // MINUTES_PER_TICK), minutes=minutes)
    return replace(resolution, minutes=minutes,
                   changes=[timed if isinstance(change, TimeAdvanced) else change for change in resolution.changes])


def turn_still_open(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether a fight was on and the hero's turn in it goes on (action-points.md, 7): the same fight, in the same
    round, is still the hero's. A step on the grid, a blow with points left after it, or a command the fight refuses, ends
    no turn; nor does the blow that opens the fight, when the hero can do more."""
    was, now = (_d(_sections.combat_state_of(_d(_sections.simulation_state_of(doc)))) for doc in (before, after))
    if now.get("active") is not True:
        return False
    if was.get("active") is not True or _s(was.get("encounter_id")) != _s(now.get("encounter_id")):
        return hero_turn.acted(now)
    return int(was.get("round") or 1) == int(now.get("round") or 1)

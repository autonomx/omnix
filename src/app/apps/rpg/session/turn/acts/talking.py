"""Words said to somebody, and a quest taken on or tended."""
from __future__ import annotations

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import people, wordless
from app.apps.rpg.foundation.state.reads import person_name
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import visiting
from app.apps.rpg.rules.player.requests import accept_quest, manage_quest
from app.apps.rpg.rules.quest.leads import note_lead
from app.apps.rpg.rules.quest.progress import taken_on, told_to
from app.apps.rpg.rules.wording import sentence
from app.apps.rpg.session.turn.acts.play import not_here, Play, present
from app.apps.rpg.session.turn.dialogue import resolve_dialogue, speaker_for
from app.apps.rpg.session.turn.resolved import done_in, MINUTES_PER_TICK, refuse, Resolution
from app.apps.rpg.session.turn.suggestions import card
from app.apps.rpg.session.turn.unplayed import nothing_for

HEARERS_OFFERED = 6

def talk(play: Play) -> Resolution:
    planned, session, simulation, slots = play.planned, play.session, play.simulation, play.slots
    if kept := visiting.refused(simulation, planned, slots):
        return refuse(session, [kept])
    spoken_to = speaker_for(simulation, _d(_sections.runtime_state_of(session)), planned.target_id)
    if spoken_to and wordless(simulation, planned.target_id):
        babe = sentence(_s(_d(people(simulation).get(planned.target_id)).get("name")) or "the child")
        return done_in(session, MINUTES_PER_TICK, [],
                       [f"{babe} is too young for words, and answers with sounds and looks alone."],
                       needs="standard_turn")
    # Telling the one who offers a quest that they will do it takes it on, in the words the player chose; what they
    # then say is said to someone who has.
    offered, heard, step = taken_on(simulation, spoken_to, slots.step), session, slots.step
    took = accept_quest(simulation, offered) if offered else None
    if took is not None and took.refused:
        step = ""
    elif took is not None:
        heard = reduce(dict(session), took.changes)[0]
    answer = resolve_dialogue(heard, planned.target_id, play.text, topics=slots.topics, step=step,
                              manner=slots.manner, given_name=slots.given_name)
    if answer is None:
        return not_here(session, simulation, planned.target_id) or (
            nothing_for(session, "talk") if planned.target_id else to_whom(play))
    if answer.refused:  # a name the hero can't give now (stealth-and-intrigue.md, 6): asked before anything is said
        return refuse(session, answer.lines)
    speech = ({"speaker_id": answer.speaker_id, "speaker": answer.speaker_name, "line": answer.line,
               "scene": answer.scene, "written_by_model": answer.written_by_model,
               **({"also": dict(answer.also)} if answer.also else {})} if answer.line else None)
    # What was said may start a game master's story (dynamic-quests.md, 1): judged by the rules, not the words.
    # A promise that takes on a quest they offered is that quest's, and starts no other.
    taking = [] if took is None or took.refused else took.changes
    lead = note_lead(simulation, answer.speaker_id, answer.changes, pledge=slots.pledge and not taking,
                     topics=slots.topics, revision=play.revision)
    return done_in(session, MINUTES_PER_TICK, [*taking, *answer.changes, *lead],
                   [*(took.lines if took is not None else []), *answer.lines], needs="standard_turn", speech=speech,
                   paced=True, replies=answer.replies)


def to_whom(play: Play) -> Resolution:
    """Words said to no one in particular where several could answer: whom they are for is asked, and the same words go to
    whoever is chosen. No time passes."""
    simulation, slots = play.simulation, play.slots
    hearers = [_s(who) for who in present(simulation) if not wordless(simulation, _s(who))]
    choices = tuple(card(person_name(simulation, who), play.text, "talk", who, topics=list(slots.topics), manner=slots.manner)
                    for who in hearers[:HEARERS_OFFERED])
    return nothing_for(play.session, "talk", choices=choices,
                       line="Whom do you say it to?" if hearers else "There is no one here to hear you.")


def quest(play: Play) -> Resolution:
    planned, slots = play.planned, play.slots
    if slots.quest_action:  # tending the quest log is said by the game
        asked = manage_quest(play.simulation, planned.target_id, slots.quest_action)
        return done_in(play.session, asked.minutes, asked.changes, asked.lines, refused=asked.refused, told=False)
    if slots.step:
        giver = told_to(play.simulation, planned.target_id, slots.step)
        if giver in present(play.simulation):  # said to them: a talk
            return talk(play.instead(mechanic="talk", target_id=giver))
    asked = accept_quest(play.simulation, planned.target_id)
    return done_in(play.session, asked.minutes, asked.changes, asked.lines, refused=asked.refused,
                   needs=None if asked.refused else "standard_turn", told=not asked.refused)


__all__ = ["quest", "talk"]

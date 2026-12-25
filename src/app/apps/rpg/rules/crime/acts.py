"""Acts the other resolvers make crimes of (docs/rpg/design/crime-and-law.md, sections 5 and 7). Pure.

- **assault:** a fight with a person of the world that the hero started, under a law; seen by everyone present. One
  fight, one charge: the fight keeps ``charged``.
- **resisting:** breaking away from an arrest, or fighting the watch; one charge for the fight
  (``rules/crime/arrest.resisted``).
- **killing:** finishing a yielded person (Q-182), a new act even in a fight the other side started; seen by everyone
  present, and reported at once where there is a law.

Self-defence (a fight the person started, a road fight, a toll band) is no offence. The fight's own regard and
memories (``attacked``, ``saw_an_attack``) stand; the crime rules add only the act and the offence.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import ActCommitted, StateChange
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime import record as R

STRIKES = frozenset({"attack", "ability", "charge", "close_in", "keep_striking", "throw"})
SEEN_BY_ALL = "failure"  # an act in the open: every notice roll is a certainty (section 7's failure column)


def seen_by_all(simulation: Mapping[str, Any], *, kind: str, victim_id: str, turn_key: str, n: int,
                ) -> tuple[ActCommitted, list[dict[str, Any]]]:
    """An act done in the open (an attack, a finishing): everyone present noticed, and each decided (section 7). The
    victim, already in the fight or dead, decides nothing."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.marks import marked

    here = routines.hero_location(simulation)
    law_id = L.law_at(simulation, here)
    who = N.present(simulation, "")
    noticed = [npc for npc in (*who.awake, *who.sleepers) if npc != victim_id]
    decisions = N.decisions(simulation, noticed, victim_id="", law_id=law_id, took=False)
    act = ActCommitted(act_id=f"act:{turn_key}:{n}", law_id=law_id, kind=kind, place_id=here, victim_id=victim_id,
                       present=noticed, companions=list(N.companions_at(simulation)), decisions=decisions,
                       band=SEEN_BY_ALL, outcome="done", day=L.today(simulation), minute=L.now(simulation))
    act = marked(simulation, act)
    return act, [dict(row) for row in act.decisions]


def assault(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str) -> tuple[list[StateChange], list[str]]:
    """The hero attacked a person of the world, outside any fight: an ``assault`` where a law holds, and what is told
    of it. A guard of the law who saw it identifies it at once; a call does too. The arrest waits for the fight's end
    (``reach.law_first``)."""
    from app.apps.rpg.rules.crime.steal import react
    from app.apps.rpg.rules.crime.wanted import wanted_at_all

    if wanted_at_all(simulation, npc_id):  # a law wants them: no assault to bring them down (section 14)
        return [], []
    act, decisions = seen_by_all(simulation, kind="assault", victim_id=npc_id, turn_key=turn_key, n=0)
    if not act.law_id:
        return [], []
    reacted = react(simulation, act, decisions, victim=npc_id, in_a_fight=True)
    return [act, *reacted.changes], reacted.lines


def killing(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str) -> list[StateChange]:
    """The hero finished a yielded person: a ``killing``; where a law holds and anyone saw it, reported at once (a
    killing is never kept quiet, section 5)."""
    from app.apps.rpg.rules.crime.wanted import lawful_target

    act, _ = seen_by_all(simulation, kind="killing", victim_id=npc_id, turn_key=turn_key, n=1)
    if lawful_target(simulation, npc_id, act.law_id):  # wanted dead or alive by the law here (section 14)
        return []
    if not act.law_id:
        return []
    decisions = [{**row, "decision": "arrest" if row.get("decision") == "arrest" else "report_later",
                  "due": L.now(simulation)} for row in act.decisions]
    act = act.model_copy(update={"decisions": decisions})
    changes: list[StateChange] = [act]
    if decisions:
        changes += R.reported(simulation, act.model_dump(), how="witness")
    return changes


def fight_offences(simulation: Mapping[str, Any], combat: dict[str, Any], *, action: str, report: Mapping[str, Any],
                   turn_key: str, attacked: str, fighting: bool) -> tuple[list[StateChange], list[str]]:
    """What a fight's turn makes a crime, once a fight (``combat["charged"]``), and what is told of it: fighting or
    breaking away from the watch is ``resisting``; opening a fight on a person of the world is ``assault``.
    ``attacked`` is the person the hero opened this fight on: none in a fight they started, with a toll band or in a
    road's encounter, which are no one's crime."""
    from app.apps.rpg.rules.crime.arrest import resisted

    if combat.get("charged"):
        return [], []
    law_id = _s(combat.get("law"))
    if law_id and fighting and (action in STRIKES or report.get("reason") == "combat_fled"):
        combat["charged"] = True
        return resisted(simulation, law_id, turn_key=turn_key, look=_s(combat.get("guise"))), []
    person = world_view(simulation).person(attacked).row
    if fighting or law_id or action not in STRIKES or not person or person.get("stranger"):
        return [], []
    charged, lines = assault(simulation, attacked, turn_key=turn_key)
    if charged:
        combat["charged"] = True
    return charged, lines


__all__ = ["STRIKES", "assault", "fight_offences", "killing", "seen_by_all"]

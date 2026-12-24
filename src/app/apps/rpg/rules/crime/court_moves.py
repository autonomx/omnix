"""What the hero does at their hearing (docs/rpg/design/stealth-and-intrigue.md, section 13). Pure.

One move a turn, each kind once, at most four; then, or when everything is pleaded to, or when the hero asks for it,
the finding falls (``court.finding``).

- **Plead guilty** to one offence, or to all: a lesser finding for those. The hearing goes on for the rest.
- **Speak**: ``persuade``, ``deceive`` or ``recall_lore``, for every offence. A ``deceive`` that is believed is a lie
  told to the court, kept with the offences it got off.
- **Call somebody** with trust of 25 or more, there or in the settlement: 1 off for every offence, 2 for one who is
  respected (an office, a place of their own, a chest in their keeping).
- **Question a witness**: their points off, or one more against.
- **Pay the judge** of a corrupt watch: 3 off for every offence, or a ``bribery`` offence, which waits for the next
  arrest: this hearing's charges are read.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import HearingMoved, PresenceChanged, StateChange
from app.apps.rpg.rules.crime import court as C
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

MOST = 4  # moves at a hearing
MINUTES = 10
DIFFICULTY = 13
STRICT = {"strict": 3, "lax": -3}
TRUSTED = 25
CALLED_MOST = 6  # people offered to be called, the ones who trust the hero most
PAID_OFF = 3
OFF = {"strong": -2, "success": -1, "cost": 0, "failure": 1}  # what speaking does to the points against
SPEAK = {"persuade": "Speak for yourself", "deceive": "Tell the court a lie", "recall_lore": "Argue from the law"}
QUESTION = {"intimidate": "Lean on", "notice": "Question"}
FINDING = "finding"


@dataclass(frozen=True)
class Moved:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def _made(row: Mapping[str, Any]) -> set[str]:
    return {_s(_d(move).get("move")) for move in _l(row.get("moves"))}


def _left(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The offences still argued about: all that weren't pleaded to."""
    owned = C.pleaded(row)
    return [case for case in C.charges(simulation, row) if _s(case.get("incident_id")) not in owned]


def _questioned(row: Mapping[str, Any]) -> dict[str, list[str]]:
    """The counting witnesses, with the offences each is counted in."""
    owned = C.pleaded(row)
    out: dict[str, list[str]] = {}
    for incident, who in _d(row.get("witnesses")).items():
        for npc in _l(who) if incident not in owned else ():
            out.setdefault(_s(npc), []).append(incident)
    return out


def judge_price(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """Twice the fines of all that is charged, a killing counted as one of 60 meals."""
    charged = C.charges(simulation, row)
    fines = sum(LB.fine_outstanding(case) for case in charged if _s(case.get("kind")) != "killing")
    killings = sum(1 for case in charged if _s(case.get("kind")) == "killing")
    return 2 * (fines + killings * C.KILLING_MEALS * L.meal(simulation))


def respected(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether their word counts double: they hold an office, own a place, or keep a chest."""
    from app.apps.rpg.rules.crime.chest import keeper_of
    from app.apps.rpg.rules.crime.places import owner_of
    from app.apps.rpg.rules.politics import state as P

    if any(P.acting(_d(office)) == npc_id for government in P.polities(simulation).values()
           for office in _d(_d(government).get("offices")).values()):
        return True
    world = L.world_of(simulation)
    return any(owner_of(world, place) == npc_id or keeper_of(simulation, place) == npc_id
               for place in _d(world.get("locations")))


def callable_for(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """Who would come and speak for the hero, by their trust: grown, in the settlement, and neither the judge nor one
    of the witnesses read out."""
    from app.apps.rpg.foundation.state.kinship import minors
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.asks import gone
    from app.apps.rpg.rules.intrigue.esteem import shown_trust

    world, here = L.world_of(simulation), _s(row.get("place_id"))
    town, young = L.settlement_of(world, here) or here, minors(simulation)
    out = {_s(row.get("judge_id")), *(npc for who in _d(row.get("witnesses")).values() for npc in _l(who))}
    found = []
    for npc, where in routines.whereabouts(simulation, L.now(simulation)).items():
        trust = shown_trust(simulation, npc)
        if (trust < TRUSTED or npc in out or npc in young or not where.location_id or gone(simulation, npc)
                or (L.settlement_of(world, where.location_id) or where.location_id) != town
                or where.activity == "held"):
            continue
        found.append((-trust, npc))
    return [npc for _, npc in sorted(found)[:CALLED_MOST]]


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What the hero may do before the court now: (choice, name), without the ``law:`` before it."""
    from app.apps.rpg.rules.economy.trade import coins, purse

    row = C.hearing(simulation)
    if not C.is_open(row):
        return []
    made, left = _made(row), _left(simulation, row)
    out: list[tuple[str, str]] = []
    if left and len(_l(row.get("moves"))) < MOST:
        out.append(("plead", "Plead guilty"))
        if len(left) > 1:
            out += [(f"plead:{_s(case.get('incident_id'))}", f"Plead guilty to the {C.offence_words(simulation, case)}")
                    for case in left]
        if "speak" not in made:
            out += [(f"speak:{kind}", name) for kind, name in SPEAK.items()]
        if "question" not in made:
            out += [(f"question:{kind}:{npc}", f"{name} {C.person(simulation, npc)}")
                    for npc in _questioned(row) for kind, name in QUESTION.items()]
        if "call" not in made:
            out += [(f"call:{npc}", f"Call {C.person(simulation, npc)} to speak for you")
                    for npc in callable_for(simulation, row)]
        cost = judge_price(simulation, row)
        if ("pay" not in made and cost and L.corrupt(L.world_of(simulation), _s(row.get("law_id")))
                and purse(simulation) >= cost):
            out.append(("pay_judge", f"Offer the judge {coins(cost, simulation)}"))
    return [*out, (FINDING, "Hear the finding")]


def move(simulation: Mapping[str, Any], choice: str, *, turn_key: str) -> Moved:
    """One move at the open hearing (``choice`` one of ``choices``), and the finding when it was the last."""
    if choice not in {key for key, _ in choices(simulation)}:
        return Moved(lines=["That isn't something you can do before the court now."], refused=True)
    if choice == FINDING:
        changes, lines = C.finding(simulation, now=L.now(simulation) + MINUTES)
        return Moved(changes, lines)
    row = C.hearing(simulation)
    kind, _, what = choice.partition(":")
    if kind == "plead":
        done = _plead(simulation, row, what)
    elif kind == "speak":
        done = _speak(simulation, row, what, turn_key=turn_key)
    elif kind == "question":
        how, _, npc = what.partition(":")
        done = _question(simulation, row, how, npc, turn_key=turn_key)
    elif kind == "call":
        done = _call(simulation, row, what)
    else:
        done = _pay_judge(simulation, row, turn_key=turn_key)
    after = R.applied(simulation, done.changes)
    now = C.hearing(after)
    if len(_l(now.get("moves"))) < MOST and _left(after, now):
        return done
    changes, lines = C.finding(after, now=L.now(simulation) + MINUTES)
    return Moved([*done.changes, *changes], [*done.lines, *lines], rolls=done.rolls)


def _each(simulation: Mapping[str, Any], row: Mapping[str, Any], change: int) -> dict[str, int]:
    return {_s(case.get("incident_id")): change for case in _left(simulation, row)} if change else {}


def _plead(simulation: Mapping[str, Any], row: Mapping[str, Any], incident: str) -> Moved:
    cases = [case for case in _left(simulation, row) if not incident or _s(case.get("incident_id")) == incident]
    said = C.listed([C.offence_words(simulation, case) for case in cases])
    return Moved([HearingMoved(move="plead", incident_ids=[_s(case.get("incident_id")) for case in cases])],
                 [f"You plead guilty to the {said}."])


def _speak(simulation: Mapping[str, Any], row: Mapping[str, Any], kind: str, *, turn_key: str) -> Moved:
    from app.apps.rpg.rules.checks import check

    strictness = L.strictness(L.world_of(simulation), _s(row.get("law_id")))
    tried = check(simulation, kind, turn_key=turn_key, difficulty=DIFFICULTY + STRICT.get(strictness, 0), bare=True)
    change = OFF.get(tried.band, 1)
    lied = kind == "deceive" and change < 0
    said = ("The court is swayed." if change < 0 else "The court hears you out, and is not moved." if not change else
            "It does you no good: the court thinks the worse of you for it.")
    return Moved([*tried.changes, HearingMoved(move="speak", who=kind, band=tried.band, lie=lied,
                                               points=_each(simulation, row, change))],
                 [*tried.lines, said, *(["If it ever comes out that you lied, that is perjury."] if lied else [])],
                 rolls=tried.rolls)


def _question(simulation: Mapping[str, Any], row: Mapping[str, Any], kind: str, npc: str, *, turn_key: str) -> Moved:
    from app.apps.rpg.rules.checks import check

    tried = check(simulation, kind, npc, turn_key=turn_key, difficulty=DIFFICULTY)
    name, incidents = C.person(simulation, npc), _questioned(row)[npc]
    if tried.band == "failure":
        points, said = dict.fromkeys(incidents, 1), f"{name} stands by what they saw, and the court believes them."
    else:
        counts = {one: len(_l(_d(row.get("witnesses")).get(one))) for one in incidents}
        points = {one: C.tier(count - 1) - C.tier(count) for one, count in counts.items()}
        said = f"{name} is no longer sure what they saw."
    return Moved([*tried.changes, HearingMoved(move="question", who=npc, band=tried.band, points=points)],
                 [*tried.lines, said], rolls=tried.rolls)


def _call(simulation: Mapping[str, Any], row: Mapping[str, Any], npc: str) -> Moved:
    from app.apps.rpg.rules import routines

    weight = 2 if respected(simulation, npc) else 1
    place, present = routines.present_now(simulation)
    came = [] if npc in present else [PresenceChanged(location_id=place, present_npc_ids=(*present, npc))]
    return Moved([*came, HearingMoved(move="call", who=npc, points=_each(simulation, row, -weight))],
                 [f"{C.person(simulation, npc)} speaks for you" + (", and their word carries weight here."
                                                                  if weight > 1 else ".")])


def _pay_judge(simulation: Mapping[str, Any], row: Mapping[str, Any], *, turn_key: str) -> Moved:
    from app.apps.rpg.rules.crime import bribe
    from app.apps.rpg.rules.economy.trade import coins

    judge, law_id, cost = _s(row.get("judge_id")), _s(row.get("law_id")), judge_price(simulation, row)
    name = C.person(simulation, judge)
    if bribe.would_take(simulation, judge, corrupt=True, turn_key=turn_key):
        return Moved([bribe.pocketed(simulation, judge, cost),
                      HearingMoved(move="pay", who=judge, band="success", coins=cost,
                                   points=_each(simulation, row, -PAID_OFF))],
                     [f"{name} pockets {coins(cost, simulation)}, and sees much less in the charges."])
    changes, _ = bribe.turned_down(simulation, law_id, judge, turn_key=turn_key)
    return Moved([*changes, HearingMoved(move="pay", who=judge, band="failure")],
                 [f"{name} refuses the coin before the whole court. Bribery will be answered for another day."])


__all__ = ["CALLED_MOST", "DIFFICULTY", "FINDING", "MINUTES", "MOST", "Moved", "TRUSTED", "callable_for", "choices",
           "judge_price", "move", "respected"]

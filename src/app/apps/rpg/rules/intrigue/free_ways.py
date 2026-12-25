"""The ways to free somebody held (docs/rpg/design/stealth-and-intrigue.md, section 15). Pure.

Pay, talk, their own dress, a lock, or a fight: the same five from a law's cells and from captors, on what each has.
A way is offered where they are held, and only where it can be tried: nobody takes a price who isn't there, a dress is
of those who hold them, and a door nobody guards is no fight. Freeing a law's prisoner is a ``jailbreak`` (all but the
fine); freeing a captive is no offence.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    FinePaid,
    OtherDoerMoved,
    PurseChanged,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.intrigue import captives, freeing

PREFIX = "free:"
PAY, SPEAK, THREATEN, DRESS, LOCK, FORCE = "pay", "speak", "threaten", "dress", "lock", "force"
WAYS = (PAY, SPEAK, THREATEN, DRESS, LOCK, FORCE)
ROLLED = (SPEAK, THREATEN, DRESS, LOCK)
DIFFICULTY = 16
MINUTES = 10
ONE_AT_A_TIME = "You already lead somebody out: see them safe first."


@dataclass(frozen=True)
class Freeing:
    """One try. ``arrest``: the law's guards who come for the hero; ``foes``: the captors who do, and ``started``
    whether they strike first; ``frees``: whom winning that fight over the law frees."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()
    arrest: dict[str, Any] = field(default_factory=dict)
    foes: tuple[str, ...] = ()
    started: bool = False
    frees: str = ""


def _no(line: str) -> Freeing:
    return Freeing(lines=[line], refused=True)


def _here(simulation: Mapping[str, Any]) -> dict[str, captives.Held]:
    """Those held where the hero is, whom they could free: a helper is out by themself at eight."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import cells

    if cells.held(simulation):
        return {}
    here = routines.hero_location(simulation)
    return {npc: row for npc, row in captives.held(simulation).items()
            if row.place_id == here and row.why != "accomplice"}


def _on_guard(simulation: Mapping[str, Any], row: captives.Held) -> list[str]:
    """Those awake there who hold them: the law's guards on duty, or their captors."""
    from app.apps.rpg.rules.crime.reach import here_now

    return list(here_now(simulation, row.by)) if row.law else captives.watching(simulation, row.npc_id)


def _spokesman(simulation: Mapping[str, Any], npc_id: str, there: Sequence[str]) -> str:
    speaks = captives.speaker(simulation, npc_id)
    return speaks if speaks in there else next(iter(there), "")


def _group(simulation: Mapping[str, Any], row: captives.Held) -> str:
    return L.group_of(row.by) if row.law else captives.group_of(simulation, captives.row_of(simulation, row.npc_id))


def _dressed(simulation: Mapping[str, Any], row: captives.Held) -> bool:
    from app.apps.rpg.rules.intrigue.guise import passes_for

    group = _group(simulation, row)
    return bool(group) and group in passes_for(simulation)


def price(simulation: Mapping[str, Any], row: captives.Held) -> int:
    """What it costs to have them let go: their fine, 0 where their act has none; or the ransom."""
    from app.apps.rpg.rules.crime import record as R

    if not row.law:
        return captives.ransom_of(simulation, row.npc_id)
    _, act = freeing.act_of(simulation, row.npc_id)
    if not act or _s(act.get("kind")) not in R.SETTLES_WITH_COIN:
        return 0
    return R.fine_of(simulation, row.by, _s(act.get("kind")), captives._int(act.get("coins")))[0]


def _ways(simulation: Mapping[str, Any], row: captives.Held) -> list[tuple[str, str]]:
    from app.apps.rpg.rules.economy.trade import coins

    name, there = freeing.name_of(simulation, row.npc_id), _on_guard(simulation, row)
    ways: list[tuple[str, str]] = []
    cost = price(simulation, row)
    if there and cost > 0:
        what = f"{name}'s fine" if row.law else f"the ransom for {name}"
        ways.append((PAY, f"pay {what}, {coins(cost, simulation)}"))
    if there and not row.law:
        speaks = freeing.name_of(simulation, _spokesman(simulation, row.npc_id, there))
        ways += [(SPEAK, f"talk {speaks} into letting {name} go"), (THREATEN, f"threaten {speaks} into letting {name} go")]
    if there and _dressed(simulation, row):
        ways.append((DRESS, f"say that {name} is to be moved, as one of those who hold them"))
    ways.append((LOCK, f"open {name}'s cell without being seen" if row.law else f"free {name} without being seen"))
    if there:
        ways.append((FORCE, f"free {name} by force"))
    return ways


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(id, words) of every way open here now, person by person."""
    return [(f"{PREFIX}{way}|{npc}", words) for npc, row in sorted(_here(simulation).items())
            for way, words in _ways(simulation, row)]


def stays_unseen(target_id: str) -> bool:
    """Whether a way can be tried from hiding: only the lock."""
    return target_id.startswith(f"{PREFIX}{LOCK}|")


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str) -> Freeing:
    from app.apps.rpg.rules.party.members import member

    way, _, npc_id = target_id.removeprefix(PREFIX).partition("|")
    row = _here(simulation).get(npc_id)
    if row is None or way not in dict(_ways(simulation, row)):
        return _no("There is nobody here you could free like that.")
    leads = freeing.leading(simulation)
    if leads and way != PAY and member(simulation, npc_id) is None:
        return _no(ONE_AT_A_TIME)
    if way == PAY:
        return _paid(simulation, row)
    if way == DRESS:
        return _in_their_dress(simulation, row, turn_key=turn_key)
    if way == LOCK:
        return _unlocked(simulation, row, turn_key=turn_key)
    if way == FORCE:
        return _by_force(simulation, row, turn_key=turn_key)
    return _talked(simulation, row, way, turn_key=turn_key)


# -- the fine and the ransom ---------------------------------------------------------------------------------------

def _paid(simulation: Mapping[str, Any], row: captives.Held) -> Freeing:
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins, purse

    cost, name = price(simulation, row), freeing.name_of(simulation, row.npc_id)
    if purse(simulation) < cost:
        return _no(f"You don't have the {coins(cost, simulation)} for {name}.")
    if row.law:
        return _fine_paid(simulation, row, cost)
    taker = _spokesman(simulation, row.npc_id, _on_guard(simulation, row))
    account = (market_trade.household_of_person(simulation, taker, "sink:bribes") if market_trade.active(simulation)
               else "sink:bribes")
    made, said = freeing.freed(simulation, row.npc_id, "paid")
    return Freeing([PurseChanged(delta_copper=-cost, reason="ransom", counterparty=account), *made],
                   [f"You pay {freeing.name_of(simulation, taker)} {coins(cost, simulation)}.", *said], MINUTES)


def _fine_paid(simulation: Mapping[str, Any], row: captives.Held, cost: int) -> Freeing:
    """A prisoner's fine, paid as the hero's own would be: the base to the law, the rest to whom it was done to."""
    from app.apps.rpg.rules.crime import record as R
    from app.apps.rpg.rules.economy.trade import coins

    act_id, theirs = freeing.act_of(simulation, row.npc_id)
    assessed, base = R.fine_of(simulation, row.by, _s(theirs.get("kind")), captives._int(theirs.get("coins")))
    offence = {"incident_id": R.incident_of(act_id), "kind": _s(theirs.get("kind")), "victim_id": "",
               "place_id": _s(theirs.get("place_id")),
               "fine": {"assessed": assessed, "base": base, "remitted": 0, "paid": 0}}
    made, _ = R.pay_with_coin(simulation, row.by, [offence], cost, place_id=row.place_id)
    name = freeing.name_of(simulation, row.npc_id)
    return Freeing([*(change for change in made if not isinstance(change, FinePaid)),
                    OtherDoerMoved(act_id=act_id, npc_id=row.npc_id, state="served", day=L.today(simulation))],
                   [f"You pay {name}'s fine, {coins(cost, simulation)}, and {name} is let go."], MINUTES)


# -- talk ----------------------------------------------------------------------------------------------------------

def _talked(simulation: Mapping[str, Any], row: captives.Held, way: str, *, turn_key: str) -> Freeing:
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import notice as N

    speaks = _spokesman(simulation, row.npc_id, _on_guard(simulation, row))
    rolled = check(simulation, "persuade" if way == SPEAK else "intimidate", speaks, turn_key=turn_key,
                   difficulty=DIFFICULTY, second_chance=True, quick_work=True)
    made, said = freeing.freed(simulation, row.npc_id, "spoken") if rolled.band in N.DONE_BANDS else ([], [])
    return Freeing([*rolled.changes, *made], [*rolled.lines, *said], rolled.minutes, rolls=tuple(rolled.rolls))


# -- in the dress of those who hold them ----------------------------------------------------------------------------

def _in_their_dress(simulation: Mapping[str, Any], row: captives.Held, *, turn_key: str) -> Freeing:
    """They look at the coat, everyone on guard; then the one who speaks for them hears that the captive is to be
    moved. One who sees through it lets nobody go."""
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import notice as N
    from app.apps.rpg.rules.crime import steal as S
    from app.apps.rpg.rules.intrigue import marks
    from app.apps.rpg.rules.intrigue.captives_taken import morning
    from app.apps.rpg.rules.intrigue.looks import Looked, look, written

    there = _on_guard(simulation, row)
    found = [look(simulation, npc) for npc in there]
    changes = [change for one in found for change in written(simulation, one, told=not one.quiet)]
    through = [one.npc_id for one in found if not one.fooled]
    name = freeing.name_of(simulation, row.npc_id)
    if through:
        return Freeing(changes, [f"{N.named(L.world_of(simulation), through)} won't let {name} go with you."], MINUTES)
    asked = _spokesman(simulation, row.npc_id, there)
    rolled = check(simulation, "deceive", asked, turn_key=turn_key, difficulty=DIFFICULTY, second_chance=True,
                   quick_work=True)
    changes += rolled.changes
    if rolled.band not in N.DONE_BANDS:
        changes += written(simulation, Looked(asked, B.WARY, new=True), told=True)
        if not row.law:
            return Freeing(changes, rolled.lines, rolled.minutes, rolls=tuple(rolled.rolls))
        done = S._committed(simulation, replace(N.present(simulation, ""), awake=(asked,), sleepers=()),
                            kind="jailbreak", act_id=S.act_id_for(turn_key, 0), law_id=row.by, place_id=row.place_id,
                            victim_id="", taken=[], value=0, band="failure", turn_key=turn_key, changes=changes,
                            lines=list(rolled.lines), rolls=tuple(rolled.rolls))
        return Freeing(done.changes, done.lines, rolled.minutes, rolls=done.rolls, arrest=done.arrest)
    if not row.law:
        made, said = freeing.freed(simulation, row.npc_id, "disguise")
        return Freeing([*changes, *made], [*rolled.lines, *said], rolled.minutes, rolls=tuple(rolled.rolls))
    # Believed: nobody noticed a thing, until the cell is counted in the morning. What they tell of is the coat.
    now = L.now(simulation)
    left = ActCommitted(act_id=S.act_id_for(turn_key, 0), law_id=row.by, kind="jailbreak", place_id=row.place_id,
                        victim_id="", present=[npc for npc in N.present(simulation, "").awake if npc != row.npc_id],
                        companions=list(N.companions_at(simulation)), band=rolled.band, outcome="done",  # type: ignore[arg-type]
                        decisions=[{"npc_id": asked, "decision": "report_later", "due": morning(now), "saw": True}],
                        day=L.today(simulation), minute=now)
    made, said = freeing.broken_out(simulation, row.npc_id)
    return Freeing([*changes, marks.marked(simulation, left), *made], [*rolled.lines, *said], rolled.minutes,
                   rolls=tuple(rolled.rolls))


# -- in secret -----------------------------------------------------------------------------------------------------

def _unlocked(simulation: Mapping[str, Any], row: captives.Held, *, turn_key: str) -> Freeing:
    """The door opened, seen or not by those there. A captor who sees it comes for the hero, and then only the fight
    frees anybody; a guard's notice is an arrest, with the prisoner out if the lock gave."""
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import notice as N
    from app.apps.rpg.rules.crime import steal as S
    from app.apps.rpg.rules.intrigue import hiding

    rolled = check(simulation, "pick_lock", turn_key=turn_key, difficulty=DIFFICULTY, second_chance=True,
                   quick_work=True)
    changes = [change for change in rolled.changes if not isinstance(change, RegardChanged)]
    lines = [*rolled.lines[:1], *rolled.lines[2:]]
    opened, rolls = rolled.band in N.DONE_BANDS, tuple(rolled.rolls)
    name = freeing.name_of(simulation, row.npc_id)
    who = N.present(simulation, "")
    held_too = set(captives.held(simulation))  # nobody in a cell gives another away
    who = replace(who, awake=tuple(npc for npc in who.awake if npc not in held_too),
                  sleepers=tuple(npc for npc in who.sleepers if npc not in held_too))
    if row.law:
        made, said = freeing.broken_out(simulation, row.npc_id) if opened else ([], [f"{name}'s cell stays shut."])
        done = S._committed(simulation, who, kind="jailbreak", act_id=S.act_id_for(turn_key, 0), law_id=row.by,
                            place_id=row.place_id, victim_id="", taken=[], value=0, band=rolled.band, turn_key=turn_key,
                            changes=changes, lines=[*lines, *said], rolls=rolls)
        return Freeing([*done.changes, *made], done.lines, rolled.minutes, rolls=rolls, arrest=done.arrest)
    hidden = hiding.concealed(simulation)
    saw = N.seen(simulation, who, band=rolled.band, kind="jailbreak", turn_key=turn_key, law_id="", took=False,
                 others=hiding.better(rolled.band, hidden.band) if hidden else "")
    if hidden and saw.noticed:
        changes += hiding.found(simulation, saw.noticed)
    came = tuple(npc for npc in captives.watching(simulation, row.npc_id) if npc in saw.noticed)
    if came:
        return Freeing(changes, [*lines, f"{N.named(L.world_of(simulation), came)} "
                                         f"{'sees' if len(came) == 1 else 'see'} you at it."],
                       rolled.minutes, rolls=rolls, foes=came, started=True)
    if not opened:
        return Freeing(changes, [*lines, f"You can't get {name} loose."], rolled.minutes, rolls=rolls)
    made, said = freeing.freed(simulation, row.npc_id, "secret")
    return Freeing([*changes, *made], [*lines, *said], rolled.minutes, rolls=rolls)


# -- by force ------------------------------------------------------------------------------------------------------

def _by_force(simulation: Mapping[str, Any], row: captives.Held, *, turn_key: str) -> Freeing:
    """A fight with those who are there. From a law it is the jailbreak, seen by everybody, and an arrest the hero
    fights; what it frees, the turn that wins it does (``captives_day.captives_turn``)."""
    from app.apps.rpg.rules.crime import notice as N
    from app.apps.rpg.rules.crime import steal as S

    there = _on_guard(simulation, row)
    name = freeing.name_of(simulation, row.npc_id)
    if not row.law:
        return Freeing(lines=[f"You go for those who hold {name}."], foes=tuple(there))
    held_too = set(captives.held(simulation))
    who = N.present(simulation, "")
    who = replace(who, awake=tuple(npc for npc in who.awake if npc not in held_too),
                  sleepers=tuple(npc for npc in who.sleepers if npc not in held_too))
    done = S._committed(simulation, who, kind="jailbreak", act_id=S.act_id_for(turn_key, 0), law_id=row.by,
                        place_id=row.place_id, victim_id="", taken=[], value=0, band="failure", turn_key=turn_key,
                        changes=[], lines=[f"You go for {name}'s cell in front of everybody."], rolls=())
    return Freeing(done.changes, done.lines, arrest=done.arrest or {"law_id": row.by, "npc_ids": there},
                   frees=row.npc_id)


__all__ = ["DIFFICULTY", "Freeing", "PREFIX", "ROLLED", "act", "choices", "price", "stays_unseen"]

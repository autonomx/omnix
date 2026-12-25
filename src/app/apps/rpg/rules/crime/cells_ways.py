"""More ways out of the cells, and the evidence chest from outside (docs/rpg/design/stealth-and-intrigue.md, 14). Pure.

One try a day, whatever the way (``tried_day``); what a try comes to is ``cells``' (``caught``, ``away``).

- **Paying the turnkey** (only a corrupt law): twice what is charged, by ``bribe``'s rule. Let out by the back door:
  still an escape, which the turnkey reports the next morning, when the empty cell is found.
- **Talking the turnkey round:** ``persuade`` or ``deceive`` at 19, 16 when they trust the hero.
- **Help from outside:** a companion waiting in the settlement with a bond of 25 or more is asked in one turn and
  their help is used in another: the next try at the lock or past the turnkey is at 13. The try fails: the turnkey
  takes them too, until the next morning. It works: they walk out with the hero.
- **The evidence chest** (a free hero, at a jail of a law that holds things of theirs): a lock of 16, and the break-in
  it would be anywhere; in dress the turnkeys there take for the watch's, they open it themselves.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import captives_book as CB
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    CompanionReturned,
    HeldReturned,
    HelpAsked,
    HelpBrought,
    HelpSpent,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules.crime import cells
from app.apps.rpg.rules.crime import law as L

TRUSTED = 25  # a turnkey who can be talked round more easily, and a companion who will come
EASIER = 16
HELPED = 13
CHEST = 16
MINUTES = 10
PAY, TALK, LIE, ASK, EVIDENCE = "pay_turnkey", "persuade_turnkey", "deceive_turnkey", "ask_help", "evidence"
CHECKS = {TALK: "persuade", LIE: "deceive"}
BRINGS = ("key", "distraction", "coat")
BROUGHT = {"key": "a second key to the cell", "distraction": "a plan to draw the turnkey away",
           "coat": "a coat like the watch's"}


@dataclass(frozen=True)
class Tried:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()
    arrest: dict[str, Any] = field(default_factory=dict)
    attacker: str = ""


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(L.world_of(simulation).get("npcs")).get(npc_id)).get("name")) or npc_id


# -- the turnkey ----------------------------------------------------------------------------------------------------


def turnkey(simulation: Mapping[str, Any]) -> str:
    """The guard of the law on duty where the hero is held; "" for none."""
    from app.apps.rpg.rules.crime.reach import here_now

    law_id = _s(cells.held(simulation).get("law_id"))
    return next(iter(here_now(simulation, law_id)), "") if law_id else ""


def price(simulation: Mapping[str, Any]) -> int:
    """Twice the fines the hero is held for, a killing counted as a judge counts it."""
    from app.apps.rpg.rules.crime import court

    stay = cells.held(simulation)
    offences = cells.serving(simulation) if stay.get("heard") else L.open_offences(simulation, _s(stay.get("law_id")))
    fines = sum(LB.fine_outstanding(row) for row in offences if _s(row.get("kind")) != "killing")
    killings = sum(1 for row in offences if _s(row.get("kind")) == "killing")
    return max(1, 2 * (fines + killings * court.KILLING_MEALS * L.meal(simulation)))


def _paid(simulation: Mapping[str, Any], *, turn_key: str) -> cells.Cells:
    from app.apps.rpg.rules.crime import bribe
    from app.apps.rpg.rules.economy.trade import coins, purse

    npc_id, cost = turnkey(simulation), price(simulation)
    law_id = _s(cells.held(simulation).get("law_id"))
    if purse(simulation) < cost:
        return cells.Cells(lines=[f"It would take {coins(cost, simulation)}, more than you have."], refused=True)
    name = _name(simulation, npc_id)
    if not bribe.would_take(simulation, npc_id, corrupt=True, turn_key=turn_key):
        changes, _ = bribe.turned_down(simulation, law_id, npc_id, turn_key=turn_key)
        return cells.caught(simulation, changes=changes,
                            lines=[f"{name} refuses the coin, and adds bribery to the charges."])
    return cells.away(simulation, turn_key=turn_key, changes=[bribe.pocketed(simulation, npc_id, cost)],
                      lines=[f"{name} takes {coins(cost, simulation)} and forgets to lock the back door."],
                      quiet=npc_id)


def _talked(simulation: Mapping[str, Any], choice: str, *, turn_key: str) -> cells.Cells:
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.intrigue.esteem import trust_met

    npc_id = turnkey(simulation)
    tried = check(simulation, CHECKS[choice], npc_id, turn_key=turn_key,
                  difficulty=EASIER if trust_met(simulation, npc_id) >= TRUSTED else cells.ESCAPE_DIFFICULTY,
                  second_chance=True)
    if tried.band == "failure":
        return cells.caught(simulation, changes=tried.changes, lines=tried.lines, rolls=tried.rolls)
    return cells.away(simulation, turn_key=turn_key, changes=tried.changes,
                      lines=[*tried.lines, f"{_name(simulation, npc_id)} looks the other way."], band=tried.band,
                      rolls=tried.rolls)


# -- help from outside ----------------------------------------------------------------------------------------------


def brought(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """What a companion has brought for the next try; {} for nothing."""
    from app.apps.rpg.rules.intrigue import captives

    return _d(captives.part(simulation).get(CB.HELP))


def _near(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether somebody waiting there is near enough to come by: in the jail's settlement, or, where the world names
    none, on the ground of the same law."""
    from app.apps.rpg.rules import routines

    here = routines.hero_location(simulation)
    town = L.settlement_of(L.world_of(simulation), here)
    if place_id == here:
        return True
    if town:
        return L.settlement_of(L.world_of(simulation), place_id) == town
    return bool(place_id) and L.law_at(simulation, place_id) == _s(cells.held(simulation).get("law_id"))


def helpers(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The companions the hero can ask today: one asking a day, whatever the answer, and one helper at a time."""
    from app.apps.rpg.rules.intrigue import captives
    from app.apps.rpg.rules.party.members import waiting_members

    if brought(simulation) or captives.part(simulation).get(CB.HELP_ASKED) == L.today(simulation):
        return []
    return [row for row in waiting_members(simulation) if _near(simulation, _s(row.get("waiting_at")))]


def _asked(simulation: Mapping[str, Any], npc_id: str) -> cells.Cells:
    from app.apps.rpg.foundation.core.determinism import stable_sub_index
    from app.apps.rpg.rules.party.members import bond

    day, name = L.today(simulation), _name(simulation, npc_id)
    if bond(simulation, npc_id) < TRUSTED:
        return cells.Cells([HelpAsked(npc_id=npc_id, answer=False, day=day)],
                           [f"{name} comes by the cells, hears you out, and wants no part in it."], MINUTES)
    brings = BRINGS[stable_sub_index(["cells:help", npc_id, day]) % len(BRINGS)]
    return cells.Cells([HelpAsked(npc_id=npc_id, answer=True, day=day),
                        HelpBrought(npc_id=npc_id, brings=brings, day=day)],
                       [f"{name} comes by the cells and brings {BROUGHT[brings]}. Your next try at getting out will be "
                        "easier."], MINUTES)


def _with_help(simulation: Mapping[str, Any], kind: str, *, turn_key: str) -> cells.Cells:
    """A try at the lock or past the turnkey, with what a companion brought if anybody has."""
    from app.apps.rpg.rules.intrigue.captives_taken import accomplice, cleared
    from app.apps.rpg.rules.party.members import active_members, limit

    helper = _s(brought(simulation).get("npc_id"))
    if not helper:
        return cells.escape(simulation, kind, turn_key=turn_key)
    stay = cells.held(simulation)
    tried = cells.escape(simulation, kind, turn_key=turn_key, difficulty=HELPED)
    if tried.refused:
        return tried
    name = _name(simulation, helper)
    if cells.still_held(tried):
        kept = accomplice(helper, law_id=_s(stay.get("law_id")), jail_id=_s(stay.get("place_id")), now=L.now(simulation))
        return replace(tried, changes=[*tried.changes, HelpSpent(used=True), *cleared(simulation, helper), kept],
                       lines=[*tried.lines, f"They take {name} too, until tomorrow morning."])
    room = len(active_members(simulation)) < limit(simulation)
    return replace(tried, changes=[*tried.changes, HelpSpent(used=True),
                                   *([CompanionReturned(npc_id=helper, limit=limit(simulation))] if room else [])],
                   lines=[*tried.lines, f"{name} walks out with you." if room else f"{name} slips away unseen."])


# -- what is offered in the cells -----------------------------------------------------------------------------------


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The ways beside the lock and slipping past the turnkey, as (choice, words)."""
    from app.apps.rpg.rules.economy.trade import coins, purse

    stay = cells.held(simulation)
    out = [(f"{ASK}:{_s(row.get('npc_id'))}", f"Ask {_name(simulation, _s(row.get('npc_id')))} for help getting out")
           for row in helpers(simulation)]
    keeper = turnkey(simulation)
    if not keeper or int(stay.get("tried_day", -1)) == L.today(simulation):
        return out
    cost = price(simulation)
    if L.corrupt(L.world_of(simulation), _s(stay.get("law_id"))) and purse(simulation) >= cost:
        out.append((PAY, f"Pay the turnkey to let you out: {coins(cost, simulation)}"))
    return [*out, (TALK, "Talk the turnkey round"), (LIE, "Lie your way past the turnkey")]


def act(simulation: Mapping[str, Any], choice: str, *, turn_key: str) -> cells.Cells | None:
    """What a choice made in the cells comes to; None for one that isn't of these."""
    kind, _, who = choice.partition(":")
    if kind == ASK:
        return _asked(simulation, who)
    if kind == PAY:
        return _paid(simulation, turn_key=turn_key)
    if kind in CHECKS:
        return _talked(simulation, kind, turn_key=turn_key)
    if kind in {"pick_lock", "slip_out"}:
        return _with_help(simulation, "pick_lock" if kind == "pick_lock" else "sneak", turn_key=turn_key)
    return None


# -- the evidence chest ---------------------------------------------------------------------------------------------


def evidence(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The evidence chests a free hero could try here: one for each law that holds things of theirs at this jail."""
    from app.apps.rpg.rules import routines

    here, world = routines.hero_location(simulation), L.world_of(simulation)
    laws = sorted({_s(_d(row).get(LB.HELD_BY)) for row in L.state(simulation).get(LB.HELD) or ()} - {""})
    return [(f"{EVIDENCE}:{law_id}", "Break into the evidence chest") for law_id in laws if here in L.jails(world, law_id)]


def break_in(simulation: Mapping[str, Any], law_id: str, *, turn_key: str) -> Tried:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import notice as N
    from app.apps.rpg.rules.crime import steal as S

    here = routines.hero_location(simulation)
    dressed = _in_their_dress(simulation, law_id, here, turn_key=turn_key)
    if dressed is not None:
        return dressed
    rolled = check(simulation, "pick_lock", f"{EVIDENCE}:{law_id}", turn_key=turn_key, difficulty=CHEST,
                   second_chance=True, quick_work=True)
    changes: list[StateChange] = [change for change in rolled.changes if not isinstance(change, RegardChanged)]
    lines = [*rolled.lines[:1], *rolled.lines[2:]]
    if rolled.band in N.DONE_BANDS:
        changes.append(HeldReturned(law_id=law_id))
        lines.append("The evidence chest opens, and you take back what is yours.")
    else:
        lines.append("The lock of the evidence chest holds, and the scrape of it carries.")
    done = S._committed(simulation, N.present(simulation, ""), kind="break_in", act_id=S.act_id_for(turn_key, 0),
                        law_id=law_id, place_id=here, victim_id="", taken=[], value=0, band=rolled.band,
                        turn_key=turn_key, changes=changes, lines=lines, rolls=tuple(rolled.rolls))
    return Tried(done.changes, done.lines, rolled.minutes, rolls=tuple(rolled.rolls), arrest=done.arrest,
                 attacker=done.attacker)


def _in_their_dress(simulation: Mapping[str, Any], law_id: str, here: str, *, turn_key: str) -> Tried | None:
    """The chest asked for in the watch's dress: every guard there looks, and opens it to one they take for theirs.
    None where nobody is asked: another dress, or no guard there."""
    from app.apps.rpg.rules.crime.notice import named
    from app.apps.rpg.rules.crime.reach import here_now
    from app.apps.rpg.rules.crime.trespass import guised
    from app.apps.rpg.rules.intrigue.guise import passes_for
    from app.apps.rpg.rules.intrigue.looks import look, written

    guards = here_now(simulation, law_id)
    if not guards or L.group_of(law_id) not in passes_for(simulation):
        return None
    found = [look(simulation, npc_id) for npc_id in guards]
    changes = [change for one in found for change in written(simulation, one, told=not one.quiet)]
    through = [one.npc_id for one in found if not one.fooled]
    if through:
        return Tried(changes, [f"{named(L.world_of(simulation), through)} won't open the evidence chest to you."], MINUTES)
    act_of = [change for change in guised(simulation, here, turn_key=turn_key).changes if change.type == "act_committed"]
    return Tried([*changes, *act_of, HeldReturned(law_id=law_id)],
                 [f"{named(L.world_of(simulation), guards)} opens the evidence chest for one of the watch, and you take "
                  "back what is yours."], MINUTES)


__all__ = ["ASK", "BROUGHT", "EVIDENCE", "HELPED", "LIE", "PAY", "TALK", "TRUSTED", "Tried", "act", "break_in", "brought", "choices",
           "evidence", "helpers", "price", "turnkey"]

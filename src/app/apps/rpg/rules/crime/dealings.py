"""The hero's own dealings with the law (docs/rpg/design/crime-and-law.md, sections 9, 10 and 16): the ``law``
mechanic. Pure.

Its choices are scene entities of kind ``law`` (``law:<choice>``), offered only where they apply:

- **in the cells:** wait out the day, serve the rest, pick the cell's lock, slip past the turnkey, and the ways of
  ``cells_ways`` (the turnkey's price or ear, a companion's help); where the law has a
  court, bail, asking for a hearing, and paying what it set (stealth-and-intrigue.md, section 13);
- **before the court:** the moves of ``court_moves``; on bail there on its day, giving oneself up; at somebody else's
  hearing, the hero's word about what they saw (``others_court``);
- **at an arrest** (a fight with the watch): go quietly, and bribe a guard when one would take it;
- **where a guard of the law is on duty here:** pay the fines due (coin first, then the hero's own goods where there
  is a market), and turn yourself in (every act of the hero's under the law that its record hasn't identified is
  confessed, and the watch arrests the hero);
- **at a jail where the law holds the hero's things:** its evidence chest (``cells_ways``).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import HeldReturned, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

PREFIX = "law:"
CELL_CHOICES = {"wait_day": "Wait out the day", "serve": "Serve the rest", "pick_lock": "Pick the cell's lock",
                "slip_out": "Slip past the turnkey"}
ARREST_CHOICES = {"go_quietly": "Go quietly", "bribe": "Bribe a guard", "ask_hearing": "Go with them and ask for a "
                  "hearing"}
COURT_CHOICES = {"serve": "Wait for the hearing", "bail": "Pay bail", "ask_hearing": "Ask for a hearing", "pay": "Pay "
                 "what the court set", "appear": "Give yourself up to the court"}
HUNTER_CHOICES = {"go_quietly": "Surrender", "bribe": "Bribe the hunters"}
POST_CHOICES = {"pay": "Pay your fines", "confess": "Turn yourself in", "reclaim": "Reclaim your things"}
WANTED_CHOICES = {"board": "Read the wanted board", "deliver": "Hand over", "take_in": "Take in", "claim": "Claim the "
                  "reward for"}
MINUTES = 10


@dataclass(frozen=True)
class Dealt:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()
    arrest: dict[str, Any] = field(default_factory=dict)  # what it set off (``steal.react``)
    attacker: str = ""


def choice_of(target_id: str) -> str:
    return target_id.removeprefix(PREFIX) if target_id.startswith(PREFIX) else ""


def _arrest_law(simulation: Mapping[str, Any]) -> tuple[str, list[str]]:
    """The law of the watch the hero is fighting, and its guards still standing; ("", []) for none."""
    combat = _d(_sections.combat_state_of(simulation))
    law_id = _s(combat.get("law"))
    if combat.get("active") is not True or not law_id:
        return "", []
    guards = [_s(_d(row).get("npc_id")) for row in _d(combat.get("participants")).values()
              if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("npc_id"))
              and int(_d(row).get("hp") or 0) > 0 and _s(_d(row).get("status")) not in {"defeated", "fled", "yielded"}]
    return law_id, guards


def unconfessed(simulation: Mapping[str, Any], law_id: str) -> list[dict[str, Any]]:
    """The hero's acts under ``law_id`` its record has not identified: what turning oneself in confesses."""
    section = L.state(simulation)
    out = []
    for act_id, act in sorted(_d(section.get(LB.ACTS)).items()):
        act = _d(act)
        if _s(act.get("law_id")) != law_id:
            continue
        case = LB.case(section, law_id, R.incident_of(act_id))
        if not case.get("identified") and (not case or case.get("status") == LB.OPEN):  # a closed one: nothing to tell
            out.append({**act, "act_id": act_id})
    return out


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The ``law`` entities on offer now: (id, name)."""
    from app.apps.rpg.rules.crime import bribe, cells, cells_ways, others_court, perjury, reach
    from app.apps.rpg.rules.crime.arrest import can_pay
    from app.apps.rpg.rules.economy.trade import purse

    stay = cells.held(simulation)
    if stay:
        return _held_choices(simulation, stay)
    law_id, guards = _arrest_law(simulation)
    if law_id and _d(_sections.combat_state_of(simulation)).get("hunters"):  # bounty hunters (section 11)
        from app.apps.rpg.rules.crime import hunters

        out = [(PREFIX + "go_quietly", HUNTER_CHOICES["go_quietly"])]
        if hunters.bribable(simulation, law_id) and purse(simulation) >= hunters.price(simulation, law_id):
            out.append((PREFIX + "bribe", HUNTER_CHOICES["bribe"]))
        return out
    if law_id:
        from app.apps.rpg.rules.intrigue.tie import arrest_look, read_by

        named = ". They will write down who you are" if arrest_look(simulation, law_id) else ""
        hearing = _hearing(simulation, law_id)  # one that comes unasked is said, so that asking for it is read as this
        out = [(PREFIX + "go_quietly", ARREST_CHOICES["go_quietly"] + (", to a hearing" if hearing == "set" else "") + named)]
        if hearing == "asked":
            out.append((PREFIX + "ask_hearing", ARREST_CHOICES["ask_hearing"] + named))
        dropped = bribe.offence_to_drop(read_by(simulation, law_id), law_id)
        if bribe.guard_to_bribe(simulation, law_id, guards) and dropped and purse(simulation) >= bribe.price(dropped):
            out.append((PREFIX + "bribe", ARREST_CHOICES["bribe"]))
        return out
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return []
    out = _wanted_choices(simulation)
    if _appearing(simulation):
        out.append((PREFIX + "appear", COURT_CHOICES["appear"]))
    out += [(PREFIX + key, name) for key, name in others_court.choices(simulation)]
    law_id = L.law_at(simulation)
    guard = bool(law_id) and bool(reach.here_now(simulation, law_id))
    back = guard and reclaimable(simulation, law_id)  # asked for, there is nothing to break into
    out += [(PREFIX + key, name) for key, name in cells_ways.evidence(simulation)
            if not (back and key == f"{cells_ways.EVIDENCE}:{law_id}")]
    if not guard:
        return out
    settled = R.applied(simulation, R.settle_property(simulation, law_id=law_id))  # what paying would come to
    due = L.legal_status(settled, law_id).fine_due
    if due > 0 and can_pay(settled, law_id, due):
        out.append((PREFIX + "pay", POST_CHOICES["pay"]))
    if unconfessed(simulation, law_id) or perjury.lies(simulation, law_id) or L.legal_status(simulation, law_id).warrant == "wanted":
        out.append((PREFIX + "confess", POST_CHOICES["confess"]))
    if back:
        out.append((PREFIX + "reclaim", POST_CHOICES["reclaim"]))
    return out


def readable(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What a typed line can ask of the law: the choices on offer, and, where nobody of the watch is here, what waits
    for one of them. The turn refuses that with the reason (``deal``); the screen offers only ``choices``."""
    return [*choices(simulation), *_nobody_here(simulation)]


def _nobody_here(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    from app.apps.rpg.rules.crime import cells, perjury, reach

    law_id = L.law_at(simulation)
    if (not law_id or cells.held(simulation) or _d(_sections.combat_state_of(simulation)).get("active") is True
            or reach.here_now(simulation, law_id)):
        return []
    status = L.legal_status(simulation, law_id)
    out = [(PREFIX + "pay", POST_CHOICES["pay"])] if status.fine_due > 0 else []
    if unconfessed(simulation, law_id) or perjury.lies(simulation, law_id) or status.warrant == "wanted":
        out.append((PREFIX + "confess", POST_CHOICES["confess"]))
    return out


def _held_choices(simulation: Mapping[str, Any], stay: Mapping[str, Any]) -> list[tuple[str, str]]:
    """In the cells, or before the court: one escape try a day, and once tried only waiting; bail or a hearing where
    there is one to be had."""
    from app.apps.rpg.rules.crime import cells, cells_ways, court, court_moves
    from app.apps.rpg.rules.economy.trade import coins, purse

    if court.standing_for(simulation):
        return [(PREFIX + key, name) for key, name in court_moves.choices(simulation)]
    tried = int(stay.get("tried_day", -1)) == L.today(simulation)
    names = {**CELL_CHOICES, **({"serve": COURT_CHOICES["serve"]} if stay.get("awaiting") else {})}
    out = [(PREFIX + key, name) for key, name in names.items() if not (tried and key in {"pick_lock", "slip_out"})]
    out += [(PREFIX + key, name) for key, name in cells_ways.choices(simulation)]
    bail = court.can_bail(simulation)
    if bail and purse(simulation) >= bail:
        out.append((PREFIX + "bail", f"{COURT_CHOICES['bail']}: {coins(bail, simulation)}"))
    if cells.may_ask(simulation):
        out.append((PREFIX + "ask_hearing", COURT_CHOICES["ask_hearing"]))
    if cells.can_pay(simulation):
        out.append((PREFIX + "pay", COURT_CHOICES["pay"]))
    return out


def _hearing(simulation: Mapping[str, Any], law_id: str) -> str:
    """What going quietly comes to before a court of that law: "set", a hearing whether asked for or not; "asked", one
    the hero may ask for; "" for none."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.intrigue.tie import read_by

    chosen = court.set_for(read_by(simulation, law_id), law_id, at=routines.hero_location(simulation), asked=True)
    return "" if chosen is None else "asked" if chosen.asked else "set"


def _appearing(simulation: Mapping[str, Any]) -> int:
    """The minutes to the hero's hearing when they are on bail where it is held, on its day; 0 otherwise."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import court

    row, now = court.hearing(simulation), L.now(simulation)
    minute = int(row.get("minute") or 0)
    here = _s(row.get("place_id")) == routines.hero_location(simulation)
    return max(1, minute - now) if row and here and minute // L.MINUTES_PER_DAY == L.today(simulation) else 0


def reclaimable(simulation: Mapping[str, Any], law_id: str) -> bool:
    """Whether the hero may take back their things from ``law_id``'s evidence chest (section 10): it holds some (an
    escape left them there), and that law has nothing open against the hero now."""
    held = [_d(row) for row in L.state(simulation).get(LB.HELD) or ()]
    return any(_s(row.get(LB.HELD_BY)) == law_id for row in held) and not L.open_offences(simulation, law_id)


def chest_back(simulation: Mapping[str, Any], law_id: str,
               pending: list[StateChange]) -> tuple[list[StateChange], list[str]]:
    """``law_id``'s evidence chest given back when ``pending`` (a payment or a bribe) leaves that law nothing open
    against the hero: wherever the record is paid off, at a post or at an arrest."""
    if not reclaimable(R.applied(simulation, pending), law_id):
        return [], []
    return [HeldReturned(law_id=law_id)], ["The watch gives you back your things from the evidence chest."]


def _wanted_choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Wanted people (section 14): one who yielded taken in, the one taken in handed over at a post of the law, a
    finished one's reward claimed, and the board read at a post."""
    from app.apps.rpg.rules.crime import wanted

    def name(npc_id: str) -> str:
        return _s(_d(_d(L.world_of(simulation).get("npcs")).get(npc_id)).get("name")) or npc_id

    out = [(f"{PREFIX}take_in:{npc}", f"{WANTED_CHOICES['take_in']} {name(npc)}") for npc in wanted.takeable(simulation)]
    handing = wanted.deliverable(simulation)
    if handing:
        out.append((PREFIX + "deliver", f"{WANTED_CHOICES['deliver']} {name(handing)}"))
    out += [(f"{PREFIX}claim:{npc}", f"{WANTED_CHOICES['claim']} {name(npc)}") for npc in wanted.claimable(simulation)]
    law_id = L.law_at(simulation)
    if law_id and wanted.at_post(simulation, law_id) and wanted.wanted(simulation, law_id):
        out.append((PREFIX + "board", WANTED_CHOICES["board"]))
    return out


def _wanted_deal(simulation: Mapping[str, Any], choice: str) -> Dealt:
    from app.apps.rpg.rules.crime import wanted

    if choice == "board":
        return Dealt([], wanted.board(simulation), 1)
    kind, _, npc_id = choice.partition(":")
    if kind == "take_in":
        changes, lines = wanted.take_in(simulation, npc_id)
        return Dealt(changes, lines, MINUTES)
    done = wanted.deliver(simulation) if kind == "deliver" else wanted.claim(simulation, npc_id)
    if done is None:
        return Dealt(lines=["The treasury here can't pay the reward just now. Come back another day."], refused=True)
    return Dealt(done[0], done[1], MINUTES)


def deal(simulation: Mapping[str, Any], target_id: str, *, turn_key: str) -> Dealt:
    """The ``law`` mechanic's turn, out of a fight: the cells' choices, paying, turning oneself in."""
    from app.apps.rpg.rules.crime import cells, cells_ways, court, court_moves, others_court

    choice = choice_of(target_id)
    offered = {key for key, _ in choices(simulation)}
    if target_id not in offered and target_id in {key for key, _ in _nobody_here(simulation)}:
        what = "take your fines" if choice == "pay" else "give yourself up to"
        return Dealt(lines=[f"There is nobody of the watch here to {what}."], refused=True)
    if target_id not in offered:
        return Dealt(lines=["That isn't something you can do with the law here and now."], refused=True)
    if court.standing_for(simulation):
        done = court_moves.move(simulation, choice, turn_key=turn_key)
        return Dealt(done.changes, done.lines, 0 if done.refused else court_moves.MINUTES, done.refused, done.rolls)
    if choice.partition(":")[0] in {others_court.SPEAK_FOR, others_court.SPEAK_AGAINST}:
        changes, lines, rolls = others_court.speak(simulation, choice, turn_key=turn_key)
        return Dealt(changes, lines, MINUTES, rolls=rolls)
    if choice == "appear":  # the day's tick opens it at its hour
        return Dealt([], ["You tell them who you are, and wait to be called."], _appearing(simulation))
    if cells.held(simulation) and choice in {"bail", "ask_hearing", "pay"}:
        cell = {"bail": cells.bail, "ask_hearing": cells.ask_hearing, "pay": cells.pay}[choice](simulation)
        return Dealt(cell.changes, cell.lines, cell.minutes, cell.refused)
    if choice in {"wait_day", "serve"}:
        served = cells.serve(simulation, all_of_it=choice == "serve")
        return Dealt(served.changes, served.lines, served.minutes, served.refused)
    if choice.startswith(f"{cells_ways.EVIDENCE}:"):
        opened = cells_ways.break_in(simulation, choice.partition(":")[2], turn_key=turn_key)
        return Dealt(opened.changes, opened.lines, opened.minutes, opened.refused, opened.rolls, opened.arrest, opened.attacker)
    tried = cells_ways.act(simulation, choice, turn_key=turn_key) if cells.held(simulation) else None
    if tried is not None:
        return Dealt(tried.changes, tried.lines, tried.minutes, tried.refused, tried.rolls)
    if choice == "pay":
        return _pay(simulation)
    if choice == "confess":
        return _confess(simulation, turn_key=turn_key)
    if choice == "reclaim":
        return Dealt([HeldReturned(law_id=L.law_at(simulation))], ["The watch brings out the evidence chest and gives you back your things."],
                     MINUTES)
    if choice.partition(":")[0] in {"board", "take_in", "deliver", "claim"}:
        return _wanted_deal(simulation, choice)
    return Dealt(lines=["That is for an arrest."], refused=True)


def _pay(simulation: Mapping[str, Any]) -> Dealt:
    from app.apps.rpg.rules.crime.arrest import can_pay, paid
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.intrigue import tie

    law_id = L.law_at(simulation)
    named = tie.names_worn(simulation, law_id, how="caught")  # they write down who pays
    simulation = R.applied(simulation, named) if named else simulation
    # The one restitution order (section 4): what was stolen goes back first, its value part remitted; then the fines.
    restitution = R.settle_property(simulation, law_id=law_id)
    after = R.applied(simulation, restitution)
    due = L.legal_status(after, law_id).fine_due
    if not can_pay(after, law_id, due):
        return Dealt(lines=[f"Your fines come to {coins(due, simulation)}, more than you can pay."], refused=True)
    changes, lines = paid(after, law_id)
    back = ["The watch takes back what you stole, for its owners."] if restitution else []
    chest, told = chest_back(after, law_id, changes)  # nothing more against the hero: the evidence chest too
    changes, lines = [*changes, *chest], [*lines, *told]
    return Dealt([*named, *restitution, *changes], [*back, *(line.replace(", and the watch lets you go.", ".")
                                                     for line in lines)], MINUTES)


def _confess(simulation: Mapping[str, Any], *, turn_key: str) -> Dealt:
    """Turning oneself in: every unidentified act confessed (identified ``confessed``), then the watch here arrests
    the hero, with the same card as any arrest."""
    from app.apps.rpg.rules.crime import perjury, reach
    from app.apps.rpg.rules.crime.arrest import open_arrest
    from app.apps.rpg.rules.intrigue import state as S
    from app.apps.rpg.rules.intrigue import tie

    law_id = L.law_at(simulation)
    confessed: list[StateChange] = []
    standing = int(_d(_sections.group_standing_of(simulation)).get(L.group_of(law_id)) or 0)
    worn = S.worn(simulation)
    looks = dict.fromkeys([worn, *(_s(_d(R.guise_of(simulation, law_id, incident)).get("look"))
                                   for incident in sorted(L.cases(simulation, law_id)))])
    for act in unconfessed(simulation, law_id):
        if _d(act.get("guise")):  # what was done in a look, put to the hero with all else the law has against it
            confessed += tie.at_once(simulation, act, how="confessed", pending=confessed)
            continue
        identified = R.reported(simulation, act, how="confessed", standing_now=standing)
        standing += sum(getattr(change, "delta", 0) for change in identified if change.type == "standing_changed")
        confessed += identified
    for look in looks:  # once a look, before the arrest opens (stealth-and-intrigue.md, section 8)
        confessed += tie.tie(simulation, law_id, look, how="confessed", pending=confessed) if look else []
    for incident in perjury.lies(simulation, law_id):  # and what they told the court (section 13 there)
        confessed += perjury.comes_out(simulation, incident, how="confessed")
    lines = ["You tell the watch what you did."] if confessed else ["You give yourself up to the watch."]
    # the arrest on the state the confession leaves, so restitution finds the cases it opened and remits on them
    opened = open_arrest(R.applied(simulation, confessed), law_id, reach.here_now(simulation, law_id),
                         turn_key=turn_key, surrendered=True)
    if opened is None:
        return Dealt(confessed, [*lines, "Nothing is owed; the watch lets you go."], MINUTES)
    changes, said, minutes = opened
    return Dealt([*confessed, *changes], [*lines, *said], max(MINUTES, minutes))


__all__ = ["ARREST_CHOICES", "CELL_CHOICES", "COURT_CHOICES", "HUNTER_CHOICES", "POST_CHOICES", "WANTED_CHOICES", "PREFIX", "Dealt", "chest_back", "choice_of", "choices", "deal",
           "readable", "reclaimable", "unconfessed"]

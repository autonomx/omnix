"""The arrest (docs/rpg/design/crime-and-law.md, section 9). Pure.

An arrest opens only in the resolution of a turn the player takes, never in a tick. Restitution comes first, before
the card is drawn: ``settle_property`` returns the stolen things the hero holds and remits their value parts, and
only then is the fine due worked out. The arrest is a band fight whose toll is that fine (``Opening(fine=True,
law=...)``), so the card offers:

- **pay the fines:** coin first, then the hero's own trade goods at the market's bid where there is a market
  (``record.collect``); every open offence with a fine is settled;
- **talk them down** (persuade, against the band's first member): offered when every open offence is of severity 2
  or less; a success is a warning and the fines halved (``FineRemitted``), what is left still owed;
- **break away**, or **fight:** ``resisting``, one charge for the fight (``charged``).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import FinePaid, FineRemitted, OffenceSettled, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

TALKABLE = 2  # the most severe offence the watch can be talked down from


def due_after(simulation: Mapping[str, Any], law_id: str, pending: Sequence[StateChange]) -> int:
    """What is owed once ``pending`` is applied: the open offences' outstanding, less what it remits or pays, drops (a
    bribe) or settles, with the offences it identifies (their assessed fine, less what was paid)."""
    from app.apps.rpg.foundation.state.changes import BribeTaken, OffenceIdentified

    remitted: dict[str, int] = {}
    closed: set[str] = set()  # dropped by a bribe or settled in the same resolution
    for change in pending:
        if isinstance(change, (FineRemitted, FinePaid)) and change.law_id == law_id:  # remitted or paid: less owed
            remitted[change.incident_id] = remitted.get(change.incident_id, 0) + change.coins
        elif isinstance(change, BribeTaken) and change.law_id == law_id:
            closed.add(change.incident_id)
        elif isinstance(change, OffenceSettled) and change.law_id == law_id:
            closed.update(change.incident_ids)
    owed = sum(max(0, LB.fine_outstanding(row) - remitted.get(_s(row.get("incident_id")), 0))
               for row in L.open_offences(simulation, law_id) if _s(row.get("incident_id")) not in closed)
    owed += sum(max(0, change.assessed - change.paid - remitted.get(change.incident_id, 0)) for change in pending
                if isinstance(change, OffenceIdentified) and change.law_id == law_id)
    return owed


def open_arrest(simulation: Mapping[str, Any], law_id: str, guard_ids: Sequence[str], *, turn_key: str,
                pending: Sequence[StateChange] = (), surrendered: bool = False
                ) -> tuple[list[StateChange], list[str], int] | None:
    """The arrest by ``guard_ids`` of ``law_id`` at the hero's place, on the state the act left: restitution first,
    then the band fight with the fine due as its toll (with what ``pending``, the same resolution's identification,
    adds). ``None`` when no guard can stand in the band or nothing is
    owed (the watch takes back what was stolen and lets the hero go), and while the hero holds sanctuary there
    (belief-and-culture.md, 10.1: the watch waits outside), unless they gave themselves up (``surrendered``)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.combat.fight import Opening, open_fight
    from app.apps.rpg.rules.combat.fighters import person_in_fight
    from app.apps.rpg.rules.combat.yielded import settled_in
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.wayside import band_rank

    from app.apps.rpg.rules.belief.law import sanctuary_held

    if not surrendered and sanctuary_held(simulation, routines.hero_location(simulation), L.now(simulation)):
        return None
    world = L.world_of(simulation)
    people = _d(world.get("npcs"))
    left_out = {*routines.companions(simulation), *protected(simulation)}
    band = [npc for npc in guard_ids if npc in people and npc not in left_out]
    settled = settled_in(pending)
    from app.apps.rpg.rules.intrigue.arrests import opening

    taken = opening(simulation, law_id, band, pending)  # the hero, or whoever wears that coat (stealth-and-intrigue.md, 8.1)
    simulation, pending, first = taken.base, taken.pending, taken.first
    # a stranger's stolen things go back once somebody writes down who they are
    restitution = [] if taken.look else R.settle_property(simulation, law_id=law_id)
    lines = (["The watch takes back what you stole, for its owners."] if restitution else [])
    restitution = [*first, *restitution]
    if band and hostile(taken.reads, law_id, pending):  # a hostile watch offers no terms (section 9)
        from app.apps.rpg.rules.crime.reach import hostile_attack

        attacked = hostile_attack(simulation, law_id, band, turn_key=turn_key, settled=settled, guise=taken.look)
        if attacked is not None:
            return [*restitution, *attacked[0]], [*lines, *attacked[1]], attacked[2]
    due = due_after(taken.reads, law_id, [*pending, *restitution[len(first):]])
    if due <= 0:
        return (restitution, [*lines, "With nothing more owed, the watch lets you go."], 0) if lines else (
            (first, [], 0) if first else None)
    if not band:
        return (restitution, lines, 0) if restitution else None
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    rows = tuple(person_in_fight(guard, _d(people.get(guard)), rank=band_rank(level)) for guard in band)
    met = open_fight(simulation, Opening(band=rows, toll=due, fine=True, law=law_id, settled=settled, guise=taken.look),
                     turn_key=turn_key)
    if met is None or met.refused:
        return (restitution, lines, 0) if restitution else None
    return ([*restitution, *met.changes], [*lines, f"The watch wants {coins(due, simulation)} in fines.", *met.lines],
            met.minutes)


def hostile(simulation: Mapping[str, Any], law_id: str, pending: Sequence[StateChange] = ()) -> bool:
    """Whether the watch is hostile (section 8), counting a killing ``pending`` identifies."""
    from app.apps.rpg.foundation.state.changes import IncidentKnown

    return L.legal_status(simulation, law_id).watch == "hostile" or any(
        isinstance(change, IncidentKnown) and change.law_id == law_id and change.kind == "killing" for change in pending)


def can_pay(simulation: Mapping[str, Any], law_id: str, due: int) -> bool:
    """Whether "pay" covers the fines: the purse, and where there is a market, the hero's own trade goods at its bid,
    as the collection would sell them (section 9)."""
    from app.apps.rpg.rules.economy import carrying, market_trade
    from app.apps.rpg.rules.economy.trade import purse

    coin = purse(simulation)
    if coin >= due:
        return True
    if not (market_trade.active(simulation) and market_trade.market_here(simulation)):
        return False
    if not carrying.goods_carried(simulation, traded=True):
        return False
    # the goods at the market's bid, sold as ``paid`` would sell them: what the collection would actually raise
    from app.apps.rpg.rules import routines

    offences = [row for row in L.open_offences(simulation, law_id) if _s(row.get("kind")) in R.SETTLES_WITH_COIN]
    _, raised, _ = R.collect(simulation, law_id, offences, place_id=routines.hero_location(simulation), goods=True)
    return raised >= due


def paid(simulation: Mapping[str, Any], law_id: str, *, only: Sequence[Mapping[str, Any]] | None = None
         ) -> tuple[list[StateChange], list[str]]:
    """The fines paid at an arrest: every open offence with a fine (or ``only`` those a court found), collected (coin
    first, then goods), and settled."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.trade import coins

    offences = [row for row in (L.open_offences(simulation, law_id) if only is None else only)
                if _s(row.get("kind")) in R.SETTLES_WITH_COIN]
    here = routines.hero_location(simulation)
    changes, coin, sold = R.collect(simulation, law_id, offences, place_id=here, goods=True)
    if coin < L.fine_due(offences):  # the goods fetched less than their base worth: what was raised is paid, no more
        return changes, [f"You pay {coins(coin, simulation)} of your fines; the rest is still owed."]
    settled = [_s(row.get("incident_id")) for row in offences]
    if settled:
        changes.append(OffenceSettled(law_id=law_id, incident_ids=settled, how="paid"))  # type: ignore[arg-type]
    said = f"You pay your fines of {coins(coin, simulation)}" + (f", selling {', '.join(sold)}" if sold else "")
    return changes, [said + ", and the watch lets you go."]


def talkable(simulation: Mapping[str, Any], law_id: str) -> bool:
    """Whether the watch will hear the hero out: small offences only, and never a hostile watch (section 8)."""
    return not hostile(simulation, law_id) and all(int(row.get("severity") or 1) <= TALKABLE for row in L.open_offences(simulation, law_id))


def talked_down(simulation: Mapping[str, Any], law_id: str) -> tuple[list[StateChange], list[str]]:
    """A warning: the fines on the open offences halved, the half left paid now or the cells (section 9): the arrest
    stands at the halved toll, and the watch gives one warning an arrest."""
    changes: list[StateChange] = []
    for row in L.open_offences(simulation, law_id):
        owed = LB.fine_outstanding(row)
        if owed > 1:
            changes.append(FineRemitted(law_id=law_id, incident_id=_s(row.get("incident_id")), coins=owed // 2,
                                         why="warning"))
    return changes, ["The watch lets you off with a warning, and half the fine: pay the rest now, or the cells."]


def resisted(simulation: Mapping[str, Any], law_id: str, *, turn_key: str, look: str = "") -> list[StateChange]:
    """Breaking away from the watch, or fighting it: a ``resisting`` offence, identified at once (one charge for the
    fight; the fight keeps ``charged``), or known under the ``look`` the watch had no name for."""
    from app.apps.rpg.rules import routines

    incident_id = f"inc:{law_id}:resisting:{turn_key}"
    here = routines.hero_location(simulation)
    if look:
        from app.apps.rpg.rules.intrigue.marks import shown_now
        from app.apps.rpg.rules.intrigue.tie import tied_to

        if law_id not in tied_to(simulation, look):
            return [R.known(law_id, incident_id, "resisting", place_id=here, day=L.today(simulation), simulation=simulation,
                            guise=shown_now(simulation) or {"look": look, "name": ""})]
    return [R.known(law_id, incident_id, "resisting", place_id=here, day=L.today(simulation), simulation=simulation),
            *R.identify(simulation, law_id=law_id, incident_id=incident_id, kind="resisting", how="caught")]


__all__ = ["TALKABLE", "can_pay", "due_after", "hostile", "open_arrest", "paid", "resisted", "talkable", "talked_down"]

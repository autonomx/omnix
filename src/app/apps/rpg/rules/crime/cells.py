"""The cells (docs/rpg/design/crime-and-law.md, section 10). Pure.

- **Where:** the arresting row's jail, or the nearest of the same law by escort (``law.jail_for``). The hero is moved
  there; companions wait where they were.
- **How long:** an hour a meal of the fine due after restitution, with the escort's hours, at least 8 hours and at most
  7 days; an open killing, 14 days. One stay serves every open offence (Q-254).
- **The hero's things:** stolen things go back to their owners (``settle_property``), everything else into the
  evidence chest (``ItemsHeld``), given back on release.
- **The card:** wait out the day, serve the rest, try to escape (one try a day: a very hard lock, or slipping past the
  turnkey; ``cells_ways`` has the others). An escape is an ``escape`` offence identified at once; the things stay in the chest. It writes
  ``Released`` with ``served`` false, which settles nothing.
- **Before a court** (stealth-and-intrigue.md, section 13; ``crime/court.py``): where the law has one, the stay may be
  a wait for the hero's hearing (``awaiting``); its end opens the hearing and settles nothing. What the court finds is
  served as a stay of its own (``heard``: the offences it was about), less the time already waited.
- **Release:** when the time is served, every open offence is settled ``served`` (a killing included) and the things
  come back.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CaptiveLed,
    CompanionOrdered,
    EscortChanged,
    HearingMoved,
    HeldReturned,
    ItemsHeld,
    ItemsReturned,
    Jailed,
    LocationChanged,
    NeedsChanged,
    OffenceSettled,
    PresenceChanged,
    PurseChanged,
    Released,
    StateChange,
    StopMade,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R

MIN_HOURS = 8
MAX_DAYS = 7
KILLING_DAYS = 14
ESCAPE_DIFFICULTY = 19  # very hard
ESCAPE_KINDS = ("pick_lock", "sneak")
DAY = L.MINUTES_PER_DAY
FED_FROM = MIN_HOURS * 60  # a wait this long has the cells' plain food and water, and the floor to sleep on
KEPT_AT = 40  # and leaves no need above this: well under where one presses, never comfortable


@dataclass(frozen=True)
class Cells:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def held(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's stay in the cells (``law.jail``), or {} when free."""
    return _d(L.state(simulation).get(LB.JAIL))


def sentence_hours(simulation: Mapping[str, Any], law_id: str, due: int, escort_minutes: int) -> int:
    """An hour a meal of the fine due, with the escort's hours, between 8 hours and 7 days; an open killing, 14 days."""
    if any(_s(row.get("kind")) == "killing" for row in L.open_offences(simulation, law_id)):
        return KILLING_DAYS * 24
    return hours_for(simulation, due, escort_minutes)


def hours_for(simulation: Mapping[str, Any], due: int, escort_minutes: int = 0) -> int:
    hours = due // max(1, L.meal(simulation)) + -(-max(0, escort_minutes) // 60)
    return min(MAX_DAYS * 24, max(MIN_HOURS, hours))


def jail(simulation: Mapping[str, Any], law_id: str, *, went_quietly: bool, pending: tuple[StateChange, ...] = (),
         hunters: bool = False, asked: bool = False) -> tuple[list[StateChange], list[str]]:
    """Taken to the cells by ``law_id``'s watch (or brought in by its ``hunters``): restitution first, then the
    sentence from what is still owed, the hero moved to the jail (by escort when the row has none), their things in
    the evidence chest, and companions left waiting where they were; the law's open bounty closed, paid to the hunters
    who brought them in or withdrawn (section 11). Where the law has a court that hears this, or the hero ``asked`` for
    one, the stay is the wait for it. ([], []) when the law has no jail."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.arrest import due_after

    world = L.world_of(simulation)
    here = routines.hero_location(simulation)
    jail_id, escort = L.jail_for(world, law_id, here)
    if not jail_id or held(simulation):
        return [], []
    restitution = [] if any(isinstance(change, ItemsReturned) for change in pending) else R.settle_property(
        simulation, law_id=law_id)
    due = due_after(simulation, law_id, [*pending, *restitution])
    hours = sentence_hours(simulation, law_id, due, escort)
    now = L.now(simulation)
    summons, until = _summoned(simulation, law_id, [*pending, *restitution], at=here, asked=asked)
    if until:
        hours = -(-max(0, until - now) // 60)
    kept = _kept(simulation, [*pending, *restitution])
    place = _s(_d(_d(world.get("locations")).get(jail_id)).get("name")) or "the cells"
    from app.apps.rpg.rules.crime.trespass import leaving

    changes: list[StateChange] = [*restitution, *leaving(simulation, jail_id)]  # taken out of where they were
    staying = routines.with_hero(simulation)
    changes += [CompanionOrdered(npc_id=npc, order="stay here", stance="stay", waiting_at=here, since=now)
                for npc in staying]
    changes += [Jailed(law_id=law_id, place_id=jail_id, until=until or now + hours * 60, went_quietly=went_quietly,
                       escorted_to=jail_id if jail_id != here else "", hours=hours, awaiting=bool(until)), *summons,
                *([ItemsHeld(item_ids=kept, law_id=law_id)] if kept else [])]
    from app.apps.rpg.rules.crime.bounties import closed_by_detention

    changes += closed_by_detention(simulation, law_id, hunters=hunters)
    if _d(L.state(simulation).get(LB.ESCORT)):  # one the hero was taking in goes free (section 14)
        changes.append(EscortChanged())
    slipped, gone = _slipped(simulation, pending)
    changes += slipped
    if jail_id != here:
        changes += [LocationChanged(location_id=jail_id, location_name=place),
                    # Whoever is there already: the hero is brought to them, they do not come up.
                    PresenceChanged(location_id=jail_id, present_npc_ids=[
                        npc for npc in routines.present_at(simulation, jail_id, now) if npc not in staying])]
    days, rest = divmod(hours, 24)
    told = f"you wait there for your hearing, {span(hours)}" if until else span(hours)
    lines = ["The watch takes back what you stole, for its owners."] if restitution else []
    lines.append(("The hunters hand you over, and the watch takes you" if hunters else "The watch takes you")
                 + f" to the cells at {place}" + (" under escort" if jail_id != here else "")
                 + f": {told}. Your things go into the evidence chest.")
    if staying:
        lines.append("Your companions wait where you were taken.")
    return changes, [*lines, *gone]


def _slipped(simulation: Mapping[str, Any], pending: Iterable[StateChange] = ()) -> tuple[list[StateChange], list[str]]:
    """Whoever the hero was leading out gets away while the watch takes the hero (stealth-and-intrigue.md, 15)."""
    from app.apps.rpg.rules.intrigue import captives
    from app.apps.rpg.rules.intrigue.freeing import name_of

    npc_id = captives.led(simulation)
    for change in pending:
        npc_id = change.npc_id if isinstance(change, CaptiveLed) else npc_id
    if not npc_id:
        return [], []
    return [CaptiveLed()], [f"{name_of(simulation, npc_id)} slips away while they take you."]


def span(hours: int) -> str:
    """A stay's length in words."""
    days, rest = divmod(max(0, hours), 24)
    return " and ".join(part for part in (f"{days} day{'s' if days != 1 else ''}" if days else "",
                                          f"{rest} hour{'s' if rest != 1 else ''}" if rest else "") if part) or "no time"


def _kept(simulation: Mapping[str, Any], pending: Iterable[StateChange]) -> list[str]:
    """What goes into the evidence chest: everything carried that ``pending`` doesn't give back to its owner."""
    from app.apps.rpg.rules.interactions.items import inventory_items

    returned = {item_id for change in pending if isinstance(change, ItemsReturned) for item_id in change.item_ids}
    return [key for key in (_s(row.get("item_id") or row.get("id") or row.get("name"))
                            for row in inventory_items(simulation)) if key and key not in returned]


def _summoned(simulation: Mapping[str, Any], law_id: str, pending: Sequence[StateChange], *, at: str,
              asked: bool) -> tuple[list[StateChange], int]:
    """The hearing this stay waits for, set now or set already (the hero was on bail), and its hour; ([], 0) for none."""
    from app.apps.rpg.rules.crime import court

    if not L.courts(L.world_of(simulation), law_id):
        return [], 0
    row = court.hearing(simulation)
    if _s(row.get("law_id")) == law_id:
        return [], max(int(row.get("minute") or 0), L.now(simulation))
    chosen = court.set_for(R.applied(simulation, pending), law_id, at=at, asked=asked)
    return ([chosen], chosen.minute) if chosen else ([], 0)


def custody(simulation: Mapping[str, Any], law_id: str, *, at: str, now: int) -> tuple[list[StateChange], list[str]]:
    """A hero who was free on bail in the law's hands again where its court sits (``at``): what was stolen given back,
    their things in the evidence chest, their companions beside them."""
    from app.apps.rpg.rules import routines

    jail_id, _ = L.jail_for(L.world_of(simulation), law_id, at)
    restitution = R.settle_property(simulation, law_id=law_id)
    kept = _kept(simulation, restitution)
    slipped, gone = _slipped(simulation)
    return [*restitution, *slipped,
            *(CompanionOrdered(npc_id=npc, order="stay here", stance="stay", waiting_at=at, since=now)
              for npc in routines.with_hero(simulation)),
            Jailed(law_id=law_id, place_id=jail_id or at, until=now, went_quietly=False, hours=0, awaiting=True),
            *([ItemsHeld(item_ids=kept, law_id=law_id)] if kept else [])], [
        *(["The watch takes back what you stole, for its owners."] if restitution else []), *gone]


def _out(simulation: Mapping[str, Any]) -> list[StateChange]:
    law_id = _s(held(simulation).get("law_id"))
    return [Released(law_id=law_id, served=False), HeldReturned(law_id=law_id)]


def freed(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """Let go with nothing to answer for: a court that found nothing."""
    return _out(simulation), ["You are free to go, and your things are given back to you."]


def let_go(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """Let go because there is nowhere to hold anybody any more: nothing settled, so the law still looks for them."""
    return _out(simulation), ["There is no cell left to keep you in. You are let go with your things, and nothing is "
                              "forgotten."]


def sentenced(simulation: Mapping[str, Any], incident_ids: list[str], *, hours: int, now: int, waited: int = 0
              ) -> tuple[list[StateChange], list[str]]:
    """The stay for what a court found (or for what it could not hear): ``hours``, less every minute held so far, for
    ``incident_ids`` alone; nothing left is served at once."""
    from app.apps.rpg.rules import routines

    stay = held(simulation)
    law_id = _s(stay.get("law_id"))
    since = int(stay.get("until") or 0) - int(stay.get("hours") or 0) * 60
    left = hours * 60 - max(0, waited) - max(0, now - since)
    world, here = L.world_of(simulation), routines.hero_location(simulation)
    jail_id = _s(stay.get("place_id"))
    if jail_id not in L.jails(world, law_id):
        jail_id, _ = L.jail_for(world, law_id, here)
    if left <= 0:
        return [OffenceSettled(law_id=law_id, incident_ids=incident_ids, how="served"),
                Released(law_id=law_id, served=True), HeldReturned(law_id=law_id)], [
            "The time you waited covers it: you have served it, and you are let out with your things."]
    if not jail_id:
        return let_go(simulation)
    left_hours = -(-left // 60)
    changes: list[StateChange] = [
        Released(law_id=law_id, served=False),
        Jailed(law_id=law_id, place_id=jail_id, until=now + left, went_quietly=False, hours=left_hours,
               heard=incident_ids)]
    if jail_id != here:
        name = _s(_d(_d(world.get("locations")).get(jail_id)).get("name")) or "the cells"
        changes += [LocationChanged(location_id=jail_id, location_name=name),
                    PresenceChanged(location_id=jail_id, present_npc_ids=())]
    return changes, [f"You are taken to the cells: {span(left_hours)} to serve."]


def ask_hearing(simulation: Mapping[str, Any]) -> Cells:
    """A hearing asked for from the cells, instead of serving: the stay becomes the wait for it."""
    from app.apps.rpg.rules.crime import court

    stay = held(simulation)
    law_id, now = _s(stay.get("law_id")), L.now(simulation)
    chosen = court.set_for(simulation, law_id, at=_s(stay.get("place_id")), asked=True) if may_ask(simulation) else None
    if chosen is None:
        return Cells(lines=["Nobody will hear your case here."], refused=True)
    since = int(stay.get("until") or 0) - int(stay.get("hours") or 0) * 60
    again = Jailed(law_id=law_id, place_id=_s(stay.get("place_id")), until=chosen.minute, went_quietly=False,
                   hours=-(-(chosen.minute - since) // 60), awaiting=True, tried_day=int(stay.get("tried_day", -1)))
    return Cells([Released(law_id=law_id, served=False), again, chosen],
                 [f"You ask to be heard. Your hearing is in {span(-(-(chosen.minute - now) // 60))}."], 10)


def may_ask(simulation: Mapping[str, Any]) -> bool:
    """Whether a hero in the cells may still ask for a hearing: once, where a court can sit and none is set."""
    from app.apps.rpg.rules.crime import court

    stay = held(simulation)
    law_id = _s(stay.get("law_id"))
    return bool(stay and not stay.get("awaiting") and not stay.get("heard") and L.courts(L.world_of(simulation), law_id)
                and court.set_for(simulation, law_id, at=_s(stay.get("place_id")), asked=True))


def bail(simulation: Mapping[str, Any]) -> Cells:
    """Bail paid: out until the hearing, with their things (section 13)."""
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.economy.trade import coins, purse

    cost, row, stay = court.can_bail(simulation), court.hearing(simulation), held(simulation)
    if not cost:
        return Cells(lines=["There is no bail for you."], refused=True)
    if purse(simulation) < cost:
        return Cells(lines=[f"Bail is {coins(cost, simulation)}, more than you have."], refused=True)
    since = int(stay.get("until") or 0) - int(stay.get("hours") or 0) * 60
    paid = HearingMoved(move="bail", coins=cost, waited=max(0, L.now(simulation) - since),
                        incident_ids=[_s(case.get("incident_id")) for case in court.charges(simulation, row)])
    minute = int(row.get("minute") or 0)
    return Cells([PurseChanged(delta_copper=-cost, reason="bail", counterparty=court.BAIL_SINK), paid, *_out(simulation)],
                 [f"You pay {coins(cost, simulation)} bail and are let out with your things. Be at the hearing in "
                  f"{span(-(-(minute - L.now(simulation)) // 60))}, or the bail is lost and the watch comes for you."], 10)


def pay(simulation: Mapping[str, Any]) -> Cells:
    """What a court set, paid instead of served: the offences it was about are closed and the hero is let out."""
    from app.apps.rpg.rules.crime.arrest import paid

    if not can_pay(simulation):
        return Cells(lines=["That can't be paid off."], refused=True)
    law_id = _s(held(simulation).get("law_id"))
    changes, lines = paid(simulation, law_id, only=serving(simulation))
    return Cells([*changes, *_out(simulation)], [*lines, "Your things are given back to you."], 10)


def can_pay(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero can pay what they were found to owe: no killing, and the coin for it."""
    from app.apps.rpg.rules.economy.trade import purse

    offences = serving(simulation)
    return (bool(offences) and all(_s(row.get("kind")) in R.SETTLES_WITH_COIN for row in offences)
            and 0 < L.fine_due(offences) <= purse(simulation))


def serving(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The open offences a court's finding put the hero here for."""
    stay = held(simulation)
    heard = {_s(one) for one in stay.get("heard") or ()}
    return [row for row in L.open_offences(simulation, _s(stay.get("law_id"))) if _s(row.get("incident_id")) in heard]


def released(simulation: Mapping[str, Any], *, now: int | None = None) -> tuple[list[StateChange], list[str]]:
    """The time served: every open offence of the law settled ``served`` (a killing included; only those a court
    found, after one), the hero let out with their things. A wait for a hearing ends in the hearing."""
    stay = held(simulation)
    law_id = _s(stay.get("law_id"))
    if not law_id:
        return [], []
    if stay.get("awaiting"):
        return _heard_now(simulation, now=int(stay.get("until") or 0) if now is None else now)
    offences = serving(simulation) if stay.get("heard") else L.open_offences(simulation, law_id)
    settled = [_s(row.get("incident_id")) for row in offences]
    changes: list[StateChange] = []
    if settled:
        changes.append(OffenceSettled(law_id=law_id, incident_ids=settled, how="served"))  # type: ignore[arg-type]
    changes += [Released(law_id=law_id, served=True), HeldReturned(law_id=law_id)]  # this law's things only
    from app.apps.rpg.rules.crime import court

    moved, said = court.served_through(simulation, law_id=law_id, until=max(now or 0, int(stay.get("until") or 0)))
    return [*changes, *moved], ["Your time is served. The turnkey gives you back your things and lets you out.", *said]


def _heard_now(simulation: Mapping[str, Any], *, now: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.crime import court

    row = court.hearing(simulation)
    if court.is_open(row):  # before the court already: only its finding ends the stay
        return [], []
    sitting = court.sits(simulation, _s(row.get("law_id")), place=_s(row.get("place_id"))) if row else None
    if sitting is None or not L.open_offences(simulation, _s(row.get("law_id"))):
        return court.dropped(simulation, now=now)
    back = court.bail_back(row)  # bail paid before the same law took them again: they do come before the court
    changes, lines = court.opening(simulation, sitting)
    return [*back, *changes], [*(["You are here for your hearing, and your bail comes back to you."] if back else []),
                               *lines]


def left_to_serve(simulation: Mapping[str, Any]) -> int:
    """The minutes of the stay still to serve (0 when free or done)."""
    stay = held(simulation)
    return max(0, int(stay.get("until") or 0) - L.now(simulation)) if stay else 0


def _fed(simulation: Mapping[str, Any], minutes: int) -> list[StateChange]:
    """What the cells' food, water and floor ease of the hero's needs over a wait of ``minutes``."""
    from app.apps.rpg.rules import survival

    body = survival.body_of(simulation)
    if minutes < FED_FROM or not body["enabled"]:
        return []
    eased = {need: min(0, KEPT_AT - int(body[need])) for need in ("hunger", "thirst", "fatigue")}
    return [NeedsChanged(**eased)] if any(eased.values()) else []


def serve(simulation: Mapping[str, Any], *, all_of_it: bool) -> Cells:
    """Wait out the day (at most a day), or serve the rest at once; the release comes with the time's end."""
    left = left_to_serve(simulation)
    if not held(simulation):
        return Cells(lines=["You are not in the cells."], refused=True)
    minutes = left if all_of_it else min(left, DAY)
    if minutes <= 0:
        changes, lines = released(simulation)
        return Cells(changes, lines)
    if minutes >= left:
        changes, lines = released(simulation)
        fed = _fed(simulation, minutes)
        if held(simulation).get("awaiting"):
            return Cells([*fed, *changes], ["You wait on the cell's bench until they come for you.", *lines], minutes)
        return Cells([*fed, *changes], ["The days pass on the cell's bench: plain food, water and the floor.", *lines], minutes)
    hours = minutes // 60
    return Cells(_fed(simulation, minutes), [f"You wait out the day in the cells: {hours} hours pass, with plain food and water. "
                      f"{-(-(left - minutes) // 60)} hours are still to "
                      + ("go until your hearing." if held(simulation).get("awaiting") else "serve.")], minutes)


def escape(simulation: Mapping[str, Any], kind: str, *, turn_key: str, difficulty: int = ESCAPE_DIFFICULTY) -> Cells:
    """One try a day, at a very hard lock or slipping past the turnkey (easier with help from outside, ``difficulty``:
    ``cells_ways``)."""
    from app.apps.rpg.rules.checks import check

    stay = held(simulation)
    if not _s(stay.get("law_id")):
        return Cells(lines=["You are not in the cells."], refused=True)
    if int(stay.get("tried_day", -1)) == L.today(simulation):
        return Cells(lines=["You have tried once today; the turnkey watches you closer now. Wait for another day."],
                     refused=True)
    kind = kind if kind in ESCAPE_KINDS else "pick_lock"
    tried = check(simulation, kind, "", turn_key=turn_key, difficulty=difficulty, second_chance=True)
    if tried.band == "failure":
        return caught(simulation, changes=tried.changes, lines=tried.lines, rolls=tried.rolls)
    return away(simulation, turn_key=turn_key, changes=tried.changes, lines=tried.lines, band=tried.band,
                rolls=tried.rolls)


def caught(simulation: Mapping[str, Any], *, changes: Sequence[StateChange], lines: Sequence[str],
           rolls: tuple[dict[str, Any], ...] = ()) -> Cells:
    """A try at getting out that failed, whatever the way: a day added to the stay; before a hearing it counts there
    instead, once."""
    from app.apps.rpg.rules import routines

    stay, day = held(simulation), L.today(simulation)
    law_id, waiting = _s(stay.get("law_id")), bool(stay.get("awaiting"))
    later = Jailed(law_id=law_id, place_id=_s(stay.get("place_id")) or routines.hero_location(simulation),
                   until=int(stay.get("until") or 0) + (0 if waiting else DAY),
                   went_quietly=bool(stay.get("went_quietly")), escorted_to=_s(stay.get("escorted_to")),
                   hours=int(stay.get("hours") or 0) + (0 if waiting else 24), tried_day=day, awaiting=waiting,
                   heard=[_s(one) for one in stay.get("heard") or ()])
    return Cells([*changes, Released(law_id=law_id, served=False), later,
                  *([HearingMoved(move="tried")] if waiting else [])],
                 [*lines, "The turnkey catches you at it: " + (
                     "it will be held against you at your hearing." if waiting else "a day is added to your stay.")],
                 10, rolls=rolls)


def still_held(tried: Cells) -> bool:
    """Whether a try came to ``caught``."""
    return any(isinstance(change, Jailed) for change in tried.changes)


def away(simulation: Mapping[str, Any], *, turn_key: str, changes: Sequence[StateChange], lines: Sequence[str],
         band: str = "success", rolls: tuple[dict[str, Any], ...] = (), quiet: str = "") -> Cells:
    """Out, whatever the way: an ``escape`` offence identified at once, the things left in the evidence chest.
    ``quiet``: the turnkey who let the hero out, and tells of it when the empty cell is found, the next morning."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.crime.bounties import after_escape
    from app.apps.rpg.rules.intrigue.captives_taken import morning

    stay, day, now = held(simulation), L.today(simulation), L.now(simulation)
    law_id, here = _s(stay.get("law_id")), routines.hero_location(simulation)
    act = ActCommitted(act_id=f"act:{turn_key}:escape", law_id=law_id, kind="escape", place_id=here,
                       companions=routines.with_hero(simulation), band=band, outcome="done", day=day,  # type: ignore[arg-type]
                       minute=now, decisions=[{"npc_id": quiet, "decision": "report_later", "due": morning(now),
                                               "saw": True}] if quiet else [])
    escaped: list[StateChange] = [act]
    posted: list[StateChange] = []
    told = ["You are out of the cells and away. Your things stay in the evidence chest, and "
            + ("in the morning they will find the cell empty." if quiet else "the watch will want you for this.")]
    if not quiet:
        escaped += R.reported(simulation, act.model_dump(), how="caught")
        posted, said = after_escape(simulation, law_id, escaped, place_id=here)  # the pursuit renewed (section 11)
        told += said
    over = court.closed(simulation) if stay.get("awaiting") else []  # no hearing for one who isn't there
    if over and court.bail_back(court.hearing(simulation)):  # paid before they were taken again
        told.append("The bail you had paid is lost.")
    gone = StopMade(place_id=here, day=day)  # out and away: the watch at the jail doesn't stop them again today
    return Cells([*changes, Released(law_id=law_id, served=False), *over, *escaped, gone, *posted], [*lines, *told], 10,
                 rolls=rolls)


__all__ = ["Cells", "ESCAPE_DIFFICULTY", "KILLING_DAYS", "MAX_DAYS", "MIN_HOURS", "ask_hearing", "away", "bail", "can_pay",
           "caught", "custody", "escape", "freed", "held", "hours_for", "jail", "left_to_serve", "let_go", "may_ask", "pay",
           "released", "sentence_hours", "sentenced", "serve", "serving", "span", "still_held"]

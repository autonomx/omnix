"""The cells (docs/rpg/design/crime-and-law.md, section 10). Pure.

- **Where:** the arresting row's jail, or the nearest of the same law by escort (``law.jail_for``). The hero is moved
  there; companions wait where they were.
- **How long:** an hour a meal of the fine due after restitution, with the escort's hours, at least 8 hours and at most
  7 days; an open killing, 14 days. One stay serves every open offence (Q-254).
- **The hero's things:** stolen things go back to their owners (``settle_property``), everything else into the
  evidence chest (``ItemsHeld``), given back on release.
- **The card:** wait out the day, serve the rest, try to escape (one try a day: a very hard lock, or slipping past the
  turnkey). An escape is an ``escape`` offence identified at once; the things stay in the chest. It writes
  ``Released`` with ``served`` false, which settles nothing.
- **Release:** when the time is served, every open offence is settled ``served`` (a killing included) and the things
  come back.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CompanionOrdered,
    EscortChanged,
    HeldReturned,
    ItemsHeld,
    ItemsReturned,
    Jailed,
    LocationChanged,
    NeedsChanged,
    OffenceSettled,
    PresenceChanged,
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
    hours = due // max(1, L.meal(simulation)) + -(-max(0, escort_minutes) // 60)
    return min(MAX_DAYS * 24, max(MIN_HOURS, hours))


def jail(simulation: Mapping[str, Any], law_id: str, *, went_quietly: bool, pending: tuple[StateChange, ...] = (),
         hunters: bool = False) -> tuple[list[StateChange], list[str]]:
    """Taken to the cells by ``law_id``'s watch (or brought in by its ``hunters``): restitution first, then the
    sentence from what is still owed, the hero moved to the jail (by escort when the row has none), their things in
    the evidence chest, and companions left waiting where they were; the law's open bounty closed, paid to the hunters
    who brought them in or withdrawn (section 11). ([], []) when the law has no jail."""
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
    returned = {item_id for change in [*pending, *restitution] if isinstance(change, ItemsReturned)
                for item_id in change.item_ids}
    from app.apps.rpg.rules.interactions.items import inventory_items

    kept = [key for key in (_s(row.get("item_id") or row.get("id") or row.get("name")) for row in inventory_items(simulation))
            if key and key not in returned]
    place = _s(_d(_d(world.get("locations")).get(jail_id)).get("name")) or "the cells"
    from app.apps.rpg.rules.crime.trespass import leaving

    changes: list[StateChange] = [*restitution, *leaving(simulation, jail_id)]  # taken out of where they were
    staying = routines.with_hero(simulation)
    changes += [CompanionOrdered(npc_id=npc, order="stay here", stance="stay", waiting_at=here, since=now)
                for npc in staying]
    changes += [Jailed(law_id=law_id, place_id=jail_id, until=now + hours * 60, went_quietly=went_quietly,
                       escorted_to=jail_id if jail_id != here else "", hours=hours),
                *([ItemsHeld(item_ids=kept, law_id=law_id)] if kept else [])]
    from app.apps.rpg.rules.crime.bounties import closed_by_detention

    changes += closed_by_detention(simulation, law_id, hunters=hunters)
    if _d(L.state(simulation).get(LB.ESCORT)):  # one the hero was taking in goes free (section 14)
        changes.append(EscortChanged())
    if jail_id != here:
        changes += [LocationChanged(location_id=jail_id, location_name=place),
                    # Whoever is there already: the hero is brought to them, they do not come up.
                    PresenceChanged(location_id=jail_id, present_npc_ids=[
                        npc for npc in routines.present_at(simulation, jail_id, now) if npc not in staying])]
    days, rest = divmod(hours, 24)
    told = " and ".join(part for part in (f"{days} day{'s' if days != 1 else ''}" if days else "",
                                          f"{rest} hour{'s' if rest != 1 else ''}" if rest else "") if part)
    lines = ["The watch takes back what you stole, for its owners."] if restitution else []
    lines.append(("The hunters hand you over, and the watch takes you" if hunters else "The watch takes you")
                 + f" to the cells at {place}" + (" under escort" if jail_id != here else "")
                 + f": {told}. Your things go into the evidence chest.")
    if staying:
        lines.append("Your companions wait where you were taken.")
    return changes, lines


def released(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The time served: every open offence of the law settled ``served`` (a killing included), the hero let out with
    their things."""
    stay = held(simulation)
    law_id = _s(stay.get("law_id"))
    if not law_id:
        return [], []
    settled = [_s(row.get("incident_id")) for row in L.open_offences(simulation, law_id)]
    changes: list[StateChange] = []
    if settled:
        changes.append(OffenceSettled(law_id=law_id, incident_ids=settled, how="served"))  # type: ignore[arg-type]
    changes += [Released(law_id=law_id, served=True), HeldReturned(law_id=law_id)]  # this law's things only
    return changes, ["Your time is served. The turnkey gives you back your things and lets you out."]


def left_to_serve(simulation: Mapping[str, Any]) -> int:
    """The minutes of the stay still to serve (0 when free or done)."""
    stay = held(simulation)
    return max(0, int(stay.get("until") or 0) - L.now(simulation)) if stay else 0


def _kept(simulation: Mapping[str, Any], minutes: int) -> list[StateChange]:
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
        return Cells([*_kept(simulation, minutes), *changes], ["The days pass on the cell's bench: plain food, water and the floor.", *lines], minutes)
    hours = minutes // 60
    return Cells(_kept(simulation, minutes), [f"You wait out the day in the cells: {hours} hours pass, with plain food "
                      "and water. "
                      f"{-(-(left - minutes) // 60)} hours are still to serve."], minutes)


def escape(simulation: Mapping[str, Any], kind: str, *, turn_key: str) -> Cells:
    """One try a day, at a very hard lock or slipping past the turnkey: out, an ``escape`` offence identified at
    once, the things left in the evidence chest; failed, a day added to the stay."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import check

    stay = held(simulation)
    law_id = _s(stay.get("law_id"))
    if not law_id:
        return Cells(lines=["You are not in the cells."], refused=True)
    day = L.today(simulation)
    if int(stay.get("tried_day", -1)) == day:
        return Cells(lines=["You have tried once today; the turnkey watches you closer now. Wait for another day."],
                     refused=True)
    kind = kind if kind in ESCAPE_KINDS else "pick_lock"
    tried = check(simulation, kind, "", turn_key=turn_key, difficulty=ESCAPE_DIFFICULTY)
    here = routines.hero_location(simulation)
    if tried.band == "failure":
        later = Jailed(law_id=law_id, place_id=_s(stay.get("place_id")) or here, until=int(stay.get("until") or 0) + DAY,
                       went_quietly=bool(stay.get("went_quietly")), escorted_to=_s(stay.get("escorted_to")),
                       hours=int(stay.get("hours") or 0) + 24, tried_day=day)
        return Cells([*tried.changes, Released(law_id=law_id, served=False), later],
                     [*tried.lines, "The turnkey catches you at it: a day is added to your stay."], 10,
                     rolls=tried.rolls)
    act = ActCommitted(act_id=f"act:{turn_key}:escape", law_id=law_id, kind="escape", place_id=here,
                       companions=routines.with_hero(simulation), band=tried.band, outcome="done", day=day,
                       minute=L.now(simulation))
    escaped = [act, *R.reported(simulation, act.model_dump(), how="caught")]
    from app.apps.rpg.rules.crime.bounties import after_escape

    posted, told = after_escape(simulation, law_id, escaped, place_id=here)  # the pursuit renewed (section 11)
    away = StopMade(place_id=here, day=day)  # out and away: the watch at the jail doesn't stop them again today
    return Cells([*tried.changes, Released(law_id=law_id, served=False), *escaped, away, *posted],
                 [*tried.lines, "You are out of the cells and away. Your things stay in the evidence chest, and the "
                  "watch will want you for this.", *told], 10, rolls=tried.rolls)


__all__ = ["Cells", "ESCAPE_DIFFICULTY", "KILLING_DAYS", "MAX_DAYS", "MIN_HOURS", "escape", "held", "jail",
           "left_to_serve", "released", "sentence_hours", "serve"]

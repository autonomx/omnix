"""The party's means (docs/rpg/design/travel-modes.md, sections 6 and 7): who operates which ride, who sits where,
who leads the pack rides and who walks; the ways they can all take, the pace the slowest sets on each way, and each
member's body activity and shelter.

Pure: it reads the rides with the party (``rides.rides_with_party``, or the rows the caller gives) and the members
travelling with the hero, and decides. The hero first, then each member in the party's order:

1. the hero operates the ride the action names (``ride_id``: a row id or a ride id), else their fastest ride by road
   pace, unless told to walk; a named ride not with the party, or a ``pack`` ride, is refused with the reason;
2. each member takes a free seat in a ride already assigned (the hero's first, then in assignment order), else a ride
   no one operates, else walks;
3. each ``pack`` ride is led by a mounted member if there is one, at its ``led_pace`` if it has one; else on foot at
   its ``pace``;
4. a ``wagon`` or ``vehicle`` no one operates is ``left``: the journey asks first (a ride is never left silently).

Walking (``walk``): everyone on foot, the mounts and pack rides led on foot, every ``wagon`` and ``vehicle`` left.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.rules import weather
from app.apps.rpg.rules.health import effects
from app.apps.rpg.rules.rides import fuel_left, rides_with_party
from app.apps.rpg.rules.ways import track_pace
from app.apps.rpg.rules.weather import protects_of
from app.apps.rpg.rules.wording import listed

K = 1000
HERO = "hero"
WALKING_WAYS = frozenset({"road", "track"})
OPERATED_ROLES = ("mount", "wagon", "vehicle")
ROAD_ACTIVITY = "road"  # walking, riding a mount or behind its rider (section 7)
SEATED_ACTIVITY = "awake"  # driving a wagon or vehicle, or a passenger in one


@dataclass(frozen=True)
class Seat:
    """One member's means: the ride they are on (its row id; "" walking) and how (``operate``, ``seat``, ``walk``)."""
    member: str
    ride: str = ""
    how: str = "walk"


@dataclass(frozen=True)
class Assignment:
    seats: tuple[Seat, ...] = ()
    led: tuple[tuple[str, str], ...] = ()  # (a pack ride's row id, the mounted member leading it; "" on foot)
    left: tuple[str, ...] = ()  # wagons and vehicles no one operates
    refused: str = ""  # why the named ride cannot be the hero's
    figures: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)  # row id -> resolved ride
    names: Mapping[str, str] = field(default_factory=dict)  # row id -> its name
    footing: Mapping[str, bool] = field(default_factory=dict)  # member -> has footing (weather 2.3)
    display: Mapping[str, str] = field(default_factory=dict)  # member id -> their name
    empties: frozenset[str] = frozenset()  # powered rides whose tanks are empty
    slowed: Mapping[str, int] = field(default_factory=dict)  # member -> percent of walking's time, past 100

    def seat_of(self, member: str) -> Seat:
        return next((seat for seat in self.seats if seat.member == member), Seat(member))

    @property
    def hero_ride(self) -> str:
        seat = self.seat_of(HERO)
        return seat.ride if seat.how == "operate" else ""

    @property
    def operated(self) -> tuple[str, ...]:
        """The rides someone operates, in assignment order (what burns fuel, section 8)."""
        return tuple(seat.ride for seat in self.seats if seat.how == "operate")

    @property
    def walkers(self) -> tuple[str, ...]:
        return tuple(seat.member for seat in self.seats if seat.how == "walk")

    @property
    def used(self) -> tuple[str, ...]:
        """Every ride going with the party: operated, then led."""
        return (*self.operated, *(row for row, _leader in self.led))

    def empty(self, row: str) -> bool:
        """Whether a powered ride's tank is empty: it cannot be operated (section 8)."""
        return row in self.empties

    def role(self, row: str) -> str:
        return _s(_d(self.figures.get(row)).get("role"))

    def ways(self) -> frozenset[str]:
        """The ways every member's means can take (section 6, the intersection)."""
        found = set(WALKING_WAYS) if self.walkers or any(not leader for _row, leader in self.led) else None
        for row in self.used:
            own = {_s(way) for way in _l(_d(self.figures.get(row)).get("ways"))} or {"road"}
            found = own if found is None else found & own
        return frozenset(found if found is not None else WALKING_WAYS)

    def pace_on(self, way: str) -> int:
        """The party's pace on ``way`` in thousandths (×1 walking): the slowest member's or ride's (Q-327)."""
        def on(pace: int) -> int:
            return track_pace(pace) if way == "track" else pace

        paces = [K * max(self.slowed.get(member, 100) for member in self.walkers) // 100] if self.walkers else []
        for row in self.operated:
            paces.append(on(int(_d(self.figures.get(row)).get("pace") or K)))
        for row, leader in self.led:  # led by a rider at its led pace, else on foot at its pace (never past walking)
            ride = _d(self.figures.get(row))
            # a spare mount carries nobody: it follows a rider at its own pace
            led = int(ride.get("led_pace") or 0) or (int(ride.get("pace") or K) if self.role(row) == "mount" else 0)
            paces.append(on(led if leader and led else max(K, int(ride.get("pace") or K))))
        return max(paces) if paces else K

    def activity(self, member: str) -> str:
        """A member's body activity on the move (section 7): ``road`` walking or on a mount, ``awake`` driving a
        wagon or vehicle or carried in one."""
        seat = self.seat_of(member)
        if seat.how == "walk" or self.role(seat.ride) == "mount":
            return ROAD_ACTIVITY
        return SEATED_ACTIVITY

    def sheltered(self, member: str) -> bool:
        seat = self.seat_of(member)
        return seat.how != "walk" and _d(self.figures.get(seat.ride)).get("sheltered") is True

    def activities(self) -> dict[str, str]:
        """Each member's activity but the hero's, for ``survival.members_lived`` and ``provisions``."""
        return {seat.member: self.activity(seat.member) for seat in self.seats if seat.member != HERO}

    def protects(self, hero: frozenset[str]) -> frozenset[str]:
        """The party's protection for the ground (section 5): ``footing`` only when every member on foot or on a
        mount has it (the heaviest ground any of them meets sets the party's); none when no one is."""
        exposed = [seat.member for seat in self.seats if seat.how == "walk" or self.role(seat.ride) == "mount"]
        kinds = set(hero) - {"footing"}
        if exposed and all(self.footing.get(member, False) for member in exposed):
            kinds.add("footing")
        return frozenset(kinds)

    def speaks(self) -> str:
        """The assignment in a short line for the narrator ("You ride the horse; Joss rides behind you on it.")."""
        parts = []
        for seat in self.seats:
            who = "You" if seat.member == HERO else self.display.get(seat.member, seat.member)
            name = self.names.get(seat.ride, seat.ride)
            if seat.how == "operate":
                verb = "ride" if self.role(seat.ride) == "mount" else "drive"
                parts.append(f"{who} {verb if who == 'You' else verb + 's'} the {name.casefold()}")
            elif seat.how == "seat":
                ride = "ride" if who == "You" else "rides"
                if self.role(seat.ride) != "mount":
                    parts.append(f"{who} {ride} along in the {name.casefold()}")
                    continue
                rider = next((row.member for row in self.seats if row.ride == seat.ride and row.how == "operate"), "")
                before = "you" if rider == HERO else self.display.get(rider, rider)
                it = "it" if parts and parts[-1].endswith(f"the {name.casefold()}") else f"the {name.casefold()}"
                parts.append(f"{who} {ride} behind {before} on {it}")
        walking = [self.display.get(member, member) for member in self.walkers if member != HERO]
        if parts and walking:  # said too, and why the way takes a walker's time (a playtest)
            parts.append(f"{listed(walking)} {'walks' if len(walking) == 1 else 'walk'} beside")
        on_foot = [f"the {self.names.get(row, row).casefold()}" for row, leader in self.led if not leader]
        if on_foot:  # said, or the telling mounts whoever rode it last (a playtest)
            parts.append(f"You {'go on foot and ' if not parts else ''}lead {listed(on_foot)}")
        return "; ".join(parts) + "." if parts else ""


def _ride_rows(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    return [_d(row) for row in (rows if rows is not None else rides_with_party(simulation))]


def named_row(rows: Sequence[Mapping[str, Any]], ride_id: str) -> dict[str, Any]:
    """The row ``ride_id`` names: a row id, else the first row of that ride ({} for none)."""
    from app.apps.rpg.rules.rides import ride_id_of

    kept = [_d(row) for row in rows]
    return (next((row for row in kept if _s(row.get("item_id")) == ride_id), None)
            or next((row for row in kept if ride_id_of(row) == ride_id), None) or {})


def member_footing(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether a member has footing: from the gear the hero lent them (party.md, section 5)."""
    inventory = _d(row.get("inventory"))
    return any("footing" in protects_of(simulation, _d(item)) for item in _l(inventory.get("items")))


def assign(simulation: Mapping[str, Any], *, ride_id: str = "", walk: bool = False,
           rows: Sequence[Mapping[str, Any]] | None = None, members: Sequence[Mapping[str, Any]] | None = None
           ) -> Assignment:
    """The party's assignment (section 6). ``rows``: the rides with the party (``rides_with_party`` when None);
    ``members``: the members travelling with the hero (``active_members`` when None)."""
    from app.apps.rpg.rules.rides import definition_of, ride_id_of

    rides = _ride_rows(simulation, rows)
    party = [_d(row) for row in (members if members is not None else active_members(simulation))]
    figures = {_s(row.get("item_id")): definition_of(simulation, ride_id_of(row)) for row in rides}
    names = {_s(row.get("item_id")): _s(row.get("name")) or _s(figures[_s(row.get("item_id"))].get("name"))
             for row in rides}
    footing = {HERO: "footing" in weather.protection(simulation),
               **{_s(row.get("npc_id")): member_footing(simulation, row) for row in party if _s(row.get("npc_id"))}}
    order = [HERO, *(_s(row.get("npc_id")) for row in party if _s(row.get("npc_id")))]
    display = {_s(row.get("npc_id")): _s(row.get("name")) or _s(row.get("npc_id")) for row in party}

    slowed = {member: percent for member in order if (percent := effects.walks_at(simulation, member)) > 100}

    def role(row_id: str) -> str:
        return _s(figures[row_id].get("role"))

    by_id = {_s(row.get("item_id")): row for row in rides}
    empties = frozenset(row for row in by_id if fuel_left(by_id[row], figures[row]) == 0)

    def operable(row_id: str) -> bool:
        return role(row_id) in OPERATED_ROLES and row_id not in empties

    ids = [_s(row.get("item_id")) for row in rides]
    if walk:
        walked = tuple((row, "") for row in ids if role(row) in ("mount", "pack"))
        stays = tuple(row for row in ids if role(row) in ("wagon", "vehicle"))
        return Assignment(seats=tuple(Seat(member) for member in order), led=walked, left=stays, figures=figures,
                          names=names, footing=footing, display=display, empties=empties, slowed=slowed)
    refused = ""
    hero_ride = ""
    if ride_id:
        named = named_row(rides, ride_id)
        if not named:
            refused = "That ride is not with you."
        elif role(_s(named.get("item_id"))) not in OPERATED_ROLES:
            refused = f"The {names[_s(named.get('item_id'))].casefold()} carries goods, not riders."
        elif _s(named.get("item_id")) in empties:
            refused = f"The {names[_s(named.get('item_id'))].casefold()}'s tank is empty."
        else:
            hero_ride = _s(named.get("item_id"))
    if not ride_id or refused:
        hero_ride = min((row for row in ids if operable(row)), key=lambda row: (int(figures[row].get("pace") or K), row),
                        default="")
    seats: dict[str, Seat] = {HERO: Seat(HERO, hero_ride, "operate") if hero_ride else Seat(HERO)}
    assigned = [hero_ride] if hero_ride else []
    taken = {hero_ride: 0} if hero_ride else {}
    for member in order[1:]:
        seat = next((Seat(member, row, "seat") for row in assigned
                     if taken[row] < int(figures[row].get("seats") or 0)), None)
        if seat is not None:
            taken[seat.ride] += 1
        else:
            spare = next((row for row in ids if operable(row) and row not in taken), "")
            if spare:
                seat = Seat(member, spare, "operate")
                assigned.append(spare)
                taken[spare] = 0
            else:
                seat = Seat(member)
        seats[member] = seat
    mounted = next((member for member in order
                    if seats[member].how in ("operate", "seat") and role(seats[member].ride) == "mount"), "")
    walkers = any(seats[member].how == "walk" for member in order)
    led: list[tuple[str, str]] = []
    left: list[str] = []
    for row in ids:  # a pack ride, or a mount no one rides: led by a rider, else by a walker; else it stays
        if row in taken or role(row) not in ("pack", "mount"):
            continue
        if mounted or walkers:
            led.append((row, mounted))
        else:
            left.append(row)
    left += [row for row in ids if role(row) in ("wagon", "vehicle") and row not in taken]
    return Assignment(seats=tuple(seats[member] for member in order), led=tuple(led), left=tuple(left),
                      refused=refused, figures=figures, names=names, footing=footing, display=display,
                      empties=empties, slowed=slowed)


__all__ = ["Assignment", "HERO", "Seat", "assign", "member_footing", "named_row"]

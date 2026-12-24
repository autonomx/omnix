"""The hero's animal (docs/rpg/design/living-nature.md, 5.3 and 5.4): its row, what it is told, what it does at the
hero's side, where it can go, and its day. Pure.

One at a time (Q-1030), neither a member of the party nor a ride, and never killed (Q-1031): with no health left it is
gone for three days and comes back hurt. How a beast is won is ``winning``'s, what it eats is ``animal_food``'s.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.core.wayside_spots import is_wayside
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.animal_book import STAYING, WAITING, WITH
from app.apps.rpg.foundation.state.changes import AnimalChanged, AnimalJoined, AnimalLeft, StateChange
from app.apps.rpg.rules.nature import animal_food as food, land
from app.apps.rpg.rules.nature.course import DAY, events_of, taken_at

TRUST = {"won": 40, "bought": 25}  # what it begins with (Q-1034)
FED, UNFED, CARED, LEFT, BACK_HURT = 3, 10, 4, 3, 10  # trust won and lost
APART_MOST = 3  # nights it bears being left behind
AWAY_DAYS = 3  # Q-1063
KEEPS_WATCH, TRACKS, FIGHTS = 25, 40, 70  # the trust each takes (5.4)
CARE_MINUTES, ORDER_MINUTES = 30, 1
NAME_MOST = 40
AWAY = "away"


@dataclass(frozen=True)
class Done:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = 0


def _no(line: str) -> Done:
    return Done(lines=[line], refused=True)


# -- its row ------------------------------------------------------------------------------------------------------------
def animal(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's animal, {} for none."""
    return _sections.animal_of(simulation)


def definition(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules import ecology

    return _d(ecology.definitions(simulation).get(_s(row.get("creature"))))


def called(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Its name inside a sentence: the one the hero gave it, else "the grey wolf"."""
    name, kind = _s(row.get("name")), _s(definition(simulation, row).get("name"))
    return f"the {name.casefold()}" if name.casefold() == kind.casefold() else name


def sentence(simulation: Mapping[str, Any], row: Mapping[str, Any], rest: str) -> str:
    said = called(simulation, row)
    return f"{said[:1].upper()}{said[1:]} {rest}"


def first_row(simulation: Mapping[str, Any], kind: Mapping[str, Any], *, trust: str, day: int) -> AnimalJoined:
    """An animal new to the hero, whole and fed for the day: its level its definition's or the hero's, whichever is
    lower. One that can't come in where they are waits outside."""
    from app.apps.rpg.rules.creature_kinds import numbers_at, written_level
    from app.apps.rpg.rules.ecology import hero_level

    creature, here = _s(kind.get("definition_id")), _here(simulation)
    level = min(written_level(kind), hero_level(simulation))
    health = int(numbers_at(kind, level)["max_hp"])
    comes = admits(simulation, here, kind)
    return AnimalJoined(animal={
        "id": f"animal:{creature}:{day}", "creature": creature, "name": _s(kind.get("name")) or "Animal", "level": level,
        "trust": TRUST[trust], "place": WITH if comes else WAITING,
        "place_id": here if comes else _outside(simulation, here, here, kind), "hp": health, "max_hp": health, "state": "well",
        "away_until": 0, "fed_day": day, "fed_over": 0, "cared_day": 0, "won_day": day, "apart": 0, "guards": False})


def hurt(row: Mapping[str, Any]) -> bool:
    """Below a third of its health: it doesn't fight."""
    return int(row.get("hp") or 0) * 3 < int(row.get("max_hp") or 0)


def hungry(row: Mapping[str, Any], day: int) -> bool:
    """Whether the last day that ended left it unfed."""
    return bool(row) and int(row.get("fed_day") or 0) < day - 1


def manner(row: Mapping[str, Any]) -> str:
    """How it is with the hero, in one word."""
    trust = int(row.get("trust") or 0)
    return "wary" if trust < KEEPS_WATCH else "watchful" if trust < TRACKS else "trusting" if trust < FIGHTS else "loyal"


# -- what it does (5.4) ---------------------------------------------------------------------------------------------------
def at_side(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The animal, if it is well and at the hero's side; {} otherwise."""
    row = animal(simulation)
    return row if row.get("place") == WITH and row.get("state") != AWAY else {}


def _does(simulation: Mapping[str, Any], trust: int) -> bool:
    row = at_side(simulation)
    return bool(row) and int(row.get("trust") or 0) >= trust


def keeps_watch(simulation: Mapping[str, Any]) -> bool:
    return _does(simulation, KEEPS_WATCH)


def tracks(simulation: Mapping[str, Any]) -> bool:
    return _does(simulation, TRACKS)


def fights(simulation: Mapping[str, Any]) -> bool:
    return _does(simulation, FIGHTS) and not hurt(animal(simulation))


# -- where it is (5.3) ----------------------------------------------------------------------------------------------------
def _here(simulation: Mapping[str, Any]) -> str:
    return _s(_d(_sections.player_state_of(simulation)).get("location_id"))


def place_name(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.wording import in_sentence

    return in_sentence(_s(_d(land.places(simulation).get(place)).get("name"))) or "that place"


def admits(simulation: Mapping[str, Any], place: str, kind: Mapping[str, Any]) -> bool:
    """Whether it goes with the hero into a place: a small one anywhere; a large one along the roads and in the open,
    and underground unless it lives on plants, never into a settlement or under a roof."""
    if not food.is_large(kind) or is_wayside(place):
        return True
    if land.settlement(simulation, place):
        return False
    return food.diet_of(kind) != food.PLANTS if land.underground(simulation, place) else not land.roofed(simulation, place)


def _outside(simulation: Mapping[str, Any], here: str, last: str, kind: Mapping[str, Any]) -> str:
    """Where it waits while the hero is in a place it can't enter: a settlement's own place, else where it was last, or
    the nearest place it can be when the hero has come far since."""
    from app.apps.rpg.rules.economy.staples import settlements
    from app.apps.rpg.rules.nature.driven import roads_away

    town = land.settlement(simulation, here)
    if town:
        return settlements(_d(_sections.world_model_of(simulation))).get(town, here)
    if last and (last == here or last in roads_away(simulation, here)):
        return last
    return _nearest(simulation, here, kind) or last or here


def _nearest(simulation: Mapping[str, Any], place: str, kind: Mapping[str, Any], but: Collection[str] = ()) -> str:
    """The nearest place by road that it can be at, "" for none."""
    from app.apps.rpg.rules.nature.driven import roads_away

    near = {one: roads for one, roads in roads_away(simulation, place).items()
            if one not in but and admits(simulation, one, kind)}
    return min(near, key=lambda one: (near[one], one)) if near else ""


def _near(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether the hero is about where it is: it waits while they are inside, or both are at one place or town."""
    here, place = _here(simulation), _s(row.get("place_id"))
    if row.get("place") == WITH or (row.get("place") == WAITING and not int(row.get("apart") or 0)) or here == place:
        return True
    town = land.settlement(simulation, here)
    return bool(town) and town == land.settlement(simulation, place)


def at_hand(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero can see to it now."""
    row = animal(simulation)
    return bool(row) and row.get("state") != AWAY and _near(simulation, row)


def comes_along(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """Where it is once the turn's moves are made, a step at the end of the world's tick: beside the hero wherever it
    can go, waiting outside where it can't, and with them again as soon as they are out. One that a line left at its
    stop (``apart``) waits there until they come back; one told to stay, until it is told to come."""
    row = animal(simulation)
    if not row or row.get("state") == AWAY:
        return [], []
    here, kind, place = _here(simulation), definition(simulation, row), _s(row.get("place_id"))
    comes, how, apart = admits(simulation, here, kind), row.get("place"), int(row.get("apart") or 0)
    if how == WITH and comes:
        return ([AnimalChanged(animal_id=row["id"], place_id=here)] if here and here != place else []), []
    if how == WITH:
        waits = _outside(simulation, here, place, kind)
        where = "at the edge of town" if land.settlement(simulation, here) else "outside"
        return ([AnimalChanged(animal_id=row["id"], place=WAITING, place_id=waits, apart=0)],
                [sentence(simulation, row, f"waits for you {where}.")])
    if how == WAITING and comes and (not apart or here == place):
        return ([AnimalChanged(animal_id=row["id"], place=WITH, place_id=here, apart=0)],
                [sentence(simulation, row, "joins you again.")])
    minute = _minute(simulation)
    taken = {_s(gone.get("place_id")) for event in events_of(simulation) for gone in taken_at(event, minute)}
    # one that waits for the hero has come after them, from the edge of one town to the edge of the next
    stands = _outside(simulation, here, place, kind) if how == WAITING and not apart and here else place
    if stands in taken and here != stands:  # it goes to the nearest place that isn't, and is found there
        stands = _nearest(simulation, stands, kind, taken) or stands
    if stands != place:
        town = land.settlement(simulation, here)
        moved_on = how == WAITING and not apart and town and land.settlement(simulation, place) not in {"", town}
        return ([AnimalChanged(animal_id=row["id"], place_id=stands)],
                [sentence(simulation, row, "waits for you at the edge of town.")] if moved_on else [])
    if apart and how == WAITING and _near(simulation, row):
        return ([AnimalChanged(animal_id=row["id"], apart=0)],
                [sentence(simulation, row, "is where you left it, waiting for you.")])
    return [], []


def left_at_stop(simulation: Mapping[str, Any], stop: str) -> tuple[list[StateChange], list[str]]:
    """The hero goes aboard a scheduled line: a small one comes, at no fare; a large one stays at the stop."""
    row = animal(simulation)
    if not row or row.get("state") == AWAY or row.get("place") == STAYING or not food.is_large(
            definition(simulation, row)) or not _near(simulation, row):
        return [], []
    where = stop if row.get("place") == WITH else _s(row.get("place_id")) or stop
    return ([AnimalChanged(animal_id=row["id"], place=WAITING, place_id=where, apart=1)],
            [sentence(simulation, row, f"can't come aboard, and waits at {place_name(simulation, where)}.")])


def _minute(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation)


# -- its day (5.3) --------------------------------------------------------------------------------------------------------
def day(simulation: Mapping[str, Any], day: int, *, hero_at: str | None = None
        ) -> tuple[list[StateChange], list[str]]:
    """The night between two days (``day`` begins): the end of an attempt's week, and of the hero's animal its food, its
    mending and its trust. ``hero_at`` "": the hero is on the road."""
    from app.apps.rpg.rules.nature.winning import day_over

    changes, lines = day_over(simulation, day)
    row = animal(simulation)
    if not row:
        return changes, lines
    if row.get("state") == AWAY:
        if day < int(row.get("away_until") or 0):
            return changes, lines
        return _trusting(simulation, row, max(0, int(row.get("trust") or 0) - BACK_HURT), {
            "state": "well", "place": WITH, "place_id": _here(simulation) or row.get("place_id"), "apart": 0,
            "fed_day": day - 1, "hp": max(1, int(row.get("max_hp") or 1) // 2)}, changes,
            [*lines, sentence(simulation, row, "comes back to you, hurt.")])
    ended, trust, near = day - 1, int(row.get("trust") or 0), _near(simulation, row)
    now: dict[str, Any] = {}
    if int(row.get("fed_day") or 0) < ended:
        fed, eaten, over = _fed(simulation, row, near, day, on_road=hero_at == "")
        changes += food.used(eaten)
        now["fed_over"] = over
        trust += FED if fed else -UNFED
        if fed:
            now["fed_day"] = ended
        if near:
            lines += [sentence(simulation, row, f"eats {food.named(eaten)}." if eaten else "goes hungry.")
                      ] if eaten or not fed else []
    if int(row.get("hp") or 0) < int(row.get("max_hp") or 0):
        now["hp"] = min(int(row["max_hp"]), int(row.get("hp") or 0) + _tenth(row))
    apart = 0 if near else int(row.get("apart") or 0) + 1
    if apart != int(row.get("apart") or 0) and not (near and row.get("place") == WAITING):
        now["apart"] = apart
    # one left at a stop is ``apart`` from that hour, before its first night
    if apart > APART_MOST + (row.get("place") == WAITING):
        trust -= LEFT
    return _trusting(simulation, row, max(0, min(100, trust)), now, changes, lines)


def _tenth(row: Mapping[str, Any]) -> int:
    return max(1, int(row.get("max_hp") or 1) // 10)


def _fed(simulation: Mapping[str, Any], row: Mapping[str, Any], near: bool, day: int, *, on_road: bool
         ) -> tuple[bool, list[food.Whole], int]:
    """Whether the day that ended fed it, what it took of the pack, and what is over for the next: from the pack where
    the hero is about, else what it finds."""
    kind = definition(simulation, row)
    whole, over = food.day_kcal(kind), int(row.get("fed_over") or 0)
    if over >= whole:
        return True, [], over - whole
    if near and (taken := food.meal(food.in_pack(simulation, kind), whole - over)):
        return True, taken, min(whole, over + sum(one.kcal for one in taken) - whole)
    with_hero = row.get("place") == WITH
    found = food.finds_its_own(simulation, row, kind, _here(simulation) if with_hero else _s(row.get("place_id")),
                               day * DAY - 1, on_road=on_road and with_hero)
    return found, [], over


def _trusting(simulation: Mapping[str, Any], row: Mapping[str, Any], trust: int, now: Mapping[str, Any],
              changes: list[StateChange], lines: list[str]) -> tuple[list[StateChange], list[str]]:
    """What became of it as one change; with no trust left it goes, and may be met again in its grounds."""
    if trust <= 0:
        return ([*changes, AnimalLeft(animal_id=row["id"], reason="trust")],
                [*lines, sentence(simulation, row, "has no trust left in you. It is gone, back to its own country.")])
    if trust != int(row.get("trust") or 0):
        now = {**now, "trust": trust}
    return ([*changes, AnimalChanged(animal_id=row["id"], **now)] if now else changes), lines


# -- what it is told ------------------------------------------------------------------------------------------------------
VERBS = ("stay", "come", "guard", "let_be", "care", "let_go", "name")


def act(simulation: Mapping[str, Any], verb: str, *, name: str = "", minute: int = 0) -> Done:
    """What the hero does with their animal, or tells it."""
    row = animal(simulation)
    if not row:
        return _no("You have no animal of your own.")
    if verb == "let_go":
        return Done([AnimalLeft(animal_id=row["id"], reason="let_go")],
                    [f"You let {called(simulation, row)} go. It is its own again."], minutes=ORDER_MINUTES)
    if verb == "name":
        return _name(simulation, row, name)
    if row.get("state") == AWAY:
        return _no(sentence(simulation, row, "was hurt and has gone off to lick its wounds. It will be back."))
    if not _near(simulation, row):
        return _no(sentence(simulation, row, f"isn't here: you left it at {place_name(simulation, _s(row.get('place_id')))}."))
    if verb == "care":
        return _care(simulation, row, minute // DAY)
    if verb in ("guard", "let_be"):
        return Done([AnimalChanged(animal_id=row["id"], guards=verb == "guard")],
                    [sentence(simulation, row, "stands guard before you now." if verb == "guard" else "is at ease.")],
                    minutes=ORDER_MINUTES)
    if verb == "stay":
        return _stay(simulation, row)
    if verb == "come":
        comes = admits(simulation, _here(simulation), definition(simulation, row))
        if row.get("place") == WITH:
            return _no(sentence(simulation, row, "is at your side already."))
        return Done([AnimalChanged(animal_id=row["id"], place=WITH if comes else WAITING, apart=0,
                                   place_id=_here(simulation) if comes else None)],
                    [sentence(simulation, row, "comes to your side." if comes else
                               "can't come in here, and will join you when you are out.")], minutes=ORDER_MINUTES)
    return _no("Do you tell it to stay, to come or to guard, see to it, name it, or let it go?")


def _stay(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> Done:
    here = _here(simulation) if row.get("place") == WITH else _s(row.get("place_id"))
    if row.get("place") == STAYING:
        return _no(sentence(simulation, row, "is staying here already."))
    if is_wayside(here):
        return _no(f"You can't leave {called(simulation, row)} on the open road: tell it to stay at a place you can find "
                   "again.")
    return Done([AnimalChanged(animal_id=row["id"], place=STAYING, place_id=here, apart=0)],
                [sentence(simulation, row, f"stays at {place_name(simulation, here)}, living on what it finds, until you "
                                            "call it.")], minutes=ORDER_MINUTES)


def _name(simulation: Mapping[str, Any], row: Mapping[str, Any], name: str) -> Done:
    name = " ".join(name.split()).strip("\"'“”‘’.")[:NAME_MOST].strip()
    if not name:
        return _no(f"What do you call {called(simulation, row)}?")
    return Done([AnimalChanged(animal_id=row["id"], name=name)], [f"You name {called(simulation, row)} {name}."])


def _care(simulation: Mapping[str, Any], row: Mapping[str, Any], today: int) -> Done:
    """Half an hour with it, once a day: trust, a tenth of its health, and a tenth more with a dressing where it needs one."""
    from app.apps.rpg.rules.health.supplies import BANDAGE
    from app.apps.rpg.rules.health.treat import _spent, carried

    if int(row.get("cared_day") or 0) >= today:
        return _no(f"You have seen to {called(simulation, row)} today already.")
    most, health = int(row.get("max_hp") or 1), int(row.get("hp") or 0)
    mended = min(most, health + _tenth(row))
    dressing = carried(simulation, BANDAGE)[:1] if mended < most else []
    mended = min(most, mended + _tenth(row)) if dressing else mended
    lines = [f"You spend half an hour with {called(simulation, row)}."]
    if mended > health:
        lines.append(f"{'You dress its wounds, and it' if dressing else 'It'} has {mended} of {most} health.")
    trust = min(100, int(row.get("trust") or 0) + CARED)
    return Done([*map(_spent, dressing), AnimalChanged(animal_id=row["id"], trust=trust, cared_day=today, hp=mended)],
                lines, minutes=CARE_MINUTES)


__all__ = ["AWAY", "AWAY_DAYS", "CARE_MINUTES", "Done", "FIGHTS", "KEEPS_WATCH", "TRACKS", "VERBS", "act", "admits", "animal",
           "at_hand", "at_side", "called", "comes_along", "day", "definition", "fights", "first_row", "hungry", "hurt",
           "keeps_watch", "left_at_stop", "manner", "place_name", "sentence", "tracks"]

"""Wards (docs/rpg/design/powers.md, section 10): what a source of power keeps shut, watched or written out of sight. The
world gives each place its own (``wards`` on its row): a source, a strength one act opens by tier as it does a lock, and
one job.

- **Bars** a way in: nobody goes in by the road it is on while it holds, but one who carries its key or belongs there.
- **Sees** every offence and every use of a power in its place, and tells its owner at once (``rules/powers/noticed.py``
  for a power, ``reports`` for an offence).
- **Holds** a record, a fact of the place: it is known for good once the ward has given way, or from whoever else knows
  it, or a copy.

One that gave way is open until its owner's day next turns, or eight hours where no person owns it. The ward of a camp
is no place's own: the hero lays it (``rules/powers/workings.py``), and it is gone at dawn. Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ActCommitted, FactSet, StateChange, TrailChanged, WardOpened
from app.apps.rpg.rules.powers import contract, trail
from app.apps.rpg.rules.routines import clock, hero_location

BARS, SEES, HOLDS = JOBS = ("bars", "sees", "holds")
WEAKEST, STRONGEST = 10, 22
OPEN_MINUTES = 8 * 60  # one no person owns, once it gave way
RECORD = "record:"  # what a ward holds as something to ask about, before the ward's id
READ_MINUTES = 10


@dataclass(frozen=True)
class Ward:
    ward_id: str
    place_id: str
    source: str
    strength: int
    job: str
    name: str = "the ward"
    owner: str = ""  # a person or a group; "" for nobody's
    road_from: str = ""  # the place whose road it bars; "" for every way in
    fact: str = ""  # what it holds
    text: str = ""
    person: str = ""  # who else knows what it holds
    copy: str = ""  # the thing it is also written in
    key: str = ""  # the thing whose bearer passes it


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _ward(world: Mapping[str, Any], place_id: str, row: Mapping[str, Any]) -> Ward:
    held, also = _d(row.get("holds")), _d(row.get("also"))
    return Ward(ward_id=_s(row.get("id")), place_id=place_id, source=_s(row.get("source")),
                strength=contract.number(row.get("strength")) or WEAKEST, job=_s(row.get("job")),
                name=_s(row.get("name")) or "the ward", owner=_s(row.get("owner")) or trail.owner_of(world, place_id),
                road_from=_s(row.get("from")), fact=_s(held.get("fact")), text=_s(held.get("text")),
                person=_s(also.get("person")), copy=_s(also.get("copy")), key=_s(also.get("key")))


def at(simulation: Mapping[str, Any], place_id: str) -> list[Ward]:
    """The wards of one place, those that gave way among them."""
    world = _world(simulation)
    return [_ward(world, place_id, row) for row in map(_d, _l(_d(_d(world.get("locations")).get(place_id)).get("wards")))
            if _s(row.get("id")) and _s(row.get("job")) in JOBS]


def _all(simulation: Mapping[str, Any]) -> list[Ward]:
    return [ward for place_id in _d(_world(simulation).get("locations")) for ward in at(simulation, place_id)]


def find(simulation: Mapping[str, Any], ward_id: str) -> Ward | None:
    return next((ward for ward in _all(simulation) if ward_id and ward.ward_id == ward_id), None)


def _kept(simulation: Mapping[str, Any], ward: Ward) -> dict[str, Any]:
    return _d(_d(_d(_sections.powers_of(simulation)).get("wards")).get(ward.ward_id))


def known(simulation: Mapping[str, Any], ward: Ward) -> bool:
    """Whether the hero knows what it holds, from it or by another way."""
    from app.apps.rpg.rules.consequences import world_facts

    return bool(ward.fact) and world_facts(simulation).get(ward.fact, {}).get("known") is True


def is_open(simulation: Mapping[str, Any], ward: Ward, minute: int | None = None) -> bool:
    """Whether it does its job no longer: it gave way and hasn't closed again by ``minute`` (now by default), or what it
    held is known."""
    if ward.job == HOLDS:
        return known(simulation, ward)
    until = _kept(simulation, ward).get("until")
    return isinstance(until, int) and until > (clock(simulation) if minute is None else minute)


def told_of_failure(simulation: Mapping[str, Any], ward: Ward) -> bool:
    """Whether its owner has already been told of a working that failed on it."""
    return isinstance(_kept(simulation, ward).get("told"), int)


def _is_person(simulation: Mapping[str, Any], owner: str) -> bool:
    return bool(owner) and owner in _d(_world(simulation).get("npcs"))


def until(simulation: Mapping[str, Any], ward: Ward) -> int:
    """How long it stays open if it gives way now."""
    from app.apps.rpg.rules.crime.notice import next_step_minute

    now = clock(simulation)
    return next_step_minute(simulation, ward.owner, now) if _is_person(simulation, ward.owner) else now + OPEN_MINUTES


def given_way(simulation: Mapping[str, Any], ward: Ward, by: str) -> tuple[list[StateChange], str]:
    """A ward that gives way to a power now: open for its while, or what it held known."""
    if ward.job == HOLDS:
        return [FactSet(fact_id=ward.fact, value=True, source=ward.ward_id, known=True, told=ward.text)], (
            f"{_upper(ward.name)} gives way to {by}, and what it held is yours to read: {ward.text}")
    return [WardOpened(ward_id=ward.ward_id, place_id=ward.place_id, until=until(simulation, ward))], (
        f"{_upper(ward.name)} gives way to {by}" + (", and sees nothing for a while." if ward.job == SEES
                                                   else ", and the way in is open for a while."))


def _upper(text: str) -> str:
    return f"{text[:1].upper()}{text[1:]}"


# -- barring a way in -------------------------------------------------------------------------------------------------------

def _passes(simulation: Mapping[str, Any], ward: Ward, minute: int | None) -> bool:
    from app.apps.rpg.rules.crime import places
    from app.apps.rpg.rules.interactions.items import inventory_items
    from app.apps.rpg.rules.powers.things import is_it

    return bool(is_open(simulation, ward, minute) or places.key_for(simulation, ward.ward_id)
                or ward.key and any(is_it(_d(item), ward.key) for item in inventory_items(simulation))
                or places.let_in(simulation, ward.place_id) in {"household", "member"})


def bar(simulation: Mapping[str, Any], place_id: str, came_from: str = "", minute: int | None = None) -> Ward | None:
    """The ward that keeps the hero out of a place on the road from another at ``minute``, if one does; with no road
    named, only one that bars every way in."""
    if place_id == came_from:
        return None
    return next((ward for ward in at(simulation, place_id) if ward.job == BARS and ward.road_from in {"", came_from}
                 and not _passes(simulation, ward, minute)), None)


def bar_line(simulation: Mapping[str, Any], ward: Ward) -> str:
    """What the hero is told of a way in that a ward bars."""
    place = _s(_d(_d(_world(simulation).get("locations")).get(ward.place_id)).get("name")) or "it"
    return f"{_upper(ward.name)} bars the way into {place}: it has to give way first, or you need its key."


# -- working against one ----------------------------------------------------------------------------------------------------

def _near(simulation: Mapping[str, Any], place_id: str) -> list[str]:
    roads = [{_s(_d(road).get("from")), _s(_d(road).get("to"))} for road in _l(_world(simulation).get("routes"))]
    return sorted({place for road in roads if place_id in road for place in road if place and place != place_id})


def in_reach(simulation: Mapping[str, Any]) -> list[Ward]:
    """Every ward that holds and could be worked against from here: those of this place, and those that bar the road from
    here into the next one."""
    here = hero_location(simulation)
    ours = [ward for ward in at(simulation, here) if ward.job != BARS]
    ways = [ward for place in _near(simulation, here) for ward in at(simulation, place)
            if ward.job == BARS and ward.road_from in {"", here}]
    return [ward for ward in (*ours, *ways) if not is_open(simulation, ward)]


def called(simulation: Mapping[str, Any], ward: Ward) -> str:
    place = _s(_d(_d(_world(simulation).get("locations")).get(ward.place_id)).get("name"))
    return f"{ward.name} ({place})" if place else ward.name


def one_for(simulation: Mapping[str, Any], target: str, power: contract.Power) -> tuple[Ward | None, str]:
    """The ward a power that opens wards is for: the one named, by itself or its place, else the only one here it can
    answer; or why not."""
    near = in_reach(simulation)
    mine = [ward for ward in near if ward.source in power.unwards]
    if target:
        named = [ward for ward in near if target in {ward.ward_id, ward.place_id}]
        if not named:
            there = next((ward for ward in _all(simulation) if ward.ward_id == target), None)
            return None, ("It has already given way." if there and is_open(simulation, there)
                          else "There is no ward like that here.")
        mine = [ward for ward in named if ward.source in power.unwards]
        if not mine:
            return None, f"{power.name} is no answer to {named[0].name}: that was made by another power."
    if len(mine) == 1:
        return mine[0], ""
    if not mine:
        return None, ("There is no ward here that it answers." if near else "There is no ward here.")
    return None, "Which ward do you mean? " + ", ".join(called(simulation, ward) for ward in mine) + "."


def near(simulation: Mapping[str, Any], target: str) -> bool:
    """Whether a target names a ward that could be worked against from here, by itself or its place."""
    return any(target in {ward.ward_id, ward.place_id} for ward in in_reach(simulation))


def who_is_there(simulation: Mapping[str, Any], ward: Ward) -> Any:
    """Those who could notice a power worked against a ward now: whoever is here, its owner as its victim if they are."""
    from app.apps.rpg.rules.crime import notice
    from app.apps.rpg.rules.routines import present_now

    return notice.present(simulation, ward.owner if ward.owner in present_now(simulation)[1] else "")


def act_against(simulation: Mapping[str, Any], ward: Ward, power: contract.Power, *, band: str, changes: list[StateChange],
                lines: list[str], turn_key: str, rolls: tuple[dict[str, Any], ...] = (), who: Any = None, doer: str = "") -> Any:
    """The ``break_in`` a power worked against a ward is, whether it gave or not, with what those there make of it (the
    crime rules' ``Stolen``): one done in the open they all see, a quiet one as at a success, one that failed as a
    failure. ``who``: those there to notice, now by default."""
    from app.apps.rpg.rules.crime import law
    from app.apps.rpg.rules.crime import steal as S
    from app.apps.rpg.rules.powers import risk

    noticed = "failure" if band == "failure" or risk.seen_by_all(simulation, power) else "success"
    return S._committed(simulation, who or who_is_there(simulation, ward), kind="break_in", act_id=S.act_id_for(turn_key, 0),
                        law_id=law.law_at(simulation, ward.place_id), place_id=ward.place_id, victim_id=ward.owner, taken=[], value=0,
                        band=band, noticed=noticed, turn_key=turn_key, changes=changes, lines=lines, rolls=rolls, doer=doer)


def told_owner(simulation: Mapping[str, Any], ward: Ward, so_far: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The owner told by the ward itself of what failed on it: the watch has the act where there is a law. A ward sees
    who works against it, whatever they wear."""
    from app.apps.rpg.rules.intrigue import tie

    act = next((change for change in so_far if isinstance(change, ActCommitted)), None)
    told = (tie.at_once(simulation, act.model_dump(), how="named", pending=so_far) if act is not None and act.law_id
            else owner_learns(simulation, "player", ward.owner))
    return told, [f"{_upper(ward.name)} felt it, and {trail.owner_name(simulation, ward.owner)} knows whose work it was."] if told else []


# -- seeing -----------------------------------------------------------------------------------------------------------------

def seers(simulation: Mapping[str, Any], place_id: str, *, of: str = "") -> list[Ward]:
    """The wards that see what is done in a place now, but those that belong to ``of``, who does it."""
    return [ward for ward in at(simulation, place_id) if ward.job == SEES and ward.owner and ward.owner != of
            and not is_open(simulation, ward)]


def owner_learns(simulation: Mapping[str, Any], user_id: str, owner: str, so_far: Sequence[StateChange] = ()) -> list[StateChange]:
    """An owner who knows now who was at work in their places; nothing for one who knew. ``so_far``: this turn's changes, a
    trail left in it among them."""
    turn = [change for change in so_far if isinstance(change, TrailChanged) and (change.user_id, change.owner_id) == (user_id, owner)]
    if not owner or owner == user_id or trail.knows(simulation, owner, user_id) is not None \
            or any(change.learned_at is not None for change in turn):
        return []
    return [TrailChanged(user_id=user_id, owner_id=owner, learned_at=clock(simulation),
                         entries=turn[-1].entries if turn else trail.entries(simulation, user_id, owner))]


def saw_powers(simulation: Mapping[str, Any], uses: Iterable[trail.Use], so_far: Sequence[StateChange] = ()) -> tuple[list[StateChange], list[str]]:
    """What the wards that see make of a turn's powers, where each was used and where it did its work: each one's owner
    knows who it was."""
    changes: list[StateChange] = []
    lines: list[str] = []
    told: set[tuple[str, str]] = set()
    for use in uses:
        for place in dict.fromkeys((use.place, hero_location(simulation))):
            for ward in seers(simulation, place, of=use.user_id):
                if (use.user_id, ward.owner) in told:
                    continue
                told.add((use.user_id, ward.owner))
                learned = owner_learns(simulation, use.user_id, ward.owner, so_far)
                changes += learned
                if learned:
                    lines.append(f"{_upper(ward.name)} saw it, and {trail.owner_name(simulation, ward.owner)} knows.")
    return changes, lines


def reports(simulation: Mapping[str, Any], acts: Sequence[ActCommitted]) -> tuple[list[StateChange], list[str]]:
    """The offences a turn left in places with a ward that sees, told of on the spot, from the campaign after them: the
    watch has each, known and with its doer, where there is a law; else the ward's owner knows, and nothing follows."""
    from app.apps.rpg.rules.intrigue import tie

    changes: list[StateChange] = []
    lines: list[str] = []
    for act in acts:
        doer = act.doer or "player"
        ward = next(iter(seers(simulation, act.place_id, of=doer)), None)
        if ward is None:
            continue
        told = (tie.at_once(simulation, act.model_dump(), how="named", pending=changes) if act.law_id
                else owner_learns(simulation, doer, ward.owner))
        changes += told
        if told:
            lines.append(f"{_upper(ward.name)} saw it, and {'the watch' if act.law_id else trail.owner_name(simulation, ward.owner)} "
                         "knows at once.")
    return changes, lines


# -- what one holds, by another way -----------------------------------------------------------------------------------------

def topics(simulation: Mapping[str, Any], speaker_id: str) -> list[tuple[str, str]]:
    """The records somebody could tell the hero of, of wards in places the hero has been to or stands in."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    entries = known_entries(simulation)
    been = {hero_location(simulation), *(place for place, how in entries.items() if how == "visited")}
    return [(RECORD + ward.ward_id, f"what {ward.name} keeps from being read") for ward in _all(simulation)
            if ward.job == HOLDS and ward.person == speaker_id and ward.place_id in been and not known(simulation, ward)]


def told_by(simulation: Mapping[str, Any], speaker_id: str, asked: Iterable[str]) -> tuple[list[dict[str, Any]], list[StateChange]]:
    """What somebody asked of a record tells of it: all of it, when it is theirs to know."""
    offered = dict(topics(simulation, speaker_id))
    held = [ward for topic in asked if topic in offered and (ward := find(simulation, topic.removeprefix(RECORD)))]
    return ([{"record": ward.name, "you_know_and_tell": ward.text} for ward in held],
            [FactSet(fact_id=ward.fact, value=True, source=speaker_id, known=True, told=ward.text) for ward in held])


def written_in(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> list[Ward]:
    """The records a carried thing is a copy of, of those the hero doesn't know."""
    from app.apps.rpg.rules.powers.things import is_it

    return [ward for ward in _all(simulation) if ward.job == HOLDS and ward.copy and is_it(item, ward.copy)
            and not known(simulation, ward)]


def read(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    held = written_in(simulation, item)
    return ([FactSet(fact_id=ward.fact, value=True, source=_s(item.get("item_id")) or _s(item.get("id")), known=True, told=ward.text)
             for ward in held], [f"You read the {_s(item.get('name'))}: {ward.text}" for ward in held])


# -- a camp's -----------------------------------------------------------------------------------------------------------------

def camp_warded(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether a camp made in a place tonight has the hero's ward around it."""
    until_dawn = _d(_d(_sections.powers_of(simulation)).get("camps")).get(place_id)
    return isinstance(until_dawn, int) and until_dawn > clock(simulation)


__all__ = ["BARS", "HOLDS", "JOBS", "OPEN_MINUTES", "READ_MINUTES", "RECORD", "SEES", "STRONGEST", "WEAKEST", "Ward", "act_against", "at", "bar", "bar_line",
           "called", "camp_warded", "find", "given_way", "in_reach", "is_open", "known", "near", "one_for", "owner_learns", "read", "reports",
           "saw_powers", "seers", "told_by", "told_of_failure", "told_owner", "topics", "until", "who_is_there",
           "written_in"]

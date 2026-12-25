"""Doors a coat opens (stealth-and-intrigue.md, section 4, "What dress lets you do"): whether the dress worn counts at
a place the hero may not be in, and what those who keep it make of it when the hero stands before them.

``counts`` writes and rolls nothing, so a journey can ask it twice. ``at_the_door`` is asked once, on the last road,
before the arrival is worked out: everybody who keeps the place and is awake there then looks. Pure."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.places_book import RUINED
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules import whose_place
from app.apps.rpg.rules.intrigue import guise as G
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.claims import takes_it_so, vouched
from app.apps.rpg.rules.intrigue.looks import written
from app.apps.rpg.foundation.state.place_condition import condition_of
from app.apps.rpg.foundation.state.reads import place_row as _place

AT_HOME = (8, 18)  # when a trade calls at a home, which keeps no hours
SAID = ("open", "sneak")  # the player's own way in: nobody is asked to be fooled


@dataclass(frozen=True)
class Door:
    """What came of it: ``opened`` (all who keep it were fooled) or turned away, with the looks' changes and words;
    ``empty``: nobody was there to fool."""

    opened: bool
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    empty: bool = False


def fits(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether the dress worn is one this door knows, at whatever hour: its group's, or a trade that calls there."""
    passes = G.passes_for(simulation)
    if not passes:
        return False
    world = L.world_of(simulation)
    kind = whose_place.access(world, place_id)
    if kind == "restricted" and whose_place.group_of_place(world, place_id) in passes:
        return True
    return kind != "public" and bool({_s(one) for one in _l(_place(world, place_id).get("callers"))} & set(passes))


def counts(simulation: Mapping[str, Any], place_id: str, *, minute: int | None = None) -> bool:
    """Whether the dress worn may pass at ``place_id``'s door at ``minute`` (now by default), where nothing else lets
    the hero in: a group's own door at any hour, a trade's in the place's hours or between eight and six at a home.
    A claim to belong there that one of its keepers believed passes too, in any dress or none (section 6)."""
    at = L.now(simulation) if minute is None else minute
    world = L.world_of(simulation)
    if P.let_in(simulation, place_id) or condition_of(simulation, place_id) == RUINED:  # a ruin has no door
        return False
    if vouched(simulation, place_id, minute=at):
        return True
    if not fits(simulation, place_id):
        return False
    kind = whose_place.access(world, place_id)
    if kind == "restricted" and whose_place.group_of_place(world, place_id) in G.passes_for(simulation):
        return True
    if kind == "shop":
        return P.open_at(world, place_id, at, days=P.days_now(simulation))
    if _l(_place(world, place_id).get("hours")):
        hour = (int(at) % L.MINUTES_PER_DAY) / 60
        return any(P.covers_hour(span, hour) for span in P.hours(world, place_id, days=P.days_now(simulation)))
    return AT_HOME[0] * 60 <= int(at) % L.MINUTES_PER_DAY < AT_HOME[1] * 60


def _asked(simulation: Mapping[str, Any], place_id: str, minute: int) -> bool:
    """Whether the hero would be let in only by their dress then: not where anybody may go, or they may anyway."""
    world = L.world_of(simulation)
    kind = whose_place.access(world, place_id)
    if kind == "public" or (kind == "shop" and P.open_at(world, place_id, minute, days=P.days_now(simulation))):
        return False
    return counts(simulation, place_id, minute=minute)


def keepers(simulation: Mapping[str, Any], place_id: str) -> set[str]:
    """Who keeps the place: its household, those who work there, and its group's people and guards."""
    world = L.world_of(simulation)
    found = {*whose_place.household(world, place_id), *whose_place.workers(world, place_id)}
    group = whose_place.group_of_place(world, place_id)
    if group:
        found |= {npc for npc, row in _d(world.get("npcs")).items() if _s(_d(row).get("group_id")) == group
                  or L.law_of_guard(world, npc) == f"{L.FACTION}{group}"}
    return found


def awake_keepers(simulation: Mapping[str, Any], place_id: str, minute: int, *, since: int | None = None) -> list[str]:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.notice import asleep

    world, party, keep = L.world_of(simulation), set(routines.with_hero(simulation)), keepers(simulation, place_id)
    there = routines.present_at(simulation, place_id, minute, since=since)
    return [npc for npc in there if npc in keep and npc not in party and not asleep(world, npc, minute)]


def at_the_door(simulation: Mapping[str, Any], place_id: str, *, entering: str = "", minute: int,
                since: int | None = None) -> Door | None:
    """What the dress worn does at the door of ``place_id`` at ``minute``; None where nobody is asked: the hero may be
    there, says how they go in, or wears nothing the door knows."""
    from app.apps.rpg.rules.crime.notice import named
    from app.apps.rpg.rules.crime.trespass import entry

    if entering in SAID or not _asked(simulation, place_id, minute):
        return None
    awake = awake_keepers(simulation, place_id, minute, since=since)
    world = L.world_of(simulation)
    name = _s(_place(world, place_id).get("name")) or "the place"
    if not awake:
        stops = entry(simulation, place_id, arrives=minute, dressed=False)
        return Door(False, lines=[f"Nobody is there to open {name} to you.", *(stops.lines if stops else [])], empty=True)
    believer = vouched(simulation, place_id, minute=minute)
    found = [takes_it_so(simulation, npc, believer) for npc in awake]
    changes = [change for one in found for change in written(simulation, one, told=not one.quiet)]
    through = [one for one in found if not one.fooled]
    if not through:
        words = S.words(simulation, S.worn(simulation)).removeprefix("a stranger ")
        return Door(True, changes, [f"{named(world, awake)} let{'' if len(awake) > 1 else 's'} you into {name}, "
                                    f"{words if S.worn(simulation) else 'taking it that you belong there'}."])
    lines = []
    for one in through:
        who = named(world, [one.npc_id])
        if one.seen == B.WARY:
            lines.append(f"Something about you doesn't sit right with {who}: \"I don't know you. You're not coming in.\"")
        elif one.quiet:
            lines.append(f"{who} knows you, and says it quietly: \"Not in here. Go, before somebody sees.\"")
        elif not S.worn(simulation):
            lines.append(f"{who} knows you, and knows you don't belong there. You aren't let into {name}.")
        else:
            lines.append(f"{who} knows you under it, and says so. You aren't let into {name}.")
    return Door(False, changes, lines)


def turned_back_to(simulation: Mapping[str, Any], way: Iterable[str]) -> str:
    """Where a hero turned away ends, of the places on their ``way`` (where they set out first): the last one they may
    be in, or where a visit of theirs is open; else where they set out."""
    from app.apps.rpg.rules.crime.trespass import visit

    path = list(way)
    open_visit = _s(visit(simulation).get("place_id"))
    return next((place for place in reversed(path[1:]) if P.may_be_in(simulation, place) or place == open_visit),
                path[0] if path else "")


def map_line(simulation: Mapping[str, Any], place_id: str) -> str:
    """What the map says beside its refusal, which has no way to say how one goes in: the coat is said in words."""
    passes = G.passes_for(simulation)
    if not passes or not fits(simulation, place_id):
        return ""
    return f"Say so if you mean to go in dressed as {G.passing_words(simulation, passes[0])}."


__all__ = ["Door", "at_the_door", "awake_keepers", "counts", "fits", "keepers", "map_line", "turned_back_to"]

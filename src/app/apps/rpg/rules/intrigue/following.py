"""Following somebody (docs/rpg/design/stealth-and-intrigue.md, section 11). Pure.

One leg of one person's own day: the hero waits until they set out, if that is within three hours, and goes where they
go. One ``sneak`` check decides whether they notice. The road, the door and the arrival are a journey's own, and
hiding there is section 10's (session/turn/hidden.py puts the leg together).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state.changes import RegardChanged, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.intrigue import hiding

PREFIX = "follow:"
DIFFICULTY = 13
CROWDED = -2
CAREFUL = 2  # more, after somebody of caution 4 or more
WITHIN = 3 * 60  # they set out by then, or there is nobody to follow
FOLLOWED_TRUST = -3
SEEN_AFTER = 10  # the minutes it takes to be noticed


@dataclass(frozen=True)
class Leg:
    """A leg tried: where they go and in how many minutes, and how well the hero kept out of sight. ``refused``: there
    is nobody going anywhere; ``seen``: they noticed, and the hero stays."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    place_id: str = ""
    wait: int = 0
    band: str = ""
    refused: bool = False
    seen: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def name_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    return N.named(L.world_of(simulation), [npc_id])


def place_name(simulation: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(L.world_of(simulation).get("locations")).get(place_id)).get("name")) or "a house"


def sets_out(simulation: Mapping[str, Any], npc_id: str) -> tuple[str, int] | None:
    """Where their day takes them next and in how many minutes, if within three hours; a home with no place of its own
    is "". None: they stay where they are."""
    from app.apps.rpg.rules import routines

    now, here = L.now(simulation), routines.hero_location(simulation)
    places = _d(L.world_of(simulation).get("locations"))
    at = now
    while (at := N.next_step_minute(simulation, npc_id, at)) - now <= WITHIN:
        place = routines.whereabouts(simulation, at, since=now).get(npc_id)
        if place is not None and place.location_id != here:
            return (place.location_id if place.location_id in places else ""), at - now
    return None


def difficulty(simulation: Mapping[str, Any], npc_id: str) -> int:
    """How hard they are to follow. The night is the check's own term (``rolls.cover_terms``)."""
    from app.apps.rpg.rules.crime.steal import crowd
    from app.apps.rpg.rules.routines import with_hero
    from app.apps.rpg.rules.undertakings.bent import character_of

    careful = character_of(simulation, npc_id).trait("caution") >= 4
    return (DIFFICULTY + (CROWDED if crowd(simulation) else 0) + min(hiding.PARTY_MOST, len(with_hero(simulation)))
            + (CAREFUL if careful else 0))


def _noticed(simulation: Mapping[str, Any], npc_id: str) -> list[StateChange]:
    from app.apps.rpg.rules.undertakings.doubts import raised_by
    from app.apps.rpg.rules.undertakings.steps import live

    today = L.today(simulation)
    out: list[StateChange] = [RegardChanged(npc_id=npc_id, name=name_of(simulation, npc_id), delta=FOLLOWED_TRUST,
                                            reason="followed")]
    for row in live(simulation).values():
        out += raised_by(row, [npc_id], "listened", f"followed:{today}", today)
    return out + (hiding.found(simulation, [npc_id]) if hiding.concealed(simulation) is not None else [])


def follow(simulation: Mapping[str, Any], npc_id: str, *, turn_key: str) -> Leg:
    """The hero goes after somebody here. Where they are headed is told only as the hero gets there, or to its door."""
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.routines import companions

    if npc_id in companions(simulation):
        return Leg(lines=[f"{name_of(simulation, npc_id)} is with you."], refused=True)
    if npc_id not in N.present(simulation).awake:
        return Leg(lines=["There is nobody like that here to follow."], refused=True)
    name = name_of(simulation, npc_id)
    going = sets_out(simulation, npc_id)
    if going is None:
        return Leg(lines=[f"{name} is going nowhere for the next hours."], refused=True)
    rolled = check(simulation, "sneak", npc_id, turn_key=turn_key, difficulty=difficulty(simulation, npc_id),
                   subject="follow", second_chance=True)
    changes = [change for change in rolled.changes if not isinstance(change, RegardChanged)]
    lines, rolls = [*rolled.lines[:1], *rolled.lines[2:]], tuple(rolled.rolls)
    if rolled.band not in N.DONE_BANDS and rolled.band != "cost":
        return Leg([*changes, *_noticed(simulation, npc_id)],
                   [*lines, f"{name} looks round, sees you coming after them, and thinks better of it."],
                   wait=SEEN_AFTER, band=rolled.band, seen=True, rolls=rolls)
    place, wait = going
    return Leg(changes, lines, place_id=place, wait=wait, band=rolled.band, rolls=rolls)


__all__ = ["DIFFICULTY", "FOLLOWED_TRUST", "Leg", "PREFIX", "WITHIN", "difficulty", "follow", "name_of", "place_name",
           "sets_out"]

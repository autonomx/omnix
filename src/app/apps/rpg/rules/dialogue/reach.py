"""Who can be reached, and when (improvements-after-vesper-9.md, 5): for a person or a service that comes up, whether
they are awake, whether the service can be had now, and the hours their day keeps at their counter. What nothing in the
world tells, or what the one asked couldn't know, is given as not known, so a writer has no reason to make an hour up.

Pure. The hours are read from the seller's day (``routines.days_of``), as the game itself keeps it; the rule of trade
still decides whether a sale is made.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.rules import routines
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.dialogue import disposition
from app.apps.rpg.rules.dialogue.disposition import sells
from app.apps.rpg.rules.intrigue.captives import unknown_place
from app.apps.rpg.rules.intrigue.rows import same_one
from app.apps.rpg.rules.quest.layers import layered
from app.apps.rpg.rules.quest.marks import open_ways
from app.apps.rpg.rules.weather import sheltered

NOT_KNOWN = "not known"
SERVICES_TOLD = 3  # the services of one place told of, at most


def _counter(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The place someone sells or serves at; "" for one who does neither."""
    provider = _d(_d(_world(simulation).get("providers")).get(npc_id))
    return _s(provider.get("location_id")) if provider and sells(simulation, npc_id) else ""


def _clocked(hours: Iterable[int]) -> str:
    """Hours of a day as spans of it ("08:00 to 12:00 and 14:00 to 18:00"), one past midnight as one span."""
    kept = set(hours)
    if len(kept) == 24:
        return "at every hour"
    starts = sorted(hour for hour in kept if (hour - 1) % 24 not in kept)
    spans = []
    for start in starts:
        end = start
        while end % 24 in kept:
            end += 1
        spans.append(f"{start:02d}:00 to {end % 24:02d}:00")
    return " and ".join(spans)


def service_hours(simulation: Mapping[str, Any], npc_id: str) -> str:
    """When someone who sells is at their counter, by their day; "" when their day doesn't say, or they sell nothing."""
    counter = _counter(simulation, npc_id)
    schedule = routines.days_of(simulation).get(npc_id) if counter else None
    if not schedule:
        return ""
    return _clocked(hour for hour in range(24)
                    if _s((step := routines.step_at(schedule, hour * 60)).get("location_id")) == counter
                    and _s(step.get("state")) != "asleep")


def _knows(simulation: Mapping[str, Any], knower: str, place: str) -> bool:
    """Whether someone could know the hours kept at ``place``: they live or work in its settlement, or there."""
    world = _world(simulation)
    own = _s(_d(_d(world.get("npcs")).get(knower)).get("location_id"))
    return bool(own) and (own == place or bool(town := settlement_of(world, place)) and town == settlement_of(world, own))


def told(simulation: Mapping[str, Any], npc_id: str, *, knower: str = "") -> dict[str, str]:
    """How ``npc_id`` can be reached, for a writer: ``now`` (awake or asleep, when it is known where they are), and of
    someone who sells, ``service_now`` and ``service_hours``. ``knower``, when given, is who would say it: hours kept
    in a town that isn't theirs they don't know. {} for nobody of the world, and for the dead."""
    from app.apps.rpg.foundation.state.kinship import alive
    from app.apps.rpg.rules.crime.notice import asleep

    world = _world(simulation)
    if npc_id not in _d(world.get("npcs")) or not alive(simulation, npc_id):
        return {}
    clock = routines.clock(simulation)
    counter, lost = _counter(simulation, npc_id), npc_id in unknown_place(simulation)
    knows = not knower or knower == npc_id or _knows(simulation, knower, counter or _s(
        _d(_d(world.get("npcs")).get(npc_id)).get("location_id")))
    where = getattr(routines.whereabouts(simulation, clock).get(npc_id), "location_id", None)
    sleeps = asleep(world, npc_id, clock)
    row = {}
    if knows and not lost and where is not None:
        row["now"] = "asleep" if sleeps else "awake"
    if counter:
        can = not lost and not sleeps and where == counter
        row["service_now"] = NOT_KNOWN if not knows else "can be had now" if can else \
            "cannot be had now: they are asleep" if sleeps and not lost else "cannot be had now: they are not at it"
        row["service_hours"] = (service_hours(simulation, npc_id) if knows and not lost else "") or NOT_KNOWN
    return row


def person_told(simulation: Mapping[str, Any], npc_id: str, knower: str) -> dict[str, str]:
    """``told`` of someone a line asks about, with what they are called."""
    called = pronouns.of(_d(_d(_world(simulation).get("npcs")).get(npc_id))) or pronouns.NOT_STATED
    return {"pronouns": called, **told(simulation, npc_id, knower=knower)}


def services_at(simulation: Mapping[str, Any], place: str, *, knower: str = "") -> list[dict[str, str]]:
    """Whoever sells at a place that comes up, each with when: what "is the clinic open?" asks."""
    people = _d(_world(simulation).get("npcs"))
    keepers = sorted(npc_id for npc_id in _d(_world(simulation).get("providers"))
                     if npc_id in people and _counter(simulation, npc_id) == place)
    rows = [{"who": _s(_d(people.get(npc_id)).get("name")), **told(simulation, npc_id, knower=knower)}
            for npc_id in keepers]
    return [row for row in rows if row.get("service_hours")][:SERVICES_TOLD]


def here_told(simulation: Mapping[str, Any], npc_ids: Iterable[str]) -> list[dict[str, str]]:
    """The people of a scene for a writer: name, pronouns or that nothing states them, and how they can be reached."""
    return [{**{key: value for key, value in row.items() if key != "npc_id"}, **told(simulation, row["npc_id"])}
            for row in pronouns.told(simulation, npc_ids)]


def standing_in(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Where the talk takes place, and whether under a roof: a person away from their own work answered as if they
    stood in it, and one on open docks as if in a room."""
    place = routines.hero_location(simulation)
    row = _d(_d(_world(simulation).get("locations")).get(place))
    if not _s(row.get("name")):
        return {}
    from app.apps.rpg.rules.crime.cells import held

    if held(simulation):  # asked of bail from the cells, the captain answered from the gate and the road outside
        return {"place": f"the cells at {_s(row.get('name'))}", "under_a_roof": True,
                "hero": "locked in a cell; whoever they talk with stands at its door"}
    return {"place": _s(row.get("name")), "under_a_roof": sheltered(simulation, place)}


def not_settled(simulation: Mapping[str, Any], speaker_id: str, settled: Iterable[str]) -> tuple[dict[str, str], ...]:
    """What is still open between the hero and this person in the hero's running quests: each step that names them and
    isn't done, with what of it they still hold back. They spoke of an ending as agreed that still needed more of
    their trust. ``settled``: the quests whose step this very line does."""
    done: set[str] = set(settled)
    rows: dict[str, dict[str, str]] = {}
    for way in open_ways(simulation):
        # Where the answer of an open question lies is never told (deep-quests.md, 6), nor business had with another.
        if layered(way.quest) or not same_one(simulation, speaker_id, way.quest):
            continue
        title = _s(way.quest.get("title"))
        named = speaker_id in {_s(value) for condition in way.conditions for value in condition.values()
                               if isinstance(value, str)}
        if not named or not title or title in done:
            continue
        row = rows.setdefault(way.quest_id, {"quest": title, "still_to_do": _s(way.step.get("summary"))})
        if way.gated and way.person == speaker_id and "their_part" not in row:
            answer = disposition.decide(simulation, speaker_id, disposition.way_subject(simulation, way)).answer
            if answer not in {"give", "grant"}:
                row["their_part"] = "they have not agreed to it: more trust, or something they ask, is needed first"
    return tuple({key: value for key, value in row.items() if value} for row in rows.values())[:3]


__all__ = ["NOT_KNOWN", "here_told", "not_settled", "person_told", "service_hours", "services_at", "standing_in", "told"]

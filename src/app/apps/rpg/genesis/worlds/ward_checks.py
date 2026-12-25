"""A world's wards held against the world (docs/rpg/design/powers.md, sections 10 and 15): each one written well, and none
that stops the main story. Pure.

A ward is a row on a place (``rules/powers/wards.py``). ``ward_findings`` refuses a release whose wards can't be read, or
name what the world hasn't got. ``story_stops`` says which quests can't be done because what a step needs is behind a ward
that bars its way in, or is held by one, with no other way to it: a main story that opens on one is refused
(``author_main_story.story_canon``), since a player may never have the power that opens it. ``ward_notes`` refuses nothing.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from types import SimpleNamespace

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.genesis.worlds.published_world_setup import published_locations, published_routes
from app.apps.rpg.rules.powers import contract, wards
from app.apps.rpg.rules.secrets import names_a_secret

from .lore_sections import lore_rows
from .world_play_sections import QuestCondition, WorldPlaySections, parse_play_sections

FINDING = "play_section_bad_ward"
NOTES = ("play_section_ward_no_other_way",)  # it refuses nothing
_FACT = re.compile(r"^[a-z0-9][a-z0-9_:.-]*$")
TEXT_MOST = 600


def _ids(canon: Mapping[str, Any], *sections: str) -> dict[str, dict[str, Any]]:
    return {_s(row.get("id")): row for section in sections for row in map(_d, lore_rows(canon, section)) if _s(row.get("id"))}


def rows_of(locations: Iterable[Mapping[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """Every ward a world's places are written with, beside its place's id."""
    return [(_s(place.get("id")), _d(row)) for place in locations for row in _l(place.get("wards"))]


# -- each one written well --------------------------------------------------------------------------------------------------

def ward_findings(canon: Mapping[str, Any], locations: Sequence[Mapping[str, Any]]) -> tuple[str, ...]:
    """What is wrong with the world's wards, as ``play_section_bad_ward:<ward>:<why>``."""
    rows = rows_of(locations)
    if not rows:
        return ()
    people, items = _ids(canon, "characters"), _ids(canon, "items")
    owners = {*people, *_ids(canon, "groups", "factions")}
    places = {_s(place.get("id")) for place in locations}
    secrets = [secret for person in people.values() for secret in map(_s, _l(person.get("secrets"))) if secret.strip()]
    found: list[str] = []
    seen: set[str] = set()
    for place, row in rows:
        ward_id, job = _s(row.get("id")), _s(row.get("job"))
        held, also, strength = _d(row.get("holds")), _d(row.get("also")), row.get("strength")
        owner, road = _s(row.get("owner")), _s(row.get("from"))
        fact, text = _s(held.get("fact")), _s(held.get("text")).strip()
        wrong = {
            "id": not ward_id or ward_id in seen,
            "job": job not in wards.JOBS,
            "source": _s(row.get("source")) not in contract.SOURCES,
            "strength": isinstance(strength, bool) or not isinstance(strength, int)
                        or not wards.WEAKEST <= strength <= wards.STRONGEST,
            "owner": bool(owner) and owner not in owners or job == wards.SEES and not owner,  # a seer tells somebody
            "from": bool(road) and (road not in places or road == place or job != wards.BARS),
            "holds": job == wards.HOLDS and not (_FACT.match(fact) and 0 < len(text) <= TEXT_MOST),
            "secret": job == wards.HOLDS and names_a_secret(text, secrets),  # a person's secret is theirs to tell
            "key": bool(_s(also.get("key"))) and _s(also.get("key")) not in items,
            "copy": bool(_s(also.get("copy"))) and _s(also.get("copy")) not in items,
            "person": bool(_s(also.get("person"))) and _s(also.get("person")) not in people,
        }
        found += [f"{FINDING}:{ward_id or place}:{why}" for why, is_wrong in wrong.items() if is_wrong]
        seen.add(ward_id)
    return tuple(found)


def ward_notes(locations: Sequence[Mapping[str, Any]], sources: Iterable[str] = ()) -> list[str]:
    """What an author should know of wards that refuse nothing: one made by a power the world's tree doesn't have (no
    hero can open it by a power), and one that bars or holds with no other way to what is behind it."""
    known, rows = set(sources), rows_of(locations)
    found = [f"play_section_unknown_source:ward:{_s(row.get('id'))}" for _, row in rows if _s(row.get("source")) not in known]
    for _, row in rows:
        also, job = _d(row.get("also")), _s(row.get("job"))
        if (job == wards.BARS and not _s(also.get("key")) and not _s(row.get("from"))
                or job == wards.HOLDS and not (_s(also.get("person")) or _s(also.get("copy")))):
            found.append(f"play_section_ward_no_other_way:{_s(row.get('id'))}")
    return found


# -- none that stops the main story -----------------------------------------------------------------------------------------

class _Reach:
    """What a hero with no power gets to: the places no ward keeps them from, and who and what is there."""

    def __init__(self, canon: Mapping[str, Any], sections: WorldPlaySections, locations: Sequence[Mapping[str, Any]],
                 routes: Iterable[Mapping[str, Any]]) -> None:
        self.names = {_s(place.get("id")): _s(place.get("name")) or _s(place.get("id")) for place in locations}
        self.regions = {_s(place.get("id")): _s(place.get("region_id")) for place in locations}
        self.rows = rows_of(locations)
        self.roads: dict[str, set[str]] = {place: set() for place in self.names}
        for route in routes:
            ends = _s(route.get("from")), _s(route.get("to"))
            if ends[0] in self.roads and ends[1] in self.roads:
                self.roads[ends[0]].add(ends[1])
                self.roads[ends[1]].add(ends[0])
        self.creatures = {play.id: set(play.regions) for play in sections.bestiary}
        self.people = {_s(row.get("id")): {_s(row.get("location_id"))} - {""} for row in map(_d, lore_rows(canon, "characters"))}
        for routine in sections.routines:
            self.people.setdefault(routine.npc_id, set()).update(step.location_id for step in routine.schedule)
        self.things: dict[str, set[str]] = {}
        for provider in sections.providers:
            stall = {provider.location_id} - {""} or self.people.get(provider.provider_id, set())
            for offer in provider.sells:
                self.things.setdefault(offer.item_id, set()).update(stall)
        ways = [way for quest in sections.quests for step in quest.steps for way in step.ways]
        for way in ways:
            met = [place for ask in way.conditions if ask.kind == "talk" for place in self.people.get(ask.subject, ())]
            for item in way.gives:
                self.things.setdefault(item, set()).update(met)
        # What a quest leaves true is known another way than from a ward that holds it.
        self.set_facts = {write.fact for way in ways for write in way.sets if write.value}
        self.set_facts |= {write.fact for quest in sections.quests for write in quest.sets if write.value}
        self.open: set[str] = set()
        while (now := self._reached()) != self.open:  # a key found opens the way to another
            self.open = now

    def _barred(self, came_from: str, place: str) -> bool:
        return any(owner == place and _s(row.get("job")) == wards.BARS and _s(row.get("from")) in {"", came_from}
                   and not ((key := _s(_d(row.get("also")).get("key"))) and self._had(key, self.open)) for owner, row in self.rows)

    def _reached(self) -> set[str]:
        shut = {place for place, row in self.rows if _s(row.get("job")) == wards.BARS}
        best: set[str] = set()
        for start in self.roads:  # a hero starts on the open side: where most of the world is in reach
            if start in shut or start in best:
                continue
            reached, waiting = {start}, [start]
            while waiting:
                here = waiting.pop()
                further = {place for place in self.roads[here] - reached if not self._barred(here, place)}
                reached |= further
                waiting += sorted(further)
            best = reached if len(reached) > len(best) else best
        return best

    def _had(self, item: str, places: set[str]) -> bool:
        """Whether a thing can be had in those places; one the world puts nowhere in particular may turn up anywhere."""
        at = self.things.get(item) or set()
        return not at or bool(at & places)

    def out_of_reach(self, thing: str) -> bool:
        """Whether a place, a person or a thing is only behind wards that bar the way to it."""
        if thing in self.names:
            return thing not in self.open
        at = {place for place in self.people.get(thing) or self.things.get(thing) or () if place in self.names}
        return bool(at) and not at & self.open

    def _creature_out_of_reach(self, creature: str) -> bool:
        homes = {place for place, region in self.regions.items() if region in self.creatures.get(creature, set())}
        return bool(homes) and not homes & self.open

    def _kept(self, fact: str) -> bool:
        """Whether a fact is known only by opening the ward that holds it."""
        holding = [row for _, row in self.rows if _s(row.get("job")) == wards.HOLDS and _s(_d(row.get("holds")).get("fact")) == fact]
        if not holding or fact in self.set_facts:
            return False
        also = [_d(row.get("also")) for row in holding]
        return not any((_s(ways.get("person")) and not self.out_of_reach(_s(ways.get("person"))))
                       or (_s(ways.get("copy")) and not self.out_of_reach(_s(ways.get("copy")))) for ways in also)

    def stops(self, ask: QuestCondition) -> bool:
        if ask.kind == "fact":
            return self._kept(ask.subject)
        if ask.kind == "defeat":
            return self._creature_out_of_reach(ask.subject)
        return any(self.out_of_reach(thing) for thing in (ask.subject, ask.target) if thing)


def story_stops(canon: Mapping[str, Any], locations: Sequence[Mapping[str, Any]],
                routes: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """The quests a ward stops, each with the step it stops at, in words."""
    if not any(_s(row.get("job")) in {wards.BARS, wards.HOLDS} for _, row in rows_of(locations)):
        return {}
    sections = parse_play_sections(canon)[0]
    reach = _Reach(canon, sections, locations, routes)
    return {quest.id: f"its step \"{step.summary}\" needs what only opening a ward gives"
            for quest in sections.quests for step in reversed(quest.steps)
            if all(any(reach.stops(ask) for ask in way.conditions) for way in step.ways)}


def stops_in(revision: Any) -> dict[str, str]:
    """``story_stops`` of a published revision: its document, or the contract read from it."""
    held = SimpleNamespace(**{key: _d(revision.get(key) if isinstance(revision, Mapping) else getattr(revision, key, None))
                              for key in ("canon", "topology", "entity_manifest")})
    locations = published_locations(held.canon, held.topology, _l(held.entity_manifest.get("locations")))
    if not rows_of(locations):
        return {}
    return story_stops(held.canon, locations, published_routes(held, held.canon, locations))


__all__ = ["FINDING", "NOTES", "rows_of", "stops_in", "story_stops", "ward_findings", "ward_notes"]

"""The people around the hero, in the order they matter to them (docs/rpg/design/after-hollowmere-plan.md, 7). Pure.

A town puts 20 to 30 people in one room. The panel, the scene's text and the narrator read one order:

1. the hero's companions and kin;
2. those with something for the hero: a quest, a job's report or pay, a debt either way, an ask, a word or a move that
   waits on them;
3. the last ``SPOKEN_LATELY`` the hero spoke to;
4. those who sell or serve here;
5. those the hero knows;
6. the rest, the world's own people before a town's made ones.

Within each, by name and then id, so the order never flickers. A scene's text names at most ``SCENE_NAMED`` of them and
counts the others (``who_is_here``), and the narrator is handed only those names and the count (``named_in_scene``).
Whoever the hero just asked for or spoke to is one of them.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s, whole as _int
from app.apps.rpg.foundation.state import access as _sections, kinship
from app.apps.rpg.foundation.state.kin import kin_of
from app.apps.rpg.foundation.state.party_book import personal_stories
from app.apps.rpg.rules import broker_world, routines
from app.apps.rpg.rules.brokers import jobs as _jobs
from app.apps.rpg.rules.consequences import quest_open
from app.apps.rpg.rules.dialogue.asks import unresolved_asks_of
from app.apps.rpg.rules.economy import credit
from app.apps.rpg.rules.economy.wares import providers_here
from app.apps.rpg.rules.occupation import handed, role_of
from app.apps.rpg.rules.quest.marks import open_ways
from app.apps.rpg.rules.undertakings.beside import by_person

SCENE_NAMED = 5  # how many people a scene's text names, the hero's companions among them
SPOKEN_LATELY = 3
JUST_NOW = 2  # ticks: whoever the hero spoke to within them is still the one in front of them
ALIKE_COUNTED = 4  # so many strangers at one thing are told as a number, with what they do
FAMILY, FOR_YOU, SPOKEN, SERVES, KNOWN, OTHERS = range(6)
_WAYS = ("talk", "give", "target", "regard", "freed", "guise")  # a quest condition's keys that name a person
_OPEN_DEBT = (credit.OPEN, credit.DEFAULTED)


def with_something(simulation: Mapping[str, Any], npc_ids: Iterable[str]) -> set[str]:
    """Who of ``npc_ids`` has something for the hero: a quest to offer or one that needs them now, a job to report or
    be paid for, a debt between them, an ask of the hero, or a move beside a plan of theirs."""
    here = {npc_id for npc_id in npc_ids if npc_id}
    found: set[str] = set()
    world = _d(_sections.world_model_of(simulation))
    logged = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    known, owned = {_s(row.get("quest_id") or row.get("id")) for row in logged}, personal_stories(simulation)
    offered = [row for row in logged if _s(row.get("status")) == "available"]
    offered += [{**_d(row), "status": "available"} for quest_id, row in _d(world.get("quests")).items()
                if quest_id not in known and quest_id not in owned]
    for quest in offered:  # a finale is never hinted at (dialogue/quests_told.py)
        giver = _s(quest.get("giver_id") or quest.get("offered_by"))
        if giver in here - found and _s(quest.get("tier")) != "finale" and quest_open(simulation, quest):
            found.add(giver)
    for way in open_ways(simulation):
        found |= {_s(condition.get(key)) for condition in way.conditions for key in _WAYS} & here
    for row in broker_world.brokers(simulation):
        keepers = here & set(broker_world.keepers(row))
        broker_id = _s(row.get("id"))
        if keepers and (_jobs.reportable(simulation, broker_id) or _jobs.owed(simulation, broker_id)):
            found |= keepers
    found |= here & {_s(loan.get("borrower_id")) for loan in credit.loans(simulation).values()
                     if _s(loan.get("state")) in _OPEN_DEBT}
    found |= set(by_person(simulation)) & here
    return found | {npc_id for npc_id in here - found if credit.owes(simulation, npc_id)
                    or unresolved_asks_of(simulation, npc_id)}


def _spoken_to(simulation: Mapping[str, Any], here: set[str]) -> list[tuple[int, str]]:
    """When the hero last spoke with each person here, newest first."""
    exchanges = _d(_d(simulation.get("dialogue")).get("exchanges"))
    talked = [(_int(_d(_l(rows)[-1]).get("tick")), npc_id) for npc_id, rows in exchanges.items() if npc_id in here and _l(rows)]
    return sorted(talked, key=lambda row: (-row[0], row[1]))


def _serving(simulation: Mapping[str, Any]) -> set[str]:
    keepers = {_s(row.get("provider_id")) for row in providers_here(simulation)}
    return keepers | {heir for keeper in keepers if (heir := handed(simulation, keeper))}


def _knows(simulation: Mapping[str, Any], npc_id: str) -> bool:
    talked = _d(_d(simulation.get("dialogue")).get("exchanges")).get(npc_id)
    return bool(talked or _d(simulation.get("relationship_state")).get(npc_id)
                or _d(_sections.people_memory_of(simulation)).get(npc_id))


def ranks(simulation: Mapping[str, Any], npc_ids: Iterable[str]) -> dict[str, int]:
    """The group of each person of ``npc_ids``, in the module's order of who matters first; the mapping itself is in
    that order."""
    ids = list(dict.fromkeys(npc_id for npc_id in npc_ids if npc_id))
    here = set(ids)
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    family = set(routines.with_hero(simulation)) | set(kin_of(simulation, kinship.HERO))
    something = with_something(simulation, ids)
    spoken = {npc_id for _, npc_id in _spoken_to(simulation, here)[:SPOKEN_LATELY]}
    serving = _serving(simulation)

    def rank(npc_id: str) -> int:
        return (FAMILY if npc_id in family else FOR_YOU if npc_id in something else SPOKEN if npc_id in spoken
                else SERVES if npc_id in serving else KNOWN if _knows(simulation, npc_id) else OTHERS)

    def key(npc_id: str) -> tuple[Any, ...]:
        row = _d(people.get(npc_id))
        group = rank(npc_id)
        return group, group == OTHERS and row.get("light") is True, _s(row.get("name")).casefold(), npc_id

    return {npc_id: key(npc_id)[0] for npc_id in sorted(ids, key=key)}


def in_front(simulation: Mapping[str, Any], npc_ids: Iterable[str], asked: str = "") -> str:
    """Whom the hero just asked for (``asked``), or spoke to a moment ago, when they are here."""
    here = set(npc_ids)
    if asked in here:
        return asked
    talked = _spoken_to(simulation, here)
    return talked[0][1] if talked and talked[0][0] >= _int(simulation.get("tick")) - JUST_NOW else ""


def named_in_scene(simulation: Mapping[str, Any], npc_ids: Iterable[str], asked: str = "",
                   ranked: Mapping[str, int] | None = None) -> list[str]:
    """Whom a scene names: the first ``SCENE_NAMED`` in order, whoever the hero just asked for or spoke to among them."""
    order = list(ranks(simulation, npc_ids) if ranked is None else ranked)
    front = in_front(simulation, order, asked)
    first = [npc_id for npc_id in order if npc_id != front][:SCENE_NAMED - bool(front)]
    return [npc_id for npc_id in order if npc_id in first or npc_id == front]


def who_is_here(simulation: Mapping[str, Any], npc_ids: Sequence[str], minute: int, *, since: int | None = None,
                hero_at: str = "", said: str = "Here", asked: str = "") -> list[str]:
    """Who is here, as lines: the place's people, and the companions who came with the hero apart from them (told in one
    list, the party arrived as "also among those present"). At most ``SCENE_NAMED`` are named, and the others are a
    number: ``ALIKE_COUNTED`` or more strangers at one thing with what they do (a service's congregation was a roll-call
    of 25 "(observance)"), the rest at their own business (a street at noon named 75 people)."""
    beside = set(routines.with_hero(simulation))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    ranked = {npc_id: rank for npc_id, rank in ranks(simulation, npc_ids).items() if _s(_d(people.get(npc_id)).get("name"))}
    found = routines.whereabouts(simulation, minute, since=since, hero_at=hero_at)
    front = in_front(simulation, ranked, asked)
    alike: dict[str, list[str]] = {}
    for npc_id, rank in ranked.items():
        if rank == OTHERS and npc_id != front and _d(people.get(npc_id)).get("light") is True and npc_id in found:
            alike.setdefault(found[npc_id].activity, []).append(npc_id)
    crowds = {activity: ids for activity, ids in alike.items() if activity and len(ids) >= ALIKE_COUNTED}
    counted = {npc_id for ids in crowds.values() for npc_id in ids}
    apart = {npc_id: rank for npc_id, rank in ranked.items() if npc_id not in counted}
    named = named_in_scene(simulation, apart, asked, ranked=apart)
    more = len(apart) - len(named)
    lines = []
    for word, ids in ((said, [npc for npc in named if npc not in beside]), ("With you", [npc for npc in named if npc in beside])):
        seen = routines.described(simulation, ids, minute, since=since, hero_at=hero_at)
        if word == said:
            seen += [f"{len(ids)} {'others' if seen else 'people'} ({activity})" for activity, ids in crowds.items()]
            seen += [f"{more} {'more' if seen else 'people'} at their own business"] if more else []
        lines += [f"{word}: {', '.join(seen)}."] if seen else []
    return lines


def trades(simulation: Mapping[str, Any], npc_ids: Iterable[str]) -> dict[str, str]:
    """The work of those of ``npc_ids`` whose work can be seen, for the panel's box to find them by: who sells or serves
    here, whom the hero knows, and a town's made people. Anyone else's is left out: a world may write what they really
    are in it."""
    people, serving = _d(_d(_sections.world_model_of(simulation)).get("npcs")), _serving(simulation)
    return {npc_id: role for npc_id in npc_ids
            if (npc_id in serving or _d(people.get(npc_id)).get("light") is True or _knows(simulation, npc_id))
            and (role := role_of(simulation, npc_id))}


__all__ = ["ALIKE_COUNTED", "FAMILY", "FOR_YOU", "SCENE_NAMED", "in_front", "named_in_scene", "ranks", "trades", "who_is_here",
           "with_something"]

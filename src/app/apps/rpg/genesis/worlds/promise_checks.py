"""What keeps a quest's rewards from being paid as they are promised (docs/rpg/design/after-hollowmere-plan.md, 5).

``promise_findings``: a reward that names what the world lacks, a change nothing in the world answers to, a sum above
what its level pays. It refuses a world wherever its play sections are checked. ``unkinded_findings``: a line of a
quest's rewards that nobody has said the kind of, and a quest that gives nothing real. Those keep an author from
publishing from the world's page (Q-1136), and nothing else: a world already published still starts.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Iterator, Mapping
from types import SimpleNamespace
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import clean_text, mapping_copy as _mapping
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.creature_kinds import levels_of
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.rules.interactions.gear_items import derived
from app.apps.rpg.rules.interactions.gear_uses import known
from app.apps.rpg.rules.quest.promises import NOTHING_REAL, unsaid
from app.apps.rpg.rules.ways import requires_of

from .lore_sections import lore_rows
from .play_section_later import facts_read
from .play_sections_rewards import PromisedThing, QuestPromise
from .published_items import promised_things
from .published_world_setup import bestiary_mechanics
from .world_play_sections import QuestPlay, WorldPlaySections, parse_play_sections

ORDINARY_LEVEL = 3  # a quest that says no level and names no creature: what its coin is weighed by
_READS = ("when", "requires", "forbids", "unless")
_FORBIDDEN = "forbidden_power:"  # a licence for what a law forbids, read where the law is


class _World(NamedTuple):
    canon: Mapping[str, Any]
    sections: WorldPlaySections
    items: Mapping[str, Mapping[str, Any]]  # its own and those its rewards make up
    people: Collection[str]
    groups: Collection[str]
    entries: Collection[str]  # whom, what and where one may hear of
    permits: Collection[str] | None  # what its roads and lines ask; None where the caller doesn't know them
    reads: Collection[str]


def _reads_in(value: Any) -> Iterator[str]:
    """The facts any condition of the canon names, its stories' and its people's among them."""
    if isinstance(value, Mapping):
        for key, child in value.items():
            if key in _READS and isinstance(child, Mapping):
                yield from map(str, child)
            yield from _reads_in(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _reads_in(child)


def promise_findings(canon: Mapping[str, Any], sections: WorldPlaySections, *, npc_ids: Collection[str],
                     location_ids: Collection[str], item_ids: Collection[str], group_ids: Collection[str],
                     permits: Collection[str] | None = None) -> list[str]:
    if not any(quest.promises for quest in sections.quests):
        return []
    rows = {clean_text(row.get("id")): row for row in lore_rows(canon, "items")}
    world = _World(canon, sections, {**{row["id"]: row for row in promised_things(canon)}, **rows}, npc_ids, group_ids,
                   {*npc_ids, *location_ids, *item_ids, *group_ids}, permits, {*facts_read(sections), *_reads_in(canon)})
    lore = {clean_text(row.get("id")): row for row in lore_rows(canon, "quests")}
    found = []
    for quest in sections.quests:
        problems = [f"“{promise.line}” {problem}" for promise in quest.promises
                    for problem in _problems(world, quest, _mapping(lore.get(quest.id)), promise)]
        found += [f"play_section_bad_promise:quests:{quest.id}: {problem}"
                  for problem in [*problems, *_dearer(world, quest, _mapping(lore.get(quest.id)))]]
    return found


def _endings(lore: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    """The endings of a quest of layers: each by its own id, and by its layer's and its own."""
    found: dict[str, Mapping[str, Any]] = {}
    for layer in map(_mapping, lore.get("layers") or ()):
        for ending in map(_mapping, layer.get("endings") or ()):
            found[clean_text(ending.get("id"))] = found[f"{layer.get('id')}/{ending.get('id')}"] = ending
    return found


def _problems(world: _World, quest: QuestPlay, lore: Mapping[str, Any], promise: QuestPromise) -> Iterator[str]:
    left = {row.fact: row.value for row in quest.sets}
    if promise.step:
        step = next((row for row in quest.steps if row.id == promise.step), None)
        if step is None or promise.way is None or promise.way >= len(step.ways):
            yield "is for a step or a way of it that the quest does not have"
            return
        left |= {row.fact: row.value for row in step.ways[promise.way].sets}
    elif promise.ending:
        ending = _endings(lore).get(promise.ending)
        if ending is None:
            yield f"is for an ending the quest does not have: {promise.ending}"
            return
        left |= {clean_text(row.get("fact")): row.get("value", True) for row in map(_mapping, ending.get("sets") or ())}
    else:
        left |= {row.fact: row.value for step in quest.steps if len(step.ways) == 1 for row in step.ways[0].sets}
    for what, given, known_ids in (("item", promise.item, world.items), ("group", promise.group, world.groups),
                                   ("person", promise.person, world.people), ("entry", promise.entry, world.entries)):
        if given and given not in known_ids:
            yield f"gives something the world does not have: {given}"
            return
    if promise.kind == "item" and promise.thing is not None and (problem := _useless(world, promise.thing)):
        yield problem
    if promise.kind == "right":
        yield from _right(world, promise, left)
    elif promise.kind == "world":
        if promise.fact not in left:
            yield f"is a change in the world its quest does not make: nothing it ends in sets {promise.fact}"
        elif promise.fact not in world.reads:
            yield (f"is a change nothing answers to: no price, offer, door, road, place, person or quest reads {promise.fact}. "
                   "Write what does, or say that it is only a story")
    elif promise.kind == "knowledge" and promise.fact:
        told = {fact.fact_id for row in world.sections.knowledge for fact in row.facts}
        if promise.fact not in left and promise.fact not in told:
            yield f"tells a fact nobody in the world knows and the quest does not leave: {promise.fact}"


def _useless(world: _World, thing: PromisedThing) -> str:
    """Why a new thing has no use to whoever is given it; "" when it has: what using it does, what it opens, or what it
    is (a blade, a coat, a lantern, a meal)."""
    if thing.permit:
        return _shut(world, thing.permit)
    if thing.use and not known(thing.use):
        return f"gives a thing with a use the game does not know: {thing.use}"
    made = derived({"gear_words": _mapping(world.canon.get("gear_words"))}, world.items.get(thing.id) or {})
    if thing.use and _mapping(made.get("use")).get("effect") != thing.use:
        return f"gives a thing of a type that is not used up, so nothing comes of using it: {thing.type}"
    if thing.use or not gear.plain(str(made["kind"])):
        return ""
    unknown = any(said.startswith("no type ") for said in gear.classify(thing.name, type_word=thing.type).warnings)
    return f"gives a thing with no use: {thing.name}" + (
        f". The game has no type of thing called {thing.type} (a lantern is a tool)" if unknown else "")


def _shut(world: _World, permit: str) -> str:
    if world.permits is None or permit in world.permits or permit.startswith(_FORBIDDEN):
        return ""
    return f"opens nothing: no road or line asks for {permit}"


def _right(world: _World, promise: QuestPromise, left: Mapping[str, Any]) -> Iterator[str]:
    if promise.fact:
        if promise.fact not in left:
            yield f"is a right its quest does not give: nothing it ends in sets {promise.fact}"
        elif not any(effect.when.get(promise.fact) == left[promise.fact] and promise.fact in effect.when
                     and (effect.waive is not None or (effect.price is not None and effect.price.percent < 0))
                     for effect in world.sections.fact_effects):
            yield f"is a right nobody honours: no price is waived or lowered by {promise.fact}"
        return
    permit = promise.thing.permit if promise.thing is not None else clean_text(_mapping(world.items.get(promise.item)).get("permit"))
    if not permit:
        yield "is a right a thing gives, and the thing has no permit that opens anything"
    elif problem := _shut(world, permit):
        yield problem


def _dearer(world: _World, quest: QuestPlay, lore: Mapping[str, Any]) -> Iterator[str]:
    """Coin above what the quest's level pays. A sum its lore writes out in words is its author's, and stands."""
    coins = currency.units(world.canon)
    own = sum(row.copper for row in quest.promises if row.copper and not currency.runs_in(coins, row.line))
    most = budget({"world_model": {"budgets": [row.model_dump(mode="json") for row in world.sections.budgets]}},
                  _level(world, quest, lore)).quest_reward.copper.high
    if own > most:
        yield (f"it pays {currency.say(world.canon, own)}, and a quest of its level pays at most "
               f"{currency.say(world.canon, most)}")


def _level(world: _World, quest: QuestPlay, lore: Mapping[str, Any]) -> int:
    level = lore.get("level")
    if isinstance(level, int) and not isinstance(level, bool) and level > 0:
        return level
    creatures = bestiary_mechanics(SimpleNamespace(canon=world.canon, revision=1)).get("creatures", {})
    named = [levels_of(creatures[condition.subject])[1] for step in quest.steps for way in step.ways
             for condition in way.conditions if condition.kind == "defeat" and condition.subject in creatures]
    return max(named, default=ORDINARY_LEVEL)


def lines_without_a_kind(canon: Mapping[str, Any]) -> dict[str, list[str]]:
    """The lines of each quest's rewards that nobody has said the kind of, by quest."""
    said = {quest.id: [{"line": row.line} for row in quest.promises] for quest in parse_play_sections(canon)[0].quests}
    found = {}
    for row in lore_rows(canon, "quests"):
        quest_id = clean_text(row.get("id"))
        lines = [line for reward in row.get("rewards") or () if (line := clean_text(reward))]
        if left := unsaid({"rewards": list(dict.fromkeys(lines)), "promises": said.get(quest_id, [])}):
            found[quest_id] = left
    return found


def giving_nothing(canon: Mapping[str, Any]) -> list[str]:
    """The quests that give nothing, or nothing that isn't only said. A pardon is what a pardon's quest gives."""
    given = {quest.id for quest in parse_play_sections(canon)[0].quests
             if any(row.kind not in NOTHING_REAL for row in quest.promises)}
    return list(dict.fromkeys(quest_id for row in lore_rows(canon, "quests") if (quest_id := clean_text(row.get("id")))
                              and quest_id not in given and not row.get("pardon")))


def unkinded_findings(canon: Mapping[str, Any]) -> list[str]:
    """What keeps an author from publishing from the world's page: a promise without a kind, and a quest whose promises
    all have one and give nothing."""
    unsaid = lines_without_a_kind(canon)
    return [f"play_section_unkinded_reward:quests:{quest_id}:{line}" for quest_id, lines in unsaid.items() for line in lines] \
        + [f"play_section_nothing_real:quests:{quest_id}" for quest_id in giving_nothing(canon) if quest_id not in unsaid]


def permits_asked(routes: Iterable[Mapping[str, Any]]) -> frozenset[str]:
    return frozenset(need for route in routes for need in requires_of(route))


__all__ = ["giving_nothing", "lines_without_a_kind", "permits_asked", "promise_findings", "unkinded_findings"]

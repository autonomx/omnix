"""World Forge's first draft of how a world plays, from its lore (RQ-4.1).

The world editor offers it to an author who has written no sections yet, or wants a section filled in: each section
is what launch would infer from the world's words (``published_world_setup``, ``published_pressures``), written out
so the author can see it, correct it and keep it. A section the world already wrote is returned as written. Pure and
deterministic: no model is asked, so the same lore gives the same draft.

- economy: each person whose role serves the public sells what launch would have them sell, at its prices; only
  goods that are the world's own items; and the world's gear no one sells, by the first seller of goods, priced by
  the level budgets' table for its slot (EV-6).
- routines: where each person is found (their place, all day) and their goals as the lore states them, each with a
  first beat: word that the person is pursuing it (EV-4, EV-6).
- quests: each quest's steps, as launch makes them of its objectives' own words (``quest_objectives``); of a quest
  with none, its places in order and, at the end, word with whoever gives it (EV-6).
- knowledge: what each person says openly (their public truth) and what they keep until trusted (their secrets); up to
  four of these are known to one other person too, who lives where they do and is their kin or in their group, so that
  two people may be overheard speaking of it (stealth-and-intrigue.md, 12).
- pressures: the world's own pressures (its ``pressure`` entities, pulled by the quests that name them), then the
  danger its creatures put on each region's roads.
- bestiary: each creature's numbers by its threat and its behaviour as its lore tells.
"""
from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any, Mapping

from pydantic import ValidationError

from .lore_readings import TRUSTED, WORD_OF_IT, evidence_facts, goal_rumour
from .lore_sections import lore_location_rows, lore_rows
from app.apps.rpg.genesis.worlds.play_section_watch import draft_watch, guards
from .published_finds import without_hidden
from .published_pressures import world_pressures
from .quest_objectives import quests_as_played
from .quest_play_fields import quest_play_of
from .reward_kinds import plain_promises
from .published_world_setup import (derived_behaviour, lore_choices, region_play, session_world_model,
                                    threat_stats)
from .world_play_sections import (
    Broker,
    CreaturePlay,
    CreatureStats,
    GoalBeat,
    Price,
    QuestCondition,
    QuestPlay,
    QuestStep,
    QuestWay,
    KnowledgeFact,
    NpcGoal,
    NpcKnowledge,
    NpcRoutine,
    PlaySectionsDraft,
    ProviderEconomy,
    RoutineStep,
    ShopOffer,
    group_ids_of,
    parse_play_sections,
    play_sections_document,
)
from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l
from app.apps.rpg.rules.secrets import secrets_held
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.broker_world import kit_broker
from app.apps.rpg.rules.budgets import derived
from app.apps.rpg.rules.eras import era_of
from app.apps.rpg.rules.quest.promises import unsaid
from app.apps.rpg.rules.crafts.words import era_words as trade_words
from app.apps.rpg.rules.word.kit import era_words

# A pressure's words name the region dimension it wears down; anything else unsettles who governs.
_SHARED_MOST = 4  # how many of the things people keep are known to a second person


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    return [clean_text(item) for item in value or () if clean_text(item)] if isinstance(value, (list, tuple)) else []


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return slug or "offer"


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _entities(canon: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    entities = canon.get("entities")
    rows = entities.values() if isinstance(entities, Mapping) else entities or ()
    return {clean_text(row.get("id")): dict(row) for row in rows if isinstance(row, Mapping) and clean_text(row.get("id"))}


def _economy(canon: Mapping[str, Any], model: Mapping[str, Any]) -> list[ProviderEconomy]:
    items = {clean_text(row.get("id")) for row in lore_rows(canon, "items")} - {""}
    providers = []
    for provider_id, provider in sorted(model["providers"].items()):
        sells: list[ShopOffer] = []
        keys: set[str] = set()
        for offer in model["offers"].get(provider_id, ()):
            added = [row for row in offer.get("effects", {}).get("items_added") or () if isinstance(row, Mapping)]
            item_id = clean_text(added[0].get("item_id")) if added else ""
            if offer["service_kind"] == "shop_goods" and item_id not in items:
                continue  # launch's stand-in goods (a healing potion the world never names) are not the world's
            key = _slug(clean_text(offer["offer_id"]).removeprefix(f"{provider_id}:"))
            while key in keys:
                key += "-2"
            keys.add(key)
            try:
                sells.append(ShopOffer(offer_key=key, service=offer["service_kind"], name=_short(offer["label"], 120),
                                       description=_short(clean_text(offer.get("description")), 500), price=offer["price"],
                                       item_id=item_id, stock=offer.get("stock")))
            except ValidationError:
                continue
        if sells:
            providers.append(ProviderEconomy(provider_id=provider_id, location_id=provider["location_id"],
                                             sells=tuple(sells)))
    return _with_gear(canon, providers)


def _with_gear(canon: Mapping[str, Any], providers: list[ProviderEconomy]) -> list[ProviderEconomy]:
    """The world's gear that no one sells, offered by the first seller of goods, priced for its slot at level 1."""
    sold = {offer.item_id for provider in providers for offer in provider.sells}
    gear = [row for row in lore_rows(canon, "items") if isinstance(row.get("equipment"), Mapping)
            and clean_text(row.get("id")) and clean_text(row.get("id")) not in sold]
    index = next((index for index, provider in enumerate(providers)
                  if any(offer.service == "shop_goods" for offer in provider.sells)), None)
    if index is None or not gear:
        return providers
    bands = derived(1).items
    offers = list(providers[index].sells)
    for row in gear:
        band = bands.get(clean_text(dict(row["equipment"]).get("slot")))
        if band is None:
            continue
        copper = (band.price_copper.low + band.price_copper.high) // 2
        try:
            offers.append(ShopOffer(offer_key=_slug(clean_text(row["id"]).rsplit(":", 1)[-1]), service="shop_goods",
                                    name=_short(clean_text(row.get("name")) or clean_text(row["id"]), 120), item_id=clean_text(row["id"]),
                                    price=Price(**Purse.of_copper(copper).model_dump())))
        except ValidationError:
            continue
    providers[index] = providers[index].model_copy(update={"sells": tuple(offers)})
    return providers


def _routines(model: Mapping[str, Any], secrets: list[str]) -> list[NpcRoutine]:
    routines = []
    for npc_id, npc in sorted(model["npcs"].items()):
        schedule = (
            (RoutineStep(from_hour=0, to_hour=24, location_id=npc["location_id"],
                         activity=_short(clean_text(npc.get("role")), 160)),)
            if npc.get("location_id") else ()
        )
        name = clean_text(npc.get("name")) or npc_id
        goals = tuple(
            NpcGoal(goal_id=f"{_slug(npc_id.rsplit(':', 1)[-1])}-goal-{index + 1}", summary=_short(goal, 300),
                    priority=max(1, 4 - index),
                    beats=(GoalBeat(id=WORD_OF_IT, chance=0.3, after_day=1, rumour=_short(word, 600)),)
                    if (word := goal_rumour(name, goal, secrets)) else ())
            for index, goal in enumerate(_texts(npc.get("goals")))
        )
        if schedule or goals:
            routines.append(NpcRoutine(npc_id=npc_id, schedule=schedule, goals=goals))
    return routines


def _groups_held(canon: Mapping[str, Any], model: Mapping[str, Any]) -> dict[str, str]:
    """The group each person answers for by the lore: its membership rows, a group's members or leader, a person's own."""
    from app.apps.rpg.rules.consequences import group_members

    held = dict(group_members({"world_model": dict(model)}))
    for row in [*_l(canon.get("factions")), *lore_rows(canon, "groups")]:
        leader = clean_text(_d(row).get("leader"))
        if leader:
            held.setdefault(leader, clean_text(_d(row).get("id")))
        for member in _l(_d(row).get("members")):
            if isinstance(member, str):
                held.setdefault(member, clean_text(_d(row).get("id")))
    for row in lore_rows(canon, "characters"):
        if clean_text(row.get("group_id")):
            held.setdefault(clean_text(row.get("id")), clean_text(row.get("group_id")))
    return held


def _confidants(canon: Mapping[str, Any], model: Mapping[str, Any]) -> dict[str, str]:
    """Whom each person would share what they keep with: the first living person of the same place who is their kin or in
    the same group, by id."""
    from app.apps.rpg.foundation.state.kinship import close_kin, minors

    young = minors({"world_model": dict(model)})  # a child is let in on nothing
    held, people = _groups_held(canon, model), {npc: _d(row) for npc, row in _d(model.get("npcs")).items()}
    living = {npc: clean_text(row.get("location_id")) for npc, row in sorted(people.items())
              if row.get("dead") is not True and npc not in young}
    found = {}
    for npc, place in living.items():
        kin = close_kin({"world_model": dict(model)}, npc)
        near = [other for other, where in living.items() if place and where == place and other != npc
                and (other in kin or (held.get(npc) and held.get(npc) == held.get(other)))]
        if near:
            found[npc] = near[0]
    return found


def _with_shared(knowledge: list[NpcKnowledge], confidants: Mapping[str, str]) -> list[NpcKnowledge]:
    """The first thing a person keeps, known to one other too, for at most ``_SHARED_MOST`` people in the order of ids."""
    facts = {row.npc_id: list(row.facts) for row in knowledge}
    kept = {row.npc_id: next((fact for fact in row.facts if fact.shares == "when_trusted"), None) for row in knowledge}
    for npc, fact in [(npc, fact) for npc, fact in sorted(kept.items()) if fact is not None and npc in confidants][:_SHARED_MOST]:
        facts.setdefault(confidants[npc], []).append(fact)
    return [NpcKnowledge(npc_id=npc, facts=tuple(rows)) for npc, rows in facts.items()]


def _knowledge(canon: Mapping[str, Any], model: Mapping[str, Any]) -> list[NpcKnowledge]:
    entities, seen = _entities(canon), evidence_facts(canon)
    knowledge = []
    for row in lore_rows(canon, "characters"):
        npc_id = clean_text(row.get("id"))
        if not npc_id:
            continue
        lore = {**entities.get(npc_id, {}), **row}
        stem = _slug(npc_id.rsplit(":", 1)[-1])
        facts = [
            KnowledgeFact(fact_id=f"{stem}-told-{index + 1}", text=_short(text, 600), shares="freely")
            for index, text in enumerate(_texts(lore.get("public_truth")) + _texts(lore.get("rumors")))
        ]
        facts += [
            KnowledgeFact(fact_id=f"{stem}-kept-{index + 1}", text=_short(text, 600), shares="when_trusted",
                          trust_needed=TRUSTED)
            for index, text in enumerate(_texts(lore.get("secrets")) or _texts(lore.get("hidden_truth")))
        ]
        facts += [KnowledgeFact.model_validate(fact) for fact in seen.get(npc_id, ())]
        if facts:
            knowledge.append(NpcKnowledge(npc_id=npc_id, facts=tuple(facts)))
    return _with_shared(knowledge, _confidants(canon, model))


def _bestiary(canon: Mapping[str, Any]) -> list[CreaturePlay]:
    creatures = []
    masters = {row["master"]["creature"] for row in region_play(canon).values() if row.get("master")}
    for row in lore_rows(canon, "bestiary"):
        creature_id = clean_text(row.get("id"))
        if not creature_id:
            continue
        chosen = {**lore_choices(row), **({"unique": True} if creature_id in masters else {})}
        creatures.append(CreaturePlay(id=creature_id, stats=CreatureStats.model_validate(threat_stats(clean_text(row.get("threat")))),
                                      **{"behaviour": derived_behaviour(row), **chosen}))
    return creatures


def _quests(canon: Mapping[str, Any], places: Mapping[str, Mapping[str, Any]],
            topology: Mapping[str, Any]) -> list[QuestPlay]:
    """Each quest's steps, as launch makes them of its objectives' words; of a quest with none, reach each of its
    places in order, then, when someone gives it, report back to them. A reward whose words leave no doubt what it is
    has its kind (``reward_kinds``); the rest are left to their author, or to a model (``reward_drafting``)."""
    quests = []
    lore = {clean_text(row.get("id")): row for row in lore_rows(canon, "quests")}
    for row in quests_as_played(canon, topology):
        plain = plain_promises(canon, unsaid(_d(lore.get(clean_text(row.get("id"))))))
        row = {**row, **({"promises": [*_l(row.get("promises")), *plain]} if plain else {})}
        if row.get("steps"):
            try:
                quests.append(QuestPlay.model_validate(quest_play_of(row)))
                continue
            except ValidationError:
                pass  # steps the editor can't hold: its places are drafted instead
        quest_id, giver = clean_text(row.get("id")), clean_text(row.get("giver_id") or row.get("quest_giver"))
        locations = [place for place in _texts(row.get("locations")) if place in places]
        steps = [QuestStep(id=f"step-{index + 1}", summary=_short(f"Go to {clean_text(places[place].get('name')) or place}.", 300),
                           ways=(QuestWay(conditions=(QuestCondition(kind="reach", subject=place),)),))
                 for index, place in enumerate(locations[:5])]
        if giver:
            steps.append(QuestStep(id=f"step-{len(steps) + 1}", summary="Report back.",
                                   ways=(QuestWay(conditions=(QuestCondition(kind="talk", subject=giver),)),)))
        if quest_id and steps:
            try:
                quests.append(QuestPlay.model_validate({
                    **{key: row[key] for key in ("promises", "sets") if row.get(key)},
                    "id": quest_id, "giver_id": giver, "steps": tuple(steps)}))
            except ValidationError:
                continue
    return quests


def _brokers(canon: Mapping[str, Any], model: Mapping[str, Any], genre: str) -> tuple[list[dict[str, Any]],
                                                                                   list[dict[str, Any]]]:
    """World Forge's broker for a world that wrote none (guilds-and-fixers.md, 16; Q-310): the genre kit's, kept by
    someone the world's lore places in one of its groups (its membership rows, a group's members or leader, a
    person's own group), at their place, with that membership written beside it. None when the lore grounds no one
    in a group: the checker never assumes one, and launch gives the genre's broker then."""
    groups, people, held = group_ids_of(canon), _d(model.get("npcs")), _groups_held(canon, model)
    found = sorted((group, npc) for npc, group in held.items() if group in groups and npc in people
                   and _d(people[npc]).get("dead") is not True)
    if not found:
        return [], []
    group, keeper = found[0]
    slug = re.sub(r"[^a-z0-9:_.-]+", "-", group.casefold()).strip("-:") or "world"
    row = kit_broker(genre, f"broker:{slug}", group, keeper, clean_text(_d(people[keeper]).get("location_id")))
    try:
        broker = Broker.model_validate(row)
    except ValidationError:
        return [], []
    return ([broker.model_dump(mode="json", exclude_none=True)],
            [{"group_id": broker.group_id, "members": list(broker.keeper_ids)}])


def _watch(canon: Mapping[str, Any], model: Mapping[str, Any], revision: Any,
           world: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Who keeps the peace, for a world whose lore has guards (stealth-and-intrigue.md, 17); none where its roads can't
    be drawn, since a watch keeps a settlement and only the ground says which places are one."""
    from .intrigue_checks import grounded_model

    held = _groups_held(canon, model)
    grounded = grounded_model(revision, world) if guards(canon, model, held) else None
    return [] if grounded is None else draft_watch(canon, grounded, held)


def generate_play_sections(revision: Any, *, start_location_id: str = "", genre: str = "",
                           world: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """A draft of every section from the revision's lore; a section the world already wrote is kept as written. A
    world that wrote no broker is drafted its genre's (``genre``, the world's), when a group of its can keep it.
    ``world``: the world's own row, whose adopted map its places' ground is read from."""
    canon = dict(getattr(revision, "canon", None) or {})
    written = play_sections_document(canon)
    authored = set(parse_play_sections(canon)[0].authored)
    model = session_world_model(revision, SimpleNamespace(starting_location_id=start_location_id))
    places = {clean_text(row.get("id")): row for row in without_hidden(
        lore_location_rows(canon, dict(getattr(revision, "topology", None) or {})))}
    draft = {
        "economy": written["economy"] if "economy" in authored
        else {**written["economy"],  # its own money, and what its settlements are to its trade
              "providers": [row.model_dump(mode="json", exclude_none=True) for row in _economy(canon, model)]},
        "routines": written["routines"] if "routines" in authored
        else [row.model_dump(mode="json", exclude_none=True) for row in _routines(model, list(secrets_held(canon)))],
        "knowledge": written["knowledge"] if "knowledge" in authored
        else [row.model_dump(mode="json", exclude_none=True) for row in _knowledge(canon, model)],
        "pressures": written["pressures"] if "pressures" in authored
        else [row.model_dump(mode="json", exclude_none=True) for row in world_pressures(canon)],
        "bestiary": written["bestiary"] if "bestiary" in authored
        else [row.model_dump(mode="json", exclude_none=True) for row in _bestiary(canon)],
        "quests": written["quests"] if "quests" in authored
        else [row.model_dump(mode="json", exclude_none=True) for row in _quests(canon, places, _d(getattr(revision, "topology", None)))],
    }
    # the world's brokers of paid work as written; none written, World Forge drafts its genre's (Q-310)
    brokers, members = (written["brokers"], []) if written["brokers"] else _brokers(canon, model, genre)
    draft["brokers"] = brokers
    draft["budgets"] = written["budgets"]  # as written; nothing drafts them
    draft["games"] = written["games"]  # as written, or as World Forge named them; none: dice (leisure.md, 2.1)
    draft["watch"] = written["watch"] if "watch" in authored else _watch(canon, model, revision, world or {"genre": genre})
    # who answers for which group as written (a broker's people among them), and the drafted broker's keeper
    draft["group_members"] = [*written["group_members"], *members]
    # what its facts do, as written: a quest or an old story may set one that only these read
    draft["fact_effects"] = written["fact_effects"]
    era = era_of({**canon, "genre": genre or canon.get("genre")})
    # its words for word as written; none written, World Forge drafts its era's (news-and-reputation.md, 12)
    draft["word"] = written["word"] if "word" in authored else era_words(era)
    # its recipes and trades as written; none written, its era's words for the trades and no recipe (professions.md, 11)
    if "professions" in authored or trade_words(era):
        draft["professions"] = written.get("professions") or {"trade_words": trade_words(era)}
    return PlaySectionsDraft.model_validate(draft).model_dump(mode="json", exclude_none=True)


__all__ = ["generate_play_sections"]

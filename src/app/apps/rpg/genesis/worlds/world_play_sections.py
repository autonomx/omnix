"""What a world says about how it plays: its economy, its people's routines and knowledge, its pressures, how its
creatures fight and how its quests are done (RQ-2.0).

These are optional sections of a world revision's canon. A world that has them is played as its
author wrote it; one that does not is played from what launch infers from its lore
(``published_world_setup``), and the world model records which ("authored" or "derived") so
launch readiness can say so.

- ``canon.economy.providers``: who sells what, at what price and stock, and what they buy back.
- ``canon.routines``: each named person's day (where they are, hour by hour) and goals, with the beats by which they
  pursue them (EV-4).
- ``canon.knowledge``: what each person knows, and on what terms they share it.
- ``canon.pressures``: the forces the world's clock moves (a threat, a shortage, a feud).
- ``canon.bestiary[*]``: optional fighting numbers, behaviour and loot beside threat and weakness.
- ``canon.quests[*]``: optional steps (what doing it takes, stage by stage, with its branches, and the facts each way
  leaves: ``sets``), who gives it and its deadline, the facts it ``requires`` or ``forbids`` to be offered and those its
  completion ``sets``, and what each of its rewards is (``promises``), beside its title and objective. A quest without steps is done by reaching its places
  (``rules/quest/arrival.py``); one with them, as ``rules/quest/progress.py`` judges them.

- ``canon.fact_effects``: what the world's facts change (evolution roadmap EV-1, ``rules/consequences.py``): each a
  condition on facts and one effect (a price, an offer given free once, a seller closed, a place's line, a group's
  standing, a quest opened or closed, who a person is moved one step).
- ``canon.deed_facts``: the facts the hero's deeds outside a quest leave (delayed-consequences.md, 5; ``rules/deeds.py``):
  each a deed of a closed list, whom it is done to, and its ``sets``.
- ``canon.texts`` and ``canon.old_stories``: its written words, by id, and what happened long ago in its places
  (finds-and-old-stories.md, 3 and 4; ``rules/finds.py``).
- ``canon.group_members``: who answers for each group, where the lore does not say.
- ``canon.budgets``: the level budgets (EV-2, ``rules/budgets.py``): a row per level, of what a hero of it should meet,
  carry and earn; a level the world leaves out is played from the derived row.

Older bundles carry none of these and import as before; the sections ride inside canon, so a
bundle that has them needs no new bundle version.

A world of the library is written in the world editor (RQ-4.1): its author's sections are a draft kept with the
world (``play_section_authoring``) that each publication writes into the new revision's canon
(``with_play_sections``). People, places, items, quests and creatures are the world's own as launch reads them
(``lore_sections.lore_rows``: the section where the world wrote one, else the entities of its kinds).
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any, Literal, Mapping

from pydantic import BaseModel, Field, ValidationError, model_validator

from app.apps.rpg.rules.belief.world import checked, release_findings
from app.apps.rpg.rules.budgets import LevelBudget
from app.apps.rpg.rules.action_points import FOE_LEAST, FOE_MOST
from app.apps.rpg.rules.contracts import ANYONE, CHECK_KINDS
from app.apps.rpg.rules.creature_kinds import Archetype, Kind
from app.apps.rpg.rules.ecology import Group, SiteKind, Terrain

from .lore_sections import lore_location_rows, lore_rows
from .play_sections_finds import OldStory, PlaceFinds, WrittenText
from .play_sections_groups import (
    _word_dump, Broker, ConductLabel, ECONOMY_GROUPS, EconomyFair, EconomySettlement, GroupMembers, Watch, WordWords,
)
from .play_sections_leisure import WorldGame
from .play_sections_people import (
    _CONDITION_KINDS as _CONDITION_KINDS, _FACT_ID, _Section, DeedFacts, EconomyLaw, FactWrite as FactWrite,
    GoalBeat as GoalBeat, KnowledgeFact, NAMES_PRICES, NpcGoal, NpcKnowledge, NpcRoutine,
    PressureLever as PressureLever, Price as Price, ProviderEconomy, QuestCondition, RoutineStep, ShopOffer,
    sleep_state as sleep_state, WorldCurrency, WorldPressure,
)
from .play_sections_professions import Professions
from .play_sections_nature import SeasonalGrounds
from .play_sections_quests import (
    _attacks_hold, BestiaryPlay, CharacterEffect as CharacterEffect, CreatureAttack, CreatureHarm, CreaturePhase,
    CreaturePower, CreatureStats, FactEffect, LevelRange, LootDrop, Moves, Pace, PowerSource, QuestPlay, QuestStep,
    QuestWay, Reach, Size, Tactics,
)
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping
from app.apps.rpg.foundation.safe_values import items_list as _rows
from app.apps.rpg.rules.environment.calendar import CalendarError, world_calendar
from app.apps.rpg.rules.illness_kits import checked as illnesses_checked
from app.apps.rpg.rules.interactions import ammunition

SECTIONS = ("economy", "routines", "knowledge", "pressures", "bestiary", "quests", "fact_effects", "deed_facts",
            "group_members", "budgets", "place_works")


class WorldPlaySections(_Section):
    currency: WorldCurrency | None = None
    providers: tuple[ProviderEconomy, ...] = ()
    laws: tuple[EconomyLaw, ...] = ()
    seasonal: tuple[str, ...] | None = None  # the groups made by the seasons; None: the genre's default
    fairs: tuple[EconomyFair, ...] | None = None  # None: two a year in each city
    settlements: tuple[EconomySettlement, ...] = ()  # each place's class and wares; the rest as their size makes them
    routines: tuple[NpcRoutine, ...] = ()
    knowledge: tuple[NpcKnowledge, ...] = ()
    pressures: tuple[WorldPressure, ...] = ()
    bestiary: tuple[BestiaryPlay, ...] = ()
    quests: tuple[QuestPlay, ...] = ()
    fact_effects: tuple[FactEffect, ...] = ()
    deed_facts: tuple[DeedFacts, ...] = ()
    group_members: tuple[GroupMembers, ...] = ()
    budgets: tuple[LevelBudget, ...] = ()
    watch: tuple[Watch, ...] = ()
    brokers: tuple[Broker, ...] = ()  # brokers of paid work (guilds-and-fixers.md, 4)
    games: tuple[WorldGame, ...] = ()  # what its people play (leisure.md, 2.1); none: dice
    travel: dict[str, Any] | None = None  # its era, rides and lines (travel-modes.md, 3), checked by rules/lines.py
    word: WordWords | None = None  # its words for word (news-and-reputation.md, 12)
    conduct: ConductLabel | None = None  # its own scale for the hero's conduct (conduct-and-character.md, 5)
    belief: dict[str, Any] | None = None  # its creeds and cultures (belief-and-culture.md, 13), checked by rules/belief
    illnesses: dict[str, Any] | None = None  # its kinds of illness in its words (disease-and-medicine.md, 13), by kind
    place_works: dict[str, Any] | None = None  # its buildings and public works (building-and-places.md, 12)
    professions: Professions = Field(default_factory=Professions)  # its recipes, what its ground gives, its words for trades (professions.md, 11)
    texts: dict[str, WrittenText] = Field(default_factory=dict)  # its written words (finds-and-old-stories.md, 3.1)
    old_stories: tuple[OldStory, ...] = ()  # what happened long ago in its places (4.1)
    place_finds: tuple[PlaceFinds, ...] = ()  # what else can be searched and read in them (10)
    authored: tuple[str, ...] = ()


def _error_code(error: ValidationError) -> str:
    errors = error.errors()
    first: Mapping[str, Any] = errors[0] if errors else {}
    location = ".".join(str(part) for part in first.get("loc") or ())
    message = str(first.get("msg") or "invalid").removeprefix("Value error, ")
    return f"{location}:{message}" if location else message


BESTIARY_PLAY = ("stats", "behaviour", "loot", "resists", "harm", "phases", "no_escape", "recovers", "weakness_effect",
                 "terrains", "site_kinds", "regions", "unique", "encounter_weight", "group", "companions", "kind",
                 "archetype", "levels", "family", "rank", "champion_names",
                 "signature", "entrance", "points", "attacks", "powers", "power_user", "ammunition", "carries",
                 "moves", "tactics", "size", "reach", "pace", "grounds", "follows", "tame", "diet", "large", "price_meals",
                 "bred")
_QUEST_PLAY = ("steps", "giver_id", "deadline_hours", "sets", "requires", "forbids", "promises")


_SAID_OF_REWARDS = ("promises", "sets")  # what World Forge says of a quest's rewards without writing how it is played


def _quest_plays(row: Mapping[str, Any]) -> bool:
    return any(row.get(key) for key in _QUEST_PLAY)


def _edits_as_a_section(row: Mapping[str, Any]) -> bool:
    """Whether a canon quest's play fields read as the section (else the editor cannot show them)."""
    from .quest_play_fields import quest_play_of


    try:
        QuestPlay.model_validate(quest_play_of(row))
    except ValidationError:
        return False
    return True


def plays(row: Any) -> bool:
    """A bestiary row that says anything of how its creature plays, beside its lore."""
    return isinstance(row, Mapping) and any(row.get(key) for key in BESTIARY_PLAY)


def parse_play_sections(canon: Mapping[str, Any]) -> tuple[WorldPlaySections, tuple[str, ...]]:
    """The world's play sections and what is wrong with them (``play_section_invalid:...``); absent ones are empty."""
    from .quest_play_fields import quest_play_of


    canon = _mapping(canon)
    findings: list[str] = []
    parsed: dict[str, Any] = {}
    authored: list[str] = []

    def parse(section: str, model: type[BaseModel], rows: list[Any]) -> tuple[Any, ...]:
        result = []
        for index, row in enumerate(rows):
            try:
                result.append(model.model_validate(row))
            except ValidationError as error:
                findings.append(f"play_section_invalid:{section}[{index}]:{_error_code(error)}")
        return tuple(result)

    currency = _mapping(canon.get("economy")).get("currency")
    if isinstance(currency, Mapping) and "units" in currency:  # the lore's words about money are no section
        try:
            parsed["currency"] = WorldCurrency.model_validate(currency)
            authored.append("currency")
        except ValidationError as error:
            findings.append(f"play_section_invalid:economy.currency:{_error_code(error)}")
    providers = _rows(_mapping(canon.get("economy")).get("providers"))
    if providers:
        parsed["providers"] = parse("economy.providers", ProviderEconomy, providers)
        authored.append("economy")
    laws = _rows(_mapping(canon.get("economy")).get("laws"))
    if laws:
        parsed["laws"] = parse("economy.laws", EconomyLaw, laws)
    seasonal = _mapping(canon.get("economy")).get("seasonal")
    if isinstance(seasonal, list):  # world-economy.md, 11: [] is a world without seasons
        unknown = [str(group) for group in seasonal if str(group) not in ECONOMY_GROUPS]
        findings += [f"play_section_invalid:economy.seasonal:{group[:40]}" for group in unknown]
        parsed["seasonal"] = tuple(str(group) for group in seasonal if str(group) in ECONOMY_GROUPS)
    fairs = _mapping(canon.get("economy")).get("fairs")
    if isinstance(fairs, list):
        parsed["fairs"] = parse("economy.fairs", EconomyFair, _rows(fairs))
    settled = _rows(_mapping(canon.get("economy")).get("settlements"))
    if settled:
        parsed["settlements"] = parse("economy.settlements", EconomySettlement, settled)
    for section, model in (("routines", NpcRoutine), ("knowledge", NpcKnowledge), ("pressures", WorldPressure)):
        rows = _rows(canon.get(section))
        if rows:
            parsed[section] = parse(section, model, rows)
            authored.append(section)
    bestiary = [row for row in _rows(canon.get("bestiary")) if isinstance(row, Mapping)]
    parsed["bestiary"] = parse("bestiary", BestiaryPlay, bestiary)
    if any(plays(row) for row in bestiary):
        authored.append("bestiary")
    quests = [quest_play_of(row) for row in _rows(canon.get("quests")) if isinstance(row, Mapping) and _quest_plays(row)]
    if quests:
        parsed["quests"] = parse("quests", QuestPlay, quests)
        if any(row.get(key) for row in _rows(canon.get("quests")) for key in _QUEST_PLAY if key not in _SAID_OF_REWARDS):
            authored.append("quests")
    for section, section_model in (("fact_effects", FactEffect), ("deed_facts", DeedFacts),
                                   ("group_members", GroupMembers), ("budgets", LevelBudget),
                                   ("watch", Watch), ("brokers", Broker), ("games", WorldGame), ("old_stories", OldStory),
                                   ("place_finds", PlaceFinds)):
        rows = _rows(canon.get(section))
        if rows:
            parsed[section] = parse(section, section_model, rows)
            authored.append(section)
    texts: dict[str, WrittenText] = {}
    for text_id, text in _mapping(canon.get("texts")).items():
        try:
            texts[str(text_id)] = WrittenText.model_validate(text)
        except ValidationError as error:
            findings.append(f"play_section_invalid:texts[{text_id}]:{_error_code(error)}")
    if texts:
        parsed["texts"] = texts
        authored.append("texts")
    travel = canon.get("travel")
    if isinstance(travel, Mapping) and travel:
        parsed["travel"] = dict(travel)
        authored.append("travel")
    word = canon.get("word")
    if isinstance(word, Mapping) and word:
        try:
            parsed["word"] = WordWords.model_validate(dict(word))
            authored.append("word")
        except ValidationError as error:
            findings.append(f"play_section_invalid:word:{_error_code(error)}")
    conduct = canon.get("conduct")
    if isinstance(conduct, Mapping) and conduct:
        try:
            parsed["conduct"] = ConductLabel.model_validate(dict(conduct))
            authored.append("conduct")
        except ValidationError as error:
            findings.append(f"play_section_invalid:conduct:{_error_code(error)}")
    professions = canon.get("professions")
    if professions:  # recipes, special materials, what places give, finds and words (professions.md, section 11)
        try:
            parsed["professions"] = Professions.model_validate(professions)
            authored.append("professions")
        except ValidationError as error:
            findings.append(f"play_section_invalid:professions:{_error_code(error)}")
    belief = canon.get("belief")
    if isinstance(belief, Mapping) and belief:  # creeds and cultures (belief-and-culture.md, sections 3, 5.2, 13)
        parsed["belief"] = dict(belief)  # checked against the world's places by ``play_section_findings``
        authored.append("belief")
    illnesses = canon.get("illnesses")
    if illnesses:  # checked by ``play_section_findings``, with the kits' own rule
        parsed["illnesses"] = dict(_mapping(illnesses))
        authored.append("illnesses")
    place_works = canon.get("place_works")
    if place_works:  # checked against the world's grounded places by ``semantic_validation``
        parsed["place_works"] = dict(_mapping(place_works))
        authored.append("place_works")
    return WorldPlaySections(**parsed, authored=tuple(authored)), tuple(findings)


def belief_findings(canon: Mapping[str, Any], *, location_ids: Iterable[str] = (),
                    region_ids: Iterable[str] = (), notes: bool = False) -> list[str]:
    """What is wrong with a world's ``belief`` block, read against its own calendar, its places (its lore's, and
    ``location_ids``: a world's topology's) and its regions. ``notes``: what a release reports without refusing
    instead (a creed with no observance place, section 13)."""
    try:
        calendar = world_calendar(_mapping(canon).get("calendar"))
    except CalendarError:
        calendar = {}
    locations = {str(row.get("id") or ""): row for row in lore_location_rows(canon, {}) if row.get("id")}
    locations.update({str(place): {} for place in location_ids if str(place) and str(place) not in locations})
    regions = ({str(row.get("id") or "") for row in lore_rows(canon, "regions")} | {str(item) for item in region_ids}) - {""}
    cleaned, refused = checked(_mapping(canon).get("belief"), calendar=calendar, locations=locations, regions=regions)
    return release_findings(cleaned) if notes else refused


def _ids(canon: Mapping[str, Any], section: str) -> set[str]:
    return {str(row.get("id") or "") for row in lore_rows(canon, section)} - {""}


def group_ids_of(canon: Mapping[str, Any]) -> set[str]:
    """The groups a world has: its lore's groups and its ``factions`` rows."""
    return (_ids(canon, "groups") | {str(_mapping(row).get("id") or "") for row in _rows(canon.get("factions"))}) - {""}


def play_section_findings(
    canon: Mapping[str, Any],
    *,
    location_ids: set[str],
    region_ids: set[str],
    locations: Iterable[Mapping[str, Any]] = (),
    barred: Iterable[str] | None = None,
    permits: Iterable[str] | None = None,
) -> tuple[str, ...]:
    """Release findings: invalid sections, and authored references to people, places or items the world lacks.
    ``barred``: the places nobody may enter uninvited, where the caller has the ground a launch gives them. ``permits``:
    what its roads and lines ask of whoever takes them, where the caller has those."""
    from .play_section_checks import broker_findings, creature_findings, gear_findings, layer_findings, people_findings
    from .nature_checks import nature_findings
    from .play_section_later import later_findings
    from .promise_checks import promise_findings
    from .find_checks import find_findings
    from .leisure_checks import leisure_findings
    from .profession_checks import profession_findings

    sections, findings = parse_play_sections(canon)
    canon = _mapping(canon)
    npc_ids = _ids(canon, "characters")
    item_ids = _ids(canon, "items")

    wares = item_ids | set(ammunition.definitions({"gear_words": _mapping(canon.get("gear_words"))}))  # and shots, by type
    unknown: list[str] = []

    def place(section: str, location_id: str) -> None:
        if location_id and location_id not in location_ids:
            unknown.append(f"play_section_unknown_place:{section}:{location_id}")

    for provider in sections.providers:
        if provider.provider_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:economy:{provider.provider_id}")
        place("economy", provider.location_id)
        for offer in provider.sells:
            if offer.item_id and offer.item_id not in wares:
                unknown.append(f"play_section_unknown_item:economy:{offer.item_id}")
    for routine in sections.routines:
        if routine.npc_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:routines:{routine.npc_id}")
        for step in routine.schedule:
            place("routines", step.location_id)
        for goal in routine.goals:
            place("routines", goal.location_id)
            for beat in goal.beats:
                place("routines", beat.visited)
                place("routines", beat.move.location if beat.move is not None else "")
                for told_at in beat.told_at:
                    place("routines", told_at)
    for knowledge in sections.knowledge:
        if knowledge.npc_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:knowledge:{knowledge.npc_id}")
    creature_ids = _ids(canon, "bestiary")
    quest_ids = _ids(canon, "quests")
    for pressure in sections.pressures:
        if pressure.region_id not in region_ids and pressure.region_id not in location_ids:
            unknown.append(f"play_section_unknown_place:pressures:{pressure.region_id}")
        for lever in pressure.levers:
            kind, _, subject = lever.action.partition(":")
            if kind != "fact" and subject not in (creature_ids if kind == "defeat" else quest_ids):
                unknown.append(f"play_section_unknown_lever:pressures:{lever.action}")
    for creature in sections.bestiary:
        for drop in creature.loot:
            if drop.item_id not in item_ids:
                unknown.append(f"play_section_unknown_item:bestiary:{drop.item_id}")
    unknown += gear_findings(canon, sections)
    unknown += creature_findings(canon, sections)
    unknown += nature_findings(sections, creature_ids=creature_ids, region_ids=region_ids)
    known = {"reach": (location_ids, "place"), "talk": (npc_ids, "person"), "hold": (item_ids, "item"),
             "defeat": (creature_ids, "creature"), "companion": (npc_ids | {ANYONE}, "person"),
             "check": (set(CHECK_KINDS), "check"), "give": (item_ids, "item"), "regard": (npc_ids, "person"), "freed": (npc_ids, "person"),
             "member": ({broker.id for broker in sections.brokers}, "broker")}
    group_ids = group_ids_of(canon)
    # The pressures it plays: its section's, else its lore's and its roads' (published_pressures.py).
    from .published_pressures import world_pressures

    pressure_ids = {pressure.pressure_id for pressure in sections.pressures or world_pressures(canon)}
    for effect in sections.fact_effects:
        seller = next((getattr(effect, kind).provider for kind in ("price", "waive", "closes")
                       if getattr(effect, kind) is not None and getattr(effect, kind).provider), "")
        if seller and seller not in npc_ids:
            unknown.append(f"play_section_unknown_person:fact_effects:{seller}")
        if effect.price is not None and effect.price.region and effect.price.region not in region_ids:
            unknown.append(f"play_section_unknown_place:fact_effects:{effect.price.region}")
        if effect.place is not None:
            place("fact_effects", effect.place.location)
        if effect.whereabouts is not None:
            place("fact_effects", effect.whereabouts.location)
            if effect.whereabouts.npc not in npc_ids:
                unknown.append(f"play_section_unknown_person:fact_effects:{effect.whereabouts.npc}")
        if effect.character is not None and effect.character.npc not in npc_ids:
            unknown.append(f"play_section_unknown_person:fact_effects:{effect.character.npc}")
        if effect.standing is not None and effect.standing.group not in group_ids:
            unknown.append(f"play_section_unknown_group:fact_effects:{effect.standing.group}")
        if effect.pressure is not None and effect.pressure.id not in pressure_ids:
            unknown.append(f"play_section_unknown_pressure:fact_effects:{effect.pressure.id}")
        if effect.quest is not None and (effect.quest.opens or effect.quest.closes) not in quest_ids:
            unknown.append(f"play_section_unknown_quest:fact_effects:{effect.quest.opens or effect.quest.closes}")
    for members in sections.group_members:
        if members.group_id not in group_ids:
            unknown.append(f"play_section_unknown_group:group_members:{members.group_id}")
        unknown += [f"play_section_unknown_person:group_members:{npc}" for npc in members.members if npc not in npc_ids]
    for watch in sections.watch:
        place("watch", watch.location_id)
        for named in filter(None, (watch.jail_id, watch.court_id)):
            place("watch", named)
        unknown += [f"play_section_unknown_person:watch:{npc}" for npc in watch.npc_ids if npc not in npc_ids]
        if watch.group_id and watch.group_id not in group_ids:
            unknown.append(f"play_section_unknown_group:watch:{watch.group_id}")
    unknown += people_findings(canon, sections, npc_ids=npc_ids, item_ids=item_ids, group_ids=group_ids,
                                location_ids=location_ids)
    unknown += profession_findings(canon, sections, location_ids=location_ids)
    unknown += leisure_findings(canon, sections, location_ids=location_ids)
    unknown += broker_findings(sections, known=known, npc_ids=npc_ids, group_ids=group_ids, place=place)
    for quest in sections.quests:
        if quest.id not in quest_ids:
            unknown.append(f"play_section_unknown_quest:quests:{quest.id}")
        if quest.giver_id and quest.giver_id not in npc_ids:
            unknown.append(f"play_section_unknown_person:quests:{quest.giver_id}")
        for quest_step in quest.steps:
            for condition in (condition for way in quest_step.ways for condition in way.conditions):
                ids, what = known.get(condition.kind, (None, ""))
                if ids is not None and condition.subject not in ids:
                    unknown.append(f"play_section_unknown_{what}:quests:{condition.subject}")
                if condition.target and condition.target not in npc_ids | location_ids | item_ids | creature_ids:
                    unknown.append(f"play_section_unknown_target:quests:{condition.target}")
                if condition.kind == "give" and condition.target and condition.target not in npc_ids:
                    unknown.append(f"play_section_unknown_person:quests:{condition.target}")
                if condition.kind == "fact" and not re.match(_FACT_ID, condition.subject):
                    unknown.append(f"play_section_bad_fact:quests:{condition.subject}")
    # the places' spots, and the quests that are questions with layers (deep-quests.md, sections 2 and 5)
    unknown += layer_findings(canon, locations, npc_ids=npc_ids, location_ids=location_ids)
    # what the quests' rewards are (after-hollowmere-plan.md, 5)
    unknown += promise_findings(canon, sections, npc_ids=npc_ids, location_ids=location_ids, item_ids=item_ids,
                                group_ids=group_ids, permits=None if permits is None else frozenset(permits))
    # its written words and its old stories (finds-and-old-stories.md, section 10)
    unknown += find_findings(canon, sections, list(locations), barred=None if barred is None else frozenset(barred))
    unknown += later_findings(canon, sections, npc_ids=npc_ids, location_ids=location_ids)
    # creeds and cultures (belief-and-culture.md, sections 3, 5.2, 13)
    unknown += [f"play_section_invalid:belief:{finding.removeprefix('belief_invalid:')}"
                for finding in belief_findings(canon, location_ids=location_ids, region_ids=region_ids)]

    unknown += [f"play_section_invalid:illnesses:{problem}" for problem in illnesses_checked(canon.get("illnesses"))[1]]
    return tuple(sorted(set((*findings, *unknown))))


def _wanted_by_ok(value: Any, sections: WorldPlaySections) -> bool:
    """A person's ``wanted_by``: a law with a watch row (``faction:<group>``), a reward of 1 to 500 meals, and
    whether only alive will do."""
    if not isinstance(value, Mapping):
        return False
    laws = {f"faction:{row.group_id}" for row in sections.watch if row.group_id}
    reward = value.get("reward_meals")
    return (value.get("law_id") in laws and isinstance(reward, int) and not isinstance(reward, bool)
            and 1 <= reward <= 500 and isinstance(value.get("alive_only", True), bool))


def authorship(sections: WorldPlaySections) -> dict[str, str]:
    """Each section's source for launch readiness: ``authored`` by the world, or ``derived`` from its lore."""
    return {section: ("authored" if section in sections.authored else "derived") for section in SECTIONS}


class EconomyDraft(_Section):
    currency: WorldCurrency | None = None
    providers: tuple[ProviderEconomy, ...] = ()
    # What its settlements are to its trade (world-economy.md, 25); None leaves the canon's, empty removes them.
    settlements: tuple[EconomySettlement, ...] | None = None


class CreaturePlay(_Section):
    """How one of the world's creatures fights; a field left out is taken from its lore."""

    id: str = Field(min_length=1)
    stats: CreatureStats | None = None
    behaviour: Literal["fights", "flees_when_hurt", "calls_allies", "guards", "ambushes"] | None = None
    resists: tuple[str, ...] = ()  # what blunts its hurt: a weapon's material ("plain steel"; EV-2)
    harm: CreatureHarm | None = None  # how it stands to each kind of harm, and what it is (powers.md, 4)
    phases: tuple[CreaturePhase, ...] = Field(default=(), max_length=4)
    no_escape: bool = False  # a fight with it cannot be broken away from (a finale's)
    recovers: float | None = Field(default=None, ge=0, le=1)  # the share of its lost health it regains when left
    weakness_effect: Literal["stun", "damage", "morale"] | None = None  # what using its weakness does
    loot: tuple[LootDrop, ...] = ()
    terrains: tuple[Terrain, ...] = ()  # where it lives (enemies.md, 2)
    site_kinds: tuple[SiteKind, ...] = ()
    regions: tuple[str, ...] = ()
    unique: bool = False
    encounter_weight: Literal[1, 3, 6, 10] | None = None  # how common, its company (enemies.md, 3 and 12)
    group: Group | None = None
    companions: tuple[str, ...] = ()
    kind: Kind | None = None  # what it is, how it fights, its levels (enemies.md, 6 and 7)
    archetype: Archetype | None = None
    levels: LevelRange | None = None
    family: str = Field(default="", max_length=80)  # its family, its rank in it, its champions' names (8)
    rank: Literal["young", "normal", "elder", "alpha"] | None = None
    champion_names: tuple[str, ...] = Field(default=(), max_length=12)
    signature: str = Field(default="", max_length=120)  # a boss's signature item and entrance line (section 10)
    entrance: str = Field(default="", max_length=300)
    points: int | None = Field(default=None, ge=FOE_LEAST, le=FOE_MOST)  # its points and attacks (action-points.md, 6)
    attacks: tuple[CreatureAttack, ...] = Field(default=(), max_length=6)
    powers: tuple[CreaturePower, ...] = Field(default=(), max_length=4)  # its powers, or the source it has one of
    power_user: PowerSource | None = None
    ammunition: str = Field(default="", max_length=80)  # the shots it may leave (ammunition.md, 6)
    carries: Literal["bite", "none"] | None = None  # what its bite may give (disease-and-medicine.md, 13)
    moves: Moves | None = None  # how it fights on the map (fight-tactics.md, 6 and 9)
    tactics: Tactics | None = None
    size: Size | None = None
    reach: Reach | None = None
    pace: Pace | None = None
    grounds: tuple[SeasonalGrounds, ...] = Field(default=(), max_length=6)  # where it goes, and with whom (living-nature.md)
    follows: str = Field(default="", max_length=120)
    tame: bool | None = None  # whether it can be won with food, whatever its kind (living-nature.md, 5 and 9)
    diet: Literal["meat", "plants", "both"] | None = None  # what it eats, and whether it eats as a large one does
    large: bool = False
    price_meals: int | None = Field(default=None, ge=1, le=500)  # sellers of animals have it, at so many meals
    bred: bool = False  # kept and sold only: never met in the wild

    @model_validator(mode="after")
    def _attacks(self) -> "CreaturePlay":
        _attacks_hold(self.points, self.attacks, self.powers)
        return self


class PlaySectionsDraft(_Section):
    """What a world's author wrote of how it plays, as the world editor keeps it. Once saved it is the whole of
    it: a section left empty is played from the world's lore."""

    economy: EconomyDraft = EconomyDraft()
    routines: tuple[NpcRoutine, ...] = ()
    knowledge: tuple[NpcKnowledge, ...] = ()
    pressures: tuple[WorldPressure, ...] = ()
    bestiary: tuple[CreaturePlay, ...] = ()
    # None: a draft saved before quests were a section, which leaves the canon's quests as they are.
    quests: tuple[QuestPlay, ...] | None = None
    fact_effects: tuple[FactEffect, ...] = ()
    group_members: tuple[GroupMembers, ...] = ()
    budgets: tuple[LevelBudget, ...] = ()
    watch: tuple[Watch, ...] = ()  # who keeps the peace, and under which law (crime-and-law.md, section 3)
    # None: a draft saved before deeds were a section, which leaves the canon's as they are.
    deed_facts: tuple[DeedFacts, ...] | None = None
    # None: a draft saved before brokers were a section, which leaves the canon's brokers as they are.
    brokers: tuple[Broker, ...] | None = None
    # None: a draft saved before games were a section, which leaves the canon's as they are (leisure.md, 6).
    games: tuple[WorldGame, ...] | None = None
    # Its era, rides and lines (travel-modes.md, sections 3 and 4); None leaves the canon's as they are.
    travel: dict[str, Any] | None = None
    # Its words for word (news-and-reputation.md, 12); None leaves the canon's as they are, empty removes them.
    word: WordWords | None = None
    # Its own scale for the hero's conduct (conduct-and-character.md, 5); None leaves the canon's.
    conduct: ConductLabel | None = None
    # Its creeds, cultures and places' shares (belief-and-culture.md, 13); None leaves the canon's, empty removes them.
    belief: dict[str, Any] | None = None
    # Its illnesses in its own words, by kind (disease-and-medicine.md, 13); None leaves the canon's, empty removes them.
    illnesses: dict[str, Any] | None = None
    # Its buildings and public works (building-and-places.md, 12); None leaves the canon's, empty removes them.
    place_works: dict[str, Any] | None = None
    # Its recipes and its trades (professions.md, 11); None leaves the canon's as they are, empty removes them.
    professions: Professions | None = None
    # Its written words and old stories (finds-and-old-stories.md, 10); None leaves the canon's, empty removes them.
    texts: dict[str, WrittenText] | None = None
    old_stories: tuple[OldStory, ...] | None = None
    place_finds: tuple[PlaceFinds, ...] | None = None


def draft_findings(document: Any) -> tuple[PlaySectionsDraft | None, tuple[str, ...]]:
    """The draft, or what is wrong with it (``play_section_invalid:<where>:<why>``, one per error)."""
    try:
        return PlaySectionsDraft.model_validate(document), ()
    except ValidationError as error:
        findings = []
        for detail in error.errors():
            location = ".".join(str(part) for part in detail.get("loc") or ())
            message = str(detail.get("msg") or "invalid").removeprefix("Value error, ")
            findings.append(f"play_section_invalid:{location}:{message}")
        return None, tuple(findings)


def _dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json", exclude_none=True)


def play_sections_document(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The sections a revision's canon carries, as the editor's draft (the rows that are valid)."""
    sections, _findings = parse_play_sections(canon)
    creatures = []
    for row in _rows(_mapping(canon).get("bestiary")):
        if plays(row):
            candidate = {key: row[key] for key in ("id", *BESTIARY_PLAY) if row.get(key)}
            try:
                creatures.append(_dump(CreaturePlay.model_validate(candidate)))
            except ValidationError:
                continue
    return {
        "economy": {**({"currency": _dump(sections.currency)} if sections.currency else {}),
                    "providers": [_dump(row) for row in sections.providers],
                    **({"settlements": [_dump(row) for row in sections.settlements]} if sections.settlements else {})},
        "routines": [_dump(row) for row in sections.routines],
        "knowledge": [_dump(row) for row in sections.knowledge],
        "pressures": [_dump(row) for row in sections.pressures],
        "bestiary": creatures,
        "quests": [_dump(row) for row in sections.quests],
        "fact_effects": [_dump(row) for row in sections.fact_effects],
        **({"deed_facts": [_dump(row) for row in sections.deed_facts]} if sections.deed_facts else {}),
        "group_members": [_dump(row) for row in sections.group_members],
        "budgets": [_dump(row) for row in sections.budgets],
        "watch": [_dump(row) for row in sections.watch],
        "brokers": [_dump(row) for row in sections.brokers],
        "games": [row.kept() for row in sections.games],
        **({"travel": dict(sections.travel)} if sections.travel else {}),
        **({"word": _word_dump(sections.word)} if sections.word else {}),
        **({"conduct": _dump(sections.conduct)} if sections.conduct else {}),
        **({"belief": dict(sections.belief)} if sections.belief else {}),
        **({"illnesses": dict(sections.illnesses)} if sections.illnesses else {}),
        **({"place_works": dict(sections.place_works)} if sections.place_works else {}),
        **({"professions": sections.professions.kept()} if sections.professions.written() else {}),
        **({"texts": {text_id: _dump(text) for text_id, text in sections.texts.items()}} if sections.texts else {}),
        **({"old_stories": [_dump(row) for row in sections.old_stories]} if sections.old_stories else {}),
        **({"place_finds": [_dump(row) for row in sections.place_finds]} if sections.place_finds else {}),
    }


def with_play_sections(canon: Mapping[str, Any], draft: PlaySectionsDraft) -> dict[str, Any]:
    """``canon`` with the author's sections in place of its own: a section the draft leaves empty is removed (played
    from the lore), and each creature keeps its lore with the draft's numbers, behaviour and loot beside it."""
    from .play_section_checks import kept_broker_members
    from .quest_play_fields import quest_canon_fields

    canon = dict(canon)
    kept_members = kept_broker_members(canon, draft)
    economy = {key: value for key, value in _mapping(canon.get("economy")).items()
               if key != "providers" and not (key == "currency" and isinstance(value, Mapping) and "units" in value)}
    if draft.economy.currency is not None:
        economy["currency"] = _dump(draft.economy.currency)
    if draft.economy.providers:
        economy["providers"] = [_dump(row) for row in draft.economy.providers]
    if draft.economy.settlements is not None:
        economy.pop("settlements", None)
        if draft.economy.settlements:
            economy["settlements"] = [_dump(row) for row in draft.economy.settlements]
    if economy:
        canon["economy"] = economy
    else:
        canon.pop("economy", None)
    for section in ("routines", "knowledge", "pressures", "fact_effects", "group_members", "budgets", "watch"):
        rows = getattr(draft, section)
        if rows:
            canon[section] = [_dump(row) for row in rows]
        else:
            canon.pop(section, None)
    if draft.deed_facts is not None:  # what the hero's deeds leave (delayed-consequences.md, section 5)
        if draft.deed_facts:
            canon["deed_facts"] = [_dump(row) for row in draft.deed_facts]
        else:
            canon.pop("deed_facts", None)
    if draft.brokers is not None:  # a draft from before brokers leaves the canon's alone (guilds-and-fixers.md, 16)
        if draft.brokers:
            canon["brokers"] = [_dump(row) for row in draft.brokers]
        else:
            canon.pop("brokers", None)
    elif kept_members:  # ... and the memberships its brokers' people hold there
        canon["group_members"] = [*_rows(canon.get("group_members")), *kept_members]
    if draft.games is not None:  # the games its people play (leisure.md, section 6)
        if draft.games:
            canon["games"] = [row.kept() for row in draft.games]
        else:
            canon.pop("games", None)
    if draft.travel is not None:  # the world's rides and lines (travel-modes.md, section 3)
        if draft.travel:
            canon["travel"] = dict(draft.travel)
        else:
            canon.pop("travel", None)
    if draft.word is not None:  # the world's words for word (news-and-reputation.md, section 12)
        if draft.word.written():
            canon["word"] = _word_dump(draft.word)
        else:
            canon.pop("word", None)
    if draft.conduct is not None:
        canon["conduct"] = _dump(draft.conduct)
    if draft.belief is not None:  # the world's creeds and cultures (belief-and-culture.md, section 13)
        if draft.belief:
            canon["belief"] = dict(draft.belief)
        else:
            canon.pop("belief", None)
    for section in ("illnesses", "place_works"):  # disease-and-medicine.md, 13; building-and-places.md, 12
        written = getattr(draft, section)
        if written:
            canon[section] = dict(written)
        elif written is not None:
            canon.pop(section, None)
    if draft.professions is not None:  # the world's recipes and trades (professions.md, section 11)
        if draft.professions.written():
            canon["professions"] = draft.professions.kept()
        else:
            canon.pop("professions", None)
    if draft.texts is not None:  # finds-and-old-stories.md, section 10
        canon.pop("texts", None)
        if draft.texts:
            canon["texts"] = {text_id: _dump(text) for text_id, text in draft.texts.items()}
    if draft.old_stories is not None:
        canon.pop("old_stories", None)
        if draft.old_stories:
            canon["old_stories"] = [_dump(row) for row in draft.old_stories]
    if draft.place_finds is not None:
        canon.pop("place_finds", None)
        if draft.place_finds:
            canon["place_finds"] = [_dump(row) for row in draft.place_finds]
    played = {row.id: row for row in draft.bestiary}
    if played or "bestiary" in canon:
        creatures = []
        for row in lore_rows(canon, "bestiary"):
            lore = {key: value for key, value in row.items() if key not in BESTIARY_PLAY}
            play = played.pop(str(row.get("id") or ""), None)
            creatures.append({**lore, **({key: value for key, value in _dump(play).items() if key != "id"}
                                         if play is not None else {})})
        canon["bestiary"] = creatures  # a creature the world lacks is left out (unknown_creatures names it)
    quests = {row.id: row for row in draft.quests or ()}
    if draft.quests is not None and (quests or any(_quest_plays(row) for row in lore_rows(canon, "quests"))):
        rows = []
        for row in lore_rows(canon, "quests"):
            quest_play = quests.pop(str(row.get("id") or ""), None)
            if quest_play is None and _quest_plays(row) and not _edits_as_a_section(row):
                rows.append(row)  # steps the editor cannot show (findings name them) are kept, never dropped
                continue
            lore = {key: value for key, value in row.items() if key not in _QUEST_PLAY}
            rows.append({**lore, **(quest_canon_fields(quest_play) if quest_play is not None else {})})
        canon["quests"] = rows  # a quest the world lacks is left out (unknown_creatures names it)
    return canon


def unknown_creatures(canon: Mapping[str, Any], draft: PlaySectionsDraft) -> tuple[str, ...]:
    """The draft's creatures and quests ``canon`` does not have (``play_section_unknown_creature:bestiary:<id>``,
    ``play_section_unknown_quest:quests:<id>``): ``with_play_sections`` has nowhere to put them."""
    creatures, quests = _ids(canon, "bestiary"), _ids(canon, "quests")
    return tuple(sorted([*(f"play_section_unknown_creature:bestiary:{row.id}" for row in draft.bestiary
                           if row.id not in creatures),
                         *(f"play_section_unknown_quest:quests:{row.id}" for row in draft.quests or ()
                           if row.id not in quests)]))


__all__ = [
    "BESTIARY_PLAY",
    "NAMES_PRICES",
    "SECTIONS",
    "group_ids_of",
    "BestiaryPlay",
    "CreatureAttack",
    "CreaturePlay",
    "CreatureStats",
    "EconomyDraft",
    "EconomyLaw",
    "KnowledgeFact",
    "NpcGoal",
    "NpcKnowledge",
    "NpcRoutine",
    "PlaySectionsDraft",
    "ProviderEconomy",
    "QuestCondition",
    "QuestPlay",
    "QuestStep",
    "QuestWay",
    "RoutineStep",
    "ShopOffer",
    "WorldPlaySections",
    "plays",
    "WorldPressure",
    "authorship",
    "draft_findings",
    "parse_play_sections",
    "play_section_findings",
    "play_sections_document",
    "unknown_creatures",
    "with_play_sections",
]

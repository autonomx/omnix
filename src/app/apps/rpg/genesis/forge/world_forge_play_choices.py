"""What World Forge says of how its people, places, regions, things and quests play (docs/rpg/design/world-forge.md).

A model writes flat fields best: a word from a closed list, an id, yes or no. What play reads of a person is often a
small structure (``ties``, ``trades``, ``owes``, a group's ``leader``, a region's ``capital``). So the fields are asked
for flat (``choice_fields``), every one optional, and publication makes the structures of them (``forged_choices``),
as it does with a thing's making (``world_forge_professions``). A choice the world can't hold is left out and told
(``CHOICES_DROPPED`` in the revision's provenance), never the entity. What the editor wrote on an entity already
stands. The deterministic generator writes none of them (``CHOICE_ROLE``): its words would mean nothing.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from app.apps.rpg.genesis.forge.world_forge_belief import _id
from .world_forge_profiles import FieldDefinition
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.aspirations_book import LEVELS, PERSON_TRADES_MOST, TRADE_LIST
from app.apps.rpg.genesis.worlds.lore_sections import _KINDS, _PLACE_KINDS, _of_kind, lore_location_rows
from app.apps.rpg.rules.belief.world import DEVOTIONS
from app.apps.rpg.rules.combat.habits import HABITS
from app.apps.rpg.rules.ecology import SITE_KINDS, TERRAINS
from app.apps.rpg.rules.nature.animal_food import DIETS
from app.apps.rpg.rules.powers.contract import SOURCES
from app.apps.rpg.rules.social.ties import AUTHORED_MOST
from app.apps.rpg.rules.undertaking_figures import WRITTEN_MEALS_MOST

CHOICE_ROLE = "play_choice"  # the semantic role of these fields: code's to read, never prose
CHOICES_DROPPED = "choices_dropped"  # where a revision's provenance keeps what was left out
NONE = "none"  # the answer of a model that fills in every field: the same as leaving it out
WARM, COOL = 2, -2  # what somebody close is felt for, and somebody at odds (-3 to 3)


def _choice(field_id: str, value_type: str, description: str, *, targets: tuple[str, ...] = (),
            values: tuple[str, ...] = ()) -> FieldDefinition:
    return FieldDefinition(field_id=field_id, value_type=value_type, semantic_role=CHOICE_ROLE,  # type: ignore[arg-type]
                           allowed_target_domains=targets, enum_values=values, description=description)


_FIELDS: dict[str, tuple[FieldDefinition, ...]] = {
    "actors": (
        _choice("occupation", "string",
                "What they do, in two to four plain words, as people would call them: innkeeper, dock guard, village "
                "healer. State it for everyone; whoever leads a creed's rites has one of that creed's officiant roles."),
        _choice("leads_group_id", "entity_ref", "The group they lead, only for its one leader or ruler.",
                targets=("groups",)),
        _choice("creed_id", "entity_ref", "The creed they hold, if any.", targets=("creeds",)),
        _choice("devotion", "enum", "How closely they keep it; none for somebody who holds no creed.",
                values=DEVOTIONS),
        _choice("heals", "boolean", "true only for somebody people go to when they are ill or hurt."),
        _choice("trade", "enum", "The trade they work at, if it is one of these.", values=(NONE, *TRADE_LIST)),
        _choice("trade_level", "enum", "How good they are at that trade.", values=LEVELS),
        _choice("close_to_ids", "entity_ref_list",
                "Up to three others of this topic they are fond of or rely on, not their kin.", targets=("actors",)),
        _choice("at_odds_with_ids", "entity_ref_list",
                "Up to two others of this topic they can't stand; nobody who is also in close_to_ids.",
                targets=("actors",)),
        _choice("works_with_ids", "entity_ref_list", "Up to three others of this topic they work beside.",
                targets=("actors",)),
        _choice("owes_id", "entity_ref", "The one other person of this topic they owe a debt, only if there is one.",
                targets=("actors",)),
        _choice("owes_meals", "integer", f"That debt in the price of meals, 1 to {WRITTEN_MEALS_MOST}."),
        _choice("joins_heroes", "enum",
                "Whether they could leave with a hero: usual for nearly everyone; story for one who would only after "
                "their own story; never for one who can't leave, such as a ruler or a sworn enemy.",
                values=("usual", "story", "never")),
        _choice("power_source", "enum",
                "The source of the uncanny or uncommon power they have, only for somebody who has one.",
                values=(NONE, *(source for source in SOURCES if source != "mundane"))),
        _choice("fights_like", "enum", "How they move in a fight, only for somebody who fights.",
                values=(NONE, *HABITS)),
    ),
    "regions": (
        _choice("wilds_terrain", "enum", "The land between its places, where nobody lives.", values=TERRAINS),
    ),
    "places": (
        _choice("region_capital", "boolean", "true for the one place its region is ruled or traded from."),
        _choice("site_of", "enum",
                "Only for a place to explore where people don't live, what it is; none for a settlement or a building.",
                values=(NONE, *SITE_KINDS)),
        _choice("land", "enum", "The land it lies in, only where it isn't its region's.", values=(NONE, *TERRAINS)),
        _choice("floods", "boolean", "true only where high water comes up over it."),
    ),
    "equipment_vehicles": (
        _choice("covers", "boolean", "true only for something worn that hides who somebody is: a hood, a mask."),
        _choice("passes_for_group_id", "entity_ref",
                "Only for the dress or uniform of a group: the group its wearer is taken for.", targets=("groups",)),
        _choice("food_of", "enum", "Only for food, what it is made of.", values=(NONE, *DIETS)),
    ),
    "quests": (
        _choice("place_in_story", "enum",
                "side for nearly every quest; intro for a small first job anyone new could be given; finale for the one "
                "quest that would end the world's main trouble.", values=("side", "intro", "finale")),
        _choice("story_of_id", "entity_ref",
                "Only for a quest that is one person's own story, what they need done for themselves: that person.",
                targets=("actors",)),
    ),
}


def choice_fields(topic_id: str) -> tuple[FieldDefinition, ...]:
    """What a topic's entities may say of how they play."""
    return _FIELDS.get(topic_id, ())


def askable_choices(dependencies: Mapping[str, Iterable[str]]) -> dict[str, tuple[FieldDefinition, ...]]:
    """What each topic of a profile may be asked, given what each already waits for: a choice that names an entity is
    asked only where the profile has that topic and it can be written first (a topic never waits for itself, even
    through another)."""
    waits = {topic: set(needed) for topic, needed in dependencies.items()}

    def reaches(start: str, end: str) -> bool:
        seen, pending = set(), [start]
        while pending:
            topic = pending.pop()
            if topic == end:
                return True
            if topic not in seen:
                seen.add(topic)
                pending.extend(waits.get(topic, ()))
        return False

    asked: dict[str, tuple[FieldDefinition, ...]] = {}
    for topic in dependencies:
        kept = []
        for field in choice_fields(topic):
            others = [target for target in field.allowed_target_domains if target != topic]
            if all(target in waits and not reaches(target, topic) for target in others):
                waits[topic].update(others)
                kept.append(field)
        asked[topic] = tuple(kept)
    return asked


FIELDS: dict[str, frozenset[str]] = {topic: frozenset(row.field_id for row in rows) for topic, rows in _FIELDS.items()}
# The fields play reads as they are written: they stay on the entity, but for a "none".
_KEPT = frozenset({"occupation", "wilds_terrain", "floods", "covers", "food_of"})
_TAKEN = frozenset().union(*FIELDS.values()) - _KEPT

_Drop = Callable[[str, str], None]


def _kind(row: Mapping[str, Any], section: str) -> bool:
    return _of_kind(_s(row.get("kind")), _PLACE_KINDS if section == "places" else _KINDS[section])


def _word(row: Mapping[str, Any], field: str, words: tuple[str, ...]) -> str:
    """One of a closed list, else nothing: "none" and "usual" say nothing."""
    return _s(row.get(field)) if _s(row.get(field)) in words else ""


def _refs(row: Mapping[str, Any], field: str) -> list[str]:
    return list(dict.fromkeys(_s(one) for one in _l(row.get(field)) if _s(one)))


def _ties(row: Mapping[str, Any], people: set[str], drop: _Drop) -> list[dict[str, Any]]:
    """Whom somebody knows, of the three lists: warmth from the first two, work from the third."""
    me = _s(row.get("id"))
    made: dict[str, dict[str, Any]] = {}
    for field, most, says in (("close_to_ids", 3, {"warmth": WARM}), ("at_odds_with_ids", 2, {"warmth": COOL}),
                              ("works_with_ids", 3, {"how": ["work"]})):
        named = _refs(row, field)
        for other in named[most:]:
            drop(me, f"too_many_{field}")
        for other in named[:most]:
            if other == me or other not in people:
                drop(me, "tie_with_nobody")
            elif "warmth" in says and "warmth" in made.get(other, {}):
                drop(me, "close_and_at_odds")
            else:
                made.setdefault(other, {"with": other}).update(says)
    return list(made.values())[:AUTHORED_MOST]


def _person(row: Mapping[str, Any], people: set[str], creeds: Mapping[str, str], drop: _Drop) -> dict[str, Any]:
    me = _s(row.get("id"))
    out: dict[str, Any] = {}
    creed = _s(row.get("creed_id"))
    if creed and creeds.get(creed):
        out["creed"] = creeds[creed]
        if devotion := _word(row, "devotion", DEVOTIONS):
            out["devotion"] = devotion
    elif creed:
        drop(me, "creed_unknown")
    elif _s(row.get("devotion")) == NONE:
        out["devotion"] = NONE  # somebody who holds none is somebody play gives none
    if trade := _word(row, "trade", TRADE_LIST):
        out["trades"] = [{"trade": trade, "level": _word(row, "trade_level", LEVELS) or "able"}][:PERSON_TRADES_MOST]
    if ties := _ties(row, people, drop):
        out["ties"] = ties
    if owed := _s(row.get("owes_id")):
        meals = row.get("owes_meals")
        if owed == me or owed not in people:
            drop(me, "debt_to_nobody")
        elif type(meals) is not int or not 1 <= meals <= WRITTEN_MEALS_MOST:
            drop(me, "debt_not_in_meals")
        else:
            out["owes"] = [{"to": owed, "meals": meals}]
    if joins := _word(row, "joins_heroes", ("never", "story")):
        out["recruitable"] = joins
    if source := _word(row, "power_source", SOURCES):
        out["power_user"] = source
    if moves := _word(row, "fights_like", HABITS):
        out["moves"] = moves
    if row.get("heals") is not None:
        out["heals"] = row["heals"] is True
    return out


def forged_choices(canon: Mapping[str, Any], topology: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], list[str]]:
    """The canon with what its entities say of how they play made into what play reads, and what was left out, each as
    ``<entity>:<why>``. Run after the world's belief is gathered (a person holds one of its creeds) and before its
    polities (a group's leader holds its ruler's office)."""
    entities = canon.get("entities")
    rows = [_d(row) for row in (entities.values() if isinstance(entities, Mapping) else entities or ())]
    if not any(field in row for row in rows for field in _TAKEN | {"food_of"}):
        return dict(canon), []
    dropped: list[str] = []

    def drop(entity: str, why: str) -> None:
        dropped.append(f"{entity}:{why}")

    by_id = {_s(row.get("id")): row for row in rows if _s(row.get("id"))}
    people = {who for who, row in by_id.items() if _kind(row, "characters")}
    held = {_s(_d(row).get("id")) for row in _l(_d(canon.get("belief")).get("creeds"))}
    creeds = {one: _id(one) for one in by_id if _id(one) in held}
    given: dict[str, dict[str, Any]] = {one: {} for one in by_id}

    def give(entity: str, key: str, value: Any, why: str) -> None:
        """One of a kind: the first by id has it."""
        if key in given[entity]:
            drop(entity, why)
        else:
            given[entity][key] = value

    regions = {_s(row.get("id")): _s(row.get("region_id")) for row in lore_location_rows(canon, _d(topology))}
    for one, row in sorted(by_id.items()):
        if one in people:
            given[one].update(_person(row, people, creeds, drop))
            if led := _s(row.get("leads_group_id")):
                if led in by_id and _kind(by_id[led], "groups"):
                    give(led, "leader", one, "led_by_two")
                else:
                    drop(one, "leads_no_group")
        elif _kind(row, "places"):
            if site := _word(row, "site_of", SITE_KINDS):
                given[one]["site_kind"] = site
            if land := _word(row, "land", TERRAINS):
                given[one]["habitat_terrain"] = land
            region = regions.get(one) or _s(row.get("region_id"))
            if row.get("region_capital") is True:
                if site:
                    drop(one, "capital_where_nobody_lives")
                elif region in by_id:
                    give(region, "capital", one, "two_capitals")
        elif _kind(row, "quests"):
            if tier := _word(row, "place_in_story", ("intro", "finale")):
                given[one]["tier"] = tier
            if whose := _s(row.get("story_of_id")):
                if whose in people:
                    give(whose, "personal_story", one, "two_stories_of_their_own")
                else:
                    drop(one, "story_of_nobody")
        elif _kind(row, "items") and (group := _s(row.get("passes_for_group_id"))):
            if group in by_id and _kind(by_id[group], "groups"):
                given[one]["passes_for"] = group
            else:
                drop(one, "passes_for_no_group")

    def made(row: Mapping[str, Any]) -> dict[str, Any]:
        kept = {key: value for key, value in row.items() if key not in _TAKEN and not (key in _KEPT and value == NONE)}
        return {**given.get(_s(row.get("id")), {}), **kept}  # what the editor wrote stands

    out = dict(canon)
    out["entities"] = ({key: made(_d(row)) for key, row in entities.items()} if isinstance(entities, Mapping)
                       else [made(row) for row in rows])
    return out, sorted(set(dropped))


__all__ = ["CHOICES_DROPPED", "CHOICE_ROLE", "FIELDS", "askable_choices", "choice_fields", "forged_choices"]

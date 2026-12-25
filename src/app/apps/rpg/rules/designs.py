"""Creature types the game master designs (docs/rpg/design/enemies.md, section 13). Pure: no state change of its own.

The model gives a type's words (a name, a description, traits, a weakness, champion names, a master's entrance line,
drop names) and its choices from the closed lists (kind, archetype, group, terrains, site kinds, behaviour, how
common it is, what it resists from the world's materials), with a level range. It never gives a number code makes:
health, damage, defence, accuracy, experience, costs, loot or prices. ``designed_type`` checks the choices, keeps the
type to the region it was designed for and its habitats to what that region has, clamps its levels into the
region's band, and makes its numbers from its kind, archetype and lowest level (``creature_kinds.numbers_at``); it
returns the definition, or why it was refused. ``wants_top_up`` says whether a region needs more kinds designed
(fewer than ``TOP_UP_BELOW`` live there at its band, or a wild place there where none lives), and ``wants_master``
whether a region may be given a master.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

MAX_REGION_KINDS = 8  # a region's own kinds, the world's and the game master's together
TOP_UP_BELOW = 3  # a region with fewer kinds living at its band is topped up
MASTER_ABOVE_BAND = 2  # a designed master stands two levels above the top of its region's band (section 10)
BEHAVIOURS = ("fights", "flees_when_hurt", "calls_allies", "guards", "ambushes")
WEIGHT_WORDS = {"very rare": 1, "uncommon": 3, "common": 6, "very common": 10}
_WORDS_MAX = 300
_NAMES_MAX = 4
_DIGIT = re.compile(r"\d")


def designs_allowed(simulation: Mapping[str, Any]) -> bool:
    """Whether the world's author lets the game master design creatures (``gm_guide.creatures``; Q-18's pattern)."""
    return _d(_d(_sections.world_model_of(simulation)).get("gm_guide")).get("creatures") is not False


def _places(simulation: Mapping[str, Any], region_id: str) -> list[str]:
    rows = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    return sorted(place for place, row in rows.items() if _s(_d(row).get("region_id")) == region_id)


def region_land(simulation: Mapping[str, Any], region_id: str) -> tuple[frozenset[str], frozenset[str]]:
    """The terrains and the site kinds a region's places are."""
    from app.apps.rpg.rules.ecology import site_kind_of, terrain_of

    places = _places(simulation, region_id)
    return (frozenset(filter(None, (terrain_of(simulation, place) for place in places))),
            frozenset(filter(None, (site_kind_of(simulation, place) for place in places))))


def region_band(simulation: Mapping[str, Any], region_id: str) -> tuple[int, int] | None:
    danger = _d(_d(_d(_d(_sections.world_model_of(simulation)).get("region_play")).get(region_id)).get("danger"))
    low, high = danger.get("low"), danger.get("high")
    return (low, high) if isinstance(low, int) and isinstance(high, int) and 1 <= low <= high else None


def region_kinds(simulation: Mapping[str, Any], region_id: str) -> list[str]:
    """The kinds of creature that live in a region, no unique one."""
    from app.apps.rpg.rules.ecology import definitions, is_unique, lives_in_region

    return sorted(key for key, row in definitions(simulation).items()
                  if not is_unique(row) and lives_in_region(simulation, row, region_id))


def kinds_at_band(simulation: Mapping[str, Any], region_id: str) -> list[str]:
    """The kinds living in a region whose levels meet its band (all of them, when it has none)."""
    from app.apps.rpg.rules.creature_kinds import levels_of
    from app.apps.rpg.rules.ecology import definitions

    band = region_band(simulation, region_id)
    rows = definitions(simulation)
    return [key for key in region_kinds(simulation, region_id)
            if band is None or (levels_of(rows[key])[0] <= band[1] and levels_of(rows[key])[1] >= band[0])]


def quiet_places(simulation: Mapping[str, Any], region_id: str) -> list[str]:
    """A region's wild places where no creature lives (Q-188: a quiet place counts toward the next top-up)."""
    from app.apps.rpg.rules.ecology import living_here
    from app.apps.rpg.rules.routines import is_wild

    rows = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    return [place for place in _places(simulation, region_id)
            if not _d(rows.get(place)).get("hidden") and not _s(_d(rows.get(place)).get("site_id"))
            and is_wild(simulation, place) and not living_here(simulation, place, None)]


def _wild(simulation: Mapping[str, Any], region_id: str) -> bool:
    from app.apps.rpg.rules.routines import is_wild

    return any(is_wild(simulation, place) for place in _places(simulation, region_id))


def wants_top_up(simulation: Mapping[str, Any], region_id: str) -> bool:
    """Whether the game master should design kinds for a region now (section 13, 2): designs allowed, a wild region
    with room for another kind, and fewer than ``TOP_UP_BELOW`` living at its band or a wild place where none does."""
    if not designs_allowed(simulation) or not _wild(simulation, region_id):
        return False
    if len(region_kinds(simulation, region_id)) >= MAX_REGION_KINDS:
        return False
    return len(kinds_at_band(simulation, region_id)) < TOP_UP_BELOW or bool(quiet_places(simulation, region_id))


def room_for(simulation: Mapping[str, Any], region_id: str) -> int:
    """How many more kinds a region may keep (section 13's limit)."""
    return max(0, MAX_REGION_KINDS - len(region_kinds(simulation, region_id)))


def wants_master(simulation: Mapping[str, Any], region_id: str) -> bool:
    """Whether a region may be given a master (section 13, 3): designs allowed, a wild region with a band and none."""
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("region_play")).get(region_id))
    return (designs_allowed(simulation) and not _d(row.get("master")) and region_band(simulation, region_id) is not None
            and _wild(simulation, region_id))


def resistible_materials(simulation: Mapping[str, Any]) -> set[str]:
    """What a designed creature may resist: the materials the world's weapons are made of, and those its creatures
    already resist."""
    from app.apps.rpg.rules.ecology import definitions

    world = _d(_sections.world_model_of(simulation))
    found = {_s(_d(_d(row).get("equipment")).get("material")).casefold() for row in _l(world.get("items"))}
    found |= {_s(word).casefold() for row in definitions(simulation).values() for word in _l(row.get("resists"))}
    return {word for word in found if word}


def _words(value: Any, limit: int = _WORDS_MAX) -> str:
    return " ".join(_s(value).split())[:limit]


def _choice(value: Any, allowed: tuple[str, ...] | set[str], what: str) -> tuple[str, str]:
    """A closed choice: ``""`` when not given; refused when given and not on its list."""
    word = _s(value).strip().casefold()
    if not word:
        return "", ""
    return (word, "") if word in allowed else ("", f"its {what} {word!r} is not one of the list's")


def designed_type(simulation: Mapping[str, Any], region_id: str, entry_id: str, name: str, text: str,
                  play: Mapping[str, Any], *, master: bool = False) -> tuple[dict[str, Any], str]:
    """A designed creature type as a stored definition, or why it is refused (section 13's checks)."""
    from app.apps.rpg.rules.combat.distance import PACES, SIZE_WORDS, ranged_foe
    from app.apps.rpg.rules.combat.habits import HABITS
    from app.apps.rpg.rules.creature_kinds import (ARCHETYPES, KINDS, derived_archetype, derived_kind,
                                                   matched_kind, numbers_at, usual_habitats)
    from app.apps.rpg.rules.ecology import GROUPS, SITE_KINDS, TERRAINS, derived_group, derived_habitats, hero_level

    if not region_id or not _places(simulation, region_id):
        return {}, "a designed creature belongs to a region of the world"
    traits = [_words(word, 40) for word in _l(play.get("traits"))[:6] if _words(word, 40)]
    weakness = _words(play.get("weakness"), 40).casefold()
    names = [_words(word, 60) for word in _l(play.get("champion_names"))[:_NAMES_MAX] if _words(word, 60)]
    entrance, signature = _words(play.get("entrance")), _words(play.get("signature"), 80)
    drop_names = {_s(part).casefold(): _words(word, 60) for part, word in _d(play.get("drop_names")).items()
                  if _words(word, 60)}
    if any(_DIGIT.search(word) for word in (name, text, weakness, entrance, signature, *traits, *names,
                                            *drop_names.values())):
        return {}, "its words name a number: code makes every number"
    chosen: dict[str, str] = {}
    for field, allowed in (("kind", KINDS), ("archetype", ARCHETYPES), ("group", GROUPS), ("behaviour", BEHAVIOURS),
                           ("moves", HABITS), ("size", tuple(SIZE_WORDS)), ("pace", PACES)):
        chosen[field], why = _choice(play.get(field), allowed, field)
        if why:
            return {}, why
    kind, archetype, group, behaviour = chosen["kind"], chosen["archetype"], chosen["group"], chosen["behaviour"]
    weight_word = _words(play.get("weight"), 20).casefold()
    if weight_word and weight_word not in WEIGHT_WORDS:
        return {}, f"how common it is ({weight_word!r}) is not one of {sorted(WEIGHT_WORDS)}"
    terrains = [_s(word).casefold() for word in _l(play.get("terrains"))[:6]]
    site_kinds = [_s(word).casefold() for word in _l(play.get("site_kinds"))[:4]]
    unknown = [word for word in terrains if word not in TERRAINS] + [word for word in site_kinds if word not in SITE_KINDS]
    if unknown:
        return {}, f"its habitat {unknown[0]!r} is not one of the lists'"
    materials = resistible_materials(simulation)
    resists = [_s(word).casefold() for word in _l(play.get("resists"))[:3] if _s(word).strip()]
    if any(word not in materials for word in resists):
        return {}, "it resists a material the world's weapons are not made of"
    told = bool(kind or matched_kind(name, traits))  # not only a beast because no word fits (living-nature.md, 5.1)
    kind = kind or derived_kind(name, traits)
    if not terrains and not site_kinds:  # none chosen: its words', else its kind's usual ones
        found = derived_habitats(name, traits, text)
        terrains, site_kinds = found["terrains"], found["site_kinds"]
        if not terrains and not site_kinds:
            usual = usual_habitats(kind)
            terrains, site_kinds = list(usual["terrains"]), list(usual["site_kinds"])
    lands, sites = region_land(simulation, region_id)
    if not (set(terrains) & lands or set(site_kinds) & sites or master):
        return {}, "its habitats name no terrain or site kind its region has"
    if play.get("unique") is True and not master:
        return {}, "only a region's master is one of a kind"
    band = region_band(simulation, region_id)
    if master:
        top = (band[1] if band else hero_level(simulation)) + MASTER_ABOVE_BAND
        low = high = top
    else:
        written = _d(play.get("levels"))
        asked_low = written.get("low") if isinstance(written.get("low"), int) else None
        asked_high = written.get("high") if isinstance(written.get("high"), int) else None
        floor, ceiling = band or (max(1, hero_level(simulation) - 1), hero_level(simulation) + 3)
        low = max(floor, asked_low if asked_low is not None else floor)
        high = min(ceiling, asked_high if asked_high is not None else ceiling)
        if low > high:
            return {}, f"its levels miss its region's band ({floor} to {ceiling})"
    archetype = archetype or derived_archetype(name, traits, group=group)
    definition: dict[str, Any] = {
        "definition_id": entry_id, "name": name, "description": text, "level": low, "kind": kind,
        "archetype": archetype, "levels": {"low": low, "high": high}, "tags": traits,
        "habitats": {"terrains": [word for word in TERRAINS if word in terrains],
                     "site_kinds": [word for word in SITE_KINDS if word in site_kinds]},
        "regions": [region_id], "behaviour": behaviour or "fights", "morale_threshold": 35, "loot": [],
        "resists": resists, "source": "game_master"}
    if told:
        definition["kind_told"] = True
    definition["group"] = "solitary" if master else group or derived_group(definition)
    if weight_word and not master:
        definition["encounter_weight"] = WEIGHT_WORDS[weight_word]
    # How it fights on the map (fight-tactics.md, 13); nobody keeps away without a shot, and it fights by its archetype.
    if chosen["moves"] and (chosen["moves"] != "keep_away" or ranged_foe(definition)):
        definition["moves"] = chosen["moves"]
    if chosen["size"]:
        definition["size"] = SIZE_WORDS[chosen["size"]]
    if chosen["pace"]:
        definition["pace"] = chosen["pace"]
    if weakness:
        definition["weakness"] = weakness
        definition["vulnerabilities"] = [{"trigger_tag": weakness, "aliases": [], "condition": "stunned",
                                          "duration_turns": 1, "magnitude": 1}]
    if names and not master:
        definition["champion_names"] = names
    if drop_names:
        definition["drop_names"] = drop_names
    if master:
        from app.apps.rpg.rules.loot import drop_id

        definition.update(unique=True, rank="boss", **({"entrance": entrance} if entrance else {}))
        if signature:  # its own item, defined with its drops (``loot.drop_definitions``)
            definition.update(signature_name=signature, signature=drop_id(entry_id, "signature"))
    # The level's plain numbers: its archetype is applied where it is met (``numbers_at``), once.
    numbers = numbers_at({"level": low}, low)
    definition.update({key: numbers[key] for key in ("hp", "damage_min", "damage_max", "defense", "accuracy_bonus",
                                                     "initiative_bonus", "armor", "xp_value")})
    definition["budget_cost"] = 25 * low
    return definition, ""


__all__ = ["BEHAVIOURS", "MASTER_ABOVE_BAND", "MAX_REGION_KINDS", "TOP_UP_BELOW", "WEIGHT_WORDS", "designed_type",
           "designs_allowed", "kinds_at_band", "quiet_places", "region_band", "region_kinds", "region_land",
           "room_for", "wants_master", "wants_top_up"]

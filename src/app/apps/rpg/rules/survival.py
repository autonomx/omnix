"""Deterministic RPG survival state model.

Bundle BA keeps survival in the real runtime package instead of autoplay
fragment overlays.  The functions here are pure, bounded, and JSON-safe so
session runtime code can persist them directly in ``simulation_state``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import mapping_copy as _safe_dict
from app.apps.rpg.foundation.state.access import simulation_state_of
from app.apps.rpg.foundation.state.reducer import WATERSKIN_HOLDS as WATERSKIN_DRAUGHTS
from app.apps.rpg.foundation.state.reducer import WATERSKIN_ITEM as WATERSKIN
from app.apps.rpg.rules.dice import die
from .survival_body import (
    _exposure as _exposure, _member_activity, _setting, _whole, at_worst as at_worst, attribute_modifier, body_of,
    body_words as body_words, BOOST as BOOST, boost as boost, boost_gained as boost_gained, check_help as check_help,
    COLD as COLD, DAY, DEFAULT_SURVIVAL_STATE as DEFAULT_SURVIVAL_STATE, DRAIN_FROM as DRAIN_FROM, effect_gained,
    effect_label as effect_label, effective_attribute as effective_attribute, effects_now as effects_now,
    elapse as elapse, factors as factors, fatigue_penalty as fatigue_penalty, going_without as going_without,
    healing_share as healing_share, is_boost as is_boost, KCAL_PER_POINT, kept_rite as kept_rite,
    kept_rite_gained as kept_rite_gained, member_bodies, members_lived as members_lived, ML_PER_POINT,
    NEED_CRITICAL_AT as NEED_CRITICAL_AT, need_level as need_level, NEED_WARNING_AT, NEEDS as NEEDS,
    normalize_survival_state as normalize_survival_state, RATES, rest_relief as rest_relief, ROAD_SPARE as ROAD_SPARE,
    span as span, stages as stages, stale_factors as stale_factors, SURVIVAL_EVENT_LIMIT as SURVIVAL_EVENT_LIMIT,
    SURVIVAL_MAX as SURVIVAL_MAX, SURVIVAL_STATE_KEY as SURVIVAL_STATE_KEY, WARMED_BACK as WARMED_BACK, WITHOUT,
    worn_points as worn_points,
)


# -- food and drink (needs.md, Q-78, Q-79): sizes in kcal and ml, quality, and the waterskin -----------------------------
QUALITIES = ("spoiled", "poor", "plain", "good", "fine")
QUALITY_RELIEF = {"spoiled": 50, "poor": 75, "plain": 100, "good": 125, "fine": 150}
SIZES_KCAL = {"snack": 300, "meal": 800, "feast": 1500, "ration": 2500}
SIZES_ML = {"cup": 250, "draught": 750}
SICK_CHANCE = {"spoiled": 40, "foul": 30}  # percent: spoiled food, foul water
# A waterskin (``WATERSKIN``) holds 3.75 litres: five draughts (``WATERSKIN_DRAUGHTS``), more than a road day; the
# reducer keeps the water to the skins carried.
FOOD_KINDS = {"food", "meal"}
DRINK_KINDS = {"drink"}


def item_kind(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Food, drink, or something else: the stack's category, or its world item's type."""
    from app.apps.rpg.foundation.state import access as _sections

    world = {str(_safe_dict(row).get("id") or ""): _safe_dict(row)
             for row in _safe_dict(_sections.world_model_of(simulation)).get("items") or ()}
    own = str(item.get("category") or item.get("type") or "").casefold()
    key = str(item.get("definition_id") or item.get("item_id") or item.get("id") or "")
    return own or str(world.get(key, {}).get("type") or "").casefold()


def _world_item(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    # By what it was made from (gear-and-items.md section 3), and the row's own id for a thing made before.
    key = str(item.get("definition_id") or item.get("item_id") or item.get("id") or "")
    return next((_safe_dict(row) for row in _safe_dict(_sections.world_model_of(simulation)).get("items") or ()
                 if str(_safe_dict(row).get("id") or "") == key), {})


def nourishment(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """What eating or drinking ``item`` gives ({} for neither): the need it eases, by how many points (its kcal or
    ml at its quality), its quality, and its kcal or ml. An item's own size and quality come first, then its world
    item's; unsized food is a meal and unsized drink a cup, plain."""
    kind = item_kind(simulation, item)
    if kind not in FOOD_KINDS | DRINK_KINDS:
        return {}
    world = _world_item(simulation, item)
    quality = str(item.get("quality") or world.get("quality") or "plain")
    quality = quality if quality in QUALITY_RELIEF else "plain"
    if kind in FOOD_KINDS:
        kcal = _whole(item.get("kcal") or world.get("kcal")) or SIZES_KCAL["meal"]
        points = max(1, (kcal + KCAL_PER_POINT // 2) // KCAL_PER_POINT)
        need, amount = "hunger", {"kcal": kcal}
    else:
        ml = _whole(item.get("ml") or world.get("ml")) or SIZES_ML["cup"]
        points = max(1, (ml + ML_PER_POINT // 2) // ML_PER_POINT)
        need, amount = "thirst", {"ml": ml}
    # its goods group, for a creed's or a culture's ``eat:`` and ``drink:`` taboos (belief-and-culture.md, 5.1)
    goods = str(item.get("goods_group") or world.get("goods_group") or "")
    return {"need": need, "points": max(1, points * QUALITY_RELIEF[quality] // 100), "quality": quality, **amount,
            **({"goods": goods} if goods else {})}


def eaten(simulation: Mapping[str, Any], fed: Mapping[str, Any], *, now: int, roll_key: str,
          by: str = "", what: tuple[str, str] = ("", "")) -> tuple[list[Any], str]:
    """Eating or drinking what ``nourishment`` said, as changes, and how it went: the need eased, a good or fine meal's
    well-fed effect, a seeded chance of sickness from spoiled food or foul water. ``by``: how the hero ate (``act``,
    ``counter``, ``pack``), marked on a hunger-easing change only, a drink carrying none (belief-and-culture.md, 6), as
    is ``what`` was eaten, its id and its name."""
    from app.apps.rpg.foundation.state.changes import NeedsChanged
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    marks = {"by": by, "food_id": what[0], "food": what[1]} if fed["need"] == "hunger" else {}
    marks["goods"] = str(fed.get("goods") or "")
    changes: list[Any] = [NeedsChanged.model_validate({fed["need"]: -int(fed["points"]), **marks})]
    said = ""
    if fed["need"] == "hunger" and fed["quality"] in ("good", "fine"):
        gained = effect_gained(simulation, "well_fed" if fed["quality"] == "good" else "well_fed_fine", now=now)
        changes += gained
        still = int(body_of(simulation)["hunger"]) - int(fed["points"]) >= NEED_WARNING_AT  # "You feel well fed. You are hungry"
        said = "You feel well fed." if gained and not still else ""
    risk = SICK_CHANCE.get("spoiled" if fed["quality"] == "spoiled" else str(fed.get("water", "")), 0)
    if risk and deterministic_roll(f"sickness|{roll_key}", 1, 100) <= risk:
        changes += effect_gained(simulation, "sick", now=now)
        said = "It turns your stomach: you are sick."
    return changes, said


def waterskins(simulation: Mapping[str, Any]) -> int:
    """How many waterskins the hero carries."""
    from app.apps.rpg.foundation.state import access as _sections

    pack = _safe_dict(_sections.inventory_state_of(_safe_dict(_sections.player_state_of(simulation)))).get("items")
    return sum(int(_safe_dict(item).get("qty", _safe_dict(item).get("quantity", 1)) or 0) for item in pack or ()
               if str(_safe_dict(item).get("item_id") or _safe_dict(item).get("id") or "") == WATERSKIN)


def waterskin_draught(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """A draught from the waterskin, as ``nourishment`` says it ({} when there is none to drink)."""
    skin = body_of(simulation)["waterskin"]
    if skin["draughts"] <= 0 or not waterskins(simulation):
        return {}
    quality = "poor" if skin["quality"] == "foul" else "plain"
    points = SIZES_ML["draught"] // ML_PER_POINT * QUALITY_RELIEF[quality] // 100
    return {"need": "thirst", "points": points, "quality": quality, "ml": SIZES_ML["draught"], "water": skin["quality"]}


def filled(simulation: Mapping[str, Any], *, quality: str = "clean", draughts: int | None = None) -> list[Any]:
    """The waterskin filled (to the brim, or by ``draughts``): water of another kind mixed in makes it all foul."""
    from app.apps.rpg.foundation.state.changes import WaterskinChanged

    room = WATERSKIN_DRAUGHTS * waterskins(simulation)
    skin = body_of(simulation)["waterskin"]
    if room <= 0:
        return []
    now_held = min(room, skin["draughts"] + (room if draughts is None else draughts))
    mixed = "foul" if quality == "foul" or (skin["quality"] == "foul" and skin["draughts"] > 0) else "clean"
    if now_held == skin["draughts"] and mixed == skin["quality"]:
        return []
    return [WaterskinChanged(draughts=now_held, quality=mixed)]


# A member with the hero eats and drinks before they are hungry: from here on, and they drink down to the second. At the
# warning itself, each sip came with its own complaint, and a turn's ten minutes had them over it again.
MEMBER_EATS_AT = 50
MEMBER_DRINKS_TO = 25


def expected_rise(simulation: Mapping[str, Any], need: str, minutes: int, activity: str) -> int:
    rate = RATES.get(activity, RATES["awake"])[need]
    return rate * minutes * _setting(simulation, need) // 600_000


def edible(simulation: Mapping[str, Any], need: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """What the pack holds that eases ``need`` (never a quest item, never spoiled), in the order a journey uses it:
    lowest quality first, fine last, smaller before larger."""
    from app.apps.rpg.foundation.state import access as _sections

    pack = _safe_dict(_sections.inventory_state_of(_safe_dict(_sections.player_state_of(simulation)))).get("items")
    rows = []
    for item in pack or ():
        item = _safe_dict(item)
        fed = nourishment(simulation, item)
        quest = item.get("quest_item") is True or str(item.get("category") or "").casefold() == "quest"
        if fed and fed["need"] == need and fed["quality"] != "spoiled" and not quest:
            rows.append((item, fed))
    return sorted(rows, key=lambda row: (QUALITIES.index(row[1]["quality"]), row[1]["points"]))


def provisions(simulation: Mapping[str, Any], *, minutes: int, activity: str, now: int,
               roll_key: str, hero: bool = True, member_activities: Mapping[str, str] | None = None) -> tuple[list[Any], dict[str, int]]:
    """On a journey (needs.md): before a stretch of ``minutes``, the hero eats and drinks from the pack only as much as
    keeps each need's projected value at its end below warning, as far as the pack allows; the waterskin before cups.
    The members with the hero then do the same (party.md, 4), sooner than the hero (``MEMBER_EATS_AT``); with ``hero``
    False, only they do (a turn's time in town, where the hero eats by choice). The changes, and what was eaten and drunk
    by name."""
    from app.apps.rpg.foundation.state.access import world_model_of
    from app.apps.rpg.foundation.state.changes import ItemRemoved, MemberNeedsChanged, WaterskinChanged
    from app.apps.rpg.foundation.state.reducer import reduce

    # Eating changes the hero, never the world: the trial document leaves the world model out (it is the bulk of a
    # campaign, copied at every meal otherwise), and each read sees the world as it is with the hero as fed so far.
    world = world_model_of(simulation)
    document: dict[str, Any] = {"simulation_state": {key: value for key, value in simulation.items()
                                                     if value is not world}}
    owned = False
    changes: list[Any] = []
    used: dict[str, int] = {}
    from app.apps.rpg.rules.belief.course import fasting

    for need in WITHOUT if hero else ():
        if need == "hunger" and fasting(simulation, now):
            continue  # a fasting hero eats nothing inside the fast's day, and still drinks (belief-and-culture.md, 6.2)
        for _ in range(20):  # a stretch is at most a few hours: a handful of meals at most
            sim = {**simulation, **simulation_state_of(document)}
            if body_of(sim)[need] + expected_rise(sim, need, minutes, activity) < NEED_WARNING_AT:
                break
            draught = waterskin_draught(sim) if need == "thirst" else {}
            if draught:
                skin = body_of(sim)["waterskin"]
                taken: list[Any] = [WaterskinChanged(draughts=skin["draughts"] - 1, quality=skin["quality"])]
                fed, name = draught, "waterskin"
            else:
                choice = edible(sim, need)
                if not choice:
                    break
                item, fed = choice[0]
                key = str(item.get("item_id") or item.get("id") or "")
                taken, name = [ItemRemoved(item_id=key, quantity=1)], str(item.get("name") or key)
            eased, _said = eaten(sim, fed, now=now, roll_key=f"{roll_key}:{need}:{len(changes)}", by="pack")
            document, _ = reduce(document, [*taken, *eased], owned=owned)
            owned = True  # the first reduce made the copy this one owns
            changes += [*taken, *eased]
            used[name] = used.get(name, 0) + 1
    # Then each member with the hero eats and drinks from the same pack by the same rule (party.md, 4), after the
    # hero: food that keeps their needs below warning, the waterskin before cups. No well-fed meal or sickness.
    for npc_id, _name, _needs in member_bodies(simulation):
        for need in WITHOUT:
            until = MEMBER_EATS_AT
            for _ in range(20):
                sim = {**simulation, **simulation_state_of(document)}
                now_needs = next((body for body_id, _n, body in member_bodies(sim) if body_id == npc_id), {})
                own = _member_activity(activity, npc_id, member_activities)
                if (not now_needs or not now_needs[need]
                        or now_needs[need] + expected_rise(sim, need, minutes, own) + 1 < until):  # the rise rounds up
                    break
                until = MEMBER_DRINKS_TO if need == "thirst" else until
                draught = waterskin_draught(sim) if need == "thirst" else {}
                if draught:
                    skin = body_of(sim)["waterskin"]
                    taken = [WaterskinChanged(draughts=skin["draughts"] - 1, quality=skin["quality"])]
                    fed, name = draught, "waterskin"
                else:
                    choice = edible(sim, need)
                    if not choice:
                        break
                    item, fed = choice[0]
                    key = str(item.get("item_id") or item.get("id") or "")
                    taken, name = [ItemRemoved(item_id=key, quantity=1)], str(item.get("name") or key)
                eased = [MemberNeedsChanged.model_validate({"npc_id": npc_id, need: -int(fed["points"])})]
                document, _ = reduce(document, [*taken, *eased], owned=owned)
                owned = True
                changes += [*taken, *eased]
                used[name] = used.get(name, 0) + 1
    return changes, used


def fills_freely(simulation: Mapping[str, Any], location_id: str) -> bool:
    """Whether water is had for the taking where the hero stands (needs.md): anywhere in a town or a city's district
    (its well), by a river or a lake, at a lake or a port."""
    from app.apps.rpg.foundation.state import access as _sections

    place = _safe_dict(_safe_dict(_safe_dict(_sections.world_model_of(simulation)).get("locations")).get(location_id))
    return forage_table(place)[0] == "free"


# -- foraging, filling and boiling (needs.md, Q-76): the ``provision`` mechanic -------------------------------------
FORAGE_MINUTES = 90
FILL_MINUTES = 10
BOIL_MINUTES = 30
CATCH_MINUTES = 60  # catching rain (weather-and-seasons.md, 2.3, Q-280): an hour's action with a waterskin
MELT_MINUTES = 30  # melting snow by a fire, which boils it clean
FORAGES_A_DAY = 2  # a place searched this often for food (and for water) in a day is searched out until the next
FORAGED_FOOD = {"item_id": "item:foraged_food", "name": "Foraged food", "category": "food"}
BUILDINGS = frozenset({"building", "interior", "venue", "room"})
# What a place gives, by the first matching row: water (how: "free", a difficulty, or "" refused; its quality) and
# food (a difficulty, or "" refused). Difficulties are the checks' scale (checks.md): fair is moderate.
_SITES: dict[str, tuple[str, str, str]] = {
    "lake": ("free", "clean", "moderate"), "port": ("free", "clean", "moderate"),
    "ruin": ("hard", "foul", "very_hard"), "cave": ("hard", "foul", "very_hard"),
    "dungeon": ("hard", "foul", "very_hard"), "mine": ("hard", "foul", "very_hard"),
    "grove": ("moderate", "clean", "moderate"), "forest": ("moderate", "clean", "moderate"),
}
_LANDS: dict[str, tuple[str, str, str]] = {
    "river": ("free", "clean", "moderate"), "lake": ("free", "clean", "moderate"),
    "forest": ("moderate", "clean", "moderate"), "hills": ("moderate", "clean", "moderate"),
    "plain": ("moderate", "clean", "moderate"), "temperate": ("moderate", "clean", "moderate"),
    "swamp": ("easy", "foul", "moderate"), "coast": ("hard", "clean", "moderate"),
    "mountain": ("moderate", "clean", "hard"), "tundra": ("moderate", "clean", "hard"),
    "desert": ("very_hard", "clean", "very_hard"), "volcanic": ("very_hard", "clean", "very_hard"),
    "urban": ("hard", "foul", "very_hard"),
}
_TERRAIN_ONLY = frozenset({"temperate", "tundra", "volcanic", "urban"})  # terrains no setting names
_DEFAULT_LAND = ("moderate", "clean", "moderate")  # a place the world says nothing of: open country


@dataclass(frozen=True)
class Provisioned:
    changes: list[Any] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()  # a forage's roll, as its die shows it (dice.md)


def _place(simulation: Mapping[str, Any], location_id: str) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    return _safe_dict(_safe_dict(_safe_dict(_sections.world_model_of(simulation)).get("locations")).get(location_id))


LAND = "land"  # a world model place's ground (``world/map_atlas.place_fields``): kind, site, size, setting, ...


def land_of(place: Mapping[str, Any]) -> dict[str, Any]:
    """A world model place's ground: kind, site, size, setting, terrain, settlement (absent ones "")."""
    return _safe_dict(place.get(LAND))


def ground_word(land: Mapping[str, Any]) -> str:
    """The word that says what a land without a listed site is: its setting where that names a land, else its region's
    terrain."""
    setting = str(land.get("setting") or "")
    return setting if setting in _LANDS and setting not in _TERRAIN_ONLY else str(land.get("terrain") or "")


def forage_table(place: Mapping[str, Any]) -> tuple[str, str, str]:
    """What a place gives by the table (needs.md), its first matching row: (water: "free", a difficulty or "";
    the water's quality; food: a difficulty, or "" when refused, "bought" in a settlement)."""
    place = land_of(place)
    if place.get("settlement"):
        return ("free", "clean", "bought")
    if str(place.get("kind") or "") in BUILDINGS:
        return ("", "clean", "")
    site = str(place.get("site") or "")
    if site in _SITES:
        return _SITES[site]
    return _LANDS.get(ground_word(place), _DEFAULT_LAND)


def _drunk_deep(simulation: Mapping[str, Any], *, now: int, turn_key: str) -> list[Any]:
    """The hero drinking their fill where water is free: as many draughts as their thirst takes, never fewer than one
    (a playtest's hero drank "their fill" of a cistern and was thirsty still, for it was one draught)."""
    draught = SIZES_ML["draught"] // ML_PER_POINT
    draughts = max(1, -(-body_of(simulation)["thirst"] // draught))
    return eaten(simulation, {"need": "thirst", "points": draught * draughts, "quality": "plain",
                              "ml": SIZES_ML["draught"] * draughts}, now=now, roll_key=turn_key)[0]


def members_drink(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """The members with the hero drink their fill beside them where water is free (party.md, 4), thirsty or not: one stood
    parched at the well the hero had drunk from, and one a little short of thirsty left it and started on the waterskin."""
    from app.apps.rpg.foundation.state.changes import MemberNeedsChanged
    from app.apps.rpg.rules.wording import listed

    thirsty = [(npc_id, name, needs["thirst"]) for npc_id, name, needs in member_bodies(simulation) if needs["thirst"]]
    names = [name for _id, name, _t in thirsty]
    return ([MemberNeedsChanged.model_validate({"npc_id": npc_id, "thirst": -thirst}) for npc_id, _n, thirst in thirsty],
            [f"{listed(names)} {'drink' if len(names) > 1 else 'drinks'} their fill too."] if names else [])


def _nothing_eaten(simulation: Mapping[str, Any]) -> list[str]:
    """Why an eating line fed no one: "I eat a meal", at seven with no stall open, was told of mines and forests."""
    if food := edible(simulation, "hunger"):
        return [f"You carry food: {', '.join(str(item.get('name') or 'food') for item, _ in food[:4])}. Say which you eat."]
    from app.apps.rpg.rules.economy.trade import wares_here

    return ["You carry nothing to eat.", *wares_here(simulation, only="food")]


def provision(simulation: Mapping[str, Any], how: str, *, turn_key: str, now: int, good: str = "") -> Provisioned:
    """Foraging for food or water (a seeded Wisdom check, 90 minutes, twice a day a place for each), filling the
    waterskin where water is free (10 minutes), or boiling its water clean (30 minutes). ``good``: the goods a
    gathering is for (professions.md, 8), any when not given."""
    from app.apps.rpg.foundation.state.changes import Foraged, WaterskinChanged
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.settings import check_shift

    if how == "gather":  # goods out of the ground (professions.md, 8)
        from app.apps.rpg.rules.crafts.stands import gather

        got = gather(simulation, good, turn_key=turn_key, now=now)
        return Provisioned(got.changes, got.lines, minutes=got.minutes, refused=got.refused, rolls=got.rolls)
    if how == "eat":
        return Provisioned(lines=_nothing_eaten(simulation), refused=True)
    here = routines.hero_location(simulation)
    water_how, water, food_how = forage_table(_place(simulation, here))
    skin = body_of(simulation)["waterskin"]
    has_skin = waterskins(simulation) > 0
    if how == "boil":
        if not has_skin or skin["draughts"] <= 0 or skin["quality"] != "foul":
            return Provisioned(lines=["You have no foul water to boil."], refused=True)
        return Provisioned([WaterskinChanged(draughts=skin["draughts"], quality="clean")],
                           ["You make a fire and boil your water clean."], minutes=BOIL_MINUTES)
    if how == "fill" and water_how != "free":
        from_sky = _from_the_sky(simulation, here, now=now, has_skin=has_skin)
        if from_sky is not None:
            return from_sky
    if how == "fill" or (how == "forage_water" and water_how == "free"):
        if water_how != "free":
            return Provisioned(lines=["There is no water here to fill from; you would have to search for it."
                                      if water_how else "There is no water to be had in here."], refused=True)
        thirsty = body_of(simulation)["thirst"] >= NEED_WARNING_AT
        members, who = members_drink(simulation)
        if not has_skin:
            return Provisioned([*_drunk_deep(simulation, now=now, turn_key=turn_key), *members],
                               ["You have no waterskin; you drink your fill here.", *who], minutes=FILL_MINUTES)
        topped = filled(simulation, quality=water)
        if not topped and not thirsty and not members:
            return Provisioned(lines=["You aren't thirsty, and your waterskin is already full."], refused=True)
        drunk = _drunk_deep(simulation, now=now, turn_key=turn_key) if thirsty else []
        line = ("You drink your fill and fill your waterskin." if topped and drunk
                else "You drink your fill; your waterskin is full already." if drunk
                else "You fill your waterskin." if topped else "Your waterskin is full already.")
        return Provisioned([*topped, *drunk, *members], [line, *who], minutes=FILL_MINUTES)
    kind = "water" if how == "forage_water" else "food"
    difficulty = water_how if kind == "water" else food_how
    if difficulty == "bought":
        return Provisioned(lines=["There is nothing to forage here: food is bought in town."], refused=True)
    if not difficulty:
        return Provisioned(lines=[f"There is no {kind} to be found in here."], refused=True)
    if kind == "water" and has_skin and not filled(simulation, quality=water):
        return Provisioned(lines=["Your waterskin is already full; drink from it first."], refused=True)
    day = now // DAY
    searched = _safe_dict(body_of(simulation)["foraged"].get(here))
    if int(searched.get("day", -1)) == day and int(searched.get(kind) or 0) >= FORAGES_A_DAY:
        return Provisioned(lines=[f"You have searched this place for {kind} already today; there is no more to find "
                                  "until tomorrow."], refused=True)
    target = DIFFICULTIES[difficulty] + check_shift(simulation)
    if kind == "food":  # the season and the recent rain (weather-and-seasons.md, 2.3; Off: none), and burnt ground
        from app.apps.rpg.rules import weather
        from app.apps.rpg.rules.nature import burnt

        target = weather.forage(simulation, weather.here(simulation, here, now)).of(target)
        target += burnt.forage(simulation, here, now)
    from app.apps.rpg.rules import rolls

    natural = rolls.d20(f"forage.{kind}|{turn_key}|{here}").natural
    terms = [rolls.term("Wisdom", attribute_modifier(simulation, "wisdom"))]
    bonus = rolls.total(terms)
    total = natural + bonus
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    changes: list[Any] = [Foraged(location_id=here, day=day, kind=kind)]
    found = total >= target or natural == 20
    shown = (die("Forage for food" if kind == "food" else "Search for water", natural, bonus=bonus, against=target,
                 result="success" if found else "failure", chosen=True, terms=terms),)
    if not found:
        return Provisioned(changes, [f"You search for {kind} ({roll}) and find none."], minutes=FORAGE_MINUTES,
                           rolls=shown)
    if kind == "food":
        from app.apps.rpg.rules.interactions.gear_items import make

        changes.append(make(simulation, FORAGED_FOOD["item_id"], fallback={
            "name": FORAGED_FOOD["name"], "type": FORAGED_FOOD["category"]},
            fields={"kcal": SIZES_KCAL["meal"], "quality": "plain"}))
        return Provisioned(changes, [f"You search for food ({roll}) and find enough for a meal."],
                           minutes=FORAGE_MINUTES, rolls=shown)
    if has_skin:
        changes += filled(simulation, quality=water)
        said = "and fill your waterskin" + (", though the water is foul" if water == "foul" else "")
    else:
        drunk, _said = eaten(simulation, {"need": "thirst", "points": SIZES_ML["cup"] // ML_PER_POINT,
                                          "quality": "poor" if water == "foul" else "plain", "ml": SIZES_ML["cup"],
                                          "water": water}, now=now, roll_key=turn_key)
        changes += drunk
        said = "and drink what you can, having no waterskin"
    return Provisioned(changes, [f"You search for water ({roll}) {said}."], minutes=FORAGE_MINUTES, rolls=shown)


def _from_the_sky(simulation: Mapping[str, Any], here: str, *, now: int, has_skin: bool) -> Provisioned | None:
    """Water where none is free (weather-and-seasons.md, 2.3, Q-280), or ``None`` when the sky gives none (or
    Settings → Weather is Off): rain caught into the waterskin over an hour in the open, filling it by the share of
    that hour it rained hard enough; or snow, where it lies or falls, melted and boiled by a fire in 30 minutes."""
    from app.apps.rpg.rules import weather

    if weather.scale(simulation) == "off":
        return None
    reading = weather.here(simulation, here, now)
    if reading.sheltered:
        return None
    raining = weather.rain_minutes(simulation, reading.region, now, now + 1) > 0
    if not raining and not weather.snowy(reading):
        return None
    if not has_skin:
        return Provisioned(lines=["You have nothing to catch it in." if raining
                                  else "You have nothing to melt the snow into."], refused=True)
    room = WATERSKIN_DRAUGHTS * waterskins(simulation) - body_of(simulation)["waterskin"]["draughts"]
    if room <= 0:
        return Provisioned(lines=["Your waterskin is already full."], refused=True)
    if not raining:
        return Provisioned(filled(simulation), ["You melt snow by a fire and boil it: your waterskin is full."],
                           minutes=MELT_MINUTES)
    caught = weather.rain_minutes(simulation, reading.region, now, now + CATCH_MINUTES)
    draughts = WATERSKIN_DRAUGHTS * waterskins(simulation) * caught // CATCH_MINUTES
    topped = filled(simulation, draughts=draughts) if draughts else []
    if caught >= CATCH_MINUTES:
        said = "You catch the rain for an hour: your waterskin is full." if not topped or draughts >= room else \
            "You catch the rain for an hour."
    else:
        share = {0: "nothing", 1: "a little"}.get(draughts, f"{draughts} draughts")
        said = (f"The rain eases after {caught} minutes; you catch {share}." if draughts < room
                else f"The rain eases after {caught} minutes, but your waterskin is full.")
    return Provisioned(topped, [said], minutes=CATCH_MINUTES)


def graded_items(world_model: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's items with each food's and drink's quality (needs.md): its own when authored, else read from its
    price where it is sold (the dearest offer's, a unit) against the median of its kind's: poor under half, good from
    twice, fine from four times, else plain. Read once, at launch and by the upgrade; prices never change it."""
    def copper(price: Any) -> int:
        price = _safe_dict(price)
        return sum(int(price.get(coin) or 0) * value for coin, value in (("gold", 100), ("silver", 10), ("copper", 1)))

    priced: dict[str, int] = {}
    for rows in _safe_dict(world_model.get("offers")).values():
        for offer in rows if isinstance(rows, list) else ():
            offer = _safe_dict(offer)
            if offer.get("staple") is True:
                continue
            for added in _safe_dict(offer.get("effects")).get("items_added") or ():
                added = _safe_dict(added)
                each = copper(offer.get("price")) // max(1, int(added.get("quantity") or 1))
                key = str(added.get("item_id") or "")
                if key and each > 0:
                    priced[key] = max(priced.get(key, 0), each)
    items = [dict(_safe_dict(row)) for row in world_model.get("items") or ()]
    kinds = {str(row.get("id") or ""): str(row.get("type") or "").casefold() for row in items}
    medians: dict[str, int] = {}
    for group in (FOOD_KINDS, DRINK_KINDS):
        prices = sorted(price for key, price in priced.items() if kinds.get(key) in group)
        for kind in group:
            medians[kind] = prices[len(prices) // 2] if prices else 0
    for row in items:
        kind = kinds.get(str(row.get("id") or ""), "")
        if kind not in FOOD_KINDS | DRINK_KINDS or row.get("quality") in QUALITY_RELIEF:
            continue
        price, middle = priced.get(str(row.get("id") or ""), 0), medians.get(kind, 0)
        row["quality"] = ("plain" if not price or not middle else "poor" if 2 * price < middle
                          else "fine" if price >= 4 * middle else "good" if price >= 2 * middle else "plain")
    return items

"""Wayside encounters (docs/rpg/design/encounters.md; owner decisions Q-86 to Q-90). Pure.

Besides a creature barring the way, the wild's roads hold people and trouble: a hostile band that asks a toll, a
traveller with wares, others fighting (a caravan set upon), a situation to deal with (a hurt traveller, a flooded
ford), and the game master's own encounters shaped from the region's lore. Each kind has its Settings row (Q-89).

The game master casts the encounters ahead, a region's deck at a time (``narration/game_master/wayside_call.py``);
each card is checked here before it is stored and again when it is folded in (``fold_card``): new people only, its
creatures from the world's bestiary and its factions and pressures the world's own (Q-87), no number or secret in
its words. Code decides the rest: whether one is met (a seeded roll on arriving where no one lives, ``due``), its
band's strength and toll (Q-90), the checks, who wins a fight the hero stands aside from (Q-88), and what is kept.

An encounter's strangers join the world's people while it lasts, so talking, trading and fighting with them are the
owning rules'. When it ends (``settle``, or the hero's own choice, ``act``) they leave the world, unless something
notable passed between them and the hero (Q-86): a trade, a quest, a life spared, help given. Those stay, people who
roam where they were met.

A **hold-up** (docs/rpg/design/travel-modes.md, section 10) is a hostile band stopping a line the hero rides: it opens
no fight at once but stands with three choices, pay its toll, stand aside for the line's guards (made as people while
it lasts, never kept), or help them. Its end is this rule's like any encounter's, and says when it ended to the trip
(``TripEventResolved``).
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ChallengerMet,
    EncounterAdvanced,
    EncounterEnded,
    EncounterOpened,
    HpChanged,
    PresenceChanged,
    QuestOffered,
    RegardChanged,
    StateChange,
    TradeRemembered,
    TripEventResolved,
    WaysideCardAdded,
)
from app.apps.rpg.rules import routines

KINDS = ("hostile", "traveller", "skirmish", "situation", "special")
SHAPES = ("hostile", "traveller", "skirmish", "situation")  # what a game master's special plays as
SETTING_OF = {"hostile": "road_encounters", "traveller": "traveller_encounters", "skirmish": "others_fights",
              "situation": "situation_encounters", "special": "special_encounters"}
# The chance of each kind on arriving where no one lives, in per cent at Normal; hostile kinds count double where a
# region's pressure is above the floor (its roads hold danger). One roll decides which, if any.
BASE_CHANCE = {"hostile": 6, "traveller": 8, "skirmish": 4, "situation": 6, "special": 4}
DANGER_WEIGHT = 2
DECK_WANTED = 1  # the cards of each kind a region's deck is kept stocked with
DECK_MOST = 3  # and the most of a kind it holds
MOST_CARDS = 6  # cards a call may cast
STRANGERS = {"hostile": (1, 4), "traveller": (1, 2), "situation": (0, 1)}
SIDE_MOST = 3
MOST_SELLS = 6
CAPS = {"title": 80, "told": 300, "name": 48, "calling": 60, "line": 200, "description": 160, "try": 60,
        "success": 240, "failure": 240}
SELL_KINDS = ("meal", "drink", "shop_goods")
VALUES = ("cheap", "ordinary", "dear")
# A band's toll (Q-90): a fifth of the purse, at least two of the world's meals and at most forty.
TOLL_SHARE = 5
TOLL_MEALS = (2, 40)
SITUATION_DIFFICULTY = "moderate"
HAZARD_DAMAGE = (2, 4)  # a hazard tried and failed: a seeded blow, never the last of the hero's health
HELPED_REGARD = 20  # those the hero helped (a side joined and won, a person in trouble)
STOOD_ASIDE_REGARD = -10  # the side that lost a fight the hero watched (Q-88: regard only, never a faction's)
HELP_XP = 20  # a fight joined and won against people, who yield and pay no experience of their own
STAND_ASIDE_MINUTES = 10
TRY_MINUTES = 10
_DIGITS = re.compile(r"\d")


@dataclass
class Acted:
    changes: list[StateChange]
    lines: list[str]
    minutes: int = 0
    refused: bool = False
    fought: bool = False  # the hero's choice led to blows (a side joined): a turn of a fight
    open_turn: bool = False  # and that turn is the hero's still: nothing is told yet (action-points.md, 8)
    record: dict[str, Any] = field(default_factory=dict)
    rolls: tuple[dict[str, Any], ...] = ()  # the hero's rolls, as their dice show them (dice.md)


# -- reading -------------------------------------------------------------------------------------------------------------
def _wayside(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.wayside_of(simulation))


def encounter_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The wayside encounter under way, or ``{}``."""
    return _d(_wayside(simulation).get("encounter"))


def deck(simulation: Mapping[str, Any], region_id: str) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_wayside(simulation).get("deck")).get(region_id))]


def drawn(simulation: Mapping[str, Any], region_id: str) -> int:
    return int(_d(_wayside(simulation).get("drawn")).get(region_id) or 0)


def region_of(simulation: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place_id)).get("region_id"))


def shape_of(card: Mapping[str, Any]) -> str:
    """What a card plays as: its kind, or a special's shape."""
    return _s(card.get("shape")) if _s(card.get("kind")) == "special" else _s(card.get("kind"))


def allowed(simulation: Mapping[str, Any]) -> list[str]:
    """The kinds of encounter the campaign's settings let come (Q-89)."""
    from app.apps.rpg.rules.settings import amount

    return [kind for kind in KINDS if amount(simulation, SETTING_OF[kind]) > 0]


def _card_names(card: Mapping[str, Any]) -> set[str]:
    rows = [*_l(card.get("strangers")), *(person for side in _l(card.get("sides")) for person in _l(_d(side).get("strangers")))]
    return {_s(_d(person).get("name")).casefold() for person in rows if _s(_d(person).get("name"))}


def _dealt_names(simulation: Mapping[str, Any]) -> set[str]:
    """The names of the strangers on every region's cards: a name is one person's, across the world's decks too."""
    return {name for cards in _d(_wayside(simulation).get("deck")).values() for card in _l(cards)
            for name in _card_names(_d(card))}


def usable(simulation: Mapping[str, Any], region_id: str) -> list[dict[str, Any]]:
    """``region_id``'s cards that can still be met: none whose stranger now shares a name with one of the world's
    people (a town peopled since it was cast); such a card is never met, and leaves the deck when the next is added."""
    from app.apps.rpg.rules.inventions import _known_names

    names = _known_names(simulation)
    return [card for card in deck(simulation, region_id) if not _card_names(card) & names]


def wanted(simulation: Mapping[str, Any], region_id: str) -> dict[str, int]:
    """The cards of each allowed kind ``region_id``'s deck lacks."""
    held = usable(simulation, region_id)
    return {kind: DECK_WANTED - sum(1 for card in held if _s(card.get("kind")) == kind) for kind in allowed(simulation)
            if sum(1 for card in held if _s(card.get("kind")) == kind) < DECK_WANTED}


def _level(simulation: Mapping[str, Any]) -> int:
    return max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))


def _people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.world_model_of(simulation)).get("npcs"))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_people(simulation).get(npc_id)).get("name")) or npc_id


# -- the game master's cards (Q-87) --------------------------------------------------------------------------------------
def _text(row: Mapping[str, Any], key: str) -> str:
    return " ".join(_s(row.get(key)).split())[: CAPS.get(key, 200)]


def _stranger(row: Any) -> dict[str, Any]:
    row = _d(row)
    made = {key: _text(row, key) for key in ("name", "calling", "line")}
    sells = []
    for sale in _l(row.get("sells"))[:MOST_SELLS]:
        sale = _d(sale)
        if _text(sale, "name") and _s(sale.get("kind")) in SELL_KINDS:
            sells.append({"name": _text(sale, "name"), "kind": _s(sale.get("kind")),
                          "value": _s(sale.get("value")) if _s(sale.get("value")) in VALUES else "ordinary",
                          "description": _text(sale, "description")})
    return {**made, **({"sells": sells} if sells else {})}


def checked_card(simulation: Mapping[str, Any], card: Mapping[str, Any]) -> tuple[dict[str, Any], str]:
    """A card as code keeps it, and ``""``; or ``{}`` and why it is refused."""
    from app.apps.rpg.rules.budgets import encounter_fits
    from app.apps.rpg.rules.checks import CHECK_KINDS
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
    from app.apps.rpg.rules.consequences import names_a_secret_here
    from app.apps.rpg.rules.inventions import _known_names

    kind = _s(card.get("kind"))
    if kind not in KINDS:
        return {}, f"no kind of encounter: {kind or '?'}"
    shape = _s(card.get("shape")) if kind == "special" else kind
    if shape not in SHAPES:
        return {}, "a special plays as a hostile band, a traveller, a fight or a situation"
    made: dict[str, Any] = {"kind": kind, **({"shape": shape} if kind == "special" else {}),
                            "title": _text(card, "title"), "told": _text(card, "told")}
    if not made["title"] or not made["told"]:
        return {}, "a card has a title and what the hero sees"
    world = _d(_sections.world_model_of(simulation))
    for key, held in (("faction_id", _d(world.get("groups"))), ("pressure_id", _pressure_ids(simulation))):
        if _s(card.get(key)):
            if _s(card.get(key)) not in held:  # never a new faction or pressure (Q-87)
                return {}, f"{key} names none of the world's"
            made[key] = _s(card.get(key))
    strangers: list[dict[str, Any]] = []
    if shape == "skirmish":
        sides = [_d(side) for side in _l(card.get("sides"))]
        if len(sides) != 2:
            return {}, "others' fight has two sides"
        made["sides"] = []
        for side in sides:
            row: dict[str, Any] = {"name": _text(side, "name")}
            if not row["name"]:
                return {}, "each side has a name"
            if _s(side.get("creature_id")):
                creature = campaign_creature_definition(simulation, _s(side.get("creature_id")))
                count = side.get("count", 1)
                if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= SIDE_MOST:
                    return {}, f"a side's creatures number one to {SIDE_MOST}"
                if creature is None:  # creatures only from the world's bestiary (Q-87)
                    return {}, "a side's creature is none of the world's"
                if creature.get("boss") or not encounter_fits(simulation, [creature] * count, _level(simulation)):
                    return {}, "a side's creatures are beyond the hero's danger budget"
                row.update(creature_id=_s(creature.get("definition_id")) or _s(side.get("creature_id")), count=count)
            else:
                people = [_stranger(person) for person in _l(side.get("strangers"))[:SIDE_MOST]]
                if not people:
                    return {}, "a side is people or one of the world's creatures"
                row["strangers"] = people
                strangers += people
            made["sides"].append(row)
        if not any(side.get("strangers") for side in made["sides"]):
            return {}, "others' fight has people on one side at least"
    else:
        least, most = STRANGERS[shape]
        strangers = [_stranger(person) for person in _l(card.get("strangers"))[:most]]
        if len(strangers) < least:
            return {}, f"a {shape} encounter has {least} stranger{'s' if least > 1 else ''} at least"
        made["strangers"] = strangers
    if shape == "situation":
        check = _s(card.get("check"))
        if check not in CHECK_KINDS:
            return {}, f"a situation's check is one of {', '.join(CHECK_KINDS)}"
        made.update(check=check, hazard=card.get("hazard") is True, **{key: _text(card, key)
                                                                       for key in ("try", "success", "failure")})
        if not made["try"] or not made["success"] or not made["failure"]:
            return {}, "a situation says what trying is called, and what success and failure are"
    names = _known_names(simulation) | _dealt_names(simulation)  # the world's people, and every deck's strangers
    seen: set[str] = set()
    for person in strangers:
        name = person["name"].casefold()
        if not name or not person["calling"]:
            return {}, "each stranger has a name and a calling"
        if name in names or name in seen:  # new people only (Q-87)
            return {}, f"{person['name']} clashes with a name the world has"
        seen.add(name)
    texts = [made["title"], made["told"], *(made.get(key, "") for key in ("try", "success", "failure")),
             *(person[key] for person in strangers for key in ("name", "calling", "line")),
             *(_s(_d(sale).get(key)) for person in strangers for sale in _l(person.get("sells"))
               for key in ("name", "description")),
             *(_s(side.get("name")) for side in made.get("sides", ()))]
    if any(_DIGITS.search(text) for text in texts):
        return {}, "numbers are code's: a card's words name none"
    if any(text and names_a_secret_here(simulation, text) for text in texts):
        return {}, "it names a secret"
    return made, ""


def _card_creatures(simulation: Mapping[str, Any], card: Mapping[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    return [_d(campaign_creature_definition(simulation, _s(_d(side).get("creature_id"))))
            for side in _l(card.get("sides")) if _s(_d(side).get("creature_id"))]


def creatures_live_in(simulation: Mapping[str, Any], card: Mapping[str, Any], region_id: str) -> bool:
    """Whether a card's creatures each live somewhere in the region (enemies.md, 2)."""
    from app.apps.rpg.rules.ecology import lives_in_region

    return all(lives_in_region(simulation, creature, region_id) for creature in _card_creatures(simulation, card))


def _lives_here(simulation: Mapping[str, Any], card: Mapping[str, Any], place_id: str) -> bool:
    """Whether a card's creatures each live at the place the hero has reached: a card whose don't stays in the deck
    for a place where they do (enemies.md, 2)."""
    from app.apps.rpg.rules.ecology import lives_at

    return all(lives_at(simulation, creature, place_id) for creature in _card_creatures(simulation, card))


def _pressure_ids(simulation: Mapping[str, Any]) -> set[str]:
    world = _d(_sections.world_model_of(simulation))
    return {_s(_d(row).get("pressure_id")) for row in _l(world.get("pressures")) if _s(_d(row).get("pressure_id"))}


def fold_card(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A card the game master cast for a region, checked again and added to its deck (``WaysideCardAdded``)."""
    from app.apps.rpg.foundation.state.proposals import Folded, refused

    simulation = _d(_sections.simulation_state_of(document))
    region_id, card_id = _s(payload.get("region_id")), _s(payload.get("card_id"))
    places = _d(_d(_sections.world_model_of(simulation)).get("locations"))
    if not region_id or not any(_s(_d(row).get("region_id")) == region_id for row in places.values()):
        return refused("a wayside card names one of the world's regions")
    if not card_id:
        return refused("a wayside card has its id")
    made, why = checked_card(simulation, _d(payload.get("card")))
    if why:
        return refused(why)
    if not creatures_live_in(simulation, made, region_id):
        return refused(f"a side's creature lives nowhere in {region_id}")
    if made["kind"] not in allowed(simulation):
        return refused(f"the campaign's settings bring no {made['kind']} encounters")
    if sum(1 for card in usable(simulation, region_id) if _s(card.get("kind")) == made["kind"]) >= DECK_MOST:
        return refused(f"{region_id}'s deck holds its {made['kind']} encounters")
    if card_id in {_s(card.get("card_id")) for card in deck(simulation, region_id)} | {
            _s(_d(row).get("card_id")) for row in _l(_wayside(simulation).get("met"))}:
        return refused(f"{card_id} is dealt already")
    meetable = {_s(card.get("card_id")) for card in usable(simulation, region_id)}
    dropped = tuple(_s(card.get("card_id")) for card in deck(simulation, region_id)
                    if _s(card.get("card_id")) not in meetable)
    return Folded([WaysideCardAdded(region_id=region_id, card={**made, "card_id": card_id}, dropped=dropped)])


# -- meeting one -----------------------------------------------------------------------------------------------------------
def due(simulation: Mapping[str, Any], *, turn_key: str) -> dict[str, Any] | None:
    """The card drawn where the hero has just arrived, or ``None``: only where no one lives (and not in a site's
    rooms), with no fight under way nor an encounter here, on one seeded roll against each allowed kind's chance.
    An encounter the hero walked away from does not stand in the way: the turn ends it (``passed``) before this one
    opens."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.pressures import dangerous
    from app.apps.rpg.rules.settings import amount

    here = routines.hero_location(simulation)
    place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(here))
    region = region_of(simulation, here)
    if (not region or place.get("site_id") or not routines.is_wild(simulation)
            or _s(encounter_of(simulation).get("place")) == here
            or _d(_sections.combat_state_of(simulation)).get("active") is True):
        return None
    from app.apps.rpg.rules.belief.law import sanctuary_held
    from app.apps.rpg.rules.word.challengers import due as challenger_due

    # In sanctuary no one who would attack the hero starts a fight (belief-and-culture.md, 10.1): no challenger, no
    # hostile band; a traveller or others' trouble may still come by.
    sheltered = sanctuary_held(simulation, here, routines.clock(simulation))
    challenger = None if sheltered else challenger_due(simulation, here, turn_key=turn_key)  # news, Q-418
    if challenger is not None:
        return challenger
    cards = [card for card in usable(simulation, region) if not (sheltered and _s(card.get("kind")) == "hostile")]
    if not cards:
        return None
    from app.apps.rpg.rules.economy.carrying import worth
    from app.apps.rpg.rules.economy.figures import K, LOAD_WORTH_DOUBLES

    roll = deterministic_roll(f"wayside|{here}|{turn_key}", 1, 100)
    edge, danger = 0, dangerous(simulation, region)
    from app.apps.rpg.rules import weather

    sky = weather.here(simulation, here) if weather.scale(simulation) != "off" else None  # who is out (2.3)
    laden_k = K + min(K, worth(simulation) * K // LOAD_WORTH_DOUBLES)  # a loaded hero is a target (world-economy.md)
    for kind in KINDS:
        chance = BASE_CHANCE[kind] * amount(simulation, SETTING_OF[kind]) // 100
        chance *= DANGER_WEIGHT if danger and kind in {"hostile", "skirmish"} else 1
        chance = chance * laden_k // K if kind == "hostile" else chance
        chance = weather.wayside(simulation, sky, kind).of(chance) if sky is not None else chance
        if roll <= edge + chance:
            return next((card for card in cards if _s(card.get("kind")) == kind and _lives_here(simulation, card, here)),
                        None)
        edge += chance
    return None


NIGHT_HOURS = 8
CAMP_SHARE = 2  # a camp's chance is the road's hostile chance divided by this (Q-184)


def in_the_wild(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero stands where a camp could be come upon: never in a settlement, nor in a site's rooms."""
    here = routines.hero_location(simulation)
    place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(here))
    return bool(region_of(simulation, here)) and not place.get("site_id") and routines.is_wild(simulation)


def _camp_chance(simulation: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
    """The hostile band that could come at a camp here tonight and its chance in a hundred; ({}, 0) for none: only in
    the wild, with no encounter or fight here, at half the road's hostile chance by the ``camp_encounters`` setting
    (doubled in a dangerous region, as on the road)."""
    from app.apps.rpg.rules.pressures import dangerous
    from app.apps.rpg.rules.settings import amount

    here = routines.hero_location(simulation)
    region = region_of(simulation, here)
    if (not in_the_wild(simulation) or encounter_of(simulation)
            or _d(_sections.combat_state_of(simulation)).get("active") is True):
        return {}, 0
    cards = [card for card in usable(simulation, region) if _s(card.get("kind")) == "hostile"]
    if not cards:
        return {}, 0
    chance = BASE_CHANCE["hostile"] * amount(simulation, "camp_encounters") // 100 // CAMP_SHARE
    chance *= DANGER_WEIGHT if dangerous(simulation, region) else 1
    from app.apps.rpg.rules import weather

    if weather.scale(simulation) != "off":  # a storm keeps some bands in (weather-and-seasons.md, 2.3)
        chance = weather.wayside(simulation, weather.here(simulation, here), "hostile").of(chance)
    return cards[0], chance


def camp_due(simulation: Mapping[str, Any], *, turn_key: str) -> dict[str, Any] | None:
    """A hostile band that comes at the hero's camp in the night (Q-184, party.md, 3), or ``None``, on a seeded roll
    of its chance; a ward worked on the camp halves that, never to nothing (powers.md, 10)."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.powers.wards import camp_warded

    card, chance = _camp_chance(simulation)
    here = routines.hero_location(simulation)
    if chance > 0 and camp_warded(simulation, here):
        chance = max(1, chance // 2)
    return card if card and deterministic_roll(f"camp|{here}|{turn_key}", 1, 100) <= chance else None


def band_within(simulation: Mapping[str, Any], hours: int, *, turn_key: str) -> dict[str, Any] | None:
    """The hostile band that comes upon hours spent awake at work in the wild (powers.md, 10), or ``None``: a camp's own
    chance, by the hours' share of a night of eight."""
    from app.apps.rpg.rules.combat.runtime_core import combat_seed, deterministic_roll

    card, chance = _camp_chance(simulation)
    seed = combat_seed({}, "power:band", _s(_sections.rng_seed_of(simulation)), turn_key, routines.hero_location(simulation))
    return card if card and deterministic_roll(seed, 1, 100 * NIGHT_HOURS) <= chance * hours else None


def toll_for(simulation: Mapping[str, Any]) -> int:
    """What a band asks to let the hero pass (Q-90): a fifth of their purse and of the trade goods' worth they carry,
    within two and forty of the world's meals."""
    from app.apps.rpg.rules.economy.carrying import worth
    from app.apps.rpg.rules.economy.pricing import staple_price
    from app.apps.rpg.rules.economy.trade import purse

    meal = staple_price(_sections.world_model_of(simulation) or {}, "meal")
    return max(meal * TOLL_MEALS[0], min(meal * TOLL_MEALS[1], (purse(simulation) + worth(simulation)) // TOLL_SHARE))


def band_rank(level: int) -> str:
    """How a hostile band fights, by the hero's level: hardy at first, fighters from the third."""
    return "hardy" if level < 3 else "fighter"


def band_size(level: int) -> int:
    """How many of a band stand against the hero: one more for every three levels, four at most."""
    return max(1, min(4, 1 + level // 3))


def _row(encounter_id: str, npc_id: str, person: Mapping[str, Any], here: str) -> dict[str, Any]:
    return {"id": npc_id, "name": _s(person.get("name")), "role": _s(person.get("calling")),
            "description": _s(person.get("line")), "location_id": here, "stranger": encounter_id}


def _seller(simulation: Mapping[str, Any], npc_id: str, person: Mapping[str, Any], here: str) -> dict[str, Any]:
    """A travelling seller's stall where they stand, and their wares at the world's prices (never the model's)."""
    from app.apps.rpg.rules.population import _offer, price_for

    world = _d(_sections.world_model_of(simulation))
    offers = [_offer(npc_id, _s(person.get("name")), here,
                     {"name": sale["name"], "kind": sale["kind"], "description": sale.get("description", ""),
                      "price": price_for(world, sale["kind"], sale.get("value", "ordinary"))})
              for sale in (_d(row) for row in _l(person.get("sells")))]
    return {"provider": {"provider_id": npc_id, "provider_name": _s(person.get("name")), "location_id": here,
                         "service_kinds": sorted({_s(row.get("service_kind")) for row in offers})},
            "offers": offers}


def open_encounter(simulation: Mapping[str, Any], card: Mapping[str, Any], *, turn_key: str, camp: bool = False,
                   surprised: bool = False, seen_first: bool = False, toward: str = ""
                   ) -> tuple[list[StateChange], list[str], int]:
    """A drawn card met where the hero stands: its strangers here, and for a hostile band its fight, barring the way
    with its toll asked (the hero chooses first). At a ``camp`` (Q-184) the band comes to fight, asking nothing, and a
    party caught asleep (``surprised``) takes its first blows; one that saw it coming (``seen_first``: a scout ahead,
    a ready watch) starts with no foe beside it (combat.md, part 3). A traveller tells the hero the word of the
    settlement they come from: the one the journey heads for (``toward``), else the nearest (living-world.md,
    section 3, Q-448). The changes, what the narrator is told, and the fight's minutes."""
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.combat.fighters import person_in_fight

    here = routines.hero_location(simulation)
    card_id = _s(card.get("card_id"))
    encounter_id = f"{card_id}@{turn_key}"
    shape = shape_of(card)
    level = _level(simulation)
    persons: list[tuple[str, dict[str, Any]]] = []  # each stranger's id and the card's row
    sides: list[dict[str, Any]] = []
    if shape == "skirmish":
        for index, side in enumerate(_l(card.get("sides"))):
            side = _d(side)
            ids = []
            for person in _l(side.get("strangers")):
                npc_id = f"{card_id}:{len(persons) + 1}"
                persons.append((npc_id, _d(person)))
                ids.append(npc_id)
            sides.append({"name": _s(side.get("name")), "strangers": ids,
                          **({"creature_id": _s(side.get("creature_id")), "count": int(side.get("count") or 1)}
                             if _s(side.get("creature_id")) else {})})
    else:
        rows = [_d(person) for person in _l(card.get("strangers"))]
        if shape == "hostile":
            rows = rows[:band_size(level)]
        persons = [(f"{card_id}:{index + 1}", row) for index, row in enumerate(rows)]
    people = []
    for npc_id, person in persons:
        made: dict[str, Any] = {"npc": _row(encounter_id, npc_id, person, here)}
        if shape == "traveller" and _l(person.get("sells")):
            made.update(_seller(simulation, npc_id, person, here))
        people.append(made)
    encounter: dict[str, Any] = {
        "encounter_id": encounter_id, "card_id": card_id, "region_id": region_of(simulation, here), "place": here,
        "kind": _s(card.get("kind")), "shape": shape, "title": _s(card.get("title")), "told": _s(card.get("told")),
        "strangers": [npc_id for npc_id, _ in persons], "helped": [], "traded": [],
        **({"sides": sides} if sides else {}),
        **({"situation": {key: card.get(key) for key in ("check", "hazard", "try", "success", "failure")}}
           if shape == "situation" else {}),
        **{key: _s(card.get(key)) for key in ("faction_id", "pressure_id") if _s(card.get(key))}}
    present = routines.present_now(simulation)[1]
    lines = [_s(card.get("told"))]
    caravan = _caravan_side(simulation, sides, encounter["region_id"])
    if caravan:
        encounter["caravan"] = caravan
        lines.append(caravan.pop("told"))
    changes: list[StateChange] = []
    minutes = 0
    if shape == "hostile" and persons:
        toll = 0 if camp else toll_for(simulation)
        band = tuple(person_in_fight(npc_id, {"name": _s(person.get("name")), "role": _s(person.get("role"))},
                                     rank=band_rank(level))
                     for npc_id, person in persons)
        met = fight(simulation, action="confront", turn_key=turn_key, band=band, toll=toll, surprised=surprised,
                    seen_first=seen_first)
        if met is not None and not met.refused:
            encounter["combat_id"] = _s(_d(_sections.combat_state_of(met.report)).get("encounter_id"))
            from app.apps.rpg.rules.economy.trade import coins

            lines += [*([f"They want {coins(toll, simulation)} to let you pass."] if toll else []), *met.lines]
            changes, minutes = list(met.changes), met.minutes
    opened: list[StateChange] = [
        *([ChallengerMet(day=routines.clock(simulation) // routines.MINUTES_PER_DAY)] if card.get("challenger") else []),
        EncounterOpened(encounter=encounter, people=people),
        PresenceChanged(location_id=here, present_npc_ids=tuple(dict.fromkeys([*present, *encounter["strangers"]])))]
    if shape == "traveller" and persons:
        from app.apps.rpg.rules.word.brought import traveller_tells

        heard, news = traveller_tells(simulation, place=here, toward=toward)
        opened += heard
        lines += [f"They bring word: {line}" for line in news]
    return [*opened, *changes], [line for line in lines if line], minutes


def _caravan_side(simulation: Mapping[str, Any], sides: Sequence[Mapping[str, Any]], region: str) -> dict[str, Any]:
    """Others' fight of people against creatures, on a road a caravan of the world's economy travels today: the
    people are that caravan (world-economy.md, section 10), with its real load and destination. {} otherwise."""
    from app.apps.rpg.rules.economy.caravans import on_the_road

    people = [index for index, side in enumerate(sides) if _l(side.get("strangers"))]
    if len(sides) != 2 or len(people) != 1 or not _s(sides[1 - people[0]].get("creature_id")):
        return {}
    caravan_id, row = on_the_road(simulation, region)
    if not caravan_id:
        return {}
    world = _d(_sections.world_model_of(simulation))
    names = {**{key: _s(_d(value).get("name")) for key, value in _d(world.get("item_definitions")).items()},
             **{_s(_d(item).get("id")): _s(_d(item).get("name")) for item in _l(world.get("items"))}}
    goods = [names.get(key) or key for key in sorted(_d(row.get("load")))]
    bound = _s(_d(_d(world.get("locations")).get(_s(row.get("destination")))).get("name"))
    told = f"They are a caravan{f' bound for {bound}' if bound else ''}, carrying {', '.join(goods).lower()}."
    return {"caravan_id": caravan_id, "side": people[0], "told": told}


# -- the hero's choices --------------------------------------------------------------------------------------------------
def act(simulation: Mapping[str, Any], choice: str, target_id: str = "", *, turn_key: str) -> Acted:
    """What the hero does about the encounter under way: help one side of others' fight (aimed at one of them) or
    the one in trouble, stand aside, try what the situation asks, or go on their way. A refusal changes nothing."""
    encounter = encounter_of(simulation)
    if not encounter:
        return Acted([], ["There is nothing on the road here to deal with."], refused=True)
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return Acted([], ["You are in a fight: strike, break away, or use something you carry."], refused=True)
    shape = _s(encounter.get("shape"))
    if shape == "holdup":
        return _holdup(simulation, encounter, choice, turn_key=turn_key)
    if choice == "pay":
        return Acted([], ["No one here asks a toll."], refused=True)
    if shape == "skirmish" and choice in {"help", "strike"}:
        return _join(simulation, encounter, target_id, turn_key=turn_key, against=choice == "strike")
    if shape == "skirmish" and choice in {"stand_aside", "go_on"}:
        changes, lines = _stood_aside(simulation, encounter, turn_key=turn_key)
        ended, said = end(simulation, encounter, "stood_aside")
        return Acted([*changes, *ended], [*lines, *said], minutes=STAND_ASIDE_MINUTES)
    if shape == "situation" and choice in {"try", "help"}:
        return _try(simulation, encounter, turn_key=turn_key)
    if choice == "go_on":
        ended, said = end(simulation, encounter, "passed_on")
        return Acted(ended, said or ["You go on your way."])
    if choice == "help":
        return Acted([], ["There is no one here who needs your help."], refused=True)
    return Acted([], ["That is not something this encounter asks of you."], refused=True)


def _side_struck(simulation: Mapping[str, Any], sides: list[dict[str, Any]], target_id: str) -> int | None:
    """The side of others' fight ``target_id`` stands on: one of its people, or its creature."""
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

    if not target_id:
        return None
    for index, side in enumerate(sides):
        if target_id in _l(side.get("strangers")):
            return index
    if target_id in _people(simulation):  # one of the world's people (a "wolf tamer" is not the wolves)
        return None
    kind = _s(_d(campaign_creature_definition(simulation, target_id)).get("definition_id"))
    return next((index for index, side in enumerate(sides) if kind and _s(side.get("creature_id")) == kind), None)


def struck(simulation: Mapping[str, Any], target_id: str) -> bool:
    """Whether striking ``target_id`` joins others' fight: one of its sides (one of its people, or its creature), with
    no fight of the hero's on yet, the other side people the hero then fights beside. Striking people whose foes are
    creatures is a fight of the hero's own, the encounter's all the same (``settle``)."""
    encounter = encounter_of(simulation)
    if (_s(encounter.get("shape")) == "holdup" and encounter.get("joined") is None
            and _s(encounter.get("place")) == routines.hero_location(simulation)
            and _d(_sections.combat_state_of(simulation)).get("active") is not True):
        return target_id in _l(encounter.get("strangers"))  # striking the band is helping the guards
    if (_s(encounter.get("shape")) != "skirmish" or encounter.get("joined") is not None
            or _s(encounter.get("place")) != routines.hero_location(simulation)
            or _d(_sections.combat_state_of(simulation)).get("active") is True):
        return False
    sides = [_d(side) for side in _l(encounter.get("sides"))]
    aimed = _side_struck(simulation, sides, target_id)
    return aimed is not None and len(sides) == 2 and bool(_l(sides[1 - aimed].get("strangers")))


def _join(simulation: Mapping[str, Any], encounter: dict[str, Any], target_id: str, *, turn_key: str,
          against: bool = False) -> Acted:
    """Joining one side of others' fight (aimed at one of them, or ``against`` one of the other side's): the other
    side becomes the hero's foes, the side helped fights beside them."""
    from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.combat.fighters import ALLY, person_in_fight

    if encounter.get("joined") is not None:
        return Acted([], ["You have joined that fight already."], refused=True)
    sides = [_d(side) for side in _l(encounter.get("sides"))]
    helpable = [index for index, side in enumerate(sides) if _l(side.get("strangers"))]
    if against:
        aimed = _side_struck(simulation, sides, target_id)
        chosen = None if aimed is None else 1 - aimed
    else:
        aimed = next((index for index, side in enumerate(sides) if target_id and target_id in _l(side.get("strangers"))),
                     None)
        chosen = aimed if aimed is not None else helpable[0] if len(helpable) == 1 else None
    if chosen is None:
        names = " or ".join(_s(sides[index].get("name")) for index in helpable)
        return Acted([], [f"Whom do you help: {names}?"], refused=True)
    helped, other = sides[chosen], sides[1 - chosen]
    level = _level(simulation)
    if _l(other.get("strangers")):
        foes = tuple(person_in_fight(npc_id, _d(_people(simulation).get(npc_id)), rank=band_rank(level))
                     for npc_id in _l(other.get("strangers")))
    else:
        foes = tuple(row for index in range(int(other.get("count") or 1))
                     if (row := instantiate_campaign_creature(simulation, _s(other.get("creature_id")),
                                                              instance_index=index + 1)) is not None)
    if not foes:
        return Acted([], ["There is no one left to fight."], refused=True)
    allies = tuple(person_in_fight(npc_id, _d(_people(simulation).get(npc_id)), side=ALLY)
                   for npc_id in _l(helped.get("strangers")))
    turn = fight(simulation, action="attack", turn_key=turn_key, band=foes, allies=allies,
                 said=(f"You join {_s(helped.get('name'))} against {_s(other.get('name'))}.",))
    if turn is None or turn.refused:
        return Acted([], turn.lines if turn else ["There is no fight to join."], refused=True)
    joined = {**encounter, "joined": chosen,
              "combat_id": _s(_d(_sections.combat_state_of(turn.report)).get("encounter_id"))}
    return Acted([*turn.changes, EncounterAdvanced(encounter=joined)],
                 turn.lines, minutes=turn.minutes, fought=True, open_turn=turn.open,
                 rolls=tuple(turn.report.get("rolls") or ()))


def _strength(simulation: Mapping[str, Any], side: Mapping[str, Any]) -> int:
    """A side's strength in a fight the hero stands aside from: its fighters' health times their blows."""
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
    from app.apps.rpg.rules.combat.fighters import person_in_fight

    if _l(side.get("strangers")):
        rows = [person_in_fight(npc_id, _d(_people(simulation).get(npc_id))) for npc_id in _l(side.get("strangers"))]
    else:
        creature = _d(campaign_creature_definition(simulation, _s(side.get("creature_id"))))
        rows = [creature] * int(side.get("count") or 1)
    return max(1, sum(int(row.get("hp") or row.get("max_hp") or 10)
                      * (int(row.get("damage_min") or 1) + int(row.get("damage_max") or 3)) for row in rows))


def _stood_aside(simulation: Mapping[str, Any], encounter: Mapping[str, Any], *, turn_key: str
                 ) -> tuple[list[StateChange], list[str]]:
    """Others' fight the hero stays out of, settled there and then (Q-88): a seeded result weighed on the two sides'
    strength; the side that lost thinks less of the hero, and that is all it leads to."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    sides = [_d(side) for side in _l(encounter.get("sides"))]
    if len(sides) != 2:
        return [], []
    first, second = _strength(simulation, sides[0]), _strength(simulation, sides[1])
    roll = deterministic_roll(f"wayside.aside|{_s(encounter.get('encounter_id'))}|{turn_key}", 1, first + second)
    winner, loser = (sides[0], sides[1]) if roll <= first else (sides[1], sides[0])
    changes: list[StateChange] = [RegardChanged(npc_id=npc_id, name=_name(simulation, npc_id), delta=STOOD_ASIDE_REGARD,
                                                reason="stood_aside")
                                  for npc_id in _l(loser.get("strangers"))]
    return changes, [f"You stand aside. {_s(winner.get('name'))} prevail over {_s(loser.get('name'))}."]


def _try(simulation: Mapping[str, Any], encounter: dict[str, Any], *, turn_key: str) -> Acted:
    """Trying what the situation asks: a check at a moderate difficulty; done, the one in trouble is helped (they
    think better of the hero, and remember it); failed, a hazard hurts."""
    from app.apps.rpg.rules.checks import DIFFICULTIES, check
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    situation = _d(encounter.get("situation"))
    person = next(iter(_l(encounter.get("strangers"))), "")
    tried = check(simulation, _s(situation.get("check")), person, turn_key=turn_key,
                  difficulty=DIFFICULTIES[SITUATION_DIFFICULTY])
    changes, lines = list(tried.changes), list(tried.lines)
    done = tried.band != "failure"
    if done:
        lines.append(_s(situation.get("success")))
        if person:
            changes.append(RegardChanged(npc_id=person, name=_name(simulation, person), delta=HELPED_REGARD,
                                         reason="helped"))
            encounter = {**encounter, "helped": [*_l(encounter.get("helped")), person]}
    else:
        lines.append(_s(situation.get("failure")))
        if situation.get("hazard") is True:
            hp = int(_d(_sections.player_state_of(simulation)).get("hp") or 0)  # less what the check already cost
            hp += sum(change.delta for change in changes if isinstance(change, HpChanged))
            damage = min(deterministic_roll(f"wayside.hazard|{_s(encounter.get('encounter_id'))}|{turn_key}",
                                            *HAZARD_DAMAGE), max(0, hp - 1))
            if damage:
                changes.append(HpChanged(delta=-damage))
                lines.append(f"It costs you {damage} health.")
    ended, said = end(simulation, encounter, "tried" if done else "failed")
    return Acted([*changes, *ended], [*lines, *said], minutes=tried.minutes or TRY_MINUTES,
                 record={"kind": "check", **tried.record}, rolls=tried.rolls)


# -- the end -------------------------------------------------------------------------------------------------------------
def _spared(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> list[str]:
    """The strangers the hero beat in the encounter's fight, beaten down or surrendered when their nerve broke: lives
    spared (Q-86), the hero's to finish or let go (Q-182)."""
    combat = _d(_sections.combat_state_of(simulation))
    if not _s(encounter.get("combat_id")) or _s(combat.get("encounter_id")) != _s(encounter.get("combat_id")):
        return []
    if _s(combat.get("ended_reason")) != "enemy_side_defeated":
        return []
    strangers = set(_l(encounter.get("strangers")))
    return [_s(row.get("npc_id")) for row in map(_d, _d(combat.get("participants")).values())
            if _s(row.get("side")) == "enemy" and _s(row.get("kind")) == "person" and _s(row.get("npc_id")) in strangers
            and (int(row.get("hp") or 0) <= 0 or _s(row.get("status")) == "yielded")]


# -- a hold-up on a line (travel-modes.md, section 10) ------------------------------------------------------------------
GUARDS_PER_SHARE = 4  # the guards made when a hold-up happens: max(1, half_up(the line's guards share × 4))


def holdup_card(simulation: Mapping[str, Any], region_id: str) -> dict[str, Any] | None:
    """The band a hold-up in ``region_id`` is drawn from: the region's first usable hostile card."""
    return next((card for card in usable(simulation, region_id) if _s(card.get("kind")) == "hostile"), None)


def open_holdup(simulation: Mapping[str, Any], line: Mapping[str, Any], trip: Mapping[str, Any], region_id: str, *,
                turn_key: str) -> tuple[list[StateChange], list[str]]:
    """A band stopping the line where the hero stands (its trip's hold-up): the band, and the line's guards made as
    people while it lasts; no fight yet, its toll asked. ([], []) when the region's deck has no band now."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.ways import half_up

    card = holdup_card(simulation, region_id)
    if card is None:
        return [], []
    here = routines.hero_location(simulation)
    card_id = _s(card.get("card_id"))
    encounter_id = f"{card_id}@{turn_key}"
    rows = [_d(person) for person in _l(card.get("strangers"))][:band_size(_level(simulation))]
    band = [(f"{card_id}:{index + 1}", row) for index, row in enumerate(rows)]
    name = _s(line.get("name")) or "the line"
    count = max(1, half_up(int(line.get("guards") or 0) * GUARDS_PER_SHARE, 1000))
    guards = [(f"{encounter_id}:guard:{index + 1}",
               {"name": f"Guard {index + 1} of {name}" if count > 1 else f"The guard of {name}", "calling": "guard",
                "line": f"A guard riding with {name}."}) for index in range(count)]
    toll = toll_for(simulation)
    encounter: dict[str, Any] = {
        "encounter_id": encounter_id, "card_id": card_id, "region_id": region_id, "place": here, "kind": "hostile",
        "shape": "holdup", "title": _s(card.get("title")), "told": _s(card.get("told")),
        "strangers": [npc_id for npc_id, _ in band], "guards": [npc_id for npc_id, _ in guards], "helped": [],
        "traded": [], "trip_id": _s(trip.get("trip_id")), "line_guards": int(line.get("guards") or 0), "toll": toll}
    people = [{"npc": _row(encounter_id, npc_id, person, here)} for npc_id, person in [*band, *guards]]
    present = routines.present_now(simulation)[1]
    ids = [npc_id for npc_id, _ in [*band, *guards]]
    return ([EncounterOpened(encounter=encounter, people=people),
             PresenceChanged(location_id=here, present_npc_ids=tuple(dict.fromkeys([*present, *ids])))],
            [line_ for line_ in (_s(card.get("told")), f"They want {coins(toll, simulation)} to let {name} pass.",
                                 "Pay them, stand aside for the guards, or help the guards.") if line_])


def _holdup_aside(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The guards against the band, the hero standing aside: the guards win at the line's guards share on a seeded
    roll; else the band takes its toll in coin, what the purse holds of it. Goods are never taken."""
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.economy.trade import coins, purse

    roll = deterministic_roll(f"passage|{_s(encounter.get('trip_id'))}|aside", 1, 1000)
    if roll <= int(encounter.get("line_guards") or 0):
        return [], ["The guards drive the band off."]
    taken = min(int(encounter.get("toll") or 0), purse(simulation))
    if taken <= 0:
        return [], ["The band has the better of the guards, finds nothing on you worth the taking, and goes."]
    return ([PurseChanged(delta_copper=-taken, reason="toll", counterparty="sink:toll")],
            [f"The band has the better of the guards and takes {coins(taken, simulation)} from you."])


def _holdup(simulation: Mapping[str, Any], encounter: dict[str, Any], choice: str, *, turn_key: str) -> Acted:
    """The hero's choice at a hold-up: pay, stand aside (or go on: the same), or help the guards (strike the band)."""
    from app.apps.rpg.foundation.state.changes import PurseChanged
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.combat.fighters import ALLY, person_in_fight
    from app.apps.rpg.rules.economy.trade import coins, purse

    now = routines.clock(simulation)
    if choice == "pay":
        toll = int(encounter.get("toll") or 0)
        if purse(simulation) < toll:
            return Acted([], [f"They want {coins(toll, simulation)}, and you carry "
                              f"{coins(purse(simulation), simulation)}."], refused=True)
        ended, said = end(simulation, encounter, "paid", at=now + STAND_ASIDE_MINUTES)
        return Acted([*([PurseChanged(delta_copper=-toll, reason="toll", counterparty="sink:toll")] if toll else []),
                      *ended], [f"You pay {coins(toll, simulation)}, and they let you pass.", *said],
                     minutes=STAND_ASIDE_MINUTES)
    if choice in {"stand_aside", "go_on"}:
        taken, lines = _holdup_aside(simulation, encounter)
        ended, said = end(simulation, encounter, "stood_aside", at=now + STAND_ASIDE_MINUTES)
        return Acted([*taken, *ended], [*lines, *said], minutes=STAND_ASIDE_MINUTES)
    if choice in {"help", "strike"}:
        if encounter.get("joined") is not None:
            return Acted([], ["You are with the guards already."], refused=True)
        level = _level(simulation)
        foes = tuple(person_in_fight(npc_id, _d(_people(simulation).get(npc_id)), rank=band_rank(level))
                     for npc_id in _l(encounter.get("strangers")))
        allies = tuple(person_in_fight(npc_id, _d(_people(simulation).get(npc_id)), side=ALLY)
                       for npc_id in _l(encounter.get("guards")))
        if not foes:
            return Acted([], ["There is no one left to fight."], refused=True)
        turn = fight(simulation, action="attack", turn_key=turn_key, band=foes, allies=allies,
                     said=("You stand with the guards against the band.",))
        if turn is None or turn.refused:
            return Acted([], turn.lines if turn else ["There is no fight to join."], refused=True)
        joined = {**encounter, "joined": 0,
                  "combat_id": _s(_d(_sections.combat_state_of(turn.report)).get("encounter_id"))}
        return Acted([*turn.changes, EncounterAdvanced(encounter=joined)], turn.lines, minutes=turn.minutes,
                     fought=True, open_turn=turn.open, rolls=tuple(turn.report.get("rolls") or ()))
    return Acted([], ["Pay them, stand aside for the guards, or help the guards."], refused=True)


def holdup_left(simulation: Mapping[str, Any], *, turn_key: str = "", now: int | None = None
                ) -> tuple[list[StateChange], list[str]]:
    """A hold-up the hero goes on from without choosing (rejoining the line): stood aside from, then ended, ``now``
    its end. Its fight, if the hero joined one that is over, simply ended. ([], []) when there is none here."""
    encounter = encounter_of(simulation)
    if (_s(encounter.get("shape")) != "holdup" or _s(encounter.get("place")) != routines.hero_location(simulation)
            or _d(_sections.combat_state_of(simulation)).get("active") is True):
        return [], []
    taken, lines = ([], []) if encounter.get("joined") is not None else _holdup_aside(simulation, encounter)
    ended, said = end(simulation, encounter, "stood_aside" if encounter.get("joined") is None else "left", at=now)
    return [*taken, *ended], [*lines, *said]


def kept(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> list[str]:
    """The strangers something notable passed between with the hero (Q-86): helped, traded with, spared, one who
    gave the hero a quest or was offered one by them, one who joined the party or holds one of it; the rest leave the
    world."""
    from app.apps.rpg.rules.intrigue.captives import keeping

    strangers = [_s(npc) for npc in _l(encounter.get("strangers"))]
    notable = {*map(_s, _l(encounter.get("helped"))), *map(_s, _l(encounter.get("traded"))),
               *_spared(simulation, encounter), *routines.companions(simulation), *keeping(simulation)}
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        notable |= {_s(quest.get(key)) for key in ("giver_id", "offered_by", "npc_id") if _s(quest.get(key))}
    return [npc_id for npc_id in strangers if npc_id in notable]


def end(simulation: Mapping[str, Any], encounter: Mapping[str, Any], outcome: str, *, at: int | None = None
        ) -> tuple[list[StateChange], list[str]]:
    """The encounter over, as ``outcome`` says: its strangers gone, those kept staying (a hold-up's guards always
    gone); who is present then. A hold-up's end is its trip's event resolved, ``at`` the minute it ended (the
    clock's when None)."""
    if not encounter:
        return [], []
    staying = kept(simulation, encounter)
    gone = [_s(npc) for npc in [*_l(encounter.get("strangers")), *_l(encounter.get("guards"))] if _s(npc) not in staying]
    changes: list[StateChange] = [EncounterEnded(encounter_id=_s(encounter.get("encounter_id")), outcome=outcome,
                                                 kept=staying, gone=gone)]
    if _s(encounter.get("shape")) == "holdup" and _s(encounter.get("trip_id")):
        changes.append(TripEventResolved(trip_id=_s(encounter.get("trip_id")),
                                         resolved_at=routines.clock(simulation) if at is None else int(at)))
    at, present = routines.present_now(simulation)
    if any(npc_id in gone for npc_id in present):
        changes.append(PresenceChanged(location_id=at, present_npc_ids=tuple(npc for npc in present if npc not in gone)))
    peaceful = outcome in {"passed_on", "tried", "failed", "stood_aside"}
    names = [_name(simulation, npc_id) for npc_id in gone if npc_id in present]
    said = [f"{_joined(names)} go{'es' if len(names) == 1 else ''} on their way."] if peaceful and names else []
    return changes, said


def _joined(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def settle(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """What the turn did to the encounter under way (a turn consequence): a trade with one of its strangers noted; a
    side joined and the fight won, those helped thanked; its fight over, or the hero gone from the place, the
    encounter ended (a fight the hero left unjoined is settled as one stood aside from)."""
    encounter = encounter_of(simulation)
    if not encounter:
        return [], []
    strangers = set(_l(encounter.get("strangers")))
    changes: list[StateChange] = []
    lines: list[str] = []
    traded = [change.provider_id for change in applied
              if isinstance(change, TradeRemembered) and change.provider_id in strangers]
    offered = [change.npc_id for change in applied if isinstance(change, QuestOffered) and change.npc_id in strangers]
    if (set(traded) | set(offered)) - set(_l(encounter.get("traded"))):
        encounter = {**encounter, "traded": list(dict.fromkeys([*_l(encounter.get("traded")), *traded, *offered]))}
        changes.append(EncounterAdvanced(encounter=encounter))
    combat = _d(_sections.combat_state_of(simulation))
    foes = {_s(_d(row).get("npc_id")) for row in _d(combat.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy"}
    if not _s(encounter.get("combat_id")) and _s(combat.get("encounter_id")) and strangers & foes:
        # the hero struck one of its strangers (a traveller, the one in trouble): that fight is the encounter's
        encounter = {**encounter, "combat_id": _s(combat.get("encounter_id"))}
        changes.append(EncounterAdvanced(encounter=encounter))
    fight_over = bool(_s(encounter.get("combat_id"))) and _s(combat.get("encounter_id")) == _s(
        encounter.get("combat_id")) and combat.get("active") is not True
    left = routines.hero_location(simulation) != _s(encounter.get("place"))
    if not fight_over and not left:
        return changes, lines
    if (fight_over and encounter.get("joined") is not None and _s(encounter.get("shape")) == "skirmish"
            and _s(combat.get("ended_reason")) == "enemy_side_defeated"):
        from app.apps.rpg.rules.player import progression

        side = _d(_l(encounter.get("sides"))[int(encounter["joined"])])
        helped = [_s(npc) for npc in _l(side.get("strangers"))]
        changes += [RegardChanged(npc_id=npc_id, name=_name(simulation, npc_id), delta=HELPED_REGARD, reason="helped")
                    for npc_id in helped]
        other = _d(_l(encounter.get("sides"))[1 - int(encounter["joined"])])
        if _l(other.get("strangers")):  # people beaten yield and pay nothing: the deed is its own experience
            gained, said = progression.gain(simulation, HELP_XP)
            changes += gained
            lines += said
        encounter = {**encounter, "helped": list(dict.fromkeys([*_l(encounter.get("helped")), *helped]))}
        changes.append(EncounterAdvanced(encounter=encounter))
        caravan = _d(encounter.get("caravan"))
        if caravan and caravan.get("side") == int(encounter["joined"]):
            from app.apps.rpg.rules.economy.caravans import rescued

            saved, said = rescued(simulation, _s(caravan.get("caravan_id")))
            changes += saved
            lines += said
    if left and not fight_over and _s(encounter.get("shape")) == "holdup" and encounter.get("joined") is None:
        taken, said = _holdup_aside(simulation, encounter)  # walked away before choosing: stood aside
        changes += taken
        lines += said
    if left and not fight_over and _s(encounter.get("shape")) == "skirmish" and encounter.get("joined") is None:
        regard, said = _stood_aside(simulation, encounter, turn_key=_s(encounter.get("encounter_id")))
        changes += regard
        lines += [line.replace("You stand aside. ", "Behind you, ") for line in said]
    outcome = _s(combat.get("ended_reason")) if fight_over else "left"
    ended, _ = end(simulation, encounter, outcome)
    return [*changes, *ended], lines


def passed(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """An encounter the hero has walked away from, ended as the turn's consequences would end it (``settle``): what
    a journey does first when another is met where it arrives."""
    if not encounter_of(simulation) or routines.hero_location(simulation) == _s(encounter_of(simulation).get("place")):
        return [], []
    return settle(simulation, ())


def strangers_here(simulation: Mapping[str, Any]) -> list[str]:
    """The encounter's strangers who are present (the play screen's cards)."""
    present = set(routines.present_now(simulation)[1])
    return [_s(npc) for npc in _l(encounter_of(simulation).get("strangers")) if _s(npc) in present]


__all__ = ["BASE_CHANCE", "KINDS", "SETTING_OF", "SHAPES", "Acted", "act", "allowed", "band_rank", "band_size", "band_within", "camp_due",
           "checked_card", "creatures_live_in", "deck", "drawn", "due", "encounter_of", "end", "fold_card", "holdup_card",
           "holdup_left", "in_the_wild", "kept", "open_encounter", "open_holdup",
           "passed", "region_of", "settle", "shape_of", "strangers_here", "toll_for", "usable", "wanted"]

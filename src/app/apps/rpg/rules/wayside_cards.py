"""The wayside's cards (Q-87): what the game master may write, how a card is checked, and the deck it joins."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state.changes import WaysideCardAdded
from app.apps.rpg.rules.wording import first_sentences

KINDS = ("hostile", "traveller", "skirmish", "situation", "special")
SHAPES = ("hostile", "traveller", "skirmish", "situation")  # what a game master's special plays as
SETTING_OF = {"hostile": "road_encounters", "traveller": "traveller_encounters", "skirmish": "others_fights",
              "situation": "situation_encounters", "special": "special_encounters"}
DECK_WANTED = 1  # the cards of each kind a region's deck is kept stocked with
DECK_MOST = 3  # and the most of a kind it holds
MOST_CARDS = 6  # cards a call may cast
NEEDS = {"high_water": "flood", "fire": "wildfire"}  # what a card may need to be met, and the event it is
STRANGERS = {"hostile": (1, 4), "traveller": (1, 2), "situation": (0, 1)}
SIDE_MOST = 3
MOST_SELLS = 6
CAPS = {"title": 80, "told": 400, "name": 48, "calling": 60, "line": 200, "description": 160, "try": 60,
        "success": 240, "failure": 240}
SELL_KINDS = ("meal", "drink", "shop_goods")
VALUES = ("cheap", "ordinary", "dear")
_DIGITS = re.compile(r"\d")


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
    """The cards of ``region_id`` that can be met now: those that need high water or a fire while there is one."""
    return [card for card in _meetable(simulation, region_id) if _needs_met(simulation, card, region_id)]


def _needs_met(simulation: Mapping[str, Any], card: Mapping[str, Any], region_id: str) -> bool:
    """Whether the region has what a card needs (living-nature.md, 4.5): a flood or a wildfire at its height, or for
    high water a sky that has brought enough for one."""
    kind = NEEDS.get(_s(card.get("needs")))
    if kind is None:
        return True
    from app.apps.rpg.rules.nature.course import HEIGHT, events_of, flood_chance, stage
    from app.apps.rpg.rules.weather import now

    minute = now(simulation)
    return (any(event["kind"] == kind and event["region_id"] == region_id and stage(event, minute) == HEIGHT
                for event in events_of(simulation))
            or kind == "flood" and flood_chance(simulation, region_id, minute) > 0)


def _meetable(simulation: Mapping[str, Any], region_id: str) -> list[dict[str, Any]]:
    """``region_id``'s cards that can still be met: none whose stranger now shares a name with one of the world's
    people (a town peopled since it was cast); such a card is never met, and leaves the deck when the next is added."""
    from app.apps.rpg.rules.inventions import _known_names

    names = _known_names(simulation)
    return [card for card in deck(simulation, region_id) if not _card_names(card) & names]


def wanted(simulation: Mapping[str, Any], region_id: str) -> dict[str, int]:
    """The cards of each allowed kind ``region_id``'s deck lacks: one that needs high water or a fire fills no place,
    for the most days it can't be met."""
    held = [card for card in _meetable(simulation, region_id) if not card.get("needs")]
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
    return first_sentences(" ".join(_s(row.get(key)).split()), CAPS.get(key, 200))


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
    return {**made, **pronouns.for_made(row, made["line"], made["calling"]), **({"sells": sells} if sells else {})}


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
    needs = _s(card.get("needs"))
    if needs and needs not in NEEDS:
        return {}, f"a card needs nothing, or one of {', '.join(NEEDS)}"
    made: dict[str, Any] = {"kind": kind, **({"shape": shape} if kind == "special" else {}),
                            **({"needs": needs} if needs else {}),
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


def land_wrong(simulation: Mapping[str, Any], card: Mapping[str, Any], region_id: str) -> str:
    """Why a card's words don't fit its region's land (living-nature.md, 4.5), "" where they do: a flood or a wildfire
    needs its ground there, and a card that tells of one says so, unless the region's own words have it for good."""
    from app.apps.rpg.rules.nature import claims, land

    needed = NEEDS.get(_s(card.get("needs")))
    if needed and not land.ground(simulation, needed, region_id):
        return f"{region_id} has no ground for a {needed}"
    told = " ".join(_s(card.get(key)) for key in ("title", "told", "try", "success", "failure"))
    written = " ".join(_s(row.get("description")) for row in map(_d, land.places(simulation).values())
                       if _s(row.get("region_id")) == region_id)
    return next((f"it tells of {claims.WORDS[kind]} and doesn't say that it needs one"
                 for kind in land.KINDS if kind in claims.speaks_of(told) and kind != needed
                 and not claims.in_the_words(kind, written)), "")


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
    if why := land_wrong(simulation, made, region_id):
        return refused(why)
    if made["kind"] not in allowed(simulation):
        return refused(f"the campaign's settings bring no {made['kind']} encounters")
    if sum(1 for card in _meetable(simulation, region_id) if _s(card.get("kind")) == made["kind"]) >= DECK_MOST:
        return refused(f"{region_id}'s deck holds its {made['kind']} encounters")
    if card_id in {_s(card.get("card_id")) for card in deck(simulation, region_id)} | {
            _s(_d(row).get("card_id")) for row in _l(_wayside(simulation).get("met"))}:
        return refused(f"{card_id} is dealt already")
    meetable = {_s(card.get("card_id")) for card in _meetable(simulation, region_id)}
    dropped = tuple(_s(card.get("card_id")) for card in deck(simulation, region_id)
                    if _s(card.get("card_id")) not in meetable)
    return Folded([WaysideCardAdded(region_id=region_id, card={**made, "card_id": card_id}, dropped=dropped)])

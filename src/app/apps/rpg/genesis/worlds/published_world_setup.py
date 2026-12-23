"""What a published world gives the turn engine: its places, people, routes, starting kit and opening quests.

A campaign launched from a published world bootstraps its player sheet through the new-game builder, whose own
world is a small built-in starter town. These functions read the world's immutable revision and the chosen
opening instead, so the engine plays in the world that was published:

- ``creator_setup`` is the creator setup the turn engine reads every turn (its locations, factions, NPC seeds and
  starting place); without one, the engine fills in its built-in defaults.
- ``session_world_model`` is the per-session world the location registry and travel graph consult: each place's
  name, region, exits, the people found there and the services they offer.
- ``opening_kit``, ``opening_quests`` and ``location_label`` turn the opening's starting resources, story seeds and
  place into the player sheet's inventory, purse, quest log and display names.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from .lore_sections import joined_routes, lore_location_rows, lore_routes, lore_rows
from .world_play_sections import CreatureHarm, CreaturePlay, ProviderEconomy, ShopOffer, authorship, parse_play_sections
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.economy.currency import parse_units, runs_in
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.rules.ecology import SITE_KINDS, TERRAINS
from app.apps.rpg.rules.powers.contract import SOURCES

WORLD_MODEL_SCHEMA = "rpg_session_world_model_v1"

# NPC roles that offer a service where they are found (the location registry's service kinds).
_ROLE_SERVICES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("innkeeper", ("lodging", "meal", "drink")),
    ("tavern", ("lodging", "meal", "drink")),
    ("merchant", ("shop_goods",)),
    ("trader", ("shop_goods",)),
    ("shopkeeper", ("shop_goods",)),
    ("mechanic", ("repair",)),
    ("smith", ("repair",)),
    ("registrar", ("paid_information",)),
    ("archivist", ("paid_information",)),
)


RECRUITABLE = ("never", "story")  # a person who may not be asked to join, or only through a story (party.md, 1)


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _rows(value: Any) -> list[dict[str, Any]]:
    return [dict(row) for row in value or () if isinstance(row, Mapping)]


def _label_from_id(entity_id: str) -> str:
    tail = entity_id.rsplit(":", 1)[-1]
    return " ".join(part.capitalize() for part in re.split(r"[-_]+", tail) if part) or entity_id


# A watch's row keeps these only when the world says them.
_SAID_ONLY = frozenset({"forbids", "licence", "court_id", "judge_id", "judge_office", "court_name"})
_STARTER_REGION = re.compile(r"^region:.+:starter$")


def _part_name(location_id: str, names: Mapping[str, str]) -> str:
    """A place the opening derives from another ("<place>:interior", "<place>:outskirts:frontier"): named after the
    place it belongs to ("Black Rain Station Interior"), never only by its id's last word ("Interior")."""
    parent, _, part = location_id.rpartition(":")
    if parent in names and part:
        return f"{names[parent]} {_label_from_id(part)}"
    return _label_from_id(location_id)


def _regions(canon: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {clean_text(row.get("id")): row for row in lore_rows(canon, "regions") if clean_text(row.get("id"))}


def region_play(canon: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What a world's author wrote of how each region plays (enemies.md, 16): its danger band (``danger``: lowest and
    highest level) and its master (``master``: a creature and its lair), as the world model's ``region_play`` keeps
    them; a region that writes neither has no row."""
    rows: dict[str, dict[str, Any]] = {}
    for region_id, row in _regions(canon).items():
        danger, master = _mapping(row.get("danger")), _mapping(row.get("master"))
        played: dict[str, Any] = {}
        low, high = danger.get("low"), danger.get("high")
        if isinstance(low, int) and isinstance(high, int) and 1 <= low <= high:
            played["danger"] = {"low": low, "high": high}
        if clean_text(master.get("creature")) and clean_text(master.get("lair")):
            played["master"] = {"creature": clean_text(master.get("creature")), "lair": clean_text(master.get("lair"))}
        if played:
            rows[region_id] = played
    # A master World Forge named (enemies.md, 14): a threat that is a region's master, with its lair one of that
    # region's places; the first named for a region, and never over its author's.
    places = {clean_text(row.get("id")): clean_text(row.get("region_id")) for row in lore_location_rows(canon, {})}
    regions = _regions(canon)
    for creature in lore_rows(canon, "bestiary"):
        creature_id, region_id = clean_text(creature.get("id")), clean_text(creature.get("master_of"))
        lair = clean_text(creature.get("lair"))
        if creature_id and region_id in regions and lair and places.get(lair) == region_id \
                and "master" not in rows.get(region_id, {}):
            rows.setdefault(region_id, {})["master"] = {"creature": creature_id, "lair": lair}
    return rows


def published_locations(
    canon: Mapping[str, Any],
    topology: Mapping[str, Any],
    manifest_location_ids: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """The world's places with their display name, region and a description (the region's, when they have none)."""
    regions = _regions(canon)
    rows = lore_location_rows(canon, topology)  # a lore world's places by bare id are filled in from their entities
    known = {row.get("id") for row in rows}
    rows += [{"id": location_id} for location_id in manifest_location_ids
             if isinstance(location_id, str) and location_id not in known]
    names = {clean_text(row.get("id")): clean_text(row.get("name")) for row in rows if clean_text(row.get("name"))}
    places: list[dict[str, Any]] = []
    region_of: dict[str, str] = {}
    for row in sorted(rows, key=lambda row: len(clean_text(row.get("id")))):  # a place before the parts named after it
        location_id = clean_text(row.get("id"))
        if not location_id or _STARTER_REGION.match(location_id):
            continue  # the starter bubble's region holds the opening's places: it is none itself
        # A part of a place out of doors (the opening's outskirts, the frontier past them) lies in its place's region
        # when it names none, so the region's creatures live there and its danger holds (enemies.md, 1 and 7). An
        # interior is inside its place and keeps no region, as before.
        region_id = clean_text(row.get("region_id")) or ("" if location_id.endswith(":interior") else next(
            (region_of[parent] for parent in sorted(region_of, key=len, reverse=True)
             if location_id.startswith(f"{parent}:") and region_of[parent]), ""))
        region_of[location_id] = region_id
        region = regions.get(region_id, {})
        name = clean_text(row.get("name")) or _part_name(location_id, names)
        names[location_id] = name
        places.append({
            **row,
            "id": location_id,
            "name": name,
            "region_id": region_id,
            "region_name": clean_text(region.get("name")),
            "description": _location_description({**row, "name": name}, region),
        })
    return places


def _locations(revision: Any) -> list[dict[str, Any]]:
    manifest = _mapping(getattr(revision, "entity_manifest", None))
    return published_locations(
        _mapping(getattr(revision, "canon", None)),
        _mapping(getattr(revision, "topology", None)),
        manifest.get("locations") or (),
    )


def location_label(revision: Any, location_id: str) -> str:
    """A place's display name from the world (``Starfall Grove``), never its id."""
    for row in _locations(revision):
        if clean_text(row.get("id")) == location_id:
            return clean_text(row.get("name")) or _label_from_id(location_id)
    entity = _mapping(_mapping(_mapping(getattr(revision, "canon", None)).get("entities")).get(location_id))
    return clean_text(entity.get("name")) or _label_from_id(location_id)


def _location_description(row: Mapping[str, Any], region: Mapping[str, Any]) -> str:
    name = clean_text(row.get("name"))
    for key in ("description", "summary", "short_summary"):
        if clean_text(row.get(key)):
            return clean_text(row.get(key))
    region_name = clean_text(region.get("name"))
    region_summary = clean_text(region.get("summary"))
    if region_name and region_summary:
        return f"{name}, in {region_name}: {region_summary[0].lower()}{region_summary[1:]}."
    return f"{name}, in {region_name}." if region_name else name


def _stem(word: str) -> str:
    return word.casefold().strip(".,'’").removesuffix("s")


def _npc_homes(
    characters: list[dict[str, Any]],
    locations: list[dict[str, Any]],
    *,
    start_location_id: str,
    present_at_start: Iterable[str],
    capital_id: str = "",
) -> dict[str, str]:
    """Where each character is found, decided from the published text alone.

    In order: on the opening's map; the place their role or story names in full; the one place of the kind their
    role names (a "village guard captain" in the only village); and, for someone who serves the public (an
    innkeeper, a merchant), the starting region's capital. Anyone else (a wanderer, a distant villain) is placed
    nowhere until the story puts them somewhere.
    """
    homes = {npc_id: start_location_id for npc_id in present_at_start}
    names = [(row["id"], clean_text(row.get("name"))) for row in locations if clean_text(row.get("name"))]
    kinds: dict[str, list[str]] = {}
    for location_id, name in names:
        kinds.setdefault(_stem(name.split()[-1]), []).append(location_id)
    for character in characters:
        npc_id = clean_text(character.get("id"))
        if not npc_id or npc_id in homes:
            continue
        explicit = clean_text(character.get("location_id") or character.get("home_location_id"))
        role = clean_text(character.get("role"))
        story = f"{role} {clean_text(character.get('biography'))}".casefold()
        named = next((location_id for location_id, name in names if name.casefold() in story), "")
        kind = next(
            (kinds[_stem(word)][0] for word in role.split() if len(kinds.get(_stem(word), ())) == 1),
            "",
        )
        serves = capital_id if (_role_services(role) or "guard" in role.casefold()) else ""
        home = explicit or named or kind or serves
        if home:
            homes[npc_id] = home
    return homes


def _rows_or_texts(value: Any) -> list[Any]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [row for row in value if row] if isinstance(value, list) else []


def _role_services(role: str) -> list[str]:
    role = role.casefold()
    services: list[str] = []
    for keyword, kinds in _ROLE_SERVICES:
        if keyword in role:
            services.extend(kind for kind in kinds if kind not in services)
    return services


def _price(text: str, fallback: dict[str, int], canon: Mapping[str, Any] | None = None) -> dict[str, int]:
    """A price from the world's own wording ("5 silver/night", "8 copper", "40 credits" where the world counts in
    credits), else ``fallback``."""
    coins = parse_units(_mapping(_mapping(canon).get("economy")).get("currency"))
    if coins is not None:
        total = sum(amount for _, _, amount in runs_in(coins, text))
        return Purse.of_copper(total).model_dump() if total else dict(fallback)
    price = {"gold": 0, "silver": 0, "copper": 0}
    for amount, coin in re.findall(r"(\d+)\s*(gold|silver|copper)", text.casefold()):
        price[coin] += int(amount)
    return price if any(price.values()) else dict(fallback)


def _typical_price(canon: Mapping[str, Any], keywords: tuple[str, ...], fallback: dict[str, int]) -> dict[str, int]:
    prices = _mapping(_mapping(canon.get("economy")).get("typical_prices"))
    for key, value in prices.items():
        if any(keyword in str(key).casefold() for keyword in keywords):
            return _price(str(value), fallback, canon)
    return dict(fallback)


def _offer(provider: Mapping[str, Any], kind: str, key: str, label: str, description: str,
           price: dict[str, int], effects: dict[str, Any], stock: int | None = None) -> dict[str, Any]:
    offer = {
        "offer_id": f"{provider['provider_id']}:{key}",
        "service_kind": kind,
        "provider_id": provider["provider_id"],
        "provider_name": provider["provider_name"],
        "label": label,
        "description": description,
        "price": price,
        "availability_rules": {"requires_provider_present": True, "requires_location": provider["location_id"]},
        "availability": "available",
        "effects": effects,
    }
    if stock is not None:
        offer["stock"] = stock
    return offer


def _service_offers(canon: Mapping[str, Any], provider: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What a provider sells, priced from the world's economy where it says (an inn room, a meal, a potion)."""
    offers: list[dict[str, Any]] = []
    kinds = set(provider["service_kinds"])
    if "lodging" in kinds:
        offers.append(_offer(provider, "lodging", "night", "A night's lodging", "A bed for the night.",
                             _typical_price(canon, ("inn", "room", "lodging"), {"silver": 5}),
                             {"lodging_reserved": True, "rest_quality": "basic", "duration": "one_night"}, stock=6))
    if "meal" in kinds:
        offers.append(_offer(provider, "meal", "meal", "A hot meal", "A hot meal of the house.",
                             _typical_price(canon, ("meal", "food"), {"silver": 1}), {"meal_consumed": True, "morale": 1}))
    if "drink" in kinds:
        offers.append(_offer(provider, "drink", "drink", "A drink", "A drink of the house.",
                             _typical_price(canon, ("drink", "ale"), {"copper": 8}), {"drink_consumed": True}))
    if "shop_goods" in kinds:
        for item in lore_rows(canon, "items"):
            item_id, kind = clean_text(item.get("id")), clean_text(item.get("type")).casefold()
            if not item_id or clean_text(item.get("rarity")).casefold() not in {"", "common"}:
                continue
            if kind not in {"food", "drink", "tool", "consumable", "potion", "supply"}:
                continue
            name = clean_text(item.get("name")) or _label_from_id(item_id)
            price = _typical_price(canon, ("meal", "food"), {"silver": 1}) if kind == "food" else {"silver": 1}
            offers.append(_offer(provider, "shop_goods", item_id.rsplit(":", 1)[-1], name,
                                 clean_text(item.get("effect") or item.get("description")) or name, price,
                                 {"items_added": [{"item_id": item_id, "name": name, "quantity": 1, "type": kind,
                                                   "description": clean_text(item.get("effect"))}]}, stock=5))
        potion = _mapping(_mapping(canon.get("economy")).get("typical_prices")).get("healing_potion")
        if potion:
            offers.append(_offer(provider, "shop_goods", "healing-potion", "Healing Potion", "Restores health.",
                                 _price(str(potion), {"silver": 3}, canon),
                                 {"items_added": [{"item_id": "healing_potion", "name": "Healing Potion", "quantity": 1,
                                                   "type": "potion", "description": "restores health"}]}, stock=3))
    if "repair" in kinds:
        offers.append(_offer(provider, "repair", "repair", "Gear repair", "Repair work on worn equipment.",
                             _typical_price(canon, ("repair",), {"silver": 4}), {"repair_quality": "basic"}))
    if "paid_information" in kinds:
        offers.append(_offer(provider, "paid_information", "information", "Local news", "What is going on around here.",
                             _typical_price(canon, ("information", "rumor", "contract"), {"silver": 2}),
                             {"rumor_added": True}))
    return offers


_SERVICE_EFFECTS: dict[str, dict[str, Any]] = {
    "lodging": {"lodging_reserved": True, "rest_quality": "basic", "duration": "one_night"},
    "meal": {"meal_consumed": True, "morale": 1},
    "drink": {"drink_consumed": True},
    "repair": {"repair_quality": "basic"},
    "paid_information": {"rumor_added": True},
}


def _shots(canon: Mapping[str, Any], item_id: str, item: Mapping[str, Any]) -> Any:
    """The type of shots an offer's item is: the engine's own row for a type (``ammo:arrow``), or a thing of the world's
    that is one; None for anything else."""
    from app.apps.rpg.rules.interactions import ammunition, gear_items

    world = {"gear_words": _mapping(canon.get("gear_words"))}
    type_id = (item_id.removeprefix(ammunition.PREFIX) if item_id.startswith(ammunition.PREFIX) else
               clean_text(gear_items.derived(world, item).get("ammunition")) if item else "")
    return ammunition.types_of(world).get(type_id)


def _authored_offer(canon: Mapping[str, Any], provider: Mapping[str, Any], offer: ShopOffer) -> dict[str, Any]:
    effects: dict[str, Any] = dict(_SERVICE_EFFECTS.get(offer.service, {}))
    if offer.service == "shop_goods":
        item = next((row for row in lore_rows(canon, "items") if clean_text(row.get("id")) == offer.item_id), {})
        shots = _shots(canon, offer.item_id, item)  # sold by the bundle, wherever they are sold (ammunition.md, 5)
        effects = {"items_added": [{"item_id": offer.item_id, "name": offer.name, "quantity": shots.bundle if shots else 1,
                                    "type": "ammunition" if shots else clean_text(item.get("type")).casefold() or "goods",
                                    "description": clean_text(item.get("effect") or item.get("description")),
                                    **({"equipment": dict(_mapping(item.get("equipment")))}
                                       if _mapping(item.get("equipment")) else {})}]}
    priced = {"gold": offer.price.gold, "silver": offer.price.silver, "copper": offer.price.copper}
    built = _offer(provider, offer.service, offer.offer_key, offer.name, offer.description or offer.name,
                   priced, effects, stock=offer.stock)
    if offer.stock is not None:
        built["restock_per_day"] = offer.restock_per_day  # as the world wrote it: 0 never restocks (economy.md)
    if offer.recipe is not None:  # an upgrade: what it improves and takes (EV-5)
        built["recipe"] = offer.recipe.model_dump(mode="json")
    return built


def _authored_providers(
    canon: Mapping[str, Any],
    authored: tuple[ProviderEconomy, ...],
    npcs: Mapping[str, Mapping[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """The world's own economy: its sellers where it puts them, with its prices, stock and buy-back terms."""
    providers: dict[str, dict[str, Any]] = {}
    offers: dict[str, list[dict[str, Any]]] = {}
    for entry in authored:
        npc = _mapping(npcs.get(entry.provider_id))
        location_id = entry.location_id or clean_text(npc.get("location_id"))
        if not npc or not location_id:
            continue
        name = clean_text(npc.get("name")) or _label_from_id(entry.provider_id)
        provider: dict[str, Any] = {
            "provider_id": entry.provider_id,
            "provider_name": name,
            "aliases": sorted({name.casefold(), name.split()[0].casefold(), clean_text(npc.get("role")).casefold()} - {""}),
            "location_id": location_id,
            "service_kinds": sorted({offer.service for offer in entry.sells}),
        }
        if entry.buys is not None:
            provider["buys"] = {"item_types": list(entry.buys.item_types), "price_fraction": entry.buys.price_fraction}
        providers[entry.provider_id] = provider
        offers[entry.provider_id] = [_authored_offer(canon, provider, offer) for offer in entry.sells]
    return providers, offers


def _road_weather(route: Mapping[str, Any]) -> dict[str, Any]:
    """What a road authors for the weather (weather-and-seasons.md, 2.3 and 2.9), only what it names: the region whose
    sky it is walked under, the seasons it is shut (checked on import) and the line a closure is told with."""
    kept: dict[str, Any] = {}
    if clean_text(route.get("region_id")):
        kept["region_id"] = clean_text(route.get("region_id"))
    closed = route.get("closed_in")
    if isinstance(closed, list) and closed:
        kept["closed_in"] = [clean_text(season) for season in closed if clean_text(season)]
    if clean_text(route.get("closed_line")):
        kept["closed_line"] = clean_text(route.get("closed_line"))
    return kept


def _road_way(route: Mapping[str, Any]) -> dict[str, Any]:
    """What a road authors of its way (travel-modes.md, section 3), only what it names: the ways it is travelled by
    (none: a road), whether it runs one way, and the access it requires."""
    from app.apps.rpg.rules.ways import WAYS

    kept: dict[str, Any] = {}
    ways = [clean_text(way) for way in route.get("ways") or () if clean_text(way) in WAYS] \
        if isinstance(route.get("ways"), list) else []
    if ways:
        kept["ways"] = ways
    if route.get("one_way") is True:
        kept["one_way"] = True
    requires = [clean_text(need) for need in route.get("requires") or () if clean_text(need)] \
        if isinstance(route.get("requires"), list) else []
    if requires:
        kept["requires"] = requires
    return kept


def published_routes(revision: Any, canon: Mapping[str, Any], locations: list[dict[str, Any]], *,
                     start: str = "") -> list[dict[str, Any]]:
    """The world's roads as a campaign has them: its topology's between places it has (their weather and way),
    else roads by its regions, and one more to each place they leave unreached from ``start``."""
    by_id = {clean_text(row.get("id")): row for row in locations}
    routes: list[dict[str, Any]] = []
    for route in _rows(_mapping(getattr(revision, "topology", None)).get("routes")):
        origin, target = clean_text(route.get("from")), clean_text(route.get("to"))
        if origin in by_id and target in by_id:
            routes.append({"id": clean_text(route.get("id")), "from": origin, "to": target,
                           "travel_time": clean_text(route.get("travel_time")), **_road_weather(route),
                           **_road_way(route)})
    if not routes:  # a world that names no roads: roads by its regions (lore_sections.py)
        routes = lore_routes(locations, lore_rows(canon, "regions"))
    return joined_routes(routes, locations, lore_rows(canon, "regions"), start=start)  # none left unreached


def _stands_to_harm(value: Any) -> dict[str, Any]:
    """How a person stands to the kinds of harm, as their author wrote it; {} for what cannot be read."""
    try:
        return CreatureHarm.model_validate(value).model_dump(mode="json", exclude_defaults=True) if value else {}
    except ValueError:
        return {}


def _teaches(value: Any) -> list[Any]:
    """The powers a person teaches or a writing holds: ids, or rows with their author's price (meals x1000) and hours."""
    rows = [value] if isinstance(value, (str, Mapping)) else value if isinstance(value, list) else []
    return [{key: row[key] for key in ("power", "price", "hours") if row.get(key)} if isinstance(row, Mapping) else clean_text(row)
            for row in rows if (clean_text(row.get("power")) if isinstance(row, Mapping) else clean_text(row))]


def session_world_model(revision: Any, scenario: Any, *, present_at_start: Iterable[str] = ()) -> dict[str, Any]:
    """The per-session world the location registry and travel graph read for a published campaign."""

    canon = _mapping(getattr(revision, "canon", None))
    locations = _locations(revision)
    start = clean_text(getattr(scenario, "starting_location_id", ""))
    characters = lore_rows(canon, "characters")
    start_region = next((clean_text(row.get("region_id")) for row in locations if clean_text(row.get("id")) == start), "")
    capital_id = clean_text(_regions(canon).get(start_region, {}).get("capital"))
    homes = _npc_homes(characters, locations, start_location_id=start, present_at_start=present_at_start,
                       capital_id=capital_id)
    by_id = {clean_text(row.get("id")): row for row in locations}
    npcs: dict[str, dict[str, Any]] = {}
    for character in characters:
        npc_id = clean_text(character.get("id"))
        if not npc_id:
            continue
        npcs[npc_id] = {
            "id": npc_id,
            "name": clean_text(character.get("name")) or _label_from_id(npc_id),
            "role": clean_text(character.get("role")),
            "description": clean_text(character.get("biography") or character.get("description")),
            "location_id": homes.get(npc_id, ""),
            # Who they are, as dialogue plays them (RQ-2.2): their voice and what they want, and what they keep to
            # themselves, which stays on the server (edge/api/payloads/player_view.py).
            **{key: value for key, value in {
                "species": clean_text(character.get("species")),
                "personality": [clean_text(trait) for trait in _rows_or_texts(character.get("personality"))],
                "speech_style": clean_text(character.get("speech_style")),
                "goals": [clean_text(goal) for goal in _rows_or_texts(character.get("goals"))],
                "relationships": dict(_mapping(character.get("relationships"))),
                "secrets": [clean_text(secret) for secret in _rows_or_texts(character.get("secrets"))],
                # What else they are called ("the barkeep"), as the author wrote it: commands may name them so.
                "aliases": [clean_text(alias) for alias in _rows_or_texts(character.get("aliases")) if clean_text(alias)],
                "group_id": clean_text(character.get("group_id")),  # the group they answer for (EV-6)
                # never, or only through a story (party.md, 1); and the world's quest that is their own (party.md, 7)
                "recruitable": clean_text(character.get("recruitable")) if clean_text(character.get("recruitable"))
                in RECRUITABLE else "",
                "personal_story": clean_text(character.get("personal_story")),
                # the law that wants them, and its reward (crime-and-law.md, 14)
                "wanted_by": dict(_mapping(character.get("wanted_by"))),
                "captive": dict(_mapping(character.get("captive"))),  # who holds them (stealth-and-intrigue.md, 15)
                # the creed and devotion its author gave them (belief-and-culture.md, section 4, step 1.2): "none" is
                # a choice too; a minor's is never read (they follow their guardian's)
                "creed": clean_text(character.get("creed")),
                "devotion": clean_text(character.get("devotion")),
                # the source of the world's powers they have one of, and what powers do to them (powers.md, 4 and 7)
                "power_user": clean_text(character.get("power_user")) if clean_text(character.get("power_user"))
                in SOURCES else "",
                "harm": _stands_to_harm(character.get("harm")),
                **_kin_fields(character, {clean_text(row.get("id")) for row in characters}),
                # whom they know and their own warmth to them (social-life.md, 3), and the trades they came with
                # (npc-lives.md, 5): publication refuses a breach
                **{key: [dict(row) for row in _rows_or_texts(character.get(key)) if isinstance(row, Mapping)]
                   for key in ("ties", "trades")},
                # the powers they teach, each with its author's own price and hours or none (powers.md, section 9)
                "teaches_powers": _teaches(character.get("teaches_powers")),
            }.items() if value},
        }
    # Who they are, as the author wrote it (real-people.md, 1), kept only as publication checks it: a profile that
    # cannot stand is left out, and the person is written one in play.
    from app.apps.rpg.rules.dialogue.profiles import checked_profile

    world_ids = {"npcs": npcs, "groups": {clean_text(_mapping(row).get("id")): {} for row in lore_rows(canon, "groups")},
                 "locations": by_id, "items": lore_rows(canon, "items")}
    world_secrets = [secret for row in npcs.values() for secret in _mapping(row).get("secrets") or [] if secret]
    for character in characters:
        npc_id = clean_text(character.get("id"))
        if npc_id in npcs and isinstance(character.get("profile"), dict):
            profile, reason = checked_profile(character["profile"], world_ids, world_secrets)
            if not reason:
                npcs[npc_id]["profile"] = profile
    routes = published_routes(revision, canon, locations, start=start)
    sections, _findings = parse_play_sections(canon)
    providers: dict[str, dict[str, Any]] = {}
    if sections.providers:
        # The world wrote its economy: play it as written, not as inferred from people's roles.
        providers, offers = _authored_providers(canon, sections.providers, npcs)
    else:
        for npc in npcs.values():
            kinds = _role_services(npc["role"])
            if kinds and npc["location_id"]:
                name = npc["name"]
                providers[npc["id"]] = {
                    "provider_id": npc["id"],
                    "provider_name": name,
                    "aliases": sorted({name.casefold(), name.split()[0].casefold(), npc["role"].casefold()}),
                    "location_id": npc["location_id"],
                    "service_kinds": kinds,
                }
        offers = {provider_id: _service_offers(canon, provider) for provider_id, provider in providers.items()}
    world_locations: dict[str, dict[str, Any]] = {}
    for location_id, row in by_id.items():
        name = clean_text(row.get("name"))
        present = [
            {"id": npc["id"], "name": npc["name"], "role": npc["role"]}
            for npc in npcs.values()
            if npc["location_id"] == location_id
        ]
        services: list[str] = []
        for provider in providers.values():
            if provider["location_id"] == location_id:
                services.extend(kind for kind in provider["service_kinds"] if kind not in services)
        exits: dict[str, str] = {}
        for route in routes:
            other = route["to"] if route["from"] == location_id else route["from"] if route["to"] == location_id else ""
            if other:
                other_name = clean_text(by_id[other].get("name")) or _label_from_id(other)
                exits[other_name.casefold()] = other
        world_locations[location_id] = {
            "location_id": location_id,
            "name": name,
            "short_name": name.casefold(),
            "aliases": sorted({name.casefold(), _label_from_id(location_id).casefold(),
                               *(clean_text(alias).casefold() for alias in row.get("aliases") or () if clean_text(alias))}),
            "description": row["description"],
            "region_id": row["region_id"],
            "region_name": row["region_name"],
            "map_id": clean_text(row.get("map_id")),
            "deferred": bool(row.get("deferred")),
            "present_npcs": present,
            "services": services,
            "exits": exits,
            # How the world says the place is met: its climate, its weather at an opening, indoors or out.
            **({"environment": dict(_mapping(row.get("environment")))} if _mapping(row.get("environment")) else {}),
            # The land and site its author says it is, where the atlas reads it wrong (enemies.md, 1 and 4).
            **{key: clean_text(row.get(key)) for key, allowed in (("habitat_terrain", TERRAINS), ("site_kind", SITE_KINDS))
               if clean_text(row.get(key)) in allowed},
            # Who looks after a market chest here, when the world names one of its people (undertakings.md, 6).
            **({"strongbox": {"keeper": keeper}} if (keeper := clean_text(_mapping(row.get("strongbox")).get("keeper")))
               in npcs else {}),
            # The wards on it (powers.md, 10): what each bars, sees or holds stays on the server until it gives way.
            **({"wards": wards} if (wards := [dict(ward) for ward in _rows(row.get("wards"))]) else {}),
            # The trades that come and go here, whose dress opens its door (stealth-and-intrigue.md, 4).
            **({"callers": callers} if (callers := [clean_text(trade) for trade in row.get("callers") or ()
                                                    if clean_text(trade)]) else {}),
        }
    return {
        "schema_version": WORLD_MODEL_SCHEMA,
        "source": "published_world",
        "providers": providers,
        "items": [
            {"id": clean_text(item.get("id")), "name": clean_text(item.get("name")), "type": clean_text(item.get("type")),
             "effect": clean_text(item.get("effect") or item.get("description")),
             # How it is worn or wielded and fights, as the world wrote it (a slot and its numbers): a world's own
             # gear, not only the kinds the engine knows by name.
             **({"equipment": dict(_mapping(item.get("equipment")))} if _mapping(item.get("equipment")) else {}),
             # food's and drink's own quality and size, as authored (needs.md)
             **{key: item[key] for key in ("quality", "kcal", "ml") if isinstance(item.get(key), (str, int))
                and item.get(key)},
             # what its kind, rarity, level and value are read from (gear-and-items.md section 10): a unique stays one
             **{key: item[key] for key in ("rarity", "kind", "level", "price", "price_copper")
                if isinstance(item.get(key), (str, int, dict)) and not isinstance(item.get(key), bool) and item.get(key)},
             # what one blow, shot or use costs in a fight, and how often a turn holds it (action-points.md, 3); how
             # many uses a device holds (powers.md, section 3)
             **{key: item[key] for key in ("points", "a_turn", "device_uses", "disguise_kit")
                if isinstance(item.get(key), int) and not isinstance(item.get(key), bool) and item.get(key)},
             # how many shots a weapon is loaded with (0: it isn't), and what reloading it costs (ammunition.md, 3)
             **{key: item[key] for key in ("holds", "reload")
                if isinstance(item.get(key), int) and not isinstance(item.get(key), bool)},
             # what a weapon shoots, and which type shots are (ammunition.md, 2)
             **({"ammunition": clean_text(item.get("ammunition"))} if clean_text(item.get("ammunition")) else {}),
             # what hides who somebody is: a hood, or the dress of a group or a trade (stealth-and-intrigue.md, 4)
             **({"covers": True} if item.get("covers") is True else {}),
             **({"passes_for": clean_text(item.get("passes_for"))} if clean_text(item.get("passes_for")) else {}),
             # the powers a writing holds (powers.md, section 9)
             **({"teaches_powers": _teaches(item.get("teaches_powers"))} if _teaches(item.get("teaches_powers")) else {}),
             # what using it does, where its author says so (gear-and-items.md section 8)
             **({"use": {"effect": clean_text(_mapping(item["use"]).get("effect"))}}
                if clean_text(_mapping(item.get("use")).get("effect")) else {}),
             **({"properties": [clean_text(word) for word in item["properties"] if clean_text(word)]}
                if isinstance(item.get("properties"), list) else {})}
            for item in lore_rows(canon, "items")  # as authored, else the lore's (a world written as lore)
            if clean_text(item.get("id"))
        ],
        # The world's own words for its items (gear-and-items.md section 2 and 5): type words, name words, rarity
        # words, property words and materials, as its bundle writes them.
        **({"gear_words": {key: value for key, value in _mapping(canon.get("gear_words")).items()
                           if key in {"item_types", "item_words", "item_rarities", "property_words", "item_materials",
                                      "ammunition"}}}
           if _mapping(canon.get("gear_words")) else {}),
        # The world's groups (its factions, unions, networks), by what the world says of them, for a question about
        # one ("what is the union?": the intent gate found none named in a world written as lore).
        # A group's leader (a person's id) is the story threads' to guard and to judge: naming them before the force
        # is revealed, and their fate at National stakes (main-story.md, 2 and 2b).
        "groups": {clean_text(row.get("id")): {"name": clean_text(row.get("name")),
                                          "summary": clean_text(row.get("summary") or row.get("agenda")
                                                           or row.get("description")),
                                          **({"leader": clean_text(row.get("leader"))}
                                             if clean_text(row.get("leader")) else {})}
                   for row in [*_rows(canon.get("factions")), *lore_rows(canon, "groups")]
                   if clean_text(row.get("id")) and clean_text(row.get("name"))},
        "offers": offers,
        "world_id": clean_text(getattr(revision, "world_id", "")),
        "world_revision": int(getattr(revision, "revision", 0) or 0),
        "start_location_id": start,
        "locations": world_locations,
        "routes": routes,
        "npcs": npcs,
        # Which parts of how the world plays its author wrote, and which launch inferred (RQ-2.0).
        "authorship": authorship(sections),
        "routines": [routine.model_dump(mode="json") for routine in sections.routines],
        "knowledge": [entry.model_dump(mode="json") for entry in sections.knowledge],
        "pressures": [pressure.model_dump(mode="json") for pressure in sections.pressures],
        # What the world's facts change, and who answers for its groups (EV-1, rules/consequences.py).
        **({"fact_effects": [effect.model_dump(mode="json", exclude_none=True) for effect in sections.fact_effects]}
           if sections.fact_effects else {}),
        # What the hero's deeds outside a quest leave (delayed-consequences.md, 5; rules/deeds.py).
        **({"deed_facts": [row.model_dump(mode="json", exclude_none=True) for row in sections.deed_facts]}
           if sections.deed_facts else {}),
        **({"group_members": [row.model_dump(mode="json") for row in sections.group_members]}
           if sections.group_members else {}),
        # Its level budgets (EV-2, rules/budgets.py); a world that writes none plays from the derived table.
        **({"budgets": [row.model_dump(mode="json") for row in sections.budgets]} if sections.budgets else {}),
        # The world's own rides and lines (travel-modes.md, sections 3 and 4): resolved into the campaign at launch.
        **({"travel_authored": dict(sections.travel)} if sections.travel else {}),
        # Its words for word (news-and-reputation.md, 12): fame levels, traits, the crier, its means of word.
        **({"word_words": sections.word.model_dump(mode="json", exclude_none=True, exclude_defaults=True)}
           if sections.word and sections.word.written() else {}),
        # Its own scale for the hero's conduct (conduct-and-character.md, 5), shown to the player alone.
        **({"conduct_label": sections.conduct.model_dump(mode="json")} if sections.conduct else {}),
        # Who keeps the peace where (real-people.md, 4): whom a threatened person may call.
        **({"watch": [{key: value for key, value in row.model_dump(mode="json", exclude_none=True).items()
                       if value or key not in _SAID_ONLY} for row in sections.watch]} if sections.watch else {}),
        # Its brokers of paid work (guilds-and-fixers.md, 15); a world that writes none gets its genre's at launch.
        **({"brokers": [row.model_dump(mode="json") for row in sections.brokers]} if sections.brokers else {}),
        # What the world calls its money (world-economy.md, 3); a world that names none counts in gold, silver, copper.
        **({"currency": sections.currency.model_dump(mode="json")} if sections.currency else {}),
        # Its laws over trade (world-economy.md, 12); a world that writes none taxes its towns' markets.
        **({"economy_laws": [row.model_dump(mode="json", exclude_defaults=True) for row in sections.laws]}
           if sections.laws else {}),
        # Its seasonal goods and its fairs (world-economy.md, 11); a world that writes none takes the defaults.
        **({"economy_seasonal": list(sections.seasonal)} if sections.seasonal is not None else {}),
        **({"economy_fairs": [row.model_dump(mode="json") for row in sections.fairs]}
           if sections.fairs is not None else {}),
        # The game master's palette (EV-0, EV-10): what its areas hold and favour, as its author wrote it.
        **({"gm_guide": dict(_mapping(canon.get("gm_guide")))} if _mapping(canon.get("gm_guide")) else {}),
        # How its regions play (enemies.md, 7 and 10): an author's danger band and master, by region.
        **({"region_play": region_play(canon)} if region_play(canon) else {}),
        # Every quest the world has, as the log would keep it: one not in the log yet can be offered in play.
        # A world written as lore (World Forge's) keeps its quests as entities: they are its quests all the same.
        "quests": {clean_text(quest.get("id")): world_quest_row(quest, start) for quest in lore_rows(canon, "quests")
                   if clean_text(quest.get("id"))},
    }


# Who will travel with the player when asked, from the world's own words: a "guide and first companion" at
# once, a "reluctant protector" once trusted.
_COMPANION_WORDS = (("companion", 0), ("guide", 0), ("protector", 20), ("ally", 20), ("mercenary", 20))


# A creature's fighting numbers by the world's threat rating for it (the bestiary rates threat, not stats).
_THREAT_STATS: dict[str, dict[str, int]] = {
    "low": {"level": 1, "hp": 10, "defense": 10, "damage_min": 1, "damage_max": 4, "accuracy_bonus": 1, "xp_value": 25},
    "medium": {"level": 3, "hp": 18, "defense": 12, "damage_min": 2, "damage_max": 6, "accuracy_bonus": 2, "xp_value": 60},
    "high": {"level": 5, "hp": 28, "defense": 13, "damage_min": 3, "damage_max": 8, "accuracy_bonus": 3, "xp_value": 120},
    "extreme": {"level": 8, "hp": 45, "defense": 15, "damage_min": 4, "damage_max": 10, "accuracy_bonus": 4, "xp_value": 250},
}
_THREAT_ALIASES = {"minor": "low", "moderate": "medium", "severe": "high", "boss": "extreme", "legendary": "extreme",
                   "mythic": "extreme", "deadly": "extreme", "situational": "low", "variable": "medium",
                   "dangerous": "medium", "elite": "high"}


def threat_stats(threat: str) -> dict[str, int]:
    """A creature's fighting numbers for the world's threat rating of it (an unknown rating is a medium threat)."""
    threat = threat.casefold()
    return dict(_THREAT_STATS.get(_THREAT_ALIASES.get(threat, threat), _THREAT_STATS["medium"]))


# A creature's behaviour as its lore tells it, where the world names none (encounters.md): the first that fits.
_BEHAVIOUR_WORDS = (
    ("guards", ("guard", "guardian", "sentinel", "warden", "oath", "oaths", "post", "territorial", "keeper")),
    ("ambushes", ("ambush", "ambushes", "lurk", "lurks", "stalk", "stalks", "stolen face", "disguise", "camouflage")),
    ("calls_allies", ("pack", "swarm", "horde", "splits", "summons", "calls", "hive", "brood")),
    ("flees_when_hurt", ("wolf", "hound", "jackal", "fox", "docile", "skittish", "timid", "cowardly", "scavenger")),
)


# Creatures that can be talked to, where the world does not say (encounters.md): people of a kind, and the knowing.
_SPEAKING_WORDS = ("bandit", "brigand", "thief", "raider", "smuggler", "pirate", "cultist", "knight", "soldier",
                   "guard", "warrior", "mage", "witch", "goblin", "orc", "ogre", "troll", "giant", "archon", "oath",
                   "oaths", "speaks", "talks", "bargains")


def derived_speaks(row: Mapping[str, Any]) -> bool:
    """Whether a creature can be talked to, from its name and traits."""
    lore = " ".join([clean_text(row.get("name")), *map(clean_text, row.get("traits") or ())]).casefold()
    words = f" {' '.join(re.findall(r'[a-z]+', lore))} "
    return any(f" {cue} " in words for cue in _SPEAKING_WORDS)


def derived_behaviour(row: Mapping[str, Any]) -> str:
    """How a creature fights, from its name and traits; ``fights`` when they say nothing of it."""
    lore = " ".join([clean_text(row.get("name")), *map(clean_text, row.get("traits") or ())]).casefold()
    words = f" {' '.join(re.findall(r'[a-z]+', lore))} "
    return next((behaviour for behaviour, cues in _BEHAVIOUR_WORDS if any(f" {cue} " in words for cue in cues)), "fights")


def creature_habitats(row: Mapping[str, Any], play: Any = None) -> dict[str, Any]:
    """Where a world's creature lives (enemies.md, 2): the terrains and site kinds its author wrote, else those its
    name, traits and free-text habitats tell (none where no word fits: it lives anywhere); the regions it keeps to
    (its author's, else World Forge's ``region_ids``); whether it is one of a kind."""
    from app.apps.rpg.rules.ecology import derived_habitats

    authored = {"terrains": list(getattr(play, "terrains", ()) or ()),
                "site_kinds": list(getattr(play, "site_kinds", ()) or ())}
    habitats = authored if any(authored.values()) else derived_habitats(
        row.get("name"), row.get("traits"), row.get("habitats"), row.get("habitat"))
    regions = list(getattr(play, "regions", ()) or ()) or [
        clean_text(region) for region in row.get("region_ids") or () if clean_text(region)]
    return {"habitats": habitats, "regions": regions, "unique": bool(getattr(play, "unique", False))}


def creature_ecology(row: Mapping[str, Any], play: Any = None, *, behaviour: str = "", kind: str = "") -> dict[str, Any]:
    """How common a world's creature is where it lives, its habit of company and who joins it (enemies.md, 3 and 12):
    its author's, else weight 6 and the company its words, behaviour and kind tell."""
    from app.apps.rpg.rules.ecology import DEFAULT_WEIGHT, derived_group

    weight = getattr(play, "encounter_weight", None)
    group = getattr(play, "group", None) or derived_group(
        {"name": row.get("name"), "traits": row.get("traits"), "behaviour": behaviour, "kind": kind})
    return {"encounter_weight": weight or DEFAULT_WEIGHT, "group": group,
            "companions": [clean_text(ref) for ref in getattr(play, "companions", ()) or () if clean_text(ref)]}


def lore_choices(row: Mapping[str, Any]) -> dict[str, Any]:
    """What World Forge chose for a creature from the game's closed lists (enemies.md, 14), as ``CreaturePlay``
    fields, each kept only when it is on its list: its kind, archetype, company and behaviour, the terrain and site
    kind it lives in, its regions and how common it is."""
    from app.apps.rpg.rules.creature_kinds import ARCHETYPES, KINDS
    from app.apps.rpg.rules.designs import BEHAVIOURS, WEIGHT_WORDS
    from app.apps.rpg.rules.ecology import GROUPS

    lists = {"kind": KINDS, "archetype": ARCHETYPES, "group": GROUPS, "behaviour": BEHAVIOURS}
    chosen: dict[str, Any] = {key: clean_text(row.get(key)) for key, values in lists.items()
                              if clean_text(row.get(key)) in values}
    if clean_text(row.get("terrain")) in TERRAINS:
        chosen["terrains"] = (clean_text(row.get("terrain")),)
    if clean_text(row.get("site_kind")) in SITE_KINDS:
        chosen["site_kinds"] = (clean_text(row.get("site_kind")),)
    regions = tuple(clean_text(region) for region in row.get("region_ids") or () if clean_text(region))
    if regions:
        chosen["regions"] = regions
    if clean_text(row.get("how_common")) in WEIGHT_WORDS:
        chosen["encounter_weight"] = WEIGHT_WORDS[clean_text(row.get("how_common"))]
    return chosen


def bestiary_mechanics(revision: Any) -> dict[str, Any]:
    """The world's creatures as combat definitions: numbers by threat, its weakness stuns it for a turn, and it
    behaves as the world says (else as its lore tells, ``derived_behaviour``)."""

    from app.apps.rpg.rules.creature_kinds import kind_fields, matched_kind, speaks_by_kind

    canon = _mapping(getattr(revision, "canon", None))
    played = {entry.id: entry for entry in parse_play_sections(canon)[0].bestiary}
    masters = {row["master"]["creature"] for row in region_play(canon).values() if row.get("master")}
    creatures: dict[str, Any] = {}
    for row in lore_rows(canon, "bestiary"):
        creature_id = clean_text(row.get("id"))
        if not creature_id:
            continue
        threat = clean_text(row.get("threat")).casefold()
        stats = threat_stats(threat)
        # Its author's play, with what it leaves out taken from World Forge's choices (enemies.md, 14).
        play = played.get(creature_id)
        chosen = {**lore_choices(row), **({"unique": True} if creature_id in masters else {})}
        if chosen:
            play = (CreaturePlay(id=creature_id, **chosen) if play is None
                    else play.model_copy(update={key: value for key, value in chosen.items() if not getattr(play, key)}))
        if play is not None and play.stats is not None:
            stats = play.stats.model_dump()
        weakness = clean_text(row.get("weakness"))
        aliases = [part.strip() for part in re.split(r",|\band\b|\bor\b", weakness) if part.strip()]
        boss = threat in {"boss", "extreme", "legendary"} or bool(play is not None and play.phases)
        effect = (play.weakness_effect if play is not None and play.weakness_effect else "stun")
        creatures[creature_id] = {
            "definition_id": creature_id,
            "definition_revision": int(getattr(revision, "revision", 1) or 1),
            "name": clean_text(row.get("name")) or _label_from_id(creature_id),
            **stats,
            "armor": 0,
            "initiative_bonus": 1 if "fast" in " ".join(row.get("traits") or ()).casefold() else 0,
            "morale_threshold": 35,
            "tags": [clean_text(trait) for trait in row.get("traits") or () if clean_text(trait)],
            "budget_cost": stats["xp_value"],
            "vulnerabilities": (
                [{"trigger_tag": weakness, "aliases": aliases, "condition": "stunned", "duration_turns": 1, "magnitude": 1,
                  "effect": effect}]
                if weakness else []
            ),
            # EV-2: what blunts its hurt, a boss's phases, a fight with no escape, and what it regains when left (a
            # boss half of what it lost, by default; another all of it, as before).
            "resists": list(play.resists) if play is not None else [],
            **({"harm": play.harm.model_dump(mode="json", exclude_defaults=True)} if play is not None and play.harm else {}),
            "phases": [phase.model_dump() for phase in play.phases] if play is not None else [],
            "no_escape": bool(play is not None and play.no_escape),
            "recovers": (play.recovers if play is not None and play.recovers is not None else 0.5 if boss else 1.0),
            "boss": boss,
            "behaviour": play.behaviour if play is not None and row.get("behaviour") else derived_behaviour(row),
            "threat": threat,
            "loot": [drop.model_dump() for drop in play.loot] if play is not None else [],
            **creature_habitats(row, play),
            "source": "published_world_bestiary",
        }
        creature = creatures[creature_id]
        # What it is (enemies.md, 6), its company by it (12), then how it fights and the levels it is met at (6, 7).
        named = getattr(play, "kind", None) or matched_kind(creature["name"], creature["tags"])
        creature.update(creature_ecology(row, play, behaviour=creature["behaviour"], kind=named))
        creature.update(kind_fields(
            creature["name"], creature["tags"], level=int(stats.get("level") or 1), group=creature["group"],
            single=boss or creature["unique"] or creature_id in masters, kind=named,
            archetype=getattr(play, "archetype", None),
            levels=play.levels.model_dump() if play is not None and play.levels is not None else None))
        # Whether it talks: its author's word, else its kind's; by its lore, for a kind that may or may not and for
        # one no word told (a beast only by default).
        if play is not None and play.family:  # its family, the rank it stands for, its champions (enemies.md, 8)
            creature["family"] = play.family
        if play is not None and play.rank:
            creature["rank"] = play.rank
        if play is not None and play.champion_names:
            creature["champion_names"] = list(play.champion_names)
        # How many points it has, and the attacks it names (action-points.md, 6); without them it strikes once.
        if play is not None and play.points:
            creature["points"] = play.points
        if play is not None and play.attacks:
            creature["attacks"] = [attack.model_dump(exclude_none=True) for attack in play.attacks]
        if play is not None and play.powers:  # its powers, or the mark that it has one (powers.md, 7)
            creature["powers"] = [power.model_dump(exclude_none=True) for power in play.powers]
        if play is not None and play.power_user:
            creature["power_user"] = play.power_user
        if play is not None and play.ammunition:  # the shots it may leave (ammunition.md, 6)
            creature["ammunition"] = play.ammunition
        if play is not None and play.signature:  # a boss's own (enemies.md, 10)
            creature["signature"] = play.signature
        if play is not None and play.entrance:
            creature["entrance"] = play.entrance
        lore_speaks = derived_speaks(row)
        creature["speaks"] = (row["speaks"] is True if "speaks" in row
                              else speaks_by_kind(creature["kind"], lore_speaks) if named else lore_speaks)
    return {"creatures": creatures} if creatures else {}


def companion_candidates(world_model: Mapping[str, Any]) -> dict[str, int]:
    """Characters who can join the party, with the trust each needs first."""
    candidates: dict[str, int] = {}
    for npc_id, npc in _mapping(world_model.get("npcs")).items():
        role = f"{clean_text(_mapping(npc).get('role'))}".casefold()
        trust = min((needed for word, needed in _COMPANION_WORDS if word in role), default=None)
        if trust is not None:
            candidates[str(npc_id)] = trust
    return candidates


def creator_setup(revision: Any, scenario: Any, world_model: Mapping[str, Any], world: Mapping[str, Any]) -> dict[str, Any]:
    """The creator setup the turn engine reads each turn, so it never fills in its built-in starter town."""

    canon = _mapping(getattr(revision, "canon", None))
    locations = _mapping(world_model.get("locations"))
    npcs = _mapping(world_model.get("npcs"))
    start = clean_text(world_model.get("start_location_id"))
    return {
        "title": clean_text(getattr(revision, "title", "")) or clean_text(world.get("title")),
        "genre": clean_text(world.get("genre")) or "fantasy",
        "setting": clean_text(canon.get("summary")) or clean_text(world.get("description")),
        "premise": clean_text(_mapping(canon.get("isekai_premise")).get("summary")) or clean_text(world.get("description")),
        "themes": [clean_text(theme) for theme in canon.get("themes") or () if clean_text(theme)],
        "locations": [
            {
                "location_id": location_id,
                "name": location["name"],
                "description": location["description"],
                "tags": ["published_world"] + (["deferred"] if location.get("deferred") else []),
                "metadata": {"region_id": location["region_id"], "region_name": location["region_name"],
                             "connected_location_ids": sorted(set(location["exits"].values()))},
            }
            for location_id, location in locations.items()
        ],
        "factions": [
            {
                "faction_id": clean_text(row.get("id")),
                "name": clean_text(row.get("name")),
                "description": clean_text(row.get("agenda") or row.get("description")),
                "goals": [clean_text(row.get("agenda"))] if clean_text(row.get("agenda")) else [],
                "relationships": {},
                "metadata": {},
            }
            for row in _rows(canon.get("factions"))
            if clean_text(row.get("id"))
        ],
        "npc_seeds": [
            {
                "npc_id": npc["id"],
                "name": npc["name"],
                "role": npc["role"],
                "description": npc["description"],
                "goals": [],
                "faction_id": None,
                "location_id": npc["location_id"] or None,
                "must_survive": False,
                "metadata": {"source": "published_world"},
            }
            for npc in npcs.values()
        ],
        "starting_location_id": start,
        "starting_npc_ids": [
            clean_text(npc_id) for npc_id in getattr(scenario, "initial_npc_ids", ()) or ()
            if _mapping(npcs.get(clean_text(npc_id))).get("location_id") == start
        ],
    }


def _canon_item(canon: Mapping[str, Any], item_id: str) -> dict[str, Any]:
    return next((row for row in lore_rows(canon, "items") if clean_text(row.get("id")) == item_id), {})


def _pack_row(canon: Mapping[str, Any], item_id: str, quantity: int = 1, *, name: str = "") -> dict[str, Any]:
    """One of the world's items as the hero's pack holds it."""
    canon_item = _canon_item(canon, item_id)
    return {
        "id": item_id,
        "name": name or clean_text(canon_item.get("name")) or _label_from_id(item_id),
        "quantity": quantity,
        "type": clean_text(canon_item.get("type")) or "misc",
        "description": clean_text(canon_item.get("effect") or canon_item.get("description")),
        "rarity": clean_text(canon_item.get("rarity")),
    }


# A new hero picks up to this many of the world's own things for their starting pack (Q-59), from a short list of its
# plain ones: common or uncommon (or of no rarity), never a quest's or one the player may not know of.
STARTING_ITEM_PICKS = 3
_STARTING_ITEM_CHOICES = 12
_STARTING_RARITIES = ("common", "", "uncommon")
_NOT_STARTING_TYPES = frozenset({"quest", "key", "artifact", "relic", "currency"})


def _hidden_item_ids(canon: Mapping[str, Any]) -> set[str]:
    entities = canon.get("entities")
    rows = entities.values() if isinstance(entities, Mapping) else entities or ()
    return {clean_text(_mapping(row).get("id")) for row in rows
            if clean_text(_mapping(row).get("visibility")) == "hidden_from_player"}


def starting_item_choices(canon: Mapping[str, Any]) -> list[dict[str, str]]:
    """The world's things a new hero may pick for their starting pack (Q-59): its plain items, at most twelve, the
    commonest first, then by name."""
    hidden = _hidden_item_ids(canon)
    rows: dict[str, tuple[int, dict[str, str]]] = {}
    for row in lore_rows(canon, "items"):
        item_id, name = clean_text(row.get("id")), clean_text(row.get("name"))
        rarity, kind = clean_text(row.get("rarity")).casefold(), clean_text(row.get("type")).casefold()
        if (not item_id or not name or item_id in hidden or item_id in rows or rarity not in _STARTING_RARITIES
                or kind in _NOT_STARTING_TYPES):
            continue
        rows[item_id] = (_STARTING_RARITIES.index(rarity), {
            "id": item_id, "name": name, "type": kind or "misc",
            "description": clean_text(row.get("effect") or row.get("description"))})
    ordered = sorted(rows.values(), key=lambda pair: (pair[0], pair[1]["name"].casefold(), pair[1]["id"]))
    return [row for _, row in ordered[:_STARTING_ITEM_CHOICES]]


def picked_starting_items(canon: Mapping[str, Any], picks: Any) -> list[dict[str, Any]]:
    """The items a new hero picked from ``starting_item_choices``, as pack rows: one of each, at most
    ``STARTING_ITEM_PICKS``. A pick the world does not offer is dropped: the player proposes, the world decides."""
    offered = {row["id"]: row for row in starting_item_choices(canon)}
    chosen: list[str] = []
    for pick in picks if isinstance(picks, (list, tuple)) else ():
        item_id = clean_text(pick)
        if item_id in offered and item_id not in chosen:
            chosen.append(item_id)
    return [_pack_row(canon, item_id, name=offered[item_id]["name"]) for item_id in chosen[:STARTING_ITEM_PICKS]]


def opening_kit(
    revision: Any,
    scenario: Any,
    *,
    equipment: Iterable[Mapping[str, Any]],
    inventory: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """The opening's starting items and purse, keeping the build's equipped gear so the hero can still fight; an
    opening that equips the hero itself (``equipment``: slot and item) carries that gear instead."""

    canon = _mapping(getattr(revision, "canon", None))
    resources = _mapping(getattr(scenario, "starting_resources", None))
    authored = [_mapping(row) for row in resources.get("equipment") or () if clean_text(_mapping(row).get("id"))]
    equipped = {clean_text(item.get("name")).casefold() for item in equipment}
    items: list[dict[str, Any]] = [] if authored else [
        dict(item) for item in inventory if clean_text(item.get("name")).casefold() in equipped]
    worn: list[dict[str, str]] = []
    for row in authored:
        item = _pack_row(canon, clean_text(row.get("id")))
        worn.append({"slot": clean_text(row.get("slot")) or "Gear", "name": item["name"]})
        items.append(item)
    for raw in resources.get("inventory") or ():
        item_id = clean_text(raw if isinstance(raw, str) else _mapping(raw).get("id"))
        if not item_id:
            continue
        quantity = int(_mapping(raw).get("quantity") or 1) if isinstance(raw, Mapping) else 1
        existing = next((row for row in items if row.get("id") == item_id), None)
        if existing is not None:
            existing["quantity"] = int(existing.get("quantity") or 1) + quantity
            continue
        items.append(_pack_row(canon, item_id, quantity))
    currency = {"gold": 0, "silver": 0, "copper": 0}
    for coin, amount in _mapping(resources.get("currency")).items():
        if coin in currency:
            currency[coin] = max(0, int(amount or 0))
    stats = _mapping(resources.get("stats"))
    return {
        "inventory": items,
        "currency": currency,
        "equipment": worn,
        "health": int(stats.get("health") or 0),
        "aether": int(stats.get("aether") or stats.get("mana") or 0),
        "knowledge": [clean_text(value) for value in resources.get("knowledge") or () if clean_text(value)],
    }


def opening_quests(revision: Any, scenario: Any, *, lead_seed_id: str = "", story_running: bool = False,
                   arc_opening: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """The quest log at the opening: the world's intro quests, then the quests the opening's story seeds lead to.

    ``lead_seed_id`` names the seed the player chose to start with (a classic new game's opening hook): its quest
    leads the log, and is the active one. While a main story runs (``story_running``; main-story.md, Q-118) only the
    intro quests, the arc's opening quests and the seed the player picked enter it: the other seeds stay world quests
    their givers may offer in play (``withheld_seeds``).
    """

    canon = _mapping(getattr(revision, "canon", None))
    quests = {clean_text(row.get("id")): row for row in lore_rows(canon, "quests") if clean_text(row.get("id"))}
    seeds = {clean_text(row.get("id")): row for row in getattr(revision, "adventure_seeds", ()) or () if isinstance(row, Mapping)}
    start = clean_text(getattr(scenario, "starting_location_id", ""))
    ordered: list[tuple[dict[str, Any], str]] = [
        (quest, "") for quest in quests.values()
        if clean_text(quest.get("tier")) == "intro" and start in (quest.get("locations") or ())
    ]
    seed_ids = [clean_text(seed_id) for seed_id in getattr(scenario, "opening_seed_ids", ()) or ()]
    if lead_seed_id in seeds:
        seed_ids = [lead_seed_id, *(seed_id for seed_id in seed_ids if seed_id != lead_seed_id)]
        lead = quests.get(clean_text(_mapping(seeds[lead_seed_id]).get("quest_id")))
        if lead is not None:
            ordered = [(quest, hook) for quest, hook in ordered if quest is not lead]
            ordered.insert(0, (lead, clean_text(_mapping(seeds[lead_seed_id]).get("hook"))))
    for seed_id in seed_ids:
        seed = _mapping(seeds.get(seed_id))
        quest = quests.get(clean_text(seed.get("quest_id")))
        if story_running and seed_id != lead_seed_id:  # the small start is not undone (Q-118)
            continue
        if quest and all(quest is not existing for existing, _ in ordered):
            ordered.append((quest, clean_text(seed.get("hook"))))
    for quest_id in arc_opening if story_running else ():  # the arc's prologue (main-story.md, 1)
        quest = quests.get(clean_text(quest_id))
        if quest and all(quest is not existing for existing, _ in ordered):
            ordered.append((quest, ""))
    return [{**world_quest_row(quest, start, hook=hook), "status": "active" if index == 0 else "available"}
            for index, (quest, hook) in enumerate(ordered)]


def withheld_seeds(revision: Any, scenario: Any, *, lead_seed_id: str = "",
                   arc_opening: tuple[str, ...] = ()) -> list[str]:
    """The opening's seed quests a running main story holds back that have no giver to offer them (Q-118): each comes
    later as an event, after the main story's act 1 (``rules/arc/setup.withheld_offers``). A finale's seed stays held
    back (Q-102)."""
    canon = _mapping(getattr(revision, "canon", None))
    quests = {clean_text(row.get("id")): row for row in lore_rows(canon, "quests") if clean_text(row.get("id"))}
    seeds = {clean_text(row.get("id")): row for row in getattr(revision, "adventure_seeds", ()) or () if isinstance(row, Mapping)}
    held = []
    for seed_id in (clean_text(seed) for seed in getattr(scenario, "opening_seed_ids", ()) or ()):
        quest_id = clean_text(_mapping(seeds.get(seed_id)).get("quest_id"))
        quest = _mapping(quests.get(quest_id))
        if seed_id == lead_seed_id or quest_id in arc_opening or not quest:
            continue
        if clean_text(quest.get("tier")) in {"finale", "intro"} or clean_text(quest.get("giver_id")):
            continue
        held.append(quest_id)
    return held


def world_quest_row(quest: Mapping[str, Any], start: str, *, hook: str = "") -> dict[str, Any]:
    """A world's quest as a campaign's log keeps it (without its status): the opening's log, and a quest offered in
    play that the log does not have yet."""
    quest_id = clean_text(quest.get("id"))
    places = [clean_text(place) for place in quest.get("locations") or () if clean_text(place)]
    return {
        "id": quest_id,
        "quest_id": quest_id,
        "title": _to_the_hero(clean_text(quest.get("title") or quest.get("name"))) or _label_from_id(quest_id),
        "objective": _to_the_hero(clean_text(quest.get("objective"))),
        "hook": _to_the_hero(hook),
        "rewards": [clean_text(reward) for reward in quest.get("rewards") or () if clean_text(reward)],
        "locations": places,
        # The player starts at the opening's place, so a quest that names it has already been there.
        "visited_locations": [start] if start in places else [],
        # A quest of steps, its deadline and who gave it, and its kind (an intro, a finale), as the world wrote them.
        **{key: quest[key] for key in ("steps", "deadline_hours", "giver_id", "tier", "sets", "requires", "forbids",
                                       "pardon")  # a pardon quest's law (crime-and-law.md, 11)
           if quest.get(key)},
        **({"objective": _to_the_hero(clean_text(_mapping(quest["steps"][0]).get("summary")) or clean_text(quest.get("objective")))}
           if quest.get("steps") else {}),
        "source": "published_world",
    }


def _to_the_hero(text: str) -> str:
    """A quest's words as the hero reads them: an author's "the protagonist" is the hero ("Repair the protagonist's
    phone" is "Repair your phone"). Only where the words read as written (a possessive, an object); a sentence that
    opens with it keeps it, its verb being the author's."""
    text = re.sub(r"\b[Tt]he protagonist's\b", lambda match: "Your" if match.group(0)[0] == "T" else "your", text)
    return re.sub(r"(?<=[a-z,;] )the protagonist\b", "you", text)



def _kin_fields(character: Mapping[str, Any], people: set[str]) -> dict[str, Any]:
    """A person's kin, birth and age as the world keeps them (family.md, sections 3, 4 and 14): each tie whole and
    naming a person of the world (publication refuses a breach; this keeps only what can stand), a known age band
    and stage, and a birth day."""
    from app.apps.rpg.foundation.state import kinship as K

    npc_id = clean_text(character.get("id"))
    kin = [dict(row) for row in _rows_or_texts(character.get("kin")) if isinstance(row, Mapping)
           and K.tie_from_view(npc_id, row, source="authored") is not None and clean_text(row.get("with")) in people]
    born = _mapping(character.get("born"))
    return {"kin": kin,
            "age_band": clean_text(character.get("age_band")) if character.get("age_band") in K.BANDS else "",
            "stage": clean_text(character.get("stage")) if character.get("stage") in K.STAGES else "",
            "born": {"day": born["day"], "exact": born.get("exact") is not False}
            if isinstance(born.get("day"), int) and not isinstance(born.get("day"), bool) else {}}

__all__ = [
    "STARTING_ITEM_PICKS",
    "WORLD_MODEL_SCHEMA",
    "bestiary_mechanics",
    "lore_choices",
    "companion_candidates",
    "creator_setup",
    "location_label",
    "opening_kit",
    "opening_quests",
    "withheld_seeds",
    "picked_starting_items",
    "published_locations",
    "session_world_model",
    "starting_item_choices",
    "world_quest_row",
]

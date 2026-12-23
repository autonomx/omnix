"""A published world's regions, places, providers and roads, as the session's world model holds them."""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from .lore_sections import joined_routes, lore_location_rows, lore_routes, lore_rows
from .world_play_sections import CreatureHarm, ProviderEconomy, ShopOffer
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.ecology import TERRAINS
from app.apps.rpg.rules.economy.currency import parse_units, runs_in
from app.apps.rpg.foundation.safe_values import clean_text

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
        # That ground is the region's wilds, where its author says what they are: a city's outskirts are read as its
        # streets otherwise, where nothing is ever met.
        parent = location_id.rpartition(":")[0]
        wilds = (clean_text(region.get("wilds_terrain"))
                 if parent in region_of and not location_id.endswith(":interior") else "")
        places.append({
            **({"habitat_terrain": wilds} if wilds in TERRAINS else {}),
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

from __future__ import annotations



SERVICE_PRICES: dict[str, dict[str, dict[str, int]]] = {
    "inn": {
        "common_room": {"silver": 8},
        "private_room": {"silver": 2},
        "meal": {"copper": 3},
        "ale": {"copper": 5},
    },
    "travel": {
        "local_passage": {"silver": 5},
        "guarded_passage": {"gold": 1, "silver": 5},
    },
    "repair": {
        "basic_repair": {"silver": 6},
        "armor_repair": {"gold": 1},
        "weapon_repair": {"silver": 8},
    },
}


ITEM_PRICES: dict[str, dict[str, int]] = {
    "torch": {"silver": 1},
    "rope": {"silver": 3},
    "dagger": {"silver": 8},
    "iron_sword": {"gold": 1, "silver": 5},
    "short_bow": {"gold": 1, "silver": 2},
    "health_potion": {"gold": 3},
    "bread": {"copper": 2},
    "waterskin": {"silver": 4},
}


# -- staples (docs/rpg/design/needs.md, Q-82): one price source, the world's own meal --------------------------------
STAPLE_MEAL_COPPER = 6  # a world with no meals of its own (rules/population.py's fallback)
# Each staple's price as a share (percent) of the meal: a day's ration two meals, a waterskin ten.
STAPLE_SHARES: dict[str, int] = {"meal": 100, "ration": 200, "snack": 50, "drink": 50, "hearty_meal": 300,
                                 "waterskin": 1000}
_COPPER = {"gold": 100, "silver": 10, "copper": 1}


def _copper(price: object) -> int:
    if not isinstance(price, dict):
        return 0
    return sum(int(price.get(coin) or 0) * value for coin, value in _COPPER.items())


def median_meal(world_model: object) -> int:
    """The world's meal price in copper: the middle of its own meal offers that are not staples, else 6 copper."""
    offers = world_model.get("offers") if isinstance(world_model, dict) else None
    prices = sorted(_copper(offer.get("price")) for rows in (offers or {}).values() if isinstance(rows, list)
                    for offer in rows if isinstance(offer, dict) and offer.get("service_kind") == "meal"
                    and offer.get("staple") is not True)
    prices = [price for price in prices if price > 0]
    return prices[len(prices) // 2] if prices else STAPLE_MEAL_COPPER


def staple_price(world_model: object, kind: str) -> int:
    """A staple's price in copper (at least 1): its share of the world's meal."""
    return max(1, median_meal(world_model) * STAPLE_SHARES.get(kind, 100) // 100)


def meal_quality(world_model: object, price_copper: int) -> str:
    """A meal at the counter is plain, good at twice the world's meal, fine at four times (needs.md)."""
    meal = median_meal(world_model)
    return "fine" if price_copper >= 4 * meal else "good" if price_copper >= 2 * meal else "plain"

"""What the world's sellers offer, and whether an offer is lost for good (powers.md, 4; professions.md, 3.2). Pure."""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l


def offered(world_model: Mapping[str, Any]) -> Iterable[tuple[str, dict[str, Any], dict[str, Any]]]:
    """(the seller, the offer, what it adds) for everything the world's sellers sell."""
    for provider, offers in sorted(_d(world_model.get("offers")).items()):
        for offer in map(_d, _l(offers)):
            for added in map(_d, _l(_d(offer.get("effects")).get("items_added"))):
                yield str(provider), offer, added


def seller_gone(simulation: Mapping[str, Any], who: str) -> bool:
    """Whether a seller is dead and nobody keeps their stall."""
    from app.apps.rpg.foundation.state import access as _sections, kinship

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(who))
    return person.get("dead") is True and not _d(kinship.kept_stall(simulation, who)).get("runner")


def sold_out(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> bool:
    """Whether an offer has none left and never fills again."""
    from app.apps.rpg.rules.economy.trade import stock_left

    return stock_left(simulation, offer) == 0 and offer.get("restock_per_day") == 0


def lost(simulation: Mapping[str, Any], who: str, offer: Mapping[str, Any]) -> bool:
    return seller_gone(simulation, who) or sold_out(simulation, offer)


def refills(offer: Mapping[str, Any]) -> bool:
    """Whether an offer comes again and again: uncounted, or with a stock that grows back."""
    return offer.get("stock") is None or offer.get("staple") is True or offer.get("restock_per_day") != 0


__all__ = ["lost", "offered", "refills", "seller_gone", "sold_out"]

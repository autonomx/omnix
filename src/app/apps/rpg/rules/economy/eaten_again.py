"""A meal the hero has eaten already isn't bought again by a line that only eats it (improvements-after-vesper-9.md, 1).

"I eat the stew", typed again once it was eaten, bought a second one. The last food the hero ate is kept with their needs
(``survival.last_eaten``), so for an hour the same meal is asked about first. A line that speaks of buying, or of
another, buys it at once."""
from __future__ import annotations

import re
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.economy.wares import offers_of, asked_for, sellers_here

WITHIN_MINUTES = 60
_BUYS = re.compile(r"\b(?:buy|buys|buying|order|orders|ordering|pay|pays|paying|purchase|another|second|seconds|again|more|"
                   r"extra|next|fresh|new)\b", re.IGNORECASE)


def _bare(label: str) -> str:
    """A meal's label with no article before it, small-lettered unless it is written as a name ("Undertone Special")."""
    words = re.sub(r"^(?:a|an|the|some)\s+", "", label.strip(), flags=re.IGNORECASE)
    named = any(word[:1].isupper() for word in words.split()[1:])
    return words if named else words[:1].lower() + words[1:]


def eaten_already(simulation: Mapping[str, Any], target_id: str, seller_id: str, text: str) -> tuple[str, str]:
    """What is said instead of buying the meal ``target_id`` again, and its name for the card that does buy it; two
    empty strings when it may be bought: another food, longer ago, or a line that asks to buy."""
    last = _d(_d(_sections.survival_of(simulation)).get("last_eaten"))
    if not last or _BUYS.search(text) or routines.clock(simulation) - int(last.get("minute") or 0) > WITHIN_MINUTES:
        return "", ""
    for seller in sellers_here(simulation):
        if seller_id and _s(seller.get("provider_id")) != seller_id:
            continue
        for offer in offers_of(simulation, seller):
            label = _s(offer.get("label"))
            if (_s(offer.get("service_kind")) == "meal" and _s(offer.get("offer_id")) == target_id
                    and (target_id == _s(last.get("id")) or _bare(label).casefold() == _bare(_s(last.get("name"))).casefold())):
                named = _bare(label)
                return f"You have eaten the {named} already. Another costs {asked_for(simulation, seller, offer)}.", named
    return "", ""


__all__ = ["WITHIN_MINUTES", "eaten_already"]

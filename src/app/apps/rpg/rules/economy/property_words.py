"""What a line says of property and stakes, read from its words (docs/rpg/design/world-economy.md, section 19): a
question of what a place of one's own would cost, one of the hero's own trade, a deal plainly made, and a stake put into
a stall nobody by name keeps. Pure; the deals themselves are ``rules/economy/property.py``."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.currency import coin_words_pattern
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.economy.property import ACTIONS

_PLACES = r"(?:house|stall|workshop|premises|property|(?:shop|place|home|business) of (?:my|our) own)"
_ASKED = re.compile(rf"\b(?:how much|cost|price|buy|rent|for sale|afford)\b.*\b{_PLACES}s?\b|"
                    rf"\b{_PLACES}s?\b.*\b(?:cost|price|buy|rent|for sale|afford|go for)\b", re.IGNORECASE | re.DOTALL)


def asked_of(text: str) -> bool:
    """Whether a question is of what a place of the hero's own would cost ("How much is a workshop here?")."""
    return bool(text.rstrip(" \"\u201d").endswith("?") and _ASKED.search(text))


_OF_MINE = re.compile(r"\b(?:how|what|has|did|is|are)\b.*\b(?:my|our) (?:own )?(?:\w+ )?(?:stall|holdings|property|takings|stakes?)\b",
                      re.IGNORECASE | re.DOTALL)
_MY_ROOM = re.compile(r"\b(?:how|what|when|is|are|do|did)\b(?=.*\b(?:my|our) (?:own |rented )?(?:room|house)s?\b)"
                      r".*\b(?:rent(?:ed)?|paid|left|leave|kept|keep|stored?|runs? out)\b", re.IGNORECASE | re.DOTALL)
_DEAL = re.compile(r"^\W*(?:i|we)(?:['\u2019](?:ll|d like to)| will| want to| would like to)?\s+(?P<deal>buy|purchase|rent|sell)\s+"
                   r"(?:a|an|the|my|our|this)\s+(?:\w+\s+)?(?P<kind>house|stall|workshop)"
                   r"(?=\W*$|\s*[,.;]|\s+(?:here|on|in|at|of|by|for)\b)", re.IGNORECASE)


def asked_of_mine(text: str) -> bool:
    """Whether a question is of the hero's own trade or places ("How is my stall doing?", "How long is my room rented
    for, and what is stored there?")."""
    return bool(text.rstrip(" \"\u201d").endswith("?") and (_OF_MINE.search(text) or _MY_ROOM.search(text)))


def deal_said(text: str) -> str:
    """The deal a line plainly makes for a place, of ``ACTIONS`` ("I buy a house here": ``buy_house``); "" for any
    other line, or a deal there is none of (a stall is never rented)."""
    found = _DEAL.search(text) if not text.rstrip().endswith("?") else None
    if found is None:
        return ""
    deal = found["deal"].lower().replace("purchase", "buy")
    said = f"{deal}_{found['kind'].lower()}"
    return said if said in ACTIONS else ""


_STAKES = re.compile(r"\b(?:stakes?|invest(?:ing|ment)?|shares? (?:in|of)|(?:put|sink)\b.+\binto)\b", re.IGNORECASE | re.DOTALL)
_CASHES = re.compile(r"\b(?:cash|sell|withdraw|pull|draw|take)\b.*\b(?:out|in|my (?:stake|share)|back)\b", re.IGNORECASE | re.DOTALL)


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def stake_said(simulation: Mapping[str, Any], text: str) -> tuple[str, str, str]:
    """The stake a line puts into a stall here that nobody by name keeps ("I put 100 credits into the Tool stall's
    trade"), or cashes: (the deal, the seller, the coin as said). Nothing else of the scene goes by a stall's name, so a
    reading had no one to aim at. Three empty strings for any other line."""
    if text.rstrip(" \"\u201d").endswith("?") or not _STAKES.search(text) or not market_trade.active(simulation):
        return "", "", ""
    said = f" {_plain(text)} "
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    here = [(provider_id, _plain(_s(_d(row).get("provider_name"))))
            for provider_id, row in sorted(_d(_d(_sections.world_model_of(simulation)).get("providers")).items())
            if not _s(_d(row).get("npc_id")) and _s(_d(row).get("location_id")) == location]
    seller = next((provider_id for provider_id, name in here if name and f" {name} " in said), "")
    if not seller:
        return "", "", ""
    coin = re.search(rf"[\w,-]+\s+(?:{coin_words_pattern(_d(_sections.world_model_of(simulation)))})s?\b", text, re.IGNORECASE)
    if not coin and not re.search(r"stake|invest|share", text, re.IGNORECASE):  # goods put into a stall
        return "", "", ""
    cashes = not coin and _CASHES.search(text)
    return "cash_stake" if cashes else "stake", seller, coin[0][:60] if coin else ""


__all__ = ["asked_of", "asked_of_mine", "deal_said", "stake_said"]

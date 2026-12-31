"""The rewards whose own words leave no doubt what they are (docs/rpg/design/after-hollowmere-plan.md, 5): a sum of the
world's money ("5 silver from the watch"), experience ("60 xp"), a thing the world has by its name ("a Quarry Shard").
Code says those; a model, or the world's author, says the rest (``reward_drafting``). Pure.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.rules import currency

from .lore_sections import lore_rows

_ALSO = re.compile(r"\b(?:and|or|if|plus|with)\b|[,;:&]", re.IGNORECASE)  # the line says more than the one thing
_FROM = re.compile(r"\s*(?:(?:from|for|paid|by|as|in)\b.*)?[.!]?\s*", re.IGNORECASE)
_XP = re.compile(r"(\d{1,5})\s*(?:xp|experience(?:\s+points)?)[.!]?", re.IGNORECASE)
_ARTICLE = re.compile(r"^(?:an?|the|one)\s+", re.IGNORECASE)


def _name(text: Any) -> str:
    return _ARTICLE.sub("", " ".join(clean_text(text).split())).casefold().rstrip(".!")


def item_names(canon: Mapping[str, Any]) -> dict[str, str]:
    """The world's things by name and by id; a name that two of them have says neither."""
    found: dict[str, str] = {}
    for row in lore_rows(canon, "items"):
        item = clean_text(row.get("id"))
        if name := _name(row.get("name")):
            found[name] = "" if name in found else item
        found[item.casefold()] = item
    return {name: item for name, item in found.items() if name and item}


def plain_promise(canon: Mapping[str, Any], line: str, items: Mapping[str, str]) -> dict[str, Any] | None:
    """What this line is, where its words say it and nothing else; None where somebody has to."""
    line = clean_text(line)
    runs = currency.runs_in(currency.units(canon), line)
    if len(runs) == 1 and runs[0][0] == 0 and _FROM.fullmatch(line[runs[0][1]:]) and not _ALSO.search(line[runs[0][1]:]):
        return {"line": line, "kind": "coin", "copper": runs[0][2]} if runs[0][2] else None
    if found := _XP.fullmatch(line):
        return {"line": line, "kind": "experience", "xp": int(found.group(1))} if int(found.group(1)) else None
    item = items.get(line.casefold()) or items.get(_name(line))
    return {"line": line, "kind": "item", "item": item} if item else None


def plain_promises(canon: Mapping[str, Any], lines: Iterable[Any]) -> list[dict[str, Any]]:
    """What code can say of a quest's reward lines."""
    items = item_names(canon)
    return [promise for line in dict.fromkeys(map(clean_text, lines))
            if 0 < len(line) <= 200 and (promise := plain_promise(canon, line, items)) is not None]


__all__ = ["item_names", "plain_promise", "plain_promises"]

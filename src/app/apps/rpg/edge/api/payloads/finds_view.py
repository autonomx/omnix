"""What can be read here, and what the hero has read (docs/rpg/design/finds-and-old-stories.md, section 9), as the play
screen gets it. Everything in it comes from ``rules/finds.py``, which gives no word before its moment."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.edge.api.payloads.trades_view import turn_card
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules import finds

_ARTICLE = re.compile(r"^(?:the|an?)\s+", re.IGNORECASE)


def read_card(target: str, name: str, turn: int) -> dict[str, Any]:
    """The turn a **Read** button plays: a close look at the thing, by its id."""
    return {"command": f"I read the {_ARTICLE.sub('', name)}.", "card": turn_card(turn, target, family="look")}


def _tell(simulation: Mapping[str, Any], npc_id: str, name: str, turn: int) -> list[dict[str, Any]]:
    """What the hero can tell a person here of an old story, for their menu: each story's name, and the turn the
    button plays: a line of talk with its topic (section 5.1)."""
    return [{"name": row["name"], "command": f"I tell {name} what became of it: {row['name']}.",
             "card": {**turn_card(turn, npc_id, family="talk"), "slots": {"topics": [row["topic"]]}}}
            for row in finds.to_tell(simulation, npc_id)]


def with_finds(session: Mapping[str, Any], simulation: Mapping[str, Any], view: dict[str, Any]) -> dict[str, Any]:
    """The player's view with the papers the hero read, and under ``here`` what there is to read where they stand and
    what the people there can be told."""
    papers, turn = finds.papers(simulation), _sections.turn_count_of(session)
    if papers:
        view["papers"] = papers
    if stories := finds.old_stories(simulation):
        view["old_stories"] = stories
    here = view.get("here")
    if isinstance(here, Mapping):
        readable = [{"id": row["id"], "name": row["name"], **({"read": True} if row["read"] else {}),
                     **read_card(row["id"], row["name"], turn)} for row in finds.to_read_here(simulation)]
        if readable:
            here = {**here, "readable": readable}
        if any(finds.to_tell(simulation, row["id"]) for row in here.get("talk_to") or ()):
            here = {**here, "talk_to": [{**row, **({"tell": told} if (told := _tell(
                simulation, row["id"], row["name"], turn)) else {})} for row in here["talk_to"]]}
        view["here"] = here
    return view


__all__ = ["read_card", "with_finds"]

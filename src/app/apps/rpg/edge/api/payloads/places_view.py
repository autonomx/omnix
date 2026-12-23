"""The world's buildings as the player's screen shows them (building-and-places.md, section 14): one function a row.
None of them says who set a fire, what a treasury holds or what a council keeps in its book."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def place_state(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The condition of the place the hero is in, for the scene's heading: its mark, its line and since when, with the
    open work there and how far it is in words; {} for a sound one nobody is at work on."""
    from app.apps.rpg.rules.places.condition import MARKS
    from app.apps.rpg.rules.places.telling import telling

    told = telling(simulation)
    held, work = told.get("condition") or {}, told.get("work") or {}
    return {**({"condition": held["is"], "label": MARKS[held["is"]], "line": held["looks"], "since": held["since"],
                **({"why": held["why"]} if held.get("why") else {})} if held else {}),
            **({"work": {key: work[key] for key in ("what", "far", "waits", "pays") if key in work}} if work else {})}


def works_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The work to be done where the hero is: who pays for it, what it still lacks, and the readings its buttons play."""
    from app.apps.rpg.rules.places.dealings import to_be_done

    return [{**row, "offers": [{"label": card.label, "command": card.command,
                                "card": {"family": "build", "target_id": card.target}} for card in row["offers"]]}
            for row in to_be_done(simulation)]


def with_places(simulation: Mapping[str, Any], view: dict[str, Any]) -> dict[str, Any]:
    """The player's view with the rows here that have something to say."""
    return {**view, **{key: said for key, row in _ROWS if (said := row(simulation))}}


_ROWS = (("place_state", place_state), ("works_here", works_here))


__all__ = ["place_state", "with_places", "works_here"]

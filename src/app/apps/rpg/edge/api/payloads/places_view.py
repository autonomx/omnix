"""The world's buildings as the player's screen shows them (building-and-places.md, section 14): one function a row.
None of them says who set a fire, what a treasury holds or what a council keeps in its book."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def place_state(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The condition of the place the hero is in, for the scene's heading: its mark, its line and since when; {} for a
    sound one."""
    from app.apps.rpg.rules.places.condition import MARKS
    from app.apps.rpg.rules.places.telling import telling

    held = telling(simulation).get("condition")
    if not held:
        return {}
    return {"condition": held["is"], "label": MARKS[held["is"]], "line": held["looks"], "since": held["since"],
            **({"why": held["why"]} if held.get("why") else {})}


def with_places(simulation: Mapping[str, Any], view: dict[str, Any]) -> dict[str, Any]:
    """The player's view with the rows here that have something to say."""
    return {**view, **{key: said for key, row in (("place_state", place_state),) if (said := row(simulation))}}


__all__ = ["place_state", "with_places"]

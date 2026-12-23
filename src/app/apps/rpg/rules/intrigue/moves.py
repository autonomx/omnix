"""The ``stealth`` mechanic's rule (stealth-and-intrigue.md, section 16): what the hero can do unseen or as somebody
else here, each choice carried out by the module that owns it."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.rules.intrigue import guise
from app.apps.rpg.rules.intrigue.guise import Done


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(id, words) of every stealthy choice now, for the scene the reading picks from."""
    return guise.choices(simulation)


def act(simulation: Mapping[str, Any], target_id: str, *, turn_key: str = "") -> Done:
    if target_id.startswith(guise.PREFIX):
        return guise.act(simulation, target_id, turn_key=turn_key)
    return Done(lines=["There is nothing like that to do here."], refused=True)


__all__ = ["act", "choices"]

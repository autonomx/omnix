"""Version 52 (docs/rpg/design/ambient-talk.md, section 14): the ``ambient_talk`` section, empty.

No conversation is made for the past, no fact is learned, no setting is written: "Talk around you" reads its
registry default, Off, so an upgraded campaign plays as before until the player turns it on (section 10).

Deterministic and idempotent: a document that has the section is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

EMPTY = {"open": {}, "heard": [], "recent": [], "said": {}, "passed": {}, "last": {}}


def upgrade_ambient_talk(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(_sections.ambient_talk_of(simulation), dict):
        simulation["ambient_talk"] = {key: type(value)() for key, value in EMPTY.items()}
    return document


__all__ = ["EMPTY", "upgrade_ambient_talk"]

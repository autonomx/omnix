"""Version 54 (docs/rpg/design/family.md, section 6): ``family.talked_round``, empty.

A spouse talked out of ending the marriage is recorded there (``{person: {"day", "why"}}``), so a request their
house's war made is not asked again the midnight after, while the same war goes on. No past talk is known: an upgraded
campaign starts with none, and a war's request already talked round may be asked once more.

Deterministic and idempotent: a family section that has the key is left alone; a document with no family section is
left alone (version 51's upgrade makes one).
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

KEY = "talked_round"


def upgrade_talked_round(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    family = _sections.family_of(simulation) if isinstance(simulation, dict) else None
    if isinstance(family, dict) and not isinstance(family.get(KEY), dict):
        family[KEY] = {}
    return document


__all__ = ["KEY", "upgrade_talked_round"]

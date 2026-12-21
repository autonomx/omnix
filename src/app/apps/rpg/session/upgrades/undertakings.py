"""Version 62 (docs/rpg/design/undertakings.md, section 14): the parts the world's own people's work and undertakings
are kept in, empty.

``jobs`` holds only work taken since the world was written, so an older campaign has none: everyone's work is still
what their day says (``rules/occupation.py``), guessed where their world marked nothing. A campaign keeps the world
revision it began with, so a world launched before its days were marked plays on with the guess.

``undertakings`` starts empty: no trouble, nobody up to anything, and no settlement active yet. The one the hero is in
wakes on the next turn (``rules/undertakings/day.py``), others when the hero comes to them; no past is made up.

Version 63 (section 7): the law section's ``others``, where other people's acts are kept apart from the hero's, empty;
a campaign with no law section yet gains it with the rest of the section when its law is first written.

Version 64 (section 8): ``undertakings.known``, what the hero knows of them, empty; a section not yet written gains it
with its other parts when it first is.

Deterministic and idempotent: a simulation that has the parts is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import access as _sections

JOBS = "jobs"
UNDERTAKINGS = "undertakings"


def upgrade_undertakings(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        for part in (JOBS, UNDERTAKINGS):
            if not isinstance(simulation.get(part), dict):
                simulation[part] = {}
    return document


def upgrade_others(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import others_book

    simulation = _sections.simulation_state_of(document)
    law = _sections.law_of(simulation) if isinstance(simulation, dict) else None
    if isinstance(law, dict) and not isinstance(law.get(others_book.OTHERS), dict):
        law[others_book.OTHERS] = {others_book.ACTS: {}, others_book.PAST: {}}
    return document


def upgrade_known(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import undertakings_book

    simulation = _sections.simulation_state_of(document)
    part = simulation.get(UNDERTAKINGS) if isinstance(simulation, dict) else None
    if isinstance(part, dict) and part and not isinstance(part.get(undertakings_book.KNOWN), dict):
        part[undertakings_book.KNOWN] = {}
    return document


__all__ = ["JOBS", "UNDERTAKINGS", "upgrade_known", "upgrade_others", "upgrade_undertakings"]

"""A trial fold: changes a rule has decided, applied to a copy of the campaign so its next decision reads the world as
the last one left it. Nothing is saved, and the campaign passed in is never touched. Pure.

A rule that makes many changes in one pass (the day's meetings, the day's settles) decides each on the trial, not on
the snapshot it began with: two decisions made from one snapshot can each find the last free row and both claim it,
or both settle one trouble, and the reducer refuses the second.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections


class Trial:
    """The campaign with the pass's changes so far applied. The first fold copies it; later ones apply in place on
    that copy."""

    def __init__(self, simulation: Mapping[str, Any]) -> None:
        self.now: Mapping[str, Any] = simulation
        self._owned = False

    def fold(self, changes: list[Any]) -> Mapping[str, Any]:
        from app.apps.rpg.foundation.state.reducer import reduce

        if changes:
            document, _ = reduce({"simulation_state": self.now}, list(changes), owned=self._owned)
            self.now, self._owned = _d(_sections.simulation_state_of(document)), True
        return self.now


__all__ = ["Trial"]

"""What happens without an act (belief-and-culture.md, section 6): a consequence rule run between people's memory's
``witnessed`` and ``party_deeds``, reading the turn's whole changes; and the fast's reading survival consults.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s

from . import state as S

MINUTES_PER_DAY = 1440


def fast_day(simulation: Mapping[str, Any]) -> int | None:
    """The day a fast set as a penance is kept (from the midnight after its setting to the one after), else None."""
    penance = S.penance(simulation)
    day = penance.get("fast_day")
    return day if _s(penance.get("kind")) == "fast" and isinstance(day, int) and not isinstance(day, bool) else None


def fasting(simulation: Mapping[str, Any], now: int) -> bool:
    """Whether the minute ``now`` falls inside the fast's day: survival skips the hero's hunger there (section 6.2)."""
    day = fast_day(simulation)
    return day is not None and now // MINUTES_PER_DAY == day


__all__ = ["fast_day", "fasting"]

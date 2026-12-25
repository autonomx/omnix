"""Which looks something still refers to, so a look is only forgotten when nothing does (stealth-and-intrigue.md,
section 16): somebody's belief, an open case or its act, word that goes round, a quest not done, news to kin that can
still turn out to be the hero's. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S

DONE = frozenset({"completed", "failed", "abandoned", "withdrawn", "expired", "declined"})


def look_of(row: Mapping[str, Any]) -> str:
    """The look a stored mark names (``guise: {look, name}``), or ""."""
    return _s(_d(_d(row).get("guise")).get("look"))


def looks_named(simulation: Mapping[str, Any]) -> set[str]:
    """Every look that something kept still names."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.foundation.state.word_book import words

    law = L.state(simulation)
    found = {_s(_d(row).get("look")) for row in _d(S.part_of(simulation).get("taken")).values()}
    found |= {look_of(row) for row in _d(law.get("acts")).values()}
    found |= {look_of(row) for cases in _d(law.get("cases")).values() for row in _d(cases).values()}
    found |= {look_of(row) for row in words(simulation).values()}
    found |= {_s(_d(_d(row).get("look")).get("look")) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
              if _s(_d(row).get("status")) not in DONE}
    news = _d(_sections.family_of(simulation)).get("news")
    found |= {look_of(row) for row in (_d(news).values() if isinstance(news, dict) else _l(news))}
    return found - {"", B.FACE, B.HERO}


__all__ = ["looks_named", "look_of"]

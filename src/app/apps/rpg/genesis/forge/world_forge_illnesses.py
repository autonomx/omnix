"""World Forge's illnesses (disease-and-medicine.md, section 13): the ``cultures`` stage, which writes ordinary life,
may name the world's own illnesses on a culture, each one of the game's kinds, and publication gathers them into the
world's ``illnesses`` block.

The block is a proposal. ``illness_contract`` is what the stage is told it may write: words only, on kinds the kits
know. ``forged_illnesses`` keeps what the kits' own check passes (``rules/health/kits.checked``); where two cultures
name the same kind, the first by id does. A world that names none plays the kits' plain words.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

_SPREADS = {"air": "passes from breath to breath", "water": "comes with bad water", "contact": "passes by touch",
            "bite": "a beast's bite gives it", "wound": "an undressed wound turns into it"}


def illness_contract() -> dict[str, Any]:
    """What the ordinary-life architect may write on a culture: what its people call the sicknesses they know."""
    from app.apps.rpg.rules.illness_kits import KITS, WORD_MOST

    return {
        "field": "illnesses",
        "rules": ("Name the illnesses this people knows, in the world's own words: never a real-world disease, and no "
                  "treatment, cure or figure. Each kind once across the whole world; leave out a kind with no name."),
        "shape": {"<kind>": {"name": "with its article, as people say it (\"a grey fever\")",
                             "symptoms": "what anyone can see, to follow \"they are\" (\"feverish and weak\")",
                             "description": f"one sentence, at most {WORD_MOST} characters"}},
        "kinds": {kind: f"{_SPREADS[kit.spread]}; {kit.symptoms}" for kind, kit in KITS.items()},
    }


def forged_illnesses(canon: Mapping[str, Any]) -> dict[str, Any]:
    """The canon with the ``illnesses`` block its cultures named, kept to what the kits hold; a canon that names none
    is returned as it was."""
    from app.apps.rpg.rules.illness_kits import KITS, checked

    entities = canon.get("entities")
    rows = [_d(row) for row in (entities.values() if isinstance(entities, Mapping) else entities or ())]
    named: dict[str, Any] = {}
    for row in sorted((row for row in rows if _d(row.get("illnesses"))), key=lambda row: _s(row.get("id"))):
        kept, _unfit = checked(_d(row["illnesses"]))
        for kind, words in kept.items():
            if words.get("name"):
                named.setdefault(kind, words)
    written, _unfit = checked(canon.get("illnesses"))  # what the canon already says stands
    block = {kind: {**named.get(kind, {}), **written.get(kind, {})} for kind in KITS if kind in named or kind in written}
    return {**canon, "illnesses": block} if named else dict(canon)


__all__ = ["forged_illnesses", "illness_contract"]

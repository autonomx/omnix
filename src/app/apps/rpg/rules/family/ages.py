"""Ages where none were given (section 4): a person's own words read against a narrow closed list, and a birth day
from an age in years with a seeded birthday.

Population packages are the world's and shared by its campaigns, so a package made before family folds with no ages,
as an old save's people have none. Wherever such a person comes into play (the upgrade for those already folded,
each fold of a package without ages for the rest) their role and occupation are read against words that name only
the young. Words an adult can bear (apprentice, servant, stable hand, squire, runner, novice) are never on it, and a
person the list doesn't name stays ``adult``. A companion or a hireling is rebanded only by the ``child`` words.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K

CHILD_WORDS = ("child", "boy", "girl", "infant", "baby", "toddler", "orphan", "foundling", "urchin")
OFFSPRING_WORDS = ("son", "daughter")  # only with a ``home`` workplace: "the miller's son"
YOUTH_WORDS = ("youth", "lad", "lass", "page")
NEVER = ("apprentice", "servant", "stable hand", "squire", "runner", "novice")  # an adult may bear these
HOME = "home"
_WORD = re.compile(r"[a-z]+")


def _custom_words(simulation: Mapping[str, Any], band: str) -> tuple[str, ...]:
    named = _d(K.customs(simulation).get("young_words")).get(band)
    return tuple(_s(word).casefold() for word in _l(named) if _s(word))


def band_by_words(simulation: Mapping[str, Any], words: str, *, workplace: str = "",
                  member: bool = False) -> tuple[str, str]:
    """(band, stage) a person's own words give them: (``child``, ``young_child``), (``youth``, ``adolescent``), or
    ("", "") when the list names nothing. ``member``: a companion or hireling, rebanded only by the child words."""
    found = set(_WORD.findall(_s(words).casefold()))
    child = (*CHILD_WORDS, *_custom_words(simulation, "child"))
    if found & set(child) or (workplace == HOME and found & set(OFFSPRING_WORDS)):
        return "child", "young_child"
    if not member and found & {*YOUTH_WORDS, *_custom_words(simulation, "youth")}:
        return "youth", "adolescent"
    return "", ""


def person_words(row: Mapping[str, Any]) -> str:
    """The words a person's row names them by: their role and occupation."""
    return " ".join(_s(row.get(key)) for key in ("role", "job", "occupation"))


def born_from_age(simulation: Mapping[str, Any], person: str, years: int) -> dict[str, Any]:
    """An approximate birth record for someone ``years`` old today, on a seeded birthday (``family:birthday``)."""
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    span = K.year_days(simulation)
    offset = rng_for(seed, 0, "family:birthday", stable_sub_index(person)).randrange(span)
    return {"day": K.today(simulation) - max(0, int(years)) * span - offset, "exact": False}

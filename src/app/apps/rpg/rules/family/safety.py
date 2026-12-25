"""Children's safety where the owners filter first (section 4, Q-387): a proposal that makes a minor a victim is
refused at its fold, by ids, and the narrator's claimed harm to a minor is refused by subject (Q-14). The reducer's
refusal of a change with ``harms`` (``foundation/state/change_base.py``) stands behind both, and ``direction.protected()`` holds every
minor for the readers that leave protected people alone."""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K

# Where a proposal names the person it acts against, nested anywhere in its payload: a quest step's ``defeat`` or
# ``deliver_person``, a victim, a captive, a mark, a foe. ``target`` and ``subject`` count only in the kinds whose
# target is the one the proposal harms (a complication, an encounter, a wayside card, a force's move).
VICTIM_KEYS = frozenset({"defeat", "deliver_person", "victim", "victim_id", "victims", "captive", "captives", "kill",
                         "attack", "mark", "foe", "foes", "enemy_id", "hunt", "bounty_on"})
_TARGETING = frozenset({"gm_complication", "gm_encounter", "gm_wayside", "gm_arc_move"})
TARGET_KEYS = frozenset({"target", "target_id", "targets", "subject", "subject_id", "npc_id"})


def _named(value: Any, keys: frozenset[str], *, under: bool = False) -> Iterable[str]:
    if isinstance(value, Mapping):
        for key, item in value.items():
            yield from _named(item, keys, under=under or _s(key) in keys)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _named(item, keys, under=under)
    elif under and isinstance(value, str):
        yield value


def victims_named(kind: str, payload: Mapping[str, Any]) -> set[str]:
    """The ids a proposal of ``kind`` names as those it acts against."""
    keys = VICTIM_KEYS | (TARGET_KEYS if kind in _TARGETING else frozenset())
    return set(_named(payload, keys))


def refused_proposal(simulation: Mapping[str, Any], kind: str, payload: Mapping[str, Any]) -> str:
    """Why a proposal may not fold (a minor made a victim), or ``""``."""
    young = sorted(person for person in victims_named(kind, payload) if K.is_minor(simulation, person))
    return f"a child is never made a victim: {', '.join(young)}" if young else ""


# The words of harm a narrator may not claim of a minor, matched in a sentence that names one.
_HARM = re.compile(r"\b(?:kill(?:s|ed)?|slay(?:s)?|slain|slew|murder(?:s|ed)?|stab(?:s|bed)?|strik(?:e|es)|struck|"
                   r"wound(?:s|ed)?|hurt(?:s)?|beat(?:s|en)?|bleed(?:s|ing)?|bled|dies|died|dead|corpse|"
                   r"hit(?:s)?|cut(?:s)?|slash(?:es|ed)?|cuts? down|strangl(?:e|es|ed)|captur(?:e|es|ed)|"
                   r"seiz(?:e|es|ed)|robb(?:ed|ing)|rob(?:s)?)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def minor_names(simulation: Mapping[str, Any]) -> list[str]:
    """The names of the campaign's minors, for the narrator's check (longest first)."""
    people = K.people(simulation)
    names = {_s(_d(people.get(person)).get("name")) for person in K.minors(simulation)}
    return sorted((name for name in names if len(name) >= 3), key=lambda name: (-len(name), name))


def harm_claimed(text: str, names: Iterable[str]) -> list[str]:
    """The minors a text claims harm to: a sentence that names one and says a word of harm."""
    found: list[str] = []
    for sentence in _SENTENCE.split(text):
        if not _HARM.search(sentence):
            continue
        for name in names:
            if name and re.search(rf"\b{re.escape(name)}\b", sentence) and name not in found:
                found.append(name)
    return found

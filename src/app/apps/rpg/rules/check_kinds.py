"""The kinds of checks a hero can be asked for, named once: the rules on checks, the ability trees and a world's own
tables all read this list.
"""
from __future__ import annotations

from typing import Final

CHECK_KINDS: Final = (
    "persuade", "intimidate", "deceive", "haggle", "sneak", "climb", "pick_lock", "recall_lore", "search", "notice",
    "steal", "medicine", "handle",
)
# A check kind a world's skills may not list, and the kind whose skill covers it (crime-and-law.md, 7, Q-257: stealing
# is under the stealth skill; handling beasts under the one that notices, living-nature.md, 5.2).
CHECK_COVERED_BY: Final = {"steal": "sneak", "handle": "notice"}

__all__ = ["CHECK_COVERED_BY", "CHECK_KINDS"]

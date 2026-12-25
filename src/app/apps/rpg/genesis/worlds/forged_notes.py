"""What World Forge left out of a world it wrote, told to the author without refusing a release
(docs/rpg/design/world-forge.md). Pure; the editor has the words of each:

- ``play_section_choice_dropped:<entity>:<why>``: something the model said of how an entity plays;
- ``play_section_drafted:<section>``: a section the publication drafted from the lore, which the author has not saved;
- ``play_section_draft_left_out:<section>``: one it could not be published with.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.genesis.forge.world_forge_play_choices import CHOICES_DROPPED

from .forged_play_sections import DRAFTED, DRAFTED_LEFT_OUT


def choice_notes(revision: Any) -> list[str]:
    """What the model said of how a person, a place, a thing or a quest plays and the world couldn't hold."""
    rows = [_s(row) for row in _l(_d(getattr(revision, "provenance", None)).get(CHOICES_DROPPED))]
    return [f"play_section_choice_dropped:{row}" for row in rows if row]


def drafted_notes(revision: Any) -> list[str]:
    """Which of its play sections the publication drafted itself, and which it had to leave out."""
    provenance = _d(getattr(revision, "provenance", None))
    return [f"{code}:{section}" for code, key in (("play_section_drafted", DRAFTED),
                                                  ("play_section_draft_left_out", DRAFTED_LEFT_OUT))
            for section in map(_s, _l(provenance.get(key))) if section]


__all__ = ["choice_notes", "drafted_notes"]

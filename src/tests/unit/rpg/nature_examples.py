"""An example of each change of the land and its creatures (living-nature.md, section 6), for ``change_examples.py``."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c


def nature_examples(doc: dict) -> list:
    return [
        (c.NatureSignTold(region_id="region:x", day=3), doc),
    ]

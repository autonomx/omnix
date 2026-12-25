"""The old stories World Forge gave a world, and how they come into a publication
(docs/rpg/design/finds-and-old-stories.md, section 10). Pure.

They are written once, at the end of World Forge (``old_story_authoring``), and kept with the world, in its metadata's
``forged_old_stories``. Each publication writes them in after the author's play sections, for as long as the author has
no old stories of their own there: from their first save on, the page's are the world's, and theirs to change or take
out. One that doesn't fit the world any more is left out; it never stops a publication.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l

FORGED_KEY = "forged_old_stories"  # world metadata: {"left", "stories", "refused", "route"}


def forged_stories(world: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """What was forged for a world, each ``{"story", "texts", "place_finds"}``."""
    return [_d(row) for row in _l(_d(_d(_d(world).get("metadata")).get(FORGED_KEY)).get("stories"))
            if clean_text(_d(_d(row).get("story")).get("id"))]


def with_forged(canon: Mapping[str, Any], forged: Mapping[str, Any]) -> dict[str, Any]:
    """The world with a forged story in it: the story, its texts, and what lies in the places for it."""
    finds = {clean_text(_d(row).get("id")): _d(row) for row in _l(canon.get("place_finds"))}
    for row in map(_d, _l(forged.get("place_finds"))):
        held = finds.get(clean_text(row.get("id")), {})
        finds[clean_text(row.get("id"))] = {**held, **row, **{
            key: [*_l(held.get(key)), *_l(row.get(key))] for key in ("spots", "inscriptions")}}
    return {**canon, "texts": {**_d(canon.get("texts")), **_d(forged.get("texts"))},
            "old_stories": [*_l(canon.get("old_stories")), dict(forged["story"])], "place_finds": list(finds.values())}


def with_forged_stories(canon: Mapping[str, Any], stories: Sequence[Mapping[str, Any]],
                        refused: Callable[[Mapping[str, Any]], Any]) -> Mapping[str, Any]:
    """The canon with each story that it hasn't already and that still fits. ``refused``: what is wrong with a canon."""
    held = {clean_text(_d(row).get("id")) for row in _l(canon.get("old_stories"))}
    for forged in stories:
        if clean_text(_d(forged.get("story")).get("id")) not in held:
            with_it = with_forged(canon, forged)
            if not refused(with_it):
                canon = with_it
    return canon


__all__ = ["FORGED_KEY", "forged_stories", "with_forged", "with_forged_stories"]

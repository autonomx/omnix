"""What World Forge said the rewards of a world's quests are, and how it comes into a publication
(docs/rpg/design/after-hollowmere-plan.md, 5). Pure.

It is written once, at the end of World Forge (``reward_authoring``), and kept with the world, in its metadata's
``forged_rewards``. Each publication writes it in after the author's play sections, for as long as the author has saved
no quests there: from their first save on, the page's are the world's. A quest whose rewards have kinds already keeps
them, and what doesn't fit the world any more is left out; it never stops a publication.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l, safe_str as _s

from .lore_sections import lore_rows

FORGED_KEY = "forged_rewards"  # world metadata: {"left", "quests", "refused", "route"}


def forged_rewards(world: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """What was drafted for a world, each ``{"quest_id", "promises", "sets", "fact_effects"}``."""
    return [_d(row) for row in _l(_d(_d(_d(world).get("metadata")).get(FORGED_KEY)).get("quests"))
            if clean_text(_d(row).get("quest_id")) and _l(_d(row).get("promises"))]


def with_rewards(canon: Mapping[str, Any], drafted: Mapping[str, Any]) -> dict[str, Any]:
    """The world with a quest's drafted rewards in it: what each is, the facts they leave, and what answers to those."""
    quest_id = clean_text(drafted.get("quest_id"))
    rows = [{**row, **{key: [*_l(row.get(key)), *added] for key in ("promises", "sets") if (added := _l(drafted.get(key)))}}
            if clean_text(row.get("id")) == quest_id else row for row in lore_rows(canon, "quests")]
    effects = [*_l(canon.get("fact_effects")), *_l(drafted.get("fact_effects"))]
    return {**canon, "quests": rows, **({"fact_effects": effects} if effects else {})}


def with_their_effects(canon: Mapping[str, Any], drafted: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The canon with what answers to a drafted reward its quest already holds, where that was written over: an author's
    draft from before quests were a section leaves the quests as published and says the whole of the world's effects."""
    held = {clean_text(row.get("id")): [_s(_d(promise).get("line")) for promise in _l(row.get("promises"))]
            for row in lore_rows(canon, "quests")}
    effects = _l(canon.get("fact_effects"))
    for row in drafted:
        lines = [_s(_d(promise).get("line")) for promise in _l(row.get("promises"))]
        if set(lines) <= set(held.get(clean_text(row.get("quest_id")), ())):
            effects = [*effects, *(effect for effect in _l(row.get("fact_effects")) if effect not in effects)]
    return {**canon, **({"fact_effects": effects} if effects else {})}


def with_forged_rewards(canon: Mapping[str, Any], drafted: Sequence[Mapping[str, Any]],
                        refused: Callable[[Mapping[str, Any]], Any]) -> Mapping[str, Any]:
    """The canon with what each quest's rewards are, where nobody has said it and it still fits. ``refused``: what is
    wrong with a canon."""
    unsaid = {clean_text(row.get("id")) for row in lore_rows(canon, "quests") if not row.get("promises")}
    for row in drafted:
        if clean_text(row.get("quest_id")) in unsaid:
            with_it = with_rewards(canon, row)
            if not refused(with_it):
                canon = with_it
    return canon


__all__ = ["FORGED_KEY", "forged_rewards", "with_forged_rewards", "with_rewards", "with_their_effects"]

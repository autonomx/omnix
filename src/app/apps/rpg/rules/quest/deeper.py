"""When a deep quest's next layer may be written in play (docs/rpg/design/deep-quests.md, sections 5 and 7).

A layer is written only for a story quest, or an authored one its author marked ``open``, only under its deepest layer,
and only in a campaign whose settings allow it: *Deeper questions written in play* is off until the owner turns it on
(Q-843), and the author's switch for quests written in play (Q-21) stops these too. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.quest_layers import MOST_LAYERS, layers_of, writing_under

DAYS_TRIED = 3  # days the writing failed on: after them a loose end leads nowhere
DRAFTS_DROPPED = 6  # and as many drafts the world moved on from


def kept_short(simulation: Mapping[str, Any]) -> bool:
    """The player's *keep them short*: a quest's first question only, and no loose ends."""
    from app.apps.rpg.rules.settings import story_depth

    return story_depth(simulation) == "short"


def written_here(simulation: Mapping[str, Any]) -> bool:
    """Whether this campaign has deeper layers written in play at all."""
    from app.apps.rpg.rules.quest.story import generation_on
    from app.apps.rpg.rules.settings import written_layers

    return written_layers(simulation) and generation_on(simulation)


def grows_by_writing(quest: Mapping[str, Any]) -> bool:
    return quest.get("story") is True or quest.get("open") is True


def exhausted(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    """Whether what lies under this layer was tried often enough: it isn't tried again."""
    kept = writing_under(quest, _s(layer.get("id")))
    return len(_l(kept.get("days"))) >= DAYS_TRIED or int(kept.get("n") or 0) >= DRAFTS_DROPPED


def may_write(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    """Whether a layer can still be written under this one."""
    layers = layers_of(quest)
    return (not quest.get("bottom") and grows_by_writing(quest) and 0 < len(layers) < MOST_LAYERS
            and _s(layers[-1].get("id")) == _s(layer.get("id")) and not exhausted(quest, layer)
            and written_here(simulation))


__all__ = ["DAYS_TRIED", "DRAFTS_DROPPED", "exhausted", "grows_by_writing", "kept_short", "may_write", "written_here"]

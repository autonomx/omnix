"""Which campaign rows a quick start left without opening them (docs/rpg/design/opening-screen.md, 2.3).

A launch saves its campaign before the transaction that binds it to its world, so one that was cut off leaves a row
without a binding. A quick start's campaign is known by its id's first letters; without a binding it was never opened:
no list shows it, a repeat of the request passes over it, and the daily sweep takes it.
"""
from __future__ import annotations

QUICK_START_PREFIX = "rpg_quick_"


def never_opened(row: str = "omnix_rpg_campaigns") -> str:
    """The SQL condition for ``row``, the campaign table's name or alias in the statement."""
    return (f"(starts_with({row}.id, '{QUICK_START_PREFIX}') AND NOT EXISTS (SELECT 1 "
            "FROM omnix_rpg_campaign_world_bindings AS opened "
            f"WHERE opened.workspace_id = {row}.workspace_id AND opened.campaign_id = {row}.id))")


__all__ = ["QUICK_START_PREFIX", "never_opened"]

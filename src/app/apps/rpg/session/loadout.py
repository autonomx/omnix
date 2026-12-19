"""The play screen's loadout request (``POST /api/rpg/sessions/{id}/loadout-action``).

Each action is a turn through the turn pipeline (RQ-2.4): a pack action is the item rule's (use, equip, take off,
drop), an ability used is the ability rule's (in a fight or not), the hero's growth is points spent or a service of
someone here (ability-trees.md), and a hotbar slot is set or cleared by the ability rule. The route maps them (``rpg_session_routes._loadout_turn``).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

LoadoutActionKind = Literal[
    "use",
    "equip",
    "unequip",
    "drop",
    "use_ability",
    "let_go",
    "hotbar",
    "unlock_ability",
    "grow",
    "assign_hotbar",
    "remove_hotbar",
    "hand",
    "take_back",
]


class RpgLoadoutActionRequest(BaseModel):
    action: LoadoutActionKind
    item_name: str | None = None
    ability_id: str | None = None
    ability_name: str | None = None
    hotbar_slot: str | int | None = None
    target: str | None = None  # an ability's target, or the member a thing is handed to or taken back from
    # The growth tree's choice (ability-trees.md): "skill:<id>", "ability:<id>", "attribute:<name>",
    # "install:<augment>", "remove:<augment>" or "respec".
    choice: str | None = None


__all__ = ["LoadoutActionKind", "RpgLoadoutActionRequest"]

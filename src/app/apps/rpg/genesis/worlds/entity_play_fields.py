"""How an entity plays, as the world editor writes it on the entity itself (docs/rpg/design/stealth-and-intrigue.md, section
17). Pure.

A save lays the form over the stored entity, so a field the form leaves out keeps its old value. The form sends ``null``
for a play field that was cleared, and ``replaced`` takes that field out. A ``null`` in any other field is a value like
any other, kept as it is written.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

# What the form writes (web/src/features/rpg/RpgEntityPlayFields.tsx, PLAY_FIELDS), and those only the JSON writes today.
PLAY_FIELDS = (
    "equipment", "points", "covers", "passes_for", "disguise_kit", "callers", "wards", "location_id", "aliases", "group_id",
    "recruitable", "personal_story", "pronouns", "age_band", "kin", "profile", "captive", "wanted_by", "power_user", "harm", "teaches_powers",
    "teaches_patterns", "moves", "food_of", "reads", "clue", "inscriptions", "spots", "left_by", "hidden", "difficulty",
    "roads", "owner_id", "access",
)


def replaced(before: Mapping[str, Any], replacement: Mapping[str, Any]) -> dict[str, Any]:
    """``before`` with ``replacement`` over it: every field whole, and a cleared play field gone."""
    after = {**before, **replacement}
    return {key: value for key, value in after.items() if value is not None or key not in PLAY_FIELDS}


__all__ = ["PLAY_FIELDS", "replaced"]

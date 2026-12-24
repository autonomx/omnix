"""What a world may say of its living nature (living-nature.md, 9): the faults an author has to mend before publishing,
and whether a bundle uses any of it, so that an older Omnix refuses it rather than drop what it can't read. Pure.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER

from .intrigue_checks import rows_of_data
from .lore_sections import _KINDS, _of_kind
from .world_play_sections import WorldPlaySections, _mapping, _rows


def nature_findings(sections: WorldPlaySections, *, creature_ids: set[str], region_ids: set[str]) -> list[str]:
    """Where its creatures go with the year: regions it has, and a creature it has to follow that has a way of its own
    (one step only)."""
    found: list[str] = []
    rows = {row.id: row for row in sections.bestiary}
    for row in sections.bestiary:
        found += [f"play_section_unknown_place:bestiary:{region}" for entry in row.grounds for region in entry.regions
                  if region not in region_ids]
        if not row.follows:
            continue
        led = rows.get(row.follows)
        if row.follows not in creature_ids:
            found.append(f"play_section_unknown_creature:bestiary:{row.follows}")
        elif row.follows == row.id or (led is not None and led.follows):
            found.append(f"play_section_creature_follows_a_follower:bestiary:{row.id}")
        elif row.grounds:
            found.append(f"play_section_creature_follows_and_goes_its_own_way:bestiary:{row.id}")
    return found


def grounds_findings(revision: Any, sections: WorldPlaySections, world: Mapping[str, Any]) -> list[str]:
    """A creature that would live nowhere in a season its author named, on the ground a launch gives the world's
    places."""
    from app.apps.rpg.rules.nature.ranges import nowhere

    from .intrigue_checks import grounded_model
    from .published_bestiary import bestiary_mechanics

    moving = {row.id for row in sections.bestiary if row.grounds or row.follows}
    model = grounded_model(revision, world) if moving else None
    if model is None:
        return []
    creatures = bestiary_mechanics(revision).get("creatures", {})
    simulation = {"world_model": model, "campaign_mechanics": {"creatures": creatures}}
    return [f"play_section_creature_lives_nowhere:bestiary:{creature_id}" for creature_id in sorted(moving)
            if creature_id in creatures and nowhere(simulation, creatures[creature_id])]


# -- the version of a bundle -------------------------------------------------------------------------------------------
def uses_nature(data: Any) -> bool:
    """Whether a world's exported data has any of these fields: it looks in the rows concerned, not for a word
    anywhere."""
    for section, row in rows_of_data(data):
        if section in ("bestiary", "threats") or _of_kind(str(row.get("kind") or ""), _KINDS["bestiary"]):
            if (any(_mapping(entry).get("seasons") for entry in _rows(row.get("grounds"))) or row.get("follows")
                    or row.get("away_season") in SEASON_ORDER):
                return True
    return False


__all__ = ["grounds_findings", "nature_findings", "uses_nature"]

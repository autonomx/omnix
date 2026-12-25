"""What a world may say of its living nature (living-nature.md, 9): the faults an author has to mend before publishing,
and whether a bundle uses any of it, so that an older Omnix refuses it rather than drop what it can't read. Pure.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER

from .intrigue_checks import rows_of_data
from .lore_sections import _KINDS, _PLACE_KINDS, _of_kind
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


def sold_findings(revision: Any, sections: WorldPlaySections) -> list[str]:
    """A price on a creature nobody can sell (5.1): not a beast nor called tame, or one of a kind; and one bred only to
    be sold that nobody sells."""
    from app.apps.rpg.rules.nature.sold import can_be_sold

    from .published_bestiary import bestiary_mechanics

    kept = [row for row in sections.bestiary if row.price_meals or row.bred]
    creatures = bestiary_mechanics(revision).get("creatures", {}) if kept else {}
    return [f"play_section_animal_not_for_sale:bestiary:{row.id}" for row in kept
            if row.id in creatures and not (row.price_meals and can_be_sold(creatures[row.id]))]


def food_findings(canon: Mapping[str, Any]) -> list[str]:
    """What food is made of is one of three words."""
    from app.apps.rpg.rules.nature.animal_food import DIETS

    from .lore_sections import lore_rows

    rows = [*_rows(canon.get("items")), *lore_rows(canon, "items")]
    return sorted({f"item_food_of_unknown:items:{row.get('id') or '?'}" for row in rows
                   if row.get("food_of") and row["food_of"] not in DIETS})


def water_findings(locations: Iterable[Mapping[str, Any]], routes: Any) -> list[str]:
    """Where its floods come (4.1, 4.2): a place's or a road's ``floods`` is yes or no, the water runs on to a place the
    world has, and never round to where it came from."""
    rows = {str(row.get("id") or ""): row for row in locations}
    found = [f"place_floods_is_yes_or_no:locations:{place}" for place, row in rows.items()
             if row.get("floods") is not None and not isinstance(row["floods"], bool)]
    found += [f"road_floods_is_yes_or_no:routes:{route.get('id') or '?'}" for route in _rows(routes)
              if route.get("floods") is not None and not isinstance(route["floods"], bool)]
    down = {place: str(row["downstream"]) for place, row in rows.items() if row.get("downstream")}
    found += [f"place_downstream_unknown:locations:{place}:{to}" for place, to in down.items() if to not in rows]
    for place in down:
        seen, at = {place}, down[place]
        while at in down and at not in seen:
            seen.add(at)
            at = down[at]
        if at == place:
            found.append(f"place_downstream_runs_round:locations:{place}")
    return found


# -- the version of a bundle -------------------------------------------------------------------------------------------
def uses_nature(data: Any) -> bool:
    """Whether a world's exported data has any of these fields: it looks in the rows concerned, not for a word
    anywhere."""
    for section, row in rows_of_data(data):
        if section in ("bestiary", "threats") or _of_kind(str(row.get("kind") or ""), _KINDS["bestiary"]):
            if (any(_mapping(entry).get("seasons") for entry in _rows(row.get("grounds"))) or row.get("follows")
                    or row.get("away_season") in SEASON_ORDER or isinstance(row.get("tame"), bool)
                    or any(row.get(key) for key in ("diet", "large", "price_meals", "bred"))):
                return True
        if row.get("food_of") and (section == "items" or _of_kind(str(row.get("kind") or ""), _KINDS["items"])):
            return True
        if section == "locations" or _of_kind(str(row.get("kind") or ""), _PLACE_KINDS):
            if isinstance(row.get("floods"), bool) or (isinstance(row.get("downstream"), str) and row["downstream"]):
                return True
        if section == "routes" and row.get("floods") is True:
            return True
    return False


__all__ = ["food_findings", "grounds_findings", "nature_findings", "sold_findings", "uses_nature", "water_findings"]

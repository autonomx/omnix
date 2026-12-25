"""What a world gives each game system, said per system (docs/rpg/design/world-forge.md, 4a).

One row per system over a world's published revision and its kept metadata: ``written`` (the author or World Forge
wrote what the system reads), ``inferred`` (launch derives it from the lore, or plays a generic one), or ``missing``
(the system has nothing to play in this world). A world launches with rows missing; the report says what the player
will not meet. Item descriptions are not a row: they are written the first time a player looks (item-descriptions.md).
"""
from __future__ import annotations

from typing import Any, Literal, Mapping

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict, safe_list
from app.apps.rpg.rules.arc.setup import MAIN_STORY_KEY
from app.apps.rpg.rules.player.growth import TREE_KEY
from app.apps.rpg.rules.pressures import INTENSITIES

from .contracts import WorldRevisionDocument
from .lore_sections import lore_entities, lore_rows, polity_rows
from .map_atlas_source import ATLAS_KEY
from .world_play_sections import authorship, parse_play_sections

Source = Literal["written", "inferred", "missing"]

# The play sections a system reads, in the order the report lists them (sellers before routines, as play meets them).
_SECTION_SYSTEMS = (("economy", "economy"), ("routines", "routines"), ("knowledge", "knowledge"),
                    ("pressures", "pressures"), ("consequences", "fact_effects"))


def _row(system: str, source: Source, written: int | None = None, total: int | None = None) -> dict[str, Any]:
    return {"system": system, "source": source,
            **({"written": written, "total": total} if written is not None and total is not None else {})}


def _listed(system: str, rows: list[dict[str, Any]], authored: bool, plays: Any) -> dict[str, Any]:
    """A system over a list of the world's rows (its creatures, its quests): missing with none, written when the
    world says how they play, else inferred from their lore."""
    if not rows:
        return _row(system, "missing", 0, 0)
    written = sum(1 for row in rows if plays(row))
    return _row(system, "written" if authored or written else "inferred", written, len(rows))


def _of_its_own(canon: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The systems a world gives its own content: with none, its people hold no creed, no law is kept and no group
    governs (missing); the rest play what every world of its kind has (inferred): its genre's broker, the ordinary
    illnesses, dice, its era's trades and its era's ways to travel."""
    polities, groups = polity_rows(canon), lore_rows(canon, "groups")
    governed = _row("politics", "written" if polities else "missing", len(polities), max(len(groups), len(polities)))
    return [
        _row("law", "written" if canon.get("watch") else "missing"),
        governed,
        _row("belief", "written" if safe_list(safe_dict(canon.get("belief")).get("creeds")) else "missing"),
        *(_row(system, "written" if written else "inferred") for system, written in (
            ("brokers", canon.get("brokers")),
            ("illnesses", canon.get("illnesses")),
            ("games", canon.get("games")),
            # an era, and an era's words for the trades, are what every world has
            ("professions", any(rows for key, rows in safe_dict(canon.get("professions")).items() if key != "trade_words")),
            ("travel", any(rows for key, rows in safe_dict(canon.get("travel")).items() if key != "era")),
        )),
    ]


def world_readiness(world: Mapping[str, Any], revision: WorldRevisionDocument | None) -> list[dict[str, Any]]:
    """Each system's row for ``world`` as its published ``revision`` plays (none published: every lore row missing)."""
    metadata = dict(world.get("metadata") or {})
    canon = dict(revision.canon) if revision is not None else {}
    sections = authorship(parse_play_sections(canon)[0]) if revision is not None else {}
    people = lore_rows(canon, "characters") if revision is not None else []
    profiled = sum(1 for person in people if isinstance(person.get("profile"), Mapping))
    joining = sum(1 for person in people if clean_text(person.get("recruitable")) or clean_text(person.get("personal_story")))

    rows = [
        _row("people", "missing" if not people else "written" if profiled else "inferred", profiled, len(people)),
        # Anyone may be asked to join (party.md, 1); the author's word on who, and their own stories, is written.
        _row("companions", "missing" if not people else "written" if joining else "inferred", joining, len(people)),
    ]
    forged = [entity for entity in lore_entities(canon) if clean_text(entity.get("kind")).casefold() == "pressure"]
    for system, section in _SECTION_SYSTEMS:
        source: Source = "written" if sections.get(section) == "authored" else "inferred"
        if system == "pressures" and source == "inferred" and forged:
            # The world's own pressures, written where World Forge said how hard each presses (published_pressures).
            rows.append(_listed(system, forged, False, lambda entity: clean_text(entity.get("intensity")) in INTENSITIES))
            continue
        rows.append(_row(system, source if revision is not None else "missing"))
    own = _of_its_own(canon)
    rows.extend(own if revision is not None else [_row(row["system"], "missing") for row in own])
    rows.append(_listed("bestiary", lore_rows(canon, "bestiary") if revision is not None else [],
                        sections.get("bestiary") == "authored",
                        lambda row: any(row.get(key) for key in ("stats", "behaviour", "terrains", "terrain", "kind",
                                                                            "creature_kind"))))
    rows.append(_listed("quests", lore_rows(canon, "quests") if revision is not None else [],
                        sections.get("quests") == "authored", lambda row: bool(row.get("steps") or row.get("layers"))))
    rows.append(_row("main_story", "written" if isinstance(metadata.get(MAIN_STORY_KEY), Mapping) and metadata[MAIN_STORY_KEY]
                     else "missing"))
    # A world with no tree plays the generic one, with no atlas the maps drawn from its places.
    rows.append(_row("ability_tree", "written" if metadata.get(TREE_KEY) else "inferred"))
    rows.append(_row("atlas", "written" if metadata.get(ATLAS_KEY) else "inferred"))
    return rows


__all__ = ["world_readiness"]

"""What a world may say of how its creatures and people fight on the squares (fight-tactics.md, 13): the faults an author
has to mend before publishing, what they are only told of, and whether a bundle uses any of it, so that an older Omnix
refuses it rather than drop what it can't read. Pure.
"""
from __future__ import annotations

from typing import Any, Mapping
from types import SimpleNamespace

from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics
from app.apps.rpg.rules.combat.distance import PACES, REACHES, SIZE_WORDS, SIZES, ranged_foe
from app.apps.rpg.rules.combat.habits import HABITS
from app.apps.rpg.rules.combat.tactics import TACTICS
from app.apps.rpg.rules.ecology import SITE_KINDS
from app.apps.rpg.rules.powers import leavings

from .intrigue_checks import rows_of_data
from .lore_sections import _KINDS, _of_kind
from .world_play_sections import WorldPlaySections, _mapping, _rows

FIGHT_NOTES = ("play_section_creature_too_big_for_its_sites",)  # they refuse nothing

# The kinds of site with no ground of their own that a body three squares wide could stand on: each of the others has
# room for one in its plan (``world/map_site_plans``), the smallest of them a crypt's entry hall.
NARROW_SITES = frozenset({"cellar", "sewer"})

_OF_FIGHTS: tuple[tuple[str, tuple[Any, ...]], ...] = (("moves", tuple(HABITS)), ("size", tuple(SIZES)),
                                                       ("reach", tuple(REACHES)), ("pace", tuple(PACES)),
                                                       ("tactics", tuple(TACTICS)))
# World Forge's words for the same on a creature's lore row. The four words carried beside them aren't asked for: an
# older Omnix would only lose them as it loses them today.
_LORE_WORDS: tuple[tuple[str, tuple[Any, ...]], ...] = (("fights_from", tuple(HABITS)), ("build", tuple(SIZE_WORDS)),
                                                        ("pace_word", tuple(PACES)))


def keeps_away_without_a_shot(row: Mapping[str, Any]) -> bool:
    """Whether a creature, as the fight reads it, or one of its phases, is to keep away and has nothing to shoot with."""
    told = [row, *map(_mapping, _rows(row.get("phases")))]
    return any(one.get("moves") == "keep_away" for one in told) and not ranged_foe(row)


def names_moves(creature: Any) -> bool:
    """Whether an author said how a creature moves, or how it does in one of its phases."""
    return bool(creature.moves or any(phase.moves for phase in creature.phases))


def fight_notes(canon: Mapping[str, Any], sections: WorldPlaySections) -> list[str]:
    """A creature three squares wide that is met only where there is no room for it: it goes stooping."""
    found: list[str] = []
    for creature_id, row in bestiary_mechanics(SimpleNamespace(canon=canon, revision=1)).get("creatures", {}).items():
        lives = _mapping(row.get("habitats")) or row
        sites = {str(kind) for kind in lives.get("site_kinds") or () if kind in SITE_KINDS}
        if row.get("size") == max(SIZES) and sites and sites <= NARROW_SITES and not lives.get("terrains"):
            found.append(f"{FIGHT_NOTES[0]}:bestiary:{creature_id}")
    return found


# -- the version of a bundle -------------------------------------------------------------------------------------------
def _says(row: Mapping[str, Any], words: tuple[tuple[str, tuple[Any, ...]], ...]) -> bool:
    return any(not isinstance(row.get(key), (bool, list, dict)) and row.get(key) in allowed for key, allowed in words)


def _on_the_ground(row: Mapping[str, Any]) -> bool:
    """Whether an ability, a creature's power or its attack leaves something or pushes (fight-tactics.md, 12)."""
    return leavings.leaves_of(row) is not None or leavings.pushes_of(row) > 0


def uses_fight_tactics(data: Any) -> bool:
    """Whether a world's exported data has any of these fields. It looks in the rows of creatures and people, of their
    powers and attacks and of the growth tree's abilities, and not for a word anywhere: ``size`` and ``pace`` stand in
    many others."""
    for section, row in rows_of_data(data):
        kind = str(row.get("kind") or "")
        if section in ("bestiary", "threats") or _of_kind(kind, _KINDS["bestiary"]):
            if _says(row, _LORE_WORDS) or any(_says(one, _OF_FIGHTS) for one in [
                    row, *map(_mapping, _rows(row.get("phases")))]):
                return True
        if section in ("powers", "attacks", "abilities") and _on_the_ground(row):
            return True
        if (section == "characters" or _of_kind(kind, _KINDS["characters"])) and _says(row, _OF_FIGHTS[:1]):
            return True
    return False


__all__ = ["FIGHT_NOTES", "NARROW_SITES", "fight_notes", "keeps_away_without_a_shot", "names_moves",
           "uses_fight_tactics"]

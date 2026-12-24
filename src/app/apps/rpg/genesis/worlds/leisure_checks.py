"""A world's games and its festivals' contests, held against the world (docs/rpg/design/leisure.md, section 6). Pure.

``leisure_findings`` refuses a release: a game twice, a game played at a place the world lacks, and a contest that is
not one row naming a listed game of skill or of the body, or whose prize is no thing of the world's. ``uses_leisure``
says whether a world has any of it, for the version of its bundle.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.leisure import CHANCE

from .play_sections_leisure import MOST_GAMES
from .profession_checks import CARRIED_GOODS, probe
from .world_play_sections import WorldPlaySections

CONTEST = frozenset({"game", "prize"})


def _contests(canon: Mapping[str, Any]) -> Iterator[tuple[str, Any]]:
    """Each festival that says anything of a contest, as ``<culture>.<festival>``, and what it says."""
    for culture in (_d(row) for row in _l(_d(canon.get("belief")).get("cultures"))):
        for festival in (_d(row) for row in _l(culture.get("festivals"))):
            if festival.get("contest") is not None:
                yield f"{_s(culture.get('id'))}.{_s(festival.get('name'))}", festival["contest"]


def _is_a_thing_to_win(simulation: Mapping[str, Any], definition_id: str) -> bool:
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = {} if definition_id.startswith(CARRIED_GOODS) else definition(simulation, definition_id, fallback={})
    return bool(row) and _s(_d(row.get("gear")).get("kind")) != "goods"


def leisure_findings(canon: Mapping[str, Any], sections: WorldPlaySections, *,
                     location_ids: Collection[str]) -> list[str]:
    """What refuses a release, each as ``play_section_<what>:<games or belief>:<which>``."""
    games = sections.games
    found = [f"play_section_invalid:games:more_than_{MOST_GAMES}"] if len(games) > MOST_GAMES else []
    for said in ([row.id for row in games], [row.name.casefold() for row in games]):
        found += [f"play_section_game_twice:games:{one}" for one, count in Counter(said).items() if count > 1]
    found += [f"play_section_unknown_place:games:{place}" for row in games for place in row.places
              if place not in location_ids]
    kinds = {row.id: row.kind for row in games}
    contests = list(_contests(canon))
    simulation = probe(canon, sections) if any(_s(_d(row).get("prize")) for _, row in contests) else {}
    for where, contest in contests:
        game, prize = _s(_d(contest).get("game")), _s(_d(contest).get("prize"))
        if not game or set(_d(contest)) - CONTEST:  # a list of them, or a row of something else
            found.append(f"play_section_contest_unreadable:belief:{where}")
        elif game not in kinds:
            found.append(f"play_section_contest_of_no_game:belief:{where}:{game}")
        elif kinds[game] == CHANCE:
            found.append(f"play_section_contest_of_chance:belief:{where}:{game}")
        if prize and not _is_a_thing_to_win(simulation, prize):
            found.append(f"play_section_contest_prize:belief:{where}:{prize}")
    return sorted(set(found))


def uses_leisure(data: Any) -> bool:
    """Whether a world's exported data has games of its own or a festival with a contest, in its canon or in the
    editor's draft. It looks at the rows' shape: lore may have a chapter on games."""
    if isinstance(data, list):
        return any(uses_leisure(row) for row in data)
    if not isinstance(data, Mapping):
        return False
    if any(_d(row).get("kind") and _d(row).get("name") for row in _l(data.get("games"))):
        return True
    if any(_d(row).get("contest") for row in _l(data.get("festivals"))):
        return True
    return any(uses_leisure(row) for row in data.values() if isinstance(row, (list, Mapping)))


__all__ = ["leisure_findings", "uses_leisure"]

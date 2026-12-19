"""Members' growth (docs/rpg/design/party.md, section 5): a member's level follows the hero's, one behind and never
above, and their most health grows by their calling's table; what they have of it rises by as much."""
from __future__ import annotations

from copy import deepcopy

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionLevelled
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.combat.fighters import member_health
from app.apps.rpg.rules.party.growth import levelled
from app.apps.rpg.rules.player import progression
from app.apps.rpg.session.upgrades.party_growth import upgrade_party_growth
from tests.unit.rpg.test_wayside_encounters import _campaign, _sim

DACE = {"name": "Dace", "role": "guard", "location_id": "loc:ash"}


def _with_dace(*, level: int | None = 1, hp: int = 10, max_hp: int = 22, hero_level: int = 1) -> dict:
    document = deepcopy(_campaign(here="loc:ash"))
    _sim(document)["world_model"]["npcs"]["npc:dace"] = dict(DACE)
    row = {"npc_id": "npc:dace", "name": "Dace", "role": "guard", "hp": hp, "max_hp": max_hp, "status": "active",
           "kind": "companion", "stance": "follow", "orders": "follow"}
    if level is not None:
        row["level"] = level
    _sim(document)["player_state"]["party_state"] = {"companions": [row]}
    _sim(document)["player_state"]["level"] = hero_level
    return document


def _dace(document: dict) -> dict:
    return _sim(document)["player_state"]["party_state"]["companions"][0]


def test_a_member_follows_the_hero_one_level_behind_and_their_health_grows_by_their_calling() -> None:
    document = _with_dace()
    changes, lines = levelled(_sim(document), 6)
    grown = member_health(DACE, 5) - member_health(DACE, 1)
    assert grown == 4  # a guard fights as a level-3 fighter; +2 for each level past it
    assert changes == [CompanionLevelled(npc_id="npc:dace", level=5, max_hp=22 + grown)]
    assert lines == ["Dace grows with you, to level 5.", "Dace has something new to learn (on their card)."]
    after = _dace(reduce(document, changes)[0])
    assert (after["level"], after["max_hp"], after["hp"]) == (5, 22 + grown, 10 + grown)


def test_below_their_callings_level_a_member_rises_in_level_but_not_in_health() -> None:
    changes, _ = levelled(_sim(_with_dace()), 4)
    assert changes == [CompanionLevelled(npc_id="npc:dace", level=3, max_hp=22)]


def test_a_member_at_or_above_the_mark_does_not_grow_and_level_two_brings_no_one_up() -> None:
    assert levelled(_sim(_with_dace(level=3)), 4) == ([], [])
    assert levelled(_sim(_with_dace(level=1)), 2) == ([], [])  # the hero's less one is still 1


def test_the_heros_rise_brings_the_members_along() -> None:
    document = _with_dace(hero_level=1)
    _sim(document)["player_state"]["xp"] = 0
    changes, lines = progression.gain(_sim(document), 100_000)
    assert any(isinstance(change, CompanionLevelled) for change in changes)
    assert any(line.startswith("Dace grows with you, to level ") for line in lines)


def test_version_34_gives_each_member_the_heros_level_less_one_and_keeps_a_level_they_have() -> None:
    document = _with_dace(level=None, hero_level=5)
    upgrade_party_growth(document)
    assert _dace(document)["level"] == 4
    kept = _with_dace(level=2, hero_level=5)
    upgrade_party_growth(kept)
    assert _dace(kept)["level"] == 2
    assert _sections.simulation_state_of(kept) is _sim(kept)

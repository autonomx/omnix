"""The recipes a forged world gets of what its things name, and what is left out and why (docs/rpg/design/professions.md,
section 11). The whole way there, from the request on: ``response_generation/test_world_forge_professions.py``."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.genesis.forge.world_forge_professions import FIELDS, MAKINGS_DROPPED, RECIPES_MOST, forged_professions
from app.apps.rpg.genesis.worlds.play_section_generation import generate_play_sections
from app.apps.rpg.genesis.worlds.profession_notes import dropped_notes
from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections
from app.apps.rpg.rules.crafts.words import ERA_WORDS
from app.apps.rpg.rules.eras import ERAS
from tests.unit.rpg.test_crafts_authoring import BLADE, CROWN, KNIFE_, NOTES, ORE, SMITH, _gear, _revision

MADE = {"made_by": "smithing", "main_good": "metal", "second_good": "usual"}
WORLD = {"genre": "high fantasy"}


def _forged(**entities: Any) -> tuple[dict[str, Any], dict[str, str]]:
    canon = dict(_revision(**entities).canon)
    out, dropped = forged_professions(canon, WORLD)
    return out, dict(row.rsplit(":", 1) for row in dropped)


def _made(canon: dict[str, Any]) -> list[str]:
    return [recipe["makes"]["item_id"] for recipe in canon.get("professions", {}).get("recipes", [])]


def _blade(name: str = "Oath Blade", rarity: str = "rare", **more: Any) -> dict[str, Any]:
    return _gear(name, rarity, **{**MADE, **more})


def test_a_world_whose_things_name_no_making_gets_no_recipe() -> None:
    canon, dropped = _forged()
    assert not _made(canon) and not dropped


def test_a_making_without_its_goods_is_made_of_what_its_kind_is_made_of() -> None:
    canon, dropped = _forged(**{BLADE: _blade(main_good="usual")})
    [recipe] = canon["professions"]["recipes"]
    assert recipe["makes"]["item_id"] == BLADE and sum(row["share"] for row in recipe["goods"]) == 1000 and not dropped
    assert not any(field in canon["entities"][BLADE] for field in FIELDS)


@pytest.mark.parametrize(("which", "row", "why"), [
    (KNIFE_, _gear("Plain Knife", "common", **MADE), "recipe_for_a_common_thing"),
    (CROWN, _gear("Crown Sword", "unique", **MADE), "recipe_for_a_unique"),
    (BLADE, _blade(made_with_ids=["item:gone"]), "unknown_item"),
    (NOTES, {**_gear("Smith's Notes", "rare", **MADE), "teaches_patterns": [BLADE]}, "recipe_for_a_writing"),
    (BLADE, _blade(teaches_making_ids=[KNIFE_]), "teaches_and_is_no_writing"),
])
def test_a_making_that_fails_a_check_is_left_out_with_its_reason(which: str, row: dict[str, Any], why: str) -> None:
    canon, dropped = _forged(**{which: row})
    assert dropped == {which: why}
    assert _made(canon) == ([BLADE] if why.startswith("teaches_") else [])


def test_two_things_that_need_each_other_are_both_left_out_and_the_rest_stands() -> None:
    canon, dropped = _forged(**{
        BLADE: _blade(made_with_ids=["item:other"]), "item:other": _blade("Other Blade", made_with_ids=[BLADE]),
        "item:third": _blade("Third Blade")})
    assert dropped == {BLADE: "recipe_needs_itself", "item:other": "recipe_needs_itself"}
    assert _made(canon) == ["item:third"]


def test_a_world_gets_twelve_recipes_the_ones_with_a_thing_of_their_own_first_and_then_the_rarer() -> None:
    many = {f"item:b{number:02}": _blade(f"Blade {number}", "uncommon") for number in range(RECIPES_MOST)}
    canon, dropped = _forged(**many, **{BLADE: _blade(made_with_ids=[ORE]), "item:z": _blade("Zeal", "epic")})
    assert _made(canon) == [BLADE, "item:z", *sorted(many)[:RECIPES_MOST - 2]]
    assert dropped == {one: "recipe_one_too_many" for one in sorted(many)[RECIPES_MOST - 2:]}


def test_a_writing_teaches_what_takes_learning_and_nothing_else() -> None:
    def notes(*taught: str) -> dict[str, Any]:
        return {**_gear("Smith's Notes", "common"), "item_type": "book", "item_kind": "book", "teaches_making_ids": list(taught)}

    canon, dropped = _forged(**{NOTES: notes(BLADE, KNIFE_)})
    assert canon["entities"][NOTES]["teaches_patterns"] == [{"item_id": BLADE}]  # a plain knife takes no learning
    assert dropped == {NOTES: "teaches_what_nobody_learns"}
    canon, dropped = _forged(**{NOTES: notes("item:1", "item:2", "item:3", "item:4")})
    assert "teaches_patterns" not in canon["entities"][NOTES] and dropped == {NOTES: "teaches_too_many"}


def test_what_the_canon_already_says_stands_and_a_second_time_changes_nothing() -> None:
    canon, _ = _forged(**{BLADE: _blade(made_with_ids=[ORE])})
    again, dropped = forged_professions(canon, WORLD)
    assert again["professions"] == canon["professions"] and not dropped
    written = {**canon["professions"], "trade_words": {"smithing": "ironcraft"}}
    again, _ = forged_professions({**canon, "professions": written}, {"genre": "cyberpunk"})
    assert again["professions"]["trade_words"] == {**ERA_WORDS["future"], "smithing": "ironcraft"}
    assert again["professions"]["recipes"] == canon["professions"]["recipes"]


def test_the_author_is_told_what_was_left_out_until_they_have_written_it() -> None:
    revision = _revision()
    revision = SimpleNamespace(canon=revision.canon, provenance={MAKINGS_DROPPED: [
        f"{BLADE}:recipe_unfit", f"{NOTES}:teaches_too_many", f"{SMITH}:teaches_too_many"]})
    said = dropped_notes(revision, parse_play_sections(revision.canon)[0])
    # the notes teach a making by now, so nothing is said of them
    assert said == [f"play_section_making_dropped:professions:{BLADE}:recipe_unfit",
                    f"play_section_making_dropped:professions:{SMITH}:teaches_too_many"]
    written = parse_play_sections({**revision.canon, "professions": {"recipes": [
        {"makes": {"item_id": BLADE}, "goods": [{"group": "metal", "share": 1000}]}]}})[0]
    assert not [note for note in dropped_notes(revision, written) if BLADE in note]
    assert dropped_notes(SimpleNamespace(canon=revision.canon, provenance={}), written) == []


def test_every_era_has_its_words_for_the_trades() -> None:
    assert set(ERA_WORDS) == set(ERAS)


def test_a_draft_made_from_the_lore_keeps_the_written_trades_and_words_the_rest_by_the_era() -> None:
    revision = _revision()
    drafted = generate_play_sections(revision, genre="cyberpunk")["professions"]
    assert drafted["trade_words"] == ERA_WORDS["future"] and not drafted["recipes"]
    canon = {**revision.canon, "professions": {"trade_words": {"smithing": "ironcraft"}}}
    kept = generate_play_sections(SimpleNamespace(canon=canon, topology=revision.topology), genre="cyberpunk")
    assert kept["professions"]["trade_words"] == {"smithing": "ironcraft"}

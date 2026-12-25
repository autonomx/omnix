"""The ready-made heroes (docs/rpg/design/opening-screen.md, 2.3): what the player is shown and what a launch gets."""
from __future__ import annotations

from app.apps.rpg.genesis.worlds.builtin_worlds import STARTER, quick_start_page, world_source
from app.apps.rpg.genesis.worlds.published_world_setup import starting_item_choices
from app.apps.rpg.genesis.worlds.ready_heroes import hero_option, hero_request, shown_heroes
from app.apps.rpg.rules.player import growth
from app.apps.rpg.session.new_game import STARTER_GEAR_CATALOG


def _options() -> list[dict]:
    [opening] = [row for row in world_source(STARTER)["scenarios"]
                 if row["scenario_id"] == world_source(STARTER)["world"]["metadata"]["default_scenario_id"]]
    return opening["protagonist_options"]


def test_the_first_page_shows_three_heroes_the_worlds_name_and_its_scene() -> None:
    page = quick_start_page()
    assert page["world"] == world_source(STARTER)["world"]["title"]
    assert set(page["scene"]) == {"ground", "light", "sky", "season"}
    assert len(page["heroes"]) == 3 and len({hero["id"] for hero in page["heroes"]}) == 3
    assert all(hero["name"] and hero["what"] and hero["sentence"] and hero["look"]["outfit"] for hero in page["heroes"])
    page["heroes"].clear()
    assert len(quick_start_page()["heroes"]) == 3  # a reader's change isn't the next reader's


def test_what_a_hero_carries_and_the_path_they_walk_exist_in_the_world() -> None:
    source = world_source(STARTER)
    tree = growth.world_tree(source["world"])
    offered = {row["id"] for row in starting_item_choices(source["revision"]["canon"])}
    for option in _options():
        assert growth.path_name(tree, option["path"])
        assert set(option.get("starting_items") or ()) <= offered
        labels = [label.rpartition(" x")[0] or label for label in option["gear"]]
        assert all(label in STARTER_GEAR_CATALOG or label.split()[0].isdigit() for label in labels), labels


def test_an_option_becomes_the_request_of_a_new_game() -> None:
    player, new_game = hero_request(_options()[0])
    assert set(player) <= {"name", "pronouns", "background", "build", "backstory"} and new_game["player"] == player
    assert new_game["generated_class_summary"].splitlines()[-1].startswith("Starter gear: travel cloak, ")
    assert not {"id", "what", "sentence", "gear"} & set(new_game)
    assert hero_request({"name": "Somebody"}) == ({"name": "Somebody"}, {"player": {"name": "Somebody"}})
    assert hero_option(_options(), "protagonist:nobody") is None


def test_a_world_without_a_tree_shows_the_class_the_author_wrote() -> None:
    [hero] = shown_heroes({"genre": "classic_fantasy"}, [
        {"id": "protagonist:a", "name": "A", "generated_class_name": "Scout", "background": "From the hills"}, {"name": "B"}])
    assert (hero["what"], hero["sentence"]) == ("Scout", "From the hills")

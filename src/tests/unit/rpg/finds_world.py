"""The starter world with something to read and an old story in it (docs/rpg/design/finds-and-old-stories.md)."""
from __future__ import annotations

import copy
from typing import Any

from app.apps.rpg.rules.quest import searching
from tests.unit.rpg.deep_quest_world import HERE, SHED, WITNESS, play, world

LETTER, DIARY = "item:t:letter", "item:t:diary"
LETTER_KEY, DIARY_KEY = "thing:t:letter", "thing:t:diary"
WALL = "inscription:grove:lintel"
LETTER_TEXT = "Marta, the boat is mended. Come down on the ninth, before the ice does. Your Emil."
DIARY_TEXT = "The eleventh. Ice to the bend and no boat. I have put her blue cup back on its hook."
WALL_TEXT = "E.V. built this for M., who came late."
STORY = "story:mended-boat"
TRUTH = "Emil Varga waited nine winters for Marta Sorel, who had drowned on the way to him in her brother's skiff."
TOLD = "She had set out after all. The skiff went under at the bend, and Emil never heard of it."
SEEN = "Under the boards: a woman's shoe, stiff with old river mud."


def old_story() -> dict[str, Any]:
    """Three pieces; the shoe and either of the writings are enough."""
    return {
        "id": STORY, "name": "The boat that was mended", "truth": TRUTH, "about": [HERE],
        "pieces": [
            {"id": "letter", "log": "Emil asked Marta to come before the ice.",
             "sources": [{"kind": "thing", "id": LETTER_KEY, "reads": "text:letter"}]},
            {"id": "wall", "log": "E.V. built the grove's gate for an M. who came late.",
             "sources": [{"kind": "inscription", "id": WALL, "reads": "text:wall"}]},
            {"id": "shoe", "log": "A woman's shoe with river mud on it lay under the shed's boards.", "line": SEEN,
             "sources": [{"kind": "spot", "id": SHED}, {"kind": "place", "id": HERE, "way": "notice"}]}],
        "enough": [["shoe", "letter"], ["shoe", "wall"]], "told": TOLD,
        "comes_of_it": [{"kind": "tell", "npc": WITNESS, "line": "Orik sits down on the step.", "regard": 8,
                         "memory": "The hero told me what became of Marta."}]}


def finds_world(**more: Any) -> dict[str, Any]:
    """The hero in the grove: a letter in the shed, a diary in the open, words over the gate, and the story of them."""
    document = world(taken=False)
    simulation = document["simulation_state"]
    model = simulation["world_model"]
    model["texts"] = {"text:letter": {"form": "letter", "text": LETTER_TEXT},
                      "text:diary": {"form": "diary", "text": DIARY_TEXT},
                      "text:wall": {"form": "inscription", "text": WALL_TEXT}}
    model["old_stories"] = [{**copy.deepcopy(old_story()), **more}]
    model["locations"][HERE]["inscriptions"] = [{"id": WALL, "name": "the words over the gate", "reads": "text:wall"}]
    simulation.setdefault("world_items", {}).setdefault("by_location", {}).setdefault(HERE, []).extend([
        {"item_id": LETTER, "name": "a folded letter", "qty": 1, "spot": SHED, "clue": LETTER_KEY, "reads": "text:letter"},
        {"item_id": DIARY, "name": "a swollen diary", "qty": 1, "clue": DIARY_KEY, "reads": "text:diary"}])
    return document


def searched(document: dict[str, Any], band: str = "success") -> tuple[dict[str, Any], list[str]]:
    changes, lines = searching.search_spot(document["simulation_state"], SHED, band)
    return play(document, *changes)[0], lines

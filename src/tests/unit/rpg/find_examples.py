"""An example of every change of reading and old stories (finds-and-old-stories.md, section 7), for ``change_examples.py``."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce


def find_examples(doc: dict, here: str, npc: str) -> list:
    known, _ = reduce(doc, [c.StoryKnown(story_id="quay_street")])
    marked = copy.deepcopy(doc)
    items = marked["simulation_state"]["player_state"]["inventory_state"]["items"]
    items[0]["clue"] = "thing:shoe"
    return [
        (c.TextRead(text_id="text:letter", source="thing:letter", place_id=here), doc),
        (c.PieceFound(story_id="quay_street", piece_id="letter", source="thing:letter", place_id=here), doc),
        (c.StoryKnown(story_id="quay_street", opened="quest:boat"), doc),
        (c.StoryTold(story_id="quay_street", npc_id=npc), known),
        (c.ThingRecognized(key="thing:shoe", name="Edda's shoe"), marked),
    ]

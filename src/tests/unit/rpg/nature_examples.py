"""An example of each change of the land and its creatures (living-nature.md, section 6), for ``change_examples.py``."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce

FLOOD = {"id": "flood|region:x|4", "kind": "flood", "source": "season", "region_id": "region:x", "origin": "loc:y", "day": 4,
         "sign_from": 6240, "high_from": 7680, "after_from": 12000, "ends": 16320,
         "taken": [{"place_id": "loc:y", "from": 7680, "roads": []}], "reached": [], "refuges": [], "known": {}}


BEAR = {"id": "animal:bear:9", "creature": "creature:bear", "name": "Bruin", "level": 2, "trust": 40, "place": "with",
        "place_id": "loc:y", "hp": 12, "max_hp": 12, "state": "well", "away_until": 0, "fed_day": 9, "fed_over": 0,
        "cared_day": 0, "won_day": 9, "apart": 0, "guards": False}


def nature_examples(doc: dict) -> list:
    flooded, _ = reduce(doc, [c.NatureEventBegan(event=FLOOD)])
    kept, _ = reduce(doc, [c.AnimalJoined(animal=BEAR)])
    return [
        (c.NatureSignTold(region_id="region:x", day=3), doc),
        (c.NatureEventBegan(event=FLOOD), doc),
        (c.NatureEventKnown(event_id=FLOOD["id"], known={"stage": "sign", "minute": 6300, "how": "saw", "places": {},
                                                         "roads": {}}), flooded),
        (c.NatureEventChanged(event_id=FLOOD["id"], event={**FLOOD, "situations": [{"place_id": "loc:y", "does": "sooner"}]}),
         flooded),
        (c.NatureEventForgotten(event_id=FLOOD["id"]), flooded),
        (c.GroundBurnt(day=9, places=("loc:y",)), doc),
        (c.BeastHandled(creature="creature:bear", name="Bear", place_id="loc:y", day=7, went="success"), doc),
        (c.AnimalJoined(animal=BEAR), doc),
        (c.AnimalChanged(animal_id=BEAR["id"], trust=43, fed_day=10), kept),
        (c.AnimalLeft(animal_id=BEAR["id"], reason="let_go"), kept),
    ]

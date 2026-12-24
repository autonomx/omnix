"""An example of every change of the hero's trades (professions.md, section 10), for ``change_examples.py``."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce


def craft_examples(doc: dict, here: str, npc: str) -> list:
    begun = c.TradeChanged(trade="smithing", level="learning", practice=2, day=3, day_points=2)
    smith, _ = reduce(doc, [begun])
    return [
        (begun, doc), (c.HandsUsed(day=3, minutes=300), doc),
        (c.TradeLeft(trade="smithing", definitions=["item:sword"]), smith),
        (c.PatternLearned(definition_id="item:sword", how="taught", source=npc, at=600), doc),
        (c.PieceMade(definition_id="item:sword", counted=True), smith),
        (c.PieceTakenApart(definition_id="item:sword"), smith),
        (c.StandWorked(place_id=here, good="timber", left=120, day=3), doc),
        (c.OrderMarked(settlement=here, day=3), doc),
        (c.TradesTold(), doc),
    ]

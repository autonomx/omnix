"""One example of every change of stealth-and-intrigue.md, each with the campaign it applies to, for the owners' test."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce


def intrigue_examples(doc: dict, npc: str) -> list:
    """Looks and false names (stealth-and-intrigue.md, section 16): each writes the ``intrigue`` part."""
    look = "covered:item:hood"
    made = c.GuiseMade(look=look, kind="covered", words="a hooded stranger", items=["item:hood"], hold="success", day=1)
    worn = reduce(doc, [made])[0]
    return [
        (made, doc),
        (c.GuiseWorn(look=look, name="Tam", minute=5), worn),
        (c.GuiseDropped(look=look), worn),
        (c.GuiseTied(look=look, to="region:aurelia", how="seen", day=1), worn),
        (c.GuiseLooked(npc_id=npc, look=look, seen="fooled", name="Tam", day=1), worn),
        (c.TakenFor(npc_id=npc, look="face", name="Tam", day=1, settlement="region:aurelia"), doc),
    ]

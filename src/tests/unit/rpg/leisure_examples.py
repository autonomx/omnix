"""An example of every change of games and contests (leisure.md, section 3), for ``change_examples.py``."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce

CONTEST = "contest:location:x:3"


def leisure_examples(doc: dict, here: str, npc: str) -> list:
    won = c.GamePlayed(game="dice", name="dice", who=npc, market=here, day=3, minute=3 * 1440 + 900, stake=2,
                       rolls=[(9, 6)], result="won", brought=4, goodwill=1)
    after, _ = reduce(doc, [won])
    of = {"contest_id": CONTEST, "settlement": here, "market": here, "day": 3, "festival": "Midsummer",
          "game": "game:archery", "name": "archery"}
    bout = c.ContestBout(round=1, first="hero", second=npc, lead=1, rolls=[(12, 7)], winner="hero")
    return [
        (won, doc), (c.StakeReturned(who=npc, amount=2, goodwill=1), after),
        (c.ContestEntered(**of, fee=1), doc),
        (c.ContestResolved(**of, minute=3 * 1440 + 780, entrants=["hero", npc], bouts=[bout], winner="hero", second=npc,
                           first_prize=3, second_prize=1, paid=3), doc),
    ]

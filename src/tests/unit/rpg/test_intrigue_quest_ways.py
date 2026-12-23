"""A quest's ``guise``: somebody spoken to while they take the hero for one of a group or a trade
(stealth-and-intrigue.md, section 7)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.intrigue.reading import read
from app.apps.rpg.rules.quest.progress import quest_progress
from app.apps.rpg.session.turn.suggestions import suggestions

from .test_crime_places import HOME, ORIK, _sim
from .test_intrigue_doors import LOOK, dressed

ASK = {"guise": "porter", "target": ORIK}


def _doc(seen: str = B.FOOLED, *, ask: dict[str, Any] = ASK, fail: dict[str, Any] | None = None, **more: Any) -> dict:
    doc = dressed(HOME, **more)
    _sim(doc).setdefault("present_npc_state", {})["present_npc_ids"] = [ORIK]
    step = {"id": "s", "summary": "Hear what Orik tells the porters", "all_of": [ask], **(fail or {})}
    return reduce(doc, [
        c.GuiseLooked(npc_id=ORIK, look=LOOK, seen=seen, day=L.today(_sim(doc))),
        c.QuestOffered(quest_id="quest:q", npc_id=ORIK, quest={
            "title": "The Roll", "status": "active", "steps": [step], "progress": {"stage": 0}})])[0]


def _done(doc: dict, npc: str = ORIK) -> bool:
    said = c.DialogueExchanged(npc_id=npc, name="Orik", player_line="Parcels.", npc_line="Leave them there.")
    changes, _ = quest_progress(_sim(doc), [said], lambda quest: ([], []), read(_sim(doc)))
    return any(isinstance(change, c.QuestStatusChanged) and change.status == "completed" for change in changes)


def test_words_said_to_somebody_who_takes_the_hero_for_a_porter_do_the_step() -> None:
    assert _done(_doc())
    assert not _done(_doc(), "npc:somebody-else")
    assert not quest_progress(_sim(_doc()), [], lambda quest: ([], []), read(_sim(_doc())))[0]


def test_neither_another_trade_s_coat_nor_one_who_knows_nor_a_bare_face_does() -> None:
    assert not _done(_doc(ask={**ASK, "guise": "baker"}))
    assert not _done(_doc(B.KNOWS))
    bare = reduce(_doc(), [c.GuiseDropped(look=LOOK, reason="taken_off")])[0]
    assert not _done(bare)


def test_the_card_offers_the_words_once_the_coat_is_on() -> None:
    def labels(doc: dict) -> list[str]:
        return [row.label for row in suggestions(doc) if row.group == "story"]

    assert "Ask Orik about The Roll" in labels(_doc())
    assert "Ask Orik about The Roll" not in labels(reduce(_doc(), [c.GuiseDropped(look=LOOK, reason="taken_off")])[0])

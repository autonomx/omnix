"""A deep quest is between its people and the hero: what they do with whoever they take the hero for instead
(stealth-and-intrigue.md, section 7; deep-quests.md, section 2)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.health.treat import pressed
from app.apps.rpg.rules.intrigue import captives
from app.apps.rpg.rules.player.requests import accept_quest
from app.apps.rpg.rules.quest import minding, record
from app.apps.rpg.rules.quest.settling import settle

from . import deep_quest_world as w
from .test_deep_quest_minding import ask, pushed
from .test_health_outbreaks import _town, opened, outbreak
from .test_intrigue_captives import CAVE, MIRA, _with_mira
from .test_intrigue_law import LOOK, _hooded, _sim


def _masked(document: dict[str, Any], *who: str, seen: str = B.FOOLED, knows: str = "") -> dict[str, Any]:
    """The hero in a hood they wear, looked at by ``who``; ``knows`` saw through it."""
    document = _hooded(document, seen=seen, who=who)
    carried = _sim(document)["player_state"].setdefault("inventory_state", {})
    carried.setdefault("items", []).append({"item_id": "hood", "name": "a hood", "qty": 1})
    carried.setdefault("equipment", {})["cloak"] = "hood"
    if not knows:
        return document
    return reduce(document, [c.GuiseLooked(npc_id=knows, look=LOOK, seen=B.KNOWS, day=1)])[0]


def test_nobody_settles_a_question_with_a_stranger() -> None:
    known = w.find(w.world(), "who", "seen", "boots", "note")
    took = settle(_sim(known), w.QUEST, "who", "tell", turn_key="t")
    assert not took.refused and took.changes
    refused = settle(_sim(_masked(known, w.GIVER)), w.QUEST, "who", "tell", turn_key="t")
    assert refused.refused and not refused.changes and "They only know" in refused.lines[0]
    assert not settle(_sim(_masked(known, w.GIVER, seen=B.KNOWS)), w.QUEST, "who", "tell", turn_key="t").refused
    # what is asked of nobody who is fooled goes on
    assert not settle(_sim(_masked(known, w.CULPRIT, knows=w.GIVER)), w.QUEST, "who", "tell", turn_key="t").refused


def test_a_deep_quest_isn_t_given_to_a_stranger() -> None:
    document = w.world(taken=False)
    assert not accept_quest(_sim(document), w.QUEST).refused
    assert accept_quest(_sim(_masked(document, w.GIVER)), w.QUEST).refused


def test_whoever_minds_makes_no_offer_to_a_stranger_and_their_asking_isn_t_the_hero_s() -> None:
    after, changes, lines = ask(_masked(w.world(w.minded()), w.CULPRIT))
    assert not w.of(changes, c.PushedBack) and not pushed(after) and not lines
    asked = _masked(w.world(w.minded()), w.CULPRIT, knows=w.WITNESS)
    layer = w.layer(asked, "who")
    [heard] = minding.heard(_sim(asked), w.quest_of(asked), layer, w.WITNESS, w.CULPRIT)
    assert isinstance(heard, c.QuestionHeard) and list(heard.npc_ids) == [w.WITNESS]


def test_an_offer_already_made_can_t_be_taken_by_a_stranger() -> None:
    offered, _, _ = ask(w.world(w.minded()))
    assert minding.offers(_sim(offered), w.quest_of(offered), w.layer(offered, "who"))
    masked = _masked(offered, w.CULPRIT)
    assert not minding.offers(_sim(masked), w.quest_of(masked), w.layer(masked, "who"))


@pytest.mark.parametrize(("seen", "busy"), [(B.FOOLED, True), (B.KNOWS, False)])
def test_a_busy_healer_owes_a_stranger_nothing(seen: str, busy: bool) -> None:
    document = opened(_town(), outbreak(begins=10))
    healer = next(iter(_sim(document)["world_model"]["npcs"]))
    _sim(document).setdefault("relationship_state", {})[healer] = {"trust": 90}
    assert not pressed(_sim(document), healer)
    assert pressed(_sim(_masked(document, healer, seen=seen)), healer) is busy


def test_a_layer_s_record_doesn_t_say_where_somebody_is_held() -> None:
    free = _with_mira()
    held = reduce(free, [c.CaptiveTaken(npc_id=MIRA, place_id=CAVE, by="way:1", since=900, why="fled")])[0]
    assert MIRA in captives.unknown_place(_sim(held))
    now, _ = record._where(_sim(held), MIRA)
    assert now == ""

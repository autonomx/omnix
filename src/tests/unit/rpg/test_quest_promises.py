"""A quest's rewards by what kind each is (docs/rpg/design/after-hollowmere-plan.md, 5): each is paid once, for what the
hero did, told in its own words, and read back here from the campaign it changed."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import _redact_quests
from app.apps.rpg.foundation.state.access import inventory_state_of, player_state_of
from app.apps.rpg.foundation.state.changes import CheckResolved, FactSet
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import Purse
from app.apps.rpg.rules.quest.arrival import quest_rewards
from app.apps.rpg.rules.quest.promises import pay_told
from tests.unit.rpg.test_quest_steps import RATS, _advance, _document, _quest, _won

TRUST = {"line": "Bran's trust", "kind": "standing", "person": "npc:bran", "by": 12}
WATCH = {"line": "the watch's good word", "kind": "standing", "group": "group:watch", "by": 9}
COIN = {"line": "5 silver", "kind": "coin", "copper": 50}
TOKEN = {"line": "a pass for the lower gate", "kind": "right",
         "thing": {"id": "item:rats-gate-token", "name": "Gate Token", "type": "token", "permit": "gate-token"}}
TALLY = {"line": "two flasks of lamp oil", "kind": "item", "quantity": 2,
         "thing": {"id": "item:rats-lamp-oil", "name": "Lamp Oil", "type": "material"}}
NEWS = {"line": "word of the smith", "kind": "knowledge", "entry": "npc:smith"}
STORY = {"line": "the cellar is quiet at last", "kind": "story"}


def _world(quest: dict[str, Any]) -> dict[str, Any]:
    document = _document(quest)
    model = document["simulation_state"]["world_model"]
    model["groups"] = {"group:watch": {"name": "The Watch"}}
    model["npcs"]["npc:smith"] = {"name": "Oda"}
    return document


def _quest_of(*promises: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {**RATS, "rewards": [row["line"] for row in promises], "promises": [dict(row) for row in promises], **more}


def _finished(quest: dict[str, Any], *last: Any) -> tuple[dict[str, Any], list[Any], str]:
    """The quest taken to its end: the document after, the last turn's changes, and what is said."""
    document, _, _ = _advance(_world(quest), [_won("creature:rat", "creature:rat")])
    after, changes, lines = _advance(document, list(last) or [CheckResolved(kind="persuade", natural=15, band="success")])
    assert _quest(after)["status"] == "completed"
    return after, changes, " ".join(lines)


def _purse(document: dict[str, Any]) -> int:
    held = Purse.read((inventory_state_of(player_state_of(document["simulation_state"])) or {}).get("currency"))
    return held.total_copper if held else 0


def _pack(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    rows = inventory_state_of(player_state_of(document["simulation_state"])).get("items") or []
    return {row.get("definition_id") or row["item_id"]: row for row in rows}


def test_every_kind_is_paid_as_what_it_is_and_told_in_its_own_words() -> None:
    after, changes, said = _finished(_quest_of(COIN, TRUST, WATCH, TOKEN, TALLY, NEWS, STORY))
    assert _purse(after) == 50 and [change.delta_copper for change in changes if change.type == "purse_changed"] == [50]
    pack = _pack(after)
    assert pack["item:rats-gate-token"]["name"] == "Gate Token" and pack["item:rats-lamp-oil"]["qty"] == 2
    assert [(row.npc_id, row.delta) for row in changes if row.type == "regard_changed"] == [("npc:bran", 12)]  # not his thanks too
    assert [(row.group_id, row.delta) for row in changes if row.type == "standing_changed"] == [("group:watch", 9)]
    assert [row.entry_id for row in changes if row.type == "entry_met"] == ["npc:smith"]
    assert "You receive 5 silver, Gate Token (a pass for the lower gate), Lamp Oil" in said
    assert "Also yours: Bran's trust, the watch's good word and word of the smith. " \
           "And in the telling only: the cellar is quiet at last." in said


def test_it_pays_once_whoever_asks_again() -> None:
    after, changes, _ = _finished(_quest_of(COIN, TRUST))
    assert _quest(after)["paid"] and quest_rewards(after["simulation_state"], _quest(after)) == ([], "")
    paid = next(change for change in changes if change.type == "quest_paid")
    with pytest.raises(ValueError):
        reduce(after, [paid])  # and the turn that would is refused whole


def test_the_end_taken_back_is_paid_again_when_it_is_reached_again() -> None:
    """Undo puts the campaign as it was before the turn: nothing of the payment stays anywhere else."""
    before, _, _ = _advance(_world(_quest_of(COIN, TRUST)), [_won("creature:rat", "creature:rat")])
    ends = [CheckResolved(kind="persuade", natural=15, band="success")]
    first, _, said = _advance(before, ends)
    second, _, again = _advance(before, ends)
    assert "paid" not in _quest(before) and first == second and said == again and _purse(second) == 50


def test_a_reward_for_one_way_is_for_that_way_alone() -> None:
    by_talk = {**COIN, "step": "report", "way": 0}
    by_word = {**TRUST, "step": "report", "way": 1}
    persuaded, changes, said = _finished(_quest_of(by_talk, by_word))
    assert _purse(persuaded) == 0 and "Bran's trust" in said and "5 silver" not in said
    assert [row.delta for row in changes if row.type == "regard_changed"] == [12]


def test_a_reward_for_one_ending_is_for_that_ending_alone() -> None:
    told = {**COIN, "ending": "tell-aldric"}
    kept = {**TOKEN, "ending": "who/keep-it"}
    ended = _quest_of(told, kept, layers=[{"id": "who"}], ended_by=["keep-it", "who/keep-it"], status="completed")
    changes, said = quest_rewards(_world(ended)["simulation_state"], ended)
    assert not [change for change in changes if change.type == "purse_changed"] and "Gate Token" in said
    ended["ended_by"] = ["tell-aldric", "who/tell-aldric"]
    changes, said = quest_rewards(_world(ended)["simulation_state"], ended)
    assert [change.delta_copper for change in changes if change.type == "purse_changed"] == [50] and "Gate Token" not in said


def test_an_end_that_pays_less_pays_its_coin_alone() -> None:
    changes, said = quest_rewards(_world(RATS)["simulation_state"], _quest_of(COIN, TRUST, TOKEN, pays="coin"))
    assert "5 silver" in said and "trust" not in said and "Token" not in said
    assert not [change for change in changes if change.type in {"regard_changed", "item_added"}]


def test_what_a_quest_teaches_is_known_when_the_world_has_written_it() -> None:
    fact = {"line": "what the beat means", "kind": "knowledge", "fact": "reward:rats:1"}
    document = _world(_quest_of(fact))
    changes, _ = quest_rewards(document["simulation_state"], _quest_of(fact))
    assert not [change for change in changes if change.type == "fact_learned"]  # the quest's own ``sets`` write it, known
    document, _ = reduce(document, [FactSet(fact_id="reward:rats:1", value=True, told="It is a heart.", source="x", known=False)])
    changes, said = quest_rewards(document["simulation_state"], _quest_of(fact))
    assert [change.fact_id for change in changes if change.type == "fact_learned"] == ["reward:rats:1"]
    assert "Also yours: what the beat means." in said


def test_nothing_is_said_of_what_the_world_no_longer_has() -> None:
    gone = {**TRUST, "person": "npc:gone", "line": "Nobody's trust"}
    changes, said = quest_rewards(_world(RATS)["simulation_state"], _quest_of(gone))
    assert "Nobody" not in said and not [change for change in changes if change.type == "regard_changed"]


def test_a_line_that_is_several_things_is_said_once() -> None:
    line = "Guild scrip, and a warm word from Bran"
    rows = [{"line": line, "kind": "coin", "copper": 50}, {**TRUST, "line": line}, {"line": line, "kind": "story"}]
    changes, said = quest_rewards(_world(RATS)["simulation_state"], _quest_of(*rows))
    assert said.count(line) == 1 and f"5 silver ({line})" in said
    assert [change.delta for change in changes if change.type == "regard_changed"] == [12]


def test_a_quest_with_no_kinds_and_a_line_with_none_pay_what_they_always_did() -> None:
    before, _, said = _finished(dict(RATS))
    assert _purse(before) == 50 and "You receive 5 silver." in said and "paid" not in _quest(before)
    mixed = _quest_of(TRUST)
    mixed["rewards"] = ["5 silver", TRUST["line"]]
    after, _, said = _finished(mixed)
    assert _purse(after) == 50 and "You receive 5 silver. Also yours: Bran's trust." in said


def test_a_sum_said_in_other_coins_is_said_once() -> None:
    _, said = quest_rewards(_world(RATS)["simulation_state"], _quest_of({**COIN, "line": "50 copper."}))
    assert "You receive 5 silver." in said and "50 copper" not in said


def test_a_line_that_is_the_things_id_is_not_read_out() -> None:
    given = {"line": "item:rats-lamp-oil", "kind": "item", "thing": TALLY["thing"]}
    _, said = quest_rewards(_world(RATS)["simulation_state"], _quest_of(given))
    assert "Lamp Oil" in said and "item:" not in said


def test_a_quest_says_what_it_pays_in_the_log() -> None:
    """The Hollowmere month: a story's quest paid 4 gold 8 silver, kept in numbers, and its log had no word of it."""
    rows = [{"quest_id": "q:1", "title": "The Seal", "status": "active", "story": True, "steps": [],
             "reward": {"xp": 320, "currency": {"gold": 4, "silver": 8, "copper": 0}}},
            {"quest_id": "q:2", "title": "Rats", "status": "active", "rewards": ["Bran's trust"], "reward": {"xp": 10}},
            {"quest_id": "q:3", "title": "Odd", "status": "active"}]
    view: dict[str, Any] = {"simulation_state": {"quest_state": {"quests": rows}}}
    _redact_quests(view, view["simulation_state"], {})
    shown = {row["quest_id"]: row.get("rewards") for row in view["simulation_state"]["quest_state"]["quests"]}
    assert shown == {"q:1": ["4 gold, 8 silver", "320 experience"], "q:2": ["Bran's trust"], "q:3": None}


def test_a_line_that_is_the_storys_is_not_told_as_pay() -> None:
    """The Hollowmere month: "It pays: a share of the purse, Public strike with evidence and Evidence withheld"."""
    lines = ["A share of the purse", "Public strike with evidence", "Evidence withheld"]
    quest = {"quest_id": "q:1", "title": "Lives Owed", "status": "active", "rewards": lines,
             "promises": [{"kind": "coin", "copper": 200, "line": lines[0]}, {"kind": "story", "line": lines[1]}]}
    view: dict[str, Any] = {"simulation_state": {"quest_state": {"quests": [quest]}}}
    _redact_quests(view, view["simulation_state"], {})
    shown = view["simulation_state"]["quest_state"]["quests"][0]["rewards"]
    assert shown == pay_told({}, quest) == [lines[0], lines[2]]  # one nobody has said the kind of is still told
    only = {**quest, "rewards": lines[1:2]}
    assert pay_told({}, only) == lines[1:2]  # nothing else to tell: better than no word of it

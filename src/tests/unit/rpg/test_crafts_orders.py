"""A piece ordered of the hero, and who knows what they can make (docs/rpg/design/professions.md, section 9)."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import copper_in
from app.apps.rpg.narration.presentation.outcome_facts import outcome_facts
from app.apps.rpg.rules import people_memory as PM
from app.apps.rpg.rules.crafts import making, orders, repute
from app.apps.rpg.rules.crafts import trades as T
from app.apps.rpg.rules.interactions.gear_cards import card as gear_card
from app.apps.rpg.rules.interactions.items import give_item
from app.apps.rpg.rules.player.requests import accept_quest
from app.apps.rpg.rules.quest.arrival import quest_rewards
from app.apps.rpg.rules.quest.progress import quest_progress
from app.apps.rpg.session.turn import plan_action
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
from tests.unit.rpg.crafts_world import CITY, FINE, KNIFE, SMITH, SWORD, balanced, forge_city, give, goods, next_day, pattern, trade


def _knows(doc: dict[str, Any], npc_id: str = SMITH, trade_id: str = "smithing") -> dict[str, Any]:
    event = repute.EVENT + trade_id
    return reduce(doc, [c.MemoryNoted(npc_id=npc_id, memory_id=PM.memory_id(1, npc_id, event), day=1, kind="saw", subject=PM.HERO,
                                      event=event, text="I saw it.", importance=4)])[0]


def _able(**more: Any) -> dict[str, Any]:
    """A hero able in smithing who knows the sword, in the city of a smith who sells it and has coin."""
    doc = goods(forge_city(**more), metal=60, timber=60)
    trade(doc, level="able", practice=50)
    pattern(doc, SWORD)
    # Her shop has an account of its own, as a shipped world's shops have (world-economy.md, 4): its coin is the city's.
    simulation = doc["simulation_state"]
    simulation["world_model"]["providers"][SMITH]["service_kinds"].append("shop_goods")
    book = simulation["world_economy"]
    book["households"][f"households:{CITY}"]["cash"] -= 20_000
    book["holders"][SMITH] = {"cash": 20_000}
    return doc


def _sim(doc: dict[str, Any]) -> dict[str, Any]:
    return doc["simulation_state"]


def _turn(doc: dict[str, Any], **more: Any) -> tuple[dict[str, Any], list[Any]]:
    changes, _ = orders.turn(_sim(doc), **more)
    return reduce(doc, changes)[0], changes


def _order(doc: dict[str, Any]) -> dict[str, Any]:
    return next((row for row in _sim(doc)["quest_state"]["quests"] if row.get("source") == orders.SOURCE), {})


def _offered() -> dict[str, Any]:
    doc, changes = _turn(_knows(_able()))
    assert [change.type for change in changes] == ["quest_offered", "order_marked"]
    return doc


def _taken() -> dict[str, Any]:
    doc = _offered()
    done = accept_quest(_sim(doc), _order(doc)["quest_id"])
    assert not done.refused, done.lines
    return reduce(doc, done.changes)[0]


def _made(doc: dict[str, Any], turn_key: str = "1") -> tuple[dict[str, Any], list[Any]]:
    asked = making.craft(_sim(doc), SWORD, turn_key=turn_key)
    done = making.craft(_sim(doc), SWORD, turn_key=turn_key, agreed=asked.asks[0]["agreed"])
    assert not done.refused, done.lines
    return reduce(doc, done.changes)[0], done.changes


def _pack(doc: dict[str, Any], definition_id: str = SWORD) -> list[dict[str, Any]]:
    return [row for row in _sim(doc)["player_state"]["inventory_state"]["items"] if row.get("definition_id") == definition_id]


def _good(doc: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The sword made well enough for the order: the campaign, and the order's own row."""
    for key in range(1, 40):
        after, changes = _made(doc, str(key))
        added = next(change for change in changes if change.type == "item_added")
        if added.gear["rarity"] == "uncommon":
            return after, next(row for row in _pack(after) if row.get("made_for"))
    raise AssertionError("no sword came out as meant")


def _progress(doc: dict[str, Any], applied: list[Any]) -> list[Any]:
    return quest_progress(_sim(doc), applied, lambda quest: quest_rewards(_sim(doc), quest))[0]


def _holder_cash(doc: dict[str, Any]) -> int:
    return B.cash_of(_sim(doc)["world_economy"], _order(doc)["order"]["holder"])


# --- Offered --------------------------------------------------------------------------------------------------------

def test_a_keeper_who_knows_orders_a_piece_and_a_stranger_nothing() -> None:
    doc = _able()
    assert orders.turn(_sim(doc)) == ([], [])  # able, and a stranger to the shop
    doc = _offered()
    row = _order(doc)["order"]
    assert (row["shopkeeper"], row["market"], row["definition"], row["rarity"]) == (SMITH, CITY, SWORD, "uncommon")
    assert _order(doc)["deadline_hours"] == 14 * 24
    worth = row["price"] * 1000 // orders.PAID_K
    assert worth > 0 and row["price"] <= _holder_cash(doc)
    assert orders.turn(_sim(doc)) == ([], [])  # one in the world at a time


def test_a_learner_is_ordered_nothing_and_neither_is_one_nobody_sees() -> None:
    doc = _knows(_able())
    assert orders.turn(_sim(doc), offering=False) == ([], [])
    trade(doc, level="learning", practice=10)
    assert orders.turn(_sim(doc)) == ([], [])


def test_what_is_ordered_can_be_made_by_the_hero_or_learned_there() -> None:
    doc = _knows(_able(sells=(SWORD,), level="learning"))
    _sim(doc)["crafts"]["patterns"].clear()
    assert orders.turn(_sim(doc)) == ([], [])  # nobody here could teach it
    doc = _knows(_able(sells=(SWORD, FINE)))
    trade(doc, level="master", practice=200, master_met=SMITH, masterpiece=FINE)
    doc, _ = _turn(doc)
    assert _order(doc)["order"]["definition"] == FINE and _order(doc)["order"]["rarity"] == "rare"  # Brenna teaches it


def test_an_offer_nobody_takes_lapses_and_uses_up_the_week() -> None:
    """Scenario 34."""
    doc = _offered()
    later, changes = _turn(next_day(doc))
    assert [(change.type, getattr(change, "status", "")) for change in changes] == [("quest_status_changed", "expired")]
    for day in range(2, 7):
        assert orders.turn(_sim(next_day(later, 1440 * (day - 1)))) == ([], [])
    assert orders.turn(_sim(next_day(later, 1440 * 6)))[0]  # no thirty days


def test_a_second_town_waits_for_the_first_ones_order() -> None:
    """Scenario 35: one order in the whole world, and a week for each settlement."""
    doc = _offered()
    assert not orders._may_offer(_sim(doc), "location:elsewhere", 100)
    doc, _ = _turn(next_day(doc))
    today = _order(doc)["order"]["day"] + 1
    assert orders._may_offer(_sim(doc), "location:elsewhere", today) and not orders._may_offer(_sim(doc), CITY, today)


# --- Taken, made and paid ---------------------------------------------------------------------------------------------

def test_the_made_piece_is_paid_and_a_bought_one_is_a_gift() -> None:
    """Scenario 13."""
    doc = _offered()
    price, had = _order(doc)["order"]["price"], _holder_cash(doc)
    doc = _taken()
    assert _holder_cash(doc) == had - price and balanced(doc)
    bought = give(doc, SWORD)
    doc, own = _good(doc)
    quest = _order(doc)
    assert own["item_id"].endswith("!" + quest["quest_id"]) and own["item_id"] != bought and own["qty"] == 1
    assert len(_pack(doc)) == 2  # they lie apart
    assert gear_card(_sim(doc), own)["made_for"] == "Brenna"
    assert "made_for" not in gear_card(_sim(doc), next(row for row in _pack(doc) if row["item_id"] == bought))

    gift = give_item(_sim(doc), bought, SMITH)
    given = reduce(doc, gift.changes)[0]
    assert not _progress(given, gift.changes)
    handed = give_item(_sim(doc), own["item_id"], SMITH)
    after = reduce(doc, handed.changes)[0]
    before = copper_in(_sim(after)["player_state"]["currency"])
    paid = reduce(after, _progress(after, handed.changes))[0]
    assert _order(paid)["status"] == "completed"
    assert copper_in(_sim(paid)["player_state"]["currency"]) == before + price and balanced(paid)
    contract = _sim(paid)["world_economy"]["contracts"][quest["order"]["contract"]]
    assert contract["state"] == "delivered" and B.cash_of(_sim(paid)["world_economy"], quest["order"]["contract"]) == 0


def test_one_piece_is_the_orders_and_a_second_is_the_heros_own() -> None:
    doc, own = _good(_taken())
    doc, _ = _made(doc, "77")
    assert [row["item_id"] for row in _pack(doc) if row.get("made_for")] == [own["item_id"]]


def test_a_rougher_piece_is_not_what_was_ordered() -> None:
    doc = _taken()
    order = _order(doc)["order"]
    added = next(change for change in _made(doc)[1] if change.type == "item_added")
    rough = added.model_copy(update={"gear": {**added.gear, "rarity": "common"}, "item_id": "item:rough", "fields": {}})
    assert orders.bound(_sim(doc), rough) == [rough]
    fine = rough.model_copy(update={"gear": {**added.gear, "rarity": "rare"}, "quantity": 3})
    one, rest = orders.bound(_sim(doc), fine)
    assert (one.quantity, rest.quantity) == (1, 2) and one.fields["made_for"] and order["definition"] == one.definition_id


def test_the_mark_stays_when_the_piece_is_improved_dropped_and_locked_away() -> None:
    from app.apps.rpg.foundation.state.reduce_law import _as_added
    from app.apps.rpg.rules.interactions.improving import made_better
    from app.apps.rpg.rules.interactions.items import drop_item, pick_up

    doc = _taken()
    quest_id = _order(doc)["quest_id"]
    row = next(one for one in _pack(doc) if one["item_id"] == give(doc, SWORD, level=12)) if _pack(doc) else None
    item_id = give(doc, SWORD, level=12) if row is None else row["item_id"]
    row = next(one for one in _pack(doc) if one["item_id"] == item_id)
    row.update(item_id=orders.marked(item_id, quest_id), made_for=quest_id)
    assert _as_added(row)["item_id"].endswith("!" + quest_id)
    assert "!" not in _as_added({**row, "item_id": f"{item_id}!act:1", "act_id": "act:1"})["item_id"]
    better = made_better(_sim(doc), row["item_id"], row["gear"])
    assert better.change.new_item_id.endswith("!" + quest_id)
    doc = reduce(doc, [better.change])[0]
    doc = reduce(doc, drop_item(_sim(doc), better.change.new_item_id).changes)[0]
    assert not _pack(doc)
    doc = reduce(doc, pick_up(_sim(doc), better.change.new_item_id).changes)[0]
    (back,) = _pack(doc)
    assert back["made_for"] == quest_id and back["item_id"].endswith("!" + quest_id)
    assert orders.for_whom(_sim(doc), back) == "Brenna"


def _give(doc: dict[str, Any], item_id: str, *, reason: str = "", agreed: tuple[str, ...] = ()) -> Any:
    reading = IntentCandidate(family="give", target_id=item_id, target_kind="item", second_target_id=SMITH, confidence=1.0,
                              slots=ReadingSlots(), reason=reason)
    planned = plan_action(reading)
    return resolve_turn(planned.model_copy(update={"agreed": agreed}), doc, "I give it to Brenna")


def test_a_line_means_the_orders_piece_and_another_is_asked_about() -> None:
    doc = _taken()
    bought = give(doc, SWORD)
    asked = _give(doc, bought)
    assert asked.refused and asked.lines[0] == orders.NOT_IT
    (card,) = asked.choices
    assert card.action["family"] == "give" and card.action["second_target_id"] == SMITH
    assert card.action["agreed"] == [f"unmarked:{bought}"]
    assert not _give(doc, bought, reason="card", agreed=tuple(card.action["agreed"])).refused
    doc, own = _good(doc)
    handed = _give(doc, bought)
    assert not handed.refused and any(getattr(change, "item_id", "") == own["item_id"] for change in handed.changes)
    assert _give(doc, bought, reason="card").refused  # a card names the very one


# --- Ended without it -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("status", ["failed", "abandoned"])
def test_an_order_the_hero_let_down_gives_the_coin_back_and_the_town_waits(status: str) -> None:
    """Scenario 17: wherever the hero is, and for thirty days."""
    doc = _taken()
    order = _order(doc)["order"]
    had = _holder_cash(doc)
    doc = next_day(reduce(doc, [c.QuestStatusChanged(quest_id=_order(doc)["quest_id"], status=status)])[0], 1440 * 14)
    _sim(doc)["player_state"]["location_id"] = "location:far"
    doc, changes = _turn(doc)
    assert [change.type for change in changes] == ["contract_settled", "order_marked"]
    assert _holder_cash(doc) == had + order["price"] and balanced(doc)
    assert orders.turn(_sim(doc))[0] == []  # settled once
    today = order["day"] + 14
    assert not orders._may_offer(_sim(doc), CITY, today + 29) and orders._may_offer(_sim(doc), CITY, today + 30)


def test_a_shop_without_the_coin_ends_the_offer_and_nobody_is_blamed() -> None:
    """Scenario 42."""
    doc = _offered()
    quest, holder = _order(doc), _order(doc)["order"]["holder"]
    _sim(doc)["world_economy"][B.HOLDERS][holder]["cash"] = 0
    done = accept_quest(_sim(doc), quest["quest_id"])
    assert not done.refused and [change.status for change in done.changes] == ["expired"]
    assert "can't pay" in done.lines[0]
    promised = c.MemoryNoted(npc_id=SMITH, memory_id="m:1", day=1, kind="promised", subject=quest["quest_id"],
                             text="The hero promised to make it.", importance=3, status="open")
    doc = reduce(doc, [promised, *done.changes])[0]
    settled = [change for change in PM.witnessed(_sim(doc), done.changes, revision=5) if change.kind == "promised"]
    assert [change.status for change in settled] == ["void"]
    doc = reduce(doc, settled)[0]
    assert any("came to nothing" in line for line in PM.recall(_sim(doc), SMITH, [quest["quest_id"]]))
    assert orders._may_offer(_sim(doc), CITY, quest["order"]["day"] + 7)  # the week, no thirty days


def test_the_shopkeepers_death_ends_it_and_the_shop_has_its_coin_back() -> None:
    doc = _taken()
    order, had = _order(doc)["order"], _holder_cash(doc)
    _sim(doc)["world_model"]["npcs"][SMITH]["dead"] = True
    assert not _progress(doc, [])  # it can't be done without them, and that is no failure of the hero's
    doc, changes = _turn(next_day(doc, 1440 * 9), offering=False)
    assert [change.type for change in changes] == ["quest_status_changed", "contract_settled"]
    assert _order(doc)["status"] == "expired" and _holder_cash(doc) == had + order["price"]
    assert "broken" not in _sim(doc)["crafts"]["orders"][CITY] and orders.turn(_sim(doc)) == ([], [])


def test_an_order_is_taken_where_it_was_made(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.economy import market_trade

    doc = _offered()
    monkeypatch.setattr(market_trade, "market_here", lambda simulation: "location:elsewhere")
    done = accept_quest(_sim(doc), _order(doc)["quest_id"])
    assert done.refused and not done.changes and "in person" in done.lines[0]


# --- Who knows --------------------------------------------------------------------------------------------------------

def _crafts_noted(doc: dict[str, Any], changes: list[Any], seen: dict[str, Any] | None = None) -> list[tuple[str, str]]:
    return [(change.npc_id, change.event) for change in PM.witnessed(_sim(doc), changes, revision=9, seen=seen)
            if change.event.startswith(repute.EVENT)]


def test_a_shop_that_is_sold_a_piece_such_as_the_hero_makes_remembers_it() -> None:
    """Scenario 36."""
    from app.apps.rpg.rules.economy.trade import sell

    doc = _able()
    item_id = give(doc, SWORD)
    changes = list(sell(_sim(doc), item_id, SMITH).changes)
    assert any(change.type == "trade_remembered" for change in changes)
    assert not _crafts_noted(doc, changes)  # one never made by the hero tells nobody anything
    _sim(doc)["crafts"].setdefault("made", {})[SWORD] = 0
    after = reduce(doc, changes)[0]
    assert _crafts_noted(after, changes) == [(SMITH, "craft:smithing")]
    after = reduce(after, PM.witnessed(_sim(after), changes, revision=9))[0]
    assert repute.knows_craft(_sim(after), SMITH, "smithing") and orders.turn(_sim(after))[0]
    assert not _crafts_noted(after, changes)  # they know it already


def test_who_sees_a_good_piece_made_who_is_given_one_and_who_taught_remember() -> None:
    doc = _able()
    after, changes = _made(doc)
    added = next(change for change in changes if change.type == "item_added")
    noted = _crafts_noted(after, changes)
    assert noted == ([(SMITH, "craft:smithing")] if added.gear["rarity"] != "common" else [])
    hands = [change for change in changes if change.type != "hands_used"]
    assert not _crafts_noted(after, hands)
    gift = [c.ItemRemoved(item_id="x", quantity=1, to_npc=SMITH, definition_id=SWORD)]
    assert _crafts_noted(after, gift) == [(SMITH, "craft:smithing")]
    lesson = T.practised(_sim(doc), "smithing", 4, lesson=True, teacher=SMITH).change
    assert _crafts_noted(doc, [lesson]) == [(SMITH, "craft:smithing")]
    trade(doc, level="learning", practice=5)
    assert not _crafts_noted(doc, [lesson, *gift])  # a learner is known for nothing yet


def _master_change(doc: dict[str, Any]) -> Any:
    trade(doc, level="able", practice=199, master_met=SMITH)
    return T.practised(_sim(doc), "smithing", 5, masterpiece=FINE).change


def _words(doc: dict[str, Any], *, watched: bool) -> dict[str, Any]:
    from app.apps.rpg.rules.word.deeds import deeds

    change = _master_change(doc)
    assert change.reached == "master"
    after = reduce(doc, [change])[0]
    _sim(after).setdefault("dialogue", {})["knows_hero_name"] = [SMITH]  # who saw it knows the name, so the word has it
    return reduce(after, deeds(_sim(after), [change], revision=3, seen=_seen(after, watched))[0])[0]


def _seen(doc: dict[str, Any], watched: bool) -> dict[str, Any]:
    from app.apps.rpg.rules.word.deeds import presence

    seen = presence(_sim(doc))
    return seen if watched else {**seen, "awake": []}


def test_the_word_of_a_masters_piece_reaches_a_shop_that_never_saw_one() -> None:
    """Scenario 43."""
    from app.apps.rpg.rules.word import records
    from app.apps.rpg.foundation.state import word_book as S
    from app.apps.rpg.rules.word.telling import line, telling

    doc = _words(_able(sells=(SWORD, FINE)), watched=True)
    made = {key: row for key, row in S.words(_sim(doc)).items() if row.get("act") == "mastered"}
    assert len(made) == 1
    (word_id, row), = made.items()
    day = records.day_of(_sim(doc))
    assert "made a master's piece" in line(_sim(doc), row, telling(row, CITY, day), settlement=CITY, day=day)
    told = repute.told_here(_sim(doc), "smithing")
    assert not repute.told_here(_sim(doc), "tailoring")
    assert told, f"the word is not told here: {word_id} {row}"
    changes, _ = orders.turn(_sim(doc), revision=4)
    assert [change.type for change in changes] == ["quest_offered", "order_marked", "memory_noted"]
    later = next_day(reduce(doc, changes)[0], 1440 * 365)
    S.words(_sim(later)).clear()
    assert repute.knows_craft(_sim(later), SMITH, "smithing")


# --- Told -------------------------------------------------------------------------------------------------------------

def test_the_outcome_card_states_a_pattern_a_level_and_a_trade_given_up() -> None:
    doc = _able()
    change = _master_change(doc)
    facts = outcome_facts([change, c.PatternLearned(definition_id=FINE, how="taught", source=SMITH, at=0),
                           c.TradeLeft(trade="smithing"),
                           c.ItemRemoved(item_id="x!quest:order:a:b:1", quantity=1, to_npc=SMITH, definition_id=SWORD)], doc)
    assert [fact.kind for fact in facts] == ["craft", "craft", "craft", "item"]
    assert facts[0].text.startswith("Master in ") and facts[1].text == "You can make now: Bright Sword"
    assert facts[3].text == "-Keen Sword" and KNIFE not in facts[2].text

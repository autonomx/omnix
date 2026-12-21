"""People's goods and the fence (docs/rpg/design/undertakings.md, section 5; Q-720): a haul is a stall's goods kept
by the thief, sold on at a third to a stall that asks nothing; what one person can keep is bounded."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import homes_book
from app.apps.rpg.rules.crime.chest import stall_of
from app.apps.rpg.rules.crime.others import HAUL_MOST, stock_at
from app.apps.rpg.rules.economy import market_trade
from app.apps.rpg.rules.homes import goods_of, room_for
from app.apps.rpg.rules.undertakings.kinds import fence, talk
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import _steps, _talked
from tests.unit.rpg.test_undertakings_law import ELARA, _apply, _document, _sim

HOUSEHOLDS = f"households:{SQUARE}"


def _holding(units: int) -> dict:
    stall = stall_of(_sim(_document()), SQUARE)
    _, definition, _ = stock_at(_sim(_document()), stall)
    return _apply(_document(), [c.GoodsHeld(npc_id=ELARA, group=definition, delta=units, why="haul", day=1)])


def test_a_stall_s_largest_stock_is_the_haul_and_a_person_keeps_only_so_much() -> None:
    simulation = _sim(_document())
    stall = stall_of(simulation, SQUARE)
    market, definition, units = stock_at(simulation, stall)
    assert market == SQUARE and 0 < units <= HAUL_MOST
    after = _sim(_holding(units))
    assert goods_of(after, ELARA) == {definition: units}
    assert room_for(after, ELARA, definition) == homes_book.UNITS_MOST - units
    document = _holding(units)
    document = _apply(document, [c.GoodsHeld(npc_id=ELARA, group=f"goods:{n}", delta=1, why="haul", day=1)
                                 for n in range(homes_book.GROUPS_MOST - 1)])
    assert room_for(_sim(document), ELARA, "goods:another") == 0  # three kinds at most
    with pytest.raises(homes_book.HomesRefused):
        homes_book.apply(_sim(document)["homes"], c.GoodsHeld(npc_id=ELARA, group=definition, delta=-99,
                                                                why="fenced", day=2))


def test_the_fence_buys_at_a_third_into_its_stock_and_pays_the_household(monkeypatch) -> None:
    monkeypatch.setattr(talk, "talks", _steps)
    document = _holding(3)
    trouble = {"id": "trouble:1:short", "who": ELARA, "kind": "short", "about": "", "sum": 1,
               "cause": {"from": "ordinary"}, "since": 1}
    document = _apply(document, [c.TroubleBegan(trouble=trouble)])
    simulation = _sim(document)
    assert fence.takes(simulation, trouble)
    [trade] = fence.means(simulation, ELARA, SQUARE)
    definition, [keeper] = trade
    assert keeper != ELARA
    record = fence.begun(simulation, npc_id=ELARA, trouble=trouble, settlement=SQUARE, day=2, trade=trade,
                         undertaking_id="undertaking:2:0")
    stall = stall_of(simulation, SQUARE)
    each = max(1, market_trade.ask_for(simulation, stall, definition, 1, 0) // fence.SHARE)
    changes = fence.settled(simulation, _talked(record), 3)
    assert [change.how for change in changes if isinstance(change, c.TroubleSettled)] == ["paid"]
    book = market_trade.book_of(simulation)
    before_stock = book["holders"][stall]["counts"][SQUARE][definition]
    before_cash = simulation["world_economy"]["households"][HOUSEHOLDS]["cash"]
    after = _sim(_apply(document, [c.UndertakingBegan(undertaking=record), *changes]))
    assert goods_of(after, ELARA) == {}
    assert market_trade.book_of(after)["holders"][stall]["counts"][SQUARE][definition] == before_stock + 3
    assert after["world_economy"]["households"][HOUSEHOLDS]["cash"] == before_cash + 3 * each
    assert fence.means(after, ELARA, SQUARE) == []  # nothing left to sell

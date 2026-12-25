"""What the review of the lives branch's last commits found (organize, rob, homes, fence, smuggle): a home is never
moved where the part has no room, goods are priced at the stall's own market, work stays in the town left behind, the
new town pays only where its households are kept, a robbed caravan is counted lost, and partners are people
undertakings may take."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import coin_book, homes_book
from app.apps.rpg.foundation.state import broker_record as broker_state
from app.apps.rpg.rules.crime.chest import stall_of
from app.apps.rpg.rules import economy_figures as F
from app.apps.rpg.rules.economy import caravans, market_trade, quotes
from app.apps.rpg.rules.occupation import JOB_NAMES, work_of
from app.apps.rpg.rules.undertakings import people as P
from app.apps.rpg.rules.undertakings import troubles
from app.apps.rpg.rules.undertakings.kinds import organize, relocate
from app.apps.rpg.foundation.state.settlements import settlement_of
from tests.unit.rpg.test_aspirations_getting_there import BRINDLE
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import VALECOURT
from tests.unit.rpg.test_undertakings_law import ELARA, MIRI, _apply, _document, _sim
from tests.unit.rpg.test_undertakings_rob import CARAVAN, _road


def _moved(to: str) -> dict:
    simulation = copy.deepcopy(_sim(_document()))
    simulation["homes"] = {"goods": {}, "living": {ELARA: {"settlement": to, "since": 3, "from": SQUARE}}}
    return simulation


def test_nobody_moves_when_the_part_has_no_room_or_a_broker_s_floor_needs_them(monkeypatch) -> None:
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 0)
    simulation = _sim(_document())
    assert relocate.may_leave(simulation, ELARA, SQUARE, 40)
    monkeypatch.setattr(broker_state, "worker_of", lambda _s, npc: ("broker:x", {}) if npc == ELARA else ("", {}))
    assert not relocate.may_leave(simulation, ELARA, SQUARE, 40)
    monkeypatch.undo()
    monkeypatch.setattr(relocate, "ADULTS_LEAST", 0)
    monkeypatch.setattr(homes_book, "LIVING_MOST", 0)
    assert not relocate.may_leave(simulation, ELARA, SQUARE, 40)


def test_a_robbed_caravan_is_forgotten_when_any_lost_one_is() -> None:
    assert coin_book.LOSSES_KEPT_DAYS == F.WILL_MEMORY_DAYS
    assert coin_book.LEDGER_TRIPS == caravans.TRIPS


def test_goods_are_priced_at_the_stall_s_own_market_at_its_full_asking_price() -> None:
    simulation = _sim(_document())
    far = stall_of(simulation, VALECOURT)
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    for definition in sorted(model.get("goods") or {}):
        assert market_trade.asking_at(simulation, far, VALECOURT, definition, 1) == quotes.hero_buys(
            model, book, VALECOURT, definition, far, 1, F.K)


def test_work_in_the_town_they_left_is_left_behind() -> None:
    simulation = _sim(_document())
    world = simulation["world_model"]
    place = next(row for row in sorted(world["locations"]) if settlement_of(world, row) == SQUARE and row != SQUARE)
    simulation = _moved(VALECOURT)
    simulation["jobs"] = {ELARA: {"what": sorted(JOB_NAMES)[0], "where": place, "hours": [8, 16], "since": 1}}
    assert work_of(simulation, ELARA) is None
    simulation["homes"] = {"goods": {}, "living": {}}
    assert work_of(simulation, ELARA) is not None


def test_the_new_town_pays_only_where_its_households_are_kept() -> None:
    assert market_trade.household_of_person(_moved(VALECOURT), ELARA, "sink:x") == f"households:{VALECOURT}"
    assert market_trade.household_of_person(_moved("location:nowhere"), ELARA, "sink:x") == "sink:x"


def test_a_robbed_caravan_is_counted_lost_in_the_ledger() -> None:
    document = _road(guards=0)
    after = _sim(_apply(document, [c.CaravanRobbed(caravan_id=CARAVAN, to=f"households:{SQUARE}", day=3)]))
    assert after["world_economy"]["ledger"]["caravans"]["caravan_lost"] == 1


def test_petitioners_and_the_farewell_are_people_undertakings_may_take(monkeypatch) -> None:
    monkeypatch.setattr(organize, "issue_of", lambda *_: "scarcity")
    monkeypatch.setattr(troubles, "open_of", lambda *_: [{}])
    simulation = _sim(_document())
    assert MIRI not in organize._grieved(simulation, SQUARE, "scarcity")  # one undertakings never take
    assert MIRI not in relocate._closest(simulation, ELARA, P.residents(simulation)[SQUARE])
    assert BRINDLE in organize._grieved(simulation, SQUARE, "scarcity")
    assert BRINDLE in relocate._closest(simulation, ELARA, P.residents(simulation)[SQUARE])
    monkeypatch.setattr(P, "never_picked", lambda *_a, **_k: {BRINDLE})
    assert BRINDLE not in organize._grieved(simulation, SQUARE, "scarcity")
    assert BRINDLE not in relocate._closest(simulation, ELARA, P.residents(simulation)[SQUARE])

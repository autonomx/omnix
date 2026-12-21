"""``rob`` (docs/rpg/design/undertakings.md, section 5, Q-718): two set upon a caravan on a road through their region;
its purse goes to the leader's household, its load is lost, its owner is warier of the road."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.economy import markets
from app.apps.rpg.rules.undertakings import bent
from app.apps.rpg.rules.undertakings.kinds import rob, talk
from tests.unit.rpg.test_aspirations_getting_there import _character
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_finding_out import _steps, _talked
from tests.unit.rpg.test_undertakings_law import ELARA, _apply, _document, _sim

ROUTE, CARAVAN, HOUSEHOLDS = "route:x", "caravan:x", f"households:{SQUARE}"


def _road(guards: int = 0) -> dict:
    document = _document()
    simulation = _sim(document)
    simulation["world_model"].setdefault(markets.ECONOMY, {})["routes"] = {ROUTE: {"regions": ["region:starfall-march"]}}
    return _apply(document, [c.EconomyAdvanced(from_day=1, to_day=1, caravans={CARAVAN: {
        "cash": guards, "owner": "holder:x", "route": ROUTE, "state": "travelling", "guards": guards,
        "loss_day": None}})])


def test_a_caravan_through_their_region_is_a_mark_and_one_greedy_neighbour_comes_along(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(greed=5))
    simulation = _sim(_road())
    assert rob.marks(simulation, SQUARE) == [CARAVAN]
    [(caravan, [along])] = rob.means(simulation, ELARA, SQUARE)
    assert caravan == CARAVAN and along != ELARA
    monkeypatch.setattr(bent, "character_of", _character(greed=3))
    assert rob.means(simulation, ELARA, SQUARE) == []  # nobody greedy enough to come


def test_robbed_its_purse_goes_to_their_household_and_the_load_is_lost_or_they_are_driven_off(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(greed=5))
    monkeypatch.setattr(talk, "talks", _steps)
    document = _road(guards=6)
    simulation = _sim(document)
    trouble = {"id": "trouble:1:short", "who": ELARA, "kind": "short", "about": "", "sum": 4,
               "cause": {"from": "ordinary"}, "since": 1}
    document = _apply(document, [c.TroubleBegan(trouble=trouble)])
    [trade] = rob.means(_sim(document), ELARA, SQUARE)
    record = rob.begun(_sim(document), npc_id=ELARA, trouble=trouble, settlement=SQUARE, day=2, trade=trade,
                       undertaking_id="undertaking:2:0")
    monkeypatch.setattr(talk, "roll", lambda *_: 0)
    changes = rob.settled(_sim(document), _talked(record), 3)
    [robbed] = [change for change in changes if isinstance(change, c.CaravanRobbed)]
    assert (robbed.caravan_id, robbed.to) == (CARAVAN, HOUSEHOLDS)
    assert [change.how for change in changes if isinstance(change, c.TroubleSettled)] == ["paid"]
    before = simulation["world_economy"]["households"][HOUSEHOLDS]["cash"]
    after = _sim(_apply(document, [c.UndertakingBegan(undertaking=record), *changes]))
    row = after["world_economy"]["caravans"][CARAVAN]
    assert (row["state"], row["cash"], row["robbed"]) == ("lost", 0, True)
    assert after["world_economy"]["households"][HOUSEHOLDS]["cash"] == before + 6
    assert after["world_economy"]["counters"]["losses"]["holder:x|route:x"] == [3]
    monkeypatch.setattr(talk, "roll", lambda *_: rob.ROBBED_IN - rob.GUARDED_LESS)  # guarded: just too strong
    assert [change.type for change in rob.settled(_sim(document), _talked(record), 3)][0] == "undertaking_settled"

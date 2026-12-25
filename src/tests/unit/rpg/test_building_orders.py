"""A building of the hero's own (docs/rpg/design/building-and-places.md, sections 6.5 and 8): asking for a plot, ordering
it, the midnight it stands there with its holding, and having it taken down."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B, places_book as P
from app.apps.rpg.rules.economy import property as own, works as W
from app.apps.rpg.rules.places import clearing, grounds, orders as O, plots, raising, serving
from app.apps.rpg.rules import whose_place
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_dealings import _rich
from tests.unit.rpg.test_building_told import _there
from app.apps.rpg.foundation.state.settlements import settlement_at

RICH = 90_000
LOTS = [(3, "by the Rusty Flagon"), (7, "by the mill")]


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


def _asking(place: str = w.HALL) -> dict:
    """The hero with coin, in a settlement where somebody answers for its plots."""
    return w.at_minute(_there(_rich(w.document(), RICH), place), 12 * w.DAY + 600)


def _act(doc: dict, target: str, *, lots=LOTS, **more) -> tuple[dict, object]:
    done = O.act(w.sim(doc), target, lots=lots, minute=12 * w.DAY + 600, **more)
    after = w.made(doc, *done.changes)
    assert w.balanced(after)
    return after, done


def _money(doc: dict, kind: str = "house") -> str:
    plot, cost, _ = O.costs(w.sim(doc), kind, w.TOWN)
    return f"{plot + cost} copper"


def _ordered(kind: str = "house", lots=LOTS, **more) -> tuple[dict, str]:
    doc = _asking()
    plot = plots.free(w.sim(doc), w.TOWN, lots)[0]
    doc, done = _act(doc, f"{O.OF_KIND[kind]}{plot.id}", lots=lots, money=_money(doc, kind), **more)
    assert not done.refused, done.lines
    key = next(key for key, row in w.works(doc).items() if row["kind"] == W.BUILD)
    return doc, key


def _done(doc: dict, key: str, day: int = 14) -> tuple[dict, list, list[str]]:
    """The work's hours all given, and the midnight it closes at."""
    doc, _, _ = w.day_passed(doc, day - 1)
    _give_all(doc, key)
    return w.day_passed(doc, day)


def _give_all(doc: dict, key: str) -> None:
    row = w.works(doc)[key]
    if row["state"] == W.OPEN:
        w.sim(doc)["world_economy"]["works"][key] = {
            **row, "brought": dict(row["needs"]["goods"]), "done": row["needs"]["hands"]}


def test_the_choices_are_there_only_where_somebody_answers() -> None:
    doc = _asking()
    here = [target for target, _ in O.choices(w.sim(doc), LOTS)]
    assert here[0] == f"{O.ASK}{w.TOWN}" and f"{O.OF_KIND['house']}3" in here
    assert not O.choices(w.sim(_there(doc, w.GROVE)), LOTS)


def test_asking_is_answered_with_plots_and_prices() -> None:
    _, done = _act(_asking(), f"{O.ASK}{w.TOWN}")
    assert not done.refused and not done.changes
    assert "by the Rusty Flagon" in done.lines[0] and "a house" in done.lines[1]


def test_an_order_without_a_sum_changes_nothing() -> None:
    doc = _asking()
    _, done = _act(doc, f"{O.OF_KIND['house']}3")
    assert done.refused and not done.changes and "at the most" in done.lines[0] and len(done.cards) == 2


def test_an_order_takes_the_plots_price_and_the_first_share() -> None:
    doc = _asking()
    plot, _, least = O.costs(w.sim(doc), "house", w.TOWN)
    before = w.book(doc)
    after, done = _act(doc, f"{O.OF_KIND['house']}3", money=f"{least} copper", named=("Hearthstead", "Low and warm."))
    key, row = next((key, row) for key, row in w.works(after).items() if row["kind"] == W.BUILD)
    assert row["lot"] == 3 and row["what"] == "Hearthstead" and row["for"] == B.HERO and row["cash"] == least - plot
    assert plots.held_lots(w.sim(after)) == {w.TOWN: [3]} and before is not w.book(after)
    _, again = _act(after, f"{O.OF_KIND['house']}7", money=_money(doc))
    assert again.refused and "being" in again.lines[0] or "having" in again.lines[0]
    assert key.startswith(B.WORK_PREFIX)


def test_a_building_done_is_a_place_with_its_holding_and_word_of_it() -> None:
    doc, key = _ordered(named=("Hearthstead", "Low and warm."))
    after, changes, lines = _done(doc, key)
    place = f"{P.BUILT_PREFIX}{w.TOWN}:1"
    row = w.sim(after)["world_model"]["locations"][place]
    assert row["name"] == "Hearthstead" and row["description"] == "Low and warm." and row["owner_id"] == "player"
    assert row["built"] == {"day": 14, "work": key, "lot": 3, "kind": "house"}
    held, holding = own.holding_at(w.sim(after), place)
    assert held and holding["state"] == own.HELD
    assert settlement_at(w.sim(after), place) == w.TOWN and whose_place.is_building(w.sim(after), place)
    assert any("Hearthstead is finished" in line for line in lines)
    told = [change.word for change in changes if isinstance(change, c.WordMade)]
    assert [word["act"] for word in told] == ["built"] and told[0]["place"] == place
    assert w.balanced(after)


def test_two_done_on_one_midnight_take_the_numbers_of_their_works_order_and_names_of_their_own() -> None:
    doc, first = _ordered(named=("Home", ""))
    doc, done = _act(doc, f"{O.OF_KIND['workshop']}7", money=_money(doc, "workshop"), named=("Home", ""))
    assert not done.refused, done.lines
    second = sorted(set(w.works(doc)) - {first})[-1]
    doc, _, _ = w.day_passed(doc, 13)
    _give_all(doc, second)
    after, _, _ = _done(doc, first, 14)
    raised = w.sim(after)["place_works"]["raised"]
    names = [w.sim(after)["world_model"]["locations"][place]["name"] for place in sorted(raised)]
    assert sorted(raised) == [f"{P.BUILT_PREFIX}{w.TOWN}:1", f"{P.BUILT_PREFIX}{w.TOWN}:2"] and names == ["Home", "Home, 2"]


def test_a_name_makes_a_building_neither_a_shrine_nor_a_council_house() -> None:
    doc, key = _ordered(named=("The Temple Town Hall", ""))
    after, _, _ = _done(doc, key)
    place = f"{P.BUILT_PREFIX}{w.TOWN}:1"
    kinds = serving.kinds_in(w.sim(after), w.TOWN)
    assert place not in kinds[serving.COUNCIL] and place not in kinds[serving.WORSHIP]
    assert raising.built_of(w.sim(after), place)["kind"] == "house"


def test_a_hamlets_plots_run_out() -> None:
    doc = _asking()
    room = plots.left(w.sim(doc), w.TOWN)
    doc, _ = _ordered()
    assert plots.left(w.sim(doc), w.TOWN) == room - 1


def test_plots_by_the_same_landmark_are_told_apart() -> None:
    lots = [(0, "by the inn"), (1, "by the inn"), (2, "on the green")]
    said = [plot.where for plot in plots.free(w.sim(_asking()), w.TOWN, lots)]
    assert said == ["by the inn (the first)", "by the inn (the second)", "on the green"][:len(said)] and len(said) > 1


def _taken_down(leave: str = "") -> tuple[dict, str, str]:
    doc, key = _ordered(named=("Hearthstead", ""))
    doc, _, _ = _done(doc, key)
    place = f"{P.BUILT_PREFIX}{w.TOWN}:1"
    doc = w.at_minute(_there(doc, place), 14 * w.DAY + 600)
    doc, done = _act(doc, f"{O.CLEAR}{place}", money="100000 copper")
    assert not done.refused, done.lines
    return doc, place, next(key for key, row in w.works(doc).items() if row["kind"] == W.CLEAR)


def test_a_building_taken_down_is_gone_with_its_holding() -> None:
    doc, place, key = _taken_down()
    after, _, lines = _done(doc, key, 16)
    assert place not in w.sim(after)["world_model"]["locations"] and place in w.sim(after)["place_works"]["cleared"]
    assert not own.holding_at(w.sim(after), place)[0] and w.sim(after)["player_state"]["location_id"] == w.TOWN
    assert any("taken down" in line for line in lines) and w.balanced(after)


def test_what_is_in_the_way_puts_it_off_to_a_later_midnight_and_is_told_once(monkeypatch) -> None:
    doc, place, key = _taken_down()
    monkeypatch.setattr(clearing, "in_the_way", lambda *_, **__: "Somebody is inside.")
    after, _, lines = _done(doc, key, 16)
    assert place in w.sim(after)["world_model"]["locations"] and any("Somebody is inside." in line for line in lines)
    again, _, lines = w.day_passed(after, 17)
    assert place in w.sim(again)["world_model"]["locations"] and not any("inside" in line for line in lines)
    monkeypatch.undo()
    gone, _, _ = w.day_passed(again, 18)
    assert place not in w.sim(gone)["world_model"]["locations"]

"""A building ordered in a turn (docs/rpg/design/building-and-places.md, sections 8.2 and 14): what the scene offers,
the reading, the mechanic and its changes, the cards, and what the player's screen shows of what is theirs."""
from __future__ import annotations

import pytest

from app.apps.rpg.edge.api.payloads.places_view import with_places
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.rules.economy import works as W
from app.apps.rpg.rules.places import gifts, grounds, orders as O
from app.apps.rpg.session.turn.building import building, building_cards
from app.apps.rpg.session.turn.intent import valid_readings
from app.apps.rpg.session.turn.planning import plan_action
from app.apps.rpg.session.turn.plots import plots_here
from app.apps.rpg.session.turn.scene import scene_of
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_orders import _asking, _done, _money
from tests.unit.rpg.test_building_told import _there


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


def _turn(doc: dict, target: str, **slots) -> tuple[dict, object]:
    (reading,) = valid_readings([{"family": "build", "target_id": target, "target_kind": "build", "confidence": 1.0,
                                  "slots": slots}], scene_of(doc))
    planned = plan_action(reading, fighting=False)
    assert planned.mechanic == "build"
    done = building(doc, planned)
    after = w.made(doc, *done.changes)
    assert w.balanced(after)
    return after, done


def _house(doc: dict) -> str:
    return next(row.entity_id for row in scene_of(doc).entities if row.entity_id.startswith(O.OF_KIND["house"]))


def test_the_scene_offers_the_free_lots_of_the_town_where_somebody_answers() -> None:
    doc = _asking()
    lots = plots_here(doc)
    assert lots and all(where.startswith("by ") for _, where in lots)
    named = {row.entity_id: row.names[0] for row in scene_of(doc).entities if row.entity_id.startswith("build:")}
    assert f"{O.ASK}{w.TOWN}" in named and any("have a house built by " in name for name in named.values())
    assert plots_here(_there(doc, w.GROVE)) is None


def test_a_house_is_priced_then_ordered_with_the_players_own_words() -> None:
    doc = _asking()
    target = _house(doc)
    same, asked = _turn(doc, target)
    assert asked.refused and w.works(same) == w.works(doc) and asked.choices
    after, done = _turn(doc, target, money=_money(doc), place_name="Ash House", place_words="A tower to the moon.")
    assert not done.refused, done.lines
    (key, row), = w.works(after).items()
    assert row["kind"] == W.BUILD and row["payer"] == B.HERO and row["what"] == "Ash House"
    assert row["plan"]["words"] == "A tower to the moon." and str(row["lot"]) == target.rpartition(":")[2]
    assert row["lot"] not in dict(plots_here(after))


def test_the_cards_offer_the_heros_work_first_and_then_plots() -> None:
    doc = _asking()
    assert [card.action["target_id"] for card in building_cards(w.sim(doc))] == [f"{O.ASK}{w.TOWN}"]


def test_the_screen_shows_the_plots_the_open_work_and_then_the_house() -> None:
    doc = _asking()
    view = with_places(doc, w.sim(doc), {})
    assert view["plots"]["plots"] and {row["kind"] for row in view["plots"]["kinds"]} == {"house", "workshop", "stall"}
    assert "holdings" not in view and "my_works" not in view
    after, _ = _turn(doc, _house(doc), money=_money(doc), place_name="Ash House")
    (row,) = with_places(after, w.sim(after), {})["my_works"]
    assert "Ash House" in row["name"] and row["paid"] and row["far"]
    (key,) = w.works(after)
    built, _, _ = _done(after, key)
    view = with_places(built, w.sim(built), {})
    assert "my_works" not in view
    (house,) = view["holdings"]
    assert (house["kind"], house["name"]) == ("house", "Ash House") and house["town"] and "a week to keep" in house["costs"]


def test_a_work_for_everybody_goes_through_the_same_turn_and_opens_in_their_name() -> None:
    doc = _asking()
    target = next(row.entity_id for row in scene_of(doc).entities if row.entity_id.startswith(gifts.RAISE))
    doc, priced = _turn(doc, target)
    assert priced.refused and not w.works(doc) and "belong to nobody" in priced.lines[0]
    _, least = gifts.costs(w.sim(doc), w.TOWN, target.rsplit(":", 1)[-1])
    doc, _ = _turn(doc, target, money=f"{least} copper", place_name="Starfall Store")
    [row] = w.works(doc).values()
    assert (row["what"], row["payer"]) == ("Starfall Store", B.HERO)

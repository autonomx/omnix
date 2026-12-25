"""A turn spent on a beast, and the cards that offer it (docs/rpg/design/living-nature.md, 5.2, 5.3 and section 8)."""
from __future__ import annotations

from types import SimpleNamespace

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.nature import animals, winning
from app.apps.rpg.session.turn import animals as turn
from app.apps.rpg.session.upgrades.nature import BEFORE, upgrade_nature
from src.tests.unit.rpg.nature_country import DAY, NOON
from src.tests.unit.rpg.test_nature_animals import RATIONS, TODAY, _hills, _kept, _rolls, _try


def _plan(reason: str, **slots: str) -> SimpleNamespace:
    return SimpleNamespace(reason=reason, slots=SimpleNamespace(animal_name=slots.get("animal_name", "")))


def _labels(document: dict) -> list[str]:
    return [card.label for card in turn.animal_cards(document["simulation_state"])]


def _next_day(document: dict, days: int = 1) -> dict:
    document["simulation_state"]["environment"]["absolute_minutes"] = NOON + days * DAY
    return document


def test_the_card_of_the_one_being_won_says_the_food_and_the_days_left(monkeypatch):
    _rolls(monkeypatch, "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    assert _labels(document) == []  # it has had enough for today
    assert _labels(_next_day(document)) == ["Handle the grey wolf (Trail Ration)"]
    (card,) = turn.animal_cards(document["simulation_state"])
    assert "6 days left" in str(card.model_dump())
    assert "the last day for it" in str(turn.animal_cards(_next_day(document, 6)["simulation_state"])[0].model_dump())
    document["simulation_state"]["player_state"]["inventory_state"]["items"] = []
    assert _labels(document) == []


def test_a_later_days_try_takes_an_hour_and_one_with_no_beast_is_refused(monkeypatch):
    nothing = turn.tending(_hills(RATIONS), _plan("handle"))
    assert nothing.refused and "No beast here knows you yet" in nothing.lines[0]
    _rolls(monkeypatch, "success", "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    done = turn.tending(_next_day(document), _plan("handle"))
    assert not done.refused and done.minutes == winning.MINUTES
    after = reduce(document, done.changes)[0]
    assert len(winning.attempt(after["simulation_state"])["days"]) == 2


def test_one_that_turns_on_a_later_day_is_met_as_it_was_first(monkeypatch):
    _rolls(monkeypatch, "success", "bad")
    document, _ = _try(_hills(RATIONS), TODAY, level=2, rank="young")
    done = turn.tending(_next_day(document), _plan("handle"))
    after = reduce(document, done.changes)[0]["simulation_state"]
    (foe,) = [row for row in after["combat_state"]["participants"].values() if row["side"] == "enemy"]
    assert after["combat_state"]["active"] and (foe["level"], foe["rank"], foe["context"]) == (2, "young", "hunting")
    assert winning.attempt(after) == {}


def test_the_partys_panel_offers_what_fits_and_the_scene_care_for_one_that_is_hurt():
    document = _kept(_hills(RATIONS))
    simulation = document["simulation_state"]
    assert [card.label for card in turn.told_cards(simulation)] == [
        "See to the grey wolf", "Tell the grey wolf to stay", "Tell the grey wolf to guard you", "Let the grey wolf go"]
    assert _labels(document) == []
    hurt = _kept(_hills(RATIONS), hp=5, place="staying", guards=True)
    assert _labels(hurt) == ["See to the grey wolf"]
    assert [card.label for card in turn.told_cards(hurt["simulation_state"])][1:3] == [
        "Call the grey wolf", "Tell the grey wolf to be at ease"]
    away = _kept(_hills(RATIONS), state="away", away_until=TODAY + 3)
    assert [card.label for card in turn.told_cards(away["simulation_state"])] == ["Let the grey wolf go"]


def test_a_name_given_is_the_one_it_is_called_by():
    document = _kept(_hills(RATIONS))
    done = turn.tending(document, _plan("name", animal_name=' "Ash" '))
    after = reduce(document, done.changes)[0]["simulation_state"]
    assert animals.called(after, animals.animal(after)) == "Ash"
    assert ("animal:care", "see to Ash: groom it, dress its wounds, spend time with it") in turn.choices(after)


def test_giving_up_one_for_another_is_the_same_try_said_twice(monkeypatch):
    _rolls(monkeypatch, "success")
    document, _ = _try(_hills(RATIONS), TODAY)
    card = turn.instead(document["simulation_state"], ["handle"])
    assert card.label == "Give up on the grey wolf" and card.action["leaving"] == ["handle"]
    assert card.action["target_id"] == turn.HANDLE


def test_an_old_ability_that_helped_every_check_helps_this_one():
    whole = {kind: 2 for kind in BEFORE}
    document = {"simulation_state": {"player_state": {"held_abilities": {
        "sustained": {"helps": dict(whole)}, "readied": {"a": {"helps": {"climb": 3}}}}}}}
    held = upgrade_nature(upgrade_nature(document))["simulation_state"]["player_state"]["held_abilities"]
    assert held["sustained"]["helps"] == {**whole, "handle": 2} and held["readied"]["a"]["helps"] == {"climb": 3}
    assert document["simulation_state"]["nature"] == {}


def test_the_animal_leaves_by_one_change():
    document = _kept(_hills())
    done = turn.tending(document, _plan("let_go"))
    assert [type(change) for change in done.changes if isinstance(change, c.AnimalLeft)] == [c.AnimalLeft]
    assert animals.animal(reduce(document, done.changes)[0]["simulation_state"]) == {}

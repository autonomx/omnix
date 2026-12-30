"""Playthrough: days let pass in one line (after-hollowmere-plan.md, section 2): a child awaited at home, born, and grown
past infancy; the days told to the play screen as they pass; and the whole of them taken back by one undo."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.economy import property
from tests.rpg.playthrough.campaigns import POSTGRES
from tests.rpg.playthrough.test_buildings import _edited, _meant, _well_off
from tests.rpg.playthrough.test_turn_stream import _events, _followed

pytestmark = [*POSTGRES, pytest.mark.slow]

DAY = 24 * 60


def _minute(play) -> int:
    return play.simulation()["environment"]["absolute_minutes"]


def _passes(play, line: str, **slots) -> dict:
    """``line`` read as days let pass, and agreed to when the game asks first."""
    before = _minute(play)
    answer = _meant(play, line, "rest", "", **slots)
    for _ in range(2):  # what would be missed, then what would go unpaid
        if _minute(play) > before:
            break
        answer = play.turn("yes")
    assert _minute(play) > before, answer["visible_response"]["plain_text"]
    return answer


def _settled(play) -> None:
    """The hero wed, in a house of their own, with food for a year and a child on the way."""
    play.turn("go to the market square")
    _edited(play, _well_off)
    bought = _meant(play, "I buy a house here.", "own", "", holding="buy_house")
    house, _ = property.home_near(play.simulation())
    assert house, bought["visible_response"]["plain_text"]
    went = _meant(play, "I go into my house.", "move", house)
    assert property.home_here(play.simulation()), went["visible_response"]["plain_text"]
    _edited(play, _awaited)


def _awaited(simulation: dict) -> None:
    partner = next(npc for npc, row in sorted(simulation["world_model"]["npcs"].items())
                   if row.get("location_id") and row.get("age_band", "adult") == "adult")
    today = simulation["environment"]["absolute_minutes"] // DAY + 1
    simulation["campaign_rules"]["settings"].update(hunger_pace="standard", survival="on")
    simulation.setdefault("relationship_state", {})[partner] = {"trust": 70, "affection": 70, "history": [], "romance": {
        "stage": "committed", "since": 0, "until": 0, "history": []}}
    simulation["family"] = {
        **simulation.get("family", {}), "home": {"place": property.home_place(simulation), "kind": "own", "since": 0},
        "ties": {"kin:committed": {"id": "kin:committed", "kind": "partner", "a": "hero", "b": partner, "state": "wed",
                                   "since": 0, "source": "made"}},
        "expecting": {"exp:1": {"id": "exp:1", "parents": ["hero", partner], "day": today, "due": today + 9}}}
    simulation["player_state"]["inventory_state"]["items"].append(
        {"item_id": "item:ration", "name": "Travel ration", "qty": 400, "category": "food", "kcal": 2500})


def test_a_child_is_awaited_born_and_grown_past_infancy_at_home(launch) -> None:
    play = launch("starter")
    _settled(play)
    began, turns = _minute(play), play.turn_count()
    lines = 0
    while not (play.simulation()["family"].get("care") or {}):
        lines += 1
        assert lines <= 6, play.simulation()["family"]
        _passes(play, f"I stay at home until the child is born ({lines}).", days_until="birth")
    (child,) = play.simulation()["family"]["care"]
    born = _minute(play)
    assert (born - began) // DAY in (8, 9)

    from app.apps.rpg.foundation.state import kinship as K

    while K.stage_of(play.simulation(), child, _minute(play) // DAY + 1) == "infant":
        lines += 1
        assert lines <= 24, (_minute(play) - born) // DAY
        _passes(play, f"I stay with them as long as may be ({lines}).", days_until="far")
    assert K.stage_of(play.simulation(), child, _minute(play) // DAY + 1) == "young_child"
    assert play.simulation()["family"]["care"][child]["state"] == "cared" and play.hp() > 0
    assert play.turn_count() - turns <= 3 * lines


def test_the_days_are_told_as_they_pass_and_one_undo_takes_them_back(launch) -> None:
    play = launch("starter")
    _settled(play)
    before, minute = play.simulation(), _minute(play)
    play.model.reads("I let three days pass.", {"readings": [{"family": "rest", "confidence": 1.0, "slots": {"days": 3}}]})
    _followed(play, "I let three days pass.", "days-asked")
    if _minute(play) == minute:
        _followed(play, "yes", "days-asked")
    passed = [data for _, name, data in _events(play, "days-asked") if name == "days.passing"]
    assert passed[0] == {"day": 1, "of": 3} and [row["day"] for row in passed] == sorted({row["day"] for row in passed})
    assert _minute(play) > minute
    undone = play.client.post(f"/api/rpg/sessions/{play.session_id}/rewind", json={})
    assert undone.status_code == 200, undone.text[:300]
    assert _minute(play) == minute and play.simulation()["family"] == before["family"]

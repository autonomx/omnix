"""What the player sees of politics (docs/rpg/design/politics.md, section 21; build step 10): the polity card where the
hero stands, a ruler's court card and the war card, in the player's view of the campaign, with no private stance,
leaning or unmet holder's name."""
from __future__ import annotations

import copy

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.rules.politics import war as W
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town
from tests.unit.rpg.test_politics_diplomacy import HAVEN
from tests.unit.rpg.test_politics_government import MATTER, _ruled
from tests.unit.rpg.test_politics_war import _at_war


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def test_the_polity_card_names_the_sovereign_and_its_next_sitting_but_no_private_stance() -> None:
    document = copy.deepcopy(_governed())
    _polity(document)["matter"] = {**MATTER, "sitting": 9}
    _polity(document)["blocs"]["bloc:traders"]["leanings"] = {"watch_up": -2}
    view = player_session_view(document)["politics"]
    card = view["here"]
    assert card["sovereign"] == _polity(document)["name"]
    assert card["sitting"]["matter"] == "crime on its streets" and card["sitting"]["day"] == _polity(document)["next_sitting"]
    assert "leanings" not in str(view) and "stances" not in str(view)
    assert "courts" not in view and "wars" not in view


def test_a_ruler_sees_the_court_card_with_public_stances_and_the_choice_made() -> None:
    document = _ruled()
    row = _polity(document)
    row["matter"] = {**MATTER, "sitting": 9}
    row["blocs"]["bloc:traders"]["public"] = {"crime": 2}
    row["court"] = {"issue": "crime", "proposal": "crackdown", "day": 1}
    row["orders"] = {"scarcity": "relief"}
    [court] = player_session_view(document)["politics"]["courts"]
    assert court["office"] == "reeve" and court["matter"]["chosen"] == "a crackdown and a curfew"
    assert {"name": row["blocs"]["bloc:traders"].get("name") or "bloc:traders", "stance": "firmly for"} \
        in court["matter"]["blocs"]
    assert court["orders"] == {"the shortage": "relief for the households"}


def test_the_war_card_shows_the_sides_and_the_forces_where_the_hero_stands() -> None:
    document, _ = _at_war()
    fid, attacker = next((fid, row) for fid, row in W.forces(_sim(document)).items() if row["polity"] == HAVEN)
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": _town(document)}
    _sim(document)["player_state"]["location_id"] = _town(document)
    [card] = player_session_view(document)["politics"]["wars"]
    names = {row["name"] for row in _sim(document)["politics"]["polities"].values()}
    assert set(card["sides"]) <= names and card["aim"] == "conquest"
    assert any(force["strength"] == attacker["strength"] for force in card["forces"])
    assert COUNCIL not in str(card)  # names, not ids


def test_the_map_colours_each_place_by_its_sovereign_and_marks_a_siege_and_known_forces() -> None:
    from app.apps.rpg.edge.api.feature_routes.rpg_map_routes import _map_politics

    document, _ = _at_war()
    town = _town(document)
    fid, attacker = next((fid, row) for fid, row in W.forces(_sim(document)).items() if row["polity"] == HAVEN)
    _sim(document)["politics"]["forces"][fid] = {**attacker, "at": town}
    _sim(document)["politics"]["sieges"] = {f"siege:{town}": {"place": town, "by": fid, "since": 1}}
    _sim(document)["player_state"]["location_id"] = town
    drawn = _map_politics(document)
    council = _sim(document)["politics"]["polities"][COUNCIL]["name"]
    assert drawn["sovereigns"][town]["polity"] == council
    assert drawn["fronts"] == [town]
    assert {"place": town, "side": _sim(document)["politics"]["polities"][HAVEN]["name"], "strength": attacker["strength"]} \
        .items() <= next(row for row in drawn["forces"] if row["strength"] == attacker["strength"]).items()
    assert _map_politics(copy.deepcopy({"simulation_state": {}})) == {}


def test_the_court_counts_this_weeks_payments_and_the_heros_office_is_theirs() -> None:
    from app.apps.rpg.rules.politics import authority as A

    document = _ruled()
    day = document["runtime_state"]["day_turned"]
    treasury = A.treasury_of_polity(COUNCIL)
    _sim(document)["politics"].setdefault("obligations", {}).update({
        "old": {"payer": treasury, "day": max(0, day - 20), "amount": 500},
        "daily": {"payer": treasury, "day": day, "standing": True, "every": 1, "amount": 10},
        "over": {"payer": treasury, "day": max(0, day - 9), "standing": True, "every": 1, "until": max(0, day - 2),
                 "amount": 7}})
    view = player_session_view(document)["politics"]
    [court] = view["courts"]
    assert (court["due"], court["due_total"]) == (1, 70)
    assert {"office": "reeve", "name": "you"} in view["here"]["holders"]

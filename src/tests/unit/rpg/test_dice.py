"""The hero's rolls as the play screen shows them (docs/rpg/design/dice.md, Q-123 to Q-127): each rule that rolls for
the hero describes the roll it made, the chosen roll is the one offered, and the world's and the foes' rolls are not
shown."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.presentation.turn_outcome import DiceRoll, PresentationHints
from app.apps.rpg.rules import exploration, survival
from app.apps.rpg.rules.checks import check
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.dice import check_label, die, offered


def test_a_die_sums_its_roll_and_names_its_result() -> None:
    shown = die("Climb", 14, bonus=-2, against=13, result="cost", chosen=True)
    assert shown == {"label": "Climb", "low": 1, "high": 20, "natural": 14, "bonus": -2, "total": 12, "against": 13,
                     "against_label": "Difficulty", "result": "cost", "chosen": True, "terms": [], "edge": "", "other": None, "edges": []}
    assert die("Initiative", 7, bonus=2, result="nonsense") == {**die("Initiative", 7, bonus=2), "result": ""}
    assert die("Initiative", 7)["against_label"] == ""  # nothing to beat, nothing named
    assert check_label("pick_lock") == "Pick the lock" and check_label("persuade", "Orik") == "Persuade · Orik"
    assert check_label("read_the_stars") == "Read the stars"


def test_a_die_names_its_terms_and_leaves_out_those_that_add_nothing() -> None:
    terms = [{"label": "Dexterity", "value": 2}, {"label": "Skill", "value": 0}, {"label": "Wounded", "value": -1}]
    shown = die("Sneak", 11, bonus=1, against=13, terms=terms)
    assert shown["terms"] == [{"label": "Dexterity", "value": 2}, {"label": "Wounded", "value": -1}]
    assert offered([{**shown, "chosen": True}])["terms"] == shown["terms"]  # the offer names them before the roll


def test_the_offer_never_holds_the_roll_itself() -> None:
    rolls = [die("Initiative", 9, bonus=1), die("Attack · Rat", 17, bonus=3, against=11, result="hit", chosen=True)]
    assert offered(rolls) == {"label": "Attack · Rat", "low": 1, "high": 20, "bonus": 3, "against": 11,
                              "against_label": "Difficulty", "terms": [], "edge": "", "edges": []}
    assert offered(rolls[:1]) is None and offered(None) is None


def test_a_checks_die_is_its_record() -> None:
    from tests.unit.rpg.test_trade_rule import _campaign

    done = check(_campaign()["simulation_state"], "climb", turn_key="7")
    (shown,) = done.rolls
    record = done.record
    assert (shown["natural"], shown["bonus"], shown["total"], shown["against"], shown["result"]) == (
        record["natural"], record["bonus"], record["total"], record["difficulty"], record["band"])
    assert shown["label"] == "Climb" and shown["chosen"] is True


def test_talking_a_crowd_round_tells_what_the_crowd_does() -> None:
    from tests.unit.rpg.test_trade_rule import _campaign

    simulation = _campaign()["simulation_state"]
    tried = [check(simulation, kind, "", turn_key=str(key)) for kind in ("persuade", "intimidate", "deceive")
             for key in range(12)]
    assert all(done.lines[1].startswith("You put it to them. They ") for done in tried)
    assert not any("the them" in line.casefold() for done in tried for line in done.lines)


def test_a_forages_die_is_the_roll_its_line_tells() -> None:
    from tests.unit.rpg.test_needs_over_time import _campaign

    tried = survival.provision(_campaign(here="loc:wood")["simulation_state"], "forage_food", turn_key="1", now=600)
    (shown,) = tried.rolls
    assert shown["label"] == "Forage for food" and shown["chosen"] is True
    assert f"d20 {shown['natural']}" in tried.lines[0] and f"= {shown['total']} against {shown['against']}" in tried.lines[0]
    assert shown["result"] == ("success" if "enough for a meal" in tried.lines[0] else "failure")
    town = survival.provision(_campaign()["simulation_state"], "forage_food", turn_key="1", now=600)
    assert town.refused and town.rolls == ()  # no roll was made


def test_only_a_search_that_found_a_place_shows_its_die() -> None:
    """A die for a miss would tell the player a hidden place is near (dice.md)."""
    from tests.unit.rpg.test_areas_and_exploration import SITE, _document, _folded

    document, _ = _folded(_document(), SITE)
    found = missed = None
    for turn in range(20):
        document["state"]["turn_count"] = turn
        searched = exploration.explore(document)
        if searched.changes and found is None:
            found = searched
        if not searched.changes and missed is None:
            missed = searched
    assert found is not None and missed is not None
    assert [row["label"] for row in found.rolls] == ["Search · Rootfall Hollow"]
    assert found.rolls[0]["result"] == "success" and found.rolls[0]["chosen"] is False
    assert missed.rolls == ()


def test_a_rooms_hazard_die_is_the_roll_that_met_it() -> None:
    from tests.unit.rpg.test_areas_and_exploration import SITE, _document, _folded

    document, made = _folded(_document(), SITE)
    rooms = made[0].play["site"]["rooms"]
    layer = document["simulation_state"]["lore_layer"]["entries"][made[0].entry_id]
    layer["play"]["site"]["rooms"][0]["hazard"] = {"check": "climb", "difficulty": 30, "told": "A ledge.",
                                                   "passed": "You climb.", "failed": "You slip", "damage": 4}
    inside, _ = reduce(document, [c.LocationChanged(location_id=rooms[0]["id"], location_name="the root gate")])
    (shown,) = exploration.hazard_dice(inside["simulation_state"], turn_key="7")
    assert shown["label"] == "Hazard" and shown["against"] == 30 and shown["result"] == "failure"
    met, _ = exploration.room_hazard(inside["simulation_state"], turn_key="7")
    after, _ = reduce(inside, met)
    assert exploration.hazard_dice(after["simulation_state"], turn_key="8") == ()  # met once, rolled once


def test_a_fights_first_turn_shows_initiative_then_the_attack_and_its_damage() -> None:
    from tests.unit.rpg.test_fight import _document

    document = _document()
    turn = fight(document["simulation_state"], action="attack", target_ref="rat", turn_key="0")
    assert turn is not None
    labels = [row["label"] for row in turn.report["rolls"]]
    assert labels[0] == "Initiative" and labels[1] == "Attack · Rat"
    attack = turn.report["rolls"][1]
    assert attack["chosen"] is True and attack["against_label"] == "Defense"
    if attack["result"] in {"hit", "critical"}:
        assert labels[2:] == ["Damage"]
        damage = turn.report["rolls"][2]
        assert damage["against"] is None and damage["low"] <= damage["natural"] <= damage["high"]
    else:
        assert labels[2:] == []
    # Only the hero's rolls: the rat's blow back is never a die.
    assert set(labels) <= {"Initiative", "Attack · Rat", "Damage"}
    after, _ = reduce(document, turn.changes)
    if not turn.ended:
        later = fight(after["simulation_state"], action="attack", target_ref="rat", turn_key="1")
        assert later is not None and "Initiative" not in [row["label"] for row in later.report["rolls"]]


def test_a_missed_blow_rolls_no_damage() -> None:
    from tests.unit.rpg.test_fight import _document

    turn = fight(_document()["simulation_state"], action="attack", target_ref="troll", turn_key="0")
    assert turn is not None
    attack = next(row for row in turn.report["rolls"] if row["label"].startswith("Attack"))
    assert attack["result"] == "miss" and attack["against"] >= 45
    assert "Damage" not in [row["label"] for row in turn.report["rolls"]]


def test_whatever_a_die_can_say_has_its_place_on_the_screen() -> None:
    """Every game and contest was played and saved, and then answered with an error page: its throws are
    ``contested``, which the outcome had no field for; nor for a perk's ``notes`` (the Hollowmere playtest)."""
    full = die("Hazard", 14, bonus=2, against=13, against_label="Orik", result="success", chosen=True,
               notes=["Read the Room: a success at a cost"], contested=True)
    assert set(full) == set(DiceRoll.model_fields)
    [roll] = PresentationHints.model_validate({"rolls": [full]}).rolls
    assert roll.contested and roll.notes == ("Read the Room: a success at a cost",)


def test_the_outcome_carries_the_dice_to_the_screen() -> None:
    hints = PresentationHints.model_validate({"rolls": [die("Climb", 14, bonus=2, against=13, result="success",
                                                            chosen=True)]})
    assert hints.rolls == (DiceRoll(label="Climb", natural=14, bonus=2, total=16, against=13,
                                    against_label="Difficulty", result="success", chosen=True),)

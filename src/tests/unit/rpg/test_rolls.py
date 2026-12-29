"""The shared rules core (party.md build step C, Q-185): one modifier formula, one d20, a body's penalties read in one
place, and every roll's bonus as named terms the dice show."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules import rolls
from app.apps.rpg.rules.checks import _terms, check
from app.apps.rpg.rules.combat import blows, fighters
from app.apps.rpg.rules.combat.stakes import battered
from app.apps.rpg.rules.player import progression


def _simulation() -> dict:
    from tests.unit.rpg.test_trade_rule import _campaign

    return _campaign()["simulation_state"]


@pytest.mark.parametrize("score, expected", [(None, 0), (1, -5), (9, -1), (10, 0), (11, 0), (12, 1), (18, 4)])
def test_one_modifier_formula(score, expected) -> None:
    assert rolls.modifier(score) == expected == progression.modifier(score)


def test_a_disadvantaged_d20_is_the_lower_of_two_seeded_rolls() -> None:
    from app.apps.rpg.rules.fight_core import deterministic_roll

    assert rolls.d20("a").natural == deterministic_roll("a", 1, 20)
    assert rolls.d20("a", causes=("parting_blow",)).natural == min(deterministic_roll("a", 1, 20),
                                                                  deterministic_roll("a|2", 1, 20))


def test_a_checks_bonus_is_the_sum_of_the_terms_its_die_shows() -> None:
    simulation = _simulation()
    done = check(simulation, "climb", turn_key="7")
    (shown,) = done.rolls
    terms, _skill = _terms(simulation, "climb", "", "")
    assert shown["bonus"] == rolls.total(terms) == done.record["bonus"]
    assert shown["terms"] == rolls.shown(terms)


def test_a_checks_die_and_its_offer_name_terms_that_add_up_to_its_bonus() -> None:
    from app.apps.rpg.rules.dice import offered

    simulation = _simulation()
    simulation["player_state"]["stats"] = {"dexterity": 16}
    simulation["player_state"]["conditions"] = [battered("player")]
    (shown,) = check(simulation, "sneak", turn_key="7").rolls
    assert {"label": "Dexterity", "value": 3} in shown["terms"] and {"label": "Battered", "value": -2} in shown["terms"]
    assert rolls.total(shown["terms"]) == shown["bonus"]
    assert offered([shown])["terms"] == shown["terms"]  # named before the roll too


def test_armour_is_taken_from_a_sneak_once(monkeypatch) -> None:
    from app.apps.rpg.rules.interactions import equipment_runtime

    real = equipment_runtime.project_equipment_stats

    def in_plate(simulation, **kwargs):
        found = real(simulation, **kwargs)
        return {**found, "stats": {**found["stats"], "stealth_penalty": 2}}

    simulation = _simulation()
    light = check(simulation, "sneak", turn_key="7").record["bonus"]
    monkeypatch.setattr(equipment_runtime, "project_equipment_stats", in_plate)
    plated = check(simulation, "sneak", turn_key="7")
    assert plated.record["bonus"] == light - 2
    assert {"label": "Armour", "value": -2} in plated.rolls[0]["terms"]


def test_the_best_of_two_attributes_is_named() -> None:
    simulation = _simulation()
    simulation["player_state"]["stats"] = {"strength": 12, "dexterity": 16}
    assert rolls.attribute_term(simulation, "strength", "dexterity") == {"label": "Dexterity", "value": 3}
    assert rolls.attribute_term(simulation, "strength") == {"label": "Strength", "value": 1}
    simulation["player_state"]["stats"] = {"strength": 14, "dexterity": 14}
    assert rolls.attribute_term(simulation, "strength", "dexterity")["label"] == "Strength"  # the first, on a tie


def test_a_condition_counts_against_checks_and_battered_no_longer_writes_a_check_penalty() -> None:
    simulation = _simulation()
    simulation["player_state"]["conditions"] = [battered("player")]
    assert "check_penalty" not in battered("player")
    terms, _skill = _terms(simulation, "persuade", "", "")
    assert {"label": "Battered", "value": -2} in terms


def test_a_load_weighs_on_the_bodys_checks_and_armour_on_sneaking_only(monkeypatch) -> None:
    simulation = _simulation()
    monkeypatch.setattr(rolls, "hero_stats", lambda _simulation: {"encumbrance_penalty": 3, "stealth_penalty": 2})
    labels = {kind: {row["label"]: row["value"] for row in _terms(simulation, kind, "", "")[0]}
              for kind in ("sneak", "climb", "pick_lock", "persuade", "recall_lore")}
    assert labels["sneak"]["Load"] == -3 and labels["sneak"]["Armour"] == -2
    assert labels["climb"]["Load"] == -3 and "Armour" not in labels["climb"]
    assert labels["pick_lock"]["Load"] == -3
    assert "Load" not in labels["persuade"] and "Load" not in labels["recall_lore"]


def test_the_heros_accuracy_is_the_sum_of_its_terms() -> None:
    simulation = _simulation()
    combat = {"participants": {"player": {"actor_id": "player", "side": "party"},
                               "enemy:x": {"actor_id": "enemy:x", "side": "enemy", "hp": 9, "max_hp": 9, "defense": 30}},
              "encounter_id": "e"}
    numbers = fighters.numbers_of(simulation, combat, "player")
    terms = fighters.hero_accuracy_terms(simulation)
    assert numbers["accuracy_bonus"] == rolls.total(terms)
    blow = blows.strike(simulation, combat, {"player": [battered("player")]}, "player", "enemy:x")
    assert blow["attack_total"] - blow["attack_roll"] == numbers["accuracy_bonus"] - 2  # no load penalty (Q-216)
    assert blow["condition_penalty"] == 2
    assert {"label": "Battered", "value": -2} in blow["dice"][0]["terms"]


def test_recalling_a_faction_tells_what_the_world_says_of_it_openly() -> None:
    from app.apps.rpg.rules.checks import _consequence, _target

    simulation = _simulation()
    simulation.setdefault("world_model", {})["groups"] = {"group:helix": {"name": "Helix", "summary": "A clinic that sells minds."}}
    kind, record = _target(simulation, "group:helix")
    assert kind == "group"
    lines = _consequence(simulation, "recall_lore", "success", kind, "group:helix", record)[1]
    assert lines == ["You recall what is told of Helix.", "A clinic that sells minds."]
    # Hollowmere playthrough: a forged creature was told by its traits' labels ("attack; senses"), its own words left out.
    bones = {"name": "Bound Bones", "summary": "They move only on the god's heartbeat.", "tags": ["attack", "senses"]}
    assert _consequence(simulation, "recall_lore", "success", "creature", "creature:bones", bones)[1] == [
        "You recall what is told of Bound Bones.", "They move only on the god's heartbeat."]
    bare = {"name": "Ash-Rats", "tags": ["lamp_shy", "tallow-eating", "chittering"]}
    assert _consequence(simulation, "recall_lore", "success", "creature", "creature:rats", bare)[1] == [
        "You recall what is told of Ash-Rats: lamp shy; tallow-eating."]
    # Vesper 9 playthrough: a recall aimed at nothing was told as what is told "of them".
    assert _consequence(simulation, "recall_lore", "success", "", "", {})[1] == ["What you know of it comes back to you."]

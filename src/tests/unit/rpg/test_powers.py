"""Powers in a fight (docs/rpg/design/powers.md, sections 3 and 4): what the contract refuses, what each kind of harm does
to each creature, the sums, the marks a strong hit leaves, a weakness to a kind, areas, and what is refused unspent."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import offers
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.powers import contract, harm
from app.apps.rpg.rules.powers.blow import PowerBlow, damage, left_by
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_fight import TROLL, _document

ALONE = "enemy:creature-troll"
OPEN = ["." * 24 for _ in range(9)]
SURE = {**TROLL, "defense": -40, "accuracy_bonus": -60}  # always hit, never hitting
WEAVING = {"level": 1, "name": "Weaving", "role": "power", "attribute": "intelligence", "ranks": [
    {"rank": 1, "effects": [{"effect": "hit", "amount": 1}, {"effect": "damage", "amount": 1}]}]}


def _ability(name: str = "Fireball", **more: Any) -> dict[str, Any]:
    row = {"ability_id": name.lower().replace(" ", "_"), "name": name, "kind": "active", "power": "magic", "carried_by": "itself",
           "harm": "heat", "rolls_with": "weaving", "effect_ops": [
               {"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": -20}]}
    return {key: value for key, value in {**row, **more}.items() if value is not None}


def _power(**more: Any) -> contract.Power:
    power = contract.power_of(_ability(**more))
    assert power is not None
    return power


def _tree(*abilities: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"powers": [{"source": "magic", "name": "the Weave"}],
            "harm_kinds": [{"kind": "heat", "name": "fire"}, {"kind": "mind", "name": "glamour"}],
            "skills": [{"skill_id": "weaving", **WEAVING}],
            "paths": [{"path_id": "mage", "skills": ["weaving"]}],
            "abilities": [{"path_id": "mage", **row} for row in abilities], **more}


# -- the contract --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("row", "said"), [
    ({"harm": None}, "names its kind of harm"),
    ({"carried_by": None}, "says what carries it"),
    ({"carried_by": "weapon", "shape": "burst"}, "no weapon carries an area"),
    ({"carried_by": "weapon", "range": 6}, "goes as far as the weapon"),
    ({"shape": "line", "range": 6}, "has its own reach"),
    ({"range": 0}, "range from 1 to 20"),
    ({"harm": "toxin"}, "one of the kinds the world uses"),
    ({"power": "divine"}, "do not list"),
    ({"rolls_with": None}, "names the power skill"),
    ({"rolls_with": "blades"}, "a power skill of its own path"),
    ({"kind": "passive"}, "is an active ability"),
    ({"opens": "locks"}, "opens is a list"),
    ({"plain": True}, "only its blow"),
    ({"plain": True, "effect_ops": [], "shape": "burst"}, "strikes one"),
])
def test_what_a_power_may_not_be_is_refused_by_name(row: dict[str, Any], said: str) -> None:
    errors = contract.power_errors(_tree(_ability(**row)))
    assert any(said in error for error in errors), errors


def test_a_whole_power_passes_and_an_ordinary_ability_may_not_name_a_powers_fields() -> None:
    assert contract.power_errors(_tree(_ability(), _ability("Dread", harm="mind"))) == []
    plain = {"ability_id": "shove", "name": "Shove", "harm": "heat"}
    assert "say which of the world's powers" in contract.power_errors(_tree(plain))[0]


def test_a_path_whose_powers_all_do_one_harm_is_sent_back() -> None:
    assert contract.one_kind_errors(_tree(_ability(), _ability("Spark")))
    assert contract.one_kind_errors(_tree(_ability(), _ability("Dread", harm="mind"))) == []


def test_what_an_author_leaves_unsaid_is_filled_in() -> None:
    assert (_power().squares, _power().shape, _power().ranged) == (6, "one", True)
    assert _power(range=1).by_hand and not _power(range=2).ranged
    assert not _power(carried_by="weapon", rolls_with=None).own


# -- the sums ------------------------------------------------------------------------------------------------------------
FOE = {"side": "enemy", "armor": 2, "creature_kind": "beast"}


def _done(power: contract.Power, foe: dict[str, Any], *, rolled: int = 7, price: int = 4, aside: bool = False,
          material: bool = False) -> int:
    return damage(PowerBlow(power, aside=aside), foe, rolled=rolled, price=price, material=material)


def test_the_worked_blow_of_the_note() -> None:
    itself, carried = _power(), _power(carried_by="weapon")
    resists = {**FOE, "harm": {"resists": ["heat"]}}
    assert _done(itself, FOE) == _done(carried, FOE) == 15
    assert (_done(carried, FOE, material=True), _done(itself, FOE, material=True)) == (12, 15)  # no weapon, no material
    assert _done(itself, resists) == 7 and _done(carried, resists) == 10
    assert _done(carried, resists, material=True) == 7
    assert _done(itself, FOE, aside=True) == 7 and _done(itself, resists, aside=True) == 3


def test_armour_left_over_from_the_weapons_blow_counts_as_its_kind_lets_it() -> None:
    foe = {**FOE, "armor": 5}
    three = [{"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": -12}]
    left = {kind: _done(_power(carried_by="weapon", harm=kind, effect_ops=three), foe, rolled=4, price=3)
            for kind in ("heat", "shock", "mind")}
    from app.apps.rpg.rules import action_points as points

    over = 5 - points.share(4, 3)
    assert left == {"heat": 6 - over, "shock": 6 - over // 2, "mind": 6}


@pytest.mark.parametrize(("kind", "harm_kind", "stands"), [
    ("beast", "toxin", "usual"), ("undead", "toxin", "untouched"), ("construct", "toxin", "untouched"),
    ("undead", "mind", "untouched"), ("vermin", "mind", "untouched"), ("spirit", "mind", "usual"), ("humanoid", "mind", "usual"),
    ("construct", "signal", "usual"), ("beast", "signal", "untouched"),
    ("undead", "spirit", "usual"), ("beast", "spirit", "resisting"), ("construct", "heat", "usual"),
])
def test_how_each_kind_of_creature_stands_to_each_kind_of_harm(kind: str, harm_kind: str, stands: str) -> None:
    assert harm.stance({"kind": kind}, harm_kind) == stands


def test_its_author_has_the_last_word_on_a_creature() -> None:
    golem = {"kind": "construct", "harm": {"minded": True, "resists": ["heat"], "untouched": ["cold"], "weak": ["shock"]}}
    assert [harm.stance(golem, kind) for kind in ("mind", "heat", "cold", "shock")] == ["usual", "resisting", "untouched", "weak"]
    person = {"kind": "person"}
    assert harm.stance(person, "signal") == "untouched"
    assert harm.stance({**person, "harm": {"machine": True}}, "signal") == "usual"
    boss = {**golem, "phases": [{"exposes_weakness": True}]}
    assert harm.stance(boss, "shock") == "usual" and harm.stance({**boss, "exposed": True}, "shock") == "weak"


def test_a_strong_hits_marks() -> None:
    foe: dict[str, Any] = {**FOE, "armor": 9, "unspent": 2}
    assert left_by(foe, "shock") == "jolted" and foe["reacted"] is True and "unspent" not in foe
    assert [left_by(foe, "corrosion") for _ in range(4)] == ["corroded"] * 3 + [""] and harm.worn_away(foe) == 6
    boss = {**FOE, "armor": 9, "boss": True}
    assert [left_by(boss, "corrosion") for _ in range(2)] == ["corroded", ""]


# -- in a fight ----------------------------------------------------------------------------------------------------------
def _simulation(foe: dict[str, Any]) -> dict[str, Any]:
    document = _document()
    simulation = document["simulation_state"]
    simulation["campaign_mechanics"]["creatures"]["creature:troll"] = deepcopy(foe)
    simulation["player_state"].update(level=3, stats={"intelligence": 14}, skills={"weaving": deepcopy(WEAVING)})
    return document


def _met(foe: dict[str, Any], count: int = 1) -> dict[str, Any]:
    document = _simulation(foe)
    met = fight(document["simulation_state"], action="confront", target_ref="troll", turn_key="0")
    assert met is not None
    document, _ = reduce(document, met.changes)
    combat = document["simulation_state"]["combat_state"]
    first = next(actor for actor in combat["participants"] if actor.startswith("enemy:"))
    for index in range(2, count + 1):
        row = {**deepcopy(combat["participants"][first]), "actor_id": f"enemy:creature-troll:{index}", "engaged": []}
        combat["participants"][row["actor_id"]] = row
        combat["initiative_order"].append({"actor_id": row["actor_id"], "initiative": -index, "roll": 1, "bonus": 0})
    return document


def _grid(hero: tuple[int, int], *cells: tuple[int, int], foe: dict[str, Any] = SURE, rows: list[str] = OPEN) -> GridFight:
    return GridFight(_met(foe, len(cells)), rows, hero,
                     {f"enemy:creature-troll:{index}": cell for index, cell in enumerate(cells, 1)})


def _cast(play: GridFight, target: str = "", *, cost: int = 4, **more: Any) -> Any:
    to = more.pop("to", None)
    row = _ability(**more)
    return play.do("ability", target, ability=ability_use.in_fight(row), ability_name=row["name"], cost=cost, to=to)


def _hits(turn: Any) -> list[dict[str, Any]]:
    return [row for row in turn.report.get("hero_did", ()) if row.get("power")]


T1, T2, T3 = (f"enemy:creature-troll:{index}" for index in (1, 2, 3))


def test_a_power_goes_its_own_range_with_its_own_sums_and_no_weapon() -> None:
    turn = _cast(_grid((2, 4), (8, 4)))
    assert not turn.refused, turn.lines
    blow = _hits(turn)[0]
    assert blow["hit"] and blow["carried_by"] == "itself" and blow["harm"] == "heat"
    assert {(row["label"], row["value"]) for row in turn.report["rolls"][0]["terms"]} == {("Intelligence", 2), ("Weaving", 1)}
    assert 10 + 2 + 3 <= blow["damage_applied"] <= 10 + 6 + 3  # its bonus doubled, a common blade's roll, 2 and 1
    assert "Your Fireball hits" in " ".join(turn.lines)


def test_out_of_range_or_sight_is_refused_and_nothing_is_spent() -> None:
    play = _grid((2, 4), (9, 4))
    before = deepcopy(play.document)
    refused = _cast(play)
    assert refused.refused and "reaches 6" in refused.lines[0] and play.document == before
    wall = ["......", "..#...", "......"]
    assert _cast(_grid((0, 1), (4, 1), rows=wall)).refused


def test_what_a_power_cannot_touch_is_refused_unspent() -> None:
    play = _grid((2, 4), (4, 4), foe={**SURE, "creature_kind": "undead"})
    left = play.left
    refused = _cast(play, "troll", harm="mind")
    assert refused.refused and "it has no mind" in refused.lines[0] and play.left == left


def test_one_power_that_strikes_a_turn() -> None:
    play = _grid((2, 4), (4, 4))
    assert not _cast(play).refused
    assert "One ability that strikes" in _cast(play, name="Spark").lines[0]


def test_a_plain_power_is_used_as_often_as_the_points_allow_and_leaves_nothing() -> None:
    row = _ability("Dart", effect_ops=[], plain=True)
    assert contract.power_errors(_tree(row)) == [] and _power(**row).bonus == 0
    assert any("one plain power" in error for error in contract.power_errors(_tree(row, _ability("Jab", effect_ops=[], plain=True))))
    play = _grid((3, 3), (6, 3))
    for _ in range(2):  # both in one turn, and beside them the turn's one power
        turn = _cast(play, **{**row, "harm": "shock"})
        assert not turn.refused and not _hits(turn)[-1].get("mark")
    assert not _cast(play, name="Spark").refused
    document = play.document  # the turn's one power is used, and only the plain one is still offered
    document["state"] = {**document.get("state", {}), "ability_tree": _tree(row, _ability("Spark")),
                         "ability_state": {"unlocked": ["dart", "spark"]}}
    fresh = _grid((3, 3), (6, 3))
    fresh.document["state"] = document["state"]
    assert set(offers.ability_prices(fresh.document)) == {"dart", "spark"} and set(offers.ability_prices(document)) <= {"dart"}
    _cast(fresh, name="Spark")
    assert set(offers.ability_prices(fresh.document)) == {"dart"}
    spent = ability_use.spend({"state": {"ability_tree": _tree(row)}}, row)
    assert [change.ready_at_turn for change in spent if change.type == "ability_used"] == [0]


def test_a_burst_takes_its_middle_whole_and_the_rest_by_half_and_is_paid_for_once() -> None:
    play = _grid((2, 4), (7, 4), (8, 5), (12, 4))
    turn = _cast(play, "", shape="burst", cost=5, to=(7, 4))
    hits = {row["target_id"]: row for row in _hits(turn)}
    assert set(hits) == {T1, T2} and "aside" not in hits[T1] and hits[T2]["aside"]
    assert hits[T2]["damage_applied"] < hits[T1]["damage_applied"] and play.left == 3


def test_a_burst_on_empty_ground_takes_everyone_by_half_and_one_that_catches_nobody_is_refused() -> None:
    play = _grid((2, 4), (7, 4), (9, 4))
    left = play.left
    assert _cast(play, shape="burst", to=(4, 8)).refused and play.left == left
    turn = _cast(play, shape="burst", to=(8, 4))
    assert [row.get("aside") for row in _hits(turn)] == [True, True]


def test_a_line_runs_straight_and_stops_at_a_wall() -> None:
    play = _grid((2, 4), (4, 4), (7, 4), (4, 7))
    assert {row["target_id"] for row in _hits(_cast(play, T1, shape="line"))} == {T1, T2}
    crooked = _grid((2, 4), (4, 5))
    assert "straight or slantwise" in _cast(crooked, shape="line").lines[0]
    rows = ["." * 10, "." * 5 + "#" + "." * 4, "." * 10]
    walled = _grid((1, 1), (3, 1), (7, 1), rows=rows)
    assert {row["target_id"] for row in _hits(_cast(walled, T1, shape="line"))} == {T1}


def test_around_takes_all_beside_the_hero() -> None:
    play = _grid((5, 4), (6, 4), (4, 3), (9, 4))
    assert {row["target_id"] for row in _hits(_cast(play, shape="around"))} == {T1, T2}


def test_a_weakness_to_the_kind_hurts_more_and_leaves_it_reeling_once_a_turn() -> None:
    usual = _hits(_cast(_grid((2, 4), (4, 4))))[0]["damage_applied"]
    play = _grid((2, 4), (4, 4), foe={**SURE, "harm": {"weak": ["heat"]}})
    turn = _cast(play)
    assert _hits(turn)[0]["damage_applied"] == usual + 8  # four more, doubled against a foe
    assert turn.report["weakness"]["weakness"] == "heat" and play.who(T1).get("reeling_until")


def test_a_powers_hinder_waits_for_a_hit() -> None:
    ops = [{"op": "modify_next_check", "check": "enemy_attack", "target": "enemy", "amount": -2, "duration_turns": 2}]
    hexed = _grid((2, 4), (4, 4))
    assert _cast(hexed, name="Hex", carried_by=None, harm="mind", effect_ops=ops).report["hit"]
    assert hexed.who(T1).get("hindered")
    missed = _grid((2, 4), (4, 4), foe={**SURE, "defense": 90})
    turn = _cast(missed, name="Hex", carried_by=None, harm="mind", effect_ops=ops)
    assert not turn.refused and not turn.report["hit"] and not missed.who(T1).get("hindered")


def test_in_a_fight_told_in_text_a_burst_catches_two_more_beside_the_same_one() -> None:
    document = _met(SURE, 4)
    row = _ability(shape="burst")
    turn = fight(document["simulation_state"], action="ability", target_ref="", turn_key="1",
                 ability=ability_use.in_fight(row), ability_name="Fireball", cost=5)
    assert turn is not None and not turn.refused, turn
    assert 1 <= len(_hits(turn)) <= 3


# -- the choices ---------------------------------------------------------------------------------------------------------
def _with(document: dict[str, Any], *abilities: dict[str, Any]) -> dict[str, Any]:
    document.setdefault("state", {}).update(
        ability_tree=_tree(*abilities), ability_state={"unlocked": [row["ability_id"] for row in abilities]})
    return document


def _cards(play: GridFight, monkeypatch: pytest.MonkeyPatch, *abilities: dict[str, Any]) -> list[Any]:
    from app.apps.rpg.session.turn import fight_cards, fighting

    monkeypatch.setattr(fighting, "ground_of", lambda document, written=(): (play.field, None))
    return [card for card in fight_cards.fight_cards(_with(play.document, *abilities)) if card.action.get("family") == "ability"]


def test_a_bursts_choices_name_whom_it_catches_and_the_square_that_catches_more(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _grid((2, 4), (6, 3), (6, 5), (8, 4))
    on_one, between = _cards(play, monkeypatch, _ability(shape="burst"))
    assert on_one.label.startswith("Use Fireball on ") and on_one.catches.startswith("Catches ")
    assert between.label == "Use Fireball between them" and between.catches == "Catches the first Troll, the second Troll and the third Troll by half"
    square = between.action["slots"]["square"] if "slots" in between.action else between.action["square"]
    turn = _cast(play, shape="burst", to=tuple(int(part) for part in square.split(",")))
    assert {row["target_id"] for row in _hits(turn)} == {T1, T2, T3}  # whom the choice named


def test_a_choice_that_can_reach_nobody_says_why(monkeypatch: pytest.MonkeyPatch) -> None:
    card, = _cards(_grid((2, 4), (20, 4)), monkeypatch, _ability())
    assert card.refused and not card.catches


def test_a_power_at_one_is_offered_against_two_it_can_touch(monkeypatch: pytest.MonkeyPatch) -> None:
    cards = _cards(_grid((2, 4), (4, 4), (4, 5), (4, 3)), monkeypatch, _ability())
    assert len(cards) == 2 and not any(card.refused or card.catches for card in cards)
    assert {card.action["second_target_id"] for card in cards} == {T1, T2}

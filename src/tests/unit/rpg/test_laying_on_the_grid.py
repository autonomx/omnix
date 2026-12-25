"""What the grid, the cards and the turn say of a power that leaves something on the ground (docs/rpg/design/fight-tactics.md,
12, 13 and 15): the squares shown are the squares it lies on, where it can't be used it says so and costs nothing, and an
ability that only sends somebody back is a blow with what is in hand."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import aims
from app.apps.rpg.rules.intent.reading import ReadingSlots, SceneView
from app.apps.rpg.rules.party import member_powers
from app.apps.rpg.rules.player.tree import normalized_tree
from app.apps.rpg.rules.powers import card, contract
from app.apps.rpg.session.turn import fight_cards
from app.apps.rpg.session.turn.intent_rows import _slots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.acts.powers import use_ability as resolved
from app.apps.rpg.world.tactical_spatial import grid_turn_summary
from tests.support.rpg_grid import HERO, GridFight
from tests.unit.rpg.test_companions_on_the_grid import FRONT, ROOM, SHARP, T1, TOUGH, _fight
from tests.unit.rpg.test_fight_on_the_grid import BOW, _grid
from tests.unit.rpg.test_foe_powers import MIRA
from tests.unit.rpg.test_grid_orders import _here, _with
from tests.unit.rpg.test_ground_of_a_fight import FIRE, STAYS, WALL, WIDE, _cast, _lit, _on
from tests.unit.rpg.test_powers import _ability, _tree

SHOVE = {"ability_id": "shove", "name": "Shove", "kind": "active", "pushes": 2}
LANCE = _ability("Lance of Coals", range=12, leaves={**WIDE["leaves"]})


def _aimed(play: GridFight, row: dict[str, Any]) -> dict[str, Any]:
    shown = aims.on_the_grid(_with(play, row), play.field, set(play.field.ground), row["ability_id"])
    assert shown["aim"]["power"] == row["ability_id"], shown
    return dict(shown["aim"])


def _blows(turn: Any) -> list[dict[str, Any]]:
    return [row for row in turn.report.get("hero_did", ()) if "hit" in row]


def _use(play: GridFight, row: dict[str, Any], target: str = "", **slots: Any) -> Any:
    document = _with(play, row)
    done = resolved(PlannedAction(mechanic="ability", target_id=row["ability_id"], second_target_id=target,
                                  slots=ReadingSlots(**slots)), document, document["simulation_state"], "I use it.")
    assert done is not None
    return done


# -- on the grid ---------------------------------------------------------------------------------------------------------
def test_a_barrier_is_shown_both_ways_round_and_stands_as_it_was_shown() -> None:
    """Scenario 45."""
    play = _fight(["............", "............", "######.#####", "............", "............"], (6, 4), {}, (6, 0), foe=TOUGH)
    aim = _aimed(play, WALL)
    assert aim["reaches"] == []
    shown = {(tuple(row["cell"]), row["turned"]): {tuple(cell) for cell in row["covers"]} for row in aim["squares"]}
    assert shown[((6, 2), "across")] == {(6, 2)} and len(shown[((3, 3), "across")]) == 2
    assert {turned for _, turned in shown} == {"across", "down"} and ((6, 4), "across") not in shown  # the hero stands there
    for (cell, turned), squares in list(shown.items())[::5]:
        own = deepcopy(play)
        assert not _cast(own, WALL, to=cell, turned=turned).refused and _on(own) == squares, (cell, turned)


def test_a_fire_is_shown_with_whoever_stands_in_it_and_asked_about_as_shown() -> None:
    play = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 5), "role": FRONT}}, (7, 3), foe=TOUGH)
    aim = _aimed(play, WIDE)
    squares = {tuple(row["cell"]): row for row in aim["squares"]}
    assert squares[(8, 4)]["party"] == [MIRA] and "Mira is standing in it" in squares[(8, 4)]["catches"]
    assert squares[(9, 2)]["party"] == [] and len(squares[(9, 2)]["covers"]) == 9
    for cell, row in list(squares.items())[::7]:
        own = deepcopy(play)
        turn = _cast(own, WIDE, to=cell)
        assert list(turn.catching) == row["party"], cell
        assert turn.refused or _on(own) == {tuple(square) for square in row["covers"]}, cell
    lance = {tuple(row["cell"]): row for row in _aimed(play, LANCE)["squares"]}[(7, 3)]
    assert len(lance["covers"]) == 9 and lance["party"] == []
    near = _fight(ROOM, (2, 4), {MIRA: {"cell": (8, 4), "role": FRONT}}, (7, 3), foe=TOUGH)
    row = {tuple(one["cell"]): one for one in _aimed(near, LANCE)["squares"]}[(7, 3)]
    assert row["party"] == [MIRA] and list(_cast(near, LANCE, T1).catching) == [MIRA]


def test_what_a_blow_leaves_lies_under_the_one_it_strikes_wherever_it_is_pointed_and_goes_with_the_fight() -> None:
    play = _fight(ROOM, (2, 4), {}, (6, 4), foe=TOUGH)
    turn = _cast(play, LANCE, T1, to=(9, 1))  # only a burst is put on a square (fight-tactics.md, 11)
    assert not turn.refused and _on(play) == {(x, y) for x in (5, 6, 7) for y in (3, 4, 5)}
    play.who(T1)["hp"] = 1
    for _ in range(12):
        if play.do("attack", T1).ended:
            break
        play.who(T1)["hp"] = 1
        play.do("end_turn")
        if not play.combat["active"]:
            break
    assert play.combat["active"] is False and play.combat["ground"] == []


def test_the_powers_that_leave_something_say_how_they_are_aimed() -> None:
    play = _fight(ROOM, (2, 4), {}, (7, 3), foe=TOUGH)
    shown = aims.on_the_grid(_with(play, WALL, FIRE, LANCE), play.field, set(play.field.ground))
    assert {row["id"]: row["wants"] for row in shown["powers"]} == {
        WALL["ability_id"]: "way", FIRE["ability_id"]: "square", LANCE["ability_id"]: "somebody"}


def test_the_grid_shows_what_lies_there_and_what_a_way_through_it_costs() -> None:
    play = _fight(ROOM, (2, 4), {}, (12, 4), foe=STAYS)
    assert not _cast(play, WALL, to=(8, 4), turned="down").refused
    _lit(play, (4, 4), (4, 5), by=MIRA)
    wall, fire = grid_turn_summary(play.document["simulation_state"], "a", HERO)["ground"]
    assert (wall["kind"], wall["name"], len(wall["cells"]), wall["rounds"]) == ("barrier", "Wall of Ash", 2, 3) and wall["health"]
    assert (fire["kind"], fire["cells"], fire["health"]) == ("hazard", [[4, 4], [4, 5]], "")
    every = set(play.field.ground)
    shown = play.field.choices(play.combat, most=play.left, blow=4, reach=1, shoots=False, seen=every, known=every,
                               simulation=play.document["simulation_state"])
    harm = {tuple(row["cell"]): row["harm"] for row in shown["squares"]}
    assert harm[(4, 4)] == 2 and harm[(3, 4)] == 0 and not harm[(5, 1)]


def test_a_square_or_a_way_in_a_models_answer_is_read_as_if_it_had_none() -> None:
    read = _slots({"family": "ability", "slots": {"square": "8,4", "turned": "down"}}, target="wall_of_ash", scene=SceneView(()), choices=None)
    assert not read.square and not read.turned


def test_a_card_for_a_power_that_only_leaves_something_names_no_one(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (2, 4), {}, (7, 3), foe=TOUGH)
    document = _with(play, WALL, FIRE)
    _here(play, monkeypatch)
    cards = [one for one in fight_cards.fight_cards(document) if one.action.get("family") == "ability"]
    assert {one.action["target_id"] for one in cards} == {WALL["ability_id"], FIRE["ability_id"]}
    assert not any(one.action.get("second_target_id") for one in cards)
    assert not any((one.action.get("slots") or {}).get("square") for one in cards)


# -- where it can't be used ----------------------------------------------------------------------------------------------
def test_with_no_fight_on_it_is_refused_with_its_reason_which_the_list_shows() -> None:
    """Scenario 47."""
    play = _fight(ROOM, (2, 4), {}, (7, 3), foe=TOUGH)
    document = _with(play, FIRE)
    assert "refused" not in card.card(document, FIRE)
    play.document["simulation_state"]["combat_state"] = {}
    before = deepcopy(play.document)
    for target in ("", "npc:somebody"):
        done = _use(play, FIRE, target)
        assert done.refused and done.lines == ["There is no fight to use Bed of Coals in."]
        assert play.document == before | {"state": play.document["state"]}  # nothing paid, no cooldown, no fight begun
        assert len(done.changes) == 1, done.changes  # the turn's own number
    assert card.card(document, FIRE)["refused"] == "There is no fight to use Bed of Coals in."


def test_in_a_text_fight_it_says_there_is_no_ground_for_it() -> None:
    play = _fight(ROOM, (2, 4), {}, None, foe=TOUGH)
    play.combat.pop("on_grid", None)
    document = _with(play, WALL)
    assert card.card(document, WALL)["refused"] == "There is no ground marked out in this fight for Wall of Ash to lie on."


def test_a_guard_may_learn_a_wall_and_not_the_fire_and_a_scholar_both() -> None:
    def fits(role: str, row: dict[str, Any]) -> bool:
        return member_powers.does(row) <= member_powers.FITS.get(role, member_powers.FITS[""])

    assert fits("guard", WALL) and not fits("guard", FIRE)
    assert fits("scholar", WALL) and fits("scholar", FIRE)


# -- a shove -------------------------------------------------------------------------------------------------------------
def _shoved(hit: bool, **more: Any) -> tuple[GridFight, Any]:
    """A shove at a foe beside the hero that hits, or misses, whichever is asked."""
    for at in range(40):
        play = _fight(ROOM, (2, 4), {}, (3, 4), foe={**STAYS, "defense": 14})
        play.key = f"try{at}"
        play.combat["encounter_id"] = f"encounter:{at}"
        turn = _cast(play, {**SHOVE, **more}, T1)
        assert not turn.refused, turn.lines
        if _blows(turn)[0]["hit"] is hit:
            return play, turn
    raise AssertionError("no roll of forty went that way")


def test_a_shove_is_the_weapons_blow_and_moves_whoever_it_hits() -> None:
    """Scenario 48."""
    assert contract.power_errors(_tree(SHOVE)) == []
    play, turn = _shoved(True)
    blow, = _blows(turn)
    assert blow["damage_applied"] > 0 and blow.get("mode") != "shot" and tuple(play.who(T1)["cell"]) == (5, 4)
    play, turn = _shoved(False)
    assert not _blows(turn)[0].get("damage_applied") and tuple(play.who(T1)["cell"]) == (3, 4)


def test_it_is_the_one_ability_that_strikes_of_that_turn() -> None:
    play, _ = _shoved(True)
    play.field.read(play.combat)
    left = play.left
    again = _cast(play, _ability("Fireball"), T1)
    assert again.refused and play.left == left


def test_with_no_squares_it_is_a_plain_blow() -> None:
    play = _fight(ROOM, (2, 4), {}, None, foe=STAYS)
    play.combat.pop("on_grid", None)
    play.who(T1)["engaged"] = ["player"]
    turn = play.do("ability", T1, ability=ability_use.in_fight(SHOVE), ability_name="Shove", cost=4)
    assert _blows(turn) and not [row for row in turn.report["hero_did"] if row.get("kind") == "pushed"]


def test_with_a_bow_in_hand_it_reaches_only_a_foe_beside_and_one_written_as_a_shot_shoots() -> None:
    assert ability_use.in_fight(SHOVE).reach == "melee" and ability_use.in_fight({**SHOVE, "range": "ranged"}).reach == "ranged"
    assert _cast(_grid((2, 4), (6, 4), holding=BOW), SHOVE, T1).refused
    beside, afar = _grid((2, 4), (3, 4), holding=BOW), _grid((2, 4), (5, 4), holding=BOW)
    assert _blows(_cast(beside, SHOVE, T1)) and _blows(_cast(afar, {**SHOVE, "range": "ranged"}, T1))
    assert [play.who(T1)["cell"] for play in (beside, afar)] == [[5, 4], [7, 4]]
    left = [next(row["quantity"] for row in play.document["simulation_state"]["player_state"]["inventory_state"]["items"]
                 if row["item_id"] == "ammo:arrow") for play in (beside, afar)]
    assert left == [20, 19]  # only the shot takes its arrow


def test_nobody_named_is_refused_free_and_a_range_written_survives_the_adoption() -> None:
    play = _fight(ROOM, (2, 4), {}, (3, 4), foe=STAYS)
    play.document["simulation_state"]["combat_state"] = {}
    done = _use(play, SHOVE)
    assert done.refused and done.lines == ["Shove needs a foe to aim at."]
    tree = normalized_tree(_tree({**SHOVE, "range": "ranged"}, {**SHOVE, "ability_id": "plain", "pushes": None, "range": "ranged"}), source="test")
    adopted, plain = tree["abilities"]
    assert (adopted["range"], adopted["pushes"]) == ("ranged", 2) and "range" not in plain
    assert ability_use.in_fight(adopted).reach == "ranged"
    assert list(contract.told(tree, adopted)) == ["pushes"] and contract.told(tree, plain) == {}  # its card says it (section 15)


@pytest.mark.parametrize(("row", "said"), [
    ({**FIRE, "shape": "burst"}, "has no shape and no rolls_with"),
    ({**_ability("Gust", harm=None, carried_by=None, effect_ops=[]), "pushes": 2}, "it pushes, so it has to hit"),
    ({**WALL, "pushes": 1}, "a power that leaves a barrier does nothing else"),
])
def test_what_does_not_go_together_is_sent_back_with_a_sentence(row: dict[str, Any], said: str) -> None:
    assert any(said in error for error in contract.power_errors(_tree(row)))


# -- a finale ------------------------------------------------------------------------------------------------------------
def test_a_barrier_is_no_way_out_of_a_finale_and_a_chasm_is() -> None:
    """Scenario 32."""
    play = _fight(["............", "............", "######.#####", "............", "............"], (6, 4), {}, (6, 0), foe=STAYS)
    play.who(T1)["no_escape"] = True
    assert not _cast(play, WALL, to=(6, 2)).refused and play.field.shut_out(play.combat, T1)
    assert "There is no breaking away" in play.do("flee").lines[0]
    chasm = ["............", "............", "wwwwwwwwwwww", "............", "............"]
    play = _fight(chasm, (6, 4), {MIRA: {"cell": (4, 0), "role": FRONT}}, (6, 0), foe={**SHARP, "moves": "press"})
    play.who(T1)["no_escape"] = True
    assert "There is no breaking away" not in play.do("flee").lines[0]

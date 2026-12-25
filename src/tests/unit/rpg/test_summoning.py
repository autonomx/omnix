"""A creature a power calls to fight for its user (docs/rpg/design/fight-tactics.md, 12): how it comes, whom it goes for,
one at a time, and that it goes with its maker and leaves nothing behind."""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import CombatEnded
from app.apps.rpg.foundation.state.extract import changes_between
from app.apps.rpg.genesis.worlds import power_checks
from app.apps.rpg.genesis.worlds.play_section_checks import creature_findings
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import draft_findings, parse_play_sections, play_sections_document, with_play_sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import distance, foe_powers, spoils, summoning, tactics
from app.apps.rpg.rules.combat.told import fight_told
from app.apps.rpg.rules.combat.exchange_lines import exchange
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.party import member_powers, orders
from app.apps.rpg.rules.powers import card
from tests.support.rpg_grid import ground
from tests.unit.rpg.test_companion_powers import DART, _heal, _party
from tests.unit.rpg.test_companions_on_the_grid import FRONT, ROOM, SHARP, T1, T2, T3, TOUGH, _by, _fight, _struck, _turn
from tests.unit.rpg.test_foe_powers import COLD, MIRA, ONE, Play, _hag, _met, _of
from tests.unit.rpg.test_grid_orders import _with
from tests.unit.rpg.test_ground_of_a_fight import WALL
from tests.unit.rpg.test_laying_on_the_grid import _use
from tests.unit.rpg.test_powers import SURE, _ability, _tree

WOLF = "creature:wolf"
CALL = _ability("Call the Wolf", harm=None, rolls_with=None, carried_by=None, effect_ops=None,
                leaves={"kind": "summon", "creature": WOLF})
HOWL = {"name": "Howl", "power": "magic", "leaves": {"kind": "summon", "creature": WOLF}}
# Its blows do 3 and 4, and one with no name would do 50: which it struck with is told by what it did.
BEAST = {**SURE, "definition_id": WOLF, "name": "Dire Wolf", "kind": "beast", "hp": 30, "max_hp": 30, "damage_min": 50,
         "damage_max": 50, "accuracy_bonus": 90, "attacks": [
             {"name": "Bite", "points": 4, "damage_min": 4, "damage_max": 4}, {"name": "Claw", "points": 2, "damage_min": 3, "damage_max": 3}]}
NAMED = {3, 4}


def _known(play: Any, **more: Any) -> Any:
    """The same world with the wolf in it, and what the foes have of their own read again with it known."""
    simulation = play.document["simulation_state"]
    simulation["campaign_mechanics"]["creatures"][WOLF] = {**deepcopy(BEAST), **more}
    for actor, row in play.combat["participants"].items():
        if actor.startswith("enemy:"):
            kind = simulation["campaign_mechanics"]["creatures"][row["definition_id"]]
            row.update(foe_powers.joined(simulation, {**row, "powers": deepcopy(kind.get("powers") or [])}))
    return play


def _did(rows: list[dict[str, Any]]) -> set[int]:
    return {row["damage_applied"] for row in rows if row.get("hit") and not row.get("power")}


def _cast(play: Any, target: str = "", row: dict[str, Any] = CALL, **more: Any) -> Any:
    return play.do("ability", target, ability=ability_use.in_fight(row), ability_name=row["name"], cost=4, **more)


def _servant(play: Any, maker: str = "player") -> str:
    return summoning.servant_of(play.combat, maker)


def _order(play: Any) -> list[str]:
    return [row["actor_id"] for row in play.combat["initiative_order"]]


# -- on the map ----------------------------------------------------------------------------------------------------------
def test_it_comes_beside_the_hero_and_fights_in_the_same_round() -> None:
    play = _known(_fight(ROOM, (3, 4), {MIRA: {"cell": (3, 6), "role": FRONT}}, (7, 4), foe=TOUGH))
    turn = _cast(play)
    assert not turn.refused, turn.lines
    wolf = _servant(play)
    row = play.who(wolf)
    assert row["side"] == "ally" and row["summoned_by"] == "player" and max(abs(row["cell"][0] - 3), abs(row["cell"][1] - 4)) == 1
    assert _order(play)[:3] == ["player", wolf, MIRA]
    assert "You use Call the Wolf, and the Dire Wolf comes to fight for you." in " ".join(turn.lines)
    done = _turn(play)
    assert T1 in _struck(done, wolf) and _did(_by(done, wolf)) and _did(_by(done, wolf)) <= NAMED


def test_one_at_a_time_and_only_where_there_is_room() -> None:
    play = _known(_fight(ROOM, (3, 4), {}, (12, 4), foe=TOUGH))
    assert not _cast(play).refused
    _turn(play)
    again = _cast(play)
    assert again.refused and again.lines == ["Dire Wolf still fights for you: one at a time."]
    shut = _known(_fight(["###########", "#.#........", "###########"], (1, 1), {}, (8, 1), foe=TOUGH))
    before = deepcopy(shut.document)
    full = _cast(shut)
    assert full.refused and full.lines == ["There is no free square within 2 of you for Call the Wolf."]
    assert shut.document == before


def test_a_creature_the_world_has_lost_costs_nothing_and_the_list_says_why() -> None:
    """Scenario 43, in play."""
    play = _fight(ROOM, (3, 4), {}, (7, 4), foe=TOUGH)
    document = _with(play, CALL)
    before = deepcopy(document)
    done = _use(play, CALL)
    why = "Call the Wolf calls a creature this world hasn't got."
    assert done.refused and done.lines == [why] and play.document == before
    assert card.card(document, CALL)["refused"] == why
    known = _with(_known(play), CALL)
    shown = card.card(known, CALL)
    assert "refused" not in shown and "Dire Wolf" in shown["puts_down"]


def test_with_no_fight_on_it_is_refused_with_its_reason() -> None:
    """Scenario 47, the summoning."""
    play = _known(_fight(ROOM, (2, 4), {}, (7, 3), foe=TOUGH))
    document = _with(play, CALL)
    document["simulation_state"]["combat_state"] = {}
    before = deepcopy(document)
    for target in ("", "npc:somebody"):
        done = _use(play, CALL, target)
        assert done.refused and done.lines == ["There is no fight to use Call the Wolf in."]
    assert play.document == before and card.card(document, CALL)["refused"] == "There is no fight to use Call the Wolf in."


def test_it_goes_with_its_maker_and_a_foes_last_servant_keeps_no_fight_open() -> None:
    """Scenario 17."""
    play = _known(_fight(ROOM, (3, 4), {}, (4, 4), foe={**_hag(HOWL), "hp": 30, "max_hp": 30, "accuracy_bonus": -60}))
    _turn(play)
    wolf = _servant(play, T1)
    assert wolf and play.who(wolf)["side"] == "enemy"
    play.who(T1)["hp"] = 1
    turn = play.do("attack", T1)
    assert turn.ended == "victory", turn.lines
    assert play.who(wolf)["status"] == summoning.GONE and play.who(wolf)["side"] == summoning.OVER
    assert not {"attacks", "phases", "powers"} & fight_told(play.combat)["participants"][wolf].keys()


def test_a_servant_leaves_nothing_teaches_nothing_and_leads_nobody() -> None:
    play = _known(_fight(ROOM, (3, 4), {}, (4, 4), (9, 1), foe=_hag(HOWL)), vulnerabilities=[], level=20)
    _turn(play)
    wolf = _servant(play, T1)
    assert tactics.leader(play.combat, "enemy") in {T1, T2}
    log = [{"kind": "weakness", "weakness": "silver", "actor_id": "player", "target_id": wolf}]
    combat = {**play.combat, "combat_log": log}
    assert spoils.learned(combat, 0, {}) == []
    assert spoils.learned({**combat, "combat_log": [{**log[0], "target_id": T1}]}, 0, {}) != []


def test_it_uses_its_power_on_a_foe_and_strikes_with_a_blow_it_has_a_name_for() -> None:
    """Scenario 29, the creature: its power against a foe first, then a blow it has a name for."""
    play = _known(_fight(ROOM, (3, 4), {}, (7, 4), foe=TOUGH), powers=[{**COLD, "name": "Cold Breath", "range": 6}])
    assert not _cast(play).refused
    wolf = _servant(play)
    done = [row for _ in range(3) for row in _by(_turn(play), wolf)]
    assert {(row["power_name"], row["target_id"]) for row in done if row.get("power")} == {("Cold Breath", T1)}
    assert _did(done) and _did(done) <= NAMED


def test_a_foe_calls_once_while_its_servant_stands() -> None:
    """Scenario 34, the calling."""
    play = _known(_fight(ROOM, (3, 4), {MIRA: {"cell": (3, 6), "role": FRONT}}, (10, 4), foe=_hag(HOWL)))
    called = [row for row in _turn(play) if row.get("kind") == "summoned"]
    assert [row["actor_id"] for row in called] == [T1]
    wolf = _servant(play, T1)
    assert wolf and not foe_powers.powers_of(play.who(wolf))
    assert not [row for _ in range(3) for row in _turn(play) if row.get("kind") == "summoned"]
    play.who(wolf).update(hp=0, status="defeated")
    assert [row for _ in range(4) for row in _turn(play) if row.get("kind") == "summoned"]


def test_a_called_creature_calls_nobody_itself() -> None:
    play = _known(_fight(ROOM, (3, 4), {}, (12, 4), foe=TOUGH), powers=[HOWL, COLD])
    assert not _cast(play).refused
    assert [power["name"] for power in foe_powers.powers_of(play.who(_servant(play)))] == ["Cold Grip"]


def test_a_companion_calls_by_herself_when_none_of_hers_stands() -> None:
    mira = {"cell": (3, 6), "role": "scholar", "level": 5, "powers": [CALL, DART]}
    play = _known(_fight(ROOM, (3, 4), {MIRA: mira}, (8, 6), foe=TOUGH))
    first = _by(_turn(play), MIRA)
    assert [row for row in first if row.get("kind") == "summoned"] and _servant(play, MIRA)
    assert not [row for _ in range(3) for row in _by(_turn(play), MIRA) if row.get("kind") == "summoned"]


def test_told_to_call_she_says_why_she_cant() -> None:
    mira = {"cell": (3, 6), "role": "scholar", "level": 5, "powers": [CALL]}
    play = _fight(ROOM, (3, 4), {MIRA: mira}, (8, 6), foe=TOUGH)

    def told() -> Any:
        play.field.read(play.combat)
        return orders.order(play.document["simulation_state"], MIRA, f"power:{CALL['ability_id']}", ground=play.field)

    lost = told()
    assert lost.refused and lost.lines == ["Call the Wolf calls a creature this world hasn't got."]
    _known(play)
    asked = told()
    assert not asked.refused and asked.lines == ["Mira will use Call the Wolf."]


def test_the_scholar_may_learn_it_and_the_guard_the_wall() -> None:
    tree = _tree(CALL, WALL)
    learns = {role: {power["name"] for power in member_powers.open_to({}, {"npc_id": MIRA, "role": role, "level": 3}, tree)}
              for role in ("guard", "scholar")}
    assert learns == {"guard": {"Wall of Ash"}, "scholar": {"Wall of Ash", "Call the Wolf"}}


# -- in text -------------------------------------------------------------------------------------------------------------
class _Text(Play):
    def do(self, action: str, target: str = "", **more: Any) -> Any:
        self.count += 1
        turn = fight(self.document["simulation_state"], action=action, target_ref=target, turn_key=str(self.count), **more)
        assert turn is not None
        if not turn.refused:
            self.document, _ = reduce(self.document, turn.changes)
        return turn


def test_in_text_it_stands_between_and_strikes_with_the_blows_it_has() -> None:
    """Every third foe goes for it (fight-tactics.md, 14); the others stay with the hero."""
    play = _known(_Text(_met({**SHARP, "damage_min": 1, "damage_max": 1}, count=3)))
    assert not _cast(play).refused
    wolf = _servant(play)
    assert "cell" not in play.who(wolf) and _order(play)[:2] == ["player", wolf]
    report = play.turn("end_turn")
    assert _did(_of(report, wolf)) and _did(_of(report, wolf)) <= NAMED
    struck = {foe: {row["target_id"] for row in _of(report, foe) if "hit" in row} for foe in (T1, T2, T3)}
    assert struck == {T1: {"player"}, T2: {"player"}, T3: {wolf}}


def test_in_text_an_archer_of_that_kind_shoots_only_when_it_has_no_blow() -> None:
    bow = {"name": "Spit", "points": 4, "damage_min": 5, "damage_max": 5, "mode": "shot"}
    for attacks, shoots in (([bow], True), ([bow, {**bow, "name": "Bite", "mode": "blow", "damage_min": 4, "damage_max": 4}], False)):
        play = _known(_Text(_met(SURE)), attacks=attacks)
        assert not _cast(play).refused
        assert distance.shoots_now(play.combat, _servant(play)) is shoots
        assert _did(_of(play.turn("end_turn"), _servant(play))) == {5 if shoots else 4}


def test_in_text_a_foes_servant_goes_when_the_foe_flees_or_yields() -> None:
    play = _known(_Text(_met(_hag(HOWL), count=2)))
    play.turn("end_turn")
    wolf = _servant(play, ONE)
    assert wolf
    play.who(ONE)["status"] = "fled"
    gone = summoning.dismissed(play.combat)
    assert [row["actor_id"] for row in gone] == [wolf] and not _servant(play, ONE)
    said = exchange({"combat_state": play.combat, "other_turns": gone}, {})
    assert said == ["The first Dire Wolf is gone, as the first Troll can keep it here no longer."]


def test_the_companions_power_in_text(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _known(_party(TOUGH, CALL, _heal(), role="scholar"))
    first = _of(play.turn("end_turn"), MIRA)
    assert [row for row in first if row.get("kind") == "summoned"] and _servant(play, MIRA)


def test_the_map_lost_leaves_it_in_the_fight() -> None:
    """Scenario 14, the creature."""
    play = _known(_fight(ROOM, (3, 4), {}, (12, 4), foe=TOUGH))
    assert not _cast(play).refused
    wolf = _servant(play)
    distance.leave_the_grid(play.combat)
    assert "cell" not in play.who(wolf) and distance.in_the_fight(play.who(wolf)) and _servant(play) == wolf
    text = _Text(play.document)
    assert _of(text.turn("end_turn"), wolf)


# -- as the fight gets its map (scenario 20) -------------------------------------------------------------------------------
def _without_squares(play: Any) -> _Text:
    """The fight as it is in the turn that opens it: on the map, and nobody has a square yet."""
    distance.leave_the_grid(play.combat)
    play.combat.pop("off_grid")
    return _Text(play.document)


def test_called_in_the_opening_turn_it_stands_nearest_its_maker_after_the_companions_have_their_squares() -> None:
    play = _known(_fight(ROOM, (3, 4), {MIRA: {"cell": (3, 6), "role": FRONT}}, (9, 4), foe=TOUGH))
    text = _without_squares(play)
    assert not _cast(text).refused
    wolf = _servant(text)
    field = ground(ROOM, (3, 4))
    field.enter(text.combat)
    cells = {actor: tuple(text.who(actor)["cell"]) for actor in (MIRA, wolf, T1)}
    assert len({*cells.values(), (3, 4)}) == 4
    assert all(max(abs(cells[one][0] - 3), abs(cells[one][1] - 4)) == 1 for one in (MIRA, wolf))


def test_with_no_square_free_it_waits_isnt_struck_and_comes_when_one_is() -> None:
    rows = ["###########", "#..#......#", "#####.....#", "###########"]
    play = _known(_fight(rows, (1, 1), {MIRA: {"cell": (2, 1), "role": FRONT}}, (6, 1), foe=TOUGH))
    text = _without_squares(play)
    assert not _cast(text).refused
    wolf = _servant(text)
    play.document = text.document
    play.who(T1)["cell"] = [6, 1]
    play.field.enter(play.combat)
    assert play.who(MIRA).get("cell") and distance.waiting(play.combat, wolf)
    done = [row for _ in range(2) for row in _turn(play)]
    assert not _by(done, wolf) and wolf not in {row.get("target_id") for row in done}
    assert distance.in_the_fight(play.who(wolf)) and distance.waiting(play.combat, wolf)
    play.who(MIRA).update(hp=0, status="defeated")
    _turn(play)
    assert play.who(wolf)["cell"] == [2, 1]


# -- what is made of it ------------------------------------------------------------------------------------------------------
def test_a_fight_won_with_a_servant_about_is_a_victory_and_lists_no_servant() -> None:
    play = _known(_fight(ROOM, (3, 4), {}, (4, 4), foe=TOUGH))
    assert not _cast(play).refused
    before = deepcopy(play.document)
    play.who(T1)["hp"] = 1
    turn = play.do("attack", T1)
    while turn.ended != "victory":
        turn = play.do("attack", T1) if not turn.refused else play.do("end_turn")
    [ended] = [change for change in changes_between(before, play.document) if isinstance(change, CombatEnded)]
    assert ended.outcome == "victory"


# -- the world's rows (scenario 43, and what a creature's own may call) ------------------------------------------------------
STATS = {"level": 3, "hp": 30, "defense": 11, "damage_min": 1, "damage_max": 4, "xp_value": 25}
WITCH = {"id": "creature:witch", "name": "Witch", "threat": "low", "traits": [], "stats": STATS, "powers": [dict(HOWL)]}
WOLVES = {"id": WOLF, "name": "Wolf", "threat": "low", "traits": [], "stats": STATS}


def _findings(*rows: dict[str, Any]) -> list[str]:
    canon = {"bestiary": list(rows)}
    sections, found = parse_play_sections(canon)
    return [*found, *creature_findings(canon, sections)]


def test_a_creatures_power_calls_one_the_world_has_that_calls_nobody() -> None:
    assert _findings(WITCH, WOLVES) == []
    assert _findings(WITCH) == ["play_section_summon_unknown_creature:bestiary:creature:witch"]
    assert _findings(WITCH, {**WOLVES, "powers": [dict(HOWL)]}).count("play_section_summon_summons:bestiary:creature:witch") == 1


@pytest.mark.parametrize("leaves", [{"kind": "summon"}, {"kind": "hazard", "creature": WOLF, "harm": "heat", "damage_min": 1, "damage_max": 2}])
def test_a_summoning_names_its_creature_and_nothing_else_does(leaves: dict[str, Any]) -> None:
    assert _findings({**WITCH, "powers": [{**HOWL, "leaves": leaves}]}, WOLVES)


def test_what_a_power_calls_goes_from_a_bundle_to_a_fight_and_back_through_the_editor() -> None:
    canon: dict[str, Any] = {"bestiary": [WITCH, WOLVES]}
    draft, found = draft_findings(play_sections_document(canon))
    assert draft is not None and found == ()
    again = with_play_sections(canon, draft)
    for world in (canon, again):
        mechanics = bestiary_mechanics(SimpleNamespace(canon=world, revision=1))
        row = mechanics["creatures"]["creature:witch"]["powers"][0]
        assert row["leaves"]["kind"] == "summon" and row["leaves"]["creature"] == WOLF
    assert bundle_version({"canon": again}) == 5


def test_a_tree_that_calls_a_wolf_needs_a_wolf_and_a_note_says_when_it_goes() -> None:
    """Scenario 43, the tree."""
    tree = {"abilities": [CALL]}
    [error] = power_checks.tree_findings({"bestiary": []}, tree)
    assert CALL["ability_id"] in error and WOLF in error
    with_it: dict[str, Any] = {"bestiary": [WOLVES]}
    assert power_checks.tree_findings(with_it, tree) == []
    [error] = power_checks.tree_findings({"bestiary": [{**WOLVES, "powers": [dict(HOWL)]}]}, tree)
    assert "calls" in error
    for canon, note in (({"bestiary": []}, "nobody"), ({"bestiary": [{**WOLVES, "powers": [dict(HOWL)]}]}, "a_summoner")):
        sections, _ = parse_play_sections(canon)
        assert power_checks.tree_notes(canon, sections, tree) == [f"play_section_ability_summons_{note}:progression:{CALL['ability_id']}"]
        assert f"play_section_ability_summons_{note}" in power_checks.TREE_NOTES


def test_the_tree_is_offered_the_creatures_that_can_be_called() -> None:
    canon = {"bestiary": [WOLVES, WITCH, {**WOLVES, "id": "creature:king", "unique": True}]}
    assert [row["id"] for row in power_checks.summonable(canon)] == [WOLF]

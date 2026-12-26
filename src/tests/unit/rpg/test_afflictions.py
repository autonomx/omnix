"""The conditions of a fight (docs/rpg/design/powers.md, section 5): what each does, when it is counted, what landing
again comes to, what it leaves behind, and that no mix of them costs anybody two turns running."""
from __future__ import annotations

from copy import deepcopy
from itertools import combinations
from typing import Any

import pytest

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.combat import afflictions, distance, ground_harm
from app.apps.rpg.rules import action_points as points
from tests.support.rpg_fights import fight
from tests.unit.rpg.test_powers import SURE, T1, T2, T3, _ability, _cast, _grid, _hits, _met

STURDY = {**SURE, "hp": 400}
FAR = {**STURDY, "defense": -40}


def _row(**more: Any) -> dict[str, Any]:
    return {"actor_id": "foe", "side": "enemy", "hp": 40, "max_hp": 40, "creature_kind": "beast", "armor": 2, **more}


def _combat(foe: dict[str, Any] | None = None, *, turn: str = "player") -> dict[str, Any]:
    order = ["player", "foe"]
    return {"active": True, "round": 1, "turn_index": order.index(turn), "current_actor_id": turn,
            "initiative_order": [{"actor_id": actor} for actor in order],
            "participants": {"player": {"actor_id": "player", "side": "party", "hp": 40, "max_hp": 40}, "foe": foe or _row()}}


def _land(combat: dict[str, Any], *kinds: str, target: str = "foe", **more: Any) -> list[str]:
    return [afflictions.land(combat, target, kind, source_id="player", **more) for kind in kinds]


def _on(row: dict[str, Any]) -> dict[str, int]:
    return {told["kind"]: told["turns"] for told in afflictions.told_on(row)}


# -- landing -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", afflictions.KINDS)
def test_each_begins_at_its_length_once_and_one_on_a_boss(kind: str) -> None:
    combat = _combat()
    assert _land(combat, kind) == ["landed"]
    assert _on(combat["participants"]["foe"]) == {kind: afflictions.length(kind)}
    boss = _combat(_row(boss=True))
    _land(boss, kind)
    assert _on(boss["participants"]["foe"]) == {kind: 2 if kind == "off_guard" else 1}


def test_why_one_does_not_land() -> None:
    assert _land(_combat(_row(creature_kind="machine")), "poisoned") == ["untouched"]
    assert _land(_combat(_row(condition_immunities=["Dimmed"])), "dimmed") == ["immune"]
    combat = _combat()
    assert _land(combat, "pinned", "pinned", "nonsense") == ["landed", "already", ""]
    afflictions.end(combat, "foe", ["pinned"])
    assert _land(combat, "pinned") == ["recovering"]


def test_harm_is_worked_out_once_as_it_lands() -> None:
    def worth(foe: dict[str, Any], **more: Any) -> int:
        combat = _combat(foe)
        _land(combat, "burning", **more)
        return afflictions.told_on(combat["participants"]["foe"])[0]["magnitude"]

    assert [worth(_row(), strength=tier) for tier in (1, 2, 4, 9)] == [2, 4, 8, 8]
    assert worth(_row(armor=20), strength=2) == 4 and worth(_row(), strength=2, aside=True) == 2
    assert worth(_row(harm={"resists": ["heat"]}), strength=2) == 2 and worth(_row(harm={"weak": ["heat"]}), strength=2) == 4
    mine = _combat()
    _land(mine, "burning", target="player", strength=1)
    assert afflictions.told_on(mine["participants"]["player"])[0]["magnitude"] == 1


def test_landing_again_keeps_the_longer_and_the_larger_and_renews_no_denial() -> None:
    combat = _combat()
    foe = combat["participants"]["foe"]
    _land(combat, "burning", "slowed", "pinned", strength=3)
    foe["status_effects"][0]["duration_turns"] = foe["status_effects"][1]["duration_turns"] = 1  # on its last turn
    assert _land(combat, "burning", "slowed", "pinned", strength=1) == ["renewed", "renewed", "already"]
    assert _on(foe) == {"burning": 2, "slowed": 2, "pinned": 1}
    assert afflictions.told_on(foe)[0]["magnitude"] == 6


# -- counting ------------------------------------------------------------------------------------------------------------
def test_a_number_is_counted_at_the_turns_end_and_not_at_the_end_of_the_turn_it_landed_in() -> None:
    combat = _combat(turn="foe")
    foe = combat["participants"]["foe"]
    _land(combat, "dimmed", "pinned")
    afflictions.turn_over(foe, lost=False)
    assert _on(foe) == {"dimmed": 2, "pinned": 1}  # both hold through its next whole turn
    afflictions.turn_over(foe, lost=False)
    assert _on(foe) == {"dimmed": 1} and foe["recovering"] == {"pinned": 1}
    _land(combat, "dimmed")  # renewed in its own turn, and on its last
    afflictions.turn_over(foe, lost=False)
    assert _on(foe) == {"dimmed": 2} and "recovering" not in foe


def test_a_denial_ended_early_still_leaves_its_recovery_which_a_lost_turn_does_not_lift() -> None:
    combat = _combat()
    foe = combat["participants"]["foe"]
    _land(combat, "silenced")
    assert afflictions.end(combat, "foe", ["silenced", "burning"]) == ["silenced"]
    afflictions.turn_over(foe, lost=True)
    assert _land(combat, "silenced") == ["recovering"]
    afflictions.turn_over(foe, lost=False)
    assert _land(combat, "silenced") == ["landed"]
    mine = _combat(turn="foe")  # ended in the middle of its own turn: until the end of the one after
    _land(mine, "silenced")
    afflictions.end(mine, "foe", ["silenced"])
    afflictions.turn_over(mine["participants"]["foe"], lost=False)
    assert _land(mine, "silenced") == ["recovering"]


def test_a_new_phase_clears_them_all_and_what_wore_its_armour() -> None:
    combat = _combat(_row(boss=True, corroded=1))
    foe = combat["participants"]["foe"]
    _land(combat, "burning", "pinned", "off_guard")
    afflictions.phase_opened(combat, "foe")
    assert _on(foe) == {} and "corroded" not in foe and foe["recovering"] == {"pinned": 1}


# -- what they do --------------------------------------------------------------------------------------------------------
def test_slowed_always_leaves_the_price_of_a_blow() -> None:
    def left(**more: Any) -> int:
        combat = _combat(_row(**more))
        _land(combat, "slowed")
        return points.foes(combat["participants"]["foe"])

    assert left() == 6 and left(points=6) == 5 and left(points=14) == 12
    assert left(points=6, attacks=[{"name": "Bite", "points": 6, "damage_min": 1, "damage_max": 2}]) == 6
    mine = _combat(_row(side="party"))
    _land(mine, "slowed")
    assert points.foes(mine["participants"]["foe"], least=7) == 7  # a companion's weapon


def test_the_heros_own_turn_is_shorter_while_slowed_and_says_so() -> None:
    play = _grid((2, 4), (12, 4), foe=STURDY)
    full = play.left
    afflictions.land(play.combat, "player", "slowed", source_id=T1)
    assert play.left == full  # this turn's points are dealt out already
    play.do("end_turn")
    assert play.left == full - 2
    parts = play.combat["hero_turn"]["parts"]
    assert ["slowed", -2] in [list(part) for part in parts] and "slowed" in points.told([tuple(part) for part in parts])
    play.do("end_turn")
    play.do("end_turn")
    assert play.left == full


def test_a_power_leaves_what_is_written_on_it_and_a_strong_hit_what_its_kind_does_once() -> None:
    play = _grid((2, 4), (6, 4), foe=STURDY)
    turn = _cast(play, effect_ops=[{"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": -20},
                                   {"op": "apply_status", "status": "dimmed", "target": "enemy"}])
    kinds = {row["kind"]: row["result"] for row in _hits(turn)[0]["conditions"]}
    assert kinds == {"dimmed": "landed", "burning": "landed"}
    said = " ".join(turn.lines)
    assert "burning" in said and "dimmed" in said
    same = _cast(_grid((2, 4), (6, 4), foe=STURDY), effect_ops=[
        {"op": "resource_delta", "resource": "hp", "target": "enemy", "amount": -20},
        {"op": "apply_status", "status": "burning", "target": "enemy"}])
    assert [row["kind"] for row in _hits(same)[0]["conditions"]] == ["burning"]


def test_the_last_foe_may_burn_to_death_and_the_fight_is_over() -> None:
    play = _grid((2, 4), (12, 4), foe=STURDY)
    afflictions.land(play.combat, T1, "burning", source_id="player", strength=4)
    play.who(T1)["hp"] = 3
    turn = play.do("end_turn")
    assert not play.active and "The fire takes 3" in " ".join(turn.lines)
    assert turn.report["other_turns"][0]["kind"] == "condition_harm"


def test_an_area_that_only_silences_says_of_each_what_came_of_it() -> None:
    play = _grid((2, 4), (6, 4), (7, 4), (6, 5), foe=STURDY)
    play.who(T2)["condition_immunities"] = ["silenced"]
    play.who(T3)["defense"] = 90
    turn = _cast(play, T1, name="Hush", shape="burst", carried_by=None, harm=None, effect_ops=[
        {"op": "apply_status", "status": "silenced", "target": "enemy"}])
    results = {row["target_id"]: [one["result"] for one in row.get("conditions", ())] for row in _hits(turn)}
    assert results[T1] == ["landed"] and results[T2] == ["immune"] and not results.get(T3)


def test_a_condition_alone_is_aimed_at_a_foe_though_its_author_names_no_target() -> None:
    turn = _cast(_grid((2, 4), (6, 4), foe=STURDY), carried_by=None, harm=None, effect_ops=[{"op": "apply_status", "status": "dimmed"}])
    assert [one["result"] for one in _hits(turn)[0]["conditions"]] == ["landed"]


def test_a_pinned_hero_goes_nowhere_and_a_silenced_one_uses_no_power() -> None:
    play = _grid((2, 4), (12, 4), foe=STURDY)
    afflictions.land(play.combat, "player", "pinned", source_id=T1)
    afflictions.land(play.combat, "player", "silenced", source_id=T1)
    for action, target in (("close_in", T1), ("charge", T1)):
        refused = play.do(action, target)
        assert refused.refused and "pinned" in refused.lines[0]
    before = play.left
    refused = _cast(play)
    assert refused.refused and "silenced" in refused.lines[0] and play.left == before


def test_mending_a_companion_and_ending_what_is_on_them() -> None:
    play = _grid((2, 4), (12, 4), foe=STURDY)
    play.combat["participants"]["npc:sela"] = {"actor_id": "npc:sela", "name": "Sela", "side": "party", "hp": 5, "max_hp": 20,
                                               "status": "active", "kind": "person"}
    afflictions.land(play.combat, "npc:sela", "burning", source_id=T1)
    row = _ability("Mend", carried_by=None, harm=None, rolls_with=None, effect_ops=[
        {"op": "resource_delta", "resource": "hp", "target": "self", "amount": 6}, {"op": "clear_status", "status": "burning"}])
    turn = play.do("ability", "Sela", ability=ability_use.in_fight(row), ability_name="Mend", cost=3)
    assert not turn.refused and play.who("npc:sela")["hp"] >= 11 and not _on(play.who("npc:sela"))
    assert "Sela" in " ".join(turn.lines)
    # The Vesper-9 playthrough: "I use Triage on Marit", of someone the hero had joined on the road, mended the hero.
    play.combat["participants"]["npc:sela"].update(side="ally", hp=5)
    refused = play.do("ability", "npc:marit", ability=ability_use.in_fight(row), ability_name="Mend", cost=3)
    assert refused.refused and "mends only you" in refused.lines[0]
    play.combat["hero_turn"]["used"] = {}
    play.who("player")["hp"] = 5  # a fight's card names the nearest foe with every ability: the hero mends
    turn = play.do("ability", T1, ability=ability_use.in_fight(row), ability_name="Mend", cost=1)
    assert not turn.refused and play.who("player")["hp"] >= 11 and play.who("npc:sela")["hp"] == 5
    play.combat["hero_turn"]["used"] = {}
    turn = play.do("ability", "Sela", ability=ability_use.in_fight(row), ability_name="Mend", cost=3)
    assert not turn.refused and play.who("npc:sela")["hp"] >= 11


# -- turns lost ----------------------------------------------------------------------------------------------------------
NAMED = {"none": [], "one": [{"name": "Bite", "points": 5, "damage_min": 1, "damage_max": 1}],
         "several": [{"name": "Claw", "points": 3, "damage_min": 1, "damage_max": 1},
                     {"name": "Bite", "points": 5, "damage_min": 1, "damage_max": 1}]}


@pytest.mark.parametrize("most", [6, 8, 14])
@pytest.mark.parametrize("attacks", NAMED)
def test_no_mix_of_conditions_costs_a_foe_two_turns_running(most: int, attacks: str) -> None:
    base = _met(STURDY)
    for pair in combinations(afflictions.KINDS, 2):
        document = deepcopy(base)
        for turn_no in range(6):
            combat = document["simulation_state"]["combat_state"]
            foe = next(actor for actor in combat["participants"] if actor.startswith("enemy:"))
            row = combat["participants"][foe]
            row.update(points=most, attacks=deepcopy(NAMED[attacks]), hp=400, max_hp=400)
            for kind in pair:  # renewed whenever it can be, turn after turn
                afflictions.land(combat, foe, kind, source_id="player", strength=1)
            met = fight(document["simulation_state"], action="end_turn", turn_key=f"m{turn_no}")
            assert met is not None and not met.refused
            document, _ = reduce(document, met.changes)
        combat = document["simulation_state"]["combat_state"]
        lost = sorted({int(row["round"]) for row in combat["combat_log"] if row.get("kind") == "lost_turn"
                       and str(row.get("actor_id")).startswith("enemy:")})
        assert all(later - earlier > 1 for earlier, later in zip(lost, lost[1:])), (pair, lost)


def test_a_foe_owed_a_turn_walks_though_pinned_on_the_map() -> None:
    play = _grid((2, 4), (12, 4), foe=STURDY)
    play.who(T1)["owed_a_turn"] = True  # it lost its last one
    afflictions.land(play.combat, T1, "pinned", source_id="player")
    turn = play.do("end_turn")
    assert not [row for row in turn.report["other_turns"] if row.get("kind") == "lost_turn"]
    assert list(play.who(T1)["cell"]) != [12, 4] and not afflictions.has(play.who(T1), "pinned")


def test_one_pinned_with_nobody_in_reach_loses_its_turn_and_one_beside_the_hero_strikes() -> None:
    away = _grid((2, 4), (12, 4), foe=STURDY)
    afflictions.land(away.combat, T1, "pinned", source_id="player")
    turn = away.do("end_turn")
    assert [row["cause"] for row in turn.report["other_turns"] if row.get("kind") == "lost_turn"] == ["pinned"]
    assert list(away.who(T1)["cell"]) == [12, 4]
    afflictions.land(away.combat, T1, "pinned", source_id="player")
    beside = _grid((2, 4), (3, 4), foe=STURDY)
    distance.engage(beside.combat, "player", T1)
    afflictions.land(beside.combat, T1, "pinned", source_id="player")
    turn = beside.do("end_turn")
    assert not [row for row in turn.report["other_turns"] if row.get("kind") == "lost_turn"]
    assert any(row.get("actor_id") == T1 and "hit" in row for row in turn.report["other_turns"])


def test_a_loss_to_conditions_goes_by_the_campaigns_damage_taken(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules import settings

    monkeypatch.setattr(settings, "percent_of", lambda simulation, name, amount: amount * 2)
    assert ground_harm.as_set({}, {"side": "party"}, 3) == 6 and ground_harm.as_set({}, {"side": "enemy"}, 3) == 3

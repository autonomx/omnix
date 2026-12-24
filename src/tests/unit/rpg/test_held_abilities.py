"""Abilities readied and held (edge-reactions-and-sustain.md, 4): what each is, what it helps, and why it ends."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.apps.rpg.foundation.core import d20
from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import AbilityEnded, AbilityHeld, EffectGained, RestTaken
from app.apps.rpg.rules import ability_use, held_abilities as held
from app.apps.rpg.rules.checks import check
from app.apps.rpg.session.turn.planning import lets_go
from tests.support.rpg_fights import whole_turn
from tests.unit.rpg.test_fight import TROLL, _document

SLOW = {**TROLL, "defense": -20, "armor": 90, "hp": 400, "max_hp": 400}


def _op(check_name: str, amount: int, turns: int | None = None) -> dict[str, Any]:
    return {"op": "modify_next_check", "check": check_name, "amount": amount, **({"duration_turns": turns} if turns else {})}


def _ability(name: str, *ops: dict[str, Any], cooldown: int = 2) -> dict[str, Any]:
    return {"ability_id": name.casefold(), "name": name, "effect_ops": list(ops), "cooldown_turns": cooldown}


SILVER = _ability("Silver", _op("persuade", 3))
TOOL = _ability("Tool", _op("check", 2))
BLINK = _ability("Blink", _op("stealth", 3, 2))
CRY = _ability("Cry", _op("melee_attack", 3, 2), _op("enemy_attack", -3, 2))
FRIEND = _ability("Friend", {"op": "modify_relationship", "amount": 3})


def _campaign(hp: int = 50) -> dict[str, Any]:
    document = _document(hp=hp)
    document["simulation_state"]["campaign_mechanics"]["creatures"]["creature:troll"] = SLOW
    return document


def _use(document: dict[str, Any], ability: dict[str, Any]) -> dict[str, Any]:
    used = ability_use.out_of_fight(document, ability)
    assert not used.refused, used.lines
    return reduce(document, used.changes)[0]


def _try(document: dict[str, Any], kind: str, key: str = "k"):
    outcome = check(document["simulation_state"], kind, "", turn_key=key)
    return reduce(document, outcome.changes)[0], outcome


def _later(document: dict[str, Any], minutes: int) -> dict[str, Any]:
    simulation = document["simulation_state"]
    environment = {**simulation.get("environment", {}),
                   "absolute_minutes": int(simulation.get("environment", {}).get("absolute_minutes") or 0) + minutes}
    return {**document, "simulation_state": {**simulation, "environment": environment}}


def _fights(document: dict[str, Any], action: str, key: str, ability: dict[str, Any] | None = None):
    spent: list[Any] = []
    if ability is not None:
        spent = ability_use.spend(document, ability)
        document, _ = reduce(document, spent)
    document, turn, last = whole_turn(document, action=action, target_ref="troll", turn_key=key,
                                      **({"ability": ability_use.in_fight(ability), "ability_name": ability["name"]}
                                         if ability else {}))
    assert not turn.refused
    return document, turn if turn is last else replace(turn, changes=[*turn.changes, *last.changes], lines=last.lines,
                                                       ended=last.ended)


def _ended(changes: list[Any]) -> list[tuple[str, str]]:
    return [(change.name, change.cause) for change in changes if isinstance(change, AbilityEnded)]


def test_an_ability_is_readied_held_or_the_storys_by_its_effects() -> None:
    assert held.uses(SILVER).readied == {"persuade": 3}
    assert held.uses(BLINK).sustained == {"sneak": 3, "steal": 3}
    assert held.uses(_ability("Long", _op("persuade", 3)) | {"sustained": True}).sustained == {"persuade": 3}
    assert held.uses(CRY).sustained == {"melee_blow": 3} and not held.uses(CRY).story  # its hindrance runs as before
    assert held.story_only(FRIEND) and not held.story_only(SILVER)
    assert held.uses(_ability("Odd", _op("luck", 3))).story == (0,)  # a name no rule knows
    assert held.story_only({**SILVER, "kind": "passive"})


def test_a_readied_ability_is_spent_by_the_next_check_of_its_kind_and_no_other() -> None:
    document = _use(_campaign(), SILVER)
    document, climbed = _try(document, "climb")
    assert held.readied(document["simulation_state"]) and not _ended(climbed.changes)
    document, persuaded = _try(document, "persuade")
    assert _ended(persuaded.changes) == [("Silver", "spent")] and "spending Silver" in persuaded.lines[0]
    assert {"label": "Silver", "value": 3} in persuaded.rolls[0]["terms"]
    assert not held.readied(document["simulation_state"])
    assert not _ended(_try(document, "persuade", "again")[1].changes)


def test_a_check_takes_the_largest_help_alone_and_spends_only_that() -> None:
    document = _use(_use(_campaign(), SILVER), TOOL)
    assert set(held.readied(document["simulation_state"])) == {"persuade", "check"}  # two kinds wait together
    document, first = _try(document, "persuade")
    assert first.record["bonus"] - _try(_campaign(), "persuade")[1].record["bonus"] == 3
    assert _ended(first.changes) == [("Silver", "spent")] and set(held.readied(document["simulation_state"])) == {"check"}
    boosted, _ = reduce(document, [EffectGained(kind="boost:climb", amount=2, expires_at=10_000_000)])
    assert not _ended(_try(boosted, "climb")[1].changes)  # a boost as large: nothing is spent


def test_sneaking_help_covers_stealing_and_stealing_help_not_sneaking() -> None:
    sneaky = _use(_campaign(), _ability("Soft", _op("stealth", 3)))
    assert _ended(_try(sneaky, "steal")[1].changes) == [("Soft", "spent")]
    thief = _use(_campaign(), _ability("Dip", _op("steal", 3)))
    assert not _ended(_try(thief, "sneak")[1].changes)


def test_readying_the_same_kind_again_replaces_the_first_and_an_hour_ends_it() -> None:
    document = _use(_campaign(), SILVER)
    again = ability_use.out_of_fight(document, _ability("Gold", _op("persuade", 1)))
    assert _ended(again.changes) == [("Silver", "replaced")]
    late = _later(document, 60)
    assert _ended(held.lived(late["simulation_state"], [], resting=False)) == [("Silver", "ran_out")]
    assert not _ended(_try(late, "persuade")[1].changes)


def test_holding_a_second_ability_ends_the_first_and_a_refused_one_changes_nothing() -> None:
    document = _use(_campaign(), BLINK)
    assert ability_use.not_ready(document, BLINK) == "You are holding Blink already."
    dear = {**CRY, "resource_cost": {"mana": 99}}
    assert ability_use.out_of_fight(document, dear).refused
    used = ability_use.out_of_fight(document, CRY)
    assert _ended(used.changes) == [("Blink", "replaced")] and used.lines[-1].startswith("You hold Cry")
    with pytest.raises(Exception, match="one ability at a time"):
        reduce(document, [change for change in used.changes if isinstance(change, AbilityHeld)])


def test_a_held_abilitys_cooldown_begins_as_it_ends() -> None:
    document = _use(_campaign(), BLINK)
    changes, lines = held.let_go(document["simulation_state"], "Blink")
    assert lines == ["You let go of Blink."]
    document, _ = reduce(document, changes)
    assert ability_use.not_ready(document, BLINK) == "Blink is not ready yet (2 more turns)."
    assert held.let_go(document["simulation_state"]) == ([], ["You are not holding anything to let go of."])


@pytest.mark.parametrize(("counted", "turns"), [(True, 2), (False, 3)])
def test_one_a_rest_ends_waits_no_turn_more_than_one_let_go(counted: bool, turns: int) -> None:
    """A rest, the hour and a fall are read once the turn is counted; in a fight the turn under way is still to count."""
    document = _use(_campaign(), BLINK)
    changes = held.lived(document["simulation_state"], [RestTaken(location_id="loc:road")], resting=True, counted=counted)
    document, _ = reduce(document, changes)
    assert ability_use.not_ready(document, BLINK) == f"Blink is not ready yet ({turns} more turns)."


def test_a_rest_and_the_hour_end_what_is_held() -> None:
    simulation = _use(_campaign(), BLINK)["simulation_state"]
    assert not held.lived(simulation, [], resting=False)
    assert _ended(held.lived(simulation, [RestTaken(location_id="loc:road")], resting=False)) == [("Blink", "rested")]
    assert _ended(held.lived(_later({"simulation_state": simulation}, 61)["simulation_state"], [], resting=False)) == [("Blink", "ran_out")]


def test_a_held_blow_counts_once_on_its_own_turn_and_for_ten_turns_after() -> None:
    document, _ = _fights(_campaign(), "attack", "0")
    plain = _fights(document, "attack", "1")[1].report["rolls"][0]["bonus"]
    striking = {**CRY, "effect_ops": [*CRY["effect_ops"], {"op": "resource_delta", "target": "target", "resource": "hp", "amount": -4}]}
    document, used = _fights(document, "ability", "1", striking)
    assert used.report["rolls"][0]["bonus"] == plain + 3  # once, not twice
    helped = 0
    for turn in range(2, 14):
        document["simulation_state"]["player_state"]["resources"]["hp"]["current"] = 50
        document, struck = _fights(document, "attack", str(turn))
        helped += struck.report["rolls"][0]["bonus"] == plain + 3
        if _ended(struck.changes):
            assert _ended(struck.changes) == [("Cry", "ran_out")] and "Cry runs out." in struck.lines
    assert helped == 10


def test_a_heavy_blow_ends_what_is_held(monkeypatch) -> None:
    document = _use(_campaign(hp=12), BLINK)
    document["simulation_state"]["campaign_mechanics"]["creatures"]["creature:troll"] = {
        **SLOW, "damage_min": 6, "damage_max": 6, "accuracy_bonus": 90}
    document, turn = _fights(document, "attack", "0")
    if not _ended(turn.changes):
        document, turn = _fights(document, "defend", "1")
    assert _ended(turn.changes)[0][0] == "Blink" and _ended(turn.changes)[0][1] in {"heavy_blow", "downed"}
    assert not held.sustained(document["simulation_state"])


def test_a_strong_shock_ends_what_is_held() -> None:
    """A foe's shock leaves the hero jolted, and breaks what they hold whether or not it is a power (powers.md, 4)."""
    document = _use(_campaign(hp=400), BLINK)
    document["simulation_state"]["campaign_mechanics"]["creatures"]["creature:troll"] = {
        **SLOW, "damage_min": 1, "damage_max": 1, "accuracy_bonus": 90,
        "powers": [{"name": "Arc", "power": "magic", "harm": "shock", "damage_min": 1, "damage_max": 1, "points": 4, "rest": 1}]}
    ends: list[tuple[str, str]] = []
    for key in range(3):
        document, turn = _fights(document, "attack", str(key))
        ends += _ended(turn.changes)
    assert ends == [("Blink", "shock")] and not held.sustained(document["simulation_state"])


def test_help_for_blows_ends_with_the_fight_and_help_for_checks_goes_on() -> None:
    weak = {**TROLL, "defense": -20, "hp": 1, "max_hp": 1}
    for ability, over in ((CRY, [("Cry", "fight_over")]), (BLINK, [])):
        document = _use(_campaign(), ability)
        document["simulation_state"]["campaign_mechanics"]["creatures"]["creature:troll"] = weak
        for key in range(12):
            document, turn = _fights(document, "attack", str(key))
            if turn.ended:
                break
        assert turn.ended == "victory" and _ended(turn.changes) == over
        assert "held" not in document["simulation_state"]["combat_state"]


def test_the_storys_alone_costs_nothing_and_says_so() -> None:
    document = _campaign()
    free = {**FRIEND, "resource_cost": {"mana": 99}, "requires_skill": {"skill_id": "charm"}}
    used = ability_use.out_of_fight(document, free)
    assert not used.refused and [change.type for change in used.changes] == ["ability_used"]
    assert used.lines == ["You use Friend.", ability_use.STORY_ONLY]
    assert ability_use.cooldown(free, document) == 0


def test_letting_go_is_read_from_the_words_only_when_they_name_what_is_held() -> None:
    for said in ("I let go of Blink.", "let go", "Stop using Blink", "release blink", "let it go"):
        assert (lets_go(said, "blink", "Blink") is not None) == (said != "let it go"), said
    for said in ("I let go of the rope", "drop the sword", "drop", "I stop using the sword"):
        assert lets_go(said, "blink", "Blink") is None, said
    assert lets_go("let go", "", "") is None
    unheld = lets_go("I let go of Talk to the Moth", "", "", ["Talk to the Moth"])  # ten minutes went on "you try it"
    assert unheld is not None and (unheld.mechanic, unheld.question) == ("clarify", "You are not keeping Talk to the Moth going.")


def test_help_is_called_by_what_it_helps() -> None:
    assert held.helps_words(held.uses(_ability("Any", _op("check", 5, 2))).sustained) == "+5 to any check"
    assert held.helps_words(held.uses(BLINK).sustained) == "+3 to sneaking and stealing"
    assert held.helps_words(held.uses(_ability("Know", _op("attack", 3, 2))).sustained) == "+3 to blows of any kind"
    assert d20.ADVANTAGE == "advantage"

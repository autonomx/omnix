"""Combat depth (evolution roadmap EV-2): weaknesses that work, resistances, boss phases, no escape, a boss left
regaining part of its health, guarding another, and a companion's order in a fight."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import GuardSet, PhaseEntered
from tests.support.rpg_fights import fight
from tests.support.rpg_fights import whole_turn

# A foe that barely hurts back and stands a long fight: what each mechanic does is seen in it.
WIGHT = {"definition_id": "creature:wight", "name": "Glass Wight", "level": 2, "hp": 60, "defense": 2,
         "damage_min": 1, "damage_max": 1, "accuracy_bonus": -5,
         "vulnerabilities": [{"trigger_tag": "unpolished iron", "aliases": ["unpolished iron", "raw iron"],
                              "effect": "stun"}]}
ECHO = {"definition_id": "creature:echo", "name": "Echo", "level": 1, "hp": 400, "defense": 1, "damage_min": 1,
        "damage_max": 1, "resists": ["plain steel"]}
ARCHON = {"definition_id": "creature:archon", "name": "Archon", "level": 10, "hp": 100, "defense": 2, "damage_min": 1,
          "damage_max": 1, "accuracy_bonus": -5, "no_escape": True, "recovers": 0.5, "boss": True,
          "phases": [{"at": 0.9, "defense_bonus": 1, "damage_bonus": 1, "told": "It splits into two."},
                     {"at": 0.5, "calls_ally": True, "exposes_weakness": True}],
          "vulnerabilities": [{"trigger_tag": "shared witnessed truth", "aliases": ["shared truth"], "effect": "stun"}]}
TYRANT = {**ARCHON, "definition_id": "creature:tyrant", "name": "Tyrant", "no_escape": False, "phases": []}
SWORD = {"item_id": "item:sword", "name": "Steel Sword", "quantity": 1,
         "equipment": {"slot": "main_hand", "material": "plain steel", "stats": {"damage_min": 6, "damage_max": 6}}}


def _document(*, companion: dict | None = None, weapon: dict | None = None) -> dict[str, Any]:
    items = [weapon] if weapon else []
    return {
        "state": {"turn_count": 3, "player": {"level": 3}}, "manifest": {}, "runtime_state": {},
        "simulation_state": {
            "location_id": "loc:road",
            "campaign_mechanics": {"creatures": {row["definition_id"]: row for row in (WIGHT, ECHO, ARCHON, TYRANT)}},
            "world_model": {"locations": {"loc:road": {"name": "The Road", "present_npcs": []}},
                            "npcs": {"npc:liora": {"name": "Liora Fen"}}},
            "player_state": {"location_id": "loc:road", "hp": 50, "level": 3, "xp": 0, "xp_to_next": 400,
                             "resources": {"hp": {"current": 50, "max": 50}},
                             "party_state": {"companions": [companion]} if companion else {},
                             "inventory_state": {"items": items,
                                                 "equipment": {"main_hand": weapon["item_id"]} if weapon else {}}},
        },
    }


def _turn(document: dict, action: str, target: str, key: int, **kwargs: Any):
    turn = fight(document["simulation_state"], action=action, target_ref=target, turn_key=str(key), **kwargs)
    assert turn is not None
    return reduce(document, turn.changes)[0], turn


def _whole(document: dict, action: str, target: str, key: int, **kwargs: Any):
    document, _, last = whole_turn(document, action=action, target_ref=target, turn_key=str(key), **kwargs)
    return document, last


def test_a_weakness_used_stuns_the_foe_and_is_told() -> None:
    document, opened = _turn(_document(), "attack", "creature:wight", 0)
    hits = 0
    for key in range(1, 8):
        document, turn = _turn(document, "attack", "creature:wight", key, weakness="raw iron")
        log = document["simulation_state"]["combat_state"]["combat_log"]
        if any(row.get("kind") == "weakness" for row in log):
            hits += 1
            assert any("is its weakness" in line for line in turn.lines)
            break
    assert hits == 1
    # A weakness it does not have is no weakness used.
    document, turn = _turn(_document(), "attack", "creature:wight", 0, weakness="silver")
    assert not any(row.get("kind") == "weakness" for row in document["simulation_state"]["combat_state"]["combat_log"])


def test_a_weakness_tried_is_told_when_the_blow_misses_or_fells() -> None:
    def struck(**foe: int) -> list[str]:
        document, _ = _turn(_document(), "attack", "creature:wight", 0)
        for row in document["simulation_state"]["combat_state"]["participants"].values():
            if row.get("side") == "enemy":
                row.update(foe)
        return _turn(document, "attack", "creature:wight", 1, weakness="raw iron")[1].lines

    assert any(line == "You try for its weakness, raw iron, and it comes to nothing." for line in struck(defense=400))
    assert any(line == "You use its weakness as you strike: raw iron." for line in struck(defense=-40, hp=1))


def test_of_a_weakness_with_many_names_the_one_tried_is_told() -> None:
    """The Hollowmere playtest: "You try for its weakness, rhythm, silence, severance, fed_marrow, and it comes to
    nothing": a world gives one creature several names of what it is weak to."""
    from app.apps.rpg.rules.wording import weakness_told

    row = {"trigger_tag": "rhythm, silence, fed_marrow", "aliases": ["rhythm", "silence", "fed_marrow"]}
    assert weakness_told(row) == "rhythm, silence and fed marrow"
    assert weakness_told(row, "Fed_Marrow") == "fed marrow"
    assert weakness_told(row, row["trigger_tag"]) == "rhythm"  # the card gives the tag, and names the first
    assert weakness_told({"trigger_tag": "frost"}, "frost") == "frost"


def test_defending_with_too_little_of_the_turn_left_is_told() -> None:
    """The Hollowmere playtest: "I defend and watch how it moves", after a power, ended the round without a word of it."""
    document, _ = _turn(_document(weapon=SWORD), "attack", "creature:wight", 0)
    combat = document["simulation_state"]["combat_state"]
    combat["hero_turn"]["points_left"] = 1
    assert any("too little of your turn is left" in line for line in _turn(document, "defend", "", 1)[1].lines)
    assert not any("too little" in line for line in _turn(document, "end_turn", "", 1)[1].lines)


def test_a_beaten_foe_searched_has_nothing_more() -> None:
    from app.apps.rpg.rules.combat.aftermath import beaten_here

    document, _ = _turn(_document(), "attack", "creature:wight", 0)
    assert beaten_here(document["simulation_state"], "creature:wight") == ""  # still on its feet
    for row in document["simulation_state"]["combat_state"]["participants"].values():
        if row.get("side") == "enemy":
            row.update(defense=-40, hp=1)
    document, _ = _turn(document, "attack", "creature:wight", 1)
    told = beaten_here(document["simulation_state"], "creature:wight")
    assert told.startswith("Anything the ") and told.endswith("There is nothing more to find on it.")
    assert beaten_here(document["simulation_state"], "creature:other") == ""


def test_a_blow_at_a_kind_just_beaten_here_calls_up_no_other() -> None:
    document, _ = _turn(_document(), "attack", "creature:wight", 0)
    for row in document["simulation_state"]["combat_state"]["participants"].values():
        if row.get("side") == "enemy":
            row.update(defense=-40, hp=1)
    document, _ = _turn(document, "attack", "creature:wight", 1)
    assert document["simulation_state"]["combat_state"]["active"] is False
    _, again = _turn(document, "attack", "creature:wight", 2)
    assert again.refused and again.lines == ["The Lesser Glass Wight is already down. To fight another of its kind, hunt for one."]
    _, other = _turn(document, "attack", "creature:echo", 2)
    assert not other.refused
    _, later = _turn(document, "attack", "creature:wight", 20)
    assert not later.refused
    # A quest for three of them: the next is as near as the last, until the count is full.
    quest = {"quest_id": "quest:wights", "status": "active", "steps": [{"id": "clear", "all_of": [
        {"defeat": "creature:wight", "count": 3}]}], "progress": {"counts": {"creature:wight": 1}}}
    document["simulation_state"]["quest_state"] = {"quests": [quest]}
    assert not _turn(document, "attack", "creature:wight", 2)[1].refused
    quest["progress"]["counts"]["creature:wight"] = 3
    assert _turn(document, "attack", "creature:wight", 2)[1].refused


def test_what_a_foe_resists_blunts_a_weapon_of_that_material() -> None:
    document, turn = _turn(_document(weapon=SWORD), "attack", "creature:echo", 0)
    blows = [row for row in document["simulation_state"]["combat_state"]["combat_log"]
             if row.get("actor_id") == "player" and row.get("hit")]
    for _ in range(6):
        if blows:
            break
        document, turn = _turn(document, "attack", "creature:echo", len(blows) + 1)
        blows = [row for row in document["simulation_state"]["combat_state"]["combat_log"]
                 if row.get("actor_id") == "player" and row.get("hit")]
    assert blows and blows[0]["resisted"] is True and blows[0]["damage_applied"] == 3  # 6, halved


def test_a_boss_fights_in_phases_and_no_escape_is_had_from_a_finale() -> None:
    document, turn = _turn(_document(weapon={**SWORD, "equipment": {**SWORD["equipment"], "material": ""}}),
                           "attack", "creature:archon", 0)
    phases: list[PhaseEntered] = []
    for key in range(1, 40):
        refused = fight(document["simulation_state"], action="flee", turn_key=str(key))
        assert refused is not None and refused.refused and "no breaking away" in refused.lines[0]
        document, turn = _turn(document, "attack", "creature:archon", key)
        phases += [change for change in turn.changes if isinstance(change, PhaseEntered)]
        if len(phases) == 2 or turn.ended:
            break
    assert [phase.phase for phase in phases] == [1, 2]
    archon = document["simulation_state"]["combat_state"]["participants"]["enemy:creature-archon:1"]
    assert archon["phase"] == 2 and archon["exposed"] is True and archon["defense"] == 3
    assert any(row.get("ally_id") for row in document["simulation_state"]["combat_state"]["combat_log"]
               if row.get("kind") == "phase")  # the second phase called an echo of it


def test_a_boss_left_keeps_part_of_its_wounds() -> None:
    document, _ = _turn(_document(weapon={**SWORD, "equipment": {**SWORD["equipment"], "material": ""}}),
                        "attack", "creature:tyrant", 0)
    for key in range(1, 60):
        document, turn = _whole(document, "attack", "creature:tyrant", key)
        hp = document["simulation_state"]["combat_state"]["participants"]["enemy:creature-tyrant:1"]["hp"]
        if hp <= 140:
            break
    for key in range(60, 90):
        document, turn = _turn(document, "flee", "", key)
        if turn.ended == "fled":
            break
    assert turn.ended == "fled"
    left = document["simulation_state"]["combat_state"]["left"]["creature:tyrant"]
    assert hp < left < 200 and left == hp + (200 - hp + 1) // 2  # half of what it lost, regained (rounded up)
    again, _ = _turn(document, "attack", "creature:tyrant", 99)
    assert again["simulation_state"]["combat_state"]["participants"]["enemy:creature-tyrant:1"]["hp"] <= left


def test_one_of_the_party_guards_another_and_takes_the_blows_aimed_at_them() -> None:
    liora = {"npc_id": "npc:liora", "name": "Liora Fen", "hp": 30, "max_hp": 30}
    document, _ = _whole(_document(companion=liora), "attack", "creature:wight", 0)
    document, turn = _turn(document, "defend", "npc:liora", 1)
    assert GuardSet(guard_id="player", guarded_id="npc:liora") in turn.changes
    assert turn.lines[0] == "You stand guard over Liora Fen."
    participants = document["simulation_state"]["combat_state"]["participants"]
    assert participants["player"]["guards"] == "npc:liora"
    aimed = [row for row in document["simulation_state"]["combat_state"]["combat_log"] if row.get("guarded_by")]
    assert all(row["target_id"] == "player" for row in aimed)  # what was aimed at her fell on the hero


def test_a_companion_ordered_to_guard_the_hero_or_flank_fights_so() -> None:
    guarding = {"npc_id": "npc:liora", "name": "Liora Fen", "hp": 30, "max_hp": 30, "stance": "guard"}
    document, _ = _turn(_document(companion=guarding), "attack", "creature:wight", 0)
    assert document["simulation_state"]["combat_state"]["participants"]["npc:liora"]["guards"] == "player"
    flanking = {**deepcopy(guarding), "stance": "flank"}
    document, _ = _turn(_document(companion=flanking), "attack", "creature:wight", 0)
    row = document["simulation_state"]["combat_state"]["participants"]["npc:liora"]
    assert row["flanking"] is True and "guards" not in row


def test_the_level_budgets_are_derived_or_authored_and_set_the_road_s_encounters() -> None:
    from app.apps.rpg.rules.budgets import budget, creature_findings, derived, encounter_fits

    simulation = _document()["simulation_state"]
    one, five = derived(1), derived(5)
    assert one.creature.hp.holds(10) and five.creature.hp.holds(28)  # the bestiary's own threat numbers
    assert five.danger.high > one.danger.high and five.group_member.hp.high < five.creature.hp.high
    assert budget(simulation, 3) == derived(3)  # a world that writes none
    authored = {**derived(3).model_dump(), "danger": {"low": 0, "high": 10}}
    simulation["world_model"]["budgets"] = [authored]
    assert budget(simulation, 3).danger.high == 10
    assert not encounter_fits(simulation, [{"budget_cost": 25}], 3) and encounter_fits(simulation, [{"budget_cost": 5}], 3)
    assert creature_findings(simulation, {"definition_id": "creature:x", "level": 1, "hp": 400, "damage_max": 4,
                                          "defense": 10}) == ["creature:x: hp 400 is outside 7-14 for level 1"]


def test_a_companion_guards_the_one_of_the_party_they_were_told_to_guard() -> None:
    liora = {"npc_id": "npc:liora", "name": "Liora Fen", "hp": 30, "max_hp": 30, "stance": "guard", "guards": "npc:dace"}
    dace = {"npc_id": "npc:dace", "name": "Dace", "hp": 30, "max_hp": 30, "stance": "follow"}
    document = _document(companion=liora)
    document["simulation_state"]["player_state"]["party_state"]["companions"].append(dace)
    document["simulation_state"]["world_model"]["npcs"]["npc:dace"] = {"name": "Dace"}
    document, _ = _turn(document, "attack", "creature:wight", 0)
    assert document["simulation_state"]["combat_state"]["participants"]["npc:liora"]["guards"] == "npc:dace"
    alone = {**deepcopy(liora), "guards": "npc:gone"}  # a ward not in the fight: they guard the hero
    document, _ = _turn(_document(companion=alone), "attack", "creature:wight", 0)
    assert document["simulation_state"]["combat_state"]["participants"]["npc:liora"]["guards"] == "player"


def test_a_foe_named_for_a_companion_s_blow_is_struck_once_then_the_order_is_spent() -> None:
    from app.apps.rpg.foundation.state.changes import CompanionOrdered
    from app.apps.rpg.rules.combat.others import target_of

    combat = {"participants": {"npc:liora": {"side": "party", "hp": 30, "strike_at": "creature:b"},
                               "creature:a": {"side": "enemy", "hp": 5}, "creature:b": {"side": "enemy", "hp": 5}}}
    assert target_of(combat, "npc:liora") == "creature:b"
    combat["participants"]["creature:b"]["hp"] = 0  # fallen: back to the first foe standing
    assert target_of(combat, "npc:liora") == "creature:a"
    striking = {"npc_id": "npc:liora", "name": "Liora Fen", "hp": 30, "max_hp": 30, "stance": "follow",
                "strike_at": "creature:wight"}
    document, turn = _whole(_document(companion=striking), "attack", "creature:wight", 0)
    assert CompanionOrdered(npc_id="npc:liora", order="strike at", stance="strike") in turn.changes
    companion = document["simulation_state"]["player_state"]["party_state"]["companions"][0]
    assert "strike_at" not in companion and companion["stance"] == "follow"
    assert "strike_at" not in document["simulation_state"]["combat_state"]["participants"]["npc:liora"]


def test_a_member_s_health_is_their_calling_s_and_grows_two_a_level_past_it() -> None:
    from app.apps.rpg.rules.combat.fighters import member_health, member_level

    assert member_level(1) == 1 and member_level(6) == 5
    assert member_health({"role": "guard"}, 1) == 22 and member_health({"role": "guard"}, 5) == 26
    assert member_health({"role": "baker"}, 1) == 10 and member_health({"role": "baker"}, 3) == 14


def test_a_member_down_when_the_fight_ends_comes_round_at_one_wounded_or_battered_after_a_loss() -> None:
    from app.apps.rpg.rules.combat.exchange_lines import _blow
    from app.apps.rpg.rules.combat.aftermath import come_round

    liora = {"npc_id": "npc:liora", "name": "Liora Fen", "hp": 0, "max_hp": 22}
    simulation = _document(companion=liora)["simulation_state"]
    combat = {"participants": {"npc:liora": {"side": "party", "hp": 0, "name": "Liora Fen"},
                               "creature:wight": {"side": "enemy", "hp": 0, "name": "Glass Wight"}}}
    assert _blow(combat, {"actor_id": "creature:wight", "target_id": "npc:liora", "hit": True, "defeated": True,
                          "damage_applied": 5}).endswith("Liora Fen falls unconscious.")
    conditions: dict = {}
    assert come_round(simulation, combat, conditions, "victory", []) == (["Liora Fen comes round, wounded."], [])
    assert combat["participants"]["npc:liora"]["hp"] == 1
    assert [row["kind"] for row in conditions["npc:liora"]] == ["wounded"]
    combat["participants"]["npc:liora"]["hp"] = 0
    assert come_round(simulation, combat, {}, "defeat", []) == (["Liora Fen comes round, battered."], [])
    combat["participants"]["npc:liora"]["hp"] = 0
    combat["defeat"] = {"hardcore": True}  # the campaign ends: nobody comes round
    assert come_round(simulation, combat, {}, "defeat", []) == ([], [])


def test_a_member_who_left_the_party_between_blows_fights_no_more() -> None:
    from app.apps.rpg.rules.fight_core import living_party_ids

    liora = {"npc_id": "npc:liora", "name": "Liora Fen", "hp": 30, "max_hp": 30}
    document, _ = _turn(_document(companion=liora), "attack", "creature:wight", 0)
    combat = document["simulation_state"]["combat_state"]
    assert combat["participants"]["npc:liora"]["member"] is True and "npc:liora" in living_party_ids(combat)
    document["simulation_state"]["player_state"]["party_state"]["companions"] = []  # a deed she would not stand
    assert combat.get("active") is True
    document, turn = _turn(document, "attack", "creature:wight", 1)
    row = document["simulation_state"]["combat_state"]["participants"]["npc:liora"]
    assert row["status"] == "left"
    assert not [entry for entry in turn.report.get("other_turns") or () if entry.get("actor_id") == "npc:liora"]

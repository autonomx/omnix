"""Whom each side strikes (docs/rpg/design/combat.md, combat depth part 1): foe tactics chosen every turn from the
fight as it stands, companion roles with orders first, and one guard rule for both sides, never redirecting twice."""
from __future__ import annotations

from app.apps.rpg.rules.combat.tactics import (
    foe_target, guard_of, leader, member_role, member_target, tactics_of,
)


def _combat(**foes: dict) -> dict:
    participants = {
        "player": {"actor_id": "player", "side": "party", "hp": 30, "max_hp": 40, "status": "active"},
        "npc:ines": {"actor_id": "npc:ines", "side": "party", "hp": 20, "max_hp": 20, "status": "active"},
        "npc:dace": {"actor_id": "npc:dace", "side": "party", "hp": 22, "max_hp": 22, "status": "active"},
        **{actor: {"actor_id": actor, "side": "enemy", "status": "active", "hp": 10, "max_hp": 10, **row}
           for actor, row in foes.items()},
    }
    return {"participants": participants, "combat_log": [],
            "initiative_order": [{"actor_id": actor} for actor in participants]}


def _blow(combat: dict, actor: str, target: str, kind: str = "attack") -> None:
    combat["combat_log"].append({"kind": kind, "actor_id": actor, "target_id": target, "hit": True})


def test_tactics_come_from_the_author_else_a_persons_calling_else_the_creatures_name() -> None:
    assert tactics_of({"tactics": "caster"}) == "caster"
    assert tactics_of({"kind": "person", "tags": ["fighter"]}) == "weakest"
    assert tactics_of({"kind": "person", "tags": ["townsfolk"]}) == "nearest"
    assert tactics_of({"name": "Echo Wolf"}) == "pack"
    assert tactics_of({"name": "Rootbound Knight"}) == "nearest"


def test_weakest_wolves_switch_to_ines_when_her_health_drops_below_the_heros() -> None:
    combat = _combat(**{"enemy:wolf": {"tactics": "weakest", "definition_id": "creature:wolf"}})
    assert foe_target(combat, "enemy:wolf") == "player"  # 30/40 is the lowest share
    combat["participants"]["npc:ines"]["hp"] = 8
    assert foe_target(combat, "enemy:wolf") == "npc:ines"


def test_a_caster_hunting_foe_goes_for_who_used_an_ability_or_healed_since_its_last_turn() -> None:
    combat = _combat(**{"enemy:witch": {"tactics": "caster"}})
    _blow(combat, "enemy:witch", "player")
    combat["combat_log"].append({"kind": "heal", "actor_id": "npc:ines"})
    assert foe_target(combat, "enemy:witch") == "npc:ines"
    _blow(combat, "enemy:witch", "npc:ines")
    assert foe_target(combat, "enemy:witch") == "player"  # nothing used since: nearest


def test_a_pack_strikes_with_the_first_of_its_kind_and_an_avenger_strikes_who_struck_its_side() -> None:
    combat = _combat(**{"enemy:a": {"tactics": "weakest", "definition_id": "creature:wolf"},
                        "enemy:b": {"tactics": "pack", "definition_id": "creature:wolf"},
                        "enemy:c": {"tactics": "avenge", "definition_id": "creature:boar"}})
    combat["participants"]["npc:dace"]["hp"] = 5
    assert foe_target(combat, "enemy:b") == foe_target(combat, "enemy:a") == "npc:dace"
    assert foe_target(combat, "enemy:c") == "player"
    _blow(combat, "npc:ines", "enemy:a")
    assert foe_target(combat, "enemy:c") == "npc:ines"


def test_the_leader_is_marked_else_the_highest_level_and_a_side_of_one_has_none() -> None:
    combat = _combat(**{"enemy:a": {"level": 2}, "enemy:b": {"level": 4}})
    assert leader(combat) == "enemy:b"
    combat["participants"]["enemy:a"]["leads"] = True
    assert leader(combat) == "enemy:a"
    assert leader(_combat(**{"enemy:a": {}})) == ""


def test_one_guard_rule_a_companion_takes_the_wolfs_blow_and_a_bandit_protects_its_leader() -> None:
    combat = _combat(**{"enemy:boss": {"level": 5}, "enemy:guard": {"level": 2, "tactics": "protect"}})
    combat["participants"]["npc:dace"]["guards"] = "player"
    assert guard_of(combat, "player") == "npc:dace"
    assert guard_of(combat, "enemy:boss") == "enemy:guard"
    assert guard_of(combat, "enemy:guard") == ""  # it guards the leader, not itself
    combat["participants"]["npc:dace"]["hp"] = 0
    assert guard_of(combat, "player") == ""  # someone down guards no one
    _blow(combat, "player", "enemy:boss")
    assert foe_target(combat, "enemy:guard") == "player"  # it strikes whoever struck its leader


def test_members_act_by_their_role_after_their_orders() -> None:
    assert member_role({"role": "bodyguard"}, ranged=False, heals=False, numbers_rank="fighter") == "protector"
    assert member_role({"role": "hunter"}, ranged=False, heals=False, numbers_rank="fighter") == "front"
    assert member_role({"role": "hunter"}, ranged=True, heals=False, numbers_rank="fighter") == "ranged"
    assert member_role({"role": "scholar"}, ranged=False, heals=False, numbers_rank="townsfolk") == "keeps_back"
    combat = _combat(**{"enemy:a": {"hp": 9}, "enemy:b": {"hp": 3}})
    assert member_target(combat, "npc:ines", "ranged") == "enemy:b"  # the least health left
    assert member_target(combat, "npc:dace", "keeps_back") == ""  # holds back, guarding
    _blow(combat, "enemy:a", "npc:dace")
    assert member_target(combat, "npc:dace", "keeps_back") == "enemy:a"  # strikes only what came for them
    combat["participants"]["npc:ines"]["strike_at"] = "enemy:a"
    assert member_target(combat, "npc:ines", "ranged") == "enemy:a"  # the order first


def test_one_who_keeps_back_goes_for_the_foe_they_are_told_to_strike() -> None:
    from app.apps.rpg.rules.combat.others import _aimed

    combat = _combat(**{"enemy:a": {}, "enemy:b": {}})
    _blow(combat, "enemy:a", "npc:dace")
    assert _aimed(combat, "npc:dace", "keeps_back", None, quiet=True, blows=[]) == ""  # not beside them: they stay where they are
    combat["participants"]["npc:dace"]["strike_at"] = "enemy:b"
    assert _aimed(combat, "npc:dace", "keeps_back", None, quiet=True, blows=[]) == "enemy:b"


def test_a_protector_guards_the_most_hurt_below_half_else_the_hero_and_a_front_member_goes_for_their_attacker() -> None:
    combat = _combat(**{"enemy:a": {}, "enemy:b": {}})
    member_target(combat, "npc:dace", "protector")
    assert combat["participants"]["npc:dace"]["guards"] == "player"
    combat["participants"]["npc:ines"]["hp"] = 4
    _blow(combat, "enemy:b", "npc:ines")
    assert member_target(combat, "npc:dace", "protector") == "enemy:b"  # strikes whoever attacks the one guarded
    assert combat["participants"]["npc:dace"]["guards"] == "npc:ines"
    assert member_target(combat, "player", "front") == "enemy:b"
    combat["participants"]["npc:dace"]["ordered_guard"] = True
    combat["participants"]["npc:dace"]["guards"] = "player"
    member_target(combat, "npc:dace", "protector")
    assert combat["participants"]["npc:dace"]["guards"] == "player"  # an order's ward stays

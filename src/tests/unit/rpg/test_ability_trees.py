"""A world's growth tree (docs/rpg/design/ability-trees.md): the checker, what ranks do in checks and fights, the
growth services (augments, respec), the version 20 upgrade, and World Forge's draft with its aimed repairs."""
from __future__ import annotations

import copy
import json

from app.apps.rpg.foundation.state import reduce
from app.apps.rpg.foundation.state.changes import (
    AugmentInstalled,
    AugmentRemoved,
    ItemAdded,
    ItemRemoved,
    PointsRefunded,
    PurseChanged,
)
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.player import progression, services
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.player.growth import (
    choose_path,
    generic_tree,
    hero_skill_rows,
    infer_character_identity,
    seat_hero,
    seat_state,
    world_tree,
)


def _cyber_raw() -> dict:
    """A small world's tree as a writer would draft it (a city of implants, guns and data), in the vocabulary."""
    def ranks(*rows: list[tuple[str, int]]) -> list[dict]:
        return [{"rank": index + 1, "effects": [{"effect": name, "amount": amount} for name, amount in row]}
                for index, row in enumerate(rows)]

    weapon = ranks([("hit", 1)], [("damage", 2)], [("hit", 1)], [("critical", 1)], [("hit", 1), ("damage", 1)])
    check = ranks([("check", 1)], [("check", 1)], [("check", 1)], [("check", 1)], [("check", 2)])

    def ability(ability_id: str, path: str, tier: int, **extra) -> dict:
        return {"ability_id": ability_id, "name": ability_id.replace("_", " ").title(), "description": "It does it.",
                "path_id": path, "tier": tier, "level_required": growth_tree.TIER_LEVEL[tier], "purpose": "damage",
                "effect_ops": [{"dimension": "resources", "op": "resource_delta", "target": "target", "resource": "hp",
                                "amount": -10}], "resource_cost": {"stamina": 6}, "cooldown_turns": 1, "points": 4, **extra}

    return {
        "tree_id": "neon_city", "power_source": "technology",
        "pools": {"stamina": {"label": "Stamina"}, "power": {"label": "RAM"}},
        "paths": [
            {"path_id": "gunslinger", "name": "Gunslinger", "capability": "combat", "summary": "Fast hands.",
             "skills": ["pistols", "reflexes"]},
            {"path_id": "netrunner", "name": "Netrunner", "capability": "technical", "summary": "Into the net.",
             "skills": ["netrunning", "hardware"]},
            {"path_id": "face", "name": "Face", "capability": "influence", "summary": "Smiles and lies.",
             "skills": ["streetwise", "bluff"]},
        ],
        "skills": [
            {"skill_id": "pistols", "name": "Pistols", "role": "weapon", "words": ["pistol", "smartgun", "revolver"],
             "ranks": weapon},
            {"skill_id": "reflexes", "name": "Reflexes", "role": "defense", "pool": "stamina",
             "ranks": ranks([("defense", 1)], [("pool", 5)], [("defense", 1)], [("defense", 1)], [("defense", 1)])},
            {"skill_id": "netrunning", "name": "Netrunning", "role": "power", "pool": "power",
             "ranks": ranks([("pool", 5)], [("cost", 2)], [("pool", 5)], [("cooldown", 1)], [("pool", 5)])},
            {"skill_id": "hardware", "name": "Hardware", "role": "check", "checks": ["pick_lock", "search"],
             "ranks": check},
            {"skill_id": "streetwise", "name": "Streetwise", "role": "check", "checks": ["persuade", "haggle"],
             "ranks": check},
            {"skill_id": "bluff", "name": "Bluff", "role": "check", "checks": ["deceive"], "ranks": check},
        ],
        "abilities": [
            ability("quickdraw", "gunslinger", 1, requires_skill={"skill_id": "pistols", "rank": 1}),
            ability("ricochet", "gunslinger", 2, prerequisites=["quickdraw"]),
            ability("dead_eye", "gunslinger", 2, requires_skill={"skill_id": "pistols", "rank": 2},
                    requires_augment="smartlink"),
            ability("short_circuit", "netrunner", 1, resource_cost={"power": 8},
                    requires_skill={"skill_id": "netrunning", "rank": 1}),
            ability("black_ice", "netrunner", 2, resource_cost={"power": 12},
                    requires_skill={"skill_id": "netrunning", "rank": 2}),
            ability("ghost_protocol", "netrunner", 3, resource_cost={"power": 14}, prerequisites=["black_ice"]),
            ability("smooth_talk", "face", 1),
            ability("fixer_contacts", "face", 2, prerequisites=["smooth_talk"]),
            ability("everyone_owes_you", "face", 4, requires_skill={"skill_id": "streetwise", "rank": 4}),
        ],
        "augments": [{"augment_id": "smartlink", "name": "Smartlink", "description": "A gun-sight in the eye.",
                      "value": 400}],
        "augment_rules": {"item_kind": "cyberware", "installer": ["ripperdoc"]},
        "respec": {"service": ["fixer", "trainer"]},
    }


def _cyber_tree() -> dict:
    tree, errors = growth_tree.checked_tree(_cyber_raw(), source="world")
    assert errors == []
    return tree


def test_a_role_written_as_one_string_is_its_words() -> None:
    raw = _cyber_raw()
    raw["augment_rules"]["installer"] = "Ripperdoc"
    raw["respec"] = {"service": "Fixer, Street Trainer"}
    tree, errors = growth_tree.checked_tree(raw, source="world")
    assert errors == []
    assert tree["augment_rules"]["installer"] == ["ripperdoc"]
    assert tree["respec"]["service"] == ["fixer", "street trainer"]
    raw["respec"] = {"service": " , "}
    assert "respec: service lists the words for who retrains a hero (a role)" in growth_tree.checked_tree(
        raw, source="world")[1]


def test_the_model_s_answer_declares_every_part_of_the_tree_and_keeps_it() -> None:
    from app.apps.rpg.genesis.worlds.progression_authoring import TreeAnswer

    declared = set(TreeAnswer.model_json_schema()["properties"])
    assert {"power_source", "augments", "augment_rules", "respec"} <= declared
    raw = _cyber_raw()
    raw["respec"] = {"service": "Fixer"}
    answer = TreeAnswer.model_validate(raw).model_dump()
    assert answer["respec"]["service"] == ["Fixer"]
    tree, errors = growth_tree.checked_tree(answer, source="world")
    assert errors == []
    assert tree["augments"] and tree["augment_rules"]["installer"] == ["ripperdoc"]


def _document(tree: dict, *, path: str, level: int = 1, points: int = 0, copper: int = 0,
              present: tuple[tuple[str, str], ...] = (), items: list | None = None) -> dict:
    seated = seat_hero(tree, path_id=path, level=level)
    people = {npc_id: {"name": npc_id.title(), "role": role} for npc_id, role in present}
    return {"manifest": {}, "simulation_state": {
        "player_state": {"level": level, "unspent_points": points or seated["unspent_points"], "growth": seated["growth"],
                         "skills": seated["skills"], "location_id": "loc:here",
                         "stats": {"strength": 10, "dexterity": 12, "constitution": 14, "charisma": 10},
                         "resources": {"hp": {"current": 30, "max": 30}, "stamina": {"current": 40, "max": 40},
                                       "mana": {"current": 20, "max": 20}},
                         "inventory_state": {"items": list(items or []), "currency": {"copper": copper}}},
        "world_model": {"npcs": people},
        "present_npc_state": {"location_id": "loc:here", "present_npc_ids": [npc for npc, _ in present]}},
        "state": {"player": {"skills": {}}, "ability_tree": tree, "ability_state": seated["ability_state"],
                  "hotbar": seated["hotbar"]}}


def _hero(document: dict) -> dict:
    return document["simulation_state"]["player_state"]


# -- the checker -------------------------------------------------------------------------------------------------------
def test_the_generic_tree_is_valid_plain_and_seats_every_path() -> None:
    tree = generic_tree()
    assert growth_tree.validate_tree(tree) == [] and tree["source"] == "generic"
    assert tree["pools"] == {"stamina": {"label": "Stamina"}, "power": {"label": "Focus"}}
    shown = [row.get(key, "") for row in (*growth_tree.skills(tree).values(), *growth_tree.abilities(tree).values(),
                                          *growth_tree.paths(tree)) for key in ("name", "description", "summary")]
    words = json.dumps(shown).casefold()  # the power pool is stored as mana; the player reads its label
    assert not any(word in words for word in ("mana", "spell", "magic", "hack", "cyber", "frost"))
    for path in growth_tree.paths(tree):
        seated = seat_hero(tree, path_id=path["path_id"])
        first = path["skills"][0]
        assert seated["skills"][first]["level"] == 1 and len(seated["ability_state"]["unlocked"]) == 2


def test_a_world_tree_in_its_own_words_passes_and_power_is_stored_as_mana() -> None:
    tree = _cyber_tree()
    assert growth_tree.abilities(tree)["short_circuit"]["resource_cost"] == {"mana": 8}
    assert growth_tree.pool_label(tree, "mana") == "RAM"
    assert growth_tree.abilities(tree)["dead_eye"]["capability"] == "combat"  # its path's
    assert growth_tree.abilities(tree)["dead_eye"]["dimensions"] == ["resources"]  # from its operations


def test_the_checker_names_each_problem_in_words_a_writer_can_repair() -> None:
    raw = _cyber_raw()
    raw["skills"][0]["ranks"][0]["effects"] = [{"effect": "fireball", "amount": 9}]
    raw["skills"][3]["ranks"][1]["effects"] = [{"effect": "hit", "amount": 1}]  # a check skill does not hit
    raw["abilities"][8]["requires_skill"] = {"skill_id": "streetwise", "rank": 2}  # a capstone needs rank 4
    raw["abilities"][1]["prerequisites"] = ["short_circuit"]  # another path's
    raw["abilities"][2]["requires_augment"] = "neural_jack"
    raw["paths"] = raw["paths"][:2]
    _, errors = growth_tree.checked_tree(raw, source="world")
    joined = "\n".join(errors)
    assert "paths: 3 to 4 paths" in joined
    assert "skill pistols rank 1: effect must be one of hit, damage" in joined
    assert "skill hardware: hit is a weapon or a power skill's effect" in joined
    assert "ability everyone_owes_you: a capstone needs rank 4 in a skill of its path" in joined
    assert "ability ricochet: prerequisite short_circuit is on another path" in joined
    assert "ability dead_eye: requires_augment names an augment the tree does not have" in joined
    assert "skill streetwise: on no path" in joined
    # A rank a model wrote in words is a finding to repair, not a crash.
    worded = _cyber_raw()
    worded["skills"][0]["ranks"][0]["rank"] = "one"
    worded["abilities"][0]["tier"] = "first"
    _, errors = growth_tree.checked_tree(worded, source="world")
    assert "skill pistols: ranks 1 to 5, each once" in errors


def test_a_ranks_numbers_and_an_abilitys_are_held_to_their_budgets() -> None:
    raw = _cyber_raw()
    raw["skills"][0]["ranks"] = [{"rank": rank, "effects": [{"effect": "hit", "amount": 2}]} for rank in range(1, 6)]
    raw["abilities"][0]["effect_ops"][0]["amount"] = -40  # tier 1: at most 16
    _, errors = growth_tree.checked_tree(raw, source="world")
    assert "skill pistols: hit adds up to 10 over five ranks, more than 5" in errors
    assert "ability quickdraw: a tier 1 resource_delta amount is from 1 to 16 (signed)" in errors


# -- what ranks do -------------------------------------------------------------------------------------------------------
def test_the_weapons_skill_is_the_one_whose_words_its_name_has() -> None:
    skills = hero_skill_rows(_cyber_tree(), {"pistols": 2})
    assert growth_tree.weapon_skill(skills, {"heavy", "pistol"}) == "pistols"
    assert growth_tree.weapon_skill(skills, {"katana"}) == "pistols"  # else the best weapon skill
    assert growth_tree.hero_effects(skills["pistols"]) == {"hit": 1, "damage": 2}
    assert growth_tree.weapon_skill(hero_skill_rows(generic_tree(), {}), {"smartgun"}) == "archery"


def test_a_check_counts_the_skill_that_covers_it() -> None:
    from app.apps.rpg.rules.checks import _bonus

    document = _document(_cyber_tree(), path="face")
    simulation = document["simulation_state"]
    assert _bonus(simulation, "persuade", "", "") == (1, "streetwise")  # Streetwise 1 (free), charisma +0
    assert _bonus(simulation, "climb", "", "") == (0, "")  # no skill of this world covers climbing


def test_a_critical_rank_makes_a_natural_19_a_hit_that_adds_the_weapons_most() -> None:
    from app.apps.rpg.rules.combat import blows, fighters
    from app.apps.rpg.rules import action_points as points

    document = _document(_cyber_tree(), path="gunslinger")
    _hero(document)["skills"]["pistols"]["level"] = 4
    simulation = document["simulation_state"]
    combat = {"participants": {"player": {"actor_id": "player", "side": "party"},
                               "enemy:x": {"actor_id": "enemy:x", "side": "enemy", "hp": 99, "max_hp": 99,
                                           "defense": 99, "armor": 0}}, "encounter_id": "e"}
    from app.apps.rpg.foundation.core import d20

    original, core = blows.deterministic_roll, d20.deterministic_roll
    try:  # the blow's d20 comes through the shared rules core (rules/rolls.py), its damage through the fight
        blows.deterministic_roll = d20.deterministic_roll = lambda seed, low, high: 19 if high == 20 else low
        blow = blows.strike(simulation, combat, {}, "player", "enemy:x")
    finally:
        blows.deterministic_roll, d20.deterministic_roll = original, core
    numbers = fighters.numbers_of(simulation, combat, "player")
    assert numbers["critical"] == 1 and blow["hit"] and blow.get("critical")
    # its roll with the weapon's most added, at bare hands' price of three points (action-points.md, 3)
    assert blow["damage_applied"] == points.share(numbers["damage_min"] + numbers["damage_max"], points.BARE_HANDS)


def test_a_landed_blow_and_a_turn_on_guard_are_practice() -> None:
    from app.apps.rpg.rules.combat.fight import BLOW_PRACTICE, _practice

    document = _document(_cyber_tree(), path="gunslinger")
    simulation = document["simulation_state"]
    held_back = {"max_points": 8, "points_left": 8, "acted": False}
    changes, _ = _practice(simulation, held_back)  # a turn with every point kept
    assert [(change.skill_id, change.xp) for change in changes] == [("reflexes", BLOW_PRACTICE)]
    assert _practice(simulation, {"max_points": 8, "points_left": 0, "acted": True}) == ([], [])  # nothing landed
    changes, _ = _practice(simulation, {"max_points": 8, "points_left": 0, "acted": True, "landed": ["pistols"]})
    assert [(change.skill_id, change.xp) for change in changes] == [("pistols", BLOW_PRACTICE)]  # once, however many landed


# -- abilities in use ----------------------------------------------------------------------------------------------------
def test_an_ability_needing_an_augment_waits_for_it_and_its_skill_makes_it_cheaper() -> None:
    tree = _cyber_tree()
    document = _document(tree, path="netrunner", level=3)
    document["state"]["ability_state"]["unlocked"] += ["dead_eye", "black_ice"]
    dead_eye, black_ice = growth_tree.abilities(tree)["dead_eye"], growth_tree.abilities(tree)["black_ice"]
    assert ability_use.not_ready(document, dead_eye) == "Dead Eye needs your Smartlink installed."
    _hero(document)["growth"]["augments"] = ["smartlink"]
    assert ability_use.not_ready(document, dead_eye) == ""
    assert ability_use.costs(black_ice, document) == {"mana": 12}
    _hero(document)["skills"]["netrunning"]["level"] = 2  # rank 2: abilities that need it cost 2 less
    assert ability_use.costs(black_ice, document) == {"mana": 10}
    _hero(document)["resources"]["mana"]["current"] = 4
    assert ability_use.not_ready(document, black_ice) == "Black Ice needs 10 RAM; you have 4."


def test_using_an_ability_is_practice_in_its_skill() -> None:
    tree = _cyber_tree()
    document = _document(tree, path="netrunner")
    changes = ability_use.spend(document, growth_tree.abilities(tree)["short_circuit"])
    practised = [change for change in changes if change.type == "skill_progressed"]
    assert [(change.skill_id, change.xp) for change in practised] == [("netrunning", ability_use.PRACTICE_PER_USE)]


# -- the services --------------------------------------------------------------------------------------------------------
def test_an_augment_is_installed_by_the_worlds_installer_for_money_and_an_hour() -> None:
    tree = _cyber_tree()
    implant = {"item_id": "item:smartlink", "name": "Smartlink", "quantity": 1}
    alone = _document(tree, path="gunslinger", copper=1000, items=[implant])
    assert services.install(alone, "smartlink").lines == ["Installing Smartlink needs a ripperdoc here."]
    poor = _document(tree, path="gunslinger", copper=10, items=[implant], present=(("doc", "Ripperdoc"),))
    assert services.install(poor, "smartlink").lines == ["Doc asks 2 gold to install Smartlink; you have 1 silver."]
    document = _document(tree, path="gunslinger", copper=1000, items=[implant], present=(("doc", "street ripperdoc"),))
    done = services.install(document, "smartlink")
    assert done.changes == [PurseChanged(delta_copper=-200, reason="Doc installed Smartlink",
                                         counterparty="sink:service"),
                            ItemRemoved(item_id="item:smartlink", definition_id="item:smartlink"),
                            AugmentInstalled(augment_id="smartlink")]
    assert done.minutes == services.INSTALL_MINUTES
    document, _ = reduce(document, done.changes)
    assert _hero(document)["growth"]["augments"] == ["smartlink"]
    assert services.install(document, "smartlink").lines == ["Your Smartlink is already installed."]
    # The world's own price to install, when it sets one, is the price.
    priced = copy.deepcopy(_cyber_raw())
    priced["augment_rules"]["install_price"] = 150
    priced_tree, errors = growth_tree.checked_tree(priced, source="world")
    assert not errors and services.price_to_install(priced_tree, {"value": 400}) == 150
    out = services.remove(document, "smartlink")
    assert AugmentRemoved(augment_id="smartlink") in out.changes
    assert any(isinstance(change, ItemAdded) and change.fields["augment_id"] == "smartlink" for change in out.changes)


def test_an_installer_supplies_an_augment_the_hero_does_not_carry_and_room_is_limited() -> None:
    tree = _cyber_tree()
    document = _document(tree, path="gunslinger", copper=1000, present=(("doc", "Ripperdoc"),))
    assert services.install(document, "smartlink").changes[0] == PurseChanged(
        delta_copper=-600, reason="Doc installed Smartlink", counterparty="sink:service")
    full = _document(tree, path="gunslinger", copper=1000, present=(("doc", "Ripperdoc"),))
    _hero(full)["growth"]["augments"] = ["a", "b", "c", "d", "e"]  # 3 + constitution +2
    assert services.install(full, "smartlink").lines == ["You have no room for another augment (5 of 5)."]


def test_several_buys_named_in_one_line_are_made_in_turn() -> None:
    """The Vesper-9 playthrough: "I learn Black Ice, Ping and Short Circuit" was asked back about."""
    from app.apps.rpg.session.turn import intent

    document = _document(_cyber_tree(), path="gunslinger", level=3, points=4)
    choices = intent._all_growth(document)
    said = intent._each_named(document, choices, "I learn Black Ice, Smooth Talk, and Ricochet")
    assert said == "ability:black_ice+ability:smooth_talk+ability:ricochet"
    assert intent._each_named(document, choices, "I learn Smooth Talk") == ""
    done = progression.spend_times(document, said, None)
    assert not done.refused and any("Smooth Talk" in line for line in done.lines)
    assert any("Black Ice" in line and "needs" in line for line in done.lines), done.lines
    grown, _ = reduce(document, done.changes)
    assert {"smooth_talk", "ricochet"} <= set(grown["state"]["ability_state"]["unlocked"])


def test_a_power_taught_here_is_learned_of_its_teacher_when_the_line_says_no_points(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.scene import SceneView

    class Gateway:
        def generate(self, _prompt, **_kwargs):
            return '{"readings": [{"family": "grow", "confidence": 0.9, "slots": {"choice": "learn:smooth_talk"}}]}'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: Gateway())
    document = _document(_cyber_tree(), path="gunslinger", level=3, points=4)
    monkeypatch.setattr(intent, "_level_choices", lambda *_: ["ability:smooth_talk", "learn:smooth_talk"])
    for line, choice in (("I pay Vex and learn Smooth Talk", "learn:smooth_talk"),
                         ("I spend points to learn Smooth Talk", "ability:smooth_talk")):
        read = intent.read_with_model(document, SceneView(()), line).reading
        assert read is not None and read.slots.choice == choice, line


def test_a_line_that_is_an_abilitys_name_uses_it_whatever_the_name_sounds_like(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I talk to the Moth", an ability of the hero's, was said to someone standing by."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.scene import SceneEntity, SceneView

    class Gateway:
        def generate(self, _prompt, **_kwargs):
            return '{"readings": [{"family": "talk", "target_id": "vex", "confidence": 0.5}]}'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: Gateway())
    document = _document(_cyber_tree(), path="gunslinger", present=(("vex", "fixer"),))
    scene = SceneView((SceneEntity("vex", "person", ("Vex",), here=True), SceneEntity("moth", "ability", ("Talk to the Moth",))))
    read = intent.read_with_model(document, scene, "I talk to the Moth").reading
    assert read is not None and (read.family, read.target_id) == ("ability", "moth")
    said = intent.read_with_model(document, scene, "I talk to Vex about the Moth").reading
    assert said is not None and said.family == "talk"


def test_paying_a_teacher_with_no_power_named_learns_the_one_they_teach_or_asks_which(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I pay Tamsin Rho and learn it" was talk, and she counted coins nobody had paid."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.scene import SceneEntity, SceneView

    class Gateway:
        def generate(self, _prompt, **_kwargs):
            return '{"readings": [{"family": "grow", "target_id": "vex", "confidence": 0.6}]}'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: Gateway())
    document = _document(_cyber_tree(), path="gunslinger", present=(("vex", "fixer"),))
    vex = document["simulation_state"]["world_model"]["npcs"]["vex"]
    scene = SceneView((SceneEntity("vex", "person", ("Vex",), here=True),))
    monkeypatch.setattr(intent, "_level_choices", lambda *_: ["learn:ricochet", "learn:smooth_talk"])
    vex["teaches_powers"] = [{"power": "ricochet"}]
    read = intent.read_with_model(document, scene, "I pay Vex and learn it").reading
    assert read is not None and (read.family, read.slots.choice, read.second_target_id) == ("grow", "learn:ricochet", None)
    vex["teaches_powers"].append({"power": "smooth_talk"})
    between = intent.read_with_model(document, scene, "I pay Vex and learn it").between
    assert between is not None and [row.slots.choice for row in between] == ["learn:ricochet", "learn:smooth_talk"]


def test_a_respec_gives_every_point_back_keeps_practice_and_costs_by_points_and_level() -> None:
    tree = _cyber_tree()
    document = _document(tree, path="gunslinger", level=3, points=5, copper=5000, present=(("vex", "fixer"),))
    _hero(document)["skills"]["pistols"]["practiced"] = 2
    _hero(document)["skills"]["reflexes"]["practiced"] = 2
    for choice in ("skill:pistols", "ability:ricochet", "skill:reflexes", "skill:reflexes"):
        bought = progression.spend(document, choice)
        assert not bought.refused, bought.lines
        document, _ = reduce(document, bought.changes)
    document["state"]["hotbar"]["2"] = "ricochet"
    assert _hero(document)["unspent_points"] == 0 and _hero(document)["resources"]["stamina"]["max"] == 45
    refunded = services.refund(document)
    assert refunded == PointsRefunded(points=5, skills={"pistols": 1, "reflexes": 0}, abilities=("ricochet",),
                                      max_stamina_loss=5)
    told = services.asked_told(document, "vex", "respec")  # asked first: that they do it, and its price
    assert "all 5 points" in told and "3 gold" in told and "evening" in told
    assert services.asked_told(document, "nobody", "respec") == "retraining the hero is not their work; here it is Vex's"
    two = _document(tree, path="gunslinger", level=3, points=5, present=(("ada", "fixer"), ("vex", "fixer")))
    assert services.provider_here(two["simulation_state"], ["fixer"]) == ("ada", "Ada")
    assert services.provider_here(two["simulation_state"], ["fixer"], asked="vex") == ("vex", "Vex")  # the one asked
    done = services.respec(document)
    assert done.changes[0] == PurseChanged(delta_copper=-300, reason="Vex retrained you",
                                           counterparty="sink:service")  # 20 x 5 points x level 3
    assert done.minutes == services.RESPEC_MINUTES
    document, _ = reduce(document, done.changes)
    hero = _hero(document)
    assert hero["unspent_points"] == 5 and hero["skills"]["pistols"]["level"] == 1
    assert hero["skills"]["pistols"]["practiced"] == 2  # the practice earned stays: rank 2 can be bought at once
    assert "ricochet" not in document["state"]["ability_state"]["unlocked"] and "2" not in document["state"]["hotbar"]
    assert hero["resources"]["stamina"]["max"] == 40 and hero["growth"]["bought"]["skills"] == {}
    assert not progression.spend(document, "skill:pistols").refused
    assert services.respec(_document(tree, path="gunslinger", present=(("vex", "fixer"),))).lines == [
        "You have spent no points to take back."]


def test_services_on_offer_are_those_someone_here_does() -> None:
    tree = _cyber_tree()
    assert services.service_choices(_document(tree, path="face", present=(("doc", "ripperdoc"), ("vex", "fixer")))) \
        == ["install:smartlink", "respec"]
    assert services.service_choices(_document(tree, path="face")) == []
    asked = _document(tree, path="face", present=(("doc", "ripperdoc"), ("vex", "fixer")))
    told = services.asked_told(asked, "doc", "install")  # asked what they could fit, with none named
    assert "Smartlink, " in told and "has only to say which" in told
    assert services.asked_told(asked, "vex", "install") == ""


# -- the campaign -------------------------------------------------------------------------------------------------------
def test_a_path_is_the_one_named_else_the_capabilitys_and_the_class_is_its_name() -> None:
    tree = _cyber_tree()
    assert choose_path(tree, "Netrunner")["path_id"] == "netrunner"
    assert choose_path(tree, "", "influence")["path_id"] == "face"
    state = {"player": {"level": 4}, "character_identity": infer_character_identity({"primary_capability": "combat"}),
             "metadata": {}}
    seat_state(state, tree)
    assert state["player"]["class"] == "Gunslinger" and state["metadata"]["path"] == "gunslinger"
    assert state["player"]["unspent_points"] == 6  # a hero starting at level 4: three levels' points
    assert state["ability_state"]["unlocked"] == ["quickdraw"] and state["hotbar"] == {"1": "quickdraw"}
    # A path whose free rank widens a pool starts with it widened (Netrunning rank 1: +5 RAM, stored as mana).
    runner = {"player": {"level": 1, "resources": {"mana": {"current": 20, "max": 20},
                                                   "stamina": {"current": 30, "max": 30}}},
              "character_identity": infer_character_identity({"primary_capability": "technical"}), "metadata": {}}
    seat_state(runner, tree, path="netrunner")
    assert runner["player"]["resources"] == {"mana": {"current": 25, "max": 25}, "stamina": {"current": 30, "max": 30}}
    seat_state(runner, tree, path="netrunner")  # seated again (a new game seats the generic tree, then its world's)
    assert runner["player"]["resources"]["mana"] == {"current": 25, "max": 25}  # the free rank counted once
    seat_state(runner, tree, path="gunslinger")  # a path whose free ranks widen no pool: the gain is taken back
    assert runner["player"]["resources"]["mana"] == {"current": 20, "max": 20}


def test_a_worlds_tree_is_used_only_when_it_is_valid() -> None:
    assert world_tree({"metadata": {"progression_tree": _cyber_tree()}})["tree_id"] == "neon_city"
    broken = copy.deepcopy(_cyber_tree())
    broken["paths"] = broken["paths"][:1]
    assert world_tree({"metadata": {"progression_tree": broken}}) is None
    assert world_tree({"metadata": {}}) is None


def test_the_version_20_upgrade_gives_back_choices_abilities_and_ranks_as_points() -> None:
    from app.apps.rpg.session.upgrades.growth_trees import upgrade_growth_trees

    old_hero = {"level": 3, "level_choices_pending": 1,
                "skills": {"swordsmanship": {"level": 2, "xp": 30}, "stealth": {"level": 1, "xp": 0},
                           "magic": {"level": 1, "xp": 10}, "hacking": {"level": 0, "xp": 0}}}
    document = {"state": {"ability_tree": {"abilities": [{"ability_id": "recon_frost_arrow"}]},
                          "ability_state": {"unlocked": ["a", "b", "c"]}, "character_identity": {"primary_capability": "combat"},
                          "player": {"level": 3, "level_choices_pending": 1}},
                "simulation_state": {"player_state": old_hero}}
    upgraded = upgrade_growth_trees(document)
    hero = upgraded["simulation_state"]["player_state"]
    # One choice waiting (2) + one ability past the first two (2) + ranks past the fighter's free Blades 1 (3).
    assert hero["unspent_points"] == 7 and "level_choices_pending" not in hero
    blades = hero["skills"]["swordsmanship"]
    assert (blades["level"], blades["practiced"], blades["xp"]) == (1, 2, 30)  # rank 2's practice kept
    assert hero["skills"]["focus"]["practiced"] == 1  # magic's practice, in the tree's power skill
    assert upgraded["state"]["ability_state"]["unlocked"] == ["guarded_strike", "second_wind"]
    assert upgraded["state"]["player"]["class"] == "Fighter"
    assert growth_tree.is_growth_tree(upgraded["state"]["ability_tree"])
    assert upgrade_growth_trees(upgraded) is upgraded  # once


# -- World Forge's draft -------------------------------------------------------------------------------------------------
def test_a_draft_is_repaired_with_what_the_checker_found() -> None:
    from app.apps.rpg.genesis.worlds.progression_authoring import draft_tree, vocabulary

    broken = _cyber_raw()
    broken["paths"] = broken["paths"][:2]
    answers = [broken, _cyber_raw()]
    asked: list[list[dict]] = []

    def drafter(conversation: list[dict]) -> dict:
        asked.append(list(conversation))
        return copy.deepcopy(answers[len(asked) - 1])

    drafted = draft_tree({"world": {"title": "Neon"}, "vocabulary": vocabulary()}, drafter=drafter)
    assert drafted["errors"] == [] and drafted["repairs"] == 1
    assert "paths: 3 to 4 paths" in asked[1][-1]["content"]
    assert drafted["tree"]["source"] == "world"


def test_a_draft_still_invalid_after_two_repairs_is_kept_with_its_findings() -> None:
    from app.apps.rpg.genesis.worlds.progression_authoring import REPAIRS, draft_tree

    broken = _cyber_raw()
    broken["paths"] = broken["paths"][:2]
    calls: list[int] = []
    drafted = draft_tree({}, drafter=lambda conversation: calls.append(1) or copy.deepcopy(broken))
    assert len(calls) == 1 + REPAIRS and drafted["errors"]


# -- the tree view ------------------------------------------------------------------------------------------------------
def test_the_tree_view_says_of_every_node_what_the_rules_say() -> None:
    from app.apps.rpg.rules.player.growth_view import growth_view

    tree = _cyber_tree()
    document = _document(tree, path="gunslinger", level=3, points=2, present=(("doc", "ripperdoc"),))
    _hero(document)["skills"]["pistols"].update(practiced=2, xp=0)
    view = growth_view(document)
    assert view["points"] == 2 and view["pools"] == {"stamina": "Stamina", "power": "RAM"}
    gunslinger = view["paths"][0]
    assert gunslinger["path_id"] == "gunslinger" and gunslinger["chosen"]
    pistols = gunslinger["skills"][0]
    assert [rank["state"] for rank in pistols["ranks"]] == ["owned", "buy", "locked", "locked", "locked"]
    assert pistols["ranks"][1]["effects"] == "+2 damage" and pistols["practice"]["waiting"] == 1
    reflexes = gunslinger["skills"][1]
    assert reflexes["ranks"][0]["needs"] == [{"need": "practice", "words": "practice (0/50)"}]
    nodes = {row["ability_id"]: row for row in gunslinger["abilities"]}
    assert nodes["quickdraw"]["state"] == "owned" and nodes["quickdraw"]["hotbar_slot"] == "1"
    assert nodes["ricochet"]["state"] == "buy" and nodes["ricochet"]["points"] == 2
    assert [need["need"] for need in nodes["dead_eye"]["needs"]] == ["rank", "augment"]
    assert nodes["dead_eye"]["augment_name"] == "Smartlink" and nodes["quickdraw"]["cost"] == {"Stamina": 6}
    assert view["services"]["installer"] == "Doc" and view["services"]["augments"][0]["can_install"]
    assert view["services"]["respec"] == {"points": 0, "price": "", "offered": False}
    # The cost and cooldown shown are what play charges: a Netrunner's Netrunning rank 2 takes 2 off its abilities'.
    runner = _document(tree, path="netrunner", level=3)
    _hero(runner)["skills"]["netrunning"]["level"] = 2
    shown = {row["ability_id"]: row for path in growth_view(runner)["paths"] if path["path_id"] == "netrunner"
             for row in path["abilities"]}
    from app.apps.rpg.rules import ability_use

    for ability_id, row in shown.items():
        ability = growth_tree.abilities(tree)[ability_id]
        assert row["cooldown"] == ability_use.cooldown(ability, runner)
        assert sum(row["cost"].values()) == sum(ability_use.costs(ability, runner).values())
    assert any(sum(row["cost"].values()) < sum(growth_tree.abilities(tree)[key]["resource_cost"].values())
               for key, row in shown.items())
    assert growth_view({"state": {"ability_tree": {"abilities": []}}}) is None

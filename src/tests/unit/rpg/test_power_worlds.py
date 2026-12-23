"""Worlds and their powers (docs/rpg/design/powers.md, sections 9, 13 and 15): what is checked of a tree against its world,
what the Forge asks for and sends back, what a shared file says of itself, the three bundles, and two small worlds the game
does not ship: a modern city, and a medieval valley without magic or a pool of its own. The same rules play all of them."""
from __future__ import annotations

import copy
import importlib.util
import io
import json
import zipfile
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.genesis.worlds import power_checks, progression_authoring as authoring
from app.apps.rpg.genesis.worlds.power_kit import with_things
from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model
from app.apps.rpg.genesis.worlds.world_bundle import bundle_version
from app.apps.rpg.genesis.worlds.world_play_sections import parse_play_sections
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.player import services, tree as growth_tree
from app.apps.rpg.rules.politics import authority
from app.apps.rpg.rules.powers import bond, learning, paying, things
from app.apps.rpg.rules.powers.world import with_powers
from tests.unit.rpg.test_ability_trees import _cyber_raw, _document as _grown
from tests.unit.rpg.test_belief_judging import _document as _faithful
from tests.unit.rpg.test_belief_rites import _profane
from tests.unit.rpg.test_points_in_worlds import BUNDLES, STARTER, world_source


def _raw(sources: list[dict[str, Any]], harms: list[str], powers: list[dict[str, Any]], **more: Any) -> dict[str, Any]:
    """The small tree of the ability tests, its second path one of these powers."""
    raw = _cyber_raw()
    base = {row["ability_id"]: row for row in raw["abilities"]}
    skill = next(row for row in raw["skills"] if row["skill_id"] == "netrunning")
    skill["attribute"] = "intelligence"
    slots = [base[name] for name in ("short_circuit", "black_ice", "ghost_protocol")]
    for slot, power in zip(slots, powers, strict=True):
        slot.update(power)
    slots[2]["prerequisites"] = [slots[1]["ability_id"]]
    raw.update(powers=sources, harm_kinds=[{"kind": kind, "name": kind.title()} for kind in harms], **more)
    return raw


STRIKES = {"carried_by": "itself", "rolls_with": "netrunning"}
MENDS = [{"dimension": "resources", "op": "resource_delta", "target": "self", "resource": "hp", "amount": 10}]
STEADY = [{"dimension": "resources", "op": "resource_delta", "target": "self", "resource": "stamina", "amount": 6}]


def _modern() -> dict[str, Any]:
    """A medic of this century: a kit in the pack, dressings used up, a gas grenade; learned by study, nothing risked."""
    return _raw([{"source": "technology", "name": "Field medicine", "had_by": ["study"], "risk": "none", "shows": "open"}],
                ["toxin", "blast"], [
        {"ability_id": "field_dressing", "name": "Field Dressing", "power": "technology", "effect_ops": MENDS, "purpose": "healing",
         "needs": {"tool": "healer_kit"}, "takes": {"supply": "item:dressing", "count": 1}, "resource_cost": {"power": 4}},
        {"ability_id": "gas_grenade", "name": "Gas Grenade", "power": "technology", "harm": "toxin", "shape": "burst",
         "takes": {"supply": "bomb", "count": 1}, "resource_cost": {"power": 8}, **STRIKES},
        {"ability_id": "breaching_charge", "name": "Breaching Charge", "power": "technology", "harm": "blast",
         "takes": {"supply": "bomb", "count": 2}, "resource_cost": {"power": 12}, **STRIKES},
    ])


def _medieval() -> dict[str, Any]:
    """An engineer and a prior: fire pots and a blessing, paid in stamina in a world with no pool of its own."""
    raw = _raw([{"source": "martial", "name": "Siegecraft", "had_by": ["drill"], "risk": "none", "shows": "open"},
                {"source": "divine", "name": "The Rule", "had_by": ["bond"], "risk": "none", "shows": "quiet"}],
               ["heat", "blast"], [
        {"ability_id": "blessing", "name": "Blessing", "power": "divine", "effect_ops": STEADY, "purpose": "healing",
         "needs": {"creed": "hill"}, "uses": {"day": 1}, "resource_cost": {"stamina": 2}, "cooldown_turns": 0},
        {"ability_id": "fire_pot", "name": "Fire Pot", "power": "martial", "harm": "heat", "shape": "burst",
         "takes": {"supply": "bomb", "count": 1}, "resource_cost": {"stamina": 8}, **STRIKES},
        {"ability_id": "petard", "name": "Petard", "power": "martial", "harm": "blast", "uses": {"fight": 1},
         "resource_cost": {"stamina": 12}, **STRIKES},
    ], pools={"stamina": {"label": "Breath"}}, power_source="martial")
    skill = next(row for row in raw["skills"] if row["skill_id"] == "netrunning")
    skill["pool"] = "stamina"
    return raw


DRESSING = {"id": "item:dressing", "name": "Dressing", "type": "potion", "effect": "a clean bandage"}
MODERN = {"items": [DRESSING], "characters": [{"id": "npc:nurse", "name": "Ade"}]}
MEDIEVAL = {"items": [], "characters": [{"id": "npc:prior", "name": "Osric"}],
            "belief": {"creeds": [{"id": "hill", "name": "The Hill", "kind": "faith", "taboos": ["kill_in_sacred_place"]}]}}


def _checked(raw: dict[str, Any]) -> dict[str, Any]:
    tree, errors = growth_tree.checked_tree(raw, source="world")
    assert errors == []
    return tree


def _play(raw: dict[str, Any], canon: dict[str, Any], *items: c.ItemAdded) -> dict[str, Any]:
    """A campaign of such a world, its hero on the second path with all three powers."""
    tree = _checked(raw)
    document = _grown(tree, path="netrunner", level=9, points=5, copper=9000, present=(("vex", "fixer"),))
    simulation = document["simulation_state"]
    simulation["world_model"] = with_powers({**simulation["world_model"], "items": canon["items"], "belief": canon.get("belief") or {}}, tree)
    simulation["environment"] = {"absolute_minutes": 3 * things.DAY + 12 * 60}
    simulation["campaign_rules"] = {}
    document["state"]["player"]["resources"] = copy.deepcopy(simulation["player_state"]["resources"])
    document["state"]["ability_state"]["unlocked"] = [row["ability_id"] for row in tree["abilities"] if row["path_id"] == "netrunner"]
    return reduce(document, list(items))[0]


def _use(document: dict[str, Any], name: str, turn: str = "7") -> ability_use.Outcome:
    return ability_use.out_of_fight(document, growth_tree.abilities(document["state"]["ability_tree"])[name], turn_key=turn)


# -- two small worlds ----------------------------------------------------------------------------------------------------------
def test_a_modern_medic_needs_the_kit_and_uses_up_the_dressings() -> None:
    kit = c.ItemAdded(item_id="kit", name="Trauma Kit", quantity=1, gear={"kind": "healer_kit"})
    dressing = c.ItemAdded(item_id="d1", name="Dressing", quantity=1, definition_id="item:dressing")
    assert power_checks.tree_findings(MODERN, _checked(_modern())) == []
    assert "needs something you don't have" in " ".join(_use(_play(_modern(), MODERN, dressing), "field_dressing").lines)
    document = _play(_modern(), MODERN, kit, dressing)
    hurt, _ = reduce(document, [c.HpChanged(delta=-12)])
    used = _use(hurt, "field_dressing")
    assert not used.refused, used.lines
    after, _ = reduce(hurt, used.changes)
    after["state"]["ability_state"]["ready_at"] = {}
    assert "you have none" in " ".join(_use(after, "field_dressing").lines)


def test_a_modern_worlds_first_pack_and_stall_hold_the_kit() -> None:
    tree = _checked(_modern())
    world = {"items": [], "npcs": {}, "locations": {}, "providers": {}, "offers": {}}
    _after, pack = with_things(world, tree, path_id="netrunner", known=[], pack=[])
    assert [things.is_it(row, "healer_kit") for row in pack] == [True]


def test_a_world_without_a_pool_or_magic_plays_its_powers_on_stamina() -> None:
    tree = _checked(_medieval())
    assert power_checks.tree_findings(MEDIEVAL, tree) == [] and learning.rows_of(tree) == []  # drill and bond: nothing to find
    document = _play(_medieval(), MEDIEVAL)
    assert _use(document, "blessing").lines == [bond.UNANSWERED]  # no creed held
    document["simulation_state"]["belief"] = {"creed": {"held": "hill", "since": None, "past": []}}
    document, _ = reduce(document, [c.ResourcesChanged(stamina=-20)])
    used = _use(document, "blessing")
    assert not used.refused, used.lines
    after, _ = reduce(document, used.changes)
    after["state"]["ability_state"]["ready_at"] = {}
    blessing = growth_tree.abilities(tree)["blessing"]
    assert paying.used(after, blessing) == 1 and "comes back at dawn" in " ".join(_use(after, "blessing").lines)


def test_health_is_never_paid_for_stamina() -> None:
    raw = _medieval()
    raw["powers"][1]["beyond_pool"] = True
    document = _play(raw, MEDIEVAL)
    simulation = document["simulation_state"]
    simulation["belief"] = {"creed": {"held": "hill", "since": None, "past": []}}
    simulation["player_state"]["resources"]["stamina"]["current"] = document["state"]["player"]["resources"]["stamina"]["current"] = 0
    used = _use(document, "blessing")
    assert used.refused and not used.changes


def test_a_days_uses_are_the_same_after_a_load_and_a_respec_which_forgets_nothing_found() -> None:
    document = _play(_medieval(), MEDIEVAL)
    document["simulation_state"]["player_state"]["growth"]["bought"] = {"skills": {}, "attributes": {}, "abilities": ["fire_pot"]}
    document, _ = reduce(document, [c.AbilityUsed(ability_id="blessing", ready_at_turn=0, gone=1, until=4 * things.DAY + things.DAWN),
                                    c.PowerFound(ability_id="fire_pot", at=1)])
    document = json.loads(json.dumps(document))
    blessing = growth_tree.abilities(document["state"]["ability_tree"])["blessing"]
    assert paying.used(document, blessing) == 1
    refund = services.refund(document)
    assert refund is not None and "fire_pot" in refund.abilities
    document, _ = reduce(document, [refund])
    assert "fire_pot" not in document["state"]["ability_state"]["unlocked"]
    assert paying.used(document, blessing) == 1 and learning.found(document["simulation_state"], "fire_pot")


# -- faith, by the real rules of belief ----------------------------------------------------------------------------------------
def test_a_broken_taboo_silences_a_power_until_it_is_forgiven_and_the_other_faith_never_answers() -> None:
    hill, sun = ({"name": "Prayer", "needs": {"creed": creed}} for creed in ("hill", "sun"))
    document = _faithful()
    assert bond.holds(document["simulation_state"], hill) and not bond.holds(document["simulation_state"], sun)
    broken = _profane(document)
    assert not bond.holds(broken["simulation_state"], hill)
    assert bond.refusal(broken["simulation_state"], hill) == bond.UNANSWERED
    minute = broken["simulation_state"]["environment"]["absolute_minutes"]
    forgiven, _ = reduce(broken, [c.Forgiven(creed="hill", through=minute)])
    assert bond.holds(forgiven["simulation_state"], hill)


# -- the law, when the town changes hands --------------------------------------------------------------------------------------
def test_an_occupied_town_keeps_what_its_watch_forbids_and_sells() -> None:
    row = {"location_id": "square", "group_id": "guard", "npc_ids": ["n"], "forbids": ["magic"], "licence": {"name": "Seal", "price": 5000}}
    simulation = {"world_model": {"locations": {"square": {"land": {"settlement": "square"}}}, "watch": [row]}}
    taken = authority.watch_taken(simulation, "square", "polity:north")
    assert taken == {"square": {**row, "group_id": "polity:north"}}


# -- what is checked of a tree against its world -------------------------------------------------------------------------------
@pytest.mark.parametrize(("change", "said"), [
    ({"needs": {"tool": "item:nothing"}}, "neither a kind of thing nor one of the world's items"),
    ({"takes": {"supply": "item:nothing", "count": 1}}, "neither a kind of thing nor one of the world's items"),
    ({"takes": {"device": "item:dressing"}}, "holds no uses"),
    ({"needs": {"tool": "item:crown"}}, "one of a kind"),
    ({"needs": {"creed": "sun"}}, "not one of the world's"),
    ({"needs": {"patron": "npc:nobody"}}, "not one of the world's people"),
])
def test_a_tree_that_asks_for_what_the_world_has_not_got_is_refused(change: dict[str, Any], said: str) -> None:
    tree = {"abilities": [{"ability_id": "mend", "name": "Mend", "power": "magic", **change}]}
    canon = {**MEDIEVAL, "items": [DRESSING, {"id": "item:crown", "name": "The Crown", "type": "relic", "properties": ["unique"]}]}
    errors = power_checks.tree_findings(canon, tree)
    assert len(errors) == 1 and errors[0].startswith("ability mend: ") and said in errors[0]


def test_a_tree_whose_things_creeds_and_people_exist_passes() -> None:
    canon = {**MEDIEVAL, "items": [DRESSING, {"id": "item:wand", "name": "Wand", "device_uses": 3}]}
    for held in ({"needs": {"tool": "focus"}}, {"takes": {"supply": "item:dressing", "count": 2}}, {"takes": {"device": "item:wand"}},
                 {"needs": {"creed": "hill"}}, {"needs": {"patron": "npc:prior"}}):
        assert power_checks.tree_findings(canon, {"abilities": [{"ability_id": "mend", "power": "magic", **held}]}) == [], held


def test_what_a_world_says_of_powers_its_tree_lacks_is_noted_and_refuses_nothing() -> None:
    tree = _checked(_modern())
    canon = {"watch": [{"location_id": "loc:a", "npc_ids": ["npc:nurse"], "group_id": "g", "forbids": ["magic"]}],
             "characters": [{"id": "npc:nurse", "name": "Ade", "teaches_powers": "no_such"}]}
    sections, _ = parse_play_sections(canon)
    notes = power_checks.tree_notes(canon, sections, tree)
    assert notes == ["play_section_unknown_source:watch:loc:a", "play_section_unknown_power:people:npc:nurse",
                     "play_section_nobody_teaches:progression:breaching_charge", "play_section_nobody_teaches:progression:gas_grenade"]
    assert all(note.split(":")[0] in power_checks.TREE_NOTES for note in notes)
    canon["characters"][0]["teaches_powers"] = [{"power": "breaching_charge"}, "gas_grenade"]
    assert not [note for note in power_checks.tree_notes(canon, sections, tree) if "nobody" in note or "power:" in note]


# -- the watch's law, from the author to the campaign --------------------------------------------------------------------------
def _watch(**more: Any) -> dict[str, Any]:
    canon = {"locations": [{"id": "loc:a", "name": "Square"}], "watch": [{"location_id": "loc:a", "npc_ids": ["npc:a"], **more}]}
    model = session_world_model(SimpleNamespace(canon=canon, topology={}, world_id="world:x", revision=1, entity_manifest={}),
                                SimpleNamespace(starting_location_id=""))
    return model["watch"][0]


def test_a_watch_carries_its_law_into_play_and_says_nothing_when_it_has_none() -> None:
    lawful = _watch(forbids=["technology"], licence={"name": "Permit", "price": 20000})
    assert (lawful["forbids"], lawful["licence"]) == (["technology"], {"name": "Permit", "price": 20000})
    assert _watch(forbids=["magic"], licence="none")["licence"] == "none"
    assert not {"forbids", "licence"} & set(_watch())


@pytest.mark.parametrize("held", [
    {"device_uses": 3}, {"teaches_powers": ["bolt"]}, {"polity": {"distrusts": "magic"}}, {"watch": [{"forbids": ["magic"]}]},
    {"abilities": [{"ability_id": "bolt", "power": "magic"}]},
])
def test_a_shared_file_has_version_5_when_anything_in_it_is_of_powers(held: dict[str, Any]) -> None:
    assert bundle_version({"world": held}) == 5


def test_a_quests_own_forbids_is_no_law_of_powers() -> None:
    assert bundle_version({"world": {"quests": [{"forbids": {"killed": "npc:a"}}]}}) == 2


# -- the Forge -----------------------------------------------------------------------------------------------------------------
def test_the_model_is_offered_only_what_a_world_can_hold() -> None:
    told = authoring.vocabulary()["powers"]
    assert "focus" in told["tools"] and "bomb" in told["supplies"] and not set(told["tools"]) & set(told["supplies"])
    assert set(told["ways"]) == {"drill", "study", "gear", "bond", "gift"}
    assert (told["supply_most"], told["uses_most"]) == (5, 10)
    digest = authoring.lore_digest({"title": "Vale"}, {"canon": MEDIEVAL, "topology": {}, "world_id": "world:x", "revision": 1, "entity_manifest": {}})
    assert digest["creeds"] == [{"id": "hill", "name": "The Hill"}]


def test_a_draft_is_sent_back_for_what_its_world_has_not_got() -> None:
    wrong = _medieval()
    next(row for row in wrong["abilities"] if row["ability_id"] == "blessing")["needs"] = {"creed": "sun"}
    answers, asked = [wrong, _medieval()], []

    def drafter(conversation: list[dict[str, str]]) -> dict[str, Any]:
        asked.append(list(conversation))
        return copy.deepcopy(answers[len(asked) - 1])

    drafted = authoring.draft_tree({}, drafter=drafter, canon=MEDIEVAL)
    assert drafted["errors"] == [] and drafted["repairs"] == 1
    assert 'its creed "sun" is not one of the world\'s' in asked[1][-1]["content"]


def test_a_proposal_that_asks_for_what_the_world_has_not_got_is_not_adopted(monkeypatch: pytest.MonkeyPatch) -> None:
    metadata = {authoring.PROPOSAL_KEY: {"tree": _checked(_medieval())}}
    canon = copy.deepcopy(MEDIEVAL)
    kept: list[dict[str, Any]] = []
    monkeypatch.setattr(authoring, "_inputs", lambda world_id, database: ({}, {"canon": canon}))
    monkeypatch.setattr(authoring, "_write_metadata", lambda world_id, change, database=None: kept.append(change(dict(metadata))))
    monkeypatch.setattr(authoring, "world_tree_state", lambda world_id, database=None: {})
    authoring.adopt_world_tree("world:x")
    assert authoring.PROPOSAL_KEY not in kept[0] and kept[0][authoring.TREE_KEY]
    canon["belief"]["creeds"][0]["id"] = "sun"  # the creed went since the draft
    with pytest.raises(ValueError, match="progression_tree_proposal_invalid"):
        authoring.adopt_world_tree("world:x")


# -- the worlds that come with the game ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("world", ["the-market-road", "aurelia-echoes-beyond-the-gate", "vesper-9-city-of-borrowed-minds"])
def test_a_bundled_worlds_powers_can_all_be_found_and_used_there(world: str) -> None:
    tree = json.loads((BUNDLES / world / "progression-tree.json").read_text(encoding="utf-8"))
    if world == "the-market-road":
        canon = world_source(STARTER)["revision"]["canon"]
    else:
        spec = importlib.util.spec_from_file_location("materialize_" + world.replace("-", "_"), BUNDLES / world / "materialize.py")
        assert spec and spec.loader
        spec.loader.exec_module(module := importlib.util.module_from_spec(spec))
        build = getattr(module, "build_bundle", None) or module._build_bundle
        with zipfile.ZipFile(io.BytesIO(build(BUNDLES / world))) as archive:
            data = json.loads(archive.read("world.json"))
        if data["world_revisions"]:
            canon = data["world_revisions"][-1]["document"]["canon"]
        else:
            held = data["world"]["metadata"].get("play_sections") or {}
            canon = {"entities": [row for topic in data["topics"] for row in topic["content"].get("entities") or ()], **(held.get("document") or held)}
    sections, _ = parse_play_sections(canon)
    assert power_checks.tree_findings(canon, tree) == [] and power_checks.tree_notes(canon, sections, tree) == []
    assert growth_tree.validate_tree(tree) == [] and learning.rows_of(tree)


def test_the_lore_pages_say_nothing_of_who_teaches_or_what_a_foe_can_do() -> None:
    from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon

    canon = {"characters": [{"id": "npc:a", "name": "Ade", "role": "nurse", "teaches_powers": ["searing_arc"], "power_user": "magic"}],
             "bestiary": [{"id": "creature:x", "name": "Hag", "powers": [{"name": "Storm"}], "power_user": "magic", "harm": {"weak": ["heat"]}}]}
    pages = project_published_canon(canon, campaign_id="c", canon_revision=1)["documents"]
    told = " ".join(page["full_text"] for page in pages)
    assert "Ade" in told and "Hag" in told
    assert not any(word in told for word in ("Teaches", "searing", "Power", "Storm", "heat"))

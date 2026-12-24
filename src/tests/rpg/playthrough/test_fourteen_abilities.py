"""A path of fourteen abilities, from World Forge's draft to a campaign on another install (PostgreSQL).

perks-and-styles.md, scenario 24: a world whose tree has such a path is drafted, adopted, exported, imported under
another name and launched, and one of the added abilities is bought there."""
from __future__ import annotations

import copy
import uuid

from .campaigns import BUNDLES, POSTGRES, Playthrough, _import_and_adopt, _launch_scenario

pytestmark = POSTGRES
PATH = "echoborn"


def _tree_of(world_id: str) -> dict:
    from app.apps.rpg.genesis.worlds.progression_authoring import world_tree_state

    return dict(world_tree_state(world_id)["adopted"])


def _added(index: int) -> dict:
    return {"ability_id": f"added_{index}", "name": f"Added Way {index}", "description": "You see what others miss.",
            "path_id": PATH, "tier": 1, "level_required": 1, "purpose": "utility", "kind": "active",
            "prerequisites": [], "resource_cost": {"stamina": 5}, "cooldown_turns": 2, "effect_ops": [
                {"dimension": "relationships", "op": "modify_next_check", "check": "persuade", "amount": 1 + index,
                 "duration_turns": 1}]}


def test_a_path_of_fourteen_is_drafted_adopted_exported_imported_and_played(model, tmp_path, monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds.progression_authoring import adopt_world_tree, propose_world_tree
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_export import export_world_bundle
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle
    from app.apps.rpg.session.service import load_session, save_session

    world_id = _import_and_adopt(BUNDLES / "aurelia-echoes-beyond-the-gate", tmp_path, monkeypatch, name="aurelia-many")
    drafted = copy.deepcopy(_tree_of(world_id))
    own = [row for row in drafted["abilities"] if row["path_id"] == PATH]
    drafted["abilities"] += [_added(index) for index in range(14 - len(own))]
    proposed = propose_world_tree(world_id, drafter=lambda _conversation: copy.deepcopy(drafted))
    assert proposed["proposal"]["findings"] == [] and proposed["proposal"]["repairs"] == 0
    adopt_world_tree(world_id)

    other = f"world:aurelia-again-{uuid.uuid4().hex[:10]}"
    imported = import_world_bundle(export_world_bundle(world_id).content, target_world_id=other)
    adopt_shared_world(other, bundle_sha256=imported["bundle_sha256"])
    assert _tree_of(other) == _tree_of(world_id)
    assert sum(1 for row in _tree_of(other)["abilities"] if row["path_id"] == PATH) == 14

    play = Playthrough(_launch_scenario(other, "gateborn", {"name": "Wren", "path": PATH}))
    assert play.stored()["state"]["ability_tree"] == _tree_of(other)
    session = load_session(play.session_id)
    session["simulation_state"]["player_state"]["unspent_points"] = 3
    save_session(session, compact=False)
    bought = play.client.post(f"/api/rpg/sessions/{play.session_id}/loadout-action",
                              json={"action": "grow", "choice": "ability:added_1"})
    assert bought.status_code == 200, bought.text[:300]
    assert "added_1" in play.stored()["state"]["ability_state"]["unlocked"]

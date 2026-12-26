"""Playthrough: a world World Forge made plays (docs/rpg/design/world-forge.md, Q-308). The fixture is a quick-depth
classic fantasy forged on Claude Haiku 5.5 and published through the wizard's steps (atlas, tree, main story); it is
recorded by ``record_forged_world.py``. Each test is a system that read fields a forged world never wrote before."""
from __future__ import annotations

from tests.rpg.playthrough.campaigns import POSTGRES

pytestmark = POSTGRES

START = "ent:places:001"


def test_it_opens_on_its_main_story_with_its_own_quests_in_the_log(launch) -> None:
    from app.apps.rpg.foundation.state.arc_book import main_thread

    play = launch("forged")
    assert play.location() == START and play.present()
    row = main_thread(play.simulation())
    assert row is not None and row["status"] == "running"
    force = row["throughline"]["force"]
    assert (force["id"], force["kind"], force["name"]) == ("ent:groups:001", "group", "The Oathstone Accord")
    assert force["hidden_aims"] and force["hidden_aims"][:60] not in str(play.public())
    # The story's prologue names the world's quests, which a forged world keeps as lore entities: each is the
    # world's, and the first is under way, with what it asks and gives.
    world_quests = play.simulation()["world_model"]["quests"]
    assert set(row["opening"]) <= set(world_quests)
    log = {quest["quest_id"]: quest for quest in play.quests().values()}
    first = log[row["opening"][0]]
    assert first["status"] == "active" and first["objective"] and first["rewards"]


def test_its_items_play_as_their_kinds(launch) -> None:
    from app.apps.rpg.rules.interactions.gear import KINDS, RARITIES

    items = launch("forged").simulation()["world_model"]["items"]
    assert len(items) == 4
    assert all(item["kind"] in KINDS and item["rarity"] in RARITIES for item in items), items


def test_its_creatures_live_in_the_wild_around_the_opening_and_fight(launch) -> None:
    play = launch("forged")
    play.turn("go to Oathstone Ford Tollhouse Outskirts Frontier")  # a part of the opening's place: its region's
    play.turn("I attack the Tree-Line Thornbeasts.")
    combat = play.combat()
    assert combat["active"], combat
    foe = next(row for row in combat["participants"].values() if row.get("definition_id"))
    assert foe["definition_id"] == "ent:threats:005" and 3 <= foe["level"] <= 6  # its region's danger band


def test_the_hero_grows_on_the_world_s_own_tree_and_no_one_s_secret_is_shown(launch) -> None:
    play = launch("forged")
    growth = play.player_state()["growth"]
    assert growth["path_id"] == "gate_warden" and growth["free"]["abilities"]
    public = str(play.public())
    secrets = [secret for npc in play.simulation()["world_model"]["npcs"].values() for secret in npc.get("secrets") or ()]
    assert secrets and not [secret for secret in secrets if secret[:60] in public]


def test_its_own_troubles_run_on_the_world_s_clock(launch) -> None:
    from app.apps.rpg.rules.pressures import dangerous

    play = launch("forged")
    simulation = play.simulation()
    plan = {row["pressure_id"]: row for row in simulation["causal_world_runtime"]["pressure_plan"]["pressures"]}
    # Its lore's pressures play, beside the danger its creatures put on the roads.
    assert {"ent:pressures:001", "ent:pressures:002", "ent:pressures:003"} <= set(plan)
    # The quests that name a pressure ease it; a trouble on trade is eased on the roads by felling its creatures.
    assert "quest:ent:quests:001" in [lever["action"] for lever in plan["ent:pressures:001"]["levers"]]
    assert "defeat:ent:threats:005" in [lever["action"] for lever in plan["ent:pressures:002"]["levers"]]
    assert dangerous(simulation, "ent:regions:001")  # pressing troubles: its roads hold danger

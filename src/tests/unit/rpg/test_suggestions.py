"""What the play screen offers next (RQ-7.3; session/turn/suggestions.py)."""
from __future__ import annotations

from app.apps.rpg.session.turn.suggestions import choices, suggestions


def _document(**simulation) -> dict:
    base = {
        "player_state": {"location_id": "loc:inn"},
        "present_npc_state": {"location_id": "loc:inn", "present_npc_ids": ["npc:orik", "npc:liora"]},
        "world_model": {
            "npcs": {"npc:orik": {"name": "Orik"}, "npc:liora": {"name": "Liora"}},
            "locations": {"loc:inn": {"name": "The Inn"}, "loc:road": {"name": "The Road"}, "loc:far": {"name": "Far"}},
            "routes": [{"from": "loc:inn", "to": "loc:road"}, {"from": "loc:road", "to": "loc:far"}],
            "offers": {"npc:orik": [{"label": "Stew"}]},
        },
        "quest_state": {"quests": [{"quest_id": "q", "title": "Rats", "status": "available"}]},
    }
    return {"simulation_state": {**base, **simulation}}


def _labels(rows) -> list[str]:
    return [row.label for row in rows]


def test_outside_a_fight_a_quest_a_sellers_wares_the_roads_and_a_look() -> None:
    offered = suggestions(_document())
    # The people here are no cards (2026-12-06): the play screen names them, to pick whom a line is said to.
    assert _labels(offered) == ["Take on Rats", "See Orik's wares", "Look around", "Try to hide here (a roll)",
                                "Go to The Road", "Rest", "Wait", "Status"]  # and the cards always on offer (EV-9)
    assert offered[0].command == "I accept the quest Rats."
    # Each is a card: the reading it plays, with no model call (EV-9).
    assert [row.action for row in offered[:2]] == [
        {"family": "quest", "target_id": "q"}, {"family": "buy", "second_target_id": "npc:orik"}]
    assert offered[5].action == {"family": "rest", "slots": {"rest": "while"}}
    # Where the play screen files each (the playtest: too many in one row): the story, the roads, the rest.
    assert [row.group for row in offered] == ["story", "more", "more", "more", "go", "more", "more", "more"]


def test_every_road_out_is_offered_apart_from_the_scenes_own() -> None:
    """The scene's own are at most six; the roads out are all offered, filed under Go, each once."""
    document = _document()
    world = document["simulation_state"]["world_model"]
    here = document["simulation_state"]["player_state"]["location_id"]
    for index in range(4):
        world["locations"][f"loc:far:{index}"] = {"name": f"Far {index}"}
        world.setdefault("routes", []).append({"from": here, "to": f"loc:far:{index}"})
    roads = [row.label for row in suggestions(document) if row.group == "go"]
    assert roads == ["Go to The Road", "Go to Far 0", "Go to Far 1", "Go to Far 2", "Go to Far 3"]


def test_in_a_fight_its_moves_and_before_blows_the_ways_out_of_it() -> None:
    foe = {"side": "enemy", "name": "Bandit", "hp": 5, "speaks": True, "engaged": ["player"]}
    turn = {"max_points": 8, "points_left": 8, "parts": [["base", 8]], "blows": 0, "acted": False}
    combat = {"active": True, "combat_log": [], "participants": {"player": {"side": "party", "hp": 10}, "enemy:1": foe},
              "hero_turn": turn}
    offered = suggestions(_document(combat_state=combat))
    assert _labels(offered) == ["Attack the Bandit", "Keep striking the Bandit", "Defend · +2 defence", "Step clear",
                                "Break away", "Slip past", "Talk it down", "Status"]
    assert [row.action.get("check") for row in offered[5:7]] == ["sneak", "persuade"]
    assert [row.price for row in offered[:5]] == [3, 6, None, 8, 8]  # bare hands', two blows of them, the whole turn's
    struck = {**combat, "combat_log": [{"kind": "attack"}]}
    assert "Slip past" not in _labels(suggestions(_document(combat_state=struck)))
    # With some of the turn used: what takes all of it is gone, and what can't be paid says so (action-points.md, 8).
    later = {**struck, "hero_turn": {**turn, "points_left": 2, "acted": True}}
    offered = suggestions(_document(combat_state=later))
    assert _labels(offered) == ["Attack the Bandit", "End turn", "Status"]
    assert offered[0].refused == "That takes 3 points, and you have 2. You could do something smaller, or end your turn."
    away = {**combat, "participants": {**combat["participants"], "enemy:1": {**foe, "engaged": []}}}
    assert _labels(suggestions(_document(combat_state=away)))[:2] == ["Close in on the Bandit", "Charge the Bandit"]


def test_a_question_comes_with_its_answers() -> None:
    assert [(row.label, row.command) for row in choices(_document(), "move_without_place")] == [
        ("The Road", "go to The Road")]
    assert _labels(choices(_document(), "speech_without_listener")) == ["Orik", "Liora"]
    assert _labels(choices(_document(), "attack_without_target")) == ["Orik", "Liora"]
    assert choices(_document(), "give_without_item") == []


def test_points_waiting_are_offered_first_and_said_by_status() -> None:
    """The playtest: level 2 was reached, a choice waited, and nothing on the screen said so. Points waiting
    (ability-trees.md): a skill whose practice is full first, then an ability the points buy, the hero's path's
    first."""
    from app.apps.rpg.rules.player.growth import generic_tree, seat_hero
    from app.apps.rpg.rules.player.progression import points_buy
    from app.apps.rpg.rules.player.requests import status
    from app.apps.rpg.session.turn.suggestions import suggestions

    tree = generic_tree()
    seated = seat_hero(tree, path_id="scout", level=2)
    seated["skills"]["stealth"].update(practiced=1, xp=0)  # practice full for rank 1
    simulation = {"player_state": {"level": 2, "xp": 80, "xp_to_next": 200, "unspent_points": 2,
                                   "skills": seated["skills"], "growth": seated["growth"]}}
    document = {"simulation_state": simulation, "state": {"ability_tree": tree, "ability_state": seated["ability_state"]}}
    offered = suggestions(document)
    # The scout's own tier-1 abilities came free; another path's are on offer (a hero may buy from any).
    assert [row.command for row in offered[:2]] == ["put a point in Stealth", "learn Guarded Strike"]
    assert offered[0].action["slots"] == {"choice": "skill:stealth"}
    for topic in ("progress", "skills"):
        assert any("2 points wait to be spent" in line for line in status(simulation, (topic,)).lines), topic
    # What they buy is said by name, and the example is a skill the hero has.
    said = " ".join(status(simulation, ("progress",), buys=points_buy(document)).lines)
    assert "Your points buy now: Stealth rank 1; the abilit" in said and "Guarded Strike" in said
    example = said.split('("put a point in ')[1].split('"')[0]
    assert example in {row["name"] for row in seated["skills"].values()}
    seated["skills"]["stealth"].update(practiced=0)
    assert "Stealth" not in points_buy(document) and "No skill has the practice" in points_buy(document)
    simulation["player_state"]["unspent_points"] = 0
    assert points_buy(document) == ""
    assert not any(row.action.get("family") == "grow" for row in suggestions(document))


def test_the_quest_suggested_is_one_someone_offered_and_a_finale_last() -> None:
    """The playtest: "I accept the quest The Hollow Meridian." was suggested on every screen, never the captain's
    contract just offered."""
    from app.apps.rpg.session.turn.suggestions import suggestions

    simulation = {"quest_state": {"quests": [
        {"quest_id": "quest:finale", "title": "The Hollow Meridian", "status": "available", "tier": "finale"},
        {"quest_id": "quest:wolves", "title": "Echo beasts on the March roads", "status": "available",
         "offered_by": "npc:rhea"}]}}
    commands = [row.command for row in suggestions({"simulation_state": simulation})]
    assert "I accept the quest Echo beasts on the March roads." in commands
    assert "I accept the quest The Hollow Meridian." not in commands


def test_what_the_heros_quests_ask_now_comes_first() -> None:
    """The playtest: at the Hollow Meridian the Archon's fight was not offered, nor the road to Valecourt."""
    def quest(step: dict, places: list[str]) -> dict:
        return {"quest_id": "q:main", "title": "Main", "status": "active", "locations": places,
                "progress": {"stage": 0}, "steps": [{"id": "s", "summary": "Do it", "all_of": [step]}]}

    archon = _document(quest_state={"quests": [quest({"defeat": "creature:archon"}, ["loc:inn"])]},
                       campaign_mechanics={"creatures": {"creature:archon": {"name": "Hollow Archon"}}})
    first = suggestions(archon)[0]
    assert (first.label, first.command) == ("Fight the Hollow Archon", "I attack the Hollow Archon.")
    far = suggestions(_document(quest_state={"quests": [quest({"reach": "loc:far"}, [])]}))
    assert _labels(far)[0] == "Go to Far"  # set out for it: the journey goes by its roads
    orik = suggestions(_document(quest_state={"quests": [quest({"talk": "npc:orik"}, [])]}))
    asked = orik[0]
    assert (asked.label, asked.command, asked.group, asked.quest) == (
        "Ask Orik about Main", "I ask Orik about Main.", "story", "Main")  # the step's, first
    # The card names the step it answers (EV-3), so what is said counts for it, with no model call.
    assert asked.action == {"family": "talk", "target_id": "npc:orik", "slots": {"step": "q:main|s|0"}}
    assert not any("Liora" in label for label in _labels(orik))


def _active(title: str, quest_id: str, step: dict, **quest) -> dict:
    return {"quest_id": quest_id, "title": title, "status": "active", "progress": {"stage": 0},
            "steps": [{"id": "s", "summary": "Do it", "all_of": [step]}], **quest}


def test_a_step_naming_someone_away_offers_the_road_to_them_and_a_thing_held_to_hand_over() -> None:
    """The playtest: "Bring the frame back to Brother Static at the Undertone" offered nothing while he was away."""
    away = {"npc:static": {"name": "Brother Static", "location_id": "loc:road"}}
    document = _document(quest_state={"quests": [
        _active("A Clean Signal", "q:signal", {"give": "item:frame", "target": "npc:static"}),
        _active("Borrowed Face", "q:face", {"talk": "npc:static"})]},
        hero_knowledge={"entries": {"loc:road": {"kind": "heard_of"}}},
        player_state={"location_id": "loc:inn",
                      "inventory_state": {"items": [{"item_id": "item:frame", "name": "the frame"}]}})
    document["simulation_state"]["world_model"]["npcs"].update(away)
    story = [row for row in suggestions(document) if row.group == "story"]
    # Both quests' steps lead to him: one road, filed under the first quest that asks it.
    assert [(row.label, row.quest) for row in story] == [("Go to The Road", "A Clean Signal")]
    # Here, the frame is handed to him (the give step) and he is asked about the other quest (the talk step).
    document["simulation_state"]["present_npc_state"]["present_npc_ids"].append("npc:static")
    here = {row.label: row for row in suggestions(document) if row.group == "story"}
    assert here["Give the frame to Brother Static"].action == {
        "family": "give", "target_id": "item:frame", "second_target_id": "npc:static"}
    assert "Ask Brother Static about Borrowed Face" in here
    # Without the frame there is nothing to hand over; a place the hero has never heard of is no road to offer.
    document["simulation_state"]["player_state"]["inventory_state"] = {"items": []}
    document["simulation_state"]["present_npc_state"]["present_npc_ids"].remove("npc:static")
    document["simulation_state"]["hero_knowledge"] = {"entries": {}}
    assert [row.label for row in suggestions(document) if row.group == "story"] == []


def test_the_one_the_hero_talks_to_brings_up_their_quests() -> None:
    """From the conversation: the person talked to is asked after the quest they gave, and offers theirs first."""
    document = _document(quest_state={"quests": [
        _active("Rats in the cellar", "q:rats", {"fact": "rats_gone"}, giver_id="npc:orik"),
        {"quest_id": "q:far", "title": "Far errand", "status": "available", "offered_by": "npc:someone"},
        {"quest_id": "q:liora", "title": "Liora's song", "status": "available", "offered_by": "npc:liora"}]})
    document["runtime_state"] = {"dialogue_focus": {"target_id": "npc:liora"}}
    assert [row.label for row in suggestions(document) if row.group == "story"] == ["Take on Liora's song"]
    document["runtime_state"] = {"dialogue_focus": {"target_id": "npc:orik"}}
    labels = [row.label for row in suggestions(document) if row.group == "story"]
    assert labels == ["Ask Orik about Rats in the cellar", "Take on Far errand"]


def test_replies_to_the_one_who_just_answered_lead_the_story_and_fill_the_players_line() -> None:
    """What the hero might say next (dialogue.md, "Replies"; owner, 2026-12-08): first in the story's menu, before what
    the quests ask, naming whom they answer; no action, so picking one puts its words in the line to edit."""
    document = _document(quest_state={"quests": [
        _active("Rats in the cellar", "q:rats", {"fact": "rats_gone"}, giver_id="npc:orik")]})
    document["runtime_state"] = {"dialogue_focus": {"target_id": "npc:orik"}}
    replies = ("I grew up on the salt flats.", "Who else has seen my double?")
    story = [row for row in suggestions(document, replies=replies, replying_to="npc:orik") if row.group == "story"]
    assert [row.label for row in story] == [*replies, "Ask Orik about Rats in the cellar"]
    assert all(row.reply_to == "Orik" and row.action == {} and row.command == row.label for row in story[:2])
    assert story[2].reply_to == ""
    # Offered only to the one the hero is still talking with.
    stale = suggestions(document, replies=replies, replying_to="npc:liora")
    assert not any(row.reply_to for row in stale)

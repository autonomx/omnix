"""What the play screen offers next (RQ-7.3; session/turn/suggestions.py)."""
from __future__ import annotations

from app.apps.rpg.rules.player.requests import status
from app.apps.rpg.rules.quest.progress import open_steps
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
            "providers": {"npc:orik": {"provider_id": "npc:orik", "provider_name": "Orik", "location_id": "loc:inn"}},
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


def test_a_person_in_a_fight_goes_by_their_name_alone() -> None:
    """ "Attack the Dace Murrow" was offered (the Hollowmere playtest)."""
    foe = {"side": "enemy", "name": "Dace Murrow", "kind": "person", "hp": 5, "speaks": True, "engaged": ["player"]}
    combat = {"active": True, "combat_log": [], "participants": {"player": {"side": "party", "hp": 10}, "enemy:1": foe},
              "hero_turn": {"max_points": 8, "points_left": 8, "parts": [["base", 8]], "blows": 0, "acted": False}}
    assert _labels(suggestions(_document(combat_state=combat)))[:2] == ["Attack Dace Murrow", "Keep striking Dace Murrow"]


def test_a_question_comes_with_its_answers() -> None:
    assert [(row.label, row.command) for row in choices(_document(), "move_without_place")] == [
        ("The Road", "go to The Road")]
    assert _labels(choices(_document(), "speech_without_listener")) == ["Orik", "Liora"]
    assert _labels(choices(_document(), "attack_without_target")) == ["Orik", "Liora"]
    assert choices(_document(), "give_without_item") == []


def test_which_meal_is_answered_with_the_meals_on_sale() -> None:
    """The Hollowmere playtest: "Which meal do you want to buy?" was answered with the names of the people here."""
    document = _document()
    world = document["simulation_state"]["world_model"]
    world["providers"] = {"npc:orik": {"provider_id": "npc:orik", "provider_name": "Orik", "location_id": "loc:inn"},
                          "npc:far": {"provider_id": "npc:far", "provider_name": "Far Fen", "location_id": "loc:far"}}
    world["offers"] = {"npc:orik": [
        {"offer_id": "o:stew", "label": "A thick stew", "service_kind": "meal", "price": {"silver": 1}},
        {"offer_id": "o:pie", "label": "Eel pie", "service_kind": "meal", "price": {"copper": 4}},
        {"offer_id": "o:ale", "label": "Small ale", "service_kind": "drink", "price": {"copper": 1}}],
        "npc:far": [{"offer_id": "o:far", "label": "Far bread", "service_kind": "meal", "price": {"copper": 1}}]}
    meals = choices(document, "unclear:meal")
    assert _labels(meals) == ["Eel pie (4 copper)", "A thick stew (1 silver)"]
    assert (meals[1].command, meals[1].action) == ("I buy a thick stew from Orik.", {"family": "buy", "target_id": "o:stew"})
    assert _labels(choices(document, "unclear:drink")) == ["Small ale (1 copper)"]
    assert _labels(choices(document, "unclear:buy")) == ["See Orik's wares"]
    assert _labels(choices(_document(), "unclear:meal")) == ["Orik", "Liora"]  # nothing on sale: whom to talk to
    assert choices(_document(), "unclear:what") == []  # what to give is not answered with who stands here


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
    assert not any("to spend" in row.label for row in suggestions(document))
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


def test_a_hunt_goes_to_the_creatures_own_ground_and_fights_it_there() -> None:
    """The Hollowmere playtest: "Fight the Lamp-Count Shade" was offered at a camp no Shade lives near, and its answer
    was "No Lamp-Count Shade is here. ... you know of Ledger Row"."""
    shade = {"definition_id": "creature:shade", "name": "Lamp Shade", "habitats": {"site_kinds": ["cave"]}}
    hunt = _active("Hunt", "q:hunt", {"defeat": "creature:shade", "count": 3})
    document = _document(quest_state={"quests": [hunt]}, campaign_mechanics={"creatures": {"creature:shade": shade}})
    simulation = document["simulation_state"]
    here = simulation["player_state"]["location_id"]
    simulation["world_model"]["locations"]["loc:cellar"] = {"name": "Old Cave", "atlas": {"kind": "site", "site": "cave"}, "site_kind": "cave"}
    simulation["world_model"].setdefault("routes", []).append({"from": here, "to": "loc:cellar"})
    [there] = [row for row in suggestions(document) if row.quest == "Hunt"]
    assert (there.label, there.reason) == ("Go to Old Cave", "The Lamp Shade lives there.")
    told = " ".join(status(simulation, ("quests",)).lines)  # "where do they live?" was answered with the count alone
    assert "Lamp Shade: it keeps to " in told and "you know of Old Cave." in told
    simulation["player_state"]["location_id"] = "loc:cellar"
    simulation["present_npc_state"] = {"location_id": "loc:cellar", "present_npc_ids": []}
    assert [row.label for row in suggestions(document) if row.quest == "Hunt"] == ["Fight the Lamp Shade"]


def test_a_card_never_makes_a_quests_choice_for_the_hero() -> None:
    """The Hollowmere playtest: "Ask Vosk about The Fork and the Floor" did "Choose to stop, aid or expose the gambit",
    and the quest was over; a world's own choice was made by its first way."""
    ways = [{"told": told, "all_of": [{"talk": "npc:orik", "about": [told]}]} for told in ("It burns.", "It is kept.")]
    steps = ({"summary": "Choose to stop or aid the gambit", "all_of": [{"talk": "npc:orik"}]},
             {"summary": "Tell Orik what becomes of the engine", "any_of": ways})
    for step in steps:
        quest = {**_active("Main", "q:main", {}), "steps": [{"id": "s", **step}]}
        document = _document(quest_state={"quests": [quest]})
        [asked] = [row for row in suggestions(document) if row.group == "story"]
        assert (asked.label, asked.action) == ("Ask Orik about Main", {"family": "talk", "target_id": "npc:orik"})
        assert "yours to say" in asked.reason
        assert all("never by one that asks" in told for _, told in open_steps(document["simulation_state"], "npc:orik"))
    [plain] = open_steps(_document(quest_state={"quests": [_active("Main", "q:main", {"talk": "npc:orik"})]})
                         ["simulation_state"], "npc:orik")
    assert "never by one" not in plain[1]
    # The last step of a story's act ends it one way or the other: talking to one, or talking another out of it.
    last = {"summary": "The lots are at the table", "any_of": [
        {"told": "The crate is landed.", "all_of": [{"talk": "npc:orik"}]},
        {"told": "The lots are stopped.", "all_of": [{"check": "persuade", "target": "npc:liora"}]}]}
    quest = {**_active("Main", "q:main", {}), "steps": [{"id": "s", **last}], "story": True}
    cards = [row for row in suggestions(_document(quest_state={"quests": [quest]})) if row.quest == "Main"]
    assert {row.label: row.action for row in cards} == {
        "Ask Orik about Main": {"family": "talk", "target_id": "npc:orik"},
        "Ask Liora about Main": {"family": "talk", "target_id": "npc:liora"}}


def test_two_people_to_ask_what_they_know_are_no_choice_and_asking_either_does_the_step() -> None:
    """The Hollowmere month: "Ask Imke Tandry about The Sheet", for the way "hear Imke out", was talk alone."""
    ways = [{"told": told, "label": label, "needs": "information", "all_of": [{"talk": who, "about": ["lamp"]}]} for who, label, told in (
        ("npc:orik", "hear Orik out", "He saw a light."), ("npc:liora", "ask Liora at the gate", "She saw no one."))]
    quest = {**_active("Main", "q:main", {}), "story": True, "steps": [
        {"id": "s", "summary": "Orik saw something", "any_of": ways}, {"id": "t", "summary": "Tell it", "any_of": ways}]}
    offered = {row.label: row.action for row in suggestions(_document(quest_state={"quests": [quest]})) if row.quest == "Main"}
    assert offered["Hear Orik out"] == {"family": "talk", "target_id": "npc:orik", "slots": {"step": "q:main|s|0"}}, offered
    quest["progress"] = {"stage": 1}  # the last step of an act ends it one way or the other, whoever is asked
    offered = {row.label: row.action for row in suggestions(_document(quest_state={"quests": [quest]})) if row.quest == "Main"}
    assert "slots" not in offered["Ask Orik about Main"], offered


def test_the_way_that_talks_someone_round_has_its_card_beside_the_one_that_hands_the_proof_over() -> None:
    """The Hollowmere playtest: the act's last card was only to give the stub to the captain it accused."""
    last = {"summary": "The stub is in hand", "any_of": [
        {"told": "It is read out.", "label": "read the stub aloud", "all_of": [
            {"check": "persuade", "target": "npc:liora"}, {"hold": "item:stub"}, {"reach": "loc:inn"}]},
        {"told": "He burns it.", "label": "hand it over", "all_of": [{"give": "item:stub", "target": "npc:orik"}]}]}
    quest = {**_active("Main", "q:main", {}), "steps": [{"id": "s", **last}], "story": True}

    def cards(items: list[dict]) -> dict:
        document = _document(quest_state={"quests": [quest]},
                             player_state={"location_id": "loc:inn", "inventory_state": {"items": items}})
        return {row.label: row for row in suggestions(document) if row.quest == "Main"}

    offered = cards([{"item_id": "item:stub", "name": "Copy-stub"}])
    assert set(offered) == {"Persuade Liora: Main (a roll)", "Give Copy-stub to Orik"}
    tried = offered["Persuade Liora: Main (a roll)"]
    assert (tried.action["family"], tried.action["target_id"], tried.reason) == ("check", "npc:liora", "Read the stub aloud.")
    assert cards([]) == {}  # the stub is still to be found


def test_a_choice_whose_person_named_a_price_offers_to_pay_it() -> None:
    """The Hollowmere playtest: on a step that is the hero's choice, asking again was the only card, and it was told the
    price again. A try at talking them round has none here: it might be the choice's other way."""
    step = {"id": "s", "summary": "The well is settled", "any_of": [
        {"told": "The well is opened.", "label": "open it", "all_of": [{"talk": "npc:orik"}]},
        {"told": "The well stays shut.", "label": "leave it shut", "all_of": [{"talk": "npc:orik"}, {"hold": "item:seal"}]}]}
    quest = {**_active("Main", "q:main", {}), "steps": [step], "story": True}
    ask = {"ask_id": "ask:1", "npc_id": "npc:orik", "kind": "favour", "subject": "q:main|s|0", "about": "the well",
           "ways": {"coin": 20, "checks": {"persuade": 12}}, "status": "open", "made_at": 0}
    document = _document(quest_state={"quests": [quest]}, npc_asks={"ask:1": ask},
                         player_state={"location_id": "loc:inn", "currency": {"silver": 5},
                                       "inventory_state": {"items": [{"item_id": "item:seal", "name": "Seal"}]}})
    offered = {row.label: row.action for row in suggestions(document) if row.quest == "Main"}
    assert any(label.startswith("Pay Orik ") and action["family"] == "pay" and action["target_id"] == "ask:1"
               for label, action in offered.items()), offered
    assert not any(label.startswith("Persuade") for label in offered)


def _active(title: str, quest_id: str, step: dict, **quest) -> dict:
    return {"quest_id": quest_id, "title": title, "status": "active", "progress": {"stage": 0},
            "steps": [{"id": "s", "summary": "Do it", "all_of": [step]}], **quest}


def test_a_step_that_only_reports_offers_to_tell_it() -> None:
    """The Hollowmere playtest: "I ask Dall about Danger on the roads", said to the bounty's giver with the bounty done,
    was answered "start your search there", while the pay changed hands."""
    quest = _active("Danger on the roads", "q:roads", {"talk": "npc:orik"}, giver_id="npc:orik")
    quest["steps"][0]["summary"] = "Tell Orik it is done"
    document = _document(quest_state={"quests": [quest]})
    document["runtime_state"] = {"dialogue_focus": {"target_id": "npc:orik"}}
    assert [(row.label, row.command, row.action) for row in suggestions(document) if row.group == "story"] == [
        ("Tell Orik it is done", "I tell Orik it is done: Danger on the roads.",
         {"family": "talk", "target_id": "npc:orik", "slots": {"step": "q:roads|s|0"}})]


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


def test_a_thing_a_step_asks_the_hero_to_hold_is_offered_where_it_lies() -> None:
    """The Hollowmere playtest: "take a vial off the shelf", and nothing on the screen said that a vial was there."""
    vial = {"item_id": "item:vial", "name": "Set-Down Vial", "category": "quest"}
    document = _document(quest_state={"quests": [_active("The Vial", "q:vial", {"hold": "item:vial"})]},
                         world_items={"by_location": {"loc:inn": [vial]}})
    def story() -> list:
        return [(row.label, row.action) for row in suggestions(document) if row.group == "story"]

    assert story() == [("Take the Set-Down Vial", {"family": "take", "target_id": "item:vial"})]
    document["simulation_state"]["world_items"] = {"by_location": {"loc:road": [vial]}}
    assert story() == []  # elsewhere: where it lies is for the hero to find out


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
    # With nobody's own to go first, what somebody asks in a story goes before an older danger on the roads.
    document["simulation_state"]["quest_state"]["quests"][2]["story"] = True
    assert "Take on Liora's song" in [row.label for row in suggestions(document)]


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


def test_points_that_only_an_attribute_takes_still_have_a_card(monkeypatch) -> None:
    """The Hollowmere playthrough: six points waited, no skill had its practice, and no card said so."""
    from app.apps.rpg.session.turn import suggestions as cards

    # An attribute can always be raised, so it is always among the choices: the card was never shown for want of none.
    monkeypatch.setattr(cards, "growth_choices", lambda _document: ["attribute:strength", "attribute:wisdom"])
    for points, label in ((6, "6 points to spend"), (1, "1 point to spend")):
        offered = cards.suggestions({"simulation_state": {"player_state": {"unspent_points": points}}})
        shown = next(row for row in offered if row.label == label)
        assert shown.action == {"family": "status", "slots": {"status": ["progress"]}}


def test_a_talk_a_story_names_is_said_in_the_ways_own_words() -> None:
    """The Hollowmere playtest: "Ask Odalys about The Bell Under the Tar" was answered as if the writ in the hero's hands
    had never been brought; the story's own words for that way were "take the writ back to Odalys"."""
    def card(label: str, *, choice: bool = False) -> tuple[str, str]:
        ways = [{"told": "He takes it.", "label": label, "all_of": [{"talk": "npc:orik"}]},
                {"told": "It is found out.", "label": "search the inn", "all_of": [{"check": "search"}]}]
        rest = [] if choice else [{"id": "after", "summary": "Then the well", "all_of": [{"reach": "loc:cellar"}]}]
        quest = {**_active("Main", "q:main", {}), "story": True,
                 "steps": [{"id": "s", "summary": "The writ is read", "any_of": ways}, *rest]}
        [row] = [row for row in suggestions(_document(quest_state={"quests": [quest]}))
                 if row.action.get("target_id") == "npc:orik"]
        return row.label, row.command

    assert card("take the writ back to Orik") == ("Take the writ back to Orik", "I take the writ back to Orik.")
    # Words that speak to the player, or don't say who, can't be the hero's.
    assert card("tell Orik what you found")[0] == "Ask Orik about Main"
    assert card("take the writ back")[0] == "Ask Orik about Main"
    # The way that ends an act is the hero's own choice: the card only asks.
    assert card("take the writ back to Orik", choice=True)[0] == "Ask Orik about Main"

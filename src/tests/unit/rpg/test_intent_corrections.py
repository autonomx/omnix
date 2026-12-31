"""Each correction of the model's reading has a name, and a line says which of them changed what it does
(session/turn/intent_corrections.py). The names change nothing: they are the record by which one no longer needed is found."""
from __future__ import annotations

import importlib
import logging
import pkgutil

import pytest

from app.apps.rpg.rules.player.requests import status
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn import corrections, intent
from app.apps.rpg.session.turn.corrections import order, people, whereabouts
from app.apps.rpg.session.turn.intent_corrections import Corrections
from app.apps.rpg.session.turn.intent_line import Correction, Line, corrected, settled
from tests.unit.rpg.test_turn_intent import SCENE, _gateway


def test_a_line_read_as_the_model_read_it_names_no_correction(monkeypatch) -> None:
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9}]}')
    read = intent.read_with_model({}, SCENE, "I greet Bran")
    assert read.reading is not None and read.reading.family == "talk" and read.corrections == ()


def test_a_corrected_line_names_what_corrected_it_and_keeps_its_reason(monkeypatch, caplog) -> None:
    scene = SceneView((*SCENE.entities, SceneEntity("item:gaff", "item", ("Gaff",), here=True)))
    _gateway(monkeypatch, '{"readings": [{"family": "sell", "target_id": "item:gaff", "second_target_id": "npc:bran", '
                          '"confidence": 0.7, "asks": true}]}')
    with caplog.at_level(logging.INFO, logger="app.apps.rpg.session.turn.intent_corrections"):
        read = intent.read_with_model({}, scene, "Bran, what's my gaff worth to you?")
    assert read.corrections == ("worth_asked",)
    assert read.reading is not None and read.reading.reason == "model_reading"  # rules compare it: the name is kept apart
    [line] = [row.getMessage() for row in caplog.records]
    assert "by=worth_asked read=sell decided=talk" in line and "gaff" not in line  # never the player's words


def test_a_correction_that_comes_to_what_the_model_read_is_not_named(monkeypatch) -> None:
    """A name made an id, or an unsure reading made sure, changes what is played; a sure reading made surer does not."""
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "Bran", "confidence": 0.9}]}',
             '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.4}]}',
             '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.7}]}')
    assert intent.read_with_model({}, SCENE, "I greet Bran").corrections == ("words_to_ids",)
    unsure = intent.read_with_model({}, SCENE, "Talk to Bran")  # sure enough to be played only once corrected
    assert unsure.reading is not None and unsure.corrections
    surer = intent.read_with_model({}, SCENE, "Talk to Bran")  # sure enough as it was: the same act, and nothing named
    assert surer.reading is not None and surer.corrections == ()
    monkeypatch.setattr(intent, "_level_choices", lambda *_args: ["attribute:constitution", "attribute:dexterity"])
    _gateway(monkeypatch, '{"readings": [{"family": "grow", "target_id": "", "confidence": 0.55, '
                          '"slots": {"choice": "attribute:constitution"}}]}')
    grown = intent.read_with_model({}, SCENE, "I raise my constitution")  # its name was looked for, and was right already
    assert grown.reading is not None and grown.reading.confidence > 0.55 and grown.corrections == ()


def test_the_record_keeps_the_order_names_each_once_and_skips_a_step_that_changed_nothing() -> None:
    fix = Corrections()
    assert fix(["a"], "first", was=["b"]) == ["a"]
    assert fix({"target_id": "x", "second_target_id": ""}, "same", was={"target_id": "x"})["target_id"] == "x"
    fix("read", "second")
    fix("read again", "first")
    assert fix.names == ["first", "second"]


def test_every_correction_has_its_place_in_the_order_once_and_a_line_it_is_for() -> None:
    """One written and not listed would never run; one listed twice would leave a name that says nothing of which it was."""
    written = {(module.name, name) for module in pkgutil.iter_modules(corrections.__path__)
               for name, one in vars(importlib.import_module(f"{corrections.__name__}.{module.name}")).items()
               if module.name != "order" and isinstance(one, Correction)}
    names = [one.name for one in order.EVERY]
    assert sorted(names) == sorted(name for _, name in written)
    assert len(names) == len(set(names))
    assert [one.name for one in order.EVERY if not one.example.strip() or not (one.apply.__doc__ or "").strip()] == []
    assert {family for one in order.EVERY for family in one.families} <= set(intent.FAMILIES)


def _line(*families: str) -> Line:
    return Line({}, {}, SCENE, "I greet Bran", [], [], [],
                readings=[IntentCandidate(family=family, confidence=0.9, reason="model_reading") for family in families])


def _as(family: str):
    return lambda line: line.first_with(family=family)


def test_corrections_run_in_order_each_on_what_the_one_before_left() -> None:
    fix, line = Corrections(), _line("talk")
    asked, told_, never = (Correction("asked", "x", _as("ask_price"), frozenset({"talk"})),
                           Correction("told", "x", _as("status"), frozenset({"ask_price"})),
                           Correction("never", "x", _as("move"), frozenset({"talk"})))
    assert corrected(line, (asked, told_, never), fix) is None
    assert [row.family for row in line.readings] == ["status"] and fix.names == ["asked", "told"]


def test_what_settles_a_line_ends_its_corrections_and_of_several_as_one_the_first_to_speak_is_run() -> None:
    fix, line = Corrections(), _line("talk", "look")
    silent, first, second = Correction("silent", "x", lambda _: None), Correction("first", "x", _as("give")), Correction("second", "x", _as("sell"))
    settles = Correction("settles", "x", lambda line: settled("rest"))
    read = corrected(line, ((silent, first, second), settles, second), fix)
    assert read is not None and read.reading is not None and read.reading.family == "rest"
    assert [row.family for row in line.readings] == ["give", "look"] and fix.names == ["first", "settles"]


def test_a_correction_for_a_family_is_not_asked_of_a_line_read_as_nothing() -> None:
    fix, line = Corrections(), _line()
    assert corrected(line, (Correction("one", "x", _as("give"), frozenset({"talk"})),), fix) is None and fix.names == []


def test_a_growth_named_when_the_model_read_nothing_is_read(monkeypatch) -> None:
    """The line's own words name it: an answer with no reading at all broke the reader."""
    monkeypatch.setattr(intent, "_level_choices", lambda *_args: ["attribute:constitution", "attribute:dexterity"])
    _gateway(monkeypatch, '{"readings": [], "question": "Which do you mean?", "question_about": "grow"}')
    read = intent.read_with_model({}, SCENE, "I raise my constitution")
    assert read.reading is not None and (read.reading.family, read.reading.slots.choice) == ("grow", "attribute:constitution")


def test_a_question_on_what_to_buy_says_what_it_is_about(monkeypatch) -> None:
    """Its answers were the people here ("Which meal do you want to buy?")."""
    _gateway(monkeypatch, '{"readings": [], "question": "She sells no pottage. Which meal do you want to buy?"}')
    read = intent.read_with_model({}, SCENE, "I buy a bowl of pottage")
    assert (read.reading, read.question_about) == (None, "meal")
    _gateway(monkeypatch, '{"readings": [], "question": "Which do you want?"}')
    assert intent.read_with_model({}, SCENE, "I buy a lamp").question_about == "buy"
    assert intent.read_with_model({}, SCENE, "I take the old one").question_about == ""


def test_listening_in_is_a_try_at_hearing_whatever_it_was_read_as(monkeypatch) -> None:
    _gateway(monkeypatch, '{"readings": [{"family": "look", "confidence": 0.7, "slots": {"status": ["doings"]}}]}')
    read = intent.read_with_model({}, SCENE, "I listen in on what they are saying")
    assert read.reading is not None and (read.reading.family, read.reading.reason) == ("check", "check:notice")
    assert read.corrections == ("listens",)


def test_what_all_the_traders_sell_is_told_and_one_traders_goods_are_not() -> None:
    from app.apps.rpg.session.turn.corrections.trade import wares_of_all

    def read(text: str):
        return wares_of_all.apply(Line({}, {}, SCENE, text, [], [], [], readings=[]))

    for text in ("What do Yeva and the others sell here? I look over the wares.", "I browse the wares", "What is the market selling today?"):
        assert read(text) is not None and read(text).reading.slots.status == ("wares",), text
    for text in ("What does cloth sell for in the market?", "I look at the wares cart", "What do people say of Bran?", "I see Yeva's wares"):
        assert read(text) is None, text


def test_reading_the_wanted_board_is_the_laws_board_where_there_is_one() -> None:
    # The Hollowmere playtest: a look at a thing of the place, and "There is nothing like that here to look at."
    from app.apps.rpg.session.turn.corrections.rows import reads_the_wanted_board

    at_the_post = SceneView((*SCENE.entities, SceneEntity("law:board", "law", ("Read the wanted board",), True)))

    def read(text: str, scene=at_the_post, family: str = "look", **more):
        row = {"family": family, "target_id": "", "confidence": 0.8, **more}
        return reads_the_wanted_board.apply(Line({}, {}, scene, text, [], [], [row], readings=[]))

    for text in ("I read the wanted board at the watch post.", "I look over the bounty notices", "I check the wanted posters"):
        assert read(text)[0]["target_id"] == "law:board", text
    assert read("I read the wanted board.", SCENE) is None and read("I read the tally board.") is None
    assert read("Is there a wanted board here?", asks=True) is None and read("I tell him he's wanted by the board", family="talk") is None


def test_the_lock_picked_in_the_cells_is_the_cells_own() -> None:
    # The Hollowmere playtest: read as the town's strongbox, and refused as no act for the cells.
    from app.apps.rpg.session.turn.corrections.rows import works_the_cells_lock

    held = SceneView((*SCENE.entities, SceneEntity("law:pick_lock", "law", ("Pick the cell's lock",), True)))

    def read(text: str, scene=held, family: str = "check"):
        row = {"family": family, "target_id": "strongbox:ent:places:001", "confidence": 0.8}
        return works_the_cells_lock.apply(Line({}, {}, scene, text, [], [], [row], readings=[]))

    assert read("I pick the lock")[0] == {**read("I try to force the lock", family="steal")[0], "target_id": "law:pick_lock"}
    assert read("I pick the lock", SCENE) is None and read("I pick the lock of the strongbox") is None
    assert read("I pick the lock", family="law") is None and read("I lock eyes with the turnkey") is None


def test_a_look_at_what_the_places_description_names_is_a_look_around() -> None:
    # The Hollowmere playtest: "I read the tally board." was aimed at a fact's id, and nothing like that was there.
    from app.apps.rpg.session.turn.corrections.rows import looks_at_what_stands_here

    simulation = {"player_state": {"location_id": "camp"}, "world_model": {"locations": {"camp": {
        "description": "A tarred-canvas camp with rope racks and a tally board where each crew chalks its dead."}}}}

    def read(text: str, target: str = "005-seen-1", **more):
        row = {"family": "look", "target_id": target, "confidence": 0.8, **more}
        return looks_at_what_stands_here.apply(Line({}, simulation, SCENE, text, [], [], [row], readings=[]))

    found = read("I read the tally board.")
    assert found is not None and (found[0]["family"], found[0]["target_id"]) == ("look", "")
    assert read("I look at the board", "npc:bran")[0]["target_id"] == ""  # aimed at who stood by
    assert read("I look at the golden throne.") is None and read("I look at Bran by the board", "npc:bran") is None
    assert read("I look at him by the board", "npc:bran") is None
    assert read("Is there a tally board?", asks=True) is None


def test_a_look_at_what_a_quest_showed_here_tells_it_again() -> None:
    # The Hollowmere playtest: "I read the waybill on the tailboard" looked at the carter; only the story knew of it.
    from app.apps.rpg.session.turn.corrections.rows import looks_at_what_stands_here
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolvers import outcome_lines

    told = "The cart stands at the gate, its waybill nailed to the tailboard."
    quest = {"quest_id": "q", "status": "active", "progress": {"stage": 1, "branches": [{"stage": 0, "branch": 0}]}, "steps": [
        {"id": "a", "any_of": [{"all_of": [{"reach": "yard"}], "told": told}]}, {"id": "b", "all_of": [{"reach": "pit"}]}]}
    simulation = {"player_state": {"location_id": "yard"}, "quest_state": {"quests": [quest]}, "world_model": {
        "locations": {"yard": {"name": "Yard"}, "pit": {"name": "Pit"}}, "npcs": {"npc:bran": {"name": "Bran", "role": "carter"}}}}

    def read(text: str):
        row = {"family": "look", "target_id": "npc:bran", "confidence": 0.6}
        return looks_at_what_stands_here.apply(Line({}, simulation, SCENE, text, [], [], [row], readings=[]))

    assert read("I read the waybill on the tailboard")[0]["target_id"] == ""
    assert read("I look at the carter by the cart") is None
    look = PlannedAction(mechanic="look")
    assert f"What you found here: {told}" in outcome_lines(look, {"state": {"simulation_state": simulation}, "simulation_state": simulation})
    simulation["player_state"]["location_id"] = "pit"
    assert read("I read the waybill on the tailboard") is None


def test_reading_a_quests_thing_in_the_pack_is_a_look_at_it() -> None:
    # The Hollowmere playtest: "I read the copy-book" used it, and "I compare the count with the copy-book" was not known.
    from app.apps.rpg.session.turn.corrections.rows import reads_what_they_hold
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolvers import outcome_lines

    told = "The weigh column says six lent lives where the waybill says nine."
    quest = {"quest_id": "q", "status": "active", "progress": {"stage": 1, "branches": [{"stage": 0, "branch": 0}]}, "steps": [
        {"id": "a", "any_of": [{"all_of": [{"talk": "npc:bran"}], "told": "Bran hands it over."},
                               {"all_of": [{"hold": "i:book"}], "told": told},
                               {"all_of": [{"hold": "i:book"}, {"reach": "pit"}], "told": "Only at the pit."}]},
        {"id": "b", "any_of": [{"all_of": [{"hold": "i:book"}], "told": "Not yet."}]}]}
    pack = [{"item_id": "i:book", "name": "Weigh-Yard Copy-Book", "category": "quest", "description": "A ledger."},
            {"item_id": "i:pick", "name": "Cutter's Pick", "category": "weapon"}]
    simulation = {"player_state": {"location_id": "yard", "inventory_state": {"items": pack}}, "quest_state": {"quests": [quest]},
                  "world_model": {"locations": {"yard": {"name": "Yard"}}}}

    def read(text: str, family: str, target: str, **more):
        row = {"family": family, "target_id": target, "confidence": 0.7, **more}
        return reads_what_they_hold.apply(Line({}, simulation, SCENE, text, [], [], [row], readings=[]))

    for text, family, target in (("I read the copy-book", "use_item", "i:book"), ("I compare the waybill's count with the copy-book", "settle", "q")):
        found = read(text, family, target)
        assert found is not None and (found[0]["family"], found[0]["target_id"]) == ("look", "i:book")
    assert read("I lay the copy-book against the shift board", "drop", "i:book")[0]["family"] == "look"
    assert read("I compare the counts in the copy-book", "check", "", check="search")[0]["target_id"] == "i:book"
    assert read("I put down the copy-book", "drop", "i:book") is None
    # What others will read of it is no reading of the hero's: nailed up, it settles the matter.
    assert read("I nail the copy-book to the shed wall where the whole row can read it", "settle", "q") is None
    assert read("I hold the copy-book up to the lamp so I can read it", "use_item", "i:book")[0]["family"] == "look"
    assert read("I hold the copy-book against the board", "look", "i:chit", confidence=0.4)[0] == {
        "family": "look", "check": "", "target_id": "i:book", "slots": {}, "confidence": 0.65}
    assert read("I hold the copy-book against the board", "look", "i:chit") is None  # sure of it: left as it was read
    assert read("I read the crowd for a copy-book thief", "check", "", check="insight") is None
    assert read("I use the pick", "use_item", "i:pick") is None and read("I read the sky", "use_item", "i:pick") is None
    document = {"state": {"simulation_state": simulation}, "simulation_state": simulation}
    [line, *_] = outcome_lines(PlannedAction(mechanic="look", target_id="i:book"), document)
    assert line == f"You look over your Weigh-Yard Copy-Book: A ledger. {told}"


def test_a_look_around_is_at_nothing_in_particular() -> None:
    from app.apps.rpg.session.turn.corrections.rows import looks_about

    def read(text: str, target: str = "loc:next"):
        return looks_about.apply(Line({}, {}, SCENE, text, [], [], [{"family": "look", "target_id": target, "confidence": 0.6}], readings=[]))

    for text in ("look around", "I look around.", "I take a good look around here", "Look about me"):
        assert read(text)[0]["target_id"] == ""
    assert read("I look around the tower") is None and read("I look around", "") is None


def test_a_look_over_one_traders_wares_is_told_as_their_wares() -> None:
    # The Hollowmere playtest: aimed at the first thing they sell, it was asked back with a list of the people here.
    from app.apps.rpg.session.turn.corrections.rows import looks_over_wares

    simulation = {"world_model": {"offers": {"npc:bran": [{"offer_id": "npc:bran:rope", "label": "Rope"}]}}}

    def read(text: str, target: str, family: str = "look"):
        return looks_over_wares.apply(Line({}, simulation, SCENE, text, [], [], [{"family": family, "target_id": target}], readings=[]))

    for text, target in (("I look over Bran's wares.", "npc:bran:rope"), ("I look over Bran's wares.", "npc:bran"), ("I look at the rope", "npc:bran:rope")):
        found = read(text, target)
        assert found is not None and (found.reading.family, found.reading.target_id, found.reading.second_target_id) == ("buy", None, "npc:bran")
    assert read("I look at Bran.", "npc:bran") is None and read("I buy the rope", "npc:bran:rope", "buy") is None
    # Theirs whom the line names, whatever it was aimed at: at Iven's, somebody else's bread was shown, or nothing.
    for target, family in (("", "look"), ("npc:yeva:bread", "look"), ("npc:yeva:bread", "buy")):
        assert read("I look at Bran's wares", target, family).reading.second_target_id == "npc:bran"
    assert read("I look at the goods cart by Bran", "", "look") is None
    for text in ("I examine Bran's stolen goods", "I look for whoever stole Bran's goods", "I see Bran steal the goods"):
        assert read(text, "") is None, text  # what is no longer on sale isn't looked over

    # A stall here is nobody of the scene; one elsewhere is not looked over from here.
    simulation |= {"player_state": {"location_id": "square"}}
    simulation["world_model"] |= {"offers": {"animals:square": [{"offer_id": "animals:square:horse", "label": "Riding horse"}]},
                                  "locations": {"square": {"name": "Square"}, "far": {"name": "Far"}}}
    for place, seller in (("square", "animals:square"), ("far", "")):
        simulation["world_model"]["providers"] = {"animals:square": {
            "provider_id": "animals:square", "provider_name": "Animal seller", "location_id": place, "stands": True}}
        found = read("I look for a horse to buy", "animals:square:horse")
        assert (found.reading.second_target_id if found else "") == seller
    # A stall named by its name, whatever it was aimed at: at the provisions stall's, the fine goods' was shown.
    simulation["world_model"]["offers"] |= {"stall:square": [{"offer_id": "stall:square:meal", "label": "A plain meal"}]}
    simulation["world_model"]["providers"] |= {"stall:square": {
        "provider_id": "stall:square", "provider_name": "Provisions stall", "location_id": "square", "stands": True},
        "animals:square": {**simulation["world_model"]["providers"]["animals:square"], "location_id": "square"}}
    assert read("I look at the provisions stall's wares", "animals:square").reading.second_target_id == "stall:square"
    simulation["world_model"]["providers"]["animals:square"]["location_id"] = "square"
    # Looking for one to buy is not buying the first of them; asking for that one, or saying so, is.
    assert read("I look for a horse to buy", "animals:square:horse", "buy").reading.second_target_id == "animals:square"
    assert read("I'm looking for horses for sale.", "animals:square:horse", "buy") is not None
    assert read("I look for a horse at the animal stall", "animals:square:horse", "buy").reading.target_id is None
    for bought in ("I buy a horse", "I look for a horse to buy and pay for the first one"):
        assert read(bought, "animals:square:horse", "buy") is None


@pytest.mark.parametrize(("text", "back"), [
    ("rewind one turn", True), ("Undo that", True), ("undo", True), ("Go back two turns.", True), ("load my last save", True),
    ("I take back my word", False), ("I go back to the market", False), ("I undo the knot", False), ("I rewind the clock", False)])
def test_a_turn_taken_back_is_the_games_own_button(text: str, back: bool) -> None:
    from app.apps.rpg.rules.player.requests import status
    from app.apps.rpg.session.turn.corrections.rows import takes_a_turn_back

    found = takes_a_turn_back.apply(Line({}, {}, SCENE, text, [], [], [{"family": "status"}], readings=[]))
    assert (found is not None and found.reading.slots.status == ("undo",)) is back
    assert not back or "Undo last turn" in " ".join(status({}, ("undo",)).lines)


@pytest.mark.parametrize(("text", "meant"), [
    ("What do I do next?", True), ("So, what should we do now?", True), ("What's next for me?", True),
    ("What do I do next with the gears?", False), ("I ask what I should do next", False)])
def test_what_to_do_next_is_asked_of_the_quest_log(text: str, meant: bool) -> None:
    from app.apps.rpg.session.turn.corrections.rows import whats_next

    found = whats_next.apply(Line({}, {}, SCENE, text, [], [], [{"family": "talk", "target_id": "npc:bran"}], readings=[]))
    assert (found is not None and found.reading.slots.status == ("quests",)) is meant


@pytest.mark.parametrize(("text", "meant"), [
    ("I set the difficulty lower in the settings", True), ("Set the difficulty to hard", True), ("What settings can I change?", True),
    ("Make the fights easier", True), ("I make my way through the crowd with difficulty", False), ("I pry the stones from their settings", False),
    ("I climb the wall with difficulty", False), ("I set the table", False)])
def test_the_rules_of_play_are_the_settings_screens(text: str, meant: bool) -> None:
    from app.apps.rpg.session.turn.corrections.rows import settings_meant

    found = settings_meant.apply(Line({}, {}, SCENE, text, [], [], [{"family": "status"}], readings=[]))
    assert (found is not None and found.reading.slots.status == ("settings",)) is meant
    assert not meant or "open Settings" in " ".join(status({}, ("settings",)).lines)


def test_a_meal_shared_with_a_companion_is_one_for_each() -> None:
    # The Hollowmere playtest: "I share a hot meal with Ysolde" bought one meal, and only she ate.
    from app.apps.rpg.session.turn.corrections.trade import eaten_together

    simulation = {
        "player_state": {"location_id": "inn", "party_state": {"companions": [
            {"npc_id": "npc:y", "name": "Ysolde Marrowhand", "status": "active"}]}},
        "present_npc_state": {"present_npc_ids": ["npc:bran"]},
        "world_model": {"providers": {"npc:bran": {"provider_id": "npc:bran", "location_id": "inn"}},
                        "npcs": {"npc:bran": {"name": "Bran", "location_id": "inn"}},
                        "locations": {"inn": {"name": "Inn"}},
                        "offers": {"npc:bran": [{"offer_id": "bran:meal", "label": "A hot meal", "service_kind": "meal"},
                                                {"offer_id": "bran:rope", "label": "Rope"}]}}}

    def read(text: str, target: str = "bran:meal", **slots):
        buy = IntentCandidate(family="buy", target_id=target, target_kind="offer", confidence=0.9, reason="model_reading",
                              slots=ReadingSlots(**slots))
        found = eaten_together.apply(Line({}, simulation, SCENE, text, [], [], [], readings=[buy]))
        return None if found is None else (found[0].slots.quantity, found[0].second_target_id)

    assert read("I share a hot meal with Ysolde") == (2, "npc:y")
    assert read("I buy a hot meal for the both of us") == (2, "npc:y")
    simulation["player_state"]["party_state"]["companions"].append({"npc_id": "npc:e", "name": "Edda", "status": "active"})
    assert read("I share a hot meal with Ysolde and my mother") == (2, "npc:y")  # nobody's mother travels with them
    simulation["world_model"]["npcs"]["npc:e"] = {"name": "Edda", "kin": [{"id": "t", "with": "hero", "tie": "child"}]}
    assert read("I share a hot meal with Ysolde and my mother") == (3, "npc:y")
    assert read("I share a hot meal with my mother and Ysolde") == (3, "npc:y")
    assert read("I share a hot meal with Ysolde", quantity=3) == (3, None)  # as many as the line says
    assert read("I share some rope with Ysolde", "bran:rope") == (None, None)
    for text in ("I eat a hot meal with Ysolde", "I share a hot meal with Bran", "I buy a hot meal"):
        assert read(text) is None, text
    # "Two drinks, one for me and one for Ysolde": the thirstier Edda drank the one bought for Ysolde by name.
    def treated(text: str, **slots) -> tuple:
        buy = IntentCandidate(family="buy", target_id="bran:meal", target_kind="offer", confidence=0.9,
                              reason="model_reading", slots=ReadingSlots(**slots))
        [found] = eaten_together.apply(Line({}, simulation, SCENE, text, [], [], [], readings=[buy]))
        return found.slots.quantity, found.slots.topics

    assert treated("I buy two hot meals, one for me and one for Ysolde", quantity=2) == (2, ("npc:y",))
    assert treated("I buy a hot meal for me and one for Ysolde") == (2, ("npc:y",))
    assert treated("I buy two hot meals for Ysolde and Edda", quantity=2) == (2, ("npc:y", "npc:e"))
    assert treated("I buy a hot meal for Ysolde") == (None, ())

    # Food out of the pack too: "We eat coarse rations together, all three of us" fed the hero alone.
    def from_the_pack(text: str) -> tuple:
        use = IntentCandidate(family="use_item", target_id="item:ration", target_kind="item", confidence=0.9,
                              reason="model_reading", slots=ReadingSlots(quantity=3))
        found = eaten_together.apply(Line({}, simulation, SCENE, text, [], [], [], readings=[use]))
        return found[0].slots.topics if found else ()

    assert from_the_pack("We eat coarse rations together, all three of us") == ("npc:y", "npc:e")
    assert from_the_pack("We share a ration with Ysolde") == ("npc:y",)
    assert from_the_pack("I eat a coarse ration with Ysolde and Edda, one each") == ("npc:y", "npc:e")
    assert from_the_pack("I eat a coarse ration") == ()


def test_a_bounty_asked_after_is_told_from_the_log_and_what_to_improve_is_the_heros_own_growth(monkeypatch) -> None:
    # The Hollowmere playtest: one told what people say of the hero, the other that nothing can be made here.
    asks = '{"readings": [{"family": "%s", "confidence": 0.8, "asks": true, "slots": {%s}}]}'

    def read(text: str, family: str, slots: str) -> tuple[str, ...]:
        _gateway(monkeypatch, asks % (family, slots))
        found = intent.read_with_model({}, SCENE, text).reading
        return (found.family, *found.slots.status) if found else ()

    standing = '"status": "standing"'
    assert read("How do I stand with the bounty on the Revenants?", "status", standing) == ("status", "quests")
    assert read("How do I stand with the bounty on my head?", "status", standing) == ("status", "standing")
    assert read("How do I stand here?", "status", standing) == ("status", "standing")
    assert read("What can I improve now?", "craft", '"craft": "improve"') == ("status", "skills", "progress")
    assert read("What powers could I learn, and from whom?", "talk", '"topic": "powers"') == ("status", "skills", "progress")
    assert read("What can I improve at this bench?", "craft", '"craft": "improve"')[:1] != ("status",)
    # Put to nobody, what a quest still asks is the log's to say; put to somebody by name, it is theirs.
    talk = '"topics": ["work"]'
    for asked in ("What do I need to do for the lamp-thieves request?", "What must I do now?", "What is on my mind to do now?"):
        assert read(asked, "talk", talk) == ("status", "quests"), asked
    for theirs in ("Bran, what do I need to do for the job?", "What do I need to do to join them?"):
        assert read(theirs, "talk", talk)[:1] != ("status",), theirs


def test_a_petition_nobody_here_can_take_is_told_where_it_goes() -> None:
    from app.apps.rpg.session.turn.corrections import people
    from tests.unit.rpg.test_politics_day import COUNCIL, _governed

    simulation = _governed()["simulation_state"]
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:mira"]}

    def read(text: str):
        return people.petitioned_elsewhere.apply(Line({}, simulation, SCENE, text, [], [], [], readings=[]))

    answered = read("I petition the Town Council about the wolves.")
    assert answered is not None and answered == people.told("petition", (COUNCIL,))
    assert read("Whom could I petition here?") is None  # a question is for somebody to answer
    assert read("I greet the Town Council's clerk.") is None


def test_a_bribe_for_a_vote_is_no_gift_of_coin() -> None:
    """The Hollowmere playtest: "I offer Dall a bribe of five gold for his vote" gave Dall five gold and bought nothing."""
    from app.apps.rpg.session.turn.corrections import people
    from tests.unit.rpg.test_politics_day import COUNCIL, _governed

    simulation = _governed()["simulation_state"]
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:bran"]}
    gift = IntentCandidate(family="lend", target_id="npc:bran", target_kind="person", confidence=0.6, reason="model_reading",
                           slots=ReadingSlots(finance="give", money="5 gold"))

    def read(text: str) -> str:
        found = people.vote_bought.apply(Line({}, simulation, SCENE, text, [], [], [], readings=[gift]))
        return (found.reading.target_id or "") if found and found.reading else ""

    assert read("I offer Bran a bribe of five gold for his vote.") == f"politics:bribe:{COUNCIL}:npc:bran"
    assert read("I pay Bran 5 gold to vote my way.") == f"politics:bribe:{COUNCIL}:npc:bran"
    assert read("I give Bran 5 gold.") == ""
    assert read("I offer Bran a bribe to let me into the cellar.") == ""


def test_a_question_put_by_name_is_not_answered_with_the_heros_pack(monkeypatch) -> None:
    """The Hollowmere playtest: "How much do I owe for this, Captain Dall?", to Warden-Captain Brannoch Dall."""
    scene = SceneView((*SCENE.entities, SceneEntity("npc:dall", "person", ("Warden-Captain Brannoch Dall",), here=True)))

    def read(text: str) -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "status", "confidence": 0.8, "asks": true, "slots": {"status": "inventory"}}]}')
        found = intent.read_with_model({}, scene, text).reading
        return (found.family, found.target_id or "") if found else ("", "")

    assert read("How much do I owe for this, Captain Dall?") == ("talk", "npc:dall")
    assert read("Warden Dall, what have I got to pay?") == ("talk", "npc:dall")
    assert read("What do I have on me?") == ("status", "")


def test_a_question_the_hero_asks_is_put_to_the_only_one_there(monkeypatch) -> None:
    """The month in Hollowmere: with only Odalys there it was answered "You have found out nothing of what others are up to"."""
    odalys = SceneEntity("npc:odalys", "person", ("Odalys Brand",), here=True)
    vosk = SceneEntity("npc:vosk", "person", ("Vosk",), here=True)

    def read(text: str, *people: SceneEntity, focus: str = "") -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "status", "confidence": 0.8, "asks": true, "slots": {"status": "doings"}}]}')
        found = intent.read_with_model({}, SceneView(people, focus_id=focus), text).reading
        return (found.family, found.target_id or "") if found else ("", "")

    line = "I ask who is looking for an escort for the bread cart"
    assert read(line, odalys) == ("talk", "npc:odalys")
    assert read(line, odalys, vosk, focus="npc:vosk") == ("talk", "npc:vosk")
    assert read(line, odalys, vosk) == ("talk", "")  # said to the room
    assert read(line) == ("status", "")
    assert read("What have I found out of what others are up to?", odalys) == ("status", "")


def test_a_home_shared_is_no_place_in_the_party(monkeypatch) -> None:
    """The Hollowmere playtest: the hero's mother asked four silver a day to live with her."""
    def read(text: str) -> str:
        _gateway(monkeypatch, '{"readings": [{"family": "party", "target_id": "npc:bran", "confidence": 0.6}]}')
        found = intent.read_with_model({}, SCENE, text).reading
        return found.family if found else ""

    assert read("Bran, will you come and live with me when I have a house of my own?") == "talk"
    assert read("Bran, move in with me") == "talk"
    assert read("Bran, join me and live with me on the road") == read("Bran, come with me") == "party"
    assert read("I'll come aboard with you") == read("Bran, can I come with you?") == "talk"  # the hero goes with them


def test_an_hour_given_to_a_power_is_practice_of_its_skill(monkeypatch) -> None:
    """The Hollowmere playtest: "I practise my dull pulse for an hour" was told that Dull Pulse needs a foe."""
    from app.apps.rpg.session.turn.corrections import growth

    monkeypatch.setattr(growth.ability_use, "find", lambda document, ref: {"skill": "resonance"} if ref == "dull_pulse" else None)
    scene = SceneView((*SCENE.entities, SceneEntity("dull_pulse", "ability", ("Dull Pulse",), here=True),
                       SceneEntity("skill:resonance", "skill", ("Resonance",), here=True)))

    def read(text: str) -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "ability", "target_id": "dull_pulse", "confidence": 0.9}]}')
        found = intent.read_with_model({}, scene, text).reading
        return (found.family, found.target_id or "") if found else ("", "")

    assert read("I practise my dull pulse for an hour") == read("I'll train my Dull Pulse") == ("practice", "skill:resonance")
    assert read("I use my dull pulse") == read("I practise on the post with dull pulse") == ("ability", "dull_pulse")


def test_a_power_with_nothing_left_to_strike_is_told_so_and_no_creature_is_named(monkeypatch) -> None:
    """The Hollowmere playtest: "I use Dull Pulse on it", its fight just won, was asked which creature was meant, and
    the world's hidden master was the first named."""
    from app.apps.rpg.session.turn.corrections import growth

    blow = {"ability_id": "dull_pulse", "effect_ops": [{"op": "resource_delta", "target": "target", "resource": "hp", "amount": -9}]}
    mend = {"ability_id": "mend", "effect_ops": [{"op": "resource_delta", "target": "self", "resource": "hp", "amount": 9}]}
    monkeypatch.setattr(growth.ability_use, "find", lambda document, ref: {"dull_pulse": blow, "mend": mend}.get(ref))
    scene = SceneView((*SCENE.entities, SceneEntity("dull_pulse", "ability", ("Dull Pulse",), here=True),
                       SceneEntity("mend", "ability", ("Mend",), here=True),
                       SceneEntity("ent:sleeper", "creature", ("The Sleeper Below",), here=False)))

    def read(text: str, about: str = ', "question_about": "ability"') -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [], "question": "Which: The Sleeper Below?"' + about + "}")
        answered = intent.read_with_model({}, scene, text)
        return (answered.reading.family, answered.reading.target_id or "") if answered.reading else ("", answered.question)

    assert read("I use Dull Pulse on it") == read("I use Dull Pulse on it", "") == ("ability", "dull_pulse")
    assert read("I use Dull Pulse on Bran") == read("I use Mend on it") == ("", "Which: The Sleeper Below?")


def test_work_asked_of_somebody_here_is_theirs_to_answer(monkeypatch) -> None:
    """The Hollowmere playtest: "I ask Vosk if he has any work or trouble I could help with", aimed at somebody else, was
    told who takes on hands for pay, and Vosk said nothing."""
    def read(text: str) -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "work", "confidence": 0.9, "asks": true}]}')
        found = intent.read_with_model({}, SCENE, text).reading
        return (found.family, found.target_id or "") if found else ("", "")

    assert read("I ask Bran if he has any work I could help with") == ("talk", "npc:bran")
    assert read("What work could I do here for pay?") == ("work", "")


def test_supper_with_somebody_is_eating_and_not_minutes_at_an_empty_table(monkeypatch) -> None:
    """The Hollowmere playtest: "I eat supper with my mother and Ysolde", with nothing to eat, passed some minutes."""
    def read(text: str) -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "attempt", "confidence": 0.6}]}')
        found = intent.read_with_model({}, SCENE, text).reading
        return (found.family, found.slots.provision) if found else ("", "")

    assert read("I eat supper with my mother and Ysolde") == read("I sit down to eat some food") == ("provision", "eat")
    assert read("I eat the letter before anyone can read it")[0] == "attempt"


def test_somebody_sought_who_is_elsewhere_is_told_where_they_are(monkeypatch) -> None:
    """The Hollowmere playtest: "I look for Garth Ludd", a look at somebody who isn't here, was "I couldn't tell whom you
    are asking"."""
    scene = SceneView((*SCENE.entities, SceneEntity("npc:garth", "person", ("Garth Ludd",))))

    def read(text: str) -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "look", "target_id": "npc:garth", "confidence": 0.9, "asks": true}]}')
        found = intent.read_with_model({}, scene, text).reading
        return (found.family, found.target_id or "") if found else ("", "")

    assert read("I look for Garth Ludd") == read("I go and find Garth Ludd") == ("look", "npc:garth")


def test_work_asked_for_where_no_board_hangs_is_told_where_the_boards_are(monkeypatch) -> None:
    """The Hollowmere playtest: "What else does the board have for me?", away from the guild, was a deal with nobody."""
    asked = '{"readings": [{"family": "broker", "target_id": "npc:garth", "confidence": 0.8, "asks": true}]}'
    _gateway(monkeypatch, asked, asked)
    text = "What else does the board have for me?"
    read = intent.read_with_model({}, SCENE, text).reading
    assert read is not None and (read.family, read.slots.status) == ("status", ("boards",))
    at_it = SceneView((*SCENE.entities, SceneEntity("broker:board:guild", "broker", ("Look at the board",), here=True)))
    read = intent.read_with_model({}, at_it, text).reading
    assert read is None or read.slots.status != ("boards",)


def test_what_an_officer_would_have_of_the_hero_is_asked_of_them(monkeypatch) -> None:
    # The Hollowmere playtest: Dall was asked what would earn his trust, and the rulebook listed the offices.
    who = next(entity.entity_id for entity in SCENE.entities if entity.kind == "person" and entity.here)
    _gateway(monkeypatch, *[f'{{"readings": [{{"family": "talk", "target_id": "{who}", "confidence": 0.8, "asks": true}}]}}'] * 2)
    mine = intent.read_with_model({}, SCENE, '"What would it take for you to trust me with more than a seat on the council?"').reading
    assert (mine.family, mine.target_id) == ("talk", who)
    assert intent.read_with_model({}, SCENE, "How could I get a seat on the council here?").reading.family == "status"


def test_a_quest_asked_about_by_its_title_is_told_and_no_other(monkeypatch) -> None:
    # The Hollowmere playtest: "What is The Name Read at the Gate about?" got the titles of the log again.
    scene = SceneView((SceneEntity("q:1", "quest", ("The Name Read at the Gate",), True),
                       SceneEntity("q:2", "quest", ("The Older Clause",), False)))
    _gateway(monkeypatch, *['{"readings": [{"family": "status", "confidence": 0.8, "asks": true, '
                            '"slots": {"status": "quests"}}]}'] * 3)

    def read(text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
        found = intent.read_with_model({}, scene, text).reading
        return found.slots.status, found.slots.topics

    assert read("What is The Name Read at the Gate about?") == (("quests",), ("q:1",))
    assert read("What is The Older Clause about?") == (("quests",), ())  # nobody has offered it: it isn't told
    assert read("What quests have I got?") == (("quests",), ())
    simulation = {"quest_state": {"quests": [
        {"quest_id": "q:1", "title": "The Name Read at the Gate", "status": "available", "giver_name": "Dall",
         "premise": "A Warden sits in the cells", "objective": "Find who took the copy.", "truth": "It was Dall."},
        {"quest_id": "q:3", "title": "Feet Nobody Dug", "status": "active", "objective": "Ask Bran."}]}}
    assert status(simulation, ("quests",), offers=("q:1",)).lines == [
        "The Name Read at the Gate (offered to you by Dall): A Warden sits in the cells."]
    simulation["quest_state"]["quests"][0]["reward"] = {"xp": 320, "currency": {"gold": 4, "silver": 8}}
    assert status(simulation, ("quests",), offers=("q:1",)).lines == [
        "The Name Read at the Gate (offered to you by Dall): A Warden sits in the cells. "
        "It pays: 4 gold, 8 silver and 320 experience."]
    told = " ".join(status(simulation, ("quests",), offers=("q:3",)).lines)
    assert "Feet Nobody Dug (under way)" in told and "What is left to do: Feet Nobody Dug (Ask Bran)" in told
    choosing = {"quest_id": "q:4", "title": "The Clause", "status": "active", "objective": "Choose who learns of it",
                "steps": [{"id": "s", "summary": "Choose who learns of it", "any_of": [
                    {"all_of": [{"reach": "p:hall"}, {"check": "persuade"}]}]}]}
    waits = {"world_model": {"locations": {"p:hall": {"name": "The Hall"}}}, "quest_state": {"quests": [choosing]}}
    assert "yours to say, at The Hall." in " ".join(status(waits, ("quests",), offers=("q:4",)).lines)
    assert status({"quest_state": {"quests": [{"quest_id": "q:1", "title": "T", "status": "held"}]}}, ("quests",),
                  offers=("q:1",)).lines == ["You have no active quest."]


def test_a_companions_growth_left_to_them_is_the_choice_offered(monkeypatch) -> None:
    """The Hollowmere playtest: "I let Edda choose her own growth" was asked back whose points were meant."""
    from app.apps.rpg.session.turn.corrections import growth
    from app.apps.rpg.session.turn.intent_line import Line

    simulation = {"world_model": {"npcs": {"npc:bran": {"name": "Bran Holt"}}}}
    choices = ["attribute:constitution", "member:npc:bran:hit", "member:npc:bran:let"]

    def read(text: str) -> str:
        found = growth.growth_left_to_them.apply(Line({}, simulation, SCENE, text, choices, [], [], readings=[]))
        return found.reading.slots.choice if found else ""

    assert read("I let Bran choose his own growth") == read("Let Bran decide what to learn") == "member:npc:bran:let"
    assert read("I tell Bran to choose what to grow") == "member:npc:bran:let"  # it was small talk
    assert read("I tell Bran to pick the lock") == read("I ask Bran to decide where we go") == ""
    assert read("I let Mara choose her own growth") == read("Do I let Bran in?") == ""


def test_a_child_with_no_family_is_asked_after_and_told_from_the_ties(monkeypatch) -> None:
    """The Hollowmere playtest: "Is there an orphan child anywhere here who needs a family?" listed the whole crowd."""
    looked = '{"readings": [{"family": "look", "target_id": "scene", "confidence": 0.9, "asks": true}]}'
    for text in ("Is there an orphan child anywhere here who needs a family?", "Are there any orphans in this town?",
                 "Is there a child here I could adopt?"):
        _gateway(monkeypatch, looked)
        read = intent.read_with_model({}, SCENE, text).reading
        assert read is not None and (read.family, read.slots.status) == ("status", ("children",)), text
    _gateway(monkeypatch, looked)
    read = intent.read_with_model({}, SCENE, "Is there a child playing here?").reading
    assert read is None or read.slots.status != ("children",)


def test_setting_out_with_one_who_is_along_is_the_journey() -> None:
    """The Hollowmere playtest: "Ysolde, come with me; we ride to Ribfall Market" was refused: she "already travels with you"."""
    far = SceneEntity("loc:far", "place", ("Ribfall Market",), here=True)  # the next place along
    first = IntentCandidate(family="party", target_id="npc:ysolde", target_kind="person", confidence=0.9)

    def read(text, **with_whom):
        sim = {"player_state": {"party_state": {"companions": [{"npc_id": "npc:ysolde", "name": "Ysolde", **with_whom}]}}}
        return whereabouts.set_out_together.apply(Line({}, sim, SceneView((far,)), text, [], [], [], readings=[first]))

    (went,) = read("Ysolde, come with me; we ride to Ribfall Market")
    assert (went.family, went.target_id, went.target_kind) == ("move", "loc:far", "place")
    assert read("Ysolde, come with me") is None and read("Will you come with me to Ribfall Market?") is None
    assert read("Ysolde, come with me; we ride to Ribfall Market", waiting_at="loc:inn") is None


def test_the_heros_own_child_is_asked_about_and_held() -> None:
    """The Hollowmere playtest: who would mind her was put to the infant, and "I hold our child" asked back whom to look at."""
    child = SceneEntity("npc:tam", "person", ("Tam",), here=True)
    sim = {"family": {"care": {"npc:tam": {"state": "cared"}}}, "world_model": {"npcs": {"npc:tam": {"name": "Tam"}}}}

    def read(correction, text, family):
        first = IntentCandidate(family=family, target_id="npc:tam", target_kind="person", confidence=0.9)
        return correction.apply(Line({}, sim, SceneView((child,)), text, [], [], [], readings=[first]))

    asked = read(people.who_minds_a_child, "Who will look after Tam while I am away?", "talk").reading
    assert (asked.family, asked.slots.status, asked.slots.topics) == ("status", ("children",), ("npc:tam",))
    assert read(people.who_minds_a_child, "Has Tam been looked after while I was away?", "talk").reading.slots.status == ("children",)
    assert read(people.who_minds_a_child, "Who minds the stall?", "talk") is None
    held = read(people.tender_with_a_child, "I hold our child, and look at them for a long while", "look").reading
    assert (held.family, held.target_id) == ("talk", "npc:tam")
    assert read(people.tender_with_a_child, "I look at Tam", "look") is None
    picked_up = read(people.tender_with_a_child, "I pick up Tam and spend the morning with her", "party").reading
    assert (picked_up.family, picked_up.target_id) == ("talk", "npc:tam")
    sung = read(people.tender_with_a_child, "I sing an old song to Tam until she sleeps", "attempt").reading
    assert (sung.family, sung.target_id) == ("talk", "npc:tam")
    assert read(people.tender_with_a_child, "I take Tam with me on the road", "party") is None


def test_a_job_taken_on_from_the_one_who_offers_it_is_that_quest(monkeypatch) -> None:
    """The Hollowmere playtest: "I tell Dall I take on his bounty on the Boneworms" was a word to Dall, who knew of none."""
    row = {"quest_id": "q:worms", "title": "Danger on the roads", "status": "available", "offered_by": "npc:garth",
           "objective": "Defeat 3 Boneworm of the Haulage Roads"}
    scene = SceneView((SceneEntity("npc:garth", "person", ("Garth Ludd",), here=True),
                       SceneEntity("q:worms", "quest", ("Danger on the roads",), True),
                       SceneEntity("q:oats", "quest", ("Oats for the Mill",), True)))

    def read(text: str, quests: list, slots: str = "{}") -> str:
        _gateway(monkeypatch, *['{"readings": [{"family": "quest", "target_id": "npc:garth", "confidence": 0.95, "slots": ' + slots + '}]}'] * 2)
        found = intent.read_with_model({"simulation_state": {"quest_state": {"quests": quests}}}, scene, text).reading
        return f"{found.family} {found.target_id} {found.slots.quest_action}".strip() if found else ""

    oats = {"quest_id": "q:oats", "title": "Oats for the Mill", "status": "available", "giver_id": "npc:garth"}
    assert read("I take on his bounty on the Boneworms", [row]) == "quest q:worms"
    assert read("I take on his bounty on the Boneworms", [oats, row]) == "quest q:worms"
    assert read("I turn his bounty down", [row], '{"quest_action": "decline"}') == "quest q:worms decline"
    assert not read("I take the job", [oats, row]).startswith("quest q:")  # it could be either
    assert not read("I take on his bounty", [{**row, "status": "active"}]).startswith("quest q:")


def test_a_kindness_to_the_heros_own_horse_simply_happens(monkeypatch) -> None:
    """The Hollowmere playtest: "I give the riding horse a pat" was named an act of the animal rules, which offered none,
    and was asked back."""
    row = '{"readings": [{"family": "animal", "target_id": "carry:riding_horse:1", "confidence": 0.85, "slots": {}}]}'
    horse = SceneEntity("carry:riding_horse:1", "ride", ("riding horse",), True)

    def read(*entities: SceneEntity) -> str:
        _gateway(monkeypatch, row, row)
        found = intent.read_with_model({"simulation_state": {}}, SceneView((horse, *entities)), "I give the riding horse a pat").reading
        return found.family if found else ""

    assert read() == "attempt"
    assert read(SceneEntity("animal:handle", "animal", ("wild pony",), True)) != "attempt"


def test_help_in_others_fight_goes_to_the_side_the_words_name(monkeypatch) -> None:
    """The Hollowmere playtest: "We rush in on the side of the two Cutters" was aimed at the Cutters' faction, which is
    nobody here, and was told "There is no such matter in your way now" with the fight before the hero's eyes."""
    from app.apps.rpg.session.turn.corrections import rows

    sides = [{"name": "Eye-Socket Cutters", "strangers": ["npc:vesna", "npc:aldo"]},
             {"name": "Crag-Hounds", "count": 2, "strangers": []}]
    monkeypatch.setattr(rows, "encounter_of", lambda _simulation: {"sides": sides})
    monkeypatch.setattr(rows, "strangers_here", lambda _simulation: ["npc:vesna", "npc:aldo", "npc:guard"])
    row = {"family": "wayside", "target_id": "faction:cutters", "confidence": 0.9, "slots": {"wayside": "help"}}

    def aimed(text: str, target: str = "faction:cutters") -> str | None:
        found = rows.joins_a_side.apply(Line({}, {}, SCENE, text, [], [], [{**row, "target_id": target}]))
        return found[0]["target_id"] if found else None

    assert aimed("We rush in on the side of the two Cutters against the hounds") == "npc:vesna"
    assert aimed("We help them") == ""  # the fight's own rule knows whom, or asks
    assert aimed("We help Bran", "npc:bran") is None
    sides[1] = {"name": "Road Guards", "strangers": ["npc:guard"]}
    assert aimed("I help the guards against the cutters") == "npc:guard"


def test_a_seller_of_food_with_no_wares_sells_what_the_provisions_stall_does() -> None:
    # The Hollowmere playtest: a bread-seller the story made stood at her stall "selling bread" and had none to sell.
    from app.apps.rpg.rules.economy.staples import with_stalls
    from app.apps.rpg.session.turn.corrections.rows import serves_at_the_stall

    scene = SceneView((SceneEntity("npc:ada", "person", ("Ada Harker", "Ada"), here=True),
                       SceneEntity("npc:sim", "person", ("Sim Harker",), here=True),
                       SceneEntity("npc:bran", "person", ("Bran",), here=True)))
    people = {"npc:ada": {"name": "Ada Harker", "role": "bread-seller, a mother"}, "npc:bran": {"name": "Bran", "role": "guard"}}
    world = {"npcs": people, "locations": {"square": {"name": "Square", "land": {"settlement": "square"}}},
             "providers": {}, "offers": {}}

    def read(text: str, model=None) -> str:
        simulation = {"world_model": model or with_stalls(world), "player_state": {"location_id": "square"}}
        found = serves_at_the_stall.apply(Line({}, simulation, scene, text, [], [], [], readings=[]))
        assert found is None or (found.reading.family, found.reading.target_id) == ("buy", None)
        return found.reading.second_target_id if found else ""

    for text in ("I buy ten loaves of bread from Ada Harker.", "I look over what Ada sells.", "Ada, what do you have for sale?"):
        assert read(text) == "stall:square", text
    assert not read("I ask Ada how her son is.") and not read("I buy bread from Bran.") and not read("I buy bread.")
    own = {**with_stalls(world), "offers": {**with_stalls(world)["offers"], "npc:ada": [{"offer_id": "npc:ada:bun", "label": "Bun"}]}}
    assert not read("I buy a loaf from Ada.", own) and not read("I buy a loaf from Ada.", world)


def test_more_of_what_the_hero_carries_is_bought_and_not_taken_for_what_is_carried(monkeypatch) -> None:
    # The Hollowmere playtest: aimed at the rations in the pack, "I buy ten coarse rations" told another trader's wares.
    scene = SceneView((*SCENE.entities, SceneEntity("item:ration~1", "item", ("Coarse ration",), here=True),
                       SceneEntity("stall:square:ration", "offer", ("Coarse ration",), here=True)))
    _gateway(monkeypatch, '{"readings": [{"family": "buy", "target_id": "item:ration~1", "second_target_id": "npc:bran", '
                          '"confidence": 0.9}]}')
    read = intent.read_with_model({}, scene, "I buy ten coarse rations from the provisions stall.").reading
    assert read is not None and (read.family, read.target_id, read.second_target_id, read.slots.quantity) == (
        "buy", "stall:square:ration", None, 10)


def test_coin_offered_to_the_watch_to_look_away_is_a_bribe_and_does_not_pay_the_fine(monkeypatch) -> None:
    # The Hollowmere playtest: "I offer Dall four silver to look the other way" paid the whole fine of six.
    given = '{"readings": [{"family": "lend", "target_id": "npc:bran", "confidence": 0.9, "slots": {"finance": "give", "money": "4 silver"}}]}'
    held = {"simulation_state": {"combat_state": {"active": True, "toll": 62, "law": "faction:watch"}}}
    for line in ("I offer Bran four silver to look the other way.", "I bribe Bran with 4 silver.",
                 "I slip Bran four silver, for his own pocket."):
        _gateway(monkeypatch, *[given] * 4)
        read = intent.read_with_model(held, SCENE, line).reading
        assert read is not None and (read.family, read.target_id) == ("law", "law:bribe"), line
    for document, line in ((held, "I give Bran the six silver."), ({}, "I offer Bran four silver to look the other way.")):
        _gateway(monkeypatch, *[given] * 4)
        read = intent.read_with_model(document, SCENE, line).reading
        assert read is None or read.family != "law", line


@pytest.mark.parametrize(("line", "target", "focus", "heard"), [
    ("I ask her what she pays for it", "npc:bran", "npc:bran", True),
    ("I quietly tell him the price is too low", "npc:bran", "npc:bran", True),
    ("I ask her what she pays for it", "npc:bran", "", False),  # nobody is talked with yet: who "her" is stays open
    ("I look at what she pays for it", "npc:bran", "npc:bran", False),  # not said to anyone
])
def test_what_is_said_to_her_is_said_to_whom_the_hero_talks_with(monkeypatch, line, target, focus, heard) -> None:
    """The model knew who was meant and doubted only what was asked: it was asked back all the same."""
    _gateway(monkeypatch, f'{{"readings": [{{"family": "talk", "target_id": "{target}", "confidence": 0.45, "asks": true}}]}}')
    read = intent.read_with_model({}, SceneView(SCENE.entities, focus_id=focus), line)
    assert ("unsure_of_what_is_said" in read.corrections) is heard
    if heard:
        assert read.reading is not None and (read.reading.family, read.reading.target_id) == ("talk", target)

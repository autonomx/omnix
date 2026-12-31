"""The intent call reads every typed line (evolution roadmap EV-9; session/turn/intent.py): its readings and their
slots are checked against the scene, the best is planned, two close ones are asked between, an unclear line gets the
model's question, and one with none left is asked about."""
from __future__ import annotations

import json
from dataclasses import replace

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent import decide, fed_first, valid_readings
from app.apps.rpg.session.turn.run import command_for

SCENE = SceneView((SceneEntity("npc:bran", "person", ("Bran",), here=True),
                   SceneEntity("loc:mill", "place", ("Old Mill",), here=True),
                   SceneEntity("item:rope", "item", ("Rope",))))


def test_a_reading_is_kept_only_when_the_planner_can_carry_it_out() -> None:
    rows = [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9},
            {"family": "talk", "target_id": "npc:ghost", "confidence": 0.95},  # no one by that id is here
            {"family": "move", "target_id": "npc:bran", "confidence": 0.8, "slots": {"by": "walk"}},  # gone up to: spoken to
            {"family": "fly", "confidence": 1.0},  # no family the pipeline runs
            {"family": "check", "check": "persuade", "target_id": "npc:bran", "confidence": 0.7},
            {"family": "check", "check": "teleport", "confidence": 0.9}]  # no such check
    kept = valid_readings(rows, SCENE)
    assert [(reading.family, reading.target_id, reading.reason) for reading in kept] == [
        ("talk", "npc:bran", "model_reading"), ("talk", "npc:bran", "model_reading"),
        ("check", "npc:bran", "check:persuade")]
    box = SceneView((SceneEntity("spot:box", "spot", ("control box",), here=True),))
    [searched] = valid_readings([{"family": "explore", "target_id": "spot:box", "confidence": 0.9}], box)
    assert (searched.family, searched.target_id, searched.reason) == ("check", "spot:box", "check:search")
    [named] = valid_readings([{"family": "search", "target_id": "spot:box", "check": "search", "confidence": 0.9}], box)
    assert (named.family, named.target_id, named.reason) == ("check", "spot:box", "check:search")
    away = SceneView((SceneEntity("npc:bran", "person", ("Bran",)),))
    assert not valid_readings([rows[2]], away)  # a person who isn't here is no place to go


def test_the_best_is_planned_two_close_ones_are_asked_between_and_none_is_none() -> None:
    talk = IntentCandidate(family="talk", target_id="npc:bran", target_kind="person", confidence=0.9)
    go = IntentCandidate(family="move", target_id="loc:mill", target_kind="place", confidence=0.85)
    assert decide([talk, go]).between == (talk, go)  # within 0.15
    far = IntentCandidate(family="move", target_id="loc:mill", target_kind="place", confidence=0.5)
    assert decide([talk, far]).reading == talk
    assert decide([IntentCandidate(family="talk", target_id="npc:bran", confidence=0.3)]).reading is None
    assert decide([]).reading is None and decide([]).between is None
    # "I rent a bed from Ysolde and sleep until seven": the bed first, not a question between the two.
    bed, sleep = (IntentCandidate(family="buy", target_id="bed", target_kind="offer", confidence=0.85),
                  IntentCandidate(family="rest", confidence=0.9))
    assert decide([sleep, bed]).reading == bed
    assert [command_for(reading, SCENE) for reading in (talk, go)] == ["Talk to Bran", "go to Old Mill"]
    gift = IntentCandidate(family="give", target_id="item:rope", target_kind="item", confidence=0.8)
    assert command_for(gift, SCENE) == "I give the Rope"
    strike = IntentCandidate(family="attack", confidence=0.4, reason="model_reading")
    reload = replace(strike, slots=ReadingSlots(fight_move="reload"))
    assert [command_for(row, SCENE) for row in (strike, reload)] == ["I attack", "I reload"]  # "Do you mean 'I attack '"


def test_one_thing_put_away_for_another_is_one_act_and_a_way_to_fight_is_an_attack() -> None:
    up = IntentCandidate(family="equip", target_id="item:pistol", target_kind="item", confidence=0.85)
    away = IntentCandidate(family="unequip", target_id="item:bow", target_kind="item", confidence=0.9)
    assert decide([away, up]).reading == up and decide([up, away]).reading == up
    wolf = SceneView((SceneEntity("creature:wolf", "creature", ("Wolf",), here=True),))
    [kept] = valid_readings([{"family": "fight_move", "target_id": "creature:wolf", "confidence": 0.9,
                              "slots": {"fight_move": "step_clear"}}], wolf)
    assert (kept.family, kept.slots.fight_move) == ("attack", "step_clear")


def test_a_gift_held_out_with_an_invitation_is_given() -> None:
    gift = IntentCandidate(family="give", target_id="item:chit", second_target_id="npc:bran", confidence=0.7)
    along = IntentCandidate(family="party", target_id="npc:bran", confidence=0.65)
    assert decide([along, gift]).reading == gift and decide([gift, along]).reading == gift
    assert decide([gift, replace(along, target_id="npc:wil")]).reading is None  # another is asked along: which of the two


def test_a_reading_named_by_its_slot_and_a_name_given_alone_are_whole() -> None:
    [kept] = valid_readings([{"family": "kin", "target_id": "npc:bran", "confidence": 0.9,
                              "slots": {"kin_name": "Marrow Okoro"}}], SCENE)
    assert (kept.family, kept.slots.kin, kept.slots.kin_name) == ("party", "name", "Marrow Okoro")


def test_a_reading_named_by_what_its_slot_says_is_whole() -> None:
    """"I rent a room for the week" came back as the family ``rent_room``, and was told it made no sense."""
    inn = SceneView((SceneEntity("loc:inn", "place", ("The Inn",), here=True),), place_id="loc:inn")
    [kept] = valid_readings([{"family": "rent_room", "target_id": "loc:inn", "confidence": 0.9, "slots": {"quantity": 1}}], inn)
    assert (kept.family, kept.slots.holding, kept.target_id) == ("own", "rent_room", None)
    # A word that may be any talk at all is no courting, and no reading.
    assert valid_readings([{"family": "ask", "target_id": "npc:bran", "confidence": 0.9}], SCENE) == []


def _gateway(monkeypatch, *replies: str) -> list[str]:
    """A model that gives ``replies`` in turn; the prompts it was sent."""
    from app.apps.rpg.foundation import llm_app_gateway

    queue, prompts = list(replies), []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(str(prompt))
            return queue.pop(0)

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    return prompts


def test_a_line_that_asks_or_supposes_is_never_done(monkeypatch) -> None:
    """EV-9: the model says the line asks or supposes ("what would happen if I struck Bran down?"; "should I fight
    Bran?"); then only an answer, the hero's standing or a look at what is here is planned. A request is done."""
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch,
             '{"readings": [{"family": "attack", "target_id": "npc:bran", "confidence": 0.95, "asks": true},'
             ' {"family": "talk", "target_id": "npc:bran", "confidence": 0.6, "asks": true}]}',
             '{"readings": [{"family": "attack", "target_id": "npc:bran", "confidence": 0.95}]}')
    asked = intent.read_with_model({}, SCENE, "and what would happen if I struck Bran down right now?")
    assert asked.reading is not None and asked.reading.family == "talk"
    requested = intent.read_with_model({}, SCENE, "Bran, can you fight me?")
    assert requested.reading is not None and requested.reading.family == "attack"
    _gateway(monkeypatch, '{"readings": [{"family": "grow", "confidence": 0.7, "asks": true}]}')
    growth = intent.read_with_model({}, SCENE, "What skills and abilities could I learn now?")
    assert growth.reading is not None and growth.reading.family == "status"  # not a question to whoever stands by
    assert growth.reading.slots.status == ("skills", "progress")
    _gateway(monkeypatch, '{"readings": [{"family": "status", "confidence": 0.7, "slots": {"status": "standing"}},'
                          ' {"family": "status", "confidence": 0.5, "slots": {"status": "inventory"}}]}')
    both = intent.read_with_model({}, SCENE, "What do I owe and what do I own?")
    assert both.reading is not None and both.reading.slots.status == ("standing", "inventory")  # both told, not the surer


def test_asking_to_be_let_in_or_about_a_plan_is_done_by_asking_and_not_by_wondering(monkeypatch) -> None:
    """The undertaking set (2026-12-23): "can I get in on it?" was read rightly, said to ask, and dropped for asking.
    The other moves that ask are only supposed ("what would happen if I told the captain?")."""
    from app.apps.rpg.session.turn import intent

    ask_in, about, tell = "um|ask_in|undertaking:1|npc:bran", "um|ask_about|undertaking:1|npc:bran", "um|inform|undertaking:1|npc:bran"
    scene = SceneView((*SCENE.entities, *(SceneEntity(one, "undertaking", ("a choice",), here=True) for one in (ask_in, about, tell))))

    def read(target: str, line: str, wonders: bool = False):
        _gateway(monkeypatch, json.dumps({"readings": [{"family": "undertaking", "target_id": target, "confidence": 0.9,
                                                        "asks": True, "wonders": wonders}]}))
        return intent.read_with_model({}, scene, line).reading

    for target, line in ((ask_in, "Can I get in on it, Bran?"), (about, "What are you two up to, Bran?"),
                         (about, "I wonder what you're up to, Bran."), (about, "What should I bring, Bran?")):
        reading = read(target, line)
        assert (reading.family, reading.target_id) == ("undertaking", target), line
    for target, line in ((ask_in, "What would happen if I asked Bran to let me in?"), (about, "Should I ask Bran about it?"),
                         (tell, "What if I told Bran about them?"), (tell, "Can I tell Bran?")):
        reading = read(target, line, wonders=target != tell)
        assert reading is None or reading.family != "undertaking", line


def test_wondering_is_read_by_the_model_and_two_close_askings_are_asked_between(monkeypatch) -> None:
    """The last review of life stories (2026-12-23): a list of wordings had missed most ways to wonder about asking
    ("is it wise to ask Bran?"), stopped requests ("do you mind if I ask...?"), and dropped every reading but one."""
    from app.apps.rpg.session.turn import intent

    bran, orik, let_in = "um|ask_about|undertaking:1|npc:bran", "um|ask_about|undertaking:1|npc:orik", "um|ask_in|undertaking:1|npc:bran"
    scene = SceneView((*SCENE.entities, *(SceneEntity(one, "undertaking", ("a choice",), here=True) for one in (bran, orik, let_in))))

    def read(line: str, *rows: tuple):
        _gateway(monkeypatch, json.dumps({"readings": [
            {"family": family, "target_id": target, "confidence": sure, **more} for family, target, sure, more in rows]}))
        return intent.read_with_model({}, scene, line)

    for asks in (True, False):  # whatever ``asks`` says of it
        weighed = read("Is it wise to ask Bran about it?", ("undertaking", bran, 0.9, {"asks": asks, "wonders": True}),
                       ("undertaking", let_in, 0.5, {"asks": asks}))
        assert weighed.between is None and (weighed.reading is None or weighed.reading.family != "undertaking")
    asked = read("Bran, do you mind if I ask what you two are up to?", ("undertaking", bran, 0.9, {"asks": True}),
                 ("talk", "npc:bran", 0.8, {"asks": True}))  # the same asking, less exactly read
    assert (asked.reading.family, asked.reading.target_id) == ("undertaking", bran)
    close = read("I ask them what they're up to", ("undertaking", bran, 0.6, {}), ("undertaking", orik, 0.6, {}))
    assert [reading.target_id for reading in close.between] == [bran, orik]
    # Said of anything but a plan, it changes nothing: "would some rope be worth it?" was no longer put to the seller.
    other = read("Bran, is it worth asking?", ("talk", "npc:bran", 0.9, {"wonders": True}))
    assert (other.reading.family, other.reading.asks, other.reading.wonders) == ("talk", False, False)


def test_the_model_is_told_of_wondering_only_where_someone_has_a_plan(monkeypatch) -> None:
    """Said in every scene, it turned questions about other things away from the person they were put to
    ("what would the mechanic think if I left?", 3 of 10 against 10 of 10; 2026-12-23)."""
    from app.apps.rpg.session.turn import intent

    planned = SceneView((*SCENE.entities, SceneEntity("um|ask_in|undertaking:1|npc:bran", "undertaking", ("a choice",), here=True)))
    for scene, told in ((SCENE, False), (planned, True)):
        prompts = _gateway(monkeypatch, json.dumps({"readings": []}))
        intent.read_with_model({}, scene, "What would Bran think if I left?")
        assert ("\"wonders\": false" in prompts[-1], "wonders is only for" in prompts[-1]) == (told, told)


def test_a_reading_the_intent_call_chose_is_planned_at_the_models_own_confidence() -> None:
    """The route's intent eval: "examine my knife" read by the model as looking at the Iron Dagger (0.6) was dropped
    by the grammar's bar (0.8) and played as a free action. EV-9: there is no grammar's bar; every reading planned
    is one the intent call decided, or a card's."""
    from app.apps.rpg.session.turn.planning import plan_action

    reading = IntentCandidate(family="look", target_id="iron_dagger", target_kind="item", confidence=0.6, reason="model")
    planned = plan_action(reading)
    assert planned is not None and (planned.mechanic, planned.target_id) == ("look", "iron_dagger")


def test_a_question_about_a_place_elsewhere_is_no_look_at_it(monkeypatch) -> None:
    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("npc:bran", "person", ("Bran",), here=True),
                       SceneEntity("loc:pass", "place", ("the pass",), here=False)))
    _gateway(monkeypatch, '{"readings": [{"family": "look", "target_id": "loc:pass", "confidence": 0.9, "asks": true}]}')
    read = intent.read_with_model({}, scene, "what is the pass like?").reading  # asked, not looked at: Bran is asked
    assert read is not None and (read.family, read.target_id, read.slots.topics) == ("talk", "npc:bran", ("loc:pass",))


def test_a_question_none_of_whose_readings_may_be_done_is_put_to_someone_here(monkeypatch) -> None:
    """The route's intent eval (M2 after EV-9): "what if I punched Liora?" and "who is the Archon?" were read as asked
    deeds and talk with someone away, each under the trusted bar, and played as free actions. They are questions: the
    one named who is here answers, else the one being talked with. Put to nobody, what the hero knows of them is told
    (after-hollowmere-plan.md, 1b), whether one person stands here or several."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("npc:bran", "person", ("Bran",), here=True),
                       SceneEntity("npc:archon", "person", ("the Archon",), here=False)))
    _gateway(monkeypatch,
             '{"readings": [{"family": "talk", "target_id": "npc:archon", "confidence": 0.4, "asks": true},'
             ' {"family": "check", "check": "recall_lore", "target_id": "npc:archon", "confidence": 0.35, "asks": true}]}')
    asked = "who is the Archon?"
    read = intent.read_with_model({}, scene, asked).reading
    assert read is not None and (read.family, read.slots.status, read.slots.topics) == ("status", ("known",), ("npc:archon",))
    talking = SceneView(scene.entities, focus_id="npc:bran")
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:bran", "topics": ["npc:archon"], "confidence": 0.8}]}')
    read = intent.read_with_model({}, talking, asked).reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:bran")
    crowd = SceneView((*scene.entities, SceneEntity("npc:mira", "person", ("Mira",), here=True)))
    _gateway(monkeypatch, '{"readings": [{"family": "attack", "target_id": "npc:mira", "confidence": 0.9, "asks": true}]}',
             '{"readings": [{"family": "talk", "target_id": "npc:archon", "confidence": 0.9, "asks": true}]}')
    named = intent.read_with_model({}, crowd, "what if I punched Mira?").reading
    assert named is not None and (named.family, named.target_id) == ("talk", "npc:mira")
    read = intent.read_with_model({}, crowd, asked).reading
    assert read is not None and (read.family, read.slots.topics) == ("status", ("npc:archon",))  # whom to ask is not guessed
    talking = SceneView(crowd.entities, focus_id="npc:mira")
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:archon", "confidence": 0.9, "asks": true}]}')
    assert intent.read_with_model({}, talking, "who is the Archon?").reading.target_id == "npc:mira"


def test_a_reading_of_a_family_aimed_at_nothing_keeps_its_family_without_its_target() -> None:
    quest = SceneView((*SCENE.entities, SceneEntity("quest:mill", "quest", ("The Mill",))))
    kept = valid_readings([{"family": "status", "target_id": "quest:mill", "confidence": 0.7,
                            "slots": {"status": ["quests"]}}], quest)
    assert [(reading.family, reading.target_id, reading.slots.status) for reading in kept] == [
        ("status", None, ("quests",))]


def test_an_unclear_line_is_asked_about_with_the_models_question(monkeypatch) -> None:
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch, '{"readings": [], "question": "Who are you speaking to?"}',
             '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9}], "question": "Who?"}')
    assert intent.read_with_model({}, SCENE, "tell them").question == "Who are you speaking to?"
    read = intent.read_with_model({}, SCENE, "tell Bran")
    assert read.reading is not None and not read.question  # a reading wins over a question


def test_each_slot_is_kept_only_when_the_scene_and_the_rules_can_take_it() -> None:
    """EV-9: an order the companion rules do not know, a topic the person may not be asked of, a step that is not
    theirs, a quantity past its bounds and a status topic the rules do not tell are dropped, never guessed."""
    scene = SceneView((SceneEntity("npc:bran", "person", ("Bran",), here=True,
                                   topics=(("fact:road", "the road"), ("work", "work")),
                                   steps=(("quest:rumor|ask|0", "Ask Bran"),)),
                       SceneEntity("loc:mill", "place", ("Old Mill",), here=True),
                       SceneEntity("item:rope", "item", ("Rope",), here=True)))
    [talk] = valid_readings([{"family": "talk", "target_id": "npc:bran", "confidence": 0.9, "slots": {
        "topics": ["fact:road", "fact:secret", "loc:mill"], "step": "quest:other|x|0", "status": ["health", "mood"]}}],
        scene)
    assert talk.slots.topics == ("fact:road", "loc:mill") and talk.slots.step == "" and talk.slots.status == ("health",)
    [plain] = valid_readings([{"family": "status", "confidence": 0.6, "slots": {"status": "skills"}}], scene)
    assert plain.slots.status == ("skills",)  # one value written plain, as "what could I learn now?" was read
    [step] = valid_readings([{"family": "talk", "target_id": "npc:bran", "confidence": 0.9,
                              "slots": {"step": "quest:rumor|ask|0"}}], scene)
    assert step.slots.step == "quest:rumor|ask|0"
    [order] = valid_readings([{"family": "order", "target_id": "npc:bran", "confidence": 0.9,
                               "slots": {"order": "dance", "quantity": 500}}], scene)
    assert order.slots.order == "" and order.slots.quantity is None
    [gift] = valid_readings([{"family": "give", "target_id": "item:rope", "second_target_id": "npc:bran",
                              "confidence": 0.9, "slots": {"quantity": 2}}], scene)
    assert (gift.second_target_id, gift.slots.quantity) == ("npc:bran", 2)
    fighting = SceneView((*scene.entities, SceneEntity("creature:archer", "creature", ("Archer",), here=True)))
    [aimed] = valid_readings([{"family": "order", "target_id": "npc:bran", "second_target_id": "creature:archer",
                               "confidence": 0.9}], fighting)  # "Bran, shoot the archer" (party.md, 3)
    assert aimed.second_target_id == "creature:archer"
    [handed] = valid_readings([{"family": "give", "target_id": "item:rope", "second_target_id": "creature:archer",
                                "confidence": 0.9}], fighting)
    assert handed.second_target_id is None  # a thing is given to a person, never a foe
    works = SceneView((*scene.entities, SceneEntity("build:give:work:mill:1", "build", ("give to the mill",), here=True)))
    [given] = valid_readings([{"family": "build", "target_id": "build:give:work:mill:1", "confidence": 0.9,
                               "second_target_id": "item:rope", "slots": {"quantity": 3, "unpaid": True}}], works)
    assert (given.second_target_id, given.slots.quantity, given.slots.unpaid) == ("item:rope", 3, True)
    [around] = valid_readings([{"family": "wayside", "confidence": 0.9, "slots": {"wayside": "go_around"}}], scene)
    assert around.slots.wayside == "go_around"  # around what a scout spotted ahead (party.md, 3)
    [choice] = valid_readings([{"family": "grow", "confidence": 0.9, "slots": {"choice": "attribute:luck"}}], scene,
                              choices=["attribute:strength"])
    assert choice.slots.choice == ""


def test_with_no_model_only_the_cards_run(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.session.turn import intent

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: None)
    assert intent.read_with_model({}, SCENE, "go to the mill").unavailable


def test_a_line_asks_when_its_best_reading_does() -> None:
    """Review: a lower reading that did not say it asks was still done."""
    import pytest

    from app.apps.rpg.session.turn import intent

    monkeypatch = pytest.MonkeyPatch()
    try:
        _gateway(monkeypatch, '{"readings": [{"family": "attack", "target_id": "npc:bran", "confidence": 0.7, "asks": true},'
                              ' {"family": "attack", "target_id": "npc:bran", "confidence": 0.55}]}')
        read = intent.read_with_model({}, SCENE, "what if I hit Bran?").reading
        assert read is not None and read.family == "talk"  # put to Bran, not done
    finally:
        monkeypatch.undo()


def test_a_thing_in_the_scene_is_a_topic_a_person_may_be_asked_about() -> None:
    """The M2 dev split (2026-10-31): "could I sell my bread somewhere?" and "what is the oathblade?" lost what they
    asked about, since only places, groups and people could be topics."""
    kept = valid_readings([{"family": "talk", "target_id": "npc:bran", "confidence": 0.8, "asks": True,
                            "slots": {"topics": ["item:rope", "item:nothing"]}}], SCENE)
    assert kept[0].slots.topics == ("item:rope",)
    # "Would you vouch for me with the fixer?": the fixer's join choice, dropped, left the asked to promise it freely.
    asked = replace(SCENE, entities=(*SCENE.entities, SceneEntity("broker:join:b", "broker", ("Join b",), here=True)))
    kept = valid_readings([{"family": "talk", "target_id": "npc:bran", "confidence": 0.8, "asks": True,
                            "slots": {"topics": ["broker:join:b", "broker:take:b|1"]}}], asked)
    assert kept[0].slots.topics == ("broker:join:b",)


def test_a_free_action_is_told_as_an_attempt_with_what_is_here() -> None:
    """The 2026-12-06 playtest: "I sit and eat the broth you slid over" (broth no one had) was told as a meal eaten,
    from "You do so", and "nothing comes of it that the world keeps" came back as "the world keeps no record"."""
    from app.apps.rpg.session.turn.unplayed import FREE_ACTION_TOLD, free_action

    resolution = free_action({"simulation_state": {}, "runtime_state": {}, "state": {}})
    assert resolution.lines == [f"You try it, {FREE_ACTION_TOLD}"]
    # What was tried is named, so a telling of it is held to something: "I use my medtech on Ines's wound" was refused.
    tried = free_action({"simulation_state": {}, "runtime_state": {}, "state": {}}, "I tend  Ines's wound.").lines
    assert tried == [f'You try it ("I tend Ines\'s wound."), {FREE_ACTION_TOLD}']
    assert "You do so" not in FREE_ACTION_TOLD and "world keeps" not in FREE_ACTION_TOLD
    assert "neither here nor in your pack" in FREE_ACTION_TOLD


def test_the_reader_is_told_a_line_to_the_one_talked_with_about_what_is_not_here_is_talk() -> None:
    from app.apps.rpg.session.turn.intent import _PROMPT

    assert "can I have that broth you offered?" in _PROMPT.text and "never supposes that" in _PROMPT.text


def test_a_home_of_the_heros_own_is_the_one_party_reading_aimed_at_no_one() -> None:
    """Review 2026-12-17 (family.md, 7): a hero with no partner makes their own house or room their home."""
    from app.apps.rpg.session.turn.planning import plan_action

    [home] = valid_readings([{"family": "party", "confidence": 0.9, "slots": {"kin": "home"}}], SCENE)
    planned = plan_action(home)
    assert planned is not None and (planned.mechanic, planned.target_id, planned.reason) == ("kin", "", "home")
    assert valid_readings([{"family": "party", "confidence": 0.9}], SCENE) == []  # any other, still aimed at someone
    assert valid_readings([{"family": "party", "confidence": 0.9, "slots": {"kin": "wed"}}], SCENE) == []


def test_the_reader_is_told_what_the_hero_holds_that_the_scene_may_not_list(monkeypatch) -> None:
    """Owed intent gates (2026-12-17; prompt v29): the passage held on a line, the rides and where each stands, and
    close kin reach the call as HERO, so "I rejoin the coach" and "keep our home" name something; wider kin don't."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.rules import lines, passage, rides
    from app.apps.rpg.foundation.state import kin
    from app.apps.rpg.session.turn import intent, intent_scene

    prompts: list[str] = []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(prompt)
            return '{"readings": []}'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(passage, "trip_of", lambda _sim: {"line_id": "coach", "to": "loc:haven", "status": "interrupted"})
    monkeypatch.setattr(lines, "line_of", lambda _sim, line_id: {"id": line_id, "name": "The Haven coach"})
    monkeypatch.setattr(rides, "ride_rows", lambda _sim: [{"name": "Ox cart", "place": "parked", "place_id": "loc:mill",
                                                          "broken": True}])
    monkeypatch.setattr(kin, "kin_of", lambda _sim, _who: {"npc:mira": {"word": "wife", "close": True},
                                                          "npc:oswin": {"word": "cousin", "close": False}})
    document = {"simulation_state": {"world_model": {"locations": {"loc:haven": {"name": "Frost Haven"},
                                                                    "loc:mill": {"name": "Old Mill"}}}}}
    intent.read_with_model(document, SCENE, "I rejoin the coach")
    held = intent._hero_rows(document["simulation_state"])
    assert held == {"passage": {"line": "The Haven coach", "to": "Frost Haven", "stopped": True},
                    "rides": [{"name": "Ox cart", "where": "parked at Old Mill", "broken": True}],
                    "kin": [{"id": "npc:mira", "tie": "wife"}]}
    assert '"HERO"' in prompts[-1] and "The Haven coach" in prompts[-1] and "npc:oswin" not in prompts[-1]
    assert "is never talk" in intent._PROMPT.text  # a proposal of marriage

    monkeypatch.setattr(passage, "trip_of", lambda _sim: {})
    monkeypatch.setattr(rides, "ride_rows", lambda _sim: [])
    monkeypatch.setattr(kin, "kin_of", lambda _sim, _who: {})
    with monkeypatch.context() as housed:  # "We go home and sleep" was asked which home was meant
        housed.setattr(intent_scene.holdings, "home_market", lambda _sim: "loc:mill")
        housed.setattr(intent_scene.market_trade, "market_here", lambda _sim: "loc:mill")
        assert intent._hero_rows(document["simulation_state"]) == {"home": {"in": "Old Mill", "here": True}}
    intent.read_with_model(document, SCENE, "look around")
    assert '"HERO"' not in prompts[-1]  # nothing held: no key


def test_the_passage_held_is_gone_on_with_rejoined_or_given_up_aimed_at_nothing() -> None:
    """Owed intent gate, 2026-12-17: "I rejoin the coach" read as move with trip and no target was dropped here, so
    only the cards could rejoin a held trip; the planner carries it as the line's travel."""
    from app.apps.rpg.session.turn.planning import plan_action

    for act in ("go_on", "rejoin", "give_up"):
        [reading] = valid_readings([{"family": "move", "confidence": 0.9, "slots": {"trip": act}}], SCENE)
        planned = plan_action(reading)
        assert planned is not None and (planned.mechanic, planned.trip_act, planned.means) == ("travel", act, "line")
    assert valid_readings([{"family": "move", "confidence": 0.9}], SCENE) == []  # any other move needs its place


def test_a_working_is_for_what_its_kind_is_and_a_ward_is_opened_by_name() -> None:
    """powers.md, section 10: a seeking names someone who isn't here, a mending a thing that is, an opening a ward."""
    scene = SceneView((SceneEntity("npc:mira", "person", ("Mira",)), SceneEntity("item:cart", "item", ("Cart",), here=True),
                       SceneEntity("ward:gate", "ward", ("the salt line",), here=True),
                       SceneEntity("a:seek", "ability", ("Scry",), working="seek"),
                       SceneEntity("a:mend", "ability", ("Remake",), working="mend"),
                       SceneEntity("a:open", "ability", ("Unseal",))))

    def target(ability: str, second: str) -> str | None:
        [read] = valid_readings([{"family": "ability", "target_id": ability, "second_target_id": second, "confidence": 0.9}], scene)
        return read.second_target_id

    assert target("a:seek", "npc:mira") == "npc:mira" and target("a:mend", "item:cart") == "item:cart"
    assert target("a:open", "ward:gate") == "ward:gate" and target("a:mend", "ward:gate") == "ward:gate"
    assert target("a:open", "npc:mira") is None and target("a:mend", "npc:mira") is None  # they aren't here
    assert target("a:open", "item:cart") is None


def test_a_rich_worlds_offers_never_push_the_heros_abilities_out_of_the_prompt() -> None:
    from app.apps.rpg.session.turn.intent import SCENE_MOST, _scene_rows

    offers = tuple(SceneEntity(f"offer:{n}", "offer", (f"Ware {n}",), here=n == 99) for n in range(100))
    things = tuple(SceneEntity(f"item:{n}", "item", (f"Thing {n}",)) for n in range(20))
    people = tuple(SceneEntity(f"npc:far{n}", "person", (f"Far {n}",)) for n in range(SCENE_MOST - 30))
    scene = SceneView((*SCENE.entities, *things, *offers, *people, SceneEntity("quest:own", "quest", ("Own",), here=True),
                       SceneEntity("a:frost", "ability", ("Frost",), working="ward")))
    rows = _scene_rows(scene)
    assert len(rows) == SCENE_MOST and rows[-1] == {"id": "a:frost", "kind": "ability", "name": "Frost", "working": "ward"}
    assert {"npc:bran", "loc:mill", "item:19", "offer:99", "quest:own"} <= {row["id"] for row in rows}  # what is here stays
    crowd = SceneView((*people, *people, SceneEntity("quest:own", "quest", ("Own",), here=True),
                       SceneEntity("a:frost", "ability", ("Frost",), working="ward")))
    assert [row["id"] for row in _scene_rows(crowd)[-2:]] == ["quest:own", "a:frost"]  # nor its people and places


def test_a_meal_and_a_drink_in_one_line_are_not_a_choice_between_them() -> None:
    """The playtest: "I eat a meal and drink some water" was asked back as "Do you mean 'I buy a plain meal' or 'I look
    for food or water'?"."""
    meal = IntentCandidate(family="buy", target_id="stall:meal", confidence=0.6)
    water = IntentCandidate(family="provision", confidence=0.5)
    talk = IntentCandidate(family="talk", target_id="npc:bran", confidence=0.55)
    assert decide(fed_first([meal, water], "I eat a meal and drink some water.")).reading == meal
    assert decide(fed_first([meal, water], "I see to food.")).between == (meal, water)  # one thing, two ways
    assert decide(fed_first([meal, talk], "I eat a meal and drink with Bran.")).between == (meal, talk)


def test_an_eating_line_is_no_gathering(monkeypatch) -> None:
    """The playtest: "I eat a meal", before a stall opened and with an empty pack, was told what is dug at a mine."""
    from app.apps.rpg.rules import survival
    from app.apps.rpg.session.turn import intent

    read = '{"readings": [{"family": "provision", "confidence": 0.9, "slots": {"provision": "gather"}}]}'
    for line, how in (("I eat a meal.", "eat"), ("I have some breakfast.", "eat"), ("I gather ore.", "gather"),
                      ("I eat what I can gather.", "gather")):
        _gateway(monkeypatch, read)
        assert intent.read_with_model({}, SCENE, line).reading.slots.provision == how, line
    told = survival.provision({"world_model": {}}, "eat", turn_key="1", now=0)
    assert told.refused and told.lines[0] == "You carry nothing to eat."


def test_a_refill_is_no_second_waterskin(monkeypatch) -> None:
    """The playtest: "I buy a waterskin refill" bought another waterskin."""
    from app.apps.rpg.session.turn import intent

    fill = '{"family": "provision", "confidence": 0.3, "slots": {"provision": "fill"}}'
    buy = '{"family": "buy", "target_id": "offer:waterskin", "confidence": 0.8, "slots": {}}'
    scene = SceneView((*SCENE.entities, SceneEntity("offer:waterskin", "offer", ("Waterskin",), here=True)))
    for line, family in (("I buy a waterskin refill.", "provision"), ("I buy a waterskin.", "buy")):
        _gateway(monkeypatch, f'{{"readings": [{buy}, {fill}]}}')
        assert intent.read_with_model({}, scene, line).reading.family == family, line


def test_water_drunk_is_the_waterskin_s_when_one_is_carried(monkeypatch) -> None:
    """The playtest: "I drink some water with Tamsin", thirsty and with a full skin, was told the skin is full."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, SceneEntity("item:waterskin", "item", ("Waterskin",))))
    for line, around, family in (("I drink some water with Bran.", scene, "use_item"),
                                 ("I drink some water with Bran.", SCENE, "provision"),
                                 ("I look for water to drink.", scene, "provision")):
        _gateway(monkeypatch, '{"readings": [{"family": "provision", "confidence": 0.7, "slots": {"provision": "forage_water"}}]}')
        assert intent.read_with_model({}, around, line).reading.family == family, line


def test_a_job_taken_from_its_giver_is_the_job() -> None:
    """The playtest: "I take on the job of carrying the load" named its giver, and the job only by its step."""
    scene = SceneView((*SCENE.entities, SceneEntity("quest:haul:1", "quest", ("A load for Slip Nine",), here=True)))
    row = {"family": "quest", "target_id": "npc:bran", "confidence": 0.95, "slots": {"step": "quest:haul:1|taken|0"}}
    [read] = valid_readings([row], scene)
    assert (read.target_id, read.target_kind, read.slots.step) == ("quest:haul:1", "quest", "")
    assert valid_readings([{**row, "slots": {}}], scene) == []


def test_a_line_that_lists_things_takes_them_all_and_a_choice_is_still_asked() -> None:
    from app.apps.rpg.session.turn.intent_lists import all_at_once

    page, receipt = (IntentCandidate(family="take", target_id=f"item:{name}", target_kind="item", confidence=0.9)
                     for name in ("page", "receipt"))
    chosen = decide(all_at_once([page, receipt], "I take the ledger page and the receipt.", sure=0.7))
    assert chosen.reading.target_id == "item:page" and chosen.reading.slots.also == (("item:receipt", 0),)
    for line in ("I take the paper", "I take the page or the receipt, and go"):
        assert decide(all_at_once([page, receipt], line, sure=0.7)).between == (page, receipt)

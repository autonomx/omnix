"""Lines players typed that the intent call read wrong (docs/rpg/playtest-vesper-9-2026-12-22.md): what the game now makes
of each, with the model's answer written out."""
from __future__ import annotations

from dataclasses import replace

from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent import valid_readings
from app.apps.rpg.session.turn.naming import called, given_to_away, put_to_away, put_to_here
from app.apps.rpg.session.turn.run import command_for
from tests.unit.rpg.test_turn_intent import SCENE, _gateway


def test_a_search_aimed_at_the_place_the_hero_stands_in_is_a_search() -> None:
    """"I search the place." was read as explore aimed at that place, dropped, and played as a free action."""
    scene = SceneView((SceneEntity("loc:street", "place", ("Lantern Street",)),
                       SceneEntity("loc:mill", "place", ("Old Mill",), here=True)), place_id="loc:street")
    [kept] = valid_readings([{"family": "explore", "target_id": "loc:street", "confidence": 0.8}], scene)
    assert (kept.family, kept.target_id) == ("explore", None)
    assert valid_readings([{"family": "explore", "target_id": "loc:mill", "confidence": 0.8}], scene) == []


def test_asking_what_a_carried_thing_is_worth_is_put_to_the_buyer_and_sells_nothing(monkeypatch) -> None:
    """The playtest: "What's that old gaff of mine worth to you, Oren?" was answered with the seller's own wares."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, SceneEntity("item:gaff", "item", ("Gaff",), here=True)))
    _gateway(monkeypatch, '{"readings": [{"family": "sell", "target_id": "item:gaff", "second_target_id": "npc:bran", '
                          '"confidence": 0.7, "asks": true}, {"family": "talk", "target_id": "npc:bran", '
                          '"confidence": 0.5, "asks": true, "slots": {"topics": ["wares"]}}]}')
    read = intent.read_with_model({}, scene, "Bran, what's my gaff worth to you?").reading
    assert read is not None and (read.family, read.target_id, read.slots.topics) == ("talk", "npc:bran", ("worth:item:gaff",))


def test_raising_an_attribute_read_unsure_as_an_ability_of_no_name_is_growth(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I raise my constitution", with a point to spend, was ten minutes of nothing."""
    from app.apps.rpg.session.turn import intent

    monkeypatch.setattr(intent, "_level_choices", lambda *_args: ["attribute:constitution", "attribute:dexterity"])
    unsure = '{"readings": [{"family": "ability", "target_id": "", "confidence": 0.3, "slots": {}}]}'
    _gateway(monkeypatch, unsure, unsure)
    read = intent.read_with_model({}, SCENE, "I raise my constitution").reading
    assert read is not None and (read.family, read.slots.choice) == ("grow", "attribute:constitution")
    other = intent.read_with_model({}, SCENE, "I use my constitution").reading
    assert other is None or other.family != "grow"


def test_a_question_surely_put_to_someone_elsewhere_and_a_meal_with_kin_are_no_nothing(monkeypatch) -> None:
    """The Vesper-9 playthrough: "Mother, I'm starving. Is there anything to eat?", with her across the city, came to
    nothing; "I eat with my mother at home" was told the hero has no home to make."""
    from app.apps.rpg.foundation.state import kin
    from app.apps.rpg.session.turn import intent

    monkeypatch.setattr(kin, "kin_of", lambda *_args, **_kwargs: {"npc:mother": {"word": "parent", "close": True}})
    away = SceneView((*(replace(row, here=False) if row.kind == "person" else row for row in SCENE.entities),
                      SceneEntity("npc:mother", "person", ("Tamsin Calder",))))
    _gateway(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:mother", "confidence": 0.9, "asks": true}]}',
             *['{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9, "asks": true, '
               '"slots": {"topics": ["npc:mother"]}}]}'] * 4,
             '{"readings": [{"family": "party", "target_id": "npc:bran", "confidence": 0.85, "slots": {"kin": "home"}}]}')
    read = intent.read_with_model({}, away, "Mother, I'm starving. Is there anything to eat at home?").reading
    assert read is not None and (read.family, read.target_id) == ("look", "npc:mother")
    beside = SceneView((*SCENE.entities, SceneEntity("npc:mother", "person", ("Tamsin Calder",))))
    for line in ("Mother, what do you remember of my father?", "I ask my mother what she remembers."):
        read = intent.read_with_model({}, beside, line).reading
        assert read is not None and (read.family, read.target_id) == ("look", "npc:mother"), line
    home = SceneView((*SCENE.entities, SceneEntity("npc:mother", "person", ("Tamsin Calder",), here=True)))
    read = intent.read_with_model({}, home, "Mother, what do you remember of my father?").reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:mother")
    other = intent.read_with_model({}, home, "What does my mother's work pay?").reading
    assert other is not None and other.target_id == "npc:bran"
    meal = intent.read_with_model({}, SCENE, "I eat with my uncle at home.").reading
    assert meal is not None and (meal.family, meal.target_id, meal.slots.kin) == ("talk", "npc:bran", "")


def test_warmth_to_the_heros_own_mother_is_never_flirting(monkeypatch) -> None:
    """The Vesper-9 playthrough: "Mother, it's good to see you. Sit with me a while?" was read as flirting."""
    from app.apps.rpg.foundation.state import kin
    from app.apps.rpg.session.turn import intent

    said = '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9, "slots": {"manner": "flirting"}}]}'
    _gateway(monkeypatch, *[said] * 6)
    for path, manner in ((None, "flirting"), (("partner",), "flirting"), (("parent",), "")):
        monkeypatch.setattr(kin, "kin_of", lambda *_, path=path: {"npc:bran": {"path": path, "close": True}} if path else {})
        read = intent.read_with_model({}, SCENE, "It's good to see you. Sit with me a while?").reading
        assert read is not None and read.slots.manner == manner


def test_an_evening_asked_for_is_no_hiring(monkeypatch) -> None:
    """The Hollowmere playthrough: "do you fancy walking the river steps with me sometime" was answered with a wage of 2
    silver a day."""
    from app.apps.rpg.session.turn import intent

    said = '{"readings": [{"family": "party", "target_id": "npc:bran", "confidence": 0.9, "slots": {}}]}'
    for line, family, manner in (("I ask Bran if they fancy walking the river steps with me sometime.", "talk", "flirting"),
                                 ("Bran, have a drink with me tonight?", "talk", "flirting"),
                                 ("Bran, come with me for a stroll.", "talk", "flirting"),
                                 ("Bran, walk with me into the inn, and we'll talk there.", "talk", ""),
                                 ("Bran, come aside with me for a quiet word.", "talk", ""),
                                 ("Bran, join me, and we'll talk on the road.", "party", ""),
                                 ("Bran, walk with me to the mill tonight.", "party", ""),
                                 ("Bran, travel with me for a while.", "party", ""),
                                 ("Bran, come with me.", "party", "")):
        _gateway(monkeypatch, *[said] * 2)
        read = intent.read_with_model({}, SCENE, line).reading
        assert read is not None and (read.family, read.slots.manner) == (family, manner), line


def test_where_someone_elsewhere_is_is_told_and_never_tried(monkeypatch) -> None:
    """The Vesper-9 playthrough: "Where can I find Sabine Roux?" came to nothing, and "Where is my mother now?" was a
    try at recalling lore."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, SceneEntity("npc:sabine", "person", ("Sabine Roux",))))
    for row in ('"family": "talk"', '"family": "check", "check": "recall_lore"'):
        asked = '{"readings": [{%s, "target_id": "npc:sabine", "confidence": 0.6, "asks": true}]}' % row
        _gateway(monkeypatch, *[asked] * 6)
        read = intent.read_with_model({}, scene, "Where can I find Sabine Roux?").reading
        assert read is not None and (read.family, read.target_id) == ("look", "npc:sabine")
        assert intent.read_with_model({}, scene, "Who is Sabine Roux?").reading != read
    # "Where can I sleep here for the night?" was answered with the whereabouts of a night clerk elsewhere.
    clerk = SceneView((*SCENE.entities, SceneEntity("npc:idris", "person", ("Idris Halloran", "the night"))))
    _gateway(monkeypatch, *['{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.8, "asks": true}]}'] * 9)
    for line in ("Where can I sleep around here for the night?", "I look for a bed."):
        read = intent.read_with_model({}, clerk, line).reading
        assert read is not None and (read.family, read.slots.status) == ("status", ("beds",))
    # "How much would a workshop cost me here?" was put to the barkeep.
    read = intent.read_with_model({}, clerk, "How much would a workshop or a house cost me here?").reading
    assert read is not None and (read.family, read.slots.status) == ("status", ("property",))
    read = intent.read_with_model({}, clerk, "I buy a house here.").reading
    assert read is not None and (read.family, read.slots.holding) == ("own", "buy_house")
    # "What goods could I sell for a profit in another district?" was put to him as well.
    read = intent.read_with_model({}, clerk, "What goods here could I sell for a profit in another district?").reading
    assert read is not None and (read.family, read.slots.status) == ("status", ("trade",))
    for line in ("Bran, where can I sleep?", "Bran, how much would a house cost?", "Where can we eat for the night?"):  # asked of someone, or of no bed
        read = intent.read_with_model({}, clerk, line).reading
        assert read is not None and (read.family, read.target_id) == ("talk", "npc:bran")


def test_a_journey_to_a_district_or_home_goes_there_and_not_next_door(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I walk back to my room at the Sump Levels" went to the slip next door: the reading
    took a place of the scene, and a district of several venues is none."""
    from app.apps.rpg.session.turn import intent

    def place(town: str = "", region: str = "") -> dict:
        return {"name": region and f"{region} Gate", "region_id": town, "region_name": region, "land": {"settlement": town}}

    simulation = {
        "player_state": {"location_id": "p:docks"},
        "world_model": {
            "locations": {"p:docks": place(), "p:slip": place(), "p:near": place("r:sump", "The Sump Levels"),
                          "p:far": place("r:sump", "The Sump Levels")},
            "routes": [{"from": "p:docks", "to": "p:slip", "travel_time": "10 minutes"},
                       {"from": "p:docks", "to": "p:near", "travel_time": "40 minutes"},
                       {"from": "p:near", "to": "p:far", "travel_time": "10 minutes"}],
            "economy": {"settlements": {"r:sump": {"anchor": "p:far"}}}},
        "world_economy": {"holdings": {"room": {"kind": "room", "state": "held", "settlement": "r:sump"}}}}
    document = {"simulation_state": simulation}
    scene = SceneView((SceneEntity("p:slip", "place", ("Slip Nine",), here=True),))
    slip = '{"readings": [{"family": "move", "target_id": "p:slip", "confidence": 0.5}]}'
    _gateway(monkeypatch, *[slip] * 12)
    for line, goal in (("I walk back to my room at the Sump Levels.", "p:near"), ("I go home.", "p:near"),
                       ("I set out for the Sump Levels.", "p:near"), ("I walk to Slip Nine.", "p:slip")):
        read = intent.read_with_model(document, scene, line).reading
        assert read is not None and (read.family, read.target_id) == ("move", goal), line
    _gateway(monkeypatch, *['{"readings": [], "question": "The Sump Levels is not a place I can find here."}'] * 12)
    read = intent.read_with_model(document, scene, "I walk to my room at the Sump Levels.").reading
    assert read is not None and (read.family, read.target_id) == ("move", "p:near")
    assert intent.read_with_model(document, scene, "What is my room at the Sump Levels like?").reading is None


def test_drinking_from_a_tap_is_read_though_no_tap_is_listed(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I drink from the public tap" was asked back: "There's no public tap listed here"."""
    from app.apps.rpg.session.turn import intent

    asked = '{"readings": [], "question": "There is no tap listed here. Fill a waterskin?", "question_about": "provision"}'
    _gateway(monkeypatch, *[asked] * 6)
    read = intent.read_with_model({}, SCENE, "I drink from the public tap.").reading
    assert read is not None and (read.family, read.slots.provision) == ("provision", "forage_water")
    assert intent.read_with_model({}, SCENE, "I look for something edible.").reading is None


def test_drinking_ones_fill_here_is_put_to_the_rule_however_unsure_the_reading(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I drink my fill of water here." was told as drinking, and no thirst was eased."""
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch, *['{"readings": [{"family": "ability", "confidence": 0.0}]}'] * 6)
    for line in ("I drink my fill of water here.", "I drink my fill.", "I drink some of the water here"):
        read = intent.read_with_model({}, SCENE, line).reading
        assert read is not None and (read.family, read.slots.provision) == ("provision", "fill"), line
    for line in ("I drink my fill of ale with Bran.", "Is there water to drink here?"):
        read = intent.read_with_model({}, SCENE, line).reading
        assert read is None or read.family != "provision", line


def test_paying_what_a_band_asks_is_their_toll_and_is_not_asked_back(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I pay their 6 credits." was asked back: "Who here do you mean to pay 6 credits?"."""
    from app.apps.rpg.session.turn import intent

    asked = '{"readings": [], "question": "Who here do you mean to pay 6 credits, and what is it for?"}'
    _gateway(monkeypatch, *[asked] * 8)
    barred = {"simulation_state": {"combat_state": {"active": True, "toll": 6}}}
    for line in ("I pay their 6 credits.", "Fine, I'll pay them", "I hand over the coins."):
        read = intent.read_with_model(barred, SCENE, line).reading
        assert read is not None and (read.family, read.slots.wayside) == ("wayside", "pay"), line
    for document, line in ((barred, "Should I pay them?"), (barred, "I pay Bran 3 credits."), ({}, "I pay their 6 credits.")):
        assert intent.read_with_model(document, SCENE, line).reading is None, line


def test_coin_paid_to_one_the_hero_owes_repays_them_however_unsure_the_reading(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I pay Static the three credits I still owe them" was read, unsure, as another's ask."""
    from app.apps.rpg.rules.economy import credit
    from app.apps.rpg.session.turn import intent

    unsure = ('{"readings": [{"family": "pay", "target_id": "ask:someone-else", "confidence": 0.1, '
              '"slots": {"money": "3 credits"}}]}')
    _gateway(monkeypatch, *[unsure] * 6)
    line = "I pay Bran the three credits I still owe them."
    owed = intent.read_with_model({}, SCENE, line).reading
    assert owed is None or owed.family != "lend"  # nothing is owed them
    monkeypatch.setattr(credit, "owes", lambda _simulation, npc: npc == "npc:bran")
    read = intent.read_with_model({}, SCENE, line).reading
    assert read is not None and (read.family, read.target_id, read.slots.finance, read.slots.money) == (
        "lend", "npc:bran", "repay", "3 credits")
    other = intent.read_with_model({}, SCENE, "I pay Bran 3 credits for the rope.").reading
    assert other is None or other.family != "lend"


def test_what_is_said_to_someone_here_by_name_is_said_to_them_however_unsure_the_reading(monkeypatch) -> None:
    """The Vesper-9 playthrough: a question to Pell, in quotation marks, was read unsure as the hero's own standing."""
    from app.apps.rpg.session.turn import intent

    unsure = '{"readings": [{"family": "status", "confidence": 0.0, "slots": {}}]}'
    _gateway(monkeypatch, unsure, unsure)
    read = intent.read_with_model({}, SCENE, '"Bran, what is a certified day worth? A guest paid with a voucher for one."').reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:bran")
    assert intent.read_with_model({}, SCENE, "I wonder what a day is worth").reading is None


def test_growth_asked_of_someone_here_without_a_choice_is_theirs_to_answer(monkeypatch) -> None:
    """The Vesper-9 playthrough: "Oren, I want you to take my skills apart" was an attempt that came to nothing."""
    from app.apps.rpg.rules.dialogue.plan import SERVICE
    from app.apps.rpg.session.turn import intent

    asked = '{"readings": [{"family": "grow", "target_id": "npc:bran", "confidence": 0.9}]}'
    _gateway(monkeypatch, asked, asked)
    read = intent.read_with_model({}, SCENE, "Bran, I want you to take my skills apart so I can learn them again.").reading
    assert read is not None and (read.family, read.target_id, read.slots.topics) == ("talk", "npc:bran", (SERVICE + "respec",))
    read = intent.read_with_model({}, SCENE, "Bran, make me better at this.").reading
    assert read is not None and (read.family, read.slots.topics) == ("talk", ())
    monkeypatch.setattr(intent, "_level_choices", lambda *_: ["respec"])
    _gateway(monkeypatch, asked, asked)
    read = intent.read_with_model({}, SCENE, "Do it, Bran. Retrain me, I'll pay.").reading
    assert read is not None and (read.family, read.slots.choice, read.second_target_id) == ("grow", "respec", "npc:bran")
    read = intent.read_with_model({}, SCENE, "Bran, I want you to take my skills apart so I can learn them again.").reading
    assert read is not None and read.family == "talk"


def test_an_unsure_deal_known_by_name_is_asked_about_and_a_question_about_paid_work_works_no_hours(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I eat a bowl of noodles at Ren's" and "What work could I do here for pay?", each read
    rightly but unsure, were told as ten minutes in which nothing happened."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, SceneEntity("offer:lamp", "offer", ("Lamp",), here=True)))
    unsure = '{"readings": [{"family": "buy", "target_id": "offer:lamp", "confidence": 0.0}]}'
    asked = '{"readings": [{"family": "work", "confidence": 0.0, "asks": true}]}'
    _gateway(monkeypatch, unsure, asked)
    read = intent.read_with_model({}, scene, "I get myself a lamp")
    assert read.reading is None and [row.target_id for row in read.between or ()] == ["offer:lamp"]
    work = intent.read_with_model({}, scene, "What work could I do here for pay?").reading
    assert work is not None and (work.family, work.reason, work.asks) == ("work", "work_asked", True)


def test_asking_for_a_respec_is_asked_of_the_one_who_does_it_and_buys_nothing(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I ask Oren if I can take back what I have learned" had him sell no fresh starts."""
    from app.apps.rpg.session.turn import intent

    monkeypatch.setattr(intent, "_level_choices", lambda *_args: ["respec", "learn:ghost_door"])
    _gateway(monkeypatch, *('{"readings": [{"family": "grow", "target_id": "npc:bran", "confidence": 0.85, "asks": true, '
                            '"slots": {"choice": "%s"}}]}' % choice for choice in ("respec", "learn:ghost_door")))
    for topic in ("service:respec", "power:ghost_door"):
        read = intent.read_with_model({}, SCENE, "I ask Bran whether that can be done").reading
        assert read is not None and (read.family, read.target_id, read.slots.topics) == ("talk", "npc:bran", (topic,))


def test_asking_what_can_be_sold_is_asked_of_the_buyer_and_of_one_elsewhere_says_where_they_are(monkeypatch) -> None:
    """The Vesper-9 playthrough: "What can I sell you, Oren?", with Oren across the city, was played as an attempt that
    came to nothing."""
    from app.apps.rpg.session.turn import intent

    asks = '{"readings": [{"family": "sell", "second_target_id": "npc:bran", "confidence": 0.6, "asks": true}]}'
    teach = '{"readings": [{"family": "grow", "target_id": "", "confidence": 0.6, "asks": true}]}'
    _gateway(monkeypatch, asks, asks, teach)
    buyer = SceneView(tuple(replace(row, topics=(("buys", "what they would buy"),)) if row.entity_id == "npc:bran" else row
                            for row in SCENE.entities))
    read = intent.read_with_model({}, buyer, "What can I sell you, Bran?").reading
    assert read is not None and (read.family, read.target_id, read.slots.topics) == ("talk", "npc:bran", ("buys",))
    scene = SceneView(tuple(replace(row, here=False) if row.entity_id == "npc:bran" else row for row in SCENE.entities))
    for line in ("What can I sell you, Bran?", "What can you teach me, Bran?"):
        read = intent.read_with_model({}, scene, line).reading
        assert read is not None and (read.family, read.target_id) == ("look", "npc:bran")


def test_what_is_said_to_someone_who_has_left_tells_where_they_are(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I ask Zada what Ysolt wanted from her", with Zada gone home, was an attempt that came
    to nothing, narrated as if she stood there. What is only said about them goes to whoever it is said to."""
    from app.apps.rpg.session.turn import intent

    talk = '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.9, "asks": true}]}'
    away = SceneView(tuple(replace(row, here=False) if row.entity_id == "npc:bran" else row for row in SCENE.entities))
    for line in ("I ask Bran what she wanted from him.", "I talk to Bran", "I speak quietly with Bran about it"):
        _gateway(monkeypatch, talk)
        read = intent.read_with_model({}, away, line).reading
        assert read is not None and (read.family, read.target_id) == ("look", "npc:bran"), line
    _gateway(monkeypatch, talk)
    read = intent.read_with_model({}, SCENE, "I ask Bran what she wanted from him.").reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:bran")
    assert put_to_away(away, "I ask about Bran") == put_to_away(away, "I tell Bran's story to her") == ""


def test_growth_that_names_its_choice_is_that_choice_though_the_reading_left_it_out(monkeypatch) -> None:
    """"I learn Triage." was read as growing with no choice, and answered with how to say it: "learn" and its name."""
    from app.apps.rpg.rules.player.growth import generic_tree, seat_hero
    from app.apps.rpg.session.turn import intent

    tree = generic_tree()
    seated = seat_hero(tree, path_id="scout", level=2)
    document = {"simulation_state": {"player_state": {"level": 2, "unspent_points": 2, "skills": seated["skills"],
                                                      "growth": seated["growth"]}},
                "state": {"ability_tree": tree, "ability_state": seated["ability_state"]}}
    grow = '{"readings": [{"family": "grow", "confidence": 0.8, "asks": false, "slots": {}}]}'
    _gateway(monkeypatch, grow, grow, grow)
    read = intent.read_with_model(document, SCENE, "I learn Guarded Strike.").reading
    assert read is not None and read.slots.choice == "ability:guarded_strike"
    read = intent.read_with_model(document, SCENE, "I put a point in Stealth").reading
    assert read is not None and read.slots.choice == "skill:stealth"
    read = intent.read_with_model(document, SCENE, "I want to grow stronger").reading
    assert read is not None and not read.slots.choice
    # A choice named as the target is that choice, and two close ones are asked between ("a point in Hacking", in a
    # world with Netcraft and Intrusion, was dropped and ten minutes went by).
    two = ('{"readings": [{"family": "grow", "target_id": "skill:stealth", "confidence": 0.45, "slots": {}}, '
           '{"family": "grow", "target_id": "ability:guarded_strike", "confidence": 0.4, "slots": {}}]}')
    _gateway(monkeypatch, two, two)
    named = intent.read_with_model(document, SCENE, "I spend my points to learn Guarded Strike.").reading
    assert named is not None and named.slots.choice == "ability:guarded_strike"  # though both were read, unsure
    # With no point left nothing is offered, and the model asks back: the ability named is still the one meant.
    _gateway(monkeypatch, '{"readings": [], "question": "Which skill?", "question_about": "grow"}')
    document["simulation_state"]["player_state"]["unspent_points"] = 0
    named = intent.read_with_model(document, SCENE, "I learn Guarded Strike.").reading
    assert named is not None and (named.family, named.slots.choice) == ("grow", "ability:guarded_strike")
    _gateway(monkeypatch, '{"readings": [{"family": "grow", "confidence": 0.4, "slots": {}}]}')
    named = intent.read_with_model(document, SCENE, "I learn Guarded Strike.").reading
    assert named is not None and named.slots.choice == "ability:guarded_strike"
    document["simulation_state"]["player_state"]["unspent_points"] = 2
    _gateway(monkeypatch, two)
    # The model is told what a choice is called where its id is another word.
    tree["abilities"][0]["name"] = "Night Eye"
    first = f"ability:{tree['abilities'][0]['ability_id']}"
    assert intent.choice_names(document, [first, "ability:guarded_strike", "attribute:strength"]) == {first: "Night Eye"}
    between = intent.read_with_model(document, SCENE, "I put a point in Sneaking").between
    assert between is not None and [row.slots.choice for row in between] == ["skill:stealth", "ability:guarded_strike"]
    from app.apps.rpg.session.turn.run import command_for

    assert [command_for(row, SCENE) for row in between] == ["put a point in stealth", "learn guarded strike"]
    assert command_for(between[1], SCENE, {between[1].slots.choice: "On Guard"}) == "learn On Guard"


def test_giving_what_the_hero_does_not_carry_is_told_so(monkeypatch) -> None:
    """"I share a meal from my pack with Ines" laid out bread and dried fish no one carried."""
    from app.apps.rpg.session.turn import intent

    person = SceneView((SceneEntity("npc:ines", "person", ("Ines",), here=True),))
    _gateway(monkeypatch, '{"readings": [{"family": "give", "target_id": "", "second_target_id": "npc:ines", '
                          '"confidence": 0.6}], "question": ""}', '{"readings": [], "question": ""}')
    assert intent.read_with_model({}, person, "I share a meal from my pack with Ines").nothing_to_give
    assert not intent.read_with_model({}, person, "I give Ines a hug").nothing_to_give


def test_a_line_that_names_where_it_goes_is_not_asked_where(monkeypatch) -> None:
    """"I go back to the Undertone, by the quickest way." was answered "Where in the Undertone do you mean to go?"."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("loc:pass", "place", ("the pass",), here=False),
                       SceneEntity("loc:gate", "place", ("the pass gate",), here=False)))
    _gateway(monkeypatch, *['{"readings": [], "question": "Where in the pass?", "question_about": "move"}'] * 3)
    read = intent.read_with_model({}, scene, "I go back to the pass, by the quickest way.").reading
    assert (read.family, read.target_id) == ("move", "loc:pass")
    assert intent.read_with_model({}, scene, "I set off.").question == "Where in the pass?"
    assert intent.read_with_model({}, scene, "How far is the pass?").question == "Where in the pass?"


def test_setting_out_for_someone_who_is_elsewhere_looks_for_them_and_is_not_asked_where(monkeypatch) -> None:
    """The playtest: "I go to Inspector Vale." was asked "Where do you mean to find Inspector Nadi Vale?"."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, SceneEntity("npc:vale", "person", ("Inspector Nadi Vale", "inspector"))))
    _gateway(monkeypatch, *['{"readings": [], "question": "Where do you mean?", "question_about": "move"}'] * 2)
    read = intent.read_with_model({}, scene, "I go to Inspector Vale.").reading
    assert read is not None and (read.family, read.target_id) == ("look", "npc:vale")
    assert intent.read_with_model({}, scene, "I go to Bran and Vale.").question == "Where do you mean?"


def test_a_try_keeps_the_quest_it_is_for_when_that_quest_asks_for_it_here() -> None:
    asking = SceneView((*SCENE.entities, SceneEntity("quest:own", "quest", ("Own",), here=True, checks=("deceive",)),
                        SceneEntity("quest:far", "quest", ("Far",), here=True)))
    row = {"target_id": "", "confidence": 0.9, "slots": {"topics": ["quest:own", "quest:far"]}}
    assert valid_readings([{**row, "family": "check", "check": "deceive"}], asking)[0].slots.topics == ("quest:own",)
    assert valid_readings([{**row, "family": "talk", "target_id": "npc:bran"}], asking)[0].slots.topics == ()
    # Vesper 9 playthrough: "I think back over what I know of duplicates", aimed at the quest itself, was dropped.
    [read] = valid_readings([{"family": "check", "check": "deceive", "target_id": "quest:own", "confidence": 0.6}], asking)
    assert (read.reason, read.target_id, read.slots.topics) == ("check:deceive", None, ("quest:own",))


def test_the_reader_is_told_who_travels_with_the_hero_so_a_round_for_everyone_counts_them() -> None:
    """The playtest: "I buy a drink for each of us" bought two for a party of three."""
    from app.apps.rpg.session.turn import intent

    simulation = {"world_model": {}, "player_state": {"party_state": {"companions": [
        {"npc_id": "npc:ines", "name": "Ines"}, {"npc_id": "npc:dace", "name": "Dace"},
        {"npc_id": "npc:oswin", "name": "Oswin", "waiting_at": "loc:inn"}]}}}
    assert intent._hero_rows(simulation)["travels_with"] == ["npc:ines", "npc:dace"]
    assert "a drink for each of us" in intent._PROMPT.text


def test_the_reader_is_told_what_the_hero_has_come_upon(monkeypatch) -> None:
    """The playtest: at a barred road, "I speak to the clerk" was read as talk with someone elsewhere: the people of a
    road situation are no one in SCENE, so the reading is told what is under way."""
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.rules import wayside
    from app.apps.rpg.session.turn import intent

    prompts: list[str] = []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(prompt)
            return '{"readings": []}'

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(wayside, "under_way", lambda _sim: ["A clerk behind a window bars the way."])
    intent.read_with_model({"simulation_state": {}}, SCENE, "I speak to the clerk")
    assert '"UNDER_WAY"' in prompts[-1] and "A clerk behind a window bars the way." in prompts[-1]
    monkeypatch.setattr(wayside, "under_way", lambda _sim: [])
    intent.read_with_model({"simulation_state": {}}, SCENE, "I speak to the clerk")
    assert '"UNDER_WAY"' not in prompts[-1]


def test_a_crowd_is_talked_round_as_whoever_of_it_is_here() -> None:
    """Vesper 9 playthrough: persuading the believers at the vigil was dropped (a group is no one person) and passed
    as a free action, so the quest step that asks for it could not be done that way."""
    scene = SceneView((*SCENE.entities, SceneEntity("group:choir", "group", ("The Choir",))))
    [read] = valid_readings([{"family": "check", "check": "persuade", "target_id": "group:choir", "confidence": 0.7}], scene)
    assert (read.reason, read.target_id) == ("check:persuade", None)
    assert valid_readings([{"family": "check", "check": "climb", "target_id": "group:choir", "confidence": 0.7}], scene) == []
    # What is told of a faction can be recalled; and a kind as the prompt words it ("recall lore") is that kind.
    [read] = valid_readings([{"family": "check", "check": "recall lore", "target_id": "group:choir", "confidence": 0.7}], scene)
    assert (read.reason, read.target_id) == ("check:recall_lore", "group:choir")


def test_the_places_a_journey_goes_to_stay_in_the_prompt_when_the_scene_is_full() -> None:
    """Day 7 of a Vesper-9 campaign: what was here and the people elsewhere filled the prompt, no place elsewhere was
    left in it, and "I go back to the Undertone." was asked which place that is."""
    from app.apps.rpg.session.turn.intent import SCENE_MOST, _scene_rows

    people = tuple(SceneEntity(f"npc:far{n}", "person", (f"Far {n}",)) for n in range(SCENE_MOST))
    rooms = tuple(SceneEntity(f"room:{n}", "place", (f"Room {n}",), part=True) for n in range(5))
    shown = {row["id"] for row in _scene_rows(SceneView((*rooms, *people, SceneEntity("loc:town", "place", ("Town",)))))}
    assert "loc:town" in shown and not any(row.startswith("room:") for row in shown)
    here = tuple(SceneEntity(f"offer:{n}", "offer", (f"Ware {n}",), here=True) for n in range(SCENE_MOST + 5))
    towns = tuple(SceneEntity(f"loc:t{n}", "place", (f"Town {n}",)) for n in range(12))
    assert {f"loc:t{n}" for n in range(12)} <= {row["id"] for row in _scene_rows(SceneView((*here, *towns)))}  # day 11
    away = SceneEntity("npc:vale", "person", ("Nadi Vale", "inspector"))
    full = SceneView((*here, *people, away))  # whom the line names is there to be read, however full the scene
    assert "npc:vale" in {row["id"] for row in _scene_rows(full, "Where's Inspector Vale this morning?")}
    assert "npc:vale" not in {row["id"] for row in _scene_rows(full, "Where's the valet?")}


def test_every_reading_asked_about_is_said_in_words() -> None:
    """"Tamsin, Ines, take him down." was answered "Do you mean 'order' or 'I attack Debt Collectors'?"."""
    from app.apps.rpg.rules.intent.reading import ReadingSlots
    from app.apps.rpg.session.turn.intent import FAMILIES

    scene = SceneView((SceneEntity("npc:bran", "person", ("Bran",), here=True),
                       SceneEntity("foe:rat", "creature", ("Giant Rat",), here=True),
                       SceneEntity("rite:prayer", "rite", ("Pray",), here=True)))
    order = IntentCandidate(family="order", target_id="npc:bran", second_target_id="foe:rat",
                            slots=ReadingSlots(order="strike"))
    assert command_for(order, scene) == "Bran, strike at Giant Rat"
    assert command_for(IntentCandidate(family="rite", target_id="rite:prayer"), scene) == "pray"
    meal = SceneView((SceneEntity("offer:meal", "offer", ("A plain meal",), here=True),))
    assert command_for(IntentCandidate(family="buy", target_id="offer:meal"), meal) == "I buy a plain meal"
    hood = SceneView((SceneEntity("guise:hood", "stealth", ("Pull your hood up",), here=True), *scene.entities))
    assert command_for(IntentCandidate(family="stealth", target_id="guise:hood"), hood) == "pull your hood up"
    assert command_for(IntentCandidate(family="stealth", target_id="npc:bran"), hood) == "I follow Bran unseen"
    for family in FAMILIES:
        assert command_for(IntentCandidate(family=family, target_id="npc:bran"), scene) != family


def test_the_reader_is_told_who_still_stands_in_the_fight() -> None:
    """"I use Needle of Noise on it." with one foe left was answered "which thing do you mean by 'it'?"."""
    from app.apps.rpg.session.turn.intent import _foes

    row = {"side": "enemy", "name": "Grey Bloom", "hp": 7}
    fight = {"active": True, "participants": {"player": {"side": "party", "name": "You", "hp": 9}, "a": row,
                                              "b": {**row, "name": "Drone", "hp": 0}}}
    assert _foes({"combat_state": fight}) == ["Grey Bloom"]
    assert _foes({"combat_state": {**fight, "active": False}}) == []


def test_a_question_goes_to_the_one_called_and_a_board_asked_after_is_shown() -> None:
    """The 2026-12-22 playthrough: "Nell, what's on the board today?" was answered by Ines, spoken with last."""
    import pytest

    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("nell", "person", ("Nell Kessick", "Nell"), here=True),
                       SceneEntity("ines", "person", ("Ines Okoro", "Ines"), here=True),
                       SceneEntity("broker:board:kessick", "broker", ("Nell's board",), here=True)), focus_id="ines")
    monkeypatch = pytest.MonkeyPatch()
    try:
        _gateway(monkeypatch,
                 '{"readings": [{"family": "broker", "target_id": "broker:board:kessick", "confidence": 0.9, "asks": true}]}',
                 '{"readings": [{"family": "attack", "target_id": "ines", "confidence": 0.9, "asks": true}]}',
                 '{"readings": [{"family": "wait", "confidence": 0.9, "asks": true}]}')
        read = intent.read_with_model({}, scene, "Nell, what's on the board today?").reading
        assert read is not None and (read.family, read.target_id) == ("broker", "broker:board:kessick")
        intent.read_with_model({}, scene, "What if I attacked Ines?")
        asked = intent.read_with_model({}, scene, "Nell, should we wait?").reading
        assert asked is not None and (asked.family, asked.target_id) == ("talk", "nell")  # not whoever spoke last
    finally:
        monkeypatch.undo()


def test_a_target_named_by_a_word_is_read_as_the_one_thing_here_it_can_mean() -> None:
    """The 2026-12-22 playthrough: "I use Needle of Noise on the warden" came back with the target "warden" and no
    ability, and the turn was lost in the middle of a fight."""
    import pytest

    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("creature:warden", "creature", ("Lockdown Warden",), here=True),
                       SceneEntity("needle", "ability", ("Needle of Noise",)), SceneEntity("ping", "ability", ("Ping",))))
    monkeypatch = pytest.MonkeyPatch()
    try:
        _gateway(monkeypatch, '{"readings": [{"family": "ability", "target_id": "warden", "confidence": 0.9}]}',
                 '{"readings": [{"family": "ability", "target_id": "npc:mother", "confidence": 0.0}]}',
                 '{"readings": [{"family": "attack", "target_id": "drone", "confidence": 0.9}]}')
        read = intent.read_with_model({}, scene, "I use Needle of Noise on the warden.").reading
        assert read is not None
        assert (read.family, read.target_id, read.second_target_id) == ("ability", "needle", "creature:warden")
        # The name of the ability is said: a doubt of whom it is for never costs the blow, and no one far off is it.
        read = intent.read_with_model({}, scene, "I use Ping on the warden.").reading
        assert read is not None and (read.target_id, read.second_target_id, read.confidence) == ("ping", None, intent.TRUSTED)
        away = SceneView((*scene.entities, SceneEntity("npc:mother", "person", ("Tamsin Calder", "Tamsin"))))
        assert "npc:mother" not in {row["id"] for row in intent._scene_rows(away, "I hit it", fighting=True)}
        assert "npc:mother" in {row["id"] for row in intent._scene_rows(away, "I call to Tamsin", fighting=True)}
        assert intent.read_with_model({}, scene, "I shoot the drone.").reading is None  # nothing here it can mean
    finally:
        monkeypatch.undo()


def test_a_question_put_to_someone_by_name_is_asked_of_them() -> None:
    """The 2026-12-22 playthrough: "Tamsin Calder, what do you make of this place?" was read as a look round, and next
    as talk with another Tamsin who was there too."""
    import pytest

    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("npc:calder", "person", ("Tamsin Calder", "Tamsin"), here=True),
                       SceneEntity("npc:rho", "person", ("Tamsin Rho", "Tamsin"), here=True),
                       SceneEntity("place:chapel", "place", ("The Null Chapel",), here=True)))
    look = '{"readings": [{"family": "look", "target_id": "place:chapel", "confidence": 0.6}]}'
    talk = '{"readings": [{"family": "talk", "target_id": "npc:rho", "confidence": 0.6}]}'
    monkeypatch = pytest.MonkeyPatch()
    try:
        party = '{"readings": [{"family": "party", "target_id": "npc:rho", "confidence": 0.35}], "question": "Rho?"}'
        _gateway(monkeypatch, party, look, talk, look, look)
        read = intent.read_with_model({}, scene, "Tamsin Calder, come with me.").reading
        assert read is not None and (read.family, read.target_id) == ("party", "npc:calder")
        for line in ("Tamsin Calder, what do you make of this place?", "What do you make of it, Tamsin Calder?"):
            read = intent.read_with_model({}, scene, line).reading
            assert read is not None and (read.family, read.target_id) == ("talk", "npc:calder")
        for line in ("Tamsin, what is this?", "Tamsin Calder, I look round."):  # either Tamsin; and no question
            read = intent.read_with_model({}, scene, line).reading
            assert read is not None and read.family == "look"
    finally:
        monkeypatch.undo()


def test_calling_along_one_who_already_travels_with_the_hero_is_no_act_beside_the_journey() -> None:
    """"Tamsin, Ines, with me. We are going to the Null Chapel" was answered "Tamsin already travels with you."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn.intent_decide import beside_already

    def party(npc_id: str, **slots) -> IntentCandidate:
        return IntentCandidate(family="party", target_id=npc_id, target_kind="person", confidence=0.7,
                               slots=ReadingSlots(**slots))

    move = IntentCandidate(family="move", target_id="place:mill", target_kind="place", confidence=0.4)
    simulation = {"player_state": {"party_state": {"companions": [
        {"npc_id": "npc:mira", "kind": "companion"}, {"npc_id": "npc:dace", "kind": "companion", "waiting_at": "place:inn"}]}}}
    [left] = beside_already([party("npc:mira"), move], simulation)
    assert (left.family, left.confidence) == ("move", 0.7)
    assert len(beside_already([party("npc:mira")], simulation)) == 1  # nothing else said: the answer stands
    for kept in (party("npc:dace"), party("npc:mira", parting=True), party("npc:tolly")):
        assert beside_already([kept, move], simulation)[0] == kept


def test_so_many_of_a_thing_on_sale_read_as_provision_is_a_purchase() -> None:
    """"Two more hot meals, for Ines and Tamsin" filled the hero's waterskin."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("offer:meal", "offer", ("A hot meal",)),))
    row = {"family": "provision", "target_id": "offer:meal", "confidence": 0.5, "slots": {"quantity": 2, "provision": "fill"}}
    [read] = intent.valid_readings([row], scene)
    assert (read.family, read.target_id, read.slots.quantity) == ("buy", "offer:meal", 2)
    scene = SceneView(entities=(*scene.entities, SceneEntity("npc:ines", "person", ("Ines",), here=True),
                                SceneEntity("npc:dace", "person", ("Dace",), here=True)))
    each = [{"family": "buy", "target_id": "offer:meal", "second_target_id": npc, "confidence": 0.5, "slots": {"quantity": 1}}
            for npc in ("npc:ines", "npc:dace")]  # or one reading for each of them: one round
    [read] = intent.valid_readings(each, scene)
    assert (read.second_target_id, read.slots.quantity) == ("npc:ines", 2)
    assert read.slots.topics == ("npc:ines", "npc:dace")
    [filled] = intent.valid_readings([{**row, "slots": {"provision": "fill"}}], scene)
    assert (filled.family, filled.target_id) == ("provision", None)


def test_a_question_read_as_nothing_is_put_to_whoever_the_hero_talks_with(monkeypatch) -> None:
    """"What will you do with it now?", said to Tamsin Rho, was asked back which "it" the player meant."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:rho", "person", ("Tamsin Rho",), here=True),), focus_id="npc:rho")
    nothing = '{"readings": [], "question": "Which it do you mean?"}'
    _gateway(monkeypatch, nothing, nothing, nothing)
    read = intent.read_with_model({}, scene, "What will you do with it now?")
    assert read.reading is not None and (read.reading.family, read.reading.target_id) == ("talk", "npc:rho")
    assert intent.read_with_model({}, scene, "I put it over there.").question == "Which it do you mean?"
    alone = replace(scene, focus_id="")
    assert intent.read_with_model({}, alone, "What will you do with it now?").question == "Which it do you mean?"


def test_words_said_to_no_one_named_are_said_to_a_companion_beside_the_hero(monkeypatch) -> None:
    """"They'd given up.", said over a body with two companions near, was asked back whom the hero spoke to."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:ines", "person", ("Ines",), here=True),
                                SceneEntity("npc:rho", "person", ("Tamsin Rho",), here=True)))
    party = {"player_state": {"party_state": {"companions": [{"npc_id": "npc:ines", "status": "active"}]}}}
    document = {"simulation_state": party}
    nothing = '{"readings": [], "question": "Who are you speaking to?"}'
    _gateway(monkeypatch, *[nothing] * 5)
    said = '"I should not have done that."'
    read = intent.read_with_model(document, scene, said).reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:ines")
    read = intent.read_with_model(document, replace(scene, focus_id="npc:rho"), said).reading
    assert read is not None and read.target_id == "npc:rho"  # whoever the hero talks with comes first
    assert intent.read_with_model(document, scene, "I should not have done that.").question
    assert intent.read_with_model(document, scene, '"Go" and "stay" are both wrong"').question
    assert intent.read_with_model({}, scene, said).question  # no one beside them: whom is still asked


def test_a_question_no_reading_holds_is_put_to_one_of_those_met_on_the_road(monkeypatch) -> None:
    """"What are the two crews fighting over?" was read as lore to recall, and told as a question no one answered."""
    from app.apps.rpg.rules import wayside
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:rho", "person", ("Tamsin Rho",), here=True),
                                SceneEntity("way:1", "person", ("Tarek Osei",), here=True)))
    lore = '{"readings": [{"family": "check", "check": "recall lore", "confidence": 0.6, "asks": true}], "question": ""}'
    _gateway(monkeypatch, lore, lore, lore)
    monkeypatch.setattr(wayside, "strangers_here", lambda simulation: ["way:1"])
    read = intent.read_with_model({}, scene, "What are the two crews fighting over?").reading
    assert read is not None and (read.family, read.target_id, read.asks) == ("talk", "way:1", True)
    assert intent.read_with_model({}, scene, "I ponder the fence.").reading is None
    monkeypatch.setattr(wayside, "strangers_here", lambda simulation: [])
    assert intent.read_with_model({}, scene, "What are the two crews fighting over?").reading is None  # whom is not guessed


def test_a_meal_eaten_with_a_companion_is_the_heros_own(monkeypatch) -> None:
    """"I eat a hearty meal with Tamsin at a stall" bought the meal for Tamsin, and the hero stayed hungry."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:tam", "person", ("Tamsin Calder", "Tamsin"), here=True),
                                SceneEntity("stall:meal", "offer", ("A hearty meal",), here=True)))
    buys = '{"readings": [{"family": "buy", "target_id": "stall:meal", "second_target_id": "npc:tam", "confidence": 0.9}], "question": ""}'
    _gateway(monkeypatch, buys, buys)
    read = intent.read_with_model({}, scene, "I eat a hearty meal with Tamsin at a stall").reading
    assert read is not None and (read.target_id, read.second_target_id) == ("stall:meal", None)
    read = intent.read_with_model({}, scene, "I buy a hearty meal for Tamsin").reading
    assert read is not None and read.second_target_id == "npc:tam"


def test_a_bed_rented_by_name_is_bought_for_the_night_and_not_for_a_week(monkeypatch) -> None:
    """"I rent the attic bunk from Gil Maddox" took a room for a week from another keeper."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:gil", "person", ("Gil Maddox",), here=True),
                                SceneEntity("bed:gil", "offer", ("Attic bunk",), here=True)))
    rent = '{"readings": [{"family": "own", "target_id": "bed:gil", "confidence": 0.9, "slots": {"holding": "rent_room"}}], "question": ""}'
    _gateway(monkeypatch, rent, rent)
    read = intent.read_with_model({}, scene, "I rent the attic bunk from Gil Maddox.").reading
    assert read is not None and (read.family, read.target_id, read.slots.holding) == ("buy", "bed:gil", "")
    read = intent.read_with_model({}, scene, "I rent the attic bunk from Gil Maddox for a week.").reading
    assert read is not None and read.family == "own"


def test_a_question_put_to_two_people_by_name_is_put_to_the_first(monkeypatch) -> None:
    """"I ask Tamsin and Ines who should hold the charter" was asked back which of the two was meant."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:ines", "person", ("Ines Okoro",), here=True),
                                SceneEntity("npc:tam", "person", ("Tamsin Calder", "Tamsin"), here=True)))
    both = ('{"readings": [{"family": "talk", "target_id": "npc:ines", "confidence": 0.9, "asks": true},'
            '{"family": "talk", "target_id": "npc:tam", "confidence": 0.9, "asks": true}], "question": ""}')
    _gateway(monkeypatch, both, both)
    read = intent.read_with_model({}, scene, "I ask Tamsin and Ines who should hold the charter").reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:tam")
    assert intent.read_with_model({}, scene, "I ask them who should hold the charter").between is not None


def test_two_relatives_greeted_one_of_them_by_the_tie_are_not_asked_about(monkeypatch) -> None:
    """The Hollowmere month: "I greet mother and Corin and ask how they've been" was asked back which of the two."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:edda", "person", ("Edda Ashlock",), here=True),
                                SceneEntity("npc:corin", "person", ("Corin Ashlock", "Corin"), here=True)))
    both = ('{"readings": [{"family": "talk", "target_id": "npc:edda", "confidence": 0.9, "asks": true},'
            '{"family": "talk", "target_id": "npc:corin", "confidence": 0.9, "asks": true}], "question": ""}')
    _gateway(monkeypatch, both, both)
    line, kin = "I greet mother and Corin and ask how they've been", {"npc:edda": {"word": "mother", "close": True}}
    monkeypatch.setattr("app.apps.rpg.foundation.state.kin.kin_of", lambda simulation, person: kin)
    read = intent.read_with_model({}, scene, line).reading
    assert read is not None and (read.family, read.target_id) == ("talk", "npc:edda")


def test_a_group_named_by_a_part_of_its_name_stays_in_the_prompt() -> None:
    """"What do I know about the Red Knives?" recalled nothing: in a full scene the Red Knives Union was left out."""
    from app.apps.rpg.session.turn.intent import SCENE_MOST, _scene_rows

    crowd = tuple(SceneEntity(f"npc:here{n}", "person", (f"Near {n}",), here=True) for n in range(SCENE_MOST))
    scene = SceneView((*crowd, SceneEntity("group:knives", "group", ("Red Knives Union",)),
                       SceneEntity("group:cloud", "group", ("Orison Cloudworks",))))
    shown = {row["id"] for row in _scene_rows(scene, "What do I know about the Red Knives?")}
    assert "group:knives" in shown and "group:cloud" not in shown


def test_a_wait_that_is_a_sleep_is_slept() -> None:
    """"I sleep until morning" came back as a wait with its rest set: the hero stood eight hours beside a paid bed."""
    from app.apps.rpg.session.turn.planning import plan_action

    def planned(**slots) -> str:
        [reading] = valid_readings([{"family": "wait", "confidence": 0.9, "slots": slots}], SCENE)
        return plan_action(reading).mechanic

    assert planned(rest="sleep", until_hour=7) == "rest"
    assert planned(until_hour=7) == "wait"


def test_what_can_be_made_here_is_asked_of_the_rules_not_of_who_stands_by(monkeypatch) -> None:
    """"What can I make here?" beside a smith was answered as talk; asked, nothing is made."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("npc:smith", "person", ("Bran",), here=True),
                                SceneEntity("kit:cloak", "item", ("Rain Cloak",), here=True)), focus_id="npc:smith")
    _gateway(monkeypatch, '{"readings": [{"family": "craft", "target_id": "kit:cloak", "confidence": 0.9, "asks": true}]}')
    read = intent.read_with_model({}, scene, "Can I make a cloak here?").reading
    assert (read.family, read.target_id, read.asks) == ("craft", None, True)


def test_a_question_about_a_ride_is_answered_by_where_it_stands(monkeypatch) -> None:
    """"How do I get my bike back?", with the bike left across the city, was played as a search of the pack."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView(entities=(SceneEntity("carry:bike:1", "item", ("Hired e-bike",), here=True),))
    _gateway(monkeypatch, '{"readings": [{"family": "ride", "target_id": "carry:bike:1", "confidence": 0.9, "asks": true, '
                          '"slots": {"ride_act": "take"}}]}')
    read = intent.read_with_model({}, scene, "How do I get my bike back?").reading
    assert (read.family, read.slots.status) == ("status", ("inventory",))


def test_a_ride_on_offer_is_hired_whatever_word_the_model_has_for_it() -> None:
    """"I hire an E-bike for a day" came back as a "hire", no family of the game: the line came to nothing."""
    scene = SceneView(entities=(SceneEntity("vehicles:here:hire_bike", "offer", ("E-bike, hired for a day",), here=True),))
    [reading] = valid_readings([{"family": "hire", "target_id": "vehicles:here:hire_bike", "confidence": 0.9}], scene)
    assert (reading.family, reading.target_id) == ("buy", "vehicles:here:hire_bike")
    assert not valid_readings([{"family": "hire", "target_id": "", "confidence": 0.9}], scene)


def test_a_ride_hired_for_days_is_not_bought_once_for_each(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I hire a cargo drone for four days", read as buying four, bought them outright."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((SceneEntity("vehicles:here:cargo_drone", "offer", ("Cargo drone",), here=True),
                       SceneEntity("vehicles:here:hire_cargo_drone", "offer", ("Cargo drone, hired for a day",), here=True)))
    _gateway(monkeypatch, *['{"readings": [{"family": "buy", "target_id": "vehicles:here:cargo_drone", '
                            '"confidence": 0.85, "slots": {"quantity": 4}}]}'] * 3)
    read = intent.read_with_model({}, scene, "I hire a cargo drone for four days.").reading
    assert (read.target_id, read.slots.quantity) == ("vehicles:here:hire_cargo_drone", 4)
    read = intent.read_with_model({}, scene, "I hire a cargo drone.").reading
    assert (read.target_id, read.slots.quantity) == ("vehicles:here:hire_cargo_drone", 1)
    read = intent.read_with_model({}, scene, "I buy four cargo drones.").reading
    assert (read.target_id, read.slots.quantity) == ("vehicles:here:cargo_drone", 4)


def test_a_reading_past_its_time_is_asked_for_once_more(monkeypatch) -> None:
    """The playtest: one slow call and "I pay them the 6 credits" came to nothing."""
    from types import SimpleNamespace

    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.session.turn import intent

    class CallTimeout(RuntimeError):
        pass

    def reading(*failures: Exception) -> tuple[object, int]:
        left, calls = list(failures), []

        def generate(*_args, **_kwargs):
            calls.append(1)
            if left:
                raise left.pop(0)
            return '{"readings": [{"family": "look", "confidence": 0.9}]}'

        monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda *a, **k: SimpleNamespace(generate=generate))
        return intent.read_with_model({}, intent.SceneView(entities=()), "I look around"), len(calls)

    slow, calls = reading(CallTimeout())
    assert calls == 2 and slow.reading is not None and slow.reading.family == "look"
    gone, calls = reading(CallTimeout(), CallTimeout())
    assert calls == 2 and gone.unavailable
    refused, calls = reading(RuntimeError())
    assert calls == 1 and refused.unavailable


def test_a_debt_repaid_to_someone_elsewhere_is_no_toll_for_those_who_bar_the_way(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I repay Brother Static what I owe", said at a toll on the road to them, paid the toll."""
    from app.apps.rpg.session.turn import intent, run
    from app.apps.rpg.session.turn import scene as scenes

    away = SceneView(tuple(replace(row, here=False) if row.entity_id == "npc:bran" else row for row in SCENE.entities))
    monkeypatch.setattr(scenes, "scene_view", lambda *_args: away)
    monkeypatch.setattr(scenes, "hero_abilities", lambda *_args: [])
    aimed = IntentCandidate(family="lend", target_id="npc:bran", target_kind="person", confidence=0.9,
                            slots=ReadingSlots(finance="repay"))
    session = {"simulation_state": {"combat_state": {"active": True}}}
    for reading, planned in ((aimed, ("clarify", "unclear")), (replace(aimed, target_id="", target_kind=None), ("fight", "pay"))):
        monkeypatch.setattr(intent, "read_with_model", lambda *_args, _read=reading: intent.ModelReading(reading=_read))
        plan, _ = run.plan_player_text(session, "I repay Bran what I owe")
        assert (plan.mechanic, plan.reason) == planned


def test_a_purchase_from_a_person_named_is_of_what_they_sell(monkeypatch) -> None:
    """The Vesper-9 playthrough: "a bowl of whatever is hot from Coralie Ibanez" was read as another cook's broth, and
    answered with the hour that cook opens."""
    import json

    from app.apps.rpg.session.turn import intent

    def offer(who, key, kind):
        return {"offer_id": f"{who}:{key}", "service_kind": kind, "label": key}

    offers = {"npc:hild": [offer("npc:hild", "broth", "meal")],
              "npc:coralie": [offer("npc:coralie", "soup", "meal"), offer("npc:coralie", "bowl", "shop_goods")],
              "npc:lune": [offer("npc:lune", "tea", "drink"), offer("npc:lune", "gin", "drink")]}
    document = {"simulation_state": {"world_model": {"offers": offers}}}
    scene = SceneView((*SCENE.entities, *(SceneEntity(who, "person", (name,), here=who == "npc:hild") for who, name in (
        ("npc:hild", "Hild Tarrant"), ("npc:coralie", "Coralie Ibanez"), ("npc:lune", "Lune Vey"))),
        *(SceneEntity(row["offer_id"], "offer", (row["label"],), here=True) for rows in offers.values() for row in rows)))
    for line, target, seller in (
            ("I buy a bowl of whatever is hot from Coralie Ibanez and eat.", "npc:coralie:soup", "npc:coralie"),
            ("I buy something hot from Lune Vey.", None, "npc:lune"),
            ("I buy supplies from Hild Tarrant.", None, "npc:hild"),  # nothing named: what she sells, and no coin spent
            ("I buy a broth and some supplies for the road from Hild Tarrant.", "npc:hild:broth", None),
            ("I buy a broth from the stall, and one for Coralie Ibanez.", "npc:hild:broth", None)):
        _gateway(monkeypatch, json.dumps({"readings": [{"family": "buy", "target_id": "npc:hild:broth", "confidence": 0.6}]}))
        reading = intent.read_with_model(document, scene, line).reading
        assert (reading.family, reading.target_id, reading.second_target_id) == ("buy", target, seller), line


def test_who_could_mend_a_broken_ride_is_asked_of_the_game(monkeypatch) -> None:
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.corrections import whereabouts

    _gateway(monkeypatch, '{"readings": [{"family": "look", "confidence": 0.7, "asks": true}]}')
    monkeypatch.setattr(whereabouts, "asks_who_mends", lambda simulation, text: "mend" in text)
    assert intent.read_with_model({}, SCENE, "Who around here could mend my bike?").reading.reason == "asks_who_mends"
    _gateway(monkeypatch, '{"readings": [{"family": "look", "confidence": 0.7, "asks": true}]}')
    assert intent.read_with_model({}, SCENE, "Bran, who could mend my bike?").reading.reason != "asks_who_mends"


def test_where_a_place_elsewhere_is_is_told_not_tried(monkeypatch) -> None:
    """The Vesper-9 playthrough: "Where is the certificate booth?", a place a quest had named, came to nothing."""
    from app.apps.rpg.session.turn import intent

    def read(line: str, family: str = "look") -> tuple[str, str]:
        _gateway(monkeypatch, '{"readings": [{"family": "%s", "target_id": "loc:mill", "confidence": 0.9, "asks": true}]}' % family)
        reading = intent.read_with_model({}, SCENE, line).reading
        return (reading.reason, reading.target_id or "") if reading is not None else ("", "")

    for line in ("Where is the Old Mill?", "How far is the Old Mill?", "How do I get to the Old Mill?", "Which way is the Old Mill?"):
        assert read(line) == ("asks_the_way", "loc:mill"), line
    assert read("How long will it take to walk to the Old Mill?", "move") == ("asks_the_way", "loc:mill")
    for line in ("What is the Old Mill like?", "Bran, where is the Old Mill?"):  # no way asked, or asked of someone
        assert read(line)[0] != "asks_the_way", line


KADE = SceneEntity("npc:kade", "person", ("Dr. Selene Kade", "Selene"))
VALE = SceneEntity("npc:vale", "person", ("Inspector Nadi Vale", "Nadi"))


def test_a_titled_person_is_called_by_title_and_surname_or_by_full_name_without_the_title() -> None:
    """The intent gate: "Nadi Vale, ..." and "Dr. Kade, ...", with both elsewhere, were answered by whoever was there."""
    scene = SceneView((*SCENE.entities, KADE, VALE))
    for line in ("Dr. Kade, can you look at this?", "Selene Kade, can you look at this?", "Dr. Selene Kade, a word?",
                 "I ask Dr. Kade about the pumps", "I tell Kade what I saw"):
        assert put_to_away(scene, line) == "npc:kade", line
    assert put_to_away(scene, "Inspector Vale, what's the news?") == put_to_away(scene, "Nadi Vale, a word") == "npc:vale"
    assert put_to_away(scene, "Bran, where is Dr. Kade?") == put_to_away(scene, "I ask Bran about Dr. Kade") == ""
    here = SceneView((*SCENE.entities, replace(KADE, here=True)))
    assert put_to_here(here, "I ask Dr. Kade what she makes of the crowd today.") == "npc:kade"
    assert put_to_here(scene, "I ask Dr. Kade what she makes of it") == put_to_here(here, "I ask about Dr. Kade") == ""
    assert put_to_away(here, "Dr. Kade, a word?") == "" and called(here, "Dr. Kade, a word?") == "npc:kade"
    twins = SceneView((KADE, SceneEntity("npc:other", "person", ("Dr. Orin Kade",))))
    assert put_to_away(twins, "Dr. Kade, a word?") == ""  # two of that name


def test_what_is_given_to_someone_elsewhere_is_not_handed_to_whoever_is_here(monkeypatch) -> None:
    """The intent gate: "give my cloak to Dr. Selene Kade", with her across the city, gave it to the one person there."""
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, KADE, SceneEntity("item:cloak", "item", ("Cloak",), here=True)))
    give = '{"readings": [{"family": "give", "target_id": "item:cloak", "confidence": 0.9}]}'
    for line in ("give my cloak to Dr. Selene Kade", "I hand Kade the cloak", "I offer the cloak to Dr. Kade"):
        _gateway(monkeypatch, give)
        read = intent.read_with_model({}, scene, line).reading
        assert read is not None and (read.family, read.second_target_id) == ("give", "npc:kade"), line
    assert given_to_away(scene, "I give the cloak to Bran") == given_to_away(scene, "I give Kade's cloak to Bran") == ""
    _gateway(monkeypatch, give)
    read = intent.read_with_model({}, scene, "I give the cloak away").reading
    assert read is not None and not read.second_target_id


def test_what_a_quest_of_the_heros_is_about_is_read_from_the_log(monkeypatch) -> None:
    """The intent gate: "remind me what First Night in Aurelia is about" was rolled as lore, and lore practised."""
    from app.apps.rpg.session.turn import intent

    recall = ('{"readings": [{"family": "check", "target_id": "", "check": "recall_lore", "confidence": 0.9}]}',) * 3
    quest = SceneEntity("quest:first", "quest", ("First Night in Aurelia",), here=True)
    line = "remind me what First Night in Aurelia is about"
    _gateway(monkeypatch, *recall)
    read = intent.read_with_model({}, SceneView((*SCENE.entities, quest)), line).reading
    assert read is not None and (read.family, read.slots.status) == ("status", ("quests",))
    _gateway(monkeypatch, *recall)  # one the hero has not got is still theirs to recall
    read = intent.read_with_model({}, SceneView((*SCENE.entities, replace(quest, here=False))), line).reading
    assert read is None or read.family != "status"


def test_a_ware_bought_by_its_own_name_is_not_asked_whose(monkeypatch) -> None:
    """The Vesper-9 playthrough: "I buy three plain meals from the Provisions stall and we eat them." was asked back
    which of the meals sold here was meant; and "the" in it named "The challenger", elsewhere, whom it looked for."""
    from app.apps.rpg.foundation.state.people import called as goes_by
    from app.apps.rpg.session.turn import intent

    assert (goes_by("The challenger"), goes_by("Dr. Selene Kade")) == ("The challenger", "Selene")
    scene = SceneView((*SCENE.entities,
                       SceneEntity("npc:challenger", "person", ("The challenger", goes_by("The challenger"))),
                       SceneEntity("offer:eel", "offer", ("Fried eel", "a meal"), here=True),
                       SceneEntity("offer:plain", "offer", ("A plain meal", "a meal"), here=True)))
    _gateway(monkeypatch, *['{"readings": [], "question": "Which seller do you mean?"}'] * 8)
    line = "I buy three plain meals from the Provisions stall and we eat them."
    read = intent.read_with_model({}, scene, line).reading
    assert (read.family, read.target_id, read.slots.quantity) == ("buy", "offer:plain", 3)
    assert intent.read_with_model({}, scene, "We eat another meal together.").question == "Which seller do you mean?"
    assert intent.read_with_model({}, scene, "I buy a fried eel.").reading.target_id == "offer:eel"
    # Read as a purchase of another meal here ("dry bread"), the ware the line names is the one bought.
    _gateway(monkeypatch, *['{"readings": [{"family": "buy", "target_id": "offer:eel", "confidence": 0.5}]}'] * 8)
    read = intent.read_with_model({}, scene, line).reading
    assert (read.family, read.target_id, read.slots.quantity) == ("buy", "offer:plain", 3)
    # A dish nobody sells by that name is the one ware with its word (the Hollowmere playtest), or stays as it was read.
    _gateway(monkeypatch, *['{"readings": [{"family": "buy", "target_id": "offer:plain", "confidence": 0.5, "slots": {"quantity": 2}}]}'] * 8)
    for said, ware in (("I buy two bowls of eel stew and give one to Bran", "offer:eel"), ("I buy two bowls of soup", "offer:plain"),
                       ("I buy two meals to go with the eel", "offer:plain")):
        read = intent.read_with_model({}, scene, said).reading
        assert (read.target_id, read.slots.quantity) == (ware, 2), said
    # A ware named in the line's other half is not what it buys: it bought a second waterskin.
    assert intent.read_with_model({}, scene, "I buy a plain bowl and refill my fried eel").reading.target_id == "offer:plain"


def test_what_comes_next_for_the_hero_is_told_by_the_sheet(monkeypatch) -> None:
    """The Hollowmere playthrough: "What can I learn next?" was answered by the companion spoken to last."""
    from app.apps.rpg.session.turn import intent

    said = '{"readings": [{"family": "talk", "target_id": "npc:bran", "confidence": 0.8, "asks": true}]}'
    for line, family in (("What can I learn next?", "status"), ("What can I spend my points on?", "status"),
                         ("Bran, what can I learn next?", "talk"), ("What can I learn from you?", "talk")):
        _gateway(monkeypatch, *[said] * 3)
        read = intent.read_with_model({}, SCENE, line).reading
        assert read is not None and read.family == family, line

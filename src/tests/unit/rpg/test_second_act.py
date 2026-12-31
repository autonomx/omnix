"""Two wares bought in one line: the turn buys the first, and the second is named as not done yet
(``session/turn/second_act.py``; the marks a model makes itself are in ``playthrough/test_lines_left_over.py``)."""
from __future__ import annotations

import json

import pytest

from app.apps.rpg.foundation.state.changes import ItemAdded, MemberNeedsChanged, NeedsChanged, QuestStepCompleted
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn.intent_line import ModelReading
from app.apps.rpg.session.turn.planning import PlannedAction, StillToDo
from app.apps.rpg.session.turn.second_act import still_left, with_second

SCENE = SceneView((SceneEntity("npc:iven", "person", ("Iven",), here=True),
                   SceneEntity("iven:meal", "offer", ("a hot meal",), here=True),
                   SceneEntity("iven:drink", "offer", ("a drink",), here=True),
                   SceneEntity("stall:meal", "offer", ("a hot meal",), here=True)))
MEAL = IntentCandidate(family="buy", target_id="iven:meal", target_kind="offer", confidence=0.9, reason="model_reading",
                        slots=ReadingSlots())
DRINK = IntentCandidate(family="buy", target_id="iven:drink", target_kind="offer", confidence=0.7, reason="model_reading",
                        slots=ReadingSlots())


def _raw(*targets: str, sure: float = 0.7) -> str:
    return json.dumps({"readings": [{"family": "buy", "target_id": target, "confidence": 0.9 if not index else sure}
                                    for index, target in enumerate(targets)], "then": {}})


def test_the_second_ware_of_an_order_is_not_dropped() -> None:
    line = "I buy a hot meal and a drink from Iven."
    decided = with_second(ModelReading(reading=MEAL), _raw("iven:meal", "iven:drink"), SCENE, line)
    assert decided.reading == MEAL and decided.then is not None and decided.then.target_id == "iven:drink"
    assert "drink" in decided.then_said
    asked = with_second(ModelReading(between=(MEAL, DRINK)), _raw("iven:meal", "iven:drink"), SCENE, line)
    assert asked.reading is not None and asked.reading.target_id == "iven:meal"  # no choice between them was offered
    assert asked.then is not None and asked.then.target_id == "iven:drink"


def test_two_wares_read_with_half_the_sureness_each_are_two_wares() -> None:
    raw = json.dumps({"readings": [{"family": "buy", "target_id": one, "confidence": 0.5} for one in ("iven:meal", "iven:drink")]})
    decided = with_second(ModelReading(reading=MEAL), raw, SCENE, "I buy a hot meal and a drink from Iven.")
    assert decided.then is not None and decided.then.target_id == "iven:drink"


def test_two_wares_read_with_unlike_sureness_are_two_wares() -> None:
    """"I order a hot meal and a drink from Iven Vosk.": 0.6 and 0.5, and nothing was said of the drink."""
    raw = json.dumps({"readings": [{"family": "buy", "target_id": one, "confidence": sure}
                                   for one, sure in (("iven:meal", 0.6), ("iven:drink", 0.5))]})
    decided = with_second(ModelReading(reading=MEAL), raw, SCENE, "I order a hot meal and a drink from Iven.")
    assert decided.then is not None and decided.then.target_id == "iven:drink"


def test_two_marks_are_kept_in_the_lines_order_and_no_more() -> None:
    """Q-1131: "I buy a hot meal, look at the drink, ask Iven how he fares and wait" keeps the next two."""
    def mark(family: str, said: str, target: str = "", sure: float = 0.9) -> dict:
        return {"family": family, "target_id": target, "said": said, "confidence": sure}

    line = "I buy a hot meal, talk to Iven, buy a drink and wait an hour."
    raw = json.dumps({"readings": [{"family": "buy", "target_id": "iven:meal", "confidence": 0.9}], "then": [
        mark("talk", "talk to Iven", "npc:iven"), mark("buy", "buy a drink", "iven:drink"), mark("wait", "wait an hour")]})
    assert [act.said for act in with_second(ModelReading(reading=MEAL), raw, SCENE, line).left] == ["talk to Iven", "buy a drink"]
    unsure = json.dumps({"readings": [{"family": "buy", "target_id": "iven:meal", "confidence": 0.9}], "then": [
        mark("talk", "talk to Iven", "npc:iven", 0.3), mark("wait", "wait an hour"), mark("talk", "talk to Iven", "npc:iven")]})
    assert [act.said for act in with_second(ModelReading(reading=MEAL), unsure, SCENE, line).left] == ["wait an hour", "talk to Iven"]
    twice = json.dumps({"readings": [{"family": "buy", "target_id": "iven:meal", "confidence": 0.9}], "then": [
        mark("talk", "talk to Iven", "npc:iven"), mark("buy", "buy a hot meal", "iven:meal")]})
    assert [act.said for act in with_second(ModelReading(reading=MEAL), twice, SCENE, line).left] == ["talk to Iven"]


def test_words_the_model_puts_among_the_slots_are_still_the_lines_own() -> None:
    """The month in Hollowmere: settling a count was told as "deal with what is on the road", a road with nobody on it."""
    line = "I buy a hot meal and settle the count with the clerk."
    raw = json.dumps({"readings": [{"family": "buy", "target_id": "iven:meal", "confidence": 0.9}], "then": [
        {"family": "wayside", "target_id": "", "confidence": 0.6, "slots": {"said": "settle the count with the clerk"}}]})
    left, = with_second(ModelReading(reading=MEAL), raw, SCENE, line).left
    assert (left.said, left.reading) == ("settle the count with the clerk", None)  # read anew when it is pressed


def test_the_third_ware_of_an_order_is_kept_too() -> None:
    scene = SceneView((*SCENE.entities, SceneEntity("iven:loaf", "offer", ("a loaf of rye",), here=True)))
    decided = with_second(ModelReading(reading=MEAL), _raw("iven:meal", "iven:drink"), scene,
                          "I buy a hot meal, a drink and a loaf of rye from Iven.")
    assert [act.reading.target_id for act in decided.left if act.reading] == ["iven:drink", "iven:loaf"]


def test_two_things_said_to_one_person_are_one_talk() -> None:
    """The reply to "I hug Iven and ask how he fares" was his answer, and "Not done yet: ask how he fares" beside it."""
    talk = {"family": "talk", "target_id": "npc:iven", "confidence": 0.9}
    raw = json.dumps({"readings": [talk], "then": {**talk, "said": "ask how he fares"}})
    first = IntentCandidate(family="talk", target_id="npc:iven", target_kind="person", confidence=0.9,
                            reason="model_reading", slots=ReadingSlots())
    assert with_second(ModelReading(reading=first), raw, SCENE, "I hug Iven and ask how he fares.").then is None


def test_the_second_ware_is_found_when_only_the_first_was_read() -> None:
    """The playtest's turn: the model read "a hot meal and a drink" as the meal alone."""
    decided = with_second(ModelReading(reading=MEAL), _raw("iven:meal"), SCENE, "I buy a hot meal and a drink from Iven.")
    assert decided.reading == MEAL and decided.then is not None and decided.then.target_id == "iven:drink"


def test_the_second_ware_is_found_by_the_end_of_its_name_though_the_line_eats_and_drinks_them() -> None:
    """The Hollowmere playtest: the ale of "a stew and an ale" was dropped, for the model marked the eating instead."""
    scene = SceneView((SceneEntity("cup:stew", "offer", ("Mutton stew",), here=True),
                       SceneEntity("cup:ale", "offer", ("Small ale",), here=True)))
    stew = IntentCandidate(family="buy", target_id="cup:stew", target_kind="offer", confidence=0.9, reason="model_reading",
                           slots=ReadingSlots())
    raw = json.dumps({"readings": [{"family": "buy", "target_id": "cup:stew", "confidence": 0.9}],
                      "then": {"family": "use_item", "target_id": "cup:stew", "confidence": 0.6, "said": "eat and drink them"}})
    decided = with_second(ModelReading(reading=stew), raw, scene, "I order a stew and an ale, and eat and drink them.")
    assert decided.reading == stew and decided.then is not None and decided.then.target_id == "cup:ale"
    alone = with_second(ModelReading(reading=stew), raw, scene, "I order a stew, and eat and drink them.")
    assert alone.then is None or alone.then.target_id != "cup:ale"


@pytest.mark.parametrize(("said", "eased", "left"), [
    ("drink it", {"thirst": -10}, []), ("eat it", {"hunger": -10, "food_id": "stew"}, []),
    ("drink it", {"thirst": 1}, ["drink it"]),
])
def test_what_a_counter_serves_is_eaten_and_drunk_there(said: str, eased: dict, left: list[str]) -> None:
    planned = PlannedAction(mechanic="trade", left=(StillToDo(said=said),))
    assert [act.said for act in still_left({}, planned, refused=False, applied=[NeedsChanged(**eased)])] == left


@pytest.mark.parametrize(("said", "gear", "target"), [
    ("take it in hand", ["axe@6"], "axe@6"), ("put them on", ["boots@6"], "boots@6"), ("wear it", ["a@1", "b@1"], None),
    ("take it to Corin", ["axe@6"], None),
])
def test_what_is_bought_to_be_worn_is_offered_as_that_very_thing(said: str, gear: list[str], target: str | None) -> None:
    """The month in Hollowmere: "I buy the hand axe and take it in hand" left words nothing could be found for."""
    planned = PlannedAction(mechanic="trade", left=(StillToDo(said=said),))
    applied = [ItemAdded(item_id=item, name="a thing", gear={"slot": "main"}) for item in gear]
    act, = still_left({}, planned, refused=False, applied=applied)
    assert (act.action.get("family"), act.action.get("target_id")) == (("equip", target) if target else (None, None))
    assert still_left({}, planned, refused=True, applied=[])[0].action == {}


def test_a_thing_picked_up_to_be_put_on_is_offered_to_be_put_on() -> None:
    scene = SceneView((SceneEntity("i:hood", "item", ("Ash-Gauze Hood",), here=True),))
    raw = json.dumps({"readings": [{"family": "equip", "target_id": "i:hood", "confidence": 0.9}], "then": {}})
    taken = IntentCandidate(family="take", target_id="i:hood", target_kind="item", confidence=0.9, reason="model_reading",
                            slots=ReadingSlots())
    decided = with_second(ModelReading(reading=taken), raw, scene, "I take the Ash-Gauze Hood and put it on.")
    assert decided.reading == taken and decided.then is not None
    assert (decided.then.family, decided.then.target_id) == ("equip", "i:hood") and decided.then_said == "put it on"
    stolen = raw.replace("equip", "steal")  # nobody's, so taken: the theft it was read as is not left to do
    assert with_second(ModelReading(reading=taken), stolen, scene, "I take the hood off the shelf.").then is None


@pytest.mark.parametrize(("line", "raw"), [
    ("I buy a hot meal and sit by the drink barrels.", _raw("iven:meal")),  # a word in passing
    ("I buy a hot meal, a plain one.", _raw("iven:meal")),
    ("I buy a hot meal or a drink.", _raw("iven:meal", "iven:drink")),  # a choice
    ("I buy a hot meal and eat it.", _raw("iven:meal", "iven:drink")),  # the other isn't named
    ("I buy a hot meal and sit down.", _raw("iven:meal", "stall:meal")),  # one ware, two counters
    ("I buy a hot meal and a drink.", _raw("iven:meal", "iven:drink", sure=0.4)),
])
def test_what_is_no_second_ware(line: str, raw: str) -> None:
    decided = ModelReading(reading=MEAL)
    assert with_second(decided, raw, SCENE, line) is decided


def test_drinking_where_the_skin_is_filled_is_no_second_act() -> None:
    from app.apps.rpg.session.turn.second_act import left_of

    fill, drink = (IntentCandidate(family="provision", confidence=0.9, reason="model_reading", slots=ReadingSlots(provision=how))
                   for how in ("fill", "forage_water"))
    assert left_of(fill, fill, drink) is None
    assert left_of(drink, drink, fill) is None  # "I drink my fill of the water here and top up both waterskins"
    # and read as the waterskin put to use, by its word
    scene = SceneView((SceneEntity("item:waterskin", "item", ("Waterskin",), here=True),))
    decided = ModelReading(reading=fill)
    for said, left in (("drink", False), ("drink my fill", False), ("drink a cup of ale", True)):
        raw = json.dumps({"readings": [{"family": "provision", "confidence": 0.95, "slots": {"provision": "fill"}}],
                          "then": {"family": "use_item", "target_id": "item:waterskin", "confidence": 0.7, "said": said}})
        assert (with_second(decided, raw, scene, f"I fill my waterskin and {said}.").then is not None) is left, said


@pytest.mark.parametrize(("said", "left"), [
    ("hand the other to Ysolde", []), ("share it with Ysolde", []),
    ("give the coin to Hask", ["give the coin to Hask"]),
])
def test_what_a_companion_ate_at_the_counter_is_not_offered_to_be_handed_over(said: str, left: list[str]) -> None:
    """The Hollowmere playtest: two bowls were bought and both eaten, and handing her hers was "not done yet"."""
    planned = PlannedAction(mechanic="trade", left=(StillToDo(said=said),))
    document = {"simulation_state": {"world_model": {"npcs": {"npc:y": {"name": "Ysolde Marrowhand"}}}}}
    acts = still_left(document, planned, refused=False, applied=[
        NeedsChanged(hunger=-10, food_id="stew"), MemberNeedsChanged(npc_id="npc:y", hunger=-10)])
    assert [act.said for act in acts] == left


def test_what_a_quests_step_did_on_arrival_is_not_left_to_do() -> None:
    """The Hollowmere month: coming to the raft read the seal-book, told whole, and reading it was "not done yet"."""
    ways = [{"label": "read the seal-book on the Ledger Raft"}, {"label": "press Netta Crowl on the fee"}]
    document = {"simulation_state": {"quest_state": {"quests": [
        {"quest_id": "q:seal", "steps": [{"any_of": ways}, {"label": "take the seal-book to Ysolde"}]}]}}}
    for said, branch, left in (("read the seal-book", 0, []), ("read the seal-book", 1, ["read the seal-book"]),
                               ("ask Netta about the fee", 0, ["ask Netta about the fee"]), ("read", 0, ["read"])):
        planned = PlannedAction(mechanic="travel", target_id="raft", left=(StillToDo(said=said),))
        step = QuestStepCompleted(quest_id="q:seal", stage=1, branch=branch)
        assert [act.said for act in still_left(document, planned, refused=False, applied=[step])] == left, (said, branch)


def test_what_a_gift_settled_is_not_left_to_be_asked() -> None:
    """The Hollowmere playtest: the seal-clerk read the copy-book and called the cart back, and asking her to was left."""
    step = QuestStepCompleted(quest_id="quest:cart", stage=4)
    for to, applied, left in (("npc:o", [step], []), ("npc:p", [step], ["ask her"]), ("npc:o", [], ["ask her"])):
        planned = PlannedAction(mechanic="give", target_id="item:book", second_target_id="npc:o",
                                left=(StillToDo(said="ask her", action={"family": "talk", "target_id": to}),))
        assert [act.said for act in still_left({}, planned, refused=False, applied=applied)] == left, (to, applied)


def test_coin_handed_over_with_a_word_changes_hands() -> None:
    """The Hollowmere playtest: "I apologise to Kerrow for the purse and give him six copper back" was a talk; he
    slid the coins into his pocket, and they were still in the hero's purse."""
    scene = SceneView((*SCENE.entities, SceneEntity("npc:oriel", "person", ("Oriel",), here=True),
                       SceneEntity("item:bread", "item", ("a loaf of bread",), here=True)))
    coins = {"family": "lend", "target_id": "npc:iven", "confidence": 0.9, "slots": {"finance": "give", "money": "6 copper"}}
    bread = {"family": "give", "target_id": "item:bread", "second_target_id": "npc:iven", "confidence": 0.9}

    def read(line: str, then: dict, said: str, **slots: object) -> ModelReading:
        first = IntentCandidate(family="talk", target_id="npc:iven", target_kind="person", confidence=0.9,
                                reason="model_reading", slots=ReadingSlots(**slots))
        raw = json.dumps({"readings": [{"family": "talk", "target_id": "npc:iven", "confidence": 0.9}], "then": {**then, "said": said}})
        return with_second(ModelReading(reading=first), raw, scene, line)

    paid = read("I apologise to Iven and give him six copper back", coins, "give him six copper back")
    assert paid.reading and (paid.reading.family, paid.reading.slots.money) == ("lend", "6 copper")
    assert paid.then is None and not paid.then_said
    given = read("I thank Iven and give him the bread", bread, "give him the bread")
    assert given.reading and (given.reading.family, given.reading.second_target_id) == ("give", "npc:iven")
    # What is asked is answered first, and what goes to somebody else is an act of its own.
    asked = read("I ask Iven about the well and give him six copper", coins, "give him six copper", topics=("well",))
    other = read("I thank Iven and give Oriel six copper", {**coins, "target_id": "npc:oriel"}, "give Oriel six copper")
    for one in (asked, other):
        assert one.reading and one.reading.family == "talk" and one.then and one.then.family == "lend"


def test_someone_away_is_told_with_the_road_to_them() -> None:
    """The Hollowmere playtest: "I go to find Maren" was told only where she is."""
    from app.apps.rpg.session.turn.acts.play import not_here

    simulation = {"player_state": {"location_id": "loc:inn"}, "present_npc_state": {"present_npc_ids": []},
                  "world_model": {"npcs": {"npc:maren": {"name": "Maren", "location_id": "loc:stair"}},
                                  "locations": {"loc:inn": {"name": "The Inn"}, "loc:stair": {"name": "The Stair"}},
                                  "routines": [{"npc_id": "npc:maren", "location_id": "loc:stair", "activity": "ferrying",
                                                "start_minute": 0, "end_minute": 1440}]}}
    away = not_here({"simulation_state": simulation}, simulation, "npc:maren")
    assert away is not None and away.refused and "The Stair" in away.lines[0]
    assert [(row.label, row.action) for row in away.choices] == [("Go to The Stair", {"family": "move", "target_id": "loc:stair"})]
    fighting = {**simulation, "combat_state": {"active": True}}
    assert not_here({"simulation_state": fighting}, fighting, "npc:maren").choices == ()


THINGS = SceneView((SceneEntity("npc:iven", "person", ("Iven",), here=True),
                    SceneEntity("it:book", "item", ("Weigh-Yard Copy-Book",), here=True),
                    SceneEntity("it:gears", "item", ("Tally-Seal Revenant Gears",), here=True)))


@pytest.mark.parametrize("family, slots, line, said", [
    ("own", {"holding": "store"}, "I put my copy-book and the tally-seal gears away in my room", "I put the Tally-Seal Revenant Gears away"),
    ("drop", {}, "I drop the copy-book and my revenant gears", "I drop the Tally-Seal Revenant Gears"),
])
def test_the_second_of_two_things_put_away_is_not_dropped(family: str, slots: dict[str, str], line: str, said: str) -> None:
    """The copy-book was left at the room, and nothing was said of the gears."""
    raw = json.dumps({"readings": [{"family": family, "target_id": "it:book", "confidence": 0.8, "slots": slots}], "then": {}})
    first = IntentCandidate(family=family, target_id="it:book", target_kind="item", confidence=0.8, reason="model_reading",
                            slots=ReadingSlots(**slots))
    decided = with_second(ModelReading(reading=first), raw, THINGS, line)
    assert decided.reading == first and decided.then is not None and decided.then.target_id == "it:gears"
    assert decided.then_said == said and decided.then.slots.holding == slots.get("holding", "")
    one = with_second(ModelReading(reading=first), raw, THINGS, "I put my copy-book away and go to bed")
    assert one.then is None


@pytest.mark.parametrize(("line", "many"), [
    ("I buy a hot meal and a drink from Iven for the three of us.", 3),
    ("I buy each of us a hot meal and a drink.", 3),
    ("I buy three hot meals and a drink from Iven.", None),  # one drink, as it says
])
def test_what_is_bought_for_the_company_is_bought_for_all_of_it(line: str, many: int | None) -> None:
    """The three were fed, and what was left of the order was one drink."""
    raw = json.dumps({"readings": [{"family": "buy", "target_id": "iven:meal", "confidence": 0.9, "slots": {"quantity": 3}}],
                      "then": {}})
    decided = with_second(ModelReading(reading=MEAL), raw, SCENE, line)
    assert decided.then is not None and decided.then.target_id == "iven:drink" and decided.then.slots.quantity == many
    assert decided.then_said == ("I buy a drink, 3 in all" if many else "I buy a drink")


def test_going_home_in_the_town_the_home_is_in_leaves_what_is_done_there(monkeypatch) -> None:
    """The Hollowmere playtest: "We go home and I sleep until morning" knew of no such place, and no night was slept."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.session.turn import second_act
    from app.apps.rpg.session.turn.corrections import whereabouts
    from app.apps.rpg.session.turn.intent_line import Line

    sleeps = {"family": "rest", "confidence": 0.8, "slots": {"rest": True, "until_hour": 7}}
    raw = json.dumps({"readings": [{"family": "move", "confidence": 0.4}], "then": sleeps})
    for where in (second_act, whereabouts):
        monkeypatch.setattr(where, "home_market", lambda simulation: "place:row")
    monkeypatch.setattr(market_trade, "market_name", lambda simulation, market: "the Row")

    def left(text: str) -> list[dict]:
        return json.loads(second_act.home_already(raw, {}, SCENE, text))["readings"]

    def asked() -> str:
        found = whereabouts.already_home.apply(Line({}, {}, SCENE, "I go home", [], [], [], about="move"))
        return found.question if found else ""

    monkeypatch.setattr(market_trade, "market_here", lambda simulation: "place:row")
    assert left("We go home and I sleep until morning") == [sleeps] and "home already" in asked()
    assert left("I go to the mill and sleep")[0]["family"] == "move"  # no word of home
    monkeypatch.setattr(market_trade, "market_here", lambda simulation: "place:mill")
    assert left("We go home and I sleep until morning")[0]["family"] == "move" and not asked()


def test_what_a_step_wants_known_asked_of_somebody_here_is_the_try_it_takes() -> None:
    """The Hollowmere month: Tessa and Brannick answered in turn, and the step stayed open without a word."""
    from app.apps.rpg.session.turn.intent_quests import learnt_by_step

    step = "Learn which buyers want to wake the god and which want to finish it"
    ways = [{"all_of": [{"reach": "loc:skull"}, {"check": "search"}]},
            {"all_of": [{"reach": "loc:skull"}, {"check": "persuade", "about": [step]}]}]
    simulation = {"player_state": {"location_id": "loc:skull"}, "quest_state": {"quests": [
        {"quest_id": "quest:stamp", "title": "The Stamp", "status": "active", "progress": {"stage": 0},
         "steps": [{"id": "s1", "summary": step, "any_of": ways}]}]}}
    scene = SceneView((SceneEntity("npc:tessa", "person", ("Tessa",), here=True), SceneEntity("npc:far", "person", ("Far",))))

    def read(text: str, who: str = "npc:tessa", family: str = "talk") -> IntentCandidate | None:
        return learnt_by_step(IntentCandidate(family=family, target_id=who, target_kind="person"), scene, text, simulation)

    line = "I ask Tessa which buyers want to wake the god and which want it finished"
    asked = read(line)
    assert asked and (asked.family, asked.target_id, asked.reason) == ("check", "npc:tessa", "check:persuade")
    assert asked.slots.topics == ("quest:stamp",)
    assert read(line, "npc:far") is None and read(line, family="look") is None
    # a persuading the model read of it, and not that it is for this quest, is for it; one for another quest stays that
    persuading = IntentCandidate(family="check", target_id="npc:tessa", target_kind="person", reason="check:persuade",
                                 slots=ReadingSlots(topics=("goal:tessa",)))
    tried = learnt_by_step(persuading, scene, line, simulation)
    assert tried and tried.slots.topics == ("quest:stamp",)
    assert learnt_by_step(persuading, scene, "I ask Tessa to lend me her coat", simulation) is None
    assert read("I ask Tessa about the god") is None and read("I ask Tessa who the buyers are") is None
    simulation["player_state"]["location_id"] = "loc:elsewhere"
    assert read(line) is None


def test_a_course_a_step_has_the_hero_decide_on_said_as_taken_is_its_try() -> None:
    """The Hollowmere month: "I decide to shut the Cutters down" could not be made out at all."""
    from app.apps.rpg.session.turn.intent_quests import decided_by_step

    step = "Decide whether to shut down, buy from or ally with the Cutters"
    ways = [{"all_of": [{"reach": "loc:skull"}, {"check": check, "about": [step]}]} for check in ("recall_lore", "persuade")]
    simulation = {"player_state": {"location_id": "loc:skull"}, "quest_state": {"quests": [
        {"quest_id": "quest:stamp", "title": "The Stamp", "status": "active", "progress": {"stage": 0},
         "steps": [{"id": "s1", "summary": step, "any_of": ways}]}]}}
    scene = SceneView((SceneEntity("npc:tessa", "person", ("Tessa Hollowell", "Tessa"), here=True),))

    def read(text: str) -> tuple[str, str | None, tuple[str, ...]] | None:
        found = decided_by_step(scene, text, simulation)
        return found and (found.reason, found.target_id, found.slots.topics)

    assert read("I decide to shut the Cutters down") == ("check:recall_lore", None, ("quest:stamp",))
    assert read("I ally with the Cutters") == ("check:recall_lore", None, ("quest:stamp",))
    assert read("I tell Tessa I have decided to ally with the Cutters") == ("check:persuade", "npc:tessa", ("quest:stamp",))
    for other in ("Who are the Cutters?", "I decide", "I attack the Cutters", "I shut the door", "I buy a pick from the Cutters",
                  "Should I ally with the Cutters?"):
        assert read(other) is None, other
    assert read("I choose to shut down Tessa's Cutters: I tell everyone in the yard what they did, so it must end") == (
        "check:persuade", "npc:tessa", ("quest:stamp",))
    assert read("I choose to shut the door, and the Cutters stay out") is None
    simulation["quest_state"]["quests"][0]["steps"][0]["summary"] = "Shut the Cutters down"
    assert read("I shut the Cutters down") is None  # a deed the step names is no decision


def test_a_line_that_is_a_storys_way_in_its_own_words_does_the_step() -> None:
    """The Hollowmere playtest: "I sign the slate and ask Hesk about the boy", as the log words the way, was a harmless
    deed, and the step it answers stayed open."""
    from app.apps.rpg.session.turn.intent_quests import asked_by_step
    from app.apps.rpg.session.turn.second_act import left_of

    ways = [{"all_of": [{"reach": "loc:gate"}, {"talk": "npc:hesk", "about": ["boy"]}], "needs": "information",
             "label": "sign the slate and ask Hesk about the boy", "told": "He tells you."},
            {"all_of": [{"reach": "loc:gate"}, {"talk": "npc:ines", "about": ["names"]}], "needs": "information",
             "label": "sign the slate and ask Ines who wiped the names", "told": "She turns the slate."}]
    simulation = {"player_state": {"location_id": "loc:gate"}, "quest_state": {"quests": [
        {"quest_id": "quest:cure", "title": "The Cure", "story": True, "status": "active", "progress": {"stage": 0},
         "steps": [{"id": "s1", "summary": "A boy lies ill.", "any_of": ways}]}]}}
    scene = SceneView((SceneEntity("npc:hesk", "person", ("Hesk",), here=True), SceneEntity("npc:ines", "person", ("Ines",), here=True)))

    def read(text: str, **reading: str) -> IntentCandidate | None:
        return asked_by_step(IntentCandidate(**{"family": "attempt", **reading}), scene, text, simulation)

    boy, names = read("I sign the slate and ask Hesk about the boy"), read("I sign the slate, and ask Ines who wiped the names off it")
    assert boy and (boy.family, boy.target_id, boy.slots.step) == ("talk", "npc:hesk", "quest:cure|s1|0")
    assert names and (names.target_id, names.slots.step) == ("npc:ines", "quest:cure|s1|1")
    assert read("I sign the slate") is None and read("I wipe the slate clean") is None
    assert read("I sign the slate and ask Hesk about the boy", family="talk", target_id="npc:hesk").slots.step == boy.slots.step
    assert read("I sign the slate and ask Hesk about the boy", family="talk", target_id="npc:ines") is None
    searched = read("I sign the slate and ask Hesk about the boy", family="check", target_id="npc:hesk", reason="check:search")
    assert searched and (searched.family, searched.slots.step) == ("talk", boy.slots.step)
    # The reader took the asking for a second act: it is the same one.
    asked = IntentCandidate(family="talk", target_id="npc:hesk", target_kind="person")
    assert left_of(boy, IntentCandidate(family="attempt"), asked) is None


def test_the_sleep_after_a_bed_is_bought_is_not_dropped() -> None:
    """"I take a night's lodging from Vosk and sleep until I am rested" paid for the bed, and nothing was said of the
    sleep (the Hollowmere month)."""
    raw = json.dumps({"readings": [{"family": "buy", "target_id": "iven:meal", "confidence": 0.9},
                                   {"family": "rest", "target_id": "", "confidence": 0.5}], "then": []})
    line = "I take a night's lodging from Iven and sleep until I am rested"
    [left] = with_second(ModelReading(reading=MEAL), raw, SCENE, line).left
    assert left.said == "sleep until I am rested" and left.reading is not None and left.reading.family == "rest"
    assert not with_second(ModelReading(reading=MEAL), raw, SCENE, "I take a night's lodging from Iven").left


def test_who_is_paid_their_wage_is_not_left_to_be_asked_along() -> None:
    """"I pay Iven the wage he asks and he comes with me" is one act: whoever is hired comes."""
    paid = IntentCandidate(family="pay", target_id="ask:1", target_kind="ask", confidence=1.0)
    raw = json.dumps({"readings": [{"family": "lend", "target_id": "npc:iven", "confidence": 0.7, "slots": {"finance": "give"}}],
                      "then": [{"family": "party", "target_id": "npc:iven", "confidence": 0.8, "said": "he comes with me"}]})
    line = "I pay Iven the wage he asks and he comes with me"
    for kind, left in (("recruit", []), ("fact", ["he comes with me"])):
        simulation = {"npc_asks": {"ask:1": {"ask_id": "ask:1", "npc_id": "npc:iven", "kind": kind, "status": "open"}}}
        decided = with_second(ModelReading(reading=paid), raw, SCENE, line, simulation=simulation)
        assert [act.said for act in decided.left] == left, kind

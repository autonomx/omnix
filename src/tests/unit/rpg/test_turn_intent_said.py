"""A line that names somebody here is said to them, however unsure the reading is (the storytelling run of 2026-12-24,
docs/rpg/improvements-after-vesper-9.md, 5)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
from tests.unit.rpg.test_turn_intent import _gateway

JUNO, DELL = "npc:juno", "npc:dell"
DOCKS = SceneView((SceneEntity(JUNO, "person", ("Juno Rask", "Juno", "the union leader"), here=True),
                   SceneEntity(DELL, "person", ("Dell Lomax",), here=True),
                   SceneEntity("npc:vale", "person", ("Nadi Vale",), here=False)))


def _read(monkeypatch, answer: str, line: str, scene: SceneView = DOCKS):
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch, answer)
    return intent.read_with_model({}, scene, line)


@pytest.mark.parametrize("line, whom, trusted", [
    ("talk to Juno", JUNO, True), ("aks Juno Rask about identity credit", JUNO, True), ("I speak with Lomax", DELL, True),
    ("I say something to somebody", JUNO, False)])
def test_talk_with_somebody_the_line_names_is_trusted_however_unsure(monkeypatch, line: str, whom: str, trusted: bool) -> None:
    read = _read(monkeypatch, f'{{"readings": [{{"family": "talk", "target_id": "{whom}", "confidence": 0.3}}]}}', line)
    assert (read.reading is not None and (read.reading.family, read.reading.target_id) == ("talk", whom)) is trusted, read


def test_two_unsure_readings_are_not_made_one(monkeypatch) -> None:
    read = _read(monkeypatch, '{"readings": [{"family": "talk", "target_id": "npc:juno", "confidence": 0.3}, '
                              '{"family": "attack", "target_id": "npc:juno", "confidence": 0.3}]}', "I go for Juno")
    assert read.reading is None


def test_a_question_that_calls_somebody_is_theirs_and_a_wish_is_the_storytellers(monkeypatch) -> None:
    wish = '{"readings": [{"family": "status", "confidence": 0.8, "asks": %s, "slots": {"status": ["storyteller"]}}]}'
    asked = _read(monkeypatch, wish % "true", "Juno, who are you?").reading
    assert asked is not None and (asked.family, asked.target_id, asked.asks) == ("talk", JUNO, True)
    for line in ("make the narration shorter", "can you make the telling shorter?"):
        kept = _read(monkeypatch, wish % "false", line).reading
        assert kept is not None and (kept.family, kept.slots.status) == ("status", ("storyteller",)), line


def test_an_unsure_question_aimed_at_somebody_here_is_put_to_them_and_no_blow_falls(monkeypatch) -> None:
    unsure = '{"readings": [{"family": "attack", "target_id": "%s", "confidence": 0.3, "asks": true}]}'
    asked = _read(monkeypatch, unsure % JUNO, "what if I punched the union leader?").reading
    assert asked is not None and (asked.family, asked.target_id, asked.asks) == ("talk", JUNO, True)
    assert _read(monkeypatch, unsure % "npc:vale", "what if I punched somebody?").reading is None  # whom to ask isn't guessed


@pytest.mark.parametrize("role, called, not_called", [
    ("ore-sorter at the refinery yard", "the ore-sorter", "the yard"),
    ("lay brother of the quiet church", "the lay brother", "the church"),
    ("village guard captain", "the guard captain", "the village"),
    ("dipping and selling tallow candles", "", "the candles")])
def test_nobody_is_called_by_where_they_work_or_by_what_they_are_doing(role: str, called: str, not_called: str) -> None:
    """"I look for the sealed cart in the yard" was told that the ore-sorter at the refinery yard isn't here."""
    from app.apps.rpg.session.turn.scene import scene_view

    people = {"npc:hild": {"name": "Hild Mossgrave", "role": role}}
    names = next(row.names for row in scene_view({"npc_index": people}).entities if row.entity_id == "npc:hild")
    said = {name.casefold() for name in names}
    assert not_called not in said and (not called or called in said), names


@pytest.mark.parametrize(("line", "sure", "family"), [
    ("I work for the craftsmen.", 0.6, "work"), ("I\u2019ll go and work four hours for the brewers", 0.6, "work"),
    ("I work for the craftsmen.", 0.9, "talk"), ("I work for the brewers, and they pay me badly", 0.6, "talk")])
def test_the_work_said_alone_is_done_and_not_told_to_whoever_was_spoken_to(monkeypatch, line: str, sure: float, family: str) -> None:
    """The Hollowmere month: "I work for the craftsmen" was a remark to the last man spoken to."""
    read = _read(monkeypatch, '{"readings": [{"family": "talk", "target_id": "%s", "confidence": %s}]}' % (JUNO, sure), line).reading
    assert read is not None and read.family == family
    assert family == "talk" or read.slots.choice.startswith("workplace:")


@pytest.mark.parametrize(("line", "work"), [
    ("I look for work here", True), ("I'm looking for some paid work", True), ("I ask around for work", True),
    ("I look for Dell's work here", False)])
def test_looking_for_work_asks_who_takes_on_hands(monkeypatch, line: str, work: bool) -> None:
    """The Hollowmere month: it was refused as a quest nobody had offered."""
    read = _read(monkeypatch, '{"readings": [{"family": "quest", "confidence": 0.8}]}', line).reading
    assert (read is not None and (read.family, read.reason, read.asks) == ("work", "work_asked", True)) is work


@pytest.mark.parametrize(("line", "at", "hour"), [
    ("I sleep here until morning.", 23 * 60 + 5, None), ("I sleep until 6 in the morning.", 23 * 60 + 5, 6),
    ("I sleep rough until morning.", 3 * 60, 6), ("I sleep until morning.", 10 * 60, 6)])
def test_a_night_begun_late_until_morning_is_a_nights_sleep(monkeypatch, line: str, at: int, hour: int | None) -> None:
    """The Hollowmere month: at five past eleven it was refused, six o'clock being only seven hours away."""
    from app.apps.rpg.session.turn import intent

    _gateway(monkeypatch, '{"readings": [{"family": "rest", "confidence": 0.95, "slots": {"rest": "sleep", "until_hour": 6}}]}')
    simulation = {"environment": {"absolute_minutes": 6 * 1440 + at}}
    read = intent.read_with_model({"simulation_state": simulation}, DOCKS, line).reading
    assert read is not None and (read.family, read.slots.until_hour) == ("rest", hour)


def test_a_deed_in_the_words_of_what_a_quest_asks_here_is_the_watch_it_takes() -> None:
    """The Hollowmere month: "I keep the dawn vigil on the floor" was a gesture that nothing came of."""
    from app.apps.rpg.rules.intent.reading import (
        IntentCandidate,
        SceneEntity,
        SceneView,
    )
    from app.apps.rpg.session.turn.intent_quests import kept_by_step

    vigil = SceneEntity("quest:fork", "quest", ("The Fork",), here=True, checks=("search", "notice", "recall_lore"),
                        now="Keep three dawn vigils on the floors of the Rest and compare how the beat quickens.")

    def read(text: str, *quests: SceneEntity, family: str = "attempt") -> IntentCandidate | None:
        return kept_by_step(IntentCandidate(family=family), SceneView(entities=quests), text, {})

    said = read("I keep the dawn vigil on the floor.", vigil)
    assert said is not None and (said.family, said.reason, said.slots.topics) == ("check", "check:notice", ("quest:fork",))
    assert read("I sweep the floor at dawn.", vigil) is None
    assert read("I keep the dawn vigil on the floor.", vigil, family="wait") is None
    assert read("I keep the dawn vigil on the floor.", vigil, replace(vigil, entity_id="quest:other")) is None


def test_a_thing_that_is_not_here_is_searched_for_and_not_asked_back(monkeypatch) -> None:
    """The Hollowmere month: "I look for the sealed cart in the yard" was no look at a cart that isn't here, and nothing."""
    scene = SceneView((*DOCKS.entities, SceneEntity("item:cart", "item", ("Ribcage Reserve Cart",), here=False),
                       SceneEntity("item:chest", "item", ("Oak chest",), here=True)))
    answer = '{"readings": [{"family": "explore", "target_id": "%s", "confidence": 0.6}, ' \
             '{"family": "look", "target_id": "%s", "confidence": 0.3}]}'
    away = _read(monkeypatch, answer % ("item:cart", "item:cart"), "I look for the sealed cart in the yard", scene).reading
    assert away is not None and (away.family, away.reason, away.target_id) == ("check", "check:search", None)
    here = _read(monkeypatch, answer % ("item:chest", "item:chest"), "I search the oak chest", scene).reading
    assert here is not None and (here.family, here.reason, here.target_id) == ("check", "check:search", "item:chest")


@pytest.mark.parametrize("line, searched", [
    ("I look for the sealed cart in the yard", True), ("I look for a hand axe", False), ("I look for something to eat", False)])
def test_a_quests_thing_looked_for_is_no_look_at_a_stall(line: str, searched: bool) -> None:
    from app.apps.rpg.session.turn.corrections.rows import looks_for_the_quests_thing
    from app.apps.rpg.session.turn.intent_line import Line

    asks = "Shadow the sealed reserve cart and see it unsealed at the bread queues."
    scene = SceneView((*DOCKS.entities, SceneEntity("offer:axe", "offer", ("Hand Axe",), here=True),
                       SceneEntity("quest:bread", "quest", ("Bread Before the Carts",), here=True, now=asks, checks=("search",))))
    row = {"family": "look", "target_id": "offer:axe", "confidence": 0.3}
    changed = looks_for_the_quests_thing.apply(Line({}, {}, scene, line, [], [], [row], readings=[]))
    assert (changed is not None) is searched
    if changed:
        assert (changed[0]["family"], changed[0]["check"], changed[0]["target_id"]) == ("check", "search", "quest:bread")


@pytest.mark.parametrize("line, packed, eaten", [
    ("I eat a coarse ration", ("ration", "bread"), "item:ration"), ("I eat something", ("ration",), "item:ration"),
    ("I eat something", ("ration", "bread"), None), ("I eat an apple", ("ration",), None)])
def test_food_in_the_pack_is_eaten_and_not_asked_about(monkeypatch, line: str, packed: tuple[str, ...], eaten: str | None) -> None:
    """The Hollowmere month: "I eat a coarse ration" was answered with "Say which you eat", of one food."""
    from app.apps.rpg.session.turn import intent

    names = {"ration": "Coarse ration", "bread": "Dark bread"}
    pack = [{"item_id": f"item:{key}", "name": names[key], "quantity": 1, "category": "food"} for key in packed]
    simulation = {"player_state": {"inventory_state": {"items": pack}}}
    scene = SceneView(tuple(SceneEntity(f"item:{key}", "item", (names[key],), here=True) for key in packed))
    for answer in ('{"readings": [{"family": "food", "target_id": "item:ration", "confidence": 0.0}]}',
                   '{"readings": [{"family": "provision", "confidence": 0.9, "slots": {"provision": "eat"}}]}'):
        _gateway(monkeypatch, answer)
        read = intent.read_with_model({"simulation_state": simulation}, scene, line).reading
        assert read is not None and (read.family, read.target_id) == (
            ("use_item", eaten) if eaten else ("provision", None)), (answer, read)


def test_points_put_in_skills_the_world_has_not_are_answered_with_what_points_buy(monkeypatch) -> None:
    """The Hollowmere month: "as skills, abilities or attributes?" was asked back, with the people here to choose from."""
    asked = '{"readings": [], "question": "Which do you mean, as skills, abilities or attributes?", "question_about": "%s"}'
    read = _read(monkeypatch, asked % "grow", "I put my points in Persuasion, Insight, Survival and Lore").reading
    assert read is not None and (read.family, read.slots.status) == ("status", ("skills", "progress"))
    assert _read(monkeypatch, asked % "grow", "I grow in confidence").question


def test_a_search_of_a_place_elsewhere_sets_out_for_it(monkeypatch) -> None:
    """The Hollowmere month: "I search the cutter's shed past the far outskirts" was "I couldn't tell what you mean"."""
    scene = SceneView((*DOCKS.entities, SceneEntity("loc:far", "place", ("Far Outskirts",), here=True),
                       SceneEntity("loc:docks", "place", ("The Docks",))), place_id="loc:docks")
    answer = '{"readings": [{"family": "explore", "target_id": "%s", "confidence": 0.6}]}'
    there = _read(monkeypatch, answer % "loc:far", "I search the cutter's shed past the far outskirts", scene).reading
    assert there is not None and (there.family, there.target_id) == ("move", "loc:far")
    here = _read(monkeypatch, answer % "loc:docks", "I search the docks", scene).reading
    assert here is not None and here.family == "explore"
    for line in ("I look over toward the lighthouse", "I examine the lighthouse from here",
                 "I look over at the far outskirts", "I examine the far outskirts through my spyglass",
                 "I examine the far outskirts from the pier"):  # looked at, not gone to
        seen = _read(monkeypatch, answer % "loc:far", line, scene).reading
        assert seen is None or seen.family != "move", line
    unnamed = _read(monkeypatch, answer % "loc:far", "I look for what the forger left behind", scene).reading
    assert unnamed is not None and (unnamed.family, unnamed.target_id) == ("explore", None)


def test_clothing_looked_for_is_what_there_is_to_wear(monkeypatch) -> None:
    wares = '{"readings": [{"family": "status", "confidence": 0.7, "slots": {"status": ["wares"]}}]}'
    for line, topic in (("I look for warm clothing at the stalls", "clothes"), ("What warm clothes can I buy here?", "clothes"),
                        ("I look at what is on sale", "wares"), ("I look for the cloaked man", "wares"),
                        ("I search for a cloak", "clothes"), ("I look for a warm coat for Maren", "clothes"),
                        ("I look for a warm coat and a hat", "clothes"), ("I look for a coat I can buy", "clothes"),
                        ("I look for a cloak at the tailor's", "clothes"), ("I look for a coat among the dead traders", "wares"),
                        ("I look for a cloak and dagger man", "wares"), ("I look for a cloak and find the killer", "wares"),
                        # one cloak, somebody's, looked for: no question of what is for sale
                        ("I search for the cloak", "wares"), ("I look for the coat Maren lost", "wares"),
                        ("I hunt for a cloak under the altar", "wares")):
        read = _read(monkeypatch, wares, line).reading
        assert read is not None and read.slots.status == (topic,), line


def test_what_there_is_to_wear_says_what_it_keeps_out() -> None:
    from app.apps.rpg.rules.economy.wares import clothes_here

    def sold(*names: str) -> list[str]:
        offers = [{"offer_id": f"offer:{name}", "label": name, "service_kind": "shop_goods", "price": {"silver": 1}, "effects": {
            "items_added": [{"item_id": f"item:{name}", "name": name, "quantity": 1, "type": kind}]}}
            for name, kind in ((name, "food" if name == "Bread" else "clothing") for name in names)]
        world = {"locations": {"loc:town": {"name": "Town"}}, "offers": {"npc:ada": offers},
                 "providers": {"npc:ada": {"provider_id": "npc:ada", "provider_name": "Ada", "location_id": "loc:town", "stands": True}}}
        return clothes_here({"world_model": world, "player_state": {"location_id": "loc:town"}})

    assert sold("Travel Cloak", "Bread") == ["To wear: Travel Cloak (1 silver from Ada; keeps out the wet).",
                                             "None of it keeps out the cold."]
    assert sold("Fur Cloak") == ["To wear: Fur Cloak (1 silver from Ada; keeps out the cold and the wet)."]
    assert sold("Bread") == ["No one here has clothes for sale now."]


@pytest.mark.parametrize("line, company", [
    ("Who is with me, and who do I have to feed?", True), ("Who is in my party?", True), ("Who's travelling with me?", True),
    ("How many mouths do I have to feed?", True), ("Who are my companions?", True),
    ("Who is here with me?", False), ("Who has a quarrel with me over the docks?", False), ("Juno, who is with me?", False)])
def test_who_travels_with_the_hero_is_told_and_not_what_people_say_of_them(monkeypatch, line: str, company: bool) -> None:
    read = _read(monkeypatch, '{"readings": [{"family": "status", "confidence": 0.7, "asks": true, "slots": {"status": "standing"}}]}', line)
    assert (read.reading is not None and read.reading.slots.status == ("company",)) is company, read


@pytest.mark.parametrize("line, whom", [
    ("I ask Juno Rask to take me downriver", JUNO), ("I ask Juno Rask whether Nadi Vale would take me downriver", "npc:vale")])
def test_a_line_said_by_name_to_somebody_here_is_not_said_to_one_elsewhere_it_does_not_name(monkeypatch, line: str, whom: str) -> None:
    from app.apps.rpg.session.turn.corrections import people
    from app.apps.rpg.session.turn.intent_line import Line

    row = IntentCandidate(family="talk", target_id="npc:vale", target_kind="person", confidence=0.9)
    assert people.said_to_who_is_named.apply(Line({}, {}, DOCKS, line, [], [], [], readings=[row]))[0].target_id == whom


@pytest.mark.parametrize("line, theirs", [
    ("What quests does Juno have for me?", True), ("Does Juno Rask have any jobs?", True), ("What quests do I have?", False)])
def test_what_work_somebody_here_has_is_asked_of_them(monkeypatch, line: str, theirs: bool) -> None:
    read = _read(monkeypatch, '{"readings": [{"family": "quest", "target_id": "npc:juno", "confidence": 0.0, "asks": true}]}', line)
    assert (read.reading is not None and (read.reading.family, read.reading.target_id) == ("talk", JUNO)) is theirs, read

"""What the reader makes of a reading that comes back in another form than asked for, and of a line of eating when nothing
is carried (docs/rpg/playtest-vesper-9-2026-12-22.md)."""
from __future__ import annotations

from app.apps.rpg.rules.economy import wares
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn import intent, intent_rows
from tests.unit.rpg.test_ammunition import BOW, STALL, _market
from tests.unit.rpg.test_turn_intent import SCENE, _gateway

NOTHING = '{"readings": []}'


def test_a_slot_written_beside_the_slots_is_kept_and_one_in_them_wins() -> None:
    """"slots": {}, "fight_move": "keep_striking": the move was lost, and the turn was a single blow."""
    whole = intent_rows._whole({"family": "attack", "slots": {}, "fight_move": "keep_striking"})
    assert whole == {"family": "attack", "slots": {"fight_move": "keep_striking"}}
    both = intent_rows._whole({"family": "treat", "slots": {"treatment": "dress"}, "treatment": "examine"})
    assert both["slots"] == {"treatment": "dress"}
    assert intent_rows._whole({"family": "talk", "target_id": "npc:bran"}) == {"family": "talk", "target_id": "npc:bran"}


def test_eating_from_an_empty_pack_is_put_to_the_rule_and_not_told_as_a_meal(monkeypatch) -> None:
    """"I eat something from my pack", which held no food, was told as a meal that steadied the stomach."""
    for line in ("I eat something from my pack.", "I have some breakfast."):
        _gateway(monkeypatch, *[NOTHING] * 3)
        read = intent.read_with_model({}, SCENE, line).reading
        assert read is not None and (read.family, read.slots.provision) == ("provision", "eat"), line
    _gateway(monkeypatch, *[NOTHING] * 3)
    asked = intent.read_with_model({}, SCENE, "Did I eat today?").reading
    assert asked is None or asked.family != "provision"


def test_a_stall_no_one_stands_at_answers_for_its_own_wares() -> None:
    """"What does the Medicine stall sell?" was put to the arms dealer beside it, who told his own."""
    smith = {"offers": [{"offer_id": "npc:smith:nail", "label": "Nails", "price": {"copper": 2}}]}
    simulation = _market(BOW, seller=smith)["simulation_state"]
    simulation["world_model"]["providers"][STALL]["stands"] = True
    simulation["world_model"]["npcs"] = {"npc:smith": {"name": "Ada", "location_id": "loc:town"}}
    offers = wares.stall_asked(simulation, "What does the Provisions stall sell?")
    assert offers and all(offer in {row["offer_id"] for row in simulation["world_model"]["offers"][STALL]} for offer in offers)
    for line in ("What does Ada sell?", "I buy arrows at the Provisions stall.", "Where is the Provisions stall?"):
        assert wares.stall_asked(simulation, line) == (), line


def test_what_is_eaten_here_is_told_whoever_sells_it() -> None:
    """"What can we eat here?" was put to a healer, who had nothing to put in the hero's hand, beside a provisions stall."""
    served = {"offers": [{"offer_id": f"npc:cook:{kind}", "label": kind.title(), "service_kind": kind, "price": {"copper": 2}}
                         for kind in ("meal", "drink", "lodging")]}
    simulation = _market(BOW, seller=served)["simulation_state"]
    food = wares.stall_asked(simulation, "What can we eat here?")
    assert {"npc:cook:meal", "npc:cook:drink"} <= set(food) and "npc:cook:lodging" not in food
    drinks = wares.stall_asked(simulation, "Is there anything to drink around here?")
    assert "npc:cook:drink" in drinks and "npc:cook:meal" not in drinks
    for line in ("What did you eat?", "I eat here.", "Do they eat people here?"):
        assert wares.stall_asked(simulation, line) == (), line


def test_how_the_hero_does_is_read_as_their_health() -> None:
    from app.apps.rpg.session.turn.intent_prompt import _PROMPT

    assert '"how am i doing?" is health' in str(_PROMPT).lower()


def test_following_a_thing_unseen_is_the_hero_sneaking(monkeypatch) -> None:
    """"I slip along behind the reserve cart, unseen" was aimed at a boat of that make, and was not understood."""
    things = [entity for entity in SCENE.entities if entity.kind not in {"person", "stealth"}]
    _gateway(monkeypatch, '{"readings": [{"family": "stealth", "target_id": "%s", "confidence": 0.7, "slots": {}}]}' % things[0].entity_id)
    read = intent.read_with_model({}, SCENE, "I slip along behind the reserve cart, unseen.").reading
    assert read is not None and (read.family, read.reason) == ("check", "check:sneak") and not read.target_id


def test_a_move_made_unseen_to_nowhere_on_the_map_is_the_hero_sneaking(monkeypatch) -> None:
    """Playtest, Hollowmere: it was refused with "You know of no such place to go to from here."."""
    _gateway(monkeypatch, '{"readings": [{"family": "move", "target_id": "", "check": "sneak", "confidence": 0.6, "slots": {}}]}')
    read = intent.read_with_model({}, SCENE, "I creep past the guards into the vault rooms.").reading
    assert read is not None and (read.family, read.reason) == ("check", "check:sneak") and not read.target_id


def test_a_thing_picked_up_from_a_stall_is_bought(monkeypatch) -> None:
    """The Hollowmere playthrough: "I pick up four coarse rations from the provisions stall" looked for the hero's own
    rations on the ground, and nothing by that name lay there."""
    scene = SceneView((*SCENE.entities, SceneEntity("item:ration", "item", ("Coarse ration",), here=True),
                       SceneEntity("stall:ration", "offer", ("Coarse ration", "a meal"), here=True)))
    for line, family in (("I pick up four coarse rations from the provisions stall", "buy"),
                         ("I grab four coarse rations from the stall while nobody is looking", "take"),
                         ("I pick up four coarse rations", "take")):
        _gateway(monkeypatch, *['{"readings": [{"family": "take", "target_id": "item:ration", "confidence": 0.6, '
                                '"slots": {"quantity": 4}}]}'] * 2)
        read = intent.read_with_model({}, scene, line).reading
        assert read is not None and read.family == family, line
        assert read.slots.quantity == 4 and read.target_id == ("stall:ration" if family == "buy" else "item:ration"), line


def test_a_power_given_up_and_a_retraining_asked_of_someone_are_answered_in_talk() -> None:
    """"I give up Dull Pulse for good" was told it is known already; "Dall, could you retrain me?" by another's price."""
    from app.apps.rpg.session.turn.corrections import growth
    from app.apps.rpg.session.turn.intent_line import Line

    simulation = {"world_model": {"npcs": {"npc:bran": {"npc_id": "npc:bran", "name": "Bran", "role": "mentor"}}},
                  "present_npc_state": {"present_npc_ids": ["npc:bran"]}}
    document = {"simulation_state": simulation, "state": {
        "ability_tree": {"abilities": [{"ability_id": "dull_pulse", "name": "Dull Pulse"}], "respec": {"service": ["mentor"]}},
        "ability_state": {"unlocked": ["dull_pulse"]}}}
    scene = SceneView((SceneEntity("npc:bran", "person", ("Bran",), here=True), SceneEntity("dull_pulse", "ability", ("Dull Pulse",))))

    def line(text: str, *read: IntentCandidate) -> Line:
        return Line(document, simulation, scene, text, ["respec"], [], [], readings=list(read))

    grow = IntentCandidate(family="grow", target_id="dull_pulse", target_kind="ability", confidence=0.5)
    for said, read in (("I give up Dull Pulse for good.", (grow,)), ("I want to forget Dull Pulse", ())):
        given = growth.power_given_up.apply(line(said, *read)).reading
        assert (given.family, given.target_id, given.slots.topics) == ("talk", "npc:bran", ("service:respec",)), said
    assert growth.power_given_up.apply(line("I give up", grow)) is None
    simulation["present_npc_state"]["present_npc_ids"] = []  # nobody here does it: the rule says who would
    assert growth.power_given_up.apply(line("I give up Dull Pulse", grow)).reading.slots.choice == "respec"

    deed = IntentCandidate(family="grow", target_id="npc:bran", target_kind="person", confidence=0.9, slots=ReadingSlots(choice="respec"))
    asked = growth.service_asked.apply(line("Bran, could you retrain me?", deed)).reading
    assert (asked.family, asked.target_id, asked.slots.topics) == ("talk", "npc:bran", ("service:respec",))
    assert growth.service_asked.apply(line("Bran, retrain me.", deed)) is None


def test_the_hours_of_a_rest_read_as_a_plain_number_are_kept() -> None:
    """"We go home and sleep for sixteen hours" was read with a quantity of 16, and the night took its eight."""
    from app.apps.rpg.session.turn.corrections import needs
    from app.apps.rpg.session.turn.intent_line import Line

    def minutes(text: str, family: str = "rest", **slots) -> int | None:
        read = IntentCandidate(family=family, confidence=0.7, slots=ReadingSlots(**slots))
        [first] = needs.hours_said.apply(Line({}, {}, SCENE, text, [], [], [], readings=[read]))
        return first.slots.wait_minutes

    assert minutes("We go home and sleep for sixteen hours.", rest="sleep", quantity=16) == 960
    assert minutes("I rest thirty minutes", rest="while", quantity=30) == 30
    assert minutes("I wait two hours", "wait", quantity=2) == 120
    assert minutes("I sleep eight hours", rest="sleep", quantity=8, wait_minutes=480) == 480
    assert minutes("We take two beds", rest="sleep", quantity=2) is None


def test_provisions_read_with_no_word_of_which_are_what_the_line_says(monkeypatch) -> None:
    """"I drink my fill of the water here", read as provisions and no more, was asked "do you look for food, …"."""
    from app.apps.rpg.session.turn import intent

    def which(line: str) -> str:
        _gateway(monkeypatch, *['{"readings": [{"family": "provision", "confidence": 0.9, "slots": {}}]}'] * 2)
        reading = intent.read_with_model({}, SCENE, line).reading
        return reading.slots.provision if reading else "asked"

    assert which("I drink my fill of the water here.") == "fill" and which("I refill my waterskin") == "fill"
    assert which("I sit down and eat a meal.") == "eat"
    assert which("I see to our provisions.") in {"", "asked"}  # which of them, nobody has said

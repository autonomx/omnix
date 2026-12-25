"""What the reader makes of a reading that comes back in another form than asked for, and of a line of eating when nothing
is carried (docs/rpg/playtest-vesper-9-2026-12-22.md)."""
from __future__ import annotations

from app.apps.rpg.rules.economy import wares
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

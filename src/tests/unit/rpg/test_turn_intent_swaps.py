"""A thing given for a thing: one deal paid in goods, and what only sounds like one (docs/rpg/improvements-after-vesper-9.md,
section 1)."""
from __future__ import annotations

from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
from tests.unit.rpg.test_turn_intent import SCENE, _gateway


def test_a_thing_traded_for_a_thing_is_one_purchase_paid_in_goods(monkeypatch) -> None:
    from app.apps.rpg.session.turn import intent

    scene = SceneView((*SCENE.entities, SceneEntity("offer:lamp", "offer", ("Lamp",), here=True)))
    both = ('{"readings": [{"family": "sell", "target_id": "item:rope", "second_target_id": "npc:bran", "confidence": 0.7}, '
            '{"family": "buy", "target_id": "offer:lamp", "confidence": 0.6}]}')
    _gateway(monkeypatch, both, both)
    read = intent.read_with_model({}, scene, "I trade my rope to Bran for a lamp").reading
    assert read is not None and (read.family, read.target_id, read.second_target_id, read.slots.swap) == (
        "buy", "offer:lamp", "npc:bran", "item:rope")
    assert intent.read_with_model({}, scene, "I see about the rope and the lamp").between is not None
    _gateway(monkeypatch, both)
    # "I'll give you my rain cloak for a warm scarf" sold the cloak for coin to someone who sells no scarf.
    sold = '{"readings": [{"family": "sell", "target_id": "item:rope", "second_target_id": "npc:bran", "confidence": 0.7}]}'
    for line, family in (("Bran, I'll give you my rope for a warm scarf", "talk"), ("I give Bran my rope for a fair price", "sell"),
                         ("I trade Bran my rope for a few coppers", "sell"), ("I sell Bran my rope", "sell")):
        _gateway(monkeypatch, sold)
        offered = intent.read_with_model({}, scene, line).reading
        assert offered is not None and offered.family == family, line
    _gateway(monkeypatch, both)
    asked = intent.read_with_model({}, scene, "Bran, would you take my rope for a lamp?").reading
    assert asked is not None and (asked.family, asked.slots.swap) == ("buy", "item:rope")


def test_a_sale_and_a_purchase_with_a_for_of_another_kind_are_two_acts_and_no_swap(monkeypatch) -> None:
    """The build's review: "I sell my knife to Pell and take a room for the night" gave the knife for the room."""
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.intent_deals import swap

    scene = SceneView((*SCENE.entities, SceneEntity("offer:lamp", "offer", ("Lamp",), here=True)))
    sold = IntentCandidate(family="sell", target_id="item:rope", second_target_id="npc:bran", confidence=0.7)
    got = IntentCandidate(family="buy", target_id="offer:lamp", confidence=0.6)
    for line in ("I sell my rope to Bran and take a lamp for the night", "I offer my rope to Bran and buy a lamp for the road",
                 "I give Bran my rope for the road and buy a lamp", "I trade my rope to Bran, then get a lamp for later",
                 "I sell Bran my rope and buy a lamp"):
        assert swap({}, [sold, got], line, scene) is None, line
    for line in ("I trade my rope for a lamp", "I'll give you my rope for that lamp", "Take my rope for the old lamp?",
                 "I sell nothing; I swap Bran my rope for a lamp and leave", "I offer Bran the rope, and the fee, for a lamp"):
        made = swap({}, [sold, got], line, scene)
        assert made is not None and (made.target_id, made.slots.swap) == ("offer:lamp", "item:rope"), line
    # The second review: a price is no thing given in return, and the thing wanted may stand first.
    for line in ("I trade my rope to Bran for 5 silver and buy a lamp", "I trade my rope to Bran for a few coppers, then buy a lamp",
                 "I give Bran my rope for ten marks and buy a lamp", "I offer my rope for sale to Bran and buy a lamp",
                 "I offer Bran my rope for what it will fetch and buy a lamp", "I offer Bran my rope and I'd like a lamp for Mira",
                 "I trade Bran my rope for a fair price and order a lamp", "I give Bran my rope for as much as he'll pay, then I buy a lamp",
                 "I give Bran my rope for 5 and buy a lamp"):
        assert swap({}, [sold, got], line, scene) is None, line
    for line in ("I'll take the lamp for my rope", "Give me an old lamp for my rope", "Trade me a lamp for this rope",
                 "I trade my rope to Bran for a light for the night", "I trade Bran my rope for a night's lodging",
                 "I offer my rope for a hot supper", "I give Bran my rope for something to eat", "I trade Bran my rope for a silver ring"):
        made = swap({}, [sold, got], line, scene)
        assert made is not None and (made.target_id, made.slots.swap) == ("offer:lamp", "item:rope"), line
    # The third review: two acts are two unless "for" joins the two things in the line's own shape.
    for line in ("I sell my rope to Bran and give Mira 2 silver for a lamp", "I trade my rope to Bran for twenty and buy a lamp from Mira",
                 "I take a lamp from Mira for one silver and offer Bran my rope", "I give Bran my rope for repair and buy a lamp",
                 "I offer Bran my rope for his son and buy a lamp", "I sell my rope, and for my supper I buy a lamp",
                 "I sell my rope to Bran. I pay Mira for a lamp.", "I pay Mira for a lamp and sell Bran my rope", "I sell my rope and pay for the lamp"):
        assert swap({}, [sold, got], line, scene) is None, line
    elsewhere = IntentCandidate(family="buy", target_id="offer:lamp", second_target_id="npc:mira", confidence=0.6)
    assert swap({}, [sold, elsewhere], "I trade my rope for a lamp", scene) is None  # each half with somebody else
    oil = SceneView((*SCENE.entities, SceneEntity("offer:lamp", "offer", ("Oil lamp",), here=True)))
    assert swap({}, [sold, got], "I'll take the lamp for my rope", oil) is not None  # "the lamp", of an oil lamp
    # The fourth review: something done beside the deal, a sentence that ended, and a bed whose name says "for the night".
    bunk = SceneView((*SCENE.entities, SceneEntity("offer:lamp", "offer", ("A shared bunk for the night",), here=True)))
    for line in ("I sell Bran my rope. A bunk for the night, please.", "I sell Bran my rope and count out three silver for the bunk",
                 "I sell Bran my rope and visit Mira for a bunk", "I sell Bran my rope, paying two silver for a bunk",
                 "I sell my rope to Bran while waiting for my bunk", "I'll take that bunk for the night and sell Bran my rope"):
        assert swap({}, [sold, got], line, bunk) is None, line
    for line in ("I trade my rope to Bran for a shared bunk for the night", "I trade my rope to Bran for the bunk", "I give that to Bran for a bunk",
                 "I trade Bran my rope for a bed"):
        assert swap({}, [sold, got], line, bunk) is not None, line
    mira = SceneView((*SCENE.entities, SceneEntity("npc:mira", "person", ("Mira",), here=True),
                      SceneEntity("offer:lamp", "offer", ("Lamp",), here=True)))
    sells = {"world_model": {"offers": {"npc:mira": [{"offer_id": "offer:lamp"}]}}}
    assert swap(sells, [sold, got], "I sell Bran my rope, visiting Mira for a lamp", mira) is None  # sold by another the line names
    # The model's own mark of a second act decides nothing here: two acts stay two, and a real swap stays one.
    marked = ('{"readings": [{"family": "sell", "target_id": "item:rope", "second_target_id": "npc:bran", "confidence": 0.7}, '
              '{"family": "buy", "target_id": "offer:lamp", "confidence": 0.6}], '
              '"then": {"family": "buy", "target_id": "offer:lamp", "confidence": 0.9, "said": "%s"}}')
    _gateway(monkeypatch, marked % "take a lamp for the night", marked % "for a lamp")
    two = intent.read_with_model({}, scene, "I sell my rope to Bran and take a lamp for the night")
    assert two.reading is not None and (two.reading.family, two.reading.slots.swap) == ("sell", ""), two
    assert two.then is not None and (two.then.family, two.then.target_id) == ("buy", "offer:lamp")
    one = intent.read_with_model({}, scene, "I trade my rope to Bran for a lamp")
    assert one.reading is not None and one.reading.slots.swap == "item:rope" and one.then is None

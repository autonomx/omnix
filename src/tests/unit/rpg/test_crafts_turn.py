"""The trades in a turn: the reading, the card that agrees, and the campaign from before them (professions.md, 6.1, 10)."""
from __future__ import annotations

from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.crafts import acts, trades as T
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.session.turn import TurnRequest, crafts, plan_action, run_planned_turn
from app.apps.rpg.session.turn.intent import valid_readings, _scene_rows
from app.apps.rpg.session.turn.resolution import resolve_turn
from app.apps.rpg.session.turn.scene import scene_view
from app.apps.rpg.session.upgrades.trades import upgrade_trades
from tests.unit.rpg.crafts_world import FINE, KNIFE, SMITH, SWORD, forge_city, goods, pattern, trade


def _scene(doc: dict) -> SceneView:
    return scene_view(doc["simulation_state"], doc.get("runtime_state") or {}, [])


def _row(target: str = "", second: str = "", **slots) -> dict:
    return {"family": "craft", "target_id": target, "second_target_id": second, "confidence": 0.9, "slots": slots}


def test_the_scene_names_what_the_hero_can_make_and_be_taught() -> None:
    doc = forge_city()
    assert _scene(doc).entity(SWORD).trade  # Brenna sells it and could teach it
    assert _scene(doc).entity(FINE) is None or not _scene(doc).entity(FINE).trade
    pattern(doc, FINE)
    assert _scene(doc).entity(FINE).trade


def test_each_act_is_aimed_at_its_own_kind_of_thing() -> None:
    doc = forge_city()
    scene = _scene(doc)
    read = lambda **row: valid_readings([_row(**row)], scene)  # noqa: E731
    assert read(target=SWORD)[0].target_id == SWORD
    assert read(target=SMITH, craft="lesson", trade="smithing")[0].target_id == SMITH
    assert read(target=SMITH, craft="make")[0].target_id is None  # a person is no thing to make: it is asked
    assert read(target=SWORD, second=SMITH, craft="pattern")[0].second_target_id == SMITH
    away = SceneEntity("npc:tova", "person", ("Tova",), here=False)
    gone = SceneView(entities=(*scene.entities, away))
    asked = lambda craft: valid_readings([_row(target=SWORD, second="npc:tova", craft=craft)], gone)[0]  # noqa: E731
    assert asked("pattern").second_target_id == "npc:tova"  # the rule says that she isn't here: nobody else is meant
    assert asked("make").second_target_id is None
    assert read(craft="leave", trade="smithing")[0].slots.trade == "smithing"
    assert not valid_readings([_row(target="item:nobody-knows")], scene)
    assert plan_action(read(craft="take_apart")[0]).question == "What do you want to take apart?"


def test_the_prompt_lists_twelve_things_of_a_trade_the_named_ones_first() -> None:
    many = tuple(SceneEntity(f"item:{one}", "item", (f"Blade {one}",), trade=True) for one in range(20))
    scene = SceneView(entities=(*many, SceneEntity("item:horn", "item", ("Hunting Horn",), trade=True)))
    rows = _scene_rows(scene, "I make a hunting horn")
    assert len(rows) == crafts.LISTED and any(row["id"] == "item:horn" for row in rows)


def _play(doc: dict, reading: IntentCandidate, agreed: tuple[str, ...] = ()):
    planned = plan_action(reading).model_copy(update={"agreed": agreed})
    return resolve_turn(planned, doc, "I work"), planned


def test_an_unagreed_craft_is_a_card_and_the_card_makes_it() -> None:
    doc = goods(forge_city(sells=(KNIFE,)), metal=10, timber=10)
    reading = IntentCandidate(family="craft", target_id=KNIFE, target_kind="item", confidence=1.0, slots=ReadingSlots())
    asked, _ = _play(doc, reading)
    assert asked.refused and asked.minutes == 0
    (card,) = asked.choices
    assert card.action["family"] == "craft" and card.action["agreed"] == [f"plan:{KNIFE}:1"]
    # the card names a thing that no line could: the scene is widened for it alone
    scene = crafts.with_thing(SceneView(entities=()), doc["simulation_state"], card.action)
    (read,) = valid_readings([{**card.action, "confidence": 1.0}], scene)
    done, planned = _play(doc, read, tuple(card.action["agreed"]))
    assert not done.refused and done.minutes == 240
    result = run_planned_turn(doc, request=TurnRequest(kind="player_text", session_id="s:craft", text="I work"),
                              planned=planned, reading=read, resolution=done)
    assert result["session"]["simulation_state"]["crafts"]["trades"]["smithing"]["practice"] == 2


def test_a_card_for_a_thing_the_hero_never_heard_of_is_not_widened_for() -> None:
    doc = forge_city()
    doc["simulation_state"]["world_model"]["items"].append(
        {"id": "item:hidden", "name": "Hidden Blade", "gear": {"kind": "blade", "rarity": "rare"}})
    scene = SceneView(entities=())
    assert crafts.with_thing(scene, doc["simulation_state"], {"family": "craft", "target_id": "item:hidden"}) is scene


def test_a_running_campaign_keeps_what_it_could_make_and_is_told_once() -> None:
    doc = forge_city(sells=(SWORD, FINE, KNIFE))
    del doc["simulation_state"]["crafts"]
    again = upgrade_trades(upgrade_trades(doc))
    simulation = again["simulation_state"]
    part = simulation["crafts"]
    assert {SWORD, FINE} <= set(part[C.PATTERNS]) and KNIFE not in part[C.PATTERNS]
    assert part[C.PATTERNS][FINE]["how"] == "before" and T.level(simulation, "smithing") == C.ABLE
    changes, lines = acts.told_first(simulation)
    assert len(changes) == len(lines) == 1
    trade(doc)
    simulation["crafts"].pop(C.UNTOLD)
    assert acts.told_first(simulation) == ([], [])


def test_a_new_game_starts_with_no_trade_and_is_told_nothing() -> None:
    """A new campaign runs every upgrade too: what its first town sells is nothing its hero ever made."""
    doc = forge_city(sells=(SWORD, FINE, KNIFE))
    del doc["simulation_state"]["crafts"]
    for part in ("state", "manifest"):
        doc.get(part, {}).pop("turn_count", None)
    assert "crafts" not in upgrade_trades(doc)["simulation_state"]


def test_a_card_of_an_earlier_turn_is_refused() -> None:
    from app.apps.rpg.session.turn.asked import Asked
    from app.apps.rpg.session.turn.card_act import card

    doc = goods(forge_city(sells=(KNIFE,)), metal=10, timber=10)
    refused = card(Asked(doc, {"card": {"family": "craft", "target_id": KNIFE, "offered_turn": 99}})).answer()
    assert refused["error"] == "stale_card" and refused["status_code"] == 409

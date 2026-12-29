"""A campaign launched from a published world plays in that world (PostgreSQL, scripted model).

Aurelia is imported, adopted and launched from its "Gateborn: First Light" opening, then played through the
turn route with a scripted model: the campaign starts at the opening's place with its people, kit, purse and
quests, talks to the people who are there, and travels along the world's own routes.
"""
from __future__ import annotations

import importlib.util
import json
import os
import uuid
from pathlib import Path

import pytest

from app.persistence.unit_of_work import unit_of_work
from app.runtime.tenant_context import current_tenant
from tests.rpg.playthrough.scripted_model import Role, ScriptedRoleModel, classify

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not os.environ.get("OMNIX_TEST_DATABASE_URL"),
        reason="OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests",
    ),
]

_AURELIA = Path(__file__).resolve().parents[3] / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate"


def _aurelia_bundle() -> bytes:
    spec = importlib.util.spec_from_file_location("aurelia_materialize", _AURELIA / "materialize.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._build_bundle(_AURELIA)


class _ScriptedModel:
    """Answers each call as the playthrough's scripted model does (``ScriptedRoleModel``, kept in step with the
    prompts), and names each call it was asked, by its role, for the assertions on which calls a turn makes."""

    name = "scripted"
    provider_id = "scripted"

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.reader = ScriptedRoleModel()  # answers every call; its session_id is the campaign played

    @staticmethod
    def _kind(text: str) -> str:
        role = classify(text).role
        if "decide which one present NPC" in text:  # the older speaker router, never made now
            return "dialogue"
        if "rpg_narration_candidates_v1" in text:
            return "narration_candidates"
        if "materializes durable, player-safe RPG canon" in text:
            return "canon_dossier"
        return {Role.INTENT: "intent", Role.DIALOGUE: "dialogue_line",
                Role.NARRATION: "turn_narration"}.get(role, role.value)

    def chat_completion(self, messages, model=None, stream=False, **kwargs):
        text = "\n".join(str(getattr(message, "content", "")) for message in messages)
        self.calls.append(self._kind(text))
        return self.reader.chat_completion(messages, model=model, stream=stream, **kwargs)

    def supports_streaming(self) -> bool:
        return False

    def get_capabilities(self) -> list:
        return []


def _scripted_narrative(payload):
    blocks = []
    for beat in payload.get("beats") or []:
        text = next(
            (str(record.get("text") or record.get("summary") or "").strip()
             for record in beat.get("approved_evidence") or []
             if str(record.get("text") or record.get("summary") or "").strip()),
            "",
        )
        blocks.append({"beat_id": beat["beat_id"], "sequence": beat["sequence"], "kind": beat["kind"],
                       "purpose": beat["purpose"], "speaker_id": beat.get("speaker_id") or "",
                       "text": text or "You take in your surroundings."})
    return {"blocks": blocks}


def _launch_aurelia(tmp_path, monkeypatch) -> str:
    from app.apps.rpg.edge.api.feature_routes.rpg_world_library_routes import SESSION_CAMPAIGN_SESSIONS
    from app.apps.rpg.genesis.worlds.published_launch import launch_published_scenario
    from app.apps.rpg.genesis.worlds.world_adoption import adopt_shared_world
    from app.apps.rpg.genesis.worlds.world_bundle_import import import_world_bundle

    monkeypatch.setenv("OMNIX_RESOURCES_DIR", str(tmp_path))
    world_id = f"world:aurelia-play-{uuid.uuid4().hex[:10]}"
    imported = import_world_bundle(_aurelia_bundle(), target_world_id=world_id)
    adopt_shared_world(world_id, bundle_sha256=imported["bundle_sha256"])
    with unit_of_work() as work:
        context = current_tenant()
        scenario = next(
            row for row in work.world_library.iter_scenarios(context, world_id=world_id)
            if "gateborn" in str(row["id"])
        )
        document = dict(work.world_library.list_scenario_revisions(context, str(scenario["id"]))[0]["document"])
        work.rollback()
    launched = launch_published_scenario(
        sessions=SESSION_CAMPAIGN_SESSIONS,
        world_id=world_id,
        world_revision=int(document["world_revision"]),
        world_release=int(document["compatible_release"]),
        scenario_id=str(document["scenario_id"]),
        scenario_revision=int(document["revision"]),
        player={"name": "Wren", "pronouns": "they/them"},
        features={"llm_narration": True, "image_generation": False},
    )
    return str(launched["session_id"])


def test_published_world_campaign_plays_in_its_world(tmp_path, monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.jobs import store as job_store
    from app.persistence.startup import bootstrap_postgresql_runtime
    from app.platform.chat.persistence.job_store import PostgresJobStoreAdapter
    from app.providers import service as provider_service
    from app.apps.rpg.edge.api.feature_routes.rpg_session_routes import register_rpg_session_routes
    from app.apps.rpg.narration.narrative_engine import service as narrative_service
    from app.apps.rpg.narration.narrative_engine.writer import StructuredNarrativeWriter
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres
    from tests.support.routers import include_router_registrar

    bootstrap_postgresql_runtime()
    jobs = PostgresJobStoreAdapter()
    job_store.install_default_job_store_factory(lambda: jobs)
    model = _ScriptedModel()
    monkeypatch.setattr(provider_service, "get_provider", lambda *args, **kwargs: model)
    monkeypatch.setattr(
        narrative_service,
        "_production_writer",
        lambda: StructuredNarrativeWriter(_scripted_narrative, provider="scripted", model="scripted"),
    )
    try:
        session_id = model.reader.session_id = _launch_aurelia(tmp_path, monkeypatch)
        app = FastAPI()
        include_router_registrar(app, register_rpg_session_routes)
        client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"})

        def public() -> dict:
            return client.get(f"/api/rpg/sessions/{session_id}").json()["session"]["state"]

        def turn(command: str) -> dict:
            response = client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": command})
            assert response.status_code == 200, response.text[:500]
            return response.json()

        # The opening: Aurelia's place, region, weather, kit, purse and quests, not the starter town's.
        from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature

        wolf = instantiate_campaign_creature(load_session_from_postgres(session_id)["simulation_state"], "Echo Wolf")
        assert wolf and wolf["name"] == "Echo Wolf"  # its creatures fight as themselves
        opening = public()
        assert opening["current_location_name"] == "Starfall Grove"
        assert opening["title"] == "Wren — Starfall Grove"
        display = opening["environment_snapshot"]["display"]
        assert display["region"] == "Starfall March"
        assert display["weather"] and display["weather"] != "Unknown"
        inventory = {item["name"]: item.get("quantity") or item.get("qty") for item in opening["player"]["inventory"]}
        assert inventory["Gateborn Compass"] == 1 and inventory["Lantern Bread"] == 2
        assert "Trail Rations" not in inventory
        assert opening["player"]["currency"] == {"gold": 0, "silver": 12, "copper": 40}
        quests = {quest["title"]: quest["status"] for quest in opening["quests"]}
        assert quests["First Night in Aurelia"] == "active"
        assert not any(action.startswith("Talk to") for action in opening["quick_actions"])  # named, not cards

        # The people at the grove are Aurelia's, from the very first turn: Liora answers.
        talk = turn("I greet Liora Fen and ask her where I am")
        speakers = [block.get("speaker_id") for block in talk["canonical_narrative_response"]["blocks"]]
        assert "npc:liora-fen" in speakers

        turn("look around")

        # Travel follows the world's own route, and what the player sees follows the player.
        turn("go to Starfall Village")
        stored = load_session_from_postgres(session_id)
        assert stored["simulation_state"]["player_state"]["location_id"] == "location:aurelia:starfall-village"
        # The village's people are here now, and Liora stayed at the grove.
        present = stored["runtime_state"]["current_scene"]["present_npc_ids"]
        assert "npc:orik-stonewake" in present and "npc:liora-fen" not in present
        assert stored["simulation_state"]["present_npc_state"]["present_npc_ids"] == present
        arrived = public()
        assert arrived["current_location_name"] == "Starfall Village"
        assert arrived["title"] == "Wren — Starfall Village"
        assert arrived["environment_snapshot"]["display"]["region"] == "Starfall March"
        # Every turn counts, the dialogue turn too; the hero keeps their name and their experience meter.
        assert arrived["turn_count"] == 3 and stored["manifest"]["turn_count"] == 3
        # The world's own people and places are authored: meeting them writes no new dossier. And the narrative
        # engine writes the prose, so no model draft of the turn's narration is made only to be replaced.
        assert "canon_dossier" not in model.calls, model.calls
        assert "narration_candidates" not in model.calls, model.calls
        assert stored["simulation_state"]["player_state"]["name"] == "Wren"
        assert arrived["player"]["xp"]["max"] == stored["simulation_state"]["player_state"]["xp_to_next"]

        text = json.dumps(load_session_from_postgres(session_id))
        for starter in ("Rusty Flagon", "loc_tavern", "Bran the Innkeeper", "Captain Aldric", "Elara the Merchant"):
            assert starter not in text, starter
    finally:
        job_store.reset_default_job_store_factory_for_tests()


def test_item_actions_and_story_turns_share_one_inventory(tmp_path, monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.jobs import store as job_store
    from app.persistence.startup import bootstrap_postgresql_runtime
    from app.platform.chat.persistence.job_store import PostgresJobStoreAdapter
    from app.providers import service as provider_service
    from app.apps.rpg.edge.api.feature_routes.rpg_session_routes import register_rpg_session_routes
    from app.apps.rpg.narration.narrative_engine import service as narrative_service
    from app.apps.rpg.narration.narrative_engine.writer import StructuredNarrativeWriter
    from tests.support.routers import include_router_registrar

    bootstrap_postgresql_runtime()
    jobs = PostgresJobStoreAdapter()
    job_store.install_default_job_store_factory(lambda: jobs)
    model = _ScriptedModel()
    monkeypatch.setattr(provider_service, "get_provider", lambda *args, **kwargs: model)
    monkeypatch.setattr(
        narrative_service,
        "_production_writer",
        lambda: StructuredNarrativeWriter(_scripted_narrative, provider="scripted", model="scripted"),
    )
    try:
        session_id = model.reader.session_id = _launch_aurelia(tmp_path, monkeypatch)
        app = FastAPI()
        include_router_registrar(app, register_rpg_session_routes)
        client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"})

        def sheet() -> tuple[dict, list]:
            player = client.get(f"/api/rpg/sessions/{session_id}").json()["session"]["state"]["player"]
            for item in player["inventory"]:
                assert "quantity" in item and "qty" not in item, item
            return {item["name"]: item["quantity"] for item in player["inventory"]}, player.get("equipment") or []

        def act(action: str, item: str) -> dict:
            response = client.post(f"/api/rpg/sessions/{session_id}/loadout-action", json={"action": action, "item_name": item})
            assert response.status_code == 200, response.text[:300]
            return response.json()

        def turn(command: str) -> None:
            assert client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": command}).status_code == 200

        assert sheet()[0]["Lantern Bread"] == 2
        act("drop", "Lantern Bread")
        assert sheet()[0]["Lantern Bread"] == 1
        turn("look around")
        # A story turn keeps what the item action did, in the player sheet's own shape.
        items, _ = sheet()
        assert items["Lantern Bread"] == 1 and items["Gateborn Compass"] == 1
        used = act("use", "Lantern Bread")
        assert used["ok"] is True and used["event"]["title"] == "Use Lantern Bread"  # a turn of the pipeline (RQ-2.4)
        assert "Lantern Bread" not in sheet()[0]
        # "useful" is not "use": searching consumes nothing.
        turn("Search the area for useful supplies I can pick up")
        items, _ = sheet()
        assert "Lantern Bread" not in items and items["Gateborn Compass"] == 1
        act("equip", "Gateborn Compass")
        turn("look around")
        items, equipment = sheet()
        assert "Gateborn Compass" in {row["name"] for row in equipment}
        assert items["Gateborn Compass"] == 1
    finally:
        job_store.reset_default_job_store_factory_for_tests()


def test_world_mechanics_change_real_state(tmp_path, monkeypatch) -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.jobs import store as job_store
    from app.persistence.startup import bootstrap_postgresql_runtime
    from app.platform.chat.persistence.job_store import PostgresJobStoreAdapter
    from app.providers import service as provider_service
    from app.apps.rpg.edge.api.feature_routes.rpg_session_routes import register_rpg_session_routes
    from app.apps.rpg.narration.narrative_engine import service as narrative_service
    from app.apps.rpg.narration.narrative_engine.writer import StructuredNarrativeWriter
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres
    from tests.support.routers import include_router_registrar

    bootstrap_postgresql_runtime()
    jobs = PostgresJobStoreAdapter()
    job_store.install_default_job_store_factory(lambda: jobs)
    model = _ScriptedModel()
    monkeypatch.setattr(provider_service, "get_provider", lambda *args, **kwargs: model)
    told: list[str] = []
    beat_kinds: list[list[str]] = []

    def narrate(payload):
        beat_kinds.append([str(beat.get("kind") or "") for beat in payload.get("beats") or ()])
        # What the narrator is told for each turn: the evidence its beats may use.
        told.append(" ".join(str(record.get("content") or "") for beat in payload.get("beats") or ()
                             for record in beat.get("approved_evidence") or ()))
        return _scripted_narrative(payload)

    monkeypatch.setattr(
        narrative_service,
        "_production_writer",
        lambda: StructuredNarrativeWriter(narrate, provider="scripted", model="scripted"),
    )
    try:
        session_id = model.reader.session_id = _launch_aurelia(tmp_path, monkeypatch)
        app = FastAPI()
        include_router_registrar(app, register_rpg_session_routes)
        client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Omnix-Client": "test"})

        def turn(command: str) -> str:
            response = client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": command})
            assert response.status_code == 200, response.text[:500]
            return str(response.json()["response"])

        def stored() -> dict:
            return load_session_from_postgres(session_id)

        def public() -> dict:
            return client.get(f"/api/rpg/sessions/{session_id}").json()["session"]["state"]

        def quests() -> dict:
            return {quest["title"]: quest for quest in public()["quests"]}

        def copper(purse: dict) -> int:
            return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)

        # Asking a companion to join changes the party.
        clock = stored()["simulation_state"]["environment"]["absolute_minutes"]
        turn("I ask Liora Fen to join my party as a companion.")
        party = stored()["simulation_state"]["player_state"]["party_state"]["companions"]
        assert [companion["npc_id"] for companion in party] == ["npc:liora-fen"]
        assert public()["turn_count"] == 1  # the companion's turn ends early, and still counts
        # and time passes on it (a need's point at ten minutes is a seeded chance, so the clock is what is checked)
        assert stored()["simulation_state"]["environment"]["absolute_minutes"] > clock
        assert stored()["simulation_state"]["survival"]["awake_minutes"] > 0

        # Aurelia's main story holds its opening's giverless seed until its act 1 is written (main-story.md, Q-118):
        # nothing is on offer yet. Taking on a quest is played in the playthrough suite.
        assert "Voices in the Phone" not in quests()

        # Practising a skill earns its experience, on the sheet too.
        turn("Practice blades with a careful training drill.")  # Aurelia's blade skill
        assert stored()["simulation_state"]["player_state"]["skills"]["blades"]["xp"] == 5  # an hour of practice
        assert public()["player"]["skills"]["blades"]["xp"] == 5

        # Reaching the place a quest's step names advances it (Aurelia's first night: the village, then the guild).
        assert quests()["First Night in Aurelia"]["objective"] == "Reach Starfall Village"
        turn("go to Starfall Village")
        # Arriving, the narrator is told what the place is like, from the world's own description of it.
        village = stored()["simulation_state"]["world_model"]["locations"]["location:aurelia:starfall-village"]
        assert village["description"] and village["description"] in told[-1]
        first_night = quests()["First Night in Aurelia"]
        assert first_night["status"] == "active" and first_night["progress"]["stage"] == 1
        assert first_night["objective"] == "Register with Miri Kestrel at the Wayfarers' Guild"

        # Time passes: needs rise.
        turn("wait")
        hungry = stored()["simulation_state"]["survival"]
        assert hungry["enabled"] is True and hungry["hunger"] > 0 and hungry["thirst"] > 0

        # Asking someone present a question is the reading of the line and one short call for theirs, not the full
        # narrative writer.
        calls, writes = len(model.calls), len(told)
        turn("I ask Orik Stonewake what he thinks of the newcomers.")
        assert model.calls[calls:] == ["intent", "dialogue_line"] and len(told) == writes, model.calls[calls:]

        # A meal at the inn costs coin and eases hunger.
        purse = public()["player"]["currency"]
        turn("I buy a meal from Orik Stonewake.")
        assert copper(public()["player"]["currency"]) < copper(purse)
        assert stored()["simulation_state"]["survival"]["hunger"] < hungry["hunger"]
        assert public()["turn_count"] == 6
        # The narrator is told what the turns did, so it cannot invent otherwise.
        # The sheet's own bookkeeping is the player's, and isn't given to the narrator to put into the scene.
        assert any("You practise Blades for an hour." in text for text in told)
        assert not any("practice grows" in text for text in told)
        assert "for a hot meal" in told[-1] and "It eases your hunger." in told[-1]
        # A shop sells this world's goods: the item is in the pack and every copy of the purse agrees, on later
        # turns too. Asking for something general names what is on offer and sells nothing.
        turn("I buy a Healing Potion from Brindle Gearwing.")
        purse = public()["player"]["currency"]
        turn("I buy supplies from Brindle Gearwing.")
        assert "Brindle Gearwing offers:" in told[-1] and "Healing Potion" in told[-1], told[-1]
        state = stored()["simulation_state"]["player_state"]
        assert public()["player"]["currency"] == purse == state["currency"] == state["inventory_state"]["currency"]
        assert "Healing Potion" in [item["name"] for item in state["inventory_state"]["items"]]
        assert "Healing Potion" in [item["name"] for item in public()["player"]["inventory"]]

        # A shopkeeper buys what the player carries, and the narrator is told the price.
        before = copper(public()["player"]["currency"])
        turn("I sell my Iron Dagger to Brindle Gearwing.")
        assert "You sell the Iron Dagger to Brindle Gearwing for 1 gold, 2 silver." in told[-1], told[-1]  # by its value, at the hero's level
        assert copper(public()["player"]["currency"]) == before + 120
        assert "Iron Dagger" not in [item["name"] for item in public()["player"]["inventory"]]

        # What is put down lies where it was dropped, and picking it up returns it to its own stack.
        def bread() -> list:
            return [item["quantity"] for item in public()["player"]["inventory"] if item["name"] == "Lantern Bread"]

        carried = bread()
        turn("I drop one Lantern Bread on the ground.")
        assert bread() == [carried[0] - 1] or (carried == [1] and bread() == [])
        assert "You put down the Lantern Bread" in told[-1]
        turn("I pick up the Lantern Bread.")
        assert bread() == carried

        # A newcomer's first night is on Orik (EV-1); sleeping in the room is resting, and it eases fatigue.
        before = copper(public()["player"]["currency"])
        turn("I rent a room for the night from Orik Stonewake.")
        assert copper(public()["player"]["currency"]) == before and "for nothing" in told[-1], told[-1]
        tired = stored()["simulation_state"]["survival"]["fatigue"]
        assert tired > 0  # taking the room rests no one
        turn("I go to my room and sleep for the night.")
        assert stored()["simulation_state"]["survival"]["fatigue"] < tired
        assert "You sleep" in told[-1] and "lodging" in told[-1], told[-1]

        # After that a room is a purchase: fifty copper as written, a fifth more where the roads choke trade
        # (RQ-5.5, economy.md).
        before = copper(public()["player"]["currency"])
        turn("I rent a room for the night from Orik Stonewake.")
        assert copper(public()["player"]["currency"]) == before - 60, told[-1]
        assert "(the roads choke trade)" in told[-1]

        assert "dialogue" not in model.calls, model.calls

        # A fight goes blow by blow: the creature takes its turns, the narrator is told every blow, the
        # sheet shows the wounds, and the rest of the turn (time passing) is kept. Creatures are met where no
        # one lives (encounters.md): the pass.
        for _ in range(8):  # the road's danger is a chance (three in ten at the pass): walk it until a wolf is met
            turn("go to Skybridge Pass")
            if "bars your way" in told[-1] or "crosses your path" in told[-1]:
                break
            turn("go to Starfall Village")
        # A wolf as leveled for the pass (enemies.md, 5): its rank may name it ("Young Echo Wolf").
        assert "Echo Wolf bars your way" in told[-1] or "Echo Wolf crosses your path" in told[-1], told[-1]
        assert stored()["simulation_state"]["combat_state"]["current_actor_id"] == "player"  # the hero chooses first
        awake, calls = stored()["simulation_state"]["survival"]["awake_minutes"], len(model.calls)
        # A blow that leaves the hero points is answered with its result alone; the narrator speaks once, as the turn
        # ends, and is told every blow of it (action-points.md, Q-659).
        writes = len(told)
        for blow in range(2):  # each costs three of the hero's eight points
            struck = turn("I attack the Echo Wolf.")
            if blow and len(told) > writes:
                break  # cornered, with no square to walk to: nothing two points could do, so the turn ended by itself
            assert "You hit the " in struck or "You miss the " in struck, struck
            assert "Echo Wolf" in struck, struck
            combat = stored()["simulation_state"]["combat_state"]
            assert combat["active"] is True and combat["current_actor_id"] == "player"
        else:
            assert len(told) == writes
            turn("I end my turn.")
        assert len(told) == writes + 1
        assert "You strike at the " in told[-1] and "Echo Wolf twice and " in told[-1], told[-1]
        assert "dialogue" not in beat_kinds[-1], beat_kinds[-1]  # a fight is not a conversation
        hero = stored()["simulation_state"]["combat_state"]["participants"]["player"]
        assert public()["player"]["resources"]["hp"]["current"] == hero["hp"]
        # the rest of the turn is kept: time passes on the hero (needs rise by the hour, so the clock is checked)
        assert stored()["simulation_state"]["survival"]["awake_minutes"] > awake
        # Fleeing is the combat rules' too: the turn is counted and the session's own combat stays out of it.
        count = public()["turn_count"]
        turn("I flee from the Echo Wolf.")
        assert "You break away from the " in told[-1] or "cuts you off" in told[-1], told[-1]
        assert public()["turn_count"] == count + 1
        assert not (stored()["runtime_state"].get("combat_state") or {}).get("active")
        # The combat rules decide a blow at a creature and the narrator alone tells it: past reading the typed line
        # (EV-9), no other model call.
        assert set(model.calls[calls:]) <= {"intent"}, model.calls[calls:]
        # The world's clock runs from the first turn: Aurelia's creatures make its roads a growing danger (RQ-4.2).
        clock = stored()["simulation_state"]["causal_world_runtime"]
        # Not every turn ticks it yet: fast dialogue and fallback answers skip the advance until RQ-1.4 makes the
        # world tick a step of every turn.
        assert clock["last_tick"] >= 1
        assert {row["pressure_id"] for row in clock["pressure_plan"]["pressures"]} >= {"pressure:echo-beasts"}  # its author's
        # Each tick left an event; the campaign keeps the most recent of them (F2: causal_runtime.MAX_KEPT_EVENTS).
        from app.apps.rpg.world.causal_runtime import MAX_KEPT_EVENTS

        assert min(clock["last_tick"], MAX_KEPT_EVENTS) <= len(clock["events"]) <= MAX_KEPT_EVENTS
    finally:
        job_store.reset_default_job_store_factory_for_tests()

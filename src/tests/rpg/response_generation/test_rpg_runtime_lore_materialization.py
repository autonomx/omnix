from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.apps.rpg.narration.narrative_engine import CampaignBibleSnapshot, campaign_bible_evidence
from app.apps.rpg.genesis.forge import turn_grounding
from app.apps.rpg.genesis.forge.runtime_lore_materialization import (
    materialize_scene_lore,
    scene_lore_entity_is_rich,
)
from app.apps.rpg.genesis.forge.runtime_lore_store import ensure_turn_scene_lore
from app.apps.rpg.session.service import SESSION_CAMPAIGN_SESSIONS


def _new_town_session() -> dict:
    return {
        "manifest": {"id": "campaign:new-town", "session_id": "campaign:new-town"},
        "state": {
            "title": "The Road Beyond",
            "current_location": {
                "id": "location:grayhaven",
                "name": "Grayhaven",
            },
        },
        "runtime_state": {},
        "simulation_state": {},
    }


def test_new_town_materializes_consistent_local_canon_and_inhabitants() -> None:
    session = _new_town_session()
    result = {
        "scene": {
            "location_id": "location:grayhaven",
            "present_monsters": [
                {
                    "monster_id": "monster:marsh-stalker",
                    "name": "Marsh Stalker",
                }
            ],
        }
    }

    bible, report = materialize_scene_lore(
        {},
        session,
        result,
        campaign_id="campaign:new-town",
        llm_gateway=False,
    )

    assert report["changed"] is True
    assert "location:grayhaven" in bible["entities"]
    location = bible["entities"]["location:grayhaven"]
    assert location["kind"] == "location"
    assert len(location["inhabitants"]) == 2
    assert all(entity_id in bible["entities"] for entity_id in location["inhabitants"])
    assert "monster:marsh-stalker" in bible["entities"]
    titles = {row["title"] for row in bible["documents"]}
    assert "Grayhaven" in titles
    assert "History of Grayhaven" in titles
    assert "Marsh Stalker" in titles
    assert any(
        "location:grayhaven" in row.get("entity_refs", [])
        for row in bible["facts"]
    )
    assert all(
        row.get("authority") == "objective_canon"
        for row in bible["facts"]
    )

    reused, second = materialize_scene_lore(
        bible,
        session,
        result,
        campaign_id="campaign:new-town",
        llm_gateway=False,
    )
    assert second["changed"] is False
    assert reused["documents"] == bible["documents"]
    assert reused["entities"] == bible["entities"]


def test_shallow_encountered_npc_is_upgraded_to_a_rich_character_dossier() -> None:
    class Gateway:
        calls = 0

        def generate(self, *_args, **_kwargs):
            self.calls += 1
            return """{
              "entities": [{
                "id": "npc:helix",
                "kind": "npc",
                "name": "Helix",
                "description": "Helix supervises salvage traffic through Tidebreak Docks.",
                "appearance": "A lean dock supervisor in an oil-dark coat with a brass ocular implant.",
                "personality": "Controlled, observant, and protective of the crews under his watch.",
                "backstory": "Helix survived the Seawall Collapse and rebuilt his standing by coordinating rescue crews.",
                "speech_style": "Short practical sentences, dock slang, and precise warnings.",
                "goals": ["Keep the tide gates operating", "Protect dock crews"],
                "motives": ["Prevent another infrastructure disaster"],
                "relationships": ["Trusted by maintenance crews"],
                "known_facts": ["Cargo manifests are being altered"],
                "current_situation": "Tracking irregular salvage shipments.",
                "dossier_status": "complete"
              }],
              "documents": [{
                "title": "Helix",
                "topic_id": "npcs",
                "full_text": "Helix supervises salvage traffic and watches for altered cargo manifests.",
                "entity_refs": ["npc:helix"]
              }],
              "facts": [],
              "relationships": []
            }"""

    session = _new_town_session()
    session["state"]["current_location"] = {}
    shallow = {
        "kind": "npc",
        "name": "Helix",
        "description": "Helix is a local NPC first encountered at Tidebreak Docks.",
        "visibility": "player_known",
    }
    gateway = Gateway()
    bible, report = materialize_scene_lore(
        {
            "entities": {"npc:helix": shallow},
            "documents": [{
                "document_id": "lore:npc:helix",
                "topic_id": "npcs",
                "title": "Helix",
                "full_text": shallow["description"],
                "entity_refs": ["npc:helix"],
                "visibility": "player_known",
            }],
        },
        session,
        {"scene": {"present_npc_ids": ["npc:helix"]}},
        campaign_id="campaign:new-town",
        llm_gateway=gateway,
    )

    helix = bible["entities"]["npc:helix"]
    assert gateway.calls == 1
    assert report["changed"] is True
    assert scene_lore_entity_is_rich(helix) is True
    assert helix["backstory"].startswith("Helix survived")
    assert helix["goals"] == ["Keep the tide gates operating", "Protect dock crews"]


def test_new_gameplay_item_is_materialized_into_the_items_topic_with_a_dossier() -> None:
    session = _new_town_session()
    session["state"]["current_location"] = {}
    bible, report = materialize_scene_lore(
        {},
        session,
        {
            "resolved_result": {
                "introduced_entities": [{
                    "item_id": "item:ghost-key",
                    "kind": "item",
                    "name": "Ghost Key",
                }],
            },
        },
        campaign_id="campaign:new-town",
        llm_gateway=False,
    )

    ghost_key = bible["entities"]["item:ghost-key"]
    assert report["created_entity_ids"] == ["item:ghost-key"]
    assert ghost_key["kind"] == "item"
    assert ghost_key["dossier"]["schema_version"] == "rpg_world_entity_dossier_v1"
    assert ghost_key["dossier"]["sections"]
    document = next(
        row
        for row in bible["documents"]
        if "item:ghost-key" in row.get("entity_refs", [])
    )
    assert document["topic_id"] == "equipment_vehicles"


def test_runtime_only_dialogue_still_includes_the_speakers_dossier(monkeypatch) -> None:
    projection = {
        "canon_revision": 4,
        "content_hash": "sha256:helix",
        "entities": {
            "npc:helix": {
                "kind": "npc",
                "name": "Helix",
                "description": "Helix supervises salvage traffic through Tidebreak Docks.",
                "appearance": "Oil-dark coat and brass ocular implant.",
                "personality": "Controlled and observant.",
                "backstory": "A survivor of the Seawall Collapse.",
                "speech_style": "Short practical sentences.",
                "goals": ["Keep the tide gates operating"],
                "motives": ["Protect the dock crews"],
                "visibility": "player_known",
            },
        },
        "documents": [{
            "document_id": "lore:npc:helix",
            "topic_id": "npcs",
            "title": "Helix",
            "full_text": "Helix supervises salvage traffic through Tidebreak Docks.",
            "entity_refs": ["npc:helix"],
            "visibility": "player_known",
        }],
        "discovery_state": {
            "pages": {"lore:npc:helix": "learned"},
            "entities": {"npc:helix": "learned"},
        },
    }
    session = {
        **_new_town_session(),
        "campaign_bible_projection": projection,
    }
    monkeypatch.setattr(
        turn_grounding,
        "sync_encountered_npc_lore",
        lambda *_args, **_kwargs: (session, {"mode": "already_synced"}),
    )
    monkeypatch.setattr(
        turn_grounding,
        "ensure_turn_scene_lore",
        lambda *_args, **_kwargs: (
            session,
            {
                "mode": "already_materialized",
                "persisted": True,
                "target_entity_ids": ["npc:helix"],
            },
        ),
    )
    monkeypatch.setattr(turn_grounding, "runtime_evidence", lambda _result: ())

    packet = turn_grounding.build_turn_grounding_packet(
        {
            "session": session,
            "resolved_result": {"response_mode": "dialogue"},
        },
        sessions=SESSION_CAMPAIGN_SESSIONS,
        campaign_id="campaign:new-town",
        player_input="What are you doing here?",
        speaker_id="npc:helix",
        actor_ids=("npc:helix",),
        runtime_only=True,
    )

    assert packet.metadata["runtime_only"] is True
    assert packet.metadata["campaign_bible_evidence_count"] >= 2
    assert all("npc:helix" in record.entity_refs for record in packet.evidence)
    assert any("Seawall Collapse" in record.content for record in packet.evidence)


def test_scene_lore_neither_store_kept_is_not_called_persisted(monkeypatch, caplog) -> None:
    def unavailable(*_args, **_kwargs):
        raise RuntimeError("store unavailable")

    monkeypatch.setattr("app.apps.rpg.genesis.forge.runtime_lore_store.default_database", unavailable)
    hydrated, report = ensure_turn_scene_lore(
        "campaign:new-town",
        _new_town_session(),
        {"scene": {"location_id": "location:grayhaven"}},
        llm_gateway=False,
        sessions=SimpleNamespace(save=unavailable),
    )

    assert (report["persisted"], report["postgresql_persisted"]) == (False, False)
    assert "location:grayhaven" in hydrated["campaign_bible_projection"]["entities"]  # the turn still has its lore
    assert {"rpg_scene_lore_fell_back", "rpg_portable_lore_projection_not_saved"} <= {
        record.getMessage().split(" ")[0] for record in caplog.records}


def test_portable_projection_is_authority_when_postgresql_is_unavailable(monkeypatch) -> None:
    session = _new_town_session()
    result = {"scene": {"location_id": "location:grayhaven"}}

    monkeypatch.setattr(
        "app.apps.rpg.genesis.forge.runtime_lore_store.default_database",
        lambda: (_ for _ in ()).throw(RuntimeError("database unavailable")),
    )
    monkeypatch.setattr(
        "app.apps.rpg.genesis.forge.runtime_lore_store.save_portable_projection",
        lambda value, **_kwargs: value,
    )

    hydrated, report = ensure_turn_scene_lore(
        "campaign:new-town",
        session,
        result,
        llm_gateway=False,
        sessions=SESSION_CAMPAIGN_SESSIONS,
    )

    assert report["mode"] == "portable_projection_authority"
    assert report["persisted"] is True
    assert report["postgresql_persisted"] is False
    projection = hydrated["campaign_bible_projection"]
    assert projection["content_hash"]
    assert "location:grayhaven" in projection["entities"]
    assert any(
        "location:grayhaven" in row.get("entity_refs", [])
        for row in projection["documents"]
    )
    snapshot = CampaignBibleSnapshot(
        campaign_id="campaign:new-town",
        revision=projection["canon_revision"],
        content_hash=projection["content_hash"],
        document=projection,
        provenance={"source": "portable_projection_authority"},
        consistency_report={},
        completeness={},
    )
    evidence = campaign_bible_evidence(snapshot)
    assert any(
        "location:grayhaven" in record.entity_refs
        for record in evidence
    )


def test_turn_grounding_fails_closed_when_materialized_canon_cannot_be_loaded(monkeypatch) -> None:
    monkeypatch.setattr(
        turn_grounding,
        "sync_encountered_npc_lore",
        lambda campaign_id, session, **kwargs: (dict(session), {"mode": "noop"}),
    )
    monkeypatch.setattr(
        turn_grounding,
        "ensure_turn_scene_lore",
        lambda campaign_id, session, result, **kwargs: (
            dict(session),
            {
                "mode": "portable_projection_authority",
                "persisted": True,
                "changed": True,
                "target_entity_ids": ["location:lost-town"],
                "created_entity_ids": ["location:lost-town"],
                "created_document_ids": ["lore:locations:lost-town"],
            },
        ),
    )
    monkeypatch.setattr(turn_grounding, "load_campaign_bible_snapshot", lambda *args, **kwargs: None)

    with pytest.raises(
        RuntimeError,
        match="turn_lore_source_of_truth_unavailable:location:lost-town",
    ):
        turn_grounding.build_turn_grounding_packet(
            {
                "ok": True,
                "scene": {"location_id": "location:lost-town"},
                "session": {"state": {}},
                "resolved_result": {"response_mode": "observation"},
            },
            sessions=SESSION_CAMPAIGN_SESSIONS,
            campaign_id="campaign:lost-town",
            player_input="What is this place?",
        )


def test_pregenerated_bundles_merge_without_a_model_call() -> None:
    # WP-8.6: generate outside the row locks, merge under them.
    class Gateway:
        calls = 0

        def generate(self, *_args, **_kwargs):
            self.calls += 1
            return "{}"

    session = _new_town_session()
    result = {"scene": {"location_id": "location:grayhaven"}}
    generated: dict = {}
    first, _ = materialize_scene_lore({}, session, result, campaign_id="campaign:new-town",
                                      llm_gateway=False, generated=generated)
    assert set(generated) == {"location:grayhaven"}

    gateway = Gateway()
    second, report = materialize_scene_lore({}, session, result, campaign_id="campaign:new-town",
                                            llm_gateway=gateway, pregenerated=generated)
    assert gateway.calls == 0
    assert report["changed"] is True
    assert second["entities"] == first["entities"]


@pytest.mark.postgres
def test_scene_lore_is_generated_before_any_transaction_opens(monkeypatch) -> None:
    import os

    if not os.environ.get("OMNIX_TEST_DATABASE_URL"):
        pytest.skip("OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests")
    from contextlib import contextmanager

    from app.persistence.startup import bootstrap_postgresql_runtime
    from app.apps.rpg.genesis.forge import runtime_lore_store

    bootstrap_postgresql_runtime()
    real_unit_of_work = runtime_lore_store.unit_of_work
    open_transactions = []

    @contextmanager
    def counted_unit_of_work(*args, **kwargs):
        open_transactions.append(1)
        try:
            with real_unit_of_work(*args, **kwargs) as work:
                yield work
        finally:
            open_transactions.pop()

    class Gateway:
        seen_open: list[int] = []

        def generate(self, *_args, **_kwargs):
            self.seen_open.append(len(open_transactions))
            return "{}"

    monkeypatch.setattr(runtime_lore_store, "unit_of_work", counted_unit_of_work)
    monkeypatch.setattr(runtime_lore_store, "save_portable_projection", lambda value, **_kwargs: value)
    import uuid

    campaign_id = f"campaign:lock-{uuid.uuid4().hex[:12]}"
    session = _new_town_session()
    session["manifest"] = {"id": campaign_id, "session_id": campaign_id}
    gateway = Gateway()
    _, report = ensure_turn_scene_lore(
        campaign_id, session, {"scene": {"location_id": "location:grayhaven"}}, llm_gateway=gateway,
        sessions=SESSION_CAMPAIGN_SESSIONS,
    )

    assert report["mode"] == "postgresql_authority"
    assert gateway.seen_open and set(gateway.seen_open) == {0}


def test_documents_named_with_entity_id_and_body_still_document_the_target() -> None:
    # Claude names a dossier document's reference ``entity_id`` and its text ``body``.
    class Gateway:
        def generate(self, *_args, **_kwargs):
            return """{
              "entities": [{"id": "location:grayhaven", "kind": "location", "name": "Grayhaven",
                            "description": "A walled river town of slate roofs and busy wharves."}],
              "documents": [{"document_id": "doc:grayhaven:overview", "title": "Grayhaven: Overview",
                             "entity_id": "location:grayhaven", "body": "Grayhaven guards the ford."}],
              "facts": [{"id": "fact:grayhaven:1", "text": "Grayhaven has a ferry."}],
              "relationships": []
            }"""

    bible, _ = materialize_scene_lore({}, _new_town_session(), {"scene": {"location_id": "location:grayhaven"}},
                                      campaign_id="campaign:new-town", llm_gateway=Gateway())

    document = next(row for row in bible["documents"] if row["document_id"] == "doc:grayhaven:overview")
    assert document["entity_refs"] == ["location:grayhaven"]
    assert document["full_text"] == "Grayhaven guards the ford."
    assert any(row["content"] == "Grayhaven has a ferry." for row in bible["facts"])


def test_fallback_lore_names_the_place_not_its_id() -> None:
    from app.apps.rpg.genesis.forge.runtime_lore_fallback import fallback_entity_bundle
    from app.apps.rpg.genesis.forge.runtime_lore_materialization import SceneLoreTarget, _name_from_id

    target = SceneLoreTarget(entity_id="npc:bran", kind="npc", name="Bran", location_id="location:loc-tavern")
    named = fallback_entity_bundle(target, location_name="The Rusty Flagon Tavern")
    assert named["relationships"][0]["content"] == "Bran was encountered at The Rusty Flagon Tavern."
    assert _name_from_id("location:loc-tavern") == "Tavern"
    assert _name_from_id("location:grayhaven") == "Grayhaven"


_HELIX_BUNDLE = """{
  "entities": [{
    "id": "npc:helix", "kind": "npc", "name": "Helix",
    "description": "Helix supervises salvage traffic through Tidebreak Docks.",
    "appearance": "A lean dock supervisor in an oil-dark coat.",
    "personality": "Controlled and observant.",
    "backstory": "Helix survived the Seawall Collapse.",
    "speech_style": "Short practical sentences.",
    "goals": ["Keep the tide gates operating"], "motives": ["Prevent another disaster"]
  }],
  "documents": [{"title": "Helix of the Docks", "topic_id": "npcs",
                 "full_text": "Helix supervises salvage traffic.", "entity_refs": ["npc:helix"]}],
  "facts": [], "relationships": []
}"""


def test_a_turn_defers_a_newcomers_dossier_and_the_job_writes_it_in_full() -> None:
    from app.apps.rpg.genesis.forge.runtime_lore_materialization import enrich_provisional_scene_lore

    class Gateway:
        calls = 0

        def generate(self, *_args, **_kwargs):
            self.calls += 1
            return _HELIX_BUNDLE

    session = _new_town_session()
    session["state"]["current_location"] = {}
    gateway = Gateway()
    deferred: list = []
    # The turn: no model call, a built-in dossier marked provisional, the target listed for later.
    bible, report = materialize_scene_lore(
        {"entities": {}, "documents": []}, session, {"scene": {"present_npc_ids": ["npc:helix"]}},
        campaign_id="campaign:new-town", llm_gateway=gateway, deferred=deferred,
    )
    assert gateway.calls == 0 and report["changed"] is True
    assert [target.entity_id for target in deferred] == ["npc:helix"]
    assert bible["entities"]["npc:helix"]["provenance"]["provisional"] is True
    assert scene_lore_entity_is_rich(bible["entities"]["npc:helix"])

    # After the turn: the model's dossier replaces the built-in one, pages and all.
    enriched, enrichment = enrich_provisional_scene_lore(
        bible, [target.as_dict() for target in deferred], campaign_id="campaign:new-town", llm_gateway=gateway,
    )
    helix = enriched["entities"]["npc:helix"]
    assert gateway.calls == 1 and enrichment["enriched_entity_ids"] == ["npc:helix"]
    assert helix["backstory"] == "Helix survived the Seawall Collapse."
    assert "provisional" not in helix["provenance"]
    assert not any(row.get("provenance", {}).get("provisional") for row in enriched["documents"])
    assert any(row["title"] == "Helix of the Docks" for row in enriched["documents"])
    # Once written, a repeat does nothing.
    _, again = enrich_provisional_scene_lore(
        enriched, [target.as_dict() for target in deferred], campaign_id="campaign:new-town", llm_gateway=gateway,
    )
    assert again["changed"] is False and gateway.calls == 1


def test_enrichment_keeps_the_built_in_dossier_when_the_model_does_not_answer() -> None:
    from app.apps.rpg.genesis.forge.runtime_lore_materialization import enrich_provisional_scene_lore

    class Silent:
        def generate(self, *_args, **_kwargs):
            raise TimeoutError("no answer")

    session = _new_town_session()
    session["state"]["current_location"] = {}
    deferred: list = []
    bible, _ = materialize_scene_lore(
        {"entities": {}, "documents": []}, session, {"scene": {"present_npc_ids": ["npc:helix"]}},
        campaign_id="campaign:new-town", llm_gateway=False, deferred=deferred,
    )
    kept, report = enrich_provisional_scene_lore(
        bible, [target.as_dict() for target in deferred], campaign_id="campaign:new-town", llm_gateway=Silent(),
    )
    assert report["changed"] is False
    assert kept["entities"]["npc:helix"] == bible["entities"]["npc:helix"]


def test_a_turn_queues_the_newcomers_dossier_and_the_job_stores_it(monkeypatch) -> None:
    import os
    import uuid

    if not os.environ.get("OMNIX_TEST_DATABASE_URL"):
        pytest.skip("OMNIX_TEST_DATABASE_URL is required for PostgreSQL integration tests")
    from app.persistence.startup import bootstrap_postgresql_runtime
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant
    from app.apps.rpg.foundation import llm_app_gateway
    from app.apps.rpg.genesis.forge import runtime_lore_store

    bootstrap_postgresql_runtime()

    class Gateway:
        calls = 0

        def generate(self, *_args, **_kwargs):
            self.calls += 1
            return _HELIX_BUNDLE

    gateway = Gateway()
    queued: list = []
    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda *a, **k: gateway)
    monkeypatch.setattr(runtime_lore_store, "_enqueue_scene_lore_enrichment",
                        lambda campaign_id, targets: queued.append((campaign_id, [t.as_dict() for t in targets])))
    monkeypatch.setattr(runtime_lore_store, "save_portable_projection", lambda value, **_kwargs: value)
    campaign_id = f"campaign:defer-{uuid.uuid4().hex[:12]}"
    session = _new_town_session()
    session["manifest"] = {"id": campaign_id, "session_id": campaign_id}
    session["state"]["current_location"] = {}

    # The app's own model (no gateway passed): the turn does not wait for it.
    _, report = ensure_turn_scene_lore(
        campaign_id, session, {"scene": {"present_npc_ids": ["npc:helix"]}}, sessions=SESSION_CAMPAIGN_SESSIONS,
    )
    assert report["mode"] == "postgresql_authority" and gateway.calls == 0
    assert queued == [(campaign_id, [{"entity_id": "npc:helix", "kind": "npc", "name": "Helix", "location_id": ""}])]

    enrichment = runtime_lore_store.enrich_scene_lore(campaign_id, queued[0][1], llm_gateway=gateway)
    assert enrichment["enriched_entity_ids"] == ["npc:helix"] and gateway.calls == 1
    with unit_of_work() as work:
        stored = work.campaign_bibles.get(current_tenant(), campaign_id)
        work.rollback()
    assert stored["document"]["entities"]["npc:helix"]["backstory"] == "Helix survived the Seawall Collapse."


def test_an_authored_character_stays_authored_in_a_campaigns_own_copy() -> None:
    from app.apps.rpg.genesis.forge.campaign_lore_store import _merge_published_world_canon
    from app.apps.rpg.genesis.forge.runtime_lore_materialization import SceneLoreTarget, known_scene_entity

    world = {"entities": {"npc:seraphine": {"kind": "npc", "name": "Princess Seraphine", "canon_source": "published_world"}}}
    # The campaign stored the character before authorship was recorded, and a model later wrote a same-named copy.
    campaign = {"entities": {
        "npc:seraphine": {"kind": "npc", "name": "Princess Seraphine", "description": "Campaign notes."},
        "npc:princess-seraphine": {"kind": "npc", "name": "Princess Seraphine", "description": "A model's copy."},
    }}
    merged = _merge_published_world_canon(world, campaign, campaign_id="campaign:x")
    seraphine = merged["entities"]["npc:seraphine"]
    assert seraphine["canon_source"] == "published_world" and seraphine["description"] == "Campaign notes."
    assert scene_lore_entity_is_rich(seraphine)
    # A bare name meets the author's entity, not the copy.
    target = SceneLoreTarget(entity_id="Princess Seraphine", kind="entity", name="Princess Seraphine")
    assert known_scene_entity(merged["entities"], target)[0] == "npc:seraphine"


def test_a_written_dossier_keeps_its_targets_id() -> None:
    from app.apps.rpg.genesis.forge.runtime_lore_materialization import enrich_provisional_scene_lore

    class Gateway:
        def generate(self, *_args, **_kwargs):
            # The model names the same person under its own id.
            return _HELIX_BUNDLE.replace('"npc:helix"', '"npc:helix-the-supervisor"')

    session = _new_town_session()
    session["state"]["current_location"] = {}
    deferred: list = []
    bible, _ = materialize_scene_lore(
        {"entities": {}, "documents": []}, session, {"scene": {"present_npc_ids": ["npc:helix"]}},
        campaign_id="campaign:new-town", llm_gateway=False, deferred=deferred,
    )
    enriched, _ = enrich_provisional_scene_lore(
        bible, [target.as_dict() for target in deferred], campaign_id="campaign:new-town", llm_gateway=Gateway(),
    )
    assert "npc:helix-the-supervisor" not in enriched["entities"]
    assert enriched["entities"]["npc:helix"]["backstory"] == "Helix survived the Seawall Collapse."
    assert any("npc:helix" in row.get("entity_refs", []) and row["title"] == "Helix of the Docks" for row in enriched["documents"])


def test_a_world_compiled_from_lore_keeps_its_authors_people_and_places() -> None:
    """The Vesper playthrough: a place added to the lore was told as a settlement founded after a border war, two
    invented townsfolk lived in it, and each person met got a built-in page, one of them under Threats."""
    from app.apps.rpg.genesis.forge.campaign_lore_store import _merge_published_world_canon
    from app.apps.rpg.genesis.worlds.published_canon_projection import project_published_canon

    canon = {
        "documents": [{"document_id": "doc:places:overview", "title": "Places", "visibility": "public"}],
        "entities": {
            "place:tunnel": {"kind": "location", "name": "The Tunnel", "description": "A sealed run of track."},
            "npc:vale": {"kind": "npc", "name": "Vale", "description": "An inspector."},
        },
    }
    session = {**_new_town_session(), "simulation_state": {"world_model": {"npcs": {
        "person:hero_kin:1": {"name": "Tamsin Calder"}}}}}
    session["state"]["current_location"] = {"id": "place:tunnel", "name": "The Tunnel"}
    result = {"scene": {"location_id": "place:tunnel", "entities": ["Vale", "Tamsin Calder"],
                        "present_npc_ids": ["npc:vale", "person:hero_kin:1"]}}
    world = project_published_canon(canon, campaign_id="campaign:x", canon_revision=1)
    bible, report = materialize_scene_lore(_merge_published_world_canon(world, {}, campaign_id="campaign:x"), session,
                                           result, campaign_id="campaign:x", llm_gateway=False)
    assert report["created_entity_ids"] == ["person:hero_kin:1"]
    assert bible["entities"]["person:hero_kin:1"]["name"] == "Tamsin Calder"

    # A campaign that already holds such stand-ins gets the author's entries back.
    old, made = materialize_scene_lore({}, session, result, campaign_id="campaign:x", llm_gateway=False)
    assert len(made["created_entity_ids"]) == 5
    healed = _merge_published_world_canon(world, old, campaign_id="campaign:x")
    assert healed["entities"]["place:tunnel"]["description"] == "A sealed run of track."
    assert set(healed["entities"]) == {"place:tunnel", "npc:vale", "person:hero_kin:1"}
    assert {row["title"] for row in healed["documents"]} == {"Places", "Tamsin Calder"}


@pytest.mark.parametrize("confidence", ["published_canon", "high", None, [], 0.4])
def test_a_models_word_for_its_confidence_stops_no_narration(confidence) -> None:
    """The Hollowmere month: one background dossier's facts said ``"confidence": "published_canon"``, and every
    narration after it failed. Neither what is written now nor what a campaign already holds may do that."""
    from app.apps.rpg.genesis.forge.runtime_lore_materialization import SceneLoreTarget, _merge_bundle

    fact = {"id": "fact:hollis:1", "content": "Hollis Greyholt sells lamp oil.", "confidence": confidence, "keywords": "oil"}
    bible: dict = {}
    _merge_bundle(bible, {"facts": [fact], "entities": [], "documents": [], "relationships": []}, revision=2,
                  source_target=SceneLoreTarget(entity_id="npc:hollis", kind="npc", name="Hollis Greyholt", location_id=""))
    kept = bible["facts"][0]
    assert kept.get("confidence") == (0.4 if confidence == 0.4 else None) and kept["keywords"] == ["oil"]
    for held in (bible, {"facts": [fact]}):  # as it is written now, and as a campaign from before holds it
        snapshot = CampaignBibleSnapshot(campaign_id="c", revision=2, content_hash="h", document=held, provenance={},
                                         consistency_report={}, completeness={})
        record = next(row for row in campaign_bible_evidence(snapshot) if row.evidence_id == "fact:hollis:1")
        assert record.confidence == (0.4 if confidence == 0.4 else 1.0)

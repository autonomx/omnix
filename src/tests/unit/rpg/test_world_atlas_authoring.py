"""A world's atlas from its lore: proposed by the model, checked, adopted or discarded (docs/rpg/design/maps.md)."""

from __future__ import annotations

import copy
import importlib
import json
import zipfile
from pathlib import Path

import pytest

from app.apps.rpg.genesis.worlds import map_atlas_authoring as authoring
from app.apps.rpg.genesis.worlds import map_atlas_source as source
from app.apps.rpg.world.map_atlas_assembler import WORLD_MAP_ID, region_map_id

WORLD = "world:aurelia"
BUNDLE = (Path(__file__).resolve().parents[3].parent
          / "resources/examples/rpg/world-bundles/aurelia-echoes-beyond-the-gate.omnix-world.zip")


class _Store:
    """One world and its latest published revision, as the repository keeps them."""

    def __init__(self, *, metadata: dict | None = None, published: bool = True) -> None:
        document = json.loads(zipfile.ZipFile(BUNDLE).read("world.json"))["world_revisions"][-1]["document"]
        self.world = {"id": WORLD, "title": "Aurelia", "seed": 7, "status": "active", "metadata": dict(metadata or {})}
        self.revision = {"document": document} if published else None
        self.commits = 0

    def install(self, monkeypatch) -> None:
        store = self

        class _Scenarios:
            def get_world(self, context, world_id, for_update=False):
                return copy.deepcopy(store.world) if world_id == WORLD else None

            def latest_world_revision(self, context, world_id):
                return store.revision if world_id == WORLD else None

            def replace_world_metadata(self, context, world_id, metadata):
                store.world["metadata"] = copy.deepcopy(dict(metadata))

        class _Work:
            world_scenarios = _Scenarios()

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def rollback(self):
                pass

            def commit(self):
                store.commits += 1

        monkeypatch.setattr(importlib.import_module("app.persistence.unit_of_work"), "unit_of_work",
                            lambda database=None: _Work())
        monkeypatch.setattr("app.security.tenant_context.current_tenant", lambda: object())
        source.forget_world_map_inputs(WORLD)


def _proposer(answer: dict, seen: list | None = None):
    def propose(digest):
        if seen is not None:
            seen.append(digest)
        return {**copy.deepcopy(answer), "_route": {"provider": "test", "model": "atlas-1"}}
    return propose


ANSWER = {
    "art_style": "village", "sea": "east",
    "regions": [{"id": "region:cloudspine", "terrain": "tundra", "position": "north"}, {"id": "region:nowhere"}],
    "places": [{"location_id": "location:aurelia:moonroot-ruins", "kind": "site", "site": "castle"},
               {"location_id": "location:unknown", "kind": "town"}],
}


def test_the_digest_carries_the_lore_and_the_vocabularies(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    seen: list = []
    authoring.propose_world_atlas(WORLD, proposer=_proposer(ANSWER, seen))
    [digest] = seen
    assert {"region:cloudspine", "region:ashen-east"} <= {row["id"] for row in digest["regions"]}
    assert any(row["id"] == "location:aurelia:wayfarer-guild" for row in digest["places"])
    assert "tundra" in json.dumps(digest) and digest["starting_place"]


def test_a_proposal_is_checked_kept_for_the_author_and_adopted(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    state = authoring.propose_world_atlas(WORLD, proposer=_proposer(ANSWER))
    proposal = state["proposal"]
    assert state["adopted"] is None and state["derived"]["regions"] and state["corrections"] >= 2
    assert {"unknown_region:region:nowhere", "unknown_place:location:unknown"} <= set(proposal["findings"])
    assert proposal["route"] == {"provider": "test", "model": "atlas-1"}
    regions = {row["id"]: row for row in proposal["atlas"]["regions"]}
    assert regions["region:cloudspine"]["terrain"] == "tundra" and "region:nowhere" not in regions
    places = {row["location_id"]: row for row in proposal["atlas"]["places"]}
    assert "location:unknown" not in places

    adopted = authoring.adopt_world_atlas(WORLD)
    assert adopted["proposal"] is None and adopted["adopted"] == proposal["atlas"]
    published, _ = source.campaign_map_inputs({"manifest": {"world_id": WORLD}})
    assert published == proposal["atlas"]  # its campaigns draw from the adopted atlas


def test_a_proposal_can_be_discarded_and_adopting_nothing_is_refused(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    authoring.propose_world_atlas(WORLD, proposer=_proposer(ANSWER))
    assert authoring.discard_world_atlas_proposal(WORLD)["proposal"] is None
    with pytest.raises(ValueError, match="map_atlas_proposal_missing"):
        authoring.adopt_world_atlas(WORLD)
    assert "map_atlas" not in store.world["metadata"]


def test_a_world_without_a_published_revision_or_a_model_has_no_proposal(monkeypatch) -> None:
    _Store(published=False).install(monkeypatch)
    with pytest.raises(ValueError, match="world_not_published"):
        authoring.propose_world_atlas(WORLD, proposer=_proposer(ANSWER))
    with pytest.raises(LookupError):
        authoring.world_atlas_state("world:missing")

    store = _Store()
    store.install(monkeypatch)

    def unavailable(digest):
        raise authoring.AtlasProposalUnavailable("map_atlas_model_unavailable")

    assert authoring.make_world_atlas(WORLD, proposer=unavailable) is False
    assert store.world["metadata"]["map_atlas_proposal"]["error"] == "map_atlas_model_unavailable"
    assert authoring.atlas_attempted(store.world)  # World Forge tries it once


def test_world_forge_makes_and_adopts_the_atlas(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    assert not authoring.atlas_attempted(store.world)
    assert authoring.make_world_atlas(WORLD, proposer=_proposer(ANSWER)) is True
    assert store.world["metadata"]["map_atlas"]["regions"] and "map_atlas_proposal" not in store.world["metadata"]


def test_the_preview_draws_every_place_of_the_proposal(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    authoring.propose_world_atlas(WORLD, proposer=_proposer(ANSWER))
    world = authoring.world_atlas_preview(WORLD, WORLD_MAP_ID)
    assert world is not None and world.terrain is not None and world.art_style == "village"
    region = authoring.world_atlas_preview(WORLD, region_map_id("region:cloudspine"))
    assert region is not None and region.parent_map_id == WORLD_MAP_ID
    assert authoring.world_atlas_preview(WORLD, "region:generated:nowhere") is None
    assert authoring.world_atlas_preview(WORLD, WORLD_MAP_ID, which="adopted") is not None  # the derived plan


def test_the_atlas_keys_are_reserved_from_client_metadata() -> None:
    from app.apps.rpg.genesis.worlds.world_bundle import RESERVED_WORLD_METADATA_KEYS

    assert {authoring.ATLAS_KEY, authoring.PROPOSAL_KEY} <= set(RESERVED_WORLD_METADATA_KEYS)


def test_an_archived_world_is_refused_before_the_model_is_asked(monkeypatch) -> None:
    store = _Store()
    store.world["status"] = "archived"
    store.install(monkeypatch)
    seen: list = []
    with pytest.raises(ValueError, match="world_archived"):
        authoring.propose_world_atlas(WORLD, proposer=_proposer(ANSWER, seen))
    assert seen == [] and "map_atlas_proposal" not in store.world["metadata"]


def test_when_only_adopting_fails_the_proposal_waits_for_its_author(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)

    def refuse(world_id, *, database=None):
        raise RuntimeError("adopt failed")

    monkeypatch.setattr(authoring, "adopt_world_atlas", refuse)
    assert authoring.make_world_atlas(WORLD, proposer=_proposer(ANSWER)) is False
    proposal = store.world["metadata"]["map_atlas_proposal"]
    assert proposal["atlas"]["regions"] and "error" not in proposal


def test_a_bundle_carries_the_adopted_atlas_but_not_the_authors_proposal() -> None:
    from app.apps.rpg.genesis.worlds.world_bundle_export import _exported_world
    from app.apps.rpg.genesis.worlds.world_bundle_transform import _import_metadata

    metadata = {"map_atlas": {"art_style": "village"}, "map_atlas_proposal": {"route": {"model": "m"}}}
    exported = _exported_world({"id": WORLD, "workspace_id": "w", "metadata": metadata})
    assert "workspace_id" not in exported and exported["metadata"] == {"map_atlas": {"art_style": "village"}}
    imported = _import_metadata(metadata, source_world_id=WORLD, target_world_id="world:b", bundle_sha256="x")
    assert "map_atlas_proposal" not in imported and imported["map_atlas"] == {"art_style": "village"}


def test_a_drawing_that_fails_leaves_the_campaign_its_older_maps(monkeypatch) -> None:
    from app.apps.rpg.edge.api.feature_routes import rpg_map_routes

    def broken(session, *, atlas=None, lore=None):
        raise RuntimeError("terrain_smaller_than_map")

    monkeypatch.setattr("app.apps.rpg.genesis.worlds.map_atlas_source.campaign_map_inputs", lambda session: (None, None))
    monkeypatch.setattr("app.apps.rpg.world.map_drawn.drawn_maps", broken)
    assert rpg_map_routes._drawn_maps({"manifest": {"session_id": "s"}}) is None
    assert rpg_map_routes._drawn_definition({"manifest": {"session_id": "s"}}, "world:generated:atlas") is None


def test_the_atlas_routes_that_change_a_world_need_the_author_permission() -> None:
    from app.security.permissions import ROUTE_PERMISSIONS

    for action in ("proposal", "adopt", "discard"):
        assert ROUTE_PERMISSIONS[("POST", f"/api/rpg/worlds/{{world_id}}/map-atlas/{action}")] == "rpg:author"


def test_world_forge_marks_the_atlas_before_asking_and_the_answer_replaces_the_mark(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    assert authoring.mark_world_atlas_pending(WORLD) is True
    assert authoring.atlas_attempted(store.world) and authoring.atlas_pending(store.world)
    assert authoring.make_world_atlas(WORLD, proposer=_proposer(ANSWER)) is True
    assert not authoring.atlas_pending(store.world) and store.world["metadata"]["map_atlas"]["regions"]


def test_a_pending_mark_is_not_an_atlas_to_adopt(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    authoring.mark_world_atlas_pending(WORLD)
    with pytest.raises(ValueError, match="map_atlas_proposal_missing"):
        authoring.adopt_world_atlas(WORLD)
    assert "map_atlas" not in store.world["metadata"]


def test_a_failure_that_cannot_be_recorded_leaves_the_mark_and_never_raises(monkeypatch) -> None:
    store = _Store()
    store.install(monkeypatch)
    authoring.mark_world_atlas_pending(WORLD)

    def unavailable(digest):
        raise authoring.AtlasProposalUnavailable("map_atlas_model_unavailable")

    def unwritable(world_id, change, *, database=None):
        raise RuntimeError("database gone")

    monkeypatch.setattr(authoring, "_write_metadata", unwritable)
    assert authoring.make_world_atlas(WORLD, proposer=unavailable) is False
    assert authoring.atlas_pending(store.world)  # the next launch step tries it again


LORE_SHAPED = {  # a world published from its lore: places by bare id, filled in from their entities
    "canon": {"entities": {
        "reg:sumps": {"id": "reg:sumps", "kind": "region", "name": "The Sumps", "short_summary": "Crowded decks"},
        "loc:club": {"id": "loc:club", "kind": "location", "name": "The Rust Club", "region_id": "reg:sumps",
                     "description": "A club in a pump hall. A relay hides in its speakers.",
                     "hidden_truth": "A relay hides in its speakers."},
        "loc:market": {"id": "loc:market", "kind": "location", "name": "Neon Night Market", "region_id": "reg:sumps",
                       "description": "Stalls under the viaducts."},
    }},
    "topology": {"locations": ["loc:club", "loc:market", "loc:club:interior"], "starting_location_id": "loc:club",
                 "routes": [{"route_id": "route:club:interior", "source_location_id": "loc:club",
                             "target_location_id": "loc:club:interior"}]},
}


def test_a_world_written_as_lore_is_read_and_previewed(monkeypatch) -> None:
    """A world published from its lore lists its places by bare id and keeps their names, regions and descriptions
    in its entities, and its genre on the world: the maps read them all (a cyberpunk world was drawn as a village of
    nameless landmarks), never a place's hidden truth."""
    from app.apps.rpg.world.map_drawn import INTERIOR_PREFIX

    published, lore = source.atlas_inputs_from_revision(LORE_SHAPED, genre="cyberpunk")
    assert published is None and lore.genre.startswith("cyberpunk") and lore.region_names == {"reg:sumps": "The Sumps"}
    assert lore.place_text["loc:club"].startswith("The Rust Club. A club") and "relay" not in lore.place_text["loc:club"]

    store = _Store()
    store.world["genre"] = "cyberpunk"
    store.revision = {"document": LORE_SHAPED}
    store.install(monkeypatch)
    world = authoring.world_atlas_preview(WORLD, WORLD_MAP_ID, which="adopted")
    assert world is not None and world.art_style == "cyber"
    assert [item.child_map_id for item in world.objects] == [region_map_id("reg:sumps")]  # no region of nowhere
    district = authoring.world_atlas_preview(WORLD, region_map_id("reg:sumps"), which="adopted")
    child = {item.location_id: item.child_map_id for item in district.objects}  # type: ignore[union-attr]
    assert child["loc:market"] == INTERIOR_PREFIX + "loc:market" and "loc:club:interior" in child
    assert any(row["id"] == "loc:club" for row in authoring.lore_digest(store.world, *_graph_and_lore(monkeypatch))["places"])


def _graph_and_lore(monkeypatch):
    from app.persistence.unit_of_work import unit_of_work

    with unit_of_work() as work:
        _, graph, lore = authoring._inputs(work, object(), WORLD)
    return graph, lore


def test_a_regions_hidden_truth_never_reaches_the_atlas() -> None:
    """Review, 2026-12-05: a lore region with no summary keeps its hidden truth inside its description; the maps (and
    the model's digest) read only what anyone may know of it."""
    document = {**LORE_SHAPED, "canon": {"entities": {**LORE_SHAPED["canon"]["entities"], "reg:sumps": {
        "id": "reg:sumps", "kind": "region", "name": "The Sumps",
        "description": "Crowded decks under the pipes. The pumps are failing on purpose.",
        "hidden_truth": "The pumps are failing on purpose."}}}}
    _, lore = source.atlas_inputs_from_revision(document)
    assert "Crowded decks" in lore.region_text["reg:sumps"] and "on purpose" not in lore.region_text["reg:sumps"]


def test_a_revision_no_campaign_could_read_is_refused_not_an_error(monkeypatch) -> None:
    store = _Store()
    store.revision = {"document": {**LORE_SHAPED, "topology": {"locations": ["loc:club"], "routes": "not a list"}}}
    store.install(monkeypatch)
    monkeypatch.setattr("app.apps.rpg.genesis.worlds.published_world_setup.session_world_model",
                        lambda *args, **kwargs: (_ for _ in ()).throw(TypeError("bad revision")))
    with pytest.raises(ValueError, match="world_unreadable"):
        authoring.world_atlas_preview(WORLD, WORLD_MAP_ID)


def test_its_author_sees_a_hidden_place_on_the_preview(monkeypatch) -> None:
    store = _Store()
    store.revision["document"]["topology"]["locations"].append({
        "id": "location:aurelia:cairn", "name": "The Low Cairn", "region_id": "region:cloudspine", "hidden": True,
        "description": "A cave behind the falling water.", "roads": [{"to": "location:aurelia:skybridge-pass", "travel_time": "30 minutes"}]})
    store.install(monkeypatch)
    region = authoring.world_atlas_preview(WORLD, region_map_id("region:cloudspine"), which="adopted")
    assert region is not None and "location:aurelia:cairn" in {item.location_id for item in region.objects}
    _, lore = source.atlas_inputs_from_revision(store.revision["document"])
    assert "Cairn" not in repr(lore)  # the model that proposes an atlas never hears of it

"""Designing a place's inside off the request (docs/rpg/design/maps.md, roadmap §7 Q-16): claimed once, designed by the
model, checked, stored outside the campaign document; a failure leaves the role's plan."""

from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.worlds import map_interior_authoring as authoring
from app.apps.rpg.world.map_interior_design import checked_design, design_document

ANSWER = {
    "size": "small", "front": {"label": "Nave", "floor": "stone", "furniture": [
        {"kind": "star_pool", "label": "Star pool", "where": "center"}]},
    "new_pieces": [{"id": "star_pool", "label": "Star pool", "cells": [2, 2], "shapes": [
        {"type": "circle", "cx": 1, "cy": 1, "r": 0.9, "fill": "stone.base"},
        {"type": "circle", "cx": 1, "cy": 1, "r": 0.7, "fill": "water"},
        {"type": "poly", "points": [[1, 0.6], [1.3, 1], [1, 1.4], [0.7, 1]], "fill": "glow"}]}],
}


class _Store:
    def __init__(self, claimable: bool = True) -> None:
        self.claimable = claimable
        self.claims: list[tuple] = []
        self.finished: list[dict] = []
        self.redesigns: list[tuple] = []
        self.undone: list[tuple] = []

    def claim(self, context, scope, location_id, *, world_id, campaign_id, instructions=""):
        self.claims.append((scope, location_id, world_id, campaign_id))
        return f"claim:{len(self.claims)}" if self.claimable else None

    def redesign(self, context, scope, location_id, *, world_id, campaign_id, instructions, shown):
        self.redesigns.append((scope, location_id, world_id or campaign_id, instructions, shown))
        return "claim:redesign" if self.claimable else None

    def undo(self, context, scope, location_id):
        self.undone.append((scope, location_id))
        return True

    def finish(self, context, scope, location_id, *, design, claim, error="", model="", counted=True):
        self.finished.append({"scope": scope, "location_id": location_id, "design": design, "error": error,
                              "model": model, "counted": counted, "claim": claim})
        return True


@pytest.fixture
def store(monkeypatch):
    held = _Store()

    @contextmanager
    def work(database=None):
        yield SimpleNamespace(rpg_map_interior_designs=held, commit=lambda: None, rollback=lambda: None)

    import importlib

    monkeypatch.setattr(importlib.import_module("app.persistence.unit_of_work"), "unit_of_work", work)
    monkeypatch.setattr("app.security.tenant_context.current_tenant", lambda: SimpleNamespace(workspace_id="ws"))
    monkeypatch.setattr(authoring, "_DESIGNERS", SimpleNamespace(submit=lambda run, *args: run(*args)))
    authoring.forget_interior_designs()
    return held


def _request(**overrides):
    values = dict(campaign_id="campaign:1", world_id="world:1", scope="world:world:1", location_id="loc:shrine",
                  name="Shrine of the Fallen Star", description="A round shrine where a star fell into a pool.",
                  art_style="village", genre="storybook fantasy", library={})
    values.update(overrides)
    return authoring.request_interior_design(**values)


def test_a_claimed_place_is_designed_checked_and_stored_with_its_model(store):
    seen = []

    def designer(digest):
        seen.append(digest)
        return {**ANSWER, "_route": {"provider": "claude_cli", "model": "claude-sonnet-5-5"}}

    assert _request(designer=designer) is True
    assert store.claims == [("world:world:1", "loc:shrine", "world:1", None)]
    (finished,) = store.finished
    assert finished["error"] == "" and finished["model"] == "claude-sonnet-5-5"
    design, _ = checked_design(ANSWER)
    assert finished["design"] == design_document(design)
    digest = seen[0]
    assert digest["place"] == {"name": "Shrine of the Fallen Star", "description": "A round shrine where a star fell into a pool."}
    assert set(digest) == {"place", "art_style", "world", "world_pieces", "allowed"}


def test_a_failed_or_empty_answer_is_stored_as_a_failure_and_the_role_plan_stands(store):
    def broken(digest):
        raise authoring.DesignUnavailable("no_world_forge_model")

    def gone(digest):
        raise authoring.DesignUnavailable("provider_unavailable:claude_cli", counted=False)

    assert _request(designer=broken) is True
    assert _request(location_id="loc:inn", designer=lambda digest: {"back": []}) is True
    assert _request(location_id="loc:mill", designer=gone) is True
    assert [row["design"] for row in store.finished] == [None, None, None]
    assert "no_world_forge_model" in store.finished[0]["error"] and "no_front_room" in store.finished[1]["error"]
    # A model that was not there to ask does not use up one of the place's tries; a bad answer does.
    assert [row["counted"] for row in store.finished] == [True, True, False]
    # Each result is finished with the claim it was designed under, so a claim taken again is not overwritten.
    assert [row["claim"] for row in store.finished] == ["claim:1", "claim:2", "claim:3"]


def test_an_account_limit_or_a_dropped_call_uses_up_no_try_but_a_bad_answer_does(store):
    from app.providers.exceptions import RateLimitError
    from app.providers.structured.errors import (
        ProviderTransportError,
        ProviderTruncatedResponse,
        StructuredDecodeError,
        StructuredOutputExhausted,
    )

    def limited(digest):
        raise RateLimitError("five-hour limit reached")

    assert _request(designer=limited) is True
    assert store.finished[-1]["counted"] is False
    assert authoring.provider_side_failure(ProviderTransportError("cli exited"))
    assert not authoring.provider_side_failure(ProviderTruncatedResponse("too long"))
    assert not authoring.provider_side_failure(StructuredDecodeError("not json"))
    exhausted = StructuredOutputExhausted("spent", last_error=ProviderTransportError("cli exited"))
    assert authoring.provider_side_failure(exhausted.last_error)


def test_with_no_model_to_ask_a_place_is_not_claimed(store, monkeypatch):
    monkeypatch.setattr(authoring, "design_model_available", lambda: False)
    assert _request() is False
    assert store.claims == [] and store.finished == []


def test_a_place_already_claimed_or_without_a_description_is_not_designed_again(store):
    calls = []
    store.claimable = False
    assert _request(designer=lambda digest: calls.append(digest) or ANSWER) is False
    assert _request(description="   ", designer=lambda digest: calls.append(digest) or ANSWER) is False
    assert calls == [] and store.finished == []
    assert len(store.claims) == 1  # a place with no description is never claimed


def test_a_campaigns_own_place_is_claimed_for_the_campaign(store):
    assert _request(scope="campaign:campaign:1", designer=lambda digest: ANSWER) is True
    assert store.claims[0] == ("campaign:campaign:1", "loc:shrine", None, "campaign:1")


def test_stored_rows_give_designs_the_worlds_pieces_what_is_pending_and_what_is_settled():
    design, _ = checked_design(ANSWER)
    reuse = {"front": {"label": "Chapel", "floor": "wood", "furniture": [{"kind": "star_pool", "where": "center"}]}}
    rows = {
        ("world:w", "loc:shrine"): {"status": "ready", "design": design_document(design), "attempts": 1},
        ("campaign:c", "loc:chapel"): {"status": "ready", "design": reuse, "attempts": 1},
        ("world:w", "loc:inn"): {"status": "pending", "design": {}, "attempts": 1, "waiting": True},
        ("world:w", "loc:barn"): {"status": "pending", "design": {}, "attempts": 1, "waiting": False},
        ("world:w", "loc:forge"): {"status": "failed", "design": {}, "attempts": 2},
        ("world:w", "loc:mill"): {"status": "failed", "design": {}, "attempts": 1, "waiting": False},
        ("world:w", "loc:well"): {"status": "failed", "design": {}, "attempts": 1, "waiting": True},
    }
    found = authoring._designs_from_rows(rows, world_scope="world:w", campaign_scope="campaign:c")
    assert set(found.designs) == {"loc:shrine", "loc:chapel"}
    assert found.designs["loc:chapel"].drawings == design.drawings  # the campaign's design reuses the world's piece
    assert set(found.library) == {"piece:star_pool"}
    # The barn's claim went stale (its process stopped): it is neither being designed nor settled, so it is claimed
    # again when next drawn. The mill's try is due; the well's is not yet.
    assert found.pending == frozenset({"loc:inn"})
    assert found.settled == frozenset({"loc:shrine", "loc:chapel", "loc:forge", "loc:well"})
    assert found.scope_of("loc:shrine", frozenset({"loc:shrine"})) == "world:w"
    assert found.scope_of("loc:invented", frozenset({"loc:shrine"})) == "campaign:c"


def test_the_design_model_is_sonnet_on_the_claude_cli_and_the_routes_own_elsewhere(monkeypatch):
    from app.apps.rpg.genesis.worlds import generation_routing

    calls = []

    class _Gateway:
        def __init__(self, provider) -> None:
            pass

        def try_generate(self, messages, *, contract, model, retry_budget):
            calls.append(model)
            return SimpleNamespace(succeeded=True, value=authoring.InteriorDesignAnswer(**ANSWER), error=None)

    @contextmanager
    def admitted(provider, timeout_seconds):
        yield

    monkeypatch.setattr("app.providers.structured.StructuredOutputGateway", _Gateway)
    monkeypatch.setattr("app.providers.llm_admission.llm_admission", admitted)
    monkeypatch.setattr("app.providers.service.get_provider", lambda name: object())
    for provider, model in (("claude_cli", "sonnet"), ("lmstudio", "qwen-local")):
        monkeypatch.setattr(generation_routing, "resolve_world_forge_route",
                            lambda provider=provider, model=model: SimpleNamespace(provider=provider, model=model,
                                                                                    is_deterministic=False))
        answer = authoring.model_designer({"place": {}})
        assert answer["front"] == ANSWER["front"]
    assert calls == ["claude-sonnet-5-5", "qwen-local"]


def test_a_model_that_never_answered_is_not_a_bad_answer(monkeypatch):
    from app.apps.rpg.genesis.worlds import generation_routing
    from app.providers.structured.errors import ProviderTransportError, StructuredDecodeError, StructuredOutputExhausted

    errors = [StructuredOutputExhausted("spent", last_error=ProviderTransportError("cli exited")),
              StructuredDecodeError("not json")]

    class _Gateway:
        def __init__(self, provider) -> None:
            pass

        def try_generate(self, messages, *, contract, model, retry_budget):
            return SimpleNamespace(succeeded=False, value=None, error=errors.pop(0))

    @contextmanager
    def admitted(provider, timeout_seconds):
        yield

    monkeypatch.setattr("app.providers.structured.StructuredOutputGateway", _Gateway)
    monkeypatch.setattr("app.providers.llm_admission.llm_admission", admitted)
    monkeypatch.setattr("app.providers.service.get_provider", lambda name: object())
    monkeypatch.setattr(generation_routing, "resolve_world_forge_route",
                        lambda: SimpleNamespace(provider="claude_cli", model="sonnet", is_deterministic=False))
    outcomes = []
    for _ in range(2):
        with pytest.raises(authoring.DesignUnavailable) as raised:
            authoring.model_designer({"place": {}})
        outcomes.append((str(raised.value).split(":")[0], raised.value.counted))
    assert outcomes == [("model_unavailable", False), ("model_answer_invalid", True)]


def test_a_redesign_is_the_campaigns_own_with_the_players_note_and_the_design_shown(store):
    seen = []
    current, _ = checked_design(ANSWER)
    authoring.request_interior_redesign(
        scope="campaign:campaign:1", location_id="loc:shrine", name="Shrine", description="A round shrine.",
        art_style="village", genre="storybook", library={}, current=current,
        change="  A stage\nat the back\x07 " + "x" * 400, designer=lambda digest: seen.append(digest) or ANSWER)
    ((scope, location_id, campaign_id, note, shown),) = store.redesigns
    assert (scope, location_id, campaign_id) == ("campaign:campaign:1", "loc:shrine", "campaign:1")
    # The note goes as one plain line, cut short; the design shown now is kept to go back to.
    assert note.startswith("A stage at the back x") and len(note) == authoring.MAX_CHANGE_CHARS
    assert shown == design_document(current)
    digest = seen[0]
    assert digest["change"] == note and digest["current"]["front"] == shown["front"]
    assert set(digest["current"]) == {"size", "shape", "front", "back", "new_pieces"}
    assert store.finished[-1]["scope"] == "campaign:campaign:1" and store.finished[-1]["claim"] == "claim:redesign"


def test_a_redesign_refuses_while_designing_without_a_model_or_with_nothing_to_go_on(store, monkeypatch):
    values = dict(scope="campaign:campaign:1", location_id="loc:shrine", name="Shrine", description="A round shrine.",
                  art_style="village", genre="", library={}, current=None, designer=lambda digest: ANSWER)
    store.claimable = False
    with pytest.raises(authoring.RedesignRefused, match="design_in_progress"):
        authoring.request_interior_redesign(**values)
    with pytest.raises(authoring.RedesignRefused, match="nothing_to_design_from"):
        authoring.request_interior_redesign(**{**values, "description": " ", "change": " "})
    with pytest.raises(authoring.RedesignRefused, match="nothing_to_design_from"):
        authoring.request_interior_redesign(**{**values, "scope": "region:1"})
    monkeypatch.setattr(authoring, "design_model_available", lambda: False)
    with pytest.raises(authoring.RedesignRefused, match="no_design_model"):
        authoring.request_interior_redesign(**{**values, "designer": None})
    assert store.finished == []


def test_undo_goes_back_in_the_campaigns_own_scope_and_only_its_redesigns_are_undoable(store):
    assert authoring.undo_interior_redesign(scope="campaign:campaign:1", location_id="loc:inn") is True
    assert store.undone == [("campaign:campaign:1", "loc:inn")]
    design, _ = checked_design(ANSWER)
    rows = {
        ("world:w", "loc:shrine"): {"status": "ready", "design": design_document(design), "undoable": True},
        ("campaign:c", "loc:inn"): {"status": "ready", "design": design_document(design), "undoable": True},
        ("campaign:c", "loc:mill"): {"status": "pending", "design": {}, "undoable": True, "waiting": True},
    }
    found = authoring._designs_from_rows(rows, world_scope="world:w", campaign_scope="campaign:c")
    assert found.undoable == frozenset({"loc:inn"})
    assert "loc:inn" in found.digest and '"undoable": ["loc:inn"]' in found.digest
    # The world's author, viewing the world alone, undoes the world's own redesigns.
    authors = authoring._designs_from_rows({key: row for key, row in rows.items() if key[0] == "world:w"},
                                           world_scope="world:w", campaign_scope="")
    assert authors.undoable == frozenset({"loc:shrine"})


def test_an_authors_redesign_is_the_worlds_for_its_campaigns(store):
    current, _ = checked_design(ANSWER)
    authoring.request_interior_redesign(
        scope="world:world:1", location_id="loc:shrine", name="Shrine", description="A round shrine.",
        art_style="village", genre="", library={}, current=current, change="An altar of salt",
        designer=lambda digest: ANSWER)
    ((scope, _, owner, note, shown),) = store.redesigns
    assert (scope, owner, note, shown) == ("world:world:1", "world:1", "An altar of salt", design_document(current))
    assert store.finished[-1]["scope"] == "world:world:1"



def test_a_sites_digest_says_what_kind_of_site_it_is_and_offers_the_open_air() -> None:
    """Q-67: a site is designed as a building is, told its kind (the atlas's reading); only a site is offered the open
    shape, its edges and pieces in the water."""
    site = authoring.place_digest(name="Rust Docks", description="Salvage barges at the seawall.", art_style="cyber",
                                  genre="cyberpunk", library={}, site="port")
    assert site["place"]["site"] == "port"
    assert "open" in site["allowed"]["shape"] and site["allowed"]["edge"] == ["cliffs", "rock", "water"]
    assert "water" in site["allowed"]["where"]
    building = authoring.place_digest(name="The Rust Club", description="A club.", art_style="cyber", genre="cyberpunk",
                                      library={})
    assert "site" not in building["place"] and "edge" not in building["allowed"]
    assert "open" not in building["allowed"]["shape"] and "water" not in building["allowed"]["where"]

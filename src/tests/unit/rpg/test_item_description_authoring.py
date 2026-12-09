"""A thing's description written once for the world (roadmap §7 Q-129; genesis/worlds/item_description_authoring.py)."""
from __future__ import annotations

import importlib
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.apps.rpg.genesis.worlds import item_description_authoring as authoring


class _Store:
    def __init__(self) -> None:
        self.rows: dict[tuple, dict] = {}
        self.claims: list[tuple] = []
        self.finished: list[dict] = []

    def description(self, context, world_id, item_id, digest):
        return self.rows.get((world_id, item_id, digest))

    def claim(self, context, world_id, item_id, digest):
        key = (world_id, item_id, digest)
        if key in self.rows:
            return None
        self.claims.append(key)
        self.rows[key] = {"status": "pending", "description": "", "attempts": 1, "waiting": True}
        return f"claim:{len(self.claims)}"

    def finish(self, context, world_id, item_id, digest, *, claim, description, error="", model="", counted=True):
        self.finished.append({"key": (world_id, item_id, digest), "description": description, "error": error,
                              "model": model, "counted": counted})
        self.rows[(world_id, item_id, digest)] = {
            "status": "ready" if description is not None else "failed", "description": description or "",
            "attempts": 1, "waiting": description is None}
        return True


@pytest.fixture
def store(monkeypatch):
    held = _Store()

    @contextmanager
    def work(database=None):
        yield SimpleNamespace(rpg_item_descriptions=held, commit=lambda: None, rollback=lambda: None)

    monkeypatch.setattr(importlib.import_module("app.persistence.unit_of_work"), "unit_of_work", work)
    monkeypatch.setattr("app.security.tenant_context.current_tenant", lambda: SimpleNamespace(workspace_id="ws"))
    monkeypatch.setattr(authoring, "_WRITERS", SimpleNamespace(submit=lambda run, *args: run(*args)))
    monkeypatch.setattr(authoring, "_genre", lambda document, database=None: "rain-soaked neon city")
    return held


def _document(world_id: str = "world:vesper", **simulation) -> dict:
    base = {
        "player_state": {"location_id": "loc:station", "inventory_state": {"items": [
            {"item_id": "item:knife", "name": "Utility Knife", "category": "weapon", "quantity": 1}]}},
        "world_model": {"items": [
            {"id": "item:coldcase", "name": "Mnemonic Coldcase", "type": "equipment"},
            {"id": "item:lantern", "name": "Lantern", "type": "tool", "description": "A brass lantern."},
            {"id": "item:vault", "name": "Vault Key", "type": "key", "secret": True}]},
        "hero_knowledge": {"entries": {"item:coldcase": {"kind": "heard_of"}, "item:vault": {"kind": "heard_of"}}},
    }
    return {"manifest": {"world_id": world_id}, "simulation_state": {**base, **simulation}}


def _writer(seen: list):
    def write(prompt):
        seen.append(prompt)
        return {"description": "  A palm-sized case of frosted glass, cold to the touch, that keeps a memory sealed.  ",
                "_model": "default-model"}
    return write


def test_a_thing_without_a_description_is_written_once_for_the_world_and_kept(store):
    seen: list = []
    assert authoring.described_item(_document(), "item:coldcase", writer=_writer(seen)) == ("", True)
    assert seen == [{"thing": {"name": "Mnemonic Coldcase", "type": "equipment"}, "world": "rain-soaked neon city"}]
    assert store.finished[0]["model"] == "default-model" and store.finished[0]["counted"] is True
    # Shown again (by this campaign or another of the world): the kept words, with no model asked.
    again = authoring.described_item(_document(), "item:coldcase", writer=_writer(seen))
    assert again == ("A palm-sized case of frosted glass, cold to the touch, that keeps a memory sealed.", False)
    assert len(seen) == 1 and len(store.claims) == 1
    # Another world's thing of the same id is its own.
    authoring.described_item(_document("world:aurelia"), "item:coldcase", writer=_writer(seen))
    assert [key[0] for key in store.claims] == ["world:vesper", "world:aurelia"]


def test_a_carried_thing_of_no_world_entry_is_described_and_what_is_not_shown_never_is(store):
    seen: list = []
    assert authoring.described_item(_document(), "item:knife", writer=_writer(seen)) == ("", True)
    assert seen[0]["thing"] == {"name": "Utility Knife", "type": "weapon"}  # the pack's starting kit
    # One with its own description, a secret thing, one the hero does not know, and a campaign with no world: none.
    for item_id in ("item:lantern", "item:vault", "item:unknown"):
        assert authoring.described_item(_document(), item_id, writer=_writer(seen)) == ("", False)
    assert authoring.described_item(_document(""), "item:coldcase", writer=_writer(seen)) == ("", False)
    assert len(seen) == 1


def test_a_failed_or_unusable_answer_leaves_the_card_as_it_was(store):
    authoring.described_item(_document(), "item:coldcase", writer=lambda prompt: {"description": "Cold."})
    assert store.finished[0]["description"] is None and "description_unusable" in store.finished[0]["error"]

    def gone(prompt):
        raise authoring.DescriptionUnavailable("model_unavailable:ProviderError", counted=False)

    authoring.described_item(_document(), "item:knife", writer=gone)
    assert store.finished[1]["counted"] is False  # no model there: the try is given back


def test_the_key_is_the_things_own_details_and_the_answer_is_checked() -> None:
    row = {"id": "item:a", "name": "Rope", "type": "tool", "equipment": {"slot": "belt"}}
    assert authoring.item_digest(row) == authoring.item_digest({**row, "id": "item:b", "quantity": 4})
    assert authoring.item_digest(row) != authoring.item_digest({**row, "name": "Silk Rope"})
    assert authoring.checked_description('"A coil of\n hemp rope, frayed at one end."') == (
        "A coil of hemp rope, frayed at one end.")
    assert authoring.checked_description("Short.") is None
    assert authoring.checked_description('{"description": "nested json is not prose at all"}') is None
    assert authoring.checked_description("x" * 701) is None

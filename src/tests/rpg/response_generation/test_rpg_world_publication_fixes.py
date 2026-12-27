"""One press that puts right what a generated world is refused publication for: the model proposes, the publication
checks decide, and what they accept is saved together and signed as the model's."""
from __future__ import annotations

import copy
import json
import re
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.apps.rpg.edge.api.feature_routes.rpg_world_fix_routes import register_rpg_world_fix_routes
from app.apps.rpg.genesis.forge.world_forge_contract import CampaignTopicNode
from app.apps.rpg.genesis.worlds import generation_publication_fixes as fixes
from app.apps.rpg.genesis.worlds.generation_authorship_policy_signing import (
    bind_signed_authorship_policy,
    require_policy_bound_authorship,
)
from app.apps.rpg.genesis.worlds.generation_authorship_signing import attach_signed_human_authorship
from app.apps.rpg.genesis.worlds.generation_publication_edits import EditRefused, changes_between, edited_rows, entries
from app.apps.rpg.genesis.worlds.generation_publication_problems import PublicationProblem, PublicationProblems
from app.apps.rpg.genesis.worlds.play_section_publication import PlaySectionsRefused

NODES = [
    CampaignTopicNode(topic_id="history", title="History", category="lore", metadata={"field_definitions": [
        {"field_id": "name", "required": True, "value_type": "string"},
        {"field_id": "state", "required": True, "value_type": "string", "enum_values": ["ended", "continuing"]}]}),
    CampaignTopicNode(topic_id="links", title="Links", category="lore", dependencies=("history",), metadata={
        "field_definitions": [
            {"field_id": "name", "required": True, "value_type": "string"},
            {"field_id": "cause_ids", "required": True, "value_type": "entity_ref_list",
             "allowed_target_domains": ["history"]}]}),
]
RUN = {"run_id": "run:1", "world_id": "world:w", "status": "review", "graph": {"nodes": [node.as_dict() for node in NODES]}}
WORLD = {"id": "world:w", "title": "Hollow", "genre": "fantasy", "draft_revision": 1}
YEARS = {"id": "ent:history:1", "name": "The Drowned Years", "state": "ended", "short_summary": "The sea came in."}
SCHISM = {"id": "ent:history:2", "name": "The Schism", "state": "continuing", "short_summary": "The church broke."}
VOW = {"id": "ent:links:1", "name": "A vow", "cause_ids": ["ent:history:1"], "provenance": {"by": "x"},
       "dossier": {"sections": [{"title": "Past", "paragraphs": ["It was sworn after the Drowned Gallery disasters, in grief."]}]}}
NAME = PublicationProblem("claims", {"code": "unresolved_name", "subject_id": "ent:links:1", "message": "No such name."})
CAUSE = PublicationProblem("history", {"code": "no_effect", "item_id": "ent:history:2", "message": "It needs an effect."})


def _signed(topic_id: str, *entities: dict) -> dict:
    """A topic whose every word is attested: publication refuses one that isn't, and so does an edit of it."""
    return bind_signed_authorship_policy(attach_signed_human_authorship(
        {"topic_id": topic_id, "entities": copy.deepcopy(list(entities))}, event_id="edit:1"), {})


def _rows() -> list[dict]:
    return [{"topic_id": "history", "content_hash": "h1", "content": _signed("history", YEARS, SCHISM)},
            {"topic_id": "links", "content_hash": "h2", "content": _signed("links", VOW)}]


def _checked(_run, _world, rows) -> PublicationProblems:
    """The world's two faults, and one an edit can bring: an event that ended can't be the only cause left."""
    world = {entry_id: entry for entry_id, (_, entry) in entries(rows).items()}
    found = []
    if "Drowned Gallery" in json.dumps(world["ent:links:1"]):
        found.append(NAME)
    if "ent:history:2" not in world["ent:links:1"]["cause_ids"]:
        found.append(CAUSE)
    if world["ent:history:1"]["state"] != "ended":
        found.append(PublicationProblem("history", {"code": "never_ended", "item_id": "ent:history:1"}))
    return PublicationProblems(tuple(found))


NAMED = {"entity_id": "ent:links:1", "old_text": "the Drowned Gallery disasters", "new_text": "the Drowned Years"}
CAUSED = {"entity_id": "ent:links:1", "field": "cause_ids", "value": ["ent:history:1", "ent:history:2"]}


def _asker(*answers):
    """A model that gives these answers, one a call, and what it was asked."""
    asked: list[list[dict]] = []

    def ask(conversation):
        asked.append(copy.deepcopy(conversation))
        return {"edits": list(answers[min(len(asked), len(answers)) - 1]),
                "_route": {"provider": "p", "model": "m", "raw_response_hash": f"{len(asked):064d}"}}
    return ask, asked


@pytest.fixture(autouse=True)
def checks(monkeypatch):
    monkeypatch.setenv("OMNIX_RPG_AUTHORSHIP_SIGNING_KEY", "test-only-publication-fix-signing-key-over-32-bytes")
    monkeypatch.setattr(fixes, "publication_problems", _checked)
    monkeypatch.setattr(fixes, "_rehearsed", lambda draft, rows, database: None)
    monkeypatch.setattr(fixes, "_RUNNING", {})
    monkeypatch.setattr(fixes, "_RESULTS", {})


def _fixed(ask) -> fixes.Fixed:
    return fixes.fixed_world(fixes.Draft(RUN, WORLD, _rows()), ask=ask)


def test_edits_that_settle_every_problem_are_kept() -> None:
    ask, asked = _asker([NAMED, CAUSED])
    fixed = _fixed(ask)

    assert (fixed.found, fixed.left.problems, len(asked)) == (2, (), 1)
    rows = changes_between(_rows(), fixed.rows)
    assert [(row["name"], row["label"]) for row in rows] == [("A vow", "Cause"), ("A vow", "Past")]
    assert rows[0]["after"] == "The Drowned Years, The Schism"
    shown = json.loads(asked[0][1]["content"])
    assert {entry["id"] for entry in shown["entries"]} == {"ent:links:1", "ent:history:2"}
    assert [entry["id"] for entry in shown["related"]] == ["ent:history:1"]
    assert "provenance" not in json.dumps(shown["entries"])


def test_the_words_the_model_wrote_are_signed_as_its_own() -> None:
    fixed = _fixed(_asker([NAMED, CAUSED])[0])
    content = next(row["content"] for row in fixed.rows if row["topic_id"] == "links")

    require_policy_bound_authorship(content)
    ledger = {row["path"]: row["authorship_class"] for row in content["provenance"]["authorship"]["origin_ledger"]}
    assert ledger["/entities/0/dossier/sections/0/paragraphs/0"].startswith("llm")
    assert ledger["/entities/0/name"].startswith("human")


def test_an_edit_that_brings_a_new_problem_goes_back_with_why() -> None:
    ask, asked = _asker([NAMED, CAUSED, {"entity_id": "ent:history:1", "field": "state", "value": "continuing"}],
                        [NAMED, CAUSED])
    fixed = _fixed(ask)

    assert not fixed.left.problems
    assert "never_ended" in asked[1][-1]["content"]
    assert entries(fixed.rows)["ent:history:1"][1]["state"] == "ended"


def test_a_problem_nobody_can_settle_is_left_and_the_rest_is_kept() -> None:
    def ask(conversation):
        shown = json.loads(conversation[1]["content"])["problems"]
        edits = [NAMED] if [row["code"] for row in shown] == ["unresolved_name"] else [{**CAUSED, "value": ["ent:no:one"]}]
        return {"edits": edits, "_route": {"provider": "p", "model": "m", "raw_response_hash": "a" * 64}}

    fixed = _fixed(ask)
    assert [problem.issue["code"] for problem in fixed.left.problems] == ["no_effect"]
    ended = fixes._ended(fixed, [])
    assert (ended["status"], ended["problems"][0]["entity_name"]) == ("partly", "The Schism")


def test_a_model_that_never_helps_is_asked_a_bounded_number_of_times() -> None:
    ask, asked = _asker([])
    assert _fixed(ask).left.keys == _checked(RUN, WORLD, _rows()).keys
    assert len(asked) <= fixes.CALLS_MOST


@pytest.mark.parametrize(("edit", "why"), [
    ({"entity_id": "ent:links:1", "field": "id", "value": "ent:links:9"}, "can't be set"),
    ({"entity_id": "ent:links:1", "field": "mood", "value": "x"}, "no field mood"),
    ({"entity_id": "ent:links:1", "field": "cause_ids", "value": "ent:history:2"}, "same kind"),
    ({"entity_id": "ent:links:1", "field": "cause_ids", "value": ["ent:history:7"]}, "not in this world"),
    ({"entity_id": "ent:history:1", "field": "state", "value": "paused"}, "one of ended, continuing"),
    ({"entity_id": "ent:links:1", "old_text": "never said", "new_text": "x"}, "not found"),
    ({"entity_id": "ent:links:9", "field": "name", "value": "x"}, "not an entry"),
    ({"entity_id": "ent:links:1"}, "names a field"),
])
def test_an_edit_that_may_not_be_made_says_why(edit, why) -> None:
    with pytest.raises(EditRefused, match=why):
        edited_rows(_rows(), [edit], world=WORLD, run=RUN, sign=lambda _topic, _before, after: dict(after))


def test_a_plain_value_inside_an_object_is_set_by_its_path() -> None:
    def made(field, value):
        rows = _rows()
        rows[0]["content"]["entities"][0]["polity"] = {"kit": "feudal", "offices": {"ruler": {"holder": "Mara"}}}
        return entries(edited_rows(rows, [{"entity_id": "ent:history:1", "field": field, "value": value}], world=WORLD,
                                   run=RUN, sign=lambda _topic, _before, after: dict(after)))["ent:history:1"][1]["polity"]

    assert made("polity.offices.ruler.holder", "Oren") == {"kit": "feudal", "offices": {"ruler": {"holder": "Oren"}}}
    for field, value in (("polity.offices", "x"), ("polity.crown", "x"), ("polity.kit", 3), ("dossier.x", "x")):
        with pytest.raises(EditRefused, match="that can be set|same kind"):
            made(field, value)


def test_what_only_the_whole_world_is_refused_for_is_put_right_too(monkeypatch) -> None:
    """The checks name nothing, yet the world put together is refused: that is asked about, and asked again after."""
    monkeypatch.setattr(fixes, "publication_problems", lambda *_: PublicationProblems(()))
    seen = []

    def rehearsed(_draft, rows, _database):
        seen.append(rows)
        ended = entries(rows)["ent:history:2"][1]["state"] == "ended"
        return None if ended else PlaySectionsRefused(["politics:ent:history:2: it rules nothing", "economy: no seller"])
    monkeypatch.setattr(fixes, "_rehearsed", rehearsed)
    ask, asked = _asker([{"entity_id": "ent:history:2", "field": "state", "value": "ended"}])
    fixed = _fixed(ask)

    assert (fixed.found, fixed.left.problems, len(asked), len(seen)) == (2, (), 1, 2)
    assert [entry["id"] for entry in json.loads(asked[0][1]["content"])["entries"]] == ["ent:history:2"]


def test_what_the_whole_world_is_still_refused_for_is_said_plainly(monkeypatch) -> None:
    monkeypatch.setattr(fixes, "publication_problems", lambda *_: PublicationProblems(()))
    monkeypatch.setattr(fixes, "_rehearsed", lambda *_: PlaySectionsRefused(["politics:ent:history:2: it rules nothing"]))
    ended = fixes._ended(_fixed(_asker([])[0]), [])

    assert ended["status"] == "stuck"
    assert [(row["entity_name"], row["message"]) for row in ended["problems"]] == [("The Schism", "it rules nothing")]


def test_a_new_name_is_said_wherever_the_old_one_was() -> None:
    rows = _rows()
    rows[1]["content"]["entities"][0]["short_summary"] = "Sworn after The Drowned Years."
    after = edited_rows(rows, [{"entity_id": "ent:history:1", "field": "name", "value": "The Salt Years"}],
                        world=WORLD, run=RUN, sign=lambda _topic, _before, content: dict(content))
    assert entries(after)["ent:links:1"][1]["short_summary"] == "Sworn after The Salt Years."


# -- the job and its route --------------------------------------------------------------------------------------------
class _Store:
    """A finished run's world, the saves made to it, and a pool that runs what it is given when told to."""

    def __init__(self, monkeypatch) -> None:
        self.run, self.saves, self.jobs, self.fail, self.commits = dict(RUN), [], [], "", 0
        self.model = True
        store = self

        class _Work:
            world_generation = SimpleNamespace(
                get=lambda context, run_id: store.run if run_id == "run:1" else None,
                list_topics=lambda context, **_: _rows(), list_topic_results=lambda context, **_: [])

            def rollback(self): ...

            def commit(self):
                store.commits += 1

        @contextmanager
        def unit_of_work(_database=None):
            yield _Work()

        def save(world_id, topic_id, entity_id, **said):
            if store.fail:
                raise ValueError(store.fail)
            store.saves.append((topic_id, entity_id, said))
            return {"topic": {"content_hash": f"after-{len(store.saves)}"}}

        monkeypatch.setattr(fixes, "unit_of_work", unit_of_work)
        monkeypatch.setattr("app.persistence.transaction_binding.share_transaction", lambda work: nullcontext())
        monkeypatch.setattr(fixes, "current_tenant", lambda: SimpleNamespace(workspace_id="w1"))
        monkeypatch.setattr(fixes, "require_publication_run_ready", lambda run: None)
        monkeypatch.setattr(fixes, "require_world_writable", lambda *_: WORLD)
        monkeypatch.setattr(fixes, "_compilation_run", lambda run, results, **_: run)
        monkeypatch.setattr(fixes, "design_model_available", lambda: store.model)
        monkeypatch.setattr(fixes, "_store_replacement", save)
        monkeypatch.setattr(fixes, "_FIXERS", SimpleNamespace(submit=lambda call, *args: store.jobs.append(lambda: call(*args))))
        self.ask, self.asked = _asker([NAMED, CAUSED])
        monkeypatch.setattr(fixes, "model_asker", lambda conversation: store.ask(conversation))
        app = FastAPI()
        register_rpg_world_fix_routes(app.router)
        self.client = TestClient(app)

    def press(self, run_id: str = "run:1"):
        return self.client.post(f"/api/rpg/world-generation/{run_id}/fixes")

    def state(self) -> dict:
        return self.client.get("/api/rpg/world-generation/run:1/fixes").json()


@pytest.fixture
def store(monkeypatch) -> _Store:
    return _Store(monkeypatch)


def _operations_the_history_takes() -> set[str]:
    """What the database lets an entry's history say was done: the newest migration that lists them."""
    folder = Path(fixes.__file__).parents[2] / "migrations"
    lists = [found for path in sorted(folder.glob("*world_entity_history*.sql"))
             for found in re.findall(r"operation IN \(([^)]*)\)", path.read_text(encoding="utf-8"), re.IGNORECASE)]
    return set(re.findall(r"'(\w+)'", lists[-1]))


def test_a_press_fixes_the_world_behind_it_and_saves_it_once(store) -> None:
    assert store.press().json()["running"] is True
    assert store.press().json()["running"] is True  # a second press changes nothing
    assert len(store.jobs) == 1
    store.jobs[0]()

    state = store.state()
    assert (state["running"], state["result"]["status"], state["result"]["problems"]) == (False, "fixed", [])
    assert {row["entity_id"] for row in state["result"]["changes"]} == {"ent:links:1"}
    assert [(topic, entry) for topic, entry, _ in store.saves] == [("links", "ent:links:1")]
    said = store.saves[0][2]
    assert said["operation"] in _operations_the_history_takes()
    assert (said["expected_content_hash"], said["mark_dependents"], store.commits) == ("h2", False, 1)
    assert said["model_route"]["raw_response_hash_kind"] == "provider_response"


def test_a_world_changed_meanwhile_keeps_its_authors_words(store) -> None:
    store.press()
    store.fail = "world_topic_content_conflict:links"
    store.jobs[0]()
    result = store.state()["result"]
    assert (result["status"], result["reason"], result["changes"], store.commits) == ("failed", "world_changed", [], 0)


def test_a_model_that_goes_away_is_said(store) -> None:
    def ask(_conversation):
        raise fixes.FixesUnavailable("model_answer_invalid:empty")
    store.ask = ask
    store.press()
    store.jobs[0]()
    result = store.state()["result"]
    assert (result["status"], result["reason"], len(result["problems"])) == ("stuck", "model_unavailable", 2)


def test_what_cannot_be_started_says_why(store) -> None:
    assert store.press("run:none").status_code == 404
    store.run["plan"] = {"publication": {"revision": 1}}
    refused = store.press()
    assert (refused.status_code, refused.json()["detail"]["error"]) == (409, "world_published")
    store.run["plan"], store.model = {}, False
    refused = store.press()
    assert (refused.status_code, refused.json()["detail"]["error"]) == (503, "no_model")
    assert not store.jobs

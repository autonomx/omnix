"""A forged world's main story drafted from its lore (genesis/worlds/main_story_drafting.py; world-forge.md, 4b)."""
from __future__ import annotations

import json

from app.apps.rpg.genesis.worlds.main_story_drafting import REPAIRS, draft_main_story, story_digest

CANON = {
    "characters": [{"id": "npc:sabeth", "name": "Sabeth Oduya", "biography": "An inspector copying ledgers.",
                    "secrets": ["She keeps a second set of copies."]}],
    "groups": [{"id": "group:consortium", "name": "Charter Holding Consortium", "summary": "Holds the charters."}],
    "quests": [{"id": "quest:ledgers", "name": "The Revoked Ledgers", "summary": "Find who lost their passes."}],
}
STORY = {"title": "The Charter Ledgers", "premise": "The Consortium rewrites who may live in the Spire.",
         "question": "Will the revoked be named before the audit closes?",
         "force": {"id": "group:consortium", "aims": "Full tier enforcement", "hidden_aims": "Erase the uprising"},
         "opening": ["quest:ledgers"], "epic_facts": []}


def test_the_digest_offers_what_a_story_may_name_and_no_secret() -> None:
    digest = story_digest({"title": "Neon", "genre": "cyberpunk", "tone": "tense"}, CANON, "A city of spires.")
    assert {row["id"] for row in digest["forces"]} == {"npc:sabeth", "group:consortium"}
    assert digest["quests"] == [{"id": "quest:ledgers", "title": "The Revoked Ledgers",
                                 "summary": "Find who lost their passes."}]
    assert "second set" not in json.dumps(digest)  # a speaker's secrets are never sent to the model


def test_the_digest_leaves_out_a_quest_that_only_an_old_story_opens() -> None:
    """The fifth review: the writer read it, could put it in the premise, and was refused if it opened with it."""
    canon = {**CANON, "quests": [*CANON["quests"], {"id": "quest:ladder", "name": "Where the Ladder Comes Out",
                                                    "summary": "Ned climbed out of the quarry."}],
             "old_stories": [{"id": "s", "comes_of_it": [{"kind": "fact", "fact": "k"}]}],
             "fact_effects": [{"when": {"k": True}, "quest": {"opens": "quest:ladder"}}]}
    digest = story_digest({"title": "Neon"}, canon, "")
    assert [row["id"] for row in digest["quests"]] == ["quest:ledgers"]
    assert "adder" not in json.dumps(digest)


def test_a_story_that_names_what_the_world_lacks_is_sent_back_with_the_reason() -> None:
    asked: list[list[dict[str, str]]] = []

    def drafter(conversation):
        asked.append(list(conversation))
        if len(asked) == 1:
            return {**STORY, "force": {"id": "group:nobody"}, "_route": {"provider": "claude_cli", "model": "haiku"}}
        return STORY

    drafted = draft_main_story({"forces": []}, CANON, drafter=drafter)
    assert drafted["story"]["force"]["id"] == "group:consortium" and drafted["repairs"] == 1
    assert drafted["route"] == {"provider": "claude_cli", "model": "haiku"}
    assert "group:nobody" in asked[1][-1]["content"]  # the repair names what the check refused


def test_a_story_that_never_fits_leaves_the_world_without_one() -> None:
    calls = []

    def drafter(conversation):
        calls.append(1)
        return {**STORY, "opening": ["quest:none"]}

    drafted = draft_main_story({}, CANON, drafter=drafter)
    assert drafted["story"] is None and "opening quest" in drafted["refused"] and len(calls) == 1 + REPAIRS


def test_a_proposed_story_is_checked_but_left_for_the_author_to_save(monkeypatch) -> None:
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds import main_story_drafting

    world = {"id": "world:neon", "title": "Neon", "genre": "cyberpunk", "metadata": {}}
    monkeypatch.setattr(main_story_drafting, "_inputs", lambda world_id, database: (world, {"canon": CANON}))
    monkeypatch.setattr(main_story_drafting, "atlas_inputs_from_revision",
                        lambda document, genre: (None, SimpleNamespace(genre="A city of spires.")))
    saved: list[object] = []
    monkeypatch.setattr(main_story_drafting, "save_main_story", lambda *args, **kwargs: saved.append(args))
    monkeypatch.setattr(main_story_drafting, "_write_metadata", lambda *args, **kwargs: saved.append(args))

    proposed = main_story_drafting.propose_world_main_story("world:neon", drafter=lambda conversation: STORY)
    assert proposed["story"]["force"]["id"] == "group:consortium" and proposed["refused"] == ""
    assert saved == []  # nothing is saved: the author accepts it on the Stories page, or not

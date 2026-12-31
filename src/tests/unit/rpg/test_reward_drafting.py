"""What a quest's rewards are, said by code and by a model and held against the world
(docs/rpg/design/after-hollowmere-plan.md, 5): what the checks refuse, what the model is shown, and how what World
Forge said comes into a publication."""
from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.forged_rewards import FORGED_KEY, with_rewards
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections, publication_hash)
from app.apps.rpg.genesis.worlds.promise_checks import giving_nothing, lines_without_a_kind, unkinded_findings
from app.apps.rpg.genesis.worlds.reward_drafting import REPAIRS, draft_rewards, quests_to_draft
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document
from tests.unit.rpg.test_finds_authoring import LETTER, MILL, SEXTON, TEXTS, YARD, _revision

BOAT, WAKE = "quest:boat", "quest:wake"
SECRET = "Pavel robs the graves he digs at night."
QUESTS = {
    BOAT: {"kind": "quest", "name": "The Mended Boat", "objective": "Bring the skiff to the mill.", "giver_id": SEXTON,
           "locations": [MILL], "rewards": ["5 silver from the sexton", "Pavel's trust", "a night at the mill, and a pass for the ferry"]},
    WAKE: {"kind": "quest", "name": "The Wake", "objective": "Sit with the dead.", "locations": [YARD], "rewards": ["A folded letter"]}}
NIGHT = {"provider_id": SEXTON, "location_id": YARD, "sells": [
    {"offer_key": "night", "service": "lodging", "name": "A night by the mill's fire", "price": {"silver": 1}}]}
TRUST = {"line": 1, "kind": "standing", "what": SEXTON, "amount": 6}
BED = {"line": 2, "kind": "right", "what": f"{SEXTON}|night", "days": 0}
FERRY = {"line": 2, "kind": "right", "opens": "ferry-pass", "thing": {"name": "Ferry Pass", "type": "token", "effect": "The ferryman takes it."}}
GOOD = {"rewards": [TRUST, BED, FERRY]}


def _world_of(quests: Mapping[str, Any] = QUESTS, **canon: Any) -> Any:
    """A river town whose ferry asks for a pass and whose sexton sells a bed."""
    bare = _revision(**copy.deepcopy(dict(quests)))
    lore = copy.deepcopy(bare.canon)
    lore["entities"][SEXTON]["secrets"] = [SECRET]
    topology = {**bare.topology, "routes": [{"id": "road:1", "from": YARD, "to": MILL, "requires": ["ferry-pass"]}]}
    return compile_world_revision(world_id="world:x", revision=1, title="X", entity_manifest={}, topology=topology,
                                  canon={**lore, "economy": {"providers": [NIGHT]}, "texts": TEXTS, **canon})


class _Model:
    """Gives its answers in order, the last again and again, and keeps what it was sent."""

    def __init__(self, *answers: Any) -> None:
        self.answers, self.sent = list(answers), []

    def __call__(self, call: str, conversation: list[dict[str, str]]) -> Mapping[str, Any]:
        self.sent.append(copy.deepcopy(conversation))
        return copy.deepcopy(self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])


def _drafted(*answers: Any, quest: str = BOAT, world: Any = None) -> tuple[dict[str, Any], _Model]:
    model = _Model(*answers)
    return draft_rewards(world or _world_of(), {"title": "X"}, quest, overview="A river town.", ask=model), model


def _with(quest: str, *promises: dict[str, Any], world: Any = None, **more: Any) -> list[str]:
    """What a release would refuse of a quest that promises these."""
    revision = world or _world_of()
    made = {"quest_id": quest, "promises": [dict(row) for row in promises], **more}
    after = revision.model_copy(update={"canon": with_rewards(revision.canon, made)})
    return [row for row in play_section_release_findings(after) if row not in play_section_release_findings(revision)]


def test_code_says_what_the_words_leave_no_doubt_of_and_a_model_the_rest() -> None:
    made, model = _drafted(GOOD)
    [conversation], proposal = model.sent, made["proposal"]
    digest = json.loads(conversation[1]["content"])
    assert [row["words"] for row in digest["lines"]] == ["Pavel's trust", "a night at the mill, and a pass for the ferry"]
    assert [row["kind"] for row in digest["given_already"]] == ["coin"]
    assert [(row["kind"], row.get("copper"), row.get("by"), row.get("person")) for row in proposal["promises"][:2]] \
        == [("coin", 50, None, None), ("standing", None, 6, SEXTON)]
    bed, ferry = proposal["promises"][2:]
    assert bed["fact"] == proposal["sets"][0]["fact"] and proposal["fact_effects"][0]["waive"]["offer"] == "night"
    assert ferry["thing"]["permit"] == "ferry-pass" and ferry["thing"]["id"].startswith("item:")
    revision = _world_of()
    after = revision.model_copy(update={"canon": with_rewards(revision.canon, proposal)})
    assert list(play_section_release_findings(after)) == [] and quests_to_draft(after.canon) == [WAKE]


def test_nobody_is_asked_of_a_quest_whose_words_say_it_all() -> None:
    made, model = _drafted(GOOD, quest=WAKE)
    assert model.sent == [] and made["proposal"]["promises"] == [{"line": "A folded letter", "kind": "item", "item": LETTER}]


def test_the_model_never_sees_a_secret() -> None:
    _, model = _drafted(GOOD)
    assert SECRET not in json.dumps(model.sent)


@pytest.mark.parametrize(("answer", "said"), [
    ({"rewards": [TRUST]}, "line 2 has no reward"),
    ({"rewards": [{**TRUST, "what": "npc:nobody"}, BED]}, "npc:nobody is none of people or groups"),
    ({"rewards": [TRUST, {**BED, "what": "npc:nobody|night"}]}, "is none of offers"),
    ({"rewards": [TRUST, {**FERRY, "opens": "moon-pass"}]}, "moon-pass is none of passes"),
    ({"rewards": [TRUST, {**BED, "only_for": "report/3"}]}, "only_for names no choice"),
    ({"rewards": [TRUST, {"line": 2, "kind": "item", "thing": {"name": "A Stone", "type": "tool"}}]}, "gives a thing with no use: A Stone"),
    ({"rewards": [TRUST, {"line": 2, "kind": "item", "thing": {"name": "A Pit Pass", "type": "amulet"}}]}, "amulet is no type of thing"),
    ({"rewards": [TRUST, {"line": 2, "kind": "item", "thing": {"name": "Grey Draught", "type": "potion"}}]}, "nothing comes of drinking"),
    ({"rewards": [TRUST, {"line": 2, "kind": "world", "what": "the war"}]}, "is no place with a text"),
])
def test_what_does_not_hold_goes_back_with_why(answer: dict[str, Any], said: str) -> None:
    made, model = _drafted(answer, GOOD)
    assert len(model.sent) == 2 and said in model.sent[1][-1]["content"] and made["proposal"]


def test_a_type_the_game_has_not_got_is_said_to_be_why_a_thing_has_no_use() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.genesis.worlds.play_sections_rewards import PromisedThing
    from app.apps.rpg.genesis.worlds.promise_checks import _useless

    def why(kind: str) -> str:
        thing = PromisedThing(id="item:light", name="Salvager's Lantern", type=kind)
        return _useless(SimpleNamespace(canon={}, items={"item:light": thing.model_dump()}), thing)

    assert why("tool") == "" and "no type of thing called lantern" in why("lantern")


def test_what_holds_is_proposed_when_the_rest_never_fits_with_why() -> None:
    stone = {"line": 2, "kind": "item", "thing": {"name": "A Stone", "type": "tool"}}
    for answer, said in (({"rewards": [TRUST]}, "line 2 has no reward"), ({"rewards": [TRUST, BED, stone]}, "A Stone")):
        made, model = _drafted(answer)
        assert len(model.sent) == 1 + REPAIRS and said in made["refused"]
        assert [row["kind"] for row in made["proposal"]["promises"]] == ["coin", "standing"]
        assert not made["proposal"].get("sets") and not made["proposal"].get("fact_effects")


def test_a_line_something_comes_of_is_not_also_only_said() -> None:
    story = {"line": 2, "kind": "story"}
    made, _ = _drafted({"rewards": [TRUST, {**story, "line": 1}, story, story]})
    assert [row["kind"] for row in made["proposal"]["promises"]] == ["coin", "standing", "story"]


def test_a_quest_nothing_real_comes_of_is_asked_for_something() -> None:
    quests = {BOAT: {**QUESTS[BOAT], "rewards": ["the town remembers"]}}
    story = {"rewards": [{"line": 1, "kind": "story"}]}
    own = {"rewards": [*story["rewards"], {"line": 0, "words": "a purse from the parish", "kind": "coin"}]}
    made, model = _drafted(story, own, world=_world_of(quests))
    assert "nothing the quest gives is real" in model.sent[1][-1]["content"]
    assert [row["kind"] for row in made["proposal"]["promises"]] == ["story", "coin"] and made["proposal"]["promises"][1]["copper"] >= 50


def test_a_change_in_the_world_is_one_somebody_can_see() -> None:
    seen = {"line": 2, "kind": "world", "what": MILL, "text": "Two cups stand by a lit fire."}
    made, _ = _drafted({"rewards": [TRUST, seen]})
    [fact], [effect] = made["proposal"]["sets"], made["proposal"]["fact_effects"]
    assert effect["when"] == {fact["fact"]: True} and effect["place"] == {"location": MILL, "line": "Two cups stand by a lit fire."}


@pytest.mark.parametrize(("promise", "more", "said"), [
    ({"line": "x", "kind": "item", "item": "item:none"}, {}, "gives something the world does not have: item:none"),
    ({"line": "x", "kind": "standing", "person": "npc:none", "by": 3}, {}, "gives something the world does not have: npc:none"),
    ({"line": "x", "kind": "world", "fact": "mill-lit"}, {}, "nothing it ends in sets mill-lit"),
    ({"line": "x", "kind": "world", "fact": "mill-lit"}, {"sets": [{"fact": "mill-lit"}]}, "a change nothing answers to"),
    ({"line": "x", "kind": "right", "fact": "free"}, {"sets": [{"fact": "free"}]}, "a right nobody honours"),
    ({"line": "x", "kind": "coin", "copper": 1, "ending": "told"}, {}, "is for an ending the quest does not have: told"),
    ({"line": "x", "kind": "coin", "copper": 1, "step": "none", "way": 0}, {}, "is for a step or a way"),
    ({"line": "a purse", "kind": "coin", "copper": 90000}, {}, "a quest of its level pays at most"),
])
def test_a_promise_the_world_could_not_keep_is_refused(promise: dict[str, Any], more: dict[str, Any], said: str) -> None:
    [finding] = _with(BOAT, promise, **more)
    assert finding.startswith(f"play_section_bad_promise:quests:{BOAT}:") and said in finding


def test_a_sum_the_author_wrote_out_is_the_authors() -> None:
    quests = {BOAT: {**QUESTS[BOAT], "rewards": ["900 gold"]}}
    assert _with(BOAT, {"line": "900 gold", "kind": "coin", "copper": 90000}, world=_world_of(quests)) == []


def test_a_line_without_a_kind_and_a_quest_that_gives_nothing_are_named() -> None:
    canon = _world_of().canon
    assert set(lines_without_a_kind(canon)) == {BOAT, WAKE} and set(giving_nothing(canon)) == {BOAT, WAKE}
    assert f"play_section_unkinded_reward:quests:{WAKE}:A folded letter" in unkinded_findings(canon)
    told = with_rewards(canon, {"quest_id": WAKE, "promises": [{"line": "A folded letter", "kind": "story"}]})
    assert f"play_section_nothing_real:quests:{WAKE}" in unkinded_findings(told)
    assert list(play_section_release_findings(_world_of())) == []  # a world published before still starts


def _published(world: Mapping[str, Any]) -> Any:
    revision = _world_of()
    return merge_authored_play_sections(revision, compile_world_release(revision, release=1), authored_play_sections(world), world=world)[0]


def test_what_world_forge_said_is_written_into_a_publication_until_its_author_has_quests_there() -> None:
    proposal = _drafted(GOOD)[0]["proposal"]
    gone = {"quest_id": WAKE, "promises": [{"line": "A folded letter", "kind": "item", "item": "item:burned"}]}
    world = {"title": "X", "metadata": {FORGED_KEY: {"left": [], "quests": [proposal, gone]}}}
    rows = {row["id"]: row for row in _published(world).canon["quests"]}
    assert len(rows[BOAT]["promises"]) == 4 and not rows[WAKE].get("promises")  # what no longer fits stays out
    assert publication_hash(None, world) != publication_hash(None, {"metadata": {}})
    document = play_sections_document(_world_of().canon)
    own = {**world, "metadata": {**world["metadata"], PLAY_SECTIONS_KEY: {"document": {**document, "quests": [
        {"id": WAKE, "promises": [{"line": "A folded letter", "kind": "item", "item": LETTER}]}]}}}}
    rows = {row["id"]: row for row in _published(own).canon["quests"]}
    assert not rows[BOAT].get("promises") and rows[WAKE]["promises"][0]["item"] == LETTER


def test_a_draft_from_before_quests_were_a_section_keeps_what_answers_to_a_forged_reward() -> None:
    proposal = _drafted(GOOD)[0]["proposal"]
    assert proposal["fact_effects"]
    forged = {FORGED_KEY: {"left": [], "quests": [proposal]}}
    published = _published({"title": "X", "metadata": forged})
    document = {key: value for key, value in play_sections_document(_world_of().canon).items() if key != "quests"}
    world = {"title": "X", "metadata": {**forged, PLAY_SECTIONS_KEY: {"document": document}}}
    again = merge_authored_play_sections(published, compile_world_release(published, release=1),
                                         authored_play_sections(world), world=world)[0]
    assert again.canon["fact_effects"] == published.canon["fact_effects"]  # once each, and it is not refused

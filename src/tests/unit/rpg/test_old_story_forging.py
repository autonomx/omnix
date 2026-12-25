"""World Forge's old stories (docs/rpg/design/finds-and-old-stories.md, section 10): written in two calls from what a
world has, held against it, read by somebody who isn't told the truth, and written into the world's publications."""
from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.genesis.worlds import old_story_authoring as authoring
from app.apps.rpg.genesis.worlds.forged_old_stories import FORGED_KEY, with_forged
from app.apps.rpg.genesis.worlds.old_story_drafting import MOST_CALLS, built, draft_old_stories, story_digest, world_of
from app.apps.rpg.genesis.worlds.old_story_prompts import HIDDEN_KINDS, KINDS, OldStoryUnavailable
from app.apps.rpg.genesis.worlds.old_story_reader import found_by_reader, not_its_kind, unshown_claims
from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections, play_sections_hash, publication_hash)
from app.apps.rpg.genesis.worlds.service import compile_world_release, compile_world_revision
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document
from tests.unit.rpg.test_finds_authoring import MILL, SEXTON, TEXTS, YARD, _revision

TRUTH = {
    "name": "The boat that was mended", "about": [SEXTON, MILL], "places": [YARD, MILL],
    "truth": "Emil Varga waited nine winters at his mill for Marta Sorel, whose own brother sold the skiff she drowned in.",
    "told": "She did set out. The skiff went down at the bend, and nobody ever told him."}
PIECES = {
    "pieces": [
        {"place": YARD, "kind": "writing", "where": "a small stone by the north wall", "form": "inscription",
         "words": "Marta S. Out of the river, the eleventh. Set here by her brother.", "log": "Marta S. drowned; her brother set the stone."},
        {"place": MILL, "kind": "spot", "where": "the cold hearthstone",
         "words": "Nine cuts in the beam, and two cups set out, one never used.", "log": "Somebody at the mill waited for a second person, nine winters."},
        {"place": MILL, "kind": "thing", "where": "a loose board", "thing": "a swollen ledger", "description": "A mill's ledger, wet once.",
         "form": "ledger", "words": "To A. Sorel, for the old skiff: four. He says it is sound.", "log": "The brother dealt in an old skiff."}],
    "enough": [[1, 2]], "tell": {"npc": SEXTON, "line": "Pavel takes his hat off.", "memory": "I was told of Marta."}}


def _claim(sentence: int, how: str = "shown", *, sets: tuple[int, ...] = (1, 2), finds: tuple[int, ...] = (1,), lacks: str = "") -> dict[str, Any]:
    return {"sentence": sentence, "claim": f"claim {sentence}",
            "sets": [{"set": at, "finds": list(finds), "how": how, "lacks": lacks} for at in sets]}


AS_ASKED = {"kinds": ["the kind that was asked for"], "hidden": False}
GROUNDS = {"claims": [_claim(1), _claim(2, "follows")], "faults": []}


class _Writer:
    """A model that gives its answers in order, the last of each again and again, and keeps what it was sent."""

    def __init__(self, **answers: Any) -> None:
        given = {"truth": TRUTH, "pieces": PIECES, "kind": AS_ASKED, "grounds": GROUNDS,
                 "reader": {"happened": "Marta drowned on her way to the miller."},
                 "judge": {"explained": True, "missed": ""}, **answers}
        self.answers = {call: list(rows) if isinstance(rows, list) else [rows] for call, rows in given.items()}
        self.sent: list[tuple[str, list[dict[str, str]]]] = []

    def __call__(self, call: str, conversation: list[dict[str, str]]) -> Mapping[str, Any]:
        self.sent.append((call, copy.deepcopy(conversation)))
        rows = self.answers[call]
        answer = rows.pop(0) if len(rows) > 1 else rows[0]
        if isinstance(answer, Exception):
            raise answer
        if answer is AS_ASKED:
            asked = json.loads(dict(self.sent)["truth"][1]["content"])["kind"]
            return {**AS_ASKED, "kinds": [kind for kind, text in KINDS.items() if text == asked]}
        return copy.deepcopy(answer)

    @property
    def calls(self) -> list[str]:
        return [call for call, _ in self.sent]


def _pieces(**first: Any) -> dict[str, Any]:
    return {**PIECES, "pieces": [{**PIECES["pieces"][0], **first}, *PIECES["pieces"][1:]]}


def _forged() -> dict[str, Any]:
    forged, wrong = built(TRUTH, PIECES)
    assert wrong == []
    return forged


def _world(*forged: dict[str, Any], **metadata: Any) -> dict[str, Any]:
    return {"title": "X", "genre": "frontier", "metadata": {FORGED_KEY: {"left": 0, "stories": list(forged)}, **metadata}}


def _published(world: dict[str, Any], revision: Any = None) -> Any:
    if revision is None:
        bare = _revision()
        revision = compile_world_revision(world_id="world:x", revision=1, title="X", canon={**bare.canon, "texts": TEXTS},
                                          entity_manifest={}, topology=bare.topology)
    return merge_authored_play_sections(
        revision, compile_world_release(revision, release=1), authored_play_sections(world), world=world)[0]


def test_a_story_is_written_held_against_the_world_and_read() -> None:
    writer = _Writer()
    made = draft_old_stories(_revision(), {"title": "X"}, count=1, overview="A river town.", ask=writer)
    assert writer.calls == ["truth", "kind", "pieces", "grounds", "reader", "judge"] and made["refused"] == []
    [forged] = made["stories"]
    story = forged["story"]
    assert [row["sources"][0]["kind"] for row in story["pieces"]] == ["inscription", "spot", "thing"]
    assert story["enough"] == [["piece-1", "piece-2"]] and story["comes_of_it"][0]["npc"] == SEXTON
    assert {row["id"] for row in forged["place_finds"]} == {YARD, MILL}
    held = world_of(_revision(), {})
    assert held.texts == {} and len(forged["texts"]) == 2  # what the world has is not touched by the draft


def test_the_writer_never_sees_a_secret_or_a_hidden_place() -> None:
    secret = "Pavel robs the graves he digs at night."
    revision = _revision(**{
        SEXTON: {"kind": "npc", "name": "Pavel", "role": "Sexton", "location_id": YARD, "secret": secret,
                 "short_summary": f"Pavel digs the graves. {secret}"},
        "place:cave": {"kind": "location", "name": "The Drowned Vault", "region_id": "region:town", "hidden": True,
                       "roads": [{"to": YARD}]},
        "place:vicarage": {"kind": "location", "name": "The Vicarage", "region_id": "region:town", "access": "private"}})
    shown = story_digest(revision, {"title": "X"}, world_of(revision, {}), f"A river town. {secret}")
    sent = json.dumps(shown)
    assert "digs the graves" in sent and "robs the graves" not in sent and "Drowned Vault" not in sent
    assert [row["id"] for row in shown["places"]] == [YARD, MILL]  # nor may a piece lie where nobody may walk in


def test_the_writer_is_told_of_nobody_kept_from_players_and_of_no_quest_a_story_opens() -> None:
    revision = _revision(**{"npc:shade": {"kind": "npc", "name": "The Quiet Buyer", "role": "Fence", "location_id": YARD,
                                          "visibility": "hidden_from_player"}})
    rows = [{"id": "quest:known", "title": "Mend the weir"}, {"id": "quest:late", "title": "The name under the stone"}]
    effects = [{"when": {"boat_known": True}, "quest": {"opens": "quest:late"}}]
    revision = revision.model_copy(update={"canon": {**revision.canon, "quests": rows, "fact_effects": effects}})
    shown = story_digest(revision, {"title": "X"}, world_of(revision, {}), "")
    assert shown["quests"] == ["Mend the weir"] and "Quiet Buyer" not in json.dumps(shown)


def test_the_reader_is_sent_what_lies_there_and_nothing_else() -> None:
    writer = _Writer()
    draft_old_stories(_revision(), {}, count=1, ask=writer)
    reader = json.dumps(dict(writer.sent)["reader"][1:])
    assert "Out of the river" in reader and "Nine cuts" in reader and "The Mill" in reader
    for kept in ("Emil Varga", "sold the skiff", "mended", "She did set out", "four. He says", "Pavel", "piece-", "enough"):  # one set, and nobody's word for it
        assert kept not in reader, kept
    judge = json.dumps(dict(writer.sent)["judge"][1:])
    assert "Emil Varga" in judge and "Marta drowned on her way" in judge
    [letter] = found_by_reader(_forged(), ["piece-3"], {MILL: "The Mill"})
    assert letter == {"place": "The Mill", "where": "a loose board", "thing": "a swollen ledger",
                      "looks": "A mill's ledger, wet once.", "form": "ledger", "note": "The brother dealt in an old skiff.",
                      "words": "To A. Sorel, for the old skiff: four. He says it is sound."}


@pytest.mark.parametrize(("answers", "told"), [
    ({"truth": [{**TRUTH, "places": ["place:nowhere"]}, TRUTH]}, "place:nowhere is no place of the list"),
    ({"truth": [{**TRUTH, "about": ["npc:nobody"]}, TRUTH]}, "it is about npc:nobody"),
    ({"pieces": [_pieces(place="place:nowhere"), PIECES]}, "piece 1: place:nowhere is none of the story's places"),
    ({"pieces": [_pieces(words=""), PIECES]}, "piece 1: it needs its where and its words"),
    ({"pieces": [_pieces(log="x" * 300), PIECES]}, "pieces 0 log: String should have at most 240 characters"),
    ({"pieces": [_pieces(words=TRUTH["truth"]), PIECES]}, "it says the whole truth by itself"),
    ({"pieces": [{**PIECES, "enough": [[1, 3]]}, PIECES]}, "it could be lost for good"),
    ({"pieces": [{**PIECES, "told": "She set out for Edda's house."}, PIECES]}, "told names Edda, which piece-1, piece-2 never show"),
    ({"pieces": [{**PIECES, "tell": {"npc": SEXTON, "line": "\"My sister knew her,\" says Pavel."}}, PIECES]},
     "speaks of their sister, whom the world has nowhere"),
    ({"grounds": [{**GROUNDS, "claims": [_claim(1), _claim(2, "possible", lacks="Where the skiff went down.")]}, GROUNDS]},
     "found: told says: claim 2. Pieces 1, 2 by themselves don't show it: Where the skiff went down."),
    ({"grounds": [{**GROUNDS, "faults": ["Pavel never met her."]}, GROUNDS]}, "held it against its pieces found: Pavel never met her."),
    ({"kind": [{"kinds": ["no such kind"], "hidden": False}, AS_ASKED]},
     "didn't take it for the kind of story that was asked for"),
    ({"judge": [{"explained": False, "missed": "that somebody waited"}, {"explained": True}]},
     "pieces 1, 2 and wasn't told the truth said: Marta drowned on her way to the miller. They missed: that somebody waited"),
])
def test_what_is_wrong_goes_back_to_its_writer(answers: dict[str, Any], told: str) -> None:
    writer = _Writer(**answers)
    made = draft_old_stories(_revision(), {}, count=1, ask=writer)
    assert len(made["stories"]) == 1
    repairs = [row[-1]["content"] for call, row in writer.sent if len(row) > 2]
    assert len(repairs) == 1 and told in repairs[0]


def test_what_it_tells_is_held_against_each_set_and_whoever_is_told() -> None:
    both = {**PIECES, "enough": [[1, 2], [1, 3]], "told": "Marta did set out, and the skiff went down."}
    writer = _Writer(pieces=both)
    made = draft_old_stories(_revision(), {}, count=1, ask=writer)
    assert made["stories"][0]["story"]["told"] == both["told"], "as it was written to fit the pieces"
    assert json.loads(dict(writer.sent)["pieces"][1]["content"])["told"] == TRUTH["told"]
    shown = json.loads(dict(writer.sent)["grounds"][1]["content"])
    assert [row["text"] for row in shown["told"]] == [both["told"]] and "truth" not in shown
    assert [[row["find"] for row in one["all_found_together"]] for one in shown["sets"]] == [[1, 2], [1, 3]] and len(shown["finds"]) == 3
    assert shown["tell"]["who"]["name"] == "Pavel" and shown["tell"]["line"] == "Pavel takes his hat off."
    unsure = _Writer(grounds={"faults": []})  # no word of what shows it: nothing does
    assert draft_old_stories(_revision(), {}, count=1, ask=unsure)["refused"][0]["by"] == "reader" and "reader" not in unsure.calls


@pytest.mark.parametrize(("claims", "wrong"), [
    ([_claim(1), _claim(2, "follows")], []),
    ([_claim(1), _claim(2, sets=(1,))], ["claim 2. Pieces 1, 3 by"]),  # nobody held it against the second set
    ([_claim(1), _claim(2, finds=(2,))], ["claim 2. Pieces 1, 3 by"]),  # what shows it isn't in the second set
    ([_claim(1), _claim(2, finds=())], ["claim 2. Pieces 1, 2 by", "claim 2. Pieces 1, 3 by"]),
    ([_claim(1), _claim(2, "possible")], ["claim 2. Pieces 1, 2 by", "claim 2. Pieces 1, 3 by"]),
    ([_claim(1)], ["nobody could say what shows this: He never knew."]),
])
def test_every_claim_holds_for_every_set_by_itself(claims: list[dict[str, Any]], wrong: list[str]) -> None:
    found = unshown_claims({"claims": claims}, ["She set out.", "He never knew."], [[1, 2], [1, 3]])
    assert len(found) == len(wrong) and all(text in row for text, row in zip(wrong, found, strict=True))


def test_whoever_reads_its_kind_isnt_told_what_was_asked_for_and_what_is_hidden_has_its_own_kinds() -> None:
    def says(kinds: list[str], hidden: bool) -> _Writer:
        return _Writer(kind={"kinds": kinds, "hidden": hidden})

    plain, concealed = next(kind for kind in KINDS if kind not in HIDDEN_KINDS), sorted(HIDDEN_KINDS)[0]
    writer = says([plain], False)
    assert not_its_kind(TRUTH, plain, writer) == ""
    sent = json.loads(writer.sent[0][1][1]["content"])
    assert sorted(sent) == ["kinds", "story"] and sent["kinds"] == dict(KINDS)
    assert KINDS[plain] in not_its_kind(TRUTH, plain, says([concealed], False))
    assert "somebody hid the truth" in not_its_kind(TRUTH, plain, says([plain], True))
    assert not_its_kind(TRUTH, concealed, says([concealed], True)) == ""


def test_each_source_gives_a_piece_by_itself() -> None:
    forged, places = _forged(), {YARD: "The Yard", MILL: "The Mill"}
    [stone, *_] = forged["story"]["pieces"]
    stone["sources"] = [*stone["sources"], {"kind": "person", "id": SEXTON, "fact": "fact:pavel:stone"}]
    forged["said"] = {"fact:pavel:stone": {"told_by": "Pavel", "words": "Her brother paid for the stone."}}
    [first] = found_by_reader(forged, [stone["id"]], places)
    [second] = found_by_reader(forged, [stone["id"]], places, 1)
    assert first["words"].startswith("Marta S.") and "told_by" not in first
    assert second == {"told_by": "Pavel", "words": "Her brother paid for the stone.", "note": stone["log"]}
    assert found_by_reader(forged, ["piece-2"], places, 1) == found_by_reader(forged, ["piece-2"], places)  # it has only one


def test_no_kind_of_story_is_asked_for_twice_before_every_other() -> None:
    def first(rows: Any) -> str:
        return rows[0]

    writer = _Writer()
    made = draft_old_stories(_revision(), {}, count=2, ask=writer, kinds=["tie", "no such kind"], choose=first)
    kinds = list(KINDS)
    assert made["kinds"] == kinds[:3], "the world's own, then the two asked for now"
    asked = [json.loads(row[1]["content"])["kind"] for call, row in writer.sent if call == "truth" and len(row) == 2]
    assert asked == [KINDS[kinds[1]], KINDS[kinds[2]]]
    again = draft_old_stories(_revision(), {}, count=1, ask=_Writer(), kinds=[*kinds, kinds[0]], choose=first)
    assert again["kinds"][-1] == kinds[1]


def test_a_story_no_reader_can_follow_is_dropped() -> None:
    writer = _Writer(judge={"explained": False, "missed": "everything"})
    made = draft_old_stories(_revision(), {}, count=1, ask=writer)
    assert made["stories"] == [] and made["refused"][0]["by"] == "reader" and "everything" in made["refused"][0]["why"]
    assert len(writer.calls) <= MOST_CALLS
    silent = _Writer(reader={"happened": ""})
    assert draft_old_stories(_revision(), {}, count=1, ask=silent)["stories"] == [] and "judge" not in silent.calls


def test_the_second_story_is_written_knowing_of_the_first() -> None:
    other = {**TRUTH, "name": "The bell nobody rang", "truth": "Old Hana Brod hid the church bell from soldiers and died before she told where."}
    writer = _Writer(truth=[TRUTH, other])
    made = draft_old_stories(_revision(), {}, count=2, ask=writer)
    assert [row["story"]["name"] for row in made["stories"]] == ["The boat that was mended", "The bell nobody rang"]
    second = [row for call, row in writer.sent if call == "truth"][1]
    assert json.loads(second[1]["content"])["old_stories"] == ["The boat that was mended"]


def test_no_model_is_said_and_never_loses_what_was_written() -> None:
    with pytest.raises(OldStoryUnavailable):
        draft_old_stories(_revision(), {}, count=2, ask=_Writer(truth=OldStoryUnavailable("none")))
    made = draft_old_stories(_revision(), {}, count=2, ask=_Writer(truth=[TRUTH, OldStoryUnavailable("gone")]))
    assert len(made["stories"]) == 1 and made["refused"] == [{"by": "model", "why": "gone"}]


# -- into the world ----------------------------------------------------------------------------------------------------


def test_a_publication_has_the_worlds_forged_stories_until_its_author_has_their_own() -> None:
    forged = _forged()
    merged = _published(_world(forged))
    assert [row["id"] for row in merged.canon["old_stories"]] == [forged["story"]["id"]]
    assert merged.canon["texts"] == {**TEXTS, **forged["texts"]} and len(merged.canon["place_finds"]) == 2
    again = _published(_world(forged), merged)  # a world with nothing to compile from is published from itself
    assert len(again.canon["old_stories"]) == 1 and again.canon["place_finds"] == merged.canon["place_finds"]
    own = {**play_sections_document(_revision().canon), "texts": TEXTS, "old_stories": []}
    assert "old_stories" not in _published(_world(forged, **{PLAY_SECTIONS_KEY: {"document": own}})).canon


def test_a_forged_story_that_fits_no_more_is_left_out_and_stops_nothing() -> None:
    forged, gone = _forged(), _forged()
    gone["story"] = {**gone["story"], "id": "story:gone", "about": ["npc:nobody"]}
    gone["texts"], gone["place_finds"] = {}, []
    merged = _published(_world(gone, forged))
    assert [row["id"] for row in merged.canon["old_stories"]] == [forged["story"]["id"]]
    unsound = _published(_world(forged), _revision())  # its letter reads a text it lacks: no fault of the forged story
    assert [row["id"] for row in unsound.canon["old_stories"]] == [forged["story"]["id"]]


def test_a_publication_records_the_forged_stories_it_was_given() -> None:
    world, draft = _world(_forged()), None
    assert _published(world).provenance["authored_play_sections"] == publication_hash(draft, world) != ""
    own = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": {
        **play_sections_document(_revision().canon), "old_stories": []}}}})
    assert publication_hash(own, world) == play_sections_hash(own)
    assert publication_hash(None, {}) == "" == publication_hash(None, None)


def test_a_new_worlds_stories_are_made_one_at_a_time_and_tried_once(monkeypatch: pytest.MonkeyPatch) -> None:
    world = {"title": "X", "metadata": {}}
    document = _revision().model_dump(mode="json")
    monkeypatch.setattr(authoring, "_inputs", lambda world_id, database: (world, document))
    monkeypatch.setattr(authoring, "_write_metadata", lambda world_id, change, database: world.update(metadata=change(world["metadata"])))
    assert not authoring.old_stories_attempted(world) and authoring.mark_old_stories_pending("w")
    assert authoring.old_stories_attempted(world) and authoring.old_stories_left(world) == 2
    assert authoring.make_next_old_story("w", ask=_Writer()) == 1
    state = world["metadata"][FORGED_KEY]
    assert state["left"] == 1 and state["stories"][0]["story"]["name"] == TRUTH["name"]
    assert len(state["kinds"]) == 1 and state["kinds"][0] in KINDS
    assert authoring.make_next_old_story("w", ask=_Writer(truth=OldStoryUnavailable("no_model"))) == 0
    state = world["metadata"][FORGED_KEY]
    assert (state["left"], len(state["stories"]), state["error"]) == (0, 1, "no_model")


def test_a_world_that_cannot_be_read_loses_no_story_it_has(monkeypatch: pytest.MonkeyPatch) -> None:
    held = _forged()
    world = {"title": "X", "metadata": {FORGED_KEY: {"left": 1, "stories": [held], "refused": []}}}

    def unreadable(world_id: str, database: Any) -> Any:
        raise ConnectionError("gone")

    monkeypatch.setattr(authoring, "_inputs", unreadable)
    monkeypatch.setattr(authoring, "_write_metadata", lambda world_id, change, database: world.update(metadata=change(world["metadata"])))
    assert authoring.make_next_old_story("w", ask=_Writer()) == 0
    assert world["metadata"][FORGED_KEY] == {"left": 0, "stories": [held], "refused": [], "error": "ConnectionError"}


def test_two_steps_at_once_keep_both_their_stories(monkeypatch: pytest.MonkeyPatch) -> None:
    held, document = _forged(), _revision().model_dump(mode="json")
    world = {"title": "X", "metadata": {FORGED_KEY: {"left": 2, "stories": [], "refused": []}}}

    def meanwhile(world_id: str, database: Any) -> Any:  # the other step ends after this one has read the world
        read = {**world, "metadata": dict(world["metadata"])}
        world["metadata"] = {FORGED_KEY: {"left": 1, "stories": [held], "refused": []}}
        return read, document

    monkeypatch.setattr(authoring, "_inputs", meanwhile)
    monkeypatch.setattr(authoring, "_write_metadata", lambda world_id, change, database: world.update(metadata=change(world["metadata"])))
    assert authoring.make_next_old_story("w", ask=_Writer()) == 0
    state = world["metadata"][FORGED_KEY]
    assert state["left"] == 0 and len(state["stories"]) == 2 and state["stories"][0] == held


def test_an_author_is_offered_one_and_nothing_is_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    held = _forged()
    draft = {**play_sections_document(_revision().canon), "texts": held["texts"], "old_stories": [held["story"]],
             "place_finds": held["place_finds"]}
    world = {"title": "X", "metadata": {PLAY_SECTIONS_KEY: {"document": draft}}}
    monkeypatch.setattr(authoring, "_inputs", lambda world_id, database: (world, _revision().model_dump(mode="json")))
    other = {**TRUTH, "name": "The bell nobody rang", "truth": "Old Hana Brod hid the church bell from soldiers and died before she told where."}
    writer = _Writer(truth=other)
    offered = authoring.propose_old_story("w", ask=writer)
    assert offered["proposal"]["story"]["name"] == "The bell nobody rang" and offered["refused"] == ""
    assert json.loads(writer.sent[0][1][1]["content"])["old_stories"] == [TRUTH["name"]]  # their saved draft is the world
    assert with_forged(draft, offered["proposal"])["old_stories"][0]["name"] == TRUTH["name"]
    refused = authoring.propose_old_story("w", ask=_Writer(truth={**other, "places": []}))
    assert refused["proposal"] is None and "one to 3 places" in refused["refused"]
    monkeypatch.setattr(authoring, "_inputs", lambda world_id, database: (world, {}))
    with pytest.raises(ValueError, match="need_a_published_revision"):
        authoring.propose_old_story("w")

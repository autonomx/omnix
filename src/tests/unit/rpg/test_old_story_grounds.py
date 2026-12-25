"""Whether what an old story tells was there to be found (docs/rpg/design/finds-and-old-stories.md, section 10): a name in
``told`` that a set never shows, a relative or a name somebody has only in the line they say, and a set with more in it
than another; and a world refused for a section, which can be published once the section is right."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.genesis.worlds.play_section_publication import (
    PLAY_SECTIONS_KEY, authored_play_sections, merge_authored_play_sections)
from app.apps.rpg.genesis.worlds.semantic_validation import play_section_release_findings
from app.apps.rpg.genesis.worlds.service import compile_world_release
from app.apps.rpg.genesis.worlds.story_checks import World
from app.apps.rpg.genesis.worlds.story_grounds import names_in, tell_problems, told_problems
from app.apps.rpg.genesis.worlds.world_play_sections import play_sections_document, with_play_sections
from tests.unit.rpg.test_finds_authoring import ENTITIES, SEXTON, TEXTS, _merged, _refused, _revision, story


def _tell(line: str, **more: Any) -> dict[str, Any]:
    return {"comes_of_it": [{"kind": "tell", "npc": SEXTON, "line": line, **more}]}


@pytest.mark.parametrize(("more", "problem"), [
    ({"told": "Marta did set out, and Emil never knew."}, "told names Emil, which stone, hearth never show"),
    ({"told": "Sorel sold her the skiff."}, "told names Sorel, which"),  # a name of the truth, though it begins a sentence
    ({"enough": [["stone", "hearth"], ["letter", "stone", "hearth"]]}, "letter, stone, hearth are more than enough"),
    (_tell('"My brother drowned there too," says Pavel.'), "speaks of their brother, whom the world has nowhere"),
    (_tell("Pavel nods.", memory="I told Edda of it."), "speaks of Edda, whom neither the story nor the world has"),
])
def test_what_nobody_could_have_found_out_is_refused(more: dict[str, Any], problem: str) -> None:
    assert problem in _refused([story(**more)])


@pytest.mark.parametrize("more", [
    {"told": "Marta did set out. She was coming to the Mill."},  # she is in every set, and the Mill is a place anybody knows
    {"told": "Marta did set out. Emil had asked her to.", "enough": [["letter", "stone"], ["stone", "hearth"]],
     "pieces": [*story()["pieces"][:2], {**story()["pieces"][2], "log": "Nine tally marks over Emil's hearth."}]},
    _tell('"I dug that one," says Pavel. "Marta, was it?"'),
])
def test_what_the_finds_show_may_be_told(more: dict[str, Any]) -> None:
    assert _merged([story(**more)]).canon["old_stories"]


def test_a_relative_somebody_has_may_be_spoken_of() -> None:
    line = _tell('"My mother knew her," says Pavel.')
    assert "their mother" in _refused([story(**line)])
    kept = {**ENTITIES[SEXTON], "short_summary": "Pavel digs the graves, as his mother did."}
    assert _merged([story(**line)], **{SEXTON: kept}).canon["old_stories"]
    known = World(people={SEXTON: {"name": "Pavel"}}, knowledge={SEXTON: {"fact:mother": "My mother rang the bell."}})
    assert tell_problems(line, [], known) == []


def test_a_piece_with_several_sources_shows_only_what_each_of_them_does() -> None:
    """Somebody who had it from a person never saw the name on the stone."""
    world = World(texts={"text:stone": {"text": "Marta Sorel. Out of the river."}}, knowledge={SEXTON: {"fact:stone": "They lie by the wall."}})
    piece = {"id": "stone", "log": "Somebody drowned.", "sources": [
        {"kind": "inscription", "id": "inscription:stone"}, {"kind": "person", "id": SEXTON, "fact": "fact:stone"}]}
    told = {"truth": "Marta drowned.", "told": "It was Marta.", "enough": [["stone"]]}

    def text_of(source: Any, _: World) -> str:
        return "text:stone" if source["kind"] == "inscription" else ""

    assert told_problems(told, [piece], world, text_of)
    assert not told_problems(told, [{**piece, "sources": piece["sources"][:1]}], world, text_of)


def test_a_name_is_a_capital_that_no_sentence_begins_with() -> None:
    assert names_in('Then Marta went. "He waited," I said. It was Emil\'s boat.') == {"marta": "Marta", "emil": "Emil"}


def test_a_world_refused_for_a_story_can_be_published_with_it_put_right() -> None:
    """The release it was refused with says what was missing; the author's sections replace what that was."""
    bare = _revision()
    wrong = {**play_sections_document(bare.canon), "texts": TEXTS, "old_stories": [story(told="She set out, and Emil never knew.")]}
    sections = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": wrong}}})
    held = bare.model_copy(update={"canon": with_play_sections(bare.canon, sections)})
    missing = list(play_section_release_findings(held, None))
    assert missing
    release = compile_world_release(held, release=1, certification={
        "launch_ready": False, "missing_requirements": [*missing, "runtime_seed"]})
    right = authored_play_sections({"metadata": {PLAY_SECTIONS_KEY: {"document": {**wrong, "old_stories": [story()]}}}})
    merged = merge_authored_play_sections(held, release, right)[1]
    assert merged.certification == {"launch_ready": False, "missing_requirements": ["runtime_seed"]}, "what else was wrong stays"
    release = compile_world_release(held, release=1, certification={"launch_ready": False, "missing_requirements": missing})
    assert merge_authored_play_sections(held, release, right)[1].certification == {"launch_ready": True, "missing_requirements": []}

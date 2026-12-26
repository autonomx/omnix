"""What an edit does to lyric lines, their times and the marked regions (the table in section 6 of the plan)."""
from __future__ import annotations

import pytest

from app.platform.music import lyrics
from app.platform.music.contracts import SAMPLE_RATE, LineTime, LyricLine, Region

SECOND = SAMPLE_RATE
TEXT = "[Verse 1]\nLeaving home\nIn the rain\n\n[Chorus]\nTake me down\nThe old mill road"


def _timed() -> list[LyricLine]:
    return [
        line.model_copy(update={"start_sample": n * 10 * SECOND, "end_sample": (n * 10 + 8) * SECOND, "time_source": "hand"})
        for n, line in enumerate(lyrics.parse(TEXT, "a"))
    ]


def _texts(lines: list[LyricLine]) -> list[str]:
    return [line.text for line in lines]


def test_lyrics_are_read_as_lines_and_written_back() -> None:
    lines = lyrics.parse(TEXT, "a")
    assert [(line.id, line.section) for line in lines] == [
        ("a-1", "Verse 1"), ("a-2", "Verse 1"), ("a-3", "Chorus"), ("a-4", "Chorus")]
    assert lyrics.render(lines) == TEXT
    assert _texts(lyrics.parse("[Bridge] sung on the tag's line", "b")) == ["sung on the tag's line"]


WRITTEN = "[Intro]\n\n[Verse 1]\nLeaving home\n\n[Chorus]\nTake me down\n\n[Chorus]\nTake me down\n\n[Guitar Solo]\n\n[Outro]"


def test_tags_nobody_sings_and_a_second_chorus_reach_the_engine() -> None:
    lines = lyrics.parse(WRITTEN, "a")
    assert _texts(lines) == ["Leaving home", "Take me down", "Take me down"]
    assert lyrics.render(lines) == WRITTEN
    redone = lyrics.after_redo(lines, (0, SECOND), marked=["a-3"], new=lyrics.parse("Carry me\n[Guitar Solo]\n[Outro]", "b"))
    assert lyrics.render(redone) == WRITTEN.replace("Take me down\n\n[Guitar", "Carry me\n\n[Guitar")
    without = lyrics.after_redo(lines, (0, SECOND), marked=["a-3"], new=lyrics.parse("Carry me", "b"))
    assert lyrics.render(without).endswith("Carry me"), "the box shows what comes after a line, so there it can go"
    assert lyrics.bare_tags("[Guitar Solo]\n\n[Outro]") == ["Guitar Solo", "Outro"]
    assert lyrics.bare_tags("[Bridge]\nla") == lyrics.bare_tags("") == []


def test_a_continued_song_no_longer_ends_where_it_did() -> None:
    lines = lyrics.parse(WRITTEN, "a")
    longer = lyrics.after_continue(lines, SECOND, dropped=[], new=lyrics.parse("[Verse 2]\nHome", "b"))
    assert lyrics.render(longer).endswith("Take me down\n\n[Guitar Solo]\n\n[Verse 2]\nHome"), "only the [Outro] goes"
    solo = lyrics.after_continue(lines, SECOND, dropped=[], new=[], tags=["Guitar Solo"])
    assert lyrics.render(solo).endswith("Take me down\n\n[Guitar Solo]\n\n[Guitar Solo]")
    begun = lyrics.after_intro(lyrics.parse(TEXT, "a"), 0, SECOND, 100 * SECOND, new=[], tags=["Intro"])
    assert lyrics.render(begun) == f"[Intro]\n\n{TEXT}"
    named = lyrics.after_intro(lyrics.parse(TEXT, "a"), 0, SECOND, 100 * SECOND, new=[], tags=["Verse 1"])
    assert lyrics.render(named) == TEXT, "a heading isn't written twice"


def test_headings_stay_with_the_words_they_belong_to() -> None:
    twice = lyrics.parse("[Chorus]\nTake me down\n\n[Chorus]\nTake me down\nOnce more", "a")
    gone = lyrics.after_redo(twice, (0, SECOND), marked=["a-2"], new=[])
    assert lyrics.render(gone) == "[Chorus]\nTake me down\n\n[Chorus]\nOnce more", "the second chorus stays one"
    three = lyrics.parse("[Chorus]\nHome\n\n[Verse]\nRain\n\n[Chorus]\nHome\nOnce more", "a")
    gone = lyrics.after_redo(three, (0, SECOND), marked=["a-2", "a-3"], new=[])
    assert lyrics.render(gone) == "[Chorus]\nHome\n\n[Chorus]\nOnce more"
    two = lyrics.parse("[Break]\n[Chorus]\nTake me down\nOnce more", "a")
    assert lyrics.render(lyrics.after_redo(two, (0, SECOND), marked=["a-1"], new=lyrics.parse("Home", "b"))) \
        == "[Chorus]\nHome\nOnce more", "of two tags in the box, the one that was typed away is gone"


@pytest.mark.parametrize(("new", "tags", "end"), [
    ("One more line", [], "One more line\n\n[Guitar Solo]\n\n[Outro]"),
    ("[Outro]\nGoodbye", [], "Take me down\n\n[Guitar Solo]\n\n[Outro]\nGoodbye"),
    ("", ["Break"], "[Break]\n\n[Guitar Solo]\n\n[Outro]"),
])
def test_what_is_put_in_after_the_last_line_comes_before_the_ending(new: str, tags: list[str], end: str) -> None:
    lines = lyrics.parse(WRITTEN, "a")
    longer = lyrics.after_redo(lines, (0, SECOND), marked=[], new=lyrics.parse(new, "b"), insert_after="a-3", tags=tags)
    assert lyrics.render(longer).endswith(end) and lyrics.render(longer).count("[Outro]") == 1


def test_a_line_belongs_to_a_part_when_half_of_it_lies_inside() -> None:
    lines = _timed()
    assert lyrics.lines_in(lines, (14 * SECOND, 24 * SECOND)) == ["a-2", "a-3"]
    assert lyrics.lines_in(lines, (14 * SECOND + 1, 24 * SECOND - 1)) == []
    assert lyrics.lines_in(lyrics.parse(TEXT, "a"), (0, 100 * SECOND)) == []


def test_a_redo_replaces_the_marked_lines_and_keeps_the_rest() -> None:
    new = lyrics.after_redo(_timed(), (9 * SECOND, 29 * SECOND), marked=["a-2", "a-3"], new=lyrics.parse("Sunshine", "b"))
    assert [(line.id, line.section, line.timed) for line in new] == [
        ("a-1", "Verse 1", True), ("b-1", "Verse 1", False), ("a-4", "Chorus", True)]


def test_an_unmarked_line_that_touches_the_new_part_loses_its_times() -> None:
    new = lyrics.after_redo(_timed(), (16 * SECOND, 29 * SECOND), marked=["a-3"], new=[])
    assert [line.timed for line in new] == [True, False, True]


@pytest.mark.parametrize(("after", "expected"), [
    ("", ["New", "Leaving home", "In the rain", "Take me down", "The old mill road"]),
    ("a-2", ["Leaving home", "In the rain", "New", "Take me down", "The old mill road"]),
])
def test_with_no_line_marked_the_new_text_goes_where_the_owner_puts_it(after, expected) -> None:
    lines = lyrics.parse(TEXT, "a")
    assert _texts(lyrics.after_redo(lines, (0, SECOND), marked=[], new=lyrics.parse("New", "b"), insert_after=after)) == expected


def test_continue_drops_the_lines_after_the_join_and_adds_at_the_end() -> None:
    new = lyrics.after_continue(_timed(), 25 * SECOND, dropped=["a-4"], new=lyrics.parse("[Outro]\nHome", "b"))
    assert _texts(new) == ["Leaving home", "In the rain", "Take me down", "Home"]
    assert (new[2].start_sample, new[2].end_sample) == (20 * SECOND, 25 * SECOND)
    assert not new[3].timed


def test_an_intro_moves_every_time_with_the_song() -> None:
    new = lyrics.after_intro(_timed(), SECOND, 4 * SECOND, 42 * SECOND, new=lyrics.parse("Hey", "b"))
    assert _texts(new)[:2] == ["Hey", "Leaving home"]
    assert new[1].start_sample == 4 * SECOND
    assert new[4].end_sample == 42 * SECOND


def test_trim_drops_lines_that_were_cut_away_and_keeps_lines_without_times() -> None:
    lines = [*_timed(), LyricLine(id="z", text="untimed")]
    new = lyrics.after_trim(lines, 14 * SECOND, 30 * SECOND)
    assert _texts(new) == ["In the rain", "Take me down", "untimed"]
    assert (new[0].start_sample, new[0].end_sample) == (0, 4 * SECOND)


def test_engine_times_are_suggestions_for_lines_that_have_none() -> None:
    lines = [_timed()[0], *lyrics.parse("New one\nNew two", "b")]
    times = [LineTime(index=0, start_sample=0, end_sample=5), LineTime(index=1, start_sample=10, end_sample=30),
             LineTime(index=2, start_sample=90, end_sample=95)]
    new = lyrics.with_engine_times(lines, times, (20, 80))
    assert (new[0].end_sample, new[0].time_source) == (8 * SECOND, "hand")
    assert (new[1].start_sample, new[1].end_sample, new[1].time_source) == (20, 30, "suggested")
    assert not new[2].timed


def test_regions_stay_through_a_redo_but_ask_to_be_confirmed_again() -> None:
    regions = [Region(id="1", label="verse", start_sample=0, end_sample=10, source="confirmed"),
               Region(id="2", label="chorus", start_sample=10, end_sample=20)]
    assert [region.source for region in lyrics.regions_after_redo(regions, (12, 15))] == ["confirmed", "suggested"]
    assert [(region.start_sample, region.end_sample) for region in lyrics.regions_moved(regions, -5, 10)] == [(0, 5), (5, 10)]
    assert [region.id for region in lyrics.regions_moved(regions, 0, 10)] == ["1"]


def test_sections_are_suggested_from_the_first_timed_line_of_each() -> None:
    lines = [line.model_copy(update={"time_source": "suggested"}) for line in _timed()]
    found = lyrics.suggested_regions(lines, 40 * SECOND, "v")
    assert [(region.label, region.start_sample, region.end_sample, region.source) for region in found] == [
        ("Verse 1", 0, 20 * SECOND, "suggested"), ("Chorus", 20 * SECOND, 40 * SECOND, "suggested")]


def test_timed_lyrics_leave_out_times_nobody_confirmed() -> None:
    lines = _timed()
    lines[1] = lines[1].model_copy(update={"time_source": "suggested"})
    assert lyrics.timed_text(lines, SAMPLE_RATE).split("\n") == [
        "[00:00.00]Leaving home", "[00:20.00]Take me down", "[00:30.00]The old mill road"]


def test_lyrics_without_headings_have_no_regions() -> None:
    timed = [line.model_copy(update={"start_sample": 0, "end_sample": SECOND}) for line in lyrics.parse("A line\nMore", "a")]
    assert lyrics.suggested_regions(timed, 40 * SECOND, "v") == []
    assert lyrics.suggested_regions([], 40 * SECOND, "v") == []

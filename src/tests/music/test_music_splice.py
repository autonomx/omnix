"""Joining an edit: the promise that nothing outside the replaced range changes (plan, section 6)."""
from __future__ import annotations

import numpy as np
import pytest

from app.platform.music import splice
from app.platform.music.contracts import BLOCK_SAMPLES, SAMPLE_RATE
from app.platform.music.fake_engine import tones

SECOND = SAMPLE_RATE
SHORTEST, LONGEST = 3 * SECOND, 90 * SECOND
LENGTH = 20 * SECOND + 777  # not a whole block


@pytest.fixture(scope="module")
def parent() -> splice.Audio:
    noise = np.random.default_rng(5).integers(-2 ** 22, 2 ** 22, (LENGTH, 2), dtype=np.int32)
    return np.asarray(noise << 8, dtype=np.int32)


def _made(plan: splice.EditPlan, level: float = 0.2) -> splice.Audio:
    return tones(plan.canvas, 3, level=level)


@pytest.mark.parametrize("plan", [
    splice.plan_redo(LENGTH, 5 * SECOND + 13, 9 * SECOND + 101, shortest=SHORTEST, longest=LONGEST),
    splice.plan_redo(LENGTH, 0, 4 * SECOND, shortest=SHORTEST, longest=LONGEST),
    splice.plan_redo(LENGTH, 15 * SECOND, LENGTH, shortest=SHORTEST, longest=LONGEST),
    splice.plan_redo(LENGTH, 6 * SECOND, 7 * SECOND, shortest=SHORTEST, longest=LONGEST),
    splice.plan_continue(LENGTH, 18 * SECOND + 5, 10 * SECOND, shortest=SHORTEST, longest=LONGEST),
    splice.plan_intro(LENGTH, 0, 5 * SECOND + 3, shortest=SHORTEST, longest=LONGEST),
    splice.plan_intro(LENGTH, 777, 5 * SECOND, shortest=SHORTEST, longest=LONGEST),
], ids=["middle", "start", "end", "one second", "continue", "intro", "intro after silence"])
def test_everything_outside_the_replaced_range_is_the_parent_sample_for_sample(parent, plan) -> None:
    new = splice.apply(parent, _made(plan), plan)

    assert len(new) == plan.length
    assert splice.unchanged(parent, new, plan.kept)
    covered = sum(part.end - part.start for part in plan.kept) + plan.replaced[1] - plan.replaced[0]
    assert covered == plan.length
    assert all(plan.replaced[0] <= join.at and join.at + splice.CROSSFADE <= plan.replaced[1] for join in plan.joins)
    assert plan.canvas % BLOCK_SAMPLES == 0
    assert plan.working[0] <= plan.replaced[0] and plan.working[1] >= plan.replaced[1]
    assert (plan.working[0] % BLOCK_SAMPLES, plan.working[1] % BLOCK_SAMPLES) == (0, 0)
    assert plan.working[1] - plan.working[0] >= SHORTEST


def test_an_edit_keeps_the_length_or_moves_the_rest_by_whole_samples() -> None:
    assert splice.plan_redo(LENGTH, 0, SECOND, shortest=SHORTEST, longest=LONGEST).length == LENGTH
    assert splice.plan_continue(LENGTH, 100_000, 4 * SECOND, shortest=SHORTEST, longest=LONGEST).length == 292_000
    intro = splice.plan_intro(LENGTH, 500, 4 * SECOND, shortest=SHORTEST, longest=LONGEST)
    assert intro.length == LENGTH + 4 * SECOND - 500
    assert intro.kept[0].at - intro.kept[0].start == 4 * SECOND - 500


@pytest.mark.parametrize("wrong", [
    lambda: splice.plan_redo(LENGTH, 0, SECOND // 2, shortest=SHORTEST, longest=LONGEST),
    lambda: splice.plan_redo(LENGTH, SECOND, LENGTH + 1, shortest=SHORTEST, longest=LONGEST),
    lambda: splice.plan_redo(200 * SECOND, 0, 91 * SECOND, shortest=SHORTEST, longest=LONGEST),
    lambda: splice.plan_continue(LENGTH, LENGTH - splice.CROSSFADE + 1, 5 * SECOND, shortest=SHORTEST, longest=LONGEST),
    lambda: splice.plan_continue(LENGTH, SECOND, 2 * SECOND, shortest=SHORTEST, longest=LONGEST),
    lambda: splice.plan_intro(LENGTH, 0, 91 * SECOND, shortest=SHORTEST, longest=LONGEST),
])
def test_an_edit_outside_the_limits_is_refused(wrong) -> None:
    with pytest.raises(splice.EditError):
        wrong()


def test_the_crossfade_goes_from_the_old_sound_to_the_new(parent) -> None:
    plan = splice.plan_redo(LENGTH, 5 * SECOND, 9 * SECOND, shortest=SHORTEST, longest=LONGEST)
    new = splice.apply(parent, np.zeros((plan.canvas, 2), dtype=np.int32), plan)

    start, end = plan.replaced
    assert np.abs((new[start] >> 8) - (parent[start] >> 8)).max() <= 2
    assert np.abs((new[end - 1] >> 8) - (parent[end - 1] >> 8)).max() <= 2
    assert not new[start + splice.CROSSFADE:end - splice.CROSSFADE].any()


def test_the_gain_follows_the_neighbours_within_three_decibels() -> None:
    quiet, loud = tones(LENGTH, 1, level=0.1), tones(LENGTH, 1, level=0.12)
    plan = splice.plan_redo(LENGTH, 5 * SECOND, 9 * SECOND, shortest=SHORTEST, longest=LONGEST)

    assert splice.join_gain(quiet, loud, plan) == pytest.approx(0.1 / 0.12, rel=0.01)
    assert splice.join_gain(tones(LENGTH, 1, level=0.9), quiet, plan) == pytest.approx(10 ** (3 / 20), rel=0.001)
    assert splice.join_gain(tones(LENGTH, 1, level=0.99), tones(LENGTH, 1, level=0.8), plan) == pytest.approx(1.2375, rel=0.01)


def test_no_gain_when_the_neighbours_are_silent_and_none_that_clips(parent) -> None:
    plan = splice.plan_redo(LENGTH, 5 * SECOND, 9 * SECOND, shortest=SHORTEST, longest=LONGEST)
    assert splice.join_gain(np.zeros_like(parent), _made(plan), plan) == 1.0

    peaky = _made(plan, level=0.05)
    peaky[6 * SECOND] = 2 ** 31 - 256
    assert splice.join_gain(parent, peaky, plan) == 1.0


def test_an_output_that_misses_part_of_the_range_fails_the_take(parent) -> None:
    plan = splice.plan_continue(LENGTH, 18 * SECOND, 10 * SECOND, shortest=SHORTEST, longest=LONGEST)
    with pytest.raises(splice.EngineCameUpShort, match=r"after 27\.0 of 28\.0 seconds"):
        splice.apply(parent, _made(plan)[:27 * SECOND], plan)


def test_the_source_for_the_engine_holds_the_song_in_its_new_place(parent) -> None:
    plan = splice.plan_intro(LENGTH, 500, 4 * SECOND, shortest=SHORTEST, longest=LONGEST)
    canvas = splice.canvas_audio(parent, plan)

    assert len(canvas) == plan.canvas
    assert not canvas[:4 * SECOND].any()
    assert np.array_equal(canvas[4 * SECOND:plan.length], parent[500:])


def test_trim_fades_only_the_ends(parent) -> None:
    new, kept = splice.trim(parent, SECOND, 11 * SECOND, SECOND, 2 * SECOND)

    assert len(new) == 10 * SECOND
    assert (kept.start, kept.end, kept.at) == (2 * SECOND, 9 * SECOND, SECOND)
    assert splice.unchanged(parent, new, (kept,))
    assert np.abs(new[0] >> 8).max() < 400
    assert np.abs(new[-1] >> 8).max() < 400
    with pytest.raises(splice.EditError):
        splice.trim(parent, 0, 2 * SECOND, SECOND, SECOND + 1)


def test_ten_edits_leave_the_untouched_part_as_it_was(parent) -> None:
    song = parent
    for number in range(10):
        plan = splice.plan_redo(LENGTH, 5 * SECOND, 9 * SECOND, shortest=SHORTEST, longest=LONGEST)
        song = splice.apply(song, tones(plan.canvas, number), plan)
    assert np.array_equal(song[:5 * SECOND], parent[:5 * SECOND])
    assert np.array_equal(song[9 * SECOND:], parent[9 * SECOND:])


def test_a_continued_song_may_end_before_the_length_asked_for(parent) -> None:
    plan = splice.plan_continue(LENGTH, 18 * SECOND, 10 * SECOND, shortest=SHORTEST, longest=LONGEST)
    made = _made(plan)[:24 * SECOND]
    shorter = splice.ended_at(plan, len(made))
    new = splice.apply(parent, made, shorter)

    assert (len(new), shorter.replaced) == (24 * SECOND, (18 * SECOND, 24 * SECOND))
    assert splice.unchanged(parent, new, shorter.kept)
    assert splice.ended_at(plan, plan.canvas) is plan
    with pytest.raises(splice.EngineCameUpShort, match="continue it from another place"):
        splice.ended_at(plan, 18 * SECOND + 100)


def test_only_an_engine_that_ends_songs_itself_may_return_a_shorter_one() -> None:
    made = tones(30 * SECOND, 1)
    assert len(splice.fit(made, 40 * SECOND, may_end_early=True)) == 30 * SECOND
    assert len(splice.fit(made, 20 * SECOND, may_end_early=True)) == 20 * SECOND
    for length, early in ((30 * SECOND, False), (100, True)):
        with pytest.raises(splice.EngineCameUpShort):
            splice.fit(made[:length], 40 * SECOND, may_end_early=early)

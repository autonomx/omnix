"""What the narrative writer is told of the scene so far and of the moment (docs/rpg/design/scene-prose.md, 1)."""
from __future__ import annotations

from app.apps.rpg.session.scene_telling import moment, scene_so_far


def _row(interaction_id: str, narration: str = "", messages: tuple[dict[str, str], ...] = ()) -> dict:
    return {"interaction_id": interaction_id, "visible_response": {"narration": narration, "messages": list(messages)}}


def _session(*rows: dict) -> dict:
    return {"manifest": {"session_id": "campaign:telling"}, "runtime_state": {"recent_interactions": list(rows)}}


def test_the_scene_so_far_is_the_last_two_turns_before_this_one_oldest_first() -> None:
    session = _session(
        _row("i1", "You come in from the rain."),
        _row("i2", "Static looks up from the radio.", ({"speaker": "Brother Static", "text": '"Close the door."'},)),
        _row("i3", "You hand him the licence."),
        _row("i4", "This turn's own narration."),
    )
    assert scene_so_far(session, "i4") == [
        'Static looks up from the radio.\nBrother Static: "Close the door."',
        "You hand him the licence.",
    ]
    # A turn not yet in the rows (narrated before it is stored) reads the last two.
    assert scene_so_far(session, "i9") == ["You hand him the licence.", "This turn's own narration."]


def test_a_line_already_inside_the_scene_is_not_repeated() -> None:
    words = '"Your frame has gone bad."'
    session = _session(_row("i1", f"He leans in. {words} He taps the glass.",
                            ({"speaker": "Brother Static", "text": words},)))
    assert scene_so_far(session, "") == [f"He leans in. {words} He taps the glass."]


def test_a_turn_narrated_after_its_commit_that_cannot_be_read_is_left_out() -> None:
    # No narration in the document and none in the (in-memory, empty) response table: nothing to tell.
    session = _session({"interaction_id": "i1"}, _row("i2", "You wait by the stove."))
    assert scene_so_far(session, "i3") == ["You wait by the stove."]
    assert scene_so_far({}, "i1") == []


def test_the_moment_is_the_part_of_the_day_and_whether_the_hero_is_indoors() -> None:
    def simulation(minutes: int, kind: str) -> dict:
        return {"environment": {"absolute_minutes": minutes},
                "player_state": {"location_id": "loc:here"},
                "world_model": {"locations": {"loc:here": {"land": {"kind": kind}}}}}

    assert moment(simulation(23 * 60, "building")) == {"part_of_day": "late night", "indoors": True}
    assert moment(simulation(9 * 60, "road")) == {"part_of_day": "morning", "indoors": False}
    assert moment({}) == {"part_of_day": "deep night", "indoors": False}

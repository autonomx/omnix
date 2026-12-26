"""The turns an undo or a save point leaves behind (rewind.md): whoever writes new words is not shown them."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import InteractionRecorded, RevisionRestored
from app.apps.rpg.foundation.state.left_behind import as_before, turns_told
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.session.scene_telling import scene_so_far, told_before, worn_details


def _turn(document: dict, words: str, place: str = "loc:yard") -> dict:
    sequence = int(document["runtime_state"].get("interaction_seq") or 0) + 1
    event = {"interaction_id": f"interaction:{sequence}", "sequence": sequence, "state_revision": sequence,
             "narrative_response_id": f"response:{sequence}", "place_id": place, "visible_response": {"narration": words}}
    return reduce(document, [InteractionRecorded(event=event)])[0]


def _back(document: dict, earlier: dict) -> dict:
    """A return is a turn of its own: the earlier game put back, and its record made."""
    restored, _ = reduce(document, [RevisionRestored(source_revision=1, document=earlier)])
    return _turn(restored, "You return.")


def _start() -> dict:
    return {"manifest": {"session_id": "campaign:behind"}, "state": {}, "runtime_state": {},
            "simulation_state": {"player_state": {"location_id": "loc:yard"}}}


def _told(document: dict) -> list[str]:
    return [row["visible_response"]["narration"] for row in turns_told(document["runtime_state"])]


def test_an_undone_turn_is_not_told_on_and_its_record_stays() -> None:
    one = _turn(_start(), "You come in.")
    two = _turn(one, "You knock the lamp over.")
    after = _turn(_back(two, one), "You sit down.")
    assert _told(after) == ["You come in.", "You sit down."]
    assert scene_so_far(after) == ["You come in.", "You sit down."]
    assert len(after["runtime_state"]["interaction_timeline"]["events"]) == 4  # the page shows all of it


def test_two_undos_leave_both_behind() -> None:
    one = _turn(_start(), "One.")
    two = _turn(one, "Two.")
    three = _turn(two, "Three.")
    after = _back(_back(three, two), one)
    assert _told(after) == ["One."]


def test_a_save_point_on_a_line_left_behind_counts_again_once_returned_to() -> None:
    one = _turn(_start(), "One.")
    saved = _turn(one, "Two, saved here.")
    undone = _turn(_back(_turn(saved, "Three."), one), "Another way.")
    assert _told(undone) == ["One.", "Another way."]
    assert _told(_back(undone, saved)) == ["One.", "Two, saved here."]


def test_a_range_goes_with_the_last_telling_it_covers() -> None:
    one = _turn(_start(), "One.")
    document = _back(_turn(one, "Two."), one)
    assert document["runtime_state"]["turns_left_behind"] == [{"from": 2, "to": 3}]
    for number in range(60):
        document = _turn(document, f"Turn {number}.")
    assert document["runtime_state"]["turns_left_behind"] == []


def test_a_past_turn_is_judged_by_the_record_it_had() -> None:
    one = _turn(_start(), "One.")
    two = _turn(one, "Two.")
    after = _turn(_back(two, one), "Four.")
    assert [row["sequence"] for row in turns_told(as_before(after["runtime_state"], 3))] == [1, 2]
    assert [row["sequence"] for row in turns_told(as_before(after["runtime_state"], 4))] == [1]


def test_older_tellings_of_this_place_come_first_and_are_cut_short() -> None:
    document = _start()
    for number in range(1, 4):
        document = _turn(document, f"Yard {number}. " + "The gutter drips. " * 40)
    for number in range(1, 9):
        document = _turn(document, f"Road {number}.", "loc:road")
    document = _turn(_turn(document, "Yard again."), "You wait.")
    before = told_before(document)
    assert [text.split(".")[0] for text in before] == ["Yard 1", "Yard 2", "Yard 3", "Road 8"]
    assert all(len(text) <= 300 for text in before)
    assert scene_so_far(document) == ["Yard again.", "You wait."]


def test_a_turn_with_only_the_games_plain_line_tells_no_detail() -> None:
    document = _start()
    for number in range(3):
        document = _turn(document, f"Yard {number}.")
    event = {"interaction_id": "interaction:4", "sequence": 4, "visible_response": {"narration": "You wear the coat."}}
    document = reduce(document, [InteractionRecorded(event=event)])[0]
    document = _turn(_turn(document, "A."), "B.")
    assert told_before(document) == ["Yard 0.", "Yard 1.", "Yard 2."]


def test_what_was_told_more_than_once_here_is_named_to_be_left_out() -> None:
    document = _start()
    document["simulation_state"]["world_model"] = {"locations": {"loc:yard": {"name": "The Old Yard"}},
                                                   "npcs": {"npc:oren": {"name": "Oren Lamp"}}}
    document = _turn(document, "A pump creaks on the road.", "loc:road")
    for words in ("The pump drips. He sets his case down.", 'He shuts the case. "Mind the ladder," he says.',
                  "The cases stand by the yard's gate.", 'A lamp, a ladder. "The ladder," he says, "the bell."',
                  "The lamp gutters over the yard.", "His hands rest."):
        document = _turn(document, words)
    # "case" three times whatever its number; "pump" once here, "ladder" once outside what is said; the place's and the
    # people's names are no details.
    assert worn_details(document) == ["case"]
    assert worn_details(_start()) == []


def test_a_detail_not_told_for_ten_turns_may_come_back() -> None:
    document = _turn(_turn(_start(), "The crane turns."), "The crane stops.")
    assert worn_details(document) == ["crane"]
    for number in range(9):
        document = _turn(document, f"You wait {number}.")
    assert worn_details(document) == []
    document = _turn(document, "The crane turns.")  # a third time in thirty: it doesn't come back turn about
    for number in range(18):
        document = _turn(document, f"You wait {number}.")
        assert worn_details(document) == ["crane"]
    assert worn_details(_turn(document, "You wait on.")) == []


def test_a_described_thing_is_named_by_both_its_words_and_no_further() -> None:
    document = _start()
    for words in ("He wrings the wet cloth and waits.", "She drops a wet cloth, soap still on it."):
        document = _turn(document, words)
    assert worn_details(document) == ["cloth", "wet"]


def test_a_detail_told_while_somebody_was_away_is_not_named_to_them() -> None:
    document = _start()
    for number in range(2):
        document = _turn(document, "The lantern.")
    assert worn_details(document) == ["lantern"]
    assert worn_details(document, "", ["npc:late"]) == []


def test_a_return_puts_the_runtime_back_in_the_order_a_document_is_stored_in() -> None:
    """The order the engine reads: shorter keys first (``document_parts._jsonb_key``), the same for every process."""
    from app.apps.rpg.foundation.state.sections import SECTION_PATHS

    keys = {path[1] for name, paths in SECTION_PATHS.items() if name != "interactions" for path in paths
            if path[0] == "runtime_state"}
    earlier = _start()
    earlier["runtime_state"] = {key: {} for key in sorted(keys)}
    restored, _ = reduce(_start(), [RevisionRestored(source_revision=1, document=earlier)])
    put_back = [key for key in restored["runtime_state"] if key in keys]
    assert len(put_back) > 1 and put_back == sorted(put_back, key=lambda key: (len(key), key))

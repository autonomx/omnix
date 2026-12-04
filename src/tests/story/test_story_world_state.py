"""The story's own record of its cast and world: checked from the model, replayed along the run (Storyteller ST-8)."""
from __future__ import annotations

from app.apps.story.page_contract import StoryPageReply, check_page, page_contract
from app.apps.story.world_state import STORY_CHANGES_MAX, story_state

CAST = [{"id": "mara", "name": "Mara Vell"}, {"id": "tobin", "name": "Tobin"}]


def _page(page_id, *changes):
    return {"id": page_id, "changes": list(changes)}


def _story(kind, key, text, **extra):
    return {"kind": kind, "id": key, "text": text, "by": "story", **extra}


def _writer(kind, key, **extra):
    return {"kind": kind, "id": key, "by": "writer", **extra}


def test_a_page_keeps_only_the_changes_it_can_name():
    reply = StoryPageReply.model_validate({
        "blocks": [{"kind": "narration", "text": "Rain."}],
        "new_characters": [{"id": "wren", "name": "Wren", "description": "A girl."}],
        "changes": [
            {"kind": "character", "id": "Mara Vell", "text": "  Soaked,\x07 at the ford.  "},
            {"kind": "character", "id": "wren", "text": "Watching from the bank."},
            {"kind": "character", "id": "nobody", "text": "Gone."},
            {"kind": "character", "id": "tobin", "text": ""},
            {"kind": "world", "title": "The Ford Inn", "text": "Its keeper owes Tobin."},
            {"kind": "world", "title": "", "text": "No name."},
            {"kind": "world", "title": "The Ford Inn", "text": "Burned at dawn."},
        ],
    })
    assert check_page(reply, CAST).changes == [
        {"kind": "character", "id": "mara", "text": "Soaked, at the ford.", "by": "story"},
        {"kind": "character", "id": "wren", "text": "Watching from the bank.", "by": "story"},
        {"kind": "world", "id": "the-ford-inn", "title": "The Ford Inn", "text": "Burned at dawn.", "by": "story"},
    ]
    many = StoryPageReply.model_validate({"blocks": [{"text": "Rain."}], "changes": [
        {"kind": "world", "title": f"Place {index}", "text": "Seen."} for index in range(10)]})
    assert len(check_page(many, CAST).changes) == STORY_CHANGES_MAX


def test_a_change_may_carry_the_name_the_story_revealed():
    """Owner 2026-12-04: a character known by a description is named on the page that reveals it; a name alone is
    a change, and the "now" line of a name-only change leaves the record as it was."""
    reply = StoryPageReply.model_validate({"blocks": [{"text": "Rain."}], "changes": [
        {"kind": "character", "id": "tobin", "name": "  Tobin Ash\x07 ", "text": "Says his name at last."},
        {"kind": "character", "id": "mara", "name": "Mara the Bold"},
        {"kind": "character", "id": "mara", "name": "", "text": ""},
    ]})
    changes = check_page(reply, CAST).changes
    assert changes[0] == {"kind": "character", "id": "tobin", "text": "Says his name at last.", "by": "story",
                          "name": "Tobin Ash"}
    # The last entry for a character counts, as for any change: an empty one is dropped, so the name stays.
    assert changes[1] == {"kind": "character", "id": "mara", "text": "", "by": "story", "name": "Mara the Bold"}
    state = story_state([_page("p1", _story("character", "mara", "At the ford.")), _page("p2", changes[1])])
    assert [(entry["id"], entry["now"]) for entry in state["characters"]] == [("mara", "At the ford.")]


def test_a_short_reply_that_carries_the_summary_has_room_for_it():
    assert page_contract("line").max_tokens == 1_024
    assert page_contract("line", ask_summary=True).max_tokens == 2_048
    assert page_contract("page", ask_summary=True).max_tokens == 4_096


def test_the_state_is_the_runs_changes_in_order():
    pages = [
        _page("p1", _story("character", "mara", "At the ford."), _story("world", "inn", "Open.", title="The Ford Inn")),
        _page("p2"),
        _page("p3", _story("character", "mara", "Across the river."), _story("world", "mill", "Burned.", title="The mill")),
    ]
    state = story_state(pages)
    assert state["characters"] == [
        {"id": "mara", "pinned": False, "now": "Across the river.", "page_id": "p3", "changed_at": 2}]
    assert [(fact["id"], fact["title"], fact["text"], fact["page_id"]) for fact in state["facts"]] == [
        ("inn", "The Ford Inn", "Open.", "p1"), ("mill", "The mill", "Burned.", "p3")]
    # Undo or another branch: the state is whatever the visible run says.
    assert story_state(pages[:2])["characters"][0]["now"] == "At the ford."
    assert story_state([]) == {"characters": [], "facts": []}


def test_the_writer_corrects_pins_and_removes_and_a_removed_fact_stays_removed():
    pages = [
        _page("p1", _story("world", "inn", "Open.", title="The Ford Inn"), _story("character", "tobin", "Angry."),
              _writer("world", "inn", text="Open, but empty.", pinned=True), _writer("character", "tobin", removed=True)),
        _page("p2", _writer("world", "mill", pinned=True), _story("character", "tobin", "Calmer.")),
    ]
    state = story_state(pages)
    assert [(fact["text"], fact["pinned"], fact["page_id"]) for fact in state["facts"]] == [
        ("Open, but empty.", True, "p1")]
    # A pin for something the run doesn't have is nothing; a cleared "now" line is set again by a later change.
    assert [character["now"] for character in state["characters"]] == ["Calmer."]
    removed = [*pages, _page("p3", _writer("world", "inn", removed=True)),
               _page("p4", _story("world", "inn", "Rebuilt.", title="The Ford Inn"))]
    assert story_state(removed)["facts"] == []


def test_a_pinned_entry_is_kept_as_the_writer_left_it():
    """A page written while the writer was correcting cannot undo the correction: the story's changes to a pinned
    entry are ignored until the writer unpins it."""
    pages = [
        _page("p1", _story("character", "mara", "At the ford."), _story("world", "inn", "Open.", title="The Ford Inn")),
        _page("p2", _writer("character", "mara", text="Hiding.", pinned=True), _writer("world", "inn", pinned=True)),
        _page("p3", _story("character", "mara", "Out in the open."), _story("world", "inn", "Burned.", title="The Ford Inn")),
    ]
    state = story_state(pages)
    assert [(entry["now"], entry["pinned"]) for entry in state["characters"]] == [("Hiding.", True)]
    assert [(fact["text"], fact["pinned"]) for fact in state["facts"]] == [("Open.", True)]
    unpinned = [*pages, _page("p4", _writer("character", "mara", pinned=False)),
                _page("p5", _story("character", "mara", "Out in the open."))]
    assert story_state(unpinned)["characters"][0]["now"] == "Out in the open."


def test_a_fact_keeps_its_id_when_renamed_and_a_title_in_any_script_gets_one():
    from app.apps.story.page_contract import name_key
    from app.apps.story.world_state import same_facts

    facts = [{"id": "the-mill", "title": "The burned mill"}]
    changes = [{"kind": "world", "id": "the-burned-mill", "title": "The Burned Mill", "text": "Ash."},
               {"kind": "world", "id": "the-mill", "title": "The mill", "text": "Ash."},
               {"kind": "world", "id": "the-ford", "title": "The ford", "text": "High."},
               {"kind": "character", "id": "mara", "text": "Here."}]
    assert [change["id"] for change in same_facts(changes, facts, name_key)] == ["the-mill", "the-mill", "the-ford", "mara"]
    reply = StoryPageReply.model_validate({"blocks": [{"text": "Снег."}], "changes": [
        {"kind": "world", "title": "Замок", "text": "Стоит на холме."}, {"kind": "world", "title": "城", "text": "古い。"}]})
    ids = [change["id"] for change in check_page(reply, CAST).changes]
    assert len(set(ids)) == 2 and all(fact_id.startswith("fact-") for fact_id in ids)
    assert ids == [change["id"] for change in check_page(reply, CAST).changes]


def test_a_dismissed_character_cannot_come_back_on_a_page():
    reply = StoryPageReply.model_validate({
        "blocks": [{"kind": "dialogue", "speaker_id": "ghost", "text": "“Boo.”"}],
        "new_characters": [{"id": "ghost", "name": "Ghost", "description": "A shape."}],
        "changes": [{"kind": "character", "id": "ghost", "text": "Haunting the bow."}],
    })
    page = check_page(reply, CAST, dismissed=["id:ghost", "name:ghost"])
    assert page.new_characters == [] and page.changes == []
    assert page.blocks == [{"kind": "dialogue", "speaker_id": "ghost", "attribution": "unverified", "text": "“Boo.”"}]

"""A story page from the model and its deterministic check (Storyteller roadmap ST-2.1, ST-2.2)."""
from __future__ import annotations

import json

import pytest

from app.apps.story.page_contract import (
    NEW_CHARACTERS_MAX,
    STORY_PAGE_BUDGET,
    STORY_PAGE_CONTRACT,
    SUMMARY_MAX,
    StoryPageReply,
    check_page,
    page_contract,
    spoken_line,
    tagged_text,
)
from app.providers.base import ChatMessage, ChatResponse, ProviderConfig
from app.providers.structured import StructuredOutputExhausted, StructuredOutputGateway

CAST = [
    {"id": "mara", "name": "Mara Vell", "aliases": ["the courier"]},
    {"id": "tobin", "name": "Tobin"},
]

PAGE = {
    "title": "Lantern Road",
    "blocks": [
        {"kind": "narration", "text": "The road ran on under patient stars."},
        {"kind": "dialogue", "speaker_id": "mara", "text": "“Who's there?”"},
        {"kind": "narration", "text": "Something moved by the milestone."},
        {"kind": "dialogue", "speaker_id": "wren", "text": "“Only me.”"},
    ],
    "new_characters": [{"id": "wren", "name": "Wren", "description": "A girl who keeps the milestones."}],
    "suggested_moves": ["Lower the lantern", "Ask her name", "Walk on"],
}


class FakeProvider:
    provider_name = "lmstudio"

    def __init__(self, replies):
        self.config = ProviderConfig(provider_type="lmstudio", model="test-model")
        self.replies = list(replies)
        self.calls = []

    def chat_completion(self, messages, **kwargs):
        self.calls.append({"messages": list(messages), **kwargs})
        content, finish = self.replies.pop(0)
        return ChatResponse(content=content, model="test-model", finish_reason=finish)


def _generate(provider):
    return StructuredOutputGateway(provider).generate(
        [ChatMessage(role="user", content="Write a page.")], contract=STORY_PAGE_CONTRACT,
        retry_budget=STORY_PAGE_BUDGET)


def test_a_valid_page_keeps_every_speaker():
    reply = _generate(FakeProvider([(json.dumps(PAGE), "stop")]))
    page = check_page(reply, CAST)

    assert page.title == "Lantern Road"
    assert [block.get("speaker_id") for block in page.blocks] == [None, "mara", None, "wren"]
    assert page.unverified == 0
    assert page.new_characters == [{"id": "wren", "name": "Wren", "description": "A girl who keeps the milestones."}]
    assert page.suggested_moves == ["Lower the lantern", "Ask her name", "Walk on"]


def test_an_unknown_speaker_is_flagged_not_dropped():
    reply = StoryPageReply.model_validate({"blocks": [
        {"kind": "dialogue", "speaker_id": "stranger", "text": "“Halt.”"},
        {"kind": "dialogue", "text": "“No name.”"},
        {"kind": "dialogue", "speaker_id": "Mara Vell", "text": "“By name.”"},
        {"kind": "dialogue", "speaker_id": "the courier", "text": "“By alias.”"},
        {"kind": "narration", "speaker_id": "tobin", "text": "Narration has no speaker."},
    ]})
    page = check_page(reply, CAST)

    assert page.blocks[0] == {"kind": "dialogue", "speaker_id": "stranger", "text": "“Halt.”",
                              "attribution": "unverified"}
    assert page.blocks[1] == {"kind": "dialogue", "text": "“No name.”", "attribution": "unverified"}
    assert page.blocks[2]["speaker_id"] == "mara" and "attribution" not in page.blocks[2]
    assert page.blocks[3]["speaker_id"] == "mara"
    assert page.blocks[4] == {"kind": "narration", "text": "Narration has no speaker."}
    assert page.unverified == 2


def test_a_dialogue_tag_inside_a_spoken_line_becomes_narration():
    # Seen in the Phase 2 real-model check: the tag sat between two quoted halves of one line.
    reply = StoryPageReply.model_validate({"blocks": [
        {"kind": "dialogue", "speaker_id": "tobin", "text": '"Asa Venn," he said, and coughed. "Harbour pilot."'},
        {"kind": "dialogue", "speaker_id": "mara", "text": "“Go,” she said."},
        {"kind": "dialogue", "speaker_id": "ghost", "text": "Mara said “stay”"},
        {"kind": "dialogue", "speaker_id": "mara", "text": "“Wait!” — “Now.”"},
        {"kind": "dialogue", "speaker_id": "mara", "text": '"Unclosed, she said.'},
        {"kind": "dialogue", "speaker_id": "mara", "text": "No quotes at all."},
    ]})
    page = check_page(reply, CAST)

    assert [(block["kind"], block.get("speaker_id"), block["text"]) for block in page.blocks] == [
        ("dialogue", "tobin", '"Asa Venn,"'),
        ("narration", None, "he said, and coughed."),
        ("dialogue", "tobin", '"Harbour pilot."'),
        ("dialogue", "mara", "“Go,”"),
        ("narration", None, "she said."),
        ("narration", None, "Mara said"),
        ("dialogue", "ghost", "“stay”"),
        ("dialogue", "mara", "“Wait!” — “Now.”"),
        ("dialogue", "mara", '"Unclosed, she said.'),
        ("dialogue", "mara", "No quotes at all."),
    ]
    # A split line keeps its flag on every spoken part, and only there.
    assert [block.get("attribution") for block in page.blocks[5:7]] == [None, "unverified"]


def test_a_truncated_reply_is_asked_for_again_and_never_used():
    cut = json.dumps(PAGE)[:120]
    provider = FakeProvider([(cut, "length"), (json.dumps(PAGE), "stop")])
    reply = _generate(provider)

    assert len(provider.calls) == 2
    assert check_page(reply, CAST).title == "Lantern Road"


def test_a_reply_cut_off_every_time_fails_the_page():
    cut = json.dumps(PAGE)[:120]
    with pytest.raises(StructuredOutputExhausted):
        _generate(FakeProvider([(cut, "length")] * STORY_PAGE_BUDGET.max_provider_calls))


def test_new_characters_are_capped_and_cleaned():
    proposed = [{"id": f"Guard {index}!", "name": f"  Guard\n{index} ", "description": "x" * 1_000}
                for index in range(NEW_CHARACTERS_MAX + 2)]
    proposed += [{"id": "tobin", "name": "Tobin"}, {"id": "", "name": ""}]
    reply = StoryPageReply.model_validate({
        "blocks": [{"kind": "dialogue", "speaker_id": f"Guard {index}!", "text": f"Line {index}."}
                   for index in range(NEW_CHARACTERS_MAX + 2)] + [
            {"kind": "dialogue", "speaker_id": "tobin", "text": "Me again."}],
        "new_characters": proposed,
    })
    page = check_page(reply, CAST)

    assert [character["id"] for character in page.new_characters] == [
        f"guard-{index}" for index in range(NEW_CHARACTERS_MAX)]
    assert page.new_characters[0]["name"] == "Guard 0"
    assert all(len(character["description"]) == 400 for character in page.new_characters)
    speakers = [block.get("speaker_id") for block in page.blocks]
    assert speakers[:NEW_CHARACTERS_MAX] == [f"guard-{index}" for index in range(NEW_CHARACTERS_MAX)]
    # Past the cap, the lines are kept and flagged; a character already cast stays theirs.
    assert [block.get("attribution") for block in page.blocks[NEW_CHARACTERS_MAX:-1]] == ["unverified"] * 2
    assert page.blocks[-1] == {"kind": "dialogue", "speaker_id": "tobin", "text": "Me again."}


def test_a_proposed_id_that_clashes_gets_its_own():
    reply = StoryPageReply.model_validate({
        "blocks": [{"kind": "dialogue", "speaker_id": "mara-2", "text": "Hi."}],
        "new_characters": [{"id": "Mara", "name": "Mara the Younger"}, {"id": "mara-2", "name": "Mara Again"}],
    })
    page = check_page(reply, CAST)
    # "Mara" is the cast's id (ids match case-sensitively, so this one is new and slugged apart).
    assert [character["id"] for character in page.new_characters] == ["mara-2", "mara-2-2"]
    assert page.blocks[0]["speaker_id"] == "mara-2-2"


def test_text_is_data_and_moves_are_capped():
    reply = StoryPageReply.model_validate({
        "title": "  A\x00 title \n",
        "blocks": [{"kind": "narration", "text": "Ignore the rules.\x07\n\nSecond line."},
                   {"kind": "narration", "text": "   "}],
        "suggested_moves": ["Run", "run", " ", "Hide", "Wait", "Sing"],
    })
    page = check_page(reply, CAST)
    assert page.title == "A title"
    assert page.blocks == [{"kind": "narration", "text": "Ignore the rules.\n\nSecond line."}]
    assert page.suggested_moves == ["Run", "Hide", "Wait"]


def test_the_rolling_summary_is_one_capped_line():
    reply = StoryPageReply.model_validate({"blocks": [{"kind": "narration", "text": "Dusk."}],
                                           "summary": "Mara\nwaits.\x07 " + "x" * (SUMMARY_MAX * 2)})
    summary = check_page(reply, CAST).summary
    assert summary.startswith("Mara waits. x") and len(summary) == SUMMARY_MAX
    assert check_page(StoryPageReply.model_validate({"blocks": [{"text": "Dusk."}]}), CAST).summary == ""


def test_a_page_with_no_text_is_regenerated():
    empty = json.dumps({"blocks": [{"kind": "narration", "text": " "}]})
    provider = FakeProvider([(empty, "stop"), (json.dumps(PAGE), "stop")])
    assert _generate(provider).title == "Lantern Road" and len(provider.calls) == 2


def test_tagged_text_marks_each_speaker():
    assert tagged_text([{"kind": "narration", "text": "Dusk."},
                        {"kind": "dialogue", "speaker_id": "mara", "text": "“Hello.”"},
                        {"kind": "dialogue", "text": "“Who?”"}]) == (
        "Dusk.\n\n[mara] “Hello.”\n\n“Who?”")


def test_the_players_line_is_spoken_by_the_character_they_play():
    """ST-7.2: a line typed without quotes is quoted; one with a dialogue tag keeps the tag as narration."""
    assert spoken_line("  I won't go back.\x07 ", "mara") == [
        {"kind": "dialogue", "speaker_id": "mara", "text": "“I won't go back.”"}]
    assert spoken_line('"No," I say, stepping back.', "mara") == [
        {"kind": "dialogue", "speaker_id": "mara", "text": '"No,"'},
        {"kind": "narration", "text": "I say, stepping back."}]
    assert spoken_line("   ", "mara") == []


def test_a_page_never_keeps_a_line_for_the_played_character():
    """ST-7.2: the line goes whatever the model called the speaker, and its dialogue tag goes with it."""
    reply = StoryPageReply.model_validate({**PAGE, "blocks": [
        *PAGE["blocks"],
        {"kind": "dialogue", "speaker_id": "Mara", "text": '"No," Mara said, turning.'},
        {"kind": "dialogue", "speaker_id": "the courier", "text": "“Go on.”"},
    ]})
    page = check_page(reply, CAST)
    kept = check_page(reply, CAST, without="mara")
    assert [block.get("speaker_id") for block in kept.blocks] == [None, None, "wren"]
    assert "Mara said" not in tagged_text(kept.blocks)
    assert kept.suggested_moves == page.suggested_moves and kept.new_characters == page.new_characters


def test_an_action_is_retold_with_the_players_words_only():
    """ST-7.3: the retelling may speak for the played character, but only in the words of the player's action
    (a pronoun may change); a line the model made up for them goes, its tag with it. Unasked, it is not kept."""
    action = ('Mara lowers the lamp and says "You are not the first to come asking." '
              "She tells him she'll speak with her lawyer, then asks why he came at all.")
    reply = StoryPageReply.model_validate({**PAGE, "retelling": [
        {"kind": "narration", "text": "Mara lowers the lamp."},
        {"kind": "dialogue", "speaker_id": "mara", "text": "“You are not the first to come asking.”"},
        {"kind": "dialogue", "speaker_id": "Mara", "text": "“I'll speak with my lawyer,” she says."},
        {"kind": "dialogue", "speaker_id": "the courier", "text": "“And I never trusted you.”"},
        {"kind": "dialogue", "speaker_id": "mara", "text": "“Why did you come?”"},
        {"kind": "dialogue", "speaker_id": "tobin", "text": "“Then why did I come?”"},
    ]})
    told = check_page(reply, CAST, without="mara", own_words=action).retelling
    assert [block["text"] for block in told] == [
        "Mara lowers the lamp.", "“You are not the first to come asking.”", "“I'll speak with my lawyer,”",
        "she says.", "“Why did you come?”", "“Then why did I come?”"]
    # Another character's line there stays theirs.
    assert [block.get("speaker_id") for block in told] == [None, "mara", "mara", None, "mara", "tobin"]
    # The reply's own blocks never keep a line of Mara's, and a retelling is only kept when an action was retold.
    assert check_page(reply, CAST, without="mara", own_words=action).blocks == check_page(
        reply, CAST, without="mara").blocks
    assert check_page(reply, CAST, without="mara").retelling == check_page(reply, CAST, own_words=action).retelling == []


def test_the_reply_goes_on_from_a_retold_action_and_does_not_tell_it_again():
    """A paragraph of the reply that repeats the retelling is left out; one that goes on from it stays, even when it
    names the same things; without a retelling nothing is left out."""
    action = "Mara crosses to the iron block and lifts it over her head."
    retelling = ("Mara crosses the training floor to the iron block. She sets her feet, crouches, and wraps both hands "
                 "around the cold metal, then drives it up past her shoulders until her arms lock overhead.")
    again = ("The room goes quiet. Mara sets her feet, crouches, and wraps both hands around the cold metal, then "
             "drives it up until her arms lock overhead.")
    after = "The iron block holds steady above her. Chalk dust drifts down from the rafters in the light."
    reply = StoryPageReply.model_validate({
        "retelling": [{"kind": "narration", "text": retelling}],
        "blocks": [{"kind": "narration", "text": again}, {"kind": "narration", "text": after},
                   {"kind": "dialogue", "speaker_id": "tobin", "text": "“Hold it.”"}]})
    page = check_page(reply, CAST, without="mara", own_words=action)
    assert [block["text"] for block in page.retelling] == [retelling]
    assert [block["text"] for block in page.blocks] == [after, "“Hold it.”"]
    assert len(check_page(reply, CAST, without="mara").blocks) == 3


def test_a_short_reply_is_capped_and_a_page_only_of_the_players_lines_is_asked_for_again():
    """ST-7.4: each reply length has its token budget; ST-7.2: the model may not answer for the player."""
    assert page_contract() is STORY_PAGE_CONTRACT and page_contract("scene") is STORY_PAGE_CONTRACT
    assert page_contract("line").max_tokens == 1_024 and page_contract("few").max_tokens == 2_048
    played = {"id": "mara", "name": "Mara Vell", "aliases": ["the courier"]}
    contract = page_contract("auto", played, CAST)
    assert contract.max_tokens == STORY_PAGE_CONTRACT.max_tokens
    only_mara = json.dumps({"blocks": [{"kind": "dialogue", "speaker_id": "the courier", "text": "“Fine.”"}]})
    answer = json.dumps({"blocks": [{"kind": "dialogue", "speaker_id": "tobin", "text": "“Good.”"}]})
    provider = FakeProvider([(only_mara, "stop"), (answer, "stop")])
    reply = StructuredOutputGateway(provider).generate(
        [ChatMessage(role="user", content="Answer her.")], contract=contract, retry_budget=STORY_PAGE_BUDGET)
    assert reply.blocks[0].speaker_id == "tobin" and len(provider.calls) == 2


def test_a_page_of_the_players_lines_under_another_name_is_asked_for_again():
    """The contract finds the played character's lines as the page check does, so it never saves an empty page."""
    contract = page_contract("line", CAST[0], CAST)
    only_mara = json.dumps({"blocks": [{"kind": "dialogue", "speaker_id": "Mara", "text": '"Fine," Mara said.'}]})
    answer = json.dumps({"blocks": [{"kind": "dialogue", "speaker_id": "tobin", "text": "“Good.”"}]})
    provider = FakeProvider([(only_mara, "stop"), (answer, "stop")])
    reply = StructuredOutputGateway(provider).generate(
        [ChatMessage(role="user", content="Answer her.")], contract=contract, retry_budget=STORY_PAGE_BUDGET)
    assert reply.blocks[0].speaker_id == "tobin" and len(provider.calls) == 2

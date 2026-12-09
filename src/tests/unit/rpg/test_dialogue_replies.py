"""What the hero might say next (docs/rpg/design/dialogue.md, "Replies"): the person's line ends with a hidden
REPLIES line, in the same call; the rules decide which are offered, and none is ever shown as their words."""
from __future__ import annotations

from app.apps.rpg.rules.dialogue.plan import DialoguePlan
from app.apps.rpg.rules.dialogue.replies import MAX_REPLIES, MAX_REPLY_CHARS, offered_replies, read_replies
from app.apps.rpg.session.turn import dialogue

TAMSIN = DialoguePlan(speaker_id="npc:tamsin", speaker_name="Tamsin Rho",
                      secrets=("She forged the second record herself",))
WRITTEN = (
    'Tamsin sets the tape drive down. "Tell me something a copy wouldn\'t think to season in."\n'
    'OFFERS: {"offers": []}\n'
    'REMEMBERS: {"memories": [{"kind": "asked", "subject": "hero", "text": "the hero asked to be checked", '
    '"importance": 2}]}\n'
    'REPLIES: {"replies": ["I still burn my tongue on the first sip, every time.", '
    '"Who else has seen my double?", "I set my hand on the table, palm up."]}'
)


def test_the_replies_line_is_read_and_the_offers_and_remembers_lines_still_are() -> None:
    rest, replies = dialogue._replies_split(WRITTEN)
    assert replies == ["I still burn my tongue on the first sip, every time.", "Who else has seen my double?",
                       "I set my hand on the table, palm up."]
    rest, memories = dialogue._remembers_split(rest)
    answer, offers = dialogue._offers_split(rest)
    assert answer.strip() == 'Tamsin sets the tape drive down. "Tell me something a copy wouldn\'t think to season in."'
    assert offers == [] and memories and memories[0]["kind"] == "asked"


def test_a_replies_line_in_any_order_or_without_its_mark_is_still_the_reading_never_their_words() -> None:
    first = 'He nods. "Fine."\nreplies: {"replies": ["Then show me."]}\nOFFERS: {"offers": []}'
    rest, replies = dialogue._replies_split(first)
    assert replies == ["Then show me."] and "replies" not in rest.lower() and "OFFERS" in rest
    rest, replies = dialogue._replies_split('He nods. "Fine."\n{"replies": ["Then show me."]}')
    assert rest.strip() == 'He nods. "Fine."' and replies == ["Then show me."]
    assert dialogue._replies_split('"Hello."') == ('"Hello."', None)
    assert dialogue._spoken('He nods. "Fine."\nREPL') == 'He nods. "Fine."\n'  # never shown as it grows


def test_the_rules_offer_short_distinct_replies_that_keep_the_speakers_secrets() -> None:
    proposed = ["  1. \"Who else has seen my double?\" ", "who else has seen my DOUBLE", "You: Check me, then.",
                "She forged the second record herself, right?", "x" * (MAX_REPLY_CHARS + 1), "", "...",
                "you may check me, im a open book", "I show her my scar.", "One more."]
    offered = offered_replies(TAMSIN, proposed, said="you may check me, im a open book")
    # Quotes and labels go, a repeat and the player's own line go, the secret goes, the overlong goes; three at most.
    assert offered == ("Who else has seen my double?", "Check me, then.", "I show her my scar.")
    assert len(offered) == MAX_REPLIES
    assert offered_replies(TAMSIN, None, said="") == ()


def test_a_reading_in_no_shape_is_no_reading() -> None:
    for raw in ("", "none", "{}", '{"replies": "go on"}', "{broken"):
        assert read_replies(raw) is None, raw
    assert read_replies('{"replies": ["a", 3, "b"]}') == ["a", "b"]


def test_the_writer_is_asked_for_the_replies_and_the_answer_carries_only_the_rules_choice(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway

    prompts: list[str] = []

    class _Gateway:
        def generate(self, prompt, **_kwargs):
            prompts.append(prompt)
            return WRITTEN

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(dialogue, "narration_draft_active", lambda: False)
    shown = dialogue._answer(TAMSIN, {}, "you may check me", dialogue._write_line(TAMSIN, {}, "you may check me"))
    assert dialogue.REPLIES_MARK in prompts[0]
    assert shown.shown and shown.words == "Tell me something a copy wouldn't think to season in."
    assert shown.replies == ("I still burn my tongue on the first sip, every time.", "Who else has seen my double?",
                             "I set my hand on the table, palm up.")


def test_a_reply_offers_coin_only_for_what_this_speaker_asks_now() -> None:
    # Found in a real Vesper-9 run (2026-12-09): Dex, who asked nothing, was offered "I'll pay the toll for the
    # eastbound answer", the toll Pell had asked and been paid; and Pell's ask of 1 silver, 8 copper was answered with
    # "I'll buy eight copper's worth".
    dex = DialoguePlan(speaker_id="npc:dex", speaker_name="Dex Marlowe")
    assert offered_replies(dex, ["I'll pay the toll for the eastbound answer.", "Here's two silver for your trouble.",
                                 "Fine. When should I come back?", "I'll pay you back someday? Never mind."],
                           "Can we start over?") == ("Fine. When should I come back?",)
    pell = DialoguePlan(speaker_id="npc:pell", speaker_name="Pell Sato",
                        asking=({"about": "the bench", "terms": "1 silver, 8 copper or convincing"},))
    assert offered_replies(pell, ["Here's a silver and eight copper. Now talk.",
                                  "I'll buy eight copper's worth of your stock.", "Why does it matter to you?"],
                           "What did you see?") == ("Here's a silver and eight copper. Now talk.",
                                                    "Why does it matter to you?")

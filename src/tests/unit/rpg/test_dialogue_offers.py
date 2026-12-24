"""A person's answer offers the hero only what the plan holds (docs/rpg/design/dialogue.md, "The line"): the writer
lists what its answer offers on a last OFFERS line, in the same call (F3), and the rules decide what is beyond the
plan."""
from __future__ import annotations

import json

from app.apps.rpg.rules.dialogue.offers import MAX_OFFERS, holdings, offered_beyond, read_offers
from app.apps.rpg.rules.dialogue.plan import DialoguePlan
from app.apps.rpg.session.turn import dialogue

STATIC = DialoguePlan(speaker_id="npc:static", speaker_name="Brother Static", sells=("Gear repair",))
ASKED = DialoguePlan(speaker_id="npc:static", speaker_name="Brother Static", sells=("Gear repair",),
                     wares=("Gear repair for 4 silver",), ware_names=("Gear repair",))


def test_what_the_plan_holds_is_all_they_stock_the_priced_facts_and_the_quest_offered() -> None:
    assert holdings(STATIC) == ["for sale: Gear repair"]  # theirs to offer, asked about or not
    assert holdings(ASKED) == ["for sale: Gear repair for 4 silver"]
    quest = DialoguePlan(speaker_id="a", speaker_name="A", for_a_price=("what the old road hides, for 2 silver",),
                         quest_offer={"title": "A Clean Signal"})
    assert holdings(quest) == ["to tell, for a price: what the old road hides, for 2 silver", "a quest: A Clean Signal"]


def test_what_is_offered_beyond_the_plan_is_what_the_reader_matched_to_nothing() -> None:
    """The 2026-12-06 replay that the phrase list missed: "There's a pot of broth on the back burner and bread from this
    morning, and I'd say that's a fair offer"."""
    held = holdings(STATIC)
    reading = read_offers('{"offers": [{"thing": "a pot of broth", "holds": 0}, {"thing": "bread", "holds": "1"},'
                          ' {"thing": "gear repair", "holds": 1}, {"thing": "a bed", "holds": 7}, {"thing": " "}]}')
    assert offered_beyond(reading, held) == ("a pot of broth", "bread", "a bed")  # "1" is no number; 7 holds nothing
    assert offered_beyond(read_offers('{"offers": [{"thing": "gear repair", "holds": 1}]}'), held) == ()
    assert offered_beyond(read_offers('Sure! {"offers": []}'), held) == ()


def test_a_reading_in_no_shape_is_no_reading() -> None:
    for raw in ("", "nothing offered", "{}", '{"offers": "none"}', "{broken"):
        assert read_offers(raw) is None, raw
    many = json.dumps({"offers": [{"thing": f"thing {n}", "holds": 0} for n in range(20)]})
    assert len(read_offers(many)) == MAX_OFFERS


def test_the_writer_is_told_what_the_speaker_holds_and_its_offers_line_is_never_shown(monkeypatch) -> None:
    from app.apps.rpg.foundation import llm_app_gateway

    prompts: list[str] = []
    drafts: list[str] = []
    parts = ("Static nods. ", '"The pot is ', 'yours."\nOFF', 'ERS: {"offers": [{"thing": "the pot", "holds": 0}]}')

    class _Gateway:
        def generate_stream(self, prompt, **_kwargs):
            prompts.append(prompt)
            yield from ({"text": part} for part in parts)

    monkeypatch.setattr(llm_app_gateway, "build_app_llm_gateway", lambda: _Gateway())
    monkeypatch.setattr(dialogue, "narration_draft_active", lambda: True)
    monkeypatch.setattr(dialogue, "publish_narration_draft", drafts.append)
    raw = dialogue._write_line(ASKED, {}, "what do we have to eat?")
    assert '"holds_to_offer":{"1":"for sale: Gear repair for 4 silver"}' in prompts[0].rsplit("<<<WORLD_DATA", 1)[1]
    assert dialogue.OFFERS_MARK in prompts[0]  # the writer is asked for the line
    assert not any("OFF" in draft for draft in drafts) and drafts[-1] == 'Static nods. "The pot is yours."'
    answer, reading = dialogue._offers_split(raw)
    assert answer.strip() == 'Static nods. "The pot is yours."'
    assert offered_beyond(reading, holdings(ASKED)) == ("the pot",)
    assert dialogue._offers_split('"Hello."') == ('"Hello."', None)  # no OFFERS line: no reading


def test_an_offers_line_written_without_its_mark_is_still_the_reading_never_their_words() -> None:
    raw = 'He shakes his head. "That bowl is spoken for."\n\n{"offers": [{"thing": "the bowl", "holds": 0}]}'
    answer, reading = dialogue._offers_split(raw)
    assert answer.strip() == 'He shakes his head. "That bowl is spoken for."'
    assert reading == [{"thing": "the bowl", "holds": 0}]
    # The mark written in another case is the same mark: its JSON is never spoken.
    answer, reading = dialogue._offers_split('Sit, then. Offers: {"offers": [{"thing": "a seat", "holds": 1}]}')
    assert answer.strip() == "Sit, then." and reading == [{"thing": "a seat", "holds": 1}]
    assert dialogue._spoken('He nods. "Fine."\n{"off') == 'He nods. "Fine."'  # never shown as it grows
    assert dialogue._spoken('He nods. "Fine."') == 'He nods. "Fine."'


def test_asked_about_their_own_trouble_they_ask_for_the_help_they_want() -> None:
    """The Vesper playthrough: Juno Rask told of the shift nobody worked, and never asked for help finding out."""
    from app.apps.rpg.rules.dialogue.plan import build_plan
    from .test_dialogue_plan import ORIK, _simulation

    simulation = _simulation()
    world = simulation["world_model"]
    world["knowledge"] = [{"npc_id": ORIK, "facts": [
        {"fact_id": "orik-barge", "text": "A barge came in unlogged.", "shares": "freely", "topics": ["barge", "night log"]},
        {"fact_id": "orik-ale", "text": "The ale is thin.", "shares": "freely", "topics": ["ale", "barge"]}]}]
    world["quests"] = {"quest:barge": {"quest_id": "quest:barge", "title": "The Barge Nobody Saw", "giver_id": ORIK,
                                       "objective": "Find out who struck it from the night log"}}
    asked = build_plan(simulation, ORIK, "What about that barge?", topics=("orik-barge",))
    assert asked is not None and asked.quest_offer["quest_id"] == "quest:barge"
    assert build_plan(simulation, ORIK, "How is the ale?", topics=("orik-ale",)).quest_offer == {}  # one word shared
    assert build_plan(simulation, ORIK, "Good evening.").quest_offer == {}
    world["quests"]["quest:barge"]["giver_id"] = "npc:somebody_else"
    assert build_plan(simulation, ORIK, "And the barge?", topics=("orik-barge",)).quest_offer == {}  # another's to ask

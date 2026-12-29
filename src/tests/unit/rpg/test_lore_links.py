"""Names that open their lore (evolution roadmap EV-12): the links of a final text, never a mark in a draft, nothing
kept from the hero linked or shown, and the entry a click opens."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.narration import lore_links
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
LIORA, VILLAGE, RUINS = "npc:liora-fen", "location:aurelia:starfall-village", "location:aurelia:moonroot-ruins"
SECRET = "she hears the Meridian Gate whisper the protagonist's true Earth name"


def _simulation() -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    simulation = document["simulation_state"]
    simulation["world_model"]["npcs"][LIORA]["secrets"] = [SECRET]
    simulation["world_model"]["npcs"][LIORA]["description"] = f"A foxkin guide. In truth {SECRET}."
    return simulation


def _linked(text: str, simulation: dict, marks=()) -> list[tuple[str, str]]:
    return [(text[span["start"]:span["end"]], span["entry_id"])
            for span in lore_links.spans(text, simulation, marks=marks)]


def test_names_as_written_link_their_entries_and_common_words_do_not() -> None:
    simulation = _simulation()
    text = "Liora Fen waves you toward Starfall Village; the village is quiet."
    assert _linked(text, simulation) == [("Liora Fen", LIORA), ("Starfall Village", VILLAGE)]
    assert _linked("Liora smiles.", simulation) == [("Liora", LIORA)]  # a person's own name, shared by no one


def test_a_mark_links_only_a_name_of_an_entry_the_world_has() -> None:
    simulation = _simulation()
    marked = "You reach [[the village|location:aurelia:starfall-village]] and [[a guide|npc:liora-fen]], [[x|npc:no]]."
    shown = lore_links.note(marked)
    assert shown == "You reach the village and a guide, x."
    marks = lore_links.taken()
    assert lore_links.noted() == ()  # one response's marks are forgotten once taken
    assert _linked(shown, simulation, marks) == []  # "the village" and "a guide" are not their names
    assert _linked("At STARFALL VILLAGE.", simulation, [("STARFALL VILLAGE", VILLAGE)]) == [("STARFALL VILLAGE", VILLAGE)]
    assert _linked("Liora Fen is here; she will fen.", simulation, [("Liora Fen", LIORA)]) == [("Liora Fen", LIORA)]


def test_a_name_two_entries_share_links_only_the_one_a_mark_names() -> None:
    simulation = _simulation()
    simulation["world_model"]["locations"]["location:aurelia:other"] = {"name": "Starfall Village"}
    assert _linked("Starfall Village", simulation) == []
    assert _linked("Starfall Village", simulation, [("Starfall Village", VILLAGE)]) == [("Starfall Village", VILLAGE)]


def test_nothing_kept_from_the_hero_is_linked_or_shown() -> None:
    simulation = _simulation()
    simulation["world_model"]["locations"][RUINS]["hidden"] = True
    assert _linked("The Moonroot Ruins", simulation) == []
    assert lore_links.entry_view({"simulation_state": simulation}, RUINS) is None
    view = lore_links.entry_view({"simulation_state": simulation}, LIORA)
    assert view is not None and view["name"] == "Liora Fen"
    shown = json.dumps(view)
    assert "secrets" not in shown and "whisper" not in shown  # no secret field, and no sentence telling one
    simulation["world_model"]["npcs"][LIORA]["description"] = "She minds the inn, and secretly takes bribes to stay open."
    kept = lore_links.entry_view({"simulation_state": simulation}, LIORA)
    assert kept is not None and kept["lore"]["description"] == "She minds the inn."
    assert "bribes" not in json.dumps(kept)


def test_a_persons_card_tells_how_they_and_the_hero_stand() -> None:
    """The playtest: a click on a speaker's name should tell who they are and how they and the hero stand."""
    simulation = _simulation()
    simulation.setdefault("relationship_state", {})[LIORA] = {"trust": 60}
    simulation.setdefault("dialogue", {})["knows_hero_name"] = [LIORA]
    simulation["people_memory"] = {LIORA: [
        {"memory_id": "m1", "day": 1, "kind": "confided", "text": "The hero said they came through the Gate."},
        {"memory_id": "m2", "day": 3, "kind": "promised", "status": "open", "text": f"The hero promised: {SECRET}."},
    ]}
    simulation["trade"] = {"ledger": [{"provider_id": LIORA, "what": "1 × Map", "copper": 50, "deal": "bought"}]}
    simulation["world_model"].setdefault("offers", {})[LIORA] = [{"label": "Guided walk", "price": {"silver": 2}}]
    simulation["quest_state"]["quests"].append(
        {"quest_id": "quest:guide", "title": "Walk with Liora", "status": "active", "giver_id": LIORA})
    simulation["quest_state"]["quests"].append(
        {"quest_id": "quest:kept", "title": "Not Yet Offered", "status": "held", "giver_id": LIORA})

    with_you = lore_links.entry_view({"simulation_state": simulation}, LIORA)["with_you"]
    assert with_you["regard"] == "friendly" and with_you["knows_your_name"] is True
    assert with_you["sells"] == ["Guided walk"]
    assert {"title": "Walk with Liora", "status": "active"} in with_you["quests"]
    assert all(quest["title"] != "Not Yet Offered" for quest in with_you["quests"])  # not offered yet: not shown
    assert with_you["remembers"][0]["day"] == 3 and with_you["remembers"][0]["promise"] == "open"  # newest first
    assert "whisper" not in json.dumps(with_you)  # a memory that would tell a secret does not
    assert with_you["dealings"] == ["You bought 1 × Map from them for 5 silver"]
    assert "trust" not in json.dumps(with_you)  # how they take the hero, in a word: never a number

    village = lore_links.entry_view({"simulation_state": simulation}, VILLAGE)
    assert "with_you" not in village  # only a person has one


def test_a_draft_never_shows_a_mark_and_a_final_text_loses_no_words() -> None:
    assert lore_links.strip_marks("You see [[Liora Fen|npc:liora-fen]] by [[Starf", draft=True) == "You see Liora Fen by "
    assert lore_links.strip_marks("You meet [[Rhea|npc:rhea and she nods.") == "You meet Rhea and she nods."
    # an article before a mark whose words begin with one is written once
    assert lore_links.strip_marks("The [[the Undertone|ent:places:undertone]] hums.") == "The Undertone hums."
    # and a name written just before its own mark, once
    assert lore_links.strip_marks("You lay the Clean Frame [[Clean Frame|item:frame]] down.") == "You lay the Clean Frame down."
    assert lore_links.strip_marks("Nell [[Nell Kessick|npc:nell]] nods.") == "Nell Kessick nods."
    # a marked name's article begins a sentence with a capital, and only a sentence
    mile = "[[the Dead Mile|loc:mile]]"
    assert lore_links.strip_marks(f"It ends. {mile} is dark, and {mile} is long.") == (
        "It ends. The Dead Mile is dark, and the Dead Mile is long.")
    assert lore_links.strip_marks(f"You wait... {mile} hums.") == "You wait... the Dead Mile hums."


def test_the_links_of_a_response_and_what_the_hero_hears_of_by_them() -> None:
    simulation = _simulation()
    simulation["hero_knowledge"] = {"entries": {VILLAGE: {"kind": "visited"}}}
    visible = {"narration": "Starfall Village is busy.", "messages": [{"text": "Find Liora Fen."}]}
    links = lore_links.visible_links(visible, simulation)
    assert links == {"narration": [{"entry_id": VILLAGE, "start": 0, "end": 16}],
                     "messages": [[{"entry_id": LIORA, "start": 5, "end": 14}]]}
    assert lore_links.heard_of_now(links, simulation) == [LIORA]


def test_a_quote_inside_narration_is_spoken_by_its_speaker_when_they_are_there() -> None:
    simulation = _simulation()
    simulation["present_npc_state"] = {"present_npc_ids": [LIORA]}
    text = lore_links.note('Liora leans close. <<npc:liora-fen|"Stay near me.">> <<npc:no-one|"Who?">>')
    assert text == 'Liora leans close. "Stay near me." "Who?"'
    spoken = lore_links.voices(text, simulation, lore_links.taken_quotes())
    assert [(text[row["start"]:row["end"]], row["speaker_id"]) for row in spoken] == [('"Stay near me."', LIORA)]
    assert lore_links.taken_quotes() == ()
    assert lore_links.strip_marks('He says <<npc:x|"Hold', draft=True) == "He says "


def test_a_marked_quote_written_with_no_quotation_marks_is_shown_as_speech() -> None:
    """"<<person:hero_kin:1|I know every stack in this place.>>" was shown bare: nobody could tell it was said."""
    from app.apps.rpg.narration.narrative_provider import _unmarked

    text = "The shelves lean. <<ent:kin|I know every stack in this place.>> Dust falls."
    assert lore_links.strip_marks(text) == 'The shelves lean. "I know every stack in this place." Dust falls.'
    block = _unmarked({"blocks": [{"text": text, "claims": []}]})["blocks"][0]
    mark = block["quote_marks"][0]
    assert block["text"][mark["start"]:mark["end"]] == '"I know every stack in this place."'
    assert lore_links.taken_quotes() == (("ent:kin", '"I know every stack in this place."'),)
    for written in ('<<a|"Fine," she says. "Go.">>', "<<a|“Go.”>>"):  # one that has them keeps its own
        assert lore_links.quoted(written) == written

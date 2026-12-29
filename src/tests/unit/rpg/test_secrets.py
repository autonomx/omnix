"""What may be said (rules/secrets.py): a world's secrets stay in their own fields, out of everything shown or sent."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.secrets import QuestLine, names_a_secret, outward, public_canon, sayable
from app.apps.rpg.session.upgrades.hidden_truths import keep_secrets_to_themselves

TRUTH = "Her childhood was assembled from incompatible donors, making her living proof of an illegal experiment."
CANON = {
    "entities": {"ent:mara": {"name": "Mara Vey", "hidden_truth": TRUTH,
                              "description": f"A memory courier.\n\nShe drinks station coffee. {TRUTH} She wants proof."}},
    "facts": [{"id": "fact:mara", "content": f"A memory courier. {TRUTH}", "entity_refs": ["ent:mara"]}],
    "documents": [{"id": "doc:actors", "full_text": f"Mara Vey carries memories.\n\n{TRUTH}"}],
}


def test_a_canons_secrets_leave_everything_but_their_own_fields() -> None:
    """The tenth review: a lore world's every fact and page carried its hidden truth to the lore panel and the
    narrator's evidence."""
    public = public_canon(CANON)
    mara = public["entities"]["ent:mara"]
    assert mara["hidden_truth"] == TRUTH  # kept where the rules that guard it read it
    assert mara["description"] == "A memory courier.\n\nShe drinks station coffee. She wants proof."  # as written else
    assert public["facts"][0]["content"] == "A memory courier."
    assert public["documents"][0]["full_text"] == "Mara Vey carries memories."
    assert public_canon({"facts": [{"content": "Nothing hidden here."}]}) == {"facts": [{"content": "Nothing hidden here."}]}


@pytest.mark.parametrize(("written", "seen"), [
    ("Commander of the gate, he counts heads with a staff, closes the shaft when crowds swell, and secretly takes bribes "
     "to keep his men loyal.", "Commander of the gate, he counts heads with a staff, closes the shaft when crowds swell."),
    ("A confessor who tends the wounded. He hides that fresh marrow healed him as a boy.",
     "A confessor who tends the wounded."),
    ("Vosk rents beds to every faction. He feels the heartbeat through his floor and tells no one.",
     "Vosk rents beds to every faction."),
    ("She keeps a hidden shrine and quietly courts its pilgrims.", "She keeps a hidden shrine and quietly courts its pilgrims."),
])
def test_a_persons_description_is_shown_without_what_it_says_they_hide(written: str, seen: str) -> None:
    """The playtest: "Where is the watch?" looked at its captain, and told the hero he "secretly takes bribes"."""
    assert outward(written) == seen
    person = {"id": "ent:a", "kind": "actor", "name": "A", "description": written, "secrets": ["He is afraid of the dark."]}
    public = public_canon({"entities": {"ent:a": person}, "documents": [{"full_text": f"People. {written} More."}]})
    assert public["entities"]["ent:a"]["description"] == seen
    assert public["documents"][0]["full_text"] == f"People. {seen} More."


def test_a_sentence_sharing_only_small_words_with_a_secret_is_kept() -> None:
    """The tenth review: "the", "is" and "a" made "The mayor is a kind old man" a secret's."""
    assert sayable("The mayor is a kind old man who feeds the stray cats.", ("The mayor is a Helix agent.",)) == (
        "The mayor is a kind old man who feeds the stray cats.")
    assert sayable("The mayor smiles. The mayor is a Helix agent.", ("The mayor is a Helix agent.",)) == "The mayor smiles."


def test_version_11_takes_the_secrets_out_of_a_campaigns_world_model() -> None:
    """A campaign begun before: its world model's people and places kept their hidden truths in their descriptions."""
    place = "An interchange of dark water. Platform Zero receives a driverless wartime train on irregular nights."
    document = {
        "campaign_bible_projection": {"entities": {"p:station": {
            "id": "p:station", "name": "Black Rain Station",
            "hidden_truth": "Platform Zero receives a driverless wartime train on irregular nights."}}},
        "simulation_state": {"world_model": {
            "locations": {"p:station": {"name": "Black Rain Station", "description": place}},
            "npcs": {"npc:mara": {"name": "Mara Vey", "secrets": [TRUTH], "description": f"A courier. {TRUTH}"}},
        }},
    }
    world = keep_secrets_to_themselves(document)["simulation_state"]["world_model"]
    assert world["locations"]["p:station"]["description"] == "An interchange of dark water."
    assert world["npcs"]["npc:mara"]["description"] == "A courier." and world["npcs"]["npc:mara"]["secrets"] == [TRUTH]


def test_an_authors_sentence_that_shares_nouns_with_a_secret_tells_none_of_it() -> None:
    """The eleventh review: the starter town's quest objective and a public patrol fact share nouns with the
    innkeeper's secrets, and the filter blanked them."""
    canon = {
        "characters": [{"id": "npc:bran", "name": "Bran", "secrets": [
            "The sealed crates come from the old quarry, and Bran is paid to keep them out of the ledger.",
            "He abandoned his post at the Northern Watch the night the beacon went dark."]}],
        "quests": [{"id": "quest:quarry", "objective":
                    "Find the source of the pale light in the old quarry, and what the sealed crates carry."}],
        "knowledge": [{"text": "A patrol went up to the Northern Watch ten days ago."}],
        "documents": [{"id": "doc:bran", "full_text":
                       "Bran keeps the inn.\nHe abandoned his post at the Northern Watch the night the beacon went dark."}],
        # A search index's "secrets" entry is a list of card ids, no secret.
        "indexes": {"lexical": {"secrets": ["card:fact:roles:004"], "name": ["card:fact:roles:004"]}},
        "retrieval_cards": [{"id": "card:fact:roles:004", "title": "fact:roles archetypes:004"}],
    }
    public = public_canon(canon)
    assert public["quests"] == canon["quests"] and public["knowledge"] == canon["knowledge"]
    assert public["documents"][0]["full_text"] == "Bran keeps the inn."  # a line break ends a sentence
    assert public["retrieval_cards"] == canon["retrieval_cards"]


def test_what_a_model_reads_of_the_world_has_no_secret_field_or_sentence() -> None:
    """The twelfth review: scene lore sent a place's whole entity, its hidden truth with it."""
    from app.apps.rpg.rules.secrets import for_the_model

    truth = "Platform Zero receives a driverless wartime train on irregular nights."
    place = {"id": "p:station", "name": "Black Rain Station", "hidden_truth": truth,
             "description": f"An interchange of dark water. {truth}"}
    assert for_the_model({"location": place}, [truth]) == {"location": {
        "id": "p:station", "name": "Black Rain Station", "description": "An interchange of dark water."}}


# -- a line of a quest not come to yet: ordinary talk, kept back ---------------------------------------------------------

BOOK = QuestLine("Key 7 in. No name on it. The book has him on the barge until morning. It stops. He was Juno's son.")


@pytest.mark.parametrize("text", [
    "She keeps the key on a nail by the door.", "He gave no name and paid in coin.", "The tram stops at the seawall.",
    "Juno has worked that crane for nine years.", "Her son writes when he remembers to.", "A book lay open on the barge."])
def test_a_word_of_a_quests_short_sentence_is_no_telling(text: str) -> None:
    """The trial of layers written in play: every draft for another quest of that world with "key", "name", "stops" or
    "boy" in it was refused as telling a secret, sixteen in all, and none did."""
    assert not names_a_secret(text, [BOOK]) and sayable(text, [BOOK]) == text


@pytest.mark.parametrize("text", [
    "The log says it plainly: key 7 in.", "The boy they buried was Juno's son.", "He'd have been Juno\u2019s son, then.",
    "The book puts him on the barge until morning.", "There was a key 7, a book with no name, and then it stops, on the barge."])
def test_a_quests_line_told_again_is_told(text: str) -> None:
    assert names_a_secret(text, [BOOK]) and sayable(text, [BOOK]) == ""


def test_a_persons_short_secret_is_held_to_every_word_of_it() -> None:
    """Only a quest's lines are matched so: a secret of the world's keeps the stricter test, whatever is beside it."""
    secret = "The word is Heronglass."
    assert names_a_secret("Keep the word: Heronglass.", [secret]) and names_a_secret("Heronglass? A pretty word.", [secret])
    assert names_a_secret("Heronglass? A pretty word.", [QuestLine(secret), secret])
    assert not names_a_secret("Heronglass? A pretty word.", [QuestLine(secret)])


def test_a_line_and_a_secret_of_the_same_words_are_never_taken_for_each_other() -> None:
    """The index is kept between lines, and a quest's line equals the plain string it is: whichever was asked first,
    each is held to its own rule."""
    words = "The word is Marrowglass."
    text = "Marrowglass? A pretty word."
    assert not names_a_secret(text, [QuestLine(words)]) and names_a_secret(text, [words])
    assert not names_a_secret(text, [QuestLine(words)]) and names_a_secret(text, [words])

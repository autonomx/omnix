"""A generated topic's prose names what it references (generation_prose_references)."""
from __future__ import annotations

from app.apps.rpg.genesis.worlds.generation_prose_references import name_references, render_prose_references

_NAMES = {"ent:places:003": "Ghost Echoes Server Farm", "ent:places:013": "Arcology Prime", "ent:actors:001": "Kael Rourke"}


def test_a_known_id_reads_as_its_name() -> None:
    text = "Operating from Ghost Echoes Server Farm (ent:places:003), he answers to ent:actors:001."
    assert name_references(text, _NAMES) == "Operating from Ghost Echoes Server Farm, he answers to Kael Rourke."


def test_an_id_in_brackets_after_other_words_keeps_its_brackets() -> None:
    assert name_references("a server farm (ent:places:003)", _NAMES) == "a server farm (Ghost Echoes Server Farm)"


def test_a_longer_id_is_never_cut_by_a_shorter_one_and_unknown_ids_stay() -> None:
    text = "From ent:places:013 to ent:places:099."
    assert name_references(text, {**_NAMES, "ent:places:01": "Wrong"}) == "From Arcology Prime to ent:places:099."


def test_only_prose_is_rendered_never_a_structured_reference() -> None:
    draft = {
        "entities": [{
            "id": "ent:actors:001", "name": "Kael Rourke", "location_id": "ent:places:003",
            "short_summary": "Works out of ent:places:003.",
            "dossier": {"subtitle": "", "quote": {"text": "ent:places:003 never sleeps.", "attribution": ""},
                        "quick_facts": [{"label": "Base", "value": "ent:places:003"}],
                        "sections": {"overview": {"paragraphs": ["He left ent:places:013."]}},
                        "related_entity_ids": ["ent:places:003"]},
        }],
        "relationships": [{"source_id": "ent:actors:001", "target_id": "ent:places:003", "relationship_type": "works_at",
                           "description": "ent:actors:001 rents a rack at ent:places:003."}],
        "story_threads": [{"title": "Trouble at ent:places:003", "summary": "", "status": "open",
                           "actor_ids": ["ent:actors:001"]}],
    }

    rendered = render_prose_references(draft, _NAMES)
    entity = rendered["entities"][0]

    assert entity["location_id"] == "ent:places:003"
    assert entity["dossier"]["related_entity_ids"] == ["ent:places:003"]
    assert entity["short_summary"] == "Works out of Ghost Echoes Server Farm."
    assert entity["dossier"]["quote"]["text"] == "Ghost Echoes Server Farm never sleeps."
    assert entity["dossier"]["quick_facts"][0]["value"] == "Ghost Echoes Server Farm"
    assert entity["dossier"]["sections"]["overview"]["paragraphs"] == ["He left Arcology Prime."]
    assert rendered["relationships"][0]["target_id"] == "ent:places:003"
    assert rendered["relationships"][0]["description"] == "Kael Rourke rents a rack at Ghost Echoes Server Farm."
    assert rendered["story_threads"][0] == {**draft["story_threads"][0], "title": "Trouble at Ghost Echoes Server Farm"}
    assert draft["entities"][0]["short_summary"] == "Works out of ent:places:003."  # the draft itself is untouched

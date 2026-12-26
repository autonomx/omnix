"""What the narrator, the game master and the people of the world are told of a building that isn't whole
(building-and-places.md, sections 3.1 and 13)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.places_book import CONDITIONS
from app.apps.rpg.rules.places import claims, condition as C, known, talk, telling
from app.apps.rpg.session.scene_telling import moment

from .places_world import BARN, BRINDLE, HALL, INN, LOFT, SMITHY, at_minute, document, hurt, made, sim
from app.apps.rpg.foundation.state.place_condition import condition_of


def _there(doc: dict, place: str) -> dict:
    return made(doc, c.LocationChanged(location_id=place))


def _knows(doc: dict, place: str, condition: str) -> dict:
    return made(doc, c.PlaceConditionKnown(places={place: {"condition": condition, "minute": 5000}}, seen_sound=(), left={}))


def test_a_ruin_is_told_before_its_description_and_has_no_indoors() -> None:
    doc = _there(document(), SMITHY)
    assert moment(sim(doc))["indoors"] is True and telling.telling(sim(doc)) == {}
    shut = hurt(doc, SMITHY, "shut")
    assert C.described(sim(shut), SMITHY, "A low forge") == "A low forge. Burnt out and boarded up."
    assert moment(sim(shut))["indoors"] is True
    ruin = at_minute(hurt(doc, SMITHY, "ruined"), 12 * 1440)
    said = C.described(sim(ruin), SMITHY, "A low forge.")
    assert said.startswith("A burnt shell") and said.endswith("Before that: A low forge.")
    assert moment(sim(ruin))["indoors"] is False
    held = telling.telling(sim(ruin))["condition"]
    assert held["is"] == "ruined" and held["since"] == "for 9 days" and held["why"] == "a fire"


def test_who_set_it_is_not_told() -> None:
    doc = _there(hurt(document(), SMITHY, "ruined", cause="arson", by=BRINDLE), SMITHY)
    assert telling.telling(sim(doc))["condition"]["why"] == "a fire" and BRINDLE not in str(telling.telling(sim(doc)))


def test_the_evidence_of_the_scene_carries_the_line() -> None:
    from app.apps.rpg.narration.narrative_engine.shadow import runtime_evidence

    doc = _there(hurt(document(), SMITHY, "ruined"), SMITHY)
    at = {"location_id": SMITHY, "location_name": "Gearwing's Smithy", "summary": "A low forge."}
    scene = next(row for row in runtime_evidence({"session": doc, "scene": at})
                 if row.evidence_id == "runtime:scene:current")
    assert "A burnt shell" in scene.content and "Before that:" in scene.content


def test_the_game_master_reads_how_a_place_stands_and_the_hero_what_they_know() -> None:
    doc = hurt(document(), SMITHY, "ruined")
    row = sim(doc)["world_model"]["locations"][SMITHY]
    assert telling.place_read(sim(doc), SMITHY, row)["description"].startswith("A burnt shell")
    assert known.described(sim(doc), SMITHY, "A forge.") == "A forge."
    assert known.described(sim(_knows(doc, SMITHY, "ruined")), SMITHY, "A forge.").startswith("A burnt shell")
    assert known.described(sim(_knows(doc, SMITHY, "damaged")), SMITHY, "A forge.").startswith("A forge. The roof is")


def test_only_places_with_something_to_say_are_checked() -> None:
    assert claims.facts(sim(document())) == {}
    found = claims.facts(sim(_knows(hurt(document(), SMITHY, "ruined"), SMITHY, "ruined")))
    assert set(found) == {"Gearwing's Smithy", "Loft"}
    assert "ruined" in found["Gearwing's Smithy"]["may"] and found["Loft"]["may"] == found["Gearwing's Smithy"]["may"]


@pytest.mark.parametrize("condition, known_as, text, wrong", [
    ("ruined", "ruined", "Gearwing's Smithy stands whole, its chimney smoking.", "whole again"),
    ("ruined", "ruined", "Gearwing's Smithy is open for business.", "open"),
    ("ruined", "ruined", "Gearwing's Smithy is a burnt shell.", ""),
    ("ruined", "ruined", "You pick through the ruins of Gearwing's Smithy.", ""),
    ("ruined", "", "Gearwing's Smithy has burned down.", "in ruins"),  # so, but the hero has not heard of it
    ("ruined", "", "You pass the ruins of the Gearwing's Smithy.", "in ruins"),
    ("damaged", "damaged", "Gearwing's Smithy is in ruins.", "in ruins"),
    ("damaged", "damaged", "Gearwing's Smithy is still open.", ""),
    ("shut", "shut", "Gearwing's Smithy is boarded up.", ""),
    ("shut", "shut", "Gearwing's Smithy is open again.", "open"),
    ("ruined", "ruined", "Once Gearwing's Smithy was open to all.", ""),
    ("ruined", "ruined", "Is Gearwing's Smithy open?", ""),
    ("ruined", "ruined", '"Gearwing\'s Smithy is open," she says.', ""),
    ("ruined", "ruined", "The Drowsy Mason is open.", ""),  # nothing is known against it: not checked
])
def test_the_narrators_claims_are_held_to_what_the_hero_knows(condition, known_as, text, wrong) -> None:
    doc = hurt(document(), SMITHY, condition)
    if known_as:
        doc = _knows(doc, SMITHY, known_as)
    found = claims.claimed(text, claims.facts(sim(doc)))
    assert found == ([f"Gearwing's Smithy: {wrong}"] if wrong else [])


def test_what_the_turn_tells_bears_a_claim_out() -> None:
    facts = claims.facts(sim(hurt(document(), SMITHY, "ruined")))
    text = "Gearwing's Smithy has burned down."
    assert claims.claimed(text, facts) and not claims.claimed(text, facts, ["Gearwing's Smithy burned in the night."])


def test_people_have_their_own_building_on_their_mind() -> None:
    doc = at_minute(hurt(hurt(document(), BARN, "ruined"), SMITHY, "shut"), 12 * 1440)
    place, said = talk.on_mind(sim(doc), BRINDLE)
    assert place == SMITHY
    assert said == ("their home, Gearwing's Smithy, was left unusable in a fire 9 days ago, "
                    "and nobody has begun to mend it")
    assert talk.on_mind(sim(document()), BRINDLE) == ("", "")
    assert talk.on_mind(sim(hurt(document(), HALL, "ruined")), BRINDLE) == ("", "")
    assert INN not in sim(doc)["place_works"][CONDITIONS] and condition_of(sim(doc), LOFT) == "shut"


def test_the_screen_says_how_the_place_the_hero_is_in_stands() -> None:
    from app.apps.rpg.edge.api.payloads.places_view import place_state

    simulation = sim(hurt(_there(document(), SMITHY), SMITHY, "shut"))
    said = place_state(simulation)
    assert said["condition"] == "shut" and said["label"] == "Out of use" and said["line"] and said["since"]
    assert "by" not in said
    assert place_state(sim(_there(document(), SMITHY))) == {}

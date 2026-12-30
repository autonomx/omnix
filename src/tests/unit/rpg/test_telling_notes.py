"""What a release says of a world's own words and prices (after-hollowmere-plan.md, section 7)."""
from __future__ import annotations

import pytest

from app.apps.rpg.genesis.worlds.telling_notes import night_notes, speakers_in, speech_notes
from app.apps.rpg.rules.economy import property as holdings
from tests.unit.rpg.test_world_economy_property import _at, _market, _with_an_inn

HESK = {"id": "npc:hesk", "name": "Brother Hesk", "speech_style": "He is entirely wordless. He answers with brief slate "
        "phrases in a plain hand and a code of bell tolls."}
WREN = {"id": "npc:wren", "name": "Wren Tallow", "speech_style": "Quick, and never speaks of the flood."}
ENDING = ("Brother Hesk thanks you without looking up. He says the flask will be poured at dusk into the boy's leg, and he "
          "asks you to keep the alms book shut.")


def _notes(told: str, **row: object) -> list[str]:
    layers = {"layers": [{"endings": [{"label": "Give it back", "told": told}]}]}
    return speech_notes({"characters": [HESK, WREN], "quests": [{"id": "quest:flask", "name": "The flask", **layers, **row}]})


def test_one_who_does_not_speak_is_not_made_to_say_something() -> None:
    assert _notes(ENDING) == ["play_section_wordless_speaks:quests:quest:flask:npc:hesk"]
    assert _notes("", steps=[{"any_of": [{"all_of": [], "told": "Hesk whispers the name."}]}]) == _notes(ENDING)


@pytest.mark.parametrize("told", [
    "Brother Hesk thanks you without looking up, and writes on his slate that the flask will be poured at dusk.",
    "Hesk says it on his slate: at dusk.",
    "Hesk says nothing, and shuts the book.",
    "Hesk shuts the book. Wren says the flask will be poured at dusk.",
    "Wren takes the flask to Hesk. She says it will be poured at dusk.",
    "You read the line aloud: \u201cHesk says no more.\u201d",
])
def test_what_he_writes_or_another_says_is_no_slip(told: str) -> None:
    assert _notes(told) == []


def test_never_speaking_of_one_thing_is_not_having_no_voice() -> None:
    assert speakers_in("Wren says the bridge is out.", {"Wren": {"npc:wren"}}) == {"npc:wren"}
    assert _notes("Wren says the bridge is out.") == []


def test_a_bed_dearer_than_a_days_wage_is_told_before_publication() -> None:
    simulation = _with_an_inn(_at())["simulation_state"]
    wage = holdings.day_wage(simulation, _market({"simulation_state": simulation}))
    world = simulation["world_model"]

    def notes(night: int) -> list[str]:
        world["offers"] = {**world.get("offers", {}), "npc:innkeeper": [
            {"offer_id": "bed:attic", "label": "A bed", "service_kind": "lodging", "price": {"copper": night}}]}
        return [note for note in night_notes(simulation) if note.endswith("npc:innkeeper")]

    assert notes(3 * wage) == ["play_section_night_above_a_days_wage:economy:npc:innkeeper"]
    assert notes(max(1, wage // 3)) == []
    assert night_notes({"world_model": world}) == []  # a world with no economy has no wage to hold it to

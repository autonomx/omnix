"""The cards of a guise (stealth-and-intrigue.md, section 18): what the pack holds, the guise worn, and the answer to a
guard who asks to see a face."""
from __future__ import annotations

from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.session.turn.stealth_cards import asked_cards, stealth_cards
from app.apps.rpg.session.turn.suggestions import suggestions

from .test_crime_reach import ALDRIC, TOMAS, _at, _sim
from .test_intrigue_guise import COAT, HOOD, KIT, put_on, simulation
from .test_intrigue_law import _hooded


def test_what_the_pack_holds_is_offered_and_plays_as_the_scenes_choice() -> None:
    assert stealth_cards(simulation()) == []
    cards = stealth_cards(simulation(HOOD, COAT, KIT))
    assert cards[0].label == "Cover your face with the Hooded cloak"
    assert cards[0].command == "I cover my face with the Hooded cloak."
    assert cards[0].action == {"family": "stealth", "target_id": "guise:covered:hood"} and cards[0].group == "more"
    _done, worn = put_on(simulation(HOOD), "guise:covered")
    assert [card.label for card in stealth_cards(worn)] == ["Take off the guise"]


def test_a_guard_who_asked_to_see_a_face_is_answered_first() -> None:
    fooled, wary = (_hooded(_at(present=(ALDRIC, TOMAS)), seen=seen) for seen in (B.FOOLED, B.WARY))
    assert asked_cards(_sim(fooled)) == []
    first = suggestions(wary)[0]
    assert (first.label, first.action, first.group) == (
        "Show your face", {"family": "stealth", "target_id": "guise:off"}, "")
    assert "Take off the guise" not in [card.label for card in suggestions(wary)]
    assert "Take off the guise" in [card.label for card in suggestions(fooled)]

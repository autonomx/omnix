"""What the hero can do for a wish they know of, and how its person tells how it goes on
(docs/rpg/design/life-stories-next.md, section 3): naming somebody who has the other half of it, asking them for its
person, and the next talk with one whose wish is known."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules.aspirations import further, nature, view
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.dialogue import disposition
from app.apps.rpg.rules.undertakings import beside, bent, confiding_wish, wishing
from tests.unit.rpg.test_aspirations_further import FOUND, SHORT, WISH, _days, _two_towns
from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, ORIK, _character
from tests.unit.rpg.test_occupation import SQUARE
from tests.unit.rpg.test_undertakings_law import _apply, _sim

KNOWS = c.AspirationLearned(npc_id=BRINDLE, aspiration_id=WISH, how="told", day=1)


@pytest.fixture(autouse=True)
def trusts(monkeypatch) -> dict[str, int]:
    """Nobody warm enough to teach a stranger, everybody plain enough to tell, and how far each trusts the hero."""
    trust: dict[str, int] = {}
    monkeypatch.setattr(bent, "character_of", _character(warmth=2, candour=4))
    monkeypatch.setattr(disposition, "trust_of", lambda _, npc: trust.get(npc, 0))
    return trust


def _known(*more, together: bool = True) -> dict:
    """The hero in Brindle's town, knowing what they want, with Orik met too: here with them, or at home."""
    document = _apply(_two_towns(), [KNOWS, c.EntryMet(entry_id=ORIK, kind="met"), *more])
    simulation = _sim(document)
    simulation["player_state"]["location_id"] = simulation["current_location_id"] = SQUARE
    if together:
        simulation["world_model"]["npcs"][ORIK]["location_id"] = simulation["npc_index"][ORIK]["location_id"] = SQUARE
    return document


def _offered(document: dict) -> list[tuple[str, str, str]]:
    return [(row["move"], row["person"], row["target"]) for row in wishing.offers(_sim(document))]


def _move(document: dict, name: str, day: int = 0):
    return beside.move(_sim(document), name, trouble_id=WISH, target=ORIK, turn_key="t")


# -- telling them of somebody ------------------------------------------------------------------------------------------

def test_only_a_wish_the_hero_knows_of_and_somebody_they_have_met_are_offered() -> None:
    away = _known(together=False)
    assert _offered(away) == [("name_one", BRINDLE, ORIK)] and _offered(_known()) == [("carry", ORIK, ORIK)]
    assert beside.by_person(_sim(away))[BRINDLE][0]["label"] == "Tell Brindle Gearwing of Orik Stonewake, who knows masonry"
    unknown = _known(together=False)
    _sim(unknown)["aspirations"]["known"]["told"] = {}
    assert _offered(unknown) == []
    stranger = _known(together=False)
    del _sim(stranger)["hero_knowledge"]["entries"][ORIK]
    assert _offered(stranger) == []


def test_somebody_named_is_asked_at_once_and_answers_by_the_rules_anybody_does() -> None:
    document = _known(together=False)
    made = _move(document, "name_one")
    assert made.lines == ["Brindle Gearwing means to ask Orik Stonewake, and should have an answer in a few days."]
    after = _apply(document, made.changes)
    row = nature.row_of(_sim(after), BRINDLE)
    today = row["asking"]["day"]
    assert row["asking"] == {**row["asking"], "with": ORIK, "hero": "named", "due": today + further.ANSWER_DAYS}
    assert _offered(after) == [] and _move(after, "name_one").refused
    later, seen = _days(after, today + 1, today + 3)
    assert seen[0] == (today + 3, BRINDLE, "refused")  # Orik doesn't know them, and the hero only named him
    assert nature.row_of(_sim(later), BRINDLE)["steps"][0]["hero"] == "named"


def test_with_a_trouble_first_the_name_is_kept_and_they_are_asked_when_it_is_over() -> None:
    document = _known(c.TroubleBegan(trouble=SHORT), together=False)
    made = _move(document, "name_one")
    assert made.lines == ["Brindle Gearwing will ask Orik Stonewake once something else is settled."]
    after = _apply(document, made.changes)
    assert nature.row_of(_sim(after), BRINDLE)["named"]["with"] == ORIK and not nature.row_of(_sim(after), BRINDLE).get("asking")
    over = _apply(after, [c.TroubleSettled(trouble_id=SHORT["id"], how="paid", day=2, cause={})])
    assert _days(over, 3, 3)[1] == [(3, BRINDLE, "asked")]


# -- asking for them ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("trust", "yes"), [(29, False), (30, True)])
def test_asked_for_somebody_they_dont_know_they_say_yes_to_a_hero_they_trust(trusts, trust, yes) -> None:
    trusts[ORIK] = trust
    document = _known()
    made = _move(document, "carry")
    after = _apply(document, made.changes)
    step = nature.row_of(_sim(after), BRINDLE)["steps"][0]
    assert (step["how"], step["with"], step["hero"]) == ("agreed" if yes else "refused", ORIK, "carried")
    assert bool(L.lessons(_sim(after))) is yes
    if yes:
        assert made.lines == ["Orik Stonewake says yes. Orik Stonewake will teach Brindle Gearwing."]
        assert [row["hero"] for row in L.lessons(_sim(after)).values()] == ["carried"]
    else:
        assert "they don't know Brindle Gearwing, and your word isn't enough" in made.lines[0]
        assert _offered(after) == []  # asked and refused: not again for half a year


def test_one_the_hero_asked_says_they_would_but_nothing_begins_while_a_trouble_comes_first(trusts) -> None:
    trusts[ORIK] = 40
    document = _known(c.TroubleBegan(trouble=SHORT))
    made = _move(document, "carry")
    assert made.lines == ["Orik Stonewake would. Brindle Gearwing has something else to settle before it can begin."]
    after = _apply(document, made.changes)
    assert not L.lessons(_sim(after)) and nature.row_of(_sim(after), BRINDLE)["asking"]["hero"] == "carried"


def test_a_pupil_is_found_for_somebody_who_wants_to_pass_it_on_and_both_wishes_take_the_step(trusts) -> None:
    teach = c.AspirationMoved(npc_id=ORIK, id=f"aspiration:{ORIK}:1", wants="pass_it_on", of={"trade": "masonry"},
                              because={"nature": True}, day=1)
    document = _known(teach, c.AspirationLearned(npc_id=ORIK, aspiration_id=f"aspiration:{ORIK}:1", how="told", day=1))
    rows = [row for row in wishing.offers(_sim(document)) if row["who"] == ORIK]
    assert [(row["move"], row["person"], row["target"]) for row in rows] == [("carry", BRINDLE, BRINDLE)]
    assert set(rows[0]["wishes"]) == {WISH, f"aspiration:{ORIK}:1"}
    made = beside.move(_sim(document), "carry", trouble_id=f"aspiration:{ORIK}:1", target=BRINDLE, turn_key="t")
    after = _apply(document, made.changes)
    assert [nature.row_of(_sim(after), npc)["steps"][-1]["how"] for npc in (ORIK, BRINDLE)] == ["agreed", "agreed"]


def test_nothing_is_offered_while_a_plan_of_theirs_is_at_it(monkeypatch) -> None:
    document = _known(together=False)
    _sim(document)["undertakings"].setdefault("live", {})["undertaking:1:0"] = {"why": {"aspiration": WISH}}
    assert _offered(document) == []


# -- how it goes on ----------------------------------------------------------------------------------------------------

def _goes_on(document: dict, day: int = 60) -> tuple[dict, str]:
    changes, words = confiding_wish.goes_on(_sim(document), BRINDLE, day)
    return _apply(document, changes) if changes else document, words


def test_somebody_tells_what_happened_since_in_one_breath_and_once(monkeypatch) -> None:
    monkeypatch.setattr(bent, "character_of", _character(warmth=4, candour=4))
    document, _ = _days(_known(together=False), 1, FOUND + 4)
    after, words = _goes_on(document)
    assert words.endswith("they found nobody to teach them, then Orik Stonewake agreed to teach them")
    assert view.told_row(_sim(after), BRINDLE)["step"] == 2 and _goes_on(after)[1] == ""


def test_what_the_hero_had_a_hand_in_and_a_trouble_they_never_heard_of_go_unsaid(trusts) -> None:
    trusts[ORIK] = 40
    document = _known()
    assert _goes_on(_apply(document, _move(document, "carry").changes))[1] == ""
    held, seen = _days(_known(c.TroubleBegan(trouble=SHORT), together=False), 1, FOUND)
    row = nature.row_of(_sim(held), BRINDLE)
    held = _apply(held, further.stepped(_sim(held), BRINDLE, row, FOUND, "held_up", {"trouble": SHORT["id"]}))
    words = _goes_on(held)[1]
    assert "nobody to teach them" in words and "settled" not in words


def test_somebody_whose_wish_changed_twice_since_says_what_they_want_now() -> None:
    second, third = f"aspiration:{BRINDLE}:2", f"aspiration:{BRINDLE}:3"
    document = _apply(_known(together=False), [
        c.AspirationMoved(npc_id=BRINDLE, id=second, wants="better_work", of={}, because={"after": WISH}, day=40),
        c.AspirationMoved(npc_id=BRINDLE, id=third, wants="own_place", of={}, because={"after": second}, day=50)])
    after, words = _goes_on(document)
    assert words.startswith("what they want now is ") and view.told_row(_sim(after), BRINDLE)["aspiration"] == third


def test_somebody_who_wants_something_else_now_says_so() -> None:
    other = f"aspiration:{BRINDLE}:2"
    document = _apply(_known(together=False), [
        c.AspirationMoved(npc_id=BRINDLE, id=other, wants="better_work", of={}, because={"after": WISH}, day=40)])
    after, words = _goes_on(document)
    assert words.startswith("what they want now is ") and view.told_row(_sim(after), BRINDLE)["aspiration"] == other

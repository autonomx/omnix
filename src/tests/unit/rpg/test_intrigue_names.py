"""False names (stealth-and-intrigue.md, sections 3, 6 and 18; build step 1): what counts as one, who hears it, who
believes it, whom each takes the hero for after it, and what their writer and the player's screen are told."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import GuiseLooked, GuiseMade, TakenFor
from app.apps.rpg.rules.crime.record import applied
from app.apps.rpg.rules.dialogue.names import hears_hero_name, hero_as_known, tells_who_they_are
from app.apps.rpg.rules.intrigue import names as N, state as S
from app.apps.rpg.rules.intrigue.looks import believers, look
from app.apps.rpg.rules.intrigue.reading import went
from app.apps.rpg.rules.intrigue.seen_as import disguised, seen_as
from app.apps.rpg.rules.intrigue.talk import approach
from app.apps.rpg.rules.intrigue.view import guise_card, told_name

PELL, COLETTE, BRAM = "npc:pell", "npc:colette", "npc:bram"
HERO = {"name": "Aria Vell", "pronouns": "she/her", "backstory": "Raised on the docks."}


def simulation(*, knowing: list[str] | None = None, companions: list[str] | None = None, intrigue: Any = None
               ) -> dict[str, Any]:
    people = {PELL: "Pell Sato", COLETTE: "Colette Moreau", BRAM: "Bram Oake"}
    return {
        "location_id": "loc:platform",
        "player_state": {"name": "Aria Vell", "location_id": "loc:platform",
                         "party_state": {"companions": [{"npc_id": one} for one in companions or []]}},
        "present_npc_state": {"present_npc_ids": list(people)},
        "dialogue": {"knows_hero_name": list(knowing or [])},
        "world_model": {
            "locations": {"loc:platform": {"location_id": "loc:platform", "name": "Platform", "region_id": "region:line"}},
            "npcs": {npc: {"name": name, "role": "keeper", "location_id": "loc:platform"} for npc, name in people.items()}},
        **({"intrigue": intrigue} if intrigue else {}),
    }


def told(sim: dict[str, Any], said: str, name: str = "", to: str = PELL):
    return approach(sim, to, said, name, HERO["name"])


def test_my_name_is_somebody_elses_does_not_give_the_heros_own() -> None:
    assert not tells_who_they_are("My name is Tam.", "Aria Vell")
    assert not hears_hero_name(simulation(), PELL, "Aria Vell", "My name is Tam.", "Well met, Tam.")
    assert tells_who_they_are("My name is Aria.", "Aria Vell")


def test_a_stranger_takes_the_hero_for_the_name_given_and_their_writer_is_told_no_other() -> None:
    after = told(simulation(), "My name is Tam.", "Tam")
    assert not after.refused and any(isinstance(change, TakenFor) and change.npc_id == PELL for change in after.changes)
    seen = seen_as(after.simulation, PELL)
    assert (seen.kind, seen.name) == ("guise", "Tam") and disguised(after.simulation)
    known = hero_as_known(after.simulation, PELL, HERO, "Hello again.")
    assert known["name"] == "Tam" and "backstory" not in known and "Aria" not in str(known)


def test_everyone_present_hears_the_name_and_who_knows_the_hero_is_not_fooled() -> None:
    after = told(simulation(knowing=[COLETTE]), "Call me Tam.", "Tam")
    assert seen_as(after.simulation, BRAM).name == "Tam"
    assert seen_as(after.simulation, COLETTE).kind == "self"
    known = [change for change in after.changes if isinstance(change, GuiseLooked) and change.npc_id == COLETTE]
    assert known and known[0].seen == B.KNOWS and not known[0].told  # nobody asked them: they say nothing


def test_the_one_spoken_to_who_knows_says_so() -> None:
    after = told(simulation(knowing=[PELL]), "Call me Tam.", "Tam")
    assert any("Pell Sato knows the hero" in line for line in after.lines)
    assert told_name(after.simulation, PELL) == "" and told_name(after.simulation, COLETTE) == "Tam"


def test_a_companion_hears_it_and_is_never_asked_to_believe_it() -> None:
    after = told(simulation(companions=[BRAM]), "Call me Tam.", "Tam")
    assert all(getattr(change, "npc_id", "") != BRAM for change in after.changes)
    assert seen_as(after.simulation, BRAM).kind == "self"


@pytest.mark.parametrize("said, name", [
    ("Hello there.", "Tam"),  # not in the player's words
    ("I'm Aria.", "Aria"),  # her own
    ("I'm Bram Oake.", "Bram Oake"),  # a person of this place whom they know
    ("I am " + "x" * 41, "x" * 41),
])
def test_what_is_no_false_name(said: str, name: str) -> None:
    after = told(simulation(), said, name)
    assert not after.changes and not after.refused


def test_a_place_hears_three_names_and_no_more() -> None:
    sim: Any = simulation()
    for name in ("Tam", "Wren", "Osk"):
        sim = applied(sim, [TakenFor(npc_id={"Tam": PELL, "Wren": COLETTE, "Osk": BRAM}[name], look="face", name=name,
                                     day=1, settlement=S.here(sim))])
    assert told(sim, "I'm called Lark.", "Lark").refused == N.ENOUGH_FACE
    assert not told(sim, "I'm called tam.", "tam").refused  # one of the three, whatever its letters


def test_two_names_for_one_face_make_them_wary() -> None:
    sim = told(simulation(), "Call me Tam.", "Tam").simulation
    again = told(dict(sim), "Call me Wren.", "Wren")
    assert any("doesn't believe" in line for line in again.lines)
    assert not seen_as(again.simulation, PELL).fooled


def test_owning_up_ends_it_for_everybody_who_hears() -> None:
    sim = told(simulation(), "Call me Tam.", "Tam").simulation
    after = told(dict(sim), "My name is Aria Vell.")
    assert not seen_as(after.simulation, PELL).fooled and not seen_as(after.simulation, BRAM).fooled
    assert not S.taken(after.simulation, PELL)
    assert PELL in hears_hero_name(after.simulation, PELL, "Aria Vell", "My name is Aria Vell.", "Oh.").npc_ids


def test_a_covered_hero_who_introduces_themself_without_a_name_is_asked_for_one() -> None:
    hood = GuiseMade(look="covered:hood", kind="covered", words="a hooded stranger", items=["hood"], hold="success", day=1)
    sim = applied(simulation(), [hood])
    assert told(sim, "I introduce myself.").refused == N.WHICH
    named = told(sim, "Call me Tam.", "Tam")
    assert S.names_of(named.simulation, "covered:hood") == ["Tam"]
    assert guise_card(named.simulation)["look"] == "a hooded stranger" and guise_card(named.simulation)["name"] == "Tam"


def test_the_same_question_gets_the_same_answer_all_day() -> None:
    sim = simulation()
    assert look(sim, PELL, name="Tam") == look(sim, PELL, name="Tam")


def test_a_full_list_puts_out_the_oldest_who_think_nothing_of_it() -> None:
    rows = {f"npc:{n:03}": {"look": "face", "name": "Tam", "day": n, "settlement": "region:line", "trust": 5 if n == 0 else 0}
            for n in range(B.TAKEN_MOST)}
    sim = simulation(intrigue={"taken": rows, "face": {"region:line": ["Tam"]}})
    sim["world_model"]["npcs"] |= {npc: {"name": npc, "location_id": "loc:far"} for npc in rows}
    changes = believers(sim, [PELL], name="Tam", first=[PELL])
    after = applied(sim, changes)
    kept = S.part_of(after)["taken"]
    assert len(kept) == B.TAKEN_MOST and PELL in kept and "npc:000" in kept and "npc:001" not in kept


@pytest.mark.parametrize("said", ["I introduce myself politely as Tam.", "Let me introduce myself: Tam."])
def test_introducing_oneself_as_another_never_gives_the_hero_s_own_name(said: str) -> None:
    assert hears_hero_name(simulation(), PELL, "Aria Vell", said, "Well met.", "Tam") is None
    assert hears_hero_name(simulation(), PELL, "Aria Vell", "I introduce myself.", "Well met.", "") is not None


def test_who_was_given_another_name_isn_t_told_the_hero_s_by_an_introduction() -> None:
    sim = applied(simulation(), [GuiseLooked(npc_id=PELL, look=B.FACE, name="Tam", seen=B.WARY, day=1)])
    assert "name" not in hero_as_known(sim, PELL, HERO, "I introduce myself.")
    assert hero_as_known(simulation(), PELL, HERO, "I introduce myself.")["name"] == "Aria Vell"
    assert hero_as_known(sim, PELL, HERO, "I am Aria Vell.")["name"] == "Aria Vell"


def test_a_name_no_longer_believed_isn_t_how_the_hero_goes_now() -> None:
    sim = told(simulation(), "Call me Tam.", "Tam").simulation  # everybody believes Tam
    sim = {**sim, "present_npc_state": {"present_npc_ids": [PELL]}}
    sim = told(sim, "Call me Jory.", "Jory").simulation  # Pell alone, wary now
    sim["intrigue"]["looks"][B.FACE][PELL]["names"].pop("Tam")  # the next day
    assert S.looked(sim, PELL, B.FACE)["names"] == {"Jory": B.WARY} and went(sim, PELL) == {}
    sim["dialogue"] = {"knows_hero_name": [PELL]}
    assert "goes_as" not in hero_as_known(sim, PELL, HERO, "Any work?")


@pytest.mark.parametrize("said", ["I introduce myself politely as we walk to the gate.",
                                  "Let me introduce myself, I come as a friend.",
                                  "I introduce myself to the keeper, as Bram Oake told me to."])
def test_an_introduction_with_a_later_as_still_gives_the_hero_s_name(said: str) -> None:
    assert hears_hero_name(simulation(), PELL, "Aria Vell", said, "Well met.") is not None


@pytest.mark.parametrize("said", ["I introduce myself to the keeper as Bram Oake.", "Let me introduce myself to you as Tam."])
def test_an_introduction_as_somebody_doesn_t(said: str) -> None:
    assert hears_hero_name(simulation(), PELL, "Aria Vell", said, "Well met.") is None


def test_owning_up_to_somebody_grown_wary_finds_out_whom_they_had_believed() -> None:
    sim = told(simulation(), "Call me Tam.", "Tam").simulation
    sim["people_memory"] = {PELL: [{"memory_id": "m:1", "kind": "saw", "subject": B.FACE, "event": "gift", "day": 1,
                                    "text": "Tam gave me bread.", "guise": {"look": B.FACE, "name": "Tam"}}]}
    sim = told(sim, "Call me Jory.", "Jory").simulation
    after = told(sim, "My name is Aria Vell.")
    learnt = [change for change in after.changes if isinstance(change, GuiseLooked) and change.npc_id == PELL]
    assert [(change.name, change.seen, change.owned) for change in learnt] == [("Tam", B.KNOWS, True)]
    assert not told(after.simulation, "My name is Aria Vell.").changes  # nobody is told twice


def test_an_introduction_without_a_name_isn_t_heard_by_who_was_given_another() -> None:
    sim = applied(simulation(), [GuiseLooked(npc_id=PELL, look=B.FACE, name="Tam", seen=B.WARY, day=1)])
    heard = hears_hero_name(sim, PELL, "Aria Vell", "I introduce myself.", "Well met.")
    assert heard is None or PELL not in heard.npc_ids
    assert PELL in hears_hero_name(sim, PELL, "Aria Vell", "I am Aria Vell.", "Well met.").npc_ids

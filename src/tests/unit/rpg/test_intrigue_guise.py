"""Guises (stealth-and-intrigue.md, section 4; build step 2): what can be put on, how well it holds, who watched, and
what ends it."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import (
    CombatEnded, DeviceUsed, GuiseDropped, GuiseLooked, GuiseMade, GuiseWorn, ItemRemoved, ItemUnequipped, Jailed,
    RestTaken,
)
from app.apps.rpg.rules.crime.record import applied
from app.apps.rpg.rules.intrigue import guise as G, state as S
from app.apps.rpg.rules.intrigue.moves import act, choices
from app.apps.rpg.rules.intrigue.seen_as import seen_as

PELL, BRAM = "npc:pell", "npc:bram"
HOOD = {"item_id": "hood", "definition_id": "hood", "name": "Hooded cloak", "kind": "cloak", "quantity": 1, "covers": True}
COAT = {"item_id": "coat", "definition_id": "coat", "name": "Porter's coat", "kind": "clothing", "slot": "body",
        "quantity": 1, "passes_for": "porter"}
KIT = {"item_id": "kit", "definition_id": "kit", "name": "Disguise kit", "kind": "tool", "quantity": 1, "disguise_kit": 2}


def simulation(*items: dict[str, Any], people: tuple[str, ...] = (), companions: tuple[str, ...] = (),
               intrigue: Any = None) -> dict[str, Any]:
    names = {PELL: "Pell Sato", BRAM: "Bram Oake"}
    return {
        "location_id": "loc:platform",
        "player_state": {"name": "Aria Vell", "location_id": "loc:platform", "stats": {"charisma": 14},
                         "inventory_state": {"items": [dict(item) for item in items], "equipment": {}},
                         "party_state": {"companions": [{"npc_id": one} for one in companions]}},
        "present_npc_state": {"present_npc_ids": list(people)},
        "world_model": {
            "locations": {"loc:platform": {"location_id": "loc:platform", "name": "Platform", "region_id": "region:line"}},
            "npcs": {npc: {"name": names[npc], "role": "keeper", "location_id": "loc:platform"} for npc in people}},
        **({"intrigue": intrigue} if intrigue else {}),
    }


def put_on(sim: dict[str, Any], starts: str, key: str = "turn:1"):
    done = act(sim, next(row[0] for row in choices(sim) if row[0].startswith(starts)), turn_key=key)
    return done, applied(sim, done.changes)


def held(sim: dict[str, Any], starts: str, band: str):
    """The first turn key whose check comes out as ``band``."""
    for turn in range(400):
        done, after = put_on(sim, starts, f"turn:{turn}")
        if S.guise(after, S.worn(after)).get("hold", "") == band:
            return done, after
    raise AssertionError(f"no roll gave {band!r}")


def test_only_what_is_carried_is_offered_and_nothing_without_it() -> None:
    assert [row[0] for row in choices(simulation())] == ["hide"]  # nothing to put on; one can always try to hide
    ids = [row[0] for row in choices(simulation(HOOD, COAT, KIT))]
    assert ids == ["guise:covered:hood", "guise:dressed:coat", "guise:dressed_and_made_up:coat", "guise:made_up:kit",
                   "hide"]
    assert not any(row.startswith("guise:dressed_and") for row in [one[0] for one in choices(simulation(COAT))])


def test_a_hood_needs_no_check_and_the_same_hood_is_the_same_look() -> None:
    done, after = put_on(simulation(HOOD), "guise:covered")
    assert done.rolls == () and done.minutes == 1 and S.worn(after) == "look:covered:hood"
    off, bare = put_on(after, G.OFF)
    assert not S.worn(bare) and any(isinstance(one, GuiseDropped) for one in off.changes)
    _, again = put_on(bare, "guise:covered")
    assert S.worn(again) == "look:covered:hood" and len(S.part_of(again)["guises"]) == 1


def test_a_hood_that_says_nothing_of_covering_still_covers() -> None:
    """A hood the game master made up was refused with "You carry nothing that would do for that: a hood, a mask, ..."."""
    plain = {"item_id": "gauze", "name": "Ash-Gauze Hood", "type": "armor", "quantity": 1}
    assert [row[0] for row in choices(simulation(plain))] == ["guise:covered:gauze", "hide"]
    lamp = {**plain, "item_id": "lamp", "name": "Hood of a lamp", "type": "tool"}
    assert [row[0] for row in choices(simulation(lamp))] == ["hide"]


def test_a_dress_and_a_made_up_face_are_checks_whose_band_is_the_hold() -> None:
    for band in B.HOLDS:
        done, after = held(simulation(COAT), "guise:dressed", band)
        assert len(done.rolls) == 1 and done.minutes == 5 and G.passes_for(after) == ("porter",)
    done, after = held(simulation(KIT), "guise:made_up", "")
    assert done.lines[-1] == G.CHILD and any(isinstance(one, DeviceUsed) for one in done.changes)


def test_the_last_use_of_a_kit_takes_it_from_the_pack() -> None:
    _, after = put_on(simulation(KIT), "guise:made_up")
    done, last = put_on({**after, "intrigue": {}}, "guise:made_up", "turn:2")
    assert any(isinstance(one, ItemRemoved) for one in done.changes)
    assert not [row for row in choices(last) if row[0].startswith("guise:made_up")]


def test_dress_and_make_up_together_hold_one_band_better() -> None:
    alone = {band for turn in range(60) for band in [S.guise(after, S.worn(after)).get("hold", "")
             for _, after in [put_on(simulation(COAT, KIT), "guise:dressed_and", f"turn:{turn}")]]}
    assert B.COST not in alone and B.STRONG in alone  # a partial result counts as a success


def test_who_watches_knows_and_a_companion_needs_no_row() -> None:
    sim = simulation(HOOD, people=(PELL, BRAM), companions=(BRAM,))
    done, after = put_on(sim, "guise:covered")
    assert [one.npc_id for one in done.changes if isinstance(one, GuiseLooked)] == [PELL]
    assert seen_as(after, PELL).kind == seen_as(after, BRAM).kind == "self"
    assert any("Pell Sato sees you do it" in line for line in done.lines)


def test_nobody_watches_a_hero_hidden_from_them() -> None:
    sim = simulation(HOOD, people=(PELL,), intrigue={"hidden": {"place_id": "loc:platform", "band": "success"}})
    done, after = put_on(sim, "guise:covered")
    assert not [one for one in done.changes if isinstance(one, GuiseLooked)] and seen_as(after, PELL).kind == "covered"


def test_a_guise_ends_with_its_item_a_night_and_the_cells() -> None:
    _, hooded = put_on(simulation(HOOD), "guise:covered")
    bare = applied(hooded, [ItemUnequipped(slot="cloak")])
    assert isinstance(G.ends(bare, [])[0][-1], GuiseDropped)
    assert G.ends(hooded, [RestTaken(location_id="loc:platform")])[0] == []  # a hood is put on again in the morning
    _, made_up = held(simulation(KIT), "guise:made_up", B.SUCCESS)
    assert G.ends(made_up, [RestTaken(location_id="loc:platform")])[0][0].reason == "slept"
    jailed = Jailed(law_id="law", place_id="loc:platform", until=10)
    assert G.ends(hooded, [jailed])[0][0].reason == "custody"


def test_a_fight_costs_a_dress_a_band_and_below_cost_it_is_gone() -> None:
    _, sim = held(simulation(COAT), "guise:dressed", B.SUCCESS)
    worse = G.ends(sim, [CombatEnded()])[0]
    assert isinstance(worse[0], GuiseWorn) and worse[0].hold == B.COST
    assert isinstance(G.ends(applied(sim, worse), [CombatEnded()])[0][0], GuiseDropped)
    _, hooded = put_on(simulation(HOOD), "guise:covered")
    assert G.ends(hooded, [CombatEnded()]) == ([], [])


def test_the_oldest_look_goes_when_nothing_speaks_of_it() -> None:
    rows = {f"look:covered:h{n}": {"kind": B.COVERED, "look": "x", "hold": B.SUCCESS, "made": n} for n in range(1, 6)}
    sim = simulation(HOOD, intrigue={"guises": rows, "taken": {PELL: {"look": "look:covered:h1", "name": "Tam"}}})
    done, after = put_on(sim, "guise:covered")
    made = next(one for one in done.changes if isinstance(one, GuiseMade))
    assert made.forget == []  # the oldest is somebody's belief, and the last five are kept beside it
    assert len(S.part_of(after)["guises"]) == 6


def test_a_line_that_cant_be_done_now_is_told_why_and_not_read_as_another() -> None:
    """The Vesper-9 playthrough: with hiding the only choice, "I pull my hood up" was read as hiding, and "I take the
    hood off" and "I come out of hiding" as nothing the rules know, which the narrator told as done."""
    from app.apps.rpg.rules.intrigue.moves import to_read

    bare = simulation(people=(PELL,))
    assert [row[0] for row in to_read(bare)] == ["hide", G.NONE, G.OFF, "hide:out"]
    for choice, why in ((G.NONE, "You carry nothing that would do for that"), (G.OFF, "You wear nothing that hides"),
                        ("hide:out", "You are not hiding.")):
        done = act(bare, choice)
        assert done.refused and not done.changes and done.lines[0].startswith(why)
    _, hooded = put_on(simulation(HOOD), "guise:covered")
    assert [row[0] for row in to_read(hooded)].count(G.OFF) == 1


def test_a_hero_who_asks_is_told_whom_they_go_as(monkeypatch) -> None:
    """The Vesper-9 playthrough: "who am I to the people here?" told the standings and nothing of the guise."""
    from app.apps.rpg.rules.player.requests import status

    assert not any(line.startswith("You go as") for line in status(simulation(HOOD), ("standing",)).lines)
    _, after = put_on(simulation(HOOD), "guise:covered")
    assert status(after, ("standing",)).lines[0] == "You go as a stranger with their face covered, in the Hooded cloak."
    seen = {"look": "a stranger", "name": "", "seen_through": ["Ann", "Bo", "Cy", "Di", "Ed", "Fay"]}
    monkeypatch.setattr("app.apps.rpg.rules.intrigue.view.guise_card", lambda _simulation: seen)
    assert status(after, ("standing",)).lines[1] == "Ann, Bo, Cy, Di and 2 others have seen through it."

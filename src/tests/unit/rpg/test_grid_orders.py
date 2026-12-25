"""What the hero's grid offers for the party and their powers (docs/rpg/design/fight-tactics.md, 15), and the places the
words of an order may name (section 8)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.rules.combat import aims, distance
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.intent.reading import SceneView
from app.apps.rpg.session.turn import companion_orders, fighting
from app.apps.rpg.session.turn.intent_rows import _slots
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.world.map_grid_contracts import GridPortal, GridPortalEndpoint, GridZone
from tests.support.rpg_grid import GridFight
from tests.unit.rpg.test_companion_powers import _heal
from tests.unit.rpg.test_companions_on_the_grid import FRONT, ROOM, T1, _fight
from tests.unit.rpg.test_foe_powers import BRAM, MIRA

WALLED = [*[("." * 11 + "#" + "." * 12) for _ in range(4)], *["." * 24 for _ in range(5)]]


def _here(play: GridFight, monkeypatch: pytest.MonkeyPatch, *, zones: tuple[GridZone, ...] = (),
          portals: tuple[GridPortal, ...] = (), known: frozenset[tuple[int, int]] | None = None) -> None:
    """The fight's ground as the turn finds it, with those areas and ways out."""
    from dataclasses import replace

    definition = play.field.definition.model_copy(update={"zones": zones, "portals": portals})
    field = replace(play.field, definition=definition, known=known)
    monkeypatch.setattr(fighting, "ground_of", lambda document, written=(), *, remembered=False: (field, field.snapshot))


def _told(play: GridFight, **slots: Any) -> Any:
    return companion_orders.ordered(play.document, PlannedAction(
        mechanic="order", target_id=MIRA, slots=ReadingSlots(order="stay", **slots)))


# -- the party on the grid ----------------------------------------------------------------------------------------------
def _shown(play: GridFight, seen: set[tuple[int, int]] | None = None) -> dict[str, Any]:
    every = set(play.field.ground)
    return play.field.choices(play.combat, most=play.left, blow=4, reach=1, shoots=False, seen=every if seen is None else seen, known=every)


def test_the_grid_offers_each_companion_with_the_squares_they_may_hold() -> None:
    play = _fight(ROOM, (3, 4), {MIRA: {"cell": (4, 5), "role": FRONT}, BRAM: {"cell": (9, 4), "role": FRONT}}, (4, 4))
    rows = {row["actor_id"]: row for row in _shown(play)["party"]}
    assert rows[MIRA]["cell"] == [4, 5] and rows[BRAM]["cell"] == [9, 4]
    squares = rows[MIRA]["may_hold"]
    assert [4, 5] in squares and [20, 1] in squares
    assert not {(3, 4), (4, 4), (9, 4)} & {tuple(cell) for cell in squares}  # somebody is seen standing there
    out_of_sight = {row["actor_id"]: row for row in _shown(play, seen={(3, 4), (4, 5)})["party"]}
    assert "cell" not in out_of_sight[BRAM] and out_of_sight[BRAM]["may_hold"]


def test_every_square_offered_is_one_she_can_be_told_to_hold() -> None:
    play = _fight(WALLED, (3, 2), {MIRA: {"cell": (4, 5), "role": FRONT}}, (4, 2), (13, 1))
    offered = {tuple(cell) for cell in _shown(play)["party"][0]["may_hold"]}
    for cell in play.field.ground:
        assert (not play.field.why_not_held(play.combat, MIRA, cell)[0]) is (cell in offered), cell
    unseen = [cell for cell in play.field.ground if not play.field.sees((3, 2), cell)]
    assert unseen and not offered & set(unseen)  # nobody told the hero of what lies behind the wall


def test_a_square_says_who_would_be_left_alone() -> None:
    play = _fight(ROOM, (3, 4), {MIRA: {"cell": (4, 5), "role": FRONT}}, (4, 4))
    assert distance.beside_own(play.combat, "player") == [MIRA]
    squares = {tuple(row["cell"]): row["leaves_guard"] for row in _shown(play)["squares"]}
    assert squares[(3, 5)] == [] and squares[(1, 4)] == [MIRA]


# -- a power to be aimed -------------------------------------------------------------------------------------------------
def _with(play: GridFight, *abilities: Mapping[str, Any], mana: int = 50) -> dict[str, Any]:
    state = play.document.setdefault("state", {})
    state["ability_tree"] = {"abilities": [dict(row) for row in abilities]}
    state["ability_state"] = {"unlocked": [row["ability_id"] for row in abilities]}
    state["resources"] = {"mana": {"current": mana, "max": 50}}
    return play.document


def test_the_grid_marks_whom_a_mending_reaches() -> None:
    play = _fight(ROOM, (3, 4), {MIRA: {"cell": (5, 4), "role": FRONT, "hp": 3}, BRAM: {"cell": (12, 4), "role": FRONT, "hp": 3}}, (9, 0))
    document = _with(play, _heal(range=3))
    every = set(play.field.ground)
    shown = aims.on_the_grid(document, play.field, every)
    assert [(row["name"], row["wants"]) for row in shown["powers"]] == [("Mend", "somebody")] and "aim" not in shown
    key = shown["powers"][0]["id"]
    aim = aims.on_the_grid(document, play.field, every, key)["aim"]
    assert aim == {"power": key, "squares": [], "reaches": [play.field.hero_id, MIRA]}
    assert aims.on_the_grid(document, play.field, every - {(5, 4)}, key)["aim"]["reaches"] == [play.field.hero_id]
    assert "aim" not in aims.on_the_grid(document, play.field, every, "ability:none-of-theirs")
    play.combat["hero_turn"]["points_left"] = 0
    assert aims.on_the_grid(document, play.field, every, key) == {"powers": []}


# -- the places words may name -------------------------------------------------------------------------------------------
def test_words_may_name_whoever_is_seen_a_way_out_and_a_part_of_the_place(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(WALLED, (3, 2), {MIRA: {"cell": (4, 5), "role": FRONT}}, (4, 2), (13, 1))
    zones = (GridZone(zone_id="well", name="The well", cells=((8, 6), (9, 6))),
             GridZone(zone_id="vault", name="The vault", cells=((20, 0),)),
             GridZone(zone_id="nook", name="A hidden nook", cells=((1, 1),), secret=True))
    out = GridPortal(portal_id="yard", source=GridPortalEndpoint(map_id=play.field.definition.map_id, cell=(0, 8)),
                     target=GridPortalEndpoint(map_id="map:stable-yard", cell=(0, 0)))
    _here(play, monkeypatch, zones=zones, portals=(out,))
    places = companion_orders.places_to_hold(play.document)
    assert places["beside:player"] and f"beside:{T1}" in places and f"beside:{MIRA}" in places
    assert places["way_out:yard"] == "the door or way out to stable yard" and places["part:well"] == "The well"
    # behind the wall: nobody the hero doesn't see, no part they have never seen, and nothing secret
    assert "beside:enemy:creature-troll:2" not in places and not {"part:vault", "part:nook"} & set(places)
    assert play.who(MIRA)["cell"] == [4, 5]

    given = _told(play, place="part:well")
    assert not given.refused and given.changes[0].cell in ((8, 6), (9, 6))
    given = _told(play, place="way_out:yard")
    assert given.changes[0].cell == (0, 8)
    given = _told(play, place=f"beside:{T1}")
    assert play.field.touches(given.changes[0].cell, (4, 2))


def test_told_to_hold_the_moon_she_holds_where_she_stands_and_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario 44, its last part."""
    play = _fight(ROOM, (3, 4), {MIRA: {"cell": (6, 6), "role": FRONT}}, (4, 4))
    _here(play, monkeypatch)
    given = _told(play, place=companion_orders.ELSEWHERE)
    assert not given.refused and given.changes[0].cell == (6, 6)
    plain = _told(play)
    assert plain.changes[0].cell == (6, 6) and given.lines != plain.lines


def test_a_click_on_a_square_she_cant_have_is_refused_and_a_fight_in_text_has_no_places(monkeypatch: pytest.MonkeyPatch) -> None:
    play = _fight(ROOM, (3, 4), {MIRA: {"cell": (6, 6), "role": FRONT}}, (4, 4))
    _here(play, monkeypatch)
    assert _told(play, square="4,4").refused
    assert _told(play, square="8,6").changes[0].cell == (8, 6)
    play.combat["off_grid"] = True
    assert companion_orders.places_to_hold(play.document) == {}


# -- what a model may fill -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("places", "raw", "place", "square"), [
    ({"part:well": "The well"}, {"order": "stay", "place": "part:well", "square": "3,4"}, "part:well", ""),
    ({"part:well": "The well"}, {"order": "stay", "place": "the moon"}, companion_orders.ELSEWHERE, ""),
    ({"part:well": "The well"}, {"order": "follow", "place": "part:well"}, "", ""),
    ({}, {"order": "stay", "place": "part:well", "square": "3,4"}, "", ""),
    (None, {"order": "stay", "square": "3,4"}, "", "3,4"),  # a click's own
])
def test_a_model_names_a_place_and_never_a_square(places: dict[str, str] | None, raw: dict[str, Any], place: str, square: str) -> None:
    kept = _slots(raw, target=MIRA, scene=SceneView(()), choices=None, places=places)
    assert (kept.place, kept.square) == (place, square) and kept.order == raw["order"]

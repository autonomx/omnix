"""When the world's people break the law, step 2 (docs/rpg/design/undertakings.md, sections 6, 7, 11, 13 and 16): the
context of an act, who knows whom, the market chest, ``burgle``, other people's acts and the watch, the cells, those
who run and the board, and what leaves the server."""
from __future__ import annotations

import copy
import json
from types import SimpleNamespace

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import acquaintance
from app.apps.rpg.rules.crime import chest, notice, places, strongbox
from app.apps.rpg.rules.economy import market_trade
from tests.unit.rpg.test_occupation import BUNDLES, ELARA, ORIK, SQUARE, TOMAS
from tests.unit.rpg.test_story_quests import _document, _sim

DAY = 1440


def _apply(document: dict, changes: list) -> dict:
    return reduce(document, list(changes))[0]


def _at(document: dict, minute: int) -> dict:
    moved = copy.deepcopy(document)
    moved["simulation_state"]["environment"]["absolute_minutes"] = minute
    return moved


def _balanced(document: dict) -> bool:
    from app.apps.rpg.foundation.state import coin_book as book
    from app.apps.rpg.rules.economy.trade import purse

    simulation = _sim(document)
    return book.balanced(market_trade.book_of(simulation), purse(simulation))


# -- one context for every doer -----------------------------------------------------------------------------------------

def test_the_same_crime_twice_has_the_same_people_notice_and_decide_whoever_did_it() -> None:
    # Section 16: given the same context, rolls and regard, the hero's act and another person's are judged alike.
    simulation = _sim(_document())
    who = notice.Present(awake=(ORIK, TOMAS, ELARA), victim=ELARA)
    regard = {ORIK: 0, TOMAS: 60, ELARA: -50}
    hero = notice.Scene(doer="hero", place=SQUARE, minute=2 * 60, law_id="", cover=2, present=who, regard=regard)
    other = notice.Scene(doer=TOMAS, place=SQUARE, minute=2 * 60, law_id="", cover=2, present=who, regard=regard)
    for band in ("strong", "success", "cost", "failure"):
        assert (notice.seen_in(simulation, hero, band=band, kind="theft", turn_key="k", took=True)
                == notice.seen_in(simulation, other, band=band, kind="theft", turn_key="k", took=True))


def test_the_hero_s_calls_read_the_context_they_always_did() -> None:
    simulation = _sim(_document())
    who = notice.Present(awake=(ORIK, TOMAS), victim=ORIK)
    scene = notice.hero_scene(simulation, who, law_id="")
    assert (scene.doer, scene.minute, scene.cover) == ("hero", 0 + scene.minute, notice.cover(simulation))
    assert notice.notices(simulation, who, band="cost", kind="theft", turn_key="k", law_id="") == notice.notices_in(
        simulation, scene, band="cost", kind="theft", turn_key="k")
    assert notice.decisions(simulation, [ORIK], victim_id=ORIK, law_id="", took=True) == notice.decisions_in(
        simulation, scene, [ORIK], took=True)


# -- who knows whom -----------------------------------------------------------------------------------------------------

def test_in_a_village_everybody_has_a_name_and_a_stranger_has_none() -> None:
    simulation = _sim(_document())
    assert acquaintance.size_of(simulation, SQUARE) == "village"
    assert acquaintance.knows(simulation, ORIK, TOMAS) == "name"
    assert acquaintance.knows(simulation, ORIK, TOMAS, cover=3) == "face"  # the deepest dark takes a step off
    assert acquaintance.knows(simulation, ORIK, "npc:nobody") == "none"
    assert acquaintance.knows(simulation, ORIK, ORIK) == "name"


def test_in_a_town_a_face_is_all_a_neighbour_has_but_the_seller_is_known_by_name() -> None:
    document = _document()
    document["simulation_state"]["world_model"]["economy"]["settlements"][SQUARE]["size"] = "town"
    simulation = _sim(document)
    assert acquaintance.size_of(simulation, SQUARE) == "town"
    assert acquaintance.known_in_town(simulation, TOMAS) and not acquaintance.known_in_town(simulation, ORIK)
    assert acquaintance.knows(simulation, ORIK, TOMAS) == "name"  # who sells in your town has a name
    assert acquaintance.knows(simulation, TOMAS, ORIK) == "face"
    assert acquaintance.knows(simulation, TOMAS, ORIK, cover=3) == "none"


# -- the market chest ---------------------------------------------------------------------------------------------------

def test_a_market_chest_stands_where_the_stalls_are_and_holds_a_quarter_of_the_richest_one_s_cash() -> None:
    simulation = _sim(_document())
    assert places.has_strongbox_at(simulation, SQUARE) and not places.has_strongbox(simulation["world_model"], SQUARE)
    from app.apps.rpg.foundation.state.coin_book import cash_of

    stall = chest.stall_of(simulation, SQUARE)
    book = market_trade.book_of(simulation)
    from app.apps.rpg.rules.economy.quotes import profile

    model = market_trade.model_of(simulation)
    richest = max(cash_of(book, holder) for holder in book["holders"]
                  if profile(model, book, holder).get("settlement") == SQUARE
                  and profile(model, book, holder).get("kind") in ("retail", "seller"))
    assert cash_of(book, stall) == richest
    [rolled] = strongbox.filled(simulation, SQUARE)
    assert rolled.items == [] and rolled.owner_account == stall  # coin only, from the richest stall
    assert 0 < rolled.coins <= cash_of(book, stall) // chest.SHARE_PARTS


def test_the_chest_robbed_on_a_week_s_last_day_stays_empty_twenty_eight_days() -> None:
    # Scenarios 29 and 31: robbed on the last day of a week; empty the next day, the next week and the 27th day after;
    # full when next opened from the 28th. The town's coin holds up all the while.
    robbed_on = 6
    document = _at(_document(), robbed_on * DAY + 12 * 60)
    changes, taken, value, lines = strongbox.take(_sim(document), SQUARE, act_id="act:t:0", name="")
    assert value > 0 and "the market chest" in lines[0]
    [emptied] = [change for change in changes if isinstance(change, c.StrongboxTaken)]
    assert emptied.empty_until == robbed_on + chest.EMPTY_DAYS
    document = _apply(document, changes)
    assert _balanced(document)
    for later in (robbed_on + 1, robbed_on + 7, robbed_on + 27):
        moved = _at(document, later * DAY + 12 * 60)
        assert strongbox.filled(_sim(moved), SQUARE) == []
        again, _, worth, said = strongbox.take(_sim(moved), SQUARE, act_id=f"act:{later}:0", name="")
        assert worth == 0 and said == ["The market chest is empty."]
        assert [row.empty_until for row in again if isinstance(row, c.StrongboxTaken)] == [0]
    refilled = strongbox.filled(_sim(_at(document, (robbed_on + 28) * DAY + 12 * 60)), SQUARE)
    assert refilled and refilled[0].coins > 0


def test_a_public_place_that_isn_t_its_settlement_s_market_has_no_chest() -> None:
    simulation = _sim(_document())
    others = [place for place in simulation["world_model"]["locations"] if place != SQUARE]
    assert not any(chest.is_chest(simulation, place) for place in others)


def test_the_starter_world_names_who_looks_after_market_square_s_chest_and_a_launch_keeps_it() -> None:
    from app.apps.rpg.genesis.worlds.published_world_setup import session_world_model

    revision = json.loads((BUNDLES / "the-market-road" / "world.source.json").read_text(encoding="utf-8"))["revision"]
    model = session_world_model(SimpleNamespace(canon=revision["canon"], topology=revision["topology"], world_id="w",
                                                revision=1, entity_manifest=revision.get("entity_manifest") or {}),
                                SimpleNamespace(starting_location_id=""))
    assert model["locations"]["location:market-road:market-square"]["strongbox"] == {"keeper": "npc:elara"}

"""Public works (docs/rpg/design/building-and-places.md, sections 10.1 to 10.4 and 11): what each does, what a council
chooses and can bear, the matter of works at a sitting, and one the hero gives."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state import changes as c, coin_book as B, places_book as P
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.aspirations import lessons
from app.apps.rpg.rules.economy import market_trade as M, works as W
from app.apps.rpg.rules.health import outbreaks, treat
from app.apps.rpg.rules.economy import standing as T
from app.apps.rpg.rules.places import gifts, grounds, orders as O, public_works as PW, works_told
from app.apps.rpg.rules.politics import works_matter as matters
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.rules.politics.day import close
from tests.unit.rpg import places_world as w
from tests.unit.rpg.test_building_orders import LOTS, _act, _asking, _done, _give_all
from tests.unit.rpg.test_building_told import _there
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _short, _town

TREASURY = B.treasury_of(w.CITY)


@pytest.fixture(autouse=True)
def _fair(monkeypatch):
    monkeypatch.setattr(grounds, "stormy", lambda *_: False)


def _stood(doc: dict, town: str, kind: str, *, closed: int = 1, **plan: object) -> dict:
    """The campaign with a finished public work in its book, as a council's would be."""
    doc = copy.deepcopy(doc)
    row = PW.new_work(w.sim(doc), M.model_of(w.sim(doc)), town, kind, payer=B.treasury_of(town), day=0)
    rows = w.sim(doc)["world_economy"].setdefault("works", {})
    rows[f"{B.WORK_PREFIX}{town}:{900 + len(rows)}"] = {**row, "plan": {**row["plan"], **plan}, "state": W.DONE,
                                                       "closed": closed}
    return doc


MANY = [(index, f"by house {index}") for index in range(2, 14)]


def _bearing(doc: dict, surplus: int = 3000) -> dict:
    """The city with its reserve kept and a surplus in its running sum."""
    doc = w.made(copy.deepcopy(doc))
    book = w.sim(doc)["world_economy"]
    book = B.transfer(book, B.households_of(w.CITY), TREASURY,
                      PW.reserve_of(M.model_of(w.sim(doc)), w.CITY) - B.cash_of(book, TREASURY))
    w.sim(doc)["world_economy"] = {**book, "surplus": {w.CITY: surplus}}
    return doc


# -- what they do ----------------------------------------------------------------------------------------------------
def test_a_granary_is_room_for_staples_from_the_day_after() -> None:
    doc = _stood(w.document(), w.CITY, "granary", closed=5)
    bare = M.model_of(w.sim(w.document()))["settlements"][w.CITY]
    assert M.model_of(w.sim(doc), 5)["settlements"][w.CITY] == bare
    after = M.model_of(w.sim(doc), 6)["settlements"][w.CITY]
    assert after["capacity"]["food"] == bare["capacity"]["food"] * 3 // 2 and after["spoils_k"] == T.SPOILS_K
    assert not {group for group in bare["capacity"] if after["capacity"][group] != bare["capacity"][group]} - {
        "food", "drink", "fuel"}


def test_one_with_a_place_does_nothing_while_the_place_is_shut() -> None:
    doc = _stood(w.document(), w.TOWN, "granary")
    [work_id] = w.works(doc)
    w.sim(doc).setdefault("place_works", {}).setdefault("raised", {})[w.BARN] = {"day": 1, "work": work_id}
    assert T.stands(w.sim(doc), w.TOWN, "granary", 9)
    burnt = w.hurt(doc, w.BARN, P.RUINED)
    assert not T.stands(w.sim(burnt), w.TOWN, "granary", 9)
    assert "granary" not in PW.can_have(w.sim(burnt), w.TOWN)  # repaired, not raised again


def test_a_watch_house_brings_the_watch_sooner_and_adds_guards() -> None:
    doc = w.document()
    model = M.model_of(w.sim(doc))["settlements"][w.CITY]
    after = M.model_of(w.sim(_stood(doc, w.CITY, "watch_house")), 9)["settlements"][w.CITY]
    assert after["guards"] == -(-model["guards"] * 5 // 4)


def test_an_infirmary_halves_the_chance_to_fall_ill_and_makes_a_treatment_easier() -> None:
    bare = w.document()
    doc = _stood(bare, w.CITY, "infirmary")
    assert [outbreaks._cared_for(w.sim(doc), w.CITY, 5, chance) for chance in (100, 7, 1)] == [50, 4, 1]
    assert outbreaks._cared_for(w.sim(bare), w.CITY, 5, 100) == 100
    there = _there(w.at_minute(doc, 5 * w.DAY), w.CITY)
    assert treat._infirmary(w.sim(there)) == treat.INFIRMARY and treat._infirmary(w.sim(_there(there, w.GUILD))) == 0


def test_days_with_a_teacher_are_a_fifth_fewer_where_there_is_a_school(monkeypatch) -> None:
    from app.apps.rpg.rules.word import reputation

    monkeypatch.setattr(reputation, "person_settlement", lambda *_: w.CITY)
    bare, doc = w.document(), w.at_minute(_stood(w.document(), w.CITY, "school"), 5 * w.DAY)
    assert [lessons.days_to(w.sim(one), "npc:t", level) for one in (bare, doc) for level in ("able", "master")] \
        == [30, 60, 24, 48]


def test_a_mended_road_is_a_fifth_shorter_for_who_walks_it_and_for_word() -> None:
    from app.apps.rpg.rules.word.travel import open_edges

    doc = w.document()
    road = PW.road_for(w.sim(doc), w.TOWN)
    assert road
    done = _stood(doc, w.TOWN, "bridge")
    assert T.eased_roads(w.sim(done), 9) == {road}
    assert T.road_minutes(w.sim(done), road, 100, 9) == 80 and T.road_minutes(w.sim(doc), road, 100, 9) == 100
    at = w.at_minute(done, 9 * w.DAY)
    assert open_edges(w.sim(at), None) != open_edges(w.sim(w.at_minute(doc, 9 * w.DAY)), None)
    assert PW.road_for(w.sim(at), w.TOWN) != road


def test_a_school_makes_a_lesson_cheaper_but_not_its_price_in_writing() -> None:
    from app.apps.rpg.rules.powers.learning import lesson_price, price

    doc = w.at_minute(_there(w.document(), w.CITY), 9 * w.DAY)
    terms: dict = {}
    whole = price(w.sim(doc)["world_model"], 1, terms)
    assert lesson_price(w.sim(doc), 1, terms) == whole
    done = _stood(doc, w.CITY, "school")
    assert lesson_price(w.sim(done), 1, terms) == -(-whole * 4 // 5) or lesson_price(w.sim(done), 1, terms) == whole * 4 // 5
    assert price(w.sim(done)["world_model"], 1, terms) == whole


# -- what a council chooses ------------------------------------------------------------------------------------------
def test_what_presses_is_answered_and_a_small_place_has_what_it_can() -> None:
    simulation = w.sim(w.document())
    assert PW.answer(simulation, w.CITY, "scarcity") == ("granary", "scarcity")
    assert PW.answer(simulation, w.CITY, "beasts") == ("wall", "beasts")
    assert PW.answer(simulation, w.TOWN, "trade") == ("bridge", "trade")  # a village has no market hall
    assert PW.answer(simulation, w.CITY, "loyalty") == ("market_hall", "")
    had = w.sim(_stood(w.document(), w.CITY, "granary"))
    assert PW.answer(had, w.CITY, "scarcity")[1] == ""


def test_a_treasury_bears_a_work_with_its_reserve_kept_to_the_coin() -> None:
    doc = _bearing(w.document())
    simulation = w.sim(doc)
    model = M.model_of(simulation)
    assert PW.bears(simulation, model, w.CITY, "granary")
    short = {**simulation, "world_economy": B.transfer(simulation["world_economy"], TREASURY, B.households_of(w.CITY), 1)}
    assert not PW.bears(short, model, w.CITY, "granary")
    lean = {**simulation, "world_economy": {**simulation["world_economy"], "surplus": {w.CITY: 10}}}
    assert not PW.bears(lean, model, w.CITY, "granary")


def _first_of_season(doc: dict) -> int:
    model = M.model_of(w.sim(doc))
    return next(day for day in range(1, 200) if PW.season_start(model, day) == day)


def test_a_town_with_a_treasury_and_no_polity_chooses_on_a_seasons_first_day(monkeypatch) -> None:
    doc = _bearing(w.document())
    day = _first_of_season(doc)
    assert not PW.councils_choose(w.sim(doc), day + 1)
    [opened] = PW.councils_choose(w.sim(doc), day)
    assert (opened.row["settlement"], opened.row["payer"], opened.row["kind"]) == (w.CITY, TREASURY, W.RAISE)
    after = w.made(doc, opened)
    assert PW.under_way(w.sim(after), w.CITY) and not PW.councils_choose(w.sim(after), day)
    monkeypatch.setattr(PW, "develop_k", lambda _: 0)
    assert not PW.councils_choose(w.sim(doc), day)


# -- the matter of works ---------------------------------------------------------------------------------------------
def _council(monkeypatch, *, bears: bool = True) -> dict:
    """The Market Road's council over a hollow big enough for works, its treasury able to bear them or not."""
    document = _governed()
    simulation = document["simulation_state"]
    simulation["world_model"]["locations"][_town(document)].setdefault("land", {})["size"] = "village"
    monkeypatch.setattr(PW, "bears", lambda *_: bears)
    return document


def _announced(document: dict) -> tuple[dict, dict, int]:
    sitting = _polity(document)["next_sitting"]
    changes, _ = close(document["simulation_state"], day=sitting - 3)
    [said] = [change for change in changes if isinstance(change, c.SittingAnnounced)]
    return reduce(document, changes)[0], said.matter, sitting


def test_a_quiet_council_puts_a_work_to_the_vote_and_opens_it(monkeypatch) -> None:
    from app.apps.rpg.rules.politics import tellings
    from app.apps.rpg.rules.politics.day import matter_words

    document, matter, sitting = _announced(_council(monkeypatch))
    town = _town(document)
    kind = matters.parsed(matter["target"])[1]
    assert (matter["issue"], matters.parsed(matter["target"])[0], matter["asked_for"]) == ("works", town, "")
    simulation = document["simulation_state"]
    name = simulation["world_model"]["locations"][town]["name"]
    assert name in matter_words(simulation, matter) and T.name_of(simulation, kind) in matter_words(simulation, matter)
    legitimacy = _polity(document)["legitimacy"]
    changes, lines = close(simulation, day=sitting)
    [opened] = [change for change in changes if isinstance(change, c.BuildingOpened)]
    assert opened.row["plan"]["building"] == kind and any(name in line for line in lines)
    document, _ = reduce(document, changes)
    assert _polity(document)["works_asked"] == sitting and _polity(document)["legitimacy"] <= legitimacy + 1
    [decision] = [row for row in S.part(document["simulation_state"], S.DECISIONS).values() if row.get("issue") == "works"]
    assert decision["outcome"] == "passed" and decision["target"] == matter["target"]
    [told] = [one for one in tellings.moments(document["simulation_state"]) if T.name_of(simulation, kind) in str(one)]
    assert name in str(told)
    assert not matters.matter(document["simulation_state"], COUNCIL, sitting + 1, "")  # the season has had it


def test_a_treasury_emptied_before_the_sitting_puts_it_off_and_it_comes_up_again(monkeypatch) -> None:
    document, matter, sitting = _announced(_council(monkeypatch))
    monkeypatch.setattr(PW, "bears", lambda *_: False)
    before = _polity(document)["legitimacy"]
    changes, lines = close(document["simulation_state"], day=sitting)
    assert not [change for change in changes if isinstance(change, c.BuildingOpened)]
    assert any("the treasury can't bear it now" in line for line in lines)
    document, _ = reduce(document, changes)
    assert "works_asked" not in _polity(document) and _polity(document)["legitimacy"] >= before - 1
    monkeypatch.setattr(PW, "bears", lambda *_: True)
    assert matters.matter(document["simulation_state"], COUNCIL, sitting + 1, "")["target"] == matter["target"]


def test_what_presses_comes_first_and_a_petition_is_heard_first(monkeypatch) -> None:
    document = _council(monkeypatch)
    _, matter, _ = _announced(_short(document, 4))
    assert matter["issue"] == "scarcity"
    simulation = document["simulation_state"]
    day = document["runtime_state"]["day_turned"]
    assert matters.matter(simulation, COUNCIL, day, "")
    assert not matters.matter(simulation, COUNCIL, day, "crime")
    _polity(document)["petition"] = {"issue": "trade", "day": day}
    assert not matters.matter(simulation, COUNCIL, day, "")


def test_a_trouble_already_dealt_with_is_what_the_work_answers(monkeypatch) -> None:
    document = _council(monkeypatch)
    simulation = document["simulation_state"]
    simulation["politics"].setdefault("decisions", {})[f"1:{COUNCIL}"] = {
        "polity": COUNCIL, "day": 1, "issue": "scarcity", "outcome": "passed", "proposal": "relief"}
    matter = matters.matter(simulation, COUNCIL, 5, "scarcity")
    assert matters.parsed(matter["target"])[1] == "granary" and matter["asked_for"] == "scarcity"


def test_a_warlord_raises_walls_and_nothing_else() -> None:
    row = {"kit": matters.WARLORD, "matter": {"issue": "works", "target": f"{w.TOWN}:granary"}}
    assert matters.lean(row, "works") == -1
    assert matters.lean({**row, "matter": {"issue": "works", "target": f"{w.TOWN}:wall"}}, "works") == 1
    assert matters.lean({**row, "kit": "civic"}, "works") == 1 and matters.lean(row, "relief") == 0


# -- war -------------------------------------------------------------------------------------------------------------
def test_walls_by_the_place_and_the_day() -> None:
    from app.apps.rpg.rules.politics import war

    doc = _stood(w.document(), w.TOWN, "wall")
    bare = w.sim(w.document())
    assert (war._walled(bare, w.TOWN, 9), war._walled(bare, w.CITY, 9)) == (1000, 1500)
    assert war._walled(w.sim(doc), w.TOWN, 9) == war.RAISED_WALL_K
    assert (war._watch_walls(bare, w.TOWN, 9), war._watch_walls(bare, w.CITY, 9)) == (1500, 1500)
    stormed = {**bare, "politics": {"wars": {"war:1": {"stormed": {w.CITY: 5}}}}}
    assert war._walled(stormed, w.CITY, 34) == 1000 and war._watch_walls(stormed, w.CITY, 34) == 1000
    assert war._walled(stormed, w.CITY, 36) == 1500


# -- the hero gives one ----------------------------------------------------------------------------------------------
def _gift(kind: str = "granary", town: str = w.TOWN) -> str:
    return gifts.target(town, kind)


def test_a_gift_is_priced_then_ordered_with_a_third_of_it() -> None:
    doc = _asking()
    assert _gift() in dict(O.choices(w.sim(doc), LOTS))
    _, asked = _act(doc, _gift())
    assert asked.refused and "would cost" in asked.lines[0] and len(asked.cards) == 2
    cost, least = gifts.costs(w.sim(doc), w.TOWN, "granary")
    _, little = _act(doc, _gift(), money=f"{least - 1} copper")
    assert little.refused and not little.changes
    after, done = _act(doc, _gift(), lots=MANY, money=f"{least} copper", named=("Starfall Store", ""))
    assert not done.refused, done.lines
    [(key, row)] = w.works(after).items()
    assert (row["payer"], row["what"], row["plan"]["building"], row["kind"]) == (B.HERO, "Starfall Store", "granary", W.RAISE)
    assert B.cash_of(w.book(after), key) == least and row["lot"] == 2
    assert gifts.refusal(w.sim(after), w.TOWN).startswith("They are at work on Starfall Store")
    assert not gifts.kinds(w.sim(after), w.TOWN)


def test_a_gift_finished_stands_for_everybody_and_belongs_to_nobody() -> None:
    doc = _asking()
    cost, _ = gifts.costs(w.sim(doc), w.TOWN, "granary")
    doc, _ = _act(doc, _gift(), lots=MANY, money=f"{cost} copper", named=("Starfall Store", ""))
    [key] = w.works(doc)
    doc, changes, lines = _done(doc, key)
    assert w.works(doc)[key]["state"] == W.DONE, lines
    [raised] = [change for change in changes if isinstance(change, c.PlaceRaised)]
    place = w.sim(doc)["world_model"]["locations"][raised.place_id]
    assert place["access"] == "public" and not place.get("owner_id")
    assert not w.sim(doc)["world_economy"].get("holdings")
    assert not T.stands(w.sim(doc), w.TOWN, "granary", 14) and T.stands(w.sim(doc), w.TOWN, "granary", 15)
    here = works_told.of_settlement(w.sim(w.at_minute(doc, 15 * w.DAY + 600)))
    assert here["stands"] == [{"name": "Starfall Store"}] and "open" not in here


def test_a_gift_leaves_the_heros_last_lots_alone_and_a_bridge_has_none() -> None:
    simulation = w.sim(_asking())
    assert gifts._lot(simulation, w.TOWN, "granary", LOTS[:1]) is None
    many = [(index, "") for index in range(2, 12)]
    assert gifts._lot(simulation, w.TOWN, "granary", many) == 2
    assert gifts._lot(simulation, w.TOWN, "bridge", many) is None


def test_a_council_that_sells_no_plot_takes_no_gift(monkeypatch) -> None:
    from app.apps.rpg.rules.places import plots

    monkeypatch.setattr(plots, "_why_barred", lambda *_: "wanted")
    doc = _asking()
    _, done = _act(doc, _gift(), money="9000 copper")
    assert done.refused and "takes a gift" in done.lines[0]
    assert not gifts.choices(w.sim(doc), w.TOWN)


def test_a_gift_nobody_asked_there_can_take_is_refused() -> None:
    doc = _asking()
    assert _act(doc, _gift(town=w.CITY), money="9000 copper")[1].refused
    assert _act(doc, _gift("school"), money="9000 copper")[1].refused  # too small a place
    assert _act(doc, _gift("tower"), money="9000 copper")[1].refused


def test_what_the_screen_shows_of_the_works_of_a_settlement() -> None:
    from app.apps.rpg.edge.api.payloads.places_view import plots, settlement_works

    doc = _asking()
    assert settlement_works(w.sim(doc)) == {}
    view = plots(doc, w.sim(doc))
    assert [gift["kind"] for gift in view["gifts"]] == PW.can_have(w.sim(doc), w.TOWN)
    assert view["gifts"][0]["offers"][0]["card"]["target_id"] == _gift()
    _, least = gifts.costs(w.sim(doc), w.TOWN, "granary")
    doc, _ = _act(doc, _gift(), money=f"{least} copper")
    shown = settlement_works(w.sim(doc))
    assert shown["open"]["pays"] == "you" and shown["open"]["name"] == "the granary" and shown["town"]


def test_the_economys_days_at_once_are_its_days_one_by_one_with_a_granary_in_them() -> None:
    """Scenario 19: finished on day 5 of ten; from day 6 it counts, in one call and in ten."""
    from app.apps.rpg.rules.economy.world import economy_day

    doc = _bearing(w.document())
    day = 20
    lived, _ = economy_day(w.sim(doc), before=0, after=day * w.DAY)
    doc = w.at_minute(w.made(doc, *lived), day * w.DAY)
    opened = PW.opened(w.sim(doc), w.CITY, "granary", day)
    doc = w.made(doc, opened)
    _give_all(doc, opened.work_id)
    once, _ = economy_day(w.sim(doc), before=day * w.DAY, after=(day + 10) * w.DAY)
    whole = w.book(w.made(doc, *once))
    for at in range(day, day + 10):
        moved, _ = economy_day(w.sim(doc), before=at * w.DAY, after=(at + 1) * w.DAY)
        doc = w.at_minute(w.made(doc, *moved), (at + 1) * w.DAY)
    assert whole["works"][opened.work_id]["state"] == W.DONE
    assert w.book(doc) == whole and w.balanced(doc)

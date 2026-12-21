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


# -- burgle -------------------------------------------------------------------------------------------------------------

from app.apps.rpg.foundation.state import others_book  # noqa: E402
from app.apps.rpg.rules import routines  # noqa: E402
from app.apps.rpg.rules.crime import others, scene, wanted  # noqa: E402
from app.apps.rpg.rules.undertakings import view, window  # noqa: E402
from app.apps.rpg.rules.undertakings.bent import Bent  # noqa: E402
from app.apps.rpg.rules.undertakings.kinds import burgle  # noqa: E402
from app.apps.rpg.session.turn.world_tick import world_tick  # noqa: E402

GUILD, PASS = "location:aurelia:wayfarer-guild", "location:aurelia:skybridge-pass"
GROVE, MIRI = "location:aurelia:arrival-grove", "npc:miri-kestrel"
DEBT = {"id": "trouble:0:o", "who": TOMAS, "kind": "owes", "about": ELARA, "sum": 40, "cause": {"from": "ordinary"},
        "since": 0}


def _burglary(place: str = GUILD, start: int = 2 * DAY + 22 * 60, members: tuple = (TOMAS,), **extra) -> dict:
    return {"id": "undertaking:1:0", "kind": "burgle", "settlement": SQUARE, "since": 1,
            "members": [{"npc_id": npc, "role": "leader" if not n else "partner"} for n, npc in enumerate(members)],
            "why": {"trouble": DEBT["id"]}, "aim": {"place": place}, "steps": [],
            "window": {"at": place, "from": start, "to": start + 120, "ways": {}}, "pot": "pot:undertaking:1:0",
            **extra}


def _planned(**extra) -> dict:
    return _apply(_document(), [c.TroubleBegan(trouble=DEBT), c.UndertakingBegan(undertaking=_burglary(**extra))])


def _lived(document: dict, days: int) -> tuple[dict, list]:
    every = []
    for day in range(days):
        changes, _, _ = world_tick(document, minutes=DAY, turn_key=f"t{day}")
        document = _apply(document, changes)
        every += changes
        assert _balanced(document), day
    return document, every


def test_the_same_debt_makes_a_burglar_only_of_someone_greedy_or_hot_and_careless() -> None:
    # Scenario 1: warm and cautious, they start nothing lawless; greedy and hot, they plan a burglary.
    warm = Bent({"greed": 2, "temper": 1, "caution": 4, "warmth": 5, "candour": 3})
    hot = Bent({"greed": 4, "temper": 4, "caution": 2, "warmth": 2, "candour": 3})
    honest = Bent({"greed": 5, "temper": 4, "caution": 2, "warmth": 2, "candour": 3}, ("honesty", "for"))
    assert (burgle.fit(warm), burgle.fit(hot), burgle.fit(honest)) == (False, True, False)
    assert burgle.weight(warm) == 0 and burgle.weight(hot) == 8


def test_a_burglary_nobody_sees_takes_the_box_s_coin_into_its_pot_and_its_owner_finds_it_robbed(monkeypatch) -> None:
    monkeypatch.setattr(others, "_band", lambda *_, **__: ("success", 15))  # this is about the haul, not the roll
    document = _planned()
    for npc in (MIRI, ORIK):  # the guild empty that night: its keeper and her guest away at the grove
        document["simulation_state"]["npc_index"].setdefault(npc, {})["location_id"] = GROVE
    document, changes = _lived(document, 4)
    [act] = [change.act for change in changes if isinstance(change, c.OtherActCommitted)]
    assert act["minute"] == 2 * DAY + 22 * 60 and act["seen"] == [] and act["state"] == "unknown"
    taken = [change for change in changes if isinstance(change, c.StrongboxTaken)]
    assert taken and all(change.others for change in taken) and act["coins"] == taken[0].coins > 0
    from app.apps.rpg.foundation.state.coin_book import cash_of

    assert cash_of(market_trade.book_of(_sim(document)), "pot:undertaking:1:0") == act["coins"]
    moved = [change for change in changes if isinstance(change, c.OtherActMoved) and change.state == "reported"]
    assert [change.day for change in moved] == [act["looks_at"] // DAY]  # found at her next hour there
    assert any(isinstance(change, c.TroubleBegan) and change.trouble["kind"] == "wronged"
               and change.trouble["who"] == MIRI for change in changes)
    from app.apps.rpg.rules.word.world import crime_word

    [word] = [change for change in crime_word(_sim(document), moved) if isinstance(change, c.WordMade)]
    assert "Someone has robbed" in word.word["text"] and "Orik" not in word.word["text"]  # no doer until charged
    assert "undertaking" not in word.word["id"]  # keyed by place and minute: the plan behind it stays hidden


def test_a_burglary_seen_by_those_who_know_him_goes_empty_handed_and_ends_in_the_cells() -> None:
    # Scenario 2's first half: the keeper and her guest are there, awake, and know him by name.
    document, changes = _lived(_planned(), 5)
    [act] = [change.act for change in changes if isinstance(change, c.OtherActCommitted)]
    assert act["band"] == "failure" and act["coins"] == 0 and {row["npc_id"] for row in act["seen"]} == {MIRI, ORIK}
    assert not [change for change in changes if isinstance(change, c.StrongboxTaken)]
    [settled] = [change for change in changes if isinstance(change, c.UndertakingSettled)]
    assert settled.result == "failed"
    doer = others.acts(_sim(document))[act["id"]]["doers"][TOMAS]
    assert doer["state"] in ("held", "sought")


def test_a_witness_who_knows_the_doer_by_name_is_enough_and_a_face_needs_a_second_piece() -> None:
    # Scenario 48.
    row = {"doers": {TOMAS: {"state": "free"}}}
    face = {"kind": "witness", "source": ORIK, "points": {TOMAS: "face"}, "found": True}
    name = {"kind": "witness", "source": ELARA, "points": {TOMAS: "name"}, "found": True}
    step = {"kind": "seen_before", "source": ELARA, "points": {TOMAS: "face"}, "found": True}
    assert others._charged(row, [face]) == []
    assert others._charged(row, [face, step]) == [TOMAS]  # two sources pointing the same way
    assert others._charged(row, [name]) == [TOMAS]
    assert others._charged(row, [{**name, "found": False}]) == []


def _act(npc: str = TOMAS, act_id: str = "act:a", minute: int = 2 * DAY, **extra) -> dict:
    return {"id": act_id, "kind": "theft", "law_id": "faction:faction:meridian-crown", "place_id": GUILD,
            "coins": 40, "minute": minute, "day": minute // DAY, "doers": [npc], "seen": [], "state": "reported",
            **extra}


def test_one_who_runs_is_on_the_board_where_they_hide_and_brought_in_is_held_their_days_then_home() -> None:
    # Scenarios 2, 27 and 42: the board has them, the hero finds them where they hide and brings them in; one
    # reward; held, then home; and brought in again for a later crime.
    document = _apply(_document(), [c.OtherActCommitted(act=_act()),
                                    c.OtherDoerMoved(act_id="act:a", npc_id=TOMAS, state="sought", place_id=PASS,
                                                     reward=4, day=2)])
    simulation = _sim(document)
    assert wanted.terms(simulation, TOMAS) == {"law_id": "faction:faction:meridian-crown", "reward_meals": 4,
                                               "alive_only": True, "act_id": "act:a"}
    assert TOMAS in wanted.wanted(simulation) and wanted.wanted_at_all(simulation, TOMAS)
    assert routines.whereabouts(simulation, 3 * DAY)[TOMAS].location_id == PASS
    held = _apply(document, [c.PersonDelivered(npc_id=TOMAS, law_id="faction:faction:meridian-crown",
                                               place_id=SQUARE, act_id="act:a", until=10)])
    simulation = _sim(held)
    assert TOMAS not in wanted.wanted(simulation) and TOMAS not in wanted.delivered(simulation)
    doer = others.acts(simulation)["act:a"]["doers"][TOMAS]
    assert doer["state"] == "held" and doer["wanted"]["paid"] is True
    assert routines.whereabouts(simulation, 9 * DAY)[TOMAS] == routines.Whereabouts(SQUARE, others.HELD)
    served = _apply(_at(held, 10 * DAY + 60), others.watch_day(_sim(_at(held, 10 * DAY + 60)), 10))
    assert others.acts(_sim(served))["act:a"]["doers"][TOMAS]["state"] == "served"
    assert routines.whereabouts(_sim(served), 10 * DAY + 12 * 60)[TOMAS].activity != others.HELD  # home again
    again = _apply(served, [c.OtherActCommitted(act=_act(act_id="act:b", minute=20 * DAY)),
                            c.OtherDoerMoved(act_id="act:b", npc_id=TOMAS, state="sought", place_id=PASS, reward=3,
                                             day=20)])
    assert wanted.terms(_sim(again), TOMAS)["act_id"] == "act:b"


def test_the_watch_charges_on_a_named_witness_and_the_charged_run_or_go_to_the_cells() -> None:
    # Each piece is asked after once, by a seeded roll; one found that names the doer is a charge.
    piece = {"kind": "witness", "source": ORIK, "points": {TOMAS: "name"}, "day": 3, "found": True}
    document = _apply(_document(), [c.OtherActCommitted(act=_act(evidence=[piece]))])
    simulation = _sim(_at(document, 3 * DAY))
    moved = others.watch_day(simulation, 3)
    [charged, taken] = [change for change in moved if isinstance(change, c.OtherDoerMoved)]
    assert charged.state == "charged" and taken.state in ("held", "sought")
    if taken.state == "sought":
        assert taken.place_id == others.hideout(simulation, _act(), TOMAS, 3) and 1 <= taken.reward <= 20
    else:
        assert taken.until == 3 + others.stay_days("theft")
    asked = others.watch_day(_sim(_at(_apply(_document(), [c.OtherActCommitted(act=_act(seen=[
        {"npc_id": ORIK, "decision": "quiet", "due": 0, "knows": {TOMAS: "name"}}]))]), 3 * DAY)), 3)
    [step] = [change for change in asked if isinstance(change, c.OtherActMoved)]
    assert step.evidence[0]["source"] == ORIK and isinstance(step.evidence[0]["found"], bool)


def test_a_window_a_member_misses_is_put_off_once_and_then_dropped() -> None:
    # Scenario 4: the doer is in the cells for something else on the night.
    document = _apply(_planned(), [c.OtherActCommitted(act=_act(act_id="act:old")),
                                   c.OtherDoerMoved(act_id="act:old", npc_id=TOMAS, state="held", place_id=SQUARE,
                                                    until=30, day=1)])
    first = window.settle(_sim(document), "undertaking:1:0", 2 * DAY + 22 * 60, since=2 * DAY)
    [put_off] = first
    assert isinstance(put_off, c.PlanChanged) and put_off.window["put_off"] == 1
    document = _apply(document, first)
    second = window.settle(_sim(document), "undertaking:1:0", 4 * DAY + 22 * 60, since=4 * DAY)
    assert [type(change) for change in second] == [c.UndertakingSettled, c.UndertakingEnded]
    assert second[0].result == "dropped" and second[0].cause == {"missed": TOMAS}


def test_a_quest_that_comes_to_need_a_member_puts_the_window_off(monkeypatch) -> None:
    from app.apps.rpg.rules import direction

    monkeypatch.setattr(direction, "protected", lambda *_, **__: {TOMAS})
    [put_off] = window.settle(_sim(_planned()), "undertaking:1:0", 2 * DAY + 22 * 60, since=2 * DAY)
    assert isinstance(put_off, c.PlanChanged) and put_off.window["from"] == 4 * DAY + 22 * 60


def test_the_hero_standing_there_puts_it_off_to_the_window_s_end() -> None:
    document = _planned(place=SQUARE)
    document["simulation_state"]["player_state"]["location_id"] = SQUARE
    [waiting] = window.settle(_sim(document), "undertaking:1:0", 2 * DAY + 22 * 60, since=2 * DAY)
    assert waiting.window["waiting"] is True
    document = _apply(document, [waiting])
    assert window.due(_sim(document), 2 * DAY, 3 * DAY) == [(2 * DAY + 22 * 60 + 119, "undertaking:1:0")]


def test_with_crime_among_people_off_one_not_yet_done_is_dropped_and_one_done_runs_its_course() -> None:
    # Scenarios 25 and 50.
    document = _planned()
    document["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})[
        "crime_among_people"] = "off"
    from app.apps.rpg.rules.undertakings import day as days

    dropped = days.settle_day(_sim(document), 1)
    assert [type(change) for change in dropped] == [c.UndertakingSettled, c.UndertakingEnded]
    assert dropped[0].result == "dropped"
    kept = _apply(_document(), [c.OtherActCommitted(act=_act(seen=[{"npc_id": ORIK, "decision": "quiet", "due": 0,
                                                                     "knows": {TOMAS: "name"}}]))])
    kept["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})[
        "crime_among_people"] = "off"
    assert others.watch_day(_sim(kept), 3)  # the watch still looks


def test_another_s_crime_leaves_the_hero_s_record_and_count_of_the_past_alone() -> None:
    # Scenario 28: the hero's first theft after another's is still the hero's first.
    from app.apps.rpg.foundation.state import law_book

    before = copy.deepcopy(_sim(_document()).get("law") or {})
    after = _sim(_apply(_document(), [c.OtherActCommitted(act=_act())]))["law"]
    for part in (law_book.ACTS, law_book.CASES, law_book.HISTORY):
        assert after.get(part) == before.get(part)


def test_a_burglary_far_off_is_judged_by_its_own_place_s_dark_and_weather() -> None:
    # Scenario 32.
    simulation = _sim(_document())
    minute = 2 * DAY + 2 * 60
    context = scene.other_scene(simulation, doer=TOMAS, doers=[TOMAS], place=GUILD, minute=minute)
    assert context.cover == notice.cover(simulation, GUILD, minute) and context.minute == minute
    assert context.law_id == "faction:faction:meridian-crown" and TOMAS not in context.present.awake


def test_others_keeps_sixty_acts_and_folds_the_oldest_done_into_its_count() -> None:
    section: dict = {}
    for n in range(others_book.MOST + 1):
        row = {**_act(act_id=f"act:{n:03}", minute=n), "state": "closed"}
        section = others_book.apply(section, c.OtherActCommitted(act=row))
    kept = section[others_book.OTHERS]
    assert len(kept[others_book.ACTS]) == others_book.MOST and "act:000" not in kept[others_book.ACTS]
    assert kept[others_book.PAST] == {"faction:faction:meridian-crown": 1}


def test_a_turn_s_report_leaves_out_other_people_s_crimes_and_a_box_they_opened() -> None:
    hero = c.StrongboxTaken(place_id=GUILD, coins=5)
    theirs = [c.OtherActCommitted(act=_act()), c.OtherActMoved(act_id="act:a", state="reported"),
              c.OtherDoerMoved(act_id="act:a", npc_id=TOMAS, state="charged"), c.StrongboxTaken(place_id=GUILD,
                                                                                               others=True),
              c.StrongboxRolled(place_id=GUILD, others=True), c.PlanChanged(undertaking_id="u", window={}),
              c.MemberChanged(undertaking_id="u", npc_id=ORIK, day=1)]
    assert view.reported([*theirs, hero], before=None, after=None) == [hero]


def test_a_case_with_nothing_to_find_closes_after_its_days_and_folds_into_the_count() -> None:
    # Scenario 3.
    document = _apply(_document(), [c.OtherActCommitted(act=_act())])
    assert not [change for change in others.watch_day(_sim(document), 2 + others.CLOSE_DAYS - 1)
                if isinstance(change, c.OtherActMoved) and change.state == "closed"]
    [closed] = others.watch_day(_sim(document), 2 + others.CLOSE_DAYS)
    assert closed.state == "closed"
    assert others.acts(_sim(_apply(document, [closed])))["act:a"]["state"] == "closed"


def test_a_turn_over_a_burglary_sends_neither_the_act_nor_the_plan_nor_the_box_s_haul(monkeypatch) -> None:
    import json

    from app.apps.rpg.narration.presentation.turn_outcome import build_turn_outcome
    from app.apps.rpg.session.turn.run import _reported

    monkeypatch.setattr(others, "_band", lambda *_, **__: ("success", 15))
    before = _planned()
    for npc in (MIRI, ORIK):
        before["simulation_state"]["npc_index"].setdefault(npc, {})["location_id"] = GROVE
    changes, _, _ = world_tick(before, minutes=5 * DAY, turn_key="t")
    after = _apply(before, changes)
    [act] = [change.act for change in changes if isinstance(change, c.OtherActCommitted)]
    result = {"turn_pipeline": {"kind": "world_tick", "mechanic": "world_tick", "changes": _reported(changes)}}
    sent = json.dumps(build_turn_outcome(result, before=before, after=after, kind="world_tick").model_dump(mode="json"))
    for secret in (act["id"], "undertaking:1:0", "pot:", "strongbox_taken", "other_act", "other_doer", "plan_changed"):
        assert secret not in sent, secret

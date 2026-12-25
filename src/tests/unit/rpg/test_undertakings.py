"""What the world's people are up to, step 1 (docs/rpg/design/undertakings.md, sections 3 to 6, 13, 14 and 16): the
section and its book, troubles, bents, the choice, steps and reservations, pots, a venture's stall, the setting, and
what leaves the server."""
from __future__ import annotations

import copy
import json

import pytest

from app.apps.rpg.foundation.state import coin_book as book
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.changes import CHANGE_TYPES
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from app.apps.rpg.rules import meeting_places, routines
from app.apps.rpg.rules.dialogue import profiles
from app.apps.rpg.rules.economy import market_trade, ventures
from app.apps.rpg.rules.occupation import role_of
from app.apps.rpg.rules.undertakings import bent, choose, steps, troubles, view
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings.kinds import venture
from app.apps.rpg.rules.undertakings.people import never_picked
from app.apps.rpg.session.turn.world_tick import world_tick
from tests.unit.rpg.test_occupation import ELARA, INN, ORIK, SQUARE, TOMAS, _town
from tests.unit.rpg.test_story_quests import _document, _sim

DAY = 1440
LIORA = ELARA  # the fixture's stallholder stand-in sells; Seraphine does not
SERAPHINE = "npc:seraphine-valecourt"


def _apply(document: dict, changes: list) -> dict:
    return reduce(document, list(changes))[0]


def _days(document: dict, count: int) -> tuple[dict, list]:
    every = []
    for day in range(count):
        changes, _, _ = world_tick(document, minutes=DAY, turn_key=f"t{day}")
        document = _apply(document, changes)
        every += changes
    return document, every


def _balanced(document: dict) -> bool:
    simulation = _sim(document)
    from app.apps.rpg.rules.economy.trade import purse

    return book.balanced(market_trade.book_of(simulation), purse(simulation))


def _trouble(who: str = SERAPHINE, kind: str = "short", day: int = 1, **extra) -> dict:
    return {"id": f"trouble:{day}:{who}:0", "who": who, "kind": kind, "sum": 40, "cause": {"from": "ordinary"},
            "since": day, **extra}


def _undertaking(who: str = SERAPHINE, trouble: str = "trouble:1:npc:seraphine-valecourt:0", **extra) -> dict:
    return {"id": "undertaking:2:0", "kind": "venture", "settlement": SQUARE, "since": 2,
            "members": [{"npc_id": who, "role": "leader"}], "why": {"trouble": trouble},
            "aim": {"trade": "food", "deals": ["goods:food"], "market": SQUARE, "place": SQUARE, "sum": 30},
            "steps": [{"step": "s1", "does": "find_place", "who": who, "at": SQUARE, "from": 3 * DAY + 18 * 60,
                       "to": 3 * DAY + 19 * 60}], "pot": "pot:undertaking:2:0", **extra}


# -- the book -----------------------------------------------------------------------------------------------------------

def test_a_trouble_says_what_it_came_from_and_two_debts_are_two_troubles() -> None:
    document = _document()
    with pytest.raises(ChangeRejected):
        _apply(document, [c.TroubleBegan(trouble={**_trouble(), "cause": {}})])
    one = _apply(document, [c.TroubleBegan(trouble=_trouble(kind="owes", about=ORIK)),
                            c.TroubleBegan(trouble={**_trouble(kind="owes", about=TOMAS), "id": "trouble:1:x:1"})])
    # Scenario 36: paying one settles that debt and leaves the other.
    paid = _apply(one, [c.TroubleSettled(trouble_id="trouble:1:x:1", how="paid", day=4)])
    assert [row["id"] for row in troubles.open_of(_sim(paid))] == ["trouble:1:npc:seraphine-valecourt:0"]
    assert troubles.troubles(_sim(paid))["trouble:1:x:1"]["settled"] == {"how": "paid", "day": 4}


def test_an_undertaking_opens_its_pot_and_cannot_end_while_coin_is_in_it() -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=_trouble())])
    begun = _apply(document, [c.UndertakingBegan(undertaking=_undertaking())])
    assert "pot:undertaking:2:0" in market_trade.book_of(_sim(begun))[book.POTS]
    assert troubles.troubles(_sim(begun))["trouble:1:npc:seraphine-valecourt:0"]["answering"] == "undertaking:2:0"
    with pytest.raises(ChangeRejected):  # one undertaking a person at a time
        _apply(begun, [c.UndertakingBegan(undertaking={**_undertaking(), "id": "undertaking:2:1"})])
    with pytest.raises(ChangeRejected):  # never the hero among the members
        _apply(document, [c.UndertakingBegan(undertaking=_undertaking(members=[{"npc_id": "hero", "role": "leader"}]))])
    households = book.households_of(SQUARE)
    saved = _apply(begun, [c.StepTaken(undertaking_id="undertaking:2:0", step_id="s1", state="done", minute=4000,
                                       coins=7, from_account=households)])
    over = _apply(saved, [c.UndertakingSettled(undertaking_id="undertaking:2:0", result="failed", cause={"step": "s1"},
                                               day=5)])
    with pytest.raises(ChangeRejected):  # coin sent to an account the book doesn't know would be destroyed
        _apply(over, [c.UndertakingEnded(undertaking_id="undertaking:2:0", day=5)])
    back = _apply(over, [c.MarketGoodsMoved(transfers=[{"from": "pot:undertaking:2:0", "to": households, "amount": 7}]),
                         c.UndertakingEnded(undertaking_id="undertaking:2:0", day=5)])
    section = _sim(back)["undertakings"]
    assert not section["live"] and section["ended"][-1]["id"] == "undertaking:2:0"
    assert section["rested"] == {SERAPHINE: 5} and section["places"][SQUARE]["ended"] == {"venture": 5}
    trouble = section["troubles"]["trouble:1:npc:seraphine-valecourt:0"]
    assert (trouble["state"], trouble["tried"], trouble["counted_from"]) == ("open", ["venture"], 5)
    assert "pot:undertaking:2:0" not in market_trade.book_of(_sim(back))[book.POTS] and _balanced(back)
    with pytest.raises(ChangeRejected):  # an id is never used twice
        _apply(back, [c.TroubleSettled(trouble_id="trouble:1:npc:seraphine-valecourt:0", how="lapsed", day=6),
                      c.TroubleBegan(trouble=_trouble(day=6)),
                      c.UndertakingBegan(undertaking=_undertaking(trouble="trouble:6:npc:seraphine-valecourt:0"))])


# -- bents (Q-695) ------------------------------------------------------------------------------------------------------

def test_a_bent_is_the_same_every_time_and_counts_only_once_it_has_decided_something() -> None:
    simulation = _sim(_document())
    first, again = bent.bent_of(simulation, SERAPHINE), bent.bent_of(copy.deepcopy(simulation), SERAPHINE)
    assert first == again and all(1 <= value <= 5 for value in first.temperament.values())
    assert profiles.profile_of(simulation, SERAPHINE).temperament == {trait: 3 for trait in profiles.TRAITS}
    kept = _sim(_apply(_document(), [c.CharacterKept(npc_ids=(SERAPHINE,))]))
    shown = profiles.profile_of(kept, SERAPHINE)
    assert shown.temperament == first.temperament and not shown.known  # still not written, so a profile is still made


def test_a_profile_that_comes_in_later_takes_the_kept_bents_numbers_and_leaning() -> None:
    # Scenario 26: their character here has the same five numbers as the bent that decided what they did.
    document = _apply(_document(), [c.CharacterKept(npc_ids=(SERAPHINE,))])
    found = bent.bent_of(_sim(document), SERAPHINE)
    raw = {"temperament": {trait: 1 for trait in profiles.TRAITS}, "bio": "A careful woman.",
           "leanings": {"mercy": "for"}}
    folded = profiles.fold_person_profile(document, {"npc_id": SERAPHINE, "profile": raw})
    after = _apply(document, folded.changes)
    shown = profiles.profile_of(_sim(after), SERAPHINE)
    assert shown.temperament == found.temperament and shown.known
    if found.leaning:
        assert shown.leanings[0] == found.leaning


# -- troubles (Q-693) ---------------------------------------------------------------------------------------------------

def test_ordinary_life_gives_at_most_one_trouble_a_week_beginning_that_day() -> None:
    simulation = _sim(_document())
    people = [SERAPHINE, ORIK, TOMAS]
    week = market_trade.week(simulation)
    found = [troubles.ordinary(simulation, day, SQUARE, people, fit=set(people)) for day in range(0, 20 * week)]
    assert all(not rows for day, rows in enumerate(found) if day % week)
    made = [rows[0].trouble for rows in found if rows]
    assert 4 <= len(made) <= 16  # one week in two, about
    for trouble in made:
        assert trouble["kind"] in ("owes", "short", "wants_out") and trouble["cause"] == {"from": "ordinary"}
        assert trouble["since"] == int(trouble["id"].split(":")[1])  # it begins that day
        if trouble["kind"] == "owes":
            assert trouble["about"] in people and trouble["about"] != trouble["who"]
            assert 3 * meeting_meal(simulation) <= trouble["sum"] <= 10 * meeting_meal(simulation)


def meeting_meal(simulation: dict) -> int:
    from app.apps.rpg.rules.crime.law import meal

    return meal(simulation)


def test_a_debt_nobody_pays_lapses_after_sixty_days_and_no_coin_moves() -> None:
    # Scenario 51: nobody says it was repaid.
    document = _apply(_document(), [c.TroubleBegan(trouble=_trouble(kind="owes", about=ORIK))])
    assert troubles.lapses(_sim(document), 60) == []
    assert troubles.lapses(_sim(document), 61) == [c.TroubleSettled(trouble_id="trouble:1:npc:seraphine-valecourt:0",
                                                                    how="lapsed", day=61)]
    answered = _apply(document, [c.UndertakingBegan(undertaking=_undertaking())])
    assert troubles.lapses(_sim(answered), 90) == []  # not while an undertaking answers it
    wronged = _apply(_document(), [c.TroubleBegan(trouble=_trouble(kind="wronged"))])
    assert troubles.lapses(_sim(wronged), 100) == [] and troubles.lapses(_sim(wronged), 121)


# -- who is never picked, and the choice --------------------------------------------------------------------------------

def test_who_is_never_picked() -> None:
    document = _document()
    people = _sim(document)["world_model"]["npcs"]
    people[ORIK]["age_band"] = "child"
    people[TOMAS]["settled"] = True
    people[SERAPHINE]["dead"] = True
    joined = _apply(document, [c.CompanionJoined(npc_id="npc:elyra-moonroot", name="Elyra")])
    never = never_picked(_sim(joined), lawless=False)
    assert {ORIK, TOMAS, SERAPHINE, "npc:elyra-moonroot"} <= never


def test_with_the_setting_off_nothing_starts() -> None:
    document = _apply(_document(), [c.SettlementWoke(settlement=SQUARE, day=0), c.TroubleBegan(trouble=_trouble())])
    _sim(document).setdefault("campaign_rules", {})["settings"] = {"undertakings": "off"}
    assert all(choose.choose(_sim(document), day, {SQUARE: [SERAPHINE]}) == [] for day in range(1, 60))


def test_an_active_settlement_has_no_past_made_up_for_it() -> None:
    # Scenario 24: arriving in a new town, nothing is under way and its first can begin the next day at the earliest.
    document = _apply(_document(), [c.SettlementWoke(settlement=SQUARE, day=5),
                                    c.TroubleBegan(trouble=_trouble(day=5))])
    _sim(document).setdefault("campaign_rules", {})["settings"] = {"undertakings": "busy"}
    assert choose.choose(_sim(document), 5, {SQUARE: [SERAPHINE]}) == []
    started = [day for day in range(6, 80) if choose.choose(_sim(document), day, {SQUARE: [SERAPHINE]})]
    assert started  # one in five days at Busy: some day soon
    first = choose.choose(_sim(document), started[0], {SQUARE: [SERAPHINE]})
    assert [change.type for change in first] == ["undertaking_began", "character_kept"]
    record = first[0].undertaking
    assert record["kind"] == "venture" and record["why"] == {"trouble": "trouble:5:npc:seraphine-valecourt:0"}
    assert [step["does"] for step in record["steps"]] == ["find_place", "raise_sum", "get_tool"]


def test_someone_resting_or_who_already_sells_starts_nothing() -> None:
    document = _apply(_document(), [c.SettlementWoke(settlement=SQUARE, day=0), c.TroubleBegan(trouble=_trouble())])
    simulation = _sim(document)
    simulation["undertakings"]["rested"] = {SERAPHINE: 10}
    simulation.setdefault("campaign_rules", {})["settings"] = {"undertakings": "busy"}
    assert all(not choose.choose(simulation, day, {SQUARE: [SERAPHINE]}) for day in range(11, 40))
    simulation["undertakings"]["rested"] = {}
    simulation["world_model"].setdefault("providers", {})[SERAPHINE] = {"provider_id": SERAPHINE,
                                                                         "location_id": SQUARE}
    assert venture.means(simulation, SERAPHINE, SQUARE) == []


# -- steps, reservations and meetings -----------------------------------------------------------------------------------

def test_a_step_falls_in_the_first_free_hour_after_work_and_holds_them_with_an_innocent_activity() -> None:
    # Scenario 47: Elara's stall is her work and her supper isn't: her step is at seven in the evening, not at noon.
    simulation = _sim(_town())
    planned = steps.plan(simulation, ELARA, SQUARE, 3, SQUARE)
    assert planned["from"] == 3 * DAY + 19 * 60 and planned["to"] == planned["from"] + 60
    assert planned["way"] == {"there": meeting_places.way(simulation, INN, SQUARE), "back": 0} or \
        planned["way"]["there"] <= F.MEETING_REACH


def test_a_reservation_ranks_below_the_cells_and_a_missed_step_is_planned_once_more() -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=_trouble())])
    begun = _apply(document, [c.UndertakingBegan(undertaking=_undertaking())])
    simulation = _sim(begun)
    minute = 3 * DAY + 18 * 60 + 30
    where = routines.whereabouts(simulation, minute, since=3 * DAY)[SERAPHINE]
    assert where.location_id == SQUARE and where.activity in steps.INNOCENT  # never what they are doing
    step = simulation["undertakings"]["live"]["undertaking:2:0"]["steps"][0]
    assert steps.take(simulation, "undertaking:2:0", step, since=3 * DAY)[0].state == "done"
    # Scenario 46: one of them is in the cells at the hour: it is missed, and planned once more.
    simulation["law"] = {**simulation.get("law", {}), "delivered": {SERAPHINE: {"alive": True, "place_id": INN}}}
    missed = steps.take(simulation, "undertaking:2:0", step, since=3 * DAY)
    assert [change.type for change in missed] == ["step_taken", "step_planned"] and missed[0].state == "missed"
    assert missed[1].step["tries"] == 2 and missed[1].step["from"] > step["from"]
    again = {**step, "tries": 2}
    assert steps.take(simulation, "undertaking:2:0", again, since=3 * DAY)[0].state == "failed"


def test_a_way_of_ten_minutes_or_more_is_spent_on_the_road() -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=_trouble())])
    held = _undertaking()
    held["steps"][0]["way"] = {"there": 20, "back": 5}
    simulation = _sim(_apply(document, [c.UndertakingBegan(undertaking=held)]))
    start = held["steps"][0]["from"]
    assert steps.reserved_at(simulation, start - 10)[SERAPHINE].location_id == ""  # on the road, at no place
    assert steps.reserved_at(simulation, start - 10)[SERAPHINE].activity == steps.ON_THE_ROAD
    assert steps.reserved_at(simulation, start + 62)[SERAPHINE].location_id == SQUARE  # a short way back
    assert SERAPHINE not in steps.reserved_at(simulation, start + 70)


def test_a_place_to_meet_is_one_in_reach() -> None:
    simulation = _sim(_document())
    assert meeting_places.way(simulation, SQUARE, SQUARE) == 0
    assert meeting_places.in_reach(simulation, SQUARE, [SQUARE, SQUARE])
    assert meeting_places.anchor_of(simulation, SQUARE) == SQUARE


# -- a venture, end to end (scenario 6) ---------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def lived() -> tuple[dict, list]:
    document = _document()
    _sim(document).setdefault("campaign_rules", {})["settings"] = {"undertakings": "busy"}
    return _days(document, 60)


def test_a_cook_opens_a_stall_nobody_scripted(lived) -> None:
    document, changes = lived
    simulation = _sim(document)
    opened = [change for change in changes if change.type == "venture_opened"]
    assert opened, "nobody opened a stall in sixty days"
    keeper = opened[0].holder_id
    assert _balanced(document)  # nothing made or lost
    assert role_of(simulation, keeper) == "stallkeeper"
    row = market_trade.book_of(simulation)[book.HOLDERS][keeper]
    assert row["profile"]["margin_k"] == F.VENTURE_MARGIN_K and row["profile"]["owner"] == book.households_of(SQUARE)
    assert simulation["world_model"]["providers"][keeper]["location_id"] == SQUARE
    # its keeper stands there in its hours, and the market's day runs it
    noon = (routines.clock(simulation) // DAY) * DAY + 12 * 60
    assert routines.whereabouts(simulation, noon, since=noon - 600)[keeper].location_id == SQUARE
    began = next(change for change in changes if change.type == "undertaking_began"
                 and change.undertaking["members"][0]["npc_id"] == keeper)
    trouble = troubles.troubles(simulation)[began.undertaking["why"]["trouble"]]
    assert trouble["kind"] in venture.ANSWERS


def test_the_same_campaign_replays_the_same() -> None:
    document = _document()
    _sim(document).setdefault("campaign_rules", {})["settings"] = {"undertakings": "busy"}
    once, _ = _days(copy.deepcopy(document), 25)
    twice, _ = _days(copy.deepcopy(document), 25)
    assert _sim(once)["undertakings"] == _sim(twice)["undertakings"]


def test_a_venture_short_of_its_sum_does_not_open_and_gives_back_what_it_raised() -> None:
    document = _apply(_document(), [c.TroubleBegan(trouble=_trouble())])
    held = _undertaking(steps=[{"step": "s2", "does": "raise_sum", "who": SERAPHINE, "from": 3 * DAY,
                                "to": 5 * DAY, "state": "under_way"}])
    held["aim"]["sum"] = 10 ** 9
    begun = _apply(document, [c.UndertakingBegan(undertaking=held)])
    raised = venture.raised(_sim(begun), _sim(begun)["undertakings"]["live"]["undertaking:2:0"], 3)
    begun = _apply(begun, raised)
    failed = venture.raised(_sim(begun), _sim(begun)["undertakings"]["live"]["undertaking:2:0"], 5)
    assert failed[0].state == "failed"
    begun = _apply(begun, failed)
    ending = venture.settled(_sim(begun), _sim(begun)["undertakings"]["live"]["undertaking:2:0"], 5)
    assert [change.type for change in ending] == ["undertaking_settled", "market_goods_moved", "undertaking_ended"]
    after = _apply(begun, ending)
    assert not _sim(after)["undertakings"]["live"] and _balanced(after)


def test_saving_is_capped_at_a_hundredth_of_the_households_cash_a_day() -> None:
    simulation = _sim(_document())
    cash = book.cash_of(market_trade.book_of(simulation), book.households_of(SQUARE))
    assert venture.saved(simulation, SQUARE, 10 ** 9) == cash // F.SAVING_SHARE
    market_trade.book_of(simulation)[book.HOUSEHOLDS][book.households_of(SQUARE)][book.CASH] = 0
    assert venture.saved(simulation, SQUARE, 10) == 0  # nothing while they hold less than half of what they had


def test_a_stall_that_cannot_pay_closes_sells_off_and_its_keeper_has_their_old_day_back(lived) -> None:
    document, changes = lived
    keeper = next(change.holder_id for change in changes if change.type == "venture_opened")
    simulation = copy.deepcopy(_sim(document))
    row = market_trade.book_of(simulation)[book.HOLDERS][keeper]
    opened = row["profile"]["opened"]
    row["upkeep_owed"] = F.VENTURE_OWED_DAYS * row["profile"]["upkeep_day"]
    closing = ventures.look(simulation, opened + F.VENTURE_LOOK_DAYS)
    assert [change.type for change in closing] == ["venture_closed", "work_changed"]
    assert closing[1].row is None
    after = _apply({**document, "simulation_state": simulation}, closing)
    assert role_of(_sim(after), keeper) != "stallkeeper"
    row = market_trade.book_of(_sim(after))[book.HOLDERS][keeper]
    for counts in row.get(book.COUNTS, {}).values():
        for key in counts:
            counts[key] = 0
    final = ventures.look(_sim(after), opened + F.VENTURE_LOOK_DAYS + 1)
    assert final == [c.VentureClosed(holder_id=keeper, final=True)]
    gone = _apply(after, final)
    assert keeper not in _sim(gone)["world_model"]["providers"] and _balanced(gone)
    assert keeper not in market_trade.book_of(_sim(gone))[book.HOLDERS]


# -- what leaves the server ---------------------------------------------------------------------------------------------

PLAN_TYPES = {"trouble_began", "trouble_settled", "trouble_eased", "road_watched", "undertaking_began", "step_planned", "step_taken",
              "undertaking_settled", "undertaking_ended", "settlement_woke", "character_kept", "venture_opened",
              "venture_closed", "work_changed", "plan_changed", "member_changed", "other_act_committed",
              "other_act_moved", "other_doer_moved", "undertaking_learned", "hero_part_changed", "doubt_raised",
              "doubt_answered", "doubt_acted", "window_opened"}
SENT_TYPES = {"undertaking_learned", "hero_part_changed", "aspiration_learned"}  # the hero has them


def test_every_change_this_plan_adds_has_a_rule_for_the_report() -> None:
    ruled = {kind.model_fields["type"].default for kind in (*view.HIDDEN, *view.SENT)}
    assert PLAN_TYPES <= set(CHANGE_TYPES) and PLAN_TYPES <= ruled
    assert {kind.model_fields["type"].default for kind in view.SENT} == SENT_TYPES


def test_the_report_leaves_out_the_world_s_doings_and_tells_the_time_once(lived) -> None:
    document, changes = lived
    before = _document()
    shown = view.reported(changes, before=before, after=document)
    assert not {change.type for change in shown} & (PLAN_TYPES - SENT_TYPES)
    assert [change.type for change in shown].count("world_ticked") == 1
    ticked = next(change for change in shown if change.type == "world_ticked")
    assert ticked.summary["minutes"] == 60 * DAY
    for change in shown:
        if change.type == "market_goods_moved":
            assert not any(str(row.get(side, "")).startswith("pot:") for row in change.transfers
                           for side in ("from", "to"))


def test_a_turn_s_outcome_carries_no_undertaking_the_hero_knows_nothing_of(lived) -> None:
    from app.apps.rpg.narration.presentation.turn_outcome import build_turn_outcome
    from app.apps.rpg.session.turn.run import _reported

    document, _ = lived
    live = _sim(document)["undertakings"]
    _sim(document).setdefault("campaign_rules", {})["settings"] = {"undertakings": "busy"}
    later, changes = _days(copy.deepcopy(document), 20)
    secrets = {*live.get("live", {}), *live.get("troubles", {}), *_sim(later)["undertakings"].get("live", {}),
               *_sim(later)["undertakings"].get("troubles", {})}
    assert secrets, "the payload test needs something under way"
    result = {"turn_pipeline": {"kind": "world_tick", "mechanic": "world_tick", "changes": _reported(changes)}}
    outcome = build_turn_outcome(result, before=document, after=later, kind="world_tick")
    sent = json.dumps(outcome.model_dump(mode="json"))
    assert not [secret for secret in secrets if secret in sent]
    assert "pot:" not in sent and "undertakings" not in outcome.presentation.changed_sections
    for reason in ("wants_out", "raise_sum", "find_place", "get_tool"):
        assert reason not in sent


def test_where_people_went_is_reported_only_around_the_hero() -> None:
    document = _document()
    here = routines.hero_location(_sim(document))
    moved = c.WhereaboutsChanged(people=(c.PersonWhereabouts(npc_id=SERAPHINE, location_id=here, activity="x"),
                                         c.PersonWhereabouts(npc_id=ORIK, location_id="location:far", activity="y")))
    shown = view.reported([moved], before=document, after=document)
    assert [row.npc_id for row in shown[0].people] == [SERAPHINE]


def test_the_hero_hears_of_a_new_stall_as_news_that_names_only_its_keeper(lived) -> None:
    # Step 1: until the hero can overhear plans (step 3), word and finding it there are how they learn of it.
    from app.apps.rpg.rules.word.world import stall_word

    document, changes = lived
    opened = next(change for change in changes if change.type == "venture_opened")
    word = stall_word(_sim(document), [opened])
    assert [change.type for change in word] == ["word_made"]
    told = json.dumps(word[0].model_dump(mode="json"))
    assert "opened a stall at the market" in told and opened.undertaking_id not in told and "trouble" not in told
    assert stall_word(_sim(document), [opened], pending=word) == []  # one occurrence, one word


def test_the_section_stays_under_sixty_kilobytes_with_every_part_full() -> None:
    # Section 14: troubles at most 60 open, 12 live and the last 20 ended; rows as the book keeps them.
    from app.apps.rpg.foundation.state import undertakings_book as U

    person = SERAPHINE  # as long as the shipped worlds' ids run
    raw = _undertaking(who=person)
    raw["steps"] = [{**raw["steps"][0], "step": f"s{n}", "does": "recruit", "with": "npc:captain-rhea-sunward",
                     "seen_by": [ORIK, TOMAS], "gave": {"finding": "person", "id": "npc:captain-rhea-sunward"},
                     "way": {"there": 20, "back": 20}, "needs": {"sum": 400}, "tries": 2} for n in range(4)]
    record = {**U._undertaking(raw, 2), "end": {"result": "worked", "cause": {"step": "s3"}, "day": 9}}
    open_row = U._trouble(_trouble(who=person, kind="owes", about="npc:captain-rhea-sunward"))
    settled = {**{key: value for key, value in open_row.items() if key != "counted_from"}, "state": "settled",
               "tried": ["venture", "burgle"], "settled": {"how": "lapsed", "day": 61}}
    section = {
        "troubles": {**{f"trouble:{n}:{person}:{n}": {**open_row, "id": f"trouble:{n}:{person}:{n}"}
                        for n in range(U.TROUBLES_OPEN)},
                     **{f"trouble:{n}:{person}:s": {**settled, "id": f"trouble:{n}:{person}:s"}
                        for n in range(U.TROUBLES_SETTLED_KEPT)}},
        "live": {f"undertaking:{n}:{n}": {**record, "id": f"undertaking:{n}:{n}"} for n in range(U.LIVE_MOST)},
        "ended": [{**{key: record[key] for key in U.ENDED_FIELDS if key in record}, "members": [person, person],
                   "id": f"undertaking:{n}:x", "ended": n} for n in range(U.ENDED_KEPT)],
        "rested": {f"{person}-{n}": n for n in range(100)},  # a hundred resting at once
        "bents": [f"{person}-{n}" for n in range(U.BENTS_MOST)],
        "places": {f"location:settlement-{n}": {"since": n, "ended": {"venture": n, "burgle": n}} for n in range(20)},
        "made": 10 ** 6,
    }
    size = len(json.dumps(section, separators=(",", ":")))
    assert size < 60_000, size


def test_a_load_sends_nothing_of_what_the_world_s_people_are_up_to(lived) -> None:
    from app.apps.rpg.edge.api.payloads.player_view import player_session_view

    document, _ = lived
    later, _ = _days(copy.deepcopy(document), 10)
    section = _sim(later)["undertakings"]
    secrets = {*section.get("live", {}), *section.get("troubles", {})}
    sent = json.dumps(player_session_view(later), default=str)
    assert '"undertakings"' not in sent and '"jobs"' not in sent
    assert not [secret for secret in secrets if secret in sent]

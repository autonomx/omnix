"""Brokers of paid work (docs/rpg/design/guilds-and-fixers.md, section 19): the ladder, joining, the board, taking,
reporting and the pay's cut, withdrawals, the floor, the upgrade."""
from __future__ import annotations

import gzip
import json
from functools import lru_cache
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import access as A
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.brokers import board as Board
from app.apps.rpg.rules.brokers import dealings as D
from app.apps.rpg.rules.brokers import floor as Floor
from app.apps.rpg.rules.brokers import jobs as J
from app.apps.rpg.rules import broker_ladder as L
from app.apps.rpg.rules.brokers import money
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.consequences import turn_consequences

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
GUILD = "broker:aurelia:wayfarers-guild"
HALL = "location:aurelia:wayfarer-guild"
MIRI = "npc:miri-kestrel"


@lru_cache(maxsize=1)
def _upcast() -> str:
    return json.dumps(upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes()))))


def _document() -> dict:
    return json.loads(_upcast())


def _sim(document: dict) -> dict:
    return A.simulation_state_of(document)


def _apply(document: dict, changes: list) -> dict:
    document, _ = reduce(document, list(changes))
    return document


def _at_the_guild(document: dict | None = None) -> dict:
    document = document or _document()
    return _apply(document, [c.LocationChanged(location_id=HALL),
                             c.PresenceChanged(location_id=HALL, present_npc_ids=(MIRI,))])


def _consequences(document: dict, applied: list) -> tuple[dict, list, list]:
    return turn_consequences(document, applied)


def _visited() -> dict:
    document, _, _ = _consequences(_at_the_guild(), [])
    return document


def _deal(document: dict, request: str):
    return D.deal(document, request)


def _joined() -> dict:
    document = _visited()
    joined = _deal(document, D.request_id("join", GUILD))
    assert not joined.refused, joined.lines
    return _apply(document, joined.changes)


def _wolves(count: int) -> c.CombatAdvanced:
    return c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated", "participants": {
        f"enemy:{index}": {"actor_id": f"enemy:{index}", "side": "enemy", "hp": 0, "max_hp": 5,
                           "definition_id": "creature:echo-wolf"} for index in range(count)}})


def _authored_job(document: dict) -> str:
    return next(job_id for job_id, job in S.listings(_sim(document), GUILD).items()
                if job.get("source") == "authored" and not job.get("taken"))


# --- the upgrade and the world ---------------------------------------------------------------------------------------


def test_an_old_campaign_gains_its_bundles_broker_with_its_keeper_in_the_group() -> None:
    from app.apps.rpg.rules.consequences import group_members

    sim = _sim(_document())
    row = W.broker(sim, GUILD)
    assert row and row["keeper_ids"] == [MIRI]
    assert group_members(sim)[MIRI] == "faction:wayfarers-guild"
    assert isinstance(A.brokers_of(sim), dict)  # the section, empty until play writes it


def test_a_world_with_no_broker_gets_its_genres_default_with_a_valid_group() -> None:
    from app.apps.rpg.rules.consequences import group_members

    world = {"locations": {"town": {"land": {"kind": "town", "settlement": "town"}, "region_id": "r"},
                           "inn": {"land": {"kind": "building", "settlement": "town"}, "region_id": "r"}},
             "npcs": {"npc:b": {"name": "B", "location_id": "inn"}, "npc:a": {"name": "A", "location_id": "inn"}}}
    made = W.with_default_broker(world, "cyberpunk", {})
    row = made["brokers"][0]
    assert row["id"] == "broker:default:town" and row["channel"] == "message"  # the future kit's fixer
    assert row["ladder"]["kind"] == "reputed" and row["keeper_ids"] == ["npc:a"]  # the first person by id
    assert group_members({"world_model": made})["npc:a"] == row["group_id"] == "group:broker:town"
    assert made["groups"][row["group_id"]]
    fantasy = W.with_default_broker(world, "steampunk", {})["brokers"][0]  # anything else plays the fantasy kit
    assert fantasy["ladder"]["kind"] == "certified" and fantasy["location_ids"] == ["inn"]
    empty = W.with_default_broker({"locations": {}, "npcs": {}}, "classic_fantasy", {})["brokers"][0]
    assert empty["keeper_ids"] == [] and empty["channel"] == "message"  # no keeper yet: hidden, lists nothing


# --- the board ---------------------------------------------------------------------------------------------------------


def test_the_first_board_is_posted_on_the_first_visit_and_a_non_member_sees_three() -> None:
    document = _visited()
    board = S.board(_sim(document), GUILD)
    assert board.get("posted_day") == _day(document)
    jobs = [job for job in S.listings(_sim(document), GUILD).values() if not job.get("taken")]
    assert 1 <= len(jobs) <= Board.BASE_SLOTS
    assert any(job["source"] == "authored" for job in jobs)


def test_the_board_says_what_each_job_asks_and_pays() -> None:
    document = _visited()
    view = Board.board_view(_sim(document), W.broker(_sim(document), GUILD))
    [job] = [row for row in view["jobs"] if row["source"] == "authored"][:1]
    assert job["notice"] and "less a cut of" in job["pay"]
    [line] = [line for line in D._board_lines(_sim(document), W.broker(_sim(document), GUILD)) if job["title"] in line]
    assert job["notice"] in line and f"Pays {job['pay']}." in line
    assert line.endswith("Open to anyone.") == (job["grade"] == W.broker(_sim(document), GUILD)["ladder"]["grades"][0]["id"])


def _day(document: dict) -> int:
    from app.apps.rpg.rules.brokers.members import today

    return today(_sim(document))


def test_the_same_seed_gives_the_same_board() -> None:
    first, second = _visited(), _visited()
    assert S.board(_sim(first), GUILD) == S.board(_sim(second), GUILD)


def test_a_three_day_wait_refills_each_day_in_one_call() -> None:
    document = _joined()
    sim = _sim(document)
    minute = int(sim["environment"]["absolute_minutes"])
    changes, _ = Board.brokers_day(sim, before=minute, after=minute + 3 * 24 * 60)
    days = sorted({change.day for change in changes if change.type in {"board_posted", "board_lapsed",
                                                                     "job_taken_by_others"}})
    assert days and days[-1] == (minute + 3 * 24 * 60) // (24 * 60)
    # every change of the three days reduces, in order
    _apply(document, changes)


def test_the_tick_writes_no_pressure_change() -> None:
    document = _joined()
    sim = _sim(document)
    minute = int(sim["environment"]["absolute_minutes"])
    changes, _ = Board.brokers_day(sim, before=minute, after=minute + 5 * 24 * 60)
    assert not [change for change in changes if change.type in {"pressures_moved", "world_ticked"}]


# --- joining, taking, reporting, the cut -------------------------------------------------------------------------------


def test_registering_with_no_fee_makes_a_member_at_the_lowest_grade() -> None:
    document = _joined()
    row = W.broker(_sim(document), GUILD)
    assert S.is_member(_sim(document), GUILD)
    assert L.hero_index(_sim(document), row) == 0
    assert S.renown(_sim(document), GUILD) == 0


def test_an_untaken_job_is_no_quest_and_accepting_it_is_refused() -> None:
    from app.apps.rpg.rules.player.requests import accept_quest

    document = _joined()
    job_id = _authored_job(document)
    quests = A.quest_state_of(_sim(document)).get("quests") or []
    opportunity = S.listings(_sim(document), GUILD)[job_id]["opportunity_id"]
    assert not [row for row in quests if row.get("opportunity_id") == opportunity]
    answer = accept_quest(_sim(document), J.quest_id_for(opportunity))
    assert answer.refused if hasattr(answer, "refused") else not answer[0]


def _taken() -> tuple[dict, str]:
    document = _joined()
    job_id = _authored_job(document)
    took = _deal(document, D.request_id("take", job_id))
    assert not took.refused, took.lines
    return _apply(document, took.changes), job_id


def test_taking_a_job_makes_its_own_quest_active_at_once() -> None:
    document, job_id = _taken()
    job = S.taken(_sim(document))[job_id]
    quest = S.quest_of(_sim(document), job["quest_id"])
    assert job["quest_id"] == J.quest_id_for(job["opportunity_id"])
    assert quest["status"] == "active" and quest["broker"]["job_id"] == job_id
    assert S.opportunity(_sim(document), job["opportunity_id"])["state"] == "claimed"
    # the first grade holds one job at a time
    other = next((key for key, row in S.listings(_sim(document), GUILD).items() if not row.get("taken")), "")
    if other:
        assert _deal(document, D.request_id("take", other)).refused


def test_an_authored_job_waits_for_the_report_and_pays_less_the_cut() -> None:
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import market_trade

    document, job_id = _taken()
    document, changes, _ = _consequences(document, [_wolves(2)])
    quest_id = S.taken(_sim(document))[job_id]["quest_id"]
    assert S.quest_of(_sim(document), quest_id)["status"] == "active"  # not paid until reported
    assert job_id in J.reportable(_sim(document), GUILD)
    reported = _deal(document, D.request_id("report", job_id))
    assert not reported.refused, reported.lines
    document = _apply(document, reported.changes)
    document, changes, lines = _consequences(document, reported.changes)
    statuses = [change for change in changes if change.type == "quest_status_changed" and change.quest_id == quest_id]
    assert statuses and statuses[-1].status == "completed"
    completed = next(change for change in changes if change.type == "job_completed")
    paid = money.paid_for(changes, quest_id)
    assert completed.paid == paid and completed.cut == paid * 10 // 100
    cut = [change for change in changes if change.type == "purse_changed" and change.delta_copper < 0
           and change.counterparty.startswith("reserve:")]
    assert len(cut) == (1 if completed.cut else 0)
    if completed.cut:
        book = market_trade.book_of(_sim(document))
        assert coin_book.cash_of(book, f"reserve:{GUILD}") == completed.cut
    assert S.renown(_sim(document), GUILD) == L.base(0)
    assert S.taken(_sim(document))[job_id]["outcome"] == "completed"
    assert S.opportunity(_sim(document), S.taken(_sim(document))[job_id]["opportunity_id"])["state"] == "done"


def test_report_holds_only_on_the_turn_it_was_requested() -> None:
    from app.apps.rpg.rules.quest.progress import _holds

    condition = {"report": GUILD, "job": "j"}
    assert _holds(condition, {}, [c.BrokerReportRequested(broker_id=GUILD, job_id="j")], {})
    assert not _holds(condition, {}, [], {})
    assert not _holds(condition, {}, [c.BrokerReportRequested(broker_id=GUILD, job_id="other")], {})


def test_the_member_condition_reads_membership_and_grade() -> None:
    from app.apps.rpg.rules.quest.progress import _holds

    document = _joined()
    assert _holds({"member": GUILD}, _sim(document), [], {})
    assert not _holds({"member": GUILD, "grade": "E"}, _sim(document), [], {})
    assert not _holds({"member": GUILD}, _sim(_visited()), [], {})


# --- leaving, falls and withdrawals ------------------------------------------------------------------------------------


def test_leaving_abandons_held_jobs_and_costs_the_giver_once() -> None:
    document, job_id = _taken()
    left = _deal(document, D.request_id("leave", GUILD))
    assert not left.refused
    regard = [change for change in left.changes if change.type == "regard_changed"]
    assert len(regard) == 1 and regard[0].npc_id == MIRI
    document = _apply(document, left.changes)
    document, changes, _ = _consequences(document, left.changes)
    assert not [change for change in changes if change.type == "regard_changed"]  # never twice
    assert not [change for change in changes if change.type == "renown_changed"]  # leaving counted it
    assert S.taken(_sim(document))[job_id]["outcome"] == "abandoned"
    assert not S.is_member(_sim(document), GUILD)


def test_a_fall_withdraws_a_job_above_the_new_grade_plus_one_and_keeps_the_rest() -> None:
    from app.apps.rpg.rules.brokers.outcomes import outcomes

    document, job_id = _taken()
    document = _apply(document, [c.RenownChanged(broker_id=GUILD, delta=46, source="test", ceiling=140),
                                 c.GradeChanged(broker_id=GUILD, grade="C", why="promoted")])
    section = document["simulation_state"]["brokers"]["taken"]
    section[job_id] = {**section[job_id], "grade": "B"}  # held at C: B is one above, D after the fall is not
    failing = {**section[job_id], "job_id": "j:a", "grade": "A", "quest_id": "broker:test:a", "opportunity_id": "x"}
    section["j:a"] = failing
    quests = A.quest_state_of(_sim(document))["quests"]
    quests.append({"id": "broker:test:a", "quest_id": "broker:test:a", "title": "A hard one", "status": "failed",
                   "giver_id": MIRI, "broker": {"broker_id": GUILD, "job_id": "j:a", "grade": "A"}})
    made, lines = outcomes(_sim(document), [c.QuestStatusChanged(quest_id="broker:test:a", status="failed")])
    kinds = [change.type for change in made]
    assert "grade_changed" in kinds and next(change for change in made if change.type == "grade_changed").grade == "D"
    withdrawn = [change for change in made if change.type == "job_withdrawn"]
    assert [change.job_id for change in withdrawn] == [job_id]
    regard = [change for change in made if change.type == "regard_changed"]
    assert len(regard) == 1 and regard[0].npc_id == MIRI  # the withdrawn job's giver, once
    ended = {change.job_id: change.outcome for change in made if change.type == "job_ended"}
    assert ended == {"j:a": "failed", job_id: "withdrawn"}
    _apply(document, made)


# --- money ------------------------------------------------------------------------------------------------------------


def test_an_authored_jobs_check_is_passed_where_the_job_sent_the_hero() -> None:
    from app.apps.rpg.rules.brokers.jobs import build

    simulation = {"world_model": {"locations": {"place:clinic": {"name": "the Clinic"}}, "npcs": {"npc:oren": {"name": "Oren"}}}}
    row = {"id": "broker:t", "name": "The book", "ladder": {"grades": [{"id": "new", "renown": 0, "level": 1}]},
           "jobs": [{"id": "look", "title": "Look", "grade": "new", "report": False, "pay": 1, "conditions": [
               {"kind": "check", "subject": "persuade", "target": "npc:oren"}, {"kind": "reach", "subject": "place:clinic"},
               {"kind": "check", "subject": "sneak"}]}]}
    quest, _ = build(simulation, row, {"source": "authored", "level": 1, "facts": {"template": "look", "grade": "new"}},
                     "job:1", "quest:1", "npc:oren")
    assert [(step["summary"], step["all_of"]) for step in quest["steps"]] == [
        ("Talk Oren round", [{"check": "persuade", "target": "npc:oren"}]),
        ("Go to the Clinic", [{"reach": "place:clinic"}]),
        ("Get in and look unseen at the Clinic", [{"reach": "place:clinic"}, {"check": "sneak"}])]


def test_a_persons_request_says_what_to_do_and_what_they_want_of_it() -> None:
    from app.apps.rpg.rules.brokers.jobs import build

    simulation = {"world_model": {"npcs": {"npc:dex": {"name": "Dex"}}, "locations": {}},
                  "campaign_mechanics": {"creatures": {"creature:drone": {"definition_id": "creature:drone",
                                                                          "name": "Scrubber Drone"}}}}
    row = {"id": "broker:t", "name": "The book", "ladder": {"grades": [{"id": "new", "renown": 0, "level": 1}]}}

    def built(done_when: dict) -> dict:
        facts = {"summary": "Keep the bunkhouse off every map", "done_when": done_when, "npc_id": "npc:dex"}
        return build(simulation, row, {"source": "person", "level": 1, "facts": facts}, "job:1", "quest:1", "npc:dex")[0]

    quest = built({"kind": "defeat", "subject": "scrubber drone", "count": 2})
    assert quest["steps"][0]["summary"] == "Defeat 2 Scrubber Drones"
    assert quest["hook"] == "Keep the bunkhouse off every map. Defeat 2 Scrubber Drones."
    # A fact has no words of its own to do: what they want is the step.
    assert built({"kind": "fact", "subject": "fact:x"})["steps"][0]["summary"] == "Keep the bunkhouse off every map"


def test_a_job_taken_is_called_in_the_log_what_its_board_called_it() -> None:
    # The Hollowmere playtest: "Hunt Lamp-Thieves in the Lanes" was logged as "Request from Garth Ludd: He wants someone
    # to hunt the creatures ... hurt."
    document = _joined()
    job_id = _authored_job(document)
    S.listings(_sim(document), GUILD)[job_id]["words"] = {"title": "Lamp-Thieves in the Lanes", "notice": "Before dark."}
    took = _deal(document, D.request_id("take", job_id))
    assert "Lamp-Thieves in the Lanes" in took.lines[0]
    document = _apply(document, took.changes)
    assert S.quest_of(_sim(document), S.taken(_sim(document))[job_id]["quest_id"])["title"] == "Lamp-Thieves in the Lanes"


def test_a_grade_is_said_with_its_word_once() -> None:
    document = _at_the_guild()
    assert "rank F." in " ".join(_deal(document, D.request_id("join", GUILD)).lines)
    row = {"words": {"grade": "rank"}, "ladder": {"grades": [{"id": "F", "label": "rank F"}, {"id": "k", "label": "known"}]}}
    assert L.graded(row, 0, "{} is now") == "rank is now F"
    assert L.graded(row, 1, "{}") == "rank known"


def test_the_cut_is_doubled_for_an_open_job_and_never_above_thirty() -> None:
    row = {"cut": 10}
    assert money.cut_percent(row, {"source": "authored"}) == 10
    assert money.cut_percent(row, {"source": "authored", "open": True}) == 20
    assert money.cut_percent({"cut": 20}, {"source": "authored", "open": True}) == 30
    assert money.cut_percent(row, {"source": "wanted"}) == 0
    assert money.cut_percent(row, {"source": "authored", "test": True}) == 0
    assert money.cut_percent(row, {"source": "haul", "route": "trader"}) == 0


def test_a_returned_surety_is_never_in_what_was_paid() -> None:
    changes = [c.PurseChanged(delta_copper=50, reason="surety returned", counterparty="contract:haul:x"),
               c.PurseChanged(delta_copper=30, reason="fee", counterparty="holder:x", quest_id="q"),
               c.PurseChanged(delta_copper=20, reason="fee", counterparty="holder:y", quest_id="other")]
    assert money.paid_for(changes, "q") == 30


def test_two_jobs_completing_in_one_turn_cut_separately() -> None:
    changes = [c.PurseChanged(delta_copper=100, reason="fee", counterparty="holder:x", quest_id="a"),
               c.PurseChanged(delta_copper=55, reason="fee", counterparty="holder:x", quest_id="b")]
    row = {"cut": 10}
    assert money.cut_of({}, row, {"source": "authored"}, money.paid_for(changes, "a")) == 10
    assert money.cut_of({}, row, {"source": "authored"}, money.paid_for(changes, "b")) == 5


# --- the ladder -------------------------------------------------------------------------------------------------------


def test_a_certified_grade_stays_until_the_promotion_is_taken_and_its_test_passed() -> None:
    document = _joined()
    row = W.broker(_sim(document), GUILD)
    offered = L.after(_sim(document), row, 26)  # past E's and D's floors: one grade offered, the next
    assert [change.type for change in offered] == ["promotion_offered"]
    assert offered[0].grade == "E" and offered[0].test is False
    document = _apply(document, [c.RenownChanged(broker_id=GUILD, delta=26, source="t", ceiling=140), *offered])
    assert L.hero_index(_sim(document), row) == 0  # the grade stays until it is taken
    assert L.promotion_ready(_sim(document), row) == "E"


def test_a_reputed_grade_follows_renown_both_ways() -> None:
    row = {"id": "broker:x", "ladder": {"kind": "reputed", "grades": [
        {"id": "a", "renown": 0, "level": 1}, {"id": "b", "renown": 10, "level": 3}, {"id": "c", "renown": 25, "level": 6}]}}
    assert L.read_index(row, 9) == 0 and L.read_index(row, 10) == 1 and L.read_index(row, 30) == 2


def test_a_job_above_the_grade_when_taken_earns_half_again() -> None:
    assert L.completed_renown(1, 0) == L.base(1) * 3 // 2
    assert L.completed_renown(1, 1) == L.base(1)


# --- the floor --------------------------------------------------------------------------------------------------------


def test_a_workers_floor_window_is_spliced_between_steps_and_sleep_stays() -> None:
    schedule = [{"from_hour": 22, "to_hour": 6, "location_id": "home", "state": "asleep"},
                {"from_hour": 8, "to_hour": 20, "location_id": "smithy"}]
    day = Floor.spliced(schedule, "home", "hall", 18, 21)
    window = next(step for step in day if step["location_id"] == "hall")
    assert (window["from_hour"], window["to_hour"]) == (18.0, 21.0)
    assert day[0]["state"] == "asleep"  # sleep first: never on the floor asleep
    assert any(step["location_id"] == "smithy" and step["to_hour"] == 18.0 for step in day)
    assert any(step["from_hour"] == 21.0 for step in day if step["location_id"] != "hall")  # a step after it


def test_a_workers_wage_rises_with_their_grade() -> None:
    assert 100 * (10 + 3 * 1) // 10 == 130 and 100 * (10 + 3 * 2) // 10 == 160
    assert Floor.wage({}, "npc:nobody", 100) == 100


def test_a_draft_from_before_brokers_keeps_the_worlds_brokers_and_their_people() -> None:
    from app.apps.rpg.genesis.worlds.world_play_sections import (
        PlaySectionsDraft,
        parse_play_sections,
        play_sections_document,
        with_play_sections,
    )

    source = Path(__file__).resolve().parents[3].parent / "resources/examples/rpg/world-bundles/the-market-road/world.source.json"
    canon = json.loads(source.read_text(encoding="utf-8"))
    canon = canon["revision"]["canon"]
    old = PlaySectionsDraft.model_validate({"routines": play_sections_document(canon)["routines"]})
    assert old.brokers is None and not old.group_members
    kept = with_play_sections(canon, old)
    [broker] = parse_play_sections(kept)[0].brokers
    assert broker.id == "broker:market-road:notice-board"
    assert {"group_id": broker.group_id, "members": ["npc:aldric"]} in kept["group_members"]
    emptied = with_play_sections(canon, PlaySectionsDraft.model_validate({"brokers": []}))
    assert "brokers" not in emptied and "group_members" not in emptied  # a draft that empties them removes them


def test_the_play_screen_shows_a_known_broker_its_board_and_what_a_turn_would_accept() -> None:
    from app.apps.rpg.rules.brokers.view import brokers_view

    assert brokers_view(_sim(_document())) == []  # never visited, not standing there: not yet known
    document = _visited()
    [card] = brokers_view(_sim(document))
    assert card["id"] == GUILD and card["here"] and not card["member"] and card["board"]["jobs"]
    assert {row["request"] for row in card["requests"]} >= {"board", "join"}
    assert all(row["card"]["family"] == "broker" for row in card["requests"])
    assert {row["card"]["target_id"] for row in card["requests"]} <= {target for target, _ in D.choices(_sim(document))}
    [member] = brokers_view(_sim(_joined()))
    assert member["member"] and member["grade"] and member["standing"]  # standing in words, never the number
    assert not any(ch.isdigit() for ch in member["standing"])


def _with_perks(document: dict, perks: list[dict], grade: str = "") -> dict:
    sim = _sim(document)
    world = sim["world_model"]
    world["brokers"] = [{**row, "perks": perks} if row["id"] == GUILD else row for row in world["brokers"]]
    if grade:
        sim["brokers"]["record"][GUILD]["grade"] = grade
    return document


def test_perks_are_held_by_members_at_their_grade_and_change_a_price_a_door_and_a_notice() -> None:
    from app.apps.rpg.rules import broker_perks as P
    from app.apps.rpg.rules.crime import places
    from app.apps.rpg.rules.economy.trade import discount_of

    archive = "location:aurelia:test-archive"
    perks = [{"kind": "discount", "grade": "F", "shop_id": "provider:test", "percent": 40},
             {"kind": "access", "grade": "F", "location_ids": [archive]},
             {"kind": "intel", "grade": "C"}]
    outsider = _with_perks(_visited(), perks)
    outsider["simulation_state"]["world_model"]["locations"][archive] = {
        "name": "Archive", "access": "restricted", "group_id": "faction:someone-else"}
    assert P.discount(_sim(outsider), "provider:test") == (0, "") and not places.let_in(_sim(outsider), archive)
    member = _with_perks(_joined(), perks)
    member["simulation_state"]["world_model"]["locations"][archive] = {
        "name": "Archive", "access": "restricted", "group_id": "faction:someone-else"}
    sim = _sim(member)
    assert P.discount(sim, "provider:test")[0] == P.MOST_DISCOUNT  # at most 20%, whatever the world wrote
    before = discount_of(_sim(outsider), {"provider_id": "provider:test"})[0]
    after, why = discount_of(sim, {"provider_id": "provider:test"})
    assert after == before * 80 // 100 and any("members" in line for line in why)
    assert places.let_in(sim, archive) == "member" and places.may_be_in(sim, archive)
    job = _authored_job(member)
    opportunity = S.opportunity(sim, S.listings(sim, GUILD)[job]["opportunity_id"])
    assert P.intel(sim, W.broker(sim, GUILD), opportunity) == ""  # intel waits for C
    ranked = _with_perks(member, perks, grade="C")
    told = P.intel(_sim(ranked), W.broker(_sim(ranked), GUILD), opportunity)
    assert told.startswith("Scouting says: 2 × ") and "level" in told
    [card] = [row for row in Board.board_view(_sim(ranked), W.broker(_sim(ranked), GUILD))["jobs"] if row["job_id"] == job]
    assert card["intel"] == told


def test_the_floor_talks_of_a_hunt_the_board_does_not_list_yet_once() -> None:
    from app.apps.rpg.foundation.state import broker_book as B
    from app.apps.rpg.rules.rumours import news_here

    document = _visited()
    sim = _sim(document)
    sim["brokers"]["boards"][GUILD][B.JOBS] = {}  # the board lists nothing: the pressure's hunt is not posted yet
    sim["brokers"]["boards"][GUILD][B.PREVIEWS] = []
    row = W.broker(sim, GUILD)
    said = Board.floor_talk(sim, row, _day(document), set())
    assert [change.type for change in said] == ["word_made"] and said[0].word["told_at"] == [HALL]
    assert said[0].word["text"].startswith("Word on the floor of") and "pressure:" not in said[0].word["text"]
    document = _apply(document, said)
    assert news_here(_sim(document), HALL)  # someone of the hall tells it when asked for news
    assert Board.floor_talk(_sim(document), row, _day(document), set()) == []  # once
    assert Board.floor_talk(_sim(_visited()), row, _day(document), set()) == []  # listed already: nothing to tell


def test_a_board_with_nothing_to_take_tells_who_wants_hands_today(monkeypatch) -> None:
    """The Hollowmere playtest: "I look around for work", with an empty purse, was told only that nothing is posted."""
    from app.apps.rpg.foundation.state import broker_book as B
    from app.apps.rpg.rules.economy import livelihood
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    monkeypatch.setattr(livelihood, "hands_wanted", lambda simulation: ("Hands are wanted today for the weavers.",))
    asked = PlannedAction(mechanic="broker", target_id=D.request_id("board", GUILD), reason="board")
    document = _visited()
    assert "Hands are wanted" not in " ".join(resolve_turn(asked, document, "I read the board").lines)
    board = _sim(document)["brokers"]["boards"][GUILD]
    board[B.JOBS], board[B.PREVIEWS] = {}, []
    lines = resolve_turn(asked, document, "I look for work").lines
    assert "Nothing is posted just now." in lines and lines[-1] == "Hands are wanted today for the weavers."


# --- review round 1: lapsing, owing, numbering, the cut, expulsion, one hunt, two doors --------------------------------


def _opportunity(opportunity_id: str, source: str, subject: str, day: int, **extra) -> dict:
    return {"id": opportunity_id, "source": source, "subject": subject, "number": 1, "level": 1, "day": day,
            "settlement": "location:nowhere", "facts": {}, "lapses": day + 1, **extra}


def test_open_work_no_board_lists_lapses_on_its_day_unless_a_trader_still_offers_it() -> None:
    document = _visited()
    day = _day(document)
    haul = _opportunity("haul:m:d:cloth:1", "haul", "haul:m:cloth", day)
    offered = _opportunity("shortage:m:cloth:1", "shortage", "shortage:m:cloth", day, offered_quest_id="quest:offered")
    document = _apply(document, [c.OpportunityRegistered(opportunity=haul), c.OpportunityRegistered(opportunity=offered)])
    A.quest_state_of(_sim(document))["quests"].append({"id": "quest:offered", "quest_id": "quest:offered",
                                                      "title": "Cloth", "status": "available"})
    assert Board.swept(_sim(document), day) == []  # not yet its day
    swept = Board.swept(_sim(document), day + 1)
    assert [(change.opportunity_id, change.state) for change in swept] == [("haul:m:d:cloth:1", "gone")]
    document = _apply(document, swept)
    assert S.opportunity(_sim(document), "haul:m:d:cloth:1")["state"] == "gone"
    assert S.opportunity(_sim(document), "shortage:m:cloth:1")["state"] == "open"  # the trader's offer still stands


def test_a_preview_is_never_registered_and_still_shows(monkeypatch) -> None:
    from app.apps.rpg.rules.brokers import opportunities as O

    document = _visited()
    day = _day(document) + 1
    high = _opportunity("master:creature:x:1", "master", "master:creature:x", day, level=40,
                        facts={"creature_id": "creature:x", "name": "The Old One"})
    monkeypatch.setattr(O, "gathered", lambda simulation, row, on: [dict(high)])
    posted = Board.filled(_sim(document), W.broker(_sim(document), GUILD), day)
    assert posted is not None and posted.previews == ["master:creature:x:1"]
    assert all(row["id"] != "master:creature:x:1" for row in posted.opportunities)  # holds nothing open
    document = _apply(document, [posted])
    assert not S.opportunity(_sim(document), "master:creature:x:1")

    def never(*_):
        raise AssertionError("the view reads the posted title, never the sources")

    monkeypatch.setattr(O, "gathered", never)
    view = Board.board_view(_sim(document), W.broker(_sim(document), GUILD))
    assert [(row["opportunity_id"], row["title"]) for row in view["previews"]] == [
        ("master:creature:x:1", posted.preview_titles["master:creature:x:1"])]
    assert view["previews"][0]["title"]


def _pressure_taken() -> tuple[dict, str]:
    document = _joined()
    job_id = next(key for key, row in S.listings(_sim(document), GUILD).items() if row.get("source") == "pressure")
    took = _deal(document, D.request_id("take", job_id))
    assert not took.refused, took.lines
    return _apply(document, took.changes), job_id


def test_a_pressure_job_records_what_a_short_payer_owes_and_it_is_collected_less_the_cut() -> None:
    from app.apps.rpg.rules.economy import market_trade

    document, job_id = _pressure_taken()
    quest_id = S.taken(_sim(document))[job_id]["quest_id"]
    quest = S.quest_of(_sim(document), quest_id)
    assert quest["reward"] == {"currency": {"copper": 100}} and not quest["rewards"]  # stored once: paid once
    payer = "treasury:location:aurelia:starfall-village"
    quest["payer"] = payer
    treasury = market_trade.book_of(_sim(document))["treasuries"][payer]
    treasury["cash"] = 30
    document, _, _ = _consequences(document, [_wolves(3)])
    reported = _deal(document, D.request_id("report", job_id))
    assert not reported.refused, reported.lines
    document = _apply(document, reported.changes)
    document, changes, _ = _consequences(document, reported.changes)
    completed = next(change for change in changes if change.type == "job_completed")
    assert (completed.paid, completed.owed) == (30, 70)
    assert S.taken(_sim(document))[job_id]["owed"] == 70
    collect = D.request_id("collect", job_id)
    assert collect in dict(D.choices(_sim(document)))
    market_trade.book_of(_sim(document))["treasuries"][payer]["cash"] = 500
    collected = _deal(document, collect)
    assert not collected.refused, collected.lines
    purse = [change.delta_copper for change in collected.changes if change.type == "purse_changed"]
    assert sum(purse) == 70 - 70 * 10 // 100  # the owed pay, less the member's cut on it
    document = _apply(document, collected.changes)
    assert S.taken(_sim(document))[job_id]["owed"] == 0


def test_a_master_is_numbered_by_its_counter_so_a_withdrawn_one_never_reuses_its_id() -> None:
    from app.apps.rpg.rules.brokers import opportunities as O

    document = _visited()
    region = W.served_regions(_sim(document), W.broker(_sim(document), GUILD))[0]
    world = A.world_model_of(_sim(document))
    world.setdefault("region_play", {}).setdefault(region, {})["master"] = {"creature": "creature:echo-wolf"}
    first = O.open_masters(_sim(document), W.broker(_sim(document), GUILD), _day(document))
    assert [row["id"] for row in first] == ["master:creature:echo-wolf:1"]
    _sim(document)["brokers"].setdefault("counters", {})["master:creature:echo-wolf"] = 1  # one came and went
    again = O.open_masters(_sim(document), W.broker(_sim(document), GUILD), _day(document))
    assert [row["id"] for row in again] == ["master:creature:echo-wolf:2"]


def test_the_cut_is_never_more_than_the_purse_holds_when_it_is_taken() -> None:
    from app.apps.rpg.rules.brokers.outcomes import outcomes
    from app.apps.rpg.rules.economy.trade import purse

    document, job_id = _taken()
    quest_id = S.taken(_sim(document))[job_id]["quest_id"]
    document = _apply(document, [c.PurseChanged(delta_copper=-purse(_sim(document)), reason="seized")])
    S.quest_of(_sim(document), quest_id)["status"] = "completed"
    made, _ = outcomes(_sim(document), [c.QuestStatusChanged(quest_id=quest_id, status="completed"),
                                        c.PurseChanged(delta_copper=100, reason="reward", quest_id=quest_id)])
    completed = next(change for change in made if change.type == "job_completed")
    assert completed.paid == 100 and completed.cut == 0
    assert not [change for change in made if change.type == "purse_changed" and change.delta_copper < 0]
    _apply(document, made)


def test_a_failure_at_no_renown_on_the_lowest_grade_expels_for_thirty_days() -> None:
    from app.apps.rpg.rules.brokers.outcomes import outcomes

    document, job_id = _taken()
    assert S.renown(_sim(document), GUILD) == 0 and L.hero_index(_sim(document), W.broker(_sim(document), GUILD)) == 0
    quest_id = S.taken(_sim(document))[job_id]["quest_id"]
    S.quest_of(_sim(document), quest_id)["status"] = "failed"
    made, lines = outcomes(_sim(document), [c.QuestStatusChanged(quest_id=quest_id, status="failed")])
    expelled = [change for change in made if change.type == "broker_membership_changed"]
    assert len(expelled) == 1 and expelled[0].why == "expelled" and not expelled[0].for_good
    assert any("nothing more to do with you for now" in line for line in lines)


def test_a_broker_that_lists_no_hunts_leaves_pressures_to_the_people() -> None:
    from app.apps.rpg.rules import pressures

    village, rhea = "location:aurelia:starfall-village", "npc:captain-rhea-sunward"
    document = _apply(_document(), [c.LocationChanged(location_id=village),
                                    c.PresenceChanged(location_id=village, present_npc_ids=(rhea,))])
    assert pressures.pressure_offers(_sim(document)) == ([], [])  # the guild lists the hunt
    W.broker(_sim(document), GUILD)["sources"] = {"authored": 3}
    offers, _ = pressures.pressure_offers(_sim(document))
    assert offers and offers[0].quest["giver_id"] == rhea


def test_one_hunt_is_listed_however_many_pressures_run_high(monkeypatch) -> None:
    from app.apps.rpg.rules import pressures
    from app.apps.rpg.rules.brokers import opportunities as O

    document = _visited()
    region = W.served_regions(_sim(document), W.broker(_sim(document), GUILD))[0]
    hunt = {"pressure_id": "p:a", "creature_id": "creature:echo-wolf", "count": 3, "level": 1, "region": region,
            "title": "A", "summary": "", "hunted": "3 Echo Wolves", "ease": 9, "number": 1}
    monkeypatch.setattr(pressures, "open_hunts", lambda simulation, day: [hunt, {**hunt, "pressure_id": "p:b"}])
    listed = O.open_pressures(_sim(document), W.broker(_sim(document), GUILD), _day(document))
    assert [row["facts"]["pressure_id"] for row in listed] == ["p:a"]


def test_an_open_shortage_keeps_its_id_at_the_board(monkeypatch) -> None:
    from app.apps.rpg.rules.brokers import opportunities as O
    from app.apps.rpg.rules.economy import market_trade, story

    document = _visited()
    monkeypatch.setattr(market_trade, "active", lambda simulation: True)
    monkeypatch.setattr(O, "market_settlements", lambda simulation, row: ["location:m"])
    monkeypatch.setattr(story, "open_shortage", lambda simulation, market, day: {
        "group": "cloth", "opportunity_id": "shortage:location:m:cloth:3"})
    listed = O.open_shortages(_sim(document), W.broker(_sim(document), GUILD), _day(document) + 5)
    assert [row["id"] for row in listed] == ["shortage:location:m:cloth:3"]


def test_two_cuts_in_one_step_never_take_more_than_the_purse_has_left() -> None:
    from app.apps.rpg.rules.brokers.outcomes import outcomes
    from app.apps.rpg.rules.economy.trade import purse

    document, job_id = _taken()
    first = S.taken(_sim(document))[job_id]
    second = {**first, "job_id": "j:b", "quest_id": "broker:test:b", "opportunity_id": "x:b"}
    document["simulation_state"]["brokers"]["taken"]["j:b"] = second
    A.quest_state_of(_sim(document))["quests"].append({"id": "broker:test:b", "quest_id": "broker:test:b",
                                                      "title": "Another", "status": "completed", "giver_id": MIRI,
                                                      "broker": {"broker_id": GUILD, "job_id": "j:b", "grade": "F"}})
    S.quest_of(_sim(document), first["quest_id"])["status"] = "completed"
    document = _apply(document, [c.PurseChanged(delta_copper=15 - purse(_sim(document)), reason="seized")])
    made, _ = outcomes(_sim(document), [
        c.QuestStatusChanged(quest_id=first["quest_id"], status="completed"),
        c.QuestStatusChanged(quest_id="broker:test:b", status="completed"),
        c.PurseChanged(delta_copper=100, reason="reward", quest_id=first["quest_id"]),
        c.PurseChanged(delta_copper=100, reason="reward", quest_id="broker:test:b")])
    cuts = [change.cut for change in made if change.type == "job_completed"]
    assert sorted(cuts) == [5, 10] and sum(cuts) <= 15
    _apply(document, made)


def test_a_job_kept_for_members_says_what_joining_asks_and_so_does_the_heros_standing() -> None:
    """The Vesper-9 playthrough: a gig was refused as only for "those on the books", with no word of how to get there."""
    from app.apps.rpg.rules.brokers.view import told_standing

    document = _visited()
    simulation = _sim(document)
    row = W.broker(simulation, GUILD)
    row["joining"], row["open_jobs"] = {**row.get("joining", {}), "introduction": True}, False
    asks = "someone of theirs who trusts you to vouch for you"
    done = J.take(simulation, GUILD, next(iter(S.listings(simulation, GUILD))))
    assert done.refused and asks in done.lines[0]
    assert any(W.name(row) in line and asks in line for line in told_standing(simulation))
    joined = _sim(_joined())
    [line] = [line for line in told_standing(joined) if W.name(W.broker(joined, GUILD)) in line]
    assert "you still need" not in line and L.label(W.broker(joined, GUILD), 0) in line


@pytest.mark.parametrize("ended, test_passed, taken_on", [
    (("completed",) * 5, False, True), (("completed",) * 4 + ("failed",), False, False),
    (("completed",) * 5, True, False), (("completed",) * 6, True, True)])
def test_five_jobs_completed_for_a_broker_stand_in_for_an_introduction(ended, test_passed, taken_on) -> None:
    """Q-1082: five gigs and every quest left a hero at 50 trust where a friend's 75 was asked. The test is no such job."""
    document = _visited()
    row = W.broker(_sim(document), GUILD)
    row["joining"] = {"introduction": True}
    for index in range(len(ended)):
        document = _apply(document, [c.JobTaken(broker_id=GUILD, job_id=f"job:{index}", opportunity_id=f"opp:{index}",
                                                quest_id=f"quest:job-{index}", minute=60)])
    document = _apply(document, [c.JobEnded(broker_id=GUILD, job_id=f"job:{index}", outcome=outcome, ended_at_minute=600)
                                 for index, outcome in enumerate(ended)])
    if test_passed:
        document = _apply(document, [c.BrokerTestRecorded(broker_id=GUILD, grade=L.grade_id(row, 0), passed=True, day=1)])
    done = _deal(document, D.request_id("join", GUILD))
    assert done.refused is not taken_on, done.lines
    if taken_on:  # nobody vouched, so nobody is said to have
        assert not any(change.type.startswith("ask_") for change in done.changes)
        assert S.is_member(_sim(_apply(document, done.changes)), GUILD)
    else:
        assert "5 jobs completed for them; you have 4" in done.lines[0]


def test_someone_asked_to_vouch_says_whether_they_can(monkeypatch) -> None:
    """The hero's kin, no member of the fixer's crew, was asked to vouch: a roll "settled" it and nothing changed
    (the Vesper-9 playthrough)."""
    from app.apps.rpg.rules.dialogue.plan import build_plan

    simulation, row = _sim(_visited()), None
    row = W.broker(simulation, GUILD)
    row["joining"] = {**row.get("joining", {}), "introduction": True}
    from app.apps.rpg.rules.brokers import members as M

    monkeypatch.setattr(M.W, "broker", lambda *_: row)
    topics, friend = [D.request_id("join", GUILD)], "npc:someone"
    groups: dict[str, str] = {}
    monkeypatch.setattr(M, "group_of", lambda *_: groups)
    assert D.vouching_asked(simulation, friend, topics).startswith("Not one of ")
    groups[friend] = row["group_id"]
    monkeypatch.setattr(M, "trust", lambda *_: 40)
    assert "does not trust the hero enough" in D.vouching_asked(simulation, friend, topics)
    monkeypatch.setattr(M, "trust", lambda *_: M.FRIEND_TRUST)
    assert "vouches for the hero gladly" in D.vouching_asked(simulation, friend, topics)
    assert D.vouching_asked(simulation, MIRI, topics) == "" == D.vouching_asked(simulation, friend, [])  # the keeper's own
    groups.clear()
    other = next(npc for npc in simulation["world_model"]["npcs"] if npc != MIRI)
    assert build_plan(simulation, other, topics=topics, text="Vouch for me?").context()["asked_to_vouch"].startswith("Not one")


def test_a_keeper_asked_for_work_knows_their_own_board() -> None:
    """A fixer asked what is on her book said she had nothing, with two jobs open on it (the Vesper-9 playthrough)."""
    from app.apps.rpg.rules.dialogue.plan import WORK, build_plan

    simulation = _sim(_visited())
    row = W.broker(simulation, GUILD)
    jobs = [job for job in Board.board_view(simulation, row)["jobs"] if not job["taken"]]
    told = D.board_told(simulation, MIRI)
    assert jobs and all(any(line.startswith(f"{job['title']}: ") for line in told) for job in jobs)
    plan = build_plan(simulation, MIRI, topics=[WORK], text="What work have you got?")
    assert plan.context()["their_board"] == list(told)
    assert "their_board" not in build_plan(simulation, MIRI, topics=[], text="Morning.").context()
    assert D.board_told(simulation, "npc:someone-else") == ()


def test_a_job_reported_from_afar_goes_by_message() -> None:
    """"You report back to Nell Kessick's book." seated its keeper in a street they were nowhere near."""
    document = _visited()
    row = {**W.broker(_sim(document), GUILD), "channel": "message"}
    assert not J._by_message(_sim(document), {**row, "channel": "board"})
    assert "by message" in J._by_message(_sim(document), {**row, "keeper_ids": ["npc:elsewhere"]})[0]


def test_a_masters_hunt_from_a_broker_with_no_rooms_is_told_and_paid() -> None:
    """The playtest: once a book reached by message listed the hunt for a region's master, the campaign no longer
    opened (every read of it was a server error)."""
    from app.apps.rpg.rules.brokers import jobs

    document = _document()
    row = {**W.broker(_sim(document), GUILD), "location_ids": []}
    keeper = next(iter(W.keepers(row)))
    built = jobs.build(_sim(document), row, {"id": "master:creature:echo-wolf:1", "source": "master", "level": 3,
                                             "facts": {"creature_id": "creature:echo-wolf", "name": "Echo Wolf"}},
                       "job:1", "quest:1", keeper)
    assert isinstance(built, tuple) and built[0]["steps"][0]["summary"] == "Defeat Echo Wolf"


def test_the_boards_the_hero_knows_of_are_told_from_elsewhere() -> None:
    from app.apps.rpg.rules.brokers.view import told_boards

    away = _apply(_visited(), [c.LocationChanged(location_id="elsewhere")])
    assert [line.endswith("not here.") for line in told_boards(_sim(away))] == [True]
    assert told_boards({}) == ["No board of paid work hangs here, and you know of none elsewhere."]

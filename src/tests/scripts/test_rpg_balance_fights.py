"""How the balance simulation counts its fights (improvements-after-vesper-9.md, section 2; Q-1078)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from rpg_balance_fights import Book, fights_report, missed  # noqa: E402


def _foe(name: str = "Wolf", **over: Any) -> dict[str, Any]:
    return {"name": name, "side": "enemy", "hp": 5, "status": "active", **over}


def _document(key: str = "", *, dead: tuple[str, ...] = (), log: int = 1, hero: int = 20, foes: Any = None,
              **combat: Any) -> dict[str, Any]:
    rows = {"player": {"side": "party", "hp": hero}, **{f"f{at}": row for at, row in enumerate(foes or [_foe()])}}
    fight = {"active": True, "encounter_id": key, "round": 1, "participants": rows,
             "combat_log": [{"kind": "attack"}] * log, **combat} if key else {}
    return {"simulation_state": {"combat_state": fight,
                                 "world_model": {"npcs": {npc: {"name": npc, "dead": True} for npc in dead}}}}


def _told(*seen: dict[str, Any]) -> list[dict[str, Any]]:
    book = Book(_document())
    for document in seen:
        book.see(document)
    return book.rows()


def test_an_encounter_talked_down_is_no_fight_and_ends_well() -> None:
    report = fights_report(_told(_document("e1", log=0), _document("e1", log=0, active=False, ended_reason="talked_down")))
    assert (report["encounters"], report["fights"], report["favourable_share"]) == (1, 0, 1.0)
    assert report["without_a_blow"] == {"talked_down": 1}


def test_a_foe_only_passing_by_and_let_pass_is_no_encounter() -> None:
    assert _told(_document("e1", log=0), _document("e1", log=0, active=False, ended_reason="let_pass")) == []


def test_a_fight_opened_and_won_in_one_turn_is_counted_with_each_foe_by_its_own_state() -> None:
    foes = [_foe(hp=0, status="defeated"), _foe(status="fled"), _foe(status="yielded"), _foe(npc_id="npc:a", hp=0)]
    rows = _told(_document("e1", foes=foes, active=False, ended_reason="enemy_side_defeated", round=2, dead=("npc:a",)))
    report = fights_report(rows)
    assert report["foes"] == {"beaten": 1, "fled": 1, "gave_up": 1, "killed": 1}
    assert report["endings"] == {"foes_beaten": 1.0} and report["ordinary_rounds"] == 2.0


def test_the_ways_a_fight_ends() -> None:
    def ended(reason: str, **over: Any) -> str:
        return _told(_document("e1", active=False, ended_reason=reason, **over))[0]["ending"]

    assert [ended("enemy_fled"), ended("party_fled"), ended("party_fled", hero=0), ended("party_side_defeated"),
            ended("went_quietly"), ended("asked_hearing"), ended("bribed")] == [
        "foes_fled", "hero_got_away", "hero_lost", "hero_lost", "went_quietly", "asked_hearing",
        "bribed"]


def test_long_fights_show_in_the_joined_list_though_the_median_hides_them() -> None:
    def won(rounds: int, at: int) -> dict[str, Any]:
        return _told(_document(f"e{at}", active=False, ended_reason="enemy_side_defeated", round=rounds))[0]

    report = fights_report([won(rounds, at) for at, rounds in enumerate((3, 3, 4, 4, 40))])
    assert (report["ordinary_rounds"], report["past_10_share"], report["past_20"], report["longest"]) == (4.0, 0.2, 1, 40)
    lines = missed(report, fixed_bosses={})
    assert "past_10_share 0.2 is outside 0.0-0.1" in lines and any("not measured" in line for line in lines)


def test_a_fight_still_going_on_counts_among_the_long_ones_but_not_in_the_median() -> None:
    report = fights_report(_told(_document("e1", round=12)))
    assert (report["ordinary_rounds"], report["past_10_share"], report["fights_ended"]) == (None, 1.0, 0)


def test_bosses_are_judged_on_the_fixed_set_by_who_is_with_the_hero() -> None:
    steady = {"ordinary_rounds": 4, "past_10_share": 0.0, "past_20_share": 0.0, "boss_fights": 3, "boss_to_the_end": 3,
              "boss_rounds": 30}
    alone = {"boss_fights": 112, "boss_to_the_end": 40, "boss_rounds": 9.0, "boss_potion_share": 0.1}
    fixed = {0: alone, **{size: {**alone, "boss_rounds": 7.0} for size in (1, 2, 3)}}
    assert missed(steady, fixed_bosses=fixed) == []
    # Nine rounds are right for one alone and too many for four; thirty in play say nothing of who was there.
    assert missed(steady, fixed_bosses={**fixed, 0: {**alone, "boss_rounds": 14.0}, 3: alone}) == [
        "boss_rounds 14.0 is outside 8-12 (alone)", "boss_rounds 9.0 is outside 5-8 (with 3 companions)"]
    # A hundred of them say nothing about how long one takes when all but a dozen broke off.
    few = missed(steady, fixed_bosses={**fixed, 1: {**alone, "boss_to_the_end": 11}})
    assert len(few) == 1 and few[0].startswith("boss fights with 1 companion not measured: 11")


def test_an_outgrown_foe_may_fall_in_two_rounds_late_and_not_early() -> None:
    fixed = {size: {"boss_to_the_end": 40, "boss_rounds": 8.0, "boss_potion_share": 0.1} for size in (0, 1, 2, 3)}
    quick = {"ordinary_rounds": 2.0, "past_10_share": 0.0, "past_20_share": 0.0}
    assert missed(quick, fixed_bosses=fixed) == ["ordinary_rounds 2.0 is outside 3-5"]
    assert missed(quick, fixed_bosses=fixed, turns=500) == []
    assert missed({**quick, "ordinary_rounds": 1.0}, fixed_bosses=fixed, turns=500) == ["ordinary_rounds 1.0 is outside 2-5"]


def test_a_potion_counts_once_for_its_round() -> None:
    book = Book(_document())
    boss = [_foe(boss=True)]
    for rounds, drank in ((1, True), (1, True), (2, False), (4, False)):
        book.see(_document("e1", foes=boss, round=rounds), drank=drank)
    assert fights_report(book.rows())["boss_potion_share"] == 0.25

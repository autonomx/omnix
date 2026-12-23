"""The hero's conduct (docs/rpg/design/conduct-and-character.md, section 3): which deeds count, for what, and how far."""
from __future__ import annotations

import random

import pytest

from app.apps.rpg.foundation.state import conduct_book as book
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CheckResolved,
    ConductDeed,
    ConductMoved,
    HeroPartChanged,
    HuntersBribed,
    ItemRemoved,
    ItemsReturned,
    LieExposed,
    MemoryNoted,
    OffenceIdentified,
    PersonDelivered,
    PersonFinished,
    PurseChanged,
    QuestStatusChanged,
    RegardChanged,
    ThreatAnswered,
    WordTransmitted,
    YieldedSettled,
)
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.conduct.counting import conduct_moved
from app.apps.rpg.rules.people_memory import SETTLED_TAG

DACE, MARA, KIN = "npc:dace", "npc:mara", "npc:kin"
MEAL = 6  # a world with no meals on offer (economy/pricing.py)


def _simulation(**more) -> dict:
    people = {DACE: {"name": "Dace"}, MARA: {"name": "Mara Venn"}, KIN: {"name": "Lio Venn"}}
    for row in people.values():
        row["location_id"] = "loc:square"
    return {
        "tick": 10, "environment": {"absolute_minutes": 5 * 1440 + 600},
        "player_state": {"location_id": "loc:square", "level": 1, "party_state": {"companions": [], "max_size": 3}},
        "present_npc_state": {"location_id": "loc:square", "present_npc_ids": list(people)},
        "world_model": {"npcs": people, "locations": {"loc:square": {"name": "Square"}}, "items": []},
        "quest_state": {"quests": []}, **more,
    }


def _fought(*, hp: int = 0, active: bool = False, reason: str = "enemy_side_defeated", who: str = KIN) -> dict:
    return {"active": active, "ended_reason": reason, "encounter_id": "c:1", "participants": {
        "player": {"actor_id": "player", "side": "player", "hp": 30},
        who: {"actor_id": who, "npc_id": who, "kind": "person", "side": "enemy", "hp": hp, "max_hp": 12}}}


def _moved(simulation: dict, *changes, before: dict | None = None, player: bool = True) -> ConductMoved | None:
    made, lines = conduct_moved(simulation, list(changes), before=before, player=player)
    assert lines == [] and len(made) <= 1
    return made[0] if made else None


def _kinds(simulation: dict, *changes, **how) -> list[tuple[str, str]]:
    moved = _moved(simulation, *changes, **how)
    return [(deed.kind, deed.target) for deed in moved.deeds] if moved else []


def _attack(npc_id: str = KIN, **more) -> RegardChanged:
    return RegardChanged(npc_id=npc_id, name="x", delta=-30, reason="attacked", **more)


# -- the arithmetic ------------------------------------------------------------------------------------------------


def _after(part, *kinds: str, day: int = 0, **more) -> dict:
    return book.apply(part, ConductMoved(day=day, deeds=[ConductDeed(kind=kind, target="t", place="p", **more)
                                                       for kind in kinds]))


def test_four_plain_acts_earn_the_first_word_eleven_the_second_and_twenty_four_the_third() -> None:
    part, levels = {}, []
    for day in range(24):
        part = _after(part, "let_go", day=day)
        levels.append(part["words"]["mercy"])
    assert [levels.index(level) + 1 for level in (1, 2, 3)] == [4, 11, 24]


def test_killing_the_yielded_counts_in_full_and_small_mercies_carry_only_so_far() -> None:
    killed = _after({}, *["killed_yielded"] * 5)
    assert -480 < killed["scales"]["mercy"] < -460 and book.word("mercy", killed["words"]["mercy"]) == "Cruel"
    part = {}
    for day in range(40):
        part = _after(part, "walked_on", day=day)
    assert part["scales"]["mercy"] == book.SMALL_MOST


def test_the_same_kind_counts_half_the_second_time_and_then_not_until_tomorrow() -> None:
    once, twice, thrice = (_after({}, *["attacked"] * times)["scales"]["mercy"] for times in (1, 2, 3))
    assert once == -50 and twice == -50 - 25 * 950 // 1000 and thrice == twice
    assert _after(_after({}, *["attacked"] * 3), "attacked", day=1)["scales"]["mercy"] < thrice


def test_good_and_bad_acts_are_limited_apart_in_a_day() -> None:
    part = {"scales": {"mercy": 0, "honesty": 0, "generosity": 0, "loyalty": 0}}
    part = _after(part, "deceived", "lied", "deceived", "lied", "broke_promise", "bribed", "tried_to_steal")
    assert part["scales"]["honesty"] >= -book.DAY_MOST
    assert _after(part, "kept_promise")["scales"]["honesty"] == part["scales"]["honesty"] + 50


def test_stealing_and_giving_it_back_every_day_leads_nowhere_good() -> None:
    part = {}
    for day in range(60):
        part = _after(part, "stole", day=day, act_id=f"act:{day}")
        part = _after(part, "gave_back", day=day, act_id=f"act:{day}", share=1000)
    assert part["scales"]["honesty"] == 0 and part["scales"]["generosity"] < -900
    assert len(part["taken"]) == book.THEFTS_KEPT
    again = _after(part, "gave_back", day=61, act_id="act:59", share=1000)
    assert again["scales"]["honesty"] == 0  # no more than was left


def test_from_sixty_twelve_plain_acts_reach_the_middle_and_the_acts_stay_on_the_page() -> None:
    part = {"scales": {"mercy": -600}, "words": {"mercy": -2},
            "acts": {"mercy": {"up": [], "down": [{"kind": "killed_yielded", "whom": KIN, "weight": 120, "day": 0}]}}}
    for day in range(1, 13):
        part = _after(part, "let_go", day=day)
    assert part["scales"]["mercy"] == 0 and part["words"]["mercy"] == 0
    assert part["acts"]["mercy"]["down"][0]["whom"] == KIN and len(part["acts"]["mercy"]["up"]) == book.ACTS_KEPT


def test_a_word_goes_five_below_where_it_came() -> None:
    assert [book.level(value, held) for value, held in
            ((149, 0), (150, 0), (101, 1), (100, 1), (351, 2), (350, 2), (100, 3), (-150, 1), (-101, -1))] == [
                0, 1, 1, 0, 2, 1, 0, -1, -1]


# -- striking, threatening, sparing --------------------------------------------------------------------------------


def test_striking_someone_harmless_counts_once_and_they_are_remembered() -> None:
    moved = _moved(_simulation(), _attack(), _attack())
    assert [(deed.kind, deed.target, deed.place) for deed in moved.deeds] == [("attacked", KIN, "loc:square")]
    assert moved.day == 5 and moved.attacked == [KIN] and moved.settled == []


def test_a_danger_a_wanted_one_and_a_stranger_to_the_world_are_not_harmless() -> None:
    assert _moved(_simulation(), _attack(danger=True)) is None
    assert _moved(_simulation(), _attack("enemy:wolf")) is None
    # ... unless it was the hero who struck them first.
    first = _simulation(conduct_state=None)
    document, _ = reduce(_document(first), [ConductMoved(day=5, attacked=[KIN])])
    assert _kinds(document["simulation_state"], _attack(danger=True)) == [("attacked", KIN)]


def _document(simulation: dict) -> dict:
    simulation.pop("conduct_state", None)
    return {"manifest": {"id": "session:t"}, "simulation_state": simulation, "runtime_state": {"state_revision": 7},
            "state": {"party": [], "relationships": []}}


def test_a_threat_counts_once_a_person_and_only_outside_a_fight() -> None:
    told = [CheckResolved(kind="intimidate", target_id=KIN, natural=3, total=3, band="failure"),
            ThreatAnswered(npc_id=KIN, reaction="attack", day=5)]
    assert _kinds(_simulation(), *told) == [("threatened", KIN)]
    assert _kinds(_simulation(), *told, before=_simulation(combat_state=_fought(active=True, reason="", hp=5))) == []
    # Left standing in the last fight: a danger. Yielded: no longer one.
    assert _kinds(_simulation(), *told, before=_simulation(combat_state=_fought(hp=5, reason="party_fled"))) == []
    assert _kinds(_simulation(), *told, before=_simulation(combat_state=_fought())) == [("threatened", KIN)]


def test_mercy_is_chosen_or_walked_on_from_and_never_for_one_the_hero_struck_first() -> None:
    assert _kinds(_simulation(), YieldedSettled(npc_id=KIN, chosen=True)) == [("let_go", KIN)]
    assert _kinds(_simulation(), YieldedSettled(npc_id=KIN)) == [("walked_on", KIN)]
    document, _ = reduce(_document(_simulation()), [ConductMoved(day=2, attacked=[KIN])])
    moved = _moved(document["simulation_state"], YieldedSettled(npc_id=KIN, chosen=True))
    assert moved.deeds == [] and moved.settled == [KIN]


def test_no_one_is_merciful_while_away_but_who_was_struck_is_settled_all_the_same() -> None:
    assert _moved(_simulation(), YieldedSettled(npc_id=KIN), player=False) is None
    document, _ = reduce(_document(_simulation()), [ConductMoved(day=2, attacked=[KIN])])
    moved = _moved(document["simulation_state"], YieldedSettled(npc_id=KIN), player=False)
    assert moved.deeds == [] and moved.settled == [KIN]


def test_finishing_the_yielded_is_grave_whoever_began_it() -> None:
    done = [YieldedSettled(npc_id=KIN, finished=True), PersonFinished(npc_id=KIN, name="Lio Venn")]
    assert _kinds(_simulation(), *done) == [("killed_yielded", KIN)]


def test_let_go_and_struck_again_in_one_turn_is_remembered_as_struck() -> None:
    document, _ = reduce(_document(_simulation()), [ConductMoved(day=2, attacked=[KIN])])
    moved = _moved(document["simulation_state"], YieldedSettled(npc_id=KIN), _attack())
    assert moved.settled == [] and moved.attacked == [KIN]


def test_whoever_was_struck_long_ago_or_is_dead_is_forgotten_once_no_fight_holds_them() -> None:
    simulation = _simulation()
    simulation["environment"]["absolute_minutes"] = 40 * 1440
    document, _ = reduce(_document(simulation), [ConductMoved(day=5, attacked=[KIN, MARA, DACE]),
                                                 ConductMoved(day=20, attacked=["npc:gone"])])
    after = document["simulation_state"]
    after["combat_state"] = _fought(hp=4, reason="party_fled", who=MARA)
    after["world_model"]["npcs"]["npc:gone"] = {"name": "Gone", "dead": True}
    assert _moved(after).settled == [KIN, DACE, "npc:gone"]


# -- words, coin and things ----------------------------------------------------------------------------------------


def test_lies_and_bribes_count_once_a_turn() -> None:
    deceit = CheckResolved(kind="deceive", target_id=MARA, natural=3, total=3, band="success")
    assert _kinds(_simulation(), deceit) == [("deceived", MARA)]
    failed = LieExposed(lie_id="deny:w1:town", settlement="town", day=5, at_once=True)
    assert _kinds(_simulation(), failed, failed) == [("lied", "")]
    assert _kinds(_simulation(), failed.model_copy(update={"at_once": False})) == []
    denied = WordTransmitted(word_id="w1", transmission={"kind": "denied", "teller": "hero"})
    assert _kinds(_simulation(), denied) == [("lied", "")]
    offered = RegardChanged(npc_id=MARA, name="Mara", delta=-5, reason="politics:bribe_refused")
    assert _kinds(_simulation(), offered, offered) == [("bribed", MARA)]


def _theft(**more) -> ActCommitted:
    return ActCommitted(**{"act_id": "act:1", "law_id": "law:town", "kind": "theft", "place_id": "loc:stall",
                           "victim_id": MARA, "value": 30, "outcome": "done", "day": 5, "minute": 7800,
                           "taken": [{"item_id": "item:ring", "quantity": 1, "value": 30}], **more})


def test_a_theft_is_one_theft_and_a_failed_one_only_tried() -> None:
    moved = _moved(_simulation(), _theft())
    assert [(deed.kind, deed.target, deed.place, deed.act_id) for deed in moved.deeds] == [
        ("stole", MARA, "loc:stall", "act:1")]
    assert _kinds(_simulation(), _theft(outcome="failed", taken=[])) == [("tried_to_steal", MARA)]


def test_giving_back_is_the_share_of_what_was_taken_and_moves_honesty_only() -> None:
    document, _ = reduce(_document(_simulation()), [_theft(), ConductMoved(day=5, deeds=[
        ConductDeed(kind="stole", target=MARA, act_id="act:1")])])
    after = document["simulation_state"]
    back = ItemsReturned(owner_id=MARA, act_id="act:1", item_ids=["item:ring"], to="pocket", target=MARA)
    moved = _moved(after, back)
    assert [(deed.kind, deed.act_id, deed.share) for deed in moved.deeds] == [("gave_back", "act:1", 1000)]
    assert _kinds(after, back.model_copy(update={"by": "law"})) == []
    part = book.part_of(book.apply(after["conduct"], moved))
    assert part["scales"]["honesty"] == 0 and part["scales"]["generosity"] == -50


def test_a_gift_is_measured_in_meals_and_what_is_asked_for_is_none() -> None:
    def gave(worth: int, **more) -> ItemRemoved:
        return ItemRemoved(item_id="item:1", definition_id="def:bread", to_npc=MARA, worth=worth, **more)

    assert _kinds(_simulation(), gave(MEAL - 1)) == []
    assert _kinds(_simulation(), gave(MEAL)) == [("gift", MARA)]
    assert _kinds(_simulation(), gave(4), gave(2)) == [("gift", MARA)]  # one giving, two stacks
    assert _kinds(_simulation(), gave(10 * MEAL)) == [("great_gift", MARA)]
    asking = {"quests": [{"quest_id": "q1", "status": "active", "progress": {"stage": 0},
                          "steps": [{"conditions": [{"give": "def:bread", "target": MARA}]}]}]}
    assert _kinds(_simulation(), gave(MEAL), before=_simulation(quest_state=asking)) == []
    bringing = {"quests": [{**asking["quests"][0], "steps": [{"conditions": [{"hold": "def:bread"}, {"talk": MARA}]}]}]}
    assert _kinds(_simulation(), gave(MEAL), before=_simulation(quest_state=bringing)) == []
    member = _simulation()
    member["player_state"]["party_state"]["companions"] = [{"npc_id": MARA, "name": "Mara Venn"}]
    assert _kinds(member, gave(10 * MEAL)) == []


def test_a_wanted_one_delivered_alive_and_turning_oneself_in() -> None:
    delivered = PersonDelivered(npc_id=KIN, law_id="law:town")
    assert _kinds(_simulation(), delivered) == [("brought_in", KIN)]
    confessed = OffenceIdentified(law_id="law:town", incident_id="i1", how="confessed")
    assert _kinds(_simulation(), confessed, confessed) == [("confessed", "")]
    document, _ = reduce(_document(_simulation()), [ConductMoved(day=3, deeds=[ConductDeed(kind="confessed")])])
    assert _kinds(document["simulation_state"], confessed) == []


# -- promises, stories, plans --------------------------------------------------------------------------------------


def _promised(status: str, subject: str = "q1") -> MemoryNoted:
    return MemoryNoted(npc_id=MARA, memory_id=f"m:{SETTLED_TAG}:1:{subject}", kind="promised", status=status,
                       subject=subject, text="t")


def _log(status: str = "active", **more) -> dict:
    return {"quests": [{"quest_id": "q1", "lead_topic": "lead:1", "giver_id": MARA, "status": status, **more}]}


def test_a_promise_counts_once_a_quest_and_broken_only_when_the_hero_answers_for_it() -> None:
    simulation = _simulation(quest_state=_log())
    kept = [QuestStatusChanged(quest_id="q1", status="completed"), _promised("kept"), _promised("kept", "lead:1")]
    assert _kinds(simulation, *kept) == [("kept_promise", MARA)]
    for cause, counted in (("time", True), ("given_up", True), ("", False)):
        ended = QuestStatusChanged(quest_id="q1", status="failed", cause=cause)
        assert _kinds(simulation, ended, _promised("broken")) == ([("broke_promise", MARA)] if counted else [])
        assert _kinds(simulation, ended, _promised("broken"), player=False) == (
            [("broke_promise", MARA)] if cause == "time" else [])
    assert _kinds(simulation, *kept, player=False) == []
    assert _kinds(simulation, _promised("broken")) == []  # nothing ended: a line of talk says so


def test_of_two_quests_on_one_topic_each_promise_is_its_own_quests() -> None:
    two = [{"quest_id": quest_id, "lead_topic": "lead:1", "giver_id": MARA, "status": "active"} for quest_id in ("q1", "q2")]
    simulation = _simulation(quest_state={"quests": two})
    kept = QuestStatusChanged(quest_id="q1", status="completed")
    broken = QuestStatusChanged(quest_id="q2", status="failed", cause="time")
    lapsed = QuestStatusChanged(quest_id="q2", status="failed")  # nobody's fault
    assert _kinds(simulation, kept, broken, _promised("broken", "lead:1")) == [("broke_promise", MARA)]
    assert _kinds(simulation, broken, kept, _promised("kept", "lead:1")) == [("kept_promise", MARA)]
    assert _kinds(simulation, kept, broken, _promised("broken", "q1")) == []  # it names the one that was kept
    assert _kinds(simulation, kept, lapsed, _promised("broken", "lead:1")) == []
    done = [QuestStatusChanged(quest_id=quest_id, status="completed") for quest_id in ("q1", "q2")]
    named, topic = _promised("kept", "q2"), _promised("kept", "lead:1")
    assert _kinds(simulation, *done, topic, named) == [("kept_promise", MARA)] * 2


def test_a_companions_own_story_is_seen_through_with_them_along() -> None:
    simulation = _simulation(quest_state=_log(giver_id="", personal_of=DACE))
    done = QuestStatusChanged(quest_id="q1", status="completed")
    assert _kinds(simulation, done) == []
    simulation["player_state"]["party_state"]["companions"] = [{"npc_id": DACE, "name": "Dace"}]
    assert _kinds(simulation, done) == [("companion_story", DACE)]
    assert _kinds(simulation, done, before=_simulation(quest_state=_log("available"))) == []
    assert _kinds(simulation, done, player=False) == []


def test_informing_is_a_betrayal_only_of_those_who_let_the_hero_in_and_only_the_first_time() -> None:
    def before(part: str, *did: dict) -> dict:
        return _simulation(undertakings={"live": {"u1": {"id": "u1", "kind": "burgle", "hero": {
            "part": part, "did": list(did)}}}})

    told = HeroPartChanged(undertaking_id="u1", part="left", did={"move": "inform", "with": DACE}, day=5)
    assert _kinds(_simulation(), told, before=before("taking_part")) == [("informed", DACE)]
    assert _kinds(_simulation(), told, before=before("none")) == []
    assert _kinds(_simulation(), told, before=before("invited", {"move": "inform"})) == []


def test_paying_what_another_owes_is_a_gift_unless_the_hero_did_the_wrong() -> None:
    def before(about: str) -> dict:
        return _simulation(undertakings={
            "live": {"u1": {"id": "u1", "kind": "borrow", "why": {"trouble": "t1"}, "hero": {"part": "none"}}},
            "troubles": {"t1": {"id": "t1", "who": DACE, "about": about}}})

    paid = HeroPartChanged(undertaking_id="u1", part="none", did={"move": "answer_need", "with": DACE,
                                                                   "coins": 10 * MEAL}, day=5)
    assert _kinds(_simulation(), paid, before=before("npc:lender")) == [("great_gift", DACE)]
    assert _kinds(_simulation(), paid, before=before("hero")) == []


# -- the setting, and what never counts ----------------------------------------------------------------------------


def test_off_counts_nothing_and_still_remembers_whom_the_hero_struck() -> None:
    simulation = _simulation(campaign_rules={"settings": {"your_character": "off"}})
    moved = _moved(simulation, _attack(), _theft())
    assert moved.deeds == [] and moved.attacked == [KIN]
    assert _moved(simulation, _theft()) is None


def test_a_toll_a_trespass_and_the_hunters_bribe() -> None:
    assert _kinds(_simulation(), PurseChanged(delta_copper=-5, reason="toll"),
                  _theft(kind="trespass", taken=[])) == []
    assert _kinds(_simulation(), HuntersBribed(law_id="law:town", until=9000)) == [("bribed", "")]


# -- balance (section 8) -------------------------------------------------------------------------------------------


def _played(rates: dict[str, float], turns: int, *, seed: int) -> dict:
    rng, part = random.Random(seed), {}
    for turn in range(turns):
        kinds = [kind for kind, rate in rates.items() if rng.random() < rate]
        if kinds:
            part = _after(part, *kinds, day=turn // 8, act_id=f"act:{turn}")
    return book.part_of(part)


def _median(rows: list[dict], what: str, scale: str) -> int:
    return sorted(row[what][scale] for row in rows)[len(rows) // 2]


@pytest.mark.parametrize("turns", (300, 1000))
def test_a_neutral_player_holds_no_dark_word(turns: int) -> None:
    rates = {"attacked": 0.02, "let_go": 0.02, "lied": 0.02, "kept_promise": 0.02, "walked_on": 0.02,
             "threatened": 0.02}
    rows = [_played(rates, turns, seed=seed) for seed in range(300)]
    for scale in ("mercy", "honesty"):
        assert _median(rows, "words", scale) >= 0


def test_the_words_come_when_the_plan_says() -> None:
    rates = {"attacked": 0.08, "killed_yielded": 0.04, "threatened": 0.1, "stole": 0.1}
    cruel = [_played(rates, 80, seed=seed) for seed in range(200)]
    assert _median(cruel, "words", "mercy") <= -2
    talker = [_played({"deceived": 1 / 15}, 200, seed=seed) for seed in range(200)]
    assert _median(talker, "words", "honesty") <= -2
    giver = _after({}, "gift")
    for day in range(1, 365):
        giver = _after(giver, "gift", day=day)
    assert giver["scales"]["generosity"] == 300 and giver["words"]["generosity"] == 1

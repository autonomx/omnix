"""People who behave like real people (docs/rpg/design/real-people.md): the disposition, asks, paying, aimed checks,
what the line's writer is told, and the state they keep."""
from __future__ import annotations

import copy

import pytest

from app.apps.rpg.foundation.state.changes import (
    AskClosed,
    AskGranted,
    AskMade,
    AskMet,
    CheckResolved,
    ConversationEnded,
    ItemRemoved,
    KnowledgeShared,
    MannerLanded,
    PersonProfiled,
    PurseChanged,
    QuestStepCompleted,
    RegardChanged,
    StandingChanged,
    ThreatAnswered,
    TradeRemembered,
)
from app.apps.rpg.foundation.state import tries_book
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from tests.support.rpg_fights import fight
from app.apps.rpg.rules.dialogue import asks, disposition, threats
from app.apps.rpg.rules.crime import watch as _watch
from app.apps.rpg.rules.dialogue.plan import build_plan, line_keeps_the_plan, line_names_a_wrong_price, plan_changes
from app.apps.rpg.rules.dialogue.profiles import checked_profile, fold_person_profile, profile_of, told
from app.apps.rpg.rules.economy.asked_coin import pay_ask
from app.apps.rpg.rules.economy.trade import coins
from app.apps.rpg.rules.people_memory import witnessed
from app.apps.rpg.rules.quest.marks import marks_problem
from app.apps.rpg.rules.quest.progress import quest_progress

PELL, OREN, TAMSIN, STATIC = "npc:pell", "npc:oren", "npc:tamsin", "npc:static"
DEPOT = "fact:depot"
QUEST = "quest:borrowed-face"
TRACE = f"{QUEST}|trace|0"


def _profile(**traits: int) -> dict:
    return {"bio": "Came up from the Sumps after the flood.", "manner": "talks fast",
            "temperament": {"warmth": 3, "caution": 3, "greed": 3, "candour": 3, "temper": 3, **traits}}


def _simulation(*, silver: int = 10, profile: dict | None = None, present: tuple[str, ...] = (PELL, TAMSIN),
                trust: int = 0, quest_steps: list | None = None) -> dict:
    pell = {"name": "Pell Okafor", "role": "fence", "location_id": "loc:market",
            "secrets": ["Pell sold the hero's file to the Syndicate."]}
    if profile is not None:
        pell["profile"] = profile
    steps = quest_steps if quest_steps is not None else [
        {"id": "meet", "summary": "Meet Brother Static", "all_of": [{"talk": STATIC}]},
        {"id": "trace", "summary": "Have Tamsin run the trace", "all_of": [{"talk": TAMSIN}], "needs": "work",
         "weight": 3, "sent_by": STATIC},
    ]
    return {
        "tick": 10,
        "environment": {"absolute_minutes": 600},
        "player_state": {"location_id": "loc:market", "level": 1,
                         "inventory_state": {"currency": {"gold": 0, "silver": silver, "copper": 0}}},
        "present_npc_state": {"present_npc_ids": list(present)},
        "relationship_state": {PELL: {"trust": trust}},
        "world_model": {
            "npcs": {PELL: pell, TAMSIN: {"name": "Tamsin Vey", "role": "tracer", "location_id": "loc:market"},
                     STATIC: {"name": "Brother Static", "role": "priest", "location_id": "loc:chapel"},
                     OREN: {"name": "Oren Pike", "role": "framer", "location_id": "loc:market"}},
            "locations": {"loc:market": {"name": "Market"}, "loc:chapel": {"name": "Chapel"}},
            "knowledge": [{"npc_id": PELL, "facts": [
                {"fact_id": DEPOT, "text": "The depot floods at the night tide.", "shares": "freely", "weight": 3,
                 "topics": [DEPOT]},
                {"fact_id": "fact:weather", "text": "Rain comes at dusk.", "shares": "freely", "topics": ["fact:weather"]},
                {"fact_id": "fact:ledger", "text": "The ledger sits in locker nine.", "shares": "for_price",
                 "price": {"silver": 2}, "topics": ["fact:ledger"]},
            ]}],
        },
        "quest_state": {"quests": [{"quest_id": QUEST, "title": "Borrowed Face", "status": "active",
                                    "progress": {"stage": 1}, "steps": steps}]},
    }


def _document(simulation: dict) -> dict:
    return {"simulation_state": simulation, "runtime_state": {}, "state": {}}


def _apply(simulation: dict, changes: list) -> dict:
    document, _ = reduce(_document(copy.deepcopy(simulation)), changes)
    return document["simulation_state"]


# -- the disposition ------------------------------------------------------------------------------------------------


def test_a_weighed_fact_is_asked_for_and_a_light_one_is_told() -> None:
    simulation = _simulation()
    facts = {fact["fact_id"]: fact for fact in simulation["world_model"]["knowledge"][0]["facts"]}
    depot = disposition.decide(simulation, PELL, disposition.fact_subject(simulation, PELL, facts[DEPOT]))
    assert (depot.answer, depot.reason) == ("ask", "asks")
    assert depot.terms["coin"] == 18  # a meal (6 copper) x weight 3 x greed 3 / 3
    assert depot.terms["checks"] == {"persuade": 16, "intimidate": 16, "deceive": 16}
    light = disposition.decide(simulation, PELL, disposition.fact_subject(simulation, PELL, facts["fact:weather"]))
    assert light.answer == "give"


def test_a_priced_fact_asks_its_price_and_no_check() -> None:
    simulation = _simulation()
    ledger = simulation["world_model"]["knowledge"][0]["facts"][2]
    decision = disposition.decide(simulation, PELL, disposition.fact_subject(simulation, PELL, ledger))
    assert (decision.answer, decision.terms) == ("ask", {"coin": 20})


def test_warmth_and_trust_make_someone_give_and_a_cold_guarded_one_refuse() -> None:
    warm = _simulation(profile=_profile(warmth=5, caution=1), trust=60)
    fact = warm["world_model"]["knowledge"][0]["facts"][0]
    assert disposition.decide(warm, PELL, disposition.fact_subject(warm, PELL, fact)).answer == "give"
    cold = _simulation(profile=_profile(warmth=1, caution=5), trust=-10)
    assert disposition.decide(cold, PELL, disposition.fact_subject(cold, PELL, fact)).answer == "refuse"


def test_no_price_is_put_on_what_the_same_line_s_quest_step_tells() -> None:
    told = "The depot floods at the night tide, all of it."
    steps = [{"id": "meet", "summary": "Meet Brother Static", "all_of": [{"talk": STATIC}]},
             {"id": "ask", "summary": "Ask about the depot", "any_of": [{"told": told, "all_of": [{"talk": PELL}]}]}]
    simulation = _simulation(quest_steps=steps)
    simulation["world_model"]["knowledge"][0]["facts"][0]["topics"] = ["depot", "night tide"]
    plan = build_plan(simulation, PELL, "What of the depot?", topics=(DEPOT,), step=f"{QUEST}|ask|0", revision=7)
    assert (plan.asking, plan.reveals) == ((), ("The depot floods at the night tide.",))
    assert not [change for change in plan_changes(plan) if isinstance(change, AskMade)]
    steps[1]["any_of"][0]["told"] = "Pell shrugs."  # the step tells nothing of it: the ask stands
    assert build_plan(simulation, PELL, "What of the depot?", topics=(DEPOT,), step=f"{QUEST}|ask|0", revision=7).asking


def test_a_profile_is_read_at_three_until_one_arrives() -> None:
    simulation = _simulation()
    assert all(profile_of(simulation, PELL).trait(trait) == 3 for trait in ("warmth", "caution", "greed"))
    assert told(simulation, PELL, []) == {}


# -- asks -----------------------------------------------------------------------------------------------------------


def test_the_plan_makes_one_ask_and_reuses_it_at_the_same_terms() -> None:
    simulation = _simulation()
    plan = build_plan(simulation, PELL, "What about the depot?", topics=(DEPOT,), revision=7)
    made = [change for change in plan_changes(plan) if isinstance(change, AskMade)]
    assert len(made) == 1 and made[0].subject == DEPOT and made[0].ways["coin"] == 18
    assert "The depot floods" not in str(plan.context())  # withheld: not in the prompt
    assert not line_keeps_the_plan(plan, "Fine: the depot floods at the night tide.")
    later = _apply(simulation, made)
    again = build_plan(later, PELL, "The depot, then?", topics=(DEPOT,), revision=8)
    assert not [change for change in plan_changes(again) if isinstance(change, AskMade)]
    assert again.asking == plan.asking


def test_an_ask_is_shown_by_its_price_and_what_it_is_for() -> None:
    """"I buy a clean licence frame from Oren" was read as talk: the scene listed only "what Oren Pike wants"."""
    names = asks.ask_name(_simulation(), {"npc_id": PELL, "about": "Get a clean licence frame.",
                                          "ways": {"coin": 600, "checks": {"persuade": "fair"}}})
    assert names[0].startswith("pay Pell Okafor ") and names[0].endswith("for: Get a clean licence frame")
    assert "or convincing" in names[0] and "what Pell Okafor wants" in names


def test_a_haggle_won_brings_the_price_of_what_they_know_down_for_the_day() -> None:
    from app.apps.rpg.rules import routines

    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    ask_id = asks.payable_asks(held, PELL)[0]["ask_id"]
    held.setdefault("checks", {})["history"] = [
        {"kind": "haggle", "target_id": PELL, "band": "success", "minute": routines.clock(held)}]
    assert pay_ask(held, ask_id).changes[0].delta_copper == -16  # 18, less a tenth
    again = build_plan(held, PELL, "The depot?", topics=(DEPOT,), revision=8)
    assert "1 silver, 6 copper" in again.asking[0]["terms"]


def test_paying_meets_the_ask_and_the_next_line_grants_it() -> None:
    simulation = _simulation()
    plan = build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)
    held = _apply(simulation, plan_changes(plan))
    ask_id = asks.payable_asks(held, PELL)[0]["ask_id"]
    paid = pay_ask(held, ask_id)
    assert not paid.refused and paid.changes == [PurseChanged(delta_copper=-18, reason=f"ask:{ask_id}",
                                                                     counterparty="sink:ask")]
    after = _apply(held, paid.changes)
    met, said = asks.ask_consequences(after, paid.changes, revision=8)
    assert [type(change) for change in met] == [AskMet]
    assert len(said) == 1 and said[0].startswith("Pell Okafor has what they asked for") and "only to ask" in said[0]
    met_state = _apply(after, met)
    assert pay_ask(met_state, ask_id).refused  # no coin taken twice
    grant = build_plan(met_state, PELL, "Well?", revision=9)
    changes = plan_changes(grant)
    assert AskGranted(ask_id=ask_id) in changes
    assert any(isinstance(change, KnowledgeShared) for change in changes)
    assert "The depot floods at the night tide." in grant.reveals


def test_paying_is_refused_when_absent_or_short() -> None:
    simulation = _simulation(silver=1)
    plan = build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)
    held = _apply(simulation, plan_changes(plan))
    ask_id = asks.payable_asks(held, PELL)[0]["ask_id"]
    assert pay_ask(held, ask_id).refused  # 10 copper cannot cover 18
    gone = {**held, "present_npc_state": {"present_npc_ids": [TAMSIN]}}
    assert pay_ask({**gone, "player_state": _simulation()["player_state"]}, ask_id).refused


def test_an_open_fact_ask_lapses_at_the_end_of_the_day() -> None:
    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    tomorrow = {**held, "environment": {"absolute_minutes": 1440 + 600}}
    assert asks.payable_asks(tomorrow, PELL) == []
    plan = build_plan(tomorrow, PELL, "The depot?", topics=(DEPOT,), revision=20)
    changes = plan_changes(plan)
    assert isinstance(changes[0], AskClosed) and changes[0].reason == "lapsed"
    assert any(isinstance(change, AskMade) for change in changes)


def test_a_check_aimed_at_the_open_ask_meets_it() -> None:
    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    aim = disposition.aim(held, "persuade", PELL)
    assert aim.ask_id and aim.difficulty == 16 and aim.subject == DEPOT
    resolved = CheckResolved(kind="persuade", target_id=PELL, location_id="loc:market", natural=15, bonus=2, total=17,
                             difficulty=16, margin=1, band="success", skill="", minute=600, ask_id=aim.ask_id,
                             subject=DEPOT)
    met, _ = asks.ask_consequences(_apply(held, [resolved]), [resolved], revision=8)
    assert met == [AskMet(ask_id=aim.ask_id, way="persuade", met_at=600)]


def test_a_check_aimed_before_any_ask_makes_and_meets_it() -> None:
    simulation = _simulation()
    aim = disposition.aim(simulation, "persuade", PELL, topics=(DEPOT,))
    assert (aim.ask_id, aim.subject, aim.difficulty) == ("", DEPOT, 16)
    resolved = CheckResolved(kind="persuade", target_id=PELL, location_id="loc:market", natural=18, bonus=0, total=18,
                             difficulty=16, margin=2, band="success", skill="", minute=600, subject=DEPOT)
    changes, _ = asks.ask_consequences(_apply(simulation, [resolved]), [resolved], revision=8)
    assert [type(change) for change in changes] == [AskMade, AskMet]


def _plain(fact_id: str) -> disposition.Aim:
    """A plain check that names one of theirs: aimed at no ask, and it says what it was about."""
    return disposition.Aim(about=tries_book.about(fact_id))


def test_a_priced_fact_is_a_plain_check_and_a_light_one_aims_nothing() -> None:
    simulation = _simulation()
    assert disposition.aim(simulation, "persuade", PELL, topics=("fact:ledger",)) == _plain("fact:ledger")
    assert disposition.aim(simulation, "persuade", PELL, topics=("fact:weather",)) == _plain("fact:weather")


def test_two_weighed_subjects_ask_which() -> None:
    simulation = _simulation()
    simulation["world_model"]["knowledge"][0]["facts"].append(
        {"fact_id": "fact:vault", "text": "The vault code is old.", "shares": "freely", "weight": 4,
         "topics": ["fact:vault"]})
    assert disposition.aim(simulation, "persuade", PELL, topics=(DEPOT, "fact:vault")).question


def test_a_told_fact_is_no_subject_to_ask_which_about() -> None:
    simulation = _simulation()
    simulation["world_model"]["knowledge"][0]["facts"].append(
        {"fact_id": "fact:vault", "text": "The vault code is old.", "shares": "freely", "weight": 4,
         "topics": ["fact:vault"]})
    simulation["dialogue"] = {"known_facts": {PELL: [DEPOT]}}  # the depot was told already
    aim = disposition.aim(simulation, "persuade", PELL, topics=(DEPOT, "fact:vault"))
    assert not aim.question and aim.subject == "fact:vault"


def test_a_check_naming_nothing_of_theirs_falls_to_their_one_open_ask() -> None:
    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    ask_id = asks.payable_asks(held, PELL)[0]["ask_id"]
    assert disposition.aim(held, "persuade", PELL).ask_id == ask_id  # naming nothing
    assert disposition.aim(held, "persuade", PELL, topics=("loc:market",)).ask_id == ask_id  # nothing of theirs
    assert disposition.aim(held, "persuade", PELL, step="quest:none|x|0").ask_id == ask_id  # a step not theirs
    assert disposition.aim(held, "haggle", PELL) == disposition.Aim()  # not a talk check


def test_a_check_naming_one_of_theirs_that_cannot_be_asked_for_is_a_plain_check() -> None:
    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    assert asks.payable_asks(held, PELL)
    for topic in ("fact:ledger", "fact:weather"):  # priced, and given freely: neither meets the depot ask
        assert disposition.aim(held, "persuade", PELL, topics=(topic,)) == _plain(topic), topic


# -- gated ways -----------------------------------------------------------------------------------------------------


def test_a_gated_way_is_not_carried_until_the_ask_is_met() -> None:
    simulation = _simulation(present=(TAMSIN,))
    plan = build_plan(simulation, TAMSIN, "Run the trace for me.", step=TRACE, revision=7)
    assert plan.step == ""
    made = [change for change in plan_changes(plan) if isinstance(change, AskMade)]
    assert made and made[0].subject == TRACE and made[0].kind == "way"
    held = _apply(simulation, made)
    met = _apply(held, [AskMet(ask_id=made[0].ask_id, way="coin", met_at=610)])
    again = build_plan(met, TAMSIN, "Well?", revision=9)
    assert again.step == TRACE  # the met way, carried on the next line though the line names no step
    # the coin handed over, the turn says it is for the hero to ask again
    paid = [PurseChanged(delta_copper=-5, reason=f"ask:{made[0].ask_id}")]
    _, said = asks.ask_consequences(_apply(held, paid), paid, revision=8)
    assert said == ["Tamsin Vey has what they asked for, and will answer now: you have only to ask again."]


def test_what_is_wanted_first_is_named_by_the_way_and_offered_as_cards() -> None:
    """Edric was asked about the whole step's summary, said that he knew nothing, and the screen offered only the same
    question again (the Hollowmere playtest)."""
    from app.apps.rpg.session.turn.suggestions import suggestions

    simulation = _simulation(present=(TAMSIN,))
    quest = simulation["quest_state"]["quests"][0]
    step = quest["steps"][int(quest["progress"]["stage"])]
    quest["steps"][int(quest["progress"]["stage"])] = {"id": step["id"], "summary": "Set the trace against something", "any_of": [
        {"label": "press Tamsin on the trace", "all_of": [{"talk": TAMSIN}], "needs": "work"},
        {"label": "search the depot", "all_of": [{"reach": "loc:depot"}]}]}
    address = f"{QUEST}|{step['id']}|0"
    plan = build_plan(simulation, TAMSIN, "Run the trace for me.", step=address, revision=7)
    made = [change for change in plan_changes(plan) if isinstance(change, AskMade)]
    assert made[0].subject == address and made[0].about == "press Tamsin on the trace"
    offered = [row for row in suggestions(_document(_apply(simulation, made))) if row.group == "story"]
    actions = {row.action["family"]: row.action for row in offered if "Tamsin" in row.label}
    assert actions["pay"]["target_id"] == made[0].ask_id and "talk" not in actions
    assert actions["check"]["check"] == "persuade" and actions["check"]["slots"] == {"step": address}
    # met, the line is told what was paid for, in the way's own words: he took the coin and still wasn't convinced
    quest["steps"][int(quest["progress"]["stage"])]["any_of"][0]["told"] = "Tamsin runs the trace."
    met = _apply(simulation, [*made, AskMet(ask_id=made[0].ask_id, way="coin", met_at=610)])
    paid = build_plan(met, TAMSIN, "Run it, then.", step=address, revision=9)
    assert paid.granted == ("press Tamsin on the trace",) and paid.settled_now[0]["done"] == "press Tamsin on the trace"


def test_a_way_ask_is_granted_when_its_step_completes_and_moot_when_another_way_does() -> None:
    simulation = _simulation(present=(TAMSIN,))
    made = [change for change in plan_changes(build_plan(simulation, TAMSIN, "Trace?", step=TRACE, revision=7))
            if isinstance(change, AskMade)]
    met = _apply(simulation, [*made, AskMet(ask_id=made[0].ask_id, way="coin", met_at=610)])
    done = QuestStepCompleted(quest_id=QUEST, stage=2, step_id="trace", next_objective="")
    changes, _ = asks.ask_consequences(met, [done], revision=9)
    assert AskGranted(ask_id=made[0].ask_id) in changes
    moved = {**met, "quest_state": {"quests": [{**met["quest_state"]["quests"][0], "progress": {"stage": 2}}]}}
    closed, _ = asks.ask_consequences(moved, [], revision=9)
    assert closed == [AskClosed(ask_id=made[0].ask_id, reason="moot")]


def test_a_sender_makes_the_check_one_step_easier_and_adds_willingness() -> None:
    simulation = _simulation(present=(TAMSIN,))
    simulation["quest_state"]["quests"][0]["progress"] = {"stage": 1}
    from app.apps.rpg.rules.quest.marks import open_way

    way = open_way(simulation, TRACE)
    subject = disposition.way_subject(simulation, way)
    assert subject.referred
    assert disposition.check_difficulty(simulation, TAMSIN, subject, "persuade") == 13
    plan = build_plan(simulation, TAMSIN, "Static sent me.", revision=7)
    assert plan.sent_by == ("Brother Static",) and plan.context()["expects_the_hero_sent_by"] == ["Brother Static"]
    assert build_plan(simulation, PELL, "Hello.", revision=7).sent_by == ()


def test_a_storys_thing_is_bought_from_the_one_who_has_it() -> None:
    """The Hollowmere playtest: "I buy a chit from Dunmore Rell", a step's own words, was told he sells nothing."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
    from app.apps.rpg.rules.quest.marks import open_ways
    from app.apps.rpg.session.turn.intent_quests import sold_by_step

    simulation = _simulation(quest_steps=[{"id": "frame", "summary": "Get a frame", "all_of": [{"talk": OREN}],
                                           "needs": "item", "gives": ["item:frame"], "price": {"silver": 3}}],
                             present=(PELL, OREN))
    simulation["quest_state"]["quests"][0]["progress"] = {"stage": 0}
    simulation["world_model"]["items"] = [{"id": "item:frame", "name": "Clean Licence Frame"}]
    scene = SceneView(entities=(SceneEntity(OREN, "person", ("Oren Pike",), here=True),
                                SceneEntity("offer:frame", "offer", ("Window frame",), here=True)))
    way, = open_ways(simulation)

    def read(text: str, target: str = OREN):
        return sold_by_step([IntentCandidate(family="buy", target_id=target)], scene, text, simulation)

    said = read("I buy the frame from Oren Pike")
    assert (said.family, said.target_id, said.slots.step) == ("talk", OREN, way.address)
    assert read("Can I buy the frame?") is None and read("I buy a lantern from Oren") is None
    assert read("I buy the window frame", "offer:frame") is None  # that one is for sale as anything is
    asked = _apply(simulation, plan_changes(
        build_plan(simulation, OREN, "I need the frame.", step=way.address, revision=7)))
    row, = asks.payable_asks(asked, OREN)
    paid = sold_by_step([IntentCandidate(family="buy", target_id=OREN)], scene, "I buy the frame", asked)
    assert (paid.family, paid.target_kind, paid.target_id) == ("pay", "ask", row["ask_id"])
    # The coin and the thing change hands together: "ask again" came between them, and the asking was then spent on it.
    coin = [PurseChanged(delta_copper=-30, reason=f"ask:{row['ask_id']}")]
    after = _apply(asked, coin)
    done, _ = quest_progress(after, coin, lambda quest: ([], ""))
    assert [change.step_id for change in done if isinstance(change, QuestStepCompleted)] == ["frame"]
    changes, said = asks.ask_consequences(after, [*coin, *done], revision=8)
    assert AskGranted(ask_id=row["ask_id"]) in changes and said == []


def test_a_deed_in_a_steps_own_words_is_the_try_it_asks_for() -> None:
    """The Hollowmere playtest: "I turn the listening cups over before Hollis can pour them", one of the two ways an
    act could end, was told as a gesture that changed nobody's mind."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, SceneEntity, SceneView
    from app.apps.rpg.session.turn.intent_quests import tried_by_step

    ways = [{"all_of": [{"talk": PELL}], "label": "let the boat be unloaded", "told": "The crate is landed."},
            {"all_of": [{"check": "persuade", "target": OREN}], "label": "turn the cups over before they are poured",
             "told": "The lots are stopped."}]
    simulation = _simulation(quest_steps=[{"id": "end", "summary": "The lots are at the table", "any_of": ways}],
                             present=(PELL, OREN))
    simulation["quest_state"]["quests"][0]["progress"] = {"stage": 0}

    def read(text: str, family: str = "attempt", here: bool = True):
        scene = SceneView(entities=(SceneEntity(OREN, "person", ("Oren Pike",), here=here),))
        return tried_by_step(IntentCandidate(family=family), scene, text, simulation)

    said = read("I turn the listening cups over before Oren can pour them")
    assert (said.family, said.target_id, said.reason) == ("check", OREN, "check:persuade")
    assert read("I turn my coat inside out") is None and read("I drink from the cups") is None
    assert read("I turn the cups over", family="look") is None
    assert read("I turn the cups over", family="check").target_id == OREN  # tried, by the reader, as a sneaking
    assert read("I turn the cups over", family="wait").target_id == OREN  # "I watch the tables until a buyer comes"
    assert read("I turn the cups over", family="use_item").target_id == OREN  # or as a use of a cup the hero carries
    assert read("I creep up and turn the cups over", family="check") is None
    assert read("I turn the cups over before they are poured", here=False) is None
    # What the way asks to have in hand besides comes first in the line, and the reader takes it for the act: "I read the
    # lifted copy-stub aloud at the gate, for everyone to hear, and persuade Gannet to stand by the count" was a look.
    ways[1]["all_of"].append({"hold": "item:cups"})
    line = "I show the listening cups about, turn them over before they are poured, and persuade Oren to stop the lots"

    def shown(item: str) -> IntentCandidate | None:
        scene = SceneView(entities=(SceneEntity(OREN, "person", ("Oren Pike",), here=True),))
        return tried_by_step(IntentCandidate(family="look", target_id=item), scene, line, simulation)

    assert shown("item:cups") is None  # not in hand yet: nothing to show
    simulation["player_state"].setdefault("inventory_state", {})["items"] = [{"item_id": "item:cups", "name": "Listening cups"}]
    assert (shown("item:cups").target_id, shown("item:cups").reason) == (OREN, "check:persuade")
    assert shown("item:boots") is None

    # Said to them, it is the try too: "Bring the return-page to the vote yourself" was talk that asked nothing.
    def told(text: str, asks: bool = False, target: str = OREN) -> IntentCandidate | None:
        scene = SceneView(entities=(SceneEntity(OREN, "person", ("Oren Pike",), here=True),))
        return tried_by_step(IntentCandidate(family="talk", target_id=target, asks=asks), scene, text, simulation)

    assert told("Turn the cups over yourself, Oren, before they are poured").reason == "check:persuade"
    assert told("Will you turn the cups over before they are poured?", asks=True).target_id == OREN
    assert told("Who turned the cups over before they were poured?", asks=True) is None
    assert told("Turn the cups over before they are poured", target=PELL) is None and told("A cold night, Oren") is None


# -- marks at publication and the fold ------------------------------------------------------------------------------


@pytest.mark.parametrize(("step", "conditions", "problem"), [
    ({"needs": "work"}, [{"reach": "loc:market"}], "way_needs_without_talk"),
    ({"needs": "item", "gives": ["item:frame"]}, [{"talk": OREN}], "an item way has no price"),
    ({"needs": "item", "gives": ["item:none"], "price": {"silver": 3}}, [{"talk": OREN}],
     "an item way gives no item of the world"),
    ({"needs": "item", "gives": ["item:frame"], "arranged": True}, [{"talk": OREN}], ""),
    ({"sent_by": "npc:nobody"}, [{"talk": OREN}], "sent_by names no person of the world"),
])
def test_marks_are_checked_alike(step: dict, conditions: list, problem: str) -> None:
    assert marks_problem(step, 0, conditions, people={OREN, STATIC}, items={"item:frame"}) == problem


def test_sent_by_must_name_someone_of_an_earlier_step() -> None:
    assert marks_problem({"sent_by": STATIC}, 0, [{"talk": OREN}], people={OREN, STATIC}, items=set(),
                         earlier={OREN}) == "sent_by names no one of an earlier step"


# -- profiles -------------------------------------------------------------------------------------------------------


def test_a_profile_naming_a_secret_or_out_of_range_is_refused() -> None:
    world = _simulation()["world_model"]
    assert checked_profile(_profile(warmth=7), world, [])[1] == "trait warmth is not 1 to 5"
    secret = {**_profile(), "bio": "He sold the hero's file to the Syndicate."}
    assert checked_profile(secret, world, ["Pell sold the hero's file to the Syndicate."])[1] == "it names a secret"


def test_a_profile_folds_in_once_and_is_told_in_words() -> None:
    simulation = _simulation()
    folded = fold_person_profile(_document(simulation), {"npc_id": PELL, "profile": _profile(warmth=1, greed=5)})
    changes = folded.changes
    assert isinstance(changes[0], PersonProfiled)
    after = _apply(simulation, changes)
    assert profile_of(after, PELL).trait("greed") == 5
    words = told(after, PELL, [])
    assert words["bio"].startswith("Came up") and not any(char.isdigit() for char in words["temperament"])
    assert fold_person_profile(_document(after), {"npc_id": PELL, "profile": _profile()}).changes == []
    with pytest.raises(ChangeRejected):
        reduce(_document(after), [changes[0]])


# -- the reducer ----------------------------------------------------------------------------------------------------


def test_an_ask_moves_open_met_granted_and_never_back() -> None:
    simulation = _simulation()
    made = AskMade(ask_id="ask:1", npc_id=PELL, subject=DEPOT, kind="fact", about="the depot", ways={"coin": 5},
                   made_at=600, expires_at=1440)
    opened = _apply(simulation, [made])
    with pytest.raises(ChangeRejected):  # one unresolved ask per person and subject
        reduce(_document(opened), [made.model_copy(update={"ask_id": "ask:2"})])
    with pytest.raises(ChangeRejected):  # granted only once met
        reduce(_document(opened), [AskGranted(ask_id="ask:1")])
    met = _apply(opened, [AskMet(ask_id="ask:1", way="coin", met_at=610)])
    with pytest.raises(ChangeRejected):  # met only once
        reduce(_document(met), [AskMet(ask_id="ask:1", way="persuade", met_at=620)])
    granted = _apply(met, [AskGranted(ask_id="ask:1")])
    assert granted["npc_asks"]["ask:1"]["status"] == "granted"
    with pytest.raises(ChangeRejected):
        reduce(_document(granted), [AskClosed(ask_id="ask:1", reason="moot")])


def test_a_conversation_ended_brushes_the_hero_off_but_a_met_ask_is_still_granted() -> None:
    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    ask_id = asks.payable_asks(held, PELL)[0]["ask_id"]
    ended = _apply(held, [AskMet(ask_id=ask_id, way="coin", met_at=610), ConversationEnded(npc_id=PELL, until=1440)])
    plan = build_plan(ended, PELL, "Well?", revision=9)
    assert plan.brushed and AskGranted(ask_id=ask_id) in plan_changes(plan)


# -- the line -------------------------------------------------------------------------------------------------------


def test_a_line_naming_another_price_is_caught() -> None:
    simulation = _simulation()
    plan = build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)
    assert plan.asking and "1 silver, 8 copper" in plan.asking[0]["terms"]
    assert not line_names_a_wrong_price(plan, "One silver and eight copper, then: 1 silver, 8 copper.")
    assert line_names_a_wrong_price(plan, "Five silver and it's yours.")


def test_a_price_the_plan_gives_elsewhere_is_no_wrong_price() -> None:
    simulation = _simulation()
    plan = build_plan(simulation, PELL, "And the ledger?", topics=("fact:ledger",), revision=7)
    assert any("2 silver" in row for row in plan.for_a_price)
    assert not line_names_a_wrong_price(plan, "Where the ledger sits? That's 2 silver, friend.")
    assert line_names_a_wrong_price(plan, "Where the ledger sits? That's 7 silver, friend.")


def test_a_refusal_to_come_down_and_what_the_scene_said_are_no_wrong_price() -> None:
    plan = build_plan(_simulation(), PELL, "The depot?", topics=(DEPOT,), revision=7)  # the ask: 1 silver, 8 copper
    assert not line_names_a_wrong_price(plan, "Not one copper less, and not a single silver off.")
    assert line_names_a_wrong_price(plan, "One copper less, then.")
    assert line_names_a_wrong_price(plan, "No nine silver, no talk.")  # a demand, not a refusal to come down
    assert line_names_a_wrong_price(plan, "Fourteen silvers and it's yours.")  # plurals and the teens are read
    # An amount only heard (the hero's offer, an earlier line) may be turned down beside the real price, never taken
    # or repeated alone.
    scene = ('{"earlier": "Fifty silver might loosen my tongue."}',)
    assert line_names_a_wrong_price(plan, "Fifty silver, like I said.", also=scene)
    assert not line_names_a_wrong_price(plan, "Fifty silver? I said 1 silver, 8 copper.", also=scene)
    offer = build_plan(_simulation(), PELL, "I'll give you five silver for the depot.", topics=(DEPOT,), revision=7)
    assert line_names_a_wrong_price(offer, "Five silver it is, then.")
    assert not line_names_a_wrong_price(offer, "Five silver? It's 1 silver, 8 copper, friend.")
    assert not line_names_a_wrong_price(build_plan(_simulation(), PELL, "Hello.", revision=7), "A hundred gold "
                                        "wouldn't buy that view.")  # no price at stake: nothing to get wrong


def test_a_refusal_or_a_brush_off_sets_no_price_of_its_own() -> None:
    simulation = _simulation(profile=_profile(warmth=1, caution=5))  # a cold clerk: the depot is refused
    plan = build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)
    assert plan.refusing and not plan.asking
    assert line_names_a_wrong_price(plan, "Fifty silver might loosen my tongue.")
    closed = _apply(_simulation(), [ConversationEnded(npc_id=PELL, until=1440)])
    brushed = build_plan(closed, PELL, "The depot?", topics=(DEPOT,), revision=7)
    assert brushed.brushed and line_names_a_wrong_price(brushed, "Come back with ten silver.")
    # The hero's offer, turned down where no price is set, is no price of theirs.
    offered = build_plan(simulation, PELL, "I'll give you ten silver to tell me about the depot.", topics=(DEPOT,),
                         revision=7)
    for line in ("Keep your ten silver. I'm not saying.", "Not for ten silver."):
        assert not line_names_a_wrong_price(offered, line), line
    pressed = build_plan(closed, PELL, "Twenty silver for five minutes?", revision=7)
    assert not line_names_a_wrong_price(pressed, "Keep your twenty silver. Go.")


def test_a_line_that_gives_what_was_paid_for_asks_no_price_again() -> None:
    # Found in a real Vesper-9 run (2026-12-09): the hero bought from Pell to meet his ask, and on the line that
    # granted it Pell asked for the same toll again, which the scene had said before.
    simulation = _simulation()
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    ask_id = asks.payable_asks(held, PELL)[0]["ask_id"]
    met = _apply(held, [AskMet(ask_id=ask_id, way="buy", met_at=610)])
    plan = build_plan(met, PELL, "So. The depot?", revision=9)
    assert plan.granted and not plan.asking
    scene = ('{"earlier": "That is not free. One silver and eight copper, and then we talk."}',)
    assert line_names_a_wrong_price(plan, "Still the same toll, 1 silver, 8 copper.", also=scene)
    assert line_names_a_wrong_price(plan, "Eight coppers first.", also=scene)
    assert not line_names_a_wrong_price(plan, "Fair's fair. Here's what I saw.", also=scene)


def test_the_amount_reading_tells_coin_from_metal_and_a_refusal_from_a_question() -> None:
    plan = build_plan(_simulation(), PELL, "The depot?", topics=(DEPOT,), revision=7)  # the ask: 1 silver, 8 copper
    assert not line_names_a_wrong_price(plan, "Two silver rings won't buy it; 1 silver, 8 copper will.")
    assert not line_names_a_wrong_price(plan, "Not one copper less, no matter how you ask.")
    assert not line_names_a_wrong_price(plan, "Not one copper. No.")
    assert line_names_a_wrong_price(plan, "Why not ten silver?")  # a counter-price, not a refusal
    # A price is read whole: part of it is another amount (a real Vesper-9 run, 2026-12-09: "buy eight copper's
    # worth of stock" for 1 silver, 8 copper).
    assert not line_names_a_wrong_price(plan, "One silver and eight copper, or buy as much of my stock.")
    assert line_names_a_wrong_price(plan, "One silver and eight copper, or buy eight copper's worth of stock.")
    assert line_names_a_wrong_price(plan, "Just the eight copper, then.")
    # "A silver" is one silver (Pell's own words in that run), and the metal is still the metal.
    assert not line_names_a_wrong_price(plan, "A silver and eight coppers, and then we talk.")
    assert not line_names_a_wrong_price(plan, "Not a silver less. 1 silver, 8 copper.")
    assert not line_names_a_wrong_price(plan, "A silver locket won't do it; 1 silver, 8 copper will.")
    assert line_names_a_wrong_price(plan, "A silver and it's yours.")


def test_someone_with_no_part_in_an_errand_is_not_told_it() -> None:
    simulation = _simulation(present=(OREN,))
    plan = build_plan(simulation, OREN, "Anything for me?", revision=7)
    assert not plan.hero_quests


# -- version 2: buying first and favours ------------------------------------------------------------------------------


def _trader(simulation: dict) -> dict:
    world = simulation["world_model"]
    world["providers"] = {PELL: {"provider_id": PELL, "provider_name": "Pell Okafor", "location_id": "loc:market"}}
    world["offers"] = {PELL: [{"offer_id": "offer:lamp", "label": "a lamp", "price": {"silver": 1}}]}
    return simulation


def test_a_trader_takes_a_purchase_of_at_least_the_amount() -> None:
    simulation = _trader(_simulation())
    plan = build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)
    held = _apply(simulation, plan_changes(plan))
    row = asks.payable_asks(held, PELL)[0]
    assert row["ways"]["buy"] == 18 and "buying 1 silver, 8 copper of their goods" in asks.describe(row)
    short = [TradeRemembered(provider_id=PELL, provider_name="Pell Okafor", deal="bought", what="a lamp", copper=10)]
    assert asks.ask_consequences(_apply(held, short), short, revision=8)[0] == []
    # A seller is matched by id: another of the same name, and selling to Pell, buy nothing of Pell's.
    others = [TradeRemembered(provider_id=OREN, provider_name="Pell Okafor", deal="bought", what="a lamp", copper=50),
              TradeRemembered(provider_id=PELL, provider_name="Pell Okafor", deal="sold", what="a knife", copper=50)]
    assert asks.ask_consequences(_apply(held, others), others, revision=8)[0] == []
    bought = [*short, TradeRemembered(provider_id=PELL, provider_name="Pell", deal="bought", what="a rope", copper=10)]
    met, _ = asks.ask_consequences(_apply(held, bought), bought, revision=8)
    assert met == [AskMet(ask_id=row["ask_id"], way="buy", met_at=600)]


def test_a_favour_is_met_by_giving_the_item_the_profile_names() -> None:
    simulation = _simulation(profile={**_profile(), "favour_item": "item:stim"})
    simulation["world_model"]["items"] = [{"id": "item:stim", "name": "stim patch"}]
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    row = asks.payable_asks(held, PELL)[0]
    assert row["ways"]["favour"] == {"item": "item:stim", "name": "stim patch"}
    assert "bringing them stim patch" in asks.describe(row)
    other = [ItemRemoved(item_id="item:stim", to_npc=TAMSIN)]
    assert asks.ask_consequences(held, other, revision=8)[0] == []  # the pack's change is the item rule's
    given = [ItemRemoved(item_id="item:stim", to_npc=PELL)]
    assert asks.ask_consequences(held, given, revision=8)[0] == [
        AskMet(ask_id=row["ask_id"], way="favour", met_at=600)]


def test_a_favour_naming_no_item_of_the_world_is_no_way() -> None:
    simulation = _simulation(profile={**_profile(), "favour_item": "item:unknown"})
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    assert "favour" not in asks.payable_asks(held, PELL)[0]["ways"]


# -- version 2: the hero's manner, and how they are right now ---------------------------------------------------------


def test_a_soft_spot_lands_once_a_day_and_counts_on_the_same_line() -> None:
    simulation = _simulation(profile={**_profile(), "soft_spots": ["flattering"], "sore_spots": ["blunt"]})
    plan = build_plan(simulation, PELL, "What a fine stall you keep.", manner="flattering", revision=7)
    assert plan.landed == (MannerLanded(npc_id=PELL, manner="flattering", points=1, day=0),)
    assert plan_changes(plan)[0] == plan.landed[0]
    assert plan.context()["how_the_hero_came_across"] == "flattering, and it pleased them"
    after = _apply(simulation, plan_changes(plan))
    assert disposition.manner_today(after, PELL) == 1  # day 0 counts
    assert build_plan(after, PELL, "Truly fine.", manner="flattering", revision=8).landed == ()  # once a day
    sore = build_plan(after, PELL, "Just tell me.", manner="blunt", revision=8)
    assert sore.landed[0].points == -1
    assert build_plan(after, PELL, "Hello.", manner="plain", revision=8).landed == ()
    fact = disposition.fact_subject(simulation, PELL, simulation["world_model"]["knowledge"][0]["facts"][0])
    assert disposition.willingness(simulation, PELL, fact, landing=1) == disposition.willingness(simulation, PELL,
                                                                                                fact) + 1


def test_rudeness_to_a_hot_temper_costs_two_and_the_day_is_capped() -> None:
    profile = disposition.profile_of(_simulation(profile=_profile(temper=4)), PELL)
    assert disposition.manner_points(profile, "rude") == -2
    assert disposition.manner_points(disposition.profile_of(_simulation(), PELL), "rude") == 0
    simulation = _simulation()
    changes = [MannerLanded(npc_id=PELL, manner=manner, points=-2, day=0) for manner in ("rude", "pushy")]
    assert disposition.manner_today(_apply(simulation, changes), PELL) == -3
    tomorrow = {**_apply(simulation, changes), "environment": {"absolute_minutes": 1440 + 600}}
    assert disposition.manner_today(tomorrow, PELL) == 0


def test_a_spot_is_soft_or_sore_never_both() -> None:
    profile = disposition.profile_of(
        _simulation(profile={**_profile(), "soft_spots": ["joking"], "sore_spots": ["joking", "rude"]}), PELL)
    assert profile.soft_spots == ("joking",) and profile.sore_spots == ("rude",)


def test_someone_selling_where_they_work_is_busy_and_otherwise_at_ease() -> None:
    assert disposition.state_of_mind(_trader(_simulation()), PELL) == "busy"
    assert disposition.state_of_mind(_simulation(), PELL) == "at ease"
    assert build_plan(_simulation(), PELL, "Hello.", revision=7).context()["right_now"] == "at ease"


def test_someone_the_heros_words_woke_is_told_as_woken() -> None:
    simulation = _trader(_simulation())
    here = next(iter(simulation["world_model"]["locations"]))
    simulation["world_model"]["routines"] = [{"npc_id": PELL, "schedule": [
        {"from_hour": 23, "to_hour": 6, "location_id": here, "state": "asleep", "activity": "asleep"},
        {"from_hour": 6, "to_hour": 23, "location_id": here, "activity": "at the stall"}]}]
    simulation["environment"] = {"absolute_minutes": 60}
    assert disposition.state_of_mind(simulation, PELL) == "asleep until the hero's words woke them"
    simulation["environment"] = {"absolute_minutes": 12 * 60}
    assert disposition.state_of_mind(simulation, PELL) != "asleep until the hero's words woke them"


# -- version 2: a threat that goes wrong (Q-137) ----------------------------------------------------------------------


def test_the_reaction_follows_temperament_and_protection() -> None:
    def reaction(protected: bool = False, watch: bool = True, **traits: int) -> str:
        return threats.reaction_of(disposition.profile_of(_simulation(profile=_profile(**traits)), PELL),
                                   protected=protected, watch=watch)

    assert reaction(temper=5, caution=1) == "attack"
    assert reaction(temper=5, caution=1, protected=True) == "guard"
    assert reaction(temper=5, caution=1, protected=True, watch=False) == "ended"
    assert reaction(temper=4, caution=3) == "guard"
    assert reaction(temper=2, caution=4) == "guard"
    assert reaction(temper=4, caution=4, watch=False) == "ended"
    assert reaction() == "ended"


def test_only_an_intimidate_that_fails_outright_on_a_person_here_sets_it_off() -> None:
    simulation = _simulation()
    assert threats.sets_off(simulation, PELL, kind="intimidate", band="failure")
    assert not threats.sets_off(simulation, PELL, kind="intimidate", band="cost")
    assert not threats.sets_off(simulation, PELL, kind="persuade", band="failure")
    assert not threats.sets_off(simulation, OREN, kind="intimidate", band="failure")  # not here
    fighting = {**simulation, "combat_state": {"active": True}}
    assert not threats.sets_off(fighting, PELL, kind="intimidate", band="failure")
    simulation["world_model"]["npcs"][PELL]["stranger"] = "enc:1"
    assert not threats.sets_off(simulation, PELL, kind="intimidate", band="failure")


def test_a_mild_person_ends_the_conversation_until_the_next_day() -> None:
    changes, lines, minutes = threats.answer_threat(_simulation(), PELL, turn_key="5")
    assert changes == [ThreatAnswered(npc_id=PELL, reaction="ended", day=0),
                       ConversationEnded(npc_id=PELL, until=1440)]
    assert minutes == 0 and "won't hear another word" in lines[0]
    after = _apply(_simulation(), changes)
    assert disposition.conversation_ended(after, PELL)
    assert not disposition.conversation_ended({**after, "environment": {"absolute_minutes": 1440}}, PELL)


def test_a_hot_reckless_person_attacks_and_the_hero_bears_no_blame() -> None:
    simulation = _simulation(profile=_profile(temper=5, caution=1))
    changes, lines, _ = threats.answer_threat(simulation, PELL, turn_key="5")
    assert changes[0] == ThreatAnswered(npc_id=PELL, reaction="attack", day=0)
    assert not [change for change in changes if isinstance(change, RegardChanged)]
    after = _apply(simulation, changes)
    assert after["combat_state"]["active"] is True
    assert after["combat_state"]["current_actor_id"] == "player"  # a confrontation: the hero chooses first
    assert "comes at you" in lines[0]


def _watched(simulation: dict) -> dict:
    simulation["world_model"]["npcs"]["npc:guard"] = {"name": "Sergeant Ash", "role": "guard",
                                                      "location_id": "loc:market"}
    simulation["world_model"]["groups"] = {"grp:watch": {"name": "The Watch"}}
    simulation["world_model"]["watch"] = [{"location_id": "loc:market", "npc_ids": ["npc:guard"],
                                           "group_id": "grp:watch"}]
    return simulation


def test_a_careful_person_calls_the_watch_who_fine_the_hero() -> None:
    simulation = _watched(_simulation(profile=_profile(caution=4), silver=50))
    assert _watch.watch_on_duty(simulation, PELL) == (("npc:guard",), "grp:watch")
    changes, lines, _ = threats.answer_threat(simulation, PELL, turn_key="5")
    assert changes[0] == ThreatAnswered(npc_id=PELL, reaction="guard", day=0)
    assert StandingChanged(group_id="grp:watch", delta=-10, source="threat") in changes
    after = _apply(simulation, changes)
    assert after["combat_state"]["fine"] is True and after["combat_state"]["toll"] > 0
    paid = fight(after, action="pay", turn_key="6")
    fine = [change for change in paid.changes if isinstance(change, PurseChanged)]
    assert fine and fine[0].reason == "fine" and "the watch lets you go" in " ".join(paid.lines)
    assert "shouts for the watch" in lines[0]
    fine_copper = after["combat_state"]["toll"]
    assert f"a fine of {coins(fine_copper)}." in lines[1] and "copper." not in lines[1].replace(coins(fine_copper), "")


def test_no_watch_on_duty_and_a_protected_guard_mean_only_an_ended_conversation() -> None:
    simulation = _watched(_simulation(profile=_profile(caution=4)))
    simulation["quest_state"]["quests"][0]["steps"][0]["all_of"] = [{"talk": "npc:guard"}]  # the story needs him
    assert _watch.watch_on_duty(simulation, PELL) == ((), "")
    changes, _, _ = threats.answer_threat(simulation, PELL, turn_key="5")
    assert changes[0].reaction == "ended" and not any(isinstance(change, StandingChanged) for change in changes)


def test_the_threatened_and_those_who_saw_it_remember_it() -> None:
    simulation = _simulation()
    answered = [ThreatAnswered(npc_id=PELL, reaction="ended", day=0)]
    noted = witnessed(_apply(simulation, answered), answered, revision=9)
    texts = {(change.npc_id, change.text, change.importance) for change in noted}
    assert (PELL, "The hero threatened me.", 3) in texts
    assert (TAMSIN, "I saw the hero threaten Pell Okafor.", 2) in texts


def test_no_check_on_them_outside_a_fight_once_the_conversation_ended() -> None:
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    simulation = _apply(_simulation(), [ConversationEnded(npc_id=PELL, until=1440)])
    for kind in ("haggle", "persuade", "insight"):
        done = resolve_turn(PlannedAction(mechanic="check", target_id=PELL, reason=kind), _document(simulation), "")
        assert done is not None and done.refused and "won't hear another word" in done.lines[0], kind
    simulation["environment"]["absolute_minutes"] = 1440  # the next day: talking works again
    done = resolve_turn(PlannedAction(mechanic="check", target_id=PELL, reason="persuade"), _document(simulation), "")
    assert done is None or "won't hear another word" not in " ".join(done.lines)


def test_the_ask_card_carries_readings_the_card_turn_accepts() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import _asks
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.scene import scene_view

    simulation = _simulation(profile={**_profile(), "favour_item": "item:stim"})
    simulation["world_model"]["items"] = [{"id": "item:stim", "name": "stim patch"}]
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    held["player_state"]["inventory_state"]["items"] = [{"item_id": "item:stim", "name": "stim patch", "quantity": 1}]
    ask = _asks(held, PELL)["asks"][0]
    assert ask["pay_card"] == {"family": "pay", "target_id": ask["id"]}
    assert ask["convince_cards"]["persuade"] == {"family": "check", "check": "persuade", "target_id": PELL,
                                                 "slots": {"topics": [DEPOT]}}
    scene = scene_view(held)
    assert ask["give_card"] == {"family": "give", "target_id": "item:stim", "second_target_id": PELL}
    for card in (ask["pay_card"], ask["give_card"], ask["convince_cards"]["persuade"]):
        readings = valid_readings([{**card, "confidence": 1.0}], scene)
        assert readings and readings[0].family == card["family"] and readings[0].target_id == card["target_id"], card
    assert valid_readings([{**ask["convince_cards"]["persuade"], "confidence": 1.0}], scene)[0].slots.topics == (DEPOT,)


def test_the_give_button_finds_a_favour_held_as_an_instance() -> None:
    # A used-up thing or a piece of gear is held as an instance of its definition (gear-and-items.md section 3): the
    # button gives the row the hero holds.
    from app.apps.rpg.edge.api.payloads.player_view import _asks

    simulation = _simulation(profile={**_profile(), "favour_item": "item:stim"})
    simulation["world_model"]["items"] = [{"id": "item:stim", "name": "stim patch"}]
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    held["player_state"]["inventory_state"]["items"] = [
        {"item_id": "item:stim~0a1b2c3d4e5f", "definition_id": "item:stim", "name": "stim patch", "quantity": 1}]
    ask = _asks(held, PELL)["asks"][0]
    assert ask["give_card"] == {"family": "give", "target_id": "item:stim~0a1b2c3d4e5f", "second_target_id": PELL}


def test_buying_other_wares_never_stands_in_for_an_items_own_price() -> None:
    from app.apps.rpg.rules.quest.marks import open_way

    steps = [{"id": "meet", "summary": "Meet Brother Static", "all_of": [{"talk": STATIC}]},
             {"id": "frame", "summary": "Get the frame from Oren", "all_of": [{"talk": OREN}], "needs": "item",
              "gives": ["item:frame"], "price": {"silver": 6}}]
    simulation = _simulation(present=(OREN,), quest_steps=steps)
    world = simulation["world_model"]
    world["items"] = [{"id": "item:frame", "name": "Clean Licence Frame"}]
    world["providers"] = {OREN: {"provider_id": OREN, "provider_name": "Oren Pike", "location_id": "loc:market"}}
    world["offers"] = {OREN: [{"offer_id": "offer:lamp", "label": "a lamp", "price": {"silver": 1}}]}
    subject = disposition.way_subject(simulation, open_way(simulation, f"{QUEST}|frame|0"))
    held = disposition.terms(simulation, OREN, subject)
    assert held["coin"] == 60 and "buy" not in held


def test_the_plans_named_cases_for_tamsin_and_juno() -> None:
    from app.apps.rpg.rules.quest.marks import open_way

    # Tamsin (3, 4) on running the trace, weight 2, with no one having sent the hero: -1, she asks.
    steps = [{"id": "meet", "summary": "Meet Brother Static", "all_of": [{"talk": STATIC}]},
             {"id": "trace", "summary": "Have Tamsin run the trace", "all_of": [{"talk": TAMSIN}], "needs": "work",
              "weight": 2}]
    simulation = _simulation(present=(TAMSIN,), quest_steps=steps)
    simulation["world_model"]["npcs"][TAMSIN]["profile"] = _profile(warmth=3, caution=4)
    trace = disposition.way_subject(simulation, open_way(simulation, TRACE))
    assert disposition.willingness(simulation, TAMSIN, trace) == -1
    assert disposition.decide(simulation, TAMSIN, trace).answer == "ask"
    # Juno (2, 4): directions (weight 1) are told; plans of weight 3 are -2, and asked for.
    simulation = _simulation(profile=_profile(warmth=2, caution=4))
    facts = {fact["fact_id"]: fact for fact in simulation["world_model"]["knowledge"][0]["facts"]}
    directions = disposition.fact_subject(simulation, PELL, facts["fact:weather"])
    plans = disposition.fact_subject(simulation, PELL, facts[DEPOT])
    assert disposition.decide(simulation, PELL, directions).answer == "give"
    assert disposition.willingness(simulation, PELL, plans) == -2
    assert disposition.decide(simulation, PELL, plans).answer == "ask"


def test_after_a_failed_threat_paying_and_buying_still_work_and_the_card_offers_no_check() -> None:
    from app.apps.rpg.edge.api.payloads.player_view import _asks

    simulation = _trader(_simulation())
    held = _apply(simulation, plan_changes(build_plan(simulation, PELL, "The depot?", topics=(DEPOT,), revision=7)))
    closed = _apply(held, [ConversationEnded(npc_id=PELL, until=1440)])
    row = asks.payable_asks(closed, PELL)[0]
    card = _asks(closed, PELL)["asks"][0]
    assert card["no_talk"] and card["convince"] == [] and not card["convince_cards"] and "pay_card" in card
    paid = pay_ask(closed, row["ask_id"])
    assert not paid.refused
    met, _ = asks.ask_consequences(_apply(closed, paid.changes), paid.changes, revision=8)
    assert met == [AskMet(ask_id=row["ask_id"], way="coin", met_at=600)]
    bought = [TradeRemembered(provider_id=PELL, provider_name="Pell Okafor", deal="bought", what="a lamp",
                              copper=row["ways"]["buy"])]
    met, _ = asks.ask_consequences(_apply(closed, bought), bought, revision=8)
    assert met == [AskMet(ask_id=row["ask_id"], way="buy", met_at=600)]


def test_a_profile_kept_for_the_world_folds_into_a_campaign_without_its_other_campaigns_ids() -> None:
    simulation = _simulation()
    simulation["world_model"]["items"] = [{"id": "item:stim", "name": "stim patch"}]
    profile = {**_profile(), "shields": ["gm:other:clerk", TAMSIN], "favour_item": "gm:other:badge"}
    folded = fold_person_profile(_document(simulation), {"npc_id": PELL, "profile": profile})
    assert not folded.refused
    assert folded.changes[0].profile["shields"] == [TAMSIN] and "favour_item" not in folded.changes[0].profile


def test_the_profile_writer_is_offered_only_the_worlds_own_ids() -> None:
    from app.apps.rpg.genesis.worlds.person_profile_authoring import person_digest

    simulation = _simulation()
    world = simulation["world_model"]
    world["npcs"]["gm:camp:clerk"] = {"name": "A clerk"}
    world["locations"]["gm:camp:den"] = {"name": "A den"}
    world["items"] = [{"id": "item:stim"}, {"id": "gm:camp:badge"}]
    digest = person_digest(simulation, PELL)
    named = [*digest["people_ids"], *digest["place_ids"], *digest["item_ids"]]
    assert PELL in named and "item:stim" in named and not [entry for entry in named if entry.startswith("gm:")]


def test_a_dealing_spoken_to_someone_makes_them_who_the_hero_is_talking_with() -> None:
    from app.apps.rpg.session.turn.scene import scene_view

    simulation = _simulation(profile=_profile())
    name = simulation["world_model"]["npcs"][PELL]["name"]
    before = {"dialogue_focus": {"target_id": "npc:someone-else"}}
    assert scene_view(simulation, before).focus_id == ""  # not here
    dealt = {**before, "last_interaction": {"action_type": "broker", "player_input": f"{name}, the job's done."}}
    assert scene_view(simulation, dealt).focus_id == PELL
    talked = {**dealt, "last_interaction": {**dealt["last_interaction"], "speaker_id": "npc:someone-else"}}
    assert scene_view(simulation, talked).focus_id == ""
    # Of two people named, the one the line opens with: "Brother Static, my friend Rhee is burning up".
    simulation["world_model"]["npcs"]["npc:friend"] = {"name": "Rhee Calloway"}
    simulation["present_npc_state"]["present_npc_ids"].append("npc:friend")
    two = {**before, "last_interaction": {"action_type": "treat", "player_input": f"{name}, my friend Rhee Calloway is ill."}}
    assert scene_view(simulation, two).focus_id == PELL


def test_a_search_for_someone_standing_here_finds_them_at_once() -> None:
    """"I look for Sefa" was ten minutes of poking about with Sefa beside the hero."""
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn

    done = resolve_turn(PlannedAction(mechanic="check", target_id=PELL, reason="search"), _document(_simulation()), "")
    assert done.refused and "is right here" in done.lines[0] and not done.rolls

"""Questions of sickness, healers and news, asked of someone or of no one (disease-and-medicine.md, sections 6 and 9),
and whose body a line of care means (docs/rpg/playtest-vesper-9-2026-12-22.md)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.rules.dialogue.plan import build_plan
from app.apps.rpg.rules import illness_kits as kits
from app.apps.rpg.rules.health.asked import (
    asked_of_healers,
    asked_of_sickness,
    care_given,
    healers_known,
    healers_told,
    sickness_told,
)
from app.apps.rpg.rules.health.treat import wanted
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity, SceneView
from app.apps.rpg.rules.rumours import asked_of_news, news_told
from app.apps.rpg.session.turn.intent_asked import (
    asked_of_no_one,
    care_asked,
    companion_health,
    fee_asked,
    named_care,
    on_the_way,
    own_care,
    remedy_held,
    sleeps_where_paid,
    slept_rough,
    which_care,
)
from tests.unit.rpg.health_worlds import DACE, FENN, INFIRMARY, MIRA, WEN, ill, member
from tests.unit.rpg.test_health_treat import COUGH, FEVER, scene, sim

SURE = 0.7
HERE = SceneView((SceneEntity(WEN, "person", ("Wen",), here=True), SceneEntity(DACE, "person", ("Dace",), here=True)))


def treated(target: str | None, healer: str | None = None, confidence: float = 0.5) -> list[IntentCandidate]:
    return [IntentCandidate(family="treat", target_id=target, target_kind="person" if target else None,
                            second_target_id=healer, confidence=confidence, slots=ReadingSlots(treatment="examine"))]


@pytest.mark.parametrize(("line", "of"), [
    ("Who here can treat the sick?", "healers"), ("Where is there a doctor?", "healers"),
    ("Is anybody sick around here?", "sickness"), ("What news is going round?", "news"),
    ("What happened while I waited?", "news"), ("What did I miss?", "news"), ("What changed since we left?", "news"),
    ("What happened to Wen?", ""), ("What happened here?", ""),
    ("I look around for anyone who looks sick.", "sickness"), ("I look around for someone who sells fruit.", ""),
    ("Who sells rope?", ""), ("Am I sick?", ""), ("I look for a doctor.", "")])
def test_a_question_put_to_no_one_is_answered_by_the_world(line: str, of: str) -> None:
    found = asked_of_no_one([IntentCandidate(family="explore", confidence=0.4)], line, sure=SURE)
    assert (found.slots.status if found else ()) == ((of,) if of else ())
    assert (asked_of_healers(line), asked_of_news(line)) == (of == "healers", of == "news")
    assert of != "sickness" or asked_of_sickness(line)


def test_what_is_said_to_someone_and_care_of_someone_named_are_no_question_to_the_world() -> None:
    line = "Is anybody sick around here?"
    assert asked_of_no_one([IntentCandidate(family="talk", target_id=WEN, confidence=0.9)], line, sure=SURE) is None
    assert asked_of_no_one(treated(DACE), line, sure=SURE) is None
    looks = [IntentCandidate(family="look", target_id=MIRA, confidence=0.7)]
    assert asked_of_no_one(looks, line, sure=SURE, called=True) is None
    # "a healer" is one of the scene by their calling, and who heals is still what is asked
    healers = asked_of_no_one(looks, "Where can I find a healer?", sure=SURE, called=True)
    assert healers is not None and healers.slots.status == ("healers",)


def test_sickness_is_told_by_who_shows_it_and_healers_by_where_they_are() -> None:
    document = scene(here=(WEN, MIRA), people={MIRA: [ill()]})
    assert any("Mira" in line for line in sickness_told(sim(document)))
    assert sickness_told(sim(scene(here=(WEN,))))[0].startswith("Nobody here looks ill")
    assert "is here" in healers_told(sim(scene(here=(WEN,), at=INFIRMARY)))[0]
    assert healers_told(sim(scene()))[0].startswith("No healer is here")
    told = healers_known(sim(scene(here=(WEN,), at=INFIRMARY)), "Who here can treat the sick?", WEN, INFIRMARY)
    assert "they themself heal" in told[0]["who_heals_here"]
    assert healers_known(sim(scene()), "Who sells rope?", WEN, INFIRMARY) == ()


def test_where_none_heals_the_nearest_who_do_are_told_of() -> None:
    line = "Mother, I'm bleeding. Is there anybody here who can mend me?"
    told = healers_known(sim(scene(here=(DACE,), at=FENN)), line, DACE, FENN)[0]
    assert told["who_heals_here"].startswith("nobody") and "in Brack: Wen, at The Infirmary" in told["the_nearest_who_heal_elsewhere"]
    assert "the_nearest_who_heal_elsewhere" not in healers_known(sim(scene(here=(DACE,))), line, DACE, INFIRMARY)[0]


@pytest.mark.parametrize(("line", "of"), [
    ("Is there anybody here who can mend me?", True), ("Who could bandage my wounds?", True),
    ("Who can mend my boots?", False), ("Is there anyone who could mend me a coat?", False)])
def test_a_question_of_mending_is_of_healers_only_when_it_is_of_a_body(line: str, of: bool) -> None:
    assert asked_of_healers(line) is of


def test_someone_who_is_no_healer_says_where_one_is() -> None:
    from types import SimpleNamespace

    from app.apps.rpg.session.turn.acts.body import treat

    document = scene(here=(DACE,))
    play = SimpleNamespace(session=document, simulation=sim(document), text="", turn_key="1",
                           planned=SimpleNamespace(target_id="", second_target_id=DACE, reason="dress"),
                           slots=ReadingSlots())
    refused = treat(play)
    assert refused.refused and refused.lines[0] == "Dace is no healer." and "No healer is here" in refused.lines[1]


def test_a_look_at_someone_shows_how_they_are_ill_and_hurt() -> None:
    from app.apps.rpg.session.turn.resolvers import _ailing

    sick = sim(scene(here=(WEN, MIRA), people={MIRA: [ill()]}))
    assert _ailing(sick, MIRA, "Mira").startswith(" Mira is ") and "plain for anyone to see" in _ailing(sick, MIRA, "Mira")
    assert _ailing(sick, WEN, "Wen") == ""


def test_a_healer_who_can_be_asked_tells_their_fees() -> None:
    [row] = care_given(sim(scene(here=(WEN,), at=INFIRMARY)), WEN)
    assert "dress a wound" in row["the_care_they_give"] and row["the_care_they_give"].endswith("never for nothing")
    assert care_given(sim(scene(here=(MIRA,))), MIRA) == ()


def test_what_a_healer_charges_is_a_question_they_answer() -> None:
    simulation = sim(scene(here=(WEN, DACE), at=INFIRMARY))
    asked = fee_asked(simulation, HERE, treated(WEN), "What do you charge to treat a wound?", sure=SURE)
    assert asked is not None and (asked.family, asked.target_id, asked.asks) == ("talk", WEN, True)
    assert fee_asked(simulation, HERE, treated(WEN), "Will you treat my wound?", sure=SURE) is None


def test_a_healer_asked_to_see_to_the_hero_has_the_hero_for_patient() -> None:
    simulation = sim(scene(here=(WEN, DACE), at=INFIRMARY))
    [read] = care_asked(simulation, HERE, treated(WEN), "I ask Wen to examine me.", sure=SURE)
    assert (read.target_id, read.second_target_id, read.confidence) == (None, WEN, SURE)
    lost = [IntentCandidate(family="explore", target_id=WEN, confidence=0.0)]
    for line, treatment in (("I ask Wen to examine me.", "examine"), ("I ask Wen to clean my wound.", "dress")):
        [read] = care_asked(simulation, HERE, lost, line, sure=SURE)
        assert (read.family, read.second_target_id, read.slots.treatment) == ("treat", WEN, treatment)
    assert care_asked(simulation, HERE, lost, "I ask Wen to see the captain.", sure=SURE) is lost
    other = treated(DACE)
    assert care_asked(simulation, HERE, other, "I examine Dace.", sure=SURE) is other


@pytest.mark.parametrize(("target", "healer"), [(None, WEN), (WEN, WEN), (WEN, None)])
def test_a_healer_who_is_examined_is_looked_at_and_paid_nothing(target: str | None, healer: str | None) -> None:
    # The intent gate: "examine the doctor" had the doctor both heal and be healed, for 9 of the hero's coins; and "I look
    # the doctor over", aimed at them alone, was taken for the hero's own examination, by the doctor.
    simulation = sim(scene(here=(WEN, DACE), at=INFIRMARY))
    for line in ("examine Wen", "I look over the nurse.", "I look the nurse over", "Take a good look at Wen.", "I examine Wen for wounds."):
        [read] = care_asked(simulation, HERE, treated(target, healer), line, sure=SURE)
        assert (read.family, read.target_id, read.second_target_id, read.slots.treatment) == ("look", WEN, None, ""), line
    sick = sim(scene(here=(WEN, DACE), at=INFIRMARY, people={WEN: [ill()]}))
    [own] = care_asked(sick, HERE, treated(target, healer), "I examine Wen.", sure=SURE)
    assert (own.family, own.target_id, own.second_target_id, own.slots.treatment) == ("treat", WEN, None, "examine")
    for line in ("I ask Wen to examine me.", "Wen, examine me.", "Examine me, Wen.", "Examine my arm, Wen.", "Look me over, Wen."):
        [read] = care_asked(simulation, HERE, treated(None, WEN), line, sure=SURE)
        assert (read.family, read.target_id, read.second_target_id) == ("treat", None, WEN), line


def test_care_of_the_heros_own_body_is_the_heros() -> None:
    [alone] = own_care(HERE, treated(DACE), "I splint my broken leg.")
    assert (alone.target_id, alone.second_target_id) == (None, None)
    [asked] = own_care(HERE, treated(WEN), "Wen, set my broken leg.")
    assert (asked.target_id, asked.second_target_id) == (None, WEN)
    [theirs] = own_care(HERE, treated(DACE), "I dress Dace's wound.")
    assert theirs.target_id == DACE


def test_care_given_someone_named_goes_to_them_whoever_the_model_aimed_it_at() -> None:
    # "I ask Brother Static to set Rhee's cracked ribs" was aimed at the hero's mother, across the city.
    simulation = sim(scene(here=(WEN, DACE), at=INFIRMARY))
    [read] = named_care(simulation, HERE, treated(MIRA, WEN, confidence=0.0), "I ask Wen to set Dace's cracked ribs.", sure=SURE)
    assert (read.target_id, read.second_target_id, read.confidence) == (DACE, WEN, SURE)
    for line in ("I ask Wen to look at the wound.", "Wen, dress my wound, and Dace can wait.", "Would you treat Dace?"):
        other = treated(MIRA, WEN, confidence=0.0)
        assert named_care(simulation, HERE, other, line, sure=SURE) is other, line


def test_a_healer_named_who_is_elsewhere_is_the_one_asked_and_the_rule_says_where_they_are() -> None:
    simulation = sim(scene(here=(DACE,)))
    apart = SceneView(place_id="loc:village", entities=tuple(
        SceneEntity(row.entity_id, row.kind, (*row.names, "nurse"), here=row.entity_id != WEN) for row in HERE.entities))
    [read] = named_care(simulation, apart, treated(DACE), "I ask Wen for a remedy for Dace's septic wound.", sure=SURE)
    assert (read.target_id, read.second_target_id) == (DACE, WEN)
    own = treated(DACE)
    for line in ("I give Dace the remedy.", "I nurse Dace for a while."):
        assert named_care(simulation, apart, own, line, sure=SURE)[0].second_target_id is None, line


def test_the_one_remedy_carried_is_the_one_taken_or_given() -> None:
    held = sim(scene(here=(WEN, DACE), pack=(FEVER,), people={DACE: [ill()]}))
    stolen = [IntentCandidate(family="steal", target_id="offer:remedy", confidence=0.9)]
    for line, patient in (("I take one of the remedies.", None), ("I give Dace the other remedy.", DACE)):
        read = remedy_held(held, HERE, stolen, line, sure=SURE)
        assert read is not None and (read.family, read.target_id, read.slots.treatment) == ("treat", patient, "dose")
    twins = SceneView((SceneEntity(DACE, "person", ("Dace Vail",), here=True), SceneEntity(WEN, "person", ("Wen Vail",), here=True)))
    read = remedy_held(held, twins, stolen, "I give Dace Vail the remedy.", sure=SURE)
    assert read is not None and read.target_id == DACE
    for line in ("I give them the remedy.", "Do I take the remedy?", "I buy the remedy.",
                 "I take the remedy from the stall.", "I give Wen the remedy."):
        assert remedy_held(held, HERE, stolen, line, sure=SURE) is None
    assert remedy_held(sim(scene(pack=(FEVER, COUGH))), HERE, [], "I take a remedy.", sure=SURE) is None


def test_a_drink_before_the_road_is_had_on_the_road() -> None:
    drink = IntentCandidate(family="provision", confidence=0.8, slots=ReadingSlots(provision="forage_water"))
    walk = IntentCandidate(family="move", target_id=INFIRMARY, target_kind="place", confidence=0.95)
    assert on_the_way([walk, drink], "We drink some water and set off for the infirmary.", sure=SURE) == [walk]
    for line in ("I look for water to drink on the way to the infirmary.", "I fill my waterskin and go to the infirmary."):
        assert on_the_way([walk, drink], line, sure=SURE) == [walk, drink], line


def test_a_night_slept_rough_by_name_is_no_bed_asked_for() -> None:
    bed = [IntentCandidate(family="rest", confidence=0.9, slots=ReadingSlots(rest="sleep", until_hour=8))]
    [camp] = slept_rough(bed, "We sleep rough here until 8 in the morning.")
    assert (camp.slots.rest, camp.slots.until_hour) == ("camp", 8)
    assert slept_rough(bed, "I sleep until 8.") is bed


@pytest.mark.parametrize(("line", "how"), [("I lie down and sleep until morning.", "sleep"), ("We rest for the night.", "sleep"),
                                           ("I sit and rest my legs.", None)])
def test_a_rest_of_no_kind_that_says_it_is_sleep_is_a_nights_sleep(line: str, how: str | None) -> None:
    """Playtest, Hollowmere: it was one hour's rest, and nothing said why."""
    [read] = slept_rough([IntentCandidate(family="rest", confidence=0.9, slots=ReadingSlots())], line)
    assert read.slots.rest == how


def test_lying_down_in_a_bed_paid_for_does_not_buy_it_again() -> None:
    """Playtest, Hollowmere: the pallet bought at dusk was bought again on going to bed."""
    paid = {"player_state": {"location_id": "inn"}, "world_model": {
        "locations": {"inn": {}}, "providers": {"keeper": {"location_id": "inn"}},
        "offers": {"keeper": [{"offer_id": "pallet", "service_kind": "lodging"}, {"offer_id": "stew", "service_kind": "meal"}]}},
        "active_services": [{"status": "active", "service_kind": "lodging", "provider_id": "keeper"}]}
    read = [IntentCandidate(family="buy", target_id="pallet", target_kind="offer", confidence=0.55),
            IntentCandidate(family="rest", confidence=0.5, slots=ReadingSlots(until_hour=7))]
    line = "I go to bed on the straw pallet and sleep until seven"
    [bed] = sleeps_where_paid(paid, read, line, sure=SURE)
    assert (bed.family, bed.slots.rest, bed.slots.until_hour, bed.confidence) == ("rest", "sleep", 7, SURE)
    assert sleeps_where_paid({**paid, "active_services": []}, read, line, sure=SURE) is read
    assert sleeps_where_paid(paid, read, "I pay for a second pallet to sleep on", sure=SURE) is read
    stew = [IntentCandidate(family="buy", target_id="stew", target_kind="offer", confidence=0.9)]
    assert sleeps_where_paid(paid, stew, "I have the stew before I go to bed", sure=SURE) is stew


def test_how_a_companion_is_tells_their_health_and_not_their_clothes(monkeypatch) -> None:
    monkeypatch.setattr("app.apps.rpg.session.turn.intent_asked.active_members", lambda _simulation: [{"npc_id": DACE}])
    look = [IntentCandidate(family="look", target_id=DACE, confidence=0.6, asks=True)]
    told = companion_health({}, HERE, look, "How is Dace's health?", sure=SURE)
    assert told is not None and told.slots.status == ("health",)
    assert companion_health({}, HERE, look, "I look at Dace.", sure=SURE) is None
    stranger = [IntentCandidate(family="look", target_id=MIRA, confidence=0.6, asks=True)]
    assert companion_health({}, HERE, stranger, "How is Mira's health?", sure=SURE) is None
    unsure = [IntentCandidate(family="status", confidence=0.3, asks=True, slots=ReadingSlots(status=("health",)))]
    assert companion_health({}, HERE, unsure, "How is Dace's health?", sure=SURE) is not None
    assert companion_health({}, HERE, unsure, "How is my health?", sure=SURE) is None


def test_no_news_heard_says_so_and_who_could_tell_more() -> None:
    lines = news_told(sim(scene(here=(WEN,))))
    assert lines[0] == "You have heard no news yet." and "Wen" in lines[1]


def test_a_person_asked_of_a_sickness_by_name_has_heard_of_it() -> None:
    simulation = sim(scene(here=(WEN, DACE)))
    asked = build_plan(simulation, DACE, f"What do you know of {kits.label(simulation, 'fever')}?")
    assert asked is not None and [row["shows_as"] for row in asked.common_knowledge] == [kits.symptoms(simulation, "fever")]
    other = build_plan(simulation, DACE, "What do you sell?")
    assert other is not None and other.common_knowledge == ()


def told_to_guard(who: str) -> list[IntentCandidate]:
    return [IntentCandidate(family="order", target_id=who, target_kind="person", confidence=0.9,
                            slots=ReadingSlots(order="guard"))]


def test_a_companion_who_is_no_healer_says_so_and_offers_to_stand_guard() -> None:
    from app.apps.rpg.rules.health.treat import treat

    simulation = sim(scene(ill(), members=(member(DACE), member(WEN))))
    for line in ("Dace, look after me.", "I ask Dace to take care of me."):
        guard = told_to_guard(DACE)
        read = named_care(simulation, HERE, care_asked(simulation, HERE, guard, line, sure=SURE), line, sure=SURE)
        assert (read[0].family, read[0].target_id, read[0].second_target_id, read[0].slots.treatment) == (
            "treat", None, DACE, "nurse")
    done = treat(simulation, "nurse", healer=DACE, turn_key="t1")
    assert done.refused and not done.changes and not done.minutes
    assert done.lines == ["Dace is no healer, and can't treat you. They offer to stand guard while a healer is found."]
    assert not treat(simulation, "nurse", healer=WEN, turn_key="t1").refused  # a companion who heals helps the hero's hands
    [said] = care_given(simulation, DACE)  # and in talk
    assert "they are no healer" in said["the_care_they_give"] and "never that they treated them" in said["the_care_they_give"]


def test_a_guard_is_a_guard_for_a_hero_who_is_well_or_in_a_fight() -> None:
    line, guard = "Dace, look after me.", told_to_guard(DACE)
    well = sim(scene(members=(member(DACE),)))
    assert care_asked(well, HERE, guard, line, sure=SURE) is guard and care_given(well, DACE) == ()
    sick = sim(scene(ill(), members=(member(DACE),)))
    assert care_asked(sick, HERE, guard, "Dace, stand guard over me.", sure=SURE) is guard
    sick["combat_state"] = {"active": True}
    assert care_asked(sick, HERE, guard, line, sure=SURE) is guard


def test_care_read_without_saying_which_is_the_one_the_line_says_or_the_patient_needs() -> None:
    # The Hollowmere playtest: "Please dress my wounds, Hild. Here are your nine copper" was asked which care was meant.
    unsaid = [IntentCandidate(family="treat", second_target_id=WEN, confidence=0.9)]
    simulation = sim(scene(here=(WEN, DACE), at=INFIRMARY))
    for line, treatment in (("Please dress my wounds, Wen. Here are your nine copper.", "dress"),
                            ("Wen, splint my broken arm.", "set"), ("Wen, have a look at me, look me over.", "examine"),
                            ("Dace, let Wen see to your wounds too.", "dress"), ("Give me a remedy, Wen.", "dose"), ("Wen, heal me.", "")):
        [read] = which_care(simulation, unsaid, line)
        assert (read.family, read.second_target_id, read.slots.treatment) == ("treat", WEN, treatment), line
    sick = sim(scene(here=(WEN, DACE), at=INFIRMARY, people={DACE: [ill()]}))
    [read] = which_care(sick, [replace(unsaid[0], target_id=DACE)], "Wen, help Dace.")
    assert read.slots.treatment in wanted(sick, DACE)
    said = treated(DACE)
    assert which_care(simulation, said, "I dress Dace's wound.") == said

"""Care (disease-and-medicine.md, sections 5 and 6): the ``treat`` act, by the hero's hands and by a healer's."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import HealthNoted, ItemRemoved, PurseChanged, TreatmentGiven
from app.apps.rpg.rules import ability_use
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import supplies
from app.apps.rpg.rules.health.effects import rows_of
from app.apps.rpg.rules.health.treat import DOSE, DRESS, EXAMINE, NURSE, SET, eased_by, fee, lacks, treat, wanted
from app.apps.rpg.rules.interactions.items import in_a_fight, pack_actions, use_item
from tests.unit.rpg.health_worlds import DACE, DAY, FENN, INFIRMARY, MIRA, SQUARE, WEN, after, campaign, ill, member

NOW = 10 * DAY + 600
KEYS = [f"t{number}" for number in range(400)]
STALL = "market:brack:medicine"


def thing(kind: str, effect: str = "", number: int = 2) -> dict[str, Any]:
    name = effect.replace(":", " ") or kind
    return {"item_id": f"item:{name.replace(' ', '-')}", "name": name.title(), "qty": number,
            "gear": {"kind": kind, "use": {"effect": effect or kind}}}


BANDAGE, SPLINT = thing("bandage", "dress"), thing("splint", "set")
PLAIN, FEVER, COUGH = thing("remedy", "remedy"), thing("remedy", "remedy:fever"), thing("remedy", "remedy:cough")


def scene(*rows: dict[str, Any], pack: tuple[dict[str, Any], ...] = (), here: tuple[str, ...] = (), at: str = SQUARE,
          members: tuple[dict[str, Any], ...] = (), money: int = 50, sold: bool = True, **others: Any) -> dict[str, Any]:
    document = campaign(*rows, at=at, members=members, money=money)
    simulation = document["simulation_state"]
    simulation["player_state"]["inventory_state"]["items"] = [dict(row) for row in pack]
    simulation["present_npc_state"]["present_npc_ids"] = [*here, *(row["npc_id"] for row in members)]
    if sold:
        world = simulation["world_model"]
        world["items"].extend(supplies.supply_definitions(world).values())
        world["providers"][STALL] = {"settlement": "Brack", "location_id": SQUARE, "service_kinds": ["shop_goods"]}
        world["offers"] = {STALL: supplies.supply_offers(world, STALL)}
    if others:
        simulation["health"] = {"people": others["people"]}
    return document


def sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def wound(**row: Any) -> dict[str, Any]:
    return {"kind": "wounded", "name": "Wounded", "id": "w1", "since": NOW - 60, "rests_left": 3, **row}


def limb(kind: str = "broken_arm", taken: int = NOW - 60, state: str = "unset") -> dict[str, Any]:
    return {"kind": kind, "taken": taken, "set_state": state, "mends": NOW + 20 * DAY}


def key_for(document: dict[str, Any], treatment: str, wanted_band: bool, **asked: Any) -> str:
    """A turn whose roll goes as wanted: by whether what was treated changed (every roll is seeded by its turn)."""
    for key in KEYS:
        done = treat(sim(document), treatment, turn_key=key, **asked)
        if done.refused:
            raise AssertionError(done.lines)
        failed = done.record.get("band") == "failure" if done.record else not done.changes
        if failed != wanted_band:
            return key
    raise AssertionError("no such roll")


# -- the hero's own hands ----------------------------------------------------------------------------------------------
def test_health_and_a_hidden_illness_get_the_same_answer() -> None:
    hidden = ill(shows=NOW + DAY)
    for treatment, pack in ((NURSE, ()), (DOSE, (FEVER,)), (DOSE, (PLAIN,)), (DOSE, (COUGH,))):
        well = treat(sim(scene(pack=pack)), treatment, turn_key="1")
        sick = treat(sim(scene(hidden, pack=pack)), treatment, turn_key="1")
        assert well.refused and sick.refused and well.lines == sick.lines and not sick.changes


def test_every_cell_of_the_remedy_table() -> None:
    def dosed(row: dict[str, Any], remedy: dict[str, Any]) -> tuple[Any, list[dict[str, Any]]]:
        document = scene(row, pack=(remedy,))
        done = treat(sim(document), DOSE, turn_key="1")
        return done, C.courses(rows_of(sim(after(document, done.changes)))) if not done.refused else []

    waiting = ill(shows=NOW + DAY, known=True)
    done, left = dosed(waiting, FEVER)
    assert not left and any(isinstance(change, ItemRemoved) for change in done.changes)
    assert dosed(waiting, PLAIN)[0].refused and dosed(waiting, COUGH)[0].refused
    for known in (False, True):
        sick = ill(**({"known": True} if known else {}))
        assert dosed(sick, FEVER)[1][0]["recovers"] == sick["recovers"] - 2 * DAY
        assert dosed(sick, PLAIN)[1][0]["recovers"] == sick["recovers"] - DAY
    kept, _ = dosed(ill(known=True), COUGH)
    assert kept.refused
    wrong, left = dosed(ill(), COUGH)
    assert left[0]["recovers"] == ill()["recovers"] and "difference" in " ".join(wrong.lines)
    assert any(isinstance(change, ItemRemoved) for change in wrong.changes)


def test_one_nursing_and_one_dose_a_day_of_it() -> None:
    document = scene(ill(), pack=(FEVER,))
    once = after(document, treat(sim(document), DOSE, turn_key="1").changes)
    again = treat(sim(once), DOSE, turn_key="2")
    assert again.refused and not again.changes
    nursed = after(once, treat(sim(once), NURSE, turn_key="2").changes)
    assert treat(sim(nursed), NURSE, turn_key="3").refused


def test_nursing_clears_a_coming_grave_stage_and_never_says_so() -> None:
    plain, turning = scene(ill()), scene(ill(grave_in=600))
    key = key_for(plain, NURSE, True)
    first, second = treat(sim(plain), NURSE, turn_key=key), treat(sim(turning), NURSE, turn_key=key)
    assert first.lines == second.lines and "grave" not in " ".join(second.lines).lower()
    assert not C.courses(rows_of(sim(after(turning, second.changes))))[0].get("grave")


def test_a_wound_is_dressed_once_with_a_bandage() -> None:
    bare = treat(sim(scene(wound())), DRESS, turn_key="1")
    assert bare.refused and not bare.changes
    document = scene(wound(), pack=(BANDAGE,))
    done = treat(sim(document), DRESS, turn_key=key_for(document, DRESS, True))
    bound = after(document, done.changes)
    assert rows_of(sim(bound))[0]["dressed"]
    assert treat(sim(bound), DRESS, turn_key="9").refused


def test_the_limb_still_to_be_set_is_the_one_set() -> None:
    document = scene(limb(state="set"), limb("broken_leg", NOW - 30), pack=(SPLINT,))
    done = treat(sim(document), SET, turn_key=key_for(document, SET, True))
    rows = {row["kind"]: row for row in rows_of(sim(after(document, done.changes)))}
    assert rows["broken_leg"]["set_state"] == "set" and rows["broken_arm"]["set_state"] == "set"
    assert treat(sim(document), SET, ailment="arm", turn_key="1").refused


def test_looking_someone_over_names_what_they_hold() -> None:
    document = scene(ill("cough", shows=NOW + DAY))
    done = treat(sim(document), EXAMINE, turn_key=key_for(document, EXAMINE, True))
    assert "cough" in " ".join(done.lines).lower()
    assert C.courses(rows_of(sim(after(document, done.changes))))[0]["known"] is True
    missed = treat(sim(document), EXAMINE, turn_key=key_for(document, EXAMINE, False))
    assert "cough" not in " ".join(missed.lines).lower()


def test_care_for_an_outsider_is_a_deed_once_an_illness() -> None:
    document = scene(here=(DACE,), pack=(FEVER,), people={DACE: [ill()]})
    done = treat(sim(document), DOSE, patient=DACE, turn_key="1")
    given = [change for change in done.changes if isinstance(change, TreatmentGiven)]
    assert [change.healed for change in given] == [True]
    later = after(document, done.changes)
    sim(later)["environment"]["absolute_minutes"] = NOW + DAY
    again = treat(sim(later), DOSE, patient=DACE, turn_key="2")
    assert not again.refused and not any(change.healed for change in again.changes if isinstance(change, TreatmentGiven))
    ours = scene(members=(member(MIRA, ill()),), pack=(FEVER,))
    done = treat(sim(ours), DOSE, patient=MIRA, turn_key="1")
    assert not any(change.healed for change in done.changes if isinstance(change, TreatmentGiven))


def test_nobody_away_is_treated() -> None:
    assert treat(sim(scene(people={DACE: [ill()]}, pack=(FEVER,))), DOSE, patient=DACE, turn_key="1").refused


# -- the pack ----------------------------------------------------------------------------------------------------------
def test_a_supply_used_from_the_pack_is_the_same_treatment_and_waits_in_a_fight() -> None:
    document = scene(wound(), ill(), pack=(BANDAGE, FEVER))
    for item in (BANDAGE, FEVER):
        done = use_item(sim(document), item["item_id"], turn_key="1")
        assert not done.refused and done.minutes
        assert "use" in pack_actions(sim(document), item)
    sim(document)["combat_state"] = {"active": True}
    for item in (BANDAGE, FEVER):
        assert use_item(sim(document), item["item_id"], turn_key="1").refused
        assert in_a_fight(sim(document), "use", item["item_id"])
        assert "use" not in pack_actions(sim(document), item)


def test_an_ability_that_clears_a_status() -> None:
    document = scene(wound(), ill())
    closed = after(document, eased_by(sim(document), "wounded").changes)
    assert [row["kind"] for row in rows_of(sim(closed))] == [C.ILLNESS]
    eased = eased_by(sim(document), "fever")
    assert C.courses(rows_of(sim(after(document, eased.changes))))[0]["recovers"] == ill()["recovers"] - 2 * DAY
    assert eased_by(sim(after(document, eased.changes)), "fever").refused
    assert eased_by(sim(scene()), "wounded").refused


def mending(*ops: dict[str, Any]) -> dict[str, Any]:
    return {"ability_id": "a:mend", "name": "Mend", "kind": "active", "resource_cost": {}, "cooldown_turns": 0,
            "effect_ops": list(ops)}


CLOSE, HEAL = {"op": "clear_status", "status": "wounded"}, {"op": "resource_delta", "resource": "hp", "target": "self", "amount": 6}
QUENCH = {"op": "clear_status", "status": "burning"}


def test_an_ability_closes_the_heros_wound_out_of_a_fight_alone() -> None:
    """One operation takes off a wound or an illness of the hero's, and what a fight lays on someone: a wound waits for
    the fight's end, and a condition of a fight for a fight."""
    document = scene(wound(), members=(member(MIRA, hp=40),))
    done = ability_use.out_of_fight(document, mending(CLOSE), turn_key="1")
    assert not done.refused and not rows_of(sim(after(document, done.changes)))
    assert ability_use.out_of_fight(document, mending(QUENCH)).lines == ["There is nothing here for Mend to end."]
    unhurt = ability_use.out_of_fight(scene(), mending(CLOSE))
    assert unhurt.refused and not unhurt.changes  # and nothing of it is paid

    fighting = scene(wound())
    sim(fighting)["combat_state"] = {"active": True}
    assert ability_use.gives_nothing(fighting, mending(CLOSE)) == "There is no time for Mend in a fight."
    assert not ability_use.gives_nothing(fighting, mending(QUENCH)) and not ability_use.gives_nothing(fighting, mending(CLOSE, HEAL))


def test_an_ability_used_on_a_companion_eases_nobodys_wound() -> None:
    document = scene(wound(), members=(member(MIRA, hp=40),))
    asked = ability_use.out_of_fight(document, mending(CLOSE), target=MIRA)
    assert asked.refused and asked.lines == ["Mend eases no one but you."]
    healed = after(document, ability_use.out_of_fight(document, mending(CLOSE, HEAL), target=MIRA).changes)
    assert [row["kind"] for row in rows_of(sim(healed))] == ["wounded"]
    assert sim(healed)["player_state"]["party_state"]["companions"][0]["hp"] == 46


# -- a healer ----------------------------------------------------------------------------------------------------------
def asked(document: dict[str, Any], treatment: str, **more: Any) -> Any:
    return treat(sim(document), treatment, healer=WEN, turn_key="7", **more)


def paid(done: Any) -> int:
    return -sum(change.delta_copper for change in done.changes if isinstance(change, PurseChanged))


def with_healer(*rows: dict[str, Any], **more: Any) -> dict[str, Any]:
    return scene(*rows, at=INFIRMARY, here=(WEN,), **more)


def test_a_healers_dose_looks_first_and_costs_one_fee() -> None:
    document = with_healer(ill())
    done = asked(document, DOSE)
    assert not done.refused and paid(done) == fee(sim(document), WEN, DOSE) and done.minutes in {15, 20}
    row = C.courses(rows_of(sim(after(document, done.changes))))[0]
    assert row["known"] is True and row["recovers"] == ill()["recovers"] - 2 * DAY
    served = sim(after(document, done.changes))["health"]["served"][WEN]
    assert served["times"] == 1 and sum(served["remedies"].values()) == 1


def test_a_healer_ends_what_has_not_come_out_with_no_immunity() -> None:
    document = with_healer(ill(shows=NOW + DAY))
    done = asked(document, DOSE)
    assert not rows_of(sim(after(document, done.changes))) and "hasn't come out" in " ".join(done.lines)


def test_nothing_to_find_costs_the_look_and_reads_the_same() -> None:
    passing = ill(recovers=NOW - 10, ends=NOW + DAY, known=True)
    well, over = with_healer(), with_healer(passing)
    first, second = asked(well, DOSE), asked(over, DOSE)
    assert paid(first) == paid(second) == fee(sim(well), WEN, EXAMINE)
    assert first.lines[-1] == second.lines[-1] and first.minutes == second.minutes in {10, 15}
    # The Hollowmere playtest: "nothing wrong with you", said to a hero at 119 of 190 health.
    sim(well)["player_state"].setdefault("resources", {})["hp"] = {"current": 119, "max": 190}
    said = " ".join(asked(well, DOSE).lines)
    assert "nothing wrong" not in said and "only knocks and weariness, which a night's sleep mends." in said


def test_the_one_named_and_never_another() -> None:
    document = with_healer(ill())
    guess = asked(document, DOSE, ailment="a wasting cough")
    assert not guess.refused and paid(guess) == fee(sim(document), WEN, EXAMINE)
    left = C.courses(rows_of(sim(after(document, guess.changes))))[0]
    assert left["recovers"] == ill()["recovers"] and left["known"] is True
    passing = with_healer(ill(recovers=NOW - 10, ends=NOW + DAY, known=True))
    refused = asked(passing, DOSE, ailment="fever")
    assert refused.refused and not refused.changes


def test_a_fever_is_also_what_another_illness_known_of_feels_like() -> None:
    """The Vesper-9 playtest: "treat Rhee's fever", said of a wound found to have festered, was "not what they are ill
    with, as far as you know"."""
    festered = scene(ill("infection", known=True))
    nursed = treat(sim(festered), NURSE, ailment="fever", turn_key="1")
    assert not nursed.refused and nursed.changes
    assert treat(sim(festered), NURSE, ailment="consumption", turn_key="1").refused


def test_the_remedy_gone_is_told_before_the_fee_only_of_a_known_illness() -> None:
    gone = {"served": {WEN: {"day": NOW // DAY, "remedies": {supplies.remedy_key("fever"): 2}}}}
    known, unknown = with_healer(ill(known=True)), with_healer(ill())
    for document in (known, unknown):
        sim(document)["health"] = {**gone}
    told = asked(known, DOSE)
    assert told.refused and [change.note for change in told.changes if isinstance(change, HealthNoted)] == ["out"]
    # The Hollowmere playthrough: "hasn't what it needs today" was all of it, and the card went on offering it.
    assert told.lines == ["Wen has no remedy for a fever today. The medicine stall here may still have one."]
    assert lacks(sim(known), WEN) and not lacks(sim(unknown), WEN) and not lacks(sim(with_healer(ill(known=True))), WEN)
    looked = asked(unknown, DOSE)
    assert not looked.refused and paid(looked) == fee(sim(unknown), WEN, EXAMINE)
    assert "out" in [change.note for change in looked.changes if isinstance(change, HealthNoted)]


def test_no_stall_no_remedy_but_a_wound_is_dressed_all_the_same() -> None:
    document = with_healer(wound(), ill(known=True), sold=False)
    refused = asked(document, DOSE)
    assert refused.refused and "None is sold anywhere they know of." in refused.lines[0] and lacks(sim(document), WEN)
    world = sim(document)["world_model"]
    world["providers"][STALL] = {"settlement": "Fenn", "location_id": FENN, "service_kinds": ["shop_goods"]}
    world["offers"] = {STALL: supplies.supply_offers(world, STALL)}
    assert asked(document, DOSE).lines == ["Wen has no remedy for a fever today. One is sold in Fenn."]
    done = asked(document, DRESS)
    assert not done.refused and paid(done) == fee(sim(document), WEN, DRESS)
    assert not any(isinstance(change, ItemRemoved) for change in done.changes)


def test_a_poor_hero_and_a_set_limb_are_refused_before_any_fee() -> None:
    assert asked(with_healer(wound(), money=0), DRESS).refused
    for rows, treatment in (((limb(state="set"),), SET), ((wound(dressed=True),), DRESS)):
        done = asked(with_healer(*rows), treatment)
        assert done.refused and not done.changes


def test_someone_who_is_no_healer_or_gravely_ill_treats_nobody() -> None:
    document = scene(wound(), here=(DACE,), pack=(BANDAGE,))
    assert treat(sim(document), DRESS, healer=DACE, turn_key="1").refused
    grave = with_healer(wound(), people={WEN: [ill(grave=NOW - 60, recovers=NOW + DAY)]})
    assert asked(grave, DRESS).refused


@pytest.mark.parametrize("rows, expected", [((), []), ((ill(shows=NOW + DAY),), []), ((wound(),), [DRESS]),
                                            ((ill(known=True),), [NURSE, DOSE]), ((ill(),), [NURSE, DOSE, EXAMINE])])
def test_what_is_offered_tells_nothing_hidden(rows: tuple[dict[str, Any], ...], expected: list[str]) -> None:
    assert wanted(sim(scene(*rows))) == expected


@pytest.mark.parametrize(("place", "heals"), [
    ({"services": ["hospitality"], "name": "The Crow"}, False), ({"services": ["hospital"], "name": "St. Orla's"}, True),
    ({"services": [], "name": "The Mercy Hospital"}, True), ({"services": ["lodging"], "name": "Hospitality House"}, False)])
def test_an_inns_hospitality_is_no_hospital(place: dict[str, Any], heals: bool) -> None:
    from app.apps.rpg.rules.health.healers import healer_place

    assert healer_place(place) is heals


def test_one_worn_down_with_no_wound_is_told_what_mends_it() -> None:
    # The Hollowmere playtest: at half their health, a hero asked to be dressed was told only that they had no wound.
    whole, worn = scene(), scene()
    worn["simulation_state"]["player_state"]["hp"] = 9
    assert list(treat(sim(whole), DRESS).lines) == ["You have no wound to dress."]
    [told] = treat(sim(worn), DRESS).lines
    assert told.startswith("You have no wound to dress.") and "rest" in told and "draught" in told

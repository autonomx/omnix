"""Wards (docs/rpg/design/powers.md, section 10): what bars a way in, sees what is done in its place, or holds a record;
what opens each, for how long, what working against one is, and the other ways past it."""
from __future__ import annotations

from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.rules.consequences import world_facts
from app.apps.rpg.rules.crime import law as L, notice, record as R, trespass
from app.apps.rpg.rules.dialogue.plan import speaker_topics
from app.apps.rpg.rules.interactions.items import use_item
from app.apps.rpg.rules.powers import contract, opening, trail, wards, workings
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.session.turn import resolution
from app.apps.rpg.session.turn.acts.law import wards_saw
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.working import worked
from tests.unit.rpg.test_crime_places import FLAGON, HILDE, ORIK, SMITHY, SQUARE, TOWN, _at
from tests.unit.rpg.test_finding import _full
from tests.unit.rpg.test_power_workings import SALT, _band, _finish, _working

GATE = {"id": "ward:gate", "source": "magic", "strength": 13, "job": "bars", "name": "the salt line"}
EYE = {"id": "ward:eye", "source": "magic", "strength": 13, "job": "sees", "name": "the lidless eye", "owner": HILDE}
PAGE = {"id": "ward:page", "source": "magic", "strength": 13, "job": "holds", "name": "the shut ledger",
        "holds": {"fact": "world:debts", "text": "Half the square owes the Council."},
        "also": {"person": ORIK, "copy": "item:ledger-copy"}}
UNSEAL = {"ability_id": "a:unseal", "name": "Unseal", "power": "magic", "tier": 1, "cooldown_turns": 1, "effect_ops": [
    {"op": "unlock_scene_affordance", "amount": 0}], "opens": ["magic"], "purpose": "utility", "resource_cost": {"mana": 5}}


def _town(*here: dict[str, Any], place: str = SQUARE, at: str = "", present: tuple[str, ...] = (), hour: float = 10,
          **source: Any) -> dict[str, Any]:
    """The hero at ``at`` (else the place warded) with the town's ``place`` under the wards given."""
    document = _at(at or place, hour=hour, present=present)
    simulation = _full(document)["simulation_state"]
    simulation["world_model"]["powers"] = {"harm_kinds": [], "sources": [
        {"source": "magic", "name": "Arcana", "risk": "none", **source}, {"source": "psionics", "name": "the Sight", "risk": "none"}]}
    simulation["world_model"]["locations"][place]["wards"] = [dict(row) for row in here]
    return reduce(document, [SALT])[0]


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _ward(document: dict[str, Any], ward_id: str) -> wards.Ward:
    found = wards.find(_sim(document), ward_id)
    assert found is not None
    return found


def _cast(document: dict[str, Any], ability: dict[str, Any] = UNSEAL, target: str = "") -> resolution.Resolution:
    document["state"].setdefault("ability_tree", {"abilities": [ability]})
    document["state"]["ability_tree"]["abilities"] = [ability]
    document["state"].setdefault("ability_state", {}).update(unlocked=[ability["ability_id"]], ready_at={})
    planned = PlannedAction(mechanic="ability", target_id=ability["ability_id"], second_target_id=target, reason="out_of_fight")
    made = resolution.resolve_turn(planned, document, "")
    assert made is not None
    return made


# -- what opens one -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("row", "place", "at"), [(GATE, SMITHY, SQUARE), (EYE, SQUARE, SQUARE), (PAGE, SQUARE, SQUARE)])
def test_each_job_gives_way_to_its_own_source_only(row: dict[str, Any], place: str, at: str) -> None:
    document = _town(row, place=place, at=at)
    ward = _ward(document, row["id"])
    assert not wards.is_open(_sim(document), ward) and wards.in_reach(_sim(document)) == [ward]
    other = _cast(document, {**UNSEAL, "power": "psionics", "opens": ["psionics"]}, ward.ward_id)
    assert other.refused and "made by another power" in other.lines[0]
    done = _cast(document, target=ward.ward_id)
    assert not done.refused and "gives way to Unseal" in " ".join(done.lines)
    after = _sim(reduce(document, done.changes)[0])
    assert wards.is_open(after, ward) and not wards.in_reach(after)
    act, = [change for change in done.changes if isinstance(change, c.ActCommitted)]
    assert (act.kind, act.place_id) == ("break_in", place)


def test_one_act_opens_only_what_its_tier_can() -> None:
    document = _town({**EYE, "strength": 16})
    refused = _cast(document, target="ward:eye")
    assert refused.refused and "beyond Unseal" in refused.lines[0]
    assert not _cast(document, {**UNSEAL, "tier": 2}, "ward:eye").refused


def test_a_working_rolls_against_the_wards_strength_and_opens_it() -> None:
    document = _town({**EYE, "strength": 18}, at=SQUARE)
    rite = _working(kind="open", opens=["magic"], tier=3)
    work, _ = workings.begin(document, rite, "ward:eye")
    assert work is not None and work.difficulty == 18
    after, done = _finish(document, rite, "ward:eye", wanted=_band("strong", "success"))
    assert wards.is_open(_sim(after), _ward(after, "ward:eye")) and not done.record.get("ward_told")
    assert [use.on_owner for use in done.used] == [True]
    assert "no answer to" in workings.begin(document, _working(kind="open", opens=["psionics"]), "ward:eye")[1]


def test_how_long_one_stays_open_goes_by_whose_it_is() -> None:
    document = _town(EYE, {**EYE, "id": "ward:group", "owner": TOWN}, {**GATE, "owner": ""})
    simulation, now = _sim(document), clock(_sim(document))
    assert wards.until(simulation, _ward(document, "ward:eye")) == notice.next_step_minute(simulation, HILDE, now) > now
    assert wards.until(simulation, _ward(document, "ward:group")) == now + wards.OPEN_MINUTES
    assert wards.until(simulation, _ward(document, "ward:gate")) == now + wards.OPEN_MINUTES


def test_what_a_working_opens_is_still_open_when_its_hours_are_over() -> None:
    for turn in range(60):
        document = _town(EYE, hour=8)
        done = worked(document, _working(kind="open", hours=8, opens=["magic"]), "ward:eye", turn_key=str(turn))
        opened = next((change for change in done.changes if isinstance(change, c.WardOpened)), None)
        if opened is not None:
            break
    assert opened is not None and opened.until > clock(_sim(document)) + 8 * 60


# -- barring ---------------------------------------------------------------------------------------------------------------
def test_one_that_bars_a_road_keeps_the_hero_out_until_it_gives_way() -> None:
    document = _town({**GATE, "from": SQUARE}, place=SMITHY, at=SQUARE)
    simulation = _sim(document)
    assert wards.bar(simulation, SMITHY, SQUARE) is not None
    assert wards.bar(simulation, SMITHY, FLAGON) is None and wards.bar(simulation, SMITHY) is None  # another road is free
    planned = PlannedAction(mechanic="travel", target_id=SMITHY)
    refused = resolution.resolve_turn(planned, document, "")
    assert refused is not None and refused.refused and "The salt line bars the way into The Smithy" in refused.lines[0]
    done = _cast(document, target="ward:gate")
    after, _ = reduce(document, done.changes)
    gone = resolution.resolve_turn(planned, after, "")
    assert gone is not None and not gone.refused


def test_its_key_and_the_household_pass_one_that_bars() -> None:
    document = _town({**GATE, "also": {"key": "item:charm"}}, place=SMITHY, at=SQUARE)
    assert trespass.entry(_sim(document), SMITHY).lines
    keyed, _ = reduce(document, [c.ItemAdded(item_id="item:charm", name="Hilde's Charm", quantity=1, definition_id="item:charm")])
    assert wards.bar(_sim(keyed), SMITHY, SQUARE) is None


# -- seeing ----------------------------------------------------------------------------------------------------------------
def _identified(document: dict[str, Any]) -> list[bool]:
    book = L.state(_sim(document))
    return [bool((LB.case(book, act["law_id"], R.incident_of(act["act_id"])) or {}).get("identified"))
            for act in book.get(LB.ACTS, {}).values() if act.get("law_id")]


def _offence(document: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """A lock of the place picked with nobody by, and what a ward there makes of it."""
    act = c.ActCommitted(act_id="act:1", kind="break_in", law_id=L.law_at(_sim(document)), place_id=SQUARE, victim_id=ORIK,
                         minute=clock(_sim(document)), band="success")
    made = wards_saw(document, resolution.Resolution([act], ["Done."]))
    assert made is not None
    return reduce(document, made.changes)[0], made.lines


def test_one_that_sees_reports_an_offence_at_once_where_there_is_a_law() -> None:
    after, lines = _offence(_town(EYE))
    assert _identified(after) == [True] and lines[-1] == "The lidless eye saw it, and the watch knows at once."


def test_where_no_law_holds_its_owner_simply_knows() -> None:
    document = _town(EYE)
    _sim(document)["world_model"]["watch"] = []
    after, lines = _offence(document)
    assert trail.knows(_sim(after), HILDE, "player") is not None and "Hilde knows at once" in lines[-1]


def test_one_that_gave_way_sees_nothing() -> None:
    document, _ = reduce(_town(EYE), [c.WardOpened(ward_id="ward:eye", place_id=SQUARE, until=10_000)])
    after, lines = _offence(document)
    assert _identified(after) == [False] and lines == ["Done."]


def test_a_power_used_under_one_is_known_to_its_owner() -> None:
    document = _town(EYE)
    done = _cast(document, {**UNSEAL, "effect_ops": [{"op": "restore_resource", "resource": "mana", "amount": 1}], "opens": [],
                            "purpose": "survival"})
    after, _ = reduce(document, done.changes)
    assert not done.refused and trail.knows(_sim(after), HILDE, "player") is not None
    assert any("lidless eye saw it" in line for line in done.lines)


def test_the_power_that_opens_it_is_not_seen_by_it() -> None:
    done = _cast(_town(EYE), target="ward:eye")
    assert not any("saw it" in line for line in done.lines)


def test_a_stranger_is_warned_by_one_and_then_charged() -> None:
    document = _town(EYE)
    for row in _sim(document)["world_model"]["watch"]:
        row["forbids"] = ["magic"]
    _sim(document)["world_model"]["start_location_id"] = ""
    spark = {**UNSEAL, "effect_ops": [{"op": "restore_resource", "resource": "mana", "amount": 1}], "opens": [], "purpose": "survival"}
    first = _cast(document, spark)
    assert any("forbidden here" in line for line in first.lines) and not [a for a in first.changes if isinstance(a, c.ActCommitted)]
    after, _ = reduce(document, first.changes)
    second = _cast(after, spark)
    act, = [change for change in second.changes if isinstance(change, c.ActCommitted)]
    assert act.kind == "forbidden_power"
    assert _identified(reduce(after, second.changes)[0]) == [True]


# -- holding ---------------------------------------------------------------------------------------------------------------
def _reads(document: dict[str, Any]) -> bool:
    return world_facts(_sim(document)).get("world:debts", {}).get("known") is True


def test_what_one_held_is_known_for_good_from_it_from_whoever_knows_and_from_a_copy() -> None:
    document = _town(PAGE, present=(ORIK,))
    assert not _reads(document)
    opened, _ = reduce(document, _cast(document, target="ward:page").changes)
    assert _reads(opened)
    assert ("record:ward:page", "what the shut ledger keeps from being read") in speaker_topics(_sim(document), ORIK)
    told, changes = wards.told_by(_sim(document), ORIK, ["record:ward:page"])
    assert told[0]["you_know_and_tell"] == PAGE["holds"]["text"] and _reads(reduce(document, changes)[0])
    assert not wards.told_by(_sim(document), HILDE, ["record:ward:page"])[1]
    carrying, _ = reduce(document, [c.ItemAdded(item_id="item:ledger-copy", name="Copied Ledger", quantity=1,
                                               definition_id="item:ledger-copy")])
    read = use_item(_sim(carrying), "item:ledger-copy")
    assert _reads(reduce(carrying, read.changes)[0])
    assert not wards.topics(_sim(opened), ORIK)  # there is nothing left to ask


# -- failing on one --------------------------------------------------------------------------------------------------------
def test_a_working_that_fails_on_one_is_told_of_once_whatever_its_job() -> None:
    document = _town({**PAGE, "owner": HILDE})
    rite = _working(kind="open", opens=["magic"], count=1)
    after, done = _finish(document, rite, "ward:page", wanted=_band("failure"))
    assert any("felt it" in line for line in done.lines) and _identified(after) == [True] and not _reads(after)
    after["state"]["ability_state"]["ready_at"] = {}
    again = next(done for turn in range(1000, 1200) if (done := worked(after, rite, "ward:page", turn_key=str(turn))).changes
                 and any(isinstance(change, c.WorkingDone) and change.band == "failure" for change in done.changes))
    assert not any("felt it" in line for line in again.lines)


def test_one_that_is_nobodys_tells_nobody() -> None:
    document = _town(PAGE)
    _, done = _finish(document, _working(kind="open", opens=["magic"]), "ward:page", wanted=_band("failure"))
    row = next(change for change in done.changes if isinstance(change, c.WorkingDone))
    assert (row.ward_told != "") == bool(_ward(document, "ward:page").owner)


def test_a_power_opens_a_lock_before_a_ward_unless_the_ward_is_named() -> None:
    document = _town(EYE)
    both = contract.power_of({**UNSEAL, "opens": ["locks", "magic"]})
    assert both is not None
    found, _ = opening.choose(_sim(document), "ward:eye", both)
    assert found.ward is not None and found.ward.ward_id == "ward:eye"

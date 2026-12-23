"""The joint gate (docs/rpg/design/disease-and-medicine.md, section 14): one outbreak's whole life in a governed town
of the starter's, day by day through the world's own tick, with its people, its healer, its market, its council and a
caravan out of it; and the same days with Sickness Off."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.rules.economy import events
from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import sick
from app.apps.rpg.rules.health.treat import EXAMINE, fee, treat
from app.apps.rpg.rules.politics.effective import quarantined
from app.apps.rpg.rules.settings import DEFAULTS
from tests.unit.rpg.health_worlds import DAY, after, crowd, health, lived, opened, outbreak
from tests.unit.rpg.test_politics_day import COUNCIL, _governed, _polity, _town

MARTA = "npc:marta"
FENN = "location:fenn"


def _sim(document: dict[str, Any]) -> dict[str, Any]:
    return document["simulation_state"]


def _city(sickness: str) -> tuple[dict[str, Any], str, str]:
    """The starter's governed town with two dozen more in it and a fever beginning tomorrow, Fenn with as many, the
    hero on a moor of their own away from both; the document, the town and the outbreak's id."""
    document = _governed()
    simulation, town = _sim(document), _town(document)
    simulation.setdefault("campaign_rules", {})["settings"] = {
        **DEFAULTS, "sickness": sickness, "hunger": "off", "thirst": "off", "fatigue": "off", "going_without": "off"}
    world = simulation["world_model"]
    for place, land in ((FENN, {"kind": "town", "settlement": FENN}), ("location:moor", {"kind": "wild"})):
        world["locations"][place] = {"name": place[9:].title(), "land": land}
    crowd(document, 24, town)
    crowd(document, 24, FENN, stem="f")
    simulation["player_state"]["location_id"] = "location:moor"
    keeper = next(row for row in world["watch"] if COUNCIL.endswith(row["group_id"].split(":")[-1]))
    world["watch"] = [{**keeper, "location_id": town, "jail_id": town}]  # the council keeps the town's law
    for bloc in _polity(document)["blocs"].values():
        bloc["stances"] = {**(bloc.get("stances") or {}), "sickness": 2}
    begins = document["runtime_state"]["day_turned"] + 1
    row = outbreak(town, begins=begins, severity=4)
    return opened(document, row), town, row["id"]


def _days(document: dict[str, Any], count: int) -> list[dict[str, Any]]:
    """The document at the start of each of the next ``count`` days."""
    seen = []
    for _ in range(count):
        document = lived(document, DAY)
        seen.append(document)
    return seen


def _today(document: dict[str, Any]) -> int:
    return _sim(document)["environment"]["absolute_minutes"] // DAY


def _plague(document: dict[str, Any]) -> list[dict[str, Any]]:
    running = events.running(_sim(document)["world_economy"].get("events", {}), _today(document))
    return [row for row in running.values() if row["kind"] == "plague"]


def test_an_outbreaks_whole_life_in_its_town() -> None:
    document, town, key = _city("normal")
    row = health(document)["outbreaks"][key]
    days = {_today(document): document for document in _days(document, row["ends"] - row["begins"] + 3)}

    # it climbs, wanes, and ends on its day
    ill = {day: health(at)["outbreaks"][key]["ill"] for day, at in days.items() if key in health(at)["outbreaks"]}
    assert max(ill) == row["ends"] - 1 or max(ill) == row["ends"]
    most = max(ill.values())
    top = next(day for day in ill if ill[day] == most)
    assert most >= 4 and top <= row["wanes"] and ill[row["begins"]] < most and ill[max(ill)] < most
    assert not health(days[max(days)])["outbreaks"].get(key) and health(days[max(days)])["ended"][key]

    # its people take to their beds, and get up again
    cases = {npc for at in days.values() for npc, held in health(at).get("people", {}).items() if C.courses(held)}
    abed = {npc for day, at in days.items() for npc in sick.laid_up(_sim(at), day)}
    assert abed and abed <= cases
    assert not sick.laid_up(_sim(days[max(days)]), max(days))

    # its market bears it at its severity, from the day after it begins to its last
    borne = [day for day, at in days.items() if _plague(at)]
    assert borne == list(range(row["begins"] + 1, row["ends"] + 1))
    [event] = _plague(days[top])
    output, demand, medicine = events.SEVERITY_K[4]
    assert event["figures"] == {"output": {"*": output}, "demand": {"*": demand, "medicine": medicine}}

    # the council shuts the gates at a sitting of its own, and they open when it is over
    shut = [day for day, at in days.items() if town in quarantined(_sim(at), day)]
    assert shut and shut[-1] <= row["ends"] and shut == list(range(shut[0], shut[-1] + 1))
    assert not quarantined(_sim(days[max(days)]), max(days))


def test_a_healer_treats_one_of_its_sick_for_the_heros_fee() -> None:
    document, town, key = _city("normal")
    document = _days(document, 8)[-1]
    simulation = _sim(document)
    now = simulation["environment"]["absolute_minutes"]
    patient = next(npc for npc, held in health(document)["people"].items()
                   if any(C.stage(course, now) == C.SICK for course in C.courses(held)))
    infirmary = simulation["world_model"]["npcs"][MARTA]["location_id"]
    simulation["player_state"]["location_id"] = infirmary
    simulation["present_npc_state"] = {"location_id": infirmary, "present_npc_ids": [MARTA, patient]}
    price = fee(simulation, MARTA, EXAMINE)
    looked = treat(simulation, EXAMINE, patient=patient, healer=MARTA, turn_key="turn:9")
    assert not looked.refused, looked.lines
    paid = [change for change in looked.changes if change.type == "purse_changed"]
    assert price > 0 and sum(change.delta_copper for change in paid) == -price
    [course] = C.courses(health(after(document, looked.changes))["people"][patient])
    assert course["known"] is True and course["outbreak"] == key


def test_the_same_days_with_sickness_off() -> None:
    document, town, key = _city("off")
    row = health(document)["outbreaks"][key]
    days = _days(document, row["ends"] - row["begins"] + 3)
    assert not any(C.courses(held) for at in days for held in health(at).get("people", {}).values())
    assert not any(quarantined(_sim(at), _today(at)) for at in days)
    assert [_today(at) for at in days if key in health(at).get("outbreaks", {})][-1] in {row["ends"] - 1, row["ends"]}
    assert not health(days[-1]).get("outbreaks")


def test_a_caravan_out_of_it_carries_it_on_through_the_worlds_tick(monkeypatch) -> None:
    from app.apps.rpg.rules.health import outbreaks

    document, town, key = _city("normal")
    row = health(document)["outbreaks"][key]
    document = _days(document, row["peak"] - row["begins"] + 1)[-1]
    day = _today(document)
    _sim(document)["world_economy"].setdefault("caravans", {})["c1"] = {
        "state": "arrived", "origin": town, "destination": FENN, "at": FENN, "departed": day - 1, "ended": day + 1}  # in at the next close
    real = outbreaks.deterministic_roll
    monkeypatch.setattr(outbreaks, "deterministic_roll",
                        lambda seed, low, high: low if "spread" in seed else real(seed, low, high))
    days = _days(document, 12)
    begun = {name: held for at in days for name, held in health(at)["outbreaks"].items() if held["settlement"] == FENN}
    [(name, carried)] = begun.items()
    assert carried["by"] == "caravan" and carried["source"] == key and FENN in carried["reached"]
    assert any(health(at)["outbreaks"].get(name, {}).get("ill") for at in days)  # and its people fall ill of it

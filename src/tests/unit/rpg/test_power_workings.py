"""Workings (docs/rpg/design/powers.md, section 10): a power that takes hours and something it uses up. Its hours are
lived, its end is one check in four bands, and what breaks it off costs only the hours so far."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.rules import ability_use, rest, wayside
from app.apps.rpg.rules.crime import notice
from app.apps.rpg.rules.interactions.items import inventory_items
from app.apps.rpg.rules.powers import contract, things, wards, workings
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.session.turn.working import worked
from tests.unit.rpg.test_crime_places import FLAGON, HILDE, ORIK, SQUARE, _at
from tests.unit.rpg.test_finding import _full
from tests.unit.rpg.test_wayside_encounters import BAND, _campaign, _dealt

SALT = c.ItemAdded(item_id="item:salt", name="Grave Salt", quantity=6, definition_id="item:salt")
WILD_WARD = {"kind": "ward", "hours": 4}


def _working(kind: str = "ward", hours: int = 4, *, tier: int = 1, count: int = 3, **more: Any) -> dict[str, Any]:
    return {"ability_id": "a:rite", "name": "Salt Circle", "power": "magic", "tier": tier, "cooldown_turns": 1,
            "rolls_with": "arcana", "resource_cost": {"mana": 5}, "effect_ops": [], "purpose": "utility",
            "takes": {"supply": "item:salt", "count": count}, "working": {"kind": kind, "hours": hours}, **more}


def _ready(document: dict[str, Any], *, risk: str = "none", dangers: str = "as_the_world_says", supplies: int = 6) -> dict[str, Any]:
    simulation = _full(document)["simulation_state"]
    simulation["world_model"]["powers"] = {"harm_kinds": [], "sources": [{"source": "magic", "name": "Arcana", "risk": risk}]}
    simulation["campaign_rules"] = {**simulation.get("campaign_rules", {}),
                                    "settings": {**simulation.get("campaign_rules", {}).get("settings", {}), "power_dangers": dangers}}
    return reduce(document, [SALT.model_copy(update={"quantity": supplies})] if supplies else [])[0]


def _wild(**more: Any) -> dict[str, Any]:
    return _ready(_campaign(), **more)


def _salt(document: dict[str, Any]) -> int:
    return sum(int(row.get("qty") or row.get("quantity") or 0) for row in inventory_items(document["simulation_state"])
               if "salt" in str(row.get("item_id")))


def _finish(document: dict[str, Any], ability: dict[str, Any], target: str = "", *,
            wanted: Callable[[workings.Finished], bool]) -> tuple[dict[str, Any], workings.Finished]:
    """The working's end for the first turn whose roll comes out as wanted."""
    work, why = workings.begin(document, ability, target)
    assert work is not None, why
    who = notice.present(document["simulation_state"])
    for turn in range(400):
        done = workings.finish(document, ability, work, turn_key=str(turn), who=who)
        if wanted(done):
            return reduce(document, done.changes)[0], done
    raise AssertionError("no roll came out so")


def _band(*bands: str) -> Callable[[workings.Finished], bool]:
    return lambda done: done.band in bands


def _natural(done: workings.Finished) -> int:
    return next(change.natural for change in done.changes if isinstance(change, c.CheckResolved))


# -- each band ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("band", "left", "camped"), [
    (("strong", "success"), 3, True), (("cost",), 3, True), (("failure",), 4, False)])
def test_each_band_pays_and_does_what_it_does(band: tuple[str, ...], left: int, camped: bool) -> None:
    after, done = _finish(_wild(), _working(), wanted=_band(*band))
    assert _salt(after) == left  # all three used up, or two of three kept back rounded so that one is saved
    assert wards.camp_warded(after["simulation_state"], "loc:wood") is camped
    assert -sum(change.mana for change in done.changes if isinstance(change, c.ResourcesChanged)) == 5
    assert ability_use.not_ready(after, _working())  # its cooldown
    assert done.record["kind"] == "working"


def _turned(done: workings.Finished) -> list[int]:
    return [change.delta for change in done.changes if isinstance(change, c.HpChanged)]


def test_a_working_that_turns_back_does_so_once_and_never_kills() -> None:
    document = _wild(risk="backlash")
    ability = _working(tier=2)
    _, cost = _finish(document, ability, wanted=_band("cost"))
    assert _turned(cost) == [-10] and any("turns on you" in line for line in cost.lines)  # a tenth of 50 for each tier
    _, both = _finish(document, ability, wanted=lambda done: _natural(done) == 1)
    assert _turned(both) == [-10]
    _, fine = _finish(document, ability, wanted=lambda done: done.band == "success" and _natural(done) != 1)
    assert not _turned(fine)
    document["simulation_state"]["player_state"].update(hp=3, resources={
        **document["simulation_state"]["player_state"]["resources"], "hp": {"current": 3, "max": 50}})
    _, weak = _finish(document, ability, wanted=_band("cost"))
    assert _turned(weak) == [-2]
    _, off = _finish(_wild(risk="backlash", dangers="none"), ability, wanted=_band("cost"))
    assert not _turned(off)  # "at a cost" costs no more than a success


def test_the_same_working_again_at_once_is_harder() -> None:
    document = _wild()
    after, _ = _finish(document, _working(), wanted=_band("failure"))
    after["state"]["ability_state"]["ready_at"] = {}
    done = worked(after, _working(), "", turn_key="9")
    assert not done.refused
    checked = next(change for change in done.changes if isinstance(change, c.CheckResolved))
    assert any(row.get("disadvantage") or "disadvantage" in str(row).lower() for row in done.rolls), checked


# -- its hours -----------------------------------------------------------------------------------------------------------
def test_its_hours_are_lived_before_its_end() -> None:
    document = _wild()
    before = clock(document["simulation_state"])
    done = worked(document, _working(), "", turn_key="2")
    assert not done.refused and done.minutes == done.stepped == 240  # the world's tick then moves the clock by them
    row = next(change for change in done.changes if isinstance(change, c.WorkingDone))
    assert row.at == before + 240 and done.lines[0] == "4 hours at Salt Circle."


@pytest.mark.parametrize(("ability", "said"), [
    (_working(count=7), "Salt Circle"), (_working(kind="seek"), "Whom or what"), (_working(kind="mend"), "mends a companion")])
def test_what_cannot_be_begun_costs_nothing(ability: dict[str, Any], said: str) -> None:
    done = worked(_wild(), ability, "", turn_key="2")
    assert done.refused and said in done.lines[0]
    assert [change.type for change in done.changes] == ["turn_counted"]


def test_a_ward_is_laid_around_a_camp_in_the_wild_only_and_once_a_night() -> None:
    town = _ready(_campaign(here="loc:ash"))
    assert "in the wild" in workings.begin(town, _working())[1]
    document, _ = _finish(_wild(), _working(), wanted=_band("strong", "success"))
    document["state"]["ability_state"]["ready_at"] = {}
    assert workings.begin(document, _working())[1] == "Your camp here is warded until dawn already."


def test_a_band_halfway_breaks_it_off_and_finds_nobody_asleep(monkeypatch: pytest.MonkeyPatch) -> None:
    document = _dealt(_wild(), BAND)
    monkeypatch.setitem(wayside.BASE_CHANCE, "hostile", 2000)
    done = worked(document, _working(), "", turn_key="2")
    after, _ = reduce(document, done.changes)
    assert 120 <= done.minutes == done.stepped <= 130 and "a band comes upon you" in done.lines[0] and "Nothing it takes is used up." in done.lines[0]
    assert _salt(after) == 6 and not any(isinstance(change, c.WorkingDone) for change in done.changes)
    assert wayside.encounter_of(after["simulation_state"])["place"] == "loc:wood"
    assert not after["simulation_state"].get("combat_state", {}).get("surprised")


def test_under_a_roof_no_band_comes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(wayside.BASE_CHANCE, "hostile", 2000)
    document = _dealt(_ready(_campaign(here="loc:ash")), BAND)
    document["simulation_state"]["world_model"]["npcs"]["npc:mara"]["known"] = True
    monkeypatch.setattr(workings, "_sought", lambda simulation, target: "Mara Fenn")
    done = worked(document, _working(kind="seek"), "npc:mara", turn_key="2")
    assert done.minutes == 240 and any(isinstance(change, c.WorkingDone) for change in done.changes)


@pytest.mark.parametrize("hours", [1, 8])
def test_the_chance_of_a_band_goes_by_the_hours(monkeypatch: pytest.MonkeyPatch, hours: int) -> None:
    document = _dealt(_wild(), BAND)
    monkeypatch.setitem(wayside.BASE_CHANCE, "hostile", 40)
    simulation = document["simulation_state"]
    _card, chance = wayside._camp_chance(simulation)
    came = sum(wayside.band_within(simulation, hours, turn_key=str(turn)) is not None for turn in range(2000))
    assert abs(came / 2000 - chance * hours / 800) < 0.03


def test_hunger_that_grows_breaks_it_off_and_a_death_ends_it(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.session.turn import cut_short

    document = _wild()
    lived = cut_short.live_through
    rolled: list[int] = []
    monkeypatch.setattr(wayside, "band_within", lambda *a, **k: rolled.append(1))

    def stops(session: Any, minutes: int, *rest_: Any, **more: Any) -> Any:
        from dataclasses import replace

        return replace(lived(session, min(minutes, 90), *rest_, **more), stopped="hunger", minutes=90)

    monkeypatch.setattr(cut_short, "live_through", stops)
    done = worked(document, _working(), "", turn_key="2")
    after, _ = reduce(document, done.changes)
    assert not rolled and done.minutes == 90 and "You break Salt Circle off" in done.lines[0] and _salt(after) == 6


def test_what_it_needs_is_looked_at_again_when_its_hours_are_over(monkeypatch: pytest.MonkeyPatch) -> None:
    document = _wild(supplies=3)
    from app.apps.rpg.session.turn import cut_short
    from dataclasses import replace

    lived = cut_short.live_through

    def eats(session: Any, minutes: int, *args: Any, **more: Any) -> Any:  # one of them eaten in its hours
        spent = lived(session, minutes, *args, **more)
        held = next(row for row in inventory_items(session["simulation_state"]) if "salt" in str(row.get("item_id")))
        return replace(spent, changes=[*spent.changes, c.ItemRemoved(item_id=held["item_id"], quantity=1)])

    monkeypatch.setattr(cut_short, "live_through", eats)
    done = worked(document, _working(), "", turn_key="2")
    after, _ = reduce(document, done.changes)
    assert "breaks off as it ends" in done.lines[0] and _salt(after) == 2 and done.minutes == 240
    assert not any(isinstance(change, c.CheckResolved) for change in done.changes)


# -- a warded camp ---------------------------------------------------------------------------------------------------------
def test_a_warded_camp_halves_the_nights_band_until_dawn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(wayside.BASE_CHANCE, "hostile", 40)
    document = _dealt(_wild(), BAND)
    simulation = document["simulation_state"]
    plain = {turn for turn in range(1500) if wayside.camp_due(simulation, turn_key=str(turn)) is not None}
    warded, _ = reduce(document, [c.WorkingDone(ability_id="a:rite", name="Salt Circle", working="ward", band="success",
                                                place_id="loc:wood", at=clock(simulation), camp_until=things.dawn_after(simulation))])
    fewer = {turn for turn in range(1500) if wayside.camp_due(warded["simulation_state"], turn_key=str(turn)) is not None}
    assert fewer < plain and abs(len(fewer) - len(plain) / 2) < len(plain) * 0.2
    for state in (simulation, warded["simulation_state"]):  # an animal that keeps watch does as much, and both no more
        state["player_state"]["animal"] = {"id": "animal:dog:1", "place": "with", "state": "well", "trust": 25}
        assert {turn for turn in range(1500) if wayside.camp_due(state, turn_key=str(turn)) is not None} == fewer
    warded["simulation_state"]["environment"]["absolute_minutes"] += 1440  # another night
    assert not wards.camp_warded(warded["simulation_state"], "loc:wood")
    assert rest is not None


# -- seeking ------------------------------------------------------------------------------------------------------------------
def _town(hour: float = 23, **more: Any) -> dict[str, Any]:
    from app.apps.rpg.rules.hero_knowledge import world_entries

    document = _ready(_at(SQUARE, hour=hour), **more)
    assert world_entries(document["simulation_state"]).get(ORIK)
    return document


def test_a_seeking_names_the_settlement_and_one_line_answers_every_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workings, "_sought", lambda simulation, target: "Orik" if target == ORIK else "Hilde")
    document, seek = _town(), _working(kind="seek")
    _, found = _finish(document, seek, ORIK, wanted=_band("strong", "success", "cost"))
    assert found.lines[-1].startswith("Orik is in ") and "house" not in found.lines[-1].lower()  # asleep at home
    people = document["simulation_state"]["world_model"]["npcs"]
    said = []
    for gone in ("dead", "far"):
        people[ORIK].pop("dead", None)
        if gone == "dead":
            people[ORIK]["dead"] = True
        else:
            world = document["simulation_state"]["world_model"]
            for place in world["locations"].values():
                place["region_id"] = "region:elsewhere"
            world["locations"][SQUARE]["region_id"] = "region:here"
            world.setdefault("regions", {})["region:elsewhere"] = {"id": "region:elsewhere", "name": "the Far Downs"}
        after, done = _finish(document, seek, ORIK, wanted=_band("strong", "success", "cost"))
        said.append(done.lines[-1])
        assert _salt(after) == 3  # all of it is spent
    assert said == [workings.NOTHING_FOUND] * 2
    _, reached = _finish(document, _working(kind="seek", tier=3), ORIK, wanted=_band("strong", "success", "cost"))
    assert reached.lines[-1] == "Orik is in the Far Downs now."  # the world, not the region


def test_someone_hiding_is_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.others import HIDING

    monkeypatch.setattr(workings, "_sought", lambda simulation, target: "Hilde")
    document = _town(hour=12)
    real = routines.whereabouts

    def hidden(simulation: Any, minute: int, *args: Any, **more: Any) -> Any:
        from dataclasses import replace

        rows = real(simulation, minute, *args, **more)
        return {**rows, HILDE: replace(rows[HILDE], activity=HIDING)}

    monkeypatch.setattr(routines, "whereabouts", hidden)
    _, done = _finish(document, _working(kind="seek"), HILDE, wanted=_band("strong", "success", "cost"))
    assert done.lines[-1] == workings.NOTHING_FOUND


def test_only_who_the_hero_knows_of_can_be_sought() -> None:
    document = _ready(_at(FLAGON))
    known = dict(workings.seekable(document["simulation_state"]))
    unknown = next(npc for npc in document["simulation_state"]["world_model"]["npcs"] if npc not in known)
    assert "met or heard of" in workings.begin(document, _working(kind="seek"), unknown)[1]


def test_a_thing_is_sought_at_every_seller_and_in_every_pack(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.apps.rpg.rules.powers import learning

    simulation = _town()["simulation_state"]
    world, thing = simulation["world_model"], "item:odd_lens"
    monkeypatch.setattr(learning, "sellers_of", lambda model, item: [ORIK, "stall:lenses", HILDE])
    world["npcs"][ORIK]["dead"] = True
    world.setdefault("providers", {})["stall:lenses"] = {"location_id": SQUARE}
    assert workings._whereabouts_of_thing(simulation, thing)[0] == SQUARE  # the dead sell nothing; a stall is where it stands
    world["providers"].pop("stall:lenses")
    assert workings._whereabouts_of_thing(simulation, thing) == [workings._whereabouts(simulation, HILDE)] != [""]
    monkeypatch.setattr(learning, "sellers_of", lambda model, item: [])
    assert workings._whereabouts_of_thing(simulation, thing) == []
    monkeypatch.setattr(workings, "companions", lambda state: [{"npc_id": HILDE, "inventory": {"items": [{"item_id": thing}]}}])
    assert workings._whereabouts_of_thing(simulation, thing) == [workings.hero_location(simulation)]


def test_one_hidden_or_too_far_hides_no_other_of_the_same_thing(monkeypatch: pytest.MonkeyPatch) -> None:
    simulation = _town()["simulation_state"]
    places, thing = simulation["world_model"]["locations"], "item:odd_lens"
    here = places[workings.hero_location(simulation)]
    places["place:cellar"] = {"id": "place:cellar", "name": "A Cellar", "region_id": here.get("region_id"), "hidden": True}
    places["place:afar"] = {"id": "place:afar", "name": "Farmarch", "kind": "ruin", "region_id": "region:afar"}
    powers = [contract.power_of(_working(kind="seek", tier=tier)) for tier in (1, 3)]
    asked, strong = [workings.Working(power, contract.SEEKING, 60, 10, thing, "The odd lens") for power in powers if power]
    monkeypatch.setattr(workings, "_whereabouts_of_thing", lambda state, item: ["place:cellar", "place:afar"])
    assert workings._found(simulation, asked) == ([], workings.NOTHING_FOUND)
    monkeypatch.setattr(workings, "_whereabouts_of_thing", lambda state, item: ["place:cellar", "place:afar", SQUARE])
    near = workings._found(simulation, asked)
    assert near != ([], workings.NOTHING_FOUND) and workings._found(simulation, strong) == near  # the nearer, for one who could tell both
    monkeypatch.setattr(workings, "_whereabouts_of_thing", lambda state, item: ["place:afar"])
    assert workings._found(simulation, strong) == ([], "The odd lens is in Farmarch now.")

# -- what an author writes ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("change", "said"), [
    ({"working": {"kind": "dance", "hours": 2}}, "working"), ({"working": {"kind": "ward", "hours": 9}}, "hours"),
    ({"takes": {}}, "supply"), ({"working": {"kind": "cleanse", "hours": 2}}, "cleanse")])
def test_a_working_no_world_may_write_is_refused(change: dict[str, Any], said: str) -> None:
    from tests.unit.rpg.test_powers import _ability, _tree

    row = {**_ability("Salt Circle", working=dict(WILD_WARD), takes={"supply": "item:salt", "count": 2}), "effect_ops": []}
    for gone in ("carried_by", "harm", "shape", "range"):
        row.pop(gone, None)
    assert not [error for error in contract.power_errors(_tree(row)) if "working" in error]
    errors = contract.power_errors(_tree({**row, **change}))
    assert any(said in error for error in errors), errors

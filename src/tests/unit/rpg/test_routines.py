"""The world's people through the day (rules/routines.py, RQ-2.7)."""
from __future__ import annotations

from app.apps.rpg.rules import routines

INN, SQUARE, ROAD = "location:inn", "location:square", "location:road"


def _simulation(*, hero_at: str = INN, scene: tuple[str, ...] = (), party: tuple[str, ...] = (),
                index: dict | None = None) -> dict:
    return {
        "world_model": {
            "locations": {INN: {"name": "The Inn"}, SQUARE: {"name": "The Square"}, ROAD: {"name": "The Road"}},
            "npcs": {"npc:ada": {"name": "Ada", "location_id": INN}, "npc:bo": {"name": "Bo", "location_id": SQUARE},
                     "npc:cy": {"name": "Cy", "location_id": ROAD}},
            "routines": [
                {"npc_id": "npc:ada", "schedule": [
                    {"from_hour": 22, "to_hour": 6, "location_id": INN, "activity": "asleep"},
                    {"from_hour": 6, "to_hour": 22, "location_id": SQUARE, "activity": "selling"}]},
                {"npc_id": "npc:bo", "schedule": [
                    {"from_hour": 0, "to_hour": 24, "location_id": "location:nowhere", "activity": "lost"}]},
            ],
        },
        "npc_index": index or {},
        "player_state": {"location_id": hero_at, "party_state": {"companions": [{"npc_id": npc} for npc in party]}},
        "present_npc_state": {"location_id": hero_at, "present_npc_ids": list(scene)},
    }


def test_a_hall_the_town_put_up_is_no_wild_place_though_nobody_lives_in_it() -> None:
    """The simulated hero looked for wolves in Valecourt's new market hall."""
    simulation = _simulation()
    simulation["world_model"]["locations"].update({"built:town:1": {"name": "Market hall"}, "location:wood": {}})
    assert not routines.is_wild(simulation, "built:town:1") and routines.is_wild(simulation, "location:wood")


def _at(hour: float, day: int = 0) -> int:
    return int(day * routines.MINUTES_PER_DAY + hour * 60)


def test_away_from_the_hero_a_person_is_where_their_day_puts_them() -> None:
    simulation = _simulation(hero_at=ROAD)
    assert routines.whereabouts(simulation, _at(7))["npc:ada"] == routines.Whereabouts(SQUARE, "selling")
    assert routines.whereabouts(simulation, _at(23))["npc:ada"] == routines.Whereabouts(INN, "asleep")
    assert routines.whereabouts(simulation, _at(3, day=2))["npc:ada"].location_id == INN  # past midnight wraps


def test_someone_at_home_is_said_when_and_where_they_are_out_again(monkeypatch) -> None:
    """The Vesper-9 playthrough: "Where can I find Sabine Roux?" at supper time was told only that they aren't here."""
    simulation = _simulation(hero_at=ROAD)
    simulation["world_model"]["npcs"]["npc:cy"]["light"] = True
    simulation["world_model"]["routines"].append({"npc_id": "npc:cy", "schedule": [
        {"from_hour": 22, "to_hour": 6, "location_id": "home", "activity": "asleep"},
        {"from_hour": 6, "to_hour": 15, "location_id": SQUARE, "activity": "selling"},
        {"from_hour": 15, "to_hour": 22, "location_id": "home", "activity": "at supper"}]})
    for hour, out in ((18, (SQUARE, 6)), (23, (SQUARE, 6)), (9, None)):
        monkeypatch.setattr(routines, "clock", lambda _simulation, at=int(hour * 60): at)
        assert routines.next_out(simulation, "npc:cy") == out
    assert routines.next_out(simulation, "npc:ada") is None and routines.next_out(simulation, "npc:none") is None


def test_someone_in_the_scene_stays_until_their_day_turns() -> None:
    simulation = _simulation(hero_at=INN, scene=("npc:ada",))
    assert routines.whereabouts(simulation, _at(5), since=_at(4))["npc:ada"] == routines.Whereabouts(INN, "asleep")
    assert routines.whereabouts(simulation, _at(7), since=_at(8))["npc:ada"].location_id == INN  # not the day's turn
    assert routines.whereabouts(simulation, _at(6.5), since=_at(5.5))["npc:ada"].location_id == SQUARE
    assert routines.whereabouts(simulation, _at(7, day=1), since=_at(7))["npc:ada"].location_id == SQUARE  # a day
    assert routines.present_at(simulation, INN, _at(6.5), since=_at(5.5)) == []


def test_without_a_routine_people_stay_where_they_are_and_companions_follow_the_hero() -> None:
    simulation = _simulation(hero_at=ROAD, party=("npc:ada",), index={"npc:cy": {"location_id": SQUARE}})
    found = routines.whereabouts(simulation, _at(12))
    assert found["npc:ada"].location_id == ROAD  # with the hero, whatever the day says
    assert found["npc:bo"].location_id == SQUARE  # a step to a place the world lacks is not followed
    assert found["npc:cy"].location_id == SQUARE  # where the index last saw them
    assert routines.present_at(simulation, SQUARE, _at(12)) == ["npc:bo", "npc:cy", "npc:ada"]  # the party comes


def test_the_hero_sees_who_comes_and_goes() -> None:
    world = _simulation()["world_model"]
    lines = routines.comings_and_goings(world, ["npc:ada", "npc:bo"], ["npc:bo", "npc:cy"], {
        "npc:ada": routines.Whereabouts(SQUARE, "selling"), "npc:cy": routines.Whereabouts(INN, "drinking")})
    assert lines == ["Ada leaves for The Square.", "Cy arrives, drinking."]
    for activity, told in (("at home", "Ada goes home."), ("", "Ada leaves.")):
        assert routines.comings_and_goings(world, ["npc:ada"], [], {"npc:ada": routines.Whereabouts("", activity)}) == [told]
    # The Hollowmere playtest: "your child arrives." stood beside the word of the birth.
    world["npcs"]["person:born:1"] = {"name": "your child", "unnamed": True}
    assert routines.comings_and_goings(world, [], ["person:born:1"], {}) == []
    world["npcs"]["person:born:1"] = {"name": "Tamsin"}
    assert routines.comings_and_goings(world, [], ["person:born:1"], {}) == ["Tamsin arrives."]
    assert routines.described(_simulation(hero_at=SQUARE), ["npc:ada", "npc:bo"], _at(9)) == ["Ada (selling)", "Bo"]


def test_a_congregation_is_a_number_after_the_people_worth_a_name() -> None:
    """A look at a chapel during its service listed 28 people, 25 of them "(observance)"."""
    simulation = _simulation(hero_at=SQUARE, party=("npc:cy",), scene=("npc:bo",))
    crowd = [f"npc:made{n}" for n in range(6)]
    world = simulation["world_model"]
    world["npcs"].update({npc: {"name": f"Made {n}", "light": True, "location_id": SQUARE} for n, npc in enumerate(crowd)})
    world["routines"] += [{"npc_id": npc, "schedule": [
        {"from_hour": 0, "to_hour": 24, "location_id": SQUARE, "activity": "observance"}]} for npc in crowd]
    here = lambda ids: routines.who_is_here(simulation, ids, _at(12))  # noqa: E731
    assert here(["npc:bo", *crowd, "npc:cy"]) == ["Here: Bo, 6 others (observance).", "With you: Cy."]
    assert here(crowd) == ["Here: 6 people (observance)."]
    assert here(crowd[:2]) == ["Here: Made 0 (observance), Made 1 (observance)."]
    world["npcs"][crowd[0]].pop("light")  # someone the hero has met keeps their name
    assert here(crowd) == ["Here: Made 0 (observance), 5 others (observance)."]


def test_a_full_street_is_a_few_names_and_a_number() -> None:
    """The playtest: a wait in Lantern Street told 75 people by name, each at a trade of their own."""
    simulation = _simulation(hero_at=SQUARE, scene=("npc:bo",))
    crowd = [f"npc:made{n}" for n in range(20)]
    world = simulation["world_model"]
    world["npcs"].update({npc: {"name": f"Made {n}", "light": True, "location_id": SQUARE} for n, npc in enumerate(crowd)})
    world["routines"] += [{"npc_id": npc, "schedule": [
        {"from_hour": 0, "to_hour": 24, "location_id": SQUARE, "activity": f"trade {n}"}]} for n, npc in enumerate(crowd)]
    [line] = routines.who_is_here(simulation, [*crowd, "npc:bo"], _at(12))
    assert "Bo" in line and line.count("Made") == routines.LIGHT_NAMED
    assert line.endswith(f"{20 - routines.LIGHT_NAMED} more at their own business.")


def test_a_market_that_fills_at_once_is_a_number_and_not_a_roll_call() -> None:
    """Six carts set up in one turn of Lantern Street, each told by name and trade."""
    world = _simulation()["world_model"]
    made = {f"npc:made{n}": {"name": f"Made {n}", "light": True} for n in range(4)}
    world = {**world, "npcs": {**world["npcs"], **made}, "providers": dict.fromkeys(made, {})}
    selling = {npc: routines.Whereabouts(SQUARE, "selling eel") for npc in made}
    assert routines.comings_and_goings(world, [], ["npc:made0"], selling) == ["Made 0 arrives, selling eel."]
    assert routines.comings_and_goings(world, [], [*made, "npc:cy"], {
        **selling, "npc:cy": routines.Whereabouts(SQUARE, "drinking")}) == ["Cy arrives, drinking.",
                                                                           "4 traders come and set up here."]
    assert routines.comings_and_goings(world, list(made), [], {}) == ["4 of the traders here pack up and leave."]


def test_people_written_while_the_hero_stood_there_were_there_already() -> None:
    """The playtest: a street's people landed mid-fight, and "24 traders come and set up here"."""
    from app.apps.rpg.session.turn.world_tick import world_tick

    def seen(opens: int) -> list[str]:
        simulation = _simulation(hero_at=SQUARE, scene=("npc:bo",))
        world = simulation["world_model"]
        made = [f"npc:made{n}" for n in range(4)]
        world["npcs"].update({npc: {"name": f"Made {n}", "light": True, "location_id": INN} for n, npc in enumerate(made)})
        world["providers"] = {npc: {} for npc in made}
        world["routines"] += [{"npc_id": npc, "schedule": [
            {"from_hour": 0, "to_hour": opens, "location_id": INN, "activity": "asleep"},
            {"from_hour": opens, "to_hour": 24, "location_id": SQUARE, "activity": "selling eel"}]} for npc in made]
        simulation["environment"] = {"absolute_minutes": _at(12)}
        return world_tick({"simulation_state": simulation, "runtime_state": {}}, minutes=5, turn_key="t")[2]

    assert not [line for line in seen(opens=6) if "traders" in line]

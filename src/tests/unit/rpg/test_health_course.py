"""Illnesses, wounds and lasting injuries as they run (disease-and-medicine.md, sections 3 and 4)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.health import course as C
from app.apps.rpg.rules.health import day, effects, injuries, words
from app.apps.rpg.rules import illness_kits as kits
from tests.unit.rpg.health_worlds import DACE, DAY, MIRA, after, campaign, ill, member

NOW = 10 * DAY + 600


def _sim(*rows, **more):
    return campaign(*rows, **more)["simulation_state"]


def test_a_course_is_rolled_once_from_who_what_and_when_and_within_its_kinds_spans() -> None:
    simulation = _sim()
    for minute in range(NOW, NOW + 40):
        row = C.catch(simulation, "player", "fever", caught=minute)
        assert row == C.catch(simulation, "player", "fever", caught=minute)
        assert row["shows"] - minute in {2 * DAY, 3 * DAY, 4 * DAY}
        assert 4 * DAY <= row["recovers"] - row["shows"] <= 8 * DAY and row["ends"] - row["recovers"] == C.RECOVERING_DAYS * DAY
        if "grave" in row:
            assert row["shows"] <= row["grave"] < row["recovers"] and (row["recovers"] - row["grave"]) % DAY == 0


def test_a_minors_illness_never_turns_grave_and_off_gives_none() -> None:
    simulation = _sim(sickness="harsh")
    assert any("grave" in C.catch(simulation, MIRA, "rot", caught=NOW + k) for k in range(60))
    assert not any("grave" in C.catch(simulation, MIRA, "rot", caught=NOW + k, minor=True) for k in range(60))
    assert C.catch(_sim(sickness="off"), "player", "fever", caught=NOW) is None


def test_the_daily_chances_of_a_grave_stage_come_to_its_share_and_never_past_the_most() -> None:
    for days in range(1, 6):
        daily = C.daily_death(20, days) / 10_000
        assert 1 - (1 - daily) ** days == pytest.approx(0.20, abs=0.001)
    assert C.daily_death(90, 1) == kits.MOST_CHANCE * 100


def test_one_that_spreads_at_a_time_no_kind_twice_and_none_one_is_immune_to() -> None:
    fever = ill("fever")
    assert not C.can_catch([fever], "fever", NOW) and not C.can_catch([fever], "cough", NOW)
    assert C.can_catch([fever], "infection", NOW) and C.can_catch([fever], "bite", NOW)
    immune = {"kind": C.IMMUNE, "illness": "fever", "until": NOW + 1}
    assert not C.can_catch([immune], "fever", NOW) and C.can_catch([immune], "fever", NOW + 1)


def test_care_brings_recovery_sooner_but_never_the_grave_stage_nor_the_day_under_way() -> None:
    course = ill()  # a sick day behind it, four to go
    sooner = C.shortened(course, 2, NOW)
    assert (sooner["recovers"], sooner["ends"]) == (course["recovers"] - 2 * DAY, course["ends"] - 2 * DAY)
    assert C.shortened(course, 99, NOW)["recovers"] == course["shows"] + 2 * DAY  # its second day has begun
    grave = ill(grave_in=DAY)
    assert C.shortened(grave, 99, NOW)["recovers"] == grave["grave"] + DAY
    assert C.shortened(grave, 1, NOW)["grave"] == grave["grave"]


def test_no_death_is_rolled_that_was_not_warned_of_half_a_day_before_and_nursing_halves_the_days() -> None:
    course = ill(grave_in=0)
    assert C.death_rolls(course) == []  # never told
    first, second = NOW + DAY, NOW + 2 * DAY
    assert C.death_rolls({**course, "told": NOW}) == [(first, 1, 1000), (second, 2, 1000)]
    assert C.death_rolls({**course, "told": first - C.WARNED_BEFORE + 1}) == [(second, 2, 1000)]
    nursed = {**course, "told": NOW, "nursed": {"at": NOW + 60, "well": True}}
    assert C.death_rolls(nursed) == [(first, 1, 500), (second, 2, 1000)]


def test_stages_take_their_share_of_strength_needs_and_healing() -> None:
    now = NOW
    sick, grave, over = _sim(ill()), _sim(ill(grave_in=0)), _sim({**ill(), "recovers": now})
    assert [effects.attribute(simulation, "strength") for simulation in (sick, grave, over)] == [-2, -4, -1]
    assert [effects.need_rate(effects.rows_of(simulation), "fatigue", now) for simulation in (sick, grave, over)] == [150, 200, 125]
    assert [effects.healing_share(effects.rows_of(simulation), now) for simulation in (sick, grave, over)] == [50, 0, 100]
    waiting = _sim({**ill(), "shows": now + DAY})
    assert effects.attribute(waiting, "strength") == 0 and words.told(waiting, effects.rows_of(waiting), now) == []


def test_a_world_words_and_tunes_a_kind_within_the_bounds() -> None:
    simulation = _sim()
    simulation["world_model"]["illnesses"] = {"fever": {"name": "the reek", "sick": [2, 3], "death": 95}}
    assert kits.label(simulation, "fever") == "the reek" and kits.kit(simulation, "fever").sick == (2, 3)
    assert kits.kit(simulation, "fever").death == kits.KITS["fever"].death  # what does not fit is left out
    assert kits.tuning_problems("fever", {"death": 95}) and kits.tuning_problems("plague", {})
    row = ill()
    assert words.told(simulation, [row], NOW) == ["feverish and weak"]
    assert words.told(simulation, [{**row, "known": True}], NOW) == ["ill with the reek"]


# -- the segment --------------------------------------------------------------------------------------------------------


def test_an_illness_shows_passes_and_leaves_a_year_without_it() -> None:
    row = {**ill(), "shows": NOW + 60}
    document = campaign(row)
    shown = day.segment(document["simulation_state"], before=NOW, after=NOW + 60)
    assert shown.changes == [] and shown.lines == ["You have fallen ill: you are feverish and weak."]
    ended = day.segment(document["simulation_state"], before=NOW, after=row["ends"])
    assert "You are well again." in ended.lines
    rows = after(document, ended.changes)["simulation_state"]["player_state"]["conditions"]
    assert [held["kind"] for held in rows] == [C.IMMUNE] and rows[0]["until"] > row["ends"] + 300 * DAY


def test_a_segment_split_anywhere_comes_to_the_same() -> None:
    wound = {"kind": "wounded", "rests_left": 2, **injuries.wound("player", source="fight", fight="f1", at=NOW)}
    leg = injuries.taken(injuries.BROKEN_LEG, at=NOW - 41 * DAY, source="fall")
    whole = campaign(ill(grave_in=600), wound, leg, members=(member(MIRA, ill("cough")),), sickness="harsh")
    end = NOW + 9 * DAY
    once = after(whole, day.segment(whole["simulation_state"], before=NOW, after=end).changes)
    parts, at = whole, NOW
    for step in (1, 599, 1, 700, DAY, 3 * DAY + 7, end):
        until = min(end, at + step)
        parts = after(parts, day.segment(parts["simulation_state"], before=at, after=until).changes)
        at = until
    for reader in ("player", MIRA):
        assert effects.rows_of(once["simulation_state"], reader) == effects.rows_of(parts["simulation_state"], reader)


def test_the_grave_stage_is_told_once_in_fixed_words_and_only_then_can_it_kill() -> None:
    document = campaign(members=(member(DACE, ill(grave_in=0)),), settings={"companion_deaths": "on"}, at="loc:moor")
    simulation = document["simulation_state"]
    assert day.can_die(simulation, DACE) and day.next_roll_at(simulation, NOW) is None
    changes, lines = day.tell(simulation)
    assert lines == ["Dace is gravely ill: they need rest and care. Without care this can kill."]
    told = after(document, changes)["simulation_state"]
    assert effects.rows_of(told, DACE)[0]["told"] == NOW and day.tell(told) == ([], [])
    assert day.next_roll_at(told, NOW) == NOW + DAY


def test_with_sickness_off_nothing_new_kills() -> None:
    row = {**ill(grave_in=0), "told": NOW, "death_k": 10_000}
    document = campaign(members=(member(DACE, row),), settings={"companion_deaths": "on"}, sickness="off")
    out = day.segment(document["simulation_state"], before=NOW, after=NOW + 2 * DAY)
    assert not [change for change in out.changes if change.type == "companion_died"]
    on = campaign(members=(member(DACE, row),), settings={"companion_deaths": "on"})
    out = day.segment(on["simulation_state"], before=NOW, after=NOW + 2 * DAY)
    assert [change.npc_id for change in out.changes if change.type == "companion_died"] == [DACE]
    assert out.notices == ["Dace has died of the illness."]


# -- wounds and injuries ------------------------------------------------------------------------------------------------


def test_an_undressed_wound_makes_one_roll_at_twelve_hours_and_a_dressed_one_none() -> None:
    turned = 0
    for k in range(200):
        wound = {"kind": "wounded", "rests_left": 2, **injuries.wound("player", source="fight", fight=f"f{k}", at=NOW)}
        document = campaign(wound, sickness="harsh")
        done = after(document, day.segment(document["simulation_state"], before=NOW, after=NOW + 720).changes)
        rows = effects.rows_of(done["simulation_state"])
        assert rows[0]["infection_checked"] is True
        turned += any(row.get("illness") == kits.INFECTION for row in rows)
        dressed = campaign({**wound, "dressed": True}, sickness="harsh")
        assert day.segment(dressed["simulation_state"], before=NOW, after=NOW + DAY).changes == []
    assert 40 <= turned <= 80  # 30 in the hundred


def test_a_limb_mends_by_when_and_how_it_was_set_and_crooked_only_at_harsh() -> None:
    arm = injuries.taken(injuries.BROKEN_ARM, at=NOW, source="crush")
    assert arm["mends"] == NOW + 35 * DAY
    assert injuries.after_setting(arm, now=NOW + DAY, well=True)["mends"] == NOW + 21 * DAY
    late = injuries.after_setting(arm, now=NOW + DAY + 1, well=True)
    assert (late["set_state"], late["mends"]) == (injuries.SET_LATE, NOW + 35 * DAY)
    bad = injuries.after_setting(arm, now=NOW, well=False)
    assert injuries.can_be_set(bad) and injuries.after_setting(bad, now=NOW, well=True)["set_state"] == injuries.SET_LATE
    for sickness, left in (("normal", []), ("harsh", [injuries.CROOKED])):
        rows, closed = injuries.mended(_sim(sickness=sickness), [arm], arm["mends"])
        assert [row["kind"] for row in rows] == left and closed[0][0] == injuries.BROKEN_ARM


def test_an_injury_takes_from_the_rolls_it_names_and_from_no_other() -> None:
    simulation = _sim(injuries.taken(injuries.BROKEN_LEG, at=NOW, source="fall"))
    rows = effects.rows_of(simulation)
    assert effects.roll_terms(rows, "climb", NOW) and effects.roll_terms(rows, "sneak", NOW)
    assert not effects.roll_terms(rows, "persuade", NOW)
    assert effects.walks_at(simulation) == injuries.WALKS_AT


def test_at_most_one_injury_from_one_event_and_never_one_already_held() -> None:
    simulation = _sim(sickness="harsh")
    held = [injuries.taken(kind, at=NOW, source="crush") for kind in injuries.CRUSHED[:2]]
    found = {row["kind"] for k in range(100)
             if (row := injuries.roll(simulation, "player", f"e{k}", held, injuries.CRUSHED, at=NOW, source="crush"))}
    assert found == {injuries.CONCUSSION}
    assert injuries.roll(_sim(sickness="off"), "player", "e", [], injuries.CRUSHED, at=NOW, source="crush") is None


@pytest.mark.parametrize(("death_k", "gone"), [(10_000, True), (0, False)])
def test_a_death_at_the_last_roll_is_all_that_is_said_of_it(death_k: int, gone: bool) -> None:
    """The last roll falls at the minute the worst passes: who dies then isn't said to be on the mend."""
    course = {**ill(grave_in=0), "recovers": NOW + DAY, "ends": NOW + 3 * DAY, "death_k": death_k, "told": NOW}
    simulation = _sim(members=(member(MIRA, course),), settings={"companion_deaths": "on"})
    found = day.segment(simulation, before=NOW + 1000, after=NOW + DAY + 10)
    assert any(change.type == "companion_died" for change in found.changes) is gone
    assert [line for line in found.notices if "died" in line] == (["Mira has died of the illness."] if gone else [])
    assert any("on the mend" in line for line in found.lines) is not gone


def test_a_grave_stage_not_told_of_yet_is_not_said_to_have_passed_before_it_is_told() -> None:
    course = {**ill(grave_in=60), "recovers": NOW + 200, "ends": NOW + 9000}
    document = campaign(course)
    found = day.segment(document["simulation_state"], before=NOW, after=NOW + 300)
    assert not any("on the mend" in line for line in found.lines)
    document = after(document, found.changes)
    document["simulation_state"]["environment"]["absolute_minutes"] = NOW + 300
    _, lines = day.tell(document["simulation_state"])
    assert lines == ["You have been gravely ill; the worst of it is over, and you are mending."]


# -- what a fight leaves (section 4) -----------------------------------------------------------------------------------
def _left(ended: str, *, down: tuple[str, ...] = (), crushed: tuple[str, ...] = (), law: str = "", dead: tuple[str, ...] = (),
          sickness: str = "normal", fights: int = 400) -> dict[str, int]:
    """How many of so many such fights left the hero, and Mira, hurt."""
    from app.apps.rpg.foundation.state.changes import CompanionDied
    from app.apps.rpg.rules.combat.aftermath import lasting

    simulation, hurt = _sim(members=(member(MIRA),), sickness=sickness), {"player": 0, MIRA: 0}
    gone = [CompanionDied(npc_id=npc, name="Mira") for npc in dead]
    for number in range(fights):
        combat = {"encounter_id": f"fight:{number}", "law": law, "participants": {
            "player": {"side": "party", "crushed": "player" in crushed},
            MIRA: {"side": "party", "npc_id": MIRA, "name": "Mira", "crushed": MIRA in crushed}}}
        held: dict[str, list[dict]] = {}
        lines = lasting(simulation, combat, held, ended, set(down), gone)
        assert all(len(rows) <= 1 for rows in held.values())  # one roll, whatever the order of the blows
        assert len(lines) == sum(map(len, held.values()))
        for actor, rows in held.items():
            hurt[actor] += len(rows)
    return hurt


def test_who_is_beaten_or_crushed_in_a_fight_is_rolled_for_once() -> None:
    assert _left("victory") == {"player": 0, MIRA: 0}
    lost = _left("defeat")
    assert lost["player"] > 0 and lost[MIRA] == 0  # the hero lost it; she kept her feet
    assert _left("defeat", down=(MIRA,))[MIRA] > 0
    won = _left("victory", down=("player", MIRA))  # down in a fight that was won: beaten all the same
    assert won["player"] == lost["player"] and won[MIRA] > 0
    assert _left("victory", down=("player", MIRA), crushed=("player", MIRA)) == won  # a blow and a fall are one roll
    crushed = _left("victory", crushed=("player",))
    assert crushed["player"] > 0 and crushed[MIRA] == 0


def test_an_arrest_a_death_and_the_setting() -> None:
    assert _left("defeat", down=("player",), law="law:brack") == {"player": 0, MIRA: 0}
    assert _left("defeat", down=(MIRA,), law="law:brack")[MIRA] > 0
    assert _left("victory", down=(MIRA,), dead=(MIRA,)) == {"player": 0, MIRA: 0}
    assert _left("defeat", down=("player", MIRA), sickness="off") == {"player": 0, MIRA: 0}
    mild, normal, harsh = (_left("defeat", sickness=value)["player"] for value in ("mild", "normal", "harsh"))
    assert mild < normal < harsh

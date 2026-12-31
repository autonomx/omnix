"""What the weather does (docs/rpg/design/weather-and-seasons.md, 2.3 to 2.6): one algorithm for every reader, the
readers' figures at every setting, protection, cover and sight, and the scenarios of section 5."""
from __future__ import annotations

from dataclasses import replace

import pytest

from app.apps.rpg.rules import rest, rolls, survival, weather
from app.apps.rpg.rules.crime import notice, steal
from app.apps.rpg.rules.environment import timeline

SETTINGS = ("off", "mild", "normal", "harsh")
PLACE, REGION = "place:moor", "region:moor"


def _settings(scale: str, **more: str) -> dict:
    return {"campaign_rules": {"settings": {"weather": scale, **more}}}


def _reading(**fields) -> weather.Weather:
    base = dict(place=PLACE, region=REGION, minute=600, climate="temperate_hills", season="early_spring",
                daylight="day", sky="clear", strength="light", warmth="mild", temperature_c=12, ground="dry",
                visibility="clear", cover="none", sight="none", forage="fair", sheltered=False, front_index=0,
                front_ends=10_000)
    return weather.Weather(**{**base, **fields})


def _campaign(scale: str = "normal", *, condition: str = "rain", intensity: str = "heavy", minute: int = 600,
              items: tuple = (), equipment: dict | None = None, land: dict | None = None, exposure: str = "outdoor",
              fatigue: int = 50) -> dict:
    """A hero alone on a moor under one long front (stored as the region's anchor)."""
    front = timeline.point(index=0, condition=condition, intensity=intensity, start=0, end=10**7, memory={})
    return {
        "campaign_rules": {"settings": {"weather": scale}},
        "environment": {"absolute_minutes": minute, "environment_seed": 7, "weather_since": 0,
                        "calendar": {"year": 1, "day_of_year": 1, "days_per_year": 360},
                        "skies": {REGION: {"climate_profile_id": "temperate_hills", "anchor": front,
                                           "checkpoint": dict(front)}}},
        "world_model": {"locations": {PLACE: {"name": "The moor", "region_id": REGION,
                                              "environment": {"exposure": exposure},
                                              "land": land or {"kind": "wild", "setting": "hills"}}}},
        "player_state": {"location_id": PLACE, "level": 1,
                         "inventory_state": {"items": list(items), "equipment": dict(equipment or {})},
                         "resources": {"hp": {"current": 20, "max": 20}}},
        "survival": {"hunger": 0, "thirst": 0, "fatigue": fatigue},
    }


# -- one algorithm (2.4): every pair of axes that can meet, at every setting ----------------------------------------
@pytest.mark.parametrize(("reader", "conditions", "expected"), [
    ("fatigue", [("wet", "storm", 125), ("cold", "freezing", 125)], (100, 125, 150, 175)),  # ×1.5625 capped at ×1.5
    ("fatigue", [("wet", "rain", 125)], (100, 112, 125, 137)),  # toward zero
    ("thirst", [("heat", "hot", 150)], (100, 125, 150, 175)),
    ("road", [("ground", "mud", 125), ("going", "storm", 125)], (100, 128, 156, 184)),
    ("road", [("ground", "deep_snow", 200), ("going", "blizzard", 125)], (100, 175, 250, 300)),  # ×3 at most
    ("road", [("ground", "snow", 150)], (100, 125, 150, 175)),
    ("camp", [("wet", "rain", -10), ("cold", "freezing", -10)], (0, -10, -20, -20)),  # always eases 20
    ("camp", [("wet", "rain", -10)], (0, -5, -10, -15)),
    ("forage", [("forage", "scarce", 4)], (0, 2, 4, 6)),
    ("forage", [("forage", "rich", -2)], (0, -1, -2, -3)),
    ("wayside", [("traveller", "storm", 50)], (100, 75, 50, 25)),
    ("wayside", [("hostile", "storm", 75)], (100, 88, 75, 63)),
])
def test_the_strongest_of_each_axis_combines_caps_scales_and_limits(reader, conditions, expected):
    assert tuple(weather.effect(_settings(scale), reader, conditions).amount for scale in SETTINGS) == expected


def test_one_axis_counts_its_strongest_condition_once():
    snow_and_blizzard = [("wet", "snow", 125), ("wet", "blizzard", 125), ("wet", "rain", 110)]
    effect = weather.effect(_settings("normal"), "fatigue", snow_and_blizzard)
    assert effect.amount == 125
    assert [axis for axis, _condition, _amount in effect.counted] == ["wet"]


def test_off_counts_nothing_and_says_nothing():
    effect = weather.effect(_settings("off"), "road", [("ground", "deep_snow", 200)])
    assert effect.none and effect.counted == () and effect.of(140) == 140


# -- the readers' conditions (2.3) ----------------------------------------------------------------------------------
def test_wet_and_cold_are_separate_axes_and_shelter_has_neither():
    normal = _settings("normal")
    dry_freezing = _reading(warmth="freezing")
    mild_soaking = _reading(sky="rain", strength="heavy")
    assert [effect.amount for effect in weather.needs(normal, dry_freezing)] == [100, 125]
    assert [effect.amount for effect in weather.needs(normal, mild_soaking)] == [100, 125]
    assert [effect.amount for effect in weather.needs(normal, replace(mild_soaking, warmth="hot"))] == [150, 125]
    assert [effect.amount for effect in weather.needs(normal, replace(mild_soaking, sheltered=True))] == [100, 100]
    light_rain = _reading(sky="rain", strength="light")
    assert [effect.amount for effect in weather.needs(normal, light_rain)] == [100, 100]


def test_protection_lightens_its_own_axis_only():
    normal = _settings("normal")
    storm_freezing = _reading(sky="storm", warmth="freezing")
    assert weather.needs(normal, storm_freezing, frozenset({"wet"}))[1].amount == 125  # still cold
    assert weather.needs(normal, storm_freezing, frozenset({"wet", "cold"}))[1].amount == 100
    assert weather.camp(normal, storm_freezing, frozenset({"shelter"})).amount == -10
    assert weather.road(normal, _reading(ground="deep_snow"), frozenset({"footing"})).amount == 150  # a band lighter
    assert weather.road(normal, _reading(ground="mud"), frozenset({"footing"})).none


def test_a_road_reads_its_ground_and_going_and_names_the_cause():
    from app.apps.rpg.session.turn.travel import _going_lines

    going = weather.road(_settings("normal"), _reading(ground="mud"))
    assert going.of(140) == 175
    assert _going_lines(going, 140, going.of(140)) == ["The mud slows you: the way takes 175 minutes, not 140 minutes."]
    both = weather.road(_settings("normal"), _reading(sky="blizzard", ground="deep_snow"))
    assert _going_lines(both, 30, 75) == ["The blizzard and the deep snow slow you: the way takes 75 minutes, not 30 minutes."]
    assert weather.road(_settings("normal"), _reading(sky="fog", daylight="night")).none  # a road by lantern


def test_who_is_out_in_a_storm():
    storm = _reading(sky="storm", strength="heavy")
    assert weather.wayside(_settings("normal"), storm, "traveller").amount == 50
    assert weather.wayside(_settings("normal"), storm, "situation").none
    assert weather.wayside(_settings("normal"), _reading(sky="fog"), "traveller").none


# -- cover and sight (2.5) ------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("fields", "expected"), [
    ({}, (0, 0, 0, 0)),  # a clear summer afternoon
    ({"visibility": "poor", "sky": "fog", "strength": "heavy"}, (0, 1, 2, 2)),  # heavy fog by day
    ({"daylight": "night"}, (2, 2, 2, 2)),  # a clear winter evening: darkness is never scaled
    ({"daylight": "night", "visibility": "reduced", "sky": "rain"}, (2, 3, 3, 3)),
    ({"daylight": "night", "visibility": "poor", "sheltered": True}, (2, 2, 2, 2)),  # indoors only darkness
])
def test_cover_is_darkness_and_outdoors_visibility_by_the_setting(fields, expected):
    reading = _reading(**fields)
    assert tuple(weather.level(_settings(scale), reading) for scale in SETTINGS) == expected


def test_fog_hides_the_hero_from_watchers_and_the_ring_from_the_hero(monkeypatch):
    fog = _reading(sky="fog", strength="heavy", visibility="poor")
    monkeypatch.setattr(weather, "here", lambda *args, **kwargs: fog)
    simulation = _settings("normal")
    assert rolls.cover_terms(simulation, "sneak") == [rolls.term("Deep cover", 2)]
    assert rolls.cover_terms(simulation, "search") == [rolls.term("Dark", -2)]
    assert rolls.cover_terms(simulation, "persuade") == []
    assert [notice.watched(30, step) for step in range(4)] == [30, 20, 15, 5]


def test_night_alone_is_crimes_night_and_off_keeps_it(monkeypatch):
    night = _reading(daylight="night")
    monkeypatch.setattr(weather, "here", lambda *args, **kwargs: night)
    off = {**_settings("off"), "environment": {"absolute_minutes": 23 * 60}}
    assert notice.cover(off) == 2
    assert notice.watched(30, notice.cover(off)) == 15  # halved, as before
    assert steal.NIGHT * notice.cover(off) // 2 == -2  # the thief's -2, as before


# -- protection kinds (2.3, Q-272) ----------------------------------------------------------------------------------
def test_a_worn_cloak_keeps_the_wet_out_and_a_carried_tent_shelters_a_camp():
    cloak = {"item_id": "cloak-1", "name": "Fur-lined cloak", "gear": {"kind": "cloak"}}
    tent = {"item_id": "item:tent", "name": "Tent"}
    boots = {"item_id": "boots-1", "name": "Hobnailed boots"}
    worn = _campaign(items=(cloak, tent, boots), equipment={"cloak": "cloak-1"})
    assert weather.protection(worn) == frozenset({"wet", "cold", "shelter", "footing"})
    carried = _campaign(items=(cloak,))
    assert weather.protection(carried) == frozenset()  # a cloak in the pack keeps nothing off


# -- the scenarios (section 5) --------------------------------------------------------------------------------------
def test_a_wet_camp_eases_less_without_a_tent_and_an_inn_room_never(monkeypatch):
    def eased(simulation, how="camp"):
        changes = rest.rest(simulation, how).changes
        return next(change.fatigue for change in changes if change.type == "needs_changed")

    assert eased(_campaign("normal")) == -30
    assert eased(_campaign("normal", items=({"item_id": "item:tent", "name": "Tent"},))) == -40
    assert eased(_campaign("off")) == -40
    assert eased(_campaign("normal", exposure="indoor")) == -40  # sheltered
    lines = rest.rest(_campaign("normal"), "camp").lines
    assert lines[-1] == "You sleep badly: the wet gets into a camp with no tent pitched."
    storm = _reading(sky="storm", strength="heavy", warmth="freezing")
    monkeypatch.setattr(weather, "here", lambda *args, **kwargs: storm)
    assert eased(_campaign("normal")) == -20
    assert eased(_campaign("harsh")) == -20  # never less than 20


def test_rain_is_caught_in_a_waterskin_and_off_offers_nothing():
    skin = {"item_id": survival.WATERSKIN, "name": "Waterskin"}
    caught = survival.provision(_campaign("normal", condition="rain", intensity="moderate", items=(skin,)), "fill",
                                turn_key="t", now=600)
    assert caught.minutes == survival.CATCH_MINUTES and not caught.refused
    assert caught.changes[0].draughts == survival.WATERSKIN_DRAUGHTS
    bare = survival.provision(_campaign("normal", condition="rain", intensity="moderate"), "fill", turn_key="t",
                              now=600)
    assert bare.refused and bare.lines == ["You have nothing to catch it in."]
    off = survival.provision(_campaign("off", condition="rain", intensity="moderate", items=(skin,)), "fill",
                             turn_key="t", now=600)
    assert off.refused and "no water here" in off.lines[0]
    drizzle = survival.provision(_campaign("normal", condition="rain", intensity="light", items=(skin,)), "fill",
                                 turn_key="t", now=600)
    assert drizzle.refused


def test_snow_is_melted_and_boiled_by_a_fire():
    skin = {"item_id": survival.WATERSKIN, "name": "Waterskin"}
    melted = survival.provision(_campaign("normal", condition="snow", intensity="moderate", items=(skin,)), "fill",
                                turn_key="t", now=600)
    assert melted.minutes == survival.MELT_MINUTES
    assert melted.changes[0].quality == "clean"


def test_the_rain_stopping_fills_the_skin_by_its_share():
    skin = {"item_id": survival.WATERSKIN, "name": "Waterskin"}
    simulation = _campaign("normal", items=(skin,))
    rain = timeline.point(index=0, condition="rain", intensity="heavy", start=0, end=620, memory={})
    simulation["environment"]["skies"][REGION]["anchor"] = rain
    simulation["environment"]["skies"][REGION]["checkpoint"] = dict(rain)
    caught = survival.provision(simulation, "fill", turn_key="t", now=600)
    if caught.refused:  # the front after the rain is itself rain: the share can't be pinned on this seed
        pytest.skip("the next front rains too")
    assert caught.lines[0].startswith("The rain eases after 20 minutes")


def test_heavy_rain_wears_a_traveller_faster_and_off_changes_nothing():
    def rise(scale):
        lived = survival.elapse(_campaign(scale, fatigue=0), now=600, minutes=600, activity="road", turn_key="t")
        return next(change.fatigue for change in lived.changes if change.type == "needs_changed")

    off, normal = rise("off"), rise("normal")
    assert abs(normal - off * 125 // 100) <= 1  # ×1.25, a fraction on a seeded chance


def test_harsh_exposure_wears_strength_and_comes_back_out_of_the_cold(monkeypatch):
    freezing = _reading(warmth="freezing")
    monkeypatch.setattr(weather, "here", lambda *args, **kwargs: freezing)
    harsh = _campaign("harsh", fatigue=0)
    lived = survival.elapse(harsh, now=600, minutes=8 * 60, activity="awake", turn_key="t")
    worn = next(change.worn for change in lived.changes if change.type == "attributes_worn")
    assert worn == {survival.COLD: {"strength": 2, "constitution": 2}}
    assert not lived.died
    normal = survival.elapse(_campaign("normal", fatigue=0), now=600, minutes=8 * 60, activity="awake",
                             turn_key="t")
    assert not [change for change in normal.changes if change.type == "attributes_worn"]
    furs = {"item_id": "furs-1", "name": "Furs", "gear": {"kind": "cloak"}}
    protected = _campaign("harsh", fatigue=0, items=(furs,), equipment={"cloak": "furs-1"})
    lived = survival.elapse(protected, now=600, minutes=8 * 60, activity="awake", turn_key="t")
    assert not [change for change in lived.changes if change.type == "attributes_worn"]
    _cold, _warmed, back = survival.exposure_over(0, 0, {"strength": 2, "constitution": 2}, survival.WARMED_BACK, False)
    assert back == {"strength": 1, "constitution": 1}


def test_the_forage_target_follows_the_season_and_off_removes_it(monkeypatch):
    scarce = _reading(forage="scarce")
    monkeypatch.setattr(weather, "here", lambda *args, **kwargs: scarce)

    def target(scale):
        done = survival.provision(_campaign(scale), "forage_food", turn_key="t", now=600)
        return int(done.lines[0].split(" against ")[1].split(")")[0])

    assert target("normal") == target("off") + 4
    assert target("harsh") == target("off") + 6


def test_how_it_is_out_of_doors_is_told_without_a_roll() -> None:
    from app.apps.rpg.rules.forecast import sky_now

    rain = _campaign()
    celsius = weather.here(rain).temperature_c
    assert sky_now(rain) == [f"It is raining and {weather.here(rain).warmth}, {celsius}\u00b0C, in early spring.",
                             "You wear nothing that keeps out the wet, so you tire faster in it."]
    assert sky_now(_campaign("off"))[1] == "You wear nothing that keeps out the wet."  # it costs nothing there
    assert sky_now(_campaign(exposure="indoor"))[0].startswith("You are under a roof, out of the weather. Outside it is raining")

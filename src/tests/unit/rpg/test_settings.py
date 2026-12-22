"""The campaign's settings (docs/rpg/design/settings.md): kept in the campaign, changed by a turn, read by the rules
they tune, started from the New Game wizard's choices, and given to older campaigns by the version 21 upgrade."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import settings
from app.apps.rpg.session.campaign_state import CURRENT_SCHEMA_VERSION, upcast_campaign_document


def _set(document: dict, **chosen: str) -> dict:
    rules = document["simulation_state"].setdefault("campaign_rules", {})
    rules["settings"] = {**rules.get("settings", {}), **chosen}
    return document


def test_a_setting_not_kept_or_kept_wrong_reads_as_its_default() -> None:
    assert settings.settings({}) == settings.DEFAULTS
    assert settings.settings({"campaign_rules": {"settings": {"thirst": "slow", "hunger": "ravenous"}}}) == {
        **settings.DEFAULTS, "thirst": "slow"}
    assert settings.DEFAULTS["world_activity"] == "standard" and settings.DEFAULTS["hunger"] == "normal"


def test_the_wizards_choices_are_the_settings_a_campaign_starts_with() -> None:
    assert settings.preset() == settings.DEFAULTS
    story = settings.preset(difficulty="story", economy="relaxed", lethality="safe", world_activity="quiet")
    assert story == {**settings.DEFAULTS, "hunger": "slow", "thirst": "slow", "fatigue": "slow",
                     "road_encounters": "fewer", "camp_encounters": "fewer", "others_fights": "fewer",
                     "checks": "easy", "prices": "low",
                     "damage_taken": "gentle", "world_activity": "quiet"}
    harsh = settings.preset(difficulty="harsh", economy="strict", lethality="deadly", world_activity="living_world")
    assert (harsh["thirst"], harsh["checks"], harsh["prices"], harsh["damage_taken"], harsh["world_activity"]) == (
        "fast", "hard", "high", "deadly", "busy")


def test_a_change_is_the_settings_named_and_the_games_own_line() -> None:
    document = {"manifest": {}, "state": {}, "simulation_state": {}}
    changed = settings.change(document["simulation_state"], {"time_pace": "fast", "thirst": "slow"})
    assert not changed.refused
    assert changed.lines == ["Settings changed: Thirst Slow, Time pace Fast."]
    after, _ = reduce(document, changed.changes)
    assert after["simulation_state"]["campaign_rules"]["settings"] == {"thirst": "slow", "time_pace": "fast"}
    again = settings.change(after["simulation_state"], {"hunger": "off"})
    after, _ = reduce(after, again.changes)
    assert settings.settings(after["simulation_state"])["thirst"] == "slow"  # the others stand
    assert settings.settings(after["simulation_state"])["hunger"] == "off"


def test_what_the_game_does_not_have_or_already_is_so_is_refused() -> None:
    assert settings.change({}, {"gravity": "low"}).lines == ["There is no such setting: gravity low."]
    assert settings.change({}, {"thirst": "extreme"}).refused
    assert settings.change({}, {"thirst": "normal"}).lines == ["The settings are already so."]


def test_a_hardcore_campaigns_settings_only_get_harder() -> None:
    hardcore = {"campaign_rules": {"hardcore": True, "settings": {}}}
    easier = settings.change(hardcore, {"thirst": "off", "experience": "fast", "checks": "hard"})
    assert easier.refused and easier.lines == ["A hardcore campaign's settings only get harder (thirst, experience)."]
    harder = settings.change(hardcore, {"thirst": "fast", "experience": "slow", "checks": "hard"})
    assert not harder.refused
    assert not settings.change(hardcore, {"time_pace": "slow", "world_activity": "quiet"}).refused  # neither


def test_a_need_rises_at_its_setting_the_same_way_in_a_replay() -> None:
    from app.apps.rpg.rules.survival import elapse

    def risen(**chosen: str) -> list[tuple[int, int, int]]:
        document = _set({"manifest": {}, "state": {}, "simulation_state": {"survival": {}}}, **chosen)
        rows = []
        for key in range(40):  # an hour awake each: 2.1 hunger, 4.25 thirst, 2.5 fatigue at Normal (needs.md)
            lived = elapse(document["simulation_state"], now=0, minutes=60, activity="awake", turn_key=f"turn:{key}")
            change = next((change for change in lived.changes if change.type == "needs_changed"), None)
            rows.append((change.hunger, change.thirst, change.fatigue) if change else (0, 0, 0))
        return rows

    normal = risen()
    assert {row[0] for row in normal} == {2, 3} and {row[1] for row in normal} == {4, 5}
    off = risen(thirst="off", hunger="fast")
    assert {row[1] for row in off} == {0} and {row[0] for row in off} == {3, 4}  # 3.15 an hour: three or four
    slow = risen(hunger="slow", thirst="slow")
    assert {row[1] for row in slow} == {2, 3} and 30 < sum(row[0] for row in slow) < 55  # about 1.05 an hour
    assert slow == risen(hunger="slow", thirst="slow")


def test_the_time_pace_scales_an_ordinary_action_and_not_a_time_it_names() -> None:
    from app.apps.rpg.session.turn.resolution import Resolution
    from app.apps.rpg.session.turn.run import _paced

    fast = _set({"manifest": {}, "state": {}, "simulation_state": {}}, time_pace="fast")
    look = Resolution([c.TurnCounted(turn_count=1), c.TimeAdvanced(ticks=1, minutes=10)], [], minutes=10, paced=True)
    paced = _paced(fast, look)
    assert paced.minutes == 20 and paced.changes[1] == c.TimeAdvanced(ticks=2, minutes=20)
    sleep = Resolution([c.TimeAdvanced(ticks=48, minutes=480)], [], minutes=480)
    assert _paced(fast, sleep) is sleep
    slow = _set({"manifest": {}, "state": {}, "simulation_state": {}}, time_pace="slow")
    assert _paced(slow, look).changes[1] == c.TimeAdvanced(ticks=1, minutes=5)
    assert settings.paced_minutes(slow["simulation_state"], 1) == 1  # an action that takes time still takes some


def test_prices_follow_the_setting_and_tell_no_reason() -> None:
    from app.apps.rpg.rules.economy.trade import price_of
    from tests.unit.rpg.test_trade_rule import OFFERS, PROVIDERS, _campaign

    simulation = _campaign(purse=1000)["simulation_state"]
    brindle, potion = PROVIDERS["npc:brindle"], OFFERS["npc:brindle"][0]
    assert price_of(simulation, brindle, potion) == (30, [])
    simulation["campaign_rules"] = {"settings": {"prices": "high"}}
    assert price_of(simulation, brindle, potion) == (38, [])
    simulation["campaign_rules"] = {"settings": {"prices": "low"}}
    assert price_of(simulation, brindle, potion) == (26, [])


def test_experience_is_paid_at_the_setting() -> None:
    from app.apps.rpg.rules.player.progression import gain

    simulation = {"player_state": {"level": 1, "xp": 0}}
    assert gain(simulation, 15)[1][0] == "You gain 15 experience."
    simulation["campaign_rules"] = {"settings": {"experience": "very_fast"}}
    assert gain(simulation, 15)[1][0] == "You gain 30 experience."
    simulation["campaign_rules"] = {"settings": {"experience": "slow"}}
    assert gain(simulation, 15)[1][0] == "You gain 8 experience."


def test_a_check_is_harder_at_hard_and_pays_by_its_own_difficulty() -> None:
    from app.apps.rpg.rules.checks import check
    from tests.unit.rpg.test_trade_rule import _campaign

    simulation = _campaign()["simulation_state"]
    normal = check(simulation, "climb", turn_key="7")
    simulation["campaign_rules"] = {"settings": {"checks": "hard"}}
    hard = check(simulation, "climb", turn_key="7")
    assert hard.record["difficulty"] == normal.record["difficulty"] + 2
    assert hard.record["natural"] == normal.record["natural"]  # the same roll, against more


def test_road_encounters_off_never_bar_the_way_and_more_bar_it_more_often() -> None:
    from app.apps.rpg.rules.pressures import road_encounter
    from tests.unit.rpg.test_pressures import _document as _pressured

    def met(**chosen: str) -> int:
        simulation = _set(_pressured(severity=70), **chosen)["simulation_state"]
        simulation["player_state"]["location_id"] = "loc:far"
        simulation["world_model"]["locations"]["loc:far"]["region_id"] = "region:march"
        return sum(1 for key in range(60) if road_encounter(simulation, turn_key=str(key)))

    assert met(road_encounters="off") == 0
    assert 0 < met(road_encounters="fewer") < met() < met(road_encounters="more")


def test_damage_taken_scales_the_blows_that_land_on_the_heros_side() -> None:
    from app.apps.rpg.rules.combat.fight import fight
    from tests.unit.rpg.test_encounters import _facing

    biter = {"level": 1, "defense": 1, "damage_min": 6, "damage_max": 6, "accuracy_bonus": 30, "xp_value": 40,
             "definition_id": "creature:biter", "name": "Biter", "hp": 400}

    def taken(**chosen: str) -> list[int]:
        document = _set(_facing(biter, "biter"), **chosen)
        turn = fight(document["simulation_state"], action="defend", turn_key="1")
        return [blow["damage_applied"] for blow in turn.report["combat_state"]["combat_log"]
                if blow.get("target_id") == "player" and blow.get("hit")]

    normal = taken()
    assert normal and all(damage > 1 for damage in normal)
    gentle, deadly = taken(damage_taken="gentle"), taken(damage_taken="deadly")
    assert sum(gentle) < sum(normal) < sum(deadly)


def test_the_world_activity_sets_the_game_masters_events_a_day() -> None:
    from app.apps.rpg.rules.direction import allows

    simulation = {"direction": {"events": {}}}
    assert settings.events_per_day(simulation) == 3
    simulation["campaign_rules"] = {"settings": {"world_activity": "quiet"}}
    simulation["direction"]["events"] = {"0": 1, "1": 1}
    assert allows(simulation, "fact").startswith("the day's limit of 1")


def test_the_version_21_upgrade_gives_a_campaign_the_settings_its_wizard_choices_named() -> None:
    def older(setup: dict | None) -> dict:
        state = {"mechanics": {"setup_effects": setup}} if setup is not None else {}
        return {"manifest": {"id": "session:x", "schema_version": 20}, "state": state,
                "simulation_state": {"campaign_rules": {"hardcore": False}}, "runtime_state": {}}

    story = upcast_campaign_document(older({
        "difficulty": {"label": "Story"}, "economy": {"pressure": "strict"},
        "combat_lethality": {"lethality": "deadly"}, "world_activity": {"mode": "living_world"}}))
    assert story["manifest"]["schema_version"] == CURRENT_SCHEMA_VERSION == 69
    assert story["simulation_state"]["campaign_rules"] == {"hardcore": False, "settings": settings.preset(
        difficulty="story", economy="strict", lethality="deadly", world_activity="living_world")}
    assert upcast_campaign_document(older(None))["simulation_state"]["campaign_rules"]["settings"] == settings.DEFAULTS
    kept = older(None)
    kept["simulation_state"]["campaign_rules"]["settings"] = {"thirst": "off"}
    assert upcast_campaign_document(kept)["simulation_state"]["campaign_rules"]["settings"] == {"thirst": "off"}


def test_the_panel_lists_every_setting_once_by_group() -> None:
    shown = settings.catalog({"campaign_rules": {"hardcore": True, "settings": {"thirst": "slow"}}})
    keys = [row["key"] for group in shown["groups"] for row in group["settings"]]
    assert sorted(keys) == sorted(settings.DEFAULTS) and len(keys) == len(set(keys))
    assert shown["hardcore"] is True
    thirst = next(row for group in shown["groups"] for row in group["settings"] if row["key"] == "thirst")
    assert thirst["value"] == "slow" and [option["value"] for option in thirst["options"]] == [
        "off", "slow", "normal", "fast"]


def test_every_setting_says_what_it_is_in_a_group_the_panel_shows() -> None:
    groups = {group for group, _ in settings.GROUPS}
    assert all(setting.label and setting.description and setting.group in groups for setting in settings.SETTINGS)
    assert {setting.key for setting in settings.SETTINGS if setting.group == "road"} == {
        "road_encounters", "camp_encounters", "others_fights", "traveller_encounters", "situation_encounters",
        "special_encounters"}
    assert [setting.key for setting in settings.SETTINGS if setting.group == "danger"] == ["damage_taken"]
    assert all(setting.hint for setting in settings.SETTINGS if setting.advanced)
    assert all(settings.BY_KEY[setting.while_on].option("off") for setting in settings.SETTINGS if setting.while_on)


def _presets(simulation: dict) -> dict[str, dict]:
    return {preset["key"]: preset for group in settings.catalog(simulation)["groups"] for preset in group["presets"]}


def _holding(hardcore: bool = False, **kept: str) -> dict:
    return {"campaign_rules": {"hardcore": hardcore, "settings": kept}}


def test_a_presets_choices_are_its_own_rows_values() -> None:
    for preset in settings.PRESETS:
        for choice in preset.choices:
            assert tuple(choice.rows) == preset.rows and choice.value != settings.CUSTOM
            assert all(settings.BY_KEY[key].group == preset.group and settings.BY_KEY[key].option(value)
                       for key, value in choice.rows.items())
    rows = [key for preset in settings.PRESETS for key in preset.rows]
    assert len(rows) == len(set(rows)) and not any(settings.BY_KEY[key].advanced for key in rows)


def test_a_preset_is_shown_only_when_every_one_of_its_rows_matches() -> None:
    shown = _presets(_holding())
    assert {key: preset["value"] for key, preset in shown.items()} == {
        "needs": "normal", "road_danger": "normal", "road_meetings": "normal"}
    assert _presets(_holding(thirst="fast"))["needs"]["value"] == "custom"
    off = {"hunger": "off", "thirst": "off", "fatigue": "off", "going_without": "off", "food_days": "never",
           "water_days": "never"}
    assert _presets(_holding(**off))["needs"]["value"] == "off"
    story, harsh = (settings.preset(difficulty=name, new_game=True) for name in ("story", "harsh"))
    assert [_presets(_holding(**story))[key]["value"] for key in ("needs", "road_danger", "road_meetings")] == [
        "gentle", "fewer", "normal"]
    assert [_presets(_holding(**harsh))[key]["value"] for key in ("needs", "road_danger", "road_meetings")] == [
        "harsh", "more", "normal"]


def test_a_preset_is_one_change_of_the_rows_that_differ() -> None:
    needs = _presets(_holding(thirst="fast"))["needs"]
    harsh = next(option for option in needs["options"] if option["value"] == "harsh")
    changed = settings.change(_holding(thirst="fast"), harsh["settings"])
    [change] = [change for change in changed.changes if isinstance(change, c.SettingsChanged)]
    assert change.settings == {"hunger": "fast", "fatigue": "fast", "going_without": "harsh"}
    after, _ = reduce({"simulation_state": _holding(thirst="fast")}, changed.changes)
    assert _presets(after["simulation_state"])["needs"]["value"] == "harsh"


def test_a_hardcore_campaign_refuses_an_easier_preset_whole_and_the_panel_says_why() -> None:
    hardcore = _holding(hardcore=True)
    for preset in _presets(hardcore).values():
        for option in preset["options"]:
            if option["value"] == preset["value"]:
                assert option["refused"] == ""
                continue
            answer = settings.change(hardcore, option["settings"])
            assert option["refused"] == (" ".join(answer.lines) if answer.refused else "")
            assert answer.refused == (not answer.changes)
    refused = {key: {option["value"] for option in preset["options"] if option["refused"]}
               for key, preset in _presets(hardcore).items()}
    assert refused == {"needs": {"off", "gentle"}, "road_danger": {"off", "fewer"}, "road_meetings": set()}


def test_one_vocabulary_for_one_kind_of_scale_changes_labels_only() -> None:
    said = {key: {option.value: option.label for option in settings.BY_KEY[key].options}
            for key in ("going_without", "weather", "world_activity", "economy_activity", "politics", "law",
                        "customs_faith")}
    intensity = {"off": "Off", "mild": "Gentle", "normal": "Normal", "harsh": "Harsh"}
    activity = {"quiet": "Quiet", "standard": "Normal", "busy": "Busy"}
    assert said == {"going_without": intensity, "weather": intensity, "world_activity": activity,
                    "economy_activity": activity,
                    "politics": {"calm": "Calm", "usual": "Normal", "turbulent": "Turbulent"},
                    "law": {"lax": "Relaxed", "normal": "Normal", "strict": "Strict"},
                    "customs_faith": {"light": "Relaxed", "usual": "Normal", "strict": "Strict"}}

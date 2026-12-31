"""Reading the sky (weather-and-seasons.md, 2.8, Q-275): a look-kind action, a Wisdom check against 10 with the
hero's skill for noticing things, which tells in words the region's coming change, its rough timing and its severity,
from the region's own timeline projected ahead. No raw values, and what was read is not stored.

The roll is seeded by ``forecast|<environment seed>|<region>|<coming front index>``: the same for a given campaign,
region and coming front, so asking again gives the same answer; a hero whose Wisdom or practice has changed has the
same roll judged against the new total. So the reading leaves a check of its own kind (``KIND``: the region and the
coming front its subject, nobody its target), and the same front read again within two hours, from anywhere in the
region, teaches nothing (perks-and-styles.md, 3.3). A ``controlled`` place or region has no forecast.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CheckResolved
from app.apps.rpg.rules import rolls, weather
from app.apps.rpg.rules.checks import retried
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.player import progression, tree as growth_tree
from app.apps.rpg.rules.settings import check_shift
from app.apps.rpg.rules.survival import attribute_modifier

KIND = "forecast"  # its row among the hero's checks
DIFFICULTY = 10
MINUTES = 10
LOOK_AHEAD = 24 * 60  # a day's weather ahead
PRACTICE = 5  # an easy check's practice (``rules/checks.py``: SKILL_XP at difficulty 10)
WET = frozenset({"rain", "storm", "snow", "blizzard"})
SEVERE = frozenset({"storm", "blizzard"})
NEVER_CHANGES = "The air here never changes."


class Forecast(RuleOutcome):
    """What reading the sky told."""


def forecast(simulation: Mapping[str, Any]) -> Forecast:
    """The hero reads the sky where they stand (their region's, sheltered or not)."""
    place = weather.hero_place(simulation)
    region = weather.region_of(simulation, place)
    if weather.controlled_place(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place))) or \
            weather.climate_of(simulation, region) == weather.CONTROLLED:
        return Forecast(lines=[NEVER_CHANGES], refused=True)
    minute = weather.now(simulation)
    sky = weather.here(simulation, place, minute, region=region)
    seed = int(weather.environment(simulation).get("environment_seed") or 0)
    coming = f"{region}|{sky.front_index + 1}"
    natural = rolls.d20(f"forecast|{seed}|{coming}").natural
    skills = _d(_d(_sections.player_state_of(simulation)).get("skills"))
    skill = growth_tree.check_skill(skills, "notice")
    terms = [rolls.term(skill.replace("_", " ").capitalize() if skill else "Skill",
                        growth_tree.hero_effects(_d(skills.get(skill))).get("check", 0) if skill else 0),
             rolls.term("Wisdom", attribute_modifier(simulation, "wisdom"))]
    bonus = rolls.total(terms)
    target = DIFFICULTY + check_shift(simulation)
    read = natural + bonus >= target or natural == 20
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {natural + bonus} against {target}"
    shown = (die("Read the sky", natural, bonus=bonus, against=target, result="success" if read else "failure",
                 chosen=True, terms=terms),)
    row = CheckResolved(kind=KIND, location_id=place, natural=natural, bonus=bonus, total=natural + bonus,
                        difficulty=target, margin=natural + bonus - target, band="success" if read else "failure",
                        skill=skill, minute=minute, subject=coming)
    if not read:
        return Forecast([row], lines=[f"You study the sky ({roll}), but you cannot tell what it will do."],
                        minutes=MINUTES, rolls=shown)
    again = retried(simulation, KIND, "", None, coming)
    practised, practice_lines = progression.practice(simulation, skill, PRACTICE) if skill and not again else ([], [])
    return Forecast([row, *practised], [f"You study the sky ({roll}). {told(simulation, region, minute)}",
                                            *practice_lines], minutes=MINUTES, rolls=shown)


def told(simulation: Mapping[str, Any], region: str, minute: int) -> str:
    """The coming change over ``region`` within a day of ``minute``, in words: what, roughly when, how bad."""
    now = weather.here(simulation, minute=minute, region=region)
    coming = [weather.here(simulation, minute=int(front["start"]), region=region)
              for front in weather.fronts(simulation, region, minute, minute + LOOK_AHEAD)
              if int(front["start"]) > minute]
    change = next((later for later in coming if _differs(now, later)), None)
    if change is None:
        return ("The weather looks settled through tomorrow." if now.sky not in WET
                else f"This {_noun(now.sky)} looks set to last the day.")
    return _words(now, change, _when(minute, change.minute))


_SKY = {"clear": "clear", "cloud": "cloudy", "fog": "foggy", "wind": "windy", "dust": "windy, with dust in the air",
        "rain": "raining", "snow": "snowing", "storm": "storming", "blizzard": "blowing a blizzard"}


def sky_now(simulation: Mapping[str, Any]) -> list[str]:
    """How it is out of doors where the hero stands, and what it costs them as they are dressed: no roll, for it is what
    anyone there can feel. What it will do is ``forecast``'s to tell."""
    reading = weather.here(simulation, weather.hero_place(simulation))
    if reading.sky == "none":
        return [f"There is no weather here. It is {reading.temperature_c}\u00b0C."]
    said = f"{_SKY.get(reading.sky, reading.sky)} and {reading.warmth}, {reading.temperature_c}\u00b0C, in {reading.season.replace('_', ' ')}"
    if reading.sheltered:
        return [f"You are under a roof, out of the weather. Outside it is {said}."]
    worn = weather.protection(simulation)
    keeps = [(bad, bad in worn) for bad, comes in (("cold", reading.warmth == "freezing"), ("wet", weather.soaking(reading))) if comes]
    tires = not weather.needs(simulation, reading, worn)[1].none
    return [f"It is {said}.", *(f"What you wear keeps out the {bad}." if kept else
                                f"You wear nothing that keeps out the {bad}{', so you tire faster in it' if tires else ''}."
                                for bad, kept in keeps)]


def _words(now: weather.Weather, change: weather.Weather, when: str) -> str:
    """The change coming, said: a storm that worsens, a severe sky that comes, a wet sky that eases, any other."""
    if change.sky in SEVERE and change.sky == now.sky:
        return f"The {_noun(change.sky)} should worsen {when}."
    if change.sky in SEVERE:
        return f"A {_noun(change.sky)} is likely {when}."
    if now.sky in WET and change.sky not in WET:
        return f"The {_noun(now.sky)} should ease {when}."
    return f"{_coming(change)} {when}."


def _differs(now: weather.Weather, later: weather.Weather) -> bool:
    if later.sky != now.sky:
        return ((later.sky in WET) != (now.sky in WET) or later.sky in SEVERE
                or bool({later.sky, now.sky} - {"clear", "cloud"}))
    return later.sky in WET and later.strength == "heavy" and now.strength != "heavy"


_NOUNS = {"rain": "rain", "storm": "storm", "snow": "snow", "blizzard": "blizzard", "fog": "fog", "wind": "wind",
          "dust": "dust", "cloud": "cloud", "clear": "clear weather"}


def _noun(sky: str) -> str:
    return _NOUNS.get(sky, sky)


def _coming(change: weather.Weather) -> str:
    heavy = change.strength == "heavy"
    return {"rain": "Heavy rain should come" if heavy else "Rain should come",
            "snow": "Heavy snow should come" if heavy else "Snow should come",
            "fog": "Fog should roll in", "wind": "The wind should rise", "dust": "A dust wind should rise",
            "cloud": "The sky should cloud over", "clear": "The sky should clear"}.get(change.sky, "The weather should turn")


def _when(minute: int, at: int) -> str:
    """Rough timing, never the hour: within a few hours, before nightfall, overnight, or tomorrow."""
    ahead = at - minute
    day, hour = at // 1440, (at % 1440) // 60
    today = minute // 1440
    if ahead <= 180:
        return "within a few hours"
    if day == today and hour < 19:
        return "before nightfall"
    if (day == today and hour >= 19) or (day == today + 1 and hour < 6):
        return "before morning"
    return "tomorrow"


__all__ = ["DIFFICULTY", "Forecast", "NEVER_CHANGES", "forecast", "sky_now", "told"]

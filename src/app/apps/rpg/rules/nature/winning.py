"""Winning a beast with food (docs/rpg/design/living-nature.md, 5.1 and 5.2). Pure.

The first try is a way out of a meeting (``combat/ways_out.handle``), the later ones an act of their own where the
beast keeps near. Both ask here for the check, the food it takes and what comes of it.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import BeastHandled, StateChange
from app.apps.rpg.rules import ecology
from app.apps.rpg.rules.nature import animal_food as food

KIND = "handle"  # the check
MINUTES = 60
DAYS_NEEDED = 3  # Q-1032
WEEK = 7  # days from the first try: after them it has gone
LEVELS_ABOVE = 2
RANKS = frozenset({"", "young", "normal"})
NEAR = frozenset({"passing", "scavenging"})  # what it is doing when it may be won
AT_BAY = frozenset({"defending", "protecting_young"})
BAD = 10  # a failure by this much, or on a natural 1: a beast that eats meat turns on the hero


@dataclass(frozen=True)
class Try:
    """One try, or why it can't be made (``refused``), or what it would end, asked first (``asks``)."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    rolls: tuple[dict[str, Any], ...] = ()
    record: dict[str, Any] = field(default_factory=dict)
    refused: str = ""
    asks: bool = False
    turned: bool = False
    follows: bool = False


def told_a_beast(definition: Mapping[str, Any]) -> bool:
    """Whether something told that this creature is a beast (5.1): its author, or a word of its name or tags. The kind
    that stands for "no word fits" isn't enough."""
    from app.apps.rpg.rules.creature_kinds import DEFAULT_KIND, matched_kind

    if _s(definition.get("kind")) not in {DEFAULT_KIND, ""}:
        return False
    if definition.get("tame") is True or definition.get("kind_told") is True:
        return True
    return matched_kind(definition.get("name"), definition.get("tags")) == DEFAULT_KIND


def tameable(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> bool:
    """Whether a kind of creature can be won with food at all."""
    return (bool(definition) and definition.get("tame") is not False and told_a_beast(definition)
            and not ecology.is_unique(definition)
            and not ecology.master_region(simulation, _s(definition.get("definition_id"))))


def definition_of(simulation: Mapping[str, Any], creature: str) -> dict[str, Any]:
    row = ecology.definitions(simulation).get(creature) or {}
    return {**row, "definition_id": _s(row.get("definition_id")) or creature} if row else {}


def animal_kept(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _sections.animal_of(simulation)


def attempt(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The beast being won, {} for none."""
    return _sections.handling_of(simulation)


def willing(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> dict[str, Any]:
    """The foe of an open meeting that may be handled ({} for none): no blow struck; not in a site's room, which only
    a defeat or a flight clears; passing, scavenging, found by a hunt, or a young one alone; never one at bay. Of
    several, the lowest in level, then by id."""
    from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids, participant
    from app.apps.rpg.rules.combat.ways_out import blooded

    if combat.get("active") is not True or _s(combat.get("room")) or _s(combat.get("law")) or blooded(combat):
        return {}
    foes = [participant(dict(combat), foe) for foe in living_enemy_ids(combat)]
    found = []
    for foe in foes:
        definition = definition_of(simulation, _s(foe.get("definition_id")))
        context = _s(foe.get("context"))
        near = context in NEAR or combat.get("hunted") is True or (_s(foe.get("rank")) == "young" and len(foes) == 1)
        if (_s(foe.get("kind")) != "person" and near and context not in AT_BAY and _s(foe.get("behaviour")) != "guards"
                and _s(foe.get("rank")) in RANKS and tameable(simulation, definition)
                and int(foe.get("level") or 1) <= ecology.hero_level(simulation) + LEVELS_ABOVE):
            found.append({**foe, "definition_id": definition["definition_id"]})
    return min(found, key=lambda foe: (int(foe.get("level") or 1), _s(foe.get("actor_id")))) if found else {}


def place_kept(simulation: Mapping[str, Any]) -> str:
    """Where a beast met here keeps near from now on: here, a spot on the road included."""
    return _s(_d(_sections.player_state_of(simulation)).get("location_id"))


def near_it(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero is where the beast they are winning keeps: at its place; for one met on a road, at that spot or
    at either end of the road."""
    from app.apps.rpg.foundation.core.wayside_spots import wayside_spot

    place, here = _s(attempt(simulation).get("place_id")), place_kept(simulation)
    spot = wayside_spot(place)
    return bool(place) and (here == place or (spot is not None and here in spot.ends))


def place_said(simulation: Mapping[str, Any]) -> str:
    """The place it keeps near, inside a sentence."""
    from app.apps.rpg.foundation.core.wayside_spots import wayside_spot
    from app.apps.rpg.rules.nature.land import places
    from app.apps.rpg.rules.wording import in_sentence, listed

    place = _s(attempt(simulation).get("place_id"))
    spot = wayside_spot(place)
    names = [in_sentence(_s(_d(places(simulation).get(one)).get("name"))) for one in (spot.ends if spot else (place,))]
    return f"the road between {listed(names)}" if spot else names[0] or "the place you met it"


def days_left(simulation: Mapping[str, Any], day: int) -> int:
    """How many days, this one included, are left to win it in."""
    return max(0, int(attempt(simulation).get("first_day") or 0) + WEEK - day)


def tried_today(simulation: Mapping[str, Any], day: int) -> bool:
    held = attempt(simulation)
    return bool(held) and int(held.get("last_day") or 0) >= day


def _difficulty(simulation: Mapping[str, Any], level: int) -> int:
    from app.apps.rpg.rules.checks import DIFFICULTIES

    hero = ecology.hero_level(simulation)
    return DIFFICULTIES["easy" if level < hero else "moderate" if level == hero else "hard"]


def food_said(simulation: Mapping[str, Any], definition: Mapping[str, Any]) -> str:
    """What a try would take of the pack, by name; "" where there isn't a day's food for it."""
    taken = food.meal(food.in_pack(simulation, definition), food.day_kcal(definition))
    return food.in_short(taken)


def lacking(definition: Mapping[str, Any], name: str) -> str:
    wants = {food.MEAT: "meat", food.PLANTS: "greens"}.get(food.diet_of(definition), "food")
    return f"You haven't a day's {wants} for the {name}: it takes {food.day_kcal(definition)} kcal it will eat."


def _said(name: str, band: str, won: int, turned: bool) -> str:
    if turned:
        return f"The {name} bares its teeth and comes at you."
    if band == "failure":
        return f"The {name} takes the food and won't let you near. The day is lost."
    if won >= DAYS_NEEDED:
        return f"The {name} eats beside you, and when you get up it follows."
    left = DAYS_NEEDED - won
    return (f"The {name} takes food from you and keeps near this place. {left} more "
            f"day{'' if left == 1 else 's'} like this, and it may follow you.")


def attempted(simulation: Mapping[str, Any], *, creature: str, level: int, rank: str, affixes: tuple[str, ...],
              place_id: str, day: int, turn_key: str, confirmed: bool = False) -> Try:
    """A try at winning one beast with a day's food (5.2): the check, what it eats and what comes of it."""
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.nature.animals import first_row

    definition, held = definition_of(simulation, creature), attempt(simulation)
    name = _s(definition.get("name")).casefold() or "beast"
    kept = animal_kept(simulation)
    if kept:
        return Try(refused=f"You have {_s(kept.get('name'))}, and one animal is all that will keep to you at a time.")
    same = held.get("creature") == creature and held.get("place_id") == place_id
    if same and tried_today(simulation, day):
        return Try(refused=f"The {name} has had enough of you for today. Try again tomorrow.")
    pack = food.in_pack(simulation, definition)
    taken = food.meal(pack, food.day_kcal(definition))
    if not taken:
        return Try(refused=lacking(definition, name))
    if held and not same and not confirmed:
        return Try(refused=f"This ends what you began with the {_s(held.get('name'))}. Go on?", asks=True)
    tried = check(simulation, KIND, creature, turn_key=turn_key, difficulty=_difficulty(simulation, level), bare=True,
                  named=name)
    band, natural, margin = tried.band, int(tried.record["natural"]), int(tried.record["margin"])
    won = band != "failure"
    if band == "cost":  # it wants another day's food, if there is that much
        taken = [*taken, *food.meal(food.without(pack, taken), food.day_kcal(definition))]
    turned = not won and (natural == 1 or margin <= -BAD) and food.diet_of(definition) != food.PLANTS
    went = "turned" if turned else "failure" if not won else "cost" if band == "cost" else "success"
    days = (len(_l(held.get("days"))) if same else 0) + won
    changes: list[StateChange] = [*tried.changes, *food.used(taken), BeastHandled(
        creature=creature, name=name, place_id=place_id, day=day, went=went, level=max(1, level), rank=rank,
        affixes=affixes)]
    follows = days >= DAYS_NEEDED
    if follows:
        changes.append(first_row(simulation, definition, trust="won", day=day))
    return Try(changes, [*tried.lines, f"You give up {food.named(taken)}.", _said(name, band, days, turned)],
               rolls=tried.rolls, record=tried.record, turned=turned, follows=follows)


def again(simulation: Mapping[str, Any], *, day: int, turn_key: str) -> Try:
    """The next day's try, with no meeting: the hero is where the beast keeps."""
    held = attempt(simulation)
    if not held:
        return Try(refused="No beast here knows you yet. It begins with food, when you meet one that means no harm.")
    if not near_it(simulation):
        return Try(refused=f"The {_s(held.get('name'))} keeps near {place_said(simulation)}. You would have to be there.")
    return attempted(simulation, creature=_s(held.get("creature")), level=int(held.get("level") or 1),
                     rank=_s(held.get("rank")), affixes=tuple(map(_s, _l(held.get("affixes")))),
                     place_id=_s(held.get("place_id")), day=day, turn_key=turn_key)


def comes_at(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The meeting a beast that turned on the hero makes on a later day: alone, as it was first met."""
    held = attempt(simulation)
    definition = definition_of(simulation, _s(held.get("creature")))
    member = {"definition_id": definition["definition_id"], "level": int(held.get("level") or 1),
              "rank": _s(held.get("rank")) or "normal", "affixes": list(_l(held.get("affixes")))}
    return {"members": [member], "context": "hunting"}


def struck(simulation: Mapping[str, Any], creature: str, day: int) -> tuple[list[StateChange], list[str]]:
    """The hero struck a creature where they are: with one of its kind being won there, that is over (5.2)."""
    held = attempt(simulation)
    if not held or held.get("creature") != creature or not near_it(simulation):
        return [], []
    return ([BeastHandled(creature=creature, name=_s(held.get("name")), place_id=_s(held.get("place_id")), day=day,
                          went="struck", level=int(held.get("level") or 1))],
            [f"No {_s(held.get('name'))} here will take food from you now."])


def day_over(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The week of an attempt runs out."""
    held = attempt(simulation)
    if not held or day < int(held.get("first_day") or 0) + WEEK:
        return [], []
    name = _s(held.get("name"))
    return ([BeastHandled(creature=_s(held.get("creature")), name=name, place_id=_s(held.get("place_id")), day=day,
                          went="gone", level=int(held.get("level") or 1))],
            [f"The {name} you were feeding has moved on."])


__all__ = ["BAD", "DAYS_NEEDED", "KIND", "MINUTES", "Try", "WEEK", "again", "animal_kept", "attempt", "attempted", "comes_at", "day_over",
           "days_left", "definition_of", "food_said", "lacking", "near_it", "place_kept", "place_said", "struck", "tameable", "told_a_beast", "tried_today",
           "willing"]

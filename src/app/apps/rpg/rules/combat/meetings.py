"""What is met, and where (docs/rpg/design/enemies.md): whether a creature the hero names can be met here, and the
encounter it comes in, as its foe joins the fight."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.core.seasons import SEASON_ORDER
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import ecology, routines
from app.apps.rpg.rules.combat import habits
from app.apps.rpg.rules.environment.calendar import season_label
from app.apps.rpg.rules.exploration import has_rooms, master_ending, room_encounter, room_foe
from app.apps.rpg.rules.nature.driven import driven_by
from app.apps.rpg.rules.nature.known import burnt_known
from app.apps.rpg.rules.nature.ranges import lives_today
from app.apps.rpg.rules.quest.progress import step_ways
from app.apps.rpg.rules.ranks import AFFIXES, one_named, rank_of
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition, instantiate_campaign_creature
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.blows import weapon_material
from app.apps.rpg.rules.weather import environment, season_and_daylight
from app.apps.rpg.rules.wording import none_of, sentence, the


def defeats(step: Any) -> list[str]:
    """The creatures a quest step names to defeat, however its conditions nest."""
    if isinstance(step, Mapping):
        return [_s(step["defeat"])] if step.get("defeat") else [ref for value in step.values() for ref in defeats(value)]
    if isinstance(step, (list, tuple)):
        return [ref for value in step for ref in defeats(value)]
    return []


def _sent_here(simulation: Mapping[str, Any], kind: str, here: str) -> bool:
    """Whether a quest the hero has taken sends them here to defeat the creature (an inn's cellar rats)."""
    for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        quest = _d(quest)
        if quest.get("status") not in {"active", "inactive"} or here not in {_s(place) for place in _l(quest.get("locations"))}:
            continue
        if any(_s(_d(campaign_creature_definition(simulation, ref)).get("definition_id")) == kind
               for ref in defeats(quest.get("steps"))):
            return True
    return False


def still_wanted(simulation: Mapping[str, Any], kind: str) -> bool:
    """Whether a quest the hero has taken still asks, in the step it is at, for more of a kind of creature beaten."""
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        progress, steps = _d(quest.get("progress")), _l(quest.get("steps"))
        stage = int(progress.get("stage") or 0)
        if quest.get("status") != "active" or stage >= len(steps):
            continue
        for condition in (_d(row) for conditions, _ in step_ways(_d(steps[stage])) for row in conditions):
            wanted = _s(condition.get("defeat"))
            if (wanted and int(_d(progress.get("counts")).get(wanted) or 0) < max(1, int(condition.get("count") or 1))
                    and _s(_d(campaign_creature_definition(simulation, wanted)).get("definition_id")) == kind):
                return True
    return False


def hunted_here(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero is after for a quest and can meet where they stand, as lines: arriving at the camp a bounty's
    creature keeps to, only the card spoke of it (the Hollowmere playthrough)."""
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return []
    here, found = routines.hero_location(simulation), []
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        places = {_s(place) for place in _l(quest.get("locations"))}
        if quest.get("status") != "active" or not (here in places or (not places and routines.is_wild(simulation))):
            continue
        steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
        for condition in (_d(row) for conditions, _ in step_ways(_d(steps[stage] if stage < len(steps) else {})) for row in conditions):
            definition = _d(campaign_creature_definition(simulation, _s(condition.get("defeat")))) if condition.get("defeat") else {}
            kind, name = _s(definition.get("definition_id")), _s(definition.get("name"))
            if name and still_wanted(simulation, kind) and not not_met_here(simulation, {"definition_id": kind, "name": name}):
                beaten = int(_d(_d(quest.get("progress")).get("counts")).get(_s(condition.get("defeat"))) or 0)
                so_far = f" You have beaten {beaten} of {condition['count']}." if beaten else ""
                found.append(f"{sentence(the(one_named(name)))} you are after lives in these parts.{so_far}")
    return list(dict.fromkeys(found))


def _lairs(simulation: Mapping[str, Any], kind: str) -> set[str]:
    """The lairs the world names for a region's master (enemies.md, 10)."""
    return {_s(_d(row.get("master")).get("lair")) for row in map(_d, _d(_d(_sections.world_model_of(simulation))
                                                                       .get("region_play")).values())
            if _s(_d(row.get("master")).get("creature")) == kind and _s(_d(row.get("master")).get("lair"))}


def _placed(simulation: Mapping[str, Any], kind: str) -> bool:
    """Whether a unique creature has its places: a lair, or a quest's step to defeat it (enemies.md, 8)."""
    if _lairs(simulation, kind):
        return True
    quests = [*_l(_d(_sections.quest_state_of(simulation)).get("quests")),
              *_d(_d(_sections.world_model_of(simulation)).get("quests")).values()]
    return any(_s(_d(campaign_creature_definition(simulation, ref)).get("definition_id")) == kind
               for quest in quests for ref in defeats(_d(quest).get("steps")))


def not_met_here(simulation: Mapping[str, Any], enemy: Mapping[str, Any]) -> str:
    """Why the creature can't be met where the hero is (enemies.md, 2; encounters.md), or "" when it can: where a
    quest the hero has taken sends them to defeat it; else only where no one lives, and where it lives (a unique one
    that has its places, a lair or a quest's step, only there)."""
    here = routines.hero_location(simulation)
    kind = _s(enemy.get("definition_id"))
    definition = _d(campaign_creature_definition(simulation, kind)) or dict(enemy)
    name = _s(enemy.get("name")) or kind

    if ecology.master_beaten(simulation, kind):  # a region's master, once beaten, is gone for the campaign
        return f"{sentence(the(name))} is gone: it fell, and its land is quieter for it."
    if _sent_here(simulation, kind, here) or room_foe(simulation) == kind:  # a quest's, or the room's own encounter
        return ""
    lairs = _lairs(simulation, kind) if ecology.is_unique(definition) else set()
    if here in lairs and not has_rooms(simulation, here):  # a lair that is a place: met there (section 10), whoever
        return ""                                          # keeps watch over it
    if not routines.is_wild(simulation):
        where = "" if ecology.is_unique(definition) else ecology.whereabouts(simulation, definition)
        return f"{none_of(name, 'here')}. The world's creatures keep to the wild, where no one lives." + (where and f" {where}")
    if ecology.is_unique(definition) and _placed(simulation, kind):
        if ecology.site_of(simulation, here) in lairs or here in lairs:  # a lair of rooms: its last room's (above)
            return f"{sentence(the(name))} is not here. It waits deeper in its lair."
        return f"{none_of(name, 'here')}. It is met in its own lair, or where a quest sends you after it."
    if ecology.lives_at(simulation, definition, here):
        return ""
    where = ecology.whereabouts(simulation, definition)
    if lives_today(simulation, definition, here):  # out only in its seasons or hours (2.10)

        seasons, _hours = ecology.active_of(definition)
        season, daylight = season_and_daylight(simulation, here)
        calendar = dict(environment(simulation).get("calendar") or {})
        when = ("in " + " and ".join(season_label(row, calendar).lower() for row in SEASON_ORDER if row in seasons)
                if seasons and season not in seasons else "by day" if daylight == "night" else "at night")
        return f"{none_of(name, 'about now')}. It comes out {when}."
    if (event := driven_by(simulation, definition, here)) is not None:  # section 3.3 there
        # why, only where the hero knows of it, or stands on what it burnt
        seen = driven_by(simulation, definition, here, known=True) or (
            event if event["kind"] == "wildfire" and here in burnt_known(simulation, here) else None)
        return f"{none_of(name, 'here now')}." + (
            f" The {'high water' if seen['kind'] == 'flood' else 'fire'} drove them off." if seen else "")
    if ecology.lives_at(simulation, definition, here, anytime=True):  # gone with the year (living-nature.md, 3)
        met = kind in _d(_d(_sections.ecology_of(simulation)).get("bestiary"))
        return (f"{sentence(the(name))} has moved on. {where}" if met and where
                else f"{none_of(name, 'here at this time of year')}.")
    return f"{none_of(name, 'here')}." + (where and f" {where}")


def not_seen_here(simulation: Mapping[str, Any], kind: str) -> str:
    """Why a creature looked for is not there to be looked at, or "" when it is: in the fight (or the one that ended
    here), in the encounter under way, or in the room (enemies.md, 2). A look at one that was not there was answered
    "You study the ...", and the narrator put one there."""
    from app.apps.rpg.rules.wayside import encounter_of

    definition = _d(campaign_creature_definition(simulation, kind))
    combat = _d(_sections.combat_state_of(simulation))
    met = any(_s(_d(row).get("definition_id")) == kind for row in _d(combat.get("participants")).values())
    if not definition or encounter_of(simulation) or room_foe(simulation) == kind or (
            met and (combat.get("active") or _s(combat.get("ended_at")) == routines.hero_location(simulation))):
        return ""
    return (not_met_here(simulation, definition)
            or f"You see no {_s(definition.get('name')) or kind} yet. This is where one is met: go after it to find it.")


def encounter_foe(simulation: Mapping[str, Any], encounter: Mapping[str, Any]) -> dict[str, Any] | None:
    """An encounter's creature as it joins the fight (enemies.md, 5): its first, with what it is doing. Groups wait
    for combat depth (Q-190): until then every encounter is met as its first creature alone."""
    members = _l(encounter.get("members"))
    if not members:
        return None
    first = _d(members[0])
    # Met at its level and rank, with code's numbers for them; a room built before keeps its creature as written.
    legacy = encounter.get("legacy") is True
    level = None if legacy else int(first.get("level") or 0) or None
    affixes = tuple(_s(affix) for affix in _l(first.get("affixes")) if _s(affix) in AFFIXES)
    enemy = instantiate_campaign_creature(simulation, _s(first.get("definition_id")), level=level,
                                          rank="" if legacy else rank_of(first), affixes=affixes,
                                          name=_s(first.get("name")))
    if enemy is None:
        return None
    if first.get("no_powers") is True:  # another of its group keeps them (rules/groups.one_with_powers)
        enemy = {key: value for key, value in enemy.items() if key not in {"powers", "power_user"}}
    if "warded" in affixes and (material := weapon_material(simulation)):  # it resists the hero's weapon
        enemy["resists"] = sorted({*enemy.get("resists", ()), material})
    if _s(enemy.get("rank")) == "boss":
        enemy.update(_as_a_boss(simulation, enemy))
    context = _s(encounter.get("context"))
    return {**enemy, **({"context": context} if context else {}),
            **({"name_listed": True} if first.get("name_listed") is True else {})}


def _as_a_boss(simulation: Mapping[str, Any], enemy: Mapping[str, Any]) -> dict[str, Any]:
    """What a creature raised to a boss has (enemies.md, 10): one phase from code when it has none (below half its
    health it calls one of its kind, or, alone by habit, its defence rises by 2), its entrance line, and its wounds
    kept where it stands when it is left."""
    definition = _d(campaign_creature_definition(simulation, _s(enemy.get("definition_id"))))
    out: dict[str, Any] = {"left_key": f"at:{routines.hero_location(simulation)}"}
    if float(enemy.get("recovers") if enemy.get("recovers") is not None else 1.0) >= 1.0:
        out["recovers"] = 0.5  # a boss regains half of what it lost when left, as an authored one does (section 10)
    if not _l(enemy.get("phases")):
        solitary = ecology.group_of(definition) == "solitary"
        phase: dict[str, Any] = {"at": 0.5, "defense_bonus": 2} if solitary else {"at": 0.5, "calls_ally": True}
        if habits.of_creature(definition)["moves"] == "hold":
            phase["moves"] = "press"  # hurt that badly, it leaves the place it held (fight-tactics.md, 6)
        out["phases"] = [phase]
    if _s(definition.get("entrance")):
        out["entrance"] = _s(definition["entrance"])
    return out


def named_encounter(simulation: Mapping[str, Any], enemy: Mapping[str, Any], *, turn_key: str) -> dict[str, Any]:
    """The encounter a creature the hero names comes in (enemies.md, 15): the room's own; else, where it lives in the
    wild and is no unique one, one composed then, seeded by the place and the turn, the named creature first; else
    a region's master in its lair that is a plain place, its lair's boss (section 10); else none (a quest's target,
    met alone, as it was)."""
    kind = _s(enemy.get("definition_id"))
    room = room_encounter(simulation)
    if _s(_d(next(iter(_l(room.get("members"))), {})).get("definition_id")) == kind:
        return room
    here = routines.hero_location(simulation)
    definition = _d(campaign_creature_definition(simulation, kind))
    if ecology.is_unique(definition) and here in _lairs(simulation, kind) and not has_rooms(simulation, here):
        return dict(master_ending(simulation, here, kind, definition)["encounter"])  # its lair's boss (section 10)
    if (not routines.is_wild(simulation) or ecology.is_unique(definition)
            or not ecology.lives_at(simulation, definition, here)):
        return {}
    return ecology.compose_encounter(simulation, place=here, purpose="attack", seed_key=turn_key, named=kind) or {}


__all__ = ["defeats", "encounter_foe", "hunted_here", "named_encounter", "not_met_here", "not_seen_here", "still_wanted"]

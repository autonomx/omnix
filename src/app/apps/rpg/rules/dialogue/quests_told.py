"""The hero's quests as someone they talk to knows them (real-people.md, 4), and the quests a speaker may offer. Read by the dialogue's plan (``rules/dialogue/plan.py``)."""
from __future__ import annotations
import re
from typing import Any, Mapping
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.consequences import quest_open
from app.apps.rpg.rules.occupation import role_of
from app.apps.rpg.rules.quest import asking as _asking
from app.apps.rpg.rules.quest.layers import layered as _layered
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.party_book import personal_stories as reserved

# Someone whose work is handing out work (a guild's registrar, a quartermaster, a bounty clerk): they offer a quest
# no one else gave, wherever it is (the playtest: the Wayfarers' Guild's registrar had no contract to offer).
_GIVES_WORK = re.compile(r"\b(guild|registrar|registry|contracts?|bount(y|ies)|quest|notice|clerk|quartermaster|"
                         r"broker|mercenar(y|ies)|wayfarer)\b")
_DEFEAT = re.compile(r"\b(defeat|slay|kill|hunt|drive off|destroy)\b")


def _by_road(world: Mapping[str, Any], start: str) -> list[str]:
    """The world's places, nearest first by its roads from ``start`` (then those no road reaches)."""
    neighbours: dict[str, list[str]] = {}
    for route in _l(world.get("routes")):
        origin, target = _s(_d(route).get("from")), _s(_d(route).get("to"))
        neighbours.setdefault(origin, []).append(target)
        neighbours.setdefault(target, []).append(origin)
    order, queue = [start], [start]
    while queue:
        for place in neighbours.get(queue.pop(0), ()):
            if place not in order:
                order.append(place)
                queue.append(place)
    return [*order[1:], *(place for place in _d(world.get("locations")) if place not in order)]


def _grounds(simulation: Mapping[str, Any], world: Mapping[str, Any], creature_ref: str) -> list[str]:
    """The nearest places by road where a creature lives and is met (encounters.md), for one a quest sends the hero
    after without saying where: Dex, asked where the drones they wanted gone were, knew nothing of them."""
    from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
    from app.apps.rpg.rules.ecology import is_unique, lives_at

    creature = _d(campaign_creature_definition(simulation, creature_ref))
    if not creature or is_unique(creature):  # one of a kind has its own lair, for the hero to find
        return []
    here = routines.hero_location(simulation)
    return [place for place in (here, *_by_road(world, here))
            if _d(_d(world.get("locations")).get(place)).get("hidden") is not True and routines.is_wild(simulation, place)
            and lives_at(simulation, creature, place, anytime=True)][:2]


def _step_places(simulation: Mapping[str, Any], world: Mapping[str, Any], quest: Mapping[str, Any]) -> list[str]:
    """Where a quest of steps goes on now: the places its stage's ways send the hero to (a place to reach, where the
    one to talk to is at this hour, the quest's own places for a creature), "here" for the hero's own place (the
    playtest: a quest's unvisited places said "come to Valecourt" to a hero standing in it)."""
    from app.apps.rpg.rules.intrigue.captives import unknown_place
    from app.apps.rpg.rules.quest.progress import ANYONE, hero_ways

    steps = [_d(step) for step in _l(quest.get("steps"))]
    stage = int(_d(quest.get("progress")).get("stage") or 0)
    if stage >= len(steps):
        return []
    places, people, hero = _d(world.get("locations")), _d(world.get("npcs")), routines.hero_location(simulation)
    unknown = unknown_place(simulation)  # carried off: a step about them has no place (stealth-and-intrigue.md, 15)
    found: list[str] = []
    now = routines.whereabouts(simulation, routines.clock(simulation))
    for _, way, _told in hero_ways(simulation, steps[stage]):
        for condition in way:
            if unknown & {_s(condition.get(key)) for key in ("talk", "companion", "target", "freed")}:
                continue
            if condition.get("reach"):
                found.append(_s(condition["reach"]))
            elif condition.get("talk"):
                where = now.get(_s(condition["talk"]))
                found.append(where.location_id if where else _s(_d(people.get(_s(condition["talk"]))).get("location_id")))
            elif condition.get("defeat"):
                found.extend([_s(place) for place in _l(quest.get("locations"))]
                             or _grounds(simulation, world, _s(condition["defeat"])))
            elif condition.get("companion") and _s(condition["companion"]) != ANYONE:
                found.append(_s(_d(people.get(_s(condition["companion"]))).get("location_id")))
            elif condition.get("freed"):  # the hero knows where they are held
                where = now.get(_s(condition["freed"]))
                found.append(where.location_id if where else "")
            elif (condition.get("give") or condition.get("guise")) and condition.get("target"):  # where to find them
                where = now.get(_s(condition["target"]))
                found.append(where.location_id if where else _s(_d(people.get(_s(condition["target"]))).get("location_id")))
    return list(dict.fromkeys("here" if place == hero else _s(_d(places.get(place)).get("name")) or place
                              for place in found if place))


_JUST_TAKEN = 120  # minutes a job taken on is still the one "just taken"


def _hero_quests(simulation: Mapping[str, Any], world: Mapping[str, Any], speaker_id: str) -> tuple[dict[str, Any], ...]:
    """The hero's quests the speaker is part of (one they gave, one whose step now names them, or any, for someone
    travelling with the hero), each with where the game says it goes on: the places it has not
    reached yet. A line then points there rather than inventing an errand the game does not have (the playtest: asked
    how to mend the phone, Brindle wanted "aether-coil wire"; the quest goes on at the Moonroot Ruins)."""
    from app.apps.rpg.rules.intrigue.rows import same_one

    companions = {_s(_d(row).get("npc_id")) for row in
                  _l(_d(_sections.party_state_of(_d(_sections.player_state_of(simulation)))).get("companions"))}
    places = _d(world.get("locations"))
    found: list[dict[str, Any]] = []
    for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests")):
        quest = _d(quest)
        if quest.get("status") not in {"active", "inactive", "completed"}:
            continue
        if _layered(quest):  # its open question, and never where an answer is (deep-quests.md, 6)
            if speaker_id in companions or _s(quest.get("giver_id") or quest.get("offered_by")) == speaker_id:
                found.append({"title": _s(quest.get("title")), **(
                    {"done": True} if quest.get("status") == "completed" else {"trying_to_find_out": _asking.open_question(quest)})})
            continue
        locations = [_s(place) for place in _l(quest.get("locations"))]
        # Only a quest they are part of: theirs, one whose step now names them, or any for a companion (real-people.md,
        # 4: an inspector who never met the hero knew their errand).
        if not (speaker_id in companions or _s(quest.get("giver_id") or quest.get("offered_by")) == speaker_id
                or _names_in_step(simulation, quest, speaker_id)) or not same_one(simulation, speaker_id, quest):
            continue
        if quest.get("status") == "completed":  # done: a line does not send the hero back to it
            found.append({"title": _s(quest.get("title")), "done": True})
            continue
        visited = {_s(place) for place in _l(quest.get("visited_locations"))}
        ahead = (_step_places(simulation, world, quest) if _l(quest.get("steps"))
                 else [_s(_d(places.get(place)).get("name")) or place for place in locations if place not in visited])
        if not ahead and _DEFEAT.search(_s(quest.get("objective")).casefold()):
            # A creature to defeat, at no place of its own: where the world's creatures are met (encounters.md).
            ahead = [_s(_d(places.get(place_id)).get("name")) or place_id
                     for place_id in _by_road(world, routines.hero_location(simulation))
                     if routines.is_wild(simulation, place_id)][:2]
        found.append({"title": _s(quest.get("title")), "objective": _s(quest.get("objective")),
                      **({"goes_on_at": ahead} if ahead else {}),
                      **_as_they_asked(simulation, quest, speaker_id)})
    # What is still open first (three jobs done for a fixer hid the one in hand), then the latest done; a repeated
    # job in hand again isn't told as done.
    going = [row for row in found if not row.get("done")]
    in_hand = {row["title"] for row in going}
    done = list({row["title"]: row for row in reversed(found) if row.get("done") and row["title"] not in in_hand}.values())
    return tuple([*going, *done][:3])


def _as_they_asked(simulation: Mapping[str, Any], quest: Mapping[str, Any], speaker_id: str) -> dict[str, Any]:
    """What a quest's giver knows of it: that they asked it, what they asked in their own terms, and that the hero took
    it on only now (asked about "the job I just took", a fixer spoke of another on her board)."""
    if _s(quest.get("giver_id")) != speaker_id:
        return {}
    asked = _s(quest.get("hook")) or _s(quest.get("premise")) or _s(quest.get("description"))
    taken = quest.get("accepted_at_minute")
    fresh = taken is not None and 0 <= routines.clock(simulation) - int(taken) < _JUST_TAKEN
    return {"asked_by_them": True, **({"what_they_asked": asked[:300]} if asked else {}),
            **({"taken_on": "just now"} if fresh else {})}


def _names_in_step(simulation: Mapping[str, Any], quest: Mapping[str, Any], speaker_id: str) -> bool:
    """Whether a way of the quest's current step, open to the hero, names ``speaker_id`` (whom to talk to, give to, have along)."""
    from app.apps.rpg.rules.quest.progress import hero_ways

    steps = [_d(step) for step in _l(quest.get("steps"))]
    stage = int(_d(quest.get("progress")).get("stage") or 0)
    if stage >= len(steps):
        return False
    return any(speaker_id in {_s(value) for key, value in condition.items() if key in {"talk", "give", "target",
                                                                                       "companion", "regard", "freed"}}
               for _, way, _told in hero_ways(simulation, steps[stage]) for condition in way)


def offerable(simulation: Mapping[str, Any], world: Mapping[str, Any], npc: Mapping[str, Any],
               speaker_id: str) -> list[dict[str, Any]]:
    """The quests the speaker may offer: theirs, or one no one gives at their place or, from someone whose work is
    handing out work, anywhere; the log's on offer and the world's not in it yet; never one the world's facts close."""
    here = _s(npc.get("location_id"))
    hands_out_work = bool(_GIVES_WORK.search(role_of(simulation, speaker_id).casefold()))
    logged = [_d(quest) for quest in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    in_log = {_s(quest.get("quest_id") or quest.get("id")) for quest in logged}

    owned = reserved(simulation)  # someone's own story: theirs to ask, at friend (party.md, 7)
    unlogged = [{**_d(row), "status": "available"} for quest_id, row in _d(world.get("quests")).items()
                if quest_id not in in_log and quest_id not in owned]
    found = []
    for quest in [*logged, *unlogged]:
        if not quest_open(simulation, quest):  # its facts close it to the hero (rules/consequences.py)
            continue
        places = [_s(place) for place in _l(quest.get("locations"))]
        giver = _s(quest.get("giver_id") or quest.get("offered_by"))
        if quest.get("status") == "available" and (giver == speaker_id or (not giver and (here in places
                                                                                          or hands_out_work))):
            found.append(quest)
    return found


__all__ = ["offerable"]

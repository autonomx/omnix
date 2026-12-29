"""Exploring: what is hidden is found, and a site's rooms are met (evolution roadmap EV-10). Pure.

What anyone would see of an area shows on arrival; what is hidden (a cave in the hills, a cellar under the inn) is
found by exploring (``explore``): a seeded search, the hero's roll against the place's difficulty, for each hidden
place whose road leads here. Found, it joins the roads (``SiteFound``). Exploring makes no generation call: where
nothing has been filled in yet, the search finds nothing this time.

A site has a fixed shape (``build_site``): the game master names it and its rooms and writes their descriptions; code
lays the rooms out, one way leading to the next, gives each an encounter from the world's creatures sized to the
hero's level, the last its boss, and its reward among the world's things. Arriving in a room whose encounter stands,
the hero meets it (``room_foe``); beaten, or its loot taken, the room is cleared (``rooms_cleared``, ``RoomCleared``).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any
from collections import Counter

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, places_book
from app.apps.rpg.rules import ecology, rolls
from app.apps.rpg.rules.budgets import SITE_ROOMS
from app.apps.rpg.rules.combat.blows import weapon_material
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
from app.apps.rpg.rules.creature_kinds import levels_of
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.ecology import (
    SITE_BOSS_ALLOWANCE, band_of, chosen_here, compose_encounter, danger_high, definitions, hero_level,
    is_unique, lives_at, master_beaten, member_cost, whereabouts, within_reach,
)
from app.apps.rpg.rules.interactions.gear_items import definition, instance_row, unmade
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.ranks import rolled_affixes
from app.apps.rpg.rules.routines import is_wild
from app.apps.rpg.rules.spots import NOTHING
from app.apps.rpg.rules.unfound import comes_out_at, hidden_places, search_difficulty
from app.apps.rpg.rules.wording import does, none_of, sentence, the
from app.apps.rpg.foundation.state.changes import (
    CombatAdvanced, CombatEnded, HpChanged, ItemPickedUp, RoomCleared, SiteFound, StateChange,
)
from app.apps.rpg.foundation.state.reads import hero_location as _here
from app.apps.rpg.rules.outcome import RuleOutcome

DEFAULT_DIFFICULTY = 12
HAZARD_SHARE = 0.4  # the rooms of a site (not its last) that hold a hazard, met by a check on arriving
_HAZARDS = (("climb", "A crumbling ledge must be climbed.", "You climb the ledge.", "You slip on the ledge"),
            ("notice", "A tripwire is strung across the way.", "You spot the tripwire and step over it.",
             "A tripwire snaps a dart into you"),
            ("climb", "The floor gives way to a pit.", "You leap the pit.", "You fall into the pit"))
SEARCH_MINUTES = 30
_ROOM_NAMES = ("the entrance", "the first chamber", "the narrow passage", "the deep hall", "the innermost chamber")


@dataclass(frozen=True)
class Explored(RuleOutcome):
    minutes: int = SEARCH_MINUTES
    # The rolls that found a place, as their dice show them (dice.md); a roll that found nothing is not shown, since
    # it would tell the player something hidden is here.


def site_found(simulation: Mapping[str, Any], place_id: str, told: str = "") -> SiteFound:
    """A hidden place found, with how many places the hero had raised by then, for the maps' order."""
    count = _d(_sections.place_works_of(simulation)).get(places_book.COUNT)
    return SiteFound(location_id=place_id, told=told, found_after=count if isinstance(count, int) else 0)


def hidden_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hidden places whose road leads where the hero stands: (their id, name, difficulty), hardest last."""
    here = _here(simulation)
    found = []
    for entry_id, place in hidden_places(_d(_sections.world_model_of(simulation))).items():
        if here in comes_out_at(simulation, entry_id):
            found.append({"id": entry_id, "name": _s(place.get("name")),
                          "difficulty": search_difficulty(place.get("difficulty"))})
    return sorted(found, key=lambda row: (row["difficulty"], row["id"]))


def _terms(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero's best searching skill gives (the check effects of their skill for searching or noticing), as the
    roll's term (``rules/rolls.py``)."""
    skills = _d(_d(_sections.player_state_of(simulation)).get("skills"))
    found = [growth_tree.check_skill(skills, kind) for kind in ("search", "notice")]
    ranked = sorted(((growth_tree.hero_effects(_d(skills.get(skill))).get("check", 0), skill) for skill in found if skill),
                    key=lambda pair: -pair[0])
    best, skill = ranked[0] if ranked else (0, "")
    return [rolls.term(skill.replace("_", " ").capitalize() if skill else "Skill", best)]


def explore(document: Mapping[str, Any]) -> Explored:
    """The hero searches where they stand: each hidden place whose road leads here is found by a roll of d20 and the
    hero's best searching skill against its difficulty, seeded by the campaign, the turn and the place."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    simulation = _d(_sections.simulation_state_of(document))
    hidden = hidden_here(simulation)
    if not hidden:
        return Explored(lines=[NOTHING])
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    turn = _sections.turn_count_of(document)
    changes: list[StateChange] = []
    lines: list[str] = []
    rolls: list[dict[str, Any]] = []
    terms = _terms(simulation)
    bonus = sum(int(row["value"]) for row in terms)
    for place in hidden:
        natural = roll_d20("", first=rng_for(seed, turn, "explore", stable_sub_index(place["id"])).randint(1, 20)).natural
        if natural + bonus >= place["difficulty"]:
            told = f"You find the way to {place['name']}."  # a place, never a thing in the hand
            changes.append(site_found(simulation, place["id"], told))
            lines.append(told)
            rolls.append(die(f"Search · {place['name']}", natural, bonus=bonus, against=place["difficulty"],
                             result="success", terms=terms))
    return Explored(changes=changes, lines=lines or [NOTHING],
                    rolls=tuple(rolls))


HUNT_DIFFICULTY = 10  # a hunt's search: easier than finding what is hidden, since what lives here moves about
HUNT_MINUTES = 30


@dataclass(frozen=True)
class Hunted:
    """A hunt's outcome: the creature found (its definition id, "" when none), what is told, the time it took (none
    when refused), and its roll as its die shows it."""

    found: str = ""
    lines: list[str] = field(default_factory=list)
    minutes: int = HUNT_MINUTES
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def huntable(simulation: Mapping[str, Any], location_id: str) -> list[str]:
    """The creatures a hunt may find at a place (enemies.md, 2): those that live there, no unique one (it is met where
    a rule names it), within reach of the hero's danger budget (section 7: ``ecology.within_reach``)."""
    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))
    return sorted(creature_id for creature_id, row in creatures.items()
                  if not is_unique(_d(row)) and lives_at(simulation, _d(row), location_id)
                  and within_reach(simulation, creature_id, location_id))


def hunt(simulation: Mapping[str, Any], creature_ref: str = "", *, turn: int) -> Hunted:
    """The hero hunts where they stand (enemies.md, 15, Q-193): only in the wild, with no fight under way. A seeded
    search (d20 and the hero's best searching skill against ``HUNT_DIFFICULTY``) finds the named creature if it lives
    here, or one of what lives here, drawn by weight (section 3); not found, nothing of it here, or more than the hero
    can face yet, the time passes all the same. The fight is composed of ``found`` alone, lowered to the budget
    (``compose_encounter(among=...)``)."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    here = _here(simulation)
    named = _d(campaign_creature_definition(simulation, creature_ref)) if creature_ref else {}
    if (named and is_unique(named) and _master_of(simulation, here, _s(named.get("definition_id")))
            and not has_rooms(simulation, here) and not master_beaten(simulation, _s(named.get("definition_id")))):
        # its own lair (section 10): there is nothing to search for, and what it is should be the hero's choice to face
        return Hunted(lines=[f"{sentence(the(_s(named.get('name'))))} needs no searching out: this is its lair. "
                             "Go for it, and it will meet you."], minutes=0, refused=True)
    if not is_wild(simulation, here):
        where = "" if not named or is_unique(named) else whereabouts(simulation, named).removeprefix("It ")
        name = the(_s(named.get("name")))
        return Hunted(lines=["There is nothing to hunt here: the world's creatures keep to the wild, where no one lives."
                             + (where and f" {sentence(name)} {does(name, where)}")],
                      minutes=0, refused=True)
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return Hunted(lines=["You are already in a fight."], minutes=0, refused=True)
    if room_encounter(simulation):  # the room's own encounter is met first (section 4)
        return Hunted(lines=["What holds this place is still here: there is no hunting while it stands."],
                      minutes=0, refused=True)
    kind = _s(named.get("definition_id"))
    if creature_ref and not kind:
        return Hunted(lines=["You know of no such creature to hunt."], minutes=0, refused=True)
    if kind and is_unique(named):  # one of a kind is not hunted down at random (section 10)
        return Hunted(lines=[f"{none_of(_s(named.get('name')) or kind, 'to be found by searching')}. It is met in its own "
                             "lair, or where a quest sends you after it."], minutes=0, refused=True)
    candidates = huntable(simulation, here)
    if kind:
        if kind not in candidates and lives_at(simulation, named, here):
            return Hunted(lines=[f"You find the trail of {the(_s(named.get('name')) or kind)}, but it is more than you"
                                 " can face yet."])
        if kind not in candidates:
            where = whereabouts(simulation, named)
            return Hunted(lines=[f"You find no sign of {the(_s(named.get('name')) or kind)} here."
                                 + (where and f" {where}")])
        from app.apps.rpg.rules.combat.meetings import not_met_here, still_wanted

        if still_wanted(simulation, kind) and not not_met_here(simulation, named):
            return Hunted(found=kind)  # a quest sent the hero here after it: met by its card, and so by these words
        candidates = [kind]
    from app.apps.rpg.rules.powers.finding import tracks_here, tracks_terms

    fresh = tracks_here(simulation)  # what a power read here today: the creature found, and a help to finding it
    if fresh in candidates and not kind:
        candidates = [fresh]
    if not candidates:
        return Hunted(lines=["You find no sign of anything to hunt here."])
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    rng = rng_for(seed, turn, "hunt", stable_sub_index(here))
    from app.apps.rpg.rules.nature import animals

    causes = ("scent",) if animals.tracks(simulation) else ()  # the hero's animal has the scent (living-nature.md, 5.4)
    rolled = rolls.d20(f"hunt_scent|{turn}|{here}", causes=causes, first=rng.randint(1, 20))  # its stream's, which goes on below
    natural = rolled.natural
    terms = [*_terms(simulation), *tracks_terms(simulation)]
    bonus = sum(int(row["value"]) for row in terms)
    found = natural + bonus >= HUNT_DIFFICULTY
    shown = die("Hunt", natural, bonus=bonus, against=HUNT_DIFFICULTY, result="success" if found else "failure",
                terms=terms, rolled=rolled, causes=causes)
    if not found:
        what = f"the {_s(named.get('name'))}" if kind else "anything to hunt"
        return Hunted(lines=[f"You search for {what}, but find no fresh sign this time."], rolls=(shown,))
    return Hunted(found=kind or chosen_here(simulation, here, rng, among=candidates), rolls=(shown,))


def _with_site(simulation: Mapping[str, Any], site_id: str, place: Mapping[str, Any] | None,
               kind: str) -> dict[str, Any]:
    """The campaign as the site being built will stand in it: its place among the world's, its kind kept as its
    explored site's (the rules read a site through these)."""
    if place is None and not kind:
        return dict(simulation)
    world = dict(_d(_sections.world_model_of(simulation)))
    world["locations"] = {**_d(world.get("locations")), **({site_id: dict(place)} if place is not None else {})}
    layer = dict(_d(_sections.lore_layer_of(simulation)))
    entries = dict(_d(layer.get("entries")))
    if kind:
        entry = dict(_d(entries.get(site_id)))
        entries[site_id] = {**entry, "play": {**_d(entry.get("play")), "site": {**_d(_d(entry.get("play")).get("site")),
                                                                               "kind": kind}}}
    layer["entries"] = entries
    return {**dict(simulation), "world_model": world, "lore_layer": layer}


def _final_hazard(level: int) -> dict[str, Any]:
    return {"check": "notice", "difficulty": 12 + level, "told": "A last trap guards the way to what lies here.",
            "passed": "You see the trap for what it is, and pass it.", "failed": "The trap springs on you",
            "damage": 3 + level, "final": True}


def _quest_foe(simulation: Mapping[str, Any], site_id: str) -> str:
    """The creature a quest sends the hero to this site to defeat, if any."""
    from app.apps.rpg.rules.combat.meetings import defeats

    quests = [*_l(_d(_sections.quest_state_of(simulation)).get("quests")),
              *_d(_d(_sections.world_model_of(simulation)).get("quests")).values()]
    for quest in map(_d, quests):
        if site_id in {_s(place) for place in _l(quest.get("locations"))}:
            for ref in defeats(quest.get("steps")):
                found = _s(_d(campaign_creature_definition(simulation, ref)).get("definition_id"))
                if found:
                    return found
    return ""


def has_rooms(simulation: Mapping[str, Any], site_id: str) -> bool:
    """Whether a site has rooms of its own (a designed lair), rather than being met as one place."""
    entry = _d(_d(_d(_sections.lore_layer_of(simulation)).get("entries")).get(site_id))
    return bool(_l(_d(_d(entry.get("play")).get("site")).get("rooms")))


def _master_of(simulation: Mapping[str, Any], site_id: str, creature_id: str) -> bool:
    """Whether a creature is its region's master and this site its own lair (enemies.md, 10)."""
    return any(_s(_d(row.get("master")).get("creature")) == creature_id and _s(_d(row.get("master")).get("lair")) == site_id
               for row in map(_d, _d(_d(_sections.world_model_of(simulation)).get("region_play")).values()))


def _as_boss(simulation: Mapping[str, Any], creature_id: str, site_id: str = "") -> dict[str, Any] | None:
    """A creature raised to a site's boss (enemies.md, 7): at the hero's level + 1, within the site's danger band and
    the creature's own levels, lowered a level at a time (not below its lowest) until it fits the site's boss
    allowance; ``None`` if it never does."""
    definition = definitions(simulation).get(creature_id)
    if definition is None:
        return None
    level, band = hero_level(simulation) + 1, band_of(simulation, site_id) if site_id else None
    if band:
        level = max(band[0], min(band[1], level))
    low, high = levels_of(definition)
    allowance = SITE_BOSS_ALLOWANCE * danger_high(simulation)
    for at in range(max(low, min(high, level)), low - 1, -1):
        member = {"definition_id": creature_id, "level": at, "rank": "boss"}
        if member_cost(simulation, member) <= allowance:
            return {**member, "affixes": _boss_affixes(simulation, definition, site_id)}
    return None


def _boss_affixes(simulation: Mapping[str, Any], definition: Mapping[str, Any], site_id: str) -> list[str]:
    """A boss's affix (enemies.md, 8, as built: one), seeded by its site."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    rng = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, 0, "site:boss", stable_sub_index(site_id))
    return rolled_affixes(rng, "boss", definition, material=weapon_material(simulation))


def master_ending(simulation: Mapping[str, Any], site_id: str, definition_id: str,
                  definition: Mapping[str, Any]) -> dict[str, Any]:
    """A region's master in its own lair's last room (enemies.md, 10): at its one level, as a boss, with its affix."""
    return {"encounter": {"members": [{"definition_id": definition_id,
                                       "level": max(1, int(definition.get("level") or 1)), "rank": "boss",
                                       "affixes": _boss_affixes(simulation, definition, site_id)}],
                          "context": "defending"}}


def site_ending(simulation: Mapping[str, Any], site_id: str, *, kind: str, boss_id: str,
                met: list[dict[str, Any]]) -> dict[str, Any]:
    """How a site ends, in its last room (enemies.md, 4): its named boss, if it lives there and fits once raised (a
    region's master in its own lair, always); a quest's foe sent here; the family met most in its rooms (not a
    solitary one), raised to boss if it fits; the strongest that lives there, raised; else a person, for a camp or a
    tower (a band's leader), or a last trap. The room's ``encounter``, or its ``hazard``."""
    from app.apps.rpg.rules.wayside import band_rank

    # A site's end is made once and stays: whatever lives there in any season (living-nature.md, 3.5).
    rows = ecology.definitions(simulation)
    if (boss_id in rows and _master_of(simulation, site_id, boss_id)
            and not ecology.master_beaten(simulation, boss_id)):  # a fallen master is gone (enemies.md, 10)
        return master_ending(simulation, site_id, boss_id, rows[boss_id])
    boss = (_as_boss(simulation, boss_id, site_id)
            if boss_id in rows and ecology.lives_at(simulation, rows[boss_id], site_id, anytime=True) else None)
    if boss:
        return {"encounter": {"members": [boss], "context": "defending"}}
    quest_foe = _quest_foe(simulation, site_id)
    if quest_foe:
        return {"encounter": {"members": [{"definition_id": quest_foe, "rank": "normal",
                                           "level": max(1, int(rows[quest_foe].get("level") or 1))}],
                              "context": "defending"}}
    families: dict[str, int] = {}
    for encounter in met:
        for member in _l(encounter.get("members")):
            definition_id = _s(_d(member).get("definition_id"))
            if definition_id in rows and ecology.group_of(rows[definition_id]) != "solitary":
                families[definition_id] = families.get(definition_id, 0) + 1
    for definition_id, _count in sorted(families.items(), key=lambda pair: (-pair[1], pair[0])):
        boss = _as_boss(simulation, definition_id, site_id)
        if boss:
            return {"encounter": {"members": [boss], "context": "defending"}}
        break
    living = [key for key, row in rows.items()
              if not ecology.is_unique(row) and ecology.lives_at(simulation, row, site_id, anytime=True)]
    for definition_id in sorted(living, key=lambda key: (-ecology.member_cost(
            simulation, {"definition_id": key, "level": int(rows[key].get("level") or 1)}), key)):
        boss = _as_boss(simulation, definition_id, site_id)
        if boss:
            return {"encounter": {"members": [boss], "context": "defending"}}
    level = ecology.hero_level(simulation)
    if kind in {"camp", "tower"}:
        return {"encounter": {"people": [{"name": "Camp Leader" if kind == "camp" else "Tower Warden",
                                          "rank": band_rank(level)}], "context": "defending"}}
    return {"hazard": _final_hazard(level)}


def build_site(simulation: Mapping[str, Any], site_id: str, rooms: Iterable[Mapping[str, Any]], *,
               boss_id: str = "", reward_item_id: str = "", kind: str = "",
               place: Mapping[str, Any] | None = None,
               master: tuple[str, Mapping[str, Any]] | None = None) -> list[dict[str, Any]]:
    """A site's rooms, as code lays them out (enemies.md, 4): the game master's names and descriptions (as many as
    the budget holds, else the plain names), each room the way to the next, each room's encounter composed when the
    site is built from what lives there (``ecology.compose_encounter``), a hazard or nothing where nothing does, and
    the last room its ending (``site_ending``) with its reward. ``place`` and ``kind`` are the site's own, when it
    is being invented. ``master`` is a region's master designed with this, its lair (its definition, not yet in the
    campaign): it ends the site."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    simulation = _with_site(simulation, site_id, place, kind)
    level = hero_level(simulation)
    written = [_d(room) for room in rooms][:SITE_ROOMS.high]
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    rng = rng_for(seed, 0, "site_layout", stable_sub_index(site_id))
    count = max(SITE_ROOMS.low, min(SITE_ROOMS.high, len(written) or rng.randint(SITE_ROOMS.low, SITE_ROOMS.high)))
    built: list[dict[str, Any]] = []
    met: list[dict[str, Any]] = []
    reward = _site_reward(simulation, reward_item_id, level) if reward_item_id else {}
    for index in range(count - 1):
        room = written[index] if index < len(written) else {}
        room_id = f"{site_id}:room-{index + 1}"
        encounter = compose_encounter(simulation, place=site_id, purpose="room", seed_key=room_id)
        hazard = rng.choice(_HAZARDS) if rng.random() < HAZARD_SHARE else None
        if encounter:
            met.append(encounter)
        built.append({"id": room_id, "name": _s(room.get("name"))[:120] or _ROOM_NAMES[index],
                      "description": _s(room.get("description"))[:600], "from": built[-1]["id"] if built else site_id,
                      **({"encounter": encounter} if encounter else {}),
                      **({"hazard": {"check": hazard[0], "difficulty": 10 + level, "told": hazard[1], "passed": hazard[2],
                                     "failed": hazard[3], "damage": 2 + level}} if hazard else {}),
                      "map": room_grid(room_id, rng)})
    last = written[count - 1] if count - 1 < len(written) else {}
    room_id = f"{site_id}:room-{count}"
    ending = (master_ending(simulation, site_id, *master) if master else
              site_ending(simulation, site_id, kind=kind, boss_id=boss_id, met=met))
    built.append({"id": room_id, "name": _s(last.get("name"))[:120] or _ROOM_NAMES[count - 1],
                  "description": _s(last.get("description"))[:600], "from": built[-1]["id"] if built else site_id,
                  **ending, **({"loot_item_id": reward_item_id, "loot": reward} if reward else {}),  # a made unique: none
                  "map": room_grid(room_id, rng)})
    return built


def _site_reward(simulation: Mapping[str, Any], item_id: str, level: int) -> dict[str, Any]:
    """The site's reward as the instance its last room holds, made at the hero's level (gear-and-items.md section 3);
    nothing for a unique already made."""
    row = definition(simulation, item_id)
    if not row or not unmade(simulation, item_id):
        return {}
    return {**instance_row(simulation, row, level=level), "quantity": 1}


def room_grid(room_id: str, rng: Any) -> dict[str, Any]:
    """A room's square grid, laid out by code (EV-10) from the site's seeded stream ``rng``: walls around a floor of a
    size, a pillar or two, the way in at the bottom and the way on at the top. Kept in the room's play data, so a
    campaign replays it."""
    width, height = rng.choice((7, 9)), rng.choice((7, 9))
    rows = [["#" if x in (0, width - 1) or y in (0, height - 1) else "." for x in range(width)] for y in range(height)]
    middle = width // 2
    rows[0][middle] = rows[height - 1][middle] = "."
    for _ in range(rng.randint(0, 2)):
        x, y = rng.randint(2, width - 3), rng.randint(2, height - 3)
        if x != middle:
            rows[y][x] = "#"
    return {"map_id": f"map:{room_id}", "width": width, "height": height, "rows": ["".join(row) for row in rows],
            "arrival": [middle, height - 2]}


def _room(simulation: Mapping[str, Any], location_id: str) -> tuple[str, dict[str, Any]]:
    place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id))
    site_id = _s(place.get("site_id"))
    if not site_id:
        return "", {}
    site = _d(_d(_d(_sections.lore_layer_of(simulation)).get("entries")).get(site_id))
    room = next((_d(row) for row in _l(_d(_d(site.get("play")).get("site")).get("rooms"))
                 if _s(_d(row).get("id")) == location_id), {})
    return site_id, room


def site_room(simulation: Mapping[str, Any], location_id: str) -> tuple[str, dict[str, Any]]:
    """The site a place is a room of, and that room's own row; ("", {}) for a place that is none."""
    return _room(simulation, location_id)


def cleared_room(simulation: Mapping[str, Any], site_id: str, room_id: str) -> bool:
    return bool(_cleared(simulation, site_id, room_id))


def room_loot(simulation: Mapping[str, Any], location_id: str) -> tuple[str, str, frozenset[str]]:
    """The site and room a place is, and its loot's item ids (empty where it is no room or has none): a crypt room's
    loot taken breaks a ``burial_disturbed`` taboo however the room was cleared (belief-and-culture.md, 5.1)."""
    site_id, room = _room(simulation, location_id)
    loot = frozenset({_s(room.get("loot_item_id")), _s(_d(room.get("loot")).get("item_id"))} - {""})
    return site_id, _s(room.get("id")), loot


def _cleared(simulation: Mapping[str, Any], site_id: str, room_id: str) -> str:
    return _s(_d(_d(_d(_sections.exploration_of(simulation)).get("cleared")).get(site_id)).get(room_id))


def _hazard_roll(simulation: Mapping[str, Any], *, turn_key: str) -> tuple[str, dict[str, Any], dict[str, Any]] | None:
    """The hazard of the room the hero is in, not yet met, and its roll as its die shows it (dice.md): d20 and the
    hero's best searching skill against its difficulty, seeded by the campaign, the turn and the room."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    site_id, room = _room(simulation, _here(simulation))
    hazard = _d(room.get("hazard"))
    room_id = _s(room.get("id"))
    if not hazard or _cleared(simulation, site_id, f"{room_id}:hazard"):
        return None
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    natural = roll_d20("", first=rng_for(seed, 0, f"room_hazard:{turn_key}", stable_sub_index(room_id)).randint(1, 20)).natural
    difficulty = int(hazard.get("difficulty") or DEFAULT_DIFFICULTY)
    terms = _terms(simulation)
    bonus = sum(int(row["value"]) for row in terms)
    return site_id, room, die("Hazard", natural, bonus=bonus, against=difficulty,
                              result="success" if natural + bonus >= difficulty else "failure", terms=terms)


def hazard_dice(simulation: Mapping[str, Any], *, turn_key: str) -> tuple[dict[str, Any], ...]:
    """The roll ``room_hazard`` makes here, as its die shows it; none when the room holds no hazard to meet, or one a
    power read (powers.md, 6)."""
    met = _hazard_roll(simulation, turn_key=turn_key)
    return (met[2],) if met and not _expected(simulation, met[1]) else ()


def _expected(simulation: Mapping[str, Any], room: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.powers.finding import danger_read

    return danger_read(simulation, _s(room.get("id")))


def next_danger(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The next danger of the site the hero is in or at the door of: the nearest room, going on from where they stand,
    whose encounter isn't beaten or whose hazard isn't met: its ``id``, ``where`` it is and ``what`` it is; {} when
    there is none."""
    here = _here(simulation)
    site_id = _room(simulation, here)[0] or here
    site = _d(_d(_d(_sections.lore_layer_of(simulation)).get("entries")).get(site_id))
    rooms = [_d(row) for row in _l(_d(_d(site.get("play")).get("site")).get("rooms"))]
    reached, seen = [here], {here}
    for place in reached:  # grows as it is read: the rooms in the order of their distance
        room = next((row for row in rooms if _s(row.get("id")) == place), {})
        what = [*_waiting(simulation, site_id, room, definitions(simulation))]
        if room and _d(room.get("hazard")) and not _cleared(simulation, site_id, f"{place}:hazard"):
            what.append(_s(_d(room["hazard"]).get("told")).rstrip(".") or "a hazard")
        if what:
            return {"id": place, "where": _s(room.get("name")) or "the next room", "what": what}
        onward = [_s(row.get("id")) for row in rooms if _s(row.get("from")) == place and _s(row.get("id")) not in seen]
        reached += onward
        seen.update(onward)
    return {}


def _waiting(simulation: Mapping[str, Any], site_id: str, room: Mapping[str, Any],
             kinds: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """What stands in a room and isn't beaten, by name and number: "2 grey wolves" is "Grey Wolf (2)"."""
    if not room or _cleared(simulation, site_id, _s(room.get("id"))) == "beaten":
        return []
    members = [_s(_d(row).get("definition_id")) for row in _l(_d(room.get("encounter")).get("members"))]
    members = members or [_s(room.get("creature_id"))]
    if any(master_beaten(simulation, member) for member in members if member):
        return []
    named = Counter(_s(_d(kinds.get(member)).get("name")) or member for member in members if member)
    told = ", ".join(name + (f" ({count})" if count > 1 else "") for name, count in named.items())
    return [told] if told else []


def room_hazard(simulation: Mapping[str, Any], *, turn_key: str) -> tuple[list[StateChange], list[str]]:
    """The hazard of the room the hero arrives in, met once (``_hazard_roll``); failed, it hurts."""
    rolled = _hazard_roll(simulation, turn_key=turn_key)
    if rolled is None:
        return [], []
    site_id, room, shown = rolled
    hazard = _d(room.get("hazard"))
    room_id = _s(room.get("id"))
    met: list[StateChange] = [RoomCleared(site_id=site_id, room_id=f"{room_id}:hazard", how="passed")]
    if shown["result"] == "success" or _expected(simulation, room):
        return met, [_s(hazard.get("told")), _s(hazard.get("passed"))]
    # A hazard hurts, but never brings the hero down: the fight that may follow is theirs to have.
    player = _d(_sections.player_state_of(simulation))
    hp = int(player.get("hp") or _d(_d(player.get("resources")).get("hp")).get("current") or 0)
    damage = int(hazard.get("damage") or 3)
    damage = max(0, min(damage, hp - 1)) if hp > 0 else damage
    return [*met, *([HpChanged(delta=-damage)] if damage else [])], [
        _s(hazard.get("told")), f"{_s(hazard.get('failed'))} ({damage} damage)."]


def room_waits(simulation: Mapping[str, Any]) -> bool:
    """Whether the room the hero is in holds what must be met before going on: its encounter, or its hazard."""
    site_id, room = _room(simulation, _here(simulation))
    if not room:
        return False
    hazard = bool(room.get("hazard")) and not _cleared(simulation, site_id, f"{_s(room.get('id'))}:hazard")
    return hazard or bool(room_encounter(simulation))


def room_encounter(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The encounter that stands in the room the hero is in, while it is not beaten (``{}`` when none), marked with
    its ``room`` (the fight it starts is the room's: ``rooms_cleared``). A room built before rooms kept their
    encounter holds one creature, met as one normal at its written level, as it was."""
    site_id, room = _room(simulation, _here(simulation))
    if not room or _cleared(simulation, site_id, _s(room.get("id"))) == "beaten":
        return {}
    if _d(room.get("encounter")):
        encounter = dict(_d(room["encounter"]))
        if any(master_beaten(simulation, _s(_d(member).get("definition_id"))) for member in _l(encounter.get("members"))):
            return {}  # its master fell elsewhere: gone for the campaign (enemies.md, 10)
        return {**encounter, "room": _s(room.get("id"))}
    creature = _s(room.get("creature_id"))
    if not creature:
        return {}
    definition = _d(_d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures")).get(creature))
    return {"members": [{"definition_id": creature, "level": max(1, int(definition.get("level") or 1)), "rank": "normal"}],
            "context": "", "legacy": True, "room": _s(room.get("id"))}


def room_foe(simulation: Mapping[str, Any]) -> str:
    """The first creature that stands in the room the hero is in, while it is not beaten ("" when none)."""
    members = _l(room_encounter(simulation).get("members"))
    return _s(_d(members[0]).get("definition_id")) if members else ""


def _won(change: StateChange) -> bool:
    """A fight won: the fight rule's last blow (its state ended with the foes' side defeated or fled), or its end."""
    if isinstance(change, CombatAdvanced):
        return change.combat_state.get("active") is False and change.combat_state.get("ended_reason") in {
            "enemy_side_defeated", "enemy_fled"}  # beaten, or put to flight: the encounter no longer stands
    return isinstance(change, CombatEnded) and change.outcome == "victory"


def _the_rooms(simulation: Mapping[str, Any], applied: list[StateChange], room_id: str) -> bool:
    """Whether the fight the turn won was the room's own encounter: its state marked with the room. Another fight
    won there (a hunt, a creature named) leaves the room's encounter standing; a fight with no state kept at all (an
    older turn's end) is read as the room's, as it was. A fight already under way when rooms began marking theirs
    carries no mark: won, it leaves the room standing, met again on coming back."""
    states = [change.combat_state for change in applied if isinstance(change, CombatAdvanced)]
    state = _d(states[-1]) if states else _d(_sections.combat_state_of(simulation))
    return not state or _s(state.get("room")) == room_id


def rooms_cleared(simulation: Mapping[str, Any], applied: Iterable[StateChange]) -> list[StateChange]:
    """The rooms the turn cleared: the room's own encounter beaten (``_the_rooms``), or its loot taken."""
    site_id, room = _room(simulation, _here(simulation))
    if not room:
        return []
    room_id = _s(room.get("id"))
    applied = list(applied)
    cleared: list[StateChange] = []
    if (_cleared(simulation, site_id, room_id) != "beaten" and any(_won(change) for change in applied)
            and _the_rooms(simulation, applied, room_id)):
        cleared.append(RoomCleared(site_id=site_id, room_id=room_id, how="beaten"))
    loot = _s(room.get("loot_item_id"))
    taken = {loot, _s(_d(room.get("loot")).get("item_id"))} - {""}
    if loot and not _cleared(simulation, site_id, room_id) and not cleared and any(
            isinstance(change, ItemPickedUp) and change.item_id in taken for change in applied):
        cleared.append(RoomCleared(site_id=site_id, room_id=room_id, how="looted"))
    return cleared


def site_maps(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The grids of the sites' rooms in the campaign's lore layer (each ``room_grid``), with the room each is for."""
    return [{**_d(room.get("map")), "location_id": _s(room.get("id"))}
            for row in _d(_d(_sections.lore_layer_of(simulation)).get("entries")).values()
            for room in map(_d, _l(_d(_d(_d(row).get("play")).get("site")).get("rooms"))) if _d(room.get("map"))]


__all__ = ["DEFAULT_DIFFICULTY", "HUNT_DIFFICULTY", "Explored", "Hunted", "build_site", "cleared_room", "explore", "has_rooms", "hidden_here",
           "hunt",
           "huntable", "master_ending", "room_encounter", "room_foe", "room_grid", "room_waits", "site_ending",
           "room_hazard", "rooms_cleared", "site_found", "site_maps", "site_room"]

"""A fight opens (docs/rpg/design/combat.md, encounters.md, enemies.md): who is in it, who acts first, and what going for
somebody costs the hero before a blow is struck. Pure.

``opened`` answers with the fight as it stands before anybody acts (``Begun``), or with why there is none.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import EcologyAdvanced, RegardChanged, StateChange
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules import rolls, routines
from app.apps.rpg.rules.combat import distance, foe_powers, habits, hero_acts
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.aftermath import already_down
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.combat.command import Command, FightTurn, Opening, refused
from app.apps.rpg.rules.combat.fighters import (
    calling_numbers, companions, hero_hp, hero_parts, in_fight_size, known_person, person_foe, person_here, person_in_fight,
    stances, taking, worn_armor,
)
from app.apps.rpg.rules.combat.meetings import encounter_foe, named_encounter, not_met_here, still_wanted
from app.apps.rpg.rules.fight_core import build_initiative_order, deterministic_roll
from app.apps.rpg.rules.combat.spoils import seen
from app.apps.rpg.rules.crime.notice import present
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.nature.in_fight import animal_in_fight
from app.apps.rpg.rules.powers.finding import danger_read

SOURCE = "rpg_turn_pipeline_fight_v1"
HUNTING_ODDS = 3  # a hunting creature acts first in the first round on a seeded 1 in 3
# Attacking someone: how far they, and everyone awake who sees it, trust the hero less (combat.md).
ATTACKED_REGARD, WITNESS_REGARD = -40, -15
GOING_FOR = frozenset({"close_in", "charge", "keep_striking"})  # at a foe not yet fought: a blow, which opens the fight


@dataclass
class Begun:
    """A fight as a command of the hero's finds it: one just opened, or the one under way."""

    combat: dict[str, Any]
    regard: list[StateChange] = field(default_factory=list)  # what attacking somebody costs the hero with those who see
    recorded: list[StateChange] = field(default_factory=list)  # the record of the world's creatures (a champion met)
    under_way: bool = False  # it was on before the command
    log_start: int = 0  # where the command's part of the fight's log begins


def opened(simulation: Mapping[str, Any], opening: Opening, command: Command, *, turn_key: str) -> Begun | FightTurn | None:
    """The fight ``command`` opens, before anybody acts; a ``FightTurn`` when it is refused or was a killing of someone
    who had yielded; ``None`` when what it names is neither a creature the world knows nor a person present."""
    from app.apps.rpg.rules.intrigue import hiding

    hidden = hiding.struck(simulation)
    # Opened from hiding, it finds its foes unready: the party comes before any of them, every round of it.
    unready = bool(hidden) and command.action in {"attack", "ability", "throw"} and not (
        opening.started_by_them or opening.surprised or opening.law)
    if keepers := _keepers(simulation, opening.encounter):
        opening = replace(opening, band=keepers)
    begun = (_on_a_band(simulation, opening, command, turn_key=turn_key, unready=unready) if opening.band
             else _on_one(simulation, opening, command, turn_key=turn_key, unready=unready))
    if isinstance(begun, Begun):
        begun.recorded[:0] = hidden or []
    return begun


def _keepers(simulation: Mapping[str, Any], encounter: Mapping[str, Any] | None) -> tuple[dict[str, Any], ...]:
    """The people of a composed encounter: a site's last room's keeper (enemies.md, 4)."""
    here = routines.hero_location(simulation) if _l(_d(encounter).get("people")) else ""
    return tuple(person_in_fight(f"{here}:keeper-{index + 1}", {"name": _s(_d(row).get("name"))}, rank=_s(_d(row).get("rank")))
                 for index, row in enumerate(_l(_d(encounter).get("people"))))


def _on_a_band(simulation: Mapping[str, Any], opening: Opening, command: Command, *, turn_key: str, unready: bool) -> Begun:
    """A band's fight, with those beside the hero (encounters.md)."""
    law, hunters, toll = opening.law, opening.hunters, opening.toll
    room = _s(_d(opening.encounter).get("room"))  # a room's own keepers (rules/exploration.rooms_cleared)
    combat = start(simulation, in_fight_size(opening.band[0]), turn_key=turn_key,
                   confronted=command.action == "confront" and not opening.surprised,
                   others=tuple(in_fight_size(row) for row in opening.band[1:]),
                   allies=tuple(dict(row) for row in opening.allies), toll=toll,
                   left=_d(_d(_sections.combat_state_of(simulation)).get("left")), surprised=opening.surprised,
                   expected=danger_read(simulation, room), unready=unready, comes_for=bool(law or hunters))
    distance.begin(combat, seen_first=opening.seen_first or unready)
    if (opening.fine and toll > 0) or (law and not hunters):
        combat["fine"] = True  # the watch's fine, not a band's toll (a talked-down arrest's half too)
    if law:
        combat["law"] = law  # an arrest: its fine is paid through the law (crime-and-law.md, 9)
    if law and opening.guise:
        combat["guise"] = opening.guise  # the look it is of: its law has no name for it
    if law and not hunters:  # whether the watch will hear the hero out (small offences), and take their coin
        from app.apps.rpg.rules.crime.arrest import can_pay, talkable
        from app.apps.rpg.rules.intrigue.tie import reading

        against = reading(simulation, law, opening.guise) if opening.guise else simulation
        combat["talkable"] = talkable(against, law)
        combat["payable"] = toll > 0 and can_pay(against, law, toll)
    if law and hunters:
        combat["hunters"] = hunters  # bounty hunters for the law's open record (crime-and-law.md, 11)
    if room:
        combat["room"] = room
    return Begun(combat)


def _on_one(simulation: Mapping[str, Any], opening: Opening, command: Command, *, turn_key: str, unready: bool
            ) -> Begun | FightTurn | None:
    """A fight with one foe: a creature the hero names, which comes in the encounter composed for it, a composed
    encounter's, or a person here."""
    from app.apps.rpg.rules.combat import yielded

    encounter, target = opening.encounter, opening.foe or command.target_ref
    if command.action == "attack":  # someone who yielded, named after the fight: finished, as asked (Q-182)
        gave_up = person_here(simulation, target)[0]
        if gave_up and gave_up in yielded.yielded(simulation):
            changes, lines, minutes = yielded.finish(simulation, gave_up, turn_key=turn_key)
            return FightTurn(changes, lines, minutes=minutes, report={"reason": "finished"})
    room = _s(_d(encounter).get("room"))  # a room's own encounter (rules/exploration.rooms_cleared)
    enemy = encounter_foe(simulation, encounter) if encounter else instantiate_campaign_creature(simulation, target)
    if enemy is not None and not encounter:
        refusal = _kept_away(simulation, enemy, turn_key)
        if refusal:
            return refused(refusal)
        named = named_encounter(simulation, enemy, turn_key=turn_key)
        enemy = (encounter_foe(simulation, named) if named else None) or enemy
        room = _s(_d(named).get("room"))
    regard: list[StateChange] = []
    if enemy is None:
        npc_id, person = person_here(simulation, target)
        if not npc_id:
            absent = known_person(simulation, target)
            # someone the world knows, elsewhere at this hour: no blow, and no time passes
            return refused(f"{absent} is not here.") if absent else None
        if npc_id in {_s(row.get("npc_id")) for row in companions(simulation)}:
            return refused(f"You will not turn on {_s(person.get('name')) or npc_id}.")
        enemy = person_foe(npc_id, person)
        regard = [] if opening.started_by_them else _thought_of_it(simulation, npc_id, _s(person.get("name")) or npc_id)
    enemy = in_fight_size(enemy)  # before a boss's kept health is read: it is in the fight's size
    listed = enemy.pop("name_listed", False) is True
    left = _d(_d(_sections.combat_state_of(simulation)).get("left"))
    # A boss's wounds are kept where it stands; an older record, by its kind, is still read for it.
    kept = left.get(_s(enemy.get("left_key")), left.get(_s(enemy.get("definition_id"))))
    if kept is not None:  # a boss left in an earlier fight: as the hero left it, less what it regained
        enemy = {**enemy, "hp": max(1, min(int(enemy.get("max_hp") or 1), int(kept)))}
    combat = start(simulation, enemy, turn_key=turn_key, confronted=command.action == "confront", left=left,
                   expected=danger_read(simulation, room), unready=unready)
    reaches = command.action in {"attack", "ability"} and not hero_acts.shoots(
        simulation, command.ability if command.action == "ability" else None)
    distance.begin(combat, seen_first=opening.seen_first or unready, opened_on=_s(enemy["actor_id"]) if reaches else "")
    if room:
        combat["room"] = room
    if _d(encounter).get("hunted") is True:  # found by a hunt: it may be fed instead (living-nature.md, 5.2)
        combat["hunted"] = True
    return Begun(combat, regard=regard, recorded=_met(simulation, combat, enemy, listed=listed))


def _kept_away(simulation: Mapping[str, Any], enemy: Mapping[str, Any], turn_key: str) -> str:
    """Why a creature the hero names isn't met here: a wolf is met in the forest, not in the guild hall nor on the town's
    road; "" when it is."""
    refusal = not_met_here(simulation, enemy)
    if _s(enemy.get("kind")) != "person":
        kind = _s(enemy.get("definition_id"))
        if not still_wanted(simulation, kind):  # a quest for three wolves: the next one is as near as the last
            refusal = refusal or already_down(simulation, kind, turn_key)
    return refusal


def _thought_of_it(simulation: Mapping[str, Any], npc_id: str, name: str) -> list[StateChange]:
    """What the hero going for a person costs them: with that person, and with everyone awake who sees it."""
    from app.apps.rpg.rules.combat.yielded import left_standing

    people = people_of(simulation)
    asleep = present(simulation).sleepers  # they saw nothing of it (conduct-and-character.md, step 1b)
    party = {_s(row.get("npc_id")) for row in companions(simulation)}
    return [RegardChanged(npc_id=npc_id, name=name, delta=ATTACKED_REGARD, reason="attacked",
                          danger=npc_id in left_standing(simulation)),
            *(RegardChanged(npc_id=other, name=_s(_d(people.get(other)).get("name")) or other, delta=WITNESS_REGARD,
                            reason="saw_an_attack")
              for other in routines.present_now(simulation)[1]
              if other != npc_id and other in people and other not in asleep and other not in party)]


def _met(simulation: Mapping[str, Any], combat: Mapping[str, Any], enemy: Mapping[str, Any], *, listed: bool
         ) -> list[StateChange]:
    """The record of the creature met: the bestiary's (enemies.md, 13b), and a champion's, its name used (8)."""
    kind, recorded = _s(enemy.get("definition_id")), []
    if _s(enemy.get("side")) == "enemy" and _s(enemy.get("kind")) != "person":
        recorded.append(EcologyAdvanced(bestiary={kind: seen(simulation, enemy)}))
    if _s(enemy.get("rank")) == "champion":
        recorded.append(EcologyAdvanced(
            last_champion={"definition_id": kind, "name": _s(enemy.get("name")),
                           "encounter_id": _s(combat.get("encounter_id"))},
            definition_id=kind if listed else "", name_used=_s(enemy.get("name")) if listed else ""))
    return recorded


def start(simulation: Mapping[str, Any], enemy: dict[str, Any], *, turn_key: str, confronted: bool = False,
          left: Mapping[str, Any] | None = None, others: tuple[dict[str, Any], ...] = (),
          allies: tuple[dict[str, Any], ...] = (), toll: int = 0, surprised: bool = False,
          expected: bool = False, unready: bool = False, comes_for: bool = False) -> dict[str, Any]:
    """A fight begins, in its initiative order; a foe that bars the hero's way (``confronted``) waits on them; a boss
    left in an earlier fight comes back as the hero left it, less what it regained (``left``, EV-2). A band comes
    whole (``others`` beside ``enemy``), with those fighting beside the hero (``allies``) and the coin it asks to let
    the hero pass (``toll``, Q-90); ``comes_for``: it is the watch or a hunting faction, come for the hero."""
    hp, max_hp = hero_hp(simulation)
    parts = hero_parts(simulation)  # the same sums the hero's sheet shows (gear-and-items.md section 9)
    participants: dict[str, dict[str, Any]] = {"player": {
        "actor_id": "player", "side": "party", "name": "You", "hp": hp, "max_hp": max_hp,
        **{key: sum(amount for _, amount in parts[part])
           for key, part in (("armor", "armour"), ("defense", "defence"), ("initiative_bonus", "initiative"))},
        **taking(simulation, "player"),
        "status": "active", "status_effects": []}}
    for companion in companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        maximum = int(companion.get("max_hp") or 16)
        calling = calling_numbers(world_view(simulation).person(npc_id).row)
        participants[npc_id] = {
            "actor_id": npc_id, "side": "party", "name": _s(companion.get("name")) or npc_id,
            "hp": int(raw_hp if (raw_hp := companion.get("hp")) is not None else maximum), "max_hp": maximum,
            "armor": max(calling["armor"], worn_armor(companion)),  # party.md, 5: what the hero handed them
            "defense": calling["defense"], "initiative_bonus": calling["initiative_bonus"],
            **taking(simulation, npc_id), "status": "active", "status_effects": [], "member": True}
        if participants[npc_id]["hp"] <= 0:
            participants[npc_id]["status"] = "defeated"  # a companion still down from before sits this one out
    foes = [foe_powers.joined(simulation, row) for row in (enemy, *others)]
    beast = animal_in_fight(simulation)  # the hero's own, after any people beside them (living-nature.md, 5.5)
    for row in (*foes, *allies, *([beast] if beast else [])):
        settled = habits.fitted(row, alone=len(foes) == 1 and row is foes[0], comes_for=comes_for)
        participants[_s(row["actor_id"])] = {**habits.recalled(simulation, settled), "status_effects": []}
    stances(simulation, participants)
    encounter_id = f"enc:{_s(enemy.get('definition_id'))}:{turn_key}"
    order = build_initiative_order(encounter_id=encounter_id, participants=participants)
    # It strikes first in the first round: an ambusher, a swift one, or a hunter on a seeded 1 in 3 (enemies.md, 3
    # and 8); one passing by never does, so the hero may let it pass. The party caught asleep (Q-184): the foes do.
    hunting = _s(enemy.get("context")) == "hunting" and deterministic_roll(
        f"{encounter_id}|hunting", 1, HUNTING_ODDS) == 1
    swift = "swift" in _l(enemy.get("affixes")) and _s(enemy.get("context")) != "passing"
    if unready:  # struck from hiding (stealth-and-intrigue.md, 10): the hero, those beside them, then any foe
        beside = {actor for actor, row in participants.items() if row["side"] == "party" or row.get("animal")}
        order.sort(key=lambda row: 0 if _s(_d(row).get("actor_id")) == "player" else (
            1 if _s(_d(row).get("actor_id")) in beside else 2))
    elif surprised:
        order.sort(key=lambda row: _s(participants.get(_s(_d(row).get("actor_id")), {}).get("side")) != "enemy")
    elif (_s(enemy.get("behaviour")) == "ambushes" or swift or hunting) and not expected:  # a power read it (powers.md, 6)
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != _s(enemy["actor_id"]))
    elif confronted:  # it has not struck: the hero chooses first (fight, break away, slip past, talk)
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != "player")
    return {"active": True, "encounter_id": encounter_id, "round": 1, "turn_index": 0,
            "current_actor_id": _s(_d(order[0]).get("actor_id")) if order else "player",
            "initiative_order": order, "participants": participants, "combat_log": [], "source": SOURCE,
            "foe_health": points.FOE_HEALTH,  # the size of the foes here, and of what is kept of a boss in ``left``
            **({"left": dict(left)} if left else {}), **({"toll": toll} if toll > 0 else {})}


def initiative_dice(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's initiative roll in a fight just begun, as its die shows it, its bonus term by term (dice.md)."""
    row = next((_d(row) for row in _l(combat.get("initiative_order")) if _s(_d(row).get("actor_id")) == "player"), {})
    terms = [rolls.term(source[:1].upper() + source[1:], amount) for source, amount in hero_parts(simulation)["initiative"]]
    return [die("Initiative", int(row.get("roll") or 0), bonus=int(row.get("bonus") or 0),
                terms=terms)] if row.get("roll") else []


__all__ = ["ATTACKED_REGARD", "Begun", "GOING_FOR", "SOURCE", "WITNESS_REGARD", "initiative_dice", "opened", "start"]

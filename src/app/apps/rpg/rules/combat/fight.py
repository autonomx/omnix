"""A fight, as the turn pipeline plays it (RQ-2.6; docs/rpg/design/combat.md, action-points.md): one pure rule, from
the campaign to the changes.

``fight`` reads the campaign (never writes it) and returns what one command of the hero's does: the combat section as it
leaves it, the party's health and wounds, and at the end what the fight earned (the creatures' experience and drops, from
the world's bestiary) or cost (the setback of a lost fight, stakes.md). The hero's turn is several commands, each paid for
in points: what each does is ``hero_acts.py`` and ``ways_out.py``; here the fight opens, the turn ends (when the hero says
so, when an action takes all of it, or when they can afford nothing more) and everyone else acts (``others.py``). The
blows are seeded, so the same campaign and commands fight the same way.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from copy import deepcopy
from dataclasses import dataclass, field as made, replace
from typing import Any, Literal, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    CombatAdvanced,
    CompanionHpChanged,
    CompanionOrdered,
    ConditionsChanged,
    EcologyAdvanced,
    HpChanged,
    GuardSet,
    PhaseEntered,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import held_abilities, rolls, routines
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.combat.exchange_lines import each, exchange, fighter_name, summed
from app.apps.rpg.rules.combat.spoils import beaten, learned, seen, spoils
from app.apps.rpg.rules.powers import harm as harms
from app.apps.rpg.rules.powers.finding import danger_read
from app.apps.rpg.rules.combat.runtime_core import (
    build_initiative_order,
    current_actor_id,
    deterministic_roll,
    living_enemy_ids,
    participant,
)
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat import (
    companion_powers, distance, fight_perks, foe_powers, going_nowhere, habits, hero_acts, hero_leaves, hero_turn, leftovers, points, quickened,
    shots, ways_out,
)
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.aftermath import (
    MINUTES_PER_TURN,
    already_down,
    closed,
    come_round,
    defeat,
    downed,
    lasting,
    sickened,
    taken_in,
)
from app.apps.rpg.rules.combat.blows import WEAKNESS_DAMAGE
from app.apps.rpg.rules.combat.fighters import (
    blow_price,
    calling_numbers,
    companions,
    conditions_of,
    hero_hp,
    hero_parts,
    in_fight_size,
    power_mends,
    known_person,
    person_foe,
    person_here,
    person_in_fight,
    rearmed,
    skills_of,
    stances,
    taking,
    worn_armor,
)
from app.apps.rpg.rules.combat.hero_acts import Scene
from app.apps.rpg.rules.combat.meetings import encounter_foe, named_encounter, not_met_here, still_wanted
from app.apps.rpg.rules.combat.others import advance, placed_as, until_hero
from app.apps.rpg.rules.crime.notice import present
from app.apps.rpg.rules.nature import winning
from app.apps.rpg.rules.nature.in_fight import animal_in_fight, as_it_stands, came_of_it
from app.apps.rpg.rules.outcome import RuleOutcome

SOURCE = "rpg_turn_pipeline_fight_v1"
HUNTING_ODDS = 3  # a hunting creature acts first in the first round on a seeded 1 in 3
# Attacking someone: how far they, and everyone awake who sees it, trust the hero less (combat.md).
ATTACKED_REGARD, WITNESS_REGARD = -40, -15
FOUGHT_BESIDE_REGARD = 2  # a fight won together: each companion still standing trusts the hero more
# defend, end_turn: the turn ends with what is left of it as defence (aimed at one of the party, defend guards them);
# throw: a bomb at a foe; reload: the weapon in hand filled from the pack (ammunition.md).
# pass: points spent on something else (a potion, another weapon); ability: one of the hero's, its effect given;
# confront: a foe comes at the hero (the road's danger), and the fight stands at the hero's turn;
# sneak, parley: before blows are traded, slipping past or talking it down (encounters.md)
# pay: a hostile band's toll paid before blows are traded (encounters.md, Q-90).
# handle: food held out to a beast before blows are traded, to win it (living-nature.md, 5.2)
Action = Literal["attack", "keep_striking", "flee", "defend", "end_turn", "ability", "pass", "confront", "sneak", "parley",
                 "pay", "close_in", "charge", "fall_back", "step", "step_clear", "go_quietly", "bribe",
                 "ask_hearing", "throw", "reload", "handle"]
_ONLY_IN_A_FIGHT = {"flee": "flee from", "fall_back": "fall back from", "step_clear": "step clear of",
                    "step": "move in", "defend": "guard against", "end_turn": "guard against", "sneak": "guard against",
                    "parley": "guard against", "pass": "act in"}

BLOW_PRACTICE = 5  # a blow landed is practice in its skill, once a turn; a turn held back, in defense (ability-trees.md)


@dataclass(frozen=True)
class FightTurn(RuleOutcome):
    """What a command came to. ``lines`` is what is told: of this command while the hero's turn goes on, of the whole turn
    once it is over."""

    minutes: int = MINUTES_PER_TURN
    ended: str = ""  # victory, defeat, fled, or "" while the fight goes on
    report: dict[str, Any] = made(default_factory=dict)  # the command's blows, as the play screen and logs read them
    open: bool = False  # the hero's turn goes on: no minute has passed, and no one is told yet
    path: tuple[tuple[int, int], ...] = ()  # the hero's way over the map, from where they stood
    asks: tuple[str, ...] = ()  # refused, to ask first: the foes that would strike as the hero leaves them
    word: str = ""  # said beside the telling, never in it: that the fight is going nowhere (``going_nowhere.py``)
    catching: tuple[str, ...] = ()  # refused, to ask first: those of their own side an area would catch


# -- the fight opens ----------------------------------------------------------------------------------------------------


def _start(simulation: Mapping[str, Any], enemy: dict[str, Any], *, turn_key: str, confronted: bool = False,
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
        calling = calling_numbers(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)))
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


def _initiative_dice(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's initiative roll in a fight just begun, as its die shows it, its bonus term by term (dice.md)."""
    row = next((_d(row) for row in _l(combat.get("initiative_order")) if _s(_d(row).get("actor_id")) == "player"), {})
    terms = [rolls.term(source[:1].upper() + source[1:], amount) for source, amount in hero_parts(simulation)["initiative"]]
    return [die("Initiative", int(row.get("roll") or 0), bonus=int(row.get("bonus") or 0),
                terms=terms)] if row.get("roll") else []


def _party_as_it_stands(simulation: Mapping[str, Any], combat: dict[str, Any]) -> dict[str, Any]:
    """The party's health is the party's: what healed or hurt them between blows (a potion) holds in the fight. A
    member who left the party since the last blow (a deed they would not stand, their bond, heartbreak) is out of
    it: they fight no more, for the hero or anyone."""
    hero = participant(combat, "player")
    if hero:
        hero["hp"] = min(int(hero.get("max_hp") or 0) or hero_hp(simulation)[1], hero_hp(simulation)[0])
        if hero["hp"] > 0 and _s(hero.get("status")) == "defeated":  # healed since they fell: on their feet
            hero["status"] = "active"
    travelling = {_s(row.get("npc_id")) for row in companions(simulation)}
    for actor_id, row in _d(combat.get("participants")).items():
        if _d(row).get("member") is True and actor_id not in travelling and _s(_d(row).get("status")) == "active":
            row["status"] = "left"
    for companion in companions(simulation):
        row = participant(combat, _s(companion.get("npc_id")))
        if row and companion.get("hp") is not None:
            row["hp"] = min(int(row.get("max_hp") or companion["hp"]), int(companion["hp"]))
    as_it_stands(simulation, _d(combat.get("participants")))
    return combat


# -- the command -------------------------------------------------------------------------------------------------------


def fight(simulation: Mapping[str, Any], *, action: Action, target_ref: str = "", turn_key: str = "",
          ability: FightEffect | None = None, ability_name: str = "", cost: int = points.USE_ITEM, thing: str = "",
          a_turn: int = 0, to: tuple[int, int] | None = None, turned: str = "", confirmed: Sequence[str] = (),
          costs: Callable[[Mapping[str, Any]], Sequence[int]] | None = None, field: Any = None, said: Sequence[str] = (),
          parley: Literal["persuade", "deceive", "intimidate"] = "persuade", weakness: str = "", blows: int = 0,
          band: tuple[dict[str, Any], ...] = (), allies: tuple[dict[str, Any], ...] = (),
          toll: int = 0, started_by_them: bool = False, fine: bool = False, surprised: bool = False,
          seen_first: bool = False, quickens: bool = False, rearms: bool = False, harm: Mapping[str, int] | None = None,
          encounter: Mapping[str, Any] | None = None, law: str = "", hunters: str = "",
          settled: Sequence[str] = (), guise: str = "") -> FightTurn | None:
    """One command of the hero's in a fight, or its opening; ``None`` when the target is neither a creature the world
    knows nor a person present (the older path's).

    ``parley`` is how the hero talks a foe down; ``weakness`` the foe's weakness a blow tries (EV-2);
    ``blows`` how many the hero said, of those the points pay for. An ``ability``
    costs ``cost`` points, and so does something used or taken in hand (``pass``: ``thing`` names it, and ``a_turn`` how
    often a turn holds it). ``costs``: what else the hero could do, in points, as the session knows it: asked once the
    command is done, of the campaign as it leaves it, so that a turn with nothing left in it ends by itself. ``said``: what the action did outside the fight (a
    potion drunk), told before the rest; ``quickens``: it took something that quickens the hero, from their next turn;
    ``rearms``: it changed what is in their hands. ``harm`` is a thrown bomb's damage, ``thing`` its name.

    ``field`` is the hero's map (``world/tactical_field.TacticalField``) when the fight is on one: ``step`` walks to a
    square (``to``), a power is aimed at one (``turned``: which way a barrier runs from it), and a way that leaves foes who would strike is refused, to be asked first, unless those foes are
    ``confirmed`` (edge-reactions-and-sustain.md, 3.5).

    A wayside encounter's fight (encounters.md) starts with its ``band`` of foes (their rows, as ``person_in_fight``
    makes them), those who fight beside the hero (``allies``) and the ``toll`` the band asks; ``pay`` pays it before
    blows are traded. A threat that went wrong (real-people.md, 4, Q-137) opens a fight two ways: a person who attacks,
    confronting the hero (``started_by_them``: none of the cost of the hero attacking them, which is the hero's alone),
    and the place's watch, called as a band whose toll is a ``fine`` (paid as a fine, and said so). An arrest
    (crime-and-law.md, 9) is such a band of a ``law``: its fine is paid through the law, the watch is talked down only
    from offences of severity 2 or less, and breaking away or fighting it is ``resisting``, one charge a fight. One of a
    ``guise`` reads what the law has against whoever wears that look (stealth-and-intrigue.md, 8.1).

    An ``encounter`` a rule composed (a road's, a room's, a hunt's: enemies.md 15) starts the fight with its creature
    and what it is doing, or its people; a creature the hero names comes in the encounter composed for it. A party that
    saw the foe first (``seen_first``) starts with no one beside them. A fight the hero opens from hiding finds its foes
    unready: the party comes before any of them, every round of it.

    Whoever yielded in the last fight and is still unsettled is let go as this one opens, since its record is written
    over the last one's (``yielded.left_over``); ``settled`` names those the same answer has settled already."""
    from app.apps.rpg.rules.combat import yielded as gave_up_in
    from app.apps.rpg.rules.intrigue import hiding

    existing = _d(_sections.combat_state_of(simulation))
    fighting = existing.get("active") is True
    conditions = conditions_of(simulation)
    regard: list[StateChange] = []
    recorded: list[StateChange] = []  # the record of the world's creatures (a champion met)
    log_start = len(_l(existing.get("combat_log"))) if fighting else 0
    refusal = _not_now(simulation, existing, action, target_ref)
    if refusal:
        return _refused(refusal)
    if not fighting and encounter and _l(encounter.get("people")):  # a site's last room's keeper (enemies.md, 4)
        here = routines.hero_location(simulation)
        band = tuple(person_in_fight(f"{here}:keeper-{index + 1}", {"name": _s(_d(row).get("name"))},
                                     rank=_s(_d(row).get("rank"))) for index, row in enumerate(_l(encounter["people"])))
    if not fighting and action in {"close_in", "charge", "keep_striking"}:
        action = "attack"  # going for a foe not yet fought opens the fight on it
    shoots = hero_acts.shoots(simulation, ability if action == "ability" else None)
    unready = False
    if not fighting and (hidden := hiding.struck(simulation)):
        recorded.extend(hidden)
        unready = action in {"attack", "ability", "throw"} and not (started_by_them or surprised or law)
    reason = "combat_started"
    if not fighting and band:  # a wayside encounter's band, with those beside the hero (encounters.md)
        room_of = _s(_d(encounter).get("room"))  # a room's own keepers (rules/exploration.rooms_cleared)
        combat = _start(simulation, in_fight_size(band[0]), turn_key=turn_key, confronted=action == "confront" and not surprised,
                        others=tuple(in_fight_size(row) for row in band[1:]), allies=tuple(dict(row) for row in allies),
                        toll=toll, left=_d(existing.get("left")), surprised=surprised, expected=danger_read(simulation, room_of),
                        unready=unready, comes_for=bool(law or hunters))
        distance.begin(combat, seen_first=seen_first or unready)
        if (fine and toll > 0) or (law and not hunters):
            combat["fine"] = True  # the watch's fine, not a band's toll (a talked-down arrest's half too)
        if law:
            combat["law"] = law  # an arrest: its fine is paid through the law (crime-and-law.md, 9)
        if law and guise:
            combat["guise"] = guise  # the look it is of: its law has no name for it
        if law and not hunters:  # whether the watch will hear the hero out (small offences), and take their coin
            from app.apps.rpg.rules.crime.arrest import can_pay, talkable

            from app.apps.rpg.rules.intrigue.tie import reading

            against = reading(simulation, law, guise) if guise else simulation
            combat["talkable"] = talkable(against, law)
            combat["payable"] = toll > 0 and can_pay(against, law, toll)
        if law and hunters:
            combat["hunters"] = hunters  # bounty hunters for the law's open record (crime-and-law.md, 11)
        if room_of:
            combat["room"] = room_of
    elif not fighting:
        if action == "attack":  # someone who yielded, named after the fight: finished, as asked (Q-182)
            gave_up = person_here(simulation, target_ref)[0]
            if gave_up and gave_up in gave_up_in.yielded(simulation):
                changes, lines, minutes = gave_up_in.finish(simulation, gave_up, turn_key=turn_key)
                return FightTurn(changes, lines, minutes=minutes, report={"reason": "finished"})
        room_of = _s(_d(encounter).get("room"))  # a room's own encounter (rules/exploration.rooms_cleared)
        enemy = encounter_foe(simulation, encounter) if encounter else instantiate_campaign_creature(simulation, target_ref)
        refusal = not_met_here(simulation, enemy) if enemy is not None and not encounter else ""
        if enemy is not None and not encounter and _s(enemy.get("kind")) != "person":
            kind = _s(enemy.get("definition_id"))
            if not still_wanted(simulation, kind):  # a quest for three wolves: the next one is as near as the last
                refusal = refusal or already_down(simulation, kind, turn_key)
        if refusal:  # a wolf is met in the forest, not in the guild hall nor on the town's road
            return _refused(refusal)
        if enemy is not None and not encounter:
            named = named_encounter(simulation, enemy, turn_key=turn_key)
            enemy = (encounter_foe(simulation, named) if named else None) or enemy
            room_of = _s(_d(named).get("room"))
        if enemy is None:
            npc_id, person = person_here(simulation, target_ref)
            if not npc_id:
                absent = known_person(simulation, target_ref)
                if absent:  # someone the world knows, elsewhere at this hour: no blow, and no time passes
                    return _refused(f"{absent} is not here.")
                return None
            name = _s(person.get("name")) or npc_id
            if npc_id in {_s(row.get("npc_id")) for row in companions(simulation)}:
                return _refused(f"You will not turn on {name}.")
            enemy = person_foe(npc_id, person)
            people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
            regard = [] if started_by_them else [RegardChanged(npc_id=npc_id, name=name, delta=ATTACKED_REGARD, reason="attacked",
                                                                 danger=npc_id in gave_up_in.left_standing(simulation))]
            asleep = present(simulation).sleepers  # they saw nothing of it (conduct-and-character.md, step 1b)
            regard += [RegardChanged(npc_id=other, name=_s(_d(people.get(other)).get("name")) or other,
                                     delta=WITNESS_REGARD, reason="saw_an_attack")
                       for other in routines.present_now(simulation)[1]
                       if not started_by_them and other != npc_id and other in people and other not in asleep and other not in {
                           _s(row.get("npc_id")) for row in companions(simulation)}]
        enemy = in_fight_size(enemy)  # before a boss's kept health is read: it is in the fight's size
        listed = enemy.pop("name_listed", False) is True
        left = _d(existing.get("left"))
        # A boss's wounds are kept where it stands; an older record, by its kind, is still read for it.
        kept = left.get(_s(enemy.get("left_key")), left.get(_s(enemy.get("definition_id"))))
        if kept is not None:  # a boss left in an earlier fight: as the hero left it, less what it regained
            enemy = {**enemy, "hp": max(1, min(int(enemy.get("max_hp") or 1), int(kept)))}
        combat = _start(simulation, enemy, turn_key=turn_key, confronted=action == "confront", left=left,
                        expected=danger_read(simulation, room_of), unready=unready)
        distance.begin(combat, seen_first=seen_first or unready,
                       opened_on=_s(enemy["actor_id"]) if action in {"attack", "ability"} and not shoots else "")
        if room_of:
            combat["room"] = room_of
        if _d(encounter).get("hunted") is True:  # found by a hunt: it may be fed instead (living-nature.md, 5.2)
            combat["hunted"] = True
        if _s(enemy.get("side")) == "enemy" and _s(enemy.get("kind")) != "person":  # the bestiary (enemies.md, 13b)
            recorded.append(EcologyAdvanced(bestiary={_s(enemy.get("definition_id")): seen(simulation, enemy)}))
        if _s(enemy.get("rank")) == "champion":  # the record of the champion met, and its name used (enemies.md, 8)
            recorded.append(EcologyAdvanced(
                last_champion={"definition_id": _s(enemy.get("definition_id")), "name": _s(enemy.get("name")),
                               "encounter_id": _s(combat.get("encounter_id"))},
                definition_id=_s(enemy.get("definition_id")) if listed else "",
                name_used=_s(enemy.get("name")) if listed else ""))
    else:
        combat = _party_as_it_stands(simulation, deepcopy(existing))
        stances(simulation, _d(combat.get("participants")), encounter=_s(combat.get("encounter_id")),
                on_grid=distance.on_the_grid(combat))
        if rearms:
            rearmed(simulation, combat)
        reason = ""
    undone: list[dict[str, Any]] = []
    left: list[str] = []
    if field is None and distance.on_the_grid(combat):
        left = leftovers.left_behind(combat)
        distance.leave_the_grid(combat)  # the map can't be had: from here on it is fought in text
        undone = foe_powers.scattered(combat)
    scene = Scene(simulation=simulation, combat=combat, conditions=conditions, turn_key=turn_key, ground=field,
                  opening=not fighting, confirmed=tuple(confirmed), said=[*left, *said], report={
                      "earlier_turns": undone, "other_turns": [], "parting_blows": [], "foe_ids": [],
                      **({"reason": reason} if reason else {})},
                  # The hero's rolls, as their dice show them (dice.md): initiative as the fight begins, then the action's.
                  rolls=[] if fighting else _initiative_dice(simulation, combat))
    _joined(scene)
    held_abilities.enter(simulation, combat, used=ability_name if action == "ability" else "")
    quickened.enter(simulation, combat, taken=quickens)
    fight_perks.enter(simulation, combat)
    hero = participant(combat, "player")
    if current_actor_id(combat) != "player" or not hero_turn.record(combat) or not distance.in_the_fight(hero):
        # those who act before the hero's turn, and over a hero who is down everyone, to the fight's end
        before, scene.ended = until_hero(simulation, combat, conditions, ground=scene.ground if scene.on_map else None)
        scene.report["earlier_turns"] += before
        _reactions(scene, before)
        _carried(scene)
        _settled(scene)
    guards: list[StateChange] = []
    word = ""
    if not scene.ended:
        going_nowhere.began(combat)
        if action == "keep_striking" and hero_acts.none_left(scene, target_ref):
            action = "end_turn"  # and only that: they never strike and then lose the turn (Q-1083)
            scene.said.append("You have no points left for another blow, so your turn ends.")
        refused = _acts(scene, action, target_ref=target_ref, ability=ability, ability_name=ability_name, parley=parley,
                        weakness=weakness, blows=blows, cost=cost, thing=thing, a_turn=a_turn, to=to, turned=turned,
                        guards=guards, harm=harm)
        if refused:
            return FightTurn([], [refused], refused=True, minutes=0, asks=scene.asks, catching=scene.catching)
    if not scene.ended and action != "confront" and not scene.over:  # brought down as they walked, the hero's turn is over
        scene.over = not distance.in_the_fight(participant(combat, "player")) or _ends_by_itself(scene, costs)
    still_open = not scene.ended and not scene.over
    if not still_open and not scene.ended:
        _joined(scene, leaving=True)
    kept = _l(hero_turn.record(combat).get("told"))
    turn = {} if still_open else hero_turn.end(combat)
    if not still_open and not scene.ended:  # everyone else, each with a turn of their own
        begun: list[dict[str, Any]] = []
        scene.ended = advance(scene.simulation, combat, begun, ground=scene.ground if scene.on_map else None)
        if not scene.ended:
            others, scene.ended = until_hero(scene.simulation, combat, conditions,
                                             ground=scene.ground if scene.on_map else None)
            begun += others
        _carried(scene)
        _settled(scene)
        scene.report["other_turns"] = begun
    scene.read()  # whoever fell gives up their square
    if not still_open and not scene.ended:  # the hero's next turn begins
        going_nowhere.began(combat)
        word = going_nowhere.said(scene.simulation, combat)
    if scene.ended == "fled":  # broken away from, or carried off: a boss is kept as it was left
        ways_out.left_behind(combat, living_enemy_ids(combat))
    if scene.ended:
        closed(simulation, combat, turn_key)
    told = _told(scene, action, turn, kept, still_open=still_open, log_start=log_start, regard=regard, recorded=recorded,
                 guards=guards, fighting=fighting)
    told = replace(told, word=word) if word else told
    if fighting:
        return told
    let, lines = gave_up_in.left_over(simulation, but=[*settled, *_struck(regard)])  # before the record is written over
    return replace(told, changes=[*let, *told.changes], lines=[*lines, *told.lines]) if let else told


def _carried(scene: Scene) -> None:
    """The hero stands where the others' blows have pushed them, which is part of their way (fight-tactics.md, 12)."""
    if scene.ground is not None:
        scene.ground = scene.ground.carried()


def _struck(regard: Sequence[StateChange]) -> list[str]:
    """Whom the hero opened this fight on, a person of the world: no one in a fight the other side started."""
    return [change.npc_id for change in regard if isinstance(change, RegardChanged) and change.reason == "attacked"]


def _woken(simulation: Mapping[str, Any], offences: Sequence[StateChange], regard: Sequence[StateChange]
           ) -> list[StateChange]:
    """What those an attack woke think of the hero, where a law made a crime of it: they saw it as anyone awake did
    (``noticing.onlookers``; ``yielded.finish`` does the same for a killing)."""
    from app.apps.rpg.rules.noticing import deciders

    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    told = {change.npc_id for change in regard if isinstance(change, RegardChanged)}
    saw = {npc_id for act in offences if isinstance(act, ActCommitted) and act.kind == "assault" for npc_id in deciders(act)}
    return [RegardChanged(npc_id=npc_id, name=_s(_d(people.get(npc_id)).get("name")) or npc_id, delta=WITNESS_REGARD,
                          reason="saw_an_attack") for npc_id in sorted(saw - told) if npc_id in people]


def _refused(line: str) -> FightTurn:
    return FightTurn([], [line], refused=True, minutes=0)


def _not_now(simulation: Mapping[str, Any], existing: Mapping[str, Any], action: str, target_ref: str) -> str:
    """Why an action is out of place as things stand, before anyone moves; "" when it isn't."""
    if existing.get("active") is not True:
        if action == "pay":
            return "No one here asks a toll."
        if action in {"go_quietly", "bribe", "ask_hearing"}:
            return "There is no arrest here."
        if action == "handle":
            return "There is no beast here to win over."
        if action == "reload":
            return "What you carry is loaded: you see to that between fights."
        return f"There is no fight to {_ONLY_IN_A_FIGHT[action]}." if action in _ONLY_IN_A_FIGHT else ""
    if action in {"sneak", "parley", "pay"} and ways_out.blooded(existing):
        return ("Blows have been traded: there is no slipping away or talking now. Strike, break away, or use something "
                "you carry.")
    if action == "handle" and ways_out.blooded(existing):
        return "Blows have been traded: it will take nothing from your hand now."
    if action == "pay":
        return ways_out.can_pay(simulation, existing)
    if action in {"go_quietly", "bribe", "ask_hearing"} and not _s(existing.get("law")):
        return "There is no arrest here."
    whole = action in {"sneak", "parley", "go_quietly", "bribe", "ask_hearing", "handle"} or (
        action == "defend" and bool(hero_acts.ally_named(existing, target_ref)))
    return hero_acts.WHOLE_TURN if whole and hero_turn.acted(existing) else ""


def _acts(scene: Scene, action: str, *, target_ref: str, ability: FightEffect | None, ability_name: str, parley: str,
          weakness: str, blows: int, cost: int, thing: str, a_turn: int, to: tuple[int, int] | None, turned: str,
          guards: list[StateChange], harm: Mapping[str, int] | None) -> str:
    """The hero's action, applied and paid for; why it can't be done, or ""."""
    combat = scene.combat
    if action == "confront":
        scene.report["reason"] = "combat_confronted"  # the hero's turn is next: fight, break away, slip past, talk
        return ""
    if action in {"attack", "keep_striking"}:
        return hero_acts.attack(scene, target_ref, weakness=weakness, keep=action == "keep_striking" or blows > 1,
                                blows=blows)
    if action == "charge":
        return hero_acts.charge(scene, target_ref, weakness=weakness)
    if action == "throw":
        return hero_acts.throw(scene, target_ref, harm or {}, name=thing, price=cost, a_turn=a_turn)
    if action == "reload":
        return hero_acts.reload(scene)
    if action == "close_in":
        return hero_acts.close_in(scene, target_ref)
    if action == "step":
        return hero_acts.step(scene, to)
    if action in {"fall_back", "step_clear"}:
        return hero_acts.get_clear(scene, to=to, party=action == "fall_back")
    if action == "ability" and ability and ability.only_leaves:
        return hero_leaves.lays(scene, target_ref, ability, name=ability_name, price=cost, to=to, turned=turned)
    if action == "ability":
        refusal = hero_acts.ability(scene, target_ref, ability or FightEffect(), name=ability_name, price=cost, to=to)
        foe = participant(combat, _s(scene.report.get("aimed_at")))
        weak = [_s(_d(row).get("trigger_tag")) for row in _l(foe.get("vulnerabilities")) if _s(_d(row).get("trigger_tag"))]
        weak += harms.weaknesses(foe)
        if not refusal and ability and ability.reveals == "weakness" and weak and _s(foe.get("side")) == "enemy":
            scene.said.append(f"You know this kind of foe: its weakness is {weak[0]}.")  # the clue ability (13b)
            scene.changes.append(EcologyAdvanced(bestiary={_s(foe.get("definition_id")): {"learned": weak[0]}}))
        return refusal
    if action == "pass":
        if thing and a_turn and hero_turn.times(combat, thing) >= a_turn:
            return "A turn holds no more of that: do something else, or end your turn."
        refusal = hero_turn.refusal(combat, cost)
        if not refusal:
            hero_turn.pay(combat, cost)
            if thing:
                hero_turn.count(combat, thing)
            scene.report["reason"] = scene.report.get("reason") or "combat_turn_passed"
        return refusal
    if action in {"defend", "end_turn"}:
        ward = hero_acts.ally_named(combat, target_ref) if action == "defend" else ""
        hero = participant(combat, "player")
        refusal = hero_acts.goes_beside(scene, ward) if ward and scene.on_map else ""
        if refusal:
            return refusal
        if ward:  # guarding another of the party: the hero takes the blows aimed at them (EV-2), for the whole turn
            hero["guards"] = ward
            if scene.on_map:
                participant(combat, ward)["stays_by"] = True  # their next turn (fight-tactics.md, 7)
            hero_turn.pay_whole(combat)
            scene.report.update(reason="combat_guarded", guarded_id=ward)
            guards.append(GuardSet(guard_id="player", guarded_id=ward))
        else:
            if not hero_turn.acted(combat):
                hero.pop("guards", None)
            held = points.unspent(hero_turn.left(combat), hero_turn.most(combat))
            scene.report["reason"] = {2: "combat_defended", 1: "combat_held_back"}.get(held, "combat_turn_ended")
        scene.over = True
        return ""
    if action == "pay":
        return ways_out.pay(scene)
    if action in {"go_quietly", "ask_hearing"}:
        return ways_out.go_quietly(scene, asked=action == "ask_hearing")
    if action == "bribe":
        return ways_out.bribe(scene)
    if action == "handle":
        return ways_out.handle(scene)
    if action in {"sneak", "parley"} and not ways_out.passing(combat):  # a passing creature is let pass
        return ways_out.avoid(scene, "sneak" if action == "sneak" else parley)
    return ways_out.break_away(scene)


def _ends_by_itself(scene: Scene, costs: Callable[[Mapping[str, Any]], Sequence[int]] | None) -> bool:
    """Whether the hero's turn is over without their saying so: nothing they could do now is affordable, or the player
    asked for it ("End my turn for me", action-points.md, 4)."""
    from app.apps.rpg.rules.settings import end_turn

    asked = end_turn(scene.simulation) if scene.struck else "no"
    if asked == "after_a_blow" or (asked == "no_more_blows" and hero_turn.left(scene.combat) < blow_price(scene.simulation)):
        return True
    return not hero_acts.could_still(scene, costs({**scene.simulation, "combat_state": scene.combat}) if costs else ())


def _joined(scene: Scene, *, leaving: bool = False) -> None:
    """Whoever of the fight has no square yet given one, as a command of the hero's begins and as their turn ends
    (fight-tactics.md, 3), and what the squares say read. ``leaving``: with no foe on the map and room for none, the
    fight leaves it for good."""
    if not scene.on_map:
        return
    left = leftovers.left_behind(scene.combat) if leaving else []
    scene.ground.enter(scene.combat, role_of=lambda npc_id: placed_as(scene.simulation, npc_id), leaving=leaving)
    if not distance.on_the_grid(scene.combat):
        scene.said.extend(left)
    scene.read()


def _settled(scene: Scene) -> None:
    """What the companions' powers took in the turns just played, now the command's own and gone from the pack."""
    paid = companion_powers.settled(scene.combat)
    if paid:
        scene.used.extend(paid)
        scene.simulation = shots.tried(scene.simulation, paid)


def _was_being_won(simulation: Mapping[str, Any], combat: dict[str, Any], log_start: int
                   ) -> tuple[list[StateChange], list[str]]:
    """What a blow of the hero's ends: a beast of that kind being fed here (living-nature.md, 5.2)."""
    if not winning.attempt(simulation):
        return [], []
    for row in map(_d, _l(combat.get("combat_log"))[log_start:]):
        if _s(row.get("actor_id")) == "player" and _s(row.get("kind")) in ways_out.BLOWS_STRUCK:
            creature = _s(participant(combat, _s(row.get("target_id"))).get("definition_id"))
            over, lines = winning.struck(simulation, creature, routines.clock(simulation) // 1440)
            if over:
                return over, lines
    return [], []


def _reactions(scene: Scene, turns: list[dict[str, Any]]) -> None:
    """The hero's blows in the turns of others, as their dice show them (dice.md)."""
    for struck in turns:
        scene.rolls.extend(struck.pop("dice", ()))


def _told(scene: Scene, action: str, turn: dict[str, Any], kept: list[Any], *, still_open: bool, log_start: int,
          regard: list[StateChange], recorded: list[StateChange], guards: list[StateChange], fighting: bool
          ) -> FightTurn:
    """What the command comes to: its changes, what is told of it, and what the fight's end brings."""
    from app.apps.rpg.rules.crime.acts import fight_offences

    simulation, combat, conditions, report, ended = scene.simulation, scene.combat, scene.conditions, scene.report, scene.ended
    offences, charged = fight_offences(simulation, combat, action=action, report=report, turn_key=scene.turn_key,
                                       attacked=next(iter(_struck(regard)), ""), fighting=fighting)
    recorded.extend(offences)
    regard = [*regard, *_woken(simulation, offences, regard)]
    changes: list[StateChange] = [*scene.used]  # the shots fired leave the pack first (ammunition.md, 4)
    standing = still_open and action == "confront"  # a foe has come: the minute it took is gone, and it is told
    minutes = 0 if still_open and not standing and hero_turn.acted(combat) else MINUTES_PER_TURN
    if report.get("handled"):  # an hour with a beast, sitting still
        minutes = winning.MINUTES
    unfriended, no_more = _was_being_won(simulation, combat, log_start)
    recorded.extend(unfriended)
    beasts, of_beast = came_of_it(simulation, combat, log_start)
    recorded.extend(beasts)
    won: list[str] = [*no_more, *of_beast]
    after: list[StateChange] = []
    taken_lines: list[str] = []
    down = downed(combat) if ended else set()
    if ended == "victory":  # a boss beaten is left no longer
        left = _d(combat.get("left"))
        for row in _d(combat.get("participants")).values():
            left.pop(_s(_d(row).get("definition_id")), None)
            left.pop(_s(_d(row).get("left_key")), None)
        combat["left"] = left
        after, spoiled, drops = spoils(simulation, combat)
        won += spoiled
        recorded.extend(beaten(simulation, combat, drops))
        # Fought beside them and won (the playtest: a whole campaign together, and Liora's regard moved only when a
        # quest ended).
        after = [*after, *(RegardChanged(npc_id=_s(row.get("npc_id")), name=_s(row.get("name")) or _s(row.get("npc_id")),
                                         delta=FOUGHT_BESIDE_REGARD, reason="fought_beside")
                           for row in companions(simulation)
                           if int(participant(combat, _s(row.get("npc_id"))).get("hp") or 0) > 0)]
    elif ended == "defeat" and _s(combat.get("law")):  # beaten by the watch: the cells, never dead (Q-252)
        after, minutes, taken_lines = taken_in(simulation, combat, conditions, recorded)
    elif ended == "defeat":
        after, minutes = defeat(simulation, combat, conditions)
        minutes = minutes or MINUTES_PER_TURN
    if ended in {"victory", "foe_fled"}:  # the hero holds the field: what was shot and thrown, picked up
        back, told = shots.gathered(simulation, combat)
        after, won = [*after, *back], [*won, *told]
    recorded.extend(learned(combat, log_start, report))
    if shown := habits.noticed(simulation, combat):  # how each kind fights, as the hero has seen it (fight-tactics.md, 15)
        recorded.append(EcologyAdvanced(bestiary=shown))
    came_round, mortal = come_round(simulation, combat, conditions, ended, scene.rolls) if ended else ([], [])
    if ended:
        came_round = [*came_round, *lasting(simulation, combat, conditions, ended, down, mortal)]
        sickened(simulation, combat, conditions, mortal)
    let_slip = held_abilities.leave(simulation, combat, over=combat.get("active") is not True)
    worn_off = quickened.leave(simulation, combat, over=combat.get("active") is not True)
    changes.append(CombatAdvanced(combat_state=combat))
    changes.extend(worn_off)
    changes.extend(let_slip)  # the ability the hero held, when this turn of the fight ended it
    changes.extend(guards)
    changes.extend(recorded)
    changes.extend(PhaseEntered(actor_id=_s(row.get("actor_id")), phase=int(row.get("phase") or 1),
                                told=_s(row.get("told")))
                   for row in _l(combat.get("combat_log"))[log_start:] if _d(row).get("kind") == "phase")
    start_hp, _ = hero_hp(simulation)
    hp_now = int(participant(combat, "player").get("hp") or 0)
    if hp_now != start_hp:
        changes.append(HpChanged(delta=hp_now - start_hp))
    fell_back = report.get("reason") == "combat_fell_back"
    for companion in companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        row = participant(combat, npc_id)
        if row and int(row.get("hp") or 0) != int(raw_hp if (raw_hp := companion.get("hp")) is not None else row.get("max_hp") or 0):
            changes.append(CompanionHpChanged(npc_id=npc_id, hp=max(0, int(row.get("hp") or 0))))
        if _s(companion.get("strike_at")) and not still_open:  # a foe named for their next blow: one turn, now spent (party.md, 3)
            row.pop("strike_at", None) if row else None
            changes.append(CompanionOrdered(npc_id=npc_id, order="strike at", stance="strike"))
        if _d(companion.get("power_order")) and not still_open:  # as is a power they were told to use (powers.md, 8)
            changes.append(_power_order_after(combat, companion, row, lasts=not fell_back))
        if combat.get("active") is not True or fell_back:  # the square they held is given up (fight-tactics.md, 8)
            row.pop("post", None) if row else None
            if _d(companion.get("hold_at")):
                changes.append(CompanionOrdered(npc_id=npc_id, order="hold here", stance="hold"))
    conditions_before = conditions_of(simulation)
    changes.extend(ConditionsChanged(actor_id=actor_id, conditions=tuple(rows))
                   for actor_id, rows in conditions.items() if rows != conditions_before.get(actor_id, []))
    changes.extend(after)
    changes.extend(mortal)  # after the members' health: one who died leaves the party last
    changes.extend(regard)
    changes.extend(scene.changes)
    practised, practice_lines = _practice(simulation, turn)
    changes.extend(practised)
    report["combat_state"] = combat
    for entry in map(_d, _l(combat.get("combat_log"))[log_start:]):  # each nerve test, as its die shows it (dice.md)
        if entry.get("kind") == "nerve":
            scene.rolls.append(die(f"Nerve · {_s(participant(combat, _s(entry.get('actor_id'))).get('name')) or 'a foe'}",
                                   int(entry.get("roll") or 0), bonus=int(entry.get("bonus") or 0),
                                   against=int(entry.get("needed") or 0), against_label="Needed",
                                   result="success" if entry.get("held") else "failure"))
    _reactions(scene, report["other_turns"])
    report["rolls"] = scene.rolls
    entries: list[Any] = [*scene.said]
    if report.get("guarded_id"):
        entries.append(f"You stand guard over {_s(participant(combat, report['guarded_id']).get('name'))}.")
    if report.get("weakness"):  # its weakness, used: told before the rest of the exchange
        used = report["weakness"]
        entries.append(f"The {used['name']} {_WEAKNESS_TOLD[used['effect']]}: {used['weakness']} is its weakness.")
    entries += [*exchange(report, _sections.world_model_of(simulation)), *held_abilities.told(let_slip),
                *([quickened.WEARS_OFF] if worn_off else []), *scene.noted, *came_round, *won,
                *practice_lines, *taken_lines, *charged]
    entries += [f"{fighter_name(combat, _s(_d(row).get('actor_id')), subject=True)} changes: {_s(_d(row).get('told'))}"
                if _s(_d(row).get("told")) else
                f"{fighter_name(combat, _s(_d(row).get('actor_id')), subject=True)} fights on, more fiercely."
                for row in _l(combat.get("combat_log"))[log_start:] if _d(row).get("kind") == "phase"]
    if standing or not still_open:
        lines = summed([*kept, *entries])
    else:
        hero_turn.keep(combat, entries)
        lines = [*each(entries), hero_turn.left_words(combat)]
    report.update(open=still_open, hero_turn=hero_turn.view(combat))
    return FightTurn(changes, lines, minutes=minutes, ended=ended, report=report, open=still_open and not standing,
                     path=tuple(getattr(scene.ground, "walked", ()) or ()))


def _power_order_after(combat: Mapping[str, Any], companion: Mapping[str, Any], row: dict[str, Any], *,
                       lasts: bool) -> CompanionOrdered:
    """What becomes of a power a companion was told to use, once their turn is over: it was for one turn, but on the
    map one that mends stays until they have come to where it reaches, for the one it was for, unless the party has
    fallen back (``lasts``; fight-tactics.md, 8)."""
    npc_id, told, now = _s(companion.get("npc_id")), _d(companion["power_order"]), _d(row.pop("power_order", None))
    power = _s(told.get("power"))
    if (lasts and combat.get("active") is True and now and distance.on_the_grid(combat) and power_mends(companion, power)
            and power not in _l(row.get("powers_used")) and distance.in_the_fight(row)):
        row["power_order"] = now
        return CompanionOrdered(npc_id=npc_id, order="use a power", stance="power", power=power,
                                target=_s(now.get("target")), encounter=_s(combat.get("encounter_id")),
                                round=int(told.get("round") or 0))
    return CompanionOrdered(npc_id=npc_id, order="use a power", stance="power")


_WEAKNESS_TOLD = {"stun": "reels", "held": "is ready for it this time", "damage": "is hurt deeply", "morale": "loses its nerve"}


def _practice(simulation: Mapping[str, Any], turn: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """What the hero's turn was practice in, as it ends (ability-trees.md, Q-44; action-points.md, 7): each skill a blow
    of it landed with, once; a turn with everything held back, each defense skill they have."""
    skills = [_s(skill) for skill in _l(turn.get("landed"))]
    if turn and not turn.get("acted") and int(turn.get("points_left") or 0) >= int(turn.get("max_points") or 1):
        skills = [skill for skill, row in sorted(skills_of(simulation).items()) if _s(_d(row).get("role")) == "defense"]
    changes: list[StateChange] = []
    lines: list[str] = []
    for skill in skills:
        gained, said = progression.practice(simulation, skill, BLOW_PRACTICE)
        changes, lines = [*changes, *gained], [*lines, *said]
    return changes, lines


__all__ = ["ATTACKED_REGARD", "FOUGHT_BESIDE_REGARD", "FightTurn", "MINUTES_PER_TURN", "WEAKNESS_DAMAGE",
           "WITNESS_REGARD", "fight", "hero_parts"]

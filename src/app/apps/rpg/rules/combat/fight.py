"""A fight, as the turn pipeline plays it (RQ-2.6; docs/rpg/design/combat.md): one pure rule, from the campaign
to the changes.

Evolution roadmap EV-2: a creature's weakness, used (the reading names it), stuns it, hurts it more or breaks its nerve;
what it resists blunts a weapon of that material; a boss fights in phases, each entered below a share of its health;
a fight marked ``no_escape`` cannot be broken away from; a boss the hero leaves keeps part of its wounds (it regains its
``recovers`` share); one of the party may guard another and take the blows aimed at them; and a companion ordered to
guard or flank fights so.

``fight`` reads the campaign (never writes it) and returns what one turn of a fight does: the combat section as the
turn leaves it, the party's health and wounds, and at the end what the fight earned (the creatures' experience and
drops, from the world's bestiary) or cost (the setback of a lost fight, stakes.md). The blows are seeded, so the same
campaign and command fight the same way.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CombatAdvanced,
    CompanionHpChanged,
    CompanionOrdered,
    ConditionsChanged,
    EcologyAdvanced,
    HpChanged,
    GuardSet,
    PurseChanged,
    PhaseEntered,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules import held_abilities, rolls, routines
from app.apps.rpg.rules.ability_use import FightEffect
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.combat.exchange_lines import describe_combat_exchange
from app.apps.rpg.rules.combat.spoils import beaten, learned, seen, spoils
from app.apps.rpg.rules.combat.runtime_core import (
    build_initiative_order,
    combat_seed,
    default_target_for_actor,
    deterministic_roll,
    living_enemy_ids,
    living_party_ids,
    participant,
)
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.combat import distance, lost_turns, nerve
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat.aftermath import MINUTES_PER_TURN, come_round, defeat, taken_in
from app.apps.rpg.rules.combat.blows import GUARD_BONUS, WEAKNESS_DAMAGE, strike, weakness_of
from app.apps.rpg.rules.combat.fighters import calling_numbers, companions, conditions_of, hero_hp, hero_parts, known_person, person_foe, person_here, person_in_fight, skills_of, stances, weapon_skill, worn_armor
from app.apps.rpg.rules.combat.meetings import encounter_foe, named_encounter, not_met_here
from app.apps.rpg.rules.combat.others import advance, settle, until_hero

SOURCE = "rpg_turn_pipeline_fight_v1"
HUNTING_ODDS = 3  # a hunting creature acts first in the first round on a seeded 1 in 3
# Attacking someone: how far they, and everyone who sees it, trust the hero less (combat.md).
ATTACKED_REGARD, WITNESS_REGARD = -40, -15
FOUGHT_BESIDE_REGARD = 2  # a fight won together: each companion still standing trusts the hero more
# pass: the hero's turn went on something else (a potion); ability: one of the hero's, its effect given;
# confront: a foe comes at the hero (the road's danger), and the fight stands at the hero's turn;
# sneak, parley: before blows are traded, slipping past or talking it down (encounters.md)
# pay: a hostile band's toll paid before blows are traded (encounters.md, Q-90).
Action = Literal["attack", "flee", "defend", "ability", "pass", "confront", "sneak", "parley", "pay", "close_in",
                 "charge", "fall_back", "go_quietly", "bribe"]
PARLEY_DIFFICULTY = "hard"  # talking a foe down (persuading or intimidating it) is hard (encounters.md)

BLOW_PRACTICE = 5  # a blow landed is practice in the weapon's skill; a turn on guard, in defense (ability-trees.md)


@dataclass(frozen=True)
class FightTurn:
    changes: list[StateChange]
    lines: list[str]  # what the narrator is told: the blows in order, and how the fight stands
    refused: bool = False
    minutes: int = MINUTES_PER_TURN
    ended: str = ""  # victory, defeat, fled, or "" while the fight goes on
    report: dict[str, Any] = field(default_factory=dict)  # the turn's blows, as the play screen and logs read them


# -- the party as the fight sees it -------------------------------------------------------------------------------------


def _start(simulation: Mapping[str, Any], enemy: dict[str, Any], *, turn_key: str, confronted: bool = False,
           left: Mapping[str, Any] | None = None, others: tuple[dict[str, Any], ...] = (),
           allies: tuple[dict[str, Any], ...] = (), toll: int = 0, surprised: bool = False) -> dict[str, Any]:
    """A fight begins, in its initiative order; a foe that bars the hero's way (``confronted``) waits on them; a boss
    left in an earlier fight comes back as the hero left it, less what it regained (``left``, EV-2). A band comes
    whole (``others`` beside ``enemy``), with those fighting beside the hero (``allies``) and the coin it asks to let
    the hero pass (``toll``, Q-90)."""
    hp, max_hp = hero_hp(simulation)
    parts = hero_parts(simulation)  # the same sums the hero's sheet shows (gear-and-items.md section 9)
    participants: dict[str, dict[str, Any]] = {"player": {
        "actor_id": "player", "side": "party", "name": "You", "hp": hp, "max_hp": max_hp,
        **{key: sum(amount for _, amount in parts[part])
           for key, part in (("armor", "armour"), ("defense", "defence"), ("initiative_bonus", "initiative"))},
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
            "status": "active", "status_effects": [], "member": True}
        if participants[npc_id]["hp"] <= 0:
            participants[npc_id]["status"] = "defeated"  # a companion still down from before sits this one out
    participants[_s(enemy["actor_id"])] = {**enemy, "status_effects": []}
    for row in (*others, *allies):
        participants[_s(row["actor_id"])] = {**row, "status_effects": []}
    stances(simulation, participants)
    encounter_id = f"enc:{_s(enemy.get('definition_id'))}:{turn_key}"
    order = build_initiative_order(encounter_id=encounter_id, participants=participants)
    # It strikes first in the first round: an ambusher, a swift one, or a hunter on a seeded 1 in 3 (enemies.md, 3
    # and 8); one passing by never does, so the hero may let it pass. The party caught asleep (Q-184): the foes do.
    hunting = _s(enemy.get("context")) == "hunting" and deterministic_roll(
        f"{encounter_id}|hunting", 1, HUNTING_ODDS) == 1
    swift = "swift" in _l(enemy.get("affixes")) and _s(enemy.get("context")) != "passing"
    if surprised:
        order.sort(key=lambda row: _s(participants.get(_s(_d(row).get("actor_id")), {}).get("side")) != "enemy")
    elif _s(enemy.get("behaviour")) == "ambushes" or swift or hunting:
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != _s(enemy["actor_id"]))
    elif confronted:  # it has not struck: the hero chooses first (fight, break away, slip past, talk)
        order.sort(key=lambda row: _s(_d(row).get("actor_id")) != "player")
    return {"active": True, "encounter_id": encounter_id, "round": 1, "turn_index": 0,
            "current_actor_id": _s(_d(order[0]).get("actor_id")) if order else "player",
            "initiative_order": order, "participants": participants, "combat_log": [], "source": SOURCE,
            **({"left": dict(left)} if left else {}), **({"toll": toll} if toll > 0 else {})}


def _initiative_dice(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's initiative roll in a fight just begun, as its die shows it, its bonus term by term (dice.md)."""
    row = next((_d(row) for row in _l(combat.get("initiative_order")) if _s(_d(row).get("actor_id")) == "player"), {})
    terms = [rolls.term(source[:1].upper() + source[1:], amount) for source, amount in hero_parts(simulation)["initiative"]]
    return [die("Initiative", int(row.get("roll") or 0), bonus=int(row.get("bonus") or 0),
                terms=terms)] if row.get("roll") else []


# -- the blows ----------------------------------------------------------------------------------------------------------


def _hero_shoots(simulation: Mapping[str, Any], ability: FightEffect | None = None) -> bool:
    """Whether the hero's blow is ranged (combat.md, part 3): an ability's own reach, else the weapon in hand's."""
    if ability is not None and ability.reach:
        return ability.reach == "ranged"
    return distance.ranged_item(distance.hero_weapon(simulation))


def _heros_default(combat: dict[str, Any], *, shoots: bool) -> str:
    """The foe the hero's blow goes to when they name none: one beside them for a melee blow, else the first."""
    beside = distance.engaged_with(combat, "player")
    return beside[0] if beside and not shoots else default_target_for_actor(combat, "player")


def _called(combat: Mapping[str, Any], actor_id: str) -> str:
    row = participant(dict(combat), actor_id)
    name = _s(row.get("name")) or "your foe"
    return name if _s(row.get("kind")) == "person" or name.casefold().startswith("the ") else f"the {name}"


def _out_of_reach(simulation: Mapping[str, Any], combat: dict[str, Any], *, action: str, target_ref: str,
                  shoots: bool, strikes: bool) -> str:
    """Why the hero's move can't be made as the fight stands (combat.md, part 3), in the game's words; "" when it
    can."""
    beside = distance.engaged_with(combat, "player")
    named = _named(combat, target_ref)
    if action == "fall_back":
        return "" if distance.parted(combat) else "No foe stands beside any of you: there is nothing to fall back from."
    if action == "close_in":
        target = named or next((foe for foe in living_enemy_ids(combat) if foe not in beside), "")
        if not target:
            return "You already stand beside every foe here: strike, or use something you carry."
        return f"You already stand beside {_called(combat, target)}: strike it." if target in beside else ""
    if action == "charge":
        return "You can't charge with a weapon that shoots: close in, or shoot." if shoots else ""
    if action not in {"attack", "ability"} or (action == "ability" and not strikes) or shoots:
        return ""
    if not named and not beside:
        return "No foe stands within your reach: close in on one, charge it, or use something you carry."
    if named and named not in beside:
        name = _called(combat, named)
        return f"{name[:1].upper()}{name[1:]} is not within your reach: close in on it, or charge it."
    return ""


def _party_as_it_stands(simulation: Mapping[str, Any], combat: dict[str, Any]) -> dict[str, Any]:
    """The party's health is the party's: what healed or hurt them between blows (a potion) holds in the fight. A
    member who left the party since the last blow (a deed they would not stand, their bond, heartbreak) is out of
    it: they fight no more, for the hero or anyone."""
    hero = participant(combat, "player")
    if hero:
        hero["hp"] = min(int(hero.get("max_hp") or 0) or hero_hp(simulation)[1], hero_hp(simulation)[0])
    travelling = {_s(row.get("npc_id")) for row in companions(simulation)}
    for actor_id, row in _d(combat.get("participants")).items():
        if _d(row).get("member") is True and actor_id not in travelling and _s(_d(row).get("status")) == "active":
            row["status"] = "left"
    for companion in companions(simulation):
        row = participant(combat, _s(companion.get("npc_id")))
        if row and companion.get("hp") is not None:
            row["hp"] = min(int(row.get("max_hp") or companion["hp"]), int(companion["hp"]))
    return combat


def _named(combat: Mapping[str, Any], target_ref: str) -> str:
    wanted = target_ref.casefold().removeprefix("the ").strip()
    for actor_id in living_enemy_ids(dict(combat)):
        row = participant(dict(combat), actor_id)
        name = _s(row.get("name")).casefold()
        if wanted and (name in wanted or wanted in name or wanted in {actor_id.casefold(), _s(row.get("definition_id")).casefold()}):
            return actor_id
    return ""


# -- the end ------------------------------------------------------------------------------------------------------------
def _carried(simulation: Mapping[str, Any]) -> int:
    """The hero's coin, in copper (the trade rule's reading of the purse)."""
    from app.apps.rpg.rules.economy.trade import purse

    return purse(simulation)


def _copper(purse: Any) -> int:
    purse = _d(purse)
    return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)


def _passing(combat: Mapping[str, Any]) -> bool:
    """Whether every foe is passing by and no blow has been traded: the hero may go on (enemies.md, 3)."""
    foes = living_enemy_ids(combat)
    return bool(foes) and not _blooded(combat) and all(
        _s(participant(dict(combat), foe).get("context")) == "passing" for foe in foes)


def _blooded(combat: Mapping[str, Any]) -> bool:
    """Whether blows have been traded."""
    return any(_s(_d(row).get("kind")) in {"attack", "parting_blow"} for row in _l(combat.get("combat_log")))


def _speaks(row: Mapping[str, Any]) -> bool:
    return _s(row.get("kind")) == "person" or row.get("speaks") is True


def _avoid(simulation: Mapping[str, Any], combat: dict[str, Any], *, kind: str, turn_key: str
           ) -> tuple[list[StateChange], list[str], str, tuple[dict[str, Any], ...]] | None:
    """Slipping past (a sneak against the foes' best defence, less 2) or talking them down (persuading or
    intimidating, hard): the check's changes and lines, how the encounter ends ("" when it goes on) and the check's
    die; ``None`` when a foe will not be talked to."""
    from app.apps.rpg.rules.checks import DIFFICULTIES, check

    foes = [participant(combat, actor_id) for actor_id in living_enemy_ids(combat)]
    # Scavengers are driven off by intimidating, at moderate difficulty, with no speech (enemies.md, 3).
    scavengers = kind == "intimidate" and bool(foes) and all(_s(row.get("context")) == "scavenging" for row in foes)
    if kind != "sneak" and not scavengers and not all(_speaks(row) for row in foes):
        return None
    lead = foes[0]
    target = _s(lead.get("npc_id")) if _s(lead.get("kind")) == "person" else _s(lead.get("definition_id"))
    difficulty = (max(DIFFICULTIES["trivial"], max(int(row.get("defense") or 10) for row in foes) - 2)
                  if kind == "sneak" else DIFFICULTIES["moderate"] if scavengers else DIFFICULTIES[PARLEY_DIFFICULTY])
    tried = check(simulation, kind, target, turn_key=turn_key, difficulty=difficulty)
    if tried.band == "failure":
        return tried.changes, tried.lines, "", tried.rolls
    ended = "evaded" if kind == "sneak" else "talked_down"
    combat.update(active=False, ended_reason=ended)
    return tried.changes, tried.lines, ended, tried.rolls


# -- the turn -----------------------------------------------------------------------------------------------------------


def fight(simulation: Mapping[str, Any], *, action: Action, target_ref: str = "", turn_key: str = "",
          cover: int = 0, ability: FightEffect | None = None, ability_name: str = "",
          parley: Literal["persuade", "intimidate"] = "persuade", weakness: str = "",
          band: tuple[dict[str, Any], ...] = (), allies: tuple[dict[str, Any], ...] = (),
          toll: int = 0, started_by_them: bool = False, fine: bool = False, surprised: bool = False,
          seen_first: bool = False, on_grid: bool = False,
          encounter: Mapping[str, Any] | None = None, law: str = "", hunters: str = "") -> FightTurn | None:
    """One turn of a fight; ``None`` when the target is neither a creature the world knows nor a person present
    (the older path's).

    ``cover`` is what the target's cover adds to its defence against the hero's blow (the grid's, combat.md);
    ``parley`` is how the hero talks a foe down; ``weakness`` the foe's weakness the hero's attack uses (EV-2); a
    ``defend`` aimed at one of the party (``target_ref``) guards them. A wayside encounter's fight (encounters.md)
    starts with its ``band`` of foes (their rows, as ``person_in_fight`` makes them), those who fight beside the
    hero (``allies``) and the ``toll`` the band asks; ``pay`` pays it before blows are traded.

    A threat that went wrong (real-people.md, 4, Q-137) opens a fight two ways: a person who attacks, confronting the
    hero (``started_by_them``: none of the cost of the hero attacking them, which is the hero's alone), and the place's
    watch, called as a band whose toll is a ``fine`` (paid as a fine, and said so). An arrest (crime-and-law.md, 9) is
    such a band of a ``law``: its fine is paid through the law (``rules/crime/arrest.paid``), the watch is talked down
    only from offences of severity 2 or less, and breaking away or fighting it is ``resisting``, one charge a fight.

    An ``encounter`` a rule composed (a road's, a room's, a hunt's: enemies.md 15) starts the fight with its creature
    and what it is doing, or its people; a creature the hero names comes in the encounter composed for it.

    Distance (combat.md, part 3): a party that saw the foe first (``seen_first``) starts with no one engaged; the
    hero may ``close_in`` on a foe, ``charge`` it, or ``fall_back`` with the party; a melee blow at a foe not beside
    the hero is refused and takes no turn, except on the local map's grid (``on_grid``), which measures reach itself."""
    existing = _d(_sections.combat_state_of(simulation))
    fighting = existing.get("active") is True
    conditions = conditions_of(simulation)
    report: dict[str, Any] = {"earlier_turns": [], "other_turns": [], "parting_blows": [], "foe_ids": []}
    regard: list[StateChange] = []
    guards: list[StateChange] = []
    recorded: list[StateChange] = []  # the record of the world's creatures (a champion met)
    log_start = len(_l(existing.get("combat_log"))) if fighting else 0
    if fighting and action in {"sneak", "parley", "pay"} and _blooded(existing):
        return FightTurn([], ["Blows have been traded: there is no slipping away or talking now. Strike, break away, "
                              "or use something you carry."], refused=True, minutes=0)
    if fighting and action == "pay" and int(existing.get("toll") or 0) <= 0:
        return FightTurn([], ["No one here asks a toll or a fine. Strike, break away, or use something you carry."],
                         refused=True, minutes=0)
    if fighting and action == "pay" and _s(existing.get("law")):  # an arrest's fines (crime-and-law.md, 9)
        from app.apps.rpg.rules.crime.arrest import can_pay

        from app.apps.rpg.rules.crime.law import legal_status

        owed = legal_status(simulation, _s(existing.get("law"))).fine_due  # the live record: all that pay settles
        if not can_pay(simulation, _s(existing.get("law")), owed):
            from app.apps.rpg.rules.economy.trade import coins

            return FightTurn([], [f"The fines come to {coins(owed, simulation)}, more than you can pay here."],
                             refused=True, minutes=0)
    elif fighting and action == "pay" and _carried(simulation) < int(existing.get("toll") or 0):
        from app.apps.rpg.rules.economy.trade import coins

        return FightTurn([], [f"They want {coins(int(existing['toll']), simulation)}, and you carry "
                              f"{coins(_carried(simulation), simulation)}."],
                         refused=True, minutes=0)
    if not fighting and action == "pay":
        return FightTurn([], ["No one here asks a toll."], refused=True, minutes=0)
    if action in {"go_quietly", "bribe"} and not (fighting and _s(existing.get("law"))):
        return FightTurn([], ["There is no arrest here."], refused=True, minutes=0)
    if not fighting and encounter and _l(encounter.get("people")):  # a site's last room's keeper (enemies.md, 4)
        here = routines.hero_location(simulation)
        band = tuple(person_in_fight(f"{here}:keeper-{index + 1}", {"name": _s(_d(row).get("name"))},
                                     rank=_s(_d(row).get("rank"))) for index, row in enumerate(_l(encounter["people"])))
    if not fighting and action == "fall_back":
        return FightTurn([], ["There is no fight to fall back from."], refused=True, minutes=0)
    if not fighting and action in {"close_in", "charge"}:
        action = "attack"  # going for a foe not yet fought opens the fight on it
    shoots = _hero_shoots(simulation, ability if action == "ability" else None)
    if not fighting and band:  # a wayside encounter's band, with those beside the hero (encounters.md)
        room_of = _s(_d(encounter).get("room"))  # a room's own keepers (rules/exploration.rooms_cleared)
        combat = _start(simulation, dict(band[0]), turn_key=turn_key, confronted=action == "confront" and not surprised,
                        others=tuple(dict(row) for row in band[1:]), allies=tuple(dict(row) for row in allies),
                        toll=toll, left=_d(existing.get("left")), surprised=surprised)
        distance.begin(combat, seen_first=seen_first)
        if (fine and toll > 0) or (law and not hunters):
            combat["fine"] = True  # the watch's fine, not a band's toll (a talked-down arrest's half too)
        if law:
            combat["law"] = law  # an arrest: its fine is paid through the law (crime-and-law.md, 9)
        if law and not hunters:  # whether the watch will hear the hero out (small offences), and take their coin
            from app.apps.rpg.rules.crime.arrest import can_pay, talkable

            combat["talkable"] = talkable(simulation, law)
            combat["payable"] = toll > 0 and can_pay(simulation, law, toll)
        if law and hunters:
            combat["hunters"] = hunters  # bounty hunters for the law's open record (crime-and-law.md, 11)
        if room_of:
            combat["room"] = room_of
        report["reason"] = "combat_started"
    elif not fighting:
        if action in {"flee", "defend", "sneak", "parley"}:
            return FightTurn([], [f"There is no fight to {'flee from' if action == 'flee' else 'guard against'}."],
                             refused=True, minutes=0)
        if action == "attack":  # someone who yielded, named after the fight: finished, as asked (Q-182)
            from app.apps.rpg.rules.combat.yielded import finish, yielded

            gave_up = person_here(simulation, target_ref)[0]
            if gave_up and gave_up in yielded(simulation):
                changes, lines, minutes = finish(simulation, gave_up, turn_key=turn_key)
                return FightTurn(changes, lines, minutes=minutes, report={"reason": "finished"})
        room_of = _s(_d(encounter).get("room"))  # a room's own encounter (rules/exploration.rooms_cleared)
        enemy = encounter_foe(simulation, encounter) if encounter else instantiate_campaign_creature(simulation, target_ref)
        refusal = not_met_here(simulation, enemy) if enemy is not None and not encounter else ""
        if refusal:  # a wolf is met in the forest, not in the guild hall nor on the town's road
            return FightTurn([], [refusal], refused=True, minutes=0)
        if enemy is not None and not encounter:
            named = named_encounter(simulation, enemy, turn_key=turn_key)
            enemy = (encounter_foe(simulation, named) if named else None) or enemy
            room_of = _s(_d(named).get("room"))
        if enemy is None:
            npc_id, person = person_here(simulation, target_ref)
            if not npc_id:
                absent = known_person(simulation, target_ref)
                if absent:  # someone the world knows, elsewhere at this hour: no blow, and no time passes
                    return FightTurn([], [f"{absent} is not here."], refused=True, minutes=0)
                return None
            name = _s(person.get("name")) or npc_id
            if npc_id in {_s(row.get("npc_id")) for row in companions(simulation)}:
                return FightTurn([], [f"You will not turn on {name}."], refused=True, minutes=0)
            enemy = person_foe(npc_id, person)
            people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
            regard = [] if started_by_them else [RegardChanged(npc_id=npc_id, name=name, delta=ATTACKED_REGARD, reason="attacked")]
            regard += [RegardChanged(npc_id=other, name=_s(_d(people.get(other)).get("name")) or other,
                                     delta=WITNESS_REGARD, reason="saw_an_attack")
                       for other in routines.present_now(simulation)[1]
                       if not started_by_them and other != npc_id and other in people and other not in {
                           _s(row.get("npc_id")) for row in companions(simulation)}]
        listed = enemy.pop("name_listed", False) is True
        left = _d(existing.get("left"))
        # A boss's wounds are kept where it stands; an older record, by its kind, is still read for it.
        kept = left.get(_s(enemy.get("left_key")), left.get(_s(enemy.get("definition_id"))))
        if kept is not None:  # a boss left in an earlier fight: as the hero left it, less what it regained
            enemy = {**enemy, "hp": max(1, min(int(enemy.get("max_hp") or 1), int(kept)))}
        combat = _start(simulation, enemy, turn_key=turn_key, confronted=action == "confront", left=left)
        distance.begin(combat, seen_first=seen_first,
                       opened_on=_s(enemy["actor_id"]) if action in {"attack", "ability"} and not shoots else "")
        if room_of:
            combat["room"] = room_of
        report["reason"] = "combat_started"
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
        stances(simulation, _d(combat.get("participants")))
    # The hero's rolls this turn, as their dice show them (dice.md): initiative when the fight begins, then the action's.
    rolls: list[dict[str, Any]] = [] if fighting else _initiative_dice(simulation, combat)
    held_abilities.enter(simulation, combat, used=ability_name if action == "ability" else "")
    earlier, ended = until_hero(simulation, combat, conditions)
    report["earlier_turns"] = earlier
    participant(combat, "player").pop("guarding", None)  # a raised guard lasts until the hero's next turn
    participant(combat, "player").pop("charging", None)  # and so does a charge's opening
    if fighting and not ended and not on_grid:
        out_of_reach = _out_of_reach(simulation, combat, action=action, target_ref=target_ref, shoots=shoots,
                                     strikes=ability is not None and ability.strikes)
        if out_of_reach:  # a blow the hero can't land is refused, and takes no turn (combat.md, part 3)
            return FightTurn([], [out_of_reach], refused=True, minutes=0)
    tried: list[StateChange] = []
    tried_lines: list[str] = []
    paid: list[StateChange] = []
    if action == "confront":
        report["reason"] = "combat_confronted"  # the hero's turn is next: fight, break away, slip past, talk
    elif not ended and action == "pay":  # the band's toll paid: it lets the hero pass (Q-90)
        toll = int(combat.get("toll") or 0)
        short = False
        if _s(combat.get("law")):  # an arrest: the fines paid through the law (crime-and-law.md, 9)
            from app.apps.rpg.rules.crime.arrest import paid as paid_fines

            settled, said = paid_fines(simulation, _s(combat.get("law")))
            paid.extend(settled)
            tried_lines.extend(said)
            from app.apps.rpg.rules.crime.arrest import due_after

            short = due_after(simulation, _s(combat.get("law")), settled) > 0  # the goods fetched less than owed
        elif combat.get("fine") is True:  # the watch's fine (Q-137)
            from app.apps.rpg.foundation.state.coin_book import treasury_of
            from app.apps.rpg.rules.economy.market_trade import market_here, payee

            here = market_here(simulation)  # the watch's town keeps the fine (world-economy.md, 4)
            paid.append(PurseChanged(delta_copper=-toll, reason="fine",
                                     counterparty=payee(simulation, treasury_of(here) if here else "", "sink:fine")))
            from app.apps.rpg.rules.economy.trade import coins

            tried_lines.append(f"You pay the fine of {coins(toll, simulation)}, and the watch lets you go.")
        else:
            from app.apps.rpg.rules.economy.trade import coins

            paid.append(PurseChanged(delta_copper=-toll, reason="toll", counterparty="sink:toll"))  # no treasury yet
            tried_lines.append(f"You pay the toll of {coins(toll, simulation)}, and they let you pass.")
        if short:  # the goods fetched less than the fines: the arrest stands at what is left (crime-and-law.md, 9)
            from app.apps.rpg.rules.crime.arrest import due_after

            combat["toll"] = due_after(simulation, _s(combat.get("law")), paid)
            tried_lines.append("The watch still wants the rest: pay it, or go quietly.")
            report["reason"] = "combat_paid_part"
        else:
            if _s(combat.get("law")):  # the record paid off: the evidence chest comes back too
                from app.apps.rpg.rules.crime.dealings import chest_back

                chest, told = chest_back(simulation, _s(combat.get("law")), paid)
                paid.extend(chest)
                tried_lines.extend(told)
            combat.update(active=False, ended_reason="paid_toll")
            report["reason"] = "combat_paid_toll"
            ended = "paid"
    elif not ended and action == "go_quietly":  # the cells (crime-and-law.md, 10)
        from app.apps.rpg.rules.crime.cells import jail

        went, said = jail(simulation, _s(combat.get("law")), went_quietly=True, hunters=bool(combat.get("hunters")))
        if not went:  # a law with no cells to take the hero to (only an authored world's): nothing to go quietly to
            return FightTurn([], ["There are no cells to take you to. Pay, talk, break away, or fight."],
                             refused=True, minutes=0)
        tried, tried_lines = [*tried, *went], [*tried_lines, *said]
        combat.update(active=False, ended_reason="went_quietly")
        report["reason"] = "combat_went_quietly"
        ended = "went_quietly"
    elif not ended and action == "bribe" and combat.get("hunters"):  # the hunters paid off (crime-and-law.md, 11)
        from app.apps.rpg.rules.crime.hunters import bribe as bribe_hunters

        offered_hunters = bribe_hunters(simulation, _s(combat.get("law")))
        if offered_hunters.refused:
            return FightTurn([], offered_hunters.lines, refused=True, minutes=0)
        tried, tried_lines = [*tried, *offered_hunters.changes], [*tried_lines, *offered_hunters.lines]
        combat.update(active=False, ended_reason="bribed")
        report["reason"] = "combat_bribed"
        ended = "bribed"
    elif not ended and action == "bribe":  # one offence dropped, or bribery added (crime-and-law.md, 9)
        from app.apps.rpg.rules.crime.arrest import due_after
        from app.apps.rpg.rules.crime.bribe import bribe

        law_id = _s(combat.get("law"))
        band_ids = [_s(participant(combat, foe).get("npc_id")) for foe in living_enemy_ids(combat)]
        offered = bribe(simulation, law_id, [npc for npc in band_ids if npc], turn_key=turn_key)
        if offered.refused:
            return FightTurn([], offered.lines, refused=True, minutes=0)
        tried, tried_lines = [*tried, *offered.changes], [*tried_lines, *offered.lines]
        due = due_after(simulation, law_id, offered.changes)
        if due <= 0:
            from app.apps.rpg.rules.crime.dealings import chest_back

            chest, told = chest_back(simulation, law_id, list(offered.changes))
            combat.update(active=False, ended_reason="bribed")
            tried, tried_lines = [*tried, *chest], [*tried_lines, "With nothing more owed, the watch lets you go.", *told]
            report["reason"] = "combat_bribed"
            ended = "bribed"
        else:
            combat["toll"] = due
            report["reason"] = "combat_bribe_offered"
            advance(combat)
    elif (not ended and action == "sneak" and _s(combat.get("law")) and not combat.get("hunters")
          and not _passing(combat)):  # the watch has the hero: no slipping past an arrest (crime-and-law.md, 9)
        return FightTurn([], ["The watch has its eye on you: there's no slipping past. Pay, go quietly, talk, break "
                              "away, or fight."], refused=True, minutes=0)
    elif not ended and action in {"sneak", "parley"} and not _passing(combat):  # a passing creature is let pass, below
        if action == "parley" and _s(combat.get("law")) and not combat.get("hunters"):  # the watch: small offences
            from app.apps.rpg.rules.crime.arrest import talkable

            if not talkable(simulation, _s(combat.get("law"))):
                return FightTurn([], ["The watch won't be talked out of this. Pay, break away, or fight."],
                                 refused=True, minutes=0)
            if combat.get("warned"):  # one warning an arrest: then half the fine, paid now or the cells
                return FightTurn([], ["You've had your warning. Pay the fine, or go quietly."], refused=True,
                                 minutes=0)
        avoided = _avoid(simulation, combat, kind="sneak" if action == "sneak" else parley, turn_key=turn_key)
        if avoided is None:
            foe = _s(participant(combat, living_enemy_ids(combat)[0]).get("name")) or "your foe"
            return FightTurn([], [f"The {foe} will not be talked to."], refused=True, minutes=0)
        tried, tried_lines, ended, checked = avoided
        warning = ended == "talked_down" and bool(_s(combat.get("law"))) and not combat.get("hunters")
        if warning:  # a warning and half the fines, paid now or the cells: the arrest stands (crime-and-law.md, 9)
            from app.apps.rpg.rules.crime.arrest import due_after, talked_down

            warned, said = talked_down(simulation, _s(combat.get("law")))
            tried, tried_lines = [*tried, *warned], [*tried_lines, *said]
            combat.pop("ended_reason", None)
            combat.update(active=True, warned=True, toll=due_after(simulation, _s(combat.get("law")), warned))
            ended = ""
        rolls.extend(checked)
        report["reason"] = "combat_warned" if warning else f"combat_{ended or action + '_failed'}"
        if not ended and not warning:
            advance(combat)  # the try was the hero's turn
    elif not ended and action == "pass":
        advance(combat)
    elif not ended and action == "defend":
        ward = _named_ally(simulation, combat, target_ref)
        if ward:  # guarding another of the party: the hero takes the blows aimed at them (EV-2)
            participant(combat, "player")["guards"] = ward
            report.update(reason="combat_guarded", guarded_id=ward)
            guards.append(GuardSet(guard_id="player", guarded_id=ward))
        else:
            participant(combat, "player").pop("guards", None)
            participant(combat, "player")["guarding"] = True
            report["reason"] = "combat_defended"
        advance(combat)
    elif not ended and action == "close_in":
        beside = distance.engaged_with(combat, "player")
        target_id = _named(combat, target_ref) or next((foe for foe in living_enemy_ids(combat) if foe not in beside), "")
        report.update(reason="combat_closed_in", moved=[distance.engage(combat, "player", target_id)])
        advance(combat)
    elif not ended and action == "fall_back":  # the party together; each foe beside one strikes as they go
        for foe_id, member_id in distance.parted(combat):
            if int(participant(combat, member_id).get("hp") or 0) > 0:
                report["parting_blows"].append({**strike(simulation, combat, conditions, foe_id, member_id,
                                                          kind="parting_blow", causes=("parting_blow",)), "parting_blow": True})
        report.update(reason="combat_fell_back", moved=[distance.fall_back(combat)])
        report["hero_after"] = nerve.tested(combat)
        ended = settle(combat)
        if not ended:
            advance(combat)
    elif not ended and action == "ability":
        effect = ability or FightEffect()
        target_id = _named(combat, target_ref) or _heros_default(combat, shoots=shoots)
        report.update(ability=ability_name, opening=report.get("reason") == "combat_started")
        combat.setdefault("combat_log", []).append({"kind": "ability", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player", "ability": ability_name})
        if effect.heal:
            hero = participant(combat, "player")
            before = int(hero.get("hp") or 0)
            hero["hp"] = min(int(hero.get("max_hp") or before), before + effect.heal)
            report["healed"] = int(hero["hp"]) - before
        if effect.hinder and target_id:
            participant(combat, target_id)["hindered"] = {"accuracy": effect.hinder, "turns": effect.hinder_turns}
            report["hindered_id"] = target_id
        if effect.strikes and target_id:
            if on_grid and not shoots and not distance.engaged(combat, "player", target_id):
                distance.engage(combat, "player", target_id)  # on the grid, in reach is beside
            report.update(strike(simulation, combat, conditions, "player", target_id, cover=cover,
                                  sharper=effect.accuracy_bonus, harder=effect.damage_bonus, ranged=shoots))
            rolls.extend(report.pop("dice", ()))
        foe = participant(combat, target_id) if target_id else {}
        weak = [_s(_d(row).get("trigger_tag")) for row in _l(foe.get("vulnerabilities")) if _s(_d(row).get("trigger_tag"))]
        if effect.reveals == "weakness" and weak and _s(foe.get("side")) == "enemy":  # the clue ability (13b)
            tried_lines.append(f"You know this kind of foe: its weakness is {weak[0]}.")
            recorded.append(EcologyAdvanced(bestiary={_s(foe.get("definition_id")): {"learned": weak[0]}}))
        report["reason"] = "combat_ability"
        report["hero_after"] = nerve.tested(combat)
        ended = settle(combat)
        if not ended:
            advance(combat)
    elif not ended and action in {"attack", "charge"}:
        target_id = _named(combat, target_ref) or _heros_default(combat, shoots=shoots and action != "charge")
        charged = action == "charge" and not distance.engaged(combat, "player", target_id)
        if charged:  # closing and striking in one: harder, and open to a blow until the hero's next turn
            report["moved"] = [{**distance.engage(combat, "player", target_id), "charge": True}]
            participant(combat, "player")["charging"] = True
        elif on_grid and not shoots and not distance.engaged(combat, "player", target_id):
            distance.engage(combat, "player", target_id)  # on the grid, in reach is beside
        used = weakness_of(combat, target_id, weakness)
        weak_effect = _s(used.get("effect")) or "stun" if used else ""
        blow = strike(simulation, combat, conditions, "player", target_id, cover=cover,
                       harder=(WEAKNESS_DAMAGE if weak_effect == "damage" else 0)
                       + (distance.CHARGE_DAMAGE if charged else 0), ranged=shoots and not charged)
        if used and blow["hit"]:
            report["weakness_struck"] = _s(used.get("trigger_tag"))  # learned, whether or not it fell (13b)
        if used and blow["hit"] and int(participant(combat, target_id).get("hp") or 0) > 0:
            struck = participant(combat, target_id)
            if weak_effect == "morale" and not struck.get("boss"):
                struck["status"] = "fled"  # its nerve breaks: it flees the field
            elif not lost_turns.reel(combat, target_id) and weak_effect == "stun":
                weak_effect = "held"  # it lost a turn to it and has taken none since: not again (Q-638)
            combat.setdefault("combat_log", []).append({"kind": "weakness", "round": int(combat.get("round") or 1),
                                                        "actor_id": "player", "target_id": target_id,
                                                        "weakness": _s(used.get("trigger_tag")), "effect": weak_effect})
            report["weakness"] = {"name": _s(struck.get("name")), "effect": weak_effect,
                                  "weakness": weakness or _s(used.get("trigger_tag"))}
        report.update(blow, reason=report.get("reason") or ("combat_defeat_resolved" if blow["defeated"]
                                                            else "combat_attack_resolved"))
        rolls.extend(report.pop("dice", ()))
        report["hero_after"] = nerve.tested(combat)  # the blow may have tested the foes' nerve (combat.md, 2)
        ended = settle(combat)
        if not ended:
            advance(combat)
    elif not ended and any(participant(combat, foe).get("no_escape") for foe in living_enemy_ids(combat)):
        # A fight with no escape (EV-2: a finale): breaking away is refused, and no time passes.
        barring = next(participant(combat, foe) for foe in living_enemy_ids(combat) if participant(combat, foe).get("no_escape"))
        return FightTurn([], [f"There is no breaking away from the {_s(barring.get('name')) or 'foe'}: this fight ends with "
                              "one of you. Strike, guard, or use something you carry."], refused=True, minutes=0)
    elif not ended and _passing(combat):  # passing by: before any blow the hero goes on, with no roll (enemies.md, 3)
        foe_ids = living_enemy_ids(combat)
        combat.setdefault("combat_log", []).append({"kind": "let_pass", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player"})
        combat.update(active=False, ended_reason="let_pass")
        report.update(reason="combat_let_pass", foe_ids=foe_ids)
        ended = "let_pass"
    elif not ended:  # breaking away (combat.md)
        hero = participant(combat, "player")
        foe_ids = living_enemy_ids(combat)
        roll = roll_d20(combat_seed(combat, "flee", "player")).natural  # (``rolls`` is this turn's dice here)
        beside = distance.parted(combat)
        terms = [{"label": "Initiative", "value": int(hero.get("initiative_bonus") or 0)},
                 {"label": "No foe beside you", "value": 0 if beside else distance.UNENGAGED_BREAK}]
        total = roll + sum(row["value"] for row in terms)
        bar = 10 + 2 * max([int(participant(combat, foe).get("initiative_bonus") or 0) for foe in foe_ids] or [0])
        # Guardians never leave their post: from them the hero walks away, unpursued (encounters.md).
        unpursued = bool(foe_ids) and all(_s(participant(combat, foe).get("behaviour")) == "guards"
                                          or _s(participant(combat, foe).get("context")) == "defending" for foe in foe_ids)
        escaped = unpursued or total >= bar
        combat.setdefault("combat_log", []).append({"kind": "flee", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player", "roll": roll, "total": total,
                                                    "needed": bar, "escaped": escaped})
        report.update(reason="combat_fled" if escaped else "combat_flee_failed", escaped=escaped, foe_ids=foe_ids)
        rolls.append(die("Break away", roll, bonus=total - roll, against=bar, against_label="Needed",
                         result="success" if escaped else "failure", chosen=True, terms=terms))
        if escaped:
            for foe_id, member_id in [] if unpursued else beside:
                if int(participant(combat, "player").get("hp") or 0) <= 0:
                    break
                if int(participant(combat, member_id).get("hp") or 0) <= 0:
                    continue
                report["parting_blows"].append({**strike(simulation, combat, conditions, foe_id, member_id,
                                                          kind="parting_blow", causes=("parting_blow",)), "parting_blow": True})
            ended = settle(combat) if not living_party_ids(combat) else "fled"
            if ended == "fled":
                combat.update(active=False, ended_reason="party_fled")
                _left(combat, foe_ids)
        else:
            advance(combat)
    if not ended:
        later, ended = until_hero(simulation, combat, conditions)
        report["other_turns"] = later
    from app.apps.rpg.rules.crime.acts import fight_offences

    recorded.extend(fight_offences(simulation, combat, action=action, report=report, turn_key=turn_key,
                                   started_by_them=started_by_them, fighting=fighting))
    changes: list[StateChange] = []
    minutes = MINUTES_PER_TURN
    won: list[str] = []
    after: list[StateChange] = []
    taken_lines: list[str] = []
    if ended == "victory":  # a boss beaten is left no longer
        left = _d(combat.get("left"))
        for row in _d(combat.get("participants")).values():
            left.pop(_s(_d(row).get("definition_id")), None)
            left.pop(_s(_d(row).get("left_key")), None)
        combat["left"] = left
        after, won, drops = spoils(simulation, combat)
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
    recorded.extend(learned(simulation, combat, log_start, report))
    came_round, mortal = come_round(simulation, combat, conditions, ended, rolls) if ended else ([], [])
    let_slip = held_abilities.leave(simulation, combat, over=combat.get("active") is not True)
    changes.append(CombatAdvanced(combat_state=combat))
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
    for companion in companions(simulation):
        npc_id = _s(companion.get("npc_id"))
        row = participant(combat, npc_id)
        if row and int(row.get("hp") or 0) != int(raw_hp if (raw_hp := companion.get("hp")) is not None else row.get("max_hp") or 0):
            changes.append(CompanionHpChanged(npc_id=npc_id, hp=max(0, int(row.get("hp") or 0))))
        if _s(companion.get("strike_at")):  # a foe named for their next blow: one turn, now spent (party.md, 3)
            row.pop("strike_at", None) if row else None
            changes.append(CompanionOrdered(npc_id=npc_id, order="strike at", stance="strike"))
    conditions_before = conditions_of(simulation)
    changes.extend(ConditionsChanged(actor_id=actor_id, conditions=tuple(rows))
                   for actor_id, rows in conditions.items() if rows != conditions_before.get(actor_id, []))
    changes.extend(after)
    changes.extend(mortal)  # after the members' health: one who died leaves the party last
    changes.extend(regard)
    changes.extend(paid)
    changes.extend(tried)
    practised, practice_lines = _practice(simulation, "attack" if action == "charge" else action, report)
    changes.extend(practised)
    report["combat_state"] = combat
    for entry in map(_d, _l(combat.get("combat_log"))[log_start:]):  # each nerve test, as its die shows it (dice.md)
        if entry.get("kind") == "nerve":
            rolls.append(die(f"Nerve · {_s(participant(combat, _s(entry.get('actor_id'))).get('name')) or 'a foe'}",
                             int(entry.get("roll") or 0), bonus=int(entry.get("bonus") or 0),
                             against=int(entry.get("needed") or 0), against_label="Needed",
                             result="success" if entry.get("held") else "failure"))
    report["rolls"] = rolls
    if action == "pass" and report.get("reason") is None:
        report["reason"] = "combat_turn_passed"
    lines = [*tried_lines, *describe_combat_exchange(report, _sections.world_model_of(simulation)), *held_abilities.told(let_slip), *came_round, *won, *practice_lines, *taken_lines]
    if report.get("weakness"):  # its weakness, used: told before the rest of the exchange
        used = report["weakness"]
        lines.insert(len(tried_lines), f"The {used['name']} {_WEAKNESS_TOLD[used['effect']]}: {used['weakness']} is its "
                                       "weakness.")
    if report.get("guarded_id"):
        lines.insert(len(tried_lines), f"You stand guard over {_s(participant(combat, report['guarded_id']).get('name'))}.")
    lines += [f"The {_s(participant(combat, _s(_d(row).get('actor_id'))).get('name'))} changes: {_s(_d(row).get('told'))}"
              if _s(_d(row).get("told")) else
              f"The {_s(participant(combat, _s(_d(row).get('actor_id'))).get('name'))} fights on, more fiercely."
              for row in _l(combat.get("combat_log"))[log_start:] if _d(row).get("kind") == "phase"]
    return FightTurn(changes, lines, minutes=minutes, ended=ended, report=report)


_WEAKNESS_TOLD = {"stun": "reels", "held": "is ready for it this time", "damage": "is hurt deeply", "morale": "loses its nerve"}


def _practice(simulation: Mapping[str, Any], action: str, report: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """The turn's practice (ability-trees.md, Q-44): a blow the hero landed with their weapon, in its skill; a turn on
    guard, in each defense skill they have."""
    if action == "attack" and report.get("hit") and _s(report.get("actor_id")) == "player":
        skill = weapon_skill(simulation)
        return progression.practice(simulation, skill, BLOW_PRACTICE) if skill else ([], [])
    if action == "defend":
        changes: list[StateChange] = []
        lines: list[str] = []
        for skill_id, row in sorted(skills_of(simulation).items()):
            if _s(_d(row).get("role")) == "defense":
                gained, said = progression.practice(simulation, skill_id, BLOW_PRACTICE)
                changes, lines = [*changes, *gained], [*lines, *said]
        return changes, lines
    return [], []


def _named_ally(simulation: Mapping[str, Any], combat: Mapping[str, Any], target_ref: str) -> str:
    """The companion in the fight ``target_ref`` names (by id or name); "" for none."""
    wanted = target_ref.casefold().strip()
    if not wanted:
        return ""
    return next((actor for actor in living_party_ids(dict(combat)) if actor != "player"
                 and wanted in {actor.casefold(), _s(participant(dict(combat), actor).get("name")).casefold()}), "")


def _left(combat: dict[str, Any], foe_ids: list[str]) -> None:
    """A foe the hero broke away from that does not regain all it lost (a boss) is kept as it was left, less what it
    regains (EV-2)."""
    left = _d(combat.get("left"))
    for foe_id in foe_ids:
        foe = participant(combat, foe_id)
        share = float(raw_recovers if (raw_recovers := foe.get("recovers")) is not None else 1.0)
        if share >= 1.0:
            continue
        hp, most = int(foe.get("hp") or 0), int(foe.get("max_hp") or 0)
        left[_s(foe.get("left_key")) or _s(foe.get("definition_id"))] = min(most, hp + round(share * (most - hp)))
    if left:
        combat["left"] = left


__all__ = ["ATTACKED_REGARD", "FOUGHT_BESIDE_REGARD", "FightTurn", "GUARD_BONUS", "MINUTES_PER_TURN",
           "WEAKNESS_DAMAGE", "WITNESS_REGARD", "fight", "hero_parts"]

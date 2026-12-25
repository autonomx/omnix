"""How the hero gets out of a fight, or of having one (docs/rpg/design/combat.md, encounters.md, crime-and-law.md 9):
paying, going quietly, bribing, slipping past, talking a foe down, breaking away. Each takes the whole turn, and only as
the first thing done in it (action-points.md, 3); a warning, and a fine paid in part, give the turn back.

Each is given the ``Scene`` of one command (``hero_acts.py``), applies itself, and returns why it can't be done, or "".
"""
from __future__ import annotations

import math
from typing import Any, Mapping

from app.apps.rpg.foundation.core.d20 import roll_d20
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange
from app.apps.rpg.rules.combat import afflictions, distance, hero_turn, summoning
from app.apps.rpg.rules.combat.exchange_lines import fighter_name
from app.apps.rpg.rules.combat.hero_acts import PINNED, WHOLE_TURN, Scene, held_fast
from app.apps.rpg.rules.combat.others import settle
from app.apps.rpg.rules.combat.blows import strike
from app.apps.rpg.rules.combat.runtime_core import combat_seed, living_enemy_ids, living_party_ids, participant
from app.apps.rpg.rules.dice import die
from app.apps.rpg.rules.wording import the

PARLEY_DIFFICULTY = "hard"  # talking a foe down (persuading or intimidating it) is hard (encounters.md)


def carried(simulation: Mapping[str, Any]) -> int:
    """The hero's coin, in copper (the trade rule's reading of the purse)."""
    from app.apps.rpg.rules.economy.trade import purse

    return purse(simulation)


def passing(combat: Mapping[str, Any]) -> bool:
    """Whether every foe is passing by and no blow has been traded: the hero may go on (enemies.md, 3)."""
    foes = living_enemy_ids(combat)
    return bool(foes) and not blooded(combat) and all(
        _s(participant(dict(combat), foe).get("context")) == "passing" for foe in foes)


BLOWS_STRUCK = frozenset({"attack", "power", "parting_blow", "early_blow", "reaction", "answer"})


def blooded(combat: Mapping[str, Any]) -> bool:
    """Whether blows have been traded."""
    return any(_s(_d(row).get("kind")) in BLOWS_STRUCK for row in _l(combat.get("combat_log")))


def busy_said(combat: Mapping[str, Any]) -> str:
    """What to say of a line that is no move of the fight: before any blow, how the foes may still be got past."""
    foes = [participant(combat, actor_id) for actor_id in living_enemy_ids(combat)]
    if blooded(combat) or passing(combat) or not foes:
        return "You are in a fight: strike, break away, or use something you carry."
    if _s(combat.get("law")) and not combat.get("hunters"):  # an arrest: what its first telling offered still stands
        offered = [*(["pay what you owe"] if combat.get("payable") else []), "go quietly",
                   *(["talk it down"] if combat.get("talkable") and not combat.get("warned") else []), "strike"]
        return f"The watch bars your way, and no blow is struck yet: {', '.join(offered)}, or break away."
    talk = "talk your way past (persuade, bluff or threaten them), " if all(_speaks(row) for row in foes) else ""
    yielding = "go quietly, " if combat.get("hunters") else ""
    toll = "pay the toll, " if int(combat.get("toll") or 0) > 0 else ""
    return f"They bar your way, and no blow is struck yet: {toll}{talk}{yielding}slip past, strike, or break away."


def how_it_stands(simulation: Mapping[str, Any], *, ours: bool = True) -> str:
    """A fight as the hero sees it, for a line that looks at it, a foe or how it goes: the hero's side (unless
    told already), each foe still in it with what is known of its kind (enemies.md, 13b: the weakness learned, what it
    resisted), and the turn's points."""
    combat = _d(_sections.combat_state_of(simulation))
    notes = _d(_d(_sections.ecology_of(simulation)).get("bestiary"))
    beasts = [one for one in distance.for_the_hero(combat) if participant(combat, one).get("animal")]
    lines = [f"{'You have' if one == 'player' else fighter_name(combat, one, subject=True) + ' has'} {int(row.get('hp') or 0)} of "
             f"{int(row.get('max_hp') or 0)} health."
             for one in ([*living_party_ids(combat), *beasts] if ours else []) for row in [participant(combat, one)]]
    for foe_id in living_enemy_ids(combat):
        foe = participant(combat, foe_id)
        note = _d(notes.get(_s(foe.get("definition_id"))))
        shrugged = sorted({*map(_s, _l(note.get("resisted"))),
                           *(_s(_d(row).get("material")) for row in _l(combat.get("combat_log"))
                             if _d(row).get("resisted") is True and _s(_d(row).get("target_id")) == foe_id)} - {""})
        known = [*([f"weak to {_s(note.get('learned')).lower()}"] if _s(note.get("learned")) else []),
                 *([f"{' and '.join(shrugged)} does little to it"] if shrugged else []),
                 *(["it wears armour that turns part of each blow"] if int(foe.get("armor") or 0) > 0 else [])]
        name = _s(foe.get("name"))
        lines.append(f"{name}: {int(foe.get('hp') or 0)} of {int(foe.get('max_hp') or 0)} health"
                     + (f"; {', '.join(known)}." if known else "."))
    if _d(combat.get("hero_turn")):
        points = hero_turn.left(combat)
        lines.append(f"You have {points} point{'' if points == 1 else 's'} left this turn.")
    return " ".join(lines)


def _speaks(row: Mapping[str, Any]) -> bool:
    return _s(row.get("kind")) == "person" or row.get("speaks") is True


def _avoid(simulation: Mapping[str, Any], combat: dict[str, Any], *, kind: str, turn_key: str
           ) -> tuple[list[StateChange], list[str], str, tuple[dict[str, Any], ...]] | None:
    """Slipping past (a sneak against the foes' best defence, less 2) or talking them down (persuading,
    deceiving or intimidating, hard): the check's changes and lines, how the encounter ends ("" when it goes on) and the check's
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
    return tried.changes, tried.lines, "evaded" if kind == "sneak" else "talked_down", tried.rolls


def can_pay(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> str:
    """Why the toll or the fine can't be paid, or ""."""
    from app.apps.rpg.rules.economy.trade import coins

    if int(combat.get("toll") or 0) <= 0:
        return "No one here asks a toll or a fine. Strike, break away, or use something you carry."
    if _s(combat.get("law")):  # an arrest's fines (crime-and-law.md, 9)
        from app.apps.rpg.rules.crime.arrest import can_pay as can_pay_fines
        from app.apps.rpg.rules.crime.law import legal_status
        from app.apps.rpg.rules.intrigue.tie import read_by

        against = read_by(simulation, _s(combat.get("law")))  # what it has against whoever it stopped
        owed = legal_status(against, _s(combat.get("law"))).fine_due  # the live record: all that pay settles
        if not can_pay_fines(against, _s(combat.get("law")), owed):
            return f"The fines come to {coins(owed, simulation)}, more than you can pay here."
    elif carried(simulation) < int(combat.get("toll") or 0):
        return f"They want {coins(int(combat['toll']), simulation)}, and you carry {coins(carried(simulation), simulation)}."
    return ""


def _ends(scene: Scene, reason: str, ended: str, *, why: str = "") -> None:
    summoning.over(scene.combat)
    scene.combat.update(active=False, ended_reason=why or ended)
    scene.report["reason"] = reason
    scene.ended = ended


def _tried(scene: Scene) -> None:
    """It didn't end the fight, and was the hero's turn."""
    hero_turn.pay_whole(scene.combat)
    scene.over = True


def pay(scene: Scene) -> str:
    """The band's toll (Q-90), the watch's fine (Q-137) or an arrest's fines (crime-and-law.md, 9)."""
    from app.apps.rpg.rules.economy.trade import coins

    simulation, combat, law = scene.simulation, scene.combat, _s(scene.combat.get("law"))
    toll, short, paid = int(combat.get("toll") or 0), False, []
    if law:
        from app.apps.rpg.rules.crime.arrest import can_pay as can_pay_fines, due_after, paid as paid_fines, talkable
        from app.apps.rpg.rules.intrigue.arrests import named

        if (name := named(simulation, law, goods_back=True)) is not None:  # their name is taken down first
            simulation = name.simulation
            scene.changes.extend(name.changes)
            scene.said.append("They write down who you are.")
            combat.pop("guise", None)
            left = due_after(simulation, law, [])
            combat.update(toll=left, talkable=talkable(simulation, law), payable=can_pay_fines(simulation, law, left))
            if name.hostile:  # what they have against that name leaves nothing to pay
                combat.update(toll=0, payable=False, talkable=False)
                scene.said.append("At your name they put the coin aside and draw steel. There are no terms now.")
                scene.report["reason"] = "combat_named"
                return ""
        paid, said = paid_fines(simulation, law)
        scene.said.extend(said)
        short = due_after(simulation, law, paid) > 0  # the goods fetched less than owed
    elif combat.get("fine") is True:
        from app.apps.rpg.foundation.state.coin_book import treasury_of
        from app.apps.rpg.rules.economy.market_trade import market_here, payee

        here = market_here(simulation)  # the watch's town keeps the fine (world-economy.md, 4)
        paid = [PurseChanged(delta_copper=-toll, reason="fine",
                             counterparty=payee(simulation, treasury_of(here) if here else "", "sink:fine"))]
        scene.said.append(f"You pay the fine of {coins(toll, simulation)}, and the watch lets you go.")
    else:
        paid = [PurseChanged(delta_copper=-toll, reason="toll", counterparty="sink:toll")]  # no treasury yet
        scene.said.append(f"You pay the toll of {coins(toll, simulation)}, and they let you pass.")
    if short:  # the arrest stands at what is left, and the turn is the hero's still: to pay it, before anyone strikes
        from app.apps.rpg.rules.crime.arrest import due_after

        combat["toll"] = due_after(simulation, law, paid)
        scene.said.append("The watch still wants the rest: pay it, or go quietly.")
        scene.report["reason"] = "combat_paid_part"
    else:
        if law:  # the record paid off: the evidence chest comes back too
            from app.apps.rpg.rules.crime.dealings import chest_back

            chest, told = chest_back(simulation, law, paid)
            paid = [*paid, *chest]
            scene.said.extend(told)
        _ends(scene, "combat_paid_toll", "paid", why="paid_toll")
    scene.changes.extend(paid)
    return ""


def _to_the_cells(simulation: Mapping[str, Any], combat: Mapping[str, Any], *, asked: bool = False) -> tuple[Any, Any, Any]:
    from app.apps.rpg.rules.crime.cells import jail

    from app.apps.rpg.rules.intrigue.arrests import named

    law = _s(combat.get("law"))
    name = named(simulation, law)
    went, said = jail(name.simulation if name else simulation, law, went_quietly=True, hunters=bool(combat.get("hunters")),
                      asked=asked)
    return name, went, said


def may_go_quietly(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> bool:
    """Whether it is an arrest, by a law with cells to go to, and the hero's turn is still whole."""
    return bool(_s(combat.get("law")) and not hero_turn.acted(combat) and _to_the_cells(simulation, combat)[1])


def go_quietly(scene: Scene, *, asked: bool = False) -> str:
    """The cells (crime-and-law.md, 10), ``asked`` for a hearing before the court (stealth-and-intrigue.md, 13)."""
    name, went, said = _to_the_cells(scene.simulation, scene.combat, asked=asked)
    if went and name:
        went = [*name.changes, *went]
        scene.combat.pop("guise", None)
    if not went:  # a law with no cells to take the hero to (only an authored world's): nothing to go quietly to
        return "There are no cells to take you to. Pay, talk, break away, or fight."
    scene.changes.extend(went)
    scene.said.extend(said)
    heard = asked and any(getattr(change, "awaiting", False) for change in went)
    _ends(scene, "combat_went_quietly", "went_quietly", why="asked_hearing" if heard else "")
    return ""


def bribe(scene: Scene) -> str:
    """The hunters paid off (crime-and-law.md, 11), or the watch: one offence dropped, or bribery added (9)."""
    from app.apps.rpg.rules.crime import bribe as offers, hunters

    simulation, combat, law = scene.simulation, scene.combat, _s(scene.combat.get("law"))
    if combat.get("hunters"):
        offered = hunters.bribe(simulation, law)
    else:
        band = [_s(participant(combat, foe).get("npc_id")) for foe in living_enemy_ids(combat)]
        from app.apps.rpg.rules.intrigue.tie import read_by

        offered = offers.bribe(read_by(simulation, law), law, [npc for npc in band if npc], turn_key=scene.turn_key)
    if offered.refused:
        return " ".join(offered.lines)
    scene.changes.extend(offered.changes)
    scene.said.extend(offered.lines)
    if not combat.get("hunters"):
        from app.apps.rpg.rules.crime.arrest import due_after
        from app.apps.rpg.rules.crime.dealings import chest_back

        from app.apps.rpg.rules.intrigue.tie import arrest_look, owed

        look = arrest_look(simulation, law)
        due = owed(simulation, law, look, pending=offered.changes) if look else due_after(simulation, law, offered.changes)
        if due > 0:
            combat["toll"] = due
            scene.report["reason"] = "combat_bribe_offered"
            _tried(scene)
            return ""
        chest, told = ([], []) if look else chest_back(simulation, law, list(offered.changes))
        scene.changes.extend(chest)
        scene.said.extend(["With nothing more owed, the watch lets you go.", *told])
    _ends(scene, "combat_bribed", "bribed")
    return ""


def avoid(scene: Scene, kind: str) -> str:
    """Slipping past (``sneak``), or talking a foe down (``persuade``, ``deceive``, ``intimidate``), before blows are traded."""
    simulation, combat, law = scene.simulation, scene.combat, _s(scene.combat.get("law"))
    watch = bool(law) and not combat.get("hunters")
    if kind == "sneak" and watch:  # the watch has the hero: no slipping past an arrest (crime-and-law.md, 9)
        return ("The watch has its eye on you: there's no slipping past. Pay, go quietly, talk, break away, or fight.")
    if watch:  # small offences only, and one warning an arrest: then half the fine, paid now or the cells
        from app.apps.rpg.rules.crime.arrest import talkable
        from app.apps.rpg.rules.intrigue.tie import read_by

        if not talkable(read_by(simulation, law), law):
            return "The watch won't be talked out of this. Pay, break away, or fight."
        if combat.get("warned"):
            return "You've had your warning. Pay the fine, or go quietly."
    avoided = _avoid(simulation, combat, kind=kind, turn_key=scene.turn_key)
    if avoided is None:
        foe = _s(participant(combat, living_enemy_ids(combat)[0]).get("name")) or "your foe"
        return f"The {foe} will not be talked to."
    changes, lines, ended, checked = avoided
    scene.changes.extend(changes)
    scene.said.extend(lines)
    scene.rolls.extend(checked)
    if ended == "talked_down" and watch:  # a warning and half the fines: the arrest stands, and the turn is the hero's
        from app.apps.rpg.rules.crime.arrest import due_after, talked_down
        from app.apps.rpg.rules.intrigue.tie import arrest_look, owed, read_by

        warned, said = talked_down(read_by(simulation, law), law)
        look = arrest_look(simulation, law)
        scene.changes.extend(warned)
        scene.said.extend(said)
        combat.update(warned=True, toll=owed(simulation, law, look, pending=warned) if look
                      else due_after(simulation, law, warned))
        scene.report["reason"] = "combat_warned"
        return ""
    tried = "sneak" if kind == "sneak" else "parley"
    scene.report["reason"] = f"combat_{ended or tried + '_failed'}"
    scene.ended = ended
    if ended:
        summoning.over(combat)
        combat.update(active=False, ended_reason=ended)
    else:
        _tried(scene)  # the try was the hero's turn
    return ""


def _barring(combat: Mapping[str, Any]) -> list[str]:
    """The foes no one breaks away from, but one that has no way to the hero (EV-2, a finale)."""
    return [foe for foe in living_enemy_ids(dict(combat))
            if participant(dict(combat), foe).get("no_escape") and not distance.walled_off(combat, foe)]


def may_break_away(combat: Mapping[str, Any]) -> bool:
    """Whether the hero may try it now: ``break_away`` would refuse nothing."""
    pinned = afflictions.has(participant(dict(combat), "player"), "pinned")
    return not (_barring(combat) or pinned or hero_turn.acted(combat))
def handle(scene: Scene) -> str:
    """Food held out to a beast that means no harm (living-nature.md, 5.2): the first try at winning it. Whatever comes of
    it the meeting is over, with no blow struck, unless the beast turns on the hero: then the fight goes on."""
    from app.apps.rpg.rules.nature import winning
    from app.apps.rpg.rules.routines import clock

    simulation, combat = scene.simulation, scene.combat
    foe = winning.willing(simulation, combat)
    if not foe:
        return "Nothing here will take food from your hand: strike, break away, or use something you carry."
    tried = winning.attempted(
        simulation, creature=_s(foe["definition_id"]), level=int(foe.get("level") or 1), rank=_s(foe.get("rank")),
        affixes=tuple(map(_s, _l(foe.get("affixes")))), place_id=winning.place_kept(simulation),
        day=clock(simulation) // 1440, turn_key=scene.turn_key, confirmed=winning.KIND in scene.confirmed)
    if tried.refused:
        scene.asks = (winning.KIND,) if tried.asks else ()
        return tried.refused
    scene.changes.extend(tried.changes)
    scene.said.extend(tried.lines)
    scene.rolls.extend(tried.rolls)
    scene.report["handled"] = True
    if not tried.turned:
        _ends(scene, "combat_handled", "let_pass", why="handled")
        return ""
    for one in living_enemy_ids(combat):  # it, and those with it, mean harm from here on
        participant(combat, one)["context"] = "hunting"
    scene.report["reason"] = "combat_handle_failed"
    _tried(scene)
    return ""


def break_away(scene: Scene) -> str:
    """Out of the fight (combat.md): from one only passing by with no roll; from one with no escape, never, but for a
    foe that has no way to the hero."""
    combat = scene.combat
    foe_ids = living_enemy_ids(combat)
    if barring := _barring(combat):  # EV-2, a finale: breaking away is refused, and no time passes
        return (f"There is no breaking away from {the(_s(participant(combat, barring[0]).get('name')) or 'foe')}: this fight "
                "ends with one of you. Strike, guard, or use something you carry.")
    scene.report["foe_ids"] = foe_ids
    if passing(combat):  # before any blow the hero goes on, with no roll (enemies.md, 3)
        combat.setdefault("combat_log", []).append({"kind": "let_pass", "round": int(combat.get("round") or 1),
                                                    "actor_id": "player"})
        _ends(scene, "combat_let_pass", "let_pass")
        return ""
    if held_fast(scene):
        return PINNED
    if hero_turn.acted(combat):
        return WHOLE_TURN
    hero = participant(combat, "player")
    roll = roll_d20(combat_seed(combat, "flee", "player")).natural
    beside = distance.parted(combat)
    terms = [{"label": "Initiative", "value": int(hero.get("initiative_bonus") or 0)},
             {"label": "No foe beside you", "value": 0 if beside else distance.UNENGAGED_BREAK}]
    total = roll + sum(row["value"] for row in terms)
    needed = 10 + 2 * max([int(participant(combat, foe).get("initiative_bonus") or 0) for foe in foe_ids] or [0])
    # Guardians never leave their post: from them the hero walks away, unpursued (encounters.md).
    unpursued = bool(foe_ids) and all(_s(participant(combat, foe).get("behaviour")) == "guards"
                                      or _s(participant(combat, foe).get("context")) == "defending" for foe in foe_ids)
    escaped = unpursued or total >= needed
    combat.setdefault("combat_log", []).append({"kind": "flee", "round": int(combat.get("round") or 1), "actor_id": "player",
                                                "roll": roll, "total": total, "needed": needed, "escaped": escaped})
    scene.report.update(reason="combat_fled" if escaped else "combat_flee_failed", escaped=escaped)
    scene.rolls.append(die("Break away", roll, bonus=total - roll, against=needed, against_label="Needed",
                           result="success" if escaped else "failure", chosen=True, terms=terms))
    if not escaped:
        _tried(scene)
        return ""
    for foe_id, member_id in [] if unpursued else beside:
        if int(participant(combat, "player").get("hp") or 0) <= 0:
            break
        if int(participant(combat, member_id).get("hp") or 0) <= 0:
            continue
        blow = strike(scene.simulation, combat, scene.conditions, foe_id, member_id, kind="parting_blow",
                      causes=("parting_blow",))
        scene.report.setdefault("parting_blows", []).append({**blow, "parting_blow": True})
    scene.ended = settle(combat) if not living_party_ids(combat) else "fled"
    if scene.ended == "fled":
        summoning.over(combat)
        combat.update(active=False, ended_reason="party_fled")
    return ""


def left_behind(combat: dict[str, Any], foe_ids: list[str]) -> None:
    """A foe the hero broke away from that does not regain all it lost (a boss) is kept as it was left, less what it
    regains (EV-2)."""
    left = _d(combat.get("left"))
    for foe_id in foe_ids:
        foe = participant(combat, foe_id)
        share = float(raw_recovers if (raw_recovers := foe.get("recovers")) is not None else 1.0)
        if share >= 1.0:
            continue
        hp, most = int(foe.get("hp") or 0), int(foe.get("max_hp") or 0)
        left[_s(foe.get("left_key")) or _s(foe.get("definition_id"))] = min(most, hp + math.ceil(round(share * (most - hp), 6)))
    if left:
        combat["left"] = left


__all__ = ["avoid", "blooded", "break_away", "bribe", "can_pay", "carried", "go_quietly", "handle", "left_behind",
           "may_break_away", "may_go_quietly", "passing", "pay"]

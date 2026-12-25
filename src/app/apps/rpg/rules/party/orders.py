"""A member's standing orders (party.md, section 3): what the hero asks of them, and how the line says it."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionOrdered, CompanionReturned
from app.apps.rpg.foundation.state.member_path import POWER_PICK
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.combat.distance import on_the_grid
from app.apps.rpg.rules.combat.fighters import member_shoots
from app.apps.rpg.rules.combat.runtime_core import living_enemy_ids
from app.apps.rpg.rules.health.effects import abed
from app.apps.rpg.rules.party.members import active_members, held_members, limit, member
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.rules.powers.contract import only_leaves

# A companion's standing orders (EV-9: the reading names one), and how the hero's line says it.
ORDERS = {"watch": "keep watch", "guard": "stand guard", "stay": "wait here", "follow": "follow", "scout": "scout ahead",
          "flank": "flank the foe", "back": "hang back", "strike": "strike at"}  # strike: one turn, at a foe named (party.md, 3)
POWER = POWER_PICK  # an order that names one of their powers is this and the power's id (powers.md, 8)


def order(simulation: Mapping[str, Any], npc_id: str, stance: str = "", *, target: str = "", ground: Any = None,
          cell: tuple[int, int] | None = None, unplaced: bool = False) -> RequestOutcome | None:
    """A standing order to a companion, one of ``ORDERS`` (unnamed or unknown: follow); ``None`` when the person
    spoken to is not one (then it is talk). ``stay`` leaves them waiting here, outside the active count; ``follow``
    to one waiting here brings them back (``come_back``), if the party has room (party.md, 3). ``guard`` may name one
    of the party to guard (``target``); ``strike``, or any order naming a foe in the fight, aims their next blow. One
    that names a power of theirs (``power:<id>``) has them use it on their next turn of the fight, on the foe or the one
    of the party named, if any; with no fight on it is used at once, by ``rules/party/powers``.

    On the map (``ground``; fight-tactics.md, 8) ``stay`` is to hold a square, the one named (``cell``) or the one they
    stand on, also when the words named a place there is none of (``unplaced``); ``follow`` calls them back to the
    hero's side; ``back`` keeps them out of the fight, on the map or not; and ``flank`` may name the foe to go round, whom they keep to while that one stands. A new order takes the place of an earlier turn's to mend somebody, and says which standing order it ends."""
    given = _ordered(simulation, npc_id, stance, target=target, ground=ground, cell=cell, unplaced=unplaced)
    fight = _d(_sections.combat_state_of(simulation))
    before = _d(_d(member(simulation, npc_id)).get("power_order"))
    if given is not None and not given.refused:
        given = _in_place_of(simulation, fight, npc_id, given)
    if given is None or given.refused or not before or fight.get("active") is not True or int(
            before.get("round") or 0) in {0, int(fight.get("round") or 1)}:
        return given
    return replace(given, changes=[CompanionOrdered(npc_id=npc_id, order="use a power", stance="power"), *given.changes])


def _in_place_of(simulation: Mapping[str, Any], fight: Mapping[str, Any], npc_id: str, given: RequestOutcome) -> RequestOutcome:
    """The order's line with the standing order it ends in front: "Ines leaves Juno's side and will hang back". Nothing
    for a blow or a power of one turn, after which they go on as they were told, or for the same order again."""
    companion = _d(member(simulation, npc_id))
    name = _s(companion.get("name")) or npc_id
    new = next((change for change in given.changes if isinstance(change, CompanionOrdered)), None)
    if new is None or not given.lines or new.stance in {"strike", "power"}:
        return given
    held, stance, ward = _d(companion.get("hold_at")), _s(companion.get("stance")), _s(companion.get("guards")) or "player"
    square = held.get("cell") if held and fight.get("active") is True and _s(held.get("encounter")) == _s(fight.get("encounter_id")) else None
    ward_name = _s(_d(member(simulation, ward)).get("name")) or "them"
    left = ""
    if square is not None:
        left = "" if new.stance == "hold" and list(new.cell or ()) == list(square) else "leaves the place they held"
    elif stance == "guard" and new.stance == "hold":  # the guard is theirs again once the place is given up
        stands = _d(_d(fight.get("participants")).get(npc_id)).get("cell")
        left = "" if list(new.cell or ()) == list(stands or ()) else (
            "leaves your side" if ward == "player" else f"leaves {ward_name}'s side")
    elif stance == "guard" and (new.stance, new.target or "player") != ("guard", ward):
        left = "stops guarding you" if ward == "player" else f"leaves {ward_name}'s side"
    elif stance != new.stance:
        left = {"back": "stops hanging back", "scout": "stops scouting ahead", "watch": "stops keeping watch",
                "flank": "gives up the flank"}.get(stance, "")
    if not left:
        return given
    return replace(given, lines=[given.lines[0].replace(f"{name} ", f"{name} {left} and ", 1), *given.lines[1:]])


def _ordered(simulation: Mapping[str, Any], npc_id: str, stance: str, *, target: str, ground: Any,
             cell: tuple[int, int] | None, unplaced: bool) -> RequestOutcome | None:
    companion = member(simulation, npc_id)
    if companion is None:
        return None
    stance = stance if stance in ORDERS or stance.startswith(POWER) else "follow"
    name = _s(companion.get("name")) or npc_id
    if npc_id in held_members(simulation):  # and no word of where (stealth-and-intrigue.md, 15)
        return RequestOutcome([], [f"{name} is held."], refused=True, minutes=0)
    if _s(companion.get("waiting_at")):
        if stance == "follow":
            return come_back(simulation, npc_id)
        if _s(companion.get("waiting_at")) != routines.hero_location(simulation):
            return RequestOutcome([], [f"{name} is waiting at {_place(simulation, _s(companion.get('waiting_at')))}."],
                                  refused=True, minutes=0)
        if stance == "stay":
            return RequestOutcome([], [f"{name} is already waiting here."], refused=True, minutes=0)
        return RequestOutcome([], [f"{name} is waiting here: ask them to come with you first."], refused=True,
                              minutes=0)
    fight = _d(_sections.combat_state_of(simulation))
    foes = set(living_enemy_ids(dict(fight))) if fight.get("active") is True else set()
    if stance == "back":
        return RequestOutcome(
            [CompanionOrdered(npc_id=npc_id, order=ORDERS[stance], stance=stance)],
            [f"{name} will hang back{'' if foes else ' in a fight'} and keep away from the foes, striking only one who attacks them."],
            minutes=0)
    if foes and target not in foes:  # named by its kind, as the scene lists it
        from app.apps.rpg.rules.combat.hero_acts import meant

        target = next(iter(meant(fight, target)), target)
    if stance.startswith(POWER):
        return _use(simulation, fight, npc_id, name, stance.removeprefix(POWER), target, ground)
    on_map = ground is not None and fight.get("active") is True and on_the_grid(fight)
    if on_map and stance == "flank" and member_shoots(simulation, npc_id):
        return RequestOutcome([], [f"{name} fights from afar: there is no going round for them."], refused=True, minutes=0)
    if on_map and stance == "flank" and target in foes:  # round the one named, for as long as they stand
        from app.apps.rpg.rules.combat.hero_acts import called

        foe = called(fight, target)
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=ORDERS[stance], stance=stance, target=target,
                                                encounter=_s(fight.get("encounter_id")))],
                              [f"{name} will go round {foe}."], minutes=0)
    if target in foes or stance == "strike":  # their next blow, at the foe named: one turn
        if target not in foes:
            return RequestOutcome([], [f"There is no foe like that for {name} to strike."], refused=True, minutes=0)
        foe = _s(_d(_d(fight.get("participants")).get(target)).get("name")) or "that foe"
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=ORDERS["strike"], stance="strike", target=target)],
                              [f"{name} will go for {foe}."], minutes=0)
    words = ORDERS[stance]
    if stance == "guard" and target and target != "player":
        ward = member(simulation, target)
        if ward is None or target == npc_id or _s(ward.get("waiting_at")):
            return RequestOutcome([], [f"{name} can guard you, or someone travelling with you."], refused=True,
                                  minutes=0)
        ward_name = _s(ward.get("name")) or target
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=f"guard {ward_name}", stance="guard",
                                                target=target)], [_guarding(fight, name, ward_name, on_map)], minutes=0)
    if stance == "guard":
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=words, stance=stance)],
                              [_guarding(fight, name, "you", on_map)], minutes=0)
    if stance == "stay":
        if on_map:
            return _hold(fight, npc_id, name, ground, cell, unplaced)
        if fight.get("active") is True:  # in a fight they fight on: one made to wait would leave it unfinished
            return RequestOutcome([], [f"{name} can wait when the fight is over."], refused=True, minutes=0)
        return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=words, stance=stance,
                                                waiting_at=routines.hero_location(simulation),
                                                since=routines.clock(simulation))],
                              [f"{name} will wait here for you."], minutes=0)
    called_back = {"encounter": _s(fight.get("encounter_id")), "round": int(fight.get("round") or 1)
                   } if on_map and stance == "follow" else {}
    return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=words, stance=stance, **called_back)],
                          [f"{name} comes to your side."] if called_back else [f"{name} will {words}." if stance != "follow" else f"{name} follows your lead."], minutes=0)


def _guarding(fight: Mapping[str, Any], name: str, ward: str, on_map: bool) -> str:
    """What to guard somebody is: on the map only a guard beside them takes their blows (fight-tactics.md, 7)."""
    does = f"{name} will guard {ward}."
    if fight.get("active") is True and not on_map:
        return f"{does} They take the blows meant for {ward} and strike whoever attacks {ward}."
    beside = "you" if ward == "you" else "them"
    return (f"{does} Beside {beside}, {name} takes the blows meant for {ward} and strikes whoever attacks {ward}, or else "
            "whoever is in reach.")


def _hold(fight: Mapping[str, Any], npc_id: str, name: str, ground: Any, cell: tuple[int, int] | None, unplaced: bool
          ) -> RequestOutcome:
    """A square of the map held until another order or the fight's end (fight-tactics.md, 8), or why it can't be."""
    from app.apps.rpg.rules.combat.hero_acts import called

    row = _d(_d(fight.get("participants")).get(npc_id))
    stands = tuple(map(int, row["cell"])) if row.get("cell") else None
    if stands is None or int(row.get("hp") or 0) <= 0:
        return RequestOutcome([], [f"{name} is down." if row and int(row.get("hp") or 0) <= 0 else
                                   f"{name} has nowhere to stand yet."], refused=True, minutes=0)
    if cell is not None and tuple(cell) != stands:
        why, about = ground.why_not_held(fight, npc_id, tuple(cell))
        if why:
            who = "somebody" if about == "somebody" else called(fight, about) if why == "taken" else ""
            line = {"unknown": "You haven't seen what is there.", "blocked": f"{name} can't stand there: the {about} is in the way.",
                    "taken": f"{who[:1].upper()}{who[1:]} {'stand' if who == 'you' else 'stands'} there.",
                    "no_way": f"There is no way there for {name}."}[why]
            return RequestOutcome([], [line], refused=True, minutes=0)
    held = tuple(cell) if cell is not None else stands
    line = f"{name} will hold where they stand." if held == stands else f"{name} will go there and hold it."
    return RequestOutcome([CompanionOrdered(npc_id=npc_id, order="hold here", stance="hold", cell=held,
                                            encounter=_s(fight.get("encounter_id")), round=int(fight.get("round") or 1))],
                          [f"You see no such place to hold. {line}" if unplaced else line], minutes=0)


def can_use_now(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a power asked of a member is used at once: with the hero, on their feet, and no fight on."""
    row = member(simulation, npc_id) or {}
    return not _s(row.get("waiting_at")) and _d(_sections.combat_state_of(simulation)).get("active") is not True


def _use(simulation: Mapping[str, Any], fight: Mapping[str, Any], npc_id: str, name: str, ability_id: str,
         target: str, ground: Any = None) -> RequestOutcome:
    """A power of theirs asked for in a fight: used on their next turn, or why it can't be. On the map one that strikes
    must reach from where they stand; one that mends they walk for (fight-tactics.md, 8)."""
    from app.apps.rpg.rules.combat import afflictions, companion_powers, summoning
    from app.apps.rpg.rules.combat.hero_acts import called
    from app.apps.rpg.rules.party import member_powers
    from app.apps.rpg.rules.powers import leavings, things

    def refused(line: str) -> RequestOutcome:
        return RequestOutcome([], [line], refused=True, minutes=0)

    row = _d(_d(fight.get("participants")).get(npc_id))
    ability = next((held for held in member_powers.held(simulation, npc_id) if _s(held.get("ability_id")) == ability_id), None)
    if ability is None:
        return refused(f"{name} has no power like that.")
    power = _s(ability.get("name"))
    if fight.get("active") is not True or not row:
        return refused(f"There is no fight for {name} to use {power} in.")
    if int(row.get("hp") or 0) <= 0:
        return refused(f"{name} is down.")
    if afflictions.has(row, "silenced"):
        return refused(f"{name} is silenced: no power of theirs can be used until that is over.")
    if ability_id in (row.get("powers_used") or ()):
        return refused(f"{name} has used {power} already in this fight.")
    if member_powers.turned_on_them(simulation, npc_id, ability_id):
        return refused(f"{power} turned on {name} today: it comes back to them at dawn.")
    wanting = things.missing(simulation, ability, npc_id)
    if wanting:
        return refused(wanting)
    use = next((use for use in companion_powers.left_to_them(simulation, fight, npc_id) if use.ability_id == ability_id), None)
    calls = leavings.leaves_of(ability)
    if use is None and calls is not None and calls.summons:
        why = summoning.why_not(simulation, fight, npc_id, calls, power)
        return refused(why or f"{power} does nothing in the middle of a fight.")
    if use is None:
        return refused(f"There is no ground marked out in this fight for {power} to lie on."
                       if only_leaves(ability) else f"{power} does nothing in the middle of a fight.")
    if use.barrier:
        return _shields(simulation, fight, npc_id, name, use, target, ground)
    goes_to, aimed = companion_powers.on_whom(fight, npc_id, use, target, ""), bool(target) and not use.mends
    out = companion_powers.out_of_range(fight, npc_id, target, use, ground) if aimed and target in fight["participants"] else ""
    if out:
        who = called(fight, target)
        return refused(f"{who[:1].upper()}{who[1:]} is too far from {name} for {power}." if out == "far"
                       else f"{name} can't see {who} from there.")
    if use.mends and goes_to and ground is not None and on_the_grid(fight) and not ground.joined(fight, npc_id, goes_to):
        return refused(f"There is no way for {name} to {'you' if goes_to == 'player' else called(fight, goes_to)}.")
    if use.summons and not goes_to:
        return refused(f"There is no free square within {summoning.WITHIN} of {name} for {power}.")
    if not goes_to or not use.mends and not companion_powers.on_whom(fight, npc_id, use, target, "", ground):
        whom = called(fight, target) if target else ""
        return refused(f"{power} can do nothing for or to {whom} now." if whom else f"There is nobody {name} could use {power} on now.")
    at = "" if not target else " on you" if target == "player" else "" if target == npc_id else f" on {called(fight, target)}"
    return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=f"use {power}", stance="power", target=target, power=ability_id,
                                            encounter=_s(fight.get("encounter_id")), round=int(fight.get("round") or 1))],
                          [f"{name} will use {power}{at}."], minutes=0)


def _shields(simulation: Mapping[str, Any], fight: Mapping[str, Any], npc_id: str, name: str, use: Any, target: str,
             ground: Any) -> RequestOutcome:
    """A companion told to raise a barrier: before the hero, or whoever of the party the words name, or against a foe they
    name (fight-tactics.md, 12). Why it can't stand there, where it can't."""
    from app.apps.rpg.rules.combat import companion_powers
    from app.apps.rpg.rules.combat.hero_acts import called

    foe = target if target in set(living_enemy_ids(dict(fight))) else ""
    ward = "you" if foe or target in {"", "player"} else name if target == npc_id else called(fight, target)
    power = _s(use.ability.get("name"))
    cells, why = companion_powers.shields(fight, npc_id, use, target, ground)
    if not cells:
        return RequestOutcome([], [{
            "no_room": f"There is no room for {power}: a foe is before {ward} already.",
            "far": f"{name} is too far from there for {power}, or can't see the place.",
            "no_way": f"There is no way to {ward} for {power} to stand in."}.get(why, f"There is nobody for {power} to stand between.")],
            refused=True, minutes=0)
    return RequestOutcome([CompanionOrdered(npc_id=npc_id, order=f"use {power}", stance="power", target=target, power=use.ability_id,
                                            encounter=_s(fight.get("encounter_id")), round=int(fight.get("round") or 1))],
                          [f"{name} will use {power} before {'themselves' if ward == name else ward}."], minutes=0)


def come_back(simulation: Mapping[str, Any], npc_id: str) -> RequestOutcome:
    """A waiting member asked to come: they come when the hero is where they wait and the party has room."""
    companion = member(simulation, npc_id) or {}
    name = _s(companion.get("name")) or npc_id
    if npc_id in held_members(simulation):
        return RequestOutcome([], [f"{name} is held."], refused=True, minutes=0)
    at = _s(companion.get("waiting_at"))
    if at != routines.hero_location(simulation):
        return RequestOutcome([], [f"{name} is waiting at {_place(simulation, at)}."], refused=True, minutes=0)
    if abed(simulation, npc_id):  # disease-and-medicine.md, section 8
        return RequestOutcome([], [f"{name} is gravely ill, and can't get up to go with you."], refused=True, minutes=0)
    if len(active_members(simulation)) >= limit(simulation):
        return RequestOutcome([], [f"Your party is full: {name} can come when someone else waits or goes."],
                              refused=True, minutes=0)
    return RequestOutcome([CompanionReturned(npc_id=npc_id, limit=limit(simulation))],
                          [f"{name} comes with you again."], minutes=0)


def _place(simulation: Mapping[str, Any], location_id: str) -> str:
    row = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(location_id))
    return _s(row.get("name")) or "the place you left them"


__all__ = ["ORDERS", "POWER", "can_use_now", "come_back", "order"]

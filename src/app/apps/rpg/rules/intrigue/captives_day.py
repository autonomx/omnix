"""What time and a turn do to those who are held (docs/rpg/design/stealth-and-intrigue.md, sections 14 and 15). Pure.

``let_go``: a law lets the hero's helpers go the next morning at eight (each segment of the clock). ``captives_day``: the
day's part: where the road's captors keep a companion and what they want, told the next morning; a companion for whom
nothing was done in fourteen days gets away; an author's last day for somebody held; captors gone once the hero is.
``captives_turn``: the turn's part: the hero comes to where somebody is held, or those who held them are beaten.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import captives_book as CB
from app.apps.rpg.foundation.state.changes import (
    CaptiveFreed,
    CaptiveTaken,
    CaptiveTold,
    CaptorsGone,
    CombatAdvanced,
    CompanionHpChanged,
    CompanionLeft,
    HelpSpent,
    PersonDied,
    RegardChanged,
    StateChange,
)
from app.apps.rpg.rules.intrigue import captives, freeing

DAY = 24 * 60
AWAY_AFTER = 14  # days a companion is held before they get away on their own
LEFT_THERE = "left_captive"
LEFT_THERE_TRUST = -20

Made = tuple[list[StateChange], list[str]]


def _int(value: Any) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _region(simulation: Mapping[str, Any], place_id: str) -> str:
    from app.apps.rpg.rules.ecology import region_of_place

    return region_of_place(simulation, place_id)


def _with_the_hero(simulation: Mapping[str, Any], place_id: str = "") -> bool:
    """Whether somebody let go can be with the hero again: one in the cells has nobody with them, and one a region
    away is waited for."""
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    return not cells.held(simulation) and (not place_id or here == place_id
                                           or _region(simulation, here) == _region(simulation, place_id))


def _back(simulation: Mapping[str, Any], npc_id: str, how: str, *, place_id: str, since: int, rejoin: bool
          ) -> CaptiveFreed:
    from app.apps.rpg.rules.party.members import limit

    return CaptiveFreed(npc_id=npc_id, how=how, place_id=place_id, rejoin=rejoin, limit=limit(simulation),  # type: ignore[arg-type]
                        since=since)


def _room(simulation: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.party.members import active_members, limit

    return len(active_members(simulation)) < limit(simulation)


def let_go(simulation: Mapping[str, Any], *, after: int) -> Made:
    """The helpers a law lets go by the segment's end: with the hero again, or waiting at the jail."""
    changes: list[StateChange] = []
    lines: list[str] = []
    for npc_id, row in sorted(captives.rows(simulation).items()):
        until, place = _int(row.get("until")), _s(row.get("place_id"))
        if row.get("why") != "accomplice" or until > after:
            continue
        near = _with_the_hero(simulation, place)
        changes.append(_back(simulation, npc_id, "served", place_id=place, since=until, rejoin=near))
        name = freeing.name_of(simulation, npc_id)
        lines.append(f"{name} is let go, and is with you again." if near and _room(simulation)
                     else f"{name} is let go, and waits at {freeing.place_name(simulation, place)}.")
    return changes, lines


def _price(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.economy.trade import coins

    ransom = _int(row.get("ransom"))
    return f" They want {coins(ransom, simulation)} for them." if ransom else ""


def _news(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int, here: str) -> Made:
    """Where a companion is held and for how much, told the next morning while the hero is in the region; of those
    whose captors are the world's own, the hero knows where, and is told the price."""
    place = _s(row.get("place_id"))
    taken_on = _int(row.get("since")) // DAY
    if day <= taken_on or _region(simulation, here) != _region(simulation, place):
        return [], []
    said = (f"Word reaches you: {freeing.name_of(simulation, npc_id)} is held at "
            f"{freeing.place_name(simulation, place)}.{_price(simulation, row)}")
    if row.get("known") is not True:
        return [CaptiveTold(npc_id=npc_id, place_id=place, known=True)], [said]
    return [], [said] if day == taken_on + 1 and row.get("ransom") else []


def _away(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], *, now: int, left: bool, here: str
          ) -> Made:
    """A companion back from their captors on their own; ``left``: nothing was done for them, and it shows."""
    from app.apps.rpg.foundation.state.bond import STRAINED_AT
    from app.apps.rpg.rules.party.join import home
    from app.apps.rpg.rules.party.members import bond

    name = freeing.name_of(simulation, npc_id)
    changes: list[StateChange] = []
    stays = True
    if left:
        stays = bond(simulation, npc_id) + LEFT_THERE_TRUST >= STRAINED_AT
        changes += [CompanionHpChanged(npc_id=npc_id, hp=1),
                    RegardChanged(npc_id=npc_id, name=name, delta=LEFT_THERE_TRUST, reason=LEFT_THERE)]
    changes.append(_back(simulation, npc_id, "away", place_id=here or _s(row.get("place_id")), since=now,
                         rejoin=stays and _with_the_hero(simulation)))
    if not stays:
        changes.append(CompanionLeft(npc_id=npc_id, reason="bond", home_id=home(simulation, npc_id)))
        return changes, [f"{name} got away from those who held them, and went home: you never came."]
    return changes, [f"{name} got away from those who held them, hurt, and has found you: you never came." if left
                     else f"{name} got away from those who held them, and has found you."]


def _last_day(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int, here: str) -> Made:
    """An author's day for somebody held (``captive.until_day``, counted from the campaign's first): they are moved,
    or dead. A child is neither."""
    from app.apps.rpg.foundation.state.kinship import minors

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    field = _d(person.get("captive"))
    until, then, place = _int(field.get("until_day")), field.get("then"), _s(row.get("place_id"))
    if row.get("why") != "authored" or until < 1 or day < until - 1 or npc_id in minors(simulation):
        return [], []
    name = freeing.name_of(simulation, npc_id)
    if then == "dead":
        from app.apps.rpg.foundation.state.reducer import reduce
        from app.apps.rpg.rules.family.lives import after_deaths

        deaths: list[StateChange] = [PersonDied(npc_id=npc_id, cause="captivity", place=place, day=day, name=name)]
        made = [*deaths, CaptiveFreed(npc_id=npc_id, how="dead", place_id=place)]
        document, _ = reduce({"simulation_state": dict(simulation)}, made)
        made += after_deaths(_d(_sections.simulation_state_of(document)), deaths)
        return made, [f"{name} is dead: those who held them waited no longer."] if here == place else []
    target = _s(_d(then).get("moved"))
    if not target or target == place:
        return [], []
    moved = CaptiveTaken(npc_id=npc_id, place_id=target, by=_s(row.get("by")), since=_int(row.get("since")),
                         why="authored", ransom=_int(row.get("ransom")))
    return [moved], [f"They have taken {name} away from here."] if here == place else []


def captives_day(simulation: Mapping[str, Any], day: int, *, hero_at: str | None = None) -> Made:
    """The day's part, at its start; ``hero_at`` is "" while the hero is on the road."""
    from app.apps.rpg.rules.party.members import member
    from app.apps.rpg.rules.routines import hero_location

    kept = CB.rows(captives.part(simulation))
    here = hero_location(simulation) if hero_at is None else hero_at
    near, now = hero_location(simulation), day * DAY
    changes: list[StateChange] = []
    lines: list[str] = []
    gone_with: list[str] = []
    for npc_id, row in sorted(kept.items()):
        if row.get("over"):
            continue
        made: Made = ([], [])
        if _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("dead") is True:
            made = [CaptiveFreed(npc_id=npc_id, how="dead", place_id=_s(row.get("place_id")))], []
        elif member(simulation, npc_id) is not None and row.get("why") != "accomplice":
            if captives.of_the_road(row) and not captives.captors(simulation, row):
                made = _away(simulation, npc_id, row, now=now, left=False, here=near)
            elif day - _int(row.get("since")) // DAY >= AWAY_AFTER:
                made = _away(simulation, npc_id, row, now=now, left=True, here=near)
            else:
                made = _news(simulation, npc_id, row, day, near)
        else:
            made = _last_day(simulation, npc_id, row, day, here)
        changes += made[0]
        lines += made[1]
    # the road's captors go once it is over and the hero isn't there, but for those who hold somebody else yet
    busy = {npc for row in kept.values() if not row.get("over") for npc in captives.captors(simulation, row)}
    for npc_id, row in sorted(kept.items()):
        if row.get("over") and here != _s(row.get("place_id")):
            gone = [npc for npc in captives.captors(simulation, row) if npc not in busy and npc not in gone_with]
            gone_with += gone
            changes.append(CaptorsGone(npc_id=npc_id, gone=gone))
    changes += _help_gone(simulation, day)
    return changes, lines


def _help_gone(simulation: Mapping[str, Any], day: int | None) -> list[StateChange]:
    """What a companion brought is no use any more: the hero is out, the helper is gone, or the next day has ended."""
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.party.members import member

    brought = _d(captives.part(simulation).get(CB.HELP))
    if not brought:
        return []
    helper = _s(brought.get("npc_id"))
    if (cells.held(simulation) and member(simulation, helper) is not None and not captives.is_held(simulation, helper)
            and (day is None or day < _int(brought.get("day")) + 2)):
        return []
    return [HelpSpent(used=False)]


def beaten(applied: Sequence[StateChange]) -> dict[str, Any]:
    """The fight the hero won this turn, as it ended; {} for none."""
    last = next((change for change in reversed(applied) if isinstance(change, CombatAdvanced)), None)
    state = _d(last.combat_state) if last is not None else {}
    return state if state.get("active") is False and state.get("ended_reason") == "enemy_side_defeated" else {}


def _foes(state: Mapping[str, Any]) -> set[str]:
    return {_s(_d(row).get("npc_id")) for row in _d(state.get("participants")).values()
            if _d(row).get("side") == "enemy" and _d(row).get("npc_id")}


def captives_turn(simulation: Mapping[str, Any], applied: Sequence[StateChange]) -> Made:
    """The turn's part: what the hero finds where somebody is held, those freed by a fight won over whoever held them,
    whoever they lead come to safety, and help that is no use any more."""
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules.routines import hero_location

    fight = beaten(applied)
    frees = _s(fight.get("frees"))
    if not frees and not any(captives.part(simulation).get(key) for key in (CB.CAPTIVES, CB.LED, CB.HELP)):
        return [], []
    here = hero_location(simulation)
    changes: list[StateChange] = []
    lines: list[str] = []
    prisoner = captives.held(simulation).get(frees) if frees else None
    if prisoner is not None and prisoner.why == "act" and prisoner.place_id == here:  # the guards are down
        changes, lines = freeing.broken_out(simulation, frees)
    foes = _foes(fight)
    groups = group_members(simulation) if foes else {}
    for npc_id, row in sorted(captives.rows(simulation).items()):
        if _s(row.get("place_id")) != here or row.get("why") == "accomplice":
            continue
        theirs = set(captives.captors(simulation, row)) if captives.of_the_road(row) else {
            npc for npc in foes if _s(row.get("by")) in (npc, groups.get(npc))}
        nobody = captives.of_the_road(row) and not theirs  # none of them lives
        if nobody or (foes & (theirs | {_s(row.get("by"))}) and not set(captives.watching(simulation, npc_id)) - foes):
            made, said = freeing.freed(simulation, npc_id, "force")
            led = any(getattr(change, "type", "") == "captive_led" for change in changes)
            changes += [change for change in made if not (led and getattr(change, "type", "") == "captive_led")]
            changes += freeing.grudge(simulation, npc_id, foes & (theirs | {_s(row.get("by"))}))
            lines += said
        elif row.get("known") is not True:
            changes.append(CaptiveTold(npc_id=npc_id, place_id=here, known=True))
            lines.append(f"{freeing.name_of(simulation, npc_id)} is here, held by "
                         f"{captives.holders(simulation, npc_id)}.")
    came, said = freeing.arrived(simulation)
    changes += [*came, *_help_gone(simulation, None)]
    return changes, [*lines, *said]


__all__ = ["AWAY_AFTER", "beaten", "captives_day", "captives_turn", "let_go"]

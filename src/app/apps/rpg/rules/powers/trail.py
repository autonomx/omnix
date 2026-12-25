"""The trail a power leaves in a world whose powers have one (docs/rpg/design/powers.md, section 9, Q-814): kept for each
user and each owner of places, over all the places that owner has. A use that found or opened something there, or was
aimed at the owner's own people or machines there, is one entry, at most one an hour, and is gone after seven days. At
three the owner knows who it was: the entries go, and each of those uses that was an offence with an open case has its
doer named, as a witness would. Nothing else follows by rule. Pure.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import StateChange, TrailChanged
from app.apps.rpg.rules.powers import contract, risk
from app.apps.rpg.rules.routines import clock

HOUR, DAY = 60, 24 * 60
KEPT = 7 * DAY
ENOUGH = 3  # entries that name whoever left them


@dataclass(frozen=True)
class Use:
    """One use of a power, as those who own the place or see it done take it: who used it, where it did its work,
    whether it did anything to the owner's own there, and the act it was, if one."""

    user_id: str
    power: contract.Power
    place: str = ""
    on_owner: bool = False
    act_id: str = ""


def owner_of(world: Mapping[str, Any], place: str) -> str:
    """Whose places it is one of: the group a restricted place belongs to, else whoever owns it; "" for nobody's."""
    from app.apps.rpg.rules import whose_place

    return whose_place.group_of_place(world, place) or whose_place.owner_of(world, place)


def theirs(simulation: Mapping[str, Any], place: str, npc_id: str, creature_kind: str = "") -> bool:
    """Whether someone fought at a place is one of its owner's people there, or one of the machines that stand in it."""
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules import whose_place

    world = _d(_sections.world_model_of(simulation))
    owner = owner_of(world, place)
    if not owner:
        return False
    if creature_kind == "construct" and not npc_id:
        return True
    return bool(npc_id) and (npc_id == owner or npc_id in {*whose_place.household(world, place), *whose_place.workers(world, place)}
                             or group_members(simulation).get(npc_id) == owner)


def entries(simulation: Mapping[str, Any], user_id: str, owner: str) -> list[dict[str, Any]]:
    """The uses that still count against one user with one owner, oldest first."""
    kept = _d(_d(_d(_sections.powers_of(simulation)).get("trails")).get(user_id)).get(owner)
    return [row for row in map(_d, _l(kept)) if clock(simulation) - int(row.get("at") or 0) < KEPT]


def knows(simulation: Mapping[str, Any], owner: str, user_id: str = "player") -> int | None:
    """The minute an owner came to know who had been at work in their places; ``None`` for one who doesn't."""
    at = _d(_d(_d(_sections.powers_of(simulation)).get("known")).get(owner)).get(user_id)
    return at if isinstance(at, int) else None


def found_out(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What somebody the hero speaks to knows of the hero's work in their places, once the trail named them: an owner, or
    one of an owning group; "" for the rest. No rule follows from it: it is theirs to speak of."""
    from app.apps.rpg.rules.consequences import group_members

    group = _s(group_members(simulation).get(npc_id))
    if knows(simulation, npc_id) is not None:
        return "the hero has used powers in their own places without leave: they followed the trail back, or a ward of theirs told them"
    if group and knows(simulation, group) is not None:
        return f"the hero has used powers in {owner_name(simulation, group)}'s places without leave: the trail was followed back, or a ward of theirs saw it"
    return ""


def owner_name(simulation: Mapping[str, Any], owner: str) -> str:
    world = _d(_sections.world_model_of(simulation))
    row = _d(_d(world.get("npcs")).get(owner)) or _d(_d(world.get("groups")).get(owner))
    return _s(row.get("name")) or owner.rsplit(":", 1)[-1].replace("_", " ").replace("-", " ")


def left(simulation: Mapping[str, Any], uses: Sequence[Use]) -> tuple[list[StateChange], list[str]]:
    """What a turn's uses leave with those who own the places they were at work in."""
    world, now = _d(_sections.world_model_of(simulation)), clock(simulation)
    held: dict[tuple[str, str], list[dict[str, Any]]] = {}
    changed: list[tuple[str, str]] = []
    for use in uses:
        if not use.on_owner or risk.of(simulation, use.power) != contract.TRAIL:
            continue
        owner = owner_of(world, use.place)
        if not owner or owner == use.user_id:
            continue
        key = (use.user_id, owner)
        rows = held.setdefault(key, entries(simulation, *key))
        last = rows[-1] if rows else {}
        if last and now - int(last.get("at") or 0) < HOUR:  # at most one an hour; it says which act it was, all the same
            if not use.act_id or last.get("act_id"):
                continue
            rows[-1] = {**last, "act_id": use.act_id}
        else:
            rows.append({"at": now, "place": use.place, "power": use.power.name,
                         **({"act_id": use.act_id} if use.act_id else {})})
        if key not in changed:
            changed.append(key)
    changes: list[StateChange] = []
    lines: list[str] = []
    for user_id, owner in changed:
        rows = held[user_id, owner]
        if len(rows) < ENOUGH:
            changes.append(TrailChanged(user_id=user_id, owner_id=owner, entries=rows))
            continue
        changes += [TrailChanged(user_id=user_id, owner_id=owner, learned_at=now), *_named(simulation, rows)]
        lines.append(f"That was once too often: {owner_name(simulation, owner)} can follow the trail back now, to "
                     f"{'you' if user_id == 'player' else owner_name(simulation, user_id)}.")
    return changes, lines


def _named(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> list[StateChange]:
    """The doer named in every case still open among the uses that were offences."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import record as R
    from app.apps.rpg.rules.intrigue import tie

    kept = L.state(simulation)
    changes: list[StateChange] = []
    for act in (_d(_d(kept.get(LB.ACTS)).get(_s(row.get("act_id")))) for row in rows if row.get("act_id")):
        law_id, incident = _s(act.get("law_id")), R.incident_of(_s(act.get("act_id")))
        case = LB.case(kept, law_id, incident) if law_id else {}
        if case and not case.get("identified") and _s(case.get("status") or "open") == "open":
            if _d(act.get("guise")):  # a trail leads to the one who left it, not to what they wore
                changes += tie.at_once(simulation, act, how="named", pending=changes)
                continue
            changes += R.identify(simulation, law_id=law_id, incident_id=incident, kind=_s(act.get("kind")), how="named",
                                  value=int(act.get("value") or 0), sacred=R.sacred(simulation, act))
    return changes


def _in(minutes: int) -> str:
    count, unit = (round(minutes / DAY), "day") if minutes >= DAY else (max(1, round(minutes / HOUR)), "hour")
    return f"in {count} {unit}{'' if count == 1 else 's'}"


def shown(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The hero's and their companions' trails as the player sees them: with whom, and when each use is gone."""
    trails = _d(_d(_sections.powers_of(simulation)).get("trails"))
    world = _d(_sections.world_model_of(simulation))
    now = clock(simulation)
    return [{"user_id": user_id, "who": "You" if user_id == "player" else owner_name(simulation, user_id), "owner": owner_name(simulation, owner),
             "entries": [{"place": _s(_d(_d(world.get("locations")).get(_s(row.get("place")))).get("name")) or _s(row.get("place")),
                          "power": _s(row.get("power")), "at": row.get("at"), "gone_at": int(row.get("at") or 0) + KEPT,
                          "gone": _in(int(row.get("at") or 0) + KEPT - now)} for row in rows]}
            for user_id in sorted(trails) for owner in sorted(_d(trails[user_id]))
            if (rows := entries(simulation, user_id, owner))]


__all__ = ["ENOUGH", "HOUR", "KEPT", "Use", "entries", "found_out", "knows", "left", "owner_name", "owner_of", "shown", "theirs"]

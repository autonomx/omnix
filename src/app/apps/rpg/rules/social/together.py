"""Who is together, and what comes of it (docs/rpg/design/social-life.md, sections 4 and 5). Pure.

**Together** (``together``): both awake at one place for half an hour, three looks fifteen minutes apart. In a close
place (a building, a place that serves) that is enough; in the open only for those who came to meet, kin, workmates
or a written tie. Being at one place at different hours is nothing.

**Chance encounters** (``encounters``): each active settlement gets as many as it had meetings, each drawn, not
searched for: the seed picks a person, then an hour of their day, then one of those together with them. A draw with
nobody is spent, so a crowd costs no more than a room of three.

**What came of it** (``came_of``): for each meeting that happened and each encounter, one seeded roll picks ``chat``
(by far the most), ``got_on``, ``told`` (one private thing, ``telling.told``), ``helped``, ``argued`` or ``made_up``,
each only when it can (section 5), worked out for each side apart. A chat moves nothing, getting on stops at friend (2), and only help makes a
close friend; an argument names a reason that exists and becomes a ``quarrel`` trouble of whoever reaches -2; making
up brings a side back to 0 and settles its quarrel. Off screen nothing here costs coin, hurts anyone or settles a
trouble that needs coin, goods, a search, a journey or a job: help answers only a quarrel or wanting out.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan, TroubleSettled
from app.apps.rpg.rules.social import meetings as M
from app.apps.rpg.rules.social import ties

DAY = 1440
LOOKS = (0, 15, 30)  # minutes after the start: half an hour together
OUTCOMES = ("chat", "got_on", "told", "helped", "argued", "made_up")
WEIGHTS = {"chat": 60, "got_on": 20, "told": 25, "helped": 10, "argued": 10, "made_up": 15}
GOT_ON_MOST = 2
KIND = 4  # a warmth trait this high helps and forgives
HOT = 4  # a temper this high argues and takes offence
MONTH = 30
ANSWERED_BY_HELP = ("quarrel", "wants_out")


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def close_place(simulation: Mapping[str, Any], place: str) -> bool:
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.meeting_places import _serves

    world = _world(simulation)
    return P.building(world, place) or _serves(_d(_d(world.get("locations")).get(place)))


def _open_ok(simulation: Mapping[str, Any], one: str, other: str, met: bool) -> bool:
    from app.apps.rpg.rules.occupation import workmates

    return (met or other in K.close_kin(simulation, one) or other in workmates(simulation, one)
            or other in ties.authored(simulation, one) or one in ties.authored(simulation, other))


def together(simulation: Mapping[str, Any], one: str, other: str, minute: int, *, met: bool = False,
             looked: dict[int, Any] | None = None) -> str:
    """The place the two are together at from ``minute``, for half an hour, or ""."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.occupation import awake_at

    looked = {} if looked is None else looked
    place = ""
    for offset in LOOKS:
        at = minute + offset
        if at not in looked:
            looked[at] = routines.whereabouts(simulation, at, since=at)
        here, there = looked[at].get(one), looked[at].get(other)
        spot = getattr(here, "location_id", "") or ""
        if not spot or spot != (getattr(there, "location_id", "") or "") or (place and spot != place):
            return ""
        hour = (at % DAY) / 60
        if not (awake_at(simulation, one, hour) and awake_at(simulation, other, hour)):
            return ""
        place = spot
    if not close_place(simulation, place) and not _open_ok(simulation, one, other, met):
        return ""
    return place


# -- what comes of it ------------------------------------------------------------------------------------------------

def _character(simulation: Mapping[str, Any], npc_id: str) -> Any:
    from app.apps.rpg.rules.undertakings.bent import character_of

    return character_of(simulation, npc_id)


def _common(simulation: Mapping[str, Any], one: str, other: str) -> bool:
    from app.apps.rpg.rules.occupation import trades_from

    mine, theirs = _character(simulation, one), _character(simulation, other)
    trade = trades_from(_world(simulation), one)
    return ((mine.leaning is not None and mine.leaning == theirs.leaning) or other in K.close_kin(simulation, one)
            or (bool(trade) and trade == trades_from(_world(simulation), other))
            or (mine.trait("warmth") >= KIND and theirs.trait("warmth") >= KIND))


def _open(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.undertakings.troubles import open_of

    return open_of(simulation, npc_id)


def _quarrel(simulation: Mapping[str, Any], npc_id: str, other: str) -> dict[str, Any]:
    return next((row for row in _open(simulation, npc_id) if row.get("kind") == "quarrel"
                 and _s(row.get("about")) == other), {})


def _reason(simulation: Mapping[str, Any], one: str, other: str) -> str:
    """A reason for an argument that exists: a trouble between them, a debt of one of them, or one trade."""
    from app.apps.rpg.rules.occupation import trades_from

    for npc, them in ((one, other), (other, one)):
        if any(_s(row.get("about")) == them for row in _open(simulation, npc)):
            return "trouble"
    if any(row.get("kind") == "owes" for npc in (one, other) for row in _open(simulation, npc)):
        return "debt"
    trade = trades_from(_world(simulation), one)
    return "trade" if trade and trade == trades_from(_world(simulation), other) else ""


def _can(simulation: Mapping[str, Any], one: str, other: str, day: int) -> dict[str, bool]:
    lowest = min(ties.warmth(simulation, one, other), ties.warmth(simulation, other, one))
    hot = max(_character(simulation, one).trait("temper"), _character(simulation, other).trait("temper")) >= HOT
    troubled = bool(_open(simulation, one) or _open(simulation, other))
    kind = any(_character(simulation, helper).trait("warmth") >= KIND or ties.warmth(simulation, helper, them) >= 2
               for helper, them in ((one, other), (other, one)))
    quarrels = [row for row in (_quarrel(simulation, one, other), _quarrel(simulation, other, one)) if row]
    forgiving = any(_character(simulation, npc).trait("warmth") >= KIND for npc in (one, other)) or any(
        day - int(row.get("since") or 0) >= MONTH for row in quarrels)
    from app.apps.rpg.rules.social.telling import worth

    something = bool(worth(simulation, one, other, day) or worth(simulation, other, one, day))
    return {"chat": True, "got_on": _common(simulation, one, other), "told": something, "helped": troubled and kind,
            "argued": bool(_reason(simulation, one, other)) and (lowest <= -1 or hot),
            "made_up": bool(quarrels) and forgiving}


def _pick(simulation: Mapping[str, Any], one: str, other: str, day: int, key: str) -> str:
    can = _can(simulation, one, other, day)
    rng = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, day, "social:came_of", stable_sub_index(key))
    pool = [outcome for outcome in OUTCOMES if can[outcome]]
    roll = rng.randrange(sum(WEIGHTS[outcome] for outcome in pool))
    for outcome in pool:
        roll -= WEIGHTS[outcome]
        if roll < 0:
            return outcome
    return "chat"


def _enjoyed(simulation: Mapping[str, Any], npc_id: str, key: str) -> bool:
    if _character(simulation, npc_id).trait("warmth") >= 3:
        return True
    return stable_sub_index(f"social:enjoyed:{key}:{npc_id}") % 2 == 0


Step = Callable[[Mapping[str, Any]], list[StateChange]]


def _got_on_side(simulation: Mapping[str, Any], npc: str, them: str, day: int, key: str) -> list[StateChange]:
    if _enjoyed(simulation, npc, key) and ties.warmth(simulation, npc, them) < GOT_ON_MOST:
        return ties.moved(simulation, npc, them, 1, "got_on", day)
    return []


def _helped(simulation: Mapping[str, Any], one: str, other: str, day: int) -> list[StateChange]:
    for helped, helper in ((one, other), (other, one)):
        troubles = _open(simulation, helped)
        kind = _character(simulation, helper).trait("warmth") >= KIND or ties.warmth(simulation, helper, helped) >= 2
        if not troubles or not kind:
            continue
        out = ties.moved(simulation, helped, helper, 1, "helped", day)
        answered = next((row for row in troubles if row.get("kind") in ANSWERED_BY_HELP), None)
        if answered:
            out.append(TroubleSettled(trouble_id=_s(answered.get("id")), how="answered", day=day))
        return out
    return []


def _argued_side(simulation: Mapping[str, Any], npc: str, them: str, why: str, day: int) -> list[StateChange]:
    after = ties.warmth(simulation, npc, them) - 1
    moved = ties.moved(simulation, npc, them, -1, why, day, quarrel=after <= -2)
    if moved and after <= -2 and not _quarrel(simulation, npc, them):
        return [*moved, TroubleBegan(trouble={"id": f"trouble:{day}:{npc}:quarrel:{them}", "who": npc,
                                              "kind": "quarrel", "about": them,
                                              "cause": {"from": "argued", "why": why.split(":", 1)[1]},
                                              "since": day})]
    return moved


def _argued(simulation: Mapping[str, Any], one: str, other: str, day: int) -> list[Step]:
    why = f"argued:{_reason(simulation, one, other)}"
    first = min((one, other), key=lambda npc: (ties.warmth(simulation, npc, other if npc == one else one),
                                               -_character(simulation, npc).trait("temper"), npc))
    second = other if first == one else one
    sides = [(first, second)]
    if _character(simulation, second).trait("temper") >= HOT:  # else the other took no offence
        sides.append((second, first))
    return [lambda now, npc=npc, them=them: _argued_side(now, npc, them, why, day) for npc, them in sides]


def _made_up_side(simulation: Mapping[str, Any], npc: str, them: str, day: int) -> list[StateChange]:
    quarrel = _quarrel(simulation, npc, them)
    warm = _character(simulation, npc).trait("warmth") >= 3
    if not (warm or (quarrel and day - int(quarrel.get("since") or 0) >= MONTH)):
        return []
    out = ties.moved(simulation, npc, them, 0, "made_up", day, to=0) if ties.warmth(simulation, npc, them) < 0 else []
    if quarrel:
        out.append(TroubleSettled(trouble_id=_s(quarrel.get("id")), how="forgiven", day=day))
    return out


def _steps(simulation: Mapping[str, Any], one: str, other: str, day: int, key: str) -> tuple[str, list[Step]]:
    """What came of the two being together: the outcome's name, and its steps, each to be read on the world as the
    one before it left it (``foundation/state/trial.py``)."""
    picked = _pick(simulation, one, other, day, key)
    both = ((one, other), (other, one))
    if picked == "got_on":
        return picked, [lambda now, npc=npc, them=them: _got_on_side(now, npc, them, day, key) for npc, them in both]
    if picked == "told":
        from app.apps.rpg.rules.social.telling import told

        return picked, [lambda now: told(now, one, other, day, key) or told(now, other, one, day, key)]
    if picked == "helped":
        return picked, [lambda now: _helped(now, one, other, day)]
    if picked == "argued":
        return picked, _argued(simulation, one, other, day)
    if picked == "made_up":
        return picked, [lambda now, npc=npc, them=them: _made_up_side(now, npc, them, day) for npc, them in both]
    return "chat", []


def outcome(simulation: Mapping[str, Any], one: str, other: str, day: int, key: str) -> tuple[str, list[StateChange]]:
    """What came of the two being together: the outcome's name and its changes, each side read after the other."""
    from app.apps.rpg.foundation.state.trial import Trial
    from app.apps.rpg.rules.life_stories import causes

    picked, steps = _steps(simulation, one, other, day, key)
    trial, out = Trial(simulation), []
    for step in steps:
        made = causes.stamped(step(trial.now), causes.MEETING, key)
        trial.fold(made)
        out += made
    return picked, out


# -- the day that ended ----------------------------------------------------------------------------------------------

def encounters(simulation: Mapping[str, Any], day: int, settlement: str, people: Sequence[str], count: int,
               out_of_it: set[str], looked: dict[int, Any]) -> list[tuple[str, str, int]]:
    """``count`` chance encounters of ``day`` in ``settlement``: (one, other, minute)."""
    from app.apps.rpg.rules.occupation import awake_at

    rng = rng_for(int(_sections.rng_seed_of(simulation) or 0) % 2**64, day, "social:chance",
                  stable_sub_index(settlement))
    pool = [npc for npc in people if npc not in out_of_it]
    found: list[tuple[str, str, int]] = []
    for _ in range(count):
        if not pool:
            break
        one = pool[rng.randrange(len(pool))]
        hours = [hour for hour in range(24) if awake_at(simulation, one, hour + 0.5)]
        if not hours:
            continue
        minute = day * DAY + hours[rng.randrange(len(hours))] * 60
        from app.apps.rpg.rules import routines

        if minute not in looked:
            looked[minute] = routines.whereabouts(simulation, minute, since=minute)
        spot = getattr(looked[minute].get(one), "location_id", "") or ""
        there = [npc for npc in pool if npc != one and spot
                 and getattr(looked[minute].get(npc), "location_id", "") == spot]
        if not there:
            continue
        other = there[rng.randrange(len(there))]
        if together(simulation, one, other, minute, looked=looked):
            found.append((one, other, minute))
    return found


def came_of(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """What came of ``day``'s meetings and chance encounters (``came_of_folded``'s changes)."""
    return came_of_folded(simulation, day)[0]


def came_of_folded(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], Mapping[str, Any]]:
    """What came of ``day``'s meetings that happened and its chance encounters, each read on the world as the one
    before it left it (a trial fold, so two of them never claim one free row or settle one trouble): a side moves
    once a day at most, and a trouble begins or ends once."""
    from app.apps.rpg.foundation.state.changes import PrivateHeard, TieMoved
    from app.apps.rpg.foundation.state.trial import Trial

    seen: set[tuple[str, ...]] = set()
    out: list[StateChange] = []
    trial = Trial(simulation)
    for key, one, other in pairs(simulation, day):
        for step in _steps(trial.now, one, other, day, key)[1]:
            made: list[StateChange] = []
            for change in step(trial.now):
                mark = ((change.npc_id, change.other_id) if isinstance(change, TieMoved)
                        else ("heard", change.npc_id) if isinstance(change, PrivateHeard)
                        else ("began", _s(change.trouble.get("id"))) if isinstance(change, TroubleBegan)
                        else ("settled", change.trouble_id) if isinstance(change, TroubleSettled) else ())
                if mark and mark in seen:
                    continue
                seen.add(mark)
                made.append(change)
            trial.fold(made)
            out += made
    return out, trial.now


def outcomes(simulation: Mapping[str, Any], day: int) -> list[tuple[str, str, list[StateChange]]]:
    """(key, outcome, changes) for each pair together on ``day``, each against ``simulation`` as it stands."""
    return [(key, *outcome(simulation, one, other, day, key)) for key, one, other in pairs(simulation, day)]


def pairs(simulation: Mapping[str, Any], day: int) -> list[tuple[str, str, str]]:
    """(key, one, other) for each pair together on ``day``: its meetings that happened, then its chance encounters."""
    from app.apps.rpg.rules.undertakings.people import residents

    looked: dict[int, Any] = {}
    out_of_it = M.unavailable(simulation, day)
    found: list[tuple[str, str, str]] = []
    rows = [row for row in M.planned(simulation) if int(row.get("from") or 0) // DAY == day]
    for row in rows:
        who = [npc for npc in map(_s, row.get("who") or ()) if npc not in out_of_it]
        for other in who[1:]:
            if together(simulation, who[0], other, int(row.get("from") or 0), met=True, looked=looked):
                found.append((f"{row.get('id')}:{other}", who[0], other))
    people = residents(simulation)
    from app.apps.rpg.rules.undertakings.choose import active

    for settlement in active(simulation):
        count = sum(1 for row in rows if _s(row.get("id")).startswith(f"meet:{day}:{settlement}:")) or 1
        named = M.adults(simulation, settlement, people.get(settlement) or ())
        for index, (one, other, minute) in enumerate(
                encounters(simulation, day, settlement, named, count, out_of_it, looked)):
            found.append((f"chance:{day}:{settlement}:{index}:{minute}", one, other))
    return found


__all__ = ["OUTCOMES", "came_of", "came_of_folded", "close_place", "encounters", "outcome", "outcomes", "pairs", "together"]

"""Deterministic RPG survival state model.

Bundle BA keeps survival in the real runtime package instead of autoplay
fragment overlays.  The functions here are pure, bounded, and JSON-safe so
session runtime code can persist them directly in ``simulation_state``.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import mapping_copy as _safe_dict
from app.apps.rpg.foundation.state.access import simulation_state_of
from app.apps.rpg.foundation.state.reducer import WATERSKIN_HOLDS as WATERSKIN_DRAUGHTS
from app.apps.rpg.foundation.state.reducer import WATERSKIN_ITEM as WATERSKIN
from app.apps.rpg.rules.dice import die

SURVIVAL_STATE_KEY = "survival"
SURVIVAL_EVENT_LIMIT = 32
SURVIVAL_MIN = 0
SURVIVAL_MAX = 100

DEFAULT_SURVIVAL_STATE: dict[str, Any] = {
    "enabled": True,
    "hunger": 0,
    "thirst": 0,
    "fatigue": 0,
    "last_food_turn": None,
    "last_water_turn": None,
    "last_rest_turn": None,
    "events": [],
    # The body over time (needs.md): minutes each need has gone without past critical and been eased below warning
    # since, minutes awake, attribute points worn by each need, timed effects, today's searches, the water carried.
    "deprived": {"hunger": 0, "thirst": 0},
    "recovering": {"hunger": 0, "thirst": 0},
    "awake_minutes": 0,
    "worn": {},
    "effects": [],
    "foraged": {},
    "waterskin": {"draughts": 0, "quality": "clean"},
}

_NEED_KEYS = ("hunger", "thirst", "fatigue")
# A need presses from here, and is critical from here; the play screen shows these levels and holds no numbers.
NEED_WARNING_AT = 60
NEED_CRITICAL_AT = 85


def need_level(value: int) -> str:
    """How pressing a need of ``value`` is: ``critical``, ``warning`` or ``stable``."""
    return "critical" if value >= NEED_CRITICAL_AT else "warning" if value >= NEED_WARNING_AT else "stable"


def _safe_bool(value: Any, default: bool = True) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on", "enabled"}:
            return True
        if normalized in {"0", "false", "no", "off", "disabled"}:
            return False
    return bool(value)


def _clamp_need(value: Any) -> int:
    try:
        numeric = int(value)
    except (TypeError, ValueError):
        numeric = 0
    return max(SURVIVAL_MIN, min(SURVIVAL_MAX, numeric))


def _bounded_events(events: Iterable[Any]) -> list[dict[str, Any]]:
    bounded: list[dict[str, Any]] = []
    for event in events:
        if not isinstance(event, Mapping):
            continue
        cleaned = dict(event)
        cleaned.setdefault("source", "runtime_survival_state")
        bounded.append(cleaned)
    return bounded[-SURVIVAL_EVENT_LIMIT:]


def normalize_survival_state(value: Any, *, enabled_default: bool = True) -> dict[str, Any]:
    """Return a bounded, JSON-serializable survival normalized.

    Unknown keys are intentionally dropped so the persisted normalized cannot grow
    without bounds or smuggle LLM-generated effects into the runtime contract.
    """
    raw = _safe_dict(value)
    normalized = deepcopy(DEFAULT_SURVIVAL_STATE)  # a fresh copy: the value given is only read
    normalized["enabled"] = _safe_bool(raw.get("enabled"), enabled_default)
    for key in _NEED_KEYS:
        normalized[key] = _clamp_need(raw.get(key, normalized[key]))
    for key in ("last_food_turn", "last_water_turn", "last_rest_turn"):
        turn_value = raw.get(key)
        if turn_value is None or turn_value == "":
            normalized[key] = None
        else:
            try:
                normalized[key] = int(turn_value)
            except (TypeError, ValueError):
                normalized[key] = None
    normalized["events"] = _bounded_events(raw.get("events", []))
    for key in ("deprived", "recovering"):
        held = _safe_dict(raw.get(key))
        normalized[key] = {need: _whole(held.get(need)) for need in ("hunger", "thirst")}
        if _whole(held.get(COLD)):  # Harsh exposure's count (weather-and-seasons.md, 2.3), kept only while it runs
            normalized[key][COLD] = _whole(held.get(COLD))
    normalized["awake_minutes"] = _whole(raw.get("awake_minutes"))
    normalized["worn"] = {need: {attribute: _whole(points) for attribute, points in _safe_dict(by_need).items()
                                 if _whole(points)}
                          for need, by_need in _safe_dict(raw.get("worn")).items() if need in ("hunger", "thirst", COLD)}
    normalized["worn"] = {need: points for need, points in normalized["worn"].items() if points}
    normalized["effects"] = [{"kind": str(row.get("kind")), "expires_at": _whole(row.get("expires_at")),
                              **({"amount": _whole(row.get("amount"))} if _whole(row.get("amount")) else {})}
                             for row in raw.get("effects") or () if isinstance(row, Mapping) and row.get("kind")]
    normalized["foraged"] = {str(place): {"day": _whole(row.get("day")), "food": _whole(row.get("food")),
                                          "water": _whole(row.get("water")),
                                          # gathered raw materials (world-economy.md, 13): kept when there were some
                                          **({"materials": _whole(row.get("materials"))}
                                             if _whole(row.get("materials")) else {})}
                             for place, row in _safe_dict(raw.get("foraged")).items() if isinstance(row, Mapping)}
    skin = _safe_dict(raw.get("waterskin"))
    normalized["waterskin"] = {"draughts": _whole(skin.get("draughts")),
                               "quality": "foul" if skin.get("quality") == "foul" else "clean"}
    return normalized


def _whole(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


# -- the body over time (docs/rpg/design/needs.md; owner decisions Q-76, Q-78 to Q-82) ---------------------------------
# What a stretch of game time does to the hero's body: each need's rise by the hour, going without past critical (worn
# attributes, lost health, death), recovery, and timed effects running out. ``elapse`` is the one function that says
# it, as changes; the turn's body step, the journey, waiting and sleeping all call it.

NEEDS = ("hunger", "thirst", "fatigue")
# Harsh exposure (weather-and-seasons.md, 2.3, Q-268): at Harsh, each awake hour freezing in the open without cold
# protection counts as going without, by its own count kept beside hunger's and thirst's. Every ``EXPOSURE_WEARS`` of
# it wears a point of Strength and of Constitution (at most ``NEVER_WORN_MOST``; it never drains health, so it never
# kills); an hour out of the cold ends it, and each ``WARMED_BACK`` out of it brings a point back.
COLD = "cold"
EXPOSURE_WEARS = 4 * 60
WARMED_BACK = 6 * 60
EXPOSED = frozenset({"awake", "road", "resting"})  # the hours the weather reaches a body; asleep, a rest's own
WITHOUT = ("hunger", "thirst")  # the needs one can go without; fatigue has its own end (a forced sleep, Q-80)
HOUR = 60
DAY = 24 * HOUR
STRENGTH_AND_CONSTITUTION = ("strength", "constitution")
THE_OTHER_FOUR = ("dexterity", "intelligence", "wisdom", "charisma")

# Each need's rise in hundredths of a point a game hour, by what the hero is doing (needs.md, "Needs rise by the hour").
# A town day (16 hours awake, 8 asleep) is hunger 42 and thirst 85; a road day (16 marching, 8 in camp) 50 and 105.
RATES: dict[str, dict[str, int]] = {
    "awake": {"hunger": 210, "thirst": 425, "fatigue": 250},
    "road": {"hunger": 260, "thirst": 550, "fatigue": 260},
    "asleep": {"hunger": 105, "thirst": 210, "fatigue": 0},
    "resting": {"hunger": 210, "thirst": 425, "fatigue": 0},
    "none": {"hunger": 0, "thirst": 0, "fatigue": 0},  # a trade, a word with the game: no needs rise, effects run on
}
SLEPT_THROUGH = 6 * HOUR  # a sleep this long sets the hours awake back to 0
KCAL_PER_POINT = 60  # Q-79: one hunger point; a town day's 42 is about 2,500 kcal
ML_PER_POINT = 30  # one thirst point; a town day's 85 is about 2.5 litres
# Q-78: going without, by share of its span in thousandths: when each group of attributes starts to be worn and how
# often after, and when health starts to drain. The span runs from critical to death.
STAGES: dict[str, dict[str, tuple[int, int]]] = {
    "hunger": {"strength_constitution": (100, 180), "the_other_four": (300, 360)},
    "thirst": {"strength_constitution": (0, 250), "the_other_four": (500, 250)},
}
DRAIN_FROM = {"hunger": 670, "thirst": 500}
TO_CRITICAL = {"hunger": 40 * HOUR, "thirst": 20 * HOUR}  # from 0 awake, without eating or drinking
NEVER_WORN_MOST = 5  # Never: the most points going without wears from an attribute
RECOVER_EVERY = DAY  # each day a need is eased below warning brings back a point it wore, of each attribute
WORN_CONSTITUTION_SHARE = 5  # each worn (or lost) point of Constitution takes this share of most health and stamina
# Q-78, Q-80: going without's own strength by the setting (Off 0, Mild 50, Normal 100, Harsh 150): the time between
# worn points (percent), how much faster fatigue rises (percent), and the fatigue penalty past critical.
WEAR_INTERVAL = {50: 200, 100: 100, 150: 67}
FATIGUE_RISE = {0: 100, 50: 125, 100: 150, 150: 175}
FATIGUE_PENALTY = {0: 0, 50: 1, 100: 2, 150: 3}

# Timed effects (needs.md): what each kind does, defined here, stored on the hero as {kind, expires_at}.
EFFECTS: dict[str, dict[str, Any]] = {
    "well_fed": {"label": "Well fed", "minutes": 6 * HOUR, "attributes": {"constitution": 2},
                 "maximums": {"stamina": 10}, "rank": 1},
    "well_fed_fine": {"label": "Well fed (a fine meal)", "minutes": 8 * HOUR,
                      "attributes": {"strength": 2, "constitution": 2}, "maximums": {"stamina": 20, "hp": 20},
                      "rank": 2},
    "sick": {"label": "Sick", "minutes": DAY, "attributes": {"strength": -2, "constitution": -2},
             "rates": {"thirst": 150}, "healing": 50},
}
WELL_FED = ("well_fed", "well_fed_fine")

# A boost (gear-and-items.md section 8): ``boost:<check kind or stat>`` with an amount, for an hour on the campaign
# clock; a family beside ``EFFECTS``, kept, ended and listed like them, which attributes and factors ignore.
BOOST = "boost:"
BOOST_MINUTES = HOUR


def is_boost(kind: Any) -> bool:
    return isinstance(kind, str) and kind.startswith(BOOST) and len(kind) > len(BOOST)


# A rite kept (belief-and-culture.md, section 6, Q-473): +1 to the creed's check kind for a day, its own family beside
# the boosts, so neither replaces the other; a check reads the larger of the two, never their sum.
KEPT_RITE = "kept_rite:"
KEPT_RITE_MINUTES = 24 * HOUR


def is_kept_rite(kind: Any) -> bool:
    return isinstance(kind, str) and kind.startswith(KEPT_RITE) and len(kind) > len(KEPT_RITE)


def _timed(kind: Any) -> bool:
    """An effect the body keeps and ends by its time: needs.md's, boosts and a rite kept."""
    return kind in EFFECTS or is_boost(kind) or is_kept_rite(kind)


def boost(simulation: Mapping[str, Any], target: str, now: int | None = None) -> int:
    """The running boost to ``target`` (a check kind, ``accuracy`` or ``defense``) at ``now`` (the campaign clock's
    minute when not given); 0 with none."""
    if now is None:
        from app.apps.rpg.rules.routines import clock

        now = clock(simulation)
    return max([int(row.get("amount") or 0) for row in body_of(simulation)["effects"]
                if row["kind"] == f"{BOOST}{target}" and row["expires_at"] > now] or [0])


def kept_rite(simulation: Mapping[str, Any], target: str, now: int | None = None) -> int:
    """The running rite's +1 to ``target`` (a check kind) at ``now``; 0 with none."""
    if now is None:
        from app.apps.rpg.rules.routines import clock

        now = clock(simulation)
    return max([int(row.get("amount") or 0) for row in body_of(simulation)["effects"]
                if row["kind"] == f"{KEPT_RITE}{target}" and row["expires_at"] > now] or [0])


def check_help(simulation: Mapping[str, Any], target: str, now: int | None = None) -> int:
    """What a running effect adds to a check of ``target``: the larger of a boost and a rite kept."""
    return max(boost(simulation, target, now), kept_rite(simulation, target, now))


def kept_rite_gained(simulation: Mapping[str, Any], target: str, *, now: int) -> list[Any]:
    """A rite's effect begun at ``now`` for a day; one at a time (another kind running, nothing)."""
    from app.apps.rpg.foundation.state.changes import EffectGained

    running = {row["kind"] for row in body_of(simulation)["effects"]
               if is_kept_rite(row["kind"]) and row["expires_at"] > now}
    kind = f"{KEPT_RITE}{target}"
    if not target or target == "none" or running - {kind}:
        return []
    return [EffectGained(kind=kind, expires_at=now + KEPT_RITE_MINUTES, amount=1)]


def boost_gained(simulation: Mapping[str, Any], target: str, amount: int, *, now: int) -> list[Any]:
    """A boost begun at ``now``, replacing a weaker one to the same target; nothing when the one running is as strong."""
    from app.apps.rpg.foundation.state.changes import EffectGained

    if amount <= 0 or boost(simulation, target, now) >= amount:
        return []
    return [EffectGained(kind=f"{BOOST}{target}", expires_at=now + BOOST_MINUTES, amount=amount)]


def effect_label(row: Mapping[str, Any]) -> str:
    """How a running effect is named on the play screen."""
    kind = str(row.get("kind") or "")
    if kind == f"{BOOST}points":  # what quickens (combat/quickened.py)
        return f"Quickened +{int(row.get('amount') or 0)}"
    if is_boost(kind):
        return f"{kind.removeprefix(BOOST).replace('_', ' ').capitalize()} +{int(row.get('amount') or 0)}"
    if is_kept_rite(kind):
        return f"A rite kept: {kind.removeprefix(KEPT_RITE).replace('_', ' ')} +{int(row.get('amount') or 0)}"
    return str(EFFECTS.get(kind, {}).get("label") or kind)


def body_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's survival record as the rules read it (normalized; the stored one is never changed)."""
    from app.apps.rpg.foundation.state import access as _sections

    return normalize_survival_state(_sections.survival_of(simulation) or {})


def _setting(simulation: Mapping[str, Any], key: str) -> int:
    from app.apps.rpg.rules.settings import amount

    return amount(simulation, key)


def member_bodies(simulation: Mapping[str, Any]) -> list[tuple[str, str, dict[str, int]]]:
    """The members travelling with the hero, by id and name, with their needs (party.md, 4); none while the
    campaign's needs are off. One told to wait elsewhere takes nothing from the pack and is fed where they wait."""
    from app.apps.rpg.rules.party.members import active_members

    if body_of(simulation).get("enabled") is False:
        return []
    bodies = []
    for row in active_members(simulation):
        npc_id = str(row.get("npc_id") or "")
        needs = _safe_dict(row.get("needs"))
        if npc_id:
            bodies.append((npc_id, str(row.get("name") or npc_id), {need: _clamp_need(needs.get(need)) for need in NEEDS}))
    return bodies


def _member_activity(activity: str, npc_id: str, member_activities: Mapping[str, str] | None) -> str:
    """A member's own activity on a stretch: theirs where the stretch names it, else the hero's (asleep is everyone's:
    a camp sleeps the whole party)."""
    if activity == "asleep" or not member_activities:
        return activity
    return str(member_activities.get(npc_id) or activity)


def at_worst(row: Mapping[str, Any]) -> bool:
    """Whether a member has a need at its worst (critical): they fight at -1 and lose bond each day (party.md, 4)."""
    needs = _safe_dict(row.get("needs"))
    return any(_clamp_need(needs.get(need)) >= NEED_CRITICAL_AT for need in NEEDS)


def members_lived(simulation: Mapping[str, Any], *, now: int, minutes: int, activity: str, key: str,
                  member_activities: Mapping[str, str] | None = None) -> list[Any]:
    """The members' bodies carried along the hero's ``minutes`` (party.md, 4): their needs rise at the hero's rates
    for ``activity``, or each at their own (``member_activities``, by member id: travel-modes.md, section 7), a
    fraction seeded by ``key``, never past the most; nothing is counted going without, so a member never dies of it,
    and never stops the hero's stretch. An illness's or an injury's own rate is read from ``now`` on, piece by piece."""
    from app.apps.rpg.foundation.state.changes import MemberNeedsChanged

    from app.apps.rpg.rules.health import effects as health

    changes: list[Any] = []
    for npc_id, _name, needs in member_bodies(simulation):
        rates = RATES.get(_member_activity(activity, npc_id, member_activities), RATES["awake"])
        rows = health.rows_of(simulation, npc_id)
        edges = [now, *health.cuts(rows, now, now + minutes), now + minutes]
        rise = {need: min(SURVIVAL_MAX - needs[need], sum(
            _accrue(rates[need], until - since, _setting(simulation, need), health.need_rate(rows, need, since),
                    f"member.{need}|{npc_id}|{key}" + (f"|{since}" if len(edges) > 2 else ""))
            for since, until in zip(edges, edges[1:]))) for need in NEEDS}
        if any(rise.values()):
            changes.append(MemberNeedsChanged(npc_id=npc_id, **rise))
    return changes


def going_without(simulation: Mapping[str, Any]) -> int:
    """The strength of going without's effects (Off 0, Mild 50, Normal 100, Harsh 150)."""
    return _setting(simulation, "going_without")


def span(simulation: Mapping[str, Any], need: str) -> tuple[int, bool]:
    """Minutes from critical to death without ``need``'s relief, and whether death never comes (Never: the stages run
    on the default span)."""
    from app.apps.rpg.rules.settings import BY_KEY, NEVER

    key = "food_days" if need == "hunger" else "water_days"
    days = _setting(simulation, key)
    never = days >= NEVER
    if never:
        days = int(BY_KEY[key].default)
    return max(HOUR, days * DAY - TO_CRITICAL[need]), never


def effects_now(simulation: Mapping[str, Any], now: int | None = None) -> list[dict[str, Any]]:
    """The hero's timed effects still running at ``now`` (all of them when ``now`` is not given)."""
    return [row for row in body_of(simulation)["effects"]
            if _timed(row["kind"]) and (now is None or row["expires_at"] > now)]


def worn_points(survival: Mapping[str, Any]) -> dict[str, int]:
    total: dict[str, int] = {}
    for points in _safe_dict(survival.get("worn")).values():
        for attribute, value in _safe_dict(points).items():
            total[attribute] = total.get(attribute, 0) + int(value or 0)
    return total


def effective_attribute(simulation: Mapping[str, Any], attribute: str) -> int:
    """An attribute as play reads it (Q-78): the hero's own, less what going without wore, with what effects add;
    never below 1. Spending points and ability requirements read the hero's own."""
    from app.apps.rpg.foundation.state import access as _sections

    own = int(_safe_dict(_safe_dict(_sections.player_state_of(simulation)).get("stats")).get(attribute) or 10)
    survival = body_of(simulation)
    bonus = sum(int(EFFECTS[row["kind"]].get("attributes", {}).get(attribute, 0)) for row in survival["effects"]
                if row["kind"] in EFFECTS)
    from app.apps.rpg.rules.health import effects as health

    return max(1, own - worn_points(survival).get(attribute, 0) + bonus + health.attribute(simulation, attribute))


def attribute_modifier(simulation: Mapping[str, Any], attribute: str) -> int:
    from app.apps.rpg.rules.rolls import modifier

    return modifier(effective_attribute(simulation, attribute))


def fatigue_penalty(simulation: Mapping[str, Any]) -> int:
    """Q-80: what an exhausted hero takes from every check and attack (from critical fatigue)."""
    if int(body_of(simulation)["fatigue"]) < NEED_CRITICAL_AT:
        return 0
    return FATIGUE_PENALTY.get(going_without(simulation), 0)


def deprived(simulation: Mapping[str, Any]) -> bool:
    """Whether going without presses now: food or water past critical, with its effects on."""
    survival = body_of(simulation)
    return going_without(simulation) > 0 and any(survival[need] >= NEED_CRITICAL_AT for need in WITHOUT)


def healing_share(simulation: Mapping[str, Any], now: int | None = None) -> int:
    """How much of a rest's or the hours' healing takes hold, in percent: none while going without (Q-78), half while
    sick, an illness's own share at ``now``. Potions and a healer's services still heal."""
    if deprived(simulation):
        return 0
    from app.apps.rpg.rules.health import effects as health
    from app.apps.rpg.rules.routines import clock

    survival = body_of(simulation)
    ill = health.healing_share(health.rows_of(simulation), clock(simulation) if now is None else now)
    return min([ill, *(int(EFFECTS[row["kind"]].get("healing", 100)) for row in survival["effects"]
                       if row["kind"] in EFFECTS)])


def rest_relief(simulation: Mapping[str, Any], fatigue: int) -> int:
    """A rest's fatigue relief (negative), halved while going without (Q-78)."""
    return fatigue // 2 if deprived(simulation) else fatigue


def stale_factors(target: Mapping[str, int], simulation: Mapping[str, Any]) -> bool:
    """Whether a stored pool's factor differs from ``target``: worn gear's ``reserve`` that no change has yet set (a
    piece sold while worn, a campaign upgraded wearing a ring of reserve) is set by the next change that looks."""
    from app.apps.rpg.foundation.state import access as _sections

    resources = _safe_dict(_safe_dict(_sections.player_state_of(simulation)).get("resources"))
    return any(int(_safe_dict(resources[pool]).get("factor") or 100) != int(target.get(pool, 100))
               for pool in ("hp", "stamina", "mana") if isinstance(resources.get(pool), Mapping))


def factors(survival: Mapping[str, Any], simulation: Mapping[str, Any], *,
            worn: Mapping[str, str] | None = None) -> dict[str, int]:
    """Each pool's factor in hundredths: worn Constitution takes a share, effects add (needs.md), and so does the worn
    gear's ``reserve`` (gear-and-items.md section 5), read from ``simulation``, which every caller passes (``worn``:
    the slots as an equip or a removal would leave them)."""
    from app.apps.rpg.rules.interactions.equipment_runtime import reserve

    lost = worn_points(survival).get("constitution", 0)
    added: dict[str, int] = {"hp": 0, "stamina": 0, "mana": 0}
    for pool, share in reserve(simulation, worn=worn).items():
        if pool in added:
            added[pool] += int(share)
    for row in survival.get("effects") or ():
        for pool, share in EFFECTS.get(_safe_dict(row).get("kind"), {}).get("maximums", {}).items():
            added[pool] += int(share)
    base = max(5, 100 - WORN_CONSTITUTION_SHARE * lost)
    return {"hp": max(1, base * (100 + added["hp"]) // 100),
            "stamina": max(1, base * (100 + added["stamina"]) // 100),
            "mana": max(1, 100 + added["mana"])}


def _accrue(rate: int, minutes: int, percent: int, mult: int, key: str) -> int:
    """``rate`` hundredths an hour for ``minutes`` at ``percent`` and ``mult`` percent, in whole points: a fraction
    left over is a whole one on a seeded chance its size (``key``), so the rise is right on average and replays."""
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    if rate <= 0 or minutes <= 0 or percent <= 0:
        return 0
    whole, rest = divmod(rate * minutes * percent * mult, 60_000_000)
    return whole + (1 if rest and deterministic_roll(key, 1, 60_000_000) <= rest else 0)


def _due(minutes: int, span_minutes: int, start: int, every: int, interval: int, never: bool) -> int:
    """How many points a group has been worn by after ``minutes`` gone without, by its schedule."""
    first = span_minutes * start // 1000
    if minutes < first or minutes <= 0:
        return 0
    step = max(1, span_minutes * every * interval // 100_000)
    due = 1 + (minutes - first) // step
    return min(due, NEVER_WORN_MOST) if never else due


@dataclass(frozen=True)
class Elapsed:
    """What a stretch of time did to the body: its changes, the minutes it ran (fewer when it stopped or the hero
    died), why it stopped early, and of what the hero died ("" for neither)."""

    changes: list[Any] = field(default_factory=list)
    minutes: int = 0
    stopped: str = ""
    died: str = ""


def _stage(need: str, bar: int, minutes: int, span_minutes: int, never: bool) -> int:
    """How far going without ``need`` has gone: 0 none, 1 critical, 2 first worn, 3 the other four worn, 4 health
    draining, 5 dead."""
    if bar < NEED_CRITICAL_AT and minutes <= 0:
        return 0
    stage = 1
    for group, level in (("strength_constitution", 2), ("the_other_four", 3)):
        if minutes > 0 and minutes >= span_minutes * STAGES[need][group][0] // 1000:
            stage = max(stage, level)
    if not never and minutes > span_minutes * DRAIN_FROM[need] // 1000:
        stage = 4
    if not never and minutes >= span_minutes:
        stage = 5
    return stage


# A journey (or the forced sleep after one) already draining stops this long short of death: a night's time, for
# foraging (``FORAGE_MINUTES``) and more where the hero stops (Q-85); half the drain when that is shorter.
ROAD_SPARE = 8 * 60


def elapse(simulation: Mapping[str, Any], *, now: int, minutes: int, activity: str, turn_key: str,
           segment: str = "", stop_at: str = "", in_fight: bool = False, under: Any = None,
           member_activities: Mapping[str, str] | None = None) -> Elapsed:
    """``minutes`` of game time from ``now`` on the hero's body, doing ``activity`` (a key of ``RATES``), as changes.

    Each hour (or the part left) the needs rise, going without is counted past critical, wears attributes by its
    schedule and drains health toward death at the span's end; a need eased below warning recovers. ``stop_at``
    "stage" stops at the hour a need crosses into a new stage (critical, first worn, the other four, draining,
    death; none with going without's effects Off); "drain" at the minute health would start to drain (else at
    death); "road", a journey's, as "drain", but a need already draining stops ``ROAD_SPARE`` short of death, time
    to find food or water where the hero stops: a journey never kills (Q-85); "spent", the forced sleep after a
    journey or where one stopped, as "road", but one at the minute health would start to drain stays there (the hero
    chose no more of the road). In a fight death waits: the count is held a minute short. A death stops the stretch
    where it falls (``Elapsed.died``).

    The weather (weather-and-seasons.md, 2.3): each awake hour reads the sky over ``under`` (``weather.Under``; the
    hero's place when ``None``) at its own minute: heat raises thirst, wet and cold raise fatigue, by Settings →
    Weather; at Harsh, freezing in the open counts as exposure (``COLD``)."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state.changes import (
        AttributesWorn, BodyClocked, EffectEnded, HpChanged, MaximumsChanged, NeedsChanged,
    )
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    survival = body_of(simulation)
    if minutes <= 0 or survival.get("enabled") is False:
        return Elapsed()
    rates = RATES.get(activity, RATES["awake"])
    strength = going_without(simulation)
    bars = {need: int(survival[need]) for need in NEEDS}
    without = {need: int(survival["deprived"][need]) for need in WITHOUT}
    eased = {need: int(survival["recovering"][need]) for need in WITHOUT}
    worn = {need: dict(survival["worn"].get(need) or {}) for need in WITHOUT}
    spans = {need: span(simulation, need) for need in WITHOUT}
    hp = int(_safe_dict(_safe_dict(_safe_dict(_sections.player_state_of(simulation)).get("resources")).get("hp"))
             .get("current") or 0)
    effects = [row for row in survival["effects"] if _timed(row["kind"])]
    awake = int(survival["awake_minutes"])
    from app.apps.rpg.rules import weather

    weathered = weather.scale(simulation) != "off"
    harsh = weather.scale(simulation) == "harsh"
    protects = weather.protection(simulation) if weathered else frozenset()
    cold, warmed = int(survival["deprived"].get(COLD, 0)), int(survival["recovering"].get(COLD, 0))
    worn[COLD] = dict(survival["worn"].get(COLD) or {})
    start = dict(bars), dict(without), dict(eased), {need: dict(points) for need, points in worn.items()}, awake
    drained = 0
    from app.apps.rpg.rules.health import effects as health

    body = health.rows_of(simulation)  # the illnesses and injuries held, each with its own rates
    turns = health.cuts(body, now, now + minutes)
    ran, stopped, died = 0, "", ""
    # where "drain" and "road" stop: the count a need going without may reach, held there (not one minute more)
    edges: dict[str, int] = {}
    for need in WITHOUT if stop_at in {"drain", "road", "spent"} and strength > 0 else ():
        span_minutes, never = spans[need]
        drain_from = span_minutes * DRAIN_FROM[need] // 1000
        if not never and (without[need] <= drain_from if stop_at == "spent" else without[need] < drain_from):
            edges[need] = drain_from
        elif not never and stop_at in {"road", "spent"}:
            edges[need] = max(without[need], span_minutes - min(ROAD_SPARE, (span_minutes - drain_from) // 2))

    def pressing(need: str) -> bool:
        return strength > 0 and bars[need] >= NEED_CRITICAL_AT

    def staged(need: str) -> int:  # as ``stages`` reads it: Off, or a need below critical, is no stage
        return 0 if not pressing(need) else _stage(need, bars[need], without[need], *spans[need])

    if any(pressing(need) and without[need] >= edge for need, edge in edges.items()):
        stopped = "drain"  # already at the edge: not a minute more
    if activity == "none":  # time the hero spent on nothing of the body (away, a trade): only effects run out
        ran = minutes
    while ran < minutes and not stopped and not died:
        step = min(HOUR, minutes - ran, *(turn - now - ran for turn in turns if turn > now + ran),
                   *(edge - without[need] for need, edge in edges.items() if pressing(need) and without[need] < edge))
        sick = any(row["kind"] == "sick" and row["expires_at"] > now + ran for row in effects)
        pressed = strength > 0 and any(bars[need] >= NEED_CRITICAL_AT for need in WITHOUT)
        before = {need: staged(need) for need in WITHOUT}
        reading = weather.at(simulation, under, now + ran) if weathered and activity in EXPOSED else None
        skies = dict(zip(("thirst", "fatigue"), weather.needs(simulation, reading, protects))) if reading else {}
        exposed = (harsh and reading is not None and activity != "resting" and not reading.sheltered
                   and reading.warmth == "freezing" and "cold" not in protects)
        cold, warmed, worn[COLD] = _exposure(cold, warmed, worn[COLD], step, exposed)
        for need in NEEDS:
            mult = (FATIGUE_RISE.get(strength, 100) if need == "fatigue" and pressed
                    else EFFECTS["sick"]["rates"].get(need, 100) if sick else 100)
            mult = mult * health.need_rate(body, need, now + ran) // 100 if body else mult
            mult = skies[need].of(mult) if need in skies else mult
            bars[need] = min(SURVIVAL_MAX, bars[need] + _accrue(
                rates[need], step, _setting(simulation, need), mult, f"needs.{need}|{turn_key}:{segment}:{ran}"))
        for need in WITHOUT:
            span_minutes, never = spans[need]
            was = without[need]
            if strength <= 0:  # Off: nothing is counted, and what was worn still comes back (below)
                without[need] = 0
            if strength > 0 and bars[need] >= NEED_CRITICAL_AT:
                without[need] += step
                eased[need] = 0
                if in_fight and not never:
                    without[need] = min(without[need], span_minutes - 1)
                if need in edges:  # a need turned critical inside the step may not pass its edge
                    without[need] = min(without[need], edges[need])
            elif bars[need] < NEED_WARNING_AT:
                back = (eased[need] + step) // RECOVER_EVERY - eased[need] // RECOVER_EVERY
                eased[need] += step
                if eased[need] >= RECOVER_EVERY:
                    without[need] = 0
                for _ in range(back):  # a point of each attribute this need wore comes back
                    worn[need] = {attribute: points - 1 for attribute, points in worn[need].items() if points > 1}
            if strength > 0 and without[need] > was:
                interval = WEAR_INTERVAL.get(strength, 100)
                for group, attributes in (("strength_constitution", STRENGTH_AND_CONSTITUTION),
                                          ("the_other_four", THE_OTHER_FOUR)):
                    first, every = STAGES[need][group]
                    more = (_due(without[need], span_minutes, first, every, interval, never)
                            - _due(was, span_minutes, first, every, interval, never))
                    for attribute in attributes if more > 0 else ():
                        worn[need][attribute] = worn[need].get(attribute, 0) + more
                drain_from = span_minutes * DRAIN_FROM[need] // 1000
                if not never and without[need] > drain_from and hp - drained > 0:
                    since = max(was, drain_from)
                    # The health left falls in proportion to the time left, a fraction on a seeded chance its size,
                    # so it reaches 0 about the span's end whether the time comes in hours or in a turn's minutes.
                    whole, rest = divmod((hp - drained) * (without[need] - since), max(1, span_minutes - since))
                    lost = whole + (1 if rest and deterministic_roll(
                        f"drain.{need}|{turn_key}:{segment}:{ran}", 1, max(1, span_minutes - since)) <= rest else 0)
                    # the last point goes only at the span's end: the hero is never left alive at 0 health
                    drained += min(hp - drained - (0 if without[need] >= span_minutes else 1), lost)
                if not never and without[need] >= span_minutes:
                    died = "starved" if need == "hunger" else "parched"
        ran += step
        awake = 0 if activity == "asleep" and ran >= SLEPT_THROUGH else awake + (0 if activity == "asleep" else step)
        after = {need: staged(need) for need in WITHOUT}
        if stop_at == "stage" and any(after[need] > before[need] for need in WITHOUT):
            stopped = "stage"
        elif any(pressing(need) and without[need] >= edge for need, edge in edges.items()):
            stopped = "drain"
    changes: list[Any] = []
    rise = {need: bars[need] - start[0][need] for need in NEEDS}
    if any(rise.values()):
        changes.append(NeedsChanged(**rise))
    without = {**without, **({COLD: cold} if cold else {})}
    eased = {**eased, **({COLD: warmed} if warmed else {})}
    if (without, eased, awake) != (dict(survival["deprived"]), dict(survival["recovering"]), start[4]):
        changes.append(BodyClocked(deprived=without, recovering=eased, awake_minutes=awake))
    worn = {need: points for need, points in worn.items() if points}
    if worn != {need: dict(points) for need, points in survival["worn"].items() if points}:
        changes.append(AttributesWorn(worn=worn))
    if drained:
        changes.append(HpChanged(delta=-drained))
    ended = [row["kind"] for row in effects if row["expires_at"] <= now + ran]
    changes.extend(EffectEnded(kind=kind) for kind in ended)
    kept = [row for row in effects if row["kind"] not in ended]
    was_factors = factors(survival, simulation)
    now_factors = factors({"worn": worn, "effects": kept}, simulation)
    if now_factors != was_factors or stale_factors(now_factors, simulation):
        changes.append(MaximumsChanged(**now_factors))
    changes += members_lived(simulation, now=now, minutes=ran, activity=activity, key=f"{turn_key}:{segment}:{now}",
                             member_activities=member_activities)
    return Elapsed(changes, ran, stopped, died)


def _exposure(cold: int, warmed: int, worn: dict[str, int], step: int, exposed: bool
              ) -> tuple[int, int, dict[str, int]]:
    """Harsh exposure over ``step`` minutes (``COLD``): exposed, the count runs and wears Strength and Constitution
    a point each ``EXPOSURE_WEARS`` (at most ``NEVER_WORN_MOST``); out of the cold, it ends and a worn point comes
    back each ``WARMED_BACK``."""
    if exposed:
        more = (cold + step) // EXPOSURE_WEARS - cold // EXPOSURE_WEARS
        worn = {attribute: min(NEVER_WORN_MOST, worn.get(attribute, 0) + more)
                for attribute in STRENGTH_AND_CONSTITUTION} if more > 0 else worn
        return cold + step, 0, {attribute: points for attribute, points in worn.items() if points}
    if not worn:
        return 0, 0, worn
    back = (warmed + step) // WARMED_BACK - warmed // WARMED_BACK
    worn = {attribute: points - back for attribute, points in worn.items() if points > back}
    return 0, (warmed + step) if worn else 0, worn


def effect_gained(simulation: Mapping[str, Any], kind: str, *, now: int) -> list[Any]:
    """A timed effect begun at ``now`` as changes: a well-fed effect replaces a lesser one and does not undo a
    better; the pools' factors follow (needs.md)."""
    from app.apps.rpg.foundation.state.changes import EffectEnded, EffectGained, MaximumsChanged

    survival = body_of(simulation)
    effects = [row for row in survival["effects"] if row["kind"] in EFFECTS and row["expires_at"] > now]
    changes: list[Any] = []
    if kind in WELL_FED:
        better = [row for row in effects if row["kind"] in WELL_FED
                  and EFFECTS[row["kind"]]["rank"] > EFFECTS[kind]["rank"]]
        if better:
            return []
        for row in effects:
            if row["kind"] in WELL_FED and row["kind"] != kind:
                changes.append(EffectEnded(kind=row["kind"]))
        effects = [row for row in effects if row["kind"] not in WELL_FED]
    effects = [row for row in effects if row["kind"] != kind]
    row = {"kind": kind, "expires_at": now + int(EFFECTS[kind]["minutes"])}
    changes.append(EffectGained(**row))
    new = factors({"worn": survival["worn"], "effects": [*effects, row]}, simulation)
    if new != factors(survival, simulation):
        changes.append(MaximumsChanged(**new))
    return changes


# -- food and drink (needs.md, Q-78, Q-79): sizes in kcal and ml, quality, and the waterskin -----------------------------
QUALITIES = ("spoiled", "poor", "plain", "good", "fine")
QUALITY_RELIEF = {"spoiled": 50, "poor": 75, "plain": 100, "good": 125, "fine": 150}
SIZES_KCAL = {"snack": 300, "meal": 800, "feast": 1500, "ration": 2500}
SIZES_ML = {"cup": 250, "draught": 750}
SICK_CHANCE = {"spoiled": 40, "foul": 30}  # percent: spoiled food, foul water
# A waterskin (``WATERSKIN``) holds 3.75 litres: five draughts (``WATERSKIN_DRAUGHTS``), more than a road day; the
# reducer keeps the water to the skins carried.
FOOD_KINDS = {"food", "meal"}
DRINK_KINDS = {"drink"}


def item_kind(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Food, drink, or something else: the stack's category, or its world item's type."""
    from app.apps.rpg.foundation.state import access as _sections

    world = {str(_safe_dict(row).get("id") or ""): _safe_dict(row)
             for row in _safe_dict(_sections.world_model_of(simulation)).get("items") or ()}
    own = str(item.get("category") or item.get("type") or "").casefold()
    key = str(item.get("definition_id") or item.get("item_id") or item.get("id") or "")
    return own or str(world.get(key, {}).get("type") or "").casefold()


def _world_item(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    # By what it was made from (gear-and-items.md section 3), and the row's own id for a thing made before.
    key = str(item.get("definition_id") or item.get("item_id") or item.get("id") or "")
    return next((_safe_dict(row) for row in _safe_dict(_sections.world_model_of(simulation)).get("items") or ()
                 if str(_safe_dict(row).get("id") or "") == key), {})


def nourishment(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """What eating or drinking ``item`` gives ({} for neither): the need it eases, by how many points (its kcal or
    ml at its quality), its quality, and its kcal or ml. An item's own size and quality come first, then its world
    item's; unsized food is a meal and unsized drink a cup, plain."""
    kind = item_kind(simulation, item)
    if kind not in FOOD_KINDS | DRINK_KINDS:
        return {}
    world = _world_item(simulation, item)
    quality = str(item.get("quality") or world.get("quality") or "plain")
    quality = quality if quality in QUALITY_RELIEF else "plain"
    if kind in FOOD_KINDS:
        kcal = _whole(item.get("kcal") or world.get("kcal")) or SIZES_KCAL["meal"]
        points = max(1, (kcal + KCAL_PER_POINT // 2) // KCAL_PER_POINT)
        need, amount = "hunger", {"kcal": kcal}
    else:
        ml = _whole(item.get("ml") or world.get("ml")) or SIZES_ML["cup"]
        points = max(1, (ml + ML_PER_POINT // 2) // ML_PER_POINT)
        need, amount = "thirst", {"ml": ml}
    # its goods group, for a creed's or a culture's ``eat:`` and ``drink:`` taboos (belief-and-culture.md, 5.1)
    goods = str(item.get("goods_group") or world.get("goods_group") or "")
    return {"need": need, "points": max(1, points * QUALITY_RELIEF[quality] // 100), "quality": quality, **amount,
            **({"goods": goods} if goods else {})}


def eaten(simulation: Mapping[str, Any], fed: Mapping[str, Any], *, now: int, roll_key: str,
          by: str = "") -> tuple[list[Any], str]:
    """Eating or drinking what ``nourishment`` said, as changes, and how it went: the need eased, a good or fine meal's
    well-fed effect, a seeded chance of sickness from spoiled food or foul water. ``by``: how the hero ate (``act``,
    ``counter``, ``pack``), marked on a hunger-easing change only, a drink carrying none (belief-and-culture.md, 6)."""
    from app.apps.rpg.foundation.state.changes import NeedsChanged
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll

    marks = {"by": by if fed["need"] == "hunger" else "", "goods": str(fed.get("goods") or "")}
    changes: list[Any] = [NeedsChanged.model_validate({fed["need"]: -int(fed["points"]), **marks})]
    said = ""
    if fed["need"] == "hunger" and fed["quality"] in ("good", "fine"):
        gained = effect_gained(simulation, "well_fed" if fed["quality"] == "good" else "well_fed_fine", now=now)
        changes += gained
        said = "You feel well fed." if gained else ""
    risk = SICK_CHANCE.get("spoiled" if fed["quality"] == "spoiled" else str(fed.get("water", "")), 0)
    if risk and deterministic_roll(f"sickness|{roll_key}", 1, 100) <= risk:
        changes += effect_gained(simulation, "sick", now=now)
        said = "It turns your stomach: you are sick."
    return changes, said


def waterskins(simulation: Mapping[str, Any]) -> int:
    """How many waterskins the hero carries."""
    from app.apps.rpg.foundation.state import access as _sections

    pack = _safe_dict(_sections.inventory_state_of(_safe_dict(_sections.player_state_of(simulation)))).get("items")
    return sum(int(_safe_dict(item).get("qty", _safe_dict(item).get("quantity", 1)) or 0) for item in pack or ()
               if str(_safe_dict(item).get("item_id") or _safe_dict(item).get("id") or "") == WATERSKIN)


def waterskin_draught(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """A draught from the waterskin, as ``nourishment`` says it ({} when there is none to drink)."""
    skin = body_of(simulation)["waterskin"]
    if skin["draughts"] <= 0 or not waterskins(simulation):
        return {}
    quality = "poor" if skin["quality"] == "foul" else "plain"
    points = SIZES_ML["draught"] // ML_PER_POINT * QUALITY_RELIEF[quality] // 100
    return {"need": "thirst", "points": points, "quality": quality, "ml": SIZES_ML["draught"], "water": skin["quality"]}


def filled(simulation: Mapping[str, Any], *, quality: str = "clean", draughts: int | None = None) -> list[Any]:
    """The waterskin filled (to the brim, or by ``draughts``): water of another kind mixed in makes it all foul."""
    from app.apps.rpg.foundation.state.changes import WaterskinChanged

    room = WATERSKIN_DRAUGHTS * waterskins(simulation)
    skin = body_of(simulation)["waterskin"]
    if room <= 0:
        return []
    now_held = min(room, skin["draughts"] + (room if draughts is None else draughts))
    mixed = "foul" if quality == "foul" or (skin["quality"] == "foul" and skin["draughts"] > 0) else "clean"
    if now_held == skin["draughts"] and mixed == skin["quality"]:
        return []
    return [WaterskinChanged(draughts=now_held, quality=mixed)]


def _expected_rise(simulation: Mapping[str, Any], need: str, minutes: int, activity: str) -> int:
    rate = RATES.get(activity, RATES["awake"])[need]
    return rate * minutes * _setting(simulation, need) // 600_000


def _edible(simulation: Mapping[str, Any], need: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """What the pack holds that eases ``need`` (never a quest item, never spoiled), in the order a journey uses it:
    lowest quality first, fine last, smaller before larger."""
    from app.apps.rpg.foundation.state import access as _sections

    pack = _safe_dict(_sections.inventory_state_of(_safe_dict(_sections.player_state_of(simulation)))).get("items")
    rows = []
    for item in pack or ():
        item = _safe_dict(item)
        fed = nourishment(simulation, item)
        quest = item.get("quest_item") is True or str(item.get("category") or "").casefold() == "quest"
        if fed and fed["need"] == need and fed["quality"] != "spoiled" and not quest:
            rows.append((item, fed))
    return sorted(rows, key=lambda row: (QUALITIES.index(row[1]["quality"]), row[1]["points"]))


def provisions(simulation: Mapping[str, Any], *, minutes: int, activity: str, now: int,
               roll_key: str, hero: bool = True, fed_members: list[tuple[str, str]] | None = None,
               member_activities: Mapping[str, str] | None = None) -> tuple[list[Any], dict[str, int]]:
    """On a journey (needs.md): before a stretch of ``minutes``, the hero eats and drinks from the pack only as much as
    keeps each need's projected value at its end below warning, as far as the pack allows; the waterskin before cups.
    The members with the hero then do the same (party.md, 4); with ``hero`` False, only they do (a turn's time in
    town, where the hero eats by choice), each meal added to ``fed_members`` as (who, what). The changes, and what was
    eaten and drunk by name."""
    from app.apps.rpg.foundation.state.access import world_model_of
    from app.apps.rpg.foundation.state.changes import ItemRemoved, MemberNeedsChanged, WaterskinChanged
    from app.apps.rpg.foundation.state.reducer import reduce

    # Eating changes the hero, never the world: the trial document leaves the world model out (it is the bulk of a
    # campaign, copied at every meal otherwise), and each read sees the world as it is with the hero as fed so far.
    world = world_model_of(simulation)
    document: dict[str, Any] = {"simulation_state": {key: value for key, value in simulation.items()
                                                     if value is not world}}
    owned = False
    changes: list[Any] = []
    used: dict[str, int] = {}
    from app.apps.rpg.rules.belief.course import fasting

    for need in WITHOUT if hero else ():
        if need == "hunger" and fasting(simulation, now):
            continue  # a fasting hero eats nothing inside the fast's day, and still drinks (belief-and-culture.md, 6.2)
        for _ in range(20):  # a stretch is at most a few hours: a handful of meals at most
            sim = {**simulation, **simulation_state_of(document)}
            if body_of(sim)[need] + _expected_rise(sim, need, minutes, activity) < NEED_WARNING_AT:
                break
            draught = waterskin_draught(sim) if need == "thirst" else {}
            if draught:
                skin = body_of(sim)["waterskin"]
                taken: list[Any] = [WaterskinChanged(draughts=skin["draughts"] - 1, quality=skin["quality"])]
                fed, name = draught, "waterskin"
            else:
                choice = _edible(sim, need)
                if not choice:
                    break
                item, fed = choice[0]
                key = str(item.get("item_id") or item.get("id") or "")
                taken, name = [ItemRemoved(item_id=key, quantity=1)], str(item.get("name") or key)
            eased, _said = eaten(sim, fed, now=now, roll_key=f"{roll_key}:{need}:{len(changes)}", by="pack")
            document, _ = reduce(document, [*taken, *eased], owned=owned)
            owned = True  # the first reduce made the copy this one owns
            changes += [*taken, *eased]
            used[name] = used.get(name, 0) + 1
    # Then each member with the hero eats and drinks from the same pack by the same rule (party.md, 4), after the
    # hero: food that keeps their needs below warning, the waterskin before cups. No well-fed meal or sickness.
    for npc_id, member_name, _needs in member_bodies(simulation):
        for need in WITHOUT:
            for _ in range(20):
                sim = {**simulation, **simulation_state_of(document)}
                now_needs = next((body for body_id, _n, body in member_bodies(sim) if body_id == npc_id), {})
                own = _member_activity(activity, npc_id, member_activities)
                if not now_needs or now_needs[need] + _expected_rise(sim, need, minutes, own) < NEED_WARNING_AT:
                    break
                draught = waterskin_draught(sim) if need == "thirst" else {}
                if draught:
                    skin = body_of(sim)["waterskin"]
                    taken = [WaterskinChanged(draughts=skin["draughts"] - 1, quality=skin["quality"])]
                    fed, name = draught, "waterskin"
                else:
                    choice = _edible(sim, need)
                    if not choice:
                        break
                    item, fed = choice[0]
                    key = str(item.get("item_id") or item.get("id") or "")
                    taken, name = [ItemRemoved(item_id=key, quantity=1)], str(item.get("name") or key)
                eased = [MemberNeedsChanged.model_validate({"npc_id": npc_id, need: -int(fed["points"])})]
                document, _ = reduce(document, [*taken, *eased], owned=owned)
                owned = True
                changes += [*taken, *eased]
                used[name] = used.get(name, 0) + 1
                if fed_members is not None:
                    fed_members.append((member_name, name))
    return changes, used


def fills_freely(simulation: Mapping[str, Any], location_id: str) -> bool:
    """Whether water is had for the taking where the hero stands (needs.md): anywhere in a town or a city's district
    (its well), by a river or a lake, at a lake or a port."""
    from app.apps.rpg.foundation.state import access as _sections

    place = _safe_dict(_safe_dict(_safe_dict(_sections.world_model_of(simulation)).get("locations")).get(location_id))
    return forage_table(place)[0] == "free"


def stages(simulation: Mapping[str, Any]) -> dict[str, int]:
    """How far going without each need has gone now (``_stage``): 0 none to 5 dead. A need eased below critical, or
    going without's effects Off, is going without nothing, whatever its kept count (which lasts a day after eating)."""
    survival = body_of(simulation)
    off = going_without(simulation) <= 0
    return {need: 0 if off or survival[need] < NEED_CRITICAL_AT
            else _stage(need, survival[need], survival["deprived"][need], *span(simulation, need))
            for need in WITHOUT}


# -- foraging, filling and boiling (needs.md, Q-76): the ``provision`` mechanic -------------------------------------
FORAGE_MINUTES = 90
FILL_MINUTES = 10
BOIL_MINUTES = 30
CATCH_MINUTES = 60  # catching rain (weather-and-seasons.md, 2.3, Q-280): an hour's action with a waterskin
MELT_MINUTES = 30  # melting snow by a fire, which boils it clean
FORAGES_A_DAY = 2  # a place searched this often for food (and for water) in a day is searched out until the next
FORAGED_FOOD = {"item_id": "item:foraged_food", "name": "Foraged food", "category": "food"}
BUILDINGS = frozenset({"building", "interior", "venue", "room"})
# What a place gives, by the first matching row: water (how: "free", a difficulty, or "" refused; its quality) and
# food (a difficulty, or "" refused). Difficulties are the checks' scale (checks.md): fair is moderate.
_SITES: dict[str, tuple[str, str, str]] = {
    "lake": ("free", "clean", "moderate"), "port": ("free", "clean", "moderate"),
    "ruin": ("hard", "foul", "very_hard"), "cave": ("hard", "foul", "very_hard"),
    "dungeon": ("hard", "foul", "very_hard"), "mine": ("hard", "foul", "very_hard"),
    "grove": ("moderate", "clean", "moderate"), "forest": ("moderate", "clean", "moderate"),
}
_LANDS: dict[str, tuple[str, str, str]] = {
    "river": ("free", "clean", "moderate"), "lake": ("free", "clean", "moderate"),
    "forest": ("moderate", "clean", "moderate"), "hills": ("moderate", "clean", "moderate"),
    "plain": ("moderate", "clean", "moderate"), "temperate": ("moderate", "clean", "moderate"),
    "swamp": ("easy", "foul", "moderate"), "coast": ("hard", "clean", "moderate"),
    "mountain": ("moderate", "clean", "hard"), "tundra": ("moderate", "clean", "hard"),
    "desert": ("very_hard", "clean", "very_hard"), "volcanic": ("very_hard", "clean", "very_hard"),
    "urban": ("hard", "foul", "very_hard"),
}
_TERRAIN_ONLY = frozenset({"temperate", "tundra", "volcanic", "urban"})  # terrains no setting names
_DEFAULT_LAND = ("moderate", "clean", "moderate")  # a place the world says nothing of: open country


@dataclass(frozen=True)
class Provisioned:
    changes: list[Any] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()  # a forage's roll, as its die shows it (dice.md)


def _place(simulation: Mapping[str, Any], location_id: str) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    return _safe_dict(_safe_dict(_safe_dict(_sections.world_model_of(simulation)).get("locations")).get(location_id))


LAND = "land"  # a world model place's ground (``world/map_atlas.place_fields``): kind, site, size, setting, ...


def land_of(place: Mapping[str, Any]) -> dict[str, Any]:
    """A world model place's ground: kind, site, size, setting, terrain, settlement (absent ones "")."""
    return _safe_dict(place.get(LAND))


def forage_table(place: Mapping[str, Any]) -> tuple[str, str, str]:
    """What a place gives by the table (needs.md), its first matching row: (water: "free", a difficulty or "";
    the water's quality; food: a difficulty, or "" when refused, "bought" in a settlement)."""
    place = land_of(place)
    if place.get("settlement"):
        return ("free", "clean", "bought")
    if str(place.get("kind") or "") in BUILDINGS:
        return ("", "clean", "")
    site = str(place.get("site") or "")
    if site in _SITES:
        return _SITES[site]
    setting = str(place.get("setting") or "")
    terrain = str(place.get("terrain") or "")
    if setting in _LANDS and setting not in _TERRAIN_ONLY:
        return _LANDS[setting]
    return _LANDS.get(terrain, _DEFAULT_LAND)


def provision(simulation: Mapping[str, Any], how: str, *, turn_key: str, now: int) -> Provisioned:
    """Foraging for food or water (a seeded Wisdom check, 90 minutes, twice a day a place for each), filling the
    waterskin where water is free (10 minutes), or boiling its water clean (30 minutes)."""
    from app.apps.rpg.foundation.state.changes import Foraged, WaterskinChanged
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.settings import check_shift

    if how == "gather":  # materials at a mine or in a forest (world-economy.md, 13)
        from app.apps.rpg.rules.economy.livelihood import gather

        got = gather(simulation, turn_key=turn_key, now=now)
        return Provisioned(got.changes, got.lines, minutes=got.minutes, refused=got.refused, rolls=got.rolls)
    here = routines.hero_location(simulation)
    water_how, water, food_how = forage_table(_place(simulation, here))
    skin = body_of(simulation)["waterskin"]
    has_skin = waterskins(simulation) > 0
    if how == "boil":
        if not has_skin or skin["draughts"] <= 0 or skin["quality"] != "foul":
            return Provisioned(lines=["You have no foul water to boil."], refused=True)
        return Provisioned([WaterskinChanged(draughts=skin["draughts"], quality="clean")],
                           ["You make a fire and boil your water clean."], minutes=BOIL_MINUTES)
    if how == "fill" and water_how != "free":
        from_sky = _from_the_sky(simulation, here, now=now, has_skin=has_skin)
        if from_sky is not None:
            return from_sky
    if how == "fill" or (how == "forage_water" and water_how == "free"):
        if water_how != "free":
            return Provisioned(lines=["There is no water here to fill from; you would have to search for it."],
                               refused=True)
        if not has_skin:
            drunk, _said = eaten(simulation, {"need": "thirst", "points": SIZES_ML["draught"] // ML_PER_POINT,
                                              "quality": "plain", "ml": SIZES_ML["draught"]}, now=now, roll_key=turn_key)
            return Provisioned(drunk, ["You have no waterskin; you drink your fill here."], minutes=FILL_MINUTES)
        topped = filled(simulation, quality=water)
        if not topped:
            return Provisioned(lines=["Your waterskin is already full."], refused=True)
        return Provisioned(topped, ["You fill your waterskin."], minutes=FILL_MINUTES)
    kind = "water" if how == "forage_water" else "food"
    difficulty = water_how if kind == "water" else food_how
    if difficulty == "bought":
        return Provisioned(lines=["There is nothing to forage here: food is bought in town."], refused=True)
    if not difficulty:
        return Provisioned(lines=[f"There is no {kind} to be found in here."], refused=True)
    if kind == "water" and has_skin and not filled(simulation, quality=water):
        return Provisioned(lines=["Your waterskin is already full; drink from it first."], refused=True)
    day = now // DAY
    searched = _safe_dict(body_of(simulation)["foraged"].get(here))
    if int(searched.get("day", -1)) == day and int(searched.get(kind) or 0) >= FORAGES_A_DAY:
        return Provisioned(lines=[f"You have searched this place for {kind} already today; there is no more to find "
                                  "until tomorrow."], refused=True)
    target = DIFFICULTIES[difficulty] + check_shift(simulation)
    if kind == "food":  # the season and the recent rain (weather-and-seasons.md, 2.3); Off: none
        from app.apps.rpg.rules import weather

        target = weather.forage(simulation, weather.here(simulation, here, now)).of(target)
    from app.apps.rpg.rules import rolls

    natural = rolls.d20(f"forage.{kind}|{turn_key}|{here}").natural
    terms = [rolls.term("Wisdom", attribute_modifier(simulation, "wisdom"))]
    bonus = rolls.total(terms)
    total = natural + bonus
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    changes: list[Any] = [Foraged(location_id=here, day=day, kind=kind)]
    found = total >= target or natural == 20
    shown = (die("Forage for food" if kind == "food" else "Search for water", natural, bonus=bonus, against=target,
                 result="success" if found else "failure", chosen=True, terms=terms),)
    if not found:
        return Provisioned(changes, [f"You search for {kind} ({roll}) and find none."], minutes=FORAGE_MINUTES,
                           rolls=shown)
    if kind == "food":
        from app.apps.rpg.rules.interactions.gear_items import make

        changes.append(make(simulation, FORAGED_FOOD["item_id"], fallback={
            "name": FORAGED_FOOD["name"], "type": FORAGED_FOOD["category"]},
            fields={"kcal": SIZES_KCAL["meal"], "quality": "plain"}))
        return Provisioned(changes, [f"You search for food ({roll}) and find enough for a meal."],
                           minutes=FORAGE_MINUTES, rolls=shown)
    if has_skin:
        changes += filled(simulation, quality=water)
        said = "and fill your waterskin" + (", though the water is foul" if water == "foul" else "")
    else:
        drunk, _said = eaten(simulation, {"need": "thirst", "points": SIZES_ML["cup"] // ML_PER_POINT,
                                          "quality": "poor" if water == "foul" else "plain", "ml": SIZES_ML["cup"],
                                          "water": water}, now=now, roll_key=turn_key)
        changes += drunk
        said = "and drink what you can, having no waterskin"
    return Provisioned(changes, [f"You search for water ({roll}) {said}."], minutes=FORAGE_MINUTES, rolls=shown)


def _from_the_sky(simulation: Mapping[str, Any], here: str, *, now: int, has_skin: bool) -> Provisioned | None:
    """Water where none is free (weather-and-seasons.md, 2.3, Q-280), or ``None`` when the sky gives none (or
    Settings → Weather is Off): rain caught into the waterskin over an hour in the open, filling it by the share of
    that hour it rained hard enough; or snow, where it lies or falls, melted and boiled by a fire in 30 minutes."""
    from app.apps.rpg.rules import weather

    if weather.scale(simulation) == "off":
        return None
    reading = weather.here(simulation, here, now)
    if reading.sheltered:
        return None
    raining = weather.rain_minutes(simulation, reading.region, now, now + 1) > 0
    if not raining and not weather.snowy(reading):
        return None
    if not has_skin:
        return Provisioned(lines=["You have nothing to catch it in." if raining
                                  else "You have nothing to melt the snow into."], refused=True)
    room = WATERSKIN_DRAUGHTS * waterskins(simulation) - body_of(simulation)["waterskin"]["draughts"]
    if room <= 0:
        return Provisioned(lines=["Your waterskin is already full."], refused=True)
    if not raining:
        return Provisioned(filled(simulation), ["You melt snow by a fire and boil it: your waterskin is full."],
                           minutes=MELT_MINUTES)
    caught = weather.rain_minutes(simulation, reading.region, now, now + CATCH_MINUTES)
    draughts = WATERSKIN_DRAUGHTS * waterskins(simulation) * caught // CATCH_MINUTES
    topped = filled(simulation, draughts=draughts) if draughts else []
    if caught >= CATCH_MINUTES:
        said = "You catch the rain for an hour: your waterskin is full." if not topped or draughts >= room else \
            "You catch the rain for an hour."
    else:
        share = {0: "nothing", 1: "a little"}.get(draughts, f"{draughts} draughts")
        said = (f"The rain eases after {caught} minutes; you catch {share}." if draughts < room
                else f"The rain eases after {caught} minutes, but your waterskin is full.")
    return Provisioned(topped, [said], minutes=CATCH_MINUTES)


def graded_items(world_model: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's items with each food's and drink's quality (needs.md): its own when authored, else read from its
    price where it is sold (the dearest offer's, a unit) against the median of its kind's: poor under half, good from
    twice, fine from four times, else plain. Read once, at launch and by the upgrade; prices never change it."""
    def copper(price: Any) -> int:
        price = _safe_dict(price)
        return sum(int(price.get(coin) or 0) * value for coin, value in (("gold", 100), ("silver", 10), ("copper", 1)))

    priced: dict[str, int] = {}
    for rows in _safe_dict(world_model.get("offers")).values():
        for offer in rows if isinstance(rows, list) else ():
            offer = _safe_dict(offer)
            if offer.get("staple") is True:
                continue
            for added in _safe_dict(offer.get("effects")).get("items_added") or ():
                added = _safe_dict(added)
                each = copper(offer.get("price")) // max(1, int(added.get("quantity") or 1))
                key = str(added.get("item_id") or "")
                if key and each > 0:
                    priced[key] = max(priced.get(key, 0), each)
    items = [dict(_safe_dict(row)) for row in world_model.get("items") or ()]
    kinds = {str(row.get("id") or ""): str(row.get("type") or "").casefold() for row in items}
    medians: dict[str, int] = {}
    for group in (FOOD_KINDS, DRINK_KINDS):
        prices = sorted(price for key, price in priced.items() if kinds.get(key) in group)
        for kind in group:
            medians[kind] = prices[len(prices) // 2] if prices else 0
    for row in items:
        kind = kinds.get(str(row.get("id") or ""), "")
        if kind not in FOOD_KINDS | DRINK_KINDS or row.get("quality") in QUALITY_RELIEF:
            continue
        price, middle = priced.get(str(row.get("id") or ""), 0), medians.get(kind, 0)
        row["quality"] = ("plain" if not price or not middle else "poor" if 2 * price < middle
                          else "fine" if price >= 4 * middle else "good" if price >= 2 * middle else "plain")
    return items


def body_words(simulation: Mapping[str, Any]) -> list[str]:
    """The hero's body in words (needs.md), never numbers: hungry or starving, thirsty or parched, weary or exhausted,
    weakened (going without has worn them), well fed, sick."""
    from app.apps.rpg.rules import routines

    body = body_of(simulation)
    if body.get("enabled") is False:
        return []
    words = []
    for need, (warned, critical) in (("hunger", ("hungry", "starving")), ("thirst", ("thirsty", "parched")),
                                     ("fatigue", ("weary", "exhausted"))):
        value = int(body[need])
        if value >= NEED_CRITICAL_AT:
            words.append(critical)
        elif value >= NEED_WARNING_AT:
            words.append(warned)
    if any(worn_points(body).values()):
        words.append("weakened")
    kinds = {row["kind"] for row in effects_now(simulation, routines.clock(simulation))}
    if kinds & set(WELL_FED):
        words.append("well fed")
    if "sick" in kinds:
        words.append("sick")
    return words

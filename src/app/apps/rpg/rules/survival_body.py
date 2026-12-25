"""The body over time: needs, cold, effects and what each hour costs (docs/rpg/design/needs.md)."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import mapping_copy as _safe_dict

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
    if (meal := _safe_dict(raw.get("last_eaten"))).get("name"):  # what a line may ask for again (economy/eaten_again.py)
        normalized["last_eaten"] = {"id": str(meal.get("id") or ""), "name": str(meal["name"]),
                                    "minute": _whole(meal.get("minute"))}
    told = {need: str(level) for need, level in _safe_dict(raw.get("supplies")).items()
            if need in ("hunger", "thirst") and level in ("low", "gone")}
    if told:  # what the party was last told of its food and drink (rules/party/supplies.py)
        normalized["supplies"] = told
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


def stages(simulation: Mapping[str, Any]) -> dict[str, int]:
    """How far going without each need has gone now (``_stage``): 0 none to 5 dead. A need eased below critical, or
    going without's effects Off, is going without nothing, whatever its kept count (which lasts a day after eating)."""
    survival = body_of(simulation)
    off = going_without(simulation) <= 0
    return {need: 0 if off or survival[need] < NEED_CRITICAL_AT
            else _stage(need, survival[need], survival["deprived"][need], *span(simulation, need))
            for need in WITHOUT}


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
    if kinds & set(WELL_FED) and int(body["hunger"]) < NEED_WARNING_AT:  # "hungry ... and well fed" said both at once
        words.append("well fed")
    if "sick" in kinds:
        words.append("sick")
    return words

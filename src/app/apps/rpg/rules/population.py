"""A town's people, made when the hero first arrives (docs/rpg/design/population.md; roadmap §7 Q-25 to Q-29). Pure.

A town (or a city world's district: the *unit*) is peopled once per world by a model's answer, checked here: the unit
whole (enough people, a trader for every kind of trade a place lacks) and each person alone (dropped when wrong).
Prices are code's, from the world's own offers of the kind; a seller's goods are plain things made from the model's
name and line (Q-29). The checked package is the world's, shared by its campaigns; each campaign folds it in as a
proposal (``population``), a slice of people a turn, as ``PopulationFolded``. A made person is *light* (a name, a
job, a line, a day) until the hero gets involved with them; then the game master deepens them (``gm_deepen``):
goals, a secret and what they know, folded in with ``PersonDeepened``.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, coin_book
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.foundation.state.sections import COIN_WORTH, Purse, copper_in
from app.apps.rpg.rules.consequences import names_a_secret_here
from app.apps.rpg.rules.dialogue.profiles import checked_profile
from app.apps.rpg.foundation.state.changes import (
    GoalAdded, HolderOpened, KnowledgeAdded, PersonDeepened, PersonProfiled, PopulationFolded, SecretAdded,
    StateChange,
)
from app.apps.rpg.rules.economy.markets import open_seller, opening_for
from app.apps.rpg.rules.family.ages import band_by_words, born_from_age
from app.apps.rpg.rules.routines import HOME, clock, sleep_state

# How many named people a unit holds, its author's included (Q-26: a setting of the world, by default by size).
DEFAULT_COUNT = {"hamlet": 5, "village": 10, "town": 30, "district": 25, "city": 80}
DENSITY = {"sparse": 0.5, "normal": 1.0, "busy": 1.5}
MAX_COUNT = 120
# What a made trader may sell, and what a place's role says it trades (a place's own ``services`` say it too).
TRADE_KINDS = ("drink", "lodging", "meal", "shop_goods")
ROLE_TRADES = {"inn": ("drink", "meal", "lodging"), "market": ("shop_goods",), "smithy": ("shop_goods",),
               "forge": ("shop_goods",), "healer": ("shop_goods",)}
PARTS = {"night": (0, 6), "morning": (6, 12), "afternoon": (12, 18), "evening": (18, 24)}
MAX_CROWD = 300
CAPS = {"name": 48, "job": 60, "line": 200, "household": 60, "doing": 100, "item": 60, "item_description": 160,
        "hire": 200}
HIRE_MOST_PAY = 200  # meals' worth a made person may offer (guilds-and-fixers.md, 7)
HIRE_MOST_COUNT = 6
MAX_SELLS = 6
MAX_STEPS = 8
# What a kind costs when the world sells nothing of it, in copper; a value word moves it.
FALLBACK_COPPER = {"drink": 3, "meal": 6, "lodging": 50, "shop_goods": 20}
VALUE = {"cheap": 0.5, "ordinary": 1.0, "dear": 2.0}
COPPER = COIN_WORTH
# The unit whole may run this many people short of what it was asked for (the spike's answers ran one short).
SHORT_BY = 2
# People a turn folds in (people written once, a slice a turn: §7's byte budget), traders first.
SLICE = 8


def unit_count(size: str, density: str = "normal", *, authored: int = 0) -> int:
    """How many named people a unit holds (its author's among them), by its size and the world's density."""
    count = round(DEFAULT_COUNT.get(size, DEFAULT_COUNT["town"]) * DENSITY.get(density, 1.0))
    return max(authored, min(MAX_COUNT, count))


def trades_wanted(role: str, services: Sequence[str]) -> list[str]:
    """The kinds of trade a place is for, by its role and its own services."""
    return sorted(set(ROLE_TRADES.get(role, ())) | (set(TRADE_KINDS) & {_s(service) for service in services}))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")[:50] or "x"


def _hash(text: str, size: int) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:size]


def person_id(unit_id: str, name: str) -> str:
    """A made person's id: the world's, the same in every campaign (``pop:<unit hash>:<name>-<name hash>``). The
    name's hash keeps names in any script, or differing only in accents or punctuation, apart."""
    return f"pop:{_hash(unit_id, 8)}:{_slug(name)}-{_hash(' '.join(name.casefold().split()), 6)}"


def _copper(price: Mapping[str, Any]) -> int:
    return copper_in(price)


def _coins(total: int) -> dict[str, int]:
    return Purse.of_copper(total).model_dump()


def price_for(world_model: Mapping[str, Any], kind: str, value: str = "ordinary") -> dict[str, int]:
    """What a made seller asks for a thing of ``kind``: the middle of the world's own prices for the kind (else a
    plain fallback), moved by how dear the model says it is. Never the model's number. A made seller's goods are plain
    things without numbers (Q-29), so they go by what a meal costs, not by the world's goods, which are mostly arms and
    gear: a paper lantern cost what an armoured vest did."""
    if kind == "shop_goods":
        meal = _middle_price(world_model, "meal")
        return _coins(max(1, round(meal * FALLBACK_COPPER[kind] / FALLBACK_COPPER["meal"] * VALUE.get(value, 1.0))))
    return _coins(max(1, round(_middle_price(world_model, kind) * VALUE.get(value, 1.0))))


def _middle_price(world_model: Mapping[str, Any], kind: str) -> int:
    prices = sorted(_copper(_d(_d(offer).get("price"))) for rows in _d(world_model.get("offers")).values()
                    for offer in _l(rows) if _s(_d(offer).get("service_kind")) == kind
                    and _d(offer).get("staple") is not True)  # the stall's staples follow the world's prices
    prices = [price for price in prices if price > 0]
    return prices[len(prices) // 2] if prices else FALLBACK_COPPER.get(kind, 10)


def _hours(step: Mapping[str, Any]) -> tuple[int, int] | None:
    try:
        start, end = int(step.get("from_hour")), int(step.get("to_hour"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if not (0 <= start <= 24 and 0 <= end <= 24) or start == end or start % 24 == end % 24 and (start, end) != (0, 24):
        return None  # a whole day (0 to 24) is one step: a child or an elder at home
    return start % 24, end if end else 24


def _day(steps: Sequence[Any], where_ok: set[str]) -> tuple[list[dict[str, Any]], str]:
    """A person's day as routine steps over the unit's places and home: checked, gaps filled at home, adjoining steps
    at one place merged. Why not, when a step is wrong."""
    hours: list[tuple[str, str] | None] = [None] * 24
    for raw in list(steps)[:24]:
        step = _d(raw)
        span = _hours(step)
        where = _s(step.get("where") or step.get("location_id"))
        if span is None or where not in where_ok:
            return [], "a step of their day is not an hour range at one of the unit's places"
        start, end = span
        for hour in (range(start, end) if end > start else [*range(start, 24), *range(0, end)]):
            if hours[hour] is not None:
                return [], "their day's steps overlap"
            hours[hour] = (where, _s(step.get("doing") or step.get("activity"))[:CAPS["doing"]])
    filled = [slot or (HOME, "at home") for slot in hours]
    merged: list[dict[str, Any]] = []
    for hour, (where, doing) in enumerate(filled):
        if merged and merged[-1]["where"] == where and merged[-1]["to_hour"] == hour:
            merged[-1]["to_hour"] = hour + 1
        else:
            merged.append({"from_hour": hour, "to_hour": hour + 1, "where": where, "doing": doing})
    if len(merged) > 1 and merged[0]["where"] == merged[-1]["where"] and merged[-1]["to_hour"] == 24:
        merged[0]["from_hour"] = merged.pop()["from_hour"]  # a step past midnight wraps (rules/routines.py)
    if len(merged) > MAX_STEPS:
        return [], "their day has too many parts"
    return merged, ""


def _sells(person: Mapping[str, Any], world_model: Mapping[str, Any]) -> list[dict[str, Any]]:
    sold: list[dict[str, Any]] = []
    for raw in _l(person.get("sells"))[:MAX_SELLS]:
        row = _d(raw)
        kind, name = _s(row.get("kind")), _s(row.get("name")).strip()[:CAPS["item"]]
        if kind not in TRADE_KINDS or not name or any(name.casefold() == _s(seen["name"]).casefold() for seen in sold):
            continue
        sold.append({"kind": kind, "name": name, "description": _s(row.get("description")).strip()[:CAPS["item_description"]],
                     "price": price_for(world_model, kind, _s(row.get("value")))})
    return sold


def _hire(raw: Any, inputs: Mapping[str, Any]) -> dict[str, Any]:
    """A made person's ``hire`` as the world keeps it (guilds-and-fixers.md, 7), or {} when it fails a check: a
    summary, pay in meals (1 to ``HIRE_MOST_PAY``) and a creature of the digest's to beat, 1 to ``HIRE_MOST_COUNT``.
    A hire that fails is dropped alone; the person is kept."""
    row = _d(raw)
    summary = " ".join(_s(row.get("summary")).split())[:CAPS["hire"]]
    creature = _s(row.get("creature"))
    known = {_s(_d(item).get("id")) for item in _l(inputs.get("creatures"))}
    try:
        pay, count = int(row.get("pay") or 0), int(row.get("count") or 1)
    except (TypeError, ValueError):
        return {}
    if not summary or creature not in known or not 1 <= pay <= HIRE_MOST_PAY or not 1 <= count <= HIRE_MOST_COUNT:
        return {}
    return {"summary": summary, "pay": pay, "done_when": {"kind": "defeat", "subject": creature, "count": count}}


def checked_package(answer: Mapping[str, Any], inputs: Mapping[str, Any],
                    world_model: Mapping[str, Any]) -> tuple[dict[str, Any] | None, list[str], str]:
    """The model's answer for a unit as the world keeps it, the people it dropped (and why), and why the unit fails
    when it does (then there is no package, and the unit is tried again later).

    ``inputs`` is what the unit is: ``unit`` (``id``, ``kind``, ``size``, ``anchor``, ``places``), ``make`` (how many
    to make), ``places`` (``id``, ``missing``: the kinds of trade it lacks a seller for), ``authored`` (its author's
    people: ``name``), ``names_taken`` and ``secrets`` (the world's text no name may echo)."""
    unit = _d(inputs.get("unit"))
    places = [_s(place) for place in _l(unit.get("places")) if _s(place)]
    where_ok = {*places, HOME}
    make = max(0, int(inputs.get("make") or 0))
    needs = {(_s(_d(row).get("id")), _s(kind)) for row in _l(inputs.get("places")) for kind in _l(_d(row).get("missing"))}
    taken = {_s(name).casefold() for name in _l(inputs.get("names_taken")) if _s(name)}
    firsts = {_s(row.get("name")).split()[0].casefold() for row in map(_d, _l(inputs.get("authored"))) if _s(row.get("name"))}
    secrets = " ".join(_s(text) for text in _l(inputs.get("secrets"))).casefold()
    kept: list[dict[str, Any]] = []
    dropped: list[str] = []
    numbered: dict[int, str] = {}  # each kept person's number in the call's list (1 first), for ties' ``of``
    asked_ties: dict[str, tuple[str, Any]] = {}
    for number, raw in enumerate(_l(_d(answer).get("people")), start=1):
        person = _d(raw)
        name = " ".join(_s(person.get("name")).split())
        why = ("no name" if not name else
               "its name is too long" if len(name) > CAPS["name"] else
               "its name is taken" if name.casefold() in taken else
               "an authored person has its first name" if name.split()[0].casefold() in firsts else
               "its name is in a secret" if len(name) > 3 and name.casefold() in secrets else
               "its workplace is not one of the unit's places" if _s(person.get("workplace")) not in where_ok else "")
        day: list[dict[str, Any]] = []
        if not why:
            day, why = _day(_l(person.get("day")), where_ok)
        if why:
            dropped.append(f"{name or '?'}: {why}")
            continue
        workplace = _s(person.get("workplace"))
        npc_id = person_id(_s(unit.get("id")), name)
        if any(row["id"] == npc_id for row in kept):
            dropped.append(f"{name}: another has their id")
            continue
        sells = _sells(person, world_model) if workplace != HOME else []
        taken.add(name.casefold())
        # Who they are, the world's like their name (real-people.md, 1): kept only as the checks allow; without it
        # they are read at 3 until the profile job writes one.
        profile, _ = checked_profile(_d(person.get("profile")), world_model, _l(inputs.get("secrets")))             if isinstance(person.get("profile"), Mapping) else ({}, "")
        age = _age(person.get("age"))
        hire = _hire(person.get("hire"), inputs) if age is None or age >= ADULT_YEARS else {}  # never a child's
        numbered[number] = npc_id
        if _s(person.get("tie")):
            asked_ties[npc_id] = (_s(person.get("tie")), person.get("of"))
        kept.append({"id": npc_id, "name": name, **pronouns.for_made(person, person.get("line")),
                     **({"age": age} if age is not None else {}),
                     "job": _s(person.get("job")).strip()[:CAPS["job"]], "workplace": workplace,
                     "household": _s(person.get("household")).strip()[:CAPS["household"]],
                     "line": _s(person.get("line")).strip()[:CAPS["line"]], "day": day, "sells": sells,
                     **({"profile": profile} if profile else {}), **({"hire": hire} if hire else {})})
    most = make + len(needs)
    if len(kept) > most:  # past the count: the last ones go, never a trader a place still needs
        keep = sorted(range(len(kept)), key=lambda index: (not _fills(kept[index], needs), index))[:most]
        dropped += [f"{kept[index]['name']}: past the unit's count" for index in range(len(kept)) if index not in keep]
        kept = [kept[index] for index in sorted(keep)]
    if len(kept) < make - SHORT_BY:
        return None, dropped, f"{len(kept)} people kept of the {make} asked for"
    sold = {(person["workplace"], row["kind"]) for person in kept for row in person["sells"]}
    missing = sorted(needs - sold)
    if missing:
        return None, dropped, "no one sells " + ", ".join(f"{kind} at {place}" for place, kind in missing)
    crowd: dict[str, dict[str, int]] = {}
    for raw in _l(_d(answer).get("crowd")):
        row = _d(raw)
        place, part = _s(row.get("place")), _s(row.get("part_of_day"))
        try:
            count = int(row.get("count") or 0)
        except (TypeError, ValueError):
            continue
        if place in places and part in PARTS and 0 <= count <= MAX_CROWD:
            crowd.setdefault(place, {})[part] = count
    _tie_kept(kept, numbered, asked_ties, _s(unit.get("id")), dropped)  # before anything reorders them
    people = sorted(kept, key=lambda person: (not person["sells"], kept.index(person)))  # traders first: slice one
    package = {"unit": {key: unit.get(key) for key in ("id", "kind", "size", "anchor", "places")},
               "people": people, "crowd": crowd}
    return {**package, "digest": package_digest(package)}, dropped, ""


ADULT_YEARS = 18
# A population tie (family.md, section 3): what this person is to the other, and what the other is to them.
POPULATION_TIES = {"partner": "partner", "spouse": "partner", "parent": "child", "child": "parent", "sibling": "sibling"}
PARENT_GAP = 12  # a parent at least this many years older than their child, where both ages are given


def _age(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100 else None


def _tie_kept(kept: list[dict[str, Any]], numbered: Mapping[int, str], asked: Mapping[str, tuple[str, Any]],
              unit_id: str, dropped: list[str]) -> None:
    """Each kept person's asked tie resolved to the other's id (``kin``, the world's view), or dropped with why: the
    other kept and of the same household, the ages in order, one partner each. A wrong tie goes, never the person."""
    by_id = {person["id"]: person for person in kept}
    partnered: set[str] = set()
    made: set[frozenset[str]] = set()  # a pair both of whom name the tie keep it once
    for person in kept:
        if person["id"] not in asked:
            continue
        word, of = asked[person["id"]]
        other: Any = by_id.get(numbered.get(of, "")) if isinstance(of, int) and not isinstance(of, bool) else None
        view = POPULATION_TIES.get(word)
        if other is not None and frozenset((person["id"], other["id"])) in made:
            continue
        mine, theirs = person.get("age"), (other or {}).get("age")
        older: Any = ((theirs, mine) if word == "child" else (mine, theirs)) if word in ("parent", "child") else None
        why = ("no such tie" if view is None else
               "its other person is not kept" if other is None or other is person else
               "its other person is of another household" if not person["household"]
               or person["household"] != other["household"] else
               "the parent is not old enough" if older and None not in older and older[0] - older[1] < PARENT_GAP else
               "one partner each" if view == "partner" and (person["id"] in partnered or other["id"] in partnered)
               else "")
        if why:
            dropped.append(f"{person['name']}'s tie: {why}")
            continue
        kind = "parent" if view in ("parent", "child") else view
        a, b = sorted((person["id"], other["id"]))
        row: dict[str, Any] = {"id": f"kin:{unit_id}:{a}:{b}:{kind}", "tie": view, "with": other["id"]}
        if view == "partner":
            row["state"] = "wed" if word == "spouse" else "couple"
            partnered.update((person["id"], other["id"]))
        made.add(frozenset((person["id"], other["id"])))
        person["kin"] = [*person.get("kin", []), row]


def _fills(person: Mapping[str, Any], needs: set[tuple[str, str]]) -> bool:
    return any((person["workplace"], row["kind"]) in needs for row in person["sells"])


def package_digest(package: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps({key: package.get(key) for key in ("unit", "people", "crowd")},
                                     ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def slices(package: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The package as proposals' payloads: ``SLICE`` people each, the crowd with the first."""
    people = [_d(person) for person in _l(package.get("people"))]
    parts = [people[index:index + SLICE] for index in range(0, len(people), SLICE)] or [[]]
    return [{"unit": _d(package.get("unit")), "digest": _s(package.get("digest")), "slice": index,
             "slices": len(parts), "people": part, **({"crowd": _d(package.get("crowd"))} if index == 0 else {})}
            for index, part in enumerate(parts)]


# --- the campaign's side -------------------------------------------------------------------------------------------


def population_of(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the campaign has folded in: ``{unit id: {"anchor", "places", "digest", "slices", "slice_count",
    "people", "crowd"}}``."""
    return {_s(unit): _d(row) for unit, row in _d(_sections.population_of(simulation)).items()}


def peopled(simulation: Mapping[str, Any], location_id: str) -> str:
    """The unit a place belongs to when the campaign has folded its people in (any slice), else ``""``."""
    return next((unit for unit, row in population_of(simulation).items() if location_id in _l(row.get("places"))), "")


def complete(simulation: Mapping[str, Any], unit_id: str) -> bool:
    """Whether every slice of the unit's people is folded in."""
    row = population_of(simulation).get(unit_id) or {}
    return bool(row) and len(_d(row.get("slices"))) >= int(row.get("slice_count") or 1)


def is_made(npc_id: str) -> bool:
    return npc_id.startswith("pop:")


def is_light(simulation: Mapping[str, Any], npc_id: str) -> bool:
    return _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id)).get("light") is True


def crowd_here(simulation: Mapping[str, Any], location_id: str, hour: int) -> int:
    """How many unnamed people fill a place at an hour (0 when the campaign has no crowd for it)."""
    part = next((name for name, (start, end) in PARTS.items() if start <= hour % 24 < end), "night")
    for row in population_of(simulation).values():
        counts = _d(_d(row.get("crowd")).get(location_id))
        if counts:
            return int(counts.get(part) or 0)
    return 0


def crowd_phrase(count: int) -> str:
    """The crowd as the narrator is told it: a phrase, never people to address."""
    return ("" if count <= 0 else "A few other people are about." if count < 8 else "People come and go."
            if count < 25 else "It is busy, full of people." if count < 80 else "It is thick with people.")


def crowd_line(simulation: Mapping[str, Any], location_id: str, minute: int) -> list[str]:
    """The crowd at a place at ``minute``, as a line for the narration (none when there is no crowd)."""
    phrase = crowd_phrase(crowd_here(simulation, location_id, (int(minute) % 1440) // 60))
    return [phrase] if phrase else []


def _rows(person: Mapping[str, Any], unit: Mapping[str, Any], locations: Mapping[str, Any]) -> dict[str, Any]:
    npc_id, name, workplace = _s(person.get("id")), _s(person.get("name")), _s(person.get("workplace"))
    anchor = _s(unit.get("anchor")) or _s(_l(unit.get("places"))[0] if _l(unit.get("places")) else "")
    based = workplace if workplace != HOME else anchor
    row = {"id": npc_id, "name": name, "role": _s(person.get("job")), "description": _s(person.get("line")),
           "location_id": based, "household": _s(person.get("household")), "light": True,
           "made": _s(unit.get("id")), **pronouns.for_made(person)}
    hire = _d(person.get("hire"))
    # a want they would pay a stranger to see done: a hireable goal a broker's board may list (guilds-and-fixers.md, 7)
    goals = [{"goal_id": f"goal:{npc_id}:hire", "summary": _s(hire.get("summary")), "priority": 2, "beats": [],
              "topics": [], "location_id": "", "hire": {"pay": int(hire.get("pay") or 1),
                                                       "done_when": _d(hire.get("done_when"))}}] if hire else []
    routine = {"npc_id": npc_id, "goals": goals, "schedule": marked_day(
        _l(person.get("day")), workplace, lets_beds=any(_d(row).get("kind") == "lodging" for row in _l(person.get("sells"))))}
    sells = [_d(row) for row in _l(person.get("sells"))]
    made: dict[str, Any] = {"npc": row, "routine": routine}
    if sells and workplace in locations:
        made["provider"] = {"provider_id": npc_id, "provider_name": name, "location_id": workplace,
                            "service_kinds": sorted({_s(row.get("kind")) for row in sells})}
        made["offers"] = [offer_row(npc_id, name, workplace, row) for row in sells]
        # Each good's definition (gear-and-items.md section 3: origin ``population``), a curio worth its price, which
        # the reducer writes beside the world's items without reading anything into it.
        made["item_definitions"] = {
            _s(added.get("item_id")): {"name": _s(added.get("name")), "type": "goods", "origin": "population",
                                       "price": _d(offer.get("price")), "gear": {"kind": "curio", "rarity": "common",
                                                                                 "level": 1}}
            for offer in made["offers"] for added in map(_d, _l(_d(offer.get("effects")).get("items_added")))}
    return made


SLEEP_HOURS = 8  # a made person sleeps the last eight hours of their longest stretch at home (undertakings.md, 3)
NIGHT = range(22, 30)  # the hours most people sleep: ten to six
LATE_RISER = 10  # nobody at home all night sleeps on past this hour
BEDS_ASKED = range(16, 22)  # when a traveller comes for a bed


def marked_day(day: Sequence[Any], workplace: str, *, lets_beds: bool = False) -> list[dict[str, Any]]:
    """A made person's day as routine steps with their marks (undertakings.md, section 3): a step at their workplace is
    ``work`` (one who works at home has none marked), one at home ``home``, any other ``leisure``; and they sleep the
    last eight hours of their longest stretch at home (all of it when it is shorter), and one at home all day from ten
    to six, as does one home all night who first goes out late (the Hollowmere playtest: a retired midwife who gossips on
    a bench from noon slept every morning away, and nobody could be healed by her). The waking hours of a stretch written as sleep are told as at home. Steps that wrap past midnight
    are read hour by hour, and adjoining hours alike are one step again. Who lets beds is at it in the evening too,
    not at home (the same playtest: a lodging-house keeper went home at two, and no traveller could take her bed)."""
    hours: list[tuple[str, str] | None] = [None] * 24
    for step in map(_d, day):
        start, end = int(step.get("from_hour") or 0) % 24, int(step.get("to_hour") or 24)
        for hour in (range(start, end) if end > start else [*range(start, 24), *range(0, end % 24)]):
            hours[hour % 24] = (_s(step.get("where")), _s(step.get("doing")))
    slots = [slot or (HOME, "at home") for slot in hours]
    at_home = [where == HOME for where, _ in slots]
    best_start, best_length = 0, 0
    if all(at_home):
        best_start, best_length = 6, 24
    else:
        for start in range(24):  # the longest run of hours at home, round the clock
            if at_home[start] and not at_home[start - 1]:
                length = next(index for index in range(1, 25) if not at_home[(start + index) % 24])
                if length > best_length:
                    best_start, best_length = start, length
    asleep = {(best_start + best_length - 1 - back) % 24 for back in range(min(SLEEP_HOURS, best_length))}
    home = {(best_start + on) % 24 for on in range(best_length)}
    if (best_start + best_length) % 24 > LATE_RISER and home.issuperset(hour % 24 for hour in NIGHT):
        asleep = {hour % 24 for hour in NIGHT}
    if lets_beds and workplace != HOME:
        doing = next((doing for where, doing in slots if where == workplace and doing), "seeing to those who want a bed")
        slots = [(workplace, doing) if hour in BEDS_ASKED and at_home[hour] and hour not in asleep else slot
                 for hour, slot in enumerate(slots)]
    rows: list[dict[str, Any]] = []
    for hour, (where, doing) in enumerate(slots):
        kind = "work" if where == workplace != HOME else "home" if where == HOME else "leisure"
        state = "asleep" if hour in asleep else "awake"
        if state == "awake" and sleep_state(doing) == "asleep":
            doing = "at home" if where == HOME else "resting"
        row = {"from_hour": hour, "to_hour": hour + 1, "location_id": where,
               "activity": "asleep" if state == "asleep" else doing, "state": state, "kind": kind}
        last = rows[-1] if rows else None
        if last and last["to_hour"] == hour and all(last[key] == row[key] for key in ("location_id", "activity",
                                                                                         "state", "kind")):
            last["to_hour"] = hour + 1
        else:
            rows.append(row)
    if len(rows) > 1 and all(rows[0][key] == rows[-1][key] for key in ("location_id", "activity", "state", "kind")):
        rows[0]["from_hour"] = rows.pop()["from_hour"]  # a step past midnight wraps (rules/routines.py)
    return rows


def _family_fields(simulation: Mapping[str, Any], person: Mapping[str, Any], made: dict[str, Any]) -> dict[str, Any]:
    """A folded person's kin and age (family.md, sections 3 and 4): their ties as the package resolved them; a birth
    day from their age on a seeded birthday; or, in a package made without ages, a band their own words give them,
    and then no hire offer."""
    row = made["npc"]
    kin = [_d(item) for item in _l(person.get("kin")) if _d(item)]
    if kin:
        row["kin"] = kin
    age = _age(person.get("age"))
    if age is not None:
        row["born"] = born_from_age(simulation, _s(row.get("id")), age)
        young = age < ADULT_YEARS
    else:
        band, stage = band_by_words(simulation, _s(person.get("job")), workplace=_s(person.get("workplace")))
        if band:
            row["age_band"], row["stage"] = band, stage
        young = bool(band)
    if young:
        routine = made["routine"]
        routine["goals"] = [goal for goal in _l(routine.get("goals")) if not _d(goal).get("hire")]
    return made


def offer_row(npc_id: str, name: str, workplace: str, row: Mapping[str, Any]) -> dict[str, Any]:
    kind, label = _s(row.get("kind")), _s(row.get("name"))
    offer_id = f"{npc_id}:{_slug(label)}-{_hash(label.casefold(), 4)}"
    effects: dict[str, Any] = {}
    if kind == "lodging":
        effects = {"duration": "one_night", "rest_quality": "basic", "lodging_reserved": True}
    elif kind == "shop_goods":  # a plain thing to carry, with no numbers (Q-29)
        effects = {"items_added": [{"item_id": offer_id, "name": label, "type": "goods", "quantity": 1,
                                    **({"description": _s(row.get("description"))} if _s(row.get("description")) else {})}]}
    return {"offer_id": offer_id, "label": label, "description": _s(row.get("description")), "service_kind": kind,
            "price": _d(row.get("price")), "provider_id": npc_id, "provider_name": name, "availability": "available",
            "availability_rules": {"requires_location": workplace, "requires_provider_present": True},
            "effects": effects}


def fold_population(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A slice of a unit's people folded into the campaign (``PopulationFolded``), or refused, saying why. A person
    whose name clashes with one the campaign has, or whose places the campaign's world lacks, is skipped."""
    from app.apps.rpg.foundation.state.proposals import refused
    from app.apps.rpg.rules.inventions import known_names

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    unit = _d(payload.get("unit"))
    unit_id, index = _s(unit.get("id")), int(payload.get("slice") or 0)
    total, digest = max(1, int(payload.get("slices") or 1)), _s(payload.get("digest"))
    if not unit_id or not digest or not 0 <= index < total:
        return refused("a population slice names its unit, its digest and its place among the slices")
    held = population_of(simulation).get(unit_id) or {}
    if held and _s(held.get("digest")) != digest:
        return refused(f"{unit_id} was peopled from another package")
    if str(index) in _d(held.get("slices")):
        return refused(f"slice {index} of {unit_id} is folded in already")
    locations = _d(world.get("locations"))
    # A place this campaign has not found is one it lacks: its people are skipped (another campaign's find stays its own).
    places = [_s(place) for place in _l(unit.get("places"))
              if _s(place) in locations and _d(locations.get(_s(place))).get("hidden") is not True]
    if not places:
        return refused(f"the campaign's world has none of {unit_id}'s places")
    names, people = known_names(simulation), _d(world.get("npcs"))
    rows, skipped = [], []
    for person in map(_d, _l(payload.get("people"))):
        name, npc_id = _s(person.get("name")), _s(person.get("id"))
        steps = {_s(_d(step).get("where")) for step in _l(person.get("day"))} | {_s(person.get("workplace"))}
        if not name or not is_made(npc_id) or npc_id in people or name.casefold() in names:
            skipped.append(name or npc_id or "?")
        elif not steps <= {*places, HOME}:
            skipped.append(name)
        else:
            names.add(name.casefold())
            people = {**people, npc_id: True}
            rows.append(_family_fields(simulation, person, _rows(person, {**unit, "places": places}, locations)))
    crowd = {place: {part: int(count) for part, count in _d(counts).items() if part in PARTS}
             for place, counts in _d(payload.get("crowd")).items() if place in places}
    # Who each comes in as (real-people.md, 1): their profile, checked again against the campaign's own secrets.
    from app.apps.rpg.rules.contracts import secrets_held

    kept_ids = {_s(_d(row.get("npc")).get("id")) for row in rows}
    profiled = []
    for person in map(_d, _l(payload.get("people"))):
        if _s(person.get("id")) in kept_ids and isinstance(person.get("profile"), Mapping):
            profile, reason = checked_profile(_d(person["profile"]), world, list(secrets_held(world.get("npcs"))))
            if not reason:
                profiled.append(PersonProfiled(npc_id=_s(person.get("id")), profile=profile, provenance="generated"))
    return Folded([PopulationFolded(unit_id=unit_id, anchor=_s(unit.get("anchor")), places=places, digest=digest,
                                    slice=index, slice_count=total, people=rows, crowd=crowd, skipped=skipped,
                                    minute=clock(simulation)),
                   *profiled, *_sellers_opened(document, rows)])


def _sellers_opened(document: Mapping[str, Any], rows: list[dict[str, Any]]) -> list[Any]:
    """Each made trader's account (world-economy.md, section 5): a non-market holder, its starting cash moved from its
    market's households, at most 2% of theirs, so exploring brings no money in from outside."""
    simulation = _d(_sections.simulation_state_of(document))
    book = _d(_sections.world_economy_of(simulation))
    if not book:
        return []
    world = dict(_d(_sections.world_model_of(simulation)))
    opened = []
    for row in rows:
        provider = _d(row.get("provider"))
        holder = _s(provider.get("provider_id"))
        if not holder or coin_book.part_of(book, holder):
            continue
        world = {**world, "providers": {**_d(world.get("providers")), holder: provider},
                 "offers": {**_d(world.get("offers")), holder: _l(row.get("offers"))}}
        profile, funder, amount = opening_for(world, book, holder, provider)
        opened.append(HolderOpened(holder_id=holder, holder={"profile": profile}, funded_by=funder, amount=amount))
        book = open_seller(world, book, holder, provider)
    return opened


# --- light until engaged (§6) --------------------------------------------------------------------------------------

DEEPEN_TEXT = 400


def deepen_triggers(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """The light people a committed turn's changes involve the hero with (§6): talked with beyond trade (a dialogue
    with no trade with them), or named by a story the turn added."""
    traded = {_s(row.get("provider_id")) for row in rows if _s(row.get("type")) == "trade_remembered"}
    found: list[str] = []
    for row in rows:
        kind = _s(row.get("type"))
        if kind == "dialogue_exchanged":
            npc = _s(row.get("npc_id"))
            found += [npc] if npc and npc not in traded else []
        elif kind == "quest_added":
            found += [npc for npc in re.findall(r"pop:[0-9a-f]{8}:[a-z0-9-]+", json.dumps(row, ensure_ascii=False))]
    return [npc for npc in dict.fromkeys(found) if is_made(npc) and is_light(simulation, npc)]


def fold_deepen(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A light person made full (``gm_deepen``): their goals, a secret and what they know, then ``PersonDeepened``;
    refused when they are not light (any more), or when what they would know names a secret of the world's."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    npc_id = _s(payload.get("npc_id"))
    if not is_light(simulation, npc_id):
        return refused(f"{npc_id} is no light person")
    goals: list[dict[str, Any]] = [
        {"goal_id": f"goal:{npc_id}:{index}", "summary": _s(goal.get("summary"))[:DEEPEN_TEXT], "priority": 2,
         "beats": [], "topics": [_s(topic)[:40] for topic in _l(goal.get("topics"))[:4]], "location_id": ""}
        for index, goal in enumerate(map(_d, _l(payload.get("goals"))[:2])) if _s(goal.get("summary"))]
    facts: list[dict[str, Any]] = [
        {"fact_id": f"knowledge:{npc_id}:{index}", "text": _s(fact.get("text"))[:DEEPEN_TEXT], "shares": "freely",
         "topics": [_s(topic)[:40] for topic in _l(fact.get("topics"))[:4]]}
        for index, fact in enumerate(map(_d, _l(payload.get("knowledge"))[:3])) if _s(fact.get("text"))]
    secret = _s(payload.get("secret")).strip()[:DEEPEN_TEXT]
    if any(names_a_secret_here(simulation, text) for text in [*(fact["text"] for fact in facts),
                                                              *(goal["summary"] for goal in goals)]):
        return refused("what they would know or want names a secret")
    changes: list[StateChange] = [GoalAdded(npc_id=npc_id, goal=goal) for goal in goals]
    changes += [SecretAdded(npc_id=npc_id, secret=secret)] if secret else []
    changes += [KnowledgeAdded(npc_id=npc_id, facts=facts)] if facts else []
    return Folded([*changes, PersonDeepened(npc_id=npc_id)])


__all__ = ["DEFAULT_COUNT", "DENSITY", "HOME", "PARTS", "ROLE_TRADES", "SLICE", "TRADE_KINDS", "checked_package",
           "complete", "crowd_here", "crowd_line", "crowd_phrase", "deepen_triggers", "fold_deepen", "fold_population", "is_light",
           "is_made", "package_digest", "peopled", "person_id", "population_of", "price_for", "slices",
           "trades_wanted", "unit_count"]

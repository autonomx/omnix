"""A world's creeds and cultures (belief-and-culture.md, sections 3, 5.2 and 8): the closed fields, the import's
checks, and the readers every other part of ``rules/belief/`` goes through.

The world keeps them in its model's ``belief`` block, as the import cleaned it:
``{"creeds": {id: creed}, "cultures": {id: culture}, "places": {settlement or region id: {"creeds": {creed id:
share in thousandths}, "culture": id}}}``. A campaign is bound to the world revision it began with, so none of it
changes under a running campaign. A world with no block has no creeds and no cultures, and nothing in the plan
changes its play.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures, day_of_year_for
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

KINDS = ("faith", "ancestors", "philosophy", "ideology", "cult")
DEVOTIONS = ("none", "lax", "observant", "devout", "zealous")
# The built taboos (section 5.1) and who may hold each: a creed, a culture, or both.
SACRED_PLACE_TABOOS = ("kill_in_sacred_place", "violence_in_sacred_place", "theft_from_sacred_place")
EVERYDAY_TABOOS = ("work_on_rest_day",)  # with ``eat:`` and ``drink:``, bound by the day (section 5.1)
CREED_TABOOS = (*SACRED_PLACE_TABOOS, "work_on_rest_day", "burial_disturbed")
CULTURE_TABOOS = (*SACRED_PLACE_TABOOS, "burial_disturbed")
GOODS_TABOOS = ("eat:", "drink:")
HARM_HOST = "harm_host"  # a culture's, by ``guest_right`` alone
RITES = ("offering", "service", "initiation", "confession", "pilgrimage")
LED_RITES = frozenset({"service", "initiation", "confession"})  # what an officiant leads (section 6.1)
PENANCES = ("fast", "pilgrimage", "gift")
HOSPITALITY = ("guest_right", "ordinary", "wary")
OUTSIDERS = ("warm", "ordinary", "cold")
FUNERALS = ("burial", "pyre", "tomb", "water", "sky", "recycled")
NAMINGS = ("given", "given_family", "patronymic", "matronymic", "house", "single")
# The bounds the import holds (sections 5.1 and 8, Q-544): nothing is ever cut at play.
MOST_TENETS = 3
MOST_TABOOS = 8
MOST_OBSERVANCE_DAYS = 12
MOST_FESTIVALS = 6
MOST_CREEDS_A_PLACE = 6
SHARE_WHOLE = 1000
DEFAULT_SERVICE_HOURS = {"from_hour": 9, "to_hour": 11}
_ID = re.compile(r"^[a-z0-9][a-z0-9_:\-]{0,79}$")
# Words that make a child an offering, a sacrifice, a penitent or bound (sections 12 and 13): refused at publication.
_CHILD = re.compile(r"\b(child|children|infant|infants|baby|babies|babe|newborn|newborns|youth|youths|kid|kids|minor|"
                    r"minors|boy|boys|girl|girls|son|sons|daughter|daughters)\b", re.IGNORECASE)
_HARM = re.compile(r"\b(sacrific\w*|offer(ed|ing|ings)?|penitent\w*|bound|bind\w*|kill\w*|slay\w*|slain|flog\w*|"
                   r"beat(en|ing)?|burn(ed|t|ing)?|drown\w*|harm\w*|whip\w*|branded|starv\w*)\b", re.IGNORECASE)


# --- reading ------------------------------------------------------------------------------------------------------


def block(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world's ``belief`` block as the import kept it ({} for a world with none)."""
    return _d(_d(_sections.world_model_of(simulation)).get("belief"))


def creeds(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Every creed of the campaign: the world's, then those a schism founded (politics' state, section 10.3)."""
    held = {_s(key): _d(row) for key, row in _d(block(simulation).get("creeds")).items() if _d(row)}
    founded = _d(_d(_sections.politics_of(simulation)).get("runtime_creeds"))
    held.update({_s(key): _d(row) for key, row in founded.items() if _d(row) and _s(key) not in held})
    return held


def creed(simulation: Mapping[str, Any], creed_id: str) -> dict[str, Any]:
    return creeds(simulation).get(creed_id, {}) if creed_id else {}


def cultures(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(key): _d(row) for key, row in _d(block(simulation).get("cultures")).items() if _d(row)}


def culture(simulation: Mapping[str, Any], culture_id: str) -> dict[str, Any]:
    return cultures(simulation).get(culture_id, {}) if culture_id else {}


def any_belief(simulation: Mapping[str, Any]) -> bool:
    """Whether the world has a creed or a culture at all: without, every reading answers as before the plan."""
    return bool(creeds(simulation) or cultures(simulation))


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def settlement_of(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.politics.authority import settlement_of as _settlement

    return _settlement(_world(simulation), place) if place else ""


def region_of(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.politics.authority import region_of as _region

    return _region(_world(simulation), place) if place else ""


def place_entry(simulation: Mapping[str, Any], place: str) -> dict[str, Any]:
    """The belief entry that governs ``place``: its settlement's own, else its region's ({} where neither has one)."""
    places = _d(block(simulation).get("places"))
    settlement = settlement_of(simulation, place) or place
    for scope in (settlement, region_of(simulation, place)):
        if scope and _d(places.get(scope)):
            return _d(places.get(scope))
    return {}


def shares(simulation: Mapping[str, Any], place: str) -> list[tuple[str, int]]:
    """The creeds held where ``place`` is, with their shares in thousandths, the creed ids in sorted order: its
    settlement's list, else its region's (section 4)."""
    held = _d(place_entry(simulation, place).get("creeds"))
    known = creeds(simulation)
    return [(creed_id, int(share)) for creed_id, share in sorted(held.items())
            if creed_id in known and isinstance(share, int) and not isinstance(share, bool) and share > 0]


def local_culture(simulation: Mapping[str, Any], place: str) -> str:
    """The culture of ``place`` (section 5.2): its settlement's, else its region's; "" where neither names one."""
    culture_id = _s(place_entry(simulation, place).get("culture"))
    return culture_id if culture_id in cultures(simulation) else ""


def observance_places(simulation: Mapping[str, Any], creed_id: str) -> list[dict[str, Any]]:
    """A creed's observance places, each ``{"location", "primary", "pilgrimage"}``."""
    return [dict(row) for row in _l(creed(simulation, creed_id).get("observance_places")) if _s(_d(row).get("location"))]


def creed_at(simulation: Mapping[str, Any], location: str) -> str:
    """The creed whose observance place ``location`` is ("" for none): a place belongs to one creed (validated)."""
    if not location:
        return ""
    return next((creed_id for creed_id in sorted(creeds(simulation))
                 if any(row["location"] == location for row in observance_places(simulation, creed_id))), "")


def primary_place(simulation: Mapping[str, Any], creed_id: str, settlement: str) -> str:
    """The creed's ``primary`` observance place in ``settlement`` (its only one where it has one), else ""."""
    here = [row for row in observance_places(simulation, creed_id)
            if settlement and settlement_of(simulation, row["location"]) == settlement]
    if len(here) == 1:
        return here[0]["location"]
    return next((row["location"] for row in here if row.get("primary") is True), "")


def pilgrimage_place(simulation: Mapping[str, Any], creed_id: str) -> str:
    return next((row["location"] for row in observance_places(simulation, creed_id) if row.get("pilgrimage") is True), "")


def tenets(simulation: Mapping[str, Any], creed_id: str) -> tuple[tuple[str, str], ...]:
    """A creed's tenets as leanings (section 7.1): ``(leaning, "for" or "against")``, at most three."""
    from app.apps.rpg.rules.dialogue.profiles import leanings_from

    return leanings_from(creed(simulation, creed_id).get("tenets"))


def service_hours(simulation: Mapping[str, Any], creed_id: str) -> tuple[int, int]:
    hours = _d(creed(simulation, creed_id).get("service_hours")) or DEFAULT_SERVICE_HOURS
    return int(hours.get("from_hour", 9)), int(hours.get("to_hour", 11))


def mode(simulation: Mapping[str, Any]) -> str:
    """The Customs and faith setting (section 16): ``light``, ``usual`` or ``strict``."""
    from app.apps.rpg.rules.settings import settings

    return settings(simulation).get("customs_faith", "light")


def judging_on(simulation: Mapping[str, Any]) -> bool:
    """Whether belief moves regard and standing's negative terms count: Usual and Strict (Light turns them off)."""
    return mode(simulation) != "light"


# --- the calendar's days ------------------------------------------------------------------------------------------


def calendar_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.environment_of(simulation)).get("calendar"))


def day_of_year(calendar: Mapping[str, Any], day_index: int) -> int:
    figures = calendar_figures(calendar)
    return day_of_year_for(day_index, days_per_year=figures["days_per_year"], opening_day=figures["opening_day"])[1]


def weekday(calendar: Mapping[str, Any], day_index: int) -> int:
    """The day of the week (1..``days_per_week``) of the campaign's ``day_index``-th day: day 0 is the first."""
    return day_index % int(calendar_figures(calendar)["days_per_week"]) + 1


def annual_day(calendar: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """An annual day's day of the year: ``day_of_year`` as given, else ``month`` and ``day`` on the world's months;
    0 when the row names no day the calendar has."""
    per_year = int(calendar_figures(calendar)["days_per_year"])
    given = row.get("day_of_year")
    if isinstance(given, int) and not isinstance(given, bool):
        return given if 1 <= given <= per_year else 0
    month, day = row.get("month"), row.get("day")
    months = [_d(item) for item in _l(calendar.get("months"))]
    if not (isinstance(month, int) and isinstance(day, int)) or isinstance(month, bool) or isinstance(day, bool):
        return 0
    if not months or not 1 <= month <= len(months) or not 1 <= day <= int(months[month - 1].get("days") or 0):
        return 0
    return sum(int(item.get("days") or 0) for item in months[:month - 1]) + day


# --- the import's checks ------------------------------------------------------------------------------------------


def _harms_a_child(*texts: Any) -> bool:
    return any(_CHILD.search(text) and _HARM.search(text) for text in (str(item or "") for item in texts))


def _words(row: Mapping[str, Any], keys: tuple[str, ...]) -> list[str]:
    return [str(row.get(key) or "") for key in keys]


def _tenets(raw: Any, where: str, findings: list[str]) -> dict[str, str]:
    from app.apps.rpg.rules.dialogue.profiles import LEANINGS, STANCES

    rows = ([{"leaning": key, "stance": value} for key, value in raw.items()] if isinstance(raw, Mapping)
            else [_d(item) for item in _l(raw)])
    kept: dict[str, str] = {}
    for row in rows:
        leaning, stance = _s(row.get("leaning")), _s(row.get("stance"))
        if leaning not in LEANINGS or stance not in STANCES:
            findings.append(f"belief_invalid:{where}.tenets:unknown_leaning")
        elif leaning in kept:
            findings.append(f"belief_invalid:{where}.tenets:twice")
        else:
            kept[leaning] = stance
    if len(kept) > MOST_TENETS:
        findings.append(f"belief_invalid:{where}.tenets:more_than_three")
    return kept


def _taboos(raw: Any, allowed: tuple[str, ...], where: str, findings: list[str]) -> list[str]:
    kept: list[str] = []
    for taboo in (_s(item) for item in _l(raw)):
        goods = next((prefix for prefix in GOODS_TABOOS if taboo.startswith(prefix)), "")
        if taboo in kept:
            continue
        if taboo == "work_on_rest_day" and "work_on_rest_day" not in allowed:
            findings.append(f"belief_invalid:{where}.taboos:work_on_rest_day_not_a_culture_taboo")
        elif not (taboo in allowed or (goods and len(taboo) > len(goods))):
            findings.append(f"belief_invalid:{where}.taboos:unknown:{taboo}")
        else:
            kept.append(taboo)
    if len(kept) > MOST_TABOOS:
        findings.append(f"belief_invalid:{where}.taboos:more_than_{MOST_TABOOS}")
    return kept


def _annual(raw: Any, most: int, calendar: Mapping[str, Any], where: str, findings: list[str]) -> list[dict[str, Any]]:
    rows = [_d(item) for item in _l(raw)]
    if len(rows) > most:
        findings.append(f"belief_invalid:{where}:more_than_{most}")
    kept = []
    for row in rows:
        if not annual_day(calendar, row):
            findings.append(f"belief_invalid:{where}:not_on_the_calendar:{_s(row.get('name')) or '?'}")
            continue
        kept.append({"name": _s(row.get("name")) or "the day",
                     **{key: row[key] for key in ("day_of_year", "month", "day") if isinstance(row.get(key), int)},
                     "no_work": row.get("no_work") is True,
                     **({"contest": contest} if (contest := _contest(row)) else {})})
    return kept


def _contest(row: Mapping[str, Any]) -> dict[str, str]:
    """What a festival's fair plays for (leisure.md, 2.6): the game, and the author's thing for the winner. An
    observance day may carry none: only a culture's festival is asked for one."""
    raw = _d(row.get("contest"))
    return {key: _s(raw.get(key)) for key in ("game", "prize") if _s(raw.get(key))} if _s(raw.get("game")) else {}


def _creed(raw: Mapping[str, Any], *, calendar: Mapping[str, Any], locations: Mapping[str, Any],
           findings: list[str]) -> dict[str, Any]:
    from app.apps.rpg.rules.player.tree import CHECK_KINDS

    creed_id = _s(raw.get("id"))
    where = f"creeds.{creed_id}"
    row: dict[str, Any] = {"id": creed_id, "name": _s(raw.get("name")) or creed_id,
                           "description": _s(raw.get("description")), "followers_called": _s(raw.get("followers_called"))}
    if _s(raw.get("secret")):
        row["secret"] = _s(raw.get("secret"))
    kind = _s(raw.get("kind")) or "faith"
    if kind not in KINDS:
        findings.append(f"belief_invalid:{where}.kind:unknown")
    row["kind"] = kind if kind in KINDS else "faith"
    row["tenets"] = _tenets(raw.get("tenets"), where, findings)
    row["taboos"] = _taboos(raw.get("taboos"), CREED_TABOOS, where, findings)
    rites = [_s(item) for item in _l(raw.get("rites"))]
    if any(rite not in RITES for rite in rites):
        findings.append(f"belief_invalid:{where}.rites:unknown")
    row["rites"] = [rite for rite in RITES if rite in rites]
    penances = [_s(item) for item in _l(raw.get("penances"))]
    if any(penance not in PENANCES for penance in penances):
        findings.append(f"belief_invalid:{where}.penances:unknown")
    row["penances"] = [penance for penance in PENANCES if penance in penances]
    row["observance_days"] = _annual(raw.get("observance_days"), MOST_OBSERVANCE_DAYS, calendar,
                                     f"{where}.observance_days", findings)
    rest = _d(raw.get("rest_day"))
    if rest:
        weekday_n, per_week = rest.get("weekday"), int(calendar_figures(calendar)["days_per_week"])
        if not isinstance(weekday_n, int) or isinstance(weekday_n, bool) or not 1 <= weekday_n <= per_week:
            findings.append(f"belief_invalid:{where}.rest_day:not_a_day_of_the_week")
        else:
            row["rest_day"] = {"weekday": weekday_n, "no_work": rest.get("no_work") is True,
                               "name": _s(rest.get("name")) or "the rest day"}
    hours = _d(raw.get("service_hours"))
    if hours:
        start, end = hours.get("from_hour"), hours.get("to_hour")
        if not (isinstance(start, int) and isinstance(end, int)) or not 0 <= start < end <= 24:
            findings.append(f"belief_invalid:{where}.service_hours:from_before_to")
        else:
            row["service_hours"] = {"from_hour": start, "to_hour": end}
    places = []
    for item in (_d(entry) for entry in _l(raw.get("observance_places"))):
        location = _s(item.get("location"))
        if location not in locations:
            findings.append(f"belief_invalid:{where}.observance_places:no_such_place:{location or '?'}")
            continue
        places.append({"location": location, "primary": item.get("primary") is True,
                       "pilgrimage": item.get("pilgrimage") is True})
    row["observance_places"] = places
    row["officiant_roles"] = [_s(item).casefold() for item in _l(raw.get("officiant_roles")) if _s(item)]
    row["sanctuary"] = raw.get("sanctuary") is True
    row["relations"] = [{"heresy_of": _s(_d(item).get("heresy_of"))} for item in _l(raw.get("relations"))
                        if _s(_d(item).get("heresy_of"))]
    effect = _s(raw.get("rite_effect")) or "none"
    if effect != "none" and effect not in CHECK_KINDS:
        findings.append(f"belief_invalid:{where}.rite_effect:unknown")
    row["rite_effect"] = effect if effect == "none" or effect in CHECK_KINDS else "none"
    # a taboo the creed can't trigger; a confession with no penance it can set (section 3)
    no_work_day = bool(_d(row.get("rest_day")).get("no_work")) or any(day["no_work"] for day in row["observance_days"])
    if "work_on_rest_day" in row["taboos"] and not no_work_day:
        findings.append(f"belief_invalid:{where}.taboos:work_on_rest_day_without_a_no_work_day")
    settable = [penance for penance in row["penances"]
                if penance == "fast" or (penance == "gift" and places)
                or (penance == "pilgrimage" and any(place["pilgrimage"] for place in places))]
    if "confession" in row["rites"] and not settable:
        findings.append(f"belief_invalid:{where}.rites:confession_without_a_penance")
    if _harms_a_child(*_words(raw, ("name", "description", "followers_called")),
                      *(_s(_d(day).get("name")) for day in _l(raw.get("observance_days")))):
        findings.append(f"belief_invalid:{where}:harms_a_child")
    return row


def _culture(raw: Mapping[str, Any], *, calendar: Mapping[str, Any], findings: list[str]) -> dict[str, Any]:
    culture_id = _s(raw.get("id"))
    where = f"cultures.{culture_id}"
    row: dict[str, Any] = {"id": culture_id, "name": _s(raw.get("name")) or culture_id,
                           "description": _s(raw.get("description"))}
    for key, allowed, default in (("hospitality", HOSPITALITY, "ordinary"), ("outsiders", OUTSIDERS, "ordinary"),
                                  ("naming", NAMINGS, "")):
        value = _s(raw.get(key)) or default
        if value and value not in allowed:
            findings.append(f"belief_invalid:{where}.{key}:unknown")
        row[key] = value if value in allowed else default
    row["taboos"] = _taboos(raw.get("taboos"), CULTURE_TABOOS, where, findings)
    funeral = _d(raw.get("funeral"))
    if funeral:
        kind = _s(funeral.get("kind"))
        if kind not in FUNERALS:
            findings.append(f"belief_invalid:{where}.funeral:unknown")
        else:
            row["funeral"] = {"kind": kind, "words": _s(funeral.get("words"))}
    customs = _d(raw.get("family_customs"))
    if "ages" in customs:
        findings.append(f"belief_invalid:{where}.family_customs:ages_are_the_worlds")  # Q-482
    row["family_customs"] = {key: value for key, value in customs.items() if key != "ages"}
    row["festivals"] = _annual(raw.get("festivals"), MOST_FESTIVALS, calendar, f"{where}.festivals", findings)
    if _harms_a_child(*_words(raw, ("name", "description")), _s(funeral.get("words")),
                      *(_s(_d(day).get("name")) for day in _l(raw.get("festivals")))):
        findings.append(f"belief_invalid:{where}:harms_a_child")
    return row


def checked(raw: Any, *, calendar: Mapping[str, Any] | None = None, locations: Mapping[str, Any] | None = None,
            regions: Any = ()) -> tuple[dict[str, Any], list[str]]:
    """A world's ``belief`` block as the import keeps it, and every refusal (``belief_invalid:<where>:<why>``): ids
    that name nothing, a tenet twice or both ways, a day not on the world's calendar (``calendar``: the world's
    ``calendar`` block as the environment keeps it, {} for the engine's default), past a bound, a ``relations`` entry
    naming itself or a missing creed, a settlement with two observance places of a creed and none ``primary``, a
    taboo the creed cannot trigger, a confession with no penance, a place listed by two creeds, a culture's ``ages``,
    words harming a child. ({}, []) for a world with no block."""
    raw = _d(raw)
    if not raw:
        return {}, []
    calendar, locations = _d(calendar), _d(locations)
    region_ids = {_s(item) for item in regions} | {_s(_d(row).get("region_id")) for row in locations.values()}
    findings: list[str] = []
    kept_creeds: dict[str, dict[str, Any]] = {}
    for item in (_d(entry) for entry in _l(raw.get("creeds"))):
        creed_id = _s(item.get("id"))
        if not _ID.match(creed_id) or creed_id in kept_creeds:
            findings.append(f"belief_invalid:creeds.{creed_id or '?'}:id")
            continue
        kept_creeds[creed_id] = _creed(item, calendar=calendar, locations=locations, findings=findings)
    kept_cultures: dict[str, dict[str, Any]] = {}
    for item in (_d(entry) for entry in _l(raw.get("cultures"))):
        culture_id = _s(item.get("id"))
        if not _ID.match(culture_id) or culture_id in kept_cultures:
            findings.append(f"belief_invalid:cultures.{culture_id or '?'}:id")
            continue
        kept_cultures[culture_id] = _culture(item, calendar=calendar, findings=findings)
    # relations; a place in one creed only; a settlement's places of a creed and its primary; one pilgrimage place
    owner_of: dict[str, str] = {}
    pilgrimage_places = 0
    for creed_id, row in kept_creeds.items():
        for relation in row["relations"]:
            if relation["heresy_of"] == creed_id or relation["heresy_of"] not in kept_creeds:
                findings.append(f"belief_invalid:creeds.{creed_id}.relations:names_nothing")
        by_settlement: dict[str, list[dict[str, Any]]] = {}
        for place in row["observance_places"]:
            if place["location"] in owner_of and owner_of[place["location"]] != creed_id:
                findings.append(f"belief_invalid:creeds.{creed_id}.observance_places:place_of_two_creeds:"
                                f"{place['location']}")
            owner_of[place["location"]] = creed_id
            pilgrimage_places += 1 if place["pilgrimage"] else 0
            land = _d(_d(locations.get(place["location"])).get("land"))
            by_settlement.setdefault(_s(land.get("settlement")) or place["location"], []).append(place)
        for settlement, here in by_settlement.items():
            primaries = sum(1 for place in here if place["primary"])
            if len(here) > 1 and primaries != 1:
                findings.append(f"belief_invalid:creeds.{creed_id}.observance_places:one_primary_in:{settlement}")
    if pilgrimage_places > 1:
        findings.append("belief_invalid:creeds:more_than_one_pilgrimage_place")
    places = raw.get("places")
    rows = ([{"id": key, **_d(value)} for key, value in places.items()] if isinstance(places, Mapping)
            else [_d(item) for item in _l(places)])
    kept_places: dict[str, dict[str, Any]] = {}
    for item in rows:
        scope = _s(item.get("id"))
        if scope not in locations and scope not in region_ids:
            findings.append(f"belief_invalid:places.{scope or '?'}:no_such_settlement_or_region")
            continue
        held = item.get("creeds")
        pairs = (list(held.items()) if isinstance(held, Mapping)
                 else [(_s(_d(entry).get("creed")), _d(entry).get("share")) for entry in _l(held)])
        entry_shares: dict[str, int] = {}
        for creed_id, share in pairs:
            if creed_id not in kept_creeds or not isinstance(share, int) or isinstance(share, bool) or share < 0:
                findings.append(f"belief_invalid:places.{scope}.creeds:{creed_id or '?'}")
                continue
            entry_shares[creed_id] = share
        if sum(entry_shares.values()) > SHARE_WHOLE:
            findings.append(f"belief_invalid:places.{scope}.creeds:shares_past_1000")
        if len(entry_shares) > MOST_CREEDS_A_PLACE:
            findings.append(f"belief_invalid:places.{scope}.creeds:more_than_{MOST_CREEDS_A_PLACE}")
        culture_id = _s(item.get("culture"))
        if culture_id and culture_id not in kept_cultures:
            findings.append(f"belief_invalid:places.{scope}.culture:names_nothing")
            culture_id = ""
        kept_places[scope] = {"creeds": dict(sorted(entry_shares.items())),
                              **({"culture": culture_id} if culture_id else {})}
    cleaned = {"creeds": kept_creeds, "cultures": kept_cultures, "places": dict(sorted(kept_places.items()))}
    return ({key: value for key, value in cleaned.items() if value}, findings)


def creed_choices(raw: Any, locations: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """The creeds a new hero may hold, for the wizard (section 4, Q-471): id, name, description and ``held_at``, the
    world's places (``locations``, by id) where it is held, read as the launch reads them (the place's settlement's
    entry, else its region's), in id order; a creed's ``secret`` is never among them. Given grounded places
    (``published_launch.opening_creeds``), it is the launch's check and the wizard's offer at once."""
    from app.apps.rpg.rules.politics.authority import region_of, settlement_of

    locations = _d(locations)
    world = {"locations": locations}
    regions = {_s(_d(row).get("region_id")) for row in locations.values()} - {""}
    cleaned, _findings = checked(raw, locations=locations, regions=regions)
    places = _d(cleaned.get("places"))
    held: dict[str, list[str]] = {}
    for place in sorted(locations):
        for scope in (settlement_of(world, place) or place, region_of(world, place)):
            if scope and _d(places.get(scope)):
                for creed_id, share in _d(_d(places[scope]).get("creeds")).items():
                    if isinstance(share, int) and share > 0:
                        held.setdefault(creed_id, []).append(place)
                break
    return [{"id": creed_id, "name": _s(row.get("name")) or creed_id, "description": _s(row.get("description")),
             "held_at": held.get(creed_id, [])}
            for creed_id, row in sorted(_d(cleaned.get("creeds")).items())]


def release_findings(cleaned: Mapping[str, Any]) -> list[str]:
    """What a release reports without refusing (section 13): a creed with no observance place in the world, and one
    whose rites nobody could ever lead (its ``officiant_roles`` are empty)."""
    creeds_ = sorted(_d(cleaned.get("creeds")).items())
    return [*(f"belief_release:creeds.{creed_id}:no_observance_place"
              for creed_id, row in creeds_ if not _l(_d(row).get("observance_places"))),
            *(f"belief_release:creeds.{creed_id}:rites_without_officiants" for creed_id, row in creeds_
              if not _l(_d(row).get("officiant_roles")) and LED_RITES & set(_l(_d(row).get("rites"))))]


__all__ = ["creed_choices", "CREED_TABOOS", "CULTURE_TABOOS", "DEVOTIONS", "EVERYDAY_TABOOS", "FUNERALS", "GOODS_TABOOS", "HARM_HOST",
           "HOSPITALITY", "KINDS", "MOST_CREEDS_A_PLACE", "MOST_TABOOS", "NAMINGS", "OUTSIDERS", "PENANCES", "RITES",
           "SACRED_PLACE_TABOOS", "SHARE_WHOLE", "annual_day", "any_belief", "block", "calendar_of", "checked",
           "creed", "creed_at", "creeds", "culture", "cultures", "day_of_year", "local_culture", "observance_places",
           "pilgrimage_place", "place_entry", "primary_place", "region_of", "release_findings", "service_hours",
           "settlement_of", "shares", "tenets", "weekday"]

"""The world's people's own lives (docs/rpg/design/living-world.md, section 4; Q-451 to Q-458). Pure.

A part of family's day rule, run every day, in two steps:

1. **the day's births:** every world term whose due day has come is born (``PersonBorn``), whatever the World lives
   setting: nothing ends a term (Q-387);
2. **a season's turn:** each settlement whose people are in the world, in id order, whose season has turned since it
   was last processed (``family.lives.season``, an absolute season index), is processed once: pairing, weddings, new
   terms (and, in step 3, deaths of age), only while World lives is On. While it is Off the cursors still move, with
   no rolls. A settlement with no cursor gets the current season as its baseline, with no rolls: an empty cursor
   never means a backlog, and a new game's opening season is not processed.

Chances are stated a year and converted by each season's length. Nobody the story needs is taken: minors and the
protected, the main story's cast, brokers' keepers, officeholders, a ``settled`` person, the hero's partner and kin,
and anyone with a romance stage with the hero. A missing ``marriage`` or ``children`` reads as ``willing``.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import combinations
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.core.seasons import calendar_figures, day_of_year_for
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state.changes import (
    KinTied, LivesExpected, LivesSeason, PersonBorn, PersonDied, PersonProfiled, StateChange, Wed,
)

LIVES = "lives"
SEASON, EXPECTING = "season", "expecting"
ID_PREFIX = "person:lives:"
TIE_PREFIX = "kin:lives:"
# A settlement's caps a year by world activity (Q-451, Q-454): first values, tuned by the playthrough suite.
PAIRS = {"quiet": 0, "standard": 2, "busy": 4}
WEDDINGS = {"quiet": 0, "standard": 2, "busy": 4}
BIRTHS = {"quiet": 0, "standard": 1, "busy": 2}
# The chances a year (converted by each season's length), first values.
PAIR_YEAR, WED_YEAR, CHILD_YEAR = 0.6, 0.5, 0.4
TERM_DAYS = 270  # the world's calendar, never Brisk (Q-454)
CHILDREN_MOST = 3  # a couple's children, counting their open terms
KIN_STEPS = 3  # kin within three ties are never paired
COMPATIBLE_AT = 5  # the least compatibility a pair needs (``compatibility``)
WILLING = ("wants", "willing")
AGE_FROM, AGE_FIRST, AGE_DOUBLES, AGE_MOST = 60, 0.01, 8, 0.30  # a death of age: 1% a year at 60, doubling every 8


# --- the calendar ---------------------------------------------------------------------------------------------------


def _calendar(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return calendar_figures(_d(_d(_sections.environment_of(simulation)).get("calendar")))


def season_at(simulation: Mapping[str, Any], day: int) -> dict[str, int]:
    """The season of the campaign's ``day``: its absolute index (the year times six, plus the season), its length,
    its first day, and the first day of its year."""
    figures = _calendar(simulation)
    per_year, lengths = figures["days_per_year"], list(figures["season_days"])
    year, of_year = day_of_year_for(day, days_per_year=per_year, opening_day=figures["opening_day"])
    reached, index = 0, len(lengths) - 1
    for position, length in enumerate(lengths):
        if of_year <= reached + length:
            index = position
            break
        reached += length
    return {"index": (year - 1) * len(lengths) + index, "length": max(1, lengths[index]),
            "first": day - (of_year - 1 - reached), "year_first": day - (of_year - 1), "year_days": per_year}


def chance(per_year: float, season: Mapping[str, int]) -> float:
    """A chance a year as a season's (``1 - (1 - p) ** (length / year)``), so six seasons or four come to the same."""
    return 1 - (1 - per_year) ** (season["length"] / max(1, season["year_days"]))


# --- who is in the world, and who may take part ----------------------------------------------------------------------


def lives_of(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(K.family_of(simulation).get(LIVES))


def on(simulation: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.settings import settings

    return settings(simulation).get("world_lives") == "on"


def activity(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.settings import settings

    kept = settings(simulation).get("world_activity")
    return kept if kept in PAIRS else "standard"


def _settlement_of(world: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.word.travel import settlement_of

    return settlement_of(world, place) if place else ""


def settlements(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """Each settlement whose people are in the world, with its living people, by id."""
    world = _d(_sections.world_model_of(simulation))
    found: dict[str, list[str]] = {}
    for npc_id, row in sorted(K.people(simulation).items()):
        if not isinstance(row, Mapping) or row.get("dead") is True:
            continue
        settlement = _settlement_of(world, _s(row.get("location_id")))
        if settlement:
            found.setdefault(settlement, []).append(_s(npc_id))
    return dict(sorted(found.items()))


def excluded(simulation: Mapping[str, Any]) -> set[str]:
    """Whom lives never pairs, weds, makes a parent of or takes by age (Q-453)."""
    from app.apps.rpg.rules.arc import threads
    from app.apps.rpg.rules.brokers import world as brokers
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.life_stories.moves import followed
    from app.apps.rpg.rules.party.romance import stage_of
    from app.apps.rpg.rules.politics import state as politics

    found = set(protected(simulation)) | K.minors(simulation) | ({followed(simulation)} - {""})
    found |= threads.kept_people(simulation)
    for row in brokers.brokers(simulation):
        found |= set(brokers.keepers(row))
    for polity in politics.polities(simulation).values():
        for office in _d(_d(polity).get("offices")).values():
            found.add(politics.acting(_d(office)))
    found |= set(K.close_kin(simulation, K.HERO))
    found |= {K.other_end(tie, K.HERO) for tie in K.ties_of(simulation, K.HERO, include_ended=True)}
    for npc_id, row in K.people(simulation).items():
        if isinstance(row, Mapping) and row.get("settled") is True:
            found.add(_s(npc_id))
        elif stage_of(simulation, _s(npc_id)) not in ("", "none"):
            found.add(_s(npc_id))
    return found - {"", K.HERO}


def _kin_near(simulation: Mapping[str, Any], person: str, steps: int = KIN_STEPS) -> set[str]:
    """Everyone within ``steps`` ties of ``person``, any kind, ended ties included."""
    everything = list(K.ties(simulation, include_ended=True).values())
    seen, edge = {person}, {person}
    for _ in range(steps):
        reached = {K.other_end(tie, one) for tie in everything for one in edge
                   if one in (_s(tie.get("a")), _s(tie.get("b")))}
        edge = reached - seen
        seen |= reached
    return seen - {person}


def compatibility(simulation: Mapping[str, Any], one: str, other: str) -> int:
    """A closed table of the pair's profiles (romance's interest reads the hero's affection, never two profiles):
    close tempers and warmth, shared values and interests."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    a, b = profile_of(simulation, one), profile_of(simulation, other)
    score = 10 - 2 * abs(a.trait("warmth") - b.trait("warmth")) - 2 * abs(a.trait("temper") - b.trait("temper"))
    score -= abs(a.trait("caution") - b.trait("caution"))
    score += 2 * len(set(a.values) & set(b.values)) + len(set(a.interests) & set(b.interests))
    return score


def _profile(simulation: Mapping[str, Any], person: str):
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    return profile_of(simulation, person)


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def _roll(simulation: Mapping[str, Any], day: int, purpose: str, subject: str) -> float:
    return rng_for(_seed(simulation), day, purpose, stable_sub_index(subject)).random()


# --- the year's counts, read from what is stored ---------------------------------------------------------------------


def _in_year(day: Any, season: Mapping[str, int], today: int) -> bool:
    return isinstance(day, int) and not isinstance(day, bool) and season["year_first"] <= day <= today


def _counts(simulation: Mapping[str, Any], settlement: str, people: set[str], season: Mapping[str, int],
            today: int) -> dict[str, int]:
    ties = K.ties(simulation, include_ended=True)
    pairs = sum(1 for tie_id, tie in ties.items() if tie_id.startswith(TIE_PREFIX)
                and _s(tie.get("settlement")) == settlement and _in_year(tie.get("since"), season, today))
    weddings = sum(1 for tie in ties.values() if tie.get("kind") == "partner" and K.HERO not in (tie.get("a"), tie.get("b"))
                   and {_s(tie.get("a")), _s(tie.get("b"))} <= people and _in_year(tie.get("wed"), season, today))
    terms = [row for row in _d(lives_of(simulation).get(EXPECTING)).values()
             if _s(_d(row).get("settlement")) == settlement]
    born = [row for npc_id, row in K.people(simulation).items() if _s(npc_id).startswith(ID_PREFIX)
            and _s(_d(row).get("settlement")) == settlement]
    births = sum(1 for row in [*terms, *born] if _in_year(_d(row).get("expected_from", _d(row).get("since")),
                                                          season, today))
    return {"pairs": pairs, "weddings": weddings, "births": births, "open": len(terms)}


# --- the day's births ------------------------------------------------------------------------------------------------


def _described(simulation: Mapping[str, Any], parents: Sequence[str]) -> str:
    named = [_s(_d(K.people(simulation).get(parent)).get("name")) for parent in parents]
    named = [name for name in named if name]
    return f"the newborn of {' and '.join(named)}" if named else "a newborn"


def _orphans_home(simulation: Mapping[str, Any], parents: Sequence[str], settlement: str) -> str:
    """Where a child born to no living parent lives: with the first of the parents' close kin of the settlement who can
    take them in (family's care rule), else in the town's care, at the settlement itself."""
    from app.apps.rpg.rules.family.home import able_kin

    world = _d(_sections.world_model_of(simulation))
    kin = {person for parent in parents for person in K.close_kin(simulation, parent)}
    homes = [_s(_d(K.people(simulation).get(person)).get("location_id")) for person in able_kin(simulation, kin)]
    return next((home for home in homes if home and _settlement_of(world, home) == settlement), settlement)


def births(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Each world term whose due day has come, born that day (``PersonBorn``, never ``in_play``), whatever the
    setting: its own id, ``parent`` ties by birth to both, the living parent's home (an orphan's, ``_orphans_home``),
    a temper from the parents."""
    from app.apps.rpg.rules.family.home import child_profile

    made: list[StateChange] = []
    taken = set(K.people(simulation))
    for term_id, row in sorted(_d(lives_of(simulation).get(EXPECTING)).items()):
        row = _d(row)
        if int(row.get("due") or 0) > day:
            continue
        parents = sorted(_s(parent) for parent in _l(row.get("parents")) if _s(parent))
        if not parents:
            continue
        child = base = f"{ID_PREFIX}{parents[0]}:{day}"
        count = 1
        while child in taken:
            count += 1
            child = f"{base}:{count}"
        taken.add(child)
        living = [parent for parent in parents if K.alive(simulation, parent)]
        home = (_s(_d(K.people(simulation).get(living[0])).get("location_id")) if living
                else _orphans_home(simulation, parents, _s(row.get("settlement"))))
        person = {"id": child, "name": _described(simulation, parents), "unnamed": True, "role": "", "description": "",
                  "location_id": home, "born": {"day": day, "exact": True}, "age_band": "child", "stage": "infant",
                  "pronouns": pronouns.seeded(child),
                  "settlement": _s(row.get("settlement")), "expected_from": int(row.get("since") or day)}
        ties = [{"id": f"kin:lives:born:{child}:{parent}", "kind": "parent", "a": parent, "b": child, "by": "birth",
                 "since": day} for parent in parents]
        profile = {key: value for key, value in child_profile(simulation, child, parents, day).items()
                   if key not in ("marriage", "children")}  # a world's child grows up free to choose
        made += [PersonBorn(expecting_id=term_id, person=person, ties=ties), PersonProfiled(npc_id=child, profile=profile)]
    return made


# --- a season's turn -------------------------------------------------------------------------------------------------


def _pairing(simulation: Mapping[str, Any], settlement: str, people: list[str], out: set[str], room: int,
             season: Mapping[str, int], day: int, reserved: set[str]) -> list[StateChange]:
    candidates = [person for person in people if person not in out and K.band_of(simulation, person) == "adult"
                  and not K.current_partner(simulation, person) and not K.partner_free(simulation, person, "couple")
                  and _profile(simulation, person).romance != "closed"]
    pairs = []
    for one, other in combinations(sorted(candidates), 2):
        score = compatibility(simulation, one, other)
        if score >= COMPATIBLE_AT and other not in _kin_near(simulation, one):
            pairs.append((-score, one, other))
    made: list[StateChange] = []
    for _score, one, other in sorted(pairs):
        if room <= 0:
            break
        if one in reserved or other in reserved:
            continue  # a pair reserves both: no second tie naming either (the reducer checks each change)
        if _roll(simulation, day, "lives:pair", f"{settlement}|{one}|{other}") >= chance(PAIR_YEAR, season):
            continue
        reserved |= {one, other}
        made.append(KinTied(tie={"id": f"{TIE_PREFIX}{one}:{other}:{day}", "kind": "partner", "state": "couple",
                                 "a": one, "b": other, "since": day, "source": "lives", "settlement": settlement}))
        room -= 1
    return made


def _couples(simulation: Mapping[str, Any], people: set[str], out: set[str]) -> list[tuple[str, dict[str, Any]]]:
    found = []
    for tie_id, tie in sorted(K.ties(simulation).items()):
        pair = {_s(tie.get("a")), _s(tie.get("b"))}
        if tie.get("kind") == "partner" and tie.get("state") in K.CURRENT and pair <= people and not pair & out \
                and all(K.alive(simulation, person) for person in pair):
            found.append((tie_id, tie))
    return found


def _weddings(simulation: Mapping[str, Any], settlement: str, couples: list[tuple[str, dict[str, Any]]], room: int,
              season: Mapping[str, int], day: int, reserved: set[str]) -> list[StateChange]:
    from app.apps.rpg.rules.dialogue.profiles import marriage_wish

    made: list[StateChange] = []
    for tie_id, tie in couples:
        if room <= 0:
            break
        pair = (_s(tie.get("a")), _s(tie.get("b")))
        since = tie.get("since")
        if tie.get("state") != "couple" or set(pair) & reserved or not isinstance(since, int) \
                or since + season["length"] > day:
            continue
        if any(marriage_wish(_profile(simulation, person)) not in WILLING for person in pair):
            continue
        if any(K.partner_free(simulation, person, "wed", other=other) for person, other in (pair, pair[::-1])):
            continue
        if _roll(simulation, day, "lives:wed", tie_id) >= chance(WED_YEAR, season):
            continue
        reserved |= set(pair)
        made.append(Wed(tie_id=tie_id, day=day, place=settlement))
        room -= 1
    return made


def _children(simulation: Mapping[str, Any], pair: Sequence[str]) -> int:
    kids = [set(), set()]
    for index, parent in enumerate(pair):
        for tie in K.ties_of(simulation, parent, include_ended=True):
            if tie.get("kind") == "parent" and _s(tie.get("a")) == parent:
                kids[index].add(_s(tie.get("b")))
    return len(kids[0] & kids[1])


def _terms(simulation: Mapping[str, Any], settlement: str, couples: list[tuple[str, dict[str, Any]]], room: int,
           people_count: int, open_terms: int, season: Mapping[str, int], day: int) -> list[StateChange]:
    from app.apps.rpg.rules.dialogue.profiles import children_wish
    from app.apps.rpg.rules.population import MAX_COUNT

    expecting = _d(lives_of(simulation).get(EXPECTING))
    open_ties = {_s(_d(row).get("tie")) for row in expecting.values()}
    from app.apps.rpg.rules.belief.cultures import family_custom
    made: list[StateChange] = []
    for tie_id, tie in couples:
        if room <= 0 or people_count + open_terms >= MAX_COUNT:
            break
        pair = sorted((_s(tie.get("a")), _s(tie.get("b"))))
        if tie_id in open_ties or (tie.get("state") != "wed"
                                   and family_custom(simulation, pair[0], "couple_children") is not True):
            continue
        if any(K.band_of(simulation, person) != "adult" or not _aged(simulation, person) for person in pair):
            continue  # a person with no age makes no birth (section 4's bounds)
        if any(children_wish(_profile(simulation, person)) not in WILLING for person in pair):
            continue
        open_own = sum(1 for row in expecting.values() if _s(_d(row).get("tie")) == tie_id)
        if _children(simulation, pair) + open_own >= CHILDREN_MOST:
            continue
        if _roll(simulation, day, "lives:child", tie_id) >= chance(CHILD_YEAR, season):
            continue
        term_id = f"lives:{tie_id}:{day}"
        made.append(LivesExpected(expecting={"id": term_id, "tie": tie_id, "parents": pair, "settlement": settlement,
                                             "since": day, "due": day + TERM_DAYS}))
        open_terms += 1
        room -= 1
    return made


def age_chance(years: int) -> float:
    """The chance a year of dying of age (Q-455): 1% at 60, doubling every eight years, at most 30%; 0 before 60."""
    if years < AGE_FROM:
        return 0.0
    return min(AGE_MOST, AGE_FIRST * 2 ** ((years - AGE_FROM) / AGE_DOUBLES))


def _plague(simulation: Mapping[str, Any], settlement: str, day: int) -> bool:
    """Whether an economic ``plague`` under way covers the settlement (its own, its region's, the world's)."""
    from app.apps.rpg.foundation.state import coin_book
    from app.apps.rpg.rules.economy import events, market_trade

    model = market_trade.economy_of(_d(_sections.world_model_of(simulation)))
    under_way = events.running(_d(_d(_sections.world_economy_of(simulation)).get(coin_book.EVENTS)), day)
    return any(_s(row.get("kind")) == "plague" and events.covers(model, row, settlement) for row in under_way.values())


def _deaths(simulation: Mapping[str, Any], settlement: str, people: list[str], out: set[str],
            season: Mapping[str, int], day: int) -> list[StateChange]:
    """The settlement's elders who die of age this season: a birth record (exact or approximate), never anyone
    excluded or with the hero now, a seeded roll at the season's share of the year's chance (doubled by a plague)."""
    from app.apps.rpg.rules.routines import present_now

    here = set(present_now(simulation)[1])
    plague = _plague(simulation, settlement, day)
    made: list[StateChange] = []
    for person in people:
        if person in out or person in here or not K.born_of(simulation, person) \
                or K.band_of(simulation, person, day) != "elder":
            continue
        per_year = age_chance(K.age_years(simulation, person, day) or 0) * (2 if plague else 1)
        if per_year <= 0 or _roll(simulation, day, "lives:age", person) >= chance(min(1.0, per_year), season):
            continue
        row = _d(K.people(simulation).get(person))
        made.append(PersonDied(npc_id=person, cause="age", place=_s(row.get("location_id")) or settlement, day=day,
                               name=_s(row.get("name"))))
    return made


def after_deaths(simulation: Mapping[str, Any], deaths: Sequence[StateChange]) -> list[StateChange]:
    """What a death of age brings in the day rule, in the consequence step's order (Q-456): the estate settled while
    the ties stand, then family's news from the death's own place and day with the dead's ties ended after it.
    ``simulation`` is the day as the deaths leave it."""
    from app.apps.rpg.rules.family.news import estates, news_of

    return [*estates(simulation, deaths), *news_of(simulation, deaths)] if deaths else []


def _aged(simulation: Mapping[str, Any], person: str) -> bool:
    """The person has an age: a birth date or clock start, or an authored age band."""
    return bool(K.born_of(simulation, person)) or _s(_d(K.people(simulation).get(person)).get("age_band")) in K.BANDS


def season_turn(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """Each settlement's season's turn (or its baseline), and the cursors moved, in one ``LivesSeason``."""
    season = season_at(simulation, day)
    cursors = {key: value for key, value in _d(lives_of(simulation).get(SEASON)).items() if isinstance(value, int)}
    places = settlements(simulation)
    moved = {settlement: season["index"] for settlement in places if cursors.get(settlement) != season["index"]}
    if not moved:
        return []
    made: list[StateChange] = []
    if on(simulation):
        from app.apps.rpg.rules.health.sick import laid_up

        out = excluded(simulation)
        apart = out | laid_up(simulation, day)  # no match and no wedding for the laid up; age asks nothing of it
        level = activity(simulation)
        reserved: set[str] = set()
        for settlement, people in places.items():
            if settlement not in cursors or cursors[settlement] >= season["index"]:
                continue  # a baseline, or done this season: no rolls
            counts = _counts(simulation, settlement, set(people), season, day)
            made += _pairing(simulation, settlement, people, apart, PAIRS[level] - counts["pairs"], season, day, reserved)
            couples = _couples(simulation, set(people), out)
            made += _weddings(simulation, settlement, _couples(simulation, set(people), apart), WEDDINGS[level] - counts["weddings"], season, day,
                              reserved)
            made += _terms(simulation, settlement, couples, BIRTHS[level] - counts["births"], len(people),
                           counts["open"], season, day)
            made += _deaths(simulation, settlement, people, out, season, day)
    return [*made, LivesSeason(settlements=dict(sorted(moved.items())))]


def lives_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The two steps, every day: the day's births (reduced first, so the season's turn counts the newborns), then the
    season's turn, and what its deaths of age bring (estates, news, the dead's ties ended)."""
    from app.apps.rpg.foundation.state.reducer import reduce

    born = births(simulation, day)
    if born:
        document, _ = reduce({"simulation_state": dict(simulation)}, list(born))
        simulation = _d(_sections.simulation_state_of(document))
    turned = season_turn(simulation, day)
    deaths = [change for change in turned if isinstance(change, PersonDied)]
    if deaths:
        document, _ = reduce({"simulation_state": dict(simulation)}, list(turned))
        turned += after_deaths(_d(_sections.simulation_state_of(document)), deaths)
    return [*born, *turned]


# --- a newborn's name (Q-458) ----------------------------------------------------------------------------------------


NAME_MOST = 40  # a newborn's name, in characters
EXAMPLES = 12  # the world's own names the writer is shown


def waiting(simulation: Mapping[str, Any]) -> list[str]:
    """The world newborns still waiting for a name (``person:lives:…``, ``unnamed``), by id."""
    return sorted(_s(npc_id) for npc_id, row in K.people(simulation).items()
                  if _s(npc_id).startswith(ID_PREFIX) and _d(row).get("unnamed") is True)


def _scripts(text: str) -> set[str]:
    import unicodedata

    return {unicodedata.name(char, "UNKNOWN").split(" ")[0] for char in text if char.isalpha()}


def _first(name: str) -> str:
    return name.split(" ")[0].casefold() if name else ""


def _neighbours(simulation: Mapping[str, Any], child: str) -> list[str]:
    """The child's settlement's other people (their row's ``settlement`` when its home is no settlement's)."""
    world = _d(_sections.world_model_of(simulation))
    row = _d(K.people(simulation).get(child))
    settlement = _settlement_of(world, _s(row.get("location_id"))) or _s(row.get("settlement"))
    return [person for person in settlements(simulation).get(settlement, []) if person != child]


def name_refused(simulation: Mapping[str, Any], child: str, name: str) -> str:
    """Why a newborn's proposed name is refused (empty when it is taken): its length, letters in the world's own
    script, and no other person of the settlement already called so."""
    name = " ".join(_s(name).split())
    if not 2 <= len(name) <= NAME_MOST or len(name.split(" ")) > 3:
        return "a name is one to three words, at most 40 characters"
    if any(not (char.isalpha() or char in " '-\u2019") for char in name):
        return "a name has letters only"
    world_names = [_s(_d(row).get("name")) for npc_id, row in K.people(simulation).items()
                   if not _d(row).get("unnamed") and npc_id != child]
    known = set().union(*(_scripts(other) for other in world_names)) if world_names else set()
    if known and not _scripts(name) <= known:
        return "a name is written in the world's own script"
    taken = {_first(_s(_d(K.people(simulation).get(person)).get("name"))) for person in _neighbours(simulation, child)}
    if _first(name) in taken:
        return "someone of the settlement is already called so"
    return ""


def naming_digest(simulation: Mapping[str, Any], child: str) -> dict[str, Any]:
    """What the newborn's writer reads: the parents, the settlement, the world's voice, and the world's own names,
    sampled by code (a stable pick by the child's id), never the neighbours' names it may not repeat as examples."""
    world = _d(_sections.world_model_of(simulation))
    people = K.people(simulation)
    row = _d(people.get(child))
    parents = sorted(_s(tie.get("a")) for tie in K.ties_of(simulation, child)
                     if _s(tie.get("kind")) == "parent" and _s(tie.get("b")) == child)
    settlement = _settlement_of(world, _s(row.get("location_id"))) or _s(row.get("settlement"))
    taken = {_first(_s(_d(people.get(person)).get("name"))) for person in _neighbours(simulation, child)}
    names = sorted({_s(_d(other).get("name")).split(" ")[0] for npc_id, other in people.items()
                    if npc_id != child and not _d(other).get("unnamed") and _s(_d(other).get("name"))})
    pool = [name for name in names if name.casefold() not in taken]
    start = stable_sub_index(child) % len(pool) if pool else 0
    from app.apps.rpg.rules.belief.cultures import naming_of

    naming = naming_of(simulation, child)  # the home culture's manner of naming (belief-and-culture.md, 5.2)
    return {"parents": [_s(_d(people.get(parent)).get("name")) for parent in parents if _d(people.get(parent))],
            **({"pronouns": pronouns.of(row)} if pronouns.of(row) else {}),
            "settlement": _s(_d(_d(world.get("locations")).get(settlement)).get("name")) or settlement,
            "world": {"genre": _s(world.get("genre")), "tone": _s(world.get("tone"))},
            "examples": (pool[start:] + pool[:start])[:EXAMPLES], "avoid": sorted(taken),
            **({"naming": naming} if naming else {})}


def fold_name(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A world newborn's name from its naming job (``lives_name``): refused unless the child still waits and the
    name passes ``name_refused``."""
    from app.apps.rpg.foundation.state.changes import LivesNamed
    from app.apps.rpg.foundation.state.proposals import Folded, refused

    simulation = _d(_sections.simulation_state_of(document))
    child = _s(payload.get("child"))
    if child not in waiting(simulation):
        return refused(f"{child or '?'} waits for no name")
    name = " ".join(_s(payload.get("name")).split())
    reason = name_refused(simulation, child, name)
    if reason:
        return refused(reason)
    return Folded([LivesNamed(npc_id=child, name=name)])


__all__ = ["AGE_DOUBLES", "AGE_FROM", "AGE_MOST", "BIRTHS", "CHILD_YEAR", "after_deaths", "age_chance", "COMPATIBLE_AT", "ID_PREFIX", "NAME_MOST", "PAIRS", "PAIR_YEAR", "TERM_DAYS",
           "TIE_PREFIX", "WEDDINGS", "WED_YEAR", "births", "chance", "compatibility", "excluded", "fold_name",
           "lives_day", "lives_of", "name_refused", "naming_digest", "on", "season_at", "season_turn", "settlements",
           "waiting"]

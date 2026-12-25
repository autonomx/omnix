"""The hero's hearing (docs/rpg/design/stealth-and-intrigue.md, section 13). Pure.

A law whose watch row says where its court sits and who judges hears the hero between the arrest and the cells. One
hearing at a time is kept (``intrigue.hearing``), of one law's open identified offences.

- **Set** (``set_for``) as the cells take the hero, when they asked for it or an offence is of severity 3 or more; for
  the first morning at least a full day after.
- **Opened** (``opening``) by ``cells.released`` when the wait in the cells is over, or by the day's tick when a hero on
  bail stands where the court sits. The charges are read out with the witnesses that count, and the list is kept.
- **The points** against the hero, offence by offence, are what the law's records hold (``evidence``), with what the
  hero's moves (``court_moves``) took off or added (``points``).
- **The finding** (``finding``): not proved, lesser or proved; the sentence is served or paid by the cells' rules.
- **The day's tick** (``due``) drops a hearing that can't sit, opens it, ends one that has sat all day, puts one off
  once while another law holds the hero, and counts a missed one.

The judge's words are the model's; the finding, its reasons and the sentence are this module's.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    FineRaised,
    FineRemitted,
    HearingClosed,
    HearingMoved,
    HearingSet,
    HushSettled,
    LocationChanged,
    OffenceSettled,
    PresenceChanged,
    PurseChanged,
    ReportMade,
    StandingChanged,
    StandingRecovered,
    StateChange,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import record as R
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.place_condition import out_of_use
from app.apps.rpg.foundation.state.authorities import sovereign_of

DAY = L.MINUTES_PER_DAY
HOUR = 9 * 60  # when a court sits
GRACE = 3 * 60  # how long it waits for somebody on bail
SITS = 8 * 60  # how long it sits, once open
SEVERE = 3  # an offence that always has a hearing
CAUGHT, GOODS, ONE, MORE = 4, 3, 2, 3  # the points against (one witness; two or more)
OF_THE_WATCH = frozenset({"resisting", "bribery", "escape", "jailbreak", "smuggling", "perjury"})  # done to the law itself
LESSER_KILLING_DAYS = 7
KILLING_MEALS = 60  # what a killing counts as where a court's coin is reckoned
BAIL_SINK, BAIL_MINT = "sink:bail", "mint:bail"
ACQUITTED, LESSER, PROVED = "acquitted", "lesser", "proved"

# What a court is called where the world's row doesn't say: by its government's kit (political_kits.py).
TITLES = {"feudal": "the reeve's morning", "civic": "the magistrate", "republic": "the magistrate",
          "warlord": "the captain's table"}


@dataclass(frozen=True)
class Court:
    place_id: str
    judge_id: str
    name: str


def person(simulation: Mapping[str, Any], npc_id: str) -> str:
    return world_view(simulation).person(npc_id).called()


def _place(simulation: Mapping[str, Any], place_id: str) -> str:
    return world_view(simulation).place(place_id).name


def listed(names: Sequence[str]) -> str:
    names = [name for name in names if name]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


# -- where and before whom --------------------------------------------------------------------------------------------


def judge_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """Who judges by a watch row: the person it names, else whoever holds the office it names in the law's government;
    "" when nobody living does, the hero does, or the one who does is held or sought themself."""
    from app.apps.rpg.rules.crime.others import held_now, sought_now
    from app.apps.rpg.rules.routines import gone
    from app.apps.rpg.rules.intrigue.captives import is_held
    from app.apps.rpg.foundation.state import politics_book as P

    named = _s(row.get("judge_id"))
    if not named and _s(row.get("judge_office")) and P.has_politics(simulation):
        office = _d(_d(_government(simulation, row).get("offices")).get(_s(row.get("judge_office"))))
        named = P.acting(office)
    if not named or named == P.HERO or gone(simulation, named) or named in sought_now(simulation):
        return ""
    return "" if named in held_now(simulation, L.today(simulation)) or is_held(simulation, named) else named


def _government(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import politics_book as P

    if not P.has_politics(simulation):
        return {}
    return _d(P.polity(simulation, _s(row.get("group_id")))) or _d(
        P.polity(simulation, sovereign_of(simulation, _s(row.get("court_id")))))


def title(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What the court is called: the world's word, else its government's kind's."""
    if _s(row.get("court_name")):
        return _s(row.get("court_name"))
    government = _government(simulation, row)
    if not government:
        return "the court"
    from app.apps.rpg.rules.political_kits import kit_of

    return TITLES.get(kit_of(government).id, "the tribunal")


def sits(simulation: Mapping[str, Any], law_id: str, *, near: str = "", place: str = "") -> Court | None:
    """The law's court that can sit now: at ``place`` when that is given, else the one of ``near``'s own row, else the
    first. None without a judge, for a law with no jail to hold anybody in, or in a courthouse that can't be used
    (building-and-places.md, 3.1)."""
    world = L.world_of(simulation)
    rows = L.courts(world, law_id)
    if not rows or not L.jails(world, law_id):
        return None
    if place:
        rows = [row for row in rows if _s(row.get("court_id")) == place]
    elif near:
        own = _s(L.row_for(world, near).get("location_id"))
        rows = sorted(rows, key=lambda row: _s(row.get("location_id")) != own)
    for row in rows:
        judge = judge_of(simulation, row)
        if judge and not out_of_use(simulation, _s(row.get("court_id"))):
            return Court(_s(row.get("court_id")), judge, title(simulation, row))
    return None


def morning(minute: int) -> int:
    """The first time a court sits at or after ``minute``."""
    return -(-(minute - HOUR) // DAY) * DAY + HOUR


# -- the hearing kept -------------------------------------------------------------------------------------------------


def hearing(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's hearing, set or open; {} for none."""
    return _d(_d(_sections.intrigue_of(simulation)).get("hearing"))


def is_open(row: Mapping[str, Any]) -> bool:
    return "witnesses" in row


def standing_for(simulation: Mapping[str, Any]) -> bool:
    """Whether the hero is before a court now."""
    return is_open(hearing(simulation))


def charges(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The offences a hearing is about, oldest first: every one the law holds open before it opens, its own list
    after."""
    offences = L.open_offences(simulation, _s(row.get("law_id")))
    if not is_open(row):
        return offences
    kept = {_s(one) for one in _l(row.get("incidents"))}
    return [case for case in offences if _s(case.get("incident_id")) in kept]


def _severity(case: Mapping[str, Any]) -> int:
    return _int(case.get("severity")) or R.SEVERITY.get(_s(case.get("kind")), 1)


def killing_among(offences: Sequence[Mapping[str, Any]]) -> bool:
    return any(_s(case.get("kind")) == "killing" for case in offences)


def set_for(simulation: Mapping[str, Any], law_id: str, *, at: str, asked: bool) -> HearingSet | None:
    """The hearing set as ``law_id``'s watch takes the hero from ``at``: when they asked for one, or an offence is
    severe enough that there always is. None while one is set, and where no court sits."""
    if hearing(simulation) or not L.courts(L.world_of(simulation), law_id):
        return None
    offences = L.open_offences(simulation, law_id)
    severe = any(_severity(case) >= SEVERE for case in offences)
    if not offences or not (severe or asked):
        return None
    court = sits(simulation, law_id, near=at)
    if court is None:
        return None
    minute = morning(L.now(simulation) + DAY)
    return HearingSet(law_id=law_id, place_id=court.place_id, judge_id=court.judge_id,
                      incident_ids=[_s(case.get("incident_id")) for case in offences], day=minute // DAY, minute=minute,
                      asked=asked and not severe)


# -- what stands against the hero -------------------------------------------------------------------------------------


def witnesses(simulation: Mapping[str, Any], law_id: str, incident_id: str) -> list[str]:
    """Who saw the act, comes to a report about it and can come: the ones a court counts (section 13)."""
    from app.apps.rpg.rules.routines import gone

    section = L.state(simulation)
    case = LB.case(section, law_id, incident_id)
    if _s(case.get("kind")) in OF_THE_WATCH:
        return []
    act = LB.act(section, _s(case.get("act_id")))
    if not act:  # a threat: the one it was made to
        victim = _s(case.get("victim_id"))
        return [victim] if victim and not gone(simulation, victim) else []
    hushed = _d(section.get(LB.HUSHED))
    said = [_s(_d(row).get("npc_id")) for row in _l(act.get("decisions"))
            if _s(_d(row).get("decision")) != "arrest" and R.reports(hushed, _s(case.get("act_id")), _d(row))]
    return [npc for npc in dict.fromkeys(said) if npc and not gone(simulation, npc)]


def known_witnesses(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """Whom the hero knows to have seen each offence, quiet or not: never whether they will say so."""
    row, section = hearing(simulation), L.state(simulation)
    out: dict[str, list[str]] = {}
    for case in charges(simulation, row) if row else []:
        act = LB.act(section, _s(case.get("act_id")))
        saw = [_s(_d(one).get("npc_id")) for one in _l(act.get("decisions"))]
        if not act and _s(case.get("kind")) not in OF_THE_WATCH and _s(case.get("victim_id")):
            saw = [_s(case.get("victim_id"))]
        out[_s(case.get("incident_id"))] = [npc for npc in dict.fromkeys(saw) if npc]
    return out


def tier(count: int) -> int:
    return 0 if count <= 0 else ONE if count == 1 else MORE


def _arrested_for(row: Mapping[str, Any], offences: Sequence[Mapping[str, Any]]) -> str:
    """The offence of the arrest itself, to which resisting it, or trying the cell's door, is counted: the gravest, the
    newest of equals."""
    others = [case for case in offences if _s(case.get("kind")) != "resisting"]
    resisted = len(others) < len(offences)
    if not (row.get("tried") or resisted):
        return ""
    if not others:
        return _s(offences[-1].get("incident_id")) if row.get("tried") and offences else ""
    return _s(max(enumerate(others), key=lambda one: (_severity(one[1]), one[0]))[1].get("incident_id"))


def infamous(simulation: Mapping[str, Any], place_id: str) -> bool:
    """Whether the settlement knows the hero, and for something bad."""
    from app.apps.rpg.rules.word.reputation import DEFAULT_SIGN, reputation

    said = reputation(simulation, settlement_of(L.world_of(simulation), place_id) or place_id, L.today(simulation))
    return said["level"] in {"known", "famous"} and any(DEFAULT_SIGN.get(trait, 0) < 0 for trait in said["traits"])


def evidence(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, list[tuple[int, str]]]:
    """What stands against the hero for each offence: (points, the sentence that says so), as the law's records hold
    it. The witnesses are the hearing's own list once it is open."""
    section, law_id = L.state(simulation), _s(row.get("law_id"))
    offences = charges(simulation, row)
    arrested, known_for = _arrested_for(row, offences), infamous(simulation, _s(row.get("place_id")))
    out: dict[str, list[tuple[int, str]]] = {}
    for case in offences:
        incident_id, how = _s(case.get("incident_id")), _s(_d(case.get("identified")).get("how"))
        act = LB.act(section, _s(case.get("act_id")))
        found: list[tuple[int, str]] = []
        if how == "confessed":
            found.append((CAUGHT, "You confessed to it."))
        elif (how == "caught" or _s(case.get("kind")) in OF_THE_WATCH
              or any(_s(_d(one).get("decision")) == "arrest" for one in _l(act.get("decisions")))):
            found.append((CAUGHT, "The watch caught you at it."))
        elif how == "recognized":
            found.append((GOODS, "What was stolen was known for what it was, on you."))
        elif how == "named":
            found.append((GOODS, "What was found there names you."))
        said = (_l(_d(row.get("witnesses")).get(incident_id)) if is_open(row)
                else witnesses(simulation, law_id, incident_id))
        if said:
            names = [person(simulation, _s(npc)) for npc in said]
            found.append((tier(len(said)), f"{listed(names)} saw you do it."))
        if incident_id == arrested:
            found.append((1, "You tried to get out of the cells." if row.get("tried") else "You resisted arrest."))
        if known_for:
            found.append((1, "You have a bad name here."))
        out[incident_id] = found
    return out


def points(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, int]:
    """The points left against the hero for each offence, after what was done at the hearing; never below 0."""
    out = {incident: sum(one for one, _ in found) for incident, found in evidence(simulation, row).items()}
    for move in _l(row.get("moves")):
        for incident, change in _d(_d(move).get("points")).items():
            if incident in out:
                out[incident] = max(0, out[incident] + _int(change))
    return out


def pleaded(row: Mapping[str, Any]) -> set[str]:
    return {_s(one) for move in _l(row.get("moves")) if _d(move).get("move") == "plead"
            for one in _l(_d(move).get("incidents"))}


def offence_words(simulation: Mapping[str, Any], case: Mapping[str, Any]) -> str:
    place = _place(simulation, _s(case.get("place_id")))
    kind = _s(case.get("kind"))
    said = "cheating" if kind == "cheat" else kind.replace("_", " ")
    return said + (f" at {place}" if place else "")


# -- opening ----------------------------------------------------------------------------------------------------------


def opening(simulation: Mapping[str, Any], court: Court) -> tuple[list[StateChange], list[str]]:
    """The hearing opens: the hero brought to the court's place, the charges read out with the witnesses that count."""
    from app.apps.rpg.rules import routines

    row = hearing(simulation)
    law_id = _s(row.get("law_id"))
    offences = L.open_offences(simulation, law_id)
    ids = [_s(case.get("incident_id")) for case in offences]
    said = {incident: witnesses(simulation, law_id, incident) for incident in ids}
    at_hour = max(L.now(simulation), _int(row.get("minute")))
    section = L.state(simulation)
    pending = {(act_id, _s(_d(one).get("npc_id"))): _s(_d(one).get("decision")) for act_id, act in sorted(
        _d(section.get(LB.ACTS)).items()) for one in _l(_d(act).get("decisions")) if not _s(_d(one).get("done"))}
    told: list[StateChange] = []  # what they meant to report is said here, before the court
    for case in offences:
        act_id = _s(case.get("act_id"))
        for npc in said[_s(case.get("incident_id"))]:
            decision = pending.get((act_id, npc))
            if decision == "hush" and _d(_d(section.get(LB.HUSHED)).get(f"{act_id}|{npc}")).get("status") == LB.OPEN:
                told.append(HushSettled(act_id=act_id, npc_id=npc, paid=False))
            if decision in {"hush", "report_later"}:
                told.append(ReportMade(act_id=act_id, npc_id=npc))
    opened = HearingMoved(move="opened", who=court.judge_id, incident_ids=ids, witnesses=said, day=at_hour // DAY,
                          minute=at_hour)
    here = routines.hero_location(simulation)
    came = list(dict.fromkeys([court.judge_id, *(npc for who in said.values() for npc in who)]))
    changes: list[StateChange] = [opened, *told]
    if here != court.place_id:
        changes.append(LocationChanged(location_id=court.place_id, location_name=_place(simulation, court.place_id)))
    else:
        at, present = routines.present_now(simulation)
        came = list(dict.fromkeys([*(present if at == here else ()), *came]))
    changes.append(PresenceChanged(location_id=court.place_id, present_npc_ids=tuple(came)))
    lines = [f"You are brought before {court.name}: {person(simulation, court.judge_id)} hears the case."]
    read = evidence(simulation, {**row, "incidents": ids, "witnesses": said})
    for case in offences:
        reasons = " ".join(words for _, words in read[_s(case.get("incident_id"))])
        lines.append(f"The charge is {offence_words(simulation, case)}. {reasons or 'Nobody speaks to it.'}")
    return changes, lines


# -- the finding ------------------------------------------------------------------------------------------------------


def _standing_back(simulation: Mapping[str, Any], law_id: str, cases: Sequence[Mapping[str, Any]]) -> list[StateChange]:
    """Half of the standing the acquitted offences cost, no more than is still lost."""
    group = L.group_of(law_id)
    lost = _int(_d(L.state(simulation).get(LB.STANDING_LOST)).get(group))
    now = _int(_d(_sections.group_standing_of(simulation)).get(group))
    back = min(lost, 100 - now, sum(-R.STANDING_PER_SEVERITY * _severity(case) for case in cases) // 2)
    return [StandingChanged(group_id=group, delta=back, source="crime:recovered"),
            StandingRecovered(group_id=group, delta=back)] if group and back > 0 else []


def finding(simulation: Mapping[str, Any], *, now: int) -> tuple[list[StateChange], list[str]]:
    """What the court finds for each offence, by the points left, and what follows (section 13)."""
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.economy.trade import coins

    row = hearing(simulation)
    law_id = _s(row.get("law_id"))
    offences, left, guilty_by_word = charges(simulation, row), points(simulation, row), pleaded(row)
    findings: dict[str, str] = {}
    changes: list[StateChange] = []
    lines: list[str] = []
    for case in offences:
        incident, words = _s(case.get("incident_id")), offence_words(simulation, case)
        found = LESSER if incident in guilty_by_word else (
            ACQUITTED if left[incident] <= 1 else LESSER if left[incident] == 2 else PROVED)
        findings[incident] = found
        owed, killing = LB.fine_outstanding(case), _s(case.get("kind")) == "killing"
        if found == ACQUITTED:
            lines.append(f"Of the {words}: not proved.")
            continue
        if found == LESSER and owed > 1 and not killing:
            changes.append(FineRemitted(law_id=law_id, incident_id=incident, coins=owed // 2, why="court"))
            owed -= owed // 2
        elif found == PROVED and row.get("asked") and owed >= 4 and not killing:
            changes.append(FineRaised(law_id=law_id, incident_id=incident, coins=owed // 4))
            owed += owed // 4
        lines.append(f"Of the {words}: " + ("guilty, by your own word" if incident in guilty_by_word else
                                            "guilty of the lesser part" if found == LESSER else "proved")
                     + ("." if killing or not owed else f", {coins(owed, simulation)}."))
    lied = any(_d(move).get("lie") for move in _l(row.get("moves")))
    acquitted = [case for case in offences if findings[_s(case.get("incident_id"))] == ACQUITTED]
    closed = HearingClosed(law_id=law_id, how="found", findings=findings, day=now // DAY,  # type: ignore[arg-type]
                           lied=[key for key, found in findings.items() if lied and found != PROVED])
    if acquitted:
        changes.append(OffenceSettled(law_id=law_id, how="acquitted",
                                      incident_ids=[_s(case.get("incident_id")) for case in acquitted]))
        changes += _standing_back(simulation, law_id, acquitted)
    guilty = [case for case in offences if findings[_s(case.get("incident_id"))] != ACQUITTED]
    changes = [closed, *changes]
    after = R.applied(simulation, changes)
    if not guilty:
        ended, said = cells.freed(after)
        return [*changes, *ended], [*lines, *said]
    ids = [_s(case.get("incident_id")) for case in guilty]
    hours = sentence(after, law_id, ids, [key for key in ids if findings[key] == PROVED])
    ended, said = cells.sentenced(after, ids, hours=hours, now=now, waited=_int(row.get("waited")))
    return [*changes, *ended], [*lines, *said]


def sentence(simulation: Mapping[str, Any], law_id: str, guilty: Sequence[str], proved: Sequence[str]) -> int:
    """The hours the found offences come to: the cells' own rule for the fines, 14 days for a killing proved and 7 for
    a lesser finding of one."""
    from app.apps.rpg.rules.crime import cells

    cases = [case for case in L.open_offences(simulation, law_id) if _s(case.get("incident_id")) in guilty]
    killings = [case for case in cases if _s(case.get("kind")) == "killing"]
    if any(_s(case.get("incident_id")) in proved for case in killings):
        return cells.KILLING_DAYS * 24
    hours = cells.hours_for(simulation, L.fine_due([case for case in cases if case not in killings]))
    return max(hours, LESSER_KILLING_DAYS * 24) if killings else hours


# -- what can go wrong before it opens --------------------------------------------------------------------------------


def bail_back(row: Mapping[str, Any]) -> list[StateChange]:
    bail = _int(row.get("bail"))
    return [PurseChanged(delta_copper=bail, reason="bail", counterparty=BAIL_MINT)] if bail > 0 else []


def closed(simulation: Mapping[str, Any]) -> list[StateChange]:
    """The hearing closed with nothing found: the offences as open as they were."""
    row = hearing(simulation)
    return [HearingClosed(law_id=_s(row.get("law_id")), how="dropped", day=L.today(simulation))] if row else []


def dropped(simulation: Mapping[str, Any], *, now: int) -> tuple[list[StateChange], list[str]]:
    """A hearing that can't sit any more, or has nothing left to hear: bail comes back, and a hero waiting in the
    cells serves or pays as without one, or is let go where there are no cells."""
    from app.apps.rpg.rules.crime import cells

    row, stay = hearing(simulation), cells.held(simulation)
    law_id = _s(row.get("law_id")) or _s(stay.get("law_id"))
    changes = [*closed(simulation), *bail_back(row)]
    offences = L.open_offences(simulation, law_id)
    lines = ["There will be no hearing: " + ("the court can't sit." if offences else "nothing is held against you.")]
    if _int(row.get("bail")):
        lines.append("Your bail comes back to you.")
    if not stay.get("awaiting") or _s(stay.get("law_id")) != law_id:
        return changes, lines
    after = R.applied(simulation, changes)
    if not offences:
        ended, said = cells.freed(after)
    elif _s(stay.get("place_id")) not in L.jails(L.world_of(simulation), law_id):
        ended, said = cells.let_go(after)
    else:
        ids = [_s(case.get("incident_id")) for case in offences]
        ended, said = cells.sentenced(after, ids, hours=cells.sentence_hours(after, law_id, L.fine_due(offences), 0),
                                      now=now, waited=_int(row.get("waited")))
    return [*changes, *ended], [*lines, *said]


def missed(simulation: Mapping[str, Any], *, now: int) -> tuple[list[StateChange], list[str]]:
    """The hero on bail who didn't come: the bail is lost, and it is an escape (section 13)."""
    from app.apps.rpg.rules.crime.bounties import after_escape

    row = hearing(simulation)
    law_id, place = _s(row.get("law_id")), _s(row.get("place_id"))
    changes: list[StateChange] = [HearingClosed(law_id=law_id, how="missed", day=now // DAY)]
    after = R.applied(simulation, changes)
    incident = f"inc:{law_id}:missed:{now // DAY}"
    fled = [R.known(law_id, incident, "escape", place_id=place, day=now // DAY, simulation=after),
            *R.identify(after, law_id=law_id, incident_id=incident, kind="escape", how="caught")]
    posted, said = after_escape(after, law_id, fled, place_id=place)
    return [*changes, *fled, *posted], ["The hour of your hearing has passed without you. Your bail is lost, and the "
                                        "watch is looking for you.", *said]


# -- the day's tick ---------------------------------------------------------------------------------------------------


def expected_at(simulation: Mapping[str, Any], now: int) -> int | None:
    """The hour a hero on bail has to be at the court, while it is still to come: a wait or a rest stops for it."""
    from app.apps.rpg.rules.crime import cells

    row = hearing(simulation)
    minute = _int(row.get("minute"))
    return minute if row and not is_open(row) and minute > now and not cells.held(simulation) else None


def due(simulation: Mapping[str, Any], *, before: int, after: int, road_until: int = 0
        ) -> tuple[list[StateChange], list[str]]:
    """The tick's step for a hearing that is set (module docstring); nothing without one. ``road_until``: the minute
    the turn's journey ends, when there is one: until then the hero isn't yet where it brings them."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import cells

    row = hearing(simulation)
    if not row:
        return [], []
    minute, law_id = _int(row.get("minute")), _s(row.get("law_id"))
    if is_open(row):
        return finding(simulation, now=after) if after >= minute + SITS else ([], [])
    court = sits(simulation, law_id, place=_s(row.get("place_id")))
    if court is None or not L.open_offences(simulation, law_id):
        return dropped(simulation, now=after)
    if after < minute:
        return [], []
    stay = cells.held(simulation)
    if stay and _s(stay.get("law_id")) == law_id:
        return cells.released(simulation, now=after)
    if stay:
        if row.get("put_off"):
            return missed(simulation, now=after)
        return _put_off(max(after, _int(stay.get("until"))))
    if _d(_sections.combat_state_of(simulation)).get("active") is True:
        return [], []
    if routines.hero_location(simulation) == court.place_id and max(before, road_until) < minute + GRACE:
        return appear(simulation, court, now=after)
    return missed(simulation, now=after) if after >= minute + GRACE else ([], [])


def _put_off(free_at: int) -> tuple[list[StateChange], list[str]]:
    """To a morning a hero let out far away can come by: at least a full day after they are free."""
    later = morning(free_at + DAY)
    return [HearingMoved(move="put_off", day=later // DAY, minute=later)], [
        "Your hearing is put off: you have a full day after you are free to come to it."]


def served_through(simulation: Mapping[str, Any], *, law_id: str, until: int) -> tuple[list[StateChange], list[str]]:
    """A stay in ``law_id``'s cells that ends at ``until``, past the hour of another law's hearing or less than a
    full day before it, too late for a long road: put off, once."""
    row = hearing(simulation)
    if not row or is_open(row) or row.get("put_off") or _s(row.get("law_id")) == law_id \
            or _int(row.get("minute")) > until + DAY:
        return [], []
    return _put_off(until)


def appear(simulation: Mapping[str, Any], court: Court, *, now: int) -> tuple[list[StateChange], list[str]]:
    """The hero on bail gives themselves up to the court at its hour: the bail comes back, and it opens."""
    from app.apps.rpg.rules.crime import cells

    row = hearing(simulation)
    taken, lines = cells.custody(simulation, _s(row.get("law_id")), at=court.place_id, now=now)
    back = bail_back(row)
    changes = [*back, *taken]
    opened, said = opening(R.applied(simulation, changes), court)
    return [*changes, *opened], [*(["You came, and your bail comes back to you."] if back else []), *lines, *said]


def attending(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Who has to be where the court sits while it hears the hero: the judge, the witnesses, whoever was called."""
    row = hearing(simulation)
    if not is_open(row):
        return {}
    called = [_s(_d(move).get("who")) for move in _l(row.get("moves")) if _d(move).get("move") == "call"]
    came = [_s(row.get("judge_id")), *(_s(npc) for who in _d(row.get("witnesses")).values() for npc in _l(who)), *called]
    return {npc: _s(row.get("place_id")) for npc in came if npc}


def can_bail(simulation: Mapping[str, Any]) -> int:
    """What bail costs: half the fines due; 0 when there is none to be had (a killing, or an hour already come)."""
    from app.apps.rpg.rules.crime import cells

    row, stay = hearing(simulation), cells.held(simulation)
    if not row or is_open(row) or not stay.get("awaiting") or _int(row.get("bail")):
        return 0
    offences = charges(simulation, row)
    return 0 if killing_among(offences) or not offences else max(1, L.fine_due(offences) // 2)


__all__ = ["ACQUITTED", "BAIL_MINT", "BAIL_SINK", "Court", "GRACE", "HOUR", "KILLING_MEALS", "LESSER", "OF_THE_WATCH",
           "PROVED", "SITS", "appear", "attending", "bail_back", "can_bail", "charges", "closed", "dropped", "due",
           "evidence", "expected_at", "finding", "hearing", "infamous", "is_open", "judge_of", "killing_among", "known_witnesses", "listed", "missed",
           "morning", "offence_words", "opening", "person", "pleaded", "points", "sentence", "set_for", "sits",
           "standing_for", "tier", "title", "witnesses"]

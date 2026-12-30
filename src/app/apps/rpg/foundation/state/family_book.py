"""The ``family`` section's reductions (docs/rpg/design/family.md, section 13), called only by the reducer.

``apply`` takes the section as it is, the simulation it lives in (for the tie graph the partner check reads), and one
family change, and returns the section after it; a change that would break the graph raises ``FamilyRefused``,
which the reducer turns into ``ChangeRejected``. The one-partner invariant (section 3, Q-381) is held here for every
change on ``PARTNER_WRITES`` that makes a current partner.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s

from . import kinship
from .changes import (
    ConflictResolved, ConflictTold, EstateSettled, FeudEnded, FeudMet, FeudSworn, KinLearned, KinNewsNamed, KinNewsSent, KinTied,
    KinUntied,
    Apprenticed, CareChanged, CarerPaid, CarerRemoved, CarerSet, ChildBorn, ChildExpected, ExpectingHomeChosen,
    StallKept, LivesExpected, LivesSeason, PersonBorn, FuneralAttended, FuneralRemembered,
    FamilyScene, HeroKinMade, MatchDeclined, MatchMade, StrainCounted, ClosenessChanged, HelpGiven, HomeLost, HomeSet, HouseholdOwed, MarriageAsked,
    MarriageEnded, MilestoneReached, NewsHeard, RebandedTold, Wed, WordPassed,
)

# Every change type that makes a partner tie or changes its state (section 3): the reducer's partner check is called
# for those that make a current partner, and a gate requires every change that alters a partner tie to be listed.
PARTNER_WRITES = ("kin_tied", "kin_untied", "conflict_resolved", "population_folded", "wed", "marriage_ended",
                  "hero_kin_made", "match_made")
PARTNER_MAKERS = ("kin_tied", "conflict_resolved", "wed", "hero_kin_made", "match_made")
# Every change type by which a person dies (section 5): family's step reads deaths only through it, and a gate requires
# every change that flips a person's ``dead`` to be listed.
DEATH_CHANGES = ("companion_died", "person_finished", "person_died")


class FamilyRefused(ValueError):
    """A family change the graph can't take."""



def _partner_gone(held: dict[str, Any], tie: Mapping[str, Any]) -> None:
    """A partner tie ended, parted or by a death (section 6): neither of the pair still asks to end it, and neither
    keeps the hero's home (the home stays with whoever owns it)."""
    pair = (_s(tie.get("a")), _s(tie.get("b")))
    held["requests"] = {npc: row for npc, row in _d(held.get("requests")).items() if npc not in pair}
    home = _d(held.get("home"))
    if home and _s(home.get("keeper")) in pair:
        held["home"] = {**home, "keeper": ""}

def _tie_checked(simulation: Mapping[str, Any], tie: Mapping[str, Any]) -> dict[str, Any]:
    """A made tie, whole and allowed: its kind and ends, its id new, and for a partner the one-partner check."""
    row = dict(tie)
    tie_id, kind, a, b = _s(row.get("id")), _s(row.get("kind")), _s(row.get("a")), _s(row.get("b"))
    if not tie_id.startswith("kin:") or kind not in kinship.KINDS or not a or not b or a == b:
        raise FamilyRefused("a tie has an id, a kind and two people")
    if tie_id in kinship.ties(simulation, include_ended=True):
        raise FamilyRefused(f"{tie_id} is a tie already")
    for person in (a, b):
        if person != kinship.HERO and not isinstance(kinship.people(simulation).get(person), Mapping):
            raise FamilyRefused(f"no person {person}")
    if kind == "partner":
        state = _s(row.get("state"))
        for person, other in ((a, b), (b, a)):
            why = kinship.partner_free(simulation, person, state, other=other)
            if why:
                raise FamilyRefused(why)
        if kinship.partner_tie(simulation, a, b):
            raise FamilyRefused(f"{a} and {b} have a partner tie already")
    row.setdefault("source", "made")
    return row


def _tie_moved(held: dict[str, Any], simulation: Mapping[str, Any], tie_id: str, fields: Mapping[str, Any]) -> None:
    """A standing tie's fields changed: the campaign's own in place, a world's through ``tie_changes``."""
    if tie_id in _d(held.get("ties")):
        held["ties"] = {**_d(held.get("ties")), tie_id: {**_d(_d(held["ties"]).get(tie_id)), **fields}}
    else:
        changes = _d(held.get("tie_changes"))
        held["tie_changes"] = {**changes, tie_id: {**_d(changes.get(tie_id)), **fields}}
    del simulation


def apply(section: Mapping[str, Any], simulation: Mapping[str, Any], change: Any) -> dict[str, Any]:
    held = {key: value for key, value in _d(section).items()}
    if isinstance(change, KinTied):
        tie = _tie_checked(simulation, change.tie)
        held["ties"] = {**_d(held.get("ties")), tie["id"]: tie}
    elif isinstance(change, KinUntied):
        everything = kinship.ties(simulation, include_ended=True)
        tie = everything.get(change.tie_id)
        if tie is None or tie.get("ended") not in (None, ""):
            raise FamilyRefused(f"no standing tie {change.tie_id}")
        ended = {"ended": change.day, "why": change.why}
        if change.tie_id in _d(held.get("ties")):
            held["ties"] = {**_d(held.get("ties")), change.tie_id: {**_d(_d(held["ties"]).get(change.tie_id)), **ended}}
        else:
            changes = _d(held.get("tie_changes"))
            held["tie_changes"] = {**changes, change.tie_id: {**_d(changes.get(change.tie_id)), **ended}}
        if tie.get("kind") == "partner":
            _partner_gone(held, tie)
    elif isinstance(change, ConflictTold):
        conflicts = _d(held.get("conflicts"))
        if not all(npc in conflicts for npc in change.npc_ids):
            raise FamilyRefused("a conflict told is one the upgrade recorded")
        held["conflicts"] = {**conflicts, **{npc: {**_d(conflicts[npc]), "told": True} for npc in change.npc_ids}}
    elif isinstance(change, ConflictResolved):
        conflicts = _d(held.get("conflicts"))
        if change.npc_id not in conflicts:
            raise FamilyRefused(f"no conflict with {change.npc_id}")
        held["conflicts"] = {npc: row for npc, row in conflicts.items() if npc != change.npc_id}
        if change.tie:
            # the conflict leaves the section first, so the partner check reads the graph without it
            tie = _tie_checked(simulation, change.tie)
            held["ties"] = {**_d(held.get("ties")), tie["id"]: tie}
    elif isinstance(change, RebandedTold):
        rebanded = _d(held.get("rebanded"))
        held["rebanded"] = {**rebanded, **{npc: {**_d(rebanded.get(npc)), "told": True} for npc in change.npc_ids
                                           if npc in rebanded}}
    elif isinstance(change, WordPassed):
        passed = [_s(npc) for npc in held.get("word_passed") or () if _s(npc)]
        held["word_passed"] = sorted({*passed, *change.npc_ids})
    elif isinstance(change, KinNewsSent):
        news = _d(held.get("news"))
        for record in change.records:
            record_id = _s(record.get("id"))
            if not record_id or record_id in news:
                raise FamilyRefused(f"news {record_id or '?'} is sent already")
            news = {**news, record_id: {**dict(record), "status": "due"}}
        held["news"] = news
    elif isinstance(change, KinLearned):
        news = _d(held.get("news"))
        record = _d(news.get(change.record_id))
        if record.get("status") != "due":
            raise FamilyRefused(f"no news due {change.record_id}")
        held["news"] = {**news, change.record_id: {**record, "status": "delivered" if change.delivered
                                                   else "undelivered", "landed": change.day}}
        if change.delivered and change.grief:
            held["grief"] = {**_d(held.get("grief")), _s(record.get("to")): dict(change.grief)}
    elif isinstance(change, KinNewsNamed):
        news = _d(held.get("news"))
        record = _d(news.get(change.record_id))
        if record.get("status") not in ("due", "delivered") or not _d(record.get("guise")) or record.get("blamed") is True:
            raise FamilyRefused(f"no news of a guise {change.record_id}")
        landed = record.get("status") == "delivered"
        held["news"] = {**news, change.record_id: {**record, "blamed": True,
                                                   **({"named": change.day, "heard": False} if landed else {})}}
        grief = _d(_d(held.get("grief")).get(_s(record.get("to"))))
        if grief.get("at") and grief.get("for") == record.get("about"):
            held["grief"] = {**_d(held.get("grief")), _s(record.get("to")): {
                key: value for key, value in grief.items() if key != "at"}}
    elif isinstance(change, NewsHeard):
        news = _d(held.get("news"))
        if not all(_d(news.get(record)).get("status") == "delivered" for record in change.record_ids):
            raise FamilyRefused("only landed news is heard")
        held["news"] = {**news, **{record: {**_d(news[record]), "heard": True} for record in change.record_ids}}
    elif isinstance(change, FeudSworn):
        feuds, feud_id = _d(held.get("feuds")), _s(change.feud.get("id"))
        if not feud_id or feud_id in feuds:
            raise FamilyRefused(f"feud {feud_id or '?'} is sworn already")
        held["feuds"] = {**feuds, feud_id: {**dict(change.feud), "status": "open"}}
    elif isinstance(change, FeudMet):
        feuds = _d(held.get("feuds"))
        row = _d(feuds.get(change.feud_id))
        if row.get("status") != "open" or row.get("met") is not None:
            raise FamilyRefused(f"no open feud {change.feud_id} still to meet")
        held["feuds"] = {**feuds, change.feud_id: {**row, "met": change.day}}
    elif isinstance(change, FeudEnded):
        feuds = _d(held.get("feuds"))
        if _d(feuds.get(change.feud_id)).get("status") != "open":
            raise FamilyRefused(f"no open feud {change.feud_id}")
        held["feuds"] = {**feuds, change.feud_id: {**_d(feuds[change.feud_id]), "status": "ended", "why": change.why,
                                                   "ended": change.day}}
    elif isinstance(change, MatchMade):
        if _s(change.tie.get("kind")) != "partner" or _s(change.tie.get("state")) != "wed":
            raise FamilyRefused("a match makes a wed partner tie")
        tie = _tie_checked(simulation, {**dict(change.tie), "wed": change.day, "match": change.polity_id})
        held["ties"] = {**_d(held.get("ties")), tie["id"]: tie}
    elif isinstance(change, MatchDeclined):
        held["matches_declined"] = dict(sorted({**_d(held.get("matches_declined")),
                                                change.polity_id: change.day}.items()))
    elif isinstance(change, Wed):
        tie = kinship.ties(simulation).get(change.tie_id) or {}
        if tie.get("kind") != "partner" or tie.get("state") != "couple":
            raise FamilyRefused(f"{change.tie_id} is no couple to wed")
        a, b = _s(tie.get("a")), _s(tie.get("b"))
        for person, other in ((a, b), (b, a)):
            why = kinship.partner_free(simulation, person, "wed", other=other)
            if why:
                raise FamilyRefused(why)
        _tie_moved(held, simulation, change.tie_id, {"state": "wed", "wed": change.day})
    elif isinstance(change, MarriageEnded):
        tie = kinship.ties(simulation).get(change.tie_id) or {}
        if tie.get("kind") != "partner" or tie.get("state") != "wed":
            raise FamilyRefused(f"{change.tie_id} is no standing marriage")
        _tie_moved(held, simulation, change.tie_id, {"state": "separated", "separated": change.day}
                   if change.separated else {"ended": change.day, "why": "parted", "ended_by": change.by})
        _partner_gone(held, tie)
    elif isinstance(change, MarriageAsked):
        requests = _d(held.get("requests"))
        if change.withdrawn and change.npc_id in requests:  # talked round: remembered, so a war's isn't asked again
            why = _s(_d(requests[change.npc_id]).get("why"))
            held["talked_round"] = {**_d(held.get("talked_round")), change.npc_id: {"day": change.day, "why": why}}
        held["requests"] = ({npc: row for npc, row in requests.items() if npc != change.npc_id} if change.withdrawn
                            else {**requests, change.npc_id: {"day": change.day, "why": change.why}})
    elif isinstance(change, HomeSet):
        held["home"] = dict(change.home)
    elif isinstance(change, HelpGiven):
        helped = _d(held.get("helped"))
        held["helped"] = {**helped, change.npc_id: {**_d(helped.get(change.npc_id)), change.what: change.day}}
    elif isinstance(change, HomeLost):
        if not _d(held.get("home")):
            raise FamilyRefused("there is no home to lose")
        held["home"] = {}
        held["home_lost"] = {"day": change.day, "why": change.why}
    elif isinstance(change, HouseholdOwed):
        held["household"] = {"last_day": change.day, "arrears": 0 if change.paid
                             else int(_d(held.get("household")).get("arrears") or 0) + change.days}
    elif isinstance(change, ChildExpected):
        expecting, expecting_id = _d(held.get("expecting")), _s(change.expecting.get("id"))
        if not expecting_id or expecting_id in expecting:
            raise FamilyRefused(f"expecting {expecting_id or '?'} is recorded already")
        held["expecting"] = {**expecting, expecting_id: dict(change.expecting)}
    elif isinstance(change, ChildBorn):
        expecting = _d(held.get("expecting"))
        if change.expecting_id not in expecting:
            raise FamilyRefused(f"no one expecting {change.expecting_id}")
        child = _s(change.person.get("id"))
        held["expecting"] = {key: row for key, row in expecting.items() if key != change.expecting_id}
        held["born"] = {**_d(held.get("born")), child: {**_d(change.person.get("born")), "in_play": True}}
        for tie in change.ties:
            checked = dict(tie)
            if checked.get("kind") != "parent" or _s(checked.get("b")) != child or not _s(checked.get("a")):
                raise FamilyRefused(f"a birth's tie is a parent's to {child}")  # never a way to write a partner
            if _s(checked.get("id")) in kinship.ties(simulation, include_ended=True) or _s(
                    checked.get("id")) in _d(held.get("ties")):
                raise FamilyRefused(f"{checked.get('id')} is a tie already")
            held["ties"] = {**_d(held.get("ties")), _s(checked.get("id")): {**checked, "source": "made"}}
        if change.care:
            held["care"] = {**_d(held.get("care")), child: dict(change.care)}
    elif isinstance(change, HeroKinMade):
        if _d(held.get("hero")).get("kin_made"):
            raise FamilyRefused("the hero's kin are made once, at launch")
        for tie in change.ties:  # in order: each checked against the graph with the ones before it
            checked = _tie_checked({**simulation, "family": held}, tie)
            held["ties"] = {**_d(held.get("ties")), checked["id"]: checked}
        held["hero"] = {**_d(held.get("hero")), **dict(change.hero), "kin_made": True}
        if change.care:
            held["care"] = {**_d(held.get("care")), **{key: dict(_d(row)) for key, row in change.care.items()}}
    elif isinstance(change, FamilyScene):
        held["scene"] = dict(change.scene)
        if change.scene:
            held["last_scene"] = {"day": change.scene.get("day"), "kind": change.scene.get("kind"),
                                  "children": list(change.scene.get("children") or ())}
            told = {(_s(_d(row).get("child")), _s(_d(row).get("kind"))) for row in change.scene.get("milestones") or ()}
            milestones = _d(held.get("milestones"))
            held["milestones"] = {child: [{**_d(row), "told": True} if (child, _s(_d(row).get("kind"))) in told
                                          else row for row in rows] for child, rows in milestones.items()} \
                if told else milestones
    elif isinstance(change, CarerSet):
        held["carers"] = {**_d(held.get("carers")), change.carer_id: {**dict(change.carer), "arrears": 0}}
    elif isinstance(change, CarerRemoved):
        carers = _d(held.get("carers"))
        if change.carer_id not in carers:
            raise FamilyRefused(f"{change.carer_id} is no carer of the home")
        held["carers"] = {key: row for key, row in carers.items() if key != change.carer_id}
    elif isinstance(change, CarerPaid):
        carers = _d(held.get("carers"))
        if change.carer_id not in carers:
            raise FamilyRefused(f"{change.carer_id} is no carer of the home")
        row = _d(carers[change.carer_id])
        held["carers"] = {**carers, change.carer_id: {**row, "arrears": 0 if change.paid
                                                      else int(row.get("arrears") or 0) + change.days}}
    elif isinstance(change, StallKept):
        held["stalls"] = {**_d(held.get("stalls")), change.provider_id: {"for": change.heir, "runner": change.runner,
                                                                          "since": change.day}}
    elif isinstance(change, Apprenticed):
        held["apprenticed"] = {**_d(held.get("apprenticed")), change.npc_id: {"master": change.master,
                                                                               "since": change.day}}
    elif isinstance(change, ExpectingHomeChosen):
        expecting = _d(held.get("expecting"))
        if change.expecting_id not in expecting:
            raise FamilyRefused(f"no one expecting {change.expecting_id}")
        held["expecting"] = {**expecting, change.expecting_id: {**_d(expecting[change.expecting_id]),
                                                                "home_with": change.home_with}}
    elif isinstance(change, StrainCounted):
        strain = _d(held.get("strain"))
        held["strain"] = ({key: days for key, days in strain.items() if key != change.npc_id} if not change.days
                          else {**strain, change.npc_id: change.days})
    elif isinstance(change, CareChanged):
        held["care"] = {**_d(held.get("care")), change.npc_id: dict(change.care)}
        if change.born:
            if kinship.born_of(simulation, change.npc_id):
                raise FamilyRefused(f"{change.npc_id} has a birth date already")
            held["born"] = {**_d(held.get("born")), change.npc_id: {**dict(change.born), "exact": False}}
    elif isinstance(change, ClosenessChanged):
        closeness = _d(held.get("closeness"))
        row = _d(_d(closeness.get(change.npc_id)).get(change.with_id))
        today = _d(row.get("today")) if _d(row.get("today")).get("day") == change.day else {"day": change.day,
                                                                                             "counted": []}
        if change.reason in today.get("counted", ()):
            raise FamilyRefused(f"{change.reason} counted with {change.npc_id} today")
        value = max(0, min(100, int(row.get("value", 0)) + change.delta))
        today = {"day": change.day, "counted": [*today.get("counted", ()), change.reason]}
        closeness = {**closeness, change.npc_id: {**_d(closeness.get(change.npc_id)),
                                                   change.with_id: {**row, "value": value, "today": today,
                                                                    **({"home_day": change.day} if change.reason
                                                                       == "home_rest" else {})}}}
        held["closeness"] = closeness
    elif isinstance(change, MilestoneReached):
        milestones = _d(held.get("milestones"))
        had = [dict(row) for row in milestones.get(change.npc_id) or () if isinstance(row, Mapping)]
        if any(row.get("kind") == change.kind for row in had):
            raise FamilyRefused(f"{change.npc_id} has reached {change.kind} already")
        held["milestones"] = {**milestones, change.npc_id: [*had, {"kind": change.kind, "day": change.day,
                                                                   "told": False}]}
    elif isinstance(change, EstateSettled):
        estates = _d(held.get("estates"))
        if change.npc_id in estates:
            raise FamilyRefused(f"{change.npc_id}'s estate is settled already")
        held["estates"] = {**estates, change.npc_id: {"heir": change.heir, "treasury": change.treasury,
                                                      "amount": change.amount, "day": change.day, "held": change.held}}
    elif isinstance(change, LivesSeason):  # the world's people's lives (living-world.md, section 4)
        lives = _d(held.get("lives"))
        season = {**_d(lives.get("season")), **dict(change.settlements)}
        held["lives"] = {**lives, "season": dict(sorted(season.items()))}
    elif isinstance(change, LivesExpected):
        lives = _d(held.get("lives"))
        expecting, term_id = _d(lives.get("expecting")), _s(change.expecting.get("id"))
        if not term_id or term_id in expecting:
            raise FamilyRefused(f"the term {term_id or '?'} is recorded already")
        held["lives"] = {**lives, "expecting": dict(sorted({**expecting, term_id: dict(change.expecting)}.items()))}
    elif isinstance(change, PersonBorn):
        lives = _d(held.get("lives"))
        expecting = _d(lives.get("expecting"))
        if change.expecting_id not in expecting:
            raise FamilyRefused(f"no world term {change.expecting_id}")
        child = _s(change.person.get("id"))
        held["lives"] = {**lives, "expecting": {key: row for key, row in expecting.items() if key != change.expecting_id}}
        for tie in change.ties:
            checked = dict(tie)
            if checked.get("kind") != "parent" or _s(checked.get("b")) != child or not _s(checked.get("a")):
                raise FamilyRefused(f"a birth's tie is a parent's to {child}")
            if _s(checked.get("id")) in kinship.ties(simulation, include_ended=True) or _s(
                    checked.get("id")) in _d(held.get("ties")):
                raise FamilyRefused(f"{checked.get('id')} is a tie already")
            held["ties"] = {**_d(held.get("ties")), _s(checked.get("id")): {**checked, "source": "made"}}
    elif isinstance(change, FuneralAttended):  # belief-and-culture.md, section 11 (Q-524, Q-549)
        today = _d(held.get("funerals_today"))
        deaths = [_s(item) for item in today.get("deaths") or ()] if today.get("day") == change.day else []
        funerals = _d(held.get("funerals"))
        if change.death in deaths or change.death in funerals:
            raise FamilyRefused(f"the funeral of {change.death} was attended already")
        held["funerals_today"] = {"day": change.day, "deaths": [*deaths, change.death]}
        if change.recipients:
            held["funerals"] = {**funerals, change.death: {"day": change.day, "place": change.place,
                                                           "waiting": sorted(set(change.recipients))}}
    elif isinstance(change, FuneralRemembered):
        funerals = _d(held.get("funerals"))
        row = _d(funerals.get(change.death))
        waiting = [_s(item) for item in row.get("waiting") or ()]
        if change.npc_id not in waiting:
            raise FamilyRefused(f"{change.npc_id} has no funeral of {change.death} to remember")
        left = [item for item in waiting if item != change.npc_id]
        held["funerals"] = ({**funerals, change.death: {**row, "waiting": left}} if left
                            else {key: value for key, value in funerals.items() if key != change.death})
    else:  # pragma: no cover - the reducer routes only family changes here
        raise FamilyRefused(f"{change.type} is not a family change")
    return held


FAMILY_CHANGES = (KinTied, KinUntied, ConflictTold, ConflictResolved, RebandedTold, WordPassed, KinNewsSent, KinLearned,
                  KinNewsNamed,
                  NewsHeard, FeudSworn, FeudMet, FeudEnded, Wed, MarriageEnded, MarriageAsked, HomeSet, HomeLost,
                  HelpGiven, HouseholdOwed, ChildExpected, FamilyScene, CarerSet, CarerRemoved, CarerPaid, Apprenticed,
                  ExpectingHomeChosen, StrainCounted, StallKept, MatchMade, MatchDeclined, CareChanged, ClosenessChanged, MilestoneReached,
                  LivesSeason, LivesExpected, FuneralAttended, FuneralRemembered)

__all__ = ["DEATH_CHANGES", "FAMILY_CHANGES", "FamilyRefused", "PARTNER_MAKERS", "PARTNER_WRITES", "apply"]

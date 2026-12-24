"""Reductions of the world's politics (docs/rpg/design/politics.md)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state
from .changes import (
    AnathemaDeclared, AnathemaLifted, CreedFounded, SchismRecorded, PolityFounded, PolityDissolved, LegitimacyMoved,
    SittingAnnounced, PolicyDecided, PolicyVetoed, OfficeFilled, RelationCaused, AllegianceMoved, AuthorityChanged,
    ChallengeResolved, PoliticalActDone, OthersPetitioned, DiplomacyMoved, BoardMoved, WarMoved, HeroPoliticsMoved,
    RUNTIME_POLITIES_MOST, RUNTIME_CREEDS_MOST, StateChange,
)

from .reduce_writer import _Writer, ChangeRejected

_POLITICS = ("simulation_state", "politics")


def _polity(writer: _Writer, change: PolityFounded | PolityDissolved) -> None:
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    if isinstance(change, PolityFounded):
        if change.polity_id in polities:
            raise ChangeRejected(f"{change.polity_id} is already a polity")
        runtime = [row for row in polities.values()
                   if isinstance(row, dict) and (row.get("origin") or {}).get("kind") == "runtime"]
        if (change.polity.get("origin") or {}).get("kind") == "runtime" and len(runtime) >= RUNTIME_POLITIES_MOST:
            raise ChangeRejected("the campaign keeps as many runtime polities as it may")
        polities[change.polity_id] = copy_state(change.polity)
    else:
        row = polities.get(change.polity_id)
        if not isinstance(row, dict) or (row.get("origin") or {}).get("kind") != "runtime":
            raise ChangeRejected(f"{change.polity_id} is no runtime polity")
        polities.pop(change.polity_id)
    writer.set(_POLITICS, {**held, "polities": dict(sorted(polities.items()))})


DECISIONS_KEPT_DAYS = 60


def _political_day(writer: _Writer, change: LegitimacyMoved | SittingAnnounced | PolicyDecided | PolicyVetoed) -> None:
    """A polity's day (politics.md, sections 9 and 11): its legitimacy, its announced matter, a decision (its
    policies, obligations and record) or a veto. Refused for a polity the campaign doesn't keep."""
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    row = polities.get(change.polity_id)
    if not isinstance(row, dict):
        raise ChangeRejected(f"{change.polity_id} is no polity")
    row = copy_state(row)
    if isinstance(change, LegitimacyMoved):
        row.update(legitimacy=change.legitimacy, causes=copy_state(change.causes))
    elif isinstance(change, SittingAnnounced):
        row["matter"] = copy_state(change.matter)
        row.pop("petition", None)  # read into the matter; one made after it waits for the next announcement
        row.pop("people_petition", None)
    else:
        decisions = {key: value for key, value in dict(held.get("decisions") or {}).items()
                     if isinstance(value, dict) and change.day - int(value.get("day") or 0) < DECISIONS_KEPT_DAYS}
        record = ({**copy_state(change.decision), "day": change.day, "polity": change.polity_id}
                  if isinstance(change, PolicyDecided) else
                  {"day": change.day, "polity": change.polity_id, "vetoed": change.proposal, "votes": dict(change.votes)})
        held["decisions"] = dict(sorted({**decisions, f"{change.day}:{change.polity_id}": record}.items()))
        row["next_sitting"] = change.next_sitting
        if "matter" not in row:  # nothing announced: the sitting found its own matter, a petition's pressure in it
            row.pop("petition", None)
            row.pop("people_petition", None)
        row.pop("swayed", None)  # the hero's swayed votes and court decision last one sitting
        row.pop("court", None)
        if isinstance(change, PolicyVetoed):
            row["vetoed"] = change.proposal
        else:
            row.pop("matter", None)
            row.pop("vetoed", None)
            if change.decision.get("issue") == "works" and change.decision.get("outcome") in ("passed", "rejected"):
                row["works_asked"] = change.day  # a public work is asked for once a season (building-and-places.md, 10.2)
            row["legitimacy"] = change.legitimacy
            policies = {scope: dict(value) for scope, value in dict(held.get("policies") or {}).items()
                        if isinstance(value, dict)}
            for scope, values in sorted(change.policies.items()):
                here = policies.get(scope, {})
                for policy, value in sorted(values.items()):
                    if value is None:
                        here.pop(policy, None)
                    else:
                        here[policy] = copy_state(value)
                if here:
                    policies[scope] = dict(sorted(here.items()))
                else:
                    policies.pop(scope, None)
            held["policies"] = dict(sorted(policies.items()))
            if change.obligations:
                obligations = dict(held.get("obligations") or {})
                if set(obligations) & set(change.obligations):
                    raise ChangeRejected("an obligation is requested once")
                held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    polities[change.polity_id] = row
    writer.set(_POLITICS, {**held, "polities": polities})


def _office_filled(row: dict[str, Any], change: OfficeFilled) -> None:
    offices = dict(row.get("offices") or {})
    office = offices.get(change.office_id)
    if not isinstance(office, dict):
        raise ChangeRejected(f"{change.polity_id} has no office {change.office_id}")
    office = copy_state(office)
    if office.get("holder") and office.get("holder") != change.holder and change.how != "heir_waits":
        office["last_holder"] = office["holder"]  # a child waiting for a regent keeps the line's predecessor
    if change.regent:
        if not change.holder or change.regent == change.holder:
            raise ChangeRejected(f"{change.office_id}'s regent must act for another holder")
        office["regent"] = change.regent
    else:
        office.pop("regent", None)
    if change.how in ("came_of_age", "regent") and office.get("holder") == change.holder:
        offices[change.office_id] = dict(sorted(office.items()))  # the regent's term alone: the holder keeps it
        row["offices"] = offices
        return
    office.update(holder=change.holder, how=change.how, since=change.day)
    office.pop("vacant", None)
    if change.holder:
        office.pop("regency", None)
    else:
        office["regency"] = True
    offices[change.office_id] = dict(sorted(office.items()))
    row["offices"] = offices
    backed = dict(row.get("backed") or {})
    if backed.pop(change.office_id, None) is not None:
        if backed:
            row["backed"] = backed
        else:
            row.pop("backed", None)


def _challenge_resolved(held: dict[str, Any], row: dict[str, Any], change: ChallengeResolved) -> None:
    offices = dict(row.get("offices") or {})
    for office_id in [*change.vacated, *change.installed]:
        if not isinstance(offices.get(office_id), dict):
            raise ChangeRejected(f"{change.polity_id} has no office {office_id}")
    for office_id in change.vacated:
        office = copy_state(offices[office_id])
        office.update(last_holder=office.get("holder") or office.get("last_holder") or "", holder="", vacant=True)
        offices[office_id] = dict(sorted(office.items()))
    for office_id, holder in sorted(change.installed.items()):
        office = copy_state(offices[office_id])
        office.update(last_holder=office.get("holder") or "", holder=holder, how=change.challenge, since=change.day)
        office.pop("vacant", None)
        office.pop("regency", None)
        offices[office_id] = dict(sorted(office.items()))
    blocs = dict(row.get("blocs") or {})
    for bloc_id, influence in sorted(change.blocs.items()):
        if isinstance(blocs.get(bloc_id), dict):
            blocs[bloc_id] = {**blocs[bloc_id], "influence": max(0, min(100, influence))}
    row.update(offices=offices, blocs=blocs, legitimacy=change.legitimacy)
    decisions = {key: value for key, value in dict(held.get("decisions") or {}).items()
                 if isinstance(value, dict) and change.day - int(value.get("day") or 0) < DECISIONS_KEPT_DAYS}
    decisions[f"{change.day}:{change.polity_id}:{change.challenge}"] = {
        "day": change.day, "polity": change.polity_id, "challenge": change.challenge, "success": change.success,
        "by": change.by}
    held["decisions"] = dict(sorted(decisions.items()))


def _political_act(row: dict[str, Any], change: PoliticalActDone | OthersPetitioned) -> None:
    if isinstance(change, OthersPetitioned):  # people's own petition (lives-that-change.md, section 4)
        row["people_petition"] = {"issue": change.issue, "who": sorted(set(change.who)), "day": change.day}
    elif change.act == "petition":
        row["petition"] = {"issue": change.subject, "proposal": change.value, "day": change.day}
    elif change.act == "decide":  # the court's decision, for the next sitting
        row["court"] = {"issue": change.subject, "proposal": change.value, "day": change.day}
    elif change.act == "order":
        row["orders"] = dict(sorted({**dict(row.get("orders") or {}), change.subject: change.value}.items()))
    elif change.act == "back":
        row["backed"] = dict(sorted({**dict(row.get("backed") or {}),
                                     change.subject: {"candidate": change.value, "day": change.day}}.items()))
    else:
        swayed = {key: value for key, value in dict(row.get("swayed") or {}).items()
                  if isinstance(value, dict) and int(value.get("until") or 0) >= change.day}
        swayed[change.subject] = {"by": change.act, "toward": change.value, "amount": change.amount,
                                  "until": change.until}
        row["swayed"] = dict(sorted(swayed.items()))


def _politics_moved(writer: _Writer,
                    change: OfficeFilled | AllegianceMoved | AuthorityChanged | ChallengeResolved | PoliticalActDone
                    | OthersPetitioned) -> None:
    """Offices, allegiance, authority, challenges and the hero's acts (politics.md, sections 4, 12 and 18). A change
    naming a polity the campaign doesn't keep is refused."""
    held = dict(writer.get(_POLITICS) or {})
    if isinstance(change, AllegianceMoved):
        table = dict(held.get("allegiance") or {})
        table[change.settlement_id] = {"value": change.value, "low_since": change.low_since}
        held["allegiance"] = dict(sorted(table.items()))
    elif isinstance(change, AuthorityChanged):
        table = dict(held.get("authority") or {})
        here = {**dict(table.get(change.scope) or {}), **change.authority}
        here = {kind: value for kind, value in sorted(here.items()) if value is not None}
        if here:
            table[change.scope] = here
        else:
            table.pop(change.scope, None)
        held["authority"] = dict(sorted(table.items()))
    else:
        polities = dict(held.get("polities") or {})
        row = polities.get(change.polity_id)
        if not isinstance(row, dict):
            raise ChangeRejected(f"{change.polity_id} is no polity")
        row = copy_state(row)
        if isinstance(change, OfficeFilled):
            _office_filled(row, change)
        elif isinstance(change, ChallengeResolved):
            _challenge_resolved(held, row, change)
        else:
            _political_act(row, change)
        polities[change.polity_id] = dict(sorted(row.items()))
        held["polities"] = polities
    writer.set(_POLITICS, held)


_RELATION_RANK = {"peace": 0, "embargo": 1, "rival": 2, "ally": 3, "war": 4}


def _relation_read(standing: dict[str, Any] | None, causes: dict[str, Any]) -> dict[str, Any] | None:
    """A relation row from politics' own standing and its other causes (family.md, section 6, Q-431): the state the
    strongest of them, ``war`` over ``ally`` over ``rival`` over ``embargo`` over ``peace``; None for no relation."""
    if not causes:
        return dict(standing) if standing else None
    base = dict(standing or {"state": "peace"})
    states = [str(base.get("state") or "peace"), *(str(dict(cause).get("state") or "peace") for cause in causes.values())]
    best = max(states, key=lambda state: _RELATION_RANK.get(state, 0))
    return dict(sorted({**base, "state": best, "standing": base, "causes": dict(sorted(causes.items()))}.items()))


def _relations_patched(held: dict[str, Any], patch: dict[str, Any]) -> None:
    """Politics' own relation rows set, a None removing its standing; a row's other causes are kept (Q-431)."""
    if not patch:
        return
    table = dict(held.get("relations") or {})
    for key, row in sorted(patch.items()):
        current = dict(table.get(key) or {})
        causes = dict(current.get("causes") or {})
        standing = None
        if row is not None:
            standing = {name: value for name, value in copy_state(row).items() if name not in ("standing", "causes")}
            if "standing" in row and row.get("state") == current.get("state"):  # a read row written back
                standing["state"] = dict(row.get("standing") or {}).get("state") or standing.get("state")
        out = _relation_read(standing, causes)
        if out is None:
            table.pop(key, None)
        else:
            table[key] = out
    held["relations"] = dict(sorted(table.items()))


def _relation_caused(writer: _Writer, change: RelationCaused) -> None:
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    ends = change.key.split("|")
    if len(ends) != 2 or ends != sorted(ends) or not all(end in polities for end in ends):
        raise ChangeRejected(f"{change.key} is no pair of polities")
    if change.cause is not None and change.cause.get("state") not in _RELATION_RANK:
        raise ChangeRejected(f"{change.cause.get('state')} is no relation")
    table = dict(held.get("relations") or {})
    current = dict(table.get(change.key) or {})
    causes = dict(current.get("causes") or {})
    standing = dict(current.get("standing") or {}) if causes else (current or None)
    if change.cause is None:
        causes.pop(change.cause_id, None)
    else:
        causes[change.cause_id] = copy_state(change.cause)
    if standing == {"state": "peace"}:
        standing = None
    out = _relation_read(standing, causes)
    if out is None:
        table.pop(change.key, None)
    else:
        table[change.key] = out
    held["relations"] = dict(sorted(table.items()))
    writer.set(_POLITICS, held)


def _diplomacy_moved(writer: _Writer, change: DiplomacyMoved) -> None:
    """Relations, vassalages and offers patched, a None removing a row, and the obligations requested (section 15).
    A polity the campaign doesn't keep, or an obligation already requested, is refused."""
    held = dict(writer.get(_POLITICS) or {})
    if not isinstance(dict(held.get("polities") or {}).get(change.polity_id), dict):
        raise ChangeRejected(f"{change.polity_id} is no polity")
    _relations_patched(held, change.relations)
    for part, patch in (("vassalages", change.vassalages), ("offers", change.offers)):
        if not patch:
            continue
        table = dict(held.get(part) or {})
        for key, row in sorted(patch.items()):
            if row is None:
                table.pop(key, None)
            else:
                table[key] = copy_state(row)
        held[part] = dict(sorted(table.items()))
    if change.obligations:
        obligations = dict(held.get("obligations") or {})
        if set(obligations) & set(change.obligations):
            raise ChangeRejected("an obligation is requested once")
        held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    writer.set(_POLITICS, held)


def _patched(held: dict[str, Any], part: str, patch: dict[str, Any]) -> None:
    if not patch:
        return
    table = dict(held.get(part) or {})
    for key, row in sorted(patch.items()):
        if row is None:
            table.pop(key, None)
        else:
            table[key] = copy_state(row)
    held[part] = dict(sorted(table.items()))


def _war_moved(writer: _Writer, change: WarMoved) -> None:
    """A day of war (sections 14 to 16): its parts patched, a None removing a row, and its obligations requested.
    A force of a polity the campaign doesn't keep, or an obligation already requested, is refused."""
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    if change.polity_id not in polities:
        raise ChangeRejected(f"{change.polity_id} is no polity")
    for row in change.forces.values():
        if row is not None and row.get("polity") not in polities:
            raise ChangeRejected(f"{row.get('polity')} is no polity to raise a force")
    for part, patch in (("wars", change.wars), ("forces", change.forces), ("sieges", change.sieges),
                        ("captives", change.captives), ("watch_overlay", change.watch_overlay)):
        _patched(held, part, patch)
    _relations_patched(held, change.relations)
    if change.obligations:
        obligations = dict(held.get("obligations") or {})
        if set(obligations) & set(change.obligations):
            raise ChangeRejected("an obligation is requested once")
        held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    if change.obligations_ended:
        held["obligations"] = {key: row for key, row in dict(held.get("obligations") or {}).items()
                               if key not in set(change.obligations_ended)}
    writer.set(_POLITICS, held)


def _board_moved(writer: _Writer, change: BoardMoved) -> None:
    held = dict(writer.get(_POLITICS) or {})
    polities = dict(held.get("polities") or {})
    row = polities.get(change.polity_id)
    if not isinstance(row, dict) or not isinstance(row.get("shares"), dict):
        raise ChangeRejected(f"{change.polity_id} keeps no shares")
    if change.shares is not None:
        if any(value < 0 for value in change.shares.values()) or sum(change.shares.values()) != sum(
                int(value) for value in row["shares"].values()):
            raise ChangeRejected("a corporation's shares are moved, never made")
        row = {**copy_state(row), "shares": {key: value for key, value in sorted(change.shares.items()) if value}}
        if change.controller:
            row["controller"] = change.controller
        else:
            row.pop("controller", None)
        polities[change.polity_id] = dict(sorted(row.items()))
        held["polities"] = polities
    if change.obligations:
        obligations = dict(held.get("obligations") or {})
        if set(obligations) & set(change.obligations):
            raise ChangeRejected("an obligation is requested once")
        held["obligations"] = dict(sorted({**obligations, **copy_state(change.obligations)}.items()))
    writer.set(_POLITICS, held)


def _belief_politics(writer: _Writer, change: StateChange) -> None:
    """Politics' state for belief (belief-and-culture.md, sections 10.2 and 10.3): ``anathemas`` in force, one a
    (polity, subject); ``runtime_creeds`` and ``schisms``, a schism's creed and record."""
    held = dict(writer.get(_POLITICS) or {})
    if isinstance(change, AnathemaDeclared):
        rows = dict(held.get("anathemas") or {})
        key = f"{change.polity_id}|{change.subject}"
        if key in rows:
            raise ChangeRejected(f"{change.subject} is anathema to {change.polity_id} already")
        if not isinstance(dict(held.get("polities") or {}).get(change.polity_id), dict):
            raise ChangeRejected(f"no polity {change.polity_id}")
        rows[key] = {"polity": change.polity_id, "subject": change.subject, "creed": change.creed, "since": change.day,
                     "word": change.word_id}
        held["anathemas"] = dict(sorted(rows.items()))
    elif isinstance(change, AnathemaLifted):
        rows = dict(held.get("anathemas") or {})
        if rows.pop(f"{change.polity_id}|{change.subject}", None) is None:
            raise ChangeRejected(f"{change.subject} is not anathema to {change.polity_id}")
        held["anathemas"] = rows
    elif isinstance(change, CreedFounded):
        creed_id = str(change.creed.get("id") or "")
        founded = dict(held.get("runtime_creeds") or {})
        if not creed_id or creed_id in founded:
            raise ChangeRejected(f"{creed_id or '?'} is no new creed")
        if len(founded) >= RUNTIME_CREEDS_MOST:
            raise ChangeRejected(f"a campaign founds {RUNTIME_CREEDS_MOST} creeds at most")
        founded[creed_id] = copy_state(dict(change.creed))
        held["runtime_creeds"] = founded
    else:
        records = dict(held.get("schisms") or {})
        record_id = str(change.record.get("id") or "")
        if not record_id or record_id in records:
            raise ChangeRejected(f"{record_id or '?'} is no new schism")
        records[record_id] = copy_state(dict(change.record))
        held["schisms"] = records
    writer.set(_POLITICS, held)


def apply_politics(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """The world's politics (docs/rpg/design/politics.md). ``False`` for a change that is not of these."""
    if isinstance(change, (LegitimacyMoved, SittingAnnounced, PolicyDecided, PolicyVetoed)):
        _political_day(writer, change)
    elif isinstance(change, (PolityFounded, PolityDissolved)):
        _polity(writer, change)
    elif isinstance(change, (OfficeFilled, AllegianceMoved, AuthorityChanged, ChallengeResolved, PoliticalActDone,
                             OthersPetitioned)):
        _politics_moved(writer, change)
    elif isinstance(change, DiplomacyMoved):
        _diplomacy_moved(writer, change)
    elif isinstance(change, RelationCaused):
        _relation_caused(writer, change)
    elif isinstance(change, BoardMoved):
        _board_moved(writer, change)
    elif isinstance(change, WarMoved):
        _war_moved(writer, change)
    elif isinstance(change, HeroPoliticsMoved):
        held = dict(writer.get(_POLITICS) or {})
        writer.set(_POLITICS, {**held, "hero": copy_state(change.hero)})
    elif isinstance(change, (AnathemaDeclared, AnathemaLifted, CreedFounded, SchismRecorded)):
        _belief_politics(writer, change)
    else:
        return False
    return True

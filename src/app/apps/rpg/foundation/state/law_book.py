"""The ``law`` section as the reducer keeps it (docs/rpg/design/crime-and-law.md, sections 4, 8 and 16).

Pure helpers: each takes the section and a change and returns the new section, sharing what it did not touch. The
section's parts are named once, here. What the hero did (``acts``) is kept apart from what the law knows
(``cases``): an act is stored with each noticer's decision, made once; a case is the law's, anonymous until it is
identified, and only an identified case carries a fine, standing, a bounty or a warrant.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from app.apps.rpg.foundation.safe_values import mapping_copy as _d
from app.apps.rpg.foundation.safe_values import whole as _int

ACTS = "acts"
CASES = "cases"
HISTORY = "history"
STANDING_LOST = "standing_lost"
POCKETS = "pockets"
HUSHED = "hushed"
ALERTS = "alerts"
PENDING = "pending_arrests"
STOPS = "stops"
HELD = "held"
HELD_BY = "held_by"  # on a stack in the evidence chest: the law that holds it
JAIL = "jail"
VISIT = "visit"
WARNED = "warned"
LOCKS = "locks"
HAULS = "strongbox_hauls"
BOUNTIES = "bounties"
HUNTERS_OFF = "hunters_off"
ESCORT = "escort"
DELIVERED = "delivered"
SEQ = "seq"  # postings counted per law and day, for bounty ids

# The parts each phase's upgrade adds (section 16).
PHASE_PARTS = {
    1: (ACTS, CASES, HISTORY, STANDING_LOST, POCKETS, HUSHED),
    2: (ALERTS, PENDING, STOPS, HELD),
    3: (WARNED, LOCKS, HAULS),
    4: (BOUNTIES, HUNTERS_OFF, DELIVERED),
}
SUMMARIES_KEPT = 50  # per law; older summaries fold into counts (section 8)
OPEN = "open"


class LawRefused(ValueError):
    """A change the law section cannot take: an act or case it already has, or one it does not."""


def fine_outstanding(case: Mapping[str, Any]) -> int:
    """What is still owed on a case: assessed, less what was remitted and paid; never stored (section 8)."""
    fine = _d(case.get("fine"))  # ``warned``: let off by a warning before the case had a name (Q-902's guises)
    return max(0, _int(fine.get("assessed")) - _int(fine.get("remitted")) - _int(fine.get("paid"))
               - _int(case.get("warned")))


def act(section: Mapping[str, Any], act_id: str) -> dict[str, Any]:
    return _d(_d(section.get(ACTS)).get(act_id))


def case(section: Mapping[str, Any], law_id: str, incident_id: str) -> dict[str, Any]:
    return _d(_d(_d(section.get(CASES)).get(law_id)).get(incident_id))


def _with(section: Mapping[str, Any], part: str, key: str, row: Any) -> dict[str, Any]:
    out = dict(section)
    rows = _d(section.get(part))
    if row is None:
        rows.pop(key, None)
    else:
        rows[key] = row
    out[part] = dict(sorted(rows.items()))
    return out


def _with_case(section: Mapping[str, Any], law_id: str, incident_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    cases = _d(section.get(CASES))
    cases[law_id] = dict(sorted({**_d(cases.get(law_id)), incident_id: dict(row)}.items()))
    return {**section, CASES: dict(sorted(cases.items()))}


def _existing_case(section: Mapping[str, Any], law_id: str, incident_id: str) -> dict[str, Any]:
    row = case(section, law_id, incident_id)
    if not row:
        raise LawRefused(f"no case {incident_id} under {law_id}")
    return row


def act_committed(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    if act(section, change.act_id):
        raise LawRefused(f"act {change.act_id} is already recorded")
    row = change.model_dump(exclude={"type", *(name for name in ("doer", "guise") if not getattr(change, name))})
    row["decisions"] = [{**_d(item), "done": ""} for item in change.decisions]
    return _with(section, ACTS, change.act_id, row)


def act_noticed(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    row = act(section, change.act_id)
    if not row:
        raise LawRefused(f"no act {change.act_id}")
    decisions = [_d(item) for item in row.get("decisions") or ()]
    if any(item.get("npc_id") == change.npc_id for item in decisions):
        raise LawRefused(f"{change.npc_id} has already decided about {change.act_id}")
    decisions.append({"npc_id": change.npc_id, "decision": change.decision, "due": change.due, "done": "",
                      **({"saw": change.saw} if change.saw else {})})
    return _with(section, ACTS, change.act_id, {**row, "decisions": decisions})


def decision_done(section: Mapping[str, Any], act_id: str, npc_id: str, done: str) -> dict[str, Any]:
    row = act(section, act_id)
    if not row:
        raise LawRefused(f"no act {act_id}")
    decisions = [_d(item) for item in row.get("decisions") or ()]
    found = next((item for item in decisions if item.get("npc_id") == npc_id), None)
    if found is None:
        raise LawRefused(f"{npc_id} made no decision about {act_id}")
    if found.get("done"):
        raise LawRefused(f"{npc_id}'s decision about {act_id} is already {found['done']}")
    found["done"] = done
    return _with(section, ACTS, act_id, {**row, "decisions": decisions})


def decision_delayed(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """A report still to be made, put off: once only (``put_off``)."""
    row = act(section, change.act_id)
    decisions = [_d(item) for item in row.get("decisions") or ()]
    found = next((item for item in decisions if item.get("npc_id") == change.npc_id), None)
    if found is None or found.get("done") or found.get("put_off") or found.get("decision") != "report_later":
        raise LawRefused(f"{change.npc_id} has no report of {change.act_id} to put off")
    found.update(due=_int(found.get("due")) + change.minutes, put_off=True)
    return _with(section, ACTS, change.act_id, {**row, "decisions": decisions})


def incident_known(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    before = case(section, change.law_id, change.incident_id)
    if before and change.guise and not before.get("guise") and not before.get("identified"):
        return _with_case(section, change.law_id, change.incident_id, {**before, "guise": dict(change.guise)})
    if before:
        raise LawRefused(f"case {change.incident_id} is already known")
    return _with_case(section, change.law_id, change.incident_id, {
        "incident_id": change.incident_id, "act_id": change.act_id, "kind": change.kind, "day": change.day,
        "place_id": change.place_id, "victim_id": change.victim_id, "value": change.value, "known_day": change.day,
        "how": change.how, "identified": False, "fine": {"assessed": 0, "base": 0, "remitted": 0, "paid": 0},
        "severity": 1, "bounty": "", "status": OPEN,
        # the law's notice, days relative to each reader's base (news-and-reputation.md, section 4)
        **({"notice": dict(change.notice)} if getattr(change, "notice", None) else {}),
        **({"guise": dict(change.guise)} if change.guise else {})})


def offence_identified(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    row = _existing_case(section, change.law_id, change.incident_id)
    if row.get("identified"):
        raise LawRefused(f"case {change.incident_id} is already identified")
    remitted = _int(_d(row.get("fine")).get("remitted"))
    fine = {"assessed": change.assessed, "base": change.base,
            "remitted": min(remitted, max(0, change.assessed - change.base)),
            "paid": min(change.paid, change.assessed)}
    row = {**row, "identified": {"day": change.day, "how": change.how}, "fine": fine, "severity": change.severity,
           **({"sacred": True} if getattr(change, "sacred", False) else {})}  # belief-and-culture.md, 9
    if row.get("status") == OPEN and change.assessed and not fine_outstanding(row) and change.severity < 5:
        row["status"] = "paid"
    return _with_case(section, change.law_id, change.incident_id, row)


def fine_paid(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    row = _existing_case(section, change.law_id, change.incident_id)
    if change.coins > fine_outstanding(row):
        raise LawRefused(f"{change.coins} is more than is owed on {change.incident_id}")
    fine = {**_d(row.get("fine")), "paid": _int(_d(row.get("fine")).get("paid")) + change.coins}
    row = {**row, "fine": fine}
    if not fine_outstanding(row) and row.get("status") == OPEN and _int(row.get("severity")) < 5:
        row["status"] = "paid"
    return _with_case(section, change.law_id, change.incident_id, row)


def fine_remitted(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    row = _existing_case(section, change.law_id, change.incident_id)
    fine = _d(row.get("fine"))
    if change.why == "warning" and not row.get("identified"):  # its own number: what is identified later keeps it
        return _with_case(section, change.law_id, change.incident_id, {
            **row, "warned": _int(row.get("warned")) + change.coins})
    room = max(0, _int(fine.get("assessed")) - _int(fine.get("base")) - _int(fine.get("remitted")))
    if not row.get("identified"):  # restitution before identification: what is assessed later starts remitted
        room = change.coins
    elif change.why in {"warning", "court"}:  # talked down, or a lesser finding: at most what is outstanding
        room = fine_outstanding(row)
    fine = {**fine, "remitted": _int(fine.get("remitted")) + min(room, change.coins)}
    return _with_case(section, change.law_id, change.incident_id, {**row, "fine": fine})


def fine_raised(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    row = _existing_case(section, change.law_id, change.incident_id)
    fine = _d(row.get("fine"))
    fine = {**fine, "assessed": _int(fine.get("assessed")) + change.coins, "base": _int(fine.get("base")) + change.coins}
    return _with_case(section, change.law_id, change.incident_id, {**row, "fine": fine})


def offence_settled(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    out = dict(section)
    for incident_id in change.incident_ids:
        row = _existing_case(out, change.law_id, incident_id)
        out = _with_case(out, change.law_id, incident_id, {**row, "status": change.how})
    return out


def bribe_taken(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    row = _existing_case(section, change.law_id, change.incident_id)
    return _with_case(section, change.law_id, change.incident_id, {**row, "status": "dropped",
                                                                    "bribed": change.npc_id})


def cases_compacted(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    out = dict(section)
    acts = {key: row for key, row in _d(out.get(ACTS)).items() if key not in set(change.act_ids)}
    out[ACTS] = acts
    if change.law_id:
        cases = _d(out.get(CASES))
        kept = {key: row for key, row in _d(cases.get(change.law_id)).items() if key not in set(change.incident_ids)}
        if kept:
            cases[change.law_id] = kept
        else:
            cases.pop(change.law_id, None)
        out[CASES] = dict(sorted(cases.items()))
        history = _d(out.get(HISTORY))
        mine = _d(history.get(change.law_id))
        summaries = [*(_d(row) for row in mine.get("summaries") or ()), *(dict(row) for row in change.summaries)]
        counts = {str(key): _int(value) for key, value in _d(mine.get("counts")).items()}
        while len(summaries) > SUMMARIES_KEPT:
            oldest = summaries.pop(0)
            kind = str(oldest.get("kind") or "")
            if oldest.get("status") not in {"cold", "returned", "acquitted"} and not oldest.get("unnamed"):  # the counts are of
                # identified offences
                counts[kind] = counts.get(kind, 0) + 1
        for kind, count in change.folded.items():
            counts[kind] = counts.get(kind, 0) + count
        history[change.law_id] = {"summaries": summaries, "counts": dict(sorted(counts.items()))}
        out[HISTORY] = dict(sorted(history.items()))
    # The day's bookkeeping, pruned: pockets and warnings before today, locks and stops past, hushes of dropped acts.
    day = change.day
    if HUSHED in out:
        out[HUSHED] = {key: row for key, row in _d(out.get(HUSHED)).items() if _d(row).get("act_id") in acts}
    out[POCKETS] = {key: value for key, value in _d(out.get(POCKETS)).items() if _int(value) >= day}
    if WARNED in out:
        out[WARNED] = {key: value for key, value in _d(out.get(WARNED)).items() if _int(value) >= day}
    if STOPS in out:
        out[STOPS] = {key: value for key, value in _d(out.get(STOPS)).items() if _int(value) >= day}
    if LOCKS in out:
        out[LOCKS] = {key: value for key, value in _d(out.get(LOCKS)).items() if _int(value) >= day * 1440}
    return out


def watch_arrived(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """A pending arrest per place, coalesced: guards and incidents joined, the earlier ``since`` kept."""
    out = _with(section, ALERTS, change.alert_id, None) if change.alert_id else dict(section)
    pending = _d(_d(out.get(PENDING)).get(change.place_id))
    if pending and pending.get("law_id") != change.law_id:
        raise LawRefused(f"{change.place_id} already waits on another law's arrest")
    joined = {"law_id": change.law_id,
              "npc_ids": sorted({*(str(npc) for npc in pending.get("npc_ids") or ()), *change.npc_ids}),
              "incident_ids": sorted({*(str(i) for i in pending.get("incident_ids") or ()), *change.incident_ids}),
              "since": min(_int(pending.get("since")) if pending else change.since, change.since)}
    return _with(out, PENDING, change.place_id, joined)


def bounty_posted(section: Mapping[str, Any], change: Any) -> dict[str, Any]:
    current = _d(_d(section.get(BOUNTIES)).get(change.law_id))
    if current.get("status") == OPEN:
        raise LawRefused(f"{change.law_id} already has an open bounty")
    out = _with(section, BOUNTIES, change.law_id, {
        "bounty_id": change.bounty_id, "amount": change.amount, "from": change.from_account,
        "posted_day": change.day, "incident_ids": list(change.incident_ids), "status": OPEN})
    for incident_id in change.incident_ids:
        row = case(out, change.law_id, incident_id)
        if row:
            out = _with_case(out, change.law_id, incident_id, {**row, "bounty": change.bounty_id})
    seq = _d(out.get(SEQ))
    key = f"{change.law_id}:{change.day}"
    today = {name: count for name, count in seq.items() if name.endswith(f":{change.day}")}  # every law's, today's
    out[SEQ] = dict(sorted({**today, key: _int(seq.get(key)) + 1}.items()))
    return out


def bounty_closed(section: Mapping[str, Any], law_id: str, bounty_id: str, status: str) -> dict[str, Any]:
    current = _d(_d(section.get(BOUNTIES)).get(law_id))
    if current.get("bounty_id") != bounty_id or current.get("status") != OPEN:
        raise LawRefused(f"{bounty_id} is not {law_id}'s open bounty")
    return _with(section, BOUNTIES, law_id, {**current, "status": status})


def standing_moved(section: Mapping[str, Any], group_id: str, delta: int) -> dict[str, Any]:
    lost = _d(section.get(STANDING_LOST))
    left = max(0, _int(lost.get(group_id)) + delta)
    if left:
        lost[group_id] = left
    else:
        lost.pop(group_id, None)
    return {**section, STANDING_LOST: dict(sorted(lost.items()))}


def apply(section: Mapping[str, Any], change: Any) -> dict[str, Any]:  # noqa: C901 - one branch per change type
    """The section after a change that writes only the law section; the reducer handles the rest of a change that
    writes others too (the hero's place, the pack, the book)."""
    kind = change.type
    if kind in ("other_act_committed", "other_act_moved", "other_doer_moved") or (
            kind == "person_delivered" and getattr(change, "act_id", "")):
        from app.apps.rpg.foundation.state import others_book  # other people's acts (undertakings.md, section 7)

        try:
            out = others_book.apply(section, change)
        except others_book.OthersRefused as error:
            raise LawRefused(str(error)) from error
        if kind == "person_delivered" and _d(out.get(ESCORT)).get("npc_id") == change.npc_id:
            out.pop(ESCORT, None)
        return out
    if kind == "act_committed":
        return act_committed(section, change)
    if kind == "act_noticed":
        return act_noticed(section, change)
    if kind == "report_made":
        return decision_done(section, change.act_id, change.npc_id, "reported")
    if kind == "decision_set_aside":
        return decision_done(section, change.act_id, change.npc_id, change.why or "set_aside")
    if kind == "decision_delayed":
        return decision_delayed(section, change)
    if kind == "incident_known":
        return incident_known(section, change)
    if kind == "offence_identified":
        return offence_identified(section, change)
    if kind == "fine_paid":
        return fine_paid(section, change)
    if kind == "fine_remitted":
        return fine_remitted(section, change)
    if kind == "fine_raised":
        return fine_raised(section, change)
    if kind == "offence_settled":
        return offence_settled(section, change)
    if kind == "bribe_taken":
        return bribe_taken(section, change)
    if kind == "cases_compacted":
        return cases_compacted(section, change)
    if kind == "watch_alerted":
        return _with(section, ALERTS, change.alert_id, change.model_dump(exclude={"type"}))
    if kind == "watch_arrived":
        return watch_arrived(section, change)
    if kind == "arrest_opened":
        return _with(section, PENDING, change.place_id, None)
    if kind == "alert_closed":
        out = _with(section, ALERTS, change.alert_id, None) if change.alert_id else dict(section)
        return _with(out, PENDING, change.place_id, None) if change.place_id else out
    if kind == "stop_made":
        return _with(section, STOPS, change.place_id, change.day)
    if kind == "visit_changed":
        out = dict(section)
        if change.visit is None:
            out.pop(VISIT, None)
        else:
            out[VISIT] = dict(change.visit)
        return out
    if kind == "warned_off":
        return _with(section, WARNED, change.place_id, change.day)
    if kind == "released":
        if _d(section.get(JAIL)).get("law_id") != change.law_id:
            raise LawRefused(f"the hero is not held by {change.law_id}")
        out = dict(section)
        out.pop(JAIL, None)
        return out
    if kind == "bounty_paid":
        return bounty_closed(section, change.law_id, change.bounty_id, "paid")
    if kind == "bounty_withdrawn":
        return bounty_closed(section, change.law_id, change.bounty_id, "withdrawn")
    if kind == "escort_changed":
        out = dict(section)
        if change.npc_id:
            out[ESCORT] = {"npc_id": change.npc_id, "law_id": change.law_id}
        else:
            out.pop(ESCORT, None)
        return out
    if kind == "person_delivered":
        if _d(section.get(DELIVERED)).get(change.npc_id):
            raise LawRefused(f"{change.npc_id} has been delivered already")
        out = _with(section, DELIVERED, change.npc_id, {"law_id": change.law_id, "place_id": change.place_id,
                                                         "alive": change.alive})
        if _d(out.get(ESCORT)).get("npc_id") == change.npc_id:
            out.pop(ESCORT, None)
        return out
    if kind == "lock_opened":
        return _with(section, LOCKS, change.target_id, change.until)
    if kind == "pocket_tried":
        return _with(section, POCKETS, change.npc_id, change.day)
    if kind == "hush_asked":
        return _with(section, HUSHED, f"{change.act_id}|{change.npc_id}", {
            "act_id": change.act_id, "npc_id": change.npc_id, "coins": change.coins, "due_day": change.due_day,
            "status": OPEN})
    if kind == "hush_settled":
        key = f"{change.act_id}|{change.npc_id}"
        row = _d(_d(section.get(HUSHED)).get(key))
        if row.get("status") != OPEN:
            raise LawRefused(f"no open hush for {key}")
        return _with(section, HUSHED, key, {**row, "status": "paid" if change.paid else "unpaid"})
    if kind == "hunters_bribed":
        return _with(section, HUNTERS_OFF, change.law_id, change.until)
    if kind == "standing_lost":
        return standing_moved(section, change.group_id, change.delta)
    if kind == "standing_recovered":
        return standing_moved(section, change.group_id, -change.delta)
    if kind == "strongbox_rolled":
        return _with(section, HAULS, change.place_id, {"week": change.week, "items": [dict(row) for row in change.items]})
    if kind == "strongbox_taken":
        haul = _d(_d(section.get(HAULS)).get(change.place_id))
        items = [dict(row) for index, row in enumerate(haul.get("items") or ()) if index not in set(change.item_indexes)]
        emptied = {"empty_until": change.empty_until} if getattr(change, "empty_until", 0) else {}
        return _with(section, HAULS, change.place_id, {**haul, "items": items, **emptied})
    raise LawRefused(f"{kind} is not a law change the section reduces alone")


BOUNTY_HUNTERS = "bounty_hunters"  # the kind of the hunters' encounter (crime-and-law.md)


__all__ = ["ACTS", "ALERTS", "BOUNTIES", "BOUNTY_HUNTERS", "CASES", "DELIVERED", "ESCORT", "HAULS", "HELD",
           "HELD_BY", "HISTORY", "HUNTERS_OFF", "HUSHED", "JAIL", "LOCKS", "OPEN", "PENDING", "PHASE_PARTS",
           "POCKETS", "SEQ", "STANDING_LOST", "STOPS", "SUMMARIES_KEPT", "VISIT", "WARNED", "act", "apply",
           "case", "fine_outstanding", "LawRefused"]

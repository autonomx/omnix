"""The ``intrigue`` part (docs/rpg/design/stealth-and-intrigue.md, section 16): the looks the hero has worn, what each
person made of them, and whom each takes the hero for. Absent until first used, which reads as before: nobody is
deceived. Written through the reducer alone; what a change does to the part is here. Pure.

- ``worn``: the look worn now (``id``) and since which ``minute``;
- ``guises``: the looks kept, by id: ``kind``, ``look`` (its words), ``passes_for``, ``items``, ``hold``, ``made`` (the
  day), ``names`` (at most three) and ``tied`` (by law or settlement, the day it was known for the hero's);
- ``face``: the false names given with a bare face, by settlement;
- ``looks``: by look, what each person saw: ``day``, ``seen``, ``names`` (what they made of each name) and ``told``;
- ``taken``: by person, whom they take the hero for: ``look``, ``name``, ``trust``, ``day``, ``settlement``;
- ``held``: how trust has moved with somebody who has seen through a look and hasn't shown it;
- ``hidden``: where the hero is hidden now, at what ``band`` and ``since`` when (section 10), at a public place alone;
- ``found``: who found the hero hidden, and on which day: the word they have for it is once a day;
- ``overheard``: the pairs the hero listened to from hiding, and on which day (section 12): once a day each;
- ``hearing``: the hero's hearing, set or open (section 13): ``law_id``, ``place_id``, ``judge_id``, ``incidents``,
  ``day``, ``minute``, ``asked``, ``bail``, ``tried`` (a failed escape), ``put_off``, ``moves``, and ``witnesses`` by
  offence, there only once it is open;
- ``sworn``: the offences the hero lied about at a hearing and was believed, with the day and the law;
- ``captives``, ``led``, ``help``, ``help_asked``: those held and help in the cells (``captives_book``).

**None of it is sent to the player's screen as it stands** (section 18): it says who was fooled.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import captives_book

FACE = "face"  # the look of a bare face
HERO = "hero"  # a quest taken as oneself (section 16)
COVERED, DRESSED, MADE_UP, BOTH = "covered", "dressed", "made_up", "dressed_and_made_up"
KINDS = (COVERED, DRESSED, MADE_UP, BOTH)
STRONG, SUCCESS, COST = "strong", "success", "cost"
HOLDS = (STRONG, SUCCESS, COST)  # from the best to the worst
FOOLED, KNOWS, WARY = "fooled", "knows", "wary"
NAMES_MOST = 3
NAME_MOST = 40  # letters
TAKEN_MOST = 60
HELD_MOST = 40
TRUST_MOST = 20
GUISES_KEPT = 5
SWORN_DAYS = 90  # how long a lie told at a hearing can still come out


class IntrigueRefused(ValueError):
    """A change the part refuses; the reducer turns it into ``ChangeRejected``."""


def _rows(part: Mapping[str, Any], key: str) -> dict[str, Any]:
    return dict(_d(part.get(key)))


def _put(out: dict[str, Any], key: str, rows: Mapping[str, Any]) -> None:
    """``rows`` at ``key``; an empty record is absent."""
    if rows:
        out[key] = dict(rows)
    else:
        out.pop(key, None)


def _guise(part: Mapping[str, Any], look: str) -> dict[str, Any]:
    row = _d(_d(part.get("guises")).get(look))
    if not row:
        raise IntrigueRefused("no such look is kept")
    return dict(row)


def _named(names: list[Any], name: str) -> list[str]:
    """``names`` with ``name`` last: the one last used stands last."""
    kept = [_s(one) for one in names if _s(one) and _s(one) != name]
    if name and len(kept) >= NAMES_MOST:
        raise IntrigueRefused("that look has gone by enough names")
    return [*kept, name] if name else kept


def _forget(out: dict[str, Any], looks: tuple[str, ...]) -> None:
    worn = _s(_d(out.get("worn")).get("id"))
    if worn in looks:
        raise IntrigueRefused("the look worn is kept")
    for key in ("guises", "looks"):
        _put(out, key, {one: row for one, row in _rows(out, key).items() if one not in looks})


def _face_rows(out: dict[str, Any]) -> None:
    """A settlement's false names go when nobody from there still takes the hero's bare face for one of them."""
    taken = [_d(row) for row in _d(out.get("taken")).values()]
    kept = {place: names for place, names in _d(out.get(FACE)).items()
            if any(_s(row.get("look")) == FACE and _s(row.get("settlement")) == place and _s(row.get("name")) in names
                   for row in taken)}
    _put(out, FACE, kept)


def made(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """A look made, or the same one put on again with its new hold, and worn from this minute."""
    out = dict(part)
    if change.kind not in KINDS or change.hold not in HOLDS:
        raise IntrigueRefused("no such guise")
    guises = _rows(out, "guises")
    before = _d(guises.get(change.look))
    row = {"kind": change.kind, "look": change.words, "passes_for": list(change.passes_for),
           "items": list(change.items), "hold": change.hold, "made": change.day,
           "names": list(_l(before.get("names"))), "tied": dict(_d(before.get("tied")))}
    guises[change.look] = {key: value for key, value in row.items() if value or key in ("hold", "kind", "look")}
    out["guises"] = guises
    out["worn"] = {"id": change.look, "minute": change.minute}
    _forget(out, change.forget)
    return out


def looked(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """What one person made of a look, or of a name in it. Yesterday's ``fooled`` go, for every look."""
    out = dict(part)
    if change.seen not in (FOOLED, KNOWS, WARY):
        raise IntrigueRefused("a look has three outcomes")
    if change.look != FACE:
        _guise(part, change.look)
    looks = {look: {who: dict(_d(row)) for who, row in _d(rows).items()} for look, rows in _d(part.get("looks")).items()}
    rows = looks.setdefault(change.look, {})
    row = rows.get(change.npc_id, {})
    if not change.name or (change.look != FACE and change.seen == KNOWS):
        row["seen"], row["day"] = change.seen, change.day
    if change.name:
        row["names"] = {**_d(row.get("names")), change.name: change.seen}
        row["day"] = change.day
    if change.told or row.get("told"):
        row["told"] = True
    rows[change.npc_id] = row
    kept: dict[str, dict[str, Any]] = {}
    for look, people in looks.items():
        for who, one in people.items():
            old = int(one.get("day") or 0) < change.day
            if old and one.get("seen") == FOOLED:
                one.pop("seen", None)
            names = {name: seen for name, seen in _d(one.get("names")).items() if not (old and seen == FOOLED)}
            one = {**one, "names": names} if names else {key: value for key, value in one.items() if key != "names"}
            if one.get("seen") or names:
                kept.setdefault(look, {})[who] = one
    if len(kept.get(FACE, {})) > TAKEN_MOST:  # a bare face has no end, as a coat has
        newest = sorted(kept[FACE], key=lambda who: (who != change.npc_id, -int(kept[FACE][who].get("day") or 0), who))
        kept[FACE] = {who: kept[FACE][who] for who in newest[:TAKEN_MOST]}
    _put(out, "looks", kept)
    return out


def taken_for(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """Whom a person takes the hero for from now on; ``gone`` takes the row away. The same name again keeps its trust."""
    out = dict(part)
    taken = _rows(out, "taken")
    before = _d(taken.get(change.npc_id))
    if change.gone:
        taken.pop(change.npc_id, None)
        _put(out, "taken", taken)
        _face_rows(out)
        return out
    if len(change.name) > NAME_MOST:
        raise IntrigueRefused("a name has at most forty letters")
    if change.look == FACE:
        if not change.name:
            raise IntrigueRefused("a bare face is taken for somebody by a name")
        face = _rows(out, FACE)
        face[change.settlement] = _named(_l(face.get(change.settlement)), change.name)
        out[FACE] = face
    else:
        guise = _guise(part, change.look)
        if change.name:
            guise["names"] = _named(_l(guise.get("names")), change.name)
            out["guises"] = {**_rows(out, "guises"), change.look: guise}
    same = _s(before.get("look")) == change.look and _s(before.get("name")) in ("", change.name)
    if change.npc_id not in taken and len(taken) >= TAKEN_MOST:
        raise IntrigueRefused("no more people can be kept who take the hero for somebody else")
    taken[change.npc_id] = {"look": change.look, "name": change.name, "day": change.day,
                            "settlement": change.settlement, "trust": int(before.get("trust") or 0) if same else 0}
    out["taken"] = taken
    _face_rows(out)
    return out


def regarded(part: Mapping[str, Any], npc_id: str, delta: int, *, look: str = "", name: str = "", day: int = 0,
             held: bool = False, end: bool = False) -> tuple[dict[str, Any], int]:
    """The part and the number after a person's opinion of a guise moved (``look``), or their hidden opinion of the
    hero (``held``). ``end``: a quest's end, which alone may be of another look than they take the hero for by now: its
    trust has nobody left to be of."""
    out = dict(part)
    if held:
        rows = _rows(out, "held")
        rows[npc_id] = int(rows.get(npc_id) or 0) + delta
        if len(rows) > HELD_MOST:
            rows.pop(min((one for one in rows if one != npc_id), key=lambda one: (abs(int(rows[one] or 0)), one)))
        value = int(rows[npc_id])
        _put(out, "held", {who: number for who, number in rows.items() if number})
        return out, value
    taken = _rows(out, "taken")
    row = dict(_d(taken.get(npc_id)))
    other = bool(row) and (_s(row.get("look")) != look or _s(row.get("name")) != name)
    if end and (other or look == FACE and not row):
        return out, int(row.get("trust") or 0)
    if other or not row:
        row = {"look": look, "name": name, "day": day, "settlement": "", "trust": 0}
    if npc_id not in taken and len(taken) >= TAKEN_MOST:
        raise IntrigueRefused("no more people can be kept who take the hero for somebody else")
    row["trust"] = max(-TRUST_MOST, min(TRUST_MOST, int(row.get("trust") or 0) + delta))
    out["taken"] = {**taken, npc_id: row}
    return out, int(row["trust"])


def hearing(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """The hearing set, moved on or closed (section 13). One at a time."""
    out = dict(part)
    row = _rows(part, "hearing")
    if change.type == "hearing_set":
        if row:
            raise IntrigueRefused("a hearing is set already")
        out["hearing"] = {"law_id": change.law_id, "place_id": change.place_id, "judge_id": change.judge_id,
                          "incidents": list(change.incident_ids), "day": change.day, "minute": change.minute,
                          "asked": change.asked, "bail": 0, "moves": []}
        return out
    if not row:
        raise IntrigueRefused("no hearing is set")
    if change.type == "hearing_closed":
        if change.law_id != row["law_id"]:
            raise IntrigueRefused("that hearing is another law's")
        out.pop("hearing")
        kept = {key: row for key, row in _rows(part, "sworn").items() if row["day"] + SWORN_DAYS > change.day}
        _put(out, "sworn", {**kept, **{key: {"day": change.day, "law_id": change.law_id} for key in change.lied}})
        return out
    if change.move == "bail":
        row.update(bail=change.coins, waited=change.waited, incidents=list(change.incident_ids) or row["incidents"])
    elif change.move == "tried":
        row["tried"] = True
    elif change.move == "put_off":
        row.update(day=change.day, minute=change.minute, put_off=True)
    elif change.move == "opened":
        row.update(bail=0, day=change.day, minute=change.minute,  # it sits from when it opens
                   witnesses={key: list(who) for key, who in change.witnesses.items()})
        row.update({key: value for key, value in (("judge_id", change.who), ("incidents", list(change.incident_ids))) if value})
    else:
        if "witnesses" not in row:
            raise IntrigueRefused("the hearing isn't open")
        if any(_d(one).get("move") == change.move and (  # guilt may be pleaded offence by offence
                change.move != "plead" or set(change.incident_ids) & set(_l(_d(one).get("incidents"))))
               for one in _l(row.get("moves"))):
            raise IntrigueRefused("that was tried at this hearing already")
        row["moves"] = [*_l(row.get("moves")), {
            "move": change.move, "points": dict(change.points),
            **{key: value for key, value in (("who", change.who), ("band", change.band), ("lie", change.lie),
                                             ("incidents", list(change.incident_ids))) if value}}]
    out["hearing"] = row
    return out


def apply(part: Mapping[str, Any], change: Any) -> dict[str, Any]:
    """The part after ``change``."""
    kind = _s(getattr(change, "type", ""))
    if kind == "guise_made":
        return made(part, change)
    if kind == "guise_looked":
        return looked(part, change)
    if kind == "taken_for":
        return taken_for(part, change)
    out = dict(part)
    if kind == "guise_worn":
        _guise(part, change.look)
        out["worn"] = {"id": change.look, "minute": change.minute}
        if change.name or change.hold:
            row = _guise(part, change.look)
            if change.name:
                row["names"] = _named(_l(row.get("names")), change.name)
            if change.hold:
                row["hold"] = change.hold
            out["guises"] = {**_rows(out, "guises"), change.look: row}
    elif kind == "guise_dropped":
        if _s(_d(part.get("worn")).get("id")) != change.look:
            raise IntrigueRefused("that look isn't worn")
        out.pop("worn", None)
    elif kind == "guise_tied":
        row = _guise(part, change.look)
        row["tied"] = {**_d(row.get("tied")), change.to: change.day}
        out["guises"] = {**_rows(out, "guises"), change.look: row}
    elif kind == "hero_hid":
        out["hidden"] = {"place_id": change.place_id, "band": change.band, "since": change.minute}
    elif kind == "hero_found":
        out.pop("hidden", None)
        today = {npc: day for npc, day in _rows(part, "found").items() if day == change.day}
        _put(out, "found", {**today, **{npc: change.day for npc in change.by}})
    elif kind == "overheard":
        today = {pair: day for pair, day in _rows(part, "overheard").items() if day == change.day}
        _put(out, "overheard", {**today, **({change.pair: change.day} if change.pair else {})})
    elif kind in captives_book.KEYS:
        try:
            return captives_book.apply(part, change)
        except captives_book.CaptivesRefused as error:
            raise IntrigueRefused(str(error)) from error
    elif kind.startswith("hearing_"):
        return hearing(part, change)
    elif kind == "lie_found":
        _put(out, "sworn", {key: one for key, one in _rows(part, "sworn").items() if key != change.incident_id})
    else:  # pragma: no cover - the reducer sends only these
        raise IntrigueRefused(f"not a change of the intrigue part: {kind}")
    return out

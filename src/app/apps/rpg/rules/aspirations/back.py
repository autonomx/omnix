"""Coming back (docs/rpg/design/npc-lives.md, section 8). Pure.

``moved`` compares where the hero's turn began and where it ended: a settlement left is ``SettlementLeft`` (its day,
minute and tick), and one come back to after 14 days or more shows up to three things that changed among the people
the hero had met there by then (``ChangesSeen``, with the lines the hero sees): a place of their own, then other work,
then gone, then moved away, then a pupil beside a teacher; within each, whoever the hero has most to do with, then by id. Only what can
be seen where they stand: never why, never what somebody had wanted, never what the hero has seen of it already.
What a life story keeps as not heard of is offered at every such return until it had room (life-stories.md, Q-998).
``since_you_met`` is a person's card: up to six turns in their life the hero knows of, each with how they know.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import ChangesSeen, SettlementLeft, StateChange

AWAY_DAYS = 14
ORDER = ("own_place", "other_work", "gone", "moved", "pupil")
CARD_MOST = 6


def settlement_here(simulation: Mapping[str, Any]) -> str:
    """The settlement the hero's place belongs to, '' on the road or in the wilds."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.word.travel import settlement_of

    return settlement_of(_d(_sections.world_model_of(simulation)), routines.hero_location(simulation))


def _known(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(_sections.aspirations_of(simulation)).get(B.KNOWN))


def _met_by(simulation: Mapping[str, Any], tick: int) -> set[str]:
    entries = _d(_d(_sections.hero_knowledge_of(simulation)).get("entries"))
    return {_s(key) for key, row in entries.items()
            if _s(_d(row).get("kind")) == "met" and int(_d(row).get("tick") or 0) <= tick}


def _changed(simulation: Mapping[str, Any], settlement: str, since: int, met: set[str]
             ) -> list[tuple[str, str, int]]:
    """(what, who, since when) for each thing that can be seen to have changed since ``since``, and what a life story
    still waits to show."""
    waits = _waiting(simulation)
    found = _new_here(simulation, settlement, since, met, waits)
    found += _moved_away(simulation, settlement, since, met, waits)
    return found


def _waiting(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The turning points of the hero's life stories they haven't heard of, the oldest first."""
    from app.apps.rpg.foundation.state import life_stories_book as stories

    book = stories.part_of(_sections.life_stories_of(simulation))
    rows = [_d(event) for story in [*stories.stories(book), *book[stories.OVER]] for event in _l(story.get("events"))]
    return sorted((row for row in rows if not row.get("learned")),
                  key=lambda row: (int(row.get("day") or 0), _s(row.get("id"))))


def _moved_away(simulation: Mapping[str, Any], settlement: str, since: int, met: set[str],
                waits: list[dict[str, Any]]) -> list[tuple[str, str, int]]:
    """Who left this settlement for good, once each. The game keeps the latest home alone, a life story each move."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.homes import living

    homes = living(simulation)
    left = [(npc, int(row.get("since") or 0)) for npc, row in homes.items()
            if _s(row.get("from")) == settlement and int(row.get("since") or 0) > since]
    left += [(_s(row.get("of")), int(row.get("day") or 0)) for row in waits
             if row.get("kind") == "home" and _s(row.get("left")) == settlement]
    first: dict[str, int] = {}
    for npc, day in left:
        if npc in met and K.alive(simulation, npc) and _s(_d(homes.get(npc)).get("settlement")) != settlement:
            first[npc] = min(day, first.get(npc, day))
    return [("moved", npc, day) for npc, day in sorted(first.items())]


def _new_here(simulation: Mapping[str, Any], settlement: str, since: int, met: set[str],
              waits: list[dict[str, Any]]) -> list[tuple[str, str, int]]:
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.aspirations.lessons import lessons
    from app.apps.rpg.rules.occupation import jobs_of
    from app.apps.rpg.rules.word.travel import settlement_of

    world = _d(_sections.world_model_of(simulation))
    work = {(_s(row.get("of")), int(row.get("day") or 0)) for row in waits if row.get("kind") == "work"}
    found: list[tuple[str, str, int]] = []
    for npc, row in sorted(jobs_of(simulation).items()):
        day = int(_d(row).get("since") or 0)
        what = _s(_d(row).get("what"))
        if npc in met and (day > since or (npc, day) in work) and what in ("stall", "hand") and K.alive(simulation, npc) \
                and settlement_of(world, _s(_d(row).get("where"))) == settlement:
            found.append(("own_place" if what == "stall" else "other_work", npc, day))
    from app.apps.rpg.rules.undertakings.people import residents
    from app.apps.rpg.rules.word.reputation import person_settlement

    gone = {npc for npc in met if K.is_person(simulation, npc) and not K.alive(simulation, npc)
            and person_settlement(simulation, npc) == settlement}
    griefs = sorted((_d(row) for row in _d(K.family_of(simulation).get("grief")).values()),
                    key=lambda row: (int(row.get("since") or 0), _s(row.get("for"))))
    for row in griefs:  # a death is dated by the first grief it began
        dead, day = _s(_d(row).get("for")), int(_d(row).get("since") or 0)
        if dead in gone and day > since:
            found.append(("gone", dead, day))
            gone.discard(dead)
    for row in waits:  # one with no room last time, or whom nobody grieves for
        if row.get("kind") == "death" and _s(row.get("of")) in gone:
            found.append(("gone", _s(row.get("of")), int(row.get("day") or 0)))
            gone.discard(_s(row.get("of")))
    here = set(residents(simulation).get(settlement) or ())
    for lesson in lessons(simulation).values():
        pupil, day = _s(lesson.get("pupil")), int(lesson.get("since") or 0)
        if pupil in met and pupil in here and day > since:
            found.append(("pupil", pupil, day))
    return found


def _with_hero(simulation: Mapping[str, Any], npc: str) -> int:
    from app.apps.rpg.rules.party.members import bond

    return bond(simulation, npc)


def seen_on_return(simulation: Mapping[str, Any], settlement: str, day: int) -> list[dict[str, Any]]:
    """Up to three things the hero sees had changed, coming back to ``settlement`` 14 days or more after leaving."""
    left = _d(_d(_known(simulation).get("left")).get(settlement))
    if not left or day - int(left.get("day") or 0) < AWAY_DAYS:
        return []
    already = {(_s(npc), _s(_d(one).get("what")), int(_d(one).get("since") or 0))
               for npc, rows in _d(_known(simulation).get("seen")).items() for one in _l(rows)}
    changed = [(what, npc, since) for what, npc, since in _changed(
        simulation, settlement, int(left.get("day") or 0), _met_by(simulation, int(left.get("tick") or 0)))
        if (npc, what, since) not in already]
    changed.sort(key=lambda row: (ORDER.index(row[0]), -_with_hero(simulation, row[1]), row[1]))
    picked: list[dict[str, Any]] = []
    kept = set(_d(_known(simulation).get("seen")))
    for what, npc, since in changed:
        if any(row["npc_id"] == npc for row in picked):
            continue  # one thing a person
        if npc not in kept and len(kept) + sum(row["npc_id"] not in kept for row in picked) >= B.PEOPLE_MOST:
            continue  # no room to keep it: only those already kept are told
        picked.append({"npc_id": npc, "what": what, "since": since})
        if len(picked) == B.SEEN_AT_ONCE:
            break
    return picked


def _name(simulation: Mapping[str, Any], npc: str) -> str:
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc))
    return _s(person.get("name")) or npc.split(":")[-1].replace("-", " ").title()


def line(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What the hero sees, in plain words from code."""
    from app.apps.rpg.rules.occupation import jobs_of

    npc = _s(row.get("npc_id"))
    name = _name(simulation, npc)
    job = _d(jobs_of(simulation).get(npc))
    place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(_s(job.get("where")))).get("name"))
    at = f" at {place}" if place else ""
    what = _s(row.get("what"))
    if what == "own_place":
        return f"{name} keeps a stall of their own now{at}."
    if what == "other_work":
        return f"{name} works{at} now, for {_name(simulation, _s(job.get('for')))}."
    if what == "gone":
        return f"{name} is gone: they died while you were away."
    if what == "moved":  # on the card, read anywhere, by the name of the town
        town = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(_s(row.get("settlement")))).get("name"))
        return f"{name} doesn't live {'in ' + town if town else 'here'} any more."
    if what == "pupil":
        return f"{name} is at lessons now, learning a trade."
    return ""


def moved(before: Mapping[str, Any], after: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """A turn that took the hero out of a settlement, into one, or from one to another: (changes, lines seen)."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules import routines

    was, now = settlement_here(before), settlement_here(after)
    if was == now:
        return [], []
    day = K.today(after)
    changes: list[StateChange] = []
    if was:
        changes.append(SettlementLeft(settlement=was, day=day, minute=max(0, routines.clock(after)),
                                      tick=max(0, int(after.get("tick") or 0))))
    seen = seen_on_return(after, now, day) if now else []
    if not seen:
        return changes, []
    changes.append(ChangesSeen(settlement=now, seen=seen, day=day))
    return changes, ["Since you were last here: " + " ".join(line(after, row) for row in seen)]


def since_you_met(simulation: Mapping[str, Any], npc: str) -> list[dict[str, Any]]:
    """Up to six turns in their life the hero knows of, newest first: ``{"day", "text", "how"}``."""
    from app.apps.rpg.rules.aspirations import view

    rows: list[dict[str, Any]] = []
    for one in _l(_d(_known(simulation).get("seen")).get(npc)):
        text = line(simulation, {"npc_id": npc, "what": _d(one).get("what"), "settlement": _d(one).get("settlement")})
        if text:
            rows.append({"day": int(_d(one).get("since") or 0), "text": text, "how": "seen"})
    told = view.told_row(simulation, npc)
    wish = view.known(simulation, npc)
    if told and wish:
        rows.append({"day": int(told.get("day") or 0), "text": f"{_name(simulation, npc)} wants "
                     f"{view.words(simulation, wish)}.", "how": _s(told.get("how")) or "told"})
    from app.apps.rpg.rules.social.view import heard_of

    rows += heard_of(simulation, npc)  # what the hero heard of them since (social-life.md, step 4)
    return sorted(rows, key=lambda row: (-row["day"], row["text"]))[:CARD_MOST]


__all__ = ["AWAY_DAYS", "CARD_MOST", "ORDER", "line", "moved", "seen_on_return", "settlement_here", "since_you_met"]

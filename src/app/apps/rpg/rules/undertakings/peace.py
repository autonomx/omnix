"""The hero between two people at odds: what stands, and what becomes of an attempt at peace
(docs/rpg/design/life-stories-next.md, section 4). Pure.

What the hero has done between two of the world's people is one row for the pair (``social_book``'s ``peace``). Making
peace is **one attempt with one roll at its end**: whoever the hero speaks to for the other is ready for ``DAYS`` days,
an hour is named, both are held there for it, and it is rolled as a go-between's is (``kinds/make_peace``), with the
hero's trust where the go-between's bond stands. The moves themselves are ``peacing``'s; here is what they read, the
hour when it comes (``due``, ``settle``) and the day's part (``day_of``).

**What stands** between the two (``stands``): their open quarrels, and what either wants of the other, peace or to be
forgiven, that is neither over nor paused. Once nothing does, an attempt is over and nobody has failed.

**One meeting at a time.** While the hero's attempt runs no go-between begins one for the same two
(``make_peace.between``). One already at it holds the hero's days until it ends.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as A
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.foundation.state.changes import PeaceMoved, RegardChanged, StateChange

DAY = 1440
DAYS = 7  # how long whoever was spoken to stays ready, and how long after an hour one of them couldn't come to
AGAIN = 30  # days before another attempt after one that failed, and after taking a side
TRUST = 5  # what a refusal, an hour the hero missed and a meeting gone wrong cost, and what a side is worth
SAID = 10  # what it costs when it comes out that the hero passed on what somebody said
COMES_OUT = 33  # in a hundred
APART = 180  # minutes between two of the hours the hero may choose from
HOURS_MOST = 3
PEACE_WISHES = ("make_peace", "be_forgiven")


# -- what is kept, and what stands ------------------------------------------------------------------------------------

def rows(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(name): _d(row) for name, row in sorted(_d(_d(_sections.social_of(simulation)).get(B.PEACE)).items())}


def row_of(simulation: Mapping[str, Any], one: str, other: str) -> dict[str, Any]:
    return rows(simulation).get(B.key(one, other)) or {}


def pair_id(one: str, other: str) -> str:
    """The two as a move's id and as a change's cause."""
    return "pair:" + "~".join(sorted((one, other)))


def trying(simulation: Mapping[str, Any], one: str, other: str) -> dict[str, Any]:
    """The hero's attempt between the two, or {}."""
    return _d(row_of(simulation, one, other).get("try"))


def meetings_of(simulation: Mapping[str, Any]) -> Iterator[tuple[str, list[str], dict[str, Any]]]:
    """Every hour the hero has named, with the pair's name and the two: what ``steps`` holds them by."""
    for name, row in rows(simulation).items():
        meeting = _d(_d(row.get("try")).get("meeting"))
        if meeting:
            yield name, [_s(npc) for npc in _l(row.get("pair"))], meeting


def wish_between(simulation: Mapping[str, Any], one: str, other: str) -> dict[str, Any]:
    """What ``one`` wants of ``other``, peace or to be forgiven, while it is neither over nor paused; else {}. One put
    aside stands: they want it still, and peace made answers it."""
    from app.apps.rpg.rules.aspirations import nature as N

    row = N.row_of(simulation, one)
    if (_s(row.get("wants")) not in PEACE_WISHES or _s(_d(row.get("of")).get("with")) != other
            or _s(row.get("state")) in A.ENDED or N.paused(simulation, one)):
        return {}
    return row


def quarrels(simulation: Mapping[str, Any], one: str, other: str) -> list[str]:
    from app.apps.rpg.rules.undertakings.troubles import open_of

    return [_s(row.get("id")) for npc, them in ((one, other), (other, one)) for row in open_of(simulation, npc)
            if _s(row.get("kind")) == "quarrel" and _s(row.get("about")) == them]


def stands(simulation: Mapping[str, Any], one: str, other: str) -> list[str]:
    """What there is to make up between the two, by id."""
    wishes = (wish_between(simulation, one, other), wish_between(simulation, other, one))
    return [*quarrels(simulation, one, other), *(_s(wish.get("id")) for wish in wishes if wish)]


def known_pairs(simulation: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """The two of each quarrel the hero knows of, of each wish for peace they know of, and of each attempt of theirs,
    while something stands between them."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.aspirations.view import known as wish_known
    from app.apps.rpg.rules.social.telling import heard_by
    from app.apps.rpg.rules.undertakings import need
    from app.apps.rpg.rules.undertakings.troubles import troubles

    record, found = troubles(simulation), set()
    for trouble in (_d(record.get(name)) for name in need.known(simulation)):
        if _s(trouble.get("kind")) == "quarrel" and trouble.get("state") == "open":
            found.add((_s(trouble.get("who")), _s(trouble.get("about"))))
    for row in heard_by(simulation, B.HERO):
        one, _, other = _s(row.get("about")).partition("|")
        if row.get("what") == "fallen_out" and "name" in _l(row.get("knows")) and quarrels(simulation, one, other):
            found.add((one, other))
    for npc in _d(_d(_d(_sections.aspirations_of(simulation)).get(A.KNOWN)).get("told")):
        wish = wish_known(simulation, _s(npc))
        if _s(wish.get("wants")) in PEACE_WISHES:
            found.add((_s(npc), _s(_d(wish.get("of")).get("with"))))
    found |= {(_s(row["pair"][0]), _s(row["pair"][1])) for row in rows(simulation).values() if row.get("try")}
    minors = K.minors(simulation) if found else set()
    pairs: dict[str, tuple[str, str]] = {}
    for one, other in sorted(tuple(sorted(pair)) for pair in found):
        if (one and other and one != other and B.HERO not in (one, other) and not {one, other} & set(minors)
                and all(K.is_person(simulation, npc) and K.alive(simulation, npc) for npc in (one, other))
                and stands(simulation, one, other)):
            pairs[B.key(one, other)] = (one, other)
    return pairs


def plan_of(simulation: Mapping[str, Any], one: str, other: str) -> dict[str, Any]:
    """A go-between's plan under way for the two, whichever of them asked for it; else {}."""
    from app.apps.rpg.rules.undertakings.kinds import talk as T
    from app.apps.rpg.rules.undertakings.steps import live

    return next((row for row in live(simulation).values() if _s(row.get("kind")) == "make_peace" and not row.get("end")
                 and {T.leader(row), _s(_d(row.get("aim")).get("with"))} == {one, other}), {})


# -- the hours the two have -------------------------------------------------------------------------------------------

def _places(simulation: Mapping[str, Any], one: str, other: str, homes: Mapping[str, str]) -> list[str]:
    """Where the two could meet: each one's market, where either works, and where the hero is, if anybody may go in."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime.places import access
    from app.apps.rpg.rules.occupation import work_of

    world = _d(_sections.world_model_of(simulation))
    works = [work.place for work in (work_of(simulation, one), work_of(simulation, other)) if work and not work.guessed]
    named = [*(M.anchor_of(simulation, home) for home in homes.values()), *works, routines.hero_location(simulation)]
    return sorted({place for place in named if place in _d(world.get("locations")) and access(world, place) == "public"})


def hours(simulation: Mapping[str, Any], one: str, other: str, *, after: int, last_day: int, most: int = HOURS_MOST
          ) -> list[dict[str, Any]]:
    """The next hours both have free, ``APART`` from each other, that leave each the time to get there from
    ``after``."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules.aspirations.nature import settlement_of
    from app.apps.rpg.rules.undertakings.steps import meetings

    homes = {npc: settlement_of(simulation, npc) for npc in (one, other)}
    places = _places(simulation, one, other, homes)
    found: list[dict[str, Any]] = []
    picked: list[dict[str, Any]] = []
    day = -1
    for meeting in meetings(simulation, one, other, places, after // DAY, homes[one], theirs=homes[other],
                            opens=lambda place, minute: minute >= after and M.open_for(simulation, place, minute)):
        if meeting["from"] // DAY != day:  # a day read through: its hours, by the clock
            picked = _apart(found, most)
            if len(picked) >= most:
                return picked
            day = meeting["from"] // DAY
        if day > last_day:
            break
        if meeting["from"] - meeting["way"]["there"] >= after:
            found.append(meeting)
    return _apart(found, most)


def _apart(found: list[dict[str, Any]], most: int) -> list[dict[str, Any]]:
    picked: list[dict[str, Any]] = []
    for meeting in sorted(found, key=lambda one: one["from"]):
        if len(picked) < most and (not picked or meeting["from"] - picked[-1]["from"] >= APART):
            picked.append(meeting)
    return picked


# -- what a turn of it writes -----------------------------------------------------------------------------------------

def moved(simulation: Mapping[str, Any], one: str, other: str, turn: str, day: int, row: Mapping[str, Any]
          ) -> PeaceMoved:
    """One turn of it, with the row as it is from here on and what stood between the two while it ran."""
    held = _l(trying(simulation, one, other).get("over"))
    over = [*held, *(name for name in stands(simulation, one, other) if name not in held)]
    return PeaceMoved(npc_id=one, other_id=other, turn=turn, over=over, row=dict(row), day=day)


def without(row: Mapping[str, Any], *keys: str, **more: Any) -> dict[str, Any]:
    return {**{key: value for key, value in row.items() if key not in keys}, **more}


def failed(simulation: Mapping[str, Any], one: str, other: str, turn: str, day: int) -> PeaceMoved:
    """The attempt between the two failed: another may be made ``AGAIN`` days on."""
    row = row_of(simulation, one, other)
    attempt = _d(row.get("try"))
    return moved(simulation, _s(attempt.get("for")) or one, _s(attempt.get("to")) or other, turn, day,
                 without(row, "try", again=day + AGAIN))


def regard(simulation: Mapping[str, Any], npc_id: str, delta: int, reason: str) -> RegardChanged:
    from app.apps.rpg.rules.undertakings.finding import person_name

    return RegardChanged(npc_id=npc_id, name=person_name(simulation, npc_id), delta=delta, reason=reason)


# -- the hour itself --------------------------------------------------------------------------------------------------

def due(simulation: Mapping[str, Any], before: int, after: int) -> list[str]:
    """The pairs whose hour ends in ``(before, after]``, by its end."""
    return [name for _, name in sorted((int(meeting.get("to") or 0), name) for name, _, meeting in
                                       meetings_of(simulation) if before < int(meeting.get("to") or 0) <= after)]


def standing(trust: int) -> int:
    """The hero's trust as a go-between's bond: a step for each 20, three at most."""
    return max(0, min(3, trust // 20))


def _mended(simulation: Mapping[str, Any], one: str, other: str, day: int) -> list[StateChange]:
    """Peace made, by the hero: what a go-between's peace writes, and what either wanted of it reached."""
    from app.apps.rpg.rules.aspirations.day import moved as wish_moved
    from app.apps.rpg.rules.life_stories import causes
    from app.apps.rpg.rules.undertakings.kinds import make_peace

    wishes = {npc: wish_between(simulation, npc, them) for npc, them in ((one, other), (other, one))}
    amends = [npc for npc, wish in wishes.items() if _s(wish.get("wants")) == "be_forgiven"]
    return [*causes.stamped(make_peace.mended(simulation, one, other, day, amends), causes.PEACE, pair_id(one, other)),
            *(wish_moved(simulation, npc, wish, day, state="reached", turn="reached", cause={"mended": True})
              for npc, wish in wishes.items() if wish)]


def settle(simulation: Mapping[str, Any], name: str, *, since: int, on_road: bool) -> tuple[list[StateChange], list[str]]:
    """What became of the hour the hero named, at its last minute: the roll, where all three were there."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.disposition import trust_of
    from app.apps.rpg.rules.undertakings.finding import person_name
    from app.apps.rpg.rules.undertakings.kinds import make_peace, talk as T

    row = rows(simulation).get(name) or {}
    attempt = _d(row.get("try"))
    meeting = _d(attempt.get("meeting"))
    one, other = _s(attempt.get("for")), _s(attempt.get("to"))
    minute = int(meeting.get("to") or 0) - 1
    day, place = minute // DAY, _s(meeting.get("at"))
    if over := _over(simulation, row, day):
        return over
    where = routines.whereabouts(simulation, minute, since=min(since, minute))
    away = [npc for npc in (one, other) if getattr(where.get(npc), "location_id", None) != place]
    there = not on_road and routines.hero_location(simulation) == place
    names = {npc: person_name(simulation, npc) for npc in (one, other)}
    if away:
        goes_on = {**without(attempt, "meeting"), "until": day + DAYS}
        line = f"{' and '.join(names[npc] for npc in away)} didn't come. You can still name another hour."
        return [moved(simulation, one, other, "goes_on", day, {**row, "try": goes_on})], [line] if there else []
    if not there:
        return [failed(simulation, one, other, "missed", day),
                *(regard(simulation, npc, -TRUST, "peace_missed") for npc in (one, other))], [
                f"{names[one]} and {names[other]} came to talk, and you weren't there. They hold it against you."]
    odds = make_peace.chance(simulation, one, other, standing(trust_of(simulation, other)))
    if T.roll(simulation, make_peace.KIND, f"hero:{name}", day) < odds:
        return [*_mended(simulation, one, other, day), moved(simulation, one, other, "mended", day, without(row, "try"))], [
            f"{names[one]} and {names[other]} talk it through with you there, and make their peace."]
    return [*make_peace.worse(simulation, one, other, day), failed(simulation, one, other, "worse", day),
            *(regard(simulation, npc, -TRUST, "peace_worse") for npc in (one, other))], [
            f"{names[one]} and {names[other]} part on worse terms than they came, and both blame you for it."]


# -- the day's part ---------------------------------------------------------------------------------------------------

def _held(simulation: Mapping[str, Any], attempt: Mapping[str, Any], one: str, other: str, day: int
          ) -> tuple[str, dict[str, Any]]:
    """What a go-between's plan for the same two does to the hero's days: (the turn, the attempt from here on)."""
    plan, held = plan_of(simulation, one, other), _s(attempt.get("held"))
    if plan and not attempt.get("meeting"):
        uid = _s(plan.get("id"))
        return ("", dict(attempt)) if uid == held else ("held", {**without(attempt, "held", "since"), "held": uid,
                                                                 "since": int(attempt.get("since") or day)})
    if not held:
        return "", dict(attempt)
    ended = next((_d(row) for row in _l(_d(_sections.undertakings_of(simulation)).get("ended"))
                  if _s(_d(row).get("id")) == held), {})
    if _d(_d(ended.get("end")).get("cause")).get("worse"):
        return "soured", {}
    waited = max(0, day - int(attempt.get("since") or day))
    return "runs", {**without(attempt, "held", "since"), "until": int(attempt.get("until") or day) + waited}


def as_of(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> dict[str, Any]:
    """The hero's attempt as it stands now: a go-between's plan that began or ended today counts already, before the
    day's part writes it down; {} where that ended it."""
    attempt = _d(row.get("try"))
    return _held(simulation, attempt, _s(attempt.get("for")), _s(attempt.get("to")), day)[1] if attempt else {}


def _over(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]] | None:
    """The end of an attempt nobody failed: one of the two is dead or lives elsewhere, or nothing stands between them.
    The hero hears that it is over, in the same words each time: why is what they may have no way to know."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.homes import left
    from app.apps.rpg.rules.undertakings.finding import person_name

    attempt = _d(row.get("try"))
    one, other = _s(attempt.get("for")), _s(attempt.get("to"))
    gone = any(not K.alive(simulation, npc) or left(simulation, npc, _s(home))
               for npc, home in _d(attempt.get("homes")).items())
    if not gone and stands(simulation, one, other):
        return None
    return [moved(simulation, one, other, "over", day, without(row, "try"))], [
        f"Nothing can come now of a talk between {person_name(simulation, one)} and {person_name(simulation, other)}."]


def _attempt_day(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.undertakings.finding import person_name

    attempt = _d(row.get("try"))
    one, other = _s(attempt.get("for")), _s(attempt.get("to"))
    if over := _over(simulation, row, day):
        return over
    turn, attempt = _held(simulation, attempt, one, other, day)
    if turn:
        kept = {"try": attempt} if attempt else {}
        return ([moved(simulation, one, other, turn, day, {**without(row, "try"), **kept})],
                [] if attempt else [f"{person_name(simulation, other)} is no longer ready to talk with "
                                    f"{person_name(simulation, one)}."])
    meeting = _d(attempt.get("meeting"))
    if meeting:
        if int(meeting.get("to") or 0) > day * DAY:
            return [], []
        goes_on = {**without(attempt, "meeting"), "until": day + DAYS}  # an hour nobody judged: it wasn't held
        return [moved(simulation, one, other, "goes_on", day, {**row, "try": goes_on})], []
    if attempt.get("held") or day <= int(attempt.get("until") or 0):
        return [], []
    return [failed(simulation, one, other, "lapsed", day)], [
        f"{person_name(simulation, other)} was ready to talk with {person_name(simulation, one)}, and no hour was "
        "named. Nothing came of it."]


def _said_day(simulation: Mapping[str, Any], name: str, row: Mapping[str, Any], day: int
              ) -> tuple[list[StateChange], list[str]]:
    """Whether what the hero passed on comes out, by the day after."""
    from app.apps.rpg.rules.undertakings.finding import person_name
    from app.apps.rpg.rules.undertakings.kinds import talk as T

    said = _d(row.get("said"))
    by, to, told = _s(said.get("by")), _s(said.get("to")), int(said.get("day") or 0)
    if not said or day <= told:
        return [], []
    out = T.roll(simulation, "words_passed_on", f"hero:{name}", told) < COMES_OUT
    change = moved(simulation, by, to, "came_out" if out else "forgotten", day, without(row, "said"))
    if not out:
        return [change], []
    return [change, regard(simulation, by, -SAID, "words_passed_on")], [
        f"It has come out that you told {person_name(simulation, to)} what {person_name(simulation, by)} said of them."]


def _pruned(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> dict[str, Any]:
    """The row without what counts no longer."""
    from app.apps.rpg.rules.social.telling import heard_by

    one, other = (_s(npc) for npc in _l(row.get("pair")))
    kept = dict(row)
    if "again" in kept and day >= int(kept.get("again") or 0):
        kept.pop("again")
    sided, still = _d(kept.get("sided")), stands(simulation, one, other)
    if sided and day - int(sided.get("day") or 0) >= AGAIN and not (
            set(_l(sided.get("over"))) & set(still) or "pair" in _l(sided.get("over")) and still):
        kept.pop("sided")
    if kept.get("passed"):
        told = {telling_id(heard) for heard in heard_by(simulation, B.HERO)}
        kept["passed"] = [name for name in _l(kept.get("passed")) if name in told]
    return {key: value for key, value in kept.items() if value}


def telling_id(row: Mapping[str, Any]) -> str:
    """One time the hero was told a thing, among all of them."""
    return f"{_s(row.get('id'))}@{int(row.get('day') or 0)}"


def day_of(simulation: Mapping[str, Any], day: int) -> tuple[list[StateChange], list[str]]:
    """The day's part, a pair at a time: what became of an attempt no hour ends, whether what the hero passed on comes
    out, and what counts no longer."""
    from app.apps.rpg.foundation.state.trial import Trial

    changes: list[StateChange] = []
    lines: list[str] = []
    trial = Trial(simulation)
    for name in rows(simulation):
        for part in (lambda now, row: _attempt_day(now, row, day) if row.get("try") else ([], []),
                     lambda now, row: _said_day(now, name, row, day)):  # noqa: B023 - called in this pass
            made, said = part(trial.now, rows(trial.now).get(name) or {})
            trial.fold(made)
            changes += made
            lines += said
        row = rows(trial.now).get(name) or {}
        kept = _pruned(trial.now, row, day) if row else {}
        if kept != row:
            one, other = (_s(npc) for npc in row["pair"])
            made = [moved(trial.now, one, other, "forgotten", day, kept)]
            trial.fold(made)
            changes += made
    return changes, lines


__all__ = ["AGAIN", "DAYS", "HOURS_MOST", "PEACE_WISHES", "SAID", "TRUST", "as_of", "day_of", "due", "failed", "hours",
           "known_pairs", "meetings_of", "moved", "pair_id", "plan_of", "quarrels", "regard", "row_of", "rows",
           "settle", "stands", "standing", "telling_id", "trying", "wish_between", "without"]

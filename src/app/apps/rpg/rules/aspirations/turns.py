"""Changing direction (docs/rpg/design/npc-lives.md, sections 6 and 8). Pure.

``failed`` reads a way that failed, which ``day.after_undertaking`` has just put into ``tried``: someone who set out to
stop them is held to it (a ``wronged`` trouble); two ways failed in 180 days, or none left at all, and they set it
aside (the cautious) or take a neighbour of it (the rest). ``events`` is the day's new directions from what happened
to someone: out of the cells, a death in the family, a falling-out with whoever runs their workplace, a quarrel that
ended unmended. Each is a chance in three, a new direction under the limits of section 5. ``rival_master`` is what
going to a teacher at odds with one's master costs, and ``word`` is the hero's word, encouraging or talking someone
out of what they want: code decides, by trust, character and whether it makes sense.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import AspirationLearned, AspirationMoved, StateChange
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import nature as N

CAUTIOUS = 4  # caution this high: set it aside rather than take another way
AGAIN_DAYS = 180  # a way refused this long ago may be asked again
SET_ASIDE_DAYS = 180
FAILED_MOST = 2  # ways failed within AGAIN_DAYS before they turn
NEW_IN = 3  # one chance in three that what happened turns them
AT_ODDS = -2  # a master this cool toward a teacher is at odds with them
LOYAL = 2  # a tie to the master this warm weighs against going
SEASON_DAYS = 90  # the hero's word, once a season for one person
WORD_MOVES = 40  # a bond this strong talks the careless out of it too
NEIGHBOURS = {"own_place": ("better_work", ""), "learn_trade": ("better_work",), "better_work": ("learn_trade",),
              "pass_it_on": (), "make_peace": (), "be_forgiven": (),
              "mastery": ("pass_it_on",)}
SORRY = 4  # warmth this high, and someone they wronged is a weight on them (step 5, be_forgiven)
ENCOURAGE, DISCOURAGE = "encouraged", "discouraged"


def _cautious(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.undertakings.bent import character_of

    return character_of(simulation, npc_id).trait("caution") >= CAUTIOUS


def recent(row: Mapping[str, Any], day: int) -> list[dict[str, Any]]:
    """The ways tried that still count: those of the last 180 days."""
    return [_d(one) for one in _l(row.get("tried")) if day - int(_d(one).get("day") or 0) < AGAIN_DAYS]


def _turned(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], kind: str, of: Mapping[str, Any],
            day: int, cause: Mapping[str, Any], *, key: str = "", settlement: str = "",
            pending: list[Any] | None = None) -> AspirationMoved:
    from app.apps.rpg.rules.aspirations.day import next_id

    return AspirationMoved(npc_id=npc_id, id=next_id(npc_id, row), wants=kind, of=dict(of),
                           because={**({"after": _s(row.get("id"))} if row.get("id") else {}),
                                    **({"key": key} if key else {})},
                           turn="changed" if row else "taken", cause=dict(cause), settlement=settlement,
                           replaces=A.room(simulation, npc_id, pending or ()) or "", keep_past=A.keep_past(simulation, npc_id),
                           day=day)


def neighbour(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int,
              cause: Mapping[str, Any]) -> list[StateChange]:
    """A neighbour of what they wanted, what it is of from today, or [] when there is none for them."""
    options = NEIGHBOURS.get(_s(row.get("wants")), ())
    if not options:
        return []
    kind = options[N.roll(simulation, "neighbour", f"{npc_id}|{_s(row.get('id'))}", day).randrange(len(options))]
    if not kind or (kind in ("own_place", "better_work") and N.keeps_counter(simulation, npc_id)):
        return []
    of = N.of_for(simulation, npc_id, kind, {}, day)
    return [_turned(simulation, npc_id, row, kind, of, day, cause)] if of else []


def _left(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int) -> bool:
    """Whether any way is left to the thing still missing (another teacher, place or go-between, or somebody in
    another town)."""
    from app.apps.rpg.rules.undertakings.choose import KINDS

    need, kind, about = A.next_need(simulation, npc_id, row)
    if not need or kind not in KINDS:
        return True  # nothing to start, or only time: that isn't impossible
    settlement = N.settlement_of(simulation, npc_id)
    if A.ways(simulation, npc_id, settlement, need, kind, about, row, KINDS[kind], day):
        return True
    from app.apps.rpg.rules.aspirations.further import others  # in another town, whatever the season

    return bool(others(simulation, npc_id, need, about, row, day, seasons=False))


def _spoiled_by(undertaking: Mapping[str, Any]) -> str:
    """Who they know set out to stop them: the hero seen spoiling a step."""
    did = _l(_d(undertaking.get("hero")).get("did"))
    return "hero" if any(_s(_d(one).get("move")) == "spoil" and _d(one).get("seen") for one in did) else ""


def failed(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], tried: Mapping[str, Any], day: int,
           undertaking: Mapping[str, Any] | None = None) -> list[StateChange]:
    """What a failed way turns into: ``row`` as it was, ``tried`` the way just put into it."""
    from app.apps.rpg.rules.aspirations.day import moved

    out: list[StateChange] = []
    if undertaking and _spoiled_by(undertaking):
        from app.apps.rpg.rules.undertakings.troubles import grudge

        out += grudge(simulation, undertaking, npc_id, why="spoiled", day=day, key=_s(undertaking.get("id")))
    after = {**row, "tried": [*_l(row.get("tried")), dict(tried)]}
    impossible = not _left(simulation, npc_id, after, day)
    mine = [one for one in recent(after, day) if int(one.get("day") or 0) > int(row.get("since") or -1)]  # its own
    if not impossible and len(mine) < FAILED_MOST:
        return out  # another way is open: the same aspiration, the other way
    cause = {"failed": "impossible" if impossible else "twice"}
    if _cautious(simulation, npc_id):
        if impossible:
            return [*out, moved(simulation, npc_id, row, day, state="given_up", turn="given_up", cause=cause)]
        return [*out, moved(simulation, npc_id, row, day, state="set_aside", turn="set_aside", cause=cause,
                            until=day + SET_ASIDE_DAYS)]
    turned = neighbour(simulation, npc_id, row, day, cause)
    if turned:
        return [*out, *turned]
    if impossible:
        return [*out, moved(simulation, npc_id, row, day, state="given_up", turn="given_up", cause=cause)]
    return [*out, moved(simulation, npc_id, row, day, state="set_aside", turn="set_aside", cause=cause,
                        until=day + SET_ASIDE_DAYS)]


def impossible(simulation: Mapping[str, Any], npc_id: str, row: Mapping[str, Any], day: int) -> list[StateChange]:
    """What became impossible without a way failing: the one they wanted peace with is dead."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.aspirations.day import moved

    if _s(row.get("wants")) not in ("make_peace", "be_forgiven") or K.alive(simulation, _s(_d(row.get("of")).get("with"))):
        return []
    return [moved(simulation, npc_id, row, day, state="given_up", turn="given_up", cause={"failed": "impossible"})]


# --- what happened to them -------------------------------------------------------------------------------------------


def _happened(simulation: Mapping[str, Any], day: int) -> list[tuple[str, str, str, dict[str, Any]]]:
    """(who, what happened, its key, what it turns them to) for the day: ``drawn`` draws again; otherwise the kind and
    its ``of``."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules import occupation
    from app.apps.rpg.rules.crime.others import held_now
    from app.apps.rpg.rules.undertakings.troubles import troubles

    found: list[tuple[str, str, str, dict[str, Any]]] = []
    before, now = held_now(simulation, day - 1), held_now(simulation, day)
    for npc in sorted(set(before) - set(now)):
        found.append((npc, "cells", f"cells:{day}", {"drawn": True}))
    for npc, grief in sorted(_d(K.family_of(simulation).get("grief")).items()):
        since = int(_d(grief).get("since") or -1)
        if since in (day - 1, day):
            found.append((_s(npc), "loss", f"grief:{since}", {"drawn": True}))
    for key, row in sorted(troubles(simulation).items()):
        if _s(row.get("kind")) != "quarrel":
            continue
        who, about = _s(row.get("who")), _s(row.get("about"))
        if _s(row.get("state")) == "open" and int(row.get("since") or -1) in (day - 1, day):
            work = occupation.work_of(simulation, who)
            if work is not None and about and work.for_ == about and about != who:
                found.append((who, "fell_out", f"{key}:fell_out", {"kind": "better_work", "of": {"way": "away_from", "from": about}}))
        settled = _d(row.get("settled"))
        if _s(settled.get("how")) == "lapsed" and int(settled.get("day") or -1) in (day - 1, day):
            found.append((who, "unmended", f"{key}:unmended", {"kind": "make_peace", "of": {"with": about}}))
    for key, row in sorted(troubles(simulation).items()):
        who, about = _s(row.get("who")), _s(row.get("about"))
        if (_s(row.get("kind")) == "wronged" and _s(row.get("state")) == "open" and K.is_person(simulation, about)
                and about != who and int(row.get("since") or -1) in (day - 1, day) and _sorry(simulation, about)):
            found.append((about, "wronged", f"{key}:wronged", {"kind": "be_forgiven", "of": {"with": who}}))
    return found


def _sorry(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.undertakings.bent import character_of

    return character_of(simulation, npc_id).trait("warmth") >= SORRY


def unforgiven(simulation: Mapping[str, Any], npc_id: str, other: str) -> bool:
    """Whether ``other`` still holds an open wrong against them."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    return any(_s(row.get("kind")) == "wronged" and _s(row.get("about")) == npc_id for row in open_of(simulation, other))


def _drawn(simulation: Mapping[str, Any], npc_id: str, key: str, now: str) -> str:
    kinds = [kind for kind in N.open_kinds(simulation, npc_id) if kind != now]
    if not kinds:
        return ""
    return N.roll(simulation, "again", f"{npc_id}|{key}").choices(kinds, weights=[N.WEIGHTS[k] for k in kinds])[0]


def events(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The new directions what happened to people today may give them (section 6, the last three rows)."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.settings import ambitions

    if not ambitions(simulation):
        return []
    out: list[StateChange] = []
    turned: set[str] = set()
    for npc_id, what, key, to in _happened(simulation, day):
        if npc_id in turned or not K.is_person(simulation, npc_id) or not K.alive(simulation, npc_id):
            continue
        if N.excluded(simulation, npc_id) or K.is_minor(simulation, npc_id) or N.paused(simulation, npc_id):
            continue
        row = N.row_of(simulation, npc_id)
        if _s(_d(row.get("because")).get("key")) == key:
            continue  # already turned by it
        settlement = N.settlement_of(simulation, npc_id)
        if not settlement or not A.due(simulation, npc_id, settlement, day) or A.room(simulation, npc_id, out) is None:
            continue
        if N.roll(simulation, "turn", f"{npc_id}|{key}").randrange(NEW_IN) != 0:
            continue
        kind = _drawn(simulation, npc_id, key, _s(row.get("wants"))) if to.get("drawn") else _s(to.get("kind"))
        if not kind or (kind == _s(row.get("wants")) and _s(row.get("state")) not in B.ENDED):
            continue
        if kind in ("own_place", "better_work") and N.keeps_counter(simulation, npc_id):
            continue
        of = N.of_for(simulation, npc_id, kind, to.get("of"), day)
        if not of:
            continue
        current = row or N.aspiration_of(simulation, npc_id)
        out.append(_turned(simulation, npc_id, current if current.get("id") else {}, kind, of, day, {"from": what},
                           key=key, settlement=settlement, pending=out))
        turned.add(npc_id)
    return out


# --- what it costs with others ---------------------------------------------------------------------------------------


def master_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Whom they work for, when it is someone else."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules import occupation

    work = occupation.work_of(simulation, npc_id)
    master = _s(getattr(work, "for_", "")) if work is not None else ""
    return master if K.is_person(simulation, master) and master != npc_id else ""


def rival_master(simulation: Mapping[str, Any], npc_id: str, teacher: str) -> str:
    """The master who is at odds with this teacher, or ''."""
    from app.apps.rpg.rules.social import ties

    master = master_of(simulation, npc_id)
    if not master or master == teacher or ties.warmth(simulation, master, teacher) > AT_ODDS:
        return ""
    return master


def goes_to_rival(simulation: Mapping[str, Any], npc_id: str, teacher: str) -> bool:
    """Whether they go to a teacher at odds with their master: the cautious who are close to the master don't."""
    from app.apps.rpg.rules.social import ties

    master = rival_master(simulation, npc_id, teacher)
    if not master:
        return True
    return not (_cautious(simulation, npc_id) and ties.warmth(simulation, npc_id, master) >= LOYAL)


def master_cools(simulation: Mapping[str, Any], pupil: str, teacher: str, day: int) -> list[StateChange]:
    """The master's side of the tie drops by one when the pupil goes to his rival after all (social life's)."""
    from app.apps.rpg.rules.social import ties

    master = rival_master(simulation, pupil, teacher)
    return ties.moved(simulation, master, pupil, -1, "went_to_rival", day) if master else []


# --- the hero's word -------------------------------------------------------------------------------------------------


def word(simulation: Mapping[str, Any], npc_id: str, how: str, day: int) -> tuple[str, list[StateChange]]:
    """The hero encourages someone in what they want, or talks them out of it: (how they take it, in plain words,
    and the changes). Only about one the hero knows of, from a hero they trust, once a season for one person."""
    from app.apps.rpg.rules.aspirations import lessons, view
    from app.apps.rpg.rules.aspirations.day import moved
    from app.apps.rpg.rules.dialogue.disposition import trust_met

    wish = view.known(simulation, npc_id)
    if not wish:
        return "", []
    told = view.told_row(simulation, npc_id)
    last = _d(told.get("word")).get("day")
    if last is not None and day - int(last) < SEASON_DAYS:
        return "they have heard what you think of it already", []
    if N.paused(simulation, npc_id):  # nothing in it changes, and it isn't counted as said
        return "their place in things leaves no room for it just now, and what you say changes nothing", []
    if trust_met(simulation, npc_id) < view.TRUSTED:
        return "they don't see that it is any of your business", []
    noted = AspirationLearned(npc_id=npc_id, aspiration_id=_s(wish.get("id")), how=how, day=day)
    row = N.row_of(simulation, npc_id)
    state = _s(wish.get("state"))
    if how == ENCOURAGE:
        if state == "set_aside" and row:
            return "they take heart and mean to try again", [
                moved(simulation, npc_id, row, day, state="pursued", turn="resumed", until=None,
                      cause={"hero": how}), noted]
        return "they are glad of it, and mean to keep at it", [noted]
    if state != "pursued":
        return "it is already set aside, and they leave it there", [noted]
    near = lessons.has_teacher(simulation, npc_id) and _s(wish.get("wants")) == "learn_trade"
    if near or not (_cautious(simulation, npc_id) or trust_met(simulation, npc_id) >= WORD_MOVES):
        return "they hear you out, but their mind is made up", [noted]
    if not row:  # an author's or their nature's: its row is written now, set aside
        of = N.of_for(simulation, npc_id, _s(wish.get("wants")), wish.get("of"), day)
        if not of or A.room(simulation, npc_id) is None:  # nothing for it to be of, or no room to keep it
            return "they hear you out, but their mind is made up", [noted]
        row = {**wish, "of": of}
    return "they agree to put it aside for now", [
        moved(simulation, npc_id, row, day, state="set_aside", turn="set_aside", until=day + SET_ASIDE_DAYS,
              cause={"hero": how}, replaces=A.room(simulation, npc_id) or ""), noted]


__all__ = ["AGAIN_DAYS", "DISCOURAGE", "ENCOURAGE", "NEIGHBOURS", "SEASON_DAYS", "events", "failed", "goes_to_rival",
           "impossible", "master_cools", "master_of", "neighbour", "recent", "rival_master", "word"]

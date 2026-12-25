"""Hiding (docs/rpg/design/stealth-and-intrigue.md, section 10). Pure.

``concealed`` is the one reading of whether nobody there knows of the hero: the ``hidden`` row of a place anybody may
be in, or the visit's own band where the hero may not be (``rules/crime/trespass``), which stays the one that holds
there. To hide is one ``sneak`` check, its band kept; whoever is awake there looks once at that band, and whoever
comes later looks once as they come (``arrivals``; ``trespass.staying`` for a visit). One who sees the hero ends it.
A hero found where they may be is asked what they are doing back there; where they may not be it is the trespass.
Whatever doesn't fit with staying hidden comes out of it first (``come_out``; session/turn/hidden.py).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, intrigue_book as B
from app.apps.rpg.foundation.state.changes import HeroFound, HeroHid, RegardChanged, StateChange, VisitChanged
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.intrigue import state as S

HIDE, OUT = "hide", "hide:out"
DIFFICULTY = 10
PEOPLE_MOST, PARTY_MOST = 4, 3
FOUND_TRUST = -2
BACK_THERE = "“What are you doing back there?”"
NOTHING_TO_HIDE_BEHIND = "There is nothing here to hide behind."
COME_OUT = "You come out of hiding."
HEARD_SOMETHING = "You make a sound, and lose your hiding place. Nobody sees who it was."
HIDDEN = "You are hidden. They have not seen you."
_ORDER = ("strong", "success", "cost", "failure")


@dataclass(frozen=True)
class Concealed:
    """Where the hero is hidden and how well; ``visit``: on a visit where they may not be, whose band this is."""

    place_id: str
    band: str
    visit: bool = False


@dataclass(frozen=True)
class Tried:
    """An attempt to hide: what it changes and says, and whether it was one at all (``refused``)."""

    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    rolls: tuple[dict[str, Any], ...] = ()
    refused: bool = False
    hidden: bool = False


def _place(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def _visit(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's visit to the place they stand in, where they may not be; {} for none."""
    from app.apps.rpg.rules.crime.trespass import visit

    current = visit(simulation)
    return current if current and _s(current.get("place_id")) == _place(simulation) else {}


def _know(simulation: Mapping[str, Any], current: Mapping[str, Any]) -> list[str]:
    """Who is awake here and has already seen the hero on this visit."""
    from app.apps.rpg.foundation.state import law_book as LB
    from app.apps.rpg.rules.crime.trespass import decided

    if not current:
        return []
    seen = decided(LB.act(L.state(simulation), _s(current.get("act_id"))))
    return [npc for npc in N.present(simulation).awake if npc in seen] if seen else []


def concealed(simulation: Mapping[str, Any]) -> Concealed | None:
    """Whether the hero is hidden where they stand, from everybody but their companions; never in a fight, nor in a
    law's hands."""
    if _d(_sections.combat_state_of(simulation)).get("active") is True or L.state(simulation).get("jail"):
        return None
    row = _d(S.part_of(simulation).get("hidden"))
    if row and _s(row.get("place_id")) == _place(simulation):
        return Concealed(_s(row.get("place_id")), _s(row.get("band")))
    current = _visit(simulation)
    if current.get("manner") != "hidden" or _know(simulation, current):
        return None
    return Concealed(_s(current.get("place_id")), _s(current.get("band")) or B.SUCCESS, visit=True)


def worth_hiding(simulation: Mapping[str, Any]) -> bool:
    """Whether a sneak aimed at nobody is one to hide: somebody awake is here, or the hero may not be."""
    return bool(N.present(simulation).awake) or bool(_visit(simulation))


def may_try(simulation: Mapping[str, Any]) -> bool:
    """Whether there is anything here to hide behind, and nobody here who already knows of the visit."""
    return bool(N.cover(simulation) or not N.present(simulation).awake) and not _know(simulation, _visit(simulation))


def better(one: str, other: str) -> str:
    """The better of two bands."""
    return min((one, other), key=lambda band: _ORDER.index(band) if band in _ORDER else len(_ORDER))


def difficulty(simulation: Mapping[str, Any], awake: Sequence[str]) -> int:
    """How hard it is to hide here now. The dark is the check's own term (``rolls.cover_terms``)."""
    return DIFFICULTY + min(PEOPLE_MOST, max(0, len(awake) - 1)) + min(PARTY_MOST, beside(simulation))


def beside(simulation: Mapping[str, Any]) -> int:
    """How many go with the hero, to be seen or heard: the party, and their animal (living-nature.md, 5.4)."""
    from app.apps.rpg.rules.nature.animals import at_side
    from app.apps.rpg.rules.routines import with_hero

    return len(with_hero(simulation)) + bool(at_side(simulation))


def _names(simulation: Mapping[str, Any], npc_ids: Sequence[str]) -> str:
    return N.named(L.world_of(simulation), npc_ids)


def _asked(simulation: Mapping[str, Any], npc_ids: Sequence[str], place_id: str) -> list[StateChange]:
    """Found where anybody may be: a little trust, once a day each, and a doubt for whoever has something going."""
    from app.apps.rpg.rules.undertakings.doubts import raised_by
    from app.apps.rpg.rules.undertakings.steps import live

    today = L.today(simulation)
    already = _d(S.part_of(simulation).get("found"))
    fresh = [npc for npc in npc_ids if already.get(npc) != today]
    out: list[StateChange] = [RegardChanged(npc_id=npc, name=_names(simulation, [npc]), delta=FOUND_TRUST,
                                            reason="found_hiding") for npc in fresh]
    for row in live(simulation).values():
        out += raised_by(row, fresh, "listened", f"found:{today}:{place_id}", today)
    return out


def found(simulation: Mapping[str, Any], by: Iterable[str]) -> list[StateChange]:
    """The hiding place gone, to whoever saw the hero at something worse (which has its own consequences)."""
    current = _visit(simulation)
    if current.get("manner") == "hidden":
        from app.apps.rpg.rules.crime.trespass import opened

        return [VisitChanged(visit=opened(simulation, current))]
    return [HeroFound(place_id=_place(simulation), by=list(by), reason="seen", day=L.today(simulation))]


def _seen(simulation: Mapping[str, Any], npc_ids: Sequence[str], *, turn: int, came: bool = False
          ) -> tuple[list[StateChange], list[str]]:
    """What those who saw the hero hiding make of it: on a visit, the trespass; elsewhere, a question."""
    from app.apps.rpg.foundation.state.changes import ActNoticed
    from app.apps.rpg.rules.crime.trespass import found_by, opened

    changes: list[StateChange] = []
    lines: list[str] = []
    current = _visit(simulation)
    if current:
        now = opened(simulation, current)
        changes.append(VisitChanged(visit=now))
        noticed, said = found_by(simulation, now, npc_ids, minute=L.now(simulation), turn=turn, coming=False)
        changes += noticed
        lines += said
        decided = {change.npc_id for change in noticed if isinstance(change, ActNoticed)}
        npc_ids = [npc for npc in npc_ids if npc not in decided]  # one who believes the coat only wonders
    if npc_ids:
        place = _place(simulation)
        changes += [*_asked(simulation, npc_ids, place),
                    HeroFound(place_id=place, by=list(npc_ids), reason="seen", day=L.today(simulation))]
        sees = "come in and see" if came and len(npc_ids) > 1 else "comes in and sees" if came else (
            "see" if len(npc_ids) > 1 else "sees")
        lines.append(f"{_names(simulation, npc_ids)} {sees} you: {BACK_THERE}")
    return changes, lines


def hide(simulation: Mapping[str, Any], *, turn_key: str, turn: int = 0, minute: int | None = None, band: str = "",
         but: Sequence[str] = ()) -> Tried:
    """The hero hides where they stand. ``band``: one already rolled (a leg of following) is kept, with no check of
    its own; ``minute``: when they do, where that is later than the clock (the end of a journey); ``but``: those whose
    look at the hero is already decided (the one followed there)."""
    from app.apps.rpg.rules.checks import check

    if concealed(simulation) is not None:
        return Tried(lines=["You are already hidden."], refused=True)
    current = _visit(simulation)
    if know := _know(simulation, current):
        return Tried(lines=[f"{_names(simulation, know)} {'know' if len(know) > 1 else 'knows'} you are here."],
                     refused=True)
    awake = N.present(simulation).awake
    if awake and not N.cover(simulation):
        return Tried(lines=[f"{NOTHING_TO_HIDE_BEHIND[:-1]} while "
                            f"{'people are' if len(awake) > 1 else _names(simulation, awake) + ' is'} looking."], refused=True)
    changes: list[StateChange] = []
    lines: list[str] = []
    rolls: tuple[dict[str, Any], ...] = ()
    minutes = 0
    if not band:
        rolled = check(simulation, "sneak", "", turn_key=turn_key, difficulty=difficulty(simulation, awake),
                       second_chance=True, quick_work=True)
        band, rolls, minutes = rolled.band, tuple(rolled.rolls), rolled.minutes
        changes += [change for change in rolled.changes if not isinstance(change, RegardChanged)]
        lines += [*rolled.lines[:1], *rolled.lines[2:]]  # this rule says what it came to
    saw = N.notices(simulation, N.Present(awake=tuple(npc for npc in awake if npc not in but)), band=band, kind="hide",
                    turn_key=turn_key, law_id="")
    if saw:
        more, said = _seen(simulation, saw, turn=turn)
        return Tried([*changes, *more], [*lines, *said], minutes, rolls)
    if band not in N.DONE_BANDS:
        return Tried(changes, [*lines, "You find nowhere here that hides you well enough."], minutes, rolls)
    since = (L.now(simulation) if minute is None else minute)
    changes.append(VisitChanged(visit={**current, "manner": "hidden", "band": band}) if current else
                   HeroHid(place_id=_place(simulation), band=band, minute=since))  # type: ignore[arg-type]
    return Tried(changes, [*lines, HIDDEN if awake else "You are hidden."], minutes, rolls, hidden=True)


def given_away(simulation: Mapping[str, Any], *, turn_key: str, turn: int = 0
               ) -> tuple[list[StateChange], list[str], list[str]]:
    """The hero makes a sound where they listen (section 12): the hiding place is gone, and whoever is awake looks once
    their way. What it changes and says, and who saw who it was; nobody, and they heard something and no more."""
    held = concealed(simulation)
    if held is None:
        return [], [], []
    saw = N.notices(simulation, N.Present(awake=tuple(N.present(simulation).awake)), band="cost", kind="heard",
                    turn_key=turn_key, law_id="")
    if saw:
        return *_seen(simulation, saw, turn=turn), saw
    gone = found(simulation, ()) if held.visit else [
        HeroFound(place_id=held.place_id, reason="heard", day=L.today(simulation))]
    return gone, [HEARD_SOMETHING], []


def struck(simulation: Mapping[str, Any]) -> list[StateChange]:
    """The hero strikes from hiding: the fight's own changes end it, for one over at its first blow."""
    held = concealed(simulation)
    if held is None:
        return []
    if not held.visit:
        return [HeroFound(place_id=held.place_id, reason="struck", day=L.today(simulation))]
    from app.apps.rpg.rules.crime.trespass import opened

    return [VisitChanged(visit=opened(simulation, _visit(simulation)))]


def come_out(simulation: Mapping[str, Any], *, turn: int = 0) -> tuple[list[StateChange], list[str]]:
    """The hero comes out of hiding: nobody minds where they may be; on a visit, whoever is there sees them."""
    held = concealed(simulation)
    if held is None:
        return [], []
    if not held.visit:
        return [HeroFound(place_id=held.place_id, reason="came_out", day=L.today(simulation))], [COME_OUT]
    from app.apps.rpg.rules.crime.trespass import found_by, opened

    now = opened(simulation, _visit(simulation))
    noticed, said = found_by(simulation, now, N.present(simulation).awake, minute=L.now(simulation), turn=turn,
                             coming=False)
    return [VisitChanged(visit=now), *noticed], [COME_OUT, *said]


def arrivals(simulation: Mapping[str, Any], *, before: int, after: int) -> tuple[list[StateChange], list[str]]:
    """The tick's part: whoever came while the hero hid where they may be looks once, at the band they hid at. On a
    visit it is ``trespass.staying``'s. What it costs with one who takes the hero for another is that look's."""
    row = _d(S.part_of(simulation).get("hidden"))
    held = concealed(simulation) if row else None
    if held is None or held.visit:
        return [], []
    since = int(row.get("since") or 0)
    if after <= since:
        return [], []
    came = N.arrived(simulation, held.place_id, before=max(before, since), after=after)
    saw = N.notices(simulation, N.Present(awake=tuple(came)), band=held.band, kind="hide",
                    turn_key=f"{held.place_id}:{after}", law_id="") if came else []
    if not saw:
        return [], []
    from app.apps.rpg.rules.intrigue.as_seen import as_seen, read

    changes, lines = _seen(simulation, saw, turn=0, came=True)
    return as_seen(simulation, changes, read(simulation)), lines


def ends(simulation: Mapping[str, Any]) -> list[StateChange]:
    """Hidden no longer: the hero is somewhere else, in a fight, or in a law's hands (the turn's step, beside
    ``guise.ends``)."""
    row = _d(S.part_of(simulation).get("hidden"))
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    out: list[StateChange] = []
    if row and (fighting or L.state(simulation).get("jail") or _s(row.get("place_id")) != _place(simulation)):
        out.append(HeroFound(place_id=_s(row.get("place_id")), reason="struck" if fighting else "left",
                             day=L.today(simulation)))
    current = _visit(simulation) if fighting else {}
    if current.get("manner") == "hidden":
        from app.apps.rpg.rules.crime.trespass import opened

        out.append(VisitChanged(visit=opened(simulation, current)))
    return out


__all__ = ["BACK_THERE", "COME_OUT", "Concealed", "HIDDEN", "HIDE", "NOTHING_TO_HIDE_BEHIND", "OUT", "Tried", "arrivals",
           "better", "come_out", "concealed", "difficulty", "ends", "found", "given_away", "hide", "may_try", "struck", "worth_hiding"]

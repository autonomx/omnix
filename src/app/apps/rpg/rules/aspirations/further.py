"""A wish from one day to the next (docs/rpg/design/life-stories-next.md, section 3). Pure.

A need nobody at home has answered for ``FOUND_DAYS`` days is a step, *found nobody*, and then the word goes out:
somebody elsewhere who has the other half of it is asked (``others``), a note on the wish and no plan. ``ANSWER_DAYS``
later they answer by the rules anybody is asked by (``arranged.willing``). A trouble of their own comes first
(``undertakings/waiting.waits``): neither the asking nor the answer happens while it does, and that is a step too.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship as K
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.foundation.state.trial import Trial
from app.apps.rpg.rules.aspirations import arranged as R
from app.apps.rpg.rules.aspirations import kinds as A
from app.apps.rpg.rules.aspirations import lessons as L
from app.apps.rpg.rules.aspirations import nature as N
from app.apps.rpg.rules.aspirations import trades as T
from app.apps.rpg.rules.aspirations import travel
from app.apps.rpg.rules.aspirations.turns import goes_to_rival
from app.apps.rpg.rules.aspirations.wish_steps import last_step, refused, settled, stepped
from app.apps.rpg.foundation.state.bond import own_trust as trust_of
from app.apps.rpg.foundation.state.aspirations_book import lessons
from app.apps.rpg.rules.health.sick import unwell
from app.apps.rpg.rules.settings import ambitions
from app.apps.rpg.rules.undertakings.waiting import waits

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest

FOUND_DAYS = 30  # without anybody to answer it, and between one asked and the next
ANSWER_DAYS = 3
SPOKEN_FOR = 30  # trust at which the hero's word stands in for knowing the pupil
ELSEWHERE = ("teacher", "pupil")  # what somebody in another town can answer; nobody moves home for it
NAMED, CARRIED = "named", "carried"  # the hero told them whom to ask, or asked for them
LOOKED = ("found_nobody", "refused", "broken_off", "agreed", "halfway")


def sides(npc_id: str, other: str, need: str) -> tuple[str, str]:
    """(teacher, pupil) when ``npc_id`` needs one or the other."""
    return (other, npc_id) if need == "teacher" else (npc_id, other)


def others(simulation: Mapping[str, Any], npc_id: str, need: str, about: str, wish: Mapping[str, Any], day: int, *,
           seasons: bool = True, never: Collection[str] | None = None, ill: Collection[str] = (),
           towns: Nearest | None = None) -> list[str]:
    """Who in other towns has the other half of it and is near enough, the shortest way first, then by id."""
    from app.apps.rpg.rules.undertakings.people import never_picked, residents

    if need not in ELSEWHERE:
        return []
    if never is None:
        never = never_picked(simulation, lawless=False)
    here, tried, found = N.settlement_of(simulation, npc_id, towns), A.tried_with(wish, day), []
    for settlement, people in residents(simulation, towns).items():
        for other in people if settlement != here else ():
            if (need, other) in tried or other in never or other in ill:
                continue
            teacher, pupil = sides(npc_id, other, need)
            if not T.able(simulation, teacher, about) or not T.room(simulation, pupil, about):
                continue
            if need == "teacher" and not goes_to_rival(simulation, npc_id, other):
                continue
            if not R.willing(simulation, teacher, pupil, about, asked=other, never=never):
                continue
            way = travel.fits(simulation, teacher, pupil, day, seasons=seasons)
            if way is not None:
                found.append((way.there, other))
    return [other for _, other in sorted(found)]


def _age(simulation: Mapping[str, Any], wish: Mapping[str, Any], day: int) -> int:
    """The days this need has waited: from the day the wish began, or from its last step or try."""
    since = [int(_d(_sections.aspirations_of(simulation)).get(B.FROM) or 0), int(wish.get("since") or 0)]
    since += [int(_d(one).get("day") or 0) for one in _l(wish.get("steps")) if _s(_d(one).get("how")) != "held_up"]
    since += [int(_d(one).get("day") or 0) for one in _l(wish.get("tried"))]
    return day - max(since)


def asked_now(simulation: Mapping[str, Any]) -> set[str]:
    """Everyone with an asking under way, on either side of it; one that stands still holds nobody."""
    return {npc for npc_id, asking in _askings(simulation) for npc in (npc_id, _s(asking.get("with")))}


def _askings(simulation: Mapping[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """(who asks, the asking) of the living whose wish is pursued and not paused."""
    rows = ((_s(npc_id), _d(row)) for npc_id, row in
            sorted(_d(_d(_sections.aspirations_of(simulation)).get(B.PEOPLE)).items()))
    return [(npc_id, _d(row["asking"])) for npc_id, row in rows
            if _s(_d(row.get("asking")).get("with")) and _s(row.get("state")) == "pursued" and "paused" not in row
            and K.alive(simulation, npc_id)]


def answered(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], other: str, need: str, about: str,
             day: int, *, hero: str = "", known: bool = False) -> tuple[bool, list[StateChange]]:
    """(whether they said yes, the changes): lessons agreed, or a refusal, for one no hour fits any more too."""
    teacher, pupil = sides(npc_id, other, need)
    step = {"with": other, "need": need, "about": about, "hero": hero}
    if R.willing(simulation, teacher, pupil, about, asked=other, known=known):
        why, changes = R.arranged(simulation, teacher=teacher, pupil=pupil, trade=about, day=day,
                                  lesson_id=f"lesson:{day}:{npc_id}", hero=hero)
        if not why:
            return True, changes
        step["why"] = why
    return False, refused(simulation, npc_id, wish, day, step)


def asks(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], other: str, need: str, about: str,
         day: int, *, hero: str = "") -> list[StateChange]:
    """The asking noted, with the day of the answer. ``hero`` is what the hero did for it: ``NAMED`` or ``CARRIED``."""
    return stepped(simulation, npc_id, wish, day, "asked", {"with": other, "need": need, "about": about,
                                                            "due": day + ANSWER_DAYS, "hero": hero})


def can_ask(simulation: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], other: str, need: str, about: str,
            day: int) -> str:
    """Why this person can't be asked for it, '' when they can: ``gone``, ``tried``, ``unable`` in the trade,
    ``taught`` by another already, ``rival`` of the pupil's master, ``far``: no hour for the way there and back."""
    from app.apps.rpg.rules.occupation import free_hours
    from app.apps.rpg.rules.undertakings.people import never_picked

    if need not in ELSEWHERE or not K.alive(simulation, other) or other in never_picked(simulation, lawless=False):
        return "gone"
    if (need, other) in A.tried_with(wish, day):
        return "tried"
    teacher, pupil = sides(npc_id, other, need)
    if not T.able(simulation, teacher, about) or not T.room(simulation, pupil, about) or (
            T.able(simulation, pupil, about) and not T.master(simulation, teacher, about)):
        return "unable"
    if L.has_teacher(simulation, pupil):
        return "taught"
    if need == "teacher" and not goes_to_rival(simulation, npc_id, other):
        return "rival"
    if N.settlement_of(simulation, npc_id) == N.settlement_of(simulation, other):
        return "" if set(free_hours(simulation, teacher)) & set(free_hours(simulation, pupil)) else "far"
    return "" if travel.fits(simulation, teacher, pupil, day) else "far"


class _Pass:
    """One day's pass, with what doesn't change in it read once."""

    def __init__(self, simulation: Mapping[str, Any], day: int, towns: Nearest | None = None) -> None:
        from app.apps.rpg.rules.undertakings.people import never_picked

        self.day, self.towns = day, towns
        self.never = never_picked(simulation, lawless=False)
        self.lawless_never = never_picked(simulation, lawless=True)
        self.ill = unwell(simulation, day)
        live = _d(_d(_sections.undertakings_of(simulation)).get("live"))
        self.under_way = {_s(_d(_d(row).get("why")).get("aspiration")) for row in live.values()} - {""}

    def trouble(self, now: Mapping[str, Any], npc_id: str) -> str:
        return waits(now, npc_id, self.day, ill=self.ill, lawless_never=self.lawless_never)

    def held(self, now: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], trouble: str) -> list[StateChange]:
        """Held up by it, once for each trouble; written for one the hero has met or whose wish is written already."""
        if trouble in _l(wish.get("held")) or not (wish.get("kept") or A.met(now, npc_id)):
            return []
        return stepped(now, npc_id, wish, self.day, "held_up", {"trouble": trouble})

    def answer(self, now: Mapping[str, Any], npc_id: str, wish: Mapping[str, Any], wanted: tuple[str, str]
               ) -> list[StateChange]:
        """An asking under way: its answer when it is due."""
        asking, day = _d(wish.get("asking")), self.day
        other, need, about = (_s(asking.get(key)) for key in ("with", "need", "about"))
        nothing = stepped(now, npc_id, wish, day, "asked", {})
        if (need, about) != wanted or not K.alive(now, other):
            return nothing
        due = int(asking.get("due") or 0)
        if day < due:
            return []
        trouble = self.trouble(now, npc_id)
        if trouble:
            return self.held(now, npc_id, wish, trouble)
        if {npc_id, other} & (self.ill | self.never) or len(lessons(now)) >= B.LESSONS_MOST:
            return nothing if day - due >= FOUND_DAYS else []
        hero = _s(asking.get("hero"))
        return answered(now, npc_id, wish, other, need, about, day, hero=hero,
                        known=hero == CARRIED and trust_of(now, other) >= SPOKEN_FOR)[1]

    def withdrawn(self, now: Mapping[str, Any]) -> list[StateChange]:
        """The askings of those who do nothing for a wish now, laid up or with other things to do (``never_picked``),
        given up ``FOUND_DAYS`` after the answer was due: whoever was asked is free for others again."""
        return [change for npc_id, asking in _askings(now)
                if npc_id in self.never | self.ill and self.day - int(asking.get("due") or 0) >= FOUND_DAYS
                for change in stepped(now, npc_id, N.row_of(now, npc_id), self.day, "asked", {})]

    def step(self, now: Mapping[str, Any], npc_id: str, settlement: str) -> list[StateChange]:
        from app.apps.rpg.rules.undertakings.choose import KINDS

        if npc_id in self.never or npc_id in self.ill:
            return []
        wish, day = settled(now, npc_id, self.day, self.never, self.towns), self.day
        if not wish or _s(wish.get("state")) != "pursued" or _s(wish.get("id")) in self.under_way or N.paused(now, npc_id):
            return []
        need, kind, about = A.next_need(now, npc_id, wish)
        if _d(wish.get("asking")):
            return self.answer(now, npc_id, wish, (need, about))
        if not need or not (need in ELSEWHERE or A.met(now, npc_id)):
            return []
        home = bool(A.ways(now, npc_id, settlement, need, kind, about, wish, KINDS[kind], day, self.towns))
        found = f"{need}:{about}" in _l(wish.get("found"))
        named = _s(_d(wish.get("named")).get("with"))
        if named and can_ask(now, npc_id, wish, named, need, about, day):
            return stepped(now, npc_id, wish, day, "asked", {})  # whoever the hero named can't be asked any more
        if not home and not found and not named and _age(now, wish, day) >= FOUND_DAYS:
            return stepped(now, npc_id, wish, day, "found_nobody", {"need": need, "about": about})
        far = (others(now, npc_id, need, about, wish, day, never=self.never, ill=self.ill, towns=self.towns)
               if found and not home else [])
        if not (home or named or far):
            return []
        trouble = self.trouble(now, npc_id)
        if trouble:
            return self.held(now, npc_id, wish, trouble)
        taken = asked_now(now)
        if len(lessons(now)) >= B.LESSONS_MOST or npc_id in taken:
            return []  # while no more lessons fit, nobody is asked
        if named:
            return [] if named in taken else asks(now, npc_id, wish, named, need, about, day, hero=NAMED)
        last = last_step(wish, *LOOKED)
        wait = 1 if _s(last.get("how")) == "found_nobody" else FOUND_DAYS
        if home or last and day - int(last.get("day") or 0) < wait:
            return []  # at home a plan of theirs asks
        other = next((one for one in far if one not in taken), "")
        return asks(now, npc_id, wish, other, need, about, day) if other else []


def steps_day(simulation: Mapping[str, Any], day: int, towns: Nearest | None = None) -> list[StateChange]:
    """Today's steps of everybody's wishes that no plan is at."""
    from app.apps.rpg.rules.undertakings.people import residents

    if not ambitions(simulation):
        return []
    today, trial = _Pass(simulation, day, towns), Trial(simulation)
    out: list[StateChange] = today.withdrawn(simulation)
    trial.fold(out)
    for settlement, people in residents(simulation, towns).items():
        for npc_id in people:
            changes = today.step(trial.now, npc_id, settlement)
            trial.fold(changes)
            out += changes
    return out


__all__ = ["ANSWER_DAYS", "CARRIED", "ELSEWHERE", "FOUND_DAYS", "NAMED", "SPOKEN_FOR", "answered", "asked_now", "asks",
           "can_ask", "others", "sides", "steps_day"]

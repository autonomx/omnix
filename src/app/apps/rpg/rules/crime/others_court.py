"""Other people before a court (docs/rpg/design/stealth-and-intrigue.md, section 13). Pure.

Where a law has a court, somebody its watch has taken for an act of their own (``others.py``) is heard on the third day
after, by the table of the hero's own hearing (``court.py``) over the evidence the watch has, with a plain defence that
the seed decides. The day's tick after it reads the finding: not proved, they go home; the lesser part, half their days;
proved, all of them.

A hero who saw the act, and is where the court sits on that day with their own face, may speak: against them, which is
the truth and 2 points more; or for them, which is a lie, and 2 points less when the court believes it. A lie it doesn't
believe is ``perjury`` at once.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import OtherDoerMoved, StateChange
from app.apps.rpg.rules.crime import court as C
from app.apps.rpg.rules.crime import law as L

DAY = L.MINUTES_PER_DAY
WAIT = 3  # days from the cells to the hearing
WORTH = 2  # what the hero's word counts for
DIFFICULTY = 13
HINT = 1  # a face seen at a step before it, or the hero's word to the watch
SPEAK_FOR, SPEAK_AGAINST = "speak_for", "speak_against"


def heard_on(simulation: Mapping[str, Any], act: Mapping[str, Any], day: int) -> int:
    """The day somebody taken on ``day`` for ``act`` is heard; 0 where the law has no court that can sit."""
    court = C.sits(simulation, _s(act.get("law_id")), near=_s(act.get("place_id")))
    return day + WAIT if court else 0


def _waiting(simulation: Mapping[str, Any]) -> list[tuple[dict[str, Any], str, dict[str, Any]]]:
    """(act, person, their row) of everybody held whose hearing hasn't been read yet."""
    from app.apps.rpg.rules.crime.others import acts

    return [(row, npc, _d(doer)) for row in acts(simulation).values() for npc, doer in _d(row.get("doers")).items()
            if _s(_d(doer).get("state")) == "held" and _d(doer).get("hearing") and not _d(doer).get("found")]


def against(simulation: Mapping[str, Any], act: Mapping[str, Any], npc: str) -> int:
    """The points against them before anybody speaks: the hero's table over the watch's evidence."""
    from app.apps.rpg.rules.dialogue.asks import gone

    pieces = [piece for piece in map(_d, _l(act.get("evidence"))) if piece.get("found") and npc in _d(piece.get("points"))]
    kinds = {_s(piece.get("kind")) for piece in pieces}
    in_the_act = any(_s(_d(seen).get("decision")) == "arrest" for seen in _l(act.get("seen"))) or (
        "told" in kinds and _d(_d(act.get("doers")).get(npc)).get("since") == act.get("day"))  # the watch lay in wait
    saw = {_s(piece.get("source")) for piece in pieces if _s(piece.get("kind")) == "witness"}
    return ((C.CAUGHT if in_the_act else 0) + (C.GOODS if "tool" in kinds else 0)
            + C.tier(len([one for one in saw if not gone(simulation, one)]))
            + (HINT if kinds & {"seen_before", "told"} and not in_the_act else 0))


def _defence(simulation: Mapping[str, Any], act: Mapping[str, Any], npc: str, day: int) -> int:
    """What their own plain words do to the points: a d20 at 13, by the bands of a speech."""
    from app.apps.rpg.rules.checks import band_of
    from app.apps.rpg.rules.crime.court_moves import OFF

    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    natural = rng_for(seed, day, "court:defence", stable_sub_index(f"{_s(act.get('id'))}:{npc}")).randrange(20) + 1
    return OFF.get(band_of(natural - DIFFICULTY, natural), 0)


def findings(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The day's tick: what the court found for everybody whose hearing is over."""
    from app.apps.rpg.rules.crime.others import stay_days

    out: list[StateChange] = []
    for act, npc, doer in _waiting(simulation):
        if day <= int(doer["hearing"]):
            continue
        act_id, until, place = _s(act.get("id")), int(doer.get("until") or 0), _s(doer.get("place_id"))
        if C.sits(simulation, _s(act.get("law_id")), near=_s(act.get("place_id"))) is None:
            found = C.PROVED  # nobody to hear them after all: their days, as without a court
        else:
            points = max(0, against(simulation, act, npc) + _defence(simulation, act, npc, day)
                         + {"for": -WORTH, "against": WORTH}.get(_s(doer.get("spoke")), 0))
            found = C.ACQUITTED if points <= 1 else C.LESSER if points == 2 else C.PROVED
        if found == C.ACQUITTED:
            out.append(OtherDoerMoved(act_id=act_id, npc_id=npc, state="acquitted", found="acquitted", day=day))
            continue
        if found == C.LESSER:
            until = max(day, until - stay_days(_s(act.get("kind"))) // 2)
        out.append(OtherDoerMoved(act_id=act_id, npc_id=npc, state="held", place_id=place, until=until,
                                  day=int(doer.get("since") or 0), hearing=int(doer["hearing"]), found=found,  # type: ignore[arg-type]
                                  spoke=doer.get("spoke") or ""))
    return out


def _sitting(simulation: Mapping[str, Any], minute: int) -> list[tuple[dict[str, Any], str, dict[str, Any], C.Court]]:
    """Whose hearing is going on at ``minute``, with its court."""
    if not C.HOUR <= minute % DAY < C.HOUR + C.SITS:
        return []
    out = []
    for act, npc, doer in _waiting(simulation):
        court = C.sits(simulation, _s(act.get("law_id")), near=_s(act.get("place_id"))) \
            if int(doer["hearing"]) == minute // DAY else None
        if court:
            out.append((act, npc, doer, court))
    return out


def attending(simulation: Mapping[str, Any], minute: int) -> dict[str, str]:
    """Who is where a court sits at ``minute`` for somebody else's hearing: the judge and whom it hears."""
    return {who: court.place_id for _, npc, _, court in _sitting(simulation, minute) for who in (court.judge_id, npc)}


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The hero's word at a hearing here now, about somebody they saw do it; nobody is heard who hides who they are."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.state import worn

    here = routines.hero_location(simulation)
    out: list[tuple[str, str]] = []
    for act, npc, doer, court in _sitting(simulation, L.now(simulation)):
        if not act.get("hero_saw") or doer.get("spoke") or court.place_id != here or worn(simulation):
            continue
        name, key = C.person(simulation, npc), f"{_s(act.get('id'))}|{npc}"
        out += [(f"{SPEAK_AGAINST}:{key}", f"Tell the court what you saw {name} do"),
                (f"{SPEAK_FOR}:{key}", f"Lie to the court for {name}")]
    return out


def speak(simulation: Mapping[str, Any], choice: str, *, turn_key: str
          ) -> tuple[list[StateChange], list[str], tuple[dict[str, Any], ...]]:
    """One of ``choices``: (its changes, what is told, its rolls)."""
    from app.apps.rpg.rules.checks import check
    from app.apps.rpg.rules.crime import perjury
    from app.apps.rpg.rules.crime.court_moves import STRICT
    from app.apps.rpg.rules.crime.others import acts

    side, _, key = choice.partition(":")
    act_id, _, npc = key.rpartition("|")
    act = acts(simulation)[act_id]
    doer, name = _d(_d(act.get("doers")).get(npc)), C.person(simulation, npc)
    law_id = _s(act.get("law_id"))

    def spoke(how: str) -> OtherDoerMoved:
        return OtherDoerMoved(act_id=act_id, npc_id=npc, state="held", place_id=_s(doer.get("place_id")),
                              until=int(doer.get("until") or 0), day=int(doer.get("since") or 0),
                              hearing=int(doer.get("hearing") or 0), spoke=how)  # type: ignore[arg-type]

    if side == SPEAK_AGAINST:
        return [spoke("against")], [f"You tell the court what you saw {name} do. It weighs heavily."], ()
    tried = check(simulation, "deceive", turn_key=turn_key,
                  difficulty=DIFFICULTY + STRICT.get(L.strictness(L.world_of(simulation), law_id), 0), bare=True)
    if tried.band == "failure":
        return ([*tried.changes, spoke("nothing"), *perjury.offence(simulation, law_id, f"{act_id}:{npc}")],
                [*tried.lines, "The court knows it for a lie: that is perjury."], tried.rolls)
    won = tried.band in {"strong", "success"}
    return ([*tried.changes, spoke("for" if won else "nothing")],
            [*tried.lines, f"The court believes what you say for {name}." if won else
             f"The court hears you out, and thinks no differently of {name}."], tried.rolls)


__all__ = ["DIFFICULTY", "SPEAK_AGAINST", "SPEAK_FOR", "WAIT", "WORTH", "against", "attending", "choices", "findings",
           "heard_on", "speak"]

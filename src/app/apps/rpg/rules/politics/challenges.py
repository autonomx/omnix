"""Challenges to the centre (politics.md, section 12; Q-349, Q-362). Pure.

A polity whose legitimacy is below 25 rolls once at the world week's end (``politics:challenge``, keyed by the week
and the polity): 10% at 24 rising to 40% at 0, times the Politics setting (Calm: never). The first of its kit's
challenges whose condition holds is the one that comes:

- **``uprising``** (all but corporate): unrest running in its ground and a bloc of the commons (the strongest not the
  ruler's own) above 30. Success: the ruler removed, that bloc's candidate holding. Failure: the bloc's influence −10.
- **``coup``** (all): a bloc above 40, not the ruler's, whose stances are far from the ruler's (4 points or more).
  Success: its candidate holds the office (``seized``). Failure: its influence halved.
- **``no_confidence``** (corporate, civic, republic): the strongest bloc not the ruler's. Success: the ruler's office
  vacated, succession choosing from the seats and blocs. Failure: the backers' influence −10.

- **``schism``** (theocratic, sect; belief-and-culture.md, 10.3): a polity keeping a creed, a bloc not the ruler's
  above 30 with a living member at home in its ground (``rules/politics/schism.py``). Success: that member's settlement
  breaks away under a runtime polity keeping a runtime creed, with the schism's record. Failure: the bloc's influence
  −10.

Success is a second draw from the same roll: 30% plus half the backing bloc's influence, in points. After a coup or
an uprising the old ruler's bloc's influence is halved. ``claimant`` and ``rebellion`` come with war (steps 7 and 8),
as do the captured plotters and the old ruler's fate.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ChallengeResolved, StateChange
from app.apps.rpg.rules.politics import legitimacy as G
from app.apps.rpg.rules.politics import schism as Sch
from app.apps.rpg.rules.politics import state as S
from app.apps.rpg.rules.politics.succession import alive

BELOW = 25
KINDS = ("uprising", "coup", "no_confidence", "schism")  # the ones politics and belief bring
LEGITIMACY_AFTER = {"uprising": 40, "coup": 30, "no_confidence": 45}


def _int(value: Any, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def chance_k(legitimacy: int, scale: int) -> int:
    """The week's chance in thousandths: 100 at 24 to 400 at 0, times the setting's amount in hundredths."""
    if legitimacy >= BELOW or scale <= 0:
        return 0
    return (100 + (BELOW - 1 - max(0, legitimacy)) * 300 // (BELOW - 1)) * scale // 100


def _ruler_office(row: Mapping[str, Any]) -> str:
    offices = _d(row.get("offices"))
    for kind in ("ruler", "chair"):
        found = next((oid for oid, office in sorted(offices.items()) if _s(_d(office).get("kind")) == kind
                      and _s(_d(office).get("holder"))), "")
        if found:
            return found
    return ""


def _ruler_bloc(row: Mapping[str, Any], holder: str, office_id: str) -> str:
    blocs = _d(row.get("blocs"))
    named = _s(_d(_d(row.get("offices")).get(office_id)).get("bloc"))
    if named in blocs:
        return named
    return next((bid for bid, bloc in sorted(blocs.items()) if holder in {_s(n) for n in _l(_d(bloc).get("members"))}),
                "")


def _distance(simulation: Mapping[str, Any], bloc: Mapping[str, Any], person: str) -> int:
    stances = _d(_d(_d(_sections.npc_profiles_of(simulation)).get(person)).get("stances"))
    return sum(abs(_int(stances.get(issue)) - _int(value)) for issue, value in _d(bloc.get("stances")).items())


def _candidate(simulation: Mapping[str, Any], row: Mapping[str, Any], bloc_id: str) -> str:
    held = {_s(_d(office).get("holder")) for office in _d(row.get("offices")).values()}
    return next((person for person in sorted(_s(n) for n in _l(_d(_d(row.get("blocs")).get(bloc_id)).get("members")))
                 if person not in held and alive(simulation, person)), "")


def _which(simulation: Mapping[str, Any], polity_id: str, row: Mapping[str, Any], kit_challenges: tuple[str, ...],
           day: int, ruler_bloc: str, holder: str, founded: int = 0) -> tuple[str, str]:
    """The challenge that comes and the bloc behind it, ("", "") when none may."""
    blocs = _d(row.get("blocs"))
    others = sorted((bid for bid in blocs if bid != ruler_bloc),
                    key=lambda bid: (-_int(_d(blocs[bid]).get("influence")), bid))
    for kind in (kind for kind in kit_challenges if kind in KINDS):
        if kind == "uprising" and others and _int(_d(blocs[others[0]]).get("influence")) > 30:
            places = set(G.ground_settlements(simulation, polity_id))
            if any(_s(event.get("place")) in places for event in G.unrest_at(simulation, day).values()):
                return kind, others[0]
        elif kind == "coup":
            for bid in others:
                if _int(_d(blocs[bid]).get("influence")) > 40 and _distance(simulation, _d(blocs[bid]), holder) >= 4:
                    return kind, bid
        elif kind == "no_confidence" and others:
            return kind, others[0]
        elif kind == Sch.KIND:
            by = Sch.may_come(simulation, polity_id, ruler_bloc, founded)
            if by:
                return kind, by
    return "", ""


def weekly(simulation: Mapping[str, Any], polity_id: str, day: int, week: int, legitimacy: int, kit_challenges:
           tuple[str, ...], founded: int = 0) -> tuple[list[StateChange], str]:
    """The week's challenge to the polity, if one comes: its changes (the ``ChallengeResolved`` first) and a short
    line naming it ("" for none). ``founded``: runtime polities already made at this week's end (a schism makes one)."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
    from app.apps.rpg.rules.settings import amount

    chance = chance_k(legitimacy, amount(simulation, "politics"))
    row = S.polity(simulation, polity_id)
    office_id = _ruler_office(row)
    if not chance or not office_id:
        return [], ""
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    rng = rng_for(seed, day // max(1, week), "politics:challenge", stable_sub_index(polity_id))
    if rng.randrange(1000) >= chance:
        return [], ""
    holder = _s(_d(_d(row.get("offices")).get(office_id)).get("holder"))
    ruler_bloc = _ruler_bloc(row, holder, office_id)
    kind, by = _which(simulation, polity_id, row, kit_challenges, day, ruler_bloc, holder, founded)
    if not kind:
        return [], ""
    blocs = _d(row.get("blocs"))
    backing = _int(_d(blocs.get(by)).get("influence"))
    success = rng.randrange(1000) < 300 + backing * 5
    if not success:
        after = backing // 2 if kind == "coup" else max(0, backing - 10)
        return [ChallengeResolved(polity_id=polity_id, challenge=kind, success=False, day=day, by=by,
                                  legitimacy=max(0, min(100, legitimacy)), blocs={by: after})], kind
    if kind == Sch.KIND:
        return Sch.founded(simulation, polity_id, day, by, backing), kind
    installed = {}
    vacated = [office_id]
    if kind in ("uprising", "coup"):
        candidate = _candidate(simulation, row, by)
        if candidate:
            installed, vacated = {office_id: candidate}, []
    moved = {ruler_bloc: _int(_d(blocs.get(ruler_bloc)).get("influence")) // 2} \
        if kind in ("uprising", "coup") and ruler_bloc else {}
    return [ChallengeResolved(polity_id=polity_id, challenge=kind, success=True, day=day, by=by, vacated=vacated,
                              installed=installed, legitimacy=LEGITIMACY_AFTER[kind], blocs=moved)], kind


__all__ = ["BELOW", "KINDS", "chance_k", "weekly"]

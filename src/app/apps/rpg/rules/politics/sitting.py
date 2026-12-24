"""Sittings and votes (politics.md, section 11). Pure.

**A member's sum** on a proposal: their own private leaning on it (else their stance on its issue) × 2, plus their
bloc's (the same way) × its influence ÷ 25, plus 1 toward acting when legitimacy is below 40. Above 0 is for. Everybody with nothing written of it leans to a
  public work (``works_matter.lean``).

- **``ruler``:** the ruler decrees by their sum with their favoured bloc's (their office's bloc, else the strongest).
  Against, the alternative is weighed the same way; if that fails too, nothing is done. A sum of exactly 0 is the
  only roll (``politics:decree``, keyed by the day and the polity).
- **``council``:** each held seat votes; with no seat held, each bloc votes as one. A majority passes it; a tie goes to
  the chair's vote, and with no chair it fails. Rejected, the alternative is voted the same way.
- **``ruler_and_council``:** the council votes as above, and the ruler may veto what passed once, when their own sum
  is against it. A vetoed proposal returns at the next sitting, where the ruler can't veto it.

**The hero** (section 19) decides as ruler by their court's choice on the matter (``court``), else their standing
order for its issue (``orders``); with neither, their steward decides as any ruler would. Their choice against what a
council passed is their veto. A seat the hero holds votes by the same choice, and abstains without one.

A decision answering its matter wins ``answered``; one passed against a bloc above 30 influence costs ``defied``; a
matter with no means to answer costs the opposite of ``answered``. The members' public votes are kept with it; their
private leanings never leave the rules.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.politics import kits as K
from app.apps.rpg.rules.politics import state as S
from app.apps.rpg.rules.politics import works_matter
from app.apps.rpg.rules.politics.issues import PROPOSALS

LEAN_TO_ACT_BELOW = 40
DEFIED_ABOVE = 30
SEAT_KINDS = ("chair", "seat")
HERO = "hero"


def _int(value: Any, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


@dataclass(frozen=True)
class Outcome:
    passed: str = ""  # the proposal decided, "" when nothing was
    vetoed: str = ""  # the proposal the ruler vetoed
    votes: Mapping[str, str] = field(default_factory=dict)  # member -> "for" / "against", public
    defied: tuple[str, ...] = ()  # blocs above 30 influence that were against it


def _lean(row: Mapping[str, Any], proposal: str, issue: str, private: bool = True, unwritten: int = 0) -> int:
    from app.apps.rpg.rules.politics.anathema import DEVOUT_LEAN, ISSUE as FAITH

    leanings, stances = _d(row.get("leanings")), _d(row.get("stances" if private else "public"))
    # a devout bloc leans toward acting on the faith issue where it authors no stance (belief-and-culture.md, 10.2)
    value = leanings.get(proposal, stances.get(issue, DEVOUT_LEAN if issue == FAITH and row.get("devout") is True
                                               else unwritten))
    return max(-2, min(2, _int(value)))


def _person(simulation: Mapping[str, Any], person: str) -> dict[str, Any]:
    return _d(_d(_sections.npc_profiles_of(simulation)).get(person))


def _bloc_term(bloc: Mapping[str, Any], proposal: str, issue: str, unwritten: int = 0) -> int:
    """A bloc's term in thousandths: its leaning × its influence ÷ 25."""
    return _lean(bloc, proposal, issue, unwritten=unwritten) * _int(bloc.get("influence")) * 1000 // 25


def member_sum(simulation: Mapping[str, Any], polity: Mapping[str, Any], *, person: str, bloc: str, proposal: str,
               issue: str) -> int:
    """A member's sum on a proposal, in thousandths (section 11's vote terms)."""
    unwritten = works_matter.lean(polity, proposal)
    total = _lean(_person(simulation, person), proposal, issue, unwritten=unwritten) * 2000 if person else 0
    total += _bloc_term(_d(_d(polity.get("blocs")).get(bloc)), proposal, issue, unwritten) if bloc else 0
    if _int(polity.get("legitimacy"), 60) < LEAN_TO_ACT_BELOW and proposal != "ignore":
        total += 1000
    swayed = _d(_d(polity.get("swayed")).get(person)) if person else {}
    if swayed and _s(swayed.get("toward")) == proposal:  # a favour (+2) or a bribe (+3) the hero's way, one sitting
        total += _int(swayed.get("amount")) * 2000
    return total


def _seats(polity: Mapping[str, Any]) -> list[tuple[str, str, str, bool]]:
    """The council's members: (member id, person, bloc, is the chair), held seats by office id; with none held, the
    blocs as members."""
    offices = _d(polity.get("offices"))
    held = [(oid, S.acting(_d(row)), _s(_d(row).get("bloc")), _s(_d(row).get("kind")) == "chair")
            for oid, row in sorted(offices.items())
            if _s(_d(row).get("kind")) in SEAT_KINDS and _s(_d(row).get("holder"))]
    return held or [(bid, "", bid, False) for bid in sorted(_d(polity.get("blocs")))]


def _ruler(polity: Mapping[str, Any]) -> tuple[str, str]:
    """The ruler's holder and favoured bloc (their office's, else the strongest)."""
    offices = _d(polity.get("offices"))
    row = next((_d(row) for _, row in sorted(offices.items()) if _s(_d(row).get("kind")) == "ruler"), {})
    blocs = _d(polity.get("blocs"))
    strongest = max(sorted(blocs), key=lambda bid: _int(_d(blocs[bid]).get("influence")), default="")
    return S.acting(row), _s(row.get("bloc")) or strongest


def hero_will(polity: Mapping[str, Any], issue: str) -> str | None:
    """The hero's choice on a matter of ``issue``: the court's ("" for neither proposal), else the standing order;
    None when they left none."""
    court = _d(polity.get("court"))
    if court and _s(court.get("issue")) == issue:
        return _s(court.get("proposal"))
    order = _d(polity.get("orders")).get(issue)
    return _s(order) if order is not None else None


def _decree(simulation: Mapping[str, Any], polity_id: str, polity: Mapping[str, Any], proposal: str, issue: str,
            day: int) -> bool:
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    holder, bloc = _ruler(polity)
    will = hero_will(polity, issue) if holder == HERO else None
    if will is not None:
        return will == proposal
    total = member_sum(simulation, polity, person=holder, bloc=bloc, proposal=proposal, issue=issue)
    if total:
        return total > 0
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    return rng_for(seed, day, "politics:decree", stable_sub_index(f"{polity_id}:{proposal}")).random() < 0.5


def _council(simulation: Mapping[str, Any], polity: Mapping[str, Any], proposal: str, issue: str
             ) -> tuple[bool, dict[str, str]]:
    votes: dict[str, str] = {}
    chair = None
    for member, person, bloc, is_chair in _seats(polity):
        if person == HERO:
            will = hero_will(polity, issue)
            if will is None:  # absent with no order: the hero's seat abstains
                continue
            aye = will == proposal
        else:
            aye = member_sum(simulation, polity, person=person, bloc=bloc, proposal=proposal, issue=issue) > 0
        votes[member] = "for" if aye else "against"
        if is_chair:
            chair = aye
    ayes = sum(1 for vote in votes.values() if vote == "for")
    nays = len(votes) - ayes
    return (ayes > nays or (ayes == nays and chair is True)), votes


def _defied(polity: Mapping[str, Any], proposal: str, issue: str) -> tuple[str, ...]:
    unwritten = works_matter.lean(polity, proposal)
    return tuple(bid for bid, row in sorted(_d(polity.get("blocs")).items())
                 if _int(_d(row).get("influence")) > DEFIED_ABOVE
                 and _lean(_d(row), proposal, issue, unwritten=unwritten) < 0)


def decide(simulation: Mapping[str, Any], polity_id: str, matter: Mapping[str, Any], day: int) -> Outcome:
    """The sitting's outcome on its matter, by the polity's form."""
    polity = {**S.polity(simulation, polity_id), "matter": matter}  # none is kept for a sitting that found its own
    issue = _s(matter.get("issue"))
    choices = [name for name in (_s(matter.get("proposal")), _s(matter.get("alternative"))) if name in PROPOSALS]
    form = _s(polity.get("form"))
    all_votes: dict[str, str] = {}
    for name in choices:
        if form == K.RULER:
            holder, _ = _ruler(polity)
            aye = _decree(simulation, polity_id, polity, name, issue, day)
            all_votes[holder or "ruler"] = "for" if aye else "against"
        else:
            from app.apps.rpg.rules.politics import corporate

            aye, votes = (corporate.board_vote(simulation, polity, polity_id, name, issue)  # weighted by shares
                          if corporate.is_corporate(polity) else _council(simulation, polity, name, issue))
            all_votes.update(votes)
            if aye and form == K.RULER_AND_COUNCIL and _s(polity.get("vetoed")) != name:
                holder, bloc = _ruler(polity)
                will = hero_will(polity, issue) if holder == HERO else None
                if (will is not None and will != name) or (
                        will is None and holder and
                        member_sum(simulation, polity, person=holder, bloc=bloc, proposal=name, issue=issue) < 0):
                    return Outcome(vetoed=name, votes=all_votes)
        if aye:
            return Outcome(passed=name, votes=all_votes, defied=_defied(polity, name, issue))
    return Outcome(votes=all_votes)


__all__ = ["DEFIED_ABOVE", "hero_will", "LEAN_TO_ACT_BELOW", "Outcome", "decide", "member_sum"]

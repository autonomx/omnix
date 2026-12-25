"""The matter of public works: what a polity's council raises, and where (docs/rpg/design/building-and-places.md,
section 10.2). Pure.

**It isn't one more proposal beside the others.** A matter's proposals are sorted by how well they answer it, so a
granary would never come before relief in a famine, or would always replace it. A council builds when nothing burns: so
once a season it is a matter of its own, at the first sitting no petition waits for and nothing new presses at. What
presses most and was already dealt with (the latest decision on an issue, in 60 days) doesn't count as new: a trouble
that lasts for years can't keep a wall from being built against it, and it is what the work is chosen to answer.

**Asked twice**, when it is announced and again before the vote (``refusal``): the settlement is the polity's to tax,
its treasury bears the work, and nothing was raised there lately. If not, the decision is ``NOT_NOW``: nothing is
opened, no legitimacy lost, and the matter may come up again.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.state.authorities import market_authority_of

ISSUE = "works"  # the matter's issue and its one proposal
NOT_NOW = "no longer possible"
TREASURY = "treasury"  # why it isn't: the treasury can't bear it
LEAN = 1  # how everybody leans to it with nothing written of them
WARLORD = "warlord"


def _model(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.economy import market_trade

    return dict(market_trade.model_of(simulation)) if market_trade.active(simulation) else {}


def parsed(target: Any) -> tuple[str, str]:
    """(settlement, kind) of a matter's target."""
    settlement, _, kind = _s(target).rpartition(":")
    return settlement, kind


def pressed(simulation: Mapping[str, Any], polity_id: str) -> str:
    """The issue the polity decided on last, among the decisions kept (60 days); "" for none."""
    from app.apps.rpg.rules.politics.issues import ISSUES

    rows = [_d(row) for row in S.part(simulation, S.DECISIONS).values()
            if _s(_d(row).get("polity")) == polity_id and _s(_d(row).get("issue")) in ISSUES]
    return _s(max(rows, key=lambda row: int(row.get("day") or 0))["issue"]) if rows else ""


def matter(simulation: Mapping[str, Any], polity_id: str, day: int, best: str) -> dict[str, Any]:
    """The matter of works a sitting of ``polity_id`` has, {} for none. ``best``: the issue that presses most."""
    from app.apps.rpg.rules.places import public_works as P

    row = S.polity(simulation, polity_id)
    if P.develop_k(simulation) <= 0 or row.get("petition") or row.get("people_petition"):
        return {}
    dealt_with = pressed(simulation, polity_id)
    if best and best != dealt_with:
        return {}
    model = _model(simulation)
    asked = row.get("works_asked")
    if not model or (isinstance(asked, int) and asked >= P.since(simulation, model, day)):
        return {}
    settlement, kind, asked_for = P.pick(simulation, model, _ground(simulation, polity_id), dealt_with, day)
    if not kind:
        return {}
    return {"issue": ISSUE, "proposal": ISSUE, "alternative": "", "target": f"{settlement}:{kind}",
            "asked_for": asked_for}


def _ground(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    from app.apps.rpg.rules.politics.legitimacy import ground_settlements

    return [sid for sid in ground_settlements(simulation, polity_id) if market_authority_of(simulation, sid) == polity_id]


def refusal(simulation: Mapping[str, Any], polity_id: str, target: Any, day: int) -> str:
    """Why the work can't be opened now, "" when it can: ``TREASURY``, or "changed" for anything else."""
    from app.apps.rpg.rules.places import public_works as P

    settlement, kind = parsed(target)
    model = _model(simulation)
    if not model or P.develop_k(simulation) <= 0 or settlement not in _ground(simulation, polity_id) or \
            kind not in P.can_have(simulation, settlement) or P.had_lately(simulation, model, settlement, day):
        return "changed"
    return "" if P.bears(simulation, model, settlement, kind) else TREASURY


def lean(polity: Mapping[str, Any], proposal: str) -> int:
    """How a member with nothing written of it leans to a public work: for it, but a warlord's to a wall alone."""
    if proposal != ISSUE:
        return 0
    _, kind = parsed(_d(polity.get("matter")).get("target"))
    return -LEAN if _s(polity.get("kit")) == WARLORD and kind != "wall" else LEAN


# -- its words -------------------------------------------------------------------------------------------------------
def _named(simulation: Mapping[str, Any], target: Any) -> str:
    from app.apps.rpg.rules.places.standing import name_of

    settlement, kind = parsed(target)
    name = name_of(simulation, kind)
    article = "" if name.casefold().startswith(("the ", "a ", "an ")) else "an " if name[:1].casefold() in "aeiou" else "a "
    return f"{article}{name} in {_place(simulation, settlement)}"


def _place(simulation: Mapping[str, Any], settlement: str) -> str:
    from app.apps.rpg.rules.economy.markets import economy_of

    world = _d(_sections.world_model_of(simulation))
    row = _d(_d(world.get("locations")).get(settlement)) or \
        _d(_d(economy_of(world).get("settlements")).get(settlement))
    return _s(row.get("name")) or settlement


def matter_words(simulation: Mapping[str, Any], target: Any) -> str:
    """"whether to build a granary in Aldermoor"."""
    return f"whether to build {_named(simulation, target)}" if target else "a public work"


def proposal_words(simulation: Mapping[str, Any], target: Any) -> str:
    """"building a granary in Aldermoor"."""
    return f"building {_named(simulation, target)}" if target else "a public work"


__all__ = ["ISSUE", "NOT_NOW", "TREASURY", "lean", "matter", "matter_words", "parsed", "pressed", "proposal_words",
           "refusal"]

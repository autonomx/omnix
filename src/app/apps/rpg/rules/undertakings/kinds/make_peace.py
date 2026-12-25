"""``make_peace``: mending a quarrel through someone both can bear (docs/rpg/design/undertakings.md, section 5). Pure.

It answers its leader's open ``quarrel``. It must have a go-between both sides are at 0 or warmer toward. Two talks:
the leader with the go-between, then the go-between with the other. Settled by both characters and the go-between's
standing with the other: **mended**, the quarrel settled (the other's too, if they have one) and each side below 0
brought up to 0, whatever the week; or **worse**, each side a step colder.

**Amends** (npc-lives.md, step 5): begun for ``be_forgiven``, the leader is the one who did the wrong, and peace made
also forgives the other's open ``wronged`` against them.

The odds, and what peace made or a talk gone wrong writes, are the hero's too when they are the one between the two
(``undertakings/peace.py``); while the hero is, nobody else begins it for the same two.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.changes import StateChange, TroubleSettled
from app.apps.rpg.rules.undertakings.kinds import talk as T

KIND = "make_peace"
ANSWERS = ("quarrel",)
LAWLESS = False
MENDS_IN = 55  # in a hundred, for even characters; warmth helps, temper hinders


def weight(character: Any) -> int:
    return character.trait("warmth") * 2 + (6 - character.trait("temper"))


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    about = _s(trouble.get("about"))
    return bool(about) and about != "hero"


def between(simulation: Mapping[str, Any], npc_id: str, other: str, settlement: str) -> list[str]:
    """Go-betweens both sides can bear: anyone of the settlement at 0 or warmer from both, and toward both."""
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.peace import trying
    from app.apps.rpg.rules.undertakings.people import residents

    if trying(simulation, npc_id, other):  # one meeting at a time (life-stories-next.md, section 4)
        return []
    return [one for one in residents(simulation).get(settlement) or () if one not in (npc_id, other)
            and all(ties.warmth(simulation, a, b) >= 0 for a, b in
                    ((npc_id, one), (other, one), (one, npc_id), (one, other)))]


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """For each open quarrel of theirs, its go-betweens."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    others = {_s(row.get("about")) for row in open_of(simulation, npc_id) if row.get("kind") == "quarrel"}
    return [(other, [one]) for other in sorted(others - {"", "hero"})
            for one in between(simulation, npc_id, other, settlement)]


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    other, (between,) = trade[0], trade[1]
    if other != _s(trouble.get("about")):
        return None
    steps = T.talks(simulation, [(npc_id, between, T.place_for(simulation, between, settlement)),
                                 (between, other, T.place_for(simulation, other, settlement))], settlement, day)
    if steps is None:
        return None
    amends = {"amends": True} if _s(trouble.get("kind")) == "be_forgiven" else {}
    return T.record(kind=KIND, undertaking_id=undertaking_id, npc_id=npc_id, trouble=trouble, settlement=settlement,
                    day=day, aim={"with": other, "between": between, **amends}, steps=steps)


raised = T.nothing
follows = T.follows


def chance(simulation: Mapping[str, Any], one: str, other: str, standing: int) -> int:
    """In a hundred, that peace is made between ``one`` and the ``other`` they send to, by somebody the other feels
    ``standing`` steps of warmth for."""
    warm = T.character(simulation, one).trait("warmth") + T.character(simulation, other).trait("warmth") - 6
    return MENDS_IN + 5 * warm - 5 * (T.character(simulation, other).trait("temper") - 3) + 5 * standing


def mended(simulation: Mapping[str, Any], one: str, other: str, today: int, amends: Collection[str] = ()
           ) -> list[StateChange]:
    """Peace made: each side below 0 brought up to it, every quarrel between the two behind them, and the wrong
    forgiven of whoever of them asked for that (``amends``)."""
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.troubles import open_of

    out: list[StateChange] = []
    for npc, them in ((one, other), (other, one)):
        if ties.warmth(simulation, npc, them) < 0:
            out += ties.moved(simulation, npc, them, 0, "make_peace", today, to=0, mended=True)
        out += [TroubleSettled(trouble_id=_s(row.get("id")), how="forgiven", day=today)
                for row in open_of(simulation, npc) if row.get("about") == them
                and (row.get("kind") == "quarrel" or (them in amends and row.get("kind") == "wronged"))]
    return out


def worse(simulation: Mapping[str, Any], one: str, other: str, today: int) -> list[StateChange]:
    """A talk gone wrong: each a step colder, where the week allows it."""
    from app.apps.rpg.rules.social import ties

    return [change for npc, them in ((one, other), (other, one))
            for change in ties.moved(simulation, npc, them, -1, "make_peace_worse", today)]


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    from app.apps.rpg.rules.social import ties

    if T.failed(undertaking):
        return T.ended(undertaking, today, "failed", {"step": T.failed(undertaking)})
    if not T.done(undertaking):
        return []
    one = T.leader(undertaking)
    aim = undertaking.get("aim") or {}
    other, between, amends = _s(aim.get("with")), _s(aim.get("between")), bool(aim.get("amends"))
    odds = chance(simulation, one, other, ties.warmth(simulation, other, between))
    if T.roll(simulation, "make_peace", _s(undertaking.get("id")), today) < odds:
        return [*mended(simulation, one, other, today, (one,) if amends else ()),
                *T.ended(undertaking, today, "worked", {"mended": True})]
    return [*worse(simulation, one, other, today), *T.ended(undertaking, today, "failed", {"worse": True})]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "begun", "between", "chance", "follows", "means", "mended", "raised",
           "settled", "takes", "weight", "worse"]

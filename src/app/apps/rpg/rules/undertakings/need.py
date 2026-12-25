"""What is still needed of a sum somebody owes or is short of (docs/rpg/design/life-stories.md, section 4, *Turning
points*). Pure.

One number, read by the plan that raises it, a friend's help, a loan, a gift and the card: the trouble's sum, less what
has been found for it (kept on the trouble), less what is in the pot of a plan that is raising it now. No other pot
counts: a burglar's haul isn't money for this.

Coin given or lent for a trouble goes through ``covered``. It is noted as found; when it is all that was missing, the
trouble is over and whatever plan was answering it stops. That plan's pot is then part of what was paid
(``ending.given_back``).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    StateChange,
    TroubleEased,
    TroubleSettled,
    UndertakingEnded,
    UndertakingSettled,
)
from app.apps.rpg.rules.undertakings import troubles as T
from app.apps.rpg.foundation.state.social_book import heard_by
from app.apps.rpg.foundation.state.undertakings_book import live

COIN = ("owes", "short")  # the troubles coin answers
NOT_NEEDED = "no_longer_needed"  # why a plan stopped: the road is better, and nobody gave anything


def answering(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> dict[str, Any]:
    """The plan that answers it now, unless that one is over; {} otherwise."""
    row = _d(live(simulation).get(_s(trouble.get("answering"))))
    return {} if row.get("end") else row


def unfound(trouble: Mapping[str, Any]) -> int:
    """The sum less what has been found: what a plan that raises it is to raise."""
    return max(0, int(trouble.get("sum") or 0) - int(trouble.get("found") or 0))


def still_needed(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.undertakings.ending import pot_holds
    from app.apps.rpg.rules.undertakings.kinds.raise_coin import KIND

    plan = answering(simulation, trouble)
    raised = pot_holds(simulation, plan) if _s(plan.get("kind")) == KIND else 0
    return max(0, unfound(trouble) - raised)


def stopped(simulation: Mapping[str, Any], trouble: Mapping[str, Any], cause: Mapping[str, Any], day: int
            ) -> list[StateChange]:
    """Whatever plan answers it, over for ``cause``: at once with an empty pot, else when the day's plans are looked at
    (``ending.over``, which says where the pot goes)."""
    from app.apps.rpg.rules.undertakings.ending import pot_holds

    plan = answering(simulation, trouble)
    if not plan:
        return []
    uid = _s(plan.get("id"))
    return [UndertakingSettled(undertaking_id=uid, result="stopped", cause=dict(cause), day=day),
            *([] if pot_holds(simulation, plan) else [UndertakingEnded(undertaking_id=uid, day=day)])]


def covered(simulation: Mapping[str, Any], trouble: Mapping[str, Any], coins: int, *, by: str, kind: str, cause_id: str,
            day: int) -> tuple[list[StateChange], list[StateChange]]:
    """``coins`` found for it, a ``gift`` or a ``loan``: what is noted, and when that was all that was missing, what is
    over. In two parts, so that what the hero did in the plan can be kept between them."""
    trouble_id, needed = _s(trouble.get("id")), still_needed(simulation, trouble)
    cause = {"kind": kind, "id": cause_id}
    found = min(coins, needed)
    eased = [TroubleEased(trouble_id=trouble_id, coins=found, by=by, cause=cause, day=day)] if found > 0 else []
    if coins < needed:
        return eased, []
    return eased, [TroubleSettled(trouble_id=trouble_id, how="answered", day=day, cause=cause),
                   *stopped(simulation, trouble, {"need_answered": trouble_id, kind: cause_id}, day)]


def known(simulation: Mapping[str, Any]) -> set[str]:
    """The troubles the hero knows of: what a plan is for, once they know that, and what they have heard said. A quarrel
    is known for the two: whoever heard of it from one side knows of the other's, and "they have fallen out" is
    enough."""
    from app.apps.rpg.foundation.state import social_book as B
    from app.apps.rpg.rules.undertakings.finding import known as plans, known_facts

    part = T.section(simulation)
    whys = {_s(key): _s(_d(_d(row).get("why")).get("trouble")) for key, row in _d(part.get("live")).items()}
    whys |= {_s(_d(row).get("id")): _s(_d(_d(row).get("why")).get("trouble")) for row in _l(part.get("ended"))}
    found = {whys.get(uid, "") for uid in plans(simulation)
             if any(_s(fact.get("fact")) == "why" for fact in known_facts(simulation, uid))}
    record = T.troubles(simulation)
    named = [row for row in heard_by(simulation, B.HERO) if "name" in _l(row.get("knows"))]
    found |= {_s(row.get("about")) for row in named
              if _s(row.get("what")) == _s(_d(record.get(_s(row.get("about")))).get("kind"))}
    found &= set(record)
    pairs = {T.pair_of(record[name]) for name in found} - {""}
    pairs |= {B.key(*_s(row.get("about")).split("|", 1)) for row in named
              if _s(row.get("what")) == "fallen_out" and "|" in _s(row.get("about"))}
    return found | {name for name, row in record.items() if pairs and T.pair_of(row) in pairs}


__all__ = ["COIN", "NOT_NEEDED", "answering", "covered", "known", "still_needed", "stopped", "unfound"]

"""Wanted people: bounties for the hero to earn (docs/rpg/design/crime-and-law.md, section 14). Pure.

- **Who:** a person with ``wanted_by: {law_id, reward_meals, alive_only}`` (authored), not yet delivered, claimed or
  gone. The board at the law's posts lists them (``law:board``).
- **Beaten**, they yield. The hero may then **take them in** (``law:take_in:<npc>``): they follow the hero
  (``law.escort``, read by ``routines.whereabouts``) to a post of the law, where **delivering** them
  (``law:deliver``) puts them in its cells (``PersonDelivered``) and pays the reward.
- **Finished** where the law wants them dead or alive (``alive_only`` false), the reward is **claimed** at a post
  (``law:claim:<npc>``). Where ``alive_only`` holds, finishing them is a ``killing`` like any other; where it does
  not, it is no crime of the law's, nor is fighting them an assault.
- **The reward** comes from the treasury of the post's settlement, by ``payer_for_place``'s rule; with no economy it
  is minted. A broke treasury asks the hero to come back.
- **A quest** may ask for it with the ``deliver_person`` condition (rules/quest/progress.py).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    EscortChanged, PersonDelivered, PresenceChanged, PurseChanged, StateChange, YieldedSettled,
)
from app.apps.rpg.rules.crime import law as L

MOST_REWARD_MEALS = 500


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _people(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(L.world_of(simulation).get("npcs"))


def authored(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A person's ``wanted_by`` as its author wrote it ({} for none or an unknown law): the law, the reward in meals
    (1 to 500) and whether only alive will do. The world's own entry is never written to."""
    raw = _d(_d(_people(simulation).get(npc_id)).get("wanted_by"))
    law_id = _s(raw.get("law_id"))
    if not law_id or law_id not in L.watch_laws(L.world_of(simulation)):
        return {}
    reward = max(1, min(MOST_REWARD_MEALS, _int(raw.get("reward_meals")) or 1))
    return {"law_id": law_id, "reward_meals": reward, "alive_only": raw.get("alive_only") is not False}


def terms(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """How the law wants someone: the author's ``wanted_by`` first, while they aren't delivered; else, when they are
    sought for another person's act (undertakings.md, section 7), its entry in the same shape, always alive only and
    with its ``act_id``. {} for no one wanted."""
    from app.apps.rpg.rules.crime.others import wanted_terms

    found = authored(simulation, npc_id)
    if found and npc_id not in delivered(simulation):
        return found
    sought = wanted_terms(simulation, npc_id)
    return sought if sought and sought["law_id"] in L.watch_laws(L.world_of(simulation)) else ({} if not found
                                                                                                else found)


def delivered(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {npc: _d(row) for npc, row in _d(L.state(simulation).get(LB.DELIVERED)).items()}


def escort(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(L.state(simulation).get(LB.ESCORT))


def dead(simulation: Mapping[str, Any], npc_id: str) -> bool:
    return _d(_people(simulation).get(npc_id)).get("dead") is True


def wanted(simulation: Mapping[str, Any], law_id: str = "") -> list[str]:
    """The people still wanted (by ``law_id``, when given), by id: neither delivered nor claimed, nor finished where
    only alive would do."""
    done = delivered(simulation)
    out = []
    for npc_id in sorted(_people(simulation)):
        found = terms(simulation, npc_id)
        if not found or (npc_id in done and not found.get("act_id")) or (law_id and found["law_id"] != law_id):
            continue
        if dead(simulation, npc_id) and found["alive_only"]:
            continue
        out.append(npc_id)
    return out


def at_post(simulation: Mapping[str, Any], law_id: str) -> bool:
    """Whether the hero stands at a post of ``law_id``: a guard of it on duty here, or one of its jails."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import reach

    here = routines.hero_location(simulation)
    return bool(law_id) and (here in L.jails(L.world_of(simulation), law_id)
                             or (L.law_at(simulation) == law_id and reach.here_now(simulation, law_id)))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_people(simulation).get(npc_id)).get("name")) or npc_id


def board(simulation: Mapping[str, Any]) -> list[str]:
    """What the board at the law's post says: each wanted person, the reward, and how they are wanted."""
    from app.apps.rpg.rules.economy.trade import coins

    law_id = L.law_at(simulation)
    names = wanted(simulation, law_id)
    from app.apps.rpg.rules.intrigue.arrests import seen_names

    looks = [f"The watch looks for {words}, wherever they are seen." for words in seen_names(simulation)]
    if not names:
        return ["The board at the post lists no one wanted by name.", *looks] if looks else [
            "The board at the post lists no one wanted."]
    meal = L.meal(simulation)
    rows = []
    for npc_id in names:
        found = terms(simulation, npc_id)
        rows.append(f"{_name(simulation, npc_id)}: {coins(found['reward_meals'] * meal, simulation)}, "
                    + ("alive." if found["alive_only"] else "dead or alive."))
    return ["The board at the post lists those the law wants:", *rows, *looks]


def takeable(simulation: Mapping[str, Any]) -> list[str]:
    """The wanted people who yielded to the hero in the fight just won, here, and may be taken in (one at a time)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.combat.yielded import yielded

    following = _s(escort(simulation).get("npc_id"))
    if following and not dead(simulation, following):  # one at a time; one who died on the way follows no one
        return []
    present = set(routines.present_now(simulation)[1])
    return [npc for npc in yielded(simulation) if terms(simulation, npc) and npc in wanted(simulation) and npc in present]


def take_in(simulation: Mapping[str, Any], npc_id: str) -> tuple[list[StateChange], list[str]]:
    if npc_id not in takeable(simulation):
        return [], []
    found = terms(simulation, npc_id)
    return ([YieldedSettled(npc_id=npc_id), EscortChanged(npc_id=npc_id, law_id=found["law_id"])],
            [f"You bind {_name(simulation, npc_id)}'s hands. They come with you, to be handed to the law."])


def _reward(simulation: Mapping[str, Any], npc_id: str) -> tuple[list[StateChange], list[str]] | None:
    """The reward paid to the hero here, or None when the treasury cannot pay it now."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.livelihood import payer_for_place
    from app.apps.rpg.rules.economy.trade import coins

    amount = terms(simulation, npc_id)["reward_meals"] * L.meal(simulation)
    account, holds = payer_for_place(simulation, routines.hero_location(simulation), amount)
    if not holds:
        return None
    return ([PurseChanged(delta_copper=amount, reason="reward", counterparty=account or "mint:bounty")],
            [f"The watch pays you the reward: {coins(amount, simulation)}."])


def deliverable(simulation: Mapping[str, Any]) -> str:
    """The escorted person the hero may hand over here, or "": never one who died on the way (their reward, where
    dead would do, is claimed instead)."""
    held = escort(simulation)
    npc_id, law_id = _s(held.get("npc_id")), _s(held.get("law_id"))
    return npc_id if npc_id and not dead(simulation, npc_id) and at_post(simulation, law_id) else ""


def deliver(simulation: Mapping[str, Any]) -> tuple[list[StateChange], list[str]] | None:
    """The escorted person handed to the law here: to its cells, and the reward. None when the treasury can't pay."""
    from app.apps.rpg.rules import routines

    npc_id = deliverable(simulation)
    if not npc_id:
        return [], []
    law_id = _s(escort(simulation).get("law_id"))
    paid = _reward(simulation, npc_id)
    if paid is None:
        return None
    here = routines.hero_location(simulation)
    jail, _ = L.jail_for(L.world_of(simulation), law_id, here)
    at, present = routines.present_now(simulation)
    act_id = _s(terms(simulation, npc_id).get("act_id"))
    held = {}
    if act_id:  # someone sought for another person's act: held their days, then home (undertakings.md, 7)
        from app.apps.rpg.rules.crime.others import acts, stay_days
        from app.apps.rpg.rules.crime.others_court import heard_on

        held = {"act_id": act_id, "hearing": heard_on(simulation, acts(simulation)[act_id], L.today(simulation)),
                "until": L.today(simulation) + stay_days(_s(acts(simulation)[act_id].get("kind")))}
    return ([PersonDelivered(npc_id=npc_id, law_id=law_id, place_id=jail or here, alive=True, **held), *paid[0],
             PresenceChanged(location_id=at, present_npc_ids=tuple(npc for npc in present if npc != npc_id))],
            [f"You hand {_name(simulation, npc_id)} to the watch, who take them to the cells.", *paid[1]])


def claimable(simulation: Mapping[str, Any]) -> list[str]:
    """The finished people the law wanted dead or alive whose reward the hero may claim here."""
    done = delivered(simulation)
    return [npc for npc in sorted(_people(simulation))
            if dead(simulation, npc) and npc not in done and (found := terms(simulation, npc))
            and not found["alive_only"] and at_post(simulation, found["law_id"])]


def claim(simulation: Mapping[str, Any], npc_id: str) -> tuple[list[StateChange], list[str]] | None:
    if npc_id not in claimable(simulation):
        return [], []
    paid = _reward(simulation, npc_id)
    if paid is None:
        return None
    law_id = terms(simulation, npc_id)["law_id"]
    return ([PersonDelivered(npc_id=npc_id, law_id=law_id, alive=False), *paid[0]],
            [f"The watch strikes {_name(simulation, npc_id)} from the board.", *paid[1]])


def lawful_target(simulation: Mapping[str, Any], npc_id: str, law_id: str = "") -> bool:
    """Whether the law (``law_id``, or any) wants ``npc_id`` dead or alive: no crime to fight or finish them."""
    found = terms(simulation, npc_id)
    return bool(found) and not found["alive_only"] and (not law_id or found["law_id"] == law_id) and \
        npc_id not in delivered(simulation)


def wanted_at_all(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a law still wants ``npc_id`` (fighting them is no assault)."""
    return npc_id in wanted(simulation)


__all__ = ["MOST_REWARD_MEALS", "at_post", "authored", "board", "claim", "claimable", "deliver", "deliverable", "delivered",
           "escort", "lawful_target", "take_in", "takeable", "terms", "wanted", "wanted_at_all"]

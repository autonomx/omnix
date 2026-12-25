"""Seeing somebody the law holds (docs/rpg/design/stealth-and-intrigue.md, section 15, "Visiting"). Pure.

A visit is the talk itself: a guard on duty lets one person in while the jail is open, and the prisoner may be given
one small thing a day. Whoever stands in the jail unasked, with no guard there, needs nobody's leave; a hero in the
same cells doesn't either."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules.crime import law as L


def _held_here(simulation: Mapping[str, Any], npc_id: str) -> Any:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.crime import cells
    from app.apps.rpg.rules.intrigue import captives

    if not npc_id or cells.held(simulation):
        return None
    row = captives.held(simulation).get(npc_id)
    return row if row is not None and row.law and row.place_id == routines.hero_location(simulation) else None


def refusal(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Why the hero can't speak to a prisoner here now, "" when they can (or it is nobody a law holds here)."""
    from app.apps.rpg.rules.crime.places import open_at
    from app.apps.rpg.rules.crime.reach import here_now
    from app.apps.rpg.rules.crime.trespass import visit

    row = _held_here(simulation, npc_id)
    if row is None:
        return ""
    name = world_view(simulation).person(npc_id).called()
    if not here_now(simulation, row.by):
        return "" if visit(simulation) else f"Nobody of the watch is here to let you see {name}."
    return "" if open_at(L.world_of(simulation), row.place_id, L.now(simulation)) else \
        f"Nobody is let in to see {name} at this hour."


def gift_refusal(simulation: Mapping[str, Any], item_id: str, npc_id: str, *, quantity: int | None = None,
                 everything: bool = False) -> str:
    """The same for a gift: one thing, once a day, and with a guard there nothing that is worn or wielded."""
    from app.apps.rpg.rules.crime.reach import here_now
    from app.apps.rpg.rules.interactions import gear, gear_items
    from app.apps.rpg.rules.interactions.items import inventory_items
    from app.apps.rpg.rules.people_memory import memories_kept, today

    row = _held_here(simulation, npc_id)
    if row is None:
        return ""
    if said := refusal(simulation, npc_id):
        return said
    if everything or (quantity or 1) > 1:
        return "One small thing is all a prisoner may be given."
    if any(one.get("event") == "gift" and one.get("day") == today(simulation) for one in memories_kept(simulation, npc_id)):
        return "They have been given something today already."
    item = next((one for one in inventory_items(simulation) if _s(one.get("item_id")) == item_id), {})
    kind = _s(gear_items.derived(L.world_of(simulation), item).get("kind")) if item else ""
    if (kind in ("bomb", "ammunition") or kind in gear.KINDS and gear.slot_of(kind)) and here_now(simulation, row.by):
        return "The guard won't let that through: one small thing, and nothing to fight with or wear."
    return ""


def may_ask(simulation: Mapping[str, Any]) -> list[str]:
    """The prisoners here whom the hero would be let in to see now."""
    from app.apps.rpg.rules.intrigue import captives

    return [npc for npc in sorted(captives.held(simulation))
            if _held_here(simulation, npc) is not None and not refusal(simulation, npc)]


def refused(simulation: Mapping[str, Any], planned: Any, slots: Any) -> str:
    """A talk with a prisoner, or a gift to one, that no guard allows now."""
    if planned.mechanic == "talk":
        return refusal(simulation, _s(planned.target_id))
    if planned.mechanic == "give":
        return gift_refusal(simulation, _s(planned.target_id), _s(planned.second_target_id), quantity=slots.quantity,
                            everything=slots.everything)
    return ""


__all__ = ["gift_refusal", "may_ask", "refusal", "refused"]

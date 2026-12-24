"""A creature a power calls to fight for its user (docs/rpg/design/fight-tactics.md, 12): whether it can come, its coming,
and its going. It is one of the world's own creatures, on its maker's side, one at a time for each maker. Where it comes
to stand is the ground's (``world/tactical_entry.py``)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.combat import distance
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition, instantiate_campaign_creature
from app.apps.rpg.rules.combat.fighters import ALLY, in_fight_size
from app.apps.rpg.rules.combat.runtime_core import participant
from app.apps.rpg.rules.powers.leavings import Leaves

WITHIN = 2  # squares from its maker: with none of those free, nobody can be called
GONE = "gone"  # the status of a servant that left with its maker or the fight; its row stays, as every row does
OVER = "summoned"  # its side once the fight is over: nobody's, so it is no fallen foe, no spoils and no witness


def name_of(simulation: Mapping[str, Any], creature: str) -> str:
    """What the world calls the creature a power names; "" when the world hasn't got it."""
    definition = campaign_creature_definition(simulation, creature) if creature else None
    # By its id and nothing else: the catalogue also finds a creature by the words of its name.
    return (_s(definition.get("name")) or creature) if definition and _s(definition.get("definition_id")) == creature else ""


def servant_of(combat: Mapping[str, Any], maker: str) -> str:
    """The creature somebody called that still stands; "" for none."""
    return next((_s(actor) for actor, row in _d(combat.get("participants")).items()
                 if _s(_d(row).get("summoned_by")) == maker and distance.in_the_fight(_d(row))), "")


def made(simulation: Mapping[str, Any], combat: Mapping[str, Any], maker: str, creature: str) -> dict[str, Any] | None:
    """The creature as it would come for its maker: as one that answers a foe's call does (``others._behaves``), on its
    maker's side. It keeps no place, calls nobody, and has no summoning of its own. ``None`` when the world hasn't got it."""
    from app.apps.rpg.rules.combat import foe_powers, habits

    if not name_of(simulation, creature):
        return None
    kin = sum(1 for row in _d(combat.get("participants")).values() if _s(_d(row).get("definition_id")) == creature)
    row = instantiate_campaign_creature(simulation, creature, instance_index=kin + 1)
    if row is None:
        return None
    row = {**in_fight_size(row), "side": "enemy" if distance.is_foe(combat, maker) else ALLY, "summoned_by": maker,
           "called": True, "status_effects": []}
    row = habits.recalled(simulation, habits.fitted(foe_powers.joined(simulation, row), later=True))
    if habits.moves_of(row) == "hold":
        row["moves"] = "press"
    return row


def why_not(simulation: Mapping[str, Any], combat: Mapping[str, Any], maker: str, leaves: Leaves, name: str,
            ground: Any = None) -> str:
    """Why nothing would come for a maker now: the world hasn't got the creature, the one they called still stands, or,
    where the fight has its squares, none within two of them is free. "" when it would."""
    whom = "you" if maker == "player" else _s(participant(dict(combat), maker).get("name")) or "them"
    row = made(simulation, combat, maker, leaves.creature)
    if row is None:
        return f"{name} calls a creature this world hasn't got."
    standing = servant_of(combat, maker)
    if standing:
        return f"{_s(participant(dict(combat), standing).get('name'))} still fights for {whom}: one at a time."
    return "" if has_room(combat, ground, row) else f"There is no free square within {WITHIN} of {whom} for {name}."


def has_room(combat: Mapping[str, Any], ground: Any, row: Mapping[str, Any]) -> bool:
    """Whether a creature would find a square near its maker; always so in a fight without squares."""
    return ground is None or not distance.on_the_grid(combat) or ground.near_its_maker(combat, row, within=WITHIN) is not None


def comes(simulation: Mapping[str, Any], combat: dict[str, Any], ground: Any, maker: str, leaves: Leaves, name: str,
          entries: list[dict[str, Any]]) -> None:
    """It joins the fight right after its maker, so its first turn comes in the same round. Nothing comes while the one
    before still stands. On the map it takes the free square nearest its maker, and waits when there is none."""
    row = made(simulation, combat, maker, leaves.creature)
    if row is None or servant_of(combat, maker):
        return
    called = _s(row.get("actor_id"))
    if ground is not None and distance.on_the_grid(combat):
        cell = ground.near_its_maker(combat, row)
        if cell is not None:
            row["cell"] = [cell[0], cell[1]]
    combat["participants"][called] = row
    order = _l(combat.get("initiative_order"))
    after = next((place for place, one in enumerate(order) if _s(_d(one).get("actor_id")) == maker),
                 int(combat.get("turn_index") or 0))
    order.insert(after + 1, {"actor_id": called, "initiative": 0, "roll": 0, "bonus": 0})
    combat["initiative_order"] = order
    entry = {"kind": "summoned", "round": int(combat.get("round") or 1), "actor_id": maker, "summoned_id": called,
             "ability": name}
    combat.setdefault("combat_log", []).append(entry)
    entries.append(entry)
    if row.get("cell"):
        ground.read(combat)


def dismissed(combat: dict[str, Any]) -> list[dict[str, Any]]:
    """Whoever was called by one no longer in the fight goes with them, whatever they were about to do."""
    entries = []
    for actor, row in _d(combat.get("participants")).items():
        maker = _s(_d(row).get("summoned_by"))
        if not maker or not distance.in_the_fight(row) or distance.in_the_fight(participant(combat, maker)):
            continue
        row["status"] = GONE
        row.pop("preparing", None)
        entries.append({"kind": "summon_gone", "round": int(combat.get("round") or 1), "actor_id": actor, "maker_id": maker})
    combat.setdefault("combat_log", []).extend(entries)
    return entries


def over(combat: dict[str, Any]) -> None:
    """The fight is over: whoever was called is gone, and is on nobody's side for all that comes of the fight; and what
    powers left on the ground lies there no more (fight-tactics.md, 11)."""
    if combat.get("ground"):
        combat["ground"] = []
    for row in _d(combat.get("participants")).values():
        if _d(row).get("summoned_by"):
            row.update(side=OVER, status=GONE)


__all__ = ["GONE", "OVER", "WITHIN", "comes", "dismissed", "has_room", "made", "name_of", "over", "servant_of", "why_not"]

"""What a lost fight costs, and what a rest restores (RQ-5.1; docs/rpg/design/stakes.md).

A standard defeat is a setback: the hero wakes where they last rested, hurt and battered, lighter in the
purse, perhaps without something they carried. In a hardcore campaign defeat ends the hero's story. A heavy
blow leaves a wound that lingers until a potion, a healer or two nights' rest.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict, safe_list, safe_str
from app.apps.rpg.foundation.state import access as _sections

DEFEAT_HOURS = 8
DEFEAT_HP_SHARE = 0.25
DEFEAT_PURSE_SHARE = 0.20
DEFEAT_ITEM_LOSS_CHANCE = 0.5
BATTERED = "battered"
BATTERED_PENALTY = 2
WOUNDED = "wounded"
WOUNDING_SHARE = 0.4  # a blow taking more than this share of max HP in one go wounds
WOUNDED_PENALTY = 1
WOUND_RESTS = 2


def is_hardcore(simulation_state: dict[str, Any]) -> bool:
    return safe_dict(_sections.campaign_rules_of(simulation_state)).get("hardcore") is True


def campaign_ended(simulation_state: dict[str, Any]) -> dict[str, Any]:
    """How the campaign ended ({} while it goes on)."""
    return safe_dict(_sections.campaign_end_of(simulation_state))


def conditions(actor: dict[str, Any]) -> list[dict[str, Any]]:
    return [safe_dict(condition) for condition in safe_list(safe_dict(actor).get("conditions")) if safe_dict(condition)]


def wounded(actor_id: str, *, source: str, fight: str, at: int) -> dict[str, Any]:
    """A wound taken now (disease-and-medicine.md, 4: it may turn, unless it is dressed)."""
    from app.apps.rpg.rules.health.injuries import wound

    return {"kind": WOUNDED, "attack_penalty": WOUNDED_PENALTY, "healing_share": 0.5, "rests_left": WOUND_RESTS,
            "until": "healed", "source": source, "actor_id": actor_id, **wound(actor_id, source=source, fight=fight, at=at)}


def healing(simulation_state: dict[str, Any], actor_id: str, amount: int) -> int:
    """How much of a heal takes hold: half while wounded, all of it once the wound is dressed."""
    from app.apps.rpg.rules.health.injuries import open_wound

    actor = _actor(simulation_state, actor_id)
    if any(open_wound(condition) and condition.get("dressed") is not True for condition in conditions(actor)):
        return max(0, amount) // 2
    return max(0, amount)


def _party(simulation_state: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """The hero and the companions with them (not those told to wait elsewhere: party.md, 3), as stored (read only)."""
    from app.apps.rpg.rules.party.members import active_members

    player = safe_dict(_sections.player_state_of(simulation_state))
    members: list[tuple[str, dict[str, Any]]] = [("player", player)]
    for companion in active_members(simulation_state):
        if safe_str(companion.get("npc_id")):
            members.append((safe_str(companion.get("npc_id")), companion))
    return members


def _actor(simulation_state: dict[str, Any], actor_id: str) -> dict[str, Any]:
    return next((actor for member_id, actor in _party(simulation_state) if member_id == actor_id), {})


def _copper(purse: Any) -> int:
    purse = safe_dict(purse)
    return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)


@dataclass(frozen=True)
class Setback:
    """A setback the hero wakes to (Q-1), or the end of a hardcore campaign: its changes, which do not touch the
    hero's health or conditions (a fight keeps those in its own record), and what it was (``record``)."""

    changes: list[Any] = field(default_factory=list)
    record: dict[str, Any] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0


def battered(actor_id: str) -> dict[str, Any]:
    # Its penalty counts against every roll, attacks and checks alike (``rules/rolls.condition_terms``, Q-185).
    return {"kind": BATTERED, "attack_penalty": BATTERED_PENALTY, "until": "full_rest", "source": "defeat",
            "actor_id": actor_id}


def setback(simulation: Mapping[str, Any], *, now: int, reason: str = "defeated",
            defeated_by: tuple[str, ...] = ()) -> Setback:
    """What losing costs (stakes.md; needs.md for starving and thirst): the loss counted with its reason; in a
    hardcore campaign the end; else coin lost, perhaps an item, and waking where the hero last rested, with who is
    there ``DEFEAT_HOURS`` after ``now``. The hero's health after and the battered party are in the record."""
    from app.apps.rpg.foundation.core.determinism import deterministic_rng
    from app.apps.rpg.foundation.state.changes import (
        CampaignEnded, DefeatRecorded, ItemRemoved, LocationChanged, PresenceChanged, PurseChanged,
    )
    from app.apps.rpg.rules import routines

    player = safe_dict(_sections.player_state_of(simulation))
    defeats = int(player.get("defeats") or 0) + 1
    changes: list[Any] = [DefeatRecorded(defeats=defeats, reason=reason)]
    if is_hardcore(dict(simulation)):
        return Setback([*changes, CampaignEnded(reason=reason, defeated_by=defeated_by[:1])],
                       {"hardcore": True, "ended": True, "defeated_by": list(defeated_by[:1]), "reason": reason})
    hp = safe_dict(safe_dict(player.get("resources")).get("hp"))
    max_hp = max(1, int(hp.get("max") or player.get("max_hp") or 20))
    store = safe_dict(_sections.inventory_state_of(player))
    total = _copper(store.get("currency") or player.get("currency"))
    lost = max(1, int(total * DEFEAT_PURSE_SHARE)) if total > 0 else 0
    if lost:
        changes.append(PurseChanged(delta_copper=-lost, reason="defeat", counterparty="sink:defeat"))
    item_lost: dict[str, str] = {}
    if deterministic_rng("defeat.item_loss", defeats - 1).random() < DEFEAT_ITEM_LOSS_CHANCE:
        worn = {safe_str(item_id) for item_id in safe_dict(store.get("equipment")).values() if safe_str(item_id)}
        carried = [safe_dict(item) for item in safe_list(store.get("items")) if safe_dict(item)]
        losable = [item for item in carried if safe_str(item.get("item_id") or item.get("id")) not in worn
                   and item.get("equipped") is not True and item.get("quest_item") is not True
                   and not safe_str(item.get("clue"))  # what a quest's clue is in is never lost to a defeat
                   and safe_str(item.get("category")).casefold() != "quest"
                   and safe_str(safe_dict(item.get("gear")).get("kind")) != "quest"
                   and "quest" not in {safe_str(tag).casefold() for tag in safe_list(item.get("tags"))}]
        if losable:
            # The most valuable: its snapshot's value (gear-and-items.md section 4), else what the row says; of shots, a
            # bundle of them is the thing (ammunition.md, 5).
            from app.apps.rpg.rules.interactions import ammunition

            def lot(item: dict[str, Any]) -> tuple[int, int]:
                kind = ammunition.type_of(simulation, item)
                if kind is not None:
                    shots = min(kind.bundle, ammunition.quantity(item))
                    return ammunition.worth(simulation, kind, shots), max(1, shots)
                return int(safe_dict(item.get("gear")).get("value") or 0) or (
                    int(item.get("value") or item.get("price") or 0) if not isinstance(item.get("value"), dict) else 0), 1

            pick = max(losable, key=lambda item: (lot(item)[0], safe_str(item.get("name"))))
            item_id = safe_str(pick.get("item_id") or pick.get("id"))
            changes.append(ItemRemoved(item_id=item_id, quantity=lot(pick)[1]))
            item_lost = {"item_id": item_id, "name": safe_str(pick.get("name")) or item_id}
    world = safe_dict(_sections.world_model_of(simulation))
    places = safe_dict(world.get("locations"))
    here = safe_str(player.get("location_id") or simulation.get("location_id"))
    woke_at = next((place for place in (safe_str(player.get("rest_point")), safe_str(world.get("start_location_id")),
                                        here) if place and place in places), here)
    if woke_at and woke_at != here and woke_at in places:
        changes.append(LocationChanged(location_id=woke_at, location_name=safe_str(safe_dict(places[woke_at]).get("name"))))
        changes.append(PresenceChanged(location_id=woke_at, present_npc_ids=tuple(
            routines.present_at(simulation, woke_at, now + DEFEAT_HOURS * 60, since=now))))
    record = {"hardcore": False, "reason": reason, "defeated_by": list(defeated_by[:1]),
              "hp": max(1, int(max_hp * DEFEAT_HP_SHARE)), "max_hp": max_hp, "coin_lost_copper": lost,
              "item_lost": item_lost, "woke_at": woke_at,
              "woke_at_name": safe_str(safe_dict(places.get(woke_at)).get("name")) or woke_at, "hours": DEFEAT_HOURS,
              "battered": [member_id for member_id, _actor in _party(dict(simulation))]}
    return Setback(changes, record, minutes=DEFEAT_HOURS * 60)


def setback_turn(document: Mapping[str, Any], *, reason: str, now: int, turn_key: str = "") -> Setback:
    """Dying of hunger or thirst outside a fight (needs.md, Q-78): the setback, with the hero's health and the party's
    battered state as changes, hunger and thirst at most 50 and going without's clocks back to 0; the hours out raise
    no needs. In a hardcore campaign, the end."""
    from app.apps.rpg.foundation.state.changes import BodyClocked, ConditionsChanged, HpChanged, NeedsSet

    simulation = safe_dict(_sections.simulation_state_of(document))
    fell = setback(simulation, now=now, reason=reason)
    what = "hunger" if reason == "starved" else "thirst"
    if fell.record.get("hardcore"):
        return Setback(fell.changes, fell.record, [f"The {what} is too much; your story ends here."])
    player = safe_dict(_sections.player_state_of(simulation))
    hp = int(safe_dict(safe_dict(player.get("resources")).get("hp")).get("current") or 0)
    changes = [*fell.changes, HpChanged(delta=int(fell.record["hp"]) - hp)]
    for actor_id, actor in _party(dict(simulation)):
        held = conditions(actor)
        if not any(row.get("kind") == BATTERED for row in held):
            changes.append(ConditionsChanged(actor_id=actor_id, conditions=(*held, battered(actor_id))))
    changes += [NeedsSet(hunger_at_most=50, thirst_at_most=50), BodyClocked(awake_minutes=0)]
    where = fell.record["woke_at_name"]
    lines = [f"The {what} takes you; you fall where you stand. You wake in {where}, taken in, {DEFEAT_HOURS} hours "
             f"later, weak and battered."]
    return Setback(changes, fell.record, lines, minutes=fell.minutes)


__all__ = [
    "Setback",
    "battered",
    "setback",
    "setback_turn",
    "BATTERED",
    "DEFEAT_HOURS",
    "WOUNDED",
    "campaign_ended",
    "conditions",
    "healing",
    "is_hardcore",
]

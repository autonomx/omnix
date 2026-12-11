"""Items (RQ-2.4; docs/rpg/design/items-and-rest.md): using what the hero carries, putting it down, picking it up,
giving it, and wearing or wielding it.

A pure rule: it reads the hero's pack, the ground where they stand and the world's items, and says what happens
as changes. What an item does comes from its kind in the world (potion, food, drink).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CompanionEquipped,
    CompanionGearReturned,
    ConditionsChanged,
    HpChanged,
    ItemDropped,
    ItemEquipped,
    ItemPickedUp,
    ItemRemoved,
    ItemUnequipped,
    RegardChanged,
    StateChange,
    WaterskinChanged,
)
from app.apps.rpg.rules import routines, survival
from app.apps.rpg.rules.combat.stakes import WOUNDED, conditions, healing
from app.apps.rpg.foundation.state import access as _sections

HEAL_SHARE = 0.30
MIN_HEAL = 10
_EDIBLE = survival.FOOD_KINDS | survival.DRINK_KINDS
GIFT_REGARD = 5  # a gift warms its receiver a little
GIFT_TRUST_CEILING = 25  # but gifts alone win no one's trust (dialogue's friendly stance is at 50)


@dataclass(frozen=True)
class ItemOutcome:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = 0


def _pack(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(item) for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items"))]


def _id(item: Mapping[str, Any]) -> str:
    return _s(item.get("item_id") or item.get("id") or item.get("name"))


def _count(item: Mapping[str, Any]) -> int:
    return int(item.get("qty", item.get("quantity", 1)) or 0)


def _find(stacks: list[dict[str, Any]], item_id: str) -> dict[str, Any]:
    """The stack the reading named (EV-9: by its id; no words are matched)."""
    return next((stack for stack in stacks if item_id and _id(stack) == item_id), {})


def item_by_name(simulation: Mapping[str, Any], name: str) -> str:
    """The id of the stack in the pack by its exact name, as a play-screen panel names it (the loadout's buttons)."""
    wanted = name.strip().casefold()
    return next((_id(stack) for stack in _pack(simulation) if _s(stack.get("name")).casefold() == wanted), "")


def _kind(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    world = {_s(_d(row).get("id")): _d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("items"))}
    kind = (_s(item.get("category") or item.get("type")) or _s(world.get(_id(item), {}).get("type"))).casefold()
    healing_named = "heal" in _id(item).casefold() or "healing" in _s(item.get("name")).casefold()
    if kind == "potion" or (kind in {"", "consumable", "misc"} and healing_named):
        return "potion"
    return kind


def _quantity(quantity: int | None, everything: bool, held: int) -> int:
    """How many of a stack: all of it, the count the reading named (at most what is held), else one."""
    if everything:
        return max(1, held)
    return max(1, min(held, quantity)) if quantity else 1


def use_item(simulation: Mapping[str, Any], item_id: str, *, turn_key: str = "") -> ItemOutcome:
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    name, kind = _s(item.get("name")) or _id(item), _kind(simulation, item)
    if _id(item) == survival.WATERSKIN:  # a draught from it; the skin stays (needs.md)
        draught = survival.waterskin_draught(simulation)
        if not draught:
            return ItemOutcome(lines=["Your waterskin is empty."], refused=True)
        skin = survival.body_of(simulation)["waterskin"]
        drunk, said = survival.eaten(simulation, draught, now=routines.clock(simulation), roll_key=turn_key or "drink")
        return ItemOutcome([WaterskinChanged(draughts=skin["draughts"] - 1, quality=skin["quality"]), *drunk],
                           [" ".join(part for part in ("You drink from your waterskin. It eases your thirst.", said)
                                     if part)], minutes=5)
    used: list[StateChange] = [ItemRemoved(item_id=_id(item), quantity=1)]
    if kind == "potion":
        player = _d(_sections.player_state_of(simulation))
        hp = _d(_d(player.get("resources")).get("hp"))
        maximum, current = int(hp.get("max") or 0), int(hp.get("current") or 0)
        restored = min(max(0, maximum - current), healing(dict(simulation), "player", max(MIN_HEAL, int(maximum * HEAL_SHARE))))
        lines = [f"You drink the {name}." + (f" It restores {restored} health." if restored else " You feel no different.")]
        changes = [*used, *([HpChanged(delta=restored)] if restored else [])]
        held = conditions(player)
        if any(condition.get("kind") == WOUNDED for condition in held):
            changes.append(ConditionsChanged(actor_id="player", conditions=tuple(
                condition for condition in held if condition.get("kind") != WOUNDED)))
            lines.append("Your wound closes.")
        return ItemOutcome(changes, lines, minutes=10)
    fed = survival.nourishment(simulation, item)
    if fed:  # by its size and quality (needs.md, Q-79): a good meal leaves the hero well fed; spoiled food may sicken
        verb = "eat" if fed["need"] == "hunger" else "drink"
        eased, said = survival.eaten(simulation, fed, now=routines.clock(simulation), roll_key=turn_key or _id(item))
        return ItemOutcome([*used, *eased], [" ".join(part for part in (
            f"You {verb} the {name}. It eases your {fed['need']}.", said) if part)], minutes=10)
    return ItemOutcome(lines=[f"The {name} is not something you can use like that."], refused=True)


def drop_item(simulation: Mapping[str, Any], item_id: str, *, quantity: int | None = None,
              everything: bool = False) -> ItemOutcome:
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    quantity = _quantity(quantity, everything, _count(item))
    name = _s(item.get("name")) or _id(item)
    return ItemOutcome([ItemDropped(item_id=_id(item), quantity=quantity, location_id=location)],
                       [f"You put down {quantity} {name}; it lies here now." if quantity > 1
                        else f"You put down the {name}; it lies here now."])


def give_item(simulation: Mapping[str, Any], item_id: str, recipient_id: str, *, quantity: int | None = None,
              everything: bool = False) -> ItemOutcome:
    """Something carried, given to someone here; unnamed, to the one person here."""
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    present = [_s(npc) for npc in _l(_d(_sections.present_npc_state_of(simulation)).get("present_npc_ids"))]
    name = _s(item.get("name")) or _id(item)
    if not recipient_id:
        if len(present) != 1:
            return ItemOutcome(lines=[f"To whom do you give the {name}?" if present else "There is no one here to give it to."],
                               refused=True)
        recipient_id = present[0]
    person = _s(_d(people.get(recipient_id)).get("name")) or recipient_id
    if recipient_id not in present:
        return ItemOutcome(lines=[f"{person} is not here."], refused=True)
    quantity = _quantity(quantity, everything, _count(item))
    given = f"{quantity} {name}" if quantity > 1 else f"the {name}"
    relation = _d(_d(simulation.get("relationship_state")).get(recipient_id))
    trust = int(relation.get("trust") or relation.get("score") or 0)
    warmed = min(GIFT_REGARD, max(0, GIFT_TRUST_CEILING - trust))
    from app.apps.rpg.rules import routines

    if recipient_id in routines.companions(simulation):  # a member's bond: a gift that suits them (party.md, 2)
        from app.apps.rpg.rules.party.deeds import member_gift

        warmed = member_gift(simulation, recipient_id, item)
    changes: list[StateChange] = [ItemRemoved(item_id=_id(item), quantity=quantity, to_npc=recipient_id)]
    if warmed:
        changes.append(RegardChanged(npc_id=recipient_id, name=person, delta=warmed, reason=f"gift:{_id(item)}"))
    return ItemOutcome(changes, [f"You give {given} to {person}."])


def pick_up(simulation: Mapping[str, Any], item_id: str, *, quantity: int | None = None,
            everything: bool = False) -> ItemOutcome:
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    ground = [_d(item) for item in _l(_d(_d(simulation.get("world_items")).get("by_location")).get(location))]
    item = _find(ground, item_id)
    if not item:
        return ItemOutcome(lines=["Nothing by that name lies here to pick up."], refused=True)
    quantity = _quantity(quantity, everything, _count(item))
    name = _s(item.get("name")) or _id(item)
    return ItemOutcome([ItemPickedUp(item_id=_id(item), quantity=quantity, location_id=location)],
                       [f"You pick up the {name} and stow it in your pack."])


# Where a thing is worn, by its kind or its name (the store's slots; the sheet calls main_hand "Weapon").
_SLOT_WORDS = (
    ("main_hand", ("weapon", "bow", "dagger", "sword", "axe", "staff", "wand", "mace", "spear", "longbow", "club")),
    ("off_hand", ("shield",)),
    ("body", ("armor", "armour", "mail", "leather", "plate", "robe")),
    ("head", ("helmet", "helm", "hood", "cap")),
    ("cloak", ("cloak", "cape", "mantle")),
    ("ring", ("ring", "band")),
    ("tool", ("tool", "compass", "lantern", "lamp", "torch", "spyglass", "lens", "pickaxe", "kit")),  # held to hand
)


def _slot(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    own = _s(_d(item.get("equipment")).get("slot"))
    if own:  # where the world says it is worn or wielded
        return own
    kind = _kind(simulation, item)
    if kind == "potion" or kind in _EDIBLE:  # eaten or drunk, never worn (Lantern Bread is no lantern)
        return ""
    words = set(re.findall(r"[a-z]+", f"{kind} {_s(item.get('name'))}".casefold()))
    return next((slot for slot, names in _SLOT_WORDS if words & set(names)), "")


def _worn(simulation: Mapping[str, Any]) -> dict[str, str]:
    store = _d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation))))
    return {_s(slot): _s(item_id) for slot, item_id in _d(store.get("equipment")).items() if _s(item_id)}


def equip_item(simulation: Mapping[str, Any], item_id: str) -> ItemOutcome:
    """Wear or wield something carried, in its place (a second weapon takes the first one's)."""
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    name, slot = _s(item.get("name")) or _id(item), _slot(simulation, item)
    if not slot:
        return ItemOutcome(lines=[f"The {name} is not something you can wear or wield."], refused=True)
    if _worn(simulation).get(slot) == _id(item):
        return ItemOutcome(lines=[f"You already have the {name} ready."])  # nothing to change, and no harm asking
    verb = "take up" if slot in {"main_hand", "off_hand"} else "put on"
    return ItemOutcome([ItemEquipped(slot=slot, item_id=_id(item))], [f"You {verb} the {name}."])


def unequip_item(simulation: Mapping[str, Any], item_id: str) -> ItemOutcome:
    """Take off or put away something worn; it stays in the pack."""
    worn = _worn(simulation)
    items = {_id(item): item for item in _pack(simulation)}
    wanted = _find([items[item] for item in worn.values() if item in items], item_id)
    if not wanted:
        return ItemOutcome(lines=["You are not wearing or wielding anything like that."], refused=True)
    slot = next(slot for slot, worn_id in worn.items() if worn_id == _id(wanted))
    return ItemOutcome([ItemUnequipped(slot=slot)], [f"You put away the {_s(wanted.get('name')) or _id(wanted)}."])


# A member wears a weapon, armour and one trinket (party.md, 5): the hero's slot, as the member's.
MEMBER_SLOTS = {"main_hand": "weapon", "body": "armour", "ring": "trinket"}
_TRINKET_WORDS = frozenset({"amulet", "pendant", "necklace", "talisman", "locket", "torc"})


def member_slot(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Where a member would wear a thing: "weapon", "armour" or "trinket", or "" when they would not."""
    slot = _slot(simulation, item)
    if slot in MEMBER_SLOTS:
        return MEMBER_SLOTS[slot]
    words = set(re.findall(r"[a-z]+", f"{_kind(simulation, item)} {_s(item.get('name'))}".casefold()))
    return "trinket" if words & _TRINKET_WORDS else ""


def _member_worn(row: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    inventory = _d(row.get("inventory"))
    held = {_id(item): item for item in (_d(item) for item in _l(inventory.get("items"))) if _id(item)}
    return {_s(slot): held.get(_s(item_id), {"item_id": _s(item_id)})
            for slot, item_id in _d(inventory.get("equipment")).items() if _s(item_id)}


def _with_you(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any] | None:
    from app.apps.rpg.rules.party.members import active_members

    return next((row for row in active_members(simulation) if _s(row.get("npc_id")) == npc_id), None)


def hand_to_member(simulation: Mapping[str, Any], item_id: str, npc_id: str) -> ItemOutcome:
    """One of a carried thing handed to a member with the hero, to wear or wield (party.md, 5); it stays the hero's."""
    row = _with_you(simulation, npc_id)
    if row is None:
        return ItemOutcome(lines=["They are not with you."], refused=True)
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    who, name, slot = _s(row.get("name")) or npc_id, _s(item.get("name")) or _id(item), member_slot(simulation, item)
    if not slot:
        return ItemOutcome(lines=[f"{who} can take a weapon, armour or a trinket from you, not the {name}."],
                           refused=True)
    worn = _member_worn(row)
    if any(_id(held) == _id(item) for held in worn.values()):
        return ItemOutcome(lines=[f"{who} already has the {name}."])  # nothing to change, and no harm asking
    if any(_id(_d(held)) == _id(item) for held in _l(_d(row.get("inventory")).get("items"))):
        # one of their own, put away (what the hero lent goes back to the pack when it comes off): one is enough
        return ItemOutcome(lines=[f"{who} has their own {name} already."], refused=True)
    line = f"You hand {who} the {name}."
    before = worn.get(slot)
    if before:
        before_name = _s(before.get("name")) or _id(before)
        line += (f" {who} gives you back the {before_name}." if before.get("owner") == "hero"
                 else f" {who} puts away their {before_name}.")
    return ItemOutcome([CompanionEquipped(npc_id=npc_id, item_id=_id(item), slot=slot)], [line])


def take_back(simulation: Mapping[str, Any], item: str, npc_id: str) -> ItemOutcome:
    """What the hero lent a member, by its id or name, back into the pack (party.md, 5); their own stays theirs."""
    row = _with_you(simulation, npc_id)
    if row is None:
        return ItemOutcome(lines=["They are not with you."], refused=True)
    who, wanted = _s(row.get("name")) or npc_id, _s(item).casefold()
    slot, held = next(((slot, held) for slot, held in _member_worn(row).items()
                       if wanted in {_id(held).casefold(), _s(held.get("name")).casefold()}), ("", {}))
    if not slot:
        return ItemOutcome(lines=[f"{who} is not wearing or wielding anything like that."], refused=True)
    name = _s(held.get("name")) or _id(held)
    if held.get("owner") != "hero":
        return ItemOutcome(lines=[f"The {name} is {who}'s own."], refused=True)
    return ItemOutcome([CompanionGearReturned(npc_id=npc_id, slot=slot)], [f"{who} gives you back the {name}."])


def is_worn(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    return _id(item) in _worn(simulation).values()


def pack_actions(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[str, ...]:
    """What these rules let the hero do with a carried thing: use it (a potion, food or drink), put it on or away (it
    has a place), drop it, or offer it for sale (the trade rule finds the buyer, or says there is none)."""
    kind, slot = _kind(simulation, item), _slot(simulation, item)
    usable = ("use",) if kind == "potion" or kind in _EDIBLE or _id(item) == survival.WATERSKIN else ()
    wearable = (("unequip",) if is_worn(simulation, item) else ("equip",)) if slot else ()
    return (*usable, *wearable, "drop", "sell")


__all__ = ["ItemOutcome", "drop_item", "equip_item", "is_worn", "pack_actions", "pick_up", "unequip_item", "use_item"]

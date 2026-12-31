"""Items (RQ-2.4; docs/rpg/design/items-and-rest.md): using what the hero carries, putting it down, picking it up,
giving it, and wearing or wielding it.

A pure rule: it reads the hero's pack, the ground where they stand and the world's items, and says what happens
as changes. What an item does comes from its kind in the world (potion, food, drink).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CompanionEquipped,
    CompanionGearReturned,
    CompanionHpChanged,
    ConditionsChanged,
    EffectEnded,
    HpChanged,
    ItemDropped,
    ItemEquipped,
    ItemPickedUp,
    ItemRemoved,
    ItemUnequipped,
    MaximumsChanged,
    MemberNeedsChanged,
    RegardChanged,
    ResourcesChanged,
    StateChange,
    WaterskinChanged,
)
from app.apps.rpg.rules import routines, spots, survival
from app.apps.rpg.rules.combat import quickened
from app.apps.rpg.rules import action_points as points
from app.apps.rpg.rules.combat.fighters import companions
from app.apps.rpg.rules.combat.stakes import conditions, healing
from app.apps.rpg.rules.crafts import improving, trades, writings
from app.apps.rpg.rules.crime.record import given_back
from app.apps.rpg.rules.economy import carrying
from app.apps.rpg.rules.finds import readable
from app.apps.rpg.rules.health.injuries import open_wound
from app.apps.rpg.rules.interactions import gear_items, gear_uses
from app.apps.rpg.rules.interactions.equipment_runtime import gear_of
from app.apps.rpg.rules.interactions.gear import used_up
from app.apps.rpg.rules.interactions.gear_cards import named
from app.apps.rpg.rules.interactions.gear_items import definition, definition_id_of, value_of
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.reads import pack_rows as _pack
from app.apps.rpg.foundation.state.reads import pack_rows as inventory_items
from app.apps.rpg.foundation.state.reads import item_id_of as _id
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.foundation.state.party_book import active_members
from app.apps.rpg.rules.party.deeds import member_gift
from app.apps.rpg.rules.powers import learning, wards
from app.apps.rpg.rules.whose_place import building, owner_of
from app.apps.rpg.rules.wording import listed

HEAL_PERCENT = 30  # a common potion's share (gear-and-items.md section 8's table)
USE_MINUTES = {"food": 10}  # out of a fight: food 10 minutes; a potion, a drink, a herb 1
MIN_HEAL = 10
_EDIBLE = survival.FOOD_KINDS | survival.DRINK_KINDS
TREATS = ("dress", "set", "remedy")  # the ``treat`` rule's own (disease-and-medicine.md, 5): never in a fight
_USABLE = ("nourish", "heal", "restore", "boost", "cure", *TREATS)  # the effects ``use_item`` carries out (section 8)
_DRUNK = frozenset({"potion", "draught", "elixir", "tonic", "brew", "philtre", "flask", "vial", "phial", "cordial"})
GIFT_REGARD = 5  # a gift warms its receiver a little
GIFT_TRUST_CEILING = 25  # but gifts alone win no one's trust (dialogue's friendly stance is at 50)


@dataclass(frozen=True)
class ItemOutcome(RuleOutcome):
    bulk: int = 0  # the room that what was picked up takes, for the next thing of the same line


NO_TIME = "There is no time for that in a fight: you can take a weapon or a shield in hand, and the rest waits."


def _count(item: Mapping[str, Any]) -> int:
    return int(item.get("qty", item.get("quantity", 1)) or 0)


def _find(stacks: list[dict[str, Any]], item_id: str) -> dict[str, Any]:
    """The stack the reading named (EV-9: by its id; no words are matched)."""
    return next((stack for stack in stacks if item_id and _id(stack) == item_id), {})


def item_by_name(simulation: Mapping[str, Any], name: str) -> str:
    """The id of the stack in the pack by its exact name, as a play-screen panel names it (the loadout's buttons)."""
    wanted = name.strip().casefold()
    return next((_id(stack) for stack in _pack(simulation) if _s(stack.get("name")).casefold() == wanted), "")


def _gear(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    return gear_of(simulation, item)


def _kind(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """The thing's kind (gear-and-items.md section 2): its snapshot's."""
    return _s(_gear(simulation, item).get("kind"))


def _quantity(quantity: int | None, everything: bool, held: int) -> int:
    """How many of a stack: all of it, the count the reading named (at most what is held), else one."""
    if everything:
        return max(1, held)
    return max(1, min(held, quantity)) if quantity else 1


def _eaten_beside(simulation: Mapping[str, Any], item: Mapping[str, Any], fed: Mapping[str, Any],
                  eaters: Iterable[str]) -> tuple[list[StateChange], list[str]]:
    """One each of the same food or drink for those with the hero whom the line has eat too (needs.md), while there is any."""
    wanted = set(eaters)
    with_hero = [(npc_id, name) for npc_id, name, _needs in survival.member_bodies(simulation) if npc_id in wanted]
    fed_too = with_hero[:max(0, _count(item) - 1)]
    if not with_hero:
        return [], []
    verb = "eat" if fed["need"] == "hunger" else "drink"
    names = [name for _id, name in fed_too]
    lines = [f"{listed(names)} {verb if len(names) > 1 else verb + 's'} one too."] if names else []
    if left := [name for _id, name in with_hero[len(fed_too):]]:
        lines.append(f"There is none left for {listed(left)}.")
    changes: list[StateChange] = [MemberNeedsChanged.model_validate({"npc_id": npc_id, fed["need"]: -int(fed["points"])})
                                  for npc_id, _name in fed_too]
    if fed_too:
        changes.append(ItemRemoved(item_id=_id(item), quantity=len(fed_too), definition_id=definition_id_of(item)))
    return changes, lines


def use_item(simulation: Mapping[str, Any], item_id: str, *, turn_key: str = "", on: str = "",
             eaters: Iterable[str] = ()) -> ItemOutcome:
    """Something carried, used: by the hero, or ``on`` one who travels with them (what heals only). Food and drink are
    shared with the ``eaters`` who travel with them."""
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    if on and on != "player" and _s(_use_of(simulation, item).get("effect")) == "heal":  # else it is the hero's own to use
        return _used_on(simulation, item, on)
    copied, told = wards.read(simulation, item)
    if copied:  # a copy of what a ward holds, read and kept (powers.md, section 10)
        return ItemOutcome(copied, told, minutes=wards.READ_MINUTES)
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
    used: list[StateChange] = [ItemRemoved(item_id=_id(item), quantity=1, definition_id=definition_id_of(item))]
    if learning.writing_of(simulation, item) or writings.held(simulation, item):
        return _read(simulation, item, used)
    use = _use_of(simulation, item)
    effect, _, target = _s(use.get("effect")).partition(":")
    if effect in TREATS:  # a bandage, a splint, a remedy: a treatment of the hero's own (disease-and-medicine.md, 5)
        if _d(_sections.combat_state_of(simulation)).get("active") is True:
            return ItemOutcome(lines=[NO_TIME], refused=True)
        from app.apps.rpg.rules.health.treat import used as treated_with

        done = treated_with(simulation, item, effect, turn_key)
        return ItemOutcome(list(done.changes), list(done.lines), refused=done.refused, minutes=done.minutes,
                           rolls=done.rolls, record=done.record)
    from app.apps.rpg.rules.combat.offers import item_price

    price = item_price(simulation, item)  # what it does follows its price in a fight, wherever it is used (Q-654)
    minutes = USE_MINUTES.get(kind, 1)  # gear-and-items.md section 8: food 10 minutes, a potion, drink or herb 1
    verb = _verb(name, kind)
    player = _d(_sections.player_state_of(simulation))
    if effect == "nourish" or (not effect and kind in _EDIBLE):
        fed = survival.nourishment(simulation, {**item, "category": kind} if kind in _EDIBLE else item)
        if fed:  # by its size and quality (needs.md, Q-79): a good meal leaves the hero well fed; spoiled food may sicken
            verb = "eat" if fed["need"] == "hunger" else "drink"
            eased, said = survival.eaten(simulation, fed, now=routines.clock(simulation), roll_key=turn_key or _id(item),
                                         by="act",  # the hero's own eating (belief-and-culture.md, 6)
                                         what=(_id(item), name))
            shared, told = _eaten_beside(simulation, item, fed, eaters)
            return ItemOutcome([*used, *eased, *shared], [" ".join(part for part in (
                f"You {verb} the {name}. It eases your {fed['need']}.", said, *told) if part)], minutes=minutes)
    if effect == "heal":
        hp = _d(_d(player.get("resources")).get("hp"))
        maximum, current = int(hp.get("max") or 0), int(hp.get("current") or 0)
        share = int(use.get("share") or HEAL_PERCENT)
        restored = min(max(0, maximum - current), healing(
            dict(simulation), "player", points.item_share(max(MIN_HEAL, maximum * share // 100), price)))
        held = conditions(player)
        wounded = any(open_wound(condition) for condition in held)
        if not restored and not wounded:  # nothing used up for nothing
            return ItemOutcome(lines=[f"You are not hurt; you keep the {name}."], refused=True)
        lines = [f"You {verb} the {name}." + (f" It restores {restored} health." if restored else "")]
        changes = [*used, *([HpChanged(delta=restored)] if restored else [])]
        if wounded:
            changes.append(ConditionsChanged(actor_id="player", conditions=tuple(
                condition for condition in held if not open_wound(condition))))
            lines.append("Your wound closes.")
        return ItemOutcome(changes, lines, minutes=minutes)
    if effect == "restore" and target in {"mana", "stamina"}:
        pool = _d(_d(player.get("resources")).get(target))
        maximum, current = int(pool.get("max") or 0), int(pool.get("current") or 0)
        if current >= maximum:
            return ItemOutcome(lines=[f"Your {target} is full; you keep the {name}."], refused=True)
        restored = min(maximum - current, points.item_share(max(1, maximum * int(use.get("share") or 0) // 100), price))
        gained: dict[str, Any] = {target: restored}
        return ItemOutcome([*used, ResourcesChanged(**gained, reason=f"used {name}")],
                           [f"You {verb} the {name}. It restores {restored} {target}."], minutes=minutes)
    if effect == "boost" and target:
        amount = int(use.get("amount") or 0)
        boosted = survival.boost_gained(simulation, target, amount, now=routines.clock(simulation))
        what = target.replace("_", " ")
        if target == quickened.TARGET:
            return (ItemOutcome([*used, *boosted], [f"You {verb} the {name}. You are quickened: {quickened.words(amount)}."], minutes=minutes)
                    if boosted else ItemOutcome(lines=[f"Something as strong already quickens you; you keep the {name}."], refused=True))
        if not boosted:
            return ItemOutcome(lines=[f"Something as strong already helps your {what}; you keep the {name}."],
                               refused=True)
        return ItemOutcome([*used, *boosted], [f"You {verb} the {name}. Your {what} is sharper for an hour (+{amount})."],
                           minutes=minutes)
    if effect == "cure" and target == "sick":
        now = routines.clock(simulation)
        if not any(row["kind"] == "sick" for row in survival.effects_now(simulation, now)):
            return ItemOutcome(lines=[f"You are not sick; you keep the {name}."], refused=True)
        return ItemOutcome([*used, EffectEnded(kind="sick")], [f"You {verb} the {name}. The sickness leaves you."],
                           minutes=minutes)
    if effect == "throw":  # thrown at someone, in the fight rule's hands (ammunition.md, 8)
        return ItemOutcome(lines=[f"Throw the {name} at whom?"], refused=True)
    return ItemOutcome(lines=[f"The {name} is not something you can use like that."], refused=True)


def _verb(name: str, kind: str) -> str:
    """How a thing is taken: what heals isn't always drunk (a patch, a salve, an injector)."""
    if kind == "potion" and not _DRUNK & set(name.casefold().split()):
        return "use"
    return {"food": "eat", "herb": "take"}.get(kind, "drink")


def _used_on(simulation: Mapping[str, Any], item: Mapping[str, Any], npc_id: str) -> ItemOutcome:
    """What heals, used on a companion who is with the hero, as a power that mends is (powers.md, section 8): the same
    share, of their own health."""
    from app.apps.rpg.rules.combat.offers import item_price

    name = _s(item.get("name")) or _id(item)
    member = next((_d(row) for row in companions(simulation) if _s(_d(row).get("npc_id")) == npc_id), {})
    if not member:
        return ItemOutcome(lines=[f"You can use the {name} on yourself or on those who travel with you."], refused=True)
    whom, use = _s(member.get("name")) or "them", _use_of(simulation, item)
    maximum = int(member.get("max_hp") or 16)
    raw = member.get("hp")
    current = int(raw if raw is not None else maximum)
    share = points.item_share(max(MIN_HEAL, maximum * int(use.get("share") or HEAL_PERCENT) // 100), item_price(simulation, item))
    restored = min(max(0, maximum - current), healing(dict(simulation), npc_id, share))
    held = conditions(member)
    wounded = any(open_wound(condition) for condition in held)
    if not restored and not wounded:
        return ItemOutcome(lines=[f"{whom} is not hurt; you keep the {name}."], refused=True)
    changes: list[StateChange] = [ItemRemoved(item_id=_id(item), quantity=1, definition_id=definition_id_of(item))]
    lines = [f"You use the {name} on {whom}." + (f" It restores {restored} health." if restored else "")]
    if restored:
        changes.append(CompanionHpChanged(npc_id=npc_id, hp=current + restored))
    if wounded:
        changes.append(ConditionsChanged(actor_id=npc_id, conditions=tuple(
            condition for condition in held if not open_wound(condition))))
        lines.append(f"The wound {whom} carries closes.")
    return ItemOutcome(changes, lines, minutes=1)


def _read(simulation: Mapping[str, Any], item: Mapping[str, Any], used: list[StateChange]) -> ItemOutcome:
    """An hour with a writing of powers (powers.md, section 9), of makings (professions.md, 4.2), or of both: used up,
    unless it has a pattern in it that the hero's level isn't enough for yet."""
    found, of_powers = learning.read(simulation, item) if learning.writing_of(simulation, item) else ([], [])
    learned, of_makings, left = writings.read(simulation, item, routines.clock(simulation)) if writings.held(
        simulation, item) else ([], [], False)
    if not (found or learned):
        return ItemOutcome(lines=[*of_powers, *of_makings], refused=True)
    if learned:  # learning a making is work of the day's ten hours (professions.md, 3.5)
        if late := trades.too_long(simulation, learning.READ_MINUTES):
            return ItemOutcome(lines=[late], refused=True)
        learned = [trades.spent(simulation, learning.READ_MINUTES), *learned]
    told = [*(of_powers if found else []), *(of_makings if learned or left else [])]
    return ItemOutcome([*([] if left else used), *found, *learned], told, minutes=learning.READ_MINUTES)


def _use_of(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """What using a carried thing does (gear-and-items.md section 8): its snapshot's ``use``, else its definition's
    effect at its rarity, as it would be made now."""
    snap = _gear(simulation, item)
    if isinstance(snap.get("use"), Mapping):
        return dict(snap["use"])
    rarity = _s(snap.get("rarity")) or "common"
    if _s(snap.get("kind")) == "thrown":
        return gear_uses.amounts("throw", rarity)
    row = gear_items.definition(simulation, definition_id_of(item), fallback={
        "name": _s(item.get("name")), "type": _s(item.get("category") or item.get("type")),
        "effect": _s(item.get("description"))})
    effect = _s(_d(_d(row.get("gear")).get("use")).get("effect")) or _s(gear_uses.derive(
        kind=_s(snap.get("kind")), name=_s(row.get("name") or item.get("name")),
        effect=_s(row.get("effect") or row.get("description") or item.get("description")),
        authored=row.get("use")).get("effect"))
    return gear_uses.amounts(effect, rarity) if effect else {}


def bomb_of(simulation: Mapping[str, Any], item_id: str) -> dict[str, int] | None:
    """The least and most a carried bomb does to a foe: its price's share of its numbers, doubled first as all that
    harms a foe once is, and rounded down once (action-points.md, 3); None for what isn't one."""
    from app.apps.rpg.rules.combat.offers import item_price

    item = _find(_pack(simulation), item_id)
    use = _use_of(simulation, item) if item and _kind(simulation, item) == "bomb" else {}
    if _s(use.get("effect")) != "throw":
        return None
    price = item_price(simulation, item)
    return {key: points.item_share(points.for_a_foe(int(use.get(key) or 1)), price) for key in ("damage_min", "damage_max")}


def in_a_fight(simulation: Mapping[str, Any], verb: str, item_id: str) -> str:
    """Why something may not be done with gear while a fight is on (Q-648): only a weapon or a shield is taken in hand;
    everything else waits. "" for what may."""
    item = _find(_pack(simulation), item_id)
    if verb == "use" and _s(_use_of(simulation, item).get("effect")).partition(":")[0] not in TREATS or verb == "equip" and _slot(simulation, item) in {"main_hand", "off_hand"}:
        return ""
    return NO_TIME


kind_of = _kind
use_of = _use_of  # what using a carried thing does, for its card (gear-and-items.md section 9)


def _maximums(simulation: Mapping[str, Any], worn_after: Mapping[str, str]) -> list[StateChange]:
    """``MaximumsChanged`` when what is worn after a change moves a pool's factor (gear-and-items.md section 5: a
    ``reserve`` put on or taken off); nothing otherwise."""
    body = survival.body_of(simulation)
    now, then = survival.factors(body, simulation), survival.factors(body, simulation, worn=worn_after)
    return [MaximumsChanged(**then)] if then != now or survival.stale_factors(then, simulation) else []


def _gone(simulation: Mapping[str, Any], item: Mapping[str, Any], quantity: int) -> list[StateChange]:
    """A worn stack that leaves whole leaves its slot; the pools follow."""
    if quantity < _count(item):
        return []
    worn = _worn(simulation)
    after = {slot: worn_id for slot, worn_id in worn.items() if worn_id != _id(item)}
    return _maximums(simulation, after) if after != worn else []


pools_after_leaving = _gone  # a worn piece sold (the trade rule): its slot empties and the pools follow


def kept_where_laid(simulation: Mapping[str, Any], location: str) -> bool:
    """On a floor someone owns, or one someone may own later (a building), the hero's things stay the hero's
    (crime-and-law.md, 6): never claimed by whoever owns the floor afterwards."""
    return bool(floor_owner(simulation, location)) or building(_d(_sections.world_model_of(simulation)), location)


def drop_item(simulation: Mapping[str, Any], item_id: str, *, quantity: int | None = None,
              everything: bool = False, taken: int = 0) -> ItemOutcome:
    item = _find(_pack(simulation), item_id)
    if not item:
        return ItemOutcome(lines=["You carry nothing like that."], refused=True)
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    quantity = _quantity(quantity, everything, _count(item))
    name = _s(item.get("name")) or _id(item)
    kept = kept_where_laid(simulation, location)
    return ItemOutcome([ItemDropped(item_id=_id(item), quantity=quantity, location_id=location,
                                    owner="hero" if kept else ""),
                        *_gone(simulation, item, quantity)],
                       [f"You put down {quantity} {name}; it lies here now." if quantity > 1
                        else f"You put down the {name}; it lies here now."])


def _gift_worth(simulation: Mapping[str, Any], item: Mapping[str, Any], recipient_id: str) -> int:
    """What one of ``item`` is worth as a gift, in copper (conduct-and-character.md, 3): 0 for a thing the world has no
    definition of, and for a stolen one handed to the one it was taken from."""
    if not definition(simulation, definition_id_of(item)) or (
            _s(item.get("act_id")) and _s(item.get("stolen_owner")) == recipient_id):
        return 0
    return max(0, value_of(simulation, item))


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
    if _s(item.get("act_id")):  # a stolen thing given to its owner is a return, not a gift (crime-and-law.md, 4)

        returned = given_back(simulation, {**item, "qty": quantity}, recipient_id)  # as many as were given
        if returned is not None:
            return ItemOutcome(returned, [f"You give {given} back to {person}."])

    from app.apps.rpg.rules.dialogue.disposition import trust_met

    warmed = min(GIFT_REGARD, max(0, GIFT_TRUST_CEILING - trust_met(simulation, recipient_id)))

    if recipient_id in routines.companions(simulation):  # a member's bond: a gift that suits them (party.md, 2)

        warmed = member_gift(simulation, recipient_id, item)
    changes: list[StateChange] = [ItemRemoved(item_id=_id(item), quantity=quantity, to_npc=recipient_id,
                                              definition_id=definition_id_of(item),
                                              worth=_gift_worth(simulation, item, recipient_id) * quantity)]
    if warmed:
        changes.append(RegardChanged(npc_id=recipient_id, name=person, delta=warmed, reason=f"gift:{_id(item)}"))
    changes += _gone(simulation, item, quantity)
    return ItemOutcome(changes, [f"You give {given} to {person}."])


def pick_up(simulation: Mapping[str, Any], item_id: str, *, quantity: int | None = None,
            everything: bool = False, taken: int = 0) -> ItemOutcome:
    """Something lying here put in the pack, as far as there is room beside the bulk ``taken`` by the same line."""
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))

    reach = spots.within_reach(simulation)  # the open floor and the searched spots (deep-quests.md, 2)
    ground = [row for _, row in reach]
    item = _find(ground, item_id)
    if not item:
        return ItemOutcome(lines=["Nothing by that name lies here to pick up."], refused=True)
    location = next(place for place, row in reach if row is item)
    owner = spots.owner_of_thing(simulation, location, item)
    if owner:  # an owned floor or spot (crime-and-law.md, 6): the hero's own things back freely; the owner's are theirs
        mine = next((row for row in ground if _id(row) == _id(item) and _s(row.get("owner")) == "hero"), None)
        if mine is None:
            whose = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(owner)).get("name")) or owner
            return ItemOutcome(lines=[f"The {_s(item.get('name')) or _id(item)} is {whose}'s, not yours."],
                               refused=True)
        item = mine
        location = next(place for place, row in reach if row is item)

    wanted = _quantity(quantity, everything, _count(item))
    quantity = carrying.fits(simulation, item, wanted, taken=taken)  # trade goods take room (professions.md, 8.4)
    if not quantity:
        return ItemOutcome(lines=[carrying.no_room(simulation, item, taken=taken)], refused=True)
    name = _s(item.get("name")) or _id(item)
    return ItemOutcome([ItemPickedUp(item_id=_id(item), quantity=quantity, location_id=location,
                                     owner=_s(item.get("owner")))],
                       [f"You pick up the {name} and stow it in your pack." if quantity == wanted else
                        f"You pick up {quantity} × {name}; you have no room for the other {wanted - quantity}."],
                       bulk=quantity * carrying.item_bulk(simulation, item))


def each_of(act: Callable[..., ItemOutcome], simulation: Mapping[str, Any], item_id: str,
            also: Iterable[tuple[str, int]], *, quantity: int | None = None, everything: bool = False) -> ItemOutcome:
    """Several things picked up or put down by one line: what can be is, and what cannot is said beside it."""
    rows: list[ItemOutcome] = []
    for other, many in ((item_id, quantity), *((other, many or None) for other, many in also)):
        rows.append(act(simulation, other, quantity=many, everything=everything, taken=sum(row.bulk for row in rows)))
    done = [row for row in rows if not row.refused]
    return ItemOutcome([change for row in done for change in row.changes],
                       list(dict.fromkeys(line for row in [*done, *(row for row in rows if row.refused)] for line in row.lines)),
                       refused=not done, minutes=sum(row.minutes for row in done))


def floor_owner(simulation: Mapping[str, Any], location: str) -> str:
    """The name of whoever owns what lies on the place's floor (``rules/crime/places.owner_of``), or ""."""
    world = _d(_sections.world_model_of(simulation))
    owner = owner_of(world, location)
    return (_s(_d(_d(world.get("npcs")).get(owner)).get("name")) or owner) if owner else ""


def _slot(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Where a thing is worn or held: its kind's slot (none for what is eaten, drunk or only carried)."""
    return _s(_gear(simulation, item).get("slot"))


wearing_slot = _slot  # where a thing is worn, for the guise it may be part of (stealth-and-intrigue.md, 4)


def _two_handed(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    return "two_handed" in _l(_gear(simulation, item).get("handling"))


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
    # Both hands: a two-handed weapon taken up puts the shield away, and a shield taken up the two-handed weapon.
    worn = _worn(simulation)
    pack = {_id(row): row for row in _pack(simulation)}
    other = {"main_hand": "off_hand", "off_hand": "main_hand"}.get(slot, "")
    held = pack.get(worn.get(other, "")) if other else None
    if held is not None and (_two_handed(simulation, item) if slot == "main_hand" else _two_handed(simulation, held)):
        put_away = _s(held.get("name")) or _id(held)
        line = (f"You sling your {put_away} to take up the {_named(simulation, name, item)}." if slot == "main_hand"
                else f"You put away the {put_away} to take up the {_named(simulation, name, item)}.")
        after = {**{key: value for key, value in worn.items() if key != other}, slot: _id(item)}
        return ItemOutcome([ItemUnequipped(slot=other), ItemEquipped(slot=slot, item_id=_id(item)),
                            *_maximums(simulation, after)], [line])
    return ItemOutcome([ItemEquipped(slot=slot, item_id=_id(item)), *_maximums(simulation, {**worn, slot: _id(item)})],
                       [f"You {verb} the {_named(simulation, name, item)}."])


def best_of_its_name(simulation: Mapping[str, Any], item_id: str) -> str:
    """Of the pieces carried that share a thing's name, the one worth most, then of the highest level: the one a typed line means, which names a
    thing and not which of two (a finer bow bought beside the one in hand). The thing itself among equals."""
    item = _find(_pack(simulation), item_id)

    def worth(row: Mapping[str, Any]) -> tuple[int, int, bool]:
        made = _gear(simulation, row)
        return int(made.get("value") or 0), int(made.get("level") or 0), _id(row) == _id(item)

    named = [row for row in _pack(simulation) if _s(row.get("name")) == _s(item.get("name"))
             and _slot(simulation, row) == _slot(simulation, item)] if item else []
    return _id(max(named, key=worth)) if named else item_id


def unequip_item(simulation: Mapping[str, Any], item_id: str) -> ItemOutcome:
    """Take off or put away something worn; it stays in the pack."""
    worn = _worn(simulation)
    items = {_id(item): item for item in _pack(simulation)}
    wanted = _find([items[item] for item in worn.values() if item in items], item_id)
    if not wanted:
        return ItemOutcome(lines=["You are not wearing or wielding anything like that."], refused=True)
    slot = next(slot for slot, worn_id in worn.items() if worn_id == _id(wanted))
    after = {key: value for key, value in worn.items() if key != slot}
    return ItemOutcome([ItemUnequipped(slot=slot), *_maximums(simulation, after)],
                       [f"You put away the {_s(wanted.get('name')) or _id(wanted)}."])


def _named(simulation: Mapping[str, Any], name: str, item: Mapping[str, Any]) -> str:
    """A piece's name with its rarity and what it gives, for the narrator (gear-and-items.md section 9)."""
    return named(name, _gear(simulation, item))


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
    return ItemOutcome([CompanionEquipped(npc_id=npc_id, item_id=_id(item), slot=slot)], [line])  # type: ignore[arg-type]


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
    return ItemOutcome([CompanionGearReturned(npc_id=npc_id, slot=slot)], [f"{who} gives you back the {name}."])  # type: ignore[arg-type]


def is_worn(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    return _id(item) in _worn(simulation).values()


def pack_actions(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[str, ...]:
    """What these rules let the hero do with a carried thing: use it (food or drink, or a thing used up whose effect
    works now; a bomb in a fight), put it on or away (it has a place), drop it,
    offer it for sale (the trade rule finds the buyer, or says there is none), or take it apart or improve it
    (professions.md, 4.1 and 7); and read what is written in it."""
    from app.apps.rpg.rules.crafts import apart

    kind, slot = _kind(simulation, item), _slot(simulation, item)
    fighting = _d(_sections.combat_state_of(simulation)).get("active") is True
    works = [effect for effect in _USABLE if effect not in TREATS] + ["throw"] if fighting else _USABLE
    usable = ("use",) if kind in _EDIBLE or _id(item) == survival.WATERSKIN or used_up(kind) and _s(
        _use_of(simulation, item).get("effect")).partition(":")[0] in works else ()
    if fighting:  # only what a fight allows (Q-648)
        return (*usable, *(("equip",) if slot in {"main_hand", "off_hand"} and not is_worn(simulation, item) else ()))
    wearable = (("unequip",) if is_worn(simulation, item) else ("equip",)) if slot else ()
    if not usable and (learning.writing_of(simulation, item) or wards.written_in(simulation, item)
                       or writings.held(simulation, item)):
        usable = ("use",)  # read it

    look = ("read",) if readable(item) else ()  # a close look: its words (finds-and-old-stories.md, 3.2)
    return (*look, *usable, *wearable, "drop", "sell", *(("improve",) if improving.can_be(simulation, item) else ()),
            *(("take_apart",) if apart.can_be(simulation, item) else ()))


__all__ = ["ItemOutcome", "best_of_its_name", "bomb_of", "drop_item", "each_of", "equip_item", "in_a_fight", "inventory_items", "is_worn", "kind_of", "pack_actions", "pick_up", "pools_after_leaving",
           "unequip_item", "use_item", "use_of", "wearing_slot"]

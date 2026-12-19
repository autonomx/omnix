"""What the hero's blows use up (docs/rpg/design/ammunition.md, sections 3, 4, 6 and 8): the shots the weapon in hand
takes and what is left of them, the thrown weapon that is its own shot, what is loaded, and what is picked up again once
the hero holds the field.

Pure. The fight asks what is in hand before each blow and has what a blow used written here: the shot leaves the pack at
once, as a change put before everything else the fight does and on a trial copy of the campaign, so whatever reads the
pack after it (a robber, the watch) finds it without that shot. The fight's section keeps what was shot (``shots``, by
type), what was thrown (``thrown``, the things themselves) and what is left in a weapon that holds shots (``loaded``).
With the campaign's counting turned off, nothing is used up and nothing is needed.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import ItemAdded, ItemRemoved, ItemUnequipped, StateChange
from app.apps.rpg.foundation.state.sections import PLAYER_STATE
from app.apps.rpg.rules.combat import distance, points
from app.apps.rpg.rules.interactions import ammunition, gear_items
from app.apps.rpg.rules.interactions.equipment_runtime import item_equipment

LOW = 5  # at so few the count is marked, and told


@dataclass(frozen=True)
class InHand:
    """The weapon in the hero's main hand, as a blow asks of it."""

    item: Mapping[str, Any]
    shoots: bool = False  # its blow is ranged
    thrown: bool = False  # ... and it is its own shot
    takes: ammunition.Ammunition | None = None  # the shots it uses up; None for none, or none counted
    carried: int = 0  # of them, in the pack
    holds: int = 0  # how many it is loaded with at most; 0 for one that isn't loaded
    loaded: int = 0

    @property
    def name(self) -> str:
        return _s(self.item.get("name")) or "weapon"

    @property
    def left(self) -> int:
        """How many times it can be shot before something is done about it."""
        return min(self.loaded, self.carried) if self.holds else self.carried

    @property
    def empty(self) -> bool:
        """Nothing left to shoot: none carried, or none loaded."""
        return self.takes is not None and self.left <= 0

    @property
    def unloaded(self) -> bool:
        """Empty, with shots in the pack: it wants reloading."""
        return self.empty and self.carried > 0


def counted(simulation: Mapping[str, Any]) -> bool:
    """Whether the campaign counts ammunition (Q-645)."""
    from app.apps.rpg.rules.settings import ammunition_counted

    return ammunition_counted(simulation)


def _id(item: Mapping[str, Any]) -> str:
    return _s(item.get("item_id") or item.get("id"))


def is_thrown(item: Mapping[str, Any]) -> bool:
    return "thrown" in map(_s, _l(item_equipment(dict(item)).get("tags")))


def in_hand(simulation: Mapping[str, Any], combat: Mapping[str, Any] | None = None) -> InHand:
    """What the hero's next blow is made with. ``combat``: the fight, for what is loaded; with none, as one opens."""
    item = distance.hero_weapon(simulation)
    if not distance.ranged_item(item):
        return InHand(item)
    if is_thrown(item):
        return InHand(item, shoots=True, thrown=True, carried=ammunition.quantity(item))
    kind = ammunition.taken_by(simulation, item) if counted(simulation) else None
    if kind is None:
        return InHand(item, shoots=True)
    holds = ammunition.holds(simulation, item)
    kept = _d(_d(combat).get("loaded")).get(_id(item))  # none kept: full, as every weapon is when a fight opens
    return InHand(item, shoots=True, takes=kind, carried=ammunition.count(simulation, kind.id), holds=holds,
                  loaded=int(kept) if kept is not None else holds)


# -- what is said ----------------------------------------------------------------------------------------------------------
def refusal(held: InHand, *, opening: bool = False) -> str:
    """Why an empty weapon doesn't shoot, and what can be done about it."""
    assert held.takes is not None
    if held.unloaded:
        return f"Your {held.name} is empty, and you carry {held.takes.said(held.carried)}: reload it."
    return (f"You have no {held.takes.many} left. "
            + ("Draw another weapon." if opening else "Draw another weapon, close in, or fall back."))


def uses(held: InHand) -> str:
    """What a shot uses, for its offer: "Uses 1 arrow (14 left)"; "" for one that uses nothing up."""
    if held.takes is not None and not held.empty:
        kept = f"{held.loaded} loaded, {held.carried} left" if held.holds else f"{held.carried} left"
        return f"Uses 1 {held.takes.one} ({kept})"
    return f"Throws one ({held.carried} left)" if held.thrown else ""


def view(held: InHand) -> dict[str, Any]:
    """The count the screen shows beside the weapon: "Arrows · 14"; {} for one that uses nothing up. ``ready``: how many
    times it can be shot now."""
    if held.thrown:
        return {"text": f"{held.name} · {held.carried}", "left": held.carried, "ready": held.carried, "low": held.carried <= 1}
    if held.takes is None:
        return {}
    many = held.takes.many[:1].upper() + held.takes.many[1:]
    loaded = f" · {min(held.loaded, held.carried)} of {held.holds} loaded" if held.holds else ""
    return {"text": f"{many} · {held.carried}{loaded}", "left": held.carried, "ready": held.left,
            "low": held.carried <= LOW}


# -- a shot used -----------------------------------------------------------------------------------------------------------
def tried(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> dict[str, Any]:
    """The campaign with changes to the hero's own things applied, to go on with: only their part is copied."""
    from app.apps.rpg.foundation.state.reducer import reduce

    trial = {**simulation, PLAYER_STATE[-1]: copy_state(_d(_sections.player_state_of(simulation)))}
    document, _ = reduce({PLAYER_STATE[0]: trial}, list(changes), owned=True)
    return _d(_sections.simulation_state_of(document))


def bare(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero with nothing in their main hand: how an empty weapon strikes, and a bomb is thrown."""
    if not distance.hero_weapon(simulation):
        return dict(simulation)
    return tried(simulation, [ItemUnequipped(slot="main_hand")])


def used(simulation: Mapping[str, Any], combat: dict[str, Any], held: InHand) -> tuple[list[StateChange], list[str]]:
    """What the blow just struck used up, noted on the fight, and what is said of it."""
    if held.thrown:
        return _thrown(simulation, combat, held)
    kind = held.takes
    if kind is None:
        return [], []
    spent = combat.setdefault("shots", {})
    spent[kind.id] = int(spent.get(kind.id) or 0) + 1
    if held.holds:
        combat.setdefault("loaded", {})[_id(held.item)] = max(0, held.loaded - 1)
    said = []
    if held.carried == 1:
        said.append(f"That was your last {kind.one}.")
    elif held.carried - 1 <= LOW:  # told, so that the story knows it too (section 9)
        said.append(f"You have {kind.said(held.carried - 1)} left.")
    if held.holds and held.loaded == 1 and held.carried > 1:
        said.append(f"Your {held.name} is empty: it wants reloading.")
    return list(ammunition.used(simulation, kind.id)), said


def _thrown(simulation: Mapping[str, Any], combat: dict[str, Any], held: InHand) -> tuple[list[StateChange], list[str]]:
    from app.apps.rpg.rules.interactions.items import pools_after_leaving

    if not counted(simulation):
        return [], []
    item, rows = dict(held.item), combat.setdefault("thrown", [])
    lying = next((row for row in rows if _id(_d(row)) == _id(item)), None)
    if lying is None:
        rows.append({**item, "qty": 1, **({"quantity": 1} if "quantity" in item else {})})
    else:
        lying["qty"] = int(lying.get("qty") or 1) + 1
    changes: list[StateChange] = [
        ItemRemoved(item_id=_id(item), quantity=1, definition_id=gear_items.definition_id_of(item)),
        *pools_after_leaving(simulation, item, 1)]
    return changes, [f"That was your last {held.name}: your hand is empty."] if held.carried == 1 else []


def matters(item: Mapping[str, Any]) -> bool:
    """A quest's thing: never thrown, since a lost fight would lose it for good (section 8)."""
    return (item.get("quest_item") is True or _s(item.get("category")).casefold() == "quest"
            or _s(_d(item.get("gear")).get("kind")) == "quest"
            or "quest" in {_s(tag).casefold() for tag in _l(item.get("tags"))})


# -- loading ---------------------------------------------------------------------------------------------------------------
def reload_price(simulation: Mapping[str, Any], held: InHand) -> int:
    """What its definition says, else its kind's: the simulation settled a pistol's (ammunition.md, 3)."""
    kind = _s(_d(held.item.get("gear")).get("kind"))
    return points.price(ammunition.reload_of(simulation, held.item), points.RELOAD_OF.get(kind, points.RELOAD))


def can_reload(held: InHand) -> str:
    """Why the weapon in hand isn't reloaded; "" when it can be."""
    if not held.holds or held.takes is None:
        return "There is nothing in your hand to reload."
    if held.carried <= 0:
        return f"You have no {held.takes.many} left to load."
    if held.loaded >= min(held.holds, held.carried):
        return f"Your {held.name} is loaded already."
    return ""


def reloaded(combat: dict[str, Any], held: InHand) -> str:
    """The weapon in hand filled from the pack, and what is said of it. The shots leave the pack as they are fired."""
    assert held.takes is not None
    full = min(held.holds, held.carried)
    combat.setdefault("loaded", {})[_id(held.item)] = full
    return f"You reload your {held.name}: {held.takes.said(full)} in it."


# -- once the hero holds the field -----------------------------------------------------------------------------------------
def gathered(simulation: Mapping[str, Any], combat: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """What is picked up when the foes are beaten, have yielded or fled (section 6): half of what was shot of each type
    that can be used again, rounded down; and everything thrown, back in the hand it left empty."""
    from app.apps.rpg.rules.interactions.items import equip_item

    changes: list[StateChange] = []
    found: list[str] = []
    known = ammunition.types_of(simulation)
    for type_id, shot in sorted(_d(combat.get("shots")).items()):
        kind, half = known.get(type_id), int(shot or 0) // 2
        if kind is None or not kind.recoverable or half <= 0:
            continue
        added = gear_items.make(simulation, ammunition.definition_id(type_id), quantity=half, made=False)
        if added is not None:
            changes.append(added)
            found.append(kind.said(half))
    back = [_d(row) for row in _l(combat.get("thrown"))]
    for row in back:
        count = ammunition.quantity(row)
        changes.append(ItemAdded(
            item_id=_id(row), name=_s(row.get("name")) or _id(row), quantity=count, category=_s(row.get("category")),
            definition_id=_s(row.get("definition_id")), gear=_d(row.get("gear")), made=False,
            fields={key: value for key, value in row.items()
                    if key not in {"item_id", "name", "qty", "quantity", "category", "definition_id", "gear"}}))
        found.append(f"your {_s(row.get('name'))}" + (f" x{count}" if count > 1 else ""))
    if back and not distance.hero_weapon(simulation):
        changes += equip_item(tried(simulation, changes), _id(back[0])).changes
    return changes, [f"You gather {' and '.join(found)}."] if found else []


__all__ = ["InHand", "LOW", "bare", "can_reload", "counted", "gathered", "in_hand", "is_thrown", "matters", "refusal",
           "reload_price", "reloaded", "tried", "used", "uses", "view"]

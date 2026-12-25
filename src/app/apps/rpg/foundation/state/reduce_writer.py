"""What every reduction writes with: the writer that remembers its writes, the document's paths, and the pack's rows."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state
from . import coin_book as _book
from .sections import Purse, copper_in

JsonPatch = list[dict[str, Any]]
WATERSKIN_ITEM = "item:waterskin"  # the game's waterskin (rules/survival.py reads these)
WATERSKIN_HOLDS = 5  # draughts a waterskin holds
_PLAYER = ("simulation_state", "player_state")
_STORE = _PLAYER + ("inventory_state",)
_DIRECTION = ("simulation_state", "direction")
_FACTS = ("simulation_state", "world_facts")
_WORLD = ("simulation_state", "world_model")
_INTRIGUE = ("simulation_state", "intrigue")
_CRAFTS = ("simulation_state", "crafts")
_FINDS = ("simulation_state", "finds")
_LEISURE = ("simulation_state", "leisure")
_WORD = ("simulation_state", "word")  # word (news-and-reputation.md, section 13)


class ChangeRejected(ValueError):
    """A change the document cannot take."""


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


class _Writer:
    """Reads and writes paths of a document copy, and remembers the outermost path of each write."""

    def __init__(self, document: dict[str, Any]) -> None:
        self.document = document
        self.written: list[tuple[str, ...]] = []

    def get(self, path: tuple[str, ...], default: Any = None) -> Any:
        value: Any = self.document
        for key in path:
            if not isinstance(value, dict) or key not in value:
                return default
            value = value[key]
        return value

    def set(self, path: tuple[str, ...], value: Any) -> None:
        holder = self.document
        for depth, key in enumerate(path[:-1]):
            child = holder.get(key)
            if not isinstance(child, dict):
                # A missing (or non-object) parent is created whole: the write is of the parent.
                built: Any = value
                for inner in reversed(path[depth + 1:]):
                    built = {inner: built}
                holder[key] = built
                self.written.append(path[: depth + 1])
                return
            holder = child
        holder[path[-1]] = value
        self.written.append(path)

    def patch(self) -> JsonPatch:
        """One ``add`` per outermost written path, in first-write order, with its final value."""
        outermost: list[tuple[str, ...]] = []
        for path in self.written:
            if path in outermost or any(path[: len(other)] == other for other in outermost):
                continue
            outermost = [other for other in outermost if other[: len(path)] != path]
            outermost.append(path)
        return [{"op": "add", "path": "".join(f"/{_escape(key)}" for key in path), "value": copy_state(self.get(path))}
                for path in outermost]


def _copper(purse: Any) -> int:
    return copper_in(purse)


def _purse(copper: int) -> dict[str, int]:
    return Purse.of_copper(copper).model_dump()


def _items(writer: _Writer) -> list[dict[str, Any]]:
    items = writer.get(_STORE + ("items",))
    return [dict(item) for item in items] if isinstance(items, list) else []


def _key(item: dict[str, Any]) -> str:
    return str(item.get("item_id") or item.get("id") or item.get("name") or "")


def _quantity(item: dict[str, Any]) -> int:
    return int(item.get("qty", item.get("quantity", 1)) or 0)


def _write_items(writer: _Writer, items: list[dict[str, Any]]) -> None:
    writer.set(_STORE + ("items",), items)
    # The play screen's projection of the store (until RQ-2.4 retires it).
    sheet = writer.get(("state", "player", "inventory"))
    previous = {_key(item): item for item in sheet or () if isinstance(item, dict)}
    projected = []
    for item in items:
        public = {**previous.get(_key(item), {}), **{k: v for k, v in item.items() if k != "qty"}}
        public.setdefault("id", _key(item))
        public["quantity"] = _quantity(item)
        projected.append(public)
    writer.set(("state", "player", "inventory"), projected)


def _counted(item: dict[str, Any], quantity: int) -> dict[str, Any]:
    """The stack with ``quantity``: in ``qty``, and in ``quantity`` too where the stack also keeps the sheet's count."""
    return {**item, "qty": quantity, **({"quantity": quantity} if "quantity" in item else {})}


def _take(items: list[dict[str, Any]], item_id: str, quantity: int, owner: str | None = None) -> dict[str, Any]:
    """``quantity`` of the stack ``item_id`` taken; on a floor, of the row whose ``owner`` it is (crime-and-law.md, 6)."""
    for index, item in enumerate(items):
        if _key(item) == item_id and (owner is None or str(item.get("owner") or "") == owner):
            held = _quantity(item)
            if held < quantity:
                raise ChangeRejected(f"the pack holds {held} of {item_id}, not {quantity}")
            taken = _counted(item, quantity)
            if held == quantity:
                items.pop(index)
            else:
                items[index] = _counted(item, held - quantity)
            return taken
    raise ChangeRejected(f"the pack holds no {item_id}")


def _fingerprint(item: dict[str, Any]) -> str:
    gear = item.get("gear")
    return str(gear.get("fingerprint") or "") if isinstance(gear, dict) else ""


def _put(items: list[dict[str, Any]], stack: dict[str, Any]) -> None:
    """``stack`` onto the stack with its id, else a new one; two different instances never merge (gear-and-items.md
    section 3: a merge of two fingerprints is refused, whoever built the id). A device never stacks: each is a row of its
    own, under an id of its own, and keeps its own count of uses (powers.md, 3)."""
    if stack.get("device_uses") or stack.get("disguise_kit"):
        for _one in range(_quantity(stack)):
            base, taken = _key(stack).split("#")[0], {_key(item) for item in items}
            item_id = next(name for name in (_key(stack), base, *(f"{base}#{number}" for number in range(2, len(items) + 3)))
                           if name not in taken)
            items.append({**_counted(stack, 1), "item_id": item_id, **({"id": item_id} if "id" in stack else {})})
        return
    for index, item in enumerate(items):
        if _key(item) == _key(stack) and str(item.get("owner") or "") == str(stack.get("owner") or ""):
            if _fingerprint(item) != _fingerprint(stack):
                raise ChangeRejected(f"{_key(stack)} is a different thing from the {_key(item)} held there")
            items[index] = _counted(item, _quantity(item) + _quantity(stack))
            return
    items.append(stack)


def _member_row(writer: _Writer, npc_id: str) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """The party, its rows (copies) and the member's own row among them; refused when they are not in it."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == npc_id), None)
    if row is None:
        raise ChangeRejected(f"{npc_id} is not in the party")
    return party, companions, row


def _d_inventory(row: dict[str, Any]) -> dict[str, Any]:
    inventory = row.get("inventory")
    return dict(inventory) if isinstance(inventory, dict) else {}


def _member_gear(row: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """A member's things (copies) and what they wear, slot to item id (party.md, 5)."""
    inventory = _d_inventory(row)
    held = [dict(item) for item in inventory.get("items") or () if isinstance(item, dict)]
    worn = {str(slot): str(item_id) for slot, item_id in (inventory.get("equipment") or {}).items() if item_id} \
        if isinstance(inventory.get("equipment"), dict) else {}
    return held, worn


def _unowned(item: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in item.items() if key != "owner"}


def _register_unique(writer: _Writer, gear: dict[str, Any], definition_id: str) -> None:
    """A unique made: recorded in ``uniques_made``; a second one is refused (gear-and-items.md section 5)."""
    if gear.get("unique") is not True:
        return
    made = [str(value) for value in writer.get(_STORE + ("uniques_made",)) or ()]
    if definition_id in made:
        raise ChangeRejected(f"{definition_id} is unique and was made already")
    writer.set(_STORE + ("uniques_made",), [*made, definition_id])


def _ground(writer: _Writer, location_id: str) -> list[dict[str, Any]]:
    stacks = writer.get(("simulation_state", "world_items", "by_location", location_id))
    return [dict(item) for item in stacks] if isinstance(stacks, list) else []


_ECONOMY = ("simulation_state", "world_economy")


def _book_moved(writer: _Writer, step) -> None:
    """The world economy's section after ``step`` (``coin_book``); nothing in a campaign that keeps none."""
    book = writer.get(_ECONOMY)
    if not isinstance(book, dict):
        return
    try:
        writer.set(_ECONOMY, step(book))
    except _book.BookRefused as error:
        raise ChangeRejected(str(error)) from error


def _world_places(writer: _Writer) -> dict[str, Any]:
    places = writer.get(("simulation_state", "world_model", "locations"))
    return places if isinstance(places, dict) else {}


def _world_place(writer: _Writer, location_id: str) -> dict[str, Any]:
    place = _world_places(writer).get(location_id)
    return dict(place) if isinstance(place, dict) else {}

"""Special materials (docs/rpg/design/professions.md, section 5.3): a thing that stands in for some of a piece's goods
and leaves its mark on it. Pure.

One a piece, put in by name. A weapon's ``material:<word>`` is what the weapon is, and counts against nothing; any other
property has to be one the piece may carry, with room for it, else the hero is told before anything is spent. A world
whose author wrote no list has a row for each spirit's and elemental's essence and each dragon's scale, when its
creature is of an element: whoever wears the piece takes half of that harm.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.rules.crafts import materials as M, parts, trades as T
from app.apps.rpg.rules.interactions import gear, gear_properties as props
from app.apps.rpg.rules.powers.harm import KINDS

MATERIAL = "material:"
_OF_AN_ELEMENT = {"spirit": "essence", "elemental": "essence", "dragon": "scale"}  # the kind of creature: its part
_WORN = tuple(name for name in gear.KINDS if props.allowed(name, props.RESISTS[0]))
# The words of a creature's name and tags that say what element it is of, where its author wrote neither how it stands
# to harm nor a power of its own.
_WORDS: dict[str, frozenset[str]] = {
    "heat": frozenset("fire fiery flame flames ember embers magma lava ash cinder burning heat sun blaze".split()),
    "cold": frozenset("cold frost ice icy snow winter glacier rime frozen chill".split()),
    "shock": frozenset("storm lightning thunder spark shock electric static tempest".split()),
    "blast": frozenset("blast gale quake wind".split()),
    "corrosion": frozenset("acid rust corrosion corrosive caustic".split()),
    "toxin": frozenset("venom venomous poison poisonous toxic toxin plague swamp".split()),
    "mind": frozenset("mind dream nightmare psychic".split()),
    "signal": frozenset("signal data digital ghostcode glitch".split()),
    "spirit": frozenset("holy sacred radiant".split()),
}


def element_of(simulation: Mapping[str, Any], creature_id: str) -> str:
    """The kind of harm a creature is of: what it is untouched by or resists as its author wrote it, else what its own
    powers do, else what its name and tags say; one of the world's kinds where it names any. "" for none."""
    from app.apps.rpg.rules.powers.world import harm_kinds

    creature = _d(_d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures")).get(creature_id))
    kinds = tuple(harm_kinds(simulation)) or KINDS
    own = _d(creature.get("harm"))
    said = [_s(one) for way in ("untouched", "resists") for one in _l(own.get(way))]
    said += [_s(_d(power).get("harm")) for power in _l(creature.get("powers"))]
    words = {word.casefold() for text in (creature.get("name"), *_l(creature.get("tags"))) for word in gear.tokens(_s(text))}
    said += [kind for kind in KINDS if words & _WORDS[kind]]
    return next((kind for kind in said if kind in kinds), "")


def _derived(simulation: Mapping[str, Any], definition_id: str) -> dict[str, Any]:
    from app.apps.rpg.rules.creature_kinds import kind_of
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = definition(simulation, definition_id)
    creature_id = _s(row.get("creature"))
    if _s(row.get("origin")) != "drop" or not creature_id:
        return {}
    creature = _d(_d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures")).get(creature_id))
    part = _OF_AN_ELEMENT.get(kind_of(creature)) if creature else None
    if not part or part not in definition_id.split(":"):
        return {}
    element = element_of(simulation, creature_id)
    return {"item_id": definition_id, "group": "", "units": 0, "gives": f"resists:{element}", "on": _WORN} if element else {}


def row_of(simulation: Mapping[str, Any], definition_id: str) -> dict[str, Any]:
    """What a thing is as a special material: its author's row, or the one its creature gives; {} for no such thing."""
    written = _l(_d(_d(_sections.world_model_of(simulation)).get("professions")).get("materials"))
    if written:
        return next((_d(row) for row in written if _s(_d(row).get("item_id")) == definition_id), {})
    return _derived(simulation, definition_id)


def carried(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The special materials in the hero's pack: {definition: its row}, in pack order."""
    found = {of: row_of(simulation, of) for of in dict.fromkeys(M.definition_of(row) for row in M.pack(simulation))}
    return {of: row for of, row in found.items() if row}


def fits(row: Mapping[str, Any], kind: str) -> bool:
    return kind in tuple(row.get("on") or ())


def mark_told(gives: str) -> str:
    """What a special material makes of a piece, in words."""
    from app.apps.rpg.rules.interactions.gear_cards import property_text

    if gives.startswith(MATERIAL):
        return f"it is of {gives.removeprefix(MATERIAL)}"
    name, does = property_text(gives, props.PROPERTIES[gives].value if gives in props.PROPERTIES else 0)
    return f"it has {name}" + (f" ({does})" if does else "")


def _marked(derived: Mapping[str, Any], gives: str) -> dict[str, Any] | None:
    """A piece's derived gear with the mark on it; None when it has no room for it. A property that code only picked to
    make up the piece's number gives way; one its author or its own words gave it doesn't."""
    if gives.startswith(MATERIAL):
        return {**derived, "material": gives.removeprefix(MATERIAL)}
    rows = [_d(one) for one in _l(derived.get("properties"))]
    most = props.count_for(_s(derived.get("kind")), _s(derived.get("rarity")) or "common")
    counted = [row for row in rows if row.get("name") != "unique"]
    if len(counted) >= most:
        spare = next((row for row in reversed(counted) if row.get("from") == "picked"), None)
        if spare is None:
            return None
        rows.remove(spare)
        if len(counted) - 1 >= most:
            return None
    return {**derived, "properties": [*rows, {"name": gives, "from": "authored"}]}


def _named(simulation: Mapping[str, Any], one: str) -> tuple[str, str]:
    """(definition, name) of a thing a line puts in: a pack row's id, or a definition."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    row = next((row for row in M.pack(simulation) if one in (M.item_id(row), M.definition_of(row))), {})
    of = M.definition_of(row) if row else one
    return of, _s(row.get("name")) or _s(definition(simulation, of).get("name")) or of


def _goes_in_anyway(simulation: Mapping[str, Any], made: Mapping[str, Any], definition_id: str) -> bool:
    """Whether a thing is one of the piece's own goods or exact inputs: naming it changes nothing."""
    return (definition_id in made["items"] or M.group_of(simulation, definition_id) in made["units"]
            or parts.GROUP in made["units"] and parts.is_part(simulation, definition_id))


def put_in(simulation: Mapping[str, Any], made: Mapping[str, Any], things: tuple[str, ...]) -> dict[str, Any]:
    """The recipe ``made`` with the special material among ``things`` in it (``special``: its definition, its name and
    what it gives), the goods it stands in for left out and the mark on the row; ``stopped`` says why it can't be."""
    from app.apps.rpg.rules.interactions.gear_items import value_of

    chosen: list[tuple[str, str, dict[str, Any]]] = []
    for one in dict.fromkeys(filter(None, things)):
        of, name = _named(simulation, one)
        row = row_of(simulation, of)
        if row:
            chosen.append((of, name, row))
        elif not _goes_in_anyway(simulation, made, of):
            return {**made, "stopped": f"{name} leaves no mark on a piece and isn't among what {made['name']} is made of."}
    if not chosen:
        return dict(made)
    if len(chosen) > 1:
        return {**made, "stopped": f"One such material goes into a piece: {chosen[0][1]} or {chosen[1][1]}, not both."}
    of, name, row = chosen[0]
    trade, gives = made["trade"], _s(row.get("gives"))
    if not M.carried_of(simulation, of):
        return {**made, "stopped": M.has_on_told(name) if M.has_on(simulation, of) else f"You carry no {name}."}
    if made["shots"] or not fits(row, made["kind"]) or not props.allowed(made["kind"], gives):
        return {**made, "stopped": f"{name} is of no use in {made['name']}."}
    if trade not in T.held(simulation) or T.level(simulation, trade) == C.LEARNING:
        return {**made, "stopped": f"To work {name} into a piece you have to be able in {T.word(simulation, trade)}."}
    group = _s(row.get("group")) or max(sorted(made["bases"]), key=lambda one: made["units"].get(one, 0), default="")
    if group and group not in made["units"]:
        return {**made, "stopped": f"{name} stands in for {group}, and {made['name']} has none in it."}
    marked = _marked(_d(made["row"].get("gear")), gives)
    if marked is None:
        return {**made, "stopped": f"{made['name']} has no room for what {name} would give it."}
    worth = value_of(simulation, M.carried_of(simulation, of)[0])
    units = dict(made["units"])
    if group:  # as much of the goods as it is said to stand for and is worth: the piece stays paid for (5.1)
        pays = worth // max(1, _i(made["bases"].get(group)))
        units[group] -= min(units[group], pays, _i(row.get("units")) or pays)
    return {**made, "row": {**made["row"], "gear": marked}, "units": {key: count for key, count in units.items() if count},
            "items": {**made["items"], of: made["items"].get(of, 0) + 1},
            "special": {"definition_id": of, "item_id": M.item_id(M.carried_of(simulation, of)[0]), "name": name, "gives": gives, "told": mark_told(gives)}}


__all__ = ["MATERIAL", "carried", "element_of", "fits", "mark_told", "put_in", "row_of"]

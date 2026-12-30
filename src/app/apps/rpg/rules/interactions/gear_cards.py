"""What the play screen shows of a carried thing and of the hero's gear (docs/rpg/design/gear-and-items.md, section 9).
Pure, and all from code: no model call.

- ``card``: an item's kind and rarity, its numbers for the wearer now and in full with the level they come at, its
  handling, its properties and what each gives, its use, and how it compares with what is worn in its place.
- ``compare``: every gain and loss against what is worn in the same place, by the numbers the hero gets now ("+2
  damage, -1 initiative against your Iron Dagger"). A shop's listing compares an offer as it would be made now.
- ``sheet``: the totals fights and checks use, and where each comes from.
- ``told``: the short facts a rule's line gives the narrator ("rare sword; keen: accuracy +1"), so its claims about
  gear can be checked by subject (Q-14).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.combat import quickened
from app.apps.rpg.rules import action_points as points, settings, survival
from app.apps.rpg.rules.illness_kits import KITS
from app.apps.rpg.rules.interactions import ammunition, gear, gear_properties
from app.apps.rpg.rules.interactions.equipment_runtime import (
    BARE_HANDS, FOCUS_MANA, TOOL_HELPS, gear_of, project_equipment_stats, tool_help, worn_pieces,
)
from app.apps.rpg.foundation.state.reads import clock as _clock
from app.apps.rpg.foundation.state.reads import hero_level as _level

STAT_WORDS = {"armor": "armour", "accuracy_bonus": "accuracy", "defense_bonus": "defence",
              "initiative_bonus": "initiative", "range": "range", "armor_pierce": "armour piercing",
              "stealth_penalty": "stealth"}
HANDLING_WORDS = {"two_handed": "two-handed", "slow": "slow", "crushing": "crushing", "ranged": "ranged",
                  "thrown": "thrown"}
TOLD_RARITIES = ("uncommon", "rare", "epic", "legendary")  # a line names these (section 9); common goes unsaid
_TARGET_WORDS = {"accuracy": "accuracy", "defense": "defence", "points": "points a turn"}
_ORDER = ("armor", "accuracy_bonus", "defense_bonus", "initiative_bonus", "range", "armor_pierce", "stealth_penalty")


def signed(value: int) -> str:
    return f"+{value}" if value >= 0 else f"-{abs(value)}"


def _check_words(check: str) -> str:
    return f"{check.replace('_', ' ')} checks"


def _target_words(target: str) -> str:
    return _TARGET_WORDS.get(target) or _check_words(target)


def numbers_text(stats: Mapping[str, Any]) -> list[str]:
    """A table row's numbers as the card says them: "damage 1-3", "armour 2", "accuracy +1", "stealth -2"."""
    out = [f"damage {int(stats['damage_min'])}-{int(stats['damage_max'])}"] if "damage_max" in stats else []
    for key in _ORDER:
        value = int(stats.get(key) or 0)
        if key == "range":
            out += [f"range {value}"] if value > 1 else []
        elif key == "armor" and value:
            out.append(f"armour {value}")
        elif key == "armor_pierce" and value:
            out.append(f"armour piercing {value}")
        elif key == "stealth_penalty" and value:
            out.append(f"stealth -{value}")
        elif value:
            out.append(f"{STAT_WORDS[key]} {signed(value)}")
    return out


def property_text(name: str, strength: int) -> tuple[str, str]:
    """A property's name as the card says it, and what it gives at ``strength``."""
    prop = gear_properties.PROPERTIES.get(name)
    if name.startswith("material:"):
        return name.removeprefix("material:"), "what it is made of"
    if prop is None:
        return name.replace("_", " "), ""
    if prop.kind == "combat":
        return name, f"{STAT_WORDS[prop.stat]} {signed(strength)}"
    if prop.kind == "checks":
        label = name.removeprefix("check:").replace("_", " ")
        return label, f"{' and '.join(check.replace('_', ' ') for check in prop.checks)} checks {signed(strength)}"
    if prop.kind == "ward":
        return "ward", f"half the chance of catching {KITS[name.removeprefix('wards:')].name} from those about you"
    if prop.kind == "resist":
        kind = name.removeprefix("resists:")
        return f"{kind} resistance", f"half the harm {kind} does you in a fight"
    if prop.kind == "points":
        return "quickness", "a point more in every turn of a fight"
    if prop.kind == "reserve":
        pool = name.removeprefix("reserve:")
        return f"{pool} reserve", f"{pool} +{strength}%"
    return ("unique", "one of a kind") if name == "unique" else (name, "")


def use_text(use: Mapping[str, Any], kind: str = "") -> str:
    """A used-up thing's effect as the card says it."""
    effect, _, target = _s(use.get("effect")).partition(":")
    if effect == "heal":
        return f"heals {int(use.get('share') or 0)}% of your health and closes a wound"
    if effect == "restore" and target:
        return f"restores {int(use.get('share') or 0)}% of your {target}"
    if effect == "boost" and target == quickened.TARGET:
        return quickened.words(int(use.get("amount") or 0))
    if effect == "boost" and target:
        return f"{_target_words(target)} +{int(use.get('amount') or 0)} for an hour"
    if effect == "cure":
        return "cures sickness"
    if effect == "throw":
        return f"thrown for {int(use.get('damage_min') or 0)}-{int(use.get('damage_max') or 0)} damage (not yet in fights)"
    if effect == "nourish" or kind in {"food", "drink"}:
        return "eases thirst" if kind == "drink" else "eases hunger"
    return ""


def _properties(snap: Mapping[str, Any], level: int, full_level: int) -> list[dict[str, str]]:
    now, full = gear.bonuses_for(snap, level), gear.bonuses_for(snap, full_level)
    rows = []
    for name in (_s(prop) for prop in _l(snap.get("properties"))):
        label, gives = property_text(name, int(now.get(name, 0)))
        row = {"name": label, "gives": gives}
        if name in full and int(full[name]) != int(now.get(name, 0)):
            row["full"] = property_text(name, int(full[name]))[1]
        rows.append(row)
    return rows


def told(snap: Mapping[str, Any], *, always: bool = False) -> str:
    """The facts a line gives the narrator about an item (section 9): its rarity and kind, each property and what it
    gives, its material, its use. Empty for plain things, and for a common thing with nothing more to say unless
    ``always`` (the facts the narrator's claims are checked against)."""
    kind_name = _s(snap.get("kind"))
    kind = gear.kind_of(kind_name)
    rarity = _s(snap.get("rarity")) or "common"
    if not kind_name or kind.family == gear.PLAIN or (
            not always and rarity not in TOLD_RARITIES and not _l(snap.get("properties"))):
        return ""
    level = int(snap.get("level") or 1)
    parts = [f"{rarity} {kind_name.replace('_', ' ')}".strip()]
    for name in (_s(prop) for prop in _l(snap.get("properties"))):
        label, gives = property_text(name, int(gear.bonuses_for(snap, level).get(name, 0)))
        parts.append(f"{label}: {gives}" if gives and name != "unique" else label)
    if _s(snap.get("material")):
        parts.append(_s(snap.get("material")))
    if isinstance(snap.get("use"), Mapping):
        parts += [text] if (text := use_text(snap["use"], kind_name)) else []
    return "; ".join(parts)


def named(name: str, snap: Mapping[str, Any]) -> str:
    """An item's name with its facts in brackets when it has any: "Steel Sword (rare sword; keen: accuracy +1)"."""
    facts = told(snap)
    return f"{name} ({facts})" if facts else name


def worn_facts(simulation: Mapping[str, Any]) -> list[str]:
    """The facts of each piece the hero wears, common ones too: what the narrator's claims about the hero's gear are
    checked against on any turn (Q-14, by subject), not only one that loots, buys or puts on a piece."""
    store = {_s(row.get("item_id") or row.get("id")): row for row in _l(_d(_sections.inventory_state_of(
        _d(_sections.player_state_of(simulation)))).get("items")) if isinstance(row, Mapping)}
    return [facts for piece in worn_pieces(simulation)
            if (facts := told(gear_of(simulation, store.get(piece["item_id"], {})), always=True))]


# --- Comparison ------------------------------------------------------------------------------------------------------

def _values(snap: Mapping[str, Any], level: int, slot: str) -> dict[str, int]:
    """What one piece gives its wearer at ``level``: its numbers and its properties' strengths, by what they add to."""
    stats, bonuses = gear.row_for(snap, level), gear.bonuses_for(snap, level)
    weapon = gear.kind_of(_s(snap.get("kind"))).family == gear.WEAPON
    out = {key: int(stats.get(key) or 0) for key in _ORDER if key not in {"range", "armor_pierce"} or weapon}
    if weapon:
        out.update(damage_min=int(stats.get("damage_min") or 1), damage_max=int(stats.get("damage_max") or 1),
                   points=points.weapon_price(_s(snap.get("kind")), snap.get("points")))
    for key, value in gear_properties.combat_of(bonuses).items():
        out[key] = out.get(key, 0) + value
    for check, value in gear_properties.checks_of(bonuses).items():
        out[f"check:{check}"] = out.get(f"check:{check}", 0) + value
    for pool, value in gear_properties.reserve_of(bonuses).items():
        out[f"reserve:{pool}"] = out.get(f"reserve:{pool}", 0) + value
    if _s(snap.get("kind")) == "focus" and slot == "tool":
        out["reserve:mana"] = out.get("reserve:mana", 0) + FOCUS_MANA
    return out


def _summed(rows: Iterable[Mapping[str, int]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in rows:
        for key, value in row.items():
            if key in {"damage_min", "damage_max", "points"}:
                out[key] = value  # one weapon at a time
            else:
                out[key] = out.get(key, 0) + int(value)
    return out


def _changes(before: Mapping[str, int], after: Mapping[str, int], weapon_place: bool) -> list[str]:
    out: list[str] = []
    if weapon_place:
        low_b, high_b = before.get("damage_min", BARE_HANDS["damage_min"]), before.get("damage_max", BARE_HANDS["damage_max"])
        low_a, high_a = after.get("damage_min", BARE_HANDS["damage_min"]), after.get("damage_max", BARE_HANDS["damage_max"])
        if (low_a - low_b) == (high_a - high_b) and low_a != low_b:
            out.append(f"{signed(low_a - low_b)} damage")
        elif (low_a, high_a) != (low_b, high_b):
            out.append(f"damage {low_a}-{high_a} (from {low_b}-{high_b})")
        was, now = before.get("points", points.BARE_HANDS), after.get("points", points.BARE_HANDS)
        if was != now:  # what a blow costs weighs as much as what it does (action-points.md, 8)
            out.append(f"{now} points a blow (from {was})")
    keys = [*_ORDER, *sorted(key for key in {*before, *after} if ":" in key)]
    for key in keys:
        delta = int(after.get(key, 0)) - int(before.get(key, 0))
        if key == "range" and weapon_place:  # bare hands reach 1
            delta = int(after.get(key) or 1) - int(before.get(key) or 1)
        if not delta:
            continue
        if key == "stealth_penalty":
            out.append(f"{signed(-delta)} stealth")
        elif key.startswith("check:"):
            out.append(f"{signed(delta)} {_check_words(key.removeprefix('check:'))}")
        elif key.startswith("reserve:"):
            out.append(f"{signed(delta)}% {key.removeprefix('reserve:')}")
        else:
            out.append(f"{signed(delta)} {STAT_WORDS[key]}")
    return out


def compare(simulation: Mapping[str, Any], snap: Mapping[str, Any], *, item_id: str = "") -> dict[str, Any]:
    """Every gain and loss from putting on ``snap`` against what is worn in its place now, for the hero at their level
    (section 9): what it replaces, a two-handed weapon's shield or a shield's two-handed weapon included. Empty for a
    thing with no place, or the piece itself when it is worn."""
    kind = gear.kind_of(_s(snap.get("kind")))
    slot = kind.slot
    if not slot:
        return {}
    level = _level(simulation)
    pieces = worn_pieces(simulation)
    if item_id and any(piece["item_id"] == item_id for piece in pieces):
        return {}
    two_handed = "two_handed" in _l(snap.get("handling"))
    replaced = [piece for piece in pieces if piece["slot"] == slot
                or slot == "main_hand" and two_handed and piece["slot"] == "off_hand"
                or slot == "off_hand" and piece["slot"] == "main_hand" and "two_handed" in piece["handling"]]
    store = {_s(row.get("item_id") or row.get("id")): row for row in _l(_d(_sections.inventory_state_of(
        _d(_sections.player_state_of(simulation)))).get("items")) if isinstance(row, Mapping)}
    before = _summed(_values(gear_of(simulation, store.get(piece["item_id"], {})), level, piece["slot"])
                     for piece in replaced)
    after = _values(snap, level, slot)
    weapon_place = slot == "main_hand" or any(piece["slot"] == "main_hand" for piece in replaced)
    if slot == "off_hand" and any(piece["slot"] == "main_hand" for piece in replaced):
        after = {**after, "damage_min": BARE_HANDS["damage_min"], "damage_max": BARE_HANDS["damage_max"]}
    changes = _changes(before, after, weapon_place)
    names = [piece["name"] for piece in replaced if piece["name"]]
    if not changes and not replaced:  # a tool with no numbers into an empty hand: nothing to weigh
        return {}
    against = (f"your {' and your '.join(names)}" if names else "bare hands" if slot == "main_hand" else "nothing worn")
    text = (f"{', '.join(changes)} against {against}" if changes else f"no change against {against}")
    return {"against": against, "changes": changes, "text": text}


def price_text(simulation: Mapping[str, Any], snap: Mapping[str, Any]) -> str:
    """What a blow with a weapon costs, and what that means for this hero (action-points.md, 8): "3 points a shot ·
    2 shots a turn"; "" for what isn't one."""
    from app.apps.rpg.rules.combat import hero_turn

    kind = gear.kind_of(_s(snap.get("kind")))
    if kind.family != gear.WEAPON:
        return ""
    price, word = points.weapon_price(kind.name, snap.get("points")), "shot" if "ranged" in kind.handling else "blow"
    often = sum(amount for _, amount in hero_turn.parts(simulation)) // price
    return f"{price} points a {word} · {often} {word}{'' if often == 1 else 's'} a turn"


def shots_text(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """What a weapon shoots and how many the hero has (ammunition.md, 9): "Arrows · 14", marked low at a few; that it
    needs none; "" for one that doesn't shoot, or where shots aren't counted."""
    from app.apps.rpg.rules.combat import shots

    if not settings.ammunition_counted(simulation) or _s(_d(item.get("gear")).get("kind")) not in ammunition.SHOOTING:
        return ""
    kind = ammunition.taken_by(simulation, item)
    if kind is None:
        return "Needs no ammunition"
    left = ammunition.count(simulation, kind.id)
    return f"{kind.many[:1].upper()}{kind.many[1:]} · {left}{' · low' if left <= shots.LOW else ''}"


# --- The card --------------------------------------------------------------------------------------------------------

def card(simulation: Mapping[str, Any], item: Mapping[str, Any], *, use: Mapping[str, Any] | None = None,
         level: int = 0) -> dict[str, Any]:
    """A carried thing's card (section 9); ``use``, what using it does when it is used up (the item rule's reading). With a
    ``level`` it is for somebody else of that level, a companion: nothing in it is reckoned from the hero."""
    snap = gear_of(simulation, item)
    kind_name = _s(snap.get("kind"))
    if not kind_name:
        return {}
    kind = gear.kind_of(kind_name)
    out: dict[str, Any] = {"kind": kind_name.replace("_", " ")}
    if kind.family != gear.PLAIN and _s(snap.get("rarity")):
        out["rarity"] = _s(snap["rarity"])
    if snap.get("unique"):
        out["unique"] = True
    if snap.get("table"):
        wearer, own = level or _level(simulation), int(snap.get("level") or 1)
        now = numbers_text(gear.row_for(snap, wearer))
        if now:
            out["now"] = now
        full_level = max(own, wearer)
        full = numbers_text(gear.row_for(snap, full_level))
        if full_level > wearer and (full != now or gear.bonuses_for(snap, full_level) != gear.bonuses_for(snap, wearer)):
            out.update(full=full, full_level=full_level)
        properties = _properties(snap, wearer, full_level)
        if properties:
            out["properties"] = properties
    handling = [HANDLING_WORDS.get(_s(word), _s(word)) for word in _l(snap.get("handling"))]
    if handling:
        out["handling"] = handling
    if _s(snap.get("material")):
        out["material"] = _s(snap["material"])
    used_up = kind.family == gear.USED_UP
    said = use_text(use if use is not None else _d(snap.get("use")), kind_name) if used_up else ""
    if said:
        out["use"] = said
    return out if level else {**out, **_for_the_hero(simulation, item, snap)}


def _for_the_hero(simulation: Mapping[str, Any], item: Mapping[str, Any], snap: Mapping[str, Any]) -> dict[str, Any]:
    """What a card says that is the hero's alone: a blow's price in their turn, their shots, how it compares with what they
    wear, and whose order it is."""
    out: dict[str, Any] = {}
    priced = price_text(simulation, snap)
    if priced:
        out["price"] = priced
    shots = shots_text(simulation, item)
    if shots:
        out["ammunition"] = shots
    compared = compare(simulation, snap, item_id=_s(item.get("item_id") or item.get("id")))
    if compared:
        out["compare"] = compared
    if item.get("made_for"):
        from app.apps.rpg.rules.crafts.orders import for_whom

        if whom := for_whom(simulation, item):  # ordered of the hero, while the order is open (professions.md, 9)
            out["made_for"] = whom
    return out


# --- The sheet -------------------------------------------------------------------------------------------------------

def sheet_row(label: str, total: str, sources: Iterable[tuple[str, int]]) -> dict[str, Any]:
    return {"label": label, "total": total, "from": [{"name": name, "amount": signed(amount)} for name, amount in sources]}


def sheet(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The totals fights and checks use and where each comes from (section 9): the fight's own sums
    (``fight.hero_parts``) with the boosts running now, and what gear adds to each check (worn properties, the best
    carried tool, a running boost, and armour's cost to sneaking)."""
    from app.apps.rpg.rules.combat import hero_turn
    from app.apps.rpg.rules.combat.fighters import hero_parts

    parts = hero_parts(simulation)
    stats = _d(project_equipment_stats(simulation).get("stats"))
    weapon = next((piece for piece in worn_pieces(simulation)
                   if gear.kind_of(piece["kind"]).family == gear.WEAPON), None)
    added = sum(amount for _, amount in parts["damage"])
    low, high = int(stats.get("damage_min") or 1), int(stats.get("damage_max") or 1)
    weapon_name = weapon["name"] if weapon else "bare hands"
    damage = {"label": "damage", "total": f"{low + added}-{high + added}",
              "from": [{"name": weapon_name, "amount": f"{low}-{high}"},
                       *({"name": name, "amount": signed(amount)} for name, amount in parts["damage"])]}
    fights = [damage]
    for label, part, target in (("accuracy", "accuracy", "accuracy"), ("defence", "defence", "defense"),
                                ("initiative", "initiative", ""), ("armour", "armour", "")):
        boosted = survival.boost(simulation, target) if target else 0
        sources = [*parts[part], *([("a running boost", boosted)] if boosted else [])]
        fights.append(sheet_row(label, str(sum(amount for _, amount in sources)), sources))
    made_of = hero_turn.parts(simulation)  # the points of a turn, and the next one dexterity gives (action-points.md, 8)
    fights.append({**sheet_row("points a turn", str(sum(amount for _, amount in made_of)),
                          [(points.SOURCE_WORDS.get(source, source), amount) for source, amount in made_of]),
                   "next": points.next_from_dexterity(survival.effective_attribute(simulation, "dexterity"))})
    from app.apps.rpg.rules.combat.offers import ammunition_view

    shooting = ammunition_view(simulation, _d(_sections.combat_state_of(simulation)))  # ammunition.md, 9
    if shooting:
        fights.append({"label": "ammunition", "total": f"{shooting['text']}{' · low' if shooting['low'] else ''}", "from": []})
    checks: dict[str, list[tuple[str, int]]] = {}
    for piece in worn_pieces(simulation):
        for check, value in gear_properties.checks_of(piece["bonuses"]).items():
            checks.setdefault(check, []).append((piece["name"], value))
    for check in TOOL_HELPS:
        value, name = tool_help(simulation, check)
        if value:
            checks.setdefault(check, []).append((name, value))
    for row in survival.effects_now(simulation, _clock(simulation)):
        target = _s(row.get("kind")).removeprefix(survival.BOOST)
        if survival.is_boost(row.get("kind")) and target not in _TARGET_WORDS:
            checks.setdefault(target, [])
    for check in list(checks):
        boosted = survival.boost(simulation, check)
        checks[check] += [("a running boost", boosted)] if boosted else []
    penalty = int(stats.get("stealth_penalty") or 0)
    if penalty:
        checks.setdefault("sneak", []).append(("armour", -penalty))
    return {"fights": fights,
            "checks": [sheet_row(_check_words(check), signed(sum(amount for _, amount in sources)), sources)
                       for check, sources in sorted(checks.items()) if sources]}


__all__ = ["HANDLING_WORDS", "STAT_WORDS", "TOLD_RARITIES", "card", "compare", "named", "numbers_text", "property_text",
           "sheet", "sheet_row", "signed", "told", "use_text", "worn_facts"]

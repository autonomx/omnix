"""What the play screen shows of the state, written again after the state changes: the party, regard, standing, gear."""
from __future__ import annotations

from typing import Any

from . import facts_book as _facts_book
from .bond import tier
from .affection import STAGE_WORDS, romance_held
from .member_path import PICKS, picks_taken, picks_waiting, power_back_at, powers_held
from .changes import standing_band

from .reduce_writer import _FACTS, _INTRIGUE, _items, _key, _member_gear, _PLAYER, _quantity, _STORE, _WORLD, _Writer

NEED_MOST = 100  # a need never rises past this (rules/survival.py SURVIVAL_MAX)
# A member's needs in words on the party card, at survival's warning and critical points (rules/survival.py)
_MEMBER_NEED_WORDS = (("hunger", "hungry", "starving"), ("thirst", "thirsty", "parched"), ("fatigue", "weary", "exhausted"))


def member_need_words(row: dict) -> list[str]:
    """How a member's body stands in words (party.md, 4), never numbers: hungry or starving, thirsty or parched,
    weary or exhausted."""
    needs = row.get("needs") if isinstance(row.get("needs"), dict) else {}
    words = []
    for need, warned, worst in _MEMBER_NEED_WORDS:
        value = int(needs.get(need) or 0)
        words += [worst] if value >= 85 else [warned] if value >= 60 else []
    return words
# Where gear is worn (the store's slots, which combat reads) and what the play screen's sheet calls each.
SLOT_LABELS = {"main_hand": "Weapon", "off_hand": "Shield", "body": "Armor", "head": "Helmet", "cloak": "Cloak",
               "ring": "Ring", "tool": "Tool"}


def _show_what_has_changed(writer: _Writer) -> None:
    """The sheet's "What has changed" (EV-1): the line of each fact the hero knows, as they know it, and its cause."""
    writer.set(("state", "what_has_changed"), _facts_book.journal_lines(writer.get(_FACTS)))


def _show_standing(writer: _Writer) -> None:
    """The sheet's standing with each group (EV-1): its name, the value, and the band the player reads."""
    groups = writer.get(("simulation_state", "world_model", "groups")) or {}
    writer.set(("state", "group_standing"), [
        {"group_id": group, "name": str((groups.get(group) or {}).get("name") or group) if isinstance(groups, dict) else group,
         "standing": int(value), "band": standing_band(int(value))}
        for group, value in sorted((writer.get(("simulation_state", "group_standing")) or {}).items())])


def _show_cooldowns(writer: _Writer) -> None:
    """The play screen's cooldowns: the hero's turns left before each ability is ready again."""
    played = writer.get(("state", "played_turns"))
    turn = int((writer.get(("state", "turn_count")) if played is None else played) or 0)
    ready = writer.get(("state", "ability_state", "ready_at")) or {}
    writer.set(("state", "ability_state", "cooldowns"),
               {str(ability_id): int(at) - turn - 1 for ability_id, at in ready.items() if int(at) - turn - 1 > 0})


def _show_party(writer: _Writer) -> None:
    """The play screen's party: each companion's name, role and health, as the simulation holds them (a companion who
    joined in play was in the simulation's party only, and the party panel stayed empty)."""
    if not isinstance(writer.get(("state",)), dict):
        return
    companions = [row for row in writer.get(_PLAYER + ("party_state", "companions")) or () if isinstance(row, dict)]
    relations = writer.get(("simulation_state", "relationship_state"))
    relations = relations if isinstance(relations, dict) else {}

    def trust(npc_id: str) -> int:
        row = relations.get(npc_id)
        return int((row.get("trust") or row.get("score") or 0) if isinstance(row, dict) else 0)

    places = writer.get(_WORLD + ("locations",))
    places = places if isinstance(places, dict) else {}

    def place(location_id: str) -> str:
        row = places.get(location_id)
        return str((row.get("name") if isinstance(row, dict) else "") or location_id)

    from app.apps.rpg.foundation.state import captives_book as _captives_book

    captives = _captives_book.held(writer.get(_INTRIGUE))

    def away(row: dict[str, Any]) -> dict[str, Any]:
        """Where a member who isn't with the hero is: waiting, or held, and that only as far as the hero knows."""
        if not row.get("waiting_at"):
            return {}
        held = captives.get(str(row.get("npc_id") or ""))
        if held is None:
            return {"waiting": place(str(row["waiting_at"]))}
        where = place(str(held.get("place_id") or "")) if held.get("known") else str(held.get("told_as") or "")
        return {"held": True, **({"held_at": where} if where else {})}

    now = int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0)
    # A member's bond in words, never the number (party.md, 2, Q-164), a hireling's offer to stay unpaid, and where
    # one told to wait is waiting (party.md, 3).
    writer.set(("state", "party"), [
        {"npc_id": str(row.get("npc_id") or ""), "name": str(row.get("name") or row.get("npc_id") or ""),
         "class": str(row.get("role") or "companion"), "role": str(row.get("role") or "companion"),
         "hp": row.get("hp"), "max_hp": row.get("max_hp"), "kind": str(row.get("kind") or "companion"),
         **({"level": int(row["level"])} if row.get("level") else {}),
         "wage": int(row.get("wage") or 0), "bond": tier(trust(str(row.get("npc_id") or ""))),
         "offer": row.get("offer_made") is True,
         **away(row),
         **({"body": words} if (words := member_need_words(row)) else {}),
         **({"path": taken} if (taken := [pick["pick"] for pick in picks_taken(row) if pick["pick"] in PICKS]) else {}),
         **({"powers": [_power_shown(row, power, now) for power in held]} if (held := powers_held(row)) else {}),
         **({"learn": len(waiting)} if (waiting := picks_waiting(row)) else {}),
         **({"choose_own": True} if row.get("choose_own") is True else {}),
         **({"gear": gear} if (gear := _gear_shown(row)) else {}),
         **({"romance": words} if (words := _romance_shown(writer, relations, str(row.get("npc_id") or ""))) else {})}
        for row in companions])


def _power_shown(row: dict[str, Any], power: dict[str, Any], now: int) -> dict[str, Any]:
    """A member's power on their card (powers.md, 8): what it is in the world's words, and whether today's use of it
    outside a fight is gone."""
    return {"ability_id": str(power["ability_id"]), "name": str(power.get("name") or power["ability_id"]),
            "description": str(power.get("description") or ""), "told": dict(power.get("told") or {}),
            **({"used_today": True} if power_back_at(row, str(power["ability_id"])) > now else {})}


def _romance_shown(writer: _Writer, relations: dict[str, Any], npc_id: str) -> str:
    """A member's romance with the hero, for their card (party.md, 10): its stage in words, and from ``interested``
    on, whether they'd want to be the only one (the author's or the profile's ``exclusive``; no value is yes), so the
    hero knows before courting. Nothing at no stage."""
    stage = romance_held(relations.get(npc_id)).get("stage")
    if stage not in STAGE_WORDS or writer.get(("simulation_state", "campaign_rules", "settings", "romance")) == "off":
        return ""
    authored = writer.get(_WORLD + ("npcs", npc_id, "profile"))
    held = writer.get(("simulation_state", "npc_profiles", npc_id))
    exclusive = next((row.get("exclusive") for row in (authored, held)
                      if isinstance(row, dict) and isinstance(row.get("exclusive"), bool)), True)
    return f"{STAGE_WORDS[stage]}. " + ("They'd want to be the only one." if exclusive
                                       else "They don't ask to be the only one.")


def _gear_shown(row: dict[str, Any]) -> list[dict[str, Any]]:
    """What a member wears, for their card: the slot, the name, and whether it is the hero's (party.md, 5)."""
    held, worn = _member_gear(row)
    names = {_key(item): item for item in held}
    return [{"slot": slot, "name": str(names.get(item_id, {}).get("name") or item_id),
             "lent": names.get(item_id, {}).get("owner") == "hero"} for slot, item_id in sorted(worn.items())]


def _show_regard(writer: _Writer, name: str, trust: int, *, member: bool = False) -> None:
    """The play screen's relationships list: the person's standing with the hero, as the sheet words it; a member's
    by their bond's tier, with the number hidden (party.md, 2)."""
    rows = writer.get(("state", "relationships"))
    if not isinstance(writer.get(("state",)), dict):
        return
    rows = [dict(row) for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    stance = "Friendly" if trust >= 50 else "Hostile" if trust <= -50 else "Wary" if trust < 0 else "Neutral"
    entry = ({"name": name, "stance": tier(trust).capitalize(), "member": True} if member
             else {"name": name, "stance": stance, "score": trust})
    rows = [entry if row.get("name") == name else row for row in rows]
    writer.set(("state", "relationships"), rows if entry in rows else [*rows, entry])


def _show_dead(writer: _Writer, name: str) -> None:
    """The relationships list: a person the hero killed is shown dead, without a standing (Q-182)."""
    rows = writer.get(("state", "relationships"))
    if not isinstance(rows, list) or not any(isinstance(row, dict) and row.get("name") == name for row in rows):
        return
    writer.set(("state", "relationships"), [{"name": name, "stance": "Dead", "dead": True}
                                            if isinstance(row, dict) and row.get("name") == name else row
                                            for row in rows])


def _show_worn(writer: _Writer, slot: str, name: str) -> None:
    """The sheet's list of worn gear, as the store has it (``name`` empty: the slot is bare)."""
    sheet = writer.get(("state", "player"))
    if not isinstance(sheet, dict):
        return
    label = SLOT_LABELS.get(slot, slot.replace("_", " ").title())
    worn = [dict(row) for row in sheet.get("equipment") or () if isinstance(row, dict)
            and str(row.get("slot") or "").casefold() != label.casefold()]
    writer.set(("state", "player", "equipment"), [*worn, {"slot": label, "name": name}] if name else worn)


def _unequip_gone(writer: _Writer) -> None:
    """Gear no longer carried is no longer worn."""
    equipment = writer.get(_STORE + ("equipment",))
    if not isinstance(equipment, dict) or not equipment:
        return
    carried = {_key(item) for item in _items(writer) if _quantity(item) > 0}
    for slot, item_id in list(equipment.items()):
        if str(item_id) not in carried:
            equipment = {key: value for key, value in equipment.items() if key != slot}
            writer.set(_STORE + ("equipment",), equipment)
            _show_worn(writer, slot, "")


def _show_progression(writer: _Writer, *, xp: int, xp_to_next: int | None = None, level: int | None = None) -> None:
    """The play screen's sheet shows the hero's experience and level as the simulation keeps them."""
    sheet = writer.get(("state", "player"))
    if not isinstance(sheet, dict):
        return
    meter = raw_xp if isinstance(raw_xp := sheet.get("xp"), dict) else {}
    writer.set(("state", "player", "xp"), {**meter, "current": xp,
                                           "max": xp_to_next or int(meter.get("max") or 0) or 100})
    if level is not None:
        writer.set(("state", "player", "level"), level)

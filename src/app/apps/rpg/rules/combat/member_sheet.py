"""A companion's own sheet, for the Inventory and Character panels (docs/rpg/design/after-hollowmere-plan.md, section 8):
what their numbers in a fight are and where each comes from, the checks they help with, their path, and what they hold and
could be handed. Pure.

Every number is asked of the functions the fight itself uses (``combat.fighters``), so the sheet can't disagree with it.
For one who isn't with the hero ``away`` tells how they were when last seen (``foundation/state/parting``), and no more.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, pronouns
from app.apps.rpg.foundation.state.bond import AT_EASE, at_least
from app.apps.rpg.foundation.state.member_path import (
    PATH_LEVELS, PICK_HEALTH, POWER_PICK, pick_count, picks_taken, powers_held,
)
from app.apps.rpg.foundation.state.parting import LAST_SEEN
from app.apps.rpg.foundation.state.party_book import held_members, member
from app.apps.rpg.foundation.state.reads import (
    MINUTES_PER_DAY, clock, fighting, hero_location, party_of, quest_id_of, quest_rows,
)
from app.apps.rpg.foundation.state.reducer import member_need_words
from app.apps.rpg.foundation.state.world_view import world_view
from app.apps.rpg.rules.callings import HELPS, SCOUT_SEARCH, calling
from app.apps.rpg.rules.combat.companion_arms import offers
from app.apps.rpg.rules.combat.fighters import (
    BLOW_TRAINING, BLOW_WEAPON, blow_parts, calling_numbers, member_accuracy_parts, member_blow, member_health, worn_armor,
)
from app.apps.rpg.rules.combat.shots import matters
from app.apps.rpg.rules.health.words import told as conditions_told
from app.apps.rpg.rules.interactions.equipment_runtime import gear_of, project_equipment_stats, worn_snapshots
from app.apps.rpg.rules.interactions.gear import WEAPON, kind_of
from app.apps.rpg.rules.interactions.gear_cards import sheet_row
from app.apps.rpg.rules.interactions.items import MEMBER_SLOTS, item_by_name, member_slot
from app.apps.rpg.rules.party.members import bond
from app.apps.rpg.rules.party.paths import PICK_WORDS
from app.apps.rpg.rules.wording import health_words

SLOTS = tuple(MEMBER_SLOTS.values())  # weapon, armour, trinket
_COUNTED = ("", "a", "two", "three", "four", "five", "six")


def is_away(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    """Whether a member is out of the hero's sight: held, or waiting anywhere but where the hero is."""
    waiting = _s(row.get("waiting_at"))
    return bool(waiting) and (_s(row.get("npc_id")) in held_members(simulation) or waiting != hero_location(simulation))


# --- With the hero ---------------------------------------------------------------------------------------------------

def sheet(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """The whole sheet of a member the hero can see; {} for nobody of the party's, or one who is away. Each thing in it is
    its own row (``item``), which the player's view turns into a card and a picture."""
    row = member(simulation, npc_id)
    if not row or is_away(simulation, row):
        return {}
    level = _level(row)
    # The one waiting beside the hero takes and gives nothing until they come along (``items.hand_to_member``).
    free = not _s(row.get("waiting_at")) and not fighting(simulation)
    checks, note = _checks(simulation, row)
    after = next((mark for mark in PATH_LEVELS if mark > level), 0)
    return {"level": level, **_purpose(simulation, row), "fights": _fights(simulation, row), "checks": checks,
            **({"checks_note": note} if note else {}), "picks": _picks(row), **({"next_pick": after} if after else {}),
            **_things(simulation, row), "from_pack": _from_pack(simulation, row), "can_change": free}


def _level(row: Mapping[str, Any]) -> int:
    return max(1, int(row.get("level") or 1))


def _purpose(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, str]:
    """What a story's recruit is here for, by the quest's own title, once it stands in the hero's log."""
    wanted = _s(row.get("joined_for"))
    title = next((_s(quest.get("title")) for quest in quest_rows(simulation) if wanted and quest_id_of(quest) == wanted), "")
    return {"purpose": f"Here for “{title}”"} if title else {}


def _picks(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    named = {_s(power.get("ability_id")): _s(power.get("name")) for power in powers_held(row)}

    def gives(pick: str) -> str:
        power = pick.removeprefix(POWER_PICK)
        return named.get(power) or power if pick.startswith(POWER_PICK) else PICK_WORDS[pick]

    return [{"level": pick["level"], "gives": gives(pick["pick"])} for pick in picks_taken(row)]


def _numbers(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """What a fight gives a member as they stand: their blow, armour, chance to hit and what of a foe's armour it cuts."""
    npc_id = _s(row.get("npc_id"))
    stats = _d(project_equipment_stats(simulation, actor_id=npc_id).get("stats"))
    numbers = calling_numbers(world_view(simulation).person(npc_id).row)
    return {"weapon": (int(stats["damage_min"]), int(stats["damage_max"])), "gear_hit": int(stats.get("accuracy_bonus") or 0),
            "blow": member_blow(simulation, npc_id, (int(stats["damage_min"]), int(stats["damage_max"]))),
            "armour": max(numbers["armor"], worn_armor(row)), "calling": numbers,
            "pierce": int(stats.get("armor_pierce") or 0)}


def _fights(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    npc_id, numbers = _s(row.get("npc_id")), _numbers(simulation, row)
    held = next((_s(item.get("name")) for _, item, snap in worn_snapshots(simulation, npc_id)
                 if kind_of(_s(snap.get("kind"))).family == WEAPON), "")
    base, source, harder = blow_parts(simulation, npc_id, numbers["weapon"])
    low, high = numbers["blow"]
    drawn = ("their training" if source == BLOW_TRAINING or not held else held if source == BLOW_WEAPON
             else f"{held}, with their training")
    damage = {"label": "damage", "total": f"{low}-{high}",
              "from": [{"name": drawn, "amount": f"{base[0]}-{base[1]}"},
                       *([{"name": "harder blows", "amount": f"+{harder}"}] if harder else [])]}
    own, worn = numbers["calling"]["armor"], worn_armor(row)
    armour = [("what they wear", worn)] if worn >= own and worn else [("their calling", own)]
    hits = [*member_accuracy_parts(simulation, npc_id), *([("what they hold and wear", numbers["gear_hit"])] if numbers["gear_hit"] else [])]
    return [_health(simulation, row), damage, sheet_row("armour", str(numbers["armour"]), armour),
            sheet_row("defence", str(numbers["calling"]["defense"]), [("their calling", numbers["calling"]["defense"])]),
            sheet_row("chance to hit", f"{sum(amount for _, amount in hits):+d}", hits)]


def _health(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    person = world_view(simulation).person(_s(row.get("npc_id"))).row
    most, own = int(row.get("max_hp") or 0), calling_numbers(person)["hp"]
    levels, picks = member_health(person, _level(row)) - own, pick_count(row, "health") * PICK_HEALTH
    other = most - own - levels - picks  # theirs when they joined: a world may say how hardy someone is
    parts = [("their calling", own), ("their level", levels), ("what they have learned", picks), ("their own", other)]
    return sheet_row("most health", str(most), [part for part in parts if part[1]])


def _checks(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """What they add to the hero's checks (``callings.help_terms``), and why nothing when it is nothing."""
    kinds, close = sorted(HELPS.get(calling(row), ())), at_least(bond(simulation, _s(row.get("npc_id"))), AT_EASE)
    learned, with_hero = pick_count(row, "check"), not _s(row.get("waiting_at"))
    scouts = _s(row.get("stance")) == "scout" and with_hero
    rows: dict[str, list[tuple[str, int]]] = {}
    if close and with_hero:
        rows = {kind: [("their calling", 1), *([("what they have learned", learned)] if learned else [])] for kind in kinds}
    if scouts:
        rows.setdefault("search", []).append(("scouting ahead", SCOUT_SEARCH))
    note = ("" if rows and (close or not kinds) else "Their calling helps with none of your checks." if not kinds
            else "They help with nothing while they wait." if not with_hero
            else f"Once at ease with you they help with {' and '.join(kind.replace('_', ' ') for kind in kinds)}.")
    return [sheet_row(f"{kind.replace('_', ' ')} checks", f"+{sum(amount for _, amount in parts)}", parts)
            for kind, parts in sorted(rows.items())], note


def _things(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """Their three places, and their own spare weapons, armour and trinkets. Anything else of theirs is not told (Q-1143):
    a letter they have said nothing of is theirs to bring up."""
    npc_id = _s(row.get("npc_id"))
    worn = {slot: item for slot, item, _ in worn_snapshots(simulation, npc_id)}
    places = [{"slot": slot, **({"item": worn[slot], "lent": worn[slot].get("owner") == "hero"} if slot in worn else {})}
              for slot in SLOTS]
    ids = {_id(item) for item in worn.values()}
    spare = [{"slot": slot, "item": item} for item in (_d(one) for one in _l(_d(row.get("inventory")).get("items")))
             if _id(item) not in ids and (slot := member_slot(simulation, item)) and not _kept_quiet(item)]
    return {"places": places, "spare": spare}


def _id(item: Mapping[str, Any]) -> str:
    return _s(item.get("item_id") or item.get("id"))


def _kept_quiet(item: Mapping[str, Any]) -> bool:
    """Whether a thing of theirs has more to it than what it is: a quest's, a clue, one the world hides."""
    return bool(matters(item) or item.get("clue") or item.get("secret") is True or item.get("hidden") is True)


def _from_pack(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The things in the pack that fit one of their places, the better ones first, each with what it would change. One the
    panel couldn't name (two of a name: it hands the first), or that they have one of already, is left out."""
    theirs = {_id(_d(item)) for item in _l(_d(row.get("inventory")).get("items"))}
    now, out = _numbers(simulation, row), []
    for offer in offers(simulation, row):
        item = offer.item
        if _id(item) in theirs or item_by_name(simulation, _s(item.get("name"))) != _id(item):
            continue
        after = _numbers(*_wearing(simulation, row, item, offer.slot))
        change, gain = _change(now, after)
        out.append({"slot": offer.slot, "item": item, "change": change,
                    "better": offer.better or offer.slot == "trinket" and gain > 0})
    return sorted(out, key=lambda one: not one["better"])  # each half in its order: a weapon before armour, best first


def _wearing(simulation: Mapping[str, Any], row: Mapping[str, Any], item: Mapping[str, Any],
             slot: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """The campaign, and their row in it, as they would be with a thing on: nothing is written."""
    inventory = _d(row.get("inventory"))
    new = {**row, "inventory": {**inventory, "items": [*_l(inventory.get("items")), {**item, "gear": gear_of(simulation, item)}],
                                "equipment": {**_d(inventory.get("equipment")), slot: _id(item)}}}
    party = party_of(simulation)
    companions = [new if _d(one).get("npc_id") == row.get("npc_id") else one for one in _l(party.get("companions"))]
    player = _d(_sections.player_state_of(simulation))
    return {**simulation, "player_state": {**player, "party_state": {**party, "companions": companions}}}, new


def _change(now: Mapping[str, Any], after: Mapping[str, Any]) -> tuple[str, int]:
    """What a thing would change, in the words of the sheet, and whether it is for the better on the whole."""
    said, gain = [], 0
    if now["blow"] != after["blow"]:
        said.append(f"damage {now['blow'][0]}-{now['blow'][1]} → {after['blow'][0]}-{after['blow'][1]}")
        gain += sum(after["blow"]) - sum(now["blow"])
    for key, label in (("armour", "armour"), ("gear_hit", "chance to hit"), ("pierce", "armour piercing")):
        if now[key] != after[key]:
            moved = after[key] - now[key]
            said.append(f"{label} {now[key]} → {after[key]}" if key == "armour" else f"{label} {moved:+d}")
            gain += moved
    return ", ".join(said) or "no change to their numbers", gain


# --- Away from the hero ----------------------------------------------------------------------------------------------

def away(simulation: Mapping[str, Any], row: Mapping[str, Any], where: str = "") -> dict[str, Any]:
    """What the hero can know of a member out of their sight: ``where`` they are when that is known, how they were when
    the two parted, and nothing of today. Before the note was kept there is only that it isn't known."""
    npc_id = _s(row.get("npc_id"))
    name = _s(row.get("name")) or npc_id
    called = pronouns.of(world_view(simulation).person(npc_id).row)
    object_, now = {pronouns.SHE: ("her", "she is"), pronouns.HE: ("him", "he is"),
                    pronouns.THEY: ("them", "they are")}.get(called, (name, f"{name} is"))
    out: dict[str, Any] = {**({"where": where} if where else {}), "now": f"You don't know how {now} now."}
    seen = _d(row.get(LAST_SEEN))
    if not seen:
        return {"away": out}
    at = int(seen.get("at") or 0)
    hp, called_first = int(seen.get("hp") or 0), name.split()[0]
    stood = health_words(hp, int(seen.get("max_hp") or 0))
    lines = [(f"{called_first} looked {stood}" if hp > 0 else f"{called_first} lay unconscious") if stood else "",
             *member_need_words(seen),
             *conditions_told(simulation, _l(seen.get("conditions")), at)]
    out["seen"] = {"when": f"When you last saw {object_}, {_ago(simulation, at)}:",
                   "lines": [f"{line[:1].upper()}{line[1:]}" for line in lines if line],
                   "gear": [{"name": _s(_d(worn).get("name")), "lent": _d(worn).get("lent") is True} for worn in _l(seen.get("gear"))]}
    return {"level": _level(seen), "picks": _picks({**row, "picks": seen.get("picks") or []}), "away": out}


def _ago(simulation: Mapping[str, Any], at: int) -> str:
    """How long ago a minute was, by the days the hero has slept through."""
    days = clock(simulation) // MINUTES_PER_DAY - at // MINUTES_PER_DAY
    if days <= 1:
        return "yesterday" if days == 1 else "earlier today"
    if days < 14:
        return f"{_COUNTED[days]} days ago" if days < len(_COUNTED) else f"{days} days ago"
    return f"{days // 7} weeks ago"


__all__ = ["SLOTS", "away", "is_away", "sheet"]

"""Reductions of the party: companions, their gear and orders, and what the hero's people feel."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from .bond import HISTORY_KEPT
from .affection import AFFECTION_MOST, QUIET_DAY, ROMANCE_KEPT, affection_held, romance_default, romance_held
from app.apps.rpg.foundation.state.captives_book import held as held_now
from .member_path import HARDER_MOST, PICK_HEALTH, POWER_PICK, POWERS_MOST, pick_count, picks_taken, picks_waiting, powers_held
from .changes import (
    CompanionFlagged, CompanionJoined, CompanionKindChanged, CompanionDied, CompanionLeft, CompanionPaid,
    CompanionWageMissed, CompanionOrdered, PartyReacted, PairRegardChanged, UltimatumAnswered, UltimatumOpened,
    PersonFinished, YieldedSettled, CompanionReturned, CompanionEquipped, CompanionGearReturned, CompanionLevelled,
    CompanionPicked, MemberPowerUsed, MemberNeedsChanged, PersonDied, CompanionHpChanged, RegardChanged,
    AffectionChanged, RomanceEnded, RomanceScene, RomanceStageChanged,
)

from .parting import forgotten, noted
from .reduce_health import _health_moved
from .reduce_intrigue import _held_is_out, _regard_of_a_guise
from .reduce_shown import _show_dead, _show_party, _show_regard, _show_worn, NEED_MOST
from .reduce_table import writes
from .reduce_writer import (
    _INTRIGUE, _d_inventory, _items, _key, _member_gear, _member_row, _PLAYER, _put, _STORE, _take, _unowned, _WORLD, _write_items,
    _Writer, ChangeRejected,
)


# The party's companions: who is in it, what they carry, are paid and are told to do.
@writes(CompanionLevelled)
def _companion_levelled(writer: _Writer, change: CompanionLevelled) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    if not any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is not in the party")

    def grown(row: dict) -> dict:
        rise = change.max_hp - int(row.get("max_hp") or change.max_hp)
        return {**row, "level": change.level, "max_hp": change.max_hp,
                "hp": max(0, min(change.max_hp, int(row.get("hp") or 0) + max(0, rise)))}

    party["companions"] = [grown(row) if row.get("npc_id") == change.npc_id else row for row in companions]
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionEquipped)
def _companion_equipped(writer: _Writer, change: CompanionEquipped) -> None:
    party, companions, row = _member_row(writer, change.npc_id)
    held, worn = _member_gear(row)
    if any(_key(item) == change.item_id for item in held):
        raise ChangeRejected(f"{change.npc_id} already holds {change.item_id}")
    pack = _items(writer)
    taken = _take(pack, change.item_id, 1)
    before = worn.pop(change.slot, None)
    old = next((item for item in held if _key(item) == before), None) if before else None
    if old is not None and old.get("owner") == "hero":  # the hero's goes back; their own stays, put away
        held.remove(old)
        _put(pack, _unowned(old))
    held.append({**taken, "owner": "hero"})
    worn[change.slot] = change.item_id
    row["inventory"] = {**_d_inventory(row), "items": held, "equipment": worn}
    if not any(_key(item) == change.item_id for item in pack):  # the hero no longer wears what left the pack
        hero_worn = dict(writer.get(_STORE + ("equipment",)) or {})
        for slot in [slot for slot, item_id in hero_worn.items() if item_id == change.item_id]:
            hero_worn.pop(slot)
            _show_worn(writer, slot, "")
        writer.set(_STORE + ("equipment",), hero_worn)
    _write_items(writer, pack)
    party["companions"] = companions
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionGearReturned)
def _companion_gear_returned(writer: _Writer, change: CompanionGearReturned) -> None:
    party, companions, row = _member_row(writer, change.npc_id)
    held, worn = _member_gear(row)
    item_id = worn.pop(change.slot, None)
    if not item_id:
        raise ChangeRejected(f"{change.npc_id} wears nothing as {change.slot}")
    item = next((item for item in held if _key(item) == item_id), None)
    if item is not None and item.get("owner") == "hero":
        held.remove(item)
        pack = _items(writer)
        _put(pack, _unowned(item))
        _write_items(writer, pack)
    row["inventory"] = {**_d_inventory(row), "items": held, "equipment": worn}
    party["companions"] = companions
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionPicked)
def _companion_picked(writer: _Writer, change: CompanionPicked) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
    if row is None:
        raise ChangeRejected(f"{change.npc_id} is not in the party")
    if change.level not in picks_waiting(row):
        raise ChangeRejected(f"{change.npc_id} has no pick waiting at level {change.level}")
    if change.pick == "harder" and pick_count(row, "harder") >= HARDER_MOST:
        raise ChangeRejected(f"{change.npc_id} cannot learn to strike harder still")
    row["picks"] = [*picks_taken(row), {"level": change.level, "pick": change.pick}]
    if change.pick.startswith(POWER_PICK):  # a power of the world's tree (powers.md, 8), kept as it is written there
        held = powers_held(row)
        if len(held) >= POWERS_MOST or any(power["ability_id"] == change.power.get("ability_id") for power in held):
            raise ChangeRejected(f"{change.npc_id} cannot learn {change.pick}")
        if change.pick != f"{POWER_PICK}{change.power.get('ability_id')}":
            raise ChangeRejected(f"{change.pick} comes without its own row")
        row["powers"] = [*held, dict(change.power)]
    if change.pick == "health":
        row["max_hp"] = int(row.get("max_hp") or 1) + PICK_HEALTH
        if int(row.get("hp") or 0) > 0:  # one down comes round as the fight says, not by learning
            row["hp"] = int(row["hp"]) + PICK_HEALTH
    if change.by == "them":
        row["choose_own"] = True
    party["companions"] = companions
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(MemberNeedsChanged)
def _member_needs_changed(writer: _Writer, change: MemberNeedsChanged) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    if not any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is not in the party")

    def fed(row: dict) -> dict:
        needs = row.get("needs") if isinstance(row.get("needs"), dict) else {}
        return {**row, "needs": {need: max(0, min(NEED_MOST, int(needs.get(need) or 0) + getattr(change, need)))
                                 for need in ("hunger", "thirst", "fatigue")}}

    party["companions"] = [fed(row) if row.get("npc_id") == change.npc_id else row for row in companions]
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionJoined)
def _companion_joined(writer: _Writer, change: CompanionJoined) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or ()]
    if any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is already in the party")

    if change.npc_id in held_now(writer.get(_INTRIGUE)):
        raise ChangeRejected(f"{change.npc_id} is held")
    if sum(1 for row in companions if not row.get("waiting_at")) >= change.limit:  # active only (party.md, 3)
        raise ChangeRejected("the party is full")
    companions.append({"npc_id": change.npc_id, "name": change.name, "role": change.role, "hp": change.max_hp,
                       "max_hp": change.max_hp, "level": change.level, "status": "active", "follow_mode": "following_player",
                       "kind": change.kind, "wage": change.wage if change.kind == "hireling" else 0,
                       "joined_for": change.joined_for, "joined_at": change.joined_at,
                       "warned_at": 0, "offer_made": False})
    writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
    _health_moved(writer, change.npc_id, joins=True)
    _show_party(writer)


@writes(CompanionDied)
def _companion_died(writer: _Writer, change: CompanionDied) -> None:
    person = writer.get(_WORLD + ("npcs", change.npc_id))
    if not isinstance(person, dict) or person.get("dead") is True:
        raise ChangeRejected(f"{change.npc_id} is no living person of the world")
    _leave_party(writer, change.npc_id)
    writer.set(_WORLD + ("npcs", change.npc_id), {**person, "dead": True})
    _show_dead(writer, str(person.get("name") or change.name))


@writes(CompanionLeft)
def _companion_left(writer: _Writer, change: CompanionLeft) -> None:
    _health_moved(writer, change.npc_id, joins=False)
    _leave_party(writer, change.npc_id)


@writes(CompanionPaid, CompanionWageMissed)
def _companion_paid(writer: _Writer, change: CompanionPaid | CompanionWageMissed) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    if not any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is not in the party")
    paid = isinstance(change, CompanionPaid)
    party["companions"] = [{**row, "paid_day": change.day if paid else row.get("paid_day", 0),
                            "unpaid_days": 0 if paid else int(row.get("unpaid_days") or 0) + 1}
                           if row.get("npc_id") == change.npc_id else row for row in companions]
    writer.set(_PLAYER + ("party_state",), party)


@writes(CompanionFlagged, CompanionKindChanged)
def _companion_flagged(writer: _Writer, change: CompanionFlagged | CompanionKindChanged) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    if not any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is not in the party")
    if isinstance(change, CompanionKindChanged):
        flags: dict[str, Any] = {"kind": change.kind, "offer_made": False,
                                 **({"wage": 0} if change.kind == "companion" else {})}
    else:
        flags = {**({"warned_at": change.warned_at} if change.warned_at is not None else {}),
                 **({"warned_at": 0} if change.unwarned else {}),
                 **({"offer_made": change.offer_made} if change.offer_made is not None else {})}
    party["companions"] = [{**row, **flags} if row.get("npc_id") == change.npc_id else row for row in companions]
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionOrdered)
def _companion_ordered(writer: _Writer, change: CompanionOrdered) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    if not any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is not in the party")
    waits = ({"waiting_at": change.waiting_at, "waiting_since": change.since}
             if change.stance == "stay" and change.waiting_at else {})  # left waiting there (party.md, 3)
    here = str(writer.get(_PLAYER + ("location_id",)) or "")

    def ordered(row: dict) -> dict:
        if change.stance == "strike":  # one turn's target; the standing order stays (party.md, 3)
            kept = {key: value for key, value in row.items() if key != "strike_at"}
            return {**kept, "strike_at": change.target} if change.target else kept
        if change.stance == "power":  # one turn's power, as one turn's target (powers.md, 8)
            kept = {key: value for key, value in row.items() if key != "power_order"}
            given = {"encounter": change.encounter, "round": change.round} if change.encounter else {}  # fight-tactics.md, 8
            return ({**kept, "power_order": {"power": change.power, "target": change.target, **given}}
                    if change.power else kept)
        if change.stance == "hold":  # a square of this fight's; the standing order stays (fight-tactics.md, 8)
            kept = {key: value for key, value in row.items() if key != "hold_at"}
            if change.cell is not None and row.get("stance") == "back":  # to hold is to strike whom they reach
                kept.update(orders="follow", stance="follow")
            return ({**kept, "hold_at": {"encounter": change.encounter, "cell": list(change.cell)}}
                    if change.cell is not None else kept)
        kept = {key: value for key, value in row.items() if key not in ("guards", "hold_at", "comes", "flanks")
                and not (change.stance == "back" and key == "strike_at")}
        guards = {"guards": change.target} if change.stance == "guard" and change.target else {}
        comes = ({"comes": {"encounter": change.encounter, "round": change.round}}  # called back, in a fight on the map
                 if change.stance == "follow" and change.encounter else {})
        flanks = ({"flanks": {"encounter": change.encounter, "foe": change.target}}  # one of this fight's foes, by name
                  if change.stance == "flank" and change.target and change.encounter else {})
        if waits and change.waiting_at != here and row.get("waiting_at", here) == here:  # seen off to somewhere else
            kept = noted(kept, int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0))
        return {**kept, "orders": change.order, "stance": change.stance or row.get("stance", ""),
                **waits, **guards, **comes, **flanks}

    party["companions"] = [ordered(row) if row.get("npc_id") == change.npc_id else row for row in companions]
    writer.set(_PLAYER + ("party_state",), party)
    if waits:
        _show_party(writer)


@writes(MemberPowerUsed)
def _member_power_used(writer: _Writer, change: MemberPowerUsed) -> None:
    """The day's use, outside a fight (powers.md, 8)."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
    if row is None or not any(power["ability_id"] == change.ability_id for power in powers_held(row)):
        raise ChangeRejected(f"{change.npc_id} has no power {change.ability_id}")
    row["power_uses"] = {**(row.get("power_uses") or {}), change.ability_id: {"back_at": change.back_at,
                                                                               **({"turned": True} if change.turned else {})}}
    party["companions"] = companions
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionReturned)
def _companion_returned(writer: _Writer, change: CompanionReturned) -> None:
    """A waiting member comes with the hero again (party.md, 3)."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    row = next((row for row in companions if row.get("npc_id") == change.npc_id), None)
    if row is None or not row.get("waiting_at"):
        raise ChangeRejected(f"{change.npc_id} is not waiting")
    if sum(1 for other in companions if not other.get("waiting_at")) >= change.limit:
        raise ChangeRejected("the party is full")
    party["companions"] = [{**{key: value for key, value in forgotten(other).items() if key not in {"waiting_at", "waiting_since"}},
                            "orders": "follow", "stance": "follow"} if other is row else other
                           for other in companions]
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


@writes(CompanionHpChanged)
def _companion_hp_changed(writer: _Writer, change: CompanionHpChanged) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
    if not any(row.get("npc_id") == change.npc_id for row in companions):
        raise ChangeRejected(f"{change.npc_id} is not in the party")
    party["companions"] = [{**row, "hp": min(change.hp, int(row.get("max_hp") or change.hp))}
                           if row.get("npc_id") == change.npc_id else row for row in companions]
    writer.set(_PLAYER + ("party_state",), party)
    _show_party(writer)


# What the hero's people feel: regard, romance, ultimatums, and those who are gone.
@writes(RegardChanged)
def _regard_changed(writer: _Writer, change: RegardChanged) -> None:
    if change.guise or change.held:
        _regard_of_a_guise(writer, change)
        return
    kept = writer.get(("simulation_state", "relationship_state", change.npc_id))
    # a row first written gets the romance's defaults, as the romance upgrade gives an older one (party.md, 10)
    kept = dict(kept) if isinstance(kept, dict) else {"affection": 0, "romance": romance_default()}
    trust = max(-100, min(100, int(kept.get("trust") or kept.get("score") or 0) + change.delta))
    # The last moves, newest last, for the party tab to say why (party.md, 2): the relation row's own.
    moved = {"delta": change.delta, "reason": change.reason, "deed": change.deed, "leaning": change.leaning,
             "tick": int(writer.get(("simulation_state", "tick")) or 0)}
    history = [row for row in kept.get("history") or () if isinstance(row, dict)]
    writer.set(("simulation_state", "relationship_state", change.npc_id),
               {**kept, "trust": trust, "history": [*history, moved][-HISTORY_KEPT:]})
    member = any(isinstance(row, dict) and row.get("npc_id") == change.npc_id
                 for row in writer.get(_PLAYER + ("party_state", "companions")) or ())
    _show_regard(writer, change.name or change.npc_id, trust, member=member)
    if member:
        _show_party(writer)  # a member's tier, as the card words it
    if change.reason == "seen_through":  # it was kept back, and is out now (stealth-and-intrigue.md, 7)
        _held_is_out(writer, change.npc_id)


@writes(PairRegardChanged)
def _pair_regard_changed(writer: _Writer, change: PairRegardChanged) -> None:
    """Two members' regard for each other (party.md, 8)."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    if change.first >= change.second:
        raise ChangeRejected("a pair is named in order")
    party["pair_regard"] = {**dict(party.get("pair_regard") or {}), f"{change.first}|{change.second}": change.regard}
    if change.delta < 0 and change.deed:  # the last deed that split them, for their banter
        party["pair_split"] = {**dict(party.get("pair_split") or {}), f"{change.first}|{change.second}": change.deed}
    writer.set(_PLAYER + ("party_state",), party)


@writes(UltimatumOpened)
def _ultimatum_opened(writer: _Writer, change: UltimatumOpened) -> None:
    """"Her or me" (party.md, 8)."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    if party.get("ultimatum"):
        raise ChangeRejected("an ultimatum is already open")
    party["ultimatum"] = {"npc_id": change.npc_id, "rival_id": change.rival_id, "deed": change.deed,
                          "opened_at": change.opened_at}
    writer.set(_PLAYER + ("party_state",), party)


@writes(UltimatumAnswered)
def _ultimatum_answered(writer: _Writer, change: UltimatumAnswered) -> None:
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    if not party.pop("ultimatum", None):
        raise ChangeRejected("no ultimatum is open")
    writer.set(_PLAYER + ("party_state",), party)


@writes(PartyReacted)
def _party_reacted(writer: _Writer, change: PartyReacted) -> None:
    """The turn's one reaction, or none (party.md, 2 and 8)."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    party.pop("reaction", None)
    if change.npc_id and change.scene:  # a romance scene with the hero (party.md, 10)
        party["reaction"] = {"npc_id": change.npc_id, "scene": change.scene, "about": change.about}
    elif change.npc_id and change.with_id:  # two members talking among themselves (party.md, 8)
        party["reaction"] = {"npc_id": change.npc_id, "with_id": change.with_id, "about": change.about}
    elif change.npc_id and change.about:  # an interjection (party.md, 8)
        party["reaction"] = {"npc_id": change.npc_id, "about": change.about}
    elif change.npc_id:
        party["reaction"] = {"npc_id": change.npc_id, "deed": change.deed, "approves": change.approves}
    if change.npc_id and change.remarked:  # its cause, spoken of once: the last 20 kept
        party["companions"] = [
            {**row, "remarked": [*[key for key in row.get("remarked") or () if key != change.remarked],
                                 change.remarked][-20:]}
            if isinstance(row, dict) and row.get("npc_id") == change.npc_id else row
            for row in party.get("companions") or ()]
    writer.set(_PLAYER + ("party_state",), party)


@writes(PersonFinished)
def _person_finished(writer: _Writer, change: PersonFinished) -> None:
    """A person who yielded, killed (party.md, 2, Q-182)."""
    person = writer.get(_WORLD + ("npcs", change.npc_id))
    if not isinstance(person, dict) or person.get("dead") is True:
        raise ChangeRejected(f"{change.npc_id} is no living person of the world")
    writer.set(_WORLD + ("npcs", change.npc_id), {**person, "dead": True})
    _show_dead(writer, str(person.get("name") or change.name))


@writes(PersonDied)
def _person_died(writer: _Writer, change: PersonDied) -> None:
    """Dead of age off the hero's path (living-world.md, 4, Q-455)."""
    person = writer.get(_WORLD + ("npcs", change.npc_id))
    if not isinstance(person, dict) or person.get("dead") is True:
        raise ChangeRejected(f"{change.npc_id} is no living person of the world")
    writer.set(_WORLD + ("npcs", change.npc_id), {**person, "dead": True})
    _show_dead(writer, str(person.get("name") or change.name))


@writes(YieldedSettled)
def _yielded_settled(writer: _Writer, change: YieldedSettled) -> None:
    """Finished or let go, once (Q-182)."""
    combat = dict(writer.get(("simulation_state", "combat_state")) or {})
    settled = dict(combat.get("settled") or {})
    if change.npc_id in settled:
        raise ChangeRejected(f"{change.npc_id} was already finished or let go")
    settled[change.npc_id] = "finished" if change.finished else "spared"
    looks = {**_d(combat.get("settled_look")), **({change.npc_id: dict(change.look)} if change.look else {})}
    writer.set(("simulation_state", "combat_state"),
               {**combat, "settled": settled, **({"settled_look": looks} if looks else {})})


def _leave_party(writer: _Writer, npc_id: str) -> None:
    """A member gone from the party (``CompanionLeft``, ``CompanionDied``): what the hero lent goes back into the pack,
    their own goes with them (party.md, 5), and their standing is shown as anyone's, with its number."""
    party = dict(writer.get(_PLAYER + ("party_state",)) or {})
    gone = next((dict(row) for row in party.get("companions") or () if row.get("npc_id") == npc_id), {})
    lent = [item for item in _member_gear(gone)[0] if item.get("owner") == "hero"] if gone else []
    if lent:
        pack = _items(writer)
        for item in lent:
            _put(pack, _unowned(item))
        _write_items(writer, pack)
    companions = [dict(row) for row in party.get("companions") or () if row.get("npc_id") != npc_id]
    writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
    _show_party(writer)
    kept = writer.get(("simulation_state", "relationship_state", npc_id))
    if gone and isinstance(kept, dict):
        _show_regard(writer, str(gone.get("name") or npc_id), int(kept.get("trust") or kept.get("score") or 0))


@writes(AffectionChanged, RomanceStageChanged, RomanceScene, RomanceEnded)
def _romance(writer: _Writer, change: Any) -> None:
    """Affection and a romance with the hero, on the person's relation row beside their trust (party.md, 10): a row
    first written here gets the defaults, as the romance upgrade gives an older one."""
    path = ("simulation_state", "relationship_state", change.npc_id)
    kept = writer.get(path)
    kept = dict(kept) if isinstance(kept, dict) else {"trust": 0, "history": []}
    affection = affection_held(kept)
    romance = romance_held(kept)
    if isinstance(change, AffectionChanged):
        affection = max(0, min(AFFECTION_MOST, affection + change.delta))
        today = romance.get("today") if isinstance(romance.get("today"), dict) else {}
        if today.get("day") != change.day:
            today = {"day": change.day, "gained": 0, "sources": []}
        romance["today"] = {"day": change.day, "gained": int(today.get("gained") or 0) + max(0, change.delta),
                            "sources": list(dict.fromkeys([*(today.get("sources") or ()), change.reason]))}
        if change.reason == QUIET_DAY:
            romance["quiet_day"] = change.day
        moved = {"delta": change.delta, "reason": change.reason, "day": change.day}
    elif isinstance(change, RomanceStageChanged):
        romance.update(stage=change.stage, since=change.day)
        moved = {"stage": change.stage, "day": change.day}
    elif isinstance(change, RomanceScene):  # the stage's scene is had: none is pending until the next stage
        romance["scene"] = change.stage
        moved = {"scene": change.stage, "day": change.day}
    else:
        romance.update(stage="none", since=change.day, until=change.until, scene="none")  # a new one has its own
        moved = {"ended": change.by, "reason": change.reason, "day": change.day}
    romance["history"] = [*romance["history"], moved][-ROMANCE_KEPT:]
    writer.set(path, {**kept, "affection": affection, "romance": romance})
    if any(isinstance(row, dict) and row.get("npc_id") == change.npc_id
           for row in writer.get(_PLAYER + ("party_state", "companions")) or ()):
        _show_party(writer)  # a member's card says where a romance stands (party.md, 10)

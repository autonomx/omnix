"""Reductions of the hero: purse, pack, body, growth and powers."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_str as _s
from . import coin_book as _book, tries_book
from .changes import (
    ExperienceGained, HpChanged, ItemAdded, ItemDropped, ItemEquipped, ItemPickedUp, ItemRemoved, ItemUnequipped,
    AttributesWorn, BodyClocked, EffectEnded, EffectGained, Foraged, MaximumsChanged, DeviceUsed, PowerFound,
    PowerLawTold, WardOpened, WorkingDone, TrailChanged, NeedsChanged, NeedsSet, SuppliesNoted, WaterskinChanged, PurseChanged,
    SkillProgressed, StateChange, ConditionsChanged, ItemImproved, HeroNameHeard, LevelReached, DefeatRecorded,
    CampaignEnded, RestTaken, ServiceUsed, AbilityEnded, AbilityHeld, AbilityUsed, CheckResolved, HotbarChanged,
    AugmentInstalled, AugmentRemoved, PerkUsed, PointsRefunded, PointsSpent, RevisionRestored, ResourcesChanged,
)

from .reduce_layers import _clue_thing_gone
from .reduce_shown import _show_cooldowns, _show_party, _show_progression, _show_worn, NEED_MOST
from .reduce_writer import (
    _book_moved, _copper, _d_inventory, _ground, _items, _key, _member_gear, _member_row, _PLAYER, _purse, _put,
    _quantity, _register_unique, _STORE, _take, _write_items, _Writer, ChangeRejected, WATERSKIN_HOLDS, WATERSKIN_ITEM,
)


def apply_pack(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """The purse and the pack. ``False`` for a change that is not of these."""
    if isinstance(change, PurseChanged):
        total = _copper(writer.get(_PLAYER + ("currency",)) or writer.get(_STORE + ("currency",))) + change.delta_copper
        if total < 0:
            raise ChangeRejected(f"the purse cannot pay {-change.delta_copper} copper")
        for path in (_PLAYER + ("currency",), _STORE + ("currency",), ("state", "player", "currency")):
            writer.set(path, _purse(total))
        if change.counterparty.startswith(_book.RESERVE_PREFIX):  # a broker's reserve, opened when first paid into
            _book_moved(writer, lambda book: _book.transfer(_book.opened(book, _book.BROKER_RESERVES, change.counterparty),
                                                            change.counterparty, _book.HERO, change.delta_copper))
        elif change.counterparty and change.counterparty != _book.DIFF:
            _book_moved(writer, lambda book: _book.transfer(book, change.counterparty, _book.HERO, change.delta_copper))
    elif isinstance(change, ItemAdded):
        items = _items(writer)
        _put(items, {**change.fields, "item_id": change.item_id, "name": change.name, "qty": change.quantity,
                     "category": change.category,
                     **({"definition_id": change.definition_id} if change.definition_id else {}),
                     **({"gear": dict(change.gear)} if change.gear else {})})
        if change.made and change.gear:
            _register_unique(writer, dict(change.gear), change.definition_id or change.item_id)
        _write_items(writer, items)
    elif isinstance(change, ItemRemoved):
        items = _items(writer)
        taken = _take(items, change.item_id, change.quantity)
        _write_items(writer, items)
        _water_held(writer, change.item_id, items)
        if _s(taken.get("clue")):
            _clue_thing_gone(writer, _s(taken["clue"]), change.act or ("gave" if change.to_npc else "used"),
                             str(taken.get("name") or ""))
    elif isinstance(change, ItemDropped):
        items = _items(writer)
        taken = _take(items, change.item_id, change.quantity)
        ground = _ground(writer, change.location_id)
        taken = {key: value for key, value in taken.items() if key != "spot"}  # it lies in the open now
        _put(ground, {**taken, "owner": change.owner} if change.owner else taken)
        _write_items(writer, items)
        writer.set(("simulation_state", "world_items", "by_location", change.location_id), ground)
        _water_held(writer, change.item_id, items)
    elif isinstance(change, ItemPickedUp):
        ground = _ground(writer, change.location_id)
        taken = _take(ground, change.item_id, change.quantity, change.owner if change.owner or any(
            str(row.get("owner") or "") for row in ground if _key(row) == change.item_id) else None)
        taken = {key: value for key, value in taken.items() if key != "owner"}
        if change.new_item_id:  # stolen from an owned floor: its own id and marks, never merged (crime-and-law.md, 6)
            taken = {**taken, **change.marks, "item_id": change.new_item_id,
                     **({"id": change.new_item_id} if "id" in taken else {})}
        items = _items(writer)
        _put(items, taken)
        _write_items(writer, items)
        writer.set(("simulation_state", "world_items", "by_location", change.location_id), ground)
    elif isinstance(change, ItemEquipped):
        item = next((item for item in _items(writer) if _key(item) == change.item_id), None)
        if item is None:
            raise ChangeRejected(f"the pack holds no {change.item_id} to equip")
        equipment = dict(writer.get(_STORE + ("equipment",)) or {})
        equipment[change.slot] = change.item_id
        writer.set(_STORE + ("equipment",), equipment)
        _show_worn(writer, change.slot, str(item.get("name") or change.item_id))
    elif isinstance(change, ItemUnequipped):
        equipment = dict(writer.get(_STORE + ("equipment",)) or {})
        equipment.pop(change.slot, None)
        writer.set(_STORE + ("equipment",), equipment)
        _show_worn(writer, change.slot, "")
    elif isinstance(change, ItemImproved):
        items = _items(writer)
        stack = next((row for row in items if _key(row) == change.item_id), None)
        if stack is None or not isinstance(stack.get("gear"), dict) or not change.gear:
            raise ChangeRejected(f"no gear {change.item_id} is carried")
        taken = _take(items, change.item_id, 1)
        _put(items, {**{key: value for key, value in taken.items() if key not in {"tier", "equipment"}},
                     "item_id": change.new_item_id, "qty": 1, **({"quantity": 1} if "quantity" in taken else {}),
                     "gear": dict(change.gear)})
        _write_items(writer, items)
        equipment = dict(writer.get(_STORE + ("equipment",)) or {})
        for slot, worn in list(equipment.items()):
            if worn == change.item_id:  # the piece worn is the one improved
                equipment[slot] = change.new_item_id
        writer.set(_STORE + ("equipment",), equipment)
    else:
        return False
    return True


def apply_hero(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """The hero: body, growth, checks, conditions and how the campaign ends for them. ``False`` for a change that is not of these."""
    if isinstance(change, HpChanged):
        hp = dict(writer.get(_PLAYER + ("resources", "hp")) or {"current": 0, "max": 0})
        maximum = int(hp.get("max") or 0)
        hp["current"] = max(0, min(maximum, int(hp.get("current") or 0) + change.delta))
        writer.set(_PLAYER + ("resources", "hp"), hp)
        writer.set(_PLAYER + ("hp",), hp["current"])
        writer.set(("state", "player", "resources", "hp"), dict(hp))
    elif isinstance(change, ExperienceGained):
        xp = int(writer.get(_PLAYER + ("xp",)) or 0) + change.amount
        writer.set(_PLAYER + ("xp",), xp)
        _show_progression(writer, xp=xp)
    elif isinstance(change, LevelReached):
        for key in ("level", "xp", "xp_to_next", "unspent_points", "unspent_skill_points"):
            writer.set(_PLAYER + (key,), getattr(change, key))
        _grow_pools(writer, change.max_hp_gain, change.max_stamina_gain, change.max_mana_gain)
        if isinstance(writer.get(("state", "player")), dict):  # the play screen's sheet shows the points waiting
            writer.set(("state", "player", "unspent_points"), change.unspent_points)
        _show_progression(writer, xp=change.xp, xp_to_next=change.xp_to_next, level=change.level)
    elif isinstance(change, PointsSpent):
        _spend_points(writer, change)
    elif isinstance(change, PointsRefunded):
        _refund_points(writer, change)
    elif isinstance(change, (AugmentInstalled, AugmentRemoved)):
        _fit_augment(writer, change)
    elif isinstance(change, RevisionRestored):
        _restore(writer, change)
    elif isinstance(change, SkillProgressed):
        skill = dict(writer.get(_PLAYER + ("skills", change.skill_id)) or {})
        skill.update(level=change.level, xp=change.xp, xp_to_next=change.xp_to_next)
        if change.practiced is not None:  # the ranks whose practice is earned (ability-trees.md)
            skill["practiced"] = change.practiced
        writer.set(_PLAYER + ("skills", change.skill_id), skill)
        if isinstance(writer.get(("state", "player")), dict):  # the play screen's sheet shows it
            writer.set(("state", "player", "skills", change.skill_id), dict(skill))
    elif isinstance(change, ResourcesChanged):
        for name, delta in (("stamina", change.stamina), ("mana", change.mana)):
            if not delta:
                continue
            pool = writer.get(_PLAYER + ("resources", name)) or writer.get(("state", "player", "resources", name))
            pool = dict(pool) if isinstance(pool, dict) else {"current": 0, "max": 0}
            pool["current"] = max(0, min(int(pool.get("max") or 0), int(pool.get("current") or 0) + delta))
            writer.set(_PLAYER + ("resources", name), pool)
            if isinstance(writer.get(("state", "player")), dict):  # the play screen's sheet shows it
                writer.set(("state", "player", "resources", name), dict(pool))
    elif isinstance(change, HotbarChanged):
        # The hotbar is the sheet's (``state.hotbar``), mirrored in the ability state the play screen also reads.
        hotbar = {str(slot): str(ability) for slot, ability in dict(writer.get(("state", "hotbar")) or {}).items()}
        if change.ability_id:
            hotbar[change.slot] = change.ability_id
        else:
            hotbar.pop(change.slot, None)
        writer.set(("state", "hotbar"), hotbar)
        writer.set(("state", "ability_state", "hotbar"), dict(hotbar))
    elif isinstance(change, CheckResolved):
        checks = writer.get(("simulation_state", "checks"))
        checks = dict(checks) if isinstance(checks, dict) else {}
        # An aimed check's ask and subject are kept only when set (real-people.md, 2): a plain check's record is as it was.
        record = {**change.model_dump(mode="json", exclude={"type", *(
            key for key in ("about", "ask_id", "subject", "treatment", "edge", "other", "first_band", "perks")
            if not getattr(change, key))}),
                  "tick": int(writer.get(("simulation_state", "tick")) or 0)}
        writer.set(("simulation_state", "checks"),
                   {"last": record, "history": tries_book.kept(checks.get("history") or (), record)})
    elif isinstance(change, PerkUsed):  # one count a day for the hero, whatever the skill; a respec leaves it alone
        book = dict(writer.get(_PLAYER + ("perk_day",)) or {})
        used = int(book.get("used") or 0) if book and int(book.get("day") or 0) == change.day else 0
        writer.set(_PLAYER + ("perk_day",), {"day": change.day, "used": used + 1})
    elif isinstance(change, ConditionsChanged):
        conditions = [dict(condition) for condition in change.conditions]
        if change.actor_id == "player":
            writer.set(_PLAYER + ("conditions",), conditions)
        else:
            party = dict(writer.get(_PLAYER + ("party_state",)) or {})
            companions = [dict(row) for row in party.get("companions") or () if isinstance(row, dict)]
            if not any(row.get("npc_id") == change.actor_id for row in companions):
                raise ChangeRejected(f"{change.actor_id} is not in the party")
            party["companions"] = [{**row, "conditions": conditions} if row.get("npc_id") == change.actor_id else row
                                   for row in companions]
            writer.set(_PLAYER + ("party_state",), party)
    elif isinstance(change, RestTaken):
        writer.set(_PLAYER + ("rest_point",), change.location_id)
    elif isinstance(change, ServiceUsed):
        services = [dict(row) for row in writer.get(("simulation_state", "active_services")) or () if isinstance(row, dict)]
        index = next((i for i, row in enumerate(services)
                      if row.get("offer_id") == change.offer_id and row.get("status") == "active"), None)
        if index is None:
            raise ChangeRejected(f"no {change.offer_id} is kept to use")
        services[index] = {**services[index], "status": "consumed",
                           "consumed_tick": int(writer.get(("simulation_state", "tick")) or 0)}
        writer.set(("simulation_state", "active_services"), services)
    elif isinstance(change, NeedsChanged):
        survival = dict(writer.get(("simulation_state", "survival")) or {})
        for need in ("hunger", "thirst", "fatigue"):
            survival[need] = max(0, min(NEED_MOST, int(survival.get(need) or 0) + getattr(change, need)))
        if change.food:
            now = int(writer.get(("simulation_state", "environment", "absolute_minutes")) or 0)
            survival["last_eaten"] = {"id": change.food_id, "name": change.food, "minute": now}
        writer.set(("simulation_state", "survival"), survival)
    elif isinstance(change, NeedsSet):
        survival = dict(writer.get(("simulation_state", "survival")) or {})
        for need, most in (("hunger", change.hunger_at_most), ("thirst", change.thirst_at_most)):
            if most is not None:
                survival[need] = min(int(survival.get(need) or 0), most)
        writer.set(("simulation_state", "survival"), survival)
    elif isinstance(change, (BodyClocked, AttributesWorn, EffectGained, EffectEnded, Foraged, SuppliesNoted, WaterskinChanged)):
        _body(writer, change)
    elif isinstance(change, MaximumsChanged):
        _set_factors(writer, {"hp": change.hp, "stamina": change.stamina, "mana": change.mana})
    elif isinstance(change, HeroNameHeard):
        # Kept for good, unlike the exchanges: a person who has heard the hero's name does not forget it (Q-128).
        knowing = [str(npc_id) for npc_id in writer.get(("simulation_state", "dialogue", "knows_hero_name")) or ()]
        writer.set(("simulation_state", "dialogue", "knows_hero_name"),
                   [*knowing, *(npc_id for npc_id in dict.fromkeys(change.npc_ids) if npc_id not in knowing)])
    elif isinstance(change, DefeatRecorded):
        writer.set(_PLAYER + ("defeats",), change.defeats)
        writer.set(_PLAYER + ("last_defeat",), change.reason)
    elif isinstance(change, CampaignEnded):
        writer.set(("simulation_state", "campaign_end"), {
            "ended": True, "reason": change.reason, "defeated_by": list(change.defeated_by),
            "tick": int(writer.get(("simulation_state", "tick")) or 0)})
    else:
        return False
    return True


def apply_powers(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """What the hero can do: abilities, devices and the powers of the world. ``False`` for a change that is not of these."""
    if isinstance(change, AbilityUsed):
        ready = dict(writer.get(("state", "ability_state", "ready_at")) or {})
        ready[change.ability_id] = change.ready_at_turn
        writer.set(("state", "ability_state", "ready_at"), ready)
        if change.gone:
            uses = dict(writer.get(("state", "ability_state", "uses")) or {})
            until = {"back_at": change.until} if isinstance(change.until, int) else {"fight": change.until}
            writer.set(("state", "ability_state", "uses"), {**uses, change.ability_id: {"gone": change.gone, **until}})
        _show_cooldowns(writer)
    elif isinstance(change, DeviceUsed):
        count = {"gone": change.gone, "back_at": change.back_at}

        def spent_one(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
            row = next((row for row in rows if _key(row) == change.item_id), {})
            if change.gone > int(row.get("device_uses") or row.get("disguise_kit") or 0):
                raise ChangeRejected(f"{change.item_id} has no use of it left")
            return [{**row, "device": count} if _key(row) == change.item_id else row for row in rows]

        if change.npc_id:
            party, companions, theirs = _member_row(writer, change.npc_id)
            theirs["inventory"] = {**_d_inventory(theirs), "items": spent_one(_member_gear(theirs)[0])}
            writer.set(_PLAYER + ("party_state",), {**party, "companions": companions})
            _show_party(writer)
        else:
            _write_items(writer, spent_one(_items(writer)))
    elif isinstance(change, (PowerFound, TrailChanged, PowerLawTold, WardOpened, WorkingDone)):
        _of_powers(writer, change)
    elif isinstance(change, AbilityHeld):
        kept = writer.get(_PLAYER + ("held_abilities",))
        kept = dict(kept) if isinstance(kept, dict) else {}
        row = {"ability_id": change.ability_id, "name": change.name, "helps": dict(change.helps),
               "started_at": change.started_at, "ends_at": change.ends_at, **({"power": True} if change.power else {})}
        if change.on:
            readied = dict(kept.get("readied") or {})
            if change.on in readied:
                raise ChangeRejected(f"an ability already waits for {change.on}: it ends before another is readied")
            kept["readied"] = {**readied, change.on: row}
        else:
            if kept.get("sustained"):
                raise ChangeRejected("the hero holds one ability at a time: the one held ends first")
            kept["sustained"] = {**row, "cooldown": change.cooldown}
        writer.set(_PLAYER + ("held_abilities",), kept)
    elif isinstance(change, AbilityEnded):
        kept = writer.get(_PLAYER + ("held_abilities",))
        kept = dict(kept) if isinstance(kept, dict) else {}
        readied = dict(kept.get("readied") or {})
        row = dict((readied.pop(change.on, None) if change.on else kept.get("sustained")) or {})
        if row.get("ability_id") != change.ability_id:
            raise ChangeRejected(f"{change.ability_id} is not held: it cannot end")
        writer.set(_PLAYER + ("held_abilities",), {**kept, "readied": readied} if change.on else {**kept, "sustained": {}})
        if not change.on:  # its cooldown begins as it ends, from the turn being played
            played = writer.get(("state", "played_turns"))
            turn = int((writer.get(("state", "turn_count")) if played is None else played) or 0) + (not change.counted)
            ready = dict(writer.get(("state", "ability_state", "ready_at")) or {})
            ready[change.ability_id] = turn + int(row.get("cooldown") or 0) + 1
            writer.set(("state", "ability_state", "ready_at"), ready)
            _show_cooldowns(writer)
    else:
        return False
    return True


def _restore(writer: _Writer, change: RevisionRestored) -> None:
    """The earlier document's game, put back: the sheet and the simulation whole, the runtime sections a section
    owns, and the turn count; the rest of the runtime (bookkeeping, narrations) is the campaign's as it is now."""
    from app.apps.rpg.foundation.state.left_behind import TURNS_LEFT_BEHIND, after_return
    from app.apps.rpg.foundation.state.sections import SECTION_PATHS

    earlier = change.document
    for key in ("state", "simulation_state"):
        if isinstance(earlier.get(key), dict):
            writer.set((key,), copy_state(earlier[key]))
    # The game's runtime sections; the interactions section is the campaign's bookkeeping, which goes on.
    game_runtime = {path[1] for name, paths in SECTION_PATHS.items() if name != "interactions"
                    for path in paths if path[0] == "runtime_state"}
    runtime = dict(writer.get(("runtime_state",)) or {})
    before = raw_runtime_state if isinstance(raw_runtime_state := earlier.get("runtime_state"), dict) else {}
    for key in game_runtime:
        runtime.pop(key, None)
        if key in before:
            runtime[key] = copy_state(before[key])
    runtime[TURNS_LEFT_BEHIND] = after_return(before)  # what was told since then tells of what no longer happened
    writer.set(("runtime_state",), runtime)
    manifest = raw_manifest if isinstance(raw_manifest := earlier.get("manifest"), dict) else {}
    for key in ("turn_count", "current_turn"):
        if key in manifest:
            writer.set(("manifest", key), manifest[key])


def _grow_pools(writer: _Writer, hp: int, stamina: int, mana: int) -> None:
    """The hero's pools grown (progression.md): each one's most and current rise by as much, so growing heals."""
    sheet = isinstance(writer.get(("state", "player")), dict)
    for name, gain in (("hp", hp), ("stamina", stamina), ("mana", mana)):
        if not gain:
            continue
        pool = writer.get(_PLAYER + ("resources", name)) or (writer.get(("state", "player", "resources", name))
                                                             if sheet else None)
        pool = dict(pool) if isinstance(pool, dict) else {"current": 0, "max": 0}
        before = int(pool.get("max") or 0)
        _sized(pool, base=_base(pool) + gain)
        pool["current"] = min(pool["max"], int(pool.get("current") or 0) + max(gain, pool["max"] - before))
        _write_pool(writer, name, pool, sheet)


def _growth(writer: _Writer) -> dict[str, Any]:
    growth = dict(writer.get(_PLAYER + ("growth",)) or {})
    growth["bought"] = {key: (dict(value) if isinstance(value, dict) else list(value))
                        for key, value in dict(growth.get("bought") or {}).items()}
    for key, empty in (("skills", {}), ("abilities", []), ("attributes", {})):
        growth["bought"].setdefault(key, empty)
    growth["augments"] = [str(item) for item in growth.get("augments") or ()]
    return growth


def _set_player(writer: _Writer, key: str, value: Any) -> None:
    """A field of the hero, in the simulation and on the play screen's sheet."""
    writer.set(_PLAYER + (key,), value)
    if isinstance(writer.get(("state", "player")), dict):
        writer.set(("state", "player", key), copy_state(value) if isinstance(value, dict) else value)


def _set_skill(writer: _Writer, skill_id: str, **fields: Any) -> None:
    skill = dict(writer.get(_PLAYER + ("skills", skill_id)) or {})
    skill.update(fields)
    writer.set(_PLAYER + ("skills", skill_id), skill)
    if isinstance(writer.get(("state", "player")), dict):
        writer.set(("state", "player", "skills", skill_id), dict(skill))


def _spend_points(writer: _Writer, change: PointsSpent) -> None:
    """Points spent (ability-trees.md): the rules decided what may be bought; the reducer keeps the points honest."""
    points = int(writer.get(_PLAYER + ("unspent_points",)) or 0)
    if points < change.points:
        raise ChangeRejected("not enough points")
    _set_player(writer, "unspent_points", points - change.points)
    growth = _growth(writer)
    bought = growth["bought"]
    if change.kind == "skill":
        # Only the rank bought changes: practice toward the ranks after it is kept (perks-and-styles.md, 3.2).
        practiced = int(dict(writer.get(_PLAYER + ("skills", change.skill_id)) or {}).get("practiced") or 0)
        _set_skill(writer, change.skill_id, level=change.rank, practiced=max(practiced, change.rank))
        bought["skills"][change.skill_id] = int(bought["skills"].get(change.skill_id) or 0) + 1
    elif change.kind == "ability":
        unlocked = [str(item) for item in writer.get(("state", "ability_state", "unlocked")) or ()]
        writer.set(("state", "ability_state", "unlocked"), [*unlocked, change.ability_id])
        ranks = dict(writer.get(("state", "ability_state", "ranks")) or {})
        writer.set(("state", "ability_state", "ranks"), {**ranks, change.ability_id: 1})
        bought["abilities"] = [*bought["abilities"], change.ability_id]
        if change.perk:  # what the rules read of a perk, kept beside the growth it came from (rules/perks.py)
            growth["perks"] = [*(dict(row) for row in growth.get("perks") or ()), dict(change.perk)]
    else:
        writer.set(_PLAYER + ("stats", change.attribute), change.value)
        if isinstance(writer.get(("state", "player")), dict):
            writer.set(("state", "player", "stats", change.attribute), change.value)
        bought["attributes"][change.attribute] = int(bought["attributes"].get(change.attribute) or 0) + 1
    _set_player(writer, "growth", growth)
    _grow_pools(writer, change.max_hp_gain, change.max_stamina_gain, change.max_mana_gain)


def _refund_points(writer: _Writer, change: PointsRefunded) -> None:
    """A respec: the points back, and what they bought undone (practice kept)."""
    _set_player(writer, "unspent_points", int(writer.get(_PLAYER + ("unspent_points",)) or 0) + change.points)
    for skill_id, rank in change.skills.items():
        _set_skill(writer, skill_id, level=rank)
    gone = set(change.abilities)
    unlocked = [str(item) for item in writer.get(("state", "ability_state", "unlocked")) or () if str(item) not in gone]
    writer.set(("state", "ability_state", "unlocked"), unlocked)
    writer.set(("state", "ability_state", "ranks"), {key: value for key, value in dict(
        writer.get(("state", "ability_state", "ranks")) or {}).items() if key not in gone})
    hotbar = {str(slot): str(ability) for slot, ability in dict(writer.get(("state", "hotbar")) or {}).items()
              if str(ability) not in gone}
    writer.set(("state", "hotbar"), hotbar)
    writer.set(("state", "ability_state", "hotbar"), dict(hotbar))
    for attribute, value in change.attributes.items():
        writer.set(_PLAYER + ("stats", attribute), value)
        if isinstance(writer.get(("state", "player")), dict):
            writer.set(("state", "player", "stats", attribute), value)
    growth = _growth(writer)
    growth["bought"] = {"skills": {}, "abilities": [], "attributes": {}}
    growth.pop("perks", None)  # every perk was bought, so every one is forgotten
    _set_player(writer, "growth", growth)
    _shrink_pools(writer, change.max_hp_loss, change.max_stamina_loss, change.max_mana_loss)


def _fit_augment(writer: _Writer, change: AugmentInstalled | AugmentRemoved) -> None:
    growth = _growth(writer)
    fitted = [item for item in growth["augments"] if item != change.augment_id]
    growth["augments"] = [*fitted, change.augment_id] if isinstance(change, AugmentInstalled) else fitted
    giving = {key: value for key, value in dict(growth.pop("augment_points", None) or {}).items() if key != change.augment_id}
    if isinstance(change, AugmentInstalled) and change.points:
        giving[change.augment_id] = change.points
    if giving:
        growth["augment_points"] = giving
    _set_player(writer, "growth", growth)


def _shrink_pools(writer: _Writer, hp: int, stamina: int, mana: int) -> None:
    """The hero's pools made smaller (a respec): each one's most falls, and its current is held under it."""
    sheet = isinstance(writer.get(("state", "player")), dict)
    for name, loss in (("hp", hp), ("stamina", stamina), ("mana", mana)):
        if not loss:
            continue
        pool = writer.get(_PLAYER + ("resources", name)) or (writer.get(("state", "player", "resources", name))
                                                             if sheet else None)
        pool = dict(pool) if isinstance(pool, dict) else {"current": 0, "max": 0}
        _sized(pool, base=max(1, _base(pool) - loss))
        pool["current"] = min(int(pool.get("current") or 0), pool["max"])
        _write_pool(writer, name, pool, sheet)


def _base(pool: dict[str, Any]) -> int:
    """A pool's most before what presses on it (needs.md): its ``base_max``, or, for one kept before that, its most."""
    return int(pool["base_max"]) if isinstance(pool.get("base_max"), int) else int(pool.get("max") or 0)


def _sized(pool: dict[str, Any], *, base: int | None = None, factor: int | None = None) -> None:
    """A pool's most from its base and its factor (hundredths): ``max(1, round(base x factor / 100))``; a pool with
    nothing pressing on it (factor 100) keeps no factor, so older documents stay as they were."""
    base = _base(pool) if base is None else base
    factor = int(pool.get("factor") or 100) if factor is None else factor
    pool["max"] = base if factor == 100 else max(1, (base * factor + 50) // 100)
    if factor == 100 and "factor" not in pool and "base_max" not in pool:
        return
    pool["base_max"], pool["factor"] = base, factor


def _write_pool(writer: _Writer, name: str, pool: dict[str, Any], sheet: bool) -> None:
    writer.set(_PLAYER + ("resources", name), pool)
    if name == "hp":
        writer.set(_PLAYER + ("hp",), pool["current"])
        writer.set(_PLAYER + ("max_hp",), pool["max"])
    if sheet:  # the play screen's sheet shows it
        writer.set(("state", "player", "resources", name), dict(pool))


def _set_factors(writer: _Writer, factors: dict[str, int]) -> None:
    """Each pool's factor set (``MaximumsChanged``): its most follows, and its current is held under it."""
    sheet = isinstance(writer.get(("state", "player")), dict)
    for name, factor in factors.items():
        pool = writer.get(_PLAYER + ("resources", name)) or (writer.get(("state", "player", "resources", name))
                                                             if sheet else None)
        if not isinstance(pool, dict):
            continue
        pool = dict(pool)
        if int(pool.get("factor") or 100) == factor and ("base_max" in pool or factor == 100):
            continue
        base = _base(pool)
        pool["base_max"], pool["factor"] = base, factor
        _sized(pool)
        pool["current"] = min(int(pool.get("current") or 0), pool["max"])
        _write_pool(writer, name, pool, sheet)


def _body(writer: _Writer, change: Any) -> None:
    """The body's own records in the survival section (needs.md)."""
    survival = dict(writer.get(("simulation_state", "survival")) or {})
    if isinstance(change, BodyClocked):
        survival.update(deprived=dict(change.deprived), recovering=dict(change.recovering),
                        awake_minutes=change.awake_minutes)
    elif isinstance(change, AttributesWorn):
        survival["worn"] = {need: dict(points) for need, points in change.worn.items() if points}
    elif isinstance(change, EffectGained):
        kept = [dict(row) for row in survival.get("effects") or () if isinstance(row, dict) and row.get("kind") != change.kind]
        survival["effects"] = [*kept, {"kind": change.kind, "expires_at": change.expires_at,
                                       **({"amount": change.amount} if change.amount else {})}]
    elif isinstance(change, EffectEnded):
        survival["effects"] = [dict(row) for row in survival.get("effects") or ()
                               if isinstance(row, dict) and row.get("kind") != change.kind]
    elif isinstance(change, Foraged):
        searched = {place: dict(row) for place, row in dict(survival.get("foraged") or {}).items()
                    if isinstance(row, dict) and row.get("day") == change.day}  # older days' searches go
        row = searched.get(change.location_id, {"day": change.day, "food": 0, "water": 0})  # materials: section 13
        row[change.kind] = int(row.get(change.kind) or 0) + 1
        searched[change.location_id] = row
        survival["foraged"] = searched
    elif isinstance(change, WaterskinChanged):
        survival["waterskin"] = {"draughts": change.draughts, "quality": change.quality}
    elif isinstance(change, SuppliesNoted):
        told = {need: level for need, level in dict(survival.get("supplies") or {}).items() if need != change.need}
        survival["supplies"] = {**told, **({change.need: change.level} if change.level else {})}
    writer.set(("simulation_state", "survival"), survival)


def _water_held(writer: _Writer, item_id: str, items: list[dict[str, Any]]) -> None:
    """A waterskin given up takes its water with it (needs.md): what is carried is held to what the skins left hold."""
    if item_id != WATERSKIN_ITEM:
        return
    survival = writer.get(("simulation_state", "survival"))
    skin = survival.get("waterskin") if isinstance(survival, dict) else None
    if not isinstance(skin, dict):
        return
    room = WATERSKIN_HOLDS * sum(_quantity(item) for item in items if _key(item) == WATERSKIN_ITEM)
    if int(skin.get("draughts") or 0) > room:
        writer.set(("simulation_state", "survival", "waterskin"), {**skin, "draughts": room})


# -- powers (docs/rpg/design/powers.md, section 12) ------------------------------------------------------------------

_POWERS = ("simulation_state", "powers")


def _of_powers(writer: _Writer, change: PowerFound | TrailChanged | PowerLawTold | WardOpened | WorkingDone) -> None:
    """The powers the party found, the trails left with a place's owner, the laws against a source the hero knows, the
    wards that gave way, and the camps warded."""
    held = writer.get(_POWERS)
    powers = dict(held) if isinstance(held, dict) else {}

    def rows(key: str, of: str) -> dict[str, Any]:
        return dict(dict(powers.get(key) or {}).get(of) or {})

    if isinstance(change, PowerFound):
        powers["found"] = {change.ability_id: change.at, **dict(powers.get("found") or {})}
    elif isinstance(change, PowerLawTold):
        powers["told"] = {**dict(powers.get("told") or {}),
                          change.place_id: {change.source: change.at, **rows("told", change.place_id)}}
    elif isinstance(change, WardOpened):
        powers["wards"] = {**dict(powers.get("wards") or {}),
                           change.ward_id: {**rows("wards", change.ward_id), "until": change.until}}
    elif isinstance(change, WorkingDone):
        if change.camp_until is not None and change.place_id:  # one a night, and those of nights gone by are forgotten
            powers["camps"] = {**{place: until for place, until in dict(powers.get("camps") or {}).items() if until > change.at},
                               change.place_id: change.camp_until}
        if change.ward_told:
            powers["wards"] = {**dict(powers.get("wards") or {}),
                               change.ward_told: {**rows("wards", change.ward_told), "told": change.at}}
        if powers == held or not powers:
            return  # what it did is the other changes' to write
    else:
        trails = {**rows("trails", change.user_id), change.owner_id: copy_state(change.entries)}
        powers["trails"] = {**dict(powers.get("trails") or {}),
                            change.user_id: {owner: entries for owner, entries in trails.items() if entries}}
        if change.learned_at is not None:
            powers["known"] = {**dict(powers.get("known") or {}),
                               change.owner_id: {**rows("known", change.owner_id), change.user_id: change.learned_at}}
    writer.set(_POWERS, powers)

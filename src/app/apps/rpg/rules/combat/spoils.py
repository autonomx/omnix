"""What a won fight leaves, and what the bestiary notes of it (docs/rpg/design/enemies.md, sections 9, 10, 11 and
13b). Pure: the combat rule (``fight.py``) calls these and returns their changes.

``spoils``: each fallen creature's experience at its rank, the encounter paying as one; its kind's drops and an
author's loot on seeded chances; its coin, by the group factor. ``seen``: a creature met, as the bestiary notes it.
``beaten``: the kinds a won fight beat and what they left, and a region's master fallen (its region calm).
``learned``: what the hero's blows taught of a kind (a weakness struck, a material resisted).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import EcologyAdvanced, PurseChanged, StateChange
from app.apps.rpg.rules import loot, routines
from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition
from app.apps.rpg.rules.combat.runtime_core import deterministic_roll, participant
from app.apps.rpg.rules.interactions import ammunition
from app.apps.rpg.rules.player import progression
from app.apps.rpg.rules.ranks import GROUP_FACTOR, encounter_experience, rank_of


def spoils(simulation: Mapping[str, Any], combat: Mapping[str, Any]
            ) -> tuple[list[StateChange], list[str], dict[str, list[str]]]:
    """What a won fight earns: each fallen creature's experience, and its drops on their seeded chances; and the
    names of what each kind left (the bestiary's)."""
    # A person beaten yields: no experience or spoils for beating people (combat.md).
    fallen = [participant(dict(combat), actor_id) for actor_id, row in _d(combat.get("participants")).items()
              if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("kind")) != "person"
              and int(_d(row).get("hp") or 0) <= 0]  # one that got away earns nothing
    # Each creature's experience as the world rates it (or 25 a level), at its rank; the encounter pays as one,
    # capped, a champion's and a boss's own outside the cap (enemies.md, 9).
    amount = encounter_experience(fallen, max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1)))
    changes, lines = progression.gain(simulation, amount)  # the one curve, and the level's choice (progression.md)
    world = _d(_sections.world_model_of(simulation))
    items = {**{_s(_d(row).get("id")): _d(row) for row in _l(world.get("items")) if _s(_d(row).get("id"))},
             **{_s(key): {**_d(row), "id": _s(key)} for key, row in _d(world.get("item_definitions")).items()}}
    items.update({key: {**row, "id": key} for key, row in ammunition.definitions(simulation).items()})
    encounter = _s(combat.get("encounter_id"))
    dropped_by: list[tuple[str, int, str, str, int]] = []
    copper = 0
    for row in fallen:
        definition = campaign_creature_definition(simulation, _s(row.get("definition_id"))) or {}
        actor = _s(row.get("actor_id"))
        # What it leaves, by its kind and rank (enemies.md, 11), on seeded chances.
        found, coin = loot.dropped(_s(definition.get("definition_id")) or _s(row.get("definition_id")), definition,
                                   rank_of(row), lambda key, actor=actor: deterministic_roll(
                                       f"{encounter}|loot|{actor}|{key}", 1, 10_000) / 10_000,
                                   level=int(row.get("level") or 0))
        copper += coin
        dropped_by += [(item_id, quantity, _s(row.get("name")) or "the fallen", _s(row.get("definition_id")),
                        int(row.get("level") or 0)) for item_id, quantity in found]
    from app.apps.rpg.rules.interactions.gear_cards import named
    from app.apps.rpg.rules.interactions.gear_items import make, unmade

    drops: dict[str, list[str]] = {}
    uniques: set[str] = set()
    for item_id, quantity, source, kind, level in dropped_by:
        item = _d(items.get(item_id))
        if not item:
            continue  # an author's drop the world no longer has
        if not unmade(simulation, item_id) or item_id in uniques:  # a unique drops once (gear-and-items.md, 5)
            continue
        name = _s(item.get("name")) or item_id
        # Made at the creature's level, else the hero's (gear-and-items.md, 3).
        added = make(simulation, item_id, quantity=quantity, level=level,
                     fallback={"name": name, "type": _s(item.get("type")) or "misc"},
                     fields={"source": "loot", **({"loot": _s(item["loot"])} if _s(item.get("loot")) else {})})
        if added is None:
            continue
        if added.gear.get("unique") is True:
            uniques.add(item_id)
        drops.setdefault(kind, []).append(name)
        changes.append(added)
        # Its rarity when uncommon or better, and what it gives (gear-and-items.md, 9).
        lines.append(f"You take {named(name, added.gear)}{f' x{added.quantity}' if added.quantity > 1 else ''} "
                     f"from {source}.")
    copper = round(copper * GROUP_FACTOR[min(len(fallen), len(GROUP_FACTOR) - 1)])  # one encounter's coin
    if copper > 0:
        changes.append(PurseChanged(delta_copper=copper, reason="loot", counterparty="mint:loot"))
        from app.apps.rpg.rules.economy.trade import coins

        lines.append(f"You find {coins(copper, simulation)} on the fallen.")
    return changes, lines, drops


def seen(simulation: Mapping[str, Any], enemy: Mapping[str, Any]) -> dict[str, Any]:
    """A creature met, as the bestiary notes it: its rank, and the region and ground it was met in."""
    from app.apps.rpg.rules import ecology

    here = routines.hero_location(simulation)
    region = ecology.region_of_place(simulation, ecology.site_of(simulation, here)) or ecology.region_of_place(
        simulation, here)
    terrain = ecology.terrain_of(simulation, here)
    return {"met": 1, "rank": rank_of(enemy), **({"region": region} if region else {}),
            **({"terrain": terrain} if terrain else {})}


def _creatures(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _d(combat.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy" and _s(_d(row).get("kind")) != "person"]


def beaten(simulation: Mapping[str, Any], combat: Mapping[str, Any], drops: Mapping[str, list[str]]
            ) -> list[StateChange]:
    """A won fight in the bestiary (each kind beaten, and what it left), and a region's master fallen: gone, and its
    region calm (enemies.md, 10 and 13b)."""
    from app.apps.rpg.rules import ecology

    notes: dict[str, dict[str, Any]] = {}
    for row in _creatures(combat):
        if int(row.get("hp") or 0) <= 0:
            kind = _s(row.get("definition_id"))
            note = notes.setdefault(kind, {"beaten": 0, "drops": list(drops.get(kind, ()))})
            note["beaten"] += 1
    changes: list[StateChange] = [EcologyAdvanced(bestiary=notes)] if notes else []
    for definition_id in sorted(notes):
        region = ecology.master_region(simulation, definition_id)
        if region:
            changes.append(EcologyAdvanced(calm={
                "region": region, "master": definition_id,
                "until": routines.clock(simulation) + ecology.CALM_DAYS * routines.MINUTES_PER_DAY}))
    return changes


def learned(combat: Mapping[str, Any], log_start: int,
             report: Mapping[str, Any]) -> list[StateChange]:
    """What the hero's blows this turn taught of a kind (enemies.md, 13b): a weakness struck, a material resisted.
    A boss's phase laying its weakness bare teaches nothing by itself, and one that was called (fight-tactics.md, 12)
    teaches nothing at all."""
    notes: dict[str, dict[str, Any]] = {}
    for entry in map(_d, _l(combat.get("combat_log"))[log_start:]):
        target = participant(dict(combat), _s(entry.get("target_id")))
        kind = _s(target.get("definition_id"))
        if (not kind or _s(entry.get("actor_id")) != "player" or _s(target.get("side")) != "enemy"
                or target.get("summoned_by")):
            continue
        if _s(entry.get("kind")) == "weakness" and _s(entry.get("weakness")):
            notes.setdefault(kind, {})["learned"] = _s(entry["weakness"])
        if entry.get("resisted") is True and _s(entry.get("material")):
            notes.setdefault(kind, {})["resisted"] = [_s(entry["material"])]
    target = participant(dict(combat), _s(report.get("target_id")))
    if _s(report.get("weakness_struck")) and _s(target.get("definition_id")) and not target.get("summoned_by"):  # a weakness that felled it, too
        notes.setdefault(_s(target["definition_id"]), {})["learned"] = _s(report["weakness_struck"])
    return [EcologyAdvanced(bestiary=notes)] if notes else []


__all__ = ["beaten", "learned", "seen", "spoils"]

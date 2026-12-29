"""Consume campaign-local compiled mechanics in deterministic combat."""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Mapping

from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping
from app.apps.rpg.rules.combat.habits import of_creature
from app.apps.rpg.rules.creature_kinds import kind_of, numbers_at
from app.apps.rpg.rules.ranks import one_named, rank_name, ranked


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


def campaign_mechanics_catalog(simulation_state: Mapping[str, Any]) -> dict[str, Any]:
    return _mapping(_sections.campaign_mechanics_of(simulation_state))


def campaign_creature_definition(
    simulation_state: Mapping[str, Any],
    creature_ref: str,
) -> dict[str, Any] | None:
    creatures = _mapping(
        campaign_mechanics_catalog(simulation_state).get("creatures")
    )
    wanted = clean_text(creature_ref)
    wanted_slug = _slug(wanted.removeprefix("creature:"))
    for definition_id, raw in creatures.items():
        definition = _mapping(raw)
        names = {
            clean_text(definition_id).casefold(),
            clean_text(definition.get("definition_id")).casefold(),
            clean_text(definition.get("name")).casefold(),
            _slug(clean_text(definition.get("name"))),
        }
        if wanted.casefold() in names or wanted_slug in names:
            return definition
    # "the echo wolf with my dagger": the creature the words name (the longest name, as whole words).
    words = f" {' '.join(re.findall(r'[a-z0-9]+', wanted.casefold()))} "
    named = [
        _mapping(raw)
        for raw in creatures.values()
        if _slug(clean_text(_mapping(raw).get("name"))) and f" {_slug(clean_text(_mapping(raw).get('name'))).replace('-', ' ')} " in words
    ]
    return max(named, key=lambda row: len(clean_text(row.get("name")))) if named else None


def instantiate_campaign_creature(
    simulation_state: Mapping[str, Any],
    creature_ref: str,
    *,
    instance_index: int = 1,
    level: int | None = None,
    rank: str = "",
    affixes: tuple[str, ...] = (),
    name: str = "",
) -> dict[str, Any] | None:
    """A creature of the campaign as it joins a fight; at ``level`` (enemies.md, 7), its numbers are its
    definition's scaled to that level and shaped by its archetype (``rules/creature_kinds.numbers_at``), then by its
    ``rank`` and ``affixes`` (``rules/ranks.ranked``), its rank shown in its name unless it has its own (a
    champion's)."""
    definition = campaign_creature_definition(simulation_state, creature_ref)
    if definition is None:
        return None

    if level is not None:
        definition = {**definition, **numbers_at(definition, level)}
    if rank:
        own = clean_text(definition.get("name")) or clean_text(definition.get("definition_id"))
        # An authored family member keeps its own name (Elder Icefang Wolf); a champion has its own.
        definition = {**ranked(definition, rank, affixes),
                      "name": name or (own if definition.get("rank") else rank_name(own, rank, kind_of(definition)))}

    definition_id = clean_text(definition.get("definition_id"))
    actor_id = f"enemy:{_slug(definition_id)}:{max(1, int(instance_index))}"
    hp = max(1, int(definition.get("hp") or 1))
    return {
        "actor_id": actor_id,
        "enemy_id": actor_id,
        "definition_id": definition_id,
        "definition_revision": int(definition.get("definition_revision") or 1),
        # One of its kind, whatever its lore calls them all; a name given it (a champion's) is its own.
        "name": name or one_named(clean_text(definition.get("name"))) or definition_id,
        "side": "enemy",
        "level": int(definition.get("level") or 1),
        "hp": hp,
        "max_hp": hp,
        "defense": int(definition.get("defense") or 10),
        "armor": int(definition.get("armor") or 0),
        "damage_min": int(definition.get("damage_min") or 1),
        "damage_max": int(definition.get("damage_max") or 3),
        "accuracy_bonus": int(definition.get("accuracy_bonus") or 0),
        "initiative_bonus": int(definition.get("initiative_bonus") or 0),
        "morale_threshold": int(definition.get("morale_threshold") or 35),
        "tags": list(definition.get("tags") or ()),
        "loot_table_id": clean_text(definition.get("loot_table_id")),
        "xp_value": int(definition.get("xp_value") or 0),
        "budget_cost": int(definition.get("budget_cost") or 1),
        "condition_immunities": list(
            definition.get("condition_immunities") or ()
        ),
        "vulnerabilities": deepcopy(list(definition.get("vulnerabilities") or ())),
        **({"harm": deepcopy(dict(definition["harm"]))} if definition.get("harm") else {}),  # how it stands to each kind
        # EV-2: copied into the fight when the creature joins it, as its behaviour is.
        "resists": [clean_text(tag).casefold() for tag in definition.get("resists") or () if clean_text(tag)],
        "phases": deepcopy(list(definition.get("phases") or ())),
        "no_escape": definition.get("no_escape") is True,
        "recovers": float(raw_recovers if (raw_recovers := definition.get("recovers")) is not None else 1.0),
        "behaviour": clean_text(definition.get("behaviour")) or "fights",
        # combat depth (combat.md): how it picks its prey, whether it leads, its rank and kind (enemies.md)
        **{key: clean_text(definition.get(key)) for key in ("tactics", "rank") if clean_text(definition.get(key))},
        # What it is, which decides whether its nerve can break (``nerve``) and which powers can touch it
        # (``powers/harm``). A definition says it as ``kind``; in a fight ``kind`` tells a person from a creature.
        "creature_kind": clean_text(definition.get("creature_kind")) or kind_of(definition),
        **of_creature(definition),  # how it likes to stand and move (fight-tactics.md, 6)
        **({"leader": True} if definition.get("leader") is True else {}),
        **({"traits": [clean_text(trait) for trait in definition.get("traits") or () if clean_text(trait)]}
           if definition.get("traits") else {}),
        **({"carries": clean_text(definition.get("carries"))} if clean_text(definition.get("carries")) else {}),
        "speaks": definition.get("speaks") is True,
        # How many points it has, the attacks it names, and what it adds to one of them a turn (action-points.md, 6).
        **({"points": int(definition["points"])} if definition.get("points") else {}),
        **({"attacks": deepcopy(list(definition["attacks"]))} if definition.get("attacks") else {}),
        **({"once_a_turn": int(definition["once_a_turn"])} if definition.get("once_a_turn") else {}),
        # Its powers, or the mark that it has one of a source of the world's (powers.md, 7).
        **({"powers": deepcopy(list(definition["powers"]))} if definition.get("powers") else {}),
        **({"power_user": clean_text(definition["power_user"])} if definition.get("power_user") else {}),
        **({"rank": rank, "affixes": list(affixes)} if rank else {}),
        "status": "active",
        "status_effects": [],
        "mechanics_source": "campaign_mechanics_catalog",
    }


def one_like(simulation_state: Mapping[str, Any], actor: Mapping[str, Any], instance_index: int) -> dict[str, Any] | None:
    """Another of a creature's kind, called into its fight: an ordinary one at the caller's own level, not at the level
    its definition is written at, so what a small one calls is no greater than itself (enemies.md, 12)."""
    level = int(actor.get("level") or 0)
    return instantiate_campaign_creature(simulation_state, clean_text(actor.get("definition_id")),
                                         instance_index=instance_index, level=level or None)

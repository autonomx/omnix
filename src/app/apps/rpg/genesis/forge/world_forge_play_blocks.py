"""The closed blocks a World Forge topic may write on its entities, and how each is asked for.

Some of what a world plays by is a block of closed fields on an entity: a governing group's ``polity``, a culture's
``culture``, ``illnesses`` and ``games``, a faith's ``creed``. Publication gathers each into the canon and keeps only
what the world can hold (``world_forge_polities``, ``world_forge_belief``, ``world_forge_illnesses``,
``world_forge_leisure``). A block reaches publication only as a declared field: the authored draft refuses a field its
node doesn't define, and the canon is rebuilt from the declared fields alone. And a block is only written well by a
model that was told its shape. So both come from the one table here: ``block_fields`` declares a topic's blocks on its
node, ``block_contracts`` gives the shapes the request carries.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .world_forge_belief import creed_contract, culture_contract
from .world_forge_illnesses import illness_contract
from .world_forge_leisure import games_contract
from .world_forge_polities import polity_contract
from .world_forge_profiles import FieldDefinition

BLOCK_ROLE = "play_block"  # the semantic role of a block's field: closed fields and ids, never prose
_CONTRACTS: dict[str, tuple[Callable[[], dict[str, Any]], str]] = {
    "polity": (polity_contract, "How the group governs; only for one that rules ground or acts as a power."),
    "culture": (culture_contract, "How its people live."),
    "illnesses": (illness_contract, "What its people call the sicknesses they know."),
    "games": (games_contract, "The games its people play."),
    "creed": (creed_contract, "What the faith holds and keeps; write it for every creed."),
}
# A topic's blocks: a genre profile's topics, and their counterparts in the older fantasy catalogue.
TOPIC_BLOCKS: dict[str, tuple[str, ...]] = {
    "groups": ("polity",), "factions": ("polity",),
    "cultures": ("culture", "illnesses", "games"),
    "creeds": ("creed",), "pantheon": ("creed",),
}


def block_fields(topic_id: str) -> tuple[FieldDefinition, ...]:
    """A topic's blocks as optional fields of its entities."""
    return tuple(FieldDefinition(
        field_id=block, value_type="structured_object", semantic_role=BLOCK_ROLE,
        description=f"{_CONTRACTS[block][1]} Its shape and its rules are required_output's entity_{block}.",
    ) for block in TOPIC_BLOCKS.get(topic_id, ()))


def block_contracts(blocks: Iterable[str]) -> dict[str, Any]:
    """What a request says of these blocks: each one's rules and shape under ``entity_<block>``."""
    return {f"entity_{block}": _CONTRACTS[block][0]() for block in blocks if block in _CONTRACTS}


def declared_blocks(definitions: Iterable[Mapping[str, Any]]) -> tuple[str, ...]:
    """The blocks a node's own field definitions declare (a run keeps the graph it began with)."""
    return tuple(str(row.get("field_id") or "") for row in definitions if row.get("semantic_role") == BLOCK_ROLE)


__all__ = ["BLOCK_ROLE", "TOPIC_BLOCKS", "block_contracts", "block_fields", "declared_blocks"]

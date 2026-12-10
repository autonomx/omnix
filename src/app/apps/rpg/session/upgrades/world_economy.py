"""Version 33 (docs/rpg/design/world-economy.md, phase 2; Q-237): a running campaign gains its world's economy.

Derived from the campaign's own world model, with no model call (``rules/economy/markets.founded``): its markets'
profile, the derived goods and carriers, the market stalls and animal sellers, and the economy's first state, its
last day the campaign's today. The purse's copies are reconciled first, as a load does, so the hero's coin enters the
world's starting coin as one value; the purse and the pack are otherwise untouched. A made seller already in the world
is opened from its households. An authored market offer's stock left is folded into its holder's count.

Deterministic and idempotent: the same document upgrades to the same economy, and a document that has one (a new
campaign, founded at launch) is left alone.
"""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.sections import copper_in

MINUTES_PER_DAY = 24 * 60


def _clock(simulation: dict[str, Any]) -> int:
    environment = _d(simulation.get("environment"))
    value = environment.get("absolute_minutes")
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def upgrade_world_economy(document: dict[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.economy.markets import ECONOMY, founded
    from app.apps.rpg.session.campaign_state import merge_inventories

    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    world = _sections.world_model_of(simulation)
    if not isinstance(world, dict) or not world.get("locations"):
        return document  # no world to derive from (a bare document): nothing to found
    if isinstance(_sections.world_economy_of(simulation), dict) and isinstance(world.get(ECONOMY), dict):
        return document
    document, _ = merge_inventories(document)
    simulation = _sections.simulation_state_of(document)
    player = _d(_sections.player_state_of(simulation))
    purse = copper_in(player.get("currency") or _d(_sections.inventory_state_of(player)).get("currency"))
    stock = _d(_d(simulation.get("trade")).get("stock"))
    genre = _d(document.get("setup_payload")).get("genre")  # the campaign's, for its seasons (section 11)
    world, book = founded(_sections.world_model_of(simulation), simulation, day=_clock(simulation) // MINUTES_PER_DAY,
                          purse=purse, stock=stock, genre=str(genre or ""))
    simulation["world_model"] = world
    simulation["world_economy"] = book
    return document


__all__ = ["upgrade_world_economy"]

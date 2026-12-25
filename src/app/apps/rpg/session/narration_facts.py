"""What the campaign knows that a turn's telling is written from and its claims are checked against: the world's money,
the hero's purse after a trade, the market, lives, health, facts and the names of the young. Used by the narrative
engine's bridge (``session/narrative_engine_bridge.py``)."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.economy import currency as _currency


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _world_money(session: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own money for the writer and the claim check, when it names one; nothing for gold, silver and
    copper, which both already know."""
    world = _sections.world_model_of(_sections.simulation_state_of(session))
    if _currency.units(world) == _currency.MEDIEVAL:
        return {}
    return {"money": _currency.told(world), "coin_words": list(_currency.words(world))}


def _purse_left(result: Mapping[str, Any]) -> dict[str, Any]:
    """What the hero has left after a trade, so its telling never has them spend their last coin when they didn't."""
    if clean_text(_mapping(result.get("resolved_result") or result.get("result")).get("action_type")) != "trade":
        return {}
    from app.apps.rpg.rules.economy.trade import coins, purse

    simulation = _sections.simulation_state_of(_mapping(result.get("session")))
    return {"purse_left": coins(purse(simulation), simulation)} if simulation else {}


def _market_words(session: Mapping[str, Any]) -> dict[str, Any]:
    """What the market the hero stands in is short of, has plenty of and holds steady, for the claim check
    (world-economy.md, 17); nothing outside a market."""
    from app.apps.rpg.rules.economy.story import market_words

    words = market_words(_sections.simulation_state_of(session))
    return {"market_words": words} if words else {}


def _life_facts(session: Mapping[str, Any]) -> dict[str, Any]:
    """Who of the world's people is dead, has wed, has a child, for the claim check that refuses a narration claiming
    one that wasn't committed (living-world.md, section 6)."""
    from app.apps.rpg.rules.family.claims import facts

    found = facts(_sections.simulation_state_of(session))
    return {"life_facts": found} if found else {}


def _health(session: Mapping[str, Any]) -> dict[str, Any]:
    """The party's conditions and the place's outbreak for the writer, and who is ill or over it for the claim check
    (disease-and-medicine.md, section 9)."""
    from app.apps.rpg.rules.health.claims import facts, telling

    simulation = _mapping(_sections.simulation_state_of(session))
    told = telling(simulation)
    return {"health_facts": facts(simulation), **({"health_told": told} if told else {})}


def _nature(session: Mapping[str, Any]) -> dict[str, Any]:
    """What the hero knows of the floods and wildfires about them, for the writer, and which kinds they know of at all,
    for the claim check (living-nature.md, section 7). Never the record: it holds the whole course. And the animal that
    follows the hero, told the same two ways."""
    from app.apps.rpg.rules.nature import animal_told
    from app.apps.rpg.rules.nature.claims import facts, telling

    simulation = _mapping(_sections.simulation_state_of(session))
    told, animal = telling(simulation), animal_told.told(simulation)
    return {"nature_facts": facts(simulation), **({"nature_told": told} if told else {}),
            "animal_facts": animal_told.facts(simulation), **({"animal_told": animal} if animal else {})}


def _fact_claims(session: Mapping[str, Any]) -> dict[str, Any]:
    """What the hero could know to have changed of the sellers, regions and people the world's facts speak of, for the
    claim check that refuses a change nothing bears out (delayed-consequences.md, section 8, Q-898). No unheard
    landing is in it."""
    from app.apps.rpg.rules.fact_claims import facts

    found = facts(_sections.simulation_state_of(session))
    return {"fact_claims": found} if found else {}


def _places(session: Mapping[str, Any]) -> dict[str, Any]:
    """How the place the hero is in stands, for the writer, and what the hero knows of the buildings with something to
    say, for the claim check (building-and-places.md, section 13)."""
    from app.apps.rpg.rules.places.claims import facts
    from app.apps.rpg.rules.places.telling import telling

    simulation = _mapping(_sections.simulation_state_of(session))
    told, known = telling(simulation), facts(simulation)
    return {**({"place_told": told} if told else {}), **({"place_facts": known} if known else {})}


def _games(session: Mapping[str, Any]) -> dict[str, Any]:
    """The world's games by name and what the campaign bears out of who won one, for the claim check (leisure.md,
    section 4)."""
    from app.apps.rpg.rules.leisure_claims import facts

    found = facts(_mapping(_sections.simulation_state_of(session)))
    return {"game_facts": found} if found else {}


def _minor_names(session: Mapping[str, Any]) -> dict[str, Any]:
    """The names of the campaign's children and youths, for the claim check that refuses claimed harm to them
    (family.md, section 4, Q-387)."""
    from app.apps.rpg.rules.family.safety import minor_names

    names = minor_names(_sections.simulation_state_of(session))
    return {"minor_names": names} if names else {}

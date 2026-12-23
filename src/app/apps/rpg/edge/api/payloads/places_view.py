"""The world's buildings as the player's screen shows them (building-and-places.md, section 14): one function a row.
None of them says who set a fire, what a treasury holds or what a council keeps in its book."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def place_state(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The condition of the place the hero is in, for the scene's heading: its mark, its line and since when, with the
    open work there and how far it is in words; {} for a sound one nobody is at work on."""
    from app.apps.rpg.rules.places.condition import MARKS
    from app.apps.rpg.rules.places.telling import telling

    told = telling(simulation)
    held, work = told.get("condition") or {}, told.get("work") or {}
    return {**({"condition": held["is"], "label": MARKS[held["is"]], "line": held["looks"], "since": held["since"],
                **({"why": held["why"]} if held.get("why") else {})} if held else {}),
            **({"work": {key: work[key] for key in ("what", "far", "waits", "pays") if key in work}} if work else {})}


def works_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The work to be done where the hero is: who pays for it, what it still lacks, and the readings its buttons play."""
    from app.apps.rpg.rules.places.dealings import to_be_done

    return [{**row, "offers": [{"label": card.label, "command": card.command,
                                "card": {"family": "build", "target_id": card.target}} for card in row["offers"]]}
            for row in to_be_done(simulation)]


def _pressed(label: str, command: str, target: str) -> dict[str, Any]:
    return {"label": label, "command": command, "card": {"family": "build", "target_id": target}}


def plots(session: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The plots to be had where somebody answers for them: each free one and where it is, and what a building of each
    kind costs, with the reading that asks for it; {} anywhere else."""
    from app.apps.rpg.rules.places import orders
    from app.apps.rpg.session.turn.plots import plots_here

    if not orders.asker(simulation)[0]:
        return {}
    offered = orders.on_offer(simulation, plots_here(session))
    return {**offered, "gifts": [
        {**{key: said for key, said in gift.items() if key != "target"},
         "offers": [_pressed(f"Give {gift['name']}", f"I ask what it would cost to give this place {gift['name']}.",
                             gift["target"])]} for gift in offered["gifts"]], "plots": [
        {**plot, "offers": [_pressed(f"Build a {kind['kind']}", f"I ask what it costs to have a {kind['kind']} built "
                                     f"{plot['where'] if plot['where'].startswith('by ') else 'on ' + plot['where']}.",
                                     f"{orders.OF_KIND[kind['kind']]}{plot['id']}") for kind in offered["kinds"]]}
        for plot in offered["plots"]]}


def my_works(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The works the hero pays for, each with the reading that gives it up where that can be said."""
    from app.apps.rpg.rules.places.owned import works

    return [{**{key: said for key, said in row.items() if key != "stop"},
             **({"offers": [_pressed("Give it up", f"I give up {row['name']}.", row["stop"])]} if "stop" in row else {})}
            for row in works(simulation)]


def my_holdings(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero holds, each with the readings of what can be asked about it from here."""
    from app.apps.rpg.rules.places.owned import holdings

    return [{**{key: said for key, said in row.items() if key != "cards"},
             **({"offers": [_pressed(card.label, card.command, card.target) for card in row["cards"]]}
                if "cards" in row else {})} for row in holdings(simulation)]


def settlement_works(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The public works of the settlement the hero is in, for the scene's heading."""
    from app.apps.rpg.rules.places.works_told import of_settlement

    return of_settlement(simulation)


def with_places(session: Mapping[str, Any], simulation: Mapping[str, Any], view: dict[str, Any]) -> dict[str, Any]:
    """The player's view with the rows here that have something to say."""
    rows = {"place_state": place_state(simulation), "works_here": works_here(simulation),
            "plots": plots(session, simulation), "holdings": my_holdings(simulation), "my_works": my_works(simulation),
            "settlement_works": settlement_works(simulation)}
    return {**view, **{key: said for key, said in rows.items() if said}}


__all__ = ["my_holdings", "my_works", "place_state", "plots", "with_places", "works_here"]

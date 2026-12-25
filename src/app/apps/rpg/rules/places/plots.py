"""Where the hero can build (docs/rpg/design/building-and-places.md, section 8.1): how many plots a settlement has left,
which of its free lots they are, what one costs, who is asked, and why it is refused. Pure.

Which lots are free is the town's map to say, and rules draw no maps, so the free ones are handed in as ``Lots``: the
number of each and what it is by. ``None`` is a settlement with no lots of its own (a district, or a town that can't be
drawn): its plots are only numbered, and nothing is refused there for want of a lot.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book, places_book as B
from app.apps.rpg.rules.economy import market_trade, works as W
from app.apps.rpg.rules.places import condition as C, grounds
from app.apps.rpg.rules.places.authored import DISTRICT, PLOTS, section_of, size_of
from app.apps.rpg.foundation.state.authorities import sovereign_of
from app.apps.rpg.foundation.state.place_condition import building_of, out_of_use, place_name

BUILDS = {"house": W.HOUSE, "workshop": W.WORKSHOP, "stall": W.STALL}  # what the hero can have built
PLOT_SHARE = 5  # a plot costs a fifth of what that kind of building is bought for there
NUMBERED = "plot:"  # a plot that is no lot of a map
MARKET_LAW = "property"  # the policy by which a council would forbid building
WARY = ("wary", "hostile")
_ORDER = ("first", "second", "third", "fourth", "fifth", "sixth")  # as many as a city has plots

Lots = Sequence[tuple[int, str]] | None


class Plot(NamedTuple):
    """A place to build on: its id in a choice, its lot's number on the town's map (None for a numbered one), where."""
    id: str
    lot: int | None
    where: str


def lots_matter(simulation: Mapping[str, Any], settlement: str) -> bool:
    """Whether a settlement has a town's map with lots: every one but a district."""
    return size_of(C.world_of(simulation), settlement) != DISTRICT


def _on_plots(simulation: Mapping[str, Any], settlement: str) -> int:
    """How many of the settlement's plots are taken: the hero's buildings there, whoever has them now, and those under
    way. A house bought was there already, and a public work stands on no plot."""
    world = _d(C.world_of(simulation).get("locations"))
    built = [_d(_d(world.get(place)).get("built")) for place, row in
             _d(_sections.place_works_of(simulation).get(B.RAISED)).items() if _s(_d(row).get("settlement")) == settlement]
    standing = sum(1 for row in built if row.get("work") and _s(row.get("kind")) in BUILDS)
    return standing + sum(1 for row in W.open_rows(market_trade.book_of(simulation)).values()
                          if row.get("kind") == W.BUILD and _s(row.get("settlement")) == settlement)


def left(simulation: Mapping[str, Any], settlement: str) -> int:
    """How many buildings the hero may still add to a settlement."""
    written = _d(_d(section_of(simulation).get("settlements")).get(settlement)).get("plots")
    most = written if isinstance(written, int) and not isinstance(written, bool) else PLOTS[
        size_of(C.world_of(simulation), settlement)]
    return max(0, most - _on_plots(simulation, settlement))


def held_lots(simulation: Mapping[str, Any]) -> dict[str, list[int]]:
    """The lots held by the buildings under way, by settlement: they are in no graph of the world yet."""
    held: dict[str, list[int]] = {}
    for _, row in sorted(W.open_rows(_book_or_empty(simulation)).items()):
        if isinstance(row.get("lot"), int) and row.get("kind") in (W.BUILD, W.RAISE):
            held.setdefault(_s(row.get("settlement")), []).append(int(row["lot"]))
    return {settlement: sorted(lots) for settlement, lots in sorted(held.items())}


def _book_or_empty(simulation: Mapping[str, Any]) -> Mapping[str, Any]:
    return market_trade.book_of(simulation) if market_trade.active(simulation) else {}


def free(simulation: Mapping[str, Any], settlement: str, lots: Lots) -> list[Plot]:
    """The plots to be had, the lowest lot first; those by the same landmark are told apart by their order."""
    room = left(simulation, settlement)
    if lots is None:
        return [Plot(f"{NUMBERED}{number}", None, "") for number in range(1, room + 1)]
    offered = sorted(lots)[:room]
    by, told = Counter(where for _, where in offered if where), Counter()
    out = []
    for index, where in offered:
        told[where] += 1
        out.append(Plot(str(index), index, f"{where} (the {_ORDER[told[where] - 1]})"
                        if by[where] > 1 and told[where] <= len(_ORDER) else where))
    return out


def price_of(simulation: Mapping[str, Any], kind: str, market: str) -> int:
    from app.apps.rpg.rules.economy import property as own

    return max(1, own.price_of(simulation, kind, market) // PLOT_SHARE)


def paid_to(simulation: Mapping[str, Any], market: str) -> str:
    """Who is paid for a plot: the treasury somebody spends, else the households."""
    ruled = market in grounds.councils(simulation, market_trade.model_of(simulation))
    return (_book.treasury_of if ruled else _book.households_of)(market)


def being_built(simulation: Mapping[str, Any], kind: str, market: str) -> str:
    """The hero's open work on a building of ``kind`` there, "" for none. ``property`` sees only what is finished."""
    return next((key for key, row in W.open_rows(market_trade.book_of(simulation)).items()
                 if row.get("kind") == W.BUILD and _s(row.get("payer")) == _book.HERO
                 and _s(row.get("settlement")) == market and _s(_d(row.get("plan")).get("building")) == kind), "")


# -- who is asked, and what they say ----------------------------------------------------------------------------------
def _in_council_house(simulation: Mapping[str, Any], houses: list[str]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)
    return next((house for house in houses if house in (here, building_of(simulation, here))), "")


def asked_of(simulation: Mapping[str, Any], market: str) -> tuple[str, str]:
    """Who can be asked for a plot where the hero stands, by name, and their id where it is a person; ("", "") for
    nobody: at a council house, the council; an office holder of whoever rules, wherever they meet; anybody of the
    settlement when it has no council house that can be used. Of several, one who takes the hero for the hero first."""
    from app.apps.rpg.rules.intrigue.gate import known_first
    from app.apps.rpg.rules.places import serving
    from app.apps.rpg.rules.politics.acts import holders_here
    from app.apps.rpg.rules.routines import present_now
    from app.apps.rpg.rules.word.reputation import person_settlement

    if not market:
        return "", ""
    houses = [house for house in serving.kinds_in(simulation, market)[serving.COUNCIL]
              if not out_of_use(simulation, house)]
    house = _in_council_house(simulation, houses)
    if house:
        return place_name(simulation, house), ""
    ruler = sovereign_of(simulation, market)
    people = _d(C.world_of(simulation).get("npcs"))
    held = [person for polity, _, person in holders_here(simulation) if ruler and polity == ruler]
    if not held and not houses:
        held = known_first(simulation, sorted(
            person for person in present_now(simulation)[1] if person_settlement(simulation, person) == market))
    return next(((name, person) for person in held if (name := _s(_d(people.get(person)).get("name")))), ("", ""))


def only_knows(simulation: Mapping[str, Any], market: str) -> str:
    """Why whoever would be asked there won't sell a plot or take a gift: they take the hero for somebody else
    (stealth-and-intrigue.md, section 7). "" for a council, whose deed is in the hero's own name."""
    from app.apps.rpg.rules.intrigue import gate

    return gate.only_knows(simulation, asked_of(simulation, market)[1])


_BARRED = {  # why nobody would sell the hero a plot, and why no council would take a public work from them
    "wanted": ("You are wanted here, and nobody sells a plot to one the watch is looking for.",
               "You are wanted here, and nobody takes a gift from one the watch is looking for."),
    "wary": ("The council thinks too little of you to sell you a plot.",
             "The council thinks too little of you to take such a gift from you."),
    "besieged": ("No plot is sold while the town is under siege.", "Nobody builds while the town is under siege."),
    "law": ("The law here forbids it.", "The law here forbids it.")}


def barred(simulation: Mapping[str, Any], market: str, *, gift: bool = False) -> str:
    """Why the hero is refused there whatever they would build, "" when they aren't."""
    why = _why_barred(simulation, market)
    return _BARRED[why][1 if gift else 0] if why else ""


def _why_barred(simulation: Mapping[str, Any], market: str) -> str:
    from app.apps.rpg.foundation.state.changes import standing_band
    from app.apps.rpg.rules.crime import law
    from app.apps.rpg.foundation.state import politics_book as S

    law_id = law.law_at(simulation, market)
    if law.legal_status(simulation, law_id).warrant == "wanted":
        return "wanted"
    standing = _d(_sections.group_standing_of(simulation))
    for group in dict.fromkeys((law.group_of(law_id), sovereign_of(simulation, market))):
        if group and standing_band(int(standing.get(group) or 0)) in WARY:
            return "wary"
    if market in grounds.besieged(simulation, market_trade.model_of(simulation)):
        return "besieged"
    if _d(S.policies(simulation).get(market)).get(MARKET_LAW):
        return "law"
    return ""


def refusal(simulation: Mapping[str, Any], market: str, lots: Lots) -> str:
    """Why there is no plot to be had there, "" when there is one."""
    if no := barred(simulation, market):
        return no
    if not left(simulation, market):
        return "There is no plot left to build on here."
    return "" if free(simulation, market, lots) else "There is no free lot left in town."


def kind_refusal(simulation: Mapping[str, Any], market: str, kind: str) -> str:
    """Why the hero can't have one of this kind built there: one of a kind in a settlement."""
    from app.apps.rpg.rules.economy import property as own

    if own.owns(simulation, kind, market):
        return f"You own {own.NAMES[kind]} here already."
    return f"You are having {own.NAMES[kind]} built here already." if being_built(simulation, kind, market) else ""


__all__ = ["BUILDS", "Lots", "NUMBERED", "Plot", "asked_of", "barred", "being_built", "free", "held_lots", "kind_refusal", "left",
           "lots_matter", "only_knows", "paid_to", "price_of", "refusal"]

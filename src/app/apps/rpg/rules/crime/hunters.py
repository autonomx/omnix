"""Bounty hunters on the hero's trail (docs/rpg/design/crime-and-law.md, section 11; encounters.md). Pure.

- **Met** on arriving where no one lives (as the wayside's encounters are), in a region where a law with an open
  bounty keeps a watch or the next region along a road, on one seeded roll against a chance that grows with the
  amount: 5 in a hundred, and one more for every 5 meals, at most 30. Not while the law's hunters are bribed off.
- **The band** is ``band_size`` strong at ``band_rank``, one rank higher once the bounty reaches 60 meals; strangers
  with names of the code's, and a greed each (seeded), who leave the world when the meeting ends.
- **Their choices** are the arrest's (a fight with the law's band): surrender (the law's nearest cells; the record pays
  the hunters), talk them down (for that meeting only), bribe them when one has greed 4 or more (half the amount, to
  ``sink:bribes``; they drop the hunt for 14 days and the record stands), break away or fight (``resisting``). Losing
  to them is the cells, and the record pays them.
- **A private bounty** (``private:<avenger>``, family.md, section 5) is ridden for from the avenger's region and the
  next along a road; its hunters bring no cells and take no bribe, so their choices are a fight's: talk them down,
  break away or fight.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import pronouns
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import (
    EncounterOpened, HuntersBribed, PresenceChanged, PurseChanged, StateChange,
)
from app.apps.rpg.rules.crime import law as L

KIND = "bounty_hunters"
BASE_CHANCE = 5
MEALS_PER_POINT = 5
MOST_CHANCE = 30
HIGHER_RANK_MEALS = 60
GREEDY = 4
OFF_DAYS = 14
NAMES = ("The scarred hunter", "The tall hunter", "The quiet hunter", "The grey-cloaked hunter")
NEXT_RANK = {"townsfolk": "hardy", "hardy": "fighter", "fighter": "fighter"}


@dataclass(frozen=True)
class Bribed:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _region(world: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(world.get("locations")).get(place_id)).get("region_id"))


def reach(world: Mapping[str, Any], law_id: str) -> set[str]:
    """The regions the law's hunters ride: those its watch keeps, and the next along a road from them."""
    kept_places = {_s(row.get("location_id")) for row in L.rows(world) if L.law_of_row(row) == law_id}
    return _near(world, {region for region in (_region(world, place) for place in kept_places) if region})


def private_reach(world: Mapping[str, Any], law_id: str) -> set[str]:
    """A private bounty's hunters ride from the avenger's region, and the next along a road."""
    from app.apps.rpg.rules.crime.bounties import PRIVATE

    avenger = _d(_d(world.get("npcs")).get(law_id.removeprefix(PRIVATE)))
    region = _region(world, _s(avenger.get("location_id")))
    return _near(world, {region} if region else set())


def _near(world: Mapping[str, Any], regions: set[str]) -> set[str]:
    nearby = set(regions)
    for route in _l(world.get("routes")):
        one, other = _s(_d(route).get("from")), _s(_d(route).get("to"))
        ends = {_region(world, one), _region(world, other)} - {""}
        if ends & regions:
            nearby |= ends
    return nearby


def off_until(simulation: Mapping[str, Any], law_id: str) -> int:
    return _int(_d(L.state(simulation).get(LB.HUNTERS_OFF)).get(law_id))


def chance(simulation: Mapping[str, Any], amount: int) -> int:
    return min(MOST_CHANCE, BASE_CHANCE + amount // max(1, L.meal(simulation)) // MEALS_PER_POINT)


def due(simulation: Mapping[str, Any], *, turn_key: str) -> str:
    """The law whose hunters meet the hero where they have just arrived, or "": only where no one lives (not in a
    site), with no fight or encounter under way and the hero free, on one seeded roll."""
    from app.apps.rpg.rules import routines, wayside
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.crime.bounties import is_private, open_records
    from app.apps.rpg.rules.crime.cells import held

    records = open_records(simulation)
    if not records or held(simulation):
        return ""
    world = L.world_of(simulation)
    here = routines.hero_location(simulation)
    region = _region(world, here)
    if (not region or _d(_d(world.get("locations")).get(here)).get("site_id") or not routines.is_wild(simulation)
            or _s(wayside.encounter_of(simulation).get("place")) == here  # one walked away from ends first
            or _d(_sections.combat_state_of(simulation)).get("active") is True):
        return ""
    now = L.now(simulation)
    from app.apps.rpg.rules.belief.law import sanctuary_held

    if sanctuary_held(simulation, here, now):  # they wait outside sanctuary (belief-and-culture.md, 10.1)
        return ""
    hunting = sorted(((-_int(record.get("amount")), law_id) for law_id, record in records.items()
                      if off_until(simulation, law_id) <= now
                      and (region in private_reach(world, law_id) if is_private(law_id)
                           else region in reach(world, law_id) and L.jails(world, law_id))))
    if not hunting:
        return ""
    amount, law_id = -hunting[0][0], hunting[0][1]
    roll = deterministic_roll(f"law:hunters|{here}|{turn_key}", 1, 100)
    from app.apps.rpg.rules.intrigue.tie import unknown_in

    odds = chance(simulation, amount)
    if unknown_in(simulation, law_id):  # they look for somebody else (stealth-and-intrigue.md, 8)
        odds //= 2
    return law_id if roll <= odds else ""


def met(simulation: Mapping[str, Any], law_id: str, *, turn_key: str) -> tuple[list[StateChange], list[str], int]:
    """The hunters for ``law_id``'s open bounty met where the hero stands: their encounter and its fight, barring the
    way (the hero chooses first). The changes, what the narrator is told, and the fight's minutes."""
    from app.apps.rpg.rules import routines, wayside
    from app.apps.rpg.rules.combat.fight import fight
    from app.apps.rpg.rules.combat.fighters import person_in_fight
    from app.apps.rpg.rules.combat.runtime_core import deterministic_roll
    from app.apps.rpg.rules.crime.bounties import PRIVATE, is_private, open_record

    record = open_record(simulation, law_id)
    if not record:
        return [], [], 0
    private = is_private(law_id)
    here = routines.hero_location(simulation)
    level = max(1, _int(_d(_sections.player_state_of(simulation)).get("level")) or 1)
    rank = wayside.band_rank(level)
    amount = _int(record.get("amount"))
    if amount >= HIGHER_RANK_MEALS * L.meal(simulation):
        rank = NEXT_RANK.get(rank, rank)
    encounter_id = f"hunters@{turn_key}"
    ids = [f"hunters:{turn_key}:{index + 1}" for index in range(wayside.band_size(level))]
    greed = {npc_id: deterministic_roll(f"law:hunters:greed|{npc_id}", 1, 5) for npc_id in ids}
    people = [{"npc": {"id": npc_id, "name": NAMES[index % len(NAMES)], "role": "bounty hunter",
                       "description": "Paid to bring you in.", "location_id": here, "stranger": encounter_id,
                       "pronouns": pronouns.seeded(npc_id)}}
              for index, npc_id in enumerate(ids)]
    told = "Riders close in on you: bounty hunters, come to bring you in."
    if private:
        payer = _s(_d(_d(L.world_of(simulation).get("npcs")).get(law_id.removeprefix(PRIVATE))).get("name"))
        told = f"Riders close in on you: hired blades, paid by {payer or 'someone you wronged'} to settle a blood debt."
    encounter: dict[str, Any] = {
        "encounter_id": encounter_id, "card_id": "", "region_id": _region(L.world_of(simulation), here),
        "place": here, "kind": KIND, "shape": "hostile", "title": "Bounty hunters", "told": told,
        "strangers": ids, "helped": [], "traded": [], "law_id": law_id,
        "bounty_id": _s(record.get("bounty_id")), "greed": greed}
    band = tuple(person_in_fight(npc_id, {"name": row["npc"]["name"], "role": "bounty hunter fighter"}, rank=rank)
                 for npc_id, row in zip(ids, people, strict=True))
    lines = [told]
    changes: list[StateChange] = []
    minutes = 0
    if private:  # no cells and no bribe: any fight
        fought = fight(simulation, action="confront", turn_key=turn_key, band=band)
        if fought is not None and not fought.refused:
            encounter["combat_id"] = _s(_d(_sections.combat_state_of(fought.report)).get("encounter_id"))
            lines += [*fought.lines, "You can try to talk them down, or fight your way out."]
            changes, minutes = list(fought.changes), fought.minutes
    else:
        fought = fight(simulation, action="confront", turn_key=turn_key, band=band, law=law_id,
                       hunters=_s(record.get("bounty_id")))
    if not private and fought is not None and not fought.refused:
        encounter["combat_id"] = _s(_d(_sections.combat_state_of(fought.report)).get("encounter_id"))
        from app.apps.rpg.rules.economy.trade import purse

        # a bribe named only as the choices will offer it: a greedy one among them, and the purse holds the price
        bought = max(greed.values(), default=0) >= GREEDY and purse(simulation) >= price(simulation, law_id)
        lines += [*fought.lines, "They will take you to the cells, or you can try to talk, "
                  + ("bribe them, or fight your way out." if bought else "or fight your way out.")]
        changes, minutes = list(fought.changes), fought.minutes
    present = routines.present_now(simulation)[1]
    opened: list[StateChange] = [
        EncounterOpened(encounter=encounter, people=people),
        PresenceChanged(location_id=here, present_npc_ids=tuple(dict.fromkeys([*present, *ids])))]
    return [*opened, *changes], lines, minutes


def greediest(simulation: Mapping[str, Any]) -> int:
    """The highest greed among the hunters met here, or 0."""
    from app.apps.rpg.rules import wayside

    encounter = wayside.encounter_of(simulation)
    if _s(encounter.get("kind")) != KIND:
        return 0
    return max((_int(value) for value in _d(encounter.get("greed")).values()), default=0)


def price(simulation: Mapping[str, Any], law_id: str) -> int:
    from app.apps.rpg.rules.crime.bounties import open_record

    return max(1, _int(open_record(simulation, law_id).get("amount")) // 2)


def bribable(simulation: Mapping[str, Any], law_id: str) -> bool:
    from app.apps.rpg.rules.crime.bounties import is_private, open_record

    return not is_private(law_id) and greediest(simulation) >= GREEDY and bool(open_record(simulation, law_id))


def bribe(simulation: Mapping[str, Any], law_id: str) -> Bribed:
    """Half the bounty to the hunters (``sink:bribes``): they drop the hunt for 14 days; the record stands."""
    from app.apps.rpg.rules.crime.bounties import open_record
    from app.apps.rpg.rules.economy.trade import coins, purse

    if not open_record(simulation, law_id) or greediest(simulation) < GREEDY:
        return Bribed(lines=["None of them looks like they would take coin."], refused=True)
    cost = price(simulation, law_id)
    if purse(simulation) < cost:
        return Bribed(lines=[f"They would want {coins(cost, simulation)}, more than you carry."], refused=True)
    until = L.now(simulation) + OFF_DAYS * L.MINUTES_PER_DAY
    return Bribed([PurseChanged(delta_copper=-cost, reason="bribe", counterparty="sink:bribes"),
                   HuntersBribed(law_id=law_id, until=until)],
                  [f"The hunters pocket {coins(cost, simulation)} and agree they never found you. They will leave "
                   "you be for a fortnight; the bounty stands."])


__all__ = ["BASE_CHANCE", "Bribed", "GREEDY", "HIGHER_RANK_MEALS", "KIND", "MOST_CHANCE", "OFF_DAYS", "bribable",
           "bribe", "chance", "due", "greediest", "met", "off_until", "price", "private_reach", "reach"]

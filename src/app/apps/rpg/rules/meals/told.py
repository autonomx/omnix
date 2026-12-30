"""What is said of the meals nobody asked for (after-hollowmere-plan.md, 3): nothing while there is something to eat.

At a turn's end a hungry hero whom nothing can feed is told so once, and why: what is left was stolen or is forbidden to
them, the coin left is owed, or there is nothing at all. Each is a mark in the hero's needs, so it is said again only
after there was food in between. The first meal ever bought in a campaign begun before the settings is told once too, and
what a day's meals cost is one line of the receipt when the day is over. Pure: it reads the campaign.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import MealsNoted, StateChange, SuppliesNoted
from app.apps.rpg.rules import larder, survival
from app.apps.rpg.rules.belief.course import fasting
from app.apps.rpg.rules.crime.cells import held as in_a_cell
from app.apps.rpg.rules.routines import hero_location
from app.apps.rpg.rules.settings import eats_unasked
from app.apps.rpg.rules.survival_body import DAY, setting_amount
from .counter import Counter, Served, seller_said
from .feed import hero_mark

WHERE_SAID = ("You bought a meal without being told to. To choose each one yourself, turn off \"Buy food and drink by "
              "yourself\" under Survival in the campaign's settings.")


@dataclass(frozen=True)
class Offered:
    """What the player may do about it with one press: buy this at that counter, or eat that thing."""

    act: str  # "buy" or "eat"
    target_id: str
    name: str = ""
    provider_id: str = ""
    coarse: bool = False  # a coarse ration, for a hero of small means


@dataclass(frozen=True)
class Told:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)  # what the hero can't be fed for: the narrator hears it
    notices: list[str] = field(default_factory=list)  # the game's own word to the player
    offered: list[Offered] = field(default_factory=list)


def told(simulation: Mapping[str, Any], *, now: int) -> Told:
    """What to say at a turn's end, and the marks set and cleared by it."""
    marks = _d(survival.body_of(simulation).get("meals"))
    out = Told()
    if marks.get("untold") and _d(marks.get("today")).get("copper"):
        out.changes.append(MealsNoted(what="first"))
        out.notices.append(WHERE_SAID)
    if (day := _d(marks.get("today"))) and int(day.get("day") or 0) < now // DAY:
        out.changes.append(MealsNoted(what="day", copper=int(day.get("copper") or 0),
                                      dishes=tuple(_s(name) for name in day.get("dishes") or ())))
    if survival.body_of(simulation).get("enabled") is False or not setting_amount(simulation, "hunger"):
        return out
    counter = Counter(simulation)
    food, left = larder.laid_out(simulation, larder.HERO, "hunger")
    if food and not any(marks.get(mark) for mark in ("left", "owed", "none")):
        return out  # nothing to say, and nothing said to forget: most turns end here
    hungry = (int(survival.body_of(simulation)["hunger"]) >= hero_mark(simulation) and not food
              and (eats_unasked(simulation) or not _in_town(simulation))
              and not in_a_cell(simulation) and not fasting(simulation, now))
    if not hungry and not marks:
        return out
    why_not = counter.why_not("hunger")
    out.changes.extend(_forgotten(marks, food=bool(food), why_not=why_not, owed=why_not == "coin" and bool(counter.owed())))
    if not hungry or not why_not:
        return out
    if left and not marks.get("left"):
        item = left[0][0]
        name = _s(item.get("name")) or "food"
        out.changes.append(MealsNoted(what="left"))
        out.lines.append(f"All that is left to eat is the {_lower(name)}{_whose(simulation, item)}.")
        out.offered.append(Offered("eat", _s(item.get("item_id") or item.get("id")), name))
    elif why_not == "owed" and not marks.get("owed"):
        out.changes.append(MealsNoted(what="owed"))
        word = max(counter.owed(), key=lambda row: row[1])[0]
        out.lines.append(f"You have no food left, and what coin you have is owed for {word}.")
        out.offered.extend(_bought(counter.served("hunger")))
    elif not left and why_not != "owed" and not marks.get("none"):
        out.changes.append(MealsNoted(what="none"))
        out.lines.extend(_nothing(simulation, counter, why_not, out))
    return out


def _nothing(simulation: Mapping[str, Any], counter: Counter, why_not: str, out: Told) -> list[str]:
    """That there is nothing at all, and what a meal here would take. A pack already told of as empty isn't told twice."""
    served = counter.served("hunger")
    gone = _s(_d(survival.body_of(simulation).get("supplies")).get("hunger")) == "gone"
    if not gone:
        out.changes.append(SuppliesNoted(need="hunger", level="gone"))
    if served is None:
        return [] if gone else ["You have no food left."]
    if served.price > counter.purse():
        return ["You have no food left, and a meal here costs more than you have."]
    if why_not == "off":
        out.offered.extend(_bought(served))
        return [f"You have no food left. {_upper(seller_said(served))} sells {served.label}."]
    return [] if gone else ["You have no food left."]


def _bought(served: Served | None) -> list[Offered]:
    return [Offered("buy", served.offer_id, served.label, served.provider_id, served.coarse)] if served else []


def _forgotten(marks: Mapping[str, Any], *, food: bool, why_not: str, owed: bool) -> list[StateChange]:
    """The marks whose word may come again: there is other food, a meal can be bought, or the coin is no longer owed.
    Walking away from the counter is none of these."""
    fed = food or not why_not
    gone = {"left": fed, "none": fed, "owed": fed or (why_not == "coin" and not owed)}
    return [MealsNoted(what=mark, told=False) for mark in ("left", "owed", "none")  # type: ignore[arg-type]
            if marks.get(mark) and gone[mark]]


def _whose(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> str:
    """Whose it was, for a stolen thing; that the hero may not eat it, for a forbidden one."""
    if not larder.stolen(item):
        return ", which is forbidden to you"
    world = _d(_sections.world_model_of(simulation))
    owner = _s(_d(_d(world.get("npcs")).get(_s(item.get("stolen_owner")))).get("name"))
    place = _s(_d(_d(world.get("locations")).get(_s(item.get("stolen_from")))).get("name"))
    return f" you took from {owner or place}" if owner or place else " you stole"


def _in_town(simulation: Mapping[str, Any]) -> bool:
    return survival.forage_table(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(
        hero_location(simulation))))[2] == "bought"


def _lower(name: str) -> str:
    return name[:1].lower() + name[1:]


def _upper(name: str) -> str:
    return name[:1].upper() + name[1:]


__all__ = ["Offered", "Told", "WHERE_SAID", "told"]

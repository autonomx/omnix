"""What the ground gives (docs/rpg/design/professions.md, section 8). Pure.

A place has a **stand** of each good its ground bears: by its author's ``yields`` where they wrote any, else by
``BEARS``. A go takes two hours and a Wisdom check, and takes what was found, what the stand holds and what the hero
has room for, whichever is least. A stand is written down once something is taken (``crafts_book.STANDS``: what is left,
in sixtieths of a unit, and the day it was so); what has come back since is worked out when it is read.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_int as _i, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import crafts_book as C
from app.apps.rpg.rules.crafts import materials as M, trades as T
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.foundation.state.settlements import land_of

BEARS: dict[str, tuple[str, ...]] = {
    "mine": ("metal", "stone"), "cave": ("stone", "materials"),
    "forest": ("timber", "medicine", "materials"), "grove": ("timber", "medicine", "materials"),
    "lake": ("medicine", "materials"), "swamp": ("medicine", "materials"), "river": ("medicine", "materials"),
    "coast": ("medicine", "materials"), "ruin": ("materials", "stone"),
    "pass": ("stone", "medicine"), "hills": ("stone", "medicine"), "mountain": ("stone", "medicine"),
    "plain": ("medicine",), "temperate": ("medicine",),
}
GOODS = ("timber", "metal", "stone", "medicine", "materials", "fuel", "luxury")  # what a ground can bear at all
DARK = frozenset({"mine", "cave"})  # where a light is carried at any hour
RICH = {"poor": 0, "fair": 1, "rich": 2}
FULL = {"timber": (12, 24, 36), "materials": (6, 9, 15), "medicine": (2, 3, 5), "stone": (30, 50, 80),
        "metal": (4, 8, 12), "fuel": (30, 60, 90), "luxury": (1, 1, 2)}
PLAIN_GO = {"metal": 2, "timber": 6, "stone": 10, "medicine": 1, "materials": 3, "fuel": 15, "luxury": 1}
A_DAY = {"timber": 40, "materials": 30, "stone": 100, "fuel": 100, "metal": 12, "luxury": 2}  # sixtieths of a unit
MEDICINE_A_DAY = {"spring": 12, "summer": 12, "early_spring": 6, "early_autumn": 6, "late_autumn": 6, "winter": 0}
GATHERS = {"metal": T.SMITHING, "timber": T.CARPENTRY, "medicine": T.HEALING, "stone": T.MASONRY}  # the trade that
#            finds a good better (3.1)
THIRDS = {C.ABLE: 1, C.MASTER: 2}
STRONG_BY = 5
# What kind of ground bears a good, for a hero who lacks it.
WHERE = {"metal": "a mine", "stone": "a mine, a cave or the hills", "timber": "a forest",
         "medicine": "a forest, a shore or open country", "materials": "a forest, a cave or a ruin"}


# --- what a place bears ---------------------------------------------------------------------------------------------

def _authored(simulation: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(_world(simulation).get("professions")).get(key))]


def _land(simulation: Mapping[str, Any], place_id: str) -> dict[str, Any]:
    return land_of(_d(_d(_world(simulation).get("locations")).get(place_id)))


def ground_of(land: Mapping[str, Any]) -> str:
    """The kind of ground a place is, read as the forage table reads it (``survival.forage_table``): "" in a settlement
    or a building, and for what bears nothing."""
    from app.apps.rpg.rules.survival import BUILDINGS, ground_word

    if land.get("settlement") or _s(land.get("kind")) in BUILDINGS:
        return ""
    site = _s(land.get("site"))
    kind = site if site in BEARS else ground_word(land)
    return kind if kind in BEARS else ""


def _ground_id(simulation: Mapping[str, Any], place_id: str) -> str:
    """The place whose stand is worked at a place: a room of a found site is its site's ground, not one more of it."""
    places = _d(_world(simulation).get("locations"))
    site_id = _s(_d(places.get(place_id)).get("site_id"))
    site = _d(places.get(site_id))
    return site_id if site and _d(site.get("land")) == _d(_d(places.get(place_id)).get("land")) else place_id


def _rich(simulation: Mapping[str, Any], place_id: str) -> dict[str, int]:
    """{group: how rich} of the goods a place bears: its author's ``yields``, which replace the table, else the table."""
    place_id = _ground_id(simulation, place_id)
    for row in _authored(simulation, "yields"):
        if _s(row.get("place")) == place_id:
            return {_s(_d(one).get("good")): RICH.get(_s(_d(one).get("rich")), RICH["fair"])
                    for one in _l(row.get("goods")) if _s(_d(one).get("good")) in GOODS}
    return {group: RICH["fair"] for group in BEARS.get(ground_of(_land(simulation, place_id)), ())}


def bears(simulation: Mapping[str, Any], place_id: str) -> set[str]:
    """The groups of goods that are to be had out of a place's ground."""
    return set(_rich(simulation, place_id))


def borne(simulation: Mapping[str, Any], group: str) -> bool:
    """Whether some ground of the world bears ``group``, of all that is known to be there: not a hidden mine's."""
    return group in GOODS and any(group in _rich(simulation, place) for place in open_places(_world(simulation)))


# --- a stand --------------------------------------------------------------------------------------------------------

def _come_back(simulation: Mapping[str, Any], group: str, since: int, until: int) -> int:
    """The sixtieths that come back on each day after ``since`` up to ``until``: whole years by their sum."""
    days = until - since
    if days <= 0:
        return 0
    if group != "medicine":
        return A_DAY[group] * days
    from app.apps.rpg.foundation.core.seasons import SEASON_ORDER, calendar_figures, season_on
    from app.apps.rpg.rules import weather

    calendar = _d(weather.environment(simulation).get("calendar"))
    figures = calendar_figures(calendar)
    years, rest = divmod(days, figures["days_per_year"])
    a_year = sum(MEDICINE_A_DAY[season] * length for season, length in zip(SEASON_ORDER, figures["season_days"]))
    return years * a_year + sum(MEDICINE_A_DAY[season_on(day, calendar)] for day in range(until - rest + 1, until + 1))


def _held(simulation: Mapping[str, Any], place_id: str, group: str, rich: int, day: int,
          row: Mapping[str, Any] | None = None) -> int:
    """What a stand holds on ``day``, in sixtieths of a unit; one nobody took from is full. ``row``: read by this row
    instead of the one that is written."""
    full = FULL[group][rich] * C.STAND_PARTS
    row = _d(row) or _d(_d(_d(T.part(simulation).get(C.STANDS)).get(_ground_id(simulation, place_id))).get(group))
    if not row:
        return full
    return min(full, _i(row.get("left")) + _come_back(simulation, group, _i(row.get("day")), day))


def stands(simulation: Mapping[str, Any], place_id: str) -> dict[str, int]:
    """{group: the whole units to be had today} of a place."""
    day = T.today(simulation)
    return {group: _held(simulation, place_id, group, rich, day) // C.STAND_PARTS
            for group, rich in sorted(_rich(simulation, place_id).items())}


def _days_until(simulation: Mapping[str, Any], place_id: str, group: str, rich: int,
                row: Mapping[str, Any] | None = None) -> int:
    """In how many days a stand that is worked out has a unit again (0: not within a year and a half)."""
    today = T.today(simulation)
    return next((days for days in range(1, 541)
                 if _held(simulation, place_id, group, rich, today + days, row) >= C.STAND_PARTS), 0)


def _again(simulation: Mapping[str, Any], place_id: str, group: str, rich: int,
           row: Mapping[str, Any] | None = None) -> str:
    days = _days_until(simulation, place_id, group, rich, row)
    return "" if not days else " Come back tomorrow." if days == 1 else f" Come back in {days} days."


def _name(simulation: Mapping[str, Any], group: str) -> str:
    return M.good_for(simulation, group)[1]


def _base(simulation: Mapping[str, Any], group: str) -> int:
    from app.apps.rpg.rules.economy.carrying import good_of

    return _i(good_of(simulation, M.good_for(simulation, group)[0]).get("base"))


def _row(simulation: Mapping[str, Any], group: str) -> dict[str, Any]:
    definition, name = M.good_for(simulation, group)
    return {"definition_id": definition, "name": name}


def best(simulation: Mapping[str, Any], place_id: str) -> str:
    """What a place has most of by worth today, by whole units; "" when all its stands are worked out."""
    worth = {group: units * _base(simulation, group) for group, units in stands(simulation, place_id).items() if units}
    return min(worth, key=lambda group: (-worth[group], group)) if worth else ""


def where_told(simulation: Mapping[str, Any], group: str) -> str:
    """Where a good comes from, for a hero who lacks it: a market where one trades it, else the ground that bears it."""
    from app.apps.rpg.rules.economy import market_trade

    goods = _d(market_trade.model_of(simulation).get("goods")).values()
    if any(_s(_d(row).get("group")) == group for row in goods):
        return "The market sells them."
    if not borne(simulation, group):
        return ""
    return f"No market sells {_name(simulation, group)}; {WHERE.get(group, 'the right ground')} bears it."


# --- a go ----------------------------------------------------------------------------------------------------------

def has_light(simulation: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.interactions.gear_items import definition

    return any(_s(_d(row.get("gear") or definition(simulation, M.definition_of(row)).get("gear")).get("kind")) == "light"
               for row in M.pack(simulation))


def _too_dark(simulation: Mapping[str, Any], place_id: str, now: int) -> str:
    from app.apps.rpg.rules import weather

    if _s(_land(simulation, place_id).get("site")) in DARK:
        return "" if has_light(simulation) else "It is pitch dark in there: you need a light to look by."
    if weather.season_and_daylight(simulation, place_id, now)[1] in {"day", "dusk"}:
        return ""
    return "It is too dark to look; wait for the day."


def room(simulation: Mapping[str, Any], group: str) -> int:
    """How many units of a good the hero has room for, said before a go (8.2)."""
    from app.apps.rpg.rules.economy.carrying import fits

    return fits(simulation, _row(simulation, group), 999)


def refusal(simulation: Mapping[str, Any], place_id: str, good: str, now: int) -> tuple[str, str]:
    """(the good a go here is for, why there can't be one now or "")."""
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules import economy_figures as F

    rich = _rich(simulation, place_id)
    if not rich:
        return "", "There is nothing here to gather but what you could forage; goods are cut in a forest, or dug at a mine."
    if good and good not in rich:
        here = " and ".join(_name(simulation, group) for group in sorted(rich))
        return "", f"This ground bears no {M.good_for(simulation, good)[1]}. What it bears is {here}."
    dark = _too_dark(simulation, place_id, now) or T.too_long(simulation, F.GATHER_MINUTES)
    if dark:
        return "", dark
    chosen = good or best(simulation, place_id)
    if not chosen:
        soonest = min(rich, key=lambda group: (_days_until(simulation, place_id, group, rich[group]) or 999, group))
        return "", f"This ground is worked out for now.{_again(simulation, place_id, soonest, rich[soonest])}"
    if not stands(simulation, place_id)[chosen]:
        return "", (f"There is no {_name(simulation, chosen)} left here worth taking."
                    f"{_again(simulation, place_id, chosen, rich[chosen])}")
    row = _row(simulation, chosen)
    return (chosen, "") if carrying.fits(simulation, row, 1) else ("", carrying.no_room(simulation, row))


def _found(group: str, level: str, strong: bool) -> int:
    if group == "luxury":
        return 1 if strong else 0
    thirds = (1 if strong else 0) + THIRDS.get(level, 0)
    return -(-PLAIN_GO[group] * (3 + thirds) // 3)


def gather(simulation: Mapping[str, Any], good: str = "", *, turn_key: str, now: int) -> Any:
    """One go at the ground where the hero stands: two hours, and a Wisdom check with the trade that gathers the good."""
    from app.apps.rpg.rules import rolls, routines, weather
    from app.apps.rpg.rules.checks import DIFFICULTIES
    from app.apps.rpg.rules.dice import die
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules import economy_figures as F
    from app.apps.rpg.rules.economy.livelihood import Outcome
    from app.apps.rpg.rules.nature import burnt
    from app.apps.rpg.rules.settings import check_shift

    here = routines.hero_location(simulation)
    group, why = refusal(simulation, here, good, now)
    if why:
        return Outcome(lines=[why], refused=True)
    trade = GATHERS.get(group, "")
    level = T.level(simulation, trade) if trade else ""
    target = DIFFICULTIES["moderate"] + check_shift(simulation)
    if group == "medicine":
        target = weather.forage(simulation, weather.here(simulation, here, now)).of(target)
    if group in burnt.GROWS:
        target += burnt.forage(simulation, here, now)
    natural = rolls.d20(f"gather.{here}.{group}|{turn_key}").natural
    terms = [rolls.attribute_term(simulation, "wisdom")]
    if level:
        terms.append({"label": T.word(simulation, trade).capitalize(), "value": T.BONUS[level]})
    bonus = rolls.total(terms)
    total = natural + bonus
    done = total >= target or natural == 20
    strong = total >= target + STRONG_BY or natural == 20
    roll = f"d20 {natural} {'+' if bonus >= 0 else '-'} {abs(bonus)} = {total} against {target}"
    shown = (die("Gather", natural, bonus=bonus, against=target, result="success" if done else "failure", chosen=True,
                 terms=terms),)
    row, spent = _row(simulation, group), T.spent(simulation, F.GATHER_MINUTES)
    units = _found(group, level, strong) if done else 0
    if not units:
        return Outcome([spent], [f"You spend two hours looking for {row['name']} worth carrying ({roll}) and find none."],
                       minutes=F.GATHER_MINUTES, rolls=shown)
    there = stands(simulation, here)[group]
    room = carrying.fits(simulation, row, units)
    taken = min(units, there, room)
    worked = _worked(simulation, here, group, taken)
    lines = [f"You gather {taken} × {row['name']} ({roll})."]
    if room < min(units, there):
        lines.append(f"There is more here, but you have room for only {taken}; the rest stays where it is.")
    elif there <= units:
        after = {"left": worked.left, "day": worked.day}
        lines.append(f"That is all there is of it for now.{_again(simulation, here, group, _rich(simulation, here)[group], after)}")
    changes = [spent, M.good_row(simulation, group, taken)]
    found: list[Any] = []
    once = ""
    if natural == 20:
        found, told, once = _find(simulation, here, group, turn_key=turn_key,
                                  taken=taken * carrying.bulk_of(simulation, row["definition_id"]))
        lines += told
    return Outcome([*changes, worked.model_copy(update={"found": once}), *found], lines,
                   minutes=F.GATHER_MINUTES, rolls=shown)


def _worked(simulation: Mapping[str, Any], place_id: str, group: str, taken: int, *, besides: bool = False) -> Any:
    """The stand after ``taken`` units; the place's other rows that are full again go with it, unless it is what was
    found ``besides`` (the go's own row says so)."""
    from app.apps.rpg.foundation.state.changes import StandWorked

    day, rich = T.today(simulation), _rich(simulation, place_id)
    ground = _ground_id(simulation, place_id)
    rows = _d(_d(T.part(simulation).get(C.STANDS)).get(ground))
    full = [] if besides else [other for other in sorted(rows) if other != group and (
        other not in rich or _held(simulation, place_id, other, rich[other], day)
        >= FULL[other][rich[other]] * C.STAND_PARTS)]
    left = _held(simulation, place_id, group, rich[group], day) - taken * C.STAND_PARTS
    return StandWorked(place_id=ground, good=group, left=max(0, left), day=day, full=full)


# --- finds ---------------------------------------------------------------------------------------------------------

def _listed(simulation: Mapping[str, Any], place_id: str) -> tuple[str, list[dict[str, Any]]]:
    """(where its list is written, the author's things still to be found) for a place: its own list, else its site's,
    else its ground's."""
    from app.apps.rpg.rules.interactions.gear_items import definition

    gone = set(_l(T.part(simulation).get(C.FINDS)))
    rows = _authored(simulation, "finds")
    land = _land(simulation, place_id)
    for key, where in (("place", place_id), ("place", _ground_id(simulation, place_id)), ("ground", ground_of(land))):
        things = [_d(one) for row in rows if where and _s(row.get(key)) == where for one in _l(row.get("things"))]
        things = [one for one in things if definition(simulation, _s(one.get("item_id")))
                  and not (one.get("once") is True and f"{where}:{_s(one.get('item_id'))}" in gone)]
        if things:
            return where, things
    return "", []


def to_be_found(simulation: Mapping[str, Any], place_id: str) -> list[str]:
    """The definitions of its author's list for a place that are still to be found there."""
    return [_s(one.get("item_id")) for one in _listed(simulation, place_id)[1]]


def _find(simulation: Mapping[str, Any], place_id: str, asked: str, *, turn_key: str, taken: int
          ) -> tuple[list[Any], list[str], str]:
    """The one thing more of a natural 20 (8.4): (its changes, what is said, its mark when it is there once).
    ``taken``: the bulk the go itself took up."""
    from app.apps.rpg.foundation.core.determinism import deterministic_rng
    from app.apps.rpg.foundation.state.changes import ItemDropped
    from app.apps.rpg.rules.economy import carrying
    from app.apps.rpg.rules.interactions.gear_items import make
    from app.apps.rpg.rules.interactions.items import kept_where_laid

    where, things = _listed(simulation, place_id)
    if things:
        weights = [max(1, _i(one.get("weight"), 1)) for one in things]
        thing = deterministic_rng(f"find.{place_id}", turn_key).choices(things, weights=weights)[0]
        definition = _s(thing.get("item_id"))
        added = make(simulation, definition)
        if added is not None:
            once = f"{where}:{definition}" if thing.get("once") is True else ""
            row = {"definition_id": definition, "name": added.name}
            if carrying.fits(simulation, row, 1, taken=taken):
                return [added], [f"And there is something more: {added.name}."], once
            bulk = carrying.bulk_of(simulation, definition)
            return ([added, ItemDropped(item_id=added.item_id, quantity=1, location_id=place_id,
                                        owner="hero" if kept_where_laid(simulation, place_id) else "")],
                    [f"And there is something more: {added.name}. It wants {bulk} of room and you haven't that much; you "
                     "leave it lying here."], once)
    others = [group for group in _rich(simulation, place_id) if group != asked]
    if not others:
        return [], [], ""
    other = min(others, key=lambda group: (-_base(simulation, group), group))
    row = _row(simulation, other)
    if not stands(simulation, place_id)[other]:
        return [], [], ""
    if not carrying.fits(simulation, row, 1, taken=taken):
        return [], [f"You come upon {row['name']} too, and have no room for it; it stays where it is."], ""
    return ([M.good_row(simulation, other, 1), _worked(simulation, place_id, other, 1, besides=True)],
            [f"And you come upon 1 × {row['name']} besides."], "")


__all__ = ["BEARS", "FULL", "GOODS", "PLAIN_GO", "RICH", "bears", "best", "borne", "gather", "ground_of", "has_light",
           "refusal", "room", "stands", "to_be_found", "where_told"]

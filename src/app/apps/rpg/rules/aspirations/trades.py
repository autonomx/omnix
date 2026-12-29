"""A trade, and how well (docs/rpg/design/npc-lives.md, section 4). Pure.

Trades are a closed list tied to the market's groups of goods. What someone can do is, in order: a row of the
``aspirations`` part (what changed in play); the author's ``trades`` on the person (at most 3, the level optional);
for a made person, what the words of their job name (``WORDS``). Whoever trades from a place is ``able`` in
``shopkeeping`` too, and in a craft their own job names. A level not given is drawn by the seed, ``learning`` or
``able``, never ``master``, and age only moves the odds. Selling a group's goods never makes anyone able to make them.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship as K
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.rules.health.healers import WORDS as HEALER_WORDS
from app.apps.rpg.foundation.state.reads import world_of as _world

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest

MAKES = {"shopkeeping": (), "smithing": ("metal", "tools", "arms", "armour"), "weaving": ("cloth",),
         "carpentry": ("timber",), "masonry": ("stone",), "husbandry": ("livestock",), "cooking": ("food", "drink"),
         "healing": ("medicine",), "fine_work": ("luxury",), "guarding": ()}
WORDS = {
    "smithing": re.compile(r"\b(smith|blacksmith|armou?rer|farrier|weaponsmith|metalwork)", re.I),
    "weaving": re.compile(r"\b(weaver|tailor|seamstress|dyer|spinner|clothier)", re.I),
    "carpentry": re.compile(r"\b(carpenter|joiner|woodwork|cooper|wheelwright|shipwright)", re.I),
    "masonry": re.compile(r"\b(mason|stonecutter|stoneworker|bricklayer|quarr)", re.I),
    "husbandry": re.compile(r"\b(farmer|herder|shepherd|stockman|swineherd|goatherd|rancher|drover)", re.I),
    "cooking": re.compile(r"\b(cook|baker|brewer|innkeep|tavern|alewife|barkeep|butcher)", re.I),
    "healing": HEALER_WORDS,
    "fine_work": re.compile(r"\b(jeweller|jeweler|goldsmith|silversmith|engraver|glassblower|artisan)", re.I),
    "guarding": re.compile(r"\b(guard|watchman|sentry|soldier|bodyguard)", re.I),
}
LEVEL_RANK = {"learning": 1, "able": 2, "master": 3}


def of_job(text: str) -> list[str]:
    """The crafts the words of a job name, in the list's order."""
    return [trade for trade, words in WORDS.items() if words.search(text or "")]


def _drawn(simulation: Mapping[str, Any], npc_id: str, trade: str) -> str:
    """A level not given: ``able`` for half of those at twenty, nine in ten at forty; seven in ten with no age."""
    age = K.age_years(simulation, npc_id, 0)
    chance = 70 if age is None else max(20, min(90, 50 + 2 * (age - 20)))
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    roll = rng_for(seed, 0, "aspirations:trade_level", stable_sub_index(f"{npc_id}|{trade}")).randrange(100)
    return "able" if roll < chance else "learning"


def came_with(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """What someone could do when the campaign began, read from the world (no row)."""
    from app.apps.rpg.rules.occupation import trades_from

    world = _world(simulation)
    person = _d(_d(world.get("npcs")).get(npc_id))
    found: dict[str, str] = {}
    for row in _l(person.get("trades"))[:B.PERSON_TRADES_MOST]:
        trade, level = _s(_d(row).get("trade")), _s(_d(row).get("level"))
        if trade in B.TRADE_LIST:
            found[trade] = level if level in B.LEVELS else _drawn(simulation, npc_id, trade)
    job = _s(person.get("role"))
    sells = bool(trades_from(world, npc_id))
    if person.get("made") or sells:  # a made person's job, or a keeper's own craft, says it
        for trade in of_job(job):
            found.setdefault(trade, "able" if sells else _drawn(simulation, npc_id, trade))
    if sells:
        found["shopkeeping"] = max(found.get("shopkeeping", "able"), "able", key=LEVEL_RANK.__getitem__)
    return found


def levels(simulation: Mapping[str, Any], npc_id: str) -> dict[str, str]:
    """What someone can do now: the world's, with what changed in play over it."""
    found = came_with(simulation, npc_id)
    for trade, row in _d(_d(_d(_sections.aspirations_of(simulation)).get(B.TRADES)).get(npc_id)).items():
        level = _s(_d(row).get("level"))
        if level in B.LEVELS:
            found[_s(trade)] = level
    stall = _s(_d(_d(_sections.jobs_of(simulation)).get(npc_id)).get("what")) == "stall"
    if stall:
        found["shopkeeping"] = max(found.get("shopkeeping", "able"), "able", key=LEVEL_RANK.__getitem__)
    return dict(sorted(found.items()))


def able(simulation: Mapping[str, Any], npc_id: str, trade: str) -> bool:
    return LEVEL_RANK.get(levels(simulation, npc_id).get(trade, ""), 0) >= LEVEL_RANK["able"]


def room(simulation: Mapping[str, Any], npc_id: str, trade: str) -> bool:
    """Whether someone's row for a trade is kept already or a new one fits: three a person, and the part's limit in
    all (what they came with is read from the world, not kept)."""
    rows = _d(_d(_d(_sections.aspirations_of(simulation)).get(B.TRADES)))
    return trade in _d(rows.get(npc_id)) or len(_d(rows.get(npc_id))) < B.PERSON_TRADES_MOST and sum(len(_d(one)) for one in rows.values()) < B.TRADES_MOST


def master(simulation: Mapping[str, Any], npc_id: str, trade: str) -> bool:
    return levels(simulation, npc_id).get(trade, "") == "master"


def able_in(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    return {trade for trade, level in levels(simulation, npc_id).items() if LEVEL_RANK[level] >= LEVEL_RANK["able"]}


def taught_in(simulation: Mapping[str, Any], settlement: str, towns: Nearest | None = None) -> dict[str, list[str]]:
    """Each trade somebody living in the settlement is able in, with who."""
    from app.apps.rpg.rules.undertakings.people import residents

    found: dict[str, list[str]] = {}
    for npc_id in residents(simulation, towns).get(settlement) or ():
        for trade in sorted(able_in(simulation, npc_id)):
            found.setdefault(trade, []).append(npc_id)
    return found


__all__ = ["LEVEL_RANK", "MAKES", "WORDS", "able", "able_in", "came_with", "levels", "master", "of_job", "room", "taught_in"]

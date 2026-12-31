"""Where an aspiration comes from (docs/rpg/design/npc-lives.md, sections 2 and 3). Pure.

The first that fits: what has happened to them (their row); an author's mark on a goal (``aspires``, ``none``
included); for someone an author wrote with goals, none marked, nothing (Q-711); else their nature, from the seed, the
bent, and the age and work they came into the campaign with. Four adults in ten want something; under 25 twice as
likely to want a trade or better work, an elder more likely to pass theirs on. Never anyone undertakings never picks.
What it is ``of`` is settled when its row is written (``of_for``), from what there is that day.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import TYPE_CHECKING, Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship as K
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.rules.aspirations import trades as T, travel
from app.apps.rpg.foundation.state.reads import seed_of as _seed
from app.apps.rpg.foundation.state.reads import world_of as _world
from app.apps.rpg.rules.economy import ventures
from app.apps.rpg.rules.homes import moved_to
from app.apps.rpg.rules.occupation import handed_from
from app.apps.rpg.rules.undertakings.settled_life import settled_lives

if TYPE_CHECKING:
    from app.apps.rpg.rules.word.nearest import Nearest

WANTS_IN = 40  # adults in a hundred who want something (Q-709)
WEIGHTS = {"learn_trade": 40, "own_place": 25, "better_work": 20, "pass_it_on": 15}
ELDER_PASS_ON = 30
YOUNG, ELDER = 25, 60
EVENING = 18


def roll(simulation: Mapping[str, Any], purpose: str, key: str, day: int = 0) -> Any:
    return rng_for(_seed(simulation), day, f"aspirations:{purpose}", stable_sub_index(key))


def row_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return dict(_d(_d(_d(_sections.aspirations_of(simulation)).get(B.PEOPLE)).get(npc_id)))


def _goals(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    return [_d(goal) for routine in _l(_world(simulation).get("routines")) if _s(_d(routine).get("npc_id")) == npc_id
            for goal in _l(_d(routine).get("goals"))]


def mark_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """The author's mark: the goal that has ``aspires``, or {}."""
    return next((goal for goal in _goals(simulation, npc_id) if _s(goal.get("aspires"))), {})


def keeps_counter(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.occupation import trades_from
    from app.apps.rpg.foundation.state.settlements import settlement_of

    trade = trades_from(_world(simulation), npc_id)
    home = moved_to(simulation, npc_id)
    if home and (not trade or settlement_of(_world(simulation), trade) != home):
        return ventures.own_stall(simulation, npc_id)  # the counter they left behind is another's (relocate.successor)
    return bool(trade) or ventures.sells(simulation, npc_id) or bool(handed_from(simulation, npc_id))


def _works_late(simulation: Mapping[str, Any], npc_id: str) -> bool:
    from app.apps.rpg.rules.occupation import work_of

    work = work_of(simulation, npc_id)
    return bool(work and not work.guessed and any(end > EVENING for _, end in work.hours))


def settlement_of(simulation: Mapping[str, Any], npc_id: str, towns: Nearest | None = None) -> str:
    from app.apps.rpg.rules.word.reputation import person_settlement

    return person_settlement(simulation, npc_id, towns)


def open_kinds(simulation: Mapping[str, Any], npc_id: str, towns: Nearest | None = None) -> list[str]:
    """The kinds nature may give someone (section 2's second table), in the list's order."""
    mine = T.able_in(simulation, npc_id)
    taught = set(T.taught_in(simulation, settlement_of(simulation, npc_id, towns), towns))
    counter = keeps_counter(simulation, npc_id)
    found = []
    if taught - mine:
        found.append("learn_trade")
    if not counter:
        found.append("own_place")
    if not counter and _works_late(simulation, npc_id):
        found.append("better_work")
    if mine:
        found.append("pass_it_on")
    return found


def excluded(simulation: Mapping[str, Any], npc_id: str, never: Collection[str] | None = None) -> bool:
    """Never anyone undertakings never picks (section 3; ``never``, when a pass has read them already), nor the dead."""
    from app.apps.rpg.rules.undertakings.people import never_picked

    if not K.alive(simulation, npc_id):
        return True
    return npc_id in (never_picked(simulation, lawless=False) if never is None else never)


def paused(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether what they want waits: they lead a settled life, or did until today (life-stories.md, Q-996). It starts
    no plan, is neither reached nor given up, and leads to nothing new; everyone who acts on a wish asks this."""
    return "paused" in row_of(simulation, npc_id) or npc_id in settled_lives(simulation)


def nature(simulation: Mapping[str, Any], npc_id: str, towns: Nearest | None = None) -> str:
    """What their nature wants, or '' (content): two draws that never change; which kinds are open is read now."""
    if roll(simulation, "wants", npc_id).randrange(100) >= WANTS_IN:
        return ""
    kinds = open_kinds(simulation, npc_id, towns)
    if not kinds:
        return ""
    age = K.age_years(simulation, npc_id, 0)
    weights = []
    for kind in kinds:
        weight = WEIGHTS[kind]
        if age is not None and age < YOUNG and kind in ("learn_trade", "better_work"):
            weight *= 2
        if age is not None and age >= ELDER and kind == "pass_it_on":
            weight = ELDER_PASS_ON
        weights.append(weight)
    return roll(simulation, "which", npc_id).choices(kinds, weights=weights)[0]


def aspiration_of(simulation: Mapping[str, Any], npc_id: str, never: Collection[str] | None = None,
                  towns: Nearest | None = None) -> dict[str, Any]:
    """``{"id", "wants", "of", "because", "shares", "state", "kept"}``, or {} for someone content. ``kept`` says it is
    their row; otherwise it is what the author or their nature gives them, its ``of`` not settled yet."""
    row = row_of(simulation, npc_id)
    if row:
        return {**row, "kept": True, "shares": _s(_d(row.get("because")).get("shares"))}
    if excluded(simulation, npc_id, never):
        return {}
    mark = mark_of(simulation, npc_id)
    if mark:
        wants = _s(mark.get("aspires"))
        if wants == "none":
            return {}
        return {"id": f"aspiration:{npc_id}:1", "wants": wants, "of": dict(_d(mark.get("of"))), "state": "pursued",
                "because": {"author": _s(mark.get("goal_id")), "shares": _s(mark.get("shares"))},
                "shares": _s(mark.get("shares")), "kept": False}
    person = _d(_d(_world(simulation).get("npcs")).get(npc_id))
    if _goals(simulation, npc_id) and not person.get("made"):
        return {}  # their author said nothing about it (Q-711)
    wants = nature(simulation, npc_id, towns)
    if not wants:
        return {}
    return {"id": f"aspiration:{npc_id}:1", "wants": wants, "of": {}, "state": "pursued",
            "because": {"nature": True}, "shares": "", "kept": False}


def _passed_on(simulation: Mapping[str, Any], npc_id: str, mine: Collection[str], day: int,
               never: Collection[str] | None, towns: Nearest | None = None) -> list[str]:
    """The trades somebody wants to pass on, and has room for a pupil in, to one who wants to learn no trade in
    particular: those of their own town, else of whoever is near enough to learn from (``travel.fits``)."""
    from app.apps.rpg.rules.aspirations import lessons as L
    from app.apps.rpg.rules.undertakings.people import never_picked, residents

    if never is None:
        never = never_picked(simulation, lawless=False)
    home = settlement_of(simulation, npc_id, towns)
    here: set[str] = set()
    near: set[str] = set()
    for settlement, people in residents(simulation, towns).items():
        for one in people if not here or settlement == home else ():
            wish = aspiration_of(simulation, one, never, towns) if one != npc_id else {}
            if _s(wish.get("wants")) != "pass_it_on" or _s(wish.get("state")) != "pursued":
                continue
            trade = _s(of_for(simulation, one, "pass_it_on", wish.get("of"), towns=towns).get("trade"))
            if not trade or trade in mine or len(L.pupils_of(simulation, one)) >= B.PUPILS_MOST:
                continue
            if settlement == home:
                here.add(trade)
            elif trade not in near and travel.fits(simulation, one, npc_id, day):
                near.add(trade)
    return sorted(here or near)


def of_for(simulation: Mapping[str, Any], npc_id: str, wants: str, given: Mapping[str, Any] | None = None,
           day: int = 0, never: Collection[str] | None = None, towns: Nearest | None = None) -> dict[str, str]:
    """What it is of, settled from what there is today; {} while there is nothing for it to be of."""
    given = {_s(key): _s(value) for key, value in _d(given).items() if _s(value)}
    settlement = settlement_of(simulation, npc_id, towns)
    mine = T.able_in(simulation, npc_id)
    pick = roll(simulation, f"of:{wants}", npc_id, day)
    if wants == "learn_trade":
        if given.get("trade"):
            return {"trade": given["trade"]} if given["trade"] not in mine else {}
        choices = _passed_on(simulation, npc_id, mine, day, never, towns) or sorted(
            trade for trade in T.taught_in(simulation, settlement, towns) if trade not in mine)
        return {"trade": choices[pick.randrange(len(choices))]} if choices else {}
    if wants == "pass_it_on":
        trade = given.get("trade") or next((one for one in sorted(mine) if one != "shopkeeping"),
                                           "shopkeeping" if "shopkeeping" in mine else "")
        return {"trade": trade} if trade in mine else {}
    if wants == "better_work":
        way = given.get("way") or "evenings_free"
        if way == "trade" and not given.get("trade"):
            return {}
        if way == "away_from" and not given.get("from"):
            return {}
        return {"way": way, **{key: given[key] for key in ("trade", "from") if key in given}}
    if wants == "own_place":
        open_groups = [group for group, _ in ventures.trades(simulation, settlement)]
        if given.get("goods"):
            return {"goods": given["goods"]} if given["goods"] in open_groups else {}
        sellable = [group for group in open_groups
                    if "shopkeeping" in mine or any(group in T.MAKES[trade] for trade in mine)]
        lessons = () if sellable or not open_groups else T.taught_in(simulation, settlement, towns)
        choices = sellable or [group for group in open_groups if any(group in T.MAKES[trade] for trade in lessons)]
        return {"goods": choices[pick.randrange(len(choices))]} if choices else {}
    if wants in ("make_peace", "be_forgiven"):
        return {"with": given["with"]} if given.get("with") else {}
    if wants == "mastery":  # a trade they are able in, and someone in their settlement is master of
        masters = {trade for trade, who in T.taught_in(simulation, settlement, towns).items()
                   if any(T.master(simulation, one, trade) for one in who if one != npc_id)}
        trade = given.get("trade") or next((one for one in sorted(mine) if one in masters), "")
        return {"trade": trade} if trade in mine and trade in masters and not T.master(simulation, npc_id, trade) else {}
    return {}


__all__ = ["WANTS_IN", "WEIGHTS", "aspiration_of", "excluded", "keeps_counter", "mark_of", "nature", "of_for",
           "open_kinds", "paused", "roll", "row_of", "settlement_of"]

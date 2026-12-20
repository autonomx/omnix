"""The choice: who begins something today, and what (docs/rpg/design/undertakings.md, section 4). Pure; no model call.

For each person of an active settlement it takes the first of: an open trouble some kind could really answer here;
their aspiration ([npc-lives.md], not built yet); nothing, which is most people on most days. Then it weighs the
motive, the character (``bent.character_of``) and the means (the kind's *must* requirements). A seeded roll picks at
most one new undertaking a settlement a day, under the setting's cap there and ``WORLD_MOST`` in the world. When there
is room for fewer than want to start, the hero's settlement goes first and the rest take turns, the longest without one
first, ties by id. A kind that ended there in the last ``RECENT_DAYS`` counts half. No one becomes a criminal from
nothing: a lawless kind needs a trouble and a character that allows it.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CharacterKept, StateChange, UndertakingBegan
from app.apps.rpg.rules.undertakings import figures as F
from app.apps.rpg.rules.undertakings.kinds import burgle, venture

KINDS = {burgle.KIND: burgle, venture.KIND: venture}


def _section(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.undertakings_of(simulation))


def active(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The active settlements, each ``{"since", "ended"}``."""
    return {_s(key): _d(row) for key, row in sorted(_d(_section(simulation).get("places")).items())}


def busy(simulation: Mapping[str, Any]) -> set[str]:
    """Who is in an undertaking now, or asked into one (a meeting planned to recruit them)."""
    rows = [_d(row) for row in _d(_section(simulation).get("live")).values()]
    return ({_s(_d(member).get("npc_id")) for row in rows for member in _l(row.get("members"))
             if _d(member).get("in") is not False}
            | {_s(_d(step).get("with")) for row in rows for step in _l(row.get("steps"))
               if _s(_d(step).get("with")) and _s(_d(step).get("state")) == "planned"})


def hero_settlement(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.word.travel import nearest_settlement

    here = routines.hero_location(simulation)
    return nearest_settlement(simulation, here)[0] if here else ""  # a place outside any: the nearest by road


def _order(simulation: Mapping[str, Any], places: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """The hero's settlement first; then the longest without one, ties by id."""
    here = hero_settlement(simulation)
    live = [_d(row) for row in _d(_section(simulation).get("live")).values()]

    def last(settlement: str) -> int:
        ended = [int(day or 0) for day in _d(_d(places.get(settlement)).get("ended")).values()]
        began = [int(row.get("since") or 0) for row in live if _s(row.get("settlement")) == settlement]
        return max([*ended, *began, int(_d(places.get(settlement)).get("since") or 0)])

    return sorted(places, key=lambda settlement: (settlement != here, last(settlement), settlement))


def _candidates(simulation: Mapping[str, Any], settlement: str, people: list[str], day: int, *, never: set[str],
                recent: Mapping[str, int], lawless_never: set[str] = frozenset()
                ) -> list[tuple[int, str, dict[str, Any], Any, list[tuple[str, list[str]]]]]:
    """Every fit person, trouble and kind here, with its weight, by person then trouble then kind."""
    from app.apps.rpg.rules.undertakings.bent import character_of
    from app.apps.rpg.rules.undertakings.troubles import open_of, tried

    rested = {_s(key): int(value or 0) for key, value in _d(_section(simulation).get("rested")).items()}
    taken = busy(simulation)
    out = []
    for npc_id in people:
        if npc_id in never or npc_id in taken or (npc_id in rested and day - rested[npc_id] < F.REST_DAYS):
            continue
        for trouble in open_of(simulation, npc_id):
            if _s(trouble.get("answering")):
                continue
            for kind, module in sorted(KINDS.items()):
                if _s(trouble.get("kind")) not in module.ANSWERS or kind in tried(trouble):
                    continue
                if module.LAWLESS and npc_id in lawless_never:  # a quest on offer needs them too (section 4)
                    continue
                trades = module.means(simulation, npc_id, settlement)
                if not trades:
                    continue
                weight = module.weight(character_of(simulation, npc_id))
                if kind in recent and day - recent[kind] < F.RECENT_DAYS:
                    weight = weight // 2
                if weight > 0:
                    out.append((weight, npc_id, trouble, module, trades))
    return out


def choose(simulation: Mapping[str, Any], day: int, residents: Mapping[str, list[str]]) -> list[StateChange]:
    """Today's new undertakings, at most one a settlement."""
    from app.apps.rpg.rules.settings import undertakings as setting
    from app.apps.rpg.rules.undertakings.bent import kept
    from app.apps.rpg.rules.undertakings.people import never_picked

    level = setting(simulation)
    if level not in F.CAPS:
        return []
    live = [_d(row) for row in _d(_section(simulation).get("live")).values()]
    room = F.WORLD_MOST - len(live)
    places = {key: row for key, row in active(simulation).items() if int(row.get("since") or 0) < day}
    if room <= 0 or not places:
        return []
    never = never_picked(simulation, lawless=False)
    lawless_never = never_picked(simulation, lawless=True)
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    made = int(_section(simulation).get("made") or 0)
    out: list[StateChange] = []
    held = kept(simulation)
    from app.apps.rpg.foundation.state.undertakings_book import BENTS_MOST
    from app.apps.rpg.rules.dialogue.profiles import has_profile

    if len(held) >= BENTS_MOST:  # no character can be kept: only those already known or kept may begin one
        never = never | {npc for people in residents.values() for npc in people
                         if npc not in held and not has_profile(simulation, npc)}
    for settlement in _order(simulation, places):
        if room <= 0:
            break
        if sum(1 for row in live if _s(row.get("settlement")) == settlement) >= F.CAPS[level]:
            continue
        rng = rng_for(seed, day, "undertakings:start", stable_sub_index(settlement))
        if rng.randrange(100) >= F.START_IN[level]:
            continue
        recent = {_s(kind): int(when or 0) for kind, when in _d(places[settlement].get("ended")).items()}
        fit = _candidates(simulation, settlement, list(residents.get(settlement) or ()), day, never=never,
                          recent=recent, lawless_never=lawless_never)
        if not fit:
            continue
        weight, npc_id, trouble, module, trades = rng.choices(fit, weights=[row[0] for row in fit])[0]
        trade = trades[rng.randrange(len(trades))]
        record = module.begun(simulation, npc_id=npc_id, trouble=trouble, settlement=settlement, day=day,
                              trade=trade, undertaking_id=f"undertaking:{day}:{made}")
        if record is None:
            continue
        out.append(UndertakingBegan(undertaking={**record, "since": day}))
        if npc_id not in held and not has_profile(simulation, npc_id):  # their bent decided it: it is who they are
            out.append(CharacterKept(npc_ids=(npc_id,)))  # now (Q-695)
            held = {*held, npc_id}
        made += 1
        room -= 1
    return out


__all__ = ["KINDS", "active", "busy", "choose", "hero_settlement"]

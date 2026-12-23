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
from app.apps.rpg.rules.undertakings.kinds import (
    blackmail,
    burgle,
    collect,
    courtship,
    employment,
    fence,
    help,
    investigate,
    learn,
    make_peace,
    organize,
    raise_coin,
    relocate,
    revenge,
    rob,
    sabotage,
    search,
    smuggle,
    venture,
)

KINDS = {module.KIND: module for module in (blackmail, burgle, collect, courtship, employment, fence, help, investigate,
                                            learn, make_peace, organize, raise_coin, relocate, revenge, rob,
                                            sabotage, search, smuggle, venture)}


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
                recent: Mapping[str, int], lawless_never: set[str] = frozenset(), ill: set[str] = frozenset(),
                at_once: bool = False, settled: set[str] = frozenset()
                ) -> list[tuple[int, str, dict[str, Any], Any, list[tuple[str, list[str]]]]]:
    """Every fit person, trouble and kind here, with its weight, by person then trouble then kind; ``at_once``, only
    the kinds that begin without the day's roll (``AT_ONCE``: revenge). A kind with ``RESTS`` off doesn't wait out
    its person's rest after the last one. Most kinds answer their person's own troubles; a ``NAMED`` one answers
    another's that names them (``collect``: a debt owed to them), a ``HELPS`` one another's whom they are fond of
    (``help``). Who is in ``settled`` leads a settled life: they have the few kinds of it, for a trouble alone."""
    from app.apps.rpg.rules.life_stories import switch
    from app.apps.rpg.rules.undertakings.bent import character_of
    from app.apps.rpg.rules.undertakings.settled_life import MAY
    from app.apps.rpg.rules.undertakings.troubles import open_of, tried

    rested = {_s(key): int(value or 0) for key, value in _d(_section(simulation).get("rested")).items()}
    taken, since = busy(simulation), day if switch.on() else None
    everyone = [row for row in open_of(simulation) if not _s(row.get("answering"))]
    out = []
    for npc_id in people:
        if npc_id in never or npc_id in taken:
            continue
        rest = F.FOLLOWED_REST_DAYS if switch.SHORT_RESTS and npc_id in switch.FOLLOWED else F.REST_DAYS
        resting = npc_id in rested and day - rested[npc_id] < rest
        before = len(out)
        for trouble in everyone:
            whose = ("own" if _s(trouble.get("who")) == npc_id else
                     "named" if _s(trouble.get("about")) == npc_id else "other")
            for kind, module in sorted(KINDS.items()):
                if _s(trouble.get("kind")) not in module.ANSWERS or kind in tried(trouble, since):
                    continue
                if npc_id in settled and kind not in MAY:
                    continue
                if whose != ("named" if getattr(module, "NAMED", False) else
                             "other" if getattr(module, "HELPS", False) else "own"):
                    continue
                if whose == "other" and not module.fond(simulation, npc_id, _s(trouble.get("who"))):
                    continue
                if (resting and getattr(module, "RESTS", True)) or (at_once and not getattr(module, "AT_ONCE", False)):
                    continue
                if hasattr(module, "takes") and not module.takes(simulation, trouble):
                    continue
                if not hasattr(module, "takes") and _s(trouble.get("about")) == "hero":
                    continue  # a wrong the hero did is answered by revenge, not by robbing someone else
                if module.LAWLESS and npc_id in lawless_never:  # a quest on offer needs them too (section 4)
                    continue
                trades = _asking(module.means(simulation, npc_id, settlement), ill)
                if not trades:
                    continue
                weight = module.weight(character_of(simulation, npc_id))
                if kind in recent and day - recent[kind] < F.RECENT_DAYS:
                    weight = weight // 2
                if weight > 0:
                    out.append((weight, npc_id, trouble, module, trades))
        if len(out) == before and not resting and not at_once and npc_id not in settled:
            # a trouble comes first; then what they want from life (npc-lives.md, section 5)
            from app.apps.rpg.rules.aspirations.kinds import candidates

            for need, module, trades in candidates(simulation, npc_id, settlement, day, KINDS):
                trades = _asking(trades, ill)
                if not trades:
                    continue
                out.append((max(1, module.weight(character_of(simulation, npc_id))), npc_id, need, module, trades))
            for need, trades in courtship.candidates(simulation, npc_id, settlement, day):  # a pair World lives chose
                trades = _asking(trades, ill)
                if not trades:
                    continue
                out.append((max(1, courtship.weight(character_of(simulation, npc_id))), npc_id, need, courtship,
                            trades))
    return out


def _asking(trades: list[tuple[str, list[str]]], ill: set[str]) -> list[tuple[str, list[str]]]:
    """The ways left when nobody ill is asked: a way that has to ask someone is none once everyone in it is ill."""
    if not ill:
        return trades
    well = [(aim, asked, [one for one in asked if one not in ill]) for aim, asked in trades]
    return [(aim, left) for aim, asked, left in well if left or not asked]


def _grudges(simulation: Mapping[str, Any], people: list[str]) -> bool:
    """Whether anyone here holds an open wrong against the hero: what revenge, begun at once, answers."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    here = set(people)
    return any(_s(row.get("who")) in here and _s(row.get("about")) == "hero" and _s(row.get("kind")) == "wronged"
               for row in open_of(simulation))


def choose(simulation: Mapping[str, Any], day: int, residents: Mapping[str, list[str]]) -> list[StateChange]:
    """Today's new undertakings, at most one a settlement."""
    from app.apps.rpg.rules.life_stories import switch
    from app.apps.rpg.rules.settings import undertakings as setting
    from app.apps.rpg.rules.undertakings.bent import kept, on_bent
    from app.apps.rpg.rules.health.sick import unwell
    from app.apps.rpg.rules.undertakings.people import never_picked
    from app.apps.rpg.rules.undertakings.settled_life import may_live

    level = setting(simulation)
    if level not in F.CAPS:
        return []
    live = [_d(row) for row in _d(_section(simulation).get("live")).values()]
    room = F.WORLD_MOST - len(live)
    places = {key: row for key, row in active(simulation).items() if int(row.get("since") or 0) < day}
    if room <= 0 or not places:
        return []
    ill = unwell(simulation, day)  # carrying an illness, shown or not: they begin nothing and are asked into nothing
    settled = may_live(simulation)
    never = (never_picked(simulation, lawless=False) - settled) | ill
    lawless_never = never_picked(simulation, lawless=True)
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    made = int(_section(simulation).get("made") or 0)
    out: list[StateChange] = []
    held, known = kept(simulation), on_bent(simulation)  # who has changed is known, kept or not (Q-850)
    from app.apps.rpg.foundation.state.undertakings_book import BENTS_MOST
    from app.apps.rpg.rules.dialogue.profiles import has_profile

    if len(held) >= BENTS_MOST:  # no character can be kept: only those already known or kept may begin one
        never = never | {npc for people in residents.values() for npc in people
                         if npc not in known and not has_profile(simulation, npc)}
    for settlement in _order(simulation, places):
        if room <= 0:
            break
        if sum(1 for row in live if _s(row.get("settlement")) == settlement) >= F.CAPS[level]:
            continue
        rng = rng_for(seed, day, "undertakings:start", stable_sub_index(settlement))
        recent = {_s(kind): int(when or 0) for kind, when in _d(places[settlement].get("ended")).items()}
        people = list(residents.get(settlement) or ())
        fit = (_candidates(simulation, settlement, people, day, never=never, recent={}, lawless_never=lawless_never,
                           ill=ill, at_once=True, settled=settled) if _grudges(simulation, people) else [])
        if not fit and rng.randrange(100) >= F.START_IN[level]:
            continue
        fit = fit or _candidates(simulation, settlement, people, day, never=never, recent=recent,
                                 lawless_never=lawless_never, ill=ill, settled=settled)
        if not fit:
            continue
        if switch.FIRST:  # measured alone: it takes the day from a neighbour (life-stories.md, step 1)
            fit = [row for row in fit if row[1] in switch.FOLLOWED] or fit
        weight, npc_id, trouble, module, trades = rng.choices(fit, weights=[row[0] for row in fit])[0]
        trade = trades[rng.randrange(len(trades))]
        from app.apps.rpg.foundation.state.changes import AspirationMoved
        from app.apps.rpg.rules.aspirations.kinds import acting, room as aspiration_room

        pending = [change for change in out if isinstance(change, AspirationMoved)]
        if _s(trouble.get("aspiration")) and aspiration_room(simulation, npc_id, pending) is None:
            continue  # another settlement's aspirant took the last row today
        record = module.begun(simulation, npc_id=npc_id, trouble=trouble, settlement=settlement, day=day,
                              trade=trade, undertaking_id=f"undertaking:{day}:{made}")
        if record is None:
            continue
        out.append(UndertakingBegan(undertaking={**record, "since": day}))
        if _s(trouble.get("aspiration")):  # begun for an aspiration: its row written, a venture the town's turn
            out += acting(simulation, trouble, module.KIND, settlement, day, pending)
        if npc_id not in {*held, *known} and not has_profile(simulation, npc_id):  # their bent decided it: it is who they are
            out.append(CharacterKept(npc_ids=(npc_id,)))  # now (Q-695)
            held = {*held, npc_id}
        made += 1
        room -= 1
    return out


__all__ = ["KINDS", "active", "busy", "choose", "hero_settlement"]

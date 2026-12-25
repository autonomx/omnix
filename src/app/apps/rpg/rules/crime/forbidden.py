"""A kind of power the law forbids (powers.md, section 9, Q-772 and Q-773): a watch row may name the sources it doesn't
allow, politics may change that list, and using one there is an offence when somebody notices. Pure.

- **Whose law** — the row over the place, by the row's own place: two towns kept by one watch have two lists. Without a
  watch that has a jail there is no offence.
- **Noticed** — a power done in the open by everybody there who is awake; a quiet one only by somebody awake who has that
  source themselves; either by a ward there that sees (``wards.seers``), which reports it itself. Unnoticed, nothing
  happened.
- **The stranger** — the first use the law would charge, by a hero who hasn't been told, brings a warning instead: it
  covers every use of that turn, and from then on they know. They know from the start what the town the story opens in
  forbids, and a law whose making reached them as news.
- **Once an hour** for each source and place, whoever of the party did it; the act is on the hero's record.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.reads import people_of
from app.apps.rpg.foundation.state.changes import ActCommitted, PowerLawTold, StateChange
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N
from app.apps.rpg.rules.crime.steal import Reaction, react
from app.apps.rpg.rules.intrigue.marks import marked
from app.apps.rpg.rules.powers import risk
from app.apps.rpg.rules.powers import world as powers_world
from app.apps.rpg.rules.powers.trail import Use
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.foundation.state.party_book import active_members

KIND = POLICY = "forbidden_power"
HOUR = 60
SAY_NOTHING = frozenset({"quiet", "hush"})  # those who saw it and wouldn't warn a stranger of the law


def _policy(simulation: Mapping[str, Any], row_place: str) -> dict[str, Any] | None:
    from app.apps.rpg.foundation.state import politics_book as S

    kept = _d(S.policies(simulation).get(row_place)).get(POLICY)
    return kept if isinstance(kept, dict) else None


def forbids(simulation: Mapping[str, Any], row_place: str) -> list[str]:
    """The sources a watch's row forbids now: the list politics left there, an empty one too, else the row's own."""
    policy = _policy(simulation, row_place)
    if policy is not None:
        return [_s(item) for item in _l(policy.get("sources")) if _s(item)]
    row = next((row for row in L.rows(L.world_of(simulation)) if _s(row.get("location_id")) == row_place), {})
    return [_s(item) for item in _l(row.get("forbids")) if _s(item)]


def forbidden_at(simulation: Mapping[str, Any], place: str) -> list[str]:
    """What the law over a place forbids: nothing where no watch with a jail keeps it."""
    row = L.row_for(L.world_of(simulation), place)
    return forbids(simulation, _s(row.get("location_id"))) if row and L.law_at(simulation, place) else []


def licence(source: str, row_place: str) -> str:
    """What a licence for a source under one row is called: no road or office asks for it by that name."""
    return f"{KIND}:{source}@{row_place}"


def licensed(simulation: Mapping[str, Any], source: str, row_place: str) -> bool:
    """Whether the party carries the licence for a source where a row counts: bought once, good for all of them."""
    from app.apps.rpg.rules.interactions.items import inventory_items

    wanted = licence(source, row_place)
    theirs = (_d(row) for one in active_members(simulation) for row in _l(_d(_d(one).get("inventory")).get("items")))
    return any(_s(_d(row).get("permit")) == wanted for row in (*inventory_items(simulation), *theirs))


def knows(simulation: Mapping[str, Any], row_place: str, source: str) -> bool:
    """Whether the hero knows a row forbids a source."""
    from app.apps.rpg.foundation.state import word_book as word_state

    if source in _d(_d(_d(_sections.powers_of(simulation)).get("told")).get(row_place)):
        return True
    world = L.world_of(simulation)
    row = next((row for row in L.rows(world) if _s(row.get("location_id")) == row_place), {})
    start = _s(world.get("start_location_id"))
    if start and source in _l(row.get("forbids")) and L.row_settlement(world, row) == (settlement_of(world, start) or start):
        return True
    word = _s(_d(_d(_policy(simulation, row_place)).get("words")).get(source))
    return bool(word and word_state.heard(simulation, word))


def known_here(simulation: Mapping[str, Any], place: str) -> list[str]:
    """The powers the hero knows to be forbidden at a place, as the world calls them."""
    row_place = _s(L.row_for(L.world_of(simulation), place).get("location_id"))
    return [source_name(simulation, source) for source in forbidden_at(simulation, place) if knows(simulation, row_place, source)]


def known_law(simulation: Mapping[str, Any], power: Any, place: str) -> str:
    """The law a choice shows with a power where the hero stands: only one they know of, and hold no licence against."""
    row_place = _s(L.row_for(L.world_of(simulation), place).get("location_id"))
    source = _s(getattr(power, "source", ""))
    if source not in forbidden_at(simulation, place) or not knows(simulation, row_place, source) \
            or licensed(simulation, source, row_place):
        return ""
    return f"{source_name(simulation, source)} is forbidden here."


def source_name(simulation: Mapping[str, Any], source: str) -> str:
    name = _s(powers_world.source(simulation, source).get("name")) or source
    return f"{name[:1].upper()}{name[1:]}"


def watched(simulation: Mapping[str, Any], power: Any, place: str, who: N.Present | None = None) -> list[str]:
    """Who would notice a power used here and now, of those who aren't of the party."""
    awake = (who or N.present(simulation)).awake
    if risk.seen_by_all(simulation, power):
        return list(awake)
    people = people_of(simulation)
    return [npc for npc in awake if _s(_d(people.get(npc)).get("power_user")) == power.source]


def used(simulation: Mapping[str, Any], uses: Sequence[Use], *, fighting: bool = False, who: N.Present | None = None) -> Reaction:
    """What the law makes of a turn's powers, from the campaign as it stood when they were used: for each source it
    forbids here, a warning, an offence, or nothing where nobody noticed. ``who``: those there to notice, now by default."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.powers import wards

    here = routines.hero_location(simulation)
    unlawful = forbidden_at(simulation, here) if uses else []
    if not unlawful:
        return Reaction()
    world, who = L.world_of(simulation), who or N.present(simulation)
    row_place = _s(L.row_for(world, here).get("location_id"))
    changes: list[StateChange] = []
    lines: list[str] = []
    guards: list[str] = []
    law_id, attacker = L.law_at(simulation, here), ""
    for source in dict.fromkeys(use.power.source for use in uses):
        mine = [use for use in uses if use.power.source == source]
        act_id = f"act:{KIND}:{L.now(simulation) // HOUR}:{row_place}:{source}"
        if source not in unlawful or licensed(simulation, source, row_place) \
                or act_id in _d(L.state(simulation).get(LB.ACTS)):
            continue
        seen = {npc: use.user_id for use in reversed(mine) for npc in watched(simulation, use.power, here, who)}
        noticed = [npc for npc in who.awake if npc in seen]
        ward = next(iter(wards.seers(simulation, here, of=mine[0].user_id)), None)
        if not noticed and ward is None:
            continue
        decisions = N.decisions(simulation, noticed, victim_id="", law_id=law_id, took=False)
        name = source_name(simulation, source)
        if not knows(simulation, row_place, source):
            warner = next((npc for npc in noticed if L.law_of_guard(world, npc) == law_id), "") or next(
                (_s(row.get("npc_id")) for row in decisions if row.get("decision") not in SAY_NOTHING), "")
            if warner or ward is not None:
                changes.append(PowerLawTold(place_id=row_place, source=source, at=L.now(simulation)))
                lines.append(f"{N.named(world, [warner]) if warner else ward.name[:1].upper() + ward.name[1:]} warns you: {name} is "  # type: ignore[union-attr]
                             "forbidden here. Next time it's the law's business.")
            continue
        doers = set(seen.values()) or {use.user_id for use in mine}
        doer = "" if "player" in doers else next(iter(seen.values()), mine[0].user_id)
        act = ActCommitted(act_id=act_id, law_id=law_id, kind=KIND, place_id=here, present=noticed,
                           companions=list(N.companions_at(simulation)), decisions=decisions, band="failure",
                           day=L.today(simulation), minute=L.now(simulation), doer=doer)
        act = act if doer else marked(simulation, act)
        after = react(simulation, act, list(act.decisions), victim="")
        changes += [act, *after.changes]
        if fighting:  # nobody is arrested out of a fight: the case is on the record, and the watch comes to it after
            lines.append(f"{name} is forbidden here" + (f", and {N.named(world, noticed)} saw it." if noticed else "."))
            continue
        lines += [f"{name} is forbidden here.", *after.lines]
        guards += [npc for npc in _l(after.arrest.get("npc_ids")) if npc not in guards]
        attacker = attacker or after.attacker
    return Reaction(changes=changes, lines=lines, arrest={"law_id": law_id, "npc_ids": guards} if guards else {},
                    attacker="" if guards else attacker)


__all__ = ["KIND", "POLICY", "forbidden_at", "forbids", "known_here", "known_law", "knows", "licence", "licensed", "source_name",
           "used", "watched"]

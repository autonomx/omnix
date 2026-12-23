"""Who is held, by whom and where (docs/rpg/design/stealth-and-intrigue.md, section 15). Pure reads.

Somebody is held by one of three: a law, for an act of theirs (``crime/others.held_now``); people who are no law, by
the world's own field, a quest's fact or the road's captors who took a companion; and a law again, until the next
morning, for a companion who helped the hero out of its cells or was left when the party fled from it. The last two
are the ``captives`` rows; ``held`` reads all of them as one.

Whose place the hero doesn't know (``unknown_place``) is no reader's to give away: the browser, the lines of who
leaves for where, somebody asked for by name, a card of a quest.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import captives_book as CB
from app.apps.rpg.foundation.state.changes import CaptiveTold, StateChange

HELD = "held"  # the activity of somebody held
GUARD = "keeping watch"  # and of the road's captors beside them
RANSOM_MEALS = 20  # a companion's price: meals, for each level and one


def _int(value: Any) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


@dataclass(frozen=True)
class Held:
    npc_id: str
    place_id: str
    by: str = ""  # a law, a group, or the person who speaks for those who hold them
    law: bool = False
    why: str = ""  # authored, fled, fact, accomplice; "act" for somebody a law holds for their own act
    ransom: int = 0
    known: bool = False  # the hero knows where
    told_as: str = ""


def part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.intrigue_of(simulation))


def rows(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The rows of those held by people who are no law, and of a helper a law holds."""
    return CB.held(part(simulation))


def rows_kept(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Every row, those ``over`` whose captors haven't gone yet included."""
    return CB.rows(part(simulation))


def row_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return rows(simulation).get(npc_id, {})


def is_held(simulation: Mapping[str, Any], npc_id: str) -> bool:
    return npc_id in rows(simulation)


def missed(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the hero knows that ``npc_id`` is held: one of the party, or told of (section 16)."""
    from app.apps.rpg.rules.party.members import member

    row = row_of(simulation, npc_id)
    return bool(row) and bool(
        row.get("known") or row.get("told_as") or member(simulation, npc_id) is not None)


def _living(simulation: Mapping[str, Any], npc_id: str) -> bool:
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    return bool(person) and person.get("dead") is not True


def was_freed(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether one of the world's own captives was got out alive: what a quest's ``freed`` asks."""
    return npc_id in CB.freed(part(simulation))


def of_the_road(row: Mapping[str, Any]) -> bool:
    """Whether the road's captors hold them, who have no days of their own."""
    return "others" in row


def captors(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """The road's captors of a row, those alive, whoever speaks for them first."""
    if not of_the_road(row):
        return []
    first, others = _s(row.get("by")), sorted(_s(npc) for npc in _l(row.get("others")))
    return [npc for npc in (first, *others) if npc and _living(simulation, npc)]


def speaker(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The person who speaks for those who hold somebody, "" for none: the road's first captor, or the lowest id of the
    living others; of a gang, whoever of it is there now and awake; the one person who holds them."""
    row = row_of(simulation, npc_id)
    if of_the_road(row):
        return next(iter(captors(simulation, row)), "")
    by = _s(row.get("by"))
    if _living(simulation, by):
        return by
    return next(iter(sorted(watching(simulation, npc_id))), "")


def group_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """The group that holds somebody, "" when its captors have none."""
    from app.apps.rpg.rules.consequences import group_members

    by = _s(row.get("by"))
    if by in _d(_d(_sections.world_model_of(simulation)).get("groups")):
        return by
    return group_members(simulation).get(by, "")


def holders(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Those who hold somebody, in words: their group's name, the one who speaks for them, or just people."""
    from app.apps.rpg.rules.crime import law as L

    row = row_of(simulation, npc_id)
    world = _d(_sections.world_model_of(simulation))
    by = L.group_of(_s(row.get("by"))) if _s(row.get("why")) == "accomplice" else group_of(simulation, row)
    named = _s(_d(_d(world.get("groups")).get(by)).get("name")) if by else ""
    return named or _s(_d(_d(world.get("npcs")).get(speaker(simulation, npc_id))).get("name")) or "people you don't know"


def watching(simulation: Mapping[str, Any], npc_id: str) -> list[str]:
    """Those who hold somebody, awake where they are held now: nobody there means nobody on guard."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.consequences import group_members
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime.notice import asleep

    row = row_of(simulation, npc_id)
    by, place = _s(row.get("by")), _s(row.get("place_id"))
    if not row:
        return []
    if of_the_road(row):
        theirs = set(captors(simulation, row))
    elif _s(row.get("why")) == "accomplice":
        world = L.world_of(simulation)
        theirs = {_s(npc) for one in L.rows(world) if L.law_of_row(one) == by for npc in _l(one.get("npc_ids"))}
    else:
        members = group_members(simulation)
        theirs = {npc for npc, group in members.items() if group == by} or {by}
    minute = L.now(simulation)
    where = routines.whereabouts(simulation, minute)
    return sorted(npc for npc in theirs - {npc_id} if npc in where and where[npc].location_id == place
                  and _living(simulation, npc) and not asleep(L.world_of(simulation), npc, minute))


def places(simulation: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """Where those held are and what they do there, and the road's captors beside them: these stand there until they
    are gone."""
    found: dict[str, tuple[str, str]] = {}
    for npc_id, row in sorted(CB.rows(part(simulation)).items()):
        place = _s(row.get("place_id"))
        if not row.get("over") and _living(simulation, npc_id):
            found[npc_id] = (place, HELD)
        for npc in captors(simulation, row):
            found.setdefault(npc, (place, GUARD))
    return found


def keeping(simulation: Mapping[str, Any]) -> set[str]:
    """The road's captors of everybody they hold."""
    return {npc for row in CB.rows(part(simulation)).values() for npc in captors(simulation, row)}


def led(simulation: Mapping[str, Any]) -> str:
    """Whoever walks out with the hero, "" for nobody."""
    npc_id = _s(_d(part(simulation).get(CB.LED)).get("npc_id"))
    return npc_id if npc_id and _living(simulation, npc_id) else ""


def unknown_place(simulation: Mapping[str, Any]) -> frozenset[str]:
    """Those held, and the road's captors who hold them, whose place the hero doesn't know."""
    unknown: set[str] = set()
    for npc_id, row in CB.rows(part(simulation)).items():
        if row.get("known"):
            continue
        if not row.get("over"):
            unknown.add(npc_id)
        unknown.update(captors(simulation, row))
    if not unknown:
        return frozenset()
    from app.apps.rpg.rules.routines import hero_location

    here = hero_location(simulation)  # nobody the hero is looking at is anywhere unknown
    where = places(simulation)
    return frozenset(npc for npc in unknown if where.get(npc, ("", ""))[0] != here)


def sought_out(simulation: Mapping[str, Any], npc_id: str, named: str, *, known: bool) -> list[StateChange]:
    """What a power that seeks somebody tells of a captive: whoever it found is held there, or holds them there. The
    settlement, site or region it named, and the very place only where that is what it named."""
    unknown = unknown_place(simulation)
    if npc_id not in unknown or not named:
        return []
    return [CaptiveTold(npc_id=who, place_id=_s(row.get("place_id")) if known else "", told_as=named, known=known)
            for who, row in sorted(rows(simulation).items())
            if who in unknown and (who == npc_id or npc_id in captors(simulation, row))]


def held(simulation: Mapping[str, Any]) -> dict[str, Held]:
    """Everybody held now, by a law or by anybody else."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import others

    found: dict[str, Held] = {}
    cells = others.held_now(simulation, L.today(simulation))
    if cells:
        for act in others.acts(simulation).values():
            for npc_id in _d(act.get("doers")):
                if npc_id in cells and npc_id not in found:
                    found[npc_id] = Held(npc_id, cells[npc_id], _s(act.get("law_id")), True, "act", known=True)
    for npc_id, row in sorted(rows(simulation).items()):
        if npc_id in found or not _living(simulation, npc_id):
            continue
        found[npc_id] = Held(npc_id, _s(row.get("place_id")), _s(row.get("by")), _s(row.get("why")) == "accomplice",
                             _s(row.get("why")), _int(row.get("ransom")), row.get("known") is True, _s(row.get("told_as")))
    return found


def ransom_for(simulation: Mapping[str, Any], level: int) -> int:
    from app.apps.rpg.rules.crime import law as L

    return RANSOM_MEALS * L.meal(simulation) * (1 + max(0, level))


def ransom_of(simulation: Mapping[str, Any], npc_id: str) -> int:
    """What those who hold a captive take for them: the price they named, or the author wrote; else by their level."""
    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    return _int(row_of(simulation, npc_id).get("ransom")) or ransom_for(simulation, _int(person.get("level")))


__all__ = ["GUARD", "HELD", "Held", "captors", "group_of", "held", "holders", "is_held", "keeping", "led", "missed", "of_the_road", "part", "places",
           "ransom_for", "ransom_of", "row_of", "rows", "sought_out", "speaker", "unknown_place", "was_freed", "watching"]

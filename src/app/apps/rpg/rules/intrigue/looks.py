"""Looks (stealth-and-intrigue.md, section 5): when somebody who has a reason to tests a look or a false name, and what
they make of it. Once per person, look and day; hearing a name is a look of its own, once per person and name. The roll
is seeded by look, name, person and day, so asking twice gives the same answer. Pure."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.core.d20 import deterministic_roll
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.changes import GuiseLooked, StateChange, TakenFor
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.seen_as import Seen, coat_known, knows_whom, seen_as
from app.apps.rpg.foundation.state.bond import own_trust as trust_of
from app.apps.rpg.foundation.state.party_book import member, relation

CLOSELY, BY_NAME, BY_SIGHT, BY_DESCRIPTION, NOT_AT_ALL = "closely", "by_name", "by_sight", "by_description", "not_at_all"
RECOGNISE = frozenset({CLOSELY, BY_NAME, BY_SIGHT})  # what seeing through gives them: they know it is the hero
CLOSE_TRUST = 50
QUIET_TRUST = 25  # from here they keep it to themself
NAME = "name"  # the last column: a bare face under a false name
CHANCES: dict[str, dict[str, int]] = {
    CLOSELY: {B.STRONG: 60, B.SUCCESS: 80, B.COST: 95, B.COVERED: 80, NAME: 100},
    BY_NAME: {B.STRONG: 25, B.SUCCESS: 45, B.COST: 65, B.COVERED: 25, NAME: 100},
    BY_SIGHT: {B.STRONG: 10, B.SUCCESS: 25, B.COST: 45, B.COVERED: 10, NAME: 100},
    BY_DESCRIPTION: {B.STRONG: 5, B.SUCCESS: 15, B.COST: 30, B.COVERED: 0, NAME: 25},
    NOT_AT_ALL: {B.STRONG: 0, B.SUCCESS: 5, B.COST: 15, B.COVERED: 0, NAME: 0},
}
SHIFT = 10
NEW_ROWS_MOST = 20  # people made to take the hero for somebody in one turn


@dataclass(frozen=True)
class Looked:
    """What one person makes of it: ``fooled``, ``knows`` or ``wary``. ``new``: looked now; a stored one is read."""

    npc_id: str
    seen: str
    new: bool = False
    quiet: bool = False  # they know, and keep it to themself

    @property
    def fooled(self) -> bool:
        return self.seen == B.FOOLED


def acquaintance(simulation: Mapping[str, Any], npc_id: str) -> str:
    """How well ``npc_id`` knows the hero: the table's row."""
    from app.apps.rpg.foundation.state.kinship import HERO
    from app.apps.rpg.foundation.state.kin import kin_of
    from app.apps.rpg.rules.party.members import bond
    from app.apps.rpg.rules.party.romance import stage_of
    from app.apps.rpg.rules.people_memory import memories_of
    from app.apps.rpg.rules.word.reputation import recognizes

    row = relation(simulation, npc_id)
    companion = bool(member(simulation, npc_id)) or any(_d(one).get("leaning") for one in _l(row.get("history")))
    if companion or stage_of(simulation, npc_id) != "none" or bond(simulation, npc_id) >= CLOSE_TRUST \
            or npc_id in kin_of(simulation, HERO):
        return CLOSELY
    if recognizes(simulation, npc_id):
        return BY_NAME
    if row or any(not _s(one.get("guise")) for one in memories_of(simulation, npc_id)):
        return BY_SIGHT
    return BY_DESCRIPTION if described(simulation, npc_id) else NOT_AT_ALL


def described(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a wanted notice, or word of the hero, has come to where ``npc_id`` is."""
    from app.apps.rpg.rules.crime.law import law_at, legal_status, world_of
    from app.apps.rpg.rules.routines import hero_location
    from app.apps.rpg.foundation.state import word_book as word_state
    from app.apps.rpg.rules.word.records import day_of
    from app.apps.rpg.rules.word.reputation import level, person_settlement

    place = _s(_d(_d(world_of(simulation).get("npcs")).get(npc_id)).get("location_id")) or hero_location(simulation)
    if legal_status(simulation, law_at(simulation, place), known_at=place).warrant == "wanted":
        return True
    return bool(word_state.words(simulation)) and level(
        simulation, person_settlement(simulation, npc_id), day_of(simulation)) != "unknown"


def _column(simulation: Mapping[str, Any], look: str, npc_id: str) -> str:
    """The table's column: how well the look holds, one worse beside a companion whom the looker knows closely."""
    from app.apps.rpg.foundation.state.kin import kin_of
    from app.apps.rpg.rules.routines import with_hero

    if look == B.FACE:
        return NAME
    row = S.guise(simulation, look)
    if row.get("kind") == B.COVERED:
        return B.COVERED
    hold = _s(row.get("hold")) or B.COST
    beside = with_hero(simulation)
    if hold != B.COST and beside:
        kin = kin_of(simulation, npc_id)
        if any(one in kin for one in beside):
            hold = B.HOLDS[B.HOLDS.index(hold) + 1]
    return hold


def chance(simulation: Mapping[str, Any], npc_id: str, look: str) -> int:
    """The chance in hundred that ``npc_id`` sees through ``look`` (section 5's table and its two shifts)."""
    from app.apps.rpg.rules.crime.notice import cover
    from app.apps.rpg.rules.dialogue.profiles import profile_of

    value = CHANCES[acquaintance(simulation, npc_id)][_column(simulation, look, npc_id)]
    if value in (0, 100):
        return value
    caution = profile_of(simulation, npc_id).trait("caution")
    value += SHIFT if caution >= 4 else -SHIFT if caution <= 2 else 0
    if cover(simulation) >= 2:
        value -= SHIFT
    return max(1, min(99, value))


def quiet(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether somebody who knows keeps it to themself: trust of 25 or more, and not one of the two things nobody does
    (the hero killed kin of theirs; ``courting`` is asked where a partner sees it)."""
    from app.apps.rpg.foundation.state.kinship import grief_of

    return trust_of(simulation, npc_id) >= QUIET_TRUST and not grief_of(simulation, npc_id).get("angry")


def look(simulation: Mapping[str, Any], npc_id: str, *, name: str = "", at: str = "") -> Looked:
    """What ``npc_id`` makes of the hero as they go now; with ``name``, of that name given as the hero's own. A look
    already taken today, or one that lasts, is read. ``at`` is a look other than the one worn (one being put on)."""
    from app.apps.rpg.rules.people_memory import today

    shown = at or S.look_now(simulation)
    if knows_whom(simulation, npc_id):
        return Looked(npc_id, B.KNOWS, quiet=True)
    if shown == B.FACE and not name:
        return Looked(npc_id, B.KNOWS)
    row, day = S.looked(simulation, npc_id, shown), today(simulation)
    if row.get("seen") == B.KNOWS or coat_known(simulation, npc_id, shown):
        return Looked(npc_id, B.KNOWS, quiet=quiet(simulation, npc_id))
    kept = _s(_d(row.get("names")).get(name)) if name else _s(row.get("seen"))
    # a stored ``fooled`` is for its day alone; and a coat they are wary of vouches for no name
    if not name and kept == B.FOOLED and int(row.get("day") or 0) != day:
        kept = ""
    if name and row.get("seen") == B.WARY:
        kept = B.WARY
    if kept:
        return Looked(npc_id, kept, quiet=kept == B.KNOWS and quiet(simulation, npc_id))
    before = S.taken(simulation, npc_id)
    if name and _s(before.get("look")) == shown and _s(before.get("name")) not in ("", name):
        return Looked(npc_id, B.WARY, new=True)  # two names for one face: one of them is false
    if deterministic_roll(f"intrigue:look:{shown}:{name}:{npc_id}:{day}", 1, 100) > chance(simulation, npc_id, shown):
        return Looked(npc_id, B.FOOLED, new=True)
    if acquaintance(simulation, npc_id) in RECOGNISE or _looks_at_the_face(simulation, npc_id):
        return Looked(npc_id, B.KNOWS, new=True, quiet=quiet(simulation, npc_id))
    return Looked(npc_id, B.WARY, new=True)


def _looks_at_the_face(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """A guard who is wary, and whose law looks for the hero where they are: they stop them, and see who it is."""
    from app.apps.rpg.rules.crime.law import law_of_guard, legal_status, world_of
    from app.apps.rpg.rules.routines import hero_location

    law_id = law_of_guard(world_of(simulation), npc_id)
    return bool(law_id) and legal_status(simulation, law_id, known_at=hero_location(simulation)).warrant == "wanted"


def written(simulation: Mapping[str, Any], found: Looked, *, name: str = "", at: str = "", told: bool = False
            ) -> list[StateChange]:
    """The changes of a look taken now: what they made of it, and an older false belief gone with it."""
    from app.apps.rpg.rules.people_memory import today

    shown = at or S.look_now(simulation)
    if shown == B.FACE and not name:
        return []
    out: list[StateChange] = []
    if found.new or (told and not S.looked(simulation, found.npc_id, shown).get("told") and found.seen != B.FOOLED):
        out.append(GuiseLooked(npc_id=found.npc_id, look=shown, seen=found.seen, name=name, day=today(simulation),
                               told=told and not found.fooled))
    if not found.fooled and _s(S.taken(simulation, found.npc_id).get("look")) == shown:
        out.append(TakenFor(npc_id=found.npc_id, gone=True))
    return out


def meet(simulation: Mapping[str, Any], npc_id: str, *, told: bool = False) -> tuple[Seen, Looked | None, list[StateChange]]:
    """The look somebody takes when the hero deals with them (talk, trade, a door): whom they take the hero for after
    it, what they made of it (``None`` where there was nothing to test) and its changes."""
    if not S.worn(simulation):
        return seen_as(simulation, npc_id), None, []
    found = look(simulation, npc_id)
    changes = written(simulation, found, told=told)
    if found.seen == B.KNOWS:
        return Seen(), found, changes
    return seen_as(simulation, npc_id), found, changes


def _put_out(simulation: Mapping[str, Any], new: int, keep: Iterable[str]) -> list[StateChange]:
    """The rows that make room for ``new`` more (section 16, "A full ``taken``")."""
    from app.apps.rpg.foundation.state.kinship import alive
    from app.apps.rpg.rules.crime.notice import present

    rows = {npc: _d(row) for npc, row in _d(S.part_of(simulation).get("taken")).items()}
    over = len(rows) + new - B.TAKEN_MOST
    if over <= 0:
        return []
    kept, about = set(keep), set(present(simulation).awake)

    def rank(npc: str) -> tuple[int, int, str]:
        row = rows[npc]
        group = 0 if not alive(simulation, npc) else 1 if not int(row.get("trust") or 0) else 3 if npc in about else 2
        return (group, int(row.get("day") or 0), npc)

    return [TakenFor(npc_id=npc, gone=True) for npc in sorted((one for one in rows if one not in kept), key=rank)[:over]]


def believers(simulation: Mapping[str, Any], fooled: Iterable[str], *, name: str, first: Iterable[str] = ()
              ) -> list[StateChange]:
    """``taken`` rows for the people who believe ``name`` now: at most twenty, those spoken to first, then by id."""
    from app.apps.rpg.rules.people_memory import today

    spoken = list(first)
    order = sorted(set(fooled), key=lambda npc: (npc not in spoken, npc))[:NEW_ROWS_MOST]
    if not order:
        return []
    shown = S.look_now(simulation)
    old = _d(S.part_of(simulation).get("taken"))
    out = _put_out(simulation, sum(1 for npc in order if npc not in old), order)
    return [*out, *(TakenFor(npc_id=npc, look=shown, name=name, day=today(simulation), settlement=S.here(simulation))
                    for npc in order)]

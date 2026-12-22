"""Who someone is by now (docs/rpg/design/conduct-and-character.md, section 6). Pure.

An author's profile, a written one or a bent say who they were at first; ``characters.changed`` what became of them,
laid over it by ``profiles.profile_of`` last of all (``over``). The stored profile is never touched. ``Move`` is one
step of one trait or leaning, and ``made`` the change that takes it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures, day_of_year_for
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import CharacterChanged
from app.apps.rpg.rules.dialogue import profiles as P


@dataclass(frozen=True)
class Move:
    """``step`` of a trait (``1`` or ``-1``), or the stance a leaning goes towards."""

    what: str
    step: int = 0
    stance: str = ""


def part(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.characters_of(simulation))


def row_of(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    return _d(_d(part(simulation).get(B.CHANGED)).get(npc_id))


def on_a_bent(simulation: Mapping[str, Any]) -> set[str]:
    """Whose change was laid over their bent: they are read through it as someone whose bent is kept is, however many
    are kept (Q-850)."""
    return {npc for npc, row in _d(part(simulation).get(B.CHANGED)).items() if _d(row).get("bent") is True}


def over(simulation: Mapping[str, Any], npc_id: str, profile: P.Profile) -> P.Profile:
    """``profile`` with what has become of them laid over it: each trait's steps within 1 to 5, a changed leaning
    first and at most three. Whether their leanings were ever written stays as it is."""
    row = row_of(simulation, npc_id)
    if not row:
        return profile
    steps = _d(row.get("temperament"))
    temperament = {trait: max(1, min(5, value + int(steps.get(trait) or 0)))
                   for trait, value in profile.temperament.items()}
    changed = [(_s(one[0]), _s(one[1])) for one in _l(row.get("leanings")) if isinstance(one, (list, tuple)) and len(one) == 2]
    names = {name for name, _ in changed}
    leanings = [*(one for one in changed if one[1]), *(one for one in profile.leanings if one[0] not in names)]
    return P.Profile(**{**profile.__dict__, "temperament": temperament, "leanings": tuple(leanings[:P.LISTED_MOST])})


def has_no_profile(simulation: Mapping[str, Any], npc_id: str) -> bool:
    return not P.has_profile(simulation, npc_id)


def person(simulation: Mapping[str, Any], npc_id: str) -> P.Profile:
    """Them as they are now, whether by a profile or by their bent alone."""
    from app.apps.rpg.rules.undertakings.bent import bent_of, on_bent

    if P.has_profile(simulation, npc_id) or npc_id in on_bent(simulation):
        return P.profile_of(simulation, npc_id)
    bent = bent_of(simulation, npc_id)
    return P.Profile(temperament=dict(bent.temperament), leanings=(bent.leaning,) if bent.leaning else ())


def result(profile: P.Profile, move: Move) -> tuple[int | str, int | str] | None:
    """What ``move`` makes of ``profile``: (was, now), or None when it would change nothing. A leaning goes from none
    to for or against, or from either back to none; never from one to the other at once."""
    if move.step:
        was = profile.trait(move.what)
        now = max(1, min(5, was + move.step))
        return None if now == was else (was, now)
    held = dict(profile.leanings).get(move.what, "")
    return None if held == move.stance else (held, "" if held else move.stance)


def offered(profile: P.Profile, moves: Sequence[Move]) -> list[Move]:
    return [move for move in moves if result(profile, move) is not None]


def settlement_of(simulation: Mapping[str, Any], npc_id: str) -> str:
    """Where they live: the settlement they moved to, else their home's; '' for someone with none."""
    from app.apps.rpg.rules.homes import moved_to
    from app.apps.rpg.rules.word import travel as T

    world = T.world_of(simulation)
    row = _d(_d(world.get("npcs")).get(npc_id))
    home = _s(row.get("home_id") or row.get("home") or row.get("location_id"))
    return moved_to(simulation, npc_id) or T.settlement_of(world, home)


def quarter_of(simulation: Mapping[str, Any], day: int) -> tuple[int, int]:
    """(year, quarter 0 to 3) of campaign day ``day`` by the world's own calendar, whatever its length."""
    figures = calendar_figures(_d(_d(_sections.environment_of(simulation)).get("calendar")))
    days = figures["days_per_year"]
    year, of_year = day_of_year_for(day, days_per_year=days, opening_day=figures["opening_day"])
    return year, min(3, (of_year - 1) * 4 // days)


def year_free(simulation: Mapping[str, Any], npc_id: str, day: int) -> bool:
    """Whether a whole year of the world has passed since their last change that used the limits."""
    last = row_of(simulation, npc_id).get("day")
    return not isinstance(last, int) or day - last >= K.year_days(simulation)


def quarter_free(simulation: Mapping[str, Any], settlement: str, day: int) -> bool:
    used = _d(_d(part(simulation).get(B.QUARTERS)).get(settlement))
    return not used or (used.get("year"), used.get("quarter")) != quarter_of(simulation, day)


def may_change(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Never a child, the dead, a passing stranger, or whom their author marked ``settled`` (section 6)."""
    row = K.people(simulation).get(npc_id)
    if not isinstance(row, Mapping) or npc_id == K.HERO:
        return False
    return not (row.get("dead") is True or row.get("settled") is True or row.get("stranger") or row.get("roams")
                or K.is_minor(simulation, npc_id))


def has_spoken(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether the hero has spoken with them (their kept exchanges)."""
    return bool(_l(_d(_d(_sections.dialogue_of(simulation)).get("exchanges")).get(npc_id)))


def made(simulation: Mapping[str, Any], npc_id: str, move: Move, because: Mapping[str, str], day: int, *,
         uses: bool = True, swayed: bool = False) -> CharacterChanged | None:
    """The change ``move`` is for them today, or None when it would change nothing."""
    found = result(person(simulation, npc_id), move)
    if found is None:
        return None
    settlement = settlement_of(simulation, npc_id) if uses else ""
    year, quarter = quarter_of(simulation, day) if uses else (0, 0)
    return CharacterChanged(
        npc_id=npc_id, trait=move.what if move.step else "", leaning="" if move.step else move.what,
        was=found[0], now=found[1], because={key: value for key, value in because.items() if value}, day=day,
        settlement=settlement, year=year, quarter=quarter, uses=uses, spoken=has_spoken(simulation, npc_id),
        bent=has_no_profile(simulation, npc_id), swayed=swayed)


__all__ = ["Move", "has_spoken", "made", "may_change", "offered", "on_a_bent", "over", "part", "person",
           "quarter_free", "quarter_of", "result", "row_of", "settlement_of", "year_free"]

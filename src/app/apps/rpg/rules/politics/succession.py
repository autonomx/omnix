"""Offices and succession (politics.md, sections 6 and 12). Pure.

**An office falls vacant** when its holder dies (``dead`` on their row) or is removed by a challenge. On the next
political day succession fills it:

- **Candidates** are the people eligible for it (``eligibility``): ``member``, anyone tied to the polity (its office
  holders, its watch, its blocs' named members, the world's members of its group); ``seat_holder``, its seats'
  holders; ``bloc_backed``, its blocs' named members; ``contender``, any member; ``kin``, the last holder's line
  (family's ``lineage_of`` under the lineage rule in force, family.md section 10). The hero's backed candidate
  counts among them where eligible; the hero counts for a ``chosen`` or ``elected`` office they stand for
  (``government``), their support the backing blocs' (each its influence × 5).
- **``chosen`` and ``elected``:** support is each candidate's closeness to the blocs' private stances, weighed by
  their influence, plus the hero's backing. The highest wins, ties by id.
- **``contest``** and **``seized``:** candidates fight, by level and a seeded roll (``politics:succession``, keyed by
  the day and the office).
- **``heir``** and **``appointed``:** the first eligible by id, else as ``chosen``; an ``heir`` to a ``kin`` office is
  the first of the line in ``lineage_of``'s order (children by birth, depth first, then siblings; family.md, 10).
- **No one eligible:** the liege's ruler names one of the liege's members; else the strongest bloc names one of its
  members; else a **regency**: the seats govern without the office.
- **A child or youth** holds no office, except as the ``heir`` of a ``kin`` office (family.md, sections 4 and 10). A
  minor heir holds it under a **regent**, who acts for them (``state.acting``): the other parent if living, grown and
  of the polity, else the strongest bloc's first living grown member. The regency ends when the heir comes of age
  (``came_of_age``); a regent who dies or is taken is replaced (``regent``). A child born in play never comes of age
  in this version (Q-386, Q-402), so their regency lasts the campaign.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, kinship as K
from app.apps.rpg.foundation.state.changes import OfficeFilled, StateChange
from app.apps.rpg.foundation.state import politics_book as S
from app.apps.rpg.foundation.safe_values import whole as _int
from app.apps.rpg.foundation.state.kin import lineage_of, lineage_rule
from app.apps.rpg.foundation.state.reads import people_of as _people
from app.apps.rpg.foundation.state.politics_book import watch_rows
from app.apps.rpg.rules.politics.war import captive_vacant

BACKING = 8  # support a point of the hero's standing with the polity adds to whom they back (section 18; owner 2026-12-12)
HERO = "hero"
TITLED = "titled"  # an office never held, its holder's by what the world calls them (``titled``)
HEIR_WAITS = "heir_waits"  # a regency over a living child with no regent (the reducer keeps its line)


def alive(simulation: Mapping[str, Any], person: str) -> bool:
    return bool(person) and (person == "hero" or (person in _people(simulation)
                                                  and _d(_people(simulation)[person]).get("dead") is not True))


def members(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """Everyone tied to the polity, by id: its holders, its watch, its blocs' named members, its group's members,
    and those whose own lore names it as theirs (a world World Forge wrote says it of the person alone)."""
    from app.apps.rpg.rules.consequences import group_members

    row = S.polity(simulation, polity_id)
    found = {_s(_d(office).get("holder")) for office in _d(row.get("offices")).values()}
    for watch in watch_rows(simulation):
        if _s(_d(watch).get("group_id")) == polity_id:
            found |= {_s(npc) for npc in _l(_d(watch).get("npc_ids"))}
    for bloc in _d(row.get("blocs")).values():
        found |= {_s(npc) for npc in _l(_d(bloc).get("members"))}
    for group in _l(_d(_sections.world_model_of(simulation)).get("group_members")):
        if _s(_d(group).get("group_id")) == polity_id:
            found |= {_s(npc) for npc in (*_l(_d(group).get("npc_ids")), *_l(_d(group).get("members")))}
    found |= {person for person, group in group_members(simulation).items() if group == polity_id}
    return sorted(person for person in found - {"", "hero"} if alive(simulation, person))


def _title_words(title: str) -> set[str]:
    """The words of an office's title that say what it is: "Warden-Captain of the Rest" is a warden captain."""
    return set(re.findall(r"\w+", re.split(r"\s(?:of|for)\s", title.casefold())[0])) - {"the", "a", "an"}


def titled(simulation: Mapping[str, Any], polity_id: str) -> dict[str, str]:
    """Who holds each office nobody has held yet, by what the world calls them: the one grown member whose name or
    calling has the title's own words. World Forge writes a world's groups before its people, so an office there names no
    holder, while "Warden-Captain Brannoch Dall, captain of the Heartbeat Wardens" stands at the gate (the Hollowmere
    playthrough: no petition, favour or sitting's vote could be had anywhere in the world). Two who could be meant seat
    nobody; the ruler's office first, one office each."""
    offices = _d(S.polity(simulation, polity_id).get("offices"))
    taken = {_s(_d(office).get("holder")) for office in offices.values()} - {""}
    people = _people(simulation)
    named = {person: set(re.findall(r"\w+", f"{_s(_d(people[person]).get('name'))} {_s(_d(people[person]).get('role'))}".casefold()))
             for person in members(simulation, polity_id) if person in people and not K.is_minor(simulation, person)}
    seated: dict[str, str] = {}
    for office_id in sorted(offices, key=lambda oid: (_s(_d(offices[oid]).get("kind")) != "ruler", oid)):
        office, words = _d(offices[office_id]), _title_words(_s(_d(offices[office_id]).get("title")))
        if not words or _s(office.get("holder")) or _s(office.get("last_holder")) or office.get("regency") is True:
            continue
        meant = [person for person, own in named.items() if words <= own and person not in taken]
        if len(meant) == 1:
            seated[office_id] = meant[0]
            taken.add(meant[0])
    return seated


def predecessor(simulation: Mapping[str, Any], office: Mapping[str, Any]) -> str:
    """Whose line a ``kin`` office passes down: a holder who died in it (the office keeps them until it is filled),
    else the last holder."""
    holder = _s(office.get("holder"))
    return holder if holder and not alive(simulation, holder) else _s(office.get("last_holder"))


def _line_first(simulation: Mapping[str, Any], office: Mapping[str, Any], candidates: list[str]) -> str:
    """The heir of a ``kin`` office: the first candidate in ``lineage_of``'s order (family.md, section 10)."""
    if _s(office.get("eligibility")) != "kin" or not predecessor(simulation, office):
        return candidates[0]

    order = lineage_of(simulation, predecessor(simulation, office), lineage_rule(simulation, office))
    return min(candidates, key=lambda person: (order.index(person) if person in order else len(order), person))


def eligible(simulation: Mapping[str, Any], polity_id: str, office: Mapping[str, Any]) -> list[str]:
    """Who may hold the office, by id (the hero where they stand for it is added by the caller)."""
    row = S.polity(simulation, polity_id)
    rule = _s(office.get("eligibility"))
    if rule == "seat_holder":
        found = {_s(_d(item).get("holder")) for item in _d(row.get("offices")).values()
                 if _s(_d(item).get("kind")) in ("seat", "chair")}
    elif rule == "bloc_backed":
        found = {_s(npc) for bloc in _d(row.get("blocs")).values() for npc in _l(_d(bloc).get("members"))}
    elif rule == "kin":
        last = predecessor(simulation, office)
        found = set(lineage_of(simulation, last, lineage_rule(simulation, office))) if last else set()
    else:
        found = set(members(simulation, polity_id))
    if rule != "seat_holder":  # one office each, but a ruler may come from the seats
        found -= {_s(_d(item).get("holder")) for item in _d(row.get("offices")).values()}
    if not (rule == "kin" and _s(office.get("succession")) == "heir"):  # only an heir may be a minor (family.md, 10)
        from app.apps.rpg.foundation.state.kinship import is_minor

        found = {person for person in found if not is_minor(simulation, person)}
    return sorted(person for person in found - {"", "hero"} if alive(simulation, person))


def regent_for(simulation: Mapping[str, Any], polity_id: str, office: Mapping[str, Any], heir: str) -> str:
    """Who acts for a minor heir (family.md, section 10): the other parent if living, grown and of the polity, else
    the strongest bloc's first living grown member; "" when no one may."""
    def grown(person: str) -> bool:
        return bool(person) and person not in ("hero", heir) and alive(simulation, person) and not K.is_minor(
            simulation, person)

    last = predecessor(simulation, office)
    parents = sorted(K.other_end(tie, heir) for tie in K.ties_of(simulation, heir)
                     if tie.get("kind") == "parent" and tie.get("b") == heir)
    of_polity = members(simulation, polity_id)
    other = next((parent for parent in parents if parent != last and grown(parent) and parent in of_polity), "")
    if other:
        return other
    blocs = _d(S.polity(simulation, polity_id).get("blocs"))
    for bid in sorted(blocs, key=lambda key: (-_int(_d(blocs[key]).get("influence")), key)):
        named = [person for person in sorted(_s(npc) for npc in _l(_d(blocs[bid]).get("members"))) if grown(person)]
        if named:
            return named[0]
    # the polity's own people otherwise (a bloc's row keeps no members in most worlds): an office holder first
    held = {_s(_d(item).get("holder")) for item in _d(S.polity(simulation, polity_id).get("offices")).values()}
    return next((person for person in sorted(of_polity, key=lambda person: (person not in held, person))
                 if grown(person)), "")


def regencies(simulation: Mapping[str, Any], polity_id: str, day: int, skip: frozenset[str] = frozenset()
              ) -> list[StateChange]:
    """A regency's turns (family.md, section 10): the heir come of age takes the office's power, and a regent who
    died is replaced."""
    from app.apps.rpg.foundation.state.kinship import is_minor

    out: list[StateChange] = []
    for office_id, office in sorted(_d(S.polity(simulation, polity_id).get("offices")).items()):
        office, holder, regent = _d(office), _s(_d(office).get("holder")), _s(_d(office).get("regent"))
        if office_id in skip or not holder or not alive(simulation, holder):
            continue
        if regent and not is_minor(simulation, holder):
            out.append(OfficeFilled(polity_id=polity_id, office_id=office_id, holder=holder, how="came_of_age",
                                    day=day))
        elif is_minor(simulation, holder) and not (regent and alive(simulation, regent)):
            found = regent_for(simulation, polity_id, office, holder)
            # no one to act for the child: the seats govern without the office until someone may (a regency); the
            # line's predecessor is kept, so the child is the line's first heir again once a regent may be found
            out.append(OfficeFilled(polity_id=polity_id, office_id=office_id, holder=holder, how="regent", day=day,
                                    regent=found) if found else
                       OfficeFilled(polity_id=polity_id, office_id=office_id, holder="", how=HEIR_WAITS, day=day))
    return out


def backing(simulation: Mapping[str, Any], polity_id: str) -> int:
    """What the hero's backing is worth (section 18): their standing with the polity × ``BACKING``, nothing at 0 or
    below. Weighed against the blocs' support, never above it by rule: a strong rival still wins (owner, 2026-12-12)."""
    return BACKING * max(0, _int(_d(_sections.group_standing_of(simulation)).get(polity_id)))


def support(simulation: Mapping[str, Any], polity_id: str, candidate: str, backed: str = "") -> int:
    """A candidate's support: closeness to each bloc's private stances (2 a point of agreement on each issue both
    hold), weighed by the bloc's influence, plus the hero's backing."""
    row = S.polity(simulation, polity_id)
    if candidate == HERO:
        from app.apps.rpg.rules.politics.government import backing_blocs

        blocs = _d(row.get("blocs"))
        total = sum(5 * _int(_d(blocs.get(bid)).get("influence")) for bid in backing_blocs(simulation, polity_id))
        return total + (backing(simulation, polity_id) if backed == HERO else 0)
    stances = _d(_d(_d(_sections.npc_profiles_of(simulation)).get(candidate)).get("stances"))
    total = 0
    for bloc in _d(row.get("blocs")).values():
        theirs = _d(_d(bloc).get("stances"))
        agree = sum(2 - abs(_int(stances.get(issue)) - _int(value)) // 2 for issue, value in theirs.items()
                    if issue in stances)
        total += agree * _int(_d(bloc).get("influence"))
        if candidate in {_s(npc) for npc in _l(_d(bloc).get("members"))}:
            total += _int(_d(bloc).get("influence"))  # its own bloc behind it
    return total + (backing(simulation, polity_id) if backed and candidate == backed else 0)


def _level(simulation: Mapping[str, Any], person: str) -> int:
    return _int(_d(_people(simulation).get(person)).get("level"), 1)


def choose(simulation: Mapping[str, Any], polity_id: str, office_id: str, day: int,
           taken: frozenset[str] = frozenset()) -> tuple[str, str]:
    """Who fills the vacant office and how: (holder, how); ("", "regency") when no one may. ``taken`` are those given
    another office the same day: one office each."""
    from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index

    from app.apps.rpg.rules.politics import corporate

    row = S.polity(simulation, polity_id)
    office = _d(_d(row.get("offices")).get(office_id))
    if corporate.is_corporate(row) and _s(office.get("kind")) == "ruler":  # the controller names the chief (17)
        named = corporate.named_chief(simulation, row, polity_id)
        if named:
            return named, "appointed"
    backed = _s(_d(_d(row.get("backed")).get(office_id)).get("candidate"))
    candidates = [person for person in eligible(simulation, polity_id, office) if person not in taken]
    how = _s(office.get("succession"))
    if backed == HERO and how in ("chosen", "elected") and HERO not in candidates:
        from app.apps.rpg.rules.politics.government import backing_blocs

        if backing_blocs(simulation, polity_id):  # the hero stands (section 19)
            candidates = [*candidates, HERO]
    if candidates:
        if how in ("contest", "seized"):
            seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
            rng = rng_for(seed, day, "politics:succession", stable_sub_index(f"{polity_id}:{office_id}"))
            scored = sorted(((-(_level(simulation, person) * 10 + rng.randrange(20)), person) for person in candidates))
            return scored[0][1], how
        if how in ("heir", "appointed") and not backed:
            return _line_first(simulation, office, candidates) if how == "heir" else candidates[0], how
        best = max(candidates, key=lambda person: (support(simulation, polity_id, person, backed), [-ord(char) for char in person]))
        return best, how or "chosen"
    liege = next((_s(_d(item).get("liege")) for item in S.part(simulation, S.VASSALAGES).values()
                  if _s(_d(item).get("vassal")) == polity_id and _s(_d(item).get("state")) == "active"), "")
    if liege and members(simulation, liege):
        return members(simulation, liege)[0], "appointed"
    blocs = _d(row.get("blocs"))
    for bid in sorted(blocs, key=lambda key: (-_int(_d(blocs[key]).get("influence")), key)):
        living = [person for person in sorted(_s(npc) for npc in _l(_d(blocs[bid]).get("members")))
                  if alive(simulation, person)]
        if living:
            return living[0], "named"
    return "", "regency"


def vacancies(simulation: Mapping[str, Any], polity_id: str, day: int | None = None) -> list[str]:
    """The offices fallen vacant: a holder dead, an office a challenge emptied, or a regency (which stays so until
    someone may hold it). An office the world authored without a holder is left as authored: its seat votes with its
    bloc (section 11), until someone is put forward for it. With ``day``, a holder held captive more than 14 days
    leaves it vacant too (section 16)."""
    row = S.polity(simulation, polity_id)
    out = []
    for oid, office in sorted(_d(row.get("offices")).items()):
        office, holder = _d(office), _s(_d(office).get("holder"))

        if (holder and not alive(simulation, holder)) or office.get("vacant") is True or office.get("regency") is True \
                or (holder and day is not None and captive_vacant(simulation, holder, day)) \
                or (not holder and _d(row.get("backed")).get(oid)):
            out.append(oid)
    return out


def open_offices(simulation: Mapping[str, Any], polity_id: str) -> list[str]:
    """The offices someone may be put forward for: those fallen vacant, and those the world left with no one in them
    (nobody could ever be given or stand for a seat a World Forge world was written without a holder for)."""
    offices = _d(S.polity(simulation, polity_id).get("offices"))
    return sorted({*vacancies(simulation, polity_id), *(oid for oid, row in offices.items() if not _s(_d(row).get("holder")))})


def fill(simulation: Mapping[str, Any], polity_id: str, day: int) -> list[StateChange]:
    """Succession for every vacant office of the polity: ``OfficeFilled`` for each that changes."""
    out: list[StateChange] = []
    seated = titled(simulation, polity_id)  # theirs all along: nobody takes office, and no word of it goes about
    taken: set[str] = set(seated.values())
    out += [OfficeFilled(polity_id=polity_id, office_id=office_id, holder=holder, how=TITLED, day=day)
            for office_id, holder in sorted(seated.items())]
    for office_id in vacancies(simulation, polity_id, day):
        if office_id in seated:
            continue
        holder, how = choose(simulation, polity_id, office_id, day, frozenset(taken))
        office = _d(_d(S.polity(simulation, polity_id).get("offices")).get(office_id))
        if holder == _s(office.get("holder")) and (holder or office.get("regency") is True):
            continue
        if not holder and not _s(office.get("holder")) and office.get("vacant") is not True:
            continue  # left empty by its world, and nobody was found for it after all: it stays as it was
        taken.add(holder)
        from app.apps.rpg.foundation.state.kinship import is_minor

        regent = regent_for(simulation, polity_id, office, holder) if holder and is_minor(simulation, holder) else ""
        if holder and is_minor(simulation, holder) and not regent:  # a child never acts alone: a regency
            if office.get("regency") is True and not _s(office.get("holder")):
                continue
            holder, how = "", "regency"
        out.append(OfficeFilled(polity_id=polity_id, office_id=office_id, holder=holder, how=how, day=day,
                                regent=regent))
    filled = frozenset(change.office_id for change in out if isinstance(change, OfficeFilled))
    return [*out, *regencies(simulation, polity_id, day, filled)]


__all__ = ["BACKING", "TITLED", "alive", "backing", "choose", "eligible", "fill", "members", "open_offices", "predecessor", "regencies",
           "regent_for",
           "support", "titled", "vacancies"]

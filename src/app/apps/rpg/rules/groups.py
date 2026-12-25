"""Groups: a pack, not one wolf (enemies.md, section 12). Pure: it reads the campaign and returns the members met.

A creature comes in its habit's numbers: alone, a pair, a pack of two to four, a swarm of three to six, or a band of
people by the band rules. Its members are of its own family (or its author's ``companions``) that live here. The
budget lowers their ranks first, highest first, then the count, never below one, and never adds beyond the habit. A
group of two or more that isn't a swarm has a leader (``leads``): its alpha, raised from the first creature when the
budget allows one, else an elder, else the highest level (ties by id). One member at most keeps its powers
(``one_with_powers``; powers.md, 7).

Groups are met whole only with combat depth step D, when morale and the loss of a leader work (Q-190). Until then
``GROUPS_MET`` is off: every encounter is met as its first creature alone, and no leader is marked.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

GROUPS_MET = False  # combat depth step D (Q-190)
GROUP_SIZES: dict[str, tuple[int, int]] = {"solitary": (1, 1), "pair": (2, 2), "pack": (2, 4), "swarm": (3, 6)}
LED = frozenset({"pair", "pack", "band"})  # a swarm has no leader
ALPHA_LED = frozenset({"pack", "band"})  # a solitary creature has no alpha, nor a swarm (section 8); a pair is two


def group_size(simulation: Mapping[str, Any], definition: Mapping[str, Any], rng: Any) -> int:
    """How many come (section 12): seeded within the habit's usual numbers; a band by the band rules."""
    from app.apps.rpg.rules.ecology import group_of, hero_level
    from app.apps.rpg.rules.wayside import band_size

    group = group_of(definition)
    if group == "band":
        return band_size(hero_level(simulation))
    low, high = GROUP_SIZES.get(group, (1, 1))
    return rng.randint(low, high)


def kin_here(simulation: Mapping[str, Any], first_id: str, definition: Mapping[str, Any], place: str) -> list[str]:
    """Who may come with a creature here: its own kind, then those of its family and its author's companions that
    live here (none unique), by id."""
    from app.apps.rpg.rules.ecology import definitions, is_unique, lives_at

    family = _s(definition.get("family"))
    companions = {_s(ref) for ref in _l(definition.get("companions"))}
    others = sorted(key for key, row in definitions(simulation).items()
                    if key != first_id and not is_unique(row) and lives_at(simulation, row, place)
                    and ((family and _s(row.get("family")) == family) or key in companions))
    return [first_id, *others]


def composed_group(simulation: Mapping[str, Any], first: Mapping[str, Any], definition: Mapping[str, Any], place: str,
                   rng: Any) -> list[dict[str, Any]]:
    """The members met with ``first`` (section 12): it comes first, then members of its kin to its habit's number,
    each at a seeded rank (an authored family member at its written one). A pack's or band's first is raised to its
    alpha when the budget allows. The extra a power costs is counted once, on the dearest member who has any. Then, while over the budget, the highest lowerable rank is lowered, else the last
    member goes, never below one. A champion leads members that fit the normal budget beside it. A unique creature
    and a boss come alone."""
    from app.apps.rpg.rules import ranks
    from app.apps.rpg.rules.ecology import (danger_high, definitions, encounter_cost, group_of, hero_level, is_unique,
                                            has_powers, level_for, member_cost, member_met)

    leader = dict(first)
    if is_unique(definition) or _s(leader.get("rank")) == "boss":
        return [leader]
    rows = definitions(simulation)
    kin = kin_here(simulation, _s(leader.get("definition_id")), definition, place)
    members = [leader]
    for _ in range(group_size(simulation, definition, rng) - 1):
        key = kin[rng.randint(0, len(kin) - 1)]
        row = rows.get(key, {})
        written = _s(row.get("rank"))
        rank = written if written in ranks.RANKS else ranks.rolled_rank(rng, group_of(row), hero_level(simulation))
        members.append(member_met(simulation, key, row, place, rng, rank))
    budget = danger_high(simulation)
    champion = _s(leader.get("rank")) == "champion"

    def cost(rows_met: list[dict[str, Any]]) -> float:  # a champion's own cost is its allowance's, not the group's
        having = [at for at, member in enumerate(rows_met) if has_powers(_d(rows.get(member["definition_id"])))]
        dearest = max(having, key=lambda at: (member_cost(simulation, rows_met[at], first=at == 0), -at), default=None)
        counted = [{**member, "no_powers": at != dearest} for at, member in enumerate(rows_met)]
        return encounter_cost(simulation, counted[1:] if champion else counted)

    if not champion and len(members) > 1 and group_of(definition) in ALPHA_LED and not _s(definition.get("rank")):
        alpha = {**leader, "rank": "alpha", "level": level_for(simulation, definition, place, rng, rank="alpha")}
        if cost([alpha, *members[1:]]) <= budget:
            members[0] = alpha
    while cost(members) > budget:
        lowerable = [index for index, member in enumerate(members)
                     if member["rank"] in ranks.LOWERED and not _s(_d(rows.get(member["definition_id"])).get("rank"))
                     and not (index == 0 and champion)]
        if lowerable:
            index = max(lowerable, key=lambda at: (list(ranks.RANKS).index(members[at]["rank"]), -at))
            row = rows.get(members[index]["definition_id"], {})
            rank = ranks.LOWERED[members[index]["rank"]]
            members[index] = member_met(simulation, members[index]["definition_id"], row, place, rng, rank)
            continue
        if len(members) == 1:
            break
        members.pop()
    return one_with_powers(led(members, group_of(definition)),
                           {key for key, row in rows.items() if has_powers(row)})


def one_with_powers(members: list[dict[str, Any]], having: set[str]) -> list[dict[str, Any]]:
    """The group with one member keeping its powers (powers.md, 7): its leader if they have any, else the first who does;
    the rest are met without (``no_powers``)."""
    able = [at for at, member in enumerate(members) if _s(member.get("definition_id")) in having]
    keeps = next((at for at in able if members[at].get("leads")), able[0] if able else None)
    return [{**member, "no_powers": True} if at in able and at != keeps else member for at, member in enumerate(members)]


def led(members: list[dict[str, Any]], group: str) -> list[dict[str, Any]]:
    """The group with its leader marked (section 12): in a group of two or more that isn't a swarm, the alpha (or a
    champion), else an elder, else the highest level, ties by id."""
    if len(members) < 2 or group not in LED:
        return members
    order = {"champion": 0, "alpha": 1, "elder": 2}
    leader = min(range(len(members)), key=lambda at: (order.get(_s(members[at].get("rank")), 3),
                                                      -int(members[at].get("level") or 1),
                                                      _s(members[at].get("definition_id")), at))
    return [{**member, "leads": True} if at == leader else member for at, member in enumerate(members)]


__all__ = ["ALPHA_LED", "GROUPS_MET", "GROUP_SIZES", "LED", "composed_group", "group_size", "kin_here", "led",
           "one_with_powers"]

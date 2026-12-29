"""World Forge's draft of who keeps the peace (docs/rpg/design/stealth-and-intrigue.md, section 17; Q-970).

For each settlement with a guard of some group: the group most of them are in, those of its people who guard there, and
the cells where the first of them works. A town is one row; a district is a row for its busiest place and one for each
other place where one of them works. The court stays the author's to name: no lore says who judges.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from .lore_sections import lore_rows
from .world_play_sections import Watch, group_ids_of
from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l
from app.apps.rpg.foundation.state.settlements import settlement_of
from app.apps.rpg.rules.economy.staples import settlements

_GUARD = re.compile(r"\b(guard|guards(?:man|woman|men)|watch|watch(?:man|woman|men)|constable|sheriff|marshal|patrol|bailiff|"
                    r"police(?:man|woman)?|militia(?:man|woman)?|peacekeeper|jailer|gaoler)\b", re.IGNORECASE)
# titles that keep the peace only where their group does: a captain of the gates, and not one of a ship or a shrine
_TITLE = re.compile(r"\b(wardens?(?! of\b)|captain|sergeant|sentinel|sentry|lieutenant|deputy|enforcer|gatekeeper)\b", re.IGNORECASE)
_KEEPS = re.compile(r"\b(gates?|guards?|patrols?|polic(?:e|es|ing)|watch(?:es|men)? (?:over|of) the|city watch|town watch|the peace|"
                    r"the law|arrests?|gaols?|jails?|cells|curfew)\b", re.IGNORECASE)
_PEOPLE_MOST, _PLACES_MOST = 8, 4  # those a watch names, and the places a district has a row for beside its busiest


def guards(canon: Mapping[str, Any], model: Mapping[str, Any], held: Mapping[str, str]) -> list[str]:
    """The world's living grown people whose role is to guard and who are in one of its groups, by id."""
    from app.apps.rpg.foundation.state.kinship import minors

    groups, young = group_ids_of(canon), minors({"world_model": dict(model)})
    keeps = {clean_text(row.get("id")) for row in map(_d, [*_l(canon.get("factions")), *lore_rows(canon, "groups")])
             if _KEEPS.search(" ".join(clean_text(row.get(key)) for key in ("summary", "description", "role", "purpose")))}
    return [npc for npc, person in sorted(_d(model.get("npcs")).items())
            if (_GUARD.search(clean_text(_d(person).get("role")))
                or (held.get(npc) in keeps and _TITLE.search(clean_text(_d(person).get("role")))))
            and _d(person).get("dead") is not True
            and npc not in young and held.get(npc) in groups]


def _works_at(model: Mapping[str, Any], npc_id: str) -> str:
    """Where somebody works: the place of their written day's work, else where the lore has them."""
    for routine in map(_d, _l(model.get("routines"))):
        if routine.get("npc_id") == npc_id:
            for step in map(_d, _l(routine.get("schedule"))):
                if step.get("kind") == "work" and clean_text(step.get("location_id")):
                    return clean_text(step["location_id"])
    return clean_text(_d(_d(model.get("npcs")).get(npc_id)).get("location_id"))


def draft_watch(canon: Mapping[str, Any], model: Mapping[str, Any], held: Mapping[str, str]) -> list[dict[str, Any]]:
    """The rows for a world whose places stand on their ground (``intrigue_checks.grounded_model``); ``held``: the
    group each person answers for. Settlements in the order of their ids."""
    there: dict[str, dict[str, list[str]]] = {}
    for npc in guards(canon, model, held):
        settlement = settlement_of(model, clean_text(_d(_d(model.get("npcs")).get(npc)).get("location_id")))
        there.setdefault(settlement, {}).setdefault(held[npc], []).append(npc)
    rows: list[dict[str, Any]] = []
    for settlement, first in sorted(settlements(model).items()):
        if settlement not in there:
            continue
        group, people = min(there[settlement].items(), key=lambda row: (-len(row[1]), row[0]))
        people = people[:_PEOPLE_MOST]
        works = {npc: _works_at(model, npc) for npc in people}
        jail = works[people[0]] if settlement_of(model, works[people[0]]) == settlement else first
        others = sorted({place for place in works.values() if settlement_of(model, place) == settlement} - {first})
        for place in [first, *(() if first == settlement else others[:_PLACES_MOST])]:
            try:
                row = Watch(location_id=place, npc_ids=tuple(people), group_id=group, jail_id=jail)
            except ValidationError:
                continue
            rows.append(row.model_dump(mode="json", exclude_none=True))
    return rows


__all__ = ["draft_watch", "guards"]

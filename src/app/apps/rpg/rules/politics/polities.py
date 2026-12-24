"""Polities (docs/rpg/design/politics.md, sections 5 to 7): authored from a canon faction's ``polity`` block, or made
in play by politics with a stable id; their checks; and when a runtime polity dissolves.

Pure: every function reads what it is given and returns values; the politics section is written only by the reducer.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import RUNTIME_POLITIES_MOST
from app.apps.rpg.rules.politics import kits as K
from app.apps.rpg.rules.politics import state as S

RUNTIME_MOST = RUNTIME_POLITIES_MOST  # runtime polities a campaign (Q-365)
DISSOLVE_DAYS = 30
RESTING_LEGITIMACY = 60
STARTING_LEGITIMACY = 60
OFFICE_KINDS = ("ruler", "chair", "seat", "officer")
SUCCESSIONS = ("heir", "chosen", "elected", "appointed", "contest", "seized")
ELIGIBILITY = ("kin", "member", "seat_holder", "bloc_backed", "contender")


def _int(value: Any, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _bloc(row: Mapping[str, Any]) -> dict[str, Any]:
    return {"influence": max(0, min(100, _int(row.get("influence")))),
            "stances": {_s(key): max(-2, min(2, _int(value))) for key, value in sorted(_d(row.get("stances")).items())},
            "public": {_s(key): max(-2, min(2, _int(value))) for key, value in sorted(_d(row.get("public")).items())},
            "leanings": {_s(key): max(-2, min(2, _int(value))) for key, value in sorted(_d(row.get("leanings")).items())},
            **({"name": _s(row.get("name"))} if _s(row.get("name")) else {}),
            **({"members": members} if (members := sorted({_s(npc) for npc in _l(row.get("members"))} - {""})) else {}),
            **({"devout": True} if row.get("devout") is True else {})}  # belief-and-culture.md, 10.2


def _office(office_id: str, row: Mapping[str, Any], kit: K.Kit) -> dict[str, Any]:
    kind = _s(row.get("kind")) if _s(row.get("kind")) in OFFICE_KINDS else "officer"
    return {"title": _s(row.get("title")) or kit.offices.get(kind, kind), "kind": kind,
            "holder": _s(row.get("holder")),
            "succession": _s(row.get("succession")) if _s(row.get("succession")) in SUCCESSIONS else kit.succession,
            "eligibility": _s(row.get("eligibility")) if _s(row.get("eligibility")) in ELIGIBILITY else kit.eligibility,
            **({"bloc": _s(row.get("bloc"))} if _s(row.get("bloc")) else {}),
            # an office its author leaves open: succession fills it, or the hero may serve or stand (section 19)
            **({"vacant": True} if row.get("vacant") is True and not _s(row.get("holder")) else {})}


def authored(faction: Mapping[str, Any], *, era: str = "") -> dict[str, Any]:
    """A canon faction row with a ``polity`` block as the politics section keeps it (section 5); {} without one. A
    faction's ``leader`` holds the ruler's office when the block names no holder."""
    block = _d(faction.get("polity"))
    if not block:
        return {}
    kit = K.kit_of(block, era)
    form = _s(block.get("form")) if _s(block.get("form")) in kit.forms else kit.forms[0]
    offices = {_s(oid): _office(_s(oid), _d(row), kit) for oid, row in sorted(_d(block.get("offices")).items())}
    if form != K.COUNCIL and not any(row["kind"] == "ruler" for row in offices.values()):
        offices["office:ruler"] = _office("office:ruler", {"kind": "ruler"}, kit)
    leader = _s(faction.get("leader"))
    ruler = next((oid for oid, row in sorted(offices.items()) if row["kind"] == "ruler"), "")
    if leader and ruler and not offices[ruler]["holder"]:
        offices[ruler] = {**offices[ruler], "holder": leader}
    blocs = {_s(bid): _bloc(_d(row)) for bid, row in sorted(_d(block.get("blocs")).items())}
    if not blocs:  # the kit's archetypes, influence shared out, the remainder to the first
        share = 100 // len(kit.blocs)
        blocs = {f"bloc:{index}": _bloc({"name": name, "influence": share + (100 - share * len(kit.blocs)
                                                                              if index == 0 else 0),
                                         "devout": (kit.id, name) in K.DEVOUT_BLOCS})
                 for index, name in enumerate(kit.blocs)}
    return {"kit": kit.id, "form": form, "name": _s(block.get("name")) or _s(faction.get("name")),
            "origin": {"kind": "authored"}, "ground": sorted({_s(scope) for scope in _l(block.get("ground")) if _s(scope)}),
            "claims": sorted({_s(scope) for scope in _l(block.get("claims")) if _s(scope)}),
            "seat": _s(block.get("seat")), "offices": offices, "blocs": blocs,
            "blocs_in": sorted({_s(pid) for pid in _l(block.get("blocs_in")) if _s(pid)}),
            "sits": max(1, _int(block.get("sits"), kit.sits[form])),
            "legitimacy": max(0, min(100, _int(block.get("legitimacy"), STARTING_LEGITIMACY))),
            "treasury": max(0, _int(block.get("treasury"))),
            **({"shares": {_s(key): max(0, _int(value)) for key, value in sorted(_d(block.get("shares")).items())},
                "board": _int(block.get("board"), 7)} if kit.id == "corporate" else {}),
            **({"words": {_s(key): _s(value) for key, value in sorted(_d(block.get("words")).items())}}
               if _d(block.get("words")) else {}),
            **({"naming": {_s(key): _s(value) for key, value in sorted(_d(block.get("naming")).items()) if _s(value)}}
               if _d(block.get("naming")) else {}),
            # its creed and whether its law honours sanctuary (belief-and-culture.md, 9 and 10.1)
            **({"creed": _s(block.get("creed"))} if _s(block.get("creed")) else {}),
            # the one source of power it distrusts, which its sittings may forbid (powers.md, section 9)
            **({"distrusts": _s(block.get("distrusts"))} if _s(block.get("distrusts")) else {}),
            **({"honours_sanctuary": True} if block.get("honours_sanctuary") is True else {})}


def from_factions(factions: list[Any], *, era: str = "") -> dict[str, Any]:
    """The politics section's polities from a world's canon factions: those with a ``polity`` block, by id."""
    out: dict[str, Any] = {}
    for row in factions:
        row = _d(row)
        fid = _s(row.get("id") or row.get("faction_id"))
        made = authored({**row, **_d(row.get("metadata"))}, era=era) if fid else {}
        if made:
            out[fid] = made
    return dict(sorted(out.items()))


def vassalages_from(factions: list[Any]) -> dict[str, Any]:
    """Authored vassalage contracts (section 15), each ``liege>vassal``."""
    out: dict[str, Any] = {}
    for row in factions:
        row = _d(row)
        block = _d(_d(row.get("metadata")).get("polity") or row.get("polity"))
        vassal = _s(row.get("id") or row.get("faction_id"))
        liege = _s(block.get("liege"))
        if vassal and liege:
            out[f"{liege}>{vassal}"] = {"liege": liege, "vassal": vassal, "state": "active", "since": 0,
                                        "owes": {key: _int(value) for key, value in sorted(_d(block.get("owes")).items())}}
    return dict(sorted(out.items()))


def checks(polities: Mapping[str, Any], vassalages: Mapping[str, Any], *, places: set[str], people: set[str],
           regions: Mapping[str, str] | None = None) -> list[str]:
    """What a world's polities break (section 23): unknown kits or forms, blocs or shares not summing to 100, ground
    that doesn't exist, two sovereigns over one scope, or over a place and the region it lies in (``regions``: each
    place's region), without a vassalage between them, offices held by no one the world knows, vassalages in a
    cycle."""
    found: list[str] = []
    held: dict[str, str] = {}
    lieges = {_s(_d(row).get("vassal")): _s(_d(row).get("liege")) for row in vassalages.values()}
    for pid, row in sorted(polities.items()):
        row = _d(row)
        kit = K.KITS.get(_s(row.get("kit")))
        if kit is None:
            found.append(f"{pid}: no kit {row.get('kit')!r}")
            continue
        if _s(row.get("form")) not in kit.forms:
            found.append(f"{pid}: a {kit.id} polity is not a {row.get('form')!r}")
        blocs = _d(row.get("blocs"))
        if blocs and sum(_int(_d(bloc).get("influence")) for bloc in blocs.values()) != 100:
            found.append(f"{pid}: its blocs' influence does not sum to 100")
        if "shares" in row and sum(_int(value) for value in _d(row.get("shares")).values()) != 100:
            found.append(f"{pid}: its shares do not sum to 100")
        if not kit.sovereign and S.ground_of(row):
            found.append(f"{pid}: a {kit.id} polity holds no sovereign ground")
        for scope in S.ground_of(row):
            if scope not in places:
                found.append(f"{pid}: no place or region {scope}")
            other = held.get(scope)
            if other and lieges.get(pid) != other and lieges.get(other) != pid:
                found.append(f"{scope}: sovereign to both {other} and {pid}")
            held.setdefault(scope, pid)
        for oid, office in sorted(_d(row.get("offices")).items()):
            holder = _s(_d(office).get("holder"))
            if holder and holder != "hero" and holder not in people:
                found.append(f"{pid}: {oid} is held by no one the world knows ({holder})")
        for bid, bloc in sorted(blocs.items()):
            found += [f"{pid}: {bid} has a member no one in the world knows ({npc})"
                      for npc in _l(_d(bloc).get("members")) if _s(npc) not in people]
        for holder in sorted(_d(row.get("shares"))):  # blocs, polities or people may hold shares
            if holder not in blocs and holder not in polities and holder not in people and holder != "hero":
                found.append(f"{pid}: shares are held by no one the world knows ({holder})")
    for place, region in sorted(_d(regions).items()):
        inner, outer = held.get(place, ""), held.get(_s(region), "")
        if inner and outer and inner != outer and lieges.get(inner) != outer and lieges.get(outer) != inner:
            found.append(f"{place}: sovereign to {inner} inside {outer}'s {region} with no vassalage")
    for vassal in sorted(lieges):
        seen, at = {vassal}, lieges[vassal]
        while at in lieges:
            if at in seen:
                found.append(f"{vassal}: its vassalages form a cycle")
                break
            seen.add(at)
            at = lieges[at]
    return found


def runtime_id(cause: str, subject: str, day: int) -> str:
    """A runtime polity's id (section 5): stable, campaign-local, never written to canon."""
    return f"polity:{cause}:{subject.split(':', 1)[-1] if subject.startswith('location:') else subject}:{day}"


def runtime_name(kit: K.Kit, place_name: str, founder_name: str = "", templates: Mapping[str, Any] | None = None
                 ) -> str:
    """A runtime polity's name: the world's template for its kit, else the kit's generic pattern."""
    template = _s(_d(templates).get(kit.id))
    if template:
        return template.replace("{place}", place_name).replace("{founder}", founder_name)
    if kit.id == "corporate":
        return f"{founder_name or place_name} Holdings"
    if kit.id in ("warlord", "syndicate"):
        return f"{founder_name or place_name}'s crew"
    if kit.id in ("republic", "civic", "frontier"):
        return f"the Free Town of {place_name}"
    return f"the holding of {place_name}"


def naming(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The world's naming templates for runtime polities, by kit (section 5): each polity's ``naming``, the first by id
    for a kit."""
    out: dict[str, str] = {}
    for _, row in sorted(S.polities(simulation).items()):
        for kit, template in sorted(_d(_d(row).get("naming")).items()):
            out.setdefault(_s(kit), _s(template))
    return out


def runtime_count(simulation: Mapping[str, Any]) -> int:
    return sum(1 for row in S.polities(simulation).values() if _s(_d(_d(row).get("origin")).get("kind")) == "runtime")


def may_make(simulation: Mapping[str, Any]) -> bool:
    return runtime_count(simulation) < RUNTIME_MOST


def empty(simulation: Mapping[str, Any], polity_id: str, cash: int) -> bool:
    """A polity with nothing (section 5): no ground or claims, no office held, no coin, no shares held by or in it, and
    no force, captive, unsettled obligation, vassalage, war or relation but peace."""
    row = _d(S.polities(simulation).get(polity_id))
    if S.ground_of(row) or _l(row.get("claims")) or cash > 0:
        return False
    if any(_s(_d(office).get("holder")) for office in _d(row.get("offices")).values()):
        return False
    if _d(row.get("shares")) or any(polity_id in _d(_d(other).get("shares"))
                                    for other in S.polities(simulation).values()):
        return False
    for part in (S.FORCES, S.CAPTIVES, S.OBLIGATIONS):
        if any(polity_id in (_s(_d(item).get("polity")), _s(_d(item).get("payer")), _s(_d(item).get("captor")))
               for item in S.part(simulation, part).values()):
            return False
    if any(polity_id in (_s(_d(item).get("liege")), _s(_d(item).get("vassal")))
           for item in S.part(simulation, S.VASSALAGES).values()):
        return False
    return not any(polity_id in key.split("|") and _s(value) != "peace"
                   for key, value in S.part(simulation, S.RELATIONS).items())


def dissolving(simulation: Mapping[str, Any], polity_id: str, cash: int, day: int) -> bool:
    """A runtime polity left empty for ``DISSOLVE_DAYS`` dissolves; an authored one never does."""
    row = _d(S.polities(simulation).get(polity_id))
    if _s(_d(row.get("origin")).get("kind")) != "runtime" or not empty(simulation, polity_id, cash):
        return False
    since = row.get("empty_since")
    return isinstance(since, int) and day - since >= DISSOLVE_DAYS


__all__ = ["DISSOLVE_DAYS", "RESTING_LEGITIMACY", "RUNTIME_MOST", "STARTING_LEGITIMACY", "authored", "checks",
           "dissolving", "empty", "from_factions", "may_make", "naming", "runtime_count", "runtime_id", "runtime_name",
           "vassalages_from"]

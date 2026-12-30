"""Whether a committed change broke a taboo (belief-and-culture.md, section 5.1): a consequence rule, run between
``crime_consequences`` and people's memory's ``witnessed`` (``session/turn/run.py``).

A taboo is broken only by a committed change the rules can see, never by the model's description. One ``TabooBroken``
an act, keyed by what it was done to (a victim, a theft, a room, the day's work or meal), listing every violation
grouped by holder. A creed's sacred-place taboos bind everyone at its observance places; its everyday taboos
(``work_on_rest_day``, ``eat:``, ``drink:``) bind only the hero who holds it; a culture's bind everyone, only where
it is the local one. The everyday taboos break at most once a holder and taboo a day (``broken_today``); a sacred
place's, ``harm_host`` and ``burial_disturbed`` every time.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ActCommitted, CompanionJoined, ItemAdded, ItemImproved, ItemPickedUp, ItemRemoved, NeedsChanged, PersonFinished,
    StateChange, TabooBroken, TradeRemembered, WorkDone,
)

from . import cultures as U
from .creeds import creed_of
from . import days as D
from app.apps.rpg.foundation.state import belief_record as S
from . import world as W
from app.apps.rpg.foundation.state.reads import hero_location as _hero_place
from app.apps.rpg.rules.ecology import site_kind_of
from app.apps.rpg.rules.exploration import room_loot

KILL, VIOLENCE, THEFT = W.SACRED_PLACE_TABOOS
WORK, BURIAL = "work_on_rest_day", "burial_disturbed"
EVERYDAY_PREFIXES = ("eat:", "drink:")


def everyday(taboo: str) -> bool:
    return taboo == WORK or taboo.startswith(EVERYDAY_PREFIXES)


def _taboos(simulation: Mapping[str, Any], kind: str, holder: str) -> list[str]:
    if kind == "creed":
        return [_s(item) for item in W.creed(simulation, holder).get("taboos") or ()]
    return U.culture_taboos(simulation, holder)


def _sacred(simulation: Mapping[str, Any], place: str, wanted: tuple[str, ...]) -> list[tuple[str, str, list[str]]]:
    """The holders at an observance place for ``wanted`` sacred-place taboos: the place's own creed; the local
    culture (a culture's sacred-place taboo covers any creed's place in its lands)."""
    found: list[tuple[str, str, list[str]]] = []
    creed_id = W.creed_at(simulation, place)
    if not creed_id:
        return found
    broken = [taboo for taboo in wanted if taboo in _taboos(simulation, "creed", creed_id)]
    if broken:
        found.append(("creed", creed_id, broken))
    culture_id = W.local_culture(simulation, place)
    broken = [taboo for taboo in wanted if culture_id and taboo in _taboos(simulation, "culture", culture_id)]
    if broken:
        found.append(("culture", culture_id, broken))
    return found


def _everyday_holders(simulation: Mapping[str, Any], place: str, taboo: str) -> list[tuple[str, str, list[str]]]:
    """The holders an everyday taboo binds: the hero's own creed (anywhere); for food and drink, the local culture."""
    found: list[tuple[str, str, list[str]]] = []
    creed_id = S.hero_creed(simulation)
    if creed_id and taboo in _taboos(simulation, "creed", creed_id):
        found.append(("creed", creed_id, [taboo]))
    culture_id = W.local_culture(simulation, place)
    if taboo != WORK and culture_id and taboo in _taboos(simulation, "culture", culture_id):
        found.append(("culture", culture_id, [taboo]))
    return found


def forbidden(simulation: Mapping[str, Any], eater: str, need: str, goods: str) -> bool:
    """Whether eating or drinking ``goods`` here breaks an everyday taboo of ``eater``'s: their own creed's (the hero's,
    or a companion's), or the local culture's. Nobody takes such a dish by themselves (after-hollowmere-plan.md, 3)."""
    if not goods or not W.any_belief(simulation):
        return False
    taboo, place = f"{'eat' if need == 'hunger' else 'drink'}:{goods}", _hero_place(simulation)
    if eater == K.HERO:
        return bool(_everyday_holders(simulation, place, taboo))
    creed_id, culture_id = creed_of(simulation, eater), W.local_culture(simulation, place)
    return bool((creed_id and taboo in _taboos(simulation, "creed", creed_id))
                or (culture_id and taboo in _taboos(simulation, "culture", culture_id)))


def _burial(simulation: Mapping[str, Any], place: str) -> list[tuple[str, str, list[str]]]:
    """A crypt's holders: the local culture, or a creed in the shares there, that holds ``burial_disturbed``."""
    found = [("creed", creed_id, [BURIAL]) for creed_id, _share in W.shares(simulation, place)
             if BURIAL in _taboos(simulation, "creed", creed_id)]
    culture_id = W.local_culture(simulation, place)
    if culture_id and BURIAL in _taboos(simulation, "culture", culture_id):
        found.append(("culture", culture_id, [BURIAL]))
    return found


def _is_crypt(simulation: Mapping[str, Any], place: str) -> bool:
    return site_kind_of(simulation, place) == "crypt"


def _lodging(simulation: Mapping[str, Any]) -> tuple[str, str]:
    """The lodging the hero holds while it runs (an active ``lodging`` service): (its holder, its place)."""
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    for service in reversed(_l(simulation.get("active_services"))):
        service = _d(service)
        if service.get("status") == "active" and service.get("service_kind") == "lodging":
            host = _s(service.get("provider_id"))
            return host, _s(_d(providers.get(host)).get("location_id"))
    return "", ""


def _host(simulation: Mapping[str, Any], roof: str) -> list[tuple[str, str, list[str]]]:
    """``harm_host``'s holder (section 5.1, Q-480): the lodging place's local culture, where it keeps guest-right."""
    culture_id = W.local_culture(simulation, roof) if roof else ""
    return [("culture", culture_id, [W.HARM_HOST])] if culture_id and W.HARM_HOST in _taboos(
        simulation, "culture", culture_id) else []


def _worked(changes: Sequence[StateChange]) -> bool:
    """The hero's trade, hire or craft (section 5.1): a trade, paid work, a hireling taken on, or something made from
    materials (a made item with materials used up and no trade), or an item improved."""
    traded = any(isinstance(change, TradeRemembered) for change in changes)
    hired = any(isinstance(change, CompanionJoined) and change.wage > 0 for change in changes)
    crafted = (not traded and any(isinstance(change, ItemAdded) and change.made for change in changes)
               and any(isinstance(change, ItemRemoved) for change in changes))
    return (traded or hired or crafted or any(isinstance(change, (WorkDone, ItemImproved)) for change in changes))


def _acts(simulation: Mapping[str, Any], changes: Sequence[StateChange], day: int) -> dict[str, dict[str, Any]]:
    """The turn's acts that can break a taboo, by key: ``{"place", "taboos": [(kind, id, taboos)], "sacred"}``."""
    acts: dict[str, dict[str, Any]] = {}
    here = _hero_place(simulation)
    host, roof = _lodging(simulation)
    host_holders = _host(simulation, roof) if host or roof else []

    def harms_host(victim: str, place: str) -> list[tuple[str, str, list[str]]]:
        """An attack on, or theft from, the lodging's holder, or any under that roof (``harm_host``)."""
        return host_holders if host_holders and ((host and victim == host) or (roof and place == roof)) else []

    def add(key: str, place: str, holders: list[tuple[str, str, list[str]]], *, sacred: bool = False) -> None:
        if not holders:
            return
        row = acts.setdefault(key, {"place": place, "holders": [], "sacred": False})
        row["holders"] += holders
        row["sacred"] = row["sacred"] or sacred

    for change in changes:
        if isinstance(change, PersonFinished):  # a killing: a person, never a creature
            add(f"person:{change.npc_id}", here, _sacred(simulation, here, (KILL, VIOLENCE)), sacred=True)
            add(f"person:{change.npc_id}", here, harms_host(change.npc_id, here))
        elif isinstance(change, ActCommitted) and change.outcome == "done":
            place = change.place_id or here
            if change.kind == "killing" and change.victim_id:
                add(f"person:{change.victim_id}", place, _sacred(simulation, place, (KILL, VIOLENCE)), sacred=True)
                add(f"person:{change.victim_id}", place, harms_host(change.victim_id, place))
            elif change.kind == "assault":
                add(f"person:{change.victim_id or change.act_id}", place, _sacred(simulation, place, (VIOLENCE,)))
                add(f"person:{change.victim_id or change.act_id}", place, harms_host(change.victim_id, place))
            elif change.kind in ("theft", "pickpocket", "cheat"):
                add(f"theft:{change.act_id}", place, _sacred(simulation, place, (THEFT,)), sacred=True)
                add(f"theft:{change.act_id}", place, harms_host(change.victim_id, place))
        elif isinstance(change, ItemPickedUp) and _is_crypt(simulation, change.location_id):
            site_id, room_id, loot = room_loot(simulation, change.location_id)
            if change.item_id in loot:
                add(f"room:{site_id}:{room_id}", change.location_id, _burial(simulation, change.location_id))
        elif isinstance(change, NeedsChanged) and change.goods and (change.hunger < 0 or change.thirst < 0):
            taboo = f"{'eat' if change.hunger < 0 else 'drink'}:{change.goods}"
            add(f"{taboo}:{day}", here, _everyday_holders(simulation, here, taboo))
    hero_creed = S.hero_creed(simulation)
    if hero_creed and _worked(changes) and D.no_work_today(simulation, hero_creed, day):
        add(f"work:{day}", here, _everyday_holders(simulation, here, WORK))
    return acts


def _grouped(holders: list[tuple[str, str, list[str]]]) -> list[dict[str, Any]]:
    """One entry a holder, with every taboo of it the act broke, in the order first met."""
    merged: dict[tuple[str, str], list[str]] = {}
    for kind, holder, taboos in holders:
        held = merged.setdefault((kind, holder), [])
        held += [taboo for taboo in taboos if taboo not in held]
    return [{"kind": kind, "id": holder, "taboos": taboos} for (kind, holder), taboos in merged.items()]


def taboos_broken(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[list[StateChange], list[str]]:
    """The turn's ``TabooBroken`` changes (``simulation`` as the turn leaves it), one an act; nothing in a world with
    no creed and no culture."""
    if not W.any_belief(simulation):
        return [], []
    day = K.today(simulation)
    seen_today = S.broken_today(simulation, day)
    made: list[StateChange] = []
    for key, row in _acts(simulation, changes, day).items():
        holders, fresh = [], []
        for entry in _grouped(row["holders"]):
            kept = []
            for taboo in entry["taboos"]:
                daily = S.everyday_key(entry["kind"], entry["id"], taboo)
                if everyday(taboo):
                    if daily in seen_today or daily in fresh:
                        continue
                    fresh.append(daily)
                kept.append(taboo)
            if kept:
                holders.append({**entry, "taboos": kept})
        if holders:
            made.append(TabooBroken(act=key, place=row["place"], day=day, holders=holders, everyday=fresh,
                                    sacred=row["sacred"]))
    return made, []


def violations(change: TabooBroken) -> list[tuple[str, str, str]]:
    """Every (holder kind, holder id, taboo) the act broke."""
    return [(_s(entry.get("kind")), _s(entry.get("id")), _s(taboo))
            for entry in change.holders for taboo in _d(entry).get("taboos") or ()]


__all__ = ["BURIAL", "KILL", "THEFT", "VIOLENCE", "WORK", "everyday", "forbidden", "taboos_broken", "violations"]

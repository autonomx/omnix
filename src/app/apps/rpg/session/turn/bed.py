"""Gravely ill (disease-and-medicine.md, section 8): what the hero may still do, and the way to help that stays open.

Out of a fight a hero at ``grave`` is refused what moves or exerts them. In a settlement they may go to a healer's place
or to where they could sleep; where nobody there can treat them, one journey stays open, to the nearest settlement they
know to have a healer, else the nearest; in the wild one does, to the nearest they can reach. A companion at ``grave``
who travels with the hero holds the party to that same journey; one who waits is taken along on it, and along to a
healer's place in the same settlement, unless no way takes them all: then the hero may go alone. Read by ``resolve_turn``, the world map's journeys and the cards.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import CompanionOrdered, CompanionReturned, StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.health import healers
from app.apps.rpg.rules.health.effects import abed
from app.apps.rpg.session.turn.planning import PlannedAction

ABED = "You are gravely ill. You can rest, eat and drink, talk and be cared for, and no more."
_EXERTS = frozenset({"work", "craft", "steal", "burn", "game"})
_CHECKS = frozenset({"climb", "search"})
_WAYSIDE = frozenset({"help", "strike", "try"})
_WATER = frozenset({"fill", "boil", "forage_water"})
_UNDER_WAY = frozenset({"go_on", "rejoin", "give_up"})  # a passage already taken: it goes on, or is left
_NOT_A_FIGHT = frozenset({"busy", "nothing_to_use"})  # the fight rule's own refusals


@dataclass(frozen=True)
class Way:
    """Where a journey may go: places in this settlement, the one ``settlement`` ("": none) reached by its ``place``,
    and ``free`` when no settlement can be reached, so that none is refused. ``carried``: only a line goes there.
    ``quay``: the stop here that the soonest line leaves from, when the party is not at it: it is one of ``places``.
    ``alone``: no way takes the companions at grave who wait here too (a fare, a seat), and this one takes the rest."""

    places: tuple[str, ...] = ()
    settlement: str = ""
    place: str = ""
    free: bool = False
    carried: bool = False
    quay: str = ""
    alone: bool = False


def _simulation(document: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.simulation_state_of(document))


def _fighting(simulation: Mapping[str, Any]) -> bool:
    return _d(_sections.combat_state_of(simulation)).get("active") is True


def _settlement(simulation: Mapping[str, Any], place: str) -> str:
    from app.apps.rpg.rules.word.travel import settlement_of

    return settlement_of(_d(_sections.world_model_of(simulation)), place)


def _name(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(place)).get("name")) or place


def _companions_abed(simulation: Mapping[str, Any], *, waiting: bool) -> list[dict[str, Any]]:
    """The companions at grave who travel with the hero, or (``waiting``) who wait where the hero is."""
    from app.apps.rpg.rules.party.members import active_members, waiting_members

    here = routines.hero_location(simulation)
    rows = [row for row in waiting_members(simulation) if _s(row.get("waiting_at")) == here] if waiting \
        else active_members(simulation)
    return [row for row in rows if abed(simulation, _s(row.get("npc_id")))]


def _together(document: Mapping[str, Any]) -> Mapping[str, Any]:
    """The document with the companions at grave who wait here back with the hero, as the journey to help brings them:
    what it takes, its fare included, is reckoned for all who go."""
    from app.apps.rpg.foundation.state.reducer import reduce

    bring = _returned(_simulation(document))
    return reduce(dict(document), bring)[0] if bring else document


def _returned(simulation: Mapping[str, Any]) -> list[StateChange]:
    from app.apps.rpg.rules.party.members import active_members, limit

    ill = _companions_abed(simulation, waiting=True)
    most = max(limit(simulation), len(active_members(simulation)) + len(ill))
    return [CompanionReturned(npc_id=_s(row.get("npc_id")), limit=most) for row in ill]


def nearest(document: Mapping[str, Any], *, healer: bool) -> Way:
    """The settlement soonest reached from here, by the party's own means or a line they can board, and the place of it
    to make for; with ``healer``, the soonest of those the hero knows to have one, if there is any. An empty way when
    none can be reached. Reckoned for all who go, else without the companions at grave who wait here (``Way.alone``)."""
    together = _together(document)
    way = _soonest_way(together, healer=healer)
    if way.settlement or together is document:
        return way
    alone = _soonest_way(document, healer=healer)
    return replace(alone, alone=True) if alone.settlement else way


def _soonest_way(document: Mapping[str, Any], *, healer: bool) -> Way:
    """``nearest`` for the party as the document has it."""
    from app.apps.rpg.rules.economy.staples import settlements
    from app.apps.rpg.rules.lines import lines_of
    from app.apps.rpg.session.turn.passage_ride import reached_by_line
    from app.apps.rpg.session.turn.travel import _camps, _means, _starts
    from app.apps.rpg.session.turn.travel_means import clock_minute_of
    from app.apps.rpg.session.turn.travel_search import Memo, soonest
    from app.apps.rpg.world.travel_graph import travel_graph_for_state

    simulation = _simulation(document)
    here = routines.hero_location(simulation)
    home = _settlement(simulation, here)
    graph, memo, means = travel_graph_for_state(simulation), Memo(), _means(simulation)
    camps, awake = _camps(simulation)
    minute, starts = clock_minute_of(simulation), _starts(graph, here)
    known = healers.known_places(simulation) if healer else {}
    lines: dict[str, tuple[int, str, str]] = {}  # each settlement a line goes to: when, its stop, and the stop here
    for quay in sorted({here, *(_s(stop) for line in lines_of(simulation) for stop in _l(line.get("stops"))
                                if home and _settlement(simulation, _s(stop)) == home)}):
        walk = None if quay == here else soonest(graph, simulation, starts, quay, minute=minute, awake=awake, means=means,
                                                 memo=memo, camps=camps)
        if quay != here and (walk is None or not walk.edges):
            continue
        for stop, arrives in reached_by_line(simulation, quay, minute + (walk.arrival if walk else 0)).items():
            there, by = _settlement(simulation, stop), (arrives - minute, stop, "" if quay == here else quay)
            lines[there] = min(lines.get(there, by), by)
    found: list[tuple[bool, int, str, str, bool, str]] = []
    for settlement, anchor in sorted(settlements(_d(_sections.world_model_of(simulation))).items()):
        if settlement == home:
            continue
        line = lines.get(settlement)
        for place in dict.fromkeys((known.get(settlement) or "", anchor)):
            way = soonest(graph, simulation, starts, place, minute=minute, awake=awake, means=means, memo=memo,
                          camps=camps) if place and place != here else None
            if way is not None and way.edges:
                sooner = line is not None and line[0] < way.arrival
                found.append((settlement not in known, line[0] if sooner else way.arrival, settlement, place, False,
                              line[2] if sooner else ""))
                break
        else:
            if line:
                found.append((settlement not in known, line[0], settlement, line[1], True, line[2]))
    if not found:
        return Way()
    _, _, settlement, place, carried, quay = min(found)
    return Way(settlement=settlement, place=place, carried=carried, quay=quay)


def way_open(document: Mapping[str, Any]) -> Way | None:
    """Where the party may still go, held by a grave illness; ``None`` when nothing holds it."""
    simulation = _simulation(document)
    hero = abed(simulation)
    if _fighting(simulation) or not (hero or _companions_abed(simulation, waiting=False)):
        return None
    here = _settlement(simulation, routines.hero_location(simulation))
    if not here:
        way = nearest(document, healer=False)
        return way if way.settlement else Way(free=True)
    if not hero:  # a companion as ill waits here from this turn's end on: the hero is not held
        return None
    way = Way() if healers.healers_in(simulation, here) else nearest(document, healer=True)
    return replace(way, places=tuple(dict.fromkeys((*healers.places_in(simulation, here), *_beds(simulation, here),
                                                     *([way.quay] if way.quay else [])))))


def to_help(document: Mapping[str, Any]) -> bool:
    """Whether the party's next journey is the one a grave illness leaves it: the hero abed, or a companion with them
    as ill. No quarantine asks about it or makes an offence of it (section 7)."""
    simulation = _simulation(document)
    return not _fighting(simulation) and (abed(simulation) or bool(_companions_abed(simulation, waiting=False)))


def _beds(simulation: Mapping[str, Any], settlement: str) -> list[str]:
    """The places of a settlement with rooms to sleep in."""
    from app.apps.rpg.rules.places.condition import out_of_use

    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    found = [_s(_d(row).get("location_id")) for row in providers.values() if "lodging" in _l(_d(row).get("service_kinds"))]
    return sorted({place for place in found if place and not out_of_use(simulation, place) and _settlement(simulation, place) == settlement})


def _may_go(simulation: Mapping[str, Any], way: Way, target: str) -> bool:
    return way.free or target in way.places or bool(way.settlement and _settlement(simulation, target) == way.settlement)


def may_go(document: Mapping[str, Any], target: str) -> bool:
    """Whether a journey to ``target`` is open to the party, as ill as they are."""
    way = way_open(document)
    return way is None or _may_go(_simulation(document), way, target)


def _exerting(document: Mapping[str, Any], planned: PlannedAction) -> bool:
    if planned.mechanic == "ability":
        from app.apps.rpg.rules import ability_use

        ability = ability_use.find(document, planned.target_id)
        return ability is not None and ability_use.in_fight(ability).strikes
    return (planned.mechanic in _EXERTS or (planned.mechanic == "fight" and planned.reason not in _NOT_A_FIGHT)
            or (planned.mechanic == "explore" and planned.reason != "forecast")
            or (planned.mechanic == "check" and planned.reason in _CHECKS)
            or (planned.mechanic == "wayside" and planned.reason in _WAYSIDE)
            or (planned.mechanic == "provision" and planned.reason not in _WATER)
            or (planned.mechanic == "animal" and planned.reason == "handle")
            or (planned.mechanic == "treat" and planned.target_id not in {"", "player"} and not planned.second_target_id))


def refusal(document: Mapping[str, Any], planned: PlannedAction) -> str:
    """Why a grave illness forbids an action, as the player is told; "" when it doesn't."""
    simulation = _simulation(document)
    if _fighting(simulation):
        return ""
    if planned.mechanic != "travel":
        return ABED if abed(simulation) and _exerting(document, planned) else ""
    if planned.trip_act in _UNDER_WAY:
        return ""
    way = way_open(document)
    line = planned.means == "line" or bool(planned.trip_act)  # boarded or called: it goes to its stop
    if way is None or _may_go(simulation, way, (planned.stop_id if line else "") or planned.target_id):
        return ""
    if way.settlement:
        by = f", from {_name(simulation, way.quay)}" if way.carried and way.quay else ""
        there = f" The one journey you can make is to {_name(simulation, way.place)}{by}."
    else:
        there = f" You can get as far as {_listed([_name(simulation, place) for place in way.places])}." if way.places else ""
    if abed(simulation):
        return ABED + there
    who = _listed([_s(row.get("name")) or _s(row.get("npc_id")) for row in _companions_abed(simulation, waiting=False)])
    return f"{who} can't go on like this: gravely ill, they need a bed.{there} You could ask them to wait here."


def _listed(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}" if names else ""


def brought(document: Mapping[str, Any], target: str) -> tuple[list[StateChange], list[str]]:
    """Setting out on the journey to help brings the companions at grave who wait here (section 8), past the party's
    limit: a full party leaves nobody behind. Where no way takes them all, they stay, and the hero is told so."""
    simulation = _simulation(document)
    here = _settlement(simulation, routines.hero_location(simulation))
    there = _settlement(simulation, target)
    ill = _companions_abed(simulation, waiting=True) if there and there != here else []
    if not ill or (here and healers.healers_in(simulation, here)):
        return [], []
    way = nearest(document, healer=bool(here))
    if here and way.settlement != there:
        return [], []
    if way.alone:
        return [], [f"There is no passage for {_names(ill)} too: they stay here, gravely ill."]
    return (_returned(simulation),
            [f"You take {_s(row.get('name')) or _s(row.get('npc_id'))} with you, gravely ill." for row in ill])


def setting_out(document: Mapping[str, Any], target: str) -> Mapping[str, Any]:
    """The document as a journey to ``target`` sets out, with whom it takes along: what its fares are reckoned on."""
    return _together(document) if brought(document, target)[0] else document


def moved_along(document: Mapping[str, Any], target: str, at: int) -> tuple[list[StateChange], list[str]]:
    """The hero's own move to a healer's place, to one with beds from one that is neither, or to the stop where the
    line to help leaves (``Way.quay``), takes along a companion at grave who waits here: they go on waiting, there, so
    no room in the party is needed. To a stop where nothing would take them, they don't come."""
    from app.apps.rpg.rules.party.orders import ORDERS

    simulation = _simulation(document)
    ill = _companions_abed(simulation, waiting=True)
    here = routines.hero_location(simulation)
    settlement = _settlement(simulation, here)
    if not ill or not settlement or _settlement(simulation, target) != settlement:
        return [], []
    heals, beds = healers.places_in(simulation, settlement), _beds(simulation, settlement)
    way = Way() if healers.healers_in(simulation, settlement) else nearest(document, healer=True)
    quay = "" if way.alone else way.quay

    def worth(place: str) -> int:
        return 3 if place == quay else 2 if place in heals else 1 if place in beds else 0

    if worth(target) <= worth(here):
        return [], []
    return ([CompanionOrdered(npc_id=_s(row.get("npc_id")), order=ORDERS["stay"], stance="stay", waiting_at=target, since=at)
             for row in ill],
            [f"You help {_s(row.get('name')) or _s(row.get('npc_id'))} there, and they stay." for row in ill])


def cards(document: Mapping[str, Any]) -> list[Any] | None:
    """The roads a grave illness leaves open, as cards, instead of every road out; ``None`` when nothing holds the hero."""
    from app.apps.rpg.session.turn.suggestions import card

    way = way_open(document)
    if way is None or way.free:
        return None
    simulation = _simulation(document)
    here = routines.hero_location(simulation)
    return [*(card(f"Go to {_name(simulation, place)}", f"go to {_name(simulation, place)}", "move", place, group="go")
              for place in way.places if place != here),
            *_line_cards(document, way),
            *([card(f"Make for {_name(simulation, way.place)}", f"go to {_name(simulation, way.place)}", "move", way.place,
                    group="go")] if way.place and not way.carried else [])]


def _line_cards(document: Mapping[str, Any], way: Way) -> list[Any]:
    """The lines from here to where a way leads, as cards, priced for all who go and naming the ill they take or leave."""
    from app.apps.rpg.rules import lines
    from app.apps.rpg.session.turn.passage_ride import line_choices

    simulation = _simulation(document)
    stops = sorted({_s(stop) for line in lines.lines_of(simulation) for stop in _l(line.get("stops"))
                    if way.settlement and _settlement(simulation, _s(stop)) == way.settlement})
    ill = _names(_companions_abed(simulation, waiting=True))
    rows = [row for stop in stops for row in line_choices(document if way.alone else _together(document), to=stop)]
    how = "without" if way.alone else "with"
    return [row.model_copy(update={"label": f"{row.label}, {how} {ill}"}) for row in rows] if ill else rows


def _names(rows: Sequence[Mapping[str, Any]]) -> str:
    return " and ".join(_s(row.get("name")) or _s(row.get("npc_id")) for row in rows)


def help_cards(document: Mapping[str, Any]) -> list[Any]:
    """Taking a companion at grave who waits here to a healer: in this settlement, else the journey to one."""
    from app.apps.rpg.session.turn.suggestions import card

    simulation = _simulation(document)
    ill = [] if _fighting(simulation) else _companions_abed(simulation, waiting=True)
    here = routines.hero_location(simulation)
    settlement = _settlement(simulation, here)
    if not ill or not settlement:
        return []
    names, healed = _names(ill), bool(healers.healers_in(simulation, settlement))  # a place outlives its healer
    places = healers.places_in(simulation, settlement)
    if healed and here in places:
        return []
    way = Way(place=next(iter(places), "")) if healed else nearest(document, healer=True)
    if way.alone:
        return []
    goals = [place for place in (way.quay, "" if way.carried else way.place) if place]
    return [*_line_cards(document, way),
            *(card(f"Take {names} to {_name(simulation, goal)}", f"I take {names} to {_name(simulation, goal)}.", "move",
                   goal, group="go") for goal in goals)]


def still_open(document: Mapping[str, Any], action: Mapping[str, Any]) -> bool:
    """Whether a card's action can be taken as the hero is: what would only be refused is not offered."""
    simulation = _simulation(document)
    if not abed(simulation):
        return True
    family, slots = _s(action.get("family")), _d(action.get("slots"))
    if family == "move":
        return _s(action.get("trip_act")) in _UNDER_WAY or may_go(
            document, _s(action.get("stop_id")) or _s(action.get("target_id")))
    return not (family in {"attack", "work", "craft", "steal", "explore", "burn", "game"}
                or (family == "check" and _s(action.get("check")) in _CHECKS)
                or (family == "wayside" and (_s(slots.get("wayside")) or "help") in _WAYSIDE)
                or (family == "provision" and _s(slots.get("provision")) not in _WATER)
                or (family == "animal" and _s(action.get("target_id")) == "animal:handle"))


__all__ = ["ABED", "Way", "brought", "cards", "help_cards", "may_go", "moved_along", "nearest", "refusal", "setting_out", "still_open", "to_help", "way_open"]

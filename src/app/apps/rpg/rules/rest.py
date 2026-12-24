"""Rest (RQ-2.4; docs/rpg/design/items-and-rest.md): a night in a room paid for, a camp in the wild, or a while.

A pure rule: it reads where the hero stands, the rooms they have paid for and who rents rooms here, and says what
the rest does as changes. A full rest is the rest point a beaten hero wakes at, ends being battered and brings a
wound a night nearer healing (stakes.md).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    CompanionHpChanged,
    ConditionsChanged,
    HpChanged,
    MemberNeedsChanged,
    NeedsChanged,
    ResourcesChanged,
    RestTaken,
    ServiceUsed,
    StateChange,
)
from app.apps.rpg.rules.combat.stakes import BATTERED, conditions, healing
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.health import effects, injuries
from app.apps.rpg.rules.places.condition import condition_of, out_of_use
from app.apps.rpg.rules.routines import clock
from app.apps.rpg.rules.waiting import said as said_length
from app.apps.rpg.rules.wording import in_sentence

# kind: (minutes, fatigue, share of missing HP restored, a full rest)
RESTS = {"room": (480, -60, 0.5, True), "camp": (480, -40, 0.25, True), "while": (60, -15, 0.0, False)}
WAKE_MINUTE = 8 * 60  # a night's sleep lasts until morning (time.md)
LONGEST_NIGHT = 12 * 60
DARK_MINUTE = 21 * 60  # a sleep over by then was no night's
LIGHT_MINUTE = 5 * 60  # and one begun from then on
SHORT_REST = 6 * 60  # a rest named shorter than this is a while of that length, wherever it is taken
LONGEST_ASKED = 18 * 60  # the longest sleep to an hour the player names


@dataclass(frozen=True)
class RestOutcome:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    minutes: int = 0
    kind: str = ""


def _room(simulation: Mapping[str, Any], location: str) -> dict[str, Any]:
    """A room the hero paid for from someone who rents rooms here, while the place can be used."""
    if out_of_use(simulation, location):
        return {}
    providers = _d(_d(_sections.world_model_of(simulation)).get("providers"))
    for service in reversed(_l(simulation.get("active_services"))):
        service = _d(service)
        provider = _d(providers.get(_s(service.get("provider_id"))))
        if (service.get("status") == "active" and service.get("service_kind") == "lodging"
                and (not provider or _s(provider.get("location_id")) == location)):
            return service
    return {}


def bed_held_told(simulation: Mapping[str, Any], provider_id: str) -> str:
    """The bed the hero already has with ``provider_id``, for what they say of it; "" when none, or when they take the
    hero for somebody else, who has none."""
    from app.apps.rpg.rules.intrigue.gate import fooled

    beds = [service for row in _l(simulation.get("active_services")) if (service := _d(row)).get("status") == "active"
            and service.get("service_kind") == "lodging" and _s(service.get("provider_id")) == provider_id]
    if not beds or fooled(simulation, provider_id):
        return ""
    return (f"{in_sentence(_s(beds[-1].get('label')) or 'a bed')} is the hero's already, settled and not slept in yet: "
            "nothing more is owed for it")


def _rooms_for_rent(simulation: Mapping[str, Any], location: str) -> tuple[list[str], str]:
    """The beds let where the hero is by those about now, and what they hear when there is none though one is let here
    at some hour ("" when none ever is): a hero with seven credits past midnight was offered eight rooms of people
    asleep, and told of no other way to sleep."""
    from app.apps.rpg.rules.economy import early
    from app.apps.rpg.rules.economy.trade import coins, price_of

    world = _d(_sections.world_model_of(simulation))
    if out_of_use(simulation, location):
        return [], ""
    presence = _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids")
    lines, let, shut = [], False, ""
    for provider_id, provider in _d(world.get("providers")).items():
        provider = _d(provider)
        if _s(provider.get("location_id")) != location or "lodging" not in _l(provider.get("service_kinds")):
            continue
        let = True
        if told := early.told(simulation, _s(provider_id), location):  # shut for the night, though they may be here
            shut = shut or told
            continue
        if presence is not None and _s(provider_id) in _d(world.get("npcs")) and provider_id not in _l(presence):
            continue  # asleep, or out
        for offer in _l(_d(world.get("offers")).get(provider_id)):
            offer = _d(offer)
            if offer.get("service_kind") == "lodging":
                price, why = price_of(simulation, provider, offer)
                lines.append(f"{_s(provider.get('provider_name'))} offers {in_sentence(_s(offer.get('label')))}"
                             + (f" for {coins(price, simulation)}" if price else f" for nothing: {why[0]}" if why else ""))
    return lines, shut or ("No one who lets a bed here is about at this hour." if let else "")


def _full_rest(simulation: Mapping[str, Any], share: float, *, began: int, ends: int) -> list[StateChange]:
    """Each of the party: battered ends, a wound is a night nearer healing, and a fresh concussion mends sooner; the
    members get back ``share`` of their missing health, as the hero does, half while wounded (party.md, 4) and what an
    illness allows (disease-and-medicine.md, 3). ``began`` and ``ends`` are the rest's own minutes."""
    player = _d(_sections.player_state_of(simulation))
    from app.apps.rpg.rules.party.members import active_members

    # The members resting with the hero; one told to wait rests where they are, at each day's start (party.md, 3).
    party = [("player", player), *((_s(row.get("npc_id")), row) for row in active_members(simulation) if row.get("npc_id"))]
    changes: list[StateChange] = []
    for actor_id, actor in party:
        held = conditions(actor)
        eased = [injuries.a_rest_less(row, at=ends) for row in held if row.get("kind") != BATTERED]
        kept = injuries.rested([row for row in eased if row is not None], began=began)
        if kept != held:
            changes.append(ConditionsChanged(actor_id=actor_id, conditions=tuple(kept)))
        if actor_id != "player" and actor.get("max_hp") is not None:
            most, now = int(actor.get("max_hp") or 0), int(actor.get("hp") or 0)
            back = healing(dict(simulation), actor_id, int((most - now) * share)) * effects.healing_share(held, began) // 100
            if back > 0:
                changes.append(CompanionHpChanged(npc_id=actor_id, hp=min(most, now + back)))
    return changes


def rest(simulation: Mapping[str, Any], how: str | None = None, until_hour: int | None = None,
         for_minutes: int | None = None) -> RestOutcome:
    """A rest, as the reading names it (EV-9): a while, a night's sleep, or a camp; unnamed, a night in the room the
    hero has here, else a while. ``until_hour`` is the hour the player says they sleep to ("till seven"), ``for_minutes`` how long
    they say they rest ("for two hours")."""
    player = _d(_sections.player_state_of(simulation))
    location = _s(player.get("location_id"))
    room = _room(simulation, location)
    if not room:  # a room or house the hero rents or owns in this settlement (world-economy.md, 19)
        from app.apps.rpg.rules.economy.property import home_here, home_place

        home = home_here(simulation)
        room = {"label": home, "own": True, "place_id": home_place(simulation)} if home else {}
    if for_minutes and for_minutes < SHORT_REST:
        kind = "while"
    elif how == "camp":
        kind = "camp"
    elif how == "sleep" or room:
        kind = "room" if room else "camp"
        if not room:
            for_rent, none_now = _rooms_for_rent(simulation, location)
            if none_now:  # a bed here costs coin: no sleeping in the street but as a camp, asked for
                about = f"{'; '.join(for_rent)}." if for_rent else none_now
                return RestOutcome(lines=[f"You have no room here to sleep in. {about} You can also sleep rough."],
                                   refused=True)
    else:
        kind = "while"
    # A room with half its roof gone rests one band less, as a camp under it would (building-and-places.md, 3.1).
    broken = kind == "room" and condition_of(simulation, _s(room.get("place_id")) or (
        "" if room.get("own") else location)) == "damaged"
    minutes, fatigue, share, full = RESTS["camp" if broken else kind]
    of_it = 100  # percent of the rest's own length; a short rest eases no more than a night does
    by_day, cut_short = False, ""
    now = int(_d(simulation.get("environment")).get("absolute_minutes") or 0)
    if not full and until_hour is not None and not for_minutes:  # "we rest here until eight" was an hour whatever the hour
        for_minutes = (until_hour * 60 - now) % 1440 or 1440
        if for_minutes > SHORT_REST:
            up = (now + SHORT_REST) % 1440
            cut_short = f" You are up again at {up // 60:02d}:{up % 60:02d}: longer than that takes a night's sleep."
    if not full and for_minutes:
        minutes = max(10, min(SHORT_REST, for_minutes))
        of_it = min(minutes * 100 // RESTS[kind][0], RESTS["room"][1] * 100 // fatigue)
    if full:  # a night's sleep: until the next morning when that is within a night, never shorter than its hours
        to_morning = (WAKE_MINUTE - now) % 1440 or 1440
        if until_hour is not None and minutes <= (asked := (until_hour * 60 - now) % 1440 or 1440) <= LONGEST_ASKED:
            minutes = asked
        elif for_minutes:
            minutes = max(minutes, min(LONGEST_ASKED, for_minutes))
        elif to_morning <= LONGEST_NIGHT:
            minutes = max(minutes, to_morning)
        elif until_hour is None and (to_light := (LIGHT_MINUTE - now) % 1440 or 1440) <= LONGEST_NIGHT:
            minutes = max(minutes, to_light)  # early to bed: up at first light, not at two in the morning
        woken = (now + minutes) % 1440
        by_day = LIGHT_MINUTE <= now % 1440 and (now % 1440) + minutes <= DARK_MINUTE  # no night in it
        if until_hour is not None and woken != until_hour * 60:  # an hour too far off, or too near, to sleep to
            cut_short = f" You wake at {woken // 60:02d}:{woken % 60:02d}, and can sleep no {'longer' if asked > minutes else 'less'}."
    changes, restored = _restored(simulation, kind, of_it, band="camp" if broken else kind)
    camped = _camp_weather(simulation, kind, None)
    if room and not room.get("own"):
        changes.append(ServiceUsed(offer_id=_s(room.get("offer_id"))))
    if full:
        changes.append(RestTaken(location_id=location))
        began = clock(simulation)
        changes.extend(_full_rest(simulation, share, began=began, ends=began + minutes))
    duration = said_length(minutes)
    night = "sleep the day away" if by_day else "rest through the night"
    said = {
        "room": (f"You {night} in {_s(room.get('label'))} ({duration})." if room.get("own") else
                 f"You {night} in the room you paid for ({_s(room.get('label')).casefold() or 'a room'}, "
                 f"{duration})."),
        "camp": f"You make camp and {night} ({duration}).",
        "while": f"You rest a while ({duration}).",
    }[kind] + (" The broken roof makes a poor night of it." if broken else "")
    lines = [said + (f" It restores {restored} health." if restored else "") + cut_short, *camp_lines(camped)]
    return RestOutcome(changes, lines, minutes=minutes, kind=kind)


def _camp_weather(simulation: Mapping[str, Any], kind: str, under: Any, minute: int | None = None) -> Any:
    """A camp's weather (weather-and-seasons.md, 2.3, Q-279), read at its start over ``under`` (the hero's place when
    ``None``): its shift to the fatigue eased; ``None`` for any other rest, or with Settings → Weather Off."""
    from app.apps.rpg.rules import weather

    if kind != "camp" or weather.scale(simulation) == "off":
        return None
    reading = weather.at(simulation, under, weather.now(simulation) if minute is None else minute)
    from app.apps.rpg.rules.powers.wards import camp_warded

    # A ward worked on the camp the hero makes here is as good as a tent pitched (powers.md, 10); a night on a road has none.
    warded = under is None and camp_warded(simulation, _s(_d(_sections.player_state_of(simulation)).get("location_id")))
    return weather.camp(simulation, reading, weather.protection(simulation) | (frozenset({"shelter"}) if warded else frozenset()))


def camp_lines(camped: Any) -> list[str]:
    """What the weather did to a camp, in words: the cause of each axis that counted."""
    if camped is None or camped.none:
        return []
    said = {"wet": "the wet gets into a camp with no tent pitched", "cold": "the cold gets in without warm clothes"}
    causes = [said[axis] for axis, _condition, _amount in camped.counted if axis in said]
    return [f"You sleep badly: {' and '.join(causes)}."] if causes else []


def _restored(simulation: Mapping[str, Any], kind: str, share_of_night: int = 100, *, under: Any = None,
              minute: int | None = None, band: str = "") -> tuple[list[StateChange], int]:
    """What a rest of ``kind`` gives back, for ``share_of_night`` percent of it: fatigue (half while going without,
    needs.md; a camp's less in the wet and the cold, weather-and-seasons.md 2.3), a share of missing health (none
    while going without, half while sick), and stamina and mana (in full after a whole night, else by health's
    share). ``band`` is the rest whose numbers count, when the room itself is broken."""
    from app.apps.rpg.rules import survival

    _minutes, fatigue, share, full = RESTS[band or kind]
    camped = _camp_weather(simulation, kind, under, minute)
    fatigue = fatigue - camped.amount if camped is not None else fatigue
    player = _d(_sections.player_state_of(simulation))
    hp = _d(_d(player.get("resources")).get("hp"))
    healing = survival.healing_share(simulation, minute)
    restored = int((int(hp.get("max") or 0) - int(hp.get("current") or 0)) * share * healing * share_of_night
                   // 10_000)
    eased = survival.rest_relief(simulation, fatigue) * share_of_night // 100
    changes: list[StateChange] = [NeedsChanged(fatigue=eased)] if eased else []
    if restored > 0:
        changes.append(HpChanged(delta=restored))
    # Stamina and mana (what the hero's abilities spend) come back in full with a night's rest, else by health's share.
    whole = 1 if full and share_of_night >= 100 else share * share_of_night / 100
    pools = {name: _d(_d(player.get("resources")).get(name)) for name in ("stamina", "mana")}
    back = {name: int((int(pool.get("max") or 0) - int(pool.get("current") or 0)) * whole)
            for name, pool in pools.items()}
    if back["stamina"] > 0 or back["mana"] > 0:
        changes.append(ResourcesChanged(stamina=back["stamina"], mana=back["mana"], reason="rest"))
    for npc_id, _name, needs in survival.member_bodies(simulation):  # the members resting with the hero (party.md, 4)
        relief = fatigue * share_of_night // 100
        relief = relief // 2 if any(needs[need] >= survival.NEED_CRITICAL_AT for need in survival.WITHOUT) else relief
        if max(relief, -needs["fatigue"]) < 0:
            changes.append(MemberNeedsChanged(npc_id=npc_id, fatigue=max(relief, -needs["fatigue"])))
    return changes, restored


NIGHT_MINUTES = RESTS["camp"][0]


def night(simulation: Mapping[str, Any], *, kind: str = "camp", share_of_night: int = 100, under: Any = None,
          minute: int | None = None) -> RestOutcome:
    """A night's rest where the hero is, for the state as it stands, with no time and no waking place (needs.md): a
    journey's camp, a forced sleep, a sleep cut short (``share_of_night`` percent of it, without a full rest's
    effects). A camp reads the weather over ``under`` (``weather.Under``; the hero's place when ``None``) at
    ``minute``, its start (now when ``None``)."""
    changes, _restored_hp = _restored(simulation, kind, share_of_night, under=under, minute=minute)
    if share_of_night >= 100 and RESTS[kind][3]:
        began = clock(simulation) if minute is None else minute
        changes.extend(_full_rest(simulation, RESTS[kind][2], began=began, ends=began + RESTS[kind][0]))
    return RestOutcome(changes, camp_lines(_camp_weather(simulation, kind, under, minute)), kind=kind)


__all__ = ["NIGHT_MINUTES", "RESTS", "RestOutcome", "camp_lines", "night", "rest"]

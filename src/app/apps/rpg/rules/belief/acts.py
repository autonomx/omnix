"""The hero's acts of faith (belief-and-culture.md, sections 6, 6.1 and 6.2): the ``rite`` mechanic's rule.

The scene lists what can be done here (``choices``: ``rite:<act>[:<creed>]``); ``act`` carries one out or refuses it,
with the reason in plain words and no time spent. Every act's actor is the hero.

- ``prayer``: anyone, anywhere, 10 minutes; nothing stored.
- ``offering``: to the creed of the observance place here, at least 1 copper (the coin the line names) to the place's
  holder; ``RiteObserved``. An offering that meets a ``gift`` penance of that creed completes it.
- ``service``: at an observance place of the creed, within its service hours on its rest day or an observance day,
  an officiant present, an hour; ``RiteObserved`` and the rite's effect when the creed is the hero's own.
- ``initiation``: a hero holding no creed, an officiant present, an hour; ``CreedTaken``.
- ``renounce``: the hero's own creed, anywhere, 10 minutes; ``CreedLeft`` (word's ``renounced`` follows), its
  pilgrimage under way ended.
- ``confession``: the hero's own creed, an officiant present, an unforgiven ``profaned`` record of the hero's against
  it, no penance set: 30 minutes; the penance it asks is told, and offered as a choice (nothing stored).
- ``penance``: the penance a confession asks, accepted (``PenanceSet``; a pilgrimage's begun with it).
- ``pilgrimage``: the hero's own creed, its ``rites`` listing it, none under way; ``PilgrimageBegun``.

Under an anathema whose word has arrived where the hero is, every creed rite of that creed is refused except
confession and the steps of the penance a confession set: the way back is never shut.

The penance is picked by a seeded roll keyed by the creed and the newest unforgiven record it covers, so the
penance a confession tells is the one its acceptance sets, and confessing again asks the same.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.wording import in_sentence
from app.apps.rpg.foundation.state.changes import (
    CreedLeft, CreedTaken, PenanceLapsed, PenanceSet, PilgrimageBegun, PilgrimageEnded, PurseChanged, RiteObserved,
    SanctuaryTaken, StateChange,
)

from . import course as Co
from . import creeds as C
from . import days as D
from . import state as S
from . import world as W

PREFIX = "rite:"
MINUTES = {"prayer": 10, "offering": 10, "service": 60, "initiation": 60, "renounce": 10, "confession": 30,
           "penance": 5, "pilgrimage": 10, "sanctuary": 10}
CREED_RITES = frozenset({"offering", "service", "initiation", "confession", "pilgrimage"})
PILGRIMAGE_DAYS, PENANCE_DAYS = 90, 30
GIFT_PER_LEVEL = 20
MINUTES_PER_DAY = 1440


@dataclass(frozen=True)
class Done:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    minutes: int = 0
    refused: bool = False
    cards: tuple[tuple[str, str, str], ...] = ()  # (label, command, target id): the choices a confession offers


def _refused(line: str) -> Done:
    return Done(lines=[line], refused=True)


def _here(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def _present(simulation: Mapping[str, Any]) -> list[str]:
    from app.apps.rpg.rules.routines import present_now

    return present_now(simulation)[1]


def _now(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation)


def _name(simulation: Mapping[str, Any], creed_id: str) -> str:
    return _s(W.creed(simulation, creed_id).get("name")) or creed_id


def _rites(simulation: Mapping[str, Any], creed_id: str) -> list[str]:
    return [_s(rite) for rite in _l(W.creed(simulation, creed_id).get("rites"))]


def officiant_here(simulation: Mapping[str, Any], creed_id: str) -> str:
    """An officiant of the creed among those present (first by id, one who knows the hero before one who takes them for
    somebody else), else ""."""
    from app.apps.rpg.rules.intrigue.gate import known_first

    return next((npc for npc in known_first(simulation, sorted(_present(simulation))) if C.is_officiant(simulation, npc, creed_id)), "")


def _only_knows(simulation: Mapping[str, Any], creed_id: str) -> str:
    """Why the officiant here won't give the hero a rite: they take them for somebody else (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    return only_knows(simulation, officiant_here(simulation, creed_id))


def anathema_here(simulation: Mapping[str, Any], creed_id: str) -> bool:
    """An anathema of the creed against the hero whose word has arrived where the hero is (section 10.2)."""
    from .standing import _anathema

    return _anathema(simulation, creed_id, W.settlement_of(simulation, _here(simulation)), K.today(simulation))


# --- confession and the penance it asks ----------------------------------------------------------------------------


def unforgiven(simulation: Mapping[str, Any], creed_id: str) -> list[dict[str, Any]]:
    """The hero's ``profaned`` records against the creed not yet forgiven, oldest first."""
    from app.apps.rpg.rules.word import state as WS

    point = S.forgiven_through(simulation, creed_id)
    rows = [row for row in WS.words(simulation).values()
            if WS.about_hero(row) and _s(row.get("act")) == "profaned"
            and any(_s(_d(entry).get("kind")) == "creed" and _s(_d(entry).get("id")) == creed_id
                    for entry in _l(_d(row.get("belief")).get("violations")))
            and (point is None or int(row.get("minute") or 0) > point)]
    return sorted(rows, key=lambda row: (int(row.get("minute") or 0), _s(row.get("id"))))


def in_good_standing(simulation: Mapping[str, Any], creed_id: str) -> bool:
    """Whether the hero stands well with a creed, here (powers.md, Q-769): it is the one they hold, nothing they did
    against it is unforgiven, and no anathema of it has reached this place."""
    return bool(creed_id) and S.hero_creed(simulation) == creed_id and not unforgiven(simulation, creed_id) \
        and not anathema_here(simulation, creed_id)


def _penances(simulation: Mapping[str, Any], creed_id: str) -> list[str]:
    """The penances the creed can set now: a pilgrimage only to a place of pilgrimage the hero is not at and with
    none under way, a gift only where the creed has a place to give at (a schism's creed may have none)."""
    allowed = [_s(kind) for kind in _l(W.creed(simulation, creed_id).get("penances")) if _s(kind) in W.PENANCES]
    destination = W.pilgrimage_place(simulation, creed_id)
    if S.pilgrimage(simulation) or not destination or _here(simulation) == destination:
        allowed = [kind for kind in allowed if kind != "pilgrimage"]
    if not W.observance_places(simulation, creed_id):
        allowed = [kind for kind in allowed if kind != "gift"]
    return allowed


def asked_penance(simulation: Mapping[str, Any], creed_id: str) -> dict[str, Any]:
    """The penance a confession to the creed asks now, with its requirements; {} with nothing to confess or no
    penance the creed can set."""
    from app.apps.rpg.rules.ecology import hero_level

    covered = unforgiven(simulation, creed_id)
    kinds = _penances(simulation, creed_id)
    if not covered or not kinds:
        return {}
    key = int(covered[-1].get("minute") or 0)
    seed = int(_sections.rng_seed_of(simulation) or 0) % 2**64
    kind = kinds[rng_for(seed, 0, f"penance|{creed_id}|{key}", stable_sub_index(creed_id)).randrange(len(kinds))]
    day = K.today(simulation)
    penance: dict[str, Any] = {"creed": creed_id, "kind": kind, "set": day, "deadline": day + PENANCE_DAYS}
    if kind == "fast":
        penance["fast_day"] = day + 1
    elif kind == "gift":
        grave = any(_s(_d(entry).get("taboo")) in ("kill_in_sacred_place", "theft_from_sacred_place")
                    for row in covered for entry in _l(_d(row.get("belief")).get("violations"))
                    if _s(_d(entry).get("id")) == creed_id)
        penance["sum"] = GIFT_PER_LEVEL * hero_level(simulation) * (2 if grave else 1)
    else:
        penance["destination"] = W.pilgrimage_place(simulation, creed_id)
    return penance


def penance_words(simulation: Mapping[str, Any], penance: Mapping[str, Any]) -> str:
    """The penance as the officiant asks it: what, where and by when."""
    from app.apps.rpg.rules.economy.currency import say

    kind = _s(penance.get("kind"))
    if kind == "fast":
        return "a fast: from the coming midnight to the next, eat nothing"
    if kind == "gift":
        world = _sections.world_model_of(simulation)
        return (f"a gift of {say(world, int(penance.get('sum') or 0))} at a place of {_name(simulation, _s(penance.get('creed')))}, "
                f"within {PENANCE_DAYS} days")
    place = _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(_s(penance.get("destination")))).get("name"))
    return f"a pilgrimage to {place or 'its holy place'}, within {PENANCE_DAYS} days"


# --- what can be done here ------------------------------------------------------------------------------------------


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What the hero can do of faith here, as (act id, name); none in a world with no creed."""
    if not W.creeds(simulation):
        return []
    here = _here(simulation)
    held = S.hero_creed(simulation)
    out: list[tuple[str, str]] = [(f"{PREFIX}prayer", "pray")]
    place_creed = W.creed_at(simulation, here)
    if place_creed and "offering" in _rites(simulation, place_creed):
        out.append((f"{PREFIX}offering:{place_creed}", f"make an offering to {_name(simulation, place_creed)}"))
    if place_creed and "service" in _rites(simulation, place_creed):
        _day, called = D.next_service(simulation, place_creed, _now(simulation) // MINUTES_PER_DAY)
        out.append((f"{PREFIX}service:{place_creed}",
                    f"attend {f'{in_sentence(called)}, ' if called else ''}a service of {_name(simulation, place_creed)}"))
    from . import law as Lw

    if place_creed and not Lw.sanctuary_refused(simulation, here, _now(simulation)):  # its own rule (10.1)
        out.append((f"{PREFIX}sanctuary:{place_creed}", f"take sanctuary with {_name(simulation, place_creed)}"))
    for creed_id in sorted(W.creeds(simulation)):
        if not held and "initiation" in _rites(simulation, creed_id) and officiant_here(simulation, creed_id):
            out.append((f"{PREFIX}initiation:{creed_id}", f"be initiated into {_name(simulation, creed_id)}"))
    if held:
        out.append((f"{PREFIX}renounce:{held}", f"renounce {_name(simulation, held)}"))
        if "confession" in _rites(simulation, held) and officiant_here(simulation, held) and not S.penance(simulation):
            if unforgiven(simulation, held):
                out.append((f"{PREFIX}confession:{held}", f"confess to {_name(simulation, held)}"))
                out.append((f"{PREFIX}penance:{held}", f"accept the penance {_name(simulation, held)} asks"))
        destination = W.pilgrimage_place(simulation, held)
        if ("pilgrimage" in _rites(simulation, held) and destination and not S.pilgrimage(simulation)
                and _here(simulation) != destination):
            out.append((f"{PREFIX}pilgrimage:{held}", f"set out on a pilgrimage of {_name(simulation, held)}"))
    return out


# --- the acts -------------------------------------------------------------------------------------------------------


def act(simulation: Mapping[str, Any], target_id: str, *, money: str = "") -> Done:
    """The hero's act of faith ``target_id`` (``choices``), or its refusal."""
    kind, _, creed_id = target_id.removeprefix(PREFIX).partition(":")
    if not W.creeds(simulation):
        return _refused("No faith is kept in this world.")
    if kind == "prayer":
        return Done(lines=["You pray for a while."], minutes=MINUTES["prayer"])
    if kind not in MINUTES or not W.creed(simulation, creed_id):
        return _refused("That is no rite you can keep here.")
    if kind in CREED_RITES and kind not in _rites(simulation, creed_id):
        return _refused(f"{_name(simulation, creed_id)} keeps no such rite.")
    exempt = kind == "confession" or (kind == "offering" and _gift_penance(simulation, creed_id))
    if kind in CREED_RITES and not exempt and anathema_here(simulation, creed_id):
        return _refused(f"You are anathema to {_name(simulation, creed_id)} here: its people will not let you.")
    return {"offering": _offering, "service": _service, "initiation": _initiation, "renounce": _renounce,
            "confession": _confession, "penance": _penance, "pilgrimage": _pilgrimage, "sanctuary": _sanctuary}[kind](
        simulation, creed_id, money=money)


def _sanctuary(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    """Sanctuary taken where the hero stands (section 10.1): eligible by its own rule, seven days."""
    del money
    from . import law as Lw

    here, now = _here(simulation), _now(simulation)
    if W.creed_at(simulation, here) != creed_id:
        return _refused(f"Sanctuary with {_name(simulation, creed_id)} is taken at one of its places.")
    refused = Lw.sanctuary_refused(simulation, here, now)
    if refused:
        return _refused(refused)
    until = now + Lw.SANCTUARY_DAYS * MINUTES_PER_DAY
    return Done([SanctuaryTaken(place=here, minute=now, until=until)],
                [f"You claim sanctuary with {_name(simulation, creed_id)}: none may take you here for seven days."],
                MINUTES["sanctuary"])


def _gift_penance(simulation: Mapping[str, Any], creed_id: str) -> dict[str, Any]:
    penance = S.penance(simulation)
    return penance if _s(penance.get("kind")) == "gift" and _s(penance.get("creed")) == creed_id else {}


def _offering(simulation: Mapping[str, Any], creed_id: str, *, money: str) -> Done:
    from app.apps.rpg.rules.crime.places import owner_of
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.currency import read, say
    from app.apps.rpg.rules.economy.trade import purse

    here = _here(simulation)
    if W.creed_at(simulation, here) != creed_id:
        return _refused(f"An offering to {_name(simulation, creed_id)} is made at one of its places.")
    world = _sections.world_model_of(simulation)
    amount = sum(read(world, money)) if money else 0
    if amount < 1:
        return _refused("Say what you offer, in coin.")
    if purse(simulation) < amount:
        return _refused(f"You have not {say(world, amount)} to give.")
    holder = owner_of(_d(world), here) or officiant_here(simulation, creed_id)
    fallback = market_trade.payee(simulation, "", "sink:offering")
    account = market_trade.household_of_person(simulation, holder, fallback) if holder else fallback
    day = K.today(simulation)
    made: list[StateChange] = [
        PurseChanged(delta_copper=-amount, reason=f"an offering to {_name(simulation, creed_id)}", counterparty=account),
        RiteObserved(creed=creed_id, rite="offering", day=day, place=here, held=S.hero_creed(simulation) == creed_id)]
    lines = [f"You make an offering of {say(world, amount)} to {_name(simulation, creed_id)}."]
    gift = _gift_penance(simulation, creed_id)
    if gift and amount >= int(gift.get("sum") or 0):
        made += Co.done_penance(gift, day)
        lines.append("Your penance is done, and you are forgiven.")
    return Done(made, lines, MINUTES["offering"])


def _service(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    del money
    here = _here(simulation)
    if W.creed_at(simulation, here) != creed_id:
        return _refused(f"A service of {_name(simulation, creed_id)} is held at one of its places.")
    now = _now(simulation)
    day = now // MINUTES_PER_DAY
    if not D.creed_day(simulation, creed_id, day):
        coming, name = D.next_service(simulation, creed_id, day + 1)
        ahead = coming - day if coming > day else 0
        return _refused(f"No service of {_name(simulation, creed_id)} is held today." + (
            f" The next is {'tomorrow' if ahead == 1 else f'in {ahead} days'}{f' ({name})' if name else ''}, from "
            f"{W.service_hours(simulation, creed_id)[0]}:00." if ahead else ""))
    start, end = W.service_hours(simulation, creed_id)
    if not start * 60 <= now % MINUTES_PER_DAY < end * 60:
        return _refused(f"The service is held from {start}:00 to {end}:00.")
    if not officiant_here(simulation, creed_id):
        return _refused("No one is here to lead a service.")
    if stranger := _only_knows(simulation, creed_id):
        return _refused(stranger)
    if S.hero_creed(simulation) != creed_id:
        return Done(lines=[f"You attend a service of {_name(simulation, creed_id)}."], minutes=MINUTES["service"])
    made: list[StateChange] = [RiteObserved(creed=creed_id, rite="service", day=day, place=here, held=True),
                               *Co.rite_effect(simulation, creed_id, now=now + MINUTES["service"])]
    return Done(made, [f"You keep a service of {_name(simulation, creed_id)}."], MINUTES["service"])


def _initiation(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    del money
    held = S.hero_creed(simulation)
    if held:
        return _refused(f"You hold {_name(simulation, held)}: renounce it first.")
    if not officiant_here(simulation, creed_id):
        return _refused(f"No one of {_name(simulation, creed_id)} is here to initiate you.")
    if stranger := _only_knows(simulation, creed_id):
        return _refused(stranger)
    return Done([CreedTaken(creed=creed_id, day=K.today(simulation))],
                [f"You are initiated into {_name(simulation, creed_id)}."], MINUTES["initiation"])


def _renounce(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    del money
    if S.hero_creed(simulation) != creed_id:
        return _refused(f"You do not hold {_name(simulation, creed_id)}.")
    day = K.today(simulation)
    made: list[StateChange] = []
    if _s(S.pilgrimage(simulation).get("creed")) == creed_id:
        made.append(PilgrimageEnded(creed=creed_id, how="renounced", day=day))
    if _s(S.penance(simulation).get("creed")) == creed_id:  # a creed left asks no penance of the one who left it
        made.append(PenanceLapsed(creed=creed_id, why="broken", day=day))
    made.append(CreedLeft(creed=creed_id, day=day))
    return Done(made, [f"You renounce {_name(simulation, creed_id)}."], MINUTES["renounce"])


def _may_confess(simulation: Mapping[str, Any], creed_id: str) -> str:
    """Why a confession to the creed cannot be made here now ("" when it can)."""
    if S.hero_creed(simulation) != creed_id:
        return f"Only one who holds {_name(simulation, creed_id)} confesses to it."
    if not officiant_here(simulation, creed_id):
        return f"No one of {_name(simulation, creed_id)} is here to hear you."
    if stranger := _only_knows(simulation, creed_id):
        return stranger
    if S.penance(simulation):
        return "You have a penance to do already."
    if not unforgiven(simulation, creed_id):
        return "You have nothing to confess that is not forgiven."
    if not asked_penance(simulation, creed_id):
        return "There is no penance they can ask of you now."
    return ""


def _confession(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    del money
    why = _may_confess(simulation, creed_id)
    if why:
        return _refused(why)
    asked = asked_penance(simulation, creed_id)
    label = f"Accept the penance of {_name(simulation, creed_id)}"
    return Done(lines=[f"You confess. The penance asked of you is {penance_words(simulation, asked)}."],
                minutes=MINUTES["confession"],
                cards=((label, "I accept the penance.", f"{PREFIX}penance:{creed_id}"),))


def _penance(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    del money
    why = _may_confess(simulation, creed_id)
    if why:
        return _refused(why)
    asked = {**asked_penance(simulation, creed_id), "through": _now(simulation)}
    made: list[StateChange] = [PenanceSet(penance=asked)]
    if asked["kind"] == "pilgrimage":
        made.append(PilgrimageBegun(creed=creed_id, destination=_s(asked.get("destination")), day=asked["set"],
                                    deadline=asked["deadline"], penance=True))
    return Done(made, [f"You accept your penance: {penance_words(simulation, asked)}."], MINUTES["penance"])


def _pilgrimage(simulation: Mapping[str, Any], creed_id: str, *, money: str = "") -> Done:
    del money
    if S.hero_creed(simulation) != creed_id:
        return _refused(f"Only one who holds {_name(simulation, creed_id)} goes on its pilgrimage.")
    if S.pilgrimage(simulation):
        return _refused("You are on a pilgrimage already.")
    destination = W.pilgrimage_place(simulation, creed_id)
    if not destination:
        return _refused(f"{_name(simulation, creed_id)} has no place of pilgrimage.")
    if _here(simulation) == destination:
        return _refused("You are at the place of pilgrimage already: a pilgrimage is the road to it.")
    day = K.today(simulation)
    return Done([PilgrimageBegun(creed=creed_id, destination=destination, day=day, deadline=day + PILGRIMAGE_DAYS)],
                [f"You set out on a pilgrimage of {_name(simulation, creed_id)}."], MINUTES["pilgrimage"])


__all__ = ["CREED_RITES", "MINUTES", "PREFIX", "Done", "act", "anathema_here", "asked_penance", "choices",
           "in_good_standing", "officiant_here", "penance_words", "unforgiven"]

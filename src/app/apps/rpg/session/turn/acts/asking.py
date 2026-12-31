"""What is asked of the hero's own company and of the game itself: the party, love and kin, orders, practice, a status.

Asking where one stands and giving an order are said by the game; the rest is told to the narrator."""
from __future__ import annotations

from dataclasses import replace

from app.apps.rpg.foundation.safe_values import safe_str as _s
from app.apps.rpg.rules.ability_use import known
from app.apps.rpg.rules.family import acts as kin_acts
from app.apps.rpg.rules.forecast import sky_now
from app.apps.rpg.rules.party import join, pairs, powers as party_powers, romance as R
from app.apps.rpg.rules.party.orders import can_use_now, POWER
from app.apps.rpg.rules.party.supplies import company_told
from app.apps.rpg.rules.player import requests
from app.apps.rpg.rules.player.progression import points_buy
from app.apps.rpg.rules.player.requests import RequestOutcome
from app.apps.rpg.session.turn.acts.known_of import known_of, nothing_done
from app.apps.rpg.session.turn.acts.play import Play
from app.apps.rpg.session.turn.acts.powers import used_out_of_fight
from app.apps.rpg.session.turn.companion_orders import ordered
from app.apps.rpg.session.turn.resolved import done_in, refuse, Resolution
from app.apps.rpg.session.turn.unplayed import takes_no_orders

# A member gone mid-fight would fight on unseen, their wounds never written.
AFTER_THE_FIGHT = "That can wait until the fight is over."


def practice(play: Play) -> Resolution:
    # "for two hours" is read as a quantity one time and as minutes the next
    hours = play.slots.quantity or -(-(play.slots.wait_minutes or 60) // 60)
    return _answered(play, requests.practise(play.simulation, play.planned.target_id, hours))


def status(play: Play) -> Resolution:
    if "known" in play.slots.status:  # "who is the innkeeper?", asked of no one: what the hero's journal has of them
        return _answered(play, RequestOutcome(lines=[line for asked in play.slots.topics for line in known_of(play.session, asked)]),
                         quiet=True)
    if said := nothing_done(play.session, play.slots.status):
        return _answered(play, RequestOutcome(lines=said), quiet=True)
    told = requests.status(play.simulation, play.slots.status, offers=play.slots.topics, buys=points_buy(play.session),
                           abilities=[_s(row.get("name")) for row in known(play.session)])
    if "children" in play.slots.status:  # kin are the family rules' to tell of, and those already ask the player's
        told = replace(told, lines=[*told.lines, *kin_acts.children_told(play.simulation, play.slots.topics)])
    if "weather" in play.slots.status:
        told = replace(told, lines=[*told.lines, *sky_now(play.simulation)])
    if "company" in play.slots.status:
        told = replace(told, lines=[*told.lines, *company_told(play.simulation), *kin_acts.raised_told(play.simulation)])
    return _answered(play, told, quiet=True)


def order(play: Play) -> Resolution:
    planned, session, slots = play.planned, play.session, play.slots
    given = ordered(session, planned)
    if given is None:
        return takes_no_orders(session, planned.target_id)
    power = slots.order.removeprefix(POWER) if slots.order.startswith(POWER) else ""
    if power and can_use_now(play.simulation, planned.target_id):  # with no fight on, at once (powers.md, 8)
        used = party_powers.use(session, planned.target_id, power, target=planned.second_target_id, turn_key=play.turn_key)
        return used_out_of_fight(session, used, play.turn_key)
    return _answered(play, given, quiet=True)


def party(play: Play) -> Resolution:
    if play.fighting:
        return refuse(play.session, [AFTER_THE_FIGHT])
    who, reason = play.planned.target_id, play.planned.reason
    if reason == "party_leave":
        return _answered(play, join.leave(play.simulation, who))
    if reason.startswith("ultimatum_"):
        return _answered(play, pairs.answer(play.simulation, who, refuse=reason == "ultimatum_refuse"))
    return _answered(play, join.join(play.simulation, who, revision=play.revision))


def romance(play: Play) -> Resolution:
    """Asking for more, or ending it (party.md, 10)."""
    if play.fighting:
        return refuse(play.session, [AFTER_THE_FIGHT])
    act = R.part if play.planned.reason == "romance_part" else R.ask
    return _answered(play, act(play.simulation, play.planned.target_id))


def kin(play: Play) -> Resolution:
    """A wedding, a marriage's end, a home, a child (family.md, 6 to 8)."""
    if play.fighting:
        return refuse(play.session, [AFTER_THE_FIGHT])
    return _answered(play, kin_acts.act(play.simulation, play.planned.target_id, play.planned.reason,
                                        second=play.planned.second_target_id))


def _answered(play: Play, asked: RequestOutcome, *, quiet: bool = False) -> Resolution:
    quiet = quiet or asked.refused
    return done_in(play.session, asked.minutes, asked.changes, asked.lines, refused=asked.refused,
                   needs=None if quiet else "standard_turn", told=not quiet)


__all__ = ["kin", "order", "party", "practice", "romance", "status"]

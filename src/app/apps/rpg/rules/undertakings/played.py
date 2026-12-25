"""The day itself, with the hero in it (docs/rpg/design/undertakings.md, section 11). Pure.

A window with the hero in it is opened at its start (``WindowOpened``) when the hero, taking part or lying in wait,
is at its place then (``window.settle``). It stays open to its end, and the hero's turns there are played while it is:
the act's minute is the turn that does it, else the end. Taking part but away at the start, the others wait to the
end; then a careful leader calls it off and a bolder one goes on without them, and the absence is a doubt either way.

The moves here go through ``moves.move`` with the others:

- **be there** (where and when known; not in it): the hero means to be there, and lies in wait if they are.
- **do it now** (taking part, at its place in its hours, its people there): the kind's own settling, at this turn's
  minute, with the hero among them.
- **stop them** (lying in wait, the window open, its people there): stopped in the act, nothing taken, and the hero
  has seen who; each of them holds it against the hero.
- **take your share** (there when it was done, the haul in its pot): the haul split among those who were there.
- **take the bag**: all of it, a theft from them; they know how much there was, and each holds it against the hero.

``expected_at`` is the next minute the hero **believes** something is on that they take part in or mean to be at,
from the facts they know and never from the real window: a false day stops a wait on the false day.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import PurseChanged, StateChange, UndertakingLearned, UndertakingSettled
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules import undertaking_figures as F
from app.apps.rpg.rules.undertakings.moves import Moved, _At, _name, _no, _place
from app.apps.rpg.foundation.state.undertakings_book import live

DAY = 1440
MOVES = ("be_there", "act", "stop", "take_share", "take_bag")
AFTER = ("take_share", "take_bag")  # made once it is done, while what it took is in its pot


def did(row: Mapping[str, Any], move: str) -> list[dict[str, Any]]:
    return [_d(one) for one in _l(_d(row.get("hero")).get("did")) if _s(_d(one).get("move")) == move]


def against_hero(row: Mapping[str, Any]) -> bool:
    """Aimed at the hero (revenge): nothing the hero can join, wait for or stop."""
    return _s(_d(row.get("aim")).get("against")) == "hero"


def role(row: Mapping[str, Any]) -> str:
    """The hero's part on the day: ``part`` (in it), ``in_wait`` (meaning to be there, and not in it), or ""."""
    part = _s(_d(row.get("hero")).get("part"))
    if part == "taking_part" and not against_hero(row):
        return "part"
    meant = did(row, "be_there")
    window = _d(row.get("window"))
    late = int(window.get("put_off") or 0) and meant and int(meant[-1].get("when") or 0) < int(window.get("from") or 0)
    return "in_wait" if meant and not late and part != "excluded" and not against_hero(row) else ""


def believed(simulation: Mapping[str, Any], undertaking_id: str) -> tuple[str, int | None]:
    """Where and when the hero believes it is: each fact's latest value, as the hero would tell it (the last told
    of two that disagree, as a false day told by one of them is)."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    where, when = "", None
    for row in known_facts(simulation, undertaking_id):
        if _s(row.get("fact")) == "where":
            where = _s(row.get("value"))
        elif _s(row.get("fact")) == "when" and _s(row.get("value")).isdigit():
            when = int(_s(row.get("value")))
    return where, when


def _seen_end(row: Mapping[str, Any]) -> bool:
    """The hero knows it is over: they were there for it, or ended it themselves (talked round, its need answered,
    stopped by their hand)."""
    cause = _d(_d(row.get("end")).get("cause"))
    return (any(did(row, move) for move in ("there", "act", "stop")) or "turned" in cause or "need_answered" in cause
            or _s(cause.get("stopped")) == "hero")


def expected_at(simulation: Mapping[str, Any], now: int) -> int | None:
    """The next minute after ``now`` at which the hero believes something is on that they are in or mean to be at.

    Belief alone decides it: a plan that has ended without the hero there (its real night passed while they waited
    for a false one) still holds them to the day they were told; only one they saw done or ended is over for them."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state.undertakings_book import ENDED
    from app.apps.rpg.rules.undertakings.finding import known

    rows = {_s(_d(row).get("id")): _d(row) for row in _l(_d(_sections.undertakings_of(simulation)).get(ENDED))}
    rows.update(live(simulation))
    found = []
    for undertaking_id in sorted(set(known(simulation)) & set(rows)):
        row = rows[undertaking_id]
        if _seen_end(row) or not role(row):
            continue
        _, when = believed(simulation, undertaking_id)
        if when is not None and when > now:
            found.append(when)
    return min(found) if found else None


def _present(at: _At, place: str) -> list[str]:
    """Its people who are at ``place`` now."""
    from app.apps.rpg.rules import routines

    where = routines.whereabouts(at.simulation, at.minute, since=at.minute)
    return [npc for npc in at.members if getattr(where.get(npc), "location_id", None) == place]


def _on(at: _At) -> tuple[dict[str, Any], str]:
    """Its window and place while it is on and the hero is there; ({}, why not) otherwise."""
    from app.apps.rpg.rules import routines

    window = _d(at.row.get("window"))
    if not window or at.row.get("end"):
        return {}, "There is nothing of it left to do."
    place = _s(window.get("at"))
    if routines.hero_location(at.simulation) != place:
        return {}, f"It is done at {_place(at, place)}."
    if not int(window.get("from") or 0) <= at.minute < int(window.get("to") or 0):
        return {}, "It isn't the time for it."
    if sorted(_present(at, place)) != sorted(at.members):
        return {}, "They aren't all here yet."
    return window, ""


DEEDS = {"burgle": "the break-in", "sabotage": "the spoiling of the goods", "rob": "the robbery"}


def outcome_line(changes: list[StateChange], at: _At) -> str:
    """What came of it, as the hero who did it with them saw it: what was done, where, by whom, to whom, and what was
    taken. "It is done: 25 credits in the bag" was told as a deal closed and the coin as the hero's already."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.undertakings.card import WHY_ENDED

    simulation, place = at.simulation, _place(at, _s(_d(at.row.get("window")).get("at")))
    settled = next((change for change in changes if isinstance(change, UndertakingSettled)), None)
    if settled is None:
        return "Nothing comes of it yet."
    deed = DEEDS.get(_s(at.row.get("kind")), "what you came for")
    act = next((_d(change.act) for change in changes if getattr(change, "type", "") == "other_act_committed"), {})
    names = [_name(simulation, npc) for npc in at.members]
    who = f"you and {', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else f"you and {''.join(names)}"
    if settled.result == "worked":
        taken, victim = int(act.get("coins") or 0), _s(act.get("victim"))
        whose = f" from {_name(simulation, victim)}'s strongbox" if victim else " from a strongbox"
        return (f"It is done, {deed} at {place}: {who} take {coins(taken, simulation)}{whose}. It has not been shared out yet."
                if taken else f"It is done, {deed} at {place}, by {who}.")
    why = next((WHY_ENDED[key] for key in WHY_ENDED if key in settled.cause and key not in ("act",)), "")
    return f"{deed[:1].upper()}{deed[1:]} at {place} goes wrong. {why}".strip()


# -- the moves ------------------------------------------------------------------------------------------------------

def be_there(at: _At) -> Moved:
    """Mean to be there on the day: where and when as the hero knows them. If they are, they lie in wait."""
    from app.apps.rpg.rules.undertakings.finding import when_words

    if at.part == "taking_part":
        return _no("You are in it: they expect you there.")
    if against_hero(at.row):
        return _no("It is aimed at you.")
    where, when = believed(at.simulation, at.undertaking_id)
    if not where or when is None:
        return _no("You don't know where and when it is.")
    if when + F.WINDOW_MINUTES <= at.minute:
        return _no("As far as you know, that time is past.")
    if any(_s(one.get("at")) == where and int(one.get("when") or 0) == when for one in did(at.row, "be_there")):
        return _no("You mean to be there already.")
    return Moved([at.hero("be_there", at_=where, when=when)],
                 [f"You mean to be at {_place(at, where)}, {when_words(when, at.minute)}."])


def act(at: _At) -> Moved:
    """Do it now, with them: settled by its kind at this turn's minute, the hero there."""
    from app.apps.rpg.rules.undertakings.choose import KINDS

    if at.part != "taking_part" or against_hero(at.row):
        return _no("You aren't in it.")
    window, why = _on(at)
    if not window:
        return _no(why)
    module = KINDS.get(_s(at.row.get("kind")))
    if module is None or not hasattr(module, "at_window"):
        return _no("There is nothing of it to do here.")
    changes = causes.stamped(module.at_window(at.simulation, at.row, at.minute, at.minute, hero="part"), causes.PLAN,
                             _s(at.row.get("id")))
    return Moved(changes, [outcome_line(changes, at)])


def stop(at: _At) -> Moved:
    """Step out and stop them: nothing taken, the hero has seen who, and each of them holds it against the hero."""
    from app.apps.rpg.rules.crime.others import stopped_by_hero
    from app.apps.rpg.rules.intrigue.quests import takes_for_another
    from app.apps.rpg.rules.undertakings.finding import lawless
    from app.apps.rpg.rules.undertakings.troubles import grudge

    if not lawless(at.row) or against_hero(at.row):
        return _no("There is nothing in it to stop.")
    window = _d(at.row.get("window"))
    if _s(_d(window.get("open")).get("how")) != "in_wait":
        return _no("You aren't lying in wait for it.")
    window, why = _on(at)
    if not window:
        return _no(why)
    place = _s(window.get("at"))
    act_id = f"act:{at.undertaking_id}"
    out: list[StateChange] = [
        *stopped_by_hero(at.simulation, act_id=act_id, undertaking=at.row, place=place, minute=at.minute,
                         since=at.minute),
        UndertakingSettled(undertaking_id=at.undertaking_id, result="failed",
                           cause={"act": act_id, "stopped": "hero"}, day=at.day),
        at.hero("stop", at_=place)]
    made = 0
    for npc in at.members:
        out.append(UndertakingLearned(undertaking_id=at.undertaking_id, fact="who", value=npc, how="seen", day=at.day))
        if takes_for_another(at.simulation, npc):  # somebody else stopped them, for all they know
            continue
        held = grudge(at.simulation, at.row, npc, why="stopped", day=at.day, key=at.undertaking_id, pending=made)
        made += len(held)
        out += held
    names = ", ".join(_name(at.simulation, npc) for npc in at.members)
    return Moved(out, [f"You step out, and {names} run with nothing."])


def _there(at: _At) -> dict[str, Any]:
    """What the hero saw taken, when they were there at the act."""
    return next(iter(did(at.row, "there")[-1:]), {})


def _pot(at: _At) -> tuple[str, int]:
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade

    pot = _s(at.row.get("pot"))
    book = market_trade.book_of(at.simulation)
    return pot, (_book.cash_of(book, pot) if pot and _book.part_of(book, pot) else 0)


def _taken(at: _At) -> Moved | None:
    """Why a share can't be had: not there, nothing taken, had already, or gone from the pot."""
    there = _there(at)
    if not there:
        return _no("You weren't there when it was done.")
    if not int(there.get("coins") or 0):
        return _no("There was nothing to share.")
    if did(at.row, "take_share") or did(at.row, "take_bag"):
        return _no("You have had your part of it.")
    if not _pot(at)[1]:
        return _no("There is nothing of it left.")
    return None


def _crime(at: _At, deed: dict[str, Any]) -> list[StateChange]:
    """Sharing the haul is an offence of its own when telling the watch cleared the rest (accomplice.py)."""
    from app.apps.rpg.rules.crime.others import acts
    from app.apps.rpg.rules.undertakings.accomplice import offence

    act_id = _s(_d(_d(at.row.get("end")).get("cause")).get("act"))
    return offence(at.simulation, at.row, act=acts(at.simulation).get(act_id) or {}, minute=at.minute,
                   extra=[{**deed, "day": at.day}])


def take_share(at: _At) -> Moved:
    """Their share, as agreed: what was taken split among those who were there, the hero counted."""
    from app.apps.rpg.rules.economy.trade import coins

    refused = _taken(at)
    if refused is not None:
        return refused
    pot, have = _pot(at)
    share = min(have, int(_there(at).get("coins") or 0) // (len(at.members) + 1))
    if share <= 0:
        return _no("There is nothing of it left.")
    deed = at.did("take_share", coins=share)
    return Moved([PurseChanged(delta_copper=share, reason="a haul shared", counterparty=pot),
                  at.hero("take_share", coins=share), *_crime(at, deed)],
                 [f"You take your share of what you took with {', '.join(_name(at.simulation, npc) for npc in at.members)}: "
                  f"{coins(share, at.simulation)}."])


def take_bag(at: _At) -> Moved:
    """All of it: a theft from them, and they know how much there was; each holds their part against the hero."""
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.undertakings.troubles import grudge

    refused = _taken(at)
    if refused is not None:
        return refused
    pot, have = _pot(at)
    deed = at.did("take_bag", coins=have)
    out: list[StateChange] = [PurseChanged(delta_copper=have, reason="a haul taken", counterparty=pot),
                              at.hero("take_bag", part="left", coins=have), *_crime(at, deed)]
    made = 0
    each = have // max(1, len(at.members))
    for npc in at.members:
        held = grudge(at.simulation, at.row, npc, why="took_bag", day=at.day, key=at.undertaking_id, amount=each,
                      pending=made)
        made += len(held)
        out += held
    return Moved(out, [f"You take the whole of it: {coins(have, at.simulation)}."])


def made(at: _At, name: str) -> Moved:
    if name == "be_there":
        return be_there(at)
    if name == "act":
        return act(at)
    if name == "stop":
        return stop(at)
    if name == "take_share":
        return take_share(at)
    return take_bag(at)


LABELS = {"be_there": ("Be there", "If they see you there, they will know."),
          "act": ("Do it now, with them", "If you are seen, the law will call you one of them."),
          "stop": ("Step out and stop them", "They will know it was you."),
          "take_share": ("Take your share", ""),
          "take_bag": ("Take the whole bag", "They know how much there was.")}


__all__ = ["AFTER", "LABELS", "MOVES", "act", "against_hero", "be_there", "believed", "did", "expected_at", "made", "outcome_line",
           "role", "stop", "take_bag", "take_share"]

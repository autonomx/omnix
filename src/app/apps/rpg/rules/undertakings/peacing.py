"""What the hero can do between two people at odds (docs/rpg/design/life-stories-next.md, section 4). Pure.

Four moves, for two of the world's people whose quarrel the hero knows of, or one of whom they know wants peace with
the other or to be forgiven by them:

- **speak for** one to the other, who is here: ready to talk where they trust the hero, else a refusal that costs;
- **bring the two together** at one of the next hours both have (``peace.hours``), the hero there too;
- **take a side**, once for each quarrel: one trusts the hero more, the other less, and the hero can't come between
  them for a month;
- **pass on** what one of them told the hero of the other, once for each telling: a step colder, and it may come out.

The last two end an attempt under way as failed. ``peace`` keeps what is done and says what comes of it.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.foundation.state.changes import StateChange
from app.apps.rpg.rules.undertakings import peace as P

SPEAK_FOR = "speak_for"
BRING = "bring_together"
SIDE = "take_side"
PASS_ON = "pass_on"
MOVES = (SPEAK_FOR, BRING, SIDE, PASS_ON)
IN_HAND = "in_hand"  # asked for an hour by the hero, they say a go-between is already at it


def _day(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.foundation.state import kinship as K

    return K.today(simulation)


def _names(simulation: Mapping[str, Any], *people: str) -> list[str]:
    from app.apps.rpg.rules.undertakings.finding import person_name

    return [person_name(simulation, npc) for npc in people]


def _sided_lately(row: Mapping[str, Any], day: int) -> bool:
    sided = _d(row.get("sided"))
    return bool(sided) and day - int(sided.get("day") or 0) < P.AGAIN


def _hour_words(simulation: Mapping[str, Any], meeting: Mapping[str, Any], now: int) -> str:
    from app.apps.rpg.rules.undertakings.finding import _place, when_words

    start = int(meeting.get("from") or 0)
    when = when_words(start, now)
    return f"{when} ({start % P.DAY // 60:02d}:{start % 60:02d}), at {_place(simulation, _s(meeting.get('at')))}"


def _knows_plan(simulation: Mapping[str, Any], undertaking_id: str) -> bool:
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return {"who", "what"} <= {_s(fact.get("fact")) for fact in known_facts(simulation, undertaking_id)}


# -- what can be done now ---------------------------------------------------------------------------------------------

def _speaking(simulation: Mapping[str, Any], pair: tuple[str, str], row: Mapping[str, Any], here: Collection[str],
              day: int) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.dialogue.disposition import trust_of

    if row.get("try") or day < int(row.get("again") or 0) or _sided_lately(row, day):
        return []
    out = []
    for listener, spoken_for in (pair, pair[::-1]):
        if listener in here and trust_of(simulation, spoken_for) >= 0:
            them, whom = _names(simulation, listener, spoken_for)
            out.append({"move": SPEAK_FOR, "target": listener, "person": listener, "who": spoken_for,
                        "label": f"Speak to {them} on {whom}'s behalf",
                        "cost": "If they won't hear it, they will trust you less."})
    return out


def _bringing(simulation: Mapping[str, Any], row: Mapping[str, Any], here: Collection[str]) -> list[dict[str, Any]]:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.figures import MOVE_MINUTES
    from app.apps.rpg.rules.undertakings.kinds.talk import leader

    attempt = P.as_of(simulation, row, _day(simulation))
    one, other = _s(attempt.get("for")), _s(attempt.get("to"))
    if not attempt or attempt.get("meeting") or not here & {one, other}:
        return []
    whom, them = _names(simulation, one, other)
    if attempt.get("held"):
        plan = P.plan_of(simulation, one, other)
        asked = leader(plan)
        if asked not in here or _knows_plan(simulation, _s(plan.get("id"))):
            return []
        with_ = them if asked == one else whom
        return [{"move": BRING, "target": IN_HAND, "person": asked, "who": one,
                 "label": f"Ask {_names(simulation, asked)[0]} for an hour with {with_}"}]
    now = routines.clock(simulation)
    person = other if other in here else one
    return [{"move": BRING, "target": str(meeting["from"]), "person": person, "who": one, "meeting": meeting,
             "label": f"Bring {whom} and {them} together {_hour_words(simulation, meeting, now)}",
             "cost": "You have to be there."}
            for meeting in P.hours(simulation, one, other, after=now + MOVE_MINUTES[BRING],
                                   last_day=int(attempt.get("until") or 0))]


def _siding(simulation: Mapping[str, Any], pair: tuple[str, str], row: Mapping[str, Any], here: Collection[str]
            ) -> list[dict[str, Any]]:
    taken, open_now = set(_l(_d(row.get("sided")).get("over"))), P.quarrels(simulation, *pair)
    if set(open_now) <= taken if open_now else bool(taken):
        return []
    out = []
    for with_, against in (pair, pair[::-1]):
        if with_ in here:
            them, whom = _names(simulation, with_, against)
            out.append({"move": SIDE, "target": with_, "person": with_, "who": with_, "against": against,
                        "label": f"Take {them}'s side against {whom}",
                        "cost": f"{whom} will trust you less, and you can't make peace between them for a month."})
    return out


def _told_by(simulation: Mapping[str, Any], speaker: str, of: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """What ``speaker`` told the hero of their quarrel with ``of``, not passed on yet; or {}."""
    from app.apps.rpg.rules.social.telling import heard_by

    theirs = {B.key(speaker, of), *P.quarrels(simulation, speaker, of)}
    return next((heard for heard in heard_by(simulation, B.HERO)
                 if _s(heard.get("from")) == speaker and not heard.get("overheard") and _s(heard.get("about")) in theirs
                 and _s(heard.get("what")) in ("quarrel", "fallen_out")
                 and P.telling_id(heard) not in _l(row.get("passed"))), {})


def _passing(simulation: Mapping[str, Any], pair: tuple[str, str], row: Mapping[str, Any], here: Collection[str],
             day: int) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.social import ties

    out = []
    for listener, speaker in (pair, pair[::-1]):
        if listener not in here or row.get("said") or not _told_by(simulation, speaker, listener, row):
            continue
        if ties.moved(simulation, listener, speaker, -1, "words_passed_on", day):
            them, whom = _names(simulation, listener, speaker)
            out.append({"move": PASS_ON, "target": listener, "person": listener, "who": speaker,
                        "label": f"Tell {them} what {whom} says of them",
                        "cost": f"It will set them further apart, and {whom} may come to know."})
    return out


def offers(simulation: Mapping[str, Any], *, here: Collection[str] | None = None) -> list[dict[str, Any]]:
    """What the hero could do now between two people at odds they know of: ``person`` is whom they would speak to."""
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.undertakings.giving import _here

    pairs = P.known_pairs(simulation)
    if not pairs:
        return []
    here = {npc for npc in (_here(simulation) if here is None else here) if not only_knows(simulation, npc)}
    kept, day, out = P.rows(simulation), _day(simulation), []
    for name, pair in pairs.items():
        if not here & set(pair) or name not in kept and len(kept) >= B.PEACE_MOST:
            continue
        row, standing = kept.get(name) or {}, P.stands(simulation, *pair)
        out += [{**offer, "trouble": P.pair_id(*pair), "wishes": standing}
                for offer in (*_speaking(simulation, pair, row, here, day), *_bringing(simulation, row, here),
                              *_siding(simulation, pair, row, here), *_passing(simulation, pair, row, here, day))]
    return out


# -- how an attempt stands, on the cards of the two -------------------------------------------------------------------

def _days(count: int) -> str:
    return "one day" if count == 1 else f"{count} days"


def _note(simulation: Mapping[str, Any], pair: tuple[str, str], row: Mapping[str, Any], day: int) -> str:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.kinds.talk import leader

    attempt, sided = P.as_of(simulation, row, day), _d(row.get("sided"))
    if attempt:
        whom, them = _names(simulation, _s(attempt.get("for")), _s(attempt.get("to")))
        if attempt.get("meeting"):
            when = _hour_words(simulation, _d(attempt["meeting"]), routines.clock(simulation))
            return f"You are bringing {whom} and {them} together {when}. Be there."
        if attempt.get("held"):
            plan = P.plan_of(simulation, *pair)
            asked = _names(simulation, leader(plan))[0]
            if _knows_plan(simulation, _s(plan.get("id"))):
                return f"Somebody else is making peace between {whom} and {them}. Your days wait until that is done."
            return f"{them} is ready to talk with {whom}. {asked} has to agree to the hour: ask them."
        left = int(attempt.get("until") or 0) - day
        return (f"{them} is ready to talk with {whom}. "
                + (f"You have {_days(left)} to name an hour." if left > 0 else "Today is the last day to name an hour."))
    if _sided_lately(row, day):
        whom = _names(simulation, _s(sided.get("with")))[0]
        return (f"You took {whom}'s side. You can't come between the two for "
                f"{_days(int(sided.get('day') or 0) + P.AGAIN - day)} yet.")
    if day < int(row.get("again") or 0):
        return f"Peace didn't come of it. You can try again in {_days(int(row.get('again') or 0) - day)}."
    return ""


def notes(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """For each of two people at odds the hero has come between, how that stands."""
    kept = P.rows(simulation)
    if not kept:
        return {}
    day, out = _day(simulation), {}
    for name, pair in P.known_pairs(simulation).items():
        text = _note(simulation, pair, kept.get(name) or {}, day)
        for npc in pair if text else ():
            out.setdefault(npc, []).append(text)
    return out


# -- the moves --------------------------------------------------------------------------------------------------------

def _broken(simulation: Mapping[str, Any], pair: tuple[str, str], day: int) -> list[StateChange]:
    """The hero's own doing ends the attempt they had begun."""
    return [P.failed(simulation, *pair, "broken", day)] if P.trying(simulation, *pair) else []


def _tells_in_hand(simulation: Mapping[str, Any], plan: Mapping[str, Any], teller: str, day: int
                   ) -> tuple[list[StateChange], str]:
    """Whoever asked for a go-between says that it is in hand, and whose hands."""
    from app.apps.rpg.rules.undertakings.finding import facts_of, known_facts, learned

    uid = _s(plan.get("id"))
    knows = {(_s(fact.get("fact")), _s(fact.get("value"))) for fact in known_facts(simulation, uid)}
    facts = facts_of(simulation, plan)
    told = [learned(uid, fact, value, "told", source=teller, day=day) for fact in ("who", "what")
            for value in facts.get(fact, [])[:1] if (fact, value) not in knows]
    whom, between = _names(simulation, teller, _s(_d(plan.get("aim")).get("between")))
    return told, f"{whom} says it is in hand: they have asked {between} to come between the two."


def _speak_for(simulation: Mapping[str, Any], listener: str, spoken_for: str, day: int) -> Any:
    from app.apps.rpg.rules.aspirations.nature import settlement_of
    from app.apps.rpg.rules.dialogue.disposition import trust_of
    from app.apps.rpg.rules.undertakings.kinds.talk import leader
    from app.apps.rpg.rules.undertakings.moves import Moved, _no

    them, whom = _names(simulation, listener, spoken_for)
    row = P.row_of(simulation, listener, spoken_for)
    plan = P.plan_of(simulation, listener, spoken_for)
    told, said = _tells_in_hand(simulation, plan, listener, day) if plan and leader(plan) == listener else ([], "")
    lines = [said] if said else []
    if trust_of(simulation, listener) < 0:
        refused = P.moved(simulation, spoken_for, listener, "refused", day, {**row, "again": day + P.AGAIN})
        return Moved([*told, refused, P.regard(simulation, listener, -P.TRUST, "peace_refused")],
                     [*lines, f"{them} won't hear it from you."])
    if not plan and not P.hours(simulation, spoken_for, listener, after=(day + 1) * P.DAY, last_day=day + P.DAYS, most=1):
        return _no(f"{them} would talk with {whom}, but no hour this week would do for both of them.")
    attempt = {"for": spoken_for, "to": listener, "from": day, "until": day + P.DAYS,
               "homes": {npc: settlement_of(simulation, npc) for npc in sorted((listener, spoken_for))},
               "over": P.stands(simulation, listener, spoken_for),
               **({"held": _s(plan.get("id")), "since": day} if plan else {})}
    ready = P.moved(simulation, spoken_for, listener, "ready", day, {**P.without(row, "again"), "try": attempt})
    then = "Your days wait until that is done." if said else "Name an hour for the two within the week."
    return Moved([*told, ready], [*lines, f"{them} is ready to talk with {whom}. {then}"])


def _bring(simulation: Mapping[str, Any], pair: tuple[str, str], offer: Mapping[str, Any], day: int) -> Any:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.moves import Moved

    row = P.row_of(simulation, *pair)
    attempt = P.as_of(simulation, row, day)
    one, other = _s(attempt.get("for")), _s(attempt.get("to"))
    if offer["target"] == IN_HAND:
        told, said = _tells_in_hand(simulation, P.plan_of(simulation, one, other), offer["person"], day)
        return Moved(told, [f"{said} Your days wait until that is done."])
    meeting = dict(offer["meeting"])
    named = P.moved(simulation, one, other, "named", day, {**row, "try": {**attempt, "meeting": meeting}})
    whom, them = _names(simulation, one, other)
    return Moved([named], [f"{whom} and {them} will meet "
                           f"{_hour_words(simulation, meeting, routines.clock(simulation))}, for an hour. "
                           "They count on you to be there."])


def _take_side(simulation: Mapping[str, Any], pair: tuple[str, str], with_: str, against: str, day: int) -> Any:
    from app.apps.rpg.rules.undertakings.moves import Moved

    row = P.row_of(simulation, *pair)
    over = [*_l(_d(row.get("sided")).get("over")), *(P.quarrels(simulation, *pair) or ["pair"])]
    broken = _broken(simulation, pair, day)
    kept = dict(broken[0].row) if broken else row
    sided = P.moved(simulation, with_, against, "sided", day,
                    {**kept, "sided": {"day": day, "with": with_, "over": sorted(set(over))}})
    them, whom = _names(simulation, with_, against)
    return Moved([*broken, sided, P.regard(simulation, with_, P.TRUST, "side_taken"),
                  P.regard(simulation, against, -P.TRUST, "side_taken_against")],
                 [f"You take {them}'s side. {whom} will hear of it."])


def _pass_on(simulation: Mapping[str, Any], pair: tuple[str, str], listener: str, speaker: str, day: int) -> Any:
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings.moves import Moved

    row = P.row_of(simulation, *pair)
    told = P.telling_id(_told_by(simulation, speaker, listener, row))
    broken = _broken(simulation, pair, day)
    kept = dict(broken[0].row) if broken else row
    passed = P.moved(simulation, speaker, listener, "passed", day,
                     {**kept, "passed": [*_l(kept.get("passed")), told], "said": {"by": speaker, "to": listener, "day": day}})
    them, whom = _names(simulation, listener, speaker)
    return Moved([*broken, passed, *ties.moved(simulation, listener, speaker, -1, "words_passed_on", day)],
                 [f"You tell {them} what {whom} said of them. They take it badly."])


def move(simulation: Mapping[str, Any], name: str, *, trouble_id: str, target: str = "", turn_key: str = "") -> Any:
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.undertakings.giving import _here
    from app.apps.rpg.rules.undertakings.moves import _no

    here = _here(simulation)
    offer = next((row for row in offers(simulation, here=here)
                  if (row["move"], row["trouble"], row["target"]) == (name, trouble_id, target)), None)
    if offer is None:
        stranger = only_knows(simulation, target) if target in here else ""
        return _no(stranger or "That cannot be done now.")
    day, person, who = _day(simulation), offer["person"], offer["who"]
    if name == SPEAK_FOR:
        return _speak_for(simulation, person, who, day)
    if name == BRING:
        attempt = next(row["try"] for row in P.rows(simulation).values()
                       if row.get("try") and P.pair_id(*row["pair"]) == trouble_id)
        return _bring(simulation, (_s(attempt["for"]), _s(attempt["to"])), offer, day)
    if name == SIDE:
        return _take_side(simulation, (person, offer["against"]), person, offer["against"], day)
    return _pass_on(simulation, (person, who), person, who, day)


__all__ = ["BRING", "IN_HAND", "MOVES", "PASS_ON", "SIDE", "SPEAK_FOR", "move", "notes", "offers"]

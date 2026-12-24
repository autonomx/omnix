"""The Journal's cards under *What people are up to* (docs/rpg/design/undertakings.md, sections 8 and 12). Pure.

A card is made only of what the hero knows (``undertakings.known``), never of the undertaking itself: its title gives
nothing away ("Something Orik is up to" until ``what`` is known), each fact says how and from whom it came and whether
it stands (heard, confirmed, contradicted), and when it is over the card says how it ended and why, in plain words.
It says the hero's part in it, the sign that a member has been asking about them (section 10's rule of warning), and
the moves the hero can make on it now, each with what it costs or risks (``moves.offers``). A false day looks like any
other: nothing on it says which a member gave to see what happens.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import undertakings_book as book

ENDED = {"worked": "It was done.", "failed": "It went wrong for them.", "dropped": "It came to nothing.",
         "stopped": "It was stopped.", "partly": "Some of it was done."}
WHY_ENDED = {"stopped": "You stopped them in the act.", "hero_absent": "You weren't there, and they gave it up.",
             "cooled": "Their anger cooled.", "told": "They have told people you broke faith with them.",
             "watch": "The watch was waiting for them.", "warned": "It was seen to before they came.",
             "spoiled": "Something they counted on was spoiled.", "empty": "Someone had been there first.",
             "need_answered": "What it was for was seen to.", "turned": "One of them wanted no more of it.",
             "no_longer_needed": "It wasn't needed any more.",
             "doubt": "They called it off.", "missed": "One of them couldn't be there.", "setting": "They gave it up.",
             "act": "They tried it.", "petitioned": "They took it to those who govern.",
             "robbed": "They set upon a caravan on the road.", "fended_off": "The caravan's people drove them off.",
             "gone": "The caravan was gone by.", "moved": "They moved away.", "sold": "They sold the goods, and nobody asked where from.",
             "no_buyer": "Nobody would buy.", "smuggled": "They got the goods past the post and sold them.",
             "seized": "The customs men found the goods and took them.", "no_way": "There was no way through.", "stayed": "They stayed after all.",
             "waiting": "Others had already taken it to those who govern.", "lapsed": "Time passed it by.", "paid": "The debt was paid.",
             "forgiven": "The debt was let go.", "quarrel": "Asking for it ended in a quarrel.",
             "settled_life": "Their place in things didn't allow it.",
             "more_time": "They were given more time.", "mended": "The quarrel was made up.",
             "worse": "It only made things worse between them.", "raised": "The sum was raised.",
             "taken_on": "They were taken on.", "turned_away": "They were turned away.",
             "agreed": "A teacher agreed.", "refused": "The teacher said no.", "helped": "The need was seen to.",
             "not_enough": "What could be spared wasn't enough.", "settled_before": "It was settled before.",
             "found": "They found out where they were.", "too_late": "It was too late.",
             "given_up": "Nobody could tell them.", "known": "They found out who did it.",
             "no_one_knew": "Nobody could say who did it.",
             "reported": "The one they leaned on went to the watch.", "warmer": "They grew fonder of each other.",
             "hurt": "It went badly between them."}
TOLD_MOST = 4  # undertakings told of at once, when the hero asks what they have found out
PART = {"invited": "They have asked you in.", "taking_part": "You are in it.", "excluded": "They have shut you out.",
        "left": "You left it."}
IN_HAND = {"invited": "asked in, not in it yet", "taking_part": "in it with them", "excluded": "shut out of it",
           "left": "left it"}  # the hero's part, as the reading of a typed line is told it


def _ended(simulation: Mapping[str, Any], undertaking_id: str) -> dict[str, Any]:
    part = _d(_sections.undertakings_of(simulation))
    row = _d(_d(part.get(book.LIVE)).get(undertaking_id))
    if row.get("end"):
        return _d(row.get("end"))
    old = next((_d(old) for old in _l(part.get(book.ENDED)) if _s(_d(old).get("id")) == undertaking_id), {})
    return _d(old.get("end")) if old else {}


def title_of(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    """What the hero calls it, of what they know: "Veda Hollin: a stall of their own"."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.finding import person_name, words

    facts = [_d(fact) for fact in _l(row.get("facts"))]
    who = next((_s(fact.get("value")) for fact in facts if _s(fact.get("fact")) == "who"), "")
    what = next((_s(fact.get("value")) for fact in facts if _s(fact.get("fact")) == "what"), "")
    first = person_name(simulation, who) if who else "someone"
    if not what:
        return f"Something {first} is up to"
    return f"{first[:1].upper()}{first[1:]}: {words(simulation, 'what', what, now=routines.clock(simulation))}"


def in_hand_told(simulation: Mapping[str, Any], npc_id: str) -> str:
    """What this person has in hand that the hero has found out, for their own mouth: someone the hero saw at it no
    longer says there is no such thing. Only what the hero knows of it, so nothing is let slip."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.finding import known, lawless, live, words

    now, lines = routines.clock(simulation), []
    for undertaking_id, row in known(simulation).items():
        facts = {_s(_d(fact).get("fact")): _s(_d(fact).get("value")) for fact in _l(row.get("facts"))
                 if _s(_d(fact).get("fact")) != "who" and _s(_d(fact).get("state")) != "contradicted"}
        who = {_s(_d(fact).get("value")) for fact in _l(row.get("facts")) if _s(_d(fact).get("fact")) == "who"}
        made = _d(live(simulation).get(undertaking_id))
        if npc_id not in who or not facts.get("what") or not made or made.get("end"):
            continue
        what = ", ".join(words(simulation, fact, facts[fact], now=now) for fact in ("what", "where", "when")
                         if facts.get(fact))
        part = _s(_d(made.get("hero")).get("part"))
        if part == "taking_part":
            lines.append(f"{what}: the hero is in it with them, and they speak of it to the hero"
                         + (", low, where others might hear" if lawless(made) else ""))
        elif lawless(made):
            lines.append(f"{what}: they keep it to themself and never bring it up; if the hero speaks of it they are put "
                         "out that it is known and admit to nothing")
        else:
            lines.append(f"{what}: it is no secret; if the hero speaks of it they say it is so")
    return "; ".join(lines)


def card(simulation: Mapping[str, Any], undertaking_id: str, row: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.finding import FROM, person_name, words

    now = routines.clock(simulation)
    facts = [_d(fact) for fact in _l(row.get("facts"))]
    who = [_s(fact.get("value")) for fact in facts if _s(fact.get("fact")) == "who"]
    title = title_of(simulation, row)
    shown = []
    for fact in facts:
        kind, source = _s(fact.get("fact")), _s(fact.get("source"))
        heard = FROM.get(_s(fact.get("how")), "heard")
        shown.append({"fact": kind, "text": words(simulation, kind, _s(fact.get("value")), now=now),
                      "from": f"{heard} from {person_name(simulation, source)}" if source else heard,
                      "state": _s(fact.get("state")) or "heard", "day": int(fact.get("day") or 0)})
    due = next((words(simulation, "when", _s(fact.get("value")), now=now) for fact in facts
                if _s(fact.get("fact")) == "when" and _s(fact.get("state")) != "contradicted"), "")
    end = _ended(simulation, undertaking_id)
    over = {}
    if end:
        cause = next((key for key in WHY_ENDED if key in _d(end.get("cause"))), "")
        why = WHY_ENDED.get(cause, "")
        if cause == "missed" and _d(end.get("cause"))["missed"] == "hero":
            why = "You were there, and they never found their moment."
        over = {"result": ENDED.get(_s(end.get("result")), "It is over."), "why": why}
    from app.apps.rpg.rules.undertakings.doubts import asking
    from app.apps.rpg.rules.undertakings.moves import offers

    live = _d(_d(_d(_sections.undertakings_of(simulation)).get(book.LIVE)).get(undertaking_id))
    part = _s(_d(live.get("hero")).get("part"))
    signs = [f"{person_name(simulation, npc)} has been asking about you." for npc in asking(live)]
    return {"id": undertaking_id, "title": title, "people": [{"id": npc, "name": person_name(simulation, npc)} for npc in who],
            "facts": shown, "due": "" if over else due, "since": int(row.get("since") or 0), "over": over,
            **({"part": PART[part]} if part in PART else {}), **({"signs": signs} if signs else {}),
            **({"moves": offers(simulation, undertaking_id)} if live else {})}


def cards(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every card, those under way first, then the newest."""
    from app.apps.rpg.rules.undertakings.finding import known

    made = [card(simulation, key, row) for key, row in known(simulation).items()]
    return sorted(made, key=lambda one: (bool(one["over"]), -one["since"], one["id"]))


def told(simulation: Mapping[str, Any]) -> list[str]:
    """What the hero has found out of what others are up to, in the cards' words, when they ask it of no one: each
    thing known and how, and what they could do about it here."""
    lines = []
    for one in cards(simulation)[:TOLD_MOST]:
        people = [person["name"] for person in one["people"]]
        facts = [f"{fact['text']} ({fact['from']})" for fact in one["facts"] if fact["fact"] not in ("who", "what")]
        lines.append(f"{one['title']}." + (f" About it: {' and '.join(people)}." if people else "")
                     + (f" What you know besides: {'; '.join(facts)}." if facts else ""))
        if one["over"]:
            lines.append(" ".join(part for part in (one["over"]["result"], one["over"]["why"]) if part))
        if moves := [move["label"] for move in one.get("moves") or ()]:
            lines.append(f"Here you could: {'; '.join(moves)}.")
    return lines or ["You have found out nothing of what others are up to."]


def in_hand(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What is under way as the hero knows it, for the reading of a typed line: who, the facts the card has, and the
    hero's own part in it. The moves of the scene speak of "it"; this is what "it" is (section 9)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.finding import known, live, person_name, words

    now, there, rows = routines.clock(simulation), live(simulation), []
    for undertaking_id, row in sorted(known(simulation).items()):
        if undertaking_id not in there or there[undertaking_id].get("end"):
            continue
        facts = [_d(fact) for fact in _l(row.get("facts")) if _s(_d(fact).get("state")) != "contradicted"]
        part = _s(_d(there[undertaking_id].get("hero")).get("part"))
        rows.append({"who": [person_name(simulation, _s(fact.get("value"))) for fact in facts
                             if _s(fact.get("fact")) == "who"],
                     **{_s(fact.get("fact")): words(simulation, _s(fact.get("fact")), _s(fact.get("value")), now=now)
                        for fact in facts if _s(fact.get("fact")) in ("what", "where", "when")},
                     "hero": IN_HAND.get(part, "not in it")})
    return rows


__all__ = ["cards", "in_hand", "in_hand_told", "title_of", "told"]

"""A person spoken with tells the hero their own trouble, and later that it is behind them
(docs/rpg/design/life-stories.md, section 4, *How the hero learns*). Pure.

Until this rule the hero heard of a trouble only through somebody's plan, or by overhearing two people indoors who
trust each other: nobody ever told the hero of their own. ``confided`` is a consequence step, after the talk.

- **Who tells:** anyone the hero has just spoken with, companion or not, followed or not, and never a child. They hold
  nothing against the hero (their trust isn't below 0). Nobody who takes the hero for somebody else: it waits until
  they know who they speak with (stealth-and-intrigue.md, section 7).
- **What:** one thing a person each time. Their own open trouble that the hero doesn't know of, unless it is about the
  hero: as an author's ``shares`` says, else to a hero they trust (20 or more, as for what they want from life) or to
  anyone from a candour of 4. Never one an author has them keep, or tell for a price.
- **That it is over:** of a trouble the hero knew of, and it needs no trust: they told it, or it was talked of. What it
  left them with, another debt or being short for having paid, is told in the same breath, if they would tell that.
  **A quarrel** is over for the two at once: either of them tells it, with whoever made the peace between them, and
  the hero has it from then on that nothing stands there. Peace the hero made themselves needs no telling.

- **How what they want goes on:** when there is nothing of that to tell, the newest step of a wish the hero knows of
  (``confiding_wish.goes_on``).

What is told is kept as anything private the hero hears is (``rules/social/telling.py``), so every reader of what the
hero has heard has it. That it is over is a row of its own, ``over``, in place of the trouble's, gone the next day.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.foundation.state.changes import DialogueExchanged, PrivateHeard, StateChange
from app.apps.rpg.rules.intrigue.reading import Reading
from app.apps.rpg.foundation.state import causes_book as causes
from app.apps.rpg.rules.social import telling
from app.apps.rpg.rules.undertakings import troubles as T
from app.apps.rpg.rules.undertakings.confiding_wish import goes_on
from app.apps.rpg.foundation.state.bond import own_trust as trust_of
from app.apps.rpg.foundation.state.social_book import heard_by

DAY = 1440
TRUSTED = 20
OPEN = {"short": "they are short of coin", "owes": "they owe money", "wants_out": "they want out of their work",
        "wronged": "someone has done them wrong", "missing": "someone of theirs is missing",
        "quarrel": "they have fallen out with someone"}
OVER = {("owes", "forgiven"): "what they owed has been forgiven", ("owes", "lapsed"): "nobody asks for the money now",
        "owes": "what they owed is paid", ("short", "lapsed"): "they no longer need the coin",
        "short": "they have the coin they needed", ("wants_out", "lapsed"): "they have made their peace with their work",
        "wants_out": "they are out of the work they wanted to leave",
        ("wronged", "lapsed"): "they have let go of the wrong done to them", "wronged": "that wrong has been answered"}

ROAD_OPEN = "trade is on the roads again, and they are no longer short"


def opens_up(simulation: Mapping[str, Any], npc_id: str, trouble: Mapping[str, Any]) -> bool:
    """Whether they would tell the hero of this trouble of theirs."""
    trust = trust_of(simulation, npc_id)
    need = telling.shares(simulation, trouble, npc_id)
    return trust >= 0 and _s(trouble.get("about")) != B.HERO and (need == 1 or need == 2 and trust >= TRUSTED)


def _over(simulation: Mapping[str, Any], npc_id: str, day: int) -> tuple[list[StateChange], str]:
    record = T.troubles(simulation)
    heard = heard_by(simulation, B.HERO)
    for row in heard:
        pair = telling.quarrel_of(simulation, row)
        if pair and npc_id in pair.split("|") and "name" in _l(row.get("knows")) and (
                text := _made_up(simulation, npc_id, T.made_up(simulation, pair))):
            rows = [_s(one.get("id")) for one in heard if telling.quarrel_of(simulation, one) == pair]
            return _told_over(npc_id, _s(T.made_up(simulation, pair).get("id")), rows, day), text
        trouble = _d(record.get(_s(row.get("about"))))
        kind, how = _s(trouble.get("kind")), _s(_d(trouble.get("settled")).get("how"))
        text = OVER.get((kind, how)) or OVER.get(kind, "")
        if _s(_d(_d(trouble.get("settled")).get("cause")).get("kind")) == causes.ROAD:
            text = ROAD_OPEN
        if _s(trouble.get("who")) != npc_id or _s(trouble.get("state")) == "open" or _s(row.get("what")) != kind or not text:
            continue
        return _told_over(npc_id, _s(trouble.get("id")), [_s(row.get("id"))], day), text
    return [], ""


def _told_over(npc_id: str, about: str, dropped: list[str], day: int) -> list[StateChange]:
    return [PrivateHeard(npc_id=B.HERO, day=day, dropped=dropped,
                         heard={"id": f"heard:{about}:over", "about": about, "what": telling.OVER, "subject": npc_id,
                                "sure": "told", "from": npc_id, "first": npc_id, "knows": ["name"], "day": day})]


def _made_up(simulation: Mapping[str, Any], npc_id: str, quarrel: Mapping[str, Any]) -> str:
    """How they say that a quarrel of theirs is over, and who made the peace; '' for none, and for the hero's own."""
    from app.apps.rpg.rules.life_stories.events import undertaking_of
    from app.apps.rpg.rules.undertakings.finding import person_name

    ended = _d(quarrel.get("settled"))
    cause = _d(ended.get("cause"))
    if not quarrel or cause.get("kind") == causes.PEACE:
        return ""
    who, about = _s(quarrel.get("who")), _s(quarrel.get("about"))
    other = person_name(simulation, about if who == npc_id else who)
    if ended.get("how") == "lapsed":
        return f"nothing more is said of the quarrel with {other}"
    by = _s(_d(undertaking_of(simulation, _s(cause.get("id"))).get("aim")).get("between")) \
        if cause.get("kind") == causes.PLAN else ""
    if by and by != B.HERO:
        return f"they and {other} have made it up, and {person_name(simulation, by)} made the peace between them"
    alone = " between themselves" if cause.get("kind") == causes.MEETING else ""
    return f"they and {other} have made it up{alone}"


def _trouble(simulation: Mapping[str, Any], npc_id: str, day: int, key: str, after: str = ""
             ) -> tuple[list[StateChange], str]:
    """One open trouble of theirs that the hero doesn't know of; ``after`` for one that this other trouble left."""
    from app.apps.rpg.rules.life_stories.bearing import came_of
    from app.apps.rpg.rules.undertakings.need import known

    knows, roads = known(simulation), telling.roads(simulation)
    said = {_s(row.get("about")) for row in heard_by(simulation, B.HERO)}
    for trouble in T.open_of(simulation, npc_id):
        about, kind = _s(trouble.get("id")), _s(trouble.get("kind"))
        if after and after not in came_of(trouble, simulation):
            continue
        # one known only by what a plan of theirs is for still has the road behind it to tell of
        if about in knows and (about in said or about not in roads) or kind not in OPEN or not opens_up(simulation, npc_id, trouble):
            continue
        item = {"about": about, "what": kind, "subject": npc_id, "knows": ["name"], "sure": "saw", "own": True}
        made = telling.heard(simulation, npc_id, B.HERO, item, day, key)
        if made:
            why = telling.ROAD_BEHIND if kind == "short" and about in roads else ""
            return made, f"{OPEN[kind]}{why}"
    return [], ""


def confided(simulation: Mapping[str, Any], applied: Sequence[StateChange],
             whom: Reading | None = None) -> tuple[list[StateChange], list[str]]:
    """What those the hero has just spoken with tell of themselves: (what the hero comes to know, the lines). ``whom``
    is the turn's reading of whom each took the hero for."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.intrigue.quests import takes_for_another
    from app.apps.rpg.rules.undertakings.finding import person_name

    spoken = sorted({change.npc_id for change in applied if isinstance(change, DialogueExchanged)})
    if not spoken:
        return [], []
    day = routines.clock(simulation) // DAY
    minors = K.minors(simulation)
    out: list[StateChange] = []
    lines: list[str] = []
    for npc in spoken:
        if npc in minors or not K.is_person(simulation, npc) or takes_for_another(simulation, npc, whom):
            continue
        made, text = _over(simulation, npc, day)
        if made:
            left, more = _trouble(simulation, npc, day, f"{npc}:{day}", after=_s(made[0].heard.get("about")))
            made, text = [*made, *left], f"{text}, but {more} now" if left else text
        else:
            made, text = _trouble(simulation, npc, day, f"{npc}:{day}")
        if not made:
            made, text = goes_on(simulation, npc, day)
        if made:
            out += [*show_first(simulation, npc, whom), *made]
            lines.append(f"{person_name(simulation, npc)} tells you how things stand: {text}.")
    return out, lines


__all__ = ["OPEN", "OVER", "TRUSTED", "confided", "opens_up"]

"""``revenge``: a wrong answered (docs/rpg/design/undertakings.md, sections 5, 10 and 11). Pure.

It answers ``wronged`` by a named person: so far only the hero names one (a threat, the bag taken, stopped in the act;
``troubles.grudge``), so so far it is always against the hero. It **is fit for someone** hot-tempered enough
(``REVENGE_FIT_TEMPER``), or greedy and careless, who isn't for mercy. It begins **without waiting** out the rest after
the undertaking it came from, and without the day's roll for a start, under the same caps. A chain of one harm
answering another goes at most two deep (``CHAIN_MOST``, a trouble's ``depth``).

**Its form**, of the three in section 5 (their trade, their name or a beating): the hero's **name**. The hero has no
trade of their own, and a beating waits for a fight of its own off the hero's scenes (Q-687: hurt at worst). They
tell, where people gather in their settlement, that the hero broke faith with them: true when the hero took the bag,
a lie otherwise, which counts as any lie does until it is shown up (news-and-reputation.md).

**The rule of warning** (section 10) comes first: its one step is asking around about the hero, an hour at a public
place; the next turn after it, word of that reaches the hero wherever they are (``warned``), and the hero learns who.
Its window, an hour where people gather, comes on a later day, and only once that sign was given: until then it is put
off a day at a time, and after ``REVENGE_PUT_OFF_MOST`` it cools and is dropped. The moves the hero has on it are the
ordinary ones: see to what it was for (what was taken, paid back), talk them out of it, or ask about it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    PlanChanged,
    StateChange,
    TroubleSettled,
    UndertakingEnded,
    UndertakingLearned,
    UndertakingSettled,
)
from app.apps.rpg.foundation.state.undertakings_book import pot_of
from app.apps.rpg.rules.undertakings import figures as F

KIND = "revenge"
ANSWERS = ("wronged",)
LAWLESS = False
RESTS = False  # it doesn't wait out a rest after the one it came from
AT_ONCE = True  # nor the day's roll for a start
DAY = 1440
FORM = "name"
WORD_ACT = "broke_word"  # what they say the hero did: broke faith with them


def fit(character: Any) -> bool:
    leaning = getattr(character, "leaning", None)
    drawn = character.trait("temper") >= F.REVENGE_FIT_TEMPER or (
        character.trait("greed") >= 4 and character.trait("caution") <= 2)
    return drawn and leaning != ("mercy", "for")


def weight(character: Any) -> int:
    return character.trait("temper") + (6 - character.trait("caution")) if fit(character) else 0


def takes(simulation: Mapping[str, Any], trouble: Mapping[str, Any]) -> bool:
    """A wrong with a named doer, the hero, not too deep in its chain."""
    from app.apps.rpg.rules.undertakings.troubles import depth

    return _s(trouble.get("about")) == "hero" and depth(trouble) <= F.CHAIN_MOST


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """Where people gather in their settlement, to be told."""
    from app.apps.rpg.rules import meeting_places as M

    anchor = M.anchor_of(simulation, settlement)
    return [(anchor, [])] if anchor else []


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    """Its record: a step asking around about the hero, then an hour where people gather, a few days on."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules.undertakings.steps import plan

    place, _ = trade
    asking_at = next(iter(M.public_places(simulation, settlement)), place)
    asked = plan(simulation, npc_id, asking_at, day + 1, settlement)
    if asked is None:
        return None
    rng = rng_for(_seed(simulation), day, "undertakings:revenge", stable_sub_index(undertaking_id))
    low, high = F.REVENGE_WINDOW_DAYS
    told = plan(simulation, npc_id, place, asked["from"] // DAY + rng.randint(low, high), settlement)
    if told is None:
        return None
    window = {"at": place, "from": told["from"], "to": told["to"], "ways": {npc_id: told["way"]}}
    return {"id": undertaking_id, "kind": KIND, "settlement": settlement,
            "members": [{"npc_id": npc_id, "role": "leader", "since": day}],
            "aim": {"against": "hero", "form": FORM}, "why": {"trouble": _s(trouble.get("id"))},
            "steps": [{"step": "s1", "does": "ask_about", "who": npc_id, "at": asking_at, **asked}],
            "window": window, "stage": "getting_ready", "since": day, "pot": pot_of(undertaking_id)}


def raised(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    return []


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    return []


def follows(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """Once it is done there is nothing to keep: it ends."""
    return [UndertakingEnded(undertaking_id=_s(undertaking.get("id")), day=today)]


def _signed(simulation: Mapping[str, Any], undertaking_id: str, day: int) -> bool:
    """The hero has had word of it, on a day before ``day``."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return any(_s(row.get("fact")) == "who" and int(row.get("day") or 0) < day
               for row in known_facts(simulation, undertaking_id))


def _trouble(simulation: Mapping[str, Any], undertaking: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.undertakings.troubles import troubles

    return _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))


def at_window(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], minute: int, since: int, *,
              hero: str = "") -> list[StateChange]:
    """The hero's name blackened where people gather, once the hero has had word of it; put off a day while they
    haven't, and cooled after a few days of that."""
    from app.apps.rpg.rules.word import records as R

    undertaking_id = _s(undertaking.get("id"))
    window = _d(undertaking.get("window"))
    day = minute // DAY
    if not _signed(simulation, undertaking_id, day):
        put_off = int(window.get("put_off") or 0)
        if put_off >= F.REVENGE_PUT_OFF_MOST:
            return [UndertakingSettled(undertaking_id=undertaking_id, result="dropped", cause={"cooled": True},
                                       day=day), UndertakingEnded(undertaking_id=undertaking_id, day=day)]
        moved = {**{key: value for key, value in window.items() if key not in ("waiting", "open", "hero_away")},
                 "from": int(window.get("from") or 0) + DAY, "to": int(window.get("to") or 0) + DAY,
                 "put_off": put_off + 1}
        return [PlanChanged(undertaking_id=undertaking_id, window=moved, by="rules")]
    npc = _s(_d(next(iter(_l(undertaking.get("members"))), {})).get("npc_id"))
    trouble = _trouble(simulation, undertaking)
    place = _s(window.get("at"))
    world = _d(_sections.world_model_of(simulation))
    from app.apps.rpg.rules.word.travel import settlement_of

    word_id = f"word:broke_faith:{npc}:{day}"  # nothing in it names the undertaking
    out: list[StateChange] = []
    if not R.exists(simulation, word_id):
        row = R.word_row(word_id=word_id, act=WORD_ACT, day=day, minute=minute, source=npc, actor="hero",
                         subjects=[npc], place=place, settlement=settlement_of(world, place),
                         base_weight=R.BASE_WEIGHT[WORD_ACT], witnesses=[npc],
                         true=_s(_d(trouble.get("cause")).get("from")) == "took_bag")
        sent, due = R.releases(simulation, row, [place], day=day, weight=R.BASE_WEIGHT[WORD_ACT], named=True,
                               minute=minute, always=True)
        out.append(R.made(row, sent, due=due))
    out.append(UndertakingSettled(undertaking_id=undertaking_id, result="worked",
                                  cause={"told": word_id, "form": FORM}, day=day))
    if trouble.get("state") == "open":
        out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=day))
    return out


def warned(simulation: Mapping[str, Any], applied: Sequence[StateChange] = (),
           whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """The sign (section 10): once its asking around is done, word of it reaches the hero after their turn, wherever
    they are, and they know who and what. Once."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.undertakings.finding import known, person_name
    from app.apps.rpg.rules.undertakings.steps import live

    day = routines.clock(simulation) // DAY
    knows = known(simulation)
    out: list[StateChange] = []
    lines: list[str] = []
    for undertaking_id, row in sorted(live(simulation).items()):
        if _s(row.get("kind")) != KIND or row.get("end") or undertaking_id in knows:
            continue
        if not any(_s(_d(step).get("state")) == "done" for step in _l(row.get("steps"))):
            continue
        npc = _s(_d(next(iter(_l(row.get("members"))), {})).get("npc_id"))
        out += show_first(simulation, npc, whom)  # one who had found the hero out: the word tells that they did
        out += [UndertakingLearned(undertaking_id=undertaking_id, fact="who", value=npc, how="word", day=day),
                UndertakingLearned(undertaking_id=undertaking_id, fact="what", value=KIND, how="word", day=day)]
        lines.append(f"Word reaches you that {person_name(simulation, npc)} has been asking about you.")
    return out, lines


def skill(simulation: Mapping[str, Any], undertaking: Mapping[str, Any]) -> int:
    return 0


__all__ = ["ANSWERS", "AT_ONCE", "FORM", "KIND", "LAWLESS", "RESTS", "at_window", "begun", "fit", "follows",
           "means", "raised", "settled", "skill", "takes", "warned", "weight"]

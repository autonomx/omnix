"""``burgle``: a strongbox robbed (docs/rpg/design/undertakings.md, sections 5 to 7, 11 and 16). Pure.

It answers ``owes`` and ``short``, and **is fit only for someone** greedy or hot-tempered (4 or more), or against the
law, who is also careless enough (caution 3 or less) and isn't for the law or honesty. Its weight is greed and temper.
No one becomes a criminal from nothing: a lawless kind needs a trouble and a character that allows it, and the setting
"Crime among the world's people" on.

**Its aim** is a strongbox in their settlement within reach of their home: a shop's or a home's that isn't theirs or
their kin's, or the market chest. **Half look for a partner**: an adult fit for it who is kin or works where they do.
At most two people, the hero not counted: a strongbox holds a few days' wages.

**Its steps**, an hour each, one a day, in the first free waking hour after work (18:00 for someone with no day):
``recruit`` (a meeting of the two, at the public place in reach with fewest awake then, never the target where there
is another), ``look_over`` twice (an hour at the target on two days: what a sign is made of, section 8), ``get_tool``
(an hour at the market, where whoever sells it them always knows). A step missed twice fails, and it goes on without
it.

**Its window**, 3 to 7 days after it starts and after its last step: two hours from the hour between 22:00 and 04:00
when fewest are awake there, ties to the earliest. It is settled at its start (``rules/undertakings/window.py``), with
those who are there then, by ``crime/others.commit``. **What follows** lasts ten days with the haul in the pot, where
the watch can still find it; then a debt's sum goes to whoever is owed and the rest to the households its takers
belong to, and it ends.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.foundation.state.changes import (
    MarketGoodsMoved,
    OtherActCommitted,
    StateChange,
    TroubleSettled,
    UndertakingEnded,
    UndertakingSettled,
)
from app.apps.rpg.foundation.state.undertakings_book import busy, pot_of
from app.apps.rpg.rules import undertaking_figures as F
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.foundation.state.reads import seed_of as _seed
from app.apps.rpg.foundation.state.settlements import settlement_at

KIND = "burgle"
ANSWERS = ("owes", "short")
LAWLESS = True
DAY = 1440


def fit(character: Any) -> bool:
    """Greed or temper 4 or more, or against the law; caution 3 or less; not for the law or honesty."""
    leaning = getattr(character, "leaning", None)
    drawn = character.trait("greed") >= 4 or character.trait("temper") >= 4 or leaning == ("law", "against")
    return drawn and character.trait("caution") <= 3 and leaning not in (("law", "for"), ("honesty", "for"))


def weight(character: Any) -> int:
    return character.trait("greed") + character.trait("temper") if fit(character) else 0


def _home(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> str:
    from app.apps.rpg.rules import meeting_places as M

    person = _d(_d(_d(_sections.world_model_of(simulation)).get("npcs")).get(npc_id))
    return M.point(simulation, _s(person.get("home_location_id")) or _s(person.get("location_id")), settlement)


def targets(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[str]:
    """The strongboxes they might rob: in their settlement and in reach of their home, never their own, their
    household's or their kin's; the market chest among them."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules import whose_place

    world = _d(_sections.world_model_of(simulation))
    home = _home(simulation, npc_id, settlement)
    own = {npc_id, *K.close_kin(simulation, npc_id)}
    children = K.minors(simulation)  # nothing with a child as victim (section 7)
    found = []
    for place in sorted(open_places(world)):
        if settlement_at(simulation, place) != settlement or not P.has_strongbox_at(simulation, place):
            continue
        if own & {P.box_owner(simulation, place), *whose_place.household(world, place)} or P.box_owner(simulation, place) in children:
            continue
        way = M.way(simulation, home, place) if home else 0
        if way is not None and way <= F.MEETING_REACH:
            found.append(place)
    return found


def means(simulation: Mapping[str, Any], npc_id: str, settlement: str) -> list[tuple[str, list[str]]]:
    """Whether it can be done here at all: an economy, the setting on, and a strongbox to rob."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.settings import crime_among_people

    if not market_trade.active(simulation) or not crime_among_people(simulation):
        return []
    return [(place, []) for place in targets(simulation, npc_id, settlement)]


def _partner(simulation: Mapping[str, Any], npc_id: str, settlement: str, day: int, key: str) -> str:
    """Half the time, someone fit for it who is kin or works where they do, free, and never on section 4's list."""
    from app.apps.rpg.foundation.state import kinship as K
    from app.apps.rpg.rules.occupation import workmates
    from app.apps.rpg.rules.undertakings.bent import character_of
    from app.apps.rpg.rules.undertakings.people import residents, unasked

    rng = rng_for(_seed(simulation), day, "undertakings:partner", stable_sub_index(key))
    if rng.randrange(100) >= F.BURGLE_PARTNER_IN:
        return ""
    near = {*K.close_kin(simulation, npc_id), *workmates(simulation, npc_id)}
    never = unasked(simulation, lawless=True) | busy(simulation) | {npc_id}
    fit_ones = [npc for npc in residents(simulation).get(settlement, []) if npc in near and npc not in never
                and fit(character_of(simulation, npc))]
    return fit_ones[rng.randrange(len(fit_ones))] if fit_ones else ""


def _quiet_hour(simulation: Mapping[str, Any], place: str, day: int) -> int:
    """The window's first hour: the one between 22:00 and 04:00 with fewest awake at the place, ties to the earliest."""
    from app.apps.rpg.rules.undertakings.steps import _awake_at

    def minute(hour: int) -> int:
        return (day + (1 if hour < 12 else 0)) * DAY + hour * 60

    counts = [(_awake_at(simulation, [place], minute(hour) + 30)[place], index, hour)
              for index, hour in enumerate(F.WINDOW_HOURS)]
    return min(counts)[2]


def _window(simulation: Mapping[str, Any], members: list[str], place: str, day: int, settlement: str
            ) -> dict[str, Any] | None:
    """Two hours from the quietest hour of the night at the place, on ``day`` or the nights after, with a way there
    and back for each member; None when none fits in a week."""
    from app.apps.rpg.rules.undertakings.steps import _busy, _free, _ways

    for night in range(day, day + 7):
        hour = _quiet_hour(simulation, place, night)
        start = (night + (1 if hour < 12 else 0)) * DAY + hour * 60
        ways = {}
        for npc in members:
            free = _free(simulation, npc)
            way = _ways(simulation, npc, place, hour, settlement, _busy(simulation, npc, start // DAY), free.unfree)
            if way is None:
                break
            ways[npc] = way
        else:
            return {"at": place, "from": start, "to": start + F.WINDOW_MINUTES, "ways": ways}
    return None


def begun(simulation: Mapping[str, Any], *, npc_id: str, trouble: Mapping[str, Any], settlement: str, day: int,
          trade: tuple[str, list[str]], undertaking_id: str) -> dict[str, Any] | None:
    """Its record, with its steps and window planned; None when no hour can be found for them in the week."""
    from app.apps.rpg.rules import meeting_places as M
    from app.apps.rpg.rules.undertakings.steps import plan, plan_meeting

    target, _ = trade
    market = M.anchor_of(simulation, settlement)
    partner = _partner(simulation, npc_id, settlement, day, undertaking_id)
    steps: list[dict[str, Any]] = []
    next_day = day + 1
    if partner:
        places = [place for place in M.public_places(simulation, settlement) if place != target] or [target]
        met = plan_meeting(simulation, npc_id, partner, places, next_day, settlement)
        if met is None:
            partner = ""
        else:
            steps.append({"step": "s1", "does": "recruit", "who": npc_id, "with": partner, **met})
            next_day = met["from"] // DAY + 1
    # The place is watched two days, the tool got after (the second look is what a sign is made of, section 8).
    for name, does, place in (("s2", "look_over", target), ("s3", "look_over", target),
                              ("s4", "get_tool", market or target)):
        planned = plan(simulation, npc_id, place, next_day, settlement)
        if planned is None:
            return None
        steps.append({"step": name, "does": does, "who": npc_id, "at": place, **planned})
        next_day = planned["from"] // DAY + 1
    rng = rng_for(_seed(simulation), day, "undertakings:window", stable_sub_index(undertaking_id))
    low, high = F.WINDOW_DAYS
    window = _window(simulation, [npc_id, *([partner] if partner else [])], target,
                     max(day + rng.randint(low, high), next_day), settlement)
    if window is None:
        return None
    return {"id": undertaking_id, "kind": KIND, "settlement": settlement,
            "members": [{"npc_id": npc_id, "role": "leader", "since": day}],
            "aim": {"place": target, "account": f"strongbox:{target}", **({"partner": partner} if partner else {})},
            "why": {"trouble": _s(trouble.get("id"))}, "steps": steps, "window": window, "stage": "getting_ready",
            "since": day, "pot": pot_of(undertaking_id)}


def raised(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    return []  # it raises nothing: what it takes comes at once


def settled(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """Before its window: with crime among people switched off, one not yet done is dropped (section 13)."""
    from app.apps.rpg.rules.settings import crime_among_people

    if crime_among_people(simulation):
        return []
    undertaking_id = _s(undertaking.get("id"))
    return [UndertakingSettled(undertaking_id=undertaking_id, result="dropped", cause={"setting": "crime_among_people"},
                               day=today), UndertakingEnded(undertaking_id=undertaking_id, day=today)]


def follows(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], today: int) -> list[StateChange]:
    """After it is done: the haul kept ten days where the watch can still find it, then shared out, and it ends."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.undertakings.troubles import troubles

    undertaking_id = _s(undertaking.get("id"))
    end = _d(undertaking.get("end"))
    pot = _s(undertaking.get("pot"))
    have = _book.cash_of(market_trade.book_of(simulation), pot) if pot else 0
    if have and today - int(end.get("day") or 0) < F.FOLLOWS_DAYS:
        return []
    out: list[StateChange] = []
    settlement = _s(undertaking.get("settlement"))
    trouble = _d(troubles(simulation).get(_s(_d(undertaking.get("why")).get("trouble"))))
    if have:
        transfers = []
        owed = min(have, int(trouble.get("sum") or 0)) if _s(trouble.get("kind")) == "owes" else 0
        if owed and _s(trouble.get("about")):
            transfers.append({"from": pot, "to": market_trade.household_of_person(
                simulation, _s(trouble.get("about")), _book.households_of(settlement)), "amount": owed,
                "why": "a debt paid"})
        rest = have - owed
        takers = [_s(_d(member).get("npc_id")) for member in _l(undertaking.get("members"))
                  if _d(member).get("in") is not False]
        for index, npc in enumerate(takers):
            share = rest // len(takers) + (1 if index < rest % len(takers) else 0)
            if share:
                transfers.append({"from": pot, "to": market_trade.household_of_person(
                    simulation, npc, _book.households_of(settlement)), "amount": share, "why": "a haul shared"})
        if rest and not takers:  # nobody is left in it to share with
            transfers.append({"from": pot, "to": _book.households_of(settlement), "amount": rest, "why": "a haul shared"})
        out.append(MarketGoodsMoved(transfers=transfers))
        if trouble.get("state") == "open" and (owed >= int(trouble.get("sum") or 0) or _s(trouble.get("kind")) == "short"):
            out.append(TroubleSettled(trouble_id=_s(trouble.get("id")), how="paid" if owed else "answered", day=today))
    out.append(UndertakingEnded(undertaking_id=undertaking_id, day=today))
    return out


def skill(simulation: Mapping[str, Any], undertaking: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.crime.others import skill_of

    leader = _s(_d(next(iter(_l(undertaking.get("members"))), {})).get("npc_id"))
    return skill_of(simulation, leader, [_d(step) for step in _l(undertaking.get("steps"))])


def _watch_told(undertaking: Mapping[str, Any]) -> dict[str, Any]:
    """What the watch was last told of it by the hero (``moves.inform``), if anything."""
    told = [_d(one) for one in _l(_d(undertaking.get("hero")).get("did")) if _s(_d(one).get("move")) == "inform"]
    return told[-1] if told else {}


def _waiting(undertaking: Mapping[str, Any], place: str) -> dict[str, Any]:
    """The watch waits there then, when the hero told it the place and a time inside the window: what it was told
    is all it acts on, right or wrong (section 9)."""
    told = _watch_told(undertaking)
    facts = _d(told.get("told"))
    window = _d(undertaking.get("window"))
    when = _s(facts.get("when"))
    if not told or _s(facts.get("where")) != place or not when.isdigit():
        return {}
    return told if int(window.get("from") or 0) <= int(when) < int(window.get("to") or 0) else {}


def _wondering(undertaking: Mapping[str, Any], what: str, day: int) -> list[StateChange]:
    """When it goes wrong, its people wonder about the hero only if they have reason: the hero is or was in it, or
    asked one of them about it."""
    from app.apps.rpg.rules.undertakings.doubts import members, raised

    hero = _d(undertaking.get("hero"))
    knew = _s(hero.get("part")) not in ("", "none") or any(
        _s(_d(one).get("move")) in ("ask_in", "ask_about") and _s(_d(one).get("with")) in members(undertaking)
        for one in _l(hero.get("did")))
    if not knew:
        return []
    event = f"{what}:{_s(undertaking.get('id'))}"
    return [change for npc in members(undertaking) for change in raised(undertaking, npc, what, event, day)]


def _with_hero(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], changes: list[StateChange],
               minute: int, hero: str) -> list[StateChange]:
    """What the hero's being there adds (section 11): in it, their part in what was done, and the offence of it if
    they knew what it was for (``accomplice.py``); lying in wait, who they saw come. A step the hero helped with makes
    them an accomplice to an act done without them too."""
    from app.apps.rpg.foundation.state.changes import HeroPartChanged, OtherActCommitted, UndertakingLearned
    from app.apps.rpg.rules.undertakings.accomplice import offence
    from app.apps.rpg.rules.undertakings.doubts import members

    undertaking_id = _s(undertaking.get("id"))
    day = minute // DAY
    act = next((dict(change.act) for change in changes if isinstance(change, OtherActCommitted)), {})
    out: list[StateChange] = []
    extra: list[dict[str, Any]] = []
    if hero == "part":
        there = {"move": "there", **({"act": _s(act.get("id"))} if act else {}),
                 **({"coins": int(act.get("coins") or 0)} if act.get("coins") else {})}
        extra = [{**there, "day": day}]
        out.append(HeroPartChanged(undertaking_id=undertaking_id, part="taking_part", did=there, day=day))
    elif hero == "watching":
        out += [UndertakingLearned(undertaking_id=undertaking_id, fact="who", value=npc, how="seen", day=day)
                for npc in members(undertaking)]
    if act:
        out += offence(simulation, undertaking, act=act, minute=minute, extra=extra)
    return out


def at_window(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], minute: int, since: int, *,
              hero: str = "") -> list[StateChange]:
    """Done at its minute, with those who are there then: a strongbox robbed, or tried. What the hero did meets it
    here (section 9): a place warned has it seen to; the watch waits where and when it was told; a tool spoiled won't
    open the lock; a box already emptied gives nothing. Each but the watch leaves its people wondering about the
    hero, if they had reason to. ``hero``: ``part`` when the hero is there in it, ``watching`` when they lie in wait
    (section 11)."""
    changes = seen_by(_settled_at(simulation, undertaking, minute, since), hero)
    return [*changes, *_with_hero(simulation, undertaking, changes, minute, hero)]


def seen_by(changes: Sequence[StateChange], hero: str) -> list[StateChange]:
    """The act marked as one the hero saw, when they were there for it: they may speak at its doer's hearing
    (stealth-and-intrigue.md, section 13)."""
    return [change.model_copy(update={"act": {**change.act, "hero_saw": True}})
            if hero and isinstance(change, OtherActCommitted) else change for change in changes]


def _settled_at(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], minute: int, since: int
                ) -> list[StateChange]:
    from app.apps.rpg.rules.crime.others import caught_waiting, commit

    undertaking_id = _s(undertaking.get("id"))
    place = _s(_d(undertaking.get("window")).get("at"))
    act_id = f"act:{undertaking_id}"
    day = minute // DAY
    warned = _d(_d(undertaking.get("aim")).get("warned"))
    if warned:
        return [UndertakingSettled(undertaking_id=undertaking_id, result="failed",
                                   cause={"warned": _s(warned.get("by"))}, day=day),
                *_wondering(undertaking, "warned", day)]
    waiting = _waiting(undertaking, place)
    if waiting:
        return [*caught_waiting(simulation, act_id=act_id, undertaking=undertaking, place=place, minute=minute,
                                since=since, told_day=int(waiting.get("day") or day)),
                UndertakingSettled(undertaking_id=undertaking_id, result="failed",
                                   cause={"act": act_id, "watch": _s(waiting.get("with"))}, day=day)]
    steps = [_d(step) for step in _l(undertaking.get("steps"))]
    spoiled = [_s(step.get("step")) for step in steps if _s(step.get("state")) == "spoiled"]
    if any(_s(step.get("does")) == "get_tool" for step in steps if _s(step.get("step")) in spoiled):
        return [UndertakingSettled(undertaking_id=undertaking_id, result="failed", cause={"spoiled": spoiled},
                                   day=day), *_wondering(undertaking, "spoiled", day)]
    changes, haul, band = commit(simulation, act_id=act_id, undertaking=undertaking, place=place, minute=minute,
                                 since=since, skill=skill(simulation, undertaking))
    result = "worked" if haul else "failed"
    cause: dict[str, Any] = {"act": act_id, "band": band, **({"spoiled": spoiled} if spoiled else {})}
    wondering: list[StateChange] = []
    if not haul and band in ("strong", "success"):  # in, and nothing there: someone was first (section 9)
        cause["empty"] = place
        wondering = _wondering(undertaking, "robbed_first", day)
    return [*changes, UndertakingSettled(undertaking_id=undertaking_id, result=result, cause=cause, day=day),
            *wondering]


__all__ = ["ANSWERS", "KIND", "LAWLESS", "at_window", "begun", "fit", "follows", "means", "raised", "settled",
           "skill", "targets", "weight"]

"""Other people's acts and the law's answer to them (docs/rpg/design/undertakings.md, section 7). Pure.

**The act** (``commit``) is judged by the same rules as the hero's, on its own context (``crime/scene``): who is there
at its minute notices at the band of getting in, and each decides once, from temperament and regard for the doer. A d20
and a skill stand in for the hero's action check, against the same difficulty and the same bands. What each decision
becomes when the doer is someone else:

| Decision | What it becomes |
|---|---|
| ``arrest`` (a guard saw) | caught there: charged, and to the cells; the box keeps its coin |
| ``call`` | a report at once, and the doer gets away empty-handed |
| ``attack`` | driven off empty-handed, then a report as ``call`` |
| ``report_later`` | a report at their next step |
| ``hush`` | a tenth of the haul from the pot to their households, and quiet; a report if there is no haul |
| ``ask_back`` | no report; a ``wronged`` trouble |
| ``quiet``, ``let_go`` | no report; they tell the watch if it asks |

**Coin only:** people have no packs, so a strongbox's things stay in it.

**The watch** knows of an act by a report, or when the box is next looked at (its owner's next hour there, or eight in
the morning at a market): then it is ``reported``, and the one robbed has a trouble. Each day it works on its oldest
reported act and asks one person or looks at one thing, finding it on a seeded roll (``WATCH_IN`` times the law's
scale). A charge needs one witness who knew the doer by name, or two pieces from different sources pointing to the
same person. After ``CLOSE_DAYS`` with no charge the case is closed unsolved. Where no law holds, or its watch has no
one or no cells, nobody is charged. A corrupt watch may lose one piece, once, for two meals from the pot.

**How it ends:** the charged are taken to the cells for ``stay_days`` by the act's severity, then go home; or some run
(``RUN_IN``, more for the careless) to a real place nobody's day brings anyone to, with no settlement and no watch,
within two days' road, and are sought: on the board until brought in, or for ``DROP_DAYS`` (never while the hero has
them in tow or a quest needs them). With nowhere to hide, they don't run. What the watch finds in the pot goes back
where it came from.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.core.determinism import rng_for, stable_sub_index
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import coin_book as B
from app.apps.rpg.foundation.state import others_book as O
from app.apps.rpg.foundation.state.changes import (
    CharacterKept,
    GoodsHeld,
    MarketGoodsMoved,
    OtherActCommitted,
    OtherActMoved,
    OtherDoerMoved,
    StateChange,
    StrongboxTaken,
    TroubleBegan,
)
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import notice as N

DAY = L.MINUTES_PER_DAY
DIFFICULTY, MOST_WITNESSES, NIGHT = 13, 4, -2  # as the hero's (crime/steal.difficulty)
FENCE_SKILL, CAREFUL_SKILL, STEP_SKILL = 3, 2, 2
HELPING = ("look_over", "get_tool")
WATCH_IN = 30
CLOSE_DAYS = 30
RUN_IN, CARELESS_RUN = 40, 20
DROP_DAYS = 60
HIDE_MINUTES = 2 * DAY
HUSH_PARTS = 10
CORRUPT_MEALS = 2
REWARD_MEALS = (1, 20)
LOOK_HOUR = 8
EMPTY_HANDED = frozenset({"arrest", "call", "attack"})
REPORT_NOW = frozenset({"call", "attack", "arrest"})
SILENT = frozenset({"hush", "ask_back"})  # they won't tell the watch, even asked
HIDING = "keeping out of sight"
HELD = "held"


def _seed(simulation: Mapping[str, Any]) -> int:
    return int(_sections.rng_seed_of(simulation) or 0) % 2**64


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def acts(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return O.acts_of(L.state(simulation))


def stay_days(kind: str) -> int:
    """How long the cells hold someone, by the act's severity (Q-694): 1 or 2, a week; 3, two; more, thirty days."""
    from app.apps.rpg.rules.crime.record import SEVERITY

    severity = SEVERITY.get(kind, 2)
    return 7 if severity <= 2 else 14 if severity == 3 else 30


def held_now(simulation: Mapping[str, Any], day: int) -> dict[str, str]:
    """Who other people's acts have in the cells on ``day``, and where."""
    found: dict[str, str] = {}
    for row in acts(simulation).values():
        for npc, doer in _d(row.get("doers")).items():
            if _s(_d(doer).get("state")) == "held" and int(_d(doer).get("until") or 0) > day:
                found.setdefault(npc, _s(_d(doer).get("place_id")))
    return found


def sought_now(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Who is sought for another person's act (theirs), and where they hide."""
    found: dict[str, str] = {}
    for row in acts(simulation).values():
        for npc, doer in _d(row.get("doers")).items():
            if _s(_d(doer).get("state")) == "sought":
                found.setdefault(npc, _s(_d(doer).get("place_id")))
    return found


def wanted_terms(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """A sought doer's entry on the board, in ``wanted.terms``' shape, always alive only; the oldest act if two."""
    rows = sorted((row for row in acts(simulation).values()
                   if _s(_d(_d(row.get("doers")).get(npc_id)).get("state")) == "sought"),
                  key=lambda row: (int(row.get("minute") or 0), _s(row.get("id"))))
    if not rows or not _s(rows[0].get("law_id")):
        return {}
    doer = _d(_d(rows[0].get("doers")).get(npc_id))
    return {"law_id": _s(rows[0].get("law_id")), "reward_meals": int(_d(doer.get("wanted")).get("reward") or 1),
            "alive_only": True, "act_id": _s(rows[0].get("id"))}


# -- the act ------------------------------------------------------------------------------------------------------------

def _band(simulation: Mapping[str, Any], scene: N.Scene, *, skill: int, key: str, day: int) -> tuple[str, int]:
    """A d20 and a skill against the hero's difficulty: 13, one more for each person awake there beyond the first (at
    most four), two less at night; the bands by margin as ``checks``'."""
    from app.apps.rpg.foundation.core.d20 import roll_d20
    from app.apps.rpg.rules.checks import _band as band_of

    level = DIFFICULTY + min(MOST_WITNESSES, max(0, len(scene.present.witnesses) - 1)) + NIGHT * scene.cover // 2
    natural = roll_d20(f"undertakings:getting_in:{_seed(simulation)}:{key}").natural
    return band_of(natural + skill - level, natural), natural


def skill_of(simulation: Mapping[str, Any], doer: str, steps: Sequence[Mapping[str, Any]]) -> int:
    """Their skill at it: work outside the law, caution, and each kind of done step that helps (a look, a tool)."""
    from app.apps.rpg.rules.economy.crime import FENCES
    from app.apps.rpg.rules.occupation import role_of
    from app.apps.rpg.rules.undertakings.bent import character_of

    skill = FENCE_SKILL if FENCES.search(role_of(simulation, doer)) else 0
    if character_of(simulation, doer).trait("caution") >= 4:
        skill += CAREFUL_SKILL
    return skill + STEP_SKILL * len({_s(step.get("does")) for step in steps if _s(step.get("does")) in HELPING
                                     and _s(step.get("state")) == "done"})  # a look twice is one look


def _looks_at(simulation: Mapping[str, Any], place: str, owner: str, minute: int) -> int:
    """When the box is next looked at: its owner's next hour there, else eight in the morning (a market's)."""
    from app.apps.rpg.rules import routines

    schedule = routines.days_of(simulation).get(owner) or [] if owner else []
    for later in range(minute + 60 - minute % 60, minute + 2 * DAY, 60):
        if schedule and _s(routines.step_at(schedule, later).get("location_id")) == place:
            return later
    morning = (minute // DAY) * DAY + LOOK_HOUR * 60
    return morning if morning > minute else morning + DAY


def _knows(simulation: Mapping[str, Any], npc: str, doers: Sequence[str], cover: int) -> dict[str, str]:
    from app.apps.rpg.rules.acquaintance import NONE, knows

    return {doer: how for doer in doers if (how := knows(simulation, npc, doer, cover=cover)) != NONE}


def _kept(simulation: Mapping[str, Any], people: Sequence[str]) -> list[StateChange]:
    """Those whose bent just decided something: their character kept, while there is room (Q-695)."""
    from app.apps.rpg.foundation.state.undertakings_book import BENTS_MOST
    from app.apps.rpg.rules.dialogue.profiles import has_profile
    from app.apps.rpg.rules.undertakings.bent import kept, on_bent

    held, known = kept(simulation), on_bent(simulation)
    new = sorted({npc for npc in people if npc not in known and not has_profile(simulation, npc)})
    new = new[:max(0, BENTS_MOST - len(held))]
    return [CharacterKept(npc_ids=tuple(new))] if new else []


def commit(simulation: Mapping[str, Any], *, act_id: str, undertaking: Mapping[str, Any], place: str, minute: int,
           since: int, skill: int, kind: str = "theft") -> tuple[list[StateChange], int, str]:
    """A burglary of the strongbox at ``place`` at ``minute``: (its changes, the coin taken, its band). ``kind``
    ``sabotage``: the place's goods or works spoiled, nothing taken, and the one it lands on finds it at once."""
    from app.apps.rpg.rules.crime import chest
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.crime.scene import other_scene
    from app.apps.rpg.rules.crime.strongbox import account, contents, filled
    from app.apps.rpg.rules.economy import market_trade

    doers = [_s(_d(member).get("npc_id")) for member in _l(undertaking.get("members"))
             if _d(member).get("in") is not False]
    leader, day = doers[0], minute // DAY
    victim = P.box_owner(simulation, place)
    scene = other_scene(simulation, doer=leader, doers=doers, place=place, minute=minute, victim=victim, since=since)
    band, _ = _band(simulation, scene, skill=skill, key=act_id, day=day)
    takes = kind == "theft"
    noticed, decisions = N.seen_in(simulation, scene, band=band, kind=kind, turn_key=act_id, took=takes)
    empty = not takes or band not in N.DONE_BANDS or any(_s(row.get("decision")) in EMPTY_HANDED
                                                         for row in decisions)
    rolled = [] if empty else [change.model_copy(update={"others": True}) for change in filled(simulation, place)]
    haul = 0 if empty else contents(simulation, place, rolled)[1]
    settlement = chest.settlement_of(simulation, place)
    source = (chest.stall_of(simulation, settlement) if settlement
              else market_trade.household_of_person(simulation, victim, "") if victim else "")
    pot = _s(undertaking.get("pot"))
    changes: list[StateChange] = list(rolled)
    if haul and pot:
        changes += [StrongboxTaken(place_id=place, coins=haul, empty_until=chest.emptied(simulation, place, haul),
                                   others=True),
                    MarketGoodsMoved(transfers=[{"from": account(place), "to": pot, "amount": haul,
                                                 "why": "a strongbox robbed"}])]
    else:
        haul = 0
    goods = {}
    if (haul and pot) or (kind == "sabotage" and band in N.DONE_BANDS):  # a haul of the stall's goods, or spoiled
        from app.apps.rpg.rules.homes import room_for

        market, definition, units = stock_at(simulation, source)
        if kind == "theft":  # no more than they can keep
            units = min(units, room_for(simulation, leader, definition))
        if units:
            goods = {definition: units}
            changes.append(MarketGoodsMoved(moves=[{"holder": source, "market": market, "definition": definition,
                                                    "delta": -units}]))
            if kind == "theft":  # carried off: the leader keeps it (undertakings.md, Q-720)
                changes.append(GoodsHeld(npc_id=leader, group=definition, delta=units, why="haul", day=day))
    seen = [{**row, "knows": _knows(simulation, _s(row.get("npc_id")), doers, scene.cover)} for row in decisions]
    now = [row for row in seen if _s(row.get("decision")) in REPORT_NOW]
    evidence = [_witness(row, day) for row in now]
    act = {"id": act_id, "kind": kind, "law_id": scene.law_id, "place_id": place, "account": account(place),
           "from": source, "coins": haul, **({"goods": goods} if goods else {}), "minute": minute, "day": day,
           "undertaking": _s(undertaking.get("id")),
           "victim": victim, "band": band, "cover": scene.cover, "doers": doers,
           "looks_at": _looks_at(simulation, place, victim, minute),
           "seen": [{**row, "done": "reported" if row in now else ""} for row in seen],
           "evidence": evidence, "state": "reported" if now else "unknown"}
    changes.append(OtherActCommitted(act=act))
    if now or (kind == "sabotage" and band in N.DONE_BANDS):  # known at once: the one it lands on has a trouble
        changes += _wronged(simulation, act, day, 0)
    changes += _kept(simulation, [*doers, *noticed])
    caught = [row for row in decisions if _s(row.get("decision")) == "arrest"]
    if caught and scene.law_id:
        changes += [_held(simulation, act, npc, day) for npc in doers]
    return changes, haul, band


HAUL_MOST = 3  # units of one good a burglary carries off, or a sabotage spoils (Q-720, Q-721)


def stock_at(simulation: Mapping[str, Any], holder: str) -> tuple[str, str, int]:
    """(market, definition, units) of what a stall holds most of, at most ``HAUL_MOST``; ('', '', 0) for none."""
    from app.apps.rpg.foundation.state import coin_book as B
    from app.apps.rpg.rules.economy import market_trade

    book = market_trade.book_of(simulation)
    if not holder or B.part_of(book, holder) != B.HOLDERS:
        return "", "", 0
    counts = _d(_d(_d(book.get(B.HOLDERS)).get(holder)).get(B.COUNTS))
    found = sorted(((int(units or 0), _s(market), _s(definition)) for market, rows in counts.items()
                    for definition, units in _d(rows).items() if int(units or 0) > 0),
                   key=lambda row: (-row[0], row[1], row[2]))
    if not found:
        return "", "", 0
    units, market, definition = found[0]
    return market, definition, min(HAUL_MOST, units)


def caught_waiting(simulation: Mapping[str, Any], *, act_id: str, undertaking: Mapping[str, Any], place: str,
                   minute: int, since: int, told_day: int) -> list[StateChange]:
    """The watch waiting where and when the hero told it (undertakings.md, section 9): those who come are taken in
    the act, nothing taken, the hero's word (``told``) the piece that brought them there."""
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.crime.scene import other_scene
    from app.apps.rpg.rules.crime.strongbox import account

    doers = [_s(_d(member).get("npc_id")) for member in _l(undertaking.get("members"))
             if _d(member).get("in") is not False]
    if not doers:
        return []
    day = minute // DAY
    victim = P.box_owner(simulation, place)
    scene = other_scene(simulation, doer=doers[0], doers=doers, place=place, minute=minute, victim=victim,
                        since=since)
    if not scene.law_id:
        return []
    act = {"id": act_id, "kind": "theft", "law_id": scene.law_id, "place_id": place, "account": account(place),
           "from": "", "coins": 0, "minute": minute, "day": day, "undertaking": _s(undertaking.get("id")),
           "victim": victim, "band": "failure", "cover": scene.cover, "doers": doers, "looks_at": [], "seen": [],
           "evidence": [{"kind": "told", "source": "hero", "day": told_day, "found": True,
                         "points": {npc: "name" for npc in doers}}], "state": "reported"}
    return [OtherActCommitted(act=act), *[_held(simulation, act, npc, day) for npc in doers]]


def stopped_by_hero(simulation: Mapping[str, Any], *, act_id: str, undertaking: Mapping[str, Any], place: str,
                    minute: int, since: int) -> list[StateChange]:
    """Stopped in the act by the hero lying in wait (undertakings.md, section 11): nothing taken, and nothing the
    watch knows of until the hero tells it, when what the hero saw is a piece of the case (``moves.inform``)."""
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.crime.scene import other_scene
    from app.apps.rpg.rules.crime.strongbox import account

    doers = [_s(_d(member).get("npc_id")) for member in _l(undertaking.get("members"))
             if _d(member).get("in") is not False]
    if not doers:
        return []
    victim = P.box_owner(simulation, place)
    scene = other_scene(simulation, doer=doers[0], doers=doers, place=place, minute=minute, victim=victim,
                        since=since)
    act = {"id": act_id, "kind": "theft", "law_id": scene.law_id, "place_id": place, "account": account(place),
           "from": "", "coins": 0, "minute": minute, "day": minute // DAY, "undertaking": _s(undertaking.get("id")),
           "victim": victim, "band": "failure", "cover": scene.cover, "doers": doers, "looks_at": [], "seen": [],
           "evidence": [], "state": "unknown", "hero_saw": True}
    return [OtherActCommitted(act=act)]


def _witness(row: Mapping[str, Any], day: int) -> dict[str, Any]:
    """A witness's piece: what they saw, pointing to whom they knew, and how (a stranger's points to nobody)."""
    return {"kind": "witness", "source": _s(row.get("npc_id")), "day": day, "points": dict(_d(row.get("knows"))),
            "found": True}


def _held(simulation: Mapping[str, Any], act: Mapping[str, Any], npc: str, day: int) -> OtherDoerMoved:
    from app.apps.rpg.rules.crime.others_court import heard_on

    jail, _ = L.jail_for(_world(simulation), _s(act.get("law_id")), _s(act.get("place_id")))
    return OtherDoerMoved(act_id=_s(act.get("id")), npc_id=npc, state="held", place_id=jail or _s(act.get("place_id")),
                          until=day + stay_days(_s(act.get("kind"))), day=day, hearing=heard_on(simulation, act, day))


# -- what follows, in the scheduler's pieces ---------------------------------------------------------------------------

def _wronged(simulation: Mapping[str, Any], act: Mapping[str, Any], day: int, made: int) -> list[StateChange]:
    """The one robbed has a trouble, when there is one and room for it."""
    from app.apps.rpg.foundation.state.undertakings_book import TROUBLES_OPEN
    from app.apps.rpg.rules.undertakings.troubles import open_of

    victim = _s(act.get("victim"))
    if not victim or len(open_of(simulation)) + made >= TROUBLES_OPEN:
        return []
    return [TroubleBegan(trouble={"id": f"trouble:{day}:{victim}:{_s(act.get('id'))}", "who": victim,
                                  "kind": "wronged", "cause": {"from": "act", "act": _s(act.get("id"))},
                                  "since": day})]


def _paid_from_pot(simulation: Mapping[str, Any], act: Mapping[str, Any], to: str, amount: int, why: str,
                   spent: dict[str, int]) -> list[StateChange]:
    """Coin from the act's undertaking's pot, as far as it holds it."""
    from app.apps.rpg.foundation.state.undertakings_book import pot_of
    from app.apps.rpg.rules.economy import market_trade

    pot = pot_of(_s(act.get("undertaking"))) if _s(act.get("undertaking")) else ""
    book = market_trade.book_of(simulation)
    if not pot or not to or not B.part_of(book, pot):
        return []
    amount = min(amount, B.cash_of(book, pot) - spent.get(pot, 0))
    if amount <= 0:
        return []
    spent[pot] = spent.get(pot, 0) + amount
    return [MarketGoodsMoved(transfers=[{"from": pot, "to": to, "amount": amount, "why": why}])]


def tick(simulation: Mapping[str, Any], before: int, after: int) -> list[StateChange]:
    """What falls due in ``(before, after]``: the reports and hushes noticers decided, and boxes looked at."""
    from app.apps.rpg.rules.economy import market_trade

    out: list[StateChange] = []
    spent: dict[str, int] = {}
    made = 0
    for act_id, row in acts(simulation).items():
        if _s(row.get("state")) in ("settled", "closed"):
            continue
        done: dict[str, str] = {}
        evidence: list[dict[str, Any]] = []
        reported = _s(row.get("state")) == "reported"
        for seen in map(_d, _l(row.get("seen"))):
            npc, decision = _s(seen.get("npc_id")), _s(seen.get("decision"))
            if seen.get("done") or not before < int(seen.get("due") or 0) <= after:
                continue
            if decision == "report_later" or (decision == "hush" and not int(row.get("coins") or 0)):
                done[npc], reported = "reported", True
                evidence.append(_witness(seen, int(seen.get("due") or 0) // DAY))
            elif decision == "hush":
                to = market_trade.household_of_person(simulation, npc, "")
                out += _paid_from_pot(simulation, row, to, max(1, int(row.get("coins") or 0) // HUSH_PARTS),
                                      "keeping quiet", spent)
                done[npc] = "hushed"
            elif decision == "ask_back":  # kin robbed by kin: no report, a wrong between them
                done[npc] = "asked"
                wronged = _wronged(simulation, row, after // DAY, made)
                out, made = out + wronged, made + len(wronged)
        victim_saw = _s(row.get("victim")) in {_s(_d(seen).get("npc_id")) for seen in _l(row.get("seen"))}
        looked = (_s(row.get("state")) == "unknown" and not victim_saw
                  and before < int(row.get("looks_at") or 0) <= after)  # the box found robbed by its owner
        state = "reported" if (reported or looked) and _s(row.get("state")) == "unknown" else ""
        if done or evidence or state:
            out.append(OtherActMoved(act_id=act_id, state=state, evidence=evidence, done=done, day=after // DAY))
        if state:
            wronged = _wronged(simulation, row, after // DAY, made)
            out, made = out + wronged, made + len(wronged)
    return out


# -- the watch's day ----------------------------------------------------------------------------------------------------

def _watched(simulation: Mapping[str, Any], law_id: str, place: str) -> bool:
    """A law with a watch to work a case: guards, and cells to take someone to."""
    world = _world(simulation)
    return bool(law_id) and bool(L.guards(world, law_id)) and bool(L.jail_for(world, law_id, place)[0])


def _pieces(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What there is for the watch to find, in the order it goes: those who saw it, those who saw a step, a tool."""
    from app.apps.rpg.rules.acquaintance import NONE, knows
    from app.apps.rpg.rules.undertakings.steps import live

    tried = {(_s(piece.get("kind")), _s(piece.get("source"))) for piece in _l(row.get("evidence"))}
    found: list[dict[str, Any]] = []
    for seen in map(_d, _l(row.get("seen"))):
        if _s(seen.get("decision")) in SILENT or _s(seen.get("decision")) == "arrest":
            continue
        found.append({"kind": "witness", "source": _s(seen.get("npc_id")), "points": dict(_d(seen.get("knows")))})
    undertaking = live(simulation).get(_s(row.get("undertaking"))) or {}
    for step in map(_d, _l(undertaking.get("steps"))):
        who = _s(step.get("who"))
        for npc in _l(step.get("seen_by")):
            how = knows(simulation, _s(npc), who)
            if how != NONE:
                found.append({"kind": "seen_before", "source": _s(npc), "points": {who: how}})
        if _s(step.get("does")) == "get_tool" and _s(step.get("state")) == "done" and row.get("band") == "failure":
            found.append({"kind": "tool", "source": f"tool:{_s(step.get('step'))}", "points": {who: "name"}})
    if undertaking:  # those who have heard of it (social-life.md, section 6): never evidence, only whom to ask next
        from app.apps.rpg.rules.social.telling import leads

        found += leads(simulation, _s(undertaking.get("id")), [source for _, source in tried])
    return [piece for piece in found if (piece["kind"], piece["source"]) not in tried]


def pieces(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What there is still to find of a case, in the watch's order: also whom someone who was wronged asks
    (undertakings' ``investigate``)."""
    return _pieces(simulation, row)


def charged(row: Mapping[str, Any], evidence: Sequence[Mapping[str, Any]]) -> list[str]:
    return _charged(row, evidence)


def _charged(row: Mapping[str, Any], evidence: Sequence[Mapping[str, Any]]) -> list[str]:
    """The free doers the found pieces are enough to charge: a witness who knew them by name, or two pieces from
    different sources pointing to them."""
    out = []
    for npc, doer in sorted(_d(row.get("doers")).items()):
        if _s(_d(doer).get("state")) != "free":
            continue
        pointing = [piece for piece in evidence if piece.get("found") and npc in _d(piece.get("points"))]
        named = any(_s(piece.get("kind")) == "witness" and _d(piece.get("points")).get(npc) == "name"
                    for piece in pointing)
        if named or len({_s(piece.get("source")) for piece in pointing}) >= 2:
            out.append(npc)
    return out


def hideout(simulation: Mapping[str, Any], act: Mapping[str, Any], npc: str, day: int) -> str:
    """Where someone charged runs to: a real place within two days' road, with no settlement, no watch and nobody
    whose day brings them there, chosen by the seed; "" for none, and then they don't run."""
    from app.apps.rpg.rules.crime import chest

    world = _world(simulation)
    start = _s(act.get("place_id"))
    places = []
    for place in sorted(_d(world.get("locations"))):
        if L.settlement_of(world, place) or L.law_at(simulation, place) or chest.visited(simulation, place):
            continue
        minutes = L.route_minutes(world, start, place)
        if minutes is not None and 0 < minutes <= HIDE_MINUTES:
            places.append(place)
    if not places:
        return ""
    rng = rng_for(_seed(simulation), day, "undertakings:hideout", stable_sub_index(f"{_s(act.get('id'))}:{npc}"))
    return places[rng.randrange(len(places))]


def reward_for(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> int:
    """Meals on the head of a doer: half the haul over its doers, 1 to 20."""
    low, high = REWARD_MEALS
    share = int(row.get("coins") or 0) // 2 // max(1, len(_d(row.get("doers"))))
    return max(low, min(high, share // max(1, L.meal(simulation))))


def _taken(simulation: Mapping[str, Any], row: Mapping[str, Any], npc: str, day: int) -> list[StateChange]:
    """A doer charged: to the cells, or sought where they hide (half the haul over its doers, 1 to 20 meals each)."""
    from app.apps.rpg.rules.undertakings.bent import character_of

    act_id = _s(row.get("id"))
    chance = RUN_IN + (CARELESS_RUN if character_of(simulation, npc).trait("caution") <= 2 else 0)
    rng = rng_for(_seed(simulation), day, "undertakings:run", stable_sub_index(f"{act_id}:{npc}"))
    place = hideout(simulation, row, npc, day) if rng.randrange(100) < chance else ""
    charged = OtherDoerMoved(act_id=act_id, npc_id=npc, state="charged", day=day)
    if not place:
        return [charged, _held(simulation, row, npc, day)]
    return [charged, OtherDoerMoved(act_id=act_id, npc_id=npc, state="sought", place_id=place,
                                    reward=reward_for(simulation, row), day=day)]


def _returned(simulation: Mapping[str, Any], row: Mapping[str, Any], spent: dict[str, int]) -> list[StateChange]:
    """What the watch finds in the pot goes back where it came from."""
    from app.apps.rpg.rules.economy import market_trade

    source = _s(row.get("from"))
    to = market_trade.payee(simulation, source, B.households_of(L.settlement_of(_world(simulation),
                                                                               _s(row.get("place_id"))))) \
        if source else ""
    return _paid_from_pot(simulation, row, to, int(row.get("coins") or 0), "the watch gives back a haul", spent)


def _work_case(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int, spent: dict[str, int]
               ) -> list[StateChange]:
    """One day's work on one case: a piece looked for, perhaps lost to a corrupt watch, and any charge it makes."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.intrigue.captives import is_held

    act_id, law_id = _s(row.get("id")), _s(row.get("law_id"))
    pieces = _pieces(simulation, row)
    evidence = [_d(piece) for piece in _l(row.get("evidence"))]
    out: list[StateChange] = []
    if pieces:
        piece = pieces[0]
        rng = rng_for(_seed(simulation), day, "undertakings:watch", stable_sub_index(f"{act_id}:{piece['source']}"))
        found = rng.randrange(100) < int(round(WATCH_IN * L.scale(simulation, law_id)))
        lost = False
        if found and L.corrupt(_world(simulation), law_id) and not row.get("lost"):
            guard = next(iter(L.guards(_world(simulation), law_id)), "")
            bribe = _paid_from_pot(simulation, row, market_trade.household_of_person(simulation, guard, ""),
                                   CORRUPT_MEALS * max(1, L.meal(simulation)), "a watchman paid to lose a piece",
                                   spent) if guard else []
            if bribe:
                out += bribe
                lost, found = True, False
        piece = {**piece, "day": day, "found": found}
        evidence.append(piece)
        out.append(OtherActMoved(act_id=act_id, evidence=[piece], lost=lost, day=day))
    known = _charged(row, evidence)
    charged = [npc for npc in known if not is_held(simulation, npc)]  # one held by others waits for the day they're free
    for npc in charged:
        out += _taken(simulation, row, npc, day)
    if charged:
        out += _returned(simulation, row, spent)
    elif not known and day - int(row.get("day") or 0) >= CLOSE_DAYS:
        out.append(OtherActMoved(act_id=act_id, state="closed", day=day))
    return out


def _doers_day(simulation: Mapping[str, Any], row: Mapping[str, Any], day: int) -> list[StateChange]:
    """The cells' days served, and those sought long enough dropped and home (never while the hero has them in tow or
    a quest needs them)."""
    from app.apps.rpg.rules.crime.wanted import escort
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.intrigue.captives import led

    out: list[StateChange] = []
    act_id = _s(row.get("id"))
    following = {_s(escort(simulation).get("npc_id")), led(simulation)}
    for npc, doer in sorted(_d(row.get("doers")).items()):
        doer = _d(doer)
        state = _s(doer.get("state"))
        if state == "held" and int(doer.get("until") or 0) <= day:
            out.append(OtherDoerMoved(act_id=act_id, npc_id=npc, state="served", day=day))
        elif (state == "sought" and day - int(doer.get("since") or 0) >= DROP_DAYS and npc not in following
              and npc not in protected(simulation)):
            out.append(OtherDoerMoved(act_id=act_id, npc_id=npc, state="dropped", day=day))
        elif state in ("free", "charged", "sought") and _d(_d(_world(simulation).get("npcs")).get(npc)).get(
                "dead") is True:
            out.append(OtherDoerMoved(act_id=act_id, npc_id=npc, state="dead", day=day))
    return out


def watch_day(simulation: Mapping[str, Any], day: int) -> list[StateChange]:
    """The law's day with other people's acts: each watch works on its oldest reported case; the cells release; the
    sought are dropped in time; a case whose every doer is accounted for is settled, and one nobody can charge is
    closed after its days."""
    from app.apps.rpg.rules.crime.others_court import findings

    out: list[StateChange] = findings(simulation, day)
    spent: dict[str, int] = {}
    worked: set[str] = set()
    for row in sorted(acts(simulation).values(), key=lambda row: (int(row.get("minute") or 0), _s(row.get("id")))):
        act_id, law_id, state = _s(row.get("id")), _s(row.get("law_id")), _s(row.get("state"))
        out += [change for change in _doers_day(simulation, row, day) if not any(
            (change.act_id, change.npc_id) == (one.act_id, one.npc_id) for one in out if one.type == change.type)]
        if state != "reported":
            continue
        free = [npc for npc, doer in _d(row.get("doers")).items() if _s(_d(doer).get("state")) == "free"]
        if not free:
            out.append(OtherActMoved(act_id=act_id, state="settled", day=day))
        elif not _watched(simulation, law_id, _s(row.get("place_id"))):
            if day - int(row.get("day") or 0) >= CLOSE_DAYS:
                out.append(OtherActMoved(act_id=act_id, state="closed", day=day))
        elif law_id not in worked:
            worked.add(law_id)
            out += _work_case(simulation, row, day, spent)
    return out


__all__ = ["charged", "pieces", "CLOSE_DAYS", "DROP_DAYS", "HELD", "HIDING", "RUN_IN", "WATCH_IN", "acts", "caught_waiting", "stopped_by_hero", "commit", "held_now",
           "hideout", "skill_of", "sought_now", "stay_days", "tick", "wanted_terms", "watch_day"]

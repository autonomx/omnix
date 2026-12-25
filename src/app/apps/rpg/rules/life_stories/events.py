"""The turning points of people's lives, read from what a turn has changed (docs/rpg/design/life-stories.md, section 4,
*Turning points*). Pure.

``made`` lists them in the turn's order, for everybody: which of them belong to a story is asked afterwards
(``record``). An event: ``{"id", "kind", "how", "day", "of", "who", "ids", "cause", "hero"}``, with what else its kind
needs. ``ids`` are the troubles, plans, loans and wishes it is about or came of: the only thing that ties it to
another. A cause is a ``kind`` and an ``id``; one with none stands by itself. ``hero`` is the hero's part
(``part``): ``sides``, ``did``, ``caused`` and the ``coins`` they put in.

Coin the hero gave toward a need is kept as well (``COIN``), and makes no chapter by itself. That a plan has begun is
no event. What the hero does between two people at odds is one (``PEACE``), but for the peace itself, which is the
end of the quarrel or of the wish for it. That a keeper short of coin has begun to shut early is one (``HOURS``); that
they stop is said by the end of the shortage.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.aspirations_book import WORDS
from app.apps.rpg.foundation.state.changes import (
    AspirationMoved, CharacterChanged, HeroPartChanged, HomeMoved, LoanChanged, PeaceMoved, StateChange, StepTaken,
    TroubleBegan, TroubleEased, TroubleSettled, UndertakingSettled, WorkChanged,
)
from app.apps.rpg.rules.life_stories import part
from app.apps.rpg.foundation.state import causes_book as causes

PLAN, OVER, NEW, WISH, LOAN = "plan", "trouble_over", "trouble_new", "wish", "loan"
HOME, WORK, CELL, DEATH, CHARACTER, COIN, FOLD = "home", "work", "cell", "death", "character", "coin", "fold"
PEACE, HOURS = "peace", "hours"
HERO = "hero"
WISH_ENDS = ("reached", "changed", "given_up", "unfulfilled")
WISHES = (*WISH_ENDS, "set_aside", "resumed", "found_nobody", "refused", "agreed", "halfway", "broken_off", "held_up")
BROKEN = ("defaulted", "seized")
PART_OF = 4  # a quarter of a loan paid back at once is news, less is not
PEACE_SIDES = {**dict.fromkeys(("ready", "refused", "lapsed", "missed", "worse", "broken"), part.FOR),
               "passed": part.AGAINST}
GIVING = ("gift", "lend_for", "answer_need")  # their coin is on the trouble itself (``TroubleEased``)


def event(kind: str, of: str, how: str, day: int, who: Sequence[str], ids: Iterable[str], cause: Mapping[str, Any],
          hero: Mapping[str, Any] | None = None, **more: Any) -> dict[str, Any]:
    return {"id": f"{kind}:{of}:{how}:{day}", "kind": kind, "how": how, "day": day, "of": of,
            "who": [npc for npc in dict.fromkeys(who) if npc and npc != HERO],
            "ids": [one for one in dict.fromkeys(ids) if one], "cause": {key: _s(cause.get(key)) for key in ("kind", "id")}
            if cause.get("kind") else {}, "hero": dict(hero or {}), **{key: value for key, value in more.items() if value not in ("", None, {})}}


def tying(cause: Mapping[str, Any]) -> str:
    """The id a cause ties by: a road is behind the troubles of a whole town, and ties nothing."""
    return "" if _s(cause.get("kind")) == causes.ROAD else _s(cause.get("id"))


def undertaking_of(simulation: Mapping[str, Any], undertaking_id: str) -> dict[str, Any]:
    """An undertaking under way or among the last ended; {} for one the game has let go."""
    from app.apps.rpg.rules.undertakings.troubles import section

    kept = section(simulation)
    return _d(_d(kept.get("live")).get(undertaking_id)) or next(
        (_d(row) for row in _l(kept.get("ended")) if _s(_d(row).get("id")) == undertaking_id), {})


def leader_of(undertaking: Mapping[str, Any]) -> str:
    for member in _l(undertaking.get("members")):
        if isinstance(member, str):
            return member  # an ended one keeps only their ids, the leader first
        if _s(_d(member).get("role")) == "leader":
            return _s(_d(member).get("npc_id"))
    return ""


def why_ids(undertaking: Mapping[str, Any]) -> list[str]:
    why = _d(undertaking.get("why"))
    return [_s(why.get("trouble")), _s(why.get("aspiration"))]


def _aimed(simulation: Mapping[str, Any], undertaking: Mapping[str, Any], trouble: Mapping[str, Any]) -> list[str]:
    """Whom it was about, besides who led it: whoever it was with or against, and whose trouble it answered."""
    aim = _d(undertaking.get("aim"))
    return [one for one in (*(_s(aim.get(key)) for key in ("with", "against", "from", "partner")),
                            _s(trouble.get("who")), _s(trouble.get("about"))) if K.is_person(simulation, one)]


def trouble_began(row: Mapping[str, Any], day: int = 0) -> dict[str, Any]:
    cause = _d(row.get("cause"))
    uid, earlier = _s(cause.get("undertaking")), _s(cause.get("trouble"))
    why: dict[str, Any] = {}
    if uid or earlier:
        why = {"kind": causes.PLAN, "id": uid} if uid else {"kind": causes.TROUBLE, "id": earlier}
    elif _s(cause.get("from")) == causes.ROAD:
        why = {"kind": causes.ROAD, "id": _s(cause.get("place"))}
    return event(NEW, _s(row.get("id")), _s(row.get("kind")), int(row.get("since") or day),
                 [_s(row.get("who")), _s(row.get("about"))], [_s(row.get("id")), uid, earlier], why,
                 what=_s(row.get("kind")), about=_s(row.get("about")), sum=int(row.get("sum") or 0),
                 why=_s(cause.get("from")))


class _Turn:
    def __init__(self, before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange]) -> None:
        from app.apps.rpg.rules.undertakings.troubles import troubles

        self.before, self.after, self.changes, self.day = before, after, list(changes), K.today(after)
        self.was = troubles(before)
        self.now = troubles(after)
        self.begun = {_s(change.trouble.get("id")): dict(change.trouble) for change in changes
                      if isinstance(change, TroubleBegan)}

    def trouble(self, trouble_id: str) -> dict[str, Any]:
        return self.now.get(trouble_id) or self.was.get(trouble_id) or self.begun.get(trouble_id) or {}

    def undertaking(self, undertaking_id: str) -> dict[str, Any]:
        """As it was before the turn, with what the hero had done in it by its end."""
        was, now = undertaking_of(self.before, undertaking_id), undertaking_of(self.after, undertaking_id)
        if not (was or now):
            return {}
        return {**now, **{key: value for key, value in was.items() if key != "hero"}, "hero": _d(now.get("hero"))
                or _d(was.get("hero"))}

    def spoiled(self, undertaking_id: str) -> set[str]:
        rows = [_d(step) for where in (self.before, self.after)
                for step in _l(undertaking_of(where, undertaking_id).get("steps"))]
        return {_s(row.get("step")) for row in rows if row.get("by_hero")} | {
            change.step_id for change in self.changes
            if isinstance(change, StepTaken) and change.undertaking_id == undertaking_id and change.by_hero}

    # -- each kind of change -------------------------------------------------------------------------------------------

    def plan(self, change: UndertakingSettled) -> dict[str, Any]:
        from app.apps.rpg.rules.undertakings.doubts import asking

        uid, row = change.undertaking_id, self.undertaking(change.undertaking_id)
        trouble = self.trouble(why_ids(row)[0])
        done = part.acts(row)
        failed = change.result not in ("worked", "partly")
        end = dict(change.cause)
        cause = {"kind": causes.LOAN, "id": _s(end.get(causes.LOAN))} if end.get(causes.LOAN) else {
            "kind": causes.GIFT, "id": _s(end.get(causes.GIFT))} if end.get(causes.GIFT) else {}
        coins = sum(int(one.get("coins") or 0) for one in done)
        by = part.caused(row, end, spoiled=self.spoiled(uid)) if failed else ""
        saw = bool(end.get("doubt")) and bool(asking(_d(undertaking_of(self.before, uid)))) \
            and _knows_plan(self.before, uid)
        return event(PLAN, uid, change.result, change.day, [leader_of(row), *_aimed(self.before, row, trouble)],
                     [uid, *why_ids(row), _s(cause.get("id")), *self.stood(row)], cause,
                     {**({"sides": part.sides(done), "did": done} if done else {}), **({"caused": by} if by else {}),
                      **({"coins": coins} if coins else {}), **({"saw": True} if saw else {})},
                     what=_s(row.get("kind")), end=end)

    def stood(self, undertaking: Mapping[str, Any]) -> list[str]:
        """What a go-between's plan was to make up between the two, by id: it is about both, whoever asked for it."""
        from app.apps.rpg.rules.undertakings.peace import stands

        if _s(undertaking.get("kind")) != "make_peace":
            return []
        return stands(self.before, leader_of(undertaking), _s(_d(undertaking.get("aim")).get("with")))

    def settled(self, change: TroubleSettled) -> dict[str, Any]:
        row, cause = self.trouble(change.trouble_id), dict(change.cause)
        hero: dict[str, Any] = {"sides": [part.FOR], "caused": "answered"} if cause.get("kind") == causes.PEACE else {}
        plan = self.undertaking(_s(cause.get("id"))) if cause.get("kind") == causes.PLAN else {}
        by = _s(_d(plan.get("aim")).get("between")) if row.get("kind") == "quarrel" else ""
        given = [one for one in self.changes if isinstance(one, HeroPartChanged) and _s(one.did.get("move")) ==
                 "answer_need" and why_ids(self.undertaking(one.undertaking_id))[0] == change.trouble_id]
        if given and not cause:  # a wrong paid back for them: the hero's own coin, with nothing else to say so
            cause = {"kind": causes.GIFT, "id": f"{causes.GIFT}:{change.trouble_id}:{change.day}"}
        if cause.get("kind") == causes.GIFT or cause.get("kind") == causes.LOAN and _hero_lent(self.after, cause):
            coins = sum(one.coins for one in self.changes if isinstance(one, TroubleEased)
                        and one.trouble_id == change.trouble_id and one.by == HERO) \
                or sum(int(one.did.get("coins") or 0) for one in given)
            hero = {"sides": [part.FOR], "caused": "answered", **({"coins": coins} if coins else {})}
        return event(OVER, change.trouble_id, change.how, change.day, [_s(row.get("who")), _s(row.get("about"))],
                     [change.trouble_id, tying(cause)], cause, hero, what=_s(row.get("kind")),
                     about=_s(row.get("about")), by=by)

    def wish(self, change: AspirationMoved) -> dict[str, Any]:
        """A turn of a wish. One of its steps (``n``, as the wish keeps it) has whom it was with and what it was about;
        where a plan brought it, it takes the place of that plan's end, with the hero's part in it."""
        from app.apps.rpg.rules.aspirations.nature import row_of

        step = dict(change.step)
        kept = _d(row_of(self.after, change.npc_id))
        n = next((int(one.get("n") or 0) for one in map(_d, reversed(_l(kept.get("steps"))))
                  if (one.get("how"), one.get("day")) == (change.turn, change.day)), 0) if kept.get("id") == change.id else 0
        if step:
            uid, other, by = _s(step.get("undertaking")), _s(step.get("with")), _s(step.get("hero"))
            hero = {"sides": [part.FOR], **({"caused": by} if change.turn == "agreed" else {})} if by else {}
            if uid:
                done = part.acts(self.undertaking(uid))
                hero = {"sides": part.sides(done), "did": done} if done else hero
            out = event(WISH, change.id, change.turn, change.day, [change.npc_id, other],
                        [change.id, uid, _s(step.get("lesson")), _s(step.get("trouble"))], {}, hero, what=change.wants,
                        to=dict(change.of or {}), n=n, need=_s(step.get("need")), trouble=_s(step.get("trouble")),
                        plan=uid, by=by, reason=_s(step.get("why")), **{"with": other})
            return {**out, "id": f"{out['id']}:{n}"}
        plans = [one.undertaking_id for one in self.changes if isinstance(one, UndertakingSettled)
                 and why_ids(self.undertaking(one.undertaking_id))[1] == change.id]
        cause = {"kind": causes.PLAN, "id": plans[-1]} if plans else {}
        hero = {}
        if change.turn == "reached" and (pair := self.made_peace(change.id)):
            cause, hero = {"kind": causes.PEACE, "id": pair}, {"sides": [part.FOR], "caused": "answered"}
        word = _s(change.cause.get("hero"))
        if word in WORDS:  # talked out of it, or told to go on
            hero = {"sides": [part.FOR if word == WORDS[0] else part.AGAINST], "caused": word}
        return event(WISH, change.id, change.turn, change.day, [change.npc_id],
                     [change.id, _s(_d(change.because).get("after")), *plans, tying(cause)], cause, hero,
                     what=change.wants, to=dict(change.of or {}), n=n, by=word if word in WORDS else "")

    def made_peace(self, of: str) -> str:
        """The two the hero has just made peace between, where this wish stood between them; ''."""
        from app.apps.rpg.rules.undertakings.peace import pair_id

        return next((pair_id(one.npc_id, one.other_id) for one in self.changes if isinstance(one, PeaceMoved)
                     and one.turn == "mended" and of in one.over), "")

    def peace(self, change: PeaceMoved) -> dict[str, Any]:
        """What came of the hero's trying between two, short of the peace itself, or of what they passed on."""
        from app.apps.rpg.rules.undertakings.peace import pair_id

        return event(PEACE, pair_id(change.npc_id, change.other_id), change.turn, change.day,
                     [change.npc_id, change.other_id], change.over, {}, {"sides": [PEACE_SIDES[change.turn]]})

    def character(self, change: CharacterChanged) -> dict[str, Any]:
        because = _d(change.because)
        came = _s(because.get("cause"))
        return event(CHARACTER, change.npc_id, _s(change.trait or change.leaning), change.day, [change.npc_id],
                     [came, came.removeprefix("act:")], {}, was=change.was, now=change.now, because=dict(because))

    def loans(self) -> list[dict[str, Any]]:
        """Each loan with the hero that is new, repaid or broken, a good part of it paid back, or its day missed: not
        a week's interest, nor a few coins of it."""
        from app.apps.rpg.rules.economy.credit import loans

        was, now, out = loans(self.before), loans(self.after), []
        for loan_id in dict.fromkeys(change.loan_id for change in self.changes if isinstance(change, LoanChanged)):
            row = now.get(loan_id) or {}
            lent, state = _s(row.get("lender")) == HERO, _s(row.get("state"))
            npc = _s(row.get("borrower_id" if lent else "lender_id"))
            if not npc or not lent and _s(row.get("borrower")) != HERO:
                continue
            new = loan_id not in was
            how, paid = "made" if new else "broken" if state in BROKEN else state, 0
            if not new and state == _s(was[loan_id].get("state")):
                paid = int(was[loan_id].get("owed") or 0) - int(row.get("owed") or 0)
                if paid > 0 and paid * PART_OF >= int(row.get("principal") or 0):
                    how = "part"
                elif _s(row.get("told")) and not _s(was[loan_id].get("told")):
                    how, paid = "missed", 0
                else:
                    continue
            hero = {"sides": [part.FOR], "coins": int(row.get("principal") or 0)} if lent and new else {}
            out.append(event(LOAN, loan_id, how, self.day, [npc],
                             [loan_id, _s(row.get("trouble"))], {}, hero, by=HERO if lent else npc,
                             sum=paid or int(row.get("principal") or 0), due=int(row.get("due") or 0)))
        return out

    def coin(self) -> list[dict[str, Any]]:
        """What the hero gave toward a need and didn't cover it with."""
        over = {_s(one.cause.get("id")) for one in self.changes if isinstance(one, TroubleSettled)}
        out = [event(COIN, one.trouble_id, _s(one.cause.get("id")), one.day, [_s(self.trouble(one.trouble_id).get("who"))],
                     [one.trouble_id], one.cause, {"sides": [part.FOR], "coins": one.coins}, sum=one.coins)
               for one in self.changes if isinstance(one, TroubleEased) and one.by == HERO
               and one.cause.get("kind") == causes.GIFT and _s(one.cause.get("id")) not in over]
        for one in self.changes:
            if isinstance(one, HeroPartChanged) and one.did.get("coins") and one.did.get("move") not in GIVING \
                    and part.side_of(one.did) == part.FOR:
                row = self.undertaking(one.undertaking_id)
                out.append(event(COIN, one.undertaking_id, _s(one.did.get("step")) or "pot", one.day, [leader_of(row)],
                                 [one.undertaking_id, *why_ids(row)], {},
                                 {"sides": [part.FOR], "coins": int(one.did["coins"])}, sum=int(one.did["coins"])))
        return out


def _knows_plan(simulation: Mapping[str, Any], undertaking_id: str) -> bool:
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return bool(known_facts(simulation, undertaking_id))


def _hero_lent(simulation: Mapping[str, Any], cause: Mapping[str, Any]) -> bool:
    from app.apps.rpg.rules.economy.credit import loans

    return _s(_d(loans(simulation).get(_s(cause.get("id")))).get("lender")) == HERO


def held(simulation: Mapping[str, Any]) -> dict[str, str]:
    """Who the cells hold, by other people's acts or because the hero brought them in, and where."""
    from app.apps.rpg.rules.crime.others import held_now
    from app.apps.rpg.rules.crime.wanted import delivered

    brought = {npc: _s(row.get("place_id")) for npc, row in delivered(simulation).items()}
    return {**brought, **held_now(simulation, K.today(simulation))}


def _of_people(turn: _Turn, people: Iterable[str]) -> list[dict[str, Any]]:
    """Cells and deaths, by who is held and who is dead before the turn and after it. ``people`` are those a story is
    about: a death also counts when it is of their close kin."""
    was, now = held(turn.before), held(turn.after)
    out = [event(CELL, npc, "in" if npc in now else "out", turn.day, [npc], [], {}, at=now.get(npc) or was.get(npc))
           for npc in sorted(set(was) ^ set(now))]
    whose: dict[str, dict[str, str]] = {}
    for person in sorted(people):
        for one, tie in {person: "", **K.close_kin(turn.before, person)}.items():
            whose.setdefault(one, {})[person] = tie
    for npc, ties in sorted(whose.items()):
        if K.is_person(turn.before, npc) and K.alive(turn.before, npc) and not K.alive(turn.after, npc):
            out.append(event(DEATH, npc, "died", turn.day, [npc], [], {}, kin={k: v for k, v in ties.items() if v}))
    return out


def _shut_early(turn: _Turn) -> list[dict[str, Any]]:
    """Whose counter has begun to shut early for want of coin (``economy/early``)."""
    from app.apps.rpg.rules.economy.early import closing

    was, now = closing(turn.before), closing(turn.after)
    return [event(HOURS, npc, "shorter", turn.day, [npc], [row["trouble"]], {}, trouble=row["trouble"])
            for npc, row in sorted(now.items()) if _d(was.get(npc)).get("trouble") != row["trouble"]]


def made(before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange],
         people: Iterable[str] = ()) -> list[dict[str, Any]]:
    """What happened in the turn that may be a turning point in somebody's life."""
    turn = _Turn(before, after, changes)
    out: list[dict[str, Any]] = turn.coin() + turn.loans()
    for change in changes:
        if isinstance(change, UndertakingSettled):
            out.append(turn.plan(change))
        elif isinstance(change, TroubleSettled):
            out.append(turn.settled(change))
        elif isinstance(change, TroubleBegan):
            out.append(trouble_began(change.trouble, turn.day))
        elif isinstance(change, AspirationMoved) and change.turn in WISHES and not change.cause.get("died"):
            out.append(turn.wish(change))
        elif isinstance(change, PeaceMoved) and change.turn in PEACE_SIDES:
            out.append(turn.peace(change))
        elif isinstance(change, HomeMoved):
            out.append(event(HOME, change.npc_id, "moved", change.day, [change.npc_id], [tying(change.cause)],
                             change.cause, to=change.settlement, left=change.from_settlement))
        elif isinstance(change, WorkChanged):
            row = _d(change.row)
            out.append(event(WORK, change.npc_id, _s(row.get("what")) or "none", int(row.get("since") or turn.day),
                             [change.npc_id], [tying(change.cause)], change.cause, at=_s(row.get("where")),
                             to=_s(row.get("for"))))
        elif isinstance(change, CharacterChanged):
            out.append(turn.character(change))
    told = {(_s(one.get("plan")), one["of"]) for one in out if one["kind"] == WISH and one.get("plan")}
    out = [one for one in out if one["kind"] != PLAN or not any((one["of"], wish) in told for wish in one["ids"])]
    return [*out, *_shut_early(turn), *_of_people(turn, people)]


__all__ = ["CELL", "CHARACTER", "COIN", "DEATH", "FOLD", "HERO", "HOME", "HOURS", "LOAN", "NEW", "OVER", "PEACE", "PLAN",
           "WISH", "WISH_ENDS", "WORK", "event", "held", "leader_of", "made", "trouble_began", "tying", "undertaking_of", "why_ids"]

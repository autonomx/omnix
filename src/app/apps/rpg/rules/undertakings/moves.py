"""The hero's moves in what someone is up to (docs/rpg/design/undertakings.md, sections 9 and 10). Pure.

Each move needs what its row of section 9 says, and takes its turn only when it can be made; one that can't refuses
with the reason and no turn. Every move goes through ``move``, whichever way it was asked for: the card's buttons, or
(later) typed words read into the same moves. What the hero did is kept with their part (``HeroPartChanged.did``),
for what follows to read: the window reads a warning, what the law was told and a step spoiled; ``accomplice``
(step 5) reads the steps the hero helped.

Built here: ``ask_in``, ``help``, ``spoil``, ``advise``, ``ask_about``, ``warn``, ``inform``, ``turn``,
``answer_need``, ``threaten``, ``leave``, and ``answer`` (a doubt struck out), with ``listen`` in
``rules/undertakings/finding.py`` and the day's own (*be there*, *do it now*, *stop them*, the share and the bag) in
``rules/undertakings/played.py``. *Do it first* is the hero's own crime or purchase by its own rules; what it leaves
the plan is the window's (``kinds/burgle.at_window``). *Take it over* waits for the ties between people
(social-life.md), since it compares the hero's standing among the members with their leader's.

**Being told** (section 8) is ``told``, a consequence step: a member who trusts the hero far enough and has just
spoken with them brings it up and asks them in.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.changes import (
    DialogueExchanged,
    DoubtAnswered,
    HeroPartChanged,
    MemberChanged,
    OtherActMoved,
    PlanChanged,
    PurseChanged,
    StateChange,
    StepTaken,
    TroubleSettled,
    UndertakingEnded,
    UndertakingLearned,
    UndertakingSettled,
)
from app.apps.rpg.rules.undertakings import doubts as D
from app.apps.rpg.rules.undertakings import figures as F

DAY = 1440
MOVES = ("ask_in", "help", "spoil", "advise", "ask_about", "warn", "inform", "turn", "answer_need", "threaten",
         "leave", "answer")
HELPED = ("look_over", "get_tool", "find_place", "raise_sum")  # the steps the hero can do in a member's place
IN = ("invited", "taking_part")
REFUSAL_DAYS = 7  # a member asked in and refusing gives the same answer this long


@dataclass(frozen=True)
class Moved:
    changes: list[StateChange] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    refused: bool = False
    rolls: tuple[dict[str, Any], ...] = ()


def _no(line: str) -> Moved:
    return Moved([], [line], refused=True)


# -- what the move reads --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _At:
    """One move's world: the undertaking, the hero's part, who is here, the day and minute."""
    simulation: Mapping[str, Any]
    undertaking_id: str
    row: dict[str, Any]
    here: frozenset[str]
    minute: int
    turn_key: str

    @property
    def day(self) -> int:
        return self.minute // DAY

    @property
    def part(self) -> str:
        return _s(_d(self.row.get("hero")).get("part")) or "none"

    @property
    def members(self) -> list[str]:
        return D.members(self.row)

    def did(self, move: str, **more: Any) -> dict[str, Any]:
        return {"move": move, **{key.rstrip("_"): value for key, value in more.items()
                                 if value not in ("", None, [], {}, 0, False)}}

    def hero(self, move: str, *, part: str = "", by: str = "", **more: Any) -> HeroPartChanged:
        return HeroPartChanged(undertaking_id=self.undertaking_id, part=part or self.part, by=by,
                               did=self.did(move, **more), day=self.day)

    def event(self, move: str) -> str:
        return f"{move}:{self.turn_key or self.minute}"


def _at(simulation: Mapping[str, Any], undertaking_id: str, turn_key: str) -> _At | None:
    from app.apps.rpg.rules import ambient_talk, routines
    from app.apps.rpg.rules.undertakings.finding import known
    from app.apps.rpg.rules.undertakings.steps import live

    row = live(simulation).get(undertaking_id)
    if row is None or undertaking_id not in known(simulation):
        return None
    minute = routines.clock(simulation)
    pool = ambient_talk.people_here(simulation, routines.hero_location(simulation), minute, hearing="room",
                                    addressee="").pool
    return _At(simulation, undertaking_id, dict(row), frozenset(pool), minute, turn_key)


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.undertakings.finding import person_name

    return person_name(simulation, npc_id)


def _has(at: _At, fact: str) -> bool:
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return any(_s(row.get("fact")) == fact for row in known_facts(at.simulation, at.undertaking_id))


def _believed(at: _At) -> bool:
    """A fact the hero has from two sources or their own eyes: what a warning can be shown with."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return any(_s(row.get("state")) == "confirmed" or _s(row.get("how")) == "seen"
               for row in known_facts(at.simulation, at.undertaking_id))


def _told(at: _At) -> dict[str, Any]:
    """What the hero would tell someone: each fact's latest value, ``who`` as everyone named, ``when`` a minute."""
    from app.apps.rpg.rules.undertakings.finding import known_facts

    out: dict[str, Any] = {}
    for row in known_facts(at.simulation, at.undertaking_id):
        fact, value = _s(row.get("fact")), _s(row.get("value"))
        if fact == "who":
            out["who"] = sorted({*_l(out.get("who")), value})
        else:
            out[fact] = value
    return out


def _tells(at: _At, npc: str, facts: Sequence[str]) -> list[StateChange]:
    """What a member tells the hero of it: each of ``facts`` as it is, but the day as a doubting member gives it."""
    from app.apps.rpg.rules.undertakings.finding import facts_of

    there = facts_of(at.simulation, at.row)
    out: list[StateChange] = []
    for fact in facts:
        for value in there.get(fact, [])[:1] if fact != "who" else there.get(fact, []):
            if fact == "when" and D.false_when(at.row, npc) is not None:
                value = str(D.false_when(at.row, npc))
            out.append(UndertakingLearned(undertaking_id=at.undertaking_id, fact=fact, value=value, how="told",
                                          source=npc, day=at.day))
    return out


def _trust(at: _At, npc: str) -> int:
    from app.apps.rpg.rules.dialogue.disposition import trust_of

    return trust_of(at.simulation, npc)


def _check(at: _At, kind: str, target: str, difficulty: int) -> Any:
    from app.apps.rpg.rules.checks import check

    return check(at.simulation, kind, target, turn_key=at.turn_key or at.event(kind), difficulty=difficulty,
                 second_chance=True)


def _passed(tried: Any) -> bool:
    return tried.band in ("strong", "success", "cost")


def _step(at: _At, step_id: str) -> dict[str, Any]:
    return next((dict(_d(row)) for row in _l(at.row.get("steps")) if _s(_d(row).get("step")) == step_id), {})


def _member_here(at: _At, target: str) -> str:
    """The member asked for, when they are here; "" otherwise."""
    return target if target in at.members and target in at.here else ""


def _only_knows(at: _At, target: str) -> str:
    """Why they won't do it with whoever they take the hero for (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.intrigue.gate import only_knows

    return only_knows(at.simulation, target)


def _ended(at: _At, result: str, cause: Mapping[str, Any]) -> list[StateChange]:
    """It ends now, by the hero's hand: its kind gives back what its pot raised, else it ends when its pot is empty."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.undertakings.kinds import venture

    if at.row.get("end"):
        return []
    pot = _s(at.row.get("pot"))
    have = _book.cash_of(market_trade.book_of(at.simulation), pot) if pot else 0
    if _s(at.row.get("kind")) == venture.KIND:
        return venture.ended({**at.row, "hero": _d(at.row.get("hero"))}, at.day, result, cause, have,
                             _s(at.row.get("settlement")))
    settled = UndertakingSettled(undertaking_id=at.undertaking_id, result=result, cause=dict(cause), day=at.day)
    return [settled, *([] if have else [UndertakingEnded(undertaking_id=at.undertaking_id, day=at.day)])]


# -- the moves ------------------------------------------------------------------------------------------------------

def ask_in(at: _At, target: str) -> Moved:
    """Ask a member to be let in: a lawful plan takes anyone not distrusted, a lawless one someone trusted; a member
    who doubts the hero takes nobody. A refusal is remembered, and a lawless one is a doubt."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.finding import lawless, words
    from app.apps.rpg.rules.undertakings.played import against_hero

    npc = _member_here(at, target)
    if against_hero(at.row):
        return _no("It is aimed at you.")
    if at.part == "taking_part":
        return _no("You are in it already.")
    if at.part == "excluded":
        return _no("They want nothing more to do with you.")
    if not npc:
        return _no("None of them is here to ask.")
    if stranger := _only_knows(at, npc):
        return _no(stranger)
    if not (_has(at, "what") or _has(at, "who")):
        return _no("You know too little of it to ask to be let in.")
    name = _name(at.simulation, npc)
    hero = _d(at.row.get("hero"))
    if any(_s(_d(one).get("move")) == "ask_in" and _d(one).get("refused") and _s(_d(one).get("with")) == npc
           and at.day - int(_d(one).get("day") or 0) < REFUSAL_DAYS for one in _l(hero.get("did"))):
        return _no(f"{name} has given you their answer.")
    bar = F.ASK_IN_TRUST if lawless(at.row) else 0
    if at.part == "invited" or (_trust(at, npc) >= bar and D.held(at.row, npc) == 0):
        tells = _tells(at, npc, ("what", "who", "where", "when"))
        told_of = {_s(change.fact): _s(change.value) for change in tells if isinstance(change, UndertakingLearned)}
        now = routines.clock(at.simulation)
        of_it = ", ".join(words(at.simulation, fact, told_of[fact], now=now) for fact in ("what", "where", "when")
                          if told_of.get(fact))
        return Moved([at.hero("ask_in", part="taking_part", by=npc, with_=npc), *tells],
                     [f"{name} lets you in on it" + (f": {of_it}." if of_it else ".")])
    doubt = D.raised(at.row, npc, "refused", at.event("ask_in"), at.day) if lawless(at.row) else []
    return Moved([at.hero("ask_in", with_=npc, refused=True), *doubt], [f"{name} won't have you in it."])


HELPED_WITH = {"look_over": "You look the place over for {who}.", "get_tool": "You get what {who} needs for it.",
               "find_place": "You find a pitch for {who}'s stall."}


def _wanted(at: _At) -> int:
    """What its pot still wants, in copper: a stall's sum is its own; one raised for a trouble, what hasn't been found
    for it."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.undertakings import need
    from app.apps.rpg.rules.undertakings.kinds import raise_coin, talk

    trouble = talk.trouble_of(at.simulation, at.row)
    holds = need.unfound(trouble) if _s(at.row.get("kind")) == raise_coin.KIND and trouble else int(
        _d(at.row.get("aim")).get("sum") or 0)
    return max(0, holds - _book.cash_of(market_trade.book_of(at.simulation), _s(at.row.get("pot"))))


def help_step(at: _At, step_id: str, money: str | None = None) -> Moved:
    """Do one of its steps in its person's place: an hour where it is done, or coin toward its sum. ``money`` is the
    sum as a typed line words it: "" asks how much. The button (None) gives what is wanted, or all the hero has."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.undertakings.steps import _noticed, gave

    if at.part != "taking_part":
        return _no("You aren't in it.")
    step = _step(at, step_id)
    if _s(step.get("does")) not in HELPED or _s(step.get("state")) not in ("planned", "under_way"):
        return _no("There is nothing of it for you to do.")
    if _s(step.get("does")) == "raise_sum":
        from app.apps.rpg.rules.economy.credit import money_of, whole_sum

        pot, wanted, held = _s(at.row.get("pot")), _wanted(at), purse(at.simulation)
        paid = min(wanted, held)
        if paid <= 0:
            return _no("You have no coin to put toward it." if wanted > 0 else "Its sum is raised already.")
        if money is not None and not whole_sum(money):
            named = money_of(at.simulation, money)
            if named <= 0:
                return _no(f"How much would you put toward it? It wants {coins(wanted, at.simulation)} more.")
            if named > held:
                return _no(f"You have {coins(held, at.simulation)}, not {coins(named, at.simulation)}.")
            paid = min(paid, named)
        return Moved([PurseChanged(delta_copper=-paid, reason=f"stake:{at.undertaking_id}", counterparty=pot),
                      at.hero("help", step=step_id, coins=paid)],
                     [f"You put {coins(paid, at.simulation)} toward it."])
    place = _s(step.get("at"))
    if routines.hero_location(at.simulation) != place:
        return _no(f"That is done at {_place(at, place)}.")
    where = routines.whereabouts(at.simulation, at.minute, since=at.minute)
    seen = _noticed(at.simulation, at.undertaking_id, step, at.minute, where)
    return Moved([StepTaken(undertaking_id=at.undertaking_id, step_id=step_id, state="done", minute=at.minute,
                            gave=gave(step, at.row), seen_by=tuple(seen), by_hero=True),
                  at.hero("help", step=step_id)],
                 [HELPED_WITH.get(_s(step.get("does")), "You see to it for {who}.").format(who=_name(at.simulation, _s(step.get("who"))))])


def _place(at: _At, place: str) -> str:
    from app.apps.rpg.rules.undertakings.finding import words

    return words(at.simulation, "where", place, now=at.minute) or "another place"


def spoil(at: _At, step_id: str) -> Moved:
    """Do a step so it will fail them: unseen, it looks done to them until the day; a member there may see it."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.steps import gave

    if at.part != "taking_part":
        return _no("You aren't in it.")
    step = _step(at, step_id)
    if _s(step.get("does")) not in HELPED[:3] or _s(step.get("state")) != "planned":
        return _no("There is nothing of it you could spoil.")
    if routines.hero_location(at.simulation) != _s(step.get("at")):
        return _no(f"That is done at {_place(at, _s(step.get('at')))}.")
    watching = sorted(set(at.members) & at.here)
    spoiled = StepTaken(undertaking_id=at.undertaking_id, step_id=step_id, state="spoiled", minute=at.minute,
                        gave=gave(step, at.row), by_hero=True)
    if not watching:
        return Moved([spoiled, at.hero("spoil", step=step_id)], ["You do it so it will fail them."])
    tried = _check(at, "sneak", "", F.SPOIL_DIFFICULTY + 2 * len(watching))
    if _passed(tried):
        return Moved([*tried.changes, spoiled, at.hero("spoil", step=step_id)],
                     [*tried.lines, "You do it so it will fail them, and nobody sees."], rolls=tried.rolls)
    failed = StepTaken(undertaking_id=at.undertaking_id, step_id=step_id, state="failed", minute=at.minute,
                       by_hero=True)
    names = ", ".join(_name(at.simulation, npc) for npc in watching)
    return Moved([*tried.changes, failed, at.hero("spoil", step=step_id, seen=True),
                  *D.raised_by(at.row, watching, "spoiled", at.event("spoil"), at.day)],
                 [*tried.lines, f"{names} see what you have done to it."], rolls=tried.rolls)


def advise(at: _At, choice: str) -> Moved:
    """Advise its leader to do it a night later or earlier: taken from someone in it they trust, and the idea is the
    hero's from then on."""
    if at.part != "taking_part":
        return _no("You aren't in it.")
    window = _d(at.row.get("window"))
    head = D.leader(at.row)
    if not window or at.row.get("end") or window.get("waiting") or window.get("open") or window.get("hero_away"):
        return _no("There is no day of it left to change.")
    if choice not in ("later", "earlier"):
        return _no("Say whether it should be later or earlier.")
    if head not in at.here:
        return _no("The one who leads it isn't here.")
    if stranger := _only_knows(at, head):
        return _no(stranger)
    shift = DAY if choice == "later" else -DAY
    start, end = int(window.get("from") or 0) + shift, int(window.get("to") or 0) + shift
    last = max((int(_d(step).get("to") or 0) for step in _l(at.row.get("steps"))
                if _s(_d(step).get("state")) == "planned"), default=0)
    name = _name(at.simulation, head)
    if start <= max(at.minute + 60, last):
        return _no("It can't be done any sooner than it is.")
    if _trust(at, head) < F.ADVISE_TRUST or D.held(at.row, head):
        return Moved([at.hero("advise", choice=choice, refused=True)], [f"{name} won't change it on your word."])
    moved = {**window, "from": start, "to": end, "idea": "hero"}
    return Moved([PlanChanged(undertaking_id=at.undertaking_id, window=moved, by="hero"),
                  at.hero("advise", choice=choice), *_tells(at, head, ("when",))],
                 [f"{name} takes your advice: a night {choice}."])


# What a member's next fact is told as: "Veda Hollin tells you why: being short of coin."
MORE = {"who": "who is in it", "what": "what it is", "where": "where", "when": "when", "why": "why",
        "how": "what comes next"}


def ask_about(at: _At, target: str) -> Moved:
    """Ask someone about it: a member tells one more fact (as they give it), someone who saw a step who it was. A
    lawless member asked by someone not in it won't say, and a third question in a day is a doubt."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.undertakings.finding import lawless, next_fact, words

    if target not in at.here:
        return _no("They aren't here to ask.")
    name = _name(at.simulation, target)
    asked = sum(1 for one in _l(_d(at.row.get("hero")).get("did")) if _s(_d(one).get("move")) == "ask_about"
                and int(_d(one).get("day") or 0) == at.day)
    if target in at.members:
        many = D.raised(at.row, target, "asked", at.event("ask_about"), at.day) if asked >= F.QUESTIONS_A_DAY else []
        if at.part not in IN and lawless(at.row):
            return Moved([at.hero("ask_about", with_=target, refused=True),
                          *(many or D.raised(at.row, target, "asked", at.event("ask_about"), at.day))],
                         [f"{name} won't talk about it."])
        fact, _value = next_fact(at.simulation, at.undertaking_id, at.row)
        if not fact:
            return _no(f"{name} has told you all there is to tell.")
        told_of = _tells(at, target, (fact,))[:1]
        more = words(at.simulation, fact, _s(told_of[0].value), now=routines.clock(at.simulation)) if told_of else ""
        return Moved([at.hero("ask_about", with_=target), *told_of, *many],
                     [f"{name} tells you {MORE[fact]}: {more}." if more else f"{name} tells you a little more."])
    for step in map(_d, _l(at.row.get("steps"))):
        who = _s(step.get("who"))
        if target in _l(step.get("seen_by")) and not any(
                _s(row.get("fact")) == "who" and _s(row.get("value")) == who for row in _known(at)):
            return Moved([at.hero("ask_about", with_=target),
                          UndertakingLearned(undertaking_id=at.undertaking_id, fact="who", value=who, how="told",
                                             source=target, day=at.day)],
                         [f"{name} has seen something, and tells you who."])
    return _no(f"{name} knows nothing of it.")


def _known(at: _At) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.undertakings.finding import known_facts

    return known_facts(at.simulation, at.undertaking_id)


def affected(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    """Who it would land on: a strongbox's owner and the household of its place."""
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules.crime.law import world_of

    place = _s(_d(row.get("aim")).get("place"))
    if not place or _s(row.get("kind")) not in ("burgle", "sabotage"):
        return []
    owner = P.box_owner(simulation, place)
    return sorted({npc for npc in (owner, *P.household(world_of(simulation), place)) if npc})


def warn(at: _At, target: str) -> Moved:
    """Warn the one it would land on: believed by their trust or by a fact the hero can show; then they see to it,
    and whoever of the plan's people is there knows."""
    if not (_has(at, "what") or _has(at, "where")):
        return _no("You know too little of it to warn anyone.")
    if target not in affected(at.simulation, at.row):
        return _no("There is nobody it would land on to warn.")
    if target not in at.here:
        return _no("They aren't here to warn.")
    aim = _d(at.row.get("aim"))
    name = _name(at.simulation, target)
    if aim.get("warned"):
        return _no(f"{name} has been warned already.")
    from app.apps.rpg.rules.dialogue.disposition import trust_met

    if trust_met(at.simulation, target) < F.WARN_TRUST and not _believed(at):
        return Moved([at.hero("warn", with_=target, believed=False)], [f"{name} doesn't believe you."])
    watching = sorted(set(at.members) & at.here)
    return Moved([PlanChanged(undertaking_id=at.undertaking_id, aim={**aim, "warned": {"day": at.day, "by": target}},
                              by="hero"),
                  at.hero("warn", with_=target, believed=True),
                  *D.raised_by(at.row, watching, "warned", at.event("warn"), at.day)],
                 [f"{name} believes you, and means to see to it."])


def inform(at: _At, target: str, *, price: bool = False) -> Moved:
    """Tell the watch: they act on what the hero told them, right or wrong (the window reads it); after the act, it is
    a piece of evidence. A price can be asked, once. A member there sees the hero with the law."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins

    from app.apps.rpg.rules.undertakings.finding import lawless

    if not lawless(at.row):
        return _no("There is nothing in it for the watch.")
    world = L.world_of(at.simulation)
    law = L.law_of_guard(world, target)
    if not law or law != L.law_at(at.simulation, _s(_d(at.row.get("window")).get("at"))
                                  or _s(_d(at.row.get("aim")).get("place"))):
        return _no("They are not the law here.")
    if target not in at.here:
        return _no("They aren't here to tell.")
    told = _told(at)
    if len(_known(at)) < F.INFORM_FACTS:
        return _no("You know too little of it for the watch to act on.")
    name = _name(at.simulation, target)
    changes: list[StateChange] = []
    lines = [f"{name} hears you out."]
    paid_before = any(_s(_d(one).get("move")) == "inform" and _d(one).get("paid")
                      for one in _l(_d(at.row.get("hero")).get("did")))
    paid = 0
    if price and not paid_before:
        treasury = _book.treasury_of(_s(at.row.get("settlement")))
        book = market_trade.book_of(at.simulation)
        from app.apps.rpg.rules.undertakings.troubles import _meal

        paid = min(F.INFORM_PRICE_MEALS * _meal(at.simulation),
                   _book.cash_of(book, treasury) if _book.part_of(book, treasury) else 0)
        if paid:
            changes.append(PurseChanged(delta_copper=paid, reason="an informer's price", counterparty=treasury))
            lines.append(f"{name} pays you {coins(paid, at.simulation)} for it.")
    act_id = _s(_d(_d(at.row.get("end")).get("cause")).get("act"))
    if act_id and told.get("who"):
        changes.append(OtherActMoved(act_id=act_id, day=at.day, evidence=[
            {"kind": "told", "source": "hero", "day": at.day, "found": True,
             "points": {npc: "name" for npc in _l(told.get("who"))}}]))
    watching = sorted((set(at.members) & at.here) - {target})
    changes += [at.hero("inform", with_=target, told=told, paid=paid),
                *D.raised_by(at.row, watching, "seen_with_law", at.event("inform"), at.day)]
    return Moved(changes, lines)


def turn(at: _At, target: str) -> Moved:
    """Talk a member round, alone with them: they say what it was and want no more of it, and without its leader it
    is over; if not, they know what the hero tried."""
    from app.apps.rpg.rules.undertakings.bent import character_of

    npc = _member_here(at, target)
    if not npc:
        return _no("None of them is here.")
    if stranger := _only_knows(at, npc):
        return _no(stranger)
    if (set(at.members) & at.here) - {npc}:
        return _no("Not with the others there.")
    name = _name(at.simulation, npc)
    greed = character_of(at.simulation, npc).trait("greed")
    tried = _check(at, "persuade", npc, F.TURN_DIFFICULTY + 2 * max(0, greed - 3))
    if not _passed(tried):
        return Moved([*tried.changes, at.hero("turn", with_=npc, refused=True),
                      *D.raised(at.row, npc, "turning", at.event("turn"), at.day)],
                     [*tried.lines, f"{name} hears you out, and says nothing."], rolls=tried.rolls)
    out: list[StateChange] = [*tried.changes, *_tells(at, npc, ("what",)),
                              MemberChanged(undertaking_id=at.undertaking_id, npc_id=npc, joined=False, day=at.day),
                              at.hero("turn", with_=npc)]
    if npc == D.leader(at.row) or not set(at.members) - {npc}:
        out += _ended(at, "stopped", {"turned": npc})
    return Moved(out, [*tried.lines, f"{name} wants no more of it."], rolls=tried.rolls)


def answer_need(at: _At, target: str) -> Moved:
    """Mend what it was for: a debt paid to whoever is owed, a shortfall made up. The trouble is over, and the plan
    with it."""
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins, purse
    from app.apps.rpg.rules.undertakings import need
    from app.apps.rpg.rules.undertakings.troubles import troubles

    trouble = _d(troubles(at.simulation).get(_s(_d(at.row.get("why")).get("trouble"))))
    if not _has(at, "why") and _s(trouble.get("about")) != "hero":  # a wrong of the hero's own, they know of
        return _no("You don't know what it is for.")
    wrong = _s(trouble.get("kind")) == "wronged" and _s(trouble.get("about")) == "hero"
    if trouble.get("state") != "open" or not (_s(trouble.get("kind")) in ("owes", "short")
                                              or wrong and int(trouble.get("sum") or 0)):
        return _no("That isn't something coin can mend.")
    who = _s(trouble.get("who"))
    if target != who or who not in at.here:
        return _no("The one it is for isn't here.")
    if stranger := _only_knows(at, who):
        return _no(stranger)
    counted = not wrong  # what has been found and raised counts toward it
    cost = need.still_needed(at.simulation, trouble) if counted else int(trouble.get("sum") or 0)
    if cost <= 0:
        return _no("Its sum is raised already.")
    if purse(at.simulation) < cost:
        return _no(f"It would take {coins(cost, at.simulation)}, more than you carry.")
    to = _s(trouble.get("about")) if _s(trouble.get("kind")) == "owes" else who  # a wrong: paid back to them
    account = market_trade.household_of_person(at.simulation, to, "") or "outside"
    said = f"You see to what {_name(at.simulation, who)} needed, and the need for it is gone."
    if counted:
        eased, over = need.covered(at.simulation, trouble, cost, by="hero", kind="gift",
                                   cause_id=f"gift:{_s(trouble.get('id'))}:{at.turn_key or at.day}", day=at.day)
        return Moved([PurseChanged(delta_copper=-cost, reason="a need answered", counterparty=account), *eased,
                      at.hero("answer_need", with_=who, coins=cost), *over], [said])
    return Moved([PurseChanged(delta_copper=-cost, reason="a need answered", counterparty=account),
                  TroubleSettled(trouble_id=_s(trouble.get("id")), how="answered", day=at.day),
                  at.hero("answer_need", with_=who, coins=cost),
                  *_ended(at, "stopped", {"need_answered": _s(trouble.get("id"))})],
                 [said])


def threaten(at: _At, target: str) -> Moved:
    """Threaten to tell what the hero knows of a member's part in a lawless plan: a careful one pays to keep it quiet,
    a hot one won't be bought; either way they hold it against the hero (a trouble with the hero as its subject)."""
    from app.apps.rpg.foundation.state import coin_book as _book
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.undertakings.bent import character_of
    from app.apps.rpg.rules.undertakings.finding import lawless
    from app.apps.rpg.rules.undertakings.troubles import _meal, grudge as held

    npc = _member_here(at, target)
    if not lawless(at.row):
        return _no("There is nothing in it anyone would pay to keep quiet.")
    if not npc:
        return _no("None of them is here.")
    if not _has(at, "what") or not any(_s(row.get("fact")) == "who" and _s(row.get("value")) == npc
                                       for row in _known(at)):
        return _no("You know too little of their part in it.")
    name = _name(at.simulation, npc)
    character = character_of(at.simulation, npc)
    grudge = held(at.simulation, at.row, npc, why="threat", day=at.day, key=at.turn_key or str(at.minute))
    if character.trait("temper") >= 4 or character.trait("caution") < 3:
        return Moved([at.hero("threaten", with_=npc, refused=True), *grudge], [f"{name} tells you to do your worst."])
    book = market_trade.book_of(at.simulation)
    want = F.THREAT_MEALS * _meal(at.simulation)
    pot = _s(at.row.get("pot"))
    from_pot = min(want, _book.cash_of(book, pot)) if pot and _book.part_of(book, pot) else 0
    household = market_trade.household_of_person(at.simulation, npc, "")
    from_home = min(want - from_pot, _book.cash_of(book, household)) if household else 0
    pay = [PurseChanged(delta_copper=amount, reason="paid to keep quiet", counterparty=account)
           for amount, account in ((from_pot, pot), (from_home, household)) if amount > 0]
    if not pay:
        return Moved([at.hero("threaten", with_=npc, refused=True), *grudge], [f"{name} has nothing to give you."])
    return Moved([*pay, at.hero("threaten", with_=npc, coins=from_pot + from_home), *grudge],
                 [f"{name} pays you {coins(from_pot + from_home, at.simulation)} to keep quiet."])


def leave(at: _At) -> Moved:
    """Leave it: early, nothing; once every step is done, its leader holds it against the hero."""
    if at.part not in IN:
        return _no("You aren't in it.")
    steps = [_d(step) for step in _l(at.row.get("steps"))]
    late = bool(steps) and all(_s(step.get("state")) not in ("planned", "under_way") for step in steps)
    doubt = D.raised(at.row, D.leader(at.row), "left", at.event("leave"), at.day) if late else []
    return Moved([at.hero("leave", part="left"), *doubt], ["You tell them you want no more of it."])


def answer(at: _At, target: str) -> Moved:
    """Answer what a member holds against the hero, once the hero has had a sign of it: another member here who
    trusts the hero and holds nothing speaks for them, else the hero's own account, on a check."""
    npc = _member_here(at, target)
    if not npc or D.level(at.row, npc) < 1 or not D.unanswered(at.row, npc):
        return _no("There is nothing of theirs to answer.")
    doubt = max(D.unanswered(at.row, npc), key=lambda one: (int(one.get("weight") or 0), int(one.get("day") or 0)))
    event = _s(doubt.get("event"))
    name = _name(at.simulation, npc)
    friend = next((other for other in sorted((set(at.members) & at.here) - {npc})
                   if not D.held(at.row, other) and _trust(at, other) >= F.ASK_IN_TRUST), "")
    if friend:
        return Moved([DoubtAnswered(undertaking_id=at.undertaking_id, npc_id=npc, event=event, how="word",
                                    day=at.day), at.hero("answer", with_=npc)],
                     [f"{_name(at.simulation, friend)} speaks for you, and {name} lets it go."])
    tried = _check(at, "persuade", npc, F.ANSWER_DIFFICULTY + 2 * int(doubt.get("weight") or 0))
    if not _passed(tried):
        return Moved([*tried.changes, at.hero("answer", with_=npc, refused=True)],
                     [*tried.lines, f"{name} isn't satisfied."], rolls=tried.rolls)
    return Moved([*tried.changes, DoubtAnswered(undertaking_id=at.undertaking_id, npc_id=npc, event=event,
                                                how="account", day=at.day), at.hero("answer", with_=npc)],
                 [*tried.lines, f"{name} takes your account of it."], rolls=tried.rolls)


def move(simulation: Mapping[str, Any], name: str, *, undertaking_id: str, target: str = "", step: str = "",
         choice: str = "", price: bool = False, turn_key: str = "", money: str | None = None) -> Moved:
    """One move by name; refused, with its reason, where the hero knows of no such undertaking under way."""
    from app.apps.rpg.rules.undertakings import played

    if name not in MOVES and name not in played.MOVES:
        return _no("That cannot be done now.")
    at = _at(simulation, undertaking_id, turn_key)
    if at is None or at.row.get("end") and name not in ("inform", "answer", *played.AFTER):
        return _no("You know of nothing like that under way.")
    if name in played.MOVES:
        return played.made(at, name)
    if at.part == "excluded" and name in ("help", "spoil", "advise", "leave"):
        return _no("They have shut you out of it.")
    if name == "ask_in":
        return ask_in(at, target)
    if name == "help":
        return help_step(at, step, money)
    if name == "spoil":
        return spoil(at, step)
    if name == "advise":
        return advise(at, choice)
    if name == "ask_about":
        return ask_about(at, target)
    if name == "warn":
        return warn(at, target)
    if name == "inform":
        return inform(at, target, price=price)
    if name == "turn":
        return turn(at, target)
    if name == "answer_need":
        return answer_need(at, target)
    if name == "threaten":
        return threaten(at, target)
    if name == "leave":
        return leave(at)
    return answer(at, target)


# -- what the card offers -------------------------------------------------------------------------------------------

def _label(at: _At, name: str, target: str = "", step: str = "", choice: str = "") -> tuple[str, str]:
    """A move's button, and what it costs or risks as far as the hero can tell (section 9: said before coin is paid
    or something can't be undone; never a hidden chance)."""
    from app.apps.rpg.rules.undertakings.played import LABELS

    if name in LABELS:
        return LABELS[name]
    who = _name(at.simulation, target) if target else ""
    if name == "ask_in" and at.part == "invited":  # they have asked already: it costs nothing to say yes
        return f"Tell {who} you are in", ""
    does = _s(_step(at, step).get("does")) if step else ""
    asks_for = ""
    if name == "help" and does == "raise_sum":
        from app.apps.rpg.rules.economy.trade import coins, purse

        asks_for = f"{coins(min(_wanted(at), purse(at.simulation)), at.simulation)}, theirs once given."
    doing = {"look_over": "look the place over", "get_tool": "get what is needed", "find_place": "find a pitch",
             "raise_sum": "put coin toward it"}.get(does, "see to it")
    return {
        "ask_in": (f"Ask {who} to let you in on it", "If they won't, they will remember it."),
        "help": (f"Lend a hand: {doing}", asks_for or "An hour; someone may see you at it."),
        "spoil": (f"Do it so it fails them: {doing}", "One of them may see what you do."),
        "advise": (f"Advise doing it a night {choice}", ""),
        "ask_about": (f"Ask {who} about it", "Too many questions make people wonder."),
        "warn": (f"Warn {who}", ""),
        "inform": (f"Tell {who} of it", "Any of them who sees you with the watch will know."),
        "turn": (f"Talk {who} out of it", "If it fails, they will know what you tried."),
        "answer_need": (f"See to what {who} needs", ""),
        "threaten": (f"Tell {who} what you know", "They may pay, or hold it against you."),
        "leave": ("Leave it", "Once it is all but done, they will hold it against you."),
        "answer": (f"Answer what {who} holds against you", ""),
    }[name]


def offers(simulation: Mapping[str, Any], undertaking_id: str) -> list[dict[str, Any]]:
    """The moves the hero can make on it now, each tried through its own rule (so the card offers only what the
    rule would take), with its button's words and its cost."""
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.undertakings import played

    at = _at(simulation, undertaking_id, "card")
    if at is None:
        return []
    others = sorted(at.here)
    world = L.world_of(simulation)
    steps = [_s(_d(row).get("step")) for row in _l(at.row.get("steps"))]
    tries: list[tuple[str, dict[str, str]]] = []
    for npc in others:
        if npc in at.members:
            tries += [(name, {"target": npc}) for name in ("ask_in", "ask_about", "turn", "threaten", "answer")]
        else:
            tries += [("ask_about", {"target": npc}), ("warn", {"target": npc}), ("answer_need", {"target": npc})]
            if L.law_of_guard(world, npc):
                tries.append(("inform", {"target": npc}))
        if npc in at.members:
            tries.append(("answer_need", {"target": npc}))
    tries += [(name, {"step": step}) for step in steps for name in ("help", "spoil")]
    tries += [("advise", {"choice": "later"}), ("advise", {"choice": "earlier"}), ("leave", {})]
    tries += [(name, {}) for name in played.MOVES]
    out = []
    for name, made in tries:
        if at.row.get("end") and name not in ("inform", "answer", *played.AFTER):
            continue
        tried = move(simulation, name, undertaking_id=undertaking_id, turn_key="card", **made)
        if tried.refused:
            continue
        label, cost = _label(at, name, made.get("target", ""), made.get("step", ""), made.get("choice", ""))
        out.append({"move": name, **made, "label": label, **({"cost": cost} if cost else {})})
    return out


# -- typed words: the same moves, as choices of the scene -------------------------------------------------------------

PREFIX = "um|"  # a move's scene id: "um|<move>|<undertaking id>|<target, step or choice>"
ASKING = frozenset({"ask_in", "ask_about", "carry"})  # the moves that are themselves a question put to somebody


def is_asking(choice: str) -> bool:
    """A scene choice that is asking somebody: a line that asks makes the move, it doesn't only suppose it."""
    return choice.startswith(PREFIX) and choice.removeprefix(PREFIX).split("|")[0] in ASKING


def choice_id(name: str, undertaking_id: str, offer: Mapping[str, Any]) -> str:
    arg = _s(offer.get("target")) or _s(offer.get("step")) or _s(offer.get("choice"))
    return f"{PREFIX}{name}|{undertaking_id}|{arg}"


def listen_choice(simulation: Mapping[str, Any], speakers: Sequence[str]) -> str:
    """The scene id of listening closer to two people here who have something going between them; "" when they have
    not, and listening in on them is an ordinary try at noticing."""
    from app.apps.rpg.rules.undertakings.finding import pair_here

    found = pair_here(simulation, speakers) if len(speakers) == 2 else None
    return f"{PREFIX}listen|{found[0]}|{','.join(speakers)}" if found else ""


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The moves the card offers, as (scene id, name): typed words are read into them only where the hero knows of
    something under way (section 9), so they are in no other turn's scene. Each says which it is of: two stalls and a
    break-in all offer "leave it"."""
    from app.apps.rpg.rules.undertakings import beside
    from app.apps.rpg.rules.undertakings.card import title_of
    from app.apps.rpg.rules.undertakings.finding import known
    from app.apps.rpg.rules.undertakings.steps import live

    out = []
    rows = known(simulation)
    for undertaking_id in sorted(set(rows) & set(live(simulation))):
        title = title_of(simulation, rows[undertaking_id]).lower()
        for offer in offers(simulation, undertaking_id):
            out.append((choice_id(_s(offer.get("move")), undertaking_id, offer),
                        f"{_s(offer.get('label')).lower()} ({title})"))
    out += [(choice_id(_s(offer["move"]), _s(offer["trouble"]), offer), _s(offer["label"]).lower())
            for offer in beside.offers(simulation)]  # coin for a trouble, a teacher named: with or without a plan
    return out


def chosen(simulation: Mapping[str, Any], choice: str, *, turn_key: str = "", price: bool = False,
           money: str | None = None, days: int | None = None) -> Moved:
    """A scene choice made: its move, through ``move`` as a button's is, with the sum the line names."""
    from app.apps.rpg.rules.undertakings import beside

    parts = choice.removeprefix(PREFIX).split("|")
    if not choice.startswith(PREFIX) or len(parts) != 3:
        return _no("That cannot be done now.")
    name, undertaking_id, arg = parts
    if name == "listen":  # listening closer to two of its people, named in typed words
        from app.apps.rpg.rules.undertakings.finding import listen

        heard = listen(simulation, speakers=arg.split(","), turn_key=turn_key)
        return Moved(heard.changes, heard.lines, refused=heard.refused, rolls=heard.rolls)
    if name in beside.MOVES:
        return beside.move(simulation, name, trouble_id=undertaking_id, target=arg, money=money or "", days=days,
                           turn_key=turn_key)
    field_name = {"help": "step", "spoil": "step", "advise": "choice"}.get(name, "target")
    return move(simulation, name, undertaking_id=undertaking_id, turn_key=turn_key, price=price, money=money,
                **{field_name: arg})


# -- being told: a consequence step ---------------------------------------------------------------------------------

def told(simulation: Mapping[str, Any], applied: Sequence[StateChange],
         whom: Any = None) -> tuple[list[StateChange], list[str]]:
    """A member who trusts the hero far enough, holds nothing against them and has just spoken with them brings it up
    and asks them in (section 8: being told): the hero learns what it is. Once: only while the hero has no part. Nobody asks in whoever they take for a stranger."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.disposition import trust_of
    from app.apps.rpg.rules.intrigue.as_seen import show_first
    from app.apps.rpg.rules.intrigue.quests import takes_for_another
    from app.apps.rpg.rules.undertakings.steps import live

    spoken = {change.npc_id for change in applied if isinstance(change, DialogueExchanged)}
    if not spoken:
        return [], []
    day = routines.clock(simulation) // DAY
    out: list[StateChange] = []
    lines: list[str] = []
    for undertaking_id, row in sorted(live(simulation).items()):
        if row.get("end") or _d(row.get("hero")).get("part") or _s(row.get("stage")) != "getting_ready" or \
                _s(_d(row.get("aim")).get("against")) == "hero":  # never asked into one aimed at them
            continue
        npc = next((one for one in D.members(row) if one in spoken and trust_of(simulation, one) >= F.INVITE_TRUST
                    and not D.held(row, one) and not takes_for_another(simulation, one, whom)), "")
        if not npc:
            continue
        from app.apps.rpg.rules.undertakings.finding import facts_of

        out += show_first(simulation, npc, whom)
        out += [HeroPartChanged(undertaking_id=undertaking_id, part="invited", by=npc,
                                did={"move": "told", "with": npc}, day=day),
                *[UndertakingLearned(undertaking_id=undertaking_id, fact=fact, value=value, how="told", source=npc,
                                     day=day)
                  for fact in ("who", "what") for value in facts_of(simulation, row).get(fact, [])[:1]]]
        lines.append(f"{_name(simulation, npc)} draws you aside: they have something in hand, and could use you in it.")
    return out, lines


__all__ = ["ASKING", "HELPED", "MOVES", "PREFIX", "Moved", "affected", "choice_id", "choices", "chosen", "is_asking",
           "move", "offers", "told"]

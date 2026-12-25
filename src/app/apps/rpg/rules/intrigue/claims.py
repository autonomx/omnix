"""A claim (stealth-and-intrigue.md, section 6): what the hero says they are, or were not, to one person, where code has
a use for it. The turn's reading says which claim it is; ``use`` says what it would give here, ``heard`` whether the
person will listen at all, and ``landed`` what a roll of ``deceive`` came to. Pure.

- ``belong`` ("I belong here"): the door of a place the person keeps, for one visit; or, where the hero already stands
  there uninvited, that visit put right with them.
- ``sent_by`` ("I come from ..."): one thing they tell only somebody they trust, or one thing a quest asks of them, as
  though whoever they answer to had sent for it.
- ``not_me`` ("It wasn't me"): a report they have yet to make, a day later. Nobody else is named by it.

A claim that fails makes them wary of the one who made it, and nobody hears a second one from a hero they have caught
lying that day. A claim with no use here is only talk."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.foundation.state.changes import DecisionDelayed, DecisionSetAside, StateChange, VisitChanged
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.crime import places as P
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.looks import Looked, meet, written

BELONG, SENT_BY, NOT_ME = "belong", "sent_by", "not_me"
CLAIMS = (BELONG, SENT_BY, NOT_ME)
PREFIX = "claim:"  # a claim's roll, by its ``CheckResolved.subject``
DIFFICULTY = {BELONG: 16, SENT_BY: 16, NOT_ME: 19}
IN_DRESS = 10  # "I belong here" in dress the door knows
HOLDS_MINUTES = 120  # how long a door stays open to somebody believed
WON = frozenset({"strong", "success", "cost"})


@dataclass(frozen=True)
class Use:
    """What a claim would give: its ``difficulty``, the ``subject`` its roll is kept under, and what it is about (the
    place, the fact or the quest's way, the act). ``question``: what the hero is asked first."""

    kind: str
    subject: str = ""
    about: str = ""
    difficulty: int = 0
    inside: bool = False
    ask_id: str = ""
    question: str = ""


def _history(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_d(simulation.get("checks")).get("history"))]


# -- what a claim is worth here -------------------------------------------------------------------------------------


def use(simulation: Mapping[str, Any], npc_id: str, kind: str, *, name: str = "", topics: tuple[str, ...] = (),
        step: str = "") -> Use | None:
    """What the claim would give, or None: only talk."""
    if kind == BELONG:
        return _belongs(simulation, npc_id, topics)
    if kind == SENT_BY:
        return _sent(simulation, npc_id, name, topics, step)
    if kind == NOT_ME:
        act_id = _to_report(simulation, npc_id)
        return Use(kind, f"{PREFIX}{kind}:{act_id}", act_id, DIFFICULTY[kind]) if act_id else None
    return None


def _belongs(simulation: Mapping[str, Any], npc_id: str, topics: tuple[str, ...]) -> Use | None:
    from app.apps.rpg.rules.crime.trespass import visit
    from app.apps.rpg.rules.intrigue.doors import fits, keepers
    from app.apps.rpg.rules.routines import hero_location

    world, here = L.world_of(simulation), hero_location(simulation)
    current = visit(simulation)
    inside = _s(current.get("place_id")) == here and current.get("manner") != "guised"

    def of(place: str, *, inside: bool = False) -> Use:
        hard = IN_DRESS if fits(simulation, place) else DIFFICULTY[BELONG]
        return Use(BELONG, f"{PREFIX}{BELONG}:{place}", place, hard, inside=inside)

    if inside and npc_id in keepers(simulation, here):
        return of(here, inside=True)
    near = {_s(_d(route).get("to")) for route in _l(world.get("routes")) if _s(_d(route).get("from")) == here}
    near |= {_s(_d(route).get("from")) for route in _l(world.get("routes")) if _s(_d(route).get("to")) == here}
    doors = [place for place in sorted(near) if place in _d(world.get("locations"))
             and not P.may_be_in(simulation, place) and npc_id in keepers(simulation, place)]
    doors = [place for place in doors if place in topics] or [place for place in doors if fits(simulation, place)] or doors
    if len(doors) > 1:
        names = " or ".join(_s(_d(_d(world.get("locations")).get(place)).get("name")) for place in doors[:3])
        return Use(BELONG, question=f"Which place do you mean: {names}?")
    return of(doors[0]) if doors else None


def answers_to(simulation: Mapping[str, Any], npc_id: str) -> dict[str, tuple[str, ...]]:
    """Whom somebody answers to, and what each may be called: whom they work for, who leads the group they work for or
    are of, and who holds an office over it."""
    from app.apps.rpg.rules.occupation import role_of, work_of
    from app.apps.rpg.foundation.state import politics_book as politics

    world = L.world_of(simulation)
    people, groups = _d(world.get("npcs")), _d(world.get("groups"))
    own = _d(people.get(npc_id))
    work = work_of(simulation, npc_id)
    for_ = _s(work.for_) if work else ""
    over = {for_, for_.removeprefix(L.FACTION), _s(own.get("group_id")), _s(own.get("faction_id"))} - {"", npc_id}
    found: dict[str, tuple[str, ...]] = {}

    def add(who: str, *titles: str) -> None:
        if who in people and who != npc_id:
            called = [_s(_d(people[who]).get("name")), role_of(simulation, who), *titles]
            found[who] = tuple(dict.fromkeys([*found.get(who, ()), *(word for word in called if word)]))

    by_name = {_s(_d(row).get("name")).casefold(): who for who, row in people.items()}
    for one in sorted(over):
        add(one)
        leader = _s(_d(groups.get(one)).get("leader"))
        add(leader if leader in people else by_name.get(leader.casefold(), "") if leader else "", "leader")
    for polity_id, polity in sorted(politics.polities(simulation).items()):
        if polity_id not in over and polity_id.removeprefix(L.FACTION) not in over:
            continue
        for _, office in sorted(_d(_d(polity).get("offices")).items()):
            add(politics.acting(_d(office)), _s(_d(office).get("title")))
    return found


def named(simulation: Mapping[str, Any], npc_id: str, name: str) -> str:
    """Whom ``name`` is, of those ``npc_id`` answers to: their name, a part of it, or what they are ("the foreman")."""
    said = {word.casefold() for word in name.replace(",", " ").split()} - {"the", "a", "my", "your", "our", "of"}
    if not said:
        return ""
    fitting = [who for who, called in answers_to(simulation, npc_id).items()
               if any(said <= {part.casefold() for part in words.split()} for words in called)]
    return fitting[0] if len(fitting) == 1 else ""


def _sent(simulation: Mapping[str, Any], npc_id: str, name: str, topics: tuple[str, ...], step: str) -> Use | None:
    from app.apps.rpg.rules.dialogue.asks import unresolved_ask
    from app.apps.rpg.rules.dialogue.disposition import decide, fact_subject, way_subject
    from app.apps.rpg.rules.dialogue.plan import facts_held
    from app.apps.rpg.rules.quest.marks import open_way

    if not named(simulation, npc_id, name):
        return None

    def of(subject: str) -> Use:
        held = _d(unresolved_ask(simulation, npc_id, subject))
        return Use(SENT_BY, f"{PREFIX}{SENT_BY}:{subject}", subject, DIFFICULTY[SENT_BY],
                   ask_id=_s(held.get("ask_id")) if held.get("status") == "open" else "")

    way = open_way(simulation, step) if step else None
    if way is not None and way.person == npc_id:
        willing = decide(simulation, npc_id, way_subject(simulation, way)).answer in {"give", "grant"}
        return of(way.address) if way.gated and not willing else None
    kept = [subject for fact in facts_held(L.world_of(simulation), npc_id) if _s(fact.get("fact_id")) in topics
            and (subject := fact_subject(simulation, npc_id, fact)).shares == "when_trusted"
            and decide(simulation, npc_id, subject).reason == "not_trusted_yet"]
    if len(kept) > 1:
        return Use(SENT_BY, question=f"Which do you mean: {' or '.join(row.about for row in kept[:3])}?")
    return of(kept[0].subject) if kept else None


def _to_report(simulation: Mapping[str, Any], npc_id: str) -> str:
    """The latest act of the hero's that ``npc_id`` means to report and hasn't, nor been talked out of for a day."""
    found = [(int(_d(act).get("minute") or 0), act_id) for act_id, act in _d(L.state(simulation).get(LB.ACTS)).items()
             for row in _l(_d(act).get("decisions"))
             if _d(row).get("npc_id") == npc_id and _d(row).get("decision") == "report_later"
             and not _d(row).get("done") and not _d(row).get("put_off")]
    return max(found)[1] if found else ""


# -- whether they listen --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Heard:
    """What the person makes of the one speaking, before the claim is weighed: ``listens``, with the look's changes and
    what they say when they don't."""

    listens: bool
    changes: tuple[StateChange, ...] = ()
    lines: tuple[str, ...] = ()


def doubted(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether they caught the hero lying today, or are wary of whoever stands before them today."""
    today = L.today(simulation)
    if any(row.get("kind") == "deceive" and row.get("target_id") == npc_id and row.get("band") == "failure"
           and int(row.get("minute") or 0) // L.MINUTES_PER_DAY == today for row in _history(simulation)):
        return True
    row = S.looked(simulation, npc_id, S.look_now(simulation))
    return row.get("seen") == B.WARY and int(row.get("day") or 0) == today


def heard(simulation: Mapping[str, Any], npc_id: str, kind: str = "") -> Heard:
    """They look first (section 5). One who sees who it is under a coat, or is wary of it, believes nothing; a bare
    face is heard by anybody."""
    who = _s(_d(_d(L.world_of(simulation).get("npcs")).get(npc_id)).get("name")) or "They"
    seen, looked, changes = meet(simulation, npc_id, told=True)
    if looked is not None and looked.seen == B.KNOWS and not looked.quiet and kind != SENT_BY:
        return Heard(False, tuple(changes), (f"{who} knows you under it, and doesn't believe a word.",))
    if (looked is not None and looked.seen == B.WARY) or doubted(simulation, npc_id):
        return Heard(False, tuple(changes), (f"{who} is wary of you, and isn't listening to any story today.",))
    return Heard(True, tuple(changes))


# -- what it comes to -----------------------------------------------------------------------------------------------


def landed(simulation: Mapping[str, Any], npc_id: str, claim: Use, band: str) -> tuple[list[StateChange], list[str]]:
    """What the roll came to, beside what any lie does to their trust."""
    world = L.world_of(simulation)
    who = _s(_d(_d(world.get("npcs")).get(npc_id)).get("name")) or "They"
    if band not in WON:
        name = _s(S.taken(simulation, npc_id).get("name")) if S.look_now(simulation) == B.FACE else ""
        return written(simulation, Looked(npc_id, B.WARY, new=True), name=name, told=True), []
    if claim.kind == NOT_ME:
        return ([DecisionDelayed(act_id=claim.about, npc_id=npc_id, minutes=L.MINUTES_PER_DAY)],
                [f"{who} will think it over for a day before they say anything to the watch."])
    if claim.kind == SENT_BY:
        return [], [f"{who} takes it that you were sent."]
    place = _s(_d(_d(world.get("locations")).get(claim.about)).get("name")) or "the place"
    if not claim.inside:
        return [], [f"{who} will let you into {place}, this once."]
    from app.apps.rpg.rules.crime.trespass import visit

    current = visit(simulation)
    act = LB.act(L.state(simulation), _s(current.get("act_id")))
    aside: list[StateChange] = [
        DecisionSetAside(act_id=_s(current.get("act_id")), npc_id=npc_id, why="believed")
        for row in _l(act.get("decisions")) if _d(row).get("npc_id") == npc_id and not _d(row).get("done")]
    warned = any(_d(row).get("decision") == "warn" and not _d(row).get("done") and _d(row).get("npc_id") != npc_id
                 for row in _l(act.get("decisions")))
    return ([*aside, VisitChanged(visit={**current, "manner": "guised", "claim": npc_id,
                                         "warned": bool(current.get("warned")) and warned})],
            [f"{who} takes it that you belong in {place}."])


def vouched(simulation: Mapping[str, Any], place_id: str, *, minute: int | None = None) -> str:
    """Who believes that the hero belongs at ``place_id`` and has let them in for one visit that isn't used yet."""
    at = L.now(simulation) if minute is None else minute
    row = next((row for row in reversed(_history(simulation)) if row.get("kind") == "deceive"
                and row.get("subject") == f"{PREFIX}{BELONG}:{place_id}"), {})
    since = int(row.get("minute") or 0)
    if row.get("band") not in WON or not 0 <= at - since <= HOLDS_MINUTES:
        return ""
    used = any(_d(act).get("place_id") == place_id and _d(act).get("kind") == "impersonation"
               and int(_d(act).get("minute") or 0) >= since
               for act in _d(L.state(simulation).get(LB.ACTS)).values())
    return "" if used else _s(row.get("target_id"))


def takes_it_so(simulation: Mapping[str, Any], npc_id: str, believer: str) -> Looked:
    """What a keeper of a place makes of a hero let in on ``believer``'s belief: that one believes; a coat is looked at
    as any is; and a bare face is known to whoever knows it, while others take the word of one of theirs."""
    from app.apps.rpg.rules.intrigue.looks import RECOGNISE, acquaintance, look

    if npc_id == believer:
        return Looked(npc_id, B.FOOLED)
    if S.worn(simulation) or not believer:
        return look(simulation, npc_id)
    known = acquaintance(simulation, npc_id) in RECOGNISE
    return Looked(npc_id, B.KNOWS if known else B.FOOLED)


__all__ = ["BELONG", "CLAIMS", "DIFFICULTY", "Heard", "IN_DRESS", "NOT_ME", "PREFIX", "SENT_BY", "Use", "WON", "answers_to",
           "doubted", "heard", "landed", "named", "takes_it_so", "use", "vouched"]

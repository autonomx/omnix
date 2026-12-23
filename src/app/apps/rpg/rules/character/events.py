"""What happened to people this turn, noted once (docs/rpg/design/conduct-and-character.md, section 6; Q-851). Pure.

``noted`` runs last in both kinds of turn, on every one but a rewind, over everything in the turn's list of changes:
what was folded in at the load, what the hero did, what the world did meanwhile and what followed. No other rule tells
it anything. An event is named by what happened, its cause and the person, and is left out while it is still held; the
day's rule (``day``) looks at each once. People's own thefts are kept here too, each until its thirty days are up or it
is answered for (section 7), since the law's own record forgets.

Nothing is noted with *People can change* Off, but whom the hero has spoken with since they changed always is: what has
happened stays, and shows.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    AspirationMoved,
    CharacterNoted,
    CharacterTheft,
    DialogueExchanged,
    EscortChanged,
    KinLearned,
    OtherActCommitted,
    OtherActMoved,
    OtherDoerMoved,
    PersonDelivered,
    StateChange,
    TroubleSettled,
    YieldedSettled,
)
from app.apps.rpg.rules.character import now as N
from app.apps.rpg.rules.character import table as T

_ANSWERED = frozenset({"charged", "held", "sought"})
_HERO_THEFTS = frozenset({"theft", "pickpocket"})
_DEAD_WAS = {"parent": "child", "child": "parent", "partner": "partner", "sibling": "sibling"}  # the news names the
# hearer's side of the tie: a parent hears that their child died


def noted(before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
          turn_id: str) -> list[StateChange]:
    """The turn's ``CharacterNoted``, or nothing. ``before``: the campaign as the turn was loaded."""
    from app.apps.rpg.rules.settings import people_change

    noticed = _noticed(before, simulation, changes)
    if people_change(simulation) == "off":
        return [CharacterNoted(day=K.today(simulation), noticed=noticed)] if noticed else []
    turn = _Noting(before, simulation, turn_id)
    turn.read(changes)
    thefts = _thefts(simulation, changes, turn)
    if not (turn.events or noticed or any(thefts.values())):
        return []
    return [CharacterNoted(day=turn.day, events=list(turn.events.values()), noticed=noticed, **thefts)]


class _Noting:
    """The turn's events, each named once."""

    def __init__(self, before: Mapping[str, Any], simulation: Mapping[str, Any], turn_id: str) -> None:
        self.before, self.simulation, self.turn_id = before, simulation, turn_id
        self.day = K.today(simulation)
        self.held = _d(N.part(simulation).get(B.EVENTS))
        self.events: dict[str, dict[str, Any]] = {}

    def add(self, event: str, person: str, cause: str, *, happened: int | None = None, of: str = "",
            tie: str = "", look: Mapping[str, str] | None = None) -> None:
        event_id = f"{event}:{cause}:{person}"
        if not person or event_id in self.held or event_id in self.events or not N.may_change(self.simulation, person):
            return
        self.events[event_id] = {
            "id": event_id, "person": person, "event": event, "cause": cause,
            "day": max(0, self.day if happened is None else happened), "learned": self.day,
            **{key: value for key, value in (("of", of), ("tie", tie), *_d(look).items()) if value}}

    def read(self, changes: Sequence[StateChange]) -> None:
        self._acts(changes)
        taken_in = {change.npc_id for change in changes if isinstance(change, EscortChanged) and change.npc_id}
        for change in changes:
            if isinstance(change, KinLearned) and change.delivered and change.grief:
                self._death(change.record_id)
            elif isinstance(change, OtherDoerMoved) and change.state in {"served", "acquitted"}:
                self._freed(change.npc_id)
            elif isinstance(change, YieldedSettled) and not change.finished and change.npc_id not in taken_in:
                self.add(T.YIELDED, change.npc_id, self.turn_id, look=change.look)  # who beat them, as they saw it
            elif isinstance(change, ActCommitted):
                self._by_the_hero(change)
            elif isinstance(change, AspirationMoved):
                self._wanted(change)
            elif isinstance(change, TroubleSettled) and change.how == "lapsed":
                self._quarrel(change.trouble_id)

    def _death(self, record_id: str) -> None:
        """Killed or only dead, and who they were to the one who grieves: the family's own news says."""
        news = _d(_d(K.family_of(self.simulation).get("news")).get(record_id)) or _d(
            _d(K.family_of(self.before).get("news")).get(record_id))
        dead = _s(news.get("about"))
        if dead:
            by_the_hero = _s(news.get("event")) == "killed" and news.get("blamed") is True
            self.add(T.KIN_KILLED if by_the_hero else T.KIN_DIED, _s(news.get("to")), dead,
                     happened=_day(news.get("day"), self.day), of=dead, tie=_DEAD_WAS.get(_s(news.get("tie")), ""))

    def _freed(self, npc_id: str) -> None:
        """Out of the cells, and only when nothing holds them any more: once a person a day."""
        from app.apps.rpg.rules.crime import others, wanted

        if npc_id not in others.held_now(self.simulation, self.day) and npc_id not in wanted.delivered(self.simulation):
            self.add(T.CELLS, npc_id, f"day:{self.day}")

    def _by_the_hero(self, act: ActCommitted) -> None:
        """The hero's own theft, when its victim noticed it."""
        from app.apps.rpg.rules.noticing import deciders

        if act.kind in _HERO_THEFTS and act.outcome == "done" and (act.taken or act.value) \
                and act.victim_id in deciders(act):
            self.add(T.ROBBED, act.victim_id, act.act_id, happened=act.day)

    def _wanted(self, change: AspirationMoved) -> None:
        if change.turn == "given_up" and change.state == "given_up" and not change.cause.get("passed"):
            self.add(T.GAVE_UP, change.npc_id, change.id)
        elif change.turn == "reached":
            self.add(T.REACHED, change.npc_id, change.id)

    def _quarrel(self, trouble_id: str) -> None:
        """Read as the turn began, since a settled trouble may be tidied away in the same turn."""
        for simulation in (self.before, self.simulation):
            row = _d(_d(_d(_sections.undertakings_of(simulation)).get("troubles")).get(trouble_id))
            if row:
                if _s(row.get("kind")) == "quarrel":
                    self.add(T.QUARREL, _s(row.get("who")), trouble_id)
                return

    def _acts(self, changes: Sequence[StateChange]) -> None:
        """Robbed, or their work spoiled, by someone else (Q-863): from the act itself, as its victim comes to know."""
        from app.apps.rpg.rules.crime import others

        acts = {_s(key): _d(row) for key, row in others.acts(self.before).items()}
        known = {key for key, row in acts.items() if _known(row)}
        for change in changes:
            if isinstance(change, OtherActCommitted):
                act_id = _s(change.act.get("id"))
                acts[act_id] = change.act
                learned = _known(change.act)
            elif isinstance(change, OtherActMoved):
                act_id = change.act_id
                learned = change.state == "reported" or "asked" in change.done.values()
            else:
                continue
            act = acts.get(act_id) or _d(others.acts(self.simulation).get(act_id))
            if learned and act_id not in known and hurt(act):
                known.add(act_id)
                self.add(T.SPOILED if _s(act.get("kind")) == "sabotage" else T.ROBBED, _s(act.get("victim")), act_id,
                         happened=_day(act.get("day"), self.day))


def _day(value: Any, fallback: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else fallback


def hurt(act: Mapping[str, Any]) -> bool:
    """Whether another person's act did what it was for: a sabotage that worked, or a theft that got coins."""
    from app.apps.rpg.rules.crime.notice import DONE_BANDS

    return _s(act.get("band")) in DONE_BANDS and (
        _s(act.get("kind")) == "sabotage" or _s(act.get("kind")) == "theft" and int(act.get("coins") or 0) > 0)


def _known(act: Mapping[str, Any]) -> bool:
    """Whether its victim knows of an act: reported once, asked back, or a sabotage, which they find at once."""
    return (_s(act.get("state")) != "unknown" or _s(act.get("kind")) == "sabotage" and hurt(act)
            or any(_s(_d(row).get("done")) == "asked" for row in _l(act.get("seen"))))


def _thefts(simulation: Mapping[str, Any], changes: Sequence[StateChange], turn: _Noting) -> dict[str, Any]:
    """Their own thefts (section 7): begun, struck off as the law answers them, and after thirty days counted; a third
    unanswered one (a sixth with *Rare*) makes an event, noted here, and uses the three up. Struck off first, so that
    someone caught on the thirtieth day is caught."""
    from app.apps.rpg.rules.crime.others import CLOSE_DAYS
    from app.apps.rpg.rules.settings import people_change

    crimes = _d(N.part(simulation).get(B.CRIMES))
    running = {_s(npc): dict(_d(_d(row).get("running"))) for npc, row in crimes.items()}
    begun: list[CharacterTheft] = []
    struck: list[CharacterTheft] = []
    for change in changes:
        if isinstance(change, OtherActCommitted) and _s(change.act.get("kind")) == "theft" and hurt(change.act):
            act_id, day = _s(change.act.get("id")), _day(change.act.get("day"), turn.day)
            for npc_id in map(_s, _l(change.act.get("doers"))):
                if N.may_change(simulation, npc_id):
                    begun.append(CharacterTheft(npc_id=npc_id, act_id=act_id, day=day))
                    running.setdefault(npc_id, {})[act_id] = day
        elif isinstance(change, OtherDoerMoved) and change.state in _ANSWERED:
            if running.get(change.npc_id, {}).pop(change.act_id, None) is not None:
                struck.append(CharacterTheft(npc_id=change.npc_id, act_id=change.act_id, day=turn.day))
        elif isinstance(change, PersonDelivered) and change.alive and running.get(change.npc_id):
            running[change.npc_id] = {}  # the law books all they were free, charged or sought for as answered
            struck.append(CharacterTheft(npc_id=change.npc_id, day=turn.day))
    counted = [CharacterTheft(npc_id=npc_id, act_id=act_id, day=turn.day) for npc_id, acts in sorted(running.items())
               for act_id, day in sorted(acts.items()) if _day(day, turn.day) + CLOSE_DAYS <= turn.day]
    needed = T.THEFTS_RARE if people_change(simulation) == "rare" else T.THEFTS
    spent: list[str] = []
    for npc_id in sorted({theft.npc_id for theft in counted}):
        total = int(_d(crimes.get(npc_id)).get("unanswered") or 0) + sum(1 for row in counted if row.npc_id == npc_id)
        if total < needed:
            continue
        spent.append(npc_id)
        if not any(_s(_d(row).get("event")) == T.OWN_ACTS and _s(_d(row).get("person")) == npc_id
                   for row in turn.held.values()):  # one that waits already: a second pattern adds nothing to it
            turn.add(T.OWN_ACTS, npc_id, f"day:{turn.day}")
    return {"thefts": begun, "struck": struck, "counted": counted, "spent": spent}


def _noticed(before: Mapping[str, Any], simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[str]:
    """Whom the hero spoke with this turn for the first time since they changed, having known them before it. Someone
    who changed again within this very turn is noticed the next time."""
    seen = _d(N.part(simulation).get(B.NOTICED))
    found: list[str] = []
    for change in changes:
        if not isinstance(change, DialogueExchanged) or change.npc_id in found:
            continue
        row = N.row_of(before, change.npc_id)
        last = _d(next(iter(_l(row.get("last"))), None))
        times = row.get("times")
        if (last.get("spoken") is True and times == N.row_of(simulation, change.npc_id).get("times")
                and times != _d(seen.get(change.npc_id)).get("times")):
            found.append(change.npc_id)
    return found


__all__ = ["hurt", "noted"]

"""Which of the turn's deeds count toward the hero's conduct (conduct-and-character.md, section 3). Pure.

``conduct_moved`` is a consequence step, after the steps that settle promises and quests and after ``party_deeds``. It
reads the hero's deeds with the one reader (``rules/deeds.read``) and gives one ``ConductMoved``: the deeds that count,
each a row of the part's table (``conduct_book.WEIGHTS``), in the order they were committed; and who is remembered, or
no longer, as someone the hero struck or threatened first (``attacked``), so that letting them go isn't mercy.

What the hero was up against is read from the campaign as the turn began (``before``): whom the law wanted, who was
left standing in the last fight, which quests ran and what they asked for, what an undertaking was about. On a turn the
player didn't take (``player`` False: the hero away, or an action refused) one thing is a deed, a promise whose time
ran out; whoever is settled leaves ``attacked`` all the same. With *Your character* Off only ``attacked`` is kept up.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import conduct_book as _book
from app.apps.rpg.foundation.state.changes import (
    ConductDeed,
    ConductMoved,
    ItemRemoved,
    QuestStatusChanged,
    StateChange,
    TroubleEased,
)
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.deeds import Read, read

GREAT_GIFT_MEALS = 10  # a gift worth this many meals is the plain act, not the small one
CONFESSED_DAYS = 30  # turning oneself in counts once in so many days
FORGOTTEN_DAYS = 30  # someone struck first is forgotten after so many, once no fight's record holds them
_THREATS = frozenset({"intimidate", "threatened_plan"})
_BRIBES = frozenset({"bribe", "bribe_offered", "bribe_refused"})
_LET_IN = frozenset({"invited", "taking_part"})
_RUNNING = frozenset({"active", "inactive"})
_BROKEN = frozenset({"time", "given_up"})  # the hero's to answer for (Q-805)


def conduct_moved(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                  before: Mapping[str, Any] | None = None, player: bool = True) -> tuple[list[StateChange], list[str]]:
    """The turn's ``ConductMoved``, or nothing when it moves nothing. It says nothing."""
    from app.apps.rpg.rules.settings import your_character

    turn = _taken(simulation, changes, before, player)
    turn.forget()
    deeds = turn.deeds if your_character(simulation) else []
    if not (deeds or turn.struck or turn.settled):
        return [], []
    return [ConductMoved(day=turn.day, deeds=deeds, attacked=turn.struck, settled=turn.settled)], []


def counted(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
            before: Mapping[str, Any] | None = None, player: bool = True) -> list[ConductDeed]:
    """The turn's deeds that count, whatever the setting: what a companion who saw them learns from (section 7). Read
    before ``conduct_moved``'s own change is in, which takes the settled off ``attacked``."""
    return _taken(simulation, changes, before, player).deeds


def _taken(simulation: Mapping[str, Any], changes: Sequence[StateChange], before: Mapping[str, Any] | None,
           player: bool) -> _Turn:
    turn = _Turn(simulation, changes, before if before is not None else simulation, player)
    for deed in read(simulation, changes):
        turn.take(deed)
    return turn


class _Turn:
    """What one turn's deeds come to, taken one by one in the order they were committed."""

    def __init__(self, simulation: Mapping[str, Any], changes: Sequence[StateChange], before: Mapping[str, Any],
                 player: bool) -> None:
        self.simulation, self.changes, self.before, self.player = simulation, changes, before, player
        self.day = routines.clock(simulation) // routines.MINUTES_PER_DAY
        self.place = routines.hero_location(simulation)
        self.conduct = _book.part_of(_sections.conduct_of(simulation))
        self.deeds: list[ConductDeed] = []
        self.struck: list[str] = []
        self.settled: list[str] = []
        self.done: set[tuple[str, str]] = set()  # (row, whom): one deed however many changes tell it
        self.people = _d(_d(_sections.world_model_of(before)).get("npcs"))
        self.quests = _quests(simulation)

    def add(self, kind: str, target: str = "", *, once: str | None = None, place: str = "", act_id: str = "",
            share: int = 0) -> None:
        """Count one deed, once a turn for the same ``once`` (its target unless another is given)."""
        key = (kind, target if once is None else once)
        if key in self.done:
            return
        self.done.add(key)
        self.deeds.append(ConductDeed(kind=kind, target=target, place=place or self.place, act_id=act_id,
                                      share=share))

    def take(self, deed: Read) -> None:
        kind, target, change = deed.kind, deed.target, deed.change
        if kind in {"spared", "finished", "taken_in"}:
            self.yielded(target, change, taken_in=kind == "taken_in")
        elif kind == "promise_broken":
            self.promise(target, change)
        elif not self.player:
            return
        elif kind == "attack":
            if self.harmless(target, danger=change.danger):
                self.strike("attacked", target)
        elif kind in _THREATS:
            if not _fighting(self.before) and self.harmless(target):
                self.strike("threatened", target)
        elif kind == "deceive":
            self.add("deceived", target)
        elif kind == "lied":
            self.add("lied")
        elif kind in _BRIBES:
            self.add("bribed", target, once="")
        elif kind == "theft":
            got = change.outcome == "done" and bool(change.taken)
            self.add(_book.STOLE if got else "tried_to_steal", target, once=change.act_id, place=change.place_id,
                     act_id=change.act_id if got else "")
        elif kind == "theft_poor":
            if change.outcome == "done" and change.taken:
                self.add("stole_from_poor", target, once=change.act_id, place=change.place_id)
        elif kind == "arson":
            if change.outcome == "done":
                self.add("set_fire", target, once=change.act_id, place=change.place_id)
        elif kind == "shared_theft":
            if self.knew(change):
                self.add(_book.STOLE, once=change.undertaking_id)
        elif kind == "returned":
            self.gave_back(change.act_id, target)
        elif kind == "confessed":
            last = self.conduct["confessed"]
            if last is None or self.day - last >= CONFESSED_DAYS:
                self.add(_book.CONFESSED)
        elif kind == "gift":
            self.gift(target)
        elif kind == "need_answered":
            if isinstance(change, TroubleEased):  # coin given for it, all that was needed or part of it
                self.given(target, change.coins)
                return
            row = self.undertaking(change)
            trouble = _troubles(self.before).get(_s(_d(row.get("why")).get("trouble")), {})
            if _s(trouble.get("about")) != "hero":  # a wrong of their own is made good, not given
                self.given(target, int(change.did.get("coins") or 0))
        elif kind == "informed":
            hero = _d(self.undertaking(change).get("hero"))
            if _s(hero.get("part")) in _LET_IN and not any(
                    _s(_d(did).get("move")) == "inform" for did in _l(hero.get("did"))):
                self.add("informed", target, once=change.undertaking_id)
        elif kind == "promise_kept":
            self.promise(target, change)
        elif kind == "quest_done":
            self.story(target)
        elif kind == "delivered":
            self.add("brought_in", target)

    def harmless(self, npc_id: str, *, danger: bool | None = None) -> bool:
        """Whether ``npc_id`` is a person of the world who was no danger to the hero and whom no law wants. A danger is
        one left standing in the hero's last fight, unless it was the hero who struck or threatened them first."""
        from app.apps.rpg.rules.combat.yielded import left_standing
        from app.apps.rpg.rules.crime.wanted import wanted_at_all

        if npc_id not in self.people or wanted_at_all(self.before, npc_id):
            return False
        if npc_id in self.conduct["attacked"] or npc_id in self.struck:
            return True
        return not (npc_id in left_standing(self.before) if danger is None else danger)

    def strike(self, kind: str, npc_id: str) -> None:
        self.add(kind, npc_id)
        if npc_id in self.settled:  # let go, and struck again in the same turn
            self.settled.remove(npc_id)
        if npc_id not in self.struck:
            self.struck.append(npc_id)

    def yielded(self, npc_id: str, change: Any, *, taken_in: bool) -> None:
        """Someone who had yielded is settled: killed, let go by choice, or walked on from. Taken in to the law is
        neither, and letting go someone the hero struck first is no mercy."""
        first = npc_id in self.conduct["attacked"] or npc_id in self.struck
        if change.finished:
            self.add(_book.KILLED_YIELDED, npc_id)
        elif self.player and not first and not taken_in:
            self.add("let_go" if change.chosen else "walked_on", npc_id)
        if npc_id in self.struck:
            self.struck.remove(npc_id)
        if npc_id in self.conduct["attacked"] and npc_id not in self.settled:
            self.settled.append(npc_id)

    def forget(self) -> None:
        """Whoever the hero struck first and is dead, or was long ago and in no fight's record any more."""
        people = _d(_d(_sections.world_model_of(self.simulation)).get("npcs"))
        held = {_s(_d(row).get("npc_id"))
                for row in _d(_d(_sections.combat_state_of(self.simulation)).get("participants")).values()}
        for npc_id, day in self.conduct["attacked"].items():
            gone = npc_id not in people or _d(people.get(npc_id)).get("dead") is True
            if npc_id not in self.settled and npc_id not in self.struck and (
                    gone or (self.day - day >= FORGOTTEN_DAYS and npc_id not in held)):
                self.settled.append(npc_id)

    def undertaking(self, change: Any) -> dict[str, Any]:
        from app.apps.rpg.rules.undertakings.steps import live

        return live(self.before).get(change.undertaking_id, {})

    def knew(self, change: Any) -> bool:
        """Whether a share of what others took was one of a theft the hero knew for one (undertakings.md, 11)."""
        from app.apps.rpg.rules.undertakings.accomplice import deeds

        row = self.undertaking(change)
        mine = {**change.did, "day": change.day}
        helped = deeds(self.before, row, extra=[mine]) if row else []
        return bool(helped) and helped[-1] == mine

    def gave_back(self, act_id: str, owner: str) -> None:
        """What was given back of one theft this turn, as thousandths of all it took, all its stacks together."""
        from app.apps.rpg.foundation.state import law_book
        from app.apps.rpg.rules.crime.record import share_of

        act = law_book.act(_d(_sections.law_of(self.simulation)), act_id) or law_book.act(
            _d(_sections.law_of(self.before)), act_id)
        share = sum(share_of(act, item_id, change.quantity, 1000 * 1000)
                    for change in self.changes if change.type == "items_returned" and change.act_id == act_id
                    and change.by == "hero" for item_id in change.item_ids) if act else 0
        if share > 0:
            self.add(_book.GAVE_BACK, owner, once=act_id, act_id=act_id, share=min(1000, round(share / 1000)))

    def gift(self, npc_id: str) -> None:
        """All that was given ``npc_id`` this turn for nothing."""
        if npc_id not in self.people or npc_id in _members(self.before):
            return
        self.given(npc_id, sum(change.worth for change in self.changes
                               if isinstance(change, ItemRemoved) and change.to_npc == npc_id
                               and not self.asked_for(change)))

    def given(self, npc_id: str, copper: int) -> None:
        from app.apps.rpg.rules.economy.pricing import staple_price

        meal = staple_price(_sections.world_model_of(self.before), "meal")
        if copper >= meal:
            self.add("great_gift" if copper >= GREAT_GIFT_MEALS * meal else "gift", npc_id)

    def asked_for(self, change: ItemRemoved) -> bool:
        """Whether it is what an open step of a running quest wants given, or the favour an ask of theirs takes: a
        thing done for something, not a gift."""
        from app.apps.rpg.rules.dialogue.asks import payable_asks
        from app.apps.rpg.rules.intrigue.quests import held_off
        from app.apps.rpg.rules.quest.progress import hero_ways

        named = {change.item_id, change.definition_id} - {""}
        if any(_s(_d(_d(row.get("ways")).get("favour")).get("item")) in named
               for row in payable_asks(self.before, change.to_npc) if not held_off(self.before, row)):
            return True
        for quest in _quests(self.before).values():
            steps = _l(quest.get("steps"))
            stage = int(_d(quest.get("progress")).get("stage") or 0)
            if quest.get("status") not in _RUNNING or stage >= len(steps):
                continue
            for _, conditions, _told in hero_ways(self.before, _d(steps[stage])):
                if any(_s(row.get("give")) in named and _s(row.get("target")) in {"", change.to_npc}
                       for row in conditions if row.get("give")):
                    return True
                if (any(_s(row.get("hold")) in named for row in conditions if row.get("hold"))
                        and any(_s(row.get("talk")) == change.to_npc for row in conditions)):
                    return True  # brought to them, as the step has it (``quest/progress.py``)
        return False

    def promise(self, npc_id: str, change: Any) -> None:
        """A promise the rules settled, once a quest: kept; or broken, where the hero gave the quest up or let its time
        run out. Of two quests of theirs on one topic, it is the one that ended as the promise did."""
        kind = {"kept": "kept_promise", "broken": "broke_promise"}.get(change.status, "")
        ended = [row for row in self.changes if isinstance(row, QuestStatusChanged)]
        for row in sorted(ended, key=lambda row: row.quest_id != change.subject):  # the quest it names, before its topic
            quest = self.quests.get(row.quest_id, {})
            if (_s(quest.get("giver_id") or quest.get("offered_by")) != npc_id
                    or change.subject not in {row.quest_id, _s(quest.get("lead_topic"))}):
                continue
            answers = (row.status == "completed" and self.player if kind == "kept_promise" else
                       row.status != "completed" and row.cause in _BROKEN and (self.player or row.cause == "time"))
            if kind and answers and (kind, row.quest_id) not in self.done:
                self.add(kind, npc_id, once=row.quest_id)
                return

    def story(self, quest_id: str) -> None:
        """A companion's own story, taken on before this turn and seen through with them still along."""
        from app.apps.rpg.rules.party.stories import whose

        npc_id = whose(self.simulation, self.quests.get(quest_id, {}))
        if npc_id and npc_id in _members(self.simulation) and _s(
                _quests(self.before).get(quest_id, {}).get("status")) in _RUNNING:
            self.add("companion_story", npc_id)


def _fighting(simulation: Mapping[str, Any]) -> bool:
    return _d(_sections.combat_state_of(simulation)).get("active") is True


def _members(simulation: Mapping[str, Any]) -> set[str]:
    from app.apps.rpg.rules.party.members import all_members

    return {_s(row.get("npc_id")) for row in all_members(simulation)}


def _quests(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(_d(row).get("quest_id") or _d(row).get("id")): _d(row)
            for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))}


def _troubles(simulation: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    from app.apps.rpg.rules.undertakings.troubles import troubles

    return {_s(key): _d(row) for key, row in _d(troubles(simulation)).items()}


__all__ = ["CONFESSED_DAYS", "FORGOTTEN_DAYS", "GREAT_GIFT_MEALS", "conduct_moved", "counted"]

"""What the hero did this turn, read from what was committed. Pure.

One reader for every rule that judges the hero's deeds, so that no two of them read one differently
(conduct-and-character.md, section 8): the party's (``rules/party/deeds.deeds_in``, which keeps what companions were
at) and the hero's own conduct (``rules/conduct``, which counts what nobody saw as well). Nothing is read from the
player's text, a model's reading or how a line was said.

``read`` gives each deed in the order its change was committed, more than once when several changes tell it: what it is
(``kind``), whom it was done to (``target``), the ``change`` itself for its details, and ``party``, whether the party
judges it: not a crime or a return no companion was at, nor what only conduct counts.

Read here too (delayed-consequences.md, 5):

- :func:`spared`: who yielded and was let go. Someone bound and taken in to the law is settled by the same change, with
  an ``EscortChanged`` beside it, and is not among them (``read`` calls that ``taken_in``), so that sparing means one
  thing to the word, the party, conduct and the world's ``deed_facts``.
- :func:`done_to`: the four deeds an author may hang facts on (``DEEDS``), each one committed change, never a reading
  of the player's words.
- :func:`deed_facts`: the world's ``deed_facts`` the turn's deeds call for, each once in a campaign.
"""
from __future__ import annotations

from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, NamedTuple, get_args

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    BribeTaken,
    CheckResolved,
    CombatAdvanced,
    CombatEnded,
    DeedCounted,
    EscortChanged,
    HeroPartChanged,
    HuntersBribed,
    HushSettled,
    ItemRemoved,
    ItemsReturned,
    Jailed,
    LieExposed,
    MemoryNoted,
    OffenceIdentified,
    PersonDelivered,
    PoliticalActDone,
    PurseChanged,
    QuestStatusChanged,
    RegardChanged,
    Released,
    StateChange,
    ThreatAnswered,
    TroubleEased,
    WordMade,
    WordTransmitted,
    YieldedSettled,
)
from app.apps.rpg.foundation.state.undertakings_book import live

_WON = frozenset({"strong", "success"})
CRIMES = {"theft": "theft", "pickpocket": "theft", "trespass": "trespass", "break_in": "trespass",
          "burn": "arson", "bribery": "bribe_refused", "escape": "escape", "jailbreak": "jailbreak",
          "cheat": "deceive"}  # at a game: a lie to whoever sits across the table, not a theft (leisure.md, 2.5)
# What only conduct counts, by the hero's move in someone's undertaking.
PART_DEEDS = {"threaten": "threatened_plan", "inform": "informed", "answer_need": "need_answered",
              "take_share": "shared_theft", "take_bag": "shared_theft"}
DeedKind = Literal["spared", "killed_yielded", "stole", "gave"]  # a closed list (Q-871)
DEEDS: tuple[str, ...] = get_args(DeedKind)
ROBBING = frozenset({"theft", "pickpocket"})  # the acts that take something from someone
_LIED_AGAIN = frozenset({"retold", "crier"})  # the hero's own false tale told somewhere new, or cried


@dataclass(frozen=True)
class Read:
    kind: str
    target: str
    change: StateChange
    party: bool = True


def read(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[Read]:
    """Every deed of the hero's in ``changes``, in their order."""
    let_go = spared(changes)
    return [Read(kind, target, change, party)
            for change in changes for kind, target, party in _deeds(simulation, change, let_go)]


def _sum_found(simulation: Mapping[str, Any], change: HeroPartChanged) -> bool:
    """Whether what they answered was a sum, whose coin is noted as found (``undertakings/need.covered``)."""
    from app.apps.rpg.rules.undertakings.need import COIN

    why = _s(_d(live(simulation).get(change.undertaking_id, {}).get("why")).get("trouble"))
    trouble = _d(_d(_d(_sections.undertakings_of(simulation)).get("troubles")).get(why))
    return _s(trouble.get("kind")) in COIN


def _deeds(simulation: Mapping[str, Any], change: StateChange, let_go: Collection[str]) -> Iterator[tuple[str, str, bool]]:
    from app.apps.rpg.rules.people_memory import SETTLED_TAG

    if isinstance(change, RegardChanged):
        if change.reason == "attacked":
            yield "attack", change.npc_id, True
        elif change.reason == "politics:bribe_refused":  # where no law forbids it, only the lost regard tells of it
            yield "bribe_offered", change.npc_id, False
    elif isinstance(change, PurseChanged):
        if change.reason in {"toll", "fine"} and change.delta_copper < 0:
            yield "toll", "", True
    elif isinstance(change, CombatAdvanced):
        state = _d(change.combat_state)
        ended = _s(state.get("ended_reason"))
        if state.get("active") is False and ended == "party_fled":
            yield "fled", "", True
        elif state.get("active") is False and int(state.get("toll") or 0) > 0 and ended and ended != "paid_toll":
            yield "fought_band", "", True
    elif isinstance(change, CombatEnded):
        if change.outcome == "fled":
            yield "fled", "", True
    elif isinstance(change, CheckResolved):
        if change.target_id and change.kind in {"deceive", "intimidate"}:
            yield change.kind, change.target_id, True
        elif change.kind == "haggle" and change.band in _WON:
            yield "haggle", change.target_id, True
    elif isinstance(change, ThreatAnswered):
        yield "intimidate", change.npc_id, True
    elif isinstance(change, ItemRemoved):
        if change.to_npc:
            yield "gift", change.to_npc, True
    elif isinstance(change, MemoryNoted):
        if (change.kind == "promised" and change.status in {"kept", "broken"}
                and f":{SETTLED_TAG}" in change.memory_id):  # settled by a quest's end, by the rules (never a line)
            yield f"promise_{change.status}", change.npc_id, True
    elif isinstance(change, QuestStatusChanged):
        if change.status == "abandoned":
            yield "quest_abandoned", change.quest_id, True
        elif change.status == "completed":
            yield "quest_done", change.quest_id, False
    elif isinstance(change, YieldedSettled):  # finished or let go (Q-182); one led to the law is neither, but the
        if change.finished or change.npc_id in let_go:  # ``delivered`` deed once they are handed over
            yield "finished" if change.finished else "spared", change.npc_id, True
        else:
            yield "taken_in", change.npc_id, False
    elif isinstance(change, WordMade):
        word = _d(change.word)
        if word.get("true") is False and _s(word.get("source")) == "hero" and not _s(word.get("id")).startswith("lie:"):
            yield "lied", "", False
    elif isinstance(change, WordTransmitted):
        if _false_telling(simulation, change):
            yield "lied", "", False
    elif isinstance(change, LieExposed):
        if change.at_once:
            yield "lied", "", False
    elif isinstance(change, HeroPartChanged):
        kind = PART_DEEDS.get(_s(change.did.get("move")))
        if kind == "need_answered" and _sum_found(simulation, change):
            kind = None  # told by the coin found for it, whether they had a part in a plan or not
        if kind:
            yield kind, _s(change.did.get("with")), False
    elif isinstance(change, TroubleEased):
        if _s(change.cause.get("kind")) == "gift":
            trouble = _d(_d(_d(_sections.undertakings_of(simulation)).get("troubles")).get(change.trouble_id))
            yield "need_answered", _s(trouble.get("who")), False
    elif isinstance(change, PoliticalActDone):
        if change.act == "bribe":
            yield "bribe_offered", change.subject, False
    else:
        yield from _crimes(simulation, change)


def _crimes(simulation: Mapping[str, Any], change: StateChange) -> Iterator[tuple[str, str, bool]]:
    """What concerns the law (crime-and-law.md, 13), each read from one change; the party judges an act only when
    members were with the hero at it."""
    if isinstance(change, ActCommitted):
        kind = CRIMES.get(change.kind)
        if kind:
            yield kind, change.victim_id, bool(change.companions)
        if kind == "theft" and change.victim_id:
            from app.apps.rpg.rules.economy.market_trade import class_of_person

            if class_of_person(simulation, change.victim_id) == "poor":
                yield "theft_poor", change.victim_id, bool(change.companions)
    elif isinstance(change, Jailed):
        if change.went_quietly and change.tried_day < 0:  # a failed escape re-jails
            yield "went_quietly", "", True
    elif isinstance(change, Released):
        if change.served:
            yield "served", "", True
    elif isinstance(change, (BribeTaken, HuntersBribed)) or (isinstance(change, HushSettled) and change.paid):
        yield "bribe", "", True
    elif isinstance(change, ItemsReturned):
        if change.by == "hero":
            yield "returned", change.owner_id, _act_seen(simulation, change.act_id)
    elif isinstance(change, PersonDelivered):
        if change.alive:
            yield "delivered", change.npc_id, True
    elif isinstance(change, OffenceIdentified):
        if change.how == "confessed":
            yield "confessed", "", False


def _false_telling(simulation: Mapping[str, Any], change: WordTransmitted) -> bool:
    """Whether the hero told a lie by sending this word on: a denial of what is so, or their own false tale again."""
    from app.apps.rpg.foundation.state import word_book as S

    sent = _d(change.transmission)
    kind = _s(sent.get("kind"))
    if kind == "denied":
        return _s(sent.get("teller")) == "hero"
    word = S.word(simulation, change.word_id) if kind in _LIED_AGAIN else {}
    return bool(word) and word.get("true") is False and _s(word.get("source")) == "hero"


def _act_seen(simulation: Mapping[str, Any], act_id: str) -> bool:
    """Whether members were with the hero at the act: only then is undoing it the party's deed too."""
    from app.apps.rpg.foundation.state import law_book as _law_book

    return bool(_l(_law_book.act(_d(_sections.law_of(simulation)), act_id).get("companions")))


class Done(NamedTuple):
    """A deed, whom it was done to, and whether it counts only for an entry that names them."""

    deed: str
    who: str
    named_only: bool = False


def spared(changes: Sequence[StateChange]) -> set[str]:
    """Who yielded and was let go this turn: not finished, and not led off to the law."""
    led = {change.npc_id for change in changes if isinstance(change, EscortChanged)}
    return {change.npc_id for change in changes
            if isinstance(change, YieldedSettled) and not change.finished and change.npc_id not in led}


def done_to(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> Iterator[Done]:
    """The turn's deeds of ``DEEDS``, in the order they were done."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.asks import brought_for_an_ask, person_name
    from app.apps.rpg.rules.quest.progress import given_for_a_quest

    let_go = spared(changes)
    asked: Collection[tuple[str, str]] | None = None
    for change in changes:
        if isinstance(change, YieldedSettled):
            if change.finished or change.npc_id in let_go:
                yield Done("killed_yielded" if change.finished else "spared", change.npc_id)
        elif isinstance(change, ActCommitted):
            if change.kind in ROBBING and change.outcome == "done" and person_name(simulation, change.victim_id):
                yield Done("stole", change.victim_id)
        elif isinstance(change, ItemRemoved) and change.to_npc:
            if asked is None:
                asked = brought_for_an_ask(simulation, changes)
            if not ({(change.to_npc, change.item_id), (change.to_npc, change.definition_id)} & set(asked)
                    or given_for_a_quest(simulation, changes, change)):
                yield Done("gave", change.to_npc, named_only=change.to_npc in routines.companions(simulation))


def address(entry: Mapping[str, Any]) -> str:
    """Where an entry's facts come from: ``deed:`` and its id."""
    return f"deed:{_s(entry.get('id'))}"


def deed_facts(simulation: Mapping[str, Any], changes: Sequence[StateChange]
               ) -> Iterator[tuple[str, list[dict[str, Any]], DeedCounted]]:
    """What the world's author hung on the turn's deeds: each entry's address, its ``sets``, and the change that counts
    it. One with no ``who`` takes the first deed of its kind; none counts twice in a campaign."""
    entries = [_d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("deed_facts"))]
    if not entries:
        return
    counted = {_s(row) for row in _l(_d(_sections.later_facts_of(simulation)).get(facts_book.MADE))}
    for done in done_to(simulation, changes):
        for entry in entries:
            source, who = address(entry), _s(entry.get("who"))
            if entry.get("deed") != done.deed or source in counted:
                continue
            if who == done.who or not who and not done.named_only:
                counted.add(source)
                yield (source, [_d(row) for row in _l(entry.get("sets"))],
                       DeedCounted(source=source, deed=done.deed, npc_id=done.who))


__all__ = ["CRIMES", "DEEDS", "DeedKind", "Done", "PART_DEEDS", "ROBBING", "Read", "address", "deed_facts", "done_to",
           "read", "spared"]

"""What the hero did this turn, read from what was committed. Pure.

One reader for every rule that judges the hero's deeds, so that no two of them read one differently
(conduct-and-character.md, section 8): the party's (``rules/party/deeds.deeds_in``, which keeps what companions were
at) and the hero's own conduct (``rules/conduct``, which counts what nobody saw as well). Nothing is read from the
player's text, a model's reading or how a line was said.

``read`` gives each deed in the order its change was committed, more than once when several changes tell it: what it is
(``kind``), whom it was done to (``target``), the ``change`` itself for its details, and ``party``, whether the party
judges it: not a crime or a return no companion was at, nor what only conduct counts.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    BribeTaken,
    CheckResolved,
    CombatAdvanced,
    CombatEnded,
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
    WordMade,
    WordTransmitted,
    YieldedSettled,
)

_WON = frozenset({"strong", "success"})
CRIMES = {"theft": "theft", "pickpocket": "theft", "trespass": "trespass", "break_in": "trespass",
          "bribery": "bribe_refused", "escape": "escape"}
# What only conduct counts, by the hero's move in someone's undertaking.
PART_DEEDS = {"threaten": "threatened_plan", "inform": "informed", "answer_need": "need_answered",
              "take_share": "shared_theft", "take_bag": "shared_theft"}
_LIED_AGAIN = frozenset({"retold", "crier"})  # the hero's own false tale told somewhere new, or cried


@dataclass(frozen=True)
class Read:
    kind: str
    target: str
    change: StateChange
    party: bool = True


def read(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[Read]:
    """Every deed of the hero's in ``changes``, in their order."""
    return [Read(kind, target, change, party)
            for change in changes for kind, target, party in _deeds(simulation, change)]


def _deeds(simulation: Mapping[str, Any], change: StateChange) -> Iterator[tuple[str, str, bool]]:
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
    elif isinstance(change, YieldedSettled):  # finished or let go (Q-182)
        yield "finished" if change.finished else "spared", change.npc_id, True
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
        if kind:
            yield kind, _s(change.did.get("with")), False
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
    from app.apps.rpg.rules.word import state as S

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


__all__ = ["CRIMES", "PART_DEEDS", "Read", "read"]

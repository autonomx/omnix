"""The hero's deeds as the party sees them, and what they do to each member's bond (party.md, 2). Pure.

A deed is a committed change of a kind the rules already resolve, read by a fixed table (``DEEDS``): nothing is read
from free text or from a model's proposal. Who saw a deed is decided once, where every witnessing is decided
(``rules/people_memory.witnessed``: a member's ``saw_attack`` memory, or a ``deed`` memory whose subject carries the
turn and the kind); ``party_deeds`` reads it from there.

``party_deeds`` is the consequence step after witnessing. For each member travelling with the hero it judges the
deeds they saw by their leanings (+3 for a deed a leaning favours, -4 for one it opposes: the strongest of their
leanings speaks), holds the turn's moves to +6 / -10 in sum (``joined`` and ``breaking_deed`` stand alone; a balancing
``turn_cap`` move when other rules went past it), and then reads the bond's tier: a warning when a drop brings them to
``strained`` or ``leaving``, leaving when they are in ``leaving`` after a warning on an earlier turn, the warning
cleared back at ease, a hireling's offer to stay unpaid at ``friend``. An attack on someone a member shields (or finishing them) is a
``breaking_deed``: -30, and they leave at once.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.bond import AT_EASE, FRIEND, LEAVING, STRAINED, at_least, tier
from app.apps.rpg.foundation.state.kinship import shields_of
from app.apps.rpg.foundation.state.changes import (
    ActCommitted,
    BribeTaken,
    CheckResolved,
    CombatAdvanced,
    CombatEnded,
    CompanionFlagged,
    CompanionLeft,
    HuntersBribed,
    HushSettled,
    ItemRemoved,
    ItemsReturned,
    Jailed,
    MemoryNoted,
    PartyReacted,
    PersonDelivered,
    PurseChanged,
    QuestStatusChanged,
    RegardChanged,
    Released,
    StateChange,
    ThreatAnswered,
    YieldedSettled,
)
from app.apps.rpg.rules.deeds import spared
from app.apps.rpg.rules.party.members import active_members, all_members, bond, person

# deed: (the leanings it favours, the leanings it opposes)
DEEDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "attack": (("daring",), ("mercy", "law")),  # on a person, not a creature
    "finished": ((), ("mercy", "law")),  # a person who had yielded, killed (Q-182)
    "spared": (("mercy",), ()),  # a person who had yielded, let go
    "toll": (("law", "caution"), ("daring", "gain")),  # a toll or the watch's fine paid
    "fought_band": (("daring", "freedom"), ("law", "caution")),  # a toll band or the watch fought, not paid
    "fled": (("caution",), ("daring",)),
    "deceive": ((), ("honesty",)),
    "intimidate": (("daring",), ("mercy",)),  # a check, or a threat answered
    "haggle": (("gain",), ()),  # won
    "gift": (("mercy",), ("gain",)),  # to someone not of the party
    "promise_kept": (("loyalty",), ()),
    "promise_broken": ((), ("loyalty",)),
    "quest_abandoned": ((), ("loyalty",)),
    # crimes and the law (crime-and-law.md, 13): only the members listed on the act judge it
    "theft": (("gain", "daring"), ("law", "honesty")),  # theft or pickpocketing
    "theft_poor": ((), ("mercy",)),  # the same, from someone of a poor settlement
    "trespass": (("freedom", "daring"), ("law",)),  # trespass or a break-in
    "went_quietly": (("law",), ("freedom",)),
    "served": (("law", "caution"), ()),
    "bribe": (("gain",), ("law", "honesty")),  # a hush, a guard's or hunters' bribe paid
    "bribe_refused": ((), ("honesty",)),
    "returned": (("honesty", "mercy"), ("gain",)),  # a stolen thing given back by the hero
    "escape": (("freedom", "daring"), ("law", "caution")),
    "delivered": (("law", "mercy"), ()),  # a wanted person taken in alive
}
PROFANED = "profaned"  # a taboo broken in sight, judged by belief's table, not by leanings (belief-and-culture.md, 7.2)
FAVOURED, OPPOSED = 3, -4  # losses weigh more than gains
CAP_UP, CAP_DOWN = 6, -10  # a member's moves in one turn, in sum
BREAKING = -30
MEMBER_GIFT = 2  # a gift that suits a member's interests, once a day
DEED, JOINED, BREAKING_DEED, TURN_CAP = "deed", "joined", "breaking_deed", "turn_cap"
STANDALONE = frozenset({JOINED, BREAKING_DEED, "personal_story"})  # reasons outside the turn's cap (a personal story's end: stories.END)
JOINED_BOND = {"companion": 5, "story": 3, "hireling": 0}  # joining adds once (party.md, 2)
_WON = frozenset({"strong", "success"})
_VIOLENT = frozenset({"attack", "finished"})  # done to someone a member shields: a breaking deed


@dataclass(frozen=True)
class Deed:
    kind: str
    target: str = ""  # the person it was done to, or the quest given up on


def _party(simulation: Mapping[str, Any]) -> Mapping[str, Any]:
    return _d(_sections.party_state_of(_d(_sections.player_state_of(simulation))))


def deed_subject(revision: int, kind: str) -> str:
    """A deed memory's subject: the turn and the kind, so each deed is its own memory (memory.md's keeping rule)."""
    return f"deed:{int(revision)}:{kind}"


def deed_of(subject: str) -> str:
    """The deed kind a deed memory's subject names, or ""."""
    parts = subject.split(":")
    return parts[2] if len(parts) == 3 and parts[0] == "deed" and parts[2] in DEEDS else ""


def deeds_in(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> list[Deed]:
    """The turn's deeds, from its committed changes, in their order, each (kind, target) once."""
    from app.apps.rpg.rules.people_memory import SETTLED_TAG

    members = {_s(row.get("npc_id")) for row in active_members(simulation)}
    let_go = spared(changes)
    found: dict[tuple[str, str], Deed] = {}

    def add(kind: str, target: str = "") -> None:
        found.setdefault((kind, target), Deed(kind, target))

    for change in changes:
        if isinstance(change, RegardChanged) and change.reason == "attacked":
            add("attack", change.npc_id)
        elif isinstance(change, PurseChanged) and change.reason in {"toll", "fine"} and change.delta_copper < 0:
            add("toll")
        elif isinstance(change, CombatAdvanced) and _d(change.combat_state).get("active") is False:
            state = _d(change.combat_state)
            ended = _s(state.get("ended_reason"))
            if ended == "party_fled":
                add("fled")
            elif int(state.get("toll") or 0) > 0 and ended and ended != "paid_toll":
                add("fought_band")
        elif isinstance(change, CombatEnded) and change.outcome == "fled":
            add("fled")
        elif isinstance(change, CheckResolved) and change.target_id and change.kind in {"deceive", "intimidate"}:
            add(change.kind, change.target_id)
        elif isinstance(change, CheckResolved) and change.kind == "haggle" and change.band in _WON:
            add("haggle", change.target_id)
        elif isinstance(change, ThreatAnswered):
            add("intimidate", change.npc_id)
        elif isinstance(change, ItemRemoved) and change.to_npc and change.to_npc not in members:
            add("gift", change.to_npc)
        elif (isinstance(change, MemoryNoted) and change.kind == "promised" and change.status in {"kept", "broken"}
              and f":{SETTLED_TAG}" in change.memory_id):  # settled by a quest's end, by the rules (never a line)
            add(f"promise_{change.status}", change.npc_id)
        elif isinstance(change, QuestStatusChanged) and change.status == "abandoned":
            add("quest_abandoned", change.quest_id)
        elif isinstance(change, YieldedSettled):  # finished or let go (Q-182); one led to the law is neither, but
            if change.finished or change.npc_id in let_go:  # the ``delivered`` deed once they are handed over
                add("finished" if change.finished else "spared", change.npc_id)
        else:
            _crime_deed(simulation, change, add)
    return list(found.values())


_CRIME_DEEDS = {"theft": "theft", "pickpocket": "theft", "trespass": "trespass", "break_in": "trespass",
                "bribery": "bribe_refused", "escape": "escape"}


def _crime_deed(simulation: Mapping[str, Any], change: StateChange, add: Any) -> None:
    """A crime's deed (crime-and-law.md, 13), each read from one change; an act only when members were with the hero
    at it."""
    if isinstance(change, ActCommitted) and change.companions and change.kind in _CRIME_DEEDS:
        add(_CRIME_DEEDS[change.kind], change.victim_id)
        if _CRIME_DEEDS[change.kind] == "theft" and change.victim_id:
            from app.apps.rpg.rules.economy.market_trade import class_of_person

            if class_of_person(simulation, change.victim_id) == "poor":
                add("theft_poor", change.victim_id)
    elif isinstance(change, Jailed) and change.went_quietly and change.tried_day < 0:  # a failed escape re-jails
        add("went_quietly")
    elif isinstance(change, Released) and change.served:
        add("served")
    elif (isinstance(change, HushSettled) and change.paid) or isinstance(change, (BribeTaken, HuntersBribed)):
        add("bribe")
    elif isinstance(change, ItemsReturned) and change.by == "hero" and _act_seen(simulation, change.act_id):
        add("returned", change.owner_id)
    elif isinstance(change, PersonDelivered) and change.alive:
        add("delivered", change.npc_id)


def _act_seen(simulation: Mapping[str, Any], act_id: str) -> bool:
    """Whether members were with the hero at the act: only then is undoing it the party's deed too."""
    from app.apps.rpg.foundation.state import law_book as _law_book

    return bool(_l(_law_book.act(_d(_sections.law_of(simulation)), act_id).get("companions")))


def witnesses(changes: Sequence[StateChange]) -> set[tuple[str, str]]:
    """Who saw which deed this turn, as ``witnessed`` noted it: (member, deed kind)."""
    from app.apps.rpg.rules.people_memory import SAW_ATTACK, SAW_KILLING

    seen: set[tuple[str, str]] = set()
    for change in changes:
        if isinstance(change, MemoryNoted) and change.kind == "saw":
            kind = ("attack" if change.event == SAW_ATTACK else "finished" if change.event == SAW_KILLING
                    else deed_of(change.subject) if change.event == DEED else "")
            if kind:
                seen.add((change.npc_id, kind))
    return seen


def judged(leanings: Sequence[tuple[str, str]], kind: str) -> tuple[int, str]:
    """A deed as a member's leanings judge it: the strongest move and the leaning behind it ((0, "") when none
    speaks). A leaning held ``for`` likes what favours it; one held ``against`` likes what opposes it."""
    favours, opposes = DEEDS.get(kind, ((), ()))
    best = (0, "")
    for name, stance in leanings:
        if name in favours:
            move = FAVOURED if stance == "for" else OPPOSED
        elif name in opposes:
            move = OPPOSED if stance == "for" else FAVOURED
        else:
            continue
        if abs(move) > abs(best[0]):
            best = (move, name)
    return best


def shielded(simulation: Mapping[str, Any], shields: Sequence[str], target: str) -> bool:
    """Whether ``target`` is someone they shield: the person, or their group."""
    if not target:
        return False
    found = person(simulation, target)
    return bool(({target, _s(found.get("group_id")), _s(found.get("faction_id"))} - {""}) & set(shields))


def _home(simulation: Mapping[str, Any], npc_id: str) -> str:
    from app.apps.rpg.rules.party.join import home

    return home(simulation, npc_id)


def _believing(simulation: Mapping[str, Any]) -> bool:
    """Whether belief judges in this campaign (belief-and-culture.md, 7.1 and 16): a world with a creed or a culture,
    in Usual or Strict; Light leaves members to their own leanings."""
    from app.apps.rpg.rules.belief.world import any_belief, judging_on

    return any_belief(simulation) and judging_on(simulation)


def _leanings(simulation: Mapping[str, Any], npc_id: str, own: Sequence[tuple[str, str]],
              believing: bool) -> Sequence[tuple[str, str]]:
    """A member's judging leanings: their own merged with their creed's tenets by devotion (belief, 7.1)."""
    if not believing:
        return own
    from app.apps.rpg.rules.belief.creeds import judging_leanings

    return judging_leanings(simulation, npc_id)


def _profaned(simulation: Mapping[str, Any], changes: Sequence[StateChange], npc_id: str) -> int:
    """A member's ``profaned`` deed (belief, 7.2): what they saw broken, by belief's table, the strongest."""
    from app.apps.rpg.rules.belief.judging import seen_moves
    from app.apps.rpg.rules.belief.world import mode
    from app.apps.rpg.rules.people_memory import SAW_PROFANED

    mine = [change for change in changes if isinstance(change, MemoryNoted) and change.npc_id == npc_id
            and change.event == SAW_PROFANED]
    if not mine:
        return 0
    others = [change for change in changes if not isinstance(change, MemoryNoted)]
    return seen_moves(simulation, [*others, *mine], strict=mode(simulation) == "strict").get(npc_id, 0)


def party_deeds(simulation: Mapping[str, Any], changes: Sequence[StateChange], *,
                revision: int) -> tuple[list[StateChange], list[str]]:
    """What the turn's deeds did to each member's bond (``simulation`` as the turn leaves it, after witnessing), and
    what their bond's tier now means: warnings, leaving, the hireling's offer. One reaction a turn is told."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.rules.party.upkeep import LEFT_WAITING

    deeds = deeds_in(simulation, changes)
    seen = witnesses(changes)
    believing = _believing(simulation)
    turn = max(1, int(revision))
    made: list[StateChange] = []
    lines: list[str] = []
    reaction: tuple[int, str, str, str] = (0, "", "", "")  # the strongest move: its size, who, their id, the deed
    judgements: dict[tuple[str, str], int] = {}  # (member, deed) -> how they judged it, for the pairs (party.md, 8)
    bonds: dict[str, int] = {}
    for row in active_members(simulation):
        npc_id = _s(row.get("npc_id"))
        name = _s(row.get("name")) or npc_id
        profile = profile_of(simulation, npc_id)
        committed = [change for change in changes if isinstance(change, RegardChanged) and change.npc_id == npc_id]
        now = bond(simulation, npc_id)
        before = now - sum(change.delta for change in committed)
        broken = next((deed for deed in deeds if deed.kind in _VIOLENT and (npc_id, deed.kind) in seen
                       and shielded(simulation, shields_of(simulation, npc_id, profile.shields), deed.target)), None)
        if broken is not None:
            made += [RegardChanged(npc_id=npc_id, name=name, delta=BREAKING, reason=BREAKING_DEED, deed=broken.kind),
                     CompanionLeft(npc_id=npc_id, reason="breaking_deed", home_id=_home(simulation, npc_id))]
            lines.append(f"{name} will not travel with you after that, and leaves your party.")
            continue
        counted = sum(change.delta for change in committed if change.reason not in STANDALONE)
        moves: list[RegardChanged] = []
        if counted > CAP_UP or counted < CAP_DOWN:  # the other rules alone went past the cap: brought back to it
            moves.append(RegardChanged(npc_id=npc_id, name=name, reason=TURN_CAP,
                                       delta=(CAP_UP if counted > CAP_UP else CAP_DOWN) - counted))
        else:
            for deed in deeds:
                if (npc_id, deed.kind) not in seen:
                    continue
                move, leaning = judged(_leanings(simulation, npc_id, profile.leanings, believing), deed.kind)
                if move:
                    judgements[(npc_id, deed.kind)] = move
                move = max(CAP_DOWN - counted, min(CAP_UP - counted, move))
                if move:
                    moves.append(RegardChanged(npc_id=npc_id, name=name, delta=move, reason=DEED, deed=deed.kind,
                                               leaning=leaning))
                    counted += move
                    if abs(move) > abs(reaction[0]):
                        reaction = (move, name, npc_id, deed.kind)
            move = _profaned(simulation, changes, npc_id) if believing else 0
            if move:
                judgements[(npc_id, PROFANED)] = move
            move = max(CAP_DOWN - counted, min(CAP_UP - counted, move))
            if move:
                moves.append(RegardChanged(npc_id=npc_id, name=name, delta=move, reason=DEED, deed=PROFANED))
                counted += move
                if abs(move) > abs(reaction[0]):
                    reaction = (move, name, npc_id, PROFANED)
        made += moves
        after = max(-100, min(100, now + sum(change.delta for change in moves)))
        bonds[npc_id] = after
        flags, gone, said = _tiered(row, before=before, after=after, turn=turn, name=name)
        if flags is not None:
            made.append(CompanionFlagged(npc_id=npc_id, **flags))
        if gone:
            made.append(CompanionLeft(npc_id=npc_id, reason="bond", home_id=_home(simulation, npc_id)))
        lines += said
    for row in all_members(simulation):  # one left waiting sees no deeds, but minds the wait (party.md, 2 and 3)
        npc_id = _s(row.get("npc_id"))
        if not _s(row.get("waiting_at")) or npc_id in bonds:
            continue
        name = _s(row.get("name")) or npc_id
        now = bond(simulation, npc_id)
        moved = [change for change in changes if isinstance(change, RegardChanged) and change.npc_id == npc_id]
        before = now - sum(change.delta for change in moved)
        waited = any(change.reason == LEFT_WAITING for change in moved)  # the wait itself, not a wage or a deed
        flags, gone, said = _tiered(row, before=before, after=now, turn=turn, name=name)
        if flags is not None:
            made.append(CompanionFlagged(npc_id=npc_id, **flags))
        if gone:
            made.append(CompanionLeft(npc_id=npc_id, reason="bond", home_id=_home(simulation, npc_id)))
            said = [f"{name}, left waiting too long, gives up on you and leaves your party." if waited
                    else f"{name}, waiting where you left them, has had enough of you and leaves your party."]
        elif flags and "warned_at" in flags:
            said = [f"{name} is tiring of waiting for you." if waited
                    else f"Word reaches you that {name}, waiting where you left them, is losing patience with you."]
        lines += said
    from app.apps.rpg.rules.party.pairs import lapsed, pair_deeds

    leaving = {change.npc_id for change in made if isinstance(change, CompanionLeft)}
    staying = {key: move for key, move in judgements.items() if key[0] not in leaving}
    paired, paired_lines = pair_deeds(simulation, staying, bonds=bonds, turn=turn)
    closed, closed_lines = lapsed(simulation, changes)  # an open ultimatum at a rest is refused
    made += [*paired, *closed]
    lines += [*paired_lines, *closed_lines]
    if _member_spoke_in_talk(simulation, changes):
        # A companion spoke the added line of a conversation the hero joined (ambient-talk.md, 6): the turn's one
        # member speaker. No reaction, interjection or banter is spoken; last turn's reaction is still cleared, and
        # the judgements above still moved their regard, unspoken.
        if _d(_party(simulation)).get("reaction"):
            made.append(PartyReacted())
    elif reaction[0] and not any(isinstance(change, CompanionLeft) and change.npc_id == reaction[2] for change in made):
        # One reaction a turn, the larger move (party.md, 8): the narrator may quote this member, and only them.
        made.append(PartyReacted(npc_id=reaction[2], deed=reaction[3], approves=reaction[0] > 0))
        lines.insert(0, f"{reaction[1]} approves of what you just did." if reaction[0] > 0
                     else f"{reaction[1]} objects to what you just did.")
    elif (spoke := _interjection(simulation, [*changes, *made])) is not None:  # one speaker a turn (party.md, 8)
        made.append(spoke[0])
        lines.insert(0, spoke[1])
    elif _scene_waits(simulation, [*changes, *made]):  # the camp's one call is a romance scene (party.md, 10)
        if _d(_party(simulation)).get("reaction"):
            made.append(PartyReacted())  # last turn's is over; the scene is told by rules/party/romance.py
    elif (talk := _banter(simulation, [*changes, *made], turn=turn)) is not None:  # at a rest or a journey's end
        made.append(talk[0])
        lines.insert(0, talk[1])
    elif _d(_party(simulation)).get("reaction"):
        made.append(PartyReacted())  # last turn's reaction is over
    return made, lines


def _member_spoke_in_talk(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> bool:
    """Whether the turn's joined conversation gave its added line to a companion (``ConversationJoined.also_by``)."""
    from app.apps.rpg.foundation.state.changes import ConversationJoined

    members = {_s(row.get("npc_id")) for row in active_members(simulation)}
    return any(isinstance(change, ConversationJoined) and change.also_by and change.also_by in members
               for change in changes)


def _interjection(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> tuple[PartyReacted, str] | None:
    from app.apps.rpg.rules.party.voice import interjection

    leaving = {change.npc_id for change in changes if isinstance(change, CompanionLeft)}
    spoke = interjection(simulation, changes)
    return None if spoke is None or spoke[0].npc_id in leaving else spoke


def _scene_waits(simulation: Mapping[str, Any], changes: Sequence[StateChange]) -> bool:
    from app.apps.rpg.rules.party.romance import scene_due

    return scene_due(simulation, changes) is not None


def _banter(simulation: Mapping[str, Any], changes: Sequence[StateChange], *, turn: int) -> tuple[PartyReacted, str] | None:
    from app.apps.rpg.rules.party.voice import banter

    leaving = {change.npc_id for change in changes if isinstance(change, CompanionLeft)}
    talk = banter(simulation, changes, turn_key=str(turn))
    return None if talk is None or {talk[0].npc_id, talk[0].with_id} & leaving else talk


def _tiered(row: Mapping[str, Any], *, before: int, after: int, turn: int,
            name: str) -> tuple[dict[str, Any] | None, bool, list[str]]:
    """What a member's bond, as the turn leaves it, means (party.md, 2): their flags' changes, whether they leave, and
    what is told. Leaving comes after a warning, always: a member warned on an earlier turn leaves in ``leaving``; one
    not warned since they were last at ease warns now (and leaves at a later turn's end if still there)."""
    warned = int(row.get("warned_at") or 0)
    flags: dict[str, Any] = {}
    lines: list[str] = []
    gone = False
    now = tier(after)
    if now == LEAVING:
        if warned and warned < turn:
            gone = True
            lines.append(f"{name} has had enough of you, and leaves your party.")
        elif not warned:
            flags["warned_at"] = turn
            lines.append(f"{name} warns you: one more thing like that, and they are gone.")
    elif now == STRAINED:
        if not warned and at_least(before, AT_EASE):  # a drop brought them here, never a start here
            flags["warned_at"] = turn
            lines.append(f"{name} is not sure about this, or about you.")
    elif warned:
        flags["unwarned"] = True
    if _s(row.get("kind")) == "hireling" and not gone:
        offered = row.get("offer_made") is True
        if at_least(after, FRIEND) and not offered:
            flags["offer_made"] = True
            lines.append(f"{name} offers to stay on without pay, as a companion, if you'll have them.")
        elif offered and not at_least(after, FRIEND):
            flags["offer_made"] = False
    return (flags or None), gone, lines


def joined_bond(npc_id: str, name: str, *, kind: str, story: bool) -> RegardChanged:
    """Joining adds to their trust once (party.md, 2): +5 for a companion who came willingly, +3 for a story recruit,
    +0 for a hireling (the move is kept, so the party tab can say they joined)."""
    delta = JOINED_BOND["hireling" if kind == "hireling" else "story" if story else "companion"]
    return RegardChanged(npc_id=npc_id, name=name, delta=delta, reason=JOINED)


def member_gift(simulation: Mapping[str, Any], npc_id: str, item: Mapping[str, Any]) -> int:
    """What a gift does to a member's bond (party.md, 2): +2 when it suits one of their interests (a word of meaning
    shared with the item's name or description), once a day; else nothing, so gifts are no way to buy a bond."""
    from app.apps.rpg.rules.dialogue.profiles import profile_of
    from app.apps.rpg.rules.people_memory import GIFT, memories_of, today
    from app.apps.rpg.rules.secrets import meaning_words

    item_id = _s(item.get("item_id") or item.get("id"))
    known = next((_d(row) for row in _l(_d(_sections.world_model_of(simulation)).get("items"))
                  if _s(_d(row).get("id")) == item_id), {})
    about = meaning_words(" ".join(_s(text) for text in (item.get("name"), item.get("description"),
                                                         known.get("name"), known.get("description")) if text))
    interests = meaning_words(" ".join(profile_of(simulation, npc_id).interests))
    day = today(simulation)
    given_today = any(_s(row.get("event")) == GIFT and int(row.get("day") or 0) == day
                      for row in memories_of(simulation, npc_id))
    return MEMBER_GIFT if about & interests and not given_today else 0


def deed_memory_text(simulation: Mapping[str, Any], deed: Deed, witness: str) -> str:
    """What a member who saw a deed remembers of it."""
    if deed.kind == "quest_abandoned":
        quest = next((_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))
                      if _s(_d(row).get("quest_id") or _d(row).get("id")) == deed.target), {})
        return f"I saw the hero give up on {_s(quest.get('title')) or 'what they had taken on'}."
    whom = "me" if deed.target == witness else _s(person(simulation, deed.target).get("name")) or "someone"
    return {
        "toll": "I saw the hero pay off those who stopped us.",
        "fought_band": "I saw the hero fight rather than pay.",
        "fled": "I saw the hero run from a fight.",
        "deceive": f"I saw the hero try to deceive {whom}.",
        "intimidate": f"I saw the hero threaten {whom}.",
        "haggle": f"I saw the hero drive a hard bargain with {whom}.",
        "gift": f"I saw the hero give {whom} a gift.",
        "promise_kept": f"I saw the hero keep their word to {whom}.",
        "promise_broken": f"I saw the hero break their word to {whom}.",
        "finished": f"I saw the hero kill {whom} after they had yielded.",
        "spared": f"I saw the hero let {whom} go after they had yielded.",
        "theft": f"I saw the hero steal from {whom}.",
        "theft_poor": f"I saw the hero steal from {whom}, who has little enough.",
        "trespass": "I saw the hero go where they had no right to be.",
        "went_quietly": "I saw the hero go quietly with the watch.",
        "served": "I saw the hero serve their time.",
        "bribe": "I saw the hero buy someone's silence.",
        "bribe_refused": "I saw the hero try to bribe the watch.",
        "returned": f"I saw the hero give back what they had stolen from {whom}.",
        "escape": "I saw the hero break out of the cells.",
        "delivered": f"I saw the hero bring {whom} in alive.",
    }.get(deed.kind, "I saw what the hero did.")


__all__ = ["BREAKING", "CAP_DOWN", "CAP_UP", "DEED", "DEEDS", "FAVOURED", "JOINED", "JOINED_BOND", "MEMBER_GIFT", "OPPOSED", "PROFANED", "STANDALONE",
           "TURN_CAP", "Deed", "deed_memory_text", "deed_of", "deed_subject", "deeds_in", "judged", "joined_bond", "member_gift",
           "party_deeds", "shielded", "witnesses"]

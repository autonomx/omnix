"""Reductions of the world's people: families, beliefs, work, undertakings, ties, homes and character."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.foundation.safe_values import copy_state, safe_dict as _d, safe_str as _s
from . import (
    coin_book as _book, family_book as _family_book, belief_book as _belief_book, jobs_book as _jobs_book,
    aspirations_book as _aspirations_book, life_stories_book as _life_stories_book, social_book as _social_book, undertakings_book as _undertakings_book,
)
from .changes import (
    CharacterChanged, CharacterNoted, CompanionSaw, ConductMoved, WorkChanged, TroubleBegan, TroubleSettled,
    UndertakingBegan, StepPlanned, StepTaken, UndertakingSettled, UndertakingEnded, SettlementWoke, CharacterKept,
    VentureOpened, VentureClosed, PlanChanged, MemberChanged, UndertakingLearned, HeroPartChanged, DoubtRaised,
    DoubtAnswered, DoubtActed, MeetingsPlanned, PeaceMoved, PrivateHeard, AspirationMoved, TradeLevelMoved, LessonsAgreed,
    LessonsCounted, LessonsEnded, AspirationLearned, ChangesSeen, GoodsHeld, HomeMoved, SettlementLeft, TieMoved,
    WindowOpened, FactEffectsAdded, PersonDeepened, PersonProfiled, ProfileExtended, AskMade, AskMet, AskGranted,
    AskClosed, MannerLanded, ThreatAnswered, ConversationEnded, ChildBorn, HeroKinMade, ChildNamed, EstateSettled,
    StateChange, PersonBorn, LivesNamed, TroubleEased, RoadWatched, LifeStoriesKept,
    LifeStoryTold,
)

from .reduce_crafts import _crafts, CRAFT_CHANGES
from .reduce_finds import _finds, FINDS_CHANGES
from .reduce_leisure import _leisure, LEISURE_CHANGES
from .reduce_intrigue import _intrigue, INTRIGUE_CHANGES
from .reduce_writer import _book_moved, _ECONOMY, _WORLD, _Writer, ChangeRejected


def _family(writer: _Writer, change: StateChange) -> None:
    """A family change (family.md, 13): the ``family`` section's, opened when first written."""
    try:
        writer.set(_FAMILY, _family_book.apply(writer.get(_FAMILY) or {}, writer.get(("simulation_state",)) or {},
                                               change))
    except _family_book.FamilyRefused as error:
        raise ChangeRejected(str(error)) from error


_FAMILY = ("simulation_state", "family")


def _estate(writer: _Writer, change: EstateSettled) -> None:
    """A dead person's estate executed by the economy (family.md, 5, Q-401): their account's coin to the heir's
    account (opened for them where they hold none, in the dead's part; always for a child heir, whose kept stall pays
    into it), or to the settlement's treasury; then the estate recorded by family."""
    dead, payee = change.npc_id, change.heir or change.treasury

    def settled(book: dict[str, Any]) -> dict[str, Any]:
        if change.held and change.heir and not _book.part_of(book, change.heir):  # a child's, for what is kept for them
            book = _book.opened(book, _book.part_of(book, dead) or _book.HOLDERS, change.heir)
        if not payee or not change.amount:
            return book
        if _book.cash_of(book, dead) < change.amount:
            raise _book.BookRefused(f"{dead}'s estate holds less than {change.amount}")
        if change.heir and not _book.part_of(book, change.heir):
            book = _book.opened(book, _book.part_of(book, dead) or _book.HOLDERS, change.heir)
        return _book.transfer(book, dead, payee, change.amount)

    _book_moved(writer, settled)
    _family(writer, change)


_BELIEF = ("simulation_state", "belief")
_JOBS = ("simulation_state", "jobs")


def _work(writer: _Writer, change: WorkChanged) -> None:
    """A change of someone's work (undertakings.md, section 3): their row of ``jobs``, one a person of the world."""
    if not isinstance(writer.get(_WORLD + ("npcs", change.npc_id)), dict):
        raise ChangeRejected(f"{change.npc_id} is no person of this world")
    try:
        writer.set(_JOBS, _jobs_book.apply(writer.get(_JOBS) or {}, change))
    except _jobs_book.JobsRefused as error:
        raise ChangeRejected(str(error)) from error


_UNDERTAKINGS = ("simulation_state", "undertakings")
_UNDERTAKING_CHANGES = (TroubleBegan, TroubleSettled, UndertakingBegan, StepPlanned, StepTaken, UndertakingSettled,
                        UndertakingEnded, SettlementWoke, CharacterKept, PlanChanged, MemberChanged,
                        UndertakingLearned, HeroPartChanged, DoubtRaised, DoubtAnswered, DoubtActed,
                        WindowOpened, TroubleEased, RoadWatched)


def _undertakings(writer: _Writer, change: StateChange) -> None:
    """What the world's people are up to (undertakings.md, section 14): the ``undertakings`` part's, opened when first
    written, with a pot's coin moved in the coin book beside it (section 6)."""
    before = writer.get(_UNDERTAKINGS) or {}
    try:
        after = _undertakings_book.apply(before, change)
    except _undertakings_book.UndertakingsRefused as error:
        raise ChangeRejected(str(error)) from error
    if isinstance(change, CharacterKept):
        people = writer.get(_WORLD + ("npcs",)) or {}
        if any(npc_id not in people for npc_id in change.npc_ids):
            raise ChangeRejected("only the world's people have a character kept")
    if isinstance(change, UndertakingBegan) and _s(change.undertaking.get("pot")):
        pot = _undertakings_book.pot_of(_s(change.undertaking.get("id")))
        if _s(change.undertaking.get("pot")) != pot:
            raise ChangeRejected(f"an undertaking's pot is {pot}")
        if not isinstance(writer.get(_ECONOMY), dict):
            raise ChangeRejected("an undertaking that handles coin needs a world whose economy is on")
        _book_moved(writer, lambda book: _book.opened(book, _book.POTS, pot))
    elif isinstance(change, StepTaken) and change.coins:
        pot = _s(_d(_d(before.get(_undertakings_book.LIVE)).get(change.undertaking_id)).get("pot"))
        if not pot or not change.from_account:
            raise ChangeRejected("coin moves only into an undertaking's own pot, from an account")
        _book_moved(writer, lambda book: _book.transfer(book, change.from_account, pot, change.coins))
    elif isinstance(change, UndertakingEnded):
        pot = _s(_d(_d(before.get(_undertakings_book.LIVE)).get(change.undertaking_id)).get("pot"))
        if pot:  # refused while it holds coin: coin sent to an account the book doesn't know would be destroyed
            _book_moved(writer, lambda book: _book.closed(book, pot))
    writer.set(_UNDERTAKINGS, after)


_SOCIAL = ("simulation_state", "social")


def _social(writer: _Writer, change: StateChange) -> None:
    """The world's people with each other (social-life.md, section 11): the ``social`` part's, opened when first
    written; a tie only between two of the world's people."""
    people = writer.get(_WORLD + ("npcs",)) or {}
    if isinstance(change, TieMoved) and (change.npc_id not in people or change.other_id not in people):
        raise ChangeRejected("a tie is between two of the world's people")
    if isinstance(change, MeetingsPlanned) and not _social_book.people_in(change.meetings) <= set(people):
        raise ChangeRejected("only the world's people meet")
    if isinstance(change, PeaceMoved) and not {change.npc_id, change.other_id} <= set(people):
        raise ChangeRejected("peace is made between two of the world's people")
    if isinstance(change, PrivateHeard) and change.npc_id != _social_book.HERO and change.npc_id not in people:
        raise ChangeRejected("only the world's people and the hero hear things")
    try:
        writer.set(_SOCIAL, _social_book.apply(writer.get(_SOCIAL) or {}, change))
    except _social_book.SocialRefused as error:
        raise ChangeRejected(str(error)) from error


_ASPIRATIONS = ("simulation_state", "aspirations")
_ASPIRATION_CHANGES = (AspirationMoved, TradeLevelMoved, LessonsAgreed, LessonsCounted, LessonsEnded, AspirationLearned,
                       SettlementLeft, ChangesSeen)


def _aspirations(writer: _Writer, change: StateChange) -> None:
    """What the world's people want from life (npc-lives.md, section 10): the ``aspirations`` part's, opened when
    first written; only the world's people want, learn and teach."""
    people = writer.get(_WORLD + ("npcs",)) or {}
    named = [getattr(change, "npc_id", "")] + ([_s(change.lesson.get("teacher")), _s(change.lesson.get("pupil"))]
                                              if isinstance(change, LessonsAgreed) else [])
    named += [_s(_d(row).get("npc_id")) for row in change.seen] if isinstance(change, ChangesSeen) else []
    if any(npc and npc not in people for npc in named):
        raise ChangeRejected("only the world's people want, learn and teach")
    try:
        writer.set(_ASPIRATIONS, _aspirations_book.apply(writer.get(_ASPIRATIONS) or {}, change))
    except _aspirations_book.AspirationsRefused as error:
        raise ChangeRejected(str(error)) from error


_LIFE_STORIES = ("simulation_state", "life_stories")


def _life_stories(writer: _Writer, change: LifeStoriesKept | LifeStoryTold) -> None:
    """The record of the life stories (life-stories.md, section 4), opened when first written: of the world's people
    alone, the dead among them."""
    people = writer.get(_WORLD + ("npcs",)) or {}
    told = [_d(change.open), *(_d(row) for row in change.aside or ())] if isinstance(change, LifeStoriesKept) else []
    if any(row and _s(row.get("npc_id")) not in people for row in told):
        raise ChangeRejected("a life story is one of the world's people's")
    try:
        writer.set(_LIFE_STORIES, _life_stories_book.apply(writer.get(_LIFE_STORIES) or {}, change))
    except _life_stories_book.LifeStoriesRefused as error:
        raise ChangeRejected(str(error)) from error


_HOMES = ("simulation_state", "homes")


def _homes(writer: _Writer, change: HomeMoved | GoodsHeld) -> None:
    """Where the world's people live now and what goods they hold (lives-that-change.md, section 3; Q-720): the
    ``homes`` part's, opened when first written; only the world's people move and hold."""
    from app.apps.rpg.foundation.state import homes_book as _homes_book

    if change.npc_id not in (writer.get(_WORLD + ("npcs",)) or {}):
        raise ChangeRejected("only the world's people move and hold goods")
    try:
        writer.set(_HOMES, _homes_book.apply(writer.get(_HOMES) or {}, change))
    except _homes_book.HomesRefused as error:
        raise ChangeRejected(str(error)) from error


_CONDUCT = ("simulation_state", "conduct")


def _conduct(writer: _Writer, change: ConductMoved) -> None:
    """What the hero's deeds did to their conduct (conduct-and-character.md, section 3): the ``conduct`` part's, by
    its own arithmetic."""
    from app.apps.rpg.foundation.state import conduct_book as _conduct_book

    try:
        writer.set(_CONDUCT, _conduct_book.apply(writer.get(_CONDUCT) or {}, change))
    except _conduct_book.ConductRefused as error:
        raise ChangeRejected(str(error)) from error


_CHARACTERS = ("simulation_state", "characters")


def _characters(writer: _Writer, change: CharacterChanged | CharacterNoted | CompanionSaw) -> None:
    """What events have made of people (conduct-and-character.md, section 6): the ``characters`` part's, by its own
    book."""
    from app.apps.rpg.foundation.state import character_book as _character_book

    try:
        writer.set(_CHARACTERS, _character_book.apply(writer.get(_CHARACTERS) or {}, change))
    except _character_book.CharacterRefused as error:
        raise ChangeRejected(str(error)) from error


def _venture(writer: _Writer, change: VentureOpened | VentureClosed) -> None:
    """A person's stall (undertakings.md, section 5): its holder in the coin book, its provider and offers at the
    market; on its last close all three go, its last coin to its owner."""
    holder = change.holder_id
    if not isinstance(writer.get(_ECONOMY), dict):
        raise ChangeRejected("a stall needs a world whose economy is on")
    if isinstance(change, VentureOpened):
        live = _d(_d(writer.get(_UNDERTAKINGS) or {}).get(_undertakings_book.LIVE)).get(change.undertaking_id)
        if not isinstance(live, dict) or _s(live.get("kind")) != "venture":
            raise ChangeRejected(f"no venture {change.undertaking_id} under way")
        if writer.get(_WORLD + ("providers", holder)) is not None:
            raise ChangeRejected(f"{holder} already sells")
        pot = _s(live.get("pot"))

        def opened(book: dict[str, Any]) -> dict[str, Any]:
            if _book.part_of(book, holder):
                raise ChangeRejected(f"{holder} already has an account")
            book = _book.with_record(book, _book.HOLDERS, holder, {"profile": dict(change.profile), _book.CASH: 0})
            return _book.transfer(book, pot, holder, change.amount) if change.amount else book

        _book_moved(writer, opened)
        writer.set(_WORLD + ("providers", holder), dict(change.provider))
        writer.set(_WORLD + ("offers", holder), [dict(row) for row in change.offers])
        return
    if not change.final:
        def closing(book: dict[str, Any]) -> dict[str, Any]:
            row = _book.record(book, holder)
            if not row.get("profile"):
                raise ChangeRejected(f"{holder} is no person's stall")
            return _book.with_record(book, _book.HOLDERS, holder, {**row, "profile": dict(change.profile)})

        _book_moved(writer, closing)
        return

    def gone(book: dict[str, Any]) -> dict[str, Any]:
        row = _book.record(book, holder)
        owner = _s(_d(row.get("profile")).get("owner"))
        if any(int(count or 0) > 0 for held in _d(row.get(_book.COUNTS)).values() for count in _d(held).values()):
            raise ChangeRejected(f"{holder} still has stock to sell off")
        cash = _book.cash_of(book, holder)
        book = _book.transfer(book, holder, owner, cash) if cash and owner else book
        return _book.closed(book, holder)

    _book_moved(writer, gone)
    for key in ("providers", "offers"):
        rows = writer.get(_WORLD + (key,))
        if isinstance(rows, dict) and holder in rows:
            writer.set(_WORLD + (key,), {name: row for name, row in rows.items() if name != holder})


def _belief(writer: _Writer, change: StateChange) -> None:
    """A belief change (belief-and-culture.md, section 15): the ``belief`` section's, opened when first written."""
    try:
        writer.set(_BELIEF, _belief_book.apply(writer.get(_BELIEF) or {}, change))
    except _belief_book.BeliefRefused as error:
        raise ChangeRejected(str(error)) from error


def apply_people(writer: _Writer, change: StateChange) -> bool:  # noqa: C901 - one branch per change type
    """The world's people: families, beliefs, work, undertakings, ties and character. ``False`` for a change that is not of these."""
    if isinstance(change, EstateSettled):
        _estate(writer, change)
    elif isinstance(change, ChildBorn):  # a new person of the world, then family's record (family.md, 8)
        child = str(change.person.get("id") or "")
        if not child.startswith("person:born:") or isinstance(writer.get(_WORLD + ("npcs", child)), dict):
            raise ChangeRejected(f"{child or '?'} is no new person")
        writer.set(_WORLD + ("npcs", child), copy_state(dict(change.person)))
        _family(writer, change)
    elif isinstance(change, PersonBorn):  # a world child, a new person of the world (living-world.md, 4)
        child = str(change.person.get("id") or "")
        if not child.startswith("person:lives:") or isinstance(writer.get(_WORLD + ("npcs", child)), dict):
            raise ChangeRejected(f"{child or '?'} is no new person")
        writer.set(_WORLD + ("npcs", child), copy_state(dict(change.person)))
        _family(writer, change)
    elif isinstance(change, LivesNamed):  # a world newborn named (living-world.md, 4, Q-458)
        row = writer.get(_WORLD + ("npcs", change.npc_id))
        if not change.npc_id.startswith("person:lives:") or not isinstance(row, dict) or row.get("unnamed") is not True:
            raise ChangeRejected(f"{change.npc_id} is no world newborn waiting for a name")
        writer.set(_WORLD + ("npcs", change.npc_id), {**{key: value for key, value in row.items() if key != "unnamed"},
                                                      "name": change.name})
    elif isinstance(change, ChildNamed):  # a child born in play named by the player (family.md, 8)
        row = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(row, dict) or row.get("unnamed") is not True:
            raise ChangeRejected(f"{change.npc_id} is no child waiting for a name")
        writer.set(_WORLD + ("npcs", change.npc_id), {**{key: value for key, value in row.items() if key != "unnamed"},
                                                      "name": change.name})
    elif isinstance(change, HeroKinMade):  # the hero's own kin, new people of the world (family.md, 9)
        for person in change.people:
            made = str(person.get("id") or "")
            if not made.startswith("person:hero_kin:") or isinstance(writer.get(_WORLD + ("npcs", made)), dict):
                raise ChangeRejected(f"{made or '?'} is no new person")
            writer.set(_WORLD + ("npcs", made), copy_state(dict(person)))
        _family(writer, change)
    elif isinstance(change, _family_book.FAMILY_CHANGES):
        _family(writer, change)
    elif isinstance(change, _belief_book.BELIEF_CHANGES):
        _belief(writer, change)
    elif isinstance(change, WorkChanged):
        _work(writer, change)
    elif isinstance(change, _UNDERTAKING_CHANGES):
        _undertakings(writer, change)
    elif isinstance(change, (TieMoved, MeetingsPlanned, PeaceMoved, PrivateHeard)):
        _social(writer, change)
    elif isinstance(change, _ASPIRATION_CHANGES):
        _aspirations(writer, change)
    elif isinstance(change, (LifeStoriesKept, LifeStoryTold)):
        _life_stories(writer, change)
    elif isinstance(change, (HomeMoved, GoodsHeld)):
        _homes(writer, change)
    elif isinstance(change, ConductMoved):
        _conduct(writer, change)
    elif isinstance(change, CRAFT_CHANGES):
        _crafts(writer, change)
    elif isinstance(change, FINDS_CHANGES):
        _finds(writer, change)
    elif isinstance(change, LEISURE_CHANGES):
        _leisure(writer, change)
    elif isinstance(change, INTRIGUE_CHANGES):
        _intrigue(writer, change)
    elif isinstance(change, (CharacterChanged, CharacterNoted, CompanionSaw)):
        _characters(writer, change)
    elif isinstance(change, (VentureOpened, VentureClosed)):
        _venture(writer, change)
    elif isinstance(change, PersonDeepened):
        person = writer.get(_WORLD + ("npcs", change.npc_id))
        if not isinstance(person, dict) or person.get("light") is not True:
            raise ChangeRejected(f"{change.npc_id} is no light person")
        writer.set(_WORLD + ("npcs", change.npc_id), {key: value for key, value in person.items() if key != "light"})
    elif isinstance(change, (PersonProfiled, ProfileExtended, AskMade, AskMet, AskGranted, AskClosed)):
        _people_terms(writer, change)
    elif isinstance(change, (MannerLanded, ThreatAnswered, ConversationEnded)):
        _people_mood(writer, change)
    elif isinstance(change, FactEffectsAdded):
        effects = [dict(row) for row in writer.get(_WORLD + ("fact_effects",)) or () if isinstance(row, dict)]
        writer.set(_WORLD + ("fact_effects",), [*effects, *(dict(row) for row in change.effects)])
    else:
        return False
    return True


_PROFILES = ("simulation_state", "npc_profiles")
_ASKS = ("simulation_state", "npc_asks")
_MANNER = ("simulation_state", "npc_manner")
_THREATS = ("simulation_state", "npc_threats")
_UNRESOLVED = frozenset({"open", "met"})


def _people_terms(writer: _Writer, change: Any) -> None:
    """A person's profile, come once; and the life of what they ask of the hero (real-people.md, 1 and 2): made,
    met, granted or closed, each from the state the last left it in."""
    if isinstance(change, PersonProfiled):
        if isinstance(writer.get(_PROFILES + (change.npc_id,)), dict):
            raise ChangeRejected(f"{change.npc_id} already has a profile")
        writer.set(_PROFILES + (change.npc_id,), {**dict(change.profile), "provenance": change.provenance})
        return
    if isinstance(change, ProfileExtended):  # beside the profile: the author's profile stays the world's own
        held = writer.get(_PROFILES + (change.npc_id,))
        held = dict(held) if isinstance(held, dict) else {}
        if set(change.fields) & set(held):
            raise ChangeRejected(f"{change.npc_id}'s profile has {sorted(set(change.fields) & set(held))} already")
        writer.set(_PROFILES + (change.npc_id,), {**held, **dict(change.fields)})
        return
    if isinstance(change, AskMade):
        if isinstance(writer.get(_ASKS + (change.ask_id,)), dict):
            raise ChangeRejected(f"ask {change.ask_id} already made")
        held = writer.get(_ASKS)
        if any(isinstance(row, dict) and row.get("npc_id") == change.npc_id and row.get("subject") == change.subject
               and row.get("status") in _UNRESOLVED for row in (held.values() if isinstance(held, dict) else ())):
            raise ChangeRejected(f"{change.npc_id} already asks about {change.subject}")
        writer.set(_ASKS + (change.ask_id,), {"ask_id": change.ask_id, "npc_id": change.npc_id,
                                              "subject": change.subject, "kind": change.kind, "about": change.about,
                                              "ways": dict(change.ways), "made_at": change.made_at,
                                              "expires_at": change.expires_at, "status": "open"})
        return
    row = writer.get(_ASKS + (change.ask_id,))
    if not isinstance(row, dict):
        raise ChangeRejected(f"no ask {change.ask_id}")
    status = row.get("status")
    if isinstance(change, AskMet):
        if status != "open":
            raise ChangeRejected(f"ask {change.ask_id} is {status}, not open")
        writer.set(_ASKS + (change.ask_id,), {**row, "status": "met", "met_at": change.met_at, "met_by": change.way,
                                               **({"look": dict(change.look)} if change.look else {})})
    elif isinstance(change, AskGranted):
        if status != "met":
            raise ChangeRejected(f"ask {change.ask_id} is {status}, not met")
        writer.set(_ASKS + (change.ask_id,), {**row, "status": "granted"})
    else:
        if status not in _UNRESOLVED:
            raise ChangeRejected(f"ask {change.ask_id} is already {status}")
        writer.set(_ASKS + (change.ask_id,), {**row, "status": "closed", "reason": change.reason})


def _people_mood(writer: _Writer, change: Any) -> None:
    """How the hero's manner landed today, and threats answered (real-people.md, 4, version 2)."""
    if isinstance(change, ConversationEnded):  # what a power read of them goes with the talk (powers.md, 6)
        read = writer.get(("simulation_state", "dialogue", "read"))
        if isinstance(read, dict) and read.get("npc_id") == change.npc_id:
            writer.set(("simulation_state", "dialogue", "read"), {})
    if isinstance(change, MannerLanded):
        held = writer.get(_MANNER + (change.npc_id,))
        held = dict(held) if isinstance(held, dict) and held.get("day") == change.day else {"day": change.day,
                                                                                            "points": 0, "counted": []}
        counted = [str(manner) for manner in held.get("counted") or ()]
        if change.manner in counted:
            raise ChangeRejected(f"{change.manner} already counted with {change.npc_id} today")
        points = max(-3, min(3, int(held.get("points") or 0) + change.points))
        writer.set(_MANNER + (change.npc_id,), {"day": change.day, "points": points,
                                                "counted": [*counted, change.manner]})
        return
    held = writer.get(_THREATS + (change.npc_id,))
    held = dict(held) if isinstance(held, dict) else {}
    if isinstance(change, ThreatAnswered):
        answered = [dict(row) for row in held.get("answered") or () if isinstance(row, dict)]
        held["answered"] = [*answered, {"reaction": change.reaction, "day": change.day}][-10:]
    else:
        held["ended_until"] = change.until
    writer.set(_THREATS + (change.npc_id,), held)

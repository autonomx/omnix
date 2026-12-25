"""Changes in the lives of the world's people: undertakings, ties, aspirations, homes, conduct and character."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .change_base import _Change


class WorkChanged(_Change):
    """Someone's work changes (undertakings.md, section 3): a stall opens or closes, someone is taken on or let go.
    ``row`` is their row of ``jobs`` from now on (``foundation/state/jobs_book.py``); ``None`` takes it away, when they
    are back at the work the world wrote and parted badly with nobody."""

    type: Literal["work_changed"] = "work_changed"
    npc_id: str = Field(min_length=1)
    row: dict[str, Any] | None = None
    cause: dict[str, str] = Field(default_factory=dict)  # what brought it: a ``kind`` and its ``id`` (not kept)


# -- undertakings: what the world's people are up to (undertakings.md, section 14) --------------------------------------
# Every one of these is the server's: a turn's report leaves them out (``quest/story.public_change``).


class TroubleBegan(_Change):
    """Someone has a trouble (undertakings.md, section 4): its whole record, ``foundation/state/undertakings_book``."""

    type: Literal["trouble_began"] = "trouble_began"
    trouble: dict[str, Any] = Field(default_factory=dict)


class TroubleSettled(_Change):
    """A trouble is over, and how: ``paid``, ``answered``, ``forgiven`` or ``lapsed`` (section 4). ``cause`` is what
    ended it, when something did: a ``kind`` (plan, loan, gift, meeting, road) and its ``id`` (life-stories.md)."""

    type: Literal["trouble_settled"] = "trouble_settled"
    trouble_id: str = Field(min_length=1)
    how: Literal["paid", "answered", "forgiven", "lapsed"]
    day: int = Field(ge=0)
    cause: dict[str, str] = Field(default_factory=dict)


class TroubleEased(_Change):
    """Part of what someone owes or is short of was found (life-stories.md, section 4): given, or lent for it. It stays
    found, whatever becomes of the loan or of the plan that was raising the rest."""

    type: Literal["trouble_eased"] = "trouble_eased"
    trouble_id: str = Field(min_length=1)
    coins: int = Field(gt=0)
    by: str = "hero"
    cause: dict[str, str] = Field(default_factory=dict)
    day: int = Field(ge=0)


class RoadWatched(_Change):
    """The road a keeper lives by is open again, from ``day`` (``None``: it is choked once more), told on the trouble
    it had brought them (life-stories.md, section 4). A week of it ends the trouble."""

    type: Literal["road_watched"] = "road_watched"
    trouble_id: str = Field(min_length=1)
    day: int | None = Field(default=None, ge=0)


class UndertakingBegan(_Change):
    """Someone begins an undertaking (section 3): its whole record. Opens its pot when it names one (section 6)."""

    type: Literal["undertaking_began"] = "undertaking_began"
    undertaking: dict[str, Any] = Field(default_factory=dict)


class StepPlanned(_Change):
    """A step of an undertaking is planned, or planned once more (section 3): the whole step, by its ``step`` id."""

    type: Literal["step_planned"] = "step_planned"
    undertaking_id: str = Field(min_length=1)
    step: dict[str, Any] = Field(default_factory=dict)


class StepTaken(_Change):
    """What became of a step at its minute (section 3): its state, what it gave, who noticed. ``coins`` move into the
    undertaking's pot from ``from_account`` with it (a sum raised, section 6)."""

    type: Literal["step_taken"] = "step_taken"
    undertaking_id: str = Field(min_length=1)
    step_id: str = Field(min_length=1)
    state: Literal["under_way", "done", "failed", "missed", "spoiled"]
    minute: int = Field(ge=0)
    gave: dict[str, Any] = Field(default_factory=dict)
    seen_by: tuple[str, ...] = ()
    coins: int = Field(default=0, ge=0)
    from_account: str = ""
    hero_saw: bool = False  # the hero was where it was done, then (a sign, section 8)
    by_hero: bool = False  # the hero did it, in its person's place (section 9: help, spoil)


class UndertakingSettled(_Change):
    """How it came out (section 3): ``worked``, ``partly``, ``failed``, ``stopped`` or ``dropped``, with its cause; the
    stage of what follows begins."""

    type: Literal["undertaking_settled"] = "undertaking_settled"
    undertaking_id: str = Field(min_length=1)
    result: Literal["worked", "partly", "failed", "stopped", "dropped"]
    cause: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(ge=0)


class UndertakingEnded(_Change):
    """It is over (section 14): refused while its pot holds coin; the pot is closed, its members rest, the place keeps
    the day its kind last ended, and a trouble it did not settle has the kind in ``tried``."""

    type: Literal["undertaking_ended"] = "undertaking_ended"
    undertaking_id: str = Field(min_length=1)
    day: int = Field(ge=0)


class UndertakingLearned(_Change):
    """One fact the hero learned of an undertaking (undertakings.md, section 8): who, what, where, when, why or how,
    its value as code wrote it, how it was learned and from whom. Sent in the turn's report: the hero has it."""

    type: Literal["undertaking_learned"] = "undertaking_learned"
    undertaking_id: str = Field(min_length=1)
    fact: Literal["who", "what", "where", "when", "why", "how"]
    value: str = Field(min_length=1)
    how: Literal["overheard", "listened", "seen", "told", "word"]
    source: str = ""
    day: int = Field(default=0, ge=0)


HeroPart = Literal["none", "invited", "taking_part", "excluded", "left"]
DoubtWhat = Literal["listened", "asked", "refused", "seen_with_law", "warned", "spoiled", "left", "robbed_first",
                    "turning", "absent"]


class HeroPartChanged(_Change):
    """The hero's part in an undertaking (undertakings.md, section 10), the one place it is kept: ``none``,
    ``invited``, ``taking_part``, ``excluded`` or ``left``, and ``by`` whom (who asked them in, or turned them away).
    ``did`` is one thing the hero did in it (section 9: ``{"move", ...}``), kept with it, for what follows to read:
    a step helped, a warning, what the law was told. Sent in the turn's report: the hero has it."""

    type: Literal["hero_part_changed"] = "hero_part_changed"
    undertaking_id: str = Field(min_length=1)
    part: HeroPart
    by: str = ""
    did: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)


class DoubtRaised(_Change):
    """What a member holds against the hero (section 10): what it is, the committed ``event`` it points to, who saw
    it, ``source`` when another member told them of it ("" when it was their own eyes), its weight. Never sent."""

    type: Literal["doubt_raised"] = "doubt_raised"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    what: DoubtWhat
    event: str = Field(min_length=1)
    source: str = ""
    seen_by: tuple[str, ...] = ()
    weight: int = Field(ge=1, le=3)
    day: int = Field(default=0, ge=0)


class DoubtAnswered(_Change):
    """A doubt struck out (section 10): by the hero's ``account``, a friend's ``word`` or a ``proof``. Never sent."""

    type: Literal["doubt_answered"] = "doubt_answered"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    event: str = Field(min_length=1)
    how: Literal["account", "word", "proof"]
    day: int = Field(default=0, ge=0)


class DoubtActed(_Change):
    """A member acts on what they hold (section 10), one step further a day at most and each step after the one
    before it, so the rule of warning holds: they ``asked`` about the hero (the sign), gave a ``false_day``, ``excluded``
    them, or ``called_off`` the whole of it. Never sent."""

    type: Literal["doubt_acted"] = "doubt_acted"
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    level: int = Field(ge=1, le=4)
    act: Literal["asked", "false_day", "excluded", "called_off"]
    day: int = Field(default=0, ge=0)


class WindowOpened(_Change):
    """Its window has begun with the hero in it (section 11): taking part (``part``) or lying in wait (``in_wait``),
    at the place at its start. It stays open to its end, and the hero's turns there are played while it is: the act's
    minute is the turn that does it, or the end. Never sent."""

    type: Literal["window_opened"] = "window_opened"
    undertaking_id: str = Field(min_length=1)
    how: Literal["part", "in_wait"]
    minute: int = Field(ge=0)


class TieMoved(_Change):
    """How one person feels toward another, or a way they know each other, moved (social-life.md, section 3): the
    two's row, written only when something moved it. ``warmth`` is ``npc_id``'s new warmth toward ``other_id``, and
    ``start`` where it began (kept the first time, for fading back and for dropping the row); ``kept`` adds a kept word
    and ``unkept`` lets one go; ``replaces`` names the row dropped to make room. Never sent."""

    type: Literal["tie_moved"] = "tie_moved"
    npc_id: str = Field(min_length=1)
    other_id: str = Field(min_length=1)
    warmth: int | None = Field(default=None, ge=-3, le=3)
    start: int = Field(default=0, ge=-3, le=3)
    kept: str = ""
    unkept: str = ""
    why: str = ""
    day: int = Field(ge=0)
    replaces: str = ""


class MeetingsPlanned(_Change):
    """The day's meetings (social-life.md, section 4): each ``{"id", "reason", "who", "at", "from", "to", "seen",
    "visited"}``; they replace the day before's, whose people are kept so nobody meets two days running. ``away``:
    one person each keeping out of someone's way, ``{"id", "who", "at", "from", "to", "seen"}``. Never sent."""

    type: Literal["meetings_planned"] = "meetings_planned"
    day: int = Field(ge=0)
    meetings: list[dict[str, Any]] = Field(default_factory=list)
    away: list[dict[str, Any]] = Field(default_factory=list)


class PrivateHeard(_Change):
    """A private thing someone now knows, or no longer keeps (social-life.md, section 6): ``heard`` is the row
    ``{"id", "about", "what", "subject", "from", "first", "sure", "day", "knows"}`` (``sure`` one of ``saw``, ``told``,
    ``they_say``), and ``dropped`` the ids that go (forgotten, or making room). ``npc_id`` may be ``hero``. Never sent but
    the hero's own."""

    type: Literal["private_heard"] = "private_heard"
    npc_id: str = Field(min_length=1)
    heard: dict[str, Any] = Field(default_factory=dict)
    dropped: list[str] = Field(default_factory=list)
    day: int = Field(ge=0)


class PeaceMoved(_Change):
    """What the hero did, or what became of it, between two people at odds (life-stories-next.md, section 4). ``row`` is
    all that is kept of the two from here on (``social_book``), nothing when nothing is. ``over`` names what stands
    between them: open quarrels, and wishes for peace or to be forgiven. ``turn``: ``ready`` or ``refused``, whoever
    was spoken to (``other_id``) for ``npc_id``; ``named``, an hour for the two; ``goes_on``, one of them couldn't come;
    ``missed``, the hero didn't; ``mended`` or ``worse``, how it went; ``lapsed``, no hour was named; ``broken`` by the
    hero's own doing since; ``over``, nothing of it stands any more, and ``soured``, another go-between made it worse;
    ``held`` and ``runs``, the days that wait for that go-between; ``sided`` with ``npc_id``; ``passed`` on to
    ``other_id`` what ``npc_id`` said, and ``came_out``, that they know; ``forgotten``, what counts no longer. Never
    sent: the turn's lines tell the hero what they see of it."""

    type: Literal["peace_moved"] = "peace_moved"
    npc_id: str = Field(min_length=1)
    other_id: str = Field(min_length=1)
    turn: Literal["ready", "refused", "named", "goes_on", "missed", "mended", "worse", "lapsed", "broken", "over",
                  "soured", "held", "runs", "sided", "passed", "came_out", "forgotten"]
    over: list[str] = Field(default_factory=list)
    row: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(ge=0)


class AspirationMoved(_Change):
    """Someone's aspiration taken up, acted on, changed, set aside, taken up again, reached, given up or left
    unfulfilled; a way that failed (``tried``) or the days of better work done (``worked``) (npc-lives.md, sections 2
    and 6). ``id`` is the aspiration's: a new one takes the row and the old goes into its past. ``settlement`` marks a
    turn in that settlement's life (section 5); the turns ``paused`` and ``unpaused`` stop its clocks for a settled
    life and move them on by the days between (life-stories.md, Q-996, Q-1002). ``step`` is what a step of it was about
    (life-stories-next.md, section 3): ``with`` whom, the ``need``, the ``trouble`` that came first, the ``undertaking``
    or ``lesson`` it came of, ``due``, the day of an answer, and ``hero`` when it was their doing; ``since``, the day it
    began, for a step that is the first thing written of a wish they began the campaign with. ``replaces`` names a dead person's row dropped for room; ``keep_past``
    is 6 for someone the hero has met, else 1. Never sent."""

    type: Literal["aspiration_moved"] = "aspiration_moved"
    npc_id: str = Field(min_length=1)
    id: str = Field(min_length=1)
    wants: str = Field(min_length=1)
    of: dict[str, Any] = Field(default_factory=dict)
    because: dict[str, Any] = Field(default_factory=dict)
    state: str = "pursued"
    turn: str = "taken"
    until: int | None = None
    tried: dict[str, Any] | None = None
    worked: int | None = Field(default=None, ge=0)
    cause: dict[str, Any] = Field(default_factory=dict)
    settlement: str = ""
    replaces: str = ""
    keep_past: int = Field(default=6, ge=1, le=6)
    step: dict[str, Any] = Field(default_factory=dict)
    since: int | None = Field(default=None, ge=0)
    day: int = Field(ge=0)


class TradeLevelMoved(_Change):
    """What someone can do at a trade changed (npc-lives.md, section 4): ``level`` one of learning, able, master, or
    None when the row goes (death, or a year unpractised while learning); ``why`` how (a teacher's id, the days).
    Never sent."""

    type: Literal["trade_level_moved"] = "trade_level_moved"
    npc_id: str = Field(min_length=1)
    trade: str = Field(min_length=1)
    level: str | None = None
    why: dict[str, Any] = Field(default_factory=dict)
    day: int = Field(ge=0)


class LessonsAgreed(_Change):
    """A teacher and a pupil agreed (npc-lives.md, section 4): ``lesson`` is ``{"id", "teacher", "pupil", "trade",
    "at", "hour", "weekdays", "since", "undertaking"}``, with ``way`` when the pupil travels to it. Never sent."""

    type: Literal["lessons_agreed"] = "lessons_agreed"
    lesson: dict[str, Any] = Field(default_factory=dict)


class LessonsCounted(_Change):
    """A day of practice for each lesson named, counted once at the day's turn-over (npc-lives.md, section 4). Never
    sent."""

    type: Literal["lessons_counted"] = "lessons_counted"
    day: int = Field(ge=0)
    lessons: list[str] = Field(default_factory=list)


class LessonsEnded(_Change):
    """An arrangement to teach ends (npc-lives.md, section 4): ``why`` learned, lapsed, gone (one of them dead or
    away). Never sent."""

    type: Literal["lessons_ended"] = "lessons_ended"
    lesson_id: str = Field(min_length=1)
    why: str = ""
    day: int = Field(ge=0)


class AspirationLearned(_Change):
    """The hero learned what someone wants from life (npc-lives.md, section 8): ``how`` told (by them) or heard (from
    ``source``); or, ``step``, how it goes on, up to that step of it (life-stories-next.md, section 3). The only one of the aspirations' changes a turn's report carries."""

    type: Literal["aspiration_learned"] = "aspiration_learned"
    npc_id: str = Field(min_length=1)
    aspiration_id: str = Field(min_length=1)
    how: str = "told"
    source: str = ""
    step: int = Field(default=0, ge=0)
    day: int = Field(ge=0)


class SettlementLeft(_Change):
    """The hero's place stopped belonging to a settlement (npc-lives.md, section 8): the day and the world's minute,
    to tell what changed there when they come back. Never sent."""

    type: Literal["settlement_left"] = "settlement_left"
    settlement: str = Field(min_length=1)
    day: int = Field(ge=0)
    minute: int = Field(ge=0)
    tick: int = Field(default=0, ge=0)  # meetings are kept by the world's tick (hero_knowledge)


class ChangesSeen(_Change):
    """What the hero saw had changed among people they had met, coming back to a settlement after 14 days or more
    (npc-lives.md, section 8): up to three ``{"npc_id", "what", "since"}``, only what can be seen. Never sent."""

    type: Literal["changes_seen"] = "changes_seen"
    settlement: str = Field(min_length=1)
    seen: list[dict[str, Any]] = Field(default_factory=list)
    day: int = Field(ge=0)


class LifeStoriesKept(_Change):
    """The life stories' record after a turn (life-stories.md, section 4): the parts that changed, whole. It holds
    what the hero hasn't heard of. Never sent."""

    type: Literal["life_stories_kept"] = "life_stories_kept"
    day: int = Field(ge=0)
    open: dict[str, Any] | None = None  # {}: they follow nobody now
    aside: list[dict[str, Any]] | None = None
    over: list[dict[str, Any]] | None = None
    deeds: dict[str, list[dict[str, Any]]] | None = None


class LifeStoryTold(_Change):
    """A chapter of a life story written (life-stories.md, section 4, *Telling it*): its title and text, with the one
    sentence that says what the story is about when it changed, the person's own goal it turns on (once a story) and
    which of the open things it turns on. ``missing`` are the questions a last chapter leaves without an answer, taken so
    after enough tries. ``failed`` for a try that came to nothing: what was written was refused, or no model answered.
    Never sent: the card shows it."""

    type: Literal["life_story_told"] = "life_story_told"
    story_id: str = Field(min_length=1)
    n: int = Field(ge=1)
    title: str = Field(default="", max_length=120)
    text: str = Field(default="", max_length=2000)
    wording: str = Field(default="", max_length=200)
    goal: str = ""
    lead: str = ""
    failed: Literal["", "refused", "unreached"] = ""
    missing: list[str] = Field(default_factory=list)
    day: int = Field(ge=0)


class HomeMoved(_Change):
    """Someone of the world moves to another settlement (lives-that-change.md, section 3): their home there from
    ``day``, read before the world's rows by whoever asks where they live. Never sent."""

    type: Literal["home_moved"] = "home_moved"
    npc_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)
    from_settlement: str = Field(min_length=1)
    day: int = Field(ge=0)
    cause: dict[str, str] = Field(default_factory=dict)  # what brought it: a ``kind`` and its ``id`` (not kept)


class GoodsHeld(_Change):
    """Goods of one group a person holds of their own, ``delta`` units more or fewer (undertakings.md, Q-720): a haul
    taken, a load sold to a fence. Never sent."""

    type: Literal["goods_held"] = "goods_held"
    npc_id: str = Field(min_length=1)
    group: str = Field(min_length=1)
    delta: int
    why: str = ""
    day: int = Field(ge=0)


class PlanChanged(_Change):
    """An undertaking's plan changes (section 14): its ``window`` (where and when it is done, and who must be there),
    and whose idea it was (``by``: a member, the rules, or the hero, whose idea the window then keeps as ``idea``). A
    window put off counts in ``put_off``. ``aim`` replaces the aim when set: a target warned (``warned``)."""

    type: Literal["plan_changed"] = "plan_changed"
    undertaking_id: str = Field(min_length=1)
    window: dict[str, Any] = Field(default_factory=dict)
    by: str = ""
    aim: dict[str, Any] = Field(default_factory=dict)


class MemberChanged(_Change):
    """Someone joins an undertaking, or is no longer in it (section 3): ``npc_id``, their ``role``, and ``in``."""

    type: Literal["member_changed"] = "member_changed"
    harms = True  # no child is in anyone's undertaking (undertakings.md, 4)
    undertaking_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    role: Literal["leader", "partner", "hand"] = "partner"
    joined: bool = True
    day: int = Field(ge=0)


class SettlementWoke(_Change):
    """A settlement has its days from now on (section 4): the hero has come to it."""

    type: Literal["settlement_woke"] = "settlement_woke"
    settlement: str = Field(min_length=1)
    day: int = Field(ge=0)


class CharacterKept(_Change):
    """Their bent has decided something that happened, so it is who they are from now on (section 4): into ``bents``."""

    type: Literal["character_kept"] = "character_kept"
    npc_ids: tuple[str, ...] = Field(min_length=1)


class VentureOpened(_Change):
    """A person's stall opens (section 5): its holder with the pot's coin as its cash, the provider and its offers at the
    market. ``WorkChanged`` comes with it for the keeper's hours."""

    type: Literal["venture_opened"] = "venture_opened"
    undertaking_id: str = Field(min_length=1)
    holder_id: str = Field(min_length=1)
    profile: dict[str, Any] = Field(default_factory=dict)
    provider: dict[str, Any] = Field(default_factory=dict)
    offers: list[dict[str, Any]] = Field(default_factory=list)
    amount: int = Field(default=0, ge=0)


class VentureClosed(_Change):
    """A person's stall closes (section 5). First its share and pitch stop, and it sells off what it has (``profile``);
    once its stock is gone, ``final`` removes the provider, its offers and the account, its last coin to its owner."""

    type: Literal["venture_closed"] = "venture_closed"
    holder_id: str = Field(min_length=1)
    final: bool = False
    profile: dict[str, Any] = Field(default_factory=dict)


class ConductDeed(BaseModel):
    """One deed of the hero's as conduct counts it (conduct-and-character.md, section 3): the table's row (``kind``),
    whom and where, and the theft behind it."""

    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=1)
    target: str = ""  # a person: whom it was done to, or who was promised
    place: str = ""
    act_id: str = ""  # a theft's own id: what giving it back undoes
    share: int = Field(default=0, ge=0, le=1000)  # of a theft given back: thousandths of all it took


class ConductMoved(_Change):
    """What this turn's deeds did to the hero's conduct (conduct-and-character.md, section 3): the deeds in the order
    they were committed, worked out by the part's own arithmetic; ``attacked`` who is now remembered as someone the
    hero struck or threatened first, and ``settled`` who no longer is. With the setting off only the last two are
    sent. Never sent to a player, a companion or a model."""

    type: Literal["conduct_moved"] = "conduct_moved"
    day: int = Field(default=0, ge=0)
    deeds: list[ConductDeed] = Field(default_factory=list)
    attacked: list[str] = Field(default_factory=list)
    settled: list[str] = Field(default_factory=list)


class CharacterChanged(_Change):
    """Someone is a little other than they were (conduct-and-character.md, section 6): one ``trait`` moved by one
    (``was`` and ``now`` numbers), or one ``leaning`` by one step (``for``, ``against`` or none). ``because``: the
    event, of whom, its cause, and what the dead were to them. ``uses``: it used up their year and the settlement's
    quarter (every cause but an author's). ``spoken``: the hero had spoken with them by then; ``bent``: laid over a
    bent, for want of a profile; ``swayed``: by the hero's example, once for good. Never sent as it stands."""

    type: Literal["character_changed"] = "character_changed"
    npc_id: str = Field(min_length=1)
    trait: str = ""
    leaning: str = ""
    was: int | str = ""
    now: int | str = ""
    because: dict[str, str] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)
    settlement: str = ""
    year: int = 0
    quarter: int = Field(default=0, ge=0, le=3)
    uses: bool = True
    spoken: bool = False
    bent: bool = False
    swayed: bool = False


class CharacterTheft(BaseModel):
    """One of someone's own thefts, as ``characters.crimes`` keeps it: whose, which act ("" for all), its day."""

    model_config = ConfigDict(extra="forbid")
    npc_id: str = Field(min_length=1)
    act_id: str = ""
    day: int = Field(default=0, ge=0)


class CharacterNoted(_Change):
    """What happened to people, noted, looked at, left to wait or done with (conduct-and-character.md, section 6):
    ``events`` the new ones whole, ``gone`` and ``waits`` by id; thefts begun, ``struck`` off, ``counted`` as
    unanswered, and the counts ``spent`` in a pattern (section 7); ``noticed`` whom the hero has now spoken with since
    their change; ``emptied`` when the setting is off. Never sent."""

    type: Literal["character_noted"] = "character_noted"
    day: int = Field(default=0, ge=0)
    events: list[dict[str, Any]] = Field(default_factory=list)
    gone: list[str] = Field(default_factory=list)
    waits: list[str] = Field(default_factory=list)
    thefts: list[CharacterTheft] = Field(default_factory=list)
    struck: list[CharacterTheft] = Field(default_factory=list)
    counted: list[CharacterTheft] = Field(default_factory=list)
    spent: list[str] = Field(default_factory=list)
    noticed: list[str] = Field(default_factory=list)
    emptied: bool = False


class CompanionTally(BaseModel):
    """How many of the turn's deeds a companion saw go each way on one scale."""

    model_config = ConfigDict(extra="forbid")
    npc_id: str = Field(min_length=1)
    scale: str = Field(min_length=1)
    good: int = Field(default=0, ge=0)
    bad: int = Field(default=0, ge=0)


class CompanionSaw(_Change):
    """What the turn's deeds of the hero's showed the companions who saw them (conduct-and-character.md, section 7),
    and ``left``: whose tally goes, companions no more. Never sent."""

    type: Literal["companion_saw"] = "companion_saw"
    tallies: list[CompanionTally] = Field(default_factory=list)
    left: list[str] = Field(default_factory=list)

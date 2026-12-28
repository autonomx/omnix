"""Changes of play: place and time, quests, talk, what is known and heard, directions and combat."""
from __future__ import annotations

from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.state.witnesses import shown_journal

from .change_base import _Change


class LocationChanged(_Change):
    type: Literal["location_changed"] = "location_changed"
    location_id: str = Field(min_length=1)
    location_name: str = ""


class PresenceChanged(_Change):
    """Who is present where the hero is."""

    type: Literal["presence_changed"] = "presence_changed"
    location_id: str = Field(min_length=1)
    present_npc_ids: tuple[str, ...] = ()


class PersonWhereabouts(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    npc_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)
    activity: str = ""
    lent: bool = False  # only while something holds them there: no place to stay in after (life-stories.md)


class WhereaboutsChanged(_Change):
    """Where the world's people went as time passed, and what they are doing there (their routines, RQ-2.7)."""

    type: Literal["whereabouts_changed"] = "whereabouts_changed"
    people: tuple[PersonWhereabouts, ...] = Field(min_length=1)


class TimeAdvanced(_Change):
    """The turn's ticks of the campaign clock, and the in-game minutes they took (the world tick moves the clock)."""

    type: Literal["time_advanced"] = "time_advanced"
    ticks: int = Field(default=1, ge=0)
    minutes: int = Field(default=0, ge=0)


class TurnCounted(_Change):
    type: Literal["turn_counted"] = "turn_counted"
    turn_count: int = Field(ge=0)


class TurnPlayed(_Change):
    """One of the hero's turns is over (action-points.md, 7): what cooldowns, the story's pace and encounters count. In a
    fight a command that leaves the hero's turn open, a step on the grid or one the fight refuses, plays none."""

    type: Literal["turn_played"] = "turn_played"
    played_turns: int = Field(ge=0)


class DayBegan(_Change):
    """The world's day ``day`` begins (politics.md, section 10): the changes after it, up to the next, are that day's.
    It guards the day's turn-over: ``runtime_state.day_turned`` is set to ``day``, refused unless it is the next."""

    type: Literal["day_began"] = "day_began"
    day: int = Field(ge=0)


# A quest's statuses (dynamic-quests.md): ``held`` a story quest made but not yet offered, ``inactive`` set aside by
# the player (the world keeps running), ``awaiting_chapter`` a story waiting for its next chapter, ``abandoned`` given
# up after taking it on, ``expired`` an offer that lapsed.
QuestStatus = Literal["held", "available", "active", "inactive", "awaiting_chapter", "completed", "failed",
                      "abandoned", "expired"]
QUEST_STATUSES: tuple[str, ...] = get_args(QuestStatus)
QUEST_TAKEN = frozenset({"active", "inactive", "awaiting_chapter"})  # taken on and not yet ended
QUEST_ENDED = frozenset({"completed", "failed", "abandoned", "expired"})


class QuestStatusChanged(_Change):
    type: Literal["quest_status_changed"] = "quest_status_changed"
    quest_id: str = Field(min_length=1)
    status: QuestStatus
    by_log: bool = False  # the player's own management of the quest log, not an event of the story
    # Why it ended, where the hero answers for it (conduct-and-character.md, 3): its time ran out, or they gave it up.
    cause: Literal["", "time", "given_up"] = ""
    # How the hero went when they took it up before its giver (stealth-and-intrigue.md, 16): ``look`` is ``hero`` for
    # their bare face under their own name, which takes an older look off the row.
    look: dict[str, str] = Field(default_factory=dict)


class QuestArchived(_Change):
    """An ended quest moved out of the quest log, or back (dynamic-quests.md, 7); nothing changes in the world."""

    type: Literal["quest_archived"] = "quest_archived"
    quest_id: str = Field(min_length=1)
    archived: bool = True


class QuestPlaceReached(_Change):
    type: Literal["quest_place_reached"] = "quest_place_reached"
    quest_id: str = Field(min_length=1)
    location_id: str = Field(min_length=1)


class EncounterSpotted(_Change):
    """What a member scouting ahead spotted waiting where the hero has come (party.md, 3), before it started: a road
    creature (``foe``) or a wayside card (``card_id``), named ``what``, seen at the campaign minute ``at`` after a road
    of ``minutes``. An empty ``place`` clears it (met, gone around, or moved on)."""

    type: Literal["encounter_spotted"] = "encounter_spotted"
    place: str = ""
    foe: str = ""
    card_id: str = ""
    what: str = ""
    minutes: int = Field(default=0, ge=0)
    at: int = Field(default=0, ge=0)
    came_from: str = ""  # where the journey set out: going back there leaves it behind


class SmallTalkMark(BaseModel):
    """That an exchange was small talk the hero joined, nothing in it established (npc-chatter.md, 6): the world's
    entries the answer named by chance, those the overheard lines truly spoke of, and those its plan held."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    named: tuple[str, ...] = ()
    real: tuple[str, ...] = ()
    held: tuple[str, ...] = ()


class DialogueExchanged(_Change):
    """What was said between the hero and someone, kept for the conversation's continuity; they are now the one the
    hero is talking to."""

    type: Literal["dialogue_exchanged"] = "dialogue_exchanged"
    npc_id: str = Field(min_length=1)
    name: str = ""
    player_line: str = ""
    npc_line: str = ""
    step: str = ""  # the quest step the line answers, as the reading proposed and the plan accepted (EV-3)
    manner: str = ""  # how the hero said it, the reading's label when it is one of MANNERS (party.md, 10: a flirt)
    small_talk: SmallTalkMark | None = None
    present: tuple[str, ...] = ()  # who was there and awake to hear it (conduct-and-character.md, step 1b)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it

    def reported(self) -> "DialogueExchanged":
        """As the turn's outcome tells it: a mark's entries are people and places the hero has never heard of, and who
        else heard it is no news for the player."""
        return self.model_copy(update={"present": (), **({"small_talk": SmallTalkMark()} if self.small_talk is not None
                                                         else {})})


class MapStateProjected(_Change):
    """The world map the play screen shows, projected from where the hero stands (``map_world_integration``): the
    sheet's map state, and its place on the sheet."""

    type: Literal["map_state_projected"] = "map_state_projected"
    map_state: dict[str, Any]
    location_id: str = Field(min_length=1)


class InteractionRecorded(_Change):
    """The turn's interaction on the campaign's timeline (its bookkeeping, roadmap §4.1 step 9): the event appended
    (the timeline keeps the last 50), the sequence and state revision it carries the campaign's, the recent
    interactions the last 12, and the event the last interaction."""

    type: Literal["interaction_recorded"] = "interaction_recorded"
    event: dict[str, Any]


class InteractionsReplayed(_Change):
    """Interactions the campaign's event log holds, merged into its timeline on load (one per interaction id, in
    sequence order, the last 50 kept); the sequence and revision never go back."""

    type: Literal["interactions_replayed"] = "interactions_replayed"
    events: list[dict[str, Any]]


class LifecycleRecorded(_Change):
    """An interaction's lifecycle (resolved, narrated): kept by its id (the last 64), its turn's interaction by the
    turn id, and the interaction's timeline event carrying it."""

    type: Literal["lifecycle_recorded"] = "lifecycle_recorded"
    interaction_id: str = Field(min_length=1)
    turn_id: str = ""
    lifecycle: dict[str, Any]


class InteractionPresented(_Change):
    """How a recent interaction is presented (the narrative engine's canonical projection): ``fields`` set on the
    recent interaction of ``turn_id`` or ``response_id``, else on the latest."""

    type: Literal["interaction_presented"] = "interaction_presented"
    turn_id: str = ""
    response_id: str = ""
    fields: dict[str, Any]


class QuestStepCompleted(_Change):
    """A stage of a quest of steps done (quests.md): the quest now stands at ``stage``, the way it was done (the
    branch, when the stage had more than one), and what it asks next."""

    type: Literal["quest_step_completed"] = "quest_step_completed"
    quest_id: str = Field(min_length=1)
    stage: int = Field(ge=1)
    step_id: str = ""
    branch: int | None = None
    next_objective: str = ""


class QuestProgressed(_Change):
    """A quest's running tallies (the creatures of a "defeat" step felled so far)."""

    type: Literal["quest_progressed"] = "quest_progressed"
    quest_id: str = Field(min_length=1)
    counts: dict[str, int] = Field(default_factory=dict)


class QuestTimeHeld(_Change):
    """Minutes in which a flood or a wildfire alone kept the hero from a quest's step, off its deadline and off its
    chapter's (living-nature.md, 4.4)."""

    type: Literal["quest_time_held"] = "quest_time_held"
    quest_id: str = Field(min_length=1)
    minutes: int = Field(ge=0)
    chapter_minutes: int = Field(default=0, ge=0)


class RevisionRestored(_Change):
    """The game as it stood at an earlier revision, restored as a new revision (rewind.md): the sheet, the simulation
    and the game's runtime sections are the earlier document's; the campaign's bookkeeping (its revision, its
    interactions and narrations) goes on, so history is never rewritten."""

    type: Literal["revision_restored"] = "revision_restored"
    source_revision: int = Field(ge=0)
    document: dict[str, Any]


class KnowledgeShared(_Change):
    """Something a person knows, now known to the hero."""

    type: Literal["knowledge_shared"] = "knowledge_shared"
    npc_id: str = Field(min_length=1)
    fact_id: str = Field(min_length=1)
    overheard: bool = False  # heard from hiding: this person never told the hero (stealth-and-intrigue.md, 12)


# A group's standing with the hero, in words: the band's lower bound, highest first (EV-1, question 2).
STANDING_BANDS = ((50, "trusted"), (20, "respected"), (-19, "neutral"), (-49, "wary"), (-100, "hostile"))


def standing_band(value: int) -> str:
    return next(band for floor, band in STANDING_BANDS if value >= floor)


# How the hero knows an entry, weakest first: a stronger kind replaces a weaker one, never the reverse (EV-1).
KNOWING_RANK = {"": 0, "heard_of": 1, "met": 2, "visited": 2}


class EntryMet(_Change):
    """An entry of the world the hero now knows (evolution roadmap EV-1): a person or creature met, a place
    visited, a thing held, a quest or group heard of. A stronger kind replaces a weaker one, never the reverse."""

    type: Literal["entry_met"] = "entry_met"
    entry_id: str = Field(min_length=1)
    kind: Literal["heard_of", "met", "visited"] = "met"
    source: str = ""


class FactSet(_Change):
    """A world fact's value (EV-1, ``rules/consequences.py``): what a decision, an ending or an outcome left
    behind. ``known``: the hero saw it happen."""

    type: Literal["fact_set"] = "fact_set"
    fact_id: str = Field(min_length=1)
    value: str | int | bool
    source: str = ""
    known: bool = True
    told: str = ""  # the author's line for it, which "What has changed" shows while the hero knows it
    because: str = ""  # its cause, for the hero's own journal (delayed-consequences.md, section 3)
    order: int | None = None  # only a landing gives one, its deed's; else the reducer takes the next


class FactClaimed(_Change):
    """A write of the value a fact holds already (delayed-consequences.md, section 3): a newer deed about it, which
    changes nothing in the world. It may teach the hero (``known``), and gives ``told`` and ``because`` to a fact
    that has no line. ``rules/later.py`` makes it."""

    type: Literal["fact_claimed"] = "fact_claimed"
    fact_id: str = Field(min_length=1)
    value: str | int | bool
    source: str = ""
    known: bool = False
    told: str = ""
    because: str = ""
    order: int | None = None


class LaterFactSet(_Change):
    """A fact that comes on a later day (delayed-consequences.md): the row waits in ``later_facts`` until ``due``,
    with the order of the deed that wrote it, which the reducer gives. ``told_at``: ``"hero"``, or the places it is
    told at; nothing for a ``silent`` row. An id is made once in a campaign. The game master's row has none here: the
    reducer names it by its order (section 6)."""

    type: Literal["later_fact_set"] = "later_fact_set"
    row_id: str = ""
    source: str = Field(min_length=1)
    fact_id: str = Field(min_length=1)
    value: str | int | bool
    due: int = Field(ge=0)
    told: str = ""
    because: str = ""
    told_at: Literal["hero"] | list[str] = Field(default_factory=list)
    silent: bool = False
    unless: dict[str, Any] = Field(default_factory=dict)
    needs_alive: str = ""


class LaterFactSettled(_Change):
    """A waiting fact's day came: it ``landed``, only ``claimed`` a value that held, or was ``dropped``, and why."""

    type: Literal["later_fact_settled"] = "later_fact_settled"
    row_id: str = Field(min_length=1)
    outcome: Literal["landed", "claimed", "dropped"]
    reason: str = ""
    day: int = Field(default=0, ge=0)


class DeedCounted(_Change):
    """A deed of the hero's counted for a consequence the world's author hung on it (delayed-consequences.md, 5):
    ``source`` is that entry's address (``deed:<id>``), which counts once in a campaign; ``npc_id`` whom it was done to."""

    type: Literal["deed_counted"] = "deed_counted"
    source: str = Field(min_length=1)
    deed: str = Field(min_length=1)
    npc_id: str = ""


class FactLearned(_Change):
    """The hero comes to know a fact, by seeing it or being told. ``word_id``: the word that told it, which teaches
    what it tells and no more; without one they learn what is so."""

    type: Literal["fact_learned"] = "fact_learned"
    fact_id: str = Field(min_length=1)
    source: str = ""
    word_id: str = ""


class StandingChanged(_Change):
    """A group's standing with the hero moved, from -100 to 100."""

    type: Literal["standing_changed"] = "standing_changed"
    group_id: str = Field(min_length=1)
    delta: int
    source: str = ""


class QuestOffered(_Change):
    """A quest put to the hero by someone; it names who offered it. A quest the log does not have yet (a side quest
    a pressure raised, quests.md) comes with its row."""

    type: Literal["quest_offered"] = "quest_offered"
    quest_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    quest: dict[str, Any] = Field(default_factory=dict)
    # An author's story is paid at the hero's level when it is offered (director-quests.md); not private.
    reward: dict[str, Any] = Field(default_factory=dict)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it


class CombatStarted(_Change):
    """A fight begins, with each participant's health."""

    type: Literal["combat_started"] = "combat_started"
    harms = True
    combat_id: str = ""
    participants: dict[str, int] = Field(default_factory=dict)

    def harmed(self) -> list[str]:
        return sorted(str(actor) for actor in self.participants)


class CombatantHpChanged(_Change):
    type: Literal["combatant_hp_changed"] = "combatant_hp_changed"
    harms = True
    actor_id: str = Field(min_length=1)
    delta: int

    def harmed(self) -> list[str]:
        return [self.actor_id]


class DirectionTracked(_Change):
    """The game master's bookkeeping (EV-0): the turn of the last meaningful event; and, for one of its own events,
    the day it is counted against (``day``) and the scene a complication was had in (``scene_left``: the hero left it,
    and what was counted for it goes). And the story's pace
    (``direction.pace_tracked``): the run of turns in which play stood still, and the last peak's turn and kind; each
    of the three set replaces what is kept, and each left ``None`` keeps it."""

    type: Literal["direction_tracked"] = "direction_tracked"
    last_event_turn: int = Field(ge=0)
    day: int | None = Field(default=None, ge=0)
    complication_scene: str = ""
    scene_left: bool = False
    idle_run: int | None = Field(default=None, ge=0)
    last_peak_turn: int | None = Field(default=None, ge=0)
    last_peak_kind: Literal["fight", "quest", "story"] | None = None


class PreferenceNoted(_Change):
    """A wish of the player's for the story (EV-0's panel): its kind and value; the latest of a kind stands."""

    type: Literal["preference_noted"] = "preference_noted"
    kind: Literal["pace", "danger", "tone", "focus"]
    value: str = Field(min_length=1, max_length=120)


class DirectionGiven(_Change):
    """A direction the player gave the game master, in their own words (game-master-directions.md): it stands until
    the game master fulfils it or the player withdraws it."""

    type: Literal["direction_given"] = "direction_given"
    direction_id: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1)
    turn: int = Field(ge=0)


class DirectionWithdrawn(_Change):
    """A standing direction the player took back."""

    type: Literal["direction_withdrawn"] = "direction_withdrawn"
    direction_id: str = Field(min_length=1, max_length=80)


class DirectionAnswered(_Change):
    """What came of a direction when the game master's proposals folded in: ``taken_up`` (it still stands),
    ``done`` (fulfilled: it no longer stands), or ``could_not`` with the reason (it still stands)."""

    type: Literal["direction_answered"] = "direction_answered"
    direction_id: str = Field(min_length=1, max_length=80)
    status: Literal["taken_up", "done", "could_not"]
    turn: int = Field(ge=0)
    reason: str = Field(default="", max_length=300)


class SettingsChanged(_Change):
    """The campaign's settings the player changed (settings.md, ``rules/settings.py``): each one's new value; the
    others stand."""

    type: Literal["settings_changed"] = "settings_changed"
    settings: dict[str, str] = Field(min_length=1)


class BeatAdvanced(_Change):
    """A person takes the next step toward a goal (EV-4, ``rules/routines.py``): the beat reached, and, when it moves
    them, where they keep to now (``location_id`` empty and ``gone``: they have left)."""

    type: Literal["beat_advanced"] = "beat_advanced"
    person_id: str = Field(min_length=1)
    goal_id: str = Field(min_length=1)
    beat: str = Field(min_length=1)
    location_id: str = ""
    activity: str = ""
    gone: bool = False
    source: str = ""
    at_minute: int | None = Field(default=None, ge=0)  # when it happened (the day it was rolled for); else now


class RumourSpread(_Change):
    """Word the people of a place come to know and will tell (EV-4, ``rules/rumours.py``). ``text_id`` names its
    authored line (a beat's rumour); ``text`` holds one no author wrote (the game master's). Before version 51 only:
    word replaced rumours (``WordMade``); kept so older turns' stored changes still read."""

    type: Literal["rumour_spread"] = "rumour_spread"
    rumour_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    text_id: str = ""
    text: str = Field(default="", max_length=600)
    source: str = ""


class RumourHeard(_Change):
    """The hero is told a rumour (EV-4): by someone of its place, or for a price. Before version 51 only: word
    replaced rumours (``WordHeard``); kept so older turns' stored changes still read."""

    type: Literal["rumour_heard"] = "rumour_heard"
    rumour_id: str = Field(min_length=1)
    source: str = ""


class WordMade(_Change):
    """Something that happened and is talked about (news-and-reputation.md, section 3; ``rules/word/records.py``,
    the one maker): ``word`` is the whole record, never changed after (its ``transmissions`` the occasions it was
    told, none for a record). ``held``: an offence's word waiting on crime's answer (section 9); ``due``: releases
    scheduled for later days (section 3)."""

    type: Literal["word_made"] = "word_made"
    word: dict[str, Any]
    held: dict[str, Any] = Field(default_factory=dict)
    due: list[dict[str, Any]] = Field(default_factory=list)


class WordTransmitted(_Change):
    """An occasion on which a word enters circulation at a settlement (section 4): found, identified, carried,
    claimed, boasted, crier, denied, retold, exposed, or a release. ``released`` names the ``held`` or ``due`` entry it
    carries out, then cleared."""

    type: Literal["word_transmitted"] = "word_transmitted"
    word_id: str = Field(min_length=1)
    transmission: dict[str, Any]
    released: Literal["", "held", "due"] = ""


class WordHushed(_Change):
    """An offence's held word struck (section 9): no report is due, so it reaches nowhere and stays a record."""

    type: Literal["word_hushed"] = "word_hushed"
    word_id: str = Field(min_length=1)


class WordHeard(_Change):
    """The hero hears a better telling of a word (section 6): its band, whether it named the actor, where, when and
    how; ``line`` is what they heard, for the journal. ``own_deed``: they learned what it tells by doing it again."""

    type: Literal["word_heard"] = "word_heard"
    word_id: str = Field(min_length=1)
    band: Literal["here", "near", "far", "distant"]
    named: bool = False
    day: int = Field(default=0, ge=0)
    settlement: str = ""
    how: Literal["asked", "paid", "there", "overheard", "messenger", "traveller", "own_deed", "power"] = "asked"
    line: str = Field(default="", max_length=600)


class LieExposed(_Change):
    """A lie (or a denial, ``deny:<word>``) found out in a settlement on its own evidence (section 7)."""

    type: Literal["lie_exposed"] = "lie_exposed"
    lie_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)
    at_once: bool = False  # a denial that failed as it was told, not one found out later (conduct-and-character.md, 3)


class BoastTried(_Change):
    """A boast tried in a settlement, passed or failed: once per word and settlement (section 9)."""

    type: Literal["boast_tried"] = "boast_tried"
    word_id: str = Field(min_length=1)
    settlement: str = Field(min_length=1)


class ChallengerMet(_Change):
    """A famous hero's challenger met on the road (section 7, Q-418): its day, so another comes at most a season on."""

    type: Literal["challenger_met"] = "challenger_met"
    day: int = Field(default=0, ge=0)


class WordCaravansRead(_Change):
    """Word's reading of the caravans (living-world.md, section 3): the day read through, the cargoes taken at their
    departures (``{caravan: {origin, destination, departed, words}}``) and the cargoes cleared (told, home, lost or
    gone). The brought word it tells is ``WordTransmitted``."""

    type: Literal["word_caravans_read"] = "word_caravans_read"
    through: int = Field(default=0, ge=0)
    taken: dict[str, dict[str, Any]] = Field(default_factory=dict)
    cleared: list[str] = Field(default_factory=list)


class WordDropped(_Change):
    """The world's old word dropped (section 13, Q-425)."""

    type: Literal["word_dropped"] = "word_dropped"
    word_ids: list[str] = Field(default_factory=list)


class InventionAdded(_Change):
    """Something the game master invented, played from now on (evolution roadmap EV-0, part 2; ``rules/inventions.py``):
    a person, place, item, creature or quest, its lore ``row`` in the world model's shape and its ``play`` data, kept
    in the campaign's lore layer with its ``provenance`` (the campaign, the turn, the game master's reason)."""

    type: Literal["invention_added"] = "invention_added"
    entry_id: str = Field(min_length=1)
    family: Literal["person", "place", "item", "creature", "quest"]
    name: str = Field(min_length=1, max_length=120)
    row: dict[str, Any] = Field(default_factory=dict)
    play: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


class ItemImproved(_Change):
    """A carried piece of gear improved by one tier (evolution roadmap EV-5, the trade rule's ``upgrade``): one is
    taken from the stack ``item_id`` and made again as a new instance (``new_item_id``, its snapshot ``gear``), worn
    where the piece was worn; the rest of the stack stays as it was (gear-and-items.md section 3)."""

    type: Literal["item_improved"] = "item_improved"
    item_id: str = Field(min_length=1)
    tier: int = Field(ge=1, le=5)
    new_item_id: str = Field(min_length=1)
    gear: dict[str, Any] = Field(default_factory=dict)


class AreaDetailed(_Change):
    """An entry of a larger area filled in as the hero approaches it (evolution roadmap EV-10): its id (an invention
    beside it, ``InventionAdded``), its kind, and for a rumour or a piece of lore its line."""

    type: Literal["area_detailed"] = "area_detailed"
    area_id: str = Field(min_length=1)
    entry_id: str = Field(min_length=1)
    kind: Literal["place", "site", "person", "creature", "item", "service", "quest", "rumour", "lore"]
    told: str = Field(default="", max_length=600)


class SiteFound(_Change):
    """A hidden place found (EV-10, ``rules/exploration.py``; finds-and-old-stories.md, 4.4): it joins the
    world's places and roads, and the hero can go. ``found_after``: how many places the hero had raised by then, so a map
    lays it after those and before the next; its place's row keeps it, as the mark of one that was found."""

    type: Literal["site_found"] = "site_found"
    location_id: str = Field(min_length=1)
    told: str = ""
    found_after: int = Field(default=0, ge=0)


class RoomCleared(_Change):
    """A room of a site whose encounter is beaten or whose loot is taken (EV-10)."""

    type: Literal["room_cleared"] = "room_cleared"
    site_id: str = Field(min_length=1)
    room_id: str = Field(min_length=1)
    how: Literal["beaten", "looted", "passed"] = "beaten"  # passed: the room's hazard met


class PlaceRead(_Change):
    """What a power read of a place (``rules/powers/finding.py``; powers.md, section 6), for the day: that it was read
    for hidden things, the room whose danger surprises no one now, the creature whose fresh tracks help the next hunt
    here (``followed``: a hunt used them)."""

    type: Literal["place_read"] = "place_read"
    place_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    hidden: bool = False
    danger: str = ""
    tracks: str = ""
    followed: bool = False


class PersonRead(_Change):
    """What a power read of a person, in this talk: what they openly want, a help to the next try with them; ``used``:
    that try was made."""

    type: Literal["person_read"] = "person_read"
    npc_id: str = Field(min_length=1)
    place_id: str = ""
    day: int = Field(default=0, ge=0)
    used: bool = False


class PhaseEntered(_Change):
    """A boss's fight enters its next phase (EV-2): it fights harder, calls an ally, or lays its weakness bare."""

    type: Literal["phase_entered"] = "phase_entered"
    actor_id: str = Field(min_length=1)
    phase: int = Field(ge=1)
    told: str = ""


class GuardSet(_Change):
    """One of the party guards another (EV-2): the blows aimed at the one guarded fall on the guard."""

    type: Literal["guard_set"] = "guard_set"
    guard_id: str = Field(min_length=1)
    guarded_id: str = Field(min_length=1)


class CombatEnded(_Change):
    type: Literal["combat_ended"] = "combat_ended"
    outcome: Literal["victory", "defeat", "fled", "ended"] = "ended"


class CombatAdvanced(_Change):
    """The fight as a turn of it leaves it: who stands at what health, the initiative order and whose turn it is,
    the round, and the log of blows. The combat section is the fight rule's own (``rules/combat/fight.py``)."""

    type: Literal["combat_advanced"] = "combat_advanced"
    harms = True
    combat_state: dict[str, Any] = Field(default_factory=dict)

    def harmed(self) -> list[str]:
        participants = self.combat_state.get("participants")
        return sorted({str(row.get("npc_id")) for row in (participants or {}).values()
                       if isinstance(row, dict) and row.get("npc_id") and row.get("kind") in ("person", None)})


MemoryKind = Literal["confided", "promised", "lied", "asked", "did", "saw", "heard"]  # heard: kin's news (family.md, 5)
MemoryStatus = Literal["", "open", "kept", "broken", "void"]  # void: it came to nothing, and nobody broke it


class MemoryNoted(_Change):
    """Something one of the world's people remembers of the hero (docs/rpg/design/memory.md): it replaces the memory
    they keep of the same kind, subject and event, and their list is then cut to ``keep`` (the campaign's memories
    per person, as the rule read it), least important first and, between equals, oldest first."""

    type: Literal["memory_noted"] = "memory_noted"
    npc_id: str = Field(min_length=1)
    memory_id: str = Field(min_length=1, max_length=200)
    day: int = Field(default=0, ge=0)
    kind: MemoryKind
    subject: str = Field(min_length=1, max_length=200)  # a topic id of theirs, or "hero"
    event: str = ""  # what they saw (``saw`` only): its own memory beside others of the same subject
    text: str = Field(min_length=1, max_length=160)
    importance: int = Field(default=2, ge=1, le=5)
    status: MemoryStatus = ""  # a promise's: open, kept or broken
    keep: int = Field(default=50, ge=1)
    # A fight won that crime charged as the hero's assault (ambient-talk.md, 3): never told in company. Kept on the row
    # only when set, so no stored memory is reshaped.
    assault: bool = False
    # Of a guise, not of the hero (stealth-and-intrigue.md, 7): its look and the name they were given; ``knew``: they
    # knew who it was, and keep it to themself. Never sent, and kept on the row only when set.
    guise: dict[str, str] = Field(default_factory=dict)
    knew: bool = False


class LocalMapEntered(_Change):
    """The local map the hero now stands on (its instance, "" where the place has none): the play screen's grid."""

    type: Literal["local_map_entered"] = "local_map_entered"
    map_instance_id: str = ""


class JournalWritten(_Change):
    """The turn in the player's journal and on the campaign calendar, as the journal keeper left them."""

    type: Literal["journal_written"] = "journal_written"
    calendar: dict[str, Any] = Field(default_factory=dict)
    journal: dict[str, Any] = Field(default_factory=dict)

    def reported(self) -> "JournalWritten":
        """As the turn's outcome tells it: without who was there and who noticed what (``shown_journal``)."""
        return self.model_copy(update={"journal": shown_journal(self.journal)})

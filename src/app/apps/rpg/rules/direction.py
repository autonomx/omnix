"""The game master's bounds (evolution roadmap EV-0, part 1). Pure.

The game master directs the campaign from a job after a turn commits; what it proposes reaches the campaign only
through the proposal record (EV-11), folded in by the rule that owns each kind. This rule keeps what bounds it:

- **meaningful events**: a fact set; a quest offered, advanced or ended; a fight started; a goal's beat advanced; a
  person arriving or leaving where the hero is; an item or coin gained beyond a purchase. The campaign keeps the turn
  of the last one (``DirectionTracked``);
- **the pace** (takes-inspector-pacing-settings.md, part 3): each of the hero's turns is meaningful, busy, idle or
  neither (``rules/mechanics.py``), and a run of idle turns, not of unremarkable ones, is a stall that asks the game master to
  move the story. After a peak (a fight or a quest over, a story ended) there is a **breath**: for ``BREATH_TURNS``
  turns no complication, encounter or force move of the game master's, unless the player asked for it since;
- **daily limits**: at most ``EVENTS_PER_DAY`` of its events a day (the world's activity setting moves it,
  ``rules/settings.py``), and ``COMPLICATIONS_PER_SCENE`` complication a scene: one visit to a place, on one day;
- **protected people**: no companion, giver of an open quest, or person an open quest's step needs fails, leaves or
  dies without the hero (questions 6 and 11);
- **the player's wishes** (``note_preference``): how they want the story to go, from a closed set. The game master
  reads them when it directs; they never bind a rule;
- **the player's directions** (``give_direction``, docs/rpg/design/game-master-directions.md): what they want next,
  in their own words, as many and as long as they like (Q-1129). Each stands until the game master fulfils it or the
  player withdraws it (Q-50). The game master answers one only through the proposals it already makes, each checked
  as ever; an event that answers one not yet taken up is not held to the day's limit or the scene's (Q-49, Q-1128).
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.kinship import minors  # re-exported: the set itself (family.md, section 4)
from app.apps.rpg.foundation.state.changes import (
    ArcEnded,
    ClueFound,
    CombatEnded,
    CombatStarted,
    CombatAdvanced,
    DirectionAnswered,
    DirectionGiven,
    DirectionTracked,
    DirectionWithdrawn,
    EndingShut,
    FactLearned,
    FactSet,
    ItemAdded,
    LayerSettled,
    LocationChanged,
    PreferenceNoted,
    PresenceChanged,
    PurseChanged,
    QuestionAnswered,
    QuestionOpened,
    QuestOffered,
    QuestStatusChanged,
    QuestStepCompleted,
    StateChange,
)
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.rules.later import changed_by
from app.apps.rpg.rules.mechanics import MECHANICS
from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.rules.settings import events_per_day, settings

EVENTS_PER_DAY = 3
COMPLICATIONS_PER_SCENE = 1
# Idle turns in a row after which, and at each further multiple of which, the game master is asked to move the story,
# by the world's activity (``rules/settings.py``).
IDLE_TURNS = {"quiet": 10, "standard": 6, "busy": 4}
BREATH_TURNS = 3  # the turns after a peak that its breath covers
BREATH = "the hero has just come through something"
SCENE_FULL = "this scene already had its complication"
DAY_FULL = "the day's limit"  # how a refusal for it begins
# Why a limit held back what answers a player's direction, in the panel's words (game-master-directions.md). Only a
# limit is told: any other refusal could give away what the game master planned (Q-54).
_HELD_BACK = ((SCENE_FULL, "this place has had its one complication for now"),
              (BREATH, "the hero has just come through something, and the story is giving them a few turns' breath"),
              (DAY_FULL, "the game master has used up its events for this day of the story"))
MINUTES_PER_DAY = 24 * 60
# The wishes a player may note, and the values each takes; a person or a thread names an entry (``entry:<id>``).
# ``usual`` takes a wish back: the story goes as the game master would have it (the panel's "as usual").
USUAL = "usual"
WISHES: dict[str, tuple[str, ...]] = {
    "pace": ("slower", USUAL, "faster"), "danger": ("less", USUAL, "more"), "tone": ("lighter", USUAL, "darker", "stranger"),
    "focus": ("entry",),
}


def direction(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.direction_of(simulation))


def _beat(change: StateChange) -> bool:
    return change.type == "beat_advanced"  # EV-4's goal beats


def meaningful(applied: Iterable[StateChange], *, before_present: Iterable[str] = (),
               facts: Mapping[str, Any] | None = None) -> bool:
    """Whether a turn's changes hold a meaningful event (EV-0's stall). A fact is one when it changed something from
    ``facts``, those before the turn, and is no landing the hero doesn't hear of (delayed-consequences.md, 3)."""
    applied = list(applied)
    present_before = set(before_present)
    picture = {fact: dict(_d(row)) for fact, row in _d(facts).items()}
    heard = {change.fact_id for change in applied if isinstance(change, FactLearned)}
    for change in applied:
        if isinstance(change, FactSet) and changed_by(change, picture) and (
                change.order is None or change.known or change.fact_id in heard):
            return True
        if isinstance(change, (QuestOffered, QuestStepCompleted, CombatStarted, ClueFound, QuestionOpened,
                               QuestionAnswered, LayerSettled, EndingShut)) or _beat(change):
            return True
        if isinstance(change, QuestStatusChanged) and change.status in {"active", "completed", "failed"} and not change.by_log:
            return True
        if isinstance(change, CombatAdvanced) and change.combat_state.get("round") == 1 \
                and change.combat_state.get("active") is True:
            return True
        if isinstance(change, PresenceChanged) and present_before and set(change.present_npc_ids) != present_before:
            return True
        if isinstance(change, ItemAdded) and "bought" not in _s(change.fields.get("source")):
            return True
        if isinstance(change, PurseChanged) and change.delta_copper > 0 and not change.reason.startswith("sold"):
            return True
    return False


def _day(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation) // MINUTES_PER_DAY


def tracked(simulation: Mapping[str, Any], applied: Iterable[StateChange], turn_count: int,
            facts: Mapping[str, Any] | None = None) -> list[StateChange]:
    """The turn of the last meaningful event, kept when this turn holds one."""
    present = _d(_sections.present_npc_state_of(simulation)).get("present_npc_ids") or ()
    if not meaningful(applied, before_present=present, facts=facts):
        return []
    return [DirectionTracked(last_event_turn=int(turn_count))]


def peak(applied: Iterable[StateChange]) -> str:
    """The last peak among a turn's changes, by kind ("" for none): a fight over, however it ended; a quest completed
    or failed, not set so by the player's log; a story thread ended. A quest's step or a thread's stage is none."""
    found = ""
    for change in applied:
        if isinstance(change, CombatEnded):
            found = "fight"
        elif isinstance(change, QuestStatusChanged) and change.status in {"completed", "failed"} and not change.by_log:
            found = "quest"
        elif isinstance(change, ArcEnded):
            found = "story"
    return found


def pace_tracked(simulation: Mapping[str, Any], *, turn_count: int, mechanic: str, refused: bool,
                 applied: Iterable[StateChange], open_turn: bool = False,
                 facts: Mapping[str, Any] | None = None) -> list[StateChange]:
    """What one of the hero's turns did to the story's pace, refused, asked back and housekeeping turns too: its
    meaningful event (``tracked``), the run of idle turns it adds to, ends or leaves, its peak, and the scene it left,
    whose complication no longer counts (Q-1128). Nothing when it changes none of them. ``turn_count`` is the turns played (``played_turns``). A command in a fight that leaves the
    hero's turn open (``open_turn``) leaves the run as it is (action-points.md, 7). ``facts``: those before the turn."""
    applied = list(applied)
    held = direction(simulation)
    event = bool(tracked(simulation, applied, turn_count, facts))
    kind = peak(applied)
    activity = "open" if open_turn else "idle" if refused else MECHANICS[mechanic].pace if mechanic in MECHANICS else "busy"
    run = int(held.get("idle_run") or 0)
    after = 0 if event or activity == "busy" else run + 1 if activity == "idle" else run
    left = bool(held.get("complications")) and any(isinstance(change, LocationChanged) for change in applied)
    if not event and not kind and after == run and not left:
        return []
    return [DirectionTracked(last_event_turn=int(turn_count if event else held.get("last_event_turn") or 0),
                             idle_run=after if after != run else None,
                             last_peak_turn=int(turn_count) if kind else None,
                             last_peak_kind=kind or None, scene_left=left)]  # type: ignore[arg-type]


def idle_turns(simulation: Mapping[str, Any]) -> int:
    """How long a run of idle turns is a stall, by the world's activity."""
    return IDLE_TURNS.get(settings(simulation)["world_activity"], IDLE_TURNS["standard"])


def breathing(simulation: Mapping[str, Any], turn: int) -> bool:
    """Whether ``turn`` (the one a proposal folds in on) is in the breath after a peak: one of the ``BREATH_TURNS``
    turns that follow the peak's own."""
    last = direction(simulation).get("last_peak_turn")
    return last is not None and 0 < int(turn) - int(last) <= BREATH_TURNS


def wished_since_peak(simulation: Mapping[str, Any], direction_id: Any) -> bool:
    """A direction not yet taken up that the player gave after the last peak: what answers it is asked for, so the
    breath does not hold it. An older one is no leave to break the breath."""
    if not awaits(simulation, direction_id):
        return False
    given = next(row for row in standing(simulation) if _s(row.get("id")) == _s(direction_id)).get("given_turn")
    return int(given or 0) > int(direction(simulation).get("last_peak_turn") or 0)


def pacing(document: Mapping[str, Any], reason: str) -> dict[str, Any]:
    """Where the story stands, as the direction call is told it: why it is asked, how long play has stood still, the
    last peak and its breath, and what the moment leans to (``wants``: pressure on the quests the hero has ``on``, or
    an opportunity when they have none)."""
    simulation = _d(_sections.simulation_state_of(document))
    held, turns = direction(simulation), _sections.played_turns_of(document)
    last = held.get("last_peak_turn")
    active = [_s(row.get("quest_id") or row.get("id"))
              for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
              if _s(row.get("status")) == "active" and row.get("archived") is not True]
    return {"reason": reason, "idle_run": int(held.get("idle_run") or 0),
            "turns_without_event": stall(simulation, turns),
            "since_peak": None if last is None else max(0, int(turns) - int(last)),
            "last_peak": _s(held.get("last_peak_kind")) or None, "breath": breathing(simulation, int(turns) + 1),
            "wants": "pressure" if active else "opportunity", "on": active}


def stall(simulation: Mapping[str, Any], turn_count: int) -> int:
    """The hero's turns since the last meaningful event."""
    return max(0, int(turn_count) - int(direction(simulation).get("last_event_turn") or 0))


def events_today(simulation: Mapping[str, Any]) -> int:
    held = _d(direction(simulation).get("events"))
    return int(held.get(str(_day(simulation))) or 0)


def events_left(simulation: Mapping[str, Any]) -> int:
    """How many of the game master's own events the day still has room for, beside the place a story keeps."""
    return max(0, events_per_day(simulation) - events_today(simulation) - _kept_for_a_story(simulation))


def _kept_for_a_story(simulation: Mapping[str, Any]) -> int:
    """The place the day keeps for a story: one is being written, or a companion's own waits to be. The game master's
    other events would fill a day of travel in its first hours, and nobody's own story would ever begin."""
    from app.apps.rpg.rules.party.stories import awaiting
    from app.apps.rpg.rules.quest.story import pending_lead

    return 1 if pending_lead(simulation) is not None or awaiting(simulation) else 0


def allows(simulation: Mapping[str, Any], kind: str, *, scene: str = "", answering: str = "",
           turn: int | None = None) -> str:
    """Why a game master's event cannot happen now ("" when it can): the day's limit, a scene's complication, or the
    breath after a peak, which holds back a complication and an encounter folded in on ``turn`` (they must say it).
    An event ``answering`` a direction of the player's not yet taken up is not held to the day's limit (Q-49) or the
    scene's (Q-1128), nor to a breath that began before the player gave it."""
    if kind in _HELD_BY_BREATH:
        if turn is None:
            raise ValueError(f"a {kind} is folded in on a turn: allows needs it for the breath after a peak")
        if breathing(simulation, turn) and not wished_since_peak(simulation, answering):
            return BREATH
    if awaits(simulation, answering):
        return ""
    limit = events_per_day(simulation)
    if events_today(simulation) + (0 if kind == "story" else _kept_for_a_story(simulation)) >= limit:
        return f"{DAY_FULL} of {limit} of the game master's events is reached"
    if kind == "complication" and scene:
        done = _d(direction(simulation).get("complications"))
        if int(done.get(_scene_key(simulation, scene)) or 0) >= COMPLICATIONS_PER_SCENE:
            return SCENE_FULL
    return ""


def _scene_key(simulation: Mapping[str, Any], scene: str) -> str:
    """What a scene's complication is counted under: the place and the day. The count goes when the hero leaves
    (``pace_tracked``), so a new visit or a new day is a new scene (Q-1128)."""
    return f"{scene}@{_day(simulation)}"


_HELD_BY_BREATH = frozenset({"complication", "encounter"})


def counted(simulation: Mapping[str, Any], kind: str, *, scene: str = "", answering: str = "") -> DirectionTracked:
    """A game master's event, counted against the day's limit (and a complication against its scene's); one
    ``answering`` a direction not yet taken up is counted against neither (Q-49, Q-1128)."""
    last = int(direction(simulation).get("last_event_turn") or 0)
    if awaits(simulation, answering):
        return DirectionTracked(last_event_turn=last)
    return DirectionTracked(last_event_turn=last, day=_day(simulation),
                            complication_scene=_scene_key(simulation, scene) if kind == "complication" and scene else "")


_TAKEN_UP = frozenset({"active", "inactive", "awaiting_chapter", "held"})


def protected(simulation: Mapping[str, Any], *, offers: bool = True) -> set[str]:
    """The people the game master may not take from the hero: companions, givers of open quests, and anyone an open
    quest's step needs. With ``offers`` false a quest still on offer protects no one: a story may start with its giver
    (a lead, ``rules/quest/leads.py``; owner decision 2026-12-06), though the game master still may not move them."""
    from app.apps.rpg.rules.routines import companions

    statuses = (_TAKEN_UP | {"available"}) if offers else _TAKEN_UP
    found = set(companions(simulation))
    for quest in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests"))):
        # A player's held director quest is taken already (director-quests.md): its people are kept too.
        taken = _s(quest.get("director")) == "player" and _s(quest.get("status")) == "held"
        if _s(quest.get("status")) not in statuses and not taken:
            continue
        found |= needed_by(quest)
    found |= minors(simulation)  # every child and youth (family.md, section 4, Q-387)
    return {npc for npc in found if npc and npc != "anyone"}


def needed_by(quest: Mapping[str, Any]) -> set[str]:
    """The people a quest needs itself: its giver, and whom a step of it has the hero talk to, bring or give to."""
    from app.apps.rpg.rules.quest.director import people_needed
    from app.apps.rpg.rules.quest.progress import step_ways

    found = {_s(quest.get("giver_id") or quest.get("offered_by"))}
    found.update(people_needed(quest))  # a director quest's chapters to come
    for step in map(_d, _l(quest.get("steps"))):
        for way, _ in step_ways(step):
            found.update(_s(condition.get("talk") or condition.get("companion") or condition.get("regard")
                            or condition.get("freed")
                            or ((condition.get("give") or condition.get("guise")) and condition.get("target")))
                         for condition in way)
    return {npc for npc in found if npc and npc != "anyone"}


class Noted(RuleOutcome):
    """What the player's word on where the story goes did."""


def note_preference(simulation: Mapping[str, Any], kind: str, value: str) -> Noted:
    """The player's wish for the story, noted (``PreferenceNoted``): no time passes, nothing else changes."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    allowed = WISHES.get(kind)
    if allowed is None:
        return Noted(lines=["That is no wish the game master keeps."], refused=True)
    if kind == "focus":
        if value.removeprefix("entry:") not in known_entries(simulation):
            return Noted(lines=["The game master can follow only someone or something you know of."], refused=True)
    elif value not in allowed:
        return Noted(lines=[f"Say {' or '.join(allowed)} for {kind}."], refused=True)
    said = {"pace": f"The story will move {value}.", "danger": f"The road will hold {value} danger.",
            "tone": f"The story will turn {value}.", "focus": "The game master will keep that in sight."}[kind]
    if value == USUAL:
        said = f"The game master will set the {kind} as it sees fit."
    return Noted([PreferenceNoted(kind=kind, value=value)], [f"Noted: {said}"])  # type: ignore[arg-type]


def wishes(simulation: Mapping[str, Any]) -> dict[str, str]:
    """The player's wishes, the latest of each kind; one taken back (``usual``) is no wish."""
    held = {_s(_d(row).get("kind")): _s(_d(row).get("value")) for row in _l(direction(simulation).get("wishes"))}
    return {kind: value for kind, value in held.items() if value != USUAL}


_STANDING = frozenset({"waiting", "taken_up", "could_not"})


def directions(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The directions kept: each ``{id, text, given_turn, status, taken_turn, reason}``, oldest first."""
    return [_d(row) for row in _l(direction(simulation).get("directions"))]


def standing(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The directions still standing: not fulfilled, not withdrawn."""
    return [row for row in directions(simulation) if _s(row.get("status")) in _STANDING]


def stands(simulation: Mapping[str, Any], direction_id: Any) -> bool:
    return bool(direction_id) and any(_s(row.get("id")) == _s(direction_id) for row in standing(simulation))


def awaits(simulation: Mapping[str, Any], direction_id: Any) -> bool:
    """A direction standing and not yet taken up (waiting, or not answered yet): the events answering it are free of
    the day's limit (Q-49) until one of them folds in. Once taken up, a direction that keeps standing (an ongoing
    wish) is answered by events the day counts, so a standing direction never lifts the limit for good."""
    return bool(direction_id) and any(_s(row.get("id")) == _s(direction_id) and _s(row.get("status")) != "taken_up"
                                      for row in standing(simulation))


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


_DIRECTION_SHOWN = ("id", "text", "given_turn", "status", "taken_turn", "reason")


def panel_view(document: Mapping[str, Any]) -> dict[str, Any]:
    """What the Game Master panel shows of a campaign's direction: the player's standing wishes, and their directions
    newest first, each with where it stands (game-master-directions.md)."""
    simulation = _d(_sections.simulation_state_of(document))
    return {"wishes": wishes(simulation),
            "directions": [{key: row[key] for key in _DIRECTION_SHOWN if key in row}
                           for row in reversed(directions(simulation))]}


def give_direction(simulation: Mapping[str, Any], text: str, *, turn: int) -> Noted:
    """A direction for the game master, in the player's words (``DirectionGiven``): no time passes. Refused when it
    is empty; how many stand and how long one is are the player's to choose (Q-1129)."""
    said = " ".join(_s(text).split())
    if not said:
        return Noted(lines=["Tell the game master what you would like to happen."], refused=True)
    numbers = [_s(row.get("id")).removeprefix("direction:").split(":")[0] for row in directions(simulation)]
    number = 1 + max((int(value) for value in numbers if value.isdigit()), default=0)  # in sequence, never a clock
    # The words in the id too: a rewind numbers again from the list it restores, and a proposal answering the
    # direction undone must not be taken for one answering a different direction given in its place. The same words
    # given again are the same wish, and keep its id.
    return Noted([DirectionGiven(direction_id=f"direction:{number}:{_digest(said)}", text=said, turn=int(turn))],
                 # The words stay out of the turn's lines, which the journal keeps and later prompts read.
                 ["Noted for the game master."])


def withdraw_direction(simulation: Mapping[str, Any], direction_id: str) -> Noted:
    """A standing direction taken back (``DirectionWithdrawn``): no time passes."""
    if not stands(simulation, direction_id):
        return Noted(lines=["That direction no longer stands."], refused=True)
    return Noted([DirectionWithdrawn(direction_id=_s(direction_id))], ["The game master will set that direction aside."])


def _held_back(refusals: Iterable[Any]) -> str:
    """The first limit among ``refusals``, as the player is told it ("" when none of them is a limit)."""
    return next((told for why in map(_s, refusals) for begins, told in _HELD_BACK if why.startswith(begins)), "")


def fold_direction(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """What came of a direction, after the game master's other proposals of the same call folded in (``gm_direction``,
    folded last; ``folded`` names the proposals this turn folded, ``refused`` says why the ones answering it were not):
    ``done`` or ``taken_up`` when one that answers it folded in, ``could_not`` when none did, with the game master's
    reason or the limit that held it back."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    direction_id = _s(payload.get("direction_id"))
    if not stands(simulation, direction_id):
        return refused("the direction no longer stands")
    held = next(row for row in standing(simulation) if _s(row.get("id")) == direction_id)
    if _s(payload.get("text")) and _s(payload.get("text")) != _s(held.get("text")):  # one given again after a rewind
        return refused("the direction it answers is no longer the one standing")
    # The turn folding it in, by the number the play screen shows: a load's own turn counts none (``uncounted``).
    turn = int(_sections.turn_count_of(document)) + (0 if payload.get("uncounted") is True else 1)
    answered_by = {_s(value) for value in _l(payload.get("answered_by"))}
    folded = {_s(value) for value in _l(payload.get("folded"))}
    if answered_by & folded:
        # Done only when a proposal said to fulfil it folded in: not when only another answering one did.
        status = "done" if {_s(value) for value in _l(payload.get("fulfilled_by"))} & folded else "taken_up"
        return Folded([DirectionAnswered(direction_id=direction_id, status=status, turn=turn)])  # type: ignore[arg-type]
    if _s(held.get("status")) == "taken_up":  # acted on already: a later call adding nothing does not undo that
        return refused("the direction is taken up already")
    reason = _s(payload.get("could_not"))[:300] or _held_back(_l(payload.get("refused"))) or (
        "what the game master planned for it could not happen" if answered_by else "nothing the game master may do now fits it")
    return Folded([DirectionAnswered(direction_id=direction_id, status="could_not", turn=turn, reason=reason)])


__all__ = ["BREATH", "BREATH_TURNS", "COMPLICATIONS_PER_SCENE", "minors", "EVENTS_PER_DAY", "IDLE_TURNS", "USUAL", "WISHES", "allows", "awaits", "breathing",
           "counted", "direction", "directions", "events_left", "events_today", "fold_direction", "give_direction", "idle_turns",
           "meaningful", "note_preference", "pace_tracked", "pacing", "panel_view", "peak", "protected", "stall", "standing", "stands", "tracked", "wishes",
           "withdraw_direction"]

"""The changes of a deep quest (docs/rpg/design/deep-quests.md): a quest as questions with layers under them."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change

# What became of a source: how a thing or a person that a question needed was put out of reach.
SourceAct = Literal["", "killed", "died", "left", "gave", "sold", "used", "destroyed", "taken", "forgot"]
Pays = Literal["full", "experience", "none", "half"]


class QuestionOpened(_Change):
    """A layer's question comes into the log (section 2). What the hero knows already counts at once."""

    type: Literal["question_opened"] = "question_opened"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    question: str = ""


class ClueFound(_Change):
    """A clue of an open question found: its line, who said it or where it was. ``gives``: the thing that was hidden
    and is a thing from now on, put where it was (``at``, a place's ground, with its spot) or in the hero's hands."""

    type: Literal["clue_found"] = "clue_found"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    clue_id: str = Field(min_length=1)
    line: str = ""
    said_by: str = ""
    from_id: str = ""
    gives: dict[str, Any] = Field(default_factory=dict)
    at: str = ""


class ClueLost(_Change):
    """Something a layer's clue or ending needed is out of reach for good: a person dead, a thing destroyed. Kept
    with whose act it was, for the line that tells it and the rule on who caused a loss (section 8). Never told to
    the player when they hadn't found it."""

    type: Literal["clue_lost"] = "clue_lost"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    act: SourceAct = ""
    by_hero: bool = False
    name: str = ""  # what it was called, for the line that says whose act it was


class QuestionHeard(_Change):
    """Somebody knows the hero is asking a layer's question: they were asked it, or stood by. What whoever minds can
    come to hear. Kept for the inspector."""

    type: Literal["question_heard"] = "question_heard"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    npc_ids: tuple[str, ...] = Field(min_length=1)


PushAct = Literal["warn", "offer", "threaten", "away", "destroy"]


class PushedBack(_Change):
    """Who minds a question did something about it (deep-quests.md, section 2, People push back). ``takes`` is the
    spot taken down, with all that lay in it, or the thing gone; ``whom`` the person warned. Kept for the inspector:
    the hero reads of it when they come on its mark."""

    type: Literal["pushed_back"] = "pushed_back"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    move_id: str = Field(min_length=1)
    act: PushAct = "warn"
    takes: str = ""
    whom: str = ""


class MarkSeen(_Change):
    """The hero saw or heard the mark an act against their question left."""

    type: Literal["mark_seen"] = "mark_seen"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    move_id: str = ""
    line: str = ""


class OfferMoved(_Change):
    """Coin offered to the hero to leave a question alone, taken; or taken and the question asked on (``broken``)."""

    type: Literal["offer_moved"] = "offer_moved"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    move_id: str = ""
    state: Literal["taken", "broken"] = "taken"


class QuestionAnswered(_Change):
    """Every part of a layer's answer is shown by what the hero found; its loose end comes into the log."""

    type: Literal["question_answered"] = "question_answered"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    question: str = ""
    loose_end: str = ""


class QuestionLost(_Change):
    """Some part of the answer can't be shown any more; ``back``, what was missing came back."""

    type: Literal["question_lost"] = "question_lost"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    question: str = ""
    back: bool = False


class QuestionLetLie(_Change):
    """One question closed without an ending: by the hero, or by the world (``by_world``, its loose end gone too)."""

    type: Literal["question_let_lie"] = "question_let_lie"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    question: str = ""
    line: str = ""
    by_world: bool = False


class LooseEndTaken(_Change):
    """The hero took up what never added up under a layer; the next question opens, now or when it is written."""

    type: Literal["loose_end_taken"] = "loose_end_taken"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)


class LooseEndCold(_Change):
    """No layer can come of a loose end that was taken up: it stays a thing that never added up. ``by_world``: the
    world closed the way down, and it leaves the log."""

    type: Literal["loose_end_cold"] = "loose_end_cold"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    by_world: bool = False


class LayerAdded(_Change):
    """A written layer joins a quest's row, undisclosed until its question opens. Private: never reported."""

    type: Literal["layer_added"] = "layer_added"
    quest_id: str = Field(min_length=1)
    layer: dict[str, Any] = Field(default_factory=dict)


class LayerWriting(_Change):
    """How the writing of a quest's next layer stands (section 5): ``asked`` for on ``revision``, one ``drafted`` and
    waiting for its question, ``failed`` today, or a draft ``dropped`` because the world has moved on from it. Private:
    never reported."""

    type: Literal["layer_writing"] = "layer_writing"
    quest_id: str = Field(min_length=1)
    under: str = Field(min_length=1)  # the layer above
    state: Literal["asked", "drafted", "failed", "dropped"]
    day: int = Field(default=0, ge=0)
    revision: int = Field(default=0, ge=0)
    draft: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=600)


class SpotAdded(_Change):
    """Somewhere to search that a written layer adds to a place there already is. Private: never reported."""

    type: Literal["spot_added"] = "spot_added"
    location_id: str = Field(min_length=1)
    spot: dict[str, Any] = Field(default_factory=dict)


class LayerSettled(_Change):
    """The hero settled a layer by one of its endings; ``failed``, its check fell badly and it is settled all the
    same. The unsettled layers above it close."""

    type: Literal["layer_settled"] = "layer_settled"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    ending_id: str = Field(min_length=1)
    label: str = ""
    told: str = ""
    band: str = ""  # how its check fell, when it hung on one
    failed: bool = False
    served: bool = True  # whether it served the quest's giver


class EndingShut(_Change):
    """An ending tried and failed: gone for good, and nothing settled. Kept on the quest's row."""

    type: Literal["ending_shut"] = "ending_shut"
    quest_id: str = Field(min_length=1)
    layer_id: str = Field(min_length=1)
    ending_id: str = Field(min_length=1)
    label: str = ""
    told: str = ""


class QuestBottomReached(_Change):
    """No deeper layer can come: the fourth layer, the author's last, a way closed, a loose end gone cold, or a
    question let lie without an answer. Sent once a quest. Private: never reported."""

    type: Literal["quest_bottom_reached"] = "quest_bottom_reached"
    quest_id: str = Field(min_length=1)
    reason: Literal["fourth", "last", "let_lie", "closed", "cold"]


class QuestPaid(_Change):
    """The one payment of a layered quest, by its profile, or of one whose rewards have kinds, by the step it ended on
    and the way taken there (counted from 0). A second is refused, and the turn with it."""

    type: Literal["quest_paid"] = "quest_paid"
    quest_id: str = Field(min_length=1)
    profile: Pays
    step: str = ""
    way: int = Field(default=0, ge=0)


class SpotSearched(_Change):
    """A place's spot gone through: what is in plain sight there can be seen and used from now on."""

    type: Literal["spot_searched"] = "spot_searched"
    location_id: str = Field(min_length=1)
    spot_id: str = Field(min_length=1)
    name: str = ""


class SightSeen(_Change):
    """The hero looked closely at a thing (kept on the thing, wherever it is)."""

    type: Literal["sight_seen"] = "sight_seen"
    item_id: str = Field(min_length=1)


class KnowledgeForgotten(_Change):
    """Something taken out of a person's head: they know it no longer, and can tell nobody."""

    type: Literal["knowledge_forgotten"] = "knowledge_forgotten"
    npc_id: str = Field(min_length=1)
    fact_ids: list[str] = Field(default_factory=list)

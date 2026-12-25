"""Changes of belief and culture: creeds, rites, penance, sanctuary, taboos and funerals."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


# -- belief and culture (docs/rpg/design/belief-and-culture.md, section 15) -------------------------------------------
# Every act of faith's actor is the hero: the reducer refuses any of these whose actor is a minor (section 12).


class CreedTaken(_Change):
    """The hero takes a creed (section 6.1): by ``initiation`` before an officiant, or chosen in the wizard."""

    type: Literal["creed_taken"] = "creed_taken"
    binds_actor = True
    creed: str = Field(min_length=1)
    day: int
    actor: str = "hero"


class CreedLeft(_Change):
    """The hero renounces their creed (section 6.1): its last service and pilgrimage days are cleared, and a
    pilgrimage under way ends with it."""

    type: Literal["creed_left"] = "creed_left"
    creed: str = Field(min_length=1)
    day: int
    actor: str = "hero"


class RiteObserved(_Change):
    """A rite kept (section 6.1): an ``offering`` (its coin moves by the economy's own change), a ``service``, or a
    completed ``pilgrimage``; ``held``: whether the creed was the hero's own then (a service and a pilgrimage count
    toward its standing only so)."""

    type: Literal["rite_observed"] = "rite_observed"
    binds_actor = True
    creed: str = Field(min_length=1)
    rite: Literal["offering", "service", "pilgrimage"]
    day: int
    place: str = ""
    held: bool = False
    actor: str = "hero"


class PenanceSet(_Change):
    """A penance the hero accepted at confession (section 6.2): ``{"creed", "kind", "through", "set", "deadline",
    ...}`` with its requirements (the gift's sum and place, the fast's day, the pilgrimage's destination)."""

    type: Literal["penance_set"] = "penance_set"
    binds_actor = True
    penance: dict[str, Any] = Field(min_length=1)
    actor: str = "hero"


class PilgrimageBegun(_Change):
    """A pilgrimage under way (section 6.1), one at a time, with its deadline (90 days; a penance's own, 30 from its
    setting)."""

    type: Literal["pilgrimage_begun"] = "pilgrimage_begun"
    binds_actor = True
    creed: str = Field(min_length=1)
    destination: str = Field(min_length=1)
    day: int
    deadline: int
    penance: bool = False
    actor: str = "hero"


class PilgrimageEnded(_Change):
    """A pilgrimage ended: arrived (``course.py``), renounced, or lapsed at its deadline."""

    type: Literal["pilgrimage_ended"] = "pilgrimage_ended"
    creed: str = Field(min_length=1)
    how: Literal["arrived", "renounced", "lapsed"]
    day: int


class PenanceDone(_Change):
    type: Literal["penance_done"] = "penance_done"
    creed: str = Field(min_length=1)
    day: int


class PenanceLapsed(_Change):
    """A penance broken (a fast eaten through) or expired (30 days passed)."""

    type: Literal["penance_lapsed"] = "penance_lapsed"
    creed: str = Field(min_length=1)
    why: Literal["broken", "expired"]
    day: int


class Forgiven(_Change):
    """The creed's forgiveness point moved to ``through`` (a confession's tick): every ``profaned`` record of the
    hero's against it made at or before it is forgiven by that creed's standing (section 6.2)."""

    type: Literal["forgiven"] = "forgiven"
    creed: str = Field(min_length=1)
    through: int = Field(ge=0)


class SanctuaryTaken(_Change):
    """Sanctuary taken at an observance place (section 10.1): minutes, ``until`` seven days on."""

    type: Literal["sanctuary_taken"] = "sanctuary_taken"
    binds_actor = True
    place: str = Field(min_length=1)
    minute: int = Field(ge=0)
    until: int = Field(ge=0)
    actor: str = "hero"


class SanctuaryLeft(_Change):
    """Sanctuary ended where the hero stands (section 10.1): ``left`` the place, ``expired`` at its term, ``forfeit``
    by violence there; every ending starts the place's 30-day cooldown from ``minute``."""

    type: Literal["sanctuary_left"] = "sanctuary_left"
    place: str = Field(min_length=1)
    why: Literal["left", "expired", "forfeit"]
    minute: int = Field(ge=0)


class TabooBroken(_Change):
    """One act's taboos broken (section 5.1): one change an act, keyed by what it was done to (``act``), with its
    ``holders``, each ``{"kind": "creed" or "culture", "id", "taboos": [...]}``; ``everyday``: the entries the day's
    ``broken_today`` keeps (``"<kind>:<id>|<taboo>"``)."""

    type: Literal["taboo_broken"] = "taboo_broken"
    actor: str = "hero"
    act: str = Field(min_length=1, max_length=200)
    place: str = ""
    day: int
    holders: list[dict[str, Any]] = Field(min_length=1)
    everyday: list[str] = Field(default_factory=list)
    sacred: bool = False  # at a sacred place (a killing or theft there doubles a gift penance, section 6.2)


class BeliefPruned(_Change):
    """Belief's daily pruning (section 15): the hero's past creeds kept (those a grown child's coming of age needs),
    the sanctuary cooldowns run out, the days of ``broken_today`` dropped."""

    type: Literal["belief_pruned"] = "belief_pruned"
    past_kept: list[dict[str, Any]] | None = None
    cooldowns_ended: list[str] = Field(default_factory=list)
    days_dropped: list[str] = Field(default_factory=list)


class AnathemaDeclared(_Change):
    """A polity's sitting declares a ruler of another polity, or the hero, anathema (section 10.2): one a (polity,
    subject), kept in politics' ``anathemas`` while in force."""

    type: Literal["anathema_declared"] = "anathema_declared"
    polity_id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    creed: str = Field(min_length=1)
    day: int
    word_id: str = ""


class AnathemaLifted(_Change):
    """An anathema ended everywhere at once (section 10.2): by a sitting (told as a pardon), or removed when its
    subject died or a ruler subject left office (no word)."""

    type: Literal["anathema_lifted"] = "anathema_lifted"
    polity_id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    why: Literal["sitting", "death", "office"]
    day: int


class CreedFounded(_Change):
    """A runtime creed a schism founded (section 10.3), built by code from its parent: politics' state."""

    type: Literal["creed_founded"] = "creed_founded"
    creed: dict[str, Any] = Field(min_length=1)


class SchismRecorded(_Change):
    """A schism's record (section 10.3): ``{"id", "parent_creed", "new_creed", "seceding_settlements", "share",
    "seed", "day"}``, read by the resolver's schism stage."""

    type: Literal["schism_recorded"] = "schism_recorded"
    record: dict[str, Any] = Field(min_length=1)


class FuneralAttended(_Change):
    """The hero attended a death's funeral (section 11, family's act), there on its day: each recipient of the death's
    kin news remembers it once their news has reached them."""

    type: Literal["funeral_attended"] = "funeral_attended"
    death: str = Field(min_length=1)
    day: int
    place: str = ""
    recipients: list[str] = Field(default_factory=list)


class FuneralRemembered(_Change):
    """A recipient of a death's kin news remembered the hero at its funeral (section 11), once."""

    type: Literal["funeral_remembered"] = "funeral_remembered"
    death: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)

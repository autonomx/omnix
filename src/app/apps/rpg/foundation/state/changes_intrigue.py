"""Changes in stealth and intrigue: guises and whom people take the hero for, hiding, hearings, captives and help."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from .change_base import _Change


class GuiseMade(_Change):
    """The hero covered who they are (stealth-and-intrigue.md, section 4), and wears it from this minute: the look by
    ``look`` (the same clothes and kit are the same look), its words, whom its dress passes for, the items it rests on
    and how well it holds. ``forget``: older looks that nothing refers to any more, which go."""

    type: Literal["guise_made"] = "guise_made"
    look: str = Field(min_length=1, max_length=200)
    kind: Literal["covered", "dressed", "made_up", "dressed_and_made_up"]
    words: str = Field(min_length=1, max_length=160)
    passes_for: list[str] = Field(default_factory=list)
    items: list[str] = Field(default_factory=list)
    hold: Literal["strong", "success", "cost"]
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)
    forget: list[str] = Field(default_factory=list)


class GuiseWorn(_Change):
    """The look worn goes by another name (``name``), holds less well after a fight (``hold``), or is put on again as it
    was, from this minute."""

    type: Literal["guise_worn"] = "guise_worn"
    look: str = Field(min_length=1, max_length=200)
    name: str = Field(default="", max_length=40)
    hold: Literal["", "strong", "success", "cost"] = ""
    minute: int = Field(default=0, ge=0)


class GuiseDropped(_Change):
    """The hero shows their own face again: taken off, slept off, lost in a fight, its item gone, or taken from them."""

    type: Literal["guise_dropped"] = "guise_dropped"
    look: str = Field(min_length=1, max_length=200)
    reason: Literal["taken_off", "slept", "fight", "item_gone", "uncovered", "custody"] = "taken_off"


class HeroHid(_Change):
    """The hero is out of sight at a public place, as well as the check went (section 10). Where they may not be, the
    visit says so instead (``VisitChanged``)."""

    type: Literal["hero_hid"] = "hero_hid"
    place_id: str = Field(min_length=1, max_length=200)
    band: Literal["strong", "success", "cost"]
    minute: int = Field(default=0, ge=0)


class HeroFound(_Change):
    """The hero is hidden no longer: seen by those named in ``by``, come out by themself, or gone from there."""

    type: Literal["hero_found"] = "hero_found"
    place_id: str = Field(min_length=1, max_length=200)
    by: list[str] = Field(default_factory=list, max_length=40)
    reason: Literal["seen", "heard", "came_out", "struck", "left"] = "came_out"
    day: int = Field(default=0, ge=0)


class Overheard(_Change):
    """The hero listened from hiding to two people speaking of what they keep between them (section 12): the ``pair``
    ("a|b", by id) is marked for the ``day``, won or lost. No pair: a new day, those of days before forgotten. Sent to
    the player's screen only when ``won``."""

    type: Literal["overheard"] = "overheard"
    pair: str = ""
    place_id: str = ""
    day: int = Field(default=0, ge=0)
    won: bool = False


class HearingSet(_Change):
    """A hearing set by one law for the hero's offences it holds open (section 13): at the court's place, on ``day`` at
    ``minute`` (campaign time). ``asked``: the hero asked for it, rather than pay or serve."""

    type: Literal["hearing_set"] = "hearing_set"
    law_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(min_length=1, max_length=200)
    judge_id: str = Field(min_length=1, max_length=200)
    incident_ids: list[str] = Field(default_factory=list, max_length=200)
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)
    asked: bool = False


class HearingMoved(_Change):
    """One thing done about a hearing (section 13): bail paid (``coins``, after ``waited`` minutes in the cells), put
    off to another ``minute``, a failed escape counted, opened (``who`` judges it, of ``incident_ids``, with the
    counting ``witnesses`` by offence), or one of the hero's moves at it, with what it added to or took from each
    offence's ``points``."""

    type: Literal["hearing_moved"] = "hearing_moved"
    move: Literal["bail", "put_off", "tried", "opened", "plead", "speak", "call", "question", "pay"]
    who: str = Field(default="", max_length=200)
    band: str = Field(default="", max_length=20)
    lie: bool = False  # a ``deceive`` that was believed: perjury, if it comes out
    incident_ids: list[str] = Field(default_factory=list, max_length=200)
    points: dict[str, int] = Field(default_factory=dict)
    witnesses: dict[str, list[str]] = Field(default_factory=dict)
    coins: int = Field(default=0, ge=0)
    waited: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)


class HearingClosed(_Change):
    """The hearing over (section 13): ``found`` for or against, ``dropped`` (no court, or the hero got away), or
    ``missed`` by a hero on bail. ``lied``: the offences a lie believed there was told about."""

    type: Literal["hearing_closed"] = "hearing_closed"
    law_id: str = Field(min_length=1, max_length=200)
    how: Literal["found", "dropped", "missed"] = "found"
    findings: dict[str, Literal["acquitted", "lesser", "proved"]] = Field(default_factory=dict)
    lied: list[str] = Field(default_factory=list, max_length=200)
    day: int = Field(default=0, ge=0)


class LieFound(_Change):
    """What the hero swore about an offence at a hearing is shown to be a lie (section 13): forgotten here, once the
    law has its ``perjury``."""

    type: Literal["lie_found"] = "lie_found"
    incident_id: str = Field(min_length=1, max_length=200)


class CaptiveTaken(_Change):
    """Somebody is held (stealth-and-intrigue.md, section 15), or held elsewhere from now on. ``by``: a group, a law
    for a helper it holds ``until`` then (minutes), or the first of the road's captors, whose fellows are ``others``
    (none for anybody but captors of the road); ``ransom`` in coins; ``known``: the hero knows where. A companion held
    isn't a waiting one."""

    type: Literal["captive_taken"] = "captive_taken"
    harms = True  # no child is carried off in play (stealth-and-intrigue.md, 15)
    npc_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(default="", max_length=200)
    by: str = Field(default="", max_length=200)
    others: list[str] | None = Field(default=None, max_length=2)
    since: int = Field(default=0, ge=0)
    why: Literal["authored", "fled", "fact", "accomplice"] = "fled"
    ransom: int = Field(default=0, ge=0)
    until: int = Field(default=0, ge=0)
    known: bool = False
    told_as: str = Field(default="", max_length=200)


class CaptiveTold(_Change):
    """The hero hears where somebody is held: the place itself (``known``), or as much as a power names of it."""

    type: Literal["captive_told"] = "captive_told"
    npc_id: str = Field(min_length=1, max_length=200)
    place_id: str = Field(default="", max_length=200)
    told_as: str = Field(default="", max_length=200)
    known: bool = False


class CaptiveFreed(_Change):
    """Somebody is held no longer. A companion is with the party again when they ``rejoin`` and it has room, else they
    wait at ``place_id``; the row alone changes for anybody else."""

    type: Literal["captive_freed"] = "captive_freed"
    npc_id: str = Field(min_length=1, max_length=200)
    how: Literal["paid", "spoken", "disguise", "secret", "force", "away", "served", "dead"]
    place_id: str = Field(default="", max_length=200)
    rejoin: bool = False
    limit: int = Field(default=0, ge=0)
    since: int = Field(default=0, ge=0)


class CaptiveLed(_Change):
    """Somebody freed walks with the hero until they are safe from those who held them (``by``, at ``place_id``);
    with nobody named, no one does any longer."""

    type: Literal["captive_led"] = "captive_led"
    npc_id: str = Field(default="", max_length=200)
    by: str = Field(default="", max_length=200)
    place_id: str = Field(default="", max_length=200)


class CaptorsGone(_Change):
    """The road's captors have gone, the living out of the world (``gone``), and the row of whom they held with them."""

    type: Literal["captors_gone"] = "captors_gone"
    npc_id: str = Field(min_length=1, max_length=200)
    gone: list[str] = Field(default_factory=list, max_length=3)


class HelpAsked(_Change):
    """Somebody outside was asked for help with the cells (section 14), once a day whatever the answer."""

    type: Literal["help_asked"] = "help_asked"
    npc_id: str = Field(min_length=1, max_length=200)
    answer: bool = False
    day: int = Field(ge=0)


class HelpBrought(_Change):
    type: Literal["help_brought"] = "help_brought"
    npc_id: str = Field(min_length=1, max_length=200)
    brings: Literal["key", "distraction", "coat"]
    day: int = Field(ge=0)


class HelpSpent(_Change):
    """The help is used by a try, or gone without one."""

    type: Literal["help_spent"] = "help_spent"
    used: bool = False


class GuiseTied(_Change):
    """A law or a settlement (``to``) knows the look for the hero's (section 8). Never sent to the player's screen."""

    type: Literal["guise_tied"] = "guise_tied"
    look: str = Field(min_length=1, max_length=200)
    to: str = Field(min_length=1, max_length=200)
    how: str = ""
    day: int = Field(default=0, ge=0)


class GuiseLooked(_Change):
    """Someone tested the look, or a ``name`` given in it (``look`` is ``face`` for a bare face), and what they made of
    it (section 5): ``fooled`` for the day, ``knows`` and ``wary`` for good. ``told``: the hero was shown it. Never sent
    to the player's screen: what was made of it is told by the turn, when it is said."""

    type: Literal["guise_looked"] = "guise_looked"
    npc_id: str = Field(min_length=1)
    look: str = Field(min_length=1, max_length=200)
    seen: Literal["fooled", "knows", "wary"]
    name: str = Field(default="", max_length=40)
    day: int = Field(default=0, ge=0)
    told: bool = False
    owned: bool = False  # the hero told them who it was themself, which costs less


class TakenFor(_Change):
    """Whom someone takes the hero for from now on: this look, by this name, told in this settlement. ``gone``: they no
    longer do. Never sent to the player's screen: it says who was fooled."""

    type: Literal["taken_for"] = "taken_for"
    npc_id: str = Field(min_length=1)
    look: str = Field(default="", max_length=200)
    name: str = Field(default="", max_length=40)
    day: int = Field(default=0, ge=0)
    settlement: str = ""
    gone: bool = False

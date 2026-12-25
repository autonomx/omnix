"""Changes to the ``law`` section: acts, witnesses, fines, cells, bounties and other people's crimes."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from .change_base import _Change


# -- crime and law (docs/rpg/design/crime-and-law.md): the ``law`` section's changes ------------------------------------


class ActCommitted(_Change):
    """What the hero did that wrongs someone, as it happened (section 4): its kind, place, victim, what was taken and
    its value, who was present and which companions, each noticer's decision (``{npc_id, decision, due}``, made once
    from the state before the act, section 7), the action check's band and ``outcome`` (``done`` or ``failed``), the
    law it fell under ("" for none) and when. The record is the hero's whoever of the party did it; ``doer`` says which
    companion it was, "" for the hero (powers.md, 8)."""

    type: Literal["act_committed"] = "act_committed"
    act_id: str = Field(min_length=1)
    law_id: str = ""
    kind: str = Field(min_length=1)
    place_id: str = ""
    victim_id: str = ""
    taken: list[dict[str, Any]] = Field(default_factory=list)
    value: int = Field(default=0, ge=0)
    present: list[str] = Field(default_factory=list)
    companions: list[str] = Field(default_factory=list)
    decisions: list[dict[str, Any]] = Field(default_factory=list)
    band: str = ""
    outcome: Literal["done", "failed"] = "done"
    day: int = Field(default=0, ge=0)
    minute: int = Field(default=0, ge=0)
    doer: str = ""
    # The look it was done in (stealth-and-intrigue.md, section 8): ``{"look", "name"}``; a decision of somebody who saw
    # through it has ``"saw": "hero"``. Empty for a bare face, a false name on it included.
    guise: dict[str, str] = Field(default_factory=dict)


class ActNoticed(_Change):
    """Someone who came on an act later (a trespasser found, section 6) noticed it and decided, once."""

    type: Literal["act_noticed"] = "act_noticed"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    decision: str = Field(min_length=1)
    due: int = Field(default=0, ge=0)
    saw: str = ""  # "hero": they saw through the look the act was done in


class ReportMade(_Change):
    """A noticer's stored decision to report, carried out (section 7); never decided again."""

    type: Literal["report_made"] = "report_made"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)


class DecisionSetAside(_Change):
    """A noticer's stored decision that will not be carried out: the victim's own, settled by a return or their ask
    met (section 4), or a hush paid."""

    type: Literal["decision_set_aside"] = "decision_set_aside"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    why: str = ""


class DecisionDelayed(_Change):
    """A report somebody means to make, put off (stealth-and-intrigue.md, section 6): once for each act they saw."""

    type: Literal["decision_delayed"] = "decision_delayed"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    minutes: int = Field(default=1440, ge=1)


class IncidentKnown(_Change):
    """The law's case (section 4): something it knows happened under it, reported or discovered."""

    type: Literal["incident_known"] = "incident_known"
    incident_id: str = Field(min_length=1)
    law_id: str = Field(min_length=1)
    act_id: str = ""
    how: Literal["reported", "discovered"] = "reported"
    kind: str = Field(min_length=1)
    place_id: str = ""
    victim_id: str = ""
    value: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)
    # The law's notice (news-and-reputation.md, section 4): {settlement or place of the law: days}, relative to each
    # reader's base day, worked out once here by ``word.travel.arrival_days(..., messengers=True)``.
    notice: dict[str, int] = Field(default_factory=dict)
    # The look it is known under (stealth-and-intrigue.md, section 8). On a case known without one, it is added.
    guise: dict[str, str] = Field(default_factory=dict)


class OffenceIdentified(_Change):
    """An incident the law can put to the hero (section 8): its fine assessed once (and what was paid at once), its
    severity and the standing it costs, charged by ``record.identify`` as a ``StandingChanged`` beside it."""

    type: Literal["offence_identified"] = "offence_identified"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    # ``tied``: the look it is known under is the hero's; ``named``: by a ward, a trail or a siege's gate, no person
    how: Literal["witness", "recognized", "confessed", "caught", "tied", "named"] = "witness"
    assessed: int = Field(default=0, ge=0)
    base: int = Field(default=0, ge=0)
    paid: int = Field(default=0, ge=0)
    severity: int = Field(default=1, ge=1, le=5)
    day: int = Field(default=0, ge=0)
    sacred: bool = False  # the act's own offence aggravated under sacred law (belief-and-culture.md, 9)


class FinePaid(_Change):
    """Part or all of what is outstanding on an offence, paid (its coin moves as a ``PurseChanged``)."""

    type: Literal["fine_paid"] = "fine_paid"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    coins: int = Field(ge=1)


class FineRemitted(_Change):
    """An offence's fine lessened: its value part taken off by restitution (section 4), or, ``warning``, half of what
    was outstanding when the watch was talked down (section 9)."""

    type: Literal["fine_remitted"] = "fine_remitted"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    coins: int = Field(ge=0)
    item_ids: list[str] = Field(default_factory=list)
    why: Literal["returned", "warning", "court"] = "returned"  # ``court``: a lesser finding's half (Q-951)


class FineRaised(_Change):
    """An offence's fine raised by a court the hero asked for in vain (stealth-and-intrigue.md, section 13)."""

    type: Literal["fine_raised"] = "fine_raised"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    coins: int = Field(ge=0)


class OffenceSettled(_Change):
    """Offences closed: ``paid``, ``served``, ``pardoned``, ``dropped`` (a bribe), ``returned``, ``cold`` or
    ``acquitted`` (a court found nothing, stealth-and-intrigue.md, section 13)."""

    type: Literal["offence_settled"] = "offence_settled"
    law_id: str = Field(min_length=1)
    incident_ids: list[str] = Field(min_length=1)
    how: Literal["paid", "served", "pardoned", "dropped", "returned", "cold", "acquitted"]


class BribeTaken(_Change):
    type: Literal["bribe_taken"] = "bribe_taken"
    law_id: str = Field(min_length=1)
    incident_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    coins: int = Field(default=0, ge=0)


class CasesCompacted(_Change):
    """The weekly compaction (section 8): acts dropped, cases summarized, summaries folded into counts, and the day's
    bookkeeping pruned."""

    type: Literal["cases_compacted"] = "cases_compacted"
    law_id: str = ""
    act_ids: list[str] = Field(default_factory=list)
    incident_ids: list[str] = Field(default_factory=list)
    summaries: list[dict[str, Any]] = Field(default_factory=list)
    folded: dict[str, int] = Field(default_factory=dict)
    day: int = Field(default=0, ge=0)


class WatchAlerted(_Change):
    """A call raised an alert (section 9): who comes, and when they arrive."""

    type: Literal["watch_alerted"] = "watch_alerted"
    alert_id: str = Field(min_length=1)
    law_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    incident_id: str = ""
    npc_ids: list[str] = Field(default_factory=list)
    arrives_at: int = Field(default=0, ge=0)


class WatchArrived(_Change):
    """An alert's guards came to the place with the hero there: a pending arrest, coalesced per place (section 9)."""

    type: Literal["watch_arrived"] = "watch_arrived"
    alert_id: str = ""
    law_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    npc_ids: list[str] = Field(default_factory=list)
    incident_ids: list[str] = Field(default_factory=list)
    since: int = Field(default=0, ge=0)


class ArrestOpened(_Change):
    type: Literal["arrest_opened"] = "arrest_opened"
    place_id: str = Field(min_length=1)


class AlertClosed(_Change):
    """An alert or a pending arrest that came to nothing: the hero gone, or the guards' day turned."""

    type: Literal["alert_closed"] = "alert_closed"
    alert_id: str = ""
    place_id: str = ""


class StopMade(_Change):
    """A wanted hero stopped by the watch at a place, once a day there (section 9)."""

    type: Literal["stop_made"] = "stop_made"
    place_id: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class VisitChanged(_Change):
    """The hero's visit where they may not be (section 6), or ``None`` when it ends."""

    type: Literal["visit_changed"] = "visit_changed"
    visit: dict[str, Any] | None = None
    ended: dict[str, Any] = Field(default_factory=dict)  # the visit that ended, for what its leaving leaves behind


class WarnedOff(_Change):
    type: Literal["warned_off"] = "warned_off"
    place_id: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class Jailed(_Change):
    """The hero taken to the cells (section 10): moved there, until the minute their time is served."""

    type: Literal["jailed"] = "jailed"
    law_id: str = Field(min_length=1)
    place_id: str = Field(min_length=1)
    until: int = Field(ge=0)
    went_quietly: bool = False
    escorted_to: str = ""
    hours: int = Field(default=0, ge=0)
    tried_day: int = Field(default=-1, ge=-1)  # the day of the last escape try (one a day)
    awaiting: bool = False  # until their hearing, not a sentence (stealth-and-intrigue.md, section 13)
    heard: list[str] = Field(default_factory=list)  # a hearing's sentence: the offences it is for, and no others


class Released(_Change):
    type: Literal["released"] = "released"
    law_id: str = Field(min_length=1)
    served: bool = True


class ItemsHeld(_Change):
    """The hero's things kept in the evidence chest (section 10): taken from the pack into ``law.held``, each stack
    marked as ``law_id``'s (its ``held_by``)."""

    type: Literal["items_held"] = "items_held"
    item_ids: list[str] = Field(default_factory=list)
    law_id: str = ""


class HeldReturned(_Change):
    """``law_id``'s things in the evidence chest given back (every law's, when empty): on release, or once that law
    has nothing more against the hero. Another law's stay keeps its own."""

    type: Literal["held_returned"] = "held_returned"
    law_id: str = ""


class ItemsReturned(_Change):
    """Stolen things given back to their owner (section 4), each to its source: ``to`` is ``stall`` (a holder's
    count), ``offer`` (an offer's stock), ``floor``, ``strongbox`` or ``pocket``; ``by`` is ``hero`` (the hero's own
    giving) or ``law`` (restitution at an arrest or the cells)."""

    type: Literal["items_returned"] = "items_returned"
    owner_id: str = ""
    act_id: str = Field(min_length=1)
    item_ids: list[str] = Field(default_factory=list)
    quantity: int = Field(default=1, ge=1)
    to: Literal["stall", "offer", "floor", "strongbox", "pocket"] = "stall"
    by: Literal["hero", "law"] = "hero"
    place_id: str = ""
    target: str = ""  # the holder, the offer, or the strongbox's place
    market: str = ""
    definition_id: str = ""
    from_held: bool = False


class BountyPosted(_Change):
    """The law's reward for whoever brings the hero in (section 11), its reserve moved into ``bounty:<id>``."""

    type: Literal["bounty_posted"] = "bounty_posted"
    law_id: str = Field(min_length=1)
    bounty_id: str = Field(min_length=1)
    amount: int = Field(ge=1)
    from_account: str = ""
    day: int = Field(default=0, ge=0)
    incident_ids: list[str] = Field(default_factory=list)


class BountyPaid(_Change):
    type: Literal["bounty_paid"] = "bounty_paid"
    law_id: str = Field(min_length=1)
    bounty_id: str = Field(min_length=1)


class BountyWithdrawn(_Change):
    type: Literal["bounty_withdrawn"] = "bounty_withdrawn"
    law_id: str = Field(min_length=1)
    bounty_id: str = Field(min_length=1)
    how: Literal["cleared", "detained", "raised"] = "cleared"


class PersonDelivered(_Change):
    """A wanted person taken in alive to a post of the law, held in its cells at ``place_id`` from then on; or, where
    the law wanted them dead or alive, their finishing claimed there (``alive`` false). Section 14."""

    type: Literal["person_delivered"] = "person_delivered"
    harms = True
    npc_id: str = Field(min_length=1)
    law_id: str = Field(min_length=1)
    place_id: str = ""
    alive: bool = True
    # Someone sought for another person's act (undertakings.md, section 7): held until the day the rule worked out,
    # all their acts answered for and their reward paid; ``law.delivered`` is neither read nor written, so they can be
    # brought in again for a later crime. Without an act, held for good as before.
    act_id: str = ""
    until: int = Field(default=0, ge=0)
    hearing: int = Field(default=0, ge=0)  # the day a court hears them, where the law has one


class EscortChanged(_Change):
    """A yielded wanted person following the hero to the law (``law.escort``), or no one."""

    type: Literal["escort_changed"] = "escort_changed"
    harms = True  # no child is walked to the law as a wanted person (crime-and-law.md, 14)
    npc_id: str = ""
    law_id: str = ""


class LockOpened(_Change):
    type: Literal["lock_opened"] = "lock_opened"
    target_id: str = Field(min_length=1)
    until: int = Field(ge=0)


class PocketTried(_Change):
    type: Literal["pocket_tried"] = "pocket_tried"
    harms = True
    npc_id: str = Field(min_length=1)
    day: int = Field(default=0, ge=0)


class HushAsked(_Change):
    """A greedy onlooker's price for keeping quiet (section 7): a fifth of the fine, by the end of ``due_day``."""

    type: Literal["hush_asked"] = "hush_asked"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    coins: int = Field(ge=1)
    due_day: int = Field(default=0, ge=0)


class HushSettled(_Change):
    type: Literal["hush_settled"] = "hush_settled"
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    paid: bool = True


class HuntersBribed(_Change):
    type: Literal["hunters_bribed"] = "hunters_bribed"
    law_id: str = Field(min_length=1)
    until: int = Field(ge=0)


class StandingRecovered(_Change):
    """A week's recovery of the standing the crimes took (section 8)."""

    type: Literal["standing_recovered"] = "standing_recovered"
    group_id: str = Field(min_length=1)
    delta: int = Field(ge=1)


class StandingLost(_Change):
    """What ``identify``'s ``StandingChanged`` actually took after the reducer's clamp (section 8)."""

    type: Literal["standing_lost"] = "standing_lost"
    group_id: str = Field(min_length=1)
    delta: int = Field(ge=0)


class StrongboxRolled(_Change):
    """A strongbox filled for the week (section 6): its things, and its coin moved from the owner's account into
    ``strongbox:<place>``."""

    type: Literal["strongbox_rolled"] = "strongbox_rolled"
    place_id: str = Field(min_length=1)
    week: int = Field(default=0, ge=0)
    items: list[dict[str, Any]] = Field(default_factory=list)
    coins: int = Field(default=0, ge=0)
    owner_account: str = ""
    others: bool = False  # filled because another person opened it: left out of a turn's report


class StrongboxTaken(_Change):
    """What was taken from a strongbox, by the hero or another: its things by index, and its coin; for a market
    chest emptied of coin, the day it may be filled again (undertakings.md, section 6). ``others``: another person
    opened it, so a turn's report leaves it out (section 14)."""

    type: Literal["strongbox_taken"] = "strongbox_taken"
    place_id: str = Field(min_length=1)
    item_indexes: list[int] = Field(default_factory=list)
    coins: int = Field(default=0, ge=0)
    empty_until: int = Field(default=0, ge=0)
    others: bool = False


class OtherActCommitted(_Change):
    """Another person's act (undertakings.md, section 7), into the law section's ``others``: the act (its id, law,
    place, the account robbed, the coin taken, the minute), who noticed and what each decided, its doers. Never the
    hero's record: the hero's count of the past is theirs alone. The coin moves into the undertaking's pot beside it
    (``MarketGoodsMoved``)."""

    type: Literal["other_act_committed"] = "other_act_committed"
    harms = True  # no child is doer or victim of the world's people's crimes (undertakings.md, 7)
    act: dict[str, Any] = Field(default_factory=dict)

    def harmed(self) -> list[str]:
        doers = {str(npc) for npc in self.act.get("doers") or ()}
        return sorted({*doers, str(self.act["victim"])} if self.act.get("victim") else doers)


class OtherActMoved(_Change):
    """Another person's case moves (section 7): its ``state`` (``reported``, ``settled``, ``closed``), ``evidence``
    found, noticers whose decision is carried out (``done``), a piece a corrupt watch ``lost``, the day it was looked
    at."""

    type: Literal["other_act_moved"] = "other_act_moved"
    act_id: str = Field(min_length=1)
    state: Literal["", "reported", "settled", "closed"] = ""
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    done: dict[str, str] = Field(default_factory=dict)
    lost: bool = False
    day: int = Field(default=0, ge=0)


class OtherDoerMoved(_Change):
    """One doer of another person's act (section 7): ``charged``, ``held`` (where, until a day), ``sought`` (where
    they hide, the reward in meals, since when), ``dropped``, ``served``, ``acquitted``, ``dead``. Where the law has a
    court (stealth-and-intrigue.md, 13): the day of their ``hearing``, what the hero ``spoke`` there, what it
    ``found``."""

    type: Literal["other_doer_moved"] = "other_doer_moved"
    harms = True
    act_id: str = Field(min_length=1)
    npc_id: str = Field(min_length=1)
    state: Literal["free", "charged", "held", "sought", "dropped", "served", "acquitted", "dead"]
    place_id: str = ""
    until: int = Field(default=0, ge=0)
    hearing: int = Field(default=0, ge=0)
    spoke: Literal["", "for", "against", "nothing"] = ""
    found: Literal["", "acquitted", "lesser", "proved"] = ""
    reward: int = Field(default=0, ge=0)
    day: int = Field(default=0, ge=0)

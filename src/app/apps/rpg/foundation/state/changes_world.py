"""Changes the world makes of itself: its tick, its economy, its politics and its wars."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from .change_base import _Change

# What the world tick (pipeline step 6) owns: the causal runtime and the subsystems it projects onto, and its
# bookkeeping. The tick replaces these whole until RQ-2.7 says what it changes in typed terms.
WORLD_TICK_SECTIONS = frozenset({
    "causal_world_runtime", "causal_runtime_projection", "economy_state", "merchant_state", "travel_state",
    "faction_reputation", "npc_presence", "world_event_state", "environment",
})
WORLD_TICK_RUNTIME_KEYS = frozenset({
    "causal_applied_turn_keys", "causal_last_applied_turn_key", "causal_last_applied_tick",
    "causal_applied_hour",  # the high-water mark: the last hour of the world's calendar ticked (politics.md, 10)
})


class WorldTicked(_Change):
    """The world moved on: the sections the world tick owns, as it left them."""

    type: Literal["world_ticked"] = "world_ticked"
    simulation: dict[str, Any] = Field(default_factory=dict)
    runtime: dict[str, Any] = Field(default_factory=dict)
    # What the tick did, for a reader: the clock tick, the events it raised, the sections it replaced.
    summary: dict[str, Any] = Field(default_factory=dict)

    def reported(self) -> "WorldTicked":
        """As a turn outcome reports it: the summary, without the sections' contents (the turn's patch has them)."""
        return WorldTicked(summary={**self.summary, "sections": sorted(self.simulation)})

    @model_validator(mode="after")
    def _owned(self) -> "WorldTicked":
        stray = (set(self.simulation) - WORLD_TICK_SECTIONS) | (set(self.runtime) - WORLD_TICK_RUNTIME_KEYS)
        if stray:
            raise ValueError(f"the world tick does not own {sorted(stray)}")
        return self


class PressuresMoved(_Change):
    """What the hero did to the world's pressures (their levers, quests.md): each one's severity before and after, and
    the causal runtime as the pull left it (one replayable event, ``cause``)."""

    type: Literal["pressures_moved"] = "pressures_moved"
    moves: list[dict[str, Any]] = Field(default_factory=list)
    runtime: dict[str, Any] = Field(default_factory=dict)
    cause: str = ""

    def reported(self) -> "PressuresMoved":
        """As a turn outcome reports it: the moves, without the runtime (the turn's patch has it)."""
        return PressuresMoved(moves=self.moves, cause=self.cause)


class ServiceReserved(_Change):
    """A service paid for and kept for later: a room for the night."""

    type: Literal["service_reserved"] = "service_reserved"
    offer_id: str = Field(min_length=1)
    service_kind: str = Field(min_length=1)
    provider_id: str = ""
    provider_name: str = ""
    label: str = ""
    duration: str = ""


class StockTaken(_Change):
    """What an offer has left after a sale, and the campaign day of it (stock grows back from there)."""

    type: Literal["stock_taken"] = "stock_taken"
    offer_id: str = Field(min_length=1)
    remaining: int = Field(ge=0)
    day: int = Field(default=0, ge=0)
    stolen: bool = False  # taken without paying (crime-and-law.md, 6)
    returned: bool = False  # a stolen thing given back to the offer's count (section 4)


class MarketGoodsMoved(_Change):
    """Trade goods moved by the hero's trade (world-economy.md, sections 5 and 9): each ``moves`` row a holder's count
    of a definition in a market (``holder``, ``market``, ``definition``, ``delta``); each ``transfers`` row coin from
    one account (or a named source) to another (or a sink, or ``outside``), in order (``from``, ``to``, ``amount``,
    ``why``); ``keeps`` the provisions stall's remainders in thousandths, by holder and group, as they are left."""

    type: Literal["market_goods_moved"] = "market_goods_moved"
    moves: list[dict[str, Any]] = Field(default_factory=list)
    transfers: list[dict[str, Any]] = Field(default_factory=list)
    keeps: dict[str, dict[str, int]] = Field(default_factory=dict)


class EconomyAdvanced(_Change):
    """The world's economy moved on by the days ``from_day`` to ``to_day`` (world-economy.md, sections 8 and 21): the
    records that changed, whole (holders, households, treasuries; the caravans part whole when any changed), the
    counters, the ledger and the notable moves as they are left. Refused unless ``from_day`` is the day after the last one advanced."""

    type: Literal["economy_advanced"] = "economy_advanced"
    from_day: int = Field(ge=0)
    to_day: int = Field(ge=0)
    holders: dict[str, dict[str, Any]] = Field(default_factory=dict)
    households: dict[str, dict[str, Any]] = Field(default_factory=dict)
    treasuries: dict[str, dict[str, Any]] = Field(default_factory=dict)
    caravans: dict[str, dict[str, Any]] | None = None  # the caravans as they are left, whole, when any changed
    events: dict[str, dict[str, Any]] | None = None  # the economic events as they are left, whole, when any changed
    contracts: dict[str, dict[str, Any]] = Field(default_factory=dict)  # those a day moved: stakes' dividends (19)
    works: dict[str, dict[str, Any]] = Field(default_factory=dict)  # the building works a day moved (building, 6.4)
    works_dropped: list[str] = Field(default_factory=list)  # finished works no longer kept (building, 6.3)
    surplus: dict[str, int] = Field(default_factory=dict)  # the councils' running surplus that moved (building, 10.2)
    growth: dict[str, dict[str, int]] = Field(default_factory=dict)  # each settlement's size and season (building, 10.5)
    counters: dict[str, Any] = Field(default_factory=dict)
    ledger: dict[str, Any] = Field(default_factory=dict)
    notable: list[dict[str, Any]] = Field(default_factory=list)

    def reported(self) -> "EconomyAdvanced":
        """As a turn outcome reports it: its days and how much moved, not the ledgers (the turn's patch has them)."""
        return EconomyAdvanced(from_day=self.from_day, to_day=self.to_day, counters={"reported": {
            "holders": len(self.holders), "households": len(self.households), "treasuries": len(self.treasuries),
            "contracts": len(self.contracts), "works": len(self.works), "notable": len(self.notable)}})

    @model_validator(mode="after")
    def _ordered(self) -> "EconomyAdvanced":
        if self.to_day < self.from_day:
            raise ValueError("an economy advances forward")
        return self


class HolderOpened(_Change):
    """A made or invented seller's account opened (world-economy.md, section 5): its holder record, and its starting
    cash moved from its market's households (``funded_by``), never made."""

    type: Literal["holder_opened"] = "holder_opened"
    holder_id: str = Field(min_length=1)
    holder: dict[str, Any] = Field(default_factory=dict)
    funded_by: str = ""
    amount: int = Field(default=0, ge=0)


class TreasuryRequested(_Change):
    """A polity's treasury opened by the economy at politics' request (politics.md, section 13): ``treasury:<polity>``,
    marked a polity's so ``factions_spend`` never spends it, funded by ``amount`` from ``funded_by`` (an account, or
    ``mint:world_start`` for an authored polity's subsidy at the campaign's start: the one mint). An authored faction's
    customs treasury already open becomes the polity's, keeping its cash. Refused for a polity's treasury already open."""

    type: Literal["treasury_requested"] = "treasury_requested"
    polity_id: str = Field(min_length=1)
    funded_by: str = ""
    amount: int = Field(default=0, ge=0)


RUNTIME_POLITIES_MOST = 12  # runtime polities a campaign keeps at most (politics.md, section 5; Q-365)
RUNTIME_CREEDS_MOST = 12  # schisms' creeds a campaign ever founds: kept when their polity ends (belief-and-culture.md, 10.3)


class PolityFounded(_Change):
    """A polity made in play (politics.md, section 5): its record kept under ``polity_id``, a runtime one's id stable
    and campaign-local. Refused for an id already kept, or a runtime polity past the campaign's cap."""

    type: Literal["polity_founded"] = "polity_founded"
    polity_id: str = Field(min_length=1)
    polity: dict[str, Any] = Field(default_factory=dict)


class PolityDissolved(_Change):
    """A runtime polity left empty for its days dissolves (politics.md, section 5); an authored one never does."""

    type: Literal["polity_dissolved"] = "polity_dissolved"
    polity_id: str = Field(min_length=1)


class LegitimacyMoved(_Change):
    """A polity's legitimacy after a day (politics.md, section 9), with its ``causes`` record: the day's kinds, its
    one-off cooldowns, its last negative day and its treasury's cash at the week's start."""

    type: Literal["legitimacy_moved"] = "legitimacy_moved"
    polity_id: str = Field(min_length=1)
    legitimacy: int = Field(ge=0, le=100)
    causes: dict[str, Any] = Field(default_factory=dict)


class SittingAnnounced(_Change):
    """A polity's next sitting announced, three days before it (politics.md, section 11): its matter, the proposal
    brought and the alternative, and the day it sits."""

    type: Literal["sitting_announced"] = "sitting_announced"
    polity_id: str = Field(min_length=1)
    matter: dict[str, Any] = Field(default_factory=dict)


class PolicyDecided(_Change):
    """A sitting's decision (politics.md, section 11), in effect from the next day: the policies it sets at each scope
    (a value of None ends one, restoring the derived baseline), the obligations it requests, the decision with its
    public vote kept 60 days, the polity's legitimacy after it and its next sitting."""

    type: Literal["policy_decided"] = "policy_decided"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    decision: dict[str, Any] = Field(default_factory=dict)
    policies: dict[str, dict[str, Any]] = Field(default_factory=dict)
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)
    legitimacy: int = Field(ge=0, le=100)
    next_sitting: int = Field(ge=0)


class PolicyVetoed(_Change):
    """The ruler vetoed what the council passed (politics.md, section 11): the proposal returns at the next sitting,
    where it can't be vetoed again."""

    type: Literal["policy_vetoed"] = "policy_vetoed"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    proposal: str = Field(min_length=1)
    votes: dict[str, str] = Field(default_factory=dict)
    next_sitting: int = Field(ge=0)


class OfficeFilled(_Change):
    """Succession fills a vacant office (politics.md, section 12): its holder and how they came to it; an empty
    holder is a regency, the seats governing without the office. The hero's backing for it is spent. A minor heir
    holds it under a ``regent`` who acts for them until they are grown (family.md, section 10); "" for none, which
    also ends a regent's term (``how`` ``came_of_age`` or ``regent``, the holder unchanged). ``how``
    ``heir_waits`` is a regency over a living child left with no regent: its ``last_holder`` stays the line's."""

    type: Literal["office_filled"] = "office_filled"
    polity_id: str = Field(min_length=1)
    office_id: str = Field(min_length=1)
    holder: str = ""
    how: str = Field(min_length=1)
    day: int = Field(ge=0)
    regent: str = ""


class AllegianceMoved(_Change):
    """A settlement's allegiance to its sovereign after a week (politics.md, section 12), −100 to 100, with the day it
    fell below −50 (None above it)."""

    type: Literal["allegiance_moved"] = "allegiance_moved"
    settlement_id: str = Field(min_length=1)
    value: int = Field(ge=-100, le=100)
    low_since: int | None = None


class AuthorityChanged(_Change):
    """Who holds an authority over a scope changes (politics.md, section 4): each kind named is set in the scope's
    overlay row, a None removing it (the authored ground's answer returns)."""

    type: Literal["authority_changed"] = "authority_changed"
    scope: str = Field(min_length=1)
    authority: dict[str, str | None] = Field(default_factory=dict)


class ChallengeResolved(_Change):
    """A challenge to a polity's government settled (politics.md, section 12): on success the offices it names are
    vacated (their holders kept as ``last_holder``), or given to ``installed``; the polity's legitimacy after it and
    the influence its blocs keep. Kept among the decisions."""

    type: Literal["challenge_resolved"] = "challenge_resolved"
    polity_id: str = Field(min_length=1)
    challenge: str = Field(min_length=1)
    success: bool
    day: int = Field(ge=0)
    by: str = ""  # the bloc or person behind it
    vacated: list[str] = Field(default_factory=list)
    installed: dict[str, str] = Field(default_factory=dict)  # office id -> new holder
    legitimacy: int = Field(ge=0, le=100)
    blocs: dict[str, int] = Field(default_factory=dict)  # bloc id -> influence after


class PoliticalActDone(_Change):
    """The hero works on a polity (politics.md, sections 18 and 19): a petition put to its next sitting, a vote swayed
    by a favour or a bribe until a day, a candidate backed for a vacant or coming office (the hero standing is the
    hero backed); and, holding its rule, the court's decision on the matter (``decide``: the issue and the proposal,
    "" to reject it) or a standing order for an issue (``order``)."""

    type: Literal["political_act_done"] = "political_act_done"
    polity_id: str = Field(min_length=1)
    act: Literal["petition", "favour", "bribe", "back", "decide", "order"]
    subject: str = Field(min_length=1)  # the issue, the person swayed or the office backed
    value: str = ""  # the proposal sought, the leaning or the candidate
    amount: int = 0
    day: int = Field(ge=0)
    until: int = Field(default=0, ge=0)


class OthersPetitioned(_Change):
    """People of one settlement who share a grievance press it on their polity together (lives-that-change.md,
    section 4, Q-729): it weighs on that issue at the next sitting, half a hero's petition a person. Never sent."""

    type: Literal["others_petitioned"] = "others_petitioned"
    polity_id: str = Field(min_length=1)
    issue: str = Field(min_length=1)
    who: list[str] = Field(min_length=3, max_length=12)
    day: int = Field(ge=0)


class HeroPoliticsMoved(_Change):
    """The hero's own political record (politics.md, sections 16 and 19), set whole: the ungoverned place their band
    holds and since when (founding), their part in the day's battle (its place, side and the power their fights
    added, in thousandths), and the siege acts of the day (a place scouted, a gate opened)."""

    type: Literal["hero_politics_moved"] = "hero_politics_moved"
    hero: dict[str, Any] = Field(default_factory=dict)


class DiplomacyMoved(_Change):
    """Between polities (politics.md, section 15): relations by ``a|b``, vassalage contracts by ``liege>vassal`` and
    offers by id, each row set or, as None, removed; and the obligations an accepted offer or a decision requests
    (tribute, an appeasement, a sale's price). ``polity_id`` names the polity whose day it is."""

    type: Literal["diplomacy_moved"] = "diplomacy_moved"
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    relations: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    vassalages: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    offers: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)


class BoardMoved(_Change):
    """A corporation's shares and control (politics.md, section 17): the holders' shares after a purchase with the
    controller they make ("" for none), or the week's dividend as obligations to its holders (``shares`` None: they
    stay). Refused for a polity that keeps no shares, or shares that don't add up to what it had."""

    type: Literal["board_moved"] = "board_moved"
    polity_id: str = Field(min_length=1)
    shares: dict[str, int] | None = None
    controller: str = ""
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)


class WarMoved(_Change):
    """A day of war (politics.md, sections 14 to 16): wars, forces, sieges and captives by id, the watch rows an
    occupier puts in place and relations, each row set or, as None, removed; and the obligations it requests (upkeep,
    ransom, indemnity). ``polity_id`` names the polity acting, or the first at war."""

    type: Literal["war_moved"] = "war_moved"
    harms = True
    polity_id: str = Field(min_length=1)
    day: int = Field(ge=0)
    wars: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    forces: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    sieges: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    captives: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    watch_overlay: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    relations: dict[str, dict[str, Any] | None] = Field(default_factory=dict)
    obligations: dict[str, dict[str, Any]] = Field(default_factory=dict)
    obligations_ended: list[str] = Field(default_factory=list)  # a disbanded force's upkeep, by obligation id

    def harmed(self) -> list[str]:
        return sorted(str(person) for person, row in self.captives.items() if row is not None)


class DuesOpened(_Change):
    """A settlement comes to owe dues, or its terms change (politics.md, section 13): its treasury keeps the day's
    market tax (``tax_today``) and its escrow ``dues:<settlement>`` is opened; ``share_k`` of the net receipts are set
    apart each day and paid weekly to ``payee``."""

    type: Literal["dues_opened"] = "dues_opened"
    settlement_id: str = Field(min_length=1)
    payee: str = Field(min_length=1)
    share_k: int = Field(default=200, ge=0, le=1000)


class DuesClosed(_Change):
    """A settlement no longer owes dues (politics.md, section 13): its tally and terms removed, and what its escrow
    holds paid at once to ``payee`` (whoever is sovereign that day) before the escrow closes."""

    type: Literal["dues_closed"] = "dues_closed"
    settlement_id: str = Field(min_length=1)
    payee: str = Field(min_length=1)


class CaravanSpared(_Change):
    """A caravan the hero saved on the road (world-economy.md, section 10): the loss scheduled for it no longer falls.
    Refused for a caravan no longer under way."""

    type: Literal["caravan_spared"] = "caravan_spared"
    caravan_id: str = Field(min_length=1)


class CaravanRobbed(_Change):
    """People of the world set upon a caravan on the road (undertakings.md, ``rob``, Q-718): its purse goes to ``to``
    (the robbers' household or pot), its load is lost as in a loss, and its owner is warier of the route. Refused for
    a caravan no longer travelling, or an account the book doesn't keep. Never sent."""

    type: Literal["caravan_robbed"] = "caravan_robbed"
    caravan_id: str = Field(min_length=1)
    to: str = Field(min_length=1)
    day: int = Field(ge=0)


class EconomicEventStarted(_Change):
    """An economic event the game master proposed, checked by code (world-economy.md, sections 11 and 17): kept in
    the book's ``events`` (``kind``, ``scope``, ``place``, ``start``, ``end``, ``source``), run by the economy's day
    from its start. Refused when its id is kept already."""

    type: Literal["economic_event_started"] = "economic_event_started"
    event_id: str = Field(min_length=1)
    event: dict[str, Any]


class LicenceBought(_Change):
    """The hero bought a market's licence (world-economy.md, section 12): trading its goods there no longer asks for
    one. The fee is the ``PurseChanged`` beside it, paid to the market's treasury."""

    type: Literal["licence_bought"] = "licence_bought"
    settlement_id: str = Field(min_length=1)


class WorkDone(_Change):
    """Hours of paid work for an employer (world-economy.md, section 13), counted for the day; the wage is the
    ``PurseChanged`` beside it, paid from the employer's account."""

    type: Literal["work_done"] = "work_done"
    employer_id: str = Field(min_length=1)
    hours: int = Field(ge=1, le=24)
    day: int = Field(ge=0)


class ContractTaken(_Change):
    """A hauling contract taken (section 13): its account opened to hold the hero's deposit (the ``PurseChanged``
    after it), its terms kept with it (``record``: owner, buyer, markets, definition, units, deposit, fee, quest)."""

    type: Literal["contract_taken"] = "contract_taken"
    contract_id: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)


class ContractSettled(_Change):
    """A hauling contract ended: ``delivered`` (its deposit back to the hero, the ``PurseChanged`` beside it) or
    ``forfeit`` (its deposit to the goods' owner). Refused for one already ended."""

    type: Literal["contract_settled"] = "contract_settled"
    contract_id: str = Field(min_length=1)
    outcome: Literal["delivered", "forfeit"]


class LoanChanged(_Change):
    """A loan opened, repaid in part or whole, its interest added, a notice told, or ended (world-economy.md, section
    18): its record whole (lender, borrower, what is owed, the interest's remainder, rate, due day, state, the late
    steps told). The coin that moves with it is the ``PurseChanged`` beside it. Refused for a loan already ended."""

    type: Literal["loan_changed"] = "loan_changed"
    loan_id: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)


class HoldingChanged(_Change):
    """A holding the hero rents, owns or holds a stake in (world-economy.md, section 19), its record whole: rented,
    bought, paid for, stocked, sold, given up or seized. ``profile``: a business's holder profile set with it (what it
    deals in, its margin). Refused for a holding already ended."""

    type: Literal["holding_changed"] = "holding_changed"
    holding_id: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)
    profile: dict[str, Any] | None = None


class LawRecorded(_Change):
    """The hero's standing with a law (world-economy.md, section 15), by its scope (``faction:<id>``), its record
    whole: the offences counted and the bounties posted, as they now stand."""

    type: Literal["law_recorded"] = "law_recorded"
    scope: str = Field(min_length=1)
    record: dict[str, Any] = Field(default_factory=dict)


class TradeRemembered(_Change):
    """A trade in the campaign's ledger, which the trader's later dialogue can recall."""

    type: Literal["trade_remembered"] = "trade_remembered"
    provider_id: str = Field(min_length=1)
    provider_name: str = ""
    deal: Literal["bought", "sold"]
    what: str = ""
    copper: int = Field(default=0, ge=0)
    look: dict[str, str] = Field(default_factory=dict)  # how the hero went: a guise and the name given in it

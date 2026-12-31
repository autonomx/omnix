"""What a typed line means, as the intent call reads it (evolution roadmap EV-9): the reading and the scene.

The model reads every typed line (``session/turn/intent.py``); no rule reads the player's words. A reading names the
family the pipeline runs and what in the scene it is aimed at, and carries what the rules need as typed slots: how
many, how long to wait or the hour to wait until, how to rest, what the hero asks about their standing, a
companion's order, what the hero's growth buys, the topics a line asks a person about, and the open quest step it addresses
(EV-3). Code checks every reading and every slot against the scene and the rules before anything is planned.

A card the player clicks carries the same reading, made by the game: it runs with no model call.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Family = Literal[
    "look", "inspect", "move", "talk", "ask", "decline", "buy", "sell", "attack", "flee", "defend",
    "take", "drop", "give", "use_item", "equip", "unequip", "manipulate", "rest", "wait", "quest",
    "practice", "party", "status", "order", "clarify", "ability", "check", "grow", "explore", "provision",
    "wayside", "pay", "work", "craft", "lend", "own", "steal", "law", "ride", "broker", "politics", "word",
    "rite", "undertaking", "stealth", "treat", "settle", "build", "burn", "attempt", "game", "animal",
]
EntityKind = Literal["person", "creature", "item", "place", "offer", "quest", "skill", "group", "ability", "ask", "law",
                     "strongbox", "ward", "broker", "politics", "word", "rite", "undertaking", "stealth", "spot",
                     "matter", "build", "animal"]

# Families that change the campaign's state when carried out.
STATEFUL_FAMILIES = frozenset(
    {"move", "buy", "attack", "take", "drop", "give", "use_item", "rest", "quest", "practice", "party"}
)
RestKind = Literal["while", "sleep", "camp"]
StatusTopic = Literal["health", "progress", "inventory", "quests", "skills", "standing", "wares",
                      "food", "beds", "storyteller", "doings", "property", "holdings", "offers", "trade",
                      "rule", "shares", "war", "sittings", "petition", "caravans", "goods", "news", "sickness",
                      "healers", "places", "undo", "boards", "children", "settings", "stay",
                      "known", "declined", "remarked", "clothes", "company", "weather"]
STATUS_TOPICS: tuple[str, ...] = ("health", "progress", "inventory", "quests", "skills", "standing", "wares",
                                  "food", "beds", "storyteller", "doings")  # (what the model may name; the rest are code's)
MOST_AT_ONCE = 10  # goods bought, or things dropped, in one go


@dataclass(frozen=True)
class SceneEntity:
    entity_id: str
    kind: EntityKind
    names: tuple[str, ...]
    here: bool = False  # present in the scene (a person or creature here, an exit, an offer on sale here)
    topics: tuple[tuple[str, str], ...] = ()  # a person's: (topic id, what it is about) they may be asked of
    steps: tuple[tuple[str, str], ...] = ()  # a person's: (step address, what the step asks) a line may answer
    weaknesses: tuple[tuple[str, str], ...] = ()  # a creature's: (weakness, its names) a line may use (EV-2)
    now: str = ""  # a quest's: what its open step asks here
    checks: tuple[str, ...] = ()  # and the checks, aimed at no one, that do it
    part: bool = False  # a place's: a room of a site that is somewhere else
    trade: bool = False  # a thing of the trades that can be made or learned here (professions.md, 12)
    working: str = ""  # an ability's: the kind of working it is, which says what it may be for (powers.md, 10)


@dataclass(frozen=True)
class SceneView:
    entities: tuple[SceneEntity, ...] = ()
    focus_id: str = ""  # the person the player is in conversation with, whom "him" or "her" means
    place_id: str = ""  # where the hero stands (a place's ``here`` is a road straight to it)

    def of(self, *kinds: str, here: bool | None = None) -> list[SceneEntity]:
        return [
            entity for entity in self.entities
            if entity.kind in kinds and (here is None or entity.here == here)
        ]

    def entity(self, entity_id: str) -> SceneEntity | None:
        return next((entity for entity in self.entities if entity.entity_id == entity_id), None)


class ReadingSlots(BaseModel):
    """What the rules need of a line besides its family and target, typed (EV-9). Unset is "the line did not say"."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    quantity: int | None = Field(default=None, ge=1, le=99)
    bundles: bool = False  # the quantity counts bundles of shots, not shots ("two bundles of arrows"; ammunition.md, 5)
    everything: bool = False  # all of them ("drop all my bread"); for own, bought or sold as it stands, all the same
    # The other things one line takes up or puts down ("I take the page and the receipt"), each with how many (0 where
    # the line did not say): code's own, never the model's.
    also: tuple[tuple[str, int], ...] = ()
    # A purchase paid in goods ("my cloak for a stim patch"): the thing carried that is given, and how many of it.
    swap: str = ""
    swap_quantity: int | None = Field(default=None, ge=1, le=99)
    wait_minutes: int | None = Field(default=None, ge=1, le=24 * 60)
    until_hour: int | None = Field(default=None, ge=0, le=23)  # the hour of the day to wait until
    tomorrow: bool = False  # that hour tomorrow, whatever the hour now
    rest: RestKind | None = None
    # Days that are to pass (after-hollowmere-plan.md, 2), a card's or code's own, never the model's: how many, until
    # what the hero waits for (``rules/days/asked.py``), or until which minute of the campaign; and what the player says
    # to the rents and debts that fall due in them.
    days: int | None = Field(default=None, ge=1, le=366)
    days_until: str = Field(default="", max_length=40)
    pass_to: int | None = Field(default=None, ge=0)
    dues: Literal["", "pay", "stop"] = ""
    status: tuple[StatusTopic, ...] = ()
    order: str = ""  # a companion's order, one of ``rules/party/orders.ORDERS``, or "power:<id>", a power of theirs
    parting: bool = False  # a party reading that parts ways with the companion
    choice: str = ""  # growth (ability-trees.md): "skill:<id>", "ability:<id>", "attribute:<name>", "install:<augment>",
    # "remove:<augment>" or "respec"
    # The name the hero gives as their own on a talk reading ("Call me Tam"): a proposal, accepted only when the line
    # says it (stealth-and-intrigue.md, 6).
    given_name: str = Field(default="", max_length=60)
    # What the hero claims to be, on a check to deceive a person (stealth-and-intrigue.md, 6): that they belong in a
    # place, that somebody (``claim_name``, as the line names them) sent them, or that a deed wasn't theirs. A proposal:
    # code decides whether it has a use here.
    claim: Literal["", "belong", "sent_by", "not_me"] = ""
    claim_name: str = Field(default="", max_length=60)
    topics: tuple[str, ...] = ()  # what a line asks a person about: ids of the topics they may be asked of
    step: str = ""  # the open quest step a line answers: "<quest id>|<step id>|<way>" (EV-3)
    # The hero promises to help with one of ``topics`` (a goal of the person's, or something they know): a lead
    # for a game master's story (dynamic-quests.md, 1).
    pledge: bool = False
    # What the hero does with a quest of the log (dynamic-quests.md, 7); unset is taking on one offered.
    quest_action: Literal["", "inactive", "active", "abandon", "archive", "restore", "decline"] = ""
    weakness: str = ""  # the weakness of the foe an attack uses (EV-2), one the scene names for it
    # What the hero does for food or water (needs.md): forages for either, fills the waterskin, boils its water. ``eat``
    # is code's own, never the model's: an eating line with nothing at hand to eat.
    provision: Literal["", "forage_food", "forage_water", "fill", "boil", "gather", "eat"] = ""
    # The goods a gathering is for, when the line says (professions.md, 8.2): what a ground can bear.
    good: Literal["", "timber", "metal", "stone", "medicine", "materials", "fuel", "luxury"] = ""
    # Care for someone hurt or ill (disease-and-medicine.md, 5), aimed at the patient (the hero when at no one; the
    # second target is the healer asked), and the illness or limb as the line names it.
    treatment: Literal["", "dress", "set", "nurse", "dose", "examine"] = ""
    ailment: str = Field(default="", max_length=60)
    # The hero hunts for a creature to fight (enemies.md, 15, Q-193): an explore reading, aimed at the creature when
    # the line names one. Hunting for food is provisioning, not this.
    hunt: bool = False
    # The hero reads the sky for what the weather will do (weather-and-seasons.md, 2.8, Q-275): an explore reading.
    forecast: bool = False
    # What the hero does about an encounter on the road (encounters.md): pays a band's toll, helps a side or someone in
    # trouble, stands aside from others' fight, tries what a situation asks, or goes on their way; or goes around what
    # a scout spotted ahead (party.md, 3).
    wayside: Literal["", "pay", "help", "stand_aside", "try", "go_on", "go_around"] = ""
    # How the hero moves in a fight (combat.md, part 3): closes on a foe without a blow, charges it, or falls back with
    # the party, still fighting; strikes as often as the turn's points pay for (action-points.md, 4); steps clear of the
    # foes beside them alone. Unset is a plain blow or a shot.
    fight_move: Literal["", "close_in", "charge", "fall_back", "keep_striking", "step_clear", "reload"] = ""
    # The square of the map a power's burst is centred on, as "column,row" (powers.md, 4): a card's own, never read.
    square: str = Field(default="", max_length=12, pattern=r"^(\d+,\d+)?$")
    # Which way a barrier runs from that square (fight-tactics.md, 12): a card's or a click's own, never read.
    turned: Literal["", "across", "down"] = ""
    # Where a companion told to stay is to stand in a fight on the map (fight-tactics.md, 8): one of the places the
    # reading was offered, or "elsewhere" when the line names a place that is none of them. Code picks the square.
    place: str = Field(default="", max_length=120)
    # The hero's answer to "Her or me" (party.md, 8), aimed at a member: keep them, or refuse to choose.
    ultimatum: Literal["", "keep", "refuse"] = ""
    # A romance with a person (party.md, 10), on a party reading aimed at them: the hero asks for more (to court them,
    # or a vow), or ends it. Code decides what the ask comes to.
    romance: Literal["", "ask", "part"] = ""
    # Family (family.md, sections 6 to 8), on a party reading aimed at a person: a wedding asked of a partner, a
    # marriage ended, a home made with them or kept by them, a child asked of a partner, a child adopted or fostered.
    # Also: a child named (``kin_name``: the name as said), a paid carer hired or let go, a youth apprenticed (to the
    # second target), a blood price paid to an avenger, a spouse talked round, a child brought home, where a child yet
    # to be born will live when a couple parts (``child_home``: with the hero, or ``child_away``: with the partner),
    # food or a bed asked of somebody close to the hero (``meal``, ``bed``: code reads these, not the model).
    kin: Literal["", "wed", "end_marriage", "home", "keep_home", "child", "adopt", "foster", "name", "hire_carer",
                 "end_carer", "apprentice", "blood_price", "talk_round", "bring_home", "child_home",
                 "child_away", "meal", "bed"] = ""
    kin_name: str = Field(default="", max_length=60)
    animal_name: str = Field(default="", max_length=60)  # what the line names the hero's animal (living-nature.md, 5.2)
    # Money (world-economy.md, 18 and 19): what the hero does with credit, with property, and the amount the line
    # names, as said ("50 silver"); code reads the amount in the world's money.
    finance: Literal["", "borrow", "repay", "lend", "give"] = ""
    holding: Literal["", "rent_room", "rent_house", "buy_house", "buy_stall", "buy_workshop", "stock", "margin", "draw",
                     "sell", "sell_room", "sell_house", "sell_stall", "sell_workshop", "store", "fetch", "stake",
                     "cash_stake"] = ""
    money: str = Field(default="", max_length=60)
    # Work on a building, or goods brought to one, for nothing (building-and-places.md, 6.6).
    unpaid: bool = False
    # What the player calls a building they have built, and says of it (section 8.3): shown and drawn from, never obeyed.
    place_name: str = Field(default="", max_length=60)
    place_words: str = Field(default="", max_length=200)
    # The rooms it is to have besides its first (section 9.1), as the line names them; ``rooms.fitting`` reads them.
    build_rooms: str = Field(default="", max_length=120)
    # How the hero says a talk line (real-people.md, 4, version 2): one approach of this list; unset is plain. Code
    # decides what it is worth with the person; a check is a check, never a manner.
    manner: Literal["", "polite", "rude", "flattering", "flirting", "joking", "honest", "blunt", "generous", "pushy",
                    "threatening", "plain"] = ""
    # How the hero travels (travel-modes.md, section 11), as the line words it: "walk", a ride ("the horse", "drive"),
    # a line ("the ferry", "a cab"). Code matches it to the campaign's rides and lines; the words are not trusted.
    by: str = Field(default="", max_length=60)
    # What the hero does with a ride of theirs (travel-modes.md, section 12): parks it here, takes it back from where
    # it is parked, pours fuel cans into its tank, or hires it for longer (quantity: the days).
    ride_act: Literal["", "park", "take", "fill", "extend", "repair"] = ""
    # What the hero does with the passage they hold on a line (travel-modes.md, section 10): go on with it (from a
    # night stop or a held stop), rejoin it where it was stopped, or give it up.
    trip: Literal["", "go_on", "rejoin", "give_up"] = ""
    # What the hero does in a trade (professions.md, section 10); unset is making a thing. And the trade a lesson or a
    # giving up is about.
    craft: Literal["", "make", "take_apart", "improve", "study", "lesson", "pattern", "leave"] = ""
    trade: Literal["", "smithing", "carpentry", "weaving", "fine_work", "healing", "cooking", "masonry"] = ""
    # The carried material a line puts into the piece by name (5.3): "a cloak with the wyrm's scale".
    with_thing: str = Field(default="", alias="with", max_length=160)
    # A game with somebody, or a festival's contest (leisure.md, 2): what is done, the game in the line's own words
    # (``rules/leisure.game_named`` matches it to the world's), and whether the hero plainly says they cheat. The stake
    # is ``money``.
    play: Literal["", "play", "give_back", "enter", "take_part", "watch"] = ""
    game: str = Field(default="", max_length=80)
    cheat: bool = False


NO_SLOTS = ReadingSlots()


@dataclass(frozen=True)
class IntentCandidate:
    family: Family
    target_id: str | None = None
    target_kind: str | None = None
    confidence: float = 0.0
    reason: str = ""
    second_target_id: str | None = None  # the recipient of a give, the seller of a buy, a buyer of a sale
    clauses: tuple[str, ...] = field(default=())
    slots: ReadingSlots = NO_SLOTS
    asks: bool = False  # the line asks or supposes; it does not do (EV-9: "what would happen if I...")
    wonders: bool = False  # it asks nobody: the hero only weighs doing it ("should I ask him?")

    @property
    def stateful(self) -> bool:
        """Whether carrying it out would change state, as far as the reading tells: buying needs something on sale."""
        if self.family == "buy":
            return self.target_kind == "offer"
        return self.family in STATEFUL_FAMILIES


__all__ = ["MOST_AT_ONCE", "NO_SLOTS", "STATEFUL_FAMILIES", "STATUS_TOPICS", "EntityKind", "Family", "IntentCandidate",
           "ReadingSlots", "RestKind", "SceneEntity", "SceneView", "StatusTopic"]

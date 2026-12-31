"""Step 3: what the turn will do, decided from the reading and the campaign's state (roadmap §4.1).

A ``PlannedAction`` names the mechanic that owns it and what it acts on. Only the mechanics already on the
pipeline are planned here; for anything else ``plan_action`` returns ``None`` and the turn takes the older path.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import replace
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.apps.rpg.rules.finds import TELL
from app.apps.rpg.rules.health.treat import WHICH
from app.apps.rpg.rules.intent.reading import NO_SLOTS, IntentCandidate, ReadingSlots
from app.apps.rpg.rules.mechanics import PipelineMechanic



# What cannot be done while a fight is on: leaving, resting, trading, talking it over (combat.md).
_NOT_IN_A_FIGHT = frozenset({"move", "rest", "buy", "sell", "take", "drop", "give", "quest", "practice",
                             "explore", "provision", "pay", "work", "craft", "lend", "own", "steal", "ride",
                              "party", "talk", "ask", "look", "inspect", "broker", "treat", "stealth", "burn", "attempt", "game"})


LEFT_MOST = 2  # how many acts of one line wait after its first (Q-1131)


class StillToDo(BaseModel):
    """An act the line asks for after its first: its words, and its card's action ({}: not here to do it with yet)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    said: str = Field(min_length=1)
    action: dict[str, Any] = Field(default_factory=dict)


class PlannedAction(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mechanic: PipelineMechanic
    target_id: str = ""
    # How long it takes, in turns of the campaign clock.
    ticks: int = 1
    reason: str = ""
    question: str = ""
    second_target_id: str = ""  # an ability's target (the foe it is aimed at); a gift's receiver; a seller, a buyer
    options: tuple[str, ...] = ()  # a question's answers, as the commands they send (RQ-7.3)
    option_actions: tuple[dict[str, Any], ...] = ()  # and as the cards they are (EV-9), one for each
    slots: ReadingSlots = NO_SLOTS  # what the rules need of the line besides its target (EV-9)
    confirmed: bool = False  # the player went on when asked first (needs.md): set only by a card or the map, never the model
    leaving: tuple[str, ...] = ()  # the foes the player was told would strike as the hero leaves them: set only by a card
    # What the player was asked about an act of a trade and agreed to (professions.md, 6.1): set only by a card.
    agreed: tuple[str, ...] = ()
    catching: tuple[str, ...] = ()  # those of their own the player was told an area would catch: set only by a card
    for_journey: str = ""  # a buy that stocks up for the road to this place (needs.md): set only by a card
    # Going in where the hero may not be (crime-and-law.md, 6): openly (a card's "go in anyway") or sneaking (a card,
    # or a line that says to sneak in); unset, the travel asks first.
    entering: Literal["", "open", "sneak"] = ""
    # Travel modes (travel-modes.md, sections 11 and 12), set by a card, the map or code matching the line's words:
    # the means (on foot, the party's own rides, or a line); the ride the act is about (the one the hero operates on a
    # journey, or the one parked, taken, filled or extended: a row id or a ride id); a ride act (``leave``: on a
    # journey, the rides no one is left to operate are left where the hero sets out); a line, its stop and the trip
    # act; and the days a hire is extended by.
    means: Literal["", "walk", "own", "line"] = ""
    ride_id: str = ""
    ride_act: Literal["", "park", "take", "fill", "extend", "leave", "repair"] = ""
    line_id: str = ""
    stop_id: str = ""
    trip_act: Literal["", "board", "go_on", "rejoin", "call", "give_up"] = ""
    cross: str = ""  # a road a flood or a fire has closed, crossed all the same (living-nature.md, 4.4): only by a card
    days: int = 0
    # The minute a wait or a journey stops at, because a grave illness begins there (disease-and-medicine.md, section
    # 3): set only by the turn, which plays the act again up to it; never stored with the plan.
    stop_at: int | None = Field(default=None, exclude=True)
    # What else the line asks for, which this turn doesn't do (second_act.py): at most two acts, in the line's order.
    # Said with the turn, kept in the campaign (unfinished.py), and offered one after another.
    left: tuple[StillToDo, ...] = Field(default=(), max_length=LEFT_MOST, exclude_if=lambda left: not left)
    # Whether the line answers the question the game has open: as the model says, or as its words do (unfinished.py).
    answers: bool = Field(default=False, exclude_if=lambda answers: not answers)

    @field_validator("target_id", mode="before")
    @classmethod
    def _aimed_at_nothing(cls, value: Any) -> Any:
        """A reading with no target ("I buy a house") plans an act aimed at nothing."""
        return "" if value is None else value


_MEANS = frozenset({"walk", "own", "line"})
_RIDE_ACTS = frozenset({"park", "take", "fill", "extend", "leave", "repair"})
_TRIP_ACTS = frozenset({"board", "go_on", "rejoin", "call", "give_up"})


def means_fields(action: Any) -> dict[str, Any]:
    """The travel-modes fields a card or the map sends (travel-modes.md, section 11), kept only when well formed:
    what a client sends is checked here, never trusted."""
    if not isinstance(action, dict):
        return {}
    out: dict[str, Any] = {}
    if action.get("means") in _MEANS:
        out["means"] = action["means"]
    if action.get("ride_act") in _RIDE_ACTS:
        out["ride_act"] = action["ride_act"]
    if action.get("trip_act") in _TRIP_ACTS:
        out["trip_act"] = action["trip_act"]
    for key in ("ride_id", "line_id", "stop_id", "cross"):
        if isinstance(action.get(key), str) and 0 < len(action[key]) <= 120:
            out[key] = action[key]
    if isinstance(action.get("days"), int) and not isinstance(action.get("days"), bool) and 0 < action["days"] <= 30:
        out["days"] = action["days"]
    return out


def plan_action(reading: IntentCandidate, *, fighting: bool = False) -> PlannedAction | None:
    """The plan for a reading (``_plan``), carrying the reading's slots to the rule that resolves it (EV-9).
    A reading aimed at nothing ("I'd like to buy a stall") plans with an empty target, never ``None``."""
    if reading.target_id is None:
        reading = replace(reading, target_id="")
    planned = (_broker(reading.target_id, fighting) if reading.family == "broker" and reading.target_id.startswith("broker:")
               else _plan(reading, fighting=fighting))
    if planned is None or reading.slots == NO_SLOTS:
        return planned
    return planned.model_copy(update={"slots": reading.slots})


_LET_GO = re.compile(r"^\s*(?:i\s+)?(?:let\s+go(?:\s+of)?|release|stop\s+(?:holding|using|keeping\s+up)|end|drop)\b\s*(?P<what>.*?)[\s.!]*$",
                     re.IGNORECASE)


def lets_go(text: str, ability_id: str, name: str, known: Iterable[str] = ()) -> PlannedAction | None:
    """A line that lets go of the ability the hero holds ("I let go of Blink", "let go"), matched by code to what is
    held: no model reads it (edge-reactions-and-sustain.md, 4.4). ``None`` for any other line. ``known``, the names of
    the hero's abilities: one let go of while it is not held is answered so, and costs no time."""
    said = _LET_GO.match(text)
    if said is None:
        return None
    what = said.group("what").casefold().strip(" \"'")
    unheld = next((one for one in known if one.casefold() == what and one.casefold() != name.casefold()), "")
    if unheld:
        return PlannedAction(mechanic="clarify", ticks=0, reason="not_held", question=f"You are not keeping {unheld} going.")
    if not ability_id:
        return None
    bare = "let" in text.casefold() and what in {"", "it", "of it"}
    if not bare and what.removeprefix("the ").removeprefix("my ") != name.casefold():
        return None
    return PlannedAction(mechanic="let_go", target_id=ability_id, ticks=0, reason="said")


def _broker(target_id: str, fighting: bool) -> PlannedAction:
    """The hero's dealings with a broker of paid work (guilds-and-fixers.md, 6 and 8): the board, joining, leaving,
    taking, reporting, collecting. Not in a fight."""
    if fighting:
        return PlannedAction(mechanic="fight", ticks=0, reason="busy")
    return PlannedAction(mechanic="broker", target_id=target_id, ticks=0,
                         reason=target_id.removeprefix("broker:").partition(":")[0])


def _plan(reading: IntentCandidate, *, fighting: bool = False) -> PlannedAction | None:
    """The plan for a single-step reading of a mechanic the pipeline runs (one the intent call decided, or a card's);
    else ``None``. In a fight an attack at no one means the foe in front of the hero, so it is not asked about."""
    if len(reading.clauses) > 1:
        return None
    if fighting and reading.family == "attack" and not reading.target_id:
        return PlannedAction(mechanic="fight", ticks=0, reason="attack")  # "attack": the foe in front of the hero
    if reading.family == "attack" and (fighting or (reading.target_kind in {"creature", "person"} and reading.target_id)):
        # A creature the world knows or a person present, or in a fight the foe in front of the hero (combat.md).
        return PlannedAction(mechanic="fight", target_id=reading.target_id or "", ticks=0, reason="attack")
    if reading.family == "attack" and reading.slots.fight_move == "reload":  # with no fight on: it is loaded
        return PlannedAction(mechanic="fight", ticks=0, reason="attack")
    if reading.family == "wayside":  # an encounter on the road (encounters.md): in its fight, paying the toll alone
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="pay" if reading.slots.wayside == "pay" else "busy")
        return PlannedAction(mechanic="wayside", target_id=reading.target_id or "", ticks=0,
                             reason=reading.slots.wayside or "help")
    if fighting and (reading.family == "pay" or (reading.family == "lend" and reading.slots.finance in {"give", "repay"})):
        # Coin handed over to those who bar the way ("I pay them the 6 credits", read as a debt repaid) is their toll.
        return PlannedAction(mechanic="fight", ticks=0, reason="pay")
    if reading.family == "ability" and reading.target_id:
        # In a fight, aimed at a foe present (to open one), or with no fight on: the ability rule's (combat.md).
        return PlannedAction(mechanic="ability", target_id=reading.target_id, ticks=0,
                             second_target_id=reading.second_target_id or "",
                             reason="in_fight" if fighting else "opening" if reading.second_target_id else "out_of_fight")
    if not fighting and reading.family == "grow":  # the hero's growth (ability-trees.md)
        if reading.slots.choice.partition(":")[0] in {"install", "remove", "respec"}:
            # An augment installed or taken out, or a respec: a service of someone here, for money and time.
            return PlannedAction(mechanic="growth_service", second_target_id=reading.second_target_id or "", ticks=0,
                                 reason="growth_service")
        if reading.slots.choice.startswith("learn:"):  # a power taught by someone here (powers.md, section 9)
            return PlannedAction(mechanic="learn_power", ticks=0, reason="learn_power")
        return PlannedAction(mechanic="grow", ticks=0, reason="growth")  # points spent
    if reading.family == "law" and reading.target_id.startswith("law:"):
        # The hero's dealings with the law (crime-and-law.md, 9, 10): at an arrest, going quietly or a bribe is
        # the fight rule's; else the law rule's (paying, turning oneself in, the cells' choices).
        choice = reading.target_id.removeprefix("law:")
        if fighting and choice in {"go_quietly", "bribe", "ask_hearing"}:
            return PlannedAction(mechanic="fight", ticks=0, reason=choice)
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="law", target_id=reading.target_id, ticks=0, reason=choice)
    if reading.family == "politics" and reading.target_id.startswith("politics:"):
        # The hero works on a polity (politics.md, 18): petitions, favours, bribes, backing; never mid-fight.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="politics", target_id=reading.target_id, ticks=0,
                             reason=reading.target_id.removeprefix("politics:").partition(":")[0])
    if reading.family == "build" and reading.target_id.startswith("build:"):
        # A building being mended or put up (building-and-places.md, 6.6): hours on it are ``work`` like any other.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        verb = reading.target_id.removeprefix("build:").partition(":")[0]
        return PlannedAction(mechanic="work" if verb == "work" else "build", target_id=reading.target_id, ticks=0,
                             second_target_id=reading.second_target_id or "", reason=verb)
    if reading.family == "word" and reading.target_id.startswith("word:"):
        # The hero's hand in word (news-and-reputation.md, 9): claim, boast, deny, a tale, carrying word, a crier.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="word", target_id=reading.target_id, ticks=0,
                             reason=reading.target_id.removeprefix("word:").partition(":")[0])
    if reading.family == "undertaking" and reading.target_id.startswith("um|"):
        # A hand in what someone is up to (undertakings.md, 9): the card's moves, read from typed words.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="undertaking", target_id=reading.target_id, ticks=0,
                             reason=reading.target_id.split("|")[1] if "|" in reading.target_id else "")
    if reading.family == "settle":
        # What the hero does about a deep quest's questions (deep-quests.md, 4): the log's buttons, in typed words.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="settle", target_id=reading.target_id, ticks=0,
                             reason=reading.target_id.partition("|")[0])
    if reading.family == "rite" and reading.target_id.startswith("funeral:"):
        # A death's funeral, listed with the acts of faith; attending it is family's act (belief-and-culture.md, 11).
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="kin", target_id=reading.target_id.removeprefix("funeral:"), ticks=0,
                             reason="funeral")
    if reading.family == "rite" and reading.target_id.startswith("rite:"):
        # An act of faith (belief-and-culture.md, 6): prayer, offering, service, initiation, renouncing, confession,
        # a penance accepted, a pilgrimage begun; never mid-fight.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="rite", target_id=reading.target_id, ticks=0,
                             reason=reading.target_id.removeprefix("rite:").partition(":")[0])
    if reading.family == "stealth" and reading.target_id.startswith("guise:"):
        # Covering who one is, or showing one's face again (stealth-and-intrigue.md, 4): never mid-fight.
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="stealth", target_id=reading.target_id, ticks=0, reason="guise")
    if reading.family == "stealth" and reading.target_id.startswith("free:"):
        # Getting somebody held here out: their price, talk, a dress, the lock or a fight (the same, 15).
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        return PlannedAction(mechanic="stealth", target_id=reading.target_id, ticks=0, reason="free")
    if reading.family == "stealth" and reading.target_id:
        # Hiding, coming out of it, or going after somebody unseen (the same, 10 and 11).
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason="busy")
        if reading.target_id in {"hide", "hide:out"}:
            return PlannedAction(mechanic="stealth", target_id=reading.target_id, ticks=0, reason="hide")
        return PlannedAction(mechanic="stealth", target_id=f"follow:{reading.target_id}", ticks=0, reason="follow")
    if not fighting and (reading.family == "steal" or (reading.family == "check" and reading.reason == "check:steal")):
        # A pocket or a stall (crime-and-law.md, 6 and 7): the crime rules own the try and what it comes to.
        if not reading.target_id:
            return PlannedAction(mechanic="clarify", ticks=0, reason="steal_without_target",
                                 question="What do you want to take, or from whom?")
        return PlannedAction(mechanic="steal", target_id=reading.target_id, ticks=0, reason="steal")
    if not fighting and reading.family == "burn":  # a building set on fire (building-and-places.md, 4.2)
        return PlannedAction(mechanic="burn", target_id=reading.target_id or "", ticks=0, reason="burn")
    if reading.family == "animal" and reading.target_id.startswith("animal:") or reading.reason == "check:handle":
        # A beast won with food, or the hero's own animal (living-nature.md, 5.2): in a fight, only the food held out to
        # the foe before any blow.
        verb = "handle" if reading.family == "check" else reading.target_id.removeprefix("animal:")
        if fighting:
            return PlannedAction(mechanic="fight", ticks=0, reason=verb if verb == "handle" else "busy")
        return PlannedAction(mechanic="animal", target_id=f"animal:{verb}", ticks=0, reason=verb)
    if not fighting and reading.family == "check" and reading.reason == "check:medicine" and not reading.slots.step:
        return PlannedAction(mechanic="treat", target_id=reading.target_id or "", ticks=0, reason="examine")
    if not fighting and reading.family == "check" and reading.reason.startswith("check:"):
        # A try decided by a roll (checks.md); in a fight it is no time for it.
        return PlannedAction(mechanic="check", target_id=reading.target_id or "", ticks=1,
                             reason=reading.reason.removeprefix("check:"))
    if not fighting and reading.family == "manipulate" and reading.reason == "searches":
        return PlannedAction(mechanic="check", target_id=reading.target_id or "", ticks=1, reason="search")
    if fighting and reading.family == "check" and reading.reason in {"check:sneak", "check:persuade", "check:intimidate",
                                                                            "check:deceive"}:
        # Before blows are traded, slipping past or talking the foe down (encounters.md): the fight rule's to judge.
        return PlannedAction(mechanic="fight", ticks=0, reason=reading.reason.removeprefix("check:"))
    if fighting and reading.family == "talk" and reading.slots.manner == "threatening" and not reading.asks:
        # A threat spoken to those who bar the way, read as talk, is the same try to talk them down.
        return PlannedAction(mechanic="fight", ticks=0, reason="intimidate")
    if reading.family == "defend" and fighting:  # aimed at one of the party: guarding them (EV-2)
        return PlannedAction(mechanic="fight", target_id=reading.target_id or "", ticks=0, reason="defend")
    if fighting and reading.family == "wait":  # holding back: the turn ends (action-points.md, 4)
        return PlannedAction(mechanic="fight", ticks=0, reason="end_turn")
    if fighting and reading.family in {"equip", "unequip"} and reading.target_kind == "item" and reading.target_id:
        return PlannedAction(mechanic=reading.family, target_id=reading.target_id, ticks=0, reason="in_fight")
    if fighting and reading.family == "order" and reading.target_kind == "person" and reading.target_id:
        # A companion's order in a fight ("Liora, flank it"): the companion rule's, and the fight reads it (EV-2).
        return PlannedAction(mechanic="order", target_id=reading.target_id, ticks=0, reason=reading.reason,
                             second_target_id=reading.second_target_id or "")  # whom they guard, or strike
    if reading.family == "flee" and fighting:
        return PlannedAction(mechanic="fight", ticks=0, reason="flee")
    if fighting and reading.family == "use_item" and reading.target_kind == "item" and reading.target_id:
        # Something carried, used in the fight: the hero's turn, and then everyone else's (combat.md).
        return PlannedAction(mechanic="use_item", target_id=reading.target_id, ticks=0, reason="in_fight",
                             second_target_id=reading.second_target_id or "")  # whom a bomb is thrown at, or what heals is used on
    if fighting and reading.family == "use_item":  # nothing carried by that name (the playtest: the last potion gone)
        return PlannedAction(mechanic="fight", ticks=0, reason="nothing_to_use")
    if fighting and (reading.family in {"look", "inspect"} and reading.target_kind in {"", "creature", "person"}
                     or reading.reason == "check:recall_lore" and reading.target_kind == "creature"):
        return PlannedAction(mechanic="fight", ticks=0, reason="sizing_up")  # how it stands, at no cost
    if fighting and reading.family in _NOT_IN_A_FIGHT:
        return PlannedAction(mechanic="fight", ticks=0, reason="busy")  # the game says no: the fight goes on
    if fighting and reading.family != "status":
        return None  # a move the grammar does not name; abilities and orders in a fight are RQ-2.6 part 2's
    if reading.family == "pay" and reading.target_kind == "ask" and reading.target_id:
        # Paying what a person asks (real-people.md, 2): the trade rule takes the coin.
        return PlannedAction(mechanic="trade", target_id=reading.target_id, ticks=0, reason="pay")
    if reading.family in {"buy", "sell"}:  # the offer or thing, and the seller or buyer, the reading named
        return PlannedAction(mechanic="trade", target_id=reading.target_id or "",
                             second_target_id=reading.second_target_id or "", reason=reading.family)
    if reading.family == "attempt":  # what no rule covers, named so by the reading and never guessed from its absence
        return None if reading.asks else PlannedAction(mechanic="act", ticks=1, reason="free_action")
    if reading.family == "look":
        return PlannedAction(mechanic="look", target_id=reading.target_id or "", reason=reading.reason)
    if reading.family == "inspect" and reading.target_id:  # a close look at something here, told by what it is
        return PlannedAction(mechanic="look", target_id=reading.target_id, reason=reading.reason)
    if reading.family in {"decline", "talk"} and {"declined", "remarked"} & set(reading.slots.status):
        return PlannedAction(mechanic="status", ticks=0, reason=reading.reason)  # to no one: nothing is done
    if reading.family == "decline":  # "no thanks": said to the one who offered, or to whoever the hero talks with
        return PlannedAction(mechanic="talk", target_id=(reading.target_id or "") if reading.target_kind == "person" else "",
                             ticks=0, reason=reading.reason)
    if reading.family == "ask" and reading.reason == "asks_about_thing" and reading.second_target_id:
        # Asked aloud about a thing: whoever answers it (the grammar's), about it.
        return PlannedAction(mechanic="talk", target_id=reading.second_target_id, ticks=0, reason=reading.reason)
    if reading.family == "move" and reading.slots.trip:  # the passage the hero holds (travel-modes.md, section 10)
        return PlannedAction(mechanic="travel", target_id=reading.target_id or "", reason=reading.reason,
                             means="line", trip_act=reading.slots.trip)
    if reading.family == "move" and reading.target_kind == "place" and reading.target_id:
        sneaking = reading.reason == "check:sneak"
        return PlannedAction(mechanic="travel", target_id=reading.target_id, reason=reading.reason,
                             entering="sneak" if sneaking else "", slots=reading.slots if sneaking else NO_SLOTS)
    if (reading.family in {"use_item", "drop", "take", "equip", "unequip"} and reading.target_kind == "item"
            and reading.target_id):
        return PlannedAction(mechanic=reading.family, target_id=reading.target_id, ticks=0, reason=reading.reason,
                             second_target_id=(reading.second_target_id or "") if reading.family == "use_item" else "")
    if reading.family == "give" and reading.target_kind == "item" and reading.target_id:
        return PlannedAction(mechanic="give", target_id=reading.target_id, second_target_id=reading.second_target_id or "",
                             ticks=0, reason=reading.reason)
    if reading.family == "quest" and reading.target_kind == "quest":
        return PlannedAction(mechanic="quest", target_id=reading.target_id or "", ticks=0, reason=reading.reason)
    if reading.family == "practice" and reading.target_kind == "skill":
        return PlannedAction(mechanic="practice", target_id=reading.target_id or "", ticks=0, reason=reading.reason)
    if reading.family == "status":
        return PlannedAction(mechanic="status", ticks=0, reason=reading.reason)
    if reading.family == "party" and not reading.target_id and reading.slots.kin == "home":
        return PlannedAction(mechanic="kin", target_id="", ticks=0, reason="home")  # the hero's own home (family.md, 7)
    if reading.family == "party" and reading.target_kind == "person" and reading.target_id and reading.slots.kin:
        return PlannedAction(mechanic="kin", target_id=reading.target_id, ticks=0,  # family.md, 6 to 8
                             second_target_id=reading.second_target_id or "",
                             reason=f"name:{reading.slots.kin_name}" if reading.slots.kin == "name" else reading.slots.kin)
    if reading.family == "party" and reading.target_kind == "person" and reading.target_id and reading.slots.romance:
        return PlannedAction(mechanic="romance", target_id=reading.target_id, ticks=0,
                             reason=f"romance_{reading.slots.romance}")  # party.md, 10
    if reading.family in {"party", "order"} and reading.target_kind == "person" and reading.target_id:
        reason = ("party_leave" if reading.family == "party" and reading.slots.parting
                  else f"ultimatum_{reading.slots.ultimatum}" if reading.family == "party" and reading.slots.ultimatum
                  else reading.reason)
        return PlannedAction(mechanic=reading.family, target_id=reading.target_id, ticks=0, reason=reason,
                             second_target_id=(reading.second_target_id or "") if reading.family == "order" else "")
    if reading.family == "ask" and reading.reason == "asks_hypothetical":
        # A question about what would happen is speech, whatever it is about (RQ-3.2): asked of the person it
        # names, else of whoever the hero is talking with.
        return PlannedAction(mechanic="talk", target_id=(reading.target_id or "") if reading.target_kind == "person" else "",
                             ticks=0, reason=reading.reason)
    if reading.family == "talk" and not (reading.asks or reading.slots.step or reading.slots.claim):
        told = next((topic for topic in reading.slots.topics if topic.startswith(TELL)), "")
        if told:  # somebody told what became of it (finds-and-old-stories.md, 5.1); asking about it is only talk
            return PlannedAction(mechanic="tell_story", target_id=reading.target_id or "", second_target_id=told, ticks=0,
                                 reason=reading.reason)
    if reading.family in {"talk", "ask"} and (reading.target_kind == "person" or not reading.target_id):
        # Someone named, or the one the hero is talking to; whether anyone present is, is the dialogue's to say.
        return PlannedAction(mechanic="talk", target_id=reading.target_id or "", ticks=0, reason=reading.reason)
    if reading.family in {"rest", "wait"} and (reading.slots.days or reading.slots.days_until or reading.slots.pass_to is not None):
        return PlannedAction(mechanic="days_pass", ticks=0, reason=reading.reason)
    if reading.family == "rest" or (reading.family == "wait" and reading.slots.rest in {"sleep", "camp"}):
        # "I sleep until morning" is read as a wait that names its hour as often as a rest (the playtest): it is a sleep.
        return PlannedAction(mechanic="rest", ticks=0, reason=reading.reason)
    if reading.family == "wait":
        return PlannedAction(mechanic="wait", ticks=3, reason=reading.reason)  # a while: half an hour
    if reading.family == "ride":  # a ride of the hero's parked, taken back, filled or kept longer (travel-modes.md, 12)
        if reading.slots.ride_act:
            return PlannedAction(mechanic="ride", target_id=reading.target_id or "", ride_id=reading.target_id or "",
                                 ride_act=reading.slots.ride_act, days=reading.slots.quantity or 0, ticks=0,
                                 reason=reading.slots.ride_act)
        return PlannedAction(mechanic="clarify", ticks=0, reason="ride_without_act",
                             question="Do you park it here, take it back, fill its tank, keep it hired longer, or have it mended?")
    if reading.family == "treat":  # care for the hurt and ill (disease-and-medicine.md, 5)
        if reading.slots.treatment:
            return PlannedAction(mechanic="treat", target_id=reading.target_id or "", ticks=0,
                                 second_target_id=reading.second_target_id or "", reason=reading.slots.treatment)

        return PlannedAction(mechanic="clarify", ticks=0, reason="treat_without_kind", question=WHICH)
    if reading.family == "provision":  # forage, fill, boil (needs.md); which of them, asked when the reading lacks it
        if reading.slots.provision:
            return PlannedAction(mechanic="provision", ticks=0, reason=reading.slots.provision, slots=reading.slots)
        return PlannedAction(mechanic="clarify", ticks=0, reason="provision_without_kind",
                             question="Do you look for food, look for water, fill your waterskin or boil its water?")
    if reading.family == "explore" and reading.slots.forecast and reading.target_kind != "creature":
        return PlannedAction(mechanic="explore", ticks=0, reason="forecast")  # reading the sky (weather, 2.8, Q-275)
    if reading.family == "explore" and (reading.slots.hunt or reading.target_kind == "creature"):
        # a hunt for a creature to fight, the one named if any (enemies.md, 15, Q-193)
        return PlannedAction(mechanic="explore", target_id=reading.target_id if reading.target_kind == "creature" else "",
                             ticks=0, reason="hunt")
    if reading.family == "work":  # paid work here (world-economy.md, 13): the hours, when the line says
        return PlannedAction(mechanic="work", ticks=0, reason=reading.reason)
    if reading.family == "craft":  # an act of a trade (world-economy.md, 14; professions.md)
        from app.apps.rpg.session.turn import crafts

        return crafts.planned(reading)
    if reading.family == "game":  # a game with somebody, or a festival's contest (leisure.md)
        return PlannedAction(mechanic="game", target_id=reading.target_id or "", ticks=0,
                             reason=reading.slots.play or "play")
    if reading.family == "lend":  # borrowing, repaying, lending (world-economy.md, 18)
        if not reading.slots.finance:
            return PlannedAction(mechanic="clarify", ticks=0, reason="lend_without_kind",
                                 question="Do you want to borrow, repay a debt, lend money or give it away?")
        return PlannedAction(mechanic="lend", target_id=reading.target_id, ticks=0, reason=reading.reason)
    if reading.family == "own":  # property, business and stakes (world-economy.md, 19)
        if not reading.slots.holding:
            return PlannedAction(mechanic="clarify", ticks=0, reason="own_without_kind",
                                 question="Do you want to rent, buy, stock or sell property, or take a stake?")
        return PlannedAction(mechanic="own", target_id=reading.target_id, ticks=0, reason=reading.reason)
    if reading.family == "explore":  # a search of the area for what is hidden (EV-10)
        return PlannedAction(mechanic="explore", ticks=0, reason=reading.reason)
    return None


__all__ = ["PipelineMechanic", "PlannedAction", "lets_go", "plan_action"]

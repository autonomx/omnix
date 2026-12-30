"""The turn's mechanics, one row each: the rule that owns it, how a turn of it is named to clients and saves, and what
the rules that apply to every turn (the law, a sickbed, the story's pace, a guise, the journal) make of it.

A new mechanic is a name here, its row, and its resolver (``session/turn/resolution.RESOLVERS``); nothing else lists the
mechanics (``test_mechanic_owners.py`` holds the three to one another). Data alone: this module imports no rule."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Mapping

# ``clarify``: the command is unclear whatever is going on, so the turn ends with the game's question.
PipelineMechanic = Literal["look", "wait", "clarify", "travel", "trade", "use_item", "drop", "give", "take", "rest", "days_pass",
                           "quest", "practice", "status", "party", "order", "talk", "fight", "equip", "unequip",
                           "ability", "let_go", "hotbar", "check", "grow", "growth_service", "learn_power", "rewind",
                           "set_aside",
                           "act", "note_preference", "explore", "settings", "provision", "wayside", "story_arc",
                           "romance", "work", "craft", "lend", "own", "steal", "law", "ride", "broker", "politics",
                           "kin", "word", "rite", "undertaking", "spare", "stealth", "treat", "settle", "life_story",
                           "build", "burn", "game", "animal", "tell_story"]
Pace = Literal["idle", "neither", "busy"]
Fooled = Literal["yes", "no", "part", "nobody"]


@dataclass(frozen=True)
class Mechanic:
    owner: str  # the module under ``app.apps.rpg`` whose rule decides it
    action: str  # the outcome's ``action_type``: clients and saved turns go by it
    family: str  # the outcome's ``semantic_family``
    # What a turn of it is to the story's pace when nothing meaningful came of it (``rules/direction.py``): ``idle``, play
    # stands still; ``neither``, housekeeping that is no play at all; ``busy``, the hero is doing something.
    pace: Pace
    # What somebody who takes the hero for somebody else says to it (``rules/intrigue/gate.py``): ``yes`` (they deal with
    # whoever they see), ``no``, ``part`` (the acts of it in ``gate.REFUSED`` and no other), or ``nobody`` (it is done to
    # nobody, or only to one who travels with the hero).
    fooled: Fooled
    in_the_world: bool = True  # False: the game's own business; nobody saw it, and nothing comes of it
    only_shows: bool = False  # what it shows the player is no part of the hero's account of the day
    before_the_law: bool = False  # the law's reach does not wait for it (crime-and-law.md, 9)
    in_the_cells: bool = False  # open to a hero in the cells, besides the law's own choices (crime-and-law.md, 10)
    never_at_a_minor: bool = False  # never aimed at a child or a youth (family.md, section 4, Q-387)
    exerts: bool = False  # too much for a hero ill in bed (disease-and-medicine.md, section 8)
    # An act that may take hours, a sleep among them: nobody begins it where they know a flood or a fire is coming
    # (living-nature.md, 4.4). What takes hours for another reason (a road, a fight lost, the cells) isn't one, and a
    # wait is always allowed.
    takes_hours: bool = False
    unseen: bool = False  # can be done without coming out of hiding (stealth-and-intrigue.md, 10)


MECHANICS: Mapping[str, Mechanic] = {
    "look": Mechanic("session.turn.resolvers", "observe", "observation", "idle", "yes",
                      only_shows=True, before_the_law=True, in_the_cells=True),
    "wait": Mechanic("session.turn.resolvers", "ambient_wait", "ambient", "idle", "nobody", unseen=True),
    "clarify": Mechanic("session.turn.resolvers", "clarification", "clarification", "idle", "nobody",
                         in_the_world=False, before_the_law=True, in_the_cells=True),
    "travel": Mechanic("session.turn.travel", "travel", "travel", "busy", "nobody"),
    "trade": Mechanic("rules.economy.trade", "trade", "commerce", "busy", "part"),
    "use_item": Mechanic("rules.interactions.items", "use_item", "inventory", "busy", "yes"),
    "drop": Mechanic("rules.interactions.items", "drop_item", "inventory", "neither", "nobody"),
    "give": Mechanic("rules.interactions.items", "give_item", "inventory", "busy", "yes"),
    "take": Mechanic("rules.interactions.items", "pick_up_item", "inventory", "busy", "nobody"),
    "rest": Mechanic("rules.rest", "rest", "survival", "busy", "nobody", takes_hours=True),
    # up to seven days in one line, or thirty until something waited for (after-hollowmere-plan.md, 2)
    "days_pass": Mechanic("rules.days", "days_pass", "survival", "busy", "nobody"),
    "quest": Mechanic("rules.player.requests", "quest_accept", "quest", "busy", "part"),
    "practice": Mechanic("rules.player.requests", "skill_practice", "progression", "busy", "nobody", takes_hours=True),
    "status": Mechanic("rules.player.requests", "status_report", "status", "neither", "nobody",
                        only_shows=True, before_the_law=True, in_the_cells=True),
    "party": Mechanic("rules.party.join", "party", "party", "busy", "no", never_at_a_minor=True),
    "order": Mechanic("rules.party.orders", "companion_order", "party", "busy", "nobody"),
    "talk": Mechanic("rules.dialogue.plan", "npc_interpretive_dialogue", "social", "busy", "yes", in_the_cells=True),
    "fight": Mechanic("rules.combat.fight", "attack", "combat", "busy", "yes", never_at_a_minor=True),
    "equip": Mechanic("rules.interactions.items", "equip_item", "inventory", "neither", "nobody"),
    "unequip": Mechanic("rules.interactions.items", "unequip_item", "inventory", "neither", "nobody"),
    "ability": Mechanic("rules.ability_use", "use_ability", "combat", "busy", "yes",
                         never_at_a_minor=True, takes_hours=True),
    "let_go": Mechanic("rules.held_abilities", "let_go_of_ability", "combat", "neither", "nobody",
                        in_the_world=False, before_the_law=True, in_the_cells=True),
    "hotbar": Mechanic("rules.ability_use", "hotbar_slot", "loadout", "neither", "nobody",
                        in_the_world=False, before_the_law=True, in_the_cells=True),
    "check": Mechanic("rules.checks", "skill_check", "check", "busy", "part"),
    "grow": Mechanic("rules.player.progression", "growth", "progression", "neither", "nobody",
                      in_the_world=False, only_shows=True, before_the_law=True, in_the_cells=True),
    # an augment or a respec (ability-trees.md)
    "growth_service": Mechanic("rules.player.services", "growth_service", "progression", "busy", "no",
                                takes_hours=True),
    # a power learned from a teacher (powers.md, 9)
    "learn_power": Mechanic("rules.powers.learning", "learn_power", "progression", "busy", "no", takes_hours=True),
    "rewind": Mechanic("session.turn.rewind", "rewind", "meta", "neither", "nobody",
                        in_the_world=False, only_shows=True, before_the_law=True, in_the_cells=True),
    # the open question, or the acts of a line that wait, let go of (after-hollowmere-plan.md, 1)
    "set_aside": Mechanic("session.turn.answering", "set_aside", "meta", "neither", "nobody",
                           in_the_world=False, only_shows=True, before_the_law=True, in_the_cells=True),
    # an attempt: no rule of the game decides it
    "act": Mechanic("session.turn.unplayed", "free_action", "action", "busy", "nobody", in_the_cells=True),
    # a wish the game master's panel offered (EV-0)
    "note_preference": Mechanic("rules.direction", "preference", "meta", "neither", "nobody",
                                 in_the_world=False, only_shows=True, before_the_law=True, in_the_cells=True),
    # a search for what is hidden (EV-10)
    "explore": Mechanic("rules.exploration", "explore", "exploration", "busy", "nobody"),
    # the campaign's settings, from the Settings panel (settings.md)
    "settings": Mechanic("rules.settings", "settings", "meta", "neither", "nobody",
                          in_the_world=False, only_shows=True, before_the_law=True, in_the_cells=True),
    # foraging, filling, boiling (needs.md)
    "provision": Mechanic("rules.survival", "provision", "survival", "busy", "nobody"),
    # the hero's choice about an encounter on the road (encounters.md)
    "wayside": Mechanic("rules.wayside", "wayside_encounter", "encounter", "busy", "yes"),
    # a story thread's Retry, Let it go, Begin, Decline (main-story.md)
    "story_arc": Mechanic("rules.arc.choices", "story_arc", "meta", "neither", "nobody",
                           in_the_world=False, only_shows=True),
    # asking for more, or ending it (party.md, 10)
    "romance": Mechanic("rules.party.romance", "romance", "social", "busy", "no", never_at_a_minor=True),
    # paid work for an employer here (world-economy.md, 13)
    "work": Mechanic("rules.economy.livelihood", "work", "commerce", "busy", "nobody", exerts=True, takes_hours=True),
    # an item made from trade goods (world-economy.md, 14)
    "craft": Mechanic("rules.economy.crafting", "craft", "commerce", "busy", "part", exerts=True, takes_hours=True),
    # borrowing, repaying, lending (world-economy.md, 18)
    "lend": Mechanic("rules.economy.credit", "lend", "commerce", "busy", "no"),
    # property, business and stakes (world-economy.md, 19)
    "own": Mechanic("rules.economy.property", "own", "commerce", "busy", "no"),
    # a pocket or a stall (crime-and-law.md, 6 and 7)
    "steal": Mechanic("rules.crime.steal", "steal", "crime", "busy", "yes",
                       never_at_a_minor=True, exerts=True, unseen=True),
    # paying, turning oneself in, the cells (crime-and-law.md, 9, 10)
    "law": Mechanic("rules.crime.dealings", "law", "crime", "busy", "yes", in_the_cells=True),
    # a ride parked, taken back, filled or kept hired (travel-modes.md, 12)
    "ride": Mechanic("rules.ride_acts", "ride", "travel", "busy", "yes"),
    # joining, leaving, taking, reporting, collecting (guilds-and-fixers.md, 9)
    "broker": Mechanic("rules.brokers.dealings", "broker", "quest", "busy", "part"),
    # petitions, favours, bribes, backing, government (politics.md, 18, 19)
    "politics": Mechanic("rules.politics.acts", "politics", "politics", "busy", "no"),
    # weddings, a marriage's end, a home, children (family.md, 6 to 8)
    "kin": Mechanic("rules.family.acts", "kin", "social", "busy", "no"),
    # claim, boast, deny, tales, carry, crier (news-and-reputation.md, 9)
    "word": Mechanic("rules.word.tales", "word", "social", "busy", "yes"),
    # acts of faith (belief-and-culture.md, 6)
    "rite": Mechanic("rules.belief.acts", "rite", "faith", "busy", "no", takes_hours=True),
    # listening closer to a plan (undertakings.md, 8)
    "undertaking": Mechanic("rules.undertakings.finding", "undertaking", "social", "busy", "part"),
    # one who yielded, let go by choice (conduct-and-character.md, 3)
    "spare": Mechanic("rules.combat.yielded", "spare", "combat", "busy", "yes"),
    # guises, hiding, following, freeing (stealth-and-intrigue.md, 16)
    "stealth": Mechanic("rules.intrigue.moves", "stealth", "stealth", "busy", "yes", unseen=True),
    # care by the hero's hands or a healer's (disease-and-medicine.md, 5)
    "treat": Mechanic("rules.health.treat", "treat", "survival", "busy", "yes", in_the_cells=True),
    # a deep quest's ending, let lie, looked into (deep-quests.md)
    "settle": Mechanic("rules.quest.matters", "quest_settle", "quest", "busy", "part"),
    # a person's story followed, or no longer (life-stories.md)
    "life_story": Mechanic("rules.life_stories.turns", "life_story", "meta", "neither", "nobody",
                            in_the_world=False, only_shows=True),
    # a hand in a building's repair (building-and-places.md, 6.6)
    "build": Mechanic("rules.places.dealings", "build", "commerce", "busy", "no", takes_hours=True),
    "burn": Mechanic("rules.crime.arson", "burn", "crime", "busy", "yes", exerts=True),
    # a game, a stake given back, a festival's contest (leisure.md, 3)
    "game": Mechanic("rules.leisure", "game", "social", "busy", "yes", exerts=True),
    # a beast won with food, and the hero's own (living-nature.md, 5)
    "animal": Mechanic("rules.nature.animals", "animal", "survival", "busy", "nobody"),
    # an old story told to somebody it matters to (finds-and-old-stories.md)
    "tell_story": Mechanic("rules.finds", "tell_story", "social", "busy", "yes", in_the_cells=True),
}


__all__ = ["Fooled", "MECHANICS", "Mechanic", "Pace", "PipelineMechanic"]

"""RQ-2.9 (roadmap §4.3): one owner per mechanic, and one writer per state section.

Each mechanic on the turn pipeline has one rule that owns it (``MECHANIC_OWNERS``). Every change of the closed
vocabulary writes only the document sections it is declared to (``CHANGE_WRITES``), as the sections themselves name
their paths (``SECTION_PATHS``); a change that writes another section, or a path no section owns, fails here, so a
second writer of a section has to be declared. Writes outside the reducer on the turn path are AL019's.
"""
from __future__ import annotations

import ast
import gzip
import importlib
import json
from pathlib import Path
from typing import get_args

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.changes import CHANGE_TYPES
from app.apps.rpg.foundation.state.extract import CHANGE_SECTIONS
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import SECTION_PATHS
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.session.turn.planning import PipelineMechanic
from .intrigue_examples import intrigue_examples

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
A_POWER = {"ability_id": "a:sting", "name": "Sting", "power": "spark", "told": {"harm": "sparks"}}
TURN_PACKAGE = Path(__file__).resolve().parents[3] / "app" / "apps" / "rpg" / "session" / "turn"

MECHANIC_OWNERS = {
    "look": "app.apps.rpg.session.turn.resolvers", "wait": "app.apps.rpg.session.turn.resolvers",
    "clarify": "app.apps.rpg.session.turn.resolvers", "travel": "app.apps.rpg.session.turn.travel",
    "trade": "app.apps.rpg.rules.economy.trade", "use_item": "app.apps.rpg.rules.interactions.items",
    "drop": "app.apps.rpg.rules.interactions.items", "take": "app.apps.rpg.rules.interactions.items",
    "give": "app.apps.rpg.rules.interactions.items",
    "equip": "app.apps.rpg.rules.interactions.items", "unequip": "app.apps.rpg.rules.interactions.items",
    "rest": "app.apps.rpg.rules.rest", "quest": "app.apps.rpg.rules.player.requests",
    "practice": "app.apps.rpg.rules.player.requests", "status": "app.apps.rpg.rules.player.requests",
    "party": "app.apps.rpg.rules.party.join", "order": "app.apps.rpg.rules.party.orders",
    "romance": "app.apps.rpg.rules.party.romance",  # asking for more, or ending it (party.md, 10)
    "talk": "app.apps.rpg.rules.dialogue.plan", "fight": "app.apps.rpg.rules.combat.fight",
    "ability": "app.apps.rpg.rules.ability_use", "hotbar": "app.apps.rpg.rules.ability_use",
    "let_go": "app.apps.rpg.rules.held_abilities",
    "check": "app.apps.rpg.rules.checks",
    "grow": "app.apps.rpg.rules.player.progression", "rewind": "app.apps.rpg.session.turn.rewind",
    "growth_service": "app.apps.rpg.rules.player.services",  # an augment or a respec (ability-trees.md)
    "learn_power": "app.apps.rpg.rules.powers.learning",  # a power learned from a teacher (powers.md, 9)
    "note_preference": "app.apps.rpg.rules.direction",  # a wish the game master's panel offered (EV-0)
    "explore": "app.apps.rpg.rules.exploration",  # a search for what is hidden (EV-10)
    "provision": "app.apps.rpg.rules.survival",  # foraging, filling, boiling (needs.md)
    "ride": "app.apps.rpg.rules.ride_acts",  # a ride parked, taken back, filled or kept hired (travel-modes.md, 12)
    "act": "app.apps.rpg.session.turn.resolution",  # a free action: no rule of the game decides it
    "settings": "app.apps.rpg.rules.settings",  # the campaign's settings, from the Settings panel (settings.md)
    "wayside": "app.apps.rpg.rules.wayside",  # the hero's choice about an encounter on the road (encounters.md)
    "story_arc": "app.apps.rpg.rules.arc.choices",  # a story thread's Retry, Let it go, Begin, Decline (main-story.md)
    "undertaking": "app.apps.rpg.rules.undertakings.finding",  # listening closer to a plan (undertakings.md, 8)
    "work": "app.apps.rpg.rules.economy.livelihood",  # paid work for an employer here (world-economy.md, 13)
    "craft": "app.apps.rpg.rules.economy.crafting",  # an item made from trade goods (world-economy.md, 14)
    "lend": "app.apps.rpg.rules.economy.credit",  # borrowing, repaying, lending (world-economy.md, 18)
    "own": "app.apps.rpg.rules.economy.property",  # property, business and stakes (world-economy.md, 19)
    "steal": "app.apps.rpg.rules.crime.steal",  # a pocket or a stall (crime-and-law.md, 6 and 7)
    "law": "app.apps.rpg.rules.crime.dealings",  # paying, turning oneself in, the cells (crime-and-law.md, 9, 10)
    # a broker of paid work: joining, leaving, taking, reporting, collecting (guilds-and-fixers.md, 9)
    "broker": "app.apps.rpg.rules.brokers.dealings",
    "politics": "app.apps.rpg.rules.politics.acts",  # petitions, favours, bribes, backing, government (18, 19)
    "kin": "app.apps.rpg.rules.family.acts",  # weddings, a marriage's end, a home, children (family.md, 6 to 8)
    "word": "app.apps.rpg.rules.word.tales",  # claim, boast, deny, tales, carry, crier (news-and-reputation.md, 9)
    "rite": "app.apps.rpg.rules.belief.acts",  # acts of faith (belief-and-culture.md, 6)
    "stealth": "app.apps.rpg.rules.intrigue.moves",  # guises, hiding, following, freeing (stealth-and-intrigue.md, 16)
    "spare": "app.apps.rpg.rules.combat.yielded",  # one who yielded, let go by choice (conduct-and-character.md, 3)
}
# The world tick's own rules (step 6): people's days, and the beats of their goals (EV-4).
TICK_OWNERS = ("app.apps.rpg.rules.routines",
               "app.apps.rpg.rules.arc.clock",  # the story threads' clocks, dormancy and fading (main-story.md)
               "app.apps.rpg.rules.party.upkeep",  # the party's day: hirelings' wages (party.md, 4)
               "app.apps.rpg.rules.economy.world",  # every market's day (world-economy.md, 8)
               "app.apps.rpg.rules.economy.carrying",  # the hero's animals' upkeep, hired ones going back (20)
               "app.apps.rpg.rules.crime.tick", "app.apps.rpg.rules.intrigue.hiding", "app.apps.rpg.rules.intrigue.overhearing", "app.apps.rpg.rules.crime.court", "app.apps.rpg.rules.crime.others_court", "app.apps.rpg.rules.intrigue.captives_day",  # the law's stored decisions and its week (crime-and-law.md, 7, 8)
               "app.apps.rpg.rules.passage",  # an open trip gone stale closes (travel-modes.md, section 10)
               "app.apps.rpg.rules.brokers.board",  # boards refilled each day crossed (guilds-and-fixers.md, 7)
               "app.apps.rpg.rules.family.news",  # kin's news landing on its day, feuds ending (family.md, 5)
               "app.apps.rpg.rules.word.day",  # held word, releases due, lies exposed (news-and-reputation.md, 13)
               "app.apps.rpg.rules.belief.day",  # sanctuary's term, lapses, the section's bounds (belief, 6, 15)
               "app.apps.rpg.rules.later",  # facts whose day has come (delayed-consequences.md, 3)
               "app.apps.rpg.rules.character.day")  # who changes today, last of all (conduct-and-character.md, 6)
# What a turn led to (step 5), judged after every turn: what the hero now knows (EV-1).
CONSEQUENCE_OWNERS = ("app.apps.rpg.rules.hero_knowledge", "app.apps.rpg.rules.direction",
                      "app.apps.rpg.rules.intrigue.guise", "app.apps.rpg.rules.intrigue.hiding", "app.apps.rpg.rules.intrigue.captives_day",  # a guise or a hiding place ended
                      "app.apps.rpg.rules.intrigue.uncover",  # a guard who won't have a covered face (the same, 5)
                      # a look put to the hero by a law, and what that is to those who took them for it (the same, 7, 8)
                      "app.apps.rpg.rules.intrigue.tie", "app.apps.rpg.rules.intrigue.as_seen",
                      "app.apps.rpg.rules.exploration",
                      "app.apps.rpg.rules.people_memory",  # what people saw the hero do (memory.md)
                      "app.apps.rpg.rules.wayside",  # an encounter on the road ended (encounters.md)
                      "app.apps.rpg.rules.arc.turn",  # the story threads' acts, sleepers and stories (main-story.md)
                      "app.apps.rpg.rules.dialogue.asks",  # what people asked of the hero (real-people.md, 2)
                      "app.apps.rpg.rules.party.join",  # who joins or leaves the party for it (party.md, 1)
                      "app.apps.rpg.rules.party.deeds",  # the members' bond: deeds, warnings, leaving (party.md, 2)
                      "app.apps.rpg.rules.character.company",  # what the members saw of them (the same, 7)
                      "app.apps.rpg.rules.conduct.counting",  # the hero's own deeds (conduct-and-character.md, 3)
                      "app.apps.rpg.rules.party.romance",  # affection, after the bond (party.md, 10)
                      "app.apps.rpg.rules.family.outcomes",  # ties from vows and endings (family.md, 3)
                      "app.apps.rpg.rules.combat.yielded",  # those who yielded, let go (party.md, 2, Q-182)
                      "app.apps.rpg.rules.party.scouting",  # what a scout spotted moves on (party.md, 3)
                      "app.apps.rpg.rules.economy.hauling",  # hauling contracts offered (world-economy.md, 13)
                      "app.apps.rpg.rules.economy.story",  # shortage quests offered (world-economy.md, 17)
                      "app.apps.rpg.rules.economy.credit",  # loans' notices and seizures (world-economy.md, 18)
                      "app.apps.rpg.rules.economy.property",  # rent and upkeep (world-economy.md, 19)
                      "app.apps.rpg.rules.economy.crime",  # the watch collects what is owed (world-economy.md, 15)
                      "app.apps.rpg.rules.crime.consequences",  # memories and regard of crimes (crime-and-law.md, 7)
                      # a taboo broken, before witnessing; the witnesses' creed and culture after it (belief, 5.1, 7.2)
                      "app.apps.rpg.rules.belief.taboos", "app.apps.rpg.rules.belief.judging",
                      "app.apps.rpg.rules.belief.course",  # a pilgrimage's arrival, a fast, sanctuary (belief, 6)
                      # a broker's first board, keeper, workers and promotions where the hero is; then, last of all,
                      # its answers to the quests ended (guilds-and-fixers.md, 9)
                      "app.apps.rpg.rules.brokers.visits", "app.apps.rpg.rules.brokers.outcomes",
                      "app.apps.rpg.rules.later",  # what a deed leaves, now or on a later day (delayed-consequences.md)
                      "app.apps.rpg.rules.word.deeds",  # the hero's deeds as word (news-and-reputation.md, 3)
                      # the talk within the hero's earshot, last of all (ambient-talk.md, 8)
                      "app.apps.rpg.rules.ambient_talk")
# Each kind of proposal a turn folds in at its load (EV-11) and the rule that owns it.
FOLD_IN_OWNERS = {
    "heard_of": "app.apps.rpg.rules.hero_knowledge:heard_of",
    "gm_fact": "app.apps.rpg.rules.consequences:fold_fact",
    "gm_complication": "app.apps.rpg.rules.consequences:fold_complication",
    "gm_quest_offer": "app.apps.rpg.rules.quest.progress:fold_quest_offer",
    "gm_move_person": "app.apps.rpg.rules.routines:fold_move",
    "gm_encounter": "app.apps.rpg.rules.combat.encounters:fold_encounter",
    "gm_beat": "app.apps.rpg.rules.routines:fold_beat",
    "gm_rumour": "app.apps.rpg.rules.rumours:fold_rumour",
    "gm_economic_event": "app.apps.rpg.rules.economy.events:fold_event",  # world-economy.md, 17
    "gm_invent": "app.apps.rpg.rules.inventions:fold_invention",
    "gm_area": "app.apps.rpg.rules.inventions:fold_area_entry",
    "gm_story": "app.apps.rpg.rules.quest.story:fold_story",
    "gm_chapter": "app.apps.rpg.rules.quest.story:fold_chapter",
    "director_quest": "app.apps.rpg.rules.quest.director:fold_director",
    "population": "app.apps.rpg.rules.population:fold_population",
    "gm_deepen": "app.apps.rpg.rules.population:fold_deepen",
    "gm_direction": "app.apps.rpg.rules.direction:fold_direction",  # what came of a player's direction
    "gm_wayside": "app.apps.rpg.rules.wayside:fold_card",  # a region's wayside encounters (encounters.md)
    "politics_telling": "app.apps.rpg.rules.politics.tellings:fold_telling",  # a proclamation or a battle told (24)
    "gm_arc_act": "app.apps.rpg.rules.arc.acts:fold_act",  # story threads (main-story.md)
    "gm_arc_move": "app.apps.rpg.rules.arc.clock:fold_move",
    "gm_arc_sequel": "app.apps.rpg.rules.arc.choices:fold_sequel",
    "gm_arc_start": "app.apps.rpg.rules.arc.acts:fold_start",
    "gm_thread_grow": "app.apps.rpg.rules.arc.growth:fold_grow",
    "person_profile": "app.apps.rpg.rules.dialogue.profiles:fold_person_profile",  # real-people.md, 1
    "lives_name": "app.apps.rpg.rules.family.lives:fold_name",  # living-world.md, 4
    "profile_extension": "app.apps.rpg.rules.dialogue.profiles:fold_profile_extension",  # party.md, State
    "broker_story": "app.apps.rpg.rules.brokers.stories:fold_broker_story",  # guilds-and-fixers.md, 7
    "job_words": "app.apps.rpg.rules.brokers.words:fold_job_words",
}

# The sections each change writes besides the play screen's sheet (its projection, ``state``).
CHANGE_WRITES = {
    **{kind: {CHANGE_SECTIONS[kind]} for kind in CHANGE_TYPES},
    "purse_changed": {"inventory", "economy"},  # the coin's other side, an account of the world economy's
    "estate_settled": {"economy", "family"},  # the coin moved by the economy, the estate recorded (family.md, 5)
    "child_born": {"family", "world"},  # a new person of the world, then family's record (family.md, 8)
    # a fact's write takes the next number, kept beside the rows that wait (delayed-consequences.md, 3)
    "fact_set": {"facts", "later_facts"}, "fact_claimed": {"facts", "later_facts"},
    "hero_kin_made": {"family", "world"},  # the hero's own kin, new people of the world (family.md, 9)
    "child_named": {"world"},  # the hero names their child: the person's own row (family.md, 8)
    "person_born": {"family", "world"},  # a world child, a new person, then family's record (living-world.md, 4)
    "turn_counted": {"time"},  # the turn is counted on the campaign clock's section
    "ride_added": {"inventory", "passage"},  # the row, and the counter that numbers rides (travel-modes.md, 9)
    "presence_changed": {"npcs", "location"},  # who is present, and the scene of the place the hero is in
    "journal_written": {"narrative", "time"},  # the journal entry, and the calendar it is dated by
    "regard_changed": {"npcs", "intrigue"},
    # romance (party.md, 10): kept on the relation row beside trust
    "affection_changed": {"npcs"}, "romance_stage_changed": {"npcs"}, "romance_ended": {"npcs"},
    "romance_scene": {"npcs"},
    # a wayside encounter's strangers leave the world with what was kept of them: regard, memories, the index
    "encounter_ended": {"world", "npcs"},
    "resources_changed": {"player"},
    # a member's gear (party.md, 5): the thing moves between the pack and the member, and the hero's slots let go of it
    "companion_equipped": {"party", "inventory"}, "companion_gear_returned": {"party", "inventory"},
    "companion_left": {"party", "inventory"},  # what the hero lent comes back to the pack
    "companion_died": {"party", "inventory", "world"},  # as one who leaves, and dead in the world (Q-183)
    "ability_used": {"player"}, "ability_held": {"player"}, "ability_ended": {"player"},
    # crime and law (crime-and-law.md, 16): the evidence chest moves things out of and back into the pack; a return
    # goes to its source (a holder's count, a floor, a strongbox); a bounty's or a strongbox's coin is the book's
    "items_held": {"law", "inventory"}, "held_returned": {"law", "inventory"},
    "items_returned": {"law", "inventory", "economy", "world"},
    "bounty_posted": {"law", "economy"}, "bounty_paid": {"law", "economy"}, "bounty_withdrawn": {"law", "economy"},
    "strongbox_rolled": {"law", "economy"},
    # an undertaking's pot is the coin book's (undertakings.md, section 6); a person's stall is a provider of the world
    "undertaking_began": {"undertakings", "economy"}, "step_taken": {"undertakings", "economy"},
    "undertaking_ended": {"undertakings", "economy"}, "venture_opened": {"economy", "world"},
    "venture_closed": {"economy", "world"},
    "hotbar_changed": {"player"},
    "check_resolved": {"player"},
    "invention_added": {"world", "inventory"},  # an invented item may lie where the hero can pick it up (EV-0)
    "points_spent": {"player"},
    "points_refunded": {"player"},
    "augment_installed": {"player"},
    "augment_removed": {"player"},
    # a rewind puts back the game of an earlier revision: the sheet and the simulation whole (paths above any one
    # section), and every section in them
    # looks and false names (stealth-and-intrigue.md, section 16)
    "guise_made": {"intrigue"}, "guise_worn": {"intrigue"}, "guise_dropped": {"intrigue"}, "guise_tied": {"intrigue", "combat"},
    "guise_looked": {"intrigue"}, "taken_for": {"intrigue"}, "hero_hid": {"intrigue"}, "hero_found": {"intrigue"}, "overheard": {"intrigue"}, **dict.fromkeys(("hearing_set", "hearing_moved", "hearing_closed", "lie_found", "captive_led", "help_asked", "help_brought", "help_spent"), {"intrigue"}), **dict.fromkeys(("captive_told", "captive_freed"), {"intrigue", "party"}), "captive_taken": {"intrigue", "party", "location"}, "captors_gone": {"intrigue", "world", "npcs"},
    "revision_restored": {"player", "inventory", "location", "time", "party", "combat", "quests", "survival", "npcs",
                          "world", "economy", "narrative", "knowledge", "facts", "later_facts", "direction", "arc", "meta",
                          "(no section)"},
}


def _document() -> dict:
    return upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))


def _section(path: tuple[str, ...]) -> str:
    if path[0] == "state" and path[:2] not in {("state", "ability_state"), ("state", "world_binding"),
                                               ("state", "current_map_instance_id")}:
        return "(sheet)"
    owner, length = "(no section)", 0
    for name, paths in SECTION_PATHS.items():
        for prefix in paths:
            if path[: len(prefix)] == tuple(prefix) and len(prefix) > length:
                owner, length = name, len(prefix)
    return owner


def _peopled(here: str) -> c.PopulationFolded:
    """A town's made person, a trader at the hero's place, folded in (population.md)."""
    person = {"id": "pop:00000000:wren", "name": "Wren Tallow", "location_id": here, "light": True}
    return c.PopulationFolded(unit_id=here, anchor=here, places=[here], digest="d1", slice=0, slice_count=1,
                              people=[{"npc": person, "routine": {"npc_id": person["id"], "schedule": [], "goals": []},
                                       "provider": {"provider_id": person["id"], "provider_name": "Wren Tallow",
                                                    "location_id": here, "service_kinds": ["drink"]},
                                       "offers": [{"offer_id": "pop:00000000:wren:ale", "label": "Ale",
                                                   "service_kind": "drink", "price": {"copper": 3}}]}],
                              crowd={here: {"evening": 12}})


def _met(here: str) -> tuple[c.WaysideCardAdded, c.EncounterOpened]:
    """A region's wayside card, and its encounter met (encounters.md): a pedlar with a stall where the hero stands."""
    card = {"card_id": "way:r:0", "kind": "traveller", "title": "A pedlar", "told": "A pedlar rests by the road.",
            "strangers": [{"name": "Ilse Varrow", "calling": "pedlar", "line": "Tired."}]}
    person = {"id": "way:r:0:1", "name": "Ilse Varrow", "location_id": here, "stranger": "way:r:0@1"}
    opened = c.EncounterOpened(encounter={"encounter_id": "way:r:0@1", "card_id": "way:r:0", "region_id": "r",
                                          "place": here, "kind": "traveller", "shape": "traveller",
                                          "strangers": [person["id"]]},
                               people=[{"npc": person, "provider": {"provider_id": person["id"], "location_id": here,
                                                                    "service_kinds": ["shop_goods"]},
                                        "offers": [{"offer_id": "way:r:0:1:rope", "label": "Rope",
                                                    "service_kind": "shop_goods", "price": {"copper": 9}}]}])
    return c.WaysideCardAdded(region_id="r", card=card), opened


def _threaded(doc: dict, *more) -> dict:
    """A campaign with a running main story thread (main-story.md), and ``more`` changes after it."""
    started = c.ArcStarted(thread_id="main-1", source="author", thread={
        "main": True, "throughline": {"title": "The Meridian Tithe", "force": {"kind": "group", "id": "faction:x"}}})
    return reduce(doc, [started, *more])[0]


def _arc_examples(doc: dict) -> list:
    linked = c.ArcActLinked(thread_id="main-1", quest_id="gm:c:act-1", act=1, scope="personal", title="Twenty Silver")
    wanted = c.ArcJobWanted(thread_id="main-1", job="act", act=2, revision=3, minute=60)
    ended = c.ArcEnded(thread_id="main-1", outcome="resolved", ending="The gate held.")
    side = c.ArcStarted(thread_id="grown-x", source="grown", thread={"throughline": {"title": "Shards"}})
    return [
        (c.ArcStarted(thread_id="main-1", source="author", thread={"main": True}), doc),
        (c.ArcFormed(thread_id="main-1", throughline={"title": "T"}),
         reduce(doc, [c.ArcStarted(thread_id="main-1", source="premise", thread={"main": True, "status": "forming"})])[0]),
        (linked, _threaded(doc)),
        (c.ArcRevealed(thread_id="main-1", part="link", link="Someone takes the carts.", title="Twenty Silver"),
         _threaded(doc)),
        (c.ArcRetitled(thread_id="main-1", title="The Meridian Tithe"), _threaded(doc)),
        (c.ArcProgressed(thread_id="main-1", minute=90), _threaded(doc, linked)),
        (c.ArcGroundChanged(thread_id="main-1", delta=3, reason="clock", fired=[3], minute=90, clock=True), _threaded(doc)),
        (c.ArcRecorded(thread_id="main-1", entry={"kind": "act", "quest_id": "gm:c:act-1"}), _threaded(doc, linked)),
        (wanted, _threaded(doc)),
        (c.ArcJobWanted(thread_id="grown-y", job="grow", revision=3, minute=60, quest_id="gm:c:story"), _threaded(doc)),
        (c.ArcWoven(thread_id="main-1", quest_id="gm:c:story"), _threaded(doc)),
        (c.ArcCrossed(thread_ids=["main-1", "grown-x"], through="the ferryman", quest_id="gm:c:act-1",
                      changes=["arc:grown-x:ferry = sunk"]), _threaded(doc, side)),
        (c.ArcMerged(from_thread="grown-x", into="main-1", quest_id="gm:c:act-2"), _threaded(doc, side)),
        (c.ArcCandidateKept(candidate={"quest_id": "gm:c:story", "kept_at_minute": 60}), _threaded(doc)),
        (c.ArcCandidateDropped(quest_id="gm:c:story"),
         _threaded(doc, c.ArcCandidateKept(candidate={"quest_id": "gm:c:story", "kept_at_minute": 60}))),
        (c.ArcStalled(thread_id="main-1", failed_days=1, minute=60), _threaded(doc, wanted)),
        (c.ArcResumed(thread_id="main-1"), _threaded(doc, wanted, c.ArcStalled(thread_id="main-1", failed_days=1, minute=60))),
        (c.ArcDormant(thread_id="main-1", until={"reach": "location:x"}, minute=60), _threaded(doc)),
        (c.ArcWoke(thread_id="main-1"),
         _threaded(doc, c.ArcDormant(thread_id="main-1", until={"reach": "location:x"}, minute=60))),
        (c.ArcFaded(thread_id="main-1", reason="let_go"), _threaded(doc)),
        (ended, _threaded(doc)),
        (c.ArcSequelOffered(thread_id="main-1", offer="The carters still refuse.", sequel={"title": "After"}),
         _threaded(doc, ended)),
        (c.ArcSequelAnswered(thread_id="main-1", answer="decline"),
         _threaded(doc, ended, c.ArcSequelOffered(thread_id="main-1", offer="The carters still refuse.", sequel={}))),
    ]


def _word_examples(doc: dict, here: str) -> list:
    """Word's changes (news-and-reputation.md, section 13)."""
    sent = {"kind": "release", "origin": here, "day": 0, "weight": 1, "named": True, "start_band": "here",
            "teller": "world", "reach": {here: 0}, "days": {here: 0}}
    made = c.WordMade(word={"id": "w:1", "act": "told", "actor": "", "subjects": [], "day": 0, "text": "W."})
    with_word, _ = reduce(doc, [made])
    held, _ = reduce(doc, [c.WordMade(word={"id": "w:2", "act": "robbed", "actor": "hero"}, held={"act_id": "a"})])
    return [
        (made, doc),
        (c.WordTransmitted(word_id="w:1", transmission=sent), with_word),
        (c.WordHushed(word_id="w:2"), held),
        (c.WordHeard(word_id="w:1", band="here", line="W."), with_word),
        (c.LieExposed(lie_id="w:1", settlement=here, day=0), with_word),
        (c.BoastTried(word_id="w:1", settlement=here), with_word),
        (c.WordDropped(word_ids=["w:1"]), with_word),
        (c.ChallengerMet(day=3), doc),
        (c.WordCaravansRead(through=3, taken={"caravan:1": {"origin": here, "destination": here, "departed": 3,
                                                            "words": []}}), doc),
    ]


def _examples(doc: dict) -> list:
    sim = doc["simulation_state"]
    here = sim["player_state"]["location_id"]
    npc = "npc:elyra-moonroot"
    joined, _ = reduce(doc, [c.CompanionJoined(npc_id=npc, name="Elyra")])
    held = {row.get("definition_id"): row["item_id"] for row in sim["player_state"]["inventory_state"]["items"]}
    bread, compass = held["item:lantern-bread"], held["item:gateborn-compass"]  # instances' ids (gear-and-items.md)
    seasoned, _ = reduce(doc, [c.CompanionJoined(npc_id=npc, name="Elyra", level=3)])  # a path pick waits
    lent, _ = reduce(joined, [c.CompanionEquipped(npc_id=npc, item_id=compass, slot="trinket")])
    dropped, _ = reduce(doc, [c.ItemDropped(item_id=bread, location_id=here)])
    reserved, _ = reduce(doc, [c.ServiceReserved(offer_id="offer:room", service_kind="lodging", label="A room")])
    combat = {"active": True, "participants": {"player": {"actor_id": "player", "side": "party", "hp": 10, "max_hp": 10},
                                               "enemy:a": {"actor_id": "enemy:a", "side": "enemy", "hp": 5, "max_hp": 5}}}
    fighting, _ = reduce(doc, [c.CombatAdvanced(combat_state=combat)])
    economy = sim["world_economy"]  # the world's markets (world-economy.md): a stall of the hero's town, its grain
    first_day = economy["last_day"] + 1
    market = next(key for key in sorted(economy["holders"]) if key.startswith("holder:") and key.endswith(":food"))
    town, grain = market[len("holder:"):-len(":food")], "goods:food"
    on_the_road, _ = reduce(doc, [c.EconomyAdvanced(from_day=first_day, to_day=first_day, caravans={
        "caravan:x": {"cash": 0, "owner": market, "state": "travelling", "loss_day": first_day + 1}})])
    return [
        (c.PurseChanged(delta_copper=5), doc), (c.ItemAdded(item_id="item:x", name="X"), doc),
        (c.PurseChanged(delta_copper=-1, counterparty="stall:location:aurelia:starfall-village"), doc),
        (c.MarketGoodsMoved(moves=[{"holder": market, "market": town, "definition": grain, "delta": -1}],
                            transfers=[{"from": "mint:stall_guarantee", "to": market, "amount": 1}]), doc),
        (c.EconomyAdvanced(from_day=first_day, to_day=first_day), doc),
        (c.EconomyAdvanced(from_day=first_day, to_day=first_day, events={}), doc),
        (c.EconomicEventStarted(event_id="event:fire:x", event={"kind": "fire", "scope": "settlement",
                                                                "place": town, "start": first_day}), doc),
        (c.LoanChanged(loan_id="loan:x", record={"lender": market, "borrower": "hero", "owed": 5, "state": "open"}),
         doc),
        (c.HoldingChanged(holding_id="holding:room:x", record={"kind": "room", "state": "held"}), doc),
        (c.LawRecorded(scope="faction:x", record={"offences": 1}), doc),
        (c.HolderOpened(holder_id="pop:12345678:ana-abcdef", holder={"profile": {"kind": "seller"}}), doc),
        (c.TreasuryRequested(polity_id="faction:x", funded_by="mint:world_start", amount=5), doc),  # politics.md, 13
        (c.DuesOpened(settlement_id=town, payee=f"treasury:{town}"), doc),
        (c.DuesClosed(settlement_id=town, payee=f"treasury:{town}"),
         reduce(doc, [c.DuesOpened(settlement_id=town, payee=f"treasury:{town}")])[0]),
        (c.PolityFounded(polity_id="polity:founded:x:1", polity={"origin": {"kind": "runtime"}}), doc),
        (c.PolityDissolved(polity_id="polity:founded:x:1"),
         reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={"origin": {"kind": "runtime"}})])[0]),
        *((change, reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={"origin": {"kind": "runtime"}})])[0])
          for change in (
              c.LegitimacyMoved(polity_id="polity:founded:x:1", legitimacy=55, causes={"day": 3}),
              c.SittingAnnounced(polity_id="polity:founded:x:1", matter={"issue": "scarcity", "sitting": 6}),
              c.PolicyDecided(polity_id="polity:founded:x:1", day=6, decision={"outcome": "passed"},
                              policies={"settlement:x": {"tax": "light"}}, legitimacy=58, next_sitting=13),
              c.PolicyVetoed(polity_id="polity:founded:x:1", day=6, proposal="relief", next_sitting=13),
              c.PoliticalActDone(polity_id="polity:founded:x:1", act="back", subject="office:ruler", value="npc:x",
                                 day=6),
              c.OthersPetitioned(polity_id="polity:founded:x:1", issue="scarcity", who=["npc:a", "npc:b", "npc:c"],
                                 day=6),
              c.DiplomacyMoved(polity_id="polity:founded:x:1", day=6, relations={"a|b": {"state": "rival"}}),
              c.WarMoved(polity_id="polity:founded:x:1", day=6, forces={"force:x": {
                  "polity": "polity:founded:x:1", "strength": 2}}),
              c.HeroPoliticsMoved(hero={"holding": {"place": "settlement:x", "since": 6}}))),
        (c.RelationCaused(key="polity:founded:x:1|polity:founded:y:1", cause_id="kin:match:x", cause={
            "state": "ally", "kind": "marriage", "since": 6}),
         reduce(doc, [c.PolityFounded(polity_id=pid, polity={"origin": {"kind": "runtime"}})
                      for pid in ("polity:founded:x:1", "polity:founded:y:1")])[0]),  # family.md, 6 (Q-431)
        (c.BoardMoved(polity_id="polity:founded:x:1", shares={"hero": 60, "npc:x": 40}, controller="hero"),
         reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={
             "origin": {"kind": "runtime"}, "kit": "corporate", "shares": {"npc:y": 60, "npc:x": 40}})])[0]),
        *((change, reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={
            "origin": {"kind": "runtime"}, "offices": {"office:ruler": {"kind": "ruler", "holder": "npc:x"}}})])[0])
          for change in (
              c.OfficeFilled(polity_id="polity:founded:x:1", office_id="office:ruler", holder="", how="regency", day=6),
              c.ChallengeResolved(polity_id="polity:founded:x:1", challenge="coup", success=True, day=6,
                                  installed={"office:ruler": "npc:y"}, legitimacy=30))),
        (c.AllegianceMoved(settlement_id=town, value=45), doc),
        (c.AuthorityChanged(scope=town, authority={"sovereign": "polity:founded:x:1"}), doc),
        (c.CaravanSpared(caravan_id="caravan:x"), on_the_road),
        (c.CaravanRobbed(caravan_id="caravan:x", to=market, day=first_day), on_the_road),
        (c.LicenceBought(settlement_id=town), doc),
        (c.WorkDone(employer_id=market, hours=2, day=first_day), doc),
        (c.ContractTaken(contract_id="contract:x", record={"owner": market}), doc),
        (c.ContractSettled(contract_id="contract:x", outcome="delivered"),
         reduce(doc, [c.ContractTaken(contract_id="contract:x", record={"owner": market})])[0]),
        (c.ItemRemoved(item_id=bread), doc), (c.ItemDropped(item_id=bread, location_id=here), doc),
        (c.ItemPickedUp(item_id=bread, location_id=here), dropped),
        (c.ItemEquipped(slot="tool", item_id=compass), doc), (c.ItemUnequipped(slot="tool"),
         reduce(doc, [c.ItemEquipped(slot="tool", item_id=compass)])[0]),
        (c.HpChanged(delta=-1), doc), (c.ExperienceGained(amount=5), doc),
        (c.SkillProgressed(skill_id="swordsmanship", level=1, xp=5, xp_to_next=100), doc),
        (c.LocationChanged(location_id="location:aurelia:starfall-village", location_name="Starfall Village"), doc),
        (c.PresenceChanged(location_id=here, present_npc_ids=(npc,)), doc), (c.TimeAdvanced(ticks=1, minutes=10), doc),
        (c.TurnCounted(turn_count=9), doc), (c.TurnPlayed(played_turns=9), doc), (c.DayBegan(day=doc["runtime_state"]["day_turned"] + 1), doc), (c.NeedsChanged(hunger=1), doc),
        (c.NeedsSet(hunger_at_most=0), doc), (c.BodyClocked(awake_minutes=60), doc),
        (c.AttributesWorn(worn={"hunger": {"strength": 1}}), doc), (c.EffectGained(kind="well_fed", expires_at=9), doc),
        (c.EffectEnded(kind="well_fed"), reduce(doc, [c.EffectGained(kind="well_fed", expires_at=9)])[0]),
        (c.Foraged(location_id=here, day=1, kind="water"), doc), (c.WaterskinChanged(draughts=2), doc),
        (c.MaximumsChanged(hp=95), doc),
        (c.QuestStatusChanged(quest_id="quest:voices-in-the-phone", status="active"), doc),
        (c.QuestPlaceReached(quest_id="quest:first-night-in-aurelia", location_id="location:aurelia:starfall-village"), doc),
        (c.CompanionJoined(npc_id=npc, name="Elyra"), doc), (c.CompanionLeft(npc_id=npc), joined),
        (c.CompanionDied(npc_id=npc, name="Elyra"), joined),
        (c.CompanionPaid(npc_id=npc, copper=6, day=2), joined), (c.CompanionWageMissed(npc_id=npc, day=2), joined),
        (c.CompanionFlagged(npc_id=npc, warned_at=3, offer_made=True), joined),
        (c.CompanionKindChanged(npc_id=npc), joined),
        (c.PartyReacted(npc_id=npc, deed="toll", approves=True), joined),
        (c.PairRegardChanged(first="npc:a", second=npc, regard=-12, delta=-2, deed="toll"), joined),
        (c.UltimatumOpened(npc_id=npc, rival_id="npc:a", deed="toll", opened_at=3), joined),
        (c.UltimatumAnswered(kept=npc, leaving="npc:a"),
         reduce(joined, [c.UltimatumOpened(npc_id=npc, rival_id="npc:a", deed="toll", opened_at=3)])[0]),
        (c.ConductMoved(day=3, deeds=[c.ConductDeed(kind="attacked", target=npc)], attacked=[npc]), doc),
        (c.CharacterChanged(npc_id=npc, trait="warmth", was=3, now=2, because={"event": "robbed"}, day=3,
                            settlement=here, year=1, quarter=0, swayed=True), doc),
        (c.CharacterNoted(day=3, noticed=[npc], events=[{"id": f"robbed:a:{npc}", "person": npc, "event": "robbed"}],
                          thefts=[c.CharacterTheft(npc_id=npc, act_id="a", day=3)]), doc),
        (c.CompanionSaw(tallies=[c.CompanionTally(npc_id=npc, scale="mercy", good=1)]), joined),
        (c.PersonFinished(npc_id=npc, name="Elyra"), doc), (c.YieldedSettled(npc_id=npc, finished=True), doc),
        (c.MemberNeedsChanged(npc_id=npc, hunger=5, fatigue=-3), joined),
        (c.EncounterSpotted(place="loc:road", foe="creature:wolf", what="Grey Wolf", minutes=60, at=600), doc),
        (c.CompanionLevelled(npc_id=npc, level=2, max_hp=24), joined),
        (c.CompanionPicked(npc_id=npc, level=3, pick="hit"), seasoned),
        (c.CompanionPicked(npc_id=npc, level=3, pick="power:a:sting", power=A_POWER), seasoned),
        (c.MemberPowerUsed(npc_id=npc, ability_id="a:sting", back_at=99_999),
         reduce(seasoned, [c.CompanionPicked(npc_id=npc, level=3, pick="power:a:sting", power=A_POWER)])[0]),
        (c.DeviceUsed(item_id="item:deck", name="Deck", gone=1, back_at=99_999),
         reduce(doc, [c.ItemAdded(item_id="item:deck", name="Deck", fields={"device_uses": 2})])[0]),
        (c.PowerFound(ability_id="quell", at=600), doc),
        (c.TrailChanged(user_id="player", owner_id="npc:Aldric", entries=[{"at": 600, "place": "loc_square", "power": "Quell"}]), doc),
        (c.PowerLawTold(place_id="loc_square", source="magic", at=600), doc),
        (c.WardOpened(ward_id="ward:gate", place_id="loc_square", until=1200), doc),
        (c.WorkingDone(ability_id="a:circle", working="ward", band="success", place_id="loc_square", at=600, camp_until=1700,
                       ward_told="ward:eye"), doc),
        (c.CompanionEquipped(npc_id=npc, item_id=compass, slot="trinket"), joined),
        (c.CompanionGearReturned(npc_id=npc, slot="trinket"), lent),
        (c.CompanionReturned(npc_id=npc, limit=3),
         reduce(joined, [c.CompanionOrdered(npc_id=npc, order="wait here", stance="stay", waiting_at=here)])[0]),
        (c.CombatStarted(combat_id="c:1", participants={"player": 10, "enemy:a": 5}), doc), (c.CombatantHpChanged(actor_id="enemy:a", delta=-1), fighting),
        (c.CombatEnded(), fighting), (c.WorldTicked(simulation={"environment": {"absolute_minutes": 600}}), doc),
        (c.JournalWritten(calendar={"day": 1}, journal={"entries": []}), doc), (c.ServiceReserved(offer_id="offer:room", service_kind="lodging"), doc),
        (c.StockTaken(offer_id="offer:bread", remaining=1), doc), (c.TradeRemembered(provider_id=npc, deal="bought"), doc),
        (c.MemoryNoted(npc_id=npc, memory_id="memory:1:x:said0", kind="confided", subject="hero",
                       text="The hero said their sister was taken."), doc),
        (c.ConditionsChanged(actor_id="player"), doc), (c.RestTaken(location_id=here), doc),
        (c.ServiceUsed(offer_id="offer:room"), reserved), (c.CompanionOrdered(npc_id=npc, order="keep watch"), joined),
        (c.DialogueExchanged(npc_id=npc), doc), (c.KnowledgeShared(npc_id=npc, fact_id="fact:x"), doc),
        (c.HeroNameHeard(npc_ids=(npc,)), doc),
        (c.QuestOffered(quest_id="quest:voices-in-the-phone", npc_id=npc), doc), (c.CombatAdvanced(combat_state=combat), doc),
        (c.CompanionHpChanged(npc_id=npc, hp=3), joined), (c.LevelReached(level=2, xp=0, xp_to_next=200), doc),
        (c.DefeatRecorded(defeats=1), doc), (c.CampaignEnded(reason="hardcore"), doc),
        (c.WhereaboutsChanged(people=(c.PersonWhereabouts(npc_id=npc, location_id=here),)), doc),
        (c.RegardChanged(npc_id=npc, delta=-5), doc), (c.ResourcesChanged(stamina=-1), doc),
        (c.AffectionChanged(npc_id=npc, delta=3, reason="flirt", day=1), doc),
        (c.RomanceStageChanged(npc_id=npc, stage="interested", day=1), doc),
        (c.RomanceEnded(npc_id=npc, by="them", reason="affection", day=1, until=31), doc),
        (c.RomanceScene(npc_id=npc, stage="courting", day=1), doc),
        (c.AbilityUsed(ability_id="a:x", ready_at_turn=3), doc),
        (c.AbilityHeld(ability_id="a:x", on="sneak", helps={"sneak": 3}, started_at=0, ends_at=60), doc),
        (c.AbilityEnded(ability_id="a:y", cause="ran_out"), {**doc, "simulation_state": {**doc["simulation_state"], "player_state": {
            **doc["simulation_state"]["player_state"], "held_abilities": {"sustained": {"ability_id": "a:y", "cooldown": 2}}}}}), (c.HotbarChanged(slot="2", ability_id="a:x"), doc),
        (c.InteractionRecorded(event={"interaction_id": "interaction:900", "sequence": 900, "state_revision": 900}), doc),
        (c.LifecycleRecorded(interaction_id="interaction:900", turn_id="turn:900", lifecycle={"status": "runtime_resolved"}),
         doc),
        (c.InteractionPresented(fields={"narration": "Rain."}), doc),
        (c.InteractionsReplayed(events=[{"interaction_id": "interaction:901", "sequence": 901}]), doc),
        (c.MapStateProjected(map_state={"schema_version": 1, "current_map_id": "map:x"}, location_id=here), doc),
        (c.CheckResolved(kind="persuade", target_id=npc, natural=12, band="success"), doc),
        (c.RevisionRestored(source_revision=0, document=json.loads(json.dumps(doc))), joined),
        (c.QuestStepCompleted(quest_id="quest:voices-in-the-phone", stage=1, next_objective="Go on"), doc),
        (c.QuestProgressed(quest_id="quest:voices-in-the-phone", counts={"creature:echo-wolf": 1}), doc),
        (c.QuestOffered(quest_id="quest:pressure:roads:1", npc_id=npc, quest={"title": "Roads", "status": "available"}),
         doc),
        (c.PressuresMoved(moves=[], runtime={"pressure_plan": {}}), doc),
        (c.LocalMapEntered(map_instance_id="campaign:map:starfall-village:1"), doc),
        (c.EntryMet(entry_id="npc:elyra-moonroot", kind="heard_of"), doc),
        (c.FactSet(fact_id="fact:engine_fate", value="council", source="quest"), doc),
        (c.FactLearned(fact_id="fact:engine_fate"), reduce(doc, [c.FactSet(fact_id="fact:engine_fate", value="council",
                                                                          known=False)])[0]),
        (c.FactClaimed(fact_id="fact:engine_fate", value="council", source="quest"),
         reduce(doc, [c.FactSet(fact_id="fact:engine_fate", value="council")])[0]),
        (later := c.LaterFactSet(row_id="quest:q#guild", source="quest:q", fact_id="fact:guild", value=True, due=5,
                                 told="The guild came.", told_at="hero"), doc),
        (c.LaterFactSettled(row_id="quest:q#guild", outcome="landed", day=5), reduce(doc, [later])[0]),
        (c.DeedCounted(source="deed:harn_let_go", deed="spared", npc_id="npc:harn"), doc),
        (c.StandingChanged(group_id="faction:glass-synod", delta=-10), doc),
        (c.PhaseEntered(actor_id="enemy:a", phase=1, told="It splits."), fighting),
        (c.DirectionTracked(last_event_turn=4, day=1, complication_scene="loc:x", idle_run=2, last_peak_turn=4,
                            last_peak_kind="fight"), doc),
        (c.PreferenceNoted(kind="danger", value="more"), doc),
        (c.DirectionGiven(direction_id="direction:5", text="A chase.", turn=5), doc),
        (c.DirectionWithdrawn(direction_id="direction:5"),
         reduce(doc, [c.DirectionGiven(direction_id="direction:5", text="A chase.", turn=5)])[0]),
        (c.DirectionAnswered(direction_id="direction:5", status="done", turn=6),
         reduce(doc, [c.DirectionGiven(direction_id="direction:5", text="A chase.", turn=5)])[0]),
        (c.SettingsChanged(settings={"thirst": "slow", "time_pace": "fast"}), doc),
        (c.GuardSet(guard_id="player", guarded_id="enemy:a"), fighting),
        (c.BeatAdvanced(person_id=npc, goal_id="goal:x", beat="b1", location_id=here), doc),
        (c.RumourSpread(rumour_id="r:1@x", place_id=here, text="Word goes about."), doc),
        (c.RumourHeard(rumour_id="r:1@x"), reduce(doc, [c.RumourSpread(rumour_id="r:1@x", place_id=here, text="W.")])[0]),
        *_word_examples(doc, here),
        (c.InventionAdded(entry_id="gm:c:blade", family="item", name="Blade", row={"id": "gm:c:blade", "name": "Blade"},
                          play={"location_id": here}), doc),
        (c.PlaceRead(place_id=here, day=1, hidden=True), doc),
        (c.PersonRead(npc_id=npc, place_id=here, day=1), doc),
        (c.AreaDetailed(area_id="region:x", entry_id="lore:region:x:1", kind="lore", told="Old roads."), doc),
        (c.InventionAdded(entry_id="gm:c:hollow", family="place", name="Hollow", row={"name": "Hollow"},
                          play={"roads": [{"to": here}], "site": {"rooms": [{"id": "gm:c:hollow:room-1", "name": "Pit",
                                                                              "loot_item_id": "item:lantern-bread"}]}}),
         doc),
        (c.SiteFound(location_id="gm:c:cave"), reduce(doc, [c.InventionAdded(
            entry_id="gm:c:cave", family="place", name="Cave", row={"name": "Cave", "hidden": True},
            play={"roads": [{"to": here}]})])[0]),
        (c.RoomCleared(site_id="gm:c:cave", room_id="gm:c:cave:room-1"), doc),
        (c.ItemImproved(item_id="item:blade", tier=1, new_item_id="item:blade@1~b", gear={"kind": "blade", "tiers": 1,
                                                                                         "fingerprint": "b"}),
         reduce(doc, [c.ItemAdded(item_id="item:blade", name="Blade", gear={"kind": "blade", "fingerprint": "a"})])[0]),
        (c.QuestArchived(quest_id="quest:voices-in-the-phone"), doc),
        (c.LeadNoted(lead_id="lead:1:x", npc_id=npc, topic="goal:x", minute=600), doc),
        (c.LeadUsed(lead_id="lead:1:x", outcome="story", quest_id="gm:c:story", day=0),
         reduce(doc, [c.LeadNoted(lead_id="lead:1:x", npc_id=npc, topic="goal:x", minute=600)])[0]),
        (c.QuestAdded(quest_id="gm:c:story", quest={"title": "A Story", "story": True}), doc),
        (c.QuestChapterAdded(quest_id="gm:c:story", chapter=2, steps=[{"id": "c2s1", "summary": "Go on"}]),
         reduce(doc, [c.QuestAdded(quest_id="gm:c:story", quest={"title": "A Story", "story": True}),
                      c.QuestStatusChanged(quest_id="gm:c:story", status="awaiting_chapter")])[0]),
        (c.SecretAdded(npc_id=npc, secret="The ledger was forged.", quest_id="gm:c:story"), doc),
        (c.SecretRevealed(npc_id=npc, secret="The ledger was forged.", quest_id="gm:c:story", fact_id="story:x:truth"),
         reduce(doc, [c.SecretAdded(npc_id=npc, secret="The ledger was forged.")])[0]),
        (c.GoalAdded(npc_id=npc, goal={"goal_id": "story-x-1", "summary": "Hide it", "beats": [], "hidden": True}), doc),
        (c.KnowledgeAdded(npc_id=npc, facts=[{"fact_id": "story:x:1", "text": "A clerk saw it.", "shares": "freely"}]),
         doc),
        (c.FactEffectsAdded(quest_id="gm:c:story", effects=[{"when": {"quest:gm:c:story:ending": "e1"}}]), doc),
        (_peopled(here), doc),
        (c.PersonDeepened(npc_id="pop:00000000:wren"), reduce(doc, [_peopled(here)])[0]),
        (c.PointsSpent(kind="attribute", points=1, attribute="strength", value=12),
         reduce(doc, [c.LevelReached(level=2, xp=0, xp_to_next=200, unspent_points=2, points_gained=2)])[0]),
        (c.PointsRefunded(points=1, attributes={"strength": 11}), doc),
        (c.AugmentInstalled(augment_id="smartlink"), doc), (c.AugmentRemoved(augment_id="smartlink"), doc),
        (_met(here)[0], doc),
        (_met(here)[1], reduce(doc, [_met(here)[0]])[0]),
        (c.EncounterAdvanced(encounter={"encounter_id": "way:r:0@1", "traded": ["way:r:0:1"]}),
         reduce(doc, list(_met(here)))[0]),
        (c.EncounterEnded(encounter_id="way:r:0@1", outcome="passed_on", gone=["way:r:0:1"]),
         reduce(doc, [*_met(here), c.RegardChanged(npc_id="way:r:0:1", name="Ilse Varrow", delta=5)])[0]),
        (c.EcologyAdvanced(last_champion={"definition_id": "creature:x", "name": "Greyfang", "encounter_id": "enc:x:1"},
                           definition_id="creature:x", name_used="Greyfang"), doc),  # enemies.md, 8
        *_arc_examples(doc),
        *_people_examples(doc, npc),
        *_law_examples(doc, npc, bread, market),
        *_travel_examples(doc),
        *_talk_examples(doc),
        *_belief_examples(doc, npc),
        *_broker_examples(doc, npc),
        *_family_examples(doc, npc),
        # a change of someone's work (undertakings.md, section 3): their row of jobs, and its end
        (c.WorkChanged(npc_id=npc, row={"what": "stall", "where": here, "hours": [8, 18], "since": 3}), doc),
        (c.WorkChanged(npc_id=npc, row=None), reduce(doc, [c.WorkChanged(
            npc_id=npc, row={"what": "stall", "where": here, "hours": [8, 18], "since": 3})])[0]),
        *_undertakings_examples(doc, "npc:liora-fen"),  # one who sells nothing yet
        *intrigue_examples(doc, npc),
    ]


def _undertakings_examples(doc: dict, npc: str) -> list:
    """What the world's people are up to (undertakings.md, section 14): a trouble, a venture through its steps, its
    stall opened and closed, a settlement woken and a character kept."""
    from app.apps.rpg.foundation.state import coin_book as book

    market = next(iter(doc["simulation_state"]["world_economy"]["households"])).removeprefix(book.HOUSEHOLDS_PREFIX)
    trouble = {"id": "trouble:3:x:0", "who": npc, "kind": "short", "sum": 40, "cause": {"from": "ordinary"},
               "since": 3}
    troubled, _ = reduce(doc, [c.TroubleBegan(trouble=trouble)])
    step = {"step": "s1", "does": "find_place", "who": npc, "at": market, "from": 5000, "to": 5060}
    raising = {"step": "s2", "does": "raise_sum", "who": npc, "from": 4320, "to": 30000, "state": "under_way"}
    undertaking = {"id": "undertaking:3:0", "kind": "venture", "settlement": market, "since": 3,
                   "members": [{"npc_id": npc, "role": "leader"}], "why": {"trouble": trouble["id"]},
                   "aim": {"trade": "food", "market": market, "sum": 40}, "steps": [step, raising],
                   "pot": "pot:undertaking:3:0"}
    begun, _ = reduce(troubled, [c.UndertakingBegan(undertaking=undertaking)])
    raised, _ = reduce(begun, [c.StepTaken(undertaking_id="undertaking:3:0", step_id="s2", state="under_way",
                                           minute=4320, coins=5, from_account=book.households_of(market))])
    settled, _ = reduce(begun, [c.UndertakingSettled(undertaking_id="undertaking:3:0", result="failed",
                                                     cause={"step": "s1"}, day=4)])
    profile = {"kind": "retail", "settlement": market, "owner": book.households_of(market), "deals": [],
               "share": {}, "margin_k": 140, "working": 5, "venture": "undertaking:3:0", "keeper": npc}
    provider = {"provider_id": npc, "provider_name": "Liora's stall", "location_id": market,
                "service_kinds": ["market_goods"]}
    opened, _ = reduce(raised, [c.VentureOpened(undertaking_id="undertaking:3:0", holder_id=npc, profile=profile,
                                                provider=provider, amount=5)])
    closing, _ = reduce(opened, [c.VentureClosed(holder_id=npc, profile={**profile, "closed": True})])
    return [
        (c.TroubleBegan(trouble=trouble), doc),
        (c.TroubleSettled(trouble_id=trouble["id"], how="lapsed", day=63), troubled),
        (c.UndertakingBegan(undertaking=undertaking), troubled),
        (c.StepPlanned(undertaking_id="undertaking:3:0", step={**step, "from": 6440, "to": 6500, "tries": 2}), begun),
        (c.StepTaken(undertaking_id="undertaking:3:0", step_id="s1", state="done", minute=5059,
                     gave={"finding": "pitch", "id": market}), begun),
        (c.StepTaken(undertaking_id="undertaking:3:0", step_id="s2", state="under_way", minute=4320,
                                coins=5, from_account=book.households_of(market)), begun),
        (c.UndertakingSettled(undertaking_id="undertaking:3:0", result="failed", cause={"step": "s1"}, day=4), begun),
        (c.UndertakingEnded(undertaking_id="undertaking:3:0", day=4), settled),
        (c.SettlementWoke(settlement=market, day=0), doc),
        (c.CharacterKept(npc_ids=(npc,)), doc),
        (c.VentureOpened(undertaking_id="undertaking:3:0", holder_id=npc, profile=profile, provider=provider,
                         amount=5), raised),
        (c.VentureClosed(holder_id=npc, profile={**profile, "closed": True}), opened),
        (c.VentureClosed(holder_id=npc, final=True), closing),
        *_burgle_examples(troubled, npc, market, trouble["id"]),
    ]


def _burgle_examples(troubled: dict, npc: str, market: str, trouble: str) -> list:
    """Other people's crimes (undertakings.md, sections 7 and 14): a burglary's plan and member, its act, its case and
    a doer of it."""
    window = {"at": market, "from": 6000, "to": 6120, "ways": {}}
    undertaking = {"id": "undertaking:3:1", "kind": "burgle", "settlement": market, "since": 3,
                   "members": [{"npc_id": npc, "role": "leader"}], "why": {"trouble": trouble},
                   "aim": {"place": market}, "steps": [], "window": window, "pot": "pot:undertaking:3:1"}
    begun, _ = reduce(troubled, [c.UndertakingBegan(undertaking=undertaking)])
    act = {"id": "act:undertaking:3:1", "kind": "theft", "law_id": "", "place_id": market, "coins": 0, "minute": 6000,
           "day": 4, "undertaking": "undertaking:3:1", "doers": [npc], "seen": [], "state": "unknown"}
    acted, _ = reduce(begun, [c.OtherActCommitted(act=act)])
    doubted, _ = reduce(begun, [c.DoubtRaised(undertaking_id="undertaking:3:1", npc_id=npc, what="listened",
                                              event="listen:turn:4", weight=1, day=4)])
    return [
        (c.PlanChanged(undertaking_id="undertaking:3:1", window={**window, "from": 8880, "to": 9000, "put_off": 1}),
         begun),
        (c.MemberChanged(undertaking_id="undertaking:3:1", npc_id="npc:orik-stonewake", day=4), begun),
        (c.OtherActCommitted(act=act), begun),
        (c.OtherActMoved(act_id=act["id"], state="reported", day=4), acted),
        (c.OtherDoerMoved(act_id=act["id"], npc_id=npc, state="held", place_id=market, until=11, day=4), acted),
        (c.UndertakingLearned(undertaking_id="undertaking:3:1", fact="when", value="6000", how="overheard", source=npc,
                              day=4), begun),
        (c.HeroPartChanged(undertaking_id="undertaking:3:1", part="taking_part", by=npc, did={"move": "ask_in"},
                           day=4), begun),
        (c.DoubtRaised(undertaking_id="undertaking:3:1", npc_id=npc, what="listened", event="listen:turn:4", weight=1,
                       day=4), begun),
        (c.DoubtAnswered(undertaking_id="undertaking:3:1", npc_id=npc, event="listen:turn:4", how="account", day=5),
         doubted),
        (c.DoubtActed(undertaking_id="undertaking:3:1", npc_id=npc, level=1, act="asked", day=5), doubted),
        (c.WindowOpened(undertaking_id="undertaking:3:1", how="part", minute=6000), begun),
        (c.TieMoved(npc_id=npc, other_id=next(other for other in begun["simulation_state"]["world_model"]["npcs"]
                                              if other != npc), warmth=2, why="got_on", day=4), begun),
        (c.MeetingsPlanned(day=4, meetings=[{"id": "meet:4:x:0", "reason": "drink", "who": sorted(
            [npc, next(other for other in begun["simulation_state"]["world_model"]["npcs"] if other != npc)]),
            "at": market, "from": 4 * 1440 + 1140, "to": 4 * 1440 + 1230, "seen": "having a drink"}]), begun),
        (c.PrivateHeard(npc_id=npc, heard={"id": "heard:trouble:3:x:0:short", "about": "trouble:3:x:0",
                                           "what": "short", "sure": "told", "day": 4}, day=4), begun),
        *_aspiration_examples(begun, npc),
    ]


def _aspiration_examples(doc: dict, npc: str) -> list:
    """What people want from life (npc-lives.md, section 10): an aspiration, a trade's level, lessons agreed, counted
    and ended, what the hero learned, and a settlement left."""
    other = next(other for other in doc["simulation_state"]["world_model"]["npcs"] if other != npc)
    lesson = {"id": "lesson:4:0", "teacher": other, "pupil": npc, "trade": "masonry", "at": "x", "hour": 19,
              "weekdays": [0, 2, 4], "since": 4}
    taught, _ = reduce(doc, [c.LessonsAgreed(lesson=lesson)])
    return [
        (c.AspirationMoved(npc_id=npc, id=f"aspiration:{npc}:1", wants="learn_trade", of={"trade": "masonry"},
                           because={"nature": True}, day=4), doc),
        (c.TradeLevelMoved(npc_id=npc, trade="masonry", level="learning", day=4), doc),
        (c.LessonsAgreed(lesson=lesson), doc),
        (c.LessonsCounted(day=5, lessons=["lesson:4:0"]), taught),
        (c.LessonsEnded(lesson_id="lesson:4:0", why="learned", day=5), taught),
        (c.AspirationLearned(npc_id=npc, aspiration_id=f"aspiration:{npc}:1", day=4), doc),
        (c.SettlementLeft(settlement="location:x", day=4, minute=5760), doc),
        (c.ChangesSeen(settlement="location:x", seen=[{"npc_id": npc, "what": "own_place", "since": 3}], day=4), doc),
        (c.HomeMoved(npc_id=npc, settlement="location:y", from_settlement="location:x", day=4), doc),
        (c.GoodsHeld(npc_id=npc, group="cloth", delta=2, why="haul", day=4), doc),
    ]


def _family_examples(doc: dict, npc: str) -> list:
    """Family (family.md, section 13): a tie made and ended, and the upgrade's conflicts and children told."""
    tie = {"id": f"kin:committed:{npc}:3", "kind": "partner", "a": "hero", "b": npc, "state": "couple", "since": 3}
    tied, _ = reduce(doc, [c.KinTied(tie=tie)])
    sim = doc["simulation_state"]
    kept = {**doc, "simulation_state": {**sim, "family": {
        "conflicts": {npc: {"day": 2, "told": False}}, "rebanded": {npc: {"day": 2, "told": False}}}}}
    record = {"id": f"news:died:npc:x:{npc}:4", "about": "npc:x", "event": "died", "day": 4, "to": npc, "due": 5}
    news = c.KinNewsSent(records=[record])
    sent, _ = reduce(doc, [news])
    landed, _ = reduce(sent, [c.KinLearned(record_id=record["id"], day=5)])
    sworn, _ = reduce(doc, [c.FeudSworn(feud={"id": "feud:x", "avenger": npc, "victim": "npc:x", "since": 5,
                                               "until": 365})])
    return [
        (c.KinTied(tie=tie), doc), (c.KinUntied(tie_id=tie["id"], day=4, why="parted"), tied),
        (c.ConflictTold(npc_ids=(npc,)), kept), (c.ConflictResolved(npc_id=npc), kept),
        (c.RebandedTold(npc_ids=(npc,)), kept),
        (c.WordPassed(npc_ids=(npc,)), doc), (news, doc), (c.KinLearned(record_id=record["id"], day=5, grief={
            "since": 5, "until": 35, "angry": False}), sent), (c.NewsHeard(record_ids=(record["id"],)), landed),
        (c.FeudSworn(feud={"id": "feud:x", "avenger": npc, "victim": "npc:x", "since": 5, "until": 365}), doc),
        (c.FeudEnded(feud_id="feud:x", why="lapsed", day=400), sworn), (c.FeudMet(feud_id="feud:x", day=6), sworn),
        (c.EstateSettled(npc_id="npc:orik-stonewake", heir=npc, amount=16, day=5), doc),
        *_home_examples(doc, npc, tie, tied),
    ]


def _home_examples(doc: dict, npc: str, tie: dict, tied: dict) -> list:
    """Family's marriage, home and children (family.md, sections 6 to 8)."""
    wedded, _ = reduce(tied, [c.Wed(tie_id=tie["id"], day=5)])
    home = c.HomeSet(home={"place": "loc:home", "kind": "holding", "holding_id": "h:1", "settlement": "s", "since": 1})
    homed, _ = reduce(doc, [home])
    expecting = c.ChildExpected(expecting={"id": f"expecting:{npc}:3", "parents": ["hero", npc], "day": 3, "due": 63})
    expected, _ = reduce(doc, [expecting])
    child = "person:born:hero:63"
    born = c.ChildBorn(expecting_id=f"expecting:{npc}:3", person={"id": child, "name": "your child", "born": {
        "day": 63, "exact": True}}, ties=[{"id": f"kin:born:{child}:hero", "kind": "parent", "a": "hero", "b": child,
                                           "by": "birth", "since": 63}], care={"state": "cared", "since": 63})
    named = c.ChildBorn(expecting_id=f"expecting:{npc}:3", person={"id": child, "name": "your child", "unnamed": True,
                                                                     "born": {"day": 63, "exact": True}},
                        ties=born.ties, care={"state": "cared", "since": 63})
    newborn, _ = reduce(expected, [named])
    carer = {"name": "a hired hand", "settlement": "s", "since": 4, "wage": 6}
    hired, _ = reduce(doc, [c.CarerSet(carer_id="carer:hand:s", carer=carer)])
    expecting_home = c.ExpectingHomeChosen(expecting_id=f"expecting:{npc}:3", home_with="partner")
    return [
        (c.FamilyScene(scene={"kind": "home", "day": 4, "place": "loc:home", "children": [npc]}), doc),
        (c.ChildNamed(npc_id=child, name="Wren"), newborn),
        (c.CarerSet(carer_id="carer:hand:s", carer=carer), doc),
        (c.CarerRemoved(carer_id="carer:hand:s", why="let_go", day=5), hired),
        (c.CarerPaid(carer_id="carer:hand:s", day=7, amount=6, paid=True), hired),
        (c.Apprenticed(npc_id=npc, master="npc:orik-stonewake", day=5), doc),
        (expecting_home, expected), (c.StrainCounted(npc_id=npc, days=3), wedded),
        (c.MatchMade(tie={"id": f"kin:match:hero:{npc}:5", "kind": "partner", "a": "hero", "b": npc, "state": "wed",
                          "since": 5, "by": "match"}, polity_id="faction:x", day=5), doc),
        (c.MatchDeclined(polity_id="faction:x", day=5), doc),
        (c.StallKept(provider_id="npc:orik-stonewake", heir=npc, runner="npc:orik-stonewake", day=5), doc),
        (c.Wed(tie_id=tie["id"], day=5), tied), (c.MarriageEnded(tie_id=tie["id"], day=6, by="hero"), wedded),
        (c.MarriageAsked(npc_id=npc, day=6, why="ended"), wedded), (home, doc),
        (c.HomeLost(day=3, why="seized"), homed), (c.HouseholdOwed(day=7, amount=10, paid=False), homed),
        (expecting, doc), (born, expected), (c.CareChanged(npc_id=npc, care={"state": "grace", "since": 4}), doc),
        (c.ClosenessChanged(npc_id=npc, with_id="hero", delta=5, reason="rest", day=4), doc),
        (c.MilestoneReached(npc_id=npc, kind="first_word", day=4), doc),
        (c.HeroKinMade(people=[{"id": "person:hero_kin:1", "name": "Mara"}], ties=[
            {"id": "kin:hero:1:parent", "kind": "parent", "a": "person:hero_kin:1", "b": "hero", "by": "birth"}],
            hero={"band": "adult"}), doc),
        *_lives_examples(doc, npc),
    ]


def _lives_examples(doc: dict, npc: str) -> list:
    """The world's people's own lives (living-world.md, section 4): a season's cursor, a term, a birth, a name."""
    other = "npc:orik-stonewake"
    term = c.LivesExpected(expecting={"id": f"lives:kin:lives:{npc}:5", "parents": sorted([npc, other]), "since": 5,
                                      "due": 275, "settlement": "s"})
    expected, _ = reduce(doc, [term])
    child = f"person:lives:{sorted([npc, other])[0]}:275"
    born = c.PersonBorn(expecting_id=f"lives:kin:lives:{npc}:5", person={
        "id": child, "name": "a newborn", "unnamed": True, "location_id": "", "born": {"day": 275, "exact": True}},
        ties=[{"id": f"kin:lives:born:{child}:{parent}", "kind": "parent", "a": parent, "b": child, "by": "birth",
               "since": 275} for parent in sorted([npc, other])])
    newborn, _ = reduce(expected, [born])
    return [(c.LivesSeason(settlements={"s": 4}), doc), (term, doc), (born, expected),
            (c.LivesNamed(npc_id=child, name="Wren"), newborn),
            (c.PersonDied(npc_id=other, place="loc:x", day=300), doc)]


def _broker_examples(doc: dict, npc: str) -> list:
    """Brokers of paid work (guilds-and-fixers.md, 15): membership and the ladder, the registry and boards, taken
    jobs and their ends, stories and words, workers, a default broker's keeper."""
    broker, opportunity = "broker:test", "authored:broker:test:rats:1"
    job = f"{broker}|{opportunity}"
    row = {"id": opportunity, "source": "authored", "subject": "authored:broker:test:rats", "number": 1, "level": 1,
           "settlement": "", "day": 1, "lapses": 8, "facts": {"template": "rats", "grade": "F"}}
    joined, _ = reduce(doc, [c.BrokerMembershipChanged(broker_id=broker, member=True, why="joined", grade="F", day=1)])
    registered, _ = reduce(doc, [c.OpportunityRegistered(opportunity=row)])
    posted, _ = reduce(doc, [c.BoardPosted(broker_id=broker, day=1, previews=[], opportunities=[row], jobs=[
        {"job_id": job, "opportunity_id": opportunity, "grade": "F", "source": "authored", "posted": 1, "lapses": 8,
         "words_due": 1}])])
    claimed, _ = reduce(posted, [c.OpportunityClaimed(opportunity_id=opportunity, route="broker", broker_id=broker,
                                                      quest_id=f"broker:{opportunity}")])
    taken, _ = reduce(claimed, [c.JobTaken(broker_id=broker, job_id=job, opportunity_id=opportunity,
                                           quest_id=f"broker:{opportunity}", grade="F", source="authored", minute=60)])
    pressure = {**row, "id": "pressure:p:1", "source": "pressure", "subject": "pressure:p",
                "facts": {"pressure_id": "p", "ease": 4}}
    hunted, _ = reduce(doc, [c.BoardPosted(broker_id=broker, day=1, previews=[], opportunities=[pressure], jobs=[
        {"job_id": f"{broker}|pressure:p:1", "opportunity_id": "pressure:p:1", "grade": "F", "source": "pressure",
         "posted": 1, "lapses": 8}])])
    others = c.JobTakenByOthers(broker_id=broker, job_id=f"{broker}|pressure:p:1", opportunity_id="pressure:p:1",
                                pressure_id="p", push=2, day=2)
    pushed, _ = reduce(hunted, [others])
    pending = c.BriefPending(broker_id=broker, brief_id=f"brief:{broker}:2", subject="pressure:p", grade="C", day=2)
    briefed, _ = reduce(doc, [pending])
    world = doc["simulation_state"]["world_model"]
    kept = {**doc, "simulation_state": {**doc["simulation_state"], "world_model": {
        **world, "brokers": [{"id": broker, "name": "the guild", "group_id": "group:x", "keeper_ids": []}]}}}
    return [
        (c.BrokerMembershipChanged(broker_id=broker, member=True, why="joined", grade="F", day=1), doc),
        (c.RenownChanged(broker_id=broker, delta=3, source="completed", ceiling=140, day=1), joined),
        (c.PromotionOffered(broker_id=broker, grade="E", test=True), joined),
        (c.PromotionWithdrawn(broker_id=broker), joined),
        (c.GradeChanged(broker_id=broker, grade="E", why="promoted"), joined),
        (c.BrokerTestRecorded(broker_id=broker, grade="E", passed=True, day=1), joined),
        (c.BrokerFaded(broker_id=broker, renown=9, day=30), joined),
        (c.OpportunityRegistered(opportunity=row), doc),
        (c.OpportunityClaimed(opportunity_id=opportunity, route="trader", quest_id="quest:x"), registered),
        (c.OpportunitiesCompacted(ids=[opportunity], day=7), registered),
        (c.BoardPosted(broker_id=broker, day=1, jobs=[], previews=[opportunity], opportunities=[row]), doc),
        (c.BoardLapsed(broker_id=broker, job_ids=[job], day=8, gone=[opportunity]), posted),
        (c.JobTaken(broker_id=broker, job_id=job, opportunity_id=opportunity, quest_id=f"broker:{opportunity}",
                    grade="F", source="authored", minute=60), claimed),
        (others, hunted),
        (c.PushApplied(opportunity_id="pressure:p:1"), pushed),
        (c.BrokerReportRequested(broker_id=broker, job_id=job), taken),
        (c.JobEnded(broker_id=broker, job_id=job, outcome="completed", ended_at_minute=120), taken),
        (c.JobCompleted(broker_id=broker, job_id=job, paid=100, owed=20, cut=10), taken),
        (c.JobWithdrawn(broker_id=broker, job_id=job, why="fell"), taken),
        (c.JobLoud(broker_id=broker, job_id=job, incident_id="inc:1"), taken),
        (c.OwedCollected(broker_id=broker, job_id=job, amount=20), taken),
        (c.OpportunityEnded(opportunity_id=opportunity, state="done", minute=120), claimed),
        (c.JobWordsWritten(broker_id=broker, job_id=job, title="Rats in the cellar", notice="Clear them."), posted),
        (c.WordsRefused(broker_id=broker, job_id=job, reason="a name not in the job", day=2), posted),
        (c.WordsDue(broker_id=broker, job_ids=[job], day=3), posted),
        (c.StoryPrepared(opportunity_id=f"story:{broker}:1", broker_id=broker, brief_id=f"brief:{broker}:2",
                         grade="C", level=7, draft={"package": {}}, day=2), briefed),
        (pending, doc),
        (c.BriefLapsed(broker_id=broker, brief_id=f"brief:{broker}:2"), briefed),
        (c.BriefRefused(broker_id=broker, brief_id=f"brief:{broker}:2", reason="story: too thin"), briefed),
        (c.WorkersNamed(broker_id=broker, workers={npc: {"renown": 10, "floor_from": 18, "floor_until": 21}}), doc),
        (c.SubjectClosed(subject="goal:npc:x:g", day=3), doc),
        (c.GroupMemberAdded(group_id="group:x", npc_id=npc, group={"name": "The guild"}), doc),
        (c.BrokerKeeperSet(broker_id=broker, npc_id=npc, group_id="group:x"), kept),
    ]


def _law_examples(doc: dict, npc: str, bread: str, holder: str) -> list:
    """The law's changes (crime-and-law.md, 16): an act and its case's life, the law's reach, the cells, bounties."""
    law, act, incident = "faction:x", "act:1:0", "inc:act:1:0"
    committed = c.ActCommitted(act_id=act, law_id=law, kind="theft", victim_id=npc, value=10, decisions=[
        {"npc_id": npc, "decision": "report_later", "due": 0}, {"npc_id": "npc:b", "decision": "hush", "due": 0}])
    acted, _ = reduce(doc, [committed])
    known = c.IncidentKnown(incident_id=incident, law_id=law, act_id=act, kind="theft")
    cased, _ = reduce(acted, [known])
    found = c.OffenceIdentified(law_id=law, incident_id=incident, how="witness", assessed=100, base=50, severity=2)
    identified, _ = reduce(cased, [found])
    hushed, _ = reduce(acted, [c.HushAsked(act_id=act, npc_id="npc:b", coins=5)])
    jailed, _ = reduce(doc, [c.Jailed(law_id=law, place_id="p", until=600)])
    held, _ = reduce(doc, [c.ItemsHeld(item_ids=[bread])])
    stolen = f"{bread}!{act}"
    carrying, _ = reduce(acted, [c.ItemAdded(item_id=stolen, name="Bread", fields={"act_id": act})])
    posted = c.BountyPosted(law_id=law, bounty_id="bounty:x:1:0", amount=10, day=1)
    bountied, _ = reduce(doc, [posted])
    alerted = c.WatchAlerted(alert_id="alert:1:0", law_id=law, place_id="p", npc_ids=["npc:g"], arrives_at=10)
    rolled = c.StrongboxRolled(place_id="p", week=1, items=[{"item_id": "item:ring", "name": "Ring"}])
    boxed, _ = reduce(doc, [rolled])
    return [
        (committed, doc), (c.ActNoticed(act_id=act, npc_id="npc:c", decision="quiet"), acted),
        (c.ReportMade(act_id=act, npc_id=npc), acted), (c.DecisionSetAside(act_id=act, npc_id=npc, why="returned"), acted),
        (known, acted), (found, cased), (c.FinePaid(law_id=law, incident_id=incident, coins=10), identified),
        (c.FineRemitted(law_id=law, incident_id=incident, coins=10), identified), (c.FineRaised(law_id=law, incident_id=incident, coins=5), identified),
        (c.OffenceSettled(law_id=law, incident_ids=[incident], how="paid"), identified),
        (c.BribeTaken(law_id=law, incident_id=incident, npc_id="npc:g", coins=5), identified),
        (c.CasesCompacted(law_id=law, act_ids=[act], day=1), identified),
        (alerted, doc), (c.WatchArrived(law_id=law, place_id="p", npc_ids=["npc:g"]), doc),
        (c.ArrestOpened(place_id="p"), doc), (c.AlertClosed(alert_id="alert:1:0"), doc),
        (c.StopMade(place_id="p", day=1), doc), (c.VisitChanged(visit={"place_id": "p"}), doc),
        (c.WarnedOff(place_id="p", day=1), doc), (c.Jailed(law_id=law, place_id="p", until=600), doc),
        (c.Released(law_id=law), jailed), (c.ItemsHeld(item_ids=[bread]), doc), (c.HeldReturned(), held),
        (c.ItemsReturned(owner_id=holder, act_id=act, item_ids=[stolen], to="floor", place_id="p"), carrying),
        (posted, doc), (c.BountyPaid(law_id=law, bounty_id="bounty:x:1:0"), bountied),
        (c.BountyWithdrawn(law_id=law, bounty_id="bounty:x:1:0", how="cleared"), bountied),
        (c.PersonDelivered(npc_id="npc:w", law_id=law), doc), (c.EscortChanged(npc_id="npc:w", law_id=law), doc),
        (c.LockOpened(target_id="p", until=600), doc), (c.PocketTried(npc_id=npc, day=1), doc),
        (c.HushAsked(act_id=act, npc_id="npc:b", coins=5), acted),
        (c.HushSettled(act_id=act, npc_id="npc:b", paid=True), hushed),
        (c.HuntersBribed(law_id=law, until=600), doc), (c.StandingRecovered(group_id="g", delta=1), doc),
        (c.StandingLost(group_id="g", delta=5), doc), (rolled, doc),
        (c.StrongboxTaken(place_id="p", item_indexes=[0]), boxed),
    ]


def _travel_examples(doc: dict) -> list:
    """Travel modes (travel-modes.md, section 12): a ride's row and its marks, and a trip's life."""
    ride = "carry:riding_horse:1"
    added = c.RideAdded(item_id=ride, name="Riding horse", definition_id="carry:riding_horse", number=1)
    owned, _ = reduce(doc, [added])
    trip = c.TripOpened(trip={"trip_id": "t1", "line_id": "line:coach"})
    opened, _ = reduce(doc, [trip])
    return [
        (added, doc), (c.RideMoved(item_id=ride, place="parked", place_id="p"), owned),
        (c.RideFuelUsed(item_id=ride, fuel_units=1, fuel_minutes_used=5), owned),
        (c.RideFuelAdded(item_id=ride, units=2), owned),
        (c.RideNightsNoted(item_id=ride, nights={"3": "road"}), owned),
        (c.RideMarked(item_id=ride, marks={"unfed_days": 1}), owned),
        (c.RideHireExtended(item_id=ride, hired_until=4), owned),
        (trip, doc), (c.TripMoved(trip_id="t1", fields={"status": "held"}), opened),
        (c.TripEventResolved(trip_id="t1", resolved_at=600), opened),
        (c.TripClosed(trip_id="t1", reason="arrived"), opened),
    ]


def _belief_examples(doc: dict, npc: str) -> list:
    """Belief and culture (belief-and-culture.md, section 15): the hero's creed, rites, penance, pilgrimage, sanctuary,
    taboos and pruning; politics' anathemas and a schism's creed and record; family's funeral."""
    held, _ = reduce(doc, [c.CreedTaken(creed="creed:x", day=1)])
    penance = {"creed": "creed:x", "kind": "fast", "through": 3, "set": 1, "deadline": 31}
    doing, _ = reduce(held, [c.PenanceSet(penance=penance)])
    going, _ = reduce(held, [c.PilgrimageBegun(creed="creed:x", destination="p", day=1, deadline=91)])
    sheltered, _ = reduce(doc, [c.SanctuaryTaken(place="p", minute=600, until=600 + 7 * 1440)])
    polity = "polity:founded:x:1"
    founded, _ = reduce(doc, [c.PolityFounded(polity_id=polity, polity={"origin": {"kind": "runtime"}})])
    declared, _ = reduce(founded, [c.AnathemaDeclared(polity_id=polity, subject="hero", creed="creed:x", day=1)])
    attended, _ = reduce(doc, [c.FuneralAttended(death=npc, day=2, place="p", recipients=["kin:a"])])
    return [
        (c.CreedTaken(creed="creed:x", day=1), doc), (c.CreedLeft(creed="creed:x", day=4), held),
        (c.RiteObserved(creed="creed:x", rite="service", day=2, place="p", held=True), held),
        (c.RiteObserved(creed="creed:y", rite="offering", day=2, place="p"), doc),
        (c.PenanceSet(penance=penance), held), (c.PenanceDone(creed="creed:x", day=2), doing),
        (c.PenanceLapsed(creed="creed:x", why="expired", day=31), doing),
        (c.PilgrimageBegun(creed="creed:x", destination="p", day=1, deadline=91), held),
        (c.PilgrimageEnded(creed="creed:x", how="arrived", day=5), going),
        (c.Forgiven(creed="creed:x", through=3), held),
        (c.SanctuaryTaken(place="p", minute=600, until=600 + 7 * 1440), doc),
        (c.SanctuaryLeft(place="p", why="left", minute=900), sheltered),
        (c.TabooBroken(act="theft:1", place="p", day=1, holders=[{"kind": "creed", "id": "creed:x",
                                                                   "taboos": ["work_on_rest_day"]}],
                       everyday=["creed:creed:x|work_on_rest_day"]), doc),
        (c.BeliefPruned(past_kept=[], days_dropped=["0"]), held),
        (c.AnathemaDeclared(polity_id=polity, subject="hero", creed="creed:x", day=1), founded),
        (c.AnathemaLifted(polity_id=polity, subject="hero", why="sitting", day=3), declared),
        (c.CreedFounded(creed={"id": "creed:schism:1", "name": "The Reformed"}), doc),
        (c.SchismRecorded(record={"id": "schism:1", "parent_creed": "creed:x", "new_creed": "creed:schism:1",
                                  "seceding_settlements": ["p"], "share": 500, "seed": 1, "day": 3}), doc),
        (c.FuneralAttended(death=npc, day=2, place="p", recipients=["kin:a"]), doc),
        (c.FuneralRemembered(death=npc, npc_id="kin:a"), attended),
    ]


def _talk_examples(doc: dict) -> list:
    """Talk around the hero (ambient-talk.md, section 8): a conversation heard, joined and closed."""
    heard = c.ConversationHeard(conversation_id="talk:1:p", place_id="p", minute=600, topic_key="small:day",
                                plan={"speakers": ["a", "b"], "kind": "small_talk", "gave": False})
    opened, _ = reduce(doc, [heard])
    return [(heard, doc), (c.ConversationJoined(conversation_id="talk:1:p", also_by="b"), opened),
            (c.ConversationClosed(conversation_id="talk:1:p", reason="left"), opened)]


def _people_examples(doc: dict, npc: str) -> list:
    """The real people's changes (real-people.md): a profile, an ask's life, the hero's manner and a threat."""
    made = c.AskMade(ask_id="ask:1:x", npc_id=npc, subject="fact:x", kind="fact", about="the road", ways={"coin": 5},
                     made_at=600, expires_at=1440)
    opened, _ = reduce(doc, [made])
    met, _ = reduce(opened, [c.AskMet(ask_id="ask:1:x", way="coin", met_at=610)])
    return [
        (c.PersonProfiled(npc_id=npc, profile={"bio": "A herbalist.", "temperament": {"warmth": 3}}), doc),
        (c.ProfileExtended(npc_id=npc, fields={"leanings": {"mercy": "for"}}), doc),
        (made, doc), (c.AskMet(ask_id="ask:1:x", way="coin", met_at=610), opened),
        (c.AskGranted(ask_id="ask:1:x"), met), (c.AskClosed(ask_id="ask:1:x", reason="moot"), opened),
        (c.MannerLanded(npc_id=npc, manner="polite", points=1, day=1), doc),
        (c.ThreatAnswered(npc_id=npc, reaction="ended", day=1), doc),
        (c.ConversationEnded(npc_id=npc, until=2880), doc),
    ]




def _written(change, base: dict) -> set[str]:
    _, patch = reduce(base, [change])
    paths = {tuple(part.replace("~1", "/").replace("~0", "~") for part in op["path"].strip("/").split("/"))
             for op in patch}
    return {_section(path) for path in paths} - {"(sheet)"}


def test_every_pipeline_mechanic_has_one_owner_and_the_pipeline_uses_it() -> None:
    assert set(MECHANIC_OWNERS) == set(get_args(PipelineMechanic))
    imported: set[str] = set()
    for source in TURN_PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
                imported.update(f"{node.module}.{alias.name}" for alias in node.names)
    for module in {*MECHANIC_OWNERS.values(), *TICK_OWNERS, *CONSEQUENCE_OWNERS}:
        importlib.import_module(module)
        local = module.removeprefix("app.apps.rpg.session.turn.")
        assert module in imported or (TURN_PACKAGE / f"{local}.py").exists(), f"the pipeline never uses {module}"


def test_every_pipeline_mechanic_is_named_in_the_turns_outcome() -> None:
    # A mechanic missing from these tables answered every turn it planned with a 500 (the wayside choices, found in a
    # real Vesper-9 run on 2026-12-09: "I'll pay the toll" read as a road encounter's toll).
    from app.apps.rpg.session.turn import run

    mechanics = set(get_args(PipelineMechanic))
    assert set(run._ACTION_TYPE) == mechanics, mechanics ^ set(run._ACTION_TYPE)
    assert set(run._FAMILY) == mechanics, mechanics ^ set(run._FAMILY)


def test_every_pipeline_mechanic_says_what_it_is_to_the_storys_pace() -> None:
    from app.apps.rpg.rules.direction import ACTIVITY

    assert set(ACTIVITY) == set(get_args(PipelineMechanic))
    assert set(ACTIVITY.values()) == {"idle", "neither", "busy"}


def test_every_change_has_an_example_here() -> None:
    assert sorted({change.type for change, _ in _examples(_document())}) == sorted(CHANGE_TYPES)  # some have two


EXAMPLES = len(_examples(_document()))  # some changes have two (every one is checked)


@pytest.mark.parametrize("index", range(EXAMPLES))
def test_each_change_writes_only_the_sections_it_owns(index: int) -> None:
    change, base = _examples(_document())[index]
    written = _written(change, base)
    assert "(no section)" not in written or "(no section)" in CHANGE_WRITES[change.type], (
        f"{change.type} writes a path no section owns")
    assert written <= CHANGE_WRITES[change.type], f"{change.type} writes {sorted(written - CHANGE_WRITES[change.type])}"


def test_each_section_has_the_writers_declared_and_no_others() -> None:
    writers: dict[str, set[str]] = {}
    for kind, sections in CHANGE_WRITES.items():
        for section in sections:
            writers.setdefault(section, set()).add(kind)
    assert set(writers) - {"(no section)"} <= set(SECTION_PATHS)
    assert writers["location"] == {"location_changed", "presence_changed", "revision_restored", "local_map_entered",
                                   "map_state_projected", "captive_taken"}
    assert writers["combat"] == {"combat_started", "combatant_hp_changed", "combat_ended", "combat_advanced",
                                 "phase_entered", "guard_set", "revision_restored", "yielded_settled",
                                 "guise_tied"}  # an arrest's stranger given a name (stealth-and-intrigue.md, 8)


def test_every_proposal_kind_has_one_owning_rule() -> None:
    from app.apps.rpg.session.turn import proposals

    assert proposals.FOLD_IN_OWNERS == FOLD_IN_OWNERS
    for named in FOLD_IN_OWNERS.values():
        module, function = named.split(":")
        assert module.startswith("app.apps.rpg.rules."), f"{named}: a proposal is folded in by a rule"
        assert callable(getattr(importlib.import_module(module), function))


# Every change type that names a person (by value, nested included) is either an act the reducer refuses against a
# child or a youth (``HARMS``) or harmless to them (family.md, section 4, Q-387). A new type that names a person fails
# here until someone decides which it is.
HARMLESS = frozenset({
    "act_committed", "affection_changed", "ask_made", "beat_advanced", "broker_keeper_set", "check_resolved", "hero_found",
    "companion_equipped", "companion_flagged", "companion_gear_returned", "companion_kind_changed", "companion_left",
    "companion_levelled", "companion_ordered", "companion_paid", "companion_picked", "companion_returned",
    "companion_wage_missed", "conflict_resolved", "conflict_told", "conversation_ended", "decision_set_aside", "decision_delayed",
    "dialogue_exchanged", "encounter_advanced", "encounter_ended", "entry_met", "estate_settled", "kin_news_sent",
    "care_changed", "child_expected", "closeness_changed", "marriage_asked", "milestone_reached",
    "word_passed", "goal_added", "group_member_added", "family_scene", "child_named", "carer_set", "carer_removed",
    "carer_paid", "apprenticed", "strain_counted", "match_made", "stall_kept",
    "lives_expected", "person_born", "lives_named",  # the world's lives: a term, a birth, a name (living-world.md)
    "hero_name_heard", "kin_tied", "kin_untied", "knowledge_added", "knowledge_shared", "lead_noted", "manner_landed",
    "member_needs_changed", "member_power_used", "memory_noted", "pair_regard_changed", "party_reacted", "person_deepened",
    "person_read",  # what someone openly wants, read by a power (powers.md, 6): it asks nothing of them
    "person_profiled", "presence_changed", "profile_extended", "quest_offered", "rebanded_told", "regard_changed",
    "report_made", "revision_restored", "romance_ended", "secret_added", "secret_revealed", "trade_remembered",
    "ultimatum_answered", "ultimatum_opened", "whereabouts_changed", "workers_named", "yielded_settled",
    "work_changed",  # a grown person's work: no rule gives a child a job (undertakings.md, section 4)
    # what the world's people are up to (undertakings.md, section 4): no minor is ever picked or troubled, and a
    # trouble, a stall, a step and a kept character harm no one. ``burgle`` (step 2) is decided again there.
    "trouble_began", "undertaking_began", "step_planned", "step_taken", "character_kept", "venture_opened",
    "venture_closed",
    # a burglary's plan moved and its case worked name no child as doer or victim: those are refused (``HARMS``)
    "plan_changed", "other_act_moved", "undertaking_learned", "hero_part_changed", "doubt_raised", "doubt_answered",
    "doubt_acted", "window_opened",
    "conduct_moved",  # what the hero's own deeds say of them: it names whom a deed was done to and moves nobody else
    # what became of people (conduct-and-character.md, sections 6 and 7): no child changes, and noting harms no one
    "character_changed", "character_noted", "companion_saw",
    "tie_moved",  # how two people feel toward each other moves; it harms no one (social-life.md, section 5)
    "meetings_planned",  # no child is chosen for a meeting (social-life.md, section 4)
    "private_heard",  # nothing about a child is told, and no child tells (social-life.md, section 6)
    # what people want from life (npc-lives.md): never a minor's, and no child is taught or told of
    "aspiration_moved", "trade_level_moved", "lessons_agreed", "lessons_counted", "lessons_ended", "aspiration_learned",
    "settlement_left", "changes_seen",
    "home_moved", "goods_held", "trail_changed",  # a move and goods held (lives-that-change.md, 3; Q-720): no child moves or holds
    "arrest_opened",  # the guards come for the hero at a place: it names no other person
    # a funeral attended and remembered (belief-and-culture.md, section 11): the dead and the kin who remember
    "funeral_attended", "funeral_remembered",
    "guise_looked", "taken_for", "hearing_set", "hearing_moved", "captive_told", "captive_freed", "captive_led", "captors_gone", "help_asked", "help_brought",  # what somebody makes of a look (stealth-and-intrigue.md): it is about the hero
})
# Types that act on a person but whose examples here name none of the example world's people: decided by hand.
DECIDED_BY_HAND = frozenset({"escort_changed", "arrest_opened"})


def _values(value: object):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _values(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _values(item)
    elif isinstance(value, str):
        yield value


def test_every_change_naming_a_person_is_classified_for_children() -> None:
    from app.apps.rpg.foundation.state.reducer import HARMS

    assert not set(HARMS) & HARMLESS
    unclassified = set()
    for change, document in _examples(_document()):
        people = set(document["simulation_state"]["world_model"]["npcs"])
        if set(_values(change.model_dump())) & people and change.type not in {*HARMS, *HARMLESS}:
            unclassified.add(change.type)
    assert not unclassified, f"decide whether these harm a child (HARMS) or not (HARMLESS): {sorted(unclassified)}"
    assert DECIDED_BY_HAND <= {*HARMS, *HARMLESS}


def test_no_child_is_walked_to_the_law() -> None:
    """Review 2026-12-17: escorting a wanted person is refused by the reducer for a child, as any harm is."""
    import pytest

    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, harmed, reduce

    document = _document()
    npcs = document["simulation_state"]["world_model"]["npcs"]
    child = sorted(npcs)[0]
    npcs[child]["age_band"] = "child"
    assert harmed(c.EscortChanged(npc_id=child, law_id="law:x")) == [child]
    with pytest.raises(ChangeRejected):
        reduce(document, [c.EscortChanged(npc_id=child, law_id="law:x")])
    reduce(document, [c.EscortChanged()])  # clearing the escort harms no one


def _partner_states(document: dict) -> dict:
    from app.apps.rpg.foundation.state import kinship

    return {tie_id: (tie.get("state"), tie.get("ended"))
            for tie_id, tie in kinship.ties(document["simulation_state"], include_ended=True).items()
            if tie.get("kind") == "partner"}


def test_every_change_that_moves_a_partner_tie_is_on_partner_writes() -> None:
    """The one-partner invariant (family.md, section 3, Q-381): a change that makes a partner tie or changes its state
    is on ``PARTNER_WRITES``, whose branches call ``partner_free``."""
    from app.apps.rpg.foundation.state.family_book import PARTNER_WRITES

    moved = set()
    for change, document in _examples(_document()):
        after, _ = reduce(document, [change])
        if _partner_states(after) != _partner_states(document):
            moved.add(change.type)
    assert moved and moved <= set(PARTNER_WRITES), sorted(moved - set(PARTNER_WRITES))


def test_every_partner_maker_refuses_a_second_partner() -> None:
    from app.apps.rpg.foundation.state.family_book import PARTNER_MAKERS
    from app.apps.rpg.foundation.state.reducer import ChangeRejected

    document = _document()
    npc = "npc:elyra-moonroot"
    other = next(person for person in sorted(document["simulation_state"]["world_model"]["npcs"]) if person != npc)
    first = {"id": f"kin:committed:{npc}:3", "kind": "partner", "a": "hero", "b": npc, "state": "couple"}
    tied, _ = reduce(document, [c.KinTied(tie=first)])
    second = {**first, "id": f"kin:committed:{other}:4", "b": other}
    sim = tied["simulation_state"]
    conflicted = {**tied, "simulation_state": {**sim, "family": {**sim["family"], "conflicts": {other: {"day": 4}}}}}
    breach = {**tied, "simulation_state": {**sim, "family": {**sim["family"], "ties": {
        **sim["family"]["ties"], second["id"]: {**second, "source": "made"}}}}}  # a legacy breach, then a wedding
    tries = {"kin_tied": (c.KinTied(tie=second), tied),
             "conflict_resolved": (c.ConflictResolved(npc_id=other, tie=second), conflicted),
             "wed": (c.Wed(tie_id=first["id"], day=5), breach),
             "hero_kin_made": (c.HeroKinMade(people=[{"id": "person:hero_kin:1", "name": "Mara"}], ties=[
                 {"id": "kin:hero:1:partner", "kind": "partner", "a": "hero", "b": "person:hero_kin:1",
                  "state": "wed"}]), tied),
             "match_made": (c.MatchMade(tie={"id": "kin:match:x", "kind": "partner", "a": "hero", "b": other,
                                             "state": "wed", "since": 5}, polity_id="faction:x", day=5), tied)}
    assert set(tries) == set(PARTNER_MAKERS)
    for change, base in tries.values():
        with pytest.raises(ChangeRejected):
            reduce(base, [change])


def test_every_change_that_kills_a_person_is_on_death_changes() -> None:
    """Every death is heard (family.md, section 5): a change that flips a person's ``dead`` is on ``DEATH_CHANGES``,
    the one list family's step reads deaths through."""
    from app.apps.rpg.foundation.state.family_book import DEATH_CHANGES

    killing = set()
    for change, document in _examples(_document()):
        before = {npc for npc, row in document["simulation_state"]["world_model"]["npcs"].items()
                  if isinstance(row, dict) and row.get("dead") is True}
        after, _ = reduce(document, [change])
        dead = {npc for npc, row in after["simulation_state"]["world_model"]["npcs"].items()
                if isinstance(row, dict) and row.get("dead") is True}
        if dead - before:
            killing.add(change.type)
    assert killing and killing <= set(DEATH_CHANGES), sorted(killing - set(DEATH_CHANGES))

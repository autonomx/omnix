"""RQ-2.9 (roadmap §4.3): one owner per mechanic, and one writer per state section.

Each mechanic on the turn pipeline has one rule that owns it (``rules/mechanics.py``). Every change of the closed
vocabulary writes only the document sections it is declared to (``CHANGE_WRITES``), as the sections themselves name
their paths (``SECTION_PATHS``); a change that writes another section, or a path no section owns, fails here, so a
second writer of a section has to be declared. Writes outside the reducer on the turn path are AL019's.
"""
from __future__ import annotations

import ast
import gzip
import importlib
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import get_args

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.changes import CHANGE_TYPES
from app.apps.rpg.foundation.state.extract import CHANGE_SECTIONS
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.sections import SECTION_PATHS
from app.apps.rpg.session.campaign_state import upcast_campaign_document
from app.apps.rpg.rules.mechanics import Fooled, MECHANICS, Pace, PipelineMechanic
from app.apps.rpg.session.turn import resolution
from app.apps.rpg.session.turn.resolution import RESOLVERS
from tests.unit.rpg.change_examples import _examples

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
TURN_PACKAGE = Path(__file__).resolve().parents[3] / "app" / "apps" / "rpg" / "session" / "turn"

MECHANIC_OWNERS = {name: f"app.apps.rpg.{row.owner}" for name, row in MECHANICS.items()}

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
               "app.apps.rpg.rules.health.day",  # illness, injuries and outbreaks (disease-and-medicine.md, 3 and 7)
               "app.apps.rpg.rules.places.works",  # fires, storms and the work on buildings (building-and-places.md, 6)
               "app.apps.rpg.rules.places.known",  # what the hero learned of the buildings (building-and-places.md, 3.5)
               "app.apps.rpg.rules.nature.day",  # floods and wildfires, first in the day (living-nature.md, 4.2)
               "app.apps.rpg.rules.nature.staying", "app.apps.rpg.rules.nature.news",  # what staying costs, and word of them (4.4)
               "app.apps.rpg.rules.nature.animals",  # the hero's animal: its day, and where it is at the end (5.3)
               "app.apps.rpg.rules.later",  # facts whose day has come (delayed-consequences.md, 3)
               "app.apps.rpg.rules.character.day")  # who changes today, last of all (conduct-and-character.md, 6)

# What a turn led to (step 5), judged after every turn: what the hero now knows (EV-1).
CONSEQUENCE_OWNERS = ("app.apps.rpg.rules.hero_knowledge", "app.apps.rpg.rules.direction",
                      "app.apps.rpg.rules.intrigue.guise", "app.apps.rpg.rules.intrigue.hiding", "app.apps.rpg.rules.intrigue.captives_day",  # a guise or a hiding place ended
                      "app.apps.rpg.rules.intrigue.uncover",  # a guard who won't have a covered face (the same, 5)
                      # a look put to the hero by a law, and what that is to those who took them for it (the same, 7, 8)
                      "app.apps.rpg.rules.intrigue.tie", "app.apps.rpg.rules.intrigue.as_seen",
                      "app.apps.rpg.rules.exploration",
                      "app.apps.rpg.rules.quest.held",  # a quest's time while a flood keeps the hero from it (living-nature.md, 4.4)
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
                      "app.apps.rpg.rules.places.known",  # the buildings the hero saw or heard of (building-and-places.md)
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
    "gm_layer": "app.apps.rpg.rules.quest.writing:fold_layer",  # deep-quests.md, 5
    "gm_life_chapter": "app.apps.rpg.rules.life_stories.telling:fold_chapter",  # life-stories.md, 4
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
    "treatment_given": {"(no section)"},  # read by the word of what the hero did (disease-and-medicine.md, 5)
    "purse_changed": {"inventory", "economy"},  # the coin's other side, an account of the world economy's
    "estate_settled": {"economy", "family"},  # the coin moved by the economy, the estate recorded (family.md, 5)
    "child_born": {"family", "world"},  # a new person of the world, then family's record (family.md, 8)
    # a fact's write takes the next number, kept beside the rows that wait (delayed-consequences.md, 3)
    "fact_set": {"facts", "later_facts"}, "fact_claimed": {"facts", "later_facts"},
    "hero_kin_made": {"family", "world"},  # the hero's own kin, new people of the world (family.md, 9)
    "child_named": {"world"},  # the hero names their child: the person's own row (family.md, 8)
    # what they did, and the spot or thing it took, the hero's pack included (deep-quests.md, 2)
    "pushed_back": {"quests", "world", "inventory"},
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
    # a deep quest's clue may be a thing, put where it lay or in the pack; a thing given away, sold or used is kept on
    # the quest it was a clue of, and a thing looked at closely is marked where it is (deep-quests.md, section 8)
    "clue_found": {"quests", "world", "inventory"}, "item_removed": {"inventory", "quests"},
    "sight_seen": {"inventory", "world"},
    "text_read": {"finds"}, "piece_found": {"finds"}, "story_known": {"finds"}, "story_told": {"finds"},
    # a thing known for what it is, wherever it lies (finds-and-old-stories.md, section 5)
    "thing_recognized": {"inventory", "world", "law", "party", "player"},
    # a building put up or taken down is a place of the world, and a holding on one says whose it is (section 8.3)
    "place_raised": {"place_works", "world"}, "place_cleared": {"place_works", "world"},
    "holding_changed": {"economy", "world"},
    # a member's gear (party.md, 5): the thing moves between the pack and the member, and the hero's slots let go of it
    "companion_equipped": {"party", "inventory"}, "companion_gear_returned": {"party", "inventory"},
    # what the hero lent comes back to the pack; a companion's illness and hurts go with them and come back
    "companion_left": {"party", "inventory", "health"}, "companion_joined": {"party", "health"},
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
    "check_resolved": {"player"}, "perk_used": {"player"},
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


def _written(change, base: dict) -> set[str]:
    _, patch = reduce(base, [change])
    paths = {tuple(part.replace("~1", "/").replace("~0", "~") for part in op["path"].strip("/").split("/"))
             for op in patch}
    return {_section(path) for path in paths} - {"(sheet)"}


def test_every_pipeline_mechanic_has_one_owner_and_the_pipeline_uses_it() -> None:
    assert set(MECHANIC_OWNERS) == set(get_args(PipelineMechanic))
    imported: set[str] = set()
    for source in TURN_PACKAGE.rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
                imported.update(f"{node.module}.{alias.name}" for alias in node.names)
    for module in {*MECHANIC_OWNERS.values(), *TICK_OWNERS, *CONSEQUENCE_OWNERS}:
        importlib.import_module(module)
        local = module.removeprefix("app.apps.rpg.session.turn.")
        assert module in imported or (TURN_PACKAGE / f"{local}.py").exists(), f"the pipeline never uses {module}"


def test_every_mechanic_has_a_resolver() -> None:
    assert set(RESOLVERS) == set(MECHANICS)


def _imported_by(module: str) -> set[str]:
    source = Path(str(importlib.import_module(module).__file__)).read_text(encoding="utf-8")
    return {name for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom) and node.module
            for name in (node.module, *(f"{node.module}.{alias.name}" for alias in node.names))
            if name.startswith("app.apps.rpg")}


def _is_module(name: str) -> bool:
    return importlib.util.find_spec(name.rpartition(".")[0]).submodule_search_locations is not None and (
        importlib.util.find_spec(name) is not None)


def test_a_mechanics_resolver_reaches_the_owner_its_row_names() -> None:
    """The row is a claim; this is its check, from the code. A resolver's module, or a rule it calls, imports the
    owner. The mechanics of the screens alone (``_by_its_own_route``) are never resolved by a turn's line."""
    for name, resolver in RESOLVERS.items():
        if resolver is resolution._by_its_own_route:
            continue
        rule = resolver.__closure__[0].cell_contents if resolver.__closure__ else resolver
        module = rule.__module__
        if rule.__name__ == "<lambda>":  # ``lambda play: powers.use_ability(...)``
            called = getattr(resolution, rule.__code__.co_names[0])
            module = called.__name__ if isinstance(called, ModuleType) else called.__module__
        near = {module} | _imported_by(module)
        owner = MECHANIC_OWNERS[name]
        assert owner in near or any(owner in _imported_by(rule) for rule in near if _is_module(rule)), (name, module)


def test_every_row_of_the_table_answers_with_one_of_its_words() -> None:
    # A mechanic missing from the tables this one replaced answered every turn it planned with a 500 (the wayside
    # choices, found in a real Vesper-9 run on 2026-12-09: "I'll pay the toll" read as a road encounter's toll).
    for name, row in MECHANICS.items():
        assert row.action and row.family, name
        assert row.pace in get_args(Pace) and row.fooled in get_args(Fooled), name


def test_every_change_has_an_example_here() -> None:
    assert sorted({change.type for change, _ in _examples(_document())}) == sorted(CHANGE_TYPES)  # some have two


EXAMPLES = _examples(_document())  # made once, for every case; some changes have two (every one is checked)


@pytest.mark.parametrize("index", range(len(EXAMPLES)))
def test_each_change_writes_only_the_sections_it_owns(index: int) -> None:
    change, base = EXAMPLES[index]
    written = _written(change, base)
    assert "(no section)" not in written or "(no section)" in CHANGE_WRITES[change.type], (
        f"{change.type} writes a path no section owns")
    assert written <= CHANGE_WRITES[change.type], f"{change.type} writes {sorted(written - CHANGE_WRITES[change.type])}"


@pytest.mark.parametrize("index", range(len(EXAMPLES)))
def test_no_change_writes_the_worlds_canon_which_a_copy_shares(index: int) -> None:
    change, base = EXAMPLES[index]
    canon = {"facts": [{"id": "fact:one"}], "discovery_state": {"pages": {}}}
    before = {**base, "campaign_bible_projection": canon}
    after, patch = reduce(before, [change])
    assert after["campaign_bible_projection"] is canon == {"facts": [{"id": "fact:one"}], "discovery_state": {"pages": {}}}
    assert not any(op["path"].startswith("/campaign_bible_projection") for op in patch)
    assert all(after[key] is not base[key] for key in ("simulation_state", "state", "runtime_state") if key in base)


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
# child or a youth (its class says ``harms``) or harmless to them (family.md, section 4, Q-387). A new type that names a
# person fails here until someone decides which it is.
HARMS = frozenset(model.model_fields["type"].default for model in get_args(get_args(c.StateChange)[0]) if model.harms)
HARMLESS = frozenset({
    "act_committed", "affection_changed", "ask_made", "beat_advanced", "broker_keeper_set", "check_resolved", "hero_found",
    "companion_equipped", "companion_flagged", "companion_gear_returned", "companion_kind_changed", "companion_left",
    "companion_levelled", "companion_ordered", "companion_paid", "companion_picked", "companion_returned",
    "companion_wage_missed", "conflict_resolved", "conflict_told", "conversation_ended", "decision_set_aside", "decision_delayed",
    "dialogue_exchanged", "encounter_advanced", "encounter_ended", "entry_met", "estate_settled", "kin_news_sent",
    "care_changed", "child_expected", "closeness_changed", "help_given", "marriage_asked", "milestone_reached",
    "word_passed", "goal_added", "group_member_added", "family_scene", "child_named", "carer_set", "carer_removed",
    "carer_paid", "apprenticed", "strain_counted", "match_made", "stall_kept",
    # a deep quest's (deep-quests.md): a line learnt, a person put out of reach by another change, a memory taken
    "clue_found", "clue_lost", "knowledge_forgotten", "question_heard", "pushed_back",
    "lives_expected", "person_born", "lives_named",  # the world's lives: a term, a birth, a name (living-world.md)
    "hero_name_heard", "kin_tied", "kin_untied", "knowledge_added", "knowledge_shared", "lead_noted", "manner_landed",
    "member_needs_changed", "member_power_used", "memory_noted", "pair_regard_changed", "party_reacted", "person_deepened",
    "story_told",  # an old story told to somebody (finds-and-old-stories.md, 6)
    "person_read",  # what someone openly wants, read by a power (powers.md, 6): it asks nothing of them
    "person_profiled", "presence_changed", "profile_extended", "quest_offered", "rebanded_told", "regard_changed",
    "report_made", "revision_restored", "romance_ended", "secret_added", "secret_revealed", "trade_remembered",
    "ultimatum_answered", "ultimatum_opened", "whereabouts_changed", "workers_named", "yielded_settled",
    "work_changed",  # a grown person's work: no rule gives a child a job (undertakings.md, section 4)
    # what the world's people are up to (undertakings.md, section 4): no minor is ever picked or troubled, and a
    # trouble, a stall, a step and a kept character harm no one. ``burgle`` (step 2) is decided again there.
    "trouble_began", "trouble_eased", "road_watched", "undertaking_began", "step_planned", "step_taken", "character_kept", "venture_opened",
    "venture_closed",
    # a burglary's plan moved and its case worked name no child as doer or victim: those are refused (``HARMS``)
    "plan_changed", "other_act_moved", "undertaking_learned", "hero_part_changed", "doubt_raised", "doubt_answered",
    "doubt_acted", "window_opened",
    # a child can fall sick and get well, never gravely, and care harms nobody (disease-and-medicine.md, 3 and 5)
    "person_fell_sick", "person_course_changed", "person_recovered", "health_noted", "treatment_given",
    "outbreak_exposed", "health_day_kept",
    # what waits on the player: a question open, acts left to do (after-hollowmere-plan.md, section 1): words and ids
    "question_asked", "question_closed", "acts_left", "acts_dropped",
    "day_passed", "days_stopped",  # days let pass in one turn (section 2): which day, and what has stopped them
    "conduct_moved",  # what the hero's own deeds say of them: it names whom a deed was done to and moves nobody else
    # what became of people (conduct-and-character.md, sections 6 and 7): no child changes, and noting harms no one
    "character_changed", "character_noted", "companion_saw",
    "tie_moved",  # how two people feel toward each other moves; it harms no one (social-life.md, section 5)
    "peace_moved",  # the hero between two people at odds, no child ever one of them (life-stories-next.md, section 4)
    "meetings_planned",  # no child is chosen for a meeting (social-life.md, section 4)
    "private_heard",  # nothing about a child is told, and no child tells (social-life.md, section 6)
    # what people want from life (npc-lives.md): never a minor's, and no child is taught or told of
    "aspiration_moved", "trade_level_moved", "lessons_agreed", "lessons_counted", "lessons_ended", "aspiration_learned",
    "settlement_left", "changes_seen",
    # a record of what came about, and its words: neither moves anybody, and no child is followed (life-stories.md, 2)
    "life_stories_kept", "life_story_told",
    "home_moved", "goods_held", "trail_changed",  # a move and goods held (lives-that-change.md, 3; Q-720): no child moves or holds
    "arrest_opened",  # the guards come for the hero at a place: it names no other person
    # a funeral attended and remembered (belief-and-culture.md, section 11): the dead and the kin who remember
    "funeral_attended", "funeral_remembered",
    # a game, a stake back, a contest: those drawn are grown, and a child plays for nothing alone (leisure.md, 2)
    "game_played", "stake_returned", "contest_entered", "contest_resolved",
    "pattern_learned",  # who taught the hero how a thing is made (professions.md, 4)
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
    assert not HARMS & HARMLESS
    unclassified = set()
    for change, document in _examples(_document()):
        people = set(document["simulation_state"]["world_model"]["npcs"])
        if set(_values(change.model_dump())) & people and change.type not in {*HARMS, *HARMLESS}:
            unclassified.add(change.type)
    assert not unclassified, f"decide whether these harm a child (harms on the class) or not (HARMLESS): {sorted(unclassified)}"
    assert DECIDED_BY_HAND <= {*HARMS, *HARMLESS}


def test_every_change_has_one_function_that_writes_it() -> None:
    from app.apps.rpg.foundation.state.reduce_table import HANDLERS, writes

    assert set(HANDLERS) == set(get_args(get_args(c.StateChange)[0]))
    with pytest.raises(TypeError, match="PurseChanged is written by"):
        writes(c.PurseChanged)(lambda writer, change: None)


def test_no_child_is_walked_to_the_law() -> None:
    """Review 2026-12-17: escorting a wanted person is refused by the reducer for a child, as any harm is."""
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce

    document = _document()
    npcs = document["simulation_state"]["world_model"]["npcs"]
    child = sorted(npcs)[0]
    npcs[child]["age_band"] = "child"
    assert c.EscortChanged(npc_id=child, law_id="law:x").harmed() == [child]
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

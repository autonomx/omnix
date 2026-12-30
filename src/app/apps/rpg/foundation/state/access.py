"""Where a campaign document keeps its sections, named once (AL020).

Each accessor returns what its holder keeps under the section's key, as the holder keeps it (the same object, or
``None`` when it keeps none): a caller that read ``holder.get("player_state")`` reads ``player_state_of(holder)``
and nothing else changes. The holders are the document (its simulation and runtime state), the simulation (the
hero, the world model, the people, quests, fights) and the hero (their pack and party). The typed models of the
sections are ``sections.py``'s; this is where their keys live.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _kept(holder: Any, key: str) -> Any:
    return holder.get(key) if isinstance(holder, Mapping) else None


def simulation_state_of(document: Any) -> Any:
    return _kept(document, "simulation_state")


def runtime_state_of(document: Any) -> Any:
    return _kept(document, "runtime_state")


def player_state_of(simulation: Any) -> Any:
    return _kept(simulation, "player_state")


def world_model_of(simulation: Any) -> Any:
    return _kept(simulation, "world_model")


def npc_index_of(holder: Any) -> Any:
    """The people's index: the simulation's, or the runtime's copy of it."""
    return _kept(holder, "npc_index")


def present_npc_state_of(simulation: Any) -> Any:
    return _kept(simulation, "present_npc_state")


def quest_state_of(simulation: Any) -> Any:
    return _kept(simulation, "quest_state")


def combat_state_of(simulation: Any) -> Any:
    return _kept(simulation, "combat_state")


def survival_of(simulation: Any) -> Any:
    return _kept(simulation, "survival")


def economy_state_of(simulation: Any) -> Any:
    return _kept(simulation, "economy_state")


def world_economy_of(simulation: Any) -> Any:
    """The world's economy as it runs (docs/rpg/design/world-economy.md, section 23): its accounts, stock, counters
    and ledger. Apart from ``economy_state``, the setup data the world tick replaces whole."""
    return _kept(simulation, "world_economy")


def politics_of(simulation: Any) -> Any:
    """The world's politics as it runs (docs/rpg/design/politics.md, section 22): polities, the authority overlay,
    the occupiers' watch rows, policies, forces and the rest. Absent in a world without politics."""
    return _kept(simulation, "politics")


def travel_state_of(simulation: Any) -> Any:
    return _kept(simulation, "travel_state")


def inventory_state_of(player: Any) -> Any:
    """The hero's pack: the store the reducer keeps (``player_state.inventory_state``)."""
    return _kept(player, "inventory_state")


def party_state_of(player: Any) -> Any:
    return _kept(player, "party_state")


ACCESSORS = {
    "simulation_state": simulation_state_of, "runtime_state": runtime_state_of, "player_state": player_state_of,
    "world_model": world_model_of, "npc_index": npc_index_of, "present_npc_state": present_npc_state_of,
    "quest_state": quest_state_of, "combat_state": combat_state_of, "survival": survival_of,
    "economy_state": economy_state_of, "world_economy": world_economy_of, "politics": politics_of,
    "travel_state": travel_state_of, "inventory_state": inventory_state_of,
    "party_state": party_state_of,
}


# The fields the turn path reads straight off the simulation and the runtime state, named here once as well.

def rng_seed_of(simulation: Any) -> Any:
    return _kept(simulation, "rng_seed")


def campaign_rules_of(simulation: Any) -> Any:
    return _kept(simulation, "campaign_rules")


def campaign_mechanics_of(simulation: Any) -> Any:
    return _kept(simulation, "campaign_mechanics")


def campaign_end_of(simulation: Any) -> Any:
    return _kept(simulation, "campaign_end")


def presentation_state_of(simulation: Any) -> Any:
    return _kept(simulation, "presentation_state")


def memory_state_of(simulation: Any) -> Any:
    return _kept(simulation, "memory_state")


def climate_survival_of(simulation: Any) -> Any:
    return _kept(simulation, "climate_survival")


def needs_of(simulation: Any) -> Any:
    return _kept(simulation, "needs")


def hero_knowledge_of(simulation: Any) -> Any:
    """What the hero knows (EV-1): ``{"entries": {entry id: {"kind", "tick"}}}``."""
    return _kept(simulation, "hero_knowledge")


def world_facts_of(simulation: Any) -> Any:
    """The world's facts (EV-1): ``{fact id: {"value", "source", "known", "tick"}}``, and since version 68 their
    orders, cause and what the hero last knew (``foundation/state/facts_book.py``)."""
    return _kept(simulation, "world_facts")


def later_facts_of(simulation: Any) -> Any:
    """The facts that wait for their day (delayed-consequences.md, section 7): ``{"made", "order", "rows"}``."""
    return _kept(simulation, "later_facts")


def group_standing_of(simulation: Any) -> Any:
    """Each group's standing with the hero (EV-1): ``{group id: -100..100}``."""
    return _kept(simulation, "group_standing")


def goal_state_of(simulation: Any) -> Any:
    """How far each person has come toward their goals (EV-4): ``{npc id: {goal id: {"beats", "location_id",
    "activity", "gone", "day"}}}``."""
    return _kept(simulation, "npc_goal_state")


def people_memory_of(simulation: Any) -> Any:
    """What each of the world's people remembers of the hero (memory.md): ``{npc id: [{"memory_id", "day", "kind",
    "subject", "event", "text", "importance", "status"}]}``, oldest first."""
    return _kept(simulation, "people_memory")


def npc_profiles_of(simulation: Any) -> Any:
    """Who each person is, as their profile came into the campaign (real-people.md, 1): ``{npc id: {"bio",
    "temperament": {"warmth", "caution", "greed", "candour", "temper"}, "interests", "values", "shields", "manner",
    "wants", "soft_spots", "sore_spots", "favour_item", "provenance"}}``. An authored profile is read from the world
    model's person (``profile``) instead."""
    return _kept(simulation, "npc_profiles")


def npc_asks_of(simulation: Any) -> Any:
    """What people asked of the hero (real-people.md, 2): ``{ask id: {"ask_id", "npc_id", "subject", "kind", "about",
    "ways", "made_at", "expires_at", "status": open|met|granted|closed, "met_at", "met_by", "reason"}}``. Read in
    order through ``rules/dialogue/asks.py``, never by key order."""
    return _kept(simulation, "npc_asks")


def npc_manner_of(simulation: Any) -> Any:
    """How the hero's manner landed with each person, today only (real-people.md, 4, version 2): ``{npc id: {"day",
    "points", "counted": [manner]}}``."""
    return _kept(simulation, "npc_manner")


def npc_threats_of(simulation: Any) -> Any:
    """Threats that went wrong (real-people.md, 4, Q-137): ``{npc id: {"answered": [{"reaction", "day"}],
    "ended_until": minute}}``."""
    return _kept(simulation, "npc_threats")


def active_rumors_of(simulation: Any) -> Any:
    """The rumours going about (EV-4): ``[{"rumour_id", "place_id", "text_id", "text", "source", "day", "heard"}]``."""
    return _kept(simulation, "active_rumors")


def dialogue_of(simulation: Any) -> Any:
    """What was said with the world's people: ``{"exchanges": {npc id: [{"player", "npc", "tick"}]}, "known_facts":
    {npc id: [fact id]}, "knows_hero_name": [npc id]}``; the last, who has heard the hero's name (Q-128). An exchange of
    small talk has a ``small_talk`` mark (npc-chatter.md, 6)."""
    return _kept(simulation, "dialogue")


def arc_of(simulation: Any) -> Any:
    """The story threads (main-story.md): ``{"threads": [...], "candidates": [...]}``."""
    return _kept(simulation, "arc")


def direction_of(simulation: Any) -> Any:
    """The game master's bookkeeping (EV-0): ``{"last_event_turn", "events", "complications", "wishes"}``."""
    return _kept(simulation, "direction")


def lore_layer_of(simulation: Any) -> Any:
    """The campaign's lore layer (EV-0, part 2): ``{"entries": {entry id: {"family", "name", "row", "play",
    "provenance"}}}``, what the game master invented, played beside the canon."""
    return _kept(simulation, "lore_layer")


def area_detail_of(simulation: Any) -> Any:
    """What each larger area has had filled in (EV-10): ``{area id: {"entries": [{"entry_id", "kind"}], "lore": [..]}}``."""
    return _kept(simulation, "area_detail")


def population_of(simulation: Any) -> Any:
    """The towns whose made people the campaign has folded in (population.md): ``{unit id: {"anchor", "places",
    "digest", "slices", "slice_count", "people", "crowd"}}``."""
    return _kept(simulation, "population")


def exploration_of(simulation: Any) -> Any:
    """What exploring found (EV-10): ``{"found": [place id], "cleared": {site id: {room id: how}}}``."""
    return _kept(simulation, "exploration")


def wayside_of(simulation: Any) -> Any:
    """Wayside encounters (encounters.md, Q-86 to Q-90): ``{"deck": {region id: [card]}, "drawn": {region id: count},
    "encounter": the one under way, or none, "met": [the last ones ended]}``."""
    return _kept(simulation, "wayside")


def law_of(simulation: Any) -> Any:
    """What the law knows and what the hero did (crime-and-law.md, section 16): ``{"acts", "cases", "history",
    "standing_lost", "pockets", "hushed", "alerts", "pending_arrests", "stops", "held", "jail", "visit", "warned",
    "locks", "strongbox_hauls", "bounties", "hunters_off", "escort"}``. Read through ``rules/crime/state.py``."""
    return _kept(simulation, "law")


def passage_of(simulation: Any) -> Any:
    """Travel modes (travel-modes.md, sections 9 and 10): ``{"trip": the open trip or {}, "next_ride_number": n,
    "closed": [the last trips closed]}``. Read through ``rules/passage.py`` and ``rules/rides.py``."""
    return _kept(simulation, "passage")


def powers_of(simulation: Any) -> Any:
    """What the campaign's powers left behind (powers.md, 12): ``{"found": {ability: minute}, "trails": {user: {owner:
    [uses]}}, "known": {owner: {user: minute}}, "told": {place: {source: minute}}, "wards": {ward: {"until": minute,
    "told": minute}}, "camps": {place: until}}``. Read through ``rules/powers``."""
    return _kept(simulation, "powers")


def ambient_talk_of(simulation: Any) -> Any:
    """Talk around the hero (ambient-talk.md, section 8): ``{"open": {conversation id: plan}, "heard": [record],
    "recent": [record], "said": {place: {topic key: minute}}, "passed": {place: {kind: count}}, "last": {place:
    minute}}``. Read through ``rules/ambient_talk.py``."""
    return _kept(simulation, "ambient_talk")


def brokers_of(simulation: Any) -> Any:
    """Brokers of paid work (guilds-and-fixers.md, section 15): ``{"opportunities", "counters", "closed", "boards",
    "record", "taken", "workers"}``. Read through ``foundation/state/broker_record.py``."""
    return _kept(simulation, "brokers")


def family_of(simulation: Any) -> Any:
    """Family (docs/rpg/design/family.md, section 13): ``{"ties", "tie_changes", "born", "hero", "home",
    "conflicts", "rebanded", "word_passed", "news", "grief", "feuds", "requests", "talked_round", ...}``. Read through
    ``foundation/state/kinship.py`` and ``rules/family/``."""
    return _kept(simulation, "family")


def word_of(simulation: Any) -> Any:
    """Word (news-and-reputation.md, section 13): ``{"records", "words", "held", "due", "heard", "tried",
    "exposed"}``. Read through ``foundation/state/word_book.py``."""
    return _kept(simulation, "word")


def belief_of(simulation: Any) -> Any:
    """Belief (belief-and-culture.md, section 15): ``{"creed", "rites", "pilgrimages", "pilgrimage", "penance",
    "forgiven_through", "sanctuary", "broken_today"}``. Read through ``foundation/state/belief_record.py``."""
    return _kept(simulation, "belief")


def jobs_of(simulation: Any) -> Any:
    """Work taken since the world was written (undertakings.md, section 3): ``{npc id: {"what", "where", "for",
    "hours", "since", "undertaking", "replaces", "left"}}``. Read through ``rules/occupation.py``."""
    return _kept(simulation, "jobs")


def undertakings_of(simulation: Any) -> Any:
    """What the world's people are up to (undertakings.md, section 14): ``{"troubles", "live", "ended", "rested",
    "bents", "places", "made"}`` (``foundation/state/undertakings_book.py``). Read through ``rules/undertakings``."""
    return _kept(simulation, "undertakings")


def aspirations_of(simulation: Any) -> Any:
    """What the world's people want from life (npc-lives.md, section 10): ``{"known", "people", "trades", "turned",
    "lessons"}`` (``foundation/state/aspirations_book.py``). Read through ``rules/aspirations``."""
    return _kept(simulation, "aspirations")


def life_stories_of(simulation: Any) -> Any:
    """The life story the player follows and the others (life-stories.md, section 4): ``{"open", "aside", "over",
    "deeds"}`` (``foundation/state/life_stories_book.py``), what the hero hasn't heard of too: never sent as it is."""
    return _kept(simulation, "life_stories")


def health_of(simulation: Any) -> Any:
    """Outbreaks, the world's people's illnesses and what healers gave today (disease-and-medicine.md, section 10):
    ``{"outbreaks", "ended", "people", "served", "caravans_through", "pressures_through"}``
    (``foundation/state/health_book.py``). Read through ``rules/health``."""
    return _kept(simulation, "health")


def animal_of(simulation: Any) -> dict[str, Any]:
    """The hero's animal (living-nature.md, 5.3), {} for none: ``foundation/state/animal_book.py``."""
    row = _kept(player_state_of(simulation), "animal")
    return row if isinstance(row, dict) else {}


def handling_of(simulation: Any) -> dict[str, Any]:
    """The beast the hero is winning with food (living-nature.md, 5.2), {} for none."""
    row = _kept(player_state_of(simulation), "handling")
    return row if isinstance(row, dict) else {}


def nature_of(simulation: Any) -> Any:
    """What the land does (living-nature.md, section 6): ``{"told", "events", "burnt", "burnt_known"}``
    (``foundation/state/nature_book.py``). Read through ``rules/nature``; never sent as it is."""
    return _kept(simulation, "nature")


def with_health(simulation: Mapping[str, Any], part: Mapping[str, Any]) -> dict[str, Any]:
    """The simulation read with ``part`` for its health: a rule's own working copy, never the document."""
    return {**simulation, "health": part}


def homes_of(simulation: Any) -> Any:
    """Where the world's people live now and the goods they hold (lives-that-change.md, section 3): ``{"goods",
    "living"}`` (``foundation/state/homes_book.py``). Read through ``rules/homes.py``."""
    return _kept(simulation, "homes")


def place_works_of(simulation: Any) -> Any:
    """The world's buildings since the campaign began (building-and-places.md, 14): what is damaged, shut or ruined,
    what the hero knows of it, what was put up and taken down (``foundation/state/places_book.py``). Read through
    ``rules/places``."""
    return _kept(simulation, "place_works")


def intrigue_of(simulation: Any) -> Any:
    """What the hero hides (stealth-and-intrigue.md, section 16): ``{"worn", "guises", "face", "looks", "taken",
    "held", ...}`` (``foundation/state/intrigue_book.py``); absent until first used. Read through ``rules/intrigue``."""
    return _kept(simulation, "intrigue")


def conduct_of(simulation: Any) -> Any:
    """What the hero's deeds say of them (conduct-and-character.md, section 8): ``{"scales", "words", "acts", "today",
    "attacked", "taken", "confessed", "since"}`` (``foundation/state/conduct_book.py``). Read through
    ``rules/conduct``; no prompt reads it."""
    return _kept(simulation, "conduct")


def characters_of(simulation: Any) -> Any:
    """What events have made of people (conduct-and-character.md, section 8): ``{"changed", "quarters", "swayed",
    "events", "crimes", "noticed", "seen"}`` (``foundation/state/character_book.py``). Read through
    ``rules/character``."""
    return _kept(simulation, "characters")


def social_of(simulation: Any) -> Any:
    """The world's people with each other (social-life.md, section 11): ``{"ties", "today", "heard", "hero_heard"}``
    (``foundation/state/social_book.py``). Read through ``rules/social``."""
    return _kept(simulation, "social")


def ecology_of(simulation: Any) -> Any:
    """The record of the world's creatures (enemies.md, 8 and 16): ``{"last_champion": {"definition_id", "name",
    "turn"}, "names_used": {definition id: [champion names]}}``."""
    return _kept(simulation, "ecology")


def environment_of(simulation: Any) -> Any:
    """The clock and the skies (weather-and-seasons.md, 2.2 and 3): ``{"absolute_minutes", "calendar",
    "environment_seed", "region_id", "climate_profile_id", "weather_since", "skies": {region id:
    {"climate_profile_id", "anchor", "checkpoint"}}, "environment_version"}``. Read through ``rules/weather.py``."""
    return _kept(simulation, "environment")


def interaction_seq_of(runtime: Any) -> Any:
    return _kept(runtime, "interaction_seq")


def state_revision_of(runtime: Any) -> Any:
    return _kept(runtime, "state_revision")


def campaign_calendar_of(runtime: Any) -> Any:
    return _kept(runtime, "campaign_calendar")


def player_journal_of(runtime: Any) -> Any:
    return _kept(runtime, "player_journal")


def causal_applied_turn_keys_of(runtime: Any) -> Any:
    return _kept(runtime, "causal_applied_turn_keys")


def causal_applied_hour_of(runtime: Any) -> Any:
    """The causal runtime's high-water mark: the last absolute hour of the calendar it ticked (politics.md, 10)."""
    return _kept(runtime, "causal_applied_hour")


def day_turned_of(runtime: Any) -> Any:
    """The last day whose turn-over ran (politics.md, section 10), written by ``DayBegan`` alone."""
    return _kept(runtime, "day_turned")


def performance_of(runtime: Any) -> Any:
    return _kept(runtime, "performance")


def turn_count_of(document: Any) -> int:
    """The turns the campaign has counted, and the one reader of them. The reducer writes the count to the sheet
    and the manifest alike (``TurnCounted``); an opening already under way sets the sheet's alone
    (``published_launch``), so the sheet's count comes first and the manifest's answers for a sheet without one."""
    return int(_kept(_kept(document, "state"), "turn_count") or _kept(_kept(document, "manifest"), "turn_count") or 0)


def played_turns_of(document: Any) -> int:
    """The hero's turns played, which cooldowns, the story's pace and encounters count (action-points.md, 7). Outside a
    fight every counted command is one; in a fight only the end of the hero's turn is (``TurnPlayed``). A document
    without the counter has every counted turn as played."""
    played = _kept(_kept(document, "state"), "played_turns")
    return turn_count_of(document) if played is None else int(played)


def hero_of(document: Any) -> dict[str, str]:
    """Who the player plays, as their sheet names them: their name, pronouns and the backstory in the player's own
    words (Q-61), each one the sheet holds; what a model is told of the hero."""
    sheet = _kept(_kept(document, "state"), "player")
    return {key: str(value).strip() for key in ("name", "pronouns", "backstory")
            if (value := _kept(sheet, key)) and str(value).strip()}


def crafts_of(simulation: Any) -> Any:
    """The hero's trades (professions.md, section 10): ``{"trades", "days", "patterns", "made", ...}``
    (``foundation/state/crafts_book.py``); absent until first used. Read through ``rules/crafts``."""
    return _kept(simulation, "crafts")


def finds_of(simulation: Any) -> Any:
    """What the hero read and the old stories they came upon (finds-and-old-stories.md, section 7): ``{"read",
    "stories"}`` (``foundation/state/finds_book.py``); absent until first used. Read through ``rules/finds.py``."""
    return _kept(simulation, "finds")


def leisure_of(simulation: Any) -> Any:
    """Games, wagers and contests (leisure.md, section 3): ``{"winnings", "sittings", "contests", ...}``
    (``foundation/state/leisure_book.py``). Read through ``rules/leisure``."""
    return _kept(simulation, "leisure")


def days_of(simulation: Any) -> Any:
    """Days let pass in one turn (after-hollowmere-plan.md, section 2): ``{"last", "stops"}``, each absent until there is
    one. Read through ``rules/days/marks.py``."""
    return _kept(simulation, "days")


def unfinished_of(simulation: Any) -> Any:
    """What waits on the player (after-hollowmere-plan.md, section 1): ``{"question", "acts", "offered"}``, each absent
    when nothing waits. Read through ``session/turn/waiting.py``."""
    return _kept(simulation, "unfinished")


def with_simulation(document: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The document with this simulation in it, as a trial: what a step of the same turn reads after another. Nothing
    is saved by it."""
    return {**document, "simulation_state": dict(simulation)}


FIELD_ACCESSORS = {
    "rng_seed": rng_seed_of, "campaign_rules": campaign_rules_of, "campaign_mechanics": campaign_mechanics_of,
    "campaign_end": campaign_end_of, "presentation_state": presentation_state_of, "memory_state": memory_state_of,
    "climate_survival": climate_survival_of, "needs": needs_of, "hero_knowledge": hero_knowledge_of,
    "world_facts": world_facts_of, "group_standing": group_standing_of,
    "later_facts": later_facts_of,
    "npc_goal_state": goal_state_of, "people_memory": people_memory_of, "npc_profiles": npc_profiles_of,
    "npc_asks": npc_asks_of, "npc_manner": npc_manner_of, "npc_threats": npc_threats_of, "active_rumors": active_rumors_of, "lore_layer": lore_layer_of, "direction": direction_of,
    "arc": arc_of,
    "area_detail": area_detail_of, "exploration": exploration_of, "population": population_of,
    "wayside": wayside_of, "ecology": ecology_of, "law": law_of, "brokers": brokers_of, "family": family_of, "passage": passage_of, "powers": powers_of,
    "ambient_talk": ambient_talk_of, "word": word_of, "belief": belief_of, "jobs": jobs_of, "undertakings": undertakings_of, "social": social_of, "aspirations": aspirations_of, "life_stories": life_stories_of, "health": health_of, "nature": nature_of, "homes": homes_of, "place_works": place_works_of, "conduct": conduct_of, "intrigue": intrigue_of, "crafts": crafts_of, "finds": finds_of, "leisure": leisure_of,
    "characters": characters_of,
    "interaction_seq": interaction_seq_of,
    "state_revision": state_revision_of, "campaign_calendar": campaign_calendar_of,
    "player_journal": player_journal_of, "causal_applied_turn_keys": causal_applied_turn_keys_of,
    "causal_applied_hour": causal_applied_hour_of, "day_turned": day_turned_of,
    "performance": performance_of, "unfinished": unfinished_of, "days": days_of,
}

__all__ = [
    "ACCESSORS", "FIELD_ACCESSORS", "active_rumors_of", "ambient_talk_of", "animal_of", "handling_of", "arc_of", "belief_of", "area_detail_of", "brokers_of", "campaign_calendar_of", "campaign_end_of", "dialogue_of", "with_simulation",
    "campaign_mechanics_of", "campaign_rules_of", "causal_applied_turn_keys_of", "causal_applied_hour_of", "day_turned_of", "climate_survival_of",
    "combat_state_of", "direction_of", "ecology_of", "economy_state_of", "world_economy_of", "exploration_of", "family_of", "goal_state_of", "group_standing_of",
    "hero_knowledge_of", "hero_of", "interaction_seq_of", "inventory_state_of", "jobs_of", "undertakings_of", "social_of", "aspirations_of", "life_stories_of", "health_of", "nature_of", "homes_of", "place_works_of", "later_facts_of", "conduct_of", "crafts_of", "finds_of", "leisure_of", "intrigue_of", "characters_of", "law_of", "lore_layer_of", "passage_of", "powers_of", "memory_state_of", "needs_of",
    "npc_asks_of", "npc_index_of", "npc_manner_of", "npc_profiles_of", "npc_threats_of", "party_state_of", "people_memory_of", "performance_of", "played_turns_of", "player_journal_of", "player_state_of", "politics_of", "population_of",
    "present_npc_state_of", "presentation_state_of", "quest_state_of", "rng_seed_of", "runtime_state_of",
    "simulation_state_of", "state_revision_of", "survival_of", "travel_state_of", "turn_count_of", "unfinished_of", "wayside_of",
    "word_of", "world_facts_of", "world_model_of",
]

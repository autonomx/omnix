"""A turn's changes, read off the documents before and after it (RQ-1.3).

Until each mechanic proposes its changes to the reducer (RQ-1.4, RQ-2), ``changes_between`` says what a turn
did in the closed vocabulary by comparing the typed sections of the committed document with the document the
turn started from, so ``TurnOutcome.applied_changes`` is real today. Reducing the extracted changes onto the
document before gives the facts of the document after (the test checks it); what the vocabulary does not cover
yet (lore, memory, the world's own bookkeeping) is not reported.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .changes import (
    CombatantHpChanged,
    CombatEnded,
    CombatStarted,
    CompanionJoined,
    CompanionLeft,
    ExperienceGained,
    HpChanged,
    ItemAdded,
    ItemDropped,
    ItemEquipped,
    ItemPickedUp,
    ItemRemoved,
    ItemUnequipped,
    LocationChanged,
    NeedsChanged,
    PresenceChanged,
    PurseChanged,
    QUEST_STATUSES,
    QuestPlaceReached,
    QuestStatusChanged,
    SkillProgressed,
    StateChange,
    TimeAdvanced,
    TurnCounted,
    TurnPlayed,
)
from .sections import InventoryStack
from .view import CampaignStateView

_QUEST_STATUSES = set(QUEST_STATUSES)


def _key(item: InventoryStack) -> str:
    return item.item_id or item.name


def _stacks(items: list[InventoryStack]) -> dict[str, tuple[InventoryStack, int]]:
    stacks: dict[str, tuple[InventoryStack, int]] = {}
    for item in items:
        held = stacks.get(_key(item))
        stacks[_key(item)] = (item, (held[1] if held else 0) + item.quantity)
    return stacks


def _item_changes(before: CampaignStateView, after: CampaignStateView) -> list[StateChange]:
    changes: list[StateChange] = []
    pack_before, pack_after = _stacks(before.inventory.items), _stacks(after.inventory.items)
    ground_delta: dict[tuple[str, str], int] = {}
    for place in set(before.inventory.ground) | set(after.inventory.ground):
        was = _stacks(before.inventory.ground.get(place, []))
        now = _stacks(after.inventory.ground.get(place, []))
        for key in set(was) | set(now):
            delta = (now.get(key, (None, 0))[1]) - (was.get(key, (None, 0))[1])
            if delta:
                ground_delta[(place, key)] = delta
    for key in sorted(set(pack_before) | set(pack_after)):
        item = (pack_after.get(key) or pack_before[key])[0]
        delta = pack_after.get(key, (item, 0))[1] - pack_before.get(key, (item, 0))[1]
        for (place, ground_key), moved in sorted(ground_delta.items()):
            if ground_key != key or not delta or (moved > 0) == (delta > 0):
                continue
            amount = min(abs(delta), abs(moved))
            change: StateChange = (ItemDropped(item_id=key, quantity=amount, location_id=place) if delta < 0
                                   else ItemPickedUp(item_id=key, quantity=amount, location_id=place))
            changes.append(change)
            delta += amount if delta < 0 else -amount
            ground_delta[(place, ground_key)] = moved - amount if moved > 0 else moved + amount
        if delta > 0:
            changes.append(ItemAdded(item_id=key, name=item.name or key, quantity=delta, category=item.category,
                                     fields=dict(item.extensions), definition_id=item.definition_id,
                                     gear=dict(item.gear)))
        elif delta < 0:
            changes.append(ItemRemoved(item_id=key, quantity=-delta))
    for slot in sorted(set(before.inventory.equipment) | set(after.inventory.equipment)):
        worn = after.inventory.equipment.get(slot)
        if worn == before.inventory.equipment.get(slot):
            continue
        changes.append(ItemEquipped(slot=slot, item_id=str(worn)) if worn else ItemUnequipped(slot=slot))
    return changes


def _combat_changes(before: CampaignStateView, after: CampaignStateView) -> list[StateChange]:
    was, now = before.combat, after.combat
    if now.active and not was.active:
        return [CombatStarted(combat_id=now.combat_id,
                              participants={actor: row.hp for actor, row in sorted(now.participants.items())})]
    changes: list[StateChange] = []
    if was.active:
        for actor, row in sorted(now.participants.items()):
            previous = was.participants.get(actor)
            if previous is not None and row.hp != previous.hp:
                changes.append(CombatantHpChanged(actor_id=actor, delta=row.hp - previous.hp))
        if not now.active:
            # Not whoever was called to fight for somebody: they go with their maker, and nobody has to beat them.
            enemies = [row for actor, row in now.participants.items()
                       if actor.startswith("enemy:") and not row.extensions.get("summoned_by")]
            hero = now.participants.get("player")
            if enemies and all(row.hp <= 0 for row in enemies):
                outcome = "victory"
            elif hero is not None and hero.hp <= 0:
                outcome = "defeat"
            elif "fled" in str(now.extensions.get("outcome") or now.extensions.get("end_reason") or ""):
                outcome = "fled"
            else:
                outcome = "ended"
            changes.append(CombatEnded(outcome=outcome))  # type: ignore[arg-type]
    return changes


def changes_between(before_document: Mapping[str, Any], after_document: Mapping[str, Any]) -> list[StateChange]:
    """What a turn changed, in the closed vocabulary, from the document it began with and the one it committed."""
    before, after = CampaignStateView(before_document), CampaignStateView(after_document)
    changes: list[StateChange] = []
    if after.time.turn_count != before.time.turn_count:
        changes.append(TurnCounted(turn_count=after.time.turn_count))
    if after.time.played_turns != before.time.played_turns:
        changes.append(TurnPlayed(played_turns=after.time.played_turns))
    if after.time.tick > before.time.tick:
        changes.append(TimeAdvanced(ticks=after.time.tick - before.time.tick))
    if after.location.location_id and after.location.location_id != before.location.location_id:
        changes.append(LocationChanged(location_id=after.location.location_id,
                                       location_name=after.location.location_name))
    if after.npcs.present_npc_ids != before.npcs.present_npc_ids and after.location.location_id:
        changes.append(PresenceChanged(location_id=after.location.location_id,
                                       present_npc_ids=tuple(after.npcs.present_npc_ids)))
    purse_before = before.inventory.purse.total_copper if before.inventory.purse else 0
    purse_after = after.inventory.purse.total_copper if after.inventory.purse else 0
    if after.inventory.purse is not None and purse_after != purse_before:
        changes.append(PurseChanged(delta_copper=purse_after - purse_before, counterparty="diff"))  # display only
    changes.extend(_item_changes(before, after))
    if after.player.hp is not None and before.player.hp is not None and after.player.hp != before.player.hp:
        changes.append(HpChanged(delta=after.player.hp - before.player.hp))
    if after.player.xp > before.player.xp:
        changes.append(ExperienceGained(amount=after.player.xp - before.player.xp))
    for skill_id, skill in sorted(after.player.skills.items()):
        previous = before.player.skills.get(skill_id)
        was = (previous.level, previous.xp) if previous is not None else (0, 0)  # a skill sheet appears untrained
        if was != (skill.level, skill.xp):
            changes.append(SkillProgressed(skill_id=skill_id, level=skill.level, xp=skill.xp,
                                           xp_to_next=max(1, skill.xp_to_next)))
    needs = {need: getattr(after.survival, need) - getattr(before.survival, need)
             for need in ("hunger", "thirst", "fatigue")}
    if any(needs.values()):
        changes.append(NeedsChanged(**needs))
    quests_before = {quest.quest_id: quest for quest in before.quests.quests}
    for quest in after.quests.quests:
        earlier = quests_before.get(quest.quest_id)
        if earlier is None:
            continue
        if quest.status != earlier.status and quest.status in _QUEST_STATUSES:
            changes.append(QuestStatusChanged(quest_id=quest.quest_id, status=quest.status))  # type: ignore[arg-type]
        for place in quest.visited_locations:
            if place not in earlier.visited_locations:
                changes.append(QuestPlaceReached(quest_id=quest.quest_id, location_id=place))
    party_before = {companion.npc_id for companion in before.party.companions}
    party_after = {companion.npc_id: companion for companion in after.party.companions}
    for npc_id, companion in party_after.items():
        if npc_id not in party_before:
            changes.append(CompanionJoined(npc_id=npc_id, name=companion.name or npc_id, role=companion.role or "companion",
                                           limit=max(3, len(party_after)), max_hp=max(1, companion.max_hp or 100)))
    for npc_id in sorted(party_before - set(party_after)):
        changes.append(CompanionLeft(npc_id=npc_id))
    changes.extend(_combat_changes(before, after))
    return changes


# The section each change type belongs to: what the play screen refreshes after a turn.
CHANGE_SECTIONS: dict[str, str] = {
    "purse_changed": "inventory", "item_added": "inventory", "item_removed": "inventory",
    "item_dropped": "inventory", "item_picked_up": "inventory", "item_equipped": "inventory",
    "item_unequipped": "inventory", "hp_changed": "player", "experience_gained": "player",
    "skill_progressed": "player", "location_changed": "location", "presence_changed": "npcs",
    "time_advanced": "time", "turn_counted": "time", "turn_played": "time", "day_began": "time", "needs_changed": "survival",
    "needs_set": "survival", "body_clocked": "survival", "attributes_worn": "survival", "effect_gained": "survival",
    "effect_ended": "survival", "foraged": "survival", "waterskin_changed": "survival", "supplies_noted": "survival",
    "meals_eaten": "survival", "meals_noted": "survival", "maximums_changed": "player",
    "quest_status_changed": "quests", "quest_archived": "quests", "quest_place_reached": "quests", "companion_joined": "party",
    "companion_left": "party", "companion_died": "party", "companion_paid": "party", "companion_wage_missed": "party",
    "companion_flagged": "party", "companion_kind_changed": "party", "party_reacted": "party",
    "pair_regard_changed": "party", "ultimatum_opened": "party", "ultimatum_answered": "party",
    "person_finished": "world", "yielded_settled": "combat", "companion_returned": "party",
    "member_needs_changed": "party", "encounter_spotted": "party", "companion_levelled": "party", "companion_picked": "party",
    "member_power_used": "party", "device_used": "inventory", "power_found": "powers", "trail_changed": "powers", "power_law_told": "powers", "ward_opened": "powers", "working_done": "powers",
    "companion_equipped": "party", "companion_gear_returned": "party",
    "combat_started": "combat", "combatant_hp_changed": "combat", "combat_ended": "combat",
    "world_ticked": "world", "journal_written": "narrative", "service_reserved": "economy",
    "stock_taken": "economy", "trade_remembered": "economy", "market_goods_moved": "economy",
    "economy_advanced": "economy", "holder_opened": "economy", "treasury_requested": "economy", "polity_founded": "politics", "polity_dissolved": "politics", "legitimacy_moved": "politics",
    "sitting_announced": "politics", "policy_decided": "politics", "policy_vetoed": "politics", "dues_opened": "economy",
    "office_filled": "politics", "allegiance_moved": "politics", "authority_changed": "politics",
    "challenge_resolved": "politics", "political_act_done": "politics", "others_petitioned": "politics", "diplomacy_moved": "politics",
    "board_moved": "politics", "kin_tied": "family", "kin_untied": "family", "conflict_told": "family",
    "conflict_resolved": "family", "rebanded_told": "family", "word_passed": "family",
    "kin_news_sent": "family", "kin_learned": "family", "kin_news_named": "family", "news_heard": "family", "feud_sworn": "family", "feud_met": "family",
    "feud_ended": "family", "wed": "family", "marriage_ended": "family",
    "marriage_asked": "family", "home_set": "family", "home_lost": "family", "help_given": "family", "household_owed": "family",
    "child_expected": "family", "child_born": "family", "lives_season": "family", "lives_expected": "family", "person_born": "family", "lives_named": "world", "person_died": "world", "hero_kin_made": "family", "family_scene": "family", "child_named": "family", "carer_set": "family", "carer_removed": "family", "carer_paid": "family", "apprenticed": "family", "expecting_home_chosen": "family", "strain_counted": "family", "stall_kept": "family", "match_made": "family", "match_declined": "family", "relation_caused": "politics", "care_changed": "family", "closeness_changed": "family",
    "milestone_reached": "family", "estate_settled": "economy", "war_moved": "politics", "hero_politics_moved": "politics",
    "dues_closed": "economy", "caravan_robbed": "economy", "caravan_spared": "economy", "licence_bought": "economy", "work_done": "economy", "contract_taken": "economy",
    "contract_settled": "economy", "economic_event_started": "economy",
    "loan_changed": "economy", "holding_changed": "economy", "law_recorded": "economy",
    # crime and law (crime-and-law.md): the law section's
    "act_committed": "law", "act_noticed": "law", "report_made": "law", "decision_set_aside": "law", "decision_delayed": "law",
    "incident_known": "law", "offence_identified": "law", "fine_paid": "law", "fine_remitted": "law", "fine_raised": "law",
    "offence_settled": "law", "bribe_taken": "law", "cases_compacted": "law", "watch_alerted": "law",
    "watch_arrived": "law", "arrest_opened": "law", "alert_closed": "law", "stop_made": "law",
    "visit_changed": "law", "warned_off": "law", "jailed": "law", "released": "law", "items_held": "law",
    "held_returned": "law", "items_returned": "law", "bounty_posted": "law", "bounty_paid": "law",
    "bounty_withdrawn": "law", "person_delivered": "law", "escort_changed": "law", "lock_opened": "law",
    "pocket_tried": "law", "hush_asked": "law", "hush_settled": "law", "hunters_bribed": "law",
    "standing_recovered": "law", "standing_lost": "law", "strongbox_rolled": "law", "strongbox_taken": "law",
    # travel modes (travel-modes.md, section 12): a ride is a pack row; the open trip is the passage section's
    "ride_added": "inventory", "ride_moved": "inventory", "ride_fuel_used": "inventory",
    "ride_fuel_added": "inventory", "ride_nights_noted": "inventory", "ride_marked": "inventory",
    "ride_hire_extended": "inventory", "trip_opened": "passage", "trip_moved": "passage",
    "trip_event_resolved": "passage", "trip_closed": "passage",
    # talk around the hero (ambient-talk.md, section 8)
    "conversation_heard": "ambient_talk", "conversation_joined": "ambient_talk", "conversation_closed": "ambient_talk",
    # brokers of paid work (guilds-and-fixers.md, 15): the brokers section's; a group's new member is the world's
    **{kind: "brokers" for kind in (
        "broker_membership_changed", "renown_changed", "promotion_offered", "promotion_withdrawn", "grade_changed",
        "broker_test_recorded", "board_posted", "board_lapsed", "opportunity_registered", "opportunity_claimed",
        "opportunities_compacted", "job_taken", "job_taken_by_others", "broker_report_requested", "job_ended",
        "job_completed", "job_withdrawn", "opportunity_ended", "job_loud", "owed_collected", "job_words_written",
        "story_prepared", "workers_named", "brief_pending", "brief_lapsed", "brief_refused", "words_refused",
        "words_due", "push_applied", "subject_closed", "broker_faded")},
    "group_member_added": "world", "broker_keeper_set": "world",
    "work_changed": "jobs",  # occupation's record of work taken since (undertakings.md, section 3)
    # what the world's people are up to (undertakings.md, section 14); a person's stall is the economy's
    "trouble_began": "undertakings", "trouble_settled": "undertakings", "trouble_eased": "undertakings",
    "road_watched": "undertakings", "undertaking_began": "undertakings",
    "step_planned": "undertakings", "step_taken": "undertakings", "undertaking_settled": "undertakings",
    "undertaking_ended": "undertakings", "settlement_woke": "undertakings", "character_kept": "undertakings",
    "plan_changed": "undertakings", "member_changed": "undertakings", "undertaking_learned": "undertakings",
    "hero_part_changed": "undertakings", "doubt_raised": "undertakings", "doubt_answered": "undertakings",
    "doubt_acted": "undertakings",
    "window_opened": "undertakings",
    "tie_moved": "social", "peace_moved": "social", "meetings_planned": "social", "private_heard": "social",
    "aspiration_moved": "aspirations", "trade_level_moved": "aspirations", "lessons_agreed": "aspirations",
    "lessons_counted": "aspirations", "lessons_ended": "aspirations", "aspiration_learned": "aspirations",
    "settlement_left": "aspirations",
    "changes_seen": "aspirations", "life_stories_kept": "life_stories", "life_story_told": "life_stories",
    # Illness, outbreaks and medicine (disease-and-medicine.md, section 10).
    **{kind: "health" for kind in ("person_fell_sick", "person_course_changed", "person_recovered", "health_noted",
                                   "treatment_given", "outbreak_began", "outbreak_spread", "outbreak_exposed",
                                   "outbreak_peopled", "outbreak_ended", "health_day_kept")},
    "nature_event_began": "nature", "nature_event_known": "nature", "nature_event_forgotten": "nature",
    "nature_event_changed": "nature",
    "ground_burnt": "nature", "nature_sign_told": "nature",  # the land (living-nature.md, section 6)
    "beast_handled": "player", "animal_joined": "player", "animal_changed": "player", "animal_left": "player",
    "home_moved": "homes", "goods_held": "homes",
    "conduct_moved": "conduct",
    **{kind: "days" for kind in ("day_passed", "days_stopped")},
    **{kind: "unfinished" for kind in ("question_asked", "question_closed", "acts_left", "acts_dropped")},
    **{kind: "crafts" for kind in ("trade_changed", "hands_used", "trade_left", "pattern_learned", "piece_made",
                                   "piece_taken_apart", "stand_worked", "order_marked", "trades_told")},
    **{kind: "finds" for kind in ("text_read", "piece_found", "story_known", "story_told")},
    "thing_recognized": "inventory",
    **{kind: "leisure" for kind in ("game_played", "stake_returned", "contest_entered", "contest_resolved")},
    "guise_made": "intrigue",
    "guise_worn": "intrigue",
    "guise_dropped": "intrigue",
    "hero_hid": "intrigue",
    "hero_found": "intrigue",
    "overheard": "intrigue",
    "hearing_set": "intrigue",
    "hearing_moved": "intrigue",
    "hearing_closed": "intrigue",
    "lie_found": "intrigue",
    **{kind: "intrigue" for kind in ("captive_taken", "captive_told", "captive_freed", "captive_led", "captors_gone",
                                     "help_asked", "help_brought", "help_spent")},
    "guise_tied": "intrigue",
    "guise_looked": "intrigue",
    "taken_for": "intrigue",
    "character_changed": "characters",
    "character_noted": "characters",
    "companion_saw": "characters",
    "other_act_committed": "law", "other_act_moved": "law", "other_doer_moved": "law",
    "venture_opened": "economy", "venture_closed": "economy",
    "conditions_changed": "player",
    "rest_taken": "player", "service_used": "economy", "companion_ordered": "party",
    "dialogue_exchanged": "npcs", "hero_name_heard": "npcs", "knowledge_shared": "npcs", "memory_noted": "npcs", "quest_offered": "quests",
    "combat_advanced": "combat", "companion_hp_changed": "party", "level_reached": "player",
    "defeat_recorded": "player", "campaign_ended": "meta", "whereabouts_changed": "npcs",
    "regard_changed": "npcs", "affection_changed": "npcs", "romance_stage_changed": "npcs",
    "romance_ended": "npcs", "romance_scene": "npcs", "resources_changed": "player", "ability_used": "player", "ability_held": "player", "ability_ended": "player", "hotbar_changed": "player", "interaction_recorded": "interactions", "interactions_replayed": "interactions",
    "lifecycle_recorded": "interactions", "interaction_presented": "interactions",
    "check_resolved": "player", "perk_used": "player", "points_spent": "player", "points_refunded": "player",
    "augment_installed": "player", "augment_removed": "player", "revision_restored": "meta",
    "quest_step_completed": "quests", "quest_progressed": "quests", "quest_time_held": "quests", "pressures_moved": "world",
    "local_map_entered": "location", "map_state_projected": "location",
    "entry_met": "knowledge", "fact_set": "facts", "fact_learned": "facts", "fact_claimed": "facts",
    "place_condition_changed": "place_works", "place_condition_known": "place_works",
    "place_raised": "place_works", "place_cleared": "place_works",
    "building_opened": "economy", "building_given": "economy", "building_revised": "economy", "building_closed": "economy",
    "later_fact_set": "later_facts", "later_fact_settled": "later_facts",
    "deed_counted": "later_facts", "standing_changed": "facts",
    "phase_entered": "combat", "guard_set": "combat", "direction_tracked": "direction", "preference_noted": "direction",
    "direction_given": "direction", "direction_withdrawn": "direction", "direction_answered": "direction",
    "settings_changed": "meta",
    "beat_advanced": "npcs", "rumour_spread": "world", "rumour_heard": "world", "invention_added": "world",
    # Belief and culture (belief-and-culture.md, section 15): the hero's creed, rites, penance, sanctuary and the day's
    # taboos are belief's own section; anathemas and a schism's creed and record are politics' state; a funeral is
    # family's.
    **{kind: "belief" for kind in ("creed_taken", "creed_left", "rite_observed", "penance_set", "pilgrimage_begun",
                                   "pilgrimage_ended", "penance_done", "penance_lapsed", "forgiven", "sanctuary_taken",
                                   "sanctuary_left", "taboo_broken", "belief_pruned")},
    "anathema_declared": "politics", "anathema_lifted": "politics", "creed_founded": "politics",
    "schism_recorded": "politics", "funeral_attended": "family", "funeral_remembered": "family",
    # Word (news-and-reputation.md, section 13): the word section is its own.
    **{kind: "word" for kind in ("word_made", "word_transmitted", "word_hushed", "word_heard", "lie_exposed",
                                 "boast_tried", "word_dropped", "challenger_met", "word_caravans_read")},
    "place_read": "world", "person_read": "npcs", "area_detailed": "world", "site_found": "world", "room_cleared": "world", "item_improved": "inventory",
    # The game master's stories (dynamic-quests.md): leads are its bookkeeping; the rest is the story's world.
    "lead_noted": "direction", "lead_used": "direction", "quest_added": "quests", "quest_chapter_added": "quests",
    "secret_added": "world", "secret_revealed": "world", "goal_added": "world", "knowledge_added": "world",
    "fact_effects_added": "world",
    # A quest's layers (deep-quests.md): its own row, the spots and things its clues lie in, what a person knows.
    "question_opened": "quests", "clue_found": "quests", "clue_lost": "quests", "question_answered": "quests",
    "question_lost": "quests", "question_let_lie": "quests", "loose_end_taken": "quests", "loose_end_cold": "quests",
    "layer_added": "quests", "layer_settled": "quests", "ending_shut": "quests", "quest_bottom_reached": "quests",
    "layer_writing": "quests", "spot_added": "world",
    "question_heard": "quests", "pushed_back": "quests", "mark_seen": "quests", "offer_moved": "quests",
    "quest_paid": "quests", "spot_searched": "world", "sight_seen": "inventory", "knowledge_forgotten": "world",
    # A town's made people (population.md): the world's rows, and a light person made full.
    "population_folded": "world", "person_deepened": "world",
    "person_profiled": "npcs", "profile_extended": "npcs", "ask_made": "npcs", "ask_met": "npcs", "ask_granted": "npcs", "ask_closed": "npcs",
    "manner_landed": "npcs", "threat_answered": "npcs", "conversation_ended": "npcs",
    # Wayside encounters (encounters.md, Q-86 to Q-90): the region's deck and the encounter are the world's.
    "wayside_card_added": "world", "encounter_opened": "world", "encounter_advanced": "world",
    "encounter_ended": "world",
    "ecology_advanced": "world",  # the record of the world's creatures (enemies.md, 8)
    # Story threads (main-story.md): the arc section is theirs alone.
    **{kind: "arc" for kind in (
        "arc_started", "arc_formed", "arc_act_linked", "arc_revealed", "arc_retitled", "arc_progressed",
        "arc_ground_changed", "arc_recorded", "arc_job_wanted", "arc_woven", "arc_crossed", "arc_merged",
        "arc_candidate_kept", "arc_candidate_dropped", "arc_stalled", "arc_resumed", "arc_dormant", "arc_woke",
        "arc_faded", "arc_ended", "arc_sequel_offered", "arc_sequel_answered")},
}

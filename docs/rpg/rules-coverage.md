# Which rules the code keeps

One row for each rule a player would expect to count, saying whether it does (edge-reactions-and-sustain.md, section 5).
Written by hand; [`test_rpg_rules_coverage.py`](../../src/tests/scripts/test_rpg_rules_coverage.py) fails when
something in the code's own lists has no row, when a row's file or test is not there, and when a bundled world's
ability sells an effect no rule keeps. The reason for each rule is in its [design note](design/README.md).

| State | Meaning |
|---|---|
| **enforced** | Code works it out and applies it |
| **partly** | Some of it. The note says which part works, which does not, and when |
| **narrated** | Description only, and meant to stay so. It never stands for anything the campaign would keep |
| **not built** | Something promises it, and no rule keeps it. The note names the plan, or says it is Story only |

`Where` is under `src/app/apps/rpg/`; `Test` is under `src/tests/` (`playthrough/` is `src/tests/rpg/playthrough/`).
`none yet` means no test was found that proves the row; the number of those may only fall. The test checks that a
named test exists, not that it proves the rule: whoever adds a row says so in review.

## Turns: one row for each mechanic

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `mechanic.look` | Looking around tells what is here and takes a moment | enforced | `session/turn/resolvers.py` | `playthrough/test_turn_outcome.py::test_look_and_wait_run_on_the_turn_pipeline` |  |
| `mechanic.wait` | Waiting passes time, and needs rise with it | enforced | `session/turn/resolvers.py` | `playthrough/test_world_and_time.py::test_waiting_passes_time_on_needs` |  |
| `mechanic.clarify` | An unclear command asks one question and changes nothing | enforced | `session/turn/resolvers.py` | `playthrough/test_turn_handling.py::test_an_ambiguous_command_asks_one_question` |  |
| `mechanic.travel` | Travel takes its road's time and stops where the road is barred | enforced | `session/turn/travel.py` | `playthrough/test_world_and_time.py::test_a_place_further_off_is_one_journey_stopping_where_the_road_is_barred` |  |
| `mechanic.trade` | Buying and selling moves exact coin and goods | enforced | `rules/economy/trade.py` | `playthrough/test_trade_and_inventory.py::test_trade_round_trip_keeps_the_purse_exact` |  |
| `mechanic.use_item` | A carried item used does what its data says | enforced | `rules/interactions/items.py` | `playthrough/test_turn_handling.py::test_using_a_carried_item_by_text` |  |
| `mechanic.drop` | A thing dropped lies where it fell | enforced | `rules/interactions/items.py` | `playthrough/test_trade_and_inventory.py::test_inventory_round_trip_drop_leave_return_pick_up` |  |
| `mechanic.take` | A thing picked up rejoins its stack | enforced | `rules/interactions/items.py` | `playthrough/test_fixed_bugs.py::test_dropped_things_lie_where_they_fell_and_rejoin_their_stack` |  |
| `mechanic.give` | A gift changes hands and is no sale | enforced | `rules/interactions/items.py` | `playthrough/test_trade_and_inventory.py::test_a_gift_to_the_merchant_is_no_sale` |  |
| `mechanic.equip` | Gear worn counts and stays worn | enforced | `rules/interactions/items.py` | `playthrough/test_trade_and_inventory.py::test_equip_through_loadout_survives_story_turns` |  |
| `mechanic.unequip` | Gear taken off stops counting | enforced | `rules/interactions/items.py` | `playthrough/test_trade_and_inventory.py::test_equip_through_loadout_survives_story_turns` |  |
| `mechanic.rest` | A night's rest heals and passes its hours | enforced | `rules/rest.py` | `playthrough/test_world_and_time.py::test_a_night_camped_in_the_wild_is_a_rest` |  |
| `mechanic.quest` | A quest is offered, taken, done by its steps and rewarded | enforced | `rules/player/requests.py` | `playthrough/test_party_and_quests.py::test_quest_from_offer_to_reward` |  |
| `mechanic.practice` | Practice fills a rank that a point then buys | enforced | `rules/player/requests.py` | `playthrough/test_world_and_time.py::test_skill_practice_fills_a_rank_that_a_point_buys` |  |
| `mechanic.status` | Asked how they are, the hero is told their state and the points waiting | enforced | `rules/player/requests.py` | `unit/rpg/test_suggestions.py::test_points_waiting_are_offered_first_and_said_by_status` |  |
| `mechanic.party` | Someone joins the party, and follows | enforced | `rules/party/join.py` | `playthrough/test_party_and_quests.py::test_companion_joins_and_follows` |  |
| `mechanic.order` | A companion's order holds in the fight | enforced | `rules/party/orders.py` | `playthrough/test_combat_depth.py::test_a_companion_ordered_to_guard_stands_guard_in_the_fight` |  |
| `mechanic.romance` | Courting, and ending it | enforced | `rules/party/romance.py` | `playthrough/test_romance.py::test_liora_courts_the_hero_becomes_a_couple_at_camp_and_stays_when_it_ends` |  |
| `mechanic.talk` | Someone here answers; someone away does not | enforced | `rules/dialogue/plan.py` | `playthrough/test_fixed_bugs.py::test_a_question_to_someone_present_is_answered_by_them` |  |
| `mechanic.fight` | A fight is fought blow by blow, won or lost | enforced | `rules/combat/fight.py` | `playthrough/test_combat.py::test_fight_to_victory` |  |
| `mechanic.ability` | An ability used is paid for, cools down and acts | enforced | `rules/ability_use.py` | `playthrough/test_combat.py::test_abilities_in_a_fight_cost_cool_down_and_act` |  |
| `mechanic.let_go` | The hero lets go of the ability they hold, with no turn and no time | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_held_abilitys_cooldown_begins_as_it_ends` |  |
| `mechanic.hotbar` | The hotbar holds the hero's own active abilities | enforced | `rules/ability_use.py` | `playthrough/test_abilities.py::test_the_hotbar_holds_the_heros_active_abilities` |  |
| `mechanic.check` | A check is a visible roll whose band decides what follows | enforced | `rules/checks.py` | `playthrough/test_checks.py::test_a_check_is_a_visible_roll_whose_band_decides_what_follows` |  |
| `mechanic.grow` | Points buy abilities and ranks | enforced | `rules/player/progression.py` | `playthrough/test_abilities.py::test_points_buy_an_ability_and_a_skills_rank_once_its_practice_is_full` |  |
| `mechanic.rewind` | Undo restores the game as a new revision | enforced | `session/turn/rewind.py` | `playthrough/test_rewind.py::test_undo_restores_the_game_as_a_new_revision_and_twice_goes_two_turns_back` |  |
| `mechanic.growth_service` | An augment is installed, or a hero retrained, for money and time | enforced | `rules/player/services.py` | `unit/rpg/test_ability_trees.py::test_an_augment_is_installed_by_the_worlds_installer_for_money_and_an_hour` |  |
| `mechanic.note_preference` | A wish told to the game master is kept once confirmed | enforced | `rules/direction.py` | `playthrough/test_game_master.py::test_a_wish_offered_is_a_card_the_player_confirms` |  |
| `mechanic.explore` | Searching finds hidden places by a seeded check | enforced | `rules/exploration.py` | `playthrough/test_areas.py::test_a_site_from_finding_it_to_its_reward` |  |
| `mechanic.provision` | Foraging, filling and boiling | enforced | `rules/survival.py` | `unit/rpg/test_needs_over_time.py::test_a_wood_is_foraged_twice_a_day_then_searched_out` |  |
| `mechanic.ride` | A ride is parked, stored, taken back and kept up | enforced | `rules/ride_acts.py` | `unit/rpg/test_travel_modes_means.py::test_unpaid_storage_is_owed_and_taking_the_ride_back_pays_it` |  |
| `mechanic.settings` | The campaign's settings, followed by the rules | enforced | `rules/settings.py` | `playthrough/test_settings.py::test_the_wizards_choices_start_the_settings_and_a_change_is_a_turn_that_rules_follow` |  |
| `mechanic.wayside` | What bars the way is answered by the hero's choice | enforced | `rules/wayside.py` | `playthrough/test_encounters.py::test_on_a_dangerous_road_something_bars_the_way_and_can_be_slipped_past` |  |
| `mechanic.story_arc` | A stalled story is tried again or let go | enforced | `rules/arc/choices.py` | `unit/rpg/test_story_arc.py::test_a_stalled_thread_retries_each_day_and_after_three_failed_days_offers_retry_and_let_go` |  |
| `mechanic.work` | Work for an employer here pays the market's wage | enforced | `rules/economy/livelihood.py` | `unit/rpg/test_world_economy_livelihood.py::test_the_hero_works_for_an_employer_here_at_the_markets_wage` |  |
| `mechanic.craft` | Making a thing from trade goods | enforced | `rules/economy/crafting.py` | `unit/rpg/test_world_economy_livelihood.py::test_a_strong_craft_makes_the_piece_finer_and_a_unique_is_never_made` |  |
| `mechanic.lend` | A loan bears interest each week | enforced | `rules/economy/credit.py` | `unit/rpg/test_world_economy_property.py::test_a_moneylender_lends_at_their_rate_and_interest_is_added_each_week_exactly` |  |
| `mechanic.own` | Property, business and stakes | enforced | `rules/economy/property.py` | none yet |  |
| `mechanic.steal` | A pocket picked unseen gives coin, and once a day | enforced | `rules/crime/steal.py` | `unit/rpg/test_crime_law.py::test_a_pocket_unseen_gives_coin_and_a_second_try_that_day_is_refused` |  |
| `mechanic.law` | Fines, bribes, turning oneself in and the cells | enforced | `rules/crime/dealings.py` | `unit/rpg/test_crime_reach.py::test_a_bribe_drops_one_offence_or_adds_bribery` |  |
| `mechanic.broker` | Paid work taken and reported through a broker | enforced | `rules/brokers/dealings.py` | `unit/rpg/test_brokers.py::test_a_workers_wage_rises_with_their_grade` |  |
| `mechanic.politics` | Petitions, favours, backing and government | enforced | `rules/politics/acts.py` | none yet |  |
| `mechanic.kin` | Weddings, homes and children | enforced | `rules/family/acts.py` | `unit/rpg/test_family_home.py::test_a_couple_weds_and_the_marriage_can_end` |  |
| `mechanic.word` | Deeds are told, and reach a town with their witnesses | enforced | `rules/word/tales.py` | `playthrough/test_word.py::test_a_fight_won_in_the_wild_is_the_heros_word_released_when_its_witnesses_reach_a_town` |  |
| `mechanic.rite` | Acts of faith count for their creed | enforced | `rules/belief/acts.py` | `unit/rpg/test_belief_rites.py::test_an_offering_moves_coin_to_the_places_holder_and_counts_for_its_creed` |  |
| `mechanic.undertaking` | The hero takes a hand in what someone is up to: listening closer, and the moves of section 9 by button or typed words | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_move_is_a_turn_of_the_undertaking_mechanic_and_one_it_cant_take_takes_none` | *Take it over* waits for social life's ties; *be there* for step 5 |
| `mechanic.act` | Anything else the hero tries | narrated | `session/turn/resolution.py` |  | Told as an attempt, with what is here; nothing it claims is kept |

## Checks: one row for each kind

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `check.persuade` | Persuading someone is a roll with four results | enforced | `rules/checks.py` | `playthrough/test_checks.py::test_a_check_is_a_visible_roll_whose_band_decides_what_follows` |  |
| `check.intimidate` | Frightening someone is a roll; failing outright can set them off | enforced | `rules/checks.py` | `unit/rpg/test_real_people.py::test_only_an_intimidate_that_fails_outright_on_a_person_here_sets_it_off` |  |
| `check.deceive` | Deceiving someone is a roll with four results | enforced | `rules/checks.py` | none yet |  |
| `check.haggle` | A haggle won takes a tenth off for the day | enforced | `rules/checks.py` | `playthrough/test_trade_and_inventory.py::test_a_haggle_won_takes_a_tenth_off_for_the_day` |  |
| `check.sneak` | Going unseen is a roll; armour, load and cover count | enforced | `rules/checks.py` | `unit/rpg/test_rolls.py::test_a_load_weighs_on_the_bodys_checks_and_armour_on_sneaking_only` |  |
| `check.climb` | Climbing is a roll; a load weighs on it | enforced | `rules/checks.py` | `unit/rpg/test_rolls.py::test_a_load_weighs_on_the_bodys_checks_and_armour_on_sneaking_only` |  |
| `check.pick_lock` | A lock picked is a break-in, and stands open until the owner comes | enforced | `rules/crime/places.py` | `unit/rpg/test_crime_places.py::test_picking_a_lock_is_a_break_in_and_opens_it_until_the_owner_comes` |  |
| `check.recall_lore` | Recalling something is a roll with four results | enforced | `rules/checks.py` | none yet |  |
| `check.search` | A hidden place is found by a seeded search | enforced | `rules/exploration.py` | `unit/rpg/test_areas_and_exploration.py::test_a_hidden_place_is_found_by_a_seeded_search_and_joins_the_roads` |  |
| `check.notice` | Noticing something is a roll with four results | enforced | `rules/checks.py` | none yet |  |
| `check.steal` | Stealing is a roll, and who notices is another | enforced | `rules/crime/steal.py` | `unit/rpg/test_crime_law.py::test_the_notice_table` |  |

## What a skill's rank gives: one row for each effect

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `rank.hit` | To hit with the skill's weapons | enforced | `rules/combat/blows.py` | `unit/rpg/test_fight.py::test_the_heros_trained_skills_and_a_companions_calling_count_in_a_fight` |  |
| `rank.damage` | Damage with them | enforced | `rules/combat/blows.py` | `unit/rpg/test_fight.py::test_the_heros_trained_skills_and_a_companions_calling_count_in_a_fight` |  |
| `rank.critical` | A natural 19 is a critical too | enforced | `rules/combat/blows.py` | `unit/rpg/test_ability_trees.py::test_a_critical_rank_makes_a_natural_19_a_hit_that_adds_the_weapons_most` |  |
| `rank.defense` | The hero's defence | enforced | `rules/combat/blows.py` | `unit/rpg/test_fight.py::test_the_heros_trained_skills_and_a_companions_calling_count_in_a_fight` |  |
| `rank.check` | The skill's checks | enforced | `rules/checks.py` | `unit/rpg/test_ability_trees.py::test_a_check_counts_the_skill_that_covers_it` |  |
| `rank.pool` | The skill's pool's maximum | enforced | `rules/player/progression.py` | none yet |  |
| `rank.cost` | Its abilities cost less | enforced | `rules/ability_use.py` | `unit/rpg/test_ability_trees.py::test_an_ability_needing_an_augment_waits_for_it_and_its_skill_makes_it_cheaper` |  |
| `rank.cooldown` | Its abilities cool down sooner | enforced | `rules/ability_use.py` | none yet |  |
| `rank.action` | An action the rank opens, in the world's words | narrated |  |  | Told to the narrator; it changes no number |

## What an ability does: one row for each operation, and for each parameter a bundled world uses

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `op.resource_delta:target.hp` | An ability's blow does more damage | enforced | `rules/ability_use.py` | `unit/rpg/test_ability_effects.py::test_each_effect_moves_the_number_its_row_says` |  |
| `op.resource_delta:self.hp` | An ability heals the hero | enforced | `rules/ability_use.py` | `unit/rpg/test_ability_effects.py::test_each_effect_moves_the_number_its_row_says` |  |
| `op.resource_delta:self.stamina` | An ability gives stamina back, in a fight as outside one | enforced | `rules/ability_use.py` | `unit/rpg/test_quickened.py::test_stamina_comes_back_in_a_fight_up_to_the_most_the_pool_holds` |  |
| `op.resource_delta` | Any other change of health, stamina or power | partly | `rules/ability_use.py` | none yet | Works: the hero's own pools. Does not: a foe's stamina or power, which foes don't have |
| `op.modify_next_check:enemy_attack` | An ability hinders a foe's blows for its turns | enforced | `rules/combat/blows.py` | `unit/rpg/test_ability_effects.py::test_each_effect_moves_the_number_its_row_says` |  |
| `op.modify_next_check:melee_attack` | An ability sharpens the hero's melee blows | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_held_blow_counts_once_on_its_own_turn_and_for_ten_turns_after` | The ability's own blow, and while it is held the hero's later ones |
| `op.modify_next_check:ranged_attack` | An ability sharpens the hero's ranged blows | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_held_blow_counts_once_on_its_own_turn_and_for_ten_turns_after` | The ability's own blow, and while it is held the hero's later ones |
| `op.modify_next_check:attack` | An ability sharpens the hero's own blows | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_held_blow_counts_once_on_its_own_turn_and_for_ten_turns_after` | The ability's own blow, and while it is held the hero's later ones |
| `op.modify_next_check:check` | An ability helps the hero's next check of any kind | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_check_takes_the_largest_help_alone_and_spends_only_that` | Readied for one check, or held |
| `op.modify_next_check:persuade` | An ability helps the hero's next persuasion | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_readied_ability_is_spent_by_the_next_check_of_its_kind_and_no_other` | Readied for one check, or held |
| `op.modify_next_check:intimidate` | An ability helps the hero's next threat | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_readied_ability_is_spent_by_the_next_check_of_its_kind_and_no_other` | Readied for one check, or held |
| `op.modify_next_check:haggle` | An ability helps the hero's next haggle | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_readied_ability_is_spent_by_the_next_check_of_its_kind_and_no_other` | Readied for one check, or held |
| `op.modify_next_check:sneak` | An ability helps the hero's next sneaking or stealing | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_sneaking_help_covers_stealing_and_stealing_help_not_sneaking` | Readied for one check, or held |
| `op.modify_next_check:stealth` | An ability helps the hero's next sneaking or stealing | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_sneaking_help_covers_stealing_and_stealing_help_not_sneaking` | Readied for one check, or held |
| `op.modify_next_check:pick_lock` | An ability helps the hero's next lock | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_readied_ability_is_spent_by_the_next_check_of_its_kind_and_no_other` | Readied for one check, or held |
| `op.modify_next_check:search` | An ability helps the hero's next search | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_readied_ability_is_spent_by_the_next_check_of_its_kind_and_no_other` | Readied for one check, or held |
| `op.modify_next_check` | Any other check an ability names | partly | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_an_ability_is_readied_held_or_the_storys_by_its_effects` | Works: deceive, climb, recall_lore, notice, steal. Does not: a name outside the list, in a world installed with one, which is Story only |
| `op.reveal_clue:weakness` | An ability reveals a foe's weakness | enforced | `rules/combat/fight.py` | `unit/rpg/test_ability_effects.py::test_each_effect_moves_the_number_its_row_says` | In a fight |
| `op.reveal_clue:hidden_context` | An ability reveals what lies behind something | not built |  |  | Story only (Q-631) |
| `op.reveal_clue:hidden_route` | An ability reveals a hidden way | not built |  |  | Story only (Q-631) |
| `op.reveal_clue:hidden_threat` | An ability reveals a hidden danger | not built |  |  | Story only (Q-631) |
| `op.reveal_clue:local_rumor` | An ability reveals what is said here | not built |  |  | Story only (Q-631) |
| `op.reveal_clue:local_tracks` | An ability reveals tracks | not built |  |  | Story only (Q-631) |
| `op.reveal_clue:social_leverage` | An ability reveals a hold on someone | not built |  |  | Story only (Q-631) |
| `op.reveal_clue` | Any other clue an ability reveals | not built |  |  | Story only (Q-631) |
| `op.modify_relationship` | An ability warms a relationship | not built |  |  | Story only (Q-631) |
| `op.unlock_scene_affordance` | An ability opens something in the scene | not built |  |  | Story only (Q-631) |
| `op.apply_status` | An ability puts a condition on someone | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.clear_status` | An ability takes a condition off | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.unlock_dialogue_option` | An ability opens something to say | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.unlock_travel_option` | An ability opens a way to go | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.modify_reputation` | An ability changes a reputation | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.modify_faction_alert` | An ability changes a group's alarm | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.modify_price_modifier` | An ability changes prices | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.apply_scene_status` | An ability changes the scene | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.create_hazard` | An ability makes a hazard | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.clear_hazard` | An ability clears a hazard | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.change_location_state` | An ability changes a place | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.add_world_rumor` | An ability starts a rumour | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.advance_quest_signal` | An ability moves a quest on | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.complete_objective` | An ability completes an objective | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.grant_temp_affordance` | An ability opens an action for a while | not built |  |  | No bundled world uses it. Story only (Q-631) |
| `op.quicken` | An ability gives the hero points for three of their turns | enforced | `rules/combat/quickened.py` | `unit/rpg/test_quickened.py::test_an_ability_quickens_as_a_drug_does_and_never_with_it` |  |
| `ability.passive` | A passive ability's effects | not built |  |  | A new tree may not hold one; in a world installed with one they are Story only |
| `ability.one_held` | The hero holds one lasting ability at a time, and a second ends the first | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_holding_a_second_ability_ends_the_first_and_a_refused_one_changes_nothing` |  |
| `ability.held_ends` | A heavy blow, a stun, a fall, a rest, the hour or ten turns of a fight end what is held | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_a_heavy_blow_ends_what_is_held` |  |
| `ability.story_only` | An ability no effect of which a rule keeps costs nothing, and says so | enforced | `rules/held_abilities.py` | `unit/rpg/test_held_abilities.py::test_the_storys_alone_costs_nothing_and_says_so` | Q-631 |

## Conditions in a fight

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `condition.stunned` | Someone stunned loses their turn | partly | `rules/combat/lost_turns.py` | `unit/rpg/test_lost_turns.py::test_a_stunned_heros_turn_is_lost_as_it_comes_up` | Works: the turn lost, the hero's too. Does not: nothing in play stuns anyone (edge-reactions-and-sustain.md, 2.4) |
| `condition.bleeding` | Someone bleeding loses health each turn | partly | `rules/combat/conditions.py` | none yet | Works: the health lost. Does not: nothing in play puts it on anyone |
| `condition.burning` | Someone burning loses health each turn | partly | `rules/combat/conditions.py` | none yet | Works: the health lost. Does not: nothing in play puts it on anyone |
| `condition.poisoned` | Someone poisoned loses health each turn | partly | `rules/combat/conditions.py` | none yet | Works: the health lost. Does not: nothing in play puts it on anyone |
| `condition.prone` | Someone knocked down | not built |  |  | Creatures name it; no rule reads it |

## The two dice of advantage and disadvantage: one row for each cause

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `edge.saw_first` | The party that saw the foe first strikes its first blow with the higher of two dice | enforced | `rules/combat/blows.py` | `unit/rpg/test_lost_turns.py::test_having_seen_the_foe_first_sharpens_the_partys_first_blow_and_no_other` |  |
| `edge.flanking` | A companion ordered to flank strikes with the higher of two dice | enforced | `rules/combat/blows.py` | `unit/rpg/test_lost_turns.py::test_a_companion_ordered_to_flank_has_advantage_and_the_others_none` |  |
| `edge.tried_again` | The same thing tried again, here, within two hours keeps the lower of two dice | enforced | `rules/checks.py` | `rpg/playthrough/test_checks.py::test_a_check_is_a_visible_roll_whose_band_decides_what_follows` |  |
| `edge.reeling` | Blows at a foe reeling from its weakness keep the higher of two dice | enforced | `rules/combat/lost_turns.py` | `unit/rpg/test_lost_turns.py::test_a_weakness_struck_costs_the_foe_one_turn_and_never_two_running` |  |
| `edge.parting_blow` | A parting blow keeps the lower of two dice | enforced | `rules/combat/fight.py` | `unit/rpg/test_fight.py::test_breaking_away_costs_a_parting_blow_at_disadvantage` |  |

## A fight, beyond its mechanic

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `fight.defend` | Points left unspent raise the hero's defence until their next turn: 2 for all of them, 1 for half | enforced | `rules/combat/hero_turn.py` | `unit/rpg/test_action_points.py::test_points_held_back_guard_the_hero_until_their_next_turn` |  |
| `fight.weakness` | Striking a foe's weakness costs it its next turn; it takes one before it can lose another | enforced | `rules/combat/lost_turns.py` | `unit/rpg/test_lost_turns.py::test_a_weakness_struck_costs_the_foe_one_turn_and_never_two_running` |  |
| `fight.resistance` | What a foe resists blunts a weapon of that material | enforced | `rules/combat/blows.py` | `unit/rpg/test_fight_depth.py::test_what_a_foe_resists_blunts_a_weapon_of_that_material` |  |
| `fight.guard` | One of the party takes the blows aimed at another | enforced | `rules/combat/tactics.py` | `unit/rpg/test_fight_depth.py::test_one_of_the_party_guards_another_and_takes_the_blows_aimed_at_them` |  |
| `fight.nerve` | A foe that loses its nerve flees or surrenders | enforced | `rules/combat/nerve.py` | `unit/rpg/test_fight_nerve.py::test_a_bandit_holds_when_hurt_then_breaks_when_its_leader_falls_and_surrenders` |  |
| `fight.distance` | Who is beside whom decides who can be struck | enforced | `rules/combat/distance.py` | `unit/rpg/test_fight_distance.py::test_a_party_that_saw_the_foe_first_starts_clear_and_a_sword_cannot_reach_it_without_a_turn` |  |
| `fight.beside_by_squares` | On the map, the squares say who is beside whom and who can be reached | enforced | `world/tactical_field.py` | `unit/rpg/test_fight_on_the_grid.py::test_who_stands_beside_the_hero_is_what_the_squares_say` |  |
| `reaction.leave_reach` | Walking out of a foe's reach draws the blows of its next turn at once; the player is asked first | enforced | `rules/combat/others.py` | `unit/rpg/test_fight_on_the_grid.py::test_leaving_a_foes_reach_is_asked_first_and_draws_its_next_turns_blow` |  |
| `reaction.foe_flees` | A foe that flees from beside the hero draws one blow of theirs | enforced | `rules/combat/others.py` | `unit/rpg/test_fight_on_the_grid.py::test_a_foe_that_flees_from_beside_the_hero_is_struck_once_as_it_goes` |  |
| `reaction.step_clear` | Stepping clear takes the turn and draws no blow | enforced | `rules/combat/hero_acts.py` | `unit/rpg/test_fight_on_the_grid.py::test_stepping_clear_draws_no_blow_and_takes_the_turn` |  |
| `fight.action_points` | A hero's turn is 8 to 12 points by dexterity, and each action has its price | enforced | `rules/combat/points.py` | `unit/rpg/test_action_points.py::test_a_turn_holds_as_many_blows_as_its_points_and_then_everyone_else_acts` |  |
| `fight.grid_marks` | The hero's grid marks the squares their points reach, where they could still strike from, and how many blows going there draws | enforced | `world/tactical_field.py` | `unit/rpg/test_fight_on_the_grid.py::test_the_grid_marks_each_square_with_its_price_a_blow_from_it_and_the_blows_it_draws` |  |
| `fight.damage_by_price` | A blow does its price's share of its weapon's numbers; what comes once a turn is added whole | enforced | `rules/combat/points.py` | `unit/rpg/test_action_points.py::test_a_blow_does_its_prices_share_once_rounded_and_what_comes_once_a_turn_whole` |  |
| `fight.authored_prices` | What a weapon, a thing to use or an ability costs is what its author wrote, else its kind's price | enforced | `rules/interactions/gear_items.py` | `unit/rpg/test_points_in_worlds.py::test_an_items_price_goes_from_its_author_to_the_hand_that_holds_it` |  |
| `fight.points_worn_and_installed` | A worn piece and an augment made for it give a point each, one from all of either together, and only where their author says so | enforced | `rules/combat/hero_turn.py` | `unit/rpg/test_quickened.py::test_worn_pieces_give_one_together_and_only_when_their_author_says_so` |  |
| `fight.quickened` | A drug or an ability that quickens counts from the hero's next turn, for three; the largest alone | enforced | `rules/combat/quickened.py` | `unit/rpg/test_quickened.py::test_a_drug_counts_from_the_next_turn_for_three_turns_and_then_ends` |  |
| `fight.foes_worst_turn` | No published creature's attacks do more in a whole turn than its level's band holds | enforced | `genesis/worlds/play_section_checks.py` | `unit/rpg/test_points_in_worlds.py::test_a_creatures_worst_whole_turn_is_held_to_its_levels_band` | Asked as a world is published, of creatures that name attacks |
| `fight.foes_attacks` | A creature strikes as often as its attacks and points allow | enforced | `rules/combat/others.py` | `unit/rpg/test_action_points.py::test_a_creature_strikes_as_often_as_its_attacks_and_points_allow` |  |
| `fight.foes_run` | A foe out of reach walks up and strikes if its points pay for both, else it runs | enforced | `world/tactical_field.py` | `unit/rpg/test_fight_on_the_grid.py::test_a_foe_walks_up_and_strikes_or_runs` |  |
| `trade.ammunition` | Every provisions stall sells the shots the world's weapons and the hero's take, by the bundle; a count of shots is made up to whole bundles | enforced | `rules/economy/ammunition_trade.py` | `unit/rpg/test_ammunition.py::test_a_count_of_shots_is_made_up_to_whole_bundles` |  |
| `gear.ammunition_type` | A weapon that shoots takes one type of ammunition: its own word's, its world's, else its kind's | enforced | `rules/interactions/ammunition.py` | `unit/rpg/test_ammunition.py::test_a_weapons_type_is_found_in_the_order_the_design_says` |  |
| `fight.ammunition` | Each blow with a weapon that shoots uses one shot, whether it hits or not | enforced | `rules/combat/shots.py` | `unit/rpg/test_shots.py::test_every_shot_uses_one_hit_or_miss` |  |
| `fight.no_shots_left` | An empty weapon shoots no one, and strikes one beside the hero as bare hands do | enforced | `rules/combat/shots.py` | `unit/rpg/test_shots.py::test_an_empty_bow_shoots_no_one_afar_and_strikes_one_beside_as_bare_hands` |  |
| `ability.needs_a_shot` | An ability that shoots needs a weapon that shoots in hand and a shot for it | enforced | `rules/combat/hero_acts.py` | `unit/rpg/test_shots.py::test_an_ability_that_shoots_needs_a_weapon_that_shoots_and_a_shot_for_it` | One paid from the power pool needs neither |
| `fight.reload` | A pistol or rifle holds so many shots, and loading it again costs points | enforced | `rules/combat/shots.py` | `unit/rpg/test_shots.py::test_a_pistol_holds_so_many_and_is_reloaded_for_its_price` |  |
| `fight.gather` | Half of what was shot is found again when the hero holds the field, and every weapon thrown | enforced | `rules/combat/spoils.py` | `unit/rpg/test_shots.py::test_half_of_what_was_shot_is_found_when_the_hero_holds_the_field` |  |
| `fight.thrown_weapon` | A thrown weapon is its own shot, and strikes by hand beside the hero | enforced | `rules/combat/shots.py` | `unit/rpg/test_shots.py::test_a_thrown_weapon_is_its_own_shot_and_all_of_them_are_picked_up` |  |
| `fight.bomb` | A bomb does its price's share of its own damage to one foe, and is gone whether it hits or not | enforced | `rules/combat/hero_acts.py` | `unit/rpg/test_shots.py::test_a_bomb_does_its_prices_share_doubled_and_is_gone_hit_or_miss` |  |
| `fight.gear_costs_points` | Taking another weapon or a shield in hand costs points in a fight; the rest of the gear waits until it is over | enforced | `rules/interactions/items.py` | `unit/rpg/test_shots.py::test_what_is_in_hand_already_costs_nothing_and_the_rest_of_the_gear_waits` |  |
| `loot.ammunition` | A creature whose author names its shots may leave a few of them | enforced | `rules/loot.py` | `unit/rpg/test_shots.py::test_a_creature_that_shoots_may_leave_a_few_of_its_shots_and_one_by_nature_none` |  |

## Small talk nearby

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `chatter.talk` | Two people near the hero make small talk, in real time | narrated | `rules/chatter.py` | `persistence/test_rpg_chatter_integration.py::test_a_conversation_is_written_kept_and_changes_nothing` | Nothing said in it is kept by the campaign, and no time passes ([npc-chatter.md](design/npc-chatter.md)) |
| `chatter.joined` | The hero joins small talk, and nothing said in it becomes true | enforced | `rules/dialogue/small_talk.py` | `playthrough/test_chatter_join.py::test_an_invented_uncle_leaves_nothing_behind_whoever_is_asked` |  |
| `chatter.confided` | What the hero confides while joining small talk is remembered | enforced | `rules/dialogue/small_talk.py` | `playthrough/test_chatter_join.py::test_asking_for_work_right_after_is_ordinary_talk_and_what_is_confided_is_kept` |  |

## The world's people at work

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `work.read` | Someone's work (what, where, which hours, for whom, with whom) is read from their day's marks, guessed only where nothing is marked | enforced | `rules/occupation.py` | `unit/rpg/test_occupation.py::test_work_is_read_from_the_marks` | A guess never makes a workmate or an employer ([undertakings.md](design/undertakings.md), section 3) |
| `work.workmates` | Two who work at one place for the same one are workmates, whatever their shifts | enforced | `rules/occupation.py` | `unit/rpg/test_occupation.py::test_two_at_one_counter_for_one_employer_are_workmates_whatever_their_shifts` |  |
| `work.changed` | A new job takes the old work's hours away; sleep stays, and empty hours are spent at home | enforced | `rules/routines.py` | `unit/rpg/test_occupation.py::test_a_new_job_takes_the_old_works_hours_away_and_empty_hours_are_at_home` | Only `WorkChanged` writes the record of work |
| `work.role` | What someone's work is, for the rules that ask, is a new job's name, else the world's role | enforced | `rules/occupation.py` | `unit/rpg/test_occupation.py::test_role_of_answers_for_work_and_the_world_role_is_never_written` |  |
| `work.days` | Every shipped person sleeps, works and has free hours, each step marked | enforced | `rules/occupation.py` | `unit/rpg/test_occupation.py::test_every_shipped_person_has_a_real_marked_day` | Q-707 |

## What the world's people are up to

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `undertaking.pot` | An undertaking's coin is a pot in the coin book; it ends only with its pot empty, and nothing is made or lost | enforced | `foundation/state/undertakings_book.py` | `unit/rpg/test_undertakings.py::test_an_undertaking_opens_its_pot_and_cannot_end_while_coin_is_in_it` | One undertaking a person at a time; never the hero among its members ([undertakings.md](design/undertakings.md), sections 3 and 6) |
| `undertaking.trouble` | Ordinary life gives at most one trouble a week in an active settlement, beginning that day | enforced | `rules/undertakings/troubles.py` | `unit/rpg/test_undertakings.py::test_ordinary_life_gives_at_most_one_trouble_a_week_beginning_that_day` | Q-693 |
| `undertaking.lapse` | A trouble nobody acts on lapses (60 days, a wrong 120), not while one answers it, and no coin moves | enforced | `rules/undertakings/troubles.py` | `unit/rpg/test_undertakings.py::test_a_debt_nobody_pays_lapses_after_sixty_days_and_no_coin_moves` |  |
| `undertaking.bent` | Someone nobody has met has a seeded bent; once it decides something it is who they are, and a later profile takes its numbers | enforced | `rules/undertakings/bent.py` | `unit/rpg/test_undertakings.py::test_a_profile_that_comes_in_later_takes_the_kept_bents_numbers_and_leaning` | Q-695; an author's profile always comes first |
| `undertaking.never` | Minors, companions, kin, the dead, the held, the cast, keepers, office, the watch, strangers and the settled are never picked | enforced | `rules/undertakings/people.py` | `unit/rpg/test_undertakings.py::test_who_is_never_picked` |  |
| `undertaking.choice` | At most one begins a settlement a day, under the setting's cap, from an open trouble a kind can answer; nothing on the day a settlement wakes | enforced | `rules/undertakings/choose.py` | `unit/rpg/test_undertakings.py::test_an_active_settlement_has_no_past_made_up_for_it` | Off starts nothing |
| `undertaking.step` | A step is planned in the first free hour after work and holds its person as a reservation with an innocent activity | enforced | `rules/undertakings/steps.py` | `unit/rpg/test_undertakings.py::test_a_step_falls_in_the_first_free_hour_after_work_and_holds_them_with_an_innocent_activity` | Below the hero's scene, above a service and the day |
| `undertaking.missed` | What ranks above a reservation wins: the step is missed, planned once more, and fails on the second miss | enforced | `rules/undertakings/steps.py` | `unit/rpg/test_undertakings.py::test_a_reservation_ranks_below_the_cells_and_a_missed_step_is_planned_once_more` | Scenario 46 |
| `undertaking.venture` | A venture with its sum raised opens as a person's stall the market's day runs; one short of its sum gives back what it raised | enforced | `rules/undertakings/kinds/venture.py` | `unit/rpg/test_undertakings.py::test_a_cook_opens_a_stall_nobody_scripted` | Saving is capped at a hundredth of the households' cash a day |
| `undertaking.stall_close` | A stall that can't pay closes, sells off and its keeper has their old day back; then it is taken down | enforced | `rules/economy/ventures.py` | `unit/rpg/test_undertakings.py::test_a_stall_that_cannot_pay_closes_sells_off_and_its_keeper_has_their_old_day_back` | A hero's stake in it is not paid back yet (step 4) |
| `undertaking.report` | A turn's report carries none of the world's people's doings, tells the world's time once, and where people went only around the hero | enforced | `rules/undertakings/view.py` | `unit/rpg/test_undertakings.py::test_a_turn_s_outcome_carries_no_undertaking_the_hero_knows_nothing_of` | The payload test; `/spatial-state` names only who is where the hero is |
| `undertaking.context` | Who notices an act and what each decides are one set of rules on one context, the hero's or another's; the hero's crimes read as before | enforced | `rules/crime/notice.py` | `unit/rpg/test_undertakings_law.py::test_the_same_crime_twice_has_the_same_people_notice_and_decide_whoever_did_it` | Section 7 |
| `undertaking.knows` | Whether one person can name another, knows their face, or not at all; the deepest dark takes a step off but for kin, household and workmates | enforced | `rules/acquaintance.py` | `unit/rpg/test_undertakings_law.py::test_in_a_town_a_face_is_all_a_neighbour_has_but_the_seller_is_known_by_name` | In a hamlet or village everybody knows everybody |
| `undertaking.chest` | A settlement with stalls has a market chest at its market: coin only, a quarter of its richest stall's cash at most, and empty 28 days once robbed | enforced | `rules/crime/chest.py` | `unit/rpg/test_undertakings_law.py::test_the_chest_robbed_on_a_week_s_last_day_stays_empty_twenty_eight_days` | Q-696; its keeper is named on the place by the world (`strongbox: {keeper}`) |
| `undertaking.burgle` | A greedy or hot and careless person short of coin or owing it plans a burglary: a box in reach that is not their own or kin's, a partner met, the place looked over, a tool bought, a night window; after it the take pays the debt and is shared | enforced | `rules/undertakings/kinds/burgle.py` | `unit/rpg/test_undertakings_law.py::test_the_same_debt_makes_a_burglar_only_of_someone_greedy_or_hot_and_careless` | Section 6; a minor's box is never a target |
| `undertaking.window` | A window falls due at its minute in the world tick; the hero standing there puts it off to its end, a member away puts it off once by two days, then it is dropped | enforced | `rules/undertakings/window.py` | `unit/rpg/test_undertakings_law.py::test_a_window_a_member_misses_is_put_off_once_and_then_dropped` | Section 3 |
| `undertaking.others` | Another's act is judged at its own place and minute: a seeded roll against 13, more for each one awake there, less in the dark; empty-handed on a failure or an arrest; the haul goes to the pot; the owner finds the box robbed at their next hour there | enforced | `rules/crime/others.py` | `unit/rpg/test_undertakings_law.py::test_a_burglary_nobody_sees_takes_the_box_s_coin_into_its_pot_and_its_owner_finds_it_robbed` | Section 7; the hero's record and count are never touched |
| `undertaking.watch` | A watch with guards and cells asks after one piece of a case a day (those who saw it, those who saw a step, a tool left behind); a witness by name, or two sources, is a charge; a corrupt watch loses a piece for two meals; nothing found closes it in 30 days | enforced | `rules/crime/others.py` | `unit/rpg/test_undertakings_law.py::test_the_watch_charges_on_a_named_witness_and_the_charged_run_or_go_to_the_cells` | Section 7 |
| `undertaking.cells` | One charged and held is in the cells 7, 14 or 30 days by the crime's weight, and then home; whereabouts puts them there above everything but the hero's party | enforced | `rules/crime/others.py` | `unit/rpg/test_undertakings_law.py::test_one_who_runs_is_on_the_board_where_they_hide_and_brought_in_is_held_their_days_then_home` | Section 7 |
| `undertaking.run` | One charged runs, when they can, to a hideout within two days' road with no settlement, no watch and nobody's day; dropped after 60 days unless the hero has them in tow or a quest needs them | enforced | `rules/crime/others.py` | `unit/rpg/test_undertakings_law.py::test_one_who_runs_is_on_the_board_where_they_hide_and_brought_in_is_held_their_days_then_home` | Section 7 |
| `undertaking.board` | One sought is on the board with a reward of 1 to 20 meals, alive only; brought in, the reward is paid once, they are held for their days, and every act of theirs is answered | enforced | `rules/crime/wanted.py` | `unit/rpg/test_undertakings_law.py::test_one_who_runs_is_on_the_board_where_they_hide_and_brought_in_is_held_their_days_then_home` | Section 7; a world's own wanted terms win |
| `undertaking.crime_setting` | Crime among the world's people, on by default: off, an undertaking not yet done is dropped and nothing lawless is chosen; a case already open runs its course | enforced | `rules/settings.py` | `unit/rpg/test_undertakings_law.py::test_with_crime_among_people_off_one_not_yet_done_is_dropped_and_one_done_runs_its_course` | Section 13 |
| `undertaking.facts` | What the hero knows of one is six facts kept apart, each with how and from whom: a second source confirms one, another value contradicts both, the same again is nothing new | enforced | `foundation/state/undertakings_book.py` | `unit/rpg/test_undertakings_finding.py::test_a_fact_from_a_second_source_is_confirmed_another_value_contradicts_and_the_same_again_is_nothing` | Section 8; at most 20 kept, the oldest ended first |
| `undertaking.overheard` | Two of a plan's people at the hero's place, out of doors too, talk of one fact the hero lacks: what first for a lawful plan, when for a lawless one; careful people with a lawless plan lower their voices and give only who, unless it is a place one of them sleeps in | enforced | `rules/undertakings/finding.py` | `unit/rpg/test_undertakings_finding.py::test_two_careful_people_planning_a_break_in_lower_their_voices_and_give_only_who` | Section 8; the writer is told the one fact, nothing else of the plan |
| `undertaking.listen` | Listening closer is a turn: the hero's notice check against 13 (15 for a careful speaker); a success gives one more fact, a failure is noticed and they stop | enforced | `rules/undertakings/finding.py` | `unit/rpg/test_undertakings_finding.py::test_listening_closer_to_lowered_voices_on_a_success_gives_one_more_fact` | Section 8; from a thread or chatter's cue |
| `undertaking.signs` | A step the hero was there for: the same person at the same place for it on another day within three is who and where; two who are neither kin, household nor workmates seen meeting is who of both | enforced | `rules/undertakings/finding.py` | `unit/rpg/test_undertakings_finding.py::test_the_same_person_seen_at_the_same_place_for_it_two_days_running_is_a_sign` | Section 8; a burglar looks the place over two days |
| `undertaking.cue` | Chatter between two who have something going shows code's cue and Listen closer; the writer is never told | enforced | `rules/chatter.py` | `unit/rpg/test_undertakings_finding.py::test_chatter_shows_code_s_cue_for_two_who_really_have_something_going_and_listening_follows_it` | Section 8 |
| `undertaking.card` | The Journal's card is made only of what the hero knows: no title that gives it away until what is known, each fact with its source and standing, and how it ended and why | enforced | `rules/undertakings/card.py` | `unit/rpg/test_undertakings_finding.py::test_the_card_gives_nothing_away_until_what_is_known_and_says_how_it_ended` | Sections 8 and 12; no moves until step 4 |
| `undertaking.hero_part` | The hero's part in it is kept in one place, with what they did in it, and the hero is told it | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_the_report_carries_the_heros_part_and_never_a_doubt` | Section 10 |
| `undertaking.ask_in` | A lawless plan takes in only someone trusted, a lawful one anyone not distrusted; a refusal is remembered | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_lawless_plan_turns_away_someone_it_doesnt_trust_remembers_it_and_takes_in_someone_it_does` | Section 9 |
| `undertaking.help` | Helping does a step in its person's place, only where it is done, or puts coin toward its sum | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_helping_does_the_step_in_its_persons_place_and_only_where_it_is_done` |  |
| `undertaking.spoil` | A spoiled step looks done to them until the day, a member there may see it, and the ending names it | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_spoiled_tool_looks_done_to_them_until_the_day_and_the_ending_names_it` | Scenario 20 |
| `undertaking.advise` | The leader takes advice from someone trusted, and the new night is the hero's idea | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_the_leader_takes_advice_from_someone_trusted_and_the_new_night_is_the_heros_idea` |  |
| `undertaking.ask_about` | A member tells one more fact as they give it; a lawless one won't tell an outsider; a third question in a day is a doubt | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_lawless_member_wont_talk_to_an_outsider_and_a_third_question_in_a_day_is_a_doubt` |  |
| `undertaking.warn` | A warning is believed by trust or by a fact the hero can show, and the place is seen to before the day | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_warning_is_believed_once_it_can_be_shown_and_the_place_is_seen_to` | Scenario 18 |
| `undertaking.inform` | The watch waits where and when the hero told it, right or wrong; after the act the hero's word is a piece of evidence | enforced | `rules/undertakings/kinds/burgle.py` | `unit/rpg/test_undertakings_moves.py::test_the_watch_waits_where_and_when_the_hero_told_it_and_takes_them_with_nothing_taken` | Scenario 12; a price once, at most 3 meals |
| `undertaking.seen_with_law` | A member who sees the hero with the watch holds it against them | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_member_who_sees_the_hero_with_the_watch_holds_it_against_them_and_a_price_is_paid_once` |  |
| `undertaking.turn` | A member talked out of it alone leaves it, and without its leader it ends; a failure is known | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_leader_talked_out_of_it_alone_ends_it_and_a_failure_is_known` |  |
| `undertaking.answer_need` | Settling what it was for ends it at once, with that as its cause | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_the_hero_settles_the_debt_and_the_plan_ends_at_once_with_that_as_its_cause` | Scenario 17 |
| `undertaking.threaten` | Threatened, a careful one pays and a hot one won't, and either holds it against the hero as a trouble | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_threatened_a_careful_one_pays_and_a_hot_one_wont_and_both_hold_it_against_the_hero` | Revenge on it is step 5's |
| `undertaking.leave` | Leaving early costs nothing; once it is all but done the leader holds it against the hero | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_leaving_early_costs_nothing_and_leaving_once_it_is_all_but_done_is_a_doubt` |  |
| `undertaking.doubts` | A doubt has a reason a member could have, and passes to a member who met its holder | enforced | `rules/undertakings/doubts.py` | `unit/rpg/test_undertakings_moves.py::test_a_doubt_passes_to_a_member_who_met_its_holder_and_then_they_act_a_step_a_day` | Scenario 14: a false day told as true |
| `undertaking.warning_rule` | A member acts a step a day at most, the sign first; shutting the hero out and calling it off are the leader's | enforced | `foundation/state/undertakings_book.py` | `unit/rpg/test_undertakings_moves.py::test_a_member_acts_one_step_further_a_day_at_most_and_never_skips_the_sign` | The book refuses anything else |
| `undertaking.answer` | A doubt the hero had a sign of is answered by a friend's word or the hero's account | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_doubt_the_hero_had_a_sign_of_is_answered_by_their_account` | Scenario 15 |
| `undertaking.told` | A member who trusts the hero and has just spoken with them asks them in, once | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_a_member_who_trusts_the_hero_and_has_just_spoken_with_them_asks_them_in_once` | Section 8: being told |
| `undertaking.typed` | Typed words are read into the same moves, and only where the hero knows of one under way | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_moves.py::test_typed_words_are_read_into_the_same_moves_and_only_where_the_hero_knows_of_one` |  |
| `undertaking.robbed_first` | A box robbed first gives them nothing, and they wonder about the hero only if they had reason | enforced | `rules/undertakings/kinds/burgle.py` | `unit/rpg/test_undertakings_moves.py::test_a_box_robbed_first_gives_them_nothing_and_they_wonder_about_the_hero_who_knew` | Scenario 21 |
| `undertaking.stake` | A venture given up gives the hero their stake back first; a stall taken down, as far as it holds | enforced | `rules/undertakings/kinds/venture.py` | `unit/rpg/test_undertakings_moves.py::test_a_venture_given_up_gives_the_hero_their_stake_back_first` |  |
| `undertaking.window_opened` | A window with the hero in it, or lying in wait, there at its start, opens and is played: the act is the hero's turn, else the end | enforced | `rules/undertakings/window.py` | `unit/rpg/test_undertakings_day.py::test_in_it_and_there_at_its_start_the_window_opens_and_waits_for_the_hero` |  |
| `undertaking.do_it` | Done with the hero, at their turn's minute: they were there, and took the agreed share | enforced | `rules/undertakings/played.py` | `unit/rpg/test_undertakings_day.py::test_the_hero_does_it_with_them_takes_the_agreed_share_and_the_law_would_call_them_an_accomplice` | Scenario 10 |
| `undertaking.accomplice` | Helping is an offence only when the hero knew what it was for, and did a step, was there or took a share | enforced | `rules/undertakings/accomplice.py` | `unit/rpg/test_undertakings_day.py::test_a_rope_bought_without_knowing_what_for_is_no_offence` | Scenario 11; Q-692 |
| `undertaking.informed` | Telling the watch clears what came before and being there, not a share taken after | enforced | `rules/undertakings/accomplice.py` | `unit/rpg/test_undertakings_day.py::test_having_informed_clears_what_came_before_and_being_there_but_not_a_share_taken_after` | Scenarios 12 and 13 |
| `undertaking.absent` | In it and away: they wait to the end, then a careful leader calls it off and a bold one goes on; the absence is a doubt | enforced | `rules/undertakings/window.py` | `unit/rpg/test_undertakings_day.py::test_in_it_and_away_they_wait_to_the_end_then_a_careful_leader_calls_it_off_and_a_bold_one_goes_on` |  |
| `undertaking.be_there` | Lying in wait, the hero stops them in the act, sees who, and they hold it against the hero | enforced | `rules/undertakings/played.py` | `unit/rpg/test_undertakings_day.py::test_lying_in_wait_the_hero_stops_them_in_the_act_sees_who_and_they_hold_it_against_the_hero` |  |
| `undertaking.watching` | Lying in wait and doing nothing, the hero sees it done at the end, and is no accomplice | enforced | `rules/undertakings/kinds/burgle.py` | `unit/rpg/test_undertakings_day.py::test_lying_in_wait_and_doing_nothing_the_hero_sees_it_done_at_the_end` |  |
| `undertaking.take_bag` | The whole bag is a theft from them: each holds their part against the hero | enforced | `rules/undertakings/played.py` | `unit/rpg/test_undertakings_day.py::test_the_whole_bag_is_a_theft_from_them_and_each_holds_their_part_against_the_hero` | Scenario 16 |
| `undertaking.expected_at` | A wait, a sleep or time away stops at the time the hero believes, not the real one | enforced | `rules/undertakings/played.py` | `unit/rpg/test_undertakings_day.py::test_a_wait_stops_at_the_time_the_hero_believes_not_the_real_one` | Scenario 14 |
| `undertaking.window_left` | A hero who leaves a plan while it waits for them leaves no window open for ever | enforced | `rules/undertakings/window.py` | `unit/rpg/test_undertakings_day.py::test_a_hero_who_leaves_it_while_it_waits_for_them_leaves_no_window_open_for_ever` |  |
| `undertaking.on_road` | A hero on a journey through a window's start is at no place: they wait for the hero | enforced | `session/turn/world_tick.py` | `unit/rpg/test_undertakings_day.py::test_a_journey_through_its_start_leaves_them_waiting_for_the_hero_and_a_wait_there_opens_it` |  |
| `undertaking.against_hero` | A plan aimed at the hero can't be joined, waited for or stopped | enforced | `rules/undertakings/played.py` | `unit/rpg/test_undertakings_day.py::test_a_plan_aimed_at_the_hero_cannot_be_joined_waited_for_or_stopped` |  |
| `undertaking.lawless_only` | Only a lawless plan can be stopped or told to the watch | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_day.py::test_only_a_lawless_plan_can_be_stopped_or_told_to_the_watch` |  |
| `undertaking.watching_in_it` | In it, there at the end and doing nothing, the hero only watches: no part in the act | enforced | `rules/undertakings/window.py` | `unit/rpg/test_undertakings_day.py::test_in_it_there_at_the_end_and_doing_nothing_the_hero_only_watches` |  |
| `undertaking.put_off_meant` | A be_there for a window since put off is no longer meant | enforced | `rules/undertakings/played.py` | `unit/rpg/test_undertakings_day.py::test_a_be_there_for_a_window_since_put_off_is_no_longer_meant` |  |
| `undertaking.revenge_begins` | A wrong against the hero is taken up without waiting out a rest or the day's roll | enforced | `rules/undertakings/choose.py` | `unit/rpg/test_undertakings_day.py::test_a_wrong_against_the_hero_is_taken_up_without_waiting_out_the_rest_or_the_days_roll` | Scenario 16 |
| `undertaking.revenge_warning` | Revenge gives its sign first, and blackens the hero's name only on a later day | enforced | `rules/undertakings/kinds/revenge.py` | `unit/rpg/test_undertakings_day.py::test_revenge_gives_its_sign_first_and_blackens_the_heros_name_only_after_it` | Section 10's rule of warning |
| `undertaking.revenge_mended` | Paying back what was taken mends the wrong and ends the revenge | enforced | `rules/undertakings/moves.py` | `unit/rpg/test_undertakings_day.py::test_paying_back_what_was_taken_mends_the_wrong_and_ends_the_revenge` |  |
| `undertaking.whose_trouble` | A kind answers its person's own trouble, `collect` another's debt that names them, `help` another's need whom they are fond of (kin, or warmth 2 or more) | enforced | `rules/undertakings/choose.py` | `unit/rpg/test_undertakings_ordinary.py::test_a_debt_is_collected_by_the_one_owed_and_never_by_the_debtor_and_a_friend_helps_the_debtor` | Section 5 |
| `undertaking.collect` | Asking for a debt: paid, forgiven, more time (not tried again) or, from a hot temper, a quarrel; no coin moves between townsfolk | enforced | `rules/undertakings/kinds/collect.py` | `unit/rpg/test_undertakings_ordinary.py::test_asking_for_a_debt_is_paid_forgiven_given_more_time_or_a_quarrel` | Paid in part and `wronged` are not built |
| `undertaking.make_peace` | A go-between both can bear: mended brings each side below 0 up to 0 whatever the week and settles the quarrel; or each side a step colder | enforced | `rules/undertakings/kinds/make_peace.py` | `unit/rpg/test_undertakings_ordinary.py::test_a_go_between_mends_a_quarrel_whatever_the_week_or_it_goes_worse` | Only an open `quarrel` sets it off; an old coolness with no trouble is not built |
| `undertaking.raise_coin` | A sum owed or short raised a day at a time by venture's rule; raised, the trouble is paid and the pot goes to the households; not in time, the stake back and the trouble open | enforced | `rules/undertakings/kinds/raise_coin.py` | `unit/rpg/test_undertakings_ordinary.py::test_a_sum_is_raised_a_day_at_a_time_then_the_debt_is_paid_and_every_coin_accounted_for` | Section 6 |
| `undertaking.employment` | One who wants out and sells from nowhere asks a keeper with room (under 3 hands); taken on, their work is a hand there in the keeper's hours from that day; or turned away | enforced | `rules/undertakings/kinds/employment.py` | `unit/rpg/test_undertakings_ordinary.py::test_one_who_wants_out_is_taken_on_as_a_hand_in_the_keeper_s_hours_or_turned_away` | `out_of_work` doesn't exist as a trouble yet; pays nobody by name |
| `undertaking.learn` | One who wants out asks someone able in a trade they aren't; agreed is a kept `teaching` tie, and the trouble stays open | enforced | `rules/undertakings/kinds/learn.py` | `unit/rpg/test_undertakings_ordinary.py::test_a_keeper_agrees_to_teach_and_the_arrangement_is_kept_as_a_teaching_tie` | Able: whoever trades from a place (shopkeeping) until npc-lives' skills |
| `undertaking.help_in_need` | A friend's or kin's help settles a need what they can spare covers; either way the one helped thinks better of them | enforced | `rules/undertakings/kinds/help.py` | `unit/rpg/test_undertakings_ordinary.py::test_a_friend_s_help_settles_a_small_need_and_either_way_he_thinks_better_of_them` | No coin moves between townsfolk |
| `undertaking.chain` | A chain of one harm answering another goes at most two deep | enforced | `rules/undertakings/troubles.py` | `unit/rpg/test_undertakings_day.py::test_a_chain_of_harms_goes_at_most_two_deep` |  |

## The world's people with each other

| Id | Rule | State | Where | Test | Note |
|---|---|---|---|---|---|
| `social.tie_start` | Where nothing moved it, warmth starts mild (-1 to 1) from the seed and the bent, the same every time, and nothing is stored | enforced | `rules/social/ties.py` | `unit/rpg/test_social_ties.py::test_where_nothing_moved_it_warmth_starts_mild_by_seed_and_bent_and_the_same_every_time` | [social-life.md](design/social-life.md), section 3 |
| `social.tie_authored` | An author writes their own side; a written line with no number never starts cool; unknown ids are left out | enforced | `rules/social/ties.py` | `unit/rpg/test_social_ties.py::test_an_author_writes_their_own_side_and_a_written_line_without_a_number_never_starts_cool` | Scenario 11 |
| `social.tie_moved` | A side moves at most once a week by itself; the row goes when both are back where they started | enforced | `foundation/state/social_book.py` | `unit/rpg/test_social_ties.py::test_a_side_moves_once_a_week_by_itself_and_the_row_goes_when_both_are_back_where_they_started` |  |
| `social.kept_word` | A kept word stays in the row and goes after a year with nothing between the two | enforced | `rules/social/ties.py` | `unit/rpg/test_social_ties.py::test_a_kept_word_stays_in_the_row_and_goes_after_a_year_with_nothing_between_them` |  |
| `social.fade` | Warmth not renewed fades a step back toward its start after sixty days | enforced | `rules/social/ties.py` | `unit/rpg/test_social_ties.py::test_warmth_not_renewed_fades_a_step_back_toward_its_start_after_sixty_days` |  |
| `social.caps` | With no room, a mild change isn't written and a quarrel takes the place of the mildest row | enforced | `rules/social/ties.py` | `unit/rpg/test_social_ties.py::test_with_no_room_a_mild_change_is_not_written_and_a_quarrel_takes_the_place_of_the_mildest_row` | Scenario 27 |
| `social.manner` | Talk is told a pair's manner as anyone could see it, never why | enforced | `rules/chatter.py` | `unit/rpg/test_social_ties.py::test_talk_is_told_their_manner_as_anyone_could_see_it_never_why` | Scenario 23 |
| `social.hidden` | A moved tie is never reported, and with social life off nothing moves | enforced | `rules/undertakings/view.py` | `unit/rpg/test_social_ties.py::test_a_moved_tie_is_never_reported_and_off_moves_nothing` | Scenario 12 |
| `social.meetings` | Each day a town gets its meetings in free hours, and nobody meets two days running | enforced | `rules/social/meetings.py` | `unit/rpg/test_social_meetings.py::test_each_day_a_town_gets_its_meetings_in_free_hours_and_nobody_meets_two_days_running` | Section 4 |
| `social.meeting_held` | A meeting holds its people for its hours, below a step and a service, then lets them go | enforced | `rules/routines.py` | `unit/rpg/test_social_meetings.py::test_a_meeting_holds_its_people_for_its_hours_below_a_step_and_then_lets_them_go` |  |
| `social.off` | Social life off makes no meetings, and days are as they were | enforced | `rules/social/meetings.py` | `unit/rpg/test_social_meetings.py::test_social_life_off_makes_no_meetings_and_days_are_as_they_were` | Scenario 12 |
| `social.at_odds` | People at odds never choose each other | enforced | `rules/social/meetings.py` | `unit/rpg/test_social_meetings.py::test_people_at_odds_never_choose_each_other` |  |
| `social.together` | In the open only those who came to meet are together; in a room anyone is | enforced | `rules/social/together.py` | `unit/rpg/test_social_meetings.py::test_in_the_open_only_those_who_came_to_meet_are_together_and_in_the_room_anyone_is` | Scenario 16 |
| `social.got_on` | Getting on warms each side by itself and stops at friend | enforced | `rules/social/together.py` | `unit/rpg/test_social_meetings.py::test_getting_on_warms_each_side_by_itself_and_stops_at_friend` |  |
| `social.quarrel` | Arguments put them at odds with a quarrel of record; making up settles it | enforced | `rules/social/together.py` | `unit/rpg/test_social_meetings.py::test_two_arguments_put_them_at_odds_with_a_quarrel_and_making_up_settles_it` | Scenarios 3 and 4 |
| `social.helped` | A listening ear warms the one helped and pays no debt | enforced | `rules/social/together.py` | `unit/rpg/test_social_meetings.py::test_a_listening_ear_warms_the_one_helped_and_pays_no_debt` | Scenario 20 |
| `social.meetings_hidden` | Meetings are never reported | enforced | `rules/undertakings/view.py` | `unit/rpg/test_social_meetings.py::test_meetings_are_never_reported` |  |
| `social.deterministic` | The same days twice give the same town | enforced | `rules/social/together.py` | `unit/rpg/test_social_meetings.py::test_the_same_days_twice_give_the_same_town` |  |
| `social.weakens` | What one saw the next was told, and the third hears only they say; nothing is made up, and a stranger knows nothing | enforced | `rules/social/telling.py` | `unit/rpg/test_social_telling.py::test_what_one_saw_the_next_was_told_and_the_third_only_hears_they_say` | Scenario 5 |
| `social.who_tells` | Nobody tells a stranger unless candid, and the cautious wait for a friend | enforced | `rules/social/telling.py` | `unit/rpg/test_social_telling.py::test_nobody_tells_a_stranger_unless_candid_and_the_cautious_wait_for_a_friend` |  |
| `social.never_told` | Nothing about a close friend, kin or a plan of their own is passed on | enforced | `rules/social/telling.py` | `unit/rpg/test_social_telling.py::test_nothing_about_a_close_friend_kin_or_their_own_plan_is_passed_on` | Scenario 7 |
| `social.shares` | A trouble is told only as its shares allow | enforced | `rules/social/telling.py` | `unit/rpg/test_social_telling.py::test_a_trouble_is_told_only_as_its_shares_allow` | Scenario 18 |
| `social.hearsay` | The watch is sent back along the way the word came; hearsay is never evidence | enforced | `rules/crime/others.py` | `unit/rpg/test_social_telling.py::test_the_watch_is_sent_back_along_the_way_the_word_came_and_hearsay_is_never_evidence` | Scenario 6 |
| `social.forgotten` | A private thing is forgotten after a month, or once the matter is settled | enforced | `rules/social/telling.py` | `unit/rpg/test_social_telling.py::test_a_private_thing_is_forgotten_after_a_month_or_once_the_matter_is_settled` |  |
| `social.heard_caps` | A person keeps six, and a settled matter makes room first | enforced | `foundation/state/social_book.py` | `unit/rpg/test_social_telling.py::test_a_person_keeps_six_and_a_settled_matter_makes_room_first` |  |
| `social.heard_hidden` | Another person's private thing is never reported; the hero's is | enforced | `rules/undertakings/view.py` | `unit/rpg/test_social_telling.py::test_another_persons_private_thing_is_never_reported_and_the_heros_is` |  |

## What the world's people want from life

| Rule | What it does | State | Where | Test | Notes |
|---|---|---|---|---|---|
| `aspiration.origin` | Their row first, then an author's mark (`aspires`, `none` included), nothing for an author's person whose goals are unmarked, else their nature | enforced | `rules/aspirations/nature.py` | `unit/rpg/test_aspirations_wanting.py::test_an_author_s_mark_comes_first_none_is_content_and_an_author_who_said_nothing_gives_none` | Q-711 |
| `aspiration.nature` | Four adults in ten by two seeded draws that never change; never anyone undertakings never picks | enforced | `rules/aspirations/nature.py` | `unit/rpg/test_aspirations_wanting.py::test_nature_is_the_same_each_time_and_never_reaches_those_never_picked` | Q-709 |
| `aspiration.counter` | Whoever keeps a counter never wants a place of their own or better work | enforced | `rules/aspirations/nature.py` | `unit/rpg/test_aspirations_wanting.py::test_who_keeps_a_counter_is_never_given_a_place_of_their_own_or_better_work` | A limit of this version |
| `aspiration.mark` | A world goal has `aspires` or beats, never both, and a person marks one at most | enforced | `genesis/worlds/world_play_sections.py` | `unit/rpg/test_aspirations_wanting.py::test_a_world_goal_may_not_both_aspire_and_have_beats_nor_a_person_mark_two` |  |
| `aspiration.trade_start` | Whoever trades from a place keeps shop and is able in the craft their own job names; selling never makes a maker | enforced | `rules/aspirations/trades.py` | `unit/rpg/test_aspirations_wanting.py::test_whoever_trades_from_a_place_keeps_shop_and_is_able_in_the_craft_their_job_names` |  |
| `aspiration.trade_author` | An author's trades are read; a level not given is drawn, never master | enforced | `rules/aspirations/trades.py` | `unit/rpg/test_aspirations_wanting.py::test_an_author_s_trades_are_read_and_a_level_not_given_is_drawn_never_master` |  |
| `aspiration.trade_rows` | A level learned in play is kept over the world's; three a person at most | enforced | `foundation/state/aspirations_book.py` | `unit/rpg/test_aspirations_wanting.py::test_a_level_learned_in_play_is_kept_over_the_world_s_and_a_person_holds_three_at_most` |  |
| `aspiration.goals_told` | A marked goal reaches no reader until the hero is told it, and the profile's wants waits with it | enforced | `rules/aspirations/view.py` | `unit/rpg/test_aspirations_wanting.py::test_a_marked_goal_stays_out_of_every_reader_until_the_hero_is_told_and_then_it_is_said` | The launch's text copy too |
| `aspiration.tells` | Whether they say is code's: an author's shares, else trust 20 or candour 4 | enforced | `rules/aspirations/view.py` | `unit/rpg/test_aspirations_wanting.py::test_whether_they_tell_is_code_s_trust_or_candour_and_an_author_s_never_holds_against_both` | The dialogue topic `aspiration` |
| `aspiration.of` | What a wish is of is settled when its row is written | enforced | `rules/aspirations/nature.py` | `unit/rpg/test_aspirations_wanting.py::test_nature_s_wish_has_what_it_is_of_settled_when_its_row_is_written` |  |
| `aspiration.now` | Code's line of what someone does now goes with what an author wrote | enforced | `rules/aspirations/view.py` | `unit/rpg/test_aspirations_wanting.py::test_the_now_line_is_code_s_and_says_a_job_taken_since` | Dialogue only so far |
| `aspiration.lessons` | A lesson keeps three to six days, one teacher a pupil and two pupils a teacher, counted once a day | enforced | `foundation/state/aspirations_book.py` | `unit/rpg/test_aspirations_wanting.py::test_a_lesson_keeps_three_to_six_days_one_teacher_a_pupil_and_two_pupils_a_teacher` |  |
| `aspiration.left` | The settlements the hero left are kept, the last twelve | enforced | `foundation/state/aspirations_book.py` | `unit/rpg/test_aspirations_wanting.py::test_settlements_left_keep_the_last_twelve` |  |
| `aspiration.report` | Only what the hero learned leaves the server; a made town, a profile and an extension go by ids | enforced | `rules/undertakings/view.py` | `unit/rpg/test_aspirations_wanting.py::test_only_learning_what_someone_wants_leaves_the_server_and_a_made_town_goes_by_ids` | `quest/story.public_change` |

## Not our rules

Chosen not to have, so no one adds them by accident: classes, spell slots, armour class, challenge ratings, proficiency
bonuses, saving throws, long and short rests as resources, and one action with one bonus action a turn.

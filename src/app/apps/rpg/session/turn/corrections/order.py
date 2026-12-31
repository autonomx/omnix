"""The corrections of the model's reading, in the order they are run (``session/turn/intent.py`` runs each list in its
place). The order is part of what they do: a correction sees the line as those before it left it. A new one goes where the
line it is for is still misread, and where no later one should have settled the line instead.
"""
from __future__ import annotations

from app.apps.rpg.session.turn.corrections import days, growth, in_court, needs, people, rows, trade, whereabouts, which_one, wondered
from app.apps.rpg.session.turn.intent_line import Correction

Listed = tuple[Correction | tuple[Correction, ...], ...]  # those given as one: the first with anything to say is run

# On the model's rows, before they are held to be readings.
ROWS: Listed = (rows.ability_not_talk, rows.perk_by_name, rows.sneaks_by_no_one, rows.looks_for_the_quests_thing, rows.looks_over_wares, rows.serves_at_the_stall,
                rows.takes_a_turn_back, rows.settings_meant, rows.whats_next)
NAMES: Listed = (rows.words_to_ids, rows.looks_about, rows.reads_the_wanted_board, rows.works_the_cells_lock, rows.looks_at_what_stands_here,
                rows.reads_what_they_hold, rows.takes_on_their_quest, rows.kind_to_a_beast,
                rows.joins_a_side)  # for the readings made of them: later corrections see the words the model wrote

# On the readings, before they are looked at as a question or a deed.
READ: Listed = (
    in_court.how_it_stands, in_court.witness_questioned, in_court.said_to_the_court,
    people.said_to_who_is_named, people.quest_managed, needs.which_care, needs.own_care, people.beside_already, people.their_matters, people.quest_put_to_them,
    people.bought_of_a_step, people.tried_of_a_step, people.decided_of_a_step, people.petitioned_elsewhere, trade.board_elsewhere,
    people.job_reported,
    growth.power_given_up, growth.growth_raised, growth.growth_left_to_them, trade.toll_paid, trade.law_bribed, (growth.each_growth_named, growth.growth_named), growth.respec_agreed,
    growth.growth_asked_of_them, growth.lesson_here, growth.teacher_asked, people.home_not_a_partner, people.keeps_our_home, people.asked_to_live_with,
    people.goes_with_them,
    growth.power_practised, people.asked_out,
    wondered.its_own_thing, wondered.looked_round, wondered.short_rest, wondered.keeps_watch,
    trade.debt_repaid, trade.hire_given_back, trade.goods_on_sale, trade.got_at_a_stall, trade.craft_named, trade.workplace_said, whereabouts.set_out_together, whereabouts.ridden_there,
)

# Two questions of the hero at once: before the line is known to ask.
TOGETHER: Listed = (people.several_statuses,)

# What the line asks of the game, of someone here or of someone elsewhere, and whom it is said to.
ASKED: Listed = (
    people.their_own_case,
    growth.learning_from_someone_away, growth.what_can_be_learned, growth.service_asked, trade.ride_asked, trade.work_sought, trade.work_asked,
    trade.craft_asked, people.listens, people.listens_to_plans, people.kin_not_flirted_with, whereabouts.where_someone_is,
    whereabouts.the_way_asked_of_them, whereabouts.the_way_asked, whereabouts.who_mends, whereabouts.bed_sought, whereabouts.clothes_sought, trade.deal_said, trade.stake_said,
    trade.holdings_asked, people.carer_sought, people.child_sought, people.company_asked, wondered.weather_now,
    people.who_minds_a_child, people.tender_with_a_child,
    trade.property_asked, trade.where_sold, trade.goods_priced, trade.wares_of_all, trade.trade_asked,
    people.help_asked, people.asked_to_mind_a_child, people.fee_asked, people.companion_health, needs.remedy_held, needs.care_asked, needs.named_care,
    people.asked_of_no_one, people.asked_by_name, people.office_asked_for, people.petition_meant, people.vote_bought, trade.nothing_to_bribe, people.vote_not_before_it, people.who_rules_asked,
    whereabouts.town_on_the_move, people.kin_elsewhere, people.kin_spoken_to, people.quest_not_lore,
    people.quest_not_standing, people.quest_not_asked_of_them, people.quest_asked_about,
    people.given_to_someone_away, whereabouts.put_to_someone_away, wondered.the_way_there, wondered.one_price, wondered.sold_here,
    wondered.exclaimed, wondered.declined, wondered.asked_about,
)

# What is bought, sold or said, and to whom.
MEANT: Listed = (
    trade.worth_asked, (trade.no_ware_named, trade.of_seller, trade.ware_by_name), trade.wanted_unsold, people.said_to_them,
)

# One deal of two halves; else which of several readings is first, for the deciding alone.
ONE_DEAL: Listed = (trade.swap,)
FIRST: Listed = (needs.sleeps_where_paid, needs.slept_rough, days.days_said, days.weeks_rented, needs.hours_said, needs.until_morning,
                 needs.eats_or_drinks, needs.on_the_way,
                 trade.weapon_first, trade.taken_first,
                 trade.hired, trade.by_price, trade.eaten_together, needs.fed_first, trade.all_at_once, trade.every_one)

# On what was decided.
OF_TWO: Listed = (people.two_spoken_to,)
DECIDED: Listed = (needs.eats_not_gathers, needs.eats_what_is_carried, needs.drinks_from_the_skin, needs.refill_not_bought, which_one.nearest_meant)

# With nothing decided; and then when the model would ask something back, or read nothing the scene holds.
UNDECIDED: Listed = (
    needs.eats_or_drinks_here, whereabouts.searched_elsewhere, people.unsure_of_what_is_said, whereabouts.called_someone_away, people.question_put_to_someone,
    people.said_to_them_by_name, people.work_they_have,
    trade.unsure_deal, whereabouts.no_such_place, wondered.asked_of_the_game, wondered.remark,
)
ASKED_BACK: Listed = (
    trade.bought_by_name, needs.free_water, whereabouts.place_by_name, whereabouts.town_by_name, whereabouts.away_by_name,
    growth.growth_by_its_name, growth.power_with_no_foe, people.said_to_the_hearer, whereabouts.already_home, whereabouts.already_in_town,
    trade.which_ware, which_one.one_left,
)
UNREAD: Listed = (people.lore_put_to_them,)

EVERY: tuple[Correction, ...] = tuple(
    one for listed in (ROWS, NAMES, READ, TOGETHER, ASKED, MEANT, ONE_DEAL, FIRST, OF_TWO, DECIDED, UNDECIDED, ASKED_BACK, UNREAD)
    for entry in listed for one in (entry if isinstance(entry, tuple) else (entry,)))

__all__ = ["ASKED", "ASKED_BACK", "DECIDED", "EVERY", "FIRST", "MEANT", "NAMES", "OF_TWO", "ONE_DEAL", "READ", "ROWS", "TOGETHER",
           "UNDECIDED", "UNREAD"]

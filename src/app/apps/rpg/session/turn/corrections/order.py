"""The corrections of the model's reading, in the order they are run (``session/turn/intent.py`` runs each list in its
place). The order is part of what they do: a correction sees the line as those before it left it. A new one goes where the
line it is for is still misread, and where no later one should have settled the line instead.
"""
from __future__ import annotations

from app.apps.rpg.session.turn.corrections import growth, needs, people, rows, trade, whereabouts
from app.apps.rpg.session.turn.intent_line import Correction

Listed = tuple[Correction | tuple[Correction, ...], ...]  # those given as one: the first with anything to say is run

# On the model's rows, before they are held to be readings.
ROWS: Listed = (rows.ability_not_talk, rows.perk_by_name)
NAMES: Listed = (rows.words_to_ids,)  # for the readings made of them: later corrections see the words the model wrote

# On the readings, before they are looked at as a question or a deed.
READ: Listed = (
    people.quest_managed, needs.own_care, people.beside_already, people.their_matters, people.job_reported,
    growth.growth_raised, trade.toll_paid, (growth.each_growth_named, growth.growth_named), growth.respec_agreed,
    growth.growth_asked_of_them, growth.lesson_here, growth.teacher_asked, people.home_not_a_partner, trade.debt_repaid,
    trade.goods_on_sale, trade.workplace_said,
)

# Two questions of the hero at once: before the line is known to ask.
TOGETHER: Listed = (people.several_statuses,)

# What the line asks of the game, of someone here or of someone elsewhere, and whom it is said to.
ASKED: Listed = (
    growth.learning_from_someone_away, growth.what_can_be_learned, growth.service_asked, trade.ride_asked, trade.work_asked,
    trade.craft_asked, people.listens, people.listens_to_plans, people.kin_not_flirted_with, whereabouts.where_someone_is,
    whereabouts.the_way_asked, whereabouts.who_mends, whereabouts.bed_sought, trade.deal_said, trade.stake_said,
    trade.holdings_asked, people.carer_sought, trade.property_asked, trade.where_sold, trade.goods_priced, trade.trade_asked,
    people.help_asked, people.fee_asked, people.companion_health, needs.remedy_held, needs.care_asked, needs.named_care,
    people.asked_of_no_one, people.office_asked_for, people.petition_meant, people.who_rules_asked,
    whereabouts.town_on_the_move, people.kin_elsewhere, people.kin_spoken_to, people.quest_not_lore,
    people.given_to_someone_away, whereabouts.put_to_someone_away,
)

# What is bought, sold or said, and to whom.
MEANT: Listed = (trade.worth_asked, (trade.of_seller, trade.ware_by_name), trade.wanted_unsold, people.said_to_them)

# One deal of two halves; else which of several readings is first, for the deciding alone.
ONE_DEAL: Listed = (trade.swap,)
FIRST: Listed = (needs.slept_rough, needs.on_the_way, trade.weapon_first, trade.by_price, needs.fed_first, trade.all_at_once)

# On what was decided.
OF_TWO: Listed = (people.two_spoken_to,)
DECIDED: Listed = (needs.eats_not_gathers, needs.drinks_from_the_skin, needs.refill_not_bought)

# With nothing decided; and then when the model would ask something back, or read nothing the scene holds.
UNDECIDED: Listed = (
    needs.eats_or_drinks_here, whereabouts.called_someone_away, people.question_put_to_someone, people.said_to_them_by_name,
    trade.unsure_deal, whereabouts.no_such_place,
)
ASKED_BACK: Listed = (
    trade.bought_by_name, needs.free_water, whereabouts.place_by_name, whereabouts.town_by_name, whereabouts.away_by_name,
    growth.growth_by_its_name, people.said_to_the_hearer, whereabouts.already_in_town,
)
UNREAD: Listed = (people.lore_put_to_them,)

EVERY: tuple[Correction, ...] = tuple(
    one for listed in (ROWS, NAMES, READ, TOGETHER, ASKED, MEANT, ONE_DEAL, FIRST, OF_TWO, DECIDED, UNDECIDED, ASKED_BACK, UNREAD)
    for entry in listed for one in (entry if isinstance(entry, tuple) else (entry,)))

__all__ = ["ASKED", "ASKED_BACK", "DECIDED", "EVERY", "FIRST", "MEANT", "NAMES", "OF_TWO", "ONE_DEAL", "READ", "ROWS", "TOGETHER",
           "UNDECIDED", "UNREAD"]

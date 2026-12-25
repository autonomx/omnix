"""The first values of what the world's people are up to (docs/rpg/design/undertakings.md, section 16), named once
here for the playthrough suite to tune."""
from __future__ import annotations

# A bent's traits: 1 to 5 with these weights; one leaning half the time, for or against evenly (section 4).
BENT_WEIGHTS = (10, 20, 40, 20, 10)
BENT_LEANINGS = ("law", "gain", "daring", "mercy", "honesty")
BENT_LEANING_IN = 50

# Ordinary life's troubles (Q-693): a chance a week in each active settlement, and which kind, until step 6.
ORDINARY_IN = 50
ORDINARY_KINDS = (("owes", 40), ("short", 25), ("wants_out", 35))
SUM_MEALS = (3, 10)  # what is owed or short, in meals
LAPSE_DAYS = 60  # a debt written off, a sum no longer wanted, someone at peace with their work
WRONG_DAYS = 120  # a wrong let go
WRITTEN_DEBTS_MOST = 2  # debts a world's author may write for one person, each of at most this many meals
WRITTEN_MEALS_MOST = 20
LEAVES_IN = 75  # one that was answered leaves another behind it (life-stories.md, section 4)
LEAVES_MOST = 2  # this many after each other, at most

# How many at once (Q-690): a settlement's, by the setting, and the world's.
CAPS = {"quiet": 1, "standard": 2, "busy": 4}
START_IN = {"quiet": 5, "standard": 10, "busy": 20}  # each day, a settlement under its cap
WORLD_MOST = 12
REST_DAYS = 30  # after one, before the next
RECENT_DAYS = 60  # a kind that ended here this lately counts half

# A venture (section 5).
VENTURE_SUM_DAYS = 10  # its sum: ten days of the market's wage
VENTURE_SHARE_PARTS = 3  # its share: a third of one day's local demand
VENTURE_MARGIN_K = 140  # against the market stall's 150
VENTURE_LOOK_DAYS = 30
VENTURE_OWED_DAYS = 14  # closed when it owes this many days' pitch
AGAIN_DAYS = 30  # a way only talked out of, or put off, before it may be tried again (life-stories.md, Q-1007)
RAISE_DAYS = 30  # a sum raised a day at a time, up to this long
SAVING_SHARE = 100  # at most a hundredth of the households' cash a day
SAVING_FLOOR_PARTS = 2  # and nothing while they hold less than half what they started with
VENTURE_HOURS = (8, 16)  # a stall's keeper stands there these hours

# Steps (section 16).
STEP_MINUTES = 60
NO_SCHEDULE_HOUR = 18
NOTICED_IN = 10  # anyone awake there at its minute, each
MEETING_REACH = 30  # minutes by open road from where each comes and goes to
SAME_SETTLEMENT_WAY = 10  # two places of one settlement with no road written between them
ON_THE_ROAD = 10  # a way this long or longer is spent on the road, at no place

# A burglary (sections 6, 7 and 16).
BURGLE_PARTNER_IN = 50  # half of burglaries look for a partner
BURGLE_MOST = 2  # at most two people, the hero not counted
WINDOW_DAYS = (3, 7)  # after it starts
WINDOW_HOURS = (22, 23, 0, 1, 2, 3, 4)  # the hour fewest are awake there, ties to the earliest
WINDOW_MINUTES = 120
FOLLOWS_DAYS = 10  # a haul stays in the pot this long, where the watch can still find it
PUT_OFF_MOST = 1  # a window missed is put off once, then dropped
PUT_OFF_DAYS = 2

# Taking part (sections 9 and 10, step 4).
ASK_IN_TRUST = 30  # a lawless plan takes in someone its member trusts this far; a lawful one anyone not distrusted
INVITE_TRUST = 40  # a member who trusts the hero this far brings it up with them (being told, section 8)
ADVISE_TRUST = 20  # the leader takes the hero's advice from this far
QUESTIONS_A_DAY = 2  # a third question to a member in one day is a doubt
WARN_TRUST = 30  # a warning believed by trust, or by a fact the hero has from two sources or their own eyes
INFORM_FACTS = 2  # what the law wants before it acts on the hero's word
INFORM_PRICE_MEALS = 3  # at most, once, from the watch's treasury
SPOIL_DIFFICULTY = 12  # the hero's sneak, 2 more for each member there
TURN_DIFFICULTY = 12  # the hero's persuade, 2 more for each point of the member's greed over 3
ANSWER_DIFFICULTY = 10  # the hero's persuade, 2 more for each point of the doubt's weight
THREAT_MEALS = 5  # what someone pays to keep it quiet, at most: from the pot first, then their household
DOUBT_WEIGHTS = {"listened": 1, "asked": 1, "refused": 1, "left": 2, "spoiled": 2, "warned": 2, "robbed_first": 2,
                 "seen_with_law": 3, "turning": 3, "absent": 2}
DOUBT_LEVELS = (1, 3, 4, 6)  # what a member must hold to act one step further: ask, a false day, exclude, call off
LEADER_ONLY_FROM = 3  # excluding the hero and calling it off are the leader's
PASS_HOURS = (8, 12, 18, 21)  # members awake in one place at one of these hours of a day pass on what they hold
FALSE_DAYS = 1  # a false day is the real one moved on this far
MOVE_MINUTES = {"listen": 10, "ask_in": 10, "help": 60, "spoil": 60, "advise": 10, "ask_about": 10, "warn": 10,
                "inform": 20, "turn": 20, "answer_need": 10, "threaten": 10, "leave": 5, "answer": 10,
                "be_there": 5, "act": 30, "stop": 10, "take_share": 5, "take_bag": 10,
                "gift": 10, "lend_for": 10, "name_one": 10, "carry": 10,
                "speak_for": 20, "bring_together": 10, "take_side": 10, "pass_on": 10}

# The day itself (section 11, step 5).
ABSENT_CALL_OFF = 3  # a leader this careful calls it off when the hero, in it, isn't there by its end; else they go on
CHAIN_MOST = 2  # one harm answering another goes at most this deep (a trouble's ``depth``)
REVENGE_FIT_TEMPER = 3  # who takes a wrong to heart enough to answer it: temper this high, or greed 4 and caution 2
REVENGE_WINDOW_DAYS = (1, 3)  # its day, this many days after the word that they have been asking about the hero
REVENGE_PUT_OFF_MOST = 3  # put off a day while the hero has had no sign of it; then it cools, and is dropped

__all__ = ["ABSENT_CALL_OFF", "AGAIN_DAYS", "CHAIN_MOST", "REVENGE_FIT_TEMPER",
           "REVENGE_PUT_OFF_MOST", "REVENGE_WINDOW_DAYS", "ADVISE_TRUST", "ANSWER_DIFFICULTY", "ASK_IN_TRUST", "DOUBT_LEVELS", "DOUBT_WEIGHTS", "FALSE_DAYS",
           "INFORM_FACTS", "INFORM_PRICE_MEALS", "INVITE_TRUST", "LEADER_ONLY_FROM", "MOVE_MINUTES", "PASS_HOURS",
           "QUESTIONS_A_DAY", "SPOIL_DIFFICULTY", "THREAT_MEALS", "TURN_DIFFICULTY", "WARN_TRUST",
           "BENT_LEANINGS", "BURGLE_MOST", "BURGLE_PARTNER_IN", "FOLLOWS_DAYS", "PUT_OFF_DAYS", "PUT_OFF_MOST",
           "WINDOW_DAYS", "WINDOW_HOURS", "WINDOW_MINUTES", "BENT_LEANING_IN", "BENT_WEIGHTS", "CAPS", "LAPSE_DAYS", "LEAVES_IN", "LEAVES_MOST", "MEETING_REACH",
           "NOTICED_IN", "NO_SCHEDULE_HOUR", "ON_THE_ROAD", "ORDINARY_IN", "ORDINARY_KINDS", "RAISE_DAYS",
           "RECENT_DAYS", "REST_DAYS", "SAME_SETTLEMENT_WAY", "SAVING_FLOOR_PARTS", "SAVING_SHARE", "START_IN",
           "STEP_MINUTES", "SUM_MEALS", "VENTURE_HOURS", "VENTURE_LOOK_DAYS", "VENTURE_MARGIN_K",
           "VENTURE_OWED_DAYS", "VENTURE_SHARE_PARTS", "VENTURE_SUM_DAYS", "WORLD_MOST", "WRONG_DAYS"]

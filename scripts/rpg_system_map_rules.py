"""The RPG system map's ``rules`` nodes, one per rule package or family of mechanics (rpg_system_map_data.py)."""
from __future__ import annotations

from rpg_system_map_paths import A, T
from system_map_data import node

RULE_NODES = [
    node("rules_core", "Rules core", "rules",
         "What every rule shares: the reading vocabulary (IntentCandidate, SceneView), what a rule answers with (outcome.py), checks and rolls, "
         "consequences and what the hero knows, exploration, settings, how long a wait lasts (waiting.py), the hero's rolls "
         "as the play screen shows them (dice.py), the location registry, wording, "
         "state hashing and integrity, and the rules' contracts for the contexts above. Facts that wait: later.py puts "
         "them by, lands or stops them as a day begins and runs a turn's passes over what facts lead to; deeds.py hangs "
         "facts on what the hero does outside a quest; later_game_master.py holds the game master's own to its limits; "
         "fact_claims.py finds a narrator's claim of a change the hero can't know.",
         [A + "rules/"], key_files=[A + "rules/contracts.py", A + "rules/intent/reading.py", A + "rules/outcome.py", A + "rules/checks.py", A + "rules/rolls.py",
                                    A + "rules/consequences.py", A + "rules/later.py", A + "rules/later_game_master.py",
                                    A + "rules/fact_claims.py", A + "rules/hero_knowledge.py", A + "rules/exploration.py",
                                    A + "rules/settings.py", A + "rules/validation/state_hash.py"],
         invariants=["Pure: a rule reads the campaign and returns StateChange values; it writes nothing.",
                     "What waits, and what landed unheard, is in no answer the player gets."],
         tests=["src/tests/unit/rpg/test_consequences.py", "src/tests/unit/rpg/test_rolls.py",
                "src/tests/unit/rpg/test_later_facts.py", "src/tests/unit/rpg/test_deed_facts.py",
                "src/tests/unit/rpg/test_later_facts_game_master.py", "src/tests/unit/rpg/test_fact_claims.py",
                "src/tests/rpg/playthrough/test_later_facts.py", "src/tests/unit/rpg/test_dice.py"],
         docs=["docs/rpg/design/delayed-consequences.md", "docs/rpg/design/checks.md", "docs/rpg/design/dice.md",
               "docs/rpg/design/settings.md"]),
    node("combat", "Combat & creatures", "rules",
         "A fight as one pure rule with two doors (fight.py): open_fight begins one (opening.py), act plays one command; what each is asked for and answers with is command.py. The hero's turn is paid for in action points "
         "(points.py, hero_turn.py, hero_acts.py); shots used up, thrown things and reloading (shots.py); turn order, tactics, distance, reactions, nerve, conditions, stakes "
         "and spoils; what a companion does about their own square on a map (members.py) and what would arm them better (companion_arms.py), their sheet for the player's panels (member_sheet.py); what a power leaves lying on it (leftovers.py, laying.py, hero_leaves.py), whom that harms and whom a blow "
         "pushes (ground_harm.py), and who strikes or steps out of it (ground_turns.py); a creature a power calls (summoning.py); "
         "what the hero's perks do in a fight (fight_perks.py); "
         "abilities; creature kinds, ranks, groups, ecology, designs and loot; wayside encounters.",
         [A + "rules/combat/",
          A + "rules/action_points.py",
          A + "rules/fight_conditions.py",
          A + "rules/fight_core.py", A + "rules/ability_use.py", A + "rules/creature_kinds.py", A + "rules/designs.py",
          A + "rules/ecology.py", A + "rules/groups.py", A + "rules/loot.py", A + "rules/ranks.py", A + "rules/wayside.py",
          A + "rules/wayside_cards.py"],
         key_files=[A + "rules/combat/fight.py", A + "rules/combat/command.py", A + "rules/combat/opening.py", A + "rules/action_points.py", A + "rules/ability_use.py", A + "rules/wayside.py"],
         tests=["src/tests/unit/rpg/test_fight.py", "src/tests/unit/rpg/test_companions_on_the_grid.py", "src/tests/unit/rpg/test_companion_blows.py", "src/tests/unit/rpg/test_ground_of_a_fight.py", "src/tests/unit/rpg/test_encounters.py"],
         docs=["docs/rpg/design/combat.md", "docs/rpg/design/fight-tactics.md", "docs/rpg/design/action-points.md", "docs/rpg/design/ammunition.md", "docs/rpg/design/edge-reactions-and-sustain.md",
               "docs/rpg/design/enemies.md", "docs/rpg/design/encounters.md", "docs/rpg/design/stakes.md"]),
    node("nature", "Living nature", "rules",
         "The land the campaign is played on, as the year turns: where a creature lives in each season, the days it is on "
         "its way between two grounds and what a taken quest keeps in reach (ranges.py), which ecology.lives_at asks for "
         "every meeting, hunt and road. Coming into a region shows one line of a creature on the move there (signs.py, read "
         "at the turn's end by session/turn/seen.py), and people talk of it. Floods and wildfires: where one can begin "
         "(land.py), when, and its whole course worked out as it begins (course.py). One look ahead (course.Ahead), made from "
         "the campaign as the turn found it, serves the whole turn, and the day's turn-over writes the rows whose day has "
         "come (day.py). What the hero saw or heard of one is kept beside its course (known.py), and the map, the planner "
         "and the narrator (claims.py) read that alone. An event closes the country's roads (roads.py, asked by "
         "ways.road_open for whoever goes), costs those who stay (staying.py) and stops a wait or a night where it comes "
         "(session/turn/nature_stop.py), drives creatures to other ground (driven.py), leaves burnt ground poorer and then "
         "richer (burnt.py) and is told on from where it is (news.py). "
         "It brings situations the hero can win something by (situations.py), and the game master may propose one where "
         "the weather would let one begin (proposed.py). What it does to a settlement's buildings is the places' "
         "(rules/places/causes.py). A beast met peacefully can be won with a day's food for its kind on three days "
         "(winning.py, what it eats in animal_food.py) or bought from a seller of animals (sold.py), and the one the hero has "
         "lives by its trust (animals.py) and fights beside them once it trusts enough (in_fight.py; whom a foe turns on is "
         "combat/tactics.py's); session/turn/animals.py is the turn spent on either and the cards that offer "
         "it. animal_told.py is what the narrator and the play screen are told of it, and its claims checked.",
         [A + "rules/nature/", A + "foundation/state/nature_book.py", A + "session/upgrades/nature.py",
          A + "foundation/state/animal_book.py", A + "foundation/state/changes_animals.py",
          A + "foundation/state/reduce_animals.py", A + "session/turn/animals.py"],
         key_files=[A + "rules/nature/ranges.py", A + "rules/nature/signs.py", A + "rules/nature/land.py", A + "rules/nature/course.py",
                    A + "rules/nature/day.py", A + "rules/nature/known.py", A + "rules/nature/roads.py",
                    A + "rules/nature/staying.py", A + "rules/nature/driven.py", A + "rules/nature/burnt.py",
                    A + "rules/nature/news.py", A + "rules/nature/situations.py", A + "rules/nature/proposed.py",
                    A + "rules/nature/winning.py", A + "rules/nature/animals.py", A + "rules/nature/in_fight.py", A + "rules/nature/sold.py",
                    A + "rules/nature/animal_told.py", A + "session/turn/animals.py",
                   A + "world/nature_map.py", A + "foundation/state/nature_book.py"],
         invariants=["Where a creature lives is asked of ecology.lives_at alone.",
                     "No season makes a taken quest's creature impossible to find.",
                     "Nothing begins but through the turn's one course.Ahead; the world's tick rolls nothing.",
                     "What the hero is told or shown of an event is what known.py keeps, never the course beside it.",
                     "The hero has one animal at most; it is no member of the party, no ride and no person, and is never "
                     "killed."],
         tests=["src/tests/unit/rpg/test_nature_ranges.py", "src/tests/unit/rpg/test_nature_signs.py",
                "src/tests/unit/rpg/test_nature_events.py", "src/tests/unit/rpg/test_nature_roads.py",
                "src/tests/unit/rpg/test_nature_staying.py", "src/tests/unit/rpg/test_nature_trade.py",
                "src/tests/unit/rpg/test_nature_driven.py", "src/tests/unit/rpg/test_nature_after.py",
                "src/tests/unit/rpg/test_nature_situations.py", "src/tests/unit/rpg/test_nature_settlements.py",
                "src/tests/unit/rpg/test_nature_animals.py", "src/tests/unit/rpg/test_nature_animal_turns.py",
                "src/tests/unit/rpg/test_nature_sold.py", "src/tests/unit/rpg/test_nature_animal_told.py",
                "src/tests/unit/rpg/test_nature_animal_fight.py", "src/tests/unit/rpg/test_nature_animal_balance.py",
                "src/tests/rpg/playthrough/test_living_nature.py"], docs=["docs/rpg/design/living-nature.md"]),
    node("powers", "Powers", "rules",
         "Magic, hacking, faith and gear on one set of rules: what a world's powers may be, checked by name as its tree is "
         "accepted (contract.py), what one leaves on the ground of a fight (leavings.py), the kinds of harm and how each kind of creature stands to them (harm.py), and a power's own "
         "sums to hit and to harm (blow.py). A fight plays them: who an area takes (combat/areas.py) and what an aimed one "
         "may reach (combat/aims.py), and the condition one leaves, with its roll and its end (combat/afflictions.py). Outside "
         "a fight a power finds, opens a lock and mends (finding.py). Foes have them too (combat/foe_powers.py, foe_casting.py, "
         "foe_warnings.py): a strong one is gathered a turn ahead and told, and can be scattered or stepped out of. Companions "
         "pick them on their path (party/member_powers.py) and use them by themselves or as told (combat/companion_powers.py, "
         "party/powers.py). A world's sources and kinds are kept beside its creatures (world.py). How a world has its powers: "
         "what one needs, takes and counts (things.py, paying.py), what it risks (risk.py, trail.py), who notices "
         "(noticed.py) and where it is forbidden (crime/forbidden.py, crime/licences.py), how it is found or taught "
         "(learning.py) and the bond that lends it (bond.py). Powers worked over hours (workings.py) and a place's own wards, "
         "which bar, see or hold until one gives way (wards.py, opening.py).",
         [A + "rules/powers/"], key_files=[A + "rules/powers/contract.py", A + "rules/powers/harm.py", A + "rules/powers/blow.py", A + "rules/powers/finding.py",
                                           A + "rules/combat/afflictions.py", A + "rules/combat/areas.py", A + "rules/combat/aims.py",
                                           A + "rules/combat/foe_powers.py", A + "rules/combat/companion_powers.py", A + "rules/party/member_powers.py",
                                           A + "rules/powers/learning.py", A + "rules/powers/noticed.py", A + "rules/powers/things.py",
                                           A + "rules/powers/workings.py", A + "rules/powers/wards.py", A + "rules/powers/opening.py"],
         invariants=["A world names its own powers and kinds of harm; the rules know only the shared list of kinds.",
                     "A power refused spends nothing.",
                     "A working broken off costs only its hours; a ward holds no person's secret, and is never the main story's only way.",
                     "A condition is landed, counted and ended in one place, and a boss is never stunned."],
         tests=["src/tests/unit/rpg/test_powers.py", "src/tests/unit/rpg/test_power_on_no_foe.py", "src/tests/unit/rpg/test_afflictions.py", "src/tests/unit/rpg/test_finding.py",
                "src/tests/unit/rpg/test_foe_powers.py", "src/tests/unit/rpg/test_companion_powers.py", "src/tests/unit/rpg/test_power_ways.py",
                "src/tests/unit/rpg/test_power_law.py", "src/tests/unit/rpg/test_power_politics.py",
                "src/tests/unit/rpg/test_power_learning.py", "src/tests/unit/rpg/test_power_worlds.py",
                "src/tests/unit/rpg/test_power_workings.py", "src/tests/unit/rpg/test_power_wards.py", "src/tests/unit/rpg/test_ward_checks.py"], docs=["docs/rpg/design/powers.md"]),
    node("economy", "Economy & trade", "rules",
         "Trade with the people here and the world's markets, prices and quotes, how well the roads bring trade to a town "
         "(access.py: its shops and life_stories/road.py both go by it), the two hours a keeper short of coin shuts sooner "
         "(early.py: routines.days_of loses them), currency, the economy's day, "
         "caravans and routes, hauling, livelihood, crafting, credit, property, laws over trade, the crime economy.",
         [A + "rules/economy/",
          A + "rules/currency.py",
          A + "rules/economy_figures.py",
          A + "rules/pricing.py"], key_files=[A + "rules/economy/trade.py", A + "rules/economy/markets.py", A + "rules/economy/world.py"],
         tests=["src/tests/unit/rpg/test_trade_rule.py", "src/tests/unit/rpg/test_world_economy.py",
                "src/tests/unit/rpg/test_early_closing.py", "src/tests/unit/rpg/test_plain_gear.py"],
         docs=["docs/rpg/design/economy.md", "docs/rpg/design/world-economy.md"]),
    node("travel", "Travel, rides & passage", "rules",
         "How anyone goes from place to place, over the travel graph (world/travel_graph.py). A route is taken by its ways "
         "(road, track, water, rail, air) and one formula gives an edge's minutes to the search, the cards, the journey and "
         "a line's legs alike (ways.py, which also says whether a road is open to whoever goes). Rides are known by role "
         "(mount, pack, wagon, vehicle), named by the world or by its era's kit (rides.py, eras.py); who rides, who drives "
         "and who walks (assignment.py); parking, fuel, repairs and hire are the ride mechanic (ride_acts.py). Hired passage: "
         "the lines with their stops, departures and fares (lines.py) and the hero's one open trip (passage.py). Permits for "
         "restricted roads (permits.py). The turn's side is session/turn: travel.py goes there on foot or by the party's own "
         "means, a leg at a time (travel_leg.py, travel_means.py, travel_search.py), and passage_ride.py takes a line.",
         [A + "rules/rides.py", A + "rules/ride_acts.py", A + "rules/ways.py", A + "rules/lines.py", A + "rules/passage.py",
          A + "rules/permits.py", A + "rules/assignment.py", A + "rules/eras.py"],
         key_files=[A + "rules/ways.py", A + "rules/rides.py", A + "rules/lines.py", A + "rules/passage.py",
                    A + "world/travel_graph.py", T + "travel.py", T + "travel_leg.py", T + "passage_ride.py"],
         invariants=["One formula for an edge's minutes: the card's estimate, the journey and a line's leg agree.",
                     "The rules know a ride and a line by role and figures, never by name; a running campaign reads its own "
                     "resolved definitions, never the kit.",
                     "At most one trip is open, and one rule (passage.stale) says when it is over."],
         tests=["src/tests/unit/rpg/test_travel_modes_graph.py", "src/tests/unit/rpg/test_travel_modes_means.py",
                "src/tests/unit/rpg/test_travel_modes_passage.py", "src/tests/unit/rpg/test_travel_modes_rides.py",
                "src/tests/unit/rpg/test_travel_modes_phase3.py", "src/tests/unit/rpg/test_turn_travel.py",
                "src/tests/rpg/playthrough/test_travel_modes.py"],
         docs=["docs/rpg/design/travel-modes.md"]),
    node("brokers", "Guilds & fixers", "rules",
         "Brokers of paid work: a world's guild, fixer or sheriff's office, one from its genre's kit where the world wrote "
         "none (world.py). Work is an opportunity with one identity (opportunities.py), listed on a board that fills and "
         "lapses over the days a turn crossed (board.py), or offered in person by whoever needs it done. The hero's requests "
         "(jobs.py), grades and renown (ladder.py), joining, leaving and rivals (members.py), what a member may do "
         "(perks.py), the workers on the floor (floor.py), the broker's cut and what a broke payer owes (money.py). In the "
         "consequences visits.py posts a first board and names keeper and workers, and outcomes.py, among the last, settles "
         "the jobs that ended. stories.py and words.py take the game master's stories and wordings as proposals.",
         [A + "rules/brokers/",
          A + "foundation/state/broker_record.py",
          A + "rules/broker_ladder.py",
          A + "rules/broker_perks.py",
          A + "rules/broker_world.py", A + "foundation/state/broker_book.py", A + "session/upgrades/brokers.py"],
         key_files=[A + "rules/brokers/opportunities.py", A + "rules/brokers/board.py", A + "rules/brokers/jobs.py",
                    A + "rules/brokers/money.py", A + "rules/brokers/outcomes.py", A + "rules/broker_ladder.py",
                    A + "foundation/state/broker_book.py"],
         invariants=["The first claim of an opportunity, by any route, closes every listing and offer of it.",
                     "What the client pays is what the hero keeps plus the broker's cut; the broker never pays a reward."],
         tests=["src/tests/unit/rpg/test_brokers.py"], docs=["docs/rpg/design/guilds-and-fixers.md"]),
    node("crime", "Crime & law", "rules",
         "Stealing, locks and strongboxes, trespass, setting a building on fire (arson.py), who notices, the law's record and reach, arrest, bribes, cells, "
         "bounties and hunters, wanted people, stolen goods, the law's tick. One context for every act (notice.Scene: "
         "the hero's where they stand, another's built by crime/scene.py at the act's own place and minute), the "
         "market chest (crime/chest.py), and other people's acts (crime/others.py, undertakings.md 7): a burglary's "
         "roll and haul, what those who saw it do, the box found robbed, the watch's one piece a day, a charge, the "
         "cells for their days or a run to a hideout and a place on the board, and bringing them in. They live in "
         "law.others (foundation/state/others_book.py), apart from the hero's record. A law with a judge hears a case "
         "(stealth-and-intrigue.md, section 13): bail and the day set, the four moves and the finding (court.py, "
         "court_moves.py, court_card.py), lies told there that come out (perjury.py), other people's hearings "
         "(others_court.py). The cells' other ways out, the one who helps and the chest of evidence are cells_ways.py; "
         "calling on the law's prisoners is visiting.py.",
         [A + "rules/crime/",
          A + "rules/whose_place.py", A + "foundation/state/others_book.py"],
         key_files=[A + "rules/crime/steal.py", A + "rules/crime/record.py", A + "rules/crime/watch.py", A + "rules/crime/tick.py",
                    A + "rules/crime/others.py", A + "rules/crime/scene.py", A + "rules/crime/court.py",
                    A + "rules/crime/cells_ways.py"],
         tests=["src/tests/unit/rpg/test_crime_law.py", "src/tests/unit/rpg/test_intrigue_cells.py",
                "src/tests/unit/rpg/test_intrigue_law.py"],
         docs=["docs/rpg/design/crime-and-law.md", "docs/rpg/design/stealth-and-intrigue.md"]),
    node("crafts", "Trades and making", "rules",
         "The hero's trades (professions.md): trades.py is practice, levels and the day's hours; recipes.py and "
         "materials.py what a thing is made of and what the pack has for it; making.py and apart.py the two works at a "
         "station; patterns.py and teachers.py who teaches what, for coin or as a favour; knowing.py what of the world "
         "the hero knows of and can still come by; asking.py the questions asked before anything is spent; writings.py a plan or manual read; "
         "parts.py a creature's parts as goods; special.py a material that leaves its mark on a piece; stands.py "
         "what the ground gives; acts.py every act by name. rules/economy/crafting.py is the turn's door to them, "
         "rules/interactions/improving.py a piece made a tier better, session/turn/crafts.py the readings and cards, "
         "edge/api/payloads/trades_view.py the page.",
         [A + "rules/crafts/", A + "foundation/state/crafts_book.py", A + "foundation/state/changes_crafts.py",
          A + "foundation/state/reduce_crafts.py", A + "rules/interactions/improving.py", A + "session/turn/crafts.py",
          A + "session/upgrades/trades.py", A + "edge/api/payloads/trades_view.py",
          A + "edge/api/feature_routes/rpg_trades_routes.py"],
         key_files=[A + "rules/crafts/acts.py", A + "rules/crafts/making.py", A + "rules/crafts/trades.py",
                    A + "rules/crafts/knowing.py", A + "foundation/state/crafts_book.py"],
         invariants=["Nothing is spent before every question of the work has been agreed to, and only a card agrees.",
                     "What the hero has never heard of is named by no line, no card and no row of the page.",
                     "Making never brings back more than went into it: apart gives less than the piece took.",
                     "At most three trades, ten hours of work and five points of practice a day.",
                     "What the ground gives is taken once: a stand comes back by the day, and is never read as fuller."],
         tests=["src/tests/unit/rpg/test_crafts_book.py", "src/tests/unit/rpg/test_crafts_making.py",
                "src/tests/unit/rpg/test_crafts_turn.py", "src/tests/unit/rpg/test_crafts_page.py",
                "src/tests/unit/rpg/test_crafts_stands.py", "src/tests/unit/rpg/test_crafts_authoring.py"],
         docs=["docs/rpg/design/professions.md"]),
    node("leisure", "Games and contests", "rules",
         "Games with people (leisure.md): rules/leisure.py is one sitting, for nothing or for coin: who sits down, the "
         "lead, the most that may be staked, regard and the stake given back. rules/contests.py is a festival's contest: "
         "entered until noon, the draw, the bracket, prizes, and who stands at the fair for it. crime/cheat.py is a sitting "
         "cheated at: a pocket's check, who notices, and crime's own answer. leisure_claims.py refuses a telling's win, "
         "sum or prize the turn doesn't have. session/turn/leisure.py is the readings and cards; games_view.py the person's "
         "menu, contest_view.py the contest in the Around you strip. A world's own games and its festivals' contests "
         "are authored (play_sections_leisure.py, checked in leisure_checks.py) or forged (world_forge_leisure.py).",
         [A + "rules/leisure.py", A + "rules/leisure_claims.py", A + "rules/contests.py",
          A + "foundation/state/leisure_book.py", A + "foundation/state/changes_leisure.py",
          A + "foundation/state/reduce_leisure.py", A + "session/turn/leisure.py", A + "edge/api/payloads/games_view.py",
          A + "edge/api/payloads/contest_view.py", A + "edge/api/feature_routes/rpg_games_routes.py",
          A + "genesis/worlds/play_sections_leisure.py", A + "genesis/worlds/leisure_checks.py",
          A + "genesis/forge/world_forge_leisure.py"],
         key_files=[A + "rules/leisure.py", A + "rules/contests.py", A + "rules/crime/cheat.py",
                    A + "foundation/state/leisure_book.py"],
         invariants=["Coin only moves, between the hero and the account the other side is paid from; nobody goes into debt.",
                     "The best player earns less at the table than at work, in every market.",
                     "The same day played again throws the same; a contest is decided once.",
                     "Who takes part is drawn from what is true now, and asks no one's whereabouts: whereabouts asks it.",
                     "What an opponent has left to lose is told only where a stake was refused for it."],
         tests=["src/tests/unit/rpg/test_leisure_games.py", "src/tests/unit/rpg/test_leisure_contests.py",
                "src/tests/unit/rpg/test_leisure_cheating.py", "src/tests/unit/rpg/test_leisure_forge.py",
                "src/tests/unit/rpg/test_leisure_worlds.py"],
         docs=["docs/rpg/design/leisure.md"]),
    node("intrigue", "Unseen, and as somebody else", "rules",
         "Who the hero is taken for, and what is done out of sight (stealth-and-intrigue.md). seen_as.py answers, for "
         "one person and one moment, whether they see the hero, a covered face or the one a look claims to be; "
         "reading.py settles it once a turn; as_seen.py writes what was seen on the right account, so a covered hero's "
         "deeds move no trust and no name of theirs. guise.py, claims.py, names.py, looks.py and marks.py are the looks, "
         "the false names and what gives them away; uncover.py what follows. gate.py and doors.py let a look through a "
         "door. hiding.py, following.py and overhearing.py are hiding, trailing and listening from there; kept.py what "
         "two people keep back. arrests.py and tie.py take whoever the law or the hero takes; debts.py and esteem.py "
         "say whose they are. captives*.py, freeing.py, free_ways.py and moves.py are those held: who took them, the "
         "price and the last day, the ways to free them, leading them home. quests.py reads the freed and guise "
         "conditions; view.py, captives_card.py and telling.py word it for the player.",
         [A + "rules/intrigue/", A + "foundation/state/intrigue_book.py", A + "foundation/state/captives_book.py",
          A + "session/upgrades/intrigue.py"],
         key_files=[A + "rules/intrigue/seen_as.py", A + "rules/intrigue/as_seen.py", A + "rules/intrigue/reading.py",
                    A + "rules/intrigue/gate.py", A + "rules/intrigue/hiding.py", A + "rules/intrigue/captives.py",
                    A + "foundation/state/intrigue_book.py"],
         invariants=["Who was taken in, who knows and who doubts never reaches the browser or a speaker's prompt.",
                     "Whom each person took the hero for is read once a turn, before the act, and every rule of the "
                     "turn asks that reading.",
                     "What a person didn't see the hero do moves neither their trust nor the hero's name; it is kept, "
                     "and counts once they learn who it was.",
                     "A campaign without the part reads as it did before: everybody sees the hero.",
                     "Nobody a world's author wrote as held is freed, moved or killed but by a rule that says so."],
         tests=["src/tests/unit/rpg/test_intrigue_reported.py", "src/tests/unit/rpg/test_intrigue_as_seen.py",
                "src/tests/unit/rpg/test_intrigue_names.py", "src/tests/unit/rpg/test_intrigue_speakers.py",
                "src/tests/unit/rpg/test_intrigue_captives.py", "src/tests/unit/rpg/test_intrigue_checks.py"],
         docs=["docs/rpg/design/stealth-and-intrigue.md"]),
    node("politics", "Politics", "rules",
         "Who holds power over a place (sovereign, law, market, customs, occupier) through the region > settlement > "
         "location chain, each policy's authority and revenue recipient, the watch rows the crime rules read, and "
         "policies laid over the economy's derived laws; the political kits as data, polities authored from a world's "
         "polity blocks (built at launch, their treasuries minted once) or founded in play, their checks, the "
         "polity card, and the political day at each midnight's close: legitimacy, the agenda and code-made "
         "proposals, sittings and votes, decisions in effect the next day; succession to vacant offices, challenges "
         "below 25 legitimacy, settlements' allegiance and secession, and the hero's petitions, favours, bribes and "
         "backing (the politics mechanic); relations, offers, vassalage and grants between polities, and "
         "corporations' boards, control and dividends; war without the hero's scenes: levies, marches, battles, "
         "sieges whose blockade closes the economy's routes, occupation, risings, captives and peace. Anathema "
         "(rules/politics/anathema.py, belief-and-culture.md 10.2): the faith issue brings excommunicate or pardon "
         "to a sitting (a devout bloc leans to act), the anathemas rows only politics writes, removal at a "
         "subject's death or fall, and the ruler's daily anathema cause; a polity block's creed and "
         "honours_sanctuary and a bloc's devout mark are kept. Schism (rules/politics/schism.py, 10.3): a "
         "theocratic or sect polity's challenge whose success founds a runtime creed built by code, a break-away "
         "polity keeping it and the record belief's resolver reads, all politics' state, in one batch. A question of "
         "who governs, an office, a sitting, shares or a war is answered from the state (rules/politics/told.py). Loyal "
         "people of an occupied place give the hero work against it: word, food and ambushes on the garrison, then a "
         "promise to fight in the rising, whose chance also grows with the weeks its sovereign pays "
         "(rules/politics/resistance.py).",
         [A + "rules/politics/",
          A + "foundation/state/authorities.py",
          A + "foundation/state/politics_book.py",
          A + "rules/political_kits.py"], key_files=[A + "rules/politics/authority.py", A + "rules/politics/effective.py", A + "foundation/state/politics_book.py",
                                             A + "rules/political_kits.py", A + "rules/politics/polities.py", A + "rules/politics/card.py",
                                             A + "rules/politics/day.py", A + "rules/politics/issues.py",
                                             A + "rules/politics/legitimacy.py", A + "rules/politics/sitting.py",
                                             A + "rules/politics/succession.py", A + "rules/politics/challenges.py",
                                             A + "rules/politics/allegiance.py", A + "rules/politics/acts.py",
                                             A + "rules/politics/relations.py", A + "rules/politics/corporate.py",
                                             A + "rules/politics/war.py", A + "rules/politics/resistance.py",
                                             A + "rules/politics/government.py", A + "rules/politics/matches.py",
                                             A + "rules/politics/tellings.py", A + "rules/politics/anathema.py",
                                             A + "rules/politics/schism.py", A + "rules/politics/told.py",
                                             A + "genesis/forge/world_forge_polities.py",
                                             A + "narration/game_master/telling_call.py"],
         invariants=["With no politics section, every reading equals today's: watch_rows returns the authored rows and "
                     "effective_model returns the stored profile itself.",
                     "An authored polity changes no law, market or customs reading of its world; only the sovereign "
                     "reading is new.",
                     "Runtime polities are capped (RUNTIME_POLITIES_MOST) and only they dissolve; the reducer refuses "
                     "the rest."],
         tests=["src/tests/unit/rpg/test_politics_authority.py", "src/tests/unit/rpg/test_politics_polities.py",
                "src/tests/rpg/worlds/test_world_polities.py", "src/tests/rpg/playthrough/test_politics_launch.py",
                "src/tests/unit/rpg/test_politics_day.py", "src/tests/unit/rpg/test_politics_influence.py",
                "src/tests/unit/rpg/test_politics_diplomacy.py", "src/tests/unit/rpg/test_politics_war.py",
                "src/tests/unit/rpg/test_politics_resistance.py", "src/tests/rpg/playthrough/test_resistance.py",
                "src/tests/unit/rpg/test_politics_government.py", "src/tests/unit/rpg/test_politics_forge.py",
                "src/tests/unit/rpg/test_politics_cards.py", "src/tests/unit/rpg/test_politics_tellings.py",
                "src/tests/unit/rpg/test_belief_schism.py",
                "web/src/features/rpg/RpgPoliticsCards.test.tsx", "web/src/features/rpg/RpgWorldPolitiesPanel.test.tsx"],
         docs=["docs/rpg/design/politics.md"]),
    node("family", "Family & kin", "rules",
         "Kin as data: ties between people (partners, parents, siblings, guardians) with stable ids, from a world's "
         "people, population's households and play; the tie graph, partner states, ages, bands and shields read in "
         "foundation/state/kinship.py (the reducer holds the one-partner invariant and refuses every change with harms "
         "against a child or a youth); current kin, their history and lineage (foundation/state/kin.py), which politics' "
         "kin eligibility reads; ties from romance's vows and endings in the consequence step; children's safety where "
         "the owners filter first (fold-ins, the narrator's claims, the hero's acts); authored kin checked. What kin "
         "do (rules/family/news.py): word passed once, news of a death drawn before its ties end and landing on a "
         "fixed day with grief and a seeded feud (an avenger met on the road, rules/family/feuds.py), estates to "
         "heirs. The kin mechanic (rules/family/acts.py: a wedding, a marriage's end, a home, a child asked for, "
         "adopted or fostered) and the household's day (rules/family/home.py: births on the due day, care's state "
         "machine, milestones, household expenses, a spouse's request, a home lost), run last among the day rules. "
         "The hero's own kin from the new game's choices (rules/family/hero_kin.py), one HeroKinMade at launch. "
         "Family scenes, closeness at home and gifts (rules/family/scenes.py), told to the narrator; carers, wages, "
         "strain and absence on the day; naming, apprenticeship, a blood price (a feud's private bounty is crime's). "
         "A match through politics' marriage move and the causes a marriage or a feud gives a relation "
         "(rules/politics/matches.py); the family card and its acts (rules/family/card.py). The world's people's own "
         "lives (rules/family/lives.py, living-world.md): a season's turn per settlement pairs, weds and starts "
         "terms and takes elders by age (PersonDied: the estate, then news from its own place and day, then the "
         "ties ended) under the World lives setting; world children born on the due day (PersonBorn) and named off "
         "the turn (lives_name folded as LivesNamed). Who of them has died, wed or had a child is the narrator's "
         "life_facts (rules/life_claims.py: facts, and claimed, the check that refuses an uncommitted one; a "
         "figure of speech, a hedge or a question claims nothing). Funerals (rules/family/funerals.py, "
         "belief-and-culture.md 11): one a death with kin news, a reading of place and day; attending is the kin "
         "act (FuneralAttended), remembered by each recipient as their news lands (FuneralRemembered). The "
         "family customs resolve field by field, the home culture's first (rules/belief/cultures.family_custom).",
         [A + "rules/family/",
          A + "foundation/state/kin.py",
          A + "rules/life_claims.py"], key_files=[A + "foundation/state/kinship.py", A + "foundation/state/family_book.py",
                                           A + "foundation/state/kin.py", A + "rules/family/outcomes.py",
                                           A + "rules/family/safety.py", A + "rules/family/ages.py",
                                           A + "rules/family/checks.py", A + "rules/family/news.py",
                                           A + "rules/family/acts.py", A + "rules/family/home.py",
                                           A + "rules/family/hero_kin.py", A + "rules/family/scenes.py",
                                           A + "rules/family/card.py",
                                           A + "rules/family/lives.py", A + "rules/life_claims.py",
                                           A + "rules/family/funerals.py", A + "session/upgrades/family.py"],
         invariants=["A person has at most one current partner (couple or wed), and none wed while a separated tie "
                     "stands; every reducer branch on PARTNER_WRITES holds it.",
                     "No change whose class says harms names a child or a youth: the reducer refuses it, whatever path "
                     "reached it.",
                     "A world's tie is never edited: a change in play is a family.tie_changes record by its id.",
                     "Wider kin are read, never stored; only lineage_of decides anything from ended ties."],
         tests=["src/tests/unit/rpg/test_family_kin.py", "src/tests/unit/rpg/test_family_home.py",
                "src/tests/unit/rpg/test_family_life.py", "src/tests/unit/rpg/test_family_lives.py",
                "src/tests/unit/rpg/test_mechanic_owners.py"],
         docs=["docs/rpg/design/family.md", "docs/rpg/design/living-world.md"]),
    node("chronicle", "Chronicle", "rules",
         "A record of what happened, kept outside the document (omnix_rpg_chronicle, migration 0229) and never read "
         "by a rule: a pure selector (rules/chronicle.py, its own owner) runs in run.py on a turn's whole applied list "
         "and the rows go to the repository's commit_turn, which inserts them after its conditional UPDATE with the "
         "revision's parent (record_revision into omnix_rpg_chronicle_lines; also on an out-of-turn save and on "
         "archiving). The rows that count are on the current revision's line of descent, one recursive query seeded "
         "with the current revision. witnessed is evidence (the hero's own deeds, a seen word on a turn whose "
         "presence was taken, a word heard there), never inference. A rewind or a restore is no event: its turn "
         "makes no rows. A row says what happened (telling.plain), a lie makes none, and an event and its own word are "
         "one row. Every reader takes stored rows through as_read: the journal's Chronicle (session/chronicle_view.py: "
         "the rows the hero knows, by season; all once the campaign ended) and the game master's digest "
         "(where an offence of the hero's no telling names them for has no doer); the line reads newest first by revision and ordinal both; export "
         "carries the current line only, in its exact reverse, and an import keeps the newest 2000.",
         [A + "rules/chronicle.py", A + "session/chronicle_view.py"],
         key_files=[A + "rules/chronicle.py", A + "session/chronicle_view.py",
                    A + "foundation/persistence/rpg_chronicle_repository.py", A + "migrations/0229_rpg_chronicle.sql",
                    "web/src/features/rpg/RpgChronicle.tsx"],
         invariants=["Every UPDATE omnix_rpg_campaigns that sets revision calls record_revision in the same function; "
                     "every INSERT INTO omnix_rpg_campaigns is one of four named roots.",
                     "A failed commit writes no rows; a submission already committed writes none again.",
                     "witnessed is set only from recorded evidence, never from where the hero ends the turn.",
                     "A rewind or a restore (RevisionRestored) makes no chronicle rows."],
         tests=["src/tests/unit/rpg/test_chronicle.py", "src/tests/persistence/test_rpg_chronicle_integration.py",
                "web/src/features/rpg/RpgChronicle.test.tsx"],
         docs=["docs/rpg/design/living-world.md"]),
    node("word", "News & reputation", "rules",
         "Word: one record for each thing that happened and is talked about, made by one maker (records.py) whoever "
         "calls it; each occasion it is told a transmission whose arrivals over open routes are worked out once and "
         "stored (travel.py: settlements, arrival_days, reach by weight, the law's and family's messengers); what a "
         "settlement tells of it by band, naming read in two passes (telling.py); the hero's deeds as word, the "
         "consequence step before the talk around the hero, every deed a word (a record where only the party saw "
         "it) with presence captured before the world's tick (deeds.py); the talk overhears word that has reached "
         "its settlement (ambient_talk reads rumours.news_here); family's news to kin on the messengers' days; politics' and war's news as word from its close, family's weddings and births in the deed step (world.py); reputation per "
         "settlement as a reading, lies exposed on the world's evidence, the willingness term and recognizes "
         "(reputation.py); the hero's claim, boast, denial, tales, carrying word and a crier (tales.py, the word "
         "mechanic); the tick's parts (day.py); word brought by travellers (brought.py, living-world.md section 3): a "
         "caravan's cargo taken at its departure and brought at its arrival in word's day before old word is dropped, "
         "a person a beat or the game master moves bringing word from the place before the move, a traveller on the "
         "road telling the hero (a hearing), a lost caravan's word due when it was. Rumours (rules/rumours.py) are a "
         "reader over it. The turn keeps every place's nearest settlement (nearest.py, held by TurnWorld) until a fold "
         "or the clock moves a road.",
         [A + "rules/word/",
          A + "foundation/state/word_book.py"],
         key_files=[A + "rules/word/records.py", A + "rules/word/travel.py", A + "rules/word/telling.py",
                    A + "rules/word/reputation.py", A + "rules/word/deeds.py", A + "rules/word/tales.py",
                    A + "rules/word/day.py", A + "rules/word/world.py", A + "rules/word/kit.py", A + "rules/word/brought.py",
                    A + "rules/word/nearest.py", A + "session/upgrades/word.py"],
         invariants=["One maker: every word is made through rules/word/records.py; a word never changes once made, "
                     "new tellings are transmissions.",
                     "A transmission's arrivals are worked out once, when it starts, and stored; nothing recomputes "
                     "them.",
                     "Reputation is a reading: it writes no trust, standing, renown or names list.",
                     "Model output never decides what happened, who heard or when; tellings are derived by code."],
         tests=["src/tests/unit/rpg/test_word.py", "src/tests/unit/rpg/test_beats_and_rumours.py",
                "src/tests/unit/rpg/test_word_brought.py"],
         docs=["docs/rpg/design/news-and-reputation.md"]),
    node("belief", "Belief & culture", "rules",
         "Belief and culture: a resolver over a world's creeds and cultures (world data, checked at import: "
         "world.py), not a new owner. Who believes and how firmly is derived, never stored (creeds.py: a minor "
         "follows their guardian, else a parent, the hero first; an adult authored, else their parent's creed, the "
         "hero's at the child's coming of age; else a seeded roll over their first home's shares; then the schism "
         "records; lineage bounded at four generations); a person's own culture is their first home's, a place's "
         "local culture governs what happens there (cultures.py); what a card and dialogue are told (telling.py). "
         "Judging: a committed act breaks a taboo in taboos.py (a consequence step between crime's and witnessing; "
         "one TabooBroken an act, every violation by holder, the everyday ones once a day); judging.py moves each "
         "witness not of the party once a turn by the strongest of what people's memory says they saw (profaned, "
         "saw_deed), by devotion's column; party judges members (a creed's tenets in their leanings, a profaned "
         "deed); word carries profaned and renounced; standing.py reads the hero's standing with a creed and a "
         "culture where asked and gives willingness its terms, nothing stored; days.py reads the calendar's "
         "observance days, rest days and festivals and what they do (observant believers at their creed's place "
         "within its hours, read by routines' whereabouts; believers' stalls shut on a no-work day, read by trade; a "
         "festival's one demand term in the economy's day; a gathering's crowd for crime's steal; the day's name for "
         "small talk and the narrator); a lodging's guest-right makes harm_host a taboo; family's customs, naming and "
         "funerals read the home culture (rules/family/funerals.py). law.py says where sacred law holds (crime marks the "
         "act's own offence sacred: severity +1, the fine times 3/2) and where sanctuary does (the rite takes it; "
         "crime's arrest, hunters, wayside bands and avengers wait outside while it holds). The hero's acts of faith are the rite mechanic (acts.py: prayer, offering, service, "
         "initiation, renouncing, confession and the penance it asks, pilgrimage; refused with a reason and no time "
         "spent); course.py (a consequence step after judging) ends a pilgrimage on arrival, settles a fast from "
         "survival's by mark and the midnight's DayBegan, and ends sanctuary; day.py (inside the world tick's segment "
         "loop after the law's step, and at each midnight) lapses penances and pilgrimages, ends sanctuary at its "
         "term and keeps the section bounded. It owns only the hero's creed and its history, rites, pilgrimage, penance, forgiveness, sanctuary and the "
         "day's taboos broken (the belief section, foundation/state/belief_book.py). A world's creeds and cultures are "
         "its play section ``belief``, checked at release; the World Forge writes them from its cultures and "
         "\"Creeds and Beliefs\" stages (genesis/forge/world_forge_belief.py).",
         [A + "rules/belief/",
          A + "foundation/state/belief_record.py"],
         key_files=[A + "rules/belief/world.py", A + "rules/belief/creeds.py", A + "rules/belief/cultures.py",
                    A + "foundation/state/belief_record.py", A + "rules/belief/telling.py", A + "rules/belief/taboos.py",
                    A + "rules/belief/judging.py", A + "rules/belief/standing.py", A + "rules/belief/acts.py",
                    A + "rules/belief/course.py", A + "rules/belief/day.py", A + "rules/belief/days.py",
                    A + "rules/belief/law.py",
                    A + "foundation/state/belief_book.py"],
         invariants=["Nothing about the world's people's belief is stored: creed and devotion are derived from the "
                     "seed, the person, kinship (ended ties included), the hero's creed history, schism records and "
                     "the world's shares.",
                     "No god acts by any rule; the model never decides whether a deed offends or a rite was kept.",
                     "No minor is the actor of a rite, penance, pilgrimage or sanctuary (refused by the reducer).",
                     "One witness list: belief and party read people's memory's profaned and saw_deed notes; each "
                     "person is moved once a turn for what they saw, never for what they only heard; Light moves "
                     "nobody.",
                     "Every collection the belief section keeps is bounded; no bound forgets something in force."],
         tests=["src/tests/unit/rpg/test_belief_who.py", "src/tests/unit/rpg/test_belief_judging.py",
                "src/tests/unit/rpg/test_belief_rites.py", "src/tests/unit/rpg/test_belief_customs.py",
                "src/tests/unit/rpg/test_belief_law.py", "src/tests/unit/rpg/test_belief_forge.py",
                "src/tests/rpg/worlds/test_world_belief.py"],
         docs=["docs/rpg/design/belief-and-culture.md"]),
    node("people_rules", "People & dialogue", "rules",
         "The dialogue plan and what a person will do for the hero (disposition, profiles, asks, offers, replies, "
         "threats, names), what people remember, the secrets filter, rumours, towns peopled on arrival, people's "
         "routines through the day, who is here in the order that matters to the hero (here_order.py: the panel's rows "
         "and the five a scene names), and the talk within the hero's earshot (ambient_talk: two people's conversation "
         "planned by code, the last consequence step; what the hero overhears is heard in the turn; its lines are "
         "written after it by narration/talk_lines.py, checked speaker by speaker, shown by session/around_you.py).",
         [A + "rules/dialogue/", A + "rules/people_memory.py", A + "rules/secrets.py", A + "rules/rumours.py",
          A + "rules/population.py", A + "rules/routines.py", A + "rules/here_order.py", A + "rules/ambient_talk.py",
          A + "rules/ambient_talk_topics.py"],
         key_files=[A + "rules/dialogue/plan.py", A + "rules/dialogue/disposition.py", A + "rules/secrets.py", A + "rules/routines.py",
                    A + "rules/ambient_talk.py"],
         invariants=["secrets.py is the one filter between a world's secrets and anything shown or sent to a model.",
                     "A conversation the hero overhears is planned by code and committed in the turn: its speakers, its "
                     "topic, what each may say and what the hero learns; the model only phrases it afterwards "
                     "(ambient-talk.md)."],
         tests=["src/tests/unit/rpg/test_dialogue_plan.py", "src/tests/unit/rpg/test_dialogue_matters.py", "src/tests/unit/rpg/test_secrets.py", "src/tests/unit/rpg/test_routines.py",
                "src/tests/unit/rpg/test_ambient_talk.py"],
         docs=["docs/rpg/design/dialogue.md", "docs/rpg/design/real-people.md", "docs/rpg/design/routines.md",
               "docs/rpg/design/ambient-talk.md", "docs/rpg/design/memory.md"]),
    node("occupation", "Work & days", "rules",
         "What people do for a living (undertakings.md, section 3): one reading of someone's work, work_of (what, "
         "where, which hours, whom for, with whom), read from a routine step's kind (work, home, leisure, duty) and a "
         "routine's job.for, a broker's floor and the place someone trades from; a day with no marks has its work "
         "guessed, and a guess is only for planning around (never a workmate or an employer). role_of is the one answer "
         "to what someone's work is: a new job's name from a closed list, else the world's role, which is never "
         "written to; the rules that ask about work (lenders, fences, keepers, givers of work, prompts) read it, those "
         "that ask who someone is keep role. Free hours are the waking hours left once work is out. Only a change of "
         "work is stored: the jobs part, one row a person, written by WorkChanged alone (foundation/state/jobs_book.py); "
         "routines.days_of lays it over the world's days (the old work's steps out, the new hours in at the new place, "
         "sleep kept, empty hours at home) before the broker's floor, and whereabouts, crime's notice and places and "
         "the party read days_of. Made people keep their marks and sleep (population.marked_day).",
         [A + "rules/occupation.py", A + "foundation/state/jobs_book.py", A + "session/upgrades/undertakings.py"],
         key_files=[A + "rules/occupation.py", A + "foundation/state/jobs_book.py", A + "rules/routines.py"],
         invariants=["One reading of someone's work: work_of; one answer to what their work is: role_of. The world's "
                     "role is never written to.",
                     "A guessed day is only for planning around: it never makes anyone a workmate, an employer or a "
                     "place short of hands.",
                     "jobs is written by WorkChanged alone; where someone is stays routines.whereabouts' to say, "
                     "through days_of."],
         tests=["src/tests/unit/rpg/test_occupation.py"],
         docs=["docs/rpg/design/undertakings.md", "docs/rpg/design/npc-lives.md"]),
    node("undertakings", "What people are up to", "rules",
         "The world's people's own doings (undertakings.md): troubles (who owes whom, who is short, who wants out of "
         "their work; ordinary life gives one a week at most, time settles them), a bent for people nobody has met "
         "(seeded, stored nowhere until it decides something, then kept and read by profile_of), the choice at each "
         "day's turn-over (an open trouble a kind can answer, weighed by character and means, under the setting's cap), "
         "steps planned in someone's free hours and held as reservations whereabouts reads below the hero's scene, "
         "meeting places within reach, an undertaking's pot in the coin book, and venture: a stall of one's own that "
         "the market's day runs (rules/economy/ventures.py), and burgle: a box in reach, a partner met, the place "
         "looked over, a tool bought, and a night window (rules/undertakings/window.py) the world tick settles at its "
         "minute, put off once when the hero stands there or a member is away. A plan that was stopped gives back what "
         "its pot holds and ends with the day (rules/undertakings/ending.py). Who knows whom (rules/acquaintance.py). "
         "How the hero finds out (rules/undertakings/finding.py): six facts kept apart in undertakings.known, a topic "
         "of ambient talk heard out of doors too (lowered voices for a careful lawless pair), listening closer as a "
         "turn of its own mechanic, signs from steps the hero was there for, chatter's cue, and the Journal's card "
         "(rules/undertakings/card.py). Taking part (rules/undertakings/moves.py): the moves of section 9 by the card's "
         "buttons or typed words read into the same scene choices (family undertaking), the hero's part kept with what "
         "they did, being told by a trusted member just spoken with; the window reads a warning, the watch told where "
         "and when, a tool spoiled, a box robbed first. What members hold against the hero (rules/undertakings/"
         "doubts.py): doubts with a reason, passed on when members meet, acted on a step a day, the sign first. The "
         "day itself (rules/undertakings/played.py): a window with the hero in it, or lying in wait, opens and is "
         "played (the act at the hero's turn, else the end); in it and away, they wait for the hero to the end; the "
         "hero's share or the whole bag; expected_at, what the hero believes is on, stops a wait, a sleep and time "
         "away. accomplice (rules/undertakings/accomplice.py): the hero's own offence for helping, knowing what it "
         "was for, cleared by telling the watch first. revenge (rules/undertakings/kinds/revenge.py): a wrong against "
         "the hero answered by blackening their name, only after word that they have been asking about the hero. "
         "Ordinary life's kinds (kinds/talk.py, a talk both keep and a decision): raise_coin, employment (a hand's "
         "work by WorkChanged), collect (another's debt naming them), learn (a teaching tie), help (a friend's need) "
         "and make_peace (a go-between). Finding out: search (kin far away miss one in the cells; who saw them taken "
         "and the watch are asked) and investigate (a wrong with no known doer; whom the watch would ask; a named "
         "doer is known and the pieces go to the case, crime.others.pieces). More crime: sabotage (burgle's steps and "
         "window against a wronger's place, commit(kind='sabotage'), nothing taken) and blackmail (a talk with a doer "
         "they saw and kept quiet about: paid, refused, or reported as a threat). Lives that change (lives-that-change.md): "
         "courtship (two talks for a pair World lives chose; warmer or hurt, cold kin mind); organize (three with one grievance press "
         "their polity: OthersPetitioned); relocate (a move to kin or a friend elsewhere: HomeMoved in the homes part, "
         "rules/homes.py, read by person_settlement, routines and the market's households). rob (a caravan on a road "
         "through their region: CaravanRobbed) and fence (goods a theft carried off, sold at a third to the town's "
         "richest stall; people's goods in homes, crime.others' haul) and smuggle (goods carried past a customs post "
         "into another region and sold at full price, or seized). "
         "The report leaves all of it out but what the hero learned and their part (view.reported).",
         [A + "rules/undertakings/",
          A + "rules/undertaking_figures.py", A + "rules/meeting_places.py", A + "rules/acquaintance.py", A + "rules/economy/ventures.py", A + "rules/homes.py",
          A + "foundation/state/undertakings_book.py", A + "foundation/state/homes_book.py"],
         key_files=[A + "rules/undertakings/choose.py", A + "rules/undertakings/steps.py", A + "rules/undertakings/finding.py",
                    A + "rules/undertakings/moves.py", A + "rules/undertakings/doubts.py",
                    A + "rules/undertakings/played.py", A + "rules/undertakings/accomplice.py",
                    A + "rules/undertakings/kinds/revenge.py", A + "rules/undertakings/kinds/talk.py",
                    A + "rules/undertakings/kinds/venture.py", A + "rules/economy/ventures.py",
                    A + "foundation/state/undertakings_book.py", A + "rules/undertakings/view.py"],
         invariants=["No one becomes a criminal from nothing, and nobody on section 4's list is ever picked.",
                     "Nothing is made or lost: a pot's coin moves by transfers, and an undertaking ends only with its "
                     "pot empty.",
                     "A reservation shows an innocent activity; every change of this plan is left out of a turn's "
                     "report, and the world's time is reported once.",
                     "Anything that lands on the hero comes after a sign and a turn: a member acts a step a day at "
                     "most, past the step before (the book refuses anything else); revenge waits for its word to "
                     "reach the hero on an earlier day.",
                     "What the hero believes is on is read from the facts they know, never from the real window."],
         tests=["src/tests/unit/rpg/test_undertakings.py", "src/tests/unit/rpg/test_undertakings_day.py",
                "src/tests/unit/rpg/test_undertakings_finding_out.py",
                "src/tests/unit/rpg/test_undertakings_more_crime.py",
                "src/tests/unit/rpg/test_undertakings_courtship.py",
                "src/tests/unit/rpg/test_undertakings_organize.py",
                "src/tests/unit/rpg/test_undertakings_rob.py",
                "src/tests/unit/rpg/test_undertakings_relocate.py",
                "src/tests/unit/rpg/test_undertakings_goods.py",
                "src/tests/unit/rpg/test_lives_review_goods.py"],
         docs=["docs/rpg/design/undertakings.md", "docs/rpg/design/lives-that-change.md"]),
    node("life_stories", "One person's life, followed", "rules",
         "The rules somebody's life needs to be a story (life-stories.md). A settled life (rules/undertakings/"
         "settled_life.py): whoever has a seat, or a part in a story thread that isn't over, may owe, be short, quarrel "
         "or miss someone and answer it by six ordinary plans, and nothing else; their wish waits, with its days kept. "
         "Who may move whom (moves.py): one function, asked where each kind of move is written, and a game master's "
         "move that ends after seven days, its place lent. What is still needed of a sum (rules/undertakings/need.py) "
         "and coin given or lent for a trouble (giving.py), each leaving its own record. Causes (causes.py): a change "
         "says what brought it about. The road (road.py): a choked one leaves a keeper short of coin, and seven open "
         "days in a row end that trouble. The hero between two at odds (rules/undertakings/peace.py, its moves "
         "peacing.py): speak for one, name an hour and be there for one seeded roll, take a side, or pass on what one "
         "said; kept by the pair (PeaceMoved). What an ended trouble leaves (rules/undertakings/leaves.py): by how it ended, a "
         "debt to whoever helped, a sum short, or a quarrel. A person spoken with tells the hero their own trouble and "
         "later that it is over (rules/undertakings/confiding.py). The story's own record (record.kept_after, called at the end of every turn through turns.kept): what a "
         "turn changed as events (events.py), what each means for the one thing the story is about, which is what lets "
         "it belong (bearing.py, ties.py), whether the hero knows of each "
         "(learning.py) and what they did in it (part.py), what one opens on (opening.py) with a picture of how things "
         "stood (picture.py), when a chapter comes (chapters.py) and the four questions a last one answers "
         "(closing.py), within the limits of foundation/state/life_stories_book.py. Follow and Stop, and the setting "
         "(turns.py). A chapter's words are the model's (narration/game_master/life_story_call.py, a job after the turn), "
         "from a brief of what the hero knows (brief.py), held against it before they are kept (telling.py); code's plain "
         "words (plain.py) tell it only where no model can be reached. The card in the Quests tab (card.py).",
         [A + "rules/life_stories/",
          A + "foundation/state/causes_book.py",
          A + "rules/story_moves.py", A + "foundation/state/life_stories_book.py"],
         key_files=[A + "rules/story_moves.py", A + "rules/life_stories/road.py", A + "foundation/state/causes_book.py",
                    A + "rules/undertakings/settled_life.py", A + "rules/undertakings/need.py",
                    A + "rules/undertakings/giving.py", A + "rules/undertakings/leaves.py",
                    A + "rules/undertakings/confiding.py", A + "rules/undertakings/peace.py",
                    A + "rules/undertakings/peacing.py", A + "rules/life_stories/record.py",
                    A + "rules/life_stories/bearing.py", A + "rules/life_stories/closing.py",
                    A + "rules/life_stories/turns.py", A + "rules/life_stories/telling.py",
                    A + "rules/life_stories/brief.py", A + "rules/life_stories/card.py",
                    "web/src/features/rpg/RpgLifeStoryCards.tsx"],
         invariants=["Every rule that asks whether somebody with a settled life may do a thing asks settled_life, and "
                     "every rule that would move a person asks moves.",
                     "The hero never gives or lends more for a trouble than is still needed that day.",
                     "A cause is named only by the change that knows it; none is guessed later.",
                     "A chapter tells only what the hero has learned, and what they learned or did is never dropped "
                     "before it is told.",
                     "A chapter gives the hero no credit and no blame its brief doesn't, and a refused one is asked for "
                     "again, never replaced by code's words while a model answers."],
         tests=["src/tests/unit/rpg/test_settled_life.py", "src/tests/unit/rpg/test_life_stories_telling.py", "src/tests/unit/rpg/test_life_stories_moves.py",
                "src/tests/unit/rpg/test_life_stories_need.py", "src/tests/unit/rpg/test_life_stories_road.py",
                "src/tests/unit/rpg/test_life_stories_record.py", "src/tests/unit/rpg/test_life_stories_turns.py",
                "src/tests/unit/rpg/test_life_stories_card.py", "src/tests/unit/rpg/test_lives_ways.py",
                "src/tests/unit/rpg/test_life_stories_upgrade.py", "src/tests/unit/rpg/test_life_stories_pace.py", "src/tests/unit/rpg/test_confiding.py",
                "src/tests/unit/rpg/test_life_stories_wishes.py", "src/tests/unit/rpg/test_life_stories_peace.py",
                "src/tests/unit/rpg/test_undertakings_peace.py",
                "src/tests/rpg/playthrough/test_lives_first_act.py"],
         docs=["docs/rpg/design/life-stories.md", "docs/rpg/design/life-stories-next.md"]),
    node("social_life", "People with each other", "rules",
         "The world's people's lives with each other (social-life.md). Ties (rules/social/ties.py): how two know each "
         "other (household, neighbours by a seeded block of homes, workmates, one creed's services, and kept words: "
         "teaching, business, outside the law) and each side's warmth, -3 to 3, starting mild from the seed and the "
         "bent or where the author wrote it; a row in social.ties only once something moved it, at most a step a week "
         "a side, fading back after sixty days; caps of 8 a person and 200 in all, a quarrel taking the mildest row's "
         "place. Talk is told their manner as anyone could see it, never why (chatter.to_each_other), and a tie makes "
         "a name in acquaintance.knows. Meetings (rules/social/meetings.py): each active settlement's day gets one for "
         "every five named adults (one away from the hero, twenty in the world), a drink, a meal, a call, an errand or "
         "company, in both people's free hours at an open place within reach; held in social.today, read by "
         "routines.whereabouts below a step and a service. Together (rules/social/together.py): half an hour awake at "
         "one close place, or in the open with a reason; chance encounters drawn, not searched for; what came of it "
         "one seeded roll (chat, got on, helped, argued, made up), a quarrel trouble at -2. The day's part "
         "(rules/social/day.py) runs on both sides of undertakings': what came of the day that ends first, the new "
         "day's meetings last. Telling (rules/social/telling.py): private things (a trouble, a step seen, a quarrel, "
         "what someone was told) pass one at a meeting, weakening from saw to told to they say, never to a stranger "
         "but by the candid, never about a child, kin or a close friend, as a trouble's shares allow; kept six a "
         "person for thirty days or until settled; the watch is led along them, hearsay never evidence.",
         [A + "rules/social/", A + "foundation/state/social_book.py"],
         key_files=[A + "rules/social/ties.py", A + "rules/social/meetings.py", A + "rules/social/together.py",
                    A + "rules/social/telling.py", A + "rules/social/day.py", A + "foundation/state/social_book.py"],
         invariants=["How people feel about each other is never worked out from how they feel about the hero, and "
                     "the start is the bent's, never the written profile's.",
                     "A tie is written only when something moved it; nothing here is in a turn's report.",
                     "The writer is told a pair's manner, never its cause.",
                     "A private thing is known only to someone who was with someone who knew it; an author's "
                     "knowledge and secrets and the hero's confidences are never passed on."],
         tests=["src/tests/unit/rpg/test_social_ties.py", "src/tests/unit/rpg/test_social_meetings.py",
                "src/tests/unit/rpg/test_social_telling.py", "src/tests/unit/rpg/test_social_what_shows.py"],
         docs=["docs/rpg/design/social-life.md"]),
    node("aspirations", "What people want from life", "rules",
         "What the world's people want from life (npc-lives.md). Where one comes from (rules/aspirations/nature.py): "
         "their row, else an author's mark on a goal (aspires, none included), else nothing for an author's person "
         "with unmarked goals (Q-711), else their nature by the seed: four adults in ten, by weights among the kinds "
         "open to them; never anyone undertakings never picks. What it is of is settled when the row is written. "
         "Trades (rules/aspirations/trades.py): a closed list tied to the market's goods; what someone can do from "
         "their row, the author's trades, a made person's job words, shopkeeping and the own craft of whoever trades "
         "from a place; a level not given drawn by the seed. What the hero sees (rules/aspirations/view.py): code "
         "decides whether they tell (shares, trust 20, candour 4), goals_told keeps a marked goal from every reader "
         "until told, a profile's wants waits with it, and code's now line says a job taken since. Only "
         "AspirationLearned leaves the server; a made town, a profile and an extension go by ids. Getting there "
         "(rules/aspirations/kinds.py, lessons.py, day.py): someone with no trouble to answer may begin an "
         "undertaking for the next thing still missing (undertakings.choose owns the begin), at most once in 120 days a "
         "person and 300 a town; the only one doing a needed work stays. A lesson holds teacher and pupil at its hour "
         "(rules/routines.py); lessons_day counts a day both kept, thirty make them able, ninety with none end it. "
         "lives_day reaches, ends or resumes rows; settle_day hands a failed way to after_undertaking. Changing "
         "direction (rules/aspirations/turns.py): two ways failed in 180 days, or none left, set it aside or take a "
         "neighbour; the hero seen spoiling it is a wronged trouble; out of the cells, a death in the family, a "
         "falling-out with the one they work for or a quarrel ended unmended may turn them, one in three; a teacher at "
         "odds with their master costs a step of the master's tie; the hero's word (dialogue topics urge_aspiration, "
         "dissuade_aspiration) is decided by code, once a season. Coming back (rules/aspirations/back.py, read once a turn "
         "by session/turn/run.py): a settlement left is SettlementLeft; back after 14 days, up to three visible "
         "changes among people met by then are ChangesSeen and the hero's lines; the person's lore entry carries "
         "since_you_met. Later aspirations (step 5): be_forgiven, from a new wrong by a warm one, is carried by "
         "make_peace as amends, which forgives the wrong; mastery is lessons from a master, 60 more days. The steps of "
         "a wish (life-stories-next.md, section 3; wish_steps.py): found nobody, refused, agreed, halfway, broken off, "
         "held up, each kept on it with its number and day. Looking further (further.py, once a day): thirty days with "
         "nobody in town, and whoever would say yes within two hours on foot is asked and answers three days later; "
         "arranged.py makes the lessons, travel.py the way to them. A trouble they could answer comes first "
         "(rules/undertakings/waiting.py). What the hero can do for a wish they know of: name somebody, or ask them for "
         "its person (rules/undertakings/wishing.py, offered by beside.py); its person tells how it goes on "
         "(rules/undertakings/confiding_wish.py).",
         [A + "rules/aspirations/", A + "foundation/state/aspirations_book.py"],
         key_files=[A + "rules/aspirations/nature.py", A + "rules/aspirations/trades.py",
                    A + "rules/aspirations/view.py", A + "foundation/state/aspirations_book.py",
                    A + "rules/aspirations/kinds.py", A + "rules/aspirations/lessons.py",
                    A + "rules/aspirations/day.py", A + "rules/aspirations/turns.py",
                    A + "rules/aspirations/back.py", A + "rules/aspirations/further.py",
                    A + "rules/aspirations/travel.py", A + "rules/aspirations/wish_steps.py",
                    A + "rules/undertakings/wishing.py", A + "rules/undertakings/confiding_wish.py"],
         invariants=["Nearer only by what happened: no percentage, and nothing earned is held back.",
                     "A marked goal reaches no prompt, topic or memory until the hero knows of it.",
                     "Nobody undertakings never picks has an aspiration."],
         tests=["src/tests/unit/rpg/test_aspirations_wanting.py",
                "src/tests/unit/rpg/test_aspirations_getting_there.py",
                "src/tests/unit/rpg/test_aspirations_changing.py",
                "src/tests/unit/rpg/test_aspirations_back.py",
                "src/tests/unit/rpg/test_aspirations_later.py", "src/tests/unit/rpg/test_aspirations_further.py",
                "src/tests/unit/rpg/test_wishes_beside.py"],
         docs=["docs/rpg/design/npc-lives.md", "docs/rpg/design/life-stories-next.md"]),
    node("health", "Wounds, illness & care", "rules",
         "What hurts and sickens the hero, the companions and the world's people, and what helps "
         "(disease-and-medicine.md). An illness is a course (rules/health/course.py): every minute it will have, caught, "
         "shows, perhaps grave, recovers, ends, is settled by the seed when it is caught, and its stage is read from the "
         "clock; six kinds (kits.py), which a world words and tunes within bounds. The day's segments (day.py) run in "
         "the world tick: courses end into immunity, an undressed wound makes its one roll for infection, limbs mend by "
         "how they were set, a grave illness told of twelve hours before may kill, one roll a day. A wait or a journey "
         "that a grave stage begins inside is played again only up to it (session/turn/health_told.py); the turn's last step "
         "tells it in fixed words. Care (treat.py) is one act, treat: dress, set, nurse, dose or look over, by the "
         "hero's hands and supplies or by a healer (healers.py) at their fee. Gravely ill (session/turn/bed.py), "
         "what exerts is refused, but the way to a healer or a bed stays open. An outbreak (outbreaks.py) is a record: its "
         "days, severity and target of cases; each day it draws them from the settlement's people, exposes the "
         "party once a day, and may be carried on by an arrival or a caravan; those laid up stay home and off work "
         "(sick.py). A council that keeps a town's law may shut its gates (rules/crime/quarantine.py).",
         [A + "rules/health/",
          A + "rules/illness_kits.py", A + "foundation/state/health_book.py", A + "session/upgrades/health.py",
          T + "bed.py", T + "health_told.py", A + "rules/crime/quarantine.py", A + "narration/chatter_sickness.py",
          A + "edge/api/payloads/health_view.py"],
         key_files=[A + "rules/health/course.py", A + "rules/health/day.py", A + "rules/health/treat.py",
                    A + "rules/health/outbreaks.py", A + "rules/illness_kits.py", T + "bed.py",
                    A + "rules/crime/quarantine.py"],
         invariants=["A time split anywhere comes to the same: every roll is seeded by the person, the illness and its day.",
                     "Nobody dies of an illness the player wasn't told was grave at least twelve hours before.",
                     "An illness that hasn't come out is told to nobody: not on a card, in a price, a prompt or the "
                     "player's view.",
                     "With sickness off nobody falls ill anew, and what is under way ends without killing."],
         tests=["src/tests/unit/rpg/test_health_course.py", "src/tests/unit/rpg/test_health_treat.py",
                "src/tests/unit/rpg/test_health_abed.py", "src/tests/unit/rpg/test_health_outbreaks.py",
                "src/tests/unit/rpg/test_health_quarantine.py", "src/tests/unit/rpg/test_health_gates.py",
                "src/tests/unit/rpg/test_chatter_sickness.py", "src/tests/rpg/playthrough/test_health.py"],
         docs=["docs/rpg/design/disease-and-medicine.md"]),
    node("places", "Buildings and works", "rules",
         "How each building stands and what follows (building-and-places.md). condition.py is the one reader: a place "
         "has a row only while it is not sound, and goes sound, damaged, shut, ruined; trade, beds, people's days, "
         "lessons, laws and maps all ask it. known.py keeps what the hero knows of it, seen or heard, which is all "
         "that the map, the screen and the narrator's checks read (claims.py, telling.py, talk.py). outcomes.py lets "
         "an author's fact break or mend a place, aftermath.py moves out whoever is in a place that falls, and "
         "authored.py checks an author's section place_works (plots, public works, ruins, names). At each midnight "
         "works.py's places_day runs after the economy's day: causes.py lets fire, a storming and a siege harm "
         "buildings (spared.py holds some back), and each week whose task a repair is, is opened as a work with its own "
         "account in the coin book (economy/works.py its sums, economy/works_day.py its day, state/works_book.py its "
         "steps). works_told.py puts a work into words. dealings.py is the hero's own hand in it (mechanic build, and "
         "work for the hours): session/turn/building.py makes the turn and the cards of it. orders.py is a building ordered "
         "on a plot (plots.py says which are free, session/turn/plots.py finds the free lots on the town's map) or "
         "ordered down (clearing.py); raising.py makes the place it becomes, midnight.py puts it up or takes it down, "
         "and world/map_raised.py draws it after the world's own places, so that nothing else moves. standing.py says "
         "which public works a settlement has and lays them over the economy's model; public_works.py says what a council "
         "can bear and raises (politics/works_matter.py is its vote), gifts.py is one the hero gives. "
         "economy/growth.py counts how each settlement's season went and lets its households grow or shrink, laid over the "
         "economy's model with economy/households.py's figures.",
         [A + "rules/places/",
          A + "foundation/state/place_condition.py", A + "foundation/state/places_book.py", A + "foundation/state/works_book.py",
          A + "rules/economy/works.py", A + "rules/economy/works_day.py", A + "rules/economy/obligations_day.py",
          A + "rules/economy/growth.py",
          A + "session/turn/building.py", A + "session/turn/plots.py", A + "world/map_raised.py",
          "scripts/rpg_places_sim.py",
          A + "world/map_condition.py", A + "edge/api/payloads/places_view.py"],
         key_files=[A + "rules/places/condition.py", A + "rules/places/known.py", A + "rules/places/authored.py",
                    A + "rules/places/aftermath.py", A + "rules/places/works.py", A + "rules/places/causes.py",
                    A + "rules/places/dealings.py", A + "rules/places/orders.py", A + "rules/places/raising.py",
                    A + "rules/economy/standing.py", A + "rules/places/public_works.py", A + "rules/politics/works_matter.py",
                    A + "rules/economy/works.py", A + "rules/economy/works_day.py", A + "foundation/state/places_book.py",
                    A + "world/map_condition.py"],
         invariants=["A place with no row is sound; a settlement itself, a gate and a road's end never have one.",
                     "What the hero does not know is not on a map, a card, a prompt that speaks for them, or a turn's "
                     "report.",
                     "A place that shuts or falls while the hero is in it puts them, and whoever is with them, out on "
                     "the open ground.",
                     "A work's coin is in the coin book: what goes in or out of its account is conserved.",
                     "n days in one turn mend and break exactly what the same days one by one do.",
                     "A building raised in play moves nothing else on any map."],
         tests=["src/tests/unit/rpg/test_places_condition.py", "src/tests/unit/rpg/test_places_authored.py",
                "src/tests/unit/rpg/test_places_map.py", "src/tests/unit/rpg/test_places_telling.py",
                "src/tests/unit/rpg/test_building_works.py", "src/tests/unit/rpg/test_building_causes.py",
                "src/tests/unit/rpg/test_building_told.py", "src/tests/unit/rpg/test_building_dealings.py",
                "src/tests/unit/rpg/test_building_orders.py", "src/tests/unit/rpg/test_building_map.py",
                "src/tests/unit/rpg/test_building_turn.py", "src/tests/unit/rpg/test_public_works.py", "src/tests/unit/rpg/test_growth.py",
                "src/tests/persistence/test_rpg_world_place_works_integration.py"],
         docs=["docs/rpg/design/building-and-places.md"]),
    node("conduct", "The hero's conduct, and who noticed", "rules",
         "What the hero's own deeds say of them (conduct-and-character.md, sections 3 to 5). One reader says what the "
         "hero did in a turn from its committed changes (rules/deeds.py; the party's deeds_in is built on it). "
         "counting.py says which of them count and for what; the arithmetic, the words and the acts kept behind them "
         "are the part's own (foundation/state/conduct_book.py: four scales of -100 to 100 in tenths, a day's limits, "
         "whom the hero struck, what each theft took). It runs as a turn's last step (_people_changed in "
         "session/turn/consequences.py), whether or not anyone saw. telling.py words it for the player: the You card's lines, "
         "the turn's your_character line, a finished tale's last page. ways.py opens the ways of a quest an author "
         "marked with a word (conduct), and takes the closed ones out of whatever leaves the server. Letting someone "
         "who yielded go is a turn of its own (rules/combat/yielded.py, mechanic spare). Who was there and who missed "
         "something is kept with each turn (rules/noticing.py, foundation/state/witnesses.py), and every reader that "
         "tells a person what happened, talk, narration and word among them, asks it first.",
         [A + "rules/conduct/",
          A + "rules/conduct_marks.py", A + "rules/deeds.py", A + "rules/noticing.py", A + "foundation/state/conduct_book.py",
          A + "foundation/state/witnesses.py", A + "session/upgrades/conduct.py"],
         key_files=[A + "rules/deeds.py", A + "rules/conduct/counting.py", A + "rules/conduct/ways.py",
                    A + "rules/noticing.py", A + "foundation/state/conduct_book.py"],
         invariants=["Conduct belongs to the player and to conditions code checks: no prompt of any kind holds it, and "
                     "no person, creed or law reads it.",
                     "Every deed is read from a committed change, never from the player's words or a model's reading.",
                     "A person is told of an act only if they noticed it, or learned of it since.",
                     "A quest's way that isn't open is offered to nobody, does nothing, and leaves the server only "
                     "once taken."],
         tests=["src/tests/unit/rpg/test_conduct_counting.py", "src/tests/unit/rpg/test_conduct_sparing.py",
                "src/tests/unit/rpg/test_conduct_telling.py", "src/tests/unit/rpg/test_conduct_ways.py",
                "src/tests/unit/rpg/test_noticing.py", "src/tests/rpg/playthrough/test_conduct.py"],
         docs=["docs/rpg/design/conduct-and-character.md"]),
    node("character", "What events make of people", "rules",
         "The world's people changed, rarely, by great events (conduct-and-character.md, sections 6 and 7). events.py "
         "notes them from a turn's committed changes as they happen (a death in the family, the cells, being let go, a "
         "robbery, a wish reached or given up, a quarrel never mended, three thefts nobody answered for), in the turn's "
         "last step and on every turn but a rewind. day.py goes through what is held once a day, in the world tick "
         "(last in the day, _undertakings_day), the gravest first: a seeded roll, a year between a person's changes and a quarter "
         "between a settlement's. table.py says what each may change: one trait by one, or one leaning by one step. "
         "company.py keeps what each companion has seen the hero do and may let it change them. author.py is a world "
         "fact's own effect (character in its consequence). now.py says who someone is by now: undertakings, crime, "
         "talk and the party read people through it, never the profile alone. telling.py words it: to the writer as "
         "what_has_become_of_them, on the person's card once the hero has spoken with them again.",
         [A + "rules/character/", A + "foundation/state/character_book.py"],
         key_files=[A + "rules/character/events.py", A + "rules/character/day.py", A + "rules/character/table.py",
                    A + "rules/character/now.py", A + "rules/character/company.py", A + "rules/character/telling.py",
                    A + "foundation/state/character_book.py"],
         invariants=["The kept profile and bent are never rewritten: a change is a row of its own, laid over them.",
                     "Never a child, someone passing through, or whom their author marked settled.",
                     "A change has a reason, and one that names a secret is shown without it.",
                     "No writer is told a leaning's name."],
         tests=["src/tests/unit/rpg/test_character_changing.py", "src/tests/unit/rpg/test_character_company.py",
                "src/tests/rpg/playthrough/test_character.py"],
         docs=["docs/rpg/design/conduct-and-character.md"]),
    node("quests", "Quests, story & direction", "rules",
         "Quests of several steps, arrival quests, leads and the game master's stories, director quests, quest marks; "
         "the story threads (acts, clocks, choices, growth); pressures; what the game master may invent and its bounds; the story's pace: a run of idle turns asks the game master, and a peak's breath holds "
         "its trouble back (direction.py). A quest may also be a question with others under it: its layers, clues, "
         "endings and who minds (layers, layer_steps, settling, minding), the check that it can be played (layer_checks), "
         "and layers written in play (writing asks and folds, written reads a draft, record is what its writer is given). What a quest promised is paid by its kind (promises). "
         "finds.py is what can be read in the world and the old stories its pieces add up to: what is here to read, "
         "what the hero read, what the pieces found make known and what comes of that, who can be told of a story and what that does "
         "(session/turn/telling.py is its turn), and what no model may be told; "
         "unfound.py keeps the places an author hid apart from the world's until they are found.",
         [A + "rules/quest/",
          A + "rules/spots.py", A + "rules/finds.py", A + "rules/unfound.py", A + "rules/arc/",
          A + "foundation/state/arc_book.py", A + "rules/pressures.py", A + "rules/inventions.py", A + "rules/direction.py"],
         key_files=[A + "rules/quest/progress.py", A + "rules/quest/story.py", A + "rules/quest/layers.py", A + "rules/quest/written.py", A + "rules/finds.py", A + "rules/unfound.py", A + "rules/arc/turn.py", A + "rules/direction.py"],
         tests=["src/tests/unit/rpg/test_quest_steps.py", "src/tests/unit/rpg/test_quest_promises.py", "src/tests/unit/rpg/test_hunted_here.py", "src/tests/unit/rpg/test_second_act.py", "src/tests/unit/rpg/test_story_arc.py", "src/tests/unit/rpg/test_story_pacing.py",
                "src/tests/unit/rpg/test_deep_quest_rules.py", "src/tests/unit/rpg/test_deep_quest_written.py", "src/tests/unit/rpg/test_finds_reading.py",
                "src/tests/unit/rpg/test_old_stories.py", "src/tests/unit/rpg/test_telling_old_stories.py", "src/tests/unit/rpg/test_hidden_places.py", "src/tests/rpg/playthrough/test_old_stories.py"],
         docs=["docs/rpg/design/quests.md", "docs/rpg/design/deep-quests.md", "docs/rpg/design/finds-and-old-stories.md", "docs/rpg/design/main-story.md", "docs/rpg/design/dynamic-quests.md"]),
    node("party", "Party", "rules",
         "Who travels with the hero: joining and leaving, callings and orders, deeds and bonds, pairs, growth and "
         "paths, romance, personal stories, interjections, scouting, the party's daily upkeep.",
         [A + "rules/party/",
          A + "foundation/state/party_book.py",
          A + "rules/callings.py"], key_files=[A + "rules/party/join.py", A + "rules/party/deeds.py", A + "rules/party/upkeep.py"],
         tests=["src/tests/unit/rpg/test_party_joining.py"], docs=["docs/rpg/design/party.md"]),
    node("hero", "Hero, gear & needs", "rules",
         "The hero's progression and growth tree, requests (quests, practice, status), services, items and gear, "
         "equipment, rest, survival and needs, the level's budgets. Perks, the passive abilities the rules ask after by name "
         "(perks.py, player/perk_check.py), styles, the lines of abilities on one skill that end in a mastery "
         "(player/styles.py), and abilities that last, readied for a check or sustained (held_abilities.py). Who is fed "
         "without being told, from the stall or the pack (meals/, larder.py), with coin that nothing will ask for within "
         "the week (dues.py).",
         [A + "rules/player/",
          A + "rules/check_kinds.py", A + "rules/interactions/", A + "rules/rest.py", A + "rules/survival.py",
          A + "rules/survival_body.py", A + "rules/budgets.py", A + "rules/perks.py", A + "rules/held_abilities.py",
          A + "rules/meals/", A + "rules/larder.py", A + "rules/dues.py"],
         key_files=[A + "rules/player/progression.py", A + "rules/player/tree.py", A + "rules/interactions/items.py",
                    A + "rules/interactions/gear.py", A + "rules/rest.py", A + "rules/perks.py", A + "rules/player/styles.py",
                    A + "rules/held_abilities.py", A + "rules/meals/feed.py"],
         invariants=["A style is read from what the hero has learned, never stored; one mastery in each skill.",
                     "One ability is sustained at a time, and a check or a blow takes the largest help, never their sum."],
         tests=["src/tests/unit/rpg/test_progression.py", "src/tests/unit/rpg/test_items_and_rest.py",
                "src/tests/unit/rpg/test_ability_trees.py", "src/tests/unit/rpg/test_perks.py", "src/tests/unit/rpg/test_perk_callers.py",
                "src/tests/unit/rpg/test_styles.py", "src/tests/unit/rpg/test_held_abilities.py",
                "src/tests/unit/rpg/test_meals.py", "src/tests/unit/rpg/test_meals_dues.py"],
         docs=["docs/rpg/design/progression.md", "docs/rpg/design/ability-trees.md", "docs/rpg/design/perks-and-styles.md",
               "docs/rpg/design/gear-and-items.md", "docs/rpg/design/items-and-rest.md", "docs/rpg/design/needs.md"]),
    node("days", "Letting days pass", "rules",
         "Several days in one line: how long and until what (asked.py), the bed for the nights (staying.py), food and drink "
         "for the day ahead (provisions.py), rents and debts that fall due (payments.py), what stops the days (stops.py, "
         "look.py) and has stopped them already (marks.py), and the page (telling.py). session/turn/days_asked.py says and "
         "asks what is known before any time passes; session/turn/days.py lives the days, each a stretch of its own "
         "(stretch.py), and tells the browser which day it is.",
         [A + "rules/days/", A + "session/turn/days.py", A + "session/turn/days_asked.py", A + "session/turn/corrections/days.py",
          A + "foundation/state/changes_days.py", A + "foundation/state/reduce_days.py"],
         key_files=[A + "session/turn/days.py", A + "session/turn/days_asked.py", A + "rules/days/look.py",
                    A + "rules/days/stops.py"],
         invariants=["Days in one line leave the campaign as the same days asked for one by one.",
                     "A day is not begun without a bed, food and drink; every reason the days stopped is told.",
                     "The turn is saved once: a fault on any day leaves the campaign as it was."],
         tests=["src/tests/unit/rpg/test_days_asked.py", "src/tests/unit/rpg/test_days_lived.py",
                "src/tests/unit/rpg/test_days_money.py", "src/tests/unit/rpg/test_days_read.py",
                "src/tests/unit/rpg/test_days_stops.py", "src/tests/rpg/playthrough/test_days_pass.py"],
         docs=["docs/rpg/design/after-hollowmere-plan.md"]),
]

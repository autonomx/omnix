# World economy: a world that makes, moves, owns and owes

Status: **plan, 2026-12-10, eighth draft; two forwarded reviews and five agent review rounds against the code taken,
the last SATISFIED; every owner question decided (Q-224 to Q-247, section 28).** Readiness, as the second
review judged it: phase 1 (currency) is ready to build; phase 2 (working markets) was to be ready after the
refinements; phases 3 to 8 have their architecture approved and are refined as each comes up. The owner asked for it on 2026-12-10: "expand and deepen the economy; we've only
focused on trade, not the world economy itself", and set its scope that day (Q-224 to Q-228). Nothing here is built.
Every number is a first value for the economy and balance simulations to tune, not an owner decision.

**Reviews so far:**

- **Forwarded review, round 1** (of the first draft): approved the direction and the scope, but said the draft was not
  ready to build. It required three fixes before any building:
  1. money accounting: every transaction moves money between accounts, and the money created and destroyed is named
     and measured (section 4);
  2. who owns market stock when sellers have their own cash (section 5);
  3. exact catch-up rather than a move toward equilibrium (section 21).

  It also asked for the following, all taken in this draft:
  - substitution between goods and exact inputs (section 7);
  - fractional production (section 7);
  - a fixed order for the day (section 8);
  - spoilage and storage (section 7);
  - starting stock, a buffer target, and separate prices for buying and selling (section 9);
  - a caravan's life from departure to arrival, a documented scale for losses, and blocked routes (section 10);
  - changes that carry what changed rather than the whole section, and a day never advanced twice (section 21);
  - the model never the authority, rumours that age, and limits on shortage quests (section 17);
  - real limits on wages, crafting, businesses, collateral and shares (sections 13, 14, 18, 19);
  - wealth classes and accounts moved into phase 2 (section 27);
  - six new questions (Q-241 to Q-246);
  - a gate on whether a route is eligible to carry goods, not on whether every route is used (section 26).

  It agreed with every recommendation on Q-229 to Q-240, with notes on Q-230, Q-232, Q-236 and Q-237 (section 28).
  Those notes are a reviewer's view; the owner decides.
- **Forwarded review, round 2** (of the second draft): approved the direction and the architecture: holders owning
  their own stock and cash, the money cycle of sections 4 to 8, and the exact catch-up contract. It asked for these
  corrections, all taken in this draft:
  - **accounting:** a lost caravan loses goods, not coin, since the coin went to the sellers at departure; only the
    coin a caravan physically carries is sunk with it. Trade with the world beyond the map is part of the
    conservation equation. A holder that appears after launch is funded by a recorded flow (section 4);
  - **who sells:** households buy at the lowest effective ask first, with ties going to the lower holder id (section 5);
  - **storage** counts every good at the settlement, maker reserves included, and an overflow loss falls in a set
    order (section 7);
  - **a caravan's unsold load** joins its owner's retail stock at the destination (sections 5 and 10);
  - **the day's order:** arrivals before local demand and departures after it; a loss due on the arrival day comes
    first (section 8);
  - **targets per definition:** each definition's share of its group's demand; market tax as a real transfer with
    one rounding rule, so the gross paid is always the net plus the tax (section 9);
  - **labour:** a finite labour pool per market, positions shared out in a set order, and only funded positions
    staffed (section 6);
  - **catch-up:** the day is not linear between transitions; a shortcut must be proven equal to the daily loop
    (section 21);
  - **caravans:** a capacity; a loss schedule covering waiting and the return (section 10);
  - **smaller points:** spoilage and interest remainders, a business's place in the day, the events the Economy
    activity setting moves, and the starting stock of new holders (sections 7, 8, 18, 22);
  - **gates:** the economy simulation runs six scenario worlds as well as the bundles (section 26).

  It agreed with every recommendation on Q-229 to Q-246, with notes on Q-229, Q-239, Q-241, Q-242, Q-243 and Q-244
  (section 28), and asked that the rest be settled in the rules rather than raised as new owner questions. Its
  closing caution: the economy is there to make believable situations the player can understand and change, not to
  be a spreadsheet that happens to make quests.
- **Agent review against the code, round 1** (of the third draft): NOT SATISFIED, with 2 blockers, 12 important and
  6 minor findings. All are taken in this draft:
  - **blocker:** the money cycle didn't close. Retail margins piled up in merchants' cash, and households drained.
    Merchants now employ hands, and owners draw what a holder holds above its working capital (sections 4, 6, 8);
  - **blocker:** storage was smaller than the price target. Capacity is now derived from the target, and caravan
    thresholds are measured against it (sections 7, 9, 10);
  - every existing purse flow (tolls, fines, defeat losses, payments to people, services, augments, the provisions
    stall, hirelings) is named as a transfer or a sink, and a test holds every `PurseChanged` to it (section 4);
  - the provisions stall keeps Q-82's never-refuse rule and gains an account; its price follows the market's
    supply, capped at 2.0 (section 5, Q-247);
  - buy-and-sell-back is closed: units are priced at the margin, bids take no discounts, and an ask never falls
    below the bid (section 9);
  - only trade goods are market counts; gear and consumables keep per-offer stock (section 5);
  - holders are derived at launch, and a made seller takes one over rather than being funded from outside
    (section 5);
  - the economy writes only its own counters, and the causal runtime reads them (section 7);
  - catch-up equality holds given the turn's inputs (section 21);
  - the existing `EconomySection`, `economy_state` and `trade` are named, the new section is `world_economy`, and
    the day's rule is a tick owner (section 23);
  - stored prices always use the internal 100/10/1 encoding; world units are for display (section 3);
  - first values: wages, starting cash, margins, wholesale share, derived makers and base prices (section 6);
  - wages are reserved at staffing; retail holders buy only up to their target (sections 6, 8);
  - factual fixes (Vesper-9 has sellers; `formatCurrency`'s file; `currency.py` today); the full list of currency
    words and the lint's allowlist (sections 0, 3);
  - a bounded ledger and a size estimate; integer square roots (sections 9, 21);
  - ids, per-market stock, market-day caravans, the flow window, the calendar's week and year, versions per phase,
    a phase-2 tax of 0, who owns repaying, the hero's loan terms, floors, the hauling deposit, bids today, givers
    without accounts, and the gear lane's `goods` kind (sections 5, 9, 10, 11, 13, 18, 19, 23, 24).
- **Agent review against the code, round 2** (of the fourth draft): NOT SATISFIED. It found round 1's findings
  fixed or nearly, with 1 blocker, 6 important and 8 minor findings left. All are taken in the fifth draft:
  - **blocker:** towns and cities couldn't feed themselves in phase 2, which has no caravans. Phase 2 now derives
    every settlement 1.1× self-sufficient, and phase 3 brings in the trade-dependent table. No treasury positions
    before phase 4's levies (sections 6, 27);
  - labour: a position makes 6 staple units, and a stated invariant (derived positions at most 0.8 × the pool) is
    checked (section 6);
  - trade runs in phase 2: carrying limits move into phase 2 (sections 20, 27);
  - made sellers don't take over derived holders; they are non-market holders funded by their households, and
    derived retail holders are the market's stalls (sections 4, 5, 25);
  - a holder's share of a target is defined (section 5);
  - the provisions stall: what each staple draws, who pays what, the outside price, and a named guarantee
    (sections 4, 5);
  - the hauling deposit covers the destination's bid (section 13);
  - smaller points: loans in working capital, a cap on rewards from households, a trade turn's write, the
    counterparty table's sites, the smallest unit worth 1, the world tick's inputs, non-market sales, luxury demand
    and districts (sections 3, 4, 6, 7, 9, 18, 21).
- **Agent review against the code, round 3** (of the fifth draft): NOT SATISFIED. It found 12 of round 2's findings
  fixed and 3 partly fixed, with 1 blocker, 1 important and 8 minor findings left. All are taken in the sixth draft:
  - **blocker:** derived makers couldn't pay their staff at reference prices: positions were fixed in units while the
    wage follows the class's basket (drink earned 4.5 a position against a wage of 9.5; a rich district's food
    needed 7× the base price). Positions now follow the value a holder adds, so every derived holder covers its
    wage bill at base prices in every class, and the wage is set from the groups the market can buy (section 6);
  - phase 2's staples are never scaled below the settlement's own demand by `resource_access` (section 6);
  - smaller points: "by construction" kept for one market only, the labour arithmetic restated, §27's stale lines
    and carrying gear in phase 2, the target's rounding, the stall's guarantee and supply factor, the hauling
    deposit at the ceiling bid, "diff" changes kept out of the reducer and the ledger, and `HolderOpened` for made
    sellers (sections 4, 5, 6, 9, 13, 20, 23, 27).
- **Agent review against the code, round 4** (of the sixth draft): NOT SATISFIED. It found 6 of round 3's findings
  fixed and 4 partly fixed, with 2 important and 5 minor findings left. All are taken in the seventh draft:
  - a poor market's positions passed the labour invariant against phase 2's staples floor: positions now count
    only output a maker can sell, the poor wage is 1.3 baskets, and phase 2's floor wins over the invariant
    (section 6);
  - phase 2's non-staple makers had inputs no market could reach: derived makers take no inputs in phase 2, and
    derived recipes with inputs come with phase 3's flow (sections 6, 7);
  - smaller points: phase 3's labour figures left to the derivation check, what a maker with no positions makes,
    pack animals and carts sold by a derived livestock seller, bulk per group, the hauling deposit sized to the
    hero and read from the Trade margins setting, the purse reconciled before the upgrade, derived trade goods of
    kind `goods` (sections 6, 13, 20, 23, 25).
- **Agent review against the code, round 5** (of the seventh draft): **SATISFIED.** Every round-4 finding was fixed,
  and the reviewer re-derived the phase-2 labour figures and the closed loop within a market. It left 4 minor
  findings, all in phase 3 and later, and asked when positions are recomputed. All are taken in the eighth draft:
  a derived maker takes inputs only when it can reach them, derived arms only where there is demand for them, a
  maker with no positions makes only what it can sell, the animal seller has its own id and first values with its
  upkeep's counterparty, the hauling deposit reads the widest bound, and positions are recomputed weekly (sections
  4, 6, 13, 20).

This plan grows [economy.md](economy.md) (trade: prices, stock, haggling, selling, upgrades; built) into a world
economy. It does not replace economy.md: that note stays the transaction rule, and this one makes, uses, moves and
owns what is traded. The planned part of economy.md (selling by value, from [gear-and-items.md](gear-and-items.md)) is
assumed built first (section 24).

## 0. Why: what the world's economy is today

- **Trade only.** `rules/economy/trade.py` prices an offer from its authored price, then adjusts it:
  - +25% when a fifth of its stock or less is left;
  - +20% when the seller's region's `trade_access` is below 40;
  - -10% from a trusting seller;
  - -10% after a haggle won.

  (economy.md, "As built".) Each offer has its own stock (`StockTaken`), which grows back by its `restock_per_day`
  from nowhere.
- **The region measures barely play.** The causal runtime keeps these measures (`world/causal_state.py`):
  - per region: `political_stability`, `trade_access`, `resource_access` and `population_index`;
  - per settlement: `settlement_viability`;
  - per claim: `control_index`.

  Play reads only `trade_access` (the +20%, and since life-stories.md a road that leaves a keeper short). It falls
  while a pressure bears on it, to 100 less that pressure's severity, and comes back up to 50 as the pressure eases or
  is resolved. The other region measures fall and return the same way. All are set at generation
  (`genesis/worlds/play_section_generation.py`) and projected; play reads none of the others, and nothing reads `settlement_viability`.
- **Nothing is made, moved or used up by the world.** No settlement produces or needs anything, and goods never
  travel between towns. A dangerous road raises every price in its region alike. Sellers' money has no bottom.
- **Money has one shape.** Coins are gold, silver and copper in every world, Vesper-9's cyberpunk city included:
  its four sellers (Pell Sato's stims and ration bars, Dex Marlowe's capsule bunks and noodles among them) price in
  silver and copper.
- **Coin flows have no counterparties.** Every `PurseChanged` (purchases, services, tolls and fines in a fight, the
  purse lost in a defeat, a person's asking price, augments, retraining, the provisions stall) takes coin from the
  hero and gives it to no one; sales give it from no one.
- **What it can build on:**
  - the daily tick (`session/turn/world_tick.py`): people's goal beats, the story threads' clocks, the hourly
    pressure ticks;
  - seasons (`world/environment_calendar.py`);
  - the atlas's town sizes and districts (`world/map_atlas.py`, maps.md);
  - towns peopled on arrival with made sellers (population.md, Q-25 to Q-29);
  - road encounters with traders, tolls and caravans (encounters.md, Q-86 to Q-90);
  - provisions and foraging (needs.md);
  - price effects from acts and consequences (`rules/consequences.py` `price`);
  - rumours (`rules/rumours.py`);
  - the hero's trade ledger (`TradeRemembered`);
  - the balance simulation (`scripts/rpg_balance_sim.py`).

## 1. What the player experiences

- **Money has the world's name:** gold, silver and copper in Aurelia, credits in a cyberpunk city (section 3).
- **Prices say something about a place.** Iron is cheap in the mining town and dear in the port. Bread doubles where
  the bandits hold the road, and the seller says why ("no ore's come up the pass in a week"). Goods are real things
  in real numbers: buy a merchant's last ten bolts of cloth and they have none until more comes.
- **The world moves without the hero.** Caravans travel the roads with real loads, and a lost one leaves a town
  short. Harvest fills the granaries and winter empties them. A fair brings goods from far away on its day.
- **The hero can make a living, not just loot one:**
  - day work for an employer who needs hands;
  - hauling contracts;
  - bounties;
  - gathering;
  - crafting;
  - trade runs that pay for the risk of the road;
  - later, a house, a stall, a share in a caravan.
- **Money belongs to someone.** A village smith can't buy a hoard of swords, and a guild is rich or broke. The city
  taxes its market, a lord keeps a customs post on the border, and a moneylender wants paying by the due day.
- **There is a shadow economy:** banned goods, smugglers, fences and black markets. Getting caught costs the goods, a
  fine and the guard's regard.
- **The economy makes stories.** A shortage becomes a contract, a ruined merchant becomes a hook, and price news
  travels as rumours. The game master can propose a bad harvest, which code then checks and runs.
- **Where you live matters.** A poor quarter is cheap and rough; the rich district is dear and polite.

## 2. Principles (from AGENTS.md and the roadmap's invariants)

- **One pipeline.** Every change is a turn's `StateChange`, applied by the reducer and saved by the turn's commit. The
  day's economy is one rule's output on the daily tick, like `daily_beats`, not a background job.
- **Pure, seeded, deterministic.** There is no wall clock and no unseeded randomness. Rolls are named by purpose
  (`economy:day:<n>:<market>`, `economy:caravan:<id>`), and iteration is in a stated order (section 8). A replay gives
  the same world.
- **Simulation state is the authority** for what a market holds, what anything costs, how long a shortage has lasted
  and what an event does. The model only describes those facts, or proposes something that code checks and decides
  (an event, a debt's terms, a recipe's words). It never sets a count, a price or an effect.
- **Money moves; it is not made** (section 4). Only named sources create it and only named sinks destroy it, and the
  ledger counts both.
- **No world's content in the engine.** Goods, makers, laws and currency are the world's data (bundles, World Forge).
  The engine knows closed lists (goods groups, law kinds, work kinds, event kinds) and derives defaults from them.
- **One owner per mechanic.** New mechanics go into `PipelineMechanic` and `MECHANIC_OWNERS`, new change types into
  `CHANGE_WRITES` (section 23).
- **A change to the stored shape is a document version,** each with its upgrade in `session/upgrades/` (section 23).
- **Exact first, then fast** (section 21).

## 3. Currency per world

- **A world names its money** (`world_model.currency`): one to three units, each with its worth in the smallest:
  `{"units": [{"id": "gold", "name": "gold", "plural": "gold", "worth": 100}, {"id": "silver", ..., "worth": 10},
  {"id": "copper", ..., "worth": 1}]}`. A world that names none gets that medieval set. A cyberpunk world may name
  `[{"id": "credit", "name": "credit", "plural": "credits", "worth": 1}]`.
- **Inside, money is one integer, always stored the same way.** Every stored amount (purses, authored and derived
  prices, rewards) keeps the internal `{gold, silver, copper}` encoding at 100/10/1 (`Purse`, `Purse.of_copper`, the
  `Price` record, `trade.copper`). It is an encoding, never shown, whatever the world calls its money: 150 internal
  units are stored as gold 1, silver 5 in a credit world too, and shown as "150 credits".
- **World units are for display and reading only.** Each unit's `worth` is a positive integer in internal units, and
  the units are listed in descending worth; the smallest is always worth 1, so every total can be said exactly. A world's author
  writes prices in its own units in World Forge; the form converts them to the internal integer when it saves.
  Bundles already store the internal encoding, so nothing authored changes meaning.
- **One reader** (`rules/currency.py`, today only `normalize_currency`, grown):
  - `say(world, total)` for the screen and the narrator ("1 gold, 5 silver"; "150 credits");
  - `read(world, text)` for amounts in the player's and the model's words, converted to internal units: digits,
    grouped or not ("1,000"), and number words read as a number's grammar ("twenty-five", "two hundred and fifty",
    "a thousand"), so neighbouring words never add up ("a five gold fee" is five gold);
  - `words(world)` for prompts.
- **What moves behind it.** Every place that writes or reads the coin words or splits a total for display:
  - `trade.coins`, `staples._coins`;
  - `dialogue/plan._copper_of`, `eligibility._CURRENCY_DENOMINATIONS`, the reward pattern in `quest/arrival.py`;
  - fight.py's "toll of {toll} copper";
  - the price-claim checks and the narration grounding modules (a grep finds about 30 modules naming the words).

  The arithmetic tables of the internal encoding (`trade.COPPER`, `pricing._COPPER`, `population.COPPER`, `Purse`,
  the reducer's `_copper`/`_purse`) stay, as the lint rule's allowlist. Phase 1 folds them into one helper. The
  architecture lint gains a rule against new coin words outside the reader and the allowlist.
- **The web** shows money from the turn's presentation (`say`), not from purse keys (`formatCurrency` in
  `web/src/features/rpg/rpgUiRecords.ts`, called from `rpgUiState.ts`).
- World generation fills it in from the genre (section 25). The bundles get theirs (Vesper-9: credits).
- **Running campaigns** read `world_model.currency`, which they don't have, so they keep the medieval words; phase 1
  needs no upgrade. A world's currency reaches its new campaigns, folded at launch.
- **As built (phase 1, 2026-12-10):**
  - `rules/currency.py`: `units`, `say`, `read`, `runs_in`, `words`, `told`; an invalid set falls back to
    the medieval one. The encoding's one table is `sections.COIN_WORTH` with `copper_in` and `Purse.of_copper`;
    trade, pricing, population, gear items and the reducer read it.
  - A world names its money in its economy play section (`economy.currency`, `WorldCurrency` in
    `world_play_sections.py`), which publication carries to the canon and launch folds into `world_model.currency`.
    The lore's words about money (a string) are no section. World Forge has a **Money** section, and its price
    inputs are written in the world's coins and saved as the internal total.
  - Said in the world's words: `trade.coins(total, simulation)` everywhere it is called, the outcome card's coin
    facts, the defeat's lost coin, tolls and fines, quest rewards (read and said), the pressure quest's reward (100
    internal units, now said "1 gold" where it was written "10 silver"), the purse on the play screen
    (`session.purse.said`). Read in the world's words: a person's line's prices (`DialoguePlan.coins`), the
    narrator's claim check (`coin_words` metadata) and the writer (`money`), both only for a world with its own money.
  - Lint AL022 counts coin words in strings in `rules`, `world`, `session`, `narration` and `edge`; the baseline
    holds the legacy narration modules and the prompts' internal `copper` field.
  - Vesper-9 counts in credits.

## 4. Accounts: where money is, and how it moves (Q-243)

Every coin in the world sits in an account. An ordinary transaction moves coin from one account to another and
creates none.

| Account | Holds | Receives | Pays |
| --- | --- | --- | --- |
| **Hero** | the purse | sales, wages, rewards, loot, loans, a business's takings | purchases, rent, upkeep, levies, repayments, fines |
| **Holder** (one per merchant, maker, caravan owner, lender, business) | its cash | sales to households, other holders and the hero; repayments | wholesale purchases, wages, upkeep, levies |
| **Households** (one per market and wealth class) | residents' cash, pooled | wages from holders and treasuries | purchases of what they use, levies |
| **Treasury** (one per faction, guild, settlement council) | public funds | levies, customs, licences, fines | wages (guards, workers), bounties, repairs, caravans it runs |
| **Outside** (the world beyond the map) | a ledger, not a purse | exports a market sends beyond the map | imports a market brings from beyond |
| **Mint** | nothing; a source | — | the named sources below |
| **Sink** | nothing; a drain | the named sinks below | — |

- **Named sources (the mint):**
  - each account's starting cash at launch or at the upgrade (section 23), set by size and class;
  - monster loot;
  - quest rewards that no account pays (authored quests' rewards, as today);
  - a world's deliberate minting, as an event (a treasury strikes coin), if the world has one;
  - the stall's guarantee: any loss on a sale the provisions stall must make to keep Q-82's promise (on units drawn
    from the market's holders or imported) that its own cash and its treasury's can't cover (section 5).
- **Named sinks:**
  - fees paid to no one in the world (a ferry the world doesn't run, a priest's offering to no temple);
  - coin lost with a hero who drops it;
  - a pack animal's or a cart's upkeep paid on the road, away from any market (section 20);
  - the coin a lost caravan physically carries: its travel purse for tolls and guards' pay, moved into it from the
    owner's account at departure (section 10). A lost load is lost goods, not coin: the coin paid for it is already
    with the sellers, and the load's cost is only a record (its cost basis), never a second purse.
- **The outside account** stands for trade beyond the map, the only trade with no counterparty inside it:
  - an import (a port's goods from abroad, a fair's foreign traders) moves coin out of the world, to the outside;
  - an export brings coin in, from the outside;
  - a market holder that is new to the world after launch (a newcomer an event brings) brings its starting cash and
    stock from the outside. Made and invented sellers are funded by their market's households instead (section 5),
    and the hero's own business by the hero (section 19);
  - the outside price of a good is its base price: what an import costs and an export earns.

  Its balance is reported, and its net flow is bounded per year as a separate sanity check (section 26).
- **The conservation equation**, checked exactly every day:
  `world coin after = world coin before + minted − sunk + in from outside − out to outside`. World coin is every
  account inside the map: the hero, holders, households, treasuries and caravans' travel purses.
- **What moves, not made:**
  - a purchase moves coin from buyer to seller;
  - a wage moves it from employer to worker (households, or the hero);
  - a levy moves it to a treasury;
  - a loan moves it from lender to borrower, and repayment returns it, interest included;
  - spoiled goods destroy goods, not coin.
- **Game-written quests pay from their giver.** A director, story, act or invented quest's reward is paid from the
  giver's account when the giver has one (a holder, or a person with a household, below). A person pays through
  their household at most 5% of its cash; the rest is minted, so one reward never empties a hamlet. A holder who
  can't pay is a story: the quest is offered smaller, or with goods instead. A giver with no account, and an
  authored quest, pay minted. (Part of Q-243.)
- **Every existing coin flow is named.** Each `PurseChanged` gains a `counterparty`: an account id, or one of the
  named sources or sinks. A test holds every construction site of `PurseChanged` to naming one. Today's flows:

  | Flow (today's code) | Counterparty |
  | --- | --- |
  | buying and selling goods, services, rooms, meals, upgrades (`trade.py`) | the offer's holder (every provider becomes a holder, section 5) |
  | the provisions stall (built in `trade.buy`, its offers from `staples.py`) | the stall's holder (section 5) |
  | a person's asking price, paid (`trade.py`) | the person's household account (their market's, by their class); a person who is a holder, their own |
  | a toll or a fine in a fight (`combat/fight.py`) | the treasury of the group the takers belong to, else the sink |
  | the purse lost in a defeat (`combat/stakes.py`) | the victors' group treasury, else the sink |
  | augments and retraining (`player/services.py`) | the provider's holder, else the sink |
  | a hireling's wage (party.md) | the member's market household, until party.md gives members accounts |
  | caravans' tolls and guards' pay (section 10) | the toll-taker's treasury; guards' pay to the origin's households |
  | a pack animal or a cart bought, hired or kept (section 20) | the animal seller; upkeep the market's food holder, else the sink |
  | a quest reward | the giver's account, else minted (above) |

  Creature loot is items today (`combat/fight.py`), so it makes no `PurseChanged`; coin found or looted, if a rule
  ever pays it, is minted. `foundation/state/extract.py` builds a `PurseChanged` from a document diff, where no
  counterparty can be known. It only describes a turn whose result carries no pipeline record of its changes
  (`narration/presentation/turn_outcome.py`), for display. It is exempt from the test and marks its change
  `counterparty: "diff"`; a "diff" change is never reduced and never enters the ledger. Every state change is a
  turn through the pipeline (`session/turn/run.py`), so no turn moves the purse outside it, and conservation counts
  only the pipeline's changes. A person (not a holder) has no account of their own: what they pay and are paid
  moves through their household.
- **The ledger** (`world_economy.ledger`) keeps running totals per category since launch (coin created by each
  source, destroyed by each sink, crossing the map's edge, moved between account kinds), plus per-day rows for the
  last 30 days only. The economy simulation's gate (section 26) checks the conservation equation exactly from the
  day rows as they are made.
- **Integer coin, one rounding rule.** Every amount is a whole number of the smallest unit. A share of an amount (a
  tax, a margin, interest, a wage by the hour) is computed in exact fractions and rounded once, half up, where it is
  paid. A split (a gross into net and tax) is made by computing one part and giving the other the rest, so the parts
  always add up to the whole. Fractions too small to pay (a week's interest on a small loan) are kept as a remainder
  on their account and paid when they reach a whole unit.

## 5. Goods, and who holds them (Q-244)

- **Item-level stock** (Q-225). A **holder** owns counts of item definitions per market,
  `{market_id: {definition_id: count}}` (most holders are in one market; a caravan owner holds unsold loads in
  others), and the coin in its account (section 4). A **market** is the holders at one settlement or district. Its
  stock of a good is the sum of its retail holders' counts there. Prices read the market's sum (section 9); a sale is
  with one holder.
- **Holders exist from launch, derived, with stable ids.** At launch (or at phase 2's upgrade), code derives each
  settlement's holders from its profile, with no model call:
  - **an authored provider** becomes a holder with the provider's own id;
  - **a derived retail holder** per group the market trades in, `holder:<settlement>:<group>`. These are the
    market's stalls (the grain stall, the chandler's), unnamed like the provisions stall, and the hero trades with
    them at the market;
  - **a derived maker** per making line, `maker:<settlement>:<definition>`;
  - **the provisions stall**, `stall:<settlement>` (below).

  An authored provider that deals in trade goods names them as market goods on its offers (`market_good`) and is a
  retail holder of them.
- **Made and invented sellers are non-market holders.** A made seller (population.md: its trades are `drink`,
  `lodging`, `meal` and `shop_goods`, its wares plain `curio`) or a game master's invented seller gets an account
  but holds no market counts: its offers keep per-offer stock and today's prices. Its starting cash moves from its
  market's households (residents setting up shop), at most 2% of their cash, so exploring brings no money in from
  outside; its takings go back to the households as owners' draws (section 6). The move is a `HolderOpened` change
  on the turn that folds the seller in (`PopulationFolded`, or the game master's invention), section 23. Sellers
  made before the upgrade are opened by the upgrade, funded the same way.
- **A holder's share of a target.** A market's target for a definition (section 9) is split among the retail holders
  dealing in it by their weights: authored (`share`), else equal. Units left over by rounding down go one at a time in
  holder-id order. The share caps wholesale buying (below), sets starting stock (section 9) and enters working
  capital (section 6).
- **The provisions stall** (needs.md, Q-82) keeps its owner decision: it sells the hero a day's ration, snacks, a
  waterskin and meals, and never refuses for stock. In the economy it is a holder owned by the settlement's treasury,
  with an account:
  - it sells to the hero only; households buy from retail holders, so the stall is no bottomless source for the
    world;
  - **what each staple draws:** a staple offer names its market units in thousandths, from its calories or
    millilitres: a day's ration 2,000 of `food`, a snack 500, a meal 1,000, a hearty meal 1,500, a drink 1,000 of
    `drink`. The waterskin is an item, not a market good, and keeps per-offer stock; water at the well stays free.
    The units come from the market's acceptable definitions for the group, cheapest ask first (section 7), and the
    stall keeps its remainder in thousandths;
  - **who pays what, in one transaction:** the hero pays the stall its price. The stall pays the drawn units' asks
    to their holders at once. If the market has none, it imports them, paying the outside price (the base price) to
    the outside account. The stall keeps the difference, or covers a loss from its cash, then its treasury's, then
    the stall's guarantee (a named source, section 4). Either way, the hero is never refused;
  - its takings go to its account, and what it holds above its working capital goes to its treasury (section 6);
  - its price is Q-82's (the world's median meal) times the market's food (or drink) supply factor, capped at 2.0
    for the stall (Q-247), in place of its own scarcity markup. That factor is the one of the definition the stall
    would draw first (section 7's order); when the market holds none of the group, it is the cap;
  - it employs no one: its takings above its working capital go to its treasury.
- **Buying from a merchant takes their stock and pays their account.** Two merchants of bread each sell their own
  bread at the market's reference price plus each one's margin (their effective ask, section 9). If the merchant has
  5 and the hero asks for 10, they sell 5 and say who else has some.
- **Who sells, when no one is named:**
  - the hero picks the seller when talking to one; unnamed, the hero is offered the lowest effective ask here;
  - households buy at the lowest effective ask first, then the next (section 7);
  - equal asks go to the lower holder id, compared bytewise.

  So margins compete: a dear merchant sells only when the cheaper ones run out.
- **Selling to a merchant** pays from their cash and adds to their count. A merchant with no cash buys nothing
  (Q-231). Only holders dealing in a definition bid for it, so a trade good nobody here uses has no buyer here. The
  hero picks the buyer, or is offered the best bid here, equal bids going to the lower holder id.
- **Selling non-market items** (gear, loot, consumables) moves the holder's coin to the hero, a transfer, and the
  item leaves the world, as today (`trade.sell`): it becomes no one's stock.
- **A caravan's owner** sells at the destination like any retail holder: what the destination's merchants can't
  afford at arrival stays in the owner's retail stock there and counts in the market's supply until sold (section
  10).
- **Makers** (a farm, a mine, the smith) are holders too. A maker who sells (the smith) keeps its output in its own
  retail stock. A maker who doesn't (the farm) sells its output each day to the market's retail holders of that good
  at the wholesale price (section 9). Each retail holder buys at most up to its share of the market's target less
  what it holds, and only with its cash; the maker keeps the rest, which does not count in the market's retail sum
  but does count against storage (section 7).
- **Only trade goods are market counts.** A count is of one definition of kind `goods` (section 24), whose units are
  all alike: an ingot, a sack of grain, a bolt of wool, a bundle of herbs. Everything else keeps economy.md's
  per-offer stock, as today: gear, consumables such as potions, unique items, rooms, meals and services. Their prices
  stay economy.md's and gear-and-items.md's. So gear-and-items' no-profit rule, whose floor assumes today's
  modifiers, is never fed a supply-curve price, and a sold piece of gear never loses its level or fingerprint in a
  count.
- **Goods groups,** a closed list that demand, laws and prices speak in: `food`, `drink`, `fuel`, `cloth`, `metal`,
  `timber`, `stone`, `tools`, `arms`, `armour`, `medicine`, `luxury`, `livestock`, `materials` (for crafting and
  magic). A definition names its group (`goods_group`), or code reads it from the definition's kind: a `weapon` is
  `arms`, a ration is `food`. Contraband is a law's mark on a group or a definition in a place (section 12), not a
  group.
- **Trade goods** are definitions of kind `goods`, each with a group, a base price, a bulk (section 20) and, when
  perishable, a spoilage rate (section 7). Examples: a sack of grain, iron ingots, a bolt of wool. Each world names
  its own; when a world names none, generation writes them in the world's words (section 25).

## 6. Settlements: size, people and demand (Q-246)

- **A settlement's profile** (`world_model.economy.settlements[id]`):
  - its size: the atlas's hamlet, village, town or city, or a city world's district;
  - its wealth class (section 16);
  - its holders: its makers and merchants, named or made (population.md);
  - its household demand.

  Authored, or derived by code (section 25).
- **Households** are a count, not people: a size's base (hamlet 20, village 60, town 300, city 1,500, district 400;
  first values) times the region's `population_index` / 50. The index stays the causal runtime's 0-100 measure, 50
  being the size's normal. So the index is a relative scale, and households are the number economic demand reads.
  Since step 8 of [building-and-places.md](building-and-places.md) (10.5) they grow and shrink with a settlement's seasons, and who comes or
  goes carries coin in or out of the map.
- **Demand** per household per day, by group: `food` 1, `drink` 1, `fuel` 0.5, `cloth` 0.05, `tools` 0.01, `medicine`
  0.01, `luxury` by class. Households buy what they can afford from their account.
- **Labour, a finite pool.** Wages are the households' income, so making things is what pays for using them. But a
  market's households can be employed only once:
  - **the pool:** each household gives one position's worth of labour a day;
  - **positions follow the value a holder adds,** each at the market's daily wage by class (section 16):
    - a maker: the worth at the wholesale price of the output it can sell (the lesser of its output and its share of
      the market's daily demand plus its outgoing flow, section 9), less its inputs' worth at the wholesale price,
      times the wage share, divided by the wage;
    - a retail holder: its share of the market's daily demand for its definitions (section 5), times the spread
      between its ask and the wholesale price, at base prices, times the wage share, divided by the wage;
    - a treasury: its guards and workers, by size, from phase 4, when levies give treasuries an income;
    - rounded down. A holder whose figure rounds to none is minded by its owners: it makes what it can sell (as
      above), and what it adds comes to them as draws;
    - computed at derivation and at each phase's upgrade, and recomputed on the first day of each week from the
      rolling window of outgoing flow, in holder-id order. Staffing (below) reads the latest figure.

    So every derived holder covers its wage bill at base prices whatever the class, since a richer class's wage
    simply buys fewer positions. Retail holders employ too, so their margins go back as wages. A derivation check
    holds every derived holder's wage bill to its value added at base prices;
  - **funded first, and reserved:** an employer offers only the positions it can pay today from its account, and
    the day's wages for them are reserved at staffing. Reserved coin can't be spent on inputs or stock that day, so
    every staffed position is paid in the payroll step;
  - **shared out:** if the funded positions together are no more than the pool, all are staffed. If they are more,
    each employer gets the pool's share in proportion to its funded positions, rounded down, and the positions left
    over go one at a time to employers in holder-id order;
  - **output follows staff:** a maker makes its output times staffed / needed positions (what it can sell when it
    needs none);
  - households left without a position are idle labour: the openings the hero can't take from them, and the reason a
    poor market's demand falls (section 13).
- **Owners draw what isn't needed, so the loop closes.** Every holder is owned: by its market's households (the
  default for derived and authored holders), by a treasury (the provisions stall, a guild's shop) or by the hero (a
  business, section 19). In the settlements step, a holder's cash above its **working capital** (14 days of its wage
  bill, plus its share of the target's worth at the wholesale price, plus any loan it owes) is paid to its owner.
  Margins therefore come back to households as wages and owners' income; they never pile up in a holder. Within one
  market in steady state this closes the loop by construction: what households spend comes back to them as wages or
  draws, and the wage level only sets how it is split. Between markets (phase 3), a town that imports its food pays
  villages, and gets it back only by what it sells them; that balance depends on the map, so the economy
  simulation's band checks it (section 26).
- **First values** (all to be tuned by the economy simulation, section 26):

  | Figure | First value |
  | --- | --- |
  | a household's daily basket | its demand (above) at base prices, counting only the groups its market can buy (makes, or receives by its routes) |
  | the daily wage of a position | the basket of its class times 1.3 (poor), 1.5 (common), 2 (prosperous) or 3 (rich) |
  | the wage share | 0.85 of the value a holder adds; the rest is its margin, drawn by its owners |
  | treasury positions | 1% of households (guards, clerks), from phase 4 |
  | `luxury` demand per household per day | poor 0, common 0.01, prosperous 0.05, rich 0.2 |
  | a holder's margin | 0.15 (authored 0.05 to 0.40) |
  | the wholesale share | 0.75 of the reference price: makers to retailers, caravans at arrival, the hero's bid for goods |
  | starting cash | households 10 days of their wages; holders their working capital; treasuries 30 days of their wage bill |
  | base prices of derived goods, per unit (internal units) | food 2, drink 1, fuel 2, cloth 20, metal 15, timber 5, stone 3, tools 30, medicine 25, luxury 80, livestock 100, materials 10 |

- **Derived makers** (a world that names none). A settlement makes staples to a self-sufficiency:
  - **in phase 2,** which has no flow between markets, every settlement makes 1.1× its own `food`, `drink` and `fuel`
    demand, so each can feed itself. A hamlet's or a village's demand for a group it doesn't make waits for caravans
    (phase 3): it is neither bought nor in its basket;
  - **from phase 3,** with caravans and market days, by its size: hamlet 1.5×, village 1.3×, town 0.6×, city 0.3×,
    so villages feed towns. A city world's district counts as a town;
  - `fuel` and `timber` where a forest site is within a day, `metal` and `stone` where a mine or quarry is;
  - each scaled by the region's `resource_access` / 50, except that in phase 2 staples never fall below 1.0× the
    settlement's own demand, since nothing can bring them in. From phase 3 the scale applies in full. A fall in
    `resource_access` during play (a pressure of famine or a closed mine) is an event for the shortage gate
    (section 26).

  Towns and cities make `tools` and `cloth`, and `arms` where they are wanted (below).
- **Derived recipes.** In phase 2 a derived maker takes no inputs: it stands for its whole local chain, since no
  market can bring it what it lacks. From phase 3, with goods flowing, derived `tools` and `arms` take `metal` and
  `fuel`, but only where their market makes those inputs or can reach by road a market that does; elsewhere they
  keep phase 2's recipe without inputs. A route that closes later is then a real shortage, and a story. Derived
  `cloth`, `medicine` and `luxury` take none. Authored recipes keep their inputs in every phase, and a world that
  names them names where the inputs come from.
- **Derived `arms`** only where someone wants them: outgoing flow (phase 3) or a treasury's guards (phase 4).
  Households have no `arms` demand, and before then a town's arms are the hero's gear, sold per offer as today.
- **A town's or a city's own wares in phase 2.** Towns and cities also make 1.1× their own `cloth`, `tools`,
  `medicine` and `luxury` in phase 2, so every group in their basket can be bought.
- **The labour invariant:** the positions the derived makers, retail holders and treasuries need are at most 0.8 ×
  the market's labour pool, at every size and in both phases' tables. Derivation scales a settlement's output down
  to keep it, except that phase 2's staples floor (above) wins over it; the economy simulation checks both. With the
  first values, positions per household in phase 2 are about the value added on what households buy, times 0.85,
  over the wage:
  - makers sell at the wholesale share (0.75) of what households buy, and retail holders keep the spread (about
    0.40 at a margin of 0.15), so a household's spending of about 1.15 baskets pays about 0.98 baskets in wages;
  - over the wage, that is about 0.75 positions a household for poor (1.3 baskets), 0.65 for common (makers 0.43,
    retail 0.23), 0.49 for prosperous and 0.33 for rich. Output above what can be sold earns no positions;
  - in phase 3 the figures depend on the map: a hamlet at 1.5× also sells its surplus to caravans, a town at 0.6×
    imports its staples. The derivation check reports each market's figure, in every class;
  - the rest is idle labour: the openings (section 13) and the reason a poor market's demand falls.

## 7. Making, using, substituting, spoiling

- **Inputs are exact.** A maker's inputs name definitions (the smith uses "Iron Ingots"), unless the world's recipe
  names a group. A maker missing an input makes nothing that day. The smith says so, and asks for iron
  (real-people.md's asks).
- **Demand is by group, met from a list of what satisfies it** (Q-242). Each market has, per group, its acceptable
  definitions, each with a weight. They are authored, or derived: the definitions the market makes or receives by
  its routes, weighted equally. Households meet a group's demand at the lowest effective ask among those definitions
  and their sellers, then the next (section 5). Equal asks go by the list's order, then by holder id.
  - One unit of any acceptable definition meets one unit of demand. A definition's own demand value (a sack of grain
    feeding more than a fish) is out of scope for now.
  - The weights set each definition's share of the group's demand for prices (section 9). They do not ration what
    households buy.
- **A shortage is unmet demand.** A day when a group's demand is less than 90% met counts as a shortage day for that
  group. Lacking one preferred food is not a shortage.
- **Fractions are kept, never rounded away.** Production and demand are in thousandths of a unit. Each maker and each
  household account keeps its remainder (`accrued`) and yields a whole unit when it reaches 1,000. A hamlet making
  0.25 a day makes one every fourth day, the same however the days are run.
- **Spoilage** (Q-241). A perishable definition loses a share of its stock each day (`spoils_per_day` in
  thousandths: grain 2, bread 50, fresh fish 100; first values). Each holder keeps a spoilage remainder per
  definition, so a small stock spoils as surely as a large one.
- **Storage, counted physically.** Two measures, kept apart:
  - **market supply:** the retail holders' counts (caravan owners' unsold loads included), which prices and
    households read;
  - **storage held:** every good physically at the settlement, makers' kept stock and every holder's included.

  A settlement holds at most a capacity per group, measured against storage held, so a maker can't avoid the limit by
  keeping its output off the market. **Capacity is derived from the target**, never below it:
  `capacity = max(size floor, 3 × the sum of the group's definition targets here)` (section 9). Size floors: hamlet
  50, village 150, town 600, city 3,000 units (first values). The invariant `target ≤ capacity / 3` holds for every
  group, so starting stock (at the target) never overflows, stock can rise to the caravans' surplus threshold
  (1.5 × target, section 10), and prices can fall below 1×.
- **Overflow:** over capacity, the excess is lost that day. It falls on each holder in proportion to its count of
  that group, rounded down, and the rest goes one unit at a time in holder-id order. Perishable goods are lost first
  within each holder, then the rest in definition-id order. Makers whose good is over capacity make none of it the
  next day.
- **Shortage has effects, through their owner.** The economy writes only its own counters: shortage days per market
  and group, in `world_economy.counters`. `settlement_viability` and `political_stability` belong to the causal
  runtime (`causal_world_runtime`), which the world tick replaces whole (`WorldTicked`), so the economy never writes
  them. The causal tick reads the counters as an input and moves its measures:
  - a settlement short of `food` for 3 days lowers its `settlement_viability`;
  - short for 7 days, its region's `political_stability` falls, and the economy may start an `unrest` event
    (section 11);
  - plenty raises both back slowly.

  The causal tick reads the counters as they stood when the world tick began (section 21).

## 8. The day, in order

The day's rule (`rules/economy/world.py` `economy_day`) runs once for each campaign day crossed, after people's beats.
Markets go in settlement-id order, holders in holder-id order and definitions in definition-id order, all bytewise:
sorted explicitly, never left to the document's key order.

1. **Calendar:** the season, the market day and fairs, scheduled event starts and ends, laws' changes and expiry.
2. **Caravans' losses, then arrivals** (section 10). A loss due on a caravan's arrival day falls first, so a lost
   caravan never arrives. Arrivals come before local demand, so a market day's goods or a relief caravan can end a
   shortage the same day, and the day's prices read them.
3. **Spoilage and storage** (section 7).
4. **Staffing and making:** every employer (makers, retail holders, treasuries) staffs its funded positions from
   the labour pool and reserves their wages (section 6). Then each maker takes its inputs from its own stock (buying
   what it lacks from the market's retail holders at their ask, from unreserved cash), and adds its output (by
   remainder) to its stock.
5. **Wholesale:** makers who don't sell to the public sell output to retail holders, each up to its target share
   (section 5).
6. **Payroll:** every employer pays its staffed positions from the reserve to the households (the hero's work is
   paid when done, section 13).
7. **Demand:** households buy from retail holders at the lowest effective ask first (sections 5 and 7), up to their
   cash. The hero's businesses are retail holders and sell in this step (section 19). Unmet demand is recorded.
8. **Caravans' departures** (section 10), after local demand, so a caravan takes only what is left over.
9. **Settlements:** levies and customs to treasuries; upkeep, businesses' wages and costs; loans' interest, notices
   and due days (section 18); last, each holder's cash above its working capital to its owner (section 6).
10. **Counters and consequences:** shortage days, viability, stability, events triggered, quests offered (section
    17), the day's notable moves.

Within a step of the day, the reference prices are the ones read at the step's start, so the order of the holders
inside a step never changes a price. (The hero's own trades, made during a turn, are priced unit by unit, section 9.)

**The calendar's week and year.** `world/environment_calendar.py` has a 360-day year and six seasons, and no week. The
economy counts a week as 7 campaign days: the week is `day // 7` and the weekday `day % 7`. Weekly figures (journeys
per week, loan interest, a market day) use it. A year is the calendar's 360 days.

## 9. Prices

- **The reference price** of a market good is its base price times a supply factor:
  `factor = clamp((target / max(held, 1)) ** 0.5, 0.6, 3.0)`. `held` is the market's retail sum.
  - **In integers:** the factor is kept in thousandths,
    `factor_k = clamp(isqrt(target × 1,000,000 // max(held, 1)), 600, 3000)`, and the reference price per unit in
    thousandths of an internal unit is `base × factor_k`. Money is rounded once, half up, when an amount is paid
    (section 4). No floating point is used anywhere on the turn path.
- **The target is the stock the market means to keep, per definition:**
  `buffer_days × (the definition's share of local demand + its outgoing flow)`, per day.
  - **Its share of local demand** is the group's demand times its weight over the weights of the group's acceptable
    definitions here (section 7). The group's demand is counted once, split across its definitions, never whole for
    each.
  - `buffer_days` is 7 by default, or the world's figure.
  - **Outgoing flow** is what caravans carried out of this definition over the last 28 days, divided by 28, kept as a
    rolling window on the market (phase 3; 0 in phase 2).
  - A market that makes a definition it neither uses nor sends anywhere targets `buffer_days ×` its output.
  - The target is rounded down to whole units, with a floor of 1.

  A market that makes much and uses little keeps a small buffer and exports the rest, so its price is low. A market
  that uses much and makes little keeps a large buffer, so its price runs high.
- **Quotes differ by direction:**
  - **the ask** (anyone buys: the hero, households, a maker, a caravan owner) is the effective ask, made in three
    steps:
    1. **pre-tax:** the reference price × (1 + the holder's margin, 0.15 by default) × the quantity, rounded once;
    2. **tax:** the market tax's share of the pre-tax amount, rounded once (section 12);
    3. **gross:** pre-tax + tax.

    The buyer pays the gross, the holder keeps the pre-tax amount, and the tax moves to the treasury: a transfer,
    never made or lost. Households and the hero pay the same way. The tax rate is 0 in phase 2; phase 4's laws set
    it;
  - **the bid** (the hero sells trade goods): the reference price × the wholesale share (0.75), because the hero
    sells as a supplier, capped by the holder's cash. Non-market items keep economy.md's and gear-and-items.md's
    selling, as today.
- **The hero's trades are priced unit by unit, at the margin.** Each unit the hero buys is priced at the reference
  read with that unit already gone (held − 1, then held − 2, ...). Each unit the hero sells is priced at the
  reference read with that unit already added. Buying one and selling it straight back therefore always loses the
  spread.
- **Discounts touch asks only, and never take an ask below the bid.** Trust, a haggle won, the Prices setting and a
  consequence's price effect (`PriceEffect.percent`, which may go down to −100) apply to the hero's ask. They never
  apply to a bid; today's selling applies neither trust nor haggling either (`trade.sell`). After every discount,
  the hero's ask for a market good is floored at 1.05 × the best bid any holder here would pay for the same unit, so
  buying from one holder to sell to another never pays. Each unit is floored on its own bid as a sale of that unit
  alone would be rounded, so buying in bulk and selling back one at a time never pays either. A consequence that
  waives a price (a gift) gives one unit, once, as a story gift: no floor and no tax, and the waiver is used.
  The hero's asks and bids read the market's supply as the world does, the hero's own stall's stock included, and
  the hero pays an event's added tax (a levy) as the households do.
- **A test holds the floor:** for every definition and market state in the scenario worlds, the lowest ask the hero
  can reach here is at least 1.05 × the best bid here.
- **This replaces two of economy.md's modifiers for market goods:** the +25% scarcity and the +20% choked trade. A
  choked road now brings less, which shows in the stock. Offers that are not market goods keep both.
- **Selling moves the price.** A sale adds to the holder's count and so to the market's sum, so the next sale is paid
  less: a trade run's margin narrows by itself (section 20).
- **Starting stock:** at launch or at the upgrade, every retail holder starts at its share of the market's target,
  minted (section 4), and makers start empty. A new town is never empty, never over its storage, and never at its
  highest prices. A holder that is new to the world later starts the same way, with its stock and cash brought in
  from the outside account.
- **The seller says why** from the market's state ("no ore's come up the pass"; "harvest's in"), given to the
  speaker as facts, never invented by the model.

**Since the Vesper-9 playtest (2026-12-22):**

- **Barter** is one deal (`rules/economy/trade.swap`): the sale, then the purchase, with the difference in coin. If
  either half is refused, nothing changes. For a thing no one here sells, the exchange is an offer put to the person,
  not a sale for coin.
- **A trade with nobody here** (the seller is elsewhere, or their day is over) is said by the game alone and takes no
  time. A seller asleep where they trade is woken, and the line says so.
- **A purchase "from" a named seller** is of what that person sells. A kind of goods ("something to eat") lists that
  kind, cheapest first, with who sells it.
- A district's market is named after the district, not after its anchor building.

## 10. Caravans

- **A route** joins two markets along the world's roads (maps.md), with its days of travel and its danger: the
  highest pressure severity among the creature pressures of the regions it crosses, 0-100.
- **A caravan** (`world_economy.caravans[id]`, its id `caravan:<owner>:<origin>:<destination>:<departure day>`, and
  a serial if one owner sends two the same day) has:
  - its owner (a holder or a treasury);
  - its route, origin and destination;
  - its departure day and its expected arrival day;
  - its capacity, in bulk (section 20);
  - its load (definition counts) and its cost basis: what the load cost, a record for the owner's accounts, not coin;
  - its travel purse: coin carried for tolls and guards' pay, moved into it from the owner's account at departure;
  - its state: `travelling`, `waiting`, `returning`, `arrived` or `lost`;
  - its scheduled loss day, or none.
- **Its life:**
  1. **Dispatch.** An owner sends a caravan when three conditions hold:
     - a good it can buy at the origin is held there above 1.5 × the origin's target for it;
     - that good is short at the destination, below 0.5 × the destination's target;
     - the route is open, and the owner has the cash and the will (below).

     The load is the least of four limits: the origin's holding above its target, the destination's shortfall up to
     its target, what the owner's cash can buy, and the caravan's capacity. A caravan's capacity is 300 bulk by
     default; a world may give each kind of owner its own. `trade_access` sets how many journeys an owner may start
     on a route in a week, so better trade means more caravans, never a bigger one.
  2. **Departure.** The owner buys the load from the origin's retail holders at their asks. The goods leave the
     origin's counts that day, and the coin moves to the sellers. The travel purse moves into the caravan.
  3. **Travel.** The goods are in no market while the caravan travels, only in the caravan. Tolls and guards are paid
     from the travel purse.
  4. **Arrival.** The load is sold to the destination's retail holders at the wholesale price, up to their cash, and
     the goods enter their counts. What they can't afford stays in the owner's retail stock there, counted in the
     market's supply and sold like any holder's (section 5). The travel purse returns to the owner's account.
  5. **Loss.** On the scheduled day, the load and the travel purse are gone. The goods leave the world; the purse's
     coin is sunk (section 4). The coin paid for the load stays with the sellers, and the owner's loss is the cost
     basis, as goods.
- **The loss scale.** At departure, each day of the journey has a loss chance of `danger / 100 × 3%`, halved if the
  owner pays guards (from the travel purse). The loss day is rolled then, seeded by the caravan's id, so it is a
  scheduled date and not a daily roll (section 21). A 6-day route at danger 80 loses about 14% of caravans unguarded and about
  7% guarded.
- **An owner's will:** after a loss, the owner sends nothing on that route for 7 days per loss in the last 60 days. A
  route that loses often goes quiet, and its destination runs short: that is the story.
- **A blocked route** (a pressure, a law, a story effect) stops departures. A caravan travelling on it waits where it
  is for up to 3 days, then turns back. A returning caravan arrives at its origin, and its load goes back into the
  owner's retail stock there. Rerouting is out of scope for now.
- **Its loss schedule while waiting and returning:** the loss day rolled at departure stands for the days it already
  covers. When a caravan starts waiting, its loss day is rolled again for the waiting days, the danger being the
  region it waits in; when it turns back, again for the days back. Each roll is seeded by the caravan's id and the
  stage (`wait`, `return`), and becomes a date like the first. A loss day that falls on a day the caravan no longer
  travels (it arrived earlier) never happens. While it waits, only the waiting's loss day counts (rolled from the day
  after it stops); when the road opens, its road loss day and its arrival move on by the days it waited, and it may
  arrive that same day.
- **Meeting one:** a hero on the same road on the same day may meet the caravan itself: encounters.md's "caravan set
  upon" is this caravan, with its real load and owner. Helping it brings the load in, saves the owner's coin, and
  earns their regard and a reward from their account. A caravan saved once is not set upon again on that journey.

## 11. Seasons, market days and events

- **Seasons** (`world/environment_calendar.py`'s `season_id`) scale makers' output. A world marks which goods are
  seasonal, or its genre's defaults do (`food` from farmland: much at harvest, little in winter). A world with no
  seasons makes the same all year (Q-238).
- **Market days:** a town's market day (weekly; its weekday named by the world or derived from the town's id, section
  8) brings the surrounding villages' surplus in. This is a second kind of dispatch, beside section 10's: villages
  within a day's road send their makers' and holders' stock above their target to the town on its market day,
  without waiting for a shortage there. These caravans leave the evening before and arrive that morning (step 2), so
  stock rises and prices ease. They have section 10's life, capacity and losses. **Fairs** (a few a year, on the world's dates) bring caravans from the outside account with goods not
  made anywhere near.
- **Economic events** (a closed list): `bad_harvest`, `good_harvest`, `mine_collapse`, `plague`, `war_levy`,
  `trade_war`, `boom`, `strike`, `fire`, `unrest`. Each has:
  - its effects on makers, demand, routes, accounts or laws, each bounded;
  - its scope: a settlement, a region or the world;
  - its duration in days.
- **Where events come from:**
  - pressures past a threshold raise their fitting event: the economy reads the pressures as they stood at the turn's
    start, and any chance is rolled with a seed keyed by the campaign day and the event's kind and scope, never by
    the turn (section 21);
  - each season's chance of a bad or good harvest is rolled at the season's start and scheduled;
  - long shortage raises `unrest` (section 7);
  - the game master proposes one (section 17).

## 12. Treasuries, laws and levies

- **Treasuries** are accounts (section 4) for the world's groups and settlement councils. They hold starting cash by
  size and class, raise it by levies, and spend it on wages (guards), bounties, repairs and the caravans they run.
  A broke guild posts no bounties and its caravans stop.
- **Law kinds** (a closed list; the world's rows, per faction claim or per settlement):
  - `market_tax`: a share of each retail sale's pre-tax amount, added to the buyer's gross and passed by the seller
    to the treasury (section 9's three steps);
  - `customs`: a share of a load's worth at a claim's border, paid by whoever carries it;
  - `licence`: trading in a city's market needs one, bought from a guild;
  - `ban`: a group or definition is contraband here;
  - `embargo`: no trade with a named faction's markets;
  - `monopoly`: only a named holder may sell a good here.
- **Customs posts** stand where a road crosses a claim's border, as their own wayside (encounters.md's toll, grown):
  declare and pay, or smuggle (section 15).
- **A faction's laws change with its fortunes,** as events: a `war_levy` raises a tax, a `trade_war` sets an
  embargo.

## 13. The hero's livelihood

- **Work** (`work` mechanic): hands for an employer who needs them, paid from the employer's account.
  - **Openings** are real: a maker short of labour (its households too few for its size), a harvest, a caravan
    loading, a treasury's repairs. Each opening has a number of hours on offer that day.
  - **Hours** run on the clock, and needs rise as with any day. At most 10 hours of paid work a day.
  - **The wage** is the market's hourly wage by class (section 16), within the level's budget band for an hour. A
    check by the work's kind raises it. The opportunity cost is the day.
- **Hauling contracts:** carry goods from one market to another by a day, written by code from a shortage and a
  surplus (section 17), as a quest of one step (`reach` with `give`). The hero is entrusted the goods against a
  deposit of the load's worth at the curve's ceiling bid (the wholesale share × the widest upper bound the Trade
  margins setting allows × base price × units), which no market can outbid even after the setting changes, so
  keeping and selling them never pays.
  A contract's load is sized so its deposit is at most the hero's coin, so early contracts carry staples. Paid by the
  destination holder's account on delivery, with the deposit returned; on failure the deposit goes to the goods'
  owner.
- **Bounties** for a pressure's creatures (today's pressure quests), paid from a treasury's account. No treasury cash,
  no bounty.
- **Gathering:** foraging (needs.md), and materials gathered at sites by the site's kind (ore at a mine, herbs in a
  forest), at most a day's yield per site and day, sold or crafted.
- **Trade runs** (section 20), **crafting** (section 14), **property and business** (section 19).

**Since the Vesper-9 playtest (2026-12-22):**

- "What work is there for pay?" is answered by the rule: who takes on hands here, for how long and at what wage
  (`livelihood.told`). Work goes to the workplace the line names, or is refused with what is open.
- **Balance, not changed:** four hours pay about 5 credits in Vesper-9, where a meal is 3, or 7 while the roads choke
  trade. Two shifts can leave the hero as hungry as before.

## 14. Crafting

- **Recipes** have:
  - inputs: exact definitions, or groups where the recipe says so;
  - a station: a forge, a workbench or an alchemist's table, rented as a provider's service by the hour, or the
    hero's own holding;
  - hours;
  - a check by the craft's kind.

  The output is a definition at a level. gear-and-items.md makes its numbers (kind, level, rarity, properties), and
  the check moves its rarity one step up or down.
- **Where recipes come from:** a closed list of recipe shapes per output kind (code); the world's named recipes; and
  recipes taught by people, for coin or a favour (Q-235).
- **Asked what can be made** ("what can I make here?", or a craft of something unknown), the game answers from the rules:
  the things this place's stations and the hero's level allow, each with the goods it takes. No one present is asked.
- **Limits are the economy's:**
  - inputs are bought at the market's ask;
  - the station's rent and the hours are costs;
  - the output sells at the market's bid, which falls as the hero sells.

  Crafting pays where inputs are cheap and outputs dear, and stops paying when the hero floods the market. Within a
  level, a recipe's output value never exceeds its inputs' value by more than the level's band for a recipe (the
  balance simulation's gate).

## 15. Crime economy

- **Contraband:** a group or definition banned in a place (section 12). Black markets (a holder with the
  `black_market` service, found by asking the right people or by a check) deal in it at a premium.
- **Stolen goods:** an instance taken by theft carries `stolen_from`. Honest holders refuse it once the theft is
  known (word travels as a rumour), and fences buy it at a low share.
- **Smuggling** past a customs post or a city gate is a check against the post's watch (stealth, deception or a
  bribe from the hero's purse to the post's treasury). If caught:
  - the goods are seized and go to the treasury;
  - a fine is due;
  - the guard's regard falls.

  A second offence known to the faction posts a bounty on the hero (Q-232). "Known" means the post's report reached
  the faction, as a rumour or by the guard's own word.
- **Crime has its holders:** a smugglers' ring or a thieves' guild is a group with a treasury and caravans that avoid
  the posts.

## 16. Districts and classes

- **Wealth classes** (a closed list): `poor`, `common`, `prosperous`, `rich`. Every settlement and every city world's
  district has one (Q-240): authored, or set by generation from its description; `common` by default.
- **What a class sets (phase 2):**
  - households' starting cash and demand for `luxury`;
  - holders' starting cash;
  - wages;
  - the price level of services: lodging and meals, 0.6, 1.0, 1.5 and 2.5 times the base for poor to rich.
- **What it adds later (phase 8):**
  - what holders stock (luxury in the rich district, second-hand goods in the poor quarter);
  - people's class (their profile, real-people.md): what they can pay for a favour, and how a coin offered lands;
  - needs.md's provisions and lodging read the district's class.

## 17. Economic story

- **The writers are told the economy as facts:** the game master (`direction`), the director, the story writers and
  the act writers hear the shortages, booms, ruined holders, closed routes and active events in the hero's region.
  They may describe these facts and build on them. They never set a count, a price, a duration or an effect.
- **Shortages raise contracts and quests** the way pressures do (`rules/pressures.py`), with limits:
  - only for a shortage in the hero's region or on their known roads;
  - only with a fitting giver present;
  - at most one open shortage quest per region and two in all;
  - a cooldown of 7 days per market and group.
- **The game master may propose an event** from section 11's list (Q-236): at most one per world per week, checked by
  code (a fitting scope, bounded effects, no event already running there) and then run by code. Pressure-driven and
  seasonal events are separate from this limit.
- **Price news travels as rumours with a source and an age.** "Salt is cheap in Valecourt" carries:
  - the market and the day it was seen;
  - the price seen then;
  - its teller.

  It is told as the past ("was cheap, a week ago"), and its weight falls with its age. On arrival, the hero finds
  the market as it is.
- **The narrator's price and shortage claims** are checked against the market (the claim ledger, Q-14: by subject).

## 18. Credit and debt

- **Lenders:** a holder with a `loan` service (a moneylender, a temple, a guild) lends up to a share of its cash.
  Interest is per week and the loan is due by a day; the terms come from the lender's kind and the hero's standing.
  Interest is computed exactly and kept as a remainder in thousandths of the smallest unit on the loan; whole units
  are added to what is owed (section 4's rounding rule).
  The game master may set a debt's terms for a person it invents, within the same bounds.
- **What they say of it:** a lender's plan for a line holds their terms, or the debt open between them and the hero,
  so asked about a loan they say what the rule would do.
- **Borrowing, paying back and lending** are all the `lend` mechanic (section 23).
- **Late** (Q-233), in steps the hero is told:
  1. due day missed: interest continues and regard falls;
  2. 7 days late: a first notice;
  3. 14 days late: a second notice, naming what will be taken;
  4. 21 days late: collectors (an encounter on the road, a person in town);
  5. 28 days late: seizure.
- **Seizure** takes collateral in a fixed order, valued at the market's bid, until the debt is met:
  1. coin;
  2. trade goods carried or stored;
  3. holdings (section 19).

  It never takes gear the hero is wearing or quest items. What is left unpaid becomes a bounty posted by the
  lender's group. Debt never kills (as journeys never do, Q-85).
- **People's debts:** made and authored people may owe each other (a profile's debt). The hero can pay, collect or
  forgive one, as a story hook.
- **The hero may lend** to a person or a holder who asks for a loan (a holder short of working capital, a person with
  a debt), on the terms the hero proposes within the lenders' bounds (interest at most the lenders' highest rate,
  a term of 7 to 90 days). The borrower accepts or refuses by their need and their regard for the hero. The day's
  rule repays it from the borrower's account, or not: the risk is real, and an unpaid loan to the hero follows the
  same notices, with the borrower's goods as collateral. A holder's debt counts in its working capital, so owners'
  draws never take the coin it owes (section 6).

**Since the Vesper-9 playtest (2026-12-22):**

- **Coin given** ("I give my mother 5 credits") is a gift, not a loan. Coin handed to someone the hero owes, in words
  of a debt, repays it.
- "What do I owe?" lists debts with what the hero owns. Lending to someone elsewhere says where they are.

## 19. Property, business and shares

- **Renting:** a room by the week at an inn (today's nights, grown), a house by the month: storage that stays put, a
  place to rest, a station for crafting. Rent moves from the hero to the landlord's account.
- **Buying:** a house, a stall or a workshop, from a settlement's sellers of property, at a price set by size and
  class. It becomes a holding (`world_economy.holdings`) with upkeep and taxes.
- **A business** is a retail holder the hero owns, funded from the hero's purse (a transfer). The hero stocks it and
  sets its margin, from 0 to 0.40 (never below cost). It sells in the day's demand step at its effective ask, competing with the other holders (sections
  5 and 8), and pays a hired hand's wage, its upkeep and its taxes in the settlements step. Its takings go to its
  account. The hero draws the takings, and a return reports what it sold (Q-234). It earns because the market buys
  from it, and loses when nobody does. No cap on returns does the balancing; the balance simulation's purse band
  checks the result.
- **Shares:** a stake in a caravan or a holder's business is a claim on that entity's actual result. Each settled
  day pays the hero's share of its profit, or takes the share of its loss from the stake. A lost caravan loses its
  stake.
- **Risk is real:** a fire, a theft, a trade war or a lost caravan costs the hero's stake.

## 20. Trade runs and carrying

- **Trade goods can be carried for profit** (Q-226). The margin is the destination's bid less the origin's ask, less
  tolls, customs and the days on the road. It narrows as the hero sells (section 9), and it is wider on dangerous
  routes, because fewer caravans run them.
- **Gear and consumables keep gear-and-items.md's rule:** a sale never pays more than `price_fraction` of the cheapest
  offer anywhere. The rule applies to every definition not of kind `goods` (section 24).
- **Carrying** (Q-229), from phase 2, when the hero can first buy trade goods. The pack has no limit (Q-216), which
  would make any gap pay. Trade goods have bulk:
  - the hero carries up to 10 bulk by hand;
  - a pack animal adds 40, a cart 150, and a vehicle its own figure (in the world's word: a mule, a hover-cart),
    bought or hired from phase 2. Both are items of the hero, not market goods, so they have no bulk of their own:
    each village, town and city has a derived animal seller (`animals:<settlement>`, apart from the retail holder of
    the `livestock` group) that sells and hires them with per-offer stock, like gear. First values, in internal
    units: a pack animal 150 to buy or 5 a day to hire, a cart 300 or 8 a day; upkeep 2 a day for an animal and 1
    for a cart, paid to the market's food holder where the hero spends the night in a settlement, else to the sink
    as "upkeep on the road";
  - a pack animal and a cart slow travel by a share and cost upkeep.

  Gear, consumables and other items stay without limit.
- **Bulk per unit,** first values for derived goods, by group: `food`, `drink`, `cloth`, `tools`, `arms`,
  `medicine`, `luxury` and `materials` 1; `fuel`, `metal` and `armour` 2; `timber` 3; `stone` 4; `livestock` 0
  (a herd walks). An authored good names its own.
- **A loaded hero is a target:** the chance and size of bandit encounters weigh the load's worth.

## 21. Advancing the world: exact, then fast (Q-230, Q-245)

- **Every market advances every day** (Q-225). The day's rule covers every day from the last day advanced up to
  today.
- **The contract:** given the same inputs, advancing n days at once gives exactly the same economy, ledger and notable
  moves as n single-day advances, bit for bit. A test enforces it on seeded worlds. There is no move toward
  equilibrium.
  - **Inputs are read as they stood when the world tick began** (after the hero's action and the body step,
    `session/turn/run.py`) and held for every day of the batch: route danger and
    pressure severities (the causal runtime ticks pressures at most 12 times a turn, scaled by a turn-keyed roll,
    `world_tick.py`, so a 60-day rest and sixty one-day turns move pressures differently), the hero's location,
    laws and settings. The equality is of the economy's own advance given those inputs; how the causal runtime
    advances is its own contract.
  - **Every seed in the economy is keyed by the campaign day** (and the entity), never by the turn.
- **What makes that possible:**
  - **Chance is scheduled.** Caravan losses (rolled at departure), seasonal harvests (rolled at the season's start)
    and event durations become dates. A day holds no roll whose outcome depends on how the days were batched.
  - **Transitions are dates:** arrivals, departures, losses, market days, fairs, the season's turn, events' starts
    and ends, loans' due and notice days, laws' expiry.
  - **Between transitions, the day is still not linear.** It is deterministic, but each day depends on the state
    the day before left: prices follow stock through the supply curve, the cheapest seller changes as stocks fall,
    and production, substitution and storage turn on thresholds. A shortcut over several days is allowed only where
    its arithmetic is proven to reproduce the daily loop exactly: integer rounding, remainders, account balances,
    prices, the ledger and the notable moves. A likely first case is a market whose stock and cash stay inside the
    curve's flat ends and whose demand is fully met. Anything else runs a day at a time.
  - **Where no exact shortcut exists, the rule runs day by day.** Speed comes second; the first build may run every
    day as a plain loop, with the shortcut added once the equality test exists.
- **Story outcomes survive a long absence.** The notable moves carry their day, so a 60-day absence still shows the
  caravan lost on day 35, the harvest on day 40, the shortage from day 45 and the unrest from day 52. The hero
  hears them on return as news and rumours, in order.
- **Changes carry deltas, not the section.** `EconomyAdvanced` carries the day range and, per market, the counts,
  cash and remainders that changed, plus caravans added, moved or removed, counters, the ledger's totals for the
  range, and the notable moves. The reducer applies them, which keeps the turn log small.
- **Storage and size.** `world_economy` is its own top-level document part (Q-13's document in parts,
  `foundation/persistence/document_parts.py`). A part is stored whole, so the whole section is rewritten on every
  turn that writes it: a turn that crosses a day, and a turn whose trade or payment touches a holder (a purchase, a
  sale, a room, a meal, a service). It is kept bounded:
  - the ledger keeps running totals plus 30 days of rows (section 4);
  - notable moves keep the last 60 days;
  - the outgoing-flow window keeps 28 days per market and definition;
  - holders store only the definitions they deal in.

  Estimated size: Aurelia about 12 markets × 6 holders × 15 definitions, about 1,100 counts and 60 KB; a 40-market
  world about 40 × 8 × 20, about 6,400 counts and 350 KB. The cost gate (section 26) measures the write on a day's
  turn and on an ordinary trade turn.
- **Idempotent.** The section keeps `last_day`. The rule advances only the days after it, and the reducer refuses an
  `EconomyAdvanced` whose `from_day` is not `last_day + 1`. A repeated tick, a retry or a save and load can never
  run a day twice.
- **Budgets** (an ambition, gated but second to correctness):
  - a day under 20 ms for Aurelia (about 12 settlements × 60 goods);
  - a day under 100 ms for a 40-settlement world (40 × 150);
  - 90 days caught up within 3× a day's budget once the shortcut exists;
  - before the shortcut exists, the catch-up runs within a turn's latency budget, or the long rest's turn shows "the
    world moves on" while it runs.

## 22. Settings

Three new Settings rows (settings.md):

- **Economy activity:** how many caravan journeys an owner may start in a week, and the chance of the events that
  are rolled (the season's harvests, and the events pressures raise). It does not move the game master's proposals,
  which keep their own limit (section 17), nor events an act or a consequence sets. Shaped like World activity;
- **Trade margins:** the price curve's bounds (narrow, normal, wide);
- **Law:** how hard customs and guards look (lax, normal, strict).

Each is bounded by the world's authored values. Hardcore only makes things harder, as for every setting (settings.md,
Q-46 to Q-48).

## 23. What is stored, mechanics and changes

- **World model** (`world_model.economy`), authored or derived and folded at launch:
  - currency, goods groups' definition lists, trade goods;
  - settlement profiles, holders, routes;
  - laws, recipes, market days and fairs, classes;
  - lenders and property for sale.
- **What exists today, and how this fits it.** `foundation/state/sections.py` already has an `EconomySection` with
  paths `merchant_state`, `economy_state`, `trade` and `active_services`:
  - `economy_state` holds setup data (`session/new_game_settings.py`) and the world tick replaces it whole. This plan
    leaves it alone and never writes it;
  - `trade` holds the trade ledger (`TradeRemembered`, read by `trade.dealings_with`) and offers' stock
    (`StockTaken`). Phase 2's upgrade moves the ledger into `world_economy.ledger.dealings` and folds market goods'
    offer stock into holders' counts. Non-market offers keep `trade.stock`;
  - the new section is `simulation_state.world_economy` (not `economy`, to keep it apart from `economy_state`). It
    joins `EconomySection.PATHS`, so `CHANGE_WRITES` can name it (`src/tests/unit/rpg/test_mechanic_owners.py`).
- **Simulation state** (`simulation_state.world_economy`, keys named once in `sections.py` and `access.py`):
  - `last_day`;
  - `holders`: per holder, its owner, its counts per market, cash, the day's reserve, remainders (making and
    spoilage), staffed positions, will per route, and its `person_id` once a person takes it over;
  - `households`: cash and remainders per market and class;
  - `treasuries`, `caravans`, `events` (active and scheduled), `loans`, `holdings`, `contracts`;
  - `counters`: shortage days per market and group;
  - `ledger`: running totals per category, 30 days of rows, and the hero's dealings (today's trade ledger, moved in);
  - `notable`: the last 60 days' notable moves.
- **Mechanics** (`PipelineMechanic`, `MECHANIC_OWNERS`): `work`, `craft`, `lend` (borrow, repay, lend) and `own`
  (rent, buy, stock, sell a holding). Trading, hauling (a quest), smuggling (travel with a check) and gathering
  (provision) stay where they are.
- **The day's rule is a tick owner,** not a mechanic: `economy_day` joins `TICK_OWNERS`
  (`test_mechanic_owners.py`), as the world tick's other daily rules are.
- **Changes** (`CHANGE_WRITES`):
  - `EconomyAdvanced`: the days, as deltas;
  - `MarketGoodsMoved`: the hero's purchase or sale moving a holder's count and cash, in place of `StockTaken` for
    market goods;
  - `HolderOpened`: a made or invented seller's account opened and funded from its households (section 5);
  - `WorkDone`, `ItemCrafted`, `LoanChanged`, `HoldingChanged`, `LevyPaid`, `GoodsSeized`;
  - `EconomyEventProposed`: the game master's proposal, checked.
- **Document versions:** one per phase that changes the stored shape, likely every phase from 2 to 8 (phase 5 adds
  `contracts`, phase 6 `events` and the rumours' source and age); phase 1 changes none. Running campaigns gain
  their economy at the upgrade (Q-237). The upgrade is deterministic and idempotent: the same document upgrades to the
  same economy, an upgraded one is left alone, and the hero's purse and pack are untouched. It first reconciles the
  purse's copies as a load does (`session/campaign_state.py`), so the hero's coin enters the starting world coin as
  one value.

## 24. What this asks of other plans

- **gear-and-items.md** (being built now in its own lane; asked on 2026-12-10 to reserve the kind now, so phase 2
  needs no second kind migration). The first three are built on branch rpg-gear (e52133e316, recorded in
  gear-and-items.md under "As built (phase 2)"): `goods` is a plain kind with no numbers, reached only by an
  authored `kind: goods`; `trade.sell` skips the cheapest-offer cap for it; a goods instance's id is its
  definition id:
  - a kind `goods` in its closed kind list (trade goods: group, base price, bulk, spoilage); today's made sellers'
    plain goods stay `curio`;
  - a definition's optional `goods_group`;
  - its no-profit selling rule scoped to definitions not of kind `goods`;
  - crafted items made through its numbers (section 14);
  - "interchangeable" defined: a definition with no rolled properties.
- **economy.md:**
  - an offer's `market_good`, read from its holder's count;
  - scarcity and choked trade dropped for market goods;
  - asks and bids (section 9);
  - seller cash limits what they buy.
- **population.md:** a made seller is a holder whose offers name market goods; a made person's class; made makers.
- **real-people.md:** a person's class and debts; asks for a maker's missing input.
- **encounters.md:** "caravan set upon" is a real caravan; customs posts; collectors; a load's worth weighs bandits.
- **needs.md:** provisions and lodging read the district's class; foraging feeds gathering.
- **party.md:** hirelings' wages from the hero's purse at the market's wage level, paid to the member.
- **enemies.md:** drops' materials are goods (group `materials`), valued by its loot step.
- **main-story.md and director quests:** writers told the economy; game-written rewards paid from the giver's
  account (section 4).
- **World generation:** section 25.

## 25. World authoring and generation

- **What a world may declare:**
  - currency, trade goods, and each group's acceptable definitions with their weights;
  - settlement profiles and holders;
  - routes' owners, laws and recipes;
  - market days and fairs, classes;
  - lenders and property.

  Every part is optional.
- **What code derives when a world says nothing:**
  - the medieval currency;
  - a trade good per group, in the world's words via generation, or plainly ("Grain"), written as a definition of
    kind `goods` with its `goods_group` (gear-and-items.md reaches the kind only by that authored mark);
  - profiles from the atlas's sizes and sites and the region measures;
  - routes from roads, and holders derived per settlement (section 5); made sellers are non-market holders;
  - no laws but a market tax in towns;
  - recipe shapes by kind;
  - weekly market days in towns;
  - class `common`.
- **World generation** (the next lane, once this plan's data shapes are settled, Q-228):
  - the AI proposes the world's currency from its genre, its goods and specialties, its laws and its districts'
    classes;
  - the author edits them in World Forge;
  - code checks them.

  The bundles get theirs: Aurelia, the starter town, and Vesper-9 (credits, and an economy).

## 26. Gates

- **The economy simulation** (new, `scripts/rpg_economy_sim.py`): a world run one calendar year (360 days) with no
  hero, seeded. It runs
  on each bundle and on six small scenario worlds, each built to test one situation:
  1. a mining town supplying a port;
  2. a settlement with no production and little starting stock;
  3. a town with several merchants competing on margin;
  4. a town whose makers can't get their inputs;
  5. a market whose households run out of money;
  6. a settlement making more than it can store.

  Its bands:
  - **conservation, exact:** section 4's equation holds every day; the ledger reports created, destroyed and crossing
    the map's edge, by category; every split adds up to its whole;
  - the outside account's net flow within ±10% of the world's starting coin a year, a sanity check apart from
    conservation;
  - employment never exceeds a market's labour pool, no employer pays wages it doesn't have, and derived positions
    stay within 0.8 × the pool (section 6);
  - **the loop closes:** in the healthy scenarios and the bundles, households' cash and every holder's cash stay
    within a band of their starting values over the year (no class of account drains or piles up);
  - every `PurseChanged` in a turn names its counterparty (section 4);
  - the hero's lowest reachable ask is at least 1.05 × the best bid, for every market good (section 9);
  - no market's staple group in shortage more than 14 days running outside an event;
  - prices within the curve's bounds;
  - every route eligible to carry goods operates when its conditions hold (a surplus and a shortage, open, an owner
    with cash), and caravan losses track danger.
- **The catch-up equality test:** n days at once equal n single days, on seeded worlds, including stretches with
  arrivals, losses, a season's turn, an event and a loan's due day.
- **Determinism:** the same seed and turns give the same economy section.
- **Idempotency:** a repeated day's change is refused; the upgrade run twice gives the same document.
- **The balance simulation:**
  - the purse band at 100 and 500 turns, with the new livelihoods among the simulated player's choices;
  - a trade-run band: a run's profit per day of travel no more than 2× the level's quest-reward band per day;
  - a crafting band (section 14), and the trades' own (`professions.md`, section 14): a day at the bench, a month on
    the grounds and the days a trade takes, by `scripts/rpg_trades_sim.py` and `scripts/rpg_trades_practice.py`.
- **Cost:** the day's rule within section 21's budgets.
- **The RPG suites, the playthrough suite and the golden**, with the golden's diff explained per phase, and model gates
  when the writers' prompts change (section 17).

## 27. Phases

1. **Currency per world** (section 3): the reader, the moves behind it, the lint rule, the web, Vesper-9's credits.
   Small; can start now, alongside the gear lane.
2. **Working markets:**
   - accounts and the ledger (section 4), including treasuries as accounts, and every `PurseChanged` given its
     counterparty;
   - holders derived at launch and the upgrade, their stock, the provisions stall as a holder, made and invented
     sellers as non-market holders funded by households (section 5);
   - owners' draws (section 6);
   - settlements, households and demand (section 6);
   - making, substitution, remainders, spoilage and storage (section 7);
   - the day's order (section 8);
   - prices, quotes and starting stock (section 9);
   - basic wealth classes (section 16, phase 2's part);
   - carrying limits for trade goods (section 20), with the balance simulation's trade-run band, since the hero can
     buy and sell trade goods from phase 2;
   - labour: the pool, funded positions and output by staff (section 6);
   - exact advancement and idempotency (section 21, the plain daily loop first);
   - the economy simulation with exact conservation, on the bundles and the scenario worlds (section 26).

   This is the first complete milestone; of sections 10 to 20 it adds only section 16's basic classes and section
   20's carrying limits, with pack animals and carts to buy or hire. It waits for gear-and-items' definitions
   (that plan's phase 1).

   **As built (phase 2, 2026-12-10):**
   - The book is `simulation_state.world_economy` (document v33, `session/upgrades/world_economy.py`; a published
     launch founds it at launch). `foundation/state/coin_book.py` owns its accounts and the one `transfer`: copy on
     write, a negative balance refused, named sources (`mint:<why>`) and sinks (`sink:<why>`) counted, and
     `balanced` checks that the world's coin equals the base plus minted less sunk, the hero's purse included.
   - New changes: `MarketGoodsMoved`, `EconomyAdvanced` (refused unless it starts the day after the book's last),
     `HolderOpened`. `PurseChanged` names its counterparty; a test reads every rule and fails on one that doesn't.
   - `rules/economy/markets.py` derives the profile (settlements, households, demand, holders, positions) and the
     market providers; `quotes.py` prices in integer thousandths; `world.py` is the day in section 8's order;
     `carrying.py` holds load, carriers, hires and upkeep; `market_trade.py` the hero's side (stall draws, rewards
     paid by their giver, payees). `scripts/rpg_economy_sim.py` runs the bundles and six scenario worlds through
     every band of section 26 (about 1 ms a day).
   - Where it differs from the text above:
     - the trade dealings the hero remembers stay in `trade.ledger`; the book keeps balances and moves;
     - extraction output per size is a first value (`figures.EXTRACTED`), and "nearby" a forest or mine means the
       same region;
     - a maker with no funded position still makes what the retail stalls lack (up to its share), so a market with
       no labour pool left doesn't empty;
     - the weekly recompute of positions comes with phase 3 (with no trade flow yet they don't move);
     - a toll is sunk (the road's owners come with phase 4) and a fine paid to the settlement's treasury;
     - a made or invented seller's working capital is the worth of its shelf;
     - a hire lasts through the next day; upkeep the purse can't pay is waived, not owed (credit is phase 7);
     - a pack animal slows travel by a tenth, a cart by a quarter;
     - wealth classes set luxury demand, wages and the service price level; holdings by class wait for phase 8.
3. **Roads and trade:** routes, caravans and their life (capacity, travel purse, scheduled losses including waiting
   and the return), owners' will, blocked routes, the caravan encounter; the trade-dependent self-sufficiency table
   (section 6); trade runs.

   **As built (phase 3, 2026-12-10):**
   - `rules/economy/routes.py` derives the routes with the profile (`world_model.economy.routes`): the shortest way
     along the world's roads from one settlement's places to another's through no third settlement, its days (a
     started day for each day of road), regions and roads. `conditions` reads how each stands once a turn: danger
     (the highest creature pressure of its regions), open (a road marked `blocked` or `locked`, or a creature
     pressure at 90 or more, closes it) and journeys a week by the origin region's `trade_access` (2 at 50).
   - `rules/economy/caravans.py`: section 10's life, in the day's steps 2 and 8. A caravan is an account in the
     book's `caravans` part (its travel purse); its loss days are rolled at departure for each stage (`go`, `wait`,
     `return`); a lost one's purse is sunk as `caravan_lost`, the day's row in the ledger showing it. `CaravanSpared`
     is new.
   - The caravan encounter: others' fight of people against creatures, met on a road a caravan travels that day,
     is that caravan, told with its load and destination; helping its people win spares it, and its owner pays a
     tenth of its load's cost from its account. A fight of people against people is no caravan.
   - A loaded hero is a target: a load's worth at base prices raises a hostile band's chance (doubled at 500) and
     adds to what the toll is a fifth of.
   - Where it differs from the text above:
     - **owner:** the origin's retail holder of the good's group. It takes its own stock above its share and buys
       the rest from the origin's makers' kept stock at the wholesale price, so the origin's stalls stay at their
       targets; "held there above 1.5 times the target" reads storage held (makers' kept stock included);
     - **arrival:** the destination's stalls pay unit by unit at the wholesale share as the load fills the market,
       not all at the shortage price read before;
     - **self-sufficiency:** a settlement with no route keeps phase 2's rule. A town or a city makes at least its
       demand less what its villages and hamlets spare it, each sharing its surplus among the towns it reaches, so
       it buys all they spare and is not starved where the map has too few villages;
     - **goods received by route:** a village or hamlet uses what a neighbour makes only as far as the staples it
       spares the towns pay for (`TRADE_BALANCE_K`). Its households buy those goods by their cash against where it
       started, from a quarter to four times (`RECEIVED_*_K`), which keeps trade from draining one side;
     - **departures** go round the routes, starting one further each day, so no road always fills a shortage first;
     - **outgoing flow** (section 9's target) is counted in the ledger by route but not yet added to targets;
     - **notable moves** keep lost and turned-back caravans; departures and arrivals are counted in the ledger;
     - the hero buys from the stalls present; a caravan owner's unsold load counts in the market's supply (prices
       read it) but is sold to households only.
   - The simulation's "villages feed a town" scenario runs a town and three villages a year with one road at danger
     60: about 1,000 caravans, every route used, losses only there, every band held. "Caravan losses by danger"
     checks section 10's scale (14% and 7% at danger 80 over 6 days).
4. **Law and public finances:** levies, customs posts, licences, bans, embargoes, monopolies; treasury positions,
   and treasuries spending on wages, repairs and caravans.

   **As built (phase 4, 2026-12-10):**
   - `rules/economy/laws.py` keeps the closed list of kinds. A world writes its rows in `economy.laws` (each in a
     settlement's `place` or a `region`; `world_play_sections.EconomyLaw`), folded into the world model as
     `economy_laws`. At derivation (`markets.derive`) each row is checked against the markets, a row that doesn't
     hold is dropped, and the rest become the profile's `laws`. A world that writes none has a 5% market tax in every
     town and city. A market's faction is the group of its `watch` row, kept on its place.
   - **Market tax:** every retail sale in the day (households' and makers' buying) pays the gross, and the seller
     passes the tax to the market's treasury. The hero's price for market goods includes it; the trade line says
     how much of it is the tax, and the holder passes it on in the trade's `MarketGoodsMoved`.
   - **Treasuries:** a taxing market's treasury employs its watch and clerks (`guards`: 1% of households) like a
     holder, staffed from the labour pool and paid with the payroll. It starts with 30 days of their wages and keeps
     60; over that it pays for repairs (to its households) at the day's draws. A faction's treasury (customs) spends
     all it holds on its markets' households by their size, or keeps it if it has none. Where a route needs guards,
     the origin's treasury pays them when what it holds over its reserve covers them, else the owner does.
   - **Customs:** a caravan pays at departure for each region its route enters other than its origin's, on its
     load's worth at base prices, to `treasury:<faction>`. The hero pays on arrival at a place in another region
     with a customs law (`laws.hero_customs`, from `session/turn/travel._leg`), on the trade goods carried.
   - **Ban:** the good is taken out of the market at derivation (no stall, no demand, no caravan); selling it to a
     holder there is refused as banned. **Monopoly:** only its holder deals the good there, and no other owner's
     caravan carries it there. **Embargo:** no caravan runs between the two factions' markets.
   - **Licence:** bought from the market's clerk with the hero's first trade of its goods there, refused when the
     purse can't cover it; kept in the book's `licences` (`LicenceBought`, new).
   - Where it differs from the text above:
     - the clerk is a phrase, not a provider: the licence is bought with the trade, not offered on its own, and it
       never runs out;
     - customs posts are not their own wayside yet; the hero pays on arrival, and what the purse can't cover is
       waved through until smuggling (section 15) gives the choice to declare or smuggle;
     - a caravan pays customs once, going out; its return pays none;
     - laws changing with a faction's fortunes (`war_levy`, `trade_war`) wait for phase 6's events, and the Law
       setting for phase 8;
     - treasuries run no caravans of their own; bounties come with phase 5;
     - World Forge has no editor for the laws yet: a world writes them in its canon, and the editor keeps them.
   - Found by the production golden and fixed here (phase 2's): a market's stalls and animal seller stood anywhere in
     their settlement, so "buy a drink" in an inn bought the market's cask. They now stand at the market place
     (`stands`), the provisions stall alone serving anywhere in the settlement, and the derived drink and medicine
     goods are named as wares ("Cask of drink", "Crate of medicine").
   - The simulation reports what each world levied and holds a new band: in a healthy world every taxing market's
     treasury ends able to pay a day of its watch. All bands held.
5. **Livelihoods:** work, hauling contracts, bounties from treasuries, gathering; crafting.

   **As built (phase 5, 2026-12-10):**
   - **Work** (`work` mechanic, `rules/economy/livelihood.py`): the openings are the market's makers with positions
     and, where it keeps a watch, its treasury (repairs), each for up to 4 hours a day while its cash covers the
     wage. The wage is the market's daily wage over an 8-hour day, at most the level's quest reward over 10 hours.
     A d20 and the better of Strength and Dexterity against a moderate difficulty pays half again on a strong result
     and a quarter less on a failure. At most 10 paid hours a day (`WorkDone`, new, keeps the day's hours by
     employer in the book's `work`). The hours pass on the clock.
   - **Gathering** (a `provision` kind, `gather`): at a mine or in a forest or grove, a Wisdom check finds 3 units
     of the `materials` group (4 on a strong result), once a day a site (`Foraged`, kind `materials`).
     Replaced by the stands of [professions.md](professions.md), section 8.
   - **Bounties:** a pressure's quest names a treasury as `payer` (`livelihood.bounty_payer`): its settlement's,
     when it holds the reward; else the richest that does of the settlements in its region or a road away (a village
     keeps no tax, so its market town's council pays for the creatures on its roads); else, for a settlement that
     levies no tax and so is never broke, the world's (minted). Otherwise there is no bounty. A campaign without an
     economy, or a giver in no settlement, pays from the world, as before. A treasury pays a bounty only as far as
     its cash goes: no one else pays a faction's bounty, so the rest is not minted, and the hero is told what was
     paid. Rewards ending in one step share their payers' cash.
   - **Hauling** (`rules/economy/hauling.py`, a consequence step after the pressures' offers):
     - **Offered** where the hero stands in a market with a merchant, trader or clerk present. The good must be
       held above 1.5 times its target here and below half its target in a neighbour along an open, unembargoed
       road. One haul is open at a time, and at most one a week for each market and group.
     - **The load** is the least of the surplus, the shortfall, what the seller holds, the hero's carrying room and
       what their purse can stand surety for.
     - **The surety** is the load at the curve's ceiling bid, so no market pays more for it. It is kept by a contract
       account (`contracts`, a new part of the book; `ContractTaken`, `ContractSettled`, new).
     - **The deadline** is the road's days plus a spare day.
     - **On delivery** (at the destination, holding the load: a `hold` step now takes a `count`), the destination's
       retail holder buys the load from its seller at its bid. It pays the hero the fee, the larger of 10% of the
       load's worth there a day and a day's wage a day, and the surety comes back. A buyer short of cash pays what
       it has.
     - **A haul failed, run out or given up** forfeits the surety to the seller. An offer no one takes lapses after a
       day.
   - **Crafting** (`craft` mechanic, `rules/economy/crafting.py`):
     - **What can be made:** any definition the world knows (sold, carried or authored) that isn't unique, by a
       recipe shape for its gear family: weapons, armour, shields, helms and jewels at a forge; cloaks and tools at a
       workbench; potions, herbs and bombs at an apothecary's table; food and drink at a kitchen hearth.
     - **The inputs** are groups of goods worth 80% of the output at base prices (at the hero's level), so the
       output never beats its inputs by more than a quarter. A recipe needing a group no market of the world trades
       can't be made; gathered materials always can.
     - **The station** is a provider here who repairs or upgrades (forge, workbench), or whose role fits (a smith, a
       tailor, an apothecary, a cook or innkeeper). It is rented at twice the hourly wage for the recipe's hours.
     - **The check:** a d20 and the better of Intelligence and Dexterity against a moderate difficulty. A strong
       result makes it a rarity better, a result 5 short a rarity worse, never below common.
     - "Make something" with no thing named asks what.
   - Where it differs from the text above:
     - recipes are the code's shapes only: the world's named recipes and recipes taught by people (Q-235) come with
       World Forge's recipe editor; inputs are groups, never exact definitions;
     - checks are attribute rolls; work and craft kinds have no skills of their own yet;
     - openings are makers and the treasury: no harvests or caravan loadings as their own openings;
     - a site yields the one `materials` group (no ore against herbs);
     - a haul ends at the destination holding the load, not with a `give` to a person (the buyer is a stall);
     - no station of the hero's own until holdings (phase 7).
   - The intent prompt names the two new families and the `gather` provision (version 13); the prompt golden is
     re-recorded. The intent model gate has not been run for this change.
   - The simulation adds the livelihood bands on every fixture: a day's paid work at most the level's quest reward a
     day, and every makeable recipe within its inputs' band at levels 1, 5 and 10. All bands held (12 recipes are
     makeable in the fixtures' worlds).
6. **The living economy:** seasons, market days, fairs, events; the economic story (writers told, shortage quests
   with limits, the game master's events, aged price rumours).

   **As built (phase 6, 2026-12-10):**
   - **Seasons** (`world.py`'s calendar): a world's seasonal groups (`economy.seasonal` in a bundle; else `food`
     where food is traded, none in a world set in the future) are made at a season's share: early spring 0.9,
     spring 0.95, summer 1.05, early autumn 1.15, late autumn 1.0, winter 0.95, over the world's year (360 days, or
     the calendar's). The plan's harvest-to-winter swing (0.6 to 1.7) left staples short for weeks in the
     simulation with no granaries to carry a harvest over, so the swing is gentle until stores exist.
   - **Market days:** a town's weekday is derived from its id. On its eve, villages within a day's road send the
     town what they hold over their target of the groups the town wants and the village itself does not receive by
     caravan, only where the town pays more. A load is the least of the village's surplus and the town's gap, the
     gap counting everything the town holds and everything already on its way. Without these limits, market days
     drained villages in the simulation.
   - **Fairs:** a bundle's `economy.fairs` (place, day of the year, days), else two a year in each city, or the
     largest town where there is none. On a fair's first day its sellers buy the goods made nowhere in the region
     from outside, up to their share at the wholesale bid; the coin leaves the world (the ledger's `out`).
   - **Events** (`rules/economy/events.py`, kept in the book's `events`): the ten kinds of section 11, each with
     its scopes, days and bounded effects on making, demand, the market tax, stock (a fire burns 30% on its first
     day) and borders (a trade war closes its region's roads to caravans). They come from:
     - a season's start: a 15% chance each of a bad and a good harvest in each region with seasonal goods;
     - pressures at severity 75 or more whose name fits a kind (5% a day);
     - a staple short 14 days running (`unrest`, once a run);
     - the game master (`gm_economic_event`, folded by `events.fold_event`): one a world a week, a kind of the list,
       a place that is a settlement or region of the economy with a fitting scope, none of its kind already there
       (`EconomicEventStarted`, new). It starts the next day and runs as code says.
   - **The Economy activity setting** (quiet, standard, busy; the world group) scales caravan journeys and the
     chances of the rolled events.
   - **The writers are told the economy** (`rules/economy/story.py`'s `facts`, as `ECONOMY` in the context of the
     game master's direction, the story, chapter, director and story-thread calls, with a rule to describe and
     build on it, never set a count, price, duration or effect; their prompts' versions bumped): the region's
     places, what each is short of and has plenty of, ruined sellers, closed routes, the events under way and the
     price news where the hero stands. The game master also hears the event kinds and the regions' ids.
   - **Shortage quests** (`story.shortage_offers`, a consequence step after the hauls): where the hero stands in a
     market short of a group two days running, with a fitting giver present (a baker for grain, a smith for metal,
     or a trader), someone asks for up to 6 of it. At most one is open a region and two in all, none for the same
     market and group within a week; an offer lapses after a day. Brought (talk to the giver, holding them), the
     market's seller of the group pays its bid and a quarter over it, from its cash.
   - **Price news:** a caravan carries the word of its origin's goods furthest from their base (at most 3, cheap at
     0.85 or below, dear at 1.2 or above) with their price then, and leaves it where it arrives (the counters'
     `news`), kept 60 days. A market's listing tells the two freshest as the past, with where, who brought them and
     how long ago ("Word from Starfall Village, brought by a carter for the food stall a week ago: grain was cheap
     there (3 copper)").
   - **The narrator's market claims** (Q-14): outside a person's lines, a sentence naming a good the market trades
     and calling it scarce when it is not short, or plentiful when it is, fails the narration check
     (`unsupported_market_claim`). Each clause is read on its own ("timber is cheap, but cloth is scarce", "timber
     is cheap, cloth scarce"). Words that could mean the hero's own needs ("running low", "plenty") count only next
     to the good ("short of cloth", "grain is running low") in a sentence about the market (its stalls, prices,
     sellers), and a good named as someone's own ("your food", "your pack's food") is not the market's. A list
     is one claim ("short of salt, cloth and wine"), a word reaches no good past another claim's ("short of cloth,
     plenty of grain"), and a denied or ended one ("no longer scarce") is none.
   - Where it differs from the text above:
     - seasons swing gently (above), and no stores or granaries carry a harvest over;
     - a shortage quest is offered only in the short market itself, not on the hero's known roads;
     - price news travels only with caravans: a market no caravan reaches hears none;
     - the Trade margins and Law settings (section 22) come with phase 8, with the crime economy.
   - The simulation reports each world's events by kind and its fairs. All bands held with the calendar on
     (Aurelia's year: two bad harvests, one unrest, two fairs).
7. **Credit and property:** loans, notices, collectors, seizure, people's debts; renting, holdings, businesses,
   shares.

   **As built (phase 7, 2026-12-10):**
   - **The book** keeps two record parts, not accounts: `loans` (`LoanChanged`, new) and `holdings`
     (`HoldingChanged`, new, which may also set a business holder's profile). A repaid or seized loan and an
     ended, sold or seized holding are closed: the reducer refuses to change them. A defaulted loan can still be
     repaid. Stakes' dividends are contract accounts, so the day's change (`EconomyAdvanced`) now carries the
     contracts a day moved.
   - **Lenders** (`rules/economy/credit.py`, the `lend` mechanic: borrow, repay, lend) are the people present whose
     role lends: a moneylender, banker or pawnbroker at 4% a week, a guild's factor or master at 2.5%, a temple's
     priest at 1.5%. A lender the hero is trusted by (50 or more) charges 0.5 points less, one who distrusts the hero
     1 point more, and one at -25 or below lends nothing. A lender lends from their own account or their household's
     (`household_of_person`), at most a quarter of its coin and five quest rewards at the hero's level, one loan at
     a time, never again after a debt left unpaid. A borrowed amount is due in 28 days.
   - **Asking, not assuming:** the hero names what they borrow (the lender says how much they would lend), and whom
     they borrow from or repay when more than one could be meant: repaying, the lender here when one is, else the
     debt due soonest. An amount named but not read as coin ("some coins", "20", "half of what I owe") is asked
     again, never read as nothing or everything. Repaying with no amount, or in words that say the whole of it and
     name no number or part ("in full", "everything I owe him"), repays the whole debt.
   - **Interest** is added each whole week exactly: its thousandths are kept as the loan's remainder and its whole
     coins added to what is owed (section 4).
   - **Late** (`credit_turn`, a consequence step), each step told once:
     1. due: regard falls by 5;
     2. 7 days: a first notice;
     3. 14 days: a second notice naming what will be taken;
     4. 21 days: collectors (a notice, not an encounter), regard falls by 5;
     5. 28 days: seizure.
   - **Seizure** takes, in order: coin; trade goods carried, sold to the lender's market at its bid; owned holdings,
     at 80% of their price. A stake is not taken. What is still owed leaves the loan defaulted (regard falls by
     20).
   - **The hero lends** to someone present who trusts them (50 or more), or to a holder short of its own working
     coin: a person at most 10 days of the market's wage, a holder 30, and an account no more than 3 times that in
     all its open loans from the hero. One loan moves coin in a turn, the one that last moved longest ago first. The rate is 2.5% a week, for the days named
     (7 to 90, else 28). Once due, it is repaid from the borrower's
     account as far as it holds. Unrepaid at 28 days late, a holder's goods are taken at its market's bid, and what
     is left is lost.
   - **Property** (`rules/economy/property.py`, the `own` mechanic), priced in days of the market's wage:
     - A room is let by a lodging keeper present, 3 days' wage a week, and never less than three of their nights, but
       no more than a quarter of a house's month there (one night, where that is dearer; Q-1139), paid to them. A house is let by the
       households, 20 days' wage a month. Paying again extends the rent; it runs out at its day.
     - A house (300 days' wage), a stall (120) or a workshop (200) is bought from the households. Its upkeep is
       0.5% of its price a week, paid from the purse to the treasury by `property_turn`. Four weeks unpaid and the
       council takes it. Sold back, it fetches 80% of its price, as far as the households can pay.
     - Selling names the holding (`sell_room`, `sell_house`, `sell_stall`, `sell_workshop`); a plain `sell` with
       more than one holding here asks which. A target that is a person ("sell my stall to Bren") does not narrow
       it. A night's bed is still bought from the innkeeper (`buy`), not rented.
     - A room or house is where the hero sleeps without paying (`rest.py`) and keeps things (`store` and `fetch`:
       items lie at the holding, as on a floor of its own). Things left there are fetched even after the rent runs
       out or the house is sold or taken. A place given up and taken again, even the same day, is a new holding.
     - A workshop is a forge, workbench and table of the hero's own, and a house a hearth, rent-free for crafting.
   - **A business** (a stall bought) is a retail holder owned by the hero (`business:<settlement>:<n>`) that keeps
     no restocking share:
     - the hero stocks it with trade goods carried and sets its margin, 0 to 40%;
     - it sells in the day's demand step at its ask and tallies what it sold;
     - from the day's takings, after the demand step, it pays a hand's day wage to the households on a day it
       opened with stock, and its upkeep to the treasury; what its coin can't cover is carried (`wage_owed`,
       `upkeep_owed` on its record) and paid first from later takings;
     - what it owes past its coin, its owner covers from the purse each turn (`property_turn`); four weeks of its
       upkeep left uncovered (a hand's wage owed never loses it) and the council takes it, with its stock and
       takings: its coin pays what it owes, and the treasury owns it from then on, selling off its stock;
     - its takings are drawn only past what it owes;
     - the hero draws its takings and is told what it sold since the last draw (Q-234);
     - sold, what it owes is settled from its takings, then from the purse; its stock goes to the market's
       best-funded seller of each good at the bid (priced as if the stall's own units were not already in the
       market's supply), as far as that seller's coin goes after the stall's other goods; what no one here can pay
       for comes back to the pack, and the holder stops.
   - **A stake** is coin put into a seller here (a person present, or a provider whose keeper is present), in a
     market, for its share of the seller's worth (cash, and stock at the market's reference price, as the day's rule
     counts it, less what the seller owes the hero) after the stake. Each day the seller pays the stake that share of any rise in its worth above
     the best it has stood at (a high-water mark, less what its owner drew). For this its worth leaves out what it
     owes the hero and the stakes' capital, so coin lent to it or staked in it is no gain. A stake is cashed by
     naming its seller, wherever they are. The payment goes into the stake's
     contract, from the seller's cash over its working coin and the stakes' capital, which it keeps. Cashing a stake
     pays the dividends, and the principal as the share of the seller's worth stands, at most what was put in, as
     far as the seller's cash goes.
   - **The status card** tells debts and holdings with what the hero carries.
   - The simulation adds a business scenario: in every fixture market a stall stocked with 30 of a wanted good at no
     margin and a stake of 100 in a seller, run 60 days. Coin is conserved, every stall sells out, and in a village
     the hand's wages outrun the stall's sales (Valecourt's stall keeps 514 copper; the villages' keep nothing).
   - **New readings:** the `lend` and `own` families, with the slots `finance`, `holding` and `money`. The
     intent prompt is now version 15 (round 3 of the code review: the selling slots, and a night's bed as a
     purchase).
   - Where it differs from the text above:
     - lenders are found by their role, not by a `loan` service;
     - the game master sets no debt terms, and people's debts to each other are not built;
     - the hero lends at a fixed rate, not terms they propose;
     - collectors are a notice, not an encounter;
     - seizure takes goods carried but not goods stored;
     - an unpaid remainder is collected by the watch where it was lent (phase 8), not posted as a group's bounty;
     - prices scale with the market's wage, not its size and class, and the only charges are upkeep and the sales
       tax;
     - stakes are in sellers only, not caravans.
   - Known limits, after seven rounds of code review:
     - cashing one of two stakes in the same seller at a loss leaves the other's high-water mark where it was, so
       the other reads the drop's recovery as gain (a change type that moves another stake's mark would fix it);
     - marks recorded before review round 2 counted the stakes' capital (only campaigns made on this branch);
     - the narrator's claims are checked for prices and shortages only, not loan rates, due days or holdings;
     - a big purchase (a house, a stall) has no confirmation card;
     - a stall the lender seizes leaves what it owed for its hand and upkeep unpaid.
8. **Crime and class:** contraband, black markets, fences, smuggling; wealth classes' full behaviour (section 16,
   phase 8's part).

   **As built (phase 8, 2026-12-10):**
   - **Customs and smuggling** (`rules/economy/crime.py`'s `at_customs`, from the journey's region crossing):
     - the hero declares their legal goods and pays each customs law's share of their worth;
     - contraband (banned in the market arrived at, or by a ban on the region for a place that is no market) rides
       hidden, and so does everything when the purse can't pay every post's customs (nothing is paid then);
     - hidden goods face a d20 and Dexterity, less heavy armour's stealth penalty, against the post's watch: 10, 13
       or 16 by the Law setting.
     Caught (Q-232), the hidden goods are seized (they leave the trade), a fine of half their worth is paid from the
     purse to the faction's treasury, and the offence is recorded (`LawRecorded`, new; the book's `law`). At the
     second offence the faction posts a bounty of the goods' worth.
   - **The watch** (`law_turn`, a consequence step) collects, where the hero stands, the bounties of the faction
     that keeps the peace there (`world_model.watch`) and the debts left unpaid to a lender of that settlement (the
     lender's bounty of section 18). It takes coin first, then as few trade goods carried as cover the rest, sold at
     the market's bid to the seller here with the coin to pay, the coin going to the one owed; a good no one here can
     buy is left. A debt is collected with its interest to the day. What is left stays owed. A debt collected in full
     is repaid. The status card tells the bounties.
   - **Fences** are the people present whose role trades outside the law (a fence, smuggler, thief, receiver,
     black marketeer, fixer). Through the `trade` mechanic they buy contraband and stolen goods (an item with
     `stolen_from`) at 40% of their base worth, from their household's coin; they refuse anything else, unless
     they keep a counter that buys (a world's fixer with a shop): honest goods are then sold over it as to any
     seller. Honest sellers refuse a stolen item where its theft is known: in the settlement it was taken from, and in its region.
   - **Class** (section 16, phase 8's part): the coin a person asks for a favour or a way (real-people.md) is at
     their settlement's level, the services' 0.6, 1.0, 1.5 and 2.5 for poor to rich. Lodging and meals already
     read it (phase 2).
   - **Settings** (section 22), in the economy group:
     - **Trade margins** (narrow, normal, wide) sets the price curve's bounds to 0.8 to 2.0, 0.6 to 3.0, or 0.5 to
       4.0. It is not a difficulty. A hauling surety is priced at the widest bound, so no setting makes keeping a
       load pay.
     - **Law** (lax, normal, strict) sets the posts' watch. Strict is harder.
   - Where it differs from the text above:
     - there is no theft mechanic, so stolen goods come only from what sets `stolen_from` (an author, a quest);
     - there are no black-market holders that sell contraband, only fences who buy it;
     - smuggling is chosen by what is carried, not by the hero (no "sneak past" reading), and posts don't stand on
       the road as their own wayside;
     - there is no guard whose regard falls, a debt collected keeps no bounty record of its own, and no crime rings
       hold treasuries or caravans;
     - holders don't stock by class and districts keep no class of their own;
     - the settings are not bounded by the world's authored values.

The catch-up shortcut (section 21) comes when the equality test exists and the plain loop misses its budget. World
generation (section 25) then builds on these shapes.

## 28. Owner decisions, and open questions

### Decided (owner, 2026-12-10)

- **Q-224 Scope.** The world economy covers:
  - production and specialties;
  - supply and events;
  - the hero's livelihood;
  - who holds the money;
  - economic story;
  - seasons and market days;
  - crafting;
  - laws and levies;
  - credit and debt;
  - property and business;
  - the crime economy;
  - districts and classes.
- **Q-225 Depth.** Item-level stock: holders own counts of item definitions, and caravans carry real loads. (Claude
  had recommended goods groups; the owner chose item level.)
- **Q-226 Trade runs.** Buying cheap in one town and selling dear in another is a real way to earn, with risk. Gear
  and consumables keep gear-and-items.md's no-profit rule.
- **Q-227 Currency.** Each world names its money, in this plan (section 3).
- **Q-228 Order.** The economy comes before world generation's improvements, which then fill in its shapes.

### Decided (owner, 2026-12-10): Claude's recommendations taken

The owner took every recommendation below on 2026-12-10, as drafted. The reviews' notes are kept for the record;
round 2 agreed with every one, and where it added something, its note follows round 1's.

- **Q-229 Carrying trade goods.** Decided: trade goods have bulk. The hero carries 10 by hand, and more with a
  pack animal, cart or vehicle; gear and consumables stay unlimited (section 20). *Review: approve; keep the
  capacity model simple. Round 2: give caravans a capacity too, now in section 10.*
- **Q-230 Far-away markets.** Decided: every market advances every day, exactly (section 21); no equilibrium
  shortcut. *Review: approve with that change, which this draft makes.*
- **Q-231 Sellers' cash.** Decided: sellers buy only with the cash they hold, which is refilled by real
  transactions (section 4); the hero sells loot in cities. This changes selling everywhere. *Review: approve.*
- **Q-232 Caught smuggling.** Decided: goods seized, a fine, regard lost. A second offence known to the faction
  posts a bounty (section 15). *Review: approve, with the bounty only once the faction knows, as drafted.*
- **Q-233 Unpaid debts.** Decided: interest and lost regard, then two notices, collectors and seizure in a fixed
  order; never death (section 18). *Review: approve; seizure needs predictable rules, now written.*
- **Q-234 Businesses while away.** Decided: a business is a holder that serves real demand while the hero is
  away, paying its costs; no cap on returns as the balance (section 19). *Review: approve; revenue from demand, not
  a cap.*
- **Q-235 Crafting's reach.** Decided: closed recipe shapes per output kind, the world's named recipes, recipes
  taught by people; a check moves rarity one step; a station is needed (section 14). *Review: approve.*
- **Q-236 The game master's economic events.** Decided: at most one proposal per world per week, checked and run
  by code; pressure-driven and seasonal events are separate (section 17). *Review: approve; per world, not per
  region.*
- **Q-237 Running campaigns.** Decided: they gain an economy at the upgrade, derived from their world, which is
  deterministic and idempotent and never touches the purse or pack (section 23). *Review: approve.*
- **Q-238 Seasons for every world?** Decided: goods are seasonal only where the world or its genre's defaults
  say so (section 11). *Review: approve.*
- **Q-239 Settings.** Decided: three rows (Economy activity, Trade margins, Law), bounded by the world's values
  (section 22). *Review: approve. Round 2: say which events the activity setting moves, now in section 22.*
- **Q-240 Who decides a district's class?** Decided: the author, or generation from the district's description;
  `common` by default (section 16). *Review: approve.*
- **Q-241 Spoilage and storage.** Decided: perishable goods spoil by a daily share, kept exact by remainders, and
  a settlement has a storage capacity per group by size, counting every good physically there, makers' kept stock
  included (section 7). *Raised by the review. Round 2: approve, with storage counting non-retail stock, now
  drafted.*
- **Q-242 Demand and substitution.** Decided: household demand is by group, met from a market's list of
  acceptable definitions at the lowest effective ask first; each definition's weight sets its share of the group's
  demand for price targets; makers' inputs are exact definitions (sections 7 and 9). *Raised by the review. Round 2:
  approve, with demand shared out per definition for pricing, now drafted (this changes the draft-2 recommendation
  of a priority order to the cheapest ask).*
- **Q-243 Accounts and money.** Decided: section 4's accounts; ordinary transactions only move coin; the named
  sources and sinks are the only creation and destruction; exact conservation is a gate. Game-written quests pay from
  their giver's account, while authored quests stay minted. *Raised by the review; the giver's account is Claude's
  addition. Round 2: approve, once a lost caravan stops destroying coin already paid and trade beyond the map enters
  the equation, both now drafted.*
- **Q-244 Who owns market stock?** Decided: holders own their counts and cash; a market is a view summing its
  retail holders; prices read the sum, and a sale is with one holder (section 5). The alternative is one collective
  market account with a clearing share to sellers. *Raised by the review, which accepts either. Round 2: approve the
  holder model, its preferred one.*
- **Q-245 Catch-up correctness.** Decided: section 21's contract, n days at once equal to n single days and
  enforced by a test; chance scheduled as dates; arithmetic shortcuts only where proven equal. *Raised by the
  review.*
- **Q-246 What population_index means.** Decided: it stays a relative 0-100 index, 50 being a size's normal, and
  households (the demand count) are the size's base × index / 50 (section 6). *Raised by the review.*
- **Q-247 The provisions stall's price.** Decided (owner, 2026-12-10, the recommendation): the stall keeps Q-82's
  never-refuse rule, and its scarcity markup becomes the market's food (or drink) supply factor, capped at 2.0 for
  the stall. Its bread is dear where the town's is, and a journey's provisions stay affordable, as Q-82 meant
  (section 5). *Raised by the agent review's finding on the stall.*

## Since the Vesper-9 playtest (2026-12-23)

- **Settlements an author describes.** `economy.settlements` in a world's play sections names what each town or district
  makes, wants and keeps in stock. Without it Vesper-9's districts came out alike (one stock ratio, one price), so no
  shortage, haul or caravan could arise. With it, a simulated year ran 426 caravans (39 before) and the best trade run
  made 75 credits a day.
- **Asked of trade** (`rules/economy/story.trade_told`): this market's goods, what each costs and sells for, which
  neighbour is dearer and how many days off a caravan is. The price of one good, or the caravans on the road, asked
  alone, is answered alone.
- **Property is told before it is bought** (`property.for_sale_here`): a house, a stall and a workshop with their price
  and upkeep, and the rent of a room or a house. "How is my stall doing?" tells the stall, its stock and its till.
- **A stall's wares** are told by the stall's name (`wares.stall_asked`). A meal served at a counter isn't sold for the
  road: the refusal names what here can be carried.
- **A haul** says its route and how many hours it takes.
- **The starting price of a made seller's goods** comes from the world's meal price, not from the median of everything
  it sells: a paper lantern was 216 credits.

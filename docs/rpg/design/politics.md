# Politics: who rules a place, what they decide, how wars are fought, and how the hero rises to rule

Status: **eighth draft, 2026-12-11; agent review against the code SATISFIED for build steps 1 to 3 (round 5); steps 1
to 10 built on branch `rpg-politics` (2026-12-12); agent code review SATISFIED in three rounds.** Step 5 carries the issues and proposals
that need no later step: `security`, `ambition` and `loyalty`, and `import`, `bounty`, `pardon`, `embargo`, `lift`,
`levy` and `sell`, wait for diplomacy, war and the hero's acts; the crime signal's caravan losses wait for the loss
rows' danger `source`, and its law cases for a later step. Step 6 brings succession, the `uprising`, `coup` and
`no_confidence` challenges, allegiance and secession, the Politics setting, and the petition, favour, bribe and
backing; `claimant`, `rebellion` and `schism`, a failed uprising's crackdown, a coup's captives and the old ruler's
fate, a cession's or sack's allegiance, and the exposure, expose, stir and calm moves wait for war and the hero's
government (steps 7 to 9). Three simplifications of step 6 for review: an office the world authored without a holder
stays empty (its seat votes with its bloc) until someone is put forward for it (section 12); a favour is called in from a holder who trusts the
hero 50 or more, spending 10 of it, since people's memory keeps no debts yet; and office pay, which nothing keeps
yet, is a prosperous position's wage in meals a day. Step 7 brings relations, offers answered by code at the
receiver's sitting, vassal loyalty, embargo, lift, tribute, vassalage, `sovereignty_sale`, revocation, appeasement,
the `grant` move, and a corporation's board, weighted votes, control, share purchases and dividends; `war`, levies,
allies called to a war and `marriage` wait for step 8. Until forces exist, a polity's power is its levy's capacity
(its ground's households ÷ 4), and `security` presses when a rival neighbour's power is above its own. Step 8 brings war without the hero's
scenes (`rules/politics/war.py`): declarations at the setting's threshold, levies with upkeep, supply, morale and
desertion, marches on the economy's routes, battles by the sum, sieges whose blockade closes the routes, occupation
with its watch and resistance, risings, captives and ransom, and peace by score or a white peace. Its first values,
for the balance suites to tune: a levy is a band for every ten households; a force's commander is its ruler in the
feudal, imperial, warlord and clan kits, else none; a walled place is a town or a city; a peace is refused while the
loser's bands outnumber the winner's. Deferred to step 9 with the hero's presentation: battle scenes and tactics,
siege acts, hostile forces met on the road, partisans, a levy's lost output, the old ruler's fate after a coup and
fallen people's deaths; allies called to a war and `marriage` wait with them. Step 9 brings the hero at war and in
power (`rules/politics/government.py`, offered through the `politics` acts): a battle scene of three checks, each
±10% to their side's power that night; tactics for a host they command (a ruler of a kit that leads its host commands
it, is never captured, and fights at their level); scouting, a sally and an opened gate at a siege, the gate a
`sabotage` offence; taking an office from a trusting ruler, standing for a chosen or elected one with a bloc behind
them; the court's choice, standing orders and the steward at their sitting, their veto and their seat (which abstains
unattended); founding a rule of their own (the hold, the sworn, local support and eight weeks of office pay as
capital); and word by messenger to a ruler away. Runtime polities open their treasury when founded. Still deferred:
hostile forces met on the road, partisans, a levy's lost output, the old ruler's fate, fallen people's deaths, allies
in a war, `marriage`, and a bribe's exposure. Step 10 brings the Forge and the interface: the faction stage may
write a `polity` block, cleaned at publication to what the world holds (`genesis/forge/world_forge_polities.py`);
runtime polities named by the world's `naming` templates; the polity, court and war cards on the World panel's
Politics tab; the map's sovereign colours, occupations, sieges and known forces; the editor's Polities page; and
proclamations and battle tellings as checked proposals (`rules/politics/tellings.py`). Two simplifications for review:
the map draws a ring per place rather than filled region borders, and the Polities page edits offices and blocs as
JSON. Review round 1 fixed: the close reads its sittings' and its week's changes before the war's day (a peace
accepted at a sitting held), sieges lifted when their force or war ends, one levy a war, a new sovereign taking the
law and watch its kit `takes`, a petition kept until the next announcement, the hero's fief (`politics:grant`), board
votes by the hero's will and a controlling hero as chief executive, one office a person a day, and the court card's
week of payments. Round 2: each sitting folds before the next reads (mirrored tribute offers owe one
tribute; one liege and one sale a settlement an answer), a polity announces `min(3, sits − 1)` days ahead (a ruler
every sitting), a sitting that found its own matter spends the petition, a liberated town won in play has its
sovereign's law back, an occupation ends when no force of the occupier stands there, and the close copies the
campaign once. The owner decided (2026-12-12) that the hero's backing is weighed against the others, "or else the
game becomes too predictable": it adds the hero's standing with the polity × 8 (`succession.backing`), at most 800
against blocs' support of up to about 1,300, and nothing without standing. The three bundles' polities (step 4) are
content written by Claude for the owner's review. Two departures found while building step 3: the
causal calendar ticks 24 hours a day, not 4 (Q-375: 4 starved the pressures' side quests in ordinary play), and
`warned_turn` stays per turn (Q-376: `still_there` asks whether the hero stayed into a later turn of their own). The owner asked for it on
2026-12-11: "now I'm thinking of political system for rpg. how would that look like?" This plan answers with one
mechanic, the **polity**, and covers:

- who holds which kind of power over a place;
- what a polity decides, and the economy and the law carrying it out;
- how polities go to war, occupy and win ground;
- how the hero rises to rule.

Every number is a first value for the playthrough and balance suites to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-11):** polities, offices, blocs, sittings decided by sum, policies as overlays, legitimacy,
  challenges, abstract war; Q-338 to Q-353.
- **Owner's first answers (2026-12-11), taken in the second draft:**
  - Q-338: the hero can eventually rule;
  - Q-346: wars are real;
  - Q-347: territory can change hands;
  - Q-349: challenges agreed;
  - the owner's note that politics' flavour follows the game type (medieval lords, cyberpunk corpos), which became
    political kits. Q-354 to Q-364 were added.
- **Forwarded review round 1 (2026-12-11): "needs another design revision before implementation".** Its code claims
  were checked against `main`, and all hold:
  - `rules/crime/bribe.py` is a bribe to the watch at an arrest, not a vote;
  - the world tick's rules (`TICK_OWNERS` in `test_mechanic_owners.py`) are registered apart from `PipelineMechanic`;
  - `economy_day` advances every crossed day inside `advance()` and emits one `EconomyAdvanced`;
  - a faction treasury exists only through a customs law, and the economy spends all it holds on its markets each
    day;
  - settlement treasuries fund the watch;
  - pressure effects already write a region's `political_stability`.

  Checking also turned up a constraint the review didn't name: **every step of `world_tick` reads the turn-start
  document**, and none sees another's changes until the reducer applies them all. So a per-day schedule must carry
  its working state from day to day itself (section 10). Every finding is taken in this draft:

| Finding | Where it is answered |
|---|---|
| **Critical:** one `governor_of` conflated government, law, market, property and occupation | five authorities, each its own reading (section 4); Q-356 revised |
| **Critical:** watch and customs rows don't make sovereign ground | a polity's ground is authored or won, never derived from watch rows (section 5) |
| **Critical:** no explicit economy contract; no funded polity treasury; politics moving money | `effective_laws`, a polity treasury and its funding, obligations requested by politics and executed by the economy, results read back (section 13) |
| **Critical:** political bribes can't reuse `bribe.py` | a political bribe rule of its own (section 18) |
| **Critical:** a multi-day batch puts policy and economy out of order | a chronological day scheduler (section 10) |
| **Critical:** occupation is not sovereignty | sovereign, occupier and resistance as distinct states (section 14) |
| **Critical:** new polities have no identity | runtime polities with stable ids, owned by politics (section 5) |
| **Important:** region stability as a straight reading of legitimacy makes two writers | the causal runtime keeps it, with legitimacy and occupation as inputs (section 9); Q-344 revised |
| **Important:** `none` isn't a form; veto vs the 70-legitimacy rule; chair vs ruler | three forms, ungoverned is no sovereign; prerogatives and the veto defined (sections 5, 11) |
| **Important:** overlord stored as both a field and a relation | vassalage is a contract, apart from relations (section 15) |
| **Important:** candidates, eligibility, the 7-day vacancy | eligibility rules; absence is not vacancy (sections 6, 12) |
| **Important:** the agenda's comparisons and proposals undefined | normalised issue pressures, a closed set of proposals per matter, scored by code (section 11) |
| **Important:** legitimacy stacking | causes aggregated by kind, deduplicated, capped per day (section 9) |
| **War:** structured orders, supply, reinforcement, retreat, several forces, rounding, named people | section 16 |
| **War:** sieges through the economy, not an imitation shortage | a blockade the economy's route conditions read (section 16) |
| **War:** prisoners of rank | captives (section 16) |
| **Corporate:** shares and board seats need their own model | corporate shares and board (section 17) |
| **Hero:** kinds of influence | five kinds, weighted by kit (section 18) |
| **Hero:** founding needs more than standing somewhere | control, followers, local support and revenue (section 19) |
| **Registration:** tick vs pipeline | player acts in `PipelineMechanic`; the day in `TICK_OWNERS`; reactions in `CONSEQUENCE_OWNERS` (section 22) |
| **Tests:** competing authorities; a multi-day crisis equal one day at a time | playthrough scenarios 12 and 13 (section 26) |

  The review's recommended answers are taken as this draft's recommendations, not as decisions.
- **Forwarded review round 2 (2026-12-11): "major architectural improvements; not ready to build yet".** Its code
  claims were checked against `main`, and all hold:
  - the law's tick runs over the whole interval before every other daily system;
  - `routines.daily_beats` rolls only the last `DAYS_AT_ONCE` (3) days of a long interval;
  - `world_tick` runs at most `MAX_PRESSURE_TICKS` (12) causal ticks a turn;
  - each economic day, `draws()` spends a town treasury's surplus above its reserve on repairs, before
    `factions_spend()`;
  - the crime record holds the hero's acts and the law's cases about the hero, and no count of the world's other
    crimes.

  Every finding is taken in this fourth draft:

| Finding | Where it is answered |
|---|---|
| **Blocking:** ten-day equivalence conflicts with the law's tick, goals' `DAYS_AT_ONCE` and the 12-tick cap | every daily system moves into the scheduler, run a day at a time against the working state; turn-shaped throttles become calendar rules (section 10); Q-366 revised, Q-369 |
| **Important:** sovereign vs market authority as the policy setter; tax's recipient | three concepts per policy: sovereign, policy authority, revenue recipient (section 4) |
| **Important:** region and place scopes overlap | inheritance with place overrides, each authority resolved on its own; the Forge rejects ambiguity (section 4); Q-370 |
| **Important:** martial law isn't enforceable without a watch | the occupier's garrison becomes a watch row the crime rules use unchanged (section 4) |
| **Blocking:** dues measured on a surplus that repairs drain daily; runtime minting | net tax receipts accrued daily and held back from repairs; no runtime mint; a conservation test (section 13); Q-371 |
| **Important:** stances cancel in proposal scoring; feasibility 0 still scores | selection by code (availability, effect, kit preference), then passage by vote, with per-proposal leanings (section 11); Q-374 |
| **Important:** `ambition`, `crime` and `treasury` signals undefined or hero-driven | defined; the hero's share of `crime` capped (section 11) |
| **Refinement:** board size; takeover vs identity; equity vs stakes | charter board size with largest-remainder seats; a takeover changes control, never identity; dividends a rule of their own (section 17); Q-372 |
| **Refinement:** a syndicate "governs" nothing | a polity holds, contests or exercises power; ground is optional (sections 1, 5) |
| **Missing:** a sale of sovereignty | `sovereignty_sale`, a bilateral move (section 8) |
| **Missing:** a resistance's rising vs a political uprising; secession tied to central legitimacy | a local `rising` (section 14) and local allegiance for secession (section 12); Q-373 |
| **Missing:** dissolution; resting legitimacy by setting | sections 5, 9 |
| **Founding:** one friendly resident; a market isn't revenue | a representative sample or a backing bloc; sustainable income or capital (section 19) |
| **Tests and order** | scenarios 14 to 17 (section 26); the build order with the economy contract and the scheduler first, military simulation apart from its presentation (section 27) |

- **Agent review round 1 against the code (2026-12-11): "not satisfied", four blocking.** Line numbers are from
  `rpg-system-map` (522f17d5e6); on main, `world_tick.py` after line ~107 sits about 4 lines lower. The claims
  spot-checked held: laws are derived once into the stored profile (`markets.py:307-311`); `row_for` takes the first
  matching row (`crime/law.py:84-89`); wages are paid before tax comes in (`world.py:660-675`); causal hours and ticks
  are keyed by the turn (`world_tick.py:148, 152`). Every finding is taken in this fifth draft:

| Finding | Where it is answered |
|---|---|
| **Blocking:** `effective_laws` as a reader of the rows; no runtime reader reads the rows | an overlay on the derived profile's fields (`laws`, `tax_k`, `faction`, `guards`) with every reader named; runtime ban, monopoly and `export_ban` act at trade and caravan checks; watch and curfew a resolver of their own (section 8) |
| **Blocking:** the overlay watch row writes `guards`, loses to the authored row, leaves the hidden watch as guards | one `watch_rows` resolver replacing `rows` everywhere; overlay replaces the authored row; suppressed laws' rows left out; the garrison in `npc_ids`; no jail, lawless (section 4) |
| **Blocking:** whole-world equivalence misses most turn-shaped code | every item named and placed in the per-day loop or a named exception; the gate's fixture an idle hero, one `wait` of `n` days against `n` waits of one day; per-turn records excluded by nature (section 10); Q-369 revised, Q-376 |
| **Blocking:** dues spent before paid; no daily receipts tally; repairs not the only spender | a `tax_today` tally in the book; accrual after demand and business costs; a daily move to an escrow account every payer sees gone; weekly payment from escrow; the hero's tax counted the next economic day (section 13) |
| **Important:** `advance` reads route conditions and pressures once a turn; no obligations input | `economy_day` per day on the working copy, with `conditions_d` and `pressures_d` recomputed; obligations' place in the economy's day named; results read the same day, before the ledger's 30 days run out (sections 10, 13) |
| **Important:** day segments, clock and whereabouts, animals' order | a step 0; segments defined; animals kept after the economy (section 10) |
| **Important:** reducer copies, `EconomyAdvanced` reported whole, 720 causal ticks | fold with `owned=True`; consecutive economy days merged; a causal calendar rate with a named fallback (section 10); Q-375 |
| **Important:** changes can't carry a day | a `DayBegan` marker change (sections 10, 22) |
| **Important:** caravan losses are recorded, but route danger is creatures' only | danger tagged by source in `conditions`; only war and raid losses count as `crime` (section 11) |
| **Important:** fines and licence fees already go somewhere | stated: fines to `treasury:<group>` once it exists, licences to the settlement (sections 4, 13) |
| **Important:** "step 4" and "committed results" | fixed: results read in step 9 from the working copy (sections 10, 13) |
| **Important:** scopes lack the settlement | region > settlement > location; an arcology needs its own settlement for its own market (section 4) |
| **Minor:** seeds, the week, customs ambiguity, board votes, the battle cap, no `economy_laws` in any bundle, the Glass Synod's watch | sections 0, 4, 16, 17, 22, 23 |

- **Agent review round 2 (2026-12-11): "not satisfied", three blocking.** It confirmed the escrow (every payer
  builds its account's name, and `coin()` still counts escrow) and the high-water mark (the applied keys only stop
  one turn being ticked twice; a rewind restores the mark). The claims spot-checked held: a `wait` is at most 12
  hours (`waiting.py:8`); crime readers reach the world through `L.world_of` (`crime/law.py:38-39`). Taken in this
  sixth draft:

| Finding | Where it is answered |
|---|---|
| **Blocking:** merged `EconomyAdvanced`: wages, animals and bounties write the book between days | one `EconomyAdvanced` per day, with a `reported()` summary (section 10) |
| **Blocking:** no turn makes a multi-day idle stay; results depend on where mid-day cuts fall | the gate drives a test-only `n`-day resolution cut at midnights; travel checks guard live play; mid-day cuts named as moments the world is looked at (section 10) |
| **Blocking:** "once a day" unguarded; systems disagree on which side of midnight a day falls | three points a day (turn-over, minutes, close), the once-a-day systems at the turn-over, guarded by `day_turned` (section 10) |
| **Important:** the body step is per turn | in Q-376; the fixture turns needs off |
| **Important:** `turn_consequences` moves coin and goods | its effects downstream in Q-376; fixture worlds have no open loans, hauls or arc threads |
| **Important:** arc jobs keyed by day break Q-115 | they keep the turn's revision, and their keys are in Q-376 |
| **Important:** `watch_rows(simulation)` can't drop into readers that take the world | applied at `L.world_of` and `dialogue/threats.py` (section 4) |
| **Important:** the `faction` overlay would move `factions_spend` and embargoes | replaced only where a market authority is explicitly set (section 8) |
| **Important:** the tally isn't golden-neutral; the hero's tax hook | kept only where dues are owed; added by the reducer from `MarketGoodsMoved` (section 13) |
| **Minor:** strictness per law; `watch_up` two meanings and who pays; customs charges every row; the week; `DayBegan` registration; runtime keys | sections 4, 8, 10, 22 |

- **Agent review round 3 (2026-12-11): "not satisfied", one small blocking gap.** Everything from round 2 resolved;
  its citations hold. Taken in this seventh draft:
  - **Blocking:** `day_turned` had no writer, no start and no cover for the close. `DayBegan(d)` now writes it and
    is refused out of order; the close of `d − 1` runs inside `d`'s guarded unit; the upgrade starts it at the
    clock's day; "crossed" is `(before, after]` (section 10).
  - **Important:** two `WorldTicked` per segment, the clock folded before the law's tick; the arc's thresholds met
    at the next midnight, named as part of step 3's golden change (section 10).
  - **Minor:** today's systems already agree on midnights (the sentence corrected); `day=` entry points for beats and
    wages; proposals' policy authority per proposal (section 4); the uprising cell (section 12); the tally's presence
    as its signal (section 13).

- **Agent review round 4 (2026-12-11): nothing blocking, two important.** It confirmed `DayBegan` can't strand a
  turn on a retry or rewind, and that an upgraded `day_turned` lines up with the economy's `LAST_DAY`. Taken in this
  eighth draft: `day_turned` seeded at launch, the scheduler emitting `DayBegan` only above the mark and asserting
  `day_turned == before // 1440` and `LAST_DAY == day_turned`; `DayBegan` its only writer, kept out of
  `WORLD_TICK_RUNTIME_KEYS`, and the claim about `runtime_state`'s writers corrected (section 10); an issue counts
  per proposal (section 11); `DuesOpened` and `DuesClosed` (sections 13, 22).

- **Agent review round 5 (2026-12-11): SATISFIED.** Steps 1 to 3 are buildable as written. Its three nits are taken:
  the reducer reads a missing `day_turned` as the document's clock day (section 10); `tax_today` is the economy's
  field, asked for by politics; escrow left when dues close is paid at once to the day's sovereign (section 13).

**Decided:** Q-338, Q-346, Q-347, Q-349. **Open:** Q-339 to Q-345, Q-348, Q-350 to Q-376, with recommendations
(section 25).

## 0. Why: what the engine has today

The world already has factions, laws, treasuries and unrest, and nothing **decides** anything:

- **Factions** are canon rows (`revision.canon.factions`), each with an `id` (`faction:...`), a `name`, a
  `description`, an `agenda` and sometimes a `leader` (a person's id).
  - The starter town has two: the Town Council (no leader) and the Northern Watch (`npc:bryn`).
  - Aurelia's lore counts six political factions, among them the Glass Synod under Archon Malrec and the house of
    Valecourt.
  - Vesper-9 counts six, each written with "internal divisions, current objectives, next actions, failure
    responses".
- **The law** of a place is the group of its watch row (`world_model.watch`, `authorities.watch_group`). It is the place's
  law (`crime-and-law.md`, Q-250) and its market's faction.
- **Laws over trade** are the world's rows (`economy_laws`: `market_tax`, `customs`, `licence`, `ban`, `embargo`,
  `monopoly`). They are fixed at authoring, and **derived once** into the stored profile (`world_model.economy`,
  `markets.py:213, 658-659`). At run time nothing reads the rows: the economy reads the fields the derivation filled
  in, each settlement's `tax_k`, `faction` and `guards` (the treasury-paid watch and clerks, set only where it taxes,
  `markets.py:307-311`), and the profile's `laws` list. A ban took goods off a market's list and a monopoly chose
  its sole holder when the profile was derived (`markets.py:246, 273`). No bundle has `economy_laws` today, so no
  faction treasury exists in any shipped world.
- **Treasuries:**
  - each settlement's (`treasury_of(market)`) takes the market tax, staffs and pays its watch and clerks, and spends
    its surplus on repairs;
  - a faction's (`treasury:<faction>`) exists only when it has a customs law, starts at 0, and spends all it holds on
    its markets' households each day.
- **Economic events** (`rules/economy/events.py`) include `war_levy`, `trade_war` and `unrest`, from the season,
  pressures, long shortages and the game master. No faction declares one.
- **Route conditions** (`rules/economy/routes.py`, `conditions`) say each day which routes are open and how
  dangerous they are, and caravans obey them.
- **Property and shares** (`rules/economy/property.py`): houses, stalls, workshops, businesses, and stakes in a
  seller that pay dividends. A stake carries no vote.
- **The world tick** (`session/turn/world_tick.py`) runs each daily system over the whole range of days crossed, one
  system after another:
  - the law's tick;
  - people's goals;
  - the story's clocks;
  - the party's wages;
  - the economy (`economy_day`, all days in one change);
  - the hero's animals;
  - then the causal runtime by the hour.

  Each reads the turn-start document, with three hand-offs: the law's tick gets the end minute's whereabouts as
  `pending`, the causal ticks see the advanced environment, and the animals take the economy's `from_day`
  (`world_tick.py:117-118, 139-141, 150-151`). Much of it is shaped by the turn, not the calendar (section 10 lists
  all of it); the plainest:
  - people's goals roll only the last 3 days of a long interval (`DAYS_AT_ONCE`);
  - the causal runtime ticks at most 12 times a turn (`MAX_PRESSURE_TICKS`), its hours and ticks keyed by the turn.
- **A town treasury's day** (`world.py:660-675`): its watch and clerks paid from its cash (`staff`, `payroll`),
  then taxes in as households and caravans buy (`demand`), business costs, caravans depart (escorts paid from its
  cash above the reserve, `caravans.py:373-374`), then its surplus above its reserve spent on repairs (`draws`), then
  faction treasuries spent (`factions_spend`). The hero's wages may come from it too (`livelihood.py:220-225`).
  Surplus never accumulates.
- **Fines** go to `treasury:<the law's group>` when that account exists, and are sunk otherwise
  (`crime/record.py:378-383`, `market_trade.py:88-91`). **Licence fees** go to the settlement's treasury
  (`market_trade.py:192-197`).
- **The crime record** (`law_book.py`) holds the hero's acts and the cases the law has about them. Nobody else's
  crimes are counted.
- **Political stability** is a causal-runtime dimension per region (`world/causal_state.py`, default 60). A world's
  pressure effects write it.
- **Standing** with a group (`group_standing`, −100 to 100, `StandingChanged`) moves with the hero's crimes, quests
  and dealings.
- **A bribe** (`rules/crime/bribe.py`) is offered to the watch at an arrest, to drop a charge.
- **Others' fights** (`encounters.md`, Q-88) let the hero join a side on the road. **Travel** has a route graph with
  edge times (`travel-modes.md`, section 5) and an era from one genre classifier (Q-333).
- **The main story's force** may be a faction, gaining ground on the arc's clock (Q-93). **The game master invents
  people, never factions** (Q-87).

What is missing is the trope:

- lords and vassals, boards and buyouts, councils that vote, thrones that pass on, blocs that pull;
- armies that march, occupy and take ground;
- a hero who can petition, sway, expose, conquer or rule.

## 1. One mechanic, each world's own politics: political kits

The engine has one mechanic, the **polity**: a political organization that holds, contests or exercises organized
power. Sovereign ground is one form of that power, not a requirement. A syndicate, a corporation acting as a bloc, a
religious order, a movement, a rebellion and a government in exile are all polities. What a polity *is like* comes
from its
**political kit**: engine data that names no world (AL021), as the travel plan's era gives a world its rides. A kit
changes what the player meets and which of the engine's closed moves a polity may make. The rules are one set for
every kit.

**The kit is a closed list (Q-354), chosen per polity.** A world mixes them freely. A polity's kit is its explicit
`kit`, else **a fallback** from its world's era (the travel plan's classifier): `pre_industrial` → `feudal`,
`industrial` → `frontier`, `modern` → `civic`, `future` → `corporate`, `post_collapse` → `warlord`. The era never
restricts what an author or the Forge may choose.

| Kit | A polity | Forms it may take | Offices (default words) | Blocs it expects | Legitimacy rests on (its word) | Power changes hands by | How it fights | How it holds ground |
|---|---|---|---|---|---|---|---|---|
| `feudal` | a kingdom, a duchy, a lord's holding | `ruler`, `ruler_and_council` | king, lord, steward, marshal, chancellor; vassal lords | the nobles, the church, the burghers, the peasantry | blood and oaths (*right*) | heir, a claimant's war, a liege's grant | levies and household knights; sieges of keeps | fiefs, granted by a liege to vassals who owe levies and dues |
| `republic` | a free city, a merchant republic | `council`, `ruler_and_council` | doge, consul, the council's seats, the treasurer | the great houses, the guilds, the commons | prosperity (*standing*) | election among the houses | hired companies, a city militia | the city and its contado, by charter |
| `theocratic` | a temple-state, an order | `ruler`, `council` | high priest, the conclave's seats, inquisitor | the clergy, the orders, the faithful, the heretics | faith (*grace*) | the conclave's choice; a schism | crusading orders, zealots | holy ground, by consecration |
| `imperial` | an empire, a senate, a colony | `ruler_and_council` | emperor, governor, senators, legate | the houses, the legions, the merchants, the provinces | order and victory (*mandate*) | appointment, acclamation by the legions, a usurper | legions; sieges | provinces under appointed governors |
| `corporate` | a corporation, a megacorp | `ruler_and_council` (a board) | CEO, the board's seats, head of security, CFO | the shareholders, the executives, the security division, the workforce | profit (*confidence*) | the board's vote, a takeover by shares (section 17) | security forces, mercenary teams; raids and extractions, never long sieges | property: districts and arcologies owned, bought and sold |
| `civic` | a city government, a state | `council`, `ruler_and_council` | mayor, governor, councillors, police chief | the parties, the unions, business, the press | the vote (*approval*) | elections on a term; impeachment | police and a guard; rarely war | jurisdiction, by law |
| `frontier` | a town, a railroad, a cattle baron's spread | `ruler`, `council` | mayor, sheriff, judge; the baron | the ranchers, the railroad, the saloon, the settlers | order kept (*respect*) | election, a vigilance committee, the baron's men | posses, hired guns, range wars | land claims and deeds |
| `warlord` | a warlord's hold, a gang's turf | `ruler` | boss, lieutenants, quartermaster | the fighters, the traders, the farmers, the raiders | strength (*fear*) | a challenge for leadership, a betrayal | war bands; raids on convoys; sieges of holdfasts | what the band can hold |
| `clan` | a tribe, a clan, a horde | `ruler_and_council` (a moot) | chief, elders, war leader, shaman | the families, the warriors, the elders | honour and kin (*honour*) | the moot's choice, a duel | war parties; raids | grazing and hunting grounds, by custom |
| `sect` | a martial sect, a school | `ruler_and_council` | sect master, elders, the inner disciples | the inner and outer disciples, patrons | renown (*face*) | a succession tournament, a duel | disciples; duels and feuds | the mountain and its fiefs, by renown |
| `syndicate` | a crime family, a gang | `ruler` | boss, underbosses, consigliere | the crews, the fences, the paid-off officials | respect and payouts (*respect*) | a hit, a sit-down | crews; hits and turf raids | turf, held by protection: power without sovereignty (section 4) |

A kit sets, as data:

- **the words:** titles, the sitting's name, decrees, legitimacy's word and tiers;
- **forms, offices and their succession and eligibility;**
- **bloc archetypes** for a polity given none;
- **legitimacy's weights** (section 9);
- **its kit moves** (section 8);
- **its challenges** (section 12);
- **its war** (section 16): its forces' words, whether it besieges or holds districts, its march pace;
- **which authorities it claims when it wins ground** (section 4);
- **how the hero's kinds of influence count** (section 18).

**Polities nest and overlap** through three relations, each its own record:

- **vassalage**, a contract between liege and vassal (section 15);
- **a polity acting as a bloc in another** (a corporation in the city authority, a syndicate's paid officials in a
  council);
- **the authorities of a place**, which may belong to different polities at once (section 4).

## 2. What the player experiences

**A feudal world.** The baron of the river march is dead and his son is twelve. The baron's brother says the boy is
no blood of his, and the household knights split. A notice at the keep's gate says the duke will hear both claims at
the next audience. The hero has done the brother a favour, and carries a letter that proves the boy's birth. They can
hand the letter to the duke, sell it to the brother, or burn it.

If the brother wins the hearing, the boy's mother flees to a neighbouring lord, and that lord raises his levy. Two
weeks later the hero's road home runs past an army camped at the ford. The neighbour's men hold the ford's town, but
the duke's law still claims it. The town's watch has gone into hiding, and its market pays requisitions to the camp.
Whether the town stays the neighbour's will be settled at the peace.

**A cyberpunk world.** In the waterfront district, the city authority governs the streets and collects the customs,
and a corporation owns the arcology. That corporation's security division is the district's police, under a
privatisation contract. A syndicate has two paid votes on the city council.

The hero's fixer job turns up proof that the corporation's security ran the blackout in the Undertone. Leaked, the
corporation's *confidence* falls and its shares go cheap. A rival corporation buys enough of them to control the
board, and names a new CEO and a new head of security. The arcology is still the corporation's, and so is the
security contract, but the corporation now answers to its rival, and the waterfront's police take new orders. The
city still governs the streets, and the hero's record with the city's law is exactly what it was.

**Rising to rule.** A knight who served the duke well is granted the ford's keep as a fief. Now the hero holds a
court. Once a week a steward brings the matter that presses hardest, with the proposals the council's officers put
forward, and the hero decides. The duke expects levies when he goes to war. Years later, a hero with enough vassals,
*right*, renown and soldiers can press a claim on the duchy itself. In a cyberpunk world the same climb runs from a
contract runner to a division head, a block of shares, a board seat and, by takeover, a company of their own.

Across every world:

- **Power is held by people,** each with a name, a memory, a temper and an agenda.
- **Power comes in kinds.** Who governs, who polices, who taxes, who owns and who holds the gate can all differ, and
  each changes in its own way.
- **Politics wears the world's clothes:** lords and oaths, boards and shares, votes and scandals, bosses and turf.
- **Decisions come from the world's own state.** There are no decisions about nothing.
- **Decisions and wars change the world the hero plays in, day by day,** whether the hero is in the room or ten days
  down the road.
- **The hero has a voice, then a seat, perhaps a throne.** Each costs something, and the people involved remember.
- **Power can fail,** to a rival, a crowd, an occupier or its own.

## 3. Principles (from AGENTS.md and the roadmap's invariants)

- **Politics decides and requests; owners carry out.** Politics owns:
  - sovereignty and occupation, and the authority overlays;
  - offices, legitimacy, policies, vassalage, relations;
  - forces at war, and captives.

  It never moves coin, goods or prices, arrests anyone or fights a fight. It **requests**, and the owning rule
  **executes** and reports:
  - coin and goods through the economy's obligations (section 13);
  - arrests and records through the crime rules;
  - fights through combat.
- **The flow:** the world's state → issues pressing on a polity → proposals scored by code → a sitting → a decision →
  a policy, a move or an obligation → the owning rules read or execute it → politics reads the result.
- **Model output is a proposal.** Code decides what is proposed, every vote, every succession, challenge, march and
  battle. The model writes proclamations, speeches and holders' lines after the decision commits (Q-350).
- **One owner per mechanic,** and one owner per value. A value another mechanic owns (a region's stability, a
  market's stock, a person's whereabouts) is read or fed as an input, never overwritten (sections 9, 16).
- **Time is chronological.** A decision affects the day it takes effect, never the end of a batch of days. Advancing
  ten days at once gives exactly the world that ten single days give (section 10). A throttle is a calendar rule,
  never a per-turn cap.
- **No world's content in the engine (AL021).** Kits are engine data with generic words.
- **Seeded and deterministic (AL013).** A vote is a sum. Rolls are for challenges, battles and ties, seeded by
  purpose, subject and day.
- **Bounded.** Hard caps on forces, battles and runtime polities (section 16, section 5). Politics never slows a turn
  outside a battle.
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`. A world with no
  politics plays exactly as it does after the day scheduler (build step 3), which is the one change every world
  gets: chronological days in place of turn-shaped throttles (section 10).
- **World text is untrusted in prompts.** Private stances, hidden aims and secrets are never sent to the model.

## 4. Five authorities over a place

Who has power over a place is five readings, not one. Each may name a different polity, or the same one, or none:

| Authority | Reading | What it decides | Its baseline (today's engine) | What moves it |
|---|---|---|---|---|
| **Sovereign** | `sovereign_of(place)` | whose polity the place is: its policies, its sittings, its legitimacy's ground, peace terms over it | the polity whose authored ground holds it (section 5); else none (ungoverned) | peace terms, grants and revocations, a purchase of sovereignty, secession, schism, founding |
| **Law** | `law_authority_of(place)` | whose law is enforced there: its watch, its record, its arrests | the watch row's group (`authorities.watch_group`), as today | the sovereign's appointment, `privatise`, occupation (martial law), liberation |
| **Market** | `market_authority_of(place)` | who may set its market's policies (tax rate, licence, ban, monopoly) | the sovereign, else nobody (the authored rows stand) | the sovereign's grant or charter (a corporation's arcology market, a free city's charter); occupation (requisitions only, never the rates) |
| **Customs** | `customs_authority_of(region)` | who levies customs entering a region, to which treasury | the customs row's faction, as today | the region's sovereign by policy; peace terms |
| **Occupier** | `occupier_of(place)` | whose force holds it now | none | a force taking it; a force leaving or losing; liberation |

**Property is not an authority over a place.** It is the economy's ownership of things in it: buildings, a business,
a district's or an arcology's holdings. `owner_of` stays the economy's (`property.py`), and politics only requests
transfers (sections 13, 17).

**Three concepts per policy** (Q-370):

| Concept | What it is | For each policy |
|---|---|---|
| **sovereign** | the political government of the territory | names the place's sittings and its legitimacy's ground |
| **policy authority** | the one polity allowed to set that policy there | market rates, licences, bans and monopolies: the market authority. Customs: the customs authority. The watch's size (`guards`, paid by the settlement's treasury): the sovereign, since the town pays. The law's strictness and curfew: the law authority. Relief and levies: the sovereign |
| **revenue recipient** | the account the money goes to | market tax: the settlement's treasury, always (the economy's, as today). Licence fees: the settlement's treasury, as today (`market_trade.py:192-197`). Customs: the customs authority's treasury. Fines: `treasury:<law authority>` once that polity's treasury exists, else sunk, as today (`crime/record.py:378-383`); so giving a law-holding faction a polity treasury turns its fines from a sink into income, and only in a world with politics. Dues: the sovereign's treasury, from the settlement's (section 13) |

A polity brings a proposal only where it holds **that proposal's** policy authority. One issue may mix them:
on `crime` and `order`, `watch_up` is the sovereign's and `crackdown` the law authority's, so each polity's
available proposals on an issue are those it may set. A corporation holding its
arcology's market authority by charter sets the tax there, and the city can't, even though the city is sovereign.
The tax still goes to the arcology settlement's treasury.

**Scopes** (Q-370):

- **The chain is region > settlement > location.** Crime already resolves a place, then its settlement
  (`crime/law.py:84-89`), and the economy's markets are settlements. An authority held over a region is inherited by
  its settlements, and a settlement's by its locations.
- **Overrides.** An authority held lower in the chain overrides the inherited one, for that authority only. The five
  authorities resolve independently. An empire's region, a free city inside it and an arcology inside the city can
  each hold a different authority over the same street.
- **A market authority needs a market.** Market policies act on an economy settlement. An arcology with a market
  authority of its own must be its own settlement in the economy's profile; a location without one inherits its
  settlement's market authority, whatever it is granted.
- **Customs** resolves per region. Today `customs_on` charges every customs row in a region (`laws.py:158-161`),
  and that stays the baseline. Once a world has politics, the bundle checks and the Forge reject two customs rows in
  one region, so each region has at most one customs authority.
- **No ties.** Two polities never hold the same authority at the same scope over the same place. The Forge and the
  bundle checks reject it, including a region's sovereign against a place's sovereign that isn't its vassal or its
  grant.

**Martial law is a watch, not a word.** The crime rules enforce a law through a watch row (`world_model.watch`): its
`npc_ids` are the watch's people, and a law with no valid jail is no law (`crime/law.py:96-102, 140-142`). Today
every reader takes the rows straight from the world (`crime/law.py:70-72`, `dialogue/threats.py:45`), and
`row_for` takes the first that matches (`crime/law.py:84-89`). So:

- **One resolver, `watch_rows(simulation)`, at the one choke point.** Every crime reader takes the world, not the
  simulation (`crime/law.py:70, 84, 92, 110, 119, 140, 210, 216`, `hunters.py:58`, `reach.py:56`,
  `notice.py:114`), and gets it from `L.world_of(simulation)` (`crime/law.py:38-39`). So `world_of` returns the
  world with its `watch` replaced by `watch_rows(simulation)`, and `dialogue/threats.py:43-45` does the same. With
  no politics, `watch_rows` returns the authored rows unchanged, in their order.
- **An overlay replaces, never adds.** An overlay row for a `location_id` stands in place of the authored row for
  that `location_id`, at the same position in the list, so `row_for` finds it.
- **A suppressed law's rows are left out.** While the sovereign's law is in hiding at a place, its rows there are
  not returned, so `law_of_guard` and `guards` no longer treat the hidden watch's people as guards. They become
  ordinary people of the resistance bloc (section 14).
- **The occupier's row:** its group is the occupier; its `npc_ids` are the garrison force's named people (with none,
  its commander, and with no commander a named officer the population rules make for the force, seeded by the force
  and day); `strictness` and `corrupt` by the occupier's kit (a warlord's corrupt and strict, an empire's strict);
  its jail the place's jail. Strictness and corruption belong to a law, not a place: strictness is read from the
  law's first row and `corrupt` from any of its rows (`crime/law.py:210-217`), so an occupier's law takes them from
  its first overlay row, and every overlay row of one occupier carries the same values.
- **The economy's `guards` is never written.** It is the count of watch and clerks the town's treasury pays
  (`markets.py:308`, `world.py:266, 321`). A garrison is paid by its own polity's `payroll` obligation (section 13),
  never by the town.
- **Lawless occupation.** A force holding a place without `garrison` orders writes no row, and an occupied place
  with no jail has a row but no law. Either way, no arrests, as a law without a valid jail is today.
- **On liberation** the overlay row is removed and the authored row returns.

**The rules:**

- **Every reader keeps its baseline.** The watch rows through `watch_rows`, the economy's law fields through
  `effective_laws` (section 8). `authorities.watch_group` runs only when the profile is derived (`markets.py:311`), so the
  overlay goes on the derived fields, never behind `faction_of`. With no overlay, every answer is exactly today's
  (pinned by the golden).
- **Each authority changes only by its own events.** A conquest changes the occupier, not the sovereign. A
  privatisation changes the law, not the market. A takeover of a corporation changes who controls it, never what it
  owns or which authorities it holds (section 17).
- **A kit says which authorities it takes when it wins ground.** A feudal sovereign takes law and market. A
  corporate sovereign of an arcology takes law by contract and leaves customs to the city. A syndicate never becomes
  sovereign: its power is protection, influence and paid votes.
- **The polity card** shows each authority that differs from the sovereign ("the Ford: the Duke's; held by Lord
  Aric's men; the Duke's law in hiding").

## 5. The polity

A polity is either **authored** (a canon faction row with a `polity` block) or **runtime** (made in play by
politics).

- **`kit`** (section 1).
- **`form`**, a closed list (Q-339): `ruler`, `council` or `ruler_and_council` (section 11). An ungoverned place has
  no sovereign. It is not a form.
- **`ground`**: the places and regions it is sovereign over at the start, **authored explicitly** (by the bundle or
  the Forge). Watch rows and customs rows never make ground: they make the law and customs authorities. Ground is
  optional. A syndicate, a movement or a government in exile has none, and acts through blocs, protection, forces and
  claims.
- **`claims`**: places it claims but doesn't hold (a government in exile, a claimant). A claim gives no authority.
  It is what a war's `liberation` or `succession` aim names.
- **`seat`**: its seat of government (a place). Sittings, a ruler's court and new levies happen there.
- **`blocs_in`**: polities in which it acts as a bloc.
- **`sits`**: days between sittings (a ruler 3, a council 7, Q-342).
- **`treasury`**: `treasury:<polity id>` (section 13).
- **`words`**: the world's own words over its kit's.

**Runtime polities** are made by a grant to a new holder, secession, schism, founding, a claimant's war, or a new
company. Politics owns their making, deterministically:

- **Their id** is `polity:<cause>:<subject>:<day>` (for example `polity:founded:location:ford:212`), stable and
  campaign-local. The world's canon is never written.
- **A runtime polity carries:**
  - its name and description;
  - its kit and form, its founder and the cause;
  - its offices and holders, its blocs and their starting influence;
  - its ground and claims, its relations, vassalages and treasury.
- **Its name** comes from the world's naming templates (a bundle may give them, by kit), else the kit's generic
  pattern filled from the place and founder ("the Free Town of the Ford", "Ardyn Holdings"). The model may propose a
  better name as words after it is made, checked like any proposal. The game master never makes one (Q-87).
- **At most 12 runtime polities a campaign** (Q-365).
- **Dissolution.** A runtime polity dissolves after 30 days in which all of these hold:
  - no ground and no claims;
  - no office held by a living person;
  - a treasury balance of 0, with no standing income;
  - no shares held by or in it, no forces, captives, unsettled obligations, vassalage, war or relation other than
    `peace`.

  Authored polities never dissolve. They may be left with nothing.

## 6. Offices and holders

- **An office** has an `id`, its title, its `kind` (`ruler`, `chair`, `seat`, `officer`), its holder (a person's id,
  the hero, or none), its `succession` and its `eligibility`.
- **Succession** (closed):
  - `heir`;
  - `chosen` (by the seats);
  - `elected` (by the blocs, on a `term`);
  - `appointed` (by the ruler or the liege);
  - `contest` (a duel, a tournament or a trial, by kit);
  - `seized` (only through a challenge or a conquest).
- **Eligibility** (closed, by kit and office):
  - `kin`: of the holder's line (the world's people with a family tie);
  - `member`: a person whose home is in the polity's ground, or who holds an office of it;
  - `seat_holder`: a current seat;
  - `bloc_backed`: backed by a bloc of at least 15 influence;
  - `contender`: anyone who enters the contest at the place.

  A republic's general may stand for doge if they are a `member` and `bloc_backed`, and a feudal crown passes only by
  `kin` unless seized.
- **An officer** (marshal, treasurer, head of security) holds one lever and carries it out by their stance: an
  honest treasurer pays the watch on time, a corrupt one skims. A marshal commands the polity's forces.
- **The chair** breaks a council's ties. In `ruler_and_council` the ruler is not a seat, and the chair is its own
  office (chancellor, chairman). With no chair, a tie keeps things as they are.
- **Absence is not vacancy.** A holder travelling, leading a force or on the polity's errand keeps their office. An
  office falls vacant on:
  - the holder's death or abdication;
  - removal by a decision or a challenge;
  - capture by another polity, for longer than 14 days without ransom;
  - being missing (no whereabouts known to the polity) for 30 days.
- **A holder is a person,** met, remembered, bribed, hurt and killed like anyone else. **Loyalty** to the ruler
  (−100 to 100) is kept for each vassal and officer.

## 7. Blocs

- A bloc is a faction row, a polity acting as a bloc (`blocs_in`), or a bloc row of the polity's own. A brokers-plan
  guild may be one.
- **Influence** in its polity, 0 to 100, the polity's blocs summing to 100. It moves weekly by at most 5 points a
  bloc, from the week's world. It is renormalised with integers, the remainder going to the largest bloc (ties by
  id).
- **Stances** on each issue, −2 to +2, **public and private** (Q-341). Votes use private stances. The cards and the
  narrator see only public ones.
- **Leanings** on particular proposals, −2 to +2, where a bloc's view differs from its issue stance: a merchant bloc
  for acting on `scarcity`, +2 on `import`, −2 on `emergency_levy`. A vote on a proposal reads its leaning, else the
  issue's stance. Kit archetypes give default leanings, and a bundle may set its own. A holder whose public vote contradicts their public stance loses 2
  regard with the bloc that believed them.
- **Each seat is held for a bloc,** or for none. The hero has standing with each bloc.

## 8. Issues, proposals, policies and kit moves

**Issues** are a closed list. Each has a closed set of **proposals**, the steps a polity can take on it:

| Issue | Proposals (closed) | Who carries it out |
|---|---|---|
| `scarcity` (a staple short) | `relief` (the treasury feeds the households), `tax_cut`, `import` (the treasury buys a load from the nearest market with a surplus, carried as a caravan), `export_ban` (the staple's group banned from leaving the ground), `emergency_levy` (tax up to fund relief) | economy |
| `crime` | `watch_up` (more paid watch), `crackdown` (strictness up and a curfew), `bounty` (a wanted person), `pardon` (fines halved for a week) | crime, economy |
| `beasts` (a pressure's creatures) | `bounty`, `levy` (a force sent to hunt), `ignore` | crime, pressures, war |
| `treasury` (thin) | `tax_up`, `customs_up`, `watch_down`, `sell` (property or rights, by kit) | economy |
| `trade` | `embargo` on a polity, `lift`, `customs_down` | economy |
| `security` (a rival's raids or force nearby) | `levy`, `alliance` (an offer to a polity), `tribute` (offered), `war` | politics, economy |
| `ambition` (a weak, rich neighbour) | `war`, `sovereignty_sale` (an offer to buy), `demand_tribute`, `vassalage` (an offer) | politics |
| `loyalty` (a disloyal vassal or officer) | `revoke`, `appease` (a grant of coin), `replace` | politics, economy |
| `order` (unrest) | `relief`, `watch_up`, `crackdown` (strictness up and a curfew, −regard with the commons) | economy, crime |

- **A policy** is the standing result of a proposal: a value on a closed list of steps (a tax: none, light, usual,
  heavy, crushing). It is stored in politics and **resolved by one function** (Q-343):

  ```
  effective_laws(world_model, politics, place_or_region) -> EffectiveLaws
  ```

  **`EffectiveLaws` is an overlay on the derived profile, not on the rows** (section 0). It holds the fields the
  economy reads at run time, as the profile has them, with the day's policies of each field's policy authority
  (section 4) over them:
  - the profile's `laws` list (customs rates, licences, embargoes, runtime bans, monopolies and export bans);
  - for each settlement: `tax_k`, `faction` and `guards`. `faction` is replaced **only where a market authority has
    been explicitly set** (by a grant, a charter or a peace); otherwise it keeps its derived value, the watch row's
    group (`markets.py:311`). A sovereign holds the market authority by default, but that default never rewrites
    `faction`, so giving a world politics doesn't move `factions_spend` or empty its embargoes.

  The signature is `effective_laws(simulation, day) -> EffectiveLaws`. The stored profile is never re-derived or
  rewritten. The economy's model for day `d` is the profile with these fields replaced, built once per day by the
  scheduler (section 10). **Every reader** reads it:
  - `tax_k`: `world.py:230`, `market_trade.py:164` (with `market_trade.model_of`, the hero's own path),
    `livelihood.py:239`;
  - `faction`: `laws.py:152` (`embargoed`), `world.py:525` (`factions_spend`);
  - `guards`: `world.py:266, 321`, `livelihood.py:89`, `markets.py:608`;
  - `laws`: every reader of the profile's laws list.

  A grep for each field in build step 1 lists any reader this misses, and moves it too.

  **What can change at run time and how:**
  - **Rates** (tax, customs, licence) replace the field.
  - **Guards** don't follow the tax. Derivation sets `guards` only where a settlement taxes, but a policy that
    drops the tax to none keeps the derived `guards`, paid from the treasury's cash, until a `watch_down` policy
    lowers them. **`watch_up`** raises `guards` by half (rounded up) and `watch_down` halves them. The town pays its
    watch, so these are the sovereign's policies (section 4), never an occupier's or a contracted law's.
  - **Bans and monopolies** made at run time act only at the trade and caravan checks: a banned good isn't sold in,
    or carried into, the ground; a monopoly refuses sales by anyone but its holder. The derived goods lists and
    holders never change.
  - **`export_ban`** is a new law kind (`laws.KINDS`) with a caravan departure check: a caravan carrying the banned
    group doesn't leave the ground.
  - **Strictness and curfew aren't laws of the market.** They have a resolver of their own, `watch_policy(simulation,
    law, day)`, read by the crime rules, and are the law authority's policies. **`crackdown`** raises the law's
    strictness one step (`crime/law.py:210`), through `watch_rows`, and sets a curfew. A `curfew` is new crime-rule
    work (none exists today): an offence for being out at night where the law holds, built in build step 5 with the
    rest of the political day.
  - **Relief, imports and payments** are obligations (section 13), not laws.

  Ending a policy restores the derived baseline. A world without politics resolves to the stored profile exactly.
- **Kit moves** are the engine's other decisions, each built once and allowed by kits (Q-355):

| Move | Kits | What it does |
|---|---|---|
| `appoint` | every kit | names a person (or the hero) to an appointed office, or offers it |
| `grant` | feudal, imperial, republic | gives ground to a holder: a vassal polity (an existing one, or a runtime one) is made sovereign there, under a vassalage |
| `revoke` | feudal, imperial | ends a vassal's ground; the vassal may rebel |
| `marriage` | feudal, clan, imperial | two houses allied by a marriage between their people (Q-360) |
| `privatise` | civic, corporate | the law authority of a place contracted to a corporation's security, for a fee (an obligation) |
| `election` | civic, republic, frontier | an office's term ends and the blocs choose |
| `excommunicate` | theocratic | a holder or polity cut off: its *grace* falls, its faithful turn |
| `tribute` | warlord, clan, feudal, imperial | a standing payment from a weaker polity (an obligation) |
| `protection` | syndicate, warlord | a place's traders pay (an obligation on their holders); refusal invites a raid |
| `ransom` | every kit | a captive offered back for a price (section 16) |
| `sovereignty_sale` | feudal, imperial, republic, corporate, civic | a bilateral sale of sovereignty over named ground: both sovereigns' decisions pass, the buyer's `purchase` obligation is paid, and sovereignty changes the day after payment. It never moves property: buildings stay their owners' |

Corporate takeovers are share purchases, not a move. They change control, never identity (section 17).

## 9. Legitimacy, and the region's stability

Each polity has **legitimacy**, 0 to 100, shown in its kit's word and tiers.

**Causes and kit weights** (× 0 to × 3; the other kits name their nearest column):

| Cause (kind) | Base | Feudal | Corporate | Civic | Warlord | Theocratic |
|---|---|---|---|---|---|---|
| `scarcity`: a staple short in its ground | −1 a day | ×1 | ×0 | ×2 | ×1 | ×1 |
| `unrest` in its ground | −2 a day | ×1 | ×1 | ×2 | ×0 | ×1 |
| `unpaid`: its forces' or watch's pay failed (section 13) | −2 a day | ×1 | ×2 | ×1 | ×3 | ×1 |
| `surplus`: the treasury's week, income above spending | +1 a week | ×0 | ×3 | ×1 | ×0 | ×0 |
| `battle` won or lost | ±5 | ×2 | ×1 | ×1 | ×3 | ×1 |
| `ground` gained or lost (sovereignty) | ±10 | ×2 | ×2 | ×1 | ×2 | ×1 |
| `occupied`: its ground held by an enemy | −1 a day | ×2 | ×1 | ×2 | ×2 | ×1 |
| `defied`: a decision against a bloc above 30 | −3 | ×1 | ×1 | ×1 | ×0 | ×1 |
| `exposed`: a holder's crime made public | −10 to −25 | ×1 | ×2 | ×2 | ×0 | ×2 |
| `claim`: the ruler's claim at succession, lawful vs seized | +10 / −15 | ×2 | ×0 | ×2 | ×0 | ×1 |
| `answered`: a decision that answers the hardest-pressing issue | +3 | ×1 | ×1 | ×1 | ×1 | ×1 |
| `relieved`: a pressure in its ground ended | +5 | ×1 | ×0 | ×1 | ×1 | ×2 |
| `quiet`: a week with no negative cause | +1 toward `resting_legitimacy` (by the Politics setting: 60, or 50 when Turbulent, Q-362) | all ×1 | | | | |

**Aggregation (architecture, not balance):**

- **By kind, not by instance.** A day's effect of a kind is its base × the kit's weight × a breadth factor:
  - one subject: ×1;
  - two subjects: ×1.5;
  - three or more: ×2.

  Ten short settlements are a crisis, not ten crises.
- **One crisis counted once.** A cause is keyed by its root subject. An `unrest` event whose source is a shortage
  replaces that market's `scarcity`, and a sacked town's shortage is counted as `occupied`, not also as `scarcity`.
- **Cooldowns.** A one-off cause (`exposed`, `defied`, `battle`) counts once per subject per 7 days.
- **Daily caps:** at most −6 and +4 a day in all.

**What legitimacy does:**

- below 40, unrest's daily chance in its ground doubles and vassals' loyalty drifts down;
- below 25, challenges may come (section 12);
- below 30, the council may block a ruler's prerogative (section 11);
- it shades the hero's petitions and its forces' morale.

**The region's stability stays the causal runtime's (Q-344).** `political_stability` keeps its one owner, the causal
runtime, and its writers today (pressure effects). The causal runtime gains politics' readings as inputs. Each causal
tick, a governed region's stability drifts by at most 1 toward a target:

> target = 0.5 × the sovereign's legitimacy + 0.5 × 60 − 15 if occupied − 5 for each running unrest (at most 3)

The causal runtime owns that formula. Politics never writes the dimension.

## 10. The world's day: a chronological scheduler

The world tick today runs each daily system over the whole range of days crossed, one after another. Each reads the
turn-start document, and the economy advances every day inside one call. Politics can't simply run after the
economy: over a ten-day journey, a policy decided on day 3 must change the market on day 4, and an army marching on
day 5 must close a road on day 6.

**A day scheduler owns every daily and hourly system** (Q-366, revised; Q-369). Politics changes the law's
authority, people's whereabouts and the region's stability inputs within an interval. So the law's tick, people's
goals and the causal runtime can't keep running over the whole interval against the turn-start document. Each system
keeps its own rule, run for one day at a time against the working state.

**Three points in each day.** A turn's interval, from its start minute to its end minute, is cut at each midnight it
crosses. Each piece is a **segment** of one day `d`. A day's systems hang on three points, so that each runs once a
day whichever turn happens to contain it:

- **the day's turn-over,** at the midnight that begins `d`: what happens once a day;
- **the day's minutes,** for each segment of `d`: what happens by the clock;
- **the day's close,** at the midnight that ends `d`, before the next day's turn-over: politics' reactions and
  sittings.

**Crossing a midnight.** A turn's interval is `(before, after]`, so the midnight `d × 1440` is crossed by the one
turn whose interval holds it, and a turn that ends exactly on it crosses it while the next turn, starting there,
doesn't. Today's daily systems already agree on this: goals' beats and party wages run the days
`before // 1440 + 1` to `after // 1440` (`routines.py:321`, `upkeep.py:46`), and the economy runs `after // 1440`
(`world.py:735`), so each fires day `d` when the clock reaches `d × 1440`. Under the scheduler they keep that
meaning: beats are still stamped `at_minute = d × 1440` (`routines.py:349`), `CompanionPaid(day = d)` and the
economy's `LAST_DAY = d` are unchanged, and the animals run `from = to = d` (`carrying.py:116, 125`). At the turn-over,
`daily_beats` and `party_upkeep` are called for that day alone, through a `day=` entry point each (called with
`before = d × 1440` they would run nothing).

**The guard, `DayBegan(d)`.** One change both records and guards the turn-over:
- **What it holds:** the world tick's `runtime_state` gains `day_turned`, the last day whose turn-over ran.
- **What it does:** the reducer sets `day_turned = d`, and refuses the change unless `d == day_turned + 1`, as
  `EconomyAdvanced` refuses a day out of turn (`reducer.py:630-632`). It is registered in `CHANGE_WRITES` as writing
  `time` (the mechanic-owners test checks that entry covers `runtime_state.day_turned`). `DayBegan` is its only
  writer: `day_turned` stays out of `WORLD_TICK_RUNTIME_KEYS` (`changes.py:1057-1059, 1075-1080`), the list of what
  `WorldTicked` may write.
- **One guarded unit:** the close of `d − 1` runs immediately before `DayBegan(d)`, and the turn-over's steps
  immediately after. A close is never run on its own, so sittings can't run twice on a shared midnight.
- **Its start:** the upgrade sets `day_turned` to the clock's current day (`absolute_minutes // 1440`). An existing
  campaign's next turn then runs the turn-over of the next midnight it crosses, and nothing twice.
- **New campaigns:** launch seeds `day_turned = absolute_minutes // 1440` beside the economy's founding
  (`published_launch.py:527-528`), since a new campaign is created at the current version and no upgrade runs on
  it, and its first day is the world's own, not 0.
- **The scheduler emits `DayBegan` only for days above the mark,** treating a missing mark as `before // 1440`, and
  asserts the invariant `day_turned == before // 1440` at every turn start, and `LAST_DAY == day_turned` wherever
  there is an economy (both are founded at `clock // 1440`, `published_launch.py:527-528`,
  `upgrades/world_economy.py:47`). The reducer's refusal is a safety net, and it too reads a missing mark as the day of the clock in the document it is given, so a document that predates the mark is never refused for that alone.
- **The body step** doesn't threaten it: `lived_through` only adds minutes before the world tick runs over the
  total (`run.py:281-287`), and only the world tick moves the clock (`TimeAdvanced` only bumps `tick`,
  `reducer.py:841-842`).

**At the turn-over of day `d`, once:**

1. **Effective from today.** Decisions and moves made at `d − 1`'s close take effect: policies, authority changes
   (and their overlay watch rows), obligations.
2. **The world's place at midnight:** the clock, the environment (weather and sky, on main), and everyone's
   whereabouts and presence at the midnight (`world_tick.py:108-111`), against the working state.
3. **War's day** (section 16): orders, a day's marches, battles, sieges, occupation, risings. Its results (closed
   routes, blockades, requisitions, forces' demand, captives' whereabouts) go into the working state.
4. **People's day:** their goals' beats for `d`, with step 2's whereabouts (captives held, commanders with their
   forces, the fallen gone).
5. **The story's clocks and the party's wages** for `d`. `arc_day` runs once a day, not once a turn, and its cap of
   10 gains a call becomes 10 a day (`world_tick.py:126-127`, `clock.py:92-96`). Its thresholds compare minutes
   with anchors (`clock.py:92, 120, 131, 153, 194`), so checked only at midnights, a threshold that falls mid-day
   is met at the next midnight, up to a day later than today. This is part of build step 3's expected golden
   change. Its model jobs keep the turn's
   revision in their key: re-asking under a new revision is how a job lost to an undone turn gets a fresh key
   (Q-115, `clock.py:113-116`). Those keys are therefore per turn (Q-376).
6. **The economy's day:** `economy_day` for `d` alone on the working copy, where:
   - its model is the profile with `effective_laws` as of `d` (section 8);
   - `conditions_d` (route conditions with war's closures, `routes.py:110-154`) and `pressures_d`
     (`events.py:171-172`, `world.py:35, 69`) are recomputed from the working copy, not read once a turn;
   - obligations due on `d` are executed at their named point in the economy's day (section 13), and their results
     recorded in the ledger.
7. **The hero's animals,** after the economy, as today (`world_tick.py:134-143`): their upkeep for `d`, one payment,
   to the settlement where the hero is at step 2 (today one summed payment to the hero's settlement at the tick's
   start, `carrying.py:110-136`).

**Over the day's minutes, for each segment of `d`:**

8. **The world's place at the segment's end:** clock, environment, whereabouts and presence, as today at the turn's
   end minute (`world_tick.py:47-65`).
9. **The law:** `law_tick` over the segment's minutes, with `d`'s law authorities, the watch rows through
   `world_of` (section 4), and step 8's whereabouts as `pending` (as today, `world_tick.py:117-118`). A decision or
   report falling due is carried out by the law that holds the authority then. A case stays with the law that
   recorded it (Q-361). The weekly recovery runs once for each week ended inside the segment, blocked only by an
   identification in that week (today it is multiplied by the weeks crossed and blocked by any identification in
   the interval, `tick.py:178-185`). Trespass rolls are keyed by the segment's end minute and the day, and
   `warned_turn` becomes the day warned (`trespass.py:221-247`).
10. **The causal runtime's ticking hours inside the segment** (below), with `d`'s legitimacy, occupation and unrest
    as its stability inputs (section 9).

**At the day's close of `d`, run as the start of `d + 1`'s guarded unit:**

11. **Politics' reactions and sittings.** Legitimacy and loyalty from the day's results in the working copy
    (obligations' results from step 6, battles from step 3); allegiance, resistance and challenges on the week's
    day. Then sittings due on `d` decide; their decisions take effect at `d + 1`'s turn-over.

**Where a turn's cut falls.** Steps 8 and 9 act at a segment's end minute: whereabouts and presence are taken
there, `discover` picks who finds an act by who is there then (`discover.py:73-92`), and trespass rolls are keyed by
it. A turn that ends at 08:00 is a moment the world is looked at, as today. So a cut in the middle of a day can
change who saw what. A cut at a midnight changes nothing, because the turn-over and the close sit on the midnight
whichever turn holds it. The equivalence gate therefore cuts its turns at midnights (below).

**After the last segment, once a turn**, as today:

- **The body:** `lived_through` and `body_step` (`run.py:281-285`) run before the world tick, with rolls keyed by
  the turn: members' needs, `survival.elapse`, setbacks and forced sleep (`body.py:94, 101, 109, 112`). They can
  lengthen the turn itself (`body.py:64-68`).
- **`turn_consequences`** (`run.py:287-296`), from the end state: hauling offers and their forfeited deposits,
  shortage quests, pressures' side quests, `credit_turn` (repayments and seizures, one loan's move a turn,
  `credit.py:510-513`, whose `owed` feeds the economy's next day, `world.py:103-108`) and `arc_turn`.

Both are about the hero and what the hero is shown after a turn. They stay per turn, and the equivalence gate names
them as exceptions (Q-376).

**Throttles become calendar rules** (Q-369). A per-turn cap makes one long turn differ from many short ones, so each
is restated on the world's clock:

- **People's goals:** `DAYS_AT_ONCE` is retired. Goals roll `BEATS_PER_DAY` beats every day, whatever the turn's
  length. A week's travel is a week of other people's lives. If that is too busy, `BEATS_PER_DAY` and the world
  activity setting lower it for every turn length alike.
- **The causal runtime** (Q-375):
  - `MAX_PRESSURE_TICKS` is retired.
  - **The day's ticking hours** are a seeded calendar: `CAUSAL_TICKS_PER_DAY` hours of each day, scaled by the world
    activity setting, chosen by the roll `causal:hours`, keyed by the day. Today their number is rolled with
    `roll_key=turn_key` (`world_tick.py:147-148`).
  - **A segment ticks** at each of its day's ticking hours that it crosses, and each tick is keyed by its day and
    hour, not the turn (`world_tick.py:152`).
  - **The rate:** a first value of 4 a day, with 2 a day the fallback if the latency gate fails on 30-day jumps.
    *(Built: 24 a day, every hour, today's pace for an ordinary turn. At 4, the starter world's reasonable player
    completed 2 quests in 500 turns instead of 9, because the pressures' side quests came six times slower. A 30-day
    jump ticks 720 times, about 3.6 s for the whole world tick on Aurelia.)*
    A 30-day turn then runs 120 ticks (60 at the fallback), against 12 today and 720 at one an hour. Below 2 a
    day, Q-369 narrows instead of reintroducing a per-turn cap.
  - **Applied keys:** today the causal runtime stores the keys it applied, at most 256, in `runtime_state`, to stop
    one turn being ticked twice on one document (`session/causal_turn_runtime.py:53-74`, `world_tick.py:153-154`).
    Keyed by day and hour, ticks only ever rise, so the stored set becomes a high-water mark (the last day and hour
    applied), and a tick at or before it is refused. A rewind restores `runtime_state`, mark included.
    `WORLD_TICK_RUNTIME_KEYS` (`changes.py:1057-1059`) gains the mark, which `WorldTicked` writes.
- **Anything else** turn-shaped found while moving a system into the scheduler gets the same treatment, or is
  listed in Q-376 as an explicit exception.

**The working state carries forward through the reducer.** After each step, the scheduler folds that step's
changes into its own working copy of the document **with the reducer itself** (AL019: only the reducer changes a
document; nothing is saved until the turn commits, AL018). It calls the reducer with `owned=True` on that copy:
the reducer otherwise copies the whole document on every call (`reducer.py:2544-2549`), which 30 days of steps would
make ruinous. The next step reads the working copy, never the turn-start document.

**What the scheduler returns:**

- **Each day's changes, in order, behind a `DayBegan(day)` marker.** A change is frozen and takes no extra fields
  (`changes.py:15-16`), so it can't carry its day. The marker is also the turn-over's guard: it sets `day_turned`,
  is refused out of order, and is registered in `CHANGE_WRITES` (`test_mechanic_owners.py:115`) as writing `time`
  (above).
- **One `EconomyAdvanced` per economic day,** never merged. Other changes write the economy's book between days:
  party wages through `PurseChanged` (`upkeep.py:58-59`), the animals' food holder (`carrying.py:135`), bounties
  drawn from a town's treasury through `BountyPosted` (`bounties.py:100-128`, `reducer.py:2437-2441`). Each moves
  coin with an overdraft-refusing `transfer` (`coin_book.py:142-170`), so a merged change, placed at the last day,
  would reduce a day-`j` bounty against the turn-start treasury, or overwrite a day-`j` payment with an older whole
  record. Instead, `EconomyAdvanced` gains a `reported()` summary (its days and counts), as `WorldTicked` has
  (`changes.py:1071-1073`, `run.py:88-91`), so a 30-day turn's report carries 30 short lines, not 30 ledgers.
- **Two `WorldTicked` per segment,** summarised as today: one for step 8's clock, environment and presence, folded
  before step 9 so the law's tick and `bounty_id` read the segment's clock (`L.today`, `L.now`,
  `bounties.py:115-118`); and one for step 10's causal ticks. `WorldTicked` alone writes `environment` and the causal
  runtime keys (`changes.py:1057-1059`); `JournalWritten` and `DayBegan` write other parts of `runtime_state`. Today `world_tick` passes the minutes in by hand and merges its sections
  itself (`world_tick.py:117, 150-151`); the scheduler folds instead.

The commit reduces that list from the turn-start document. A gate checks that it reaches exactly the working copy.

**Equivalence is a gate** (Q-369, Q-376). No turn the game makes today is a multi-day stay in one place: a `wait`
is at most 12 hours (`waiting.py:8, 28-29`), "until tomorrow" about 45, and an away tick at most 12 ticks of 10
minutes (`run.py:415-416, 431`). In live play the only long turns are travel. So:

- **The fixture (test only):** the gate drives the turn pipeline's apply step with a synthetic resolution of `n`
  days, the hero idle at one place, every world system running, the hero's and party's needs off, and no open
  loans, hauls or running arc threads. One resolution of `n` days, from midnight to midnight, against `n`
  resolutions of one day each, on every fixture world, for `n` = 1, 3, 10 and 30. A save and load between any two
  of the short turns changes nothing.
- **Equal:** every section, byte for byte, except those per turn by nature: the turn counter, revision, journal,
  interaction records, the body's results, the arc's job keys, and what `turn_consequences` makes and its effects
  downstream (Q-376).
- **Travel, which is what guards live play:** a travel turn is checked against single-day travel turns, each cut at
  a midnight, on what doesn't depend on the hero's path: politics, war, the economy without the hero's own trades,
  and the law without the hero's own acts. On main, stored skies depend on the hero's region
  (`weather.regions_to_keep`), so they're excluded from the travel check.
- **What it needs:**
  - `advance(a, b)` equal to chained single days, which is already pinned for fixed inputs
    (`test_world_economy.py:116-122`, `test_world_economy_roads.py:164-173`); the per-day `economy_day` above gives
    it changing inputs;
  - the throttles above restated on the calendar;
  - every seed on the path made by `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`
    (`determinism.py:37`, as `routines.py:347` does), never keyed by the turn.

If Q-369 is answered the narrower way (scheduler-state equivalence), the gate covers politics, war, the economy and
the law, and lists each other section it leaves out.

**What the causal history keeps (2026-12-22).** The day's drift is applied as its own batch, and the history is
trimmed only when replaying it gives the state it stands at. The replay took every event as one batch, so in a world
with politics it never matched and nothing was ever trimmed: 1,077 events, 5.9 MB of a 15-day campaign, copied on each
turn and replayed every hour. `causal_runtime.replay_causal_events` replays the batches as they were applied. A
campaign that grew this way is trimmed at its next tick.

## 11. Sittings, agendas and votes

**The agenda** for a polity due to sit:

1. **Each issue's pressure, 0 to 100,** from normalised signals (first values):
   - `scarcity`: 10 × the days the worst staple has been short, + 20 for each further settlement short;
   - `crime`: the world's disorder, not the hero's record. Three parts:
     - **pressures:** 20 for each running pressure in its ground whose name or summary carries one of the crime
       words of `events.py`'s `unrest` kind ("crime", "bandit", "raid"), at most 60;
     - **caravans lost to people:** + 10 for each caravan lost this week on a route in its ground (a route's
       `regions`), at most 30. The economy records each loss as a `notable` row of kind `caravan_lost`, with its day,
       route, market and owner, kept 60 days (`caravans.py:124-130`, `world.py:704-706`, `figures.py:176`). Today a
       route's danger comes only from creature pressures (`routes.py:110-124, 147`), so `conditions` gains the
       **source** of each route's danger (`creature`, `war`, `raid`), and the loss row the source at its departure.
       Only `war` and `raid` losses count here; creature losses count under `beasts`. A caravan's loss day is fixed
       when it departs (`caravans.py:60-66, 384-385`), so danger that rises later doesn't touch caravans already on
       the road;
     - **the law's cases:** + 5 for each case its law identified this week, **at most 30, so the hero alone can never
       make a crime wave**;
   - `beasts`: the highest pressure's severity in its ground, + 10 for each caravan lost to creatures there this
     week, at most 30;
   - `treasury`: 100 × (1 − cash ÷ four weeks of obligations), floored at 0, and **0 when it has no obligations**;
   - `trade`: 60 for an embargo against it, + 10 for each caravan of its lost this week;
   - `security`: 40 for a rival's force within 2 days' march, + 20 for each raid this week;
   - `ambition`: for the best neighbour `n` (sharing a border or road, not an ally, liege or vassal):
     the kit's `aggression` (engine data, 0 to 1: warlord 1.0, imperial 0.8, feudal 0.7, clan 0.6, corporate and
     syndicate 0.5, theocratic and frontier 0.4, republic and sect 0.3, civic 0.1)
     × (50 × max(0, P_own − P_n) ÷ max(P_own, 1) + max(0, 60 − L_n) ÷ 2 + 10 if `n`'s treasury is the larger),
     at most 100. `P` is power: the sum of its forces' strength × quality, or its levy's capacity when it has none.
     `L` is legitimacy;
   - `loyalty`: the worst vassal's or officer's disloyalty ÷ 2;
   - `order`: 50 per running unrest;
   - **plus** the hero's heard petitions (section 18).

   An issue counts where the polity holds the policy authority of at least one of its proposals, and only those
   proposals are eligible (section 4).
2. **The matter** is the highest issue at 30 or above. Ties go by the list's order.
3. **Selecting the proposal is code's, and preferences play no part in it** (Q-374):
   - **available:** a proposal the polity can fund (the treasury covers its first week of obligations) or that
     funds itself (`emergency_levy`, `tax_up`). An unavailable proposal is never brought, whatever else it scores;
   - **ranked** among the available by its **effect** (engine data, 0 to 3, how much it answers the issue), plus
     the **kit's preference** (engine data, −1 to +1: a corporation prefers `tax_cut` to `relief`, a theocracy
     `relief`), plus its **expected legitimacy** (the causes it would end, by the kit's weights, ÷ 5).

   The best is brought, with the second as the alternative. Ties go by the list's order. With none available, the
   matter is announced as "no means to answer", and takes the `answered` cause's opposite (−3).
4. **Announcement** 3 days before the sitting, at the polity's board and as a rumour.

**Passing it is the members'.** The vote (below) reads each member's leaning on the proposal brought. Supporting
action on a shortage isn't supporting every action on it.

**The sitting**, by form:

- **`ruler`:** the ruler decrees: their private leaning × 2, plus their favoured blocs' × (influence ÷ 25),
  plus a favour or a bribe. For, the proposal passes. Against, the alternative is weighed the same way, and if that
  fails too, nothing is done. A tie is the only roll (`politics:decree:<polity>:<day>`).
- **`council`:** each seat votes by the same sum. A majority passes it, and a tie goes to the chair (with none, it
  fails).
- **`ruler_and_council`:**
  - **issues** are the council's: it votes, and the ruler may veto once. A vetoed proposal returns at the next
    sitting, where the ruler can't veto it;
  - **prerogatives** are the ruler's alone, named by kit: war and peace, `appoint`, `grant`, `revoke`, levies. The
    ruler decides them by their own sum, and the council can't refuse;
  - **below 30 legitimacy,** a prerogative needs the council's majority as well.
- **When the hero holds the deciding office, the hero decides** (section 19).

**The vote's terms** for a seat: their private leaning on the proposal (else their stance on its issue) × 2, plus
their bloc's (the same way) × (influence ÷ 25), ±2
for a favour the hero called in, +3 for a bribe, and +1 toward acting when legitimacy is below 40. A sum above 0 is
for.

The decision is committed (`PolicyDecided`, `KitMoveDecided`, `PolicyVetoed`), with the public vote. It takes effect
the next day, and is posted and spread as news.

## 12. Succession and challenges

**Succession** fills a vacant office on the next political day. An office its world left with nobody in it (a World
Forge world writes most of its seats so) is open too: the hero may stand for it, be given it or back somebody for it,
and it is filled once somebody is put forward. Until then it stays empty and its seat votes with its bloc:

- **Candidates** are everyone eligible (section 6): the bloc's named candidates, the eligible people of the
  polity, the hero if eligible and standing (section 19), and the hero's backed candidate.
  - `chosen` and `elected`: each candidate's support is their closeness to the voters' private stances, plus the
    blocs' influence behind them, plus the hero's backing. The highest wins (ties by id).
  - `contest`: candidates fight. People fight by level and a seeded roll. The hero fights a real combat.
- **No one eligible:**
  - the liege appoints;
  - else, the strongest bloc names one of its members;
  - else, a **regency**: the seats govern without the office, deciding issues only, until someone is eligible.
- **While a `ruler` office is vacant,** prerogatives wait. Issues are decided by the seats where there are any.

**Challenges to the centre** come when legitimacy is below 25 (a rebellion, when a vassal's loyalty is below −50).
They are rolled once a week, seeded `politics:challenge:<polity>:<week>`, from 10% at 24 to 40% at 0, scaled by the
Politics setting (Q-349, Q-362). **Secession** and the resistance's **rising** (section 14) have local triggers of
their own and don't wait on the centre's legitimacy (Q-373).

**Allegiance** is a place's own loyalty to its sovereign, −100 to 100, kept for each governed settlement. It starts at
50 (30 after a cession), and moves weekly, by at most 5, from local causes:

- a heavy or crushing tax: −2;
- a shortage the sovereign left unanswered: −3;
- relief given: +3;
- sacked: −10, once;
- its strongest bloc's stances far from the sovereign's sitting decisions: −1;
- a quiet week: +1 toward 50.

A legitimate empire can hold a province that wants out.

| Challenge | Kits | When | Success | Failure |
|---|---|---|---|---|
| `uprising` | all but corporate | `unrest` running, the commons above 30 | the ruler removed; the commons' candidate holds | a `crackdown` and `watch_up`, standing lost by those tied to it |
| `coup` | all | the military office's bloc, or one above 40, far from the ruler | that bloc's candidate holds (`seized`) | the plotters captured; their bloc's influence halved |
| `claimant` | feudal, imperial, clan | a living person with a claim | a war of succession: the claimant's runtime polity (section 5) | the claimant flees or dies |
| `rebellion` | feudal, imperial, warlord | a vassal's loyalty below −50 | the vassalage `disputed`, a war (section 15) | the vassal submits; its ground revoked |
| `no_confidence` | corporate, civic, republic | legitimacy below 25 | the ruler replaced by the seats' or blocs' choice | the ruler stays; the backers lose influence |
| `schism` | theocratic, sect | a faithful bloc far from the ruler | a runtime polity takes the places where that bloc is strongest | the schismatics excommunicated |
| `secession` | all | **whatever the centre's legitimacy:** a settlement whose allegiance is below −50 for two weeks, with a credible local organization (a local bloc above 30, and a person there eligible to rule it). Its own weekly roll, `politics:secession:<place>:<week>`, 10% rising to 40% at −100 (Q-348, Q-373) | a runtime polity, sovereign there, or the place joins a neighbour that accepts it | a force sent; allegiance −10 |

**After a coup or an uprising:**

- the old ruler is captured, exiled or killed (by kit and seed), and, alive and free, becomes a claimant;
- their appointees' loyalty to the new ruler starts at −50;
- their bloc's influence is halved;
- vacated offices follow succession.

The main story's force may start a challenge only where its arc names it, through these same changes (Q-351).

## 13. Money: the politics–economy contract

Politics never moves coin or goods. It writes **obligations**. The economy executes them on their day, in its book,
and records the **result**. Politics reads the result the same day, from the working copy, at the day's close (step 11)
(section 10).

**A polity's treasury** (Q-367):

- **Every polity has one,** `treasury:<polity id>`. For an authored faction that already has a customs treasury, it
  is the same account. (No shipped bundle has `economy_laws`, so none has one today.)
- **Opened** by the economy when politics founds the polity (`TreasuryRequested`). **Nothing is minted at run time**
  (Q-371). Its founding cash comes from a named source:
  - **an authored polity:** the bundle's explicit `treasury`, else 0. A world may give its polities a starting
    subsidy, but only as an explicit world-start source the economy mints once, at the campaign's start, and records
    as minted;
  - **a granted polity:** a `transfer` from its liege, part of the grant's decision (it may be 0);
  - **a hero-founded polity or company:** what the hero transfers (section 19);
  - **a secession:** its settlements' treasuries' cash above their reserves, moved by `transfer` (the town's own
    money, now its government's);
  - **a schism:** the parent's treasury × the departing bloc's influence ÷ 100, a seizure the economy executes as a
    `transfer` (the parent's loss);
  - **a claimant:** the claimant's own purse and what its backing blocs' members give (`transfer`s).
- **Never spent by `factions_spend`.** A polity's treasury keeps what it holds for its obligations. The economy's
  daily spending of faction treasuries keeps working only for factions that are not polities, so a world without
  politics is unchanged.
- **Its income:**
  - its customs (as today);
  - **dues** from the settlements in its ground (below);
  - **fines** where it holds the law authority: fines already go to `treasury:<group>` whenever that account exists
    (`crime/record.py:378-383`, `market_trade.py:88-91`), so opening a polity's treasury turns its law's fines from
    a sink into income. This is the one existing flow a polity treasury changes, and only in a world with politics;
  - tribute, indemnities, ransoms, sales of rights. Licence fees stay the settlement's (section 4).

**Dues, measured precisely** (Q-371). A town treasury is spent by more than repairs: `staff()` funds wages from all
its cash (`world.py:315-330`), caravan escorts are paid from its cash above the reserve (`caravans.py:373-374`), and
the hero's employer may be the town (`livelihood.py:220-225`). And its wages are paid before its tax comes in
(`world.py:660-675`). So dues are set apart the day they're earned, where no payer can reach them:

1. **A daily tally, only where dues are owed.** The tally's presence is the signal: when a settlement comes to owe
   dues, politics opens a `tax_today` field on its treasury row at the turn-over, with a `DuesOpened` change, and closes
   it with `DuesClosed` when the settlement no longer owes (each with its `CHANGE_WRITES` entry). The field is the
   economy's: its reducer branch owns it, and politics only asks for it, as with obligations. Escrow left when dues
   close is paid at once to whoever is sovereign that day. The economy's `buy()` adds each market-tax payment to `tax_today` where the
   field exists. A world without politics has no such field, and its book is unchanged. Tax the hero pays reaches the
   treasury through `MarketGoodsMoved`, as a transfer whose reason is the market tax (`market_trade.py:174-179`); the
   reducer adds it to `tax_today` only where the field exists, without resolving sovereignty, and it counts at the
   next economic day (section 10).
2. **Net tax receipts.** After `demand` and `business_costs`, and before `caravans.depart`: `tax_today` minus that
   day's wages for its watch and clerks (paid earlier that day by `payroll`), floored at 0. Not gross receipts (the
   town's watch comes first), and not the surplus after repairs (repairs come after the liege).
3. **Escrow.** At that same point the economy moves the sovereign's share (by kit, 20% by default) of the net
   receipts out of the settlement's treasury into an escrow account, `dues:<settlement>` in `treasuries`, and
   resets `tax_today`. Every later payer, the caravans' escorts, `draws()`, tomorrow's `staff()` and the hero's
   wages, sees the money gone. A share the treasury can't cover moves what there is, and the rest is owed.
4. **Paid weekly.** On the sovereign's dues day, the economy executes a `transfer` of the escrow to the treasury of
   whoever is sovereign that day, and records the result. An occupier's `requisition` may take the escrow as well
   as the treasury; what it takes shows as `short` in the sovereign's result.

**Where obligations run in the economy's day** (`world.py:660-675`): after `demand`, `business_costs` and the dues'
escrow, before `caravans.depart` and `draws()`. Payrolls first (forces and contracted watches), then transfers, then
purchases, requisitions and forage, each kind in obligation-id order. An import's load leaves with that day's
caravans.

**Conservation is a gate.** Across any run, the world's coin changes only by the economy's existing mints and sinks
and by world-start subsidies. Every political flow is a transfer between accounts.

**Obligations** (closed kinds):

- `payroll`: a force's upkeep, or a contracted watch;
- `transfer`: relief, tribute, an indemnity, a ransom, a bribe's payment, an appeasement, a privatisation fee;
- `purchase`: an import load, shares (section 17), property in an asset sale, sovereignty in a `sovereignty_sale`;
- `requisition`: an occupier taking stock or cash from a market it holds;
- `forage`: a force feeding from a market's stock.

Each has a payer, a payee, an amount or goods, a day, and a `standing` flag for a recurring one.

**Results:** `paid`, `short` (part paid, with what was paid), or `refused` (no account, or a payee gone). Every result
is recorded in the economy's ledger, keyed by the obligation's id. The ledger keeps 30 days (`figures.py:175`), so
politics reads each result the day it is recorded and keeps what it needs in its own `obligations` record. Politics
reacts only to results:

- a short payroll lowers morale or is `unpaid`;
- a refused transfer is a broken treaty;
- a short import means less relief.

**Settlement treasuries stay the settlement's.** The market tax still goes to the town's treasury and pays its watch,
as today. A polity reaches it only through dues, and, where it holds the market authority, through `effective_laws`
setting the rate.

## 14. Ground: sovereignty, occupation and resistance

Three distinct states for each place (Q-347, Q-356):

| State | Meaning | Changes by |
|---|---|---|
| **sovereign** | whose polity it lawfully is | peace terms; `grant` and `revoke`; `sovereignty_sale`; secession; schism; founding |
| **occupier** | whose force holds it now | a force taking it: an assault won, a surrender, a district held 3 days (corporate); a force leaving or beaten; liberation |
| **resistance** | who contests the occupation, from inside | made when a place is occupied against its sovereign; ended by liberation, by a peace that cedes the place, or by being crushed |

**Occupation:**

- **The law authority passes to the occupier** (martial law) for as long as it holds. The sovereign's law goes into
  hiding: its watch's people stay in the place as ordinary people of a resistance bloc, or flee.
- **The market's laws stand.** The occupier may `requisition` (obligations on the market's holders and treasury,
  executed by the economy). The market tax still goes to the town's treasury, which the occupier may requisition from.
- **The sovereign's legitimacy** takes `occupied` each day. The occupier's ground grows only at a peace.
- **Records:** the hero's record stays with each law (Q-361). While the occupier enforces, the sovereign's record is
  not enforced there. It is enforced again on liberation. The occupier's law knows only what its own people saw.

**Resistance:**

- a bloc of the sovereign's loyalists in the place, with influence from the place's legitimacy before it fell;
- each week it may raise a **partisan** encounter on the occupier (an ambush on its roads, a sabotaged supply); the
  sovereign may fund it (an obligation);
- the hero may join it: its jobs come through the existing sources;
- **a rising** is the resistance's own military event, apart from section 12's political uprising, and needs no
  low legitimacy anywhere (Q-373):
  - **when:** the resistance's influence there is 30 or more, and the occupier's garrison is below half the bands
    that took the place, or below the resistance's influence ÷ 10 bands;
  - **rolled** weekly, `war:rising:<place>:<week>`: 15%, + 5% for each week the sovereign funded it, + 10% while
    the hero fights with it;
  - **won:** the garrison routs and the place is liberated (the occupier's overlay watch row removed, the
    sovereign's law back);
  - **lost:** the resistance's influence is halved, and its named people are captured.

**As designed for play** (improvements-after-vesper-9.md, 7). What the hero can do about an occupation, built in
`rules/politics/resistance.py`. The numbers are first values.

- **Who gives the work:** a living, grown person whose home is the occupied place, in no office or bloc of the
  occupier's: first those tied to the sovereign (its offices, watch, blocs and groups), then any resident while the
  place's allegiance to its sovereign is above 0. Whoever gave the last job there stays the one to ask. A hero in an
  office of the occupier's is offered nothing. With nobody loyal left there is no work, and asked, the game says so and
  what else would end the occupation: the garrison beaten or gone, or a peace.
- **The jobs are quests,** offered like a trader's load by a loyal person the hero stands with: one open at a time in a
  place, one offered a day, an untaken one lapsing after a day, all of them ended with the occupation. They pay no coin.
  - While the resistance is under 30, **carry word** to another of the place's people or **bring food** to the one who
    asks, in turn: each done raises it by 10.
  - At 30 or more, while the garrison is too strong for a rising, **an ambush on a patrol**: the act
    `politics:ambush:<place>`, three checks of d20 + half the hero's level against 11, two of them needed. Won, the
    garrison loses a quarter of the bands that took the place (a half rounded up, at least 1), never its last. Lost, the
    garrison loses nothing and the job is over; another is offered another day. A fourth check is for not being seen: a
    hero who fails it has committed `sabotage` under the occupier's law. One ambush a day. It isn't offered against a
    last band.
  - Once a rising is possible there is no job: the promise takes its place.
- **The promise** `politics:promise:<place>`: whoever gives the work asks the hero to fight in the rising, names the
  night and says that it can fail. It is kept with the place and the week (`hero.rising`). It counts if the hero is
  anywhere in that settlement when the week is rolled, asleep or not, and not on the road. The roll ends it.
- **Paid weeks:** at each week's end the sovereign sends the resistance a week's upkeep of one band, to the place's
  households, when its treasury keeps four such weeks behind it. A payment the economy made counts one week
  (`occupied.<place>.paid`); a lost rising starts the count again.
- **The chance** each week: 15%, + 10 points while the hero counts, + 5 for each week paid, at the Politics setting's
  rate (Turbulent half as much again), at most 90%. On Calm a rising is rolled only where the hero counts, at the
  Normal rate.
- **The night itself** has no scene of its own. The day's close tells how it went, a lost rising too, and that the hero
  was in it. A garrison that leaves is told as leaving, and no longer as thrown out.
- **Deferred:** wounds from an ambush, a partisan encounter without the hero, and the capture of the resistance's named
  people after a lost rising.

**Sovereignty changes** (a peace that cedes, a grant, a sale):

- the new sovereign's kit decides which authorities it takes (section 4);
- holders of the old polity there flee, are captured or swear to the new one, by loyalty and stance;
- residents stay;
- the place's legitimacy for its new sovereign starts at 30 and rises by kit.

**Maps never change shape.** Only colours, borders and who stands at the gate change.

## 15. Between polities: relations, vassalage and peace

**Relations** between two polities that share a border, a road or a war: `ally`, `peace` (the default), `rival`,
`embargo`, `war`.

- `embargo` resolves through `effective_laws` (the economy's `embargo` law) and a `trade_war` event.
- `rival` is set by crimes against the other's holders, raids, a decision that harms the other's markets, or a
  refused treaty.
- `ally` comes from a decision both polities pass, or a `marriage`. Allies are called to a war, and each answers at
  its own sitting.

**Vassalage is a contract,** apart from relations: `{liege, vassal, owes: {levy, dues, votes}, state, since}`.

- **`state`:** `active`, `disputed` (a rebellion or a liege's war against its vassal), or `ended`.
- **What is owed** is executed: dues as obligations, levies as forces joining the liege's war, votes as a vassal's
  seat at the liege's court.
- **A rebellion** sets the contract `disputed` and the relation `war`, while the contract still exists. Its peace
  ends it (`ended`, independence) or restores it (`active`, with the vassal's ground revoked or kept by the terms).
- A vassal may declare war only with its liege's leave, or by rebelling.

**War aims** (closed, chosen with the decision):

- `conquest`: named places;
- `tribute`;
- `vassalage`;
- `succession`: a claimant seated;
- `punishment`: an indemnity;
- `independence`;
- `liberation`: a place the polity is sovereign over, occupied by the enemy.

**Peace.** A war score per side is the share of the war's battles won and of its contested places occupied, weighted
70/30.

- **Proposed:** when one side's score passes the aim's need (60 for conquest, 40 for tribute or punishment), or a
  side's legitimacy or treasury breaks for a week, peace is proposed at the losing side's next sitting on the
  winner's aim, scaled by the score.
- **The terms:**
  - places ceded (sovereignty transfers; occupations elsewhere end);
  - indemnities and tribute (obligations);
  - a vassalage;
  - a claimant seated;
  - captives returned.
- **Refused:** the war goes on. **A white peace** is proposed at both sittings after 60 days with neither side past
  half: all occupations end and ground stays as it was.

## 16. War: forces, battles, sieges, occupation and captives

Wars are real (Q-346). Armies march on the world's roads, fight, besiege and occupy. A battle is decided by the rules,
and the hero's part in it is played as ordinary scenes and fights. There is never a tactical map.

**A force:**

- `polity`;
- `strength`, in bands of ten (an integer);
- `quality`, 1 to 5, from kit and era;
- `morale`, 0 to 100;
- `supply`, days of food, at most 10;
- `commander`: a person, the hero, or none;
- `named`: the named people serving in it;
- `at`: a place, or an edge and its progress;
- `orders`.

**Orders are structured:** `{"kind", "target", "objective"}`.

- **`kind`** (closed): `hold`, `march`, `besiege`, `assault`, `raid`, `garrison`, `return`, `disband`.
- **`target`:** a place or a region.
- **`objective`** (closed): `capture`, `relieve`, `intercept` (a force), `defend`, `forage`, `withdraw`.

A marshal's orders are chosen by code from the war's aim and the marshal's private stance. The hero's are their own.

**Raising and reinforcing:**

- A `levy` decision raises bands at the polity's seat over `RAISE_DAYS` (3): a feudal levy from its ground's
  population, which lowers each market's output while they serve (an economy input); a corporation hires (a
  `purchase` obligation).
- New bands join a force at the seat, or form a new one if the cap allows. A force away from the seat receives them
  by a `march`.
- **Caps:** 3 forces a polity, 12 a world, and 4 battles a day (Q-363). Engagements beyond the fourth wait for the
  next day, in the order of their place's id: their forces stand where they are, neither marching nor fighting,
  and fight first the next day.

**Supply and upkeep:**

- **Upkeep** is a standing `payroll` obligation. Short, morale falls 10 a day. Below 20, a band in five deserts each
  day, and the deserters become a wayside band on the roads within a day's march.
- **Supply:**
  - in its own or an ally's ground at a market, a force buys food as demand (refilled to 10);
  - elsewhere it falls by 1 a day;
  - with `forage`, it takes from the place's market stock (a `forage` obligation, executed by the economy as stock
    lost) and stays full;
  - at 0, morale falls 15 a day.

**Marches** move on the route graph by the travel plan's edge times × the kit's march pace (a feudal host ×2).

- A force on the hero's road that is hostile to them is met as an encounter: stopped, tolled or arrested by its law.
- War's closures enter the economy's **route conditions**: an edge with a hostile force on it is `open: false` for
  caravans, and a raided region's danger rises.

**Battles.** Forces of polities at war at one place or edge fight that day.

- **Sides:** each force joins the side of its polity's war. Allies and co-belligerents (at war with the same enemy,
  not with each other) form one side. Where three polities are all at war with each other, the strongest two sides
  fight first, and the third fights the winner the next day.
- **Once a day:** a force fights at most one battle a day.
- **Power:** strength × quality × (morale ÷ 50), with these modifiers:
  - the commander's level and stance: ±20%;
  - defending a walled place: +50%;
  - the hero's part: up to ±30%.

  One seeded roll of ±15% (`war:battle:<place>:<day>`).
- **Losses:**
  - the loser loses 20 to 50% of its bands, rounded up, at least 1 band;
  - the winner loses a third as many, rounded down;
  - each side's losses are split among its forces by their strength, the remainder to the largest (ties by id).
- **Retreat:** the loser retreats to the nearest place (by route time) that its own or an ally's polity is sovereign
  over or occupies and the enemy doesn't occupy, ties by id. With none, or with morale below 20, it routs: its
  survivors desert.
- **Named people:** a commander falls or is captured on a seeded roll (`war:commander:<force>:<day>`). Each named
  person in a losing force falls with a chance equal to their force's share of bands lost ÷ 2 (seeded per person),
  and a captured or fallen person is a person's change the population owns.

**The hero in a battle.** The hero chooses a side or stays out.

- **On a side,** the battle is a **battle scene** of up to three fights in the combat rules:
  - a vanguard;
  - a champion or officer;
  - a line or a gate.

  Each won is +10% to their side's power, each lost −10%, and fleeing −5%.
- **In command,** the hero picks a tactic (Q-358), in the kit's words:
  - `hold`: defenders +20%;
  - `charge`: attackers +20%, losses doubled;
  - `flank`: after a scouting success, +25%;
  - `feint`: the hero's check against the enemy commander.
- **Defeat in a battle** is the stakes rules' defeat. Hardcore ends on it (Q-359).

**Sieges are the economy's shortage, caused by war.**

- A besieging force sets a **blockade** on the place: every route into it is closed in the route conditions, so no
  caravan arrives and the economy's stock runs down by its own rules. Politics computes no shortage of its own.
- **The defenders:** a garrison force, or the place's watch as a band.
  - They surrender when the market's staples have been out for 5 days (the economy's shortage counter) or their
    morale breaks.
  - Each day the attacker may `assault` (a battle with the defender's +50%) or wait.
  - A relieving force fights the besiegers.
- **A corporate kit doesn't besiege.** A force ordered to `hold` a district the enemy doesn't garrison occupies it
  after 3 days.
- **The hero during a siege:** inside, smuggling food (the economy's goods, past the blockade), opening a gate (a crime
  against the defender's law), or a sally. Outside, scouting, poisoning stores, carrying messages. Each is a check
  that shifts a battle or the siege's days.

**Captives** (people of rank: holders, commanders, heirs):

- **Taken** in a battle, at a surrender, in a coup, or by the hero (a capture after a fight won, Q-182's yield).
- **Held** at a place the captor governs or occupies with cells (`jail_id`), else with a force. A captive's
  whereabouts are an overlay that `routines.whereabouts` reads, as the brokers plan's floor overlay does, so they
  leave their routine.
- **Ransomed:** the captor's sitting may offer a `ransom`, priced by rank, which the captive's polity pays through an
  obligation. On payment they are released at the captor's border.
- **Released or exchanged** at a peace. **Freed** by the hero, which is a crime against the captor's law, or a deed
  for the captive's polity.
- A captive held for longer than 14 days without ransom leaves their office vacant (section 6).
- **The hero captured** is the crime rules' imprisonment by the captor's law, as today.

## 17. Corporations: shares and the board

A corporate polity's control is ownership, not influence (Q-368, Q-372):

- **100 shares,** held by people, blocs, other polities, the hero, or the corporation itself (treasury shares, which
  neither vote nor take dividends). The bundle or the Forge sets the starting holders.
- **The charter** fixes the **board's size**: 5, 7 or 9 seats (7 by default).
- **Seats are apportioned** among the voting shareholders by largest remainder: each holder's quota is their shares ×
  seats ÷ the voting shares, the whole parts first, then the remaining seats by the largest fractional parts (ties by
  id). A holder with a seat names who sits in it (themselves, or a person of theirs).
- **Every board vote is weighted:** each seat's vote counts its holder's voting shares ÷ that holder's seats. The
  CEO is chosen by such a vote, and so is every board decision.
- **A share's price** is the treasury's cash plus the corporation's property's worth (the economy's valuation) ÷ 100,
  × its *confidence* ÷ 60.
- **Buying shares** is a `purchase` obligation from a willing seller, the economy executing the transfer:
  - a holder sells when the price is above their own valuation (greed and stance shade it);
  - the treasury sells its own shares only by a board decision.
- **A takeover changes control, never identity.** A holder of more than half the *voting* shares (treasury shares
  don't count) controls the board. Each seat is
  apportioned again at once, and the new board chooses the CEO. Corporation A stays Corporation A:
  - it still owns its property;
  - it is still sovereign wherever it was;
  - its contracts (a privatised watch) stand until its board ends them;
  - it gains a `controller`: the controlling holder, shown on its card. If that holder is another polity, A acts as
    that polity's bloc where they share a council.

  A **merger**, an **asset sale** (property, through the economy) and a **sale of sovereignty** (`sovereignty_sale`)
  are separate transactions, each decided by both boards.
- **Dividends are a rule of their own,** not the economy's stakes (whose high-water payouts carry no ownership):
  - weekly, the board pays out the kit's share (50% by default) of the week's net income above four weeks of
    obligations;
  - paid per voting share, as `transfer`s to each holder;
  - with nothing above the reserve, nothing is paid, and *confidence* takes `unpaid` if a dividend was promised.

  The economy executes the transfers. Voting rights and the payout rule are politics'.

## 18. The hero's influence and part

**Five kinds of influence,** each read from what already exists or recorded once:

| Kind | Read from | Counts most for |
|---|---|---|
| **personal** | each holder's regard for the hero (people's memory) | petitions, favours |
| **standing** | standing with each bloc and polity | elections, backing a candidate |
| **renown** | battles won, pressures ended, masters slain, brokers' grades (a political tally per world) | feudal, warlord, clan, sect offices; commanding |
| **wealth** | the hero's purse, property and shares (the economy's valuation) | republic and corporate power; bribes; buying in |
| **office** | the offices the hero holds | what they may decide and command |

A kit weights them for each use. A rich merchant has a voice in a republic but can't command a feudal host. A famous
knight can command but can't buy a board seat.

**The hero's moves:**

| Move | How | What it changes |
|---|---|---|
| **Petition** a holder | an ask through their disposition (`real-people.md`): personal influence, standing, and the petition's distance from their public stance | heard: +20 pressure on the petition's issue at the next sitting, or a ruler's next decree shaded by +1 |
| **Call in a favour** | a promise or debt in people's memory | one vote +2 the hero's way; the debt spent; one a holder a sitting |
| **Bribe a vote** | a **political bribe rule** of its own (`rules/politics/bribe.py`): offered to a holder whose greed is 3 or more; the price is a season of their office's pay, × 2 for a ruler; the roll greed vs candour (`politics:bribe:<turn>:<npc>`); paid as a `transfer` | taken: +3 on one vote and a secret fact the hero and holder share. Refused: a `bribery` offence with the holder's law authority, −15 regard. Exposed later: legitimacy `exposed` and a record for both |
| **Back a candidate** | publicly, at a succession | the hero's standing and renown add to their support; the winner owes a favour, and the losers remember |
| **Expose** a holder | proof from a quest, a job or a theft, made public | `exposed`; a corrupt officer removed; a `loyalty` or `order` matter on the agenda |
| **Stir or calm** a crowd | a check at a place with unrest | the week's challenge chance ±5 points |
| **Fight** for a side | battle scenes, sieges, raids, resistance, war jobs from brokers | battles, sieges, occupation |
| **Remove** a holder | the crime system | vacancy and succession; the record and the blocs' memories |
| **Serve** | an office offered (section 19) | the first rung of rule |

**Since the Vesper-9 playtest (2026-12-22):**

- A petition says what it is about, and a second one replaces the first and says so.
- The rolls of a petition, a bribe, a battle, a feint and a scouting carry what the play screen shows of a roll
  (`politics/acts`). Without it, every one was saved and then answered with a server error.

## 19. The hero in power (Q-338)

The hero can rise to rule, if they want to. Nothing pushes them. A hero who never seeks office plays as before.

**The ladder,** by kit:

| Rung | Feudal | Corporate | Civic | Warlord / clan / sect | Frontier |
|---|---|---|---|---|---|
| **Servant** | a knight, sworn to a lord | a contractor, then an employee | a deputy, an aide | a fighter of the band | a deputy |
| **Officer** | a marshal, a steward | a head of security, a CFO | a police chief, a minister | a lieutenant | a sheriff |
| **Holder** | a vassal lord of a granted fief | a board seat (15 shares) | an elected councillor or mayor | an elder | a mayor, a judge |
| **Ruler** | a duke, then a king | a CEO, chosen by the board (which control of the shares names) | a governor, a president | a warlord, chief, sect master | a baron of the territory |

**The ways up:**

- **Offered.** A ruler `appoint`s or offers an office to a hero who is eligible, has standing 50 or more, and has a
  deed for the polity.
- **Granted.** A ruler `grant`s ground to a hero holding an office. The hero becomes the ruler of a vassal polity
  (runtime, section 5).
- **Elected.** The hero stands in the polity's ground with a bloc of 15 or more backing them. The first place (a
  ruler's or a chair's) asks standing 25 or more with the polity too, and may be stood for from a lesser office of it.
- **Contested.** The hero enters a contest where they are a `contender`.
- **Married.** Through `marriage`, once the party plan's romance has it (Q-360).
- **Seized.** A coup the hero leads (a bloc above 30 behind them), a claimant's war won, or a conquest by the hero's
  own forces, ended by a peace that cedes the ground to the hero's polity.
- **Bought.** Shares, a board seat, control of a corporation (section 17), or a company founded with a charter (a
  runtime corporate polity with the hero's cash as its treasury). Control makes the hero the controller and lets them
  name the board and so the CEO; the hero is the corporation's ruler only if they take the CEO's office themselves.
- **Founded** (Q-364). An ungoverned place (no sovereign) becomes the hero's polity when **all** of these hold:
  - **control:** the hero's band holds it 7 days in a row, with no hostile force there and no occupier;
  - **followers:** at least 5 sworn to the hero (party members, hirelings and people whose regard is 50 or more and
    who agree), 10 for a place with no residents;
  - **local support,** in a settlement, either of these:
    - **a backing bloc:** a local bloc of 30 or more influence, with standing 25 or more for the hero, backs the
      founding (the preferred way: it is politics, not arithmetic);
    - **a representative sample:** at least 5 residents, or a third of the settlement's people, whichever is more,
      with regard 20 or more for the hero. Fewer met residents is not enough, however friendly;
  - **viable revenue,** either of these:
    - a **sustainable income:** the place's projected weekly income (dues from its market's average net tax
      receipts over the last four weeks, plus customs if it holds a border) covers the new polity's projected weekly
      obligations;
    - **capital:** eight weeks of those obligations transferred from the hero's purse.

    A market alone isn't revenue.

  The polity is made in the kit of the hero's choosing among those their world's era suggests, or any the world
  allows.

**When the hero holds office:**

- **A seat** votes at sittings the hero attends. The notice comes on the announcement day. An absent seat abstains.
- **A ruler** holds court: the sitting is a **court scene**. The steward (an officer the hero names) brings the matter,
  the scored proposals and the alternative, the blocs' public stances, the treasury and the forces. The hero decides,
  raises a matter of their own (one a sitting), and makes their prerogatives' moves.
- **Absent** (Q-357), the steward decides:
  - by the hero's **standing orders**: a chosen proposal or a stance per issue, set once and changed at any court;
  - else by the steward's own private stance.

  Urgent matters (a siege of their ground, a challenge, a rebellion, a war declared on them) come to the hero as
  messages they may answer from anywhere: a reply is a decision.
- **Duties:** what their kit owes (dues and levies to a liege, results to shareholders, elections on a term).
  Legitimacy, loyalty, blocs and challenges apply to the hero exactly as to anyone. **A hero can be overthrown:**
  captured, exiled or killed by the stakes rules and the kit, and left a claimant if alive.
- **The polity's treasury** is not the hero's purse. Taking from it is embezzlement, a crime their own blocs can
  expose.
- **Adventuring goes on.** The steward keeps the polity running.

## 20. What other rules gain

- **Economy:**
  - `effective_laws` over the derived profile's `laws`, `tax_k`, `faction` and `guards`, read by every reader
    (section 8); runtime bans, monopolies and the new `export_ban` at the trade and caravan checks;
  - obligations executed at their named point in the economy's day, and recorded;
  - `economy_day` run one day at a time by the scheduler, with route conditions and pressures recomputed each day;
  - polity treasuries opened, kept from `factions_spend`, and funded by dues;
  - war's route closures and blockades in `conditions`, and each route's danger tagged by its source;
  - levies' lost output, forage and requisitions as stock changes;
  - new event kinds `sack` and `refugees` (bounded), with source `politics`.
- **Crime and law:**
  - `watch_rows(simulation)` in place of every direct read of the watch rows, with overlays and suppressed laws
    (section 4);
  - the `watch_policy` resolver (strictness) and a new curfew offence;
  - records kept by each law and enforced where it holds authority (Q-361);
  - war crimes as offences against the law wronged;
  - the political bribe's offence.
- **Combat:** battle scenes as ordinary fights. The battle's sum is politics'.
- **Encounters and the wayside:** hostile forces met on the road; deserters, raiders and partisans as bands.
- **Travel:** forces on the route graph; closed edges and blockades block lines.
- **Routines:** captives' and commanders' whereabouts overlay; goals' beats run one day at a time in the scheduler,
  with `DAYS_AT_ONCE` retired (section 10).
- **The law's tick:** run one segment at a time in the scheduler, against that day's authorities and watch rows; its
  weekly recovery per week; trespass keyed by minute and day (section 10).
- **The story's clock:** `arc_day` once a day, its jobs keyed by the day (section 10).
- **The hero's animals:** upkeep paid daily, after the economy, where the hero is (section 10).
- **Party:** sworn followers for founding; hirelings as a garrison; marriage (Q-360).
- **Brokers:** war, resistance, bounty and relief work as opportunities (a source `politics`).
- **Main story:** a polity force acts through politics' interfaces when its arc names it (Q-351). A hero who rules
  may be its target.
- **Population and people's memory:** holders, commanders, the levied and captives are people; favours, bribes,
  betrayals and battles are memories.
- **The causal runtime:** legitimacy and occupation as inputs to `political_stability`'s drift (section 9); its
  ticks on a seeded calendar of `CAUSAL_TICKS_PER_DAY` hours, with `MAX_PRESSURE_TICKS` retired and its applied
  keys a high-water mark (section 10).
- **The economy's book:** each settlement's `tax_today` and dues escrow (section 13).

## 21. Reading the player, cards and the map

- **The polity card:**
  - who is sovereign here, and every authority that differs (law, market, customs, occupier);
  - its kit and form in the world's words;
  - its holders (met ones by name);
  - its legitimacy in its word, its policies, relations, vassalages and wars;
  - the next sitting's matter and day.
- **The court card** (a hero who rules): the matter, the scored proposals, the blocs' public stances, the treasury,
  obligations due, forces, standing orders.
- **The war card:** aims and score, known forces and their last seen places, sieges, occupations, captives.
- **Intents:**
  - `petition`, `back`, `stand`, `bribe_vote`, `court`, `orders` (standing orders);
  - `command` (a force's orders);
  - `join` (a battle's side or the resistance);
  - `found` (a claim to an ungoverned place).
- **The map:**
  - sovereigns' colours at the region level, with occupied places hatched in the occupier's colour;
  - borders, embargoes and fronts;
  - forces where the hero knows them (seen, or heard with the rumour's age).

## 22. What is stored, owners and changes

**A new section, `politics`, in `simulation_state`** (a new document version; keys named once in
`foundation/state/sections.py` and `access.py`):

- `polities`: `{polity id: {kit, form, origin (authored or runtime: cause, founder, day), name, offices, loyalty,
  legitimacy, causes (the day's aggregation and cooldowns), blocs, stances, policies, seat, next_sitting, matter,
  shares (corporate)}}`;
- `authority`: `{place or region id: {sovereign, law, market, customs, occupier, resistance, since}}`, the overlay
  that the five readings take over their baselines, inherited from regions and overridden by places (section 4);
- `watch_overlay`: occupiers' watch rows by place (section 4);
- `allegiance`: `{settlement id: value}` (section 12);
- `controller` on a corporate polity (section 17);
- `vassalages`, `relations`, `wars`;
- `forces`, `sieges`, `captives`;
- `obligations`: what politics requested and not yet settled. Their results are in the economy's ledger;
- `decisions` (60 days kept), `petitions`, and the hero's `offices` and `standing_orders`;
- `last_day`: the scheduler's last day run, refusing a day out of turn as the economy does.

**Other sections gain** (each in the same document version):

- **the economy's book:** each settlement's `tax_today`, and the escrow accounts `dues:<settlement>` in
  `treasuries` (section 13); the loss row's and route condition's danger `source` (section 11);
- **the causal runtime's `runtime_state`:** a high-water mark (the last day and hour applied) in place of the set of
  applied keys (section 10);
- **the law book:** `warned_turn` becomes the day warned (section 10).

**The upgrade** builds `politics` from canon factions with a `polity` block and the existing `leader`. A world with
none gets an empty section and resolves every reading to today's (Q-340).

**Owners** (section 3's flow, as the review asked):

- **`PipelineMechanic` (the hero's acts):** `politics` (petition, back, stand, bribe a vote, court, standing orders,
  found) and `war` (command, join), each with its owner in `MECHANIC_OWNERS` and its changes in `CHANGE_WRITES`.
- **`TICK_OWNERS` (the day):** `rules/politics/day.py` (sittings, legitimacy, allegiance, succession, challenges,
  occupation), `rules/war/day.py` (forces, marches, battles, sieges, risings). **The scheduler** belongs to the
  session, not to a rule: it takes over the world tick's daily section, calls each tick owner for one day at a time,
  and folds their changes with the reducer (section 10). The existing tick owners keep their modules and rules.
- **`CONSEQUENCE_OWNERS` (after a turn):** `rules/politics/outcomes.py`: a holder killed or captured by the hero, a
  crime exposed, a battle scene's fights committed.

**Changes:**

- decisions and moves: `PolicyDecided`, `KitMoveDecided`, `PolicyVetoed`, `CourtDecided`, `StandingOrdersSet`,
  `PetitionHeard`;
- offices: `OfficeFilled`, `OfficeVacated`;
- the polity's state: `LegitimacyMoved`, `LoyaltyMoved`, `AllegianceMoved`, `BlocsShifted`, `SharesMoved`,
  `ControlChanged`, `DividendsDeclared`, `PolityFounded`, `PolityDissolved`;
- authority and treaties: `AuthorityChanged`, `VassalageChanged`, `RelationChanged`, `WarDeclared`, `PeaceMade`;
- war: `ForceRaised`, `ForceMoved`, `BattleFought`, `SiegeChanged`, `RisingResolved`, `CaptiveTaken`,
  `CaptiveReleased`;
- requests and outcomes: `ObligationRequested`, `ChallengeResolved`, `DuesOpened`, `DuesClosed`.

**`DayBegan(day)`** begins each day's group of changes, since a change can't carry a field of its own for its
day, and guards the turn-over: it sets `runtime_state.day_turned`, and the reducer refuses it unless `day` is the
next (section 10). It writes `time` in `CHANGE_WRITES`. The tick's `WorldTicked` comes twice per segment (the
clock, then the causal ticks). The economy's `EconomyAdvanced` comes one per economic day, never merged, with a
short `reported()` summary.

**Seeds:**

- `politics:decree:<polity>:<day>`, `politics:challenge:<polity>:<week>`, `politics:secession:<place>:<week>`,
  `politics:succession:<office>:<day>`, `politics:bribe:<turn>:<npc>` (a hero's act, keyed by its turn);
- `war:battle:<place>:<day>`, `war:commander:<force>:<day>`, `war:casualty:<person>:<day>`,
  `war:rising:<place>:<week>`;
- `causal:hours:<day>` (section 10).

Every roll on the scheduler's path is keyed by the day, week or hour it falls on, never by the turn. The names above
are purposes, not seeds: each roll is `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`
(`determinism.py:37`, as `routines.py:347` does), so two campaigns never share their rolls.

**A week** is the world's calendar week (main's `F.week(model)`, which arrived with the weather merge). Every weekly
roll, payment, allegiance move and dues day uses it. The crime tick's week becomes the world week too, in place of
its own `WEEK_DAYS` (7, `tick.py:28`), which can't be aligned with a world week of another length.

## 23. World Forge and authoring

- **The faction row's `polity` block:**
  - kit, form, ground (explicit), seat;
  - offices with eligibility and succession;
  - blocs, their influence, and public and private stances;
  - `blocs_in`, vassalages, starting relations;
  - starting treasury, starting forces;
  - shares (corporate);
  - naming templates and words.

  The world's people gain an optional `stances` block.
- **Checks:**
  - every office held by a real person or vacant with an eligible successor;
  - blocs sum to 100, and shares to 100;
  - ground exists, and no two polities hold the same authority at the same scope over one place; a region's
    sovereign and a place's sovereign inside it are allowed only as liege and vassal, or by a grant or a charter
    (an arcology's enclave), which the bundle names;
  - vassalages form no cycle;
  - every authority reading of the authored world equals today's.
- **The three bundles:**
  - *the Market Road*: the Town Council as the town's sovereign (`civic` or `republic`, the author's choice), with a
    chair and seats for its blocs. The Northern Watch is a law and military organization, not a polity unless the
    author makes it one: it keeps the watchtower's law, under the council or a liege the author names.
  - *Aurelia*: its six political factions' lore becomes polities, blocs and vassalages; the house of Valecourt reads
    as `feudal`. The Glass Synod stays the main story's force (Q-351), and it holds a watch row
    (`play-sections.json:2475`), so it is a law authority as well; its polity block, if the author gives it one,
    must agree with that.
  - *Vesper-9*: the Civic Continuity Authority as the city's sovereign (`civic` or `corporate`). Its corporations, as
    its lore has them, are `corporate` polities sovereign over their arcologies, holding law by contract where the
    lore says so, and acting as blocs in the Authority. Its factions' "internal divisions" become blocs.

  The seats, blocs and people are content work, in the author's words.
- **The Forge** writes polities in its faction stage, with a kit each, under the same checks.
- **The editor** gains a Polities page.

## 24. What the narrator and line writer are told

- The committed decision and the public vote; a policy's effect in words; legitimacy in its kit's word.
- Authority changed ("the Ford is held by Lord Aric's men; the Duke's law is in hiding").
- A battle's outcome and the hero's part; a siege's day; captives taken and released.
- Public stances in words. Never private stances, numbers, hidden aims or secrets. Forces as the hero knows them.
- Proclamations, speeches and battle tellings are jobs with a proposal kind, folded after the claims check by subject
  (Q-14), written after the decision commits.

## 25. Owner decisions and questions (Q-338 to Q-376)

**Decided, 2026-12-11:**

| Q | Question | Decision |
|---|---|---|
| Q-338 | **The hero's ceiling.** | The hero can eventually rule, if they want to (section 19). |
| Q-346 | **War depth.** | Wars are real: forces, marches, battles, sieges, occupation (section 16). |
| Q-347 | **Territory.** | Places can change hands: sovereignty by peace, grant, sale, secession, founding; occupation by force (section 14). |
| Q-349 | **Challenges.** | On, with legitimacy below 25 and a weekly seeded roll, scaled by the Politics setting; "Calm" turns them off. |
| — | **Flavour by game type.** | Political kits (section 1). |

**Open, with Claude's recommendation** (the forwarded review's recommendations taken where it gave one):

| Q | Question | Recommendation |
|---|---|---|
| Q-339 | **Forms.** | `ruler`, `council`, `ruler_and_council`. An ungoverned place has no sovereign, which isn't a form. |
| Q-340 | **Must every world have politics?** | No. A world without polity blocks resolves every reading to today's. |
| Q-341 | **Stances.** | −2..+2 on closed issues, public and private. Votes use private. |
| Q-342 | **Sitting frequency.** | A ruler every 3 days, a council every 7, one matter a sitting. |
| Q-343 | **Policies as overlays.** | Yes, through one `effective_laws` resolver. |
| Q-344 | **Region stability.** | The causal runtime keeps it. Legitimacy and occupation are inputs to its drift, never an overwrite. |
| Q-345 | **Decisions by code.** | Yes. Votes, proposals and outcomes are code's; the model writes words after commit. |
| Q-348 | **Secession.** | Yes, with a credible local organization and support. |
| Q-350 | **Narration.** | Proclamations, speeches and battle tellings as proposals after commit, checked by subject. |
| Q-351 | **The main story.** | It may start political actions only through politics' interfaces, where its arc names them. |
| Q-352 | **Holders as targets.** | Yes, by the normal crime rules, with `protected` holders a world may mark. |
| Q-353 | **Bribes.** | A political bribe rule of its own: affordability, disposition, refusal and exposure. |
| Q-354 | **The eleven kits.** | Keep them all. The era is a fallback, never a restriction. |
| Q-355 | **Kit moves.** | A closed list, built once, enabled by kit data. |
| Q-356 | **Authority.** *(Revised.)* One `governor_of`, or separate authorities? | Separate: sovereign, law, market, customs and occupier, each with its baseline and its own events; property stays the economy's. |
| Q-357 | **The steward.** | Standing orders, the steward's stance where none, urgent messages answerable from anywhere. |
| Q-358 | **Tactics.** | Four, in the kit's words; no battle map. |
| Q-359 | **War's limits.** | Never erase a place; battle defeat is the stakes rules' defeat; hardcore ends on it. |
| Q-360 | **Marriage.** | Deferred until the party plan's romance is built. |
| Q-361 | **Records.** | Each law keeps its own record, enforced where it holds the law authority. |
| Q-362 | **The Politics setting.** | **Calm:** no challenges or secessions rolled, and risings only where the hero fights with the resistance; no war declared by a polity on its own; `resting_legitimacy` 60. **Usual:** rolls ×1; a polity declares war when `ambition` or `security` reaches 60; resting 60. **Turbulent:** rolls ×1.5; war at 45; resting 50. |
| Q-363 | **Caps.** | 3 forces a polity, 12 a world, 4 battles a day, as first values against the latency budget. |
| Q-364 | **Founding.** | 7 days' control plus followers, local support and revenue (section 19). |
| Q-365 | **Runtime polities.** At most 12 a campaign, named from templates, dissolved only when empty of ground, claims, offices, money and every relationship for 30 days (section 5)? | Yes. |
| Q-366 | **The day scheduler.** *(Revised.)* Which systems run a day at a time? | Every daily and hourly system: war, the law's tick, people's goals, the story's clocks, the party's wages, the hero's animals, the economy, the causal runtime and politics, each with its own rule, folded day by day through the reducer (section 10). |
| Q-367 | **Polity treasuries.** Every polity has one, kept from `factions_spend`, funded by customs, dues, tribute, ransoms and licences? | Yes. A world without politics is unchanged. |
| Q-368 | **Corporate shares.** 100 shares, voting rights politics', dividends a rule of their own? | Yes, with Q-372's board and control. |
| Q-369 | **Full chronological equivalence.** *(Revised after the agent review.)* With the hero idle at one place, a test-only resolution of `n` days, cut at midnights, equals `n` one-day resolutions across every section but those per turn by nature (Q-376). This retires `DAYS_AT_ONCE` (a long absence then has every day's goal beats) and `MAX_PRESSURE_TICKS` (pressures tick on a seeded calendar of hours a day), runs `arc_day`, the law's weekly recovery and the animals' upkeep a day at a time, and keys every roll by its day. Travel turns are checked only on what doesn't depend on the hero's path. Or the narrower gate: politics, war, the economy and the law only, with other sections listed as exceptions? | Full equivalence on the idle fixture, with throttles restated on the calendar for every turn length alike. The latency gate on 10- and 30-day jumps sets the calendar rates (Q-375). If even the fallback fails, narrow the gate; don't reintroduce per-turn caps. |
| Q-370 | **Overlapping authority scopes.** *(New.)* | Region authority is inherited by its places; a place's explicit authority overrides it, each of the five independently; no ties at one scope; the Forge rejects ambiguity; each policy has one policy authority and one revenue recipient (section 4). |
| Q-371 | **Treasury funding and dues.** *(New.)* | Dues on net tax receipts (after the town's own watch and clerks), accrued daily, held back from repairs, paid weekly; no runtime mint; founding cash from a named source; a conservation gate (section 13). |
| Q-372 | **Corporate governance.** *(New.)* | A charter-fixed board (7 by default), seats by largest remainder; a takeover changes control, never identity; mergers, asset sales and sovereignty sales are separate transactions (section 17). |
| Q-373 | **Local resistance and secession.** *(New.)* | Their own local triggers (a place's allegiance; the resistance's influence and the garrison's weakness), rolled weekly whatever the centre's legitimacy (sections 12, 14). |
| Q-374 | **Proposal selection.** *(New.)* | Code selects what is proposed (availability, effect, kit preference, expected legitimacy). Members' leanings decide only whether it passes (section 11). |
| Q-375 | **The causal calendar's rate.** *(New.)* How many hours of each day does the causal runtime tick, now that `MAX_PRESSURE_TICKS` is gone? | `CAUSAL_TICKS_PER_DAY` 4, scaled by world activity, chosen by a seeded roll per day; 2 a day the fallback if the latency gate fails on 30-day jumps. Applied keys become a high-water mark (section 10). |
| Q-376 | **What stays per turn.** *(New; widened after agent review round 2.)* | The turn counter, revision, journal and interaction records; the hero's and party's bodies (`lived_through`, `body_step`, turn-keyed and able to lengthen the turn); the arc's model-job keys, which keep the turn's revision (Q-115); and `turn_consequences`, once a turn from the end state (hauling offers and forfeits, shortage quests, pressures' side quests, `credit_turn`'s repayments and seizures, `arc_turn`) with its effects downstream. They are about the hero and what the hero is shown after a turn, and are excluded from the equivalence gate by name; its fixture turns needs off and has no open loans, hauls or arc threads. Anything else turn-shaped found in build step 3 is moved onto a day's point or added here. |

## 26. Gates

**Unit tests:**

- **kits:** each kit's data valid; the kit from its explicit value, else the era; no kit's words name a world (AL021).
- **authorities:**
  - each of the five readings with no overlay equals today's reader (law from the watch row, market from the rows and
    the settlement treasury, customs from its row's faction), on all three bundles;
  - each authority changes only by its own events;
  - property never moved by politics;
  - inheritance from a region and a place's override, each authority independently; ties rejected;
  - each policy's policy authority and revenue recipient; a proposal refused where the polity lacks the authority;
  - the chain region > settlement > location; a market authority on a location without its own settlement refused;
  - `watch_rows` with no politics equal to the authored rows, in order, through `L.world_of` and
    `dialogue/threats.py`, for every crime reader; an overlay replacing the authored row at its position; a suppressed law's people no
    longer guards (`law_of_guard`, `guards`); the garrison in `npc_ids` with kit strictness; the economy's `guards`
    untouched; arrests by the crime rules unchanged; lawless without `garrison` or without a jail; removed on
    liberation.
- **effective laws:**
  - with no politics, every field equal to the stored profile, for every reader named in section 8 (the hero's
    `market_trade.model_of` included);
  - each policy over its derived field; ending restores it; a tax set to none keeping the derived `guards`;
  - runtime ban, monopoly and `export_ban` refused at the trade and caravan checks, the derived goods lists and
    holders unchanged;
  - `faction` replaced only where a market authority was explicitly set; a world given politics with no such grant
    keeps `factions_spend` and embargoes exactly;
  - `watch_up` and `watch_down` only by the sovereign, paid by the town; `crackdown` raising the law's strictness
    (its first row's) through `watch_policy`, and a curfew.
- **the contract:**
  - each obligation kind executed and recorded `paid`, `short` or `refused`;
  - politics reacting only to results;
  - a polity treasury opened from its named source, never minted at run time, never spent by `factions_spend`;
  - a faction without a polity still spent as today;
  - dues: `tax_today` tallied in `buy()` only where dues are owed (no tally, and an unchanged book, without
    politics); the hero's tax added by the reducer from `MarketGoodsMoved` and counted the next economic day; net of the day's watch
    and clerks' wages; moved to escrow before `caravans.depart`, so escorts, `draws()`, `staff()` and the hero's
    wages can't spend it; paid weekly to whoever is sovereign; a requisitioned escrow shown `short`;
  - obligations run at their named point, in kind and id order; results read the same day and kept by politics
    past the ledger's 30 days;
  - fines to a polity's treasury where it holds the law, and sunk as today in a world without politics;
  - conservation: the world's coin moved only by the economy's own mints and sinks and world-start subsidies.
- **the scheduler:**
  - the upgrade's `day_turned` at the clock's current day, and an existing campaign's next turn running nothing
    twice; `daily_beats` and `party_upkeep` through their `day=` entry points; step 8's `WorldTicked` folded before
    the law's tick reads the clock; the arc's thresholds met at the next midnight;
  - the three points: the turn-over at each midnight crossed, once, guarded by `day_turned` (a turn ending, and the
    next starting, exactly on a midnight runs it once); the minutes per segment; the close before the next
    turn-over;
  - `economy_day` per day with route conditions and pressures recomputed from the working copy, equal to
    `advance(a, b)` when its inputs don't change;
  - at the turn-over: decisions taking effect, the midnight's whereabouts, war's day, goals, `arc_day` once a day
    (its job keys keeping the revision), party wages, the economy, then animals, paid daily;
  - over the minutes: the segment end's whereabouts; the law's tick with that day's authority and `pending`, its
    weekly recovery once a week, trespass keyed by minute and day; the causal ticks at the day's calendar hours with
    that day's inputs;
  - `DAYS_AT_ONCE` and `MAX_PRESSURE_TICKS` retired; the seeded calendar of causal hours; the applied keys' high-water
    mark refusing a repeated tick;
  - every roll on the path made by `rng_for` with its day, week or hour;
  - the working copy folded by the reducer with `owned=True`; `DayBegan` setting `day_turned` and refused out of order; one
    `EconomyAdvanced` per day, with bounties, wages and animals' payments between days reducing against that day's
    treasuries; its `reported()` summary; the commit's reduction of the returned changes equal to the working copy;
  - decisions effective from the next day; a blockade closing caravans the day it starts;
  - a day out of turn refused.
- **forms and votes:**
  - each form; prerogatives and the veto; the regency;
  - every vote term; private vs public stances;
  - integer arithmetic.
- **agenda:**
  - each issue's pressure from fixtures, `ambition` by its formula, `treasury` 0 with no obligations;
  - `crime` from the world's disorder, with the hero's share capped at 30;
  - an unaffordable proposal never brought; selection unmoved by members' stances;
  - leanings deciding passage (imports pass where an emergency levy fails);
  - the alternative; "no means to answer".
- **allegiance, secession and risings:** each local cause; secession and a rising with the centre's legitimacy
  above 25.
- **legitimacy:** each cause by kit; aggregation by kind and breadth; one crisis counted once; cooldowns; daily caps.
- **the region's stability:** the drift toward the target; pressure effects still written; never overwritten.
- **succession and challenges:** eligibility; candidates; no eligible candidate; each challenge kind; after a coup;
  "Calm".
- **ground:**
  - sovereignty, occupation and resistance as separate states;
  - occupation's law and requisitions;
  - liberation;
  - records enforced by authority;
  - a cession at peace.
- **runtime polities:** stable ids; names from templates; the cap; dissolution; never written to canon.
- **vassalage:** the contract's states; dues and levies executed; a rebellion disputing it.
- **war:**
  - structured orders;
  - raising and reinforcing; upkeep shorts; desertion;
  - supply, forage;
  - marches and route conditions;
  - sides of three polities; once a day;
  - losses' rounding and split; retreat's destination; rout;
  - named people; sieges through stock; a corporate hold;
  - captives held, ransomed, freed;
  - peace terms; white peace; the caps.
- **corporate:** the charter's board size; seats by largest remainder; the CEO by weighted vote; price; control at
  51 changing the board and the controller and nothing the corporation owns or holds; dividends paid per voting
  share.
- **runtime polities:** dissolution refused while any share, force, captive, obligation, vassalage or war remains.
- **the hero:**
  - the five kinds of influence by kit;
  - the political bribe;
  - every way up;
  - founding's four conditions;
  - the court; standing orders; urgent messages; overthrow; embezzlement.
- **the upgrade:** a world with polity blocks, a world without, a canon `leader` to a ruler.

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A shortage week: a council takes up `scarcity`, passes relief, and prices and unrest follow from the next day.
2. A favour tips a three-to-two vote; a political bribe is refused and becomes an offence.
3. A ruler killed: the vacancy, the succession, the record.
4. An uprising succeeds on one seed and is crushed on another.
5. An embargo: caravans stop and prices move on both sides.
6. A feudal war: a levy raised, a march, a battle the hero joins, a siege by blockade, a surrender. The town is
   occupied: martial law, requisitions, a resistance. A peace cedes it, and only then do sovereignty and the market's
   authority move.
7. A corporate takeover by shares: board, CEO and controller change; the arcology, its sovereignty and the security
   contract stay the corporation's; the city's law is unchanged.
8. A claimant's war of succession that the hero backs.
9. The hero's climb: knighted, granted a fief, holding court, deciding by standing orders while away, answering an
   urgent siege message, called to the liege's war.
10. Founding: refused without followers or support, then made; overthrown by a coup on another seed.
11. A world without polities plays exactly as it does after build step 3 (the golden unchanged by every later
    step).
12. **Competing authorities:** in one city, a corporation owns an arcology and polices it by contract, a civic
    government governs the streets and collects customs, and a syndicate holds two votes on the council. A
    takeover, a privatisation's end and an occupation of one district each change only their own authority.
13. **A multi-day crisis:** while the hero stays ten days in one town (the gate's test-only resolution, section
    10), elsewhere a shortage develops, a council meets and decides relief, an army marches and a siege begins. One
    ten-day resolution, midnight to midnight, equals ten one-day resolutions, byte for byte across every section but
    those per turn by nature (Q-369, Q-376), and survives a save and load in the middle. The same crisis over ten
    days of travel equals ten one-day travel turns cut at midnights, on politics, war, the economy and the law.
14. **An occupied town with competing authorities:** a duke is sovereign, an enemy army occupies the town, its
    former watch becomes the resistance, and a corporation owns its buildings. Sovereignty doesn't change; the
    occupier enforces martial law through its garrison's watch row; the corporation keeps its property; market tax
    and dues follow section 13; liberation restores the duke's law; each record stays with its law.
15. **A government out of money:** watch wages and a force's payroll fall short, morale falls, dues are measured
    and paid correctly, the agenda brings `treasury`, and no coin is created to rescue it (the conservation gate).
16. **Corporate control without transfer:** B takes control of A; A's board and CEO change, and A keeps its
    identity, property, sovereignty and contracts; holders are paid their dividends. A separate asset sale then moves
    only the property sold.
17. **A local independence movement:** a province of an empire whose legitimacy stays above 25 loses allegiance,
    organizes, and secedes on one seed; on another the attempt fails and a force is sent.

**The published-world golden** changes once in build step 3 (the scheduler), and afterwards only where the bundles gain polities, and the diff is explained in the
commit. **Latency:** a turn crossing 10 days, and one crossing 30, with 12 forces and 4 battles a day, every daily
system in the scheduler and the causal calendar's hours, stays within the turn budget. This gate sets the calendar
rate (Q-375): 4 ticks a day first, 2 the fallback. It is first run in build step 3 with empty politics and war, so
the scheduler's own cost is known before politics adds to it.

**Model gates** (narration, Q-350): proclamations, speeches and battle tellings claim only what the outcome says.

## 27. Build order

1. **Authority resolution and baseline compatibility.** No behaviour change, pinned by the golden and the three
   bundles.
   - The five readings, their chain (region > settlement > location) and overrides.
   - Each policy's policy authority and revenue recipient.
   - `watch_rows` behind `L.world_of` and `dialogue/threats.py`, with overlays and suppressed laws (empty for now).
   - `effective_laws` over the derived profile, and every reader of `laws`, `tax_k`, `faction` and `guards` moved
     behind it, found by a grep for each field.
2. **The economic contract.** Obligations and results at their point in the economy's day, polity treasuries and
   their named founding sources, kept from `factions_spend`, the `tax_today` tally and the dues escrow, and the
   conservation gate. With no politics, no account opens, no tally is kept, and the golden is unchanged.
3. **The day scheduler and equivalence,** before any political rule:
   - the three points (turn-over, minutes, close) with `day_turned`, and `economy_day` per day with its inputs
     recomputed;
   - every daily and hourly system moved onto its point, folded through the reducer with `owned=True`; `DayBegan`
     markers; one `EconomyAdvanced` a day with its `reported()` summary;
   - `DAYS_AT_ONCE` and `MAX_PRESSURE_TICKS` restated on the calendar, `arc_day`, the law's weekly recovery and
     week, trespass and animals' upkeep made daily, and every roll on the path made by `rng_for` with its day;
   - a new document version, with its upgrade: the causal applied keys to a high-water mark, `day_turned`,
     `warned_turn` to a day (`WORLD_TICK_RUNTIME_KEYS` gaining the mark; `day_turned` written by `DayBegan` alone,
     and seeded at launch too);
   - the equivalence gate on a test-only synthetic `n`-day resolution cut at midnights, the travel check, and the
     latency gate, with empty politics and war slots.

   **This step changes play in every world, politics or not**: a long absence has every day's goal beats, pressures
   tick on the calendar, and every turn-keyed roll moves. The golden's diff is expected here and explained in the
   commit; it is the one build step that changes a world without politics.
4. **Political foundations.** Kits as data, the section, the document version and upgrade, the polity block and
   checks, runtime polities and dissolution, the three bundles' polities, the polity card.
5. **The political day.** Legitimacy with aggregation; the region's stability input; agenda signals, proposal
   selection, leanings, sittings and votes; policies through `effective_laws`; announcements.
6. **Influence, succession and challenges.** The five kinds of influence, petitions, favours, the political bribe,
   eligibility, succession, challenges, allegiance and secession, the Politics setting.
7. **Diplomacy and corporate governance.** Vassalage contracts, alliances, rivalries, embargo, tribute, grants,
   revocations, `sovereignty_sale`; shares, the charter's board, control, dividends.
8. **Military simulation,** deterministic and without the hero's scenes: forces, levies, upkeep, supply, marches and
   route closures, battles by the sum, sieges by blockade, occupation and its watch, resistance and risings,
   captives, peace terms. Balanced and tested here, on its own.
9. **Military presentation and the hero's government.** Battle scenes, command and tactics, the hero's siege acts;
   offices, the court, standing orders and the steward, urgent messages, founding, overthrow.
10. **The Forge and the interface.** Authored and runtime polities in the Forge, the Polities editor page, the cards
    and the map's overlays; speeches and battle tellings as proposals.

## 28. Out of scope

- A tactical battle map, formations, or soldiers simulated one by one.
- Places that fall, are rebuilt or are raised: building-and-places.md has them, and a council's public works among them (its section 10.2). Founding still takes an existing ungoverned place.
- Diplomacy as dialogue trees between polities: relations move by decisions only.
- Marriage, until the party plan's romance is built (Q-360).
- Polities invented by the game master (Q-87). Runtime polities are politics' own, made by rules.
- Naval war and fleets, until the travel plan's own boats and water ways are built.
- Any feature beyond this plan's until the foundations (build steps 1 to 3) pass agent review against the code.

## 29. The test of success

A player in any world can ask "who runs this place, and what are they about to do?" and get an answer from the
world's own state, in the world's own clothes. They can see that a lord's law, a corporation's guards and a
syndicate's votes may all sit in one street. They can watch a decision come from a real shortage and change the market
the next morning, and watch an army take a town that a treaty may give back. They can push politics with a favour,
a bribe, proof, shares or a sword. If they want it, they can climb to rule and then keep what they hold.

Under it the engine has one economy, one law, one combat, one quest engine and one population, as before. Ten days
of travel give the world that ten days of living would have.

## Since the Vesper-9 playtest (2026-12-23)

- **Asked, it is told** (`rules/politics/told.py`, at no time): who governs where the hero stands and who holds what of
  it, an occupier said as one; the offices open and how each is come by; the hero's own offices, seats and shares, what
  each lets them do and what is before the next sitting; what the last sitting came to and how the hero's own vote fell;
  who holds a corporation's shares and at what price; how a war stands, what the hero could do in it here, and a force
  marching on this place with the day it arrives. A question of one of these is answered with that one.
- **An office an author leaves open** is founded open: succession fills it, or the hero may serve or stand for it. A
  bloc may have named members, and one of 15 or more with a person of theirs who trusts the hero 25 or more backs them.
- **A council seat is a vote.** Where a council decides by its seats, the hero who holds one votes on what is before it,
  and is told the next day what the vote came to. Word of an office gained, lost or given to another reaches them
  wherever they are.
- **A petition is on the matter the line names.** One that isn't pressing is refused with what does press; it is never
  put on the nearest matter instead.
- **War on the ground.** Forces are said in people, not bands. The hero has one part in a day's fighting at a place, and
  a sally that tells costs the besiegers bands and heart. Soldiers standing in a place are seen on coming in and
  on looking round.
- **What a post is** (2026-12-24): taking one, being given one or being elected to one says its duties, what it lets the
  hero do, and that it pays no wage (`rules/politics/posts.py`); a card on the politics tab says the same. The words
  come from the polity's own row, so they never promise what the post can't do.
- An occupation is answered by the resistance's work, ambushes and a promised rising (section 14, *As designed for
  play*).

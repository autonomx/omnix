# Leisure: a game of dice, a wager, and the archery at the fair

**Status:** built, all four steps, on branch `rpg-leisure` (2026-12-24, document version 78 there, from `main` at 77).
Not on `main` yet. A Claude agent reviewed the build and was satisfied in round 2. Section 12 has what was measured and what is owed.

The plan is its fifth draft, 2026-12-24. An outside review and three rounds by a Claude reviewer, who was satisfied
with the fourth draft; the fifth takes its last six minor points ([leisure-reviews.md](leisure-reviews.md)). Checked
against `main` at document version 75 by reading the code; what an hour's work pays was measured in four worlds (section
2.3), and nothing else was run. Questions Q-1042 to Q-1046, Q-1065 to Q-1068, Q-1075 and Q-1076
(section 9) were decided by the owner on 2026-12-24, all as recommended.

The owner asked for it on 2026-12-23: "Leisure (small): I found no gambling, games or contests." It is meant to stay
small: one act, one rule file, one card on the screen.

**The heart of it: a reason to sit down with somebody.** A game at the inn is a little play in which the hero and the
smith do something together that is neither work nor trouble. A little coin makes it interesting. Played honestly it
earns less than work does.

Code rolls and moves the coin. The model tells the evening.

Every number is a first value for the balance run to tune, unless a question says otherwise.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| Places where people gather, and who is there now | `rules/meeting_places.py`, `routines.present_now` | People meet and talk; nobody plays |
| Two people's time together, with an outcome | `rules/social/together.py` | Chat, help, quarrel; between others, not with the hero |
| Festivals with a day, a place and a crowd | `rules/belief/days.py`: `festival_here`, `fair_place`, `crowd` | A fair changes demand and hides pickpockets. Nothing happens at it |
| Dice on the screen, with the player's own roll | `rules/dice.py`, `rules/rolls.py` | For checks and blows |
| Coin that only moves between accounts | `PurseChanged`, `foundation/state/coin_book.py` | It gives this plan its rule: what the hero wins, somebody lost |
| What an hour's work pays in a market | `rules/economy/livelihood.hourly_k` | The measure for every stake here |
| Noticing a theft, and what the one who noticed does | `rules/crime/notice.py` | Can read a cheat as readily as a thief |

No rule, note or bundle has a game, a bet or a contest.

## 1. What the player sees

The examples are not content of any bundle.

> **You:** I ask Orik for a game of dice, two coppers on it.
> Orik clears a space with his forearm.
> *Dice · you 9, Orik 6.* Two coppers to you. He pushes the cup back. "Again." *(Give his stake back)*

> **Harvest Fair.** The archery is at noon: a copper to enter, six to the winner and two to the second. *(Enter)*

> *Archery, final · you 17, the miller's daughter 14.* You have won it.

## 2. The rule

### 2.1 Three kinds of game, and how each is scored

| Kind | Example | How it is decided |
|---|---|---|
| `chance` | dice, a coin, a wheel | Each side rolls two six-sided dice and adds them. The higher sum wins. Equal sums are a tie |
| `skill` | cards, draughts, a board game | Rounds of d20, the hero's with the **lead** of section 2.2. The higher wins the round |
| `body` | arm wrestling, archery, a footrace | The same, with the attribute the game names |

- In `skill` and `body` the first to win **two rounds** wins the sitting. There are at most three rounds. A tied round
  counts for nobody. After three rounds whoever has won more wins; equal is a tie.
- **A tie returns both stakes.** No coin moves, and it counts as a sitting.
- One sitting is one turn and **one hour**. The hero's dice are on the screen as a check's are, thrown at one click.

A world lists its own `games`: an id, a name, a kind, for `skill` and `body` an attribute, a weapon if one is used
(archery's is the bow), and the places it is played at if not everywhere. A world without a list has dice, by that word.

### 2.2 The lead

The two sides' differences become **one number on the hero's die**, from −3 to +3. The opponent rolls a bare d20.

`lead = clamp(hero's side − opponent's side, −3, +3)`

| Side | What counts |
|---|---|
| Hero | The attribute's modifier, as a check has it (`rolls.attribute_term`). Where the game names a weapon, also the `hit` of the hero's best skill **whose words name that weapon**, whatever they carry. Without such a skill nothing is added: `player/tree.weapon_skill` falls back on the best skill with any weapon, so it isn't used as it is |
| Opponent, `body` | By calling (`calling_numbers`): a fighter 3, a hardy trade 2, anybody else 0 |
| Opponent, `skill` | 1 for everybody; one more with caution 4 or 5, one less with caution 1 or 2 |
| Opponent, both | A knack from 0 to 2, seeded by the person and the game, so that Orik is always good at draughts |

The screen shows the lead as one term with its reasons in the hover text: "+2: your dexterity, and Orik is slow at it".
Nobody but the hero has attributes in this engine, so this table stands in for them.

With the best lead of +3 the hero wins 68 sittings in 100, loses 27 and ties 5. With none it is even.

### 2.3 Stakes

**The measure is what an hour's work pays in that market**, `livelihood.hourly_k`. Measured in new campaigns of Aurelia,
Vesper-9 and a World Forge world, and in the starter world's stored fixture, it is 0.8 to 2.4 copper an hour, and a meal
is 6 copper.

| Rule | Value | Where work pays 0.8 | 1.2 | 2.4 |
|---|---|---|---|---|
| Highest stake on a sitting | Two hours' pay, rounded down, at least 1 copper | 1 | 2 | 4 |
| Most the hero can be ahead in a day | Four hours' pay, rounded, at least 1 copper | 3 | 5 | 10 |
| Expected gain an hour with the best lead | 0.41 of the stake | 0.4 | 0.8 | 1.6 |

So even the best honest player earns less in an hour at the table than in an hour at work (Q-1066). A cheat can earn as
much, at a risk (section 2.5, Q-1076).

- **A game is for nothing or for coin.** The player names the stake. **A stake is never changed silently**: one that is
  too high is refused, and the refusal says the most that may be staked now and what sets it. That is the least of
  five: the highest stake, what is left under the day's limit, what the opponent has left to lose, what the account
  they play from holds now (people of one household share it), and the hero's purse.
- **The day's limit is on net winnings, by market and by day** (Q-1043, Q-1065). What the hero loses there is taken off
  again. At the limit the table says "You've had your luck out of us today", and games for nothing go on.
- **There is no limit on losing but the purse.** No sitting starts unasked.
- **What an opponent has to lose** is settled once a day: a seeded one to three times the highest stake, and never more
  than their account holds at that moment. It falls by what they lose to the hero, and rises again, never above where it
  began, by what they win back or are given back. It is separate from the number of sittings: somebody with nothing
  left still plays for nothing.
- **The day of a sitting is the day it began**, for every count in this plan. One that ends after midnight belongs to
  the evening before.
- **A child plays for nothing** (`kinship.minors`), whatever they are offered.
- **Where the coin comes from.** The opponent's own account if they have one, else the households' of their settlement
  (`market_trade.household_of_person`). Somebody with no account plays for nothing. So does everybody where there is no
  market: on the road and in the wild. Nothing is minted.
- **Only the result moves coin**, in one `PurseChanged` with that account as its counterparty. Both sides must be able
  to pay when the sitting starts.
- **Members of the party play for nothing.** Their coin would be their town's households', wherever they are.

### 2.4 Who plays, and where

Somebody present and awake, in an hour their work doesn't cover (`occupation.work_of`), at a public place that is open
(`meeting_places.public_places`, `open_for`) or in a home that is the hero's or theirs. Refused, each with its own
reason: regard below −20; a fourth sitting with the same person that day; somebody who caught the hero cheating
(section 2.5); a fight, a hearing or a cell.

On the road and in the wild the hero can play with those who travel with them, for nothing.

### 2.5 Cheating

In build step 3, and only the hero's (Q-1044).

- **It is chosen, never guessed.** "Cheat" is its own choice beside the stake, or the player says plainly that they
  cheat. A hero who plays "cleverly" doesn't.
- **Only in ordinary games for coin.** With nothing at stake there is nothing to take, and a contest has too many eyes
  for the first version.
- **Once a day with each opponent**, so that neither coin nor practice can be had by the dozen. It doesn't use up the
  day's try at their purse (`PocketTried`), nor the other way round.
- One check of the kind `steal` before the first roll. Its difficulty is a picked pocket's (`steal.difficulty` with
  `pocket`): 13, harder with more people looking and with a careful opponent, easier in a festival's crowd. Darkness
  doesn't help at a table (`covered` off), neither the check nor against being noticed: `notice.notices_in` is given
  the scene with its `cover` at 0, since the night would otherwise halve the others' chance indoors too.

| Band | The sitting, unless the opponent notices |
|---|---|
| Strong, success | The hero wins it outright (Q-1067) |
| Cost | They think better of it halfway. The game is decided by the ordinary rolls |
| Failure | The opponent always notices |

**Who notices** is crime's `notice.notices_in` with its own table: the opponent never at a strong band, 10 in 100 at a
success, half the time at a cost, always at a failure. **If the opponent notices, the sitting is void whatever the
band.** It breaks off after ten minutes instead of an hour, still counts as a sitting, and an arrest or a fight begins
then. Only then is it known whether coin moved, and only then does each who noticed decide what to do
(`notice.decisions`, whose `took` says so): the opponent asks for nothing back when nothing was taken, and may let it
go, hit, call out or report it later; the others keep quiet, ask for hush money or report it, and a guard arrests.

What is recorded follows from what happened, not from the band:

| What happened | Coin | `ActCommitted` | Word of it |
|---|---|---|---|
| Won by cheating, nobody noticed | To the hero | `done`, `value` the coin won, nobody's decision in it | A record nobody has heard, as with an unseen pocket |
| Won by cheating, only others noticed | To the hero | `done`, the same, with their decisions | From those who noticed |
| The opponent noticed | None | `failed`, `value` 0, with every noticer's decision | None, as after a failed try at a pocket. It is in the memory of those who saw |
| Given up, nobody noticed | By the ordinary rolls | None. Nothing was taken and nobody knows | None |
| Given up, only others noticed | By the ordinary rolls | `failed`, `value` 0, with their decisions: the coin was won fairly | None |

**The rule writes the act itself.** `steal._committed` takes the outcome from the band and notices and decides in one
step, so it can't be used here. The rule builds `ActCommitted`, passes it through `intrigue/marks.marked`, so that a
hero in disguise is recorded as whoever they seemed to be, and gives the decisions to `steal.react`. That answers who
arrests and who attacks, and the turn passes both to `_crime_reaction`, which opens the arrest or the fight and adds its
minutes, as the `steal` branch of `session/turn/resolution.py` does.

**The act happens when the sitting ends**, or breaks off: its day and minute are those, and the decisions are counted
from there (`notice.decisions_in`, given a scene with that minute). Counted from the start of a sitting from 23:20 to
00:20, hush money would be asked for and overdue in the same turn. Winnings and counts still go by the day it began.

**What the law takes.** Coin won by cheating stands in the act's `taken`, as a pocket's does, and as there no coin is
ever handed back or seized. The fine is the base, which goes to the treasury, and twice the coin won, which goes to the
opponent's household. A win the hero has already given back (section 2.7) still owes both: no act is undone.

**It is a kind of its own, `cheat`** (Q-1075). `pickpocket` won't do: `ActCommitted` has no field for a cause, and
that kind makes the opponent remember "The hero stole coin from me", when the one who noticed lost nothing. So each
table that crime's kinds are listed in gets a row:

| Table | The row |
|---|---|
| `crime/record.py` `SEVERITY`, `BASE_MEALS`, `VALUE_TIMES` | 1, 2 meals, twice the value (a pocket: 2, 5, twice) |
| `crime/consequences.py` `REGARD`, and two events beside `STOLE`, a cheat done and a cheat tried, each with its row in `IMPORTANCE` | −10 for the opponent, −5 for others (a pocket: −15, −5). The opponent: "The hero tried to cheat me at a game". Others: "I saw the hero cheat Orik", or "I saw the hero try to cheat Orik" where Orik noticed or the hero gave it up |
| `rules/noticing.py` `UNNOTICED_KINDS` | In it: the act says itself who noticed |
| `rules/deeds.py` `CRIMES` | `deceive`: to conduct and to the party it is a lie, not a theft. Not in `ROBBING` |
| `belief/law.py` `SACRED_KINDS`, `belief/taboos.py` | With the thefts: whose creed forbids theft forbids this |
| `word/deeds.py`, and `records.py` and `telling.py` | An act `cheated`, weight 1, "cheated" |
| `character/events.py` `_HERO_THEFTS`, `crime/discover.py` `FOUND` | Not in them: nobody is robbed, and nothing is left to find |

- Somebody who noticed doesn't play with the hero for 30 days.
- A cheat that nobody noticed stays unknown to the world, as an unseen pocket does. The hero's own conduct counts it.

### 2.6 Contests

A festival may name one `contest` from the world's games (Q-1045). It must be a `skill` or `body` game.

| When | What |
|---|---|
| From the morning of the festival | Announced to a hero in that settlement, with the fee, the prizes and the hour |
| Until noon, at the fair | The hero may **enter** and pays the fee at once |
| Twenty to twelve until half past twelve | An entered hero at the fair **takes part**; one who isn't entered may **watch**. Either is one turn, which ends an hour after noon, or an hour after it began if that is later |
| After that | An entered hero who didn't come has forfeited, and the fee is gone (Q-1068) |

- **Who else takes part** is a draw seeded by the contest's id from the settlement's grown people
  (`undertakings/people.residents`), whether or not they work that day: a fair is a reason to leave the bench. Left out
  are those `social/meetings.unavailable` leaves out (with the hero, children, the sick, the held, the hiding, those a
  scene needs), and whoever an undertaking's step, a service, a lesson or a meeting holds at noon. The draw goes down
  one seeded order and takes the first who pass, so asking twice gives the same people, and one who dies or falls ill
  that morning is replaced by the next.
- **They are at the fair for it.** From noon a contest holds those drawn there, as a meeting holds people
  (`routines.whereabouts`, one more hold, below a meeting's and above their day), until one o'clock, or the end of the
  turn that decides it if that is later. It is asked only on the day of a contest, for the hero's settlement. Once it
  is decided the hold and the witnesses of `won_contest` go by the record's entrants, the hero left out, and by the
  minute it ended, not by a new draw. The draw may not itself ask `whereabouts`, which would ask the draw again. These
  don't, and are what it asks: `lessons.held_at`, `captives.rows` and `captives.led`, `meetings.held_at`,
  `steps.reserved_at`. The lessons' daily count, the captives' guards who are awake, and two functions in
  `undertakings/steps.py` (`_awake_at` and what judges a step) do ask it, and are left alone.
- **Eight take part, or four**, the hero always among them: eight if seven others can be found, else four. With fewer
  than three others there is no contest: it isn't announced, and if it comes to that after the hero entered, the fee is
  returned when they turn up. A hero who only watches sees eight or four of the others.
- **A fair's place that can't be used holds no contest.** It isn't announced. If the place shuts after the hero entered,
  the contest is called off: nothing stops for it and nobody is held there, and the fee is given back for the asking
  that day, anywhere in the settlement.
- **One bout a round**, d20 against d20 with the lead of section 2.2, thrown again on a tie. All bouts follow one
  bracket seeded by the contest's id. In a bout between two others each rolls with their own side of the table.
- **A wait, a night's sleep and time away stop for it.** `_expected_within` takes the least of an undertaking's hour and
  a hearing's, and serves waits and sleep; an entered contest is a third (`leisure.expected_at`, nothing once noon has
  passed). It rounds down to whole ten-minute ticks, so the hero is there up to ten minutes early. Time that passes
  while the player is away has its own stop (`run.py`, which asks only the undertakings) and gets the same third. That
  one keeps a tick in hand and comes up to twenty minutes early, which is why the window opens at twenty to twelve.
- **Time away doesn't pass the window either.** While an entered contest's window is open, time away moves the clock by
  nothing: a player called to the door at noon finds the contest still there. A wait they ask for does move it. This
  and the stops above are only for a contest the hero entered that has no result and wasn't cancelled.
- **Nothing else stops for it.** Work, a journey or a long piece of craft goes on past noon if the player starts it. The
  line in Around you says "You are entered: noon" all morning, wherever in the settlement they are.
- **The hero alone makes it worth resolving.** If they neither take part nor watch, nothing is rolled and nothing is
  recorded. The narrator may say there was archery, and not who won.
- Party members at the fair watch, and remember it.

**Coin.** The fee is half an hour's pay, at least 1 copper, and counts for every entrant. The pot is all the fees. The
second gets a quarter of it, rounded down, and the winner the rest, up to the day's limit plus the fee. **The winner
always gets more**: the second's prize is at most one copper less than the winner's. What is over stays with the
households, for the ale. So neither prize nets the hero more than the day's limit.

| Where work pays | Day's limit | Fee | Eight entrants: winner, second | Four | Expected gain among eight, best lead | Among equals |
|---|---|---|---|---|---|---|
| 0.25 | 1 | 1 | 2, 1 | 2, 1 | −0.3 | −0.6 |
| 0.4 | 2 | 1 | 3, 2 | 3, 1 | 0.1 | −0.4 |
| 0.8 | 3 | 1 | 4, 2 | 3, 1 | 0.4 | −0.3 |
| 1.2 | 5 | 1 | 6, 2 | 3, 1 | 0.9 | 0 |
| 2.4 | 10 | 1 | 6, 2 | 3, 1 | 0.9 | 0 |

The first two rows are poorer than any market measured. There a contest is for the name of it.

- The hero's fee goes to the settlement's households when they enter, and a prize comes from there, each in one balanced
  `PurseChanged`. The other entrants' fees and prizes would only move inside that same account, so they aren't written.
  The hero can't enter for coin unless the account covers the pot at that moment. If it no longer does when the contest
  is decided, the hero is paid what is there, and the result says so.
- Fee and prize count toward the day's net winnings. Nobody is refused entry for having won earlier. So the most a hero
  can take in one market in a day is twice the limit plus the fee, about one day's work, on one day a year for each
  festival.
- The author may add a thing as a prize (`ItemAdded`). It is given once, whatever the setting for coin. It may not be a
  trade good, which is the only kind of thing a full pack has no room for (`economy/carrying.fits`), so it is never
  left lying.

**A good name.** A hero who wins is spoken of **in that settlement** through the word that exists. It is a new deed,
`won_contest`, with its row in `word/records.py` (`BASE_WEIGHT` 1, and `TRAITS` with none) and its words in
`word/telling.py` ("won the archery"). It is released at weight 1 whoever watched: five onlookers would otherwise make
it 2, which travels two days (`records.release_weight`, `travel.REACH`). There is no reputation of its own for
contests.

### 2.7 What comes of an evening

- The first sitting with somebody in seven days gives +1 regard, whoever wins.
- **The winner may give the stake back.** A sitting won for coin writes `last_win`: who, the market, the day, the
  amount and the minute it ended. The choice is there while the clock still reads that minute, so any time passing ends
  it. Saving and loading don't. A player who is really away for ten minutes or more finds it gone, since the world goes
  on without them (`run_world_tick_turn`). `StakeReturned` pays the coin back to the account it came from, lowers
  the winnings of **that** market and day by as much, raises what the opponent has left to lose by as much, and removes
  `last_win`, so there is no second time. The sitting still counts. The opponent's regard rises by 2. It isn't also
  counted as a gift of coin (`credit.py`). A sitting won by cheating can be given back too, and no act is undone.
- One person's regard rises by at most +2 in seven days from all of this. The rest is dropped. It is an acquaintance,
  not a bribe.
- They remember it by the memories there are (`MemoryNoted`, kind `did`), one a week with each person and not one a
  game, and may bring it up.
- It is no rest and fills no need.

### 2.8 The setting

**Coin wagers**, on by default (Q-1042). Off: no stake is offered or taken, contests have no fee and no pot, and
cheating isn't offered, since it has nothing to take. Every game, contest, author's prize and good name goes on as
before. Switching it off returns nothing: an entry already paid is played for its prizes.

## 3. State it changes

A small section `leisure`, each row with one purpose:

| Row | Holds | Dropped |
|---|---|---|
| `winnings: {<market>: {day, net}}` | Net winnings there that day | When a later day is written there |
| `sittings: {<npc>: {day, count, cheated}}` | Sittings with that person, and whether the hero tried to cheat them that day | The same |
| `purses: {<npc>: {day, had, left}}` | What they brought to lose, and what is left | The same |
| `last_win: {who, market, day, amount, minute}` | The stake that can be given back (section 2.7) | By `StakeReturned`, or when the next sitting ends |
| `goodwill: {<npc>: {since, given}}` | Regard given in these seven days | When a new week begins |
| `barred: {<npc>: until_day}` | Who won't play with the hero | Once it has passed |
| `contests: {<id>: record}` | Contests the hero entered or watched | **Never** |

A contest's id is `contest:<settlement>:<campaign day>`, so next year's is another. Its record holds the festival, the
game, the fee, whether the hero entered, and once it is decided the entrants, the bouts, the winner, the second, what
was paid and the minute it ended. A contest is decided once: a record with a result refuses another.

| Change | When |
|---|---|
| `GamePlayed` (game, who, market, stake, lead, rolls, result, cheat's band) | A sitting ends |
| `StakeReturned` (who, amount) | The winner gives it back |
| `ContestEntered` (id, game, fee) | The hero enters |
| `ContestResolved` (id, entrants, bouts, winner, second, paid, the minute it ended, or `cancelled`) | It is decided. The one record of the result |
| `PurseChanged`, `RegardChanged`, `MemoryNoted`, `ItemAdded` for an author's prize, the word's and the crime rule's own | As above |

One new mechanic, `game`, owned by `rules/leisure.py`, refused in a fight, with its rows in `PipelineMechanic`,
`MECHANIC_OWNERS`, `CHANGE_WRITES`, `rules-coverage.md` and the system map. Its acts are `play`, `give_back`, `enter`,
`take_part` and `watch`; code checks each against the state whatever the reading of the player's words was. Rolls are
seeded by the day, the opponent and the sitting's number, so going back and asking again gives the same throw.

## 4. What the narrator is told

The game's name, who plays, the stake, the result and how close it was, and any cheat with who saw it. Of a contest:
the entrants by name, the hero's bouts, the final. Never what the opponent has left to lose, unless a stake was refused
for it, nor what they would have done, nor a cheat that nobody noticed as if somebody had. A win, a sum or a prize that
the state doesn't have is refused as any false claim is.

Without a card game on the screen, the telling carries what kind of game it was: the cards that wouldn't come, the
piece given up too early. It may describe that as it likes, within the result. People may mention a game or a coming
contest in small talk; what they play among themselves is words only.

## 5. The web side

- **Ask for a game** on a person's menu, with the game, the stake and the most it may be; the dice as they are for a
  check. **Cheat** stands apart from the stake, from step 3.
- **Give the stake back** under a sitting the hero has won for coin.
- **A line for the fair's contest** in Around you, with **Enter**, its fee, its prizes and the hour; once entered, the
  hour; from twenty to twelve **Take part** or **Watch**; then a small table of the rounds.
- **Settings:** one row, **Coin wagers**.

## 6. World Forge, the editor and bundles

`games` on the world and `contest` on a festival, both optional. **Two readers drop what they don't know**, and both
have to keep `contest`: `belief/world._annual`, which rebuilds each festival with its name, date and `no_work` when a
world is installed, and `belief/days.festival`, which passes on a name and `no_work`. Where a culture has two festivals
on one day, the contest is that of the first one, in the author's order, that has one: `festival` takes the name of the
first already. The checks: known kinds and attributes, places that exist, at most one contest a festival, its game
listed and not `chance`, a prize that exists and is no trade good. World Forge names three to five games in the world's
own words and one contest for each festival. Bundles carry both. The shipped worlds get three games each, and a contest
for each of their festivals.

Old campaigns: a new document version (78 on the branch) adds the empty section. They have dice, by the default,
and no contests.

## 7. Build steps

| Step | What |
|---|---|
| 1 | Games for nothing and for coin; the lead, stakes and limits; giving a stake back; regard and memory; the setting; the person's menu |
| 2 | Contests: entry, the draw and the bracket, prizes, watching, forfeits, the word of a win |
| 3 | Cheating: the check, who notices, what they do, the month without games |
| 4 | World Forge, the editor and the shipped worlds' own games and contests |

Steps 2 and 3 were tested in a world made for the tests (`src/tests/unit/rpg/leisure_world.py`), before step 4 gave the
shipped worlds theirs.

## 8. Scenarios

1. A sitting for coin: the hero's purse and the other account change by the same sum, and the coin book balances.
2. A tie in each kind of game: no coin moves, and the sitting counts.
3. A stake one copper too high: refused with the most that may be staked, and nothing is played.
4. Ahead by the limit: no more coin in this market today; a game for nothing still, coin in another market still. Losing
   opens it again.
5. The hero loses until the purse is empty: no debt, no refusal before that.
6. An opponent who has lost what they brought, one without an account, one whose account is empty, a child: a game for
   nothing. A stake above what an opponent has left: refused, with the sum and the reason.
7. A fourth sitting, an enemy, somebody at work, a fight: refused, each with its reason.
8. A stake given back: coin, net winnings, the opponent's purse and regard; again at once: refused; after ten minutes:
   refused; after saving and loading at once: still there; after ten real minutes away: gone. After a sitting from 23:30
   to 00:30 it comes off the evening's winnings and not the new day's. A second one that week gives no more regard.
9. The same day rewound and played again: the same rolls.
10. Each row of section 2.5's table of what happened: the coin, the act with its outcome and value or its absence, each
    noticer's memory and regard, the word, conduct, the fine if it is reported. The opponent who caught it doesn't
    remember being robbed, and an onlooker of a failed one remembers a try. In disguise: the act is the look's. At
    night, indoors: others notice as often as by day. A second cheat with the same person that day: refused. In a
    sitting from 23:20 to 00:20: hush money is due by the end of the new day.
11. A contest of eight and one of four, in a market that pays 0.25 and in one that pays 2.4: every bout once, one
    winner, who gets more than the second; the fees and prizes balance, the prize paid once.
12. Too few people: not offered. Too few by noon: cancelled, the fee returned. One of those drawn dies that morning: the
    next in the order takes their place. Those drawn stand at the fair at noon, and go back to their day after it: at
    13:20 when it was decided from 12:20 to 13:20. After one cancelled at 11:45, time away moves the clock as ever.
13. The hero enters and waits, from 11:43 and from 11:55: they can take part. The same after sleeping late, after time
    away from 11:05, and after time away that begins at 12:10. They come too late: forfeited. They come without
    entering: watch.
14. Saved and loaded between entering and noon: the same entrants and the same result.
15. Contest winnings close the table for coin that day.
16. **Coin wagers** off, before and after entering: no coin moves but what was already owed; the author's prize is
    given.
17. **The balance run**, in `scripts/rpg_economy_sim.py`, over 60 days in every market of the shipped worlds: a hero
    with the best lead who plays every opponent they can, stays or moves between markets, enters every contest, and
    does or doesn't cheat. It reports coin an hour, travel included, beside an hour's work. Honest play must earn less
    than work, in every market and on every route. For a cheat it reports the fines and the closed tables as well
    (Q-1076).
18. Archery with a hero whose only weapon skill is the sword: no bonus. With one for bows: its `hit`.
19. Won before a crowd of ten: word of it stays in the settlement.

Gates: the RPG Python suites, the playthrough suite, the published-world golden, the balance run, and intent for "let's
play", "I bet two coppers", "I enter the archery" and "I cheat". The last needs lines that must **not** be read as
cheating, and `cheat` among the kinds that `scripts/rpg_intent_eval.py` counts as an act (`changes`, which knows only
`theft` and `pickpocket`): without it a line wrongly read as cheating isn't counted.

## 9. Questions for the owner

The owner decided all of them on 2026-12-24, as recommended.

| # | Question | Recommendation, taken |
|---|---|---|
| Q-1042 | Should playing for coin have a setting of its own? | Yes: **Coin wagers**, on by default. Off, every game and contest goes on without coin |
| Q-1043 | What is the right limit on winning? | Half a day's work, net, in a day. The first draft said a whole day's, which is too near to a living |
| Q-1044 | May the hero cheat? | Yes, in step 3, in ordinary games for coin, by crime's own rules. Others don't cheat the hero in this plan |
| Q-1045 | Contests only at festivals? | Yes, one for each festival, to begin with. They give a fair something to do, and stay rare enough to be looked forward to |
| Q-1046 | Should a game be playable on the screen, card by card? | No. A few rolls and the telling. A real card game is a project of its own |
| Q-1065 | Is the day's limit for each market, or for the whole day? | For each market. It is the table that has had enough, and the highest stake keeps a traveller below a worker's pay as well |
| Q-1066 | Are stakes of 1 to 4 copper right? | Yes. That is up to two hours' work for the people at the table. Higher ones would make the best player richer than a worker |
| Q-1067 | Does a successful cheat win outright? | Yes. It is what the risk is for. Its gain falls under the same limits, and it can be tried once a day with each opponent |
| Q-1068 | Does a hero who entered and came too late lose the fee? | Yes. The hour is told on entering and shown all morning, and a wait, sleep and time away stop for it |
| Q-1075 | How hard does the law come down on a cheat over 1 to 4 copper? As a picked pocket it would be a base fine of five meals (30 copper) and −15 regard | Lighter: a base fine of two meals (12 copper), the least severity, −10 regard. What people do on the spot stays as it is, and so does the month without games. If you want the pocket's weight, only the numbers in section 2.5 change |
| Q-1076 | May a skilled cheat earn as much as a worker? With +3 on the check it comes to about 0.95 of an hour's pay an hour, with +6 to about 1.2 | Yes. The day's limit holds it at half a day's work, each opponent is good for one try a day, and being caught closes the table for a month. The other way is to let a cheat only add to the lead, and then it is hardly worth the risk |

## 10. Out of scope

- Playable minigames and card hands, lotteries, betting on others' fights or races.
- A gaming house, as a business or as a place with higher stakes. The first draft let a world allow ten meals a sitting;
  that is several days' work and would need limits of its own.
- Others' games and contests worked out while the hero isn't there.
- Debt from gambling and a craving for it. A hero can lose what they carry and no more.
- Music, theatre, dancing and sport as spectacles: the festival's day may tell them, and no rule needs them.
- Drinking contests: they would need the needs and sickness rules, for a joke.
- Anything with real money.

## 11. Relation to other notes

| Note | How |
|---|---|
| [dice.md](dice.md), [checks.md](checks.md) | The same dice, terms and bands |
| [belief-and-culture.md](belief-and-culture.md) | Its festivals hold the contests |
| [world-economy.md](world-economy.md) | Coin only moves; what an hour's work pays is its figure |
| [crime-and-law.md](crime-and-law.md) | Who notices a cheat and what they do is its rule; `cheat` is a new kind in its tables |
| [news-and-reputation.md](news-and-reputation.md) | Carries the word of a contest won |
| [social-life.md](social-life.md), [real-people.md](real-people.md), [memory.md](memory.md) | Time together, remembered |

## 12. What was measured

The balance run (scenario 17, `scripts/rpg_leisure_sim.py`, reported by `scripts/rpg_economy_sim.py`) plays 60 days in
every market with the best lead there can be. The figures are thousandths of a copper an hour.

| World | Honest play, by market | An hour's work there |
|---|---|---|
| Market Road | 763, 835, 716 | 1190, 1110, 1190 |
| Aurelia | 761, 397, 760 | 1190, 970, 1190 |
| Vesper-9 | 769, 1525, 754, 1497, 408 | 1190, 2387, 1190, 2387, 901 |

- **Honest play pays less than work in every market**, by a third to three fifths. Going from market to market pays 215 to
  354, since the road takes the hours. A contest's mean gain is 0.05 to 1.1 copper.
- **A cheat pays more an hour than Q-1076 was told.** The question said about 0.95 of an hour's pay with +3 on the check
  and 1.2 with +6. Measured before any fine it is 0.9 to 1.5 of it with +3 and 0.8 to 1.6 with +6. The day's limit still
  holds it to half a day's work, and each opponent is good for one try a day. If every report were made and every fine
  paid, a cheat ends with nothing at the best and with a heavy loss as a rule. For every 100 tries, 25 to 293 people have
  seen one and play no more for a month.

**The intent gate** on the `game` set (24 lines, Haiku low, `docs/measurements/rpg-game-intent-haiku-low-2026-12-24*.json`):
20 of 24 wholly right on the first run. "Keep your stake" was read as lending, so the prompt now says that it is a stake
given back, and that a named opponent is the target. Three runs after that: 21, 22 and 22. What is left differs from run
to run, and mostly asks the player again. No line that isn't cheating was read as cheating in any run.

**Owed:** the full unit and playthrough suites (the owner's); the intent corpus, narration, latency and World Forge gates,
since those prompts have changed; and the owner's reading of the games and contests written for the three worlds.

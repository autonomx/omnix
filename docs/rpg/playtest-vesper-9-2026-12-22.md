# Playtest: Vesper-9, played to the end of its quests (2026-12-22 and 23)

An engineering playtest of everything built since the last one ([Aurelia, 2026-10-26](playtest-aurelia-2026-10-26.md)):
party, enemies, gear, economy, crime, weather, belief, news, fixers, powers, conduct and delayed consequences, and, in
the last two campaigns, disease and deep quests. Turns were
typed as a player types them and sent the way the play screen sends them (the streamed route), on a scratch database, with
every model call on Claude Haiku at low effort through the Claude CLI. Whatever broke was fixed as it came up. It does not
replace the owner's playtest (RQ-9.2), which judges whether the game is fun.

Six campaigns, about 2,560 turns. The first three open with Last Call at the Undertone. The last three ran on a trial
merge of this branch with `main` (document version 71), where disease and deep quests live:

| | Turns | On which world file | Where it ended |
|---|---|---|---|
| 1 | 112 | the old one | stopped, to begin again with the missing content in |
| 2 | 1,460 | with the new content | day 34, level 9, married with a child, every written quest done, Lantern Street occupied |
| 3 | 490 | the final file, but for four small additions | a poor hero, alone, city pressures left to grow |
| 4 | 81 | the merged file | day 2, Juno's quest answered in all three layers, the first settled |
| 5 | 240 | the merged file | day 5, level 3, two broken limbs set, sickness and healers asked about |
| 6 | 180 | the merged file | day 6, level 3, an infected wound healed, an outbreak lived through, the Sump Rot caught and eased |

## What was played

- **Quests:** all 10 the author wrote (three opening quests, the six contracts, Ines Okoro's own story), five of Nell
  Kessick's gigs, a neighbour's request, and three stories the game master wrote, one of them in campaign 3.
- **Fights:** alone, with companions, on the local map; guns, blades and programs; standoffs talked down, bluffed and
  forced; a toll paid; a third party's fight joined and stopped; a challenger; a foe who yielded spared; loot,
  ammunition, action points, an ally patched up. 352 of the first 1,650 turns of campaigns 2 and 3 were blows.
- **People:** 261 turns of talk; a companion hired, ordered about and grown; the hero's mother visited and given money; a
  hug and a flirtation; word told, boasted of, denied and paid for; three people's own plans overheard, asked about,
  helped, paid into, and one of them a break-in the hero joined.
- **Living:** meals, water, nights in a bed, at home and in the rough; hunger down to starving; paid work; trade, haggling,
  a fence, barter, borrowing and paying back, a room rented, a cloak made.
- **Growing:** ranks, attributes, abilities found, taught and let go; an augment priced; all points taken back and spent
  again; practice; books; the hotbar.
- **The city:** a theft, an arrest and two days in the cells; a petition; a cab, a hired ride, a ride broken, repaired
  and refuelled; exploring and sites; a pilgrimage, prayer, an offering and a service; the five pressures eased; time
  away; rewinds, retold turns; wishes about how the story is told.

- **A household:** a courtship, a vow, a house, a child born, named and minded by a hired carer.
- **Business and trade:** a stall owned and stocked, a stake in someone else's; goods bought in one district and sold in another with
  a hired cargo drone, both ways; a haul under contract; caravans on the road, and one met under attack.
- **Rule and war:** petitions, a seat on the city council and its votes, a post with the Red Knives, shares in Helix and
  a seat on its board; a war declared, a march, a siege with sallies, the fall of Lantern Street and its occupation.
- **A quest in layers:** Juno's, by talk, search and what people keep back, each layer answered and the first one settled.
- **Hurts:** a broken leg and a broken arm, splinted alone and by a healer, a healer's look-over and fees, a lost
  fight's setback.
- **Sickness:** a companion's wound gone bad, treated by a healer and nursed; day labour to pay for it; an outbreak of
  the Sump Rot, heard of on the road, with prices up and the healer out of time; the hero's own rot found out, a remedy
  bought from a stall that then ran out, taken, and the rot eased; a man in the crowd seen to be ill, looked over and
  talked with.

Not reached: settling the second and third layers of Juno's quest (their answers were found; their endings ask for more
trust), a death by illness, a quarantine.

To reach some of these sooner, the scratch database was edited by hand: the price of retraining in campaign 2 (now the
world file's), two uses of one skill's practice, three people's plans planted, the main story marked stalled; in campaign 3 a
broken e-bike and 80 credits given, and the bike once put back beside the hero after fix 305. For the second half of
campaign 2: 6,800 credits given; trust and affection of Ines Okoro raised three times (trust to 45, 72 and 74), Nadi Vale's trust to 30 and
Juno Rask's to 55; the child's due day moved from day 82 to 23; the economy founded again with the new settlements, the
roads laid again, and the new offices, shares and bloc members put in; the grounds Helix and the city authority hold
changed and one oversized old force removed; the war declared by hand; one office vacated to try it again. In campaign 5 a
line was added to one quest (its `premise`), which new campaigns have from the start. Campaign 4 has no edits. In campaign
6 the companion's wound was given another id and time so that its one roll for infection came up; the outbreak was begun
by hand; the hero was given the rot, and the stranger's made to show three days sooner; coin was added three times (to
60, 300 and 300 credits). So the course, care and word of sickness were played as they are, but how often a player will
meet them was not measured.

## How it holds up

The game can be played for a thousand turns and stays coherent. No turn left a campaign damaged, but one listing rule made
a whole campaign impossible to open until it was fixed. The game's own account of a turn agreed with what was stored; the
storyteller around it sometimes didn't.
Most of what went wrong was between systems, each right by itself: a trader the game master sent on an errand never went
back to the counter; politics made a history another part then never trimmed; two quests took the same bluff.

Five problems matter most, because long games meet them and all five are on `main`:

- **A campaign could stop opening at all.** A fixer reached by message who listed a region master's hunt made every read
  of the campaign a server error.
- **Every petition, bribe, battle, feint and siege scouting failed** with a server error, after it had been saved.
- **The campaign grew without limit.** 5.9 MB of world history after 15 days, copied every turn.
- **The main story finished itself.** Its later stages asked for nothing but what the stage before had set.
- **A second line sent during a slow turn failed** with a server error after 30 seconds.

What is still weak is the reading of the player's line on a small model, and the wait: 11 to 60 seconds a turn here.
Haiku through the CLI is slower than the route the latency gate measures, so these times say nothing about that gate.

## Found and fixed

About 450 fixes, each with a test unless "Without a test" below names it. The ones a player would notice:

### Turns that failed or slowed

| What the player met | Cause | Fix |
|---|---|---|
| Every turn a little slower, 1 s more for each hour waited | politics' drift was applied as its own batch and replayed with the rest, so the replay never matched and nothing was trimmed | replayed as applied (`causal_runtime.replay_causal_events`); old campaigns are trimmed at their next tick |
| A well-known hero met a challenger, and the turn failed | the reducer looked for the challenger in the region's deck, which challengers are not drawn from | a challenger needs no deck, and asks no toll |
| A second line sent while one ran failed after 30 s | the database's statement timeout cut the 120 s wait short | the wait is the lock's to end (`turn_order.py`) |
| "The turn completed, but its presentation was shortened…" on every streamed turn of a long campaign | the reply over its budget dropped the game's own words | the game's words stand until the storyteller's come |
| No encounter the game master wrote for a region's roads ever appeared | its proposals named a source the contract refuses, so the job failed | the source it may name |
| The campaign would no longer open | a missing bracket in the job listing, met only by a broker reached by message | listed properly (`jobs.build`) |
| A petition, a bribe or a battle was saved, then answered with a server error | its rolls lacked what the play screen shows of a roll | they carry it (`politics/acts`) |
| "I'd like to buy a stall here." failed | a reading aimed at nothing | such an aim is no aim |
| One slow reading lost the line | a timed-out call was taken as "nothing understood" | asked once more |

### Quests

| What the player met | Cause | Fix |
|---|---|---|
| The main story completed itself | stages that ask only for facts an earlier stage set | refused; the prompts ask for something to do |
| One bluff finished two quests' steps | every open step took the check | the step the line named, else the first |
| The person a contract sends the hero to could not be found by any line | they were cut from the reader's prompt in a full scene | they stay in it, and the quest says where they are |
| Dex, asked about the job they gave, said it wasn't their trouble | the plan didn't mark who asked | it does, with where the work goes on |
| Tamsin was paid for a name, then said they didn't know it | the line writer went by what had just been said | what the step reveals is true from this line on |
| Asked for work, a person agreed and never named the quest on offer | nothing held them to it | asked again if the line leaves it out |
| A person asked for work never knew what the job's key fact was, and the step completed | nobody in the data knew it | written in; Pell and Ines know it |
| A gig for members refused with no word of how to join | the refusal said only no | it says what joining asks, and a second member can vouch |
| A stalled story's "try again" could throw away the act being written | the choice stayed on offer | gone until the new try fails |

### Speaking to people

| What the player met | Cause | Fix |
|---|---|---|
| "Tamsin Calder, come with me" asked whether Tamsin Rho was meant | the reading's id over the player's words | whoever the line calls by name |
| "What can I sell you, Oren?" was answered by the wrong person, or dropped | a sale with no item was no reading; people away weren't looked for | the buyer says what they buy; someone away is said to be |
| A hero's own companion answered as a stranger at a counter | the plan never said they travel together | it does, with how the party stands |
| News was told to the person it was about | only the speaker was checked | everyone it is about must be away |
| "I sleep until morning" sat up all night; "I wait until midnight" waited half an hour | read as a wait; the hour left out of the reading | a sleep; as long as the words say |
| "Which power?" "Talk to the Moth." "The challenger is not here." | the game didn't know its own question had been answered | the question is read with the answer |
| The hero's mother answered as to a stranger, or a bystander answered for her | the plan never said they are family | it does; "Mother" is the mother, or is said to be elsewhere |
| Someone who had gone home was told as standing there | the line was an attempt like any other | it says where they are |
| Asked for a loan, a day's work, a repair or an augment, the one who does it said they don't, or named no price | the plan didn't hold their trade's terms | it does |
| "Where is ...?", "how far?", "where can I sleep / eat / work?" took ten minutes and came to nothing | no reading held them | answered from the rules, at no time |

### The world

| What the player met | Cause | Fix |
|---|---|---|
| A trader sent to wait for the hero stood there for good | the game master's move held for ever | it holds seven days |
| No creed in any world could hold a service | none named who may lead one | Vesper-9's do; the Forge is asked, and a release says when one doesn't |
| "Three hot meals" served one | a meal was always one | one for each who is there, each paid for |
| "I use the patch on Ines" healed the hero | the target was dropped | what heals can be used on a companion |
| A repair took 43 credits with nothing broken | the offer didn't look | refused free when nothing is broken |
| A man in the cells two days came out as hungry as he went in | prison food eased nothing | needs met at the floor |
| A cab refused a trip and didn't say why | no word on its range | it says how far it goes; a place past it has no card |
| A sealed envelope for the hero that nobody would hand over | the game master wrote a prop as an activity | an activity is only what is seen |
| Twenty credits put toward someone's stall took the whole purse | the sum was dropped on the way | the sum named |
| Augments at 4,000 to 9,000 credits and retraining at 2,880, for a hero who ends the main story with 334 | the world's prices and the engine's default rate | 160 to 360, and 144 |
| "I trade my cloak for a patch" was asked back as a sale or a purchase | no such deal existed | barter, in one turn |
| A lesson told as paid with no coin moved | read as talk | it is the lesson, or asks which |
| A foe who had yielded couldn't be let go in words | read as sending off a companion | the card's own choice |
| "I pay them" to a band asking a toll was refused, then asked back | read as a debt, or as money for nobody | it is the toll |
| The hired bike would not start, and later stood behind a building the hero had only walked through | empty when handed over; parked at the first door | full, and brought round |
| A man at home all day was awake from midnight to four in the afternoon, then asleep | his sleep was placed after his day | ten to six |
| Eight hours' sleep on a journey never told | only one-road journeys told it | told |

### The telling

| What the player met | Cause | Fix |
|---|---|---|
| Ale and tallow in a nightclub of 2099 | the narrator wasn't told the place or the kind of world | both are in its prompt |
| "Still unscratched", of a foe at half health | nor how hurt a foe is | nor is that left out now |
| An empty pair of quotation marks | nothing refused them | refused, and asked again with the reason |
| A deed of six days ago told as yesterday's | the talk's age given as the deed's | "the talk began yesterday" |
| The journal told prices and dice as the hero's story | every line of the turn was used | only what happened, ending on what comes next |
| A quest's step painted on a wall as a sign | the writer took the log for the scene | told that it is the player's log |
| Drones the hero looked for appeared | a look for something absent was told as finding it | it says where they keep |
| A break-in told as a business deal; a person in a fight called "it" | the game's own line said too little | it says what was done, and who is a person |
| "24 traders come and set up here" in mid-fight | people just made were told as arriving | they were always there |

### Household, trade, rule and war

| What the player met | Cause | Fix |
|---|---|---|
| Every district had the same stock and the same prices: no trade run, shortage or caravan could arise | the world named no specialties, and the derived ones came out alike | the world says what each district makes and wants (`economy.settlements`); a simulated year runs 426 caravans, 39 before |
| Nobody could tell what a house, a stall or a workshop costs | no seller lists them | told, with upkeep, before it is bought |
| A paper lantern at 216 credits | priced from the median of the seller's goods | priced from a meal |
| The hero's own mother warmed to a courtship | kin weren't checked | no blood relation can be courted |
| Ines refused the vow for ever, her story long finished | the quest didn't say whose story it was | read from the person it belongs to |
| A one-day-old answered its naming with a sentence | an infant was spoken to as anyone | sounds and looks |
| A petition on food shortages went to the council as one on the treasury | the nearest on offer was taken | the matter the line names, or what does press |
| Elected in the night, voted at the sitting, and never told | nothing sent word | told, with what the vote came to |
| "What did Helix's board decide?" and "How goes the war?" both answered with who governs | one answer for all of rule | each question has its own |
| A street taken by 150 soldiers in the night, told as any morning | arriving looked only at people by name | the soldiers are seen, and whose they are |
| Region measures pressed to 0 and never recovering | a pressure pushed on without a floor | pressed only as far as its severity, and recovering as it eases |

### Deep quests, sickness and injuries

| What the player met | Cause | Fix |
|---|---|---|
| Dell denied the sale their own quest is about | a clue kept back was given to the writer as unknown | put aside, not denied |
| A clue the line never said was counted as told | the plan's word was taken for the line's | asked for again, and else still to find |
| Paying Imre said nothing of what the money bought | the ask was met in silence | the turn says they will tell it now |
| "Dex, about the voucher": Dex didn't know what they had asked for | their quest's premise wasn't in what they are told | it is |
| A trader had "never heard of" the Sump Rot; nobody knew of a healer | sickness was in no one's knowledge | known by name, with who heals and what they charge |
| "I set my arm" aimed at the healer standing there | whoever was near was the patient | the hero's own body, unless the line says otherwise |
| A look at a fight cost the turn, or was refused | no move of the fight | told how it stands, free |
| Every campaign's region health could be saved as minus zero, which the database gives back as zero | the sign of a zero step | a plain zero |
| "I take one of the remedies", with one in the pack, was asked back among the stall's seven, then played as a theft | the reading saw only what is for sale | the one the hero carries (`intent_asked.remedy_held`) |
| "I treat Rhee's fever" went to the healer, or to whoever stood nearest | the model's aim over the name | whoever the line names; a full name isn't another of the family |
| A man covered in sores: "nothing in that work looks wrong" | a look told only their work | it says they look ill or hurt |
| "How is Rhee's health?" told their clothes | read as a look | their wounds, illness and strength |
| "Ask Brother Static to examine me" was half an hour of looking about | an unsure reading | the treatment, with its fee |
| A healer named who was across the city: someone else answered | whoever was here was taken | told where they are |
| The outbreak was told as "elsewhere" in the city it was in | the region's word alone was read | what goes round here is named as here |

### In the last campaign, elsewhere

| What the player met | Cause | Fix |
|---|---|---|
| A quest item handed over in words was still in the pack; a thing paid for changed no hands | only the coin or the talk was played | both sides of the deal |
| A finished job told to the fixer was small talk | not read as a report | it is the report |
| "I attack with the pipe", the pipe in the pack, struck with bare hands | the weapon wasn't in hand | taken in hand first |
| A companion told to strike one foe struck another, or kept back | the order to keep back held | the foe they are told |
| The people a beaten hero woke among spoke as if they had seen the fight | everyone at the place was a witness | only those who were at the fight |
| A walk to a place nobody has heard of went nowhere, ten minutes later | an attempt like any other | asked back, at no time |
| "We drink some water and set off for the market" drank and stayed | the first act only | the drink is had on the road |
| "I rent a bed from Ysolde and sleep" was asked back as a choice of the two | two readings, one line | the bed is taken; the sleep is the next line |
| A hireling warned about their wage couldn't be paid it | money for them was a gift, or nothing owed | what is owed, and they stay (`party/upkeep.pay_what_is_owed`) |
| "I ask Brother Static what he makes of the crowd" was a look at the crowd | the name wasn't seen after "I ask" | talk with whoever the line names (`naming.put_to_here`) |

### Caught by the suites afterwards

Play didn't meet these; the repository's own tests did, most of them faults of this branch's earlier fixes.

| What went wrong | Fix |
|---|---|
| A quest for three wolves refused the second for five turns: "already down" | asked only when no quest here still wants one (`meetings.still_wanted`) |
| "Where does Thorin live?" asked someone else about Thorin | told by the game |
| A healing ability used from its card named the foe as the one healed | it heals the one it is for |
| Lantern Street, a new place, was drawn as a town by accident, from its text saying "of the old city" | it is a town on purpose now: the authored atlas says so, for its market, stalls, work and siege |
| The docks, given a storehouse, were drawn as a walled storehouse | a port, mine or other open site keeps its open ground whatever it holds (`AtlasPlace.ground`) |

The intent gate, 1,200 lines read by the model, found three more that play had not met:

| What went wrong | Fix |
|---|---|
| "Dr. Kade, ..." and "Nadi Vale, ...", with both across the city, were answered by whoever stood there | a titled person is known by title and surname, and by full name without the title (`session/turn/naming.py`); it is told where they are |
| "Give my cloak to Dr. Selene Kade" handed it to Juno, the one person there | refused: she isn't here |
| "Remind me what First Night in Aurelia is about", a quest the hero has, was a roll of lore | the quest log |

The gate's own numbers, and why its family score fell, are in [current-state.md](current-state.md) (M2).

## Content written for Vesper-9

In the bundle, all of it waiting for the owner's review: what follows from each contract's ending, days later; branches
that open to a hero known for their conduct; deeds that become facts; relief of the five pressures; the seven creatures
and two wild places; Nell Kessick's book with its gigs; who leads each creed; shelter for every place. See the
[bundle's README](../../resources/examples/rpg/world-bundles/vesper-9-city-of-borrowed-minds/README.md).

The newest build (SHA-256 `1a54f84c…`, 2026-12-23) adds districts that make and want different things, open offices,
shares with holders, the ground Helix holds, a written map atlas and the roads between districts. Campaigns 4 to 6 were
played on it, but for one line describing Mitten, added since. **It needs this branch's code:** `main` refuses `economy.settlements`.

The file built on 2026-12-22 (SHA-256 `a3e01219…`), the one that works on `main` as it is, joins this content with what `main` had added by then, Juno's
quest in layers and the Sump Rot. On `main`'s code (`0dfee94cd9`) it was imported and prepared, and each of its three
openings was launched and played for seven scripted turns, without a model.

A campaign keeps its own copy of its world, so games already begun don't get this. The import refuses a world id that is
taken: give another id, or reinstall.

## Noted, not changed

**For the owner to decide**

- Road trouble depends on the pressures more than a player may expect: about 14 of 26 legs stopped in campaign 3, where
  all were left to grow, and 4 of 80 in campaign 2, where they were eased.
- Four hours' work pays about 5 credits and a meal costs 3, or 7 when the roads choke trade. The poor stay hungry.
- Skills past rank 3, and the sustained abilities that need them, are out of reach of ordinary practice.
- A meal barely helps someone starving, and a starving hero's own mother offers neither food nor a bed.
- Joining Nell's book needs a member's trust of 75, and a gig gives about 10. Five gigs and every quest came to 50. A
  second member can now vouch.
- Aurelia's first fights: 28 simulated campaigns of 100 turns won 113 of 229 fights; in 74 the foe ran off, which the
  measure counts as not won, and 30 were lost or left. The old simulated player hid this: it spent most of its turns
  asking one person to join. The rules before this branch give the same. Pending in `test_balance.py`: count a foe
  driven off as won, make early foes stand longer, or lower the early band.
- What the pressures say flips between easing and rising every few turns (Q-10).
- Sleeping rough costs nothing but a poor rest, and a rented room is slept in from anywhere in its settlement.
- Searching or recalling the same thing again pays its 10 experience each time.

- **Early fights are slow.** Simulated over four campaigns of 100 turns, a Vesper-9 hero reaches level 3, wins 33 to 83% of
  6 to 9 fights and loses none; an ordinary fight takes 5 to 9 rounds where 3 to 5 is the target. They fight with the
  engine's starting knife (1 to 3 damage). Vesper-9 isn't in `test_balance.py`.
- **A hero who never buys a weapon falls behind.** Campaign 6's, at level 3, did 1 or 2 a blow to toll collectors of 44
  health: about 40 rounds, and lost.
- Haggling won over a quest's price tells no new price, and a debt's surety can be far above it (720 credits for a fee
  of 25).
- A pressure may read "held in check" while the outbreak it feeds still runs.
- An occupation can't be answered by any act, and an officer's post states neither duty nor pay.

**Reading the line**

- One act a line: "a bed, then sleep" buys the bed. Two companions given orders in one line: only one hears.
- "I keep fighting" with too few action points repeats the refusal until the turn is ended, and with an empty gun strikes
  with it rather than reloading. After a fight it asks which foe.
- "I eat the stew" after eating it buys another.
- One act is lost when a line holds two ("I pay Maud and ask about the contracts" pays). "I wait until eight" stops at each
  need. A question no reading fits still costs ten minutes. "I eat a hot meal and drink some water" drops the meal.
- Asked to look after the sick hero, a companion who is no healer stands guard: only healers and the hero nurse.
- "I sleep until eight in the morning", said at midday, sleeps eight hours, to the evening.
- "Who is here?" on a crowded street names only those known, and a search that fails says nothing of what was sought.
- A question to a group is answered by one of them. "Ask the porters" asks which of fourteen.

**Companions and fights**

- Two foes of one name confuse the storyteller, and a caravan's fight doesn't say who is on which side.
- They fall behind on food and water and say so each time they drink the hero's.
- Told to guard or get back, they still trade blows. One foe alone takes 5 to 8 rounds.
- Helping one side of a shoving match becomes a gunfight.

**The telling**

- Gig notices weave the world's terms in awkwardly, and Juno said a quest's title aloud.
- The storyteller still invents small scenery, and once called Juno "him".
- A person unsure of a service's hour made one up, a sleeping healer answered at once, and a waking companion was told as
  indoors on the open docks.
- Juno talks as if they agreed to an ending that still needs more of their trust.
- Scenery comes back again and again (one trader's shutter and day-book), and a toll crew's clipboard went to a bystander.
- Creature parts are named oddly ("Grey Bloom Gears"), and a machine may clench its teeth.

**Without a test:** some wording fixes (a refused shot's range, the line on leaving a situation), the "Slight Fog" label, a
money word in a game master's text, the notice check made alone, and a search that uncovers a check. Fixes 299 (sparing
in words) and 303 (the repairer's price) have tests but weren't tried again in play. Many readings added to
the intent prompt have no line in the intent corpus.

**Stealth and intrigue**, merged after these campaigns and tried in some thirty turns of two new ones on the merged code
(document version 72): a hood bought, worn, and seen through by all who watched it go on, a false name, hiding with
people about, listening in, somebody followed, a theft in the open. The faults found and fixed:

- "I pull my hood up" was read as hiding, and taking a hood off or coming out of hiding when neither was so was told as
  done: what can't be done now is shown to the reading too, and refused with the reason.
- "I listen in on what they are saying" told what the hero had found out so far; it is a check of what they notice.
- "Who am I to the people here?" now says whom the hero goes as and who has seen through it.
- The refusal to hide says who is looking.
- A keeper, a lender or somebody asked to vouch who takes the hero for another was told of the hero's bed, debt or
  standing; coin given in a guise went by the hero's own trust.

- "I give myself up to the watch" where nobody of the watch is was talk, or a question back; it is refused with the
  reason, and so is paying a fine there.
- A look at one thing from a cell left out that the hero is locked in, and for how long.
- An arrest whose offences always go before a court did not say so, so asking for a hearing was read as nothing on
  offer. "Go quietly" now says it is to a hearing.

Played on to the end of the law: a strongbox picked and robbed, an arrest with the goods returned, the cells, the
evidence chest tried, the cell's lock picked, a second surrender, and the hearing at the Continuity
Window before Halden Ferris: the charges read, a plea on the law that failed, each count found proved or not, and the
time still to serve.

Not played: a dress at a guarded door, a captive freed.

**In the other worlds:** neither Aurelia nor the Market Road names who may lead its creeds' rites, so none is held there.

# Powers: the review record

What each review of [powers.md](powers.md) found and what was done about it. The plan alone says what is to be built.
Section numbers in the first column are those of the draft that was read.

## First draft, 2026-12-21

**Forwarded review 1 (2026-12-21)**: "approve the architecture in principle, revise the five major areas", then an
independent reviewing agent. Its reviewer said they hadn't seen the repository, so each point was checked against the
code first. Its answers to Q-751 to Q-779 are advice; the owner has decided none of them.

| Review point | Second draft |
|---|---|
| A. A pool-only definition leaves out the medic, siege engineer, captain and duellist (Q-752) | Taken. **Different** in the mark: a new `power` field, because the `power_source` label is already on every ability of an adopted tree. A contract of eight parts (section 3) keeps what a power is apart from what it is paid in |
| B. What the +3 is, how written damage relates to the blow, how the weapon's level is chosen (Q-753) | Both carriers' sums, term by term (section 4). The code answered the first: it is **damage**, once a turn, doubled against a foe |
| C. Condition lifecycle (Q-757) | When counted, landing again, recovery, order of checks (section 5). The point was right: today's rule counts and drops rows at the start of a turn, so a one-turn hold would have ended before the turn it was for, and nothing remembers a condition that ended. Recovery only for `held` and `silenced` |
| D. Tool, supply and device as explicit needs, shown before confirming (Q-766 to Q-768); where the next `study` power is | Taken. The first draft's "in working order" meant nothing: no item wears out or holds charges. Device uses are new, and the plan says so |
| E. Wards say their source and openings what they open; locks stay with locks (Q-775) | Taken. An opening lasts as long as a picked lock's, by the same clock |
| F. `shock` breaks a preparation on any hit in one section, a strong hit in another; a way out in text fights (Q-763) | Strong in both. In text, whoever is engaged with no foe isn't struck, so falling back is the way out |
| G. The `caster` tactic isn't proof of powers (Q-764) | Taken: it is also read from words in a name. An explicit `power_user` mark, or a written attack. **So** worlds already adopted get no such foes |
| H. Companions obey gear, creed, risk, law and witnesses; count for each power (Q-765) | Taken. A companion's creed can be read, but no record of their broken taboos exists, so none is asked for |
| I. No trust from a cast (Q-760) | Taken: `modify_relationship` leaves the authoring list |
| J. Backlash and trail made exact (Q-770) | Taken. A natural 1 isn't a sure miss in this game (`blows.strike`), so both can happen, and the plan says so. Powers with no roll never backlash. Trail for each user and owner |
| K. The creed belongs to the ability, and belief owns penance (Q-769) | Taken. The hero holds one creed at a time, so changing it makes the old faith's powers refuse until they return |
| L. `seek`'s range and what it says when it has no answer; the bounds of the `ward` working (Q-774) | One answer for every reason it fails, so it gives nothing away. Half the chance of a night attack, never none |
| M. Each working is an authored ability; one job or several; what `holds` may reveal | Taken: one job each, records and facts of the place only |
| Q-771 only if abuse and healing are tested | Never for healing or pool-giving powers; a test for loops |
| Q-772 define detection and evidence | Three ways of noticing and no other; a trail is no proof of the offence |
| Q-778 name covers risks and overdraw | "Dangers of power" |
| Balance: percentage points, sample sizes, resources spent | Section 14, with the number of fights each band needs |
| Q-780 to Q-782 | Added. A tree can already ask for stamina and the pool together. Q-782 has four stated differences |
| Order: the contract first | Step 1 opens with it, before anything uses it |

**Found while checking, beyond the review:**

| First draft | The code |
|---|---|
| "The path exists: a bomb already strikes this way", on another skill | Only its damage is its own. Its accuracy is still the weapon's and the weapon skill's |
| A power rolls on "its own skill's rank" | Power skills may not have `hit` or `damage` ranks (`tree.py`), and three striking pool abilities name no skill. Hence Q-783 |
| `mend`: "one thing repaired" | Only a ride can be broken; the working mends that, or a companion |

## Second draft, 2026-12-21

**The numbers.** The forwarded review proposed eight questions as Q-784 to Q-791. The conduct note has held Q-784 to Q-808 since the
same day, so they are Q-809 to Q-816 here, in the review's order. Q-817 is new.

**Forwarded review 2**: "architecture approved in principle, specification needs another revision". Its answers are advice, as before.

| Review point | Third draft |
|---|---|
| A. The damage formula: what "price" and "share" mean, the bonus in an area, the sign, no written harm, rounding (now Q-809) | Two sums in numbered steps, with worked numbers for each resistance. The bonus is for every target. Left-over armour comes off the power's part |
| A. A world may have no blade | The engine's own row is used, with the world's band for main-hand weapons, so it is always known. The plan calls it a measure, not an item |
| A. Which rank effects a power skill keeps (Q-783) | All of them. `hit` and `damage` are added as choices, and nothing is taken away |
| B. Payment and refunds contradict each other (Q-810) | One table for every outcome and every kind of cost. "Gives back the cost" means pool and stamina only |
| C. A power that does no harm has no hit formula (Q-811) | Names a skill and uses the same sum. It also takes the turn's one ability against a foe |
| D. Foes: source, risk, visibility, strength of conditions (Q-812) | "Four differences" is now a table of hero, companion and foe. A foe's power has a source, its backlash and a written strength. **No** trail and no offence: neither is kept for a foe |
| E. Condition strength, recovery's clock, landing again on the last turn, `slowed` in the holder's own turn (Q-813) | Each written in section 5. Strength is the tier alone, not 2 + the tier (below) |
| E, F, K. Immunity, resistance and an invalid target are different things | Four ways a creature stands to a kind, kept apart from being immune to a condition or recovering from it |
| F. `corrosion` has no state, and `shock` breaks something that doesn't exist until step 3 | `corroded` is combat's own state, from step 1. `shock` jolts from step 1 and breaks preparations from step 3 |
| G. A trail that fades daily never reaches three (Q-814) | A rolling seven days, shared by all of an owner's places |
| H. One working did two wards' work; a ward that holds may block the story; a device's use when a working breaks off (Q-815) | Two workings in the example; the check covers `holds`; the use is kept |
| I. Companions: patrons, finding, orders against the law (Q-816) | No person as patron for now. Found once for the party, learned by each. An order sets aside the hesitation, not the law |
| J. People who always know where a power is taught | They answer from what they know. The first hint is the ability's own |
| K. The least damage and weakness in an area | Halved after resistance, 1 at least, never for one who is untouched. One try for a weakness a turn, on the one aimed at |
| L. Who is struck when a prepared power comes in a text fight | Settled and named as it is prepared. **Different:** companions don't stay behind when the hero falls back, because today's rule takes the whole party |
| L. A heavy blow is one that takes over 40% of full health | **Different:** all harm since it began preparing, added up. One blow of that size is out of a hero's reach against a tough foe |
| M. Who counts as having a source | The hero and companions by having a power from it, others by the mark |
| N. Tool, supply, device | As the review's table. Devices refill at dawn, never "for a supply" |
| O. The common blade's accuracy; whole levels; ranks or their numbers | It is 0; rounded down; the numbers the ranks give |

**Agent review** of the same draft against the code: 21 findings, two of which would have stopped a step (1 and 2). All are taken in. Those
the forwarded review doesn't already cover:

| Finding | Third draft |
|---|---|
| 1. `slowed` could take a foe's whole turn: many have 6 points and one blow for 5 | It never takes the first blow. Any mix of conditions that leaves a fighter unable to strike asks `lost_turns` |
| 2. Companions have no attributes, skills or prices, so section 4's sums can't be theirs | Their own column in section 7's table |
| 3, 4. Falling back: its price was left out, it is refused with no foe near, and a foe who reaches the hero again would have struck anyway | The price is stated; allowed while a power is being prepared; whoever fell back stays spared |
| 6. A guard steps in front of blows | Not in front of an area |
| 7. A power paid in stamina or supplies would have needed a bow and an arrow | Those rules ask what carries the power, not what pays for it |
| 8. To-hit terms left out: a running boost, held abilities, the ability's own help | All stated, the same for both carriers |
| 10. A campaign begun between steps 1 and 4 would have gained finding and risk mid-story | Step 1 stores a source and a name only |
| 11. Harm by the turn passes over a boss's phase, nerve and the end of the fight | It goes through what follows any loss |
| 12. `signal` and `shock` did nothing on a strong hit to an ordinary foe | `dimmed`; `jolted` |
| 13. No scale for a lock's or a ward's strength, no notice band for a lock opened by a power | Today's difficulties; a fixed band |
| 14. "Nothing in the campaign" was stored at step 1 | The tree and creatures are held in the campaign, so step 1 is a document version |
| 16. Readying a `defense` power against a prepared one | Dropped: defend and guard already do it |
| 17. Companions' picks aren't abilities today, and `support` heals nobody | Sections 0 and 8 corrected; step 3 builds the pick |
| 18. A mage still relies on their weapon for the rest of the turn | Said plainly, and Q-817 asks about a plain power |
| 19. A working's check left out attribute and ranks | Added |
| 20. Sleepers count as onlookers in `seen_by_all`; backlash for companions and foes | People awake only; each has its row |
| 21. Q-780 to Q-783 were also the conduct note's | That note has since moved its own, so these four stand |

**Found while writing the third draft:**

| Second draft | Third draft |
|---|---|
| Burning did 2 + the tier, doubled: 12 over two turns at tier 1, more than the blow of 9 to 11 | The tier, doubled: 4 over two turns |
| Heavy ordinary blows of foes would have had to be prepared too | Powers only: ordinary attacks don't change |
| "Failing by 5 or more" wakes a ward | Every failure is by 5 or more in today's bands, so: a working that fails |
| Nothing on the hero's conduct | The owner decided on 2026-12-21 that it also counts for a creed's powers (Q-793, the conduct note). Section 9 says so |

## Third draft, 2026-12-21

**Agent review** against the code, asked to look for places where two builders could still build two games. Verdict: **steps 1 to 3 not
satisfied, steps 4 and 5 satisfied with small points**. It confirmed every worked number of section 4 and that the weapon-carried sum equals
today's code, and found no broken invariant. It didn't check the counts of the bundled worlds' items, the difficulty of 13 for a lock, the blade
and foe-health tables, what the neighbouring notes say, or balance. All 25 findings are taken in.

| Finding | Fourth draft |
|---|---|
| 1. Whether role `power` needs a pool, and which field names the skill a power rolls with | A pool only if a rank enlarges it. A new field, `rolls_with`, apart from `requires_skill` |
| 2. Criticals: a natural 20 isn't always a sure hit today | None for a power carried by itself: a natural 20 is only a high roll. A weapon's critical counts as a strong hit |
| 3. What a weakness adds, and when | 4 before doubling, and the foe reels, once a turn |
| 4. Who is alive, has a mind or is a machine | A table by creature kind; what a person has had fitted is recorded for the hero only |
| 5. "Up to two more": which two | The order is written |
| 6. Order between a landing condition and a boss's new phase | The condition lands, then the phase clears. `recovering` stays and preparing goes on |
| 7. A lost turn against the other conditions | It counts for every row but the stun |
| 8. Finding and opening in running campaigns | Only for abilities with the `power` mark, so running campaigns keep theirs (Q-776) |
| 9. When a foe begins to prepare, what it pays, how rest is counted | Written step by step in section 7 |
| 10. A power as an early or a parting blow | Never |
| 11. A turn lost while preparing, and `held` when the power is due | Any lost turn breaks it |
| 12. Falling back on the grid, and what it does for the hero | The hero is judged by where they stand, the companions as in text |
| 13. A companion's carrier, price and calling | A table by calling, prices from their 8 points, only strikes carried by themselves |
| 14. Supplies are named before they exist | Tools, supplies and devices come with step 4 |
| 15, 16. A strike with no bonus; the price of one carried by a weapon | Striking is read from the carrier and the kind; the weapon's price, 3 at least |
| 17. `line` and `burst` against walls | Written in section 4 |
| 18. A lock or ward too strong for the power | Refused beforehand, at no cost |
| 19, 23. "Untouched"; what a `seek` with no answer spends | One wording; it spends everything |
| 20, 21, 22. Storage, the damage roll of a backlash, who owns a trail | Two reads named, `power:backlash`, the place's group first |
| 24, 25. The `ward` working's place; where doubling happens | Only a camp in the wild; `blows.strike` |

**Found while writing the fourth draft:**

| Third draft | Fourth draft |
|---|---|
| A foe's power was prepared if it could take 40% of a hero's health, and ignoring one was to cost 25 to 40% | A new hero has about 100 health and early foes hit for 3 to 6, so neither could happen. The first is now measured against the world's damage budget, the second in that foe's ordinary turns |
| Beyond the pool, health paid one for one | Three for each point: at one for one, 100 health would have tripled a pool of 20 to 50 |
| Conditions named `held` and `exposed` | `pinned` and `off_guard`: the code already uses the other two names for something else |
| In a text fight, one aimed at who is engaged with no foe | The others it reaches are those engaged with none |

## Fourth draft, 2026-12-21

**Agent review** of steps 1 to 3 against the code, by a reviewer who hadn't seen the plan before. Verdict: **steps 1 and 2 satisfied, step 3 not
satisfied**. It recomputed the blade and foe-health tables, the difficulty of 13 for a lock, the heavy-blow figures and section 4's
worked sums, and found them right, and it found no chain that locks a fighter out. The counts 22, 10 and 13 agree with the
abilities inventory; it didn't count them again from the trees. No fight was simulated. Findings 1, 3, 5 and 7 were then looked up in the code and
stand; all twelve are taken in.

| Finding | Fifth draft |
|---|---|
| 1. Blocking: a power written among a creature's `attacks` fails the world check on a whole turn, makes a clawed creature a shooter, takes away the plain blow of one that names no attacks, and leaves unclear who gets the once-a-turn bonus | Powers have a list of their own, with a check of their own |
| 2. Blocking: a `power_user` mark gives "one power", and nothing says which | A table of what the mark gives when nobody wrote one |
| 3. Blocking: on the turn a power is due, whether fleeing or calling an ally comes first; `pinned` with a broken nerve | One ordered table of a foe's turn. A broken nerve breaks the power; else the power comes before what its behaviour asks |
| 4. Blocking: "within range" has no meaning in a text fight, or toward companions | Range 1 and `around` need an engaged target; a longer one reaches anybody |
| 5. The danger budget doesn't count affixes, as the plan said | Corrected; a quarter more for a creature with a power, to be measured |
| 6. `off_guard` on a boss ended before the hero could use it | Keeps its two turns there |
| 7. The checker of `condition_immunities` knows five names only | Named in section 5, to be changed with step 2 |
| 8. `slowed` does little to a foe with one blow | Kept, and said |
| 9. A condition on an ordinary attack would escape preparing | An ordinary attack can't carry one |
| 10. No rule for when a companion uses a power that weakens, finds or opens | Written; the last two by order only |
| 11. Foes who join late; allies who aren't companions | Worked out as each joins; allies count after the companions |
| 12. "Only a weakness ever stuns" | It costs a turn by a mark of its own |

**Changed while taking these in:** a power had to be prepared when its damage was over one and a half times the top of its level's band. It is
now prepared when it doesn't fit, with the foe's other blows, in the whole turn the band allows. That is one test instead of two, and the
world already has it. Between two and three times the top is asked of one prepared for its damage alone.

## Fifth draft, 2026-12-21

**Forwarded review.** Verdict: keep the fifth draft as the working specification, close nine mechanical gaps, and have the new step 3 reviewed before
anything is built. It also asked that the changed parts of steps 1 and 2 be checked again, and that no more systems be added. Each point was looked up
in the draft and the code first.

| Finding | Sixth draft |
|---|---|
| Approval of steps 1 and 2 was of the fourth draft, not of what the fifth changed | True, and the status line says it. But the fifth draft didn't change the damage sums (section 4) or the payment rules (section 3), which the review names. It changed small parts of section 5, and section 7. The sixth does change sections 3 to 5, so those need the check |
| A. What a prepared power pays, and when | Preparing takes the turn and pays nothing more. The price is paid as it comes, first. A slowed foe pays what it has and it still comes |
| B. A rested power with its target out of range; which quick power | It isn't begun, stays rested, and never turns quick. Author's order, one target settled beforehand by today's tactics |
| C. "Nobody is added later" against walking into the squares | An area on the grid locks squares, and walking in counts. Everything else locks names. Companions have no squares, so they can't walk in |
| D. Row 1 left out turns lost to conditions | It asks `lost_turns`, which learns that cause |
| E. A power that only hinders; armour above the weapon part; the kind on a weapon's blow | No carrier for the first, and a strike with nothing written still does its ordinary damage. A worked example for the second. Optional on a weapon's blow, required of a power carried by itself |
| F. A companion's sums | Written out: to hit, damage, areas, weakness |
| G. The plain power's exceptions | A table. It isn't the turn's one power, costs only its points and has no risk of its own; the law still counts it |
| H. `slowed` for foes and companions; `pinned` and falling back; `jolted` and `corroded` unseen; mixed immunities | The price of one blow is always left, named for each. The other three are written, and tested in section 16 |
| I. Setting aside what a working will pay | **A different answer:** a working is one turn, as a rest is, so nothing else can spend it. Things can still be eaten or stolen in those hours, so it is all looked at again at the end |
| The mark's own power scaled twice | Worked out at the level met, and final |
| One power a turn, with a prepared one coming | It is that turn's one |
| Two casters in an author's group | Allowed. The limit is for groups the engine makes up, and those are switched off today |
| A companion's backlash, the two counts, who did it | Two counts kept apart; the power is gone until dawn; the act gains a `doer`, which today's record doesn't have |
| A blow that finds two weaknesses | One try, one 4 |
| Balance: matched fights, several kinds of caster, a quarter more as a guess | Section 14 |

**Found while writing the sixth draft:**

| Fifth draft | Sixth draft |
|---|---|
| `slowed` "never takes the first blow" and "never fewer points than a blow costs", which differ when a foe must first close in | Only the second. A slowed foe may arrive with too little left to strike |
| `silenced` could leave "nothing but powers" to a foe | It can't: a creature that names no attacks has a plain blow |
| A quick power didn't count as something to do for a `pinned` foe | It does |
| A power without a kind could poison a corpse | The condition's own kind is asked as well |

## Sixth draft, 2026-12-21

**Agent review** of step 3 against the code, with the changed parts of steps 1 and 2 checked again. Verdict: **steps 1 and 2 satisfied, step 3 not
satisfied**, for want of five rulings. It worked the figures again and found them right, found no chain that costs a fighter two turns running, and
found nothing undone that an earlier round had settled. It read only: no test, fight or tool was run. The five were looked up in the code and stand;
all sixteen are taken in.

| Finding | Seventh draft |
|---|---|
| 1. Blocking: a foe's target comes from `others.target_of`, not `foe_target`, so every second foe goes for a caravan's guard; and a guard is never listed among those engaged, though always counted as beside a foe | The right rule is named. A guard counts as engaged with every foe, for range and for who else is caught. Falling back doesn't spare guards, since they aren't the party's to call back |
| 2. Blocking: when an area is in range of the hero on the grid | When its squares, laid now, would hold them. A `burst` has its middle on their square |
| 3. Blocking: closing in after a power. In text today's price is cut off at nothing, so a foe with 2 points left would still arrive; on the grid the walk is worked out from its full points | Paid from the points left, in both kinds of fight, and it never runs. One making up for a lost turn closes in free, as today |
| 4. Blocking: when, at whom and in what order companions use powers by themselves | A table of five rows, first that applies, at the start of their turn. Orders and roles hold |
| 5. Blocking: a `pinned` foe whose tactics name somebody out of reach | It chooses only among those in its reach, if there are any |
| 6. Whether preparing leaves unspent points | None, so no better defence |
| 7. A foe that has struck early, and quick powers | None that turn. Nor does it begin a prepared one, which goes beyond what the review asked: it would have had two turns' worth |
| 8. When a stun breaks what is being prepared | As it lands, and rest is counted from the turn it costs |
| 9. A broken nerve and "nothing to do" | It has only fleeing to do |
| 10. Whole or half harm for the hero on the grid | Whole in the middle square of a `burst`, half around it; whole in a `line` or `around` |
| 11. Burning, and the 40% that breaks a power | It counts |
| 12. A foe the map has no square for yet | Does nothing, as today |
| 13. A power of which nothing can land on the target | Not allowed. A quick one that only leaves a condition isn't used on somebody who has it or is recovering |
| 14. The mark's own power, and rank | Twice the top with what the rank adds: 12 for an elder at level 1 |
| 15. The group's leader is marked after its cost is counted | The one who keeps powers is chosen last. Until then the extra is counted once, on the dearest who has any |
| 16. The points left as `points.worst_turn` reads them; early blows of a slowed foe; a heavy load among the shared terms | All three written |

## Seventh draft, 2026-12-21

**Agent review** by the same reviewer, of the changes and of sections 7 and 8 again. Verdict: **steps 1 and 2 satisfied, step 3 not satisfied,
narrowly**, for two passages. The sixteen findings are closed but for those two, and nothing accepted earlier is undone. It read only, and didn't look
into whether a fight with guards ever gets onto the grid.

| Finding | Eighth draft |
|---|---|
| A. Blocking: as worded, a foe's `burst` had no limit of range or sight, since its squares always hold the hero | The middle square must itself be in range and in sight |
| B. Blocking: the walk on the grid is worked out before the companions act, and allows only for a blow. A touch power used after walking, and a power broken in between, came out differently for two builders | A touch power counts as a blow does. If the foe isn't going to do what was counted on, its walk is worked out again |
| C. Guards, when the one aimed at is engaged with nobody | They come after the others |
| D. Whether the guard rule holds for the hero's areas too | No: for foes' powers only. The lock table names guards |
| E. The companions' table: filter first, or choose first | Filter first. A mending power reaches anyone of the party. A foe with no square is never caught |
| F. A power broken by burning as its turn begins | That turn isn't one of the rest |
| Poison toward the 40% | All harm by the turn counts |

## Eighth draft, 2026-12-21

**Agent review** by the same reviewer, of what changed and what it touches. Verdict: **steps 1, 2 and 3 satisfied**, nothing blocking. It read only:
no fight was simulated, and whether a fight with guards ever gets onto the grid wasn't looked into. Two notes for whoever builds step 3:

- `others.until_hero` gets only the finished walks today. To work one out again it must be given the field, or a function that does it.
- A foe with a second turn in one pass has no walk and holds, as today. The note now says so.

**Forwarded review 4 (2026-12-21)**, a reading of the document only: "retain the current build order, settle the owner decisions, make these final
corrections, and have the current Step 4 and Step 5 reviewed before implementation reaches them." It agrees with every recommendation in section 18.
That is advice; the owner has decided none of them.

| Review point | Ninth draft |
|---|---|
| A. An area that does no harm couldn't exist: an area carried itself, and so had a blow's damage | Taken. Shape, carrier and harm are three separate answers, in a table (section 4). An area may have no carrier: one roll for each one caught, and only its condition lands |
| B. The 40% that breaks a prepared power should count harm received, not health lost on balance | Taken. The harm is added up as it is taken, and healing takes nothing off. The sum takes the place of "its health as it began" |
| C. Where a source's own kinds of harm are listed | Taken: `harm_kinds`, optional, on the source's row, from step 3. With no list, a roll among the world's kinds that always leaves out `signal` |
| D. The same power twice in a turn could get the same dice; `power:kind` wasn't in the list of rolls | Taken, as a table of what names each roll. Found with it: a fight's own seed has no campaign in it, so two campaigns could share dice. The campaign's seed is added for powers, and old fights keep their dice |
| E. A `gift` could be written without a risk | Taken: refused before play, by what the power ends up with after its own answer |
| F. The order of a foe's quick power and its walk | Taken, as four steps in one order for text and grid. It never walks for a power's sake |
| Steps 4 and 5 were last checked in the second draft | Right. Both were given to the reviewing agent (below) |
| A fireball centred on something fire can't touch | Meant: the others take half. The choice shows it. An area with nobody in it that it can touch is refused |
| A weapon that couldn't strike; the weapon's material and the power's kind | Refused before anything is paid. The two are asked apart |
| The 25% a generated power adds to a foe's cost | Stays a first guess, with its own tests |
| Companions closing in with what points are left | 4 points, or they stay where they are, in both kinds of fight |
| Going beyond the pool when stamina is short | Refused. Health makes up the pool and nothing else |
| A natural 1 that is also "at a cost" | One backlash |

## Ninth draft, 2026-12-21

**Agent review of steps 1 to 3.** Verdict: **all three satisfied**, nothing blocking. It read only. Twelve small findings, all taken in:

| Finding | Tenth draft |
|---|---|
| 1. "Its target allows" starts with range, so before the walk no power could count | "Would allow from beside them" |
| 2. A foe closing on a companion or a guard while the fight is on the grid | As in a text fight, since they have no squares |
| 3. A foe that struck early, when it wasn't preparing anything | Said for every such foe: it may only close in |
| 4. Its power fells the target before it has closed in | It asks for a target again, strikes only what it can from where it stands, and walks no more |
| 5. Section 3's table still gave a power today's blow when nothing was said | No carrier, and so no blow, unless one is written |
| 6. Whether a lost turn is whole for those half caught | Every condition but harm by the turn is whole |
| 7. "The kind of creature" in the `power:kind` roll could mean all the undead | The creature's own row, its `definition_id` |
| 8. A world with only `signal` and `spirit` could still roll `signal` | `signal` is always left out |
| 9. A foe's power has a name and no id | The roll uses the name, and no creature may have two of one name |
| 10. Whom a companion's weakening area catches | Whom section 4's table says |
| 11. `harm_kinds` was missing from storage, and "a mending power is for one" from the checks before play | Both added |
| 12. A pool-paid power carried by a bow would use no arrow (`hero_acts.manner`) | It uses one, and is refused without |

**Agent review of steps 4 and 5**, by a reviewer new to them. Verdict: **neither satisfied**. The ways of having a power, the backlash table and going
beyond the pool could be built as written. The law, the order of a working and wards that see could each be built in more than one way. It read only. The
main findings were looked up in the code and stand. All 26 were answered, two of them otherwise than it proposed (4 and 5 together, and 12).

| Finding | Tenth draft |
|---|---|
| 1. Blocking: a working "like a rest" is resolved before the world's hours exist. Nothing in a pack spoils, and nobody steals from it | Six steps in order. The hours pass on the body, then the check, then the world's tick. Only what the party ate or drank can be missing |
| 2. Blocking: what stops the hours | They pass as in a wait. A new stage of hunger or thirst, or a death's setback, breaks the working off. An appointment is foretold and doesn't |
| 3. Blocking: who may work one | The hero only; a companion can help with the check |
| 4. Blocking: politics' rules couldn't bring such a law, say which source, or lift it | Two proposals under `order`, with the `law` authority, over the one source its author wrote. `faith` isn't used |
| 5. Blocking: a law the world begins with had nowhere to live, and no force without a watch | **Different**: a list on the world's `watch` rows, not on a place or region, since only a watch's law makes an offence. A decided policy takes its place. The network's owner forbids nothing by law |
| 6. Blocking: how a stranger to the law is told apart, and who warns | The first use that would be charged is warned instead, by whoever noticed, and the law is known from then on. What else counts as knowing it is listed |
| 7. Blocking: this note and the conduct note disagreed on which powers conduct can stop, and on what a model is told | Only a `divine` power may name a creed, so both say the same. For conduct, a model is told only that the prayer failed |
| 8. Blocking for that job: what a ward that sees does | It sees every offence and use of a power in its place and tells its owner at once; where a law holds, it is reported |
| 9. A long working would use up the time its own ward stays open | Counted from the minute it ends. A group's place counts as having no owner |
| 10. How a working on a ward is noticed, and from where it is worked | As one act is in section 6, and from where a lock could be picked |
| 11. The camp ward: where it is kept, which nights, and a halved chance falling to nothing | On the place until the next dawn, for a camp the hero makes there, never under 1 in 100 |
| 12. A one-hour working carried a whole night's risk of a band | One roll, half way through, never a surprise. **Beyond** what was proposed: a camp's chance times the hours, ÷ 8 |
| 13. What the check adds up | `checks.check` with all it adds, but the attribute is its skill's, and `hit` ranks stand in for `check` ranks |
| 14. `mend` and `cleanse` | A ride that is here and not stolen. A wounded companion in full, though the wound stays. `cleanse` waits for the disease plan |
| 15. `seek` would find every wanted person, and miss a neighbour asleep at home | Someone in hiding gives the no-answer; someone at home is in their settlement; what counts as a thing is said |
| 16. What a trail's owner does with it | Nothing follows by rule. An entry keeps the act's id and belongs to the place opened, and names the doer of each open case |
| 17. A licence on the model of permits made for roads | An item sold at the permit office, two meals unless written, good for the party |
| 18. "A creed's sacred law may also hold it" | Dropped |
| 19 and 20. The fine, and what makes two uses one offence | Five meals and no part for value. Named by hour, place and source |
| 21 and 22. Where a power can be found, at what price, and what if its teacher dies | Said in section 9, with a writing for sale from the next dawn. "No more than two out of reach" is dropped |
| 23. "For sale somewhere the hero has been" can't be checked before play | In the starting settlement |
| 24. A campaign begun earlier could still be given a law by politics | Politics may name only a source whose row was written at step 4 or later |
| 25. With the dangers of power at none, "at a cost" costs nothing more than success | Said in section 13 |
| 26. The README still said eighth draft | Changed |

## Tenth draft, 2026-12-21

**Agent review** of steps 4 and 5 by the same reviewer. Verdict: **neither satisfied as written, and nothing blocking**: step 4 wanted three rulings
and step 5 one, after which it would call both satisfied without another round. Of the 26 findings, 23 are closed and three partly (4, 8 and 17). It read
only. Its four serious findings and the order of a collapse were looked up in the code, and stand.

| Finding | Eleventh draft |
|---|---|
| S1. A sitting brings only the two best proposals, and these two would never be among them. If they were, a polity would forbid and allow by turns | First in the list, and preferred by 1 where a source is distrusted. Neither again while a passed one is kept, 60 days |
| S2. An occupier doesn't bring a row of its own; it takes over a copy of the town's | Said as the code has it: the law and its licences stay until the new rulers' own sittings change them |
| S3. Only a town that sells road permits has a permit office, made once as the campaign begins | One is also made wherever a source is forbidden, or distrusted by who keeps the law. The licence names the watch's place as well as the source, and is sold only while the law is in force |
| S4. Whether a ward that sees also sees its own opening, and whether it goes on seeing after a failure | It doesn't see its opening. A failure is seen by any ward, once. A seeing ward goes on seeing |
| m1 and m2. Where the policy is read, and one list written to places that had different ones | At the place the row belongs to; each place's own list, with the source added or taken out |
| m3. The news of a sitting doesn't say which source | It names it |
| m4. The curfew makes an act that nobody saw | Not here |
| m5. A second use in the hour of the warning; a witness who would have kept quiet | It can be charged. They warn nobody |
| m6. Where a dead teacher's writing is stored, and a lost writing | Worked out from the world, stored nowhere. A lost writing is treated the same |
| m7. Roads that wait on the story | They don't count as open |
| m8. Hunger or death before the band's roll | Whichever comes first |
| m9. A collapse comes before the world's tick, not after it | Corrected |
| m10. The band's chance is a fraction of 1 in 100 | **Different**: the roll is 1 to 800, so nothing is rounded. A camp's roll stays as it is |
| m11 and m12. From when a retry is counted, the check's own ten minutes, and which calling helps | From the end of the last try; not added; a scholar's |
| m13. The hour of a working's act, and one broken off | The hour it ends; none |
| m14. How code tells a secret place, and someone at home from the dead | `hidden` and not found; by what they are doing |

## Eleventh draft, 2026-12-21

**Agent review of the whole plan**, by a reviewer new to it, asked for by the owner and carried on over several rounds. Verdict: **steps 1, 2 and 5
satisfied; steps 3 and 4 not, narrowly**. It read only. Each finding was looked up in the code and stands; one was answered otherwise than it proposed.

| Finding | Twelfth draft |
|---|---|
| F1. Every fight opens in text and gets its squares at the end of its first turn, so a foe may already have begun something locked by name. Nothing said what becomes of it, nor of locked squares when the map is left | Said for each case in section 7. **Different** when the map is left: the squares catch nobody, since the hero's square is known only while there is a map. The reviewer agreed |
| F2. The hero's uses in a fight or a day, and several new fields, were kept nowhere, and `normalized_tree` drops a key it doesn't know | Uses are defined in section 3 and kept with the hero's abilities. Section 12 has every field in its step's row, and one written too early is refused by name |
| F3. The warning by a ward needs wards, which come with step 5 | Said |
| F4. One watch may keep several towns by a row each, so a law known, licensed or decided by the group would leak from one to the next | By the row's place and the source, never by the group |
| F5. Going beyond the pool was for worlds that say so, with nowhere to say it | `beyond_pool` on a source's row |
| F6. Cover in an area, and which areas count as ranged | Both said in section 4 |
| Found while answering: a power's own range is dropped by the tree, so none could have been written | `range` is a field of step 1 |
| Found while answering: a quick foe could begin a power before the hero had any turn to answer it | Nothing is prepared before the hero's first turn in a fight |

## Twelfth draft, 2026-12-21

**Agent review** by the same reviewer. Verdict: **steps 1, 2, 4 and 5 satisfied; step 3 not, narrowly**, for F7 alone. It read only. All five were
looked up in the code, stand, and were taken.

| Finding | Thirteenth draft |
|---|---|
| F7. A power that comes to nothing as the squares are given had no defined end: whether it is paid for, whether it rests, what the foe does next. It would be common, since the map puts foes far off | **Taken back**: as if never begun. Still rested, nothing paid, nothing told. One rule for an area that can't hold the hero, a power for one out of range or sight, and a foe that found no square. Squares lost with the map: nothing paid, and the rest begins then |
| F8. "By hand, as today" isn't a number of squares today: 1 and 2 mean the weapon's own reach | A power's range is in squares, whatever is in hand. A range on a power that a weapon carries is refused |
| F9. The fight words its lines before the map stage, so the player would read of a power that had just changed | What is being prepared is worded after the map stage |
| F10. Cover measured from a burst's middle does nothing on ordinary ground | The others caught have none |
| F11. What a writing and a teacher teach was in no storage row | `teaches_powers`, on an item and on a person. Not `teaches`, which NPC lives already reads for lessons in a trade |

## Thirteenth draft, 2026-12-21

**Agent review** of the changes by the same reviewer. Verdict: **all five steps satisfied**, with no further round needed. F7 to F11 are closed. It read
only; no fight was run. One minor finding was left, and it is taken into the thirteenth draft; nobody has read that wording since.

| Finding | Answer |
|---|---|
| F12. After squares are lost with the map, "an ordinary turn" could mean row 6 or the whole table, and nothing said whether the player is told | The foe's next turn goes by the table, and one line says that what it was gathering has come to nothing |
| Noted, not a finding: a foe that shoots never walks, so with a power of the usual 6 squares it may begin none until the hero comes nearer | No rule changed. An author gives such a foe a longer range; section 14's runs would show it |

Not checked by it: how often a power is taken back in the shipped places; and how an item or a person of a world bundle carries `teaches_powers` into a
campaign, which step 4 must see to.

## The code, 2026-12-22

**Agent review, round 1**, of the whole branch (`rpg-powers`, 414d59c7aa to 281a9d5139) by two reviewers. The one on everything outside a fight was
satisfied (two minor findings); the one on fights wasn't (four major, one minor). All seven are fixed.

| Finding | Answer |
|---|---|
| Major. A foe's power with no condition written on it had no strength, so what its strong hit left was always 1 | Every power of a foe has its strength, its own or its level's |
| Major. A foe's strong shock didn't break what the hero holds | It ends it, with its own line (`EndedBy` "shock") |
| Major. On the map a pinned foe that had just lost a turn ended the pin and then stood still: two turns lost running | Its walk is worked out when it is owed a turn |
| Major. Once the turn's one striking power was used, the plain power was no longer offered, though it was allowed | The offers leave a plain power out of that count, as the rule does |
| Minor. A companion's power aimed at a companion or the hero was told as "the Bram" and "the You" | One rule names a fighter everywhere (`exchange_lines.fighter_name`) |
| Minor. Seeking a thing looked only at its first seller, never at a stall or a companion's pack | Every seller, a stall where it stands, and the companions' packs |
| Minor. A world couldn't write its powers as `mundane`, though section 9's table says so | It may |

**Agent review, round 2**, of the fixes and of what round 1 hadn't reached, by the same two reviewers. Verdict: **both satisfied**, with nothing
blocking or major. The fights reviewer played fights saved by the code before this branch, in both the old and the new code: 60 of 60 came out the
same, roll for roll. With old-style stuns and weaknesses added, 86 of 90 did, and the other four differ as intended (a companion already down no longer
logs a lost turn). The world reviewer found no secret in any prompt or view. The six minor findings are fixed; nobody has read those fixes since.

| Finding | Answer |
|---|---|
| Minor. A seeking for a thing stopped at the first one it found, so one that was hidden or too far hid another close by | It goes by the first that can be told, one in the hero's region before any beyond it |
| Minor. Vesper's field deck has no price of its own, and the first stall sold it for 1 copper | A thing without a price costs what such a thing is worth (`gear_items.value_of`) |
| Minor. Some tier 2 powers are taught in no place of the starting region when the hero begins at another opening (Aurelia's ruins; Vesper's docks and club) | The rule is for the world's own opening; from the others open roads lead to one. Section 9 now says so |
| Minor. The Forge's model was told a `gear` power has to be found first | It isn't told so |
| Minor. Two teachers weren't marked as having powers: Liora Fen and Brother Static | They are |
| Minor. No test held a companion's sums in a fight: to hit, the dice, the half at the side of an area, the guard | Three tests do |

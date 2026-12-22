# Disease and medicine: the review record

What each review of [disease-and-medicine.md](disease-and-medicine.md) found and what was done about it, moved out of
the plan with its fourth draft (2026-12-21). The plan alone says what is to be built. Section numbers, line numbers
and figures below are those of the draft each round read, and several answers here were replaced by a later round.

## First to third drafts, 2026-12-17

**Forwarded review 1 (2026-12-17)**: "good direction, not ready to build". Every finding taken, three of them in a
different form, after checking the code:

| Review point | Second draft |
|---|---|
| 1.1 Grave chance used for two things | Two figures: turns grave, dies in grave; grave days rolled (section 3, Q-489) |
| 1.2 Course transitions undefined; stacking | The whole course rolled when caught, grave replacing sick days, care clearing it, treatment's fixed shortening; no stacking, one spreading illness (Q-505 to Q-507) |
| 1.3 Flux an unacknowledged special case; 1–2 days vs one | An explicit adapter table; a day, as the code has it; never an outbreak, `enteric` the water kit |
| 1.4 Wounds have no lifecycle | Confirmed: a wound row has no time or id. New wounds get both; one infection roll at twelve hours (Q-492) |
| 1.5 Quarantine vs foot travel | The world obeys it; the hero can break it, an offence where decreed, and still carries (Q-499) |
| 2.1 Injury selection | One per actor per event, from the cause's eligible set (Q-508) |
| 2.2 Setting outcomes | Four states. **Different**: the crooked limb comes from mending unset or badly set, not only from a failed setting, so leaving it alone is never safer than trying (Q-511) |
| 2.3 Hands and travel modes | No hand tracked; walking only slowed (Q-509) |
| 2.4 Stacking and scars | Kinds coexist, never the same twice; scars from infection only |
| 3.1 Three meanings of medicine | Check kind, trade group and remedies kept apart; plain remedy 1 day, its own 2 |
| 3.2 The kit's hybrid | **Different**: the existing `healer_kit` tool, a +2 with no charges |
| 3.3 Treatment limits | Each injury's mending stated; concussion time only; `dress` prevents, never cures |
| 3.4 Healers by words | A stored capability (now the `heals` flag), words used when people are made and, for people made earlier, by one fallback reading |
| 3.5 Deed and fee | Deed on success that changes something; fee for the attempt, in one turn |
| 3.6 Treatment time; readers changing state | The act's minutes through the world tick; readers never write (principle 4) |
| 4.1, 4.2 Share, cap, deaths | Target share and daily cap; a death budget; elders only (Q-500, Q-512) |
| 4.3 Severity to economy | A table, severity 3 today's plague |
| 4.4 Seasonal chance | By size, season, setting, one a region (Q-513) |
| 4.5, 7.1 Off and the migration | (Superseded in part by round 2: the version is now step 3's.) **Different**: no conversion at all. An upgraded campaign starts Off, so its plague stays a market event; the version moves to step 4 and only adds an empty section |
| 5.1 to 5.5 Kind from source, uniqueness, one hop, protection, word | Sections 7 and 13; remedies cure, wards protect |
| 6.1 The living world's deaths | `PersonDied` stays the living world's; its age doubling stops where an outbreak exists; the joint gate |
| 6.2 Politics owning health | Confirmed wrong in the first draft (section 10) |
| 6.3 Minors on every path | In the reducer (Q-490) |
| 6.4 `wasting` | Left out (Q-512) |
| 6.5 Tuning bounds | Section 13 |
| 7.3 Joint gate | Section 14 |
| 9 New questions | Q-505 to Q-513, renumbered by what they settle |
| 10 Days not turns; more measures | Section 12 |

**The first draft against `main`**: what the citation check found, beyond the review:

| First draft | The code |
|---|---|
| Outbreaks run "in politics' day scheduler (`rules/politics/day.py`)" | The scheduler is `session/turn/world_tick.py`; politics' close is one of the systems it folds |
| Companions die of illness "in Hardcore only" | Whether companions die is the `companion_deaths` setting (Q-183), which Hardcore locks on; reused |
| A broken arm's "that hand's weapon", "−2 sneak, climb" | A condition's penalty counts against every roll; roll-kind penalties are new work (Q-509) |
| `burn` from fire in combat | No fire damage exists; burns left out (Q-510) |
| A "medical kit" tool | `healer_kit` exists, unused (`gear.py:92`) |

**Forwarded review 2 (2026-12-17)**: "major improvement, not quite ready to build". Every point taken; the reviewer's
proposed numbers Q-514 to Q-525 became Q-527 to Q-539, since belief-and-culture.md had taken Q-514 to Q-526. Two in
a different form after checking the code:

| Review point | Third draft |
|---|---|
| 1.1 Daily death chance not a total | Calibrated over the rolled grave days, after a 40% hold (Q-528, Q-539) |
| 1.2 Treatment versus elapsed time | **Confirmed from the code**: an act commits before the world tick runs over its minutes (`world_tick.py`, the turn's step 6), so the rule is the pipeline's own; minute order inside the segment, a fixed tie order (principle 8, Q-527) |
| 1.3 Protected adults; course made invalid | Grave cleared when the course is made and when protection begins; every illness death refused (Q-529) |
| 1.4 Injury roll not idempotent | **Different**: no stored record needed. A fight's chance is resolved once at its end from the union of its causes; a fall's key is its own check (Q-534) |
| 1.5, 1.9 Outbreak phases; case curve | The phase table; a rise growing to the peak, a seeded count (Q-530) |
| 1.6, 1.7 Region pressure; start ordering | (Superseded by round 2: after the market day.) Health reads `events.fitting` before the market day; one settlement drawn; none and no event at a bound (Q-532) |
| 1.8 Season order bias | Every settlement rolls; one success a region drawn |
| 1.10, 1.12 Exposure per actor; calculation order | `exposed` per actor on the outbreak; six fixed steps in thousandths (Q-531) |
| 1.11 Quarantine and the hero | The carrier table; the hero breaking it carries on (Q-533) |
| 2.1 to 2.4 Two-handed, crooked leg, party pace, scars | Attack terms for two hands; crooked limbs by limb; slowest travelling member; `scarred` (Q-538) |
| 3.1 to 3.5 Supplies, capability, clergy, `healed`, examine | Offers' stock (Q-535; since round 1 a daily allowance); recomputed on role change; temples ordinary healers; `healed` never also `helped`; a failed examine changes nothing |
| 4.1, 4.2, 4.4 Death order, case keys, bounds | Seeded death order, budget fixed from a basis; per-person case keys; the section's bound table |
| 4.3 Who holds whose illness | Stated in section 10 |
| 4.5, 4.6, 9 Upgrade test; minute order; replay | The upgrade compatibility and health replay gates |
| 5 Sickness Off | Off's table: examine and dress kept, every new mechanic off (Q-536) |
| 6 Balance | 200 seeded runs, by severity, healers apart |
| 8 Small corrections | Bite once per actor a fight; dressing an infected wound; ability healing as a dose; the living world's doubling (Q-537) |
| 9 Step completion | The step table; the joint gate in step 4 |

**Agent review round 1 (2026-12-17)**, run on the second draft while forwarded review 2 was being taken, then taken
into the third: NOT SATISFIED, twelve blocking findings and 21 minor ones. Each checked against the code and taken;
where review 2 had already answered one (the death split, exposure's rounding, one injury per fight, scars' record,
outbreak phases), its answer stands and only what remained was added:

| Finding | Third draft |
|---|---|
| The reducer cannot read `direction.protected()`, which includes companions | Protected for health: minors for all, `protected()` and Q-453 for the world's people only; the reducer enforces minors (principle 6, section 10, Q-490, Q-529) |
| A pressure's plague is regional; its chance; the game master's path | The economy's own roll and key; `fold_event` handing a plague to health; one settlement drawn (section 7) |
| `closes_borders` closes nothing in a settlement; no issue or proposal | Quarantine as the curfew: `sickness` issue, `quarantine` proposal, `quarantine_at` (Q-499) |
| `service_kinds` come from wares; people made earlier | A `heals` flag on the person, the maker's rule read for older rows (Q-495); supplies a daily allowance, since a healer may have no provider row for offers (Q-535) |
| Belief puts healing on an affiliated provider | Kept; "share a creed" and creeds' judgements only where belief is built |
| Illness effects had no reader; `elapse` writes; companions have no attributes | The four readers named; no maximum changed (cough now fatigue); companions feel penalties, healing, waiting and death |
| The tick runs after the act: where was the hero? | `hero_at`; exposure only for days spent there; the hero's arrival found by it |
| Caravans are the economy's; no cursor | `caravans_through`; departures from a sick origin; homecomings excluded; health's day after the market day |
| People's immunity had nowhere to live | People's `immune` rows, kept until they lapse |
| Sickness turned Off mid-campaign | Principle 7 (Q-542) |
| Concussion's mending | 7 days, 3 with a first-night rest, through health's function called by the rest |
| Fight-end double write | Health's rows appended to the fight's own conditions record |
| Minor: citations, walking pace, `MOST_K`, budget floor, basis of 0, cost band, calling, `clear_status`, remedies' owner, `known`, busy count, companions' two hands, living world built, `carried`, six seasons, stacking plagues, which fights, death in the tick, strangers' wounds | Each taken in its section (Q-543 for the cost band) |

**Agent review round 2 (2026-12-17)**: NOT SATISFIED, five blocking findings and 18 minor ones, all taken. It also
found the living world merged into `main` (version 55), so that dependency is met:

| Finding | Third draft |
|---|---|
| Step 3's `served` needed the section only step 4 made | The section, version and upgrade move to step 3 |
| Health's day before or after the market day | After, everywhere; the event begins the next day (Q-532 restated) |
| The world's people's death chance had no formula | × severity ÷ 3 before the hold; turns-grave unscaled |
| A carrier's course named no source | Courses carry an id and their `outbreak` |
| Writes with no change; `PersonDied` writes nothing of health's; a day processed twice | `PersonCourseChanged`, `HealthNoted`, `HealthDayKept`; `last_day` per outbreak |
| Minor: citations; reducer check narrowed to courses; the readers' whole list (no `factors`; upkeep's healing and needs; the minute in `condition_terms`; companions' fatigue; rounding); `heals` throughout; the affiliation and fee account on the person; `brought_sickness`; stale review rows; one pressure outbreak a region; spread capped at four; the season pick's day; the game master's weekly limit; the golden a new game at Normal; abed refused in planning; joining and leaving the party; people's death roll day, order after family's day, never with the hero; `d` after the clamp; step 1 on fixtures; the success bands; no injury for the dead; one write per actor per minute | Each taken in its section |

**Agent review round 3 (2026-12-17)**: NOT SATISFIED, three blocking findings and 23 minor ones, all taken:

| Finding | Third draft |
|---|---|
| Nothing made bandages, splints or remedies: stalls sell market goods, crafting needs known definitions, no bundle has them | (Superseded by round 4: not trade goods, stall offers as tank fuel.) Health derives the definitions in the `medicine` group; every medicine stall sells them; crafting aims at one (section 5, Q-496) |
| Abed refused eating and drinking, so thirst could kill a grave hero | Only moving and exerting mechanics refused, through an `abed` input beside `fighting` (section 8) |
| No change carried a course on joining or leaving | The reducer moves `illness` and `immune` rows on `companion_joined` and `companion_left`, every path (section 3) |
| Minor: members' needs reader; potions and illness; waiting members under Off; `carrying.daily`; paths; `DEATH_CHANGES`; the game master's weekly limit; start order at bounds; outbreak and event days; word precedence; exposure's caught minute, `hero_at` held through the turn, companions' Constitution; people-rows bound and the dead's rows; the 40% wording; the region band; who treats; a companion's wait; step boundaries; registration; question numbers; stale review rows; doctors; doubling and rounding; a mount past a quarantine | Each taken in its section; no new question numbers (Q-552 is the next free) |

**Agent review round 4 (2026-12-17)**: NOT SATISFIED, two blocking findings and 16 minor ones, all taken. It found
round 3's reducer fix (moving courses on joining and leaving) correct against every writer:

| Finding | Third draft |
|---|---|
| Supplies as `medicine`-group goods: no maker, demand split, crafting eats them, upgraded stalls empty | (Round 5: their own used-up gear kinds, not a `supply` kind.) Not trade goods: a `supply` kind and stall offers with their own stock, as tank fuel; step 3's upgrade adds them (section 5) |
| Map travel never calls `plan_action` | `_map_travel_turn` refuses an abed hero beside `held`; the list is of families and reasons (section 8) |
| Minor: a companion's rest healing; the `CompanionLeft` writers and the family upgrade; step 3 stores moved rows, step 4 runs them; joining at `grave`; the game master's outbreak at fold; pressures over a catch-up; exposure in the wane; Off and regional plagues; one course field list; the death column's name; Off after mid-campaign; the pressure band; `MOST_K`, `members_lived` and provider citations; a bite's caught minute | Each taken in its section |

**Agent review round 5 (2026-12-17)**: NOT SATISFIED, two blocking findings and eleven minor ones, all taken. It
found round 4's supplies fix right against the economy but for the definitions' kind:

| Finding | Third draft |
|---|---|
| An exposure's caught minute depended on how the day was cut into turns | Caught at 00:00 of the exposure day (section 7) |
| The death roll for the last grave day could fall away; a one-day grave stage never rolled | (Round 6: at the end of each whole grave day.) One roll at each midnight in `(grave, recovers]`, whatever the stage reads then; people eligible by the grave day closed (sections 3, 7, 8) |
| Minor: the supplies' gear kinds, prices and replacing by `offer_key`; abed refused in `resolve_turn` for ability turns; a grave companion not brought back; `PersonFinished` in the bookkeeping; a flux remedy with no definition; stale "derived definitions"; `exposed`'s bound; the cursors' start and Off; one carrier roll per arrival; `dress`'s band; three citations | Each taken in its section |

**Agent review round 6 (2026-12-17)**: NOT SATISFIED, two blocking findings and twelve minor ones, all taken. It
checked round 5's code fixes and found them right (abed beside `cells.held`, map travel, `come_back` the only writer
of `CompanionReturned`, the supplies' gear kinds, replacing by `offer_key`, the one conditions write at a fight's
end):

| Finding | Third draft |
|---|---|
| Which segment makes a day's exposure was unpinned, so the midnight's turn-over could fall before or after it | Day d's exposure in the first segment inside day d; a turn ending at 00:00 d does not reach it (section 7) |
| A death roll could fall minutes after the grave stage began, before any warning | The hero's and companions' rolls at the end of each whole grave day; world people's at calendar midnights (section 3) |
| Minor: the replay gate's scope; whole-day tuning; the phase judged on the day closed; abed only out of a fight; a companion's stay after a fight; two outbreaks' exposures; `examine`'s band; Off and the age doubling; readers given a minute; the game master's `begins`; a stale row; citations | Each taken in its section |

**Agent review round 7 (2026-12-17)**: NOT SATISFIED, one blocking finding and ten minor ones, all taken. It
confirmed round 6's two fixes against `world_tick.py:210-246` (exposure the same however a day is cut; `d` days give
`d` rolls with a warning first) and spot-checked about fifty citations:

| Finding | Third draft |
|---|---|
| A clamped shortening left grave days off midnight, so a person joining could miss a roll and a member leaving could be rolled twice | A course caught at 00:00 clamps to midnights; off-midnight courses never roll after leaving; `death_rolled_on` the last k rolled, a guard for both rollers (sections 3, 5, 10) |
| Minor: the first segment of the turn; nursing's grave day everywhere; `nursed_on` and once a day pinned; 00:00 not "first minute"; `death_k` as stored; rolls not after `recovers`; the game master's event a day later; Off and Q-537's text; deaths rare, reported and a fixture seed; two citations | Each taken in its section |

**Agent review round 8 (2026-12-17)**: **SATISFIED**, no blocking findings and six minor ones, all taken. It
confirmed round 7's fixes with timelines (a world person dosed then joining mid-grave, a companion dismissed
mid-day and leaving unpaid at the turn-over, the hero's infection, a bite course leaving, Off mid-course), that every
field written has a change, and about twenty citations:

| Finding | Third draft |
|---|---|
| A midnight course's last grave day still rolls after nursing; a dose the clamp makes useless | Said so; such a dose refused, never charged (sections 3, 5) |
| 00:00 was a boundary in two directions | A nursing counts for grave day `death_rolled_on + 1`; a minute's day is `(m − 1) // 1440` (section 3) |
| Whole-day stages assumed | Stated (section 3) |
| Which people an outbreak rolls | Those whose course names it, the guard read from the step's working rows (section 7) |
| The row move on leaving could sit in `_leave_party`, which a death also calls | `CompanionLeft` only; `companion_died` gains no `health` (section 3) |
| Dismissing a grave companion cancels the risk | A new owner question, Q-552, recommending refusal (sections 8, 15) |

## Third draft, reviewed 2026-12-21; taken in the fourth

Claude read the third draft against `main` at document version 67, twelve versions after the one it was checked
against, and simulated its outbreak rules (20,000 runs). Verdict: not ready to build. All of it is taken:

| Finding | Fourth draft |
|---|---|
| Cases ran out before the peak: a hamlet's or village's on the first day, a town's by day 3, 94% of a city's before the peak, so "a rise growing to a peak" never happened | Each case has its own seeded day over the rise and the peak; the daily cap goes (section 7, Q-530) |
| The hero was far likelier to fall ill than a resident: 46% to 79% over 15 days at severity 3, against 15% | Exposure follows how many are ill now; a whole outbreak's stay is about one to two times a resident's risk (section 7, Q-491, Q-531) |
| `hero_at` stored what the tick now knows | Removed: the world tick has the turn's minutes on the road (section 7) |
| Named deaths: a budget, an order, a roll and a joint gate for about 0.06 deaths a city outbreak | Left out of the first version; the living world's doubled deaths of age stand (Q-489, Q-512, Q-537) |
| The midnight clamp was a special case with its own exceptions | One rule: a stage never ends before the day of it under way does (section 3) |
| `dose` had no daily limit, and refusing a wrong or useless one told the player the diagnosis or the future | One a day of the illness; a wrong remedy is used up; refusals say only what the player already knows (section 5, Q-740) |
| A plain remedy at `waiting` brought the illness on sooner | It does nothing before the illness shows, and is refused (section 5) |
| An abed hero in the wild could not leave, and could die there of thirst | One journey stays open, to the nearest settlement, and water can be found (section 8, Q-739) |
| A stored `heals` flag had to be recomputed by every rule that changes a job, and four word lists now name healers | One derived reader; one shared list (section 6, Q-495) |
| The sick "stay home", but undertakings, meetings, lessons, courting and moving, all newer than the draft, would still use them | One reader, `laid_up`, asked by each (section 7, Q-741) |
| Chatter refuses any line about a sickness | A real outbreak, once told, is handed to it as known (section 9) |
| Treating in a fight was not settled, and action points now price every act there | None in a fight, `use_item` of supplies included (section 5, Q-742) |
| A hero down in a fight the party won took no injury | Treated as a companion down is (section 4) |
| `clear_status` is now Story only (Q-631) | One that names a status is carried out, and leaves that list (section 8, Q-504) |
| Seasons read by a function that has moved on; `district`, a real settlement size, missing; seasonal odds so low that most campaigns would meet no outbreak | `season_on`; a `district` row; odds about doubled; a sickness pressure in each shipped world (sections 7 and 13, Q-513) |
| A whole outbreak layer before anyone had played illness or injury | The owner plays steps 1 to 3 first (section 16, Q-738) |
| Time away could make a death roll with nobody playing | It stops short of the party's next roll (section 10, Q-743) |
| Stale line numbers, version 55, "where belief is built", the review record as a seventh of the file | Functions cited by name, version 67, belief taken as built, this file |

Two rules fell away with the named deaths: protected adults no longer need their grave stage cleared (no illness kills
the world's people, Q-529), and `death_rolled_on` is not stored (each grave day ends inside exactly one segment).

## Fourth draft, forwarded review 2026-12-21; taken in the fifth

"Strong design, not quite ready to build": approve the direction, make targeted corrections, widen nothing. The reviewer
read the plan alone, not the code or this file. Every point was checked against `main` at document version 67 and taken,
two of them in a different form:

| Review point | Fifth draft |
|---|---|
| 1.1 The last grave roll falls at `recovers`, where the reader already says `recovering` | Rolls are due from the stored minutes, whatever stage is read; a nursing in the last day halves the last one (section 3) |
| 1.2 Someone at `waiting` could begin an undertaking and fall sick in the middle | Nobody ill begins one or is asked into one; the rest of their life goes on (section 7, Q-741). **From the code**: the test can't sit in `never_picked`, which also decides who may hold an aspiration |
| 1.3 A healer's `dose` looks first, yet a hidden illness was "never chosen" | That rule is the hero's and companions' own care only; the look finds a hidden illness and the remedy ends it (section 6, Q-535, Q-740). **Different**: where no remedy is given, the fee is `examine`'s, neither nothing (a free diagnosis) nor the remedy's price |
| 1.4 Cases nobody could be found for had no end | Due through the peak, gone at `wanes`; the target is a maximum (section 7, Q-530) |
| 1.5 Dismissing a companion and asking again mended a broken arm | **Confirmed from the code**: a companion who joins is a fresh row. Wounds, injuries and marks move to the `health` section and back (section 3, Q-744). **Different**: rows move as they are and the day's step mends them, so the reducer works nothing out |
| 1.6 A death on age's roll recorded as `illness` | Always `age`; `illness` stays unused (section 7, Q-537) |
| 2.1 Quarantine closed one way for the world's people | Both ways; the hero may enter, warned that leaving is an offence (section 7, Q-499, Q-533). **From the code**: a caravan coming home reads no route, so it gains a wait of its own |
| 2.2 Two things called flux | `enteric` is "a gut sickness" by default (section 3) |
| 2.3 Chatter could speak only of the outbreak | Real sickness anyone there could see is given to it, by person, and the check asks who (section 9, Q-745) |
| Q-739 A grave companion on the open journey | They go along, never left behind unasked (section 8) |
| Q-740 A result could tell that a grave stage was averted | It says how the care went and what can be seen, no more (section 5) |
| Q-743 Which rolls time away stops for | Infection, exposure and death, and only those that can happen (section 10) |
| 6 Eight more gate tests | In steps 1, 3, 4 and 5 (section 14) |

Two gaps found while checking Q-739, both closed in section 8: a companion taken ill in a settlement had to wait where
they fell, and healers treat only who is present, so they could never be treated; and a settlement with no healer was as
much a trap for a grave hero as the wild. The reviewer agrees that outbreaks kill none of the world's people for now
(Q-489), and with Q-738 to Q-743; the questions stay the owner's.

## Fifth draft, agent review 2026-12-21: not satisfied; every point taken in the same draft

An independent agent read the draft against `main` at document version 67. It ran no tests or simulations. It found six
blocking points, two borderline ones and some smaller ones. Each was checked in the code again before the plan was
changed, and all held up:

| Finding | What the draft now says |
|---|---|
| **1** A made person's home is no place (`routines.whereabouts`), so "ill at home" put them nowhere, out of reach of a visit or a healer; and someone in the scene stays put unless their day turns | In bed at their home where it is a place, else where the world bases them; falling ill turns their day (section 7) |
| **2** A town's people join eight a turn (`population.SLICE`), beside its authored ones, so its basis was neither 0 nor whole when health read it | No new case between the first slice and the last; then the basis is counted again, once (section 7). A turn can't know that people will come, so until the first slice the outbreak runs on who is there |
| **3** "No case is ever made in the wane" contradicted the past cases given to a town peopled late | No case is ever **caught** on a day in the wane (section 7) |
| **4** Step 1 lets an abed hero go to a healer, but the reader of who is one came in step 3 | The reader is in step 1; laid-up healers count from step 4; joining already at `grave` from step 3 (sections 6, 8 and 16, Q-495) |
| **5** Chatter's check matches phrases and has no subject; it lets "Mara's ill" and any cure through | One real sickness a talk, with whose it is; the check learns plain words and names (section 9, Q-745). A pronoun can't be checked, and the draft says so |
| **6** Asking a partner to keep the home dismisses them as a companion, a way round Q-552 | Refused while they are at `grave` (section 8, Q-552) |
| **7** With a full party, `come_back` refuses, so the one open journey could not bring a waiting companion | The journey itself brings them, past the party's limit; they wait again on arrival (section 8) |
| **8** A healer's `dose` that found only a `recovering` or already dosed illness was both refused and charged for | Passed over; the healer looks for a hidden one, for `examine`'s fee (sections 5 and 6) |
| Smaller | `ends` keeps its 2 days after a shortening; exposure goes by where each member is, and a companion waiting elsewhere is warned of; a waiting companion's wound heals by the midnight; a companion downed in a lost fight counts as beaten; a concussion's rest is one begun before midnight; a season's kind and severity have their own keys; no sickness in a talk with a minor |

## Fifth draft, the agent's confirming pass 2026-12-21: not satisfied; taken in the sixth draft

The same agent read the amended fifth draft again. It ran no tests and did not open the journey code.

| Finding | What the sixth draft says |
|---|---|
| **1** (blocking) Someone who moved town keeps their old `location_id`, so illness would put them to bed in the town they left | In bed at their work in the new town, else its first place (section 7) |
| **2** (blocking) Words of a cure were refused only when no sickness was given, though no cure is ever given | Always refused (section 9) |
| Smaller | No exposure roll either while a town is being peopled, and one never completed counts as complete a day later; an "I" or "you" passes only if the sickness is that person's; a hero who isn't abed is offered the journey with the grave companion or without; an illness that can't take a remedy is passed over for the next that shows, then a hidden one |

## Fifth draft, a second reader 2026-12-21: direction approved, corrections asked for; taken in the sixth draft

The reader would keep the architecture and accept Q-738 to Q-745, and asked for one more focused review before building.
Its points were checked in the code before the plan was changed. It proposed Q-746 to Q-750, which stay the owner's.

| Point | What the sixth draft says |
|---|---|
| **1.1, 1.5** (blocking) The only healer works on while sick, but a laid-up healer gives no care | `laid_up` reads health, `off_work` reads work; healers, counters and whereabouts ask the second (section 7, Q-746). Where two share a job, neither is essential |
| **1.2** (blocking) A long act could hold both the start of a grave stage and a death roll, the warning coming after | No roll without 12 hours' warning; waits and journeys stop where the stage begins; what can't be stopped runs on with no unwarned roll (section 3, Q-747) |
| **1.3** A former companion's illness while away was not described | It runs on by its own minutes, with no death roll, one row throughout (section 3, Q-748) |
| **1.4** A healer's dose had no clear time, nor a choice among hidden illnesses | 15 or 20 minutes, one act and one fee; the earliest caught (section 6, Q-749) |
| **1.6** Nothing recorded a healer turning someone away | The refusal is committed on the healer's `served` row with who was there; chatter reads only that (sections 6 and 9, Q-750) |
| **1.7, 3.2** Sickness Off and plain remedies; Off and a standing quarantine | Both in the Off table; a decree holds to its outbreak's end, none is raised after (sections 7 and 11) |
| **2** A kept wound's midnight rest; kept injuries and party penalties | Said to be an approximation of a night's sleep; kept injuries slow no party (section 3) |
| **3.1** An unpaid companion at `grave` may leave | Kept; upkeep's warning says they are gravely ill, and the illness runs on without them being rolled (section 8) |
| **4** Twelve more tests | In steps 1, 3, 4 and 5 (section 14) |

## Sixth draft, focused agent review 2026-12-21: not satisfied on one wording point; all seven points taken

It read the sixth draft against the code of `17c7271041`, and ran no tests or simulations. It found no remaining
unwarned death, and the healer, reader and storage rules in agreement. It said the wording below settles its blocking
point and asked for no further round; it has not read the wording as written. The points were checked in the code first.

| Finding | What the sixth draft now says |
|---|---|
| **1** (blocking) A journey stopped by illness was to use `travel.Walked`'s `stopped`, which means a body going without: the player would be told of food, or refused the road beforehand and so told the future | A mark of its own; the questions before setting out are asked of the whole journey as if nothing stopped it; a later road is taken as far as the stop; the line is the illness's (sections 3 and 10) |
| **2** A turn without minutes has no segment to store the warning in | The turn's last step stores it, with minutes or without, and orders a grave companion to wait (sections 3, 8 and 10) |
| **3** The wait's existing stop rounds down, so it would end before the stage began | Rounded up, with its own line (section 3) |
| **4** The hero could not treat themselves in the cells | They can (section 5) |
| **5** The health replay crossed the start of a grave stage, where the warning depends on where turns end | Any other stage boundary (section 14) |
| **6** `served` was bounded to healers who treated | Those who turned the hero away too (section 10) |
| **7** Nothing kept when a town's last slice of people came | The population record keeps its minute (sections 7 and 10) |
| Noted, not asked for | Any other act long enough to hold a roll runs on under the same rule (section 3) |

## Sixth draft, a third reader 2026-12-21: architecture kept, a focused correction asked for; taken in the seventh draft

The reader would keep the design, approve Q-746 to Q-750 with refinements, and add no more mechanics before the first
steps are played. Those questions stay the owner's. It read the text as it stood just before the agent review above was
folded in. Its points were checked against the plan and the code of `17c7271041`. No agent has read the seventh draft.

| Point | What the seventh draft says |
|---|---|
| **1.1** (blocking) A former companion's illness and immunity were in section 3 but not in the state table or the changes | Three kinds of kept row, with their fields; `PersonCourseChanged` and `PersonRecovered` cover them. `HealthDayKept` still doesn't move an illness on, on purpose: its stage is read from its stored minutes, so only its end is written (sections 3 and 10) |
| **1.2** (blocking) A grave stage that began and passed inside an act that can't be stopped was never told of | Told at the act's end, with the stage now reached; a course that ended whole in the act too; rolls left out are never made up (section 3) |
| **1.3** An illness caught during the act wasn't seen by the stop asked for beforehand | Taken, by another way than the one proposed. The world tick can't stop the rest of a journey: it runs after the act's changes are applied, the hero already at the end. So the tick reports the stage, and the turn is played again up to it, once, with nothing saved from the first (section 10). This replaces `next_grave_at` for every case. A wound that festers on the road needs it from step 2, before any outbreak |
| **1.4** With rolls left out, the real chance of dying is below the stated one | The stated one is the most a stage can come to; no compensation; both reported in the balance run (sections 3 and 12, Q-528). Any act that can be stopped leaves every roll in |
| **1.5** A healer could treat another illness than the one asked for | Never. A known one that can't take a remedy is refused with no fee; one not known is looked for, and what was found is named, with nothing given (sections 5 and 6, Q-749) |
| **1.6** A remedy that had run out was told as sending the hero away | Two notes, `busy` and `out`, and none where no illness was found; the healer, the hero and the sufferer are always among those noted (sections 6, 9 and 10, Q-750) |
| **1.7** "Sick people everywhere" passed on one real illness | Words for many need the outbreak to be what was given; counts and trends are refused always (section 9) |
| **2** Five more scenarios, a replay across the start of a grave stage, two healers | In steps 1 to 4 and the health replay (section 14). In the replay the minute of the warning may differ with where turns end, and an act that can't be stopped leaves out the rolls it couldn't warn of: neither can be the same in every cutting |
| **4** One companion's illness played from end to end before outbreaks | The last gate of step 3 (sections 14 and 16) |

## Seventh draft, a fourth reader 2026-12-21: no redesign asked for, three rules to settle; taken in the eighth draft

The reader found the sixth draft's issues closed. The three points were checked in the plan and in the code of
`17c7271041` first, and all three hold.

| Point | What the eighth draft says |
|---|---|
| **1** A limb already set could be set again, and come out worse | `set` and `set_late` are final and another attempt is refused, by a healer too, before any fee. `set_badly` may be tried again; a failure then changes nothing, and mending always counts from the day the limb was taken (sections 4 and 5). A wound already dressed had the same gap, and is refused too |
| **2** A gravely ill hero could go to a healer, but only treating oneself was said to stay open | A `treat` for the hero is open whoever gives it, and so is asking a healer to treat a companion who is there; only the hero's own hands on somebody else are refused (section 8) |
| **3** A companion told to wait could be drawn as one of the town's cases | Nobody in the party is, waiting or not: exposure only, their illness on their own `conditions` (section 7) |
| Found while checking the third | The engine's list of residents counts every companion at their old home, even one travelling with the hero. So they are left out of the outbreak's head count and its `ill` as well, and a healer who left with the hero no longer keeps the one at home from being the town's only healer (section 7) |

## Eighth draft, an agent's review 2026-12-21: satisfied with points, nothing blocking; taken in the ninth draft

The owner accepted every recommendation the same day and asked for this review. The agent read the plan against the code
and simulated section 7's exposure table (every cell within about 3 points), the death chances and the season's figures;
it ran no tests. Each point was checked in the code before it was taken, and all seven hold. No agent has read the ninth
draft.

| Point | What the ninth draft says |
|---|---|
| **1** A wound could heal in a road's camp, or in a second sleep, before its twelfth-hour infection roll: the act commits before the segments run | The rest leaves the row closed, with its minute; the segment makes the roll if it was due before then and removes the row (section 4) |
| **2** The warning could be stored as told without ever being on the screen: on a narrated turn the turn's lines reach only the model | Fixed text, word for word, on every kind of turn, and `told` written only together with it; refused turns and time away tell too (sections 3 and 10) |
| **3** `run_planned_turn` can't resolve an act again: it is handed a finished resolution, and travel from the map has a path of its own | A caller whose act can be stopped hands it `resolve(stop_at)`; without it nothing is replayed. The illness mark is carried up to the journey's result (section 10) |
| **4** The one list of healer words lost `ripperdoc`, and beginnings of words would take a medicine seller for a healer | Added; `medic` and `nurse` are whole words (section 6) |
| **5** The 12 hours were measured to the act's end in one place and the turn's in another, which a fight on arrival moves | To the act's own end, everywhere (sections 3 and 10) |
| **6** In the cells the hero has no supplies: everything carried is in the evidence chest | Examining and nursing themselves only (section 5) |
| **7** Ticks the player asks for have no limit today | Said, and kept (section 10) |
| Noted: people living outside any settlement; a settlement with no medicine stall | They count toward the nearest settlement; its healer has bandages and splints but no remedies (sections 6 and 7) |

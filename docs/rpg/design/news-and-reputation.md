# News and reputation: how word travels, and what the world has heard of the hero

Status: **tenth draft, 2026-12-17; forwarded reviews 1 and 2 taken; agent-reviewed against `main`'s code in 10
rounds, the third, fourth and tenth SATISFIED (the fifth to the ninth, after politics, war and travel modes merged,
every finding taken). Build steps 1 to 6 built 2026-12-17 on branch `rpg-word`, merged to main the same day (document version 53). Q-408 to Q-430
decided 2026-12-17: the owner accepted every recommendation, Q-418 changed to "build now"; see "As built" (section 20).** The owner
raised it on 2026-12-11: "ive been thinking about news and rumor system. how news/rumors/reputation spreads", and
asked for this note after a first sketch in conversation.

It covers:

- **word:** one record for something that happened and is talked about, whoever did it;
- **transmissions:** each occasion on which word enters circulation somewhere, with where it goes and on which day
  it arrives, decided once;
- **hearing:** what the people of a place know, and how the hero hears it, with its age;
- **telling changes it:** how a story blurs as it travels, while its truth is kept;
- **reputation:** what each place has heard of the hero, read from the word that has reached it;
- **the hero's hand in it:** claiming, boasting, denying, lying and carrying word, and silence bought through
  crime's own rules.

**The heart of it is one way for word to travel.** Crime, family, politics, brokers and goals' beats each need word
to move from one town to another. Today each does it its own way, or not at all. This note gives them one rule to
call, and gives the hero's deeds a way to be heard of where the hero has never been. Two paths stay their owners' in
this version: the economy's price news, which caravans carry (world-economy.md, 17), and a ruler's own messengers
(politics.md, step 9).

Every number is a first value for the playthrough suite to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-11):** word records, travel fixed at the event, telling by distance, reputation as a
  reading, the hero's tales, the world's word; its questions were numbered Q-403 to Q-422.
- **Renumbered (2026-12-11).** The family plan took Q-403 to Q-407, so this note's questions are Q-408 to Q-430.
  The family plan has since taken Q-431; this draft adds no new number.
- **Forwarded review round 1 (2026-12-11): "strong architectural direction; advance to another draft rather than
  rethink it".** The second draft took it: a word is an event and a transmission an occasion of telling; travel
  over open routes, none without a path; canonical events; lies counted until exposed; facts by the telling's band;
  hearing the best telling; the example's numbers; hush by the clock.
- **Agent review round 1, against `main`'s code (2026-12-11): not satisfied, 8 high and 7 normal findings.** Every
  finding was checked on `main` and holds. This draft takes each:

| Finding | Where it is answered |
|---|---|
| **High:** "one maker reading committed changes" can't see sources made in a tick, the game master's fold, or a beat heard in its own step; the brokers' floor talk was missing | one module, `rules/word/records.py`, with helpers that every source calls where it calls `spread` today, and hears through as today; the word's consequence step makes only the hero's deeds; its tick makes what is due by day (sections 3, 13); the brokers' floor talk listed (sections 0, 10) |
| **High:** a fight doesn't kill on `main`; wayside strangers are gone before memory; a deed on a road has no settlement | a fight won is `defeated`, and `killed` waits for a death change with a killer; witnesses read before `settle_wayside`, from who was present, wayside strangers included; a deed away from a settlement released at the nearest one, the days later its witnesses would get there (section 3); Q-410 revised |
| **High:** the example's arithmetic contradicts the rules | the example rebuilt from the rules (sections 1, 7), its numbers in the gates |
| **High:** "the same test the caravans use" is false | one graph (the world's places and routes) and one predicate: `travel_graph.road_open` (flags, season) and the route's `status`; creature danger doesn't stop talk (section 4); Q-412 revised |
| **High:** crime already owns keeping witnesses quiet (`quiet`, `hush`, `HushSettled`) | silence is crime's: an offence's word is held until crime's noticers have decided, and struck only when none will report; no second hush (section 9); Q-422 revised |
| **High:** a denial is exposed the moment it is told | a denial is its own transmission, exposed only by a later telling of the word it denies (sections 7, 9) |
| **High:** dropping old word un-exposes lies | word a lie contradicts, word the hero heard and word about the hero are kept (section 13); Q-425 revised |
| **High:** force moves have no place, show on the story card at once, and would stall quests | force moves keep today's pacing, released at the hero's settlement and known at once, and then travel outward like any word (section 10); Q-423 revised |
| **Normal:** crime's notice: `goods.known_at`, the case's place, places outside settlements, later settlements, the upgrade | the notice stored per case from its place when the case becomes known, read by `open_offences` and `goods.known_at`, a later settlement reading the messengers' days; existing cases keep today's figures at the upgrade (section 4) |
| **Normal:** family's news needs a fallback without a path | `arrival_days(…, messengers=True)` for the law and for family (section 4); Q-430 revised |
| **Normal:** the true actor and public naming were mixed | `actor` is the truth, always; naming is on transmissions; a word never changes after it is made, and `WordNamed` is gone (sections 3, 4) |
| **Normal:** made-up deeds were unbounded | a closed act, an existing subject, a weight by code; exposure where the subject's home hears it (sections 7, 9); Q-419, Q-428 revised |
| **Normal:** `knows_hero_name` read true by fame breaks Q-128 | a separate reader, `recognizes`, apart from the names list (section 7); Q-416 revised |
| **Normal:** section 13 incomplete | crime's notice key and change, `WordHeard`'s journal write, `FactLearned` listed (section 13) |
| **Normal:** fame's weight and band from different transmissions; divisors | both from one transmission, the settlement's best; bands and reach from the days after any divisor (sections 4, 5, 7) |
| **Minor:** politics' renown, a gift's key, `spared` | politics' renown kept its own tally (sections 0, 7); keys deduplicated by the maker; `spared` from `YieldedSettled` (section 3) |
- **Agent review round 2, against `main` (2026-12-11): not satisfied, 4 high and 3 normal findings; 13 of round 1's
  15 resolved.** Each was checked on `main` and holds, and each is taken:

| Finding | Where it is answered |
|---|---|
| **High:** a deed step first in `turn_consequences` can't see the deeds later steps make (a quest done, a foe let go, a promise settled) | who was present is read before the steps; the deed step runs last, after `broker_outcomes`; a quest's witness is its giver (section 3); Q-410 revised |
| **High:** a denial spreads the deed it denies | a denial reaches only where the word already has, is never a best telling, and only halves the count (sections 4, 7, 9) |
| **High:** crime's noticers don't work as described: every decision is made at the act, the victim of an open attack decides nothing | word asks crime one predicate, `report_due`; held only while a hush or an `ask_back` is open; no victim special case; an offence with no noticers makes no word until found (section 9); Q-422 revised |
| **High:** a struck or unseen offence found later collides on its key; an unseen death made two words | crime's discovery adds a `found` transmission to the existing word; a killing's discovery uses `death:<person>`; an unseen death is word only when found (sections 3, 4, 9) |
| **Normal:** the word tick can't see the law tick's changes in the same turn | it is given them as `pending`, as `discover` is (section 13) |
| **Normal:** `road_open` edges from `travel_graph_for_state` merge parallel routes and drop `status` | one `TravelEdge` per `world_model.routes` row, with its `closed_in` and flags, `status` from the same row (section 4) |
| **Normal:** crime's notice needs a base day per reader | stored as relative days; `open_offences` adds the identification's day, `goods.known_at` the `known_day` (section 4); Q-409 revised |
| **Minor:** a force move away from a settlement; the watchman would arrest | the nearest settlement by open path (section 10); a porter in section 1 |
- **Agent review round 3, against `main` (2026-12-11): SATISFIED.** Every round-2 finding resolved, no leftover text
  from earlier drafts. Its three normal and two minor findings are taken: `report_due` stated as a new public crime
  function replacing the restitution rule's private test, reading a paid hush, the owner and an identification at the
  act (section 9); a body no law recorded found by the word's tick (section 3); an `ask_back` met after the hold
  accepted as word already out (section 9); a struck killing, which can't happen under a law, replaced in the gates by
  an unseen one found; who was present read at the resolution's minute (section 3).
- **Forwarded review round 2, of the third draft (2026-12-12): "architecture approved; keep this draft as the
  baseline; make six corrections before implementation".** Every finding is taken in this fourth draft:

| Finding | Where it is answered |
|---|---|
| **Critical:** the best transmission decides naming, so a later named claim can lose to an earlier unnamed telling; the hero's heard record the same | a settlement's telling has a detail (its best transmission) and a naming (any transmission naming the actor at a band that keeps names); the hero's heard record keeps `named`, and a name is a better telling (sections 5, 6); Q-413, Q-424 revised |
| **Critical:** lies are exposed settlement by settlement, but stored for one | `exposed: {lie: {settlement: day}}`; one `lied` word per lie, with a transmission from each place that exposed it on its own evidence (sections 7, 13); Q-428 revised |
| **Important:** exposure must not use truth the world doesn't have | a false claim is exposed where its deed happened only if its witnesses saw the actor; a made-up deed at its subject's home only where the world's state contradicts it (section 7); Q-428 revised |
| **Travel:** 0 days within a settlement vs at least 1; a settlement of several places; a means of word's coverage | 0 within, at least 1 elsewhere, the divisor on positive days only; the least over a settlement's places; a means has a divisor and a coverage, world-wide or a network (sections 4, 12); Q-412 revised |
| **Upgrade:** a rumour held at several settlements has several origins | one day-0 transmission per settlement that held a copy (section 15) |
| **Exploit:** repeated lies and stacked boasts and criers | one word per story (`claim:<word>`, `tale:<act>:<subject>`), a repeat refused where it has arrived; boasts and criers once per word and settlement, never more than 1 over the release, nor above 5 (sections 3, 4, 9); Q-419, Q-421 revised |
| **Example:** the Millbrook witnesses must know the hero's name; the wolves must be a fight | the hero gives their name; the wolves are a fight won (section 1) |
| **`told_at` vs shared knowledge** | `told_at` sets where word starts and where the hero hears it by being there; arrival is settlement-wide (section 10); Q-424 revised |
| **Keys must name occurrences** | a source that can recur keys by its day (section 3); Q-410 revised |
| **Reputation only from the hero's own deeds** | words whose `actor` is the hero, never only its subject (section 7); Q-414 revised |
| **Fading with several transmissions** | from the current telling's arrival, restarted only by a better telling (section 7); Q-415 revised |
| **Witnesses counted once** | a set of ids, each person once (section 3) |
- **Agent review round 4, of the fourth draft against `main` (2026-12-12): SATISFIED, no high findings; 10 normal
  and 6 minor, each checked on `main` or in the draft and taken in this fifth draft:**

| Finding | Where it is answered |
|---|---|
| **Normal:** reputation reads words whose `actor` is the hero, but a lie's true actor isn't the hero, so a believed lie would never count | a lie's `actor` is the hero, who it says did it; its falsehood is kept by `true: false` and `contradicts` (sections 3, 7) |
| **Normal:** a failed check released the `lied` word without an exposure, and a failed lie could be retried | a failed check is an exposure on the settlement's own evidence, stored; a lie is refused where it is exposed (sections 7, 9) |
| **Normal:** a denial had no key of its own, and denying the hero's own lie collided with the lie's | only a true word can be denied; a denial's `lied` word is `lie:deny:<word>`, its exposures under `deny:<word>` (sections 3, 9, 13) |
| **Normal:** with naming from any transmission, a denial could spread the hero's name | `named` stated for each kind; a denial never names (section 4) |
| **Normal:** two clock rules for fading once detail and naming were apart | from the later of the current band's and the name's first arrival; added weight never restarts it (section 7); Q-415 |
| **Normal:** "the world's state contradicts it" named state `main` doesn't keep (a person "free", memories as proof) | a person subject alive; a boss by the bestiary's `beaten` count, a region master by `ecology.master_beaten`; memories aren't evidence (section 7); Q-428 |
| **Normal:** a made-up deed that is in fact true | refused as a tale where the world's record shows it, and told as it happened: a carry, a claim, or a true word of the hero's for a deed only the party saw (sections 3, 9) |
| **Normal:** the `lied` word reached 2 days while the wyrm tale reached 10 | a `lied` word takes the weight of the lie it exposes, at least 2 (sections 3, 7); Q-428 |
| **Normal:** a settlement is `land.settlement`'s unit: a town, or one cyber district, never a city of districts | defined; two districts of one city at least a day apart, even under a feed (section 4); Q-412 |
| **Normal:** sources, tales and people at places outside any settlement; the upgrade's "kept exactly" | a source's place outside one released at the nearest by open path; a person there shares their home settlement's word; tales only in a settlement; the upgrade at settlement grain (sections 4, 6, 9, 10, 15) |
| **Minor:** no kind for a lie told again or the `lied` word's later transmissions; their naming | `retold` and `exposed` kinds, both named (section 4) |
| **Minor:** `boasts` didn't cover criers or a failed boast; the cap without a release | `tried`: one boast per word and settlement, passed or failed; criers read from transmissions; the cap from the word's first transmission (sections 4, 9, 13) |
| **Minor:** the `heard` record's two bests | band and naming kept apart, the latest improvement's day and place; a carry's naming from it; the upgrade's values (sections 4, 6, 15) |
| **Minor:** a false claim's place for a deed away from a settlement; `identified` naming others | the deed's release settlement; identifying others waits for their crimes (section 7) |
| **Minor:** `arrival_days`' origin may be a place or a settlement | either, a settlement starting from all its places (section 4) |
| **Minor:** the crier's and the means' divisors | the means first, then the crier, each rounded up, at least 1 (sections 4, 9) |
- **Agent review round 5, of the fifth draft against `main` `dc8bb7a919` (2026-12-17), after politics (document
  version 50), war, travel modes and the World Forge merged, and the ambient-talk plan was written: the design holds;
  6 findings where `main` has moved, 4 design findings and 2 minor, each checked on `main` and taken in this sixth
  draft:**

| Finding | Where it is answered |
|---|---|
| **Stale:** the day scheduler is built and reduces between its steps (`world_tick`'s working copy), so the word tick needs no `pending`; the note still called the scheduler future | the tick split in two: held word after the law's tick in each segment, reading the working copy; the daily part last in the day's turn-over (sections 2, 13) |
| **Stale:** politics already tells its own news, at once: announcements, challenges and battles where the hero is, and "a messenger rides in" to a ruler anywhere; proclamations and battle tellings are checked proposals; none of it is a rumour | politics' events made word through the maker, from where they happen; being there and the ruler's messenger stay politics', as force moves keep their pacing; tellings stay politics' (sections 0, 10); Q-423, Q-430 revised |
| **Stale:** war is built; the hero fights for a side, commands a host, sallies and opens gates | battles, sieges, occupations and liberations are world word now; the hero's part in a battle is a deed, `fought` (sections 3, 10); Q-410 revised |
| **Stale:** politics keeps no renown on `main` | named as planned and unbuilt; the rule binds whoever builds it (sections 0, 7) |
| **Stale:** `road_open` defaults to walking's ways and to the hero's permits, so word would never cross water or air, and would pass a permit road only when the hero held the permit | word reads every way a route has and passes `access=False` (section 4); Q-412 revised |
| **Stale:** the economy's caravans already carry price news with its age and teller, and the causal runtime's "Word comes" lines are another path; section 18 called caravans' news out of scope | both stay their owners' in this version, named as exceptions to the one way (sections 0, 2, 10, 18); Q-423 revised |
| **Stale:** `DEATH_CHANGES` exists only in family.md, which isn't built | word's maker defines it, `PersonFinished` and `CompanionDied` today; family reads the same set (sections 3, 13) |
| **Design:** the hero telling their own deed was a free carry at `here`, stronger than a passed boast; riding from town to town gave a deed full fame everywhere | everything the hero tells of their own deeds and tales starts at `near`: the hero's own account (sections 4, 9); Q-419, Q-421 revised |
| **Design:** a true deed against a person seen only by the party had no record, so telling it was a made-up deed, "exposed" at home by the living subject who knew it happened; whether a subject is a witness wasn't said | a person subject is a witness of a deed done to them, present and awake; the subject's own memory of the deed is the world's record that it happened (sections 3, 7, 9); Q-410, Q-428 revised |
| **Design:** a quest done away from its giver was released where nobody saw it, and reached the giver's town late | a quest's word is released at its giver's settlement when the giver isn't present (section 3); Q-410 revised |
| **Design:** ambient talk makes overhearing a way of hearing, and its `the_hero` topic reads reputation | overhearing listed; `heard` keeps `how` (sections 6, 13); Q-424 revised |
| **Minor:** the means of word isn't in travel modes' era kits | new era-kit data, owned by `rules/eras.py` (section 12) |
| **Minor:** the upgrade's version | after politics' 50 (section 15) |
- **Agent review round 6, of the sixth draft against `main` (2026-12-17): not satisfied, 1 high, 10 normal and 6
  minor findings.** Each was checked on `main` and holds; this seventh draft takes each:

| Finding | Where it is answered |
|---|---|
| **High:** "the subject's own memory is the world's record" rests on memories `main` doesn't keep: a beaten foe gets no `WON_A_FIGHT` (`people_memory.py:282-287`), letting a foe go writes none, memories are capped; and "a person subject alive" exposed true non-lethal deeds as lies | every hero's deed with a subject is a word even when only the party saw it or no settlement is in reach: a **record**, never released; memories are evidence of nothing; a living subject exposes only a lethal tale; a non-lethal tale against a person is exposed at home only where the record is complete (a campaign whose word began with it) (sections 3, 7, 9, 13, 15); Q-410, Q-428 revised |
| **Normal:** `world_tick` runs before `turn_consequences` (`run.py:299-306`), so presence read "before the steps" has already moved | who was present is captured in `run.py` from the document after the resolution and before the world's tick, by crime's `notice.present` (present and awake); deeds dated by the resolution's day and minute; a held word's release dated by the day crime's answer settled (sections 3, 9, 13) |
| **Normal:** politics' "being there" is polity-wide (`day._here`), and the messenger list was wrong | politics' lines stay as they are and mark nothing heard; the hero hears politics' word as any word, where it has reached; the messenger list as `main` has it (sections 0, 10); Q-423, Q-430 revised |
| **Normal:** war's events carry no war id, the kind is `besieged`, the hero's record has no war and can be read on two days, commanding lives on the force | `war:<kind>:<place>:<day>`, `besieged` read as `siege`; `fought:<place>:<record day>`, made once; commanding from a force whose `commander` is the hero; `fought` made only by politics' close (sections 3, 10) |
| **Normal:** naming for `fought` was undefined | named when the hero commands a host or rules a side, else by section 3's rule at the battle's settlement (section 3) |
| **Normal:** office keys collide when a challenge vacates and fills one office; the hero's own `serve` is in the resolution; vetoes | `office:<act>:<polity>:<office>:<holder>:<day>`; an office the hero takes in their own turn made by the deed step; a sitting's outcome (passed, vetoed, rejected, nothing to answer it) one word, `politics:sitting:<polity>:<day>` (sections 3, 10) |
| **Normal:** an assault had two keys, and its victim is no crime noticer | an attack is `attack:<combat>:<person>` and a killing `death:<person>`, never also `crime:<incident>`; the victim counts for weight and naming; an attack whose only witness is its living victim is released, since the victim talks (sections 3, 9); Q-422 revised |
| **Normal:** a quest done far from its giver reached the giver's town at once | released there on the day plus the days from the deed's place (section 3) |
| **Normal:** claiming the world's news ("that battle was me") was never exposed | a claim only on a word whose act is one of the hero's deeds and whose source is `seen`, `found` or `crime`; `named` defined for source words (sections 4, 9); Q-419 revised |
| **Normal:** section 4's graph was stale: `travel_graph_for_state` now gives one edge per route each way with its id, minutes, ways and permits, honouring one-way routes; sieges blockade routes | its edges used, `status` by `route_id`; one-way routes honoured; a besieged place's routes carry no word; the upgrade's notices keep `word_days`' figures (sections 4, 15); Q-412 revised |
| **Normal:** scheduled releases had no stored shape | `held` and `due` defined (section 13) |
| **Minor:** a death's weight; carrying one's own deed's naming; a crier's halving improving the band; "awake"; a person "boss"; "release" vs "first transmission" | `died`'s figure in section 10; one's own deed carried named; the band from the days before the crier's halving; crime's `asleep` test; a person's weight by notability, the bestiary only for creatures (the example's Red Hand by his title); "first transmission" throughout (sections 3, 4, 7, 9, 10) |
- **Agent review round 7, of the seventh draft against `main` (2026-12-17): not satisfied, 1 high, 4 normal and 7
  minor findings.** Each was checked on `main` and holds; this eighth draft takes each:

| Finding | Where it is answered |
|---|---|
| **High:** a fight's word had one `subject`, but a won fight leaves every foe fallen (`people_memory._fallen`), so "I beat bandit B" of three found no record and was exposed as a lie | a word has `subjects`, a set: a fight's every fallen foe, persons by id and creatures by kind; a tale matches any; the weight reads the most notable foe (sections 3, 9) |
| **Normal:** "never exposed in an upgraded campaign" made non-lethal tales about people unexposable in every live campaign | completeness per person: `records` keeps the settlements the hero had visited before the upgrade; a person whose home isn't among them, and who holds no memory of the hero from before it, has a complete record (sections 7, 13, 15); Q-428 revised |
| **Normal:** a ruler commands every host their polity raises (`war._commander`), so a hero far away earned `fought` for every battle | a commander's `fought` only when the hero ordered that battle's tactic (`war.tactic_of`) or fought in its scene; keyed by the record's day or the tactic's (sections 3, 10) |
| **Normal:** a made-up deed matching an existing word with another actor ("I killed X", who died otherwise) bypassed the claim rules and was believed for ever | such a tale is a claim of that word, refused or exposed as a claim would be (section 9); Q-419 revised |
| **Normal:** step 2 added stored keys after step 1's version, and a campaign begun between them would read as complete without records | steps 1 and 2 land in one document version; completeness is an explicit `records` row, not a day (sections 13, 17) |
| **Minor (round 7):** the messenger brings all four war kinds; section 4's hold lacked the attack exception; `fought` listed as claimable; records not about the hero had no drop rule; the away path's broken promises; `since` 0 ambiguous; a quest's `due` with no path; the size estimate | all four war kinds named; the exception in section 4; `fought` dropped from claims; a record not about the hero dropped 60 days after its day unless found; the deed step runs on the away path without presence; `records` explicit; no path, a record only; the estimate restated with records kept small (sections 3, 4, 9, 10, 13) |
- **Agent review round 8, of the eighth draft against `main` (2026-12-17): not satisfied, 1 high (narrow), 3 normal
  and 2 minor findings.** Each was checked on `main` and holds; this ninth draft takes each:

| Finding | Where it is answered |
|---|---|
| **High:** `subjects` from `_fallen` (hp 0 only) left out foes who yielded alive (`combat/nerve.py:99-102`), though the fight is won by a foe that "fell or yielded" (`combat/fight.py:598-607`) | `subjects` is every enemy-side person or creature down or yielded; a `spared` or `finished` word of the same person is also a record of `defeated` (sections 3, 9) |
| **Normal:** `visited_before` doesn't bound whom the hero met: people follow routines away from home, strangers and roamers live nowhere, and the beaten keep no memory | completeness by person: `records.people_before`, everyone in the world at the upgrade; the record is complete only for people who came into it after (towns peopled on first arrival, Q-25; new strangers) (sections 7, 13, 15); Q-428 revised |
| **Normal:** a lethal tale about someone dead with no death word (a companion's record dropped, a death before the upgrade) was believed for ever | a lethal tale about a person `dead` in the world is refused unless a death word with the hero as its actor holds it, then told as true; death records are kept whatever their actor (sections 3, 9, 13) |
| **Normal:** death words were in step 5, after steps 1 and 2 need them (a finishing's hold, its record) | `DEATH_CHANGES` words land with steps 1 and 2; step 5 keeps family's deaths and later death changes (section 17) |
| **Minor:** step 4's stored fields; the subjects counted toward "five or more" | every field and key of `word` is in the one version, present and empty until its step fills it; the subjects count for naming and for the one-witness penalty, never toward the crowd's +1, which counts onlookers only (sections 3, 4, 17) |
- **Agent review round 9, of the ninth draft against `main` (2026-12-17): not satisfied, no high, 1 normal and 4
  minor findings.** Each was checked and holds; this tenth draft takes each:

| Finding | Where it is answered |
|---|---|
| **Normal:** "not by your hand" refused true killings from before the upgrade: `PersonFinished` and `CompanionDied` record no killer, so the engine can't know | `records.dead_before`, the people already dead at the upgrade; a lethal tale about one of them is refused as old news, neither true nor false; "not by your hand" only for deaths after `records.day`, which all have words (sections 9, 13, 15) |
| **Minor (round 9):** the subject's existence was checked before the hero's words, so a wayside stranger beaten and gone made a true tale refused; unreleased source words were kept for ever; alms and feasts have no change on `main`; the Millbrook crowd | the hero's words first, the subject resolved against their `subjects`, then existence; a source word with no transmissions dropped 60 days after its day unless the hero heard it; `gave` from `ItemRemoved(to_npc=…)`, alms and feasts later; five or more millers watched (sections 1, 3, 9, 13) |
- **Agent review round 10, of the tenth draft against `main` (2026-12-17): SATISFIED.** No high or normal findings;
  its one minor (Q-419's summary missing the two tale rules of rounds 7 to 9) is taken.


**Decided (2026-12-17):** Q-408 to Q-430, every recommendation in section 14 accepted ("accept all
recommendations"); Q-418 changed from "later" to "build now" (the owner: "build all of step 6"). **Open:** none.

## 0. Why: what the engine has today

- **Rumours** (`rules/rumours.py`, routines.md, EV-4) are campaign state: `world.active_rumors`, one row per place,
  `rumour_id@place` (`RumourSpread`). `spread()` writes a copy to every place it is given **at once**. Nothing
  travels and nothing ages. The hero hears a rumour from someone of its place asked for news (`NEWS`, two at a time,
  `TOLD_AT_ONCE`), for a price (`economy/trade.py`, `paid_information`), or by being there. Hearing one copy marks
  every copy heard (`RumourHeard`) and makes the facts its beat set known (`FactLearned`).
- **Where rumours come from today,** each calling `spread` itself:
  - a person reaching a goal's beat, at the beat's places, heard in the same step when the hero is there
    (`routines.py:286-308`);
  - the game master, at one place (`rumours.fold_rumour`), within the day's limit;
  - an area's rumour entry, at the area's places (`inventions.py:347-380`);
  - a main-story force move, **at the hero's location**, with its fact set `known` at once (`arc/clock.py:290-291`),
    shown on the story card (`arc/view.py:45-46`) and told to the narrator (`arc/view.py:134`) at once;
  - a crime nobody saw, found later in the law's tick: an anonymous incident, "nobody saw who", at its settlement's
    places (`crime/discover.py:96`);
  - a broker's floor, talking of a pressure or master the board will soon list (`brokers/board.py:303-326`).
- **News that isn't a rumour,** each told its own way:
  - **politics** (`rules/politics/day.py`, `close`): lines the hero is given the same day. A sitting's announcement,
    its outcome and a challenge reach the hero anywhere in the polity's ground (`_here`: the sovereign of the hero's
    place, `day.py:109-112`; "Word is posted: …"); the war's battles, sieges, occupations and liberations
    (`_war_words`) only at the settlement where they happen. For a polity the hero rules, "A messenger rides in: …"
    brings its announcements and challenges, a war declared on it, and the war's events in its ground (a battle, a
    siege laid, a place occupied or liberated) wherever the hero is;
    a sitting's outcome is announced at the sitting. Nothing travels, and nobody else hears. politics.md's "as a
    rumour" for an announcement isn't built. Proclamations and battle tellings (`politics/tellings.py`) are the model's phrasing of
    the moments the hero is near, checked by subject and kept on the polity card;
  - **the economy's price news** (world-economy.md, 17; `economy/caravans.py`, `economy/story.py`): a caravan carries
    the word of its origin's prices to the market it reaches, with its age and its teller, kept 60 days; a market's
    listing tells the freshest;
  - **the causal runtime's "Word comes"** (`session/turn/world_tick.py`, `_word`): a pressure that turned, told to the
    hero at once, their region first.
- **Crime's "word travels"** (`crime/law.py:202`, `word_days`): known at the law's other places after the route's
  days from the case's place (at least 1; 3 with no route). It is **worked out each time it is read**, from every
  route, open or not (`route_minutes`, `law.py:160-186`), and nothing is stored per town. It has two callers:
  `open_offences` (`law.py:252`) and stolen goods' `known_at` (`crime/goods.py:40-50`), from the case's `known_day`.
- **Crime already keeps witnesses quiet** (crime-and-law.md, the noticers' table): a noticer who trusts the hero or
  trades outside the law decides `quiet`; a greedy one asks for hush money (`hush`), `quiet` once paid
  (`HushSettled`), a report if unpaid by the end of the day; a theft's victim may ask for it back, let it go or report
  it; in an attack or a finishing done in the open, the victim decides nothing (`crime/acts.py:28-41`). Every
  decision is made at the act; only carrying it out waits (`crime/tick.py:50-70`). A struck-quiet break-in is still
  found later by the household (`crime/discover.py`).
- **Routes close** on `main`: the one road check, `travel_graph.road_open` (`world/travel_graph.py:149-171`,
  weather-and-seasons.md 2.9, travel-modes.md 5), reads the world's flags, the route's `ways` against the means'
  (walking's, `road` and `track`, by default), a permit the route `requires` against what **the hero** holds (unless
  `access=False`), and a route's `closed_in` seasons; a route's `status` can close it (`economy/routes.py:141`); a
  siege closes every route into the besieged place for the economy (`economy/routes.py:144-146`, `war.blockaded`); the
  economy's own route conditions add creature danger for caravans. The travel graph (`travel_graph_for_state`,
  `world/travel_graph.py:244-269`) has one edge per route row each way it runs, honouring one-way routes, with the
  row's `route_id`, exact minutes (`ways.minutes_of`), `ways` and `requires`. Crime's `route_minutes` is older: every
  route two-way, 60 minutes where a route's time can't be read (`crime/law.py:153-157`).
- **The day scheduler** (`session/turn/world_tick.py`, politics.md section 10) runs the world a segment at a time on a
  working copy, reducing after every step: in each segment the clock and people, the law's tick, the curfew, stale
  trips and the causal runtime; at each midnight politics' close, `DayBegan`, then the day's turn-over (goals, the
  story's clocks, wages, markets, brokers' boards, animals). A step reads what the steps before it changed.
- **Fights don't kill.** Only `PersonFinished` (finishing someone who yielded, Q-182) and `CompanionDied` set a
  person `dead` (`reducer.py:1612-1615, 1684-1686`). A foe beaten in a fight is beaten, not dead. Letting a yielded
  foe go is `YieldedSettled(finished=False)`. War's battles kill no named person yet (politics.md defers fallen
  people's deaths). family.md's `DEATH_CHANGES` isn't built.
- **War** (politics.md, steps 8 and 9) is built: declarations, levies, marches, battles by the sum, sieges,
  occupations and liberations, in politics' close. The hero can fight for a side (a battle scene of three fights),
  command a host, scout, sally, or open a gate (a `sabotage` offence); their part in the day's battle is kept on
  their politics record (`HeroPoliticsMoved`: `battle: {place, side, bonus_k, day}`, `politics/government.py:322`),
  and commanding is on the force (`commander`, `tactic`). War's events (`war.day`) are `{kind, place, …}` with kinds
  `battle`, `besieged`, `occupied` and `liberated`, and carry no war id; `war.hero_at` reads the hero's part recorded
  that day or the day before (`war.py:276`).
- **The turn's order** (`session/turn/run.py:296-306`): the resolution, then the world's tick (people move, the law's
  tick, midnights), then `turn_consequences`. So the consequence steps read a document whose people have already
  moved on.
- **People's memory of a deed done to them** is partial: a fight won is remembered by onlookers and companions, never
  by the beaten (`people_memory.py:282-287`); letting a yielded foe go writes none (`combat/yielded.py:98-111`); a
  gift and a quest done are remembered by their subject; memories are capped, least important first.
- **Wayside strangers** leave the world first thing in a turn's consequences, "so its strangers who leave the world
  are gone before anyone remembers anything" (`session/turn/run.py:183`, `rules/wayside.py`).
- **The family plan** (family.md, section 5, uncommitted) fixes each relative's due day once, at the event.
- **People's memory** (`rules/people_memory.py`, memory.md) keeps what each person **saw**. Nothing fades (Q-70).
  Nobody is ever **told**: party.md (section 10) left "being told" to the rumours rule as later work.
- **The hero's name** is known only to those who heard it (`dialogue.knows_hero_name`, `dialogue/names.py:27-30`,
  Q-128); `hears_hero_name` (`names.py:73`) records a new hearer.
- **Reputation is in five places, none of them about what people have heard:** standing with a group
  (`StandingChanged`); crime's warrant; each broker's renown (`broker_book`, `RenownChanged`); the family plan's kin
  regard; and the politics plan's renown, a political tally of battles won, pressures ended and masters slain
  (politics.md, the influence table), which is planned and not built: nothing in `rules/politics` keeps it on `main`.
- **Willingness** (`dialogue/disposition.py`) reads trust, standing, goals, interests, shields, pressure, a referral
  (+3) and the hero's manner. Nothing in it says "I've heard of you".
- **The old social simulation** (`world/social/rumor_system.py`, `reputation_graph.py`, `rumor_from_conversations.py`,
  `foundation/sandbox/rumor_feedback.py`) is called only by the creator's world previews. This note doesn't build
  on it.

What is missing is the trope: a deed done in one town is talked about in the next a few days later, a little
wrong; a hero becomes known, for good or ill, in places they have never been; and the player can shape the story
people tell.

## 1. What the player experiences

**A deed travels.** The hero has spent two weeks around Millbrook, giving their name to the millers and the reeve:
they fought a wolf pack off the mill in front of the millers, half a dozen of them, and won, and did a quest each for the miller and the
reeve. Then the Red Hand, a bandit chief, rides into the
market, and the hero beats him in front of half the town. That evening the inn talks of nothing else, and from then
on Millbrook knows the hero on sight: the smith calls them by name. Two days later, in Ashford, nobody knows the
hero's face, but when they give their name, a stranger at the well says "you're the one who beat the Red Hand".
Five days out, in the hill towns, it is "a tall one in a grey cloak beat the Red Hand and a dozen of his men". Ten
days away, it is "someone beat a brigand chief in the lowlands". The hero never told anyone.

**News arrives late.** In the city, the hero asks a dockhand what's new. "The baron's levy
marched on Hollin, four days ago." The journal says when it happened and when the hero heard it. By the time the
hero gets there, the people of Hollin tell it properly: whose banners, how many, the gate they took. The journal's
entry fills in.

**The same deed, judged differently.** In Ashford, the hero's name makes a hard old trapper warm and a priest of the
road shrine cool.

**Claiming a deed.** Nobody saw who burned the slaver's barge. A week later, in a tavern, the hero says it was
them. From that tavern, word of the barge now carries the hero's name, and it reaches the slaver's friends too.

**A lie, celebrated and found out.** The hero tells a hall in the capital that they slew the wyrm of Kessel Fen. The
wyrm lives, but the deceive check passes, and the capital and the towns its word reaches toast a wyrm-slayer. Then
the tale reaches the fen villages, who see the wyrm every week. Their word that the hero is a liar reaches the
capital days later, and the hall turns. The hill towns, which neither has reached, still believe it.

**Silence bought.** The hero breaks into a warehouse at night, and two people see. The dockhand trusts the hero and
says nothing. The porter wants a cut; the hero pays before the day is out. Nobody reports it, so the town never
hears who did it, though both remember. When the owner finds the forced lock next morning, the town talks of
"someone" breaking in.

**A crier.** A hero running for the guildmaster's seat pays the town crier to carry word of the plague ward they
paid for. It reaches the outlying villages in half the usual time.

Across every world:

- **Word travels at the speed of the road** (or the river, or the sea lane), over routes that are open, and never by
  magic unless the world has the means.
- **The truth is kept.** What people tell can blur and grow; the engine always knows what happened.
- **A place knows what has reached it,** and nothing that hasn't.
- **Reputation is what a place has heard,** read from that word, never a hidden number that moves on its own.
- **People judge what they hear by their own values.**
- **The model phrases word; code decides** what happened, who heard, when, and what it means to them.

## 2. Principles

- **A word is an event; a transmission is an occasion of it being told somewhere** (Q-408). A word is fixed when it
  is made and never changes. Each transmission (its release, an identification, a carrier, a claim, a boast, a
  crier, a denial) has its own origin, day, weight, naming and reach.
- **One maker.** Every word is made by one module, `rules/word/records.py`, whoever calls it (section 13).
- **Word moves between settlements, not between people.** Everyone in a settlement shares what has reached it. Only
  three paths are person by person: witnesses (people's memory), kin (family.md) and the party.
- **Decided once, when it is told** (Q-409). A transmission's arrivals are worked out when it starts, from the routes
  open then, and stored. Nothing recomputes them.
- **Truth kept, telling derived.** What a place tells is derived from the word by code (section 5). The model is
  never asked to invent a version.
- **Read, never written** (Q-414). Reputation is worked out from the word that has arrived. It writes no trust, no
  standing, no renown, and no names list. Each stays with its owner and nothing is counted twice.
- **Someone else's mind.** How a person takes what they heard follows their profile (real-people.md).
- **Witnessed or found, or not told at all.** A deed nobody outside the party saw and nobody found is kept as a
  record, the world's proof that it happened, and released nowhere.
- **One owner per mechanic.** Silence is crime's; kin news is family's; memories are people's memory's; force moves'
  pacing is the main story's; a ruler's messengers and proclamations are politics'; price news is the economy's.
- **No secrets.** Word never carries a secret (`consequences.names_a_secret_here`), and a speaker's secrets are
  never sent to the model.
- **No world's content in the engine (AL021).** Word's acts, traits and fame levels are engine words; a world names
  them in its own words (section 12).
- **Seeded and by day.** Rolls are `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`. Every daily
  step is keyed by its day and runs in the day scheduler (`world_tick`, politics.md section 10), so a long turn gives
  the word that the same days lived one at a time would.
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`.

## 3. Word: the event

**A word** is one thing that happened and is talked about. Its fields are fixed when it is made:

| Field | Meaning |
|---|---|
| `id` | its event key (below): one event, one word |
| `act` | what happened, from a closed list (below), or `told` for word that is only a line (a beat's, the game master's) |
| `actor` | **who truly did it**: `hero`, a person's id, a group's id, a creature kind, or empty when no one did. Whether a telling names them is the transmission's (section 4). For a lie (section 9), `hero`, who the lie says did it; that it is false is kept by `true` and `contradicts` |
| `subjects` | the persons, groups, creature kinds or places it happened to, a set (empty if none): one for most acts; for a fight won, every enemy-side participant who is down (`hp` 0) **or yielded** (`status: "yielded"`, `combat/nerve.py:99-102`), persons by id and creatures by kind, as the fight counts its victory (`combat/fight.py:598-607`), not `people_memory._fallen`, which reads only the fallen |
| `place`, `settlement`, `day`, `minute` | where and when it happened; `settlement` empty for a place outside any |
| `base_weight` | how notable the act is, from the acts table |
| `witnesses` | the people outside the party who saw it (below): a set of ids, each person once, for its weight and for crime |
| `described` | the actor's description from their look record (looks.md), for tellings that don't name them |
| `true` | false for a lie (section 9) |
| `contradicts` | for a lie: the word whose truth it denies, if one exists |
| `home` | for a lie about a subject: the subject's home settlement (section 7) |
| `source` | `seen`, `found`, `beat`, `game_master`, `area`, `arc`, `crime`, `broker`, `politics`, `family`, `hero` |
| `text` | a line an author or the game master wrote, when there is one |
| `facts` | the facts it can make known, each with the band it survives to (section 5) |
| `transmissions` | the occasions it was told (section 4) |

A word never changes after it is made. New tellings are new transmissions.

**A key names an occurrence, not a definition.** Where a source can happen again (a repeatable quest, the same
rumour from the game master another day, a floor's talk of a pressure that returns), its key carries the day, and
a count within the day where needed. The maker's refusal of a key it already has only ever stops the same
occurrence twice, never a new one.

**Canonical events** (Q-410). Each event has one key, made from its source. The maker refuses a key it already has
(the reducer's refusal of a duplicate `WordMade` is a guard, never met in play):

| Event | Key | Act |
|---|---|---|
| a person dies, by any of `DEATH_CHANGES` (below) | `death:<person>` | `finished` for `PersonFinished`; `killed` when a death change names its killer; `died` otherwise |
| a yielded foe let go | `spared:<person>:<day>` | `spared`, from `YieldedSettled(finished=False)` |
| a captive freed | `rescued:<person>:<day>` | `rescued`, under the look the hero wore |
| a theft, a break-in, a trespass, any offence that isn't an attack or a killing | crime's incident, `crime:<incident>` | `robbed`, or `offence` for one with no other act |
| a fight won | `fight:<combat id>` | `defeated` |
| an attack on someone who didn't start it, an offence or not (an `assault` act is this word, never also `crime:`) | `attack:<combat id>:<person>` | `attacked` |
| a quest of a person's done | `quest:<quest id>:<day>` | `helped` |
| a promise settled | `promise:<memory id>` | `kept_word` or `broke_word` |
| a gift: an item given to a person (`ItemRemoved(to_npc=…)`, `interactions/items.py:268`, the one gift `main` records); alms and a paid feast when a rule records them | `gave:<subject>:<minute>:<n>`, `n` counting within the minute | `gave` |
| a false claim (section 9) | `claim:<word id>`: one per word it contradicts | the act it claims |
| a made-up deed (section 9) | `tale:<act>:<subject>`: one per act and subject | its act |
| a lie found out | `lie:<word id>` | `lied` |
| a denial found out | `lie:deny:<word id>` | `lied` |
| a true deed the world's record shows that no word holds (done before the upgrade: a creature kind's bestiary count, a region master beaten), told by the hero (section 9) | `own:<act>:<subject>` | its act |
| the hero's part in a battle: fighting for a side or a sally (a scene on the hero's record), or a tactic the hero ordered for a host they command (politics.md, step 9) | `fought:<place>:<d>`, `d` the scene record's day or the force's `tactic_day`, so a part read on two days is one word | `fought` |
| a war's event: a battle, a siege laid, a place occupied or liberated (`war.day`'s events carry no war id) | `war:<kind>:<place>:<day>` | `battle`, `siege` (war's `besieged`), `occupied`, `liberated` |
| an office taken or lost: filled by succession, seized or emptied by a challenge, or taken by the hero's own `serve` | `office:<act>:<polity>:<office>:<holder>:<day>`, so a challenge that empties and fills one office makes two words | `took_office`, `lost_office` |
| a world source | its own id, with the day where the source can recur: the beat's address, `arc:<thread>:<at>`, `gm:<stem>:<day>`, the area entry's id, `broker-floor:<broker>:<subject>:<day>`, `broker:<job>`, `politics:announce:<polity>:<sitting>`, `politics:sitting:<polity>:<day>` (its outcome: passed, vetoed, rejected, or nothing to answer it), `politics:challenge:<polity>:<day>`, `war:declared:<war>` | `told`, or the act it names |

A person dies once, so their death is one word, whoever caused it. A death nobody outside the party saw is a record
(below), told only when it is found: by crime's discovery where a law recorded the act (section 9), and otherwise by the word's
tick, which finds a body no law recorded (a finishing in the wilds, outside any law, or of a lawful target) the way
discovery finds one, by the first person whose day brings them to the place awake. Family's kin news is family's and
doesn't wait for it. Crime's case for a killing refers to the death's
word, and family's news reads the same death. On `main` a fight beats its foes and kills none, so `killed` arises
only when a death change names a killer (war's fallen, when politics builds them); a fight won is `defeated`.

**`DEATH_CHANGES`** is the one set of changes that set a person `dead`: on `main`, `PersonFinished` and
`CompanionDied`. family.md names it but isn't built, so word's maker (`rules/word/records.py`) defines it, and family
reads the same set when it is built; a rule that adds a way to die adds its change there.

**The acts** (a closed list; a new one comes with its base weight and traits):

| Act | Base weight | Traits (section 7) |
|---|---|---|
| `killed` | 3 | `deadly` |
| `finished` | 3 | `deadly`, `cruel` |
| `spared` | 2 | `merciful` |
| `rescued` (somebody held is freed) | 2 | `brave` |
| `attacked` | 1 | `cruel` |
| `defeated` | 2; a creature boss 3; a region master 4 (a person's weight comes from notability, section 4, never "boss": the bestiary counts creature kinds only, `combat/spoils.py:99-116`) | `brave` |
| `robbed` | 1 | `outlaw` |
| `offence` | by severity, 1 to 3 | `outlaw` |
| `gave` | 1 | `generous` |
| `helped` | 2 | `helpful` |
| `kept_word`, `broke_word` | 1, 2 | `trustworthy`, `oathbreaker` |
| `lied` | 2, or the weight of the lie it exposes if more (section 7) | `liar` |
| `died` | 1 | |
| `wed`, `born` (family, when built) | 1 | |
| `took_office`, `lost_office` (politics) | 3; a sovereign polity's ruler 4 | |
| `battle`, `siege`, `liberated` (war) | 3 | |
| `occupied` (war) | 4 | |
| `fought` (the hero's part in a battle) | 3 | `brave` |
| `told` | its source's (section 10) | |

**The hero's deeds** (Q-410). Deeds are made by several consequence steps (`quest_progress` makes a quest done,
`let_go` a yielded foe let go, `witnessed` a promise settled), the wayside strangers leave in the first one, and the
world's tick runs before all of them (`run.py:296-306`), moving people on. So the word's part is two pieces:

- **after the resolution and before the world's tick,** `run.py` captures who was present once, from the document
  the resolution left: the people at the hero's place, and awake by crime's own test (`crime/notice.present`, which
  reads `routines.present_now` and `asleep`), the strangers of a wayside encounter among them, with the resolution's
  day and minute. It is passed into `turn_consequences`, as `held_before` is built there today. A deed is dated by
  that day and minute, never by the tick's, so a turn that crosses midnight doesn't move it;
- **the last step but one** of `turn_consequences` (as merged: after `broker_outcomes`, before ambient talk's
  conversation step, which stays last), reads every change the turn has committed by
  then (the resolution's, the tick's and the earlier steps') for the deeds the acts table names, and makes a word
  for each, the captured presence giving its witnesses. `fought` is not among them: politics' close makes it.

**Who saw it:**

- an offence: crime's noticers (crime decides who notices, `ActCommitted.present`), and for an attack its victim
  too (below), whom crime leaves out of `present` (`crime/acts.py:37-41`);
- a quest done (`helped`): its giver, wherever they are, as people's memory gives them its `QUEST_DONE`, and those
  present;
- a promise settled: the person it was made to, and those present;
- the hero's part in a battle: the forces on the field, counted as five or more;
- any other deed: those present.

**The subjects are witnesses.** A person a deed is done to (each foe beaten, a yielded foe let go, the person
attacked, given to or helped) saw it done to them when present and awake, and counts among those present for
naming and for the one-witness penalty, **never toward the crowd's +1**, which counts onlookers only: five bandits
beaten with no one else watching are no crowd. So a bandit beaten with only the party there is one witness: the
bandit. This is
word's reading of who saw it, not a memory: people's memory keeps what it keeps (section 0).

Each person counts once, however many of these name them: the giver who is also present is one witness.

**A record, never released.** Every deed of the hero's that the acts table names is a word, whoever saw it: a deed
only the party saw, a deed on a road with no settlement within reach of its weight, an offence struck quiet. Such a
word has no transmissions; it is the world's record that the deed happened (section 9 reads it, so a true deed is
never a tale), and it counts nowhere until a later transmission tells it (a claim, a carry, a `found`). Every record
is kept for the campaign: a deed's is about the hero, and the only others are deaths (a companion's death only the
party saw, a body nobody has found), kept whoever their actor so that a lethal tale about the dead always finds one
(section 9). A record keeps only what proves the deed: its id, act, actor, subjects, place and day, no description
and no facts.

**A quest done away from its giver** is released at the giver's settlement (their home's, for a giver at a place in
none) on the day it is done plus the days from the deed's place there (`arrival_days`, at least 1), as a deed away
from a settlement is: the giver is its witness there. Their memory of it stays people's memory's, made at once as
today. When someone outside the party also saw it where the hero is, it is released at the hero's settlement too,
at once: one word, a release from each. Where no open path joins the deed's place to the giver's settlement, there
is no release there: word doesn't carry it, though the giver remembers.

**The hero's part in a battle** is made by politics' close when the battle is fought that night, through the maker,
only when the hero took a part in it: a scene on their record (`HeroPoliticsMoved`'s `battle`, read by
`war.hero_at`), or a tactic they ordered that battle for a force whose `commander` is them (`war.tactic_of(force,
day)`, `war.py:254-256`). A ruler of a feudal, warlord, clan or imperial polity commands every host it raises
(`war._commander`, `war.py:183-189`), so commanding alone, with no order given and the hero elsewhere, is no part
and makes no word: a host that fights without its ruler's orders earns its ruler nothing. Keyed by the record's day
or the tactic's, so it is one word however many closes read it, released at the battle's settlement, whichever side
won. It is **named** when the hero ordered a tactic or rules a side; otherwise by the rule below, at the battle's
settlement. Opening a gate is a `sabotage` offence, crime's, and its
word is an offence's.

An office the hero takes in their own turn (`serve`: `OfficeFilled(how="appointed")` in the resolution,
`politics/government.py:299-302`) is a deed, made by the deed step; offices filled in politics' close are made there
(section 10).

A crime found later is made by crime's tick, through the maker (section 10). Rules that don't exist yet (healing
another) make word when they are built. A rescue does since stealth-and-intrigue.md: the act `rescued`, weight 2.

**Away from a settlement** (Q-410). A deed on a road or in the wilds is released at the nearest settlement by open
path from its place (ties by id), on the day its witnesses would get there: the deed's day plus that path's days,
at least 1. Until then it waits in `due` (section 13). A deed with no settlement within reach of its weight is a
record only.

**Named or described** (Q-411). A deed's release names the hero when, at the deed:

- a witness already knew the hero's name (`knows_hero_name`), or
- the hero is `known` or `famous` at the release's settlement (section 7), or
- the hero gave their name there (`dialogue/names.py`).

Otherwise the release describes them. Word that names no one counts toward no one's reputation; a later
transmission can name the hero (an identification, a claim).

## 4. Transmissions and travel

**A transmission** is one occasion on which a word enters circulation at a settlement:

| Field | Meaning |
|---|---|
| `kind` | `release`, `found` (crime's discovery of a struck or unseen offence), `identified` (the law names the actor), `carried` (the hero passes it on), `claimed`, `boasted`, `crier`, `denied`, `retold` (the hero tells their own lie again in a new settlement), `exposed` (a `lied` word from a further settlement that exposed the lie on its own evidence) |
| `origin`, `day` | the settlement it starts from, and the day it starts |
| `weight` | how far it can go |
| `named` | whether it names the actor: a deed's release by section 3's rule; a source word's release as its source does (a war's event names its polities, an office its holder, a sitting its polity, a death its killer when a death change names one; a `told` word has no actor); `found` never; `identified`, `claimed`, `boasted`, `retold`, a lie's release and every `lied` word's transmission always; `carried` as the hero heard it (`heard`'s `named`), and always for a deed of the hero's own, which the hero has no `heard` for; `crier` as this settlement's naming; `denied` never, so a denial puts no name anywhere |
| `start_band` | the best telling it can give (section 5): `here` for a release, a `found` and an `identified` one, and an `exposed` one; `near` for **the hero's own account**: everything the hero tells of their own deeds or tales (`claimed`, `boasted`, `retold`, a lie's release, an `own:` word's release, and `carried` for a deed of their own), since a teller who speaks of themselves is heard as hearsay, not as what was seen; the hero's best heard band for word the hero only heard and carries; the settlement's telling for a crier |
| `teller` | `world`, `hero`, the law, or the crier's person |
| `reach` | `{settlement: day}`: where it arrives, and when |

A word's age is always from its event's day. A transmission's distance is always from its own origin. So word of
the Red Hand that the hero tells in a far town on day 17 is told there as fresh as the hero has it, and as seven
days old.

**Weight**, for a release: the act's `base_weight`, then

- +1 when a subject is notable (an officeholder, a broker's keeper, a creature boss, a world person with a title, a
  person marked `notable`), once however many are, **unless the base weight already counts it** (`defeated` a
  creature boss or a region master). For a fight with several foes, the base weight and the bonus read the most
  notable foe: a region master among them makes it 4, a creature boss 3, a titled person 2 + 1;
- +1 when five or more onlookers saw it (people present other than its subjects, section 3); −1 when only one
  person did, subject or onlooker;
- clamped to 1 to 5.

A found, carried, claimed, identified, denied or retold transmission has the release's weight (a found one, the
act's base weight and notability, since no one saw it), and an `exposed` one its `lied` word's; a boast and a crier
add 1, never more than 1 over the weight of the word's first transmission (its release, or its `found` one for an
offence re-released when found) however many there are, and never above 5 (section 9).

**A denial is not a telling.** A `denied` transmission arrives only at settlements the denied word has already
reached by the denial's arrival day there; it never carries the word anywhere new, and it is never a settlement's
best telling. It only halves the word's count where it has arrived (section 7). A source's word (section 10) has its source's weight.

**Reach by weight** (Q-412): how far a transmission goes, in days of travel from its origin.

| Weight | Reach | Like |
|---|---|---|
| 1 | its own settlement | a brawl, a gift, a small quest |
| 2 | 2 days | a bandit beaten, a known quest done |
| 3 | 5 days | a pack driven off before a crowd, a boss beaten |
| 4 | 10 days | a boss beaten before a crowd, a region master beaten |
| 5 | 30 days | a battle, a coronation, a dragon slain |

**Arrival** (Q-412). `arrival_days(simulation, origin, minute, *, messengers=False)`, the one function, replaces
crime's `word_days`. It answers, for every settlement, how many days word takes from `origin`, a place or a
settlement (a settlement starts from all its places at once):

- **a settlement** is the unit `land.settlement` names (`world/map_atlas.place_fields`, from
  `population_unit.unit_at`): a town with the buildings it hosts, or, in a cyber atlas, one urban district; a place
  in none (a road, a ruin, a wild site) is its own. Crime and the brokers read it the same way
  (`settlement_of(place) or place`). So two districts of one city are two settlements, at least a day apart, even
  under a world-wide feed (Q-412);
- **the graph** is the travel graph, `travel_graph_for_state`'s edges: one per `world_model.routes` row each way it
  runs, a one-way route one way only, parallel routes kept apart, each with its `route_id`, its exact minutes
  (`ways.minutes_of`), `ways`, `requires`, `closed_in` and flags (`world/travel_graph.py:244-269`). Crime's
  `route_minutes` (every route two-way, 60 minutes where a time can't be read) is retired with `word_days`. A
  settlement's days are the least over all its places (a town's gates, docks and the buildings it hosts);
- **a route is open** when the one road check, `travel_graph.road_open(edge, simulation, minute, ways=…,
  access=False)`, finds the edge open (the world's flags; a `closed_in` season), the row its `route_id` names has no
  `status` the economy reads as closed, and neither end is a place under siege (`war.blockaded`: a siege's blockade
  closes every route into the place to word, as it does to caravans, `economy/routes.py:144-146`):
  - `ways` is every way a route can carry (`road`, `track`, `water`, `air`), not walking's default, so a ferry, a sea
    lane or an air route carries word as a road does;
  - `access=False`, so a route that `requires` a permit carries word whatever the hero holds: the people who hold the
    permit travel it, and word's arrival never depends on the hero's inventory;

  Creature danger slows caravans, not talk;
- **days:** 0 within the origin settlement. For any other settlement, the quickest open path's minutes ÷ a day's
  minutes, rounded up, at least 1; then, where the world's **means of word** (messenger birds, a telegraph, a
  newsfeed) covers both settlements (section 12), divided by its divisor, rounded up, at least 1, and a crier's halving
  (section 9) after it, rounded the same way. A means whose
  coverage bypasses routes also joins covered settlements no open path joins, at 1 day;
  a place in no settlement (family's news to a home there, the law's notice) goes by the path to that place
  itself (`travel.days_to`), divided by a means that covers both ends, so both directions agree (the merge, 2026-12-17);
- **no open path, no arrival.** Word doesn't cross mountains, a sea no route crosses, or a blockade by itself; a
  besieged town hears nothing from outside, and says nothing, until the siege lifts, except by a means of word that
  bypasses routes (section 12) or the law's and family's messengers (below);
- **`messengers=True`** (the law's notice, family's news) gives `NO_ROUTE_DAYS` (3) where no open path joins the
  two (Q-430). A ruler's own messengers aren't this: politics tells a ruler of their polity the same day, wherever
  they are (politics.md, step 9), and that stays politics' (section 10).

**Reach and arrival together:** a transmission arrives at each settlement whose days (after any divisor) are within
its reach, on its `day` plus those days. Its `reach` is worked out once, by whichever step starts it, reading the
clock and the routes at that moment, and stored. A road closed later doesn't delay what is on its way; a road
opened later doesn't hurry it; a settlement the world gains later is outside every reach already stored.

**When a release starts:**

- a deed that crime treats as an offence is **held** while crime's answer to "will anyone report it?" can still
  change (section 9), at the day's turn-over at the latest, and released dated by the day the answer settled, not the
  tick that notices it; **except an attack whose victim is alive**, released at once, since the victim talks
  whatever the noticers decide (section 9);
- any other deed is released at once, in the consequence step that makes it (or, from `due`, on the day its
  witnesses reach the nearest settlement or word of a quest reaches its giver's, section 3);
- a source's word is released when the source makes it (section 10).

**Crime's notice** (Q-409, Q-430). The law's own word to its places stays crime's, and moves onto stored days:

- when a case first becomes known (found, or identified), crime stores on the case its **notice**:
  `{place of the law: days}`, **days counted from whichever day a reader starts from**, for each of the law's
  settlements and each place of the law outside one, worked out once by `arrival_days(…, messengers=True)` from the
  case's `place_id`;
- each reader adds its own base day, as today: `open_offences(known_at=…)` from the identification's day,
  `goods.known_at` from the case's `known_day`. An anonymous incident identified days later is known elsewhere from
  the identification, not at once;
- a place of the law that isn't in the notice (a settlement the world gained later) reads `NO_ROUTE_DAYS`;
- an identification also makes an `identified` transmission of the act's word for the public, named, from the case's
  settlement;
- crime-and-law.md's "nothing is stored per town" is amended with this step.

Two things change for crime: a road closed after a case is known no longer delays the law's word, and a road closed
before it does. The upgrade keeps existing cases' figures (section 15).

**Family's news to kin** (family.md, section 5) keeps its own records, person by person, and works out its due days
with `arrival_days(…, messengers=True)`, so every death is heard, as family.md requires.

## 5. Telling changes it

What a settlement tells of a word is derived from the word by its **band**. For each transmission that has reached
it, the band is the worse of the transmission's `start_band` and its distance band (its days from the transmission's
origin, after a means of word's divisor but before a crier's halving: a telegraph brings fresh news, a crier only
brings it sooner):

| Band | Days | What is told |
|---|---|---|
| `here` | 0 | as it happened; the actor named if the transmission is |
| `near` | 1 to 2 | as it happened; a named actor's name kept |
| `far` | 3 to 9 | the actor described, unless the hero is `known` there (below); numbers one step bigger on the ladder (one, a couple, a few, a band, dozens, a host); the place by its region |
| `distant` | 10 and more | the act and its kind only: "someone beat a brigand chief in the lowlands" |

A word whose transmission names no one is told by what the public saw: a death as "found dead", a killing by an
unknown hand as "killed by someone", a deed with its actor's description.

**A settlement's telling** of a word has two parts, read from the transmissions that have reached it:

- **its detail**, from its **best** transmission: the best band, then the higher weight, then the earlier. It gives
  the band and the weight, for telling and for fame;
- **its naming:** the actor is named there if **any** transmission that has reached it names them at a band that
  keeps names (its own band there: `here` or `near`, or `far` and `distant` where the two-pass reading below allows),
  whichever transmission gives the detail. A claim that arrives after a fuller but unnamed telling names the hero
  without losing the detail; a named transmission that arrives `far` names no one unless the hero is `known` there.

**Naming far away, without a loop.** Whether a `far` or `distant` telling names the hero depends on the hero being
`known` there, and fame depends on named word. It is read in two passes: first, fame from the `here` and `near`
tellings only; then the `far` and `distant` tellings name the hero only if that first pass is `known` or better.

A seeded roll (`word:blur:<word>:<settlement>`) decides only whether a `far` telling grows (two in three) or stays as
it was. Everything else is fixed by the band.

**What a telling makes known** (Q-429). Each of a word's facts carries the worst band it survives to: by default
`near`. An author may set it (`told_to`). A telling makes known only the facts its band carries: a distant town hears
that someone beat a monster, not what it was, where its lair is, or how.

**The truth is kept** (Q-413). The narrator and the line writer are given the place's telling, marked as hearsay,
never the word behind it. The journal shows what the hero heard, where and when, and, once the hero has a `here`
telling or saw it, what happened.

## 6. Hearing

**A settlement's shared knowledge** (Q-424). A word is known in a settlement from its first arrival there. Anyone
**in** the settlement shares what has reached it, including someone who arrived after the word did; a person at a place in no settlement (a farm on the road, a ruin)
shares their home settlement's word, else the nearest settlement's by open path. Witnesses and
the subject know it from the event, as personal memory. People who travel don't carry word in this version: only
transmissions do.

**The hero hears** it as today:

- asked for news, a person tells the word that has reached their settlement whose telling there is better than the
  best the hero has heard, in band or in naming (or which the hero hasn't heard), the most notable first, then the newest, at most two
  (`TOLD_AT_ONCE`);
- information bought (`paid_information`) tells the same, by the seller's price;
- by being there when it happens: a source that makes word where the hero is hears it in the same step, through the
  maker, as `routines.advance` hears a beat's rumour today;
- **overheard** (ambient-talk.md, when built): a conversation within the hero's earshot whose `news` topic is a word
  that has reached the settlement, in its telling there, heard in the turn that makes the conversation. Ambient talk
  owns the conversation; the hearing is `WordHeard`, as any other. A successful `notice` where someone who isn't a
  companion is awake overhears too (`checks._overheard`): one word going about, all of them on a strong success, and
  where there is none, what is said of the hero there.

**The best telling heard.** For each word, the hero keeps the best band heard and whether they have heard who did
it, with where, when and how (`heard: {word: {band, named, day, settlement, how}}`, `how` one of `asked`, `paid`,
`there`, `overheard`, `messenger` for a ruler's own, section 10): the band and the naming are two bests kept apart, so a named
`near` telling after an unnamed `here` one keeps `here` and adds the name; `day`, `settlement` and `how` are the latest
improvement's, for the journal's "where and how you heard it". A telling is better when its band is
better **or** it names the actor and the hero's didn't. Hearing a better one (`WordHeard`) updates the journal's
entry and makes known the facts its band carries (`FactLearned`, as `rumours.tell` does).

**With its age.** Word is told with when and where it happened, at the telling's band: "four days ago, at Hollin"
(`near`), "a week or so ago, in the south" (`far`). The journal keeps when it happened and when the hero heard it.

**People talk about the hero.** The line writer is told up to two words of the hero that have reached the speaker's
settlement, in that settlement's telling. Ambient talk's `the_hero` topic reads the same reading (section 7) and the
same words, never anything more.

## 7. Reputation: what a place has heard of the hero

**A reading** (Q-414): `reputation(simulation, settlement, day)` works out, from the words whose `actor` is the hero
(true words and believed lies alike, section 3; never words where the hero is only the subject: an attack on the
hero makes no one think the hero cruel) and which
are named in that settlement (section 5), each word once:

- **fame**, 0 to 100: each word counts its best transmission's weight × 4 × its band's share (`here` 1, `near` 0.75,
  `far` 0.5, `distant` 0.25) × its fading (below), the sum capped at 100;
- **known for**: up to three traits, each the sum of the fame of the words that give it (the acts table,
  section 3), the strongest first, shown when at least 8 **and the hero is at least `heard_of` there**.

| Fame | Level | Means |
|---|---|---|
| under 10 | `unknown` | a stranger |
| 10 to 29 | `heard_of` | "you're the one who…", once the hero is named |
| 30 to 59 | `known` | known on sight |
| 60 and over | `famous` | talked of in every inn |

**One deed rarely makes anyone known.** Section 1, by the rules as written:

| Word | Weight | Millbrook (`here`) | Ashford, 2 days (`near`) | the hill towns, 5 days (`far`) |
|---|---|---|---|---|
| the Red Hand beaten before a crowd: `defeated` 2, a notable subject (a bandit chief, by his title) +1, five or more saw it +1 | 4 (10 days) | 16 | 12 | 8 |
| the wolves driven off before the millers: `defeated` 2, six millers looking on, five or more onlookers +1 | 3 (5 days) | 12 | 9 | 6 |
| the miller's quest: `helped` 2, one saw it −1 | 1 (Millbrook only) | 4 | | |
| the reeve's quest: the same | 1 | 4 | | |
| **fame** | | **36: `known`** | **21: `heard_of`, named** | **0: `unknown`. Its two `far` tellings (8 and 6) would name the hero only if the first pass were `known`; it is 0, so they describe the hero and count for no one** |

Ten days out, only the Red Hand reaches, `distant`: the act, not the hero.

**The traits** are a closed list: `brave`, `deadly`, `cruel`, `merciful`, `outlaw`, `generous`, `helpful`,
`trustworthy`, `oathbreaker`, `liar`.

**Fame fades** (Q-415). Each word's share halves every 90 days, counted from the later of two days there: the first
arrival of a transmission at the word's current best band, and the first arrival of one naming the hero; until it is
under a tenth, then it counts no more. So the clock restarts only when the telling improves (a better band, or a name
newly known); a repeat, or a boast or crier that only adds weight, refreshes nothing. A person's own memories don't fade (Q-70).

**Lies and reputation** (Q-428). A lie counts like true word until it is found out, settlement by settlement:

1. a believed lie counts where it has arrived, as if it were true;
2. it is **exposed** in a settlement from the earliest of:
   - **for a false claim:** the claim's arrival at the deed's settlement (its release's, for a deed away from one),
     **only if the deed had witnesses who saw its actor** (they know who they saw; a deed nobody saw, only found,
     gives no one there grounds to doubt the claim); and the arrival of an `identified` transmission naming the true
     actor (on `main` the law records only the hero's acts, so this waits for others' crimes);
   - **for a made-up deed:** its arrival at its subject's **home** (`home`: where the person lives; a boss's or
     region master's region's settlements, from `ecology.master_region` or the definition's regions; the place
     itself), **only where the world's state there contradicts it**:
     - a **lethal** tale (`killed`, `finished`) about a person who is alive: being alive contradicts nothing else;
     - a **non-lethal** tale about a person (`defeated`, `spared`, `attacked`, `gave`, `helped`, `kept_word`,
       `broke_word`, `rescued`), only where the world's record of that person is complete, so that section 9 has already
       refused the tale as true where a word shows it and the subject knows it didn't happen. The record is complete
       for every person in a campaign begun with word (`records.upgraded` false, section 13), since every deed of the
       hero's since its start is a word, a record if nothing else (section 3). In a campaign upgraded from before
       word, deeds before the upgrade left no record, so it is complete only for a person the hero can't have dealt
       with before it: one who came into the world after the upgrade, not in `records.people_before` (everyone in
       the world's people at the upgrade, section 15): the people of a town peopled on the hero's first arrival
       (Q-25), a stranger met since, anyone a rule adds later. Where it isn't complete, such a tale is not exposed at
       home. Where someone lives, or which places the hero had visited, can't bound it: people follow routines away
       from home, strangers and roamers live nowhere, and the beaten keep no memory;
     - a region master said defeated whose `ecology.master_beaten` is false, or a creature boss whose bestiary
       `beaten` count is 0;
     - nothing else: a made-up deed about a group, a place, a creature kind with no beaten record, or a dead subject
       isn't exposed at home (a lethal tale about someone dead is refused or told as true, never told as a tale,
       section 9). People's memories are evidence of no deed, either way: they are partial (a beaten foe keeps none, section
       0) and capped.

     Those people know the wyrm still lives because it does;
   - **a failed check:** the settlement where the hero told the lie and failed (section 9), that day;
   - **for both:** the arrival there of the `lied` word about it (point 3);
3. there is **one** `lied` word per lie (`lie:<word>`), named, made on the lie's first exposure anywhere and released
   from that settlement. Its weight is the lie's, at least 2, so the truth can go as far as the lie did. On each later
   day the lie is exposed in another settlement on its own evidence (the first three triggers), where the `lied` word
   hasn't already arrived, the word's tick (or the tale's step, for a failed check) gives it an `exposed`
   transmission from there, so `liar` starts counting in each settlement from the day it arrives. Each settlement's
   own exposure is stored with its day (section 13);
4. a lie that arrives where it is already exposed is exposed on arrival;
5. from its exposure in a settlement, the lie no longer counts there at all; the journal keeps the deception and each
   place's exposure, with its day;
6. settlements neither has reached go on believing it. The hero can be a wyrm-slayer in the hills and a liar in the
   capital.

**A denial** is not a lie of its own and not a telling (sections 4, 9): it reaches only where the word it denies
already has, and there the word counts at half. A later transmission of that word (one started after the denial)
arriving there exposes the denial: from then the word counts in full again, and the denial's one `lied` word (`lie:deny:<word>`) is
made there, or gets an `exposed` transmission from there.

**What it changes** (Q-416):

- **Willingness.** A person met reads the hero's reputation at their settlement through their own values: a term in
  willingness from −2 to +2 (`heard_of`: at most ±1; `known` or `famous`: ±2). It is less than a referral (+3).
  Nothing is stored: as word arrives, fades or is exposed, the term moves.
- **Known on sight.** A new reader, `recognizes(simulation, person, day)`: true when the person has heard the hero's
  name (`knows_hero_name`), or the hero is `known` or `famous` at the settlement where the person is (else their
  home). The line writer and greetings read it. `knows_hero_name` and `hears_hero_name` are untouched, so a name
  heard while the hero is known by fame is still recorded, and stays when fame fades (Q-128).
- **What people say.** The line writer and the narrator are told the fame level and the traits in the world's
  words, and up to two words (section 6). The hero who asks what folk say of them is told the same: their name at the
  settlement, its traits, and up to two words told of them there (`reputation.talk_of_you`, 2026-12-22).
- **Everything else is the owners'.** Reputation doesn't move prices, standing, renown or warrants. Joining the
  party reads willingness (party.md, 1), so a recruit's choice reads reputation without anything new. A broker reads
  its own renown. The politics plan's renown isn't built; when it is, it stays its own tally of deeds, never reading
  fame, so nothing is counted twice.

**People judge by their own values** (Q-417). Each trait has a default sign (`brave`, `merciful`, `generous`,
`helpful`, `trustworthy` good; `cruel`, `outlaw`, `oathbreaker`, `liar` bad; `deadly` neither). A person's profile
values and temperament (real-people.md's closed lists) turn a trait's sign up, down or over: a person who values
strength takes `deadly` well; one who values peace takes it badly; a fence takes `outlaw` well. The table is the
rule's data, set in build step 3.

**Challengers** (Q-418). A `famous` hero, `deadly` or `brave`, may draw someone who wants to prove
themselves: an encounter kind (`challenger`, encounters.md), at most one a season. In the first release at the
owner's word (2026-12-17); as built, section 20.

## 8. Word about others

The world's people have no reputation of their own in this version: nothing reads one. Word about them is news
(a death, an office taken, a battle), told and heard as above, and read by the rules that own its subject:

- family's step reads deaths through `DEATH_CHANGES`, and kin learn person by person (family.md, 5);
- politics' legitimacy and blocs read nothing of word on `main`; reading word about a holder is later work, with
  politics' scandals and exposure (politics.md);
- a beat's facts become known when a telling that carries them is heard.

## 9. The hero's hand in it

A `word` reading in the hero's own words: telling at a place, to the people there. Each is a turn, decided by code,
with the reason in words when refused. Each makes a transmission (or, for a made-up deed, a word) from the hero's
settlement that day; none changes an existing word. Outside any settlement there is no one to tell, and each is
refused with that reason.

**Claim** (Q-419). "That was me": the hero names themselves as the actor of an unnamed word that has reached this
settlement, **whose act is one of the hero's kind of deeds** (the acts table's rows with traits; `fought` is never
unnamed and its source is politics, so it is never claimable) **and whose source is `seen`, `found` or `crime`**. The world's news (a `told` line, a battle, an office, a sitting, a
death by no named hand, a force move) can't be claimed: its actors are known or it has none, and nothing there could
expose the claim, so it is refused with the reason ("everyone knows whose banners those were").

- If its `actor` is the hero: a `claimed` transmission, named, `start_band` `near` (the hero's own account, section
  4). No check: it's true. Settlements that heard it unnamed hear the name when the claim reaches them, keeping the
  detail of whichever telling was better.
- If it isn't: a false claim, a lie (below), contradicting that word.

**Boast.** The hero tells a named deed of theirs grander: a `persuade` check (moderate); passed, a `boasted`
transmission from here with its weight + 1, `start_band` `near`, once per word and settlement, passed or failed
(`tried`). Failed, nothing else happens.

**Deny.** The hero denies a named, true word about them that has reached this settlement; their own lie can't be
denied (taking a lie back is later work). In this version no one but the hero tells lies, so the word denied is
true and the denial a lie: a `deceive` check; passed, a `denied` transmission
of that word from here, reaching only where the word already has (section 4), where it counts at half (section 7);
failed, the denial is exposed here, and its `lied` word (`lie:deny:<word>`) is made, or gets an `exposed`
transmission from here.

**Lies** (Q-419). A false claim or a made-up deed ("I slew the wyrm of Kessel Fen") is a `deceive` check. A made-up
deed is held to what code can check:

- **the hero's own words first:** the subject the hero names is resolved against the `subjects` of the hero's words
  before anything else, so a deed against someone no longer in the world (a wayside stranger beaten and gone, the
  dead) is found and told as it happened (below);
- then its act from the closed list of the hero's deeds, and its subject an existing person, group, creature kind or
  place the hero names; anything else is refused with the reason;
- its weight by code: the act's base weight and the notability bonus, no witnesses' bonus;
- its `home`: the subject's home settlement, for exposure (section 7);
- the model only phrases what the hero said; it proposes no act, subject or weight;
- **a tale about someone else's deed is a claim.** Where a word already holds the tale's subject with the same act,
  or, for a lethal tale (`killed`, `finished`), the subject's death word (`death:<person>`, any act), and that word's
  actor isn't the hero, the tale is a claim of that word: refused where a claim on it would be (a death by no named
  hand, the world's news), and otherwise a false claim, exposed as one (section 7). So "I killed X", for an X who
  died of something else, is refused, never a tale believed for ever;
- **the dead are checked by the world.** A lethal tale about a person `dead` in the world (`reducer.py:1612-1615,
  1684-1686`) is told as true where a death word with the hero as its actor holds them. Otherwise:
  - a person already dead at the upgrade (`records.dead_before`, section 13): `PersonFinished` and `CompanionDied`
    record no killer, so the engine can't know who killed them. The tale is refused as old news ("that's long
    talked out", in the world's words), saying nothing either way, whether the hero did it or not;
  - a person who died after `records.day`, when every death makes a word: refused ("they died, but not by your
    hand"), since the world's record says so;
- **a true deed isn't a tale.** Where the world's record shows it, the turn tells it as it happened instead: a
  carry of the hero's own deed (named, `near`), or a claim where it reached here unnamed. The world's record is:
  - a true word with the hero as actor, the same act, and the tale's subject among its `subjects`, released or only
    a record (section 3): since every deed of the hero's is a word, this covers every deed done since the
    campaign's word began, and every foe of a fight with several, the yielded among them. For `defeated` a person,
    a `spared` or `finished` word of the same person is a record too: a foe who yielded was beaten;
  - for `defeated` a creature kind, the bestiary's `beaten` count, or `ecology.master_beaten` for a region master,
    which also cover deeds done before an upgrade.

  People's memories are not the record (section 7). A true deed the bestiary or the master record shows but no word
  holds (done before the upgrade) becomes a word of the hero's, `own:<act>:<subject>`, released here, named,
  `start_band` `near`, at the act's base weight and notability, no witnesses' bonus.

The check is hard where a witness of the truth is in the settlement that day, very hard where the hero is known
there as a `liar`, moderate otherwise. Passed: a word with `true: false` (and `contradicts`, for a false claim),
released from here with the hero as teller. Failed: the word is made but never released, and the lie is exposed here
(section 7): its `lied` word is made, or gets an `exposed` transmission from here.

**Once per story.** A false claim is one word per word it contradicts (`claim:<word>`), and a made-up deed one word
per act and subject (`tale:<act>:<subject>`), whoever hears it. Telling the same story in a settlement it hasn't
reached is a new transmission of that word, as carrying is; telling it again where it has already arrived is
refused ("they've heard that one"). A repeated lie never makes a second word, so it never counts twice toward fame. Telling it where it is exposed (a
failed check's settlement included) is refused too. A telling in a new settlement is a `retold` transmission, named,
at the lie's weight, `start_band` `near`. A passed lie's first release starts at `near` too: a lie is never told
better than the truth would be by its own teller.

**Carry** (Q-421):

- **telling it themselves:** passing on word they heard, in a settlement it hasn't reached, makes a `carried`
  transmission from there, at the hero's best telling (`start_band`) and the word's release weight;
- **telling a deed of their own** the same way is a `carried` transmission at `near`, the hero's own account
  (section 4), never `here`: a hero who rides from town to town telling of the Red Hand is believed, but as a
  first-hand boast is, at three quarters of what the witnesses' own town gives it. A boast (above) adds weight, never
  a better band;
- **paying a crier** (a herald, a bard, a newsfeed, in the world's words), where the settlement has one: a `crier`
  transmission of a word that has reached here, at this settlement's telling, with weight + 1 and its days halved
  (after any means of word's divisor, rounded up, at least 1), once per word and settlement (read from its
  transmissions). The price is the economy's, by weight. The halving speeds its arrivals; its bands are read from
  the days before the halving (section 5). Boasts and criers never stack: a word's transmissions are never more than
  1 over its first transmission's weight, nor above 5, and fame counts each word once, by its best telling.

**Silence is crime's** (Q-422). Keeping witnesses quiet is crime's mechanic, with crime's terms (crime-and-law.md,
the noticers' table). Every noticer decides at the act (`ActCommitted.decisions`): `quiet`, hush money (`hush`),
`report_later`, and for a theft's victim also `ask_back` or `let_go`; in an attack or a finishing done in the open,
the victim decides nothing (`acts.seen_by_all`). What stays open afterwards is only the carrying out: a hush until
its day's turn-over, a report until its due minute, an `ask_back`, a noticer set aside as `gone`.

Word asks crime one question, through one predicate, `report_due(simulation, act)`: is a report still due or made?
It is a new public function of crime's, built from the restitution rule's private test (`record._due_reports`) and
replacing it there, so crime keeps one predicate. Unlike that test, it reads a hush's status in the law book, so a
paid hush is not due before the next law tick marks it done; it counts the owner's own decision; and it treats an
act already identified (an `arrest` or a `call` at the act) or reported as made. Then:

- an offence's word is **held** while that answer can still change: while a hush is open or an `ask_back` is
  unanswered, at the day's turn-over at the latest. An `ask_back` met after the turn-over still closes crime's case
  as returned, but the word is already out: people talked before the thing came back;
- when no report is due, the word is struck (`WordHushed`) and reaches nowhere: it stays a record (section 3);
- otherwise it is released, dated by the day the answer settled, and the report's identification later adds its
  `identified` transmission;
- **an attack's living victim talks.** Crime leaves the victim of an attack out of its noticers (`acts.seen_by_all`),
  and nothing in crime can quiet them. So an attack (`attack:` key) whose victim is alive and awake is released
  whatever the noticers decided, the victim counting toward its weight and naming (section 3); a hush keeps only the
  noticers' part quiet, and is no use against the victim. A killing's victim tells nothing: its word is
  `death:<person>`, held and struck by crime's answer like any offence's, or a record until found;
- an offence with no noticers and no living victim to talk is a record until it is found (below);
- **found later:** a struck or unseen offence that crime's discovery finds (`crime/discover.py`: the household finds
  the forced lock, someone finds the body) gets a `found` transmission from its settlement, named for no one,
  through the maker. A struck word is re-released this way, never made a second time; a killing's discovery uses
  its `death:<person>` key. So silence keeps the hero's name out of it, and a body or a forced lock still gets
  talked about when someone finds it;
- **memories stay:** each witness still remembers what they saw;
- a deed that isn't an offence can't be hushed in this version.

**Spreading word about others** (Q-420): passing on what was heard, yes; telling a person's secret or slandering
them is later work, with politics' scandals.

**Children** (family.md, section 4). No tale names a child as the subject of a harmful act, and no word records a
harm to one (there is none: the reducer refuses it).

## 10. The world's word

Every source of rumours today becomes a source of word (Q-423). Each calls the maker where it calls `spread` today,
in its own step (a tick, a fold, a consequence), and hears it in that step where it hears today:

| Source | Released at | Weight | Change from today |
|---|---|---|---|
| a goal's beat (`routines.py`) | the beat's places | the beat's `reach`, default 2 | travels beyond its places, by weight |
| the game master's rumour (`fold_rumour`) | its place | 1, or the weight the game master gives (at most 3) | the same by default |
| an area's rumour (`inventions.py`) | the area's places | 1 | none |
| a broker's floor talk (`brokers/board.py`) | the broker's places | 1 | none |
| a main-story force move (`arc/clock.py`) | the hero's settlement, as today; away from one, the nearest by open path (section 3), on the move's day | 4 | its pacing unchanged: known at once, its fact known at once, the story card and narrator as today; then it travels outward like any word |
| a crime found (`crime/discover.py`, the law's tick) | its settlement | the act's | travels by weight, unnamed |
| a death (`DEATH_CHANGES`) | where it happened (section 3 for a death away from a settlement) | `died`'s 1, +notability; a `finished` or `killed` death the act's 3, as a deed | new |
| a broker's notable job done (guilds-and-fixers.md) | the broker's settlement | 2 | new; renown stays the broker's |
| a sitting's announcement (`politics/day.py`, `SittingAnnounced`) | the polity's seat | 2 | new as word; politics' own line stays as is |
| a sitting's outcome (`PolicyDecided`, `PolicyVetoed`, or a matter rejected or with nothing to answer it), one word a sitting | the polity's seat | 2; a sovereign polity's 3 | new as word |
| a challenge resolved (`ChallengeResolved`): an uprising, a coup, a vote of no confidence | the polity's seat | 3 failed, 4 succeeded | new as word |
| an office taken or lost in politics' close (`OfficeFilled`, a challenge's `vacated` and `installed`); the hero's own `serve` is a deed (section 3) | the polity's seat | 3; a sovereign polity's ruler 4 | new |
| a war declared (`WarMoved`, a new war) | each side's seat | 4 | new as word |
| a battle, a siege laid, a place occupied or liberated (`war.day`'s events: `battle`, `besieged`, `occupied`, `liberated`) | the battle's or the place's settlement | 3; an occupation 4 | new as word |
| the hero's part in a battle (a scene on `HeroPoliticsMoved`'s `battle`, or a tactic the hero ordered a force they command, `war.tactic_of`; never commanding alone; section 3) | the battle's settlement | `fought`'s 3, +1 for five or more (always) | new |
| family's events, when built | the wedding's place, the home | 1 | new |

A beat's author may still name places, `told_at`: they decide where the word starts (their settlements are its
origins) and where the hero hears it by being there when it happens. Once word has arrived in a settlement, the
whole settlement shares it; there is no gossip within a town.

**A source's place outside any settlement** (a beat's wild site, the game master's road, an area's ruin) starts its
word at the nearest settlement by open path, on the source's day plus that path's days (at least 1), as a deed away
from a settlement does (section 3). A settlement reached from several of a source's places takes one transmission,
the earliest. With no settlement within reach of its weight, the word is heard only by being there.

**Force moves keep the main story's pacing** (Q-423). A move is the story's own way of telling the player that a
force acted (main-story.md), and the story card and the narrator show it at once. Delaying it would change decided
main-story behaviour, and could leave a story quest waiting on a fact the hero is too far away to hear. So a move is
word released where the hero is, known there at once, and travelling outward from there; making moves happen at a
place and arrive late is a question for the main story, later.

**Politics' news** (Q-423, Q-430). Politics' close (`politics/day.close`, in the day scheduler) calls the maker for
each announcement, sitting's outcome, challenge, office, declaration and war event it makes, released where it
happens, as the table says, and travelling by weight. The keys carry the close's day, so a turn that crosses several
midnights makes each day's once. Three things stay politics' own:

- **its lines:** what politics tells the hero today stays as it is. Its announcements, outcomes and challenges reach
  the hero anywhere in the polity's ground (`day._here`, the sovereign of the hero's place), "Word is posted: …", a
  polity's own notice; its war events where they happen. These lines **mark nothing heard**: the hero hears
  politics' word as any word, once it has reached their settlement (being there, asked, paid, overheard). So the
  posted notice and the talk of the town can differ by a day or two in a polity's far towns, as notices and talk do;
- **a ruler's messengers:** for a polity the hero rules, politics' "A messenger rides in: …" brings its announcements
  and challenges, a war declared on it, and the war's events in its ground (all four `WAR_WORDS` kinds: a battle, a
  siege laid, a place occupied or liberated) the same day, wherever the hero is
  (`day.py:201-212, 235-242, 255-260, 268-297`; a sitting's outcome is decided at the court and announced at the
  sitting). That is a decided behaviour, like force moves' pacing, and the court can't wait on the road; it stays
  politics'. The messenger's line **does** mark the word heard (`how: messenger`), at `near` and named, without
  changing where the word has reached. Word to everyone else travels;
- **tellings:** proclamations and battle tellings (`politics/tellings.py`) stay politics' checked proposals; they
  phrase a moment the hero is near, and are never a word's telling.

Politics reads nothing of word in this version: legitimacy, blocs and allegiance move by politics' own rules.

**Other news that stays its owners'** (Q-423):

- **the economy's price news:** caravans carry the word of their origin's prices to the market they reach
  (world-economy.md, 17), with its age and teller, kept 60 days. It is word carried by travellers, which this
  version leaves out for everyone else, and it is the economy's: it isn't moved into `word`;
- **the causal runtime's "Word comes"** (`world_tick._word`): a pressure turning, told to the hero at once. It stays
  as it is in this version; making a pressure's turns word that travels from its region is later work, with the
  pressures' own owner.

## 11. Settings

**None in this version** (Q-427). The settings' world activity already governs how much the world does, and so how
much word it makes.

## 12. Authoring and the World Forge

- **A world's words for word:** fame levels, traits, the crier, and the means of word, in its play sections (as the
  brokers' `words` are), with era kits giving defaults; no world's names in the engine.
- **A beat's `reach`** (1 to 5), `told_at`, and each fact's `told_to` band, in the bundle and the editor's goals
  page.
- **A notable person:** `notable: true` on a world person, for weight, where their title doesn't already say it.
- **The means of word**, new data by era: travel-modes.md's era kits (`rules/eras.py`, the era decided at launch)
  have no means of word on `main`, so this note adds one per era as the default (none before the industrial era;
  a telegraph's network in the industrial; a world-wide feed in the modern and future eras; none after a collapse,
  first values), and a world may set its own in its play sections. It has two properties: its **divisor** on days,
  and its **coverage**: every settlement (a world-wide newsfeed), or a network of named settlements (a line of
  messenger-bird lofts, a telegraph's stations), and whether it joins covered settlements no open route joins. The
  first build supports a world-wide means; the data allows a network.
- **The three bundles:** the starter town's crier, Aurelia's heralds, Vesper-9's feeds, in the author's words.

## 13. What is stored, owners and changes

**A new section, `word`, in `simulation_state`** (a new document version; keys named once in
`foundation/state/sections.py` and `access.py`; records keyed by id and kept in the document's key order). Every key
below, and every field of a word and a transmission (a lie's `true`, `contradicts` and `home` included), is in that
one version from the start, present and empty until its build step fills it (section 17):

- `records`: `{upgraded, day, people_before, dead_before}`: whether the campaign was upgraded from before word
  (false for one begun with it), the day deed records began, and, for an upgraded one, the ids of everyone in the
  world's people at the upgrade and of those already dead then; read by section 7's exposure of non-lethal tales
  and section 9's lethal tales about the dead;
- `words`: the words (section 3), each with its `transmissions` (section 4); a record has none;
- `held`: `{word id: {act_id, settlement, day, minute}}`, offences' words waiting on crime's answer (section 9): the
  act crime decides by, where the word would start, and the deed's day and minute;
- `due`: `{word id: [{settlement, day}]}`, releases scheduled for a later day: a deed away from a settlement on the
  day its witnesses reach the nearest one, a quest's word reaching its giver's settlement, a source's place outside
  any settlement (sections 3, 10). The daily tick releases each on its day and removes it;
- `heard`: `{word id: {band, named, day, settlement, how}}`, the best band and the naming the hero has heard, kept
  as two bests, with the latest improvement's day, settlement and how (section 6);
- `tried`: `{word id: [settlement]}`, where a boast was tried, passed or failed (a crier's once per settlement is
  read from the word's transmissions);
- `exposed`: `{lie word id: {settlement: day}}`, a denial's under `deny:<word id>`: each settlement where the lie was exposed on its own evidence, and
  the day; the one `lied` word has a transmission from each (an exposure by the `lied` word's arrival is read, not
  stored).

**Crime's law book** gains each case's `notice` (`{place: days}`, relative to each reader's base day, section 4),
written by crime's own change when the case first becomes known, and the predicate `report_due` (section 9).

`world.active_rumors` is moved into `words` by the upgrade (section 15). A lie's exposure elsewhere, fame and
tellings are readings over stored arrivals.

**Keeping it bounded** (Q-425). The world's word is dropped 60 days after its last transmission's last arrival,
**unless** the hero heard it, it is about the hero, or a kept lie contradicts it. A record (no transmissions, so no
last arrival) is kept for the campaign: a deed's is about the hero, and the rest are deaths (section 3). A source
word with no transmissions (a beat at a wild site or a rumour on a road with no settlement in reach, heard only by
being there, section 10) is neither: it is dropped 60 days after its day unless the hero heard it. Word about the hero is kept for the campaign, and reputation and exposure
read it. Since every deed is a word, a long campaign makes a few thousand: most are records of a few fields (id,
act, actor, subjects, place, day), and the released ones a few hundred with their transmissions, an amount the
document carries as it carries memories. Reputation is worked out once a turn per settlement asked for, and cached
for the turn.

**Owners:**

- **`rules/word/`**, a new package with its node in `scripts/rpg_system_map_data.py`:
  - `records.py`: **the one maker**: canonical keys, making words and transmissions, the helpers every source calls
    (replacing `rumours.spread`), hearing in the maker's step, and `DEATH_CHANGES` (section 3);
  - `travel.py`: `arrival_days` over open routes, weight, reach (crime's `word_days` moves here);
  - `telling.py`: bands, a settlement's best telling, the two-pass naming, facts by band;
  - `reputation.py`: the reading, traits, lies' exposure, the willingness term, `recognizes`;
  - `tales.py`: claim, boast, deny, lies, carry, crier;
  - `day.py`: the tick's two parts (below).
- **`PipelineMechanic` `word`** (the hero's acts): claim, boast, deny, lie, carry, crier. Its owner in
  `MECHANIC_OWNERS`, its changes in `CHANGE_WRITES`.
- **`CONSEQUENCE_OWNERS`: the word's deed step, last in `turn_consequences`, after `broker_outcomes`:** the hero's
  deeds (every one a word, released or a record), read from every change the turn has committed by then, `fought`
  excepted (section 3). Who was present comes in from `run.py`, captured after the resolution and before the world's
  tick by crime's `notice.present`, with the resolution's day and minute (section 3); `turn_consequences` gains that
  argument. The away path (`run.py:455-463`, ticks with no resolution) passes no presence, and the deed step still
  runs there: a promise that lapses while the hero is away settles as broken (`broke_word`), and its witness is the
  person it was made to, wherever they are.
- **`TICK_OWNERS`: `rules/word/day.py`, in the day scheduler (`world_tick`),** which reduces after every step, so
  each part reads what the steps before it changed, with no `pending`:
  - **in each segment, after the law's tick and the curfew** (`segment`): releasing or striking held word by
    `report_due`, dated by the day the answer settled, reading the law tick's `HushSettled`, `ReportMade` and
    `IncidentKnown` from the working copy; finding
    bodies no law recorded, by whose day brings them to the place in that segment;
  - **at each midnight, last in the day's turn-over** (`daily`), after politics' close (whose word, `fought`
    included, its own calls made) and the brokers' boards: releasing what `due` holds for the day; making `lied`
    words and `exposed` transmissions on exposure days; dropping old world word.
- **The sources** (routines, the game master's fold, inventions, the arc, crime's discovery, brokers, politics'
  close and war's day) call the maker's helpers in their own steps.
- **What stays with its owner:** `rules/rumours.py` becomes a thin reader over `word` (news here, telling) until its
  callers move; crime keeps its cases, noticers, hush money and the law's notice; family its kin news; people's
  memory its memories; standing, renown and warrants their owners'; the arc its pacing; politics its lines where the
  hero is, a ruler's messengers and its tellings; the economy its price news; the causal runtime its "Word comes".

**Changes:** `WordMade` (replaces `RumourSpread`), `WordReleased`, `WordTransmitted` (found, identified, carried,
claimed, boasted, crier, denied, retold, exposed), `WordHeard` (replaces `RumourHeard`; writes the journal), `WordHushed`, `LieExposed`, `BoastTried`,
`WordDropped`; the hero's knowing a fact stays `FactLearned`; crime's notice is written by crime's change when a
case becomes known.

**Seeds:** `word:blur:<word>:<settlement>`.

## 14. Owner decisions and questions (Q-408 to Q-430)

The last column says what must be settled before which build step (section 17). **All decided 2026-12-17 on the
recommendations below, Q-418 as "build now".**

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-408 | **Events and transmissions.** *(Revised.)* One word per event, never changed once made, its `actor` the truth (a lie's, the hero it names, its falsehood kept by `true`); each occasion it enters circulation a transmission with its own origin, day, weight, naming and reach; one maker; settlements share knowledge, people don't gossip one to one? | Yes. | step 1 (must settle) |
| Q-409 | **Fixed when told.** *(Revised.)* Each transmission's arrivals worked out once, when it starts, and stored; crime's notice stored per case when it first becomes known, as days relative to each reader's base day, read by `open_offences` (from identification) and stolen goods (from `known_day`); existing cases keep today's figures? | Yes. It matches family's due days (family.md, Q-389). | step 1 (must settle) |
| Q-410 | **Canonical events and the hero's deeds.** *(Revised.)* One key per occurrence (a death is `death:<person>`, once; a source that can recur keys by its day); a fight won is `defeated`, `killed` only when a death change names a killer; deeds made by the last consequence step from every change the turn committed, with who was present captured after the resolution and before the world's tick (crime's `notice.present`), dated by the resolution; **every deed of the hero's a word, a record never released where no one outside the party saw it or no settlement is in reach**; witnesses: crime's noticers, an attack's victim, a quest's giver, a promise's person, those present, each person once, **a person subject among them (a foe beaten saw it)**; **a quest done away from its giver released at the giver's settlement when word would get there**; an unseen death a record until found; a deed away from a settlement released at the nearest one when its witnesses would get there; **war's battles, sieges, occupations and liberations (`war:<kind>:<place>:<day>`) and politics' offices (`office:<act>:<polity>:<office>:<holder>:<day>`) as acts now, and the hero's part in a battle a deed, `fought:<place>:<record day>`, made by politics' close, named when the hero commands or rules a side**; `DEATH_CHANGES` defined by word's maker until family is built; `base_weight` per act? | Yes. | step 1 for the keys (must settle); step 2 for deeds |
| Q-411 | **Named or described.** Named where a witness knew the hero's name, the hero is known there, or they gave it; else described, counting toward no reputation until identified or claimed? | Yes. | step 2 |
| Q-412 | **Reach and paths.** *(Revised.)* Weight sets how far (1: the settlement; 2: 2 days; 3: 5; 4: 10; 5: 30); the quickest path over the travel graph's edges (one per route each way it runs, one-way routes honoured) open by `road_open` (every way a route carries, `road`, `track`, `water` and `air`, and never the hero's permits, `access=False`), their row's `status`, and no siege at either end, sets when: 0 days within a settlement, at least 1 to any other, a settlement's days the least over its places; a settlement is `land.settlement`'s unit, so two districts of one city are a day apart even under a feed; creature danger doesn't stop talk; no open path, no arrival, unless the world's means of word covers both (a divisor and a coverage, world-wide or a network, defaulted by era)? | Yes, as first values. | step 1 (must settle) |
| Q-413 | **Telling changes it.** *(Revised.)* Bands by each transmission's distance from its origin and its teller's best; a settlement's detail from its best transmission, its naming from any transmission that names the actor at a band that keeps names; names dropped, numbers grown and details lost by code, one seeded roll for growing; two passes for naming far away? | Yes. The model never writes a version. | step 2 |
| Q-414 | **Reputation as a reading.** *(Revised.)* Fame and up to three traits per settlement from the words whose actor is the hero (never only its subject) that have reached it named, each word once by its best transmission; traits shown from `heard_of`; one deed rarely makes the hero known; nothing stored or written to trust, standing, renown or the names list? | Yes. | step 3 (must settle) |
| Q-415 | **Fame fades.** *(Revised.)* Each word's share halves every 90 days from the later of its current band's and its name's first arrival there, restarted only by a better telling, never by a repeat or added weight; people's own memories don't fade? | Yes. | step 3 |
| Q-416 | **What reputation changes.** *(Revised.)* A willingness term of ±2 at most (less than a referral); known on sight from `known` through a new reader, `recognizes`, leaving the names list as Q-128 has it; the line writer and narrator told; no prices, standing or renown? | Yes. | step 3 |
| Q-417 | **People judge by their values.** A trait's sign per person from their profile's values and temperament? | Yes. | step 3 |
| Q-418 | **Challengers.** A `famous` hero, `deadly` or `brave`, meets at most one challenger a season? | Yes, later: not in the first release. **Decided: build now** (owner, 2026-12-17). | step 6 |
| Q-419 | **The hero's tales.** *(Revised.)* Claim (true: no check), boast (one try per word and settlement), deny (a true word only; a lie in this version), and made-up deeds held to a closed act, an existing subject and a weight by code, each a transmission or word from the hero's settlement; one word per story (`claim:<word>`, `tale:<act>:<subject>`), a repeat where it has arrived or is exposed refused; a tale the world's record shows true told as it happened instead, **that record being the hero's words (records included) and, for creatures, the bestiary and the masters, never memories**; **a claim only on a word of the hero's kind of deed from `seen`, `found` or `crime`, never on the world's news**; **a tale matching someone else's word (the same act and subject, or a lethal tale and the subject's death word) a claim of that word; the dead checked by the world: a lethal tale told as true where the hero's death word holds them, refused as old news for one dead before the upgrade, refused as false for one dead since**; **everything the hero tells of their own deeds and tales starting at `near`, the hero's own account**; none outside a settlement? | Yes. | step 4 |
| Q-420 | **Word about others.** Passing on what was heard, yes; telling a person's secret or slandering them later, with politics' scandals? | Yes, later. | step 4 |
| Q-421 | **Carrying word.** *(Revised.)* The hero passing word on, at their best telling, **and a deed of their own at `near`, never `here`, so self-telling is never better than the witnesses' own town**; a paid crier adding 1 to weight and halving the days, once per word and settlement; boasts and criers never more than 1 over the first transmission's weight, nor above 5; a crier speeding arrival without freshening the band; all transmissions? | Yes. | step 4 |
| Q-422 | **Silence is crime's.** *(Revised.)* Through crime's one predicate, `report_due`: an offence's word held while a hush or an `ask_back` is open, struck (a record) when no report is due, released dated by the day the answer settled; **an attack's living victim, whom crime leaves out of its noticers, talks, so an attack's word is released whatever the noticers decided**; a struck or unseen offence found later by crime's discovery talked of unnamed (a `found` transmission); memories kept; no hush for deeds that aren't offences in this version? | Yes. | step 2 (must settle) |
| Q-423 | **The world's word.** *(Revised.)* Beats, the game master, areas, the brokers' floor, crimes found, deaths, brokers' jobs, **politics' announcements, decisions, challenges, offices and declarations and war's events (built)**, then family, all as word through the maker; force moves keep today's pacing (known at once where the hero is) and travel outward from there; making them arrive late is a later question for the main story; **politics keeps its lines (posted across the polity's ground, marking nothing heard), a ruler's same-day messengers (marking the word heard) and its tellings; a sitting's outcome one word; the economy's caravan price news and the causal runtime's "Word comes" stay their owners'**? | Yes. | step 5 |
| Q-424 | **Hearing.** *(Revised.)* Everyone in a settlement shares what has reached it, latecomers included; `told_at` only sets where word starts; travellers don't carry word *(revised 2026-12-17 by Q-444 to Q-448, living-world.md: caravans, people moved by a beat or the game master, and travellers on the road bring word to one settlement)*; the hero keeps the best band and whether they've heard who did it, **and how (asked, paid, there, overheard, a ruler's messenger)**, a better band or a name updating the journal and its facts; told with its age; **overhearing (ambient-talk.md) a way of hearing, its `the_hero` topic reading the same reputation**? | Yes. | step 1 |
| Q-425 | **Keeping it bounded.** *(Revised.)* The world's word dropped 60 days after its last arrival, unless the hero heard it, it is about the hero, or a kept lie contradicts it? | Yes. | step 1 |
| Q-426 | **The old social simulation.** `world/social`'s rumour and reputation classes, used only by the creator's previews: left as they are, never extended? | Yes. Deleting them belongs to a cleanup of the creator's previews. | |
| Q-427 | **Settings.** None in this version; world activity governs how much word the world makes? | Yes. | |
| Q-428 | **Lies and reputation.** *(Revised.)* A believed lie counts where it has arrived; a false claim exposed where its deed happened only if its witnesses saw the actor, or where its true actor is identified; a made-up deed where its subject's home hears it only if the world's state there contradicts it (a lethal tale about a person alive; a non-lethal tale about a person only where the record of that person is complete: always in a campaign begun with word, and in an upgraded one for a person who came into the world after the upgrade (not in `records.people_before`); a creature boss or master not beaten; memories evidence of nothing); a lethal tale about someone dead told as true where the hero's death word holds them, refused as old news for one dead before the upgrade, and refused as false for one dead since; a failed check where it was told; both where the `lied` word arrives; exposure stored per settlement, one `lied` word, at the lie's weight (at least 2), with a transmission from each place that exposed it on its own evidence; exposed, it stops counting there and `liar` starts; elsewhere it is still believed; a denial exposed by a later telling of what it denies? | Yes. | step 4 (must settle) |
| Q-429 | **What a telling makes known.** Each fact survives to a band (`near` by default, an author may set it); a telling makes known only the facts its band carries? | Yes. | step 2 (must settle) |
| Q-430 | **Messengers.** *(Revised.)* Where no open path joins them, the law's notice and family's news still arrive after 3 days (today's `NO_ROUTE_DAYS`), while public word doesn't; **a ruler's own messengers stay politics', the same day wherever the ruler is, for their polity's announcements and challenges, a war declared on it and the war's events in its ground (a battle, a siege laid, a place occupied or liberated) (politics.md, step 9)**; **a besieged town hears and says nothing by road until the siege lifts, while the law's and family's messengers still arrive after 3 days**? | Yes, until a world's travel kit names its means. | step 1 |

**To tune through the playthrough and balance suites, not decide:** base weights, reach days, the fame formula and
its levels, the fading, the trait threshold, the willingness term, the crier's price.

## 15. The upgrade

A new document version, after politics' 50 (`session/campaign_state.CURRENT_SCHEMA_VERSION`; whichever plan lands
first takes the next number). The upgrade:

- moves each `world.active_rumors` group (copies sharing a stem) into one word: `act: told`, its source, its text and
  text id, and **one `release` transmission per settlement that held a copy**, each from that settlement, on the
  upgrade day, reaching only itself (day 0); a copy held only at a place in no settlement goes to the nearest
  settlement by open path, at day 0. Knowledge is kept at settlement grain: a copy at one building becomes known to
  its whole town, and a copy at a road or ruin to the nearest town; nothing travels further. The hero's `heard`, for
  a rumour any copy of which was heard (`rumours.tell` marks every copy of its stem): band `here`, `named` false, the
  upgrade day, the settlement of its first copy, and `how` `asked`;
- keeps an area's or a beat's places as `told_at`;
- changes no one's knowledge: a fact known stays known;
- makes no word for the past: deeds already done stay in memories, and fame starts at 0; sets `records` to
  `{upgraded: true, day: the upgrade's day, people_before: the ids of every person in the world's people,
  dead_before: those of them already dead}`, so a non-lethal tale about a person who was already in the world is not
  exposed at home, and one about a person who came into it later is (section 7); deaths before the upgrade make no
  word, and a lethal tale about someone dead before it is refused as old news, never as false (section 9);
- gives each open crime case a `notice` from today's figures (`word_days` over `route_minutes`: every route two-way,
  60 minutes where a time can't be read, as days relative to each reader's base), so no warrant already known
  somewhere stops being known, or starts; cases known after the upgrade take `arrival_days`' figures over the travel
  graph, which can differ (one-way routes, exact minutes, sieges).

## 16. Gates

**Unit tests:**

- **events:** each canonical key; a repeatable source's second occurrence a new word, never refused as a duplicate; a death once, as `finished` or `died` (and `killed` with a death change naming a
  killer); a duplicate refused by the maker; a gift's keys within one minute; `spared` from `YieldedSettled`.
- **deeds:** who was present captured after the resolution and before the world's tick, awake by crime's test,
  wayside strangers counted before they leave, so people the tick moves on still count and a turn crossing midnight
  dates the deed by the resolution's day; the deed step last, seeing a quest done, a foe let go and a promise settled
  made by the steps before it; an offence's witnesses from crime's noticers, an attack's victim among them, a
  quest's from its giver wherever they are; a deed seen only by the party, or out of every settlement's reach, a
  record with no transmissions; the hero's `serve` made by the deed step; a deed on a road released
  at the nearest settlement on its witnesses' day; named or described by each condition; the notability bonus never
  added to a creature boss's or region master's `defeated`, and a titled person's `defeated` taking it; a giver who is also present counted once toward five; a beaten
  person counted as a witness, a lone bandit beaten making a weight-1 word; a quest done away from its giver released
  at the giver's settlement on the day word would get there (from `due`), and at once at the hero's when someone
  there saw it; the hero's part in a battle made by politics' close as `fought:<place>:<d>`, whichever side won, once
  though `war.hero_at` reads it on two days; a tactic ordered for a commanded force (`war.tactic_of`) making it,
  named, keyed by the `tactic_day`; a ruler's host fighting with no order and the hero elsewhere making none;
  `fought` never made by the deed step; a fight against three foes one word with three `subjects`, its weight from the
  most notable; a fight won by surrender, its yielded foes among its `subjects`; five foes beaten with no onlookers
  getting no crowd +1; a lapsed promise on the away path made a `broke_word` word; every record kept for the
  campaign, a companion's death only the party saw included; a quest's giver no open path reaches getting no release; war's events keyed
  `war:<kind>:<place>:<day>`, `besieged` as `siege`; a challenge that empties and fills one office making two
  office words; `DEATH_CHANGES` holding `PersonFinished` and `CompanionDied`.
- **travel:** `arrival_days` 0 within a settlement and at least 1 to any other; a settlement's days the least over
  its places; over one route, over a path of several; a route closed by flags,
  by season and by `status` left out; creature danger not closing it; a `water` route (a ferry, a sea lane) and an
  `air` route carrying word; a route that `requires` a permit carrying word whether or not the hero holds it; a
  one-way route carrying word one way only; a route's minutes from `ways.minutes_of`; a besieged place hearing nothing
  by road and the law's notice still reaching it after 3 days; no open path, no arrival; `messengers=True`
  giving 3 days; a means of word dividing positive days only, joining unrouted settlements it covers, and leaving uncovered ones
  alone; reach after the divisor;
  arrivals unchanged when a road later closes or opens; two districts of one city at least a day apart; a
  source's place outside any settlement released at the nearest one; a crier's halving after the means' divisor.
- **transmissions:** a carried word's band from the hero's best telling and its distance from the new origin, its
  age from the event; a claim, a boast, a denial and a crier as transmissions, each kind's naming (a denial never naming); a failed
  boast not tried again in that settlement; the word itself never changed; every transmission of the hero's own
  account (a claim, a boast, a carry of their own deed, a retold lie, a lie's release, an `own:` word) starting at
  `near`, so a self-carried deed gives three quarters of its witnesses' town's fame, never all of it; a carry of the
  hero's own deed named; a source word's naming (a battle names its polities, a `told` word no one); a crier's
  arrivals halved while its bands read the unhalved days.
- **crime on word:** the notice stored when a case first becomes known, for settlements and outside places, as
  relative days; read by `open_offences` from identification and `goods.known_at` from `known_day` (an anonymous
  incident identified later not known everywhere at once); a later settlement reading 3 days; a road closed after the case not delaying
  it; the upgrade keeping today's figures; settling still settling everywhere at once.
- **silence:** `report_due` for each noticers' table row; a held offence released when a report is due; struck when
  none is; held while a hush or an `ask_back` is open, a hush lapsing at the turn-over releasing it; an open attack's
  victim deciding nothing; `report_due` counting a paid hush before the tick marks it, the owner's decision, and an
  identification at the act; an offence with no noticers and no living victim a record until found; a struck break-in found by
  discovery and re-released unnamed under its own key, never a second word; an unseen killing found under
  `death:<person>`; a body no law recorded found by the word's tick; an `ask_back` met after the turn-over closing
  the case while the word stays out; memories kept; a held word released dated by the day its answer settled; an
  assault one word under `attack:`, never also `crime:`; an attack whose only witness is its living victim
  released, and a paid hush not keeping it quiet; a struck word kept as a record.
- **the tick:** the segment part seeing the law tick's `HushSettled`, `ReportMade` and `IncidentKnown` of the same
  segment from the scheduler's working copy; the daily part running last in the day's turn-over, after politics'
  close, once per midnight crossed; a turn crossing three midnights giving the word that three one-day turns would.
- **telling:** each band; the best transmission giving band and weight; a later named claim naming the hero where a
  fuller unnamed telling arrived first; a named transmission arriving `far` naming no one where the hero isn't
  `known`; the two-pass naming; the roll only
  in `far`; facts by band and an author's `told_to`; the word's truth never in what a place tells.
- **hearing:** a latecomer sharing a settlement's word; news by notability then age, two at a time, better tellings
  offered again; paid information; a source's word heard in its own step; the best telling kept, a better band or a
  newly heard name updating the journal and making its facts known; a named `near` telling after an unnamed `here`
  one keeping `here` and adding the name; a person outside any settlement sharing their home settlement's word;
  `how` kept with the latest improvement; a ruler's messenger marking the word heard (`messenger`) without moving
  its reach; overheard news (when ambient talk is built) heard as `overheard`.
- **reputation:** fame and traits from word that arrived, each word once; an attack on the hero making no trait;
  fading from the current telling's arrival, restarted by a better telling and not by a repeat or a boast that only adds weight; a believed lie counting; traits hidden below `heard_of`; section 7's
  table exactly (Millbrook 36, Ashford 21, the hill towns unnamed); fading; the willingness term by a person's
  values, never above ±2; `recognizes` from `known`, the names list untouched.
- **lies:** a false claim exposed where its deed happened when it had witnesses, and not when it was only found; by
  an identification; a made-up deed not exposed at a home whose state doesn't contradict it; two settlements exposing
  one lie on their own evidence, each stored with its day, the one `lied` word with a transmission from each; a
  repeated lie refused where it has arrived and carried as a transmission elsewhere, never a second word; a made-up deed exposed at its
  subject's home; the `lied` word made once, at the first exposure, and travelling; a lie arriving where it is
  exposed; no longer counting there, `liar` counting from that day; still believed where neither has arrived; a
  denial's half count and its exposure by a later telling; a failed check; a failed check exposing the lie where it was told, a later passed telling elsewhere making no second `lied`
  word, a retelling refused where exposed; the `lied` word at the lie's weight, reaching as far; a made-up deed
  exposed at home by a living subject of a lethal tale or an unbeaten creature boss or master; a true deed refused as
  a tale and told as it happened; a true defeat or sparing of a person seen only by the party told as a carry of its
  record word, never a tale and never exposed; a made-up non-lethal tale about a living person exposed at home in a
  campaign begun with word; in an upgraded one, exposed at home for a person who came into the world after the
  upgrade, and not exposed for one in `records.people_before`, wherever they live or roam; no memory ever read as
  evidence of a deed; "I beat bandit B" true of a fight with three bandits, B among the record's `subjects`, told as
  it happened, and "I defeated B" true where B yielded and was spared; "I killed X", X dead by another cause,
  refused as a claim of X's death word; "I killed X", X dead before the upgrade (`dead_before`), refused as old news
  whether the hero did it or not, never with "not by your hand"; a wayside stranger beaten and gone from the world,
  told as it happened from the record's `subjects`, never refused for not existing; a source word with no
  transmissions dropped 60 days after its day unless heard; "I killed X" where the hero's death word holds X told as true; a lethal tale about a living person exposed at home; a true creature kill from
  before the upgrade, shown only by the bestiary, told as an `own:` word; a claim on a battle, an office, a sitting or
  a `told` word refused; a denial of the hero's own lie refused, a denial's `lied` word under `lie:deny:`; a
  made-up deed with an unknown subject
  refused.
- **sources:** each source through the maker, with its release and weight; a force move known at once and
  travelling outward; the brokers' floor talk; politics' announcement, decision, challenge, office and declaration
  and war's battle, siege, occupation and liberation as word from where they happen, each day's once over a turn of
  several midnights; a sitting's outcome (passed, vetoed, rejected, nothing to answer it) one word; politics' posted
  lines unchanged and marking nothing heard; a ruler's same-day messenger unchanged, for exactly what `main` sends it for (announcements, challenges, a war
  declared on the ruled polity, and all four war kinds in its ground),
  marking the word heard as `messenger`; proclamations and battle tellings unchanged; the economy's caravan
  price news and the causal runtime's "Word comes" unchanged.
- **bounds:** world word dropped after 60 days; word the hero heard, word about the hero, and word a kept lie
  contradicts, kept.
- **the upgrade:** a campaign with rumours, heard and not, a rumour held at three settlements becoming one word with
  three day-0 transmissions, and a copy held only at a road going to the nearest settlement; `records` set upgraded,
  with the upgrade's day and `people_before` every person in the world then; one with an open crime case, its warrants unchanged, its notice from `word_days`' figures; one
  with a past force move; one with none.

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A deed travels: section 1's deeds around Millbrook; Millbrook `known` and the smith naming the hero; Ashford
   `heard_of`, named, two days later (not one); the hill towns describing the hero; a road to Ashford closed after the
   release doesn't delay it; a valley no open route joins never hears it.
2. An unnamed deed claimed: the barge burned unseen, found, claimed in a tavern a week later, named from there on,
   told fresh in the tavern and a week old.
3. Hearing better: word heard `far`, then properly at its place; the journal filled in, its facts known.
4. The same deed judged by two people of opposite values.
5. Fame fading: no deeds for two seasons; the level falls a step.
6. A lie: told and failed; told and passed, celebrated in three towns, exposed at the fen villages, the `lied` word
   reaching the capital, still believed in the hills.
7. A crier: word reaching the villages in half the days.
8. Silence bought: a break-in seen by a trusting dockhand and a greedy porter; the hush paid; no one in town hears who
   did it, both remember, and the owner's finding the lock next morning is talked of unnamed. A second run leaves the
   hush unpaid, and the town hears the hero's name.
9. A force move: known at once where the hero is, as today; heard in the next town days later.
10. Crime on word: a case's notice reaching the law's other town on the stored day; a stolen thing recognized there
    from that day.
11. A world with no word sources, played: the golden unchanged except the document version and the moved rumours.
12. War as word: a battle between two polities heard in a town four days away, four days later; the hero who
    commanded a host in it heard of by name in the next town; a ruler away from their seat told by messenger the same
    day of a battle in their ground, as today, and the town they stand in talking of it only when the word arrives.
13. Over water: an island town joined only by a sea lane hears a mainland deed on the lane's days.

**The published-world golden** changes at build steps 1 and 2, which land together (the section, the version, the
rumours moved, the deeds recorded), explained in its commit.

**Model gates:** the line writer and narrator telling hearsay as hearsay, never claiming the word behind a telling,
never naming the hero where the telling describes them, never stating a fact the telling doesn't carry (the claim
check, Q-14, by subject).

## 17. Build order

1. **Word and travel.** The section, the document version and upgrade; words with canonical keys and the one maker;
   transmissions; `arrival_days` over open routes, with messengers, moved from crime; reach by weight, fixed when
   told; crime's notice stored per case and read by `open_offences` and stolen goods (crime-and-law.md amended);
   rumours' callers on the maker; shared settlement knowledge; the best telling heard, with age; bounds.
   **Steps 1 and 2 land together, in one document version:** the section's whole shape (every key and field of
   section 13, `tried`, `exposed` and a lie's fields included, present and empty until steps 3 and 4 fill them) and
   the deed records arrive at once, so no campaign ever runs with the shape but without its deeds recorded, and no
   later step changes the stored shape of `word`; one that must has a version of its own.
2. **The hero's deeds as word.** Who was present captured before the world's tick and passed in, the deed step
   last, every deed a word (records, `subjects` with the yielded), the death words of `DEATH_CHANGES` (a finishing's
   hold and record need them), `records`, `held` and `due`, witnesses, deeds away
   from settlements, crime's `report_due` and the hold, found transmissions, named or described, `identified` transmissions, telling by band, the
   two-pass naming, facts by band.
3. **Reputation.** The reading, fame, traits, fading, the willingness term by values, `recognizes`, what the line
   writer and narrator are told; the reputation line on a place's card and the journal.
4. **The hero's tales.** Claim, boast, deny, made-up deeds, lies and their exposure, carry, the crier.
5. **The world's word.** Brokers' jobs, force moves travelling outward, politics' announcements, decisions,
   challenges, offices and declarations and war's events (both built), the hero's part in a battle (made in
   politics' close, so it comes with politics' word rather than with step 2's deeds); then family's events and its
   kin news on the death words, and any later death change, as they are built.
6. **Later, and the interface:** challengers; a "what people say of you" panel by place; the word in a person's card
   ("has heard you beat the Red Hand").

## 18. Out of scope

- Gossip person to person; travellers carrying word (the economy's caravans keep carrying price news their own way,
  world-economy.md, 17); a person's own reputation among others.
- Making the causal runtime's pressure turns travel as word; politics reading word (legitimacy, blocs, scandals).
- Slander and telling secrets (Q-420), until politics' scandals.
- Lies told by the world's people.
- Hushing deeds that aren't offences.
- Force moves that happen at a place and arrive late (a later question for the main story).
- Disguise, a false name, and changing how the hero looks to go unrecognized.
- Word changing prices or standing on its own.
- Admirers who seek the hero out. (Challengers, once listed here, were built in step 6 at the owner's word, Q-418.)

## 19. The test of success

A player who does something memorable in front of people can ride to the next town and arrive just after the
story does, told a little wrong. They can be a stranger in one place and known on sight in another, admired by
some and despised by others for the same deed. They can hear of something days after it happened, and learn it
properly by going there. They can claim a deed, buy silence, or lie, and be celebrated in one region while the truth
catches up with them in another. And at every step, the engine can say what actually happened, who has heard what,
and why.

## 20. As built (2026-12-17, branch `rpg-word`)

Merged to main 2026-12-17 after family and ambient talk, as document version 53 (family took 51, ambient talk 52).
At the merge, ambient talk's overheard news reads word (`rumours.news_here`, heard `overheard`) and family's news
to kin arrives on word's messengers' days (`family.news.due_day` by `word.travel.arrival_days`), as section 4 meant.

Steps 1 to 5 are built, and step 6 too, at the owner's word (2026-12-17: "build all of step 6", against Q-418's
"later"): **challengers** (`rules/word/challengers.py`: a code-made hostile wayside card, one stranger, offered where
the hero is `famous` at the nearest settlement and known there as `deadly` or `brave`, at most one a season,
`ChallengerMet` recording the day; wayside owns it once met), **what people say of you** by place (the player view's
`reputation`, each settlement the hero has been to that has heard of them, shown in the world rail), and **the word on a
person's card** (`heard_of_you`, up to two hearsay lines). Its first values and limits: "a season" is a fixed 60 days
(`challengers.SEASON_DAYS`), not the world calendar's own; the `challenged` list is part of version 53's word section
but made on the first challenger met, so a new campaign's stored shape is unchanged; a challenger is drawn
from no deck and asks no toll (until 2026-12-22 opening one was refused, "not in the deck", and the turn failed). Where the build departs from the text above, or fills in
what it left open:

- **Modules.** `rules/word/` holds `state.py` (the section's keys), `travel.py`, `records.py` (the one maker, and
  `DEATH_CHANGES`), `telling.py`, `reputation.py`, `tales.py` and `day.py` as planned, and two more: `deeds.py` (the
  last consequence step, section 3) and `world.py` (politics' and war's news, section 10, called from politics' close).
  `rules/rumours.py` keeps `news_here`, `tell` and `fold_rumour` as a reader over word; `spread` is gone.
- **The one road check moved.** Rules may not import `world/` (AL017), so `road_open`, `held_access` and the flags it
  reads moved from `world/travel_graph.py` to `rules/ways.py`, which `travel_graph` re-exports for the travel code;
  word's travel builds its edges from the world's routes as `travel_graph_for_state` does (one per route each way,
  one-way honoured, `ways.minutes_of`).
- **Old changes kept for reading.** `RumourSpread` and `RumourHeard` stay in the vocabulary (older turns' stored
  changes are parsed back by the turn outcome); nothing makes them now.
- **New campaigns.** A new campaign is built at an old version and upcast, so the version-51 upgrade marks only a
  campaign with a turn played as `upgraded`; one with none begins with word, its record complete.
- **First values set here.** The means of word by era: industrial a divisor of 2 everywhere; modern and future a
  divisor of 10, world-wide, bypassing routes; none otherwise. A crier is in any settlement whose place is a town, city,
  district or capital (or marked `crier: true`), at 10 copper a weight. Traits are judged by a person's leanings
  (`dialogue/profiles.LEANINGS`, the closed list; profile values are free text): `reputation.LEANING_TURNS`. The
  hero is described as "a stranger" (looks keep no look for the hero). "Gave their name there" reads someone of the
  release's settlement who has heard the hero's name. A creature boss is a bestiary or campaign rank of `boss` or
  `champion`.
- **The scene's tales.** The scene lists the hero's claims, boasts, denials, carries and criers for word that has
  reached (or not reached) the settlement, and tales of beating a region's master; any other made-up deed is reached by
  its id (`word:tale:<act>:<subject>`) only.
- **What the writers are told.** The line writer gets `has_heard_of_the_hero` (level, what the hero is known for, up to
  two hearsay lines) and the narrator `hero_reputation_here`; `hero_as_known` keeps the hero's name for a speaker who
  `recognizes` them.
- **Left from the code review's round 1, as known limits:** reputation is read fresh each time, not cached for the
  turn (section 13); where a person shares word is their authored place, not their whereabouts that hour; a made-up
  deed about a creature boss that is no region's master has no home to be exposed at; a cyber district's crier isn't
  found (a district's id is a region's, not a place's).
- **Built after the merge (2026-12-17), the plan's last items.** The reputation line on a place's card (step 3: the
  player view's `reputation` marks the hero's own settlement `here`, shown as "People here: ..." on the Here card;
  the journal shows what the hero heard through `state.word_heard`). Family's events as word (step 5, section 10):
  a wedding (`Wed`) at its place and a birth (`ChildBorn`) at the family's home, weight 1, in the deed step
  (`world.family_word`); one the hero is party to is about the hero. Section 12: a world's words for word as a play
  section, `word` (`WordWords`: `levels`, `traits`, `crier`, `means`), checked at release, saved by the editor's draft
  and carried into the world model as `word_words` at launch; the player view, the writer's `hero_reputation_here` and
  the crier's lines read them, and `means_of_word` reads its `means` (every settlement when it names no coverage); a
  beat's `reach` and each fact's `told_to` in the bundle schema and the editor's goals page; the three bundles' words
  (the market crier, Aurelia's herald, Vesper-9's feeds with their means), Aurelia re-exported (world revisions 22
  and 23).
- **The last open items, built 2026-12-17.** The editor's **Word** page (`rpgWordSectionFields.ts`): one row of the
  world's words, the crier, the fame levels, the traits and its means of word, saved with only what is written (no row
  removes them). World Forge drafts a world that wrote none its era's words (`rules/word/kit.py`, by
  `eras.era_of`: plain era words, no means). Ambient talk's `the_hero` topic reads the hero's reputation where its
  locals live (`ambient_talk._reputation`): one topic a settlement where word of the hero is heard, its hearsay the
  must-say, the reading (level, known-for) the other speaker's; told as what is said, never as seen. Review round 3's
  minors fixed: the crier's lines read "the feed booster" for "a feed booster" (a name with no article as written), a
  family word starts with a capital, a birth is dated by its day, and a house's match (`MatchMade`) is word where the
  hero is.
- **Model gates.** Model gates run 2026-12-17 on Haiku low (`scripts/rpg_word_intent_gate.py`, set `resources/benchmarks/rpg/word_set/`, `docs/measurements/rpg-word-intent-haiku-low-2026-12-17.json`): intent 12/12 by family, the 8 `word` lines each with the right telling and word, no false stateful reading; hearsay told as talk by both people asked, never as seen, though vague (neither named the wolf).

## Since the Vesper-9 playtest (2026-12-23)

"What news is going round?" asked of no one tells what the hero has heard
and who here could tell more (`rules/rumours.news_told`). The word of one pressure is told once in a day, its end
always; it was told in nearly every turn, "worse" and "held in check" by turns.

After a lost fight the people where the hero wakes saw nothing of it: only those at the fight are its witnesses.

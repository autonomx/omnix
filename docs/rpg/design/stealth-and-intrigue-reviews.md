# Reviews of Stealth and intrigue

What each review of [stealth-and-intrigue.md](stealth-and-intrigue.md) found and what was done about it. The plan alone
says what is to be built. Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-22

**Codex review, round 1 (2026-12-22).** Verdict: not satisfied, for six major points. It read the code and ran nothing.

| Review point | Second draft |
|---|---|
| R1-1, major. A person who recognises the hero can still end up with the false name, since the look and the `taken` row have no order | Taken: the look comes first, and only `fooled` people get a row (sections 3, 5, 6) |
| R1-2, major. One guise has one name, so a second name changes what the first listener believes | Taken: a guise is a look and a name; each listener keeps the name they were given; the law and the ties go by the look (sections 4, 6, 8, 16) |
| R1-3, major. Family actions read the hero's own trust and aren't in the list of readers | Taken, and wider: the list of readers is replaced by a gate with a closed table of what can be done as somebody else, and `trust_met` for those (section 7) |
| R1-4, major. Following can hide the hero where hiding is forbidden | Taken: section 10 decides (section 11) |
| R1-5, major. A court without a jail | Taken: refused at release, and said what happens if one is lost in play (sections 13, 17) |
| R1-6, major. No rule for a full `taken` in which every row has trust | Taken (section 16) |
| R1-7, minor. New modules need their nodes on the system map | Taken (sections 16, 20) |

Found while checking, beyond the review:

- Politics, credit, the party, brokers and undertakings each have a trust function of their own as well, which is why the
  list became a gate.
- `trust_of` is also read by the day's ticks for people far away, who must not be affected by what the hero wears.
- The upgrade text said that an older build refuses only campaigns with a guise. It refuses every campaign once loaded.

It didn't check World Forge, the validators and editor, the web screens, or the bodies of every writer of
`RegardChanged`.

## Second draft, 2026-12-22

**Codex review, round 2 (2026-12-22).** Verdict: not satisfied, for four major points, two of them left over from the
first round. It read the code and ran nothing.

| Review point | Third draft |
|---|---|
| R1-5, major, still open. A hearing already set when the jail is lost has no outcome | Taken: "a hearing that can't sit", one rule for the judge, the court and the jail (section 13) |
| R1-6, major, still open. With 60 rows of people who are all present, nobody can be put out | Taken: a last step for those present, and at most 20 new rows a turn (section 16) |
| R2-1, major. Two causes in one turn can identify a case twice | Taken: causes are collected, and one function ties them after the turn's other consequences (section 8) |
| R2-2, major. Whether a move in court counts for one offence or for all | Taken (section 13), with a scenario |

Found while checking, beyond the review:

- The case walked for section 15 asked what happens when somebody is held by two sources. Now one person is held by one.
- `record.pending_cases` exists already; `goods.recognized` doesn't use it.

It didn't check World Forge, the release validator, the editor, the web screens or every rule that can tie a guise.

## Third draft, 2026-12-22

**Codex review, round 3 (2026-12-22).** Verdict: not satisfied, for one major point. R1-5, R2-1 and R2-2 are closed. It
read the code and ran nothing. It was a short round, so the next one was asked for the parts this one left out.

| Review point | Fourth draft |
|---|---|
| R1-6, major, still open. If everybody in all 60 rows is present and heard a name this turn, nobody can be put out | Taken: only a row made new this turn is safe, and a turn makes at most 20, so at least 40 can go (section 16) |

Found while checking, beyond the review:

- Section 7's table left out `word`, `learn_power` and the mechanics that are aimed at nobody.

It didn't check every mechanic against section 7's table, the release validator, the editor, or all callers in combat
and party places.

## Fourth draft, 2026-12-22

**Codex review, round 4 (2026-12-22, at max effort).** Verdict: not satisfied, for one blocking and six major points.
R1-6 is closed. It read the code and ran nothing. Every finding was checked in the code and holds.

| Review point | Fifth draft |
|---|---|
| R4-1, blocking. The plan's own mechanic `stealth` has no row in the gate's table | Taken: a row for every mechanic, with whom it deals with (section 7) |
| R4-2, major. Which readers of trust go by the face and which by the hero's own name isn't said for all | Taken: a table of the readers that ask `trust_met`, and a list of those that don't, with a test that sorts every reader (section 7) |
| R4-3, major. A failed try at listening in can be repeated the same day | Taken: `Overheard` marks the pair for the day, won or lost (section 12) |
| R4-4, major. Whether a hearing takes in offences against another law | Taken: one hearing is one law's; the others wait for their own arrest (section 13) |
| R4-5, major. Help from outside is asked for in one turn and used in another, and isn't stored | Taken: a row `help` with its two changes, its end and what becomes of the helper (sections 14 and 16) |
| R4-6, major. "The party goes first" isn't tied to the code that settles the order of a fight | Taken: `unready` in `fight._start`, the mirror of `surprised` (section 10) |
| R4-7, minor. A companion left behind when companions can't die | Taken: nobody is left behind or taken then (section 15), and Q-910 says so |
| R4-8, minor. Names given with a bare face aren't kept by settlement | Taken: `face` is kept by settlement (section 16) |
| R4-9, major. `acquitted` is a new state that the readers of a case's state don't know | Taken: each reader is named, with what it does (section 13) |
| R4-10, minor. The release checks don't say where they run | Taken: the function, its place and its refusal codes (section 17) |
| R4-11, minor. What happens when storing the upgrade fails | Taken (section 16) |

Found while checking, beyond the review:

- The gate can't go by the plan's target: a rite, an order to a broker, a move in politics, work and lessons name no
  person there. Each mechanic's own rule finds whom it deals with, and the gate asks after that and before any roll.
- `record.count_of` would have counted an acquitted case as an earlier offence, and made the next fine dearer.
- `practice` is aimed at a skill, not at a companion.
- An earlier sentence let a helper refuse by "a rule of their own character". No such check exists; it is gone.

It didn't check the bodies of the editor's forms or a World Forge release from one end to the other.

## Fifth draft, 2026-12-22

**Codex review, round 5 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and three major
ones. All eleven points of round 4 are closed. It read the code and ran nothing. Every finding was checked in the code
and holds.

| Review point | Sixth draft |
|---|---|
| R5-1, major. The gate's table says that each row names the function that finds the person, and no row does | Taken: a second table with the finder of every mechanic, who has none, and how several who could do it are ordered (section 7) |
| R5-2, major. An item's, a place's and a person's new fields are sent through the play sections' draft, which has nowhere to keep them | Taken: play-section fields and entity fields each have their own way, with every function on it (section 17) |
| R5-3, major. Using up the help could wipe out the limit of one asking a day | Taken: `help_asked` is kept by itself and written by `HelpAsked`, whatever the answer (sections 14 and 16, scenario 25) |

Found while checking, beyond the review:

- Who is held, by whom and where would have stood on a person's public page and in the world's bible, which goes into
  prompts. The three fields now stay off both (section 17).
- A quest's condition `guise` needs a target, and `_condition_canon` writes one only for `check` and `give`.
- An older install would open a world without its captives and court, so the bundle's version goes up for one that has
  them.
- `word` deals with a place and with no single person: the table said "the one told".

It didn't check the bodies of the editor's forms.

## Sixth draft, 2026-12-22

**Codex review, round 6 (2026-12-22, at high effort).** Verdict: satisfied, nothing open. It closed R5-1, R5-2 and R5-3. It read the code and ran nothing.

It didn't open every finder function named in section 7, only some of them. A round at the highest effort follows on the same draft, and is asked to open the rest.

**Claude agent review, round 1 (2026-12-22).** Verdict: not satisfied, for one blocking point and eleven major ones. It
read the plan afresh against the code and ran nothing. Every finding was checked in the code and holds.

| Review point | Seventh draft |
|---|---|
| A1-1, blocking. An arrest adds up identified offences only, so a mask stopped for its own crimes walks on | Taken: the arrest of a look reads the campaign as the tie would leave it (section 8.1), as a confession does today |
| A1-2, major. When in an arrest the tie is made, and what a bribe, a talk or a flight does | Taken: a table of how it ends, and restitution with the tie (section 8.1). Q-950 is new |
| A1-3, major. Eleven callers identify at once, and only some were named | Taken: `record.identify` writes nothing for a guise unless the tie calls it, and a table says what each caller does (section 8). All who report count, not the first alone. Q-954 is new |
| A1-4, major. The tie's place in the turn and in the tick | Taken: a consequence step `guise_tied`, and a place in `law_tick` (section 8.2) |
| A1-5, major. A guise's case lives a week, and a bounty on it can't | Taken: a look is looked for 28 days, and there is no bounty on a guise (section 8, Q-953) |
| A1-6, major. A fifth reason in `let_in` would make people look for the map and the ticks | Taken: the door gets a step of its own, on a journey in only, with a keeper awake (section 4) |
| A1-7, major. `cells.released` settles every offence as served | Taken: `cells.let_go` (section 13) |
| A1-8, major. An escape, a failed try and the end of the stay while a hearing is awaited | Taken (section 13) |
| A1-9, major. A killing has no fine: bail, half a fine and bribes don't say what they are | Taken (sections 13 and 14, Q-952). Paying at the stop is Q-951 |
| A1-10, major. Scenario 9's sums don't give what it says | Taken: the speech comes out at `cost` |
| A1-11, major. Road people leave the world when their encounter ends, so nobody holds the companion | Taken: a row for each kind of foe, and named captors kept by `EncounterEnded.kept` (section 15) |
| A1-12, major. No world has a guarded fact that two people share, and one of the three first examples rests on it | Taken: World Forge and the shipped worlds get some, and release says when there is none (sections 12, 17 and 20) |
| A1-13, minor. What `checks.py` does after a hide or a dress | Taken (section 10) |
| A1-14, minor. `hushed` is set before anybody knows whether the hero was hidden | Taken (section 12) |
| A1-15, minor. The evidence chest is no strongbox | Taken: a target of its own (section 14) |
| A1-16, minor. One deed before people who know the coat by two names | Taken (section 9) |
| A1-17, minor. Fields for Q-911, the hood of Q-913, and what becomes of the trust in Q-912 | Taken (sections 7, 15 and 17) |
| A1-18, minor. The three plans beside this one | Taken (section 19) |

Found while checking, beyond the review:

- A case without an act (a threat, `resisting`, `bribery`) never goes cold today, since compaction asks after its act.
  With a guise it would stay open for good. It closes after its 28 days (section 8).
- The hood makes two sentences untrue: that the golden doesn't change, and that the upgrade adds nothing. Both say so
  now.

It didn't check the bodies behind section 17's claims about the editor and the export, World Forge from one end to the
other, or every finder of section 7.

## Seventh draft, 2026-12-22

**Claude agent review, round 2 (2026-12-22).** Verdict: not satisfied. All 18 findings of round 1 are answered. Two new blocking points, five major,
seven minor. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Eighth draft |
|---|---|
| A2-1, blocking. Nothing carries the cause of a tie to the later step; a confession and customs can't wait for it | Taken (8, 8.2): confession, customs, recognised goods, wards and trails, and an arrest's ending call `guise.tie` at once and hand on what it gives. It takes customs' own `assessed` and `paid`. Only reports wait for the step |
| A2-2, blocking. Half of a fine let off in a mask comes back when the case is identified | Taken (8.1, 16): `warned` on the case, which `offence_identified` takes off afterwards. Scenario 34 |
| A2-3, major. The reading of an arrest didn't see the same turn's changes | Taken (8.1): it takes `pending`. The finishing branch asks for a killing that is known or identified. Scenario 39 |
| A2-4, major. The hero's own record counted against a mask nobody has seen through | Taken as advised, and put to the owner as Q-955 (8.1): the arrest reads the look's cases and a stranger's standing; the hero's own join when the name comes out. Scenario 35 |
| A2-5, major. No rule for a look that is already tied | Taken (8.1): named at once under that law, known to its watch, and the arrest's own mark is cleared. Scenario 38 |
| A2-6, major. The look at a door that stays shut was written nowhere | Taken (4): `entry` rolls and writes nothing; the one look is on arrival, by those there then, in a turn that is taken. The map refuses. Hours and the offence's row (8.3) are widened |
| A2-7, major. The road's captors had no place, no group and no end | Taken (15, 16): `CaptiveTaken` moves them, the one who speaks for them stands for the group, `CaptorsGone` lets them go. Four bandits in scenario 32 |
| A2-8, minor. `work` deals with no person | Taken (7): it is in the row of those that deal with nobody. Scenario 21 |
| A2-9, minor. `cells.released` has other callers | Taken (13): the test is inside `released` |
| A2-10, minor. Two reasons for the tick's order were wrong | Corrected (8.2) |
| A2-11, minor. The place of the release checks | Taken (17): a module of its own, called last beside `ward_findings` |
| A2-12, minor. The hood needs a condition for each stall, from something that exists by then | Taken (17): the settlement's own sellers' offers, read in `with_stalls` |
| A2-13, minor. A bribed case with no name counts later | Taken (8.2, 16): `unnamed` in its summary |
| A2-14, minor. A ward that sees, and a ward that bars | Said (4) |

Found while checking, beyond the review:

- An owner who is fooled by the look worn now recognises the thing and not the thief. The draft would have tied the hero there. Now the
  case becomes known with that look, and nobody is named (8).

It didn't check the bodies of the people, broker and politics findings, the watch's web form, `powers/things.py`, some of section 7's
finders, and fights with people of the world outside an encounter.

## Eighth draft, 2026-12-22

**Claude agent review, round 3 (2026-12-22).** Verdict: not satisfied. No blocking point, three major, four minor. All of round 2 is closed but A2-2, for thefts
with the goods still in the pack. It read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Ninth draft |
|---|---|
| A3-1, major. A warning is lost again when goods come back with the tie: both use the same room in `remitted` | Taken (8.1, 16): `warned` stays a number of its own, which `fine_outstanding` takes off. Scenario 34, third run |
| A3-2, major. `location_id` puts nobody anywhere: an active companion goes with the hero, captors stay in the scene, a routine leads a captive out | Taken (15): `whereabouts` asks `captives` and `led` before the party; `CaptiveTaken` clears the presence. Scenario 32 |
| A3-3, major. Leaving out only the move leaves the quest done and paid, and a first visit's experience to be had again and again | Taken (4): the look comes in `travel._leg` before the arrival is worked out, for "nobody awake" too. Scenario 5 |
| A3-4, minor. The guard should read the case's guise too; a witness of the bare face; the honest dealer | Taken (8): that witness names the one case and ties no look |
| A3-5, minor. When the captors' speaker dies | Taken (15): the lowest living id; none, and the row is over |
| A3-6, minor. Whether customs and paying end the guise; "at once" for reports | Settled (4, 8, 8.1): they don't, only being taken in does; reports at the step |
| A3-7, minor. The old function's name in section 17 | Taken (17) |

Found while checking, beyond the review:

- The reducer counts the party by `waiting_at`, so a captive without it would take a place in the party. They keep it, and are left out of both lists of members: as one who
  waits they would be fed, lose their bond and be told of by place (15).
- A hired passage works out its own arrival. Today none is a trespass, so no coat is asked there; the plan says so now (4).

It didn't check `with_play_sections`, the broker findings, `powers/things.py` in full, fights with people of the world outside an encounter, or the web forms.

## Ninth draft, 2026-12-22

**Claude agent review, round 4 (2026-12-22).** Verdict: not satisfied. No blocking point, one major, five minor. All of round 3 is closed. It read the
code and ran nothing. Every point was checked in the code and holds.

| Review point | Tenth draft |
|---|---|
| A4-1, major. The reason for not asking a hired passage is false: a cab goes to any place in its range, and `entry` is asked for it today | Taken (4): a cab's arrival gets the same look, and the hero is put down where its last road begins. A line with stops of its own doesn't count the coat, and asks before boarding. Scenario 5, third run |
| A4-2, minor. How a turned-away journey ends is not said | Taken (4): `turned_away` on `TravelResolution`, on which `_journey` and `resolution.journey` return early |
| A4-3, minor. `trespassed` would end a visit the hero is still on | Taken (4): `leaving` is asked about where the hero ends. Scenario 5, fourth run |
| A4-4, minor. The card shows `waiting_at` | Taken (15, 16): "Held", and the place once the hero knows it (`known`) |
| A4-5, minor. Wages, missed days and leaving go on over a captive | Taken (15): they stand still. Scenario 32 |
| A4-6, minor. The dead among the captors; the activity; the quest of scenario 5; `planned.entering` | Taken (15, 4, scenario 5) |

Found while checking, beyond the review:

- Which line is meant is found in `resolve_travel`, from the player's words, after `entry` was first asked. So the question for a line with stops
  is asked again by the ride itself. And a ride's goal may be its `stop_id`: the door asked is that one's (4).
- A captive's own story must not open while they are held; `party/stories.py` reads all members (15).

It didn't check `with_play_sections`, the broker findings, `powers/things.py` in full, fights with people of the world outside an encounter, the web forms
beyond the party's card, or the prompts' cost.

## Tenth draft, 2026-12-22

**Claude agent review, round 5 (2026-12-22).** Verdict: **satisfied**, with no blocking or major point open and five new minor ones. All of round 4's are closed. It read the code and ran nothing.

| Review point | Eleventh draft |
|---|---|
| A5-1, minor. A line is asked about before boarding only; whoever puts the coat on at a night stop gets past the question | Taken (4): asked on boarding, on going on and on rejoining. Scenario 5 |
| A5-2, minor. A cab over two roads writes no place before its arrival, so a hero who is turned away would stay where they called it | Taken (4): a `LocationChanged` for the corner, as `_ended` gives one, and it counts as an arrival there |
| A5-3, minor. "Take a cab and sneak in" would be looked at | Taken (4): `_call` and `_arrived` are told `planned.entering` too. Scenario 5 |
| A5-4, minor. The place before the door may itself be closed to the hero | Taken (4): they end at the last place on the way they may be in, or are visiting already. Scenario 5 |
| A5-5, minor. A captive's own story: a lead noted before, and a story that ends while they are held | Taken (15): the lead waits; the bond is given, and staying behind or the offer comes in the turn that frees them. Scenario 32 |

It re-read only sections 4, 15 and 16 and scenarios 5 and 32 in this round, and relied on its earlier rounds for the rest. In no round were these checked: `with_play_sections`, the broker findings, all of `powers/things.py`, fights with people of the world outside an encounter, web forms beyond the party's card, the three sister plans against this draft, what the new prompts cost in tokens and time, and which places of the published worlds are shut when.

The answers to these five minor points were not sent back to it.

## Eleventh draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 1 (2026-12-22).** Verdict: not satisfied, for six major points and six minor ones. The owner asked for this reading after the plan was finished, since no round before had looked there. It read the code and ran nothing.

| Review point | Twelfth draft |
|---|---|
| W1, major. World Forge has nowhere to write these fields: closed lists for items, places and people, and no watch at all | Taken (12, 17, 20): what the draft makes is written out, shared facts in step 4 and the watch, cells and court as step 7; the rest is the author's. Whether it should draft a law is the owner's (Q-970) |
| W2, major. A turn's report sends every change that isn't left out, so the browser would learn who was fooled | Taken (16): a table of what is sent, in part or not, with a test |
| W3, major. The browser is never given `intrigue`, and no view, type or component is named | Taken (18): a table of what the screen shows and keeps back, with its step; `told` on a look's row says who may be named as having seen through it |
| W4, major. The editor's form has no watch, no groups, trades or offices, and closed lists of conditions | Taken (17, 20) |
| W5, major. "The next bundle version" doesn't fit steps that are released one by one | Taken (17): detectors with each step, and a rule for the number |
| W6, major. A field cleared in the editor comes back | Taken (17): `null` for a cleared field, for today's fields too |
| W7, minor. A quest's page would tell who is held | Taken (17) |
| W8, minor. Five bare fields on a person | Taken (17): one key, `captive` |
| W9, minor. The map's padlock stays when the hero is in the right dress | Taken (18): on purpose, and why |
| W10, W11, minor. The new codes have no words, and the notes no place in the editor | Taken (17) |
| W12, minor. Which shipped world gets the court, and which files | Taken (17): Aurelia; shared facts in all three |

Found while checking, beyond the review:

- No screen shows what the hero is wanted for today, so the hearing needs a card of its own (18).
- A running campaign keeps the world it was launched from, so it gets neither the new court nor the shared facts (16).

It didn't check mobile layouts, accessibility, how the editor's form looks, or what World Forge's own drafts read like.

## Twelfth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 2 (2026-12-22).** Verdict: not satisfied, for four major points; W1 to W12 are closed, and three minor points are new. It read the code and ran nothing.

| Review point | Thirteenth draft |
|---|---|
| W13, major. The check "a court outside its law" and the draft of a watch need to know which settlement a place is in, and neither the release check nor the draft can: that comes from the atlas, which the world may have adopted; and in a city a settlement isn't a place | Taken (17): no refusal but a note in the editor, which has the world; in play a court counts by the rule of a jail; the draft is given the world, grounds its model, and writes rows for places as Vesper-9's are |
| W14, major. The card of a person would show trust in Tam only for those who are fooled | Taken (18, scenarios 22 and 40): one line for everybody who was told a name; the card's trust stays the hero's own |
| W15, major. Where a companion is held leaks by `waiting_at`, by the report's whereabouts and by the line "leaves for" | Taken (15, 16, scenario 40): one function names whose place isn't known, for all three |
| W16, major. The hearing's changes carry witnesses the hero doesn't know, and `seen_by` has no reader | Taken (10, 16, 18): the witnesses are left out, their number too; `seen_by` is gone, since whoever sees the hero has found them |
| W17, minor. `IncidentKnown`, `WordMade` and the arrest's row carry the guise to the browser | Taken (16) |
| W18, minor. World Forge's groups have no leader, so the draft would never have a court; "warden" fits an engineer | Taken (17, 20, Q-970): the draft makes a watch and its cells, the court is the author's; the word is gone |
| W19, minor. How a cleared field is sent and saved, and `_knowledge` can't tell who lives in one place | Taken (17) |

Found while checking, beyond the review:

- A jail outside the settlement of its row is no jail in play, and nothing says so today. The editor will (17).


## Thirteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 3 (2026-12-22).** Verdict: not satisfied, for two major points; W13, W14 and W17 to W19 are closed, W15 and W16 for what they named. It read the code and ran nothing.

| Review point | Fourteenth draft |
|---|---|
| W20, major. A companion's prison is still told by "is not here: … is at {place}", by the prompt of a quest's step, by quest cards and by a power that seeks | Taken (15, scenario 40): all ask the same function; a seeking power may find the captive, and then the hero knows; a test lists the readers |
| W21, major. The law's own changes (`ActCommitted.decisions` and `present`, `ActNoticed`, `ReportMade`, `DecisionSetAside`) name every witness to the browser, and "the hero knows" was never defined | Taken (13, 16, scenario 40): known is a mark set by the line that names them, and everybody once the charges are read; the changes are left out of the report |
| W22, minor. The draft of a watch would write a district's first place twice | Taken (17): "each other place" |

Found while checking, beyond the review:

- `resolution._not_here` answers for the captors too, so the function names them as well (15).

It didn't read sections 9, 11, 12 and most of 4 again, whether every kind of act names its witnesses in a line, or a world of World Forge's that was really made.

## Fourteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 4 (2026-12-22).** Verdict: not satisfied, for one major point; W20 to W22 are closed, and three minor points are new. It read the code and ran nothing.

| Review point | Fifteenth draft |
|---|---|
| W23, major. Decisions are kept for everybody who noticed, those who keep quiet included, so the plan never says who counts as a witness | Taken (13, 16, scenarios 9 and 16): `court.witnesses`, by the decisions that come to a report. Who kept quiet adds no point and isn't read out; before the hearing the card says who saw it and not who will say so |
| W24, minor. The mark `told` would be set for lines that are never shown, `ActNoticed` has no field for it, a killing's line names nobody, and "later, when the hero is told" has no change | Taken (13, 16): `react` hands back the names, the caller marks them when it shows the lines; `ActNoticed` carries `saw` and `told`; the killing is meant so; "later" is gone |
| W25, minor. `IncidentKnown` and the `how` of `OffenceIdentified` let the player work out what is hidden | Taken (16, scenario 40), and further than asked: `IncidentKnown` is never sent and `how` never is, so nothing can be told by what is missing |
| W26, minor. A seeking power names a settlement, a site or a region and may find nothing, so it can't make the exact place known; the captors' message has no change; a wrong class name | Taken (15, 16, scenario 40): the row keeps what was named, and `known` only when that is the place itself |

Found while checking, beyond the review:

- What stands against the hero had no points for a ward or a trail that named them, for an offence against the watch itself, or for a threat, which has no stored act (13).
- An identified open case keeps its act (`tick._act_live`), so the witnesses are still on record at a hearing months later.

It didn't read again sections 4, 9, 11 and 12, nor look at any screen.

## Fifteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 5 (2026-12-22).** Verdict: not satisfied, for three major points; W23 to W26 are closed, and two minor points are new. It read the code and ran nothing.

| Review point | Sixteenth draft |
|---|---|
| W27, major. The outcome card already names every witness by "trusts you less", so the mark `told` hides nothing, and a guise's move that shows nothing would tell who was fooled | Taken (7, 13, 16, 18, scenario 42), the other way round: who saw an act is no secret, and the mark is gone. What is kept back is whom they took the hero for and what they will do. The outcome says the same words of the fooled and of those who know and keep quiet; for the latter the move waits as `held` |
| W28, major. A look's tie names every case by the arrest's `caught`, and `saw` leaves the fooled witnesses out, so a court gets the points wrong both ways | Taken (8, 8.1, 8.2, 13, scenarios 17 and 41): each case is named by its own way, the others by `tied`, which has no points; the court doesn't read `saw`, since a tied look makes who saw the mask a witness to the hero |
| W29, major. Memories say "the hero" whoever was fooled, are on the card, and are read by event | Taken (7, 16, scenarios 42 and 43): one function marks trust and memories alike, `memories_of` gives only what this person knows to be the hero's, and a marked memory is never shown |
| W30, minor. An act with no single witness has no row in the points; `_siege` passes a value the change doesn't allow | Taken (8, 13, scenario 44): `named`, 3 points, also for wards and trails; the fault is mended with step 2 |
| W31, minor. A threat's witness and `told_as` | Taken (13, 16, 18): nothing reads `saw` before a court, and the captives' row says what was named |

Found while checking, beyond the review:

- Each consequence step is reduced by itself (`run.py`, the loop of steps), and `witnessed` finds an attack by the `reason` of a `RegardChanged`. So a later step that turns such a change into another would come too late and take the attack's memories away. The change stays a `RegardChanged` and gains fields; `GuiseTrustMoved` is gone (7, 16).

It didn't read again sections 9, 11, 12 and most of 4, and opened no stored world of World Forge's nor a packed bundle.

## Sixteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 6 (2026-12-22).** Verdict: not satisfied, for four major points; W27 to W31 are closed, and three minor points are new. It read the code and ran nothing.

| Review point | Seventeenth draft |
|---|---|
| W32, major. The lore entry shows a person's regard and memories too, and would tell who was fooled | Taken (7, 18, scenarios 42 and 46): the card and the lore entry ask one function, `shown_to_hero`, and the screen's table has a row for the entry |
| W33, major. "Somebody present" is the wrong test: the world's tick has moved people before the consequence steps run | Taken (7, scenario 46): the list of reasons alone decides, and whom each person took the hero for is read once, before the tick, and handed on |
| W34, major. Kin news blames the hero for what a mask did: regard, anger, a feud, a price | Taken (7, 16, 19, scenarios 30, 47 and 50): the record names whom the teller saw. A look that turns out to be the hero's names old news once |
| W35, major. Romance reads what was said and done, so a flirt as Tam wins affection, and a fooled partner is jealous | Taken (5, 7, 19, 21, scenario 48): the step leaves out whoever hasn't shown they know the hero. An exclusive partner who knows doesn't keep it to themself |
| W36, minor. A memory of the mask and one of the hero could replace each other | Taken (7, scenario 49): the look is part of the key |
| W37, minor. The text can grow past its limit, and ambient talk reads the rows itself | Taken (7, scenario 49) |
| W38, minor. Under which reason is `held` written out, and what clears it; `RegardChanged` writes a second section | Taken (7, 16): `seen_through`, made by one function and cleared by it alone; both rows are named |

Found while checking, beyond the review:

- `KinNewsSent` and `KinLearned` go to the browser whole. With this plan their `blamed` and `angry` would say who was fooled, so they are sent without (16).
- A killing that nobody saw isn't blamed on the hero today, and yet the kin's memory says "I heard the hero killed Ana": `heard_memories` chooses its words by the event alone. Mended with step 2 (7, scenario 50).
- A masked attack and an open one on the same day would have shared one record's id, and the second would have been dropped (7, scenario 47).

It didn't read again sections 11, 12, 15 and most of 17, opened no stored world of World Forge's nor a packed bundle, and didn't judge numbers or balance.

## Seventeenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 7 (2026-12-22).** Verdict: not satisfied, for two major points; W32 to W38 are closed, and four minor points are new. It read the code and ran nothing.

| Review point | Eighteenth draft |
|---|---|
| W39, major. A speaker's writer is told far more of the hero than name and look: earlier talks, trades, quests, a romance, who sent them, the account of the turns before | Taken (3, 7, 16, 18, scenario 51): a table says for every field what it holds for somebody who is fooled; five kept records gain `look`, and a turn's row `told_guise` |
| W40, major. A grudge or a revenge against the hero could start from a masked stop or robbery | Taken (3, 7, 19, scenario 52): whoever was fooled gets no such trouble; a member always knows the hero; a revenge by one who knew shows that they know |
| W41, minor. The record's id would name the look, and ids go to the browser | Taken (7, scenario 53): a second look on the same day gets `:2` |
| W42, minor. When old news is named, whom is the grief angry with? | Taken (7, 16, scenario 53): `KinNewsNamed` clears its `at`, and the anger that is left turns on the hero |
| W43, minor. A funeral attended in a mask would be remembered as the hero's | Taken (7, 19, scenario 54): it needs one's own face and name |
| W44, minor. Trust, word and the kin's regard after a masked rescue | Taken (15, scenario 55): by whom the freed person took the hero for |

Found while checking, beyond the review:

- `KinNewsSent` and `KinLearned` without single fields would still tell by what is missing. No screen reads them or `NewsHeard`, so all three are left out (16).
- What somebody wants from life can be talked into or out of by `aspirations/turns.word`, which reads the hero's own trust. It joins the table of readers (7).
- In a speaker's news and in what is common knowledge "the hero" can be a third person. One who takes the hero for Tam is told the name if they know it, else "somebody" (18).
- `unnamed` runs today only for a speaker who has no name for the hero. With a false name it has to run as well (18).

It didn't reread sections 0 to 2, 4, 13 and 14 in full, opened no stored world of World Forge's nor a packed bundle, judged neither numbers nor balance, and didn't go through every small reader of `trade.ledger` and `dialogue.exchanges`.

## Eighteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 8 (2026-12-22).** Verdict: not satisfied, for two major points; W39 to W43 are closed, W44 is closed for a captive who is fooled, and four minor points are new. It read the whole plan, sections 0 to 2, 4, 13 and 14 in full for the first time (nothing found there), and ran nothing. All six points were checked in the code and hold.

| Review point | Nineteenth draft |
|---|---|
| W45, major. The gate stops what the hero asks for, but the steps that run after a turn also make ties with people who are fooled | Taken (7, scenarios 56 and 57): a table says for each step that begins something with a person what it does with somebody who is fooled, and a test makes every step choose |
| W46, major. A freed captive who has seen through the mask and says nothing would be given away by the word and by the kin's regard | Taken (15, scenario 55): both name the hero only when the captive openly takes them for the hero |
| W47, minor. Whether somebody tells what they want from life reads the hero's own trust | Taken (7, 18): `aspirations/view.tells` joins the readers |
| W48, minor. Only a member can take the bag, so nobody it is taken from can be fooled | Taken (3, 7, 19, scenario 52): `take_bag` is a member's move. Section 3 says what counts as taking part |
| W49, minor. Four fields a speaker's writer gets were missing from the table | Taken (18): `mood`, `memory_subjects`, `right_now`, `asked_what_they_want_from_life` |
| W50, minor. "She only knows Tam" tells who is fooled, against scenario 40 | Taken as an exception (18, scenario 40): the player has to learn why it stopped |

Its remarks are taken too: a way that rests on being sent is named in section 7 as well, and section 16 names the two functions that keep `told_guise` from the player's screen.

Found while checking, beyond the review:

- `ask_consequences` runs after `recruits_met` and would mark the same ask to join as met, so the bare-faced hero would have had the companion for a gift of Tam's. Both leave it out (7).
- `law_turn` collects an unpaid loan wherever the hero stands in the lender's market, with "The watch knows you here", and asks no guard. A mask holds it off until a guard knows who it is (7).
- `story_turn` offers held stories when their giver is present, so a main story's act could have been offered to Tam (7).
- A promotion at a broker's is taken without being asked for (7).

It opened no stored world of World Forge's nor a packed bundle, judged neither numbers nor balance, and didn't go through every consequence step or every small reader of `trade.ledger` and `dialogue.exchanges`.

## Nineteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 9 (2026-12-22).** Verdict: not satisfied, for two major points; W45 to W50 are closed, and four minor points are new. It read the code, went through every step of `turn_consequences`, and ran nothing. All six points were checked in the code and hold.

| Review point | Twentieth draft |
|---|---|
| W51, major. A quest that ends far from its giver went to whoever the hero was dressed as at that moment, so a job done in a mask thanked a stranger, and a hood made giving up free | Taken (7, scenario 58): "A quest's end" goes by the look the quest was given to. Only a quest done before its giver goes by whom they see. One that is given up or fails always goes to whoever took it, also before the giver |
| W52, major. A broker expelled the hero for a masked killing that nobody could have known was theirs | Taken (7, scenario 59): it waits until somebody of the group knows or the killing is identified, and the late identification counts as a killing |
| W53, minor. Closing a way through `open_way` also closes an ask that is met and paid | Taken (7, scenario 60): the way stays in `open_ways`; only taking it is held back, and the player is told why |
| W54, minor. Paying or arguing for an ask to join is `trade` and `check`, which the gate lets through | Taken (7, scenario 57): both rows say no to it |
| W55, minor. Some steps do move people who see the hero, and two more functions decide what was asked for | Taken (7): the test has three answers, and `brought_for_an_ask` and `asked_for` are named |
| W56, minor. The unpaid loan was missing from sections 5 and 8.2 | Taken (5, 7, 8.2): a look of its own, the cases named `tied`, and nothing collected from a mask where no law holds |

Found while checking: a hero could have stood masked *before* the giver and given the quest up, and by the suggested rule that would still have been free. So the look at that moment counts only for a quest that is done.

Not changed: an unmasked killing that nobody saw expels a member today. It stays so; it is no part of this plan.

It didn't reread sections 0 to 2, 4, 10 to 14 and 17 or scenarios 23 to 38, opened no stored world of World Forge's nor a packed bundle, and didn't judge numbers or balance.

## Twentieth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 10 (2026-12-22).** Verdict: not satisfied, for two major points; W51 to W56 are closed, and four minor points are new. It read the code, walked twelve cases through "A quest's end", and ran nothing. All six points were checked in the code and hold.

| Review point | Twenty-first draft |
|---|---|
| W57, major. The look was stored when a quest is offered, but opening quests are never offered, and one can be taken later in another coat | Taken (7, 16, scenario 58): `accept_quest` settles the look when the quest is taken from its giver. Taken elsewhere, the offer's stands. A new offer replaces it. A member's broker job and a companion's own story have none |
| W58, major. A giver or a victim who has seen through and says nothing was given away by what their kin feel | Taken (7, scenarios 40 and 47): news is the hero's only when its teller openly takes the hero for the hero. One who keeps quiet tells of the look |
| W59, minor. It wasn't said when the giver is "with the hero" | Taken (7, scenario 58): as the action left it, before the tick; for an arrival the people at the place arrived at |
| W60, minor. `held` was asked of the coat worn now, so a card that stood still told who saw through it | Taken (7, scenario 58): `held` goes by the quest's look where that decides |
| W61, minor. Where no law holds no act is stored, so the late expulsion had nothing to read | Taken (7, scenario 59): it reads the marked `SAW_KILLING` memories of the group's people |
| W62, minor. A quest's look could be dropped while the quest ran, and Tam's thanks could land on another stranger's row | Taken (7, 16, scenario 58): a look named by a quest that hasn't ended is kept, and on a row of another look only the memory is written |

Found while checking, beyond the review:

- A giver at the place where an arrival ends their quest had no reason to look at the hero, so even an old friend would have taken a masked hero for a stranger. It is a reason now (5).
- An open job at a broker's can be taken as Tam, and its client was never there. The client hears of whoever took it (16).
- Setting a quest aside and taking it up again is a change to `active` too. It doesn't change the look (16).

It didn't reread sections 0 to 2, 9 to 14 and 17 or scenarios 1 to 39 in full, opened no stored world of World Forge's nor a packed bundle, and didn't judge numbers or balance.

## Twenty-first draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 11 (2026-12-22).** Verdict: **satisfied**. W57 to W62 are closed, and nothing blocking or major is open. It traced every way a quest is offered or becomes active, walked ten cases, and ran nothing. Its four new points are minor; all are taken.

| Review point | Twenty-second draft |
|---|---|
| W63, minor. A companion's own story accepted in a mask got the mask's look, so a companion who has left would thank a stranger | Taken (16, scenario 61): `hero` for a giver who knows the hero by the first step of section 3 |
| W64, minor. The brokers' row left out the witness who knows the hero openly, whose memory has no mark | Taken (7, scenario 59): such a memory counts at once |
| W65, minor. An open job taken as Tam by a hero who is a member was booked as the member's | Taken (7, 16, scenario 61): while the keeper hasn't shown that they know the hero, it is a stranger's job |
| W66, minor. A false name on a bare face could be read as the settlement's, or fail on a `taken` row that has been replaced | Taken (7, 16, scenario 62): only a name this giver was told, and at the end the quest's row alone decides |

The twenty-second draft's changes were not read again.

Not checked in this round: sections 0 to 2, 8 to 15, 17 and 19 to 22 in full, scenarios 1 to 39, any stored world of World Forge's or packed bundle, numbers and balance.

## The built branch, 2026-12-23

Three Claude agents read `rpg-stealth` against the plan, each its own part, and tried cases with small scripts of their own:
**A** whom people take the hero for, names, trust, the law and the word; **B** hiding, following, listening in, the court and the
cells; **C** captives, companions held, the quests' and World Forge's parts, the play screen and the editor. No agent ran the full
suites, a database or a model.

| Round | Verdicts | What it found, all fixed |
|---|---|---|
| 1 (fixed in `04fe8c5970`) | None satisfied | A: false names of a bare face found out all at once, and introducing oneself told the hero's own name to who had been given another. B: a hearing lost or bail kept when another law held the hero or the road ran past its hour, a hidden hero in the talk of others, social checks. C: six faults of captives and their captors, and a held seller who still sold |
| 2 (fixed in `be1d155b6e`) | C satisfied; A and B not | A, major: a name nobody believes any more still counted as the hero's (brought in by round 1's fix). A, minor: a later "as" in an introduction; owning up to somebody grown wary found nothing out. B, major: another law's sentence served past the hearing's hour made it missed. B, minor: a put-off hearing at the minute of release, or too soon for the road. C, minor: the captors of two companions taken back in one fight stayed behind |
| 3 | A and B satisfied | Minor only. A: "I introduce myself" to somebody given another name was stored as the hero's name heard. B: a stay and a hearing that fall in one tick were settled twice, which could refuse the turn; a stay ending just over twelve hours before the hearing could still leave too little time for a long road |

Round 3's three minor points were fixed after it, with tests, and were not read again. Left as it is: fleeing another law's cells
doesn't move the hearing, and whoever grew wary finds out only the last name they had believed, if they remember something of it.

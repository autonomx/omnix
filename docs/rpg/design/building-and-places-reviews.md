# Reviews of Building and changing places: what stands can fall, and what is missing can be built

What each review of [building-and-places.md](building-and-places.md) found and what was done about it. The plan alone
says what is to be built. Section numbers are the plan's, as the draft that was read had them.

## First draft, 2026-12-22

**Codex review, round 1 (2026-12-22, at max effort).** Verdict: not satisfied. Two blocking points, nine major, one minor. It
read the code and ran nothing. Every point was checked in the code and holds.

| Review point | Second draft |
|---|---|
| R1-1, blocking. "No design is asked for" goes against Q-16, and a building with a description is designed when it is first drawn anyway | Taken (8.4): a raised place gets a design of the campaign's own, like any place the story added. A ruin's inside is drawn by code as a new revision of the stored grid |
| R1-2, major. Spared places were left out of the pick, so they could never be damaged, against scenario 2 | Taken (4, 5): they stay candidates, and the cause leaves them `damaged` at worst |
| R1-3, blocking. `clear` had no state to end in: the place would stay in the world with its roads | Taken (3, 6.1): a fifth condition, `cleared`, for raised places only, with what refuses it. The council's clearing is its own path (9.4) |
| R1-4, major. No reading leads to `build` or `burn` | Taken (8.2, 14): the families, the choices the scene lists, the slots, and a table from the line to the mechanic, with the prompt's golden and the intent gate |
| R1-5, major. Moving steps in `days_of` misses lessons, meetings, services and facts, which `whereabouts` asks first | Taken (3.2): the condition is applied once, to the answer of `whereabouts`; whom it doesn't move is listed |
| R1-6, major. The order of a finished repair, an author's outcome and a new cause on one day wasn't said | Taken (4, 6.3, 6.5): the midnight's order, and what each does to an open work |
| R1-7, major. Two payers could open two repairs of one place, and a paused work held the place for ever | Taken (6.1, 6.3, 6.4): one repair for a place, later payers join it; no `paused` state; a gift that waits 30 days for coin passes to whoever's task it is |
| R1-8, major. The event's `place` is its scope, so a building's id there would end the event's effects | Taken (4): a field of its own, `building_id`, for a fire in a settlement |
| R1-9, major. Weather and festivals weren't a day-indexed input, so many days at once would differ | Taken (6.4, 10.1): `idle` by day, worked out before the days are run, and a public work counts from the day after |
| R1-10, major. `no_repair` was ignored by the queue | Taken (6.1, 7, 12): nobody can order it, and the release check warns |
| R1-11, major. A fire "in the abstract" where the world wrote no building would pass over the hero's | Taken (4): only when there is no candidate of any origin |
| R1-12, minor. Section 0 said rules can't use a place the game master invents; they do | Corrected (0) |

Found while checking, beyond the review:

- Q-917 widens what crime and law's Q-248 left out of its first version. The question says so now.
- Q-927 asked about a public work given by the hero, and no rule said how. Section 10.4 does.

It didn't check the validators from end to end, World Forge, the narrator's claims, the ambient talk's sources, the
disease overlay, or the other plans written the same day.

## Second draft, 2026-12-22

**Codex review, round 2 (2026-12-22, at high effort).** Verdict: not satisfied. Eleven of the first round's twelve points closed. Two new
points blocking, four major, and one of the first round's still open. It read the code and ran nothing. Every point was checked in the code and
holds.

| Review point | Third draft |
|---|---|
| R1-5 and R2-1, major. A held lesson is moved to the stand-in, but `lessons.counted` compares with the row's own place, so it would never count | Taken (3.2): whoever compares asks `stand_in` too. Work together at a shut workshop teaches nobody. Steps of an undertaking aren't moved at all, so their check stays |
| R2-2, blocking. A cleared place kept as a `locations` row stays visible to every reader that reads `locations` itself | Taken (3, 6.1, 14): the row leaves `locations`; its name is kept in `place_works.cleared` and asked for by one function. What must be gone first is a list, asked again on the day |
| R2-3, blocking. `place_works` had no way from the author's draft through publication to the campaign | Taken (12): a table of every place the section passes, who checks it, and what an upgrade takes over |
| R2-4, major. One overlay on the settlement's profile doesn't reach half of the public works' effects, and it isn't laid on when no law changed anything | Taken (10.1, 10.5): the exact function for each work, the overlay's order, and when it is laid on. Schools, bridges and market halls had effects no rule reads; they have others now. The infirmary waits for the disease plan |
| R2-5, major. `fact_claims` only checks what a world's fact effects name, and `deeds` only sees the hero | Taken (13): a claim check of its own, and `places_word` at midnight for what isn't the hero's doing |
| R2-6, major. Who gets what back from a shared account wasn't settled | Taken (6.3, 6.6): one payer, everybody else gives for good; one function closes every account |

Found while checking, beyond the review:

- People's lessons (`aspirations/lessons.py`) have no price, so "lessons cost 800‰" meant nothing for them. The school shortens
  their days, and lowers the price of the hero's own.
- A caravan's journeys are how many may start in a week, not how long they take. The bridge changes the road's time.
- Moving an undertaking's step to the square would have made a burglar rob the market. Steps stay where they were set.

It didn't check every reader of `locations`, every rule named in 10.1, World Forge and the editor, each release
validator, the narrator's prompts, or the ambient talk's sources.

## Third draft, 2026-12-22

**Codex review, round 3 (2026-12-22, at high effort).** Verdict: not satisfied, for two major points that are one matter. Everything else is
closed. It read the code and ran nothing.

| Review point | Fourth draft |
|---|---|
| R2-4, major, still open. The works' effects are named now, but not how the economy's day gets them while it runs | Taken (10.1): which effects go through the overlay and which rules ask for themselves; growth touches the overlay alone |
| R3-1, major. `economy_day` works out one model and `advance` uses it for the whole range, so a work finished inside it would count for nothing | Taken (10.1, 10.5, 14): `economy_day` asks for the model day by day and calls `advance` for one day at a time; what a day can change is in the book, growth now too. Scenario 19 compares one call with ten |

It didn't check the editor, every caller of the release checks, every reader of `locations`, or the disease plan's rules.

## Fourth draft, 2026-12-22

**Codex review, round 4 (2026-12-22, at max effort).** Verdict: not satisfied, for one major point. All the earlier ones are closed. It read
the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| R4-1, major. Section 6.5 said a finished public work gives no change, section 10.1 that it becomes a place | Taken (6.5, 10.1, 14): with a lot it gives `PlaceRaised`, without one it is only a row; the effect comes from the row in both. Scenario 20 |

Found while checking, beyond the review:

- A public work could have taken the last lot the hero was promised as a plot. It takes one only when more are free than that.

It didn't check every reader named in 10.1.

## Fifth draft, 2026-12-22

**Codex review, round 5 (2026-12-22, at max effort).** Verdict: not satisfied, for one major point. All the earlier ones are closed, and the
readers of 3.1 and 10.1 hold. It read the code and ran nothing.

| Review point | Sixth draft |
|---|---|
| R5-1, major. A bought house gets a place without a work, but the id came from the works' counter and the change names a work | Taken (8.3, 14): one counter, `place_works.count`, for every place raised; `work_id` is empty where no work made it |

Found while checking, beyond the review:

- Nothing said what happens to the building when the hero's holding is sold or seized. It stays, nobody owns it, and it is the first
  to be bought again (9.2, 14, scenario 21).

It didn't check every caller of the property and rest rules, or the narrator's part of 3.1.

## Sixth draft, 2026-12-22

**Codex review, round 6 (2026-12-22, at max effort).** Verdict: not satisfied, with no blocking point and two major ones. The point of round 5 is closed. It read the code and ran nothing.

| Review point | Seventh draft |
|---|---|
| R6-1, major. A place sold or seized and bought again gets a new holding, but its row still names the old one, and nothing says which holding a clearing ends | Taken (8.3, 9.2, 6.5, 14): the link goes one way, from the holding to the place; `holding_at` answers whose a place is now; a clearing ends that holding by a change of its own, and `PlaceCleared` is refused while a held one names the place. Scenario 23 |
| R6-2, major. The school's cheaper lesson was put on `learning.price`, which knows no settlement and no day | Taken (10.1): `lesson_price` beside it, asked by the three that name a teacher's price. Writings on sale stay as they are. Scenario 24 |
| A question: may the hero walk into the house they sold? | Answered (9.2): no. It is private and has no household |

Found while checking, beyond the review:

- The rooms built into a house, the year of its ruin and a work open on it had no rule for a sale. They have one now (9.2).

It didn't check every reader of a condition from start to end, every caller of the roads' times, or the way of `place_works` through publication and the editor.

## Seventh draft, 2026-12-22

**Codex review, round 7 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and one major. Both points of round 6 are closed. It read the code and ran nothing.

| Review point | Eighth draft |
|---|---|
| R7-1, major. A repair that is open when its place is sold goes on "as a gift", but the plan doesn't say who pays for it from then on, so the hero could still get the coin back | Taken (9.2, 6.3): the settlement's households become its payer, and what the hero paid moves to `given`. The sale says so first. Scenario 25 |

Found while checking, beyond the review:

- The other way round had no rule either: buying the place again while the repair is open. The payer changes back by the same rule.
- A place outside any settlement has no households to take a repair over, so there it is closed.

It didn't trace every reader of a condition through to what the player sees, nor every place that publishes or exports `place_works`. `road_minutes` doesn't exist yet, so its callers can't be checked end to end.

## Eighth draft, 2026-12-22

**Codex review, round 8 (2026-12-22, at high effort).** Verdict: not satisfied, with no blocking point and one major. R7-1 is closed. It read the code and ran nothing.

| Review point | Ninth draft |
|---|---|
| R8-1, major. A repair outside any settlement is closed by a rule that gives coin to the settlement's households and sells materials to its holders, and there are none | Taken (6.3, 7): every work has a settlement, fixed when it is opened: its place's own, or the nearest by open path (`word/travel.nearest_settlement`). Wage, prices, materials, hands and the closing are all that settlement's. With none in reach the order is refused. Scenario 26 |

Found while checking, beyond the review:

- The same gap was in the opening of such a work and in every day of it, not only in its closing: it had no wage, no prices and nobody to hire.
- A holding is always in a settlement (`property._rent`, `_buy`), so section 9.2's exception for one outside had no case. It is gone.
- A repair ordered by the hero outside a settlement was to pass "to whoever's task the place is" after 30 days without coin. It is nobody's task there, so it is given up after 90 days as others are (6.4).

## Ninth draft, 2026-12-22

**Claude agent review, round 1 (2026-12-22).** Verdict: not satisfied, with one blocking point, nine major and sixteen minor. It read the code and ran nothing. The owner had said to go on with the Claude review without waiting for Codex.

| Review point | Tenth draft |
|---|---|
| A1-1, blocking. Timber is made only near a wood, stone and metal only near a mine. Elsewhere a work can never be finished, and its prices can't be fixed when it is opened | Taken (6.2, 6.3, 6.4): a need is a worth at base prices, and what the market can't sell that day is fetched by the settlement's people at a fixed 1250‰. So the sum named at the order is a ceiling. Scenario 27 |
| A1-2, major. Q-923 leans on an "off" that the economy's activity setting doesn't have | Taken (10.2): a setting of its own. **Q-956**, open |
| A1-3, major. If `owner_of` answers the hero, everybody who asks it for a person of the world breaks | Taken (8.3, 9.3): `owner_of` stays; `is_heros` is a question of its own |
| A1-4, major. The council's opening can't carry a day of work on a building: it needs guards, and `work` picks the opening itself | Taken (6.6, 8.2, 14): `build:work:<work>`, paid from the work's account or unpaid. Scenario 34 |
| A1-5, major. No choice for giving up a work, or for finding a house bought earlier | Taken (6.6, 8.2): `build:stop`, `build:find`, with their refusals |
| A1-6, major. Somebody without a schedule stays in the ruin, or never goes back | Taken (3.2): the stand-in covers that source too, and is lent. Scenario 28 |
| A1-7, major. A stall that is built or bought back has no business, and one in a ruin still pays | Taken (3.3, 8.3, 9.2). Scenario 29 |
| A1-8, major. A second house can be bought while the first is being built | Taken (8.1): both roads ask the ledger. Scenario 7 |
| A1-9, major. Roads are filed by name, so a second "Your house" takes the first one's road | Taken (8.3): checked at the order and at the raising; the default carries the hero's name. Scenario 30 |
| A1-10, major. A proposal `works` among the others never comes up, or never passes | Taken, and reworked (10.2): a matter of its own once a season, with a default lean. Scenario 31 |
| A1-11, minor. No fire begins by itself | Taken (4): a small seeded chance. **Q-957**, open |
| A1-12, minor. Which endings are "by force" | Taken (4, 11): only a storm. `_occupy` says how. Scenario 32 |
| A1-13, minor. Growth must scale every figure made from the households | Taken (10.5), with a test against `derive` |
| A1-14, minor. Building costs as much as buying | Taken (6.2, 8.1): lower needs, and a plot at a fifth of the price |
| A1-15, minor. A workshop as `shop` is open all day to anybody | Taken (8.3, 9.2): every building of the hero's is `private` |
| A1-16, minor. Readers of what the hero keeps at a place | Taken (3.1, 9.2) |
| A1-17, minor. The surplus is worked out inside `draws` | Taken (6.4, 10.3) |
| A1-18, minor. A tenth of a small need is nothing | Taken (6.4): rounded up |
| A1-19, minor. A shut shop earns nothing to be repaired from | Taken (7) |
| A1-20, minor. `EconomyAdvanced` merges by key | Taken (14) |
| A1-21, minor. A debt also ends a holding | Taken (9.2): one function for all four ways |
| A1-22, minor. The price of a built holding | Taken (8.3) |
| A1-23, minor. The hero's sleeping place when the town falls | Taken (5, 9.4) |
| A1-24, minor. Q-927's answer isn't in the rules | Taken (6.6) |
| A1-25, minor. The overlay must be laid on for a closed holder, from step 1 | Taken (3.3, 10.1) |
| A1-26, minor. Arson's place in the law's tables | Taken (4.2): 4, 40 and 1 |

Found while checking, beyond the review:

- A trouble that lasts for years would have kept a council from ever building anything, if building waited for a quiet season. It comes up as well when the pressing issue was the last sitting's (10.2).
- `_sieges` reckons with walls at a fixed figure of its own when it asks whether a town is stormed. Neither the wall that was built nor the one that fell would have counted there (10.1, 11).
- With wages set aside first, a work with one day's wages left and no goods would have stood still for ever (6.4).
- A bee that has to buy its materials needs coin that nobody has. It fetches them for nothing (7).

It didn't check `place_works` through publication, the narrator's side of the new claims, every reader of `locations`, or which published settlements have a mine or a wood near.

## Tenth draft, 2026-12-22

**Claude agent review, round 2 (2026-12-22).** Verdict: not satisfied, with two major and eleven minor points. All 26 points of round 1 are closed. It read the code and ran nothing.

| Review point | Eleventh draft |
|---|---|
| A2-1, major. A building that has no place yet, in a hamlet without a council house: where the hero may work on it or give to it isn't said | Taken (6.6, 8.2): one rule, `works.at_hand`: anywhere in the work's settlement, or at its place. Scenario 34 |
| A2-2, major. Whole units are fetched, and where a day of the crew is worth less than one unit, a work never ends | Taken (6.3, 6.4): `fetching` carries a day's worth over to the next. Scenario 8 |
| A2-3, minor. A bought workshop opens no business today | Taken (8.3): only a stall opens one, bought or built. Scenario 29 |
| A2-4, minor. The market's tax can go over the "most" that was named | Taken (6.2, 6.4): the limit is on the day's sum with tax |
| A2-5, minor. The hero's hours can cost more than was reckoned for the hands | Taken (6.6): an eighth of the row's wage an hour, eight hours a day of labour. Scenarios 5 and 34 |
| A2-6, minor. The target isn't checked again at the sitting | Taken (10.2): asked again before the vote; then "no longer possible", at no cost. Scenario 31 |
| A2-7, minor. Fires come before their switch | Taken (4, 10.2, 16): the setting is built in step 2. Q-957 also asks about campaigns under way |
| A2-8, minor. `_sieges` reckons 1500‰ in villages too, so they would become easier to storm | Taken (10.1, 11): 1500‰ stays its least, 1650‰ with the work, 1000‰ only while walls are broken. Scenario 32 |
| A2-9, minor. The hero's own door still counts as locked | Taken (9.3) |
| A2-10, minor. Leftovers nobody deals in | Taken (6.3): the town's people get them for their own use |
| A2-11, minor. Nobody drops the old finished rows | Taken (6.3, 14): the works' step of the day, by `EconomyAdvanced.works_dropped` |
| A2-12, minor. A holder's repair lowers what a stake in it pays | Taken (7): said, and meant |
| A2-13, minor. Three small things about the council's matter: legitimacy, wording, a waiting petition | Taken (10.2). Scenario 31 |

Found while checking, beyond the review:

- The hero's own labour would have outrun the materials, since fetching went by the crew alone. It counts the hero's hours too (6.4).

It didn't check `place_works` through publication, bundles and import, the narrator's claim check for a ruined place, the size of the intent prompt, every reader of `locations`, how raised places are drawn on the map, or whether the balance figures of sections 10 and 16 are right.

## Eleventh draft, 2026-12-22

**Claude agent review, round 3 (2026-12-22).** Verdict: not satisfied, with three major and six minor points. All 13 points of round 2 are closed. It read the code and ran nothing.

| Review point | Twelfth draft |
|---|---|
| A3-1, major. The last unit of a group often never comes, so a damaged house in a small hamlet is never finished and blocks the queue; with a big crew too much comes | Taken, in another way than suggested (6.2, 6.4): the last piece comes whatever its size, so no need is rounded up and the sum that was named stays the most. What a group doesn't need goes to the next the same day. Scenario 8 |
| A3-2, major. A work without coin goes on fetching and counts as worked on, so no wait ever begins and weeks of goods come at once | Taken (6.4): except in a bee nothing is begun that the cash doesn't cover, and a day with work is one that added something. Scenario 6 |
| A3-3, major. A raised place has no `land`, so its house would lie in no settlement | Taken (8.3), for public works too. Scenario 6 |
| A3-4, minor. Between announcement and sitting the treasury isn't looked at, only its running surplus | Taken (10.2): it holds at least its reserve. "More than" would always be no, since a treasury gives the rest away each evening. Scenario 31 |
| A3-5, minor. A village's broken palisade makes it easier to storm than if it never had one | Taken (10.1, 11): one level, and what each kind of place takes from it. Scenario 32 |
| A3-6, minor. The word tables aren't given the target | Taken (10.2): one helper for all who say it, and a line for "no longer possible". Scenario 31 |
| A3-7, minor. "The issue its last sitting dealt with" is `works` after a sitting on works | Taken (10.2): the latest decision on one of `ISSUES`, and the same rule for both questions |
| A3-8, minor. The way from the author names wrong places, and an upgrade to a newer release doesn't exist | Taken (12) |
| A3-9, minor. Wordings in 6.6 and 10.4, and scenarios 5, 6 and 8 | Taken |

Found while checking, beyond the review:

- Wages set aside before what is being fetched could leave goods that nobody can pay for. What is in `fetching` is set aside first (6.4).
- The crew would have used up the 100‰ that is meant for the hero's own hands. It never works ahead of the materials now (6.4, 6.6).
- `consequences.authored_outcome` keeps the game master off the facts an author's story waits for, and reads only the sections it knows. It must read `place_outcomes` too (12).
- `arc/acts.fact_scope` rates a fact by what reads it. An act that ruins a place would have counted as a personal matter (12).

It ran nothing and didn't check the balance figures (how often fires come, the pace of works, `surplus`), the web side, most of the files that read `locations`, or a bundle's import in detail. It only skimmed sections 0 to 2.

## Twelfth draft, 2026-12-22

**Claude agent review, round 4 (2026-12-22).** Verdict: not satisfied, with two major and four minor points. All nine points of round 3 are closed. It read the code and ran nothing.

| Review point | Thirteenth draft |
|---|---|
| A4-1, major. Any day with a few copper clears `late_since`, so a work in a poor village is never late and never becomes a bee; "has no council" has no test | Taken (6.3, 6.4, 6.6, 7, 10.4): the wait goes by what the work still lacks and begins again only when that has fallen by a quarter of the whole cost. A council is a polity or a market tax. Scenario 35 |
| A4-2, major. A district has no lots, no town map and no row of its own, and a raised place may become its anchor | Taken (new 3.4; 3.1, 3.2, 4, 4.1, 5, 8.1, 8.3, 8.4, 9.2, 10.1). Scenario 36 |
| A4-3, minor. The wages have no rule for rounding | Taken (6.3, 6.4): hours × wage ÷ 8 with the rest carried over. Scenario 37 |
| A4-4, minor. `government.offers` and the claims check say the matter too, and a decision keeps its target only when it passed | Taken (10.2) |
| A4-5, minor. `ISSUES` has four that the table of works doesn't name | Taken (10.2): read as "nothing" |
| A4-6, minor. What is still needed when something is given or sold; a last unit worth more; hunger and storm in one condition | Taken (4, 6.4, 6.6) |

Found while checking, beyond the review:

- A venue in a district has the kind `site`, not `building`, so no fire or siege would have had a candidate there. One function says what a building is (3.1).
- A place the stored atlas doesn't have is derived from the words of its name and description. The player's words would have decided what their house is on the map (8.4).
- In a district a new place could have moved the other venues and the map's window. Raised ones get their points last (8.4).

It didn't check the balance figures or the 720-day run, the web side, a ruin's stored grid, how a building without a host is drawn on a region's map, most readers of `locations`, or the prompts, goldens and a bundle's import in detail.

## Thirteenth draft, 2026-12-22

**Claude agent review, round 5 (2026-12-22).** Verdict: not satisfied, with one major and three minor points. All six points of round 4 are closed, and the rule for a wait that is too long held in every case it traced. It read the code and ran nothing.

| Review point | Fourteenth draft |
|---|---|
| A5-1, major. A raised place redraws every town in the world: the ids of all places and routes are in a town's seed. A stored lot's id holds a role that is dealt anew, so it gets lost; the first four exits become the gates; its road can bend others | Taken (8.1, 8.2, 8.3, 8.4): everything is drawn from the graph without the raised places and their roads, and these are laid on top. The lot is stored by its number, and a raised place keeps it. Scenarios 6 and 38 |
| A5-2, minor. A treasury gets its stall's takings only inside `draws`, after the works' step, so they never reach a work | Taken (6.4): the stall's part of `draws` is a function of its own and comes first. Scenario 35 |
| A5-3, minor. Nothing ends a bee when the hero buys the place back, and a holder would pay coin into a bee that never spends it | Taken (6.3, 7, 9.2). Scenario 39 |
| A5-4, minor. In a town too, `unit_at` lists raised places among those that made people live and work in | Taken (3.4) |

Found while checking, beyond the review:

- The atlas is read against the whole graph, and derived from the places' words where the world has none, so it is read against the base as well (8.4).
- `people_at_home` draws a town's made people in any building that looks like a house. The hero's would have been one of them, and every new one would have moved the others' homes (8.4).
- The turn has maps of its own beside the drawn ones, made by the same assembler. Both use the base (8.4).
- A campaign that keeps `state.world_graph` is mapped from that alone. Nothing makes one today; it is said (8.4).

It didn't check a campaign with a graph of its own, a published world's real roads and anchors, the web side, the prompts and goldens, or a ruin's stored grid.

## Fourteenth draft, 2026-12-22

**Claude agent review, round 6 (2026-12-22).** Verdict: satisfied. Its four points of round 5 are closed, and nothing blocking or major is open. It read the code and ran nothing. It agrees with the recommendations on Q-956 and Q-957.

| Review point | Fifteenth draft |
|---|---|
| A6-1, minor. The turn's own region map sets places on a grid by their number in the list, so one more place moves them all or falls outside the map | Taken (8.4): a raised place stands at its settlement's point, or its anchor's in a district, inside the map |
| A6-2, minor. The lots held by open works aren't in the graph, so a cached map doesn't know them | Taken (8.4): they are handed to `drawn_maps` and are part of its key |
| A6-3, minor. "Clearing one changes no other thing" isn't so when the roles were dealt anew in the meantime | Taken (8.4): the exception is said and accepted |
| A6-4, minor. With every house of the base map built on, the town's people have no house to be drawn in | Taken (8.4, 9.2): any unnamed building does then, and a bought house takes a lot that isn't a house while there is one |
| A6-5, minor. The hero's own repair isn't in the table of waits, scenario 39 lets a bee begin at once, and the crew of a bee that ends isn't said | Taken (6.3, 6.4, scenario 39) |

The answers to these five minor points were not sent back to it.

It didn't check, as nothing was run: a map drawn from any of this, the balance and the run of 720 days, the web side, prompts, goldens and the import of a bundle, a published world's real roads and district anchors, and a ruin's stored grid. It didn't read sections 10.1 to 13 again in this round.

## Fifteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 1 (2026-12-22).** The owner asked for it, since the earlier rounds had hardly looked there. Verdict: not satisfied, with eight major and seven minor points. It read the code and ran parts of the map code on the shipped worlds.

| Review point | Sixteenth draft |
|---|---|
| W1, major. A drawn map is kept for an hour under a key that has no condition in it, so a ruin is shown late and stays after a rewind; the turn that changes a place has no grid to store | Taken (8.4, scenario 13): the ruined ids are in the key; the ruin's plan comes first in `_interior`; nothing is stored at the fire, the next arrival stores it |
| W2, major. No screen shows plots, works or what the hero owns | Taken (14): a table of what is sent, a table of what is shown with its step, the cards, and the web's work in each step's gate |
| W3, major. `shut_markers` is for towns and one overlay only, a public place has no mark, and the kinds of marks are a closed list | Taken (3.1, 8.4, scenario 41): one `condition_markers` for both overlays and both maps, a new kind, and which mark wins |
| W4, major. A named building shows only once it was visited, so the hero's new house is an unnamed one | Taken (8.4, scenario 6): the hero's places and those they gave to are among the known ones |
| W5, major. The shipped worlds have next to no buildings, so nothing there burns and the balance run passes untried | Taken (12, 16): a table of the three worlds, an atlas for the Market Road, a warning at release, and a balance world with enough buildings |
| W6, major. The checks get ids only and can't tell a building, a size or a district | Taken (12): the launch's reading of places' land becomes a function both use, with the adopted atlas handed over |
| W7, major. An older install would open a world and drop the section | Taken (12): a detector in `bundle_version` |
| W8, major. The editor's page isn't registered, and a general page can't edit a play section | Taken (12): a panel with its fields, its registration, its words and its test, in step 1 |
| W9, minor. A road out that stays in the settlement | Taken (10.1, 12) |
| W10, minor. Opening conditions are laid down before places have a land | Taken (12) |
| W11, minor. A ruin would be designed | Taken (8.4) |
| W12, minor. The web contract in each step | Taken (14, 16) |
| W13, minor. No row for a work's name | Taken (12): `names.<kind>` |
| W14, minor. "The words the map has" aren't there | Taken (8.1): a rule |
| W15, minor. A raised place without a lot isn't in the browser's list | Taken (8.4) |

Found while checking, beyond the review:

- The map would have shown a fire before word of it came. The screen now goes by what the hero knows (3.5), which the check of the narrator's claims needed as well. Whether the owner wants that is Q-971.
- A turn's report sends the economy's day and every new word whole, so both would have told of a fire far away. Both are trimmed (14).

It didn't check painted surfaces under a town that changed, the upload page, the catalogue's versions, how it looks on a small screen, or a launch of an imported Vesper-9.

## Sixteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 2 (2026-12-22).** Verdict: not satisfied, for one major point; six are minor, and all fifteen of the round before are closed. It read the code and ran the map code on the shipped worlds.

| Review point | Seventeenth draft |
|---|---|
| W16, major. The day of the hero's last visit isn't kept, so an old word can turn a building they saw whole into a ruin | Taken (3.5, 14, scenario 40): `left`, the minute they last left a settlement or a lone building; the row keeps the minute of its event, `sound` included when it was heard |
| W17, minor. The Market Road has a building at launch, its inn | Taken (12): the table by the launch's own reading; no work on that world; `place_lands` derives on the campaign's graph. Checked by running `ground_places` on its source |
| W18, minor. At a journey's midnights the document already has the hero at the end | Taken (3.5): `hero_at`, for the words too |
| W19, minor. Conditions the author wrote have no `hero_knows` row | Taken (3.5): the launch writes them |
| W20, minor. A cleared place keeps what the hero knew of it | Taken (14) |
| W21, minor. The economy's day is trimmed already; `unheard` looks at words with facts only | Taken (14): the wrong item is gone, and `place_told` is a field of a word that `reported` looks for |
| W22, minor. The hero's own work far away ends and the map doesn't say so | Taken (3.5): who pays for a work learns what becomes of its building |

Found while checking, beyond the review:

- `SettlementLeft` keeps a day for "since you were last here", but only for twelve settlements, and stamped with the arrival elsewhere. It can't serve here (3.5).
- Politics' words have the fault of W18 today: a hero on the road hears at midnight what is told in the town they are going to (3.5).
- A field cleared in the editor comes back, since the save lays the form over the stored row. The rule for it is in the plan now (12).

It ran no tests, prompts, goldens or web build.

## Seventeenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 3 (2026-12-22).** Verdict: not satisfied, for one major point; two are minor, and all seven of the round before are closed. It read the code and ran short scripts on the bundles.

| Review point | Eighteenth draft |
|---|---|
| W23, major. With `to` at `near`, news from three days away teaches nothing, though the player reads the building's name in it | Taken (3.5, 13): `to` is gone. Such a word always has a text, which is told as written at every distance, so every telling teaches |
| W24, minor. The order inside `learned` isn't given, and an old fire told in the rebuilt town would win | Taken (3.5, scenario 40): `left`, the words, the works they pay for, and last what they see |
| W25, minor. The rule for clearing a field belongs to the forms of people and items | Taken (12): a cleared field is left out of the draft, which is replaced whole |

It agrees with the recommendation on Q-971. It didn't run `ground_places` on Vesper-9, whose bundle holds topics and no published revision, and didn't read the sections outside 3.5, 4, 5, 9.4, 12 to 14 and 16 again.

## Eighteenth draft, 2026-12-22

**Claude agent review of the web side, World Forge and world bundles, round 4 (2026-12-22).** Verdict: satisfied. W23 to W25 are closed, no blocking or major point is open, and one minor point is new. It read the code and ran nothing.

| Review point | Nineteenth draft |
|---|---|
| W26, minor. A work the hero gave a tenth to can be finished at midnight while they are far away, and nothing then teaches them | Taken (3.5, 13, scenario 40): whoever gave a tenth hears of it as a payer does, and every word of the midnight has `place_told` |

It advises "no" on Q-971, as the plan recommends. Not checked: Vesper-9's row in the table of shipped worlds, and whether `crime_word`, `family_word` and `stall_word` put a hero who is on a journey in the wrong place, as the midnight's words do today.

# Reviews of the code

The branch `rpg-building` against `main`, by a Claude agent that reads the code and runs its own scripts.

## Round 1, 2026-12-23

Verdict: not satisfied, for one major point.

| Review point | What was done |
|---|---|
| F1, major. One fact ends two works at once, each sells its leftovers to the same seller, and the second sale asks for coin the first already took: the change is refused and the turn with it | Fixed: what a seller paid is taken off before the next work is given up (`places/works.py`, `bought.py`). Test with three sizes of purse |
| F2, minor. The word of a repair the hero paid for could name another payer | Fixed (`word/world.py`), with a test |
| F3, minor. The hours the hero gave were forgotten at midnight, so a place they worked on was no longer known to them | Fixed: the work's row keeps `worked`, also once it is over, with a test |
| F4, minor. A council's running sum of surplus never came down to nothing | Fixed: a thirtieth goes each day, rounded up, with a test |
| F5, trivial. The plan said the wrong thing of where the last grid is kept | Corrected (13) |
| F6, minor. The help of "Settlements develop" didn't name what it switches | It names growth, the councils' building and fires |
| F7, minor. A clearing still waiting for its place could be dropped from the book as old | Fixed: such a row stays. There are few, and the book can't tell whether its place is gone |

The scenarios of section 16 that no test covered (12, 14, 17, 26, 27, 30, 35, 36, 37) are in `test_building_scenarios.py` now.

## Round 2, 2026-12-23

Verdict: not satisfied, for two major points. Round 1's fixes held. Each fix has its tests in `test_building_scenarios.py`.

| Review point | What was done |
|---|---|
| N1, major. The year of a ruin was never counted from the day it fell, so a holding older than a year had its ruin cleared at once | Fixed: the day the condition began is read by its right name (`places/lying.py`) |
| N2, minor. Goods the hero gave while the same were being fetched were still paid for by the work | Fixed: what is no longer missing is dropped, unpaid, as 6.4 says (`economy/works_day.py`) |
| N3, minor. Hours worked one at a time were paid less, or more, than the same hours at once | Fixed: the part of a copper left over is kept in the work's row (`BuildingGiven.rest`) |
| N4, major. A stall that was taken down took its takings and its stock with it | Fixed: the hero's own clearing settles it as a sale does (`property.settled`), and the council clears no stall with coin or goods in it (9.4) |
| N5, minor. A public work in a world's file that was wrong in two ways took the next, good one with it | Fixed: a row is taken out once (`places/authored.py`) |

One lead was left open: whether two repairs ordered on one midnight could count the same shopkeeper's coin twice. They can't: a
seller has one place, and only the seller at a place adds to its repair.

## Round 3, 2026-12-23

Verdict: **satisfied**. Round 2's fixes held, also in about 5,900 days of random play. Two trivial points, both fixed:

| Review point | What was done |
|---|---|
| R1, trivial. When a work's coin ran out in a stretch that went well, what the hero had earned past it was gone | Fixed: it waits in the work's row for its next coin, with a test |
| R2, trivial. The check of a world's file let the same public work stand twice in a settlement, or at the settlement itself | Both are found now, with a test. Two bridges on two roads are right, and so are two kinds in one building |

## Merged with stealth and intrigue, 2026-12-23

`main` at b16d07b8a3 was merged into the branch after round 3. No agent has reviewed the merge. The campaign's document moved to version 73, and to 74 with the next merge. Where the
two features meet, the merge settled:

| Where | What was settled |
|---|---|
| Setting fire in a disguise | Arson is one of the acts a guise covers; ordering a building is not |
| The hero doesn't know who sells a plot, or whom to ask for the gift | They are refused with the reason, as for any other person they don't know, and the screen offers no plot |
| Captives in a building | A building where somebody is held is spared by fires and sieges; clearing a ruin never names a captive whose place the hero hasn't learnt |
| Doors that ask for a certain dress | A ruined place's door asks for nothing |
| The court | It doesn't sit in a courthouse that is out of use |

The game master's direction prompt is version 12: the branch had changed its text without a new number. Tests: `test_building_intrigue.py`.

## Merged with life stories, 2026-12-23

`main` at b531a7fc98 was merged into the branch the same day. Life stories had taken document version 73, so this branch's is 74:
a campaign gets life stories' step first, then the `place_works` part. No agent has reviewed this merge either. The two features change different
things: nothing in buildings settles a trouble, moves a home or changes a person's work, which is what life stories record.
The intent prompt is version 49 and its text about plans version 3, since both sides had changed them.

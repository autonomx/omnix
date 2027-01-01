# Reviews of Production and farming

What each review of [production-and-farming.md](production-and-farming.md) found and what was done about it. The plan alone says what is to be built. Section
numbers are the plan's, as the draft that was read had them.

The first two drafts were read by the owner and by an outside review the owner passed on; what came of that is in the plan's sections 14 and 16.

## Third draft, 2026-12-31

**Agent review, round 1 (2026-12-31).** Verdict: not satisfied. One blocking point, nine major, seven minor. It read the code and ran nothing.
Codex has no usage left until 20 January 2027, so the agent's review is the whole review.

| Review point | Fourth draft |
|---|---|
| A1-1, blocking. A holding as "one more maker" doesn't work: a maker's stock goes to the shops each night, caravans load it, what is over is thrown away, so grain kept for the spring would be sold, spoiled or counted twice | Taken: the store lies in the holding's own row; goods enter the market only by a sale, in one change (10) |
| A1-2, major. The price sinks only for sales by hand; in the night's selling the order of ids decides who gets the shops' room | Taken: offers for the night, with the room shared by what each offers. A question for the owner, Q-1252 |
| A1-3, major. Market days bring a merchant already; nobody pays a contract | Taken: market days named; a contract sets its coin aside, with a table for each way it can fail (10) |
| A1-4, major. One yield for everybody, while the economy's output per person follows the wage of the place | Taken: the yield is set by the settlement's own figure (4.2) |
| A1-5, major. Machines break the bands of section 13 | Taken: a machine costs half of what it saves; the table in 9.1 is worked out again |
| A1-6, major. It isn't said what a crop is once it is in the market | Taken: it is the market's food; quality is paid in coin at the sale; what is eaten fresh is limited (4.3, 10) |
| A1-7, major. No account for a till or for a hand's savings | Taken: two new kinds of account in the coin book, and the order in which a till pays (10, 12) |
| A1-8, major. Patches, trouble and quality are in no row | Taken: a field's row counts them (12) |
| A1-9, major. Too few named people; bringing in one field takes a hand four days | Taken: harvest days with nameless hands from the farms around, a question for the owner (Q-1253); fields by the size of the settlement |
| A1-10, major. The order within a day isn't fixed, so a hand beside the hero hasn't worked yet | Taken: work goes up to the present minute, the rest at midnight before the economy's day (12, "When things happen") |
| A1-11, minor. Names already taken in the code (`HoldingChanged`, `holdings`, `stock`, `grow`, `husbandry`) | Taken: the code says *steading* (12) |
| A1-12, minor. The list of trades is closed at seven | Taken: said, with the eighth (12) |
| A1-13, minor. Both views can't give the same document byte for byte | Taken: the same ground, store, purse and clock (13) |
| A1-14, minor. The check of an hour's worth forgets rain | Taken (4.2) |
| A1-15, minor. The seasons move a price only from 0.9 to 1.15 | Taken: said plainly, so waiting pays in bad years (10) |
| A1-16, minor. The figures in the stories don't fit the tables | Taken (2, 8.10) |
| A1-17, minor. Lots in the pack | Taken: a lot keeps its kind and age until it is sold (5.3) |

Found while checking, beyond the review:

- The day a hand is hired from the town, the town's makers must have one fewer to take on (10). It comes from the review of [activities.md](activities.md), A1-3 there.
- Walking costs time in the pixel view now, so section 11 says which steps an act's minutes already hold.
- Steps 10 to 12 stood against the order the owner decided for the activities (Q-1233). The four other genres now come with their whole genre.
- The pixel view's plan took Q-1247 to Q-1251 on the same day, so the three new questions here are Q-1252 to Q-1254.

It didn't check: the simulation (there is none yet), the 5 ms and 6 KB, animals and breeding, crime over seed, inheritance, fairs, saving a turn without the narrator, how
units of food become meals, World Forge.

## Fourth draft, 2026-12-31

**Agent review, round 2 (2026-12-31).** Verdict: not satisfied. Four major points, eight minor. Of round 1 everything was closed but A1-2 and A1-4, which came back as A2-2 and A2-1.
It read the code and ran nothing.

| Review point | Fifth draft |
|---|---|
| A2-1, major. The yield has two definitions, and the table's figures fit neither | Taken: one rule, from the day wage, so 15% is left everywhere; a new table; "an ordinary hour" is defined, and the band is 1 to 2 2/3 (0, 4.2, 13, Q-1202) |
| A2-2, major. Sharing the shops' room by what is offered rewards whoever writes the largest number | Taken: shared by what each makes in a usual day, yours over thirty days; an offer is only a ceiling (10, Q-1252) |
| A2-3, major. The first hand always costs more than sixty beds bring | Taken: hiring by the morning or the hour, a question for the owner (Q-1261), and the first field comes with hands in step 5 (8.2, 9, 14) |
| A2-4, major. Taking a hand out of the pool changes nothing, since posts are at most four fifths of the households | Taken: a deduction names the employer who has one post fewer, in goods and wages; nothing for somebody out of work (10) |
| A2-5, minor. The night of an offer: two changes, the order of pay and sale, merchants | Taken: `StoreSold` beside the economy's change, with a test; pay after the economy's answer; offers count in what a place has to spare (10, 12) |
| A2-6, minor. Contracts: missing goods, a robbed load, a hired carrier, who buys, the coin at the end | Taken, each in the table (10) |
| A2-7, minor. The views differ for scattered squares and for fetching water | Taken: three free squares for each gap, one function for both, water in the act's minutes (11) |
| A2-8, minor. Whether turns of tending are quiet, and when the walk is sent | Taken (11) |
| A2-9, minor. The campaign's time pace would stretch the minutes | Taken: an act of tending names its own time (4.2) |
| A2-10, minor. Fine goods eat the shop's margin | Taken: four baskets a day at the better price; more only by the inn, a cook or an order (4.3) |
| A2-11, minor. The rent isn't named | Taken: a twentieth of what the squares bring (3) |
| A2-12, minor. activities.md still says `growing`, and points to step 12 | Taken there, in its seventh draft |

Found while checking, beyond the review:

- `_Day.staff` cuts posts only when there are more posts than households, and `make` and `payroll` both count filled posts. So one post fewer with the employer named does both halves of A2-4.
- A person hired for a morning is missing from their employer only for the hours you pay for.

It didn't check: hamlets, cities and Vesper-9 over a year of offers, four fields at once, bad years, animals and breeding, casks, crime over seed, inheritance, fairs, World Forge, saving a turn of tending without the
narrator, the 5 ms and 6 KB.

## Fifth draft, 2026-12-31

**Agent review, round 3 (2026-12-31).** Verdict: not satisfied. Three major points, six minor, nothing blocking. Eleven of round 2's twelve points were closed; A2-2 came back as A3-3. It read the code, ran no tests, and
worked out one simulated year of a village in memory with the economy's own code and this plan's rules added.

| Review point | Sixth draft |
|---|---|
| A3-1, major. A hand paid by the day loses 18% on a field, since a growing field has work for five hours only | Taken: hands are paid for the hours there is work, on fields too; a steady place costs more; a field can be sown in four parts (3, 4.2, 8.2, 9, Q-1261) |
| A3-2, major. The engine keeps one work for each person, so a hand for a morning would lose their job; and a maker isn't named by anybody's work | Taken: their hours stand in the holding's row and are laid over the day; `WorkChanged` only for good; free hours cost no employer; one function from work to account (8.2, 10, 12) |
| A3-3, major. With an average of thirty days a full barn can't be sold to the shops in spring | Taken: the average of a year, thirty days at least (10, 12, Q-1252) |
| A3-4, minor. Harvests, wages and sales in whole units and coins are wrong by up to three times | Taken: thousandths carried over in the row, and the wage in thousandths (4.2) |
| A3-5, minor. A contract's late load: after the week, and beside the next one | Taken: later goods count for the next delivery; the later ones move back (10) |
| A3-6, minor. The example in section 10 breaks its own rule | Taken: a maker of 78 a day, eight of yours |
| A3-7, minor. A harvest could take all four hands of a hamlet's farm | Taken: half of the posts at most (9, 10) |
| A3-8, minor. Seed has no price | Taken: a twentieth of the harvest at most (3) |
| A3-9, minor. Wording: Q-1261 missing in section 16; round 2 did calculate in memory | Taken, and said here |

Its sums, which the bench can be tested against: sixty beds over sixty days with a hand for 2 h 20 min leave 12.4 copper at a wage of 6, 16.5 at 8 and 19.6 at 9.5, after rent and before seed.

It didn't check: hamlets, places without a town a day away, cities and Vesper-9 over a year; several fields sown in turns; bad years; wages falling at other makers; animals, casks, crime over seed, inheritance, fairs, World Forge; the 5 ms and 6 KB; saving a quiet turn of tending.

## Sixth draft, 2026-12-31

**Agent review, round 4 (2026-12-31).** Verdict: **satisfied.** Nothing blocking or major is open. Four minor points. It read the code, ran no tests, and worked out in memory a field sown in four parts and two years of a full barn, the latter with the economy's own code and this plan's selling rule.

| Review point | Seventh draft |
|---|---|
| A4-1, minor. Hours agreed with a holding and hours of a stand-in can fall on the same morning, and neither note says which wins | Taken: agreed hours are a plan like any other, so the next colleague stands in; they count toward the twelve hours and the sleep (8.2, and own time's section 4) |
| A4-2, minor. "A sixth more than the field brings" is only true of a field sown in one go | Taken; sown in four parts a steady hand about pays for themselves (9, Q-1261) |
| A4-3, minor. A barn filled in autumn finds buyers all year only with a town a day away | Taken: the band is for such a village; on its own a place takes about two thirds (13) |
| A4-4, minor. Four wordings | Taken: the empty old place, one change or two, what is owed on a contract, a day with less than two hours of work (8.2, 10) |

It didn't check: hamlets, cities and Vesper-9 over a year of offers; hired hands and lent posts inside the economy's run; several fields sown in turns; long crops, bad years; animals, casks, crime over seed, inheritance, fairs, World Forge; the 5 ms and 6 KB.

After that round one sentence was added to 8.6: a child born during the campaign doesn't grow up in it (point A2-10 of the [activities review](activities-reviews.md)). No rule changed.

That sentence was overruled by the owner the same day (Q-1260): such a child is grown two years after their birth at the Brisk pace and can be the heir (8.6, step 9). No reviewer has read this change.

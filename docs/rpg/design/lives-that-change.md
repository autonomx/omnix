# Lives that change: relocate, courtship, organize

First draft, 2026-12-21. Undertakings' last group of step 6 (undertakings.md, sections 5 and 16): three kinds that
each belong to another system, so each needed its own short note first. Written by Claude, built where the
recommendations below say so; **every question here is open** until the owner answers.

## 1. What they share

They use undertakings' record, steps and talks (`kinds/talk.py`), and they answer no trouble: a pair World lives
chose, a place someone wants to be, a grievance several share. Undertakings' choice takes them up only for someone
with no trouble and no aspiration to answer (`choose._candidates`), and the undertaking's `why` says which
(`{"life": kind, "with": ...}`). What lasts is the other system's, by its own changes.

## 2. Courtship (family's)

**Built.** It picks nobody. World lives (`rules/family/lives.py`) pairs two of the world's people as a `couple` in its
season's turn; in the 90 days after, the one of the two with the lower id may court the other: two talks, one at
each one's place, both kept. Then how well they suit (`lives.compatibility`, the chance 50 and 5 a point, kept
between 10 and 90) decides: **warmer**, each side a step warmer and a kept `courting` way of knowing each other
(social life's), or **hurt**, each a step colder. Close kin of either who are at -1 or colder toward the other one
mind: each begins a `quarrel` with them. Without World lives there is none. Adults only; World lives already keeps
out the hero's partner and kin, anyone in a romance with the hero, the story's cast and the protected. Nothing
intimate is shown or told.

| Id | Question | Recommended |
|---|---|---|
| Q-723 | **Is courtship only the way there for a pair World lives chose?** | **Yes.** A second way of pairing people would double World lives' rates and its caps. **Built** |
| Q-724 | **What comes of it, and do kin get a say?** | Two talks; warmer or hurt by how well they suit; close kin cold toward the other begin a `quarrel`, which `make_peace` may answer. **Built** |
| Q-725 | **Does a courtship that goes badly end the couple?** | **Yes, through family's own parting**, with the reason, and not before the owner agrees: World lives' weddings read only the tie. **Not built**: a hurt leaves the couple to family, colder |

## 3. Relocate (a new part)

**Built (2026-12-21) on the recommendations, Q-726 to Q-728 open:** `rules/undertakings/kinds/relocate.py` answers a
`wants_out`, or a `wronged` whose doer is free and of the same settlement, when a settlement elsewhere, whose households
the economy keeps, has someone close kin or tied to them. One farewell talk with their closest person at home, then `HomeMoved` in the new part
`homes` (document version 67; `rules/homes.py`): `person_settlement` and so `residents` read it first, `routines`
gives them a day at home there with their old work left behind (`occupation.work_of` too), and the market pays their new town's households.
The limits are Q-727's: one a month from a settlement, never below six named adults, never one who works a broker's
floor or is the only one who heals, mends or officiates, and never anyone undertakings may not take (the watch, a
quest's, the story's). One who keeps a counter of the world's leaves only by handing it to an adult of their household
who keeps none (`relocate.successor`): the heir's work is that counter from the day they go (`WorkChanged`, a `hand`
row there for the keeper, at the keeper's hours when the jobs book can keep them, else a stall's), and the keeper keeps
no counter where they live now. The counter is the heir's from then (`occupation.handed`, `keepers_at`): it sells while
the heir is there and pays them, its hours are the heir's, and the heir stays while they keep it; one with a stall of
their own making stays. Q-728: allegiance is a settlement's, not a person's, so nothing of it moves; their creed goes with them (it is
their first home's), and they go to its service where they live now (`belief.days.at_service`).

Someone `wants_away` (after a wrong, a lost home, no work, a pressure on the town) goes to a settlement
they know of, on a road, to a place there. What lasts is where they live now, and every rule that asks where someone
lives must read it.

The rules that ask today, all from the world's own rows: `routines.whereabouts` (their written day), `word.reputation
.person_settlement` and `undertakings.people.residents` (who belongs where), the market's households and classes
(`economy/market_trade.household_of_person`), word's tellers, politics' allegiance, government and schism, belief's
congregations, crime's households of a place, the aspirations' and undertakings' settlement limits.

| Id | Question | Recommended |
|---|---|---|
| Q-726 | **Where does a moved person's day come from in the new settlement?** | **A new part, `homes`** (where someone lives now, since when, from where), a new document version. `whereabouts` reads it first: their written day is replaced by their new home, with any job they find there (`jobs`) over it. `person_settlement` and `residents` read it, and so everything above that reads those follows |
| Q-727 | **The limits.** | As the plan says: one a month a settlement, never below six named adults, never the only one who sells, heals or keeps the watch, never anyone a quest or the story needs |
| Q-728 | **Do households, allegiance and belief follow at once?** | Households and allegiance at once; their creed goes with them, and a temple's congregation counts them where they live now |

## 4. Organize (politics')

**Built (2026-12-21) on the recommendations, Q-729 and Q-730 open:** `rules/undertakings/kinds/organize.py` answers
a `short` (the issue `scarcity`) or a `wronged` from an act nobody was held for (`crime`), when two more adults of the
settlement have the same grievance open and their sovereign polity has no people's petition waiting. Two talks, then
`OthersPetitioned` (politics' change): kept on the polity as `people_petition`, ten a person on the issue at the
next sitting (half a hero's twenty), read like the hero's petition and cleared by the announcement or the sitting.
The trouble stays open. Up to five join (the leader and four), and a crowd of five is noticed (Q-730): word that a
crowd pressed the polity on the issue, released in their settlement, naming none of them.

Three or more people of one settlement with the same grievance under one polity join to press it:
who joins, and what the ruler's people notice. What lasts is politics': a petition, a bloc's influence, a crowd in
the square. It never decides a sitting or starts an uprising, and in a world without a government it does nothing.

| Id | Question | Recommended |
|---|---|---|
| Q-729 | **Which change of politics' does it make?** Working on a government is the hero's alone today (`PoliticalActDone`). | **One for others, `OthersPetitioned`** (the polity, the issue, who joined), which adds to that issue's support at the next sitting by the same rule as the hero's petition, at half its weight a person, three people at least |
| Q-730 | **What grievance counts?** | Three or more adults of one settlement with the same kind of open trouble that an issue of their polity answers: `short` the polity's relief, a `wronged` the watch left unanswered its law. The ruler's watch notices a crowd of five or more (word's news) |

## 5. Gates

Courtship: `src/tests/unit/rpg/test_undertakings_courtship.py`, the undertakings, social and family life files, the
characterization golden unchanged. Relocate and organize: none until built; built, the golden is unchanged (its days have nobody who wants out).

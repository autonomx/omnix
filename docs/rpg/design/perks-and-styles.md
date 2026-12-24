# Perks and styles: skills that change how you play, and a choice inside each one

**Status:** built, all seven steps, on branch `rpg-perks`, 2026-12-24; not on `main`. One Claude agent reviewed the
build and was satisfied in its second round. Section 13 has what was measured. The full suites and the intent, narration
and latency gates haven't been run.

The plan is its eighth draft, 2026-12-24. Revised after four outside reviews, which agreed with the direction and with
all twelve recommendations, and after three rounds with a Claude agent, which read it against the code and was
satisfied. It was the agent alone: Codex wasn't run. [perks-and-styles-reviews.md](perks-and-styles-reviews.md) says
what each review found and what was done about it. Checked against `main` at `f9c0c9d4a0`, document version 75, by
reading the code and counting what is in the three shipped trees. **Questions Q-1047 to Q-1058 (section 14) were
decided on 2026-12-24, every one as recommended,** but for Q-1055: the owner asked for all seven steps to be built at
once, on branch `rpg-perks`.

The owner brought a proposal for progression in the manner of Skyrim: skills that rise by use from 1 to 100, a
constellation of perks for each, a perk point at each level, and trades and teachers tied in. Most of its frame exists
here already. This note takes what is missing.

**The heart of it: a skill should change how you play, not only how often you succeed.** Two swordsmen of the same level
should fight differently: one waits for the foe's mistake and answers it, the other stands in front of a friend. Today
they differ by +1.

There are four parts, in the order they should be built:

- **A. Pacing** (section 3): a full practice bar stops wasting practice, and failing at something that isn't easy
  teaches a little. Repeating the same try stops paying.
- **B. Perks** (section 4): passive abilities that a rule keeps, from a short closed list.
- **C. Styles** (section 5): two or three directions inside a main skill, each ending in its own mastery.
- **D. The star view** (section 6): the same tree drawn as constellations.

Every number is a first value for the playthrough suite and the balance run to tune, unless a question says otherwise.

## 0. Why: what the engine has today

| What | Where | What it doesn't do |
|---|---|---|
| Each world has its own tree: 3 or 4 paths, 2 to 4 skills a path, 3 to 8 abilities a path | `rules/player/tree.py`; [ability-trees.md](ability-trees.md) | No skill divides into directions, and nothing chosen rules out anything else |
| Skills rise by use: practice fills a bar, and a point then buys the rank, 0 to 5 | `rules/player/progression.py`: `practice`, `skill_needs` | **While a full bar waits for a point, further practice is lost,** and so is what the last practice overfilled it by |
| A check that succeeds gives practice, more for a harder one | `rules/checks.py` | A failure gives none, and nor does a success at a cost. **Succeeding at the same thing again and again pays in full each time,** in practice and in experience |
| A rank gives numbers: to hit, damage, defence, checks, pool, cost, cooldown | `tree.RANK_EFFECTS` | Most are "+1 to its checks" |
| Abilities may ask for a rank, a level, an earlier ability, an augment | `progression.ability_needs` | Few build on another |
| Passive abilities may be written | `tree.effect_check_errors`, `held_abilities.uses` | They may carry story hooks only. The coverage table's row `ability.passive` says "not built" |
| One reaction between the hero's turns, a blow at a foe who flees | `rules/combat/others.py`: `hero_reacts` | No answer to a foe who misses |
| One tree view: paths as tabs, a chain of ranks for each skill, its abilities as branches | `RpgGrowthTree.tsx`, from `rules/player/growth_view.py` | It reads as a list. The whole shape of a hero can't be seen at once |

**Counted in the three shipped trees:**

| | Aurelia | Market Road | Vesper-9 | Together |
|---|---|---|---|---|
| Skills | 12 | 11 | 11 | 34 |
| Abilities | 27 | 24 | 25 | 76 |
| … that are passive | 0 | 0 | 0 | **0** |
| … that build on another ability | 5 | 4 | 4 | **13** |
| Skills no ability asks for | 2 | 4 | 4 | **10** |
| Points to buy everything | 118 | 107 | 109 | |

A hero at level 9 has been given 16 points. So points are already scarce, and choosing already matters. What is missing
is something worth choosing between.

**The ten skills no ability asks for** are blades and herbcraft (Aurelia); athletics, deception, investigation and
performance (Market Road); close quarters, intrusion, negotiation and cover (Vesper-9). Raising one of them gives
numbers and nothing else. Two are a world's weapon skill for fighting hand to hand.

### What this plan leaves out of the proposal

| The proposal | Here | Why |
|---|---|---|
| Skills from 1 to 100 | Five ranks stay (Q-1047) | A hundred steps need every check, blow and price balanced again and every campaign converted, for steps nobody can feel. Five ranks each make a difference, and the practice bar already shows the small steps |
| One list of skills for every game | Each world keeps its own | A world's skills are its own content, and no rule names one (AL021) |
| Smithing, alchemy and the like as skills | They stay trades | [professions.md](professions.md) decided this: trades have their own practice and their own teachers, and skills and trades don't pay for each other |
| A perk point at each level | Two points a level, as today (Q-1048) | They already buy ranks, abilities and attributes |
| Skill gains raise the character's level | Not taken | Experience comes from what the hero does, checks included. Two roads to a level would pay twice |
| Perks that add a few percent | Not taken | Ranks do that already. A perk here changes what happens |
| The model never awards progress | Already so | Code gives practice, points, ranks and abilities. The model only tells of them |

## 1. What the player sees

**An answer to a miss.** In Aurelia the hero has learned a perk of blades. The corsair's cutlass goes wide.

> *The corsair misses. **Answering blow:** you strike back at once — d20 14 + 5 = 19 against 13, 3 damage.*

They pressed nothing. It happens at most once between their turns, and the fight's log names the perk that did it.

**A failure worth something.** In the Market Road the hero tries to open the counting-house lock and fails.

> *… = 11 against 16, a failure. You learn something from it: stealth practice +7 (67/100).*

**A choice that shows.** At level 6 the player opens the tree. Blades has two arms. One is about waiting and answering,
the other about standing beside someone. Each says how it ends. The player rests the pointer on the last star of one
arm and reads: "Five steps from here: two ranks and three abilities, 9 points, and level 9." Below it is the bar that
practice fills, with what it still needs.

**A second try.** In Vesper-9 a fixer turns down the hero's price. With a perk of streetwise they may ask again at
once, without the disadvantage a second try has.

## 2. Principles

1. **A perk changes what happens. A rank changes a number.** If an idea can be said as "+1", it belongs in a rank.
2. **Nothing is sold that no rule keeps.** The engine holds a closed list of what a perk may do. A world names and
   describes its perks and chooses from the list, as abilities do today.
3. **Perks act by themselves.** There is no new button and no new thing to type, so nothing new has to be understood
   from a typed line.
4. **The game says when a perk acted, by its name.** One that works silently feels like nothing bought.
5. **Points make the choice, not walls.** A hero may mix styles. What they can't have is every mastery.
6. **Learning comes from risk, not repetition.** Nothing here should make doing the same small thing forty times a plan.
7. **Early fights get no more complicated.** The first perk of a style comes at level 3.

## 3. Part A: pacing

### 3.1 Measure first

[improvements-after-vesper-9.md](../improvements-after-vesper-9.md), section 4, already asks for this, and this plan
adds nothing to that work. Over 500 simulated turns: when each skill's bar fills, how long it waits, where the points
go, and which skills get practice at all. **No threshold is lowered before that.** The rest of part A depends on what it
shows.

It has a limit worth repeating: the simulated player spends its points on waiting skills first, so a person will wait
longer than it shows. So the note runs it three ways: skills first, evenly, and abilities first.

### 3.2 Practice carries over (Q-1049)

- **A full bar no longer stops practice.** It goes on into the next rank's bar, and what overfills a bar goes into the
  next. So a hero may earn up to two ranks beyond the one they have bought.
- **With two ranks waiting, practice still fills the next bar, but stops one short of full:** 199 of 200. What is over
  that is lost. Once a point has brought the ranks waiting **below two**, the next practice of any size completes it.
  With two waiting, one point does that. After retraining it can take more (rule 5).
- The point is still needed, one for each rank, and so is the level: a rank asks for a level one below it, as today.
- The bar shows both: "Rank 3 ready for a point. Toward rank 4: 60 of 200."

An example, larger than any single award today: rank 1 is bought, the bar stands at 90 of 100, and 400 practice comes.
Ten fill the bar and rank 2 is earned. 150 more earn rank 3. Now two ranks wait. Of the 240 left, 199 go into the bar
toward rank 4, and 41 are lost.

Why two and not without end: a hero who saved every point would otherwise buy rank 5 in a moment, in a skill they have
long stopped using.

**What must stay true** of the three numbers in a skill's row (`level`, the rank bought; `practiced`, the rank earned;
`xp`, the bar):

1. The rank bought is never above the rank earned, and neither is above 5.
2. `xp` belongs to the rank after the one earned, and is always below what that rank needs. At 5 earned there is no bar.
3. A rank is earned only while fewer than two are waiting.
4. **Buying a rank changes only the rank bought.** It lowers neither the rank earned nor the bar.
5. **An earned rank is never taken away.** Retraining takes back the ranks bought and keeps practice, as today, so more
   than two may wait after it. Nothing special happens then: rule 3 already says that no further rank is earned until
   fewer than two wait, and the bar goes on filling to one short of full. An example: rank 1 is bought, rank 4 is
   earned, and the bar toward rank 5 stands at 249 of 250. One point leaves two waiting, so the bar stays where it is.
   The second leaves one, and the next practice earns rank 5.

**The stored row can hold this already, but six places in the code work against it:**

| Where | What it does today | What it must do |
|---|---|---|
| `progression.practice` | Stops while one rank waits. Sets the bar to 0 when it fills, so what overfills it is lost | Fill as many bars as the award reaches, while fewer than two ranks wait. Then hold the next one short of full |
| `reduce_hero._spend_points` | **Buying the rank that was waiting sets the bar to 0** | Leave the bar alone |
| `requests.py`, an hour of practice | Refused while one rank waits | Refused only when it could add nothing: rank 5 is earned, or two or more ranks wait and the bar is one short of full |
| `growth_view._skill` | Shows one bar, for the rank after the one bought | Show the ranks waiting, and the bar for the next to earn |
| `requests.py`, the answer to "what are my skills?" | Says "practice full: a point buys the next rank" and no bar, while a rank waits | Say how many ranks wait, and the bar for the next to earn |
| The play screen, `RpgGrowthTree.tsx` and `rpgGrowthModel.ts` | Says "Practice full: a point buys rank N" and names the bar by the rank bought. Hides "Practise for an hour" while one rank waits | Show the ranks waiting, name the bar by the rank earned, and offer the hour whenever the server would take it |

The second is easy to miss: with only the first changed, practice would carry over and then vanish with the point. A
campaign saved with a full bar needs no conversion: its bar is already at 0 and sized for the next rank.

### 3.3 A first try teaches a little even when it fails, and a repeat teaches nothing (Q-1050)

| The final result of a check | Practice today | Proposed |
|---|---|---|
| A strong success, a success | the difficulty's share (10 at difficulty 13) | the same |
| A success at a cost | none | half |
| A failure at **moderate difficulty or harder** (13 or more) | none | half |
| A failure at something easier | none | none |
| **The same try again within two hours, whatever its result** | in full for a success, none otherwise | **none** |

- **A repeat teaches nothing, even when it succeeds.** Today it pays in full: a hero can sneak through the same
  room, or persuade the same person, over and over, and be paid each time. Paying for failures as well would make that
  worse, so both change together.
- **It gives no experience toward a level either.** A success earns experience in the same place in the code, and can be
  repeated for it in the same way.
- **This holds for a repeated working too, and there it takes two changes.** A working pays in two places:
  `checks.check` pays its practice and experience though it knows of the repeat, and `workings.finish` then calls
  `ability_use.spend`, which gives the 5 practice for using any ability and isn't told. So the check has to stop its
  pay, and `finish` has to hand the repeat on to `spend`. **The repeat still costs all it costs today:** its hours, its
  pool, its supplies, its cooldown. Other abilities keep their 5 for each use.
- **Reading the sky is a way round all this, and is closed too.** `forecast.py` pays 5 practice by itself, without
  `check` and without leaving a row in the list of checks. Its die is fixed for a region and the front that is coming,
  so once a reading succeeds, the next one does too, and pays again. So a reading, right or wrong, leaves a
  `CheckResolved` of a kind of its own, `forecast`, as a working does, with the region and the coming front as its
  subject and nobody as its target. **The same region and the same coming front within two hours pay nothing,** wherever
  in the region the hero stands, and nothing is paid while the list is full of recent rows (below). The roll and the
  answer stay as they are, at no disadvantage, and no perk acts on it. A wrong reading teaches nothing, since it is an
  easy check.
- **What that row touches:** `weather-and-seasons.md` and the rule's own docstring say that nothing is stored, and
  change with it. Everything that reads `CheckResolved` is gone through once: `outcome_facts.py` tells every one to the
  narrator, so a reading must be told as a reading and only once; the readers that go by a person, a quest's check or a
  kind (`noticing`, `as_seen`, `asks`, `progress`, `minding`, `deeds`) must pass it by.
- **Half is rounded down, and is at least 1:** 15 becomes 7.
- **The difficulty is the try's own**, the one `checks.py` already uses to measure practice. Weather, hunger or a poor
  tool don't make an easy thing teach.
- **Only practice.** A first failure gives no experience toward a level.
- Blows stay as they are: a turn in which a blow lands gives 5. A miss gives none, since a fight has many.

**Every place that pays practice,** so that none is forgotten:

| Where | What it pays | A repeat |
|---|---|---|
| `checks.check` | by the difficulty | **nothing** |
| `forecast.py`, reading the sky | 5 for a right reading | **nothing**, for the same region and front |
| `ability_use.spend` | 5 for a use | **nothing** for a repeated working. Any other ability as today: its cost and cooldown hold it |
| `fight._practice` | 5 a turn for each skill that landed a blow, or for defence when everything was held back | as today: it takes a fight |
| `requests.practise` | 5 for an hour | as today: the hour is its price |

**What counts as the same try.** One test decides both the disadvantage a second try has and whether it teaches, so the
two can't disagree. Today that is `checks.retried`, which answers yes or no. It is to give **the number of such tries in
the last two hours**, since the stronger `try_again` has to tell the first repeat from the later ones (4.2). A working
is handed the number as it is handed the answer now. It is the same try when all of these are the same, within two
hours:

- the kind of check, the place, and the person or thing it is aimed at. A check aimed at nothing, as sneaking is, goes
  by its kind and the place;
- the treatment, for medicine;
- **what the talk is about.** This is new, and the record doesn't hold it reliably today. Its `subject` is what an
  *ask* is made or met by (`disposition.aim`), and is empty when the thing named is one the person would give freely,
  sells, refuses or holds back. The turn then puts a quest's id there, if one fits. So asking a guard about the gate and
  then about his brother counts as asking twice.

**So a check's row gets a field of its own, `about`,** used for this test and nothing else. `subject` stays as it is,
since asks and quests are made from it.

- `aim` fills it with **the one fact or quest step of theirs that the line names,** by its id, whether or not it is an
  ask now. The same request then has the same name before the ask is made, while it is open and after it.
- A line that names nothing of theirs, and is taken for their one open ask as today, is about that ask. Asking somebody
  to join the party is about joining.
- A claim is about what it claims (`claiming.py` passes that already), and keeps it when a win turns the row's `subject`
  into an ask's.
- **Two names show two requests only when they are of the same sort:** two facts, two steps, or two claims of one kind.
  Across sorts it is a repeat, as it is today. One request can be read once as a quest's step and once as the fact that
  step is after, and a plain lie about who sent the hero can follow a claim of the same. Only joining the party differs
  from everything else. A "sent by" claim is compared with another by what it asks for, step or fact, by this same rule.
- **Otherwise it is empty:** nothing named, two things named, or something the code knows of no fact for. A quest's id
  never goes in. Only what the code can tell apart makes a new try, so two questions the person has no answer to are
  still the same try, as today.

**A subject left out matches any, on either side.** For a check that speaks to somebody, by `about`:

| The earlier try | The new one | The same try? |
|---|---|---|
| about the gate | about the gate | yes |
| about the gate | about his brother | no |
| a quest's step, to learn of the gate | the fact about the gate | **yes**, being of two sorts |
| about the gate | names nothing | yes |
| names nothing | about the gate | **yes** |
| names nothing | names nothing | yes |

In the code: `not earlier or not new or earlier == new`, or the two are of different sorts and neither is about joining.
`checks.retried` can compare one subject already, but gets the fifth wrong: only the new try's may be empty there.
Without that, a vague try followed by a clear one would be paid twice. A row saved before this has no `about`, and so
matches any.

**Which checks compare it:** persuading, deceiving and intimidating, aimed at a person or a creature. A creature has
nothing of its own to be asked today, so there a second try is always a repeat. Every other check ignores it, as all do
today:

- **haggling.** It is always about the seller's prices, and one win holds for all of them that day;
- one aimed at nobody. A disguise is one: a second look tried in the same place stays a second try;
- one aimed at a thing or a place. The same lock tried for another quest is still the same lock.

A change in the situation that isn't in that list, such as new evidence or a better tool, doesn't make it a new try. It
helps the roll as it does now. A working is compared by the ability worked and what it is worked on, as today: its
`subject` is that ability and is never empty.

**The list of recent checks** (`checks.history`) keeps the last 20 today (`reduce_hero.CHECKS_KEPT`), whatever the hour.
At ten minutes each that covers two hours. Once a check can take no time (`quick_work`, 4.2) it may not, and a try would
count as new because enough others came after it. So:

- **It keeps every check of the last two hours, and never fewer than the last 20.** Nothing is merged: whether a haggle
  was won today, whether somebody caught the hero lying, and whether a doorkeeper believed them are read from the same
  rows (`wares.haggled`, `claims.doubted`, `claims.vouched`).
- **It can't grow without end, because `quick_work` saves time once at most until the clock moves** (4.2). Every other
  check moves the clock by at least one step of ten minutes. That leaves about two checks a step, so under 30 rows.
- **If it ever reaches 60, it fails on the safe side.** The oldest row is dropped, and for as long as all 60 are from
  the last two hours, **every try counts as a repeat**: no practice, no experience, no `quick_work`, and for
  `try_again` a later repeat and not the first. This needs no mark of its own. What was dropped is older than all that
  is left, so by the time one of the 60 is more than two hours old, everything dropped is too. Nothing in the game
  should reach it. It is there for a later rule that makes checks free without thinking of this.

Paying for a first failure helps where it is most needed. The skills a hero is bad at are the ones that fail, and today
they are the ones that don't grow.

## 4. Part B: perks that a rule keeps

### 4.1 What a perk is

A perk is an ability of kind `passive` with a new field, `keeps`: one name from the closed list below. It has no cost,
no cooldown and no place on the hotbar, and it **can't be used by hand** (4.3). It is bought as any ability is, at its
tier's level **and its tier's rank** (4.5): 2 points, or 3 at tier 4.

**This doesn't undo the edge plan's decision.** [edge-reactions-and-sustain.md](edge-reactions-and-sustain.md), 4.2,
refuses a passive ability with `effect_ops`, because no rule applied one. That refusal stays. `keeps` is a different
field, and holds only a name that a rule keeps.

How one is written, here the stronger form that ends a style (5.4):

```json
{"ability_id": "the_open_door", "name": "The Open Door", "kind": "passive", "path_id": "gatewarden", "tier": 4,
 "level_required": 9, "requires_skill": {"skill_id": "blades", "rank": 4}, "prerequisites": ["patient_feint"],
 "keeps": "answer", "stronger": true, "style": "waiting", "mastery": true, "description": "..."}
```

- **`stronger: true` asks for the stronger form,** and only tier 4 may have it. A perk without it is the ordinary form,
  which may stand at its own tier or a higher one. At tier 4 an effect that has a stronger form must be written as that;
  one that has none, such as `first_steps`, may stand there as it is. The stronger form may also stand alone, with no
  ordinary one before it.
- **Every perk hangs on a skill of its own path** (`requires_skill` becomes required for it), and **works only through
  that skill**. A check perk works for checks made with it. For fights, see the next paragraph.
- **The same effect twice doesn't add up.** Two perks with one name in `keeps` count once, the better one.
- **What lasts is a number and the moment is an edge** (Q-619). Perks follow it: none gives a lasting number.

**Which weapon counts.** `tree.weapon_skill`, the rule a blow uses today, can't answer this. It looks for the skill's
words in the weapon's name, and **when nothing matches, or the hands are empty, it falls back on the hero's best weapon
skill**. That is kind to a blow and wrong for a perk: a perk of blades would work with a bow. So a perk has a stricter
test, and never uses the fallback:

- the weapon's name has one of the skill's words, **or** the weapon's own kind (knife, blade, blunt, polearm, bow and so
  on, which every item has) is one those words belong to. The second is needed because a cutlass, or a sword with a name
  of its own, holds none of the words. A weapon whose name says nothing is a blade by default, as everywhere else;
- empty hands count only for a skill whose words name fists;
- anything else: the perk does nothing, and the character sheet says so while that weapon is in hand.

`keep_hold` on a defence skill needs no weapon.

### 4.2 The first list

**Outside fights:**

| Name | What it does | From tier | Stronger form, tier 4 |
|---|---|---|---|
| `try_again` | Trying the same thing again within two hours isn't at disadvantage | 2 | The first repeat is at advantage. Later ones are plain rolls |
| `quick_work` | A strong success with the skill takes no time of its own, on a first try | 2 | |
| `second_chance` | Once a day, a failed check becomes a success at a cost | 3 | Twice a day |

**The order of a check,** so that nothing is decided twice:

1. the roll, with its edges. `try_again` works here;
2. the first result;
3. `second_chance`, which may change it. This is the **final result**;
4. the consequence of the final result, and its time. `quick_work` works here;
5. practice, by the final result;
6. the record of the check: its result, which is the final one and which every other rule reads, and, only when a perk
   acted, **the first result and a list of the perks that acted, each with what it did**. More than one can act on one
   check: `try_again` on its roll and then `second_chance` on its result.

A failure that became a success at a cost therefore shows that result's consequence and never the failure's, and gives
half practice if it was a first try. The consequence is worked out once, from the final result. The roll itself is
recorded as it fell, and the line the player reads names both results.

**What a perk did is said inside the roll's own line,** never as a line after it. Seven callers keep that line, and drop
the second one by its position, since they take it for the check's consequence and say their own: `locks.py`,
`trespass.py`, `cells_ways.py`, `following.py`, `free_ways.py`, `guise.py`, `hiding.py`. A perk's line put second would
vanish there, and the consequence it pushed to third would be shown beside the caller's.

- **`try_again` takes away one cause of disadvantage and no other.** Whatever else counts against the hero still does,
  whether it is a number, as tiredness and heavy armour are today, or a cause of its own. In the stronger form its
  advantage joins the other causes, and advantage and disadvantage cancel out as always. "The first repeat" means that
  the number of such tries within the two hours (3.3) is exactly one. A repeat still teaches nothing.
- **`quick_work`: the campaign's clock moves only in steps of ten minutes,** so "five minutes and not ten", as the first
  draft had it, would have saved nothing. A strong success is never certain, so this can't be relied on to do anything
  for free.
  - **Only on a first try** (3.3). A repeat takes its ordinary ten minutes, however well it goes and whether or not
    `try_again` helped it. Otherwise a hero could repeat an easy check without the clock moving, and since no time
    passed, the two hours would never run out.
  - **Once at most until the clock moves.** If a check at this same moment has already been saved, the next takes its
    ten minutes, whatever it is about. The list of recent checks shows that, so nothing new is stored. Without this a
    skilled hero could do one different thing after another, and gather practice and experience while the world stood
    still. With it, no more than two checks fit where one did.
  - **It saves the check's own ten minutes and nothing else.** The time a consequence adds stays.
  - **It reaches only checks whose time is the check's own:** see the table below.
- **`second_chance` is for checks of moderate difficulty or harder,** since it acts by itself: without that, the day's
  first trifle would use it up. **It is one chance a day for the hero, not one for each skill that has the perk.**
  Retraining doesn't bring it back.
- **The count is the hero's, and the check's own skill says how far it may go.** It helps a check when the day's count
  is below what the perk on *that* check's skill allows: one, or two in the stronger form. A hero with the ordinary form
  on investigation and the stronger on persuasion may be helped twice in a day, but the second time only in
  persuasion.
- **Its day** is counted from the start of the campaign (`clock // minutes in a day`, as the law counts), not taken from
  the world's calendar. The day a check begins in is the one that counts, though it may end after midnight.
- **A natural 1 never sets it off.** If that roll was a failure, it stays one. A natural 1 on an easy check can already
  be a success at a cost, and that doesn't change.

**Each rule that asks for a check says whether these two may act on it.** `check` gets two arguments for that, one for
each perk, and **without them neither acts**. It can't be told from `bare`, which only says that the check has no
consequence of its own: treating the sick isn't bare, and its result still belongs to health's rule. Nor can the check
see for itself that its caller sets another time, and then `quick_work` would be announced and save nothing.

| The check | `second_chance` | `quick_work` |
|---|---|---|
| A plain one, typed or from a button; picking a lock; hiding; talking, tricking or breaking a captive free; a claim about who the hero is; the evidence chest; what the road asks (`wayside.py`) | yes | yes |
| Theft; slipping into a closed place; telling a tale; following somebody; listening in; the moves against an undertaking; getting out of the cells | yes | no: they set their own time |
| Setting a fire | no | yes |
| A disguise; anything before a court; an ending of a quest; treating somebody; a working | no: what the result means is their own rule's | no |
| Slipping out of a fight or talking the foes down | no: one chance a day shouldn't end a fight | no: it is a turn of the fight |

- **Two callers turn no minutes back into ten**, and must keep the zero: the evidence chest (`cells_ways.py`,
  `rolled.minutes or MINUTES`) and what the road asks (`wayside.py`, `tried.minutes or TRY_MINUTES`). Neither says that
  it means a least time, and the check's own ten minutes is what both amount to.
- **A gate for the rest:** one test lists every place that calls `check`, with its two answers, and fails for a place
  that isn't in the list. For each that lets `quick_work` act, it plays a strong success and reads the clock after the
  whole turn, not only what `check` gave back.

**In fights:**

| Name | What it does | From tier | Stronger form, tier 4 |
|---|---|---|---|
| `answer` | A foe strikes at the hero by hand and misses: the hero strikes back at once, for half damage | 2 | Whole damage |
| `first_steps` | The first two points of ordinary movement in a turn are free | 2 | |
| `keep_hold` | The first heavy blow of a fight doesn't end what the hero sustains. It still hurts and wounds as much | 2 | |
| `fresh_foe` | Advantage on the hero's first blow at a foe nobody has hurt in this fight | 3 | |
| `step_between` | A foe strikes at a companion beside the hero: the hero takes it instead | 3 | The hero takes half its damage |
| `press_on` | A blow that brings a foe down gives 2 points back, once a turn | 3 | 3 points |

**`answer`**

- The blow was made by hand, against the hero, by a foe the hero can reach, and it missed. Shots, powers and whatever
  strikes an area aren't answered.
- **Once at most before the hero's next turn.** It uses **the one reaction** a fighter has between their turns
  (`distance.can_react`), the same one as the blow at a foe who flees. The hero's turn gives it back, not the number of
  the round. If it is used, or the hero is stunned, reeling or down, there is no answer.
- It is an ordinary blow with the weapon in hand, whose damage is halved at the very end, after armour, rounded down. If
  it hits, at least 1 is left: a blow that hits always does at least 1 today (`points.damage`). Someone who guards the
  foe may take it, as with any reaction.
- It comes right after the miss, inside the foe's turn. If it brings that foe down, the rest of their blows don't
  happen.
- Blows drawn by the hero walking away fall in the hero's own turn, and aren't answered.
- Half, because a blow is worth so much: a hero strikes twice a turn with a sword, so a whole extra blow each round
  would be up to half as much damage again.

**`step_between`**

- For a blow, a shot or a power aimed at **one** person. Never for an area.
- **Who takes an attack is settled once, before the roll:**
  1. a foe aims at a companion;
  2. if someone already guards that companion (`tactics.guard_of`), the hero's own Defend included, they take it. The
     perk isn't used and no reaction is spent;
  3. if not, and the hero has the perk, can react and stands where they must, the hero takes it. That spends the
     reaction, whether the attack then hits or misses;
  4. if not, the companion takes it.
- **After that nobody looks again**, not even someone who guards the hero. This needs care: `blows.strike` looks for a
  guard itself, and would hand a blow the hero has just taken to a companion guarding the hero. `foe_casting.let_off`
  settles the same thing separately for a power aimed at one person. On the fight tactics
  branch `shooting.cover` is a third: it works out for itself whose cover a shot meets, and would give the companion's
  when the hero takes it. All three are to use one function, and `strike` is to be told that the matter is settled.
- **One roll, against whoever takes it:** their defence, armour, cover and condition, never the companion's. What a
  power may not do to the hero, such as stun them, it doesn't do here either.
- The mastery halves the damage at the end, after armour and the campaign's own setting, rounded down. **At least 1 is
  left only if there was damage to halve.** An attack that does none, such as a power that only leaves a condition,
  still does none. Whether the blow was a heavy one is judged on what is left.
- "Beside" is as fight tactics will have it for guarding, once companions have squares. In a text fight, two people on
  one side always count as near, which would let the hero protect everyone from everything. So there it asks for one of
  two things: the foe who strikes is beside the hero, or hero and companion are fighting the same foe hand to hand.

**The rest**

- `first_steps`: ordinary steps and closing in, and hard ground still costs double. Not stepping clear, falling back or
  a charge. In a text fight closing in costs 2 and not 4. What isn't walked is lost, and never counts as points left
  over for defence.
- `keep_hold` saves **only what the hero sustains, and only from the loss a heavy blow causes**. The blow's damage, the
  wound and any crushing happen as they would without it. Being stunned, silenced or brought down still ends what is
  held, even if the same blow did that. It isn't used up when nothing is held.
- `fresh_foe` rests on **two separate facts**, each a mark on that foe's row in the fight:
  - **this foe has lost health in this fight, whatever took it**: a blow, a power, a companion, bleeding, poison or
    fire, their own power turning on them, or what burns on the ground. A blow that does no damage doesn't set it.
    Healing doesn't clear it, and a foe who comes into the fight already hurt has it from the start;
  - **the hero has already tried a blow at this foe.** A miss counts.

  The advantage is there only while neither is set. The foe is the one actually struck, after anyone guarding has
  stepped in. A power of the hero's, even one the weapon carries, and a thrown bomb neither have the advantage nor
  count as a tried blow, but if they hurt, the first mark is set.

  A foe's health falls in three places on `main` (`blows.strike`, a condition at the start of a turn in
  `runtime_turns.py`, and a power's backlash in `powers/risk.py`). Fight tactics adds a fourth, `ground_harm.py`. **All
  of them set the mark through one function**, with a test for each, so that a later way to be hurt has one thing to
  call.
- `press_on`: a blow with the skill's weapon, in the hero's own turn. It never brings the hero above what the turn began
  with.
- **No perk makes a weapon cheaper.** Q-664 decided against that as the strongest bonus there is. `first_steps` and
  `press_on` don't touch the limit of 14 points a turn, since neither adds to what a turn begins with.

**The list is short on purpose.** One more name needs a rule that keeps it, a row in the coverage table, tests, and a
word in the authoring prompt. Perks for stealth and for travel are wanted, and come after those rules have been read for
what a perk could change in them.

### 4.3 It works by itself, and only by itself

Being left out of the lists isn't enough. Today `ability_use.not_ready` doesn't look at an ability's kind, so a passive
one can be used by its id or its name. **Each use would then give 5 practice for nothing:** a perk costs nothing and has
no cooldown, and only an ability whose written effects no rule keeps is left out of that practice.

- **`not_ready` refuses every ability that isn't active, before it looks at anything else.** Every use the hero makes
  goes through it, in a fight or out of one: a typed line, a button, a hotbar slot, a call to the server. An ability
  with no kind written counts as active, as `combat/offers.py` has it.
- The answer is "Answering Blow works by itself when its moment comes." It takes no time. There is no `AbilityUsed`, no
  practice, no cost and no cooldown.
- **The hotbar refuses one already** (`ability_use.set_hotbar`), in much the same words. That stays, and gets a test.
- A narrative trait is refused in the same way, with "is part of who you are" for its words.

### 4.4 One reader

A new module, `rules/perks.py`, is pure and answers one question: does the hero have this effect now, through this
skill, and from which perk? The rules ask it and apply the effect themselves: the check rule, the reactions, the fight's
prices, the edges, the held abilities. So each mechanic keeps its one owner, and no second system of bonuses grows
beside the first. The stricter test for a weapon (4.1) lives here, and `tree.weapon_skill` stays as it is for blows.

### 4.5 What the checker refuses

- a name not in the list, a tier below the one the list gives, or a stronger form below tier 4 or where the list has
  none;
- `keeps` on an ability that isn't passive, or `stronger` without `keeps`; an ordinary form at tier 4 of an effect that
  has a stronger one;
- a perk, or any step of a style, that asks for less than **its own tier's rank** in its skill. Today an ability of tier
  2 or 3 that builds on another may ask for no rank at all (`tree._check_ability_row`);
- a perk with `effect_ops`, a cost or a cooldown;
- a perk on a skill it can't work through: a fight perk needs a weapon skill, a check perk a skill with checks. `answer`
  and `step_between` need a skill whose weapons strike by hand; `keep_hold` may also hang on a defence skill;
- **a check perk that can't act on any check its skill covers,** by the table of callers (4.2). It is the skill's own
  `checks` that count, not its name;
- the same effect twice on one skill, unless the second is its stronger form and has the first somewhere before it in
  its `prerequisites`. This rests on the line and not on a style, so it still holds when a style is dropped (9);
- more than half of a path's abilities as perks: a hero needs things to do as well.

This check is made when a tree is adopted, and stays out of `playable_errors`: a tree that fails that one is replaced by
the generic tree without a word. The shipped worlds are copied in unchecked, so the trees' own tests hold them to it. An
installed world with an odd entry goes on playing, and that perk is shown as "Story only", as today.

## 5. Part C: styles

### 5.1 What a style is

**A style is a line of three or four abilities on one skill, each asking for the one before it, that ends in a
mastery.** A skill has none, two or three. The first ones written have two styles of three steps (5.4).

**Each step is of a higher tier than the one before it.** The checker asks that of every earlier ability already
(`tree.py`). So a line of three has tiers 2, 3 and 4. **A line of four has tiers 1, 2, 3 and 4, and opens with an active
ability**, since no perk comes below tier 2.

An example, for a skill with blades. These are not names for the engine. **The third column shows what a later style
could be. The first content has two styles for a skill** (5.3), here the first two:

| Tier | Waiting and answering | Standing in front | Later: striking first |
|---|---|---|---|
| 2 (level 3, rank 2) | `answer` | active: that foe strikes worse for a while | `first_steps` |
| 3 (level 6, rank 3) | active: a feint, and the hero's next blow lands better | `step_between` | active: a strike that quickens the hero |
| 4 (level 9, rank 4), mastery | `answer`, whole damage | `step_between`, half its damage | `press_on`, 3 points |

And for a skill of bargaining, which must be the one that covers haggling (5.3):

| Tier | Asking again | Never leaving with nothing |
|---|---|---|
| 2 | `try_again` | active: a better next word when haggling |
| 3 | active: a better next word when haggling, the stronger one | `second_chance` |
| 4, mastery | `try_again`, the stronger form | `second_chance`, twice a day |

- **Each style has at least one perk and one active ability.** One made of perks alone gives nothing to do.
- **An active ability may do only what a rule already keeps.** The ones above are written with `modify_next_check` (on
  the hero's next blow, on haggling, or on that foe's blows) and `quicken`. A feint that *draws* a blow, or a taunt, has
  no rule today, and only powers may leave a condition on someone. Such an ability waits until its rule is built and
  tested.
- **On a skill for checks, an active ability helps a check that same skill covers.** The authoring prompt and the
  reading of written content hold to this, not the checker, since some abilities help with no check at all.
- The two masteries of a skill must differ in what they do. That is why the check perks have two stronger forms.
- A line's abilities may be ones the tree has now. Several of today's fit.
- `keep_hold`, `fresh_foe` and `quick_work` are in none of these lines. They suit a defence skill, a hunter's weapon and
  a craftier skill.

### 5.2 Does choosing one lock out another? (Q-1051)

**Recommended: only the masteries.** A hero may learn from every style, but holds **one mastery in each skill**.

What it costs, for a hero whose path starts them at rank 1:

| | Points |
|---|---|
| Ranks 2, 3 and 4 of the skill | 3 |
| One line of three, mastery included | 7 |
| **A finished style** | **10 of the 16 a hero has at level 9** |
| The second line without its mastery | 4 more |

So the points already make it a real choice, and a hard wall would only punish trying something. The one mastery is what
makes two masters of blades different at any level. Retraining gives the points back, as it does today, so a choice can
be regretted.

**A mastery is written as one, and never guessed.** The tree's code calls every ability of tier 4 a capstone
(`tree.is_capstone`), and the three shipped trees have twelve. They stay what they are: ordinary abilities at the top of
a path, as many as the hero can pay for. A mastery has `mastery: true`, and only one of those in a skill rules out
another.

**And it isn't a need.** `ability_needs` lists what a hero may still get: a rank, a level, an earlier ability. "Not a
master of the other style" can't be got by playing on. So the exclusion has a function of its own and a state of its
own, **closed**: "You are a master of <the other style>. Retraining would open this." A closed star is left out of any
count of steps to it.

### 5.3 Which skills get them first (Q-1052)

Two skills in each world. **A perk works only through its own skill, so a skill's checks matter here and not its name.**
What each covers in the shipped trees:

| World | A weapon | A skill for checks | What that one covers |
|---|---|---|---|
| Aurelia | blades | **persuasion** | persuade, haggle, deceive |
| Market Road | none: deception instead, which covers deceive | investigation | search, notice |
| Vesper-9 | close quarters | **streetwise** | persuade, haggle |

Persuasion and streetwise have abilities already, and those can serve as steps. Earlier drafts had herbcraft and
negotiation, since no ability asks for them. But herbcraft covers climbing alone, not herbs or the sick, and negotiation
covers threats and climbing, not bargaining. Styles about haggling or healing would have done nothing there.

**Threats leave little to try again.** An outright failure at threatening somebody ends the talk until the next day
(`threats.answer_threat`), wayside strangers and companions apart. So a skill that covers only `intimidate` gets
`second_chance` and not `try_again`, and one that covers climbing too gets its perk with the climbing in mind.

**The other six of the ten that give nothing but numbers get one perk each,** for a check they cover: herbcraft and
athletics (climb), performance (intimidate), intrusion (sneak), negotiation (intimidate, climb), cover (deceive). So
does any path that would still have none. Whether herbcraft ought to cover `medicine`, as its name says, is a change to
that world's content and to its golden, and isn't part of this. The Market Road's swordsmanship has abilities already,
and would be the next to get styles.

Two styles each to begin with, not three. This is written content, about 12 new abilities a world, fewer where one of
today's fits. The owner reads it before it goes in, as with the quests.

### 5.4 In the data

- A skill gets `styles`: two or three of `{style_id, name, summary}`. An ability gets `style`, and the last of a line
  gets `mastery: true`. A perk has `keeps`, and `stronger: true` for the stronger form (4.1).
- The checker holds a style to: one skill; three or four abilities in one line by `prerequisites`; a perk and an active
  ability among them; tiers that rise at each step; **exactly one mastery, at the end, at tier 4**. `mastery` anywhere
  else is refused, and so is a `style` the skill doesn't have.
- **A path may have 14 abilities and not 8.** The shipped paths have 5 to 7 now. Two styles of three, and a perk for
  each of two other skills, bring the fullest to 14, Vesper-9's memory broker, if none of today's serves as a step.
  Points stay two a level, so a larger tree means more choice and not more power.
- **The limit comes first, and the shape of a style second.** Written content and World Forge's prompt ask for two
  styles of three steps, and one skill with styles on a path. A fourth step or a third style is allowed only where the
  path still stays within 14: three styles of four steps are 12 abilities by themselves.

**The limit of 8 and an ability's fields are held in more than one place,** and all of them change together, or a world
passes one check and fails the next, or loses its perks on the way:

| Where | What changes |
|---|---|
| `tree.ABILITIES_PER_PATH` | 3 to 14. `playable_errors` reads it, and so an installed world is held to it too |
| `tree.normalized_tree` | Builds each skill and ability from a fixed list of keys, and drops the rest without a word. It must carry `keeps`, `stronger`, `style`, `mastery` and `styles` |
| `tree._check_ability_row` | Refuses a passive ability without `effect_ops`, `hooks` or `influence_tags`. `keeps` must count as one of them |
| `progression_authoring.py` | The prompt's own words for the limit, the counts it sends, and the prompt's version |
| `TreeAnswer`, the model's answer | It must **declare** `keeps`, `stronger`, `styles`, `style` and `mastery` or say they are allowed inside a skill and an ability: a part a structured provider isn't told of never comes back |
| The world editor and the installer | Accept and show what the checker now allows |
| [ability-trees.md](ability-trees.md) and the trees' tests | The new limit, tried at 14 and at 15 |

An older Omnix refuses a path of nine. That is one more reason for the file's new version in section 7.

## 6. Part D: the star view

**The same tree, from the same data, drawn as constellations.** `growth_view.py` already sends every rank and ability
with its state, its needs and what it asks for before it. The view adds no rule and asks the server for almost nothing
new: the styles, and the points and ranks still needed to reach a star.

**The server says what can be bought, and why not.** The star view never works that out for itself. It draws the states,
needs and ways that `growth_view.py` sends, and the list draws the same ones, so the two can't disagree.

- **One constellation for each skill, and one path on the screen at a time.** Its five ranks are the bright stars along
  the middle, and each style is an arm. All 34, or even a world's 12, in one sky would be a picture and not a tool.
- **Owned** stars are lit and joined. **Can be bought** ones pulse softly, or are ringed if the reader asked for less
  movement. **Locked** ones are dim, and **closed** ones (5.2) are crossed. State is never told by colour alone.
- **The practice bar stays in sight** for the chosen skill, with the ranks that wait for a point.
- Pointing at a star shows what it does, what it needs, and **the whole way there from where the hero is**: the steps,
  the points and the ranks.
- A filter: all, what I have, what I can buy now.
- Drawn as SVG by code, in the theme's own colours, light and dark. No generated pictures.

**The list stays** (Q-1053). It is what narrow screens, keyboards and screen readers use, and a button changes between
the two. The star view begins as the choice. It becomes the first thing shown on wide screens when people who play have
found their next purchase in it as fast as in the list. It comes last because it is only as good as what is in the tree:
today ten of 34 skills would have nothing around them.

## 7. State and owners

| What | Where it lives | Who changes it |
|---|---|---|
| Practice past a full bar | the skill's own row, as today | `progression.practice`, `SkillProgressed`; `PointsSpent` no longer clears the bar |
| Which perks and styles the hero has | the list of unlocked abilities, as today. A style isn't stored: it is read from what was learned | `progression.spend`, `PointsSpent` |
| When `second_chance` last helped | one small record beside the hero's growth: the day, and how many times | a new change, `PerkUsed`, from the check rule. Retraining leaves it |
| What a check came to before a perk changed it, and **every perk that acted, with what it did** | the check's own row: `first_band`, and a list `perks`. Kept only when a perk acted, as its edge and treatment are | `CheckResolved`, from the check rule |
| What a talk was about | the check's own row: `about`, when there is something to say (3.3) | `CheckResolved`, from the check rule |
| What a perk did in a fight: the reaction used, `keep_hold` spent, and the two marks on a foe's row (4.2) | the fight's own record, gone with it | the fight |

- `PerkUsed` goes into `MECHANIC_OWNERS` and `CHANGE_WRITES`, and `rules/perks.py` into the RPG system map.
- **`PerkUsed`'s record is the only new thing about the hero's growth that lasts.** Two records that are stored already
  gain fields that may be absent: a check's row (above), and a fight under way, with its marks. The list of recent
  checks may grow longer than 20 (3.3).
- Together they need a document version and an upgrade: the next free number when it merges, 76 as `main` stands. **A
  check's row or a fight saved before this reads as it did:** no field means that no perk acted, and that no mark is
  set. The upgrade doesn't write into old rows.
- A world's shared file gets its next version when its tree has `keeps` or `styles`, or a path of more than eight.
  Otherwise an older Omnix would drop what it doesn't know, or refuse the tree without saying why.
- No new randomness. `answer` rolls as any blow does, with a purpose of its own for its seed.

**Running campaigns** hold their own copy of their tree, so they stay as they are. Part A's rules reach them at once.
Perks and styles come with a new campaign (Q-1054). The one exception is a campaign from before growth trees: its
upgrade gives it the generic tree, and so that tree's perks.

## 8. What the narrator is told

- **Every perk that acted, by its name and with what came of it,** each as one more fact of the turn, and not only the
  last. The narrator may then write the answering blow, and its claims are checked against the outcome as with any blow.
- **Nothing about perks that didn't act.** Naming a hero's perks in every prompt would make them turn up in every scene.
- Failure's practice is a line of the game's own and isn't told.

Reading typed lines changes in one way: perks are left out wherever abilities *to use* are listed. They stay among what
can be learned. Since the reader isn't shown them, **code looks for a perk's name in the line, and only when the line
was read as using an ability**. So "I use Answering Blow" gets the answer in 4.3, and "I strike the corsair an answering
blow" stays an ordinary attack.

## 9. World Forge, the editor and shipped worlds

- **The draft's prompt** gets `keeps` and `stronger`, with one line on each name and the checks it can act on, and
  `styles` for one or two skills, no two on the same path, with two styles of three steps each. It stops saying that a
  passive ability has only hooks, and gives the new limit (5.4). It also says two things the checker can't mend:
  - **how large a path with styles must be.** Two styles as in 5.1 hold 4 perks in 6 abilities, and no more than half
    may be perks (4.5). So that path needs at least 8 abilities, or 10 with a perk on another of its skills. Dropping
    the styles leaves the perks, and wouldn't save such a tree;
  - `try_again` isn't for a skill that covers only threats (5.3).
- **The checker's findings** go back to the model as they do now, with the same two repairs. If a tree still fails only
  by its styles, they are dropped and the rest is kept: a world shouldn't lose its tree over them. **Dropping them takes
  every trace:** `styles` from the skills, `style` and `mastery` from the abilities. The abilities stay as ordinary
  ones, and the tree that is left is checked again from the start. A perk and its stronger form stay a sound pair, since
  that rests on the line (4.5), and the hero may then buy both of the abilities that would have been masteries. If
  something else is wrong with what is left, the tree has failed, and goes the way of any other.
- A larger tree is a longer answer. If drafts fail more often than now, styles become a second, separate request.
- **The world editor** shows styles and perks. A form to write them comes later.
- **The generic tree**, used when no model can draft one, gets a perk for each path and no styles.

## 10. What could go wrong

| Risk | What holds it |
|---|---|
| Perks make fights too easy. They cost nothing to use, so a point spent on one is worth more | Half damage for `answer`, and one reaction between the hero's turns; the balance run with and without each perk |
| A perk works with a weapon it has nothing to do with | Its own test for the weapon, without the fallback (4.1) |
| A perk that acts by itself is wasted on a trifle | `second_chance` asks for moderate difficulty; `keep_hold` and `step_between` aren't spent when they change nothing |
| One style is simply best | The balance run plays each style. Their win rates must lie within 10 points of one another |
| A fight becomes longer to read | One short line for each perk that acts. At most one reaction between the hero's turns |
| Early fights, already too long, get more to them | Nothing before level 3 |
| Masteries are never reached. They ask for level 9, the top of what the balance run expects after 500 turns, and rank 4, which the playtest found out of reach | Part A first. If rank 4 still comes too late, the mastery's level is looked at again before any is written |
| Failing on purpose, or succeeding at one thing over and over | Half practice for a failure, which has its own cost; nothing for a repeat whatever its result; nothing for failing at what is easy |
| A try repeated for free, or a perk "used" for its practice | `quick_work` helps first tries only (4.2); a perk can't be used by hand (4.3) |
| Practice is paid somewhere this rule doesn't reach | The table of every place that pays it (3.3), and a test that lists them |
| A perk is written for a skill that doesn't make the check it is about | The checker goes by the skill's own checks (4.5), and 5.3 lists them |
| One different thing after another, all in no time | `quick_work` saves time once until the clock moves (4.2); the balance run measures what is left of it (12) |
| Enough other checks push an old try out of the list | Two hours are always kept, and a full list makes every try a repeat (3.3) |
| An attack is handed on twice | Who takes it is settled once, by one function (4.2) |
| Fight tactics rewrites the same code | Fight perks are built on top of it, after it merges |

## 11. Build steps

Each is useful alone.

| Step | What | Needs |
|---|---|---|
| 1 | The pacing measure, for the three ways of spending | nothing. It is part of step 8 of the improvements note's order of work |
| 2 | Practice carries over, in all six places (3.2); a first failure that wasn't easy teaches, a repeat doesn't, a working's included, what a talk is about is part of the test, and reading the sky follows the same rule (3.3) | step 1's numbers |
| 3 | `rules/perks.py`, `keeps`, its checker, the refusal to use one by hand (4.3), the order of a check, the longer list of recent checks (3.3), what each caller allows (4.2), the three check perks, "worked by itself" lines, the list view | sections 1 and 2 of the improvements note |
| 4 | The six fight perks | step 3, and fight tactics on `main` |
| 5 | Styles, one mastery a skill, the **closed** state in the list view (`nodeState` in `rpgGrowthModel.ts` shows any state it doesn't know as locked, and `RpgGrowthTree.tsx` gives the reason only for a locked one), 14 abilities a path everywhere (5.4), the written content for three worlds, and the generic tree's perks (`growth._GENERIC_RAW`) | step 4 |
| 6 | World Forge's prompt and checker, the editor's view | step 5 |
| 7 | The star view | step 5 |

**When (Q-1055).** The improvements note recommends that no new system starts until typed lines are read well and early
fights are right (its decision E). This plan follows it: **only steps 1 and 2 belong to that work, and the rest waits.**

## 12. Scenarios and gates

For the playthrough suite. Practice and checks:

1. A hero with a full bar goes on practising, spends one point, and finds the next bar where practice left it.
2. One award of 400 at rank 1, 90 of 100: ranks 2 and 3 wait, the bar toward rank 4 stands at 199 of 200, and the rest
   is gone. A point is spent, and the next practice earns rank 4.
3. With two ranks waiting, an hour of practice is taken while the bar has room, and refused with its reason at one short
   of full. After retraining, no earned rank and no practice is lost. With rank 1 bought, rank 4 earned and 249 of 250,
   one point changes nothing in the bar, and after the second the next practice earns rank 5.
4. A first check of moderate difficulty fails and gives half practice, 7 where a success gives 15. An easy one gives
   none.
5. The same check succeeds twice within two hours: the second gives neither practice nor experience. A person who knows
   of the gate and of his brother is asked about each: the second is a new try, teaches, and has no disadvantage. That
   holds whether each is an ask, given freely or refused, and when an ask is made of one in between. A try that named
   nothing, followed by one that names a subject, is a repeat, and so is the other way round. Two haggles with one
   seller are repeats, and so are two tries with one creature, two disguises in one place, and one lock tried for two
   quests. A quest's id never makes a try new. **The same thing asked once as a quest's step and once as a fact is a
   repeat,** and so is a plain lie after a claim about the same person. Asking somebody to join after asking about the
   gate is a new try. The sky read twice before the same front pays once, also from another place in the region, and
   answers both times. A working repeated within two hours gives neither its check's practice and experience nor the 5
   for using it, and takes its hours, its cost and its supplies.
6. `second_chance` helps once, and again only the next day, across a save and a load. Two skills with the perk share the
   one chance, and retraining doesn't renew it. A check begun before midnight that ends after it uses the first day's.
   With the ordinary form on one skill and the stronger on another, the day's second failure is helped in the stronger
   skill and not in the other, whichever was helped first. A failed court plea, treatment or disguise stays failed.
7. It turns a failure into a success at a cost: the text, the time and the practice are all that result's, and nothing
   of the failure's consequence happens. The record shows both results and the perk. When `try_again` helped the roll of
   that same check, the record, the line and the narrator have both perks. An easy check doesn't use it, and neither
   does a natural 1. **On a picked lock** and at each of the other six callers that say their own consequence, the perk
   is named, and only one consequence is told.
8. `try_again` with something else against the hero: the second try's disadvantage is gone, and the other isn't. The
   stronger form gives the second try advantage, and the third a plain roll.
9. `quick_work`: a strong success leaves the clock where it was, and a plain one takes its ten minutes. A repeat that is
   a strong success takes its ten minutes too, with `try_again` and without. Two different first tries, both strong: the
   first takes no time, the second its ten minutes. The evidence chest and what the road asks take none either.
   With more than 20 checks in two hours, the first of them tried again is still a repeat. With a list of 60 made for
   the test, a new thing tried counts as a repeat, and teaches again once the oldest is more than two hours old.
10. A perk is used by its name, by its id and from the play screen, in a fight and out of one: refused each time, with
    no use, no practice and no time. Put on the hotbar: refused.

Fights:

11. A foe misses and is answered. A second miss before the hero's next turn isn't, whoever's it is and whether or not a
    new round has begun. After the hero's turn a miss is answered again. A stunned hero answers nothing.
12. The reaction goes to a foe who flees, and the next miss isn't answered. The other way round: a miss is answered, and
    the foe who then flees gets away without a blow.
13. A shot that misses isn't answered.
14. The answer brings the foe down between two of their blows: the second never comes, and the fight ends properly if
    that was the last foe.
15. Every fight perk of a blade does nothing with a bow, with empty hands, or with a weapon that matches no skill. It
    works with a cutlass, and with a sword that has a name of its own.
16. `step_between` with a companion who is already guarded: one blow, taken once, and the hero still has their reaction.
    An area strikes everyone in it.
17. `step_between` while another companion guards the hero: the hero takes the blow, and it isn't handed on. The same
    with a shot and with a power aimed at one person, each rolled once against the hero's own defence. When the hero and
    the companion stand in different cover, the shot meets the hero's. With the mastery,
    a hit for 1 still does 1, and a power that only leaves a condition does no damage.
18. The first blow at a fresh foe misses: the second has no advantage from `fresh_foe`.
19. A companion hurts a foe before the hero has struck at them: no advantage, and none after that foe is healed either.
    The same when poison or bleeding did it, their own power turned on them, or they stood in fire. The same when the
    hero's own power hurt them before the first blow, and when they came into the fight already hurt.
20. A heavy blow with `keep_hold`: what is held stays, and the damage and the wound are the same as without it. The
    second heavy blow ends it.
21. A heavy blow while nothing is held doesn't use up `keep_hold`. Being stunned ends what is held all the same.
22. `press_on` never gives more points than the turn began with, and `first_steps` left unwalked adds nothing to
    defence.

Styles and the rest:

23. A second mastery in the same skill is closed, and says why. After retraining it can be bought. Two of today's
    capstones on one path can still both be bought.
24. A tree with 14 abilities on a path is drafted, checked, saved, exported, installed and played. One with 15 is
    refused at the first of these.
25. The list and the star view show the same state and the same needs for every rank and ability.
26. A campaign begun before this loads, plays and levels as it did, but for the rules of part A. One saved in the middle
    of a fight goes on with it, and its old checks still count as tries.
27. A hero with no perks plays exactly as before: the published worlds' golden doesn't change in steps 3 and 4.
28. **The checker refuses each of these, one test for each, with a reason that names the ability or the skill:**
    - a style of one, two or five abilities;
    - one whose abilities hang on two skills or lie on two paths, that isn't one line by `prerequisites`, or whose tiers
      don't rise;
    - one with no perk, with no active ability, with no mastery or with two;
    - a mastery that isn't the last, or isn't of tier 4, or belongs to no style;
    - a perk or a step that asks for less than its tier's rank, and an ordinary form at tier 4 of an effect that has a
      stronger one;
    - a check perk on a skill none of whose checks it can act on;
    - a perk with a name not in the list, below its tier, on a skill it can't work through, or with a cost, a cooldown
      or `effect_ops`;
    - the same effect twice on one skill, unless the second is its stronger form with the first before it in its line;
    - an ability whose `style` its skill doesn't have.

    A style of three and one of four, whose first step is an active ability of tier 1, are both taken.
29. World Forge drafts a tree whose styles fail after both repairs. The styles are gone, no `style` or `mastery` is left
    behind, and what remains passes the whole check and can be played. The tree for this has all four pairs of 5.1 in
    it: `answer`, `step_between`, `try_again` and `second_chance`, each with its stronger form.

**Gates:** the RPG suites, the playthrough suite and the golden for every step; the balance run for steps 2 to 5; the
intent and narration gates for steps 3 and 4; World Forge's real-model check for step 6; the web's tests and build for
2, 3, 5, 6 and 7. Each step updates [rules-coverage.md](../rules-coverage.md): `ability.passive` is replaced by a row
for each name in the list.

**The balance run for step 3 measures `quick_work` by itself:** a skilled hero who does one different thing after
another, with the perk and without. It counts the checks, the practice and the experience in one hour of the world's
time.

## 13. How we know it works

| Measure | Today | Wanted |
|---|---|---|
| Practice lost to a full bar, over 500 turns | not measured | under 5% of what was earned |
| When rank 4 comes in the hero's main skill | the playtest: out of reach | the level the owner chooses (Q-1056) |
| Skills no ability asks for | 10 of 34 | 0 |
| Passive abilities that do something | 0 | at least one on each path |
| Win rate with perks | bands 0.55 to 0.90 | the same bands, and no style more than 10 points from another |
| Practice and experience in an hour of the world's time, one new thing after another, with `quick_work` | as without it | no more than twice as much as without it. If a hero really comes near that, a saved check gives no experience |
| Rounds in an early fight | as measured before | no more |
| The owner's playtest score for Progression | | 4 or more: "growth opened new ways to play" |

### What was measured, 2026-12-24

**Pacing** (`scripts/rpg_pacing_measure.py`, 12 campaigns of up to 1,500 turns for each way of spending, the same starts
before and after). The share of practice lost to a full bar over the first 500 turns, the median campaign:

| How the points are spent | Aurelia before | after | Vesper-9 before | after |
|---|---|---|---|---|
| The balance run's own player | 30% | 0% | 52% | 7% |
| Skills first | 14% | 0% | 31% | 1% |
| A skill, an ability and an attribute in turn | 45% | 0% | 73% | 30% |
| Abilities first, and hardly ever a rank | 87% | 38% | 88% | 56% |

- **The 5% is met in Aurelia but for the last way, and in Vesper-9 for skills first alone.** What is still lost is
  practice more than two ranks beyond the rank bought (Q-1049). Practice no longer holds the hero back there. Points do:
  a Vesper-9 hero is at level 3 or 4 after 1,500 turns, with 4 to 6 points spent.
- **Rank 4 comes early.** In the campaigns that got there by buying ranks, its practice is done at turn 485 to 555 in
  Aurelia (613 to 694 before) and at 201 to 206 in Vesper-9 (280 to 351 before), and it is bought at level 3 to 6, well
  before Q-1056's level 8. The strict test of that couldn't be judged: it counts campaigns in which a blow lands in one turn
  of five, and in these it was one in ten to sixteen.
- **Level 9 is what comes late.** No campaign of the 96 reached it in 1,500 turns, and none did before, so none could
  buy a mastery. Levels come at the same pace as before this plan. **Decided 2026-12-24: masteries stay at level 9**,
  knowing that they may hardly ever be seen.

**Fights** (`scripts/rpg_perks_sim.py 20`, 20 seeds, four rooms, alone and with two companions). Win rates by hand:

| Hero | Level 5, alone | Level 5, two companions | Level 9, alone | Level 9, two companions |
|---|---|---|---|---|
| No perks | 0.88 | 0.83 | 0.65 | 0.45 |
| The style that answers (The Waiting Blade, Counterpunch), whole | | | 0.73 | 0.58 |
| The style that guards (The Gate Stands, The Doorman), whole | | | 0.65 | 0.51 |

- The styles are 0.08 and 0.06 apart at level 9, where a mastery can first be had: within the 0.10.
- Every perk a hero can have at a level keeps them within 0.55 to 0.90, but for level 9 with two companions. There a hero
  with no perks wins 0.45 already. Fight tactics found that (its section 21), and perks make it better.
- `press_on` and `fresh_foe` hardly move the win rate. `keep_hold` can't be judged here: this hero holds no working.
- An early fight (level 2) lasts no longer with any perk: 7.4 rounds alone without, 6.5 with `answer`, 7.4 with the
  others.

**`quick_work`:** 1.06 to 1.81 times the practice and experience of an hour without it, so within twice. The most is at a
bonus of 10 against difficulty 10.

**The trees:** no skill of the three worlds is without an ability that asks for it (10 of 34 before), and each path has at
least one working perk.

**World Forge** (Haiku, low effort, prompt 12): drafts for the three worlds were valid after one repair, each with two
styles. The first answer takes 80 to 135 seconds and a repair about 25.

## 14. Questions for the owner

Decided by the owner on 2026-12-24: the recommended answer to each, except that nothing waits (Q-1055). Steps 1 to 7
are built one after another on branch `rpg-perks`.

| Q | Question | Recommended |
|---|---|---|
| Q-1047 | **Do skills keep five ranks,** and not go from 1 to 100? | Yes. The bar already shows the small steps, and each rank can be felt |
| Q-1048 | **Do points stay at two a level,** though there is more to buy? | Yes. Scarcity is what makes a style a choice |
| Q-1049 | **Does practice carry over a full bar,** up to two ranks beyond the one bought? | Yes, if the measure shows that practice is being lost |
| Q-1050 | **Does failing at something teach,** half as much as succeeding? | Yes, from moderate difficulty (13). And the same try again within two hours teaches nothing, even when it succeeds, which it does today |
| Q-1051 | **Does choosing one style lock out another?** | Only the masteries: one in each skill. Everything below them may be mixed |
| Q-1052 | **Which skills get styles first?** | Two in each world: blades and persuasion in Aurelia, deception and investigation on the Market Road, close quarters and streetwise in Vesper-9. Chosen by the checks each skill really covers (5.3) |
| Q-1053 | **Is the star view the first thing shown,** or a choice beside the list? | A choice at first, then first on wide screens once it is shown to be as quick to read (6). The list always stays |
| Q-1054 | **Do campaigns under way get the new trees?** | No, only the new practice rules. Changing a tree someone has spent points in needs a plan of its own |
| Q-1055 | **When does it start?** | Steps 1 and 2 with the improvements work. The rest after its sections 1 and 2, and after fight tactics merges |
| Q-1056 | **At what level should rank 4 come** in the skill a hero uses most? | By level 8, as the improvements note's section 4 has it, so that a mastery at level 9 has its rank ready. A target for the balance run, to be settled with the measure in hand, and not a rule |
| Q-1057 | **Do companions get perks?** | Not now. Their own picks are few and simple, and abilities for them are planned with combat's later steps |
| Q-1058 | **Can a perk be taught, found or earned from a quest,** beside being bought? | Not at first. Powers have this already. Later it would fit masteries best: a teacher who shows the last step after a challenge of the hero's own |

## 15. Out of scope

- A hundred skill levels, one list of skills for all worlds, trades as skills (section 0).
- More kinds of rank effects. A later look at the many "+1 to its checks" may be worth it once perks exist.
- Perks for foes. They have habits and powers.
- Perks that need a decision in the middle of the foes' turn. Reactions happen by themselves (Q-625).
- Perks the game master invents in play.
- Resetting a finished skill for its points, Skyrim's "legendary".
- **Becoming known for how one plays:** as someone who protects, makes peace, finds things out or heals. A good later
  step, and one for reputation, conduct and the life stories, which already keep what the hero did. It must come from
  what happened, never from having bought a perk.

## 16. Other notes

- [ability-trees.md](ability-trees.md): the system this extends. Its points, costs, tiers and retraining stay. Its line
  "A rank bought empties its practice" changes with step 2.
- [edge-reactions-and-sustain.md](edge-reactions-and-sustain.md): one reaction, causes that don't stack, and the refusal
  of passives no rule keeps. All three stay.
- [action-points.md](action-points.md): prices, the limit of 14, and why no perk makes a weapon cheaper.
- [fight-tactics.md](fight-tactics.md), being built on its branch: squares for companions, and who may guard whom.
  `step_between` is written for its rules.
- [professions.md](professions.md), on `main`: trades and their teachers, apart from skills.
- [party.md](party.md): what companions pick at a level.
- [improvements-after-vesper-9.md](../improvements-after-vesper-9.md): the measure of pacing, and the order of work this
  follows.

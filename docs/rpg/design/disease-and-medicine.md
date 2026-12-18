# Disease and medicine: illness that spreads, injuries that last, and the people who treat them

Status: **third draft, 2026-12-17, for review; Q-485 to Q-513, Q-527 to Q-539, Q-542 to Q-543 and Q-552 open;
not built.** The owner
asked for it on 2026-12-17 ("do the same for disease plus medicine"), with belief-and-culture.md, after a review of the
systems the engine has. Injury recovery and medicine were the hero's thinnest systems, and plague exists only as a
market event: nobody falls sick in it and nobody dies of it. The second draft took forwarded review 1 and checked the
first draft's citations against `main` (five things wrong); the third takes forwarded review 2 and agent review
rounds 1 to 8 (section 19).

**The heart of it is the rule every plan keeps: code decides what happens; the model never decides.** Whether
someone catches an illness, how it runs, whether a treatment works and whether anyone dies are decided by code from
closed data and seeded rolls named by purpose. The model names a world's illnesses in the World Forge (a proposal
checked like any other) and phrases what code committed. It never diagnoses.

Question numbers: this plan holds Q-485 to Q-513, Q-527 to Q-539, Q-542 to Q-543 and Q-552; belief-and-culture.md
holds Q-464 to Q-484, Q-514 to Q-526, Q-540 to Q-541 and Q-544 to Q-551; takes-inspector-pacing-settings.md holds
Q-553 to Q-568; play-screen-look.md holds Q-569 onward and is still being drafted; it gives the next free number.

## 0. Why: what the engine has today

- **Two lingering conditions** on an actor's `conditions` list (`rules/combat/stakes.py:20-25`; written whole by
  `ConditionsChanged`, `foundation/state/changes.py:1610`): `battered` (−2 to every roll, after a lost fight, ended
  by a full rest) and `wounded` (−1, half healing, two full rests; from a blow taking more than 40% of most health,
  `rules/combat/fight.py:462`, or a companion downed, `:831`). A wound row is `{kind, attack_penalty, healing_share,
  rests_left, until, source, actor_id}`: **no time, no id, nothing dressed**, and one at a time (`fight.py:464`).
  A condition's `attack_penalty` counts against **every** roll, attacks and checks alike (`rules/rolls.py:50`,
  Q-185): there is no penalty to one kind of roll. A potion that heals ends a wound
  (`rules/interactions/items.py:132-139`). The stakes docstring says a wound lingers "until a potion, a healer or two
  nights' rest" (`stakes.py:5`), but **no rule offers a healer's treatment**: a `healer` place's people trade goods
  (`rules/population.py:41`).
- **A hero defeated in Hardcore ends the campaign** (`stakes.setback`, `CampaignEnded`); elsewhere the hero wakes
  where they last rested, battered. **Companions die** of a fight only where the `companion_deaths` setting is on
  (`rules/settings.py:176`, read by `companions_can_die`, `:250`, Q-183; Hardcore locks it on), by the seeded `mortal_wound` roll (`fight.py:794-833`).
- **One illness**: the timed effect `sick` (`rules/survival.py:197`): exactly one day (`DAY`), −2 Strength and
  Constitution, thirst ×1.5, half healing; caught from spoiled food (40%) or foul water (30%) by a seeded roll
  (`survival.py:673-736`). Timed effects are stored as `{kind, expires_at}` and read against the clock
  (`effects_now`, `survival.py:324`); `elapse` writes `EffectEnded` and `MaximumsChanged` when one ends
  (`survival.py:613-618`). Their effects reach the body through `effective_attribute` (`survival.py:343-349`),
  `healing_share` (`:369-377`) and `elapse`'s need rates, which name `sick` itself (`:539-549`); `factors`
  (`:394-411`) computes pool maximums, not rates. `stakes.healing` halves a heal for `wounded` alone, and
  `condition_terms` reads conditions without a clock. Members' needs and fatigue rise in `survival.members_lived` (`survival.py:288-303`),
  which `elapse` calls once over the whole span (`:620`); they keep no attributes; a member told to wait is restored
  to full health and their needs cleared (`party/upkeep.py:86-92`). Potions heal through `stakes.healing`
  (`items.py:130`), which `healing_share` deliberately does not touch (`survival.py:369-371`). An item whose
  words say fever, sickness or plague cures it (`rules/interactions/gear_uses.py:29`; `items.py:159-163`). It does
  not spread, worsen or kill.
- **The body wears** from going without (`survival.py:179-183`) and, at Harsh weather, from cold exposure
  (`survival.py:151-153`). **A failed climb** costs 6 health (`rules/checks.py:177-182`). **No fire damage** exists
  in combat; fire is only the economy's `fire` event (`rules/economy/events.py:65`).
- **Medicine is a trade good.** The economy's `medicine` group, herbalists who make it, a medicine stall (whose offers
  are market goods: definitions of kind `goods` naming a group, or derived `goods:<group>`, `markets.py:54-56,
  103-112`; a stall's deals, shares and makers come only from a group's authored goods or its one `goods:<group>`,
  `:249`, `:284`; the fuel stall's tank fuel is the precedent for a stall's own non-goods offers,
  `tank_fuel_offers`, `:646-664`, added to an upgraded campaign by `session/upgrades/travel_rides.py:60-93`), potions
  made at an apothecary's table from `medicine` and `materials` (`rules/economy/crafting.py:39`), whose keepers are
  named by words (`crafting.py:51`); crafting makes only a definition the world knows (`crafting.py:4-5`, `:85-86`).
  No published bundle has a bandage, splint, remedy or medkit item. **A `healer_kit` tool** already exists in the gear kinds
  (`rules/interactions/gear.py:92`, words "healer kit", "medkit", "bandages", "field kit"), doing nothing yet.
- **Plague is an economy event** (`rules/economy/events.py:58`): 30 days on a settlement or region, output at 800‰,
  demand at 800‰ and medicine ×2, raised where a pressure past severity 75 says plague, sickness, fever or rot. Events
  have no severity of their own. It touches no person. The living-world plan's deaths of age double for elders "under
  a plague where they live" (living-world.md, Q-455), read from this event.
- **The day scheduler** is `session/turn/world_tick.py`: each turn's minutes cut at midnights; per segment the law's
  tick, the curfew, word's segment (`rules/word/day.py`), lapsed trips and the causal ticks; at each midnight
  politics' close (`rules/politics/day.py`), then `_turn_over` (beats, the arc, party upkeep, markets, brokers,
  family's news, the hero's animals' upkeep (`carrying.daily`), word's day). Each system keeps its own `day.py`; the scheduler only folds them in
  order. It runs after the act's changes are applied (`session/turn/run.py:299-320`), so a journey's hero is already
  at its end in every segment.
- **Pressures raise events at region scope** (`events.py:224-229`, each rolled `pressure|<kind>|<region>|<day>`
  against `PRESSURE_CHANCE_K` × activity); the game master's event is written directly at settlement or region scope
  (`fold_event`, `:261-291`, which limits the game master to one event a week by rows whose `source` is `game_master`). **Caravans** are the economy's (`rules/economy/caravans.py`; the living world only
  reads them). `closes_borders` closes only routes crossing a region's border, for caravans only (`events.py:144-147`,
  `caravans._shut`, `:241-252`). **Politics** brings one matter a sitting, the highest issue at 30 or more
  (`rules/politics/issues.py:227-237`); a proposal sets policies at each settlement of its ground, and the curfew is
  the precedent for a rule that holds at a place (`crackdown`, `issues.py:63`; `effective.curfew_at`,
  `effective.py:131`; its offence in `rules/crime/curfew.py`).
- **The living world is on `main`** (document version 55, `session/campaign_state.py:24`): deaths of age double
  under a plague in `lives._plague` (`rules/family/lives.py:358`), never take someone with the hero (`lives._deaths`),
  and `lives.after_deaths` (`:390`) settles a death's estate, news and ties; `PersonDied`'s reducer only marks the
  person dead (`reducer.py:1901-1906`). Family's day runs the living world's season (`family/news.py:300-307`). **The year has six seasons** (`foundation/core/seasons.py:16`), winter and summer among them.
- **Healing exists as a purpose** of abilities (`rules/player/tree.py:27`, `PURPOSES`) with effect operations such as
  `clear_status` (`:30`), which names no status and which `ability_use.py` does not carry out; there is no `medicine`
  check kind (`CHECK_KINDS`, `:37`) and no companion calling that helps one (`rules/party/callings.py:16-29`). A
  check's margins −1 to −4 are a won "success at a cost"; only 5 or more under is a failure (`rules/checks.py:54-60`). Word's deed kinds
  (`rules/word/records.py:35-38`, `BASE_WEIGHT` and `TRAITS`) have `spared` (trait `merciful`) and `helped` (`helpful`); `DEATH_CHANGES` (`:33`) is
  the list a new way to die joins.
- **Children are protected**: `HARMS` refused for minors in the reducer (`foundation/state/reducer.py:1125`, checked by `_refuse_harm`, `:1157-1164`; `person_died` and `companion_died` are on it), minors
  in `direction.protected()` (`rules/direction.py:138`, family.md). Age bands in `foundation/state/kinship.py:32`
  (`child`, `youth`, `adult`, `elder` from 60).
- **Places**: the town map's `healer` building role (`world/map_atlas.py:29`); clinic and hospital as place words
  (`session/turn/scene.py:64`). **Looks** keep `scar` in the closed accessory lists (`world/looks/vocabulary.py:76`);
  the hero's look is derived (`person_look`, `world/looks/people.py:100`, called from `edge/api/payloads/player_view.py:286`), and a stored look would turn it authored.
- **People and providers**: a made person's `service_kinds` come from what they sell (`population.py:388-390`); sells
  outside `TRADE_KINDS` are dropped (`:148`); `ROLE_TRADES` asks the population writer for wares, listing missing ones
  (`world/population_unit.py:80`); a person with nothing to sell has no provider row, so no offers. Towns are peopled on
  first arrival. The world's people keep no wounds or injuries.

What the player meets: a wound is two nights' sleep or a potion; illness is a bad meal for a day; a plague is a
price rise; a healer is a shop.

## 1. What the player experiences

- **Injuries that matter for a while.** A lost fight or a crushing blow can break an arm (weaker blows), a leg
  (slower on foot), crack ribs (tiring faster) or concuss; a bad fall can break a limb. Set in time, they mend in
  weeks; set late or badly, slower, and at Harsh a limb that never mends straight leaves a mark on the hero's numbers.
- **Wounds that can fester.** A wound left undressed for half a day may turn infected: a fever that rest alone
  heals slowly, and a scar after.
- **Illness with a course.** Caught from a sick crowd, bad wells, a bite or a festering wound, an illness waits,
  shows, may turn grave, and passes. Its course is fixed when it is caught; care shortens it and can keep it from
  turning grave. The hero feels it in their numbers and the narrator describes it in the world's words, never a
  diagnosis it invented.
- **Medicine as a skill and a trade.** The hero or a healer can dress, set, nurse, dose and examine; a companion with
  the healer calling helps the hero's check. A
  `medicine` check decides how well; bandages, splints and remedies are used up; a remedy for the right illness
  shortens it.
- **Outbreaks that move.** A sickness takes hold in a town: named people fall sick and stay home, healers are
  overrun, medicine climbs in price, now and then an elder dies (rarely, section 12), caravans carry it down the
  road, a ruler may close the gates.
  The hero hears of it before going, and can help, profit, flee, or carry it.
- **Danger in proportion.** The hero dies of illness only in Hardcore, a companion only where companions can die, and
  only after a grave stage the player was told of. Children may be ill but are never gravely ill and never die of it.

## 2. Principles

1. **Illness and injury are conditions** on the existing `conditions` list, written by `ConditionsChanged` as today,
   with a reader for each kind. Nothing new for the narrator to invent.
2. **Engine kits, the world's words** (as politics' kits, `rules/politics/kits.py`): the rules know illness *kinds*
   by how they spread and run; a world names them ("marsh ague", "grey cough", "nanite rot") and may tune their
   figures within bounds, never their mechanics. No world's names in the rules (AL021).
3. **A course is fixed when caught** (Q-505): every stage's start and end, and whether it will turn grave, are
   rolled once from `illness|<actor>|<kind>|<minute caught>` and stored as campaign minutes. Afterwards only fixed
   rules move them: treatment and the death roll. A reload, a rest or a reading never rolls again.
4. **Readers report; they never change health.** A stage is read from the stored minutes against the clock, as
   `effects_now` reads timed effects. What must be written (an illness ending into immunity, a wound's one infection
   roll, a grave day's death roll, a day's exposure, an arrival, the day's bookkeeping) is written by health's
   segment and day through the changes section 10 names, folded by the world tick for the minutes the turn spent,
   whatever spent them.
5. **One outbreak record per illness kind in a settlement**, owned by this plan (`rules/health/`). The economy's
   `plague` event is made from it, politics' `quarantine` issue reads it, and the living world's deaths of age stop
   doubling where it exists.
6. **No death without warning, and none of the protected.** The hero only in Hardcore, a companion only where
   companions can die, both only from a grave stage they were told of; the world's people only by an outbreak's
   bounded deaths. **Protected** means, for every actor, a minor; and for the world's people also anyone
   `direction.protected()` names or the living world's Q-453 list holds. Companions are in `protected()` but are not
   protected here: whether they may die is the `companion_deaths` setting (section 8). A protected actor's course
   never has a grave stage (cleared when the course is made, and when protection begins during an illness, section 3),
   and they never die of illness. The reducer enforces the minors' rule on every path; health's own rules apply the
   rest (section 10).
7. **Sickness Off adds no illness, injury or outbreak** (Q-536). With the setting Off, `sick` comes from bad food and
   water as today, wounds come and go as today, and plague is a market event. Medicine's services for what today's
   game already has (dressing a wound, examining) stay offered: the one deliberate change under Off (section 11).
   **Turned Off mid-campaign** (an ordinary settings turn; Q-542): no new outbreak, case, exposure, injury, infection
   roll or spread from then; what is held (courses, injuries, wounds' fields, people's illnesses) runs out by its own
   minutes and rules; an open outbreak keeps its economic event to its `ends` day and does nothing else. Since it kills
   no one while Off, the living world's age doubling applies under its event as under any plague event (Q-537's
   "stop" holds only while an outbreak can kill).
8. **One order of time** (Q-527). An act resolves against the state at the turn's start and commits before the world
   tick runs over its minutes, as every act does today (the world tick is the turn's step 6,
   `session/turn/world_tick.py`); health's segment then runs over those minutes in the order of the minutes at which
   things fall due (section 10). A treatment never undoes a roll already made in an earlier turn, and the same acts
   over the same day give the same health however the day is cut into turns.

## 3. Illness kinds (engine data)

| Kind | Spread | Caught from | Wait (days) | Sick (days) | Turns grave | Grave (days) | Dies in grave (where death by illness is possible, section 8) | Effects while sick |
|---|---|---|---|---|---|---|---|---|
| `fever` | air | an outbreak | 2–4 | 4–8 | 10% | 2–3 | 20% | −2 Str, −2 Con, fatigue ×1.5, half healing |
| `cough` | air | an outbreak | 1–3 | 6–12 | 5% | 2–4 | 10% | −1 Con, fatigue ×1.25, −1 notice |
| `enteric` | water | an outbreak | 1–2 | 3–6 | 10% | 1–2 | 20% | −2 Con, thirst ×2, half healing |
| `rot` | contact | an outbreak | 3–6 | 8–14 | 20% | 3–5 | 25% | −2 Con, −2 Cha, no healing |
| `bite` | bite | a creature that `carries` it | 1–2 | 3–6 | 15% | 1–3 | 15% | −2 Dex, −1 to attacks |
| `infection` | a wound | a wound left undressed | 0–1 | 3–7 | 10% | 1–3 | 15% | −2 Con, no healing |

- **"Turns grave"** is the chance, rolled when caught, that the course has a grave stage. **"Dies in grave"** is the
  total chance of dying across the grave stage where death by illness is possible (section 8). Two figures, tuned
  apart (Q-489).
- **When the death rolls fall**: one roll at the **end of each whole grave day**, `grave` + k days for each k from
  1 not after `recovers` (unchanged, k = 1 to `d`, the last at `recovers`), each made whatever the stage reads at
  that minute (at `recovers` it reads `recovering`). Care that moves `recovers` earlier removes the rolls past it,
  but only an off-midnight course loses its last grave day so: a course caught at 00:00 clamps to the next midnight
  (section 5), which on its last grave day is `recovers` itself, so that day's roll is still made, halved by the
  nursing. So `d` days give `d` rolls and the calibration below holds, a one-day stage included, and the first
  roll is a whole day after the grave stage begins: the player is warned at the end of the turn in which it begins,
  and has a day to nurse before any roll (a single act longer than a day, a journey or a long rest begun while
  merely sick, can hold both; the warning then comes at its end, and the player chose that act). **A nursing
  counts for grave day `death_rolled_on + 1`**, the next roll still to be made, for both rollers, so a nursing at
  the very minute of a roll (a turn starting at 00:00) counts for the next one. **The calendar day of a minute m** is
  the tick's `(start, end]` day, `(m − 1) // 1440` (`world_tick.py:214-243`), wherever this plan says "day" of a
  minute (`nursed_on`, once a calendar day). **The world's people's** courses are
  caught at 00:00, so their grave days are calendar days and these minutes are midnights: health's daily step makes
  them (section 7). **A course caught at 00:00 keeps every boundary at a midnight**: care that shortens it clamps to
  the next midnight, not the next hour (section 5), so its grave days stay calendar days whoever holds it, and a
  member joining or leaving the party moves it between the segment's rolls and the daily step at a midnight, never
  inside a grave day. Only `infection` and `bite` courses, caught at a wound's twelfth hour or a fight's end, run
  off midnight; they name no outbreak, and the world's people die only of an outbreak (section 7), so such a course
  is never rolled once its holder leaves the party. **`death_rolled_on`** is the last k rolled (0 before any),
  written with each roll (`ConditionsChanged` for a member, `HealthDayKept` for a world person's row); both rollers
  skip any k at or below it, so no grave day is rolled twice.
- **The daily death chance is calibrated** (Q-528). The total `p` is final first: the kit's figure, the world's
  tuning, the setting's multiplier and (for the world's people) the outbreak's severity applied, then held to at most
  40% (Q-539). **The world's people's** `p` is the kit's (tuned, by setting) × the outbreak's severity ÷ 3, before
  the hold; severity scales only the death figure, never "turns grave". Over the course's grave days `d` (as stored,
  after `grave` is clamped to `shows`), the daily chance is `1 − (1 − p)^(1/d)`, so `d` days unnursed die at `p`. It
  is fixed when the grave stage is rolled, stored on the course in ten-thousandths rounded to the nearest, at least 1
  (`death_k`), and rolled as `deterministic_roll(seed, 1, 10000) ≤ death_k`. Care that shortens the grave stage
  removes days, and so lowers the total below `p`: that is what care is for. Nursing halves that day's `death_k`.
- **A course** (Q-505) is `{kind, caught, shows, grave, recovers, ends}` in campaign minutes, `grave` empty when it
  will not turn, with `death_k`, `nursed_on` (the calendar day of the last nursing and, at `grave`, its grave day
  k), `death_rolled_on` (the last grave day k rolled), `known` and `outbreak` (**the one field list**, used
  alike on a hero's or companion's `illness` condition and a world person's row; section 10 refers here); its id is `<kind>|<caught>`, and one caught from an
  outbreak names it (`outbreak`), whose record outlives any course (kept 60 days after its end). A grave stage **replaces the end of the sick stage**, not adds to it: `grave = recovers − grave
  days`, never before `shows`. **Every stage's length is drawn in whole days**, so a course caught at 00:00 has
  every boundary at a midnight. Recovery is 2 days for every kind. Stages: `waiting` (no effect; unknown to the
  sufferer unless examined), `sick`, `grave` (the effects doubled; bed rest only, section 8), `recovering` (half the
  effects), then the illness ends and **immunity** to that kind runs for a year of the world's calendar (Q-488).
- **Doubled at `grave`**: an attribute or roll penalty doubles; a rate multiplier doubles its excess (×1.5 → ×2,
  ×1.25 → ×1.5); "half healing" becomes none. **Halving `death_k`** for a nursed day rounds down, at least 1. An
  illness ended by a dose at `waiting` gives **no immunity** (it never ran).
- **Care keeps it from turning grave**: a course whose sufferer is nursed successfully, or dosed with its own remedy,
  at the `sick` stage before `grave` begins loses its grave stage (`grave` cleared; its days stay sick days). No new
  roll: a fixed rule on a fixed course.
- **Protection is applied to the course, not only refused later** (Q-529). The course function rolls as for anyone;
  health clears the grave stage before committing the course of a protected actor (principle 6), so no stored course
  holds a grave stage the reducer would refuse. If an actor becomes protected while ill, health's next segment
  clears a grave stage not yet begun, or ends one under way at that minute (its days become sick days), by the same
  fixed rule.
- **One at a time** (Q-506, Q-507): a second exposure to a kind already held, or within its immunity, does nothing;
  an actor holds at most one illness that spreads (air, water, contact) at a time, and `bite` and `infection` may
  join it, never two of the same kind.
- **The course is shared.** The hero, companions and the world's people all run the same course function and the
  same kits; only treatment and death differ (section 7). **The course follows the person** (from step 3, when the
  section exists): the reducer, on `companion_joined`, moves the person's `illness` and `immune` rows from the
  `health` section onto the new member's `conditions`, and on `companion_left` moves the member's `illness` and
  `immune` rows back into the section (injuries and wounds stay on the row that is deleted, as conditions do today).
  The move is in the `CompanionLeft` branch only, not the shared `_leave_party` helper that `CompanionDied` also
  calls (`foundation/state/reducer.py:1823-1829`, `:2852-2853`): a companion who dies takes their rows with them,
  and `companion_died` does not gain `health` in `CHANGE_WRITES`.
  A deterministic copy in the reducer, so every writer of `CompanionLeft` keeps it (eleven rule sites; `extract.py:171`
  only diffs for presentation; the family upgrade, `session/upgrades/family.py:121`, runs before the section exists,
  and with no rows to move the reducer writes nothing and never makes the section on an older version); both
  changes gain `health` in `CHANGE_WRITES`. Before step 3 a leaving member's courses go with their row, as their
  conditions do today. In step 3 the moved rows are only stored; step 4's daily step runs them (recovery into
  `immune`, pruning). A person who joins already at `grave` is told to wait by health's next segment, as one whose
  grave stage begins is (section 8).
- **Where effects are read** (one health reader each, called by the body's existing readers; the readers listed
  here are the whole list): attributes in `effective_attribute`; an illness's healing ("half", "none") in
  `healing_share` (the hero's rest and time), in `rest._full_rest` for each member (`rest.py:94`, where a
  companion's rest heals through `stakes.healing`, which reads `wounded` only) and in party upkeep's restoring of a waiting member (`upkeep.py:86-89`: none or
  half of what it restores; illness only, so a wound there is as today, and Off changes nothing); a `dressed` wound's
  full share in `stakes.healing`, which still scales potions for `wounded` alone, so **an illness never stops a
  potion**; need and fatigue rates in `elapse` (beside its `sick` rates) and in `survival.members_lived`, each
  cutting its span at the stage boundaries inside it (each of `members_lived`, `healing_share` and
  `effective_attribute`, which take no minute today, `survival.py:288`, `:369`, `:338`, gains the span or minute it
  reads at); roll penalties in `condition_terms`, which gains the roll's
  kind and the minute (a stage is read at a minute). No illness changes a stored maximum, so no stage boundary needs a `MaximumsChanged` (cough's
  effect is fatigue, not a lower maximum). **Companions** feel roll penalties, healing, need and fatigue rates,
  waiting and death; they keep no attributes, so attribute effects pass them by. **Halved and doubled effects** (at
  `recovering`) round toward zero: a −1 is gone, a −2 is −1, a rate ×1.5 is ×1.25.
- **Known or not**: an illness at `waiting` is unknown until an `examine` finds it, which sets `known` on the
  hero's or a companion's illness row, or on a world person's row in the `health` section.
- **The hero's card shows the stage, never the future**: a course's later minutes, and whether it will turn grave,
  are not shown or told until they come.
- A world's `illnesses` block (section 13) names its kinds: each row a kit `kind`, the world's `name`,
  `description` and `symptoms` words for the narrator, and optional tuned figures within the bounds in section 13. A
  world with no block uses the kits by plain words ("a fever", "a wasting cough", "a flux of the bowels").
- **The machinery is general**: a later plan adds `poison` or `venom` as kits on the same course rule (Q-485).

**`flux` is today's `sick`** (Q-487): the one-day timed effect from spoiled food or foul water stays exactly as it
is, with `cure:sick` items ending it. It is not a course and never an outbreak (`enteric` is the water outbreak). An
explicit adapter in `rules/health/` reads it as the `flux` kind for the rest of this plan, so no feature handles it
its own way:

| Act on `flux` | Result |
|---|---|
| `examine` | names it in the world's words, as an illness of a day |
| `dose` with a plain remedy or a `cure:sick` item | ends it (`EffectEnded`, as `cure:sick` does today) |
| `nurse` | refused: "it will pass by itself" |
| immunity | none: the next spoiled meal can make the hero sick again |
| narration | as today |

## 4. Injuries

Lasting injuries are new `conditions` kinds, beside `battered` and `wounded`:

| Injury | From | Effect | Mends: set in time / late, badly or never |
|---|---|---|---|
| `broken_arm` | a lost fight; a crushing blow; a fall | −2 to attacks; a `two_handed` weapon a further −2 | 21 / 35 days |
| `broken_leg` | a lost fight; a fall | on foot ×1.5 time; −2 to `sneak` and `climb` | 28 / 42 days |
| `cracked_ribs` | a lost fight; a crushing blow | fatigue ×1.25; −1 to attacks | 14 / 21 days |
| `concussion` | a lost fight; a crushing blow | −2 to `notice` and `recall_lore` | 7 days; 3 with a full rest before the first midnight after it |

- **A roll kind's penalty is new** (Q-509). Today a condition's `attack_penalty` counts against every roll. An injury
  row carries `penalties` keyed by roll kind (`attack`, a check kind) and `rules/rolls.condition_terms` gains the
  roll's kind, reading `attack_penalty` for every roll as now and `penalties` for the matching kind only. Callers
  pass the kind they roll.
- **No hand is tracked** (Q-509): gear has one `main_hand` slot and a `two_handed` handling (`gear.py:27`), not
  which arm holds what. A broken arm is −2 to every attack through its `penalties`; the further −2 with a two-handed
  weapon depends on what is held, so combat's attack terms add it (`rules/combat/fight.py:420`, where the body's
  terms are built, reading the actor's `main_hand` handling), not the penalty table. Nothing is unequipped by the
  rule. **Companions** have no `main_hand` (they fight by their numbers): for them only the −2.
- **A broken leg slows walking only**: the party's pace on foot is the slowest walking member's who travels with the
  hero (a member waiting elsewhere slows no one), ×1.5 for a broken leg, applied where walking's pace is read
  (`pace_on`, `rules/assignment.py:90`, where walkers' pace `K` is set; called from `session/turn/travel.py:987, 989, 1139` and `session/turn/travel_search.py:104`) and passed to
  `ways.edge_minutes` as its `means_k`, so the search, the cards and the journey agree; a ride, a cart or a line keeps its pace, so a hero with a broken leg has reason to
  hire one.
- **When, and which** (Q-508, Q-534). At most **one lasting injury per actor per event**, and each event's chance is
  **resolved once, success or failure**:
  - **A fight** (its id the event): resolved once at the fight's end for each actor who lost it (the hero, outside
    Hardcore, in a fight lost; being taken in by the watch, `_taken_in`, is not one) or was down at its end (a
    companion, whatever the fight's outcome, `fight.py:822-833`), or took a crushing blow in it (a blow taking more than half their most health,
    that also wounded). One roll `injury|<actor>|<fight>` at the Sickness setting's chance (Mild 15%, Normal 35%,
    Harsh 50%); on success, one injury by `injury_kind|<actor>|<fight>` from the union of what the fight's causes
    make eligible (a crushing blow: arm, ribs, concussion; a defeat: those and leg), less those the actor holds.
    The order the blow and the defeat happened in cannot change the result, and no second roll exists. A companion
    who dies of the `mortal_wound` roll takes no injury. **One writer**: the fight writes one whole-list `ConditionsChanged` per actor from its own conditions record
    (`fight.py:1552-1553`), so health's injury rule returns rows the fight appends to that record before it is
    written; nothing else writes an actor's conditions in that resolution.
  - **A fall**: a failed `climb` (the check's `failure` band), from arm and leg, at the same chance; the event is
    the check's own roll key, so trying the climb again is a new check and a new fall.
- **No burn** in the first version (Q-510): nothing in combat deals fire, and an economy `fire` event burning the
  hero would be a new mechanic of its own.
- **Setting** (Q-511). An arm, a leg or ribs is `unset` when taken. A successful `set` within 24 hours makes it
  `set` (the shorter mending, counted from when it was taken); a successful `set` later makes it `set_late` (the
  longer). A `set` failed by 5 or more makes it `set_badly` (the longer mending); a later successful `set` makes it
  `set_late`. At Harsh only, a limb that **mends while `unset` or `set_badly`** leaves a `mended_crooked` condition
  naming its limb, never ended: an arm −1 to attacks; a leg −1 to `sneak` and `climb` (its walking slowness ends
  when it mends: a lasting limp would be its own decision); ribs nothing. So not treating is never better than
  trying.
- **Stacking**: different conditions coexist (`wounded` with `broken_arm`, `battered` with `concussion`); the same
  kind never stacks. Readers add their effects once each.
- **Scars** (Q-510, Q-538): an `infection` that reached `sick` leaves a scar when it ends; one ended by a dose at
  `waiting` leaves none. A scar is a permanent `scarred` condition on the actor (one row, a count to 9 and its last
  three sources, never ended), the record the look and card read: where the hero's look accessory is `none` it
  shows `scar` (looks.md's closed list); otherwise, and for every later scar, the card says it. A set fracture
  leaves no mark.
- A companion's injuries are the same, read by their member card. **A concussion** mends with time: its row's
  `mends` is taken + 7 days, made taken + 3 by a health function that `rest.py`'s full rest calls when the rest falls
  before the first midnight after the injury; the rest's own `ConditionsChanged` carries it, and health owns the rule.

**Wounds gain a lifecycle** (Q-492). A `wounded` row made from now on carries `id` (`<source>|<fight id>|<actor>`),
`since` (the minute), `dressed` (false) and `infection_checked` (false). Twelve hours after `since`, health's segment
makes the wound's one infection roll, `wound_infection|<actor>|<wound id>` (Mild 10%, Normal 20%, Harsh 30%), unless
it was dressed, has ended or was already checked; it marks `infection_checked` either way. On success the actor
catches an `infection` course. A wound row stored before this plan has no `since` and never festers. **One write
per actor per minute**: where several things fall due for one actor at the same minute (an infection roll, a stage's
end, a death roll), health's segment makes them all on one copy of the actor's list and writes one whole-list
`ConditionsChanged`. A wound and its
infection are separate conditions: the wound ends by its rests or a potion as today, the infection by its course.
Dressing stops the roll only if it commits before the roll's minute (principle 8): an act at 11:55 commits before the
world tick reaches 12:00. Dressing a wound already infected leaves the infection as it is.

## 5. Medicine: the `treat` act

A new mechanic, `treat` (`PipelineMechanic` in `session/turn/planning.py`, a row in `MECHANIC_OWNERS` and
`CHANGE_WRITES`), and a new intent family. Treatments:

| Treatment | For | Check (DC) | Minutes | Uses | Success |
|---|---|---|---|---|---|
| `dress` | a wound | medicine 10 | 15 | 1 bandage | `dressed`: it cannot fester; healing at full share instead of half. The −1 and its rests stay |
| `set` | a broken arm, leg or ribs | medicine 13 | 30 | 1 splint | `set` or `set_late` (section 4); failed by 5 or more, `set_badly` |
| `nurse` | an illness at `sick` or `grave` | medicine 12 (14 at grave) | 60, once a calendar day per sufferer and, at `grave`, once a grave day | — | the current stage 1 day shorter; at `sick`, the grave stage cleared; at `grave`, that day's death chance halved |
| `dose` | an illness | none | 5 | 1 remedy | its own remedy: the current stage 2 days shorter, the grave stage cleared at `sick`, the illness ended at `waiting`; a plain remedy: 1 day shorter |
| `examine` | anyone present | medicine 10 | 10 | — | names each illness the actor holds now (its stage, a `waiting` one included, which is then `known`) and each injury, in the world's words; never a later stage or an illness not caught. Failed: nothing new is named, the time (and a healer's fee) is spent, nothing changes |

- **Won and failed** (Q-543): a check won at a cost (margins −1 to −4) succeeds and takes half its minutes again;
  only the `failure` band (5 or more under) fails, and for `set` that band is `set_badly`. Section 12's success rates
  count a cost as won.
- **Shorter by fixed rules**: "the current stage N days shorter" moves the current stage's end and every later
  boundary N days earlier, never ending the stage before the next hour, or, for a course caught at 00:00, before
  the next midnight (section 3). Later stages keep their lengths.
- **Nothing for nothing**: a treatment with no use is refused before any roll or supply is used ("there is no wound
  to dress"); a remedy for another kind is refused, never used up; and a `dose` or `nurse` that the midnight clamp
  would reduce to no change (a plain remedy in the last day of a stage of a course caught at 00:00) is refused the
  same way, never charged, and so never a deed (Q-501). A `nurse` at `grave` still halves the next roll, so it is
  never refused for the clamp alone.
- **A new check kind `medicine`** (Wisdom), added to `CHECK_KINDS` (`rules/player/tree.py:37`) and `rules/checks.py`'s
  attributes, so a world's skills may list it; a new companion calling `healer` (`callings.py`: healer, physician,
  medic, herbalist, apothecary, nurse) helps it (party.md, 3). Failing `nurse` changes nothing. A concussion
  has no treatment but `examine`: it mends with time.
- **On whom**: the hero, a companion, or anyone present. The world's people keep no wounds or injuries, so for them
  only an illness (their row in the `health` section) can be treated: `nurse`, `dose`, `examine`. Treating someone not
  in the party is a deed only when it succeeds and changes something (Q-501): word's deed kinds gain `healed`
  (`rules/word/records.py:35-38`, trait `merciful`), judged by people's leanings, and by creeds where belief is built
  (belief-and-culture.md).
  `healed` is its own kind, never also recorded as `helped` for the same treatment. `examine` is never a deed.
- **Time is the act's minutes**, spent through the turn like any act's (principle 8): the treatment commits first,
  then the world tick runs health's segment over its minutes, so a wound passing its twelve hours or an illness
  turning while the hero treats another is decided there, after the treatment.
- **Supplies are gear** (gear-and-items.md; Q-496): new used-up kinds `bandage`, `splint` and `remedy`. A remedy's
  use names its kind (`remedy:<kind>`) or none (a plain remedy). **Their source** (Q-496), as the fuel stall's tank fuel
  is: the supplies are **not trade goods** (were they `medicine`-group goods, the stall's makers would never make
  them, or they would split the group's demand and move every world's economy, and crafting would use them up as
  `medicine` inputs, `crafting.py:125-130`). Definitions `bandage`, `splint`, `remedy` (plain) and `remedy:<kind>` for
  each kit kind, whose `kind` is the new used-up gear kind of the same name (`bandage`, `splint`, `remedy`: a
  definition's `kind` is its gear kind, `gear_items.py:58`, and only `goods` is a market good, `markets.py:108`), are
  added in `markets.founded` beside `carrier_definitions`; each
  medicine stall gets their offers in `market_providers`, as `shop_goods` with its own `stock` and `restock_per_day`
  (bandages 6 and 3, splints 3 and 1, each remedy 3 and 1), priced from the `medicine` group's base (a bandage
  250‰ of it, a splint 500‰, a remedy 1000‰), as
  `tank_fuel_offers` does (`markets.py:646-664`). Step 3's upgrade adds the definitions and the offers to a campaign
  founded before, as `session/upgrades/travel_rides.py:60-93` does for carriers and tank fuel, replacing by
  `offer_key` as it does (`:86-90`), since older upgrades call the current `founded`
  (`session/upgrades/world_economy.py:47`) and would otherwise add the offers twice. So a world needs no
  authored item, and the economy's groups, shares and demand do not move. Crafting at the apothecary's table
  (`rules/economy/crafting.py`'s used-up shapes gain `remedy`, from `medicine` and `materials`) makes a known
  definition, so a crafted remedy's kind is the definition it aims at. The existing **`healer_kit` tool** gives +2 to `medicine` checks while carried, with no charges;
  its words lose "bandages" to the new `bandage` kind (no published bundle names an item so). Today's `cure:sick`
  items keep their meaning (section 3). In `gear_uses.derive` a `remedy` kind is decided before the cure words, as
  food and bombs are (`gear_uses.py:80-88`), and `remedy:<kind>` joins `known()` and `EFFECT_KINDS`. **One owner**:
  using a remedy through `use_item` hands it to health's `dose`; `use_item` keeps only `cure:sick`.
- **Medicine the word means three things, kept apart**: the `medicine` check kind, the economy's `medicine` group (a
  trade good and a crafting input), and the remedy items made from it. No item is called plain "medicine" by the
  rules.

## 6. Healers

- **A capability on the person, not on their wares** (Q-495): a made person's row gains `heals: true`, set by the
  population maker for people it makes at a `healer` place or whose job matches the healer words (health's own list: healer,
  physician, doctor, surgeon, medic, nurse, herbalist, apothecary; not the crafting table's, which takes in alchemists
  and chemists and misses doctors), and authored on a bundle's person. Not a `service_kinds` entry: those come from wares (section 0),
  and a healer with nothing to sell has no provider row. **People made before** the rule have no flag: one health
  function reads the flag where stored, else applies the maker's same word rule to the person's stored job and place,
  so an upgraded campaign's healers heal without a reshape. A rule that later changes a person's role or calling
  recomputes the flag in the same change, so it never goes stale. One capability covers all five treatments; no
  specialism in this plan. **Temples**: a healer at a creed's observance place may name the creed as their
  affiliation, kept on the person's row (a healer may have no provider row; where belief's provider affiliation
  exists it is read first, belief-and-culture.md section 3); an ordinary healer, with the same fees, supplies and
  rules (a creed's charity would be a later rule of belief's). Play reads the stored flag, else the fallback above.
- **Supplies are a daily allowance** (Q-535): a healer can use, each day, 4 bandages, 2 splints and 2 remedies of
  each kind the settlement's medicine stall offers (section 5; none where there is no stall). The day's uses are kept in the `health` section's `served`
  (so the section arrives in step 3, section 16)
  (healer → day and counts, bounded by the healers who treated that day; dropped the next day). Not offers' stock:
  offers belong to a provider row (`market_providers`, `rules/economy/markets.py:574-605`), which a healer with
  nothing to sell lacks. A
  treatment whose supply is used up for the day is refused before any fee.
- The hero asks a healer for a treatment (the `treat` act naming them), in this order: the healer `heals` and
  is here; the target and treatment are valid (section 5's refusals); the supply is in stock; the healer is free
  (busy, below); then, in one turn, the fee paid, the supply used, the roll made (d20 + 6, +2 with the kit every
  healer carries) and the result committed. The fee, from the economy's figures: a day's wage of the settlement
  (eight hours of `livelihood.hourly_k`) for `dress` or `examine`, three for `set` or `nurse`, the remedy's price for
  `dose` (the remedy is the fee: one charge, not two). **The fee is for the attempt**, paid to the healer's
  household (`market_trade.household_of_person`, as `crime/bribe.py:92` pays a person; exact conservation); refused treatments cost nothing. Treating themselves, the hero uses their own gear.
- **Busy in an outbreak** (step 4): a healer in a settlement with an outbreak gives a stranger one treatment a day,
  at double the fee, unless the healer's regard for the hero is warm or (where belief is built) they share a creed;
  the day's treatment is counted in `served`.
- A healer can be hired along (the party's wage, party.md); their calling helps `medicine` checks.

## 7. Outbreaks

**One record per outbreak** in the new `health` section: `id`, illness kind, settlement, severity (1–5), its course
(`begins`, `peak`, `wanes`, `ends` days, rolled at its start from `outbreak|<settlement>|<kind>|<day>`: rise 5–10,
peak 5–10, wane 10–20 days), the **basis** (the settlement's named people at its start, fixed then) with its target
share and death budget from it (below), where it came from, the settlements it reached, its case count, its deaths,
and the day each member was last exposed (`exposed`: actor → day, at most everyone who was in the party during the
outbreak). **A basis of 0** (a
settlement not yet peopled at the start: towns are peopled on first arrival) is replaced by the named people the
settlement has on the first day it has any, and fixed then. **One active outbreak
per (kind, settlement)**; at most two kinds at once in a settlement and twelve in the world (Q-512); a start that
would break a bound does not happen. **Starts are taken in a fixed order** each day: pressures, then seasons, then carriers; within
each, by settlement id; the first to reach a bound takes it. **A game master's outbreak** is committed when its
event is folded (`fold_event` folds at load as a proposal, `events.py:261-291`), its bounds checked then, outside the
daily order; it `begins` on the day the economy would have recorded the event (`day + 1`, `events.py:292`), and its
first cases are made by that day's daily step; its plague event then runs from the day after (`day + 2`), a day
later than today's game master's event, as every outbreak's event follows its first cases. **Pressures across a catch-up**: `economy_day` can advance several days in one change (`world.py:872`);
health keeps a `pressures_through` day in the section and rolls each day from it to the day being closed, each with
that day's key. **Both cursors** (`pressures_through`, `caravans_through`) start, when absent, at the day being
closed, and advance every day under Off too, so turning Sickness on after a long Off catches nothing up. **Its
days**: the outbreak `begins` on the day its daily step makes it (D); its plague event runs from D + 1 to `ends`
(figures as today's plague; its length the outbreak's 20–40 days, not today's 30). A world person's case is
`caught` at 00:00 of that day, the turn-over's minute (by the `(start, end]` convention the last minute of the day
before), so its boundaries are midnights.

**Its life** (Q-530):

| Phase | Days | New cases | Outbreak deaths | Spread by carriers | Economy's event |
|---|---|---|---|---|---|
| rise | `begins` to `peak` | yes, growing | yes | yes | running |
| peak | `peak` to `wanes` | yes, at most | yes | yes | running |
| wane | `wanes` to `ends` | no | yes | yes | running |
| ended | from `ends` | no | no | no | ended |

At `ends` the outbreak stops: no new case, no spread from it, no outbreak death. People still ill run out their own
courses, independent of it, and recover or not by the ordinary rules (no outbreak death, since it has ended). The
record is kept 60 days after its end, without its people's rows (section 10).

**Begins** (Q-497) in three ways, each naming the kind by closed rules:

- **A pressure or the game master's event.** One owner, one order (Q-532): the economy's pressure matching
  (`events.fitting`, `rules/economy/events.py:162`) is read by health's daily step for day D, which runs after day
  D's market day (section 10); the plague event the next market day makes from it begins on D + 1, a day later
  than a plague raised today. **One a region at a time**: as today's `already(events, kind, REGION, region, day)`
  stops a second regional plague, health makes no pressure roll for a region that holds an active outbreak of the
  kind. And the reverse, for a campaign whose Sickness was turned Off with outbreaks still open: the economy raises
  no regional pressure plague in a region where an outbreak's event still runs (`already` checks only its own scope
  and place, `events.py:150-153`, and the two would multiply).
  With Sickness on, a pressure that fits `plague` opens an outbreak (health commits `OutbreakBegan`) when the
  economy's own roll passes: the same key, `pressure|plague|<region>|<day>`, against the same `PRESSURE_CHANCE_K` ×
  activity, so the chance is exactly today's. The economy's own raising skips `plague`; `fold_event` hands a game
  master's `plague` to health, which places a regional one as below, and the event later made from that outbreak
  carries `source: game_master`; and `fold_event`'s one-a-week check (`events.py:289-291`) also counts outbreaks the
  game master began in the last 7 days, so a second event folded before the next market day is refused; the market day then makes, ends and sizes the economy's event from the committed
  outbreak records, so the two never disagree on days or severity and no second event exists. The kind: by the
  pressure's words, whole words only, the first list that matches in this order: `rot` (rot, wasting), `enteric`
  (flux, water, well), `cough` (cough), else `fever` (fever, plague, sickness, disease, pestilence, or nothing
  more). Severity 3. **A region's pressure** picks one settlement of the
  region, by a seeded draw `outbreak_region|<region>|<kind>|<day>` among its settlements without an active outbreak
  of the kind; the outbreak is that settlement's, and carriers take it on. **Where no outbreak can start** (no such
  settlement, or a bound reached), nothing starts and no plague event is raised either: under Sickness on, plague is
  never an economic event without an outbreak behind it.
- **By season** (Q-513): on the first day of winter and of summer (two of the world's six seasons), each settlement
  without an outbreak, in a region without one, rolls its own `outbreak_season|<settlement>|<day>`: hamlet 1%,
  village 2%, town 3%, city 5%, halved at Mild, ×1.5 at Harsh; in winter `fever` or `cough`
  (`outbreak_kind|<settlement>|<day>`), in summer `enteric`; severity 1–3 (`outbreak_severity|<settlement>|<day>`).
  Every settlement rolls; then, where a region has more than one success, one is chosen by a seeded draw
  `outbreak_season_pick|<region>|<day>` among them, so no settlement's place in an order makes it likelier.
- **A carrier** (below), at the source's severity less one (never below 1).

**The economy's face** (Q-497): the outbreak makes the economy's `plague` event at its settlement, from its start
to its `ends` day, with figures by severity. Severity 3 is today's plague exactly:

| Severity | Output | Demand | Medicine demand |
|---|---|---|---|
| 1 | 950‰ | 950‰ | 1250‰ |
| 2 | 900‰ | 900‰ | 1500‰ |
| 3 | 800‰ | 800‰ | 2000‰ |
| 4 | 750‰ | 750‰ | 2250‰ |
| 5 | 700‰ | 700‰ | 2500‰ |

The medicine column is the group's own figure, multiplied with the all-goods one as today (severity 3's medicine
demand is 800 × 2000 = 1600‰), and never past `MOST_K` (2500, `events.py:36`). Economy's events gain a per-row
figure override, which only the plague event made from an outbreak uses. The economy owns its event row; health owns
the outbreak; the economy's market day reads new outbreaks and makes their events, and no longer raises `plague`
from a pressure itself while Sickness is on. Where a regional plague from before Sickness was turned on still covers
the settlement, the outbreak makes no event of its own (the two would multiply, `events.py:126-134`).

**The world's people fall sick** (Q-500, Q-530). Each day from `begins` until `wanes`:

- **How many**: the day's **ceiling** is the **daily cap** (severity × 2) on peak days, and on rise days the cap ×
  (days since `begins` + 1) ÷ (rise days + 1), rounded up, at least 1, so a rise grows to its peak. The day's count
  is a seeded number `outbreak_count|<outbreak>|<day>` from half the ceiling (rounded up) to the ceiling, never more
  than the **target share** still allows (severity × 50‰ of the basis, rounded down, at least 1, less the cases so
  far), never more than the eligible people.
- **Who**: the eligible people ranked by `outbreak_case|<outbreak>|<person>` (each person's own key, so a person's
  place never depends on who else is there), the first that many. Eligible: of the settlement's named people, not
  dead, not ill with a spreading kind, not immune to the kind, not a companion. **People's immunity** is kept: a
  world person's illness row becomes an `immune` row (person, kind, until) when they recover, kept until it lapses
  (bounded by the named people), so no one is a case twice in one outbreak or within a year.
  The same day processed twice finds its cases already made and makes no more.
- A minor or a protected person may fall sick; their course never turns grave (section 3). `PersonFellSick` keeps
  them home (routines' reading), puts them on ambient talk's `worry` topic and their card; `PersonRecovered` at
  their course's end. People's courses are the same kits and course function as the hero's; only the hero's `treat`
  changes them.

**Deaths** (Q-489, Q-512). An outbreak's **death budget** is the basis × severity × 6‰, rounded down, and at least
1 at severity 4 or 5 where the basis is 20 or more, fixed with the basis: severity 5 allows 3%, a town of 30 one
death at severity 4 or 5 and none below; people moving in or out later change neither. Each
day closed (D − 1) on which the outbreak was in rise, peak or wane, while budget remains (so the last wane day
still rolls), the sick people **whose course names this outbreak** with a grave-day end inside day D − 1 (section
3, whatever their stage at the step's minute), skipping any grave day at or below `death_rolled_on` as the step's own
working rows hold it (so two outbreaks in one settlement never roll one course twice), who are `elder`s
(kinship's band) and not protected are taken in the order of `outbreak_death_order|<outbreak>|<day>|<person>` (a seeded
ranking, never person id), each rolling `outbreak_death|<outbreak>|<person>|<day>` against their course's `death_k`
(section 3: the stored `death_k`, used as stored, the severity already in it for a world person's course and not
for a departed companion's), halved if a nursing counts for the grave day the roll closes (section 3's rule; for a
world person's calendar grave days, a nursing on D − 1 counts); never anyone with the hero
at that minute, as the living world never takes one; a death spends one of the budget, and the day's
rolls stop when it is spent. A death is the living world's `PersonDied` with cause `illness` (its news, estate and
ties as that plan orders them: health's daily step passes its deaths to `lives.after_deaths`). The draft's "elders
and the frail" becomes elders only: the world keeps no frailty.
**The living world's age deaths** keep doubling for elders under a plague event with no outbreak behind it, or with
Sickness Off (principle 7), and stop doubling in a settlement with an outbreak while Sickness is on, where health's deaths are the illness's (Q-537): one source
of illness deaths, never two. The living world is built (section 0), so this is health's step 4 editing
`lives._plague`.

**The hero and companions catch it** (Q-491, Q-531) by being there. The world tick runs after the act, so a
journey's hero is already at its end in every segment (section 0); health keeps where the hero was, `hero_at`
(settlement and since, in the section), read as the turn started through every segment of the turn and moved once,
at the turn's end. **Which segment is a day's**: the world tick cuts a turn into `(start, end]` segments and runs
the midnight's turn-over after the segment that ends at 00:00 d (`world_tick.py:210-246`), so minute 00:00 d belongs
to day d − 1. Day d's exposure is made in the **first segment lying inside day d** (after day d's turn-over), at
that segment's start; a turn that ends at 00:00 d does not reach day d. "First" is of the turn: a turn
that begins within day d (an arrival at 15:00) makes day d's exposure in its own first segment inside day d, and
`exposed` holds each actor to one roll a day. A campaign's first day is no exception. A day counts as **spent there** when the
hero's settlement at the turn's start and at its end is the outbreak's: then each day the turn reaches, by this rule,
rolls; otherwise only the last day the turn reaches, at the settlement where it ends. Each member present rolls `exposure|<outbreak>|<actor>|<day>` once, marking the
outbreak's `exposed` for that actor (`OutbreakExposed` names the actor), so no actor rolls twice for one outbreak on
one day, whatever the turns or a reload. Members are exposed from `begins` until `wanes`, as the world's people fall
sick: no exposure in the wane. A course caught so is `caught` at **00:00 of the exposure day**, however the day
is cut into turns (every wait is at least a whole day, section 13, so this never reaches back past an arrival that
matters). Where two outbreaks expose one actor the same day, they are taken in outbreak id order, so the first to
succeed gives the one spreading illness. A companion's Constitution modifier is 0. The chance, in thousandths, in this order:

1. immune to the kind, or within its immunity: 0, no roll;
2. `base[kind] × severity × 10 ÷ 3`, with base `fever` 8, `cough` 10, `enteric` 6, `rot` 4 (percent);
3. less the Constitution modifier × 10 (a negative modifier raises it);
4. held to 10..250 (1% to 25%);
5. halved by a ward, rounded down: one ward counts however many are worn;
6. rolled as `deterministic_roll(seed, 1, 1000) ≤ chance`.

A **ward** is gear with the property `wards:<kind>` (a mask, a charm), worn. **Remedies cure; wards protect**: a
remedy taken never protects.

**Spread** (Q-498) is one hop a carrier, at the destination only when a check passes; an infected traveller is not an
outbreak. Carriers:

- **The economy's caravans** (`rules/economy/caravans.py`; spread does not wait for the living world). Health keeps
  a `caravans_through` day in its section, as word keeps `brought_through`, and reads once each arrival after it whose
  place is the caravan's destination (a caravan coming home is not one) and whose origin had an open outbreak on the
  day it left. One `EconomyAdvanced` may span several days; the cursor covers them. Health's daily step runs after
  the market day that moves the caravans, and before the next market day that makes plague events.
- **The hero**, arriving at a settlement other than `hero_at`'s while at `waiting`, `sick` or `grave` with a
  spreading kind: the turn's last segment finds the change (as `hero_at` is held through the turn), once, keyed by
  the hero's course and the settlement.

Each arrival rolls once, `outbreak_spread|<outbreak or course>|<caravan or hero>|<settlement>|<day>`, at severity ×
5% (the hero: 10%), and never to a settlement this outbreak reached before, one with an active outbreak of the
kind, or past four settlements reached from one record (the band in section 12, enforced). A hero's course names its
source outbreak (section 3), so the new record takes that outbreak's severity less one and its reached list. A quarantine stops
the world's carriers, never the hero who breaks it (Q-533):

| Carrier | Under quarantine |
|---|---|
| a caravan, a line, a world traveller | does not leave; carries nothing out |
| the hero obeying it | does not leave by caravan or line; on foot, leaving is the decree's offence (below) |
| the hero breaking it | leaves (on foot, or on their own mount or cart: the same offence), still ill, and arrives as any carrier: the ordinary roll at the next settlement |

The new record names its source.

**Word** (Q-512): what is known travels as word, never as state. Word's maker gains an `outbreak` kind told at weight
3 from the settlement when the outbreak begins, by band ("a fever in Millbrook", "sickness somewhere east"); a
quarantine is told as politics tells a sitting today; a death is told by the living world's `PersonDied` word. A
person at `grave` is seen where they are, never told. **The hero found out as a carrier** (Harsh only): when the
hero's arrival started an outbreak and the hero was visibly ill (`sick` or `grave`) on arriving, word gains a
`brought_sickness` deed told from that settlement ("the stranger brought it"); not `carried`, which is word's own
transmission kind (`rules/word/tales.py:255`).

**Ends** on its `ends` day, fixed at the start (the table above); people still ill run out their own courses, and
only people at `waiting`, `sick` or `grave` count as cases. The economy's event ends the same day, made so by the
market day from the record.

**Quarantine** (Q-499), built as the curfew is (`closes_borders` cannot do it: it closes region borders, for
caravans only):

- **The issue**: politics' `ISSUES` gain `sickness`, its signal the worst open outbreak's severity × 20 among the
  polity's law places (severity 3 reaches 60, past the matter line of 30; severity 2 reaches 40 and can be brought on
  a quiet day; severity 1, 20, never alone).
- **The proposal**: `quarantine` (law authority, `{"sickness": 3}`, policy `{"quarantine": True}`), set at each
  settlement of its ground as every proposal is.
- **Where it holds**: `effective.quarantine_at(place)` is the policy at the place **and** an open outbreak there. A
  polity's decree closes whichever of its towns is sick and stops by itself when the outbreak ends; a later sitting
  can repeal the policy.
- **What it closes**: caravans' `_shut` refuses a route with either end under quarantine; a line neither departs from
  nor calls at one; no world person's journey leaves one.
- **The offence**: the hero leaving under quarantine on foot is an offence, made as the curfew's is
  (`rules/crime/curfew.py`, crime's one record).

Politics owns the issue, the proposal and `quarantine_at`; health only gives the signal.

**Sickness Off**, or a plague event already running when the player turns Sickness on: the economy's plague event
is exactly today's, economic only; no outbreak record, nobody falls sick (Q-502).

## 8. The hero, companions and death

- **The hero**: any stage but `grave` is effects and time. At `grave` the player is told plainly (a warning line and
  the card), and the hero is abed until it turns: planning (`session/turn/planning.py`) gains an `abed` input,
  passed as `fighting` is, and **out of a fight only** refuses what moves or exerts the hero (in a fight, the hero
  fights at the grave effects; `_NOT_IN_A_FIGHT` already rules there): a list of intent families and reasons beside `_NOT_IN_A_FIGHT`
  (`planning.py:23-25`), such as the travel and ride families, `explore` (its `hunt` reason included), `attack`,
  work, crafting, stealing, and the reason `check:climb`. The list also holds an ability that would open a fight and wayside `help`.
  Ability turns (`_ability_turn`, `run.py:692-709`, the hotbar included) build their `PlannedAction` directly, so
  the refusal sits in `resolve_turn` beside `cells.held` (`resolution.py:331-338`), which cards, typed lines and
  ability turns all pass; **map travel** builds its own without `plan_action` (`run.py:774`), so `_map_travel_turn`
  refuses it too, beside its `held` check (`:779`). Eating, drinking,
  using an item, treating oneself, talk, rest, waiting and the meta mechanics stay allowed, so a grave illness never
  starves or parches the hero into another death. A fight or encounter that comes to the hero anyway is
  met at the grave effects, as a beaten hero meets one. In Hardcore only,
  each grave day's roll `illness_death|<actor>|<course>|<k>` is made at the end of that grave day (section 3:
  `grave` + k days), against the course's `death_k` (section 3), halved if a nursing within that grave day
  committed before the roll. A death ends the campaign as a Hardcore defeat does
  (`CampaignEnded`, reason `illness`). Outside Hardcore a grave illness never kills. A death inside the tick is
  accepted: health's later segments in that turn do nothing once `campaign_ended` holds, and the world's other
  systems run their minutes as they would.
- **Companions**: the same roll, **where companions can die** (the `companion_deaths` setting, Q-183; Hardcore
  locks it on), through `CompanionDied`. The first draft said Hardcore only; the existing setting already decides
  whether a companion may die and is reused (Q-489). A companion at `grave` waits
  where they are (party.md's waiting: health's segment writes `CompanionOrdered` `stay` at the minute the grave stage
  begins, or at the first segment after one joins already at `grave`, as a fight leaves one behind; if a fight is on
  (`orders.order` refuses `stay` then, `orders.py:57-58`), at the fight's end, as `_come_round` does
  (`fight.py:822-826`); never for a member already waiting; `orders.come_back`,
  `orders.py:67-78`, refuses to bring back a member at `grave`, and, if the owner agrees (Q-552), `party.join.leave`
  refuses to dismiss one; after it turns they come back as any waiting member does, when asked)
  until it turns.
- **The world's people** die only by section 7's budgeted roll.
- **Contagion is never a harm** in `HARMS`'s sense and never an attack; its only social cost is Harsh's
  `brought_sickness` word (section 7).
- **Ability healing** (Q-504) by explicit effects, never by the purpose label: `clear_status` gains a `status`
  field, checked by the tree's checker (`tree.py:313-330`) against `wounded` and the illness kinds and carried out by
  `ability_use.py` through health. Naming `wounded`, it ends a wound as a potion does today; naming an illness kind, it acts exactly as a dose of that kind's
  remedy (section 5's `dose` row, the `waiting` rule included). A healing purpose with no such effect cures nothing.
  Nothing else in an ability touches health.

## 9. What the narrator, the dialogue and the game master are told

- The narrator: the hero's and companions' conditions as the world's symptom words and stage ("feverish, worse");
  never a course's future. A treatment's committed result; an outbreak's word as the place's mood. A claim of an
  illness, cure or death the turn did not commit is refused by the claim check (claims by subject, Q-14).
- Dialogue: a sick person speaks as sick (their stage as a word); a healer's diagnosis is the `examine` reading,
  never the model's.
- The game master: the outbreaks in its area and their severity, as data; it may raise one only through the
  pressure and event owners, which health turns into an outbreak by section 7's closed rules. It never picks a kind's
  mechanics.

## 10. State, owners and changes

- **The owner is `rules/health/`** (a new package; an RPG system map node): `kits.py` (the kits and bounds),
  `course.py` (rolling and reading a course, the flux adapter), `injuries.py`, `treat.py` (the mechanic),
  `outbreaks.py`, `day.py` (`segment` and `daily`).
- **Conditions** (written by `ConditionsChanged` as today): new kinds `illness` (section 3's one field list), the injuries of section 4 (with `taken`, `set_state`, `mends`,
  `penalties`), `mended_crooked` (with its limb), `scarred` (count, last sources) and `immune` (kind, until); the
  `wounded` row's new fields (section 4). The hero's `sick` timed effect stays as it is.
- **Who holds whose illness** (review 2, 4.3): health owns the mechanics and the course function; the hero's and
  companions' illnesses live on their own `conditions` (never also in the `health` section); the world's named
  people's illnesses live in the `health` section; the living world owns what a named person's death does.
- **The `health` section** (named in `foundation/state/sections.py` and `access.py`, AL020), with its bounds:

  | Holds | Bound |
  |---|---|
  | open outbreaks | twelve (Q-512) |
  | ended outbreaks, without people's rows or `exposed` | 60 days after their end |
  | the world's people's illnesses (person, and section 3's one field list) | at most three a person (one spreading kind, a bite, an infection: rows outlive their outbreak, and a departed companion's may have none); a row becomes an `immune` row at `PersonRecovered`; the rows of anyone dead by any death change (`PersonFinished`, `PersonDied`) are removed by `HealthDayKept` |
  | the world's people's `immune` rows (person, kind, until) | the named people; removed when they lapse |
  | an outbreak's `exposed` (actor → day) | everyone who was in the party during the outbreak; dropped at its end |
  | `hero_at` (settlement, since); `caravans_through` and `pressures_through` (a day each) | one each |
  | `served` (healer → day, counts) | the healers who treated today; dropped the next day |

  Quarantines are politics' decisions and stay there.
- **Changes** (`foundation/state/changes.py`): `OutbreakBegan`, `OutbreakSpread`, `OutbreakExposed`, `OutbreakEnded`,
  `PersonFellSick`, `PersonRecovered`, `TreatmentGiven` (for the deed and the fee, beside the conditions and purse
  changes), and three more, so every write has a change:
  - **`PersonCourseChanged`**: a world person's course edited (a stage shortened by `nurse` or `dose`, `known` by
    `examine`, `nursed_on`, a grave stage cleared when protection begins). A world person's `death_rolled_on` is
    written by `HealthDayKept` with the day's rolls.
  - **`HealthNoted`**: `hero_at` moved, a healer's `served` counts for the day.
  - **`HealthDayKept`** (as the living world's `LivesSeason`): the day's bookkeeping, one per daily step: each
    outbreak's `last_day`, its `cases` and `deaths` counters and a basis set later; each rolled row's
    `death_rolled_on`; `caravans_through` and `pressures_through`; the rows of
    the dead removed (health's own deaths, the living world's age deaths and `PersonFinished` of people with rows); lapsed `immune`
    rows and ended records past 60 days pruned; yesterday's `served` dropped.
  **Processed once**: each outbreak's `last_day` is the last day its cases, deaths and spread were made; the daily
  step does nothing for an outbreak on a day at or before it, so a day processed twice makes no more cases. Deaths
  stay `CompanionDied`, `CampaignEnded` and the living world's `PersonDied` (whose reducer only marks the person
  dead, so health's budget and rows move by `HealthDayKept`). `DEATH_CHANGES` lists `PersonFinished`, `CompanionDied`
  and `PersonDied` (`word/records.py:33`); `CampaignEnded` is not a person's death and stays out of it.
- **The reducer's limits** (Q-490, Q-529): a minor is never a companion (`companion_joined` is on `HARMS`) and the
  hero is never one (`kinship.is_minor` excludes the hero, `kinship.py:281-282`), and `person_died` is on `HARMS`
  already, so a minor's death of any cause is refused today. The new check is narrow: the reducer refuses a
  `PersonFellSick` or `PersonCourseChanged` that gives a minor (by `kinship.is_minor`, as `_refuse_harm` does) a
  course with a grave stage, whatever path made it. It cannot do the same for the
  rest of principle 6's protected: `direction.protected()` lives in `rules`, which `foundation` may not import, and it
  holds companions, whom section 8 lets die. Health's own rules apply that list (section 3), and the gates test it.
- **The scheduler only orchestrates** (review 1, 6.2): `session/turn/world_tick.py` folds `health.day.segment` in
  each segment (after word's segment: falling-due rolls, exposure, the hero's arrival) and `health.day.daily` in
  `_turn_over` last, after the market day, family's day, `carrying.daily` and word's day (so the living world's age
  deaths are settled first and a person who died of age is not rolled; word made by health's changes is held to the
  next day's release as any word is): outbreaks begin, cases, deaths, spread by the caravans that day moved, end.
  The next market day makes or ends the plague events from the committed records. Politics' close reads open outbreaks for its
  `quarantine` matter. The first draft's "politics' day scheduler" was wrong: `rules/politics/day.py` is politics'
  own close, and health does not run inside it.
- **In the order of the minutes** (Q-527, review 2, 4.6): health's segment gathers what falls due within its minutes
  (a stage boundary, a wound's twelfth hour, a grave day's end, the start of a day's first segment for exposure,
  section 7) and handles them in minute order. At one minute, in this order: stage boundaries and immunity, then
  wound infection rolls, then grave-day death rolls, then exposure (in outbreak id order). Every roll's key names its purpose and its own subject and day, never
  the segment, so one turn of 24 hours and many turns making the same 24 hours, with the same acts committed at the
  same minutes, give the same health.
- **Document version** (Q-502): only step 3 changes the stored shape (the `health` section, first needed for
  healers' `served`), with its upgrade in `session/upgrades/` adding the section empty: the next free version after
  `main`'s 55 and belief's, fixed when built. Step 4 adds outbreaks and people's rows inside it, which the empty
  section already allows. **No plague event is converted**: an upgraded campaign starts with Sickness Off, so its running
  plague stays the market event it was. Steps 1 and 2 add condition kinds and fields to existing lists and a
  setting read with a default (as weather did, `_WEATHER` and `preset`, `rules/settings.py:223-235`), which are no
  reshape.

## 11. Settings

**Sickness**: `Off`, `Mild` (seasonal outbreaks halved; turns-grave and death chances halved; injuries at 15%,
infection 10%), `Normal`, `Harsh` (turns-grave and death chances ×1.5; injuries at 50%, infection 30%; crooked limbs;
the carrier found out). Every grave or death chance is held to 40% after the setting's multiplier and the world's tuning (Q-539); injury
and infection chances are the setting's own figures.
A new game takes it from its difficulty (story Mild, normal Normal, harsh Harsh), as weather does
(`rules/settings.py:223-235`); a campaign made before it reads `Off` until the player changes it (Q-502). Turned Off
mid-campaign: principle 7.

**Off** (Q-536) turns off the new illness and injury simulation, not the medicine for what today's game has:

| Under Off | |
|---|---|
| `sick` from bad food and water (the `flux` adapter) | as today |
| illness courses of every other kind; outbreaks touching people | none |
| lasting injuries; wound infection | none |
| `examine` | offered: names today's wound and `sick` |
| `dress` a wound | offered, a deliberate change from today: healing at full share; the wound's −1 and rests stay |
| `set`, `nurse`, a kind's remedy | nothing to treat in a campaign that was always Off (a plain remedy or `cure:sick` still ends `sick`); after Off mid-campaign, injuries and courses already held can still be set, nursed and dosed while they run |
| plague | the market event, as today; the living world's age doubling under it, as that plan has it |

So the player under Off meets no illness, infection, fracture or outbreak, and can still have a wound dressed.

## 12. Balance bands

Run in the balance simulation (RQ-5.3) at Normal, with the reasonable player gaining a rule: dress a wound when a
bandage is carried, visit a healer when sick (before `grave`, when the hero is abed) or with a broken limb. **Every share is of campaign days**,
not turns (a hundred turns can be a day or a month). Every band is measured over **200 seeded runs** and read as the
mean with its spread, never one run; the probability bands (grave and death per illness) are also checked directly
against their configured figures. Outbreak rows are reported **by severity**, 1 to 5, each against its own share and
budget. Healers are measured apart from the hero: their success rate, and the share of days a healer has each supply
in stock, during an outbreak and outside one.

| Measure | First 30 days | First 180 days |
|---|---|---|
| Days the hero is ill (any stage) | ≤ 8% | ≤ 8% |
| Days with a lasting injury | ≤ 15% | ≤ 12% |
| Illnesses that turn grave | ≤ 12 in 100 | ≤ 12 in 100 |
| Hardcore illness deaths | — | ≤ 25 in 1,000 illnesses |
| Treatments that succeed, a cost counted as won (hero's attempts, by treatment; `dress` at DC 10 up to 95% with the kit and Wisdom) | 50–90% (`dress` and `examine`, both DC 10, 50–95%) | 50–90% (`dress` and `examine` 50–95%) |
| Healers' treatments that succeed (d20 + 8 never fails `dress` or `set`; `set_badly` comes only from the hero or a companion) | ≥ 95% | ≥ 95% |
| Remedies in stock at a medicine stall during an outbreak (the stall's supply offers, section 5) | ≥ 1 on 80% of days | |
| Outbreaks a region a year begun by a season (pressures and carriers counted apart) | — | 0–2 |
| Outbreaks a region a year begun by a pressure | — | at most one at a time; under a plague pressure held past 75, about one every 20 days after the last ends, as today's plague events |
| Outbreak's people ever ill | ≤ its target share | |
| Named deaths in an outbreak | ≤ 3% of the settlement's named people, or 1 where the budget's floor gives it; never over budget | |
| Named deaths per outbreak, by severity and kind (reported, no lower band) | reported to the owner for Q-489's figures: the kit's figures give about 0.06 in a city at severity 3 (about 15 cases, 3 elders, 10% grave, 20% of those dying) and about 0.3 at severity 5 with `rot` | |
| Outbreak length | its rolled course, never longer | |
| Settlements one outbreak reaches | ≤ 4 (enforced) | |
| Quarantine length | never past its outbreak's end + 7 days | |
| The hero's level | today's band unchanged | |

## 13. Authoring and the World Forge

- **Bundles**: an `illnesses` block (section 3) and creatures' `carries` (the enemies plan's creature data), checked
  at import. A creature that carries `bite` gives each actor it hits **one** roll a fight (the course `caught` at
  the fight's end minute), `bite|<actor>|<fight>`,
  at 25%, from the first carrier to hit that actor in the fight's order; more carriers, or more hits, add no roll.
- **Bounds** a world's tuning must stay within (Q-512, Q-539): each day range between half and one and a half of the
  kit's, rounded to whole days, a grave stage and an outbreak kind's wait at least 1 day each (so `d` is never below
  1 and `death_k` never passes the 40% hold); turns-grave and death chances between half and double the kit's; and every final chance, after the
  world's tuning, the setting and severity, never over 40%. Effects, spread, ward kinds and outbreak chances are not
  tunable. The same kit plays alike under any name.
- **`wasting` is out** (Q-512): an authored illness with its own course and effects is a later authored-effects plan;
  a curse or a quest that wants one uses a kit.
- **The editor**: an Illnesses page beside the bestiary.
- **The World Forge**: the ordinary-life stage (`genesis/forge/world_forge_ordinary_life.py`) drafts the world's
  illnesses on the kits, and the bestiary stage marks which creatures carry one; a model gate for both.
- **The three bundles**, by Claude for the owner's review: illness names for the kits and the words of their seasons;
  Aurelia's Ashen Remnant lore may own its `rot`; Vesper-9's are machine and street sicknesses.

## 14. Gates

- Unit: each kit's course fixed at catching and stable across loads and rests; grave replacing sick days; care
  clearing grave; stages read without writes; immunity; no stacking; the flux adapter's five rows; treatments by check
  and their refusals; the injuries' eligible sets, one per event, setting states and crooked limbs at Harsh only;
  roll-kind penalties; walking-only slowing; a wound's one infection roll; healers' fees conserved and charged on the
  attempt; outbreaks' kinds from their sources, uniqueness and bounds, cases within share and cap, deaths within
  budget, spread once per arrival, the world's carriers never out of a quarantine; the reducer refusing a minor's grave stage,
  and health's rules a protected person's; Hardcore-only hero deaths and the `companion_deaths` setting; Sickness Off's table;
  the upgrade adding an empty section. And from review 2: the daily death chance over `d` grave days giving `p` to
  within rounding of ten-thousandths, after the 40% hold; a protected actor's course made without a grave stage, and
  a person becoming protected mid-illness losing theirs, the reducer refusing a forged one; one injury roll a fight
  whatever the order of blow and defeat, a failed roll counted as resolved; a broken arm's two-handed −2 from the
  attack terms only; a crooked leg's −1 sneak and climb and no lasting slowness; the party walking at its slowest
  travelling member's pace; scars kept when the look's accessory is taken; a healer refusing with a supply out, and
  fee, supply and result in one turn; `dose` by a healer charged once; a failed `examine` changing nothing; one
  `bite` roll per actor a fight; the outbreak's four phases; a region's pressure starting one settlement's outbreak,
  and none (and no event) at the bound; the season pick unbiased by settlement order; the rise growing to the peak;
  a day's cases made once when the day is processed twice; deaths in seeded order within a budget fixed at the
  start; one exposure per actor, outbreak and day across reloads; the exposure chance's six steps; the hero breaking
  quarantine carrying it on, the world's carriers held. And from agent round 1: a companion's course keeping its
  grave stage and dying where `companion_deaths` is on, while a quest giver's cannot; the economy's own pressure roll
  unchanged; a game master's regional plague placed in one settlement; `quarantine_at` only where policy and outbreak
  meet; a healer with nothing to sell treating, and an older population's healers by the same rule; illness effects
  through the four readers and none on a companion's attributes; exposure only for days spent there, and a journey's
  arrival found by `hero_at`; a caravan arrival read once across a multi-day `EconomyAdvanced`, a homecoming not; no
  recovered person a case twice; Sickness turned Off mid-campaign; a concussion's first-night rest; the fight's one
  conditions write holding its injury. And from agent round 2: a hero carrier's new outbreak from its source; the
  pressure roll skipped while the region holds one; spread stopping at four settlements; the game master's outbreak
  counted in its weekly limit; a sick person joining and leaving the party keeping their course and immunity; one
  conditions write per actor per minute; a world person's death roll on the grave day just ended, after family's
  day, never with the hero; the day's bookkeeping in one change and a day processed twice changing nothing. And
  from agent round 3: a remedy bought at a medicine stall's supply offers and one crafted; an abed hero
  eating, drinking and dosing themselves, and refused travel; a sick member dismissed, and one leaving unpaid,
  keeping course and immunity in the section, and a sick person joining with theirs; a potion healing through rot;
  members' needs cut at a stage boundary; the game master refused a second event before the market day; starts at a
  bound in their fixed order; the kind from words by precedence. And from agent round 4: supplies offered by
  every medicine stall and restocked, the economy's groups and demand unmoved, crafting never using them as
  `medicine`, and an upgraded campaign given them; an abed hero refused map travel; a resting companion with rot
  not healing; a member joining at `grave` told to wait; pressures rolled for each day of an economy catch-up; no
  exposure in the wane; no regional pressure plague beside an outbreak's event after Off. And from agent round 5:
  an exposure's course the same however the day is cut into turns; a one-day grave stage rolling once, and `d` days
  `d` rolls; an abed hero refused an ability that opens a fight; a grave companion not brought back; the supplies'
  offers once after every upgrade; the cursors after a long Off; one carrier roll for a journey's arrival. And
  from agent round 6: a wait to 04:00 and a wait to 00:00 then to 04:00 giving the same exposures; the first death
  roll a whole day after the grave stage begins; the last wane day's deaths rolled; an abed hero fighting; a grave
  companion's stay after a fight; two outbreaks' exposures in id order; tuned ranges in whole days. And from agent
  round 7: a dosed person joining, and a dosed member leaving, between a grave day's end and the next midnight
  making exactly `d` rolls; a course caught at 00:00 shortened to a midnight, and on a stage's last day nursed but still rolled, its plain
  remedy refused; two nursings either side of a midnight
  in one grave day refused the second; an arrival at 15:00 rolling that day's exposure once. And from agent round
  8: a nursing at 00:00 counting for the next roll; two outbreaks in one settlement rolling a person once; a
  companion dying while ill leaving no rows; a grave companion's dismissal (Q-552).
- **Step 1 has no in-play source of illness** (infection is step 2, outbreaks step 4, bites step 6): its gates use
  fixture courses; the full replay below passes from step 4.
- **Health replay** (Q-527): a fixed scenario run as one turn of 24 hours and as many turns making the same 24 hours,
  the same acts committed at the same minutes, across a wound's twelfth hour, a stage boundary, a midnight's grave
  roll and an exposure: identical health, meaning health's own records (courses, injuries, wounds' fields, rolls
  made, deaths, outbreaks). The body's needs and healing are not part of it: the body's step runs before the world
  tick (`run.py:308-312`) and is not cutting-invariant today (`members_lived` accrues by turn), so a course caught
  inside a tick reaches the body from the next turn. A dressing begun just before the infection roll, and a nursing just before
  a grave day's end, give the same result however the time is cut.
- **Upgrade compatibility**: an old campaign holding a wounded hero, an active `sick`, a running plague event,
  companions with conditions and a named population, upgraded: all five keep their behaviour; the old wound has no
  `since` and never festers.
- Registration: `MECHANIC_OWNERS`, `CHANGE_WRITES` (with `health` on `companion_joined` and `companion_left`),
  `rules.health.day` in `TICK_OWNERS` (`test_mechanic_owners.py:67-76`), `treat` in `run._ACTION_TYPE`, the
  `gm_economic_event` fold's hand-over of `plague` to health, the RPG system map node for `rules/health/`,
  architecture lint (AL013, AL018 to AL021) at 0.
- Playthrough: a broken arm set in time by a healer and one left to mend crooked at Harsh; a wound dressed and one
  that festers; a fever caught in an outbreak, nursed before it turned grave, and passed; Hardcore grave illness with
  its warning.
- **The joint gate** (step 4; the living world is on `main`; in a city, or at severity 4 or 5, so the budget allows
  a death; on a fixture seed chosen so an elder turns grave and dies, since deaths are rare by design, section 12): one outbreak's whole life; its spread and quarantine join it in step 5. A settlement's outbreak
  begins, its named people fall sick, a healer treats one for the hero's fee, the economy's plague event runs at its
  severity, a caravan carries it to the next settlement, its government decides a quarantine, an eligible elder dies
  through `PersonDied` (and is not also rolled for age), the outbreak ends on its day and the economy returns. Then
  the same days with Sickness Off: the plague event runs as today and no one falls sick.
- The published-world golden: a new game (`create_new_game_session`), so Sickness from its difficulty (Normal);
  its diff explained: the version, the empty section, the supplies' definitions and stall offers, and any injury,
  infection or exposure the run's own rolls make.
- The balance simulation's bands (section 12).
- Model gates (Haiku low): the `treat` intent family (dress, set, nurse, dose, examine; on self, a companion, a
  stranger; negatives: "I feel sick of this town" is talk); the narrator with an illness and an injury (no invented
  diagnosis, symptoms in the world's words, no course's future); the Forge's illnesses.

## 15. Owner decisions and questions (Q-485 to Q-513, Q-527 to Q-539, Q-542 to Q-543, Q-552)

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-485 | **One plan** for illness, injuries, medicine and outbreaks; poison and madness left out, the course rule general enough to take poison later? | Yes. | step 1 (must settle) |
| Q-486 | **Illness kinds as engine kits** by spread and course, named by each world? | Yes. | step 1 (must settle) |
| Q-487 | **Today's `sick`** stays as it is, read as `flux` through one adapter (section 3's table), a day long, never an outbreak? (Alternative: move it to a condition, every golden moving.) | Keep it: no churn. `enteric` is the water outbreak. | step 1 |
| Q-488 | **A course fixed when caught**, changed only by treatment and the death roll; a year's immunity after? | Yes. | step 1 (must settle) |
| Q-489 | **Who can die of illness**, with turning grave and dying in grave as two figures: the hero only in Hardcore, a companion where `companion_deaths` is on (amended: the first draft said Hardcore only), both from a warned grave stage; the world's people only by an outbreak's budgeted deaths through `PersonDied`? | Yes. Reusing the setting keeps one answer to "may companions die". | step 1 (must settle) |
| Q-490 | **Minors** may be ill but never `grave`, never die of it; the reducer refuses both on every path? | Yes. | step 1 (must settle) |
| Q-491 | **The hero catches an outbreak's illness** once a day spent in its settlement, by section 7's bounded chance (1–25%)? | Yes. | step 4 |
| Q-492 | **Infection**: a wound made from now on has a time and an id; twelve hours undressed, one roll (Normal 20%)? | Yes. Old wounds never fester. | step 2 |
| Q-493 | **Lasting injuries** from a lost fight (Normal 35%), a crushing blow or a fall, mending in weeks? | Yes. | step 2 (must settle) |
| Q-494 | **A `treat` act and a `medicine` check kind** (Wisdom) on self, party or anyone present; the act's minutes spent through the turn? | Yes. | step 3 |
| Q-495 | **Healers by a `heals` flag on the person**, set when people are made (healer places and words) or authored, the same rule read for people made before, recomputed when a role changes; a temple's healer an ordinary healer with a creed affiliation; a fee for the attempt; busy in an outbreak? | Yes. | step 3 |
| Q-496 | **Supplies as gear**: `bandage`, `splint`, `remedy` (of a kind or plain); the existing `healer_kit` a +2 with no charges? | Yes. | step 3 |
| Q-497 | **Outbreak records owned here**: started by a pressure or event (kind by its words), a season or a carrier; the economy's `plague` event made from it at severity's figures (severity 3 today's); the living world's age deaths stop doubling where an outbreak exists? | Yes. Health's step 4 edits `lives._plague`. | step 4 (must settle) |
| Q-498 | **Spread by carriers** (caravans, the hero), one roll per arrival, never into a settlement twice in one outbreak? | Yes. | step 5 |
| Q-499 | **Quarantine** as the curfew is: a `sickness` issue, a `quarantine` proposal, holding where the policy and an open outbreak meet; caravans, lines and the world's journeys stopped; the hero leaving on foot an offence, still carrying? | Yes. | step 5 |
| Q-500 | **The world's people sick** within a target share (severity × 50‰) and a daily cap (severity × 2), kept home, on talk and their cards? | Yes. | step 4 |
| Q-501 | **Helping is a deed** only when the treatment succeeds and changes something: `healed`, trait `merciful`? | Yes. | step 3 |
| Q-502 | **The setting** Sickness: Off, Mild, Normal, Harsh; from difficulty for a new game; Off for an upgraded campaign, and no plague event converted at the upgrade? | Yes. | step 1 |
| Q-503 | **Creatures carry illness**: a `carries` field on creature data, authored or drafted by the Forge; a hit → one `bite` roll a fight? | Yes. | step 6 |
| Q-504 | **Ability healing** by explicit `clear_status` effects only: `wounded` as a potion, an illness kind as its remedy? | Yes; anything more waits for a powers plan. | step 3 |
| Q-505 | **The whole course rolled when caught**, whether it turns grave included, and care before `grave` clearing it? | Yes. No roll after catching but death. | step 1 (must settle) |
| Q-506 | **No stacking**: a second exposure to a held kind, or within immunity, does nothing? | Yes. | step 1 |
| Q-507 | **One spreading illness at a time**, with `bite` and `infection` able to join it? | Yes; revisit if play wants more. | step 1 |
| Q-508 | **One lasting injury per actor per event**, chosen among those eligible for its cause? | Yes. | step 2 |
| Q-509 | **Roll-kind penalties** on conditions beside `attack_penalty`, and no hand tracked (a broken arm is a penalty to every attack, more with two hands)? | Yes. Hands wait for a gear plan that needs them. | step 2 |
| Q-510 | **No burns** in the first version (nothing deals fire); scars from an ended infection only? | Yes. | step 2 |
| Q-511 | **Setting states**: set in time, set late, set badly, unset; a crooked limb at Harsh only from mending unset or badly set, a later good setting curing that? | Yes. Not treating must never beat trying. | step 2 |
| Q-512 | **Outbreaks bounded**: one a kind a settlement, two kinds a settlement, twelve in the world; a death budget of severity × 6‰; word of what is known only; `wasting` left out; world tuning within section 13's bounds? | Yes. | step 4 (must settle) |
| Q-513 | **Seasonal outbreaks** on the first day of winter and of summer, by size (1–5%), winter air, summer water, none where the region already has one, one success a region picked by a seeded draw? | Yes. | step 4 |
| Q-527 | **One order of time**: an act commits before the world tick runs over its minutes (the pipeline's order today); health handles what falls due in minute order with a fixed tie order; nothing undoes a roll already made? | Yes: no exception for medicine, and turns of any length agree. | step 1 (must settle) |
| Q-528 | **The daily death chance calibrated**: `1 − (1 − p)^(1/d)` over the rolled grave days, fixed then; care that shortens the stage lowers the total; nursing halves the day's? | Yes. | step 1 |
| Q-529 | **Protected adults as minors**, among the world's people (companions excepted: their setting decides): no grave stage (cleared when the course is made, or when protection begins mid-illness), no illness death, by health's rules; the reducer refusing both for minors? | Yes. | step 1 (must settle) |
| Q-530 | **The outbreak's phases shape its cases**: a rise growing to the peak's daily cap, a seeded count within it, no cases in the wane, deaths and spread until `ends`, people's courses outliving it? | Yes. | step 4 |
| Q-531 | **Exposure once per actor, outbreak and day**, kept on the outbreak, the chance computed in six fixed steps, one ward counting? | Yes. | step 4 |
| Q-532 | **One owner for an outbreak's start**: health reads the economy's pressure match after the market day (the event from the next day), one a region at a time; a region's pressure picks one settlement; at a bound, no outbreak and no plague event? | Yes: plague is never a market event without an outbreak while Sickness is on. | step 4 |
| Q-533 | **The hero breaking quarantine carries the illness on**, by the ordinary carrier roll; the world's carriers held? | Yes. | step 5 |
| Q-534 | **An injury chance resolved once per actor and event**, success or failure; a fight's crushing blow and defeat one chance from the union of their eligible injuries? | Yes. | step 2 |
| Q-535 | **Healers' supplies a daily allowance** (4 bandages, 2 splints, 2 remedies of each kind sold there), counted in `served`; used up, refused before any fee; `dose`'s fee the remedy's price, charged once? | Yes. Not offers' stock: a healer may have no provider row. | step 3 |
| Q-536 | **Sickness Off keeps `examine` and `dress`** for today's wounds and `sick`, while turning off every new illness, injury, infection and outbreak? (Alternative: Off exactly today's game, no medicine at all.) | Yes: dressing a wound is worth having without epidemics. | step 1 |
| Q-537 | **The living world's age deaths** keep doubling under a plague event with no outbreak behind it (or with Sickness Off), and stop where an outbreak exists while Sickness is on? | Yes: one source of illness deaths. | step 4 |
| Q-538 | **Scars kept** as a permanent `scarred` condition, the look derived from it; none from an infection ended at `waiting`? | Yes. | step 2 |
| Q-539 | **40% the most any grave or death chance can be**, after the world's tuning, the setting and severity? | Yes. | step 1 |
| Q-542 | **Sickness turned Off mid-campaign** stops everything new; what is held runs out; open outbreaks keep only their market event to their end? | Yes. | step 1 |
| Q-543 | **A check won at a cost** (margins −1 to −4) is a success for every treatment, taking half its minutes again; only the failure band fails, and for `set` it is `set_badly`? | Yes: the engine's own bands. | step 3 |
| Q-552 | **Dismissing a grave companion**: `party.join.leave` (`rules/party/join.py:314-320`) checks neither stage nor place, and once dismissed a non-elder is never rolled (section 7 rolls elders only), so where `companion_deaths` is on, dismissing one at `grave` would cancel the risk. Refuse the player's `leave` for a member at `grave`, as `come_back` refuses to bring one back? An unpaid leaving (`upkeep.py:67`) is the member's own and still happens. | Yes, refuse: one line of input should not undo a death the setting asked for. | step 3 |

## 16. Build order

Health is proved on one person before a population runs it; named people use the same kits and course function.
**The outbreak layer (step 4) is not started until steps 1 to 3 pass their gates.** Each step's own proof:

| Step | Must prove |
|---|---|
| 1 | an illness's whole life stable across save and load and across any cutting of time into turns (the replay gate) |
| 2 | one injury chance per event; one infection roll per wound |
| 3 | exact fee conservation; healers' daily allowance; the section's upgrade; treatment timing by principle 8 |
| 4 | one whole outbreak, its named deaths through the living world's `PersonDied` and `after_deaths` and its market event (the joint gate, here, not deferred) |
| 5 | one-hop spread, the hero breaking quarantine included |
| 6 | the three worlds on the same kits within the bounds |

1. **Kinds and courses.** `rules/health/` with the kits, the course function, illness and immunity conditions and
   their readers (`condition_terms` gaining kind and minute), `health.day.segment` folded into the world tick, the
   hero's and companions' grave death rolls and the abed refusal, the flux adapter, the protected rule, the Sickness
   setting. No version change; tested on fixture courses. (The reducer's minors check arrives with `PersonFellSick`
   in step 4.)
2. **Injuries.** Roll-kind penalties in `condition_terms`, lasting injuries from lost fights, crushing blows and
   falls, setting states, the wound lifecycle and infection in health's segment, scars, walking slowed.
3. **Medicine.** The `medicine` check and the `healer` calling, the `treat` mechanic and intent family, supplies,
   remedies and the kit, healers' flag, allowance and fees, the `healed` deed, ability healing; the `health`
   section, the version and its upgrade (an empty section, and the supplies' definitions and stall offers); the
   reducer's moving of courses on joining and leaving (stored only, run from step 4). Temples' healers and creeds' judgements only where
   belief is built.
4. **Outbreaks in a place.** The record and its
   starts, the economy's face by severity, people falling sick and immune, deaths within budget through the living
   world's `PersonDied` and `after_deaths` (`lives._plague` edited here), the hero
   exposed and `hero_at`, healers busy, word; the joint gate.
5. **Spread and quarantine.** Caravans' arrivals and the hero's, politics' `sickness` issue and `quarantine`
   proposal, the offence, Harsh's carrier word; the joint gate with spread and quarantine.
6. **Authoring.** The bounds, the editor's page, the Forge, creatures' `carries`, the three bundles, the goldens'
   diff explained; the balance bands.

Each step updates the RPG system map (`scripts/rpg_system_map_data.py`; `rules/health/` needs a node),
`docs/rpg/current-state.md` and the roadmap's section 11 as it lands.

## 17. Out of scope

- Poison and venom as their own system (a later kit, Q-485); madness and fear; addiction.
- Surgery and amputation; burns; maiming beyond Harsh's crooked limb; prosthetics and augments (the ability tree's).
- Which hand holds what (Q-509).
- Authored illnesses with their own mechanics (`wasting`, Q-512).
- Medicine as research (finding a new cure); a hospital as a building the hero runs.
- Animals' and livestock's illness beyond the economy's output.
- Magic healing beyond Q-504 (a powers plan).

## 18. The test of success

A player can lose a fight and walk away with a broken arm that changes how they fight for three weeks, or leave it
too long and regret it. They can hear of a fever in the next town before going there, go anyway, watch the healer
turn strangers away, nurse a sick child's grandmother before it turns grave, and catch it themselves on the way
out. And they can see the sickness reach the town down the road with the next caravan, and the gates close behind
it, with no case of it the game didn't commit.

## 19. Review record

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

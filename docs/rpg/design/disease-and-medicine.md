# Disease and medicine: illness that spreads, injuries that last, and the people who treat them

Status: **ninth draft, 2026-12-21, agent-reviewed; every owner question decided, each as recommended (Q-485 to Q-513,
Q-527 to Q-539, Q-542 to Q-543, Q-552 and Q-738 to Q-750, 2026-12-21); built 2026-12-21, on `main` since 2026-12-22, all
six steps, document version 70 (68 on the branch).** What the build settled or found is in section 19. Checked against `main` at document
version 67. The owner asked for it on 2026-12-17 ("do the same for disease plus medicine"), after a review of the
systems the engine has: injury recovery and medicine were the hero's thinnest, and plague is only a market event, in
which nobody falls sick and nobody dies. What each review found is in
[disease-and-medicine-reviews.md](disease-and-medicine-reviews.md).

**The heart of it is the rule every plan keeps: code decides what happens; the model never decides.** Whether
someone catches an illness, how it runs, whether a treatment works and whether anyone dies are decided by code from
closed data and seeded rolls named by purpose. The model names a world's illnesses in the World Forge (a proposal
checked like any other) and phrases what code committed. It never diagnoses.

**What the ninth draft changes**, for a reader of the eighth: an agent's review against the code found nothing blocking,
and its seven points are settled. The two that matter in play: a wound can't escape its infection roll by healing inside
a long act (section 4), and the warning of a grave stage is the game's own fixed words, on every kind of turn (section
3). No mechanic or question is added.

The next free question number is Q-751.

## 0. Why: what the engine has today

Functions are named rather than lines, since lines move.

- **Two lingering conditions** on an actor's `conditions` list (`rules/combat/stakes.py`; written whole by
  `ConditionsChanged`): `battered` (−2 to every roll, after a lost fight, ended by a full rest) and `wounded` (−1, half
  healing, two full rests; from a blow taking more than 40% of most health, `stakes.WOUNDING_SHARE`, or from being
  downed, `rules/combat/aftermath.py`). A wound row is `{kind, attack_penalty,
  healing_share, rests_left, until, source, actor_id}`: **no time, no id, nothing dressed**, and one at a time. Its
  `attack_penalty` counts against **every** roll (`rolls.condition_terms`, Q-185). A potion that heals ends a wound.
  The stakes docstring says a wound lingers "until a potion, a healer or two nights' rest", but **no rule offers a
  healer's treatment**: a `healer` place's people trade goods.
- **After a fight** (`rules/combat/aftermath.py`): `defeat` for a fight lost (the end of a Hardcore campaign; otherwise
  the hero wakes where they last rested, battered), `come_round` for a hero or companion downed in a fight their side
  carried on without them, `taken_in` for the watch's arrest. **Companions die** of a fight only where the
  `companion_deaths` setting is on (`settings.companions_can_die`, Q-183; Hardcore locks it on), by the seeded
  `mortal_wound` roll.
- **One illness**: the timed effect `sick` (`rules/survival.py`): exactly one day, −2 Strength and Constitution, thirst
  ×1.5, half healing; caught from spoiled food (40%) or foul water (30%). Its effects reach the body through
  `effective_attribute`, `healing_share` and `elapse`'s need rates; members' needs rise in `members_lived`; none of
  these reads a condition's minute. `stakes.healing` halves a heal for `wounded` alone. An item whose words say fever,
  sickness or plague cures it (`cure:sick`, `rules/interactions/gear_uses.py`). It does not spread, worsen or kill.
- **The body wears** from going without and, at Harsh weather, from cold. **A failed climb** costs 6 health. **No fire
  damage** exists in combat. A journey never kills (Q-85, needs.md).
- **Medicine is a trade good**: the economy's `medicine` group, its stall and makers, and potions made at an
  apothecary's table. A stall can also carry offers that are not market goods: tank fuel (`markets.tank_fuel_offers`)
  and ammunition (`rules/economy/ammunition_trade.py`) are the precedents. No published bundle has a bandage, splint or
  remedy. **A `healer_kit` tool** exists in the gear kinds and does nothing yet.
- **Plague is an economy event** (`rules/economy/events.py`): 30 days on a settlement or region, output and demand at
  800‰, medicine ×2, raised where a pressure past severity 75 says plague, sickness, fever or rot. It touches no person,
  except that the living world doubles elders' yearly chance of dying of age under it (`lives._plague`,
  `rules/family/lives.py`, Q-455). `PersonDied.cause` already allows `illness`.
- **The day scheduler** (`session/turn/world_tick.py`) cuts each turn's minutes at midnights into `(start, end]`
  segments. In each: the environment and people, the law, undertakings, belief, the curfew, word, `lapse`, the causal
  ticks. At each midnight: politics' close, `DayBegan`, then `_turn_over` (beats, the arc, party upkeep, the economy,
  undertakings, brokers, family, animals' upkeep, word's day last). It runs after the act's changes are applied, so a
  journey's hero is already at its end; it is told the turn's minutes on the road (`on_road`), and so knows the minute
  the road ended (`road_until`).
- **Time away** (`run_world_tick_turn`): the world moves on by at most 12 ticks (two hours) while the player is away; no
  need rises, and it stops short of what the hero means to be at (`undertakings.played.expected_at`).
- **The world's people have lives**: undertakings, meetings, lessons, aspirations and moves, each with its own test of
  who is free (`undertakings.people.never_picked`, `social.meetings.unavailable`, `aspirations.lessons`,
  `relocate.may_leave`), and one reader of where a person is (`routines.whereabouts`). Four lists of words say who
  heals: `acquaintance.HEALS`, `aspirations/kinds.py`'s `NEEDED["healing"]`, `aspirations/trades.py`'s
  `WORDS["healing"]` and the looks' own. A town never lets go of its only healer (`kinds.essential_alone`).
- **Politics** brings one matter a sitting, the highest issue at 30 or more; the curfew is the precedent for a rule that
  holds at a place (`effective.curfew_at`, its offence in `rules/crime/curfew.py`). `closes_borders` closes only a
  region's border, for caravans.
- **Healing exists as a purpose** of abilities, with a `clear_status` effect that names no status, which nothing carries
  out: it is Story only (Q-631, rules-coverage.md). There is no `medicine` check kind and no companion calling that
  helps one. A check's margins −1 to −4 are a won "success at a cost"; only 5 or more under is a failure.
- **Children are protected**: the reducer refuses `HARMS` for minors, `person_died` and `companion_joined` among them.
- **Six seasons** by default, read by `foundation/core/seasons.season_on`; a world's calendar may leave one out.

What the player meets: a wound is two nights' sleep or a potion; illness is a bad meal for a day; a plague is a price
rise; a healer is a shop.

## 1. What the player experiences

- **Injuries that matter for a while.** A lost fight or a crushing blow can break an arm (weaker blows) or a leg
  (slower on foot), crack ribs (tiring faster) or concuss; a bad fall can break a limb. Set in time, they mend in
  weeks; set late or badly, slower, and at Harsh a limb that never mends straight leaves a mark on the hero's numbers.
- **Wounds that can fester.** A wound left undressed for half a day may turn infected: a fever that rest alone heals
  slowly, and a scar after.
- **Illness with a course.** Caught from a sick town, a bite or a festering wound, an illness waits, shows, may turn
  grave, and passes. Its course is fixed when it is caught; care shortens it and can keep it from turning grave. The
  hero feels it in their numbers and the narrator describes it in the world's words.
- **Medicine as a skill and a trade.** The hero or a healer can dress, set, nurse, dose and examine; a companion with
  the healer calling helps the hero's check. Bandages, splints and remedies are used up, and finding out which illness
  it is tells you which remedy to buy.
- **Outbreaks that move.** A sickness takes hold in a town: a few fall ill at first, then more each day, then fewer.
  Named people keep to their beds, healers are overrun, medicine climbs in price, caravans carry it down the road, a
  ruler may close the gates. The hero hears of it before going, and can help, profit, stay away, or carry it.
- **Danger in proportion.** The hero dies of illness only in Hardcore, a companion only where companions can die, both
  only after a grave stage the player was told of. None of the world's people is killed by an outbreak (section 7).

## 2. Principles

1. **Illness and injury are conditions** on the existing `conditions` list, written by `ConditionsChanged` as today,
   with a reader for each kind.
2. **Engine kits, the world's words** (as politics' kits): the rules know illness *kinds* by how they spread and run; a
   world names them ("marsh ague", "grey cough", "nanite rot") and may tune their figures within bounds, never their
   mechanics. No world's names in the rules (AL021).
3. **A course is fixed when caught** (Q-505): every stage's start and end, and whether it will turn grave, are rolled
   once from `illness|<actor>|<kind>|<minute caught>` and stored as campaign minutes. Afterwards only treatment moves
   them, by fixed rules, and only a death roll can end it early. A reload, a rest or a reading never rolls again.
4. **Readers report; they never change health.** A stage is read from the stored minutes against the clock. What must be
   written is written by health's segment and its day (section 10), folded by the world tick for the minutes the turn
   spent, whatever spent them.
5. **One outbreak record per illness kind in a settlement**, owned by this plan (`rules/health/`). The economy's
   `plague` event is made from it and politics' `quarantine` issue reads it.
6. **No death without warning.** The hero only in Hardcore, a companion only where companions can die, both only from a
   grave stage the player was told of at least twelve hours before (Q-747, section 3). **No rule of this plan kills one
   of the world's people.** A minor's course never has a grave stage, whoever holds it.
7. **Nothing tells the future.** A treatment is refused only for what the player can already see or knows. That it would
   change nothing, that an illness is hidden, or that a course will turn grave is never a reason to refuse. A hidden
   illness is found only by looking (`examine`, or the look in a healer's `dose`), and no look, result or card tells a
   later stage, or that a coming one was averted.
8. **Sickness Off adds no illness, injury or outbreak** (Q-536; section 11). **Turned Off mid-campaign** (Q-542): no
   new outbreak, case, exposure, injury, infection roll, death roll or spread from then; what is held runs out by its
   own minutes; an open outbreak keeps its economic event, and a quarantine already decreed for it, to its `ends` day
   and does nothing else.
9. **One order of time** (Q-527). An act commits before the world tick runs over its minutes, as every act does today;
   health's segment then handles what falls due in the order of the minutes. A treatment never undoes a roll already
   made, and the same acts at the same minutes give the same health however the day is cut into turns. Only the warning
   belongs to a turn's end: a death roll the player had no time to be warned of is not made (section 3).

## 3. Illness kinds and their courses

| Kind | Spread | Caught from | Wait (days) | Sick (days) | Turns grave | Grave (days) | Dies in grave, at most (where possible, section 8) | Effects while sick |
|---|---|---|---|---|---|---|---|---|
| `fever` | air | an outbreak | 2–4 | 4–8 | 10% | 2–3 | 20% | −2 Str, −2 Con, fatigue ×1.5, half healing |
| `cough` | air | an outbreak | 1–3 | 6–12 | 5% | 2–4 | 10% | −1 Con, fatigue ×1.25, −1 notice |
| `enteric` | water | an outbreak | 1–2 | 3–6 | 10% | 1–2 | 20% | −2 Con, thirst ×2, half healing |
| `rot` | contact | an outbreak | 3–6 | 8–14 | 20% | 3–5 | 25% | −2 Con, −2 Cha, no healing |
| `bite` | bite | a creature that `carries` it | 1–2 | 3–6 | 15% | 1–3 | 15% | −2 Dex, −1 to attacks |
| `infection` | a wound | a wound left undressed | 0–1 | 3–7 | 10% | 1–3 | 15% | −2 Con, no healing |

- **A course** is one row, the same on a hero's or companion's `illness` condition and on a world person's row in the
  `health` section. **The one field list**: `kind`; `caught`, `shows`, `grave`, `recovers`, `ends` (campaign minutes;
  `grave` empty when it will not turn); `death_k`; `told` (the minute the player was told of the grave stage; the hero
  and companions only); `nursed` (`{at, well}`: the last nursing's minute and whether it succeeded); `dosed_at`;
  `eased` (a treatment has succeeded on it); `known`; `outbreak` (the one it came from, if any). Its id is
  `<kind>|<caught>`.
- **Stages**: `waiting` (from `caught`; no effect, and hidden unless examined), `sick` (from `shows`), `grave` (from
  `grave`; effects doubled, bed rest only, section 8), `recovering` (from `recovers`, 2 days; effects halved), then the
  illness `ends` into **immunity** to its kind for a year of the world's calendar (Q-488). Every stage's length is drawn
  in whole days. A grave stage **replaces the end of the sick stage**: `grave = recovers − grave days`, never before
  `shows`.
- **"Turns grave"** is the chance, rolled when caught, that the course has a grave stage. **"Dies in grave"** is the
  total chance of dying across an unnursed grave stage when every one of its rolls is made, where death by illness is
  possible (Q-489). It is the most the stage can come to, since a roll the player wasn't warned of in time is left out
  (below).
- **A day of a stage** is counted from the stage's own start S: minute m falls in day `k = ⌊(m − S) / 1440⌋ + 1`. Every
  limit and roll below uses it, never the calendar's day.
- **Death rolls** fall at the end of each grave day, `grave + k × 1440` for k from 1 to the stage's length `d`, so `d`
  days give `d` rolls, each made only if the player was warned in time (next). **The rolls are due from the stored
  minutes, not from the stage the reader reports**: the last falls at `recovers` itself, when the reader already says
  `recovering`, and is made all the same, halved by a good nursing in that last day like any other. Each grave day ends
  inside exactly one segment (`(start, end]`), so nothing is rolled twice and no counter is kept. Only days ending
  while the sufferer is the hero or a companion are rolled, and none is caught up.
- **No death roll before a warning** (Q-747). The first turn to end after a grave stage of the hero's or a companion's
  has begun says so in the game's own line, wherever that companion is, and the turn's last step, after its consequences
  and whether or not it had minutes, stores the clock's minute on the course as `told`. **The line is fixed text, shown
  word for word on every kind of turn**, beside the narrator's prose where there is some and never handed over to it
  alone, and there whether that prose comes late, fails or leaves it out; `told` is only ever written together with it.
  **A grave day's roll is made only if `told` is at least 12 hours before that day ends**; one not made is never made up
  for, by another roll or by a higher chance. It holds however the stage came: in the turn, while the player was away,
  or before a companion joined, who is then warned of in the turn they join. Once told, the player knows: an act they
  choose after that may hold as many rolls as it has days.
- **A grave stage already past is told of too.** What is asked is whether `grave` has come and `told` is empty, not
  whether they are still at `grave`. Where the stage has passed, the line says that they were gravely ill and what they
  are now ("the worst of it is over; they are mending"). A course that turned grave and also ended inside one act leaves
  no row to ask, so health's segment says the same as it closes it. Either line keeps to symptom words unless the
  illness is `known`.
- **A long act stops where a grave stage begins** (Q-747) when going on would leave less than those 12 hours: at the
  first whole tick at or after `grave`, whether it is the hero's, that of a companion with them, or that of one waiting
  elsewhere who can die. **It makes no difference whether the illness was there when the act began or was caught during
  it**, as by a companion waiting in a sick town or from a wound that festers on the road. The second can't be known
  beforehand, so an act whose minutes turn out to hold such a stage is played again up to the stop, and nothing of the
  first playing is kept (section 10). The player is told, and what comes next is theirs to choose: go on, seek help, or
  change the plan. An ordinary night's sleep always ends in time, so this never breaks one.
  - **A wait or a rest** stops as it does for what the hero means to be at (`resolution._expected_within`), but rounded
    up to that tick, where the other rounds down, and with the illness's own line.
  - **A journey** the party walks, rides or drives stops on the road at the point reached, with needs on or off, under a
    mark of its own on `travel.Walked`. It is never `stopped`, which means a body going without: `_asked_first` and
    `_journey` would speak of food, or refuse the road beforehand and so foretell the illness. What is asked before
    setting out is asked of the whole journey as if no illness stopped it; a later road of several is taken as far as
    the stop; and the line said there is the illness's. Section 8's one journey is open from there. One that arrives
    within the 12 hours goes on and arrives, whatever is met there.
  - **What can't be stopped** runs on: a line's ride (it uses the same `walk`, and never asks for the stop), a fight met
    on arrival, a setback's hours, a term in the cells, and any other act long enough. The player is told at its end, of
    a stage already past too, and the rolls due before then are not made.
- **The daily death chance is calibrated** (Q-528). The total `p` is the kit's figure with the world's tuning and the
  setting's multiplier applied, held to 40% (Q-539). The daily chance is `1 − (1 − p)^(1/d)`, stored on the course when
  it is caught as `death_k`, in ten-thousandths, rounded, at least 1; rolled as `deterministic_roll(seed, 1, 10000) ≤
  death_k`. A successful nursing within grave day k halves that day's (rounded down, at least 1).
- **`p` is what the full schedule comes to.** A roll left out for want of a warning lowers the stage's real chance, and
  the rolls that remain are not raised for it: that would make the last day the dangerous one. A 3-day stage at 20%
  rolls 7.2% a day, and comes to 13.8% with one roll left out and 7.2% with two. An act that can be stopped ends or
  stops in time for every roll, so rolls are left out only by what can't be (a setback's hours included) and for a
  companion who joins already at `grave`. Section 12 reports both figures.
- **Care shortens by one rule.** "N days shorter" moves `recovers` up to N days earlier, and `ends` by exactly as
  much, so it stays 2 days after `recovers`. It never moves `grave`, so care never brings a grave stage sooner; it
  never ends the stage before the day of it under way does (`S + k × 1440`); and it never leaves a grave stage still
  to come shorter than one day. So the last grave day's roll is always made, and every stage stays a whole number of
  days.
- **Care keeps it from turning grave**: an illness nursed successfully, or dosed with its own remedy, at `sick` loses a
  grave stage still to come (its days stay sick days), and is then shortened from `recovers`. A fixed rule, no new roll.
- **Minors** (Q-490, Q-529): health clears the grave stage before committing a minor's course, and the reducer refuses
  one that has it. Nobody becomes a minor mid-illness. Protected adults need no such rule, since no illness kills any of
  the world's people.
- **One at a time** (Q-506, Q-507): a second exposure to a kind already held, or within its immunity, does nothing; an
  actor holds at most one illness that spreads (air, water, contact) at a time, and one `bite` and one `infection` may
  join it.
- **Hidden, showing, known.** At `waiting` an illness is hidden. From `sick` the player sees the stage and the world's
  symptom words. Its name, and so which remedy it needs, is told once it is `known`: by a successful `examine`, or by
  the look in a healer's `dose` (section 6). The card never shows a later stage or minute, or whether it will turn
  grave.
- **Doubled at `grave`**: an attribute or roll penalty doubles; a rate doubles its excess (×1.5 → ×2); half healing
  becomes none. **Halved at `recovering`**: penalties round toward zero (−1 is gone, −2 is −1), ×1.5 is ×1.25, no
  healing becomes half, half healing becomes whole.
- **Where effects are read** (the whole list; each calls one health reader): attributes in `effective_attribute`;
  healing over rest and time in `healing_share`, in `rest._full_rest` for each member, and in party upkeep's restoring
  of a waiting member; need and fatigue rates in `elapse` and `members_lived`, each cutting its span at the stage
  boundaries inside it; roll penalties in `condition_terms`. These readers gain the minute or span they read at.
  **An illness never stops a potion.** No illness changes a stored maximum. **Companions** feel roll penalties, healing,
  needs, fatigue, waiting and death; they keep no attributes, so attribute effects pass them by.
- **What a companion has goes with them** (from step 3, Q-744): on `companion_left` the reducer moves their illness and
  immunity, wound, lasting injuries, `mended_crooked` and `scarred` rows from their `conditions` to the `health`
  section; on `companion_joined` it moves back whatever is there. It moves rows as they are, but for `told`, which
  leaving drops, and decides nothing. Today a companion who joins is a fresh row in full health, so without this,
  dismissing them and asking again would mend a broken arm in two turns. `battered` goes, as today. The move is in the
  `CompanionLeft` branch, not in the shared `_leave_party`, so a companion who dies takes their rows with them. Both
  changes gain `health` in `CHANGE_WRITES`.
- **A kept illness runs on** (Q-748). A course and an immunity go by their own minutes in the `health` section, by the
  rules for any of the world's people: they show, turn grave, pass and lapse whether or not the hero is there to see. A
  stage is read from the stored minutes, so nothing has to move it on each day; only its end is written, when health's
  segment turns it into immunity. No death roll is made while they are away. Joining again moves the same row back, at
  whatever stage its minutes have reached; it is only ever in one of the two places, so it is neither doubled nor lost.
  One who comes back at `grave` is warned of afresh, one who comes back past it is told of as above, and one whose
  illness has ended comes back well, and immune.
- **Kept injuries mend and do nothing else.** While away they have no effect, slow no party and change no routine. The
  day's step takes one rest off a kept wound at each midnight, standing for an ordinary night's sleep, taken even on
  days they travel (an approximation: nobody plays their nights), and closes an injury past its `mends`, crooked where
  section 4 says so, by the same function that closes a companion's. An infection that ends leaves its scar there too.
  A wound's infection roll is not made while they are away; if the wound is still open and unchecked when they rejoin,
  it is made in the first segment after. This is only for people who have travelled with the hero: nobody else in the
  world keeps injuries.
- **A world's `illnesses` block** (section 13) gives each kind its `name`, `description` and `symptoms` words, and
  optional tuned figures. A world with none uses plain words ("a fever", "a wasting cough", "a gut sickness"). `enteric`
  is never called a flux by default, since `flux` below is the one-day upset.
- **The machinery is general**: a later plan can add poison or venom as kits on the same rule (Q-485).

**`flux` is today's `sick`** (Q-487): the one-day timed effect stays exactly as it is. It is not a course and never an
outbreak (`enteric` is the water outbreak). One adapter in `rules/health/` reads it for the rest of this plan:

| Act on `flux` | Result |
|---|---|
| `examine` | names it in the world's words, as an illness of a day |
| `dose` with a plain remedy or a `cure:sick` item | ends it, as `cure:sick` does today |
| `nurse` | refused: "it will pass by itself" |
| immunity | none |

## 4. Injuries

New `conditions` kinds, beside `battered` and `wounded`:

| Injury | From | Effect | Mends: set in time / late, badly or never |
|---|---|---|---|
| `broken_arm` | a lost fight; a crushing blow; a fall | −2 to attacks; a two-handed weapon a further −2 | 21 / 35 days |
| `broken_leg` | a lost fight; a fall | on foot ×1.5 time; −2 to `sneak` and `climb` | 28 / 42 days |
| `cracked_ribs` | a lost fight; a crushing blow | fatigue ×1.25; −1 to attacks | 14 / 21 days |
| `concussion` | a lost fight; a crushing blow | −2 to `notice` and `recall_lore` | 7 days; 3 with a full rest begun before the first midnight after it |

- **A penalty to one kind of roll is new** (Q-509). An injury row carries `penalties` keyed by roll kind (`attack`, or a
  check kind); `rolls.condition_terms` gains the roll's kind, reads `attack_penalty` for every roll as now, and
  `penalties` for the matching kind only.
- **No hand is tracked** (Q-509). The further −2 with a two-handed weapon depends on what is held, so combat's attack
  terms add it, where they read the body's terms. Nothing is unequipped. Companions keep no `main_hand`, so for them
  only the −2.
- **A broken leg slows walking only**: the party walks at the pace of its slowest walking member who is with the hero.
  Applied where walking's pace is read (`pace_on`, `rules/assignment.py`), so the search, the cards and the journey
  agree. A ride, a cart or a line keeps its pace, which is a reason to hire one.
- **When, and which** (Q-508, Q-534): at most **one lasting injury per actor per event**, each event's chance **resolved
  once, success or failure**:
  - **A fight**, resolved at its end for each actor who was beaten in it or took a crushing blow (one taking more than
    half their most health that also wounded). Beaten means the hero in a fight lost (`defeat`; in Hardcore the campaign
    has ended), and the hero or a companion downed in any fight, lost ones included (`come_round`), though after a lost
    one a companion comes round battered with no wound: **the hero down in a fight the party won is treated as a
    companion is**. An arrest (`taken_in`) is not a defeat. One roll
    `injury|<actor>|<fight>` (Mild 15%, Normal 35%, Harsh 50%); on success one injury by `injury_kind|<actor>|<fight>`
    from what the causes allow (a crushing blow: arm, ribs, concussion; beaten: those and leg), less those the actor
    holds. A companion who dies of the `mortal_wound` roll takes none. The fight still writes one whole-list
    `ConditionsChanged` per actor: health's rule returns rows for the fight to append before that write.
  - **A fall**: a failed `climb` (the `failure` band), from arm and leg, at the same chance. The event is the check's
    own roll key, so another try is another fall.
- **No burn** in the first version (Q-510): nothing in combat deals fire.
- **Setting** (Q-511). An arm, a leg or ribs is `unset` when taken. A successful `set` within 24 hours makes it `set`
  (the shorter mending, counted from when it was taken); later, `set_late` (the longer). A `set` in the failure band
  makes it `set_badly` (the longer); a later success, however soon, makes that `set_late`, and a later failure leaves
  it as it was. **Both `set` and `set_late` are final**: another attempt is refused (section 5), so none can undo a
  good setting. Only `unset` and `set_badly` can be set, and no attempt moves the day the limb was taken, which both
  mendings count from. At Harsh only, a limb that **mends while `unset` or `set_badly`** leaves `mended_crooked`,
  naming the limb and never ended: an arm −1 to attacks; a leg −1 to `sneak` and `climb`; ribs nothing. So not treating
  is never better than trying.
- **Stacking**: different conditions coexist; the same kind never stacks.
- **A concussion** mends with time. A full rest begun before the first midnight after it calls health's function,
  which moves `mends` from 7 days to 3; the rest's own `ConditionsChanged` carries it.
- **Scars** (Q-510, Q-538): an `infection` that reached `sick` leaves one when it ends: a permanent `scarred` condition
  (one row, a count to 9, its last three sources). Where the hero's look accessory is `none` it shows `scar`; otherwise
  the card says it. A set fracture leaves no mark.

**Wounds gain a lifecycle** (Q-492). A wound taken from now on also carries `id` (`<source>|<fight>|<actor>`), `since`
(the minute), `dressed` (false) and `infection_checked` (false). Twelve hours after `since`, health's segment makes its
one infection roll, `wound_infection|<actor>|<wound>` (Mild 10%, Normal 20%, Harsh 30%), unless it was dressed or had
ended by then, and marks it checked either way. On success the actor catches an `infection`. A wound stored before this
plan has no `since` and never festers. **A wound can't heal past its roll inside one act.** The act commits before the
segments run, so a long road's camps, or two sleeps close together, can take its last rest before health has reached its
twelfth hour. So a rest that ends a wound neither dressed nor checked leaves the row with `closed`, the minute that rest
ends. Every reader takes a closed wound for none, and a new one may be taken beside it. The segment that reaches
`closed` makes the roll where it was due before then, and removes the row either way (under Off, without a roll), so it
never outlasts its turn. The wound ends by its rests or a potion as today, the infection by its own course. A companion
told to wait rests where they are: health's segment takes one rest off their wound at each midnight, for the night's
sleep nobody plays (today nothing does, so it never heals while they wait). Dressing stops the roll only if it commits
first (principle 9), and does nothing to an infection already caught.

## 5. Medicine: the `treat` act

A new mechanic, `treat` (`PipelineMechanic`, with rows in `MECHANIC_OWNERS` and `CHANGE_WRITES`), and a new intent
family:

| Treatment | For | Check (DC) | Minutes | Uses | Success |
|---|---|---|---|---|---|
| `dress` | a wound | medicine 10 | 15 | 1 bandage | `dressed`: it cannot fester, and heals at full share instead of half. The −1 and its rests stay |
| `set` | a broken arm, leg or ribs | medicine 13 | 30 | 1 splint | `set` or `set_late` (section 4); in the failure band, `set_badly`, which may be tried again. A limb already `set` or `set_late`: refused |
| `nurse` | an illness at `sick` or `grave` | medicine 12 (14 at grave) | 60 | — | 1 day shorter; at `sick`, a coming grave stage cleared; at `grave`, that day's death chance halved |
| `dose` | an illness | none | 5 | 1 remedy | its own remedy: 2 days shorter, a coming grave stage cleared; known and still `waiting`: the illness ended. A plain remedy: 1 day shorter |
| `examine` | anyone present | medicine 10 | 10 | — | names each illness held now (a `waiting` one included, `known` from then) and each injury. Failed: nothing new is named |

- **Won and failed** (Q-543): a check won at a cost (margins −1 to −4) succeeds and takes half its minutes again; only
  the `failure` band fails.
- **Once a day of the illness** (Q-740): each illness takes one nursing and one dose in each day of a stage (section 3's
  `k`), counted by the attempt. The next day, or the next stage, allows another.
- **Which illness**: one the player names is the target, and no other is treated in its place; where it can't be
  treated, the refusal is about that one. A name that is none of the illnesses they know of is a guess at one that shows
  and isn't `known`: care goes to that one, and the result doesn't say whether the guess was right. With no such
  illness, the answer is the one given to health. With none named, it is the gravest showing that can take the
  treatment, the earliest caught among equals. A hidden illness is never chosen by the hero's or a companion's own care,
  and never hinted at. A healer looks first, and so can answer a guess (section 6).
- **Which limb**: one act sets one, the one the player names, else the earliest taken that can still be set. A named
  one already set is refused, and no other is set in its place.
- **What a result says**: how the care went, and what can be seen to have changed (a stage, an end). It never says
  that a coming grave stage was cleared, or that a success had nothing left to shorten: a success that changes nothing
  visible reads the same whatever it did.
- **Remedies**, in the hero's or a companion's own hands (Q-740):

  | The sufferer | Its own remedy | A plain remedy | Another kind's remedy |
  |---|---|---|---|
  | healthy, or holds only a hidden illness | refused, the same words for both | the same | the same |
  | `waiting`, `known` | ends it; **no immunity** (it never ran) | refused, kept: "it hasn't come out yet" | refused, kept: the illness is known |
  | `sick` or `grave`, not `known` | works | works | **used up**: that day's dose, changes nothing, and says only "no noticeable difference" |
  | `sick` or `grave`, `known` | works | works | refused, kept |

  So guessing costs a remedy and examining first saves one.
- **What is refused** in the hero's or a companion's own care, before any roll or supply (a healer's `dose` has its own
  rules, section 6): nothing to treat (a hidden illness gets the same answer as health); an illness already
  `recovering` ("it is passing"); one already nursed or dosed in this day of it; a limb already `set` or `set_late`
  ("it is set; it needs only time"), or a wound already dressed; no supply. Never because the treatment would shorten
  nothing (principle 7). A healer refuses a set limb and a dressed wound too, before any fee.
- **A new check kind `medicine`** (Wisdom), in `CHECK_KINDS` and `rules/checks.py`, so a world's skills may list it; a
  new companion calling `healer` helps it. The **`healer_kit`** gives +2 while carried, with no charges.
- **On whom**: the hero, a companion, or anyone present. The world's people keep no wounds or injuries, so for them only
  an illness can be treated, except a former companion, whose kept wound or injury can be too (section 3).
- **A deed** (Q-501): the first successful nursing or dose of an illness of someone outside the party, `healed` (word's
  deed kinds, trait `merciful`), judged by people's leanings and by creeds. Once per illness, when `eased` first turns
  true; never also `helped`. `examine` is never a deed.
- **Not in a fight** (Q-742): `treat` joins `_NOT_IN_A_FIGHT`, and `use_item` refuses a bandage, splint or remedy there.
  Potions are as today. So no treatment needs a price in action points. **In the cells** the hero may treat themselves,
  by their own hands only: `treat` joins `_IN_THE_CELLS`. That comes to `examine` and `nurse`, since everything they
  carry, supplies and kit, is in the evidence chest; the rest are refused for want of a supply.
- **Time is the act's minutes**: the treatment commits first, then health's segment runs over them (principle 9).
- **Supplies are gear** (Q-496): new used-up kinds `bandage`, `splint` and `remedy`; a remedy's use names its illness
  kind (`remedy:<kind>`) or none (a plain one). They are **not trade goods**: as `medicine`-group goods they would split
  the group's demand and be used up as crafting inputs. As tank fuel and ammunition are:
  - their definitions are added in `markets.founded`, beside `carrier_definitions`;
  - each medicine stall gets offers of them in `market_providers`, with their own stock and daily restock (bandages 6
    and 3, splints 3 and 1, each remedy 3 and 1), priced from the `medicine` group's base (a bandage 250‰, a splint
    500‰, a remedy 1000‰);
  - step 3's upgrade adds both to a campaign founded before, replacing by `offer_key`, since older upgrades call the
    current `founded` and would otherwise add them twice.

  Crafting at the apothecary's table can make a known remedy definition from `medicine` and `materials`. The
  `healer_kit`'s words lose "bandages" to the new kind. In `gear_uses.derive` a `remedy` is decided before the cure
  words. **One owner**: using a supply through `use_item` hands it to health's rule; `use_item` keeps only `cure:sick`.
- **"Medicine" means three things, kept apart**: the check kind, the economy's group, and the remedies made from it. The
  rules call no item plain "medicine".

## 6. Healers

- **One reader answers who is a healer** (Q-495): `healers.is_healer` in `rules/health/`, built in step 1, since an
  abed hero's one move asks it. In this order: an authored `heals` true or false on a bundle's person; else a role
  (`occupation.role_of`) that matches the healer words; else work at a `healer` place; else someone `able` in
  `healing` who works at it (npc-lives.md). **Nothing is stored for people play makes**, so a change of job, a lesson
  learned or an old campaign needs no recomputing.
- **One list of healer words**, everything today's copies hold (healer, physician, doctor, surgeon, medic, herbalist,
  apothecary, midwife, leech, ripperdoc) and nurse, replaces the copies in `acquaintance`, `aspirations/kinds` and
  `aspirations/trades`; `essential_alone` asks the same reader. Words are matched by their beginnings, but for `medic`
  and `nurse`, whole words (one or more of them) or `medical`: a medicine seller or a nursery's keeper is no healer. The
  crafting table's keepers stay their own list: that is a different job.
- **One capability covers all five treatments.** A temple's healer is an ordinary healer, with the same fees, who may
  name the creed as their affiliation (belief-and-culture.md).
- **Asking a healer** (the `treat` act naming them), checked in this order: they heal, are here, and are not off work
  (`off_work`, section 7, from step 4: the settlement's only healer still treats while `sick`, and stops at `grave`);
  the target and treatment are valid; the supply is left; they are free (busy, below). Then in one turn the fee is
  paid, the supply used, the roll made (d20 + 6, +2 with the kit every healer carries) and the result committed.
- **A healer's `dose` includes looking** (Q-535, Q-740): they examine, then dose. The look cannot fail (at least 9
  against 10, a success at a cost), and makes every illness it finds `known`. **One is treated** (Q-749):
  - **The one the player names, and never another in its place.** Where it is `known` and plainly can't take a remedy
    now (`recovering`, or already dosed in this day of it), the healer says so and refuses before any fee. Where it
    isn't `known`, they look. If the sufferer has it, showing or hidden, that is the one treated; if not, or if it can't
    take a remedy now, the healer says so, names what the look found, and gives nothing. The player may then ask again.
  - **With none named**, the gravest showing, else, among the hidden, the earliest caught. One that can't take a remedy
    now is passed over for the next that shows, then for a hidden one, as they would look in anyone. A symptom, or
    "whatever this is", names none.

  The look takes 10 minutes, or 15 at a cost, and the dose 5: **15 or 20 minutes**, or the look's alone when nothing is
  given. It is one act, with one fee, committed whole:

  | The healer finds | What they do | The fee |
  |---|---|---|
  | an illness that shows, its remedy at hand | name it and give its remedy | the remedy's price |
  | a `waiting` illness, its remedy at hand | name it, say it hasn't come out yet, and give its remedy: the illness ends, with no immunity | the remedy's price |
  | an illness whose remedy has run out | name it; nothing is given and no dose is counted | `examine`'s |
  | the player named one, and it isn't there or can't take a remedy now | say so, and name whatever was found; nothing is given | `examine`'s |
  | none named, and no illness, or none that can take a remedy now | say so, in the same words whichever illnesses were passed over | `examine`'s |

  An illness already `known` whose remedy has run out, or was never sold here, is refused before any fee, naming the
  nearest towns whose stalls sell it, and no card offers it (the Hollowmere playthrough); one not yet known is not
  refused, since the refusal would name it. Both prices are shown before the player asks, and every remedy costs the same, so neither gives
  anything away. The healer never says whether it would have turned grave.
- **The fee is for the attempt** (Q-535), paid to the healer's household by exact conservation: a day's wage of the
  settlement for `dress` or `examine`, three for `set` or `nurse`, and for `dose` the remedy's price, the look
  included, or `examine`'s fee when no remedy is given. Refused treatments cost nothing.
- **Supplies are a daily allowance** (Q-535): 4 bandages, 2 splints and 2 remedies of each kind the settlement's
  medicine stall offers, counted in the `health` section's `served` and dropped the next day. The bandages and splints
  are the healer's own wherever they are; where no stall in the settlement sells medicine there are no remedies, which
  reads as run out. Not a stall's stock: a healer with nothing to sell has no provider row.
- **Busy in an outbreak** (step 4): a healer in a settlement with an outbreak gives a stranger one treatment a day at
  double the fee, unless their regard for the hero is warm or they share a creed.
- **Turned away, or nothing to give** (step 4, Q-750). Two different things can leave the hero without care, and the
  healer's `served` row notes which, with the minute and who was there, the last of each that day:
  - `busy`: they refused because they had no time for another. This alone is turning someone away.
  - `out`: what was needed had run out, whether they said so at once or after a look that found the illness. The hero
    was seen, and nobody was sent away.

  A look that finds nothing to treat leaves no note. Which illness or treatment it was is never noted. Of who was there,
  **the healer, the hero and the sufferer always come first**, then others by id, up to eight in all. A refusal commits
  the note as its one change beside the turn's count; a look commits it with its result. Chatter reads it (section 9);
  nothing else does.

## 7. Outbreaks

**One record per outbreak** in the `health` section: `id`, kind, settlement, severity (1–5); its days `begins`, `peak`,
`wanes`, `ends`, rolled at its start from `outbreak|<settlement>|<kind>|<day>` (rise 5–10 days, peak 5–10, wane 10–20);
its **basis** (the settlement's **townspeople** at its start, fixed then but for one recount, below); its cases so far;
`ill` (how many townspeople were ill of it when the day began); its source and the settlements it reached; `exposed`
(party member → the last day rolled); `last_day`.

**Townspeople** are the settlement's living residents (`undertakings.people.residents`) **less everyone in the party**
(`party.members.all_members`): those with the hero and those told to wait, there or anywhere else. Someone who lives
outside any settlement counts toward the nearest, as that list has it. The engine's list counts a companion at their old
home wherever they are, and `routines.with_hero` leaves out one who waits, so neither will do by itself. Every count and
draw of this section means townspeople by "residents": the basis and its recount, the target, the cases, `ill`, and who
is the only one to do a job.

| Phase | Days | New cases | Exposure and spread | Economy's event |
|---|---|---|---|---|
| rise | `begins` to `peak` | more each day | yes | running |
| peak | `peak` to `wanes` | the most | yes | running |
| wane | `wanes` to `ends` | none | yes, while anyone is ill | running |
| ended | from `ends` | none | none | ended |

People still ill at `ends` run out their own courses. The record is kept 60 days more, without `exposed`.

**Bounds** (Q-512): one active outbreak per (kind, settlement), two kinds at once in a settlement, twelve in the world,
four settlements reached from one record. A start that would break a bound does not happen. Starts are taken each day in
a fixed order: pressures, then seasons, then carriers; within each, by settlement id.

### How it begins (Q-497)

- **A pressure** (Q-532). Health's daily step reads the economy's own match (`events.fitting`) and makes the economy's
  own roll (`pressure|plague|<region>|<day>`, the same chance), and the economy no longer raises `plague` itself while
  Sickness is on. A success opens an outbreak at severity 3 in one settlement of the region, drawn by
  `outbreak_region|<region>|<kind>|<day>` among those without one of the kind. A region already holding an active
  outbreak of the kind makes no roll, as a second regional plague is refused today. Where no outbreak can start, no
  plague event is raised either. When `economy_day` closes several days at once, each is rolled with its own key
  (`pressures_through`).
- **The game master's event**: `fold_event` hands a `plague` to health, which places a regional one as above. It begins
  the day after, as the economy's would, carries `source: game_master`, and counts toward the game master's one event a
  week.
- **By season** (Q-513): on the first day of winter and of summer (`season_on`; a season the calendar leaves out makes
  no roll), each settlement without an outbreak, in a region without one, rolls `outbreak_season|<settlement>|<day>`:

  | hamlet | village | town, district | city |
  |---|---|---|---|
  | 2% | 4% | 6% | 10% |

  Halved at Mild, ×1.5 at Harsh. Where a region has more than one success, one is drawn
  (`outbreak_season_pick|<region>|<day>`). Winter gives `fever` or `cough`
  (`outbreak_season_kind|<settlement>|<day>`), summer `enteric`; severity 1–3
  (`outbreak_season_severity|<settlement>|<day>`). A region of one city, three towns and six villages has about a 41%
  chance at each of the two.
- **A carrier** (below), at the source's severity less one, never below 1. It begins at the next day's step.

**The kind, from a pressure's or event's words**, by the beginnings of words as the economy matches them, first match
wins: `rot` (rot, wasting), `enteric` (flux, water; "well" and "wells" only as whole words), `cough` (cough), else
`fever`.

### The economy's face

The outbreak makes the economy's `plague` event at its settlement, from the day after it begins to its `ends` day.
Severity 3 is today's plague exactly:

| Severity | Output | Demand | Medicine demand |
|---|---|---|---|
| 1 | 950‰ | 950‰ | 1250‰ |
| 2 | 900‰ | 900‰ | 1500‰ |
| 3 | 800‰ | 800‰ | 2000‰ |
| 4 | 750‰ | 750‰ | 2250‰ |
| 5 | 700‰ | 700‰ | 2500‰ |

The medicine figure multiplies the all-goods one, as today, within `MOST_K`. Economy events gain a per-row figure
override that only this uses. The economy owns its event row and makes, sizes and ends it from the outbreak records on
its market day, so the two cannot disagree. Where a regional plague from before Sickness was turned on still covers the
settlement, the outbreak makes no event of its own; and after Off, the economy raises no regional pressure plague where
an outbreak's event still runs (the two would multiply).

### The world's people fall sick (Q-500, Q-530)

- **How many**: the target is `basis × severity × 50‰`, rounded down, at least 1: 5% of residents at severity 1, 25% at
  severity 5.
- **When**: each case has its own day, drawn once by `outbreak_case_day|<outbreak>|<i>` across the rise and peak. Case
  1 falls on the first day. The others are weighted: day t of a rise of R days (from 0) counts `(t + 1) / (R + 1)`, a
  peak day 1. A day's new cases are those due by then less those already made. One that finds nobody eligible stays
  due through the rest of the rise and the peak, and **expires when `wanes` comes**: no case is ever caught on a day
  in the wane, and the target is the most an outbreak reaches, not a promise. So an outbreak climbs to its peak, and
  in a town its last case falls around day 12 to 14.
- **Who**: the eligible, ranked by `outbreak_case|<outbreak>|<person>`. Eligible: one of the townspeople, so nobody in
  the party, not ill with a spreading kind, not immune, not held, hiding or moved by the story, and not in an
  undertaking (`choose.busy`), so nothing under way breaks off. Minors and people the story needs may fall sick.
- **A companion is never a case**, waiting in the sick town or not, even where it is their home. They catch it by
  exposure only (below), by where they are, and their illness is on their own `conditions`, never in the `health`
  section. One person therefore never has both ways in at once. Someone who joins the party stops being one of the
  townspeople from then, an illness they have going with them (section 3), and a case already made stands; one who
  leaves it is one again from the next day's step.
- **A course** is `caught` at 00:00 of its day, so a new case is always `waiting` for at least a day. `PersonFellSick`
  makes it; at its end `PersonRecovered` turns it into an immunity row, so no one is a case twice within a year.
- **A settlement peopled mid-outbreak.** A town's people are made on first arrival and join eight a turn
  (`population.SLICE`), beside any its author wrote. A turn can't know beforehand that they will come, so until then
  the outbreak runs on who is there. Once the first slice is in and until the last is (`population.complete`), it makes
  no new case and no exposure roll. Where a day has passed since its last slice (whose minute `PopulationFolded`'s
  record keeps from this step on; the step's upgrade gives the clock's minute to a record without one) and it still
  isn't complete, as when a town is made anew between slices, it counts as complete. In health's first segment after
  that, **the basis is counted again, once**, and the target with it: cases already made stand, and each added one is
  caught on its own drawn day, past ones included; courses already over become immunity. An outbreak that has ended is
  left alone. So a hero walking into a sick town finds it sick a few turns later, when its people are there.

**Nobody is killed by it** (Q-489, Q-537). The third draft's budget would have come to about 0.06 named deaths in a
city's outbreak at severity 3: an order, a roll, a budget and a gate for something almost no player would see. In this
version the living world's doubled deaths of age under a plague event stand as they are, and now fall where an outbreak
is. They keep `cause="age"`, even when the elder was ill: the roll that killed them was age's. What is told of the death
may say they had been ill, never that the illness killed them. `PersonDied`'s `illness` stays unused until a version in
which outbreaks kill, which would be its own plan and its own decision.

### The sick keep to their beds (Q-741)

**Three readers**, each asked its own question (Q-746), all of the day as it began:

- `laid_up(person, day)`, a reader of health: `sick` or `grave`.
- `off_work(person, day)`, a reader of work, beside it in `rules/health/`: laid up, unless they are **essential** and
  only `sick`. Essential is being the only one of the settlement's townspeople to heal, mend, officiate, or keep a
  food, lodging or medicine counter. The first three are `kinds.essential_alone`'s, asked here without the party, since
  a healer who left with the hero heals nobody at home; this reader adds the counters.
- `unwell(person, day)`: `waiting` too. Asked in one place only: who may begin something.

| Asked by | Reader | What it changes |
|---|---|---|
| `routines.whereabouts` | `off_work` | ill in bed, at their home where that is a place of the world, else at the place the world bases them (`location_id`: their workplace, or the settlement's first place for one who works at home), since a made person's home is no place and would put them nowhere; for one who has moved town (`homes.moved_to`; their `location_id` stays the old one), at their work in the new one, else its first place. Below cells, hiding and the story's moves, above undertaking steps, services, lessons, meetings and jobs. Falling ill or getting up turns their day, so someone in the scene doesn't stay. They can be visited, talked to and treated there |
| `unavailable`, lessons, arranged matches | `laid_up` | no meeting, lesson or match that day; a lesson already arranged only misses its day |
| `may_leave` | `laid_up` | does not move away |
| their work | `off_work` | not done; a counter is closed as when its keeper is held |
| `healers` | `off_work` | gives no care |

**Nobody `unwell` begins an undertaking or is asked into one**, whatever its kind (courting, learning a trade, moving
and ventures are kinds of it). Otherwise someone chosen on the day before their illness shows would fall sick in the
middle. Someone whose illness is still `waiting` does everything else as usual (work, routine, that day's meeting, a
lesson already arranged), and nothing in play says why they began nothing. The test is made where an undertaking picks
its people (`choose` and the kinds that recruit), not inside `never_picked`, which also decides who may hold an
aspiration: a week's fever must not end one. Since nobody in an undertaking is made a case, an illness breaks one off
only when it comes from elsewhere, and then the engine's own rules for a missed step hold.

**So the essential work on.** A town's only healer, cook, innkeeper or medicine seller keeps their hours while `sick`,
is at home outside them, meets nobody, and stops at `grave`: one illness never leaves a small town with nothing to eat
and nobody to ask. Where two share a job neither is essential, so each stops when laid up; with both ill at once the
town goes without until one is up, and for a healer that is what section 8's one journey is for. The sick are on
ambient talk's `worry` topic and their own card, and a neighbour's `call` can be on someone ill (social-life.md).

### The hero and companions catch it (Q-491, Q-531)

By being there. Once a day per member and outbreak, `exposure|<outbreak>|<actor>|<day>`, kept in `exposed`:

1. immune, already ill with a spreading kind, nobody ill, or a basis of 0: no roll;
2. `contagion[kind] × ill ÷ basis`, in thousandths: `fever` 200, `cough` 220, `enteric` 200, `rot` 120;
3. × (10 − Constitution modifier) ÷ 10, that factor held between 0.5 and 1.4 (a companion's modifier is 0);
4. halved by a **ward** (worn gear with `wards:<kind>`: a mask, a charm); one counts however many are worn;
5. held between 1 and 100 (0.1% to 10%) and rolled as `deterministic_roll(seed, 1, 1000) ≤ chance`.

Severity is not in the formula: it already decides how many are ill. `ill` counts townspeople who are `waiting`, `sick`
or `grave` as the day begins, so never the party. A course so caught is `caught` at 00:00 of that day. Two outbreaks on
one day are taken in id order. Remedies cure; wards protect; a remedy taken never protects.

**What that comes to**, simulated over 4,000 outbreaks a row, Constitution modifier 0, the hero there for the whole of
it (mean and highest daily chance in brackets):

| Residents, severity | Residents who fall ill | Fever | Cough | Enteric | Rot |
|---|---|---|---|---|---|
| 5, any | 1 (20%) | 30% (4.0, 4.0) | 39% | 22% | 32% |
| 10, 3 | 1 (10%) | 16% (2.0) | 22% | 11% | 17% |
| 30, 1 | 1 (3%) | 5% | 7% | 3% | 7% |
| 30, 3 | 4 (13%) | 22% (1.1, 2.6) | 27% (1.4, 2.9) | 15% (0.9, 2.6) | 22% (0.9, 1.6) |
| 30, 5 | 7 (23%) | 36% (1.8, 4.6) | 42% (2.2, 5.1) | 24% (1.5, 4.6) | 34% (1.5, 2.8) |
| 80, 3 | 12 (15%) | 23% | 31% | 16% | 23% |
| 80, 5 | 20 (25%) | 35% (1.8, 5.0) | 45% (2.2, 5.5) | 26% (1.4, 4.7) | 38% (1.5, 3.0) |
| 120, 3 | 18 (15%) | 24% | 28% | 16% | 24% |

So staying for all of it is about one to two times a resident's risk. Five days from the peak's start in a town of 30 at
severity 3 is 7%, 8%, 4% and 5%. Constitution +3 brings the whole stay there to 15%, 19%, 10% and 14%; −2 to 26%, 31%,
18% and 24%.

**Where each member is, and when**: for the hero, the settlement their place belongs to, or none. On a turn with
minutes on the road they are at no settlement until `road_until`; passing through a town is not a stay. A companion is
where the hero is, or, told to wait, where they wait. Day d's exposure of a member is made in the first segment that
has minutes in day d with that member at the settlement. Minute 00:00 of day d belongs to the day before, as in the
tick.

### Spread (Q-498)

One hop a carrier, at the destination only, when a check passes:

- **The economy's caravans**: each arrival at its destination (not a homecoming) from a settlement whose outbreak was
  open when it left, read once (`caravans_through`), at severity × 5%.
- **The hero** arriving at a settlement by a journey (`segment start < road_until ≤ segment end`) while `waiting`,
  `sick` or `grave` with a spreading kind: 10%. A journey stopped partway arrives nowhere, and being moved by the law
  is not an arrival.

The caravan's roll is `outbreak_spread|<outbreak>|<caravan>|<settlement>|<day>`. The hero's is
`outbreak_spread|<course>|<settlement>`, without the day, so going in and out does not roll again. Neither rolls for a
settlement this outbreak has reached, one with an active outbreak of the kind, or past four settlements. The new record
names its source and takes its reached list. A course from no outbreak carries nothing.

### Quarantine (Q-499)

- **The issue**: politics' `ISSUES` gain `sickness`, its signal the worst open outbreak's severity × 20 among the
  polity's law places (severity 2 and up can be a matter; severity 1 never).
- **The proposal**: `quarantine` (law authority), set at each settlement of its ground as every proposal is.
  `effective.quarantine_at(place)` is the policy **and** an open outbreak there, so a decree stops by itself when the
  outbreak ends. With Sickness turned Off mid-campaign, one already decreed holds on until its outbreak's `ends`; the
  signal is 0 from then, so no new one is raised.
- **What it closes, both ways**: no caravan, line, or journey or move of the world's people leaves or enters. A
  caravan bound there waits as on a closed route, then turns back (`WAIT_DAYS`). One coming home there has no such
  rule today, a returning caravan reading no route, and gains one: its arrival moves on a day at a time until the
  gates open. A line neither departs nor calls. Someone away stays where they are, and a step of an undertaking that
  would cross is a missed step. Word still passes.
- **The hero** (Q-533) may walk or ride in by their own means without offence, and is told first that leaving will be
  one. Leaving on foot or by their own mount or cart is an offence, made as the curfew's is, and they carry what they
  carry by the ordinary roll. The one journey of an abed hero, or with a grave companion (section 8), is no offence.

Politics owns the issue, the proposal and `quarantine_at`; health only gives the signal.

### Word (Q-512)

What is known travels as word. Word gains an `outbreak` kind at weight 3, told from the settlement when it begins ("a
fever in Millbrook"). At Harsh, when the hero's arrival started an outbreak and they were visibly ill, word gains a
`brought_sickness` deed ("the stranger brought it").

## 8. The hero and companions, gravely ill

- **Abed.** Every stage but `grave` is effects and time. At `grave` the player is told plainly, and until it turns the
  hero is refused, out of a fight, what moves or exerts them: travel, exploring, attacking, work, crafting, stealing,
  climbing, helping at the wayside, and abilities that would open a fight. Eating, drinking, using an item, talk, rest
  and waiting stay open, and so does care: **a `treat` for the hero, whoever gives it**, their own hands or a healer's,
  with every treatment and at the healer's ordinary terms (section 6); and asking a healer to treat a companion who is
  there. Only the hero's own hands on somebody else are refused. The refusal sits in `resolve_turn` beside
  `cells.held`, which cards, typed lines and abilities all pass, and in map travel beside its own `held` check. A fight
  that comes to the hero anyway is fought at the grave effects.
- **There is always a way to help** (Q-739):
  - **in a settlement**, one move stays open: to a healer's place, where the healer may treat them, or to where the
    hero sleeps. Where nobody there can treat them (no healer, or, from step 4, every one off work), one journey stays
    open too, as in the wild, to the nearest settlement the hero knows to have a healer, else the nearest;
  - **in the wild**, one journey stays open: to the nearest settlement they can reach, the way out of a site included,
    at half pace (or at their slower walking pace, if that is slower still), whether carried, mounted, in a cart or
    alone; if none can be reached, journeys are not refused, at that pace;
  - **water** can be filled, boiled and searched for (`provision`); gathering and foraging for food cannot. A journey
    still never kills (Q-85).
- **The hero's death**: in Hardcore only, `illness_death|<actor>|<course>|<k>` at the end of each grave day the player
  was warned of in time (section 3). It ends the campaign as a Hardcore defeat does (`CampaignEnded`, reason
  `illness`); health does nothing more in that turn. Elsewhere a grave illness never kills.
- **Companions**: the same roll **where companions can die** (`companion_deaths`, Q-183), through `CompanionDied`.
  - **In a settlement** a companion at `grave` waits there: the turn's last step (section 10) writes `CompanionOrdered`
    `stay` in the turn the stage begins, on arrival, or (from step 3) on joining already at `grave`; if a fight is on,
    in the turn that ends it.
  - **They can be taken to help there.** The hero's own move to a healer's place, or to where the party sleeps, may
    take them along: they go on waiting, with a new `waiting_at` (a `CompanionOrdered` beside the move), so no room in
    the party is needed. Healers treat only who is present, so without this a companion taken ill in the street could
    never be treated. Where nobody there can treat them, the one journey above may take them. A hero who isn't abed is
    offered both that journey, with them, and any ordinary one, which leaves them waiting.
  - **In the wild** they travel with the hero, and while they do the only journey open is that same one, at its pace.
    They are left behind only if the player orders them to wait, and the card says they are gravely ill first.
  - **The journey itself brings them.** Setting out on it returns a companion at `grave` who waits where the hero is (a
    `CompanionReturned` beside the journey, its limit raised for them), so a full party leaves nobody behind. Asked any
    other way (`orders.come_back`), they refuse while `grave`. On arrival they wait again, and so does one who has
    recovered on the road if the party would be over its limit.
  - **Nothing the player does lets one go** (Q-552): `party.join.leave` refuses, and so does asking a partner to keep
    the home (`family.acts.keep_home`), which dismisses them today. Leaving of their own accord (unpaid, their bond,
    their story) stays as it is. **An unpaid one is not held**: upkeep's warning, a day before they go, says they are
    gravely ill too, as does their card. Gone, their illness runs on, with no death roll (section 3); taken on again,
    they come back as ill as they then are.
- **The world's people**: a grave stage is worse effects and a warning, never a death (section 7).
- **Contagion is never a harm** in `HARMS`'s sense and never an attack.
- **Ability healing** (Q-504) by explicit effects, never by the purpose label. `clear_status` gains a `status`,
  checked by the tree's checker: `wounded` ends a wound as a potion does; an illness kind acts as a dose of that
  kind's remedy, its daily limit and refusals included. `held_abilities.uses` then counts it as carried out, and it
  leaves the Story-only list; one that names no status stays there (amending Q-631's row in rules-coverage.md).

## 9. What the narrator, the dialogue and the game master are told

- **The narrator**: the party's conditions as the world's symptom words and stage ("feverish, worse"), named only once
  `known`; never a course's future. A treatment's committed result; an outbreak as the place's mood. A claim of an
  illness, cure or death the turn did not commit is refused by the claim check (Q-14).
- **Dialogue**: a sick person speaks as sick; a healer's diagnosis is the `examine` reading, never the model's.
- **Chatter** (npc-chatter.md) is told today never to speak of sickness, and its check on lines (`chatter_lines._event`)
  refuses the phrases it knows ("fell ill", "down with the fever") unless their words were given. It has no subject, and
  lets "Mara's ill" through. From step 4 (Q-745):
  - **A talk is given at most one real sickness**, and **whose** it is, the first of: a speaker's own; one of their
    household, kin or ties laid up; the settlement's healer laid up; the outbreak itself, once word has told of it
    there. Only what anyone there could see: an illness at `sick` or `grave`, in the world's symptom words, by name
    only where it is `known` or word has named it. One at `waiting` is never handed over, and a talk with a child or a
    youth in it is given none (their talk has everyday topics only).
  - **A healer who couldn't help** (Q-750) is given only from a note that was committed (section 6), on that day, to a
    talk with the healer or someone who was there in it: `busy` as "the healer sent the stranger away today", `out` as
    "the healer hadn't what the stranger needed", never which illness or remedy. An outbreak, a high price or an empty
    shelf is never taken to mean either. It is work, not a sickness: it lets no line say that anyone is ill.
  - **The check learns plain words**: being ill, sick, poorly or in bed with something, and being cured or over it.
    **Words of a cure are always refused**, a sickness given or not, since no cure is ever given. Idioms ("sick of it",
    "worried sick") pass, as others do now.
  - **The check learns whose.** With no sickness given, any such line is refused. With one given, a line that also names
    anyone else is refused, the listener addressed by name aside; one that names nobody passes only as said of the one
    given (next); one that says "I" or "you" passes only if the sickness is that person's. A named illness still needs
    its words given, as now. A pronoun can't be checked, so a line that says "he" of somebody else can slip through; the
    model gate counts those.
  - **The check learns how many.** A line that names nobody passes only where its words fit one person's sickness. Words
    for many ("sick people everywhere", "they're falling ill all over town") need the outbreak itself to be what was
    given. That fact says only that a sickness is in the town, so a line that counts the sick or says how it is going
    ("everyone's coughing", "half the town", "more every day") is refused even then.
  - A name not given and a death are refused as now. The prompt changes, so it gets a new version and chatter's model
    gate runs again.
- **The game master**: the outbreaks in its area and their severity, as data. It may raise one only through the event
  owners, which health turns into an outbreak by section 7's rules.

## 10. State, owners and changes

- **The owner is `rules/health/`** (a new package; an RPG system map node): `kits.py` (kits and bounds), `course.py`
  (rolling, reading and shortening a course, the flux adapter), `injuries.py`, `treat.py` (the mechanic), `healers.py`,
  `outbreaks.py`, `day.py` (`segment` and `daily`).
- **Conditions**: new kinds `illness` (section 3's field list), the injuries (with `taken`, `set_state`, `mends`,
  `penalties`), `mended_crooked` (limb), `scarred` (count, last sources) and `immune` (kind, until); the `wounded` row's
  new fields. The hero's `sick` timed effect stays as it is.
- **The `health` section** (named in `foundation/state/sections.py` and `access.py`, AL020):

  | Holds | Bound |
  |---|---|
  | open outbreaks | twelve |
  | ended outbreaks, without `exposed` | 60 days after their end |
  | the world's people's illnesses, former companions' among them | three a person (one spreading kind, a bite, an infection); the dead's are removed |
  | the world's people's immunity, former companions' among it | the named people; removed when it lapses |
  | former companions' kept wounds, injuries and marks | people who have travelled with the hero; a wound or injury until it ends, the marks while they live |
  | `caravans_through`, `pressures_through` (a day each) | one each |
  | `served` (healer → day, counts, and the day's last `busy` and `out` notes, each with who was there) | the healers who treated the hero, or couldn't, today |

  The hero's and companions' illnesses live only on their own `conditions`; quarantines are politics'. **Of a former
  companion it keeps three kinds of row**, each moved as it is on leaving and on joining (section 3):

  | Kept | Its fields | While they are away |
  |---|---|---|
  | illness and immunity | the whole course (section 3's list, less `told`), or the kind and until when | runs on by its own minutes; no death roll |
  | a wound | rests left, `since`, `dressed`, `infection_checked` | one rest less at each midnight; its infection roll waits until they rejoin |
  | injuries and marks | an injury's `taken`, `set_state` and `mends`; crooked limbs; scars | an injury ends at its `mends`; marks stay |
- **Changes** (`foundation/state/changes.py`): `OutbreakBegan`, `OutbreakSpread` (a settlement added to the source's
  reached list), `OutbreakExposed`, `OutbreakEnded`, `PersonFellSick`, `PersonRecovered` (any illness in the section
  over, a former companion's too: its immunity, and for a former companion's infection its scar), `PersonCourseChanged`
  (after a treatment, any illness in the section, a former companion's too, or a former companion's kept wound or
  injury), `TreatmentGiven` (the deed and the fee), `HealthNoted` (a healer's `served`, its `busy` and `out` notes among
  it; the one change a refusal may carry), `OutbreakPeopled` (the basis counted again and the cases added, once),
  `PopulationFolded`'s record gaining its last slice's minute (section 7), and `HealthDayKept`, one a daily step: each
  outbreak's `last_day`, cases and `ill`; the cursors; kept wounds and injuries a day further on (a kept illness needs
  no daily step: section 3); and what is pruned (rows of the dead, lapsed immunity, old records, yesterday's `served`).
  An outbreak does nothing on a day at or before its `last_day`, so a day processed twice changes nothing.
- **The reducer refuses** a `PersonFellSick` or `PersonCourseChanged` that gives a minor a grave stage. `person_died`
  and `companion_joined` are refused for minors already.
- **Where it runs.** `health.day.segment` in each segment after word's segment and `lapse`, before the causal ticks;
  `health.day.daily` in `_turn_over`, last, after `word_daily`: pressures and seasons, new cases, `ill`, the caravans'
  spread, ends. The next market day makes or ends the plague events.
- **In the order of the minutes** (Q-527): the segment handles what falls due at its minute, and at one minute in this
  order: stage boundaries and immunity, wound infection rolls, a waiting companion's night of rest and the end of a
  closed wound, death rolls, arrival, exposure (in outbreak id order). `told` is no part of a segment:
  `health.day.tell`, the turn's last step, writes it, and gives its line, with minutes or without, for a stage begun or
  already past, and orders a companion at `grave` in a settlement to wait (section 8). In `run_planned_turn` it comes
  after `turn_consequences` and before the turn's lines are gathered, outside the test for a turn in which something was
  done, so one refused or asked back tells too; `run_world_tick_turn`, a path of its own, calls it as well. Its line is
  kept apart in the turn's result: on a narrated turn the gathered lines reach only the model. Several things due for
  one actor at one minute are one `ConditionsChanged`. Every roll's key names its purpose, its subject and where needed
  its day, never the segment.
- **What stops an act** (Q-747). One way, for an illness there from the start and for one caught on the way:
  1. The act is resolved and its minutes are lived as now. Health's segments report, in the tick's receipt, the first
     minute at which the hero or a companion section 3 stops for turned `grave`.
  2. Where that minute is within a wait, a rest or a journey that can be stopped, and more than 12 hours before **that
     act's own end** (the arrival, or the end of the wait or rest, before any fight met there or setback),
     `run_planned_turn` drops everything it has worked out, has the act resolved again from the turn's start with a stop
     at the first whole tick at or after that minute, and lives that instead.

  The world tick can't shorten the act itself: by the time it runs, the act's changes are applied, the hero's new place
  among them. **Who resolves it again**: `run_planned_turn` is handed a finished resolution and doesn't know what made
  it, so a caller whose act can be stopped also hands it `resolve(stop_at)`, which does all that caller did to make the
  first, the law's part included. Those are a wait, a rest and a journey, typed, from a card or from the world map
  (`_map_travel_turn`, a path of its own). Without it a turn is never played again. The mark on `Walked` is carried
  through `resolve_travel` to `resolution.journey`, where, as for `stopped`, nothing is met on the road and nobody
  arrives. Playing it again needs nothing undone, since nothing is saved before the turn's commit; what the load folded
  in is held for the second playing (`take_folded` hands it over once); and no model is asked. Every roll's key names
  its purpose and its subject, so the second playing meets the same illness at the same minute. A turn without such a
  stage is played once, and none is played more than twice: if the second did meet another, no roll would be made
  without its warning all the same. The questions before setting out are put to the whole journey. A wait takes the
  earlier of this stop and what the hero means to be at (`played.expected_at`).
- **Time away stops short of the party's next roll** (Q-743). Away, the clock moves by at most two hours with nobody
  playing. As it already stops short of what the hero means to be at, it stops at the last whole tick before the next
  roll of the hero's or a companion's own, which `health.day.next_roll_at` answers: a wound's infection, an exposure, or
  a death. Only rolls that can happen count: a death roll only for one who can die of illness and was told in time
  (section 3), an infection roll only for a wound undressed and unchecked, an exposure only where step 5 of section 7's
  list would be reached, for each member by where they themselves are. So nobody comes back to a dead hero, and nothing
  stored needs pausing. Courses, injuries and the world's people run on. Ticks the player asked for (`/spatial-ticks`)
  are their own choice and have no such limit, as they have none today for what the hero means to be at; a grave stage
  is told of at their end like any other.
- **Both cursors** start, when absent, at the day being closed, and advance under Off too, so turning Sickness on
  catches nothing up.
- **Document version** (Q-502): step 3 changes the stored shape (the `health` section, first needed for `served`), with
  its upgrade: the next free version after `main`'s 67, fixed when built. It adds an empty section, the supplies'
  definitions and the stalls' offers. Step 4 fills the section. **No plague event is converted.** Steps 1 and 2 add
  condition kinds and a setting read with a default, which are no reshape.

## 11. Settings

**Sickness**, in the world settings; a new game takes it from its difficulty in `settings.preset`'s `new_game` branch,
as weather does. A campaign made before it reads `Off` until the player changes it (Q-502). In a Hardcore campaign it
can only be made harder, as its other dangers can.

| | Off | Mild (story) | Normal | Harsh (harsh) |
|---|---|---|---|---|
| Turns grave, dies in grave | — | ×0.5 | ×1 | ×1.5, held to 40% |
| Injury chance | — | 15% | 35% | 50% |
| Wound infection | — | 10% | 20% | 30% |
| Seasonal outbreaks | — | ×0.5 | ×1 | ×1.5 |
| Crooked limbs; the hero found out as a carrier | — | no | no | yes |

**Off** (Q-536) turns off the new simulation, not the medicine for what today's game has:

| Under Off | |
|---|---|
| `sick` from bad food and water | as today |
| every other illness; outbreaks touching people; lasting injuries; infection | none |
| a plain remedy, or a `cure:sick` item | still cures `sick`; both are still sold |
| `examine` | offered: names today's wound and `sick` |
| `dress` a wound | offered, the one deliberate change from today: healing at full share |
| `set`, `nurse`, a kind's own remedy | nothing to treat, unless Off came mid-campaign: then what is still held can be treated |
| quarantine | none raised; one decreed before Off came holds until its outbreak's `ends` |
| plague | the market event and the living world's doubling, as today |

## 12. Balance bands

Run in the balance simulation (RQ-5.3) at Normal, with the reasonable player gaining a rule: dress a wound when a
bandage is carried, visit a healer when sick or with a broken limb. Shares are of **campaign days**, over **200 seeded
runs**, read as the mean with its spread. Outbreak rows are reported by severity, healers apart from the hero.

| Measure | First 30 days | First 180 days |
|---|---|---|
| Days the hero is ill (any stage) | ≤ 8% | ≤ 8% |
| Days with a lasting injury | ≤ 15% | ≤ 12% |
| Illnesses that turn grave | ≤ 12 in 100 | ≤ 12 in 100 |
| Hardcore illness deaths | — | ≤ 25 in 1,000 illnesses |
| Deaths in an unnursed grave stage where they are possible, by its length; Hardcore apart | — | with every roll made, the kit's total; as played, with rolls left out for want of a warning, never above it. Both are reported, with the share of rolls left out |
| The hero's treatments that succeed, a cost counted as won (`dress` and `examine` to 95%) | 50–90% | 50–90% |
| Healers' treatments that succeed | ≥ 95% | ≥ 95% |
| A remedy in stock at a medicine stall during an outbreak | ≥ 1 on 80% of days | |
| Outbreaks a region a year begun by a season | — | 0–2 |
| Outbreaks a region a year begun by a pressure | — | one of a kind at a time; under a plague pressure held past 75, about one every 20 days after the last ends |
| An outbreak's people ever ill | its target share, never over | |
| Cases that fall before the peak (4 or more cases) | 30–55% (simulated: 36–50%) | |
| The hero's chance over a whole outbreak, unwarded, Constitution modifier 0, against a resident's | 1 to 2.2 times | |
| Settlements one outbreak reaches | ≤ 4 (enforced) | |
| Counters for food, lodging and medicine open in an outbreak town, unless the only keeper is `grave` or all of several are laid up | all kinds, every day | |
| The hero's level | today's band unchanged | |

## 13. Authoring and the World Forge

- **Bundles**: an `illnesses` block, a person's `heals`, and creatures' `carries`, checked at import. A creature that
  carries `bite` gives each actor it hits **one** roll a fight, `bite|<actor>|<fight>`, at 25%, caught at the fight's
  end (Q-503).
- **Bounds** on a world's tuning (Q-512, Q-539): each day range between half and one and a half of the kit's, in whole
  days, a grave stage and an outbreak kind's wait at least 1 day; turns-grave and death chances between half and double;
  no final chance over 40%. Effects, spread, contagion, wards and outbreak chances are not tunable.
- **`wasting` is out** (Q-512): an authored illness with its own effects is a later plan.
- **The editor**: an Illnesses page beside the bestiary. **The World Forge**: the ordinary-life stage drafts the world's
  illnesses on the kits, and the bestiary stage marks which creatures carry one; a model gate for both.
- **The shipped worlds**, by Claude for the owner's review: illness names and symptoms, the healers marked, and **one
  sickness pressure each**, below the threshold at the start. None of Aurelia's or Market Road's pressures, and none
  found in Vesper-9's, names a sickness today, so there only a season or the game master could begin an outbreak.

## 14. Gates

**Every step**: architecture lint (AL013, AL018 to AL021) at 0; `MECHANIC_OWNERS`, `CHANGE_WRITES` and `TICK_OWNERS`;
the RPG system map; the rules-coverage rows it changes; the published-world golden, its diff explained.

- **Step 1, courses.** A course the same across loads and rests; grave replacing sick days; `d` grave days, each warned
  of in time, giving `d` rolls and a total of `p` within rounding, after the 40% hold, and a lower total with rolls left
  out, none made up and no chance raised; the last roll made at `recovers`, where the reader says `recovering`, and
  halved by a nursing in that last day; a one-day grave stage rolled once; care clearing grave, never bringing it
  sooner, never ending the day under way; a nursing at the very minute of a roll counting for the next; immunity and no
  stacking; effects through the listed readers only, none on a companion's attributes, needs cut at a stage boundary;
  potions healing through `rot`; the flux table; Hardcore-only hero deaths and `companion_deaths`; the abed refusals
  from cards, typed lines, abilities and map travel, and the move, journey and water that stay open; a settlement
  without a healer leaving the journey open; `is_healer` by each of its four rules and in an old campaign, with
  `essential_alone`, errands and lessons agreeing with it; a grave companion taken to a healer's place, and brought by
  the one journey with a full party, never left behind unasked, refusing to come back otherwise, and waiting again on
  arrival; `ends` two days after `recovers` however care shortened it; a long journey, and a wait of over a day, begun
  while `sick` and stopped where `grave` begins, the warning given and no death roll made before it, for the hero, a
  companion with them and one waiting far off; a journey of several roads stopping on a later one, nothing said of it
  before setting out, and the same with needs off; the wait ending at or after the stage's start, never before it; the
  act played twice only for such a stop, nothing of the first playing kept and what the load folded in there once; the
  warning stored in a turn without minutes, refused or asked back, and on time away; its words on the screen of a
  narrated journey, with the narrator's prose leaving them out and with none at all; the same stop on a journey typed,
  from a card and from the world map; one arriving 11 hours after `grave` into a lost fight arriving all the same; a
  night's sleep and a journey arriving within the 12 hours not stopped; a line's ride, a setback and a cell term run
  through with no roll the player wasn't told of 12 hours before; a grave stage begun and past inside one of them told
  of at its end, with the stage now reached, and a course that ended in it told of too, their rolls never made; an act
  chosen after the warning rolled in full; time away stopping short of a death roll, not for one who cannot die, and not
  in ticks the player asked for; a ripperdoc a healer and a medicine seller none; Sickness Off, and turned Off
  mid-campaign. Nothing in play causes an illness yet, so these use fixture courses.
- **Step 2, injuries.** One injury roll a fight whatever the order of blow and defeat, a failed roll counted; the hero
  down in a won fight treated as a companion; none after an arrest; the setting states, `set` and `set_late` final, a
  failed second try at `set_badly` changing nothing and a good one making it `set_late`, the mending counted from the
  same day throughout; crooked limbs at Harsh only; roll-kind penalties; the two-handed −2 from attack terms only; the
  party at its slowest walker's pace, rides not slowed; one infection roll a wound, none for an old one; a wound whose
  last rest falls in a road's camp, or in a second sleep, after its twelfth hour rolled all the same, one healed before
  it not, nothing left of either after the turn, and no effect read from a closed one; the same road in one turn and in
  two giving the same; a wound that festers in the middle of a long journey, its infection grave at once, stopping that
  journey there; a companion downed in a lost fight counted as beaten; a waiting companion's wound healing by the
  midnight; scars; a rest begun before the first midnight, ending after it, shortening a concussion; one conditions
  write per actor per fight, and per minute; time away stopping short of an infection roll.
- **Step 3, medicine.** Every cell of the remedy table, and a hidden illness answered word for word as health by the
  hero's own care; every row of the healer's table, its fee and `served` count with it, and an unknown illness whose
  remedy is out never refused for it; no refusal or result that depends on `grave` or on a shortening of nothing; one
  nursing and one dose a day of the illness; a limb already set, and a wound already dressed, refused before any roll,
  supply or fee, by the hero's own care and by a healer, and with two broken limbs the one still to be set chosen; a
  gravely ill hero moving to a healer's place and given every treatment there, treating themselves, and asking the
  healer to treat a companion, only their own hands on another refused; nothing in a fight; `healed` once an illness;
  fees conserved and charged on the attempt; fee, supply and result in one turn; a healer refusing with a supply out
  before any fee; one with nothing to sell treating all the same; in the cells the hero examining and nursing
  themselves, everything else refused for want of supplies, and nobody else treated or treating; a healer where no stall
  sells medicine dressing and setting, with no remedy to give; a healer's dose 15 minutes, 20 at a cost, the look's
  alone when nothing is given, one fee either way; of several hidden illnesses the one named, else the earliest caught;
  a named illness that is `recovering` or already dosed refused with no fee and nothing else treated; one named that
  isn't there answered with what was found, for `examine`'s fee, nothing given; a wrong guess in the hero's own care
  neither refused nor remarked on; one that shows and can take a remedy chosen before a hidden one; a healer passing
  over a `recovering` or already dosed illness and finding a hidden one, the fee and words the same when there is none;
  supplies at every medicine stall, once after every upgrade, the group's demand unmoved; `clear_status` carried out
  with a status and Story only without; a companion leaving at `waiting`, at `sick` and at `recovering`, their course
  running on while away, the right stage on return and one row throughout; one dismissed with a `waiting` fever who
  shows it, mends and gains their immunity while away, and rejoins exactly as the course's minutes say; one rejoining
  past a grave stage told of; no death roll while away; one joining already at `grave` warned of in that turn and rolled
  only for days ending 12 hours or more after it; a companion dismissed and asked back at once with every wound, injury
  and mark they left with, and after weeks away with what time has mended, crooked at Harsh if unset; an open wound's
  infection roll made exactly once however often they leave and rejoin; a former companion treated where they are; a
  dead companion leaving no rows; a companion joining already at `grave` waiting; a grave companion not dismissed, nor
  sent to keep the home (Q-552); an unpaid one warned of as gravely ill, gone, unrolled while away and as ill as their
  minutes say when taken on again.
- **Step 4, outbreaks.** Kinds from words by precedence; uniqueness, bounds and the order of starts; the pressure roll
  unchanged, skipped while the region holds one, and made for each day of a catch-up; the game master's outbreak
  placed, and counted in its week; no plague event without an outbreak; the season pick unbiased by order, a left-out
  season silent; cases on their drawn days, never past the target; one with nobody eligible waiting through the peak
  and gone at `wanes`, no case ever caught on a day in the wane; a town peopled mid-outbreak making no case and no
  exposure roll between its first slice and its last, one never completed counted a day later, then its basis counted
  once, earlier cases standing and past ones given, with and without authored people there before, in the wane too; a
  day processed twice changing nothing; each hook in section 7's table asking the reader it names there; a made person
  laid up found where the world bases them, one who moved in their new town, and one in the scene taking to their bed;
  a town's one healer, one cook, one innkeeper and one medicine seller, all `sick`, all still serving and the healer
  still treating, each stopping at `grave` with the journey to help open; then, with two healers, the sick one stopping
  while the healthy one treats, and nobody treating while both are laid up, since neither is essential; a companion
  left waiting in an outbreak town, falling ill there and turning grave during the hero's long journey elsewhere, that
  journey stopping where the stage begins; nobody at `waiting` beginning or asked into an undertaking, their work,
  meeting and lesson going on, their aspiration kept, and nothing shown; nobody taken out of an undertaking; one
  exposure per actor, outbreak and day across reloads and any cutting of turns; none on the road or in a town passed
  through; the simulated table within 3 points; time away stopping short of an exposure; no minor with a grave stage, a
  forged one refused; an elder who dies while ill dying with `cause="age"`, on the living world's roll unchanged, and
  no death from an outbreak; one exposure for a companion waiting in a sick town with the hero elsewhere, and the same
  where that town is their home: while in the party never a case, never in the basis or `ill`, their illness on their
  own `conditions` and nowhere else; one who joins or leaves in the middle of an outbreak with one illness row
  throughout; a town's one healer left at home essential while a companion who heals is away with the hero; chatter
  passing a given sickness of the person it was given for or of nobody named, passing words for many only where the
  outbreak was given, and refusing a count or a trend always, one put on somebody else by name, an "I" or "you" it
  isn't true of, a plain "she's ill" when none was given, a cure whether or not a sickness was given, a `waiting` one,
  a name not given, and any in a minor's talk; a healer too busy and a healer out of the remedy noted apart, the second
  charging `examine`'s fee where they looked and never told as sending anyone away, and no note where no illness was
  found; the healer, the hero and the sufferer among those noted in a room of twenty; either given only that day, to
  those who were there, and never from an outbreak or an empty shelf alone.
- **Step 5, spread and quarantine.** One roll per arrival; a homecoming, a journey stopped partway and the law's moves
  not arrivals; going in and out not rolling again; four settlements at most; `quarantine_at` only where policy and
  outbreak meet; caravans, lines and the world's people held on both sides, a caravan coming home arriving once the
  gates open with its load and purse whole; the hero entering without offence and warned, leaving an offence, the abed
  journey not; Sickness turned Off under a quarantine leaving it until its outbreak's `ends`, and none raised after.
- **Step 6, authoring.** Tuning refused outside its bounds; one `bite` roll per actor a fight; the balance bands.
- **The health replay** (Q-527), from step 4: a fixed scenario as one turn of 24 hours and as many turns making the same
  24, the same acts at the same minutes, across a wound's twelfth hour, a stage boundary other than the start of a grave
  stage, the end of a grave day told of before the 24 hours begin, and an exposure: identical health records. The body's
  needs are not part of it: its step runs before the world tick and is not cutting-invariant today.
- **The same with a grave stage beginning inside it** (Q-747), from step 1 and lasting to the stage's end. The wait
  stopped at the boundary and gone on with, the same hours in many turns, and a journey stopped there and gone on with:
  the same course and stages, one warning, at most 12 hours after `grave`, and the same rolls with the same results;
  only the minute in `told` may differ. A line's ride running past the boundary: the same course and stages, one warning
  at its end, and every roll it does make the same as the others', with those due less than 12 hours after its warning
  left out.
- **The joint gate**, step 4: one outbreak's whole life on a fixture city. It begins, climbs and wanes; named people
  take to their beds and get up again; a healer treats one for the hero's fee; the plague event runs at its severity;
  it ends on its day and trade returns. Then the same days with Sickness Off. Step 5 repeats it with a caravan
  carrying it on and a government closing the gates.
- **Upgrade**: an old campaign with a wounded hero, an active `sick`, a running plague event, companions with conditions
  and a named population keeps the behaviour of all five.
- **Playthroughs**: an arm set in time by a healer, and one left to mend crooked at Harsh; a wound dressed, and one that
  festers; a fever caught in an outbreak, examined, dosed and passed; a Hardcore illness turning grave on a long
  journey, the journey stopped, the hero warned and brought to a healer.
- **One companion from end to end**, the last gate of step 3 and played before any work on outbreaks. They fall ill (a
  fixture course, as only a wound's infection comes about in play by then), show it, and are dismissed with a broken arm
  already set; they turn grave while away, rejoin and are warned of; the hero takes them to a healer, who treats them;
  they recover and keep their immunity. Dismissed and asked back once more, they have the same injury, further mended by
  just the days gone by, and the same immunity. One campaign, saved and loaded again between its parts.
- **Model gates** (Haiku low): the `treat` intents (on self, a companion, a stranger; "I feel sick of this town" is
  talk); the narrator with an illness and an injury (no invented diagnosis, no name before `known`, no future); chatter
  in an outbreak town, with a speaker ill, with one of their kin ill, and with one ill person and no outbreak told of
  (no "sick people everywhere"); the Forge's illnesses.

## 15. The owner's decisions

**All decided by the owner on 2026-12-21, each as recommended** ("go with recommended for all decisions"); an
alternative named in a row was not taken. "Changed" marks a recommendation the fourth draft changed, "fifth draft" one
the fifth did, "seventh draft" and "eighth draft" one those did. The ones marked **settle first** shape everything after
them.

| Q | Question | Decided | Needed before |
|---|---|---|---|
| Q-485 | **One plan** for illness, injuries, medicine and outbreaks; poison and madness left out? | Yes. | step 1, **settle first** |
| Q-486 | **Illness kinds as engine kits** by spread and course, named by each world? | Yes. | step 1, **settle first** |
| Q-487 | **Today's `sick`** stays as it is, read as `flux`, a day long, never an outbreak? | Yes: no churn. | step 1 |
| Q-488 | **A year's immunity** after an illness has run? | Yes. | step 1 |
| Q-489 | **Who can die of illness** (changed): the hero only in Hardcore, a companion where `companion_deaths` is on, both from a warned grave stage, and **none of the world's people** in this version? (Alternative: a death budget at a figure high enough to be seen, say 2 in 100 residents at severity 5.) | Yes. The third draft's budget gave about 0.06 deaths an outbreak. | step 1, **settle first** |
| Q-490 | **Minors** may be ill but never `grave` and never die of it, refused by the reducer? | Yes. | step 1, **settle first** |
| Q-491 | **The hero's risk** (changed): once a day in the settlement, by how many are ill there, at most 10%; a whole outbreak's stay about one to two times a resident's risk? | Yes. | step 4 |
| Q-492 | **Infection**: twelve hours undressed, one roll (Normal 20%)? | Yes. Old wounds never fester. | step 2 |
| Q-493 | **Lasting injuries** from a lost fight (Normal 35%), a crushing blow or a fall, mending in weeks? | Yes. | step 2, **settle first** |
| Q-494 | **A `treat` act and a `medicine` check** (Wisdom), on self, party or anyone present? | Yes. | step 3 |
| Q-495 | **Who is a healer** (changed): one reader (authored, else role, place or ability), nothing stored, replacing today's copies of the word list? | Yes. | step 1 |
| Q-496 | **Supplies as gear**: `bandage`, `splint`, `remedy`; the `healer_kit` +2 with no charges? | Yes. | step 3 |
| Q-497 | **Outbreak records owned here** (changed): begun by a pressure, the game master, a season or a carrier, the economy's `plague` event made from them? | Yes. | step 4, **settle first** |
| Q-498 | **Spread by carriers** (caravans, the hero), one roll per arrival, never into a settlement twice? | Yes. | step 5 |
| Q-499 | **Quarantine** as the curfew is: an issue, a proposal, holding where policy and outbreak meet, closed both ways to the world's traffic (fifth draft)? | Yes. | step 5 |
| Q-500 | **The world's people sick** (changed) to a target share (severity × 5%), each case on its own drawn day, no daily cap, nobody in the party among them (eighth draft)? | Yes. | step 4 |
| Q-501 | **Helping is a deed** (changed): `healed`, on the first successful treatment, once an illness? | Yes. | step 3 |
| Q-502 | **The setting**: from difficulty for a new game; Off for an upgraded campaign; no plague event converted? | Yes. | step 1 |
| Q-503 | **Creatures carry illness**: one `bite` roll a fight? | Yes. | step 6 |
| Q-504 | **Ability healing** (changed) by a `clear_status` that names its status, which then leaves the Story-only list? | Yes. | step 3 |
| Q-505 | **The whole course rolled when caught**, whether it turns grave included, care before `grave` clearing it? | Yes. | step 1, **settle first** |
| Q-506 | **No stacking**: a second exposure to a held or immune kind does nothing? | Yes. | step 1 |
| Q-507 | **One spreading illness at a time**, `bite` and `infection` able to join it? | Yes. | step 1 |
| Q-508 | **One lasting injury per actor per event**? | Yes. | step 2 |
| Q-509 | **Penalties to one kind of roll**, and no hand tracked? | Yes. | step 2 |
| Q-510 | **No burns**; scars from an ended infection only? | Yes. | step 2 |
| Q-511 | **Setting states**, a good setting final (eighth draft), a crooked limb at Harsh only? | Yes. Not treating must never beat trying. | step 2 |
| Q-512 | **Outbreaks bounded** (changed: no death budget): one a kind and two kinds a settlement, twelve in the world, four settlements from one; `wasting` left out; tuning within section 13's bounds? | Yes. | step 4, **settle first** |
| Q-513 | **Seasonal outbreaks** (changed) on the first day of winter and summer, 2% to 10% by size, one a region? | Yes. The third draft's 1% to 5% left most campaigns without one. | step 4 |
| Q-527 | **One order of time**: an act commits before the tick; what falls due is handled in minute order? | Yes. | step 1, **settle first** |
| Q-528 | **The daily death chance calibrated** (changed: days counted from the stage's own start) so an unnursed stage with every roll made totals the kit's figure, the most it can come to, a roll left out for want of a warning not made up for (seventh draft)? | Yes. | step 1 |
| Q-529 | **The grave stage cleared for minors only** (changed: protected adults no longer need it)? | Yes. | step 1 |
| Q-530 | **The outbreak's phases** (changed): cases climbing through the rise to the peak, none in the wane and any left over dropped (fifth draft), courses outliving it? | Yes. | step 4 |
| Q-531 | **Exposure** (changed) once per actor, outbreak and day, in section 7's five steps, one ward counting? | Yes. | step 4 |
| Q-532 | **One owner for a start** (changed: words matched by their beginnings): health makes the economy's own pressure roll; no outbreak, no plague event? | Yes. | step 4 |
| Q-533 | **The hero** may enter a quarantine without offence (fifth draft), and breaking out may carry it on; the world's carriers held? | Yes. | step 5 |
| Q-534 | **An injury chance resolved once** per actor and event, success or failure? | Yes. | step 2 |
| Q-535 | **Healers' supplies a daily allowance**; the fee for the attempt; for `dose`, which includes looking, the remedy's price, or `examine`'s fee when no remedy is given (fifth draft)? | Yes. | step 3 |
| Q-536 | **Sickness Off keeps `examine` and `dress`**? (Alternative: Off is exactly today's game.) | Yes. | step 1 |
| Q-537 | **The living world's doubled deaths of age** (changed) stay as they are under a plague event, and stay deaths of age even when the elder was ill (fifth draft)? | Yes. | step 4 |
| Q-538 | **Scars** a permanent condition, the look derived from it? | Yes. | step 2 |
| Q-539 | **40% the most** any grave or death chance can be? | Yes. | step 1 |
| Q-542 | **Turned Off mid-campaign**: nothing new, what is held runs out? | Yes. | step 1 |
| Q-543 | **A check won at a cost** succeeds, in half its minutes again; only the failure band fails? | Yes: the engine's own bands. | step 3 |
| Q-552 | **Refuse to dismiss a companion at `grave`**, or to send a partner home to keep the house (fifth draft)? Once dismissed they are never rolled, so it would undo a death the setting asked for. An unpaid companion still leaves. | Yes. | step 3 |
| Q-738 | **The owner plays steps 1 to 3 before outbreaks are built**, and step 4 starts on their word? | Yes: outbreaks are over half the work, and rest on whether being ill is worth playing. | step 4 |
| Q-739 | **An abed hero can always reach help**: in a settlement one move (to a healer, who may treat them (eighth draft), or their bed), in the wild one journey (to the nearest settlement, half pace) and water; the same journey where a settlement has no healer; a grave companion taken along on either, a full party or not, never left behind unasked (fifth draft)? | Yes: otherwise a grave illness in the wild is a trap. | step 1 |
| Q-740 | **One nursing and one dose a day of the illness**, and a wrong remedy used up while the illness is not known; a healer's dose finding even a hidden one, and no result telling what was averted (fifth draft)? | Yes: it gives `examine` a purpose. | step 3 |
| Q-741 | **The sick stop** working, meeting, plotting and moving, except the only healer, mender, officiant or keeper of food, lodging or medicine, who works on until `grave`; and nobody ill, a hidden illness included, begins an undertaking (fifth draft)? | Yes. | step 4 |
| Q-742 | **No treatment in a fight**, potions as today? | Yes: no action-point prices to add. | step 3 |
| Q-743 | **Time away stops short of the party's next health roll** (fifth draft: an infection, exposure or death roll, and only one that can happen)? | Yes: nobody should come back to a dead hero. | step 1 |
| Q-744 | **A companion's wound, injuries and scars survive leaving the party**, lying still until they rejoin? (Alternative: they go with the row, as conditions do today.) | Yes: otherwise dismissing and asking back mends a broken arm in two turns. | step 3 |
| Q-745 | **Chatter may speak of people who are really ill**: the speaker, their household, kin and ties, the healer, one sickness a talk and none in a minor's? (Alternative: only the outbreak word has told of.) | Yes: a town where nobody mentions the sick would feel wrong. | step 4 |
| Q-746 | **The only one who does a job works on while `sick`**, the only healer treating people too, by a reader of work kept apart from the reader of health; where two share a job, neither does? | Yes. | step 4 |
| Q-747 | **No death roll without 12 hours' warning**, and a long wait or journey stopped where a grave stage begins, of an illness caught during it too, and a stage already past told of all the same (seventh draft)? (Alternative: roll whatever the act the player chose holds.) | Yes: otherwise a long road can kill a hero whose player never heard they were gravely ill. | step 1 |
| Q-748 | **A former companion's illness and immunity run on** while they are away, with no death roll, and come back with them at the stage they have reached? | Yes. | step 3 |
| Q-749 | **A healer's dose** is one act of 15 or 20 minutes, looking included, for one fee; an illness the player names treated or not, never another in its place (seventh draft); with none named, of several hidden the earliest caught? | Yes. | step 3 |
| Q-750 | **Chatter says a healer turned someone away** only from a refusal for want of time that was committed, that day, among those who were there, a remedy that had run out being told as that (seventh draft)? | Yes. | step 4 |

## 16. Build order

Health is proved on one person before a population runs it. **Step 4 starts only when steps 1 to 3 pass their gates,
section 14's one companion from end to end the last of them, and the owner has played them (Q-738).** Nothing is added
to the plan's mechanics before then.

1. **Kinds and courses.** `rules/health/` with the kits and the course function; illness and immunity conditions and
   their readers (`condition_terms` gaining kind and minute); `health.day.segment` in the world tick; the grave death
   rolls; the warning before them, and the turn played again up to a stop; abed, and the ways to help, with the one
   reader of who is a healer; time away; the flux adapter; the setting. No version change.
2. **Injuries.** Roll-kind penalties, lasting injuries, setting states, the wound's lifecycle and infection, scars,
   walking slowed.
3. **Medicine.** The `medicine` check and `healer` calling, the `treat` mechanic and intents, supplies and stalls, the
   healers' allowance and fees, the `healed` deed, `clear_status`; the `health` section, its version and upgrade;
   illnesses, wounds and injuries moved on joining and leaving, and run on while away.
4. **Outbreaks in a place.** The record and how it begins, the economy's face, people falling sick, laid up and off
   work, the hero exposed, busy healers, word, chatter; the joint gate.
5. **Spread and quarantine.** Caravans' and the hero's arrivals; politics' issue and proposal, the gates both ways,
   the offence, Harsh's carrier word; the joint gate again.
6. **Authoring.** The bounds, the editor's page, the Forge, creatures' `carries`, the shipped worlds; the balance bands.

Each step updates the RPG system map (`scripts/rpg_system_map_data.py`), `docs/rpg/current-state.md` and the roadmap's
section 11 as it lands.

## 17. Out of scope

- Poison and venom (a later kit, Q-485); madness and fear; addiction.
- Outbreaks that kill the world's people (Q-489); surgery and amputation; burns; prosthetics.
- Which hand holds what (Q-509).
- Authored illnesses with their own mechanics (`wasting`, Q-512); finding a new cure; a hospital the hero runs.
- Animals' and livestock's illness beyond the economy's output.
- Magic healing beyond Q-504 (a powers plan).

## 18. The test of success

A player can lose a fight and walk away with a broken arm that changes how they fight for three weeks, or leave it too
long and regret it. They can hear of a fever in the next town before going there, go anyway, watch more beds fill each
day and the healer turn strangers away, find out what a sick child's grandmother has and buy the right remedy before it
turns grave, and catch it themselves on the way out. And they can see the sickness reach the town down the road with the
next caravan, and the gates close behind it, with no case of it the game didn't commit.

## 19. What the build settled

- **Outbreaks were built with the rest.** Q-738 has them wait until the owner has played steps 1 to 3; the owner then
  asked for every phase (2026-12-21). Nothing of steps 4 and 5 happens in a campaign whose Sickness is Off.
- **The gates are set where the law is the deciding council's.** A decree covers its polity's settlements whose law it
  keeps, not every town in its lands: in the starter world the Town Council doesn't shut Frostpine Hollow, whose law is
  the Northern Watch's. A settlement already shut is no matter to bring again. Passing through a shut settlement on the road is no
  offence, and a passage line goes by its stop without a night there; leaving is asked first, as going in is.
- **A council with no leaning on `sickness` votes a quarantine down.** An unwritten leaning counts as none, and a bloc
  with none votes against, as on every issue. So a world whose author wrote no stance on it almost never passes one (a
  lone ruler's decree is still an even roll). The voting rule was left as it is; the shipped worlds' blocs were given stances.
- **A course's row** stores its kind of condition as `illness`, and which illness in `illness`.
- **The shipped worlds' illnesses, their carriers, healers and stances are Claude's**, for the owner's review.
- **The one journey to help may be by a line** (a ferry, a coach) that the party can board and pay for, where that is
  soonest or the only way, its fare and room reckoned for all who go. From elsewhere in the settlement the stop it
  leaves from is open to walk to, and a companion too ill to go on is helped there. Where no way takes them all (the
  purse, the seats), the hero may go without the companion who waits: the card and the turn both say so. A gravely ill
  hero boards or calls no other line; a passage already taken goes on. A cab is never the only way counted: where none
  but a cab goes, the hero is held as if nothing did.
- **The simulated player's rule for care** (`scripts/rpg_balance_sim.py`, `_care_step`): asks a healer who is there, else
  treats themselves, else buys what it takes at a medicine stall. With it the hero's level stays inside today's band at
  Normal (28 campaigns of 500 turns: Aurelia 5, the starter world 9). Untreated, Aurelia's was 4.5: its wolves' bites
  left the hero ill for days.
- **Owed**: section 12's other bands (days ill, days injured, outbreaks), and the model gates of section 14 (the
  narrator, chatter, intent and the World Forge).

## Since the Vesper-9 playtest (2026-12-23)

- **Asked of no one, the world answers** (`rules/health/asked.py`, at no time): who here heals or where the nearest
  healer is, who here is ill, what is going round and what is said of it. A region is said
  by its name.
- **Asked of someone,** they have heard of a sickness named or going round (the dialogue plan's `common_knowledge`),
  know who heals here, and point to the counter that sells the medicine. A healer tells their fees. A trader of the
  night market had "never heard of" the Sump Rot, whose remedy the next stall sells.
- **"I see to my own arm"** is the hero's own body, whoever else is there; care that names a healer is theirs to give.
- **Who is cared for** is whoever the line names, whatever the reading aimed at; "treat Rhee's fever" goes to the one
  illness of theirs that shows. A healer named who is elsewhere is the one asked, and the rule says where they are.
- **The one remedy the hero carries** is the one "I take the remedy" or "I give Rhee the remedy" means, though a stall
  here sells more (`session/turn/intent_asked.py` `remedy_held`). Given to someone well, it is a gift.
- **How someone is, is seen and told:** a look at a person who shows an illness or a wound says so (`rules/health/talk.py`
  `looks_ill`); "how is Rhee's health?" tells theirs; a change in a companion's condition is an outcome fact by name; a
  hurt or sick speaker is told how they are. An infected wound that isn't dressed is called that.
- **What goes round here** is named as here, and the outbreak's word names the sickness and the place.
- A pressure that lowers a region's health never writes a minus zero, which PostgreSQL doesn't keep.
- **A sick hero who asks a companion to look after them** (2026-12-24) is answered by the rule: a companion with the
  healer's calling treats them, and any other says they are no healer and offers to stand guard while one is found
  (`rules/health/treat.py`). What they say about it is told to the dialogue as a fact, so that nobody promises a care
  they can't give (`rules/health/asked.py` `care_given`).

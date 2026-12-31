# The party: companions with lives of their own, who change with the road

Status: **plan, 2026-12-10, third revision.** The owner approved the direction and decided Q-161 to Q-175 on
2026-12-10, all as recommended, except Q-174: they want a deep romance system and, later, a family system. The
second revision took the owner's eight refinements: when a wage is asked and how much it is, where bond starts, what
party size counts, picks for a companion who joins late, who owns gear, what a written personal story may invent, who
speaks first, and the ultimatum's outcome. It added romance (section 10). The owner then decided Q-176 to Q-180 as
recommended and deferred Q-181 (family) to its own design. This third revision takes their five romance
refinements: where affection starts and what moves it, how exclusivity is set and learned, a partner outside the
party, caps against farming, and one camp call. It also adds the romance upgrade. Q-153 to Q-160 are taken by
designed voices (branch `designed-voices`).

**Review round 1** (an agent, against the code, 2026-12-10): NOT SATISFIED, with 3 blockers, 15 should-fix findings,
5 romance findings and 3 nits. All of them are taken in this revision:
- the deeds now list only events the rules resolve, and companions are added as witnesses through
  `people_memory.witnessed`;
- members who are waiting go through one accessor for active members, and the readers that must change are listed;
- recruiting is a third subject kind of the disposition, using its `answer()`, `favour_item` and the check's retry
  rule;
- the mechanics are placed by kind (actions, day ticks, consequences);
- needs, gear, health and healing reuse their owners (survival, the member row's inventory, rest);
- talk turns carry a member's reaction;
- `taken` is a profile field, and `committed` can always be reached.

Three points were new design and went to the owner. They were decided on 2026-12-10: Q-182 (finishing a beaten
person), Q-183 (when a member dies, with "unconscious" when deaths are off) and Q-184 (fights at camp, for "keep
watch").

**Review round 2** (the same agent): NOT SATISFIED. Most of round 1 was resolved. It left 10 should-fix findings and 4
nits, all taken:
- a recruit refusal carries no terms, and an ask's terms are the wage, the favour item or a check;
- the shared-goal +2 is no longer counted twice;
- each step has its own document version;
- the per-turn bond cap is applied by `party_deeds`, which runs last, with flags for the warning and the offer;
- `routines.companions` keeps meaning all members, so talk and protection hold;
- a member's quote on a talk turn is a marked block of its own;
- the manner values are corrected;
- jealousy works by witnessing only;
- the romance numbers match the bond numbers;
- only the hero's body stops a stretch of time;
- the reducer reads a limit from the change, not from the settings.

**Review round 3** (the same agent): **SATISFIED.** All round-2 findings are resolved, and the new code claims were
checked. Its three small fixes are taken, needing no further round:
- the party-size setting and a launch's extra members move to step 3, with waiting;
- a member's line on a talk turn comes back in its own output field (`MEMBER:`), and code attaches it to the member;
- the consequence steps run in a stated order (witnessing, then `party_deeds`, then `romance_consequences`), and
  jealousy's bond move is a deed under the turn's cap.

Its nits are taken too: the golden line, no "buy first" term for a recruit, the wage reckoned in meals, and where a
member left down in a flight is found.

**Combat, 2026-12-10.** The owner asked for two additions. The first is a **shared rules core** before step 0
(build step C), so the party's new terms on a roll (help, a member's needs, levels) are added in one place. The
second is three **combat improvements** after step 4 (build step D: morale, foes that choose, and distance off the
grid), planned in combat.md. What the core unifies between checks and fights is Q-185 (decided).

**Terms used throughout.** A **member** is anyone in the party. A member's **kind** is `companion` (comes without
pay) or `hireling` (paid a wage). Their **bond** is what they think of the hero, read in **tiers**, one of which is
`friend`. "Companion" is never a bond tier, and "friend" is never a kind. The UI follows the same split: the card's
label says "Companion" or "Hired", and its bond line says "Friend".

## Where it comes from today

The party works, but it is thin. Companions join, fight, follow the hero and grow fond of them. They have no will or
arc of their own.

- **Joining** (`rules/player/requests.join`): anyone present joins if the party has room (`PARTY_SIZE = 3`). Their
  profile, trust, ties and wants are never read. Leaving is a request, and a companion never leaves on their own.
- **State** (`foundation/state/sections.PartySection`): `player_state.party_state.companions[]` with `npc_id`,
  `name`, `hp`, `max_hp`, `role` and `status`, plus `stance` and `conditions` carried as extensions. Changes:
  `CompanionJoined`, `CompanionLeft`, `CompanionOrdered` and `CompanionHpChanged`.
- **Fights** (`rules/combat/fight.py`): companions take part in the initiative order and fight with their calling's
  numbers (a scout or a guard as a fighter, a guide as the hardy). The damage setting applies to blows on them. If
  the hero is defeated, companions who are there end up `battered`. A win together gives each companion still
  standing `RegardChanged(+2, "fought_beside")`. The fight reads `guard`, `flank` and `back` ("hang back", added
  after the Vesper-9 playthrough); see fight-tactics.md, section 8.
- **Orders** (`ORDERS`): watch, guard, stay, follow, scout, flank and back. No rule reads watch, stay or scout. "Wait here"
  is stored, but `rules/routines` keeps every companion with the hero.
- **Talk** (real-people.md, Q-138): a companion is always `friendly`. They ask nothing, share facts others would sell,
  know all of the hero's quests and never react to a threat. Routines and the main story treat them as protected.
- **Rest** (`rules/rest.py`): battered ends and wounds heal for the whole party.
- **Stories**: a quest condition `companion` (someone named, or `anyone`). A companion who returns in an act needs a
  change (Q-109, Q-146).
- **Not there at all**: consent to join, pay, needs, growth, gear the player chooses, the companion's own opinions,
  personal stories, departures, death, relationships between companions, and a companion speaking without being
  spoken to. `current-state.md` notes that party and quests share `requests.py` and have no rule module of their own.

## What the player experiences

(An illustration set on Vesper-9. Ines's debt, brother and second companion are made up here, not from her
bundle.)

At the Undertone the hero asks Ines Okoro, the freelance guide, to come north with them. She laughs: she has a
client tomorrow and knows nothing about the hero. Two days later the hero brings her the relay coil she has been
hunting for (her favour item). She comes along, for the road north and no further, she says.

On the road she scouts ahead and spots the toll-takers before they spot the party, and the hero chooses another way.
At camp she eats from the pack like everyone else. When food runs out she says so before the hero notices. When the
hero finishes a bandit who had already thrown down his knife (Q-182), she says nothing, but her card now reads
"uneasy with you", and the party tab shows why: *Ines didn't like it when you killed the bandit who had yielded.*
When the hero gives his coat to a shivering dockhand, she softens.

By the third week she is a friend. One night at camp she talks about the brother she left in the Sumps. That opens
her own story, a thread the game master writes from her bio and her wants. Seeing it through changes her: she stops
working for hire, and she can say so. She stays with the party, now for her own reasons, and her card says so too.

Dace, a second companion, values the law; Ines doesn't. When the hero bluffs past a warden on Ines's say-so, Dace
objects aloud, and from then on the two snipe at each other at camp. The party has a texture of its own.

When the party splits up, the hero leaves Dace at a clinic to recover from a wound ("wait here") and goes on with
Ines. Dace is still there a week later, reading at the window. A party member can be lost, too. With "Companions can
die" on (it's off unless the player turns it on, and always on in hardcore), a companion left down when a fight ends
may not get up again (Q-183), and the people who knew them remember it. With it off, they only fall unconscious.

## Owner decisions

Decided by the owner on 2026-12-10.

| Q | Decision |
|---|---|
| Q-161 | Someone joins only if willing: recruiting goes through the real-people ask, and their ties, relationships, goals and opinion of the hero count. A story step that commits a join is the exception. |
| Q-162 | Companions and hirelings are separate kinds. A hireling who reaches `friend` offers to stay without pay; the player accepts or keeps paying (section 1). |
| Q-163 | Members judge the hero's deeds by their leanings, and can leave over them: a warning first, at once for harm to someone they shield. |
| Q-164 | Bond shows as a tier in words, with the reasons it moved. No number. |
| Q-165 | Members die only in hardcore or with "Companions can die" on, which is off by default (refined by Q-183). |
| Q-166 | Members level one behind the hero, with a four-pick path; the player picks, or lets them choose by their leanings. |
| Q-167 | Members carry gear. What the hero gave returns to the hero when they leave or die (section 5). |
| Q-168 | Members have needs when the campaign does, and eat from the pack. They never die of hunger or thirst; they become exhausted. |
| Q-169 | The author's personal story first; otherwise the game master writes one when bond first reaches `friend`. It builds only on what the game holds and commits what it adds (section 7). |
| Q-170 | At most one reaction or interjection a turn, in the turn's narration call, with a fixed priority (section 8). Camp banter has its own call, optional and off the critical path. |
| Q-171 | Party size is a setting from 2 to 5 active members besides the hero, default 3, today's meaning. Waiting members don't count. |
| Q-172 | A member can wait somewhere and be picked up later. |
| Q-173 | Errands: deferred to a design of their own. |
| Q-174 | **Romance: yes, a somewhat deep romance system, and later a family system** (section 10; Q-176 to Q-181 open). |
| Q-175 | Members have opinions of each other, with friction and an ultimatum whose outcome code decides (section 8). |
| Q-176 | Anyone whose profile is `open` can be courted through ordinary talk. The deep path (romance scenes, `together`, `committed`) needs party membership. |
| Q-177 | The profile decides whether someone is open: the author's value first, otherwise the profile writer proposes one of the three values. No further attraction rules. |
| Q-178 | Fade to black. Romance scenes are about emotional intimacy, trust and the relationship. A Romance setting, On or Off, default On. |
| Q-179 | Exclusive by default. An exclusive partner who learns the hero is courting someone else reacts: affection, bond and party relationships all move (section 10). |
| Q-180 | Either side can end a romance. A member whose bond is below `friend` after a break-up leaves. 30 days before it can start again. |
| Q-181 | Family: deferred to its own design, built on committed relationships, not bundled into romance. |
| Q-182 | The hero may **finish** a person who has yielded, but only when the player asks for it in words ("finish him"). Letting them go is the default. Finishing is an attack on a yielded person: witnessed, remembered, judged by members, and liable to the watch (section 2). |
| Q-183 | "Companions can die" is a setting, **off by default**, that the player can turn on or off in a standard campaign. In hardcore it is **locked on**. With it on, a seeded `mortal_wound` roll is made for each member down at a fight's end: a win kills 1 in 5, a flight or a loss 1 in 2. With it off, nobody dies: a member brought to 0 falls **unconscious** and comes round after the fight (section 4). |
| Q-184 | Camp encounters: rolled at wayside rests only (never in a settlement), at half a journey's encounter chance, as a per-kind encounter setting kept on in hardcore. "Keep watch" makes the party ready for them (section 3). |
| Q-185 | What the shared rules core (step C) unifies. (1) **Encumbrance** (burdened −1, overloaded −3) counts against the body's checks (`sneak`, `climb`, `pick_lock`) as well as attacks, but not against talk or lore. (2) `sneak` reads armour's `stealth_penalty`. (3) What plays today stays: a condition's `attack_penalty` counts against every roll, and `check_penalty` is no longer written. Nothing stored changes: rows that have it keep it, unread. (1) and (2) change rolls, so step C part 2 explains the golden's diff in its commit. |

## Rules (deterministic; the model proposes, code decides)

### 1. Who joins, and why (Q-161, Q-162)

Asking someone to join is an **ask** in real-people.md's terms: it goes through the person's disposition, not a
free yes. The `party` reading with no `parting` slot (`rules/intent/reading.py`; the hero asks someone to come) is
decided by a **third subject kind**, `recruit`, beside `fact` and `way` (`rules/dialogue/disposition.Subject`), with
`RECRUIT_WEIGHT = 2`. Its decision is the disposition's own `answer()`, so recruiting has no ladder of its own.

**Willingness to join** = the disposition's willingness (warmth less caution, trust points, standing, interests,
manner today), then these, from the campaign alone:

| Factor | Points |
|---|---|
| A **tie** keeps them in place: a seller at their stall, a guard on duty by their role or routine (a bodyguard for hire is none), someone with a household they shield at this place | −3 each, at most −4 |
| The current step of one of the hero's running quests needs them here (a way through talking to them or giving to them). Giving a quest alone doesn't tie them: the hero who took it up can take its giver along (built in step 1, so that Liora, who gives the opening quest, can join) | refuse, `after_this_is_done` |
| The hero **helped** them: a gift memory (`ItemRemoved(to_npc)`, `people_memory`) or a quest done for them | +2, once |
| The hero has **attacked someone they shield**, or threatened them (a `saw_an_attack` or threat memory) | refuse, `not_after_that` |
| The author marks them `recruitable: never`, or `story` and no story has asked yet | refuse, `not_their_road` |
| Their bond would start in `leaving` (trust below −15) | refuse, `not_you` |
| All active slots are taken (section 3, "Party size") | refuse, `party_full` (no turn) |

Someone who already travels with the hero isn't asked again: "come with me" on the way somewhere is the journey.
A companion is told they travel with the hero and how the party stands. Asked how everyone is, the hero hears of the
whole party's health.

A reason they share (an open quest of the hero's matching their goals or interests) is **already** in the
disposition's willingness (its goal-topic +2). It is not counted again here.

**Two separate decisions.** Whether someone wants to come and whether they'll come for free are different questions.
Both read `answer()`'s three results, with `recruit` added to the subject kinds that can be refused (`refusable`):
**give** (willingness at least the weight + 2, so 4), **ask** (between), **refuse** (at most the weight − 6, so −4).

1. **Refuse** is a refusal. It carries no terms, as a refusal in the disposition never does. They say why, from the
   table, in their own words. Only **willingness** changes it: trust that has grown, a gift's memory (+2), the hero's
   manner, a tie that has ended. The hero can ask again on another day.
2. **Ask:** they'll come **on terms**, on the "What Ines wants" card. These are an ask's usual terms (`asks.py`),
   except "buy first", which a recruit never offers (no one joins because the hero bought their wares):
   - **the wage**: paying the first day meets the ask, and they join as a `hireling`;
   - **their `favour_item`** ("bring me this"; real-people.md's only kind of favour; a richer favour, such as paying
     off a debt, is new work and outside this plan);
   - **a persuade check** aimed at the ask, with the check rule's own retry (`rules/checks.py`: +2 to the difficulty
     within two hours).

   Met by the favour or the check, they come, and the kind is set by greed as on **give** (below), with no second
   check.
3. **Give:** they come. With `greed` 3 or less, they come free as a `companion`. With greed 4 or more, they still ask a
   **wage** (someone can want to come and still expect pay) and come as a `hireling`. A persuade check aimed at the
   wage can waive it, making them a `companion`: at the disposition's difficulty for greed 4, +2 for greed 5.

**The wage** depends on the person's greed and the level they would join at (section 5), because a stronger hand costs
more. It is reckoned in the world's own coin through the disposition's price terms (`coin_amount`, from the world's
`median_meal`): `greed × (1 + level // 4)` **meals** a day, at least one, turned into coin as `coin_amount` turns a
count of meals into coin. **Paying the first day's wage meets the ask**, as
paying any ask does (`rules/dialogue/asks.py`), and the member joins. Each later day's wage is party **upkeep**
(section 4), not an ask.

**Story recruits.** A quest step can make someone join (`joins: npc_id` on a way's outcome). They join as a
**companion** with `joined_for: quest_id`, and the ask is skipped, as `arranged: true` skips it (Q-143). When that
quest ends, they stay only if their bond is `friend` or better; otherwise they say goodbye (section 6).

**Today's launch members.** A world can start the hero with members (`published_launch`). They join as `companion`s
without an ask, as story recruits do. The published-world golden asks Liora to join in a line ("I ask Liora Fen to join
my party"). The answer needs her willingness at 4 or more to be **give**. Step 1 checks it on Aurelia's bundle. If it
falls short, her profile (warmth, interests matching the opening quest) is set in the bundle, for owner review. Any
change to that line's result is explained in the commit.

**Kinds of membership** (`kind` on the companion row):

| Kind | How they come | What they want | How they go |
|---|---|---|---|
| `companion` | willing, a check, a story step | nothing (Q-138) | low bond, their story's end, a breaking deed |
| `hireling` | a wage | their wage at each day's start, from the purse | unpaid wage (one warning day), low bond |

**A hireling who becomes a friend.** The first time a hireling's bond reaches `friend`, they **offer** to stay without
pay: a card, "Ines offers to stay on without pay", with Accept and Keep paying. Accepting is a turn
(`CompanionKindChanged`) that makes them a `companion`. Keeping on paying changes nothing. They don't offer again
unless their bond falls below `friend` and climbs back.

### 2. Bond: what they think of the hero (Q-163, Q-164)

A companion's **bond** is their existing trust with the hero (`RegardChanged`, −100 to 100). It stays one number,
so the disposition, `when_trusted` facts and memory keep reading what they read today. The party reads it in
**tiers**:

| Bond | Tier | What it means |
|---|---|---|
| below −15 | `leaving` | they leave at the next turn's end (section 6) |
| −15 to 9 | `strained` | complaints; no help on checks; a warning when a drop brings them here |
| 10 to 39 | `at ease` | |
| 40 to 69 | `friend` | camp confidences, their personal story opens, help on checks |
| 70 and up | `devoted` | they guard the hero unasked when the hero is below a quarter of their health |

**One store, one scale.** Bond is the relation row's trust that the disposition reads (`relationship_state`). Today a
launch member's party row also carries its own `trust: 50` (`published_launch`), and the sheet shows the score with
its own words (Friendly ≥ 50, Neutral, Wary < 0, Hostile ≤ −50, `reducer`). For members, the upgrade and the launch
seed the relation row's trust from the row's own `trust` and drop it, so one store remains. The sheet shows members
by the tiers below, with the number hidden. People who aren't members keep today's words.

**Where bond starts.** Joining never resets trust: a member keeps the trust they already had. Joining adds to it once,
with `RegardChanged(reason="joined")`: +5 for a `companion` who came willingly, +3 for a story recruit and +0 for a
hireling. Someone who joins for a shared goal with little trust starts `strained`, which is true to them. The
`strained` warning ("I'm not sure about this, or you") comes only when a drop brings a member into `strained`, never
when they start there. No one can join in `leaving` (section 1).

**What moves it** (all through `RegardChanged` with a `reason`, so the party tab can say why):

- **Deeds they see, judged by their leanings** (below): +3 for a deed one of their leanings favours, −4 for one it
  opposes. Losses weigh more than gains.
- **A fight won together:** +2 (as today).
- **Their personal story:** +5 for each step the hero sees through, +10 at its end.
- **A gift that matches an interest** (their `interests` against the item's description topics): +2, once a day.
- **Going without:** −1 a day while a need of theirs is at its worst (section 4); −3 for each day a hireling's wage
  goes unpaid.
- **Left waiting** longer than 7 days: −1 a day, from the eighth.

**Existing sources, for a member.** Other rules move trust today. For a member:
- a persuade check on them gives **no** trust: a companion gives anyway (Q-138), so persuading them is not a way to
  farm bond;
- a failed deceive, an attack seen and a threat still count, as deeds (below);
- `fought_beside` (+2) stays as it is.

**One cap a turn.** All of a member's trust moves in one turn are held to **+6 / −10** in sum. The exceptions are
`joined` and `breaking_deed` (−30), which stand alone. Other rules (the fight's `fought_beside`, the checks) write
`RegardChanged` themselves, and a consequence step can't take back what is committed. So the cap is applied by
`party_deeds`, which runs after them:
- it sums the member's moves the turn has already committed;
- it limits its own deed moves to what is left under the cap;
- if the other rules alone went past the cap, it emits one balancing `RegardChanged(reason="turn_cap")` that brings
  the sum back to the cap.

The balancing move is kept in the trust history but not listed on the party tab. Each member's moves are counted
apart.

**Flags on the member row:** `warned_at` (the turn of the last leaving warning, cleared when bond is back at `at ease`)
and `offer_made` (the hireling's offer to stay without pay, cleared when bond falls below `friend`).

**Leaving comes after a warning, always.** When bond enters `leaving` and the member hasn't been warned since they were
last `at ease` or better, they warn now (even if the drop skipped `strained`). They leave at the next turn's end only
if bond is still in `leaving` then. A member already warned leaves at the turn's end. `breaking_deed` needs no warning.

**Leanings.** The profile gains `leanings` (up to three), each from a **closed list** that the rules read:
`mercy`, `honesty`, `law`, `freedom`, `gain`, `loyalty`, `daring` and `caution`. A leaning is either `for` or
`against` (in the illustration, Dace: `law for`, `mercy for`; Ines: `law against`, `gain for`). The profile writer
(`rpg.worlds_person_profile.system`) proposes them from the person's values. Code keeps only names from the list,
and only up to three. Authors set them in World Forge or the bundle. Values stay talk-only (Q-131); leanings are the
part the rules read.

**Deeds** are the turn's **committed changes** of kinds the rules already resolve. `party_deeds` is a consequence step
that reads them after the turn's rules and maps each kind, by a fixed table (`rules/party/deeds.py`), to the leanings
it touches. Nothing is read from free text or from a model's proposal. The table lists only events that exist today:

| Deed (the committed change that shows it) | Leanings it favours | Leanings it opposes |
|---|---|---|
| An attack on a person, not a creature (`RegardChanged` reason `attacked`, or `saw_an_attack`) | daring | mercy, law |
| Paying a toll or a fine (`PurseChanged` reason `toll` or `fine`) | law, caution | daring, gain |
| Fighting a band or the watch (a fight begun against a toll band or the watch) | daring, freedom | law, caution |
| The party fled (`CombatEnded` `party_fled`) | caution | daring |
| A deceive check on someone (`CheckResolved`, `deceive`) | | honesty |
| An intimidate check, or a threat answered (`CheckResolved` `intimidate`, `ThreatAnswered`) | daring | mercy |
| A haggle won (`CheckResolved` `haggle`, success) | gain | |
| A gift (`ItemRemoved` with `to_npc`, not to a member) | mercy | gain |
| A promise kept or broken (the promise memory's status moving) | loyalty (kept) | loyalty (broken) |
| A quest abandoned (`manage_quest`) | | loyalty |

A `lied` memory is **not** a deed: the line writer proposes it, and model output never moves bond. The deceive check
is the deed.

**Deeds this plan adds** (new rules, with their owners):
- **finishing a beaten person** (Q-182, decided; owner `rules/combat`). Today a beaten person always yields (`fight.py`,
  `exchange_lines.py`). The hero may finish them as a separate act, only when the player asks in words ("finish him").
  Letting them go is the default. Finishing is an attack on a yielded person.
  It opposes `mercy` and `law`, is seen and remembered like any attack, and is subject to the watch, as threats are.
  Letting a yielded person go favours `mercy`. A creature that flees is gone (`status="fled"`), so there is nothing
  to judge there.
- **theft** and **rescue** don't exist as rules. They are left out of this plan. Each would be its owner's work
  (exploration and encounters), and would join the table then.

Quest ways and endings may carry `leanings` too: authored ones by their author, and written ones by the game master
from the closed list, checked by code. Then a quest's choice is a deed.

**Witnessing.** A member judges only what they **witness**, decided where `saw` memories are decided today:
`people_memory.witnessed`. Today it leaves companions out of `saw_an_attack` (`fight.py`) and `saw_threat`
(`people_memory.py`). It gains members as witnesses, and the deed kinds above. `party_deeds` reads who witnessed from
that one place; it never decides witnessing again. A deed memory's subject carries the event (`deed:<turn>:<kind>`),
so each deed is its own memory under memory.md's keeping rule (cap, least important first). One deed does not replace
the last.

**Shown to the player** (Q-164): the tier in words on the companion's card, never the number. The party tab lists
the last 10 moves, with their reasons ("Ines didn't like it when you killed the bandit who had yielded"). They are kept
as a short history (the last 20) on the relation row, which `RegardChanged` already writes, so `regard_changed` writes
no new section and the party section has no log of its own. The leanings themselves stay in the hidden personality
section (Q-134).

### 3. Party size, and orders that mean something (Q-171, Q-172)

**Party size** is the number of **active member slots**. The hero does not count. Today's limit is three members
besides the hero, and the setting keeps that meaning: 2 to 5, default 3. Waiting members (below) are outside the
limit. A total limit on everyone, waiting members included, is left for playtesting to show whether it's needed.

Today the limit lives in two places: `rules/player/requests.PARTY_SIZE` and `party_state.max_size`, which the
reducer also checks and `published_launch` sets to `max(3, len(party))`. Step 0 keeps the behaviour and makes
`max_size` the one source, read by both the rule and the reducer. Step 1 adds `CompanionJoined.limit`, read from
`max_size`, which stays 3. The **setting** comes in step 3, with waiting, because lowering the size and an overflowing
launch both make members wait. Then the setting **is** the source: step 3's upgrade moves `max_size` into the
campaign's settings (`party_size`) and drops it from `party_state`. The reducer
reads no setting. As with `MemoryNoted.keep`, the change carries the limit its rule read: `CompanionJoined.limit`, which
the reducer checks. A launch with more authored members than the setting allows puts the extra members waiting at the
start.

**The setting's direction** (settings.md: in hardcore a change may only make the game harder). A larger party is
easier, so in hardcore the size may be **lowered only**. Lowered below the active count, the members who joined last
are made **waiting** where they stand (`CompanionOrdered` `stay`). Nobody is dismissed. As built, the settings rule
writes the orders with the setting (`rules/party/waiting.overflow`, asked with the document as the change leaves it):
a settings turn leads to no consequence steps, so a step that waited for the change never saw it. In a fight a size
that would make anyone wait is refused until the fight is over.

**Active and waiting: one accessor.** Today every reader treats every row as present. The plan adds
`rules/party/members.active(simulation)` (members whose `waiting_at` is empty) and `members.all(simulation)`, and these
readers switch to `active`:
- the fight's party (`fight._companions`, `fight._conditions`, `_party_as_it_stands`);
- routines' placement: where `whereabouts` puts members with the hero, and who is at a place (a waiting member is at
  `waiting_at`);
- witnessing (`people_memory.witnessed`);
- rest (`rest._full_rest`; waiting members rest where they are, below);
- stakes (`stakes._party`);
- the size check (`CompanionJoined`).

**`routines.companions` keeps meaning all members.** About 25 places call it. Among them, talk (`disposition`'s
companion test: a waiting member still gives as a friend) and **protection** (`direction.protected`: the game master
never moves or takes a waiting member away) must go on reading all members. Only the readers listed above switch to
`members.active`. Each is changed by name, and step 2 lists any other caller it finds that means "with the hero now".

Standing orders become real outside fights, each read by the rule that owns the moment:

- **follow** (the default): with the hero, as today.
- **wait here** (`stay`): they stay at the place. `rules/routines` places a waiting companion there, and they stay
  in the party, outside the active count. They are **waiting**, not gone: talking to them there and saying "come"
  brings them back. While waiting, they rest at each day's start (health back, as section 4's rest does), take no
  needs from the pack and lose bond only after 7 days.
- **keep watch** (`watch`), with camp encounters (Q-184, decided). No fight happens at rest today: encounters are rolled
  only on arrival during travel (`rules/travel`), and rest has none. A **camp encounter** is new work for the
  encounters rule. It is rolled at a wayside rest (never in a settlement), at half a journey's encounter chance, as a
  per-kind encounter setting. Turning it off would be easier, so it is on `_NEVER_SPARED` in hardcore. A member
  on watch notices it by a seeded roll named `watch_notice` against their calling (a scout or a guard 80%, anyone
  else 50%). Then the party is ready (the hero's side acts first). Otherwise the party is caught asleep (the foe acts
  first). If a campaign turns camp encounters off, `watch` has nothing to do, and the order menu doesn't offer it.
- **scout ahead** (`scout`): on a journey, a roll named `scout_ahead` against the calling (a scout or a guide 70%,
  others 40%) reveals a waiting encounter before it starts. The hero chooses: go on, go around (time +25%, no
  encounter) or wait. It also adds +1 to `search` checks for a hidden site.
- **guard** and **flank**: fight stances, as today. **Guard** may name whom ("guard Ines").
- **In a fight, one turn:** "Dace, shoot the archer" names a target for her next blow (`CompanionOrdered` with
  `target`, for one turn), which the fight reads before its default target. This closes combat.md's "companion
  commands mid-fight".

**Help on checks.** A companion who is present and at least `at ease` helps on a check their calling fits. First
table, in `rules/party/help.py`: a scout with notice/search/sneak, a guide with travel, survival and recall_lore of
their region, a guard with intimidate, a merchant with haggle, a scholar with recall_lore. +1 for one helper, +2 for
two or more. It shows on the dice (dice.md) as a named bonus ("+1 Ines").

### 4. Needs, wounds, upkeep (Q-165, Q-168)

- **Needs** (when the campaign's needs are on, needs.md): survival owns needs, and it gains **bodies**. Today
  `survival.elapse` and `provisions` work on the hero's body and pack (`body_of`). They are generalised to the hero and
  each **active** member, at the hero's rates, by the same stretches of time. Each body eats and drinks from the hero's
  pack by survival's own rules. There is no second "one share a journey" model. **Only the hero's body decides where a
  stretch stops**: `elapse` stops when one of the hero's needs reaches a stop point, and members' bodies are carried
  along that stretch without stopping it. This applies where needs are applied today (`session/turn/body.py` and
  travel), not in a tick. At the worst level a member fights at
  −1 and loses bond (section 2). A member never dies of it: like the hero on a journey (Q-85), they become `exhausted`
  and say so. Waiting members take nothing from the pack.
- **Health.** Members get real numbers. Today `CompanionJoined` sets 100 health (`reducer`, `published_launch`), while
  a fight's calling gives 10 to 22 (`fight.py`). Joining sets `hp`/`max_hp` from the calling and level (section 5).
  The upgrade rescales existing rows: the same share of the new maximum.
- **Down: unconscious.** A member brought to 0 is **down**, shown as **unconscious**. They take no turns for the rest of
  the fight. With deaths off (the default in a standard campaign), nobody dies: they come round after the fight. If
  the party wins or flees, they come round at 1 health with stakes' own **`wounded`** condition (`stakes.WOUNDED`: −1,
  two rests to heal), and a member down in a flight is carried off with the party. There is no second kind of wound.
  If the party loses, they are `battered` (as today).
  **The hero goes down the same way** while anyone of the party stands: their turn is over where they fell, the others
  fight on without them, and they come round at 1 health, `wounded`, when the party wins or gets away. After twenty
  rounds of it with no end in sight, the companions carry them out of the fight. Only when no one of the party is left
  standing is the fight lost.
- **Healing at rest** is new. Today rest clears conditions only (`rest.py`), and only the fight writes
  `CompanionHpChanged`, so a member left at 0 sits out every later fight. Rest gains members' health: a full rest
  restores members as it restores the hero, through `CompanionHpChanged` with the rest rule as its owner.
- **Death** (Q-165, Q-183). Only with the setting **Companions can die** on. It is **off by default**, and the player can
  turn it on or off in a standard campaign. In hardcore it is **locked on**: it is on settings' `_NEVER_SPARED` list, so
  it can't be turned off there. With it on, each member **down when a fight ends** gets a seeded roll named
  `mortal_wound`, shown as dice:
  - the party **wins**: 1 in 5 dies;
  - the party **flees**, leaving them down: 1 in 2 dies. One who survives is **waiting** at the fight's place, to be
    found there;
  - the party **loses** (a standard campaign; in hardcore a loss already ends the campaign, `stakes`): 1 in 2 dies.

  The rest come round `wounded` (or `battered` on a loss). A death is `CompanionDied`, owned by combat stakes. Their gear goes by section 5's ownership rule.
  Witnesses gain a `saw` memory (through `people_memory.witnessed`), and their personal story and any romance close.
- **Wages:** a hireling's wage is paid at each day's start from the purse (`CompanionPaid`), once for **each** day
  boundary a turn crosses (a three-day journey pays three times). With not enough coin, the hireling warns once
  ("Tomorrow, or I'm gone") and leaves at the next boundary. Paying them what they are owed before it answers the
  warning (`rules/party/upkeep.py` `pay_what_is_owed`); the bond the missed day cost stays lost.

### 5. Growth: level, path and gear (Q-166, Q-167)

- **Level:** a member's level follows the hero's, one level behind from when they joined, and never above the
  hero's. Their numbers grow as the hero's level grows theirs in the fight: +1 to hit for each 3 levels above the
  first (the hero's `(level − 1) // 3`), and +2 maximum health a level over their calling's base. This table is new,
  in `rules/combat` beside the calling numbers. The progression notes have no "anyone else" row to reuse.
- **Their blow** grows with the level too (2026-12-29, [after-hollowmere-plan.md](after-hollowmere-plan.md) section 4).
  Someone of their calling carries something and has learned to use it, so a companion with no better weapon strikes with
  a share of a common blade at their level: a fighter all of it, a hardy one three quarters, anyone else half. The
  calling's own numbers stay the least, and a weapon that does more counts in full.

  | Level | Common blade | Fighter | Hardy | Townsfolk |
  |------:|:---:|:---:|:---:|:---:|
  | 1 | 1–3 | 2–6 | 1–4 | 1–3 |
  | 5 | 3–8 | 3–8 | 2–6 | 1–4 |
  | 10 | 6–14 | 6–14 | 4–10 | 3–7 |
  | 16 | 9–22 | 9–22 | 6–16 | 4–11 |

- **Path:** a companion has a pick at levels 3, 5, 7 and 9, and then at every third level: 12, 15, 18, 21, 24 and 27
  (Q-1142; one behind the hero, a companion never passes 29). Each pick is a numbers row or a power of the world's tree
  ([powers.md](powers.md), section 8; two at most). The player picks on the companion's card. The numbers rows:

  | Pick | What it gives |
  |------|------|
  | to hit | 1 truer |
  | health | 2 more at most |
  | strikes harder | a tenth of a common blade's most at their level, at least 1, on every blow, whatever they hold. Three at most. It adds nothing to their powers, which grow with their level already |
  | checks | 1 on the checks they help with, for a calling that helps with one |

- **Let them choose:** they take every pick waiting, now, as they rise and at the start of a day, so somebody from an older
  campaign catches up. Each pick is chosen by itself and counts those before it: the first their leanings name that they
  don't hold twice already (a daring one and a guard name *strikes harder* right after *to hit*); then the kind they hold
  least, in the table's order.
- **Joining late:** a member joins at the hero's level less one and gets **every pick they've already earned** at
  once. Someone joining a level-9 hero joins at 8 with the picks for levels 3, 5 and 7. The recruit card offers the
  choices, with Let them choose. A member is never weaker for joining late, and never left with a half-built path.
- **Gear** (Q-167): the hero can hand a member a weapon, armour and one trinket (a ring or an amulet, in
  gear-and-items.md's kinds; its `curio` is something else). The store already exists: a member's
  `inventory.{items,equipment}` on their row, which `equipment_runtime` reads. There is no new `equipment` field.
  - **Handing over** is `CompanionEquipped` (the pack item moves to the member's equipment), not `ItemRemoved(to_npc)`.
    It is not a gift: no gift memory, and no gift bond.
  - **The items are gear-and-items.md's instances.** A handed-over item keeps its id and snapshot. Where
    `CompanionEquipped` merges it into a member's rows by id, the reducer checks the fingerprints, as every placement
    does (gear-and-items.md section 3).
  - **Read at the member's level.** A member's gear grows into its strength by the member's own level, not the hero's,
    from the item's progression table.
  - **The fight reads it.** Today the weapon's numbers come through, but armour comes from the calling (`fight.py`).
    The fight reads a member's equipped armour, as it does the hero's. This is new work for the fight's owner.
  - **Their card says when they are badly armed** (`rules/combat/companion_arms.py`, from the numbers the fight uses).
    Something in the pack that would serve them better at their level is named, with a button that hands it over: a weapon
    first, else armour, and never what the hero wears or a quest needs. With nothing better there, somebody whose blow does
    less than three fifths of a common blade's average is called under-armed. With bare hands and no picks for harder blows,
    that is anyone who is neither a fighter nor hardy, from level 2 on. Nothing is said in the scene.
  - **One who is neither keeps back in a fight** (combat.md, part 1): with a blade or bare hands they strike only a foe that
    reaches them, unless told to strike. Their card says that, and names a weapon that shoots before any other, since with
    one in hand they strike every turn.
  - **Each item keeps an owner** (new: an `owner` mark on the member's item rows, `hero` or the member's id). An item
    the hero gave stays the hero's: it goes back to the hero's pack when the member leaves **or dies**. A member's own
    item stays with them when they leave. If they die, it is dropped where they fell. Today `ItemDropped` drops only
    from the hero's pack (`reducer`); it gains a member's inventory as a source. Where the place keeps dropped things
    is the existing `ItemDropped` path's.

### 6. Leaving, and coming back (Q-163, Q-172)

A companion leaves (`CompanionLeft` with `reason`) when:

| Reason | When |
|---|---|
| `dismissed` | the hero asks them to go (today's rule) |
| `bond` | bond is in `leaving` after the warning (section 2) |
| `unpaid` | a hireling's wage goes unpaid for a second day |
| `breaking_deed` | the hero attacks someone they shield (`shields`), and they witness it: they leave at once, bond −30 |
| `story_done` | they joined for a quest, it ended and their bond is below `friend` |
| `their_story` | at their personal story's end, if its outcome says they stay behind (section 7) |
| `rival` | an ultimatum the hero answered against them (section 8) |
| `heartbreak` | a romance ended badly and their bond is below `friend` afterwards (section 10) |
| `died` | section 4 |

A companion who leaves goes **home**: to their routine's place, or, if they have none, to the place they joined.
They keep their memories of the hero. A former companion can be asked again. Their bond carries over, and
`breaking_deed` closes that for 30 days. The line on leaving is the companion's own, written by the line writer from
the committed reason (never a canned line while the model is up, per the owner's 2026-12-06 rule).

### 7. Their own story (Q-169)

Each member has one **personal story**: a short thread (2 to 4 steps) from their bio, wants and public goals.

- **Authored:** a world can attach a quest to a person as `personal_story`. If a world fact rules that quest out for good
  (an effect `closes` it, or its `forbids` hold) before it is offered, the person counts as having none, and the game
  master may write one.
- **Written:** otherwise the game master writes it the first time the member's bond reaches `friend`. It uses director
  quests' writer and checks (director-quests.md), with a **brief built by code** from the member's public profile, so
  no player or author brief is needed. Unlike a director quest, it **honours the author's switch** for game-master
  stories (Q-37): when an author has turned those off, an unauthored member has no personal story. It is a story quest
  with the member as giver and `personal_of: npc_id`.
- **Its slot.** A personal story does **not** count toward `MAX_ACTIVE_STORIES` (2, `requests.py`). `_active_stories`
  leaves out quests with `personal_of`, and `accept_quest` doesn't refuse one for the limit. At most **one** personal
  story is open at a time across the party. The next member to reach `friend` waits for it to end.
- **The game master's daily limit.** Its new people and places go through `fold_invention`, so they count against the
  game master's daily limit like any invention. A story that would pass the limit waits for the next day. It isn't
  exempt. While one waits to be asked for, or is being written, **the day keeps a place for it**
  (`direction.allows`): the game master's other events have one fewer (in the Hollowmere playtest three events went on
  a morning's travel, day after day, and no companion's story could begin).
- **What a written story may build on.** Only what the game has already established and may send: the member's
  public canon (`for_the_model`, which strips secrets), bio, profile, goals, wants, interests, the people they shield,
  and their memories of the hero. Secrets are **not sent**, not even summarised: `for_the_model` removes them, and
  this plan doesn't change that. A secret the hero has already learned (a revealed secret) is public by then and may be
  used. The writer may not assert a past as fact: no brother, debt, former employer or old wound the game doesn't
  hold.
- **What it adds, it commits, through the inventions path.** New people and places the game master makes already go
  through `gm_invent` and `fold_invention` (`rules/inventions.py`). A personal story's new people and places go the same
  way, checked and folded by that code. A **relationship** or a **past event** is committed as a **consequence fact**
  (EV-1), the record other rules read, on the people it concerns. There is no separate relationship change. A package
  that refers to something it neither finds in the game nor proposes is refused and asked again with the reason, as
  packages are today. The narration may only mention what is committed.
- **It changes them, in state.** Its ending commits a **change** as state changes, not a new description: one or more
  of Q-109's kinds (a new goal, knowledge, whereabouts, standing or a revealed secret), plus one of `stays` (bond +10;
  a hireling is offered to stay without pay, as in section 1) or `stays_behind` (they leave with `their_story`, on
  good terms). This is the change Q-146 asks of a companion who returns in an act. The arc writer is told the member's
  open personal story and may weave it in.
- **Camp confidences** need nothing new. The line writer already has the whole bio (`profiles.py`), and a
  `when_trusted` fact is already given once trust allows (`disposition`). What the party adds is the occasion: talking
  to a member at camp counts as time together (section 10), and an interjection may invite it (section 8, kind 3).

### 8. Talk between turns: reactions, interjections, banter (Q-170, Q-175)

The model writes all of it. Code decides who speaks, when and about what.

- **Reactions** to a deed (section 2): the narrator is told the companion's committed reaction ("Dace objects:
  law"). It phrases it as a marked quote of hers in the scene (scene-prose.md, Q-149's quotes), with no extra call.
  The narration claim check makes sure only reactions that were committed are told.
- **Interjections:** triggers code finds: arriving at a place their bio, wants or personal story names; a person they
  shield appearing; a need at its worst; a story choice their leanings judge, before it is made. The narrator phrases
  it as their quote, with the same claim check.
- **One speaker a turn, chosen by code.** Reactions and interjections together: **at most one per turn**. When several
  triggers fire, code picks one, by kind first:
  1. a reaction to a deed that moved bond (section 2);
  2. a reaction to a story decision (a quest way or ending with leanings, a main-story choice);
  3. their personal story, or a relationship moment (a pair-regard line crossed, a romance stage, section 10);
  4. an arrival, a place, or a need.

  Within a kind: the larger bond move first (by absolute size), then the member who joined earliest. The writer gets
  only the one chosen speaker and their committed reason, never the list of candidates.
- **Which call carries it.** On a turn the narrator tells, the narration call. On a **talk turn** (which skips the
  narrator, scene-prose.md), the line writer's call carries it, with no extra call either way. Camp's social call
  (banter or a romance scene) is the only separate one.

  **Who speaks it has to be marked.** In a talk answer today, every double-quoted part is taken as the addressed
  speaker's (`lore_links.spoken_spans`), and the model never picks a quote's speaker (scene-prose.md). So the member's
  line comes back in a **separate output field** of the line writer, `MEMBER:`, beside `OFFERS:` and `REMEMBERS:`.
  **Code** attaches it to the chosen member's id. `lore_links`, the owner of quote marking, gives it the member's tint
  and voice and keeps it out of the addressed speaker's spoken spans. Any member mark the model writes in the prose
  itself is stripped, as quote marks are today.
- **Enforced on the quotes, not only the claims.** Today any person present may be quoted (`quote_speakers`,
  `lore_links.py`), and the narrator is told to show how the people present react (scene-prose.md). For members, the
  allowed quote speakers become **only the chosen member**. Other present people stay as today. A narration or line
  quoting another member is refused and asked again with the reason, as a wrong claim is. Members may still be
  *described* (where they stand, what they do) by what the turn committed.
- **Banter:** only at camp or at a journey's end, between two active companions, with the frequency setting. A pending
  romance scene takes the opportunity first (section 10): one camp call per opportunity, never two. One
  line-writer call writes two to four lines from both profiles, their pair regard and the last deed they disagreed on.
  It is checked like a dialogue line: no secrets, no new facts or promises, nothing the turn did not commit. The hero
  is never quoted in banter or a romance scene: the hero is described, never given words.
- **Pair regard:** each pair of companions has a regard from −50 to 50. It starts at +5 for each leaning they share
  and −5 for each one they hold opposite, and moves by +2 or −2 at each deed one approves of and the other doesn't.
  Below −20 they snipe at camp. Below −40, the next deed that splits them brings an **ultimatum** ("Her or me"):
  - the member with the **lower bond** to the hero makes it; on a tie, the one who joined later;
  - it is a choice card with three answers: keep one (the other leaves, `CompanionLeft(reason="rival")`), keep the
    other (the one who made it leaves), or refuse to choose (the one who made it leaves);
  - it stays open until the next rest. Resting without answering counts as refusing;
  - the outcome is committed before the narration, which may make the exchange as raw as the two of them would.
    The model never decides who stays.

### 9. The party on screen

- **Party panel** (`RpgPlayerRail`): a card per companion with portrait, health, conditions, need levels, kind
  (a hireling shows their wage), order, the bond tier in words, and the mood line (`state_of_mind`, from code: hurt,
  hungry, tired, cheerful after a win, uneasy after a deed). Buttons: Talk, Order, Give, Gear, Dismiss. Waiting
  companions show below, with where they wait.
- **Inventory and Character panels** (after-hollowmere-plan.md, 8): a tab for each companion, with what they wear and hold, what
  the pack has for them, their numbers in a fight and where each comes from, and their path. One who is away is shown as last
  seen. Their name on the card opens their Character tab.
- **Party tab** in the journal: each companion's story so far, their personal story's progress, and the last 10
  bond moves with their reasons.
- **Recruit card:** real-people.md's ask card, reused ("What Ines wants": her wage a day in the world's coin, or her favour item, or convince
  her).
- **Settings:** party size (2 to 5 active members besides the hero, default 3), Companions can die (On/Off,
  default Off; with it off, a downed member is unconscious until the fight ends; locked on in hardcore), camp
  encounters (a per-kind encounter setting, Q-184), banter (Off, Some, Lots; default Some), hireling wages (on/off; off makes everyone willing or refusing,
  with no price), romance (On/Off, default On, section 10).

### 10. Romance (Q-174, Q-176 to Q-181; build step 8)

The owner wants romance that goes deep, and later a family. This section is the romance plan. Family gets its own
note once romance is built and played (Q-181).

**Principles.**
- **It is someone else's heart.** The model never decides that someone falls for the hero, says yes, or leaves them.
  Code decides each stage from the person's profile and what happened. The model writes the words.
- **Not everyone is open.** A person's profile has `romance`: `open`, `closed` (never, whatever the hero does) or
  `taken` (they have a partner already). `taken` is the profile field alone: rules can't read the world's free-form
  relationships (`world_forge_dossiers`), so no rule reads a partner from them. Authors set it. Otherwise the profile
  writer proposes it, and code keeps only the three values. The player never changes it. For a `closed` or `taken`
  person, the manner `flirting` always lands as a **sore** spot (`MannerLanded`, −1 whatever their temper, under
  manner's own ±3-a-day cap). They turn it away by temperament, and pushing costs what any sore spot costs. This
  changes how the disposition scores manners (`manner_points`), so the disposition owns the change.
- **It grows from the relationship, not around it.** Romance needs bond: no stage past `interested` below bond
  `friend`. A breach of trust (a deed against their leanings, a broken promise) costs affection too.
- **It is between people, not companions only.** Anyone open can be courted through talk. The deep path (stages past
  `courting`, romance scenes, a shared story) is for party members in this version (Q-176).

**Affection** is a second number per person, 0 to 100, next to trust and separate from it: trust is whether they rely
on the hero, affection is whether they're drawn to them. Someone can trust the hero and feel nothing more, or be drawn
to them without trusting them.

**Where it starts.** Everyone starts at **0** when first met. Affection belongs to the person, not to the party: it
is kept through joining, leaving, waiting and rejoining, and nothing resets it. No rule sets an affection number to
stand in for a history. A romance with the hero always starts in play. Two of the world's people being together is
`taken` on each profile.

**What moves it** (`AffectionChanged` with a reason, in the party tab's log like bond). Each source has its own cap, so
it is shared experiences that count, not repeating something:

| Source | Move | Cap |
|---|---|---|
| **The hero's manner** `flirting`, only for an `open` person: `MannerLanded` on a soft spot (+3) or a sore one (−3); a flirt that lands neither way emits no `MannerLanded`, so romance reads the reading's `manner` slot for it (+1) | +3, +1 or −3 | once a day per person |
| **A camp conversation** at bond `friend` or above | +2 | once a day per person |
| **A fight won side by side**, both standing at the end | +1 | once a day per person |
| **A gift** that matches an interest | +2 | once a day per person (bond's own +2 is counted separately) |
| **A quiet moment together**, for someone at `courting` or more who travels with the hero: a romance scene at camp (below), or a night's rest or a journey's end with someone the hero has talked with since the day before. One person a rest, the earliest joined first; the game tells it in a line of its own when there is no scene (owner, 2026-12-29: the way from a couple to a vow was the same two lines every day) | +3 | once a day per person |
| **A deed** they witness (section 2) | half the **deed's** bond move, rounded toward zero, both ways | +3 / −5 a turn (half of bond's +6 / −10) |
| **Their personal story** | +3 for each step, +10 at its end, −10 if the hero abandons it | at its steps only |

Affection from deeds follows only the bond moves that come from **deeds**. Bond gained by joining, fighting beside
the hero (bond's +2), waiting, wages or gifts never adds affection by itself. Above these caps, gains in one day
total at most **+8** per person. Losses have no daily limit.

**Stages** (`RomanceStageChanged`), each moved only by code:

| Stage | How it is reached | What changes |
|---|---|---|
| `none` | | |
| `interested` | affection ≥ 20 | they flirt back; interjections may carry it (section 8, kind 3) |
| `courting` | affection ≥ 40 and bond ≥ `friend`, then the hero asks (a `romance` reading, aimed at them) | the ask is decided by code: yes, or "not yet" with the reason (bond, affection, their story). Where affection is what is short, the answer says how near it is ("nearly sure" within 6) and what brings it nearer |
| `together` | affection ≥ 60, bond ≥ `friend`, and a **romance scene** at camp (below) | they're a couple: they say so to others, sleep beside the hero at rest; pair regard with any rival in romance −10 |
| `committed` | affection ≥ 80, bond `devoted`, an **active member**, their personal story **ended and not abandoned** (either outcome; someone who stayed behind rejoins first), or, when no story can exist for them (the author's switch is off and none is authored), 30 days `together`; and the hero asks | a vow, in the way of their world (a world's `customs` if it has them); the ground for family (Q-181) |

**Romance scenes, and one camp call.** Each camp opportunity (a rest, or a journey's end, section 8) gets **at most one**
social-writing call, and the choice is code's:
1. a **romance scene** that is pending (a stage reached since the last one) goes first;
2. otherwise, ordinary **banter** between two members, by the banter setting;
3. never both in one opportunity. A banter that loses its turn simply doesn't happen. A pending scene waits for the
   next opportunity.

The scene is written for the hero and the partner from both profiles, their shared memories and the stage. It is
checked like banter: no secrets, no new facts, only the committed stage, and the hero is described, never quoted. Intimacy fades to black (Q-178): the scene is
about emotional closeness, trust and the relationship, never bodies.

**Exclusivity** (Q-179). A profile's `exclusive` says whether a person expects to be the only one. It is set in this
order:
1. the **author's** value always wins;
2. otherwise the **profile writer** may propose `false`, with its reason from the person's established personality.
   Code keeps the proposal only if it is a plain true or false;
3. with no value, a person is **exclusive**.

**The player knows before courting.** When someone reaches `interested`, their card's romance line says what they
expect ("She'd want to be the only one", or "She doesn't ask to be the only one"). It is shown with the stage, not kept
in the hidden personality, so the hero never learns it only from the damage.

**Jealousy needs knowledge.** An exclusive partner reacts only when they **learn** of another romance. In this plan the
one path is **witnessing**: they're present (as `people_memory.witnessed` decides) when the other romance moves a
stage, or at its romance scene, or when the hero flirts with someone in front of them, and they keep a `saw` memory of
it. The game has no other path today: rumours come only from goal beats and the game master (`rules/rumours.py`), and
people don't talk to each other. Being **told** (a stage change seen by others spreading as a rumour at the place) is
left for later, as the rumours rule's own work.

Nobody learns of something that happened elsewhere. Learning of it costs affection −15, bond −4 (a deed against
`loyalty`, as the deed table moves bond), and pair regard −10 with the other person if both are members. Two members in that state
can bring an ultimatum (section 8). When **both** partners are exclusive, each one who learns pays their own cost. Each
cost counts once for each thing learned, not again for each further witness.

**A partner outside the party.** Leaving the party, or waiting somewhere, does **not** end a romance. The pair stays at
their stage. While the partner is outside the active party, stages don't advance past `courting` and romance scenes
pause. Talk goes on as with anyone, through the real-people system, and affection still moves within its caps. When
they rejoin, the romance carries on where it stood. Only an ending (below) ends it, and a `heartbreak` departure comes
only after an ending.

**Ending it** (Q-180). Either side can end it. The hero ends it with a `romance` reading that parts. The other person
ends it when affection falls below 20 while `courting` or higher, or after a breaking deed. Code commits
`RomanceEnded` with the reason. Their memory keeps it. A member whose bond is below `friend` afterwards leaves
(`heartbreak`). Someone whose bond is still `friend` stays, hurt, and can say so. After an ending, the romance
cannot start again for 30 days, and only from `interested`.

**What the narrator and line writer are told:** the stage and how long it has lasted, the last affection reason, and
whether the person is exclusive and has learned something. Never the numbers. The claim check refuses a narration
that claims a stage, a vow or a break that wasn't committed.

## State it changes (StateChange types)

**A document version for each step that changes the stored shape.** The steps ship apart, and romance waits for the
others to be played. A campaign already at one step's version would never run an upgrade added to it later. So each
step that reshapes the document brings its own version and its own upgrade in `session/upgrades/`, numbered from the
current version (30) in the order they ship:

| Step | Stored shape it adds | Its upgrade |
|---|---|---|
| 1 Joining | member row: `kind`, `wage`, `joined_for`, `joined_at`; `limit` on `CompanionJoined` (from `max_size`) | every existing member becomes a `companion`; a row's own `trust` seeds the relation row and is dropped (section 2) |
| 2 Bond | relation row: a trust history (last 20); member row: `warned_at`, `offer_made`; profiles: `leanings` (world store, by `profile_extension`) | empty histories, no flags |
| 3 On the road | member row: `waiting_at`; survival: a body for each active member; members' real health; settings `party_size` (from `party_state.max_size`, which is dropped) | members active, bodies at rest, health rescaled to the calling's numbers (section 4), `max_size` moved to the settings |
| 4 Growth | member row: `level`, `path_picks`, `pending_picks`; `owner` marks on member item rows | level = the hero's − 1; earned picks pending, offered on the card and chosen by Let them choose at the next rest if the player hasn't; items they hold marked as their own |
| D Combat depth | creature definitions: `tactics`, `leader`; fight participants: `engaged`, `nerve_tests` | an open fight's foes engaged with every member standing (today's meaning), no tests used; combat.md ("Planned: combat depth") |
| 5 Voice | `party_state`: `pair_regard`, `ultimatum` | pair regard from the pair's leanings; no ultimatum |
| 8 Romance | relation row: affection, stage, cooldown, history; profiles: `romance`, `exclusive` | below ("Romance state and its upgrade") |

Steps C, 0, 6 and 7 add no stored shape of their own. A personal story is a quest with `personal_of`, which the quest
section already holds as an extension, and the step 2 history covers its moves. If one of them turns out to need a
field, it takes a version too.

**Play changes after the upgrade, and that is expected.** Members' numbers now follow their level, so fights differ.
Scenario 13 checks that a campaign upgrades and plays, not that it plays the same.

**Profiles: filling in the new fields.** Profiles are the world's (shared by its campaigns), and today
`fold_person_profile` refuses anyone who already has one (`profiles.py`). `leanings`, `romance` and `exclusive` are
filled by a **new proposal kind**, `profile_extension`: the profile writer is asked for only the missing fields of a
person who has a profile. The answer is checked (the closed lists, the three values, a plain true or false) and folded
into the world's store beside the profile, once per world and install, as profiles are. An author's values always
win.

| Change | Owner | Notes |
|---|---|---|
| `CompanionJoined` (+ `kind`, `wage`, `joined_for`) | party | extended |
| `CompanionLeft` (+ `reason`, `home_id`) | party | extended |
| `CompanionOrdered` (+ `target`, `waiting_at`) | party | extended |
| `CompanionReturned` | party | a waiting companion rejoins |
| `CompanionPaid`, `CompanionWageMissed` | party | wages |
| `CompanionLevelled`, `CompanionPathPicked`, `CompanionEquipped` | party | growth |
| survival's existing needs changes, per body | survival | the hero's needs changes, given a body id |
| `CompanionHpChanged` | combat (as today), rest (healing), and `party_upkeep` (a waiting member's rest at the day's start) | |
| `CompanionDied` | combat stakes | Q-183 |
| `RegardChanged` (+ `deed`, `leaning`) | party deeds (consequence step), and the rules that write it today | bond |
| `PairRegardChanged` | party | |
| `PersonalStoryOpened` | quest director | a story quest with `personal_of` |
| `CompanionKindChanged` | party | a hireling accepts to stay without pay |
| `UltimatumOpened`, `UltimatumAnswered` | party | section 8 |
| `AffectionChanged`, `RomanceStageChanged`, `RomanceEnded` | romance | section 10, stored in the people's state with trust, not in the party |

Item ownership: each item row in a member's `inventory` keeps `owner` (`hero` or the member's id).

**Romance state and its upgrade.** Affection, the romance stage, the break-up cooldown and the romance's history are
the person's campaign state, kept beside their trust with the hero (in the people's relation rows that the
disposition reads), not in `party_state`. Step 8's own document version has an upgrade that gives every person who has a
relation row: affection 0, stage `none`, no cooldown and an empty history. People with no row get the same defaults when one is first written, by the reducer's usual path. A campaign whose romance setting is Off still
carries the fields, which stay at their defaults.

**Where each mechanic goes** (`test_mechanic_owners.py`):
- **Player actions**, in `PipelineMechanic` (`session/turn/planning.py`) and `MECHANIC_OWNERS`: `recruit` (asking,
  paying, accepting a hireling's offer), `party` orders (as today, extended), `party_growth` (picks and handing gear),
  `romance` (the `romance` reading), and the ultimatum's answer.
- **Day ticks**, in `TICK_OWNERS`: `party_upkeep`, which handles wages, waiting members' rest and the waiting bond
  loss, once for each day boundary crossed. Needs stay where survival applies them (`body.py`, travel).
- **Consequence steps**, in `CONSEQUENCE_OWNERS`, after the turn's rules, deriving their changes only from the turn's
  committed changes:
  - **in this order:** `people_memory` (witnessing), then `party_deeds`, then `romance_consequences`;
  - `party_deeds`: deeds, bond, pair regard, warnings, `bond` and `breaking_deed` leaving, the ultimatum opening,
    the hireling's offer, and the personal story's trigger. It also emits jealousy's **bond** move, as a deed against
    `loyalty`, once the witness memory is committed, so the move falls under the turn's cap;
  - `romance_consequences`: affection from deeds, and jealousy's affection and pair-regard costs. It writes **no
    bond**. It also handles endings by affection.
- **`CHANGE_WRITES`** lists, for each change, the sections it writes. `regard_changed` keeps writing only the relation
  row (the history lives there). The new changes are listed with their sections.

The party's rules move into `rules/party/` (`members.py`, `join.py`, `orders.py`, `deeds.py`, `help.py`, `upkeep.py`,
`growth.py`, `romance.py`), out of `rules/player/requests.py`.

## What the narrator is told

Who is active and who is waiting, and where. Each active companion's order, mood and committed reaction or
interjection this turn, with the leaning or trigger behind it. A join, leave, death or level with its reason. Never
a number, a leaning by name, or a secret. The claim check (Q-14 by subject) refuses a narration that says a companion
joined, left, approved, objected or died unless the turn committed it.

## Gates

- RPG Python suites; `test_mechanic_owners`; `architecture_lint` (AL013, AL018 to AL021 stay at 0).
- Playthrough suite (scripted model): the scenarios below.
- Published-world golden: the script's "I ask Liora Fen to join my party" is now a recruit ask. Step 1 checks that
  her willingness reaches **give** (4), and sets her profile in the bundle if it falls short (section 1). Members'
  health and levels change the fights. The diff is
  explained in the commit.
- Intent model gate (the reading changes): the recruit ask (`party` with a target, no `parting`), "come" (a waiting
  member rejoins), "guard Ines" (guard with a target), "shoot the archer" (a one-turn fight target), the `romance`
  reading (asking someone to court, to be together, to commit, and parting), and accepting a hireling's offer or an
  ultimatum's answer (cards, played as structured turns).
- Balance simulation: fight-length targets with a levelled party of 1, 2 and 3 (combat.md's level budget). Companion
  growth must not make the level-matched fight shorter than its target.
- Model gates (Haiku, low effort, per the owner's gate model): recruit lines (refusals give their reason, a price
  is never invented), reactions and interjections (in voice, claims committed), banter (no new facts, no secrets),
  the profile writer's leanings (the closed list only). Latency: reactions and interjections add no call; banter is
  one call at camp, off the turn's critical path.

## Scenarios (scripted model, RQ-0.3 suite)

1. A stranger with a stall refuses to join, and no card or check is offered. Days later, after the hero's gift (+2),
   the answer is **ask**: bringing their `favour_item` meets it, and they join (free with greed 3 or less).
2. A greedy guide joins as a hireling at their wage. A day unpaid brings a warning, and the next day they leave. A
   three-day journey pays the wage three times.
3. Paying a toll: a `law` member's bond +3 and a `daring` member's −4, and only one of them is quoted (the larger
   move). Finishing a yielded bandit ("finish him") costs a `mercy` member −4, and letting him go gives +3. Beaten and
   not told to finish him, he yields and is let go.
4. Bond falls into `strained` (one warning), then `leaving`: the companion goes home and can be asked again.
5. Attacking someone a companion shields, in front of them: they leave at once and cannot be asked for 30 days.
6. "Wait here" at the guild: they stay through a week's travel, heal, don't fight the hero's next fight, aren't put
   with the hero by routines, and rejoin with "come".
7. "Keep watch" at a wayside camp: a camp encounter starts with the party ready; without a watch, the foe acts first.
   A rest in a settlement rolls no camp encounter. With camp encounters off, the order menu has no "keep watch". In
   hardcore they can't be turned off.
8. "Scout ahead": the toll is seen first, and going around costs time and skips it.
9. A companion helps on a search check and the dice show "+1 Ines".
10. With "Companions can die" on, a member down at a fight's end gets the `mortal_wound` roll (1 in 5 after a win, 1
    in 2 after a flight or a loss). On a death, the gear the hero gave goes to the pack, and witnesses remember. A
    survivor left down in a flight is waiting at the fight's place. With it off (the default), a member brought to 0 is
    unconscious, takes no more turns, and comes round `wounded` at 1 health after a won fight, carried off after a
    flight. Rests heal at the wounded rate (`stakes`: half), and the wound takes two rests. In hardcore the setting
    can't be turned off.
11. Bond reaches `friend`: the personal story opens (game master, scripted). Its end writes a change and `stays`, and
    the hireling becomes a companion.
12. Two companions with opposite leanings snipe at camp and then ask the hero to choose.
13. An old campaign upgrades: its members become `companion`s with real health, pending picks and one trust store, and
    it plays on. Fights may differ.
14. A willing person (**give**) with greed 5 asks a wage, and a persuade check at +2 difficulty waives it. On **ask**,
    a met check brings them, but with greed 5 still at a wage, and no second check is offered.
15. A member who joins with trust 2 starts `strained` with no warning. A later drop into `strained` warns once.
16. A hireling reaches `friend`, offers to stay without pay, and the player keeps paying: no change, no offer again.
17. Joining a level-9 hero: level 8, with the three earned picks offered on the recruit card.
18. A member dies with a sword the hero gave and their own bow: the sword goes to the pack, and the bow is dropped
    where they fell.
19. A written personal story names a sister the game doesn't hold and doesn't propose: refused and asked again. One
    that proposes her: she is committed through `gm_invent`/`fold_invention` and can be met. The writer's input holds
    no secret.
20. Two triggers in a turn (a deed reaction and an arrival interjection): only the deed's speaker is told to the
    narrator.
21. An ultimatum left unanswered through a rest: the one who made it leaves.
22. Romance: a closed person turns away flirting; an open member climbs to `courting` only at bond `friend`; `together`
    needs a camp scene; an exclusive partner who sees the hero court another loses affection and bond, and a
    heartbroken member below `friend` leaves.
23. Affection: a new acquaintance starts at 0. A member joins, leaves and rejoins with affection unchanged. Joining's
    and fighting's bond moves add no affection; a deed's bond move of −4 takes 2.
24. Farming: three fights won in one day add affection +1 once. A day of a soft-spot flirt (+3), a camp talk (+2), a
    fight (+1), a gift (+2) and a personal story step (+3), 11 in all, stops at +8.
25. Exclusivity: an author's `exclusive: false` holds over the writer's; a profile with no value is exclusive; the card
    says so at `interested`.
26. Knowledge: a romance moved a stage in another town, with no witness, costs the exclusive partner nothing. Seen, it
    costs once, not again for a second witness. With both partners exclusive, each pays when they see it.
27. A partner dismissed while `together`: still `together`, no scenes, no stage past `courting` while outside;
    rejoining, the next rest may hold a pending scene.
28. A rest with a pending romance scene and a banter due: one call, the scene; no banter that rest.
29. An old campaign upgrades: every relation row has affection 0, stage `none` and no cooldown.
30. A deed on a talk turn (a deceive check): the member's reaction is a quote in the line writer's prose. A narration
    that quotes a second member is refused and asked again.
31. A bond drop from `at ease` straight into `leaving` in one turn: a warning, and they leave at the next turn's end
    only if still in `leaving`.
32. Persuading a companion five times in a day gives no trust.
33. Lowering the party size below the active count makes the last to join wait where they stand. In hardcore, raising
    it is refused.
34. Flirting with a `closed` person lands as a sore spot. With an `open` one, a soft spot adds affection +3, once a day.

## Build order

C. **Shared rules core**, before step 0 (owner, 2026-12-10). One module, `rules/rolls.py`, holds what every roll
   shares. Checks, the fight, foraging and exploration call it:
   - **One modifier formula**, `(score − 10) // 2`, which today is written twice (`progression.modifier`,
     `survival.attribute_modifier`). Rolls keep reading the effective score (worn points and effects). Level growth
     and spending points keep reading the hero's own score, by design (`survival.effective_attribute`).
   - **The d20**, with advantage or disadvantage. Today only the fight has disadvantage, for a parting blow.
   - **A body's penalties**, for any actor (the hero or a member), read in one place: conditions, fatigue and
     encumbrance. Today the fight reads fatigue for the hero only (`actor_id == "player"`), and each rule sums
     conditions itself.
   - **A roll's terms as named rows**: skill, attribute, gear, condition, fatigue, encumbrance, and from step 3 a
     helper ("+1 Ines"). The dice preview and the dice card show these rows (dice.md), so the preview and the
     resolved roll can't drift apart.

   **Part 1** changes nothing: each caller keeps its seed and its numbers, so every roll is the same and the golden
   is unchanged. **Part 2** applies Q-185: encumbrance on the body's checks, armour's `stealth_penalty` on `sneak`, and
   `check_penalty` no longer written, with the golden's diff explained. After that, steps 3
   and 4 add their terms (help, a member's need, level) to the core, not to each rule.
0. **Move** the party's rules into `rules/party/` with no change in behaviour (golden unchanged).
1. **Joining for real:** kinds, the recruit ask and card, story recruits, wages, `CompanionJoined.limit` (the size
   stays 3), leave reasons and going home. Document version and upgrade. **Built** (version 31): `rules/party/join.py`
   (the recruit subject through the disposition, the party's refusals and points, the consequence step for a met ask,
   a story recruit and `story_done`), `rules/party/upkeep.py` (the day tick: wages, a warning, `unpaid`), the hireling's
   wage on the party panel. Liora's profile is set in Aurelia's bundle (`lore-additions.json`'s `amend`, for owner
   review): warmth 5, caution 2 and an interest in guiding a party bring her willingness to 4, so the golden's line
   stays **give**. The hireling's offer to stay without pay comes with the bond (step 2), and the wages setting with
   the party settings (step 3).
2. **Bond:** the active/all accessor and its readers, `profile_extension` and leanings (writer and authoring), members
   as witnesses, deeds, tiers, the trust history, the cap and warning, reactions in the narration and the line,
   members' quotes limited, `breaking_deed`. Finishing a beaten person (Q-182). **Part one built** (version 32):
   `foundation/state/bond.py` (the tiers), `rules/party/members.active_members` (read by `routines.companions`) and
   `bond`, `rules/party/deeds.py` (the deed table, `party_deeds` after `people_memory.witnessed`, which now notes the
   members' `saw_attack` and `deed` memories), `RegardChanged` with `deed` and `leaning` and the relation row's
   history, `CompanionFlagged` and `CompanionKindChanged` (the offer taken up by asking the hireling to join, from the
   party card), the `joined` move, −3 for an unpaid day, no trust for persuading a member, a member's gift by their
   interests, and `leanings` on profiles (the profile writer, version 3). A seen attack on someone shielded closes
   asking for 30 days. **`profile_extension` built:** a person whose profile has no `leanings` (an older profile, or an
   author's that set none) is asked for them alone in the profile job (prompt `rpg.worlds_person_profile_extension`),
   kept for the world in `omnix_rpg_world_person_profile_extensions` (migration 0224) and folded as
   `ProfileExtended` beside the profile; an author's own values win. **Reactions built:** the turn's one reaction
   (the larger move) is committed as `PartyReacted` on the party (`reaction`, cleared on the next turn without one)
   and told as an outcome line ("Ines objects to what you just did."), which the narration's claim check holds the
   narrator to. The narrator is told the reacting member (`member_reaction`: who, approves or objects, never the
   leaning) to phrase as their marked quote; every other member is `quiet_members`, kept out of `quote_speakers` and
   refused by the validator (`quiet_member_quoted`) if quoted, so the block is asked for again. Deferred: on a talk
   turn the line writer writes before the consequence steps choose the reaction, so the `MEMBER:` field waits for a
   turn order that judges deeds first; the reaction reaches a talk turn as its committed line. Keeping an authored
   profile's leanings and temperament out of the narrator's lore context moves to step 7, with the bundles'
   re-authoring. **Q-182 built** (`rules/combat/yielded.py`): after a fight won, an attack naming someone who yielded
   finishes them (`PersonFinished`: dead, nowhere from then on, shown dead in the relationships list), seen as an
   attack by those present (`saw_killing` memories, bystanders' regard) and, where a watch is on duty, answered by it
   as a threat gone wrong is (`watch.called_watch`); the next turn that does anything else lets the rest go
   (`let_go`, before witnessing). Members judge `finished` (against `mercy`, `law`) and `spared` (for `mercy`), and
   finishing someone a member shields is a breaking deed. Each is settled once (`YieldedSettled`, on the fight's
   record). Step 2 is complete.
3. **On the road:** wait here and waiting members, the party size setting and a launch's extra members waiting, scout, help on checks, guard with a target, one-turn fight targets,
   needs as survival's bodies, real health, wounded and healing at rest, unconscious when down. Watch and camp encounters (Q-184).
   **Part one built** (version 33, `session/upgrades/party_road.py`): "wait here" leaves a member waiting where the
   hero is (`waiting_at`, `waiting_since` on the row), placed there by `routines.whereabouts` and outside the active
   count; asked there to come (or to join), they come back (`CompanionReturned`) if the party has room.
   `routines.companions` means every member again (talk, protection), and `routines.with_hero` the travelling ones,
   read by placement, witnessing, suggestions, the fight, rest and stakes. The size is the `party_size` setting
   (2 to 5, default 3; smaller is harder); lowering it below those travelling leaves the last to join waiting
   (`rules/party/waiting.overflow`, asked by the settings rule; refused in a fight), and a launch's members past it
   wait at the start. A waiting
   member rests at each day's start and loses 1 bond a day from the eighth (`party_upkeep`). The upgrade moves a
   `max_size` other than 3 into the settings and drops it. The rest of step 3 extends version 33 until it ships.
   **Part two built:** a member's calling is read from their role by a closed word table (`rules/callings.py`,
   not `help.py`; scouting and the camp watch read it too). Help on checks is a term on the dice (`checks._terms`):
   +1 for one travelling member at least at ease whose calling fits, +2 for two or more, never the check's own
   target. A guide helps only `recall_lore`, since no check reads travel or survival yet, and not by region. A
   member ordered to scout adds +1 to `search`. An order may name a second target (the intent prompt, version 13, and
   the reading's `second_target_id`, a person or a foe for an order): "guard Ines" sets `guards` on the row, which the
   fight reads before the hero; naming a living foe in a fight ("Dace, shoot the archer") sets `strike_at` for one
   turn, read by the fight's `_target_of` and cleared by the fight once struck (`CompanionOrdered` with `stance`
   `strike`, which keeps the standing order). Scouting ahead on a journey (`scout_ahead`) moves to part five, with the
   watch and camp encounters, as both change how a journey's encounter opens.
   **Part three built:** a member's health is their calling's (`fight.member_health`: the fight's calling numbers,
   +2 a level past the calling's own, at the hero's level less one, `member_level`), set on joining
   (`CompanionJoined.max_hp`) and at a launch; the version 33 upgrade gives older members (100 for everyone) the same
   share of it, one who had any keeping at least 1. A member brought to 0 "falls unconscious" and sits out the rest
   of the fight; when the fight ends, however it ends, they come round at 1 (`fight._come_round`), `wounded` after a
   win or a flight and battered after a loss, and not at all after a hardcore loss. A full rest gives the members
   resting with the hero the rest's share of their missing health (a room half, a camp a quarter), halved while
   wounded (`stakes.healing`), through `CompanionHpChanged`; a night cut short heals no member. The party card shows
   "Unconscious" at 0.
   **Part four built:** each member with the hero has a body (`needs` on the row: hunger, thirst, fatigue), written
   by one new change, `MemberNeedsChanged` (owned by survival; the table above planned the hero's needs change with a
   body id, but one change writes one section). `survival.elapse` carries the members along every stretch it runs, at
   the hero's rates (seeded fractions, `members_lived`), and never lets them stop it or die of it.
   `survival.provisions` feeds them from the pack after the hero, by the same rule (below warning by the stretch's
   end, the waterskin first), on a journey and, with `hero=False`, before each span of a turn's time in town, where
   the hero eats only by choice ("Dace eats Bread from your pack."); no well-fed meal or sickness for them. A rest
   eases their fatigue as the hero's (halved while one goes without). At their worst (critical) a member strikes at
   −1 and loses 1 bond each day (`party_upkeep`, `going_without`); a member waiting elsewhere is fed and rested
   where they wait at each day's start. They say so when it changes ("Dace is hungry and weary.", `members_said`),
   and the party card shows the words, never numbers.
   **Part five built** (step 3 complete): **keep watch** with camp encounters (Q-184). A camp turn in the wild
   (never in a settlement or a site's rooms) may be come upon after half the night (`resolution._camp_attacked`):
   one of the region's hostile wayside cards (`wayside.camp_due`), at half the road's hostile chance by the new
   `camp_encounters` setting (a danger row, on `_NEVER_SPARED`, fewer and more in the story and harsh presets).
   The half night gives its share of the rest. A member on watch rolls `watch_notice` (`callings.watch_notices`: a
   scout or a guard 80%, anyone else 50%): seen, the party is up and ready and the hero chooses first; else the band
   falls on them asleep and strikes first (`Opening(surprised=True)`). A camp's band asks no toll. Only camps turned
   into rest turns are rolled; a journey's own camps on the road are not (a later step). With no order menu yet,
   "keep watch" is still taken when camp encounters are off. **Scouting ahead** (`rules/party/scouting.py`): where a
   journey would meet a road's creature or a wayside card, a member scouting ahead rolls `scout_ahead` (a scout or a
   guide 70%, anyone else 40%). Spotted, it waits there (`EncounterSpotted` on the party: what, where, the road's
   minutes, where the journey set out). The hero may go on (the `wayside` reading `go_on`, or any journey on except
   back where they set out) and it starts as it would have; go around it (`go_around`, prompt version 14: a quarter
   of the road's time more, at least 10 minutes); or wait, and after an hour there it moves on (`scouting.moved_on`,
   a consequence step). The suggestions offer the three.
4. **Growth:** levels, companion paths, gear, Let them choose. Balance simulation.
   **Part one built (levels, document version 34):** each member row has a `level`, the hero's less one
   (`member_level`), set on joining, at a launch and by the version 34 upgrade (a row with one keeps it). When the
   hero rises, `rules/party/growth.levelled` brings every member up to the new mark (`CompanionLevelled`): their
   most health grows by the calling's table (+2 a level past the calling's own, so a level-3 fighter rises in
   health only from level 4) and what they have rises by as much; "Dace grows with you, to level 5." (nothing is said
   while they are away from the hero). In the fight a
   member strikes 1 truer for each 3 levels above the first (`MEMBER_HIT_EVERY`). The party card shows "Lv. N".
   **Part two built (companion paths):** at levels 3, 5, 7 and 9 a member has a pick waiting
   (`foundation/state/member_path.py`: worked out from their level and the picks they have taken, so one joining
   late has every earned pick waiting and nothing is stored until it is taken): +1 to hit, +2 most health (what they
   have rises with it, unless they are down), or +1 on the checks their calling helps with (offered only to a calling
   that helps on one). A pick is `CompanionPicked`, made on the hero's grow path as the choice
   `member:<npc_id>:<pick>` (`rules/party/paths.py`, through `progression.spend`; no hero points and no tree
   needed): from the party card's buttons, a suggestion card, or a reading (`LEVEL_CHOICES` carries the waiting
   picks; the prompt's words are unchanged). `member:<npc_id>:let` lets them choose: their first leaning held for
   that names an open pick (`LEANS_TO`), else their calling's, now and at each path level after (`choose_own`,
   picked as they level). The fight adds the hit picks; help on a check adds the check picks. The path is a numbers
   table in code for now; picks from the world's ability tree come with combat depth (step D).
   **Part three built (gear handed over):** the item rule (`hand_to_member`, `take_back`, `member_slot`) hands one of
   a carried thing to a member with the hero, as their `weapon`, `armour` or `trinket` (the hero's main hand, body
   and ring slots, and amulets and the like): `CompanionEquipped` moves it from the pack into the member's
   `inventory` (items and equipment, where `equipment_runtime` reads it) marked `owner: "hero"`, and the hero stops
   wearing it if none is left in the pack. Not a gift: no memory, no bond. What the slot held goes back to the pack
   if it was the hero's, else stays with them, put away. `CompanionGearReturned` takes the hero's back
   ("The Club is Dace's own." refuses theirs), and a member leaving gives back everything the hero lent
   (`CompanionLeft`; dying, in step 7, will too, and drop their own where they fall). A row with no `owner` is the
   member's own, so no upgrade marks old rows. The fight gives a member the better of their calling's armour and
   what they wear. On screen: "Hand to Dace" on a wearable thing in the pack, and the party card lists what each
   wears, with "Take back" on the hero's (the loadout actions `hand` and `take_back`, with the member as `target`).
   Not yet: gear read at the member's level and the fingerprint checks of gear-and-items.md's instances (the gear
   lane brings both when it merges after this one), and handing over by typed words (a reading change).
   **Part four built (the balance simulation; step 4 complete):** `scripts/rpg_party_balance.py` plays the fight rule
   with no database: a hero of level 4 to 6 (sword and mail) against Aurelia's creature of that level, beside 0 to 3
   members, grown (the hero's level less one, every pick a hit, mail handed over) or at level 1, 40 seeds each. The
   gate (`test_party_balance.py`): a grown party of 1 to 3 keeps the median at 3 rounds or more (measured 5/4/3,
   6/5/4, 8/6/5 for 1/2/3 members at levels 4/5/6), growth takes at most a round off, and never wins less. It also
   shows that every foe strikes only the hero, so one member takes all of the party's lost health: step D's foe
   tactics are what spread it, and its gate (no member takes most of the blows) replaces a strict test kept until
   then. The world-wide simulation (`rpg_balance_sim`, PostgreSQL) still plays the hero without a party.
D. **Combat depth**, after step 4, once fights with a levelled party have been played (combat.md, "Planned: combat
   depth"). It comes in this order:
   - targets: foe tactics chosen every turn, companion roles by calling, and one guard rule for both sides;
   - morale: creatures break and flee, and people surrender;
   - distance as engagement between a foe and a party member;
   - the balance simulation, with party make-up measures;
   - the intent model gate.

   Step D has its own document version.
5. **Voice:** interjections, camp confidences, banter, pair regard and "Her or me".
   **Part a built (document version 36):** `rules/party/pairs.py`. Each pair's regard lives in
   `party_state.pair_regard` (keyed by their ids in order); until a deed moves it, it is their leanings'. The deeds
   rule hands it each member's judgement of each deed they saw: +2 judged alike, -2 one approving and the other
   objecting (a member who judged nothing moves nothing). A pair already below -40 that the next deed splits opens
   "Her or me" (`UltimatumOpened`): three story cards (keep one, keep the other, refuse), answered as a party reading
   with the slot `ultimatum` (`keep` or `refuse`, intent prompt version 16); the rule decides who leaves
   (`UltimatumAnswered` and `CompanionLeft(reason="rival")`). A rest unanswered is a refusal; an ultimatum whose two
   are no longer both in the party closes. The upgrade gives existing pairs their leanings' regard.
   **Part b built:** `rules/party/voice.py`. With no deed's reaction, a member may interject: a pair's regard falling
   below -20 (kind 3), arriving at their home or a place they shield, someone they shield here, a need reaching its
   worst (kind 4); by kind, then whoever joined earliest. Each cause once (`remarked` on their row: a place once, a
   person or need once a day, the last 20 kept). The narrator gets `member_interjection` (one speaker, one reason);
   `PartyReacted` gains `about` and `remarked`. Kind 2 (a story decision their leanings judge) is not built.
   **Not built: the talk turn's `MEMBER:` field.** The line writer is called before the deeds rule judges the turn,
   so no code can know the member's reaction when the line is written. On a talk turn the reaction is committed and
   told as the game's line ("Ines objects to what you just did.") and the member stays quiet in the answer.
   **Part d built (banter):** a setting, `banter` ("Companion talk", off/fewer/normal/more, default normal). At a full
   rest, or a move of an hour or more (a journey's end), with no reaction or interjection that turn, a seeded roll at
   50% of the setting chooses the pair whose regard is furthest from even, and the narrator is told
   `member_banter`: the two, their tone (snipe below -20, easy above 20) and the deed that last split them
   (`party_state.pair_split`). **It rides the narration call**, as reactions do, rather than a separate camp call:
   no added latency, and the narration's checks (quiet members, quotes by those here, claims) already hold it. Both
   may be quoted; the hero is never quoted. A romance scene taking the occasion first waits for step 8.
   **Since ambient talk (ambient-talk.md, 7; Q-439)** banter is no longer told to the narrator: the conversation
   step makes the committed banter a `pair` thread under "Around you", and both members stay quiet in the scene.
   Camp confidences need nothing new (section 7).
6. **Their own story:** personal stories, written and authored, and the arc writer's view of them (Q-146).
   **Built** (`rules/party/stories.py`, a step of the turn's end before witnessing). The first active member at
   `friend` without a story gets one, one at a time across the party, never in a fight and never on a turn that noted
   a lead or made an offer of its own. An author's comes first: a person's `personal_story` names one of the world's
   quests, offered as theirs (`QuestOffered` with `personal_of`) even where stories are off, and never offered in
   ordinary talk before then. Otherwise the rule notes a lead of kind `personal`, and the story job writes it from the
   member's public profile (description, bio, wants, values, interests, unhidden goals, those they shield, through
   `for_the_model`; never a leaning or a secret), with the ask in the data, so the story prompt's text and version are
   unchanged. `fold_story` makes it theirs (`personal_of`), one chapter, and keeps an ending's `member:
   "stays_behind"`. A lead whose job failed is tried again on a later day. Under way, it counts toward no limit
   (`limits.under_way`, and `accept_quest` takes one with two stories under way). Each step seen through is +5
   (`personal_step`, inside the turn's cap); completion is +10 (`personal_story`, outside it), then they stay, a
   hireling offers to stay without pay, or an ending's `stays_behind` sends them home with `their_story`. An author's
   quest may say `member: "stays_behind"` on itself. The arc writer's act call is told the open story's public row
   (`PERSONAL`) and may weave it in. **Differences from section 7:** a written story has the story package's 3 to 5
   stages, not 2 to 4; no `PersonalStoryOpened` change was needed (the lead's kind and the quest's `personal_of`
   carry it); the ending's Q-109 change is the package's own effects (whereabouts, standing, a quest opened), not
   checked for presence. The relationship and past-event facts (EV-1) need nothing new: the package's facts and
   knowledge are those.
7. **Stakes:** death by the `mortal_wound` roll (the setting, off by default and locked on in hardcore). World Forge editor fields (`recruitable`, `leanings`,
   `personal_story`, `joins` on ways). Bundle content for Aurelia (Liora), Vesper-9 (Ines Okoro) and the starter town,
   for owner review.
   **Part 1 built (death):** the setting `companion_deaths` ("Companions can die", off/on, default off, in the party
   group). In hardcore it reads on whatever is kept, and turning it off is refused (`_NEVER_SPARED`). Where it is on,
   `fight._come_round` rolls a seeded d10 named `mortal_wound` for each member down when a fight ends, shown as a die
   ("Mortal wound · name", lives on 3+ after a win, 6+ after a flight or a loss). One who fails it dies
   (`CompanionDied`: they leave the party as a leaver does, so what the hero lent comes back to the pack and their
   own goes with them, and they are dead in the world). One who lives through a flight waits at the fight's place
   (`CompanionOrdered` stay); the rest come round as before. Those with the hero and those there remember it
   (`saw_death`, importance 5), and the dead member's open personal story closes as failed. A hardcore loss rolls
   nothing: the campaign ends.
   **Part 2 built (World Forge fields):** the character form (`RpgEntityPlayFields`) writes "Joins the party" (when
   asked, only through a story, never: `recruitable`), "Their own story" (`personal_story`, a quest id), and a written
   profile's leanings (at most three, each for or against; a character without a written profile is told the game
   writes them in play, since a profile is kept only whole). Both fields now reach play (`lore_sections._character`,
   `published_world_setup`), and publication checks them: `play_section_bad_recruitable` for a value the rules don't
   know, `play_section_unknown_quest` for a story that names no quest of the world. A way's `joins` stays in the
   quest's JSON with its other marks (no form edits ways' marks); `marks_problem` already checks it.
8. **Romance**, a separate milestone, started only once steps 0 to 7 are built and played: romance depends on bond,
   deeds, memory, the camp call and personal stories, and building it on moving ground would make it hard to debug.
   Profile fields (`romance`, `exclusive`), affection and its caps, stages, the `romance` reading, the camp call's
   choice, scenes, learning of another romance, a partner outside the party, endings, the setting, the romance
   upgrade. Family follows in its own note (Q-181). Started 2026-12-10 at the owner's word, before steps 0 to 7 were
   played, in three parts. **Part a, built:** the setting, the profile fields (the full profile and the extension job
   ask for them; World Forge sets them), the disposition's sore spot for a closed or taken person, the relation row's
   affection and romance (`foundation/state/affection.py`, version 37 and its upgrade), and affection's sources and
   caps (`rules/party/romance.py`, a consequence step after `party_deeds`). A camp conversation is read as any
   conversation with a member at `friend`, and a flirt that lands neither way from the exchange's `manner`. Someone
   whose profile has no `romance` yet is read as open. **Part b, built:** the stages (`interested` by itself at 20
   and gone below it; `courting` and `committed` by the `romance` reading's `ask`, a slot of the party reading, prompt
   `rpg.turn_intent.readings` v17, planned as the `romance` mechanic), "not yet" with its reason, the hero's `part`,
   their ending by affection or a breaking deed, heartbreak leaving and the 30 days' wait. `interested` with no
   ending is not a romance: falling below 20 returns it to `none` without a cooldown. A vow's "no story can exist"
   reads the game master's stories switch and the person's `personal_story`. **Part c, built:** the camp call's choice (a pending scene, or `together` with its own scene, at a rest or
   a journey's end, before banter; `RomanceScene`, and the scene told to the narrator as the turn's one party
   speaker, `member_romance`), learning of another romance by witnessing (a flirt, a stage moved, a scene, seen by
   an exclusive partner there; a `saw_romance` memory, paid once per thing), the card's line from `interested` on,
   and what the line writer (`between_them_and_the_hero`, dialogue prompt v26) and the narrator (`member_romances`)
   are told, in words. Two departures from the text above: jealousy's bond move is emitted by `romance_consequences`
   (under the turn's cap, as `party_deeds` caps), because a witnessed scene is chosen after `party_deeds`; and the
   narrator's claim check for a stage, vow or break has no rule of its own yet (the writer is told not to claim
   one; a wording check would misread). Interjections that carry a flirt back (section 8, kind 3) are left to the
   line writer, who is told the stage.

**Review fixes (2026-12-10).** After the agent reviews of steps C to 8 and D:
- In a fight no member is made to wait, dismissed, chosen between or courted. "Wait here", the party and romance
  readings, and a smaller party size are refused until the fight is over. Before this, a member who left the
  fight's party kept fighting unseen, and their wounds were never written.
- A waiting member is still in the party. An ultimatum stays open while one of the two waits. A member left waiting
  until they reach `leaving` is warned ("tiring of waiting") and leaves at a later turn, as an active member would.
- A wayside stranger who joined the party stays in the world when the encounter ends. A band member who surrendered
  when their nerve broke is spared, like one beaten down (Q-182).
- A personal story whose member left holds no one else's back. A member who put away one of their own isn't handed
  another of the same.
- The version 32 upgrade hides a member's number on the relationships list.
- Romance:
  - A stage and its scene are one thing seen, and a romance begun again is a new one.
  - Jealousy's bond moves count toward heartbreak and bring warnings or leaving. Parting needs `courting` or more.
  - A stage held by someone since found closed or taken goes quietly.
  - An extension fills an authored field that isn't valid.
  - Launched relation rows carry affection and a romance.

Each step ships with its scenarios and the focused tests. Steps 1, 2 and 6 run the full RPG gate, and so do step C's
part 2 and step D.

## Since the improvements after Vesper-9 (2026-12-24)

- **Food and water come round to everybody** (`rules/survival.py`): over each stretch of time the hero and the members
  with them eat and drink from one pack, each when they need to, and a member is not left thirsty beside a full skin.
- **Running short is said in time** (`rules/party/supplies.py`): once when food or water is low for the party, and once
  when it is gone. It is said again only after the party has filled up past the mark. A hero alone is told nothing: the
  needs on their own sheet say it.

## Out of scope

Family: partnership beyond `committed`, a home, children (Q-181, its own note after romance). Errands where a
companion goes off alone on a task (Q-173, a later version). Commanding every
companion's every move in a fight. Companions in group calls (live voice). Animal companions and mounts. Companions
from other campaigns.

## Open questions

None. Family (Q-181) will raise its own in its note.

## The test of success

A player who has played 20 hours could tell a friend about each of their companions: why they joined, what they
think of the hero and why, one time they disagreed, and how they changed. None of it was a canned line, and every
bit of it came from something that happened in that campaign.

# Real people: everyone is someone, and nobody helps a stranger for nothing

Status: **plan, 2026-12-08, second revision.** The owner decided the direction as Q-131 to Q-134. The first revision
took a review the owner forwarded (`real-people - review.md`). This one takes an agent's review against the code
(2026-12-08), which found that the first numbers refused nearly everyone, that the default it relied on never
applies, and that a turn had no way to pay or to aim a check at an ask. The agent reviewed it in four rounds and was
satisfied on the fourth, with every finding taken. The owner then decided the details as Q-135 to Q-141 (below).
Q-137 added new design (a threat that goes wrong), which the agent reviewed in two more rounds and was satisfied
with. A second forwarded review (2026-12-08) was then taken: which met ask is granted when there are several, what a
met ask guarantees, `needs` refused without a `talk` condition, the writers' `gives` and way `weight`, and proof as a
condition. A third forwarded review (2026-12-08) followed and was taken the same way: a made
person's identity kept with the world, one stored profile per person, an ask's four states with paying and checks
only on an open one, a new ask after one lapses, the order a decision is made in, and what the narrator may claim.
The owner then accepted Q-142 and Q-143 as that review refined them: interests and the people a person
shields enter willingness, and an arrangement is not a referral. The agent then traced every path of an ask against the code (round 7, not
satisfied) and found an ask could outlive its step, a waiting way could block a person's other steps, and the order
of a decision contradicted what a met ask guarantees. All fifteen findings were taken, and round 8 was satisfied;
its two closing notes and four nits are taken too.

**Built (2026-12-09, committed on branch rpg-wizard-choices with the play-screen work):** version 1 and version 2's first four steps.
Profiles (the authored field, the world's store, migration 0221, the profile writer `rpg.worlds_person_profile.system`
and the population prompt's, `PersonProfiled`, document version 29, the card's closed "What they're like");
the person-first line prompt (v23) and the closed errand leaks; the disposition (`rules/dialogue/disposition.py`),
asks (`rules/dialogue/asks.py`), the `pay` reading, aimed checks, the consequence step, the ask card, and the
publication and fold checks on marks for authored worlds and the game master's packages (whose writers are told the
marks); version 2's buying first and favours, the hero's manner (the reading's `manner` slot, soft and sore spots,
`MannerLanded`), `state_of_mind`, and a threat that goes wrong (`rules/dialogue/threats.py`: attack, the watch (`rules/crime/watch.py`) and its
fine, `ConversationEnded`, `ThreatAnswered`, remembered). Vesper-9's content is in its bundle (Pell's fact about the
body, Oren's frame as an item at 6 silver with Brother Static's referral, Mara's and Tamsin's work in Borrowed Face),
for owner review. Not built: World Forge's editor fields for profiles and marks, a watch for the bundled worlds
(Vesper-9 has no guards among its people; Aurelia and the starter town are not marked yet), the older worlds' marks
job (Q-141, after version 1 is proven on the bundled worlds), the dice roll's warning (the dice are on another branch),
the model gates, the narrator's claim ledger for asks (section on what the narrator may claim: the line check
already refuses a withheld fact as it refuses a secret, but the narration's ledger does not yet name `AskGranted`),
"busy" for anyone but a seller at their stall (a routine step has no mark for being at work). Reviewed by an agent (round 1: 18 findings; fixed: the wrong-price check reading
every amount the plan gives, `aim` falling back to the one open ask and its question counting only askable subjects,
package shields and fact `concerns` resolved by key, the `profiles` stamp set by the writers' code, any check on a
person refused for the day after a failed threat, the fine said in coins, asks read in a fixed order and granted by
`met_at` then id, buying matched by the seller's id, the referral told to the line writer, a refused profile asked
again once with its reason, an authored profile checked against every secret of the world, the ask card's buttons
playing their readings as cards, and, found on the way, a package fact's price kept by value). Round 2: 6 findings,
all fixed: a profile kept for the world never names one campaign's invented ids (the writer is offered the world's
own, and a campaign folds a profile without the ids it lacks); a check naming one of the person's subjects that
can't be asked for is a plain check, never aimed at their other ask; the wrong-price check reads the whole plan and
the scene, only where a price is at stake, and passes "not one copper less"; buying other wares never stands in for
an item's own price; after a failed threat the card offers no check and says why; and tests for the named cases of
Tamsin and Juno, paying and buying on a closed day, and a profile read in a second campaign. Round 3: 4 findings,
all fixed: an amount only heard (the hero's offer, the scene's earlier lines) stands only beside a price the plan
sets, so a line can turn an offer down but not take it or repeat a price it made up; a refusal and a brush-off set no
price either; the amount check reads plurals and the teens, and "no nine silver, no talk" as a demand; and a profile
kept for the world that a campaign would refuse is not offered to it again. Round 4: the stricter check called a
refusal's "keep your ten silver" a wrong price; where the plan sets no price, an amount the person heard now stands,
and "why not ten silver?", "no matter how you ask" and "two silver rings" (the metal) are read rightly. A seller's
total for a quantity, or a price each worked out from a past trade, is still asked for again once (the retry names
the listed price); that is by design. Round 5: SATISFIED. Its small notes, left as they are: where no price is set (a
refusal), a line may still take the hero's offer in words, though nothing moves and the withheld fact stays withheld;
"not for ten silver, not for twenty silver" with twenty never heard costs a retry; "twenty-five" is read as "five".
A real run on Vesper-9 (2026-12-09, two campaigns, the game's calls on Claude Haiku at low effort) found two faults,
both fixed (committed with the review's fixes below, on rpg-wizard-choices): Pell, paid by a purchase, asked for the same toll again on the line that granted it (a
line that gives what was met is now price-checked, and a price only heard before doesn't stand on it; line prompt v24,
its price retry v2), and "buy eight copper's worth" passed for 1 silver, 8 copper (a price is read whole: coins named
together are one amount). After the fix, paid in coin, Pell told the bench at once, though on the first try, so
the run did not exercise either check. A review of the run then found, and these were fixed too: "a silver and
eight coppers" (Pell's own words) refused once a price was read whole, so "a" and "an" are now read as one (the
metal still excluded: "a silver locket"); every road-encounter choice answering with a 500, because the turn's
outcome named no action type for the `wayside` mechanic (a test now holds every mechanic to those tables); the
REPLIES line offering Dex "I'll pay the toll", Pell's toll already paid (a reply offers coin only for what the
speaker prices on that line, at its price); a line's action handing the speaker a thing of the story (Mara
lifting the coldcase: the prompt now keeps their hands to their own things); and Pell's fact saying "Kestrel" as if
a person (it now says Kestrel Dynamics' security). The full RPG suites and the playthrough have not been run on
these fixes. Settle with the owner: whether Tamsin's trace needs a proof the hero can't talk past (as built,
it doesn't), and whether her curiosity is one of her goals (as built, it isn't).

The governing rule does not change: **deterministic code decides what happens, and the model proposes and phrases**
(roadmap §4, §7).

The people of a world should behave like people, not like services attached to quest steps. They have histories,
interests, values, worries and boundaries, and their job is part of who they are, not all of it. A person might help
because they are curious, sympathetic, indebted or loyal. Another might ask for payment, want convincing, or refuse.
The aim is not to make every exchange a transaction: people can be generous and kind. It is to make help that matters
believable for this person, here, now.

## Where it comes from today

A review of a Vesper-9 playthrough (2026-12-08, campaign `rpg_K_uVPgOqpl3j3lEv`) found:
- **Everyone serves.** Pell, a kiosk seller, told a stranger about a body and a coldcase, for nothing. Oren settled
  "your frame business" with no price and no handover. Tamsin ran a forensic trace for a man she had just met.
- **Everyone steers toward the objective.** Five of 14 lines sent the hero to the next quest step. One came from an
  inspector who had never met them.
- **Roles, not people.** "I'm Juno Rask, and I coordinate the strike for the Red Knives." Stock lists of wares. One
  trait (Tamsin's kitchen talk) in every sentence in place of a personality.
- **No continuity.** Tamsin asked the hero for something "a copy wouldn't think to season in". The hero ignored it,
  and she ran the trace anyway.

The causes, checked in the code:
- **Every fact is shared freely unless its author said otherwise.** `KnowledgeFact.shares` defaults to `freely`
  (`genesis/worlds/world_play_sections.py`), and every fact in the bundled worlds says `freely`.
- **The person is handed the hero's errands.** `heros_quests` gives a speaker every quest of the hero's that touches
  their place (`rules/dialogue/plan.py`, `_hero_quests`), and the prompt says to point to them. `just_happened` sends
  the last quest notices ("Next: get a clean licence frame from Oren Pike") to whoever speaks next
  (`rules/dialogue/scene.py`). Pell's line about the body came from these, not from a fact of his own.
- **Words complete a quest step.** A `talk` condition holds on any exchange with the right person
  (`rules/quest/progress.py`). Vesper's "see Oren" step is reach and talk: no frame, no price.
- **A stranger is neutral, and neutral helps.** The stance comes from trust alone.
- **The prompt puts the job first.** "Share what may_reveal holds", "offer what offers_quest… hold", "point to
  heros_quests" (`session/turn/dialogue.py`, prompt `rpg.ai_compact_dialogue.plan` v22).

## What the player experiences

The same afternoon at Black Rain Station, played again:
- **Pell (greedy, chatty, nervous of Kestrel)** is happy to talk about rain, trains and his socks. Asked about a
  body, he goes quiet, glances at the fare screen and names a price for what he saw. A card shows what he wants: 4
  silver, or convince him. The hero pays, and asks again: Pell, counting the coins, mutters which bench the cleaners
  kept away from.
- **Oren (genial, mercenary)** has a clean licence frame, and it costs what it costs. Brother Static sent the hero, so
  Oren doesn't ask who they are. The hero buys it, or talks him into parting with it.
- **Tamsin (wry, careful, proud of her craft)** enjoys the flirting and gives nothing for it. She won't run a trace
  on her own equipment for a stranger until she's convinced. If the hero changes the subject, she talks about what she
  can share. She does not run the trace.
- **Nadi (dogged, short of allies)** tells the hero about the body without an ask: it is her own case, and she needs
  someone to act on it.
- **Juno (blunt, busy, wary of strangers)** gives directions in a sentence, because directions cost nothing. Ask her
  about the Red Knives' plans and she wants convincing.

People also have lives beyond the hero's objective. They bring up their own worries, ask the hero things, and don't
know the hero's errands unless they were part of them. A player who wants to look ahead can open a hidden section on
a person's card (Q-134).

## Owner decisions

| ID | Decision |
|----|----------|
| Q-131 | What a person does for the hero comes from their personality and interests, not from a fixed default. Every person has a bio and a personality. Where a world doesn't provide them, they are generated. |
| Q-132 | What a person asks in return can be coin, a check (persuade, intimidate, deceive), buying something first, a favour, or a refusal. A favour is a condition (do this, then come back), not a quest of its own. |
| Q-133 | A quest step that needs someone's help or hands something over goes through what that person asks, by default. An author can mark a step as arranged in advance. |
| Q-134 | A person's personality is hidden from the player by default. The person's card has a hidden section the player may open to see it. |

Key point (owner, 2026-12-08): characters behave like real people.

All four stand. The plan builds them in two versions (Build order). Version 1 has coin and checks. Buying first,
favours, how the hero's manner lands, and threats that go wrong come in version 2.

Decided on the details (owner, 2026-12-08, after the agent's review):

| ID | Decision |
|----|----------|
| Q-135 | An open ask shows on screen: a "What Pell wants" card with the price, a Pay button, and "or convince him". |
| Q-136 | A generated profile is the world's: every campaign of the install meets the same Pell, as with made people (Q-27). |
| Q-137 | A threatened person may attack the hero or call the guard, by their temperament (section 4). It follows only from an intimidate check that fails outright. It is the same in a hardcore campaign, with the warning; and a failed threat closes persuading, threatening and deceiving that person until the next day, while paying still works (both confirmed 2026-12-08). |
| Q-138 | Companions make no asks of the hero: they help as friends. Their temperament still shapes how they talk. |
| Q-139 | The speaker's line does not propose asks of its own in version 1. Looked at again after the dialogue benchmark. |
| Q-140 | A check may get a quest item without paying, so an empty purse never blocks the story. Ordinary wares always cost their price. |
| Q-141 | Older World Forge worlds and catalog worlds get their marks from a model job (a proposal, checked by code), after version 1 is proven on the bundled worlds. Until then they keep today's behaviour, with the new prompt. |
| Q-142 | Interests and the people a person shields enter willingness. An interest that matches a subject's topics adds 1. Up to three people, groups or places, named by id, are shielded: a subject that concerns one of them takes 2 away, once per subject however many match. Values stay in the talk only. |
| Q-143 | An arrangement is not a referral. `arranged: true` means the person was told in advance to do it: they give with no ask, and an arranged item needs no price. `sent_by` is a referral: +3 and checks one step easier, and the ask and the price stand. Neither gets past a hard limit or any other condition of the way (a proof, a possession). |

## Rules (deterministic; the model proposes, code decides)

### 1. Everyone is someone: a bio and a personality (Q-131)

Each person has a **profile**, kept apart from their secrets and from live campaign state.

- **`bio`:** two to four sentences about who they are apart from the job: where they come from, what happened to
  them, whom they love or resent. ("Pell came up from the Sumps after the flood took his sister's flat. He sends her
  half of what he makes and trusts nobody in a uniform.")
- **`temperament`:** five traits, each 1 to 5, which the rules read:
  - **warmth:** how they take a stranger (1 cold, 5 open);
  - **caution:** how much they need before they trust or risk anything (1 reckless, 5 guarded);
  - **greed:** how much money matters to them;
  - **candour:** how plainly they speak (1 evasive, 5 straight). It does not stop them lying;
  - **temper:** how fast rudeness, pushing or a threat turns them (1 unflappable, 5 explosive).
- **`interests`** (up to three): what draws their attention, each a short topic phrase ("old recording gear",
  "rail gossip"). They colour the talk, and the rules read them (Q-142): a subject whose topics match one adds 1 to
  willingness, by the comparison goals already use (`_goal_topics`: two authored texts, no line of the player's, no
  model at run time).
- **`values`** (up to three): what they hold to. They colour the talk only. Whether telling something betrays a
  value can't be read from its words: someone who values justice may be keener to tell of a crime, not less.
- **`shields`** (up to three): the people, groups or places of the world they protect (a sister, their own side),
  by id, which code checks exist. A subject that concerns one of them takes 2 away (Q-142, section 2).
- **`manner`:** one line on how their temperament shows when they talk ("talks fast, sells while he talks, drops his
  voice near uniforms"). It sits beside the world's `speech_style`, which stays as written.
- **`wants`:** what they want now, in a line. It is never drawn from a goal the world marks hidden. A made person's
  comes with their goals, per campaign (below).

The world's own `personality`, `speech_style`, `values` and `public_goal` stay authoritative. A generated field adds
to them and never contradicts them.

**Where profiles come from.**
- **Authored people.** World Forge's person editor gains the fields. Bundles carry them in the world's people.
- **Authored people without a profile** (all three bundled worlds today, and older World Forge worlds). A job writes
  the missing parts from the person's public canon (`for_the_model`: no secret). It runs per world and install, when a
  campaign of the world first starts or loads. Profiles are stored with the world, outside any campaign, like made
  people and item descriptions, and are never exported. Claude drafts the bundled worlds' profiles. They ship in the
  bundles once the owner has reviewed them (Q-99's way).
- **Made people** (`population.md`). Who a person is stays the same in every campaign, and what happens to them is
  the campaign's own:
  - **identity, the world's:** bio, temperament, manner, interests and values. The population call writes them with
    the person, and they come into a campaign with the person, in the population proposal that brings them;
  - **circumstances, the campaign's:** goals, secrets, what they know, and what they want now. `gm_deepen` writes
    them when the hero gets involved with the person, as it writes goals and secrets now.

  So a made person stays light until engaged in what they know and want, not in who they are. Made people already
  stored in an install have no profile: the profile job covers them, and until then they are read at 3.
- **People the game master invents** (story quests, acts) carry a profile in their package. The new writers stamp
  their packages with a marker (`profiles: 1`), and the fold refuses a stamped package whose new person has no profile.
  A package without the stamp was written before the upgrade, and folds as it was written.

**A person without a profile yet** (the job hasn't finished, or failed) is read with every trait at 3. Nothing is
recorded for them, so the real profile takes over when it arrives. A failed profile is asked for again with the
reason, as dialogue lines are.

**One profile per person.** The world's store keeps one row per workspace, world and person, as the
item-description store does (0220). A job claims the row as `pending`, then writes it `ready` with the profile, or
`failed` with the reason, which is tried again. A `ready` row is never replaced. Two campaigns of a world starting
together claim the same row, one job writes it, and both read what it wrote.

**A campaign keeps the person it met.** A profile the author wrote is in the campaign's world model from its launch,
and is read from there with no copy. For generated profiles: when a campaign is created, the people of its opening
scene who have a profile in the world's store get it written into the campaign before its first save, so the first
conversation already has them. After that, when a turn is saved, a job looks at the people present. For each one who
has a profile in the world's store and none in the campaign, it records a `person_profile` proposal, as the population
job records its people. The next turn folds it in (`PersonProfiled`), so a replay folds it from the turn's record,
and loading a campaign never reads the world's store. From then on the world's store never changes them. So a
person's profile arrives once, whole, replacing the plain defaults. Deepening a made person adds their circumstances
(`PersonDeepened`, as now), never their profile.

That one change is deliberate. A person met before their profile arrived was read at 3, and may answer differently
once it lands: an ask already open keeps its terms, and anything asked later is read from the real profile. A
person's profile is recorded once, and a second `PersonProfiled` is refused, so it survives saving and loading and can't repeat.
The window is the profile job's running time on a world's first campaign, and the opening scene's people are never
in it.

**Checks:**
- traits in range;
- lengths capped;
- no secret of the person or the world named in any field, by the same check as a line's;
- world text is untrusted data in the prompt.

Secrets can arrive after a profile (`gm_deepen`, a story's truth). So profile text is filtered again each time it is
read, for the prompt and for the card, by the checks that keep secrets out of lines (`sayable`, `for_the_model`).

### 2. What they'll do for the hero: the disposition (Q-131, Q-132)

A new pure module, `rules/dialogue/disposition.py`, decides what a person does when the hero asks them for something
that costs them. It applies only to content that is marked as costing something:

- **A fact with a `weight`.** A `freely` fact may carry `weight`, 2 to 5: how much telling it costs the person
  (2 awkward, 3 risky, 4 dangerous, 5 could ruin them). No `weight` means 1: told as now. A fact marked `hook` is
  never weighed, because story leads depend on it being told (`rules/quest/leads.py`).
- **A quest way with `needs`** (section 3).

The author's own terms stay as written:
- a `for_price` fact is always an ask at the author's price, and can now be bought (the `pay` reading, below);
- a `when_trusted` fact is shared at its `trust_needed`, as now;
- a `never` fact is never shared in conversation.

**Unmarked worlds play as today** in what people give. They still get the person-first prompt and the closed errand
leaks (section 4). The bundled worlds get their marks from Claude, for owner review (section 3). World Forge's
generation writes marks for the worlds it makes from now on. Older worlds get theirs from a model job after
version 1 (Q-141).

**One disposition per subject.** The turn's reading already resolves what a line is about: fact topics, and a quest
step (`slots.topics`, `slots.step`). The plan works out a disposition for each weighed fact and each gated way the
line touches. What resolves to nothing gives nothing.

**Their own business is never weighed.** A person's own quest (the one they give) and its briefing are told as now:
Nadi needs the hero to know.

**A companion makes no asks** (Q-138). Someone travelling with the hero tells and does what they can, as a friend.
Their temperament still shapes how they say it.

**Willingness**, from the campaign only. No number from the model enters it:

| Input | Points |
|-------|--------|
| warmth − caution | −4 to +4 |
| trust in the hero: below 0, 0–24, 25–49, 50–74, 75 and up | −2, 0, +1, +2, +3 |
| the hero's standing with their faction: wary or hostile, neutral, respected or trusted | −1, 0, +1 |
| the subject shares a topic with one of their goals (`_goal_topics`) | +2 |
| the subject's topics match one of their interests (Q-142) | +1 |
| the subject concerns someone or something they shield (Q-142), once however many match | −2 |
| an escalated pressure on their place | −1 |
| the hero's manner today (version 2, section 4) | −3 to +3 |

**The answer:**

| Answer | When | What it means |
|--------|------|---------------|
| `gives` | willingness ≥ weight + 2 | they tell it, or do it, without an ask |
| `asks` | weight − 6 < willingness < weight + 2 | they name what they want first |
| `refuses` | willingness ≤ weight − 6, for a fact only | they won't. They say that trust would change it |

- A way with `needs` is never refused: its lowest answer is `asks`, so a quest never stops on a temperament.
- A refusal ends when trust lifts willingness into `asks`.
- Weight 1 is told as today, by anyone, whatever their temperament or trust. So are `hook` facts and a person's own
  business. Only marked content is ever asked for or refused.
- An open ask stands if willingness later falls: the person keeps to the terms they named.

**The order of a decision.** Each subject is settled by the first of these that applies:
1. **a met ask** on it is granted (step 2 of how a turn meets an ask, below). It needs only the person present: a
   conversation ended for the day still grants it (section 4);
2. **a conversation ended for the day** (section 4, version 2): a brush-off, and nothing else is worked out. No fact
   is told and no ask is made;
3. **the author's limits:** a `never` fact is refused, and a `when_trusted` fact below its trust is refused, as today,
   even if it was told before (`rules/dialogue/plan.py` withholds it again once trust falls);
4. **a companion** gives (Q-138), with no ask, `for_price` facts included;
5. **a weighed or `for_price` fact this person has already told the hero** is told again, with no ask
   (`dialogue.known_facts`, as the plan reads it now). Such a fact is never charged for twice, whether it was paid
   for or first given freely;
6. **a `for_price` fact** asks its author's price, at any willingness, and is never given free or refused. A check on
   its ask is a plain check and meets nothing;
7. **whether they can:** the person is present and not gone (`void`, below), and an `item` way's item is one the
   world has;
8. **an arrangement** (`arranged: true`, Q-143): they give, with no ask. It is a fixed mark of the world's revision,
   so no ask is ever made on an arranged way;
9. **an open ask** on the subject keeps its terms, unless willingness now reaches `gives`: then it closes as
   `not_needed`, and they give;
10. **willingness,** and the answer above;
11. **what they ask.**

A high willingness never gets past steps 2, 3, 6 and 7, and neither does an arrangement. Nothing in this order gets past a
condition of the way's own, which the quest rule judges after (section 3).

**The named cases, worked** (a stranger: trust 0, neutral faction). The unit tests assert this table:

| Person | Warmth, caution | Subject, weight | Willingness | Answer |
|--------|-----------------|-----------------|-------------|--------|
| Pell | 4, 4 | what he saw of the body, 3 | 0 | asks |
| Tamsin | 3, 4 | run the trace (`needs: work`), 2 | −1 | asks |
| Juno | 2, 4 | directions, 1 | | told, as today |
| Juno | 2, 4 | the Red Knives' plans, 3 | −2 | asks |
| Nadi | 3, 3 | her own case | | told (her own business) |
| A cold clerk | 1, 5 | a risky fact, 3 | −4 | refuses; at trust 50, −2: asks |
| No profile yet | 3, 3 | weight 2 or 3 | 0 | asks |
| A friend (trust 75) | 4, 2 | weight 3 | 5 | gives |

**What a subject concerns** is named by id, never read from its words. A weighed fact may carry `concerns`: up to
three ids of the world's people, groups or places it is about, which code checks exist. A gated way concerns the
ids in its own `concerns`. A shield counts only on an id the subject names: a fact that concerns a person does not
concern their group, and a mention in the fact's text counts for nothing. A subject with no `concerns` touches no
shield.

**The weight of a way** is its own optional `weight` (2 to 5), else by its `needs`: `information` 2, `work` 2,
`access` 3, `item` 3.

**What they ask** (Q-132). Version 1 has two ways:
- **Coin.** For a fact, only when greed ≥ 2. For a quest way, always, so no way is check-only. The amount is the
  world's price for a meal, times the weight, times greed / 3, rounded up, and never less than 1 copper. The meal's
  price is `median_meal` (`rules/pricing.py`), which staples are already priced from: the middle of the
  world's own meal offers, or 6 copper where it has none. It is worked in copper and shown in the world's coins. An `item` way asks the item's `price` instead (section 3). The amount is fixed when the ask
  is made.
- **A check,** always, except for a `for_price` fact, which is coin only at its author's price. The player chooses
  persuade, intimidate or deceive. The difficulty comes from the weight, on the ladder of `checks.md`: weight 2
  moderate (13), 3 hard (16), 4 very hard (19), 5 heroic (22). Temperament moves it one step, never above heroic or
  below easy:
  - **persuade:** easier if warmth ≥ 4, harder if caution ≥ 4;
  - **intimidate:** easier if caution ≥ 4 (they have more to fear), harder if temper ≥ 4;
  - **deceive:** easier if candour ≥ 4 (straight people expect straight talk), harder if caution ≥ 4.

  A person's authored `check_difficulty` wins outright, with no temperament step. The check is the engine's own, with
  its usual effects: regard by outcome band, +2 difficulty on a retry in the same scene, ten minutes a try.
  The retry's +2 belongs to the attempt, not to the ask: the ask keeps the terms it was made with, and the check's
  history row holds the difficulty that attempt was rolled at. The campaign's check-difficulty setting is added per
  attempt in the same way (`rules/checks.py`). The ask stores the difficulty before both. A success
  at a cost meets the ask.

So every ask has a way without money, except a `for_price` fact, which its author priced. A failed check locks
nothing in version 1: the hero can try again harder, another way, or pay. In version 2 that stays true of persuade
and deceive, while a failed intimidate ends the talk with that person for the day (section 4, Q-137). Paying still
works.

Version 2 adds two ways (Q-132):
- **buying something first,** for a trader: a purchase of at least the coin amount;
- **a favour:** "bring me this item", from an item id the profile writer names and code checks exists in the world.

### Open asks

An ask is state, not a sentence. Each holds:
- `ask_id`, made from the turn's revision as memory ids are;
- `npc_id`;
- `subject`: a fact id, or a way's full address, `quest|step|way` (`step_address`, `rules/quest/progress.py`);
- `ways`, each with its terms: the coin amount, and each check kind's difficulty;
- `made_at` and `expires_at`, and once met `met_at`, in campaign minutes;
- `status`: `open`, `met`, `granted` or `closed`.

How an ask lives:
- **One unresolved per person and subject.** An open or met ask is unresolved, and asking again reuses it, at the
  same terms. A closed ask is history: asking again later makes a new ask, with a new id and its terms worked out
  afresh. A granted fact is not asked for again at all (the order of a decision, step 5).
- **Lapsing.** An open ask on a fact lapses at the end of the campaign day. A met ask never lapses.
- **Moot.** An ask on a way lasts while that way is one of its person's open steps (`open_steps`,
  `rules/quest/progress.py`). When its step completes through another way, or its quest fails, is abandoned, is
  completed, expires, or moves on to another chapter, the ask closes as `moot`, open or met. Coin paid for it is not returned:
  the hero bought help they ended up not needing. A later chapter that reuses a step id is a new step, and the old
  ask never matches it.
- **Void.** The person is gone from the world: a beat or a game master's move has taken them nowhere (the latest
  move, `beat_moves` in `rules/routines.py`), or the world has removed them (a wayside stranger leaving). The engine
  has no death of a named person; a beaten person yields alive. A void ask is closed for good, even if a later move
  brings the person back.
- **How asks close.** No clock job closes them:
  - `moot` and `void` are recorded by the consequence step (Owners) on the turn the step, the quest's end or the move
    happens, whichever rule ended it;
  - `lapsed` is recorded when the person's asks are next read, on a talk or check turn with them. On a turn that
    makes a new ask on the same subject, the old ask's `AskClosed(lapsed)` comes first, so one subject never has two
    open rows;
  - `not_needed` is recorded by the talk turn that finds willingness has reached `gives` (the order of a decision,
    step 9).
- **The readers.** Every rule and the player view read asks through one module, with three lookups:
  - `payable_asks`: open asks;
  - `asks_to_grant`: met asks, not yet granted, ordered by `met_at` and then `ask_id`, never by the document's key
    order, so a grant chooses the same way after saving and loading;
  - `unresolved_ask(person, subject)`: the open or met ask on that subject, if any, which "asking again" reuses.

  Each leaves out an ask that has lapsed, is void or is moot, even before its `AskClosed` is recorded.

| Status | Pay | An aimed check | The next line to them |
|--------|-----|----------------|-----------------------|
| open | meets it | meets it on a success | talks, and may repeat the terms |
| met | refused ("he already has your coin"), no coin taken | a plain check: it meets nothing | grants it |
| granted | refused | a plain check | answers as it would any question |
| closed | refused | a plain check | may make a new ask (not after `moot`: the way is no longer open) |

So coin is never taken twice for one ask, and no ask is met twice.

**How a turn meets an ask.** A turn has one mechanic (`session/turn/planning.py`), so meeting and granting are two
steps:
1. **The hero meets it,** with a turn of the mechanic that owns the action:
   - **Paying:** a new reading, `pay`, aimed at an ask ("I pay Pell", or the card's button). It is a new family of
     the reading and a new scene kind, `ask` (`rules/intent/reading.py`), planned to the trade mechanic. The trade
     rule takes the coin as `PurseChanged` with the reason `ask:<ask_id>`. It refuses a payment to a person who
     isn't present, and one the purse can't cover, and the ask stays open. A refused turn records nothing.
   - **A check:** a check turn aimed at the ask's subject through the reading's existing `step` or `topics` slots. The
     check rule resolves it at the ask's difficulty, and `CheckResolved` gains `ask_id` and `subject`, so nothing has
     to be read back out of an id. A check on the person that
     names no subject is aimed at their open ask when they have exactly one. Otherwise it is a plain check, as today.
     A check has one subject. A step the reading names is the subject. Without one, it is the weighed fact its topics
     match. If they match more than one, nothing is resolved: the check resolver refuses the turn with the
     game's question, naming the asks. It is the resolver's to ask, since only it knows the topics match two facts
     (`plan_action` sees only the reading). A refused turn records nothing. The model never picks between them.
     A check aimed at a weighed fact or a gated way when no unresolved ask exists on it ("I talk Tamsin into running
     the trace", as the first thing said, or the day after an ask lapsed) makes the ask and resolves against it on
     the same turn. The check rule works out the order of a decision once, on the campaign as the turn starts, and
     sets `CheckResolved.subject` without `ask_id` only when it ends in `asks`. It rolls at that ask's difficulty. The
     consequence step makes the ask from that alone (`AskMade`, after any `AskClosed(lapsed)` of an old one), and on
     a success `AskMet`. It never works the answer out again, since the check's own regard change has moved trust by
     then. A subject that would be given, refused, or held by a hard limit is a plain check, and sets no subject.

   A consequence step owned by `rules/dialogue/` (`CONSEQUENCE_OWNERS`) reads the ask id from the payment's reason or
   from `CheckResolved`, and records `AskMet`. The narrator tells that turn as it tells any purchase or check.
2. **The person grants it** on the hero's next talk turn with them, whatever that line is about: "Well?" is enough.
   The plan finds every met ask with them, and grants:
   - **every met fact,** oldest first. Each is added to what the line reveals (`KnowledgeShared`). Its text is in the
     plan, and in what the narrator is told, from that turn on. Until the ask is met it is in neither;
   - **at most one way a turn,** because an exchange carries one step (`DialogueExchanged.step`). The step carried
     is, in order:
     1. the step the line's reading names, when the plan accepts it and it settles now: an ungated step, a way that `gives`, an
        arranged way, or a met way;
     2. else the met way, longest met first (`asks_to_grant`), whose other conditions hold now;
     3. else none.

     A met way whose other conditions don't hold is not carried: it would satisfy nothing, and it would take the slot
     from another step with the same person. So a way waiting on a proof never blocks the step that gives the proof.
     That is how the plan carries a step today (`step=step if settled else ""`, `rules/dialogue/plan.py`). The card
     shows a met way that is waiting as ready ("Tamsin will run the trace: ask her").

   The line's one voice stays as it is: only a talk turn has someone speak.

   The grant is recorded as `AskGranted`: a fact's on the line that tells it, a way's on the turn its step completes
   through that way. A met way is carried on the first line to the person where its other conditions hold, wherever
   the person is by then. The exchange's step names the way tried. It satisfies nothing by itself: the quest rule
   still judges every condition. A turn with no line at all (no exchange) grants nothing, and the ask stays met. A
   line written by the fallback, with the model gone, keeps the plan's changes, so a fact's `KnowledgeShared` and
   `AskGranted` stay together.

A met ask is never undone. It is granted, or closes as `void` or `moot`. Once a fact's ask is granted, later questions about it are simply
answered. A met way waits for its step: if the way's other conditions don't hold on that line (the hero isn't at the
place it needs, or lacks a proof it asks), nothing is lost, and the step completes when they do. No time limit applies to a met ask.

**What a met ask guarantees.** The person keeps their word while they can. No later change in willingness, trust or
temperament undoes a met ask, and a conversation ended for the day still grants it (section 4). It does need the
person. If they leave the world before the grant, the ask closes as `void`:
- a fact goes untold, and the coin is not returned;
- a way falls to the step's own rules (its other ways, its deadline, its `fail_when`), as with an open ask.

If the step stops needing it (another way, or the quest's end), it closes as `moot`, also with no coin returned.

A person who is only somewhere else is not gone: the ask waits until the hero finds them.

**The ask is always on screen** (Q-135). An open ask shows as a card, "What Pell wants": the
price with a Pay button, and "or convince him". A met ask that hasn't been granted yet stays on the card, as ready.
The card carries the readings, as wares cards do. The intent
reading's scene lists the open and met asks of the people present, so "I pay him" and "I lean on him about the body"
aim at the right one, and paying a met ask meets the refusal in the table. The card's Pay is disabled, with the
reason, when the person isn't present or the purse can't cover it.

**One turn, all or nothing.** The pipeline already makes every turn atomic, and a retried submission replays its
recorded turn. The plan adds tests for that, not machinery.

### 3. Quest steps that need someone (Q-133)

**The marks go on a way**, because one step can have ways through different people (Vesper's custody step has three):
- **`needs`:** `information`, `work`, `access` or `item`. A way with `needs` and a `talk` condition is gated: the
  condition holds only when the person's disposition is `gives`, or their ask is met. A way without `needs` completes
  by talking, as now. A way with `needs` must have exactly one `talk` condition, whose subject is a person of the
  world: that is whom the ask is of, and the only place the ask can be enforced. Publication refuses any other
  (`way_needs_without_talk`), and so does the fold of a game master's package, so `needs` is never a mark that
  nothing reads. That is version 1's limit, not a rule of quests: help given some other way (a letter, a signal)
  would need its own way to meet an ask.
- **An arrangement and a referral are different things** (Q-143):

  | Mark | What it means | What happens |
  |------|---------------|--------------|
  | `arranged: true` | The person was told in advance to do it | They give, with no ask. An arranged item needs no price. |
  | `sent_by: <person>` | Someone sent the hero to them ("Brother Static sends you to Oren") | +3 to willingness and each check one step easier. They expect the hero and don't ask who they are. The ask and the price stand. |
  | neither | | The disposition and the ask |

  `arranged` is a state of the world, not a bigger referral: it is checked third in the order of a decision, before
  any ask. Neither mark gets past a hard limit, the person's absence, or any other condition the way has: being
  told to hand something over is no proof of who the hero is. `sent_by` counts only when a
  completed earlier step of the same quest was taken through a way that names that person. The quest's taken
  branches record this for a step with several ways (`progress.branches`). A completed step with a single way counts
  as taken through that way. Narration can't create either mark, and neither can the hero's claim: "Brother
  Static sent me", untrue, is a deceive check like any other.
- **An `item` way hands over a real item.** The way names the item (`gives`, which story quests have and authored
  ways gain) and its `price`, and it is always an ask, whatever the willingness: the price in coin, or a check. An
  arranged item is the exception: it is given with no ask (Q-143). The
  item moves when the ask is granted (`ItemAdded`). A quest's item is never also one of the person's wares:
  publication refuses that, since buying it as a ware would skip the ask and leave the way undone. A check can get a
  quest item without paying (Q-140), so a hero with an empty purse is never stuck. Publication and the fold refuse
  an `item` way whose `gives` is missing or names no item of the world (or of the package), or that has no `price` (an
  arranged one excepted). Both marks are checked alike at publication and at the fold: `sent_by` names a person of
  the world who appears in an earlier step's way.
- **Proof is a condition, not an ask.** An ask is about whether the person is willing. A persuade that succeeds means
  they are convinced, a deceive that they are fooled, an intimidate that they do it under pressure, each at the
  check's own price. Where the story needs something that can't be talked past (proof that the hero is no copy,
  before the trace is run), the author puts it on the way as a condition of its own: an item held, a world fact, a
  regard. The quest rule already asks for every condition of a way, so a met ask waits for it. The person's line may
  voice the ask's terms and the step's own conditions, and no condition of its own making (Q-139). A condition the
  rules never held, which the hero then ignored, is what the playthrough review found with Tamsin. Whether her trace
  needs such a proof is part of Vesper-9's content, for the owner's review (Build order, step 4).
- **The game master's packages write the marks too.** Story quests, director quests and main-story acts are written
  during play (`narration/game_master/story_call.py`, `director_call.py`, `arc_call.py`), and in a long campaign they
  are most of the quests. Their prompts are told to mark `weight` on their facts and `needs`, `weight`, `arranged`,
  `sent_by`, `gives`, `price` and `concerns` on their ways, and `concerns`
  on their weighed facts. Their folds check the marks as they check the rest, by the same
  rules as publication: one `talk` condition on a way with `needs`, and `gives` and `price` on an `item` way. A package recorded before the
  upgrade folds as it was written: its people without a profile are read at 3, and it is not refused for lacking one.

**The bundled worlds need new content, not only marks.** Claude edits Aurelia's, Vesper-9's and the starter town's
quests and facts, for the owner to review:
- `weight` on facts;
- `needs`, `arranged` and `sent_by` on ways;
- where a way hands something over, the item itself and its price (Oren's frame is not an item today).

The edits reach new campaigns only, as with Vesper's contract steps (2026-12-05). The published-world golden records
the change, and the commit explains each mark.

**New fields and older installs.** The world sections refuse unknown fields, so a bundle with the marks declares a
newer world schema version, and an older install refuses it with a message, not a crash
(`world_bundle_version_unsupported`). The community catalog gets the new copies beside the old ones, so installs
already released keep the versions they can read.

**The story doesn't stall on a person.** A gated way is never refused, always has a check, and a failed check can be
tried again. If the person is gone from the world, the ask closes as `void`, and the step's own rules apply (its other ways,
its deadline, its `fail_when`). World Forge warns an author when a step's only way is gated on one person.

### 4. How they talk: a person, not a service

**The errand leaks are closed** (version 1):
- `heros_quests` reaches the plan only for a step this person is part of: its giver, or a person one of its ways
  names. A companion still gets all of the hero's quests, as today: they travel with the hero.
- `just_happened` holds only what happened at this place since the hero arrived, without quest notices. The journal's
  results carry neither today, so each result gains its place and a summary without notices (`run.py`'s `_story()`
  already strips them). Results recorded before the upgrade have no place and are left out.
- `this_scene` stays as it is: it already holds only people present now, within 80 minutes.

**The line's writer** (prompt `rpg.ai_compact_dialogue.plan` v23) is told the person first and the job second:
- **First:** the bio, temperament in words (never numbers), interests, values, manner and wants.
- **Then, for each subject of the line:** what they give, what they ask (with the rules' terms), or that they refuse
  and that trust would change it. A withheld fact's text is not in the plan at all, only what it is about. The model
  can't say what it never sees (Q-12).
- **Open and met asks with this person.**
- **They have their own initiative:** they may ask something back, bring up a worry or an interest, change the subject,
  joke, sulk or be short.
- **No objective-speak.** They never point the hero at an objective unasked.
- **No conditions of their own.** They name what the plan's ask holds as the price of helping, and nothing else.
- **They don't recite the card.** They name their role only when asked who they are, and list wares only when asked
  what they sell.
- **A speech habit, used naturally:** at most once in a line, and not in every line.

**Checks on the line.** Each says how it is checked:

| Check | How |
|-------|-----|
| It gives away no withheld fact | By code: the text isn't in the prompt, and the line is matched against it as it is against a secret |
| It names no coin amount but the ask's | By code: amounts in the line, in digits or in words ("four silver"), are matched against the plan's |
| It hands over nothing the plan doesn't hold | By code: the existing `OFFERS:` reading |
| It doesn't say a step is done that waits, doesn't point at an objective unasked, and sets no condition the plan doesn't hold | Not at run time. The data is gone from the prompt, and the model gate's judge scores it |

A line that fails a coded check is asked for again with the reason, as now.

**Version 2: the hero's manner lands.** The reading of a talk turn also says how the hero said it, from one list:
polite, rude, flattering, flirting, joking, honest, blunt, generous, pushy, threatening or plain. Code takes it only
from that list. A line read as an intimidate check is a check, not a manner. The profile gains `soft_spots` and
`sore_spots`, up to three each, from the same list without `plain`. Then:
- a soft spot met: +1;
- a sore spot met: −1;
- rude, pushy or threatening when temper ≥ 4: −2.

Each approach counts once per person per campaign day, the day's total is capped at ±3, and it is recorded
(`MannerLanded {npc_id, manner, points, day}`), so it is replayable and can't be farmed. It enters willingness for
that day only. Lasting regard moves as today, through checks and quests (`RegardChanged`). Manner alone never ends a
conversation and never starts a fight.

**Version 2: how they are right now** (`state_of_mind`, so it doesn't clash with the scene's `mood`). Code picks one
of busy, at ease or worried, by the first that holds:
1. worried, when a pressure on their place has escalated;
2. busy, when their routine has them at work;
3. at ease.

It shapes how they answer, not what they grant.

**Version 2: a threat that goes wrong** (Q-137). Threatening someone can turn on the hero.

**When it applies.** Only when an intimidate check fails outright (the `failure` band, not a success at a cost), and
only when that check:
- is a check turn of the hero's, outside any fight. Talking a foe down inside a fight is also an intimidate check
  (`rules/combat/ways_out.py`, `avoid`), and it never sets this off;
- is aimed at a person of the world, not a stranger of a wayside encounter.

A talk line that is only read as threatening never sets it off: it costs the day's manner points and nothing more. A
label the model proposed must not start a fight. The player is warned before they try ("A failed threat can turn on
you"), so the risk is taken knowingly. The warning is on the ask card, beside "or lean on him", and also on the
roll's offer once dice are built (`dice.md`, Q-124; the offer can be switched off, so the card carries it either
way). An intimidate can also be the first thing the hero does, before any ask and so before any card, so every
control on screen that offers an intimidate carries the warning too. A threat the player types themselves, with the
roll's offer switched off, gets no warning first: the turn's result says what set the person off. The reaction is the same in a hardcore campaign, where a lost fight ends the campaign.

**The reaction** is picked by code from the person's temperament, with no roll (`rules/dialogue/`, a pure function):

| Temperament | Reaction |
|-------------|----------|
| temper ≥ 4 and caution ≤ 2 (hot and reckless) | **They attack.** |
| temper ≥ 4 and caution ≥ 3, or caution ≥ 4 at any temper | **They call the guard**, where the place has a watch on duty. Without one, they only end the conversation. |
| anyone else | **They end the conversation.** |

Every reaction ends the conversation for the day (below). The first two add a fight to it.

**They attack.** The fight rule already fights a named person who is present (`rules/combat/fighters.py`, `person_here`),
with numbers from their calling (`combat.md`: a fighter 22 health, a hardy person 16, anyone else 10). The reaction
opens it as a confrontation the person started (`open_fight` with `Opening(foe=<person>)`, as a travel turn
opens one on the road), so the hero chooses first: fight, break away or talk them down. A new flag says the person
started it. Without the flag, that path blames the hero: it costs 40 regard as "attacked", costs every witness 15, and
has them remember "the hero attacked me". With it, none of that is recorded.

**They call the guard.** The fight rule also has a band with a toll (`Opening(band=..., toll=...)`): pay, talk them down,
slip past, break away or fight. The reaction opens that with the place's watch as the band and a fine as the toll:
- **The watch** is a new row of the world's play sections, per place: `watch: {location_id, npc_ids, group_id}`. The
  row that applies is the one for the hero's place, or else the one for the settlement that place belongs to (a room
  or a site inside a town uses the town's). The band is the marked people whose routine has them there now, leaving
  out companions, the person threatened, and protected people (below): a guard the story needs isn't drawn into the
  fight. If nobody is left, there is no watch, and the person only ends the conversation. A world without the mark
  has no watch anywhere. The bundled worlds get it with their other marks.
- **The numbers** are the fight rule's own: the band's strength by `band_rank`, the fine by `toll_for`
  (`rules/wayside.py`).
- **Standing falls** when the watch is called, whatever the hero then does: being reported is the cost. The hero's
  standing with the watch's group drops by 10 (`StandingChanged`, source `threat`). The fine is taken only if the
  hero pays it. The band's people needn't be of that group: the row names both.
- **A fine the hero can't pay** leaves the other ways: talk them down, slip past, break away or fight. That is the
  fight rule's existing behaviour.
- **It reads as a fine, not a toll.** The fight rule's pay line speaks of a toll and of being let past. The watch's
  fine gets its own wording, and its coin is taken as `PurseChanged` with the reason `fine`.

**Where it runs.** On the check turn itself, in the check's resolver, as a travel turn opens a meeting on the road
(`session/turn/resolution.py`, `met_on_the_road`). The resolver has the turn key the fight's seeded rolls need. It
asks `rules/dialogue/` for the reaction and calls the fight rule. No wayside encounter is involved. It reads the
campaign as the check resolves: the person must be present and not gone, the watch is who is on duty, and a person
already in a fight is inside one, so nothing is set off. A turn is one step of the pipeline, so nothing changes
between the check and its reaction.

**The conversation ended** (`ConversationEnded {npc_id, until}`), until the start of the next campaign day. Until
then, with that person:
- a talk line gets a brush-off: no disposition is worked out, and no new ask is made;
- any further check turn on them outside a fight is refused, with the reason said ("they won't hear another word
  today"). So a person reacts to a threat at most once a day, with nothing more to store. Talking them down inside
  the fight they started is the fight rule's own check, and still works;
- paying an open ask and buying their wares still work;
- an ask already met is still granted on the hero's next line to them, and quest steps that only need the hero to have
  spoken with them still complete.

So a failed threat costs the hero the rest of the day with that person, unless they pay. A quest deadline keeps
running meanwhile: that is the price of threatening someone.

**Limits:**
- **Protected people never attack.** The engine already knows who the story needs: `protected(simulation)`
  (`rules/direction.py`) is the hero's companions, quest givers (those with a quest on offer included), and anyone a
  step of an open quest names. A protected person who would attack calls the guard, or ends the conversation.
  Companions never react at all.
- **Nobody dies of this.** The hero's defeat follows `stakes.md`. A person who is beaten yields, alive, for no
  experience and no spoils, as `combat.md` has it, so fights with townspeople can't be farmed. Beating a person meets
  no ask and closes none.
- **The check's own price still applies:** regard falls as a failed intimidate already makes it fall.
- **It is remembered.** The reaction is recorded (`ThreatAnswered {npc_id, reaction, day}`), and people's memory reads
  it as one witnessed event, as it reads other deeds (`rules/people_memory.py`, `witnessed`): the person remembers
  "the hero threatened me" (importance 3), and each witness that they saw it (importance 2). No rumour is made.

### 5. The person's card: a hidden personality (Q-134)

- **What the card shows by default:** what the hero can see or has heard: name, role, appearance, description, what
  they've said, and where they are. The author's `personality` field moves off the default card.
- **"What they're like":** a collapsed section below, closed by default, with a Show control. Opened, it shows:
  - the bio;
  - temperament in words ("Guarded with strangers. Money matters to him. Speaks plainly. Slow to anger.");
  - interests and values;
  - the manner;
  - what they want now.

  It never shows numbers, weights, difficulties or secrets. Its text passes the same filter as a line each time it is
  read (section 1).
- **It's for the player, not the hero.** Opening it changes nothing in play. The choice is remembered per campaign and
  person in the browser, as a UI preference.
- **A person with no profile yet** has no such section.

## State it changes (StateChange types)

**The world's store:**
- a table for generated profiles, per workspace, world and person, with provenance (`authored`, `generated`) and the
  writer's version. It needs a forward migration and persistence tests, like the item-description table (0220);
- made people's temperament and manner are stored with them;
- the world schema gains `weight` and `concerns` on a fact, `concerns` on a way, `needs`, `weight`, `arranged`, `sent_by`, `gives` and `price` on an
  authored way; and the profile fields on a person, with a new world schema version. Story packages gain the same
  marks.

**The campaign,** version 1:
- `PersonProfiled {npc_id, profile, provenance}`, with the proposal kind `person_profile` in `FOLD_IN_OWNERS`;
- `AskMade {ask_id, npc_id, subject, ways, made_at, expires_at}`;
- `AskMet {ask_id, way, met_at}`;
- `AskGranted {ask_id}`;
- `AskClosed {ask_id, reason}`, the reason `lapsed`, `void`, `moot` or `not_needed`;
- `CheckResolved` gains `ask_id` and `subject`, kept in the checks history rows;
- `PurseChanged` carries the reason `ask:<ask_id>` for a payment;
- each journal result gains its place and a summary without quest notices;
- the existing `KnowledgeShared`, `ItemAdded`, `DialogueExchanged` and quest-step changes.

Version 2 adds:
- `MannerLanded`;
- `ThreatAnswered {npc_id, reaction, day}` and `ConversationEnded {npc_id, until}`, written on check turns, with
  rows in `CHANGE_WRITES` and its examples. Each has its own key in the people section, named in
  `foundation/state/sections.py` and `access.py`;
- the fight rule's existing changes and `StandingChanged`, for a threat's reaction, and the fight rule's new flag for
  a fight the person started;
- the `watch` row in the world's play sections.

**Owners** (`src/tests/unit/rpg/test_mechanic_owners.py`):
- the dialogue mechanic (`talk`) writes `AskMade`, `AskClosed` (`lapsed`, `not_needed`), and `AskGranted` for a
  fact it tells, with rows in `CHANGE_WRITES` and its examples;
- `rules/dialogue/` is also a consequence owner (`CONSEQUENCE_OWNERS`). Its step runs after `arc_turn` in the
  turn's consequences (`session/turn/run.py`), the last step that can end a quest (`quest_progress` completes steps;
  `story_turn` and `consequences` can end quests too, `rules/quest/story.py`, `rules/consequences.py`), and is
  passed the turn's changes so far (`[*applied, *changes]`). It writes, in this order:
  - `AskMet`, from a payment's reason or a `CheckResolved`'s `ask_id`;
  - `AskClosed(lapsed)` of an old ask on the subject, then `AskMade` and `AskMet`, for a check aimed when no
    unresolved ask existed, from `CheckResolved.subject` alone;
  - `AskGranted` for a way, from `QuestStepCompleted {quest_id, step_id, branch}` whose address is the ask's
    (`branch` None means way 0);
  - `AskClosed(moot)` for any unresolved ask on a way that is no longer one of its person's open steps and was not
    granted this turn, whatever ended it: its step done another way, or through its own way with the ask still open
    (a companion who gave), or its quest failed, expired, abandoned, completed or moved to another chapter;
  - `AskClosed(void)` for the asks of a person a move or the world has taken out of it, on the turn it applies;
- the trade mechanic owns the `pay` reading and its coin;
- the check mechanic resolves a check aimed at an ask;
- the quest rule still completes steps, with two changes in `rules/quest/progress.py`:
  - a `talk` condition of a way with `needs` holds only on an exchange whose step is that way's address, whether or
    not the condition has `about`. Today a condition without `about` holds on any exchange with the person, so a gated
    way would complete on "hello". The dialogue plan carries the step only when the disposition `gives` or the ask is
    met;
  - a way's `gives` is handed over for authored quests too. Today only story quests hand it over.

**Sections:** the profile and the asks are new keys of the people section, named once in
`foundation/state/sections.py` and `access.py`.

**A new document version.** Its upgrade adds the empty keys and nothing else: no profile, no ask, no step completed
or reopened. A running campaign keeps the world revision it was created from. Its quests have no marks, so its steps
complete as before. Its people get profiles as they are next present.

## What the narrator is told

- what was given;
- what was asked, with the rules' terms;
- that they refused;
- that an ask was met, on the turn that met it.

**What the narrator may claim.** The claims check (`narration/narrative_engine/claims.py`, by subject, Q-14)
gains the asks: a fact told, an item handed over, a service done or a step finished is claimed only on the turn the
state records it (`KnowledgeShared`, `ItemAdded`, `AskGranted`, `QuestStepCompleted`). An unmet ask stays unmet
whatever a line or the narration says, and changing the subject never meets it. The narrator's claims about
anything else (a search, a find) stay with storytelling and its open bugs (Out of scope).

Never sent:
- trait numbers, weights, willingness or difficulty;
- a withheld fact's text;
- a person's secrets.

## Gates

**The RPG unit suites,** with new tests for:
- profile checks, the read-time filter, and a person without a profile read at 3;
- copying at the start of a turn, and a campaign keeping its person when the world's store changes;
- the worked table above, case by case;
- the bands covering every score, a gated way never refused, and weight 1 never asked;
- `for_price`, `when_trusted`, `never` and `hook` facts keeping their authors' terms;
- coin amounts, and check difficulty by weight, temperament and authored `check_difficulty`;
- `pay` and an aimed check each recording `AskMet` for the right ask when a person has two open;
- an unaimed check meeting the ask only when the person has exactly one;
- the grant on the next talk turn whatever it is about, and a met way waiting for its other conditions;
- two asks met before the next line: every met fact told, one way granted (the one named, else the oldest), the
  other still met and shown as ready, and the exchange's step holding the granted way's address;
- a met fact's text absent from the plan before the grant and present on it;
- a met ask closed as `void` when its person is moved out of the world before the grant, with no coin returned, and
  staying closed when a later move brings them back;
- a step completed through another way, and a quest failed, abandoned, completed or moved to its next chapter, each
  with an open and a met ask on it: the ask closed as `moot` that turn, and no longer payable or shown;
- another step with the same person completing while a met way waits on its proof;
- `AskGranted` for a way recorded on the turn its step completes, and not on a line where it waits;
- a granted fact asked about again, told with no new ask, and a fact given freely not charged for when trust falls;
- asks in each status surviving save and load, with the same grant order afterwards;
- a retried aimed-check turn (one roll, one `AskMet`), and a retried granting line (one `KnowledgeShared`,
  `AskGranted` and `ItemAdded`);
- a payment the purse can't cover, and a payment to someone absent, refused, with the ask still open;
- an aimed check on a `for_price` ask meeting nothing;
- a check aimed before any ask: on failure (ask made, still open), where the person would give (a plain check), and
  where they would refuse (a plain check, no ask);
- an open ask whose willingness has risen to `gives`, closed as `not_needed`;
- the order of a decision against its limits: a told fact not retold on a brush-off day, a `when_trusted` fact told
  before and withheld again when trust falls, a companion never charged for a `for_price` fact, and no `for_price`
  ask made on a brush-off day;
- a quest ended by `story_turn` or by a decision's effect (`consequences`) closing its ways' asks as `moot` that
  turn, and a way done through its own way with its ask still open closed as `moot`;
- the granting line written by the fallback with the model gone, granting all the same;
- a check whose topics match two weighed facts ending in the game's question;
- a way with `needs` and no `talk` condition, and an `item` way without `gives` or `price`, refused at publication
  and at the fold;
- the coin amount from the world's own meal price, from 6 copper where it has none, and never below 1 copper;
- a profile arriving after the first meeting recorded once, kept across save and load, and a second refused;
- paying a met or granted ask refused with no coin taken, and an aimed check on a met ask meeting nothing;
- a fact ask that lapsed, then a new ask the next day with a new id;
- a retry's +2 in the check's row and not in the ask;
- every willingness from −10 to +10 against every weight, with the expected answer, generated;
- an interest that matches adding 1, and one that doesn't adding nothing;
- a shield counted once when two shielded ids match; a fact that concerns a shielded group weighed down, and one
  that concerns only a member of that group not; a name in a fact's text counting for nothing;
- an arranged way given with no ask, and an arranged way still waiting on its proof condition; an arranged item published without a price, and a referred
  item refused without one;
- the order of a decision: a `never` fact refused at any willingness, a gated way whose person is gone closed as
  `void`, and a met ask granted on a day the conversation was ended;
- a met way granted at another place than where it was met, once its other conditions hold there;
- a met way waiting on a proof condition, and another met way granted meanwhile;
- `sent_by` on a step of several ways: taken through the sender's way, through another, and claimed with no step;
- the profile store: two campaigns claiming one person, one profile written and both reading it, and a `ready`
  row never replaced;
- a made person the same in two campaigns, with goals, secrets and wants different in each;
- the narrator refused a told fact, a handed item or a done service before its change is recorded;
- asks reused, lapsed, void, moot and not needed, and the three lookups leaving out a lapsed, void or moot ask
  before it is closed;
- a check aimed after an ask lapsed recording the old ask's `AskClosed(lapsed)` before the new `AskMade`;
- a way's weight by its `needs`, a coin way on every gated way, and a `for_price` fact with no check way;
- a quest item that is also a ware refused at publication;
- a gated way without `about` not completing on small talk, and an authored `item` way adding its item;
- `sent_by` true only when the sending way was taken (a single-way step included), never from the hero's claim;
- a check aimed at a gated way when no unresolved ask exists on it making the ask and resolving against it;
- the game master's packages carrying the marks, and a package from before the upgrade folding as written;
- a retried paying turn taking coin once;
- the narrowed `heros_quests`, and quest notices dropped from `just_happened`;
- unmarked worlds giving what they give today;
- the card adding nothing to play.

Version 2 adds tests for:
- the reaction table, row by row;
- the trigger's scope: no reaction inside a fight, from a wayside stranger, or from a talk line;
- each stated effect of `ConversationEnded`, and a second check refused that day;
- a protected person never attacking, and a companion never reacting;
- no "attacked" regard or memory when the person starts the fight;
- the watch's band from who is on duty, a protected guard left out of it, the town's row used inside one of its
  rooms, and no watch when nobody is left;
- a check refused after the conversation ended, and a talk-down inside the fight still allowed;
- no reaction to a person absent or gone when the check resolves;
- standing falling when the watch is called, and the fine taken only when paid;
- a beaten person yielding for no experience or spoils.

**The playthrough suite** with a scripted model, using the scenarios below. It asserts state and what was shared,
not wording.

**The published-world golden.** It changes with the bundled worlds' edits, and the commit explains each.

**Model gates** (Haiku at low effort):
- **Intent** (`rpg.turn_intent.readings`): the `pay` reading and checks aimed at an open ask, added to the intent
  corpus. In version 2, how often the hero's manner is read right.
- **Latency:** the line's prompt grows, so the dialogue turn's time is measured before and after.
- **The package writers** (story quests, director quests, acts): their existing gates rerun with the marks. Each
  measures how many packages fold, and the judge scores whether the marks fit the story (who would want something for
  this, and who was sent).
- **Population:** its gate reruns with the profile in the call: how many people fold, and the call's time.
- **The profile writer.** For each bundled world's people: profiles pass their checks. A judge scores whether the bio
  is about a person and not a job, whether a place's people differ from each other, and whether the profile fits the
  world's canon.
- **The dialogue benchmark:** the Vesper-9 exchanges of the review (Pell, Oren, Nadi, Juno, Tamsin), before and after.
  The judge scores:
  - would a real person do this for a stranger;
  - does personality show beyond the role;
  - is the ask said in character, with no condition the rules don't hold;
  - does an ask the hero ignores stay unmet across the lines that follow;
  - does the line claim nothing that didn't happen;
  - are there no objective lines and no card recited;
  - is a speech habit used naturally.
- The prompts go into the registry and the prompt golden.

## Scenarios (scripted model, RQ-0.3 suite)

Version 1:
- **Pell:**
  - **Asked:** Pell (warmth 4, caution 4, greed 4) is asked about the body, a fact of weight 3. An ask is made: coin
    or a check. The plan holds only what the fact is about. The coin amount is asserted from Vesper-9's own meal
    price (four meals, at weight 3 and greed 4).
  - **Paid:** the hero pays. `AskMet` is recorded on that turn, and the fact is shared on the hero's next line to him,
    even when that line is only "Well?".
  - **Persuaded:** a persuade check at hard meets the same ask. A failure shares nothing, and the hero can pay, or try
    again at +2.
  - **Asked again:** the same ask, at the same price.
  - **No leak:** with no ask met and no fact of his own, Pell knows nothing of the hero's errand. The quest notice
    isn't in his prompt.
- **Oren:**
  - **Referred:** Oren's way carries `sent_by: Brother Static`, and the hero completed Brother Static's step, so it
    counts. The frame is an item with a price. The hero buys it,
    and it moves on the grant. The checks are one step easier.
  - **Not referred:** the same ask, at the plain difficulty.
  - **Arranged, by contrast:** a way marked `arranged: true` (a fixer told to hand over a pass) gives the item on the
    hero's first line, with no ask and no price.
  - **A lie:** "Brother Static sent me", untrue, is a deceive check, and sets no `sent_by`.
- **Tamsin:**
  - **Her trace:** the way has `needs: work`, weight 2. She asks: a check, or a small sum (greed 1).
  - **Two asks:** she also holds an open ask on a weighed fact. A persuade aimed at the trace meets the trace's ask,
    not the fact's. A persuade that names neither is a plain check.
  - **Changing the subject:** the hero asks about something she tells freely. She tells it, the trace way waits, and
    the ask stays open.
  - **Met:** the persuade check succeeds. On the hero's next line, the way's condition holds, and the trace is told.
  - **Both met:** the hero pays for the fact and persuades her about the trace before speaking to her again. The next
    line tells the fact and grants the trace. With two ways met, the next line grants one and the card shows the
    other as ready.
  - **Met by leaning on her:** an intimidate success meets the ask and costs regard, as the check does. She still
    answers ordinary questions afterwards.
- **Nadi and Juno:**
  - **Nadi:** her own case is told with no ask.
  - **Juno:** directions told in a line. The Red Knives' plans (weight 3) get an ask.
- **General:**
  - **Refused:** warmth 1, caution 5, a weight-3 fact. Refused, and at trust 50 it becomes an ask.
  - **A friend:** trust 75, warmth 4, caution 2. Given with no ask.
  - **Never:** a `never` fact is refused whatever is offered.
  - **Author's price:** a `for_price` fact asks the author's price, and paying it shares it.
  - **Void:** the person of an open ask on a way is moved out of the world. The ask closes as `void`, and the step's
    own rules apply.
  - **Moot:** the hero pays Tamsin for the trace, then gets the trace done through another way of the same step. The
    ask closes as `moot`, the coin stays paid, and the card no longer shows it.
  - **Lapsed:** an ask on a fact lapses at the day's end. Asking the next day makes a new ask, with a new id, at
    terms worked out again.
  - **Paid twice:** the hero presses Pay again before speaking to Pell. It is refused, and no coin is taken.
  - **Atomic:** a retried submission of the paying turn replays it. Coin is taken once.
  - **Unmarked world:** a world with no marks gives what it gives today.
  - **Profiles:** a bundled person gets a profile at preparation. A made person is born with their profile, the same in every campaign. An
    invented person without a profile is refused at fold. A person met before their profile arrived gets it at the
    next turn they are present, once.
  - **Card:** no personality by default. "What they're like" shows words only.
  - **Upgrade:** a running campaign's steps complete as before, and its people get profiles.

Version 2:
- **Buy first:** a trader's ask is met by a purchase of at least the amount.
- **Favour:** a person who wants medicine asks for a stim patch. The hero brings one. The ask is met, and the patch
  moves on the grant.
- **Manner:** flattery to someone with flattery as a soft spot adds 1 for the day. Five flatteries count once.
- **A threat that goes wrong** (Q-137):
  - **Attacks:** a failed intimidate on a hot, reckless person (temper 5, caution 1) opens a fight they started. The
    hero chooses first and breaks away. No "attacked" regard or memory is recorded against the hero.
  - **Beaten:** the hero wins that fight. The person yields, alive, for no experience and no spoils, and their open
    ask is neither met nor closed.
  - **Calls the guard:** the same on a hot, careful person (temper 4, caution 4) at a place whose watch is on duty
    opens the watch's fine. The hero pays, and their standing with the watch's group has fallen by 10.
  - **Can't pay:** with an empty purse, the hero talks the watch down, and that check sets off nothing more.
  - **No watch:** at a place with none, or with its guard off duty, the person ends the conversation and no fight
    opens.
  - **Cool heads:** a failed intimidate on someone with temper 2 and caution 3 ends the conversation, and nothing more.
  - **Protected:** a hot, reckless person whom an open quest names calls the guard, and does not attack. A companion
    does not react.
  - **The day after:** that day a talk line gets a brush-off and a second check is refused. Paying the open ask still
    works, and a met ask is still granted. The next day the person talks again.
  - **Not from talk:** a line read as threatening, with no check, costs manner points and opens no fight.
  - **Not in a fight:** a failed intimidate to talk a foe down sets off no reaction.
  - **A success at a cost** meets the ask, and sets off no reaction.
  - **Remembered:** the person remembers the threat, and a witness that they saw it.

## Build order

**Version 1: people who are someone, and asks that hold.**
1. **Profiles:**
   - the store, the world's people fields and World Forge's editor;
   - the profile writer, and the population prompt's temperament and manner;
   - `PersonProfiled` and the document version;
   - the card's hidden section.
2. **The person-first prompt** (v23) and the closed errand leaks. This alone changes how every world reads.
3. **The disposition and asks:**
   - `weight` and `needs` in the world schema;
   - `rules/dialogue/disposition.py`;
   - the ask changes, the `pay` reading, aimed checks and the consequence step;
   - the publication and fold checks on `needs` and `item` ways, for authored worlds and the game master's packages
     alike, so no quest of either kind gets past the asks;
   - the ask card.
4. **Vesper-9's content:** a fact for Pell, Oren's frame as an item with a price, and the marks on Borrowed Face's
   ways, for owner review. With it, two things to settle on the page: whether Tamsin's trace needs a proof the hero
   can't talk past, and whether her curiosity is one of her goals.
5. **The game master's packages:** the marks in the story, director and act writers' prompts, with their gates. Their
   folds' checks come with step 3.
6. **Gates,** then Aurelia's and the starter town's content.

**First milestone:** steps 1 to 4 on a complete Vesper-9 run, with Pell, Oren and Tamsin each end to end: a profile,
an ask with fixed terms, paid or checked, met once, granted on the next line, the step judged on its other
conditions, and all of it surviving save and load:
- Pell asks, and tells only once paid or persuaded;
- Oren's frame is bought or talked out of him;
- Tamsin doesn't run the trace until her ask is met;
- nobody points the hero at an errand they had no part in;
- the outcomes survive reload and replay;
- the scripted run proves the state, and a real-model run shows the talk reads naturally.

**Version 2:**
1. buying first and favours;
2. the hero's manner, and soft and sore spots;
3. `state_of_mind`;
4. a threat that goes wrong (Q-137): the reaction rule, the `watch` row, the fight rule's flag for a fight the
   person started, `ConversationEnded`, and the warning on the roll's offer;
5. the marks for older worlds by a model job (Q-141).

The speaker proposing asks of its own (Q-139) is looked at again after the dialogue benchmark.

## Out of scope

- People's own needs (hunger, sleep) driving how they are.
- Relationships between people other than the hero. Someone vouching for the hero in person needs them, so it waits.
- What people remember of the hero (`memory.md`) changing willingness. Memories are the line writer's proposals, so
  the rules don't count them. They colour the talk, as now.
- Haggling as a mini-game.
- A person turning violent for any reason but a threat that went wrong (Q-137): no ambushes or grudges from talk.
- How long the narrator's prose runs for small actions (the waterskin): storytelling's, not this plan's.
- Bugs found in the same review, fixed separately:
  - the dialogue follow-up line lost on reload;
  - the search line's "nothing hidden";
  - repeated experience lines on travel;
  - the "You return to…" wording, which follows real absences but speaks of the hero leaving.

## Open questions

None. Q-135 to Q-143 are decided (Owner decisions, above). What follows is the case made for Q-142 and Q-143
before they were decided, kept for the record.

- **Q-142: should a person's interests, and what they protect, enter the rules in version 1?** As written, only
  temperament, trust, standing and authored goals do, and interests and values colour the talk.
  **Recommended: yes, in a small form, without new free-text fields.**
  - **Interests** are written as short topic phrases, which the talk uses as now. A subject whose topics match one,
    by the comparison goals already use (`_goal_topics`: two authored texts, no line of the player's, no model at
    run time), adds 1 to willingness.
  - **Values** stay as they are, for the talk. Whether telling something betrays a value can't be read from its
    words: someone who values justice may be keener to tell of a crime, not less. So values add nothing to the rules.
  - **Whom they shield:** up to three ids of people, groups or places of the world (a sister, their own side),
    which code checks exist. A weighed subject that names one of them takes 2 away. That is the case a value was
    meant to cover (a loyal person is slower to give up their own side), and an id can be matched exactly.

  The alternative was to leave version 1 as written. Accepted, with the matching made exact: shields by id, the −2
  once per subject.
- **Q-143: what does "arranged in advance" do?** As written, `arranged` and `sent_by` both add 3 to willingness and
  make checks one step easier, and an item still costs its price. **Recommended: split them.**

  | Way | What happens |
  |-----|--------------|
  | `arranged: true` | The person was told to do it: they give, with no ask. An arranged item needs no price. |
  | `sent_by` | A referral: +3 and checks one step easier, and the price stands. |
  | neither | The disposition and the ask, as written. |

  An arranged way still needs what anything needs (the order of a decision): the person present, the item one the
  world has, and the way's other conditions. Being told to hand something over is no proof of who the hero is.
  Publication and the fold take an arranged `item` way without a price, and nothing else changes. That is closer
  to the owner's words ("unless they've been told in advance to give something"), and keeps Oren as he is: he
  honours a referral and still expects to be paid. Accepted, with the arrangement placed in the order of a decision
  before any ask.

## The test of success

The player should come away thinking:
- Pell is a person who happens to run a kiosk;
- Oren is a trader who honours a referral and still expects to be paid;
- Tamsin is curious, proud of her craft and careful;
- Nadi and Juno have reasons for what they give and what they keep;
- the story moves because of what people choose to do, not because everyone points at the next step.

The player should be able to tell why someone helped, asked or refused. The model makes it sound human, and the rules
make sure it happened.

## Since the Vesper-9 playtest (2026-12-23)

Paying or handing over what a person asked for is said in the turn, with
what they will now tell; the hero then has only to ask. A haggle won with them lowers the coin they ask by a tenth for
that day. What a quest's own step tells is never priced.

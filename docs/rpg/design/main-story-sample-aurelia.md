# Sample main story: Aurelia, "The Meridian Tithe" (expanding story)

Status: **fourth draft, approved 2026-12-08** as the act writer's quality benchmark (Q-122), with act 2's small
clarifications made: two routes into the reveal, Orik's goal, the lent cart, and the sealed gate's failure. It was
revised after four review rounds. It follows `main-story.md` through
Q-118, including:
- the way fields `on_failure`, `gives` and `reveals`;
- the rule of one mechanic per way;
- the facts an act may write (its own, its thread's, another thread's only through a crossing, epic facts only at
  Epic).

Changes from the second draft:
- check kinds are the engine's own;
- items are handed over by `gives`;
- timers use a deadline from acceptance, and beats set facts that close ways;
- the Ancient tier is the Cataclysm, 913 years ago, not the Nine-Banner War, which is public and recent;
- the Accord's price no longer touches the royal engine;
- the side threads are rebuilt on public canon.

Nothing here is in the bundle yet.

What is what:
- **Part 1, the author's arc,** is what Aurelia's bundle would carry under `main_story`. Claude drafted it as the
  author, from Aurelia's canon. It is the story's **destination**, not its start (Q-108).
- **Parts 2 to 7** are what the game master would write in one playthrough. Acts 1 and 2 are written in full, and are
  the benchmark for the model gate. Acts 3 to 9 are summaries, because each is written from what the hero did in the
  act before (Q-92). All of it was written by hand to the act writer's rules:
  - public canon only, with no character's `secrets`;
  - the record of what happened;
  - the scope ladder and its table;
  - at most 3 new people, 2 places and 2 items an act;
  - creatures from the bestiary only.

A way reads: **label**, its conditions, the **told** line, the facts it **sets**, and where used, what it **gives**,
what it **reveals**, and its **on failure** (told and sets, `checks.md`'s fail-forward). A way's conditions are all
of them; an "or" is two ways. Each way has one mechanic: a `talk`, a `reach` or a check, with `hold`, `companion` and
facts as states beside it. A check aimed at a person is a check with that person as its target, never a `talk` as
well. Check kinds used: notice, sneak, persuade, intimidate, pick_lock. A fact named `thread:<name>` is the thread's
own, and outlives the act.

---

## 1. The author's arc (world metadata, `main_story`): the destination

- **Title:** The Meridian Tithe
- **Premise:** The Meridian Gate is waking after nine centuries, and the Earthborn come through faster every season.
  Someone has worked out that what they carry is worth more than they are.
- **Question:** Who decides what the Gate becomes (closed, opened, or a guarded bridge), and what will it cost the
  people who come through it?
- **Force:** `faction:glass-synod`, led by `npc:archon-malrec`.
  - Public aims, the faction's own agenda: open a permanent gate, and harvest transcendent memories.
  - Hidden aims, sent to the arc writer only: the Synod gathers Earth memories as a map, to tune the Hollow Meridian
    to Earth and make a permanent gate again. That is the thing whose collapse shattered Veyr in the Cataclysm. The
    Synod works through others: carters, clerks, a court that needs money. As in the Nine-Banner War, it would rather a
    kingdom tear itself apart than be seen to act.
- **Opening (the prologue):** `quest:first-night-in-aurelia` only.
- **Epic facts:** `gate_fate`, whose canon values are `closed`, `open` and `bridge`.
- **Tone:** Wonder first, dread underneath. People matter more than monsters, so there are few fights and hard
  choices. Teen rating, with memory horror but no gore.

The hidden aims restate no world secret. They build on public history: the Cataclysm, 913 years ago, when a
permanent gate collapsed and shattered Veyr; and the Nine-Banner War, 18 years ago, which the Synod manipulated to
feed the Hollow Meridian.

**This playthrough opens at Gateborn.** Under Q-118 the log at the start holds *First Night in Aurelia* only. Of the
opening's seeds:
- the finale (*The Hollow Meridian*) is held back (Q-102);
- *Voices in the Phone*, which has no giver, is withheld, not removed. It is offered once, on the first turn after
  act 1 ends that finds the hero in Starfall Village. If they are there already, it is the very next turn. The phone
  rings.

**What this draft needs beyond the plan's rules:**
- **Bundle content (Q-99):** Brindle's freely shared knowledge `shards` is marked `hook: true`, so it can lead to a
  story (thread C). Aurelia has no hooked knowledge today.
- **Engine changes the plan adds** (its State section): a `waive` with `days`, for act 1's month in Orik's room
  (canon's `waive` gives an offer once); and the `pressure` fact effect, for act 5's crossing.

## 2. The path in one playthrough

| Act | Scope | Title | How the hero's standing is earned | What is revealed |
|-----|-------|-------|-----------------------------------|------------------|
| 1 | Personal | Twenty Silver | collects a debt without breaking a man | nothing: it is a debt to collect |
| 2 | Local | Carts to Nowhere | exposes a guard sergeant, so Starfall and Rhea owe them | `link`: someone takes the March's carts in the crown's name (the card appears) |
| 3 | Regional | The Wrong Number of Stars | carries Miri's guild warrant to Valecourt and finds the forger | nothing new to the card; the forgery's money is the act's own truth |
| 4 | Local | The Carters' Table | settles a quarrel at Orik's inn that would have split the carters | nothing; it ties to the story through the carters (a smaller act, Regional stands) |
| 5 | National | Two Heirs | holds the forger's ledger, the one proof both court factions fear | `force`: the Glass Synod (the card's force word appears) |
| 6 | National | The Quiet Accord | the Marches refuse the crown's convoys because the hero got the carters their carts back | `title` and `question`: the card becomes "The Meridian Tithe" |
| 7 | Ancient | What the Loom Remembers | goes beneath Moonroot where no envoy will | `premise`: the Synod's map would rebuild what shattered Veyr |
| 8 | Ancient | The Shape of the Tithe | brings the Loom's memory to Hollis Brask's forge | each of the finale's choices and its price |
| 9 | Epic | The Meridian Question (finale) | the one both the crown and the Synod must deal with | the Gate's fate is the hero's choice |

Act 4 is smaller than the established scope, and that is allowed: it ties to the story, so the scope stays Regional.
Acts 5 and 6 share a tier, and so do acts 7 and 8, because a great revelation gets one act to discover it and one to
understand it (Q-117). This is still a quick path; the guideline is one to three acts a tier.

## 3. Act 1, written in full: Twenty Silver

- **Scope:** Personal. **Giver:** `npc:orik-stonewake`, at his inn in Starfall Village. **Deadline:** 7 days from
  acceptance. If it runs out, the act fails: the first ending whose facts hold is recorded and applies, else the
  last, with no reward.
- **Premise:** A room at Orik's costs more than the hero has. Orik offers a bargain: collect what Pell Harrow owes the
  inn, and the room is theirs for the month.
- **Stakes:** A bed, and a first friend or a first enemy in the village.
- **No story card:** to the player this is a quest from the innkeeper. Act 1 is exempt from tying to the story.

**Cast:**
- **Pell Harrow** (new): a carter, big, soft-spoken, eleven years a good customer. This spring he stopped paying.
- **Wexley Crane** (new): a smiling factor in a coat with glass buttons. He "requisitions" carts in the crown's name
  and pays in crown scrip. He is the opposition.
- **Orik Stonewake** (existing): the giver.
- **Captain Rhea Sunward** and **Miri Kestrel** (existing): named by ways' conditions, so they are of this act's cast
  (`main-story.md` §2a).

**Places and items:**
- **The Harrow cartyard** (new place, in Starfall Village): an empty yard with deep ruts where the cart used to stand.
- **A sheaf of crown scrip** (new item, handed over in stage 1): stiff paper with a royal seal. Nobody in Starfall
  will take it.

**Hidden truth** (Pell is its keeper): *Pell didn't sell his cart. Wexley made him take scrip for it, and told him what
would happen to his sister if he complained.*

**Stage 1. What Pell owes**
- **Ask Orik about Pell** (talk to Orik about Pell or the debt). Told: *Orik wipes the same tankard three times.
  "Eleven years he's drunk here, and paid on the first of the month like the moon rising. Then this spring, nothing.
  He won't meet my eye." He takes a fold of stiff paper from the till and pushes it across the bar. "He tried to pay
  me in this. I don't take crown paper. Nobody does. Get what you can, and don't break anything of his."* Sets
  `knows_the_debt`. Gives *a sheaf of crown scrip*.
- **Find Pell at his yard** (reach the Harrow cartyard). Told: *The yard is swept clean and empty. Pell is sitting on
  an upturned bucket where his cart should be, and he stands up too fast when he sees you. "I can pay," he says, and
  holds out a sheaf of paper with a royal seal. "It's crown money. It's good." His hand isn't steady.* Sets
  `knows_the_debt`. Gives *a sheaf of crown scrip*.

**Stage 2. Where the cart went**
- **Ask around the market** (a notice check, at Starfall Village). Told: *Three people tell you the same thing without
  meaning to: men in glass-buttoned coats, a fistful of paper, and carts rolling east on the Moonroot road with
  nobody's horse in the traces.* Sets `knows_the_coats`.
  - **On failure:** *You ask one person too many. By evening a man in a glass-buttoned coat is drinking at Orik's,
    watching the door.* Sets `coats_warned`.
- **Take the scrip to Miri at the guild** (talk to Miri; hold the scrip). Told: *Miri holds the paper to the window,
  then counts under her breath. "The crown's seal has nine stars. This has eight." She hands it back as if it were
  warm. "Whoever made this hoped nobody here would count."* Sets `scrip_forged`, known.
- **Watch the yard after dark** (a sneak check, at the Harrow cartyard). Told: *Near midnight a man in a
  glass-buttoned coat stops at Pell's gate and says something too quiet to hear. Pell nods, and nods again, and goes
  inside without a light.* Sets `saw_the_threat`.
  - **On failure:** *A board creaks under you. The man at the gate turns, finds you in the dark, and tips his hat.*
    Sets `wexley_knows_you`.

**Stage 3. Why Pell won't say** (the reveal stage)
- **Ask Pell straight** (a persuade check, target Pell). Told: the hidden truth, in Pell's voice: *"He said it was the
  crown's business. He said my sister lives on the Low Road, alone, and the crown's business can be careless on the
  Low Road." Pell looks at his hands. "So I took the paper. I'd take it again."*
  - **On failure:** *Pell shuts the yard gate between you, gently, the way you'd close a door on a sleeping child.*
    Sets `pell_shut_out`. The other way stays open.
- **Show him the scrip is worthless** (talk to Pell; hold the scrip; `scrip_forged` holds). Told: the same truth,
  said with anger instead of shame: *"Eight stars," he says. "Eight. I gave him my cart for a bad drawing."*
- Both set `pell_threatened`, known.

**Stage 4. Settling the account**
- **Face Wexley at the Low Gate** (an intimidate check, target Wexley). Told: *Wexley smiles through all of it. "The
  crown is grateful for the village's patience," he says, and adds, quieter, "Your name is Earthborn, isn't it? The
  register is very thorough." By morning he and his coats are gone from Starfall, and Pell's sister sleeps with her
  door unbarred.* Sets `wexley_gone`.
  - **On failure:** *Wexley laughs, not unkindly. "Brave. Earthborn often are, the first season." That night his men
    take Pell's two mules as well.* Sets `mules_taken`. Wexley's regard for the hero also falls (a failed
    intimidate's own cost, `checks.md`).
- **Work off the debt with Pell** (talk to Orik about working off the debt; `pell_threatened` holds). Told: *Orik
  sets you both to barrels and hay, and counts the work as half the debt. The next morning Pell brings the other half
  in a cloth purse, his sister's savings. "She says a debt to Orik is a debt to the village," he says. "She's right.
  She usually is."* Sets `debt_worked`.
- **Take the scrip to Rhea** (talk to Rhea; hold the scrip; `scrip_forged` holds). Told: *Rhea reads the scrip and
  her mouth goes thin. "Crown business," she says. "Or someone wearing it." She writes it down. That is all, for
  now.* Sets `rhea_told`.
- **Tell Rhea what you saw at the gate** (talk to Rhea about Pell; `saw_the_threat` holds). Told: *Rhea listens
  without writing, then writes. "A man in a good coat, threatening a carter's sister. I'll have the Low Road walked at
  night." She looks up. "That is all I can do without a name."* Sets `rhea_told`.

**Opposition:** Wexley's goal is hidden: move the twelve carts east before the thaw. His beats:
- When `knows_the_coats` holds, he speaks to Pell at night. That is the scene the sneak way watches.
- When `coats_warned` holds, the same.
- When `knows_the_debt` holds, another carter loses a cart, and the news goes about as a rumour: *"Harl Benn's cart is
  gone too. Paid in paper, he says."*

**Endings** (the first whose condition holds is taken, on completion or failure alike):
1. **Square with Orik** (`wexley_gone`): Pell's gratitude, and Pell's sister safe. Wexley knows the hero's face.
2. **Paid in Sweat** (`debt_worked`): Pell's friendship. Pell is still afraid.
3. **On the Record** (`rhea_told`): Orik respects the attempt. Rhea has a page with the hero's name on it.
4. **A Bed in the Stable** (no condition): Pell leaves Starfall with his sister. Orik lets the hero sleep in the
   stable.

Each of the first three endings needs a fact that only a stage 4 way sets, and taking a stage 4 way completes the
act. So a failed act always ends in the stable.

**The room:** endings 1 to 3 set `room_paid`. The act's own fact effect, written by the package, is a `waive`
(provider Orik, offer `night`, `days: 30`): the room is free for the month while `room_paid` holds.

**Reward:** on completion, 10 silver and the experience for four stages. These are example amounts; the fold holds a
reward to the level's budget.

**Scope check:** each ending changes one person's whereabouts or regard, an item, and the inn's room. All are Personal
in the scope table. No world fact effect reads any fact this act sets.

**Loose ends** (private):
- Twelve carts have been taken across the March with the same scrip, and all went east on the Moonroot road.
- The seal is wrong by one star. Someone engraved it, and someone paid for the engraving.
- Wexley knew the hero was Earthborn from the guild register.

## 4. Act 2, written in full: Carts to Nowhere

The record says: ending 1, *Square with Orik*. Wexley is gone, and he knows the hero's face.

- **Scope:** Local, one tier up. **Giver:** Pell Harrow, at Orik's inn. **Deadline:** 7 days from acceptance.
- **Premise:** Pell wants his cart back, and he wants to know what it carried. All anyone knows is that the carts
  went east, somewhere off the Moonroot road.
- **Stakes:** Twelve families' livelihoods, and whether Starfall's own guard is in on it.
- **Ties to the story:** Pell, Wexley's scrip and the March's carts are all from act 1.

**Returning people and what changed in them** (Q-109; each is a person of act 1, and each change is one the fold
checks):
- **Pell Harrow** (the giver):
  - a new goal (`GoalAdded`): *find out where the carts went*;
  - knowledge shared freely (`KnowledgeAdded`): *"The other carters talk to me now. They didn't before."*
- **Captain Rhea Sunward:** a new goal (`GoalAdded`): *learn who signs the convoys' passes*. This bears on her public
  goal, *expose a traitor in the guard*. The goal says what she wants, not who it is, so it gives nothing away.
- **Orik Stonewake:**
  - knowledge shared freely (`KnowledgeAdded`): *"The old toll-house east of here has a cellar gate of portal masonry.
    I set that gate, forty years ago."* His public role, retired portal mason, is canon. The memory is new.
  - a new goal (`GoalAdded`): *learn who is using the gate I set*. This is the change in Orik himself, not only his
    past told to the hero, and it is the root of act 7, where he goes down to see it sealed.

**Cast:**
- **Sergeant Coll Danner** (new): Rhea's man, twenty years in the guard. He signs the convoys' waybills, and he is
  the opposition. His whereabouts: Starfall's Low Gate by day and the guardhouse by night, so a check aimed at him
  is made where he is.
- Pell, Rhea and Orik (returning, above).

**Places and items:**
- **The old Moonroot waystation** (new place, east of Starfall on the Moonroot road): a toll-house shut for years,
  with a sealed gate in its cellar.
- **The forest track's end** (new place, where the waystation's track meets the edge of Moonroot Deep).
- **A crate of empty glass** (new item, given in stage 2): hundreds of clear glass beads in straw, with a waybill on
  the lid, written on crown scrip and signed.
- **Orik's mason tools** (new item, given in stage 1).

That is one new person, two places and two items, within the package's limits.

**Hidden truth** (Danner is its keeper): *Danner signs the waybills because the coats pay his son's debts in
Valecourt, and because the man who first paid him wore the guard's own colours.*

**Stage 1. Where the carts went**
- **Ask the carters of the March** (talk to Pell about the carters). Told: *Pell takes you to three yards in one
  afternoon. Every carter has the same paper, the same story and the same fear, until Pell tells his. Then the fourth
  one tells you where the carts go: "the old toll-house past the second milestone. My boy followed them."* Sets
  `found_the_carts`.
- **Ask Orik about the old road east** (talk to Orik about the road, the toll-house or Moonroot). Told: *Orik is
  quiet a while. "There was a toll-house past the second milestone, with a cellar gate older than the road. Portal
  masonry. I set that gate, forty years ago." He goes into the back and comes out with a roll of oiled leather.
  "If it's shut, these will open it. Bring them back, and tell me who's been through my gate."* Sets
  `found_the_carts`. Gives *Orik's mason tools*.

**Stage 2. What the carts carry**
- **Break open a crate** (reach the old Moonroot waystation). Told: *The yard is full of carts. Eleven, and Pell's is
  the twelfth, with his initials burned into the tailboard. Every crate is the same: clear glass beads, hundreds of
  them, each the size of a thumbnail, packed in straw as if they were eggs. When you hold one near your ear you hear
  nothing at all, and the nothing is somehow worse. A waybill is nailed to every lid. Another convoy is due.* Sets
  `saw_the_glass` and `convoy: expected`. Gives *a crate of empty glass*.
- **Watch a convoy arrive** (a sneak check, at the old Moonroot waystation). Told: *Carts in, crates out, and down
  through the cellar's old gate, which opens for a man with a key that glows faintly. The man checking the waybills
  wears a sergeant's sash of Starfall's guard, and in the lamplight you know the face: the sergeant who keeps the Low
  Gate, Coll Danner.* Sets `saw_the_glass`, `saw_the_sergeant` and `convoy: expected`.
  - **On failure:** *A cart-dog barks. The convoy rolls out early, and someone seals the cellar gate behind it.* Sets
    `gate_sealed`.
- **Open the sealed gate** (a pick_lock check, at the old Moonroot waystation; hold *Orik's mason tools*;
  `gate_sealed` holds). Told: *Orik's tools know the gate better than you do. Behind it the crates go down a stair
  that ends in packed earth, as if the stair had once gone further. On the bottom step, a crate with its waybill
  still on it.* Sets `saw_the_glass` and `convoy: expected`. Gives *a crate of empty glass*.
  - **On failure:** *One of Orik's picks snaps in the lock, loud as a dropped bell. Down the track a dog starts
    barking. The gate stays shut tonight, the next convoy will come another night, and you will have to tell Orik.*
    Sets `convoy: warned` and `broke_oriks_pick`. The way stays open, and the record keeps the pick for Orik's next
    scene.

**Stage 3. Who signs the waybills** (the reveal stage; both ways tell the truth, and both reveal the thread's link)

There are two routes in, and each is complete on its own:
- **Physical evidence:** break open a crate (or open the sealed gate), which gives the crate and its waybill. Show
  Rhea the waybill. She sends for Danner, and he tells the truth in front of her.
- **Observation:** watch a convoy arrive, and know the sergeant's face (`saw_the_sergeant`). Confront Danner where he
  is, and persuade him to tell it.

A hero who never saw the sergeant has no reason to confront him, so the second way needs `saw_the_sergeant`.
- **Show Rhea the waybill** (talk to Rhea; hold *a crate of empty glass*). Told: *Rhea turns the waybill over. It is
  written on crown scrip, and she counts the stars without being asked: eight. Then she reads the signature, and sends
  for its owner. Coll Danner comes in, looks at the crate and then at her, and doesn't pretend. "They pay my boy's
  debts. All of them. And the first man who paid me wore our colours, Captain's colours, so don't you tell me who's a
  traitor here." Rhea's hand is on his sash, and she has not taken it yet.* Sets `danner_exposed` and
  `danner: before_rhea`. Reveals `link`: *"Someone is taking the March's carts in the crown's name, and filling them
  with empty glass."*
- **Confront Danner** (a persuade check, target Danner; `saw_the_sergeant` holds). Told: the same truth, in Danner's voice, and *the waybill in
  his coat is on eight-star scrip like Pell's.* He does not run, not yet. Sets `danner_exposed` and
  `danner: cornered`. Reveals `link`, as above.
  - **On failure:** *Danner denies everything, calmly, and that night a rider leaves the guardhouse going east.* Sets
    `convoy: warned`.

**Stage 4. What to do about it**
- **Let Rhea take the sash** (talk to Rhea about Danner; `danner: before_rhea` holds). Told: *Rhea takes the sash.
  "Who paid you first?" she asks, and he tells her a name in Valecourt she has to write down twice to believe.* Sets
  `danner: caught`, and adds the name in Valecourt to Rhea's knowledge.
- **Bring Danner to Rhea** (talk to Rhea about Danner; `danner: cornered` holds). Told: *Danner walks beside you to
  the guardhouse without being made to. Rhea takes his sash herself, and he gives her the name in Valecourt before
  she asks.* Sets `danner: caught`, and adds the name to Rhea's knowledge.
- **Let Danner go, for the name** (a persuade check, target Danner; `danner: cornered` holds). Told: *He writes the
  name on the back of a waybill and is gone by morning, south, to his son. Rhea will not forgive you soon.* Sets
  `danner: freed`, and Rhea's regard for the hero falls.
  - **On failure:** *"No," Danner says, and by morning he has run.* Sets `danner: gone`.
- **Follow the next convoy** (reach the forest track's end; `convoy: expected` holds). Told: *The convoy takes the
  crates to no town. At the edge of Moonroot it stops, and people you cannot quite see take them into the trees. The
  carts come back empty.* Sets `convoy_followed`.

**Opposition:** Danner's goal is hidden: keep the convoys moving until the thaw. His beats:
- When `danner: cornered` holds, he runs south at the next daily step. That sets `danner: gone`, which closes the
  ways that need him cornered. That is the act's real clock: the hero has until then to decide. In front of Rhea he
  is in custody, and does not run.
- When `convoy: warned` holds, the next convoy is moved to another night. That closes the follow way, which needs
  `convoy: expected`.
- **Fails when** `danner: gone` and `convoy: warned` both hold (nothing left to do), or at the deadline.

**Endings:**
1. **The Sash** (`danner: caught`): Rhea's trust and a name in Valecourt. The carts go back to their carters, Pell's
   first.
2. **A Name for a Name** (`danner: freed`): a name in Valecourt, Rhea's anger, and a guardsman who owes the hero his
   freedom. The carts go back.
3. **To the Trees** (`convoy_followed`): no name, but the hero has seen where the glass goes. The carts go back.
4. **Empty Yard** (no condition): the coats take the carts into the forest before anyone stops them. Pell's cart
   alone is left, too well known to move, and the carters blame the guard.

Endings 1 to 3 set `thread:carts_returned`, a thread fact that later acts read (act 6's refusal needs it).

**Reward:** on completion, 25 silver from the carters' pooled thanks, and the experience for four stages. Pell gets
his cart back with the others, and **lends it to the hero** for their use; it stays Pell's. (*Empty Yard* is reached
only by failing, so it pays nothing, and the cart is not lent.)

**Scope check:** a guardsman's whereabouts and fate, regard, items, and the carts of one settlement's carters are
Personal and Local.

**When the link is revealed, the card appears** with a working title (Q-116):

> **Stories: Carts to Nowhere**
> *Someone is taking the March's carts in the crown's name, and filling them with empty glass.*
> Now: Carts to Nowhere (stage 4)

There is no force word yet, because the force has not been revealed.

**Loose ends added:** the crates go into Moonroot, below a stair that "once went further". The name in Valecourt.
Who paid Danner first, in the guard's own colours?

## 5. Acts 3 to 9, as this playthrough might go

Each is written from the record when the act before it ends. With *To the Trees* instead of *The Sash*, act 3 would
begin at Moonroot's edge, not in Valecourt.

- **Act 3, The Wrong Number of Stars (Regional).**
  - **The story:** with Danner's name and a guild warrant, the hero goes to Valecourt. The name is an engraver in the
    royal foundries, and the forged scrip pays for more than carts.
  - **Returning, changed:** Miri gets a new goal, *see the guild's warrant honoured in Valecourt*, which she can only
    pursue through the hero. That is why she sponsors them.
  - **Influence earned:** the warrant is Miri's to give, and she gives it because of act 2's proof.
  - **Meanwhile:** the hero pledges help to Hollis Brask (thread B begins).
- **Act 4, The Carters' Table (Local; the scope stays Regional).**
  - **The story:** back in Starfall, the carters meet at Orik's inn, and two families nearly come to blows over who
    talked to the coats first. The hero settles it, or doesn't.
  - **Ties to the story:** the carters, who will matter in act 6.
  - **Returning, changed:** Orik gets a new goal, *keep the carters' table at peace under my roof*.
- **Act 5, Two Heirs (National).**
  - **The story:** the engraver's ledger shows the forged money flowing to one faction of Valecourt's split court.
    This is the world's *Unrest in the Meridian Heartland* pressure (`pressure:crown-unrest`). The glass buttons, the
    beads and the money all lead to the Glass Synod. A way reveals `force`, so the card's force word appears:
    Stirring. From here the thread can be lost to its clock.
  - **Influence earned:** both factions want the ledger, not the hero, and the act shows them asking for it.
  - **Returning, changed:** Rhea already leads the Free Marches Compact (canon). Her new goal is *keep the Compact
    out of the heirs' war*, and the act makes her choose whether she can.
  - **A crossing:** the endings where the ledger is made public carry a `pressure` fact effect, +12 on
    `pressure:crown-unrest`. Moving a pressure by more than 10 is a National change, so the act's scope allows it. The
    act names the crossing (`crosses: {thread: B, through: the heirs' war, changes: [the pressure]}`), and the fold
    checks only that the effect raises the pressure B sleeps on. When the ending's facts hold, `rules/pressures.py`
    moves it from about 70 past its escalation threshold (78), the heirs' war begins, and B wakes (part 6). The
    crossing is recorded then. Had the unrest escalated on its own first (canon's trend is "escalating"), B would have
    woken with no crossing recorded.
- **Act 6, The Quiet Accord (National).**
  - **The story:** the Synod offers the crown peace between the heirs, and Synod wardens at every crossing to keep
    the Earthborn safe. The price is the Accord: every Earthborn who crosses tithes one memory. That is what the empty
    beads are for. The Nine-Banner War is public history, and the hero sees the pattern: the Synod once fed a war, and
    now it offers to end one.
  - **Revealed:** a way reveals `title` and `question`, and the card becomes "The Meridian Tithe" (its history keeps
    "Carts to Nowhere").
  - **Influence earned:** Pell organizes the carters to refuse the crown's convoys. The act gives Pell a new goal
    when it folds, *the March's carts carry nothing for the crown*. The way that starts the refusal needs
    `thread:carts_returned` (act 2): the carters refuse because the hero got their carts back. The debtor of the first hour is the first strike in
    the Marches.
- **Act 7, What the Loom Remembers (Ancient).**
  - **The story:** beneath Moonroot, down the stair that once went further, the Loom holds a memory older than any
    kingdom: the Cataclysm, when a permanent gate collapsed and shattered Veyr. The hero understands what the Synod's
    map is for. Enough Earth memories, and the Hollow Meridian is a permanent gate again. A way reveals `premise`.
  - **Returning, changed:** Orik goes down with the hero. If the world's quest `quest:the-memory-that-burned` is done
    (`memory_restored` holds, so the act may read it), he comes to see the place that took his daughter's memory, and
    the act gives him a new goal: *see it sealed*. If not, he comes to find it. The act leaves the rescue to that
    world quest, which the hero can take up beside it, and does not duplicate it.
  - **Creature:** Rootbound Knights, from the bestiary.
- **Act 8, The Shape of the Tithe (Ancient).**
  - **The story:** what the discovery means now. Each of the finale's choices is told to the hero with its price:
    - close the Gate, and no Earthborn ever comes home;
    - open it, and both worlds are exposed;
    - bind it as a guarded bridge, which needs the Accord broken and irons that can hold a gate;
    - or let the Tithe stand.
  - **A crossing:** the act gives Hollis Brask, a person of thread B, a new goal, *forge the binding-irons for the
    bridge*, and names the crossing. B's next act is written from it.
- **Act 9, The Meridian Question (Epic, finale).**
  - **The story:** the Accord, the Synod and the Gate. The hero confronts Malrec or bargains with him, and Aurelia's
    held-back finale is one idea the writer may use. Hollis is in the act's cast, returning with the irons or without
    them, and his change is a new goal, *see the irons hold*. Hollis is a person of thread B, so that change
    is a crossing, and the act names it in `crosses`, as act 8 does. A way, *Bring Hollis to the Gate* (reach the Gate, with Hollis as a companion), sets the act's own
    `irons_set`. The endings read only the act's own facts. They set `gate_fate`, an epic fact this act may set at
    Epic scope, in this order:
    1. `closed` (`when`: `keystone_reached` and `accord_refused`);
    2. `open` (`when`: `map_destroyed` and `gate_unsealed`);
    3. `bridge` (`when`: `accord_broken` and `irons_set`);
    4. **the Tithe stands**, `tithed` (no condition). No canon fact effect reads `tithed`, so the act's own fact
       effects say what it means: Synod wardens at every crossing, and the Tithe of Arrivals signed.
  - **The last scene comes back to the start.** Orik pours the hero a drink and says the room is still theirs. They
    never did pay for that first month in coin.

**If the hero had ignored it** (Normal pace, 1 ground every 2 days with no progress):
- **Act 1 offered and never accepted:** it has no deadline and stays offered. Ground rises by the clock: 3 on day 6
  (a move: four more carters lose their carts), 6 on day 12, then it stops at 8 below National. Nothing larger can
  be lost yet, but the moves stand, and act 2 will be written from them once act 1 ends.
- **Act 1 accepted and dropped:** on day 7 it fails into *A Bed in the Stable*. Pell leaves with his sister, no
  room is paid, and ground rises by 2.
- **Act 6 ignored:** the force can win. At ground 10 the crown signs the **Tithe of Arrivals**, and the thread ends
  lost. The Synod's wardens stand at every crossing in Starfall March, and a sequel is offered from what the hero
  knows: *"The Tithe is signed, but the carters of the March have not stopped refusing."*

## 6. The side threads

**Thread B, grown from the hero's own pledge: Ten Thousand Blades.**
- **How it starts:** in Valecourt during act 3, the hero promises Hollis Brask, foundry master, to help him *outlive
  the crown's contracts* (his public goal). Hollis is needed by no quest the hero holds, so he is not protected, and
  the pledge notes a lead. The story quest: a crown contract agent demands blades and will not pay. Its ending: Hollis
  is free of that contract, but the crown's next order is for ten thousand blades. Someone is arming for war.
- **How it grows:** the loose end grows into a thread. It is pledge-born, so its card shows at once.
- **What it is about:** a smith who won't forge for a war he doesn't believe in, and what refusing costs him. Its
  scope is Local, rising to Regional.
- **Dormant:** its act 2, between main acts 3 and 5, ends with Hollis refusing the order and the thread asleep until
  `pressure:crown-unrest` escalates (Q-115). It can name that before any act causes it, because a dormant condition
  waits for what does not exist yet.
- **Its crossings with the main thread (causal):**
  - Main act 5 raises `pressure:crown-unrest` past its threshold, which meets B's condition, so B wakes. Both records
    note it.
  - Main act 8 gives Hollis a new goal, *forge the binding-irons for the bridge*, changing a person of B's acts. B's
    next act is written from it: whether he can forge both the irons and the crown's order, or must choose.
- **What it never does:** it is the hero's own thread. It is never woven into the main thread, and never merged.
- **Timing:** if the pressure does not escalate within 30 days of B falling asleep, B fades as `dormant_expired`.
  That is the rule working, not a fault.

**Thread C, grown from an ordinary story: What Sleeps Under Glass.**
- **How it starts:** a story from a reveal lead, during main act 2, while the hero is in Starfall Village. Brindle
  shares `shards` (*he buys aether shards, which unstable Echoes shed when they fall*), marked a hook in this draft's
  bundle content. The story: the boy who sells Brindle his shards has stopped coming. The hero finds him at a glass
  field in the Ashen East, where war machines sleep beneath glass (the region's public description). The boy is
  unhurt, and listening to something hum under the glass.
- **The hook starts an ordinary investigation.** The knowledge is still freely shared: it is a source the game master
  may draw a story from, not a quest. The first story ends when the boy is found, and the hero can finish it without
  learning what lies beneath the field. The unanswered hum is the loose end that makes it worth growing.
- **Not woven:** it is a reveal-lead story begun while the main thread runs, so the weave roll (`rpg.arc.weave`, 1 in
  3) applies. In this playthrough it rolls no weave, and the story folds as an ordinary one.
- **How it grows:** when the story ends, about the time main act 3 begins, its loose end grows into a thread. The
  thread stays hidden until its next act reveals why the humming matters.
- **What happens in this playthrough:** its act 2 is offered, an expedition onto the glass with the boy. The hero
  goes to Valecourt instead and leaves it untouched. The act never expires (section 3 of the plan). The clock runs,
  and the thread's force moves: scavengers come to the glass field. Ground reaches 8 about 16 days after the offer,
  and 14 days later, during main act 6, the thread fades as **neglected**. It was never revealed, so no card
  announces it. The hero never learns what was humming.
- **Not a crossing:** Brindle appears in main act 3, buying a lockpick. That changes nothing in thread C's record, so
  no crossing is recorded.
- **Had the model failed** while writing C's act 2, C would have stalled, never faded. Being hidden, it would show
  Retry and Let it go in the Game Master panel as "a story waits on the game master".

**Slots:** during main act 5 every slot is full: the main thread, B (dormant) and C (offered, neglected). A story
quest from a reveal lead in act 5's Valecourt (the engraver's apprentice, who wants his master's ledger back) ends
with a loose end. Its growth is kept as a candidate. C fades during act 6, about two weeks later. The candidate was
kept fewer than 30 days before, so the game master is asked about it then. Had C held on for more than 30 days after
the candidate was kept, code would have dropped the candidate instead.

## 7. Recurring people across the playthrough (Q-109, Q-117)

| Person | Act 1 | Later, with the change the fold checks |
|--------|-------|----------------------------------------|
| Orik Stonewake | the landlord: collect a debt or sleep in the stable | the gate he set and his tools, and wants to know who uses it (act 2, knowledge, an item and a goal); keeps the carters' table (act 4, goal); goes beneath Moonroot (act 7, goal); pours the last drink (act 9) |
| Pell Harrow | the debtor who won't meet anyone's eye | wants the truth and speaks for the carters (act 2, goal and knowledge); leads the carters' refusal (act 6, goal) |
| Captain Rhea Sunward | writes it down, and that is all | learns who signs the waybills (act 2, goal); must keep the Compact out of the war (act 5, goal) |
| Miri Kestrel | counts the stars on a seal | sponsors the hero's warrant (act 3, goal) |
| Hollis Brask | (thread B) | outlives one contract (B's act 1); forges the binding-irons (main act 8, goal: a crossing); brings them to the Gate, or doesn't (act 9) |

Whether each change is earned on the page is what the quality gate's judge scores, with emotional continuity: the
epic end still holds the people the hero met when they were nobody (Q-117).

## 8. The owner's verdict (2026-12-08)

| Item | Decision |
|------|----------|
| Act 1 | Approved |
| Act 2 | Approved, with the clarifications now made (Q-122) |
| Q-116, the working title | Kept |
| Q-118, the delayed phone quest | Kept, with the precise trigger above |
| Brindle's `shards` hook | To be added to Aurelia |
| Hollis's thread, Brindle's thread | Approved |

What to protect when the AI writer is built: the contrast between the ordinary beginning and the extraordinary end.
The hero starts out needing a room at Orik's inn. Nine acts later, the fate of two worlds depends on their decisions,
and Orik still remembers the first night.

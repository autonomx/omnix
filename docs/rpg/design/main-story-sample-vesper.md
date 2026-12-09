# Sample main story: Vesper-9, "Whose Yesterday" (expanding story)

Status: **first draft, 2026-12-09, for the owner's review** (Q-99); revised the same day after an agent review; the
owner kept its force (section 1). It
follows `main-story.md` and the approved Aurelia sample (`main-story-sample-aurelia.md`, Q-122), whose shape it copies:
the author's arc (part 1) is what the bundle would carry under `main_story`; act 1 is written in full to the act
writer's rules; the later acts are summaries, because each is written from what the hero did before (Q-92). The
author's arc and its bundle content are in the bundle since 2026-12-09 (`main-story.json` and `fact-effects.json`,
merged by `materialize.py`); acts are written in play, so the rest stays a sample.

It was drafted from Vesper-9's public canon (the World Forge topics in its bundle and `play-sections.json`). Its
hidden parts (people's secrets, places' and pressures' hidden truths) were read only to make sure nothing here restates
or contradicts them. A way reads as in the Aurelia sample: **label**, its conditions, the **told** line, the facts it
**sets**, and where used, what it **gives**, what it **reveals** and its **on failure**. Each way has one mechanic (a
`talk`, a `reach` or a check), with `hold` and facts as states beside it. Check kinds used: notice, search, persuade,
intimidate in act 1; sneak and deceive in the later acts. Money is the world's silver and copper.

---

## 1. The author's arc (world metadata, `main_story`): the destination

- **Title:** Whose Yesterday
- **Premise:** In Vesper-9 a day of your life can be sold, stored and certified. Someone is buying the city's quiet
  days by the thousand, and the poor are selling.
- **Question:** Who owns a remembered life (the person who lived it, the company that stores it, or the city that
  needs it as evidence), and who decides?
- **Force:** `ent:groups:helix-meridian`, the memory corporation, acting through its Continuity Board (a canon
  internal division).
  - Public aims (its canon objective): recover stolen cases and win the succession.
  - Hidden aims, sent to the arc writer only: the Continuity Board means its copy of the dying founder to be the one
    that names the heir. Until the succession is decided it is hiding that copy in pieces, inside ordinary days bought
    cheaply from the poor through brokers. The bought days are stored at the Halcyon clinic as certified executive
    continuity, sealed records no court or rival can open. When the succession comes, the board will gather the pieces
    and have the whole certified as the founder.
- **Opening (the prologue):** `ent:quests:clean-signal` (*A Clean Signal*, Brother Static's intro quest), in the
  *Last Call at the Undertone* opening. The other two openings have their own (`openings`, Q-144): *A Day for a
  Bunk* (Borrowed Night, Dex Marlowe at Black Rain Station) and *A Shift Nobody Worked* (Black Rain Rising, Juno
  Rask at the Tidebreak Docks).
- **Epic facts:** `memory_title`, with the values `owned` (a stored day is its keeper's property), `held_in_trust`
  (stored days are held for the person by witness circles and the CCA) and `personal` (a day is its liver's, and may
  not be sold whole). Bundle content needed, below.
- **Tone:** Rain-soaked noir with small kindnesses. People sell what they have because they have to; nobody is a
  villain to themselves. Few fights, hard choices, no gore (teen).

The hidden aims build only on public canon:
- the Mnemonic Patent (2067) made memory a licensed asset and testimony;
- Halcyon sells witness certification and executive continuity;
- in the Helix-Orison Succession War, a dying founder stored competing continuities, rivals hunt the most legally
  authoritative copy, and brokers receive impossible offers for storage;
- Helix's own objective is to win the succession.

**Opening seeds while the main thread runs (Q-118).** *Last Call at the Undertone* seeds only *A Clean Signal* (it has
no opening threads of its own), and that quest is the arc's prologue. Nothing else is seeded, so nothing is held back.

**What this draft needs beyond the plan's rules:**
- **Bundle content (Q-99), built:** a world fact `memory_title`, with fact effects for each value. `owned` raises the
  hero's standing with Helix Meridian by 25 and lowers it with the Ghostline Collective by 25; `held_in_trust` raises
  it with the Civic Continuity Authority by 20 and the Ghostline by 10 and lowers it with Helix by 15; `personal`
  raises it with the Ghostline by 25 and lowers it with Helix by 25. Each also changes what Halcyon's lobby shows.
  Vesper-9's pressures are lore only (it authors none for play), so no effect moves one: the Borrowed Memory Epidemic
  this draft first named cannot be moved by a fact. Without the fact, the finale has no world fact to set
  (`main-story.md` §2b: Epic changes what Ancient allows).
- **A force written as lore.** Helix Meridian is one of Vesper-9's lore groups, not an authored faction list, so the
  main story's check reads the world's groups, people and quests from its lore when it has no authored list
  (`author_main_story.story_canon`); before that, the arc was left out at launch.
- **A force everyone already knows (owner, 2026-12-09: keep Helix's board).** Vesper-9's groups name no `leader`,
  so the throughline check keeps only the force's own name, "Helix Meridian", out of acts before act 5. The check
  matches the whole phrase, so acts 2 to 4 may still say "a Helix clinic", as the city does every day. The act 5
  reveal is therefore that Helix's board is behind the bought days, not that Helix exists; the owner kept that
  reveal rather than a less known force.

## 2. The path in one playthrough

| Act | Scope | Title | How the hero's standing is earned | What is revealed |
|-----|-------|-------|-----------------------------------|------------------|
| 1 | Personal | A Lost Tuesday | finds out what happened to a coat-check girl's Tuesday before she is reported as echo-sick | nothing: it is one woman's lost day |
| 2 | Local | Quiet Days | at Black Rain Station, keeps a platform of bought-back days from a crush | `link`: someone is buying the city's quiet days by the thousand, in a clinic's name (the card appears) |
| 3 | Regional | Sealed and Certified | carries Nadi's paper warrant into Halcyon's lower floors and finds where the days are stored | nothing new; the sealed account is the act's own truth |
| 4 | Local | The Afternoon Nobody Lived | at the Undertone, keeps a vigil from calling a stranger's afternoon prophecy | nothing; ties through Aya's copy (a smaller act, Regional stands) |
| 5 | National | The Founder's Afternoon | holds the copies both Helix factions want | `force`: Helix Meridian's Continuity Board (the force word appears) |
| 6 | National | Forty-Eight Hours | keeps the Red Knives strike from being broken by a staged attack | `title` and `question`: the card becomes "Whose Yesterday" |
| 7 | Ancient | The First Testimony | finds in Tamsin's archive how a stored copy first swore as a person | `premise`: the bought days carry the founder |
| 8 | Epic | Whose Yesterday (finale) | the one the board, the CCA and the Ghostline all have to deal with | `memory_title` is the hero's choice |

Act 4 is smaller than the established scope, and ties to the story through Aya's copy. Acts 5 and 6 share National.
This is a quick path; the guideline is one to three acts a tier.

## 3. Act 1, written in full: A Lost Tuesday

- **Scope:** Personal. **Giver:** `ent:actors:brother-static`, at the Undertone (the opening's place, so he is among
  GIVERS from the start; he gave the prologue). **Deadline:** 5 days from acceptance.
- **Premise:** Aya Lin, who works the Undertone's coat room, has lost a whole Tuesday. She is afraid she is echo-sick,
  and an echo-sick worker is reported to a clinic and loses her job. Brother Static, who protects rejected bodies,
  asks the hero to find out what happened to her Tuesday before anyone reports her.
- **Stakes:** Aya's job, and whether she trusts her own head.
- **No story card.** Act 1 is exempt from tying to the story.

**Cast:**
- **Aya Lin** (new): the coat-check girl, polite, tired and careful with money. Her brother's medication costs more
  every month.
- **Corin Vass** (new): a cheerful day-broker with a folding stool in the market alley behind the Undertone. He buys
  "quiet days" at four silver each: a day nobody needs to remember. He is the opposition, and the truth's keeper.
- **Brother Static** (existing): the giver.
- **Oren Pike** and **Inspector Nadi Vale** (existing): named by ways' conditions, so they are of this act's cast.
  Both are at Saint Voltage Market, which the prologue visits.

**Places and items:**
- **The market alley** (new place, at the Undertone): the alley behind the club, where its access route runs and
  Corin keeps his stool under a dripping awning.
- **A release slip** (new item, handed over in stage 2): a thumbprinted clinic form, "one (1) day, quiet, released
  for certified storage", dated Tuesday, with a clinic code nobody at the Undertone can read.

**Hidden truth** (Corin is its keeper): *Aya sold Corin her Tuesday on the Tuesday itself, for four silver for her
brother's medicine. A sold day takes everything in it, the selling too, so she does not know she sold it. She is not
echo-sick.*

**Stage 1. What Aya has lost**
- **Ask Brother Static about Aya** (talk to Brother Static about Aya or Tuesday). Told: *Static wipes his hands on a
  rag that only moves the grease around. "She came to me shaking. A whole day, gone, and four silver she can't account
  for in her brother's medicine." He hums a calibration note, thinking. "Echo-sick doesn't take a day clean like that.
  It muddles. This is clean."* Sets `knows_the_day`.
- **Ask Aya about Tuesday** (talk to Aya about Tuesday). Told: *Aya hangs a coat and takes a ticket without looking
  at either. "Monday I closed up. Wednesday I woke up. In between there's nothing, not even a dream." She smiles as if
  it is a joke, and it isn't. "My brother says I brought his medicine on Tuesday. I believe him. I just wasn't there."*
  Sets `knows_the_day`.

**Stage 2. Where the day went**
- **Look through Aya's coat-room locker, with her leave** (a search check, at the Undertone; `knows_the_day` holds).
  Told: *Folded small inside her transit sleeve is a clinic form with her thumbprint on it, dated Tuesday. "One (1)
  day, quiet, released for certified storage." Aya reads it twice and goes very still.* Sets `found_the_slip`. Gives
  *a release slip*.
  - **On failure:** *You turn out a pocket she would rather you hadn't. She thanks you for trying, too politely.* Sets
    `aya_guarded`.
- **Ask Oren what sells in the alleys** (talk to Oren Pike about days or memory). Told: *Oren feeds a pigeon-drone a
  crumb and does not look at you. "Behind the Undertone. Man with a stool and a nice smile. Four silver for a day you
  won't miss." He taps one of his three price lists. "He's not on any of these. That's how you know he's working for
  someone."* Sets `knows_the_broker`.
- **Watch the market alley at shift change** (a notice check, at the market alley). Told: *Three people in twenty
  minutes sit on the stool. Each one presses a thumb to a tablet and signs a slip like Aya's. Then they get up, four
  silver richer, and wander off as if they had only stopped to get out of the rain.* Sets `saw_the_trade`.
  - **On failure:** *The broker sees you watching and waves you over. "First one's always the hardest," he calls.
    "You'd hardly notice."* Sets `corin_knows_you`.

**Stage 3. Whose Tuesday** (the reveal stage)
- **Get the truth out of Corin** (a persuade check, target Corin). Told: the hidden truth, in Corin's voice: *"Coat
  girl? Tuesday, on the Tuesday. Four silver, for some medicine." He shrugs, still smiling. "You sell a day, you sell
  all of it. Sitting on my stool's in the day. She isn't sick. She's paid."*
  - **On failure:** *Corin folds the stool, tucks it under his arm, and is gone round the corner.* Sets
    `corin_gone_quiet`. The other way stays open.
- **Show Aya the slip** (talk to Aya; hold the release slip). Told: the same truth, put together in Aya's voice:
  *"That's my thumb." She turns the slip over and over. "Tuesday. For his medicine. I sold Tuesday to pay for
  Tuesday." She laughs, and it is almost relief. "I'm not sick. I'm just poor."*
- Both set `aya_sold_the_day`, known.

**Stage 4. Settling it**
- **Make Corin give her a copy back** (an intimidate check, target Corin; `aya_sold_the_day` holds). Told: *Corin
  keeps smiling, but he folds the stool. "Sold is sold," he says, and then, because you are still there: "I can get her
  a copy. Not the day. A copy." He thumbs the tablet. In the coat room, Aya sits down hard on her stool and laughs,
  because she remembers her brother's face when she brought the medicine.* Sets `copy_returned`.
  - **On failure:** *Corin laughs. "You should sell me one of yours sometime. You'd get a good price." By morning his
    stool is in another alley.* Sets `corin_moved_on`.
- **Have Static clear her** (talk to Brother Static about Aya; `aya_sold_the_day` holds). Told: *Static writes on a
  scrap of shielded paper in a careful hand: not echo-sick, a clean sale, a day missing and nothing wrong. He signs
  it with a bit of solder. "Pin that up in the coat room," he tells Aya. "Let them argue with my handwriting."* Sets
  `aya_cleared`.
- **Take the slip to Nadi** (talk to Nadi Vale; hold the release slip). Told: *Nadi reads the clinic code and copies
  it onto paper, not into her tablet. She asks who sold it and whether they were paid fairly, and writes down both
  answers. Then she gives you back the slip.* Sets `nadi_told`.

**Opposition:** Corin's goal is hidden: fill the week's order of quiet days before the clinic's courier comes. His
beats:
- When `knows_the_broker` holds, he moves his stool for a night, then comes back.
- When `corin_knows_you` holds, a regular at the Undertone finds a four-silver coupon in their coat pocket.
- When `knows_the_day` holds, the rumour goes round the club: *"Three more people lost a Tuesday this month. Clean,
  like a page torn out."*

**Endings:**
1. **A Copy of Tuesday** (`copy_returned`): Aya has her Tuesday back, as a copy; Corin knows the hero's face.
2. **In Static's Hand** (`aya_cleared`): Aya stays at the coat room with her clean bill (her regard for Static
   rises); Tuesday stays gone.
3. **On Paper** (`nadi_told`): Static is grateful for the effort. Nadi has a clinic code and the hero's name.
4. **Reported** (no condition): Aya is reported as echo-sick and leaves the coat room. Her whereabouts become
   Static's workshop, as his helper.

Endings 1 to 3 set `static_owes_you`; the package's own fact effect is a `waive` (provider Brother Static, offer
`repair`, `days: 7`).

**Reward:** on completion, 6 silver and the experience for four stages (held to the level's budget).

**Scope check:** each ending changes a person's regard, goal or whereabouts, an item, or one seller's offer. All
Personal.

**Loose ends** (private):
- Every slip carries the same clinic code.
- Corin waits each week for a clinic courier.
- A copy is not the day: what else might come back with one?

## 4. Acts 2 to 8, as this playthrough might go

The record after act 1: ending 1, *A Copy of Tuesday*. Corin knows the hero's face; Aya has her Tuesday back as a
copy.

- **Act 2, Local: Quiet Days.** Giver: Aya (met), for a reason the record shows: her copy of Tuesday has a stranger's
  afternoon in it, a glass room high above the rain, and she has heard other sellers say the same at Black Rain
  Station. On a crowded platform, people with bought-back copies start to share that afternoon, and an echo episode
  nearly becomes a crush (the Echo-Sick, from the bestiary's threats). Ways: follow the clinic courier (Mara Vey,
  existing: talk to her, or a notice check to tail her); ask Pell Sato (existing) which sellers came back changed;
  keep the platform calm (persuade, target Hobb Tran, a new person: a night cleaner the crowd listens to). Returning: Aya (new goal: find out whose afternoon she
  carries), Corin (whereabouts: Black Rain Station). New to the arc: Pell, Dex Marlowe (who never asks a sleeper's
  name), Mara. Reveals `link`: *someone is buying the city's quiet days by the thousand, in a clinic's name*. The card
  appears, titled "Quiet Days".
- **Act 3, Regional: Sealed and Certified.** Giver: Nadi Vale, who heard of the hero from Mara (her own next step is
  to question Mara quietly, which is public). The clinic code on the slips is Halcyon's, up in the Crown Spires, and
  Nadi has a paper warrant for its records. Ways through the clinic's lower floors: sneak; deceive the intake desk; or
  win over Dr. Selene Kade (existing, persuade). Its truth: every sold day goes into Halcyon's executive-continuity
  storage under one account, and is certified so that no court can open it. Returning: Nadi (met in act 1's ways; new
  goal: trace the clinic code to its account), Mara (standing). No reveal for the card.
- **Act 4, Local: The Afternoon Nobody Lived.** Giver: Brother Static (met; new goal: keep the vigil safe). At a
  listening vigil at the Undertone, a dozen people with bought-back copies describe the same glass room, and Static's
  followers begin to call it prophecy. Ties to the story through Aya's copy. Smaller than the established scope;
  Regional stands.
- **Act 5, National: The Founder's Afternoon.** Giver: Dr. Selene Kade (returning from act 3; her public goal: stop
  nonconsensual harvesting; new standing: she trusts the hero). The afternoon is the dying founder's. A copy made from
  a stored day brings back a little of what was stored beside it, which the board never meant, so the copy-holders
  each hold a scrap of him that no one put there on purpose. Helix's Continuity Board and its Ethics Bloc (both canon
  divisions) want every copy. Dex Marlowe (returning; new goal: keep his sleepers off the board's lists) hides the
  copy-holders in the bunkhouse. Corin (returning; new goal: take or refuse a Helix contract) decides by what the hero
  did to him in act 1. Reveals `force`: Helix Meridian's Continuity Board. Ending effects at National: a group's
  standing (Helix Meridian, the CCA).
- **Act 6, National: Forty-Eight Hours.** Giver: Juno Rask (existing; her public goal: win safe contracts and public
  oversight). She calls the Red Knives' stoppage; the board needs the docks quiet while the succession is heard, and
  a staged attack on the strikers would do it (canon's *Strikebreaker Protocol* is the world quest beside it). Reveals
  `title` and `question`: the card becomes "Whose Yesterday". Pressures move by more than 10 (the strike, the
  epidemic).
- **Act 7, Ancient: The First Testimony.** Giver: Tamsin Rho (existing; her public goal: build an undeniable public
  case). She has the paper records of the Mnemonic Patent's first year, 2067: the first stored copy ever certified to
  testify as a person. Knowledge added on the history topics. Reveals `premise`: the bought days carry the founder.
- **Act 8, Epic: Whose Yesterday (finale).** Giver: Nadi Vale (returning; new goal: put the sealed account before
  the Civic Continuity Authority). At the succession hearing, the hero holds Halcyon's sealed account, Nadi's paper
  copies of the clinic code, and the people whose days carry the founder: Aya, the sellers from the station, Corin's
  last customers. Three endings set `memory_title`: `owned`, `held_in_trust` or `personal`. Each ending says what
  becomes of Aya's Tuesday.

## 5. The side threads

Threads grow only from finished story quests or from the hero's own pledges, never from an act's loose ends, which stay
the main thread's (`main-story.md`, section 7). A pledge is made to someone in no running act's cast, since an act's
people are protected while it runs.

- **Thread B, grown from the hero's own pledge: "The Sister's Debt."** At Black Rain Station after act 2, the hero
  promises Ines Okoro, the freelance guide, before she has joined them (a companion is protected, and in this
  playthrough she never joins), to help her earn enough to buy her sister's debt back from Helix (her
  public goal). The story that pledge starts: the debt is sold on to a broker who would take a day instead of silver.
  Its ending leaves a loose end worth more, and the story grows. It starts at Local and may climb to Regional. As one
  of the hero's own threads, it is never woven into the main thread or merged with it. The main thread's finale may
  read one of its facts (whether Ines's sister kept her days); that is a read, not a crossing.
- **Thread C, grown from an ordinary story: "Under the Chapel's Shielding."** During act 4, a story whose lead is
  Ilya Sorn's hooked fact `ilya-sorn-hunted` (Orison's diagnostics are narrowing down where he hides). Ilya asks the
  hero to move his shielded terminals before the diagnostics find the Null Chapel. The weave roll fails, so the story
  stays its own; its ending leaves a loose end worth more (a message on the terminal, addressed to the hero, that no
  one typed), and it grows. It may stay hidden to the end, and the hero may never learn who wrote the message.

## 6. Recurring people (Q-109, Q-117)

- **Aya Lin:** has lost a Tuesday (act 1); carries a stranger's afternoon in her copy (act 2); her day is one of the
  pieces at the hearing, and the finale says whose it is (act 8).
- **Corin Vass:** the day-broker and the truth's keeper (act 1); buys at Black Rain Station (act 2); is offered a Helix
  contract (act 5); his last customers stand at the hearing (act 8).
- **Brother Static:** asks the hero to find Aya's Tuesday (act 1); keeps the vigil from calling the afternoon
  prophecy (act 4).
- **Dex Marlowe:** never asks a sleeper's name (act 2); hides the copy-holders in the bunkhouse (act 5).
- **Nadi Vale:** may copy a clinic code onto paper (act 1); carries the warrant (act 3); her paper copies stand at the
  hearing (act 8).

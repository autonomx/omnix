# Sample main story: The Market Road, "The Lamp Under the Hill" (expanding story)

Status: **first draft, 2026-12-09, for the owner's review** (Q-99); revised the same day after an agent review. The
owner decided its open question: the bundle gains two factions and a history topic (section 1). The
starter town is the smallest bundled world: one town, a trade road, an abandoned quarry, a mountain pass and a northern
keep. The draft follows `main-story.md` and the approved Aurelia sample's shape (Q-122): the author's arc (part 1) is
what the bundle carries under `main_story`; act 1 is written in full; the later acts are summaries (Q-92).
The author's arc and its bundle content (section 1) are in the bundle since 2026-12-09 (`the-market-road/world.source.json`);
acts are written in play, so the rest stays a sample.

It was drafted from the starter town's public canon (`world.source.json` as built). Its people's secrets were read only
to make sure nothing here restates or contradicts them. Those secrets already settle where the sealed crates come from,
who carries them and who buys them, so this story leaves the crates alone and runs beside them. Ways read as in the
Aurelia sample. Check kinds used: notice, search, persuade, intimidate and sneak in act 1. Money is the world's
silver and copper.

---

## 1. The author's arc (world metadata, `main_story`): the destination

- **Title:** The Lamp Under the Hill
- **Premise:** The old builders sealed something under the hills, behind the quarry and the buried archway. Its light
  has begun to wake, and someone down the road wants all of it.
- **Question:** What sleeps under the hills, and does the Market Road keep it sealed, let it be dug out, or bind it to
  the town's own use?
- **Force:** `pressure:market-road:quarry-light`, *The light in the quarry*. An author's force must be a world id
  (`main-story.md` lines 79 and 776; publication checks every id), and the world has no faction or far-off person to
  carry it, so the force is the waking thing itself.
  - Public aims (the pressure's public text): something in the old quarry is waking, and what leaves the quarry
    carries it into town.
  - Hidden aims, sent to the arc writer only: what the old builders sealed under the hills is waking. Its light pulls
    at whoever handles it. The mill bandits are paid in it, and from National on the acts may bring in a new person
    from down the road who wants it whole (this draft's **Hesk Varro**, a lamp-maker whose lamps never go out, first
    met in act 5). Every chip that leaves the quarry weakens the ward on the buried archway. The bundle's text leaves
    the lamp-maker unnamed, so the act writer names them, and says "from National on": a person the world does not
    have is no name the throughline check keeps out of the early acts.
- **Opening (the prologue):** `quest:market-road:cellar-rats` (*Rats in the Cellar*, Bran's free night), for the
  *At the Rusty Flagon* opening. Each other new-game opening has its own (`openings`, Q-144): *A Spilled Load*
  (Market Square: Tomas's spilled onions and cloth, and a chip that glows), *The Broken Milestone* (Northern Road: riders up
  the mill spur, handcart wheels from the quarry track), *Dusk at the Quarry* (Old Quarry: fresh ruts) and *Runes
  in the Snow* (Glimmerdeep Pass: a cracked builders' ward). Each ends by reporting back in town.
- **Epic facts:** `ward_fate`, with the values `renewed` (the archway sealed again), `broken` (the light dug out
  whole) and `bound` (the light kept, lit and guarded by the town). Bundle content needed, below.
- **Tone:** Grounded and warm, with danger on the road (the world's own `safety_and_tone`). Small-town trust, trade
  under threat, a mystery in the hills (its three themes). Moderate violence.

The hidden aims build only on public canon: the three pressures (bandits on the trade road, the light in the quarry,
the failing ward), the closed quarry, Elandra's freely shared fact that the archway's ward is failing and what it keeps
is waking, the dark beacon at the Northern Watch, and the Frostbound Relic.

**Opening seeds while the main thread runs (Q-118).** *At the Rusty Flagon* seeds four quests:
- *Rats in the Cellar* is the arc's opening, so it opens;
- *Rumor at the Rusty Flagon* has a giver (Bran): it stays a world quest he may offer in play;
- *Lights in the Old Quarry* and *Bandit Trail* have no giver: each is withheld and offered once, on the first turn
  after act 1 ends that finds the hero at one of its places (the Old Quarry; the Northern Road or the Old Mill).
  Completing *Lights in the Old Quarry* lowers the force's own pressure by 30. The arc's clock is separate, so this is
  harmless, but the act writer sees that pressure fall during play.

**What this draft needs beyond the plan's rules:**
- **Bundle content (Q-99), built:**
  - a world fact `ward_fate`, with fact effects for each value: `renewed` lowers the light in the quarry and the
    failing ward by 25 and the bandits by 10, and the runes at Glimmerdeep Pass hold a steady light; `broken` raises
    the light and the ward by 25, and the quarry stands open; `bound` lowers the light by 15 and the ward and the
    bandits by 10, lamps lit from the quarry hang over Market Square, and the Town Council's standing rises by 20;
  - `hook: true` on Elara's freely shared fact `fact:elara:prices`, so thread C can start from it;
  - two factions (`faction:market-road:town-council`, `faction:market-road:northern-watch`) and a history topic,
    Elandra's freely shared `fact:elandra:builders` (topics history, builders, old builders, builders' ward), as the
    owner decided below.
- **Tiers in a small world (owner, 2026-12-09: add a faction and history).** The starter town had no factions and no
  history topics, so its National acts could only move pressures and its Ancient acts could add no knowledge. The
  bundle gains:
  - **the Town Council** (new faction): the town's elders, who license the market and pay the watch. Captain Aldric
    serves it. No leader is named, so the faction's own name is the only one the throughline check keeps out.
  - **the Northern Watch** (new faction): the keep's garrison and the beacon's keepers, led by Captain Bryn. Its name
    is already the watchtower's in canon, and neither faction is the force, so neither name is policed.
  - **the Builders' Ward** (new history topic): who raised the buried archway, what they carved on it, and that the
    old quarry was theirs before it was the town's. Its public text says no more than Elandra's freely shared fact
    does (the runes are a ward, and it is failing).

  Neither faction's public text touches the people's secrets: not the council's word to Aldric, and not the Watch's
  lost patrol or Thorin's desertion. The draft then reads:
  - **National** as "the whole road, from the town to Frost Haven": the council's and the Watch's standing, and the
    pressures by more than 10;
  - **Ancient** as the archway's builders: knowledge added on the Builders' Ward, the failing-ward pressure and the
    Icefang Alpha, the bestiary's deadliest creature;
  - **Epic** as the ward itself.

  The force stays the quarry-light pressure. Its name is public, so the act 5 reveal is that the waking light is
  behind everything, not a name the player has never heard. Until the force is revealed, the act check keeps its
  name out of the acts, a pressure's as much as a faction's or a person's (`rules/arc/threads.force_names`), so "the
  light in the quarry" stays out of acts 1 to 4.

## 2. The path in one playthrough

| Act | Scope | Title | How the hero's standing is earned | What is revealed |
|-----|-------|-------|-----------------------------------|------------------|
| 1 | Personal | A Wage in Stone | gets Elara's handcart back from a carter paid in glowing stone | nothing: it is a missing cart |
| 2 | Local | Let Through | finds out for Captain Aldric why the bandits let some carts pass | `link`: someone pays the mill bandits in glowing stone to keep the quarry track empty (the card appears) |
| 3 | Regional | The Mill Spur | walks the road with Mira and breaks the bandits' pay | nothing new; the pay's road is the act's own truth |
| 4 | Local | A Lamp at the Flagon | settles a quarrel at the Rusty Flagon over a lamp that never goes out | nothing; ties through Wenna's chips (a smaller act, Regional stands) |
| 5 | National | Beacon Dark | finds out for Captain Bryn why the beacon stays dark | `force`: the light in the quarry (the force word appears) |
| 6 | National | The Spring Caravans | keeps the road and the pass both open with too few guards | `title` and `question`: the card becomes "The Lamp Under the Hill" |
| 7 | Ancient | What the Archway Holds | stands with Elandra at the archway while the ward fails | `premise`: the light is what the builders sealed |
| 8 | Epic | The Lamp Under the Hill (finale) | the one the town, the keep and Varro all have to deal with | `ward_fate` is the hero's choice |

## 3. Act 1, written in full: A Wage in Stone

- **Scope:** Personal. **Giver:** `npc:elara`, at her stall in Market Square (the town is the hero's region, so she is
  among GIVERS). **Deadline:** 5 days from acceptance.
- **Premise:** Elara hired her handcart out for a week to a new carter, Wenna Rook. Wenna paid in a chip of glowing
  stone instead of silver, and has stopped bringing the cart back. Elara needs the cart for market day, and will mend
  the hero's gear for nothing for a week if they get it back.
- **Stakes:** Elara's handcart, and whatever Wenna has got herself into.
- **No story card.** Act 1 is exempt from tying to the story.

**Cast:**
- **Wenna Rook** (new): a carter new to town, strong, quick-tempered and short of money. She is the truth's keeper.
- **Sedge** (new): the mill's lookout, who meets the cart at the quarry track at dusk. He is the opposition.
- **Elara** (existing): the giver.
- **Bran** and **Mira** (existing): named by ways' conditions, so they are of this act's cast.

**Places and items:**
- **The quarry track turning** (new place, in the Trade Road region): where the quarry track leaves the Northern Road,
  with a broken milestone and deep cart ruts.
- **A chip of glowing stone** (new item, the package's own, handed over in stage 2): a flake of pale stone the size
  of a thumbnail that glows faintly in a closed hand.

**Hidden truth** (Wenna is its keeper): *Wenna hauls for the bandits at the old mill. Every dusk she takes empty
barrels up the quarry track and brings them down full of glowing stone chips. She is paid in chips nobody in town will
take, and she kept Elara's cart because the mill wants one more load before the new moon.*

**Stage 1. Who has the cart**
- **Ask Elara about Wenna** (talk to Elara about the cart or Wenna). Told: *Elara drops the chip on her counter, where
  it glows against the wood. "That's a week's hire. Try spending it." She sweeps it back into her apron. "She's a good
  carter. She was. Bring me the cart and I'll mend your gear for a week."* Sets
  `knows_the_cart`.
- **Ask Bran about the new carter** (talk to Bran about Wenna or carters). Told: *Bran polishes a tankard. "Drinks
  alone, pays in copper, leaves before dusk. Every dusk." He sets the tankard down. "Nobody leaves before dusk on that
  road unless they're going somewhere."* Sets `knows_the_cart`.

**Stage 2. Where the cart goes**
- **Look over Wenna's empty pitch** (a search check, at Market Square; `knows_the_cart` holds). Told: *Where Wenna
  keeps her mule there is grey grit from no road in town, and a flake of pale stone that glows when you close your
  hand around it.* Sets `found_the_grit`. Gives *a chip of glowing stone*.
  - **On failure:** *A stallholder asks what you're looking for, loudly, and Wenna hears of it by evening.* Sets
    `wenna_wary`.
- **Ask Mira about the quarry track** (talk to Mira about the quarry or the track). Told: *Mira leans in. "Every dusk
  a cart goes up the quarry track full of empty barrels and comes down slow. The quarry's been closed twenty years.
  What fills a barrel in a closed quarry?"* Sets `knows_the_track`.
- **Watch the quarry track turning at dusk** (a notice check, at the quarry track turning). Told: *Elara's handcart
  comes down the track behind a mule, Wenna at its head. At the milestone a lean man with a crossbow lifts a barrel's
  lid, and pale light spills out over his face before he shuts it.* Sets `saw_the_load`.
  - **On failure:** *The lean man calls down to you, pleasantly. "Road's closed at dusk. Bandits."* Sets
    `sedge_knows_you`.

**Stage 3. Why Wenna won't bring it back** (the reveal stage)
- **Ask Wenna straight** (a persuade check, target Wenna). Told: the hidden truth, in Wenna's voice: *"Empty barrels
  up, full ones down, to the mill. They pay me in those stones." She spits. "One more load before the new moon and I'm
  square with them. They said. I needed a bigger cart, and Elara's was there."*
  - **On failure:** *Wenna turns her back and goes on brushing the mule.* Sets `wenna_shut_out`. The other way stays
    open.
- **Show her the chip** (talk to Wenna; hold the chip of glowing stone). Told: the same truth, said with anger
  instead of shame: *"That's what they pay me. Stones." She closes her fist on it, and the light comes through her
  fingers. "I haul their barrels to the mill and I can't buy bread with what they give me."*
- Both set `wenna_confessed`, known.

**Stage 4. Settling it**
- **Face Sedge down for the cart** (an intimidate check, target Sedge; `wenna_confessed` holds). Told: *Sedge weighs
  you, then the crossbow, then you again. "Keep the cart," he says. "We'll find another." By morning Elara's handcart
  is back under its tarpaulin, and Wenna is drinking at the Flagon before dusk.* Sets `cart_returned`.
  - **On failure:** *Sedge lifts the crossbow just enough. "I'll remember you," he says. The cart goes up the track
    again that night.* Sets `sedge_remembers`.
- **Get Elara to hire Wenna** (talk to Elara about Wenna; `wenna_confessed` holds). Told: *Elara hears it out with her
  arms folded, then unfolds them. "You'll cart for me, in silver, and you'll bring that cart back every night," she
  tells Wenna. "And if the mill wants you, the mill can come and ask me."* Sets `wenna_hired`.
- **Take the cart back in the dark** (a sneak check, at the quarry track turning). Told: *While Sedge counts barrels
  by the milestone, you lead the mule off the track and down through the brush, and the cart follows with nothing in
  it.* Sets `cart_taken`.
  - **On failure:** *The mule brays. Sedge's crossbow bolt takes the cart's side board off.* Sets `sedge_remembers`.

**Opposition:** Sedge's goal is hidden: get one more load down to the mill before the new moon. His beats:
- When `knows_the_track` holds, the cart goes up an hour later.
- When `sedge_knows_you` holds, a bandit is seen in Market Square at noon, looking at stalls.
- When `knows_the_cart` holds, the rumour goes round the square: *"The old quarry glowed again last night.
  Brighter."* (Acts 1 to 4 keep the force's name, "the light in the quarry", out of their text.)

**Endings:**
1. **The Cart Comes Home** (`cart_returned`): Elara has her cart; Wenna is free of the mill. Sedge knows the hero's
   face.
2. **Silver, Not Stone** (`wenna_hired`): Wenna carts for Elara in silver. The mill is short of a carter.
3. **Taken in the Dark** (`cart_taken`): Elara has her cart; Wenna still owes the mill a load.
4. **Short a Cart** (no condition): Elara writes the cart off. Wenna goes up the road with it and does not come back.

Endings 1 to 3 set `elara_owes_you`; the package's own fact effect is a `waive` (provider Elara, offer
`gear-repair`, `days: 7`).

**Reward:** on completion, 15 silver and the experience for four stages (held to the level's budget).

**Scope check:** each ending changes a person's regard, goal or whereabouts (Wenna's new goal in ending 2: cart for
Elara in silver), an item, or one seller's offer. All Personal.

**Loose ends** (private):
- The chips come out of a quarry that has been closed for twenty years.
- The mill wants one more load before the new moon.
- A chip glows brighter at night than by day.

## 4. Acts 2 to 8, as this playthrough might go

The record after act 1: ending 2, *Silver, Not Stone*. Wenna carts for Elara; the mill is short a carter.

- **Act 2, Local: Let Through.** Giver: Captain Aldric (his public goal: keep the trade road open). The bandits stop
  every caravan on the road, but some carts on the quarry track pass untouched. The act draws on canon's *The Missing
  Guards* without repeating it: if the hero has found the guards, they saw the carts pass; if not, their horses' trail
  crosses the cart ruts. Ways: watch from the broken milestone (notice); bargain with Sedge (persuade, target); or
  follow a cart (sneak). Returning: Wenna (new knowledge: which nights the loads run), Sedge (new goal: find another
  carter). Reveals `link`: *someone pays the mill bandits in glowing stone to keep the quarry track empty*. The card
  appears, titled "Let Through".
- **Act 3, Regional: The Mill Spur.** Giver: Mira (her public goals: learn what is really happening on the road, and
  find someone to walk it with). The bandits will not move while they are paid, and no caravan comes through while
  they stay. Its truth: the pay comes down from the quarry every new moon, and the diggers who send it work at night
  under the old workings. It draws on *Bandit Trail* and on Elara's *merchant job*, whose caravans can move again if the
  pay stops. Returning: Mira (new goal: walk the road as far as the mill), Wenna (standing), Elara (new goal: get her
first caravan through the spur), Sedge (whereabouts: the mill). Ending effects at
  Regional: the trade-road pressure moved by up to 10.
- **Act 4, Local: A Lamp at the Flagon.** Giver: Bran (met in the prologue and in act 1; new goal: get the lamp down
  before the watch does). A traveller has hung a lamp that never goes out over the Flagon's door, and a chip like
  Wenna's burns inside it. Ties to the story through the chips. Smaller than the established scope; Regional stands.
- **Act 5, National: Beacon Dark.** Giver: Captain Bryn (existing; her public goal: relight the beacon at the
  Northern Watch). She is a giver once the hero has reached Frost Haven; in this playthrough Mira, who walked the road
  with the hero, brings them there. The beacon has been dark for ten days (canon). The act does not say why it went
  dark; its truth is why it stays dark. The watch's oil store has been sold down the road, cask by cask, to Varro's
  carriers, who move by night on the unlit high road. Varro (new person) is first met here, buying the last casks.
  Returning: Mira (new knowledge: where the oil casks went). Reveals `force`: *the light in the quarry*, the thing
  Varro, the bandits and the carriers all answer to. Pressures move by more than 10.
- **Act 6, National: The Spring Caravans.** Giver: Captain Aldric (returning; new standing: he trusts the hero since
  act 2). The town needs the road, Bryn needs the pass open for the spring caravans (her public goal), and Varro needs
  his loads through. There are not enough guards for all three. Ending effects at National: the Town Council's and
  the Northern Watch's standing (which one the hero stood with). Reveals `title` and `question`: the card becomes "The
  Lamp Under the Hill".
- **Act 7, Ancient: What the Archway Holds.** Giver: Elandra (existing; her public goal: read the runes on the buried
  archway). She reads the ward at the Glimmerdeep while it fails. The Icefang come down from the heights, the Icefang
  Alpha among them, and the failing-ward pressure climbs. Knowledge added on the Builders' Ward: the old quarry was
  dug to reach what the archway seals. Reveals `premise`: the light is what the builders sealed.
- **Act 8, Epic: The Lamp Under the Hill (finale).** At the archway, with the Frostbound Relic (canon), the hero
  decides `ward_fate`: `renewed`, `broken` or `bound`. Each ending says what becomes of the people from the first
  morning: Elara's stall, Wenna's cart, Bran's lamp.

## 5. The side threads

Threads grow only from finished story quests or from the hero's own pledges, never from an act's loose ends, which stay
the main thread's (`main-story.md`, section 7). A pledge is made to someone in no running act's cast, since an act's
people are protected while it runs.

- **Thread B, grown from the hero's own pledge: "Bran's Slate."** During act 2, the hero promises Bran to help keep the
  Flagon calm, paid and orderly (his public goal). The story that pledge starts: a carter who will not pay his slate
  starts a fight every night. Its ending leaves a loose end worth more, and the story grows: Bran builds a network of
  carters who bring him the road's news (his other public goal), and it costs him. It stays Personal or Local. As one
  of the hero's own threads, it is never woven into the main thread or merged with it. The main thread's finale may
  read one of its facts (whether the carters stood with the town); that is a read, not a crossing.
- **Thread C, grown from an ordinary story: "A Third on Every Price."** During act 4, a story whose lead is Elara's
  freely shared fact `fact:elara:prices` (every price on the road is up by a third), hooked in this draft's bundle
  content. Someone is buying up the square's salt and lamp oil ahead of the spring caravans. The weave roll fails, so the
  story stays its own; its ending leaves a loose end worth more (the buyer pays in coin minted down the road), and it
  grows. It may never meet the main thread.

## 6. Recurring people (Q-109, Q-117)

- **Elara:** short of a cart (act 1); waiting on her caravans (act 3); her stall is lit, or dark, by the finale's
  choice (act 8).
- **Wenna Rook:** hauls barrels for the mill (act 1); knows which nights the loads run (act 2); stands to be squared
  with the mill or not when the pay stops (act 3); her cart is in the finale's ending (act 8).
- **Sedge:** the mill's lookout (act 1); looks for another carter (act 2); is at the mill when the pay stops (act 3).
- **Bran:** knows the carter leaves before dusk (act 1); has a lamp over his door he did not hang (act 4); his lamp
  is in the finale's ending (act 8).
- **Mira:** knows what goes up the quarry track (act 1); walks the road with the hero (act 3); brings them to Frost
  Haven (act 5).
- **Captain Aldric:** asks why some carts are let through (act 2); in act 6 must choose between the town's road and
  the keep's pass.

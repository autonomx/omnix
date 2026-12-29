# What the Hollowmere playthrough changed

Status: built on `main`, 2026-12-29. This is the record of the rules that changed, by system; the
[playtest report](playtest-hollowmere-2026-12-28.md) says how each fault was met. Where this note and an older design note
disagree, this one is newer. The notes linked in each heading keep the reasons for the systems themselves.

Two kinds of campaign meet the changes differently. **Every campaign** has the changes to how a line is read, how a rule
decides and how an outcome is told. **Only a campaign begun after them** has what is worked out when a world is written or
a campaign begins: a quest's steps, named rooms, plain gear in the markets, the watch, townspeople's days, seated offices
and the wording of what was already stored. Those items say "new campaigns".

## 1. Reading typed lines

([improvements after Vesper-9](improvements-after-vesper-9.md), section 1.) Each is a correction with its example line in
`session/turn/corrections/`, unless another file is named.

**Two things in one line**
- The second of two wares bought, two things put away, or two things asked of one person is done, not dropped. "A stew and
  an ale, and we eat and drink them" is both, eaten and drunk there.
- "For all of us", "for each of us" buys one for each. What is bought for the company is no gift to hand over afterwards.
- What the first act already did is not told as left: a skin filled while drinking, a gift that settled the asking, going
  home while at home.
- A thing picked up is offered to be put on. A wage agreed to and "come with me" are one act.
- What the line asked of somebody who isn't here is told with the road to them.

**Food, drink and sleep**
- "I eat a meal" is eating, never gathering or a try. "I drink my fill of the water here" is drinking even when the reading
  says only "provisions".
- A meal or food from the pack shared with a companion, or with the hero's kin, is one for each.
- "We sleep for sixteen hours" sleeps that long, also when the hours came as a plain number. "Home" is the town of the
  hero's own house or room, and is never asked about.
- Lying down in a bed already paid for doesn't buy it again, and sleeping rough is no night in a bed.

**Trade**
- "Which ware" is answered with the wares on sale; "what is for sale" with what all the traders here sell; a look over one
  trader's wares with theirs.
- A price is talked down only with somebody who names one. A thing picked up from a stall is bought.
- More of what the hero already carries is bought from whoever sells it, not looked for in the pack.
- Something to be made is found by its name in the singular or plural, and what could be made is listed.

**People**
- A title is no name: "the captain", "sister" and a word like it is asked about by the person, never as somebody new. Kin
  are found by "my mother", "my brother".
- Somebody sought who is elsewhere is told where they are, as far as the hero would know.
- "Come and live with us" is no place in the party. "Will you mind the child?" is no order to stand guard. "Will you keep
  our home?" is asked of a partner or grown close kin.
- Work, a child to raise, who rules, a petition and a bounty are each answered by what the rules know, or told where to ask.
- A power given up, and a retraining asked of somebody, are answered in talk with their price.
- A kindness to the hero's own horse simply happens.
- A hug, a song or a lift given to the hero's own child is said to the child. "I pick up Tamsin" was refused as recruiting.
- "Come with me, we ride to the market", said to somebody already along, is the journey.
- **Something handed over with a word is handed over.** "I apologise to him and give him six copper back" was a talk: he
  pocketed the coins in the telling, and they never left the purse (`session/turn/second_act.py`).
- "What do I do next?" is answered from the quest log, and "What powers could I learn?" from what is open to learn.

**Quests**
- A line that is a story's way in its own words does that step, as a talk, a try, a gift or a purchase.
- A quest named to the person its step asks for is that step; named to anybody else it is told from the log.
- A thing a quest showed or handed over is read again by looking at it.

A question that ends "Shall I …?" and is answered "yes" plays the card it asked about (`rpgTurnOffers.ts`).

## 2. Quests and stories

([quests](design/quests.md), [main story](design/main-story.md), [dynamic quests](design/dynamic-quests.md),
[deep quests](design/deep-quests.md).)

- **One act for each way.** A way through a step asks one thing of the hero on one turn, because a turn plans one act. The
  storyteller is told so, and a story that asks two is sent back (`rules/quest/marks.one_act`).
- **Ways an earlier choice closed** are offered nowhere, and so is a way that needs what only another way handed over.
- **A refused draft is mended**: the job that wrote it is told what was wrong and tries again, up to three times.
- **A thing somebody has** is bought, asked or taken from them, and doesn't lie about. A story's price is paid to them.
- **Handing over what a way is about** counts as the word it asks for, and talking somebody round has its own card beside
  the one that hands the proof over.
- **Deadlines** are told when the quest is taken and in the log. A later stage's hours begin when it does.
- **A step that only reports** offers to tell its giver. The giver knows it is done and what they pay.
- **An ending the giver never learnt** isn't thanked for. Somebody who saw it knows how it ended.
- **Somebody a quest asks for** who never leaves home is found at their own door while the quest asks for them.
- **What a quest does for a group**: one done for a person of a group raises the hero's standing with the group by 5, once,
  unless it is a broker's job or its author wrote what it does (`rules/consequences.QUEST_STANDING`).
- **A quest the hero has taken up runs to its own end**: no act or force move the storyteller writes can close it, the
  world's own finale included. What the world's author wrote still may (`rules/consequences.effects_come`).
- **A main quest that names no experience** pays what one of the hero's level does, the finale the most; an errand stays at
  50 a step. The finale of the
  world's story paid a level 18 hero 200, and the chapters before it 900 (`rules/quest/arrival.py`).
- **The epilogue tells what lasts**: what the world's own story made true, and the last six outcomes of the campaign. It
  read out all 97 changes of a long one (`rules/consequences.epilogue`).
- **A choice is never made by a card alone**, and a card for a way says the way's own words.
- New campaigns: a quest written as sentences gets steps that can be played, one at a time, ending with its giver
  (`genesis/worlds/quest_objectives.py`).
- In them, "escort the cart from one town to another" starts in the first town, and hiding, climbing, persuading or
  recalling does such a step only when the player's line was for that quest. Hiding from the watch used to finish the
  escort of a cart the hero had never seen, with its pay. New campaigns.

## 3. People, talk and memory

([real people](design/real-people.md), [dialogue](design/dialogue.md), [memory](design/memory.md),
[routines](design/routines.md).)

- A speaker is told: what broke in on the scene today, the faiths and offices anybody here would know, what they heard, how
  a quest the hero did for them ended, what they hand over and what it costs, the hero's name once they know it, and which
  room or week they also let.
- What somebody keeps to themselves is found by its own words in the hero's line, and a step that got it out gives it to
  their answer to say.
- What somebody wants first is named by the way and offered as cards.
- Somebody paid, talked round or brought something remembers it, with what the hero was after.
- People go by their name, and never by their title alone. A stranger doesn't know the hero's.
- Somebody whose price was met knows it, and doesn't ask for it again (`rules/dialogue/asks.settled_lately`).
- A companion may be quoted when the turn's own outcome says they spoke (`narration/lore_links.reported_speaking`).
- A person lent to a quest or met over a drink goes back to their own day after it.
- **What a person's description says they hide** ("secretly takes bribes") is told to nobody: not in a look, a talk, the lore
  page or a linked name (`rules/secrets.outward`).
- Speakers know the land they live in, whatever the hero calls it.
- News of what the hero did isn't told to the hero as news. A war, an office or a wedding is told with its names.

## 4. Party, romance and family

([party](design/party.md), [family](design/family.md).)

- "Not yet" to a vow says how near it is when the last few points are missing.
- A quiet hour together, at the end of a day the hero has talked with someone they are courting, brings them 3 points
  closer, once a day. Before, only the same two daily lines did (the owner agreed on 2026-12-29).
- A wedding, a courtship step and a game are told as a scene, with what the rules decided; before, the storyteller was asked
  for the person's answer alone. The guests are named, the hero's own kin among them.
- **The home's keeper** may be a partner or grown close kin.
- **The home follows the hero's own house.** A house bought in the town where the home is rented becomes the home, with its
  keeper and children. A home whose holding ends moves to another house or room of the hero's there, and is lost only when
  there is none (`rules/family/home.moved_to`).
- "Are there children who need a home?" is told from the ties: who here has nobody to raise them.
- "Who is minding Tamsin while we're away?" is answered with who keeps the child, and how long one may be left alone.
- A child born and not yet named is told of as born.
- A companion with a day of their own doesn't tell of it as though they had been away from the hero.
- A day keeps a place for a companion's own story beside the game master's events; before, the day was always full.

## 5. Checks, fights and powers

([checks](design/checks.md), [combat](design/combat.md), [powers](design/powers.md), [enemies](design/enemies.md).)

- A search at a cost says what it cost, and tells what else lies there.
- A power that harms, used on somebody who is no foe, is asked about first, unless the line says harm is meant.
- A power with nothing left to strike is told so. A power a foe resists is told as half taken, and a weakness by the name
  the hero tried.
- An hour given to a power is practice of its skill, and several hours of practice last that long.
- Quarry is told where the quest meets it. A hunt goes to its own ground and fights it there; ground that is hidden is told
  by where its road comes out.
- **A hidden place can always be found**: the most a search is ever asked is 20 (`rules/unfound.HARDEST`). Places the game
  master hid could be out of every hero's reach.
- A kind named for its place is told and counted by its kind ("two Skull Hollow Gutterlamps").

## 6. Needs, rest and health

([needs](design/needs.md), [items and rest](design/items-and-rest.md),
[disease and medicine](design/disease-and-medicine.md).)

- Free water fills the skins and eases thirst in one act.
- What the body says is said once in a turn, not again after a wait that ended for it.
- A short rest tells a badly hurt hero that it mends no wounds. A sleep of more than fourteen hours is "the clock round".
- With no room, the bed let here and a rough sleep are offered as cards.
- Where nobody heals, the nearest who do are named, and someone who is no healer says so. One worn down with no wound is
  told what mends it.

## 7. Trade, property and travel

([economy](design/economy.md), [world economy](design/world-economy.md), [travel modes](design/travel-modes.md).)

- A world's own "Water Skin" in the starting pack is the game's waterskin. The starter town's hero carried one that could be
  filled and one that couldn't (`genesis/worlds/gear_kit._definition_id`).
- **A week in a room** costs no less than three of its keeper's nights (`economy_figures.ROOM_NIGHTS`).
- What was left in a room whose rent ran out is told, with when it ran out.
- Buying shows what a holy day shuts. A shop is open while anyone who serves there is at work, and no card leads to a door
  that will be locked.
- A hired horse goes back to its hirer from anywhere, and can't be given away. "I ride" says where the horses stand when
  they aren't here.
- New campaigns: where no stall sells a weapon, a tool stall sells plain gear (`rules/economy/plain_gear.py`).
- An order for more than ten of something is told that ten are the most sold at one time. It was cut to ten, paid for, and
  nothing was said.
- Somebody the story made a seller of food, with no wares of their own, sells what the town's provisions stall sells.
- A request board with nothing to take tells who wants hands today, for how long and at what wage.
- Asked to sleep where the hero has no room, while their own house is a few doors off, the game names the house and offers
  the walk there. It named only the inn, and in a town with no inn they slept in the street.

## 8. Politics, belief and the world

([politics](design/politics.md), [belief and culture](design/belief-and-culture.md),
[weather and seasons](design/weather-and-seasons.md).)

- **Offices a world left empty** can be stood for, given or backed. The first place asks a standing of 25 with the polity.
- A sitting is known to whoever lives on the polity's ground: when it sits, who sits, and what is before it. A levy called
  up is told with its size, when it is ready, and that it is decided.
- A vote for a matter that isn't before the council is asked back with what is.
- A bribe or a favour with no matter announced says so, and is no petition. A petition already heard isn't rolled again.
- Word of one trouble comes round once in three days at most, not once in one. A hero who slept and ate heard the same three
  troubles "stir again" or be "held in check" on every waking. Its end is still told at once.
- **"What does the law hold against me?"** is answered by the law here: whose it is, what the hero is wanted for and what
  the fines come to, or that it holds nothing they know of. It was answered by how the groups regard them.
- At an arrest, coin offered "to look the other way" is a bribe; it was read as given, and paid the whole fine. A line that is
  no way out of the arrest is answered with what the fine comes to. A fine paid is no practice at defence.
- The arrest's other ways out ("Go quietly", asking for a hearing, a bribe where one may be had) are cards, and so, before one
  of the watch, are "Pay your fines", "Turn yourself in" and "Reclaim your things". They could only be typed.
- A bribe offered to one of the watch who has not stopped the hero is asked about first; the coin went as a present.
- The wanted board can be read where the watch keeps its post, also when it is empty and also when the line names no card:
  "I read the wanted board" was answered with "There is nothing like that here to look at."
- "I pick the lock" in the cells is a try at the cell's own lock. It was aimed at the town's strongbox, and refused.
- **A hero in the cells is told how they stand** when they ask: where and by whom they are held, for how long, and
  what may be tried. The hearing's card named no law (`rules/crime/court_card.stay_told`).
- A dry spell breaks in snow where the winter never thaws, and rain and snow keep to their own sides of freezing.
- New campaigns: a Forge world seats its named people in their offices, opens in the season it was written in, and has a
  watch where a group keeps the gates.

## 9. The storyteller and the game master

([storytelling](design/storytelling.md), [scene prose](design/scene-prose.md),
[game master directions](design/game-master-directions.md).)

- The storyteller is given who here is the hero's family, the hour and the weather as the rules read them, and whose words a
  told line are.
- The check of its claims takes an outcome that names several people in any words.
- What a free act may not come to (nothing in hand, no one's mind changed) is marked for the storyteller as a limit. It was
  told as the end of the tale: "your hands are no fuller, and those who listen keep the opinions they came with".
- The game master is told the hour and what the day has room for, and isn't asked once the day is full.
- A move of a person that it proposes is kept with the rest of its answer. **Before, any answer that moved somebody was lost
  whole**, since 2026-12-23.

## 10. The screens

- Every kind of note a die can carry has its place on the screen. **Before, a game, a contest or a check that a perk touched
  answered with an error page**, though the turn was kept.
- The quest log shows a deadline, and the quest named as finished last is the last one finished.
- A skill whose practice is full says so on the turn's card, with what a point would buy.
- The library sends the parts of a written world that its panels read, not all of it (192 MB for this world, every two
  seconds while a world was being written).
- A long campaign's page is less than half its size, and is made in 0.6 seconds, not 2.1 (day 38 of this one). It carried
  the journal's own notes, which no screen reads, and made every townsperson's day anew for each question about one.
- Vesper-9's openings give their heroes the weapon and the coat they were written with. Its bundle named its openings twice,
  so the first half of what was written for them was dropped without a word. A test reads every bundle for that.
- "Set the difficulty to hard" and "What settings can I change?" are answered with where the rules of play are set. They were
  sent to the game master's screen, which can't change them.
- The journal counts days as the clock does. It gave the day of the year ("Day 311" on the campaign's eleventh day).

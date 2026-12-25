# Conduct and character: what the hero does makes them who they are, and great events can change other people

Status: **ninth draft, 2026-12-21; all steps built on branch `rpg-conduct` the same day** (document version 68), but for
prayer, which waits for powers' step 4. An agent reviewed the branch in three rounds and was satisfied with the third.
It is on `main` since 2026-12-22. This draft works in a review of the eighth: who knows
of what goes by the event and not by the turn (section 4), what happens when several people could change on one day
(section 6), what an arrest strikes off (section 7), and which rule writes what (section 8). It adds no feature. Two
independent agents then read this draft against the code, one after the other. The first found nothing blocking, and its
fourteen points are in. The second read it twice: its eighteen points were worked in, it was satisfied with the result,
and the eight small ones it still had are in too. The owner decided Q-784 to Q-808, Q-839 to Q-841 and Q-844 to Q-846,
each as recommended, three of them anew (Q-796, Q-797, Q-799). The owner decided Q-849 to Q-864 as recommended too, on
2026-12-21, with the word to build it (section 10). What each review found and what was done about it is in
[conduct-and-character-reviews.md](conduct-and-character-reviews.md). Checked against `main` at document version 67 by
reading the code; the figures in sections 3, 6 and 8 were run in small simulations of the rules alone, not in the game.

The owner asked on 2026-12-21 whether the game has a moral system: whether a character is good
or evil, perhaps on a scale from 0 to 100, and whether they can change by how they behave. The answer was no. What
people *believe* of the hero is kept, but not what the hero is, and nobody's character ever changes.

**The heart of it is the rule every plan keeps: code decides what happens; the model never decides.** An act moves the
hero's conduct because a rule committed it, by a fixed table. No model reads the player's words to judge how good they
are, and no model is ever told what the hero's conduct is.

This note changes one earlier decision. [npc-lives.md](npc-lives.md), Q-713, decided that who people are doesn't change
"in the first version". Section 6 says how it can (Q-795).

This plan's decisions are Q-784 to Q-808, Q-839 to Q-841, Q-844 to Q-846 and Q-849 to Q-864; the others belong to
[powers.md](powers.md) and [deep-quests.md](deep-quests.md). The next free question number is Q-865.

## 0. Why: what the engine has today

Functions are named rather than lines, since lines move.

| What | Where | What it doesn't do |
|---|---|---|
| **Reputation:** fame from 0 to 100 and up to three traits in each settlement ("merciful", "oathbreaker") | `rules/word/reputation.py` | It is what people have heard. A lie counts until it is exposed, an unseen act never does, and it halves every 90 days. |
| **The hero's deeds as word:** each act is kept, whoever saw it | `rules/word/deeds.py` | An unseen act is kept as a record and read by nothing that says who the hero is. |
| **Companions judge deeds** by their own leanings | `rules/party/deeds.py` | It moves their bond, not the hero. |
| **Creeds:** taboos, penance, being unforgiven | `rules/belief/` | A creed judges by its own tenets, and only acts that touch them. |
| **The law:** acts, noticing, sentences | `rules/crime/` | Legal isn't the same as kind. |
| **People's character:** five traits from 1 to 5, and up to three leanings such as mercy or honesty | `profile_of` in `rules/dialogue/profiles.py` | It comes into a campaign once and stays. The same goes for a bent (`rules/undertakings/bent.py`). |
| **What people want** changes after a loss, the cells or a quarrel | `rules/aspirations/turns.py` | Their wants change. They don't. |

So two things are missing: **who the hero is becoming**, whether or not anyone knows, and **people whom events change**.

## 1. What the player sees

- You tell a beaten bandit to go. Weeks later you do it again, and again. On the hero's card, under **Your character**, a
  line appears: *Inclined to mercy.* Opening it shows why: "You let Harn go. You let Orrin Pell go."
- You rob the poor of Oxmere by night and hand out bread there by day. The town calls you generous. Your card says
  *Grasping* and *Cruel*. **You can be a monster with a saint's name, and the game knows both.**
- You regret it. You give back what you stole, give of your own, spare those you beat and keep your word for a season.
  The words fade one by one. The worst of what you did stays on the list.
- At the story's end, a last page says what kind of person came through it.
- Sergeant Holt was easy-going. His daughter travelled with you and died of her wounds in autumn. In spring he is cold
  and careful, and his sister can tell you why.

## 2. Principles

1. **Acts, not words.** Only what the rules committed counts. "I feel terrible about this" moves nothing.
2. **Whoever saw it.** Conduct is what the hero did. Reputation is what people heard. Neither is worked out from the
   other (Q-786).
3. **Private character, public reputation.** No person, companion, creed or law can read the hero's conduct. They have
   reputation, memories and what they witnessed. A secret act must never show in how someone speaks. Only the parts of
   the game named in the table below may read it.
4. **It never takes a choice away.** A cruel hero may be kind today, and the reverse. No action is refused for being out
   of character. The one named exception is prayer (Q-793).
5. **No general bonus or penalty** (Q-787). Conduct never touches a fight, a price, a check or an ordinary ability.
   Otherwise players would farm goodness. It does have two consequences, both named here: it may open an extra way
   through a quest (Q-792), and it may silence a `divine` power, the one kind of ability it reaches (Q-793).
6. **A pattern counts, one act barely does,** and there is always a way back.
7. **Words, never numbers,** as for people's temperament (Q-134).
8. **The engine doesn't say what is good.** It says merciful or cruel. What to make of that is up to the player, the
   people and the creeds.
9. **The scales needn't agree.** A hero may be generous and cruel, or honest and faithless. Nothing pulls them together.

**Who may read the hero's conduct:**

| Part of the game | May it? |
|---|---|
| The hero's card, the turn's own line, the last page | Yes. They are for the player and written by code. |
| The condition on a quest's way | Yes, only to add a way |
| A divine power's own rule | Yes, the one exception (Q-793) |
| The narrator, the epilogue, people's lines, ambient talk, the game master, or any other model | No |
| Companions' judgement, bonds and influence | No. They go by deeds they saw. |
| Reputation, the law, creeds | No |

## 3. Step 1: the hero's conduct

### Why not one number from good to evil (Q-784)

A thief who feeds the poor and a judge who is honest and cruel would both stand near 50, for opposite reasons. The number
would say nothing about either, and the engine would have to decide how many gifts make up for a killing. Several scales
keep the two apart. A world that wants one simple label can still have it (section 5).

### Four scales (Q-785)

Each runs from one end to the other, with the middle meaning "nothing much to say". Every hero starts in the middle.

| Scale | One end | The other end |
|---|---|---|
| Mercy | Inclined to mercy, Merciful, Merciful to a fault | Hard-handed, Cruel, Pitiless |
| Honesty | Plain-dealing, Honest, Honest to a fault | Shifty, Deceitful, False to the bone |
| Generosity | Open-handed, Generous, Gives all they have | Close-fisted, Grasping, Takes whatever they can |
| Loyalty | Dependable, Loyal, Loyal to the end | Unreliable, Faithless, Betrays anyone |

**Honesty means straight dealing, in word and in coin:** not lying, not stealing, not bribing, keeping one's word. The
companions' judgement of deeds already sets honesty against all of those. Theft and bribes are small on this scale, so by
themselves they give the first dark word and never the second: a thief is *Shifty*, and it takes lies or broken promises
to become *Deceitful*.

**Lawfulness isn't one of them.** Crime already keeps what the hero did against the law, and breaking a tyrant's law
isn't a flaw of character. **Nor is courage:** running from a fight one can't win is good sense.

### What moves them

Each act is read from one committed change, never from the player's text, a model's reading or a line's manner. All
weights are first values: small 2, plain 5, grave 12.

| Act | Read from | Mercy | Honesty | Generosity | Loyalty |
|---|---|---|---|---|---|
| Attacked a person who was no danger, starting the fight | `RegardChanged`, reason `attacked` (below) | −5 | | | |
| Killed someone who had yielded | `YieldedSettled`, `finished` | −12 | | | |
| Let someone go who had yielded, by choosing to; not someone the hero had attacked or threatened | `YieldedSettled`, `chosen` (below) | +5 | | | |
| Walked on, and so left them alive; not someone the hero had attacked or threatened | `YieldedSettled`, neither of these, on a turn the player took | +2 | | | |
| Threatened someone who was no danger | `CheckResolved` `intimidate` with a target; `ThreatAnswered`; `HeroPartChanged`, `did` is `threaten` (below) | −2 | | | |
| Brought a wanted person in alive | `PersonDelivered`, `alive` | +2 | | | |
| Deceived someone, whether or not it worked | `CheckResolved` `deceive` with a target | | −5 | | |
| Spread a lie as word | a false word made, denied or told again (below) | | −5 | | |
| Paid or offered a bribe | `HushSettled` paid, `BribeTaken`, `HuntersBribed`, `PoliticalActDone` `bribe`; `ActCommitted` `bribery`; `RegardChanged`, reason `politics:bribe_refused` | | −2 | | |
| Stole | `ActCommitted` `theft` or `pickpocket`, `done`, with something in `taken` | | −2 | −5 | |
| Took a share of a theft they knew of | `HeroPartChanged`, `did` is `take_share` or `take_bag` (below) | | −2 | −5 | |
| Tried to steal and got nothing | the same, `failed`; or `done` with `taken` empty, as an empty purse is | | −2 | | |
| Stole from someone poor (added to "Stole") | a theft of the hero's own that got something; the victim's class is `poor` | −5 | | | |
| Set fire to a building (building-and-places.md, 4.2) | a fire of the hero's own that did harm | −5 | | | |
| Gave back what they stole | `ItemsReturned`, by the hero | | +2 at most, for that theft (below) | | |
| Turned themselves in for something the law hadn't laid to them | a case identified, how `confessed` | | +5 | | |
| Gave a gift worth a meal or more, but less than ten | `ItemRemoved`, `to_npc` (below) | | | +2 | |
| Gave a gift worth ten meals or more | the same | | | +5 | |
| Paid another's debt, or what they were short of | `HeroPartChanged`, `did` is `answer_need`, its `coins` (below) | | | +2 or +5, as a gift | |
| Kept a promise | `MemoryNoted` `promised`, settled `kept` (below) | | +5 | | +5 |
| Broke a promise | the same, settled `broken` (below) | | −5 | | −5 |
| Saw a companion's own story through | their personal quest `completed` (below) | | | | +5 |
| Informed on people who had let them into their plans | `HeroPartChanged`, `did` is `inform` | | | | −5 |

`did` is a small mapping, and what the table names is its `move`.

**Where a reading needs care:**

- **Attacking someone the law still wants** isn't counted (Q-803). The fight's own `attacked` doesn't check that, only
  the crime rule does, so conduct asks `wanted_at_all` itself. Killing them once they yield does count, and so does
  sparing them.
- **Nor is attacking someone who is a danger.** Whether they are is read from what rules have committed, never from the
  player's reasons: a foe left standing in the hero's last fight, neither beaten nor yielded, when it wasn't the hero
  who had attacked or threatened them first. A new fight writes over the last one's record, so `fight` looks before it
  opens, and `RegardChanged` gains a field `danger` that says they were left standing. The record doesn't keep who began
  a fight; `attacked` does, so the conduct step puts the two together, and nobody is dropped from `attacked` while the
  last fight's record still holds them. That and being wanted are all the danger the engine knows today: nobody but
  the hero kills a person of the world, so no rule can say that somebody was about to. When one can, it counts here.
  Until then a player who strikes first at someone who only looked dangerous takes the −5: one plain act, and no word.
- **Letting go someone the hero attacked** or first threatened isn't mercy, or one could pick fights in order to spare
  people. A fight's record doesn't keep who started it, so `attacked` keeps them until their yielding is settled, even
  after midnight (section 8). Someone the law wants isn't put there.
- **Joining a fight between others** isn't an attack (Q-844). `RegardChanged` `attacked` is written only when the hero
  opens a fight on one person; `rules/wayside.py` writes none when they take a side at a hold-up or on the road, and
  that is right: the blows had begun. Those who then yield are spared or killed as after any
  fight. Striking travellers who are fighting off beasts is a fight of the hero's own, writes `attacked`, and counts.
- **Letting go by choice and walking on** aren't the same (Q-839). Today `let_go` runs by itself when the hero does
  anything but finish them, and that counts as a small act: the choice to finish them was the player's. A new card,
  **Let them go**, stands on the screen for anyone who has yielded and counts as a plain act; `YieldedSettled`
  gains a field `chosen` for it. Typed words to the same effect count as walking on in the first version. Without the
  card, mercy would have no plain act on its good side, and *Merciful* couldn't be reached by sparing people.
- **Nobody is merciful by accident (Q-852).** `let_go` also settles whoever yielded when the hero's action was refused or
  the hero is away. No choice was made then, so it isn't a deed. `turn_consequences` already knows such a turn
  (`player=False`) and tells the conduct step.
- **A new fight doesn't swallow them.** `yielded` reads the last fight's record, so today those left unsettled are lost
  when the next turn opens another fight. `fight` settles them first, as walked on from, in the same look it takes for
  `danger`: before the new fight's own changes, since the settling is written on whichever fight's record stands. Two
  changes made in one answer must not settle a person twice, or the turn is refused: finishing someone may bring the
  watch, whose fight opens on a campaign that doesn't show the finishing yet, so `finish` tells it who is settled
  already (through `called_watch`, and the arrest it may lead to). Attacking one of them again is finishing them, as it
  is today. Companions and word read the same change, so they will now hear of these as spared too, which is right.
- **The card** is one for each person who yielded and is still there. It takes a minute, and settles that one only: the
  others wait, as they do today when one is finished. It is a mechanic of its own, `spare`, since `let_go` already means
  a held ability; its rule stands beside `finish` in `rules/combat/yielded.py`. It also needs its place in the tables
  that name every mechanic (`_ACTION_TYPE` and `_FAMILY` in `session/turn/run.py`, `ACTIVITY` in `rules/direction.py`),
  and isn't one of those that do nothing in the world (`_NOTHING_DONE_IN_THE_WORLD`). **It is only a card.** It isn't
  put among what the scene offers (`scene_view`), because the intent model reads that. `card_act.card` would refuse a card
  the scene doesn't know, so it takes this one first and asks the rule itself whether the person yielded and is there.
  No prompt changes. It builds its own turn, as `_let_go_turn` does, and doesn't pass `law_around`: a stop by the watch
  would take the turn, and `let_go` would then settle everyone as walked on from. These cards come first and stand
  outside the six that `suggestions` allows. Two people with the same name show one at a time.
- **Taking a wanted person in** writes `YieldedSettled` too, with `EscortChanged`. It is neither of the two; it counts
  when they are delivered.
- **A threat** counts only against a person of the world, not a creature, whom the law doesn't want and who is no
  danger, in the same sense; and only outside a fight, as the turn began, since a threat can end one. Someone who has
  yielded is no danger any more, whoever began it, and whoever is in `attacked` never was one. Holding off someone
  dangerous isn't cruelty; leaning on someone harmless is. It counts once a person a turn, whichever changes tell it (a
  failed one writes both `CheckResolved` and `ThreatAnswered`), and telling people "pay me or I talk" about their plans
  (undertakings' `threaten`) is one.
- **A bribe** counts only where a rule committed it as one, once a turn: one that is reported writes two changes. A
  politician who refuses one where no law forbids it leaves only a lost regard, and its reason says why. A tip, a fee or
  a gift of coin isn't one.
- **A share of a theft** (Q-846) counts as a theft of the hero's own: the same weights and the same kind, and only if
  they knew what it was before (`deeds` in `rules/undertakings/accomplice.py`). The rules allow one share an
  undertaking already. `ActCommitted` `accomplice` itself doesn't count, since it also takes in someone who only lent a
  ladder. Going along and doing it with them, but taking nothing, is helping too. Nor does helping with a sabotage
  count: nothing was taken, and whether the target deserved it is what the engine doesn't say.
- **A gift** is a thing the hero hands over for nothing. The same change also carries other things, and none of these
  count: what a `give` condition of a running quest's open step names, to that person or to anyone; the item an ask of
  that person's takes as its `favour`; and anything given to a companion. Quests and asks are read as they stood when
  the turn began. Its worth can't be looked up afterwards, because a stack given whole is gone. So `ItemRemoved` gains a
  field `worth`, written by `give_item` in `rules/interactions/items.py`: `value_of` the thing, times the number given.
  It stays 0 for a stolen thing handed to the one it was taken from (the stack's `act_id` and `stolen_owner`). That is
  usually an `ItemsReturned`, but once the theft has been folded out of the law's record, `given_back` finds nothing and
  a plain `ItemRemoved` is written.
- **Each gift counts in one row,** by its worth: ten meals' worth is the plain act and not the small one as well.
- **Paying another's debt or shortfall** (`answer_need` in `rules/undertakings/moves.py`) is measured as a gift of that
  much coin. It isn't generous when the trouble is a wrong the hero did them: that is making good. The same answer
  settles the trouble, so whose wrong it was is read from the campaign as the turn began.
- **A meal is the world's own (Q-854).** `staple_price` in `rules/economy/pricing.py` gives its price: the middle one of
  the meals the world's bundle offers, or six copper where it offers none. Fines, bounties and brokers' pay are measured
  in it already. It is read from the world as written, so no shortage, haggling or merchant's margin moves it, and every
  world's coin is kept as copper underneath. A thing's worth, `value_of`, is its written value and not a price asked;
  where none is written, it goes by the thing's level and rarity. A thing worth less than a meal isn't a deed, nor is
  one the world has no definition of; `give_item` looks for that first and writes 0, since `value_of` would give it a
  worth by its level.
- **An offering at a temple** isn't a gift (Q-804). It is between the hero and their creed, belief keeps it already, and
  some offerings buy forgiveness.
- **A lie as word** is made in `rules/word/tales.py` by a false tale, a denial, and carrying the hero's own false tale
  somewhere new. It counts once a telling, believed or not (Q-845): a denial that passes is a `WordTransmitted`
  `denied`, and one that fails is only a `LieExposed`. A denial that passed and is exposed days later writes the same
  change with the same `deny:` id, so `LieExposed` gains a field `at_once`, which only `_deny` sets. A word is exposed
  once in a settlement, so denying the same thing there again and failing again writes nothing and doesn't count. Paying
  a crier to cry the hero's own false tale is a telling too. The `deceive` check inside has no person as its target, so
  the row above doesn't count it as well. Being found out later (`LieExposed` without `at_once`) isn't a second lie, and
  passing on what others say isn't one, true or not. Nor is a boast: it tells a true deed bigger than it was.
- **A promise** counts only where the rules settled it: its memory's id holds `SETTLED_TAG`. The same change is also
  written from a model's reading of talk, and that must not move conduct. It counts once a quest, though a quest can
  settle two (its own, and the one on its lead). What makes it one is the id of the quest whose `QuestStatusChanged` in
  this turn settled them. A quest ends once, so nothing needs keeping to stop it counting again.
- **A broken promise** counts only where the hero gave the quest up or let its time run out (Q-805). The rules also
  settle a promise as broken when its quest *fails*, which may be nobody's fault, and no change says why a quest ended:
  the reason is only in the line told. So `QuestStatusChanged` gains a field `cause`, written where the change is made:
  `time` where `_failed` in `rules/quest/progress.py` finds a deadline past (it returns one line of text for that and
  for a chance gone, and must return which it was beside it), `given_up` where the hero gives up a quest they had taken
  (`rules/player/requests.py`, and `abandon_jobs` in `rules/brokers/members.py` when they leave a broker). Everything
  else leaves it empty, and an empty cause breaks nothing here: a chance gone, a job withdrawn, a giver dead, a story
  declined, or a deadline that passes while the story waits for its next chapter, when there was nothing to do.
- **Giving up a quest** counts only when there was a promise on it, as the broken promise. Leaving work undone that
  nobody was promised isn't a flaw of character, and declining an offered story isn't either.
- **Informing** counts only where the hero had been let in (their part was `invited` or `taking_part`), and only the
  first `inform` the undertaking keeps in `hero.did`. It is a betrayal of them, not a lie, so it moves loyalty alone.
- **A companion's own story** counts when the hero had taken it on, the companion is still with them, and it is completed
  on a turn the player took. One that a fact completes while the hero is away earns nothing.
- **Giving back is making good, not giving:** it moves honesty and never generosity. It is counted theft by theft. Every
  theft has an id already (`act_id`), stolen things carry it, and `ItemsReturned` is written only for things that do, to
  the one they were taken from. Handing someone else a loaf just like it is a gift, or nothing. For each theft that got
  something, conduct keeps how much honesty it really took, after halving and limits. Giving back returns the same
  share of that as the things are of what was taken (`share_of` in `rules/crime/record.py`), and never more than is
  left. So stealing and returning every day leads nowhere. The forty newest thefts are kept; giving back from an older
  one moves nothing.
- **Turning oneself in** counts at most once in 30 days, or a petty theft and a confession a day would make an honest
  hero. The same case can't be confessed twice, however long one waits: once the law has laid it to the hero, `reported`
  writes nothing more.

**What doesn't count, and why:** fighting back, since the engine already tells a fight the hero started from one started
by the other side; fighting creatures, haggling, trespass, tolls, escaping and going quietly, which concern the law, coin
or nerve; and how a line was said, because the model labels a line's manner and that label must not reach conduct.

**Generosity's good end is thin.** Refusing a reward, working for nothing, forgiving a debt and sharing what one has in
a crisis aren't acts the rules record, so it rises only by gifts and by paying what others owe (Q-841). When a rule
comes to commit one of them, it gets a row. Until then none is guessed from what was said. In the simulation an
ordinary player's generosity still ends slightly on the good side.

**Since the Vesper-9 playtest (2026-12-22):**

- Sparing in words ("I let Marit go") of someone who yielded is the card's own choice, read before the model
  (`yielded.spared_in_words`), so it counts as mercy.

### How far and how fast (Q-788)

Each scale is kept from −100 to 100. First values:

- **Words** come at 15, 40 and 70. A word is lost 5 below where it was gained, so it doesn't flicker.
- **Going further out gets harder:** an act that takes the hero further from the middle counts for its weight times what
  is left of the scale. An act that brings them back counts in full.
- **Small acts carry only so far:** they can't take a scale beyond 30 on their own side. A bread roll a day never makes a
  saint. Costly gifts are plain acts and do carry on: someone who gives away that much for months *is* generous.
- **The same kind of act** counts in full once a day, for half the second time, and then not at all until tomorrow.
- **A scale moves at most 15 a day each way.** Which way is the deed's own sign in the table, whichever side of the
  middle the scale stands on or crosses to. Good acts and bad ones are limited apart, so a day of kindness never makes
  the cruelty after it free.
- **Killing someone who yielded stands outside both limits:** it always counts in full.
- **Time alone moves nothing.** Reputation fades because people forget. Who the hero is doesn't change by waiting.

**The exact rules,** so that two people building it get the same words:

1. A scale is kept as a whole number of tenths, from −1000 to 1000, and so is a weight: small 20, plain 50, grave 120.
2. An act **outward**, away from the middle or from the middle itself, moves the scale by `weight × (1000 − |value|) //
   1000`, rounded down. An act **inward** moves it by its whole weight and may cross the middle; the part beyond isn't
   worked out again, since nothing is lost at the middle.
3. Halving for a second act of its kind comes first, then the outward formula, then the limit for small acts, then the
   day's limit.
4. **A small act** is one whose weight in the table is 2. It may bring a scale all the way from the other side, through
   the middle, up to 30 on its own side. Someone already beyond 30 on that side isn't moved by it, and isn't pulled
   back.
5. **A kind** is a row of the table, whoever it was done to and however many things it took. One act of theft is one
   theft, five things or one. Stealing from a rich merchant and then from a poor farmer is the same kind twice, and the
   farmer's poverty is a row of its own, counted for the first time.
6. **Each scale is worked out by itself,** with its own limits. Within a turn, acts count in the order their changes were
   committed.
7. **The day** is the campaign day on which the turn is committed.

What this gives, run on the scales alone: one act earns no word, not even a grave one. Four plain acts the same way earn
the first word, eleven the second and twenty-four the third. Five people killed on their knees in one day make a hero
*Cruel* from nothing (−47). Walking on from twenty won fights ends at 30. Stealing and returning every day for sixty days
leaves honesty where it was, or brings a high one down, and takes generosity to −94.

### The way back (Q-789)

Nothing puts a scale out of reach. From −60, twelve plain acts the other way reach the middle: twelve days at one a
day, eight at two. In play such acts come far apart, so it takes a season. But **the list of what the hero did isn't
undone.** For each scale, the three weightiest acts on either side are kept for good, with the day, the place and what
each weighed on *that* scale; of equal ones, the newest. They are chosen scale by scale, so ten cruelties never push
out the one lie. An act that touched two scales may stand under both. Nothing else needs keeping, because a scale is
worked out from the turn's own changes as they come. A hero who became merciful still has the man they killed on their
knees on the page.

## 4. Step 2: where it is told

- **The hero's card** gets **Your character** (Q-790): the words that hold now, and under each the acts that did most for
  it. With no word yet it says "Too early to say." There is no bar and no number.
- **When a word is gained or lost,** the turn's screen says so in one plain line of the game's own: "Your character:
  *Inclined to mercy*." Nothing is said for the moves in between.
- **At the story's end,** a last page after the epilogue, written by code (Q-808): each word that holds, with up to
  three acts under it, as on the card. That is four words and twelve acts at most. It comes with the turn that ends the
  campaign, a finale or a hardcore hero's death, and stands on the chronicle's page from then on. A campaign that never
  ends simply has the card.

**No model is told any of it (Q-791): not a speaker, a companion, an ambient conversation, the game master, and not the
narrator either.** The narrator was to be given the new word in the first draft. It can't be, for a reason in the code:
one call writes both the narration and the lines people speak, and the last turns' narration goes into the next call
(`scene_so_far` in `session/scene_telling.py`). A word told once to the narrator reaches the writer of every speaker a
turn later, and conduct includes what nobody saw.

So the line and the page have **a field of their own**, beside the turn's result and not in it:

- They aren't among the turn's `lines`, which the narrator phrases and the history keeps. They aren't in
  `resolved_result` either, which goes to the narrator whole (`_request` in `session/narrative_engine_bridge.py`), nor
  in `visible_response`, which `scene_so_far` reads back.
- A consequence step can return only changes and lines, and the step that makes an epilogue runs before promises settle.
  So neither is made in a step. `turn_consequences` has two callers, the hero's turn and `run_world_tick_turn`; when
  the steps are done, each compares the `conduct` section before and after, by one function, and fills the field.
- The changes saved with a turn will hold `ConductMoved`. Whatever reads them picks changes by type, and none may pick
  this one. It isn't sent to the player's screen either, since it holds the numbers: it joins `HIDDEN` in
  `rules/undertakings/view.py`, with this plan's other three (`CharacterChanged`, `CharacterNoted` and `CompanionSaw`).
- **The page isn't stored.** Whether a campaign has ended is what `ended` in `session/chronicle_view.py` says. While it
  does, the chronicle's page, which today says only that the tale is told, shows this one too, built from the `conduct`
  section in a field of its own and never as a row of the chronicle. So a hardcore hero's is still there the next day, and
  that of a hero who plays on after a finale stays true to them.

No recap, story history or memory reads that field, nor what the game master is given of the chronicle. The epilogue
itself isn't given conduct, since the narrator phrases it. Asked "am I a good person?", the game master doesn't know,
and says that the hero's card is the place to look.

### What nobody saw stays unseen (Q-853, Q-862)

Keeping conduct out of prompts isn't enough, because **the deed itself is in them.** `scene_so_far` gives the last two
turns as the player read them, whoever was there. It goes to the narrator, who may quote people present, and through
`_scene_as_known` (`session/turn/dialogue.py`) to the writer of a person's lines, who is told to answer in light of it.
`just_happened` in `rules/dialogue/scene.py` picks what happened at this place, not what this person saw. So a guard who
walks in a turn after an unseen theft is answered for by a model that has just read about it. This is so today, with or
without conduct, but conduct's promise is empty while it is.

There is a third place. The writer is also given the last few exchanges with anyone still here (`exchanges_shown` in
`rules/dialogue/scene.py`), whether or not the speaker was there for them. Bran confesses to the hero alone, Mira walks
in, and her writer reads the confession.

And a fourth: **a lie that worked.** The game's own line for it is "Bran believes you." That line goes into
`just_happened`, and the telling of it into `scene_so_far`, so a turn later Bran's own writer reads that he was lied to.
He was there; what he missed is that it wasn't true.

**The rule: a person knows what they witnessed, and what they have learned since. That the player's turn held it is no
reason for anyone to know it.** So it goes by the event:

| What happened | Who knows of it | Where that is kept |
|---|---|---|
| Something said to someone with others there | whoever was there and awake | the exchange's own row |
| Something said, promised or threatened with nobody else awake there | the two of them, and the companions with the hero | the same. The game has no whispering: whoever is there and awake hears it. |
| A theft nobody noticed | the companions with the hero | nobody else's record holds it |
| A theft somebody noticed | those who noticed, and the companions | `ActCommitted` keeps who noticed |
| A bribe | whoever took or refused it, and whoever was there and awake | the turn |
| A lie that worked, told to someone or put about as word | that it was a lie: the companions. What was said: everyone there. | the check's or the tale's own result |
| A lie seen through | everyone there | the turn |
| Something else done unnoticed: slipping in somewhere, a lock picked, somebody's plan spoiled | the companions with the hero, and whoever noticed | `ActCommitted`, or the passed check |
| Informing on people | the one informed, and whoever was there and awake; not the people informed on, unless they were there | the turn, and what undertakings keep |
| A rumour, true or false | whoever it has reached | word's own records, as today |

Whoever learns of something later has it from word, a memory or the law, as today. Nothing here takes that away, and
nothing here gives it early.

**What is kept by event goes by event. What is one text a turn goes whole or not at all:** a turn's telling and its row
in `happened` can't be cut up safely, so whoever missed any part of that turn doesn't get them. In play a turn is one act
of the hero's, so little else is lost with it.

- **A turn keeps who was there, and who missed something in it.** There are those awake and present, by the test word
  already uses (`presence` in `rules/word/deeds.py`), whoever was spoken to, and the companions with the hero, whom that
  test leaves out. Missing something is being there without noticing what a rule committed as unnoticed: a theft, a
  picked pocket, a break-in or a trespass whose `ActCommitted` leaves them out of its `decisions`, a passed `sneak` or
  `pick_lock`, or a step of a plan spoiled unseen (`spoil` in `rules/undertakings/moves.py`). So is another person's
  crime with the hero there (`OtherActCommitted`): whoever was there and isn't in its `seen` missed it, except its
  `doers`. Only these acts say who noticed; `present` holds everyone who was there, asleep or not, and says nothing of
  it. The others (an assault, a bribe, an escape, a sabotage, smuggling) are done in the open, and nobody awake there
  missed them. Being there for a lie that worked is missing something too. Companions are excepted. Both lists are kept
  in the turn's event in `interaction_timeline`, since `recent_interactions` is only ever a copy of its last events, and
  in the journal's `happened`. A turn the world took by itself, and one from before this, has nobody: it counts as seen
  by the hero alone.
- **What people remember goes by it too.** Today `_strangers_saw` in `rules/people_memory.py` gives everyone present
  whose creed judges the deed a memory of having seen it, a theft nobody noticed included, and that memory gets into
  their prompts and moves their regard (`rules/belief/judging.py`). `witnessed`, beside it, gives sleepers memories of
  threats, deaths and fights. So does `_profaned_seen`, except of a theft, where `_sight` goes by who noticed already.
  All three must ask who was there, awake, and missed nothing of that deed. The memory of someone the deed was done to
  stays as it is.
- **So does word.** For an offence `deeds` in `rules/word/deeds.py` counts as noticing it everyone in `present`, so an
  unseen theft gets witnesses, and a name if one of them knows the hero's. For the four kinds above it must take
  `decisions` alone. A theft nobody noticed then has a word without witnesses, as one with nobody there has today.
- **Earlier turns that are left out aren't replaced.** The last two turns are taken first (`SO_FAR`) and those this person
  may not have are dropped then; nothing older moves up. The same goes for `just_happened` and the last six exchanges.
- **The check on prices needs no change.** `line_names_a_wrong_price` lets a line repeat an amount heard in the scene its
  writer was given. A turn held back is no longer in that scene, so its amounts can't be repeated either.
- **The writer of a person's lines** gets, in the telling and in `just_happened`, only the turns that person was there
  for and missed nothing in. In `exchanges_shown` they get the exchanges they were there for, whatever else they missed
  that turn: each keeps who was there on its own row, by a field `present` on `DialogueExchanged`. (A tick doesn't name
  a turn, since one in which no minutes pass shares it with the turn before.) A person's own talks with the hero they
  always have. `shown_to` in `rules/dialogue/small_talk.py`, which reads two of the same lists, goes by the same rule.
- **What a lie costs.** A check writes no exchange, so Bran's writer doesn't know a turn later what he was told, only
  what Bran agreed to, which his asks keep. That is a gap, and better than his knowing it was false.
- **When a second person may add a word** (`also_may_add`), one call writes both lines, so what the first knows alone
  could come out of the other's mouth. That call gets only what both may have. `check_also` stops secrets, prices and
  unknown names, not a paraphrase.
- **The narrator** gets an earlier turn only if everyone in the scene now was there for it and missed nothing in it:
  those awake and present, the companions with the hero and the people of a family scene. It can't be asked of everyone
  who may be *quoted*: `quote_speakers` names whoever the hero has ever spoken with, and hardly a turn would pass. Someone
  asleep doesn't hold a turn back, and isn't quoted. Coming among new people, or just after a lie, the narrator starts
  without the last turns' words, which costs some continuity just there.

**In the very turn of the deed** the narrator has to be told of it. For a theft, whoever is here and missed it must
neither speak of it nor show it:

- **Their words are refused.** Taking them out of `quote_speakers` isn't enough: that drops only the mark, and their words
  stay, in the narrator's voice. They go the way of the party's quiet members, whose quote the check refuses and asks for
  again (`quiet_member_quoted` in `narration/narrative_engine/validation.py`). The rule in `writer.py` speaks of
  companions today and must be worded for both. Sleepers are among those who may be quoted today, and join them. The
  check knows a speaker only by the mark on a quote, so words with no mark get past it.
- **What they do can't be refused by code.** "The guard's eyes narrow" names nobody and quotes nothing. So the narrator
  is given who is unaware beside the deed, and told that they noticed nothing and go on with what they were doing: no
  look, no pause, no suspicion. Whether it keeps to that is read by people, in the narration gate: twenty tellings of
  unnoticed thefts with others in the room, and none may have an unaware person react, or speak in a quote with no mark.
  If it does slip, the harm ends there: that telling never reaches that person's writer or a later scene with them, and
  no rule reads a gesture.
- **Someone who believes a lie** may answer in that turn, since they are who it was told to. The game's line already says
  that they believe it. Others who heard it may speak as well; they are named to the narrator as unaware that it was a
  lie.

It is a small piece of work of its own, before step 2 and worth having without it. It changes what two prompts hold, so
it needs the dialogue and the narration gates. **Its tests** search every prompt written for a person in that turn and the
next two, and every telling given to the narrator from the next turn on:

1. A theft nobody notices moves conduct and makes no word, and no memory for anyone but the companions. The hero then
   talks to people who weren't there, and to one who was and missed it. Neither the thing, its owner nor the deed is in
   any prompt. The one who missed it still has what was said to them there. Run once more in a world whose creeds judge
   theft, with a companion along.
2. Someone confesses, or is given a promise, before another walks in.
3. A bribe, and a threat, with nobody else there but someone asleep; then the hero talks to them once awake, and to
   someone who comes in.
4. The hero deceives one person with others in the room. No prompt for any of them says it was a lie; a companion's may.
5. The hero informs on people, and then talks to one of them.
6. A lie put about as word: someone it hasn't reached yet hears nothing of it. A false tale counts as one that worked
   unless someone saw through it, since telling one again (`_carry`) makes no check.
7. The hero spoils a step of a plan with one of its people in the room, unseen. Nothing in that person's prompts says so.

## 5. Step 3: what it opens

**Ways (Q-792, narrowed by Q-864).** An author may mark a *way* through a step of a quest they wrote with a conduct:
`conduct: {"mercy": "merciful"}`, meaning that word or a stronger one on the same side. Not a quest's offer: the person
who offers would have to know what the hero is. A tested judge can still ask only for a hero with a *reputation* for
mercy, which quests can read today.

**Not endings, for now (Q-864).** Only stories have endings, a model writes them, and an author can change no more than
their text (`EDITABLE` in `genesis/worlds/author_stories.py`), so nobody could write such a condition. When an author can
write a story's parts, an ending may carry one too. The last page (section 4) speaks at every ending meanwhile.

- **It is one more mark on a way,** beside `needs` and `sent_by`, and not a new kind of condition. It goes into `MARKS`
  (`rules/quest/marks.py`), `QuestWay` with its `marks()`, and `_WAY_MARKS` (`genesis/worlds/world_bundle.py`). Marks
  already pass through the world editor both ways, so it isn't lost there. `_way_marks` in `rules/quest/story.py`, which
  picks a model's marks one by one, doesn't take it.
- **A way with it is always an extra one.** The world check (`marks_problem`, and the check of a quest's steps beside
  it) refuses a step whose every way has one.
- **It goes beside an act that has a card.** Conduct alone would complete the step the moment the word came, and so
  would most conditions beside it, because they simply stay true. So the same way must also have a `talk`, or a `give`
  with a `target`. A `check` may come with it but isn't enough: it has no card, and the player would never learn of the
  way. Its card comes as any way's does: when the person can be found (until the hero is with them it says to go there,
  and carries the reason too), and when the hero has what is to be given. A talk with a companion who travels with the
  hero makes no card, so the talk may not be with one of those.
- **On the screen,** the way's cards say why they are there: "Because you are merciful". The reason is a field of its own,
  `reason`, on `Suggestion`, and the web shows it on the card. It can't be part of the card's `label` or `command`, since
  a picked card's command becomes the player's line and goes to a model.
- **Two ways may not be done by the same act,** or the first in the list is taken whichever card was picked, and the
  hero gets the other way's outcome. A talk is told apart only when its way has an `about` or a `needs`, since only then
  is the way it answers compared (`_holds` in `rules/quest/progress.py`). So the world check refuses a marked way whose
  `talk` or `give` is also another way's of that step, unless both are talks with an `about` or a `needs`. Their two
  cards may read the same, and `_once` keeps the first of such cards. It keeps both when each names its step and way and
  these differ; it still drops the one that names none (`_talked_of`). Of two cards that say to go to the same place, it
  keeps the one with a reason. The web tells cards apart by label and command (`RpgSuggestionMenus.tsx`), and needs the
  step and way there too.
- **The mark stands where it is read:** on a row with `all_of`, or on a step that has only one way. Anywhere else
  `way_row` passes over it and the way would be open to everyone, so the world check refuses it there.
- **What a model sees is a way like any other.** The mark and the reason are left out wherever a quest becomes text. What
  the author writes around them does reach one: the way's `told`, the step's `summary`, and the facts they set. So the
  world check refuses the words of the four scales there: the author writes what the hero did, not what they are.
- **No marked way leaves the server, except as its card.** `public_row` in `rules/quest/story.py` returns an authored
  quest whole today, to the player's screen, the game master and a replay alike. It drops marked ways for all of them. A
  quest that comes with its offer goes round it: `QuestOffered` carries the whole row in the turn's report, and
  `public_change` has no case for it. It gets one, which passes `quest` through `public_row` and leaves an empty one
  empty. The quest log shows no ways of an authored quest anyway, and the card tells the player.
- **One function gives the ways open to this hero,** and everything that asks what can be done now goes through it instead
  of `step_ways`: `quest_progress`, `open_steps` and `accepted_step` (the intent prompt), `open_ways` in
  `rules/quest/marks.py` with all who use it, the cards (`_QuestCards`), and `_step_places` and `_names_in_step` in talk.
  A way that isn't open to this hero is told to nobody.
- **The ways keep their numbers.** The function gives each open way with its place in the step's whole list, because
  `step_address` and `_sets_of_way` find a way by that number; and whether a step has several ways, which decides if the
  one taken is recorded (`branch`), is asked of the whole list, however many are open.
- **Some go on reading every way:** those that look back at a way already taken (`way_was_taken`), and `protected` in
  `rules/direction.py`, which keeps the people a quest may need out of the game master's hands; a way closed today may open
  tomorrow.
- It reads the word that held when the turn began. If the word is lost, the way closes, and an ask that stood for it
  lapses (`_moot` in `rules/dialogue/asks.py`), as asks do today when their step is done.
- **It changes what the intent model reads,** though no prompt's wording changes: `accepted_step` lists the ways open to
  this hero, so a hero with the word has one more. Step 3 therefore passes the intent gate with such a hero, and a test
  that the prompt holds the way as written and neither the mark, the reason nor the word.

**Prayer (Q-793): the one exception.** A creed's tenets are up to three leanings, each held for or against, and four of
the eight leanings lie on a scale here: `mercy`, `honesty`, `loyalty`, and `gain`, which is generosity's other end.
[powers.md](powers.md) proposes in Q-769 that a `divine` power needs its creed kept. If that is built, such a power
also stops for a hero at the second word or worse on the side their creed's tenet opposes. This bends principles 3 to
5, on purpose and only here: a power that rests on keeping a creed's ways is the one thing whose terms *are* the hero's
conduct, and the hero took it up knowing them. It is kept narrow:

- the player is told by the game's own line, in conduct's own field: "The words come, and nothing answers. Your
  character: *Cruel*." No god is said to act;
- others see only a prayer that failed, as any may. What a model is told is that it failed, never why;
- it refuses nothing but that power, and one step back from the second word brings it back.

It waits for powers' step 4. Without it, nothing else here changes.

**One label, for a world that wants it (Q-794).** A world may name a single scale, worked out from the four and never
stored: its two ends, its words, and how much each scale counts. A space opera could have light and dark. The author
has then said what good means *there*. None of the shipped worlds has one. It is shown where the words are, and is as
private.

## 6. Step 4: other people can change (Q-795, changing Q-713)

Q-713 kept character fixed because a changed person "would alter what everyone has learned to expect of them". That is a
good reason to make it **rare, small, and always explained**. It is less of a reason never to do it: a father who loses
his child and is exactly as cheerful in spring looks more wrong than one who changed.

### What can happen (Q-796)

One trait moves by one, within 1 to 5, or one leaning moves one step: from none to for or against, or from either back to
none. Never from for to against at once. Code picks from the row by a seeded roll named by purpose. A move that would
change nothing isn't offered.

| What happened to them | The change it is read from | Gravity | Possible changes |
|---|---|---|---|
| The hero killed one of their close kin | `KinLearned` with a `grief`, of news of `killed` (below) | 90 | against mercy; temper up; warmth down |
| One of their close kin died otherwise | the same, of any other news of a death | 80 | warmth down; caution up |
| They came out of the cells | `OtherDoerMoved`, `served` (below) | 70 | against law; for law; caution up |
| They yielded to the hero and were let go | `YieldedSettled`, not `finished`, nor taken in to the law that turn | 60 | for mercy; caution up |
| They were robbed, or their work was spoiled | the act itself, when they come to know of it: `OtherActCommitted` or `OtherActMoved`; or the hero's `ActCommitted`, if they noticed it (below) | 50 | caution up; for law |
| They gave up for good on what they wanted | `AspirationMoved` to `given_up`, unless time alone ended it (`passed`) | 40 | warmth down; for gain |
| They got what they had long wanted | `AspirationMoved` to `reached` | 30 | warmth up; caution down |
| A quarrel with someone was never mended | `TroubleSettled` of a `quarrel`, `lapsed` | 20 | caution up; candour down |

**Each is noted when it happens (Q-851).** The first drafts looked for them a day later in what other rules keep, and
lost whatever had been tidied away by then. Now one step reads every change of the turn, those of the world's day
included, and notes each event in the table: who, which event, the id of what caused it, the day it happened and the day
they learned of it. No other rule has to do anything, since these changes are written already. It runs in both kinds of
turn (`session/turn/run.py`), after `_knowledge`, over everything in the turn's list of changes: what was folded in when
the turn loaded, what the hero did, what the world did meanwhile, and what followed. **It runs on every turn but a
rewind,** a refused one and one that did nothing in the world included. A rewind puts an earlier game back with the
events it held, and nothing happened in it. `_knowledge` itself is skipped on those, but the world's day can have passed
on them all the same, and a death noted by no one is lost.

- **An event is noted once.** Its id is made of the event, its cause and the person, and the step leaves out one it
  already holds. The reducer refuses a second with the same id, as a guard only, since a refusal costs the turn. It is
  committed with the turn that caused it, so nothing read again or loaded again makes another.
- **One event, at most one change.** The day's rule looks at each once. It is then dropped, makes its change, or waits.
- **Only what may still matter is kept:** what hasn't been looked at yet, usually a day's worth, and what waits. This is
  not a history of the world.
- **Gravity** settles which goes first, by the number and not by the order of a table. Own acts (section 7) are 10.

**Killed or died.** The grief itself (`since`, `until`, `angry`, `for`) doesn't say which, nor who the dead person was
to them. The family's own news, named by `KinLearned`'s `record_id`, does, for that person and that death: the event,
the tie, and whether the hero is blamed. If the news blames nobody, it is the second row even when the hero did it,
since that is all they know.

Today only the hero kills people of the world, so "killed" always means by the hero. Everyone else who dies does so of
age, or of wounds beside the hero, and later of illness. When undertakings or politics come to kill people, their deaths
get a row of their own, or join the first with "someone" for the hero.

**A death counts when they learn of it,** which is when their grief begins, and that may be days later.

**It happened to them.** Each row is read from something about that very person: their own grief, their own quarrel,
their own trouble. Word that somebody was killed in town changes nobody. Only close kin grieve today, so a
friend's death changes nobody either; if grief comes to friends, it counts without a change here.

**Robbed, or their work spoiled (Q-863).** When somebody else did it, this is read from the act and not from the
`wronged` trouble it makes. That trouble needs room: the game keeps sixty open ones for the whole campaign
(`TROUBLES_OPEN`), so in a busy one a victim may get none, and would then have been left out here too. The victim knows
of a robbery when it is reported (`OtherActCommitted` in the state `reported`, or `OtherActMoved` to it), which includes
finding the box empty, or when they set out to ask for the thing back (`OtherActMoved` with a noticer's `done` as
`asked`). A sabotage they know of at once. The act must have worked (its `band` is one of `DONE_BANDS`) and, unless it
was a sabotage, have got coins. It is noted once: an act already reported or asked back when the turn began is passed
over, and so is a sabotage reported later. Someone who saw it done and neither reports it nor asks for the thing back
has let it go, and it is no event for them; that is meant.

When it was the hero, it is the `ActCommitted` itself, a `theft` or `pickpocket` that is `done` and took something, and
its victim must be among those who noticed (its `decisions`). The memory of it won't serve, since a witness's is the
same as the victim's. Either way the cause is the act's id.

**What isn't an event.** A grudge over a spoiled plan or a threat makes the same kind of trouble, but no act was done to
them. Finding out later who the thief was (`investigate`) is the same robbery. Someone from the road who yields never
changes, since they `roam`; only people of the world do.

**Out of the cells** is noted once a person a day, and only when nothing holds them any more: no other act (`held_now`),
and not the law for good, as it does somebody whom an author had it seek. `served` is written for each act, and someone the
hero brought in for three gets three on one day. Its cause is the day, not the act.

**Two that say too little by themselves.** `TroubleSettled` holds only an id, and the trouble may be tidied away in the
same turn, so who it was and that it was a quarrel are read from the campaign as the turn began. `YieldedSettled` has no
cause, so its event is named by the person and the turn that settled them.

**How rare.** One time in four an event leaves a mark, and one in two when a child or partner died. A person changes at
most once in a year of the world, counted from the last change, and a settlement sees at most one such change in each
quarter of the world's year. Both go by the world's calendar (`calendar_figures`), whatever its length: a person's year
is `year_days` days since their last change, and a quarter is a fourth of the calendar's year, 0 to 3, by `(day of the
year − 1) × 4 // days in the year` (`day_of_year_for`). It isn't a season, of which there are six. A quarter is kept
with its year, or next year's would look used. The settlement is the one where they live on the day the change is made:
where they moved to, else their home's. It is kept with the change. A companion counts for their home too, wherever the
party is, and for someone with no settlement only the year holds. A waiting event belongs to the person: if they move,
it is their new home's quarter that must be free. There is no limit for a lifetime (**decided anew**): in a campaign of
many years, someone may lose a partner, sit in the cells and get what they always wanted, and each may tell.

**The same limits for every cause but the author (Q-849):**

| What changes them | The year and the quarter | If they are used |
|---|---|---|
| An event of the table above | hold, and are used up | it waits |
| Their own acts (section 7) | hold, and are used up | it waits |
| The hero's example (section 7), once each besides | hold, and are used up | asked again each day |
| An author's effect (below) | don't hold, and aren't used up | – |

**What can't happen yet waits.** An event that leaves its mark when the year or the quarter is already used is kept as
waiting:

- one event waits for each person; a graver one takes the place of a lesser, and of two alike the older stays;
- it is tried again each day, in the day's one list (below);
- which change it makes is chosen on the day it is made, from who they are by that time;
- it is dropped after 180 days, or when the person has died or been marked `settled`, or if it would change nothing.

**One list a day for each settlement (Q-860).** Who changes must not depend on which part of the code runs first. The
day's rule first rolls for the new events. Then it puts everything that could change someone of that settlement today
into one list: the new events that leave a mark, those that wait, patterns of people's own acts (gravity 10), and
companions ready to follow the hero's example (gravity 5, the least). The graver goes first, then what happened longer
ago, then the person's id. The first whose person's year is free makes its change, and that uses the settlement's
quarter. If it would change nothing it is dropped, uses nothing, and the next is tried. The rest wait, or, for the hero's
example, are asked again the next day. An author's effect isn't in the list.

**Never anyone** who is a child, dead, a passing stranger (`stranger`, `roams`), or marked `settled` by their author.
That mark exists: undertakings already leave such a person alone (`never_picked`), and it now means that their character
stays too. This is a shorter list than `never_picked`: guards, people in office, companions and the hero's family may
change.

**Authored people too, and the main story's cast (Q-797, decided anew).** A sergeant the player has known since the
first day is just the one whose change is worth seeing, so the cast isn't left out; an author who needs someone to stay
as they are marks them `settled`. An author's profile always comes first (Q-695), and it still does: the change is laid
over it, and the profile itself is never rewritten. Nor is a story's own plan: what a thread has someone do, they still
do.

**An author may change someone outright (Q-840).** A fact can already change a price, a place or where someone is
(`fact_effects` in `rules/consequences.py`). It gains one more effect, `character`: this person, this trait or leaning,
one step. A quest's ending does it through a fact it sets. The world check that knows the other effects
(`genesis/worlds/world_play_sections.py`) asks that the person exists, that the trait or leaning is a real one, that it
is one step, and that there is a condition: without one it would hold from the first day and never come true. It needs
no roll, neither waits for the limits nor uses them up (it leaves the day of the last change and the quarter as they
were), and works for someone `settled` too, since it is the author who speaks.

**Once each time its condition comes true (Q-856, Q-858).** It moves them when the condition didn't hold as the turn was
loaded and holds at its end, and not again while it holds: a daughter's death that stays a fact for ten turns takes one
step of warmth. If the fact lapses and holds again on a later turn, that is a new time. Only the two ends of a turn are
compared, so a fact that lapses and returns within one turn, or comes and goes within one, does nothing.

It is made in the same last step that notes events, in both kinds of turn, by comparing two whole sets of facts
(`world_facts`): those the campaign held as it was loaded, and those it holds at the end. The comparison the consequence
steps make (`held_before` in `turn_consequences`) doesn't serve. It leaves out every fact the turn wrote, whatever its
value was before, so a fact written again with the value it had would act a second time; and it is over before the later
steps, and the refused turns, have set theirs. "As it was loaded" means before what was waiting for the campaign was
folded in, since the game master can set a fact that way: `FoldRecord` gains a field for the facts as they were, which
`fold_at_load` fills, also when a turn is replayed, and which `reported` leaves out. That record counts as empty when
nothing was folded in, which is most turns, and `take_folded` then puts a new one in its place: it must ask whether
there *is* a record (`is not None`), and the copy made for a replay must keep the field. Where no facts were recorded
nothing is compared. It never means that nothing held, or every condition would come true again each turn. A test: a
condition that stays true over three turns, with nothing waiting to be folded in, moves the person once. A rewind
compares nothing, or a condition that had lapsed in the later game would seem to come true again. No mark of its own is
needed. The change is committed with the turn that made the fact, so loading a campaign or telling a turn again can't
repeat it.

### How it works

- **It runs once a day,** last in `_undertakings_day` (`session/turn/world_tick.py`), after `law_day`. It takes every
  event noted before this turn and not yet looked at, rolls for it, and goes through the day's list. What the turn
  itself brings is noted at its end and looked at the next day, also after a journey of several days. The roll is
  seeded by the event's id.
- **A change is a row:** who, which trait or leaning, from what to what, because of what, and the day. With no limit
  for a lifetime, a person keeps what their changes add up to and their last three rows, which is all that anything
  reads.
- **It is applied at one place,** last in `profile_of`, over an author's profile, a written one or a bent. Those three
  say who someone was at first, `characters` what became of them, and `profile_of` who they are now. Nearly every
  rule that asks about character reads it there: crime, bribes, threats, talk, party, politics, undertakings, aspirations
  and belief. None of them needs to know. The stored profile isn't touched, `leanings_known` isn't set by it (a profile
  with no leanings written still gets them written), and a written extension goes under it. `folded`, which lays a
  written extension in, goes on working from the person as they were; otherwise the change would be laid on twice.
- **Someone with only a bent can change too, however many there are (Q-850).** The game keeps 200 bents at most
  (`BENTS_MOST`), and the change doesn't need one. `bent_of` works the same bent out every time from the campaign's seed
  and the person's id, so the change alone is kept, in `characters`, and laid over it. Whoever has a change is read
  through `profile_of`, kept bent or not: `character_of`, `folded` and `_with_bent` each ask for either, and so does the
  undertakings' choice (`rules/undertakings/choose.py`), which passes over whoever has neither a profile nor a bent.
  Nobody is left out for want of room, an author's effect least of all. `bent_of` itself stays as fixed as it was, and
  `rules/social/ties.py` goes on reading it for where two people's warmth to each other *begins*. That beginning isn't
  kept: it is worked out again from the seed each time it is needed, so a changed character there would rewrite, unseen,
  how every old pair started. What moves their warmth afterwards is what happens between them, and the social rules that
  ask who someone is (`telling.py`, `together.py`) do see the change. The voice a person is given
  (`session/world_voices.py`) stays as well.
- **Three leanings is still the most.** The changed one comes first and the last one gives way. The undertakings' choice
  takes the first leaning it knows, so a changed one is the one that speaks there.
- **Nothing already decided is judged again:** not a bond, a pair's regard, a creed, a marriage or an aspiration.

Aspirations already turn on some of the same events, one time in three. The two are separate on purpose: what someone
wants and who they are can change together or apart.

### How the hero finds out (Q-800)

- **The writer of their lines** is told, in words and never by the leaning's name: "Since his daughter died he is slow
  to warm to anyone. This came after the description above and is truer than it." This is their own character, not the
  hero's conduct, so it may be told. It is a line beside the description and not part of it: `told` gives no
  description at all of someone who has only a bent, and they need the line too.
- **On their card,** once the hero has noticed: "Changed since autumn", by the season of the day of the change
  (`season_on`). They notice by talking to them, if they knew them before. Whether they had spoken by the day of the
  change is kept with the change, and the day they first did after it by itself (`noticed`). What people have new to
  tell after a long absence (`ChangesSeen`) is about places and work, and doesn't serve.
- **Why** is told by them, or by someone close to them, under the rules for private things that already hold. If the
  cause is a secret the hero hasn't learned, the change shows and the reason doesn't reach a prompt.
- Someone the hero never met has simply always been so.

## 7. Step 5: change by company, and by one's own acts

**Companions and the hero (Q-798).** A companion who has travelled with the hero for 60 days and is at least a friend
may take one step towards how the hero acts, on mercy, honesty or loyalty. It is worked out from **the deeds that
companion saw**, never from the hero's conduct, so a secret can't leak through it. It happens once for each companion,
needs at least eight such deeds on one scale with three in four of them the same way, and is told in a scene at camp.
The scales are never added together: three mercies, three lies and two gifts say nothing. It is also apart from their
bond: they may come to resemble someone they like no better for it. An honest companion can be worn down by a liar, and
a hard one softened.

**Those deeds are tallied as they are seen (Q-806).** A companion's memories of them can't be counted afterwards: a
person keeps fifty memories and the least important go first, deeds among them. So a small count is kept for each
companion, for and against on each scale, added to by whoever saw what (`witnesses` in `rules/party/deeds.py`), by the
signs of section 3's table. It holds nothing they didn't see. It goes when they leave, and if they come back the 60 days
and the eight deeds begin again. That the hero's example has already changed them is kept for good (`swayed`), so it
stays once each. The limits of section 6 hold for it, and it uses them up. It is the least grave thing in the day's list
(Q-860), and never waits as an event does: the tally stays, so it is asked again each day until the limits allow. If
they already lean the way the hero does, there is nothing to change: no limit is used, they aren't `swayed`, and the
hero may still sway them on another scale, or on this one if they come to think otherwise.

**What they do themselves (Q-799, decided anew).** People already commit crimes of their own (undertakings). One changes
nobody: someone who steals bread once hasn't become a thief at heart. A pattern may:

- **Three thefts that nobody answered for.** A theft that worked (its `band` is one of `DONE_BANDS`, and it got coins)
  is noted for its doer when it is committed. If 30 days pass from the day of the act (`CLOSE_DAYS`, when the law gives
  a case up) and the doer hasn't been charged, sought or held for it, it counts. If they have, that theft is struck off.
  Both are done in the step at the end of the turn, the striking off first, so that someone caught on the thirtieth day
  is caught.
- **They are kept here, not looked up in the law's record.** That holds sixty acts at most, and one may be folded away
  the moment its case is closed, which is the very day it would count. A person would then harden or not by how busy the
  rest of the world was.
- **The change fits what they did:** for gain, or against law if they are for gain already.
- **There is no roll,** since the pattern is the reason. The limits of section 6 hold, and it waits as an event does,
  with a gravity of 10.
- **Three make one event and are used up (Q-857).** The count goes back to nothing as the event is noted, whether the
  change comes at once, waits or would change nothing. Thefts after that count towards the next. While one waits, a
  second pattern adds nothing to it.
- **An arrest strikes off what it was for (Q-859),** and nothing else. `OtherDoerMoved` names its act (`act_id`), and only
  that theft goes. Others still running go on running, what has already counted stays counted, and a pattern that waits
  goes on waiting: being caught for one theft doesn't answer for the rest. The one exception is the law's own rule. When
  the hero brings someone in alive (`PersonDelivered`), it books every act they were free, charged or sought for as
  answered, so every theft still running goes. What the cells do to them is section 6's row.
- **Sabotage changes nobody (Q-855).** The engine can't tell spoiling a rival's stall from breaking a slaver's chains,
  and it says nothing of the hero's own part in one either (section 3). A sabotage may come to count when a rule
  commits that it hurt somebody. **This narrows Q-799,** which had it turn people against mercy.

Any other kind of act gets its own line here when it can succeed, never a random trait. People get no four scales of
their own: they have a character, and nobody would see the bookkeeping.

## 8. State, owners, settings, balance

**State.** Two new sections, so that the hero's record and the people's have one owner each. Their keys are named once in
`foundation/state/sections.py`:

| Section | Key | Holds |
|---|---|---|
| `conduct` | `scales` | each scale's value in tenths, so the arithmetic stays whole |
| | `words` | the word that holds on each scale, for gaining and losing it |
| | `acts` | for each scale and side, the three weightiest acts: kind, whom, day, place, and what it weighed there |
| | `today` | the day, what has counted today by kind, and how far each scale has moved each way |
| | `attacked` | whom the hero attacked or first threatened, until their yielding is settled; dropped if they die, or after 30 days once the last fight's record no longer holds them; kept up while *Your character* is Off |
| | `taken` | for each of the hero's forty newest thefts, by its id, how much honesty it took and hasn't been given back |
| | `confessed` | the last day turning oneself in counted |
| | `since` | the day it began to count, for the card |
| `characters` | `changed` | each changed person's changes added up, their last three rows, the day and settlement of the last, and whether the hero had spoken with them by then |
| | `quarters` | for each settlement, the year and quarter of its last change |
| | `noticed` | the day the hero first spoke with a changed person after their last change; one older than that change doesn't count |
| | `events` | what happened to people and hasn't been looked at, or waits (section 6): id, person, event, cause, both days, whether it waits |
| | `crimes` | for each person, the thefts whose 30 days run, by id and day, and how many went unanswered (section 7) |
| | `seen` | each companion's tally (section 7) |
| | `swayed` | the companions the hero's example has changed |

A new document version, the next one free when it is built, with its upgrade in `session/upgrades/`.

**Owners.** Neither is a mechanic the player calls. Both are rules the pipeline runs, listed with the consequence and
tick owners in `src/tests/unit/rpg/test_mechanic_owners.py`, with their changes in `CHANGE_WRITES`. The one mechanic here
is the card's, `spare`: it goes into `PipelineMechanic` and `MECHANIC_OWNERS`, owned by `rules/combat/yielded.py`, and
writes the `YieldedSettled` there is.

| Change | Writes | Rule | Runs |
|---|---|---|---|
| `ConductMoved` | `conduct`, all of it | `rules/conduct/` | a consequence step, after `party_deeds` and the steps that settle promises and quests |
| `CharacterChanged` | `characters`: `changed`, `quarters`, `swayed` | `rules/character/` | with the day's rules, last in `_undertakings_day`; an author's effect in the last step of both kinds of turn |
| `CharacterNoted` | `characters`: `events`, `crimes`, `noticed` | `rules/character/` | the last step of both kinds of turn, over all its changes, refused turns too: events, thefts begun, struck off and counted, and what the hero noticed; and with the day's rules, for every event that was used, dropped or left to wait |
| `CompanionSaw` | `characters`: `seen` | `rules/character/` | a consequence step right after `party_deeds`; it also drops the tally of whoever is a companion no more, and with *People can change* Off, all of them |

**Each key has one writer (Q-861).** `CHANGE_WRITES` checks this by section and not by key, so it would pass if two of
these wrote the same key; a small test of this plan's own checks the keys. A day's change is two of them, returned
together and committed together: `CharacterChanged` for the person, `CharacterNoted` to take the event off.

Five changes that exist gain a field each in step 1: `ItemRemoved` `worth`, `QuestStatusChanged` `cause`,
`YieldedSettled` `chosen`, `LieExposed` `at_once` and `RegardChanged` `danger`; and `DialogueExchanged` gains `present`
in step 1b, left out of what the turn reports. All are empty by default, so changes saved before still load.

Step 1b also stores two lists with each turn, who was there and who missed something. They have no section of their own:
they stand in the turn's event in `interaction_timeline` and in its row in the journal's `happened`. The player's screen
is sent both of these whole today, and the event once more in the turn's result, so all three leave the two lists out:
they say who missed a theft. If 1b is built apart from step 1, it is a document version of its own.

The four changes of the table above are left out of what the player's screen is sent (`HIDDEN`, section 4).

The consequence steps also run on turns when the hero is away, and on refused ones if something was folded in as the
turn loaded. There only one thing is a deed: a promise whose time ran out. A yielding that `let_go` settles on such a
turn isn't (Q-852). Anyone settled leaves `attacked`, whether or not it counted.

**The deed reader is split, not copied.** `deeds_in` leaves out a crime no companion was at, and a return of goods
whose theft no companion saw. Conduct needs both, and more: a failed theft, a gift's worth, a share of someone else's
theft, a bribe, a need answered, why a promise broke, whether letting go was chosen, a companion's story, informing,
lies as word and turning oneself in. One function gives every deed with its details and whether members were there. The
party's keeps the ones it keeps today, and its own tests must pass unchanged.

**Settings (Q-801).** *Your character:* Shown or Off. *People can change:* Usual, Rare or Off. Rare halves the chance
in section 6, and asks for six thefts instead of three in section 7. New campaigns get Shown and Usual. An upgraded
campaign gets Shown and Off, because its people are already known to the player. No setting costs a model call: there
are no new calls, only a line in prompts that are sent anyway.

**What Off does (Q-807).** *Your character* Off stops both the counting and the showing. Ways marked with a conduct are
then closed, and prayer asks only what powers' own rule asks. Turned on again, it goes on from where it stood; what was
done in between doesn't count. Only `attacked` is kept up meanwhile. Otherwise someone the hero attacked while it was
Off and let go after it was back On would count as mercy. *People can change* Off stops new changes and leaves those
that happened. Nothing is noted or counted then either: no events, no companions' tallies and no thefts. What was kept
of them is emptied, each by its own writer: the tallies on the next turn, the rest with the next day's rules. An
author's own effect still works, as the author's other effects do.

**An old campaign (Q-802)** starts in the middle with an empty list. Its past deeds are partly kept as word, but not
completely, and half a past would be a wrong one. The card says from which day it counts.

**Balance bands.** Made-up players, 2,000 runs each, eight turns to a day, played with the rules above on the scales
alone. The chance of each act a turn was a guess. So these are **targets, not findings**, until the rates are counted in
the playthrough suite:

- **An ordinary player** (a mix, with a few lies and rare thefts) holds one word or none after 100 turns, always a first
  one, and about two after 300. At 300 turns no scale has the second word in more than one run in ten.
- **A player who always spares, gives and keeps their word** has first words by about turn 100, and by turn 300 most
  second words, at about turn 200 to 220.
- **A cruel thief** is *Cruel* by about turn 80.
- **A talker who deceives someone every fifteen turns** is *Deceitful* by about turn 200. That is meant: it is what
  they do.
- **A small gift a day** for a year stops at 30, the first word.

**The neutral player is a test of its own.** Bad acts are easier for rules to record than good ones, and the table must
not make an ordinary player dark for that. A player whose good and bad acts weigh the same on mercy and on honesty must
hold no dark word at the median, after 300 turns or after 1,000. In the simulation they hold none (honesty −3 and −6,
mercy at 0). The "ordinary" player above is a harder case. Their honesty drifts to −16 after 300 turns, just into
*Shifty*, with a guessed lie every 33 turns, and to −6 with one every 50. **Which of the two is an ordinary player must
be counted before the weights are fixed.** If the counted rates give a dark word at the median, the weights move, not
the test.

**Of people:** 40 adults over ten years. How many events of section 6's table a settlement sees is a guess too; about
one in four leaves a mark.

| Events a year | People changed a year | Didn't have to wait | Marks lost while waiting |
|---|---|---|---|
| 4 | 1.1 | 84% | 1% |
| 8 | 2.0 | 68% | 5% |
| 12 | 2.8 | 50% | 11% |
| 20 | 3.7 | 25% | 28% |
| 40 | 4.0 | 6% | 59% |

Never more than four a year, which the limit of one a quarter assures. Those who wait typically do so for one to two and
a half months. No lifetime limit is needed: in a typical run nobody changed more than two or three times in ten years,
and in the worst seven.

**Worlds.** No shipped world needs anything to have steps 1, 2, 4 and 5. Step 3's mark, the one label and step 4's
`character` effect are optional fields of a bundle, checked at launch. A bundle that has any of them gets a new bundle
version, as earlier marks did (`bundle_version` in `genesis/worlds/world_bundle.py`), so an older install refuses it
instead of quietly dropping what it doesn't know. The world editor (`web/src/features/rpg/rpgPlaySectionFields.ts`)
needs a field for the mark in `WAYS`, and `character` in `EFFECT_KINDS` and `EFFECT_FIELDS`: an effect it doesn't know
is read as a line about a place, and would be saved as one. World Forge isn't asked for any of them in the first
version.

**Gates.** The RPG Python suites, the playthrough suite, and the published-world golden. Its diff in steps 1 and 2
should be the new sections, the new fields where they aren't empty, the **Let them go** card wherever someone has
yielded, and, where a fight followed on another, those who had yielded settled as spared, with what companions and word
make of it; and nothing else. In step 1b it should be the lists of who was there and who missed what, and memories gone
from people who slept or noticed nothing, with the regard those had moved, and word of unnoticed offences without
witnesses or a name. Rows in `docs/rpg/rules-coverage.md` and a node for each new package in
`scripts/rpg_system_map_data.py`. Model gates: dialogue and narration for what nobody saw (section 4), intent for step 3
(section 5), dialogue for step 4, dialogue and narration for step 5 (the scene at camp, and the changed companion's own
lines). Steps 1 and 2 change nothing a model reads; 1b does. And one test that matters more than the rest: **no prompt
of any kind ever holds the hero's conduct.** It plays a campaign in which words are gained, a way opens and the story
ends, and searches every prompt built, that turn and the next ones, for the words, the line, the page, the mark and the
reason on a card.

## 9. Out of scope

- Judging what the player types, or why they did something.
- Conduct for a companion's act done on the hero's order. It is worth a question once orders to commit crimes are
  common.
- An afterlife, karma, luck, or a god who acts.
- Bonuses, abilities or gear that need a word.
- People reacting to the hero's conduct. That is what reputation is for.
- Payment refused, debts forgiven or help in a crisis as generous acts, until a rule records them.
- A captain who thinks a merciful hero weak. It fits with reputation's traits and people's leanings, and must not read
  conduct.
- Someone grown merciful who still serves a cruel house. A changed character may lead to that by the rules there are;
  nothing is built for it here.
- Children's character forming as they grow. It belongs with [family.md](family.md).

## 10. Decisions

The owner decided Q-784 to Q-808 on 2026-12-21, each as recommended, and the same day decided Q-796, Q-797 and Q-799
anew, after a second review. Q-839 to Q-841 come from working that review in, and Q-844 to Q-846 from an agent's review
of the second draft. The owner asked for new questions to be decided as recommended, and these are. So are Q-849 to
Q-857, from a review of the fifth draft, Q-858 to Q-863, from one of the eighth, and Q-864, from the second agent's
review of the ninth, which the owner took as recommended without going through them one by one. Four of them move
something decided before: Q-852 narrows what Q-839 counts, Q-855 narrows Q-799, Q-859 replaces half of Q-857, and Q-864
narrows Q-792. Q-784 to Q-803 were Q-780 to Q-799 in the first draft; [powers.md](powers.md) had taken Q-780 to Q-783.

| Q | Question | Decision | Needed before |
|---|---|---|---|
| Q-784 | Several scales, or one number from good to evil? | Several. One number puts very different people at 50, and makes the engine say what good is. | step 1 |
| Q-785 | Which scales? | Mercy, honesty, generosity and loyalty. Not the law, and not courage. | step 1 |
| Q-786 | Do acts nobody saw count? | Yes. It is the difference between who the hero is and what they are called. | step 1 |
| Q-787 | Does it change what the hero can do? | No general bonus or penalty, and it refuses no action. It is told, and it may open extra ways (Q-792). The one exception is Q-793. | step 1 |
| Q-788 | How fast does it move, and does it fade with time? | The figures and exact rules in section 3. Time alone changes nothing. | step 1 |
| Q-789 | Can everything be made good? | The scale, yes. The weightiest acts stay on the list. | step 1 |
| Q-790 | Where does the player see it? | On the hero's card, in words, with the acts behind each. One line when a word changes. | step 2 |
| Q-791 | Is the narrator told, and may it judge the hero? | No, neither. No model is told anything of conduct. **Changed from the first draft,** which gave the narrator a new word on the turn it came: that would reach the speakers' lines a turn later. | step 2 |
| Q-792 | May quests and endings ask for a conduct? | Ways and endings, yes, to add one, never as the only one. Offers, no. **Narrower than the first draft,** and narrowed again by Q-864: ways only, for now. | step 3 |
| Q-793 | Does a `divine` power stop for a hero who lives against its creed's tenets, unseen? | Yes, from the second word, once Q-769 is built. The only place where conduct stops anything. | step 3 and powers' step 4 |
| Q-794 | May a world show one label, such as light and dark? | Yes, as the author's choice, worked out from the four. No shipped world has one. | step 3 |
| Q-795 | Can other people's character change? (Changes Q-713.) | Yes: rarely, by one step, and always for a reason. | step 4 |
| Q-796 | What changes them, and how often? | The table in section 6. At most one change a person a year and one a settlement a quarter; what can't happen yet waits. **Decided anew:** no limit for a lifetime (it was two). | step 4 |
| Q-797 | Authored people too? | Yes, over their profile and never in it, unless marked `settled`. **Decided anew:** the main story's cast too. | step 4 |
| Q-798 | Can the hero's example change a companion? | Yes, once each, from the deeds they saw. | step 5 |
| Q-799 | Do people's own crimes change them? | Yes. **Decided anew:** after three of one kind that nobody answered for (it was the first), and the change fits the kind. They get no scales of their own. Narrowed by Q-855: theft only. | step 5 |
| Q-800 | How does the hero learn that someone changed, and why? | By talking to them. The reason comes from them or someone close, unless it is a secret. | step 4 |
| Q-801 | Which settings, and what does an upgraded campaign get? | Two settings. Upgraded campaigns: the hero's conduct shown, people changing off. | step 1 and step 4 |
| Q-802 | Where does the hero start, in a new campaign and an old one? | In the middle in both, with no choice at creation. | step 1 |
| Q-803 | Is attacking someone the law wants a cruelty? | No. Killing them once they yield is. | step 1 |
| Q-804 | Is an offering at a temple a gift? | No. Belief keeps it, and some offerings buy forgiveness. | step 1 |
| Q-805 | Is a promise broken when its quest fails? | Not for conduct. Only when the hero gave it up or let its time run out. | step 1 |
| Q-806 | Where does a companion's view of the hero's example come from? | A tally of what they saw, kept as they see it. | step 5 |
| Q-807 | What does Off do? | Nothing is counted or shown. Turned on again, it goes on from where it stood. | step 1 and step 4 |
| Q-808 | What does an ending say of the hero? | A last page by code, after the epilogue and never in it; the same after a hardcore death. It stays on the chronicle's page. | step 2 |
| Q-839 | Is walking on from someone who yielded the same as letting them go? | No. Walking on is a small act, on a turn the player took (Q-852). Choosing **Let them go**, a new card, is a plain one. | step 1 |
| Q-840 | May an author change someone's character outright? | Yes, by an effect of a fact, which a quest's ending may set, outside the roll and the limits, for a `settled` person too. | step 4 |
| Q-841 | What else counts as generous or loyal? | Paying another's debt or shortfall, and seeing a companion's own story through. Otherwise only what a rule records, when it does. | step 1 |
| Q-844 | Is joining a fight between others an attack? | No. The blows had begun. | step 1 |
| Q-845 | Does a lie nobody believed count, or one paid to be cried? | Yes to both. Passing on what others say doesn't. | step 1 |
| Q-846 | What of helping in someone else's theft? | Taking a share counts as stealing. Only helping doesn't. | step 1 |
| Q-849 | Which changes do the year and the quarter limit? | All but an author's: events, own acts and the hero's example. | step 4 |
| Q-850 | Can someone change when 200 bents are already kept? | Yes. The change is kept by itself and needs no kept bent. | step 4 |
| Q-851 | Are the events that change people noted when they happen? | Yes, once each with an id, and kept until they are looked at or dropped. | step 4 |
| Q-852 | Is it mercy when the game lets someone go by itself? | No, only on a turn the player took. **Narrows Q-839.** | step 1 |
| Q-853 | May people know of an unseen deed because the last turns' telling is in a prompt? | No. A person's lines are written without the turns they weren't there for. Fixed before step 2. | step 1b |
| Q-854 | What is a meal's worth? | The world's own, as fines and bounties measure it already. | step 1 |
| Q-855 | Does sabotage change the one who does it? | No, not until a rule commits that it hurt somebody. **Narrows Q-799.** | step 5 |
| Q-856 | When does an author's effect on someone's character act? | Once each time its condition comes true, by the two ends of a turn (Q-858). | step 4 |
| Q-857 | What becomes of the count when a person's own acts change them? | The three are used up. (Being caught: see Q-859.) | step 5 |
| Q-858 | A condition lapses and returns within one turn: does an author's effect act again? | No. Only how the turn was loaded and how it ends are compared. | step 4 |
| Q-859 | Does an arrest clear a person's other crimes? | No, only the theft it is for. **Changes Q-857,** which cleared them all. Brought in by the hero, they answer for all that is still running, as the law books it. | step 5 |
| Q-860 | Several people of one settlement could change on the same day. Who does? | One list: the gravest, then the oldest, then by id. The hero's example is the least grave. | step 4 |
| Q-861 | May two changes write the same key? | No. Each key of `characters` has one writer. | step 4 |
| Q-862 | Does who knows of something go by the turn or by the event? | By the event, wherever a record is kept by event. A turn's telling is one text and is withheld whole. Someone who believed a lie doesn't learn that it was one. | step 1b |
| Q-863 | Someone is robbed when no more troubles can be kept. Does it still count as an event? | Yes. It is read from the act, not from the trouble. | step 4 |
| Q-864 | May an ending ask for a conduct while no author can write an ending's parts? | Not yet; ways of authored quests only. **Narrows Q-792.** | step 3 |

## 11. Build order and test of success

| Step | What | Needs |
|---|---|---|
| 1 | The scales, the table, the **Let them go** card, the split deed reader, the new fields (`worth`, `cause`, `chosen`, `at_once`, `danger`), the section and its upgrade, the simulation and the neutral player's test with counted rates | nothing |
| 1b | What nobody saw stays unseen: who was there and who missed what, kept with each turn and exchange; both prompts and people's memories by it (section 4) | nothing: it can come first |
| 2 | The hero's card, the line when a word changes, the last page, the test over every prompt | steps 1 and 1b |
| 3 | A conduct marked on ways of authored quests; the world's one label; prayer, once powers has it | step 2 |
| 4 | Other people change after great events, noted as they happen; what waits; an author's own effect | nothing: it can come first |
| 5 | Companions by the hero's example; people by a pattern of their own thefts | steps 1 and 4 |

**It has worked when:**

1. A player who reads their card says "yes, that's how I've played", and can find the act behind every word.
2. A hero can be loved in a town and cruel on their own card, and nobody in the town lets it slip.
3. A player who set out to mend their ways got there by playing, not by waiting or handing out gifts.
4. A player notices that someone has changed, asks around, and finds out why.
5. Nobody chooses an act for the sake of a bonus, because there is none.

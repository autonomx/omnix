# Deep quests: a quest is something to find out, and it goes as deep as the hero digs

Status: **eighth draft, 2026-12-21; the owner asked on 2026-12-21 for the plan to be built, which takes Q-818 to Q-838,
Q-842, Q-843 and Q-848 as recommended (section 11); built 2026-12-22, document version 71 (68 on its branch),
on `main` since 2026-12-22.** Section 13 says where the build differs from the plan. Layers written in play are built and off (Q-843).
Four forwarded reviews approved the design and asked for changes, and agents read the third, the fifth and the seventh
against the code. The last looked at five areas only and found the plan ready for step 1 after fixes, which are made
here. What each said and what was done is in [deep-quests-reviews.md](deep-quests-reviews.md). Checked against `main` at
document version 67 by reading the code and the Vesper-9 bundle; section 2's states were run through by a script, and
nothing was played. The owner asked on 2026-12-21 for quests "to be like stories, with depth and scope that can grow as
we dig deeper, and not do x and talk to y or retrieve z".

**The heart of it: a quest stops being a list of things to do and becomes a question with a true answer.** The answer
may leave something that doesn't add up. A hero who pulls on that finds a second truth under the first, and it changes
what the first one meant. A hero who doesn't can stop there and get a real ending, built on what they knew.

**Code decides, as in every plan:** what counts as a clue, when a question is answered, how far a quest may grow and
what each ending changes. The model writes the next truth when the author hasn't, and code checks it before it is
played.

Section 3 works one shipped quest through in full: Juno Rask's *A Shift Nobody Worked*. **It spoils that quest and one
of Juno's secrets.** The next free question number is Q-901. The numbers missing here belong to
[conduct-and-character.md](conduct-and-character.md).

## 0. Why: what the engine has today

Functions are named rather than lines, since lines move.

| What | Where | What it doesn't do |
|---|---|---|
| **Stages**, each done in one of several ways | `quest_progress` in `rules/quest/progress.py` | Every way leads to the same next stage. The log tells the player what to do next, so play is following it. |
| **A hidden truth** in each generated story, and a stage that reveals it | `rules/quest/story.py` (`reveal_changes`) | There is one, and it comes out in the first chapter. Nothing lies under it. |
| **Chapters**, up to 4 | `fold_chapter` | Their number is fixed when the story is made. A chapter may add no person, place or secret, so the story gets longer, not deeper. |
| **Endings** picked by facts, with lasting effects | `ending_of`, `rules/consequences.py` | They come at the end only. The hero can't act on what they know halfway. |
| **Leads:** a conversation becomes a story | `note_lead` in `rules/quest/leads.py` | Never on a topic an open quest already has. **Digging inside a quest is the one kind of digging that leads nowhere.** |
| **Growth** of a finished story into a thread | `rules/arc/growth.py` | It is asked only after the end, and the model decides. Whether the hero was curious isn't measured. Authored quests never grow. |
| **Opposition** with goals and beats | `story.py`, `rules/routines.py` | It works to a plan written at the start. It doesn't answer to what the hero has found. |
| **Undertakings:** a card of what the hero knows, with no objective | `rules/undertakings/card.py` | It is about what people are up to, not about quests. Its card is the model for section 4. |

The shipped authored quests are the plainest. Juno's is three steps with one way each: hear her out, search the crane,
tell her. Its hidden truth is good, and the player is handed it by the second step.

## 1. What the player sees

- Juno says one of her crane hands swears he worked a shift that nobody worked. The log doesn't say "search the crane".
  It says: *Why does Lomax remember a night he didn't work?*
- You talk to him, look over the crane, ask his crew. The log keeps what you learned and who said it.
- The pieces come together, and you know: he sold the day, and somebody filled the hole. You can settle it there with
  Juno and be done, paid and thanked.
- Under the answer is a line you didn't expect: *Somebody worked the shift he
  remembers. Who?* You can leave it. It stays in the log, and it bothers you.
- If you look into it, new people come in, the matter gets bigger, and someone who liked your questions stops liking
  them.
- Nothing tells you how deep it goes, or that you found "the good ending". People tell you what they think of what you
  did, and the docks are different afterwards.

## 2. The rules

### Words

- A **layer** is one question, its true answer, its clues, what can be done about it, and who would rather it stayed
  buried.
- An answer has 2 to 4 **parts**: the separate things that must be known before the question is truly answered.
- A **clue** is a fact the hero can learn that bears on the open question. Each clue lists the parts it **shows**, with
  the author's one-line reason. A clue may show none, and only point somewhere.
- A **loose end** is something true, seen in one layer, that the layer's answer doesn't explain. It leads to the next.
- An **ending** is something the hero can do about what they know. Every layer has its own.

### Principles

1. **The truth is fixed before the first clue to it can be found.** It never bends to the player's guess. A player who
   works it out early is right.
2. **A new layer changes the meaning, never the facts.** What the hero learned stays true, but its reason was not what
   they thought. A layer that makes an earlier one a lie is refused.
3. **No single lock.** A question never hangs on one roll, one person or one place.
4. **Stopping is a choice, not a failure.** Every ending is a real one, and the log never grades it.
5. **People are not clue dispensers.** They tell what they would tell anyone, for the reasons they already have.
6. **An odd detail is code's.** The narrator may not plant one, or players will chase things with nothing behind them
   (section 6).
7. **Errands may stay errands.** A cook who wants flour wants flour. If every quest had a secret, none would surprise.

### Finding out

- A layer has **3 to 5 clues**. **The question is answered when the clues found show every part of the answer**, in any
  order. Usually that takes two. One can be enough alone if it shows them all: a confession, or the thing itself.
- **Each part is shown by at least two clues, from different people or spots.** So losing any one clue or person never
  loses the answer.
- Counting clues isn't enough: two that fit may still leave half the answer unsaid. Whether a clue really shows what it
  lists is a person's judgement, not code's (section 9).
- A clue is found in ways the engine has: something a person shares (by today's four modes: freely, when trusted, for a
  price, never), a check, reaching a place, holding a thing.
- **A place has named spots.** The engine's places are large: the whole of Tidebreak Docks is one. So a place gets
  spots, such as a cab, a shed or a locker, which anyone there can see, whether a quest needs them or not.
- **There are three things to do with a spot, and they are never mixed:**
  1. **Search it.** Looking into a spot, going through it and searching it are one act. Whatever the roll, it shows what
     is in plain sight there and marks the spot as searched, and from then on those things can be used. A good roll also
     finds the clue that is hidden in the spot itself. A failed one costs time, and can be tried again.
  2. **Take or use** something in it. Nothing in a spot can be seen, named or taken until it has been searched.
  3. **Look closely at a thing,** in a searched spot or in the hero's hands. This finds the clue in the thing. It needs
     no roll.
- One search is of one spot. A search that names none finds only what lies about.
- **What is hidden in a spot isn't a thing in it yet.** The receipt behind the slate, the page inside the mitten and the
  strip inside the box can't be seen, named or taken. Each becomes a thing when its clue is found.
- **Noticing is about the place as a whole:** what is in the open there and in no spot, such as a dead crane. It is a
  roll against the place's own difficulty, whatever waits, and can be tried again. When it finds nothing it says so in
  the same words as a search.
- **A clue can be found only once its question is open.** Before that, searching or looking shows its **first sight**,
  if the author gave it one: a line that is true and incomplete (*On a hook, a child's red mitten*). A person asked too
  early puts it aside. Nobody can reach the last answer first by searching a locker on the first day.
- **Searching never gives away that something is waiting.** Before this was built, a good search with nothing lying
  about said *there is nothing hidden here*. In a place that has spots no search says that any more, whether it names a spot or not: when it
  finds nothing it says that nothing stands out, in the same words whether a clue is waiting or not. Every search of a
  spot rolls, and against that spot's own difficulty, since the roll and its difficulty are shown to the player.
- **Nothing points back at a first sight.** When its question opens, neither the log nor the narrator nor a suggestion
  says that the hero once saw something. Remembering the mitten is the player's own part.
- A failed check costs time or makes noise. It never removes the clue: there is another way to it, or another clue.
- **A thing carries its clue with it,** wherever it is.
  - Before its question opens, a close look shows its first sight and no more, however often. Its name, its description
    and its price give nothing away either.
  - **Taking a thing never loses its clue.** Once the question is open, another look finds it.
  - **It is out of reach once the hero gives it away, sells it or uses it up,** since the engine keeps no record of what
    other people hold. The clue is lost with it, unless it was found before. Nothing says so at the time: that would
    tell the player what they had. Defeat never takes such a thing, and doesn't say why. What the law takes can be got
    back, and a stolen thing that is returned goes back to its spot.
  - A thing in a spot belongs to whoever owns the spot: taking the mitten out of Juno's locker is theft, and only
    searching the locker isn't. (Today only a whole place has an owner, and the docks have none. Section 8 has the
    work.)
  - A thing inside another, such as the page in the mitten, isn't a thing of its own until its clue is found.
- The log says **who said it**: "Lomax says he came straight home." People may be wrong or lie. Code knows which clues
  are false. The log doesn't mark one until something the hero finds contradicts it.
- The hero may **say what they think happened** to anyone. The reading matches it to the open question, as it already
  matches a line to a quest's step. A guess never answers the question by itself, and the narrator never confirms or
  denies one. **What the person knows decides what comes back:**
  - they know and would tell the hero this: they do, and that clue is found;
  - they know and wouldn't: they put it aside in their own way, and may tell whoever minds. Their prompt says only that
    they would rather not speak of it, never what it is;
  - they don't know: they answer as themselves, and nothing is learned.
- **A clue enters the log only when code records it as found.** A telling detail in someone's speech is not a clue.
- **What is found stays found.** Nobody can take back what the hero has learned. Being able to *show* it to others is
  another matter: that takes the thing itself, in the hero's hands or still where it was, or a witness.

### Going deeper

- When a question is answered, its loose end comes into the log in plain words.
- **Taking it up is the hero's act, and it is how code measures curiosity:** asking someone about it, pressing *Look
  into it*, or, while the quest is under way, searching where it points. The next question then opens.
- A quest has **at most 4 layers**. The player is never told how many.
- **Scope widens by at most one rung a layer**, on the main story's ladder, up to Regional. Anything bigger is a
  thread's business (section 7).
- **When a question opens, whatever the hero already knows counts:** a clue of an earlier layer may show a part of this
  one too, and a thing seen on the first day may turn out to matter.
- A layer may bring in **2 new people and 1 new place**, and prefers those who exist. A whole quest may add 5 and 2.

### Stopping

Three things are easily taken for one: **knowing** the answer, **telling** somebody, and **settling** the matter.

- **Telling is talk.** The hero can tell Juno what they know, hear what she says, and go on digging.
- **Settling is a choice of its own:** one of the endings, from the log's button or in words that plainly close the
  matter. If the words could be either, they are telling. If an ending can't be undone, its button says so first.
- **An ending that hangs on a check has two outcomes, each written out in full:** its line, its facts, its effects, what
  it pays and whether it served the giver. It is tried once, whichever way it falls, and the quest's row keeps that.
  Only the roll's worst band is a failure; a success at a cost is a success. **The roll does nothing of its own:** a
  check on a person moves their regard today and says that they were won over, and here only the ending's outcome does
  and says anything. Its author says which of two things a failure is:
  - **settled all the same.** The act can't be taken back, and the layer is settled with the failure's outcome;
  - **shut.** This ending is gone for good and what it cost stands, but nothing is settled. The others are still there.

| A layer is | Meaning |
|---|---|
| **open** | its question is in the log |
| **answered** | every part is shown, and its endings can be taken |
| **settled** | one of its endings was taken, and stands for good |
| **lost** | some part the hero doesn't know can't be shown by anybody or anything now. Someone who is only away and expected back, or is held by the law, still counts |
| **closed** | over without an ending: let lie, or passed over by a deeper one |

| What happens | This layer | Answered layers above it | The quest |
|---|---|---|---|
| a question opens | **answered** if everything is known already; else **lost** if some part can't be shown any more; else **open** | as they were | under way |
| a clue is found | its parts count | as they were | as it was |
| the last part is shown | open → answered | as they were | as it was; the loose end comes into the log |
| the loose end is taken up | the next one opens | as they were: their endings can still be taken | under way, again if it was finished or set aside |
| an ending is taken | answered → settled | unsettled ones → closed; settled ones stay settled | **finished**, whatever is left below |
| an ending is shut by a failed check | stays answered; if it was the last, the row below on endings applies | as they were | as it was |
| a part can't be shown any more | open → lost | as they were | as it was; the log says so |
| what was missing comes back, before it is let lie | lost → open | as they were | as it was; the log says so |
| no ending of it can ever be taken | stays answered, and may be let lie | as they were | as it was; the log says so |
| it is let lie | lost or answered → closed | **as they were** | **finished only if no layer is still open, answered or lost**; if one is, as it was. A finished quest stays finished |
| the same, but it would finish the quest, which has **never finished**, and the hero's own act made the difference | closed | closed | **failed** (section 8) |
| the world closes it (an effect with `closes`, as today) | open, answered or lost → closed; the loose end goes too | the same; settled ones stay settled | **failed if it has never finished**, otherwise finished |
| the hero sets the quest aside | as it was | as they were | set aside, by today's button |
| the hero gives it up, if it has never finished | every layer → closed | closed too | given up, by today's button and at today's cost |

- **An ending can be taken at any answered layer, until one is taken at that depth or deeper.** Going down gives nothing
  up. Taking a deeper ending first does: the unsettled layers above it close for good, and its button says so.
- **Any ending finishes the quest, and a finished quest may have more in it.** It is `completed`, as quests are today:
  the giver thanks the hero, promises are kept, word goes round. What is left under it stays in the log as *something
  that never added up*: a loose end another layer can still come from, a question still open below, or an answer below
  that nobody has settled.
- **Every loose end in the log can be followed, the last one too.** The button is the same, so nobody can tell from it
  how deep a quest goes. Where no layer can come, pressing it says *Nobody you've found knows more* and changes nothing,
  the quest's status least of all.
- **It can be taken up again,** and is then under way until it finishes again. That never reopens a settled layer, and
  **being finished counts once:** the thanks, the promises and the word of it aren't repeated. People remember: "You
  told me he sold it. Now you say there's more?" If an ending closed the way down, its loose end leaves the log and
  nothing is left to take up.
- **Only the hero takes a quest up again,** whether it was finished or set aside: by pressing the log's button, or by
  asking someone about what is left of it. A clue they come on by chance, or are told unasked, goes into the log and
  counts, and may even complete an answer. The quest stays as they left it.
- **While it is finished it is out of the way.** It holds no place among the active stories, protects nobody and can't
  be given up. An answer already found below can still be settled from the log.
- **What was settled stands.** A deeper ending may add to it and never undoes what it did. If the two can't both be
  true, the later one names the earlier as something that rules it out, and isn't offered.
- **Settling happens once.** A second settling of the same layer, or one above a settled layer, is refused by the
  reducer and not only hidden from the player.
- **Letting a question lie isn't settling.** It closes that one question and no other, and is offered only when the
  question is lost, or when it is answered and nobody and nothing its endings need is left. An ending that only wants
  more trust is still possible, so it doesn't count. What the hero found out higher up is still theirs to act on: with
  nobody left to say whose night it was, they can still tell Juno that Lomax sold the day.
- **A story still needs room.** One taken up again counts toward the two active stories, as it did before. With no room
  it can't be: the log says which two are under way, and what was found is kept. **Nothing starts by itself when room
  comes.** The button works again, and the hero presses it or doesn't. An authored quest counts toward no limit, as
  today.
- **A loose end taken up while its layer is still being written** says *You mean to find out*, and the question opens
  when the layer is ready. If none comes, section 5 says what happens.

### When the truth is gone

**A question can be lost before it ever opens.** The people who knew have died, or the hero sold a mitten that meant
nothing yet.

- **It is judged when it opens, and not before.** Code goes through every source of every part the hero doesn't know,
  people and things alike. If each such part still has one, the question opens as usual, however much else is gone. If
  one has none, it **opens as lost**, and the log says so at once. After that it is judged again whenever something it
  needs may have gone or come back.
- **Until then the log says nothing.** A line about nobody being left would tell the player that somebody they buried
  last week had known.
- The loose end can be taken up all the same. It has a true answer, and the hero learns that they came too late.
- **A first question that is already lost isn't offered.** If the hero has the quest from the start, it opens as lost.
- A layer that a model wrote is written anew instead, since nobody has seen anything of it (section 5).

**When a question is lost,** the hero can **let it lie**. It has its own line and leaves a fact the world keeps. For
Lomax: *Nobody is left who can say whose night it was. Lomax still remembers it.* The quest never waits for something
impossible.

### People push back

- Each layer names at most **one person or group with something to lose**, and up to two things they may do about it.
- They act only once they could know: the hero asked in front of them, failed a check loudly, or someone who heard told
  them. `rules/word` and the social ties already carry that.
- What they can do: warn someone, offer something, threaten, move away, or destroy a clue. **At most one clue a layer,
  and never one that leaves the question without an answer.** Code checks that before the act. Only what the hero hasn't
  found can be lost to them. A thing they have seen but didn't take can still go, and then they know but can't show it.
- While a quest is finished or set aside, nobody makes a new move against it. The world goes on, and people may still
  leave or die.
- **Every act leaves a mark**, so losing something is also learning something: *The slate is gone. Four clean bolt
  holes.*
- The giver can be the one who pushes back.

### When someone dies or leaves

Today nothing reroutes an active quest whose needed person is dead. A layered quest needs an answer, because its clues
sit in people.

- **What a person knew dies with them**, unless it is somewhere else already: in their papers or things, where the
  author put it, or with someone they had told, as the record of who knows what says. Nobody comes to know a thing
  because the quest needs it.
- One death never loses an answer, by the rule on parts. After two, or a death and a destroyed clue, it may be lost.
  Then the hero can let it lie.

## 3. Juno's quest, worked through

**From the shipped bundle:** the quest, its giver, place and first truth; the receipt behind the slate; that crane four
stands empty; the strike; the scrip; and Juno's secret. In her canon entry she "remembers every injury claim" and keeps
a child's red mitten in her locker. It "belonged to her son, killed in a Kestrel-staged accident whose evidence she hid
to protect the collective cause".

**Proposed here:** the names Dell Lomax (the crane hand, unnamed today), Sefa Hask and Imre; the barge; the cut reel;
Wil Tarrow and Oda Brandt; the second line on the receipt; everything about how that night's memory came to Lomax; the
clues, reactions and endings.

So the bottom of this quest was already in the world. **The person who asks the question turns out to be the one who
buried the answer.**

**What Juno knows, and when.** She has always known what happened that night two winters ago. When she asks for help,
she doesn't know that it is the night in Lomax's head: he told her "a grain barge" and rain, and she had a strike to
run. She understands the moment the hero says *Patient Margin* or Sefa's name to her. She asked in good faith, and from
then on she wishes she hadn't.

**So why does she hand over the barge book?** Because it is the union's, any hand may ask for it, and to refuse would
tell them more than the page does. *Load lost* is in every dock's book. She thinks they are after a broker's trick and
will stop at a name. So she gives it, watches them read, and doesn't mention that there is another book, for claims. She
hasn't lied. A hero who gets to the bottom will remember that she read it over their shoulder.

In the tables, the letters are the parts of the answer that a clue shows.

### Layer 1. Personal: "Why does Lomax remember a night he didn't work?"

**The answer** (shipped, but for the reason in C):

- **A.** He wasn't on crane four last night.
- **B.** He sold the day to a broker.
- **C.** The shift he remembers isn't his. The broker put it there to fill the hole.

He did it for strike scrip. The buyer wanted a quiet day, and what is certified is that nothing happened in it. What was
taken runs up to the moment he signed, so the selling went with it, and he isn't lying.

| Clue | How it is found | What the hero gets | Shows |
|---|---|---|---|
| His own account | Lomax tells anyone | *"Twelve lifts off a grain barge, rain from the east all night. I remember every one." He stops. "I don't remember climbing down."* | points on |
| The receipt | a search of crane four's cab | *Tucked behind the slate, in the crane hand's own scrawl: a broker's receipt for one day, certified and sold, paid in strike scrip.* (shipped) *Under it, in another hand: "Yesterday, from dawn until this was signed. Certified quiet, no shift in it. One old night shift supplied, to cover."* | A B C |
| The cold crane | noticing, at crane four | *The breaker tag is dated the first day of the strike. Nobody has pulled it since.* | A |
| The day he had | Wil Tarrow of his crew, in the union shed | *"Nobody was up four last night. We had the picket right under it till dawn, and he was on it with us, stamping his feet. First light, he's off up the seawall road to that fellow with the folding stool. Came back with scrip in his boot."* | A, and points to Imre |
| Imre | for a price, or pressed | *"He sold me a day, fair and certified. I always leave them something in the hole. Otherwise their friends call them echo-sick."* | B C |

**What answers it:** the receipt alone; or Imre with the cold crane or Wil Tarrow.

**Who minds:** Imre, the day broker on the seawall road. If he hears he is being asked about, he folds his stool and
works from the skiff channel instead. He is harder to find, and people say why.

**How it can be settled:**

| Ending | Needs | What it changes |
|---|---|---|
| **Close it with Juno:** he sold the day, and that is all (today's ending) | Juno | Juno's trust and a union meal chit. Lomax keeps his place on days, off the cranes. She warns the crews about brokers. |
| **Tell her the log is wrong** | Juno, and a deceive check | Lomax keeps the night roster and owes the hero. Juno remembers what she was told. If the check fails she doesn't believe it, remembers the lie and thinks less of the hero. This ending is then **shut** for good; the other two aren't. |
| **Leave it to Lomax** | Lomax and Juno | He decides, and asks the hero to be there when he tells her. No pay. Both think more of the hero. |

**The loose end:** *Somebody worked the shift Lomax remembers. Who?*

There is a second one: who pays good money for a quiet day? **That is the main story's question** ("Whose Yesterday"),
so this quest never answers it. It is written as a fact, and step 1 adds that fact to what the main thread's writer is
given.

### Layer 2. Local: "Whose shift does Lomax remember?"

**The answer:**

- **A.** The night he carries is the one when the *Patient Margin* lay under crane four, two winters ago.
- **B.** Sefa Hask had the crane.
- **C.** A load came down.
- **D.** What Lomax was given stops before that.

Sefa was offered more than a night is worth, and she sold it. Imre bought it later in a job lot, with no name on it, and
trimmed the end. That a child died isn't part of this answer: the cut end shows it, and layer 3 asks about it.

**What it does to layer 1:** Lomax's harmless swindle is now somebody's worst night, and it is in his head.

| Clue | How it is found | What the hero gets | Shows |
|---|---|---|---|
| The night, lift by lift | Lomax, asked to go through it | *"I could read her name from the cab. The* Patient Margin*. They sounded the storm gates at two. Then I'm in my bunk with my boots on. It doesn't fade. It stops."* | A D |
| The barge book | a search in the union shed; or Juno hands it over, and reads the page over the hero's shoulder | *The* Patient Margin*, two winters ago, her only call here. Crane four, night: S. Hask. Load lost, 2:40. Work stopped.* | B C |
| Sefa | when she trusts the hero | *"I don't go up four. I couldn't tell you why. I sold a night once." She still has the slip, two winters old: one night, crane four, the* Patient Margin*.* | B |
| Imre's trade | for a price, or pressed | *"Lomax's filler? A night off the* Patient Margin*, crane four, from a job lot. No name on it. I trimmed the end, where the load comes down off the hook. Nobody would thank me for that."* | A C D |
| The cut end | bought or stolen from Imre | *Imre's tag: "Off Lomax's filler. The end, not for sale." The stamp under it is two winters old. It starts at the storm gates, two o'clock, the* Patient Margin *below. "Hask, hold it," says the radio. The levers go dead in her hands. The load goes. Then only rain, and a child's red mitten on the wet apron.* | A B C D |

**What answers it:** the cut end alone; the barge book with Lomax or with Imre; or Sefa with Imre. Sefa with Lomax gives
whose night it was, but not what happened in it. That somebody trimmed the night on purpose isn't a part: only Imre or
his tag says so, and the question is answered without it.

**Who minds:** Imre. He first offers the hero coin to stop. If that fails he sells the cut end to a Kestrel man, and it
is gone. The other three pairs still answer the question.

**How it can be settled:**

| Ending | Needs | What it changes |
|---|---|---|
| **Give Sefa her night back** | Sefa, and the cut end in hand | She knows what happened, and that the levers went dead. It wasn't her fault. She is a witness now, and no longer sleeps. |
| **Have it taken out of Lomax** (Dr. Kade at Halcyon) | Lomax and Dr. Kade | He has a hole where a day was, and peace. Halcyon has the night on file. |
| **Run Imre off the docks** | Imre, still trading there or in the skiff channel | No more days bought here. Hands who lived on the scrip go short, and some blame the hero. |
| **Tell Lomax what he carries** | Lomax | He asks to keep it: somebody should. If Sefa is there to find he finds her, and she learns there is something to be told. |

*Needs* names whoever must be alive and not gone for good. The rest of an ending's effects happen for those who are
there to feel them. When nothing in any ending's *Needs* can be had, the question can be let lie.

**The loose end:** *A load was lost that night and the work stopped. Juno remembers every injury claim on these docks,
and she has never spoken of one from that night.*

### Layer 3. Local, reaching Regional: "Why is there no claim for that night?"

**The answer** (canon in substance):

- **A.** A child was killed that night.
- **B.** He was Juno's son.
- **C.** Kestrel brought the load down.
- **D.** Juno hid the proof, so that the union would live. (One act with its reason: whoever gives this part must be
  able to say that she had it, that she put it away, and why.)

**What it does to the layers above:** Juno sent the hero to find out why a man remembers a night that didn't happen. She
is the one person on the docks who knows that it did.

| Clue | How it is found | What the hero gets | Shows |
|---|---|---|---|
| The claims ledger | a search, in the shed | *The index has a line for the night of the* Margin*: one, fatal. T.R., aged eight. The page it points to is gone, cut out clean, the way rescue cutters cut.* | A |
| The page in the mitten | a close look at the mitten, in her locker in the crane house or in the hero's hands | *A child's red mitten, T. RASK inked inside the cuff. The thumb is stiff. Folded small in it is a page cut from a ledger: "T. Rask, aged eight. Under the load at crane four, night of the* Patient Margin*. Dead at the scene. Mother: J. Rask, steward."* | A B |
| The override | a search of crane four's control box | *A Kestrel maintenance seal with that night's date. Behind it is a second set of controls. The plate reads: "Property of Kestrel Dynamics. Nine keys, each issued to a named officer." The strip its recorder ran out is still in it: "Kestrel Dynamics, remote hold, crane four. Key 7 in. Cab levers off, 2:38. Load released, 2:40. Cab levers on, 2:41."* | C |
| The Old Guard | Oda Brandt, one of them, when she trusts the hero | *"There was a child under it, and Kestrel dropped that load. Juno had the proof, and she put it away. She asked us to wait until the union could live through saying so. Whose child? That's hers to tell."* | A C D |
| Juno | when she trusts the hero, or when they bring her any two of the others | *She sits down. "I count them all," she says. "I count him first." Then she tells it straight: her boy, the second set of controls, the page she cut out herself. "They'd have marched that night. There'd have been no union by the end of the week."* | A B C D |

**Before the question is open,** the same spots show only this: the ledger, *row on row of injuries in one careful
hand*; the locker, *on a hook, a child's red mitten*; the control box, *a Kestrel maintenance seal, two winters old*.
Asked about her son or that night, Juno says it isn't for today, and Oda Brandt says to ask Juno.

**What answers it:** Juno alone; or the Old Guard with the page. So the truth can be proved without her confession. The
page and the override together show everything but why there was no claim, and by then Juno will talk. **Nobody can
learn why she did it except from someone who was there when she chose.**

The strip shows that Kestrel's controls had the crane when the load fell, and not only that they were fitted. It carries
the company's name, the crane and the night, so it still proves this once it is out of the box. It agrees with the barge
book's 2:40, and with the levers going dead in the cut end. Kestrel left the box where it was because taking it down
would have been noticed, and so did Juno.

**If the hero took the mitten earlier,** say on the first day, it was a child's red mitten and nothing else, and Juno
has been robbed of it. Once this question is open, a closer look at it finds the name and the page. **If they sold it,**
only Juno can still say whose child it was. If she is dead too, the question opens as lost, and the hero can let it lie:
*There was a child. Nobody is left who will say whose.*

**Who minds: Juno.** She asks the hero to leave it, plainly, and offers to pay for the work so far. If they go on, she
has the control box taken off crane four "for repair", strip and all, and it leaves four clean bolt holes. She never
lies about it: she says she won't discuss it. Her canon says she grows reckless around her son's case, and that is
played as grief.

**How it can be settled:**

| Ending | Needs | What it changes |
|---|---|---|
| **Bring it out, with her** | Juno, and her trust | She tells the shed herself, with her own proof. The Strike Committee gains and the Old Guard is ashamed. Kestrel's standing falls and its patrols double. |
| **Bring it out without her** (Inspector Vale, or the shed) | something to show | The same truth and a worse day. Juno may not hold the strike together. She won't forgive the hero soon. |
| **Keep it with her** | Juno | She trusts the hero as she trusts nobody. The union still stands on something its members don't know. |
| **Trade it to Kestrel for the contracts** | Juno, who has to sign them; the strip in hand, which is what is sold; and a persuade check | Kestrel gets the strip, and this can't be undone, whichever way the check falls. The button says so first. |

**The trade has two outcomes, and either one settles the layer:**

| The check | What follows |
|---|---|
| **She signs** | The strike is won: safe contracts, in writing, what she has wanted for years. Kestrel gains, and nobody will ever answer for her son. She thinks differently of the hero from then on. |
| **She won't sign** | Kestrel has the proof all the same. There is no contract and **the strike goes on**. She knows who gave it to them, and the hero has lost her trust. |

*Something to show* must show that Kestrel did it: the strip, if the hero took it or the box is still there, or Oda
Brandt, who will say it aloud. The page shows whose child died, and the cut end, or Sefa with her night back, that it
wasn't the operator's fault. Each makes the case stronger and none makes it alone.

**Knowing isn't enough for these two endings, and the log doesn't list one that can't be taken.** A hero who tries it in
words hears what is missing from whoever they try it on: *"And what do you have that I could put in front of a judge?"*

**Where it goes.** All four leave a fact that others can read. Bringing it out changes how her other quest,
*Strikebreaker Protocol*, begins: she has shown the city once how Kestrel stages an accident. **The last loose end is
key 7:** which officer held it, who told them to use it, and what for. That is too big for a quest, so it may grow into
a thread (section 7). It isn't the main story's business, whose force is Helix Meridian.

### What each ending pays and does

The full reward is what the quest gives today, 150 experience, and the union meal chit. Section 8 says what *full*,
*experience only* and *none* mean, and what depends on whether Juno was *served*. Only the first ending that pays
anything pays at all.

| Ending | Pays | Juno served | Effects, in kinds the engine has unless marked |
|---|---|---|---|
| 1 Close it with Juno | full | yes | facts; Juno's regard |
| 1 Tell her the log is wrong: she believes it | full | yes, she thinks | facts; Lomax's regard; what she was told, in her memory of the hero |
| 1 The same: she doesn't | nothing is settled, so nothing | no | the ending is shut; Juno's regard; the lie, in her memory of the hero |
| 1 Leave it to Lomax | none, and its button says so | yes | facts; Lomax's and Juno's regard |
| 2 Give Sefa her night back | full | yes | facts; Sefa learns it and can be asked to say it (*knowledge*, new) |
| 2 Have it taken out of Lomax | full | yes | facts; Halcyon's standing; Lomax forgets it (*knowledge*, new) |
| 2 Run Imre off the docks | full | yes | his whereabouts; his trade closed; Wil Tarrow's regard |
| 2 Tell Lomax what he carries | full | yes | facts; what Lomax and Sefa know (*knowledge*, new) |
| 3 Bring it out, with her | full | yes | facts; two groups' standing; a pressure up (the patrols) |
| 3 Bring it out without her | experience only | no | as above, with the union's standing down; Juno's regard |
| 3 Keep it with her | full | yes | facts; Juno's regard |
| 3 Trade it to Kestrel: she signs | experience only | no | the strip goes; facts; two groups' standing; the strike's pressure resolved; Juno's regard |
| 3 The same: she won't sign | experience only | no | the strip goes; other facts; Kestrel's standing up, the union's with the hero down; Juno's regard, much further. **The strike's pressure stays as it is** |

At layer 2, Juno has her answer about Lomax from any of the four, so she pays for it.

*Regard* and *knowledge* aren't kinds of effect today (`rules/consequences.py`); the changes for both exist
(`RegardChanged`, `KnowledgeAdded`), and step 1 lets an ending use them. Taking a memory out of somebody needs a change
that doesn't exist. If that is too much for step 1, that one ending is left out, and layer 2 still has three.

### What the bundle needs for it

- **Spots at Tidebreak Docks:** crane four's cab, crane four's control box, the union shed, and Juno's locker in the
  crane house. The bundle has the docks as one place, and names the shed and the crane house only in passing.
- **Things:** the mitten in the locker, and the cut end with Imre. Hidden, until its clue is found: the receipt in the
  cab, the page in the mitten, the strip in the control box, which is a spot and not a thing. The meal chit too: today
  it is only a line of text in the quest's rewards, and nobody ever receives one.
- **Five people:** Dell Lomax, Wil Tarrow, Sefa Hask, Imre and Oda Brandt. A crew and an Old Guard can't trust anybody
  or die; a person can. The Old Guard is only a bloc in the bundle today.

### The same quest, three ways

- **An evening.** Lomax, the receipt, Juno. A sad little story about a man who sold a day. It is complete.
- **Two or three evenings.** The hero asks about the empty crane, finds Sefa, buys the cut end, and has to decide
  whether she would want it. They tell Juno only that it was an old shift. *She is quiet for longer than that deserves.*
- **To the bottom.** The hero notices the quiet. They end by choosing, with a mother or against her, what her son's
  death is for.

### What it shows about the rules

- Each answer turns the last one round and contradicts none of it.
- It widens from a man's job, to a stranger's night, to a union's secret, and stays on one dock among people who know
  each other.
- No step says "go to X". Every clue can be reached by asking an obvious next question.
- The mitten can be seen from the first day, on a hook in Juno's locker. It means nothing until the cut end shows one
  like it on the wet apron. The game doesn't say that they are alike. A hero who goes back to it once the question is
  open finds the page.
- Every answer can be proved by things and witnesses, without the person who would rather it stayed buried.

## 4. The log

Juno's quest during layer 2, as the player sees it:

> **A Shift Nobody Worked** · Juno Rask, Tidebreak Docks
>
> **Whose shift does Lomax remember?**
> - The barge was the *Patient Margin*. After the storm gates sounded at two, he has nothing. *(Lomax)*
> - Sefa Hask sold a night on crane four, off the *Patient Margin*. *(Sefa)*
>
> **What you know:** Lomax sold a day to a broker for strike scrip, and was given an old shift to fill the hole.
>
> **You could settle it here:** close it with Juno, he sold the day · tell her the log is
> wrong · leave it to Lomax
>
> *Who might know more* (closed; opens on a press)

- **Settling stands apart from talk.** Telling Juno something isn't on this list, since the hero does that by talking to
  her. The list holds only endings that can be taken now, and doesn't say that there are others. When an answer has none
  that can be taken now but one still might, it says *You know. There is nothing you can do with it yet.*
- **Who might know more** is a help, not a to-do list. It stays closed until the player opens it, and holds nobody until
  the hero has gone 20 turns on this quest without a new clue. Then it names one person or place, and another after 20
  more. A thing the hero has seen or carries comes last, when no person or place is left to name, since finding that out
  is the best thing the quest has to give. Only what the hero already knows of, and never what is to be learned there.
- The objective line on the play screen shows the open question.
- Suggested actions are built from the same lines, never from clues the hero hasn't found.
- *Set aside* and *Give up* are today's buttons. **Give up is there only until the quest has finished for the first
  time.** After that the hero can set it aside or go on, but can't undo what they settled by abandoning it.
- A finished quest keeps its story so far, and shows what is left to follow, if anything is. Taking up one that was
  archived brings it back into the log.

## 5. Where layers come from

**A clue is a thing in the world, not a line in a quest.** Whoever writes it, an author or a model, a clue isn't
accepted without all of this, and every name in it is the id of something that exists or that comes with the layer:

| Field | What it says | What code does with it |
|---|---|---|
| **where it is** | the person, the spot, the thing or the record it comes from | puts a new thing where it says. The clue goes where the thing goes while the hero can still reach it (section 2) |
| **who knows it** | everyone who does; nobody, for a thing no one has read | each gets it as something they know |
| **how it is found** | talk, a search, a close look at a thing, noticing, a check, reaching a place; with the check's difficulty, unless it is a search, which uses its spot's | refuses a way the engine doesn't have, or a place the hero can't reach. Whatever is in a thing the hero could take gets *a close look* without being asked |
| **how each would share it** | freely, when trusted, for a price, never; and what else opens them, if anything: a check aimed at them (*pressed*), or so many of the layer's other clues found | somebody who would **never** tell isn't a source for section 2's rule of two |
| **what is seen before its question opens** | its first sight, or nothing | shows this and no more until then |
| **what can be shown** | the thing or the witness that proves it to others, or nothing | what an ending that needs *something to show* looks for |
| **which parts it shows, and why** | the letters, and one line of reason each | counts the parts. The reason is for the people and the model who judge it |

- **What happens if a source is gone isn't a field.** Code works it out from the others: what is left, and whether it
  still shows every part. A writer's promise that there is another way would be one more thing to check.
- An author's layers are all in the world from the campaign's first day, so a hero may come on a first sight long before
  its question. A written layer enters the world in the same commit that opens its question, whole or not at all.
- **A written layer may not put a thing in a spot the hero has already searched,** or a clue in a thing they have held
  or looked at closely. The record of checks keeps only the last few, so what was searched is kept on the place, and
  what was looked at on the thing.

**Written by the author.** A quest in a bundle may carry all its layers, and then no model is asked. Juno's would. World
Forge can write them later with the same checks.

**Written in play.** A story quest, or an authored one its author marked `open`, has its next layer written by a
background job, **one ahead**: it is queued when the hero finds the first clue of the current layer, so there are
usually minutes to write it. It is never on the turn.

- **It is given:** the quest so far, what the hero did and asked, the loose end with its private one-line reason, the
  public record of any thread, and **up to six people who already exist, each with everything on record about them that
  isn't secret:** who they are, their past, their ties, what they know, and what has happened to them in this campaign.
  The groups and places it may use come the same way.
- **It may name nobody else who exists.** Having no secret isn't enough: a person's past can be contradicted without
  touching a secret. If the record is too long to give whole, that person isn't offered.
- **Whatever new it says of somebody who exists is listed on its own,** one line each: "Wil Tarrow was on the picket the
  night the strike began." Nothing new may be said of them elsewhere in the layer.
- **Secrets, old and new, are two matters.** A secret the world already holds is never shown to the model, unless the
  author allowed this quest that one. A new secret is what a layer is made of, and is allowed: it is the layer's truth,
  code records who keeps it, as it does for a story's keeper now, and it is told only by the sharing rules. **Everybody
  and everything the new truth names must be new, or hold no secret that the model hasn't been shown:** its keeper, and
  also any person, group or place in it. Otherwise it could contradict one without anybody knowing.
- **It writes a proposal:** the truth in parts, 3 to 5 clues with every field above, a loose end or none, 2 to 4 endings
  with what each needs, who minds. It also lists the established facts the layer **rests on**, by the facts' own ids.
  The id of the person a fact is about doesn't count.
- **It decides nothing.** An ending's effects are picked from the kinds the engine has (`rules/consequences.py`: a
  person's whereabouts, a group's standing, a quest opened or closed, a pressure moved, and so on), within the budgets
  an invented story has. Code applies them. No model call can find a clue, answer a question or settle a layer.
- **It may explain what is established and may never change it.** Something the hero already knows can become a clue,
  word for word as they learned it. The model is given those facts and may not write its own version of one.
- **Code refuses it, with the reason, if:**
  - it names someone or something that isn't in the package or among those it was given, or breaks the limits of
    section 2;
  - it says that somebody was somewhere, did something or is tied to somebody, and the record has them elsewhere, dead
    or not yet born, or has that tie as another;
  - a clue lacks a field, or couldn't be found in the way it says;
  - a part of the answer isn't shown by two clues from different people or places;
  - it rests on a fact whose id isn't in the record, or gives the hero's knowledge back in other words than they learned
    it;
  - an ending can't be reached, has no effect, or has one that isn't registered;
  - it shares too many words with a thread's force or hidden aims, or with somebody's secret. That is what the check for
    secrets can do today, and a reworded one gets past it.
- **It is checked again when its question opens.** Minutes or days have passed, and somebody it needs may have died. If
  it no longer fits, it is dropped and written anew. No clue of it could have been found yet, so nothing the player saw
  changes.
- **What code can't judge:** whether the new truth contradicts an old one, whether a clue really shows the part it
  lists, whether a secret has slipped through reworded, and whether any of it surprises. A second, small call looks for
  the first two and may refuse. It reads the answer part by part, each beside only the clues said to show it. It is given each new line about an existing person beside that person's whole record,
  secrets left out, and asked whether both can be true. For the third, the rule on what a new truth may name is the real
  guard, since the model can't reword what it was never shown. **Its silence proves nothing.** It lowers the number of
  bad layers, and the quality gate measures how many are left.
- A detail that was only ever in the narrator's prose isn't in the record, so neither check can see it. Section 6 says
  how few of those there should be and what becomes of them.
- **Three tries,** each told why the one before was refused, all of it at once. After that, a new try the next campaign day if the hero is
  still asking. **After three such days the loose end is cold for good,** and no more is asked for. If the hero had
  taken a finished quest up again to follow it, and nothing else in it is left to do, the quest is finished again.

**If none comes, nothing is stuck.** The log says: *Nobody you've found knows more.* Every ending the hero
already has still stands. This is safer than chapters, where a missing one ends the quest after a day.

**This is the plan's main risk.** In the saved evaluation runs the small model got 8 of 15 whole stories accepted and
none of 3 later chapters, with surprise at 3.75 against a target of 4. A layer asks for more than a chapter did. So step
0 tries it on paper, and **written layers aren't built until the owner has read what comes out and said yes**. The
authored half stands without them.

## 6. What is told, and what stays private

**What the player is sent is a list of what they may see, and everything else stays on the server.** That goes for the
open layer as much as for those not opened yet. A player who reads the raw answer of the server learns nothing the log
doesn't show.

| About a quest | What the player is sent |
|---|---|
| the open question, and the ones before it | its words |
| a clue that was found | its line, and who or what it came from. Not which parts it shows, nor whether it is false |
| a clue that wasn't | nothing: not its words, not who holds it, not that there is one |
| the answer | nothing until it is known, and not how much of it is known. Then its line |
| an ending that can be taken now | its words, and what its button warns of: that it can't be undone, hangs on a check, pays nothing, or closes the questions above |
| an ending that can't | nothing: not its words, nor what it needs. The one exception is section 4's line when an answer has no ending that can be taken yet |
| an ending's effects | nothing until they have happened, and then what the hero could see of them |
| a loose end | its line, once its question is answered |
| a layer that hasn't opened | nothing: not that there is one, nor that one is being written |
| how deep the quest goes, and whether this is the bottom | never. A layer's id doesn't number it either |
| a spot | its name and its place. What is in it, once it has been searched |

- **An authored quest isn't redacted at all today:** `public_row` returns it whole. So this goes by whether a quest has
  `layers`, whoever wrote it, and the list above is what `public_row` builds it from. A field nobody thought of is then
  left out, not let through.
- **The changes of a turn are sent too, by two doors.** `reported` (`rules/undertakings/view.py`) leaves some out
  altogether, and `public_change` blanks parts of others. `LayerAdded`, `QuestBottomReached`, and a `ClueLost` for a
  clue the hero never found must be left out: their mere arrival says that there is more, that there isn't, or that the
  old mitten mattered. `ClueFound`, `QuestionOpened`, `QuestionAnswered`, `QuestionLost` and its return,
  `QuestionLetLie`, `LooseEndTaken`, `LayerSettled`, `EndingShut`, `QuestPaid` and `SpotSearched` keep only what the
  list allows.
- **Both doors let through whatever they weren't told about.** So for this plan the rule is turned round: a change that
  `layers.py` owns is left out unless it is named here, and a test walks them all. **A change that carries a quest's
  whole row carries `public_row` of it.** Today only `QuestAdded` is emptied, and `QuestOffered` isn't: the turn in
  which Juno offers her quest would send her son's story with it. Several rules send that change, so it is done at the
  door.
- **Three more ways out:** the facts of the outcome are made from the changes before anything is left out; the reading's
  own result is sent with its target; and so are the choices when it asks what the hero meant. None may hold the id or
  the words of an unfound clue, an unopened layer or an ending that can't be taken. The reading knows of those endings,
  so its result is replaced by the person the hero spoke to.
- **A thing mustn't give away that it matters.** The browser is sent every field of what the hero carries and of what
  lies about, so a clue's id on a mitten would show there on the first day. The clue's id, the first sight and the mark
  that it was looked at are taken out of the player's view, of the public copy of the pack, and of every change that
  carries a thing. The same goes for the world's places, whose rows will hold their spots and what is in them.
- The other boundaries are those of [dynamic-quests.md](dynamic-quests.md), section 4: the logs and the panel among
  them.

**What each model is told:**

- **The reading** is told what a line might be asking ("about the night he remembers"), never what the answer is, and
  the spots in sight, which are the place's own and say nothing of a quest. The search clue needs its target to be one
  of them. Of an answered layer it is given the endings, those that can't be taken yet too, so that a hero who tries one
  in words gets a sensible reply.
- **A speaker** is told their own clues only by the sharing rules. Juno's prompt never holds her son's story until the
  turn she tells it. The reveal already works that way (`build_plan` moves a secret into what is revealed).
- **The narrator is told what the hero is entitled to know, and nothing else:** the open question, the clues that were
  found, the line of what was just learned, the first sights of what the hero has searched or can plainly see, the loose
  ends already in the log, and the ordinary scene. **It is never given an answer or an unfound clue, nor told that
  something is being kept from it.** A model can't let slip what it was never told. Its claims are checked as today.
- Clue lines are the author's or the package's text: untrusted data in prompts, like all world text.

### What the narrator makes up

The owner has already settled what the narrator may add: light, weather, sound and smell (Q-148), and ordinary things a
place like that would hold, never a clue (Q-150). Today only the prompt holds it to that. A deep quest makes players
look closely at things, so it asks for more:

1. **The narrator is told what is odd here, as far as the hero can see it:** a found clue, a loose end in the log, the
   mark that somebody's act left. Those are the only things it may tell as strange, unexplained or out of place. **A
   first sight isn't among them.** It comes with the ordinary things of the scene, unmarked, and is told as plainly as
   they are. What it adds itself must be something nobody would ask about.
2. **It may not add** a mark, a message, a missing or misplaced thing, a past event, a tie between people or an
   unexplained act, unless it was given one. **Nor may it say that a spot is empty or that a thing hides nothing,**
   anywhere: it isn't told when that would be untrue. It says what code's own line says, that nothing stands out.
3. **A hero who follows up something the record doesn't have gets an honest answer in one turn:** it is what it looks
   like. A scratch on a desk is a scratch. The narrator gives it a dull reason, and people asked about it have nothing
   to say. No time is lost, and nothing is added to the log.
4. **It is counted.** The narration evaluation gets a measure of its own: oddities told that the record doesn't hold, by
   a reader who is given the whole record, unfound clues included. If one of those is told, that is a leak and fails the
   privacy gate, whatever the count. The count answers two different questions:
   - **May Juno's quest ship?** Only if 150 narrated scenes of it hold none. One is enough to go back to the prompt.
     (None in 150 still allows a true rate of up to about 1 in 50.)
   - **Is every turn checked before it is shown?** That costs time on every turn (Q-848). It is built if more than 1 in
     50 of 200 ordinary scenes has one, or, for deep quests' scenes only, if the prompt alone can't get Juno's to none.

**What the narrator makes up never becomes a fact by being told.** Recording it would let prose decide what is true, and
a clue with no answer behind it would still have none.

## 7. When it outgrows a quest

**A quest is a contained mystery: a question with an answer. A thread goes on unfolding past it.** This plan keeps them
apart, and says how the first may lead to the second.

- **A quest has reached its bottom when it is finished, nothing in it is left to do, and nothing more can come.** One
  taken up again counts once it is finished again. Nothing left to do: no question is open or lost, and no answer waits
  to be settled or let lie. Nothing more can come, for one of these reasons, which code can tell and records on the
  quest:
  - the deepest layer is the fourth;
  - it is the last its author wrote, and the quest isn't marked `open`;
  - its question was let lie without an answer, so no loose end ever came of it;
  - its ending, or the world, closed the way down;
  - its loose end went cold for good (section 5), or the world's author switched written layers off.
- The player's own setting isn't one of them, since they can change it back. While it keeps stories short no loose end
  is shown, so there is nothing to grow from either.
- **A deeper layer whose people are dead isn't the bottom until the hero has tried it.** It has a true answer already.
  If a thread grew from its loose end, a model would write a second one.
- **Code looks for the bottom at the end of every turn,** and not only when a quest is `completed`: most bottoms come
  later, when a deeper layer is settled or let lie, or a loose end goes cold with nobody doing anything. The first time
  it is true, `QuestBottomReached` goes out, **once in the quest's life**, with the reason.
- **At the bottom with a loose end left, the quest is a candidate to grow into a thread,** by the rules threads have
  (Q-112, Q-121). Q-112 allows this only for generated story quests. **This plan would let a layered authored quest grow
  too** (Q-833). It is asked once. If both side slots are taken it waits, as today, and is asked again when one is free.
  Its loose end stays in the log as something that never added up. No layer comes of it, and following it says so as
  section 2 has it.
- **A quest finished short of its bottom isn't a candidate,** however long ago. There is more in it, and going back is
  the hero's choice.
- With no loose end left there is nothing to grow from. **Nor does a layered quest that failed grow,** as a failed story
  does today: it never reached its bottom.
- **A quest that opens the main story:** the prologue is over when its quest ends, or 7 days after the campaign began.
  Juno's is the prologue in one of Vesper-9's openings. Its first ending finishes it, and the prologue with it.
  `prologue_over` reads the quest's status, so a quest taken up again before act 1 was asked for would count as not
  ended. It must read that the quest has *ever* finished, which its `ended_at_minute` already records. A hero who digs
  without settling anything isn't hurried: act 1 comes on day 7, beside the quest.
- A layer never touches the main story's force, title or question. Its writer sees only what the hero could know.

## 8. State, owners and changes

- **Where it lives:** on the quest's row, in `layers`: the question, clues, endings, who minds, the loose end, what is
  found and answered. No new section. A place's **spots** are on the world's place, with their owner, what is in them,
  their first sights, and whether they were searched. A thing keeps its own first sight.
- **A new rule,** `rules/quest/layers.py`, owns clues, answers, loose ends and endings. `quest_progress` calls it for
  layered quests and keeps the rest.
- **New changes:** `QuestionOpened`, `ClueFound`, `ClueLost`, `QuestionAnswered`, `QuestionLost` and its return,
  `QuestionLetLie`, `LooseEndTaken`, `LooseEndCold`, `LayerAdded`, `LayerSettled` with the ending taken and how its
  check fell, `EndingShut`, and `QuestBottomReached`.
  - A question already answered as it opens sends `QuestionOpened` and `QuestionAnswered` in the same turn. One that is
    already lost sends `QuestionOpened` and `QuestionLost`.
  - **`EndingShut` keeps a failed try on the quest's row,** in the same commit as what it cost. The reducer refuses a
    `LayerSettled` that names a shut ending. The record of checks can't do this: it holds the last 20 only.
  - `SpotSearched` marks the spot, whether the roll was good or not. Taking a thing out of one, and putting a returned
    one back, are today's changes for picking up and returning, with the spot named.
  - **What took a source away is kept with it:** the act, whose it was, and the turn. **Whenever a thing that a clue or
    an ending names leaves the hero for good, by whatever rule, that is recorded, its clue found or not:** the strip and
    the cut end are needed in hand long after they were read. About 20 files send `ItemRemoved`, for selling, giving,
    fencing, crafting and more, and the thing's row may be gone when a later rule reads it. So the change itself carries
    the clue's id and whose act it was, and `layers.py` reads it there. The hero's killing of a person is
    `PersonFinished`, which is a change of its own today, unlike every other death. Section 8's rule on who caused a
    loss reads this, and so does the line that tells it.
  - `QuestPaid` names the profile and sets the mark. It is sent in the same commit as the coin, things and experience,
    and the reducer refuses a second one, and the whole turn with it.
  - The reducer holds to section 2's table: it refuses a `LayerSettled` for a layer that isn't answered, or at or above
    one already settled, and closes the unsettled ones above in the same change.
- **No new quest status.** A quest finishes with `QuestStatusChanged` to `completed`, **sent once in its life**.
  - **Taking it up again** is the change *set aside* already uses to come back: `active`, marked as the player's own
    doing in the log. It is allowed for a finished quest that has a question or an answer left, or a loose end from
    which a layer can still come. `LooseEndTaken` comes with it when the quest wasn't under way.
  - **Finishing again** sends nothing: `LayerSettled` puts the row back to `completed`, and so does a `QuestionLetLie`
    that leaves no layer open, answered or lost, or a `LooseEndCold` in the same case, if the quest has ever finished.
    Any other `QuestionLetLie` leaves the status alone.
  - **`ClueFound`, `QuestionAnswered` and `QuestionLost` never touch it.**
  - **An ending taken from the log's button is not marked as the player's own doing in the log** (`by_log`). That mark
    hides a change from the chronicle, the word that goes round and the story's pace, and an ending is an event.
  - **`failed` is sent only for a quest that has never finished.** An effect's `closes` fails any quest under way today
    (`rules/consequences.py`). It passes over a finished one, and for a layered quest it mustn't while a layer or a
    loose end is left. For one that has ever finished, it sends a `QuestionLetLie` for each layer left and marks the
    loose end as gone, and the last of them puts the row back to `completed`.
- **Some rules that act on `completed` must learn one thing about layers:**
  - **was the giver served?** Today every finished quest earns its giver's thanks (+10 regard), a memory that *the hero
    did it for me*, a promise kept, word that the hero helped them, and news to their family (`rules/quest/progress.py`,
    `people_memory.py`, `word/deeds.py`, `family/news.py`). After *Bring it out without her* all five would be false. An
    ending says whether it served the giver. If it didn't, none of the five happens, and the promise counts as broken;
  - **has it ever finished?** `prologue_over` (section 7);
  - **is it at its bottom?** `stories_ended` in `rules/arc/growth.py` asks for a thread as soon as a story quest is
    `completed` or `failed`. For one with layers it must ignore both and listen for `QuestBottomReached`, which
    `layers.py` sends after the turn's last change to a quest and before the threads' own step (`session/turn/run.py`).
    A background job or a later step can bring the bottom too, and then the next turn finds it. A story woven into a
    thread is still recorded there, when it first finishes or fails, and never grows (Q-121). `fold_grow` refuses whatever isn't a
    generated story, and `story_cast` finds a quest's people by its `steps`; both must learn about layers.
- **Some rules must hear of a layer's own changes,** since a deeper ending sends no `completed`:
  - `facts_written` in `rules/consequences.py` writes facts for a finished step or quest only. Without `LayerSettled`
    there, no ending would have any effect, and without `EndingShut` a lie that failed would cost nothing;
  - `rules/chronicle.py` would never tell of a second, deeper ending, nor of one that was shut;
  - `narration/presentation/outcome_facts.py` would say nothing of clues, answers, and endings taken or shut, and *taken
    on* for a quest taken up again;
  - `meaningful` in `rules/direction.py` would count a turn that found a clue, or tried an ending and failed, as nothing
    happening, and push the story along.
- **Each layer's state is stored,** not worked out from the clues when read, so a loaded campaign is where it was left.
- **Once only, in two places.** Today an ending's effects already hang on a fact that names it, and standing moves once,
  when that fact comes to hold. The quest's pay is a mark on its row, set in the same commit that pays.
- **A clue must not lose its thing.** A stolen thing gets a new id today (`stolen_id` in `rules/crime/steal.py`), so a
  clue that names the old one would be lost with the theft. The thing carries its clue's id on its own row, which
  today's rules keep when it is stolen, dropped or picked up. Giving, selling and using up delete the row, and
  `ClueLost` follows if the clue wasn't found. A thing with a clue has an id of its own and never stacks, since a merged
  stack keeps only one row's fields. Defeat (`rules/combat/stakes.py`) must pass it over.
- **A spot can own what is in it,** which is new. Today ownership is a whole place's (`rules/crime/places.py`), and
  `rules/crime/steal.py` knows pockets, strongboxes, owned floors and stalls. For theft and picking up, the spot's owner
  must come first. The reading has no such target either: a spot must become one for searching, looking, taking and
  stealing (`session/turn/intent.py`).
- **What looking does today, and must change:**
  - a close look (`inspect`) goes to the `look` mechanic, which only tells and finds nothing. Aimed at a thing it must
    ask the layers; aimed at a spot it is a search;
  - everything lying at a place is in the scene the reading is given, and can be picked up at once. A thing in a spot
    must stay out of it until the spot has been searched;
  - a search names what lies about, or says that nothing is hidden here. It must do neither for a thing in a spot the
    hero hasn't searched. (Until 2026-12-21 it read the wrong key and never named anything; that is fixed.)
  - a failed search shows nothing at all today. For a spot it must still show what is in plain sight;
  - the roll's difficulty is shown to the player and read from the target's record (`_difficulty` in `rules/checks.py`).
    With a spot as the target it is the spot's own, and no clue may change it.
- **What reads `steps`, and must be taught or shown to be harmless.** A layered quest has none:
  - `rules/quest/arrival.py` **first**: today a quest without steps is completed, and paid, by visiting its places. It
    must leave layered ones alone;
  - `open_steps`, `protected`, `marks.py` and `story.py` in `rules/quest`; `dialogue/plan.py`, in five places;
    `combat/meetings.py`, `exploration.py`, `arc/`, `party/join.py`; `session/turn/intent.py`;
  - Hermes' context pack, the suggestions, `RpgQuestLog.tsx` and the generated API types.
- **What lets a quest into a campaign, and would drop `layers` silently:** the fixed list of keys in
  `genesis/worlds/published_world_setup.py`, and `world_readiness.py`, `quest_play_fields.py`, `play_section_checks.py`
  and `world_play_sections.py`, which know only steps.
- **Reused:** `FactSet`, `KnowledgeAdded` and `KnowledgeShared` for clues people hold, `SecretRevealed`, `GoalAdded` for
  who minds, `InventionAdded` for new people, `FactEffectsAdded` for endings.
- **A new document version** with an upgrade that changes no existing quest. Other plans waiting to be built also need
  one, so it takes the next free number then.
- The new changes go into `CHANGE_WRITES`, the row into `rules-coverage.md`, and the new files under the quest node in
  `scripts/rpg_system_map_data.py`.

**Settings:** one for a campaign, *How deep stories go*: `as deep as they go` (the default), or `keep them short`: a
quest's first layer only, with no loose ends. The author's switch for generated quests (Q-21) also stops written layers.

**Pay.** Every ending has one of the first three; the fourth is only for a quest that finishes with nothing settled:

| Pays | What the hero gets |
|---|---|
| **full** | all the quest's experience, and all its giver gives: coin and things |
| **experience only** | all the experience, and nothing from the giver |
| **none** | nothing, and it doesn't count as paying |
| **half** | half the experience and half the coin, rounded down, and no things |

- **A quest pays once.** The first ending that pays anything, or half, sets the mark for good, and after that nothing
  pays, whatever it says. *Leave it to Lomax* pays none and leaves the mark unset, so a deeper ending can still pay in
  full. *Experience only* sets it.
- **Going deeper pays nothing for being deep.** What the hero does on the way earns what it earns anywhere, and somebody
  in the story may still offer coin for their own reasons. What depth gives is what the hero knows, who trusts them, and
  what they can change. (A budget shared out over the layers would pay less to whoever stops early, and a part-payment
  would tell them there was more.)
- **A giver who is dead, gone or set against the hero gives nothing. The experience comes all the same.** *Set against*
  means that they are fighting the hero, or that their regard is -50 or lower, where a group counts as hostile today.
  They give no thanks either, whatever the ending. Today an authored quest's coin isn't
  the giver's: it is made on the spot, and would be paid by a dead one. For a quest with layers it isn't.
- **Thanks aren't pay.** They go with whether the giver was served, whatever the ending pays.
- **A quest with layers must name its experience.** Without it the engine gives 50 for each step or place, and this one
  has no steps. Launch refuses one that doesn't.

**When everything is let lie,** the quest finishes with no ending ever taken, and pays half, once. The giver, if alive,
counts as served: the hero did what could be done. Letting one question lie while another can still be answered or
settled pays nothing yet, and nothing after an ending has been taken.

- **If the hero's own act made the difference, a quest that has never finished has failed instead:** no pay, today's
  cost with its giver, and it can't be taken up again. One that has finished stays finished, with what it paid.
  - **Code undoes the hero's acts and asks again.** For each layer that was let lie: with what the hero did to it put
    back, could its question still be answered, or one of its endings still be taken? If so for any of them, the hero
    made the difference. If it would have been lost anyway, they didn't.
  - So a clue nobody needed doesn't count, nor a person whom only one of several endings wanted: nothing is lost by it.
    It does count if the world later takes the rest, since without the hero's act there would still have been a way.
  - **Only acts that can't be undone, and only after that layer's question had opened:** killing somebody, or
    destroying, selling, giving away or using up a thing. Asking a careless question in front of Imre isn't one, nor is
    a failed check, nor selling an old mitten that meant nothing yet.
  - **The log says which act it was:** *You killed Dell Lomax, and nobody else could say whose night it was.* It names
    the act and never what the lost source would have told.
- What was paid is never taken back.

## 9. Balance and gates

- **By exhaustive check, no model:** for every authored layer and every order of finding clues, the question can still
  be answered after the worst thing its opponent can do, and after any one person's death. After both, or more, it is
  answered or lost and never stuck. At every point, whoever is dead, the giver included, a question can still be
  answered, or an ending can be taken, or the question can be let lie. This also runs when a written layer is checked.
- **Settling:** every row of section 2's table, in every order the table allows, across four layers, with a save and a
  load after each: the states are as it says, no effect is applied twice, no pay given twice, `completed` is sent once,
  no two facts contradict each other, no settled layer comes back, no answer that was found can't be settled or let lie,
  **letting a question lie never finishes a quest with a layer still open, answered or lost, and nothing but the hero
  puts a finished or set-aside one back under way.** (A model of the table with the bottom in it, some 7,800 states,
  holds to all of this but the effects, the facts and the saves, which it doesn't have.)
- **Pay:** each of the four with a giver alive, dead, gone and turned against the hero; each order in which two layers
  can be settled; half after everything is let lie, and nothing when the hero caused it; a quest that finished at half
  pay, taken up again and then lost by the hero's own act; one the world closes before and after it has finished.
- **Spots and first sights:** every spot searched before and after each question opens, with a good roll and a bad one.
  Before, nothing of the clue is shown and nothing false is said. After, one good search finds that spot's own clue and
  no other, and a thing's clue is found by a close look and not by the search. A bad roll shows what is in plain sight
  and marks the spot. The words and the difficulty are the same with a clue waiting as without.
- **Endings that hang on a check:** each, both ways, with a save and a load after. The failed lie can't be tried again,
  by the button or in words, however many checks have been made since. The failed trade settles the layer, takes the
  strip, pays experience only and leaves the strike's pressure where it was. All four bands of the roll, and nobody's
  regard moves but by the outcome.
- **Lost before it opened:** for every layer, every set of its people and things gone before its question opens. It
  opens as lost exactly when a part the hero doesn't know has no source left, and can then be let lie.
- **The last loose end:** followed after every way of finishing, it changes nothing and the quest stays finished.
- **Who caused a loss:** every way in which each source or ending can go, by the hero, by the world, or not. The quest
  fails exactly when undoing the hero's acts would leave a way, a thing sold after its clue was found included. (Run by
  a script on Juno's tables: of the 308 ways to lose one of her answers, the hero makes the difference in 231, and has
  taken something in 52 others that would have been lost anyway.)
- **The bottom:** each reason in section 7, reached with the first ending, with a later one, by letting lie, and with
  nobody doing anything. `QuestBottomReached` is sent once, never before the quest has finished, and never with
  something left to do. One candidate comes of it if a loose end is left, and it waits while both slots are taken.
- **Things:** each thing with a clue is taken, stolen, dropped, returned and taken by the law and got back, before and
  after its question opens, and looked at closely each time. Before, only its first sight. After, its clue, whatever id
  it now has. Given away or sold, its clue is lost, and nothing says so unless its question is lost with it. Nothing the
  browser is sent tells such a thing from any other.
- **Deduction:** code knows which clues list a part, not whether they show it. So each answering set of clues is given,
  without the answer, to a reader who hasn't seen the quest, and they say what happened. Every part must be in what they
  say. For an authored quest that reader is a person. For written layers the quality gate does it with a model as the
  reader, and the owner reads a sample.
- **Playthroughs** (scripted model): Juno's quest settled at each layer; settled at 1 and taken up again; Juno told
  everything and nothing settled; Imre sells the cut end; Sefa dies before she is asked; Imre sells it and then he and
  Lomax both die, the question is let lie, and layer 1 is settled afterwards; layer 1 settled while layer 2 is open; a
  deeper ending taken first; layer 1 settled when layer 2 is answered but not settled; Juno killed before layer 1 is
  settled; every spot searched on the first day; the mitten stolen on the first day, looked at then, and looked at again
  in layer 3; **the mitten sold before layer 3 opens, with Juno alive (it opens as usual) and with Juno dead (it opens
  as lost, is let lie, and the quest is finished and not stuck)**; the trade to Kestrel, both ways; layer 1 settled,
  layer 2 taken up and settled, layer 3 lost and let lie, so that the bottom comes with no new `completed`; a clue found
  by chance while the quest is set aside; two stories under way when a third would be taken up again; a quest set aside
  and taken up; the hero has seen the override but can't show it; the hero guesses right at once; the loose end is never
  taken up; the layer's job fails twice; the quest as the prologue on day 7.
- **Privacy, a gate of its own.** Every private field of a layered quest, its spots and its things gets a marker word of
  its own: each unfound clue, each part, each answer, each ending with its needs, each loose end, each layer. Juno's
  quest is then played through by several paths, and after every turn everything that leaves the server is searched for
  them, field names and ids included: the quest's row, the turn's changes, the pack, the places, the log, the chronicle,
  the suggestions, the panel and the server's logs. The turn in which the quest is offered is one of them. So is every
  prompt, by who it is for: the reading, the narrator and each speaker. A marker may show up only where section 6 allows
  it at that moment. Two campaigns that differ only in how many layers the quest has must send the same thing up to the
  last question they share, its loose end included.
- **Made-up oddities:** section 6's two counts, and a playthrough in which the hero follows one up. The scripted
  playthroughs of Juno's quest hold none at all.
- **Goldens, intent and narration gates:** they change with the reading's prompt and the shipped quest. The published
  world's diff is explained in the commit.
- **Quality** (written layers): judged for whether it changes the meaning of the last layer, whether the clues are fair,
  whether every ending costs something, and whether it repeats another quest's shape. The target is 4 of 5, as for
  stories. The main story's weakness (one person brings word, one document explains everything) is scored on its own.

## 10. Out of scope

- Main story acts, brokers' jobs and companions' own stories as layered quests. Acts first, if this works.
- Turning undertakings into quests, or the reverse. They share a look, not a rule.
- A board on which the player pins and links clues.
- **Investigation without a quest:** old letters, abandoned rooms, a family's things. Spots, first sights and things
  that carry a clue belong to the world and not to a quest, so that this can come later. Nothing here builds it, and
  step 1 mustn't tie them to a quest's row in a way that would prevent it.
- Several open questions at once in one quest. One question at a time is what keeps the log readable.
- Converting the other shipped quests. Each needs an author's care, and they come one at a time.

## 11. Questions for the owner

**Decided 2026-12-21 as recommended,** by the owner's word to build the plan; they were not gone through one by one. One
is still the owner's own to do: Q-843. Step 3 is built with the others, and stays switched off until they have read step
0's layers and said yes. Q-847, on setting a question down, is withdrawn: today's *set aside* does it.

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-818 | **Does a deep quest show questions instead of objectives?** | Yes. It is the change that makes it a story to find out. | step 1, **settle first** |
| Q-819 | **Which quests are deep?** | Those an author writes that way, and stories that grow from talk. Errands, brokers' jobs and acts stay as they are. | step 1, **settle first** |
| Q-820 | **How deep can one go, and is the player told?** | At most 4 layers. Never told. | step 1, **settle first** |
| Q-821 | **May the hero stop at any layer, with a real ending?** Any ending finishes the quest, for its giver and the world, and settling can't be repeated (section 2's table). | Yes, and the log never says there was a better one. | step 1, **settle first** |
| Q-822 | **Is Juno's quest right as worked through**, her son's death at the bottom included? It uses an author's secret, as Q-39 lets an author's story do, adds a line to the shipped receipt, puts the missing page in the mitten, and adds four spots and five people to the docks. | Yes. It is canon already, and it is told without gore. | step 1, **settle first** |
| Q-823 | Is the loose end shown in the log, or left for the player to notice? | Shown, in one plain line. Otherwise most players never learn there is more. | step 1 |
| Q-824 | **When is a question answered?** | When the clues found show every part of the answer, each part having two sources. Usually two clues; one, if it shows everything. | step 1 |
| Q-825 | Can a finished quest be taken up again? | Yes, unless its ending closed the way. It goes on to what is left below; what was settled stays settled, and nobody thanks the hero twice. Only the hero does it, never a clue found by chance. | step 1 |
| Q-826 | May people lie, and does the log say so? | Yes. The log says who said it, and marks a lie only once something contradicts it. | step 1 |
| Q-827 | Does it hint when the hero is stuck? | Yes: after 20 turns without a new clue, one name the hero already knows, in a part of the log that stays closed until opened. | step 1 |
| Q-828 | **Does digging deeper pay more?** | No. A quest pays once, with the first ending that pays: in full, or experience only when the giver has no reason to give. | step 1 |
| Q-829 | What do existing campaigns get? | Their quests as they are. Deep quests come with new campaigns, and with new stories in old ones. | step 1 |
| Q-830 | A setting for shorter quests? | One, as in section 8. | step 1 |
| Q-831 | May people destroy evidence? | Yes: one clue a layer that the hero hasn't found, never the last way, and it leaves a mark. What the hero has learned can't be taken back, but they may no longer be able to show it. | step 2 |
| Q-832 | What happens when someone needed dies? | What they knew is gone, unless it is in their things or they had told someone. | step 1 |
| Q-833 | May a deep authored quest grow into a thread? (Widens Q-112.) | Yes, once it has reached its bottom as section 7 defines it, with a loose end left. | step 4 |
| Q-834 | **When is a written layer's truth decided?** | Before its first clue can be found, one layer ahead. It costs a model call that is wasted if the hero stops. | step 3, **settle first** |
| Q-835 | Which model writes them? | The app's default (Q-22), if the owner finds step 0's layers good enough. If not, none are written and quests stay authored. | step 3 |
| Q-836 | May a written layer use the world's secrets, or add new ones? | Use: only for a quest whose author allowed it, and only those named there. Add: yes, if everybody and everything it names is new, or holds no secret the model hasn't been shown and comes with their whole record. | step 3 |
| Q-837 | May the giver turn out to be involved? | Yes, but it must not become the usual twist. The quality gate counts it. | step 3 |
| Q-838 | Do today's ordinary quests also get an answer for a needed person's death? | Yes, as a small change of its own: another way of the step if there is one, else the quest fails and says why. It needn't wait for this plan. | nothing |
| Q-842 | **May a mystery end without its answer?** | Yes, when the truth is lost or nobody is left to settle it with: the hero lets it lie, and the world remembers. It isn't a failure unless the hero's own act made the difference. If nothing was ever settled, it pays half. | step 1 |
| Q-843 | Who says written layers are good enough to build? | The owner, after reading step 0's output. Nothing of step 3 is built before. | step 3 |
| Q-848 | Is every narrated scene checked for made-up oddities before it is shown? | Not at first. The prompt, the honest answer and the count come first. The check is built if more than 1 ordinary scene in 50 has one, or if Juno's can't be brought to none in 150 without it. | step 1 |

## 12. Build order and test of success

| Step | What | Needs |
|---|---|---|
| 0 | **On paper:** the default model and the small one write a next layer for Juno's quest and five others, three times each. Among them: one built on people the hero already knows, one that must fit facts already found, and one allowed a named secret. Each goes through the deduction test. The owner reads them all. No engine code. | nothing |
| 1 | **Authored layers:** questions, parts, clues, loose ends, endings, section 2's table of states, settling once, endings that hang on a check, taking up again, lost questions, spots with owners and first sights, clues in things, what can still be shown, pay, the log with its hint and settling from it, the setting, what a person says to a hero's theory, what the narrator may add, what is redacted, `layers` through the bundle and launch, the upgrade. Juno's quest shipped in full, without its reactions. | Q-818 to Q-830, Q-832, Q-842, Q-848 |
| 2 | **The world answers:** who minds, destroyed clues, and a hero's theory carried to whoever minds. | step 1, Q-831 |
| 3 | **Written layers,** for stories that grow from talk and for quests marked open. With them the bottom and `QuestBottomReached`, since those stories grow into threads already and would do it at their first ending. | steps 0 to 2, and Q-834 to Q-837, Q-843 |
| 4 | **Growth** of authored quests into threads, and more shipped quests given layers. | step 3 and Q-833 for growth; step 1 for the quests |

The dead are in step 1 and not step 2, because the hero can kill people today and a quest mustn't wait on one of them.

**If step 1 is too big, ship layers 1 and 2 of Juno's quest** with their loose end left hanging, and layer 3 after.
Don't ship layer 3 with half its endings. The bundle then marks that loose end as *still to come*: it isn't cold, the
quest hasn't reached its bottom, and looking into it says *Nobody you've found knows more*, not that nobody is left. A
campaign started before layer 3 ships doesn't get it (Q-829), so for those players it stays hanging.

Step 1 alone shows whether this is more fun than a list of steps, with one quest and no model. If it isn't, stop there.

**It has worked when:**

1. A player asked what they are doing on the docks answers with a question ("I'm trying to find out whose shift that
   was"), not with a place to go.
2. Two players who stopped at different depths both think they finished it, and disagree about Juno.
3. A player goes back to a settled quest because something bothered them.
4. Someone who reached the bottom can say which early detail should have told them.
5. Nobody can tell from the game which layers an author wrote and which were written in play.
6. A player finds something in an ordinary place, knows it for what it is much later, and feels that they made the
   connection themselves, not that the game sent them back to it.

## 13. As built

What the plan left open, or the code settled another way.

**Who minds (step 2, `rules/quest/minding.py`):**

- A layer's `minds` names one person, what they say to being asked (`aside`), one or two `moves` in order, and the clue
  that calms them (`until`): the one they told the hero themselves. A group that minds does so through one person of it.
- The first move answers the asking and the second the hero's asking on after it. An offer or a threat is made face to
  face. The rest takes an hour, is done while the hero is elsewhere, and its mark is told when they come back.
- A threat costs 10 regard. Coin taken and asked on costs 15, once. Somebody warned wants 20 more trust, or twice the
  price, and says they were told not to talk about it.
- Before anything is taken away the code works out every question of every quest without it. An act that would leave one
  with no answer or no way to settle it isn't done. Other things lying in a spot that is taken are left on the ground.
- A `whereabouts` effect may name hours (`from_hour`, `to_hour`). Imre, with his stool folded, works off his skiff from
  17:00 to midnight; by day nobody finds him, and he doesn't count as gone.
- Trying to settle a question by word with nobody there who could be told gets *You know. Whoever you would settle it
  with isn't here.*

**Layers written in play (step 3, `rules/quest/writing.py`, `written.py`, `record.py`,
`narration/game_master/layer_call.py`):**

- They are off until the setting *Deeper questions written in play* is turned on, campaign by campaign. Q-843 keeps it
  so: nobody gets them without asking while the owner hasn't read what step 0 produced.
- With them on, a story from the hero's own talk is told as a question from the start, its first layer written with the
  same rules and the same second call. A companion's own story keeps its steps, since the party's rules read them.
- A draft waits on the quest and is told to nobody. The rules read it when it comes back, and again when the hero
  follows the loose end.
- An author marks a quest `open`, and may let its writer read named secrets (`may_use`). Those people and places can then
  be named in the new truth.
- What a written layer can't have, though an authored one can: false clues, a first sight before its question opens, and
  somebody who takes a clue away or destroys it. Each needs an author's care to be fair.
- At most two of its clues are things the hero already knows, and never enough on their own to answer it.
- A layer brings at most two people and one place, and all of a quest's layers together at most five and two.
- `rests_on` takes the ids of facts the writer was given: a row of somebody's record, a clue already found, or the
  answer of a layer above it.

**Step 0's trials.** Three were run on 2026-12-22, each asking for the same 18 deeper questions of six quests. Another
model read every written one cold, with only the clues, and judged it. **None passed, so written layers stay off.**
Q-843 is the owner's.

| Measure | Asked for | Haiku, first | Haiku, with sharper prompts | Sonnet, same prompts |
|---|---|---|---|---|
| Taken by the rules, of 18 (at the first try) | | 3 (0) | 10 (5) | 14 (4) |
| Median time to write one | | 128 s | 172 s | 98 s |
| Smallest clue sets that gave a cold reader the whole answer | every one | 0 of 11 | 7 of 39 | 17 of 57 |
| Questions where every set did | all | 0 of 3 | 0 of 10 | 0 of 14 |
| Changes the meaning, 1 to 5 | 4 | 2.7 | 2.3 | 3.1 |
| Fair clues | 4 | 3.3 | 2.9 | 3.1 |
| Endings that cost something | 4 | 2.0 | 2.0 | 2.2 |
| A shape of its own | 4 | 3.0 | 2.5 | 2.9 |
| Truths spread over the world | 4 | 4.0 | 3.2 | 4.0 |

- The deciding fault is the deduction. A reader who has one smallest set of clues seldom gets the whole answer from it.
- **The scores for endings are void.** The trial script never showed the judge what an ending changes. Shown it, another
  judge gave the endings of Sonnet's questions 3.7 and those of our own 3.9. The judge's other complaint stands: somebody
  says the answer outright, so nothing is left to work out.
- Our own five questions were read and judged afterwards. The cold read tells good from bad, the judge's target of 4
  doesn't: our own miss it too. See [written-layers.md](written-layers.md), section 4.
- A stronger writer helps and isn't enough. The files are `docs/measurements/rpg-layers-*.md`, and each written
  question can be read there as a player would meet it.

**Growth, and a second shipped quest (step 4, `rules/arc/growth.py`):**

- A quest with layers is asked once, at its bottom, whether it grows into a thread. An author's quest may, the same as a
  story from the hero's talk. A quest finished short of its bottom isn't asked.
- The Market Road's *The Missing Guards* has two layers. It is marked `open`, and its writer may use Bran's secret, since
  its last loose end is about him.
- **An author's check that the plan didn't have:** an open quest whose last loose end is about somebody with a secret is
  refused unless `may_use` names them. Otherwise the writer would be asked to explain something it isn't told, and would
  have to be refused every time.
- Aurelia's *A Page Cut from the Registry* keeps its steps.

**A thing somebody holds (`rules/quest/spots.py`, `layers.py`):**

- A proof in the hero's pack doesn't depend on the spot it came from. The spot can burn down and the thing still counts.
- What the law holds as evidence isn't gone, since it can be got back. A question that needs it stays open, and an ending
  that needs it reads as *not now* and not as shut. Whoever minds can't take it from the chest.
- What the hero lent a friend to wear or carry isn't gone either: the friend gives it back when asked, or on leaving.
  It counts as the law's evidence does, *not now* until the hero has it.
- An ending that needs somebody's trust can't be taken once they are dead or gone, unless they had given that much.
- One person tells a clue on one set of terms. Two are refused, in a world's quest and in a written one.
- A thing given back goes into the spot it was taken from, or onto the ground there if the spot is gone.
- A search of the area for a hidden place says *Nothing stands out* too, where the place has spots.

**A deep quest's scenes are read before they are shown (`narration/odd_check.py`, section 6, Q-848).** Sharper prompts
brought the made-up oddities down and not to none, so the check for deep quests' scenes was built.

- It runs while one of the quest's questions is on, wherever the hero is, on the turn that closes the last of them, and
  wherever things are looked for once the hero has a clue. No other scene is read.
- A second, small call reads the scene beside what its writer was given. It isn't told what the hero hasn't found, so it
  can't give it away. It names what is odd and wasn't given.
- The scene is written once more, told what was odd. What is still odd is cut, sentence by sentence. The rules' own words
  are shown only when too little is left.
- The answer of somebody the hero talks to is read the same way, and so is the word another person adds to it. A cut
  never takes what the turn records as told: the plan's own line then tells it.
- When the reader can't be asked, or gives no list, the scene is shown as it was written.
- **What it costs:** one more call on each of those turns, and two more when something is odd. The words don't appear as
  they are written there, since a sentence that may go can't be shown first.
- **A little too long is no fault any more, in any world.** Before, a scene over its word budget was sent back, and one
  still over it was replaced by the rules' own words. In the first measured scenes that was the main reason a scene was
  written again or lost. Up to a quarter over the budget now passes. A longer one is written once more and then shown as
  it is. If that second writing fails, the first is shown.

**What was measured (`scripts/rpg_oddities_eval.py`, narrator Haiku at low effort, read by Sonnet, 2026-12-22).**

| Run | Model-told scenes read | Odd and not on the record | Leaks | Juno may ship |
|---|---|---|---|---|
| Full run, first ([kept](../../measurements/rpg-oddities-haiku-2026-12-22-first.md)) | 160 of 603 | 3 | 1 charged, wrongly | no |
| Full run, second ([kept](../../measurements/rpg-oddities-haiku-2026-12-22.md)) | 160 of 160 | 0 | 0 | **yes** |

- The first run's count was wrong. It took who told a scene from the reply to the player, which leaves that out once a
  campaign has grown, so 443 scenes were never read. It now reads the response the game stored.
- Its three odd things were one kind: Imre said they didn't know, then made up where they were or what their books say.
  The prompt for people now says to tell nothing of it, and the check looks for it. How a scene is judged wasn't
  loosened. The charged leak was a loose end the same turn had just put in the player's log, which the reader now sees.
- In the second run 95 scenes came after the third question was asked (30 were needed). They come from six campaigns, all
  of Juno's quest. None in 160 still allows a true rate of up to about 1 in 43.
- The check had 68 of the 160 scenes written again. The median time it added was 3.7 s.

**Ordinary play, and whether every turn is to be checked: no.** In 200 scenes of the three worlds 2 had an odd thing not
on the record, both told by a person, and none leaked ([kept](../../measurements/rpg-oddities-ordinary-haiku-2026-12-22.md)).
More than 1 in 50 would have called for the check on every turn.

- The reader charged 8. Six were lines the rules put after the scene (*Word comes: The failing ward grows worse.*), which
  the reader hadn't been given. The response the game stored shows the model wrote none of the six, so they were taken
  out. The count as it was first read is
  [kept too](../../measurements/rpg-oddities-ordinary-haiku-2026-12-22-as-read.json). The script now gives the reader
  such lines; the run wasn't made again.
- 67 of the 200 were on Vesper-9 with Juno's quest on, where the check already runs. Of the other 133, 2 had one: 1 in 67.
- It is a small sample. The true rate could be as high as 1 in 28.

**What must not be said early (`withheld_lines`):** besides unfound clues, the lines checked against everything told
hold each part of the answer, each ending's name, what each ending or failed try would say, and a minder's first words.

**A guard in the brush.** *The Missing Guards* put a person, Wenna, in the Brushland. A place somebody lives in isn't
wild, so for a while no beast, stranger or bounty hunter was met there. She is marked `roams` now
([encounters.md](encounters.md)).

**Ordinary quests, when somebody they need dies (Q-838, `rules/quest/progress.py`):** the rule and its limits are in
[quests.md](quests.md), under *Somebody the quest needs dies*.

## Since the Vesper-9 playtest (2026-12-23)

Juno's quest was played through its three layers. What changed:

- A person asked about something that is plainly their own quest's matter offers that quest (`plan._its_matter`). They
  know what they asked for: the quest's `premise` is in what they are told of it.
- What a step tells is told by that step, and never put up for a price. A clue they keep back is put aside, not denied;
  a line that should have revealed something and didn't is asked for again with the reason. A clue the line left unsaid
  is not counted as told.
- A spot the hero explores is a spot searched. Asking a person who is there is talking to them, walked up to or not.
- The log and "what is left to do?" name the questions answered and the endings open, with what each still needs, also
  when the quest is finished and a deeper layer is not.
- A thing a step asks to be handed over, or that was paid for, changes hands when the words say so. "I check my journal"
  and a question about what a quest asks are answered from the log.
- Whoever's regard an ending moves keeps a memory of why.
- Quests are put aside, taken up and given up by title in plain words (`session/turn/intent_quests.py`). An ending that
  can't be taken back is asked once more, and "yes" answers it.

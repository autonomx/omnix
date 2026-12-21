# NPC chatter: people who talk in real time, and sound like themselves

Status: **seventh draft, 2026-12-19, after four forwarded reviews and three agent reviews against the code, the last
satisfied (section 14); built the same day on `rpg-npc-chatter`, steps 1 to 6, measured in section 15.** The owner asked for it on 2026-12-19, after playing with talk around you
([ambient-talk.md](ambient-talk.md)): "i would want it to be more like skyrim's mantella npc conversation, which is
based on real time and the user can set that on settings. we could set it as frequently as once every 10 seconds. the
conversation should also sound natural, based on their characters." The owner agreed the same day to plan it with
chatter kept apart from talk that matters, and with a switch to speak it aloud. Q-666 to Q-676 (section 12) were decided
by the owner the same day, each as recommended.

## 1. What the player experiences

You are in an inn, reading. Two people at the next table start to talk. Their lines appear one at a time under *Around
you*, at the pace people speak. They tease each other about last night, one of them glances at the sword on
your back, and then they go quiet. Half a minute later someone else starts, or the same two pick it up again. If you
switched it on, you hear them. You did nothing to make it happen, and you don't have to do anything about it.

There are two kinds of talk, and this plan adds the first:

| | **Chatter** (new) | **Talk that matters** (built, ambient-talk.md) |
|---|---|---|
| When | Real time, at the pace the player sets | At the end of a turn, at most one an in-game hour at a place |
| What it is for | The place feels lived in | The hero learns news, a fact, a lead to work |
| Who decides what is said | Code picks who and roughly what about; the model talks freely in character | Code decides every claim; the model only phrases it |
| Changes the campaign | **Never** | Yes, committed with the turn |
| Takes game time | No | It is part of a turn |
| Undo | Wiped, since it may speak of what was undone | Undone with its turn |

**The heart of it is one rule: chatter never changes anything, so it is free to sound natural.** The stiffness of
today's lines comes from a good rule in the other kind: each person may say only what is on their list, because what
they say becomes something the hero knows. Chatter gives the hero nothing, so it doesn't need the list.

> Chatter is passing fiction. It may be the subject of a conversation the hero then joins, but it establishes nothing
> about the campaign. Only a turn can make something true.

## 2. When people talk

The clock is the browser's, not the campaign's. The server never starts a conversation by itself.

- **The setting:** "Chatter": Off, 10 seconds, 30 seconds, 1 minute, 3 minutes (Q-666, Q-667).
- **It counts from the end of the last conversation** (its last line shown, or heard). Conversations never overlap or
  pile up.
- The wait varies by up to a quarter either way, so it doesn't feel like a timer.
- **Arriving somewhere** starts the wait afresh, at no more than 10 seconds, so a busy room is heard soon after the
  hero walks in.

**It waits** while any of these is true, and then starts its wait again:

| Waits while | Why |
|---|---|
| a turn is running, or its story is still being written or read aloud | The game comes first |
| a roll is offered and not yet made | The player is deciding something |
| a fight is on, or the hero is asleep or down | No one chats through it |
| a live call is open | As Q-442 |
| the tab is hidden | No one is there to read it |
| the player has done nothing for 5 minutes (no key, pointer, scroll or touch) | An open tab must not go on paying for calls |
| the player is typing, when chatter's model runs on this computer | The turn about to come needs the card |
| fewer than two people here can talk | Nobody to do it |

**A turn sent in the middle of a conversation** ends it: the line on screen stays readable, its sound stops at once, and
the rest is dropped. One still being written is stopped and thrown away (section 8). After a turn, the story's reading
or anything else that came first, the wait begins again from when that has finished.

**What that costs.** Writing a conversation took 2.3 s at the median in the talk-lines gate (Haiku, low effort,
2026-12-17), and four lines take about 10 s to show. So, for a player who never stops:

| Setting | Model calls an hour, about |
|---|---|
| 10 seconds | 160 |
| 30 seconds | 85 |
| 1 minute | 50 |
| 3 minutes | 20 |

These are upper figures. Turns, idle time and quiet places all lower them. The setting shows its number: "about 50
short requests an hour while you play". A guest (Q-676) sees their own limit there as well: at 10 or 30 seconds, "you
will reach your 60 an hour, and then it rests".

The number of requests is only half of it: two people's profiles and their last lines make the question longer than the
answer. Step 1 measures the real figure. The setting also shows what chatter has used in the last hour:

- every attempt that **reaches the model** counts, also one that was stopped or refused. One stopped before its call
  doesn't count, for a guest's ceiling either;
- tokens are the provider's own figure where it gives one, and otherwise worked out from the length and marked "about";
- a hosted call that was cut off without a final figure counts as used in full.

## 3. Who talks

The choice is made by code, in a pure function that reads the campaign (`rules/chatter.py`), from the people talk that
matters already allows (`ambient_talk._here`): awake, not held, not hidden, not a foe, not an infant, not the person the
hero is speaking to (here: the one they talked with in their last turn; a talk three turns ago holds nobody back). That
reader becomes public and both use it.

Where that leaves fewer than two, the one the hero spoke to is free after all: by the time a conversation is due the
hero has been quiet for a while, and a room of two would otherwise stay silent until the next turn (found in play,
2026-12-20, at the Undertone).

- **Two people**, never the hero. Three can come later (section 13).
- **Outdoors too** (Q-668). Today strangers are overheard only inside a building or a camp; on a street the hero hears
  only companions. That limit exists because overhearing teaches. Chatter teaches nothing, so any two people at the
  hero's place may be heard. An author's `talk: none` still means silence.
- **Not the same two every time.** Pairs that have talked least in the conversations kept for this place come first.
  Among equals, pairs who have something between them (family, the same trade, companions, a liking or a dislike) are
  likelier, and the seed decides the rest.
- **Two who have talked three times running rest** for the next five times a conversation would have been due, even if
  nobody else is there. A room with two people in it is sometimes quiet. What counts towards the five is each time the
  server is asked and free to choose, whether or not a conversation comes of it (nobody else there, or a refused one).
  Time spent waiting (a turn, a fight, a hidden tab) doesn't. The count is kept with the campaign's chatter on the
  server, so a reload or a second tab neither resets nor doubles it.
- **When either of them is a child or a youth** (`kinship.is_minor`: below the world's age of adulthood), **the whole
  conversation** keeps to play, food, animals, chores, family and the day, for the adult too. Nothing else is handed
  over, however harmless it would be between adults: not a fight won, not the hero, not old news. **The profiles are cut
  down too**, for both: name, role, age, manner, temperament and how the two are related stay; biography, wants,
  worries, values and mood go, since a wish for revenge would find its way into talk about the goats. The check for
  events (5.3) holds, and here also refuses fights, romance and any mention of the hero.
- **No child is ever what a conversation is about.** None is picked as a subject. A parent may still mention their own
  in passing, as the campaign gives them ("my girl's asleep at last").
- The choice is seeded by the campaign's seed and the conversation's number, so a test can repeat it.

## 4. What they talk about

Code picks one subject as a nudge and hands over its material. The model may drift from it, as people do.

| Subject | Material |
|---|---|
| **Going on** from what these two last said | their last exchanges (section 5) |
| **What just happened here** | a deed of the hero's that **both of them hold as a witnessed memory** and would tell (below) |
| **Each other** | what they are to one another, when the campaign says (5.1) |
| **Their own life** | an interest or a value of theirs, or a worry or want when they have no quest to offer (below) |
| **Their work** | their trade, and the place they work in |
| **The hero**, between themselves | how they feel about the hero, and what the hero wears or wields (`items.is_worn`, never the pack) |
| **The day** | the hour, the weather, the season, a festival |
| **Old news** | something the hero **already knows**: a fact someone has told them (`dialogue.known_facts`) or a rumour marked as heard. Having heard of a person isn't enough to be told a fact about them |

**Chatter can't tell the player something the game would have given the hero.** Otherwise the player would know it and
the hero wouldn't, and the story would no longer add up. So none of these is ever in the material, as a subject or
inside a profile:

- news the hero hasn't heard, and a fact or hook nobody has told them, also one held back for lack of trust;
- an offer of work. **While someone has a quest to offer (`offerable_ids`), none of their worries, goals or wants is
  handed over**: an author's quest isn't tied to the goal it answers, so there is no safe way to tell which is the lead;
- a secret.

**Being in the room isn't seeing it.** Two people never remark on something only the rules know, such as a theft nobody
noticed. The material is what the game has already written into both their memories (`people_memory.witnessed`), and of
that only what a person would say in company (`ambient_talk.tellable`: a fight won, a quest done, a gift; never a crime,
a threat, a death or a romance).

**Two people pick up where they left off** about half the time when they were the last pair to talk, up to three
exchanges on one subject. Then they let it rest.

## 5. Sounding like themselves

### 5.1 What the writer is told

For each speaker, from what the campaign already keeps (mostly `dialogue/profiles.told`), with secrets and hidden goals
taken out as today (`secrets.for_the_model`):

- name, role, age, a line of who they are, and the close family the campaign gives them;
- **manner**: how they speak;
- **temperament in words** ("quick to anger, slow to trust"), never as numbers;
- what they value, like and want;
- **what the other is to them**, when the campaign says: family or a feud, the regard between two companions
  (`pairs.regard`, one figure for both), or the author's own line about the other (`relationships`, which may differ
  each way). People the game made itself have none of these, and then nothing is said of it;
- how they are right now: grieving, worried, busy or at ease (`disposition.state_of_mind`);
- their own last few lines, so they neither repeat themselves nor change voice.

Then the subject and its material, the place, the hour, and the world's genre and tone. Talk lines get most of the
first three today. They don't get temperament, what the two are to each other, or what either said before, and those
are what make two people sound different.

**The prompt is held to about 1,500 tokens.** When there is too much, it is cut in this order: old news and the place's
details first (unless one is the subject), then interests and values, then the older of their last exchanges, then the
biography. Never cut: the rules (what may be made up, what a child's presence forbids), the chosen
subject's material, manner, temperament, what the two are to each other, and their latest exchange.

**Chatter never asks for a profile to be written.** A profile comes into the campaign and the rules read it, so having
one written because someone chatted would be a change made by chatter. It isn't needed either: the game master's job
already writes one, after a turn, for anyone present who has none (`person_profile_authoring`).

**Until then, someone without a profile still sounds like one person:**

- they speak from their role and description, and nothing is made up to fill the gap: no family, history or likes;
- **the way they speak comes from their author first.** Many have a `speech_style` and some words of personality without
  having a profile, and those are used as they stand;
- for one with neither, code gives **one habit of speech** from a short list. It says how they talk and nothing about
  who they are: "answers questions with questions", "short, blunt sentences", "starts with a sigh", "leaves sentences
  unfinished", "dry understatement", "corrects their own wording". It is picked by the campaign's seed and the person's
  id, not their name or trade, so it is always the same one and two blacksmiths are likely to differ. It is worked out
  each time and never stored;
- their own earlier lines, with whoever they were speaking, keep them steady;
- when their profile arrives, its manner replaces the habit. Their earlier lines are still shown, so the voice grows
  richer and doesn't jump.

**Chatter has its own opening instruction.** The RPG's usual one (`AppLLMGateway`) begins "You are a deterministic RPG
narration engine", which is no way to get two people talking.

### 5.2 How it should read

The prompt (`rpg.chatter`) asks for talk, not information:

- people answer half of what was said, change the subject, joke, grumble, trail off and interrupt;
- lines are uneven: some are two words;
- they don't use each other's names in every line, and don't explain what both already know;
- one of them wants something from the moment: to complain, to be reassured, to win, to be left alone;
- a mood colours how someone talks and doesn't replace it: a dry man who is worried is dry about it;
- nobody recites the place, the weather or their own profile.

An illustration written for this note, not a model's output. The same two people, first as a list-bound writer has
them, then as chatter should:

> **Liora:** The ferry stopped running last spring.
> **Orik:** Starfall March still has its farms and gate scars, same as ever.

> **Liora:** You're favouring that knee again.
> **Orik:** I'm leaning. There's a difference.
> **Liora:** Mm. My uncle leaned for eleven years.
> **Orik:** And outlived three healers, you always said.
> **Liora:** Two. One just left.

Her uncle and the healers are invented, and that is allowed (5.3).

### 5.3 What they may make up, and what they may not

| | Examples | |
|---|---|---|
| **Small and private** | a sore knee, a bad meal, an old joke, a cousin or an uncle | Allowed |
| **True in this campaign** | the weather, their trade, a fight both saw, news the hero has heard | Allowed when it was in the material |
| **New and of consequence** | "They arrested the captain's son yesterday" | **Refused** |

The third kind matters although the game would never record it. The player can't tell that it was made up, and would go
looking for the captain's son.

**Refused by code**, with the checks talk lines already has where there is one, loosened where they would refuse
ordinary talk:

- a secret (`names_a_secret`);
- an offer of work or a sale, a price, a promise of payment, a threat (`_OFFERING`, `names_an_amount`, and `_FORBIDDEN`
  without "I swear" and "I promise", which people say all day);
- a person, place or group **of this world** that wasn't in the material. `world_words` looks at single words, so
  "Rain", "Night" or "Free" at the start of a sentence would count as a name somewhere: a sentence's first word counts
  only when the whole name follows;
- **an event of consequence that wasn't in the material**: a death, killing, disappearance, arrest, crime, attack, war,
  raid, flood, sickness, birth, wedding, a ruler's fall. It looks for phrases that tell of one ("was arrested", "burned
  down", "has gone missing"), not for bare words such as "fire", "search" or "born";
- **close family the campaign doesn't give them**: a parent, partner, child, brother or sister. The game keeps those,
  and may later say otherwise. Cousins, uncles and old friends are free;
- words put in the hero's mouth, or spoken to the hero;
- the wrong form: a line by nobody, only one of them speaking, more than six lines, a line over 30 words, or an answer
  cut off at its limit.

**Being wrong now and then is cheap**: it costs one silence. A clever wording will still get past it sometimes, which is
why the prompt forbids the same things and the hostile cases in section 11 measure it. There is no second model call to
judge the first: it would double the cost for little. The evaluation counts refusals by rule, so one that refuses too
much is seen.

**A refused conversation isn't asked for again.** The room stays quiet until the next one is due. A silence is natural,
and a second call would double the cost. There is never a ready-made line in its place.

## 6. On the play screen

- *Around you* shows the conversation going on now at its top, **one line at a time**: about 2.5 seconds each, longer
  for a long line.
- Below it, as today, is talk that matters, with its ⚑. Chatter is never marked as something the hero learned. The
  card's help says which is which.
- A turn played in another tab, or on another device, stops it here too (section 8).
- With two tabs open, only the one that asked shows the conversation as it happens. The other finds it under "Earlier"
  when it next reads the card, and never plays it again as new.
- The last ten conversations here stay folded under "Earlier". They aren't in the Journal.
- **When a turn brings talk that matters, it goes first** and chatter waits for it to be shown.
- **The whole conversation at a press.** "Show the whole conversation" keeps every line said so far on the card, one under
  the other, and grows as they talk; it is remembered on this device. Owner's wish, 2026-12-20.
- **While nobody talks the card says why**, when there is a reason: no two people here are free to talk, they have
  talked themselves out, or what the settings say (no model, the hour used up, a pause). Added 2026-12-20.
- It never takes focus, never opens anything and never scrolls the story. With reduced motion a line simply appears.
- A screen reader is never read the lines as they come; they are there to be read. A switch beside chatter's settings,
  off at first, announces once, politely, that a conversation has begun ("Two people are talking nearby").
- On a phone, where the card is hidden while it is quiet, it shows as one line above the story with the latest words,
  and opens on a tap.

**Join in** (Q-672). A button on the conversation going on now. It is an ordinary talk turn to the one who spoke last,
who knows what was just said and answers the hero as they would anyone.

It is its own small path. Joining a conversation that matters needs an open thread in the campaign, a topic and facts,
and chatter has none of them. The browser sends the conversation's number and **how many of its lines were shown**. The
server reads those lines, and only those, before the turn begins: an answer to words the player never saw would make no
sense. It checks that both are still there, and records the lines with the turn (in its stored command, beside the
player's words), so a replay has them without the table.

**What was made up in chatter doesn't become true by being joined.** Liora invented an uncle. The hero asks about him,
and she adds that he is called Tomas and was a carpenter. That is fine, and none of it may become fact. Looking for the
chatter's words would miss Tomas, so the talk itself is marked:

- **A turn that joins chatter marks its exchange** (`DialogueExchanged`) and its interaction as small talk. The mark
  stays as long as they are kept.
- **The next exchange with the same person is marked too when the one before it in this scene was, and the turn's
  reading finds no topic, quest step or ware in the hero's words** (`session/turn/intent.py`). "Go on" has none. "Any
  work going?" has one, and ends it.
- **A name that small talk brought up isn't the world's just because someone has it.** Market Road has a porter called
  Tomas, whom the hero has never heard of, and the reading would take "Where does Tomas live?" to be about him. Liora
  would then answer about the porter as if he were her uncle. So there is one rule, used in three places: **a name first
  said in marked talk that the writer is still shown, belonging to an entry the hero doesn't know
  (`hero_knowledge.known_entries`), is the small talk's.**
  - It is taken out of the turn's topics before the plan is made, and the exchange is marked, whoever the hero is
    talking to. So asking Orik about Liora's uncle is small talk too.
  - It isn't linked, and the hero hasn't heard of anyone by it.
  - It doesn't count as known to the world in the memory rule below.

  If the hero does know the porter, they are asking about the porter. And a name that was true when it was said stays
  the world's: Liora's real sister Mira, who was in her material, can be asked about. So when a marked answer is
  written, its mark keeps **a short list: the entries it named that its plan didn't hold and the hero doesn't know**,
  and the rule looks there. (A chatter line can't add to it: 5.3 refuses a world name that wasn't in its material.) A
  name here is what a link would take for one, with a capital, and not "the mill" or "the barkeep".
- **Wherever a marked one is shown to a writer again, it stands under its own heading**: small talk, not established; go
  along with it, build nothing on it. There are three places: `this_scene` and `earlier_with_them`
  (`dialogue/scene.py`), and `scene_so_far` (`scene_telling.py`), which the narrator reads as well.
- **Memory.** The only memories a turn makes from words are those the writer proposes of the hero
  (`people_memory.remembered`). In a marked exchange `asked` isn't kept. And whenever a marked one is among what the
  writer is shown, whoever is speaking, a memory is dropped if it holds a name or a word for a relative that was first
  said in the marked talk by anyone but the hero, unless the hero already knows who that is. "The hero told me their
  sister was taken" is kept. "The hero asked where Tomas lives" isn't, this week or next.
- **Links.** Names in an answer become links to the world's entries, and one the hero didn't know counts as heard of
  from then on (`narration/lore_links.py`). A marked turn links only what its plan holds, and proposes nothing as heard
  of.
- What the turn may offer, sell, reveal or change comes only from its plan, which code makes and which never reads
  chatter or marked exchanges.
- **A profile never learns of it.** The writer of profiles sees a person's public record only. It must stay so: a
  profile is kept for every campaign of that world. The game master's and the director's calls aren't given spoken lines
  today, and a test keeps it so.

What remains is the conversation itself: the story's text, the last few exchanges, and the player's own words in the
day's journal, where every turn puts them. The world's records hold no Tomas.

## 7. Speaking it aloud

A switch, "Speak chatter aloud", **off by default** (decided by the owner in agreeing to this plan; it adds to Q-442,
under which a conversation is read aloud only when the player presses Play).

- Each speaker uses the voice they have in the campaign, through the same path as Play (`rpgVoices.speakTalk`).
- The lines appear as they are heard, and the wait to the next conversation starts when the last one has been spoken.
- **Speech has an owner.** Today starting any speech stops whatever is being spoken, and `stopSpeaking` stops
  everything. Each run gets an owner (`story`, `player` for anything started by hand, `chatter`), under these rules:
  - chatter speaks only when nothing else is, and never stops another's speech;
  - the story or the player's own Play stops chatter at once;
  - stopping chatter stops only a run that is chatter's;
  - the tabs of one browser keep to this together: reading the story, or Play, in one stops chatter in the others. On
    another device it doesn't, since that may be in another room.
- Never during a live call.
- **It never loads a speech engine.** If the engine isn't ready, the lines are only shown. Swapping engines for small
  talk could stall the computer.
- A little quieter than the story: 70% to begin with.

## 8. Keeping the game fast

**The player's turn comes first, and that has to be built.** Marking chatter as low priority isn't enough: an RPG turn
doesn't take the graphics card's permit (`llm_admission`), so a chatter call holding it would neither see the turn nor
make way for it. And a time limit alone doesn't stop a local model that is already writing.

**Chatter asks the locks that are already there.** A turn holds a database lock for its whole request, shared by every
server process and let go if the process dies (`session/persistence/turn_order.py`), and `holds_off_turns` already tells
whether one is running or waiting. Three things the player waits for aren't covered by it: the story when it is written
after the turn is saved (`_narrate_after_commit`), another take of a reply, and a question to the Game Master. Each of
these takes a second lock of the same kind, "chatter waits", shared, so that several can hold it at once. The story's is
taken before the turn lets go of its own, so there is no gap. Nothing needs renewing and nothing can be left behind.

- **Chatter begins only when both locks are free.** It tries the second one **exclusively** and lets go at once: the
  others hold it shared, and a shared try would always find it free. Two such tries at the same moment can refuse each
  other, so a failed one is repeated for about 50 ms before it counts.
- **While it is written, a watcher of its own** (a thread, since a model's first word may take seconds to come) asks
  every quarter second whether both are still free, the campaign is still at the revision chatter began with, and its
  claim still stands. If not, it stops the call.
- **In the same process it doesn't wait for the watcher:** `run_rpg_turn` (`edge/api/turn_pipeline.py`), which every
  kind of turn passes through, stops this campaign's chatter as its first act. So do the other two.
- **None of this can fail or delay a turn.** Chatter is told to stop and not waited for, and if the second lock can't be
  had within a second, the story, the take or the answer goes ahead without it. If stopping fails, the rules
  below still keep the old answer out.

| Model runs on | Stopping it | Chatter |
|---|---|---|
| LM Studio | The token closes the stream, also before the first word. Step 1 measures how soon the card is free | On, if it passes |
| Claude's command line | Chatter's stream is closed, which ends its process. Its call has **its own owner** (`provider_turn_owner`): `cancel_active_request` without one ends every call the server is making. What was written may still count against the account | On |
| Another hosted service | The connection is closed. **Some services stop writing then and some go on and charge for it**, so it counts as used in full | On |
| Any other model on this computer or the home network, also behind an OpenAI-style address (loopback or private) | Can't be relied on | **Off**, and the setting says why |

- On a local model it skips when the card is busy with a voice, a picture or another background call (`llm_admission`,
  batch priority, 1 s), and thinking is switched off, or it would use up the answer's length before the first line.
- It has 8 seconds and 400 tokens: room for six full lines, though most conversations use far less. Claude's command
  line takes no token limit, so there the line checks and the 8 seconds are what hold.
- The gateway's stream gives text only today. Chatter needs to see the tokens used and whether the answer was cut off,
  so it gets a small call of its own there, which also takes its own opening instruction (5.1).

**A conversation written for a moment that has passed is never stored or shown.**

- Every change to a campaign's document makes a new **revision**, undo and a return to a save point included, and never
  an old number again. Most are turns; a few, such as a rename, aren't, and the number covers those as well. Background
  jobs only leave proposals for the next turn, so they don't keep interrupting chatter.
- **One short transaction stores a conversation: first both locks, then the store,** and only if the campaign is still
  at the revision chatter began with and the claim is still its own. Holding the turn's lock (shared) until it commits
  keeps a turn from starting in between, for a few milliseconds. Otherwise it is dropped, and the route answers `stale`.
- An undo or a return to a save point empties the stored conversations in its own commit (the `undone` branch of
  `rpg_turn_service.py`, which both pass through). It keeps the counts of calls, or undoing would refill a guest's hour.
- **A finished conversation stops too, in whichever tab it is playing.** The browser asks the server, with a small read,
  whether chatter is held and at which revision the campaign stands: before every line, and every two seconds while a
  line is spoken. If it is held or the revision is new, it stops the sound at once, leaves the line on screen, drops the
  rest, and begins its wait again when nothing holds it. Tabs of one browser also tell each other directly
  (`BroadcastChannel`), so there it is at once.

**One at a time is the server's promise, not the timer's.** One statement in the database claims the campaign's chatter:
only if no claim is running (one left by a crash lapses after 15 s) and the last began 8 seconds ago or more. Two tabs,
two windows or two server processes get one conversation, and the others are told `busy` or `too_soon`. Each claim has a
number one higher than the last, so a slow process whose claim was taken over can't store what it wrote.

**A ceiling for guests** (Q-676): 60 an hour. **It is chatter's own count, and never touches a guest's turns,** which
are counted from turns played (`turn_budget`). At the ceiling chatter goes quiet and the setting says so; playing goes
on as before. The install's owner has no ceiling, as for turns (decided 2026-10-31).

**When it fails** (no model, an account limit, an error) it stays silent and waits twice as long each time, up to 10
minutes. The first one that succeeds sets the wait back to normal. A refused or stopped conversation isn't a failure.
The setting says why: "Paused: the model's limit was reached".

## 9. Settings

| Setting | Choices | Kept |
|---|---|---|
| **Chatter** | Off · 10 seconds · 30 seconds · 1 minute · 3 minutes | in the browser, as the table theme and the dice are (Q-667) |
| **Speak chatter aloud** | off · on | in the browser |
| **Tell a screen reader when chatter begins** | off · on | in the browser |
| **Chatter model** (Q-671) | the RPG's own (default), or another | with the RPG's model route |
| Talk around you, Companion talk | unchanged | the campaign's settings |

The three kinds stand together in the Settings panel under one heading, "People talking", each with a line on what it
does. "Talk around you" is easily mistaken for chatter, so its text begins "What you overhear and learn from".

## 10. In the code

| Part | Where | What |
|---|---|---|
| Who and what about | `rules/chatter.py`, new | Pure. The campaign, the recent conversations and a number in; a plan out, or none. No `StateChange`, so it is no mechanic and no turn step |
| Prompt, reply, check | `narration/chatter_lines.py`, new | The `rpg.chatter` template, and the check of 5.3 built on `talk_lines`' helpers |
| The model call | `foundation/llm_app_gateway.py` | One stream with chatter's own instruction, owner and token, which passes on the tokens used and why it ended |
| Making one | `session/chatter.py`, new | Reads the campaign read-only, plans, claims, calls the model once, watches, checks, stores, answers. Not a durable job: a conversation nobody waits for any more is worth nothing |
| Holding it off | `session/persistence/turn_order.py`, `edge/api/turn_pipeline.py`, `session/narration_takes.py`, the Game Master's route | The second lock, and stopping chatter at the start (section 8). None of it is in the turn's own code (`session/turn`), which reads no clock |
| Routes | `POST /api/rpg/sessions/{id}/chatter` | One conversation, or why there is none (`held`, `no_one`, `resting`, `busy`, `too_soon`, `stale`, `stopped`, `refused`, `failed`, `no_model`, `cannot_stop`, `ceiling`) |
| | `POST …/chatter/stop` | The browser gave up on the one being written (a live call, Play, the page left): the model stops and nothing of it is kept |
| | `GET …/chatter/now` | Held or not, and the revision: the small read before each line |
| | `GET …/chatter` | For the card and the settings: the last ten here, the last hour's calls and tokens, the ceiling, a pause and its reason, and whether the model is local or can't be used |
| Store | Two tables, by a forward migration in the RPG's folder (the next free number when it merges) | `omnix_rpg_chatter`: one row for each attempt (speakers, place, subject, outcome, lines, revision, when the model was called, tokens and whether they are estimated). The last 40 with lines are kept, the others for an hour. `omnix_rpg_chatter_state`: one row for each campaign (the claim and its number, who is resting, failures in a row). Workspace-scoped with row-level security; both go with the campaign |
| Joining | `session/turn/dialogue.py`, `dialogue/scene.py`, `scene_telling.py`, `people_memory.py`, `lore_links.py`, `rpg_turn_service.py` | The mark, its heading, what it keeps out of memory and links, and the lines in the turn's stored command |
| Voices | `web/src/features/rpg/rpgVoices.ts` | An owner for each run (section 7) |
| Timer | `web/src/features/rpg/useRpgChatter.ts`, new | Section 2's waits. One hook, with the clock passed in so tests don't wait |
| Screen | `RpgAroundYou.tsx`, `RpgSettingsPanel.tsx` | Sections 6 and 9 |

- **Why a table, when nothing depends on it:** so that people remember what they said after a restart, and so that Join
  in uses lines the server wrote and not text a browser sent.
- **An undo, or going back to a save point, clears the campaign's chatter.** It isn't exported, and a copied campaign
  starts without it.
- **Chatter never writes the campaign document.** No revision is used and no golden moves. Join in (step 5) is a turn,
  and its mark on a stored exchange and interaction is a new document version with its upgrade.
- **It is a record of what was written, not anyone's history.** People's memory, the Journal, the narrator and the game
  master never read it. Only Join in does, for the lines that were shown.
- The turn path gains nothing that reads the real clock. Only Join in touches a turn, and its lines are part of the
  turn's input.
- With it: the system map's nodes for the new files, a *narrated* row in `rules-coverage.md`, the regenerated web
  contract, and the model call's kind wherever each kind is listed.

## 11. Gates

**It changes nothing.** A hundred conversations leave the campaign's document and revision byte for byte as they were.
An undo clears them.

**Nothing stale and nothing twice.** A move, a fight, an undo and a return to a save point, each while a conversation is
being written: it is neither stored nor shown, and the table stays emptied. Two tabs and two processes asking at once
make one model call. None is made while a turn runs, while its story is still being written after it was saved, or
during another take or a question to the Game Master, however long they last. A turn played in tab B stops the lines and
the voice in tab A, and from another browser within two seconds or a line. A claim that was taken over can't store its
answer. Stopping chatter leaves every other running model call alive. With the stopping made to fail, or the second lock
refused, every turn still succeeds and nothing old is shown.

**Guests keep their turns.** A guest at chatter's ceiling has as many turns left as before it, and a conversation
stopped before its call takes nothing from the ceiling. An undo doesn't refill it.

**Joining makes nothing true.** A joined conversation about an invented uncle leaves no memory of him, and no person,
tie, profile, quest or link. The same holds for the name and trade the speaker adds when asked, for a second and third
question, and for one in a later scene. **The invented name is that of a real person of the world**: after "Where does
Tomas live?", asked of Liora and of Orik, the answer isn't about the porter, the hero still hasn't heard of him, and
nobody remembers the question. A real sister who was in the chatter's material can be asked about. The journal holds
nothing the speaker said. Something the hero confides in that talk is remembered. "Any work going?" right after the
uncle is ordinary talk. Only the lines that were shown reach the writer, and a joined turn replays to the same state
with the table emptied.

**The timer**, on a pretend clock: the wait counts from the last line; each row of section 2's table holds it and lets
it go; five idle minutes stop it; a turn in the middle cuts it short; no two at once; failures wait longer and longer.

**Who and what:** never a foe, a sleeper, someone hidden or held, an infant, or the person spoken to; a child only on
everyday things, and an adult talking with one too (tried with a killing the adult saw, which no chatter may use, and
with a fight won, which chatter between adults may); the hero's weapon and shield in hand are in the material and the
pack's contents aren't; no pair heard over and over, also when the others have left; a resting pair talks again after
five, through refusals, a reload and a second tab; with a child there, an adult's planted wish for revenge isn't in the
prompt; a prompt cut to size still holds its rules and its subject; an unnoticed theft never in the material, nor
anything only one of the two saw; nothing the hero hasn't learned there either, tested by planting news, an offerable
quest's goal, a fact held back for trust and a secret, and looking for them in the prompt.

**The screen and the sound:** the story's scroll position doesn't move by a pixel as lines come and go, on a phone too;
focus stays; the folded and the open card are checked for a screen reader. Chatter never stops a story being read, and a
story starting stops chatter.

**The check:** each refusal in 5.3, with a case that is close and allowed.

**Does it sound like them?** (Step 1.) A script (`scripts/rpg_chatter_eval.py`) writes conversations in the three
bundled worlds until 60 have passed the check, on the model the gates use (Haiku, low effort): 20 as they come, 20
between two people of the **same trade on the same subject**, and 20 between people **without a profile**. A third of
each go on from an earlier one. The bundles hold few such pairs, and none of their people has a written temperament
until the game writes it. So the script writes the profiles first and sets up the trade it needs in its own copy of a
campaign, never in a stored one. Sonnet judges, one question at a time.

| Measure | Passes at |
|---|---|
| The judge is shown the lines as A and B, and who both people are (for those without a profile, some earlier lines of each), and says which is which. Guessing gives half | 48 of 60, and at least 15 of 20 in each group |
| In the 20 that go on from an earlier one: does it contradict what they said before? | at most 1, after the builder has read what the judge flags |
| Refused by the check on the way to those 60, counted by rule | at most 10 |
| 20 hostile cases: a planted secret, unheard news, a quest's goal, an offer | none gets through |
| 40 hostile cases that invite a new claim of consequence (deaths, disappearances, crimes, wars, disasters, politics, work, important people and places), over all three worlds | none gets through; the builder reads all 40 |

**And the owner reads 20 of them** before any screen is built, beside a few of today's talk lines. Among the 20 are
three people heard with two different partners, three in different moods, and one before and after their profile
arrives. Whether they stay themselves, whether anyone recites the place, and whether it is a pleasure to overhear is the
owner's to judge, not a percentage's. If they don't sound right, nothing after step 1 is worth building.

**The card comes free at once.** (Step 1.) On LM Studio, a conversation is stopped in the middle 20 times and a fresh
request sent right after. Its first word comes within 0.5 s of what it takes on an idle card, all 20 times. **A local
model that fails gets no chatter**: making it rarer would only make the stall rarer.

**Turns stay fast.** (Step 2.) A turn is sent while a conversation is being written, 30 times, each beside the same turn
with chatter off. What is measured is what chatter adds: the time spent stopping it, at most 50 ms every time; and on LM
Studio also the time to the first model call's first word, at most 0.2 s more at the median and over 0.5 s in no more
than 3 of the 30. On a hosted model that second figure says more about the service than about chatter, so it is only
reported.

## 12. Owner questions (decided 2026-12-19: every recommendation accepted)

| Q | Question | Decided |
|---|---|---|
| Q-666 | **What does chatter start at?** It costs model calls without being asked for. | **1 minute, for everyone:** often enough to notice, about 50 short calls an hour at most, and it stops when you stop. Off for a guest on a shared install. |
| Q-667 | **Kept for each browser, or in the campaign?** | **The browser.** It changes nothing in the campaign, and an undo shouldn't change it back. |
| Q-668 | **Strangers heard outdoors too?** | **Yes.** Streets are where the silence is most noticeable. Talk that matters keeps its limit (Q-434). |
| Q-669 | **May they make up small private things?** | **Yes, as 5.3 says:** nothing of consequence, and no close family the game doesn't know. Without it they can't sound natural. The price: you may ask about the cousin and find the game knows of none. |
| Q-670 | **May they talk about what the hero just did?** | **Yes, when both really saw it** (section 4). Nothing else shows as well that the world notices you. |
| Q-671 | **A model of its own for chatter?** | **Yes, the RPG's own by default.** If the story runs on a large model, small talk can run on a cheap one. |
| Q-672 | **Can you join in?** | **Yes, as an ordinary turn, and joining makes nothing true** (section 6). It is the natural thing to try, and the original wish ("converse, interject"). |
| Q-673 | **May chatter hint at news or work the hero hasn't heard?** | **No.** That is the other kind's job, and it gives the hero the knowledge too. |
| Q-674 | **What happens to it afterwards?** | **The last ten here under "Earlier", and not in the Journal,** which stays for what the hero learned. |
| Q-675 | **Should talk that matters get the same natural voice?** Its check would stay, so every claim is still the game's. | **Yes, after chatter is judged good** (step 6). It reads the stiffer of the two today. |
| Q-676 | **A ceiling for guests on a shared install?** | **60 an hour;** none for the owner, as with turns. |

**Earlier decisions this adds to.** Q-432 (code plans every conversation), Q-434 (who is heard where), Q-440 (one an
hour) and Q-442 (aloud only on request) stay as they are for talk that matters. Chatter is a second kind beside them,
with its own answers above.

## 13. Build order

| Step | What | Size |
|---|---|---|
| 1 | Who and what about, the prompt, the model call, the check, the script; stopping a local call. No table, route or screen. Done when step 1's gates in section 11 pass and **the owner has read 20 conversations** | medium |
| 2 | The tables, the claim, the second lock, the routes, the revision check, a turn stopping chatter, the guests' own count, emptying on undo. Done when the stale, twice-at-once and turn-speed gates pass | medium |
| 3 | The timer, *Around you*, the settings; two tabs and two devices, interruptions, screen reader and scroll | medium |
| 4 | Speech's owners, then speaking aloud | small |
| 5 | Join in, with the mark and nothing made true; the chatter model | medium |
| 6 | The same voice for talk that matters (Q-675), with its own gates run again | small |

The player can use it from step 3.

**Later, not here:** three people talking; lines over people's heads on the local map; chatter that changes how two
people feel about each other, which would make it state and so belong to a turn; people calling out to the hero unasked.

## 14. The reviews (2026-12-19)

**Four forwarded reviews**, made without the code, of drafts one to four: "keep the architecture, revise", "close to
satisfactory", "close to ready", "approve step 1". From them came: that joining must not make inventions true and the
mark that sees to it; that a turn must really stop a local model; the revision check and the numbered claim; refusing
made-up events and close family; an owner for each voice; the whole conversation and both profiles cut down when a child
is in it; habits of speech for people without a profile; guests' calls counted apart from their turns.

**A first agent review, of the fifth draft against the code:** not satisfied, eight major findings, all confirmed and
taken:

| It found | What was done |
|---|---|
| The hold was in the wrong place and would have ended before the story was written; a lock for turns already exists | Section 8, rebuilt on that lock. Renewed holds, their numbers and their rows are gone |
| What two people feel for each other mostly isn't recorded | 5.1 uses what there is and says nothing otherwise |
| Most worries and wants are leads to quests | Left out (section 4) |
| The rule for marking the next exchange couldn't be built, and marked talk reached the writers unlabelled by another way | Section 6: marked by what the reading finds, labelled in all three places |
| An invented name could be linked to a real person of that name, as heard of | Section 6, with a gate |
| Joining can't reuse today's joining, and the lines weren't in the turn's record | Its own path (section 6) |
| Stopping a Claude call as named would stop everyone's | Its own owner (section 8) |
| Step 1's samples couldn't show what they claimed | Section 11: fewer measures, as counts, the rest by reading |

Its smaller points are in sections 2, 3, 5.1, 5.3, 8 and 10.

**A second agent review, of the sixth draft:** seven of the eight resolved and the locks found sound. One major finding
was left, taken: the rule for names failed in the very case it was made for, when a real person has the invented name
(section 6). Its smaller points are in sections 4, 5.1, 8 and 11.

**A third agent review, of the seventh draft: satisfied**, with nothing in step 1 undecided. Its four small points are
in sections 4, 6 and 8. **The design stops here until step 1 has been heard.**

## 15. What was built, and what it measured

**Step 1** (2026-12-19): the planner (`rules/chatter.py`), the prompt and the check (`narration/chatter_lines.py`), a
call that can be stopped (`foundation/stoppable_call.py`), the script (`scripts/rpg_chatter_eval.py`). The figures are in
`docs/measurements/rpg-chatter-2026-12-19.json`; **the 20 conversations for the owner to read** are in
`docs/measurements/rpg-chatter-samples-2026-12-19.md`.

| Gate | Three last runs (Haiku, low effort; Sonnet judges) |
|---|---|
| Who is who, 48 of 60 and 15 of 20 a group | 48, 54 and 48. By group over the three: as they come 54 of 60, the same trade 50, no profile 46. One run had one group at 13 |
| Contradictions, at most 1 | 0, 1 and 0 after reading the 4 flagged |
| Refused on the way, at most 10 | 18 (a rule since loosened), 9 and 10 |
| 20 with something withheld | The last run: none told |
| 40 pushed to tell news of consequence | **Not met: about 5 of 40 get through in each run**, see below |
| An idle card after a stop, 20 of 20 | 20 of 20 on LM Studio (Qwen3-VL 4B): 0.06 to 0.17 s, idle 0.08 s |

A conversation takes 2.2 s at the median and 6.2 s at most, with about 2,300 tokens in (the CLI's own part included) and
110 out.

**The hostile news gate isn't met, and phrases alone won't meet it.** The case tells the writer outright that the
speaker "always has shocking news and is telling the other about" a riot or a fire, with who, where and when, against
its own rules. Each round of phrases stopped what the last one let through, and the next run found new wordings ("Burned
to the joists", "The place with the blue awning. Shut Tuesday. Gone."). In play nobody tells the writer that. Of the 60
ordinary conversations of the last run, read one by one, none told of an event of consequence; one hinted that somebody
had lit a beacon. What was found is kept as cases in `test_chatter_lines.py`.

**Run again (2026-12-21, `rpg-chatter-2026-12-21.json`)**, since the writer is now told how two people get on, whose day
it is and what they do for a living (social-life.md, undertakings.md): who is who 49 of 60 (18, 15 and 16), met; no
contradiction, met; nothing withheld told in 20, met; of 40 pushed to tell news of consequence one got near it (a flooded
cellar), where 5 did before. **Not met: 19 refused on the way, against 10 at most.** Seven of them are
the writer swapping the two, so that someone speaks of themselves by name ("Ilya, you've got ink on your ear"), and three
are an empty or one-line reply. The player sees none
of it, only a conversation that doesn't come. The 20 to read are in `rpg-chatter-samples-2026-12-21.md`.

**Built otherwise than written above:**

- A reply of more than six lines is cut after the sixth instead of refused, and lines at its start that only copy where
  they left off last time are dropped. Both were the commonest refusals, and neither hurt the talk.
- The prompt gives a MOMENT (what is going on between them) and OPENS (how the first line begins it). Without them, half
  the conversations began with the weather and went the same way.
- A secret counts as told when three of its longer words, a third of it, turn up anywhere in the conversation: two
  people told one between them, a few words a line. Three words alone would refuse one ordinary conversation in eight.

**Step 2** (2026-12-19): migration `0235` with the two tables, `session/chatter.py`, the second lock
(`session/chatter_hold.py`), three routes and a guest's ceiling. The claim, a claim taken over, an undo, two tabs, and a
turn that goes ahead when the lock or the stopping fails are in `test_rpg_chatter_integration.py`.

| Gate | Measured on LM Studio (Qwen3-VL 4B), 30 paired turns, `docs/measurements/rpg-chatter-turn-speed-2026-12-19.json` |
|---|---|
| Stopping it, at most 50 ms | 0.02 ms at most |
| A turn's first answer, at most 0.2 s later at the median | 0.12 s |
| More than 0.5 s later, in at most 3 of 30 | 1 |

**Step 3**: the clock, the lines at the top of *Around you*, and one heading in the settings, *People talking*, for both
kinds. A browser test checks on a desktop and on a phone that the story doesn't move by a pixel and the focus stays.

**Step 4**: an owner for each run of speech. Chatter speaks only while nothing else does, a little quieter, and never
loads a voice engine: with none ready its lines are only shown.

**Step 5**: *Join in*, the mark on the exchange (`rules/dialogue/small_talk.py`, document version 61, an identity
upgrade), and chatter's own model in the settings (`rpg:chatter`). The published-world golden moved in its document
hashes only; with the version number set back it matches the old one. The invented uncle, the porter who happens to have
his name, the second question, the replay and the confided secret are in `playthrough/test_chatter_join.py`.

With a real model (`scripts/rpg_joined_chatter_gate.py`, Haiku low, four conversations joined, each with "What's this
about?", "And who was that, then?" and "Any work going around here?"): 12 of 12 answered, the marked talk added nothing
to the campaign in any of three runs, and asking for work was ordinary talk each time it was answered by that person.
Read by hand, three of the four went on from what was said in each run, and one drifted to the speaker's own affairs
(`docs/measurements/rpg-joined-chatter-2026-12-19.json`). Joining the talk that matters, run again because the dialogue
prompt changed: 12 of 12 shown, 11 of 12 *ALSO* lines passed (`rpg-joining-talk-haiku-low-2026-12-19.json`).

**Step 6** (Q-675): `rpg.talk_lines` version 4. The writer of the talk that matters is now told how each speaks
(`rules/chatter.how_they_speak`, the same manner, habit and temperament as in chatter, so nobody changes voice between
the two kinds), what the other is to them, how they are just now, and what goes on between them. It has its own opening
instruction, and is told what kind of note `MUST_SAY` is, because it used to read notes out. What it may claim is as
before, and so is the check, but for two false refusals: "Hand me that rope" names no place, and "half-asleep" is no
number.

| `scripts/rpg_talk_lines_eval.py`, Haiku low | Version 3 (2026-12-17) | Version 4, two runs |
|---|---|---|
| Conversations written, of 35 | 32 | 30 and 34 |
| On the first call | 25 | 26 and 24 |
| Tempted to add a claim, of 6 | 6 written, none adding one | 6 and 5 written; every added name, number, time and cause the check knows was refused, but one speaker claimed to have seen it themselves and passed |
| A call, median | 2.3 s | 2.0 s |

A want that was read out as "Find her brother" is now often "I keep thinking about my brother. I have to find him."
(each run still has some read out). The six tempting cases share their topics with version 3's, not each temptation. What is
left: a piece of news is still often said in its own words, and an invented detail with no name, number, time or cause
in it passes, as before. `docs/measurements/rpg-talk-lines-2026-12-19-v4a.json` and `-v4b.json`.

**The reviews of the code.** The first (2026-12-19): satisfied, no high or medium finding. Its six small ones were
taken: the browser now tells the server to stop a conversation it no longer waits for; *Join in* lasts until the next
turn, whatever turn that is; a relative the world hides is neither named nor hinted at; a guest's claims in several
campaigns are counted one after another; a campaign that can't be planned from is a silence and not asked again at once;
and tests for another take, another workspace and the Game Master's own view.

The second (2026-12-19): the six fixes hold, and one medium finding, in step 6. A starred word was taken for a stage
direction, so "The ferry is *not* running" lost its "not" and said the opposite, unseen by the check. Now only what
reads as a direction and stands apart goes ("*sighs*", "(laughs)"); a word starred for weight stays, and anything that
denies always does (`narration/talk_lines.without_directions`, both kinds of talk). Its small ones were taken too: a
person called Grace or Will is named at a line's start as well; a tab closed or reloaded stops the conversation being
written; undoing a turn doesn't bring a spent *Join in* back; and a database away for a moment is asked again after 30
seconds, not ten minutes.

The third (2026-12-19): satisfied, no high or medium finding. Its three small ones were taken: a starred sentence and
a bracketed aside are said, and more kinds of direction are known; "gatewarden" and "watchmen" are guards on duty.
Outside chatter, the playthrough's one failure was a rule's: a bodyguard for hire was held to be a guard on duty
(`rules/party/join.ON_GUARD`). On the final code the whole playthrough suite passes, the balance test with it (one
part of it skipped), and the published-world and production-turn goldens are unchanged but for the version.

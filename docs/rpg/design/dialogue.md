# Dialogue (RQ-2.2): rules decide, the model phrases

## What the player experiences

The person spoken to answers in their own voice, about what they would know: the innkeeper about the inn and the
roads, the guide about the grove. They share what they know freely, ask a price for some things, keep some until
they trust the hero, and never give away their secrets. Asked for work, someone who has it offers a quest. A
shopkeeper asked what they sell says, with prices. When the model cannot answer, the person still says something
true, in a line built from the same plan.

The play screen names the people here at the start of the suggestions row (and in the Here card). Picking one says
the next typed line to them; picking them again clears it. The one the hero is talking with is picked to begin with,
and a pick holds over turns until the hero starts talking with someone else or the person leaves. There is no
"Talk to" card for each person present (2026-12-06; a quest step that asks to talk to someone still has its card).

After someone answers, the Story menu leads with a few things the hero might say next, from what was just said
(Q-130): picking one puts it in the player's line to change before sending.

## Rules

- **Who answers.** The person the player names or addresses, if present; else the person the player picked on the
  play screen (the turn's `addressee`: the reading is told they are the one being talked with, and talk that names
  no one is said to them; `session/turn/run.plan_player_text`); else the one they were talking to (the dialogue
  focus); else the one person here. Picking someone changes nothing until a line is said to them: the exchange sets
  the dialogue focus, as any conversation does. In a conversation, a line said to the person that asks for, asks
  after or acts on something not in the scene ("can I have that broth you offered?", "I eat the stew you set out") is
  read as talk with them (`rpg.turn_intent.readings` 8), so they answer whether it can be had, in character, rather
  than the game asking back or telling a free action.
- **The plan** (`rules/dialogue/plan.py`, pure), built before the commit from the campaign:
  - the speaker's public canon (role, biography, personality, speech style, goals) and their secrets, which the
    line must not reveal;
  - their stance toward the hero: `friendly` (companion or trust ≥ 50), `wary` (trust < 0), else `neutral`;
  - knowledge facts that match the player's words (the world's knowledge section): `freely` shared; `for_price`
    offered for its price; `when_trusted` shared at the trust it needs, else held back; `never` withheld;
  - a quest hook: asked for work, help or a job, the first quest still available whose places include where the
    speaker is, offered by them;
  - their wares, when they sell and are asked what or for how much;
  - the hero's last three trades with them, oldest first, from the campaign's trade ledger (`TradeRemembered`,
    `rules/economy/trade.dealings_with`), as `past_trades_with_hero`: they may recall them, never as a new offer,
    a debt or a promise;
  - what they remember of the hero (memory.md): up to 5 memories, those on the line's topics first, then those of
    the hero themself, and up to 2 open promises, each with its day (`remembers_of_hero`), and what a memory of this
    line may be about (`memory_subjects`).
- **What it makes real** (changes, before the commit): `KnowledgeShared` for each fact shared, `QuestOffered`
  (the quest now names who offered it), `DialogueExchanged` (what was said, kept for continuity; the hero is now talking to them).
- **The line.** One model call writes the speaker's answer from the plan and the player's words, as a small scene:
  a sentence or two of what they do, then their words in quotes (`_scene` splits them; the action is the turn's
  narration, the words the speaker's message; storytelling.md, 1). It is checked: no words in quotes, a secret
  repeated in the words or the action, an offer of something the plan does not hold, or a ware asked about left out.
  Offers are read by meaning, not wording (owner, 2026-12-06): the writer ends its answer with one `OFFERS:` line,
  never shown, listing each thing it offers, hands over, sets out or invites the hero to take, matched to a number in
  `holds_to_offer` (all the speaker sells, what they tell for a price, the quest offered) or to 0; the rules
  (`rules/dialogue/offers.py`) decide that anything matched to nothing is beyond the plan. It is the same call, so the
  reading adds no call of its own; with no OFFERS line in shape, the answer stands as written. After it, one more line,
  never shown: `REMEMBERS:`, at most 2 things the speaker would remember of the exchange, which
  `rules/people_memory.remembered` decides (memory.md; prompt `rpg.ai_compact_dialogue.plan` v20). An answer that fails is
  asked for once more (a third call on that turn, counted under F3's one revision), told why (`_AGAIN`; the first answer is never sent back, since it
  may hold a secret). The better of the two is shown: one that passes, else one that only leaves out the wares (the
  narrator is told the prices, and the wares card lists them), else one that offers too much (it changes nothing:
  only the rules give the hero anything). The fallback answers only when the model cannot be reached or both answers
  have no words or tell a secret. Nothing is patched onto a written line (owner, 2026-12-06: the character answers; a canned line is for
  when the model is gone. A question about food read as one about wares had the speaker's whole answer replaced by
  a price list). The writer offers, hands over or sets out nothing the plan does not hold (no meal, drink, bed or
  gift the game has not got). Asked about something the scene showed them having or offering that the plan does not
  hold, they say in their own words why the hero cannot have it (spoken for, the last of it, gone), never that it
  was not there.
  The writer is told the scene it is said in (`rules/dialogue/scene.py`: what was just said here, earlier talks, what
  just happened, the mood; storytelling.md, 6), and quoted words in the player's line are the hero's own (5). Sold-out goods are not offered. The older path's dialogue-quality rewrite (a word
  count, stock lines) does not apply to these turns.
- **Replies** (Q-130, owner 2026-12-08). The line's writer ends with one more hidden line, `REPLIES:` (prompt
  `rpg.ai_compact_dialogue.plan` v22, the same call): three things the player might type next as the hero, each a
  different way on from exactly what the speaker just said or asked. They are a proposal; `rules/dialogue/replies.py`
  decides which are offered: up to three, each one line of at most 140 characters, without a label, list mark or the
  quotes around it, none twice, none the player's own line again, and none that repeats a secret of the speaker's
  (the same check as their line). The shown answer's replies count (a second answer's, when the first was asked
  again); the plan's own line has none. They reach the play screen with the turn's outcome (`Resolution.replies`,
  `TurnOutcome.presentation.suggestions`), never the campaign, so they change nothing: each is a Story card with no
  action, naming whom it answers (`Suggestion.reply_to`), first in the Story menu before what the quests ask, and
  only while the hero is still talking with that person. Picking one puts its words in the player's line to edit and
  send, an ordinary turn read like anything typed.
- **Fallback line**, from the plan alone, when the model cannot be reached or misses twice: the fact shared, the
  quest offered, the wares listed; with nothing to
  say, a neutral beat ("Orik Stonewake considers the question and says nothing useful.").
- Talking takes ten minutes and presses on needs as a standard turn.
- **Who is spoken to (2026-12-22).** A question that calls someone by name is asked of them; one no reading holds is put
  to whoever the hero is talking with, else to a companion beside them. A dealing spoken to someone makes them who the
  hero is talking with.
- **What the plan is told (2026-12-22).** The job in hand comes before the ones already done; a quest on offer is put to
  the hero, and asked again if the line leaves it out; a deed done to the speaker is never told them as hearsay; asked
  what a thing is worth, a buyer names what the sale would pay.
  Asked what the hero can sell them, a buyer says what they buy, for what share and where (`trade.buys_line`, topic
  `buys`). A cause learned from overheard talk is told with its fact.
- **More than one name, or someone away (2026-12-22).** A line to two people by name goes to the first named. A question
  that calls by name someone who isn't here is answered with where they are, not by whoever is.

**Since the Vesper-9 playtest (2026-12-22):**

- **An answer to the game's own question is read with it.** When the last turn asked the player something, the reader
  gets that question and the line it was about (`JUST_ASKED`), so "Talk to the Moth" after "Which power?" is the
  lesson.
- **Close kin called by their tie** ("Mother, ...") are the ones spoken to, never a bystander. If they are elsewhere
  the game says where, and no time passes. Their plan says they are family, knows the hero's name and tells them so.
- **Someone who isn't here** is never asked as if they were: the line tells where they are. "Where is X?" is answered
  the same way.
- **What the plan now holds because the rules know it:** the bed the hero already has with a keeper, what work a
  person wants done and its pay, the price of mending a ride, a retraining or an augment, who here teaches what is
  asked, and an undertaking the hero has found out, which its people no longer deny.

## State it changes

`KnowledgeShared`, `QuestOffered`, `DialogueExchanged`, `TurnCounted`, `TimeAdvanced`, and the world tick (`WorldTicked`).

## What the narrator is told

The plan: who answers, their stance, what they reveal or offer and what they keep back. The narrator may not have
them reveal more.

## Scenarios

Ask someone present a question and get one short call (two when the first answer fails its check); ask the innkeeper what he sells; ask the guild clerk for
work and be offered a quest; a person's secret never appears in their line; the model fails and the fallback line
says what the plan holds; after Tamsin asks the hero to tell her something a copy would not know, the Story menu
leads with replies to her (none naming her secret), and picking one fills the line to edit.

## Out of scope

Persuasion and intimidation checks (RQ-5.2), relationship changes from what is said (RQ-4.4).
Barter is a trade, not talk (world-economy.md, section 9).

## Since the Vesper-9 playtest (2026-12-23)

A line that walks up to someone and speaks is talk. A question put to no one that the rules can
answer (healers, sickness, news, rule, trade, property, a stall's wares) is answered by them at no time
(`session/turn/intent_asked.py`), unless it calls someone here by name. Several things taken in one line are all taken
(`intent_lists.py`).

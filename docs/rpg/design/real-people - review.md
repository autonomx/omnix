I re-ran the review from the original plan, rather than simply extending the previous rewrite. There are several important design issues I would fix before implementation.

The biggest is that **the current disposition rules still allow personality or motivation to become an unconditional bypass**. Tamsin is the clearest example: curiosity can explain why she wants to investigate the duplicate, but it cannot make her forget that she asked the hero to establish their identity. The plan needs to distinguish motivation, authorization, conditions and willingness.

I also found a few implementation risks: classifying requests from dialogue alone, ambiguous ask persistence, prices changing between attempts, old `talk` steps being gated too broadly, and companions becoming unconditional helpers. The revised plan below addresses those, while keeping the original direction and Q-131 to Q-134 decisions intact.

# Real people: everyone is someone, and nobody helps a stranger for nothing

Status: **plan, 2026-12-08, revised for review.** Owner decisions Q-131 to Q-134 establish the direction. Q-135 to Q-138 remain open, with recommendations at the end. Nothing is built or committed.

The governing rule does not change:

**Deterministic code decides what happens. The model proposes and phrases.** (Roadmap §4, §7.)

The people of a world should behave like people, not like services attached to quest steps. They have histories, interests, values, ambitions, worries, relationships and boundaries. Their occupations are part of who they are, not their entire identity.

A person might help because they are curious, sympathetic, ambitious, generous, indebted, frightened, loyal or simply interested. Another might ask for payment, demand proof, require a favour or refuse. The same person can behave differently as circumstances and relationships change.

The goal is not to make every interaction transactional. People can be generous, helpful or spontaneously kind. The goal is to make consequential help believable for the particular person and situation.

---

## Where it comes from today

A review of a Vesper-9 playthrough (2026-12-08, campaign `rpg_K_uVPgOqpl3j3lEv`) found:

- **Everyone serves.** Pell, a kiosk seller, told a stranger where a body and a coldcase were, for nothing. Oren handed over a licence frame with "Then that's your frame business settled", with no price and no handover. Tamsin ran a forensic trace on her own equipment for a man she had just met.
- **Everyone steers toward the objective.** Five of 14 lines sent the hero to the next quest step. One came from an inspector who had never met them: "If Oren Pike's business has you bound for the Undertone, that's where your road goes on."
- **Roles, not people.** "I'm Juno Rask, and I coordinate the strike for the Red Knives." Stock lists of wares. One trait (Tamsin's kitchen talk) in every sentence instead of a personality.
- **Actions receive disproportionate narration.** Drinking from a waterskin receives several paragraphs describing the stopper, swallowing, breathing and replacing it. The prose is competent, but the length does not match the significance of the action.
- **Conversations lose continuity.** Tamsin asks the hero to establish that they are not a duplicate. The hero ignores the question and asks about Borrowed Face. She immediately performs the forensic analysis anyway.

The causes are in the rules and prompt:

- **Knowledge is shared by default.** A fact with no `shares` value is shared `freely` (`rules/dialogue/plan.py`).
- **A stranger is neutral, and neutral helps.** Stance is set by trust alone. Nothing asks whether helping serves this person or conflicts with their interests.
- **Words complete a quest step.** A `talk` step completes when the hero says the right thing to the right person (`what_these_words_do`). No price, persuasion, favour or meaningful condition is required.
- **The prompt tells them to serve.** "Share what may_reveal holds", "offer what offers_quest… hold", "Asked what to do or how, point to heros_quests" (`session/turn/dialogue.py`, prompt `rpg.ai_compact_dialogue.plan` v22). The plan carries personality, goals and background, but the instructions put the job first.
- **Personality is expressed too narrowly.** A speech habit can become a repeated verbal gimmick instead of influencing what a person notices, values and chooses to do.
- **Conversation continuity is insufficient.** A request, question or condition can be abandoned when the player changes subject, even when the NPC has not received an answer.

---

## What the player should experience

The same afternoon at Black Rain Station, played again:

- **Pell (greedy, chatty, nervous of Kestrel)** is happy to talk about rain, trains and his socks. Asked about a body, he goes quiet, glances at the fare screen, and says the platform has ears: buy something and he might remember what he saw. The hero buys a rain cape, and Pell, wrapping it, mutters which bench the cleaners kept away from. Alternatively, the hero persuades him. If the hero threatens him, he may clam up rather than cooperate.
- **Oren (genial, mercenary)** has a clean licence frame, and it costs what it costs. Brother Static sent the hero, so Oren doesn't ask why they are there. Without that referral he wants to know who the hero is and what they need it for. The referral does not make the frame free.
- **Tamsin (wry, careful, proud of her work)** enjoys the flirting and gives nothing for it. She runs the trace because the hero is a walking puzzle she wants to solve: it serves her curiosity. Even so, she first wants to establish that the hero isn't the copy. If the hero ignores that condition and changes the subject, she does not silently perform the trace.
- **Nadi (dogged, short of allies)** tells the hero about the body freely, because she needs someone to act on it. She wants something back: what the hero finds comes to her first.
- **Juno (blunt, busy, suspicious of strangers)** gives directions in a sentence, because directions cost nothing. Ask her about the Red Knives' plans and she wants to know who's asking.

The hero learns people through conversation and action. A player who wants to look ahead can open a hidden section on a person's card and read what they're like (Q-134), but the primary way to understand an NPC is to interact with them.

An NPC should also have a life beyond the hero's current objective. They can be busy, worried, curious, distracted, pleased to see someone or eager to return to their own work. They can introduce subjects, ask questions, remember earlier conversations and change their priorities. They should not exist solely to explain the next quest step.

---

## Owner decisions

| ID    | Decision                                                                                                                                                                                                     |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Q-131 | What a person does for the hero comes from their personality and interests, not from a fixed default. Every person has a bio and a personality. Where a world doesn't provide them, they are generated.      |
| Q-132 | What a person asks in return can be coin, a check (persuade, intimidate, deceive), buying something first, a favour or a refusal. A favour is a condition (do this, then come back), not a quest of its own. |
| Q-133 | A quest step that needs someone's help or hands something over goes through what that person asks, by default. An author can mark a step as arranged in advance.                                             |
| Q-134 | A person's personality is hidden from the player by default. The person's card has a hidden section the player may open to see it.                                                                           |

**Key point:** Characters behave like real people. Their personalities influence what they care about; their circumstances influence what they need; their relationship with the hero influences how they treat them; and their boundaries influence what they will and will not do.

---

# Rules: deterministic; the model proposes, code decides

## 1. Everyone is someone: a bio and a personality (Q-131)

Each person has a **profile**, kept separate from secrets and live campaign state.

### Profile fields

- **`bio`:** two to four sentences about who they are apart from the job: where they come from, what happened to them, what they care about and whom they love or resent. Example: "Pell came up from the Sumps after the flood took his sister's flat. He sends her half of what he makes and trusts nobody in a uniform." The bio is player-visible character material, not a place to store concealed revelations.
- **`temperament`:** five traits, each 1 to 5, which the rules read:
  - **warmth:** how they take a stranger (1 cold, 5 open);
  - **caution:** how much they need before they trust or risk anything (1 reckless, 5 guarded);
  - **greed:** how much money matters to them, and how strongly it influences their choices;
  - **candour:** how readily they speak plainly (1 evasive, 5 candid). It does not mean they are physically incapable of lying;
  - **temper:** how quickly rudeness, pushing or a threat turns them (1 unflappable, 5 explosive).
- **`interests`:** up to three things that genuinely attract their attention or curiosity. These can be subjects, activities, crafts, people or problems. Examples: old recording equipment, local history, unusual memory technology. Interests are not automatically soft spots or ways to persuade someone.
- **`values`:** what they consider important, such as loyalty, independence, family, truth, security, status or the survival of their faction. Existing authored values remain authoritative.
- **`manner`:** one line on how their temperament and background show in conversation ("talks fast, sells while he talks, drops his voice near uniforms"). This complements the world's authored `speech_style`; it does not replace it.
- **`soft_spots` and `sore_spots`:** up to three each, from fixed lists the rules understand:
  - **Approaches:** flattery, flirting, humour, honesty, generosity, politeness, bluntness.
  - **Topics:** family, their craft, their faith, the authorities, their faction, outsiders, money.
  - **Negative approaches:** being rushed, rudeness, threats.

  A topic being an interest does not automatically make it a soft spot. A person may love their craft but dislike strangers questioning their competence. The profile must express the actual reaction. A soft spot means an approach tends to land well; it does not mean an NPC must agree to the request.
- **`wants`:** what they want now, in a line, tied to one of their goals when possible ("enough to get his sister out of the Sumps before the next flood"). It is what a favour or bargain can reach for.

Existing authored `personality`, `speech_style`, `values` and `public_goal` remain authoritative. Existing goals remain the source of longer-term motivations. The profile complements these fields; it does not silently replace them.

The distinctions matter:

- **Interests** determine what attracts attention.
- **Values** determine what matters and what they will protect.
- **Goals** determine what they are trying to achieve.
- **Wants** describe their current need.
- **Temperament** influences how they react.
- **Manner and speech style** influence how they express themselves.

These fields must not be collapsed into one generic personality description.

### Where profiles come from

- **Authored people.** World Forge's person editor gains the profile fields. Authored profiles travel with the world and its community bundle. Existing authored text stays authoritative. Generated fields must complement, not overwrite or contradict, authored characterization.
- **Authored people without a profile** (all three bundled worlds today, and older World Forge worlds). A job writes the missing parts from what the world says of the person: role, description, personality text, goals and faction. It never sees secrets. It runs once per world per install, when a campaign of the world first starts or loads. The profile is stored with the world, outside any campaign, like made people and item descriptions. Generated profiles are initially install-local and are not silently exported. Claude drafts profiles for the bundled worlds' people for owner review, and those reviewed profiles ship in the bundles, as with the main story (Q-99).
- **Made people** (`population.md`). The population call writes each person's profile with the person, so nobody is born without one. `gm_deepen` keeps adding goals, secrets and knowledge later.
- **People the game master invents** (`dynamic-quests.md`, the main story) carry a profile in their package. The fold refuses a new person without one.

### Generation, validation and stability

Profile generation must not race first contact or cause a person to change personality because a background job finished.

- A generated profile is persisted at world preparation time, before the person can be encountered in play.
- Generation identity is stable for a world, person and profile schema version. Retries do not create different profiles on every load.
- If generation fails, a deterministic neutral fallback is persisted with explicit fallback provenance. It is not silently replaced after the person has been encountered. Regeneration requires an explicit versioned operation or migration.
- Profiles carry schema version, generator version and provenance (authored, generated or fallback).

Checks:

- traits in range;
- interests and values from supported, length-limited entries;
- spots from the appropriate allowlists;
- lengths capped;
- no secret of the person or the world named in any field, using the same check as a line's;
- generated content is consistent with authored personality, speech style, values and public goals;
- world text is untrusted data in the prompt.

A failed profile is asked for again with the reason, as dialogue lines are. If retries are exhausted, the stable fallback is used.

### A campaign keeps the person it met

When the hero first meets someone, their valid world profile is copied into the campaign (`PersonProfiled`). A later change to the world's profile never changes someone the hero already knows.

For an existing campaign upgraded to this system, a person without a campaign profile receives the current valid world profile on their first post-upgrade interaction. The upgrade must not snapshot an empty or temporary profile.

A person can still change in play through goals, knowledge and memory, as they do now. Changes to the profile itself require an explicit campaign event or authored migration; they must not happen silently on reload.

---

## 2. What they'll do for the hero: disposition and the ask (Q-131, Q-132)

When the hero asks someone for something, the rules decide what that person wants first. A new pure module, `rules/dialogue/disposition.py`, reads validated structured intent and campaign state and returns a **disposition**.

The model can interpret what the player is trying to say, but the model does not decide the outcome. Code resolves the intended request against known people, facts, quest steps, inventory, relationships and current conditions. An ambiguous or unresolvable request cannot grant information or complete a step.

### What is being asked

The turn's reading may identify a topic, a request, a quest step or an item. The disposition sorts the validated request into one of five kinds:

- **small talk:** about themselves, the weather or the place, with nothing asked of them;
- **common knowledge:** directions, what a place is, public news;
- **information:** a fact they hold (the world's knowledge section, or a story's);
- **help:** a quest step that needs them, such as a service, an introduction, access or assistance;
- **goods:** their wares, which are a trade as now.

Small talk and ordinary goods have no disposition ask: small talk is coloured by temperament and circumstances; goods use their authored price and trade rules. A quest step involving goods may still have an introduction or authorization condition, but it does not erase the price.

A request must resolve to a specific subject or effect before disposition is calculated. "Tell me about the body" may resolve to an information fact. "Help me investigate" may resolve to a quest service. "Give me the frame" may resolve to a particular item transfer. The dialogue model cannot choose whichever interpretation is easiest to grant.

### How much it costs them

Each request has a **weight** from 1 to 5:

- **common knowledge:** 1;
- **information:** from the fact's `shares`. A fact shared `freely` weighs 1, `for_price` 2, `when_trusted` 3, and `never` is not shared through ordinary disposition. A fact with no `shares` weighs 2 and is no longer free by default;
- **anything near danger to them:** +1, for a fact or step about a faction, person or pressure they fear, or an escalated pressure on their place;
- **help:** 2. A step that hands over an item of value weighs 3.

Weights are clamped to the supported range. Multiple danger conditions must not stack unpredictably. The exact combination rule is implemented and tested, not improvised by the model.

`never` means this person does not share that fact through ordinary disposition. An authored story event or a different source may reveal it, but no amount of payment, intimidation, trust or arrangement should make the person casually disclose it.

### Motivation is not permission

The disposition engine evaluates separate questions:

1. **Does this person have a reason to help?**
2. **Are they willing and permitted to do it under the current conditions?**
3. **Have any explicit conditions they set been met?**

Motivations can include:

- **Personal interest:** the request involves something they want to investigate, learn or experience.
- **Personal benefit:** helping advances one of their goals or protects something they value.
- **Social motivation:** sympathy, loyalty, gratitude, obligation or a promise.
- **Reciprocity:** the hero has helped them, paid them or fulfilled an earlier condition.
- **Indifference:** the request has no particular relevance to them.

A motivation can increase willingness, but it does not automatically override a boundary. Tamsin may be fascinated by the duplicate and still require the hero to establish their identity before she runs the trace.

A quest giver's desire to see a quest completed is a motivation, not blanket permission to disclose every fact, hand over every item or ignore the person's interests. Nadi can need help and still want first access to what the hero finds.

### Deterministic willingness

Willingness is calculated from campaign state, not model judgement. The initial scoring inputs are:

- warmth and caution;
- trust and regard for the hero, using the existing relationship scales;
- regard or standing with the person's faction, where relevant;
- verified memories (`memory.md`): a promise kept +1, a promise broken −2, a lie discovered −2;
- the hero's manner in the current conversation;
- grounded motivation from the person's interests, values or goals;
- active hostility or a relevant negative relationship.

The implementation must define the exact normalization, caps and thresholds in code and unit tests before integration. No model-generated number may enter the calculation. Relationship scales must be normalized explicitly; raw trust or faction values must not be added together without regard to their ranges.

The following precedence is mandatory:

1. **Hard restrictions first.** A `never` fact, unavailable item, explicit safety boundary, unresolved identity condition or other authored restriction cannot be overridden by high willingness, a check, a referral or a favour.
2. **Conversation termination and hostility.** A person who has ended the conversation cannot be persuaded to continue within that same conversation.
3. **Explicit conditions.** A condition the person has already set remains pending until it is met, withdrawn or invalidated. Changing the subject does not satisfy it.
4. **Arranged authorization.** An arrangement bypasses the need to establish why the hero is there. It does not override hard restrictions, payment, hostility or personal conditions.
5. **Motivation and willingness.** If the person has a grounded reason to help and the relevant conditions are satisfied, they may help without asking.
6. **Ask or refusal.** Otherwise, the engine selects an ask or refuses according to the score and request weight.

The initial thresholds are:

| Answer    | When                                                                                       | What it means                                                   |
| --------- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------- |
| `gives`   | hard conditions are satisfied and willingness ≥ weight + 2                                 | they help without a new ask                                     |
| `asks`    | no hard refusal applies and the giving threshold is not met                                | they name a condition first                                     |
| `refuses` | willingness ≤ weight − 3, a hard restriction applies, or temper has ended the conversation | they won't do it now and explain what could change, if anything |

The implementation must make the threshold boundaries mutually exclusive and cover every possible score. If the score is between the giving and refusal thresholds, the result is `asks`.

**Important:** "It serves them" is not an unconditional `gives` rule. It is a motivation input. A person's interest may make them more willing, but they still have boundaries and may ask for something in return.

### Arranged requests

An arrangement can come from:

- `arranged: true` on the authored step;
- a real earlier quest event that explicitly sends the hero to the person (`sent_by`);
- an explicit, grounded referral from someone the NPC trusts.

The system validates provenance. Merely mentioning a person's name, claiming someone sent the hero, or asking the model to treat a request as arranged does not create authorization.

An arrangement means the person expects the hero or recognizes the referral. It does not mean they must agree to everything.

### What they ask (Q-132)

The ways that would work for this person are listed, and they name the one their temperament and circumstances prefer:

- **Coin:** when payment is plausible. The amount is derived from world prices, request weight and greed. It is calculated deterministically, capped by configured bounds and stored with the ask. The model cannot invent, change or negotiate the amount.
- **Buy something first:** for a trader, as the softer form of coin. The purchase must be a real completed transaction, not merely an item being mentioned or selected.
- **A check:** persuade, intimidate or deceive, where the method is plausible. Temperament affects difficulty and consequences, not arbitrary eligibility:
  - persuasion uses warmth, relevant interests, candour and the relationship;
  - intimidation uses caution, temper and the hero's demonstrated leverage;
  - deception uses candour, caution and the plausibility of the lie.

  High candour does not make someone impossible to persuade; low caution does not make someone automatically easy to intimidate. The check system (`checks.md`) determines the actual check and difficulty band. Disposition selects only valid approaches.
- **A favour:** if their wants or goals provide a feasible condition. It is a condition, not a quest of its own (Q-132): bring something, tell someone something, be somewhere. It is built from entities already present in the world: an item at a place or seller, a person, or a place. The favour must be achievable, non-circular and not dependent on an entity that no longer exists.
- **Trust:** for weight 3 and up when caution is high: "come back when I know you". It is met when trust reaches the relevant threshold.

A help ask should offer at least two genuine ways forward, where the person's boundaries allow it. At least one should not require coin. A check, favour or trust condition may serve as that alternative.

This is not permission to invent an impossible favour just to satisfy the two-way rule. If no valid non-monetary route exists, the authored quest must provide an alternative route or the author must explicitly accept that this person can refuse. Hard restrictions and `never` facts are not bypassed to manufacture a route.

### Price and quote stability

A quoted price is calculated once when the ask is made and is stored with it. It does not change on every conversation because the hero repeats the request.

A failed check may change the relationship or cause a person to withdraw the offer. A higher price is permitted only through an explicit deterministic rule that records the changed terms (`AskUpdated`); the model cannot spontaneously raise it.

Buying an item, paying coin, handing over an item, sharing information and completing a quest step must use authoritative transaction rules. A line saying "it's yours" does not transfer ownership.

### An open ask

A named ask is a structured, persistent condition, not just a sentence in the conversation.

Use a stable identifier and record at least:

- `ask_id`;
- `npc_id`;
- `request_key` identifying the withheld fact, service or quest effect;
- the structured ways offered and their terms;
- creation game-time and any expiry policy;
- current status;
- the condition's source and provenance.

Multiple distinct asks from one NPC may be open at the same time. Repeating the same request reuses the existing active ask rather than creating duplicates. There is at most one active ask for the same NPC and request key unless the mechanic explicitly supports separate concurrent offers.

The hero's next line is read as usual, but only a validated action can meet an ask:

- offering the quoted coin meets it through an authoritative payment transaction;
- buying the specified thing meets it only after the purchase commits;
- an argument invokes the named check;
- completing a favour is verified against campaign state;
- reaching a trust threshold satisfies the trust condition.

A favour can be completed away from the person. It is not considered fulfilled merely because the player says it is. The engine verifies the required item, event, location or other condition. If the favour requires handing over an item, consumption or transfer must be explicit.

Ask expiry depends on its type. A temporary quote or conversational offer can lapse at the end of the game day. A meaningful favour should normally persist until completed, withdrawn or invalidated. Expiry uses simulation time, never wall-clock time.

When an ask is met, the engine commits the result exactly once:

- the fact is shared (`KnowledgeShared`);
- the service is performed;
- the item or licence is transferred;
- the quest step completes.

The ask and its consequence must be idempotent across retries and save/load. Payment must not be taken twice if a turn is retried. A failed or interrupted transaction must not partially apply the payment, item transfer, knowledge sharing or quest completion.

An ask the hero walks away from can lapse at its defined expiry. Lapsing costs nothing. The next time the hero asks, the NPC may offer the same terms if nothing has changed.

If the person dies, leaves permanently, becomes hostile or loses the ability to fulfil the condition, the ask becomes invalid through an explicit state transition. It must not remain as an impossible pending task.

---

## 3. Quest steps that need someone (Q-133)

The default is that consequential assistance and handovers go through the person's disposition. A spoken line alone cannot complete such a step.

### Which steps are gated

A step goes through disposition when completing it requires the person to:

- reveal information that is not freely available;
- perform a service or take an action for the hero;
- provide access, authorization or an introduction;
- hand over an item, licence, resource or other property;
- take a risk or incur a meaningful cost for the hero.

A purely conversational acknowledgement or a step that records that the hero spoke to someone need not become a transaction. The implementation must distinguish "talk to this person" from "this person must do something for the hero". Existing `talk` and `give` conditions are reviewed rather than assumed to have identical semantics.

### What happens

- A qualifying step goes through the person's disposition.
- `what_these_words_do` names the step only when the disposition is `gives`, or when its ask has just been met.
- Otherwise the plan carries the ask or refusal, and the step waits.
- A `give` step must validate the actual source, item, ownership and transfer. It cannot complete from dialogue text alone.

### Arranged steps

`arranged: true` on an authored step means the person expects the hero or the relevant authorization has already been established.

A later step can use `sent_by: <person>` when an earlier quest event genuinely sends the hero to them ("Brother Static sends you to Oren"). The field requires provenance from the quest state. A character cannot create it through narration.

World Forge's quest editor and game-master package writers receive these fields. The package prompt explains when to use them: the giver arranged it, or the person is the giver's ally and the referral is credible.

An arrangement bypasses an introduction or the need to explain why the hero is there. It does not waive:

- an item's price;
- an explicit condition such as Tamsin's identity requirement;
- safety or personal boundaries;
- hostility or unwillingness;
- a fact's `never` sharing rule.

### Bundled worlds

Claude reviews which steps in Aurelia, Vesper-9 and the starter town should be marked as arranged, for owner review. This follows the existing Vesper contract review (2026-12-05).

Until reviewed, qualifying steps are gated by default. The published-world golden records the resulting changes and the commit explains why each affected step is arranged or gated.

The story should not become arbitrarily impossible because an NPC refuses. A help ask should normally offer a valid route without money. When an authored character can genuinely refuse or a fact is marked `never`, the quest author must provide another source, route or consequence if the main story is expected to continue.

If the person dies, leaves or turns hostile, the step's existing failure rules apply. A new fallback must not be invented by the model.

---

## 4. How they talk: a person, not a service

### The hero's manner lands

The turn's reading also says how the hero said it, one of: polite, rude, flattering, flirting, joking, threatening, pushy, generous or plain. The reading proposes it; code takes it only from the supported list.

The rules turn it into an immediate change in attitude using the person's profile:

- each relevant soft spot met: +1;
- each relevant sore spot met: −1;
- rude, pushy or threatening against temper ≥ 4: additional negative response;
- at temper 5, a serious threat or sustained hostility can end the conversation.

A person's soft spot is not a control switch. Flattery may make them warmer without making them reveal a secret. Flirting may make Tamsin amused without making her run the trace.

The effect is capped per conversation and must also resist farming across repeated conversations. Repeating the same compliment or tactic cannot generate unlimited regard. Persistent relationship changes go through the existing trust/regard system; temporary conversational attitude is not silently converted into permanent trust.

The immediate manner result is included in the disposition calculation. It is grounded in the actual interaction, not inferred from the model's prose after the fact.

### Mood now

Mood is decided by code, not the model. The initial states are busy, relaxed, worried, irritable or cheerful. It comes from:

- what their routine has them doing (at work in a rush, at rest);
- the part of the in-game day;
- an escalated pressure on their place;
- a fact effect that just touched them (a seller who closed, a person who disappeared);
- what the hero did to them today.

Use simulation time and campaign state only, never wall-clock time.

A busy person gives short answers, but being busy does not automatically mean refusing ordinary requests. A worried person may return to the worry. Mood influences delivery and conversational attention; it does not grant permission or change quest state.

### Conversation continuity and unanswered conditions

An NPC remembers what they just asked, offered or required within the conversation.

If the NPC asks a question that is a genuine condition for proceeding, changing the subject does not count as an answer. The NPC may:

- repeat or clarify the unanswered question;
- explain why the answer matters;
- decline the request until the condition is met;
- allow the hero to end the subject or conversation.

The model may not silently skip a condition because the player asks about a different topic.

**Tamsin is the required regression example.** She asks the hero to establish that they are not the copy. The hero then asks about Borrowed Face without answering. Tamsin may discuss what she knows about Borrowed Face if that information is independently shareable, but she must not run the forensic trace or proceed with the conditional investigation. She returns to the unanswered identity question if the hero tries to continue the trace.

When the hero finally meets the condition, the rules authorize the trace. The narrator can describe it only after the simulation records that it occurred.

### The line's writer

Prompt `rpg.ai_compact_dialogue.plan` v23 is told the person first and the job second:

- **First:** relevant bio, temperament in words rather than numbers, interests, values, manner, mood, current wants when appropriate, and the hero's manner this line.
- **Then the disposition:** what they give, what they ask in return (with the exact price or check set by the rules), or why they refuse and what could change it.
- **Only permitted information:** withheld fact contents and secrets are not supplied to the dialogue plan. The model receives the topic and the permitted outcome, not the hidden answer it is being asked to withhold.
- **Conversation continuity:** the plan includes pending questions and conditions, previous relevant turns and whether the hero has answered them.
- **Personal initiative:** they may ask a question back, mention a worry, bring up an interest, change the subject, joke, sulk or be short when busy.
- **No objective-speak:** they do not point the hero at an objective unasked, and do not know the hero's errands unless they were part of them. `heros_quests` reaches the plan only for a step this person is part of and only when they would know it.
- **They don't recite the card:** they name their role only if asked who they are, and don't list wares unless asked what they sell.
- **Voice without gimmicks:** speech style and manner are used naturally, not as a repeated catchphrase or a metaphor in every response. Tamsin's cooking language can appear, but should not dominate every line.

A person's personality should affect more than their word choice. It should influence what they notice, what they ask about, what they remember, what makes them curious, what they avoid and which requests they take seriously.

### Dialogue and narration checks

Dialogue checks:

- it gives nothing the disposition withholds;
- it names no price, item, condition or check other than the ones the rules set;
- it does not say a quest step is done when the step waits;
- it respects pending questions and explicit conditions;
- it does not invent a completed service, payment, handover or investigation;
- it does not steer the hero toward an objective unasked;
- it does not repeatedly recite profile fields or overuse a speech habit.

A line that fails is asked for again with the reason, as now. Repeated failure uses the existing safe fallback, not an invented success.

**Narration remains subordinate to simulation.** The narrator may describe a completed action, its observable consequences and the person's reaction. It cannot invent a test result, item transfer, discovered fact, payment or quest outcome. Routine actions should receive proportionate narration; longer descriptive passages are reserved for meaningful discoveries, emotionally important moments and dramatic events.

The repeated travel/return line ("You return to The Null Chapel. The world went on while you were away.") should not be emitted after ordinary dialogue. It belongs only where a genuine transition or elapsed-time event warrants it. This is included as a regression check because it disrupts the same character interactions being improved here.

### Common decency stays

Weight 1 requests (directions, what a place is, ordinary public news) are normally answered by someone with warmth ≥ 2 who is not hostile to the hero. Busy people may answer briefly. This is ordinary social behaviour, not a rule that all public information is always available from everyone.

---

## 5. The person's card: a hidden personality (Q-134)

### What the card shows by default

The person's card in the lore panel and on the map shows what the hero can see or has heard: name, role, appearance, description, what they've said and where they are, as now.

The author's `personality` field and the profile's private-to-the-player characterization details move off the default card.

### The hidden section

A collapsed section, **"What they're like"**, sits below, closed by default, with a Show control. When opened, it shows:

- the bio;
- temperament in words ("Guarded with strangers. Money matters to them. Candid. Slow to anger.");
- interests and values;
- manner;
- soft and sore spots;
- what they want now, where appropriate;
- their current mood.

It never shows trait numbers, fact weights, willingness scores, check difficulties or concealed secrets.

This section is an optional player-facing profile view. It is not information the hero automatically knows in-world. Opening it does not add knowledge, change trust or affect disposition. Dynamic wants and mood are shown as a player convenience, not as evidence the character told the hero.

The hidden section is UI concealment only, not a security boundary. Secrets must still be redacted from the player payload as they are now.

### The choice is remembered

Opening it is remembered per campaign and person in the browser, as a UI preference that is not campaign state. It changes nothing in play.

---

## State it changes (StateChange types)

### The world's store

- A new table for generated profiles, per workspace, world and person, with a forward migration and persistence tests, like the item-description table (0220).
- Made people's profiles are stored with them in the population store.
- Authored profiles travel with the world bundle; generated install-local profiles are not silently exported.

### The campaign

- `PersonProfiled {npc_id, profile, profile_version, provenance}`, folded when the hero first meets someone. The event snapshots the world profile so later world edits do not rewrite an existing campaign's person.
- `AskMade {ask_id, npc_id, request_key, subject, ways, created_at, expires_at, status}`.
- `AskUpdated {ask_id, changes, reason}` when terms legitimately change.
- `AskMet {ask_id, way}`.
- `AskLapsed {ask_id, reason}`.
- `AskWithdrawn` or an equivalent explicit invalidation when a person can no longer honour an ask.
- Existing `KnowledgeShared`, quest step changes and trade changes when an ask is met.
- Existing trust and regard changes for manner. The build confirms which existing changes move trust today and uses them rather than introducing a second relationship system.

Ask lifecycle events must be stable, replayable and idempotent. The event owner must prevent duplicate payment, item transfer, fact sharing or step completion.

### Owners

- `rules/dialogue/` owns dispositions and asks as the dialogue mechanic. Its rows go into `MECHANIC_OWNERS` and `CHANGE_WRITES` (`src/tests/unit/rpg/test_mechanic_owners.py`).
- The quest rule keeps completing steps, but reads whether the required disposition or ask has been satisfied.
- Existing trade and inventory owners continue to own payment and item transfer. Dialogue does not implement a parallel economy.

### Sections

The profile snapshot and open asks are new keys of the people section, named once in `foundation/state/sections.py` and `access.py`.

### Document version and upgrades

A new document version gives running campaigns the new schema without inventing profiles or silently completing pending steps.

- Existing people receive profiles as they are first met after the upgrade.
- Pending qualifying quest steps become gated from the next conversation.
- Existing completed steps remain completed.
- Existing open trade or inventory operations are not reinterpreted as dialogue asks.
- The migration does not create `AskMade` events for requests that were never actually made.

---

## What the narrator is told

The dialogue plan receives the disposition outcome as a fact of the turn:

- what was given;
- what was asked, with the price or check named as the rules set it;
- that the NPC refused and the permitted reason;
- whether an explicit condition remains unmet;
- mood and the hero's manner as it landed ("Pell takes the flattery with a grin").

Never sent to the dialogue plan:

- trait numbers, weights or willingness scores;
- check difficulty;
- withheld fact contents;
- a person's secrets;
- unverified claims about referrals, purchases, payments or conditions being met.

The narrator must not be given an outcome that has not been committed by the simulation.

---

## Gates

### RPG unit suites

New tests for:

- profile schema, allowlists, length limits and secret checks;
- profile generation stability, fallback provenance and generation retry;
- profile snapshotting on first contact and campaign stability after world edits;
- the disposition table: weight, willingness, `gives`, `asks` and `refuses`;
- hard restriction precedence, including `never`, identity conditions and hostility;
- motivation that increases willingness without bypassing a condition;
- each way of asking and the two-way rule;
- price stability and deterministic quote generation;
- arranged steps and validated `sent_by` provenance;
- open asks made, updated, met, lapsed, withdrawn and invalidated;
- idempotent payment, item transfer, information sharing and quest completion;
- favour verification away from the NPC;
- multiple active asks and duplicate request prevention;
- manner, regard and resistance to repeated social-action farming;
- mood from deterministic simulation inputs;
- conversation conditions that remain pending when the player changes subject;
- companions following their separate relationship policy;
- player card visibility having no effect on campaign state.

### Playthrough suite

Use a scripted model for reproducible state outcomes and the Vesper-9 scenarios below. Tests assert the state transition and permitted information, not exact prose.

Then run the benchmark with the real model to judge whether the output communicates the deterministic result naturally. A real-model run is a language-quality gate, not the authority for simulation correctness.

### Published-world golden

The bundled worlds' qualifying steps change where they become gated or are marked arranged. The golden records the change, and the commit explains the reason for each classification.

### Model gates (Haiku at low effort)

- **Profile writer:** for each bundled world's people, profiles pass validation. A judge scores whether the bio is about a person rather than a job, whether people in one place differ from each other, and whether the profile fits the source world.
- **Dialogue benchmark:** Vesper-9 exchanges for Pell, Oren, Nadi, Juno and Tamsin are tested before and after. The judge scores:
  - would a real person do this for a stranger;
  - does personality show beyond the role;
  - is the ask stated in character;
  - does the NPC respect their own boundaries and pending conditions;
  - are there no gratuitous objective lines or recited cards;
  - is a speech habit used naturally rather than repetitively;
  - is the response proportional to the action.
- Prompts go into the registry and the prompt golden.

---

## Scenarios (scripted model, RQ-0.3 suite)

### Pell

- **Stranger, sensitive fact:** Pell (greed 4) is asked about the body. He asks for coin or a purchase. The hero buys the cape, and the fact is shared.
- **Persuaded:** the same ask is met by a persuade check. A failure does not grant the fact. The hero can pay instead if the offer remains valid.
- **Threatened:** threatening Pell does not guarantee cooperation or a higher price. His temperament and the actual leverage determine whether he refuses or whether a valid intimidation check is available.
- **Repeat request:** repeating the same request does not create multiple active asks or change the quoted price without an explicit state change.
- **No information leakage:** before the ask is met, the dialogue model cannot reproduce the withheld location.

### Oren

- **Arranged:** Brother Static's quest event sets `sent_by` on Oren's step. Oren recognizes the referral and does not ask why the hero is there. The frame still costs its authored price.
- **Not arranged:** without the referral, Oren asks who the hero is and what they need the frame for.
- **Handover:** a quest step that hands over the frame cannot be completed by words alone. Payment, ownership and quest completion commit through the transaction owner.
- **False referral:** a player merely claiming Brother Static sent them does not create `sent_by`.

### Tamsin

- **Curiosity with a boundary:** Tamsin is interested in the hero's duplicate situation and wants to investigate. She still asks the hero to establish their identity first.
- **Ignored question:** the hero ignores her identity question and asks about Borrowed Face. Tamsin may discuss independently shareable information, but she does not run the trace.
- **Condition met:** after the hero satisfies the identity condition, the trace can proceed and the simulation records it before narration describes the result.
- **Flirting:** flirting may amuse her, but it does not satisfy the identity condition or make her perform the work.
- **Craft interest:** asking a meaningful question about her equipment or demonstrating relevant knowledge engages her craft interest more effectively than generic flattery.
- **Voice:** cooking metaphors can appear, but not in every sentence or every response.

### Nadi and Juno

- **Serves them:** Nadi, the quest's giver, shares the body's location with no ask because she needs someone to act on it. She asks for first access to what the hero finds. That condition is recorded and later verified.
- **Common decency:** Juno (warmth 2, not hostile) gives directions with no ask. Busy, she gives them in one sentence.
- **Sensitive information:** when asked about Red Knives' plans, Juno wants to know who's asking.

### General disposition and asks

- **Refused:** a cold, cautious person (warmth 1, caution 5) refuses a weight-3 question, names what could change their mind and answers it once trust reaches the threshold.
- **Never:** a `never` fact is not shared through ordinary disposition, whatever is offered.
- **Two ways:** a help ask from a greedy person lists coin and a valid non-monetary route. With an empty purse, the hero can use the other route.
- **Favour:** a person whose `wants` is medicine asks the hero to bring a stim patch. The hero buys one elsewhere, returns and meets the condition. The game verifies the item and any required transfer.
- **Lapsed:** a temporary quote lapses at its expiry. It costs nothing to lapse, and the person may name it again later. A longer-term favour persists where appropriate.
- **Multiple asks:** asking the same question again reuses the existing ask. A different request can create a separate ask.
- **Atomicity:** a failure during payment or transfer does not leave the hero charged without receiving the agreed result.
- **No permanent lockout:** a failed check does not permanently lock a quest step. The NPC may react badly, withdraw the offer or require another route, but the authored quest must retain a valid path where progression is mandatory.
- **Manner:** rudeness to a temper-5 person can end the conversation. Flattery to someone with flattery as a soft spot raises immediate warmth. Repeating flattery across multiple conversations cannot farm unlimited regard.
- **Memory:** a broken promise makes the next ask harder. A kept one makes it easier. Each promise affects the score once, not once per turn.
- **Profiles:** a bundled person without a profile receives a generated or stable fallback profile before being encountered. The person met keeps that profile when the world's store changes. A made person is born with one. An invented person without one is refused at fold.
- **Card:** the person card shows no personality by default. Opening "What they're like" shows the bio and profile in words, never numbers or secrets. Opening it does not change what the hero knows.
- **Upgrade:** a running campaign's people receive profiles as they are next met. A pending qualifying quest step becomes gated from the next conversation, but completed steps remain completed.
- **Narration:** a routine action receives proportionate description. No narrator line can invent a completed investigation, purchase, handover or quest outcome.

---

## Build order

1. **Profiles**
   - schema and world-level store;
   - World Forge person editor and authored profile support;
   - profile writer for authored people and population prompt integration;
   - stable fallback and profile provenance;
   - `PersonProfiled` and document version;
   - the card's hidden section.
2. **Disposition and asks**
   - typed request classification and `rules/dialogue/disposition.py`;
   - exact score normalization, thresholds and precedence;
   - `AskMade`, `AskUpdated`, `AskMet`, `AskLapsed` and invalidation;
   - transactional integration with existing payment, trade, inventory and knowledge owners;
   - plan and prompt v23, including withheld-information and condition checks.
3. **Quest steps**
   - explicit distinction between ordinary talk and consequential help;
   - gating qualifying `talk` and `give` steps;
   - `arranged` and validated `sent_by` in World Forge and package writers;
   - Claude's marks for bundled worlds, for owner review;
   - published-world golden review.
4. **Manner, mood and conversation continuity**
   - manner and regard integration;
   - memory's part in willingness;
   - pending questions and conditions;
   - natural use of personality and independent conversational initiative.
5. **Gates**
   - profile writer gate;
   - dialogue benchmark;
   - playthrough suite;
   - replay, save/load and transactional tests.

### First milestone

The first milestone must prove more than profile generation and a standalone disposition function. It must exercise a complete Vesper-9 interaction with persisted outcomes.

Minimum acceptance:

- Pell withholds the body information until a valid ask is met.
- Oren recognizes a real referral but still requires the frame's price and an actual transfer.
- Tamsin does not perform the trace when the hero ignores her identity condition.
- The same outcomes survive save/load and replay.
- The scripted model proves state correctness; a real-model run confirms the interactions read naturally.

A thin quest integration is required for the Oren handover and Tamsin condition. If that integration is deferred, those two cases must be explicitly moved to the later quest-step milestone rather than claimed as completed by the first milestone.

---

## Out of scope

- People's needs (hunger, sleep) driving their mood.
- Relationships between people other than the hero (who likes whom), beyond what goals and factions say.
- Full independent NPC quest generation or autonomous world simulation. This plan gives people conversational agency; it does not build a separate life-simulation system.
- Haggling as a mini-game. A counter-offer is read as an ordinary line and accepted or rejected by deterministic rules.
- Violence initiated by dialogue. A threatened NPC may refuse or end the conversation. Violence and calling the guard belong with encounters (`encounters.md`) as a later step.
- Bugs found in the same review: the dialogue follow-up line lost on reload, the search line's "nothing hidden", and repeated experience lines on travel. They are fixed separately, except for the return-line regression check where it directly affects dialogue quality.

---

## Open questions

| ID    | Question                                                                                                              | Recommendation                                                                                                                                                                                                                                                                          |
| ----- | --------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Q-135 | Should an open ask show on screen (a small "What Pell wants" card, like the wares card), or only in the conversation? | **Show it.** The player should know what changed and what they need to do. Keep it compact and show only active, actionable asks.                                                                                                                                                       |
| Q-136 | Is a generated profile the world's (every campaign of the install meets the same Pell) or each campaign's own?        | **The world's.** This matches made people (Q-27) and makes the world feel consistent between campaigns. Persist generated profiles per world and install; reviewed profiles ship in bundles.                                                                                            |
| Q-137 | Should a person with a high temper who is threatened ever attack the hero or call the guard, or only refuse?          | **Only refuse for now.** Violence from a conversation belongs with encounters (`encounters.md`) as a later step.                                                                                                                                                                        |
| Q-138 | Do companions follow the same rules toward the hero?                                                                  | **No, but trust ≥ 50 must not mean unconditional obedience.** A trusted companion normally helps without transactional asks, but can still disagree, refuse requests that conflict with their values or boundaries, and react to mistreatment. Their temperament colours how they talk. |

---

## Acceptance principle

A successful implementation should make the player think:

- Pell is not a kiosk that dispenses clues. He is a person who happens to run a kiosk.
- Oren is not a quest-step vending machine. He is a trader who recognizes a referral but still expects payment.
- Tamsin is not a forensic tool. She is curious, proud of her craft and careful about her own safety.
- Nadi and Juno have reasons for what they offer and what they withhold.
- The next step in the story emerges from what people choose to do, not from every person automatically pointing the hero toward it.

The player should be able to understand why an NPC helped, asked for something or refused. The model makes that response feel human; deterministic simulation makes sure it actually happened.

## **The most important changes to carry into implementation**

Three points are especially important:

1. **Do not let&#x20;**`serves_them`**&#x20;automatically mean&#x20;**`gives`**.** It should increase willingness. Tamsin's curiosity is a motivation, not permission to ignore her identity condition.
2. **Treat asks as real persisted state.** Stable IDs, frozen terms, explicit expiry, verified favour conditions and atomic transactions prevent exploits and save/load inconsistencies.
3. **Do not gate every conversation step indiscriminately.** Gate steps where the NPC must provide information, perform work, grant access or transfer something. Merely recording that the hero spoke to someone should not necessarily become a negotiation.

I would make those three points non-negotiable before implementation. The rest can be refined as the mechanic is built.
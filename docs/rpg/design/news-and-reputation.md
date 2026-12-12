# News and reputation: how word travels, and what the world has heard of the hero

Status: **fifth draft, 2026-12-12; forwarded reviews 1 and 2 taken; agent-reviewed against `main`'s code in 4
rounds, the third and fourth SATISFIED, every finding of the fourth taken; ready for owner decisions; not built.** The owner
raised it on 2026-12-11: "ive been thinking about news and rumor system. how news/rumors/reputation spreads", and
asked for this note after a first sketch in conversation.

It covers:

- **word:** one record for something that happened and is talked about, whoever did it;
- **transmissions:** each occasion on which word enters circulation somewhere, with where it goes and on which day
  it arrives, decided once;
- **hearing:** what the people of a place know, and how the hero hears it, with its age;
- **telling changes it:** how a story blurs as it travels, while its truth is kept;
- **reputation:** what each place has heard of the hero, read from the word that has reached it;
- **the hero's hand in it:** claiming, boasting, denying, lying and carrying word, and silence bought through
  crime's own rules.

**The heart of it is one way for word to travel.** Crime, family, politics, brokers and goals' beats each need word
to move from one town to another. Today each does it its own way, or not at all. This note gives them one rule to
call, and gives the hero's deeds a way to be heard of where the hero has never been.

Every number is a first value for the playthrough suite to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-11):** word records, travel fixed at the event, telling by distance, reputation as a
  reading, the hero's tales, the world's word; its questions were numbered Q-403 to Q-422.
- **Renumbered (2026-12-11).** The family plan took Q-403 to Q-407, so this note's questions are Q-408 to Q-430.
  The family plan has since taken Q-431; this draft adds no new number.
- **Forwarded review round 1 (2026-12-11): "strong architectural direction; advance to another draft rather than
  rethink it".** The second draft took it: a word is an event and a transmission an occasion of telling; travel
  over open routes, none without a path; canonical events; lies counted until exposed; facts by the telling's band;
  hearing the best telling; the example's numbers; hush by the clock.
- **Agent review round 1, against `main`'s code (2026-12-11): not satisfied, 8 high and 7 normal findings.** Every
  finding was checked on `main` and holds. This draft takes each:

| Finding | Where it is answered |
|---|---|
| **High:** "one maker reading committed changes" can't see sources made in a tick, the game master's fold, or a beat heard in its own step; the brokers' floor talk was missing | one module, `rules/word/records.py`, with helpers that every source calls where it calls `spread` today, and hears through as today; the word's consequence step makes only the hero's deeds; its tick makes what is due by day (sections 3, 13); the brokers' floor talk listed (sections 0, 10) |
| **High:** a fight doesn't kill on `main`; wayside strangers are gone before memory; a deed on a road has no settlement | a fight won is `defeated`, and `killed` waits for a death change with a killer; witnesses read before `settle_wayside`, from who was present, wayside strangers included; a deed away from a settlement released at the nearest one, the days later its witnesses would get there (section 3); Q-410 revised |
| **High:** the example's arithmetic contradicts the rules | the example rebuilt from the rules (sections 1, 7), its numbers in the gates |
| **High:** "the same test the caravans use" is false | one graph (the world's places and routes) and one predicate: `travel_graph.road_open` (flags, season) and the route's `status`; creature danger doesn't stop talk (section 4); Q-412 revised |
| **High:** crime already owns keeping witnesses quiet (`quiet`, `hush`, `HushSettled`) | silence is crime's: an offence's word is held until crime's noticers have decided, and struck only when none will report; no second hush (section 9); Q-422 revised |
| **High:** a denial is exposed the moment it is told | a denial is its own transmission, exposed only by a later telling of the word it denies (sections 7, 9) |
| **High:** dropping old word un-exposes lies | word a lie contradicts, word the hero heard and word about the hero are kept (section 13); Q-425 revised |
| **High:** force moves have no place, show on the story card at once, and would stall quests | force moves keep today's pacing, released at the hero's settlement and known at once, and then travel outward like any word (section 10); Q-423 revised |
| **Normal:** crime's notice: `goods.known_at`, the case's place, places outside settlements, later settlements, the upgrade | the notice stored per case from its place when the case becomes known, read by `open_offences` and `goods.known_at`, a later settlement reading the messengers' days; existing cases keep today's figures at the upgrade (section 4) |
| **Normal:** family's news needs a fallback without a path | `arrival_days(…, messengers=True)` for the law and for family (section 4); Q-430 revised |
| **Normal:** the true actor and public naming were mixed | `actor` is the truth, always; naming is on transmissions; a word never changes after it is made, and `WordNamed` is gone (sections 3, 4) |
| **Normal:** made-up deeds were unbounded | a closed act, an existing subject, a weight by code; exposure where the subject's home hears it (sections 7, 9); Q-419, Q-428 revised |
| **Normal:** `knows_hero_name` read true by fame breaks Q-128 | a separate reader, `recognizes`, apart from the names list (section 7); Q-416 revised |
| **Normal:** section 13 incomplete | crime's notice key and change, `WordHeard`'s journal write, `FactLearned` listed (section 13) |
| **Normal:** fame's weight and band from different transmissions; divisors | both from one transmission, the settlement's best; bands and reach from the days after any divisor (sections 4, 5, 7) |
| **Minor:** politics' renown, a gift's key, `spared` | politics' renown kept its own tally (sections 0, 7); keys deduplicated by the maker; `spared` from `YieldedSettled` (section 3) |
- **Agent review round 2, against `main` (2026-12-11): not satisfied, 4 high and 3 normal findings; 13 of round 1's
  15 resolved.** Each was checked on `main` and holds, and each is taken:

| Finding | Where it is answered |
|---|---|
| **High:** a deed step first in `turn_consequences` can't see the deeds later steps make (a quest done, a foe let go, a promise settled) | who was present is read before the steps; the deed step runs last, after `broker_outcomes`; a quest's witness is its giver (section 3); Q-410 revised |
| **High:** a denial spreads the deed it denies | a denial reaches only where the word already has, is never a best telling, and only halves the count (sections 4, 7, 9) |
| **High:** crime's noticers don't work as described: every decision is made at the act, the victim of an open attack decides nothing | word asks crime one predicate, `report_due`; held only while a hush or an `ask_back` is open; no victim special case; an offence with no noticers makes no word until found (section 9); Q-422 revised |
| **High:** a struck or unseen offence found later collides on its key; an unseen death made two words | crime's discovery adds a `found` transmission to the existing word; a killing's discovery uses `death:<person>`; an unseen death is word only when found (sections 3, 4, 9) |
| **Normal:** the word tick can't see the law tick's changes in the same turn | it is given them as `pending`, as `discover` is (section 13) |
| **Normal:** `road_open` edges from `travel_graph_for_state` merge parallel routes and drop `status` | one `TravelEdge` per `world_model.routes` row, with its `closed_in` and flags, `status` from the same row (section 4) |
| **Normal:** crime's notice needs a base day per reader | stored as relative days; `open_offences` adds the identification's day, `goods.known_at` the `known_day` (section 4); Q-409 revised |
| **Minor:** a force move away from a settlement; the watchman would arrest | the nearest settlement by open path (section 10); a porter in section 1 |
- **Agent review round 3, against `main` (2026-12-11): SATISFIED.** Every round-2 finding resolved, no leftover text
  from earlier drafts. Its three normal and two minor findings are taken: `report_due` stated as a new public crime
  function replacing the restitution rule's private test, reading a paid hush, the owner and an identification at the
  act (section 9); a body no law recorded found by the word's tick (section 3); an `ask_back` met after the hold
  accepted as word already out (section 9); a struck killing, which can't happen under a law, replaced in the gates by
  an unseen one found; who was present read at the resolution's minute (section 3).
- **Forwarded review round 2, of the third draft (2026-12-12): "architecture approved; keep this draft as the
  baseline; make six corrections before implementation".** Every finding is taken in this fourth draft:

| Finding | Where it is answered |
|---|---|
| **Critical:** the best transmission decides naming, so a later named claim can lose to an earlier unnamed telling; the hero's heard record the same | a settlement's telling has a detail (its best transmission) and a naming (any transmission naming the actor at a band that keeps names); the hero's heard record keeps `named`, and a name is a better telling (sections 5, 6); Q-413, Q-424 revised |
| **Critical:** lies are exposed settlement by settlement, but stored for one | `exposed: {lie: {settlement: day}}`; one `lied` word per lie, with a transmission from each place that exposed it on its own evidence (sections 7, 13); Q-428 revised |
| **Important:** exposure must not use truth the world doesn't have | a false claim is exposed where its deed happened only if its witnesses saw the actor; a made-up deed at its subject's home only where the world's state contradicts it (section 7); Q-428 revised |
| **Travel:** 0 days within a settlement vs at least 1; a settlement of several places; a means of word's coverage | 0 within, at least 1 elsewhere, the divisor on positive days only; the least over a settlement's places; a means has a divisor and a coverage, world-wide or a network (sections 4, 12); Q-412 revised |
| **Upgrade:** a rumour held at several settlements has several origins | one day-0 transmission per settlement that held a copy (section 15) |
| **Exploit:** repeated lies and stacked boasts and criers | one word per story (`claim:<word>`, `tale:<act>:<subject>`), a repeat refused where it has arrived; boasts and criers once per word and settlement, never more than 1 over the release, nor above 5 (sections 3, 4, 9); Q-419, Q-421 revised |
| **Example:** the Millbrook witnesses must know the hero's name; the wolves must be a fight | the hero gives their name; the wolves are a fight won (section 1) |
| **`told_at` vs shared knowledge** | `told_at` sets where word starts and where the hero hears it by being there; arrival is settlement-wide (section 10); Q-424 revised |
| **Keys must name occurrences** | a source that can recur keys by its day (section 3); Q-410 revised |
| **Reputation only from the hero's own deeds** | words whose `actor` is the hero, never only its subject (section 7); Q-414 revised |
| **Fading with several transmissions** | from the current telling's arrival, restarted only by a better telling (section 7); Q-415 revised |
| **Witnesses counted once** | a set of ids, each person once (section 3) |
- **Agent review round 4, of the fourth draft against `main` (2026-12-12): SATISFIED, no high findings; 10 normal
  and 6 minor, each checked on `main` or in the draft and taken in this fifth draft:**

| Finding | Where it is answered |
|---|---|
| **Normal:** reputation reads words whose `actor` is the hero, but a lie's true actor isn't the hero, so a believed lie would never count | a lie's `actor` is the hero, who it says did it; its falsehood is kept by `true: false` and `contradicts` (sections 3, 7) |
| **Normal:** a failed check released the `lied` word without an exposure, and a failed lie could be retried | a failed check is an exposure on the settlement's own evidence, stored; a lie is refused where it is exposed (sections 7, 9) |
| **Normal:** a denial had no key of its own, and denying the hero's own lie collided with the lie's | only a true word can be denied; a denial's `lied` word is `lie:deny:<word>`, its exposures under `deny:<word>` (sections 3, 9, 13) |
| **Normal:** with naming from any transmission, a denial could spread the hero's name | `named` stated for each kind; a denial never names (section 4) |
| **Normal:** two clock rules for fading once detail and naming were apart | from the later of the current band's and the name's first arrival; added weight never restarts it (section 7); Q-415 |
| **Normal:** "the world's state contradicts it" named state `main` doesn't keep (a person "free", memories as proof) | a person subject alive; a boss by the bestiary's `beaten` count, a region master by `ecology.master_beaten`; memories aren't evidence (section 7); Q-428 |
| **Normal:** a made-up deed that is in fact true | refused as a tale where the world's record shows it, and told as it happened: a carry, a claim, or a true word of the hero's for a deed only the party saw (sections 3, 9) |
| **Normal:** the `lied` word reached 2 days while the wyrm tale reached 10 | a `lied` word takes the weight of the lie it exposes, at least 2 (sections 3, 7); Q-428 |
| **Normal:** a settlement is `land.settlement`'s unit: a town, or one cyber district, never a city of districts | defined; two districts of one city at least a day apart, even under a feed (section 4); Q-412 |
| **Normal:** sources, tales and people at places outside any settlement; the upgrade's "kept exactly" | a source's place outside one released at the nearest by open path; a person there shares their home settlement's word; tales only in a settlement; the upgrade at settlement grain (sections 4, 6, 9, 10, 15) |
| **Minor:** no kind for a lie told again or the `lied` word's later transmissions; their naming | `retold` and `exposed` kinds, both named (section 4) |
| **Minor:** `boasts` didn't cover criers or a failed boast; the cap without a release | `tried`: one boast per word and settlement, passed or failed; criers read from transmissions; the cap from the word's first transmission (sections 4, 9, 13) |
| **Minor:** the `heard` record's two bests | band and naming kept apart, the latest improvement's day and place; a carry's naming from it; the upgrade's values (sections 4, 6, 15) |
| **Minor:** a false claim's place for a deed away from a settlement; `identified` naming others | the deed's release settlement; identifying others waits for their crimes (section 7) |
| **Minor:** `arrival_days`' origin may be a place or a settlement | either, a settlement starting from all its places (section 4) |
| **Minor:** the crier's and the means' divisors | the means first, then the crier, each rounded up, at least 1 (sections 4, 9) |


**Decided:** none yet. **Open:** Q-408 to Q-430, with recommendations (section 14).

## 0. Why: what the engine has today

- **Rumours** (`rules/rumours.py`, routines.md, EV-4) are campaign state: `world.active_rumors`, one row per place,
  `rumour_id@place` (`RumourSpread`). `spread()` writes a copy to every place it is given **at once**. Nothing
  travels and nothing ages. The hero hears a rumour from someone of its place asked for news (`NEWS`, two at a time,
  `TOLD_AT_ONCE`), for a price (`economy/trade.py`, `paid_information`), or by being there. Hearing one copy marks
  every copy heard (`RumourHeard`) and makes the facts its beat set known (`FactLearned`).
- **Where rumours come from today,** each calling `spread` itself:
  - a person reaching a goal's beat, at the beat's places, heard in the same step when the hero is there
    (`routines.py:286-308`);
  - the game master, at one place (`rumours.fold_rumour`), within the day's limit;
  - an area's rumour entry, at the area's places (`inventions.py:347-380`);
  - a main-story force move, **at the hero's location**, with its fact set `known` at once (`arc/clock.py:290-291`),
    shown on the story card (`arc/view.py:45-46`) and told to the narrator (`arc/view.py:134`) at once;
  - a crime nobody saw, found later in the law's tick: an anonymous incident, "nobody saw who", at its settlement's
    places (`crime/discover.py:96`);
  - a broker's floor, talking of a pressure or master the board will soon list (`brokers/board.py:303-326`).
- **Crime's "word travels"** (`crime/law.py:198`, `word_days`): known at the law's other places after the route's
  days from the case's place (at least 1; 3 with no route). It is **worked out each time it is read**, from every
  route, open or not (`route_minutes`, `law.py:156-180`), and nothing is stored per town. It has two callers:
  `open_offences` (`law.py:242`) and stolen goods' `known_at` (`crime/goods.py:40-50`), from the case's `known_day`.
- **Crime already keeps witnesses quiet** (crime-and-law.md, the noticers' table): a noticer who trusts the hero or
  trades outside the law decides `quiet`; a greedy one asks for hush money (`hush`), `quiet` once paid
  (`HushSettled`), a report if unpaid by the end of the day; a theft's victim may ask for it back, let it go or report
  it; in an attack or a finishing done in the open, the victim decides nothing (`crime/acts.py:28-41`). Every
  decision is made at the act; only carrying it out waits (`crime/tick.py:50-70`). A struck-quiet break-in is still
  found later by the household (`crime/discover.py`).
- **Routes close** on `main`: the one road check, `travel_graph.road_open` (`world/travel_graph.py:133-145`,
  weather-and-seasons.md 2.9), reads the world's flags and a route's `closed_in` seasons; a route's `status` can close
  it (`economy/routes.py:141`); the economy's own route conditions add creature danger for caravans.
- **Fights don't kill.** Only `PersonFinished` (finishing someone who yielded, Q-182) and `CompanionDied` set a
  person `dead` (`reducer.py:1245-1250, 1317-1321`). A foe beaten in a fight is beaten, not dead. Letting a yielded
  foe go is `YieldedSettled(finished=False)`.
- **Wayside strangers** leave the world first thing in a turn's consequences, "so its strangers who leave the world
  are gone before anyone remembers anything" (`session/turn/run.py:183`, `rules/wayside.py`).
- **The family plan** (family.md, section 5, uncommitted) fixes each relative's due day once, at the event.
- **People's memory** (`rules/people_memory.py`, memory.md) keeps what each person **saw**. Nothing fades (Q-70).
  Nobody is ever **told**: party.md (section 10) left "being told" to the rumours rule as later work.
- **The hero's name** is known only to those who heard it (`dialogue.knows_hero_name`, `dialogue/names.py:27-30`,
  Q-128); `hears_hero_name` (`names.py:81`) records a new hearer.
- **Reputation is in five places, none of them about what people have heard:** standing with a group
  (`StandingChanged`); crime's warrant; each broker's renown (`broker_book`, `RenownChanged`); the family plan's kin
  regard; and the politics plan's renown, a political tally of battles won, pressures ended and masters slain
  (politics.md, the influence table).
- **Willingness** (`dialogue/disposition.py`) reads trust, standing, goals, interests, shields, pressure, a referral
  (+3) and the hero's manner. Nothing in it says "I've heard of you".
- **The old social simulation** (`world/social/rumor_system.py`, `reputation_graph.py`, `rumor_from_conversations.py`,
  `foundation/sandbox/rumor_feedback.py`) is called only by the creator's world previews. This note doesn't build
  on it.

What is missing is the trope: a deed done in one town is talked about in the next a few days later, a little
wrong; a hero becomes known, for good or ill, in places they have never been; and the player can shape the story
people tell.

## 1. What the player experiences

**A deed travels.** The hero has spent two weeks around Millbrook, giving their name to the millers and the reeve:
they fought a wolf pack off the mill in front of the millers and won, and did a quest each for the miller and the
reeve. Then the Red Hand, a bandit chief, rides into the
market, and the hero beats him in front of half the town. That evening the inn talks of nothing else, and from then
on Millbrook knows the hero on sight: the smith calls them by name. Two days later, in Ashford, nobody knows the
hero's face, but when they give their name, a stranger at the well says "you're the one who beat the Red Hand".
Five days out, in the hill towns, it is "a tall one in a grey cloak beat the Red Hand and a dozen of his men". Ten
days away, it is "someone beat a brigand chief in the lowlands". The hero never told anyone.

**News arrives late** (when war is built). In the city, the hero asks a dockhand what's new. "The baron's levy
marched on Hollin, four days ago." The journal says when it happened and when the hero heard it. By the time the
hero gets there, the people of Hollin tell it properly: whose banners, how many, the gate they took. The journal's
entry fills in.

**The same deed, judged differently.** In Ashford, the hero's name makes a hard old trapper warm and a priest of the
road shrine cool.

**Claiming a deed.** Nobody saw who burned the slaver's barge. A week later, in a tavern, the hero says it was
them. From that tavern, word of the barge now carries the hero's name, and it reaches the slaver's friends too.

**A lie, celebrated and found out.** The hero tells a hall in the capital that they slew the wyrm of Kessel Fen. The
wyrm lives, but the deceive check passes, and the capital and the towns its word reaches toast a wyrm-slayer. Then
the tale reaches the fen villages, who see the wyrm every week. Their word that the hero is a liar reaches the
capital days later, and the hall turns. The hill towns, which neither has reached, still believe it.

**Silence bought.** The hero breaks into a warehouse at night, and two people see. The dockhand trusts the hero and
says nothing. The porter wants a cut; the hero pays before the day is out. Nobody reports it, so the town never
hears who did it, though both remember. When the owner finds the forced lock next morning, the town talks of
"someone" breaking in.

**A crier.** A hero running for the guildmaster's seat pays the town crier to carry word of the plague ward they
paid for. It reaches the outlying villages in half the usual time.

Across every world:

- **Word travels at the speed of the road,** over routes that are open, and never by magic unless the world has the
  means.
- **The truth is kept.** What people tell can blur and grow; the engine always knows what happened.
- **A place knows what has reached it,** and nothing that hasn't.
- **Reputation is what a place has heard,** read from that word, never a hidden number that moves on its own.
- **People judge what they hear by their own values.**
- **The model phrases word; code decides** what happened, who heard, when, and what it means to them.

## 2. Principles

- **A word is an event; a transmission is an occasion of it being told somewhere** (Q-408). A word is fixed when it
  is made and never changes. Each transmission (its release, an identification, a carrier, a claim, a boast, a
  crier, a denial) has its own origin, day, weight, naming and reach.
- **One maker.** Every word is made by one module, `rules/word/records.py`, whoever calls it (section 13).
- **Word moves between settlements, not between people.** Everyone in a settlement shares what has reached it. Only
  three paths are person by person: witnesses (people's memory), kin (family.md) and the party.
- **Decided once, when it is told** (Q-409). A transmission's arrivals are worked out when it starts, from the routes
  open then, and stored. Nothing recomputes them.
- **Truth kept, telling derived.** What a place tells is derived from the word by code (section 5). The model is
  never asked to invent a version.
- **Read, never written** (Q-414). Reputation is worked out from the word that has arrived. It writes no trust, no
  standing, no renown, and no names list. Each stays with its owner and nothing is counted twice.
- **Someone else's mind.** How a person takes what they heard follows their profile (real-people.md).
- **Witnessed or found, or not at all.** A deed nobody saw and nobody found makes no word.
- **One owner per mechanic.** Silence is crime's; kin news is family's; memories are people's memory's; force moves'
  pacing is the main story's.
- **No secrets.** Word never carries a secret (`consequences.names_a_secret_here`), and a speaker's secrets are
  never sent to the model.
- **No world's content in the engine (AL021).** Word's acts, traits and fame levels are engine words; a world names
  them in its own words (section 12).
- **Seeded and by day.** Rolls are `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`. Every daily
  step is keyed by its day, so it moves onto politics' day scheduler unchanged when that is built.
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`.

## 3. Word: the event

**A word** is one thing that happened and is talked about. Its fields are fixed when it is made:

| Field | Meaning |
|---|---|
| `id` | its event key (below): one event, one word |
| `act` | what happened, from a closed list (below), or `told` for word that is only a line (a beat's, the game master's) |
| `actor` | **who truly did it**: `hero`, a person's id, a group's id, a creature kind, or empty when no one did. Whether a telling names them is the transmission's (section 4). For a lie (section 9), `hero`, who the lie says did it; that it is false is kept by `true` and `contradicts` |
| `subject` | the person, group, creature or place it happened to, if any |
| `place`, `settlement`, `day`, `minute` | where and when it happened; `settlement` empty for a place outside any |
| `base_weight` | how notable the act is, from the acts table |
| `witnesses` | the people outside the party who saw it (below): a set of ids, each person once, for its weight and for crime |
| `described` | the actor's description from their look record (looks.md), for tellings that don't name them |
| `true` | false for a lie (section 9) |
| `contradicts` | for a lie: the word whose truth it denies, if one exists |
| `home` | for a lie about a subject: the subject's home settlement (section 7) |
| `source` | `seen`, `found`, `beat`, `game_master`, `area`, `arc`, `crime`, `broker`, `politics`, `family`, `hero` |
| `text` | a line an author or the game master wrote, when there is one |
| `facts` | the facts it can make known, each with the band it survives to (section 5) |
| `transmissions` | the occasions it was told (section 4) |

A word never changes after it is made. New tellings are new transmissions.

**A key names an occurrence, not a definition.** Where a source can happen again (a repeatable quest, the same
rumour from the game master another day, a floor's talk of a pressure that returns), its key carries the day, and
a count within the day where needed. The maker's refusal of a key it already has only ever stops the same
occurrence twice, never a new one.

**Canonical events** (Q-410). Each event has one key, made from its source. The maker refuses a key it already has
(the reducer's refusal of a duplicate `WordMade` is a guard, never met in play):

| Event | Key | Act |
|---|---|---|
| a person dies, by any of `DEATH_CHANGES` (family.md, 5) | `death:<person>` | `finished` for `PersonFinished`; `killed` when a death change names its killer; `died` otherwise |
| a yielded foe let go | `spared:<person>:<day>` | `spared`, from `YieldedSettled(finished=False)` |
| a theft, a break-in, a trespass | crime's incident, `crime:<incident>` | `robbed`, or `offence` for one with no other act |
| a fight won | `fight:<combat id>` | `defeated` |
| an attack on someone who didn't start it | `attack:<combat id>:<person>` | `attacked` |
| a quest of a person's done | `quest:<quest id>:<day>` | `helped` |
| a promise settled | `promise:<memory id>` | `kept_word` or `broke_word` |
| a gift, alms, a paid feast | `gave:<subject>:<minute>:<n>`, `n` counting within the minute | `gave` |
| a false claim (section 9) | `claim:<word id>`: one per word it contradicts | the act it claims |
| a made-up deed (section 9) | `tale:<act>:<subject>`: one per act and subject | its act |
| a lie found out | `lie:<word id>` | `lied` |
| a denial found out | `lie:deny:<word id>` | `lied` |
| a true deed only the party saw, told by the hero (section 9) | `own:<act>:<subject>` | its act |
| a world source | its own id, with the day where the source can recur: the beat's address, `arc:<thread>:<at>`, `gm:<stem>:<day>`, the area entry's id, `broker-floor:<broker>:<subject>:<day>`, `broker:<job>` | `told`, or the act it names |

A person dies once, so their death is one word, whoever caused it. A death nobody outside the party saw is word
only when it is found: by crime's discovery where a law recorded the act (section 9), and otherwise by the word's
tick, which finds a body no law recorded (a finishing in the wilds, outside any law, or of a lawful target) the way
discovery finds one, by the first person whose day brings them to the place awake. Family's kin news is family's and
doesn't wait for it. Crime's case for a killing refers to the death's
word, and family's news reads the same death. On `main` a fight beats its foes and kills none, so `killed` arises
only when a death change names a killer (politics' and war's, later); a fight won is `defeated`.

**The acts** (a closed list; a new one comes with its base weight and traits):

| Act | Base weight | Traits (section 7) |
|---|---|---|
| `killed` | 3 | `deadly` |
| `finished` | 3 | `deadly`, `cruel` |
| `spared` | 2 | `merciful` |
| `attacked` | 1 | `cruel` |
| `defeated` | 2; a boss 3; a region master 4 | `brave` |
| `robbed` | 1 | `outlaw` |
| `offence` | by severity, 1 to 3 | `outlaw` |
| `gave` | 1 | `generous` |
| `helped` | 2 | `helpful` |
| `kept_word`, `broke_word` | 1, 2 | `trustworthy`, `oathbreaker` |
| `lied` | 2, or the weight of the lie it exposes if more (section 7) | `liar` |
| `died` | 1 | |
| `wed`, `born` (family, when built) | 1 | |
| `took_office`, `lost_office`, `battle`, `siege` (politics and war, when built) | 3 to 5 | |
| `told` | its source's (section 10) | |

**The hero's deeds** (Q-410). Deeds are made by several consequence steps (`quest_progress` makes a quest done,
`let_go` a yielded foe let go, `witnessed` a promise settled), and the wayside strangers leave in the first one. So
the word's part of `turn_consequences` is two pieces:

- **before the steps,** who was present is read once, as `held_before` is read today: the people at the hero's
  place and awake at the resolution's minute (`routines.whereabouts`, so a rest after the deed doesn't change who
  saw it), and the strangers of a wayside encounter, while they are still in the world;
- **the last step,** after `broker_outcomes`, reads every change the turn has committed by then (the resolution's,
  the tick's and the earlier steps') for the deeds the acts table names, and makes word for each that someone
  outside the party saw.

**Who saw it:**

- an offence: crime's noticers (crime decides who notices, `ActCommitted.present`);
- a quest done (`helped`): its giver, wherever they are, as people's memory gives them its `QUEST_DONE`, and those
  present;
- a promise settled: the person it was made to, and those present;
- any other deed: those present.

Each person counts once, however many of these name them: the giver who is also present is one witness.

A deed seen only by the party makes no word. A crime found later is made by crime's tick, through the maker
(section 10). Rules that don't exist yet (healing another, a rescue) make word when they are built.

**Away from a settlement** (Q-410). A deed on a road or in the wilds is released at the nearest settlement by open
path from its place (ties by id), on the day its witnesses would get there: the release day plus that path's days,
at least 1. A deed with no settlement within reach of its weight makes no word beyond its witnesses' memories.

**Named or described** (Q-411). A deed's release names the hero when, at the deed:

- a witness already knew the hero's name (`knows_hero_name`), or
- the hero is `known` or `famous` at the release's settlement (section 7), or
- the hero gave their name there (`dialogue/names.py`).

Otherwise the release describes them. Word that names no one counts toward no one's reputation; a later
transmission can name the hero (an identification, a claim).

## 4. Transmissions and travel

**A transmission** is one occasion on which a word enters circulation at a settlement:

| Field | Meaning |
|---|---|
| `kind` | `release`, `found` (crime's discovery of a struck or unseen offence), `identified` (the law names the actor), `carried` (the hero passes it on), `claimed`, `boasted`, `crier`, `denied`, `retold` (the hero tells their own lie again in a new settlement), `exposed` (a `lied` word from a further settlement that exposed the lie on its own evidence) |
| `origin`, `day` | the settlement it starts from, and the day it starts |
| `weight` | how far it can go |
| `named` | whether it names the actor: a release by section 3's rule; `found` never; `identified`, `claimed`, `boasted`, `retold`, a lie's release and every `lied` word's transmission always; `carried` as the hero heard it (`heard`'s `named`); `crier` as this settlement's naming; `denied` never, so a denial puts no name anywhere |
| `start_band` | the best telling it can give (section 5): `here` for the release and for what the hero did; the hero's best heard band for word the hero only heard; the settlement's telling for a crier |
| `teller` | `world`, `hero`, the law, or the crier's person |
| `reach` | `{settlement: day}`: where it arrives, and when |

A word's age is always from its event's day. A transmission's distance is always from its own origin. So word of
the Red Hand that the hero tells in a far town on day 17 is told there as fresh as the hero has it, and as seven
days old.

**Weight**, for a release: the act's `base_weight`, then

- +1 when its subject is notable (an officeholder, a broker's keeper, a boss, a world person with a title, a person
  marked `notable`), **unless the base weight already counts it** (`defeated` a boss or a region master);
- +1 when five or more people saw it; −1 when only one did;
- clamped to 1 to 5.

A found, carried, claimed, identified, denied or retold transmission has the release's weight (a found one, the
act's base weight and notability, since no one saw it), and an `exposed` one its `lied` word's; a boast and a crier
add 1, never more than 1 over the weight of the word's first transmission (its release, or its `found` one for an
offence re-released when found) however many there are, and never above 5 (section 9).

**A denial is not a telling.** A `denied` transmission arrives only at settlements the denied word has already
reached by the denial's arrival day there; it never carries the word anywhere new, and it is never a settlement's
best telling. It only halves the word's count where it has arrived (section 7). A source's word (section 10) has its source's weight.

**Reach by weight** (Q-412): how far a transmission goes, in days of travel from its origin.

| Weight | Reach | Like |
|---|---|---|
| 1 | its own settlement | a brawl, a gift, a small quest |
| 2 | 2 days | a bandit beaten, a known quest done |
| 3 | 5 days | a pack driven off before a crowd, a boss beaten |
| 4 | 10 days | a boss beaten before a crowd, a region master beaten |
| 5 | 30 days | a battle, a coronation, a dragon slain |

**Arrival** (Q-412). `arrival_days(simulation, origin, minute, *, messengers=False)`, the one function, replaces
crime's `word_days`. It answers, for every settlement, how many days word takes from `origin`, a place or a
settlement (a settlement starts from all its places at once):

- **a settlement** is the unit `land.settlement` names (`world/map_atlas.place_fields`, from
  `population_unit.unit_at`): a town with the buildings it hosts, or, in a cyber atlas, one urban district; a place
  in none (a road, a ruin, a wild site) is its own. Crime and the brokers read it the same way
  (`settlement_of(place) or place`). So two districts of one city are two settlements, at least a day apart, even
  under a world-wide feed (Q-412);
- **the graph** is the world's places and routes, as `route_minutes` walks them today: one edge per
  `world_model.routes` row, by its own `travel_time` in minutes, parallel routes kept apart (not the travel graph
  `travel_graph_for_state` builds, which merges parallel routes, rounds to hours and drops the row's id and
  `status`); a settlement's days are the least over all its places (a town's gates, docks and the buildings it hosts);
- **a route is open** when the one road check, `travel_graph.road_open(edge, simulation, minute)`, finds it open
  (the world's flags; a `closed_in` season), on a `TravelEdge` built from that row with its `closed_in` and flag
  fields, and the row's `status` isn't one the economy reads as closed. Creature danger slows caravans, not talk;
- **days:** 0 within the origin settlement. For any other settlement, the quickest open path's minutes ÷ a day's
  minutes, rounded up, at least 1; then, where the world's **means of word** (messenger birds, a telegraph, a
  newsfeed) covers both settlements (section 12), divided by its divisor, rounded up, at least 1, and a crier's halving
  (section 9) after it, rounded the same way. A means whose
  coverage bypasses routes also joins covered settlements no open path joins, at 1 day;
- **no open path, no arrival.** Word doesn't cross mountains, seas or a blockade by itself;
- **`messengers=True`** (the law's notice, family's news) gives `NO_ROUTE_DAYS` (3) where no open path joins the
  two (Q-430).

**Reach and arrival together:** a transmission arrives at each settlement whose days (after any divisor) are within
its reach, on its `day` plus those days. Its `reach` is worked out once, by whichever step starts it, reading the
clock and the routes at that moment, and stored. A road closed later doesn't delay what is on its way; a road
opened later doesn't hurry it; a settlement the world gains later is outside every reach already stored.

**When a release starts:**

- a deed that crime treats as an offence is **held** while crime's answer to "will anyone report it?" can still
  change (section 9), at the day's turn-over at the latest;
- any other deed is released at once, in the consequence step that makes it (or on the day its witnesses reach the
  nearest settlement, section 3);
- a source's word is released when the source makes it (section 10).

**Crime's notice** (Q-409, Q-430). The law's own word to its places stays crime's, and moves onto stored days:

- when a case first becomes known (found, or identified), crime stores on the case its **notice**:
  `{place of the law: days}`, **days counted from whichever day a reader starts from**, for each of the law's
  settlements and each place of the law outside one, worked out once by `arrival_days(…, messengers=True)` from the
  case's `place_id`;
- each reader adds its own base day, as today: `open_offences(known_at=…)` from the identification's day,
  `goods.known_at` from the case's `known_day`. An anonymous incident identified days later is known elsewhere from
  the identification, not at once;
- a place of the law that isn't in the notice (a settlement the world gained later) reads `NO_ROUTE_DAYS`;
- an identification also makes an `identified` transmission of the act's word for the public, named, from the case's
  settlement;
- crime-and-law.md's "nothing is stored per town" is amended with this step.

Two things change for crime: a road closed after a case is known no longer delays the law's word, and a road closed
before it does. The upgrade keeps existing cases' figures (section 15).

**Family's news to kin** (family.md, section 5) keeps its own records, person by person, and works out its due days
with `arrival_days(…, messengers=True)`, so every death is heard, as family.md requires.

## 5. Telling changes it

What a settlement tells of a word is derived from the word by its **band**. For each transmission that has reached
it, the band is the worse of the transmission's `start_band` and its distance band (its days, after any divisor, from
the transmission's origin):

| Band | Days | What is told |
|---|---|---|
| `here` | 0 | as it happened; the actor named if the transmission is |
| `near` | 1 to 2 | as it happened; a named actor's name kept |
| `far` | 3 to 9 | the actor described, unless the hero is `known` there (below); numbers one step bigger on the ladder (one, a couple, a few, a band, dozens, a host); the place by its region |
| `distant` | 10 and more | the act and its kind only: "someone beat a brigand chief in the lowlands" |

A word whose transmission names no one is told by what the public saw: a death as "found dead", a killing by an
unknown hand as "killed by someone", a deed with its actor's description.

**A settlement's telling** of a word has two parts, read from the transmissions that have reached it:

- **its detail**, from its **best** transmission: the best band, then the higher weight, then the earlier. It gives
  the band and the weight, for telling and for fame;
- **its naming:** the actor is named there if **any** transmission that has reached it names them at a band that
  keeps names (its own band there: `here` or `near`, or `far` and `distant` where the two-pass reading below allows),
  whichever transmission gives the detail. A claim that arrives after a fuller but unnamed telling names the hero
  without losing the detail; a named transmission that arrives `far` names no one unless the hero is `known` there.

**Naming far away, without a loop.** Whether a `far` or `distant` telling names the hero depends on the hero being
`known` there, and fame depends on named word. It is read in two passes: first, fame from the `here` and `near`
tellings only; then the `far` and `distant` tellings name the hero only if that first pass is `known` or better.

A seeded roll (`word:blur:<word>:<settlement>`) decides only whether a `far` telling grows (two in three) or stays as
it was. Everything else is fixed by the band.

**What a telling makes known** (Q-429). Each of a word's facts carries the worst band it survives to: by default
`near`. An author may set it (`told_to`). A telling makes known only the facts its band carries: a distant town hears
that someone beat a monster, not what it was, where its lair is, or how.

**The truth is kept** (Q-413). The narrator and the line writer are given the place's telling, marked as hearsay,
never the word behind it. The journal shows what the hero heard, where and when, and, once the hero has a `here`
telling or saw it, what happened.

## 6. Hearing

**A settlement's shared knowledge** (Q-424). A word is known in a settlement from its first arrival there. Anyone
**in** the settlement shares what has reached it, including someone who arrived after the word did; a person at a place in no settlement (a farm on the road, a ruin)
shares their home settlement's word, else the nearest settlement's by open path. Witnesses and
the subject know it from the event, as personal memory. People who travel don't carry word in this version: only
transmissions do.

**The hero hears** it as today:

- asked for news, a person tells the word that has reached their settlement whose telling there is better than the
  best the hero has heard, in band or in naming (or which the hero hasn't heard), the most notable first, then the newest, at most two
  (`TOLD_AT_ONCE`);
- information bought (`paid_information`) tells the same, by the seller's price;
- by being there when it happens: a source that makes word where the hero is hears it in the same step, through the
  maker, as `routines.advance` hears a beat's rumour today.

**The best telling heard.** For each word, the hero keeps the best band heard and whether they have heard who did
it, with where and when (`heard: {word: {band, named, day, settlement}}`): the band and the naming are two bests kept apart, so a named
`near` telling after an unnamed `here` one keeps `here` and adds the name; `day` and `settlement` are the latest
improvement's. A telling is better when its band is
better **or** it names the actor and the hero's didn't. Hearing a better one (`WordHeard`) updates the journal's
entry and makes known the facts its band carries (`FactLearned`, as `rumours.tell` does).

**With its age.** Word is told with when and where it happened, at the telling's band: "four days ago, at Hollin"
(`near`), "a week or so ago, in the south" (`far`). The journal keeps when it happened and when the hero heard it.

**People talk about the hero.** The line writer is told up to two words of the hero that have reached the speaker's
settlement, in that settlement's telling.

## 7. Reputation: what a place has heard of the hero

**A reading** (Q-414): `reputation(simulation, settlement, day)` works out, from the words whose `actor` is the hero
(true words and believed lies alike, section 3; never words where the hero is only the subject: an attack on the
hero makes no one think the hero cruel) and which
are named in that settlement (section 5), each word once:

- **fame**, 0 to 100: each word counts its best transmission's weight × 4 × its band's share (`here` 1, `near` 0.75,
  `far` 0.5, `distant` 0.25) × its fading (below), the sum capped at 100;
- **known for**: up to three traits, each the sum of the fame of the words that give it (the acts table,
  section 3), the strongest first, shown when at least 8 **and the hero is at least `heard_of` there**.

| Fame | Level | Means |
|---|---|---|
| under 10 | `unknown` | a stranger |
| 10 to 29 | `heard_of` | "you're the one who…", once the hero is named |
| 30 to 59 | `known` | known on sight |
| 60 and over | `famous` | talked of in every inn |

**One deed rarely makes anyone known.** Section 1, by the rules as written:

| Word | Weight | Millbrook (`here`) | Ashford, 2 days (`near`) | the hill towns, 5 days (`far`) |
|---|---|---|---|---|
| the Red Hand beaten before a crowd: `defeated` a boss 3, five or more saw it +1 | 4 (10 days) | 16 | 12 | 8 |
| the wolves driven off before the millers: `defeated` 2, five or more +1 | 3 (5 days) | 12 | 9 | 6 |
| the miller's quest: `helped` 2, one saw it −1 | 1 (Millbrook only) | 4 | | |
| the reeve's quest: the same | 1 | 4 | | |
| **fame** | | **36: `known`** | **21: `heard_of`, named** | **0: `unknown`. Its two `far` tellings (8 and 6) would name the hero only if the first pass were `known`; it is 0, so they describe the hero and count for no one** |

Ten days out, only the Red Hand reaches, `distant`: the act, not the hero.

**The traits** are a closed list: `brave`, `deadly`, `cruel`, `merciful`, `outlaw`, `generous`, `helpful`,
`trustworthy`, `oathbreaker`, `liar`.

**Fame fades** (Q-415). Each word's share halves every 90 days, counted from the later of two days there: the first
arrival of a transmission at the word's current best band, and the first arrival of one naming the hero; until it is
under a tenth, then it counts no more. So the clock restarts only when the telling improves (a better band, or a name
newly known); a repeat, or a boast or crier that only adds weight, refreshes nothing. A person's own memories don't fade (Q-70).

**Lies and reputation** (Q-428). A lie counts like true word until it is found out, settlement by settlement:

1. a believed lie counts where it has arrived, as if it were true;
2. it is **exposed** in a settlement from the earliest of:
   - **for a false claim:** the claim's arrival at the deed's settlement (its release's, for a deed away from one),
     **only if the deed had witnesses who saw its actor** (they know who they saw; a deed nobody saw, only found,
     gives no one there grounds to doubt the claim); and the arrival of an `identified` transmission naming the true
     actor (on `main` the law records only the hero's acts, so this waits for others' crimes);
   - **for a made-up deed:** its arrival at its subject's **home** (`home`: where the person lives; a boss's or
     region master's region's settlements, from `ecology.master_region` or the definition's regions; the place
     itself), **only where the world's state there contradicts it**:
     - a person subject who is alive: the deed is made up (section 9 refuses a tale the world's record shows true),
       so the person knows it didn't happen, and the people around them hear it from them;
     - a region master said defeated whose `ecology.master_beaten` is false, or a boss whose bestiary `beaten` count
       is 0;
     - nothing else: a made-up deed about a group, a place, a creature kind with no beaten record, or a dead subject
       isn't exposed at home. People's memories aren't evidence: they are capped, so a missing one proves nothing.

     Those people know the wyrm still lives because it does;
   - **a failed check:** the settlement where the hero told the lie and failed (section 9), that day;
   - **for both:** the arrival there of the `lied` word about it (point 3);
3. there is **one** `lied` word per lie (`lie:<word>`), named, made on the lie's first exposure anywhere and released
   from that settlement. Its weight is the lie's, at least 2, so the truth can go as far as the lie did. On each later
   day the lie is exposed in another settlement on its own evidence (the first three triggers), where the `lied` word
   hasn't already arrived, the word's tick (or the tale's step, for a failed check) gives it an `exposed`
   transmission from there, so `liar` starts counting in each settlement from the day it arrives. Each settlement's
   own exposure is stored with its day (section 13);
4. a lie that arrives where it is already exposed is exposed on arrival;
5. from its exposure in a settlement, the lie no longer counts there at all; the journal keeps the deception and each
   place's exposure, with its day;
6. settlements neither has reached go on believing it. The hero can be a wyrm-slayer in the hills and a liar in the
   capital.

**A denial** is not a lie of its own and not a telling (sections 4, 9): it reaches only where the word it denies
already has, and there the word counts at half. A later transmission of that word (one started after the denial)
arriving there exposes the denial: from then the word counts in full again, and the denial's one `lied` word (`lie:deny:<word>`) is
made there, or gets an `exposed` transmission from there.

**What it changes** (Q-416):

- **Willingness.** A person met reads the hero's reputation at their settlement through their own values: a term in
  willingness from −2 to +2 (`heard_of`: at most ±1; `known` or `famous`: ±2). It is less than a referral (+3).
  Nothing is stored: as word arrives, fades or is exposed, the term moves.
- **Known on sight.** A new reader, `recognizes(simulation, person, day)`: true when the person has heard the hero's
  name (`knows_hero_name`), or the hero is `known` or `famous` at the settlement where the person is (else their
  home). The line writer and greetings read it. `knows_hero_name` and `hears_hero_name` are untouched, so a name
  heard while the hero is known by fame is still recorded, and stays when fame fades (Q-128).
- **What people say.** The line writer and the narrator are told the fame level and the traits in the world's
  words, and up to two words (section 6).
- **Everything else is the owners'.** Reputation doesn't move prices, standing, renown or warrants. Joining the
  party reads willingness (party.md, 1), so a recruit's choice reads reputation without anything new. A broker reads
  its own renown, and the politics plan's renown stays its own tally of deeds, never reading fame, so nothing is
  counted twice.

**People judge by their own values** (Q-417). Each trait has a default sign (`brave`, `merciful`, `generous`,
`helpful`, `trustworthy` good; `cruel`, `outlaw`, `oathbreaker`, `liar` bad; `deadly` neither). A person's profile
values and temperament (real-people.md's closed lists) turn a trait's sign up, down or over: a person who values
strength takes `deadly` well; one who values peace takes it badly; a fence takes `outlaw` well. The table is the
rule's data, set in build step 3.

**Challengers, later** (Q-418). A `famous` hero, `deadly` or `brave`, may draw someone who wants to prove
themselves: an encounter kind (`challenger`, encounters.md), at most one a season. Not in the first release.

## 8. Word about others

The world's people have no reputation of their own in this version: nothing reads one. Word about them is news
(a death, an office taken, a battle), told and heard as above, and read by the rules that own its subject:

- family's step reads deaths through `DEATH_CHANGES`, and kin learn person by person (family.md, 5);
- politics' legitimacy and blocs may read word about a holder, when built (politics.md);
- a beat's facts become known when a telling that carries them is heard.

## 9. The hero's hand in it

A `word` reading in the hero's own words: telling at a place, to the people there. Each is a turn, decided by code,
with the reason in words when refused. Each makes a transmission (or, for a made-up deed, a word) from the hero's
settlement that day; none changes an existing word. Outside any settlement there is no one to tell, and each is
refused with that reason.

**Claim** (Q-419). "That was me": the hero names themselves as the actor of an unnamed word that has reached this
settlement.

- If its `actor` is the hero: a `claimed` transmission, named, `start_band` `here`. No check: it's true. Settlements
  that heard it unnamed hear the name when the claim reaches them.
- If it isn't: a false claim, a lie (below), contradicting that word.

**Boast.** The hero tells a named deed of theirs grander: a `persuade` check (moderate); passed, a `boasted`
transmission from here with its weight + 1, once per word and settlement, passed or failed (`tried`). Failed, nothing else happens.

**Deny.** The hero denies a named, true word about them that has reached this settlement; their own lie can't be
denied (taking a lie back is later work). In this version no one but the hero tells lies, so the word denied is
true and the denial a lie: a `deceive` check; passed, a `denied` transmission
of that word from here, reaching only where the word already has (section 4), where it counts at half (section 7);
failed, the denial is exposed here, and its `lied` word (`lie:deny:<word>`) is made, or gets an `exposed`
transmission from here.

**Lies** (Q-419). A false claim or a made-up deed ("I slew the wyrm of Kessel Fen") is a `deceive` check. A made-up
deed is held to what code can check:

- its act from the closed list of the hero's deeds, and its subject an existing person, group, creature kind or place
  the hero names; anything else is refused with the reason;
- its weight by code: the act's base weight and the notability bonus, no witnesses' bonus;
- its `home`: the subject's home settlement, for exposure (section 7);
- the model only phrases what the hero said; it proposes no act, subject or weight;
- **a true deed isn't a tale.** Where the world's record shows it (a true word with the hero as actor and the same
  act and subject; for `defeated`, the bestiary's `beaten` count or `ecology.master_beaten`), the turn tells it as it
  happened instead: a carry, or a claim where it reached here unnamed. A true deed with no word (a creature beaten
  with only the party there) becomes a true word of the hero's, `own:<act>:<subject>`, released here, named, at the
  act's base weight and notability, no witnesses' bonus.

The check is hard where a witness of the truth is in the settlement that day, very hard where the hero is known
there as a `liar`, moderate otherwise. Passed: a word with `true: false` (and `contradicts`, for a false claim),
released from here with the hero as teller. Failed: the word is made but never released, and the lie is exposed here
(section 7): its `lied` word is made, or gets an `exposed` transmission from here.

**Once per story.** A false claim is one word per word it contradicts (`claim:<word>`), and a made-up deed one word
per act and subject (`tale:<act>:<subject>`), whoever hears it. Telling the same story in a settlement it hasn't
reached is a new transmission of that word, as carrying is; telling it again where it has already arrived is
refused ("they've heard that one"). A repeated lie never makes a second word, so it never counts twice toward fame. Telling it where it is exposed (a
failed check's settlement included) is refused too. A telling in a new settlement is a `retold` transmission, named,
at the lie's weight.

**Carry** (Q-421):

- **telling it themselves:** passing on word they heard, in a settlement it hasn't reached, makes a `carried`
  transmission from there, at the hero's best telling (`start_band`) and the word's release weight;
- **paying a crier** (a herald, a bard, a newsfeed, in the world's words), where the settlement has one: a `crier`
  transmission of a word that has reached here, at this settlement's telling, with weight + 1 and its days halved
  (after any means of word's divisor, rounded up, at least 1), once per word and settlement (read from its
  transmissions). The price is the economy's, by weight. Boasts and criers
  never stack: a word's transmissions are never more than 1 over its release's weight, nor above 5, and fame counts
  each word once, by its best telling.

**Silence is crime's** (Q-422). Keeping witnesses quiet is crime's mechanic, with crime's terms (crime-and-law.md,
the noticers' table). Every noticer decides at the act (`ActCommitted.decisions`): `quiet`, hush money (`hush`),
`report_later`, and for a theft's victim also `ask_back` or `let_go`; in an attack or a finishing done in the open,
the victim decides nothing (`acts.seen_by_all`). What stays open afterwards is only the carrying out: a hush until
its day's turn-over, a report until its due minute, an `ask_back`, a noticer set aside as `gone`.

Word asks crime one question, through one predicate, `report_due(simulation, act)`: is a report still due or made?
It is a new public function of crime's, built from the restitution rule's private test (`record._due_reports`) and
replacing it there, so crime keeps one predicate. Unlike that test, it reads a hush's status in the law book, so a
paid hush is not due before the next law tick marks it done; it counts the owner's own decision; and it treats an
act already identified (an `arrest` or a `call` at the act) or reported as made. Then:

- an offence's word is **held** while that answer can still change: while a hush is open or an `ask_back` is
  unanswered, at the day's turn-over at the latest. An `ask_back` met after the turn-over still closes crime's case
  as returned, but the word is already out: people talked before the thing came back;
- when no report is due, the word is struck (`WordHushed`) and reaches nowhere;
- otherwise it is released, and the report's identification later adds its `identified` transmission;
- an offence with no noticers makes no word until it is found (below);
- **found later:** a struck or unseen offence that crime's discovery finds (`crime/discover.py`: the household finds
  the forced lock, someone finds the body) gets a `found` transmission from its settlement, named for no one,
  through the maker. A struck word is re-released this way, never made a second time; a killing's discovery uses
  its `death:<person>` key. So silence keeps the hero's name out of it, and a body or a forced lock still gets
  talked about when someone finds it;
- **memories stay:** each witness still remembers what they saw;
- a deed that isn't an offence can't be hushed in this version.

**Spreading word about others** (Q-420): passing on what was heard, yes; telling a person's secret or slandering
them is later work, with politics' scandals.

**Children** (family.md, section 4). No tale names a child as the subject of a harmful act, and no word records a
harm to one (there is none: the reducer refuses it).

## 10. The world's word

Every source of rumours today becomes a source of word (Q-423). Each calls the maker where it calls `spread` today,
in its own step (a tick, a fold, a consequence), and hears it in that step where it hears today:

| Source | Released at | Weight | Change from today |
|---|---|---|---|
| a goal's beat (`routines.py`) | the beat's places | the beat's `reach`, default 2 | travels beyond its places, by weight |
| the game master's rumour (`fold_rumour`) | its place | 1, or the weight the game master gives (at most 3) | the same by default |
| an area's rumour (`inventions.py`) | the area's places | 1 | none |
| a broker's floor talk (`brokers/board.py`) | the broker's places | 1 | none |
| a main-story force move (`arc/clock.py`) | the hero's settlement, as today; away from one, the nearest by open path (section 3), on the move's day | 4 | its pacing unchanged: known at once, its fact known at once, the story card and narrator as today; then it travels outward like any word |
| a crime found (`crime/discover.py`, the law's tick) | its settlement | the act's | travels by weight, unnamed |
| a death (`DEATH_CHANGES`) | where it happened (section 3 for a death away from a settlement) | 1, +notability | new |
| a broker's notable job done (guilds-and-fixers.md) | the broker's settlement | 2 | new; renown stays the broker's |
| politics and war, when built | the sitting, the battle, the throne | 3 to 5 | politics' announcements become word |
| family's events, when built | the wedding's place, the home | 1 | new |

A beat's author may still name places, `told_at`: they decide where the word starts (their settlements are its
origins) and where the hero hears it by being there when it happens. Once word has arrived in a settlement, the
whole settlement shares it; there is no gossip within a town.

**A source's place outside any settlement** (a beat's wild site, the game master's road, an area's ruin) starts its
word at the nearest settlement by open path, on the source's day plus that path's days (at least 1), as a deed away
from a settlement does (section 3). A settlement reached from several of a source's places takes one transmission,
the earliest. With no settlement within reach of its weight, the word is heard only by being there.

**Force moves keep the main story's pacing** (Q-423). A move is the story's own way of telling the player that a
force acted (main-story.md), and the story card and the narrator show it at once. Delaying it would change decided
main-story behaviour, and could leave a story quest waiting on a fact the hero is too far away to hear. So a move is
word released where the hero is, known there at once, and travelling outward from there; making moves happen at a
place and arrive late is a question for the main story, later.

## 11. Settings

**None in this version** (Q-427). The settings' world activity already governs how much the world does, and so how
much word it makes.

## 12. Authoring and the World Forge

- **A world's words for word:** fame levels, traits, the crier, and the means of word, in its play sections (as the
  brokers' `words` are), with era kits giving defaults; no world's names in the engine.
- **A beat's `reach`** (1 to 5), `told_at`, and each fact's `told_to` band, in the bundle and the editor's goals
  page.
- **A notable person:** `notable: true` on a world person, for weight, where their title doesn't already say it.
- **The means of word** (travel-modes.md's era kits), with two properties: its **divisor** on days, and its
  **coverage**: every settlement (a world-wide newsfeed), or a network of named settlements (a line of messenger-bird
  lofts, a telegraph's stations), and whether it joins covered settlements no open route joins. The first build
  supports a world-wide means; the data allows a network.
- **The three bundles:** the starter town's crier, Aurelia's heralds, Vesper-9's feeds, in the author's words.

## 13. What is stored, owners and changes

**A new section, `word`, in `simulation_state`** (a new document version; keys named once in
`foundation/state/sections.py` and `access.py`; records keyed by id and kept in the document's key order):

- `words`: the words (section 3), each with its `transmissions` (section 4);
- `held`: offences' words waiting on crime's noticers (section 9);
- `heard`: `{word id: {band, named, day, settlement}}`, the best band and the naming the hero has heard, kept as
  two bests (section 6);
- `tried`: `{word id: [settlement]}`, where a boast was tried, passed or failed (a crier's once per settlement is
  read from the word's transmissions);
- `exposed`: `{lie word id: {settlement: day}}`, a denial's under `deny:<word id>`: each settlement where the lie was exposed on its own evidence, and
  the day; the one `lied` word has a transmission from each (an exposure by the `lied` word's arrival is read, not
  stored).

**Crime's law book** gains each case's `notice` (`{place: days}`, relative to each reader's base day, section 4),
written by crime's own change when the case first becomes known, and the predicate `report_due` (section 9).

`world.active_rumors` is moved into `words` by the upgrade (section 15). A lie's exposure elsewhere, fame and
tellings are readings over stored arrivals.

**Keeping it bounded** (Q-425). The world's word is dropped 60 days after its last transmission's last arrival,
**unless** the hero heard it, it is about the hero, or a kept lie contradicts it. Those are kept for the campaign: a
campaign makes a few hundred, and reputation and exposure read them. Reputation is worked out once a turn per
settlement asked for, and cached for the turn.

**Owners:**

- **`rules/word/`**, a new package with its node in `scripts/rpg_system_map_data.py`:
  - `records.py`: **the one maker**: canonical keys, making words and transmissions, the helpers every source calls
    (replacing `rumours.spread`), and hearing in the maker's step;
  - `travel.py`: `arrival_days` over open routes, weight, reach (crime's `word_days` moves here);
  - `telling.py`: bands, a settlement's best telling, the two-pass naming, facts by band;
  - `reputation.py`: the reading, traits, lies' exposure, the willingness term, `recognizes`;
  - `tales.py`: claim, boast, deny, lies, carry, crier;
  - `day.py`: the tick.
- **`PipelineMechanic` `word`** (the hero's acts): claim, boast, deny, lie, carry, crier. Its owner in
  `MECHANIC_OWNERS`, its changes in `CHANGE_WRITES`.
- **`CONSEQUENCE_OWNERS`: the word's deed step, last in `turn_consequences`, after `broker_outcomes`,** with who was
  present read before the steps (as `held_before` is): the hero's deeds, read from every change the turn has
  committed by then (section 3).
- **`TICK_OWNERS`: `rules/word/day.py`, after the law's tick in `world_tick`,** given the law tick's changes as
  `pending`, as `discover` is given the tick's earlier ones (`world_tick` doesn't reduce between its steps): releasing
  or striking held word by `report_due`; finding bodies no law recorded; releasing deeds away from settlements on
  their day; making `lied` words on
  exposure days; dropping old world word.
- **The sources** (routines, the game master's fold, inventions, the arc, crime's discovery, brokers) call the
  maker's helpers in their own steps.
- **What stays with its owner:** `rules/rumours.py` becomes a thin reader over `word` (news here, telling) until its
  callers move; crime keeps its cases, noticers, hush money and the law's notice; family its kin news; people's
  memory its memories; standing, renown and warrants their owners'; the arc its pacing.

**Changes:** `WordMade` (replaces `RumourSpread`), `WordReleased`, `WordTransmitted` (found, identified, carried,
claimed, boasted, crier, denied, retold, exposed), `WordHeard` (replaces `RumourHeard`; writes the journal), `WordHushed`, `LieExposed`, `BoastTried`,
`WordDropped`; the hero's knowing a fact stays `FactLearned`; crime's notice is written by crime's change when a
case becomes known.

**Seeds:** `word:blur:<word>:<settlement>`.

## 14. Owner decisions and questions (Q-408 to Q-430)

The last column says what must be settled before which build step (section 17).

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-408 | **Events and transmissions.** *(Revised.)* One word per event, never changed once made, its `actor` the truth (a lie's, the hero it names, its falsehood kept by `true`); each occasion it enters circulation a transmission with its own origin, day, weight, naming and reach; one maker; settlements share knowledge, people don't gossip one to one? | Yes. | step 1 (must settle) |
| Q-409 | **Fixed when told.** *(Revised.)* Each transmission's arrivals worked out once, when it starts, and stored; crime's notice stored per case when it first becomes known, as days relative to each reader's base day, read by `open_offences` (from identification) and stolen goods (from `known_day`); existing cases keep today's figures? | Yes. It matches family's due days (family.md, Q-389). | step 1 (must settle) |
| Q-410 | **Canonical events and the hero's deeds.** *(Revised.)* One key per occurrence (a death is `death:<person>`, once; a source that can recur keys by its day); a fight won is `defeated`, `killed` only when a death change names a killer; deeds made by the last consequence step from every change the turn committed, with who was present read before the wayside strangers leave; witnesses: crime's noticers, a quest's giver, a promise's person, those present, each person once; an unseen death word only when found; a deed away from a settlement released at the nearest one when its witnesses would get there; `base_weight` per act? | Yes. | step 1 for the keys (must settle); step 2 for deeds |
| Q-411 | **Named or described.** Named where a witness knew the hero's name, the hero is known there, or they gave it; else described, counting toward no reputation until identified or claimed? | Yes. | step 2 |
| Q-412 | **Reach and paths.** *(Revised.)* Weight sets how far (1: the settlement; 2: 2 days; 3: 5; 4: 10; 5: 30); the quickest path over routes open by `road_open` and their `status` sets when: 0 days within a settlement, at least 1 to any other, a settlement's days the least over its places; a settlement is `land.settlement`'s unit, so two districts of one city are a day apart even under a feed; creature danger doesn't stop talk; no open path, no arrival, unless the world's means of word covers both (a divisor and a coverage, world-wide or a network)? | Yes, as first values. | step 1 (must settle) |
| Q-413 | **Telling changes it.** *(Revised.)* Bands by each transmission's distance from its origin and its teller's best; a settlement's detail from its best transmission, its naming from any transmission that names the actor at a band that keeps names; names dropped, numbers grown and details lost by code, one seeded roll for growing; two passes for naming far away? | Yes. The model never writes a version. | step 2 |
| Q-414 | **Reputation as a reading.** *(Revised.)* Fame and up to three traits per settlement from the words whose actor is the hero (never only its subject) that have reached it named, each word once by its best transmission; traits shown from `heard_of`; one deed rarely makes the hero known; nothing stored or written to trust, standing, renown or the names list? | Yes. | step 3 (must settle) |
| Q-415 | **Fame fades.** *(Revised.)* Each word's share halves every 90 days from the later of its current band's and its name's first arrival there, restarted only by a better telling, never by a repeat or added weight; people's own memories don't fade? | Yes. | step 3 |
| Q-416 | **What reputation changes.** *(Revised.)* A willingness term of ±2 at most (less than a referral); known on sight from `known` through a new reader, `recognizes`, leaving the names list as Q-128 has it; the line writer and narrator told; no prices, standing or renown? | Yes. | step 3 |
| Q-417 | **People judge by their values.** A trait's sign per person from their profile's values and temperament? | Yes. | step 3 |
| Q-418 | **Challengers.** A `famous` hero, `deadly` or `brave`, meets at most one challenger a season? | Yes, later: not in the first release. | step 6 |
| Q-419 | **The hero's tales.** *(Revised.)* Claim (true: no check), boast (one try per word and settlement), deny (a true word only; a lie in this version), and made-up deeds held to a closed act, an existing subject and a weight by code, each a transmission or word from the hero's settlement; one word per story (`claim:<word>`, `tale:<act>:<subject>`), a repeat where it has arrived or is exposed refused; a tale the world's record shows true told as it happened instead; none outside a settlement? | Yes. | step 4 |
| Q-420 | **Word about others.** Passing on what was heard, yes; telling a person's secret or slandering them later, with politics' scandals? | Yes, later. | step 4 |
| Q-421 | **Carrying word.** *(Revised.)* The hero passing word on, at their best telling; a paid crier adding 1 to weight and halving the days, once per word and settlement; boasts and criers never more than 1 over the release's weight, nor above 5; all transmissions? | Yes. | step 4 |
| Q-422 | **Silence is crime's.** *(Revised.)* Through crime's one predicate, `report_due`: an offence's word held while a hush or an `ask_back` is open, struck when no report is due; a struck or unseen offence found later by crime's discovery talked of unnamed (a `found` transmission); memories kept; no hush for deeds that aren't offences in this version? | Yes. | step 2 (must settle) |
| Q-423 | **The world's word.** *(Revised.)* Beats, the game master, areas, the brokers' floor, crimes found, deaths, brokers' jobs, then politics and family, all as word through the maker; force moves keep today's pacing (known at once where the hero is) and travel outward from there; making them arrive late is a later question for the main story? | Yes. | step 5 |
| Q-424 | **Hearing.** *(Revised.)* Everyone in a settlement shares what has reached it, latecomers included; `told_at` only sets where word starts; travellers don't carry word; the hero keeps the best band and whether they've heard who did it, a better band or a name updating the journal and its facts; told with its age? | Yes. | step 1 |
| Q-425 | **Keeping it bounded.** *(Revised.)* The world's word dropped 60 days after its last arrival, unless the hero heard it, it is about the hero, or a kept lie contradicts it? | Yes. | step 1 |
| Q-426 | **The old social simulation.** `world/social`'s rumour and reputation classes, used only by the creator's previews: left as they are, never extended? | Yes. Deleting them belongs to a cleanup of the creator's previews. | |
| Q-427 | **Settings.** None in this version; world activity governs how much word the world makes? | Yes. | |
| Q-428 | **Lies and reputation.** *(Revised.)* A believed lie counts where it has arrived; a false claim exposed where its deed happened only if its witnesses saw the actor, or where its true actor is identified; a made-up deed where its subject's home hears it only if the world's state there contradicts it (a person subject alive, a boss or master not beaten; memories not evidence); a failed check where it was told; both where the `lied` word arrives; exposure stored per settlement, one `lied` word, at the lie's weight (at least 2), with a transmission from each place that exposed it on its own evidence; exposed, it stops counting there and `liar` starts; elsewhere it is still believed; a denial exposed by a later telling of what it denies? | Yes. | step 4 (must settle) |
| Q-429 | **What a telling makes known.** Each fact survives to a band (`near` by default, an author may set it); a telling makes known only the facts its band carries? | Yes. | step 2 (must settle) |
| Q-430 | **Messengers.** *(Revised.)* Where no open path joins them, the law's notice and family's news still arrive after 3 days (today's `NO_ROUTE_DAYS`), while public word doesn't? | Yes, until a world's travel kit names its means. | step 1 |

**To tune through the playthrough and balance suites, not decide:** base weights, reach days, the fame formula and
its levels, the fading, the trait threshold, the willingness term, the crier's price.

## 15. The upgrade

A new document version. The upgrade:

- moves each `world.active_rumors` group (copies sharing a stem) into one word: `act: told`, its source, its text and
  text id, and **one `release` transmission per settlement that held a copy**, each from that settlement, on the
  upgrade day, reaching only itself (day 0); a copy held only at a place in no settlement goes to the nearest
  settlement by open path, at day 0. Knowledge is kept at settlement grain: a copy at one building becomes known to
  its whole town, and a copy at a road or ruin to the nearest town; nothing travels further. The hero's `heard`, for
  a rumour any copy of which was heard (`rumours.tell` marks every copy of its stem): band `here`, `named` false, the
  upgrade day, and the settlement of its first copy;
- keeps an area's or a beat's places as `told_at`;
- changes no one's knowledge: a fact known stays known;
- makes no word for the past: deeds already done stay in memories, and fame starts at 0;
- gives each open crime case a `notice` from today's figures (`word_days` over every route, as days relative to each
  reader's base), so no warrant already known somewhere stops being known, or starts.

## 16. Gates

**Unit tests:**

- **events:** each canonical key; a repeatable source's second occurrence a new word, never refused as a duplicate; a death once, as `finished` or `died` (and `killed` with a death change naming a
  killer); a duplicate refused by the maker; a gift's keys within one minute; `spared` from `YieldedSettled`.
- **deeds:** who was present read before `turn_consequences`' steps, wayside strangers counted before they leave;
  the deed step last, seeing a quest done, a foe let go and a promise settled made by the steps before it; an
  offence's witnesses from crime's noticers, a quest's from its giver wherever they are; a deed seen only by the party making none; a deed on a road released
  at the nearest settlement on its witnesses' day; named or described by each condition; the notability bonus never
  added to a boss's or region master's `defeated`; a giver who is also present counted once toward five.
- **travel:** `arrival_days` 0 within a settlement and at least 1 to any other; a settlement's days the least over
  its places; over one route, over a path of several; a route closed by flags,
  by season and by `status` left out; creature danger not closing it; no open path, no arrival; `messengers=True`
  giving 3 days; a means of word dividing positive days only, joining unrouted settlements it covers, and leaving uncovered ones
  alone; reach after the divisor;
  arrivals unchanged when a road later closes or opens; two districts of one city at least a day apart; a
  source's place outside any settlement released at the nearest one; a crier's halving after the means' divisor.
- **transmissions:** a carried word's band from the hero's best telling and its distance from the new origin, its
  age from the event; a claim, a boast, a denial and a crier as transmissions, each kind's naming (a denial never naming); a failed
  boast not tried again in that settlement; the word itself never changed.
- **crime on word:** the notice stored when a case first becomes known, for settlements and outside places, as
  relative days; read by `open_offences` from identification and `goods.known_at` from `known_day` (an anonymous
  incident identified later not known everywhere at once); a later settlement reading 3 days; a road closed after the case not delaying
  it; the upgrade keeping today's figures; settling still settling everywhere at once.
- **silence:** `report_due` for each noticers' table row; a held offence released when a report is due; struck when
  none is; held while a hush or an `ask_back` is open, a hush lapsing at the turn-over releasing it; an open attack's
  victim deciding nothing; `report_due` counting a paid hush before the tick marks it, the owner's decision, and an
  identification at the act; an offence with no noticers making no word until found; a struck break-in found by
  discovery and re-released unnamed under its own key, never a second word; an unseen killing found under
  `death:<person>`; a body no law recorded found by the word's tick; an `ask_back` met after the turn-over closing
  the case while the word stays out; memories kept.
- **the tick:** the word tick seeing the law tick's `HushSettled`, `ReportMade` and `IncidentKnown` of the same
  turn through `pending`.
- **telling:** each band; the best transmission giving band and weight; a later named claim naming the hero where a
  fuller unnamed telling arrived first; a named transmission arriving `far` naming no one where the hero isn't
  `known`; the two-pass naming; the roll only
  in `far`; facts by band and an author's `told_to`; the word's truth never in what a place tells.
- **hearing:** a latecomer sharing a settlement's word; news by notability then age, two at a time, better tellings
  offered again; paid information; a source's word heard in its own step; the best telling kept, a better band or a
  newly heard name updating the journal and making its facts known; a named `near` telling after an unnamed `here`
  one keeping `here` and adding the name; a person outside any settlement sharing their home settlement's word.
- **reputation:** fame and traits from word that arrived, each word once; an attack on the hero making no trait;
  fading from the current telling's arrival, restarted by a better telling and not by a repeat or a boast that only adds weight; a believed lie counting; traits hidden below `heard_of`; section 7's
  table exactly (Millbrook 36, Ashford 21, the hill towns unnamed); fading; the willingness term by a person's
  values, never above ±2; `recognizes` from `known`, the names list untouched.
- **lies:** a false claim exposed where its deed happened when it had witnesses, and not when it was only found; by
  an identification; a made-up deed not exposed at a home whose state doesn't contradict it; two settlements exposing
  one lie on their own evidence, each stored with its day, the one `lied` word with a transmission from each; a
  repeated lie refused where it has arrived and carried as a transmission elsewhere, never a second word; a made-up deed exposed at its
  subject's home; the `lied` word made once, at the first exposure, and travelling; a lie arriving where it is
  exposed; no longer counting there, `liar` counting from that day; still believed where neither has arrived; a
  denial's half count and its exposure by a later telling; a failed check; a failed check exposing the lie where it was told, a later passed telling elsewhere making no second `lied`
  word, a retelling refused where exposed; the `lied` word at the lie's weight, reaching as far; a made-up deed
  exposed at home by a living subject or an unbeaten master, never by a missing memory; a true deed refused as a
  tale and told as it happened; a denial of the hero's own lie refused, a denial's `lied` word under `lie:deny:`; a
  made-up deed with an unknown subject
  refused.
- **sources:** each source through the maker, with its release and weight; a force move known at once and
  travelling outward; the brokers' floor talk.
- **bounds:** world word dropped after 60 days; word the hero heard, word about the hero, and word a kept lie
  contradicts, kept.
- **the upgrade:** a campaign with rumours, heard and not, a rumour held at three settlements becoming one word with
  three day-0 transmissions, and a copy held only at a road going to the nearest settlement; one with an open crime case, its warrants unchanged; one
  with a past force move; one with none.

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A deed travels: section 1's deeds around Millbrook; Millbrook `known` and the smith naming the hero; Ashford
   `heard_of`, named, two days later (not one); the hill towns describing the hero; a road to Ashford closed after the
   release doesn't delay it; a valley no open route joins never hears it.
2. An unnamed deed claimed: the barge burned unseen, found, claimed in a tavern a week later, named from there on,
   told fresh in the tavern and a week old.
3. Hearing better: word heard `far`, then properly at its place; the journal filled in, its facts known.
4. The same deed judged by two people of opposite values.
5. Fame fading: no deeds for two seasons; the level falls a step.
6. A lie: told and failed; told and passed, celebrated in three towns, exposed at the fen villages, the `lied` word
   reaching the capital, still believed in the hills.
7. A crier: word reaching the villages in half the days.
8. Silence bought: a break-in seen by a trusting dockhand and a greedy porter; the hush paid; no one in town hears who
   did it, both remember, and the owner's finding the lock next morning is talked of unnamed. A second run leaves the
   hush unpaid, and the town hears the hero's name.
9. A force move: known at once where the hero is, as today; heard in the next town days later.
10. Crime on word: a case's notice reaching the law's other town on the stored day; a stolen thing recognized there
    from that day.
11. A world with no word sources, played: the golden unchanged except the document version and the moved rumours.

**The published-world golden** changes at build step 1 (the section, the version, the rumours moved), explained in
its commit.

**Model gates:** the line writer and narrator telling hearsay as hearsay, never claiming the word behind a telling,
never naming the hero where the telling describes them, never stating a fact the telling doesn't carry (the claim
check, Q-14, by subject).

## 17. Build order

1. **Word and travel.** The section, the document version and upgrade; words with canonical keys and the one maker;
   transmissions; `arrival_days` over open routes, with messengers, moved from crime; reach by weight, fixed when
   told; crime's notice stored per case and read by `open_offences` and stolen goods (crime-and-law.md amended);
   rumours' callers on the maker; shared settlement knowledge; the best telling heard, with age; bounds.
2. **The hero's deeds as word.** Who was present read before the steps, the deed step last, witnesses, deeds away
   from settlements, crime's `report_due` and the hold, found transmissions, named or described, `identified` transmissions, telling by band, the
   two-pass naming, facts by band.
3. **Reputation.** The reading, fame, traits, fading, the willingness term by values, `recognizes`, what the line
   writer and narrator are told; the reputation line on a place's card and the journal.
4. **The hero's tales.** Claim, boast, deny, made-up deeds, lies and their exposure, carry, the crier.
5. **The world's word.** Deaths, brokers' jobs, force moves travelling outward; then politics and family as they are
   built.
6. **Later, and the interface:** challengers; a "what people say of you" panel by place; the word in a person's card
   ("has heard you beat the Red Hand").

## 18. Out of scope

- Gossip person to person; travellers and caravans carrying news; a person's own reputation among others.
- Slander and telling secrets (Q-420), until politics' scandals.
- Lies told by the world's people.
- Hushing deeds that aren't offences.
- Force moves that happen at a place and arrive late (a later question for the main story).
- Disguise, a false name, and changing how the hero looks to go unrecognized.
- Word changing prices or standing on its own.
- Admirers who seek the hero out; challengers in the first release (Q-418).

## 19. The test of success

A player who does something memorable in front of people can ride to the next town and arrive just after the
story does, told a little wrong. They can be a stranger in one place and known on sight in another, admired by
some and despised by others for the same deed. They can hear of something days after it happened, and learn it
properly by going there. They can claim a deed, buy silence, or lie, and be celebrated in one region while the truth
catches up with them in another. And at every step, the engine can say what actually happened, who has heard what,
and why.

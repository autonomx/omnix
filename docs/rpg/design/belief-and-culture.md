# Belief and culture: what the world's people hold sacred, how they keep it, and what it asks of the hero

Status: **eighth draft, 2026-12-17, for the owner; forwarded review 3 taken, agent review SATISFIED (round 6);
checked against the code; Q-464 to Q-484, Q-514 to Q-526 and Q-540 to Q-551 open. Built on branch `rpg-belief`
(2026-12-18) on every recommended answer: see section 23.** The owner asked for it on 2026-12-17 ("for religion, belief, culture, create a plan file for
review") after a review of the systems the engine has. Religion was the largest thing the world lacked that touches
most of what is built: politics, crime, family, word and reputation, the economy, the calendar, people's profiles and
the World Forge. The second draft took forwarded review 1, the third forwarded review 2, the fourth agent review 1,
the fifth agent review 2, the sixth agent review 3, the seventh agent review 4, the eighth forwarded review 3;
section 22 records each and what checking the code changed.

**The heart of it is the rule every plan keeps: code decides what happens; the model never decides.** A creed is
world data; whether a person believes, whether a deed offends, whether a day is kept, whether a rite was kept and
what it gives are all decided by code from that data and seeded rolls. **No god acts in the world by any rule.** The
model writes a creed's words (in the World Forge, as a proposal checked like any other) and phrases what code
committed.

**The engine word is `creed`, not religion.** A world's creed may be a faith with gods, an ancestor cult, a
philosophy, a corporate ideology or a machine cult. The rules read only the creed's closed fields, named for any
kind (an officiant, an observance place, an observance day); its names and words are the world's (AL021).

**`rules/belief/` is a resolver, not a new owner.** It reads creed and culture data and answers questions (who
believes, whether a change broke a taboo, what day it is, what standing the hero has); crime, word, politics,
family, people's memory, party, routines, the economy and medicine keep every outcome they own (section 2, the
ownership table). It owns only the hero's creed, rites, pilgrimage, penance, forgiveness and sanctuary, and the
day's record of taboos broken.

Question numbers: this plan holds Q-464 to Q-484, Q-514 to Q-526 and Q-540 to Q-541 and Q-544 to Q-551;
disease-and-medicine.md holds Q-485 to Q-513, Q-527 to Q-539, Q-542 to Q-543, Q-552 and Q-738 to Q-750;
takes-inspector-pacing-settings.md holds Q-553 to Q-568; play-screen-look.md holds Q-569 onward and is still being drafted; it gives the next free number.

## 0. Why: what the engine has today

Belief is named in several places and read by none:

- **Politics names it and stops.** The `theocratic` and `sect` kits (`rules/political_kits.py:83-86`, `:114-117`)
  have blocs "the clergy", "the orders", "the faithful", "the heretics"; the `feudal` kit has "the church" (`:76`).
  Those archetype names are used only where a polity authors no blocs (`rules/politics/polities.py:61-66`); an
  authored bloc keeps only its influence, stances, public, leanings and name (`_bloc`, `:30-34`), so no bloc can be
  marked as the faithful. Legitimacy is a stored score moved each day by named causes (`rules/politics/legitimacy.py:1-11`,
  `causes_today` at `:86`). The kit move `excommunicate` (`kits.py:35`, allowed by `theocratic`) and the challenge
  `schism` (`kits.py:37`) are data only: no rule reads either (`rules/politics/challenges.py:15` defers `schism` to
  war, which did not build it). Aurelia's Glass Synod and Rootbound Covenant are polities with no creed behind them.
- **Places name it.** The town map's building roles include `shrine` and `market` (`world/map_atlas.py:29`); the
  scene knows temple, shrine, chapel and church as place words (`session/turn/scene.py:64-70`); looks know `oracle`,
  `shrine` and `temple` roles (`world/looks/people.py:24`). A shrine is one of the wild's wayside things
  (`rules/settings.py:148`). Sites have a `crypt` kind (`rules/ecology.py:24`); a looted room is
  `RoomCleared(how="looted")` only when it was not cleared first (`rules/exploration.py:526-533`).
- **The economy names it.** A temple's priest lends (`rules/economy/credit.py:40`) and a priest is a medicine
  provider by role words (`rules/economy/story.py:42`).
- **Abilities name it.** `divine` and `occult` are power sources on the ability tree (`rules/player/tree.py:22`),
  a label on an ability, answered to no one.
- **Family has customs, not a culture.** `family_customs` (`foundation/state/kinship.py:65`) holds a world's
  `wedding_places`, `blessing` (`kin_blessing`), `feast`, whether marriages can end, and the `ages` that decide who
  is a minor (`kinship.py:223-230`, read by `is_minor`, `:281`). It is one set for the whole world. Kinship records
  parents and guardians (`kinship.py:27`); a death ends every tie of the dead (`KinUntied(why="death")`,
  `rules/family/news.py:173-177`), and readers leave ended ties out unless asked (`ties_of`, `kinship.py:108-123`).
  A person's stage of life is read from the day (`rules/family/acts.py:259`); no change marks a person coming of age
  (`OfficeFilled(how="came_of_age")`, `rules/politics/succession.py:152`, is an heir taking office, not an age band).
- **People judge by leanings, held for or against.** Every profile holds at most three leanings from a closed list
  (`rules/dialogue/profiles.py:24`, `:28-29`: mercy, honesty, law, freedom, gain, loyalty, daring, caution; each
  `for` or `against`). Companions judge a deed by the strongest move their leanings give (`rules/party/deeds.py:201`),
  within +6 / −10 a turn (`:79`); reputation turns each trait the hero is known by to −1, 0 or +1 by the person's
  leanings (`rules/word/reputation.py:123`) and sums them into a willingness term of −2..+2 (`:133`). Nothing a
  person *believes* shapes them.
- **Who saw what is decided once**, in people's memory (`rules/people_memory.py:247`, `witnessed`); party reads its
  members' sight from those memories (`deeds.py:3-6`).
- **Word keeps forever only word whose actor is the hero** (`foundation/state/word_book.py:54-55`, `rules/word/day.py:208`); the
  world's other word goes 60 days after its last arrival (`DROP_DAYS`, `:24`). Reputation fades a record's weight with
  time (`reputation.py:57`).
- **The calendar has weeks and months and no days that matter** (`rules/environment/calendar.py:82`:
  `days_per_year`, `days_per_week`, `season_days`, `season_names`, `months`, `opening_day`). No holy day, festival,
  rest day or market day exists. People's days have hours (`rules/routines.py:41`, `from_hour`, `to_hour`).
- **Crime has no sacred offence.** Stealing from a shrine is theft from its owner; killing in a temple is killing.
- **The World Forge writes belief as prose.** Its `cultures` node ("Cultures and Peoples") and `pantheon` node
  ("Religions and Pantheon", depending on `cosmology` and `cultures`) are lore stages
  (`genesis/forge/world_forge_contract.py:257`, `:268`); `factions` depends on `cultures` but not on `pantheon`
  (`:264`). Its `calendar` node writes prose only; no Forge stage writes `days_per_week` or `months`.
- **A campaign is bound to one world revision** when it begins: the binding is inserted once (`ON CONFLICT DO
  NOTHING`, a different binding refused with `RpgWorldRevisionConflict`,
  `foundation/persistence/rpg_world_scenario_repository.py:452-475`), pinned to its release by a foreign key
  (`persistence/migrations/0022_rpg_world_scenario_releases.sql:110-124`), and never updated; so a world's data
  never changes under a running campaign.
- **The turn's order**: the world tick runs before the turn's consequences (`session/turn/run.py:318-320`, then
  `:326`); the consequences run in the order `run.py:191-254` lists, `crime_consequences` (`:238`), then people's
  memory's `witnessed` (`:239`), then `party_deeds` (`:241`). People's memory notes the turn's ordinary deeds only for
  members (`_members_saw`, `rules/people_memory.py:322-342`); others get attack, threat, killing, death and fight
  notes (`:261-297`). On a journey the hero eats from the pack before each stretch (`rules/survival.py:798-801`).
- **There is no guest.** No state says the hero is someone's guest beyond a lodging the economy sells; meals carry a
  size, quality and kind (`rules/survival.py:671-676`), not the goods group they came from.

What the player meets: temples with no worship, priests with no faith, polities called synods that govern like
councils, and a calendar where every day is the same.

## 1. What the player experiences

- **People believe, and differently.** A farmer is devout and won't trade on the rest day; a guard is lax; a
  scholar holds a philosophy, not a faith. The person's card says what they hold in the world's words, and how
  firmly, once the hero knows them. Families share a creed.
- **Places keep customs.** A town keeps guest-right, so turning on the house that lodges you is a grave wrong there;
  another is cold to outsiders, so its people warm slower. Its dead are burned, not buried.
- **The year has days.** On a creed's observance day its people gather at its place, a no-work day shuts its
  believers' stalls, a festival turns the market into a fair, the crowd is a pickpocket's chance and a careful
  hero's cover, and talk around them is of the day.
- **The hero can keep a creed or none.** At creation, or later by initiation, the hero may take a creed. Keeping its
  rites earns its people's goodwill and a small steadiness from the rite; breaking its taboos costs it. A creed's
  everyday rules bind its own; its sacred places bind everyone.
- **Deeds are weighed by creeds and cultures.** Sparing a beaten foe is honoured by a creed of mercy and scorned by
  a creed of vengeance. People who saw it judge at once; the rest judge it when word reaches them, as word already
  carries it. A culture's people judge a broken custom the same way.
- **The sacred has teeth where the law is the creed's.** In a theocracy, a theft, a fight or a killing at a shrine
  is a crime with a watch behind it; elsewhere it costs only regard and word. A sacred place that grants sanctuary
  shelters the hunted for a while.
- **Rulers can be cast out.** A high priest can declare a ruler, or the hero, anathema; where word of it arrives,
  the creed's faithful turn, a ruler's own devout lose faith in them, and the hero finds its officiants closed to
  them, all but the way back: confession and the penance it sets.
- **Funerals follow the culture.** A death in a family the hero knows is followed by its rite, which the hero may
  attend; kin remember who came.

## 2. Principles and owners

1. **Creeds and cultures are world data in closed fields with the world's own words.** Rules read the closed fields
   (section 3); the narrator reads the names and descriptions.
2. **No god acts.** No rule makes a deity intervene, answer a prayer or work a miracle. A creed's "signs" exist only
   as authored beats or the game master's events, through their existing owners (main story, pressures). The rite's
   effect (section 6) is the steadiness of a rite kept, never a god's gift. Belief in gods is free to speak
   (section 14). Whether `divine` abilities need a creed is the powers plan's question, not this one (Q-466).
3. **Standing is a reading, not a stored score** (as reputation is, news-and-reputation.md): worked out where it
   is asked from the word heard there, the rites the hero kept and an anathema heard of (sections 7.4, 7.5).
4. **Existing owners keep what they own.** This plan gives each a reading to consult; it moves no ownership.
5. **Real-world faiths are never in the rules, the bundles or a Forge draft** (Q-467), and no prompt asks the
   model to judge any belief. Worlds are fiction; the engine treats every creed with the same rules.
6. **Children are never bound or harmed by a rite** (Q-482, section 12), and no culture or creed decides who is a
   child.
7. **Every collection the plan stores is bounded**, and no bound forgets something still in force (section 15).

**Who owns what:**

| Concern | Owner | What belief gives it |
|---|---|---|
| Creed and culture definitions | the world (bundle, Forge, editor) | validation at import |
| Who believes, and how firmly | `rules/belief/creeds.py` (a reading) | — |
| Local and home culture | `rules/belief/cultures.py` (a reading) | — |
| A person's first home | family's home act, which moves a person's home (and any later rule that does) | — |
| Whether a committed change broke a taboo | `rules/belief/taboos.py`, a consequence rule (section 5.1) | the `TabooBroken` event |
| Whether that is a crime | crime (`rules/crime/`) | `sacred_law(place)`; its offence rows |
| Who saw it | people's memory (`rules/people_memory.py`, `witnessed`) | a `saw_profaned` memory from `TabooBroken`; a `saw_deed` memory for non-members |
| Whether the hero eats from the pack on a journey | survival (`provisions`, at each stop) | `belief.fasting(simulation, now)`: hunger skipped, drink kept |
| The rite's effect on a check (`kept_rite:<kind>`, its own timed family) | survival (`rules/survival.py`, `_timed`) | the creed's `rite_effect` kind |
| Who hears of it | word (`rules/word/`) | `profaned` and `renounced` word kinds |
| How a witness who is not a member takes it | `rules/belief/judging.py`, a consequence rule (section 7.2) | the devotion table |
| How a member takes it | party (`rules/party/deeds.py`) | a `profaned` deed, judged by devotion |
| How a settlement takes what it heard | word's reputation; belief's creed and culture terms (sections 7.4, 7.5) | standing |
| Whether a polity declares or lifts anathema, the `anathemas` rows; legitimacy | politics (`rules/politics/sitting.py`, `day.py`, `legitimacy.py`) | the proposal's signals; an `anathema` cause |
| Keeping an anathema's word while it is in force | word (`rules/word/day.py`, `_dropped`) | the in-force rows |
| Where people are on an observance day | routines (`rules/routines.py`) | `observance_today` |
| Whether a stall opens, a day's demand, a fair | the economy | `observance_today` |
| Weddings, namings, deaths, funerals attended, kin's news | family | officiants, the culture's customs, the funeral's place and day |
| Whether a temple treats illness | medicine (disease-and-medicine.md) | the provider's creed affiliation |
| Sanctuary's refusal of arrest and attack | crime, encounters | `sanctuary_held(place, minute)` |
| The hero's creed, rites, pilgrimage, penance, forgiveness, sanctuary | `rules/belief/acts.py` (the `rite` mechanic), `course.py` (consequence), `day.py` (tick) | — |

## 3. Creeds (world data)

A world's `creeds` block, beside `family_customs` in the world the campaign keeps. The field names are engine
abstractions every kind of creed uses: an ideology's assembly hall is an observance place, its commissar an
officiant, its founding day an observance day. Each creed:

| Field | Closed values | Read by |
|---|---|---|
| `id`, `name`, `description`, `followers_called` | world's words | the narrator, cards |
| `secret` | optional world's words: a hidden truth of the creed | never sent to a model (section 14) |
| `kind` | `faith`, `ancestors`, `philosophy`, `ideology`, `cult` | the Forge's prompt; the narrator's register |
| `tenets` | at most three leanings from the profile's eight, each `for` or `against` | judging (section 7) |
| `taboos` | the creed's taboos of section 5.1 | taboo checks |
| `rites` | the creed rites it keeps (section 6), each with the world's words | the `rite` act |
| `penances` | of `fast`, `pilgrimage`, `gift`: the ones it sets | confession (section 6) |
| `observance_days` | annual days of the world's calendar (month and day, or day of the year), each with its name and `no_work` true or false; at most 12 | section 8 |
| `rest_day` | optional: a day of the week (1..`days_per_week`), with `no_work` true or false | section 8 |
| `service_hours` | `from_hour`, `to_hour`, as routines' steps | services, routines |
| `observance_places` | location ids, or a settlement's building of role `shrine` naming the creed; one a settlement marked `primary` where it has several; at most one in the world marked `pilgrimage` | rites, routines, sanctuary, sacrilege, funerals |
| `officiant_roles` | role words (priest, oracle, abbot, commissar, …) | who leads rites, who refuses them |
| `sanctuary` | bool | section 10 |
| `relations` | other creed ids as `heresy_of` (Q-516) | schism |
| `rite_effect` | one check kind, or `none` | the rite's effect (section 6) |

**Validation** refuses: ids that name nothing; a tenet twice or both ways; a day not on the world's calendar (its
`calendar` block, or the engine's default calendar where the world has none, `calendar.py:89`); more than 12
observance days; a `relations` entry naming itself or a missing creed; a settlement with two observance places of a
creed and none `primary`; a taboo the creed cannot trigger (`work_on_rest_day` with no `no_work` rest day or
observance day); `confession` in `rites` with no penance the creed can set (`gift` needs an observance place,
`pilgrimage` a place marked `pilgrimage`; `fast` always can). A creed with no `observance_places` is valid (a philosophy kept at home); it has no services, offerings, gifts or sanctuary.
Words that make a child an offering, a sacrifice, a penitent or bound are refused at publication (section 13).

A world with no `creeds` block has none; nothing in this plan changes its play (the published-world golden for the
three bundles moves only where the bundles gain creeds, step 6). There are no era defaults: the rules never invent a
creed; the World Forge drafts them (section 13).

**Not on a creed: healing.** Whether a temple treats the sick is the provider's (disease-and-medicine.md's
healers): a healer provider at an observance place may name the creed as its affiliation, so the medicine plan can
read "the creed's own" without a creed-wide flag that would make every shrine a hospital.

## 4. Who believes: settlements, people and devotion

A settlement's `creeds` lists creed ids with shares in thousandths (at most 1000 in sum; the rest hold none). A
region's list is the default for its settlements. Devotion is `none`, `lax`, `observant`, `devout` or `zealous`.
A campaign is bound to the world revision it began with (section 0), so the shares never change under it.

**The resolver** (`belief.creed_of(simulation, person)`): nothing about a person's belief is stored. Their creed is
a **base** creed, then the schisms that touched it; their devotion follows. **Lineage** in this section reads
kinship's `parent` and `guardian` ties **including ended ones** (`ties_of(..., include_ended=True)`), never
`kin_of`, which reads only living kin through standing ties. **Where a step reads the hero** as the guardian or
parent, it reads the hero's stored creed (section 15), not these steps: now for a minor, and at the child's coming of
age for a grown child. **The four-generation bound** (Q-544): one resolution carries the set of people it has
visited and its depth; a step that would go past the fourth generation up, or reach a person already visited (a
cycle in bad data), stops there and that person resolves by step 1.4 (home), the same way for minors, adults and the
dead. Nothing recurses without that bound.

1. **Base creed**, the first that applies:
   1. **A minor** (kinship's minors, by the world's `ages`) holds the creed of their current guardian (a standing
      tie, the first by id), else of their parent (any tie, the first by id), resolved by these same steps (or, for
      the hero, the hero's creed now); **among parents the hero comes first**, so a child of the hero and a spouse
      follows the hero. **The guardian wins over a parent, the hero included**: a child of the hero raised by
      another guardian holds that guardian's creed. A child's `care` (`rules/family/hero_kin.py:137`) is not a
      guardian tie: only kinship's `guardian` ties count here. A minor whose guardian changes holds the new
      guardian's creed from then on: a child follows the household that raises them. With no guardian or parent on
      record, as step 1.4.
   2. **Authored**: an adult authored with a creed.
   3. **Family**: an adult with a parent on record (lineage, any `by`) holds the creed that parent holds or last held
      (resolved by these same steps), so a grown child keeps the household's faith, a parent's death changes nothing,
      and coming of age, which no change marks, changes nothing. **Where that parent is the hero**, the child holds
      the creed the hero held on the day the child came of age (the hero's creed history, section 15), so the hero
      changing creed later moves no grown child.
   4. **Home**: a seeded roll `creed|<person id>` (the campaign's seed, `foundation/core/determinism.py`), 0..999,
      laid over the shares of the person's **first home** settlement, with the creed ids in sorted order; a roll
      past the shares' sum is `none`. The first home is the person's home as authored or made (`home_id` or `home`,
      else their authored `location_id`), never where routines or travel put them, so word's `person_settlement`
      is not used. Family's home act, which moves a person's home today, writes `first_home` on the person once, at
      their first move, **as the home they had before that move**, never the destination; a person already moved
      before this plan's version has no `first_home` and resolves by the home they have, which is what the upgrade
      can know. A later rule that moves homes does the same.
   The hero's own children need no step of their own: steps 1.1 and 1.3 read the hero as above. The hero renouncing
   or taking a creed moves the creed of the minors the hero raises; grown children keep the creed of their coming of
   age. The history begins with the creed chosen in the wizard (or none), dated from before the campaign, so a grown
   child made with the hero at creation (`rules/family/hero_kin.py`) holds the creed the hero began with.
2. **Schisms**: each `SchismRecord` (section 10.3), in order of its day then its id, turns a holder of its parent
   creed whose first home is in its seceding settlements and whose roll `schism|<record id>|<person id>` falls under
   its share to the new creed. A later schism can split a creed an earlier one founded. A minor takes no roll: they
   follow their guardian's resolved creed (step 1.1).
3. **Devotion**: `none` where the creed is `none`. Otherwise the authored devotion, else a seeded roll
   `devotion|<person id>` over lax 40%, observant 35%, devout 20%, zealous 5%. A minor's is their guardian's (or
   parent's), at most `observant`. An adult officiant (`officiant_roles` matched to their role) is at least `devout`,
   unless authored otherwise; the floor never applies to a minor.

The result depends only on the campaign's seed, the person's id, kinship (ended ties included), the hero's creed
history, the schism records and the world's shares, never on a dictionary's order, a load, or where the person
stands. **Travel never changes it, and neither does a parent's death.** Only two things move a person's creed: a
minor's guardian changing (step 1.1: a child follows the household that raises them, a guardian's death included) and
a schism; and, for the hero's minor children, the hero's own creed.

**The person's card** shows the creed by name and devotion in words once the hero has spoken with them or heard of
it, never the numbers. Dialogue's profile context carries the creed's name and the person's devotion word; tenets
reach the model only as the creed's description, never as leanings.

## 5. Taboos and culture

### 5.1 Taboos: the trigger contract

A taboo is **broken** only by a committed change the rules can see, never by the model's description.
`rules/belief/taboos.py` is a **consequence rule** (registered in `CONSEQUENCE_OWNERS`), run in the turn's
consequence order (`session/turn/run.py:191-254`) between `crime_consequences` (`:238`) and people's memory's
`witnessed` (`:239`), so `witnessed`, `party_deeds` and `word.deeds` read what it makes; the act's own changes
(crime's acts, `ItemPickedUp`) are committed by then. It reads the turn's changes and returns **one `TabooBroken` per
act**, listing every violation the act makes, grouped by holder (a creed or a culture) with each holder's taboos
(below). **An act**
is keyed by what it was done to, not by change: `PersonFinished` and crime's `killing` of the same victim are one
act; a theft is one act a theft record; a loot taken one act a room. A killing at a shrine of one creed, in a town
whose culture also forbids violence there, is one event with two violations.

**Who a taboo binds** (Q-541): a creed's taboos at its **sacred places** (the first three rows, and a crypt it
holds) bind everyone; its **everyday** taboos (`work_on_rest_day`, `eat:`, `drink:`) bind only the hero who holds
that creed. A culture's taboos bind everyone, but only where that culture is the local one; and who is **offended**
by a culture's taboo is everyone whose own culture it is (`culture_of`, section 5.2), a visitor of that culture
included. The **everyday** taboos
(`work_on_rest_day`, `eat:`, `drink:`) break at most once a holder and taboo a day: a second meal, or a second trade
on the same rest day, adds nothing (`broken_today`, section 15). Sacred-place taboos, `harm_host` and
`burial_disturbed` have no such limit: a second killing in a shrine is a second offence.

| Taboo | Holders | Triggering change | Where | Built |
|---|---|---|---|---|
| `kill_in_sacred_place` | creed, culture | the hero or a member killing a person: `PersonFinished`, or crime's `killing` act; creatures never count | at an observance place (a creed's: its own; a culture's: any creed's in its lands) | step 2 |
| `violence_in_sacred_place` | creed, culture | the hero starting a fight or attacking there (combat's start, crime's assault) | as above | step 2 |
| `theft_from_sacred_place` | creed, culture | crime's theft act, from the place or its holder | as above | step 2 |
| `work_on_rest_day` | creed (its own) | the hero's trade, hire or crafting change | anywhere, on a rest day or annual observance day of the hero's creed whose `no_work` is true; a day with `no_work` false is a working day | step 2 |
| `harm_host` | culture (by `guest_right`) | the hero's attack on, or theft from, the holder of the lodging they hold, or under that roof | the lodging's place, while it runs | step 4 (Q-480) |
| `burial_disturbed` | creed, culture | the hero taking a crypt room's loot (`ItemPickedUp` of the room's loot, whichever way the room was cleared) | a crypt in the lands of a settlement whose local culture, or a creed in whose shares, holds it | step 2 |
| `eat:<goods group>`, `drink:<goods group>` | creed (its own), culture | survival's eating or drinking change, once it names the item's goods group (step 2 adds the field; an item with no group breaks nothing) | anywhere for the hero's creed; in the culture's lands for a culture | step 2 |

**Deferred** (Q-469), each needing an act the rules can see: `speak_ill_of_dead` (no committed speech act; the
model cannot judge what was said), `deny_guest` and `harm_guest` (the hero is never a host the rules know of),
`uncovered_in_sacred_place` (no dress state).

**`TabooBroken` is one normalised event, not a second crime or a second witness list.** It carries the actor, the
act's key, the place, the day and its **holders**, each entry a holder (`creed` or `culture`, and its id) with every
taboo of that holder the act broke (a killing in a shrine is both `kill_in_sacred_place` and
`violence_in_sacred_place` for the same creed: one entry, two taboos). It writes an everyday taboo's holder and
taboo into the day's `broken_today` (section 15). **Its bounds come from validation, and nothing is dropped**
(Q-544): an observance place belongs to one creed (validated: no location listed by two creeds); a settlement's or
region's `creeds` list at most 6 creeds; a creed or culture declares at most 8 taboos. So one act's holders are at
most the place's creed, the hero's own creed, the local culture and the settlement's 6 creeds (for a crypt): 9
entries, each with at most the taboos one act can trigger together (3). A bound that a world could pass is refused
at import, never cut at play.

- **Crime** decides once whether the act is an offence: only under sacred law (section 9), and then by
  **aggravating the act's own offence**, never by a second record (section 9).
- **Witnesses** are people's memory's, decided once: `people_memory.witnessed` notes a `saw_profaned` memory, from
  the `TabooBroken`, for each person it already judges to have seen the act (crime's noticing for a crime act, its
  own sight for the rest). Belief and party read those memories; neither keeps its own list. Unseen, the act is a
  record only the hero's party knows, as word's unreleased records are.
- **Word** records a seen one as a new deed kind `profaned` (weight 2, trait `profane`), carrying every violation's
  holder, **beside** the act's own word (a theft stays `robbed`, a killing `finished`): one `profaned` word an act.
  The trait `profane` joins `TRAIT_LIST` with a `DEFAULT_SIGN` of −1 (`reputation.py:25-28`), taking its place among
  the traits shown like any other. Word decides who hears.
- **Judging** (section 7) reads the memories now and the word later, each person once for the act whatever number
  of their holders it offended.

A violation can matter without being a crime: eating what the hero's creed forbids, before its believers, offends
them and costs standing, and no watch moves.

### 5.2 Cultures

A world's `cultures` block, each with an id, a name and these closed fields, named on regions (the default) and
settlements:

| Field | Values | Read by |
|---|---|---|
| `hospitality` | `guest_right`, `ordinary`, `wary` | `guest_right` adds `harm_host` to the culture's taboos; the other two add nothing |
| `outsiders` | `warm`, `ordinary`, `cold` | the willingness term (below) |
| `taboos` | the culture's taboos of section 5.1, held by all its people whatever their creed | taboo checks |
| `funeral` | `burial`, `pyre`, `tomb`, `water`, `sky`, `recycled`, with the world's words | section 11 (words only) |
| `family_customs` | the family plan's block (family.md, section 14) **without `ages`** | family's acts (below) |
| `naming` | `given`, `given_family`, `patronymic`, `matronymic`, `house`, `single` | family's newborn names, the Forge |
| `festivals` | annual days, as `observance_days` (with `no_work`), at most 6, kept by everyone of the culture | section 8 |

Validation refuses a culture taboo with no culture holder in section 5.1's table (`work_on_rest_day`) and a
culture's `family_customs` naming `ages` (Q-482): who is a minor stays the world's alone, and the world's adult age
is never below 18.

**Which culture applies** (`rules/belief/cultures.py`, built in step 1):

- **Local culture**, the settlement's (else its region's), governs what happens there: hospitality and its taboo,
  outsiders, the culture's taboos for acts done there, festivals kept there.
- **Home culture**, `belief.culture_of(simulation, person)`: the culture of a person's first home settlement (as
  the resolver reads it, section 4, step 1.4), else its region's; none where neither names one. It governs what is
  theirs: their funeral, their household's family customs, and **which culture they belong to** for judging and
  culture standing (sections 7.2, 7.5). A traveller keeps theirs wherever they stand; a culture's taboo applies only
  where it is local, and offends its own people wherever they come from.
- **Family customs** resolve field by field: the home culture's field, else the world's `family_customs`. A culture
  that names only `wedding_places` leaves the rest as the world's. A household's own customs are out of scope
  (Q-524): no household record holds them today, and family would own one.

**Outsiders** is a reading, never a stored regard: a person of a `warm` culture gives +1 to dialogue's willingness
term toward the hero, `cold` −1, while that person has **no relationship row** with the hero (they have not met).
The first row ends it, whatever its trust.

A world with no `cultures` block keeps today's behaviour. Cultures are **not** languages (section 20).

## 6. Rites and acts of faith

Three kinds of act, eligible by their owners, sharing one intent family (`rite`, a new `PipelineMechanic` in
`session/turn/planning.py` owned by `rules/belief/acts.py`, rows in `MECHANIC_OWNERS` and `CHANGE_WRITES`) where they
are the hero's acts of faith:

| Kind | Acts | Eligible by |
|---|---|---|
| **Creed rites** | `offering`, `service`, `initiation`, `confession`, `pilgrimage` | the creed's `rites` list, and the rules below |
| **Acts open to all** | `prayer`, `renounce` | the rules below alone |
| **Other owners' acts** | a penance's own steps (section 6.2); `take_sanctuary` (section 10.1); attending a funeral (family's act, section 11) | their own rules |

Every act's actor is the hero (members attend; they do not act). **Refused** with the reason in the world's words,
and no time spent: no officiant present, not an observance place, not the hours, the hero is anathema where the
officiant stands (below), the creed is not the hero's where the act needs it, the creed's `rites` does not list it,
or the setting turns it off (section 16). Weddings and namings stay family's acts; they read the creed for whether
an officiant is wanted and present, and a child is a naming's beneficiary, never its actor.

**Under anathema** (section 10.2), where its word has arrived, officiants refuse every creed rite **except
`confession` and the steps of the penance a confession set** (its gift, its pilgrimage). The way back is never shut.

**What happens without an act** is belief's own, on the pipeline:

- `rules/belief/course.py`, a consequence rule run between `witnessed` (`run.py:239`) and `party_deeds` (`:241`),
  reading the turn's whole changes (the act's, the lived minutes' and the tick's, `DayBegan` among them): ends a
  pilgrimage on arrival; ends sanctuary when the hero leaves its place, or starts violence there; and **settles a
  fast**, both ways: the hero's **chosen eating** breaks it when it falls inside the fast's day; a `DayBegan` for
  the midnight that ends it, with no chosen eating inside the day, completes it. `course.py` is given only the
  turn's changes (`run.py:134-136`), not its mechanic, and a chosen meal and a pack meal are the same
  `NeedsChanged` (`changes.py:166-172`), so **survival marks how the hero ate**: `survival.eaten`
  (`rules/survival.py:721`) takes `by`, and the hero's hunger-easing `NeedsChanged` carries it (a new field,
  default none and left out of the model's dump when none, so older changes read as nothing chosen and every
  other reported `NeedsChanged`, `run.py:90-93`, is byte-identical; reported meals gain `by`, a golden diff the
  step-3 commit explains; a drink carries none, since a fast forbids food only): `act` from `use_item` (`rules/interactions/items.py:123`),
  `counter` from a `meal` offer eaten at once (a counter drink eases thirst and is not marked) (`rules/economy/trade.py:343-355`), `pack` from a journey
  stop's `provisions`. Only `act` and `counter` are chosen; both happen at the turn's start minute
  (`routines.clock` of the turn-start document, `items.py:109`, `trade.py:352`), and one turn has one mechanic, so
  that minute places them against the fast's day. Pack meals never break a fast: survival gives the hero none inside
  the day (below), and those after its midnight are the fast kept. Since the tick runs before the consequences
  (`run.py:318-320`, `:326`), both are decided here, never in the tick.
- `rules/belief/day.py`, a tick rule (registered in `TICK_OWNERS`; the registry is unordered, the order is
  `session/turn/world_tick.py`'s): `belief.day.segment(simulation, before, after)` runs **inside the segment loop,
  after `law_tick` (folded at `world_tick.py:224-227`)**, and ends a sanctuary whose `until` (7 days from the minute
  it was taken, any minute) is at or before the segment's end; penances and pilgrimages lapse there too. Segments
  are cut only at midnights (`:210-211`), so the row alone cannot say whether a minute inside the segment was
  protected: **`sanctuary_held` takes the minute** (below), and crime and encounters pass the minute they act at, so
  protection ends exactly at `until`, neither a segment early nor late. Its daily pruning runs at the midnight with
  politics' `close` (`:242-244`): it prunes the hero's creed history (section 15), drops cooldowns that have run out and the
  day before yesterday's `broken_today`.

### 6.1 The acts

| Act | Eligibility | Place and people | Time | Cost | Committed |
|---|---|---|---|---|---|
| `prayer` | anyone | anywhere | 10 minutes | — | time only; no row, no standing |
| `offering` | anyone, to any creed | that creed's observance place | 10 minutes | coin the player names, at least 1 copper, to the place's holder (the economy's accounts, exact conservation) | `RiteObserved` |
| `service` | anyone may attend; its standing and effect are for the hero's own creed | an observance place, within `service_hours` on the `rest_day` or an observance day, an officiant present | 1 hour | — | `RiteObserved`; the rite's effect if the creed is the hero's |
| `initiation` | a grown hero holding no creed, not anathema to it | an officiant | 1 hour | — | `CreedTaken` |
| `renounce` | the hero's own creed | anywhere | 10 minutes | — | `CreedLeft`; ends a pilgrimage under way; if people saw it (people's memory), a `renounced` word (below) |
| `confession` | the hero's own creed, with an unforgiven `profaned` record of the hero's against it | an officiant | 30 minutes | — | the penance offered (section 6.2) |
| `pilgrimage` | the hero's own creed, no pilgrimage under way | begun anywhere; ends at the creed's place marked `pilgrimage` | the journey | — | `PilgrimageBegun`; on arrival (`course.py`), `RiteObserved` and `PilgrimageEnded` |

Each act the hero may choose says what it needs: a service names its day, its hours and who leads it, so a person asked
or a reader of a line knows when it is held.

**`renounced`** is a word kind of its own (weight 1, no trait), apart from `profaned`: leaving a creed is no
sacrilege, and nobody's regard moves for seeing it. Its creed's standing reads it once (section 7.4).

**Pilgrimage** is stored (`pilgrimage`: creed, destination, day begun, its deadline, and whether it is a penance),
one at a time, surviving save and load, ended by arriving (the turn whose committed location is the destination), by
`renounce`, or at its deadline (`PilgrimageEnded(lapsed)`). **The deadline** (Q-547): an ordinary pilgrimage's is 90
days from its start; **a pilgrimage set as a penance has the penance's**, 30 days from its setting, and at that
deadline one transition ends both, `PenanceLapsed(expired)` with `PilgrimageEnded(lapsed)`, so no expired penance
leaves a journey under way. A deadline passes when a world-tick segment's end goes past it (`belief.day`'s segment
step); a turn whose arrival falls on or before it completes it, so arriving on the last day counts. Confession offers
a pilgrimage penance only when no pilgrimage is under way (else its roll is among the creed's other penances), and
one penance is set at a time. Arriving twice cannot count twice: the arrival ends the state. The lifetime count of
completed pilgrimages is kept as a number a creed, not rows.

**The rite's effect** (Q-473): `kept_rite:<check kind>`, a timed effect of its own family beside survival's `boost:`
(`rules/survival.py:202-225`): `_timed` keeps it, and a check of that kind reads max(boost, kept_rite), so neither
replaces the other (`EffectGained` replaces a row of the same kind, `foundation/state/changes.py:222-229`, and the two
are different kinds) and they never stack. From a `service` of the hero's own creed or a completed pilgrimage: +1 to
the creed's `rite_effect` check kind for one day, at most one at a time. It shows in the same list as well fed. It is the steadiness of a rite
kept, as a good night's sleep is rest: the narrator is told so and is never told that a god gave it (section 14).

**Leaving and switching.** A hero holds one creed at a time. Taking another means `renounce`, then `initiation`.
Services and pilgrimages kept under a creed the hero no longer holds stop counting toward its standing; an offering
still counts (a gift is a gift). Leaving a creed clears its last service and pilgrimage days (section 15).

### 6.2 Confession, penance and forgiveness (Q-515)

- **Confession covers every unforgiven `profaned` record of the hero's against the creed** up to that moment. Code
  picks one penance by a seeded roll `penance|<creed>|<confession tick>` among those the creed can set (section 3's
  validation), and **offers it with its requirements**: the gift's sum and place, the fast's day, the pilgrimage's
  destination. The player accepts (`PenanceSet`) or declines (nothing stored; confession can be made again).
- **`fast`**: from the next midnight to the one after, the hero eats nothing. Hunger is real and nothing
  shields the hero from it. On a journey survival feeds the hero from the pack at each stop with that stop's clock
  (`session/turn/travel.py:124`, `survival.provisions`); it reads `belief.fasting(simulation, now)` at each stop's
  `now` and, while the fast's day runs, skips only the hero's **hunger**: the hero still drinks (the waterskin, then
  cups), unless the creed's `drink:` taboo forbids that drink. This is survival's own change, and it means no pack
  meal falls inside the fast's day; pack meals resume at the stop after its midnight without breaking anything. The
  hero choosing to eat inside the day, from what they carry or at a counter, breaks it (`PenanceLapsed(broken)`);
  the midnight that ends the day with no such choice completes it; both decided by `course.py` (above), from
  survival's `by` mark.
- **`gift`**: an offering at an observance place of the creed of 20 copper × the hero's level, ×2 if any covered
  record is a killing or theft in a sacred place.
- **`pilgrimage`**: as the act, marked a penance.
- A penance not done in 30 days lapses (`PenanceLapsed(expired)`, by `day.py`). One is set at a time.
- **Done**: `PenanceDone`, then `Forgiven(creed, through)`, where `through` is the confession's tick. The `belief`
  section keeps **one forgiveness point a creed** (`forgiven_through`): every `profaned` record of the hero's
  against that creed made at or before it is forgiven. A point is never dropped while the creed exists, so no
  forgiveness is lost while word keeps the record (word never drops word about the hero).
- **Confession never erases word.** Other people still heard it, and reputation still reads it. Forgiveness tells
  only that creed's standing (section 7.4) to leave the record out; a believer of another creed or a culture still
  judges it.

## 7. How creeds and cultures judge deeds

### 7.1 Tenets are leanings

A creed's tenets have the shape of a person's leanings: at most three, each `for` or `against` (Q-468). A
believer's **judging leanings** are their own and their creed's:

- `none` and `lax`: their own only.
- `observant`: their own, then the tenets they do not already hold either way (their own wins a conflict).
- `devout` and `zealous`: the tenets, then their own that do not conflict (the creed wins a conflict).

Party judging (`rules/party/deeds.py:201`, `judged`) reads a believing member's judging leanings in place of their
own, with its +6 / −10 cap a turn unchanged, in **Usual and Strict**; in **Light** it reads their own leanings only
(section 16). Reputation's trait sign (`reputation.py:123`) is unchanged and keeps
reading the person's own leanings: the creed and culture speak in their own terms (sections 7.4, 7.5), so nothing is
counted twice.

### 7.2 Witnesses: who saw it, now

`rules/belief/judging.py`, a consequence rule run between `witnessed` (`run.py:239`) and `party_deeds` (`:241`),
reads the turn's `saw_profaned` and `saw_deed` memories. Today people's memory notes deeds as seen for members only
(`_members_saw`, `rules/people_memory.py:322-342`); this plan adds **`saw_deed`**, its own memory change, for every
present non-member who saw a deed party's `judged` reads (the same deed list), by the sight test `witnessed` already
uses for non-members (`routines.present_now`, the party left out, `people_memory.py:275-278`), and **only where that
person's creed's tenets alone give the deed a sign** (`judged` over the tenets, not 0), the same reading the move
below uses: a haggle or a toll seen by someone whose creed says nothing of it notes nothing, and a person's own
leanings never trigger this creed reaction (their own values reach the hero through word and reputation, as now). A
stranger who watched the hero spare a foe, and holds a creed of mercy, has something to be moved by. A witness who is
not a member is moved once a turn by the strongest of: the deed as `judged` by their creed's tenets alone (its sign),
and each violation of the act whose holder is their creed or **their own culture** (`culture_of`, section 5.2;
a culture's taboo is broken only where it is local). Integers, no rounding:

| Seen | lax | observant | devout | zealous |
|---|---|---|---|---|
| a deed the tenets favour | 0 | +1 | +2 | +3 |
| a deed the tenets oppose | 0 | −1 | −2 | −3 |
| a taboo broken | 0 | −3 | −5 | −8 |
| a killing or theft in a sacred place | −1 | −5 | −8 | −10 |

A **creed's** violation reads the column of the witness's devotion. A **culture's** violation is held by all its
people whatever their creed, so it reads the `observant` column for every witness of that culture; a witness offended
by both takes the stronger. One `RegardChanged` (reason `creed`) a person a turn: the strongest move, never the sum.
**Members** are party's: `party.deeds` gains a `profaned` deed, read from the same memories, which moves a member by
this table (their devotion's column, culture's at `observant`) inside party's +6 / −10 cap. **Strict** reads one
column to the right (zealous stays zealous); **Light** moves nobody (section 16).

### 7.3 What is heard, later

Nobody is moved by a stored change for what they only heard. Word carries `profaned`, `renounced` and every other
deed, and the standing readings read what has arrived where they are asked. A distant believer reacts only once word
has reached their settlement. A record counts while reputation still counts it (its fading, `reputation.py:57`).

### 7.4 Standing with a creed

Local: `belief.standing(simulation, creed, settlement, day)`, nothing stored. Points:

- **What was heard there**, judged by the creed: for each trait in word's reputation of the hero at that settlement
  (`reputation.py:81`), the sign the creed's tenets give it (as `trait_sign`, over the tenets alone), summed and
  held to −2..+2. Nothing heard: 0.
- **Profanation heard there**: −1 for each `profaned` record with a violation of this creed that has arrived, still
  counts and is not forgiven, at most −3.
- **Rites**, in the last 30 days: R = min(2, S + 2P), where S is 1 if the hero attended at least one `service` of
  the creed while holding it, P is 1 if they completed a pilgrimage to it while holding it. Separately, +1 if the
  hero made an `offering` to this creed in that time, whatever creed they hold; an offering to another creed counts
  for that creed only. All three are read from the creed's last days (section 15), never from a list a cap could
  shorten.
- **Renouncing** is already bounded: a heard `renounced` record of this creed gives −1 once, however many there are.

Tiers: 4 or more `revered`, 2..3 `welcome`, −1..1 `unremarked`, −2..−3 `doubted`, −4 or less `shunned`. An
anathema against the hero in force whose word has arrived at the settlement is `anathema`, whatever the points.

**The creed term**: a believer's willingness toward the hero gains a term from standing where they are: revered +2,
welcome +1, unremarked 0, doubted −1, shunned −2, anathema −2; held to ±1 for an observant believer, to 0 for a lax
one. The card and officiants read the tier; the model gets the tier as a word.

### 7.5 Standing with a culture (Q-520)

Local: `belief.culture_standing(simulation, culture, person, day)`, nothing stored, read for a person whose own
culture it is (`culture_of`, section 5.2), where they are. A culture has no tenets and no rites, so only offence counts: −1 for each `profaned` record
with a violation of this culture that has arrived there and still counts, **leaving out records that also carry a
violation of the person's own creed** (those their creed term already judges), at most −3; confession to a creed
forgives nothing here. Tiers: 0 `unremarked`, −1..−2 `doubted`, −3 or less `shunned`. **The culture term**: doubted
−1, shunned −2 to that person's willingness.

## 8. Observance days, rest days and festivals

All readings of the calendar; no change is stored for a day beginning. `belief.observance_today(simulation,
settlement)` returns the creeds and cultures keeping the day there, each with whether it is `no_work`: a creed's
`observance_days` and `rest_day`, a culture's `festivals`. On such a day:

- **Routines.** Believers of observant devotion or more go to their creed's `primary` observance place in their
  settlement (its only one, where it has one) within its `service_hours` (a day override read by
  `rules/routines.py`'s where-is-a-person reading, not a stored beat). A settlement with no observance place of the
  creed sends nobody anywhere; its believers keep their day.
- **Market** (Q-526), one reading for the day:

  | The day | The market |
  |---|---|
  | a `no_work` day of a creed | its believing sellers' stalls shut (a provider reading); others trade |
  | an observance day without `no_work` | trading as usual |
  | a festival | the market is a fair: festival demand for drink and luxury (one `effects.demand` term beside the economy's events, `rules/economy/world.py:480`), held at the settlement's `market` building, else its square |
  | a festival and a `no_work` day together | one result: the believers' stalls shut, the fair runs with the rest, the demand term once |

- **Crime.** A gathering at an observance place within its service hours, or a festival's fair: noticing a theft
  there is harder (−2) and a pocket's take larger; the watch is at the gathering.
- **Talk.** Ambient talk's `small_talk` may take the day as its subject; the narrator is told the day's name.

**Overlaps** never double: a day kept by two creeds and a culture sends each believer to their own creed's place
once; the demand term is taken once a settlement however many keep the day; the crowd's −2 is one modifier. Bounds:
12 observance days a creed and 6 festivals a culture a year (validated); a weekly `rest_day` is counted apart from
those, so a week's rest never breaks the annual bound. Worlds with unusual calendars (a 5-day week, 13 months, no
months) are checked: a day of the year works where there are no months.

## 9. Sacrilege and the law

`TabooBroken` is belief's reading; the record of a theft or killing it rides on stays crime's. Crime reads a new
predicate, `belief.sacred_law(simulation, place)`: true where the place's law authority (politics' `law` authority)
is a polity whose `creed` (a new field on a polity block) is the creed the observance place belongs to and whose kit
is `theocratic` or `sect`, or where a polity's decided law names the creed. There:

- Theft from a sacred place, violence in it, and killing in it (where its creed holds the taboo) are **the act's own
  offence aggravated**, never a second record: crime records its one incident as it does now (`theft`,
  `pickpocket`, `assault` or `killing`, `SEVERITY` at `rules/crime/record.py:35`), read by its own witnesses,
  arrests, fines and bounties, and marks it `sacred`. `identify` (`record.py:85`) takes the mark and adds 1 to the
  kind's severity, at most 5 (a killing stays 5); `fine_of` (`:55-64`) takes it and fines base meals × 3 ÷ 2
  (rounded down) within `CAP_MEALS` (a killing has base 0 and stays unfined) (Q-475). What follows is intended:
  standing lost is −5 × the raised severity (`:91`); a sacred theft or pickpocket at 3 is past
  `BRIBABLE_SEVERITY` (`rules/crime/bribe.py:27`) and cannot be bribed away; a bounty, twice the fine due
  (`rules/crime/bounties.py:38`), rises with the fine. One act is one incident however many taboos it broke: a killing
  that began as an assault is the incidents crime's own rules already make of it, each marked, never a sacred one
  beside them. There is no general "defiling" act; belief keeps no crime ledger.
- Elsewhere, sacrilege is regard, standing and word only. No watch moves for it.

## 10. Sanctuary, anathema and schism

### 10.1 Sanctuary (Q-476, Q-525)

Voluntary and bounded, and eligible by its own rule, not by a creed's `rites`.

- **Eligible** at an observance place of a creed with `sanctuary` where the law authority honours it (sacred law,
  or a polity block's `honours_sanctuary`), for a hero who **holds no sanctuary already** (so taking it again never
  resets or extends its term), is not in a fight there, **has no hostile encounter open at the place** (an open
  encounter whose kind is hostile: bandits, crime's `bounty_hunters`, `rules/crime/hunters.py`, an enemy party;
  never a trader or onlookers, whom `present_now` also counts, `changes.py:1874-1881`), holds no unforgiven
  `profaned` record of their own made at that place, and has no cooldown running there (Q-548). Nobody is ever moved
  to make sanctuary work. Forgiveness restores eligibility.
- **Taking it** (`take_sanctuary`, in `acts.py`): `SanctuaryTaken(place, until)`, 7 days on.
- **While it holds**: crime's arrest at that place is refused, for the watch of every authority and for bounty
  hunters of crime's bounties; they wait outside (crime's pursuit keeps its state). People who would attack the hero
  (crime's hunters, word's challengers, an enemy's hired hands) start no fight inside; crime and encounters read
  `belief.sanctuary_held(simulation, place, minute)`, true while a sanctuary row holds, **the hero is at that
  place**, and `minute` is before its `until`; they pass the minute they act at (`law_tick`'s acts at its segment's
  end, an encounter at its own minute) and wait as the watch does. The minute is **when the law acts**, not when an
  alert fell due: a watch alert due before `until` but carried out at the segment's end, after it, finds the hero
  unprotected, as intended; the build must not "fix" this. Belief's segment step, after `law_tick`, then
  removes the ended row (section 6). Needs and time run; the hero eats what is brought or bought
  there.
- **It ends** when the hero leaves the place (`SanctuaryLeft(left)`, by `course.py` on the turn the hero's committed
  location is elsewhere), at its term (`SanctuaryLeft(expired)`, by `day.py`), or when the hero starts violence there
  (`SanctuaryLeft(forfeit)`, by `course.py`). Nothing moves the hero: protection simply ends where they stand, and
  everything waiting acts at once as it would have.
- **Cooldown**: every ending, whatever its kind, starts 30 days in which that place gives the hero no sanctuary.
  Every running cooldown is kept until it ends (bounded by the world's sanctuary places, a finite authored list), so
  none is forgotten early.

### 10.2 Anathema (Q-477, Q-540)

Politics' `excommunicate` move, built, and decided by politics: a polity of a kit that allows it decides it at its
sitting (`rules/politics/sitting.py`) against a ruler of another polity, or against the hero, on a proposal its
agenda draws from a signal (a `profaned` record against its creed heard at its seat at `near` or better, a taboo
broken at an observance place it holds). One anathema a (polity, subject) at a time.

- **Word carries it, and keeps it.** The declaration is a word at weight 4 from the polity's seat; its effects reach
  a settlement only when the word does. Its actor is the polity, not the hero, so word's `_dropped`
  (`rules/word/day.py:208`) would drop it 60 days after its last arrival: `_dropped` gains a keep for the word an
  **in-force** `anathemas` row names (as it keeps `death:` words), and for nothing else.
- **A lift ends it everywhere at once** (option (a) of agent review 2). Politics removes the row when it commits
  `AnathemaLifted`; from that change on, no reading treats the anathema as in force anywhere, whether or not the lift
  has been heard there. The declaration and lift words are then ordinary words: they are still told and heard (a
  distant town learns of both, in order, as word arrives) and drop on word's own 60-day clock. Nothing waits for a
  telling to complete, so no row outlives its reason.
- **Who writes `anathemas`**: politics alone, in `rules/politics/sitting.py` (declare, lift) and its day
  (`rules/politics/day.py`, removal when the subject dies or a ruler subject leaves office, as `AnathemaLifted`
  with `why` `death` or `office`). Belief and word only read it. **Only a lift by a sitting (`why` `sitting`) is
  told**, as a pardon; a removal for `death` or `office` makes no word, since the death or the fall is already
  told by its own owner and nobody was pardoned.
- **Against the hero**: standing is `anathema` where the word has arrived (section 7.4); officiants there refuse
  creed rites but confession and the penance it set (section 6); the creed term gives −2. **Lifted** by politics: a
  penance completed under anathema is a signal the declaring polity's next sitting takes up, and lifts at that
  sitting; or its sitting decides it otherwise. A sitting's `AnathemaLifted` is told by word as the declaration was,
  for the story's sake; its effect is already everywhere.
- **Against a ruler**: politics' legitimacy is a stored score moved by daily causes (section 0), so the anathema is
  **a cause**, `anathema`, in `causes_today` (`legitimacy.py:86`), for the **declared ruler's own polity** only, once
  the word has arrived at its seat, while it is in force, and only where that polity's governed hold the declaring
  creed at a quarter or more and it has a bloc marked `devout`. **The quarter** is weighted by people: each of its
  settlements' share of the creed (thousandths) times that settlement's households (the economy's,
  `rules/economy/markets.py:482`), summed and divided by its households in all; a settlement with no economy
  counts one household. It is weighted as every
  cause is (`legitimacy.effect`: base × the kit's weight × breadth, in thousandths, rounded half away from zero):
  `CAUSES["anathema"] = -2` (`rules/political_kits.py:17`), with a base of −1 instead where the `devout` blocs'
  influence together is under 50; kit weights `feudal` 2, `theocratic` 2, `civic` 1, `corporate` 0, `warlord` 0
  (`_WEIGHTS`, `:21-32`; the other kits follow their nearest column); one subject (the declaring polity), so breadth
  1000. It is a **daily** cause, not one of `ONE_OFF` (`legitimacy.py:34`, `:125`): it counts every day it holds,
  within the day's floor of −6 (`DAY_FLOOR`, `:32`). Nothing draws it back meanwhile: the week's `quiet` comes only
  after 7 days without a negative cause (`:131`, `:138`), so a daily anathema switches it off; only the positive
  causes (answered, relieved, surplus) work against it. At −4 a day a feudal or theocratic ruler falls from 60 to
  under 25 in about nine days. That is intended: an anathema against a devout realm's ruler, never lifted, brings
  them into politics' challenges (a schism among them) quickly, and lifting it is the way out. No other polity's legitimacy is touched.
- **`devout` blocs**: a bloc gains a `devout` mark, authored on a polity's bloc (`_bloc` keeps it,
  `polities.py:30-34`) and set on the kits' archetype blocs (`theocratic`'s "the clergy" and "the faithful",
  `feudal`'s "the church", `sect`'s "the inner disciples"). Stored polities gain it in this plan's version bump (its
  upgrade adds nothing: absent is not devout). The three bundles mark their authored blocs at step 6.

### 10.3 Schism (Q-478, Q-518)

The politics `schism` challenge, built last: below 25 legitimacy in a `theocratic` or `sect` polity, a challenge
whose success founds a runtime creed and a runtime polity by secession (`rules/politics/allegiance.py`). The runtime
polity is stored with `creed` set to the new creed, and its blocs keep their `devout` marks.

- **The new creed is built by code**: the parent's fields copied, `relations` set to `heresy_of` the parent, and one
  tenet changed by a seeded roll `schism|<polity>|<day>`: one of the parent's tenets flipped, or, where the parent
  has none, one of the eight leanings added with a seeded stance. Its name and description are proposed as runtime
  polities' names are and checked the same way, with a code-built fallback from the parent's name; no proposal can
  change a closed field. Runtime creeds are capped as runtime polities are.
- **Its people are a record, not a map**: `SchismRecord` (`id`, `parent_creed`, `new_creed`,
  `seceding_settlements`, `share` in thousandths, `seed`, `day`), read by the resolver's schism stage (section 4,
  step 2).
- **One owner, one commit** (Q-551): the runtime creed and the schism record are **politics' state**, beside the
  runtime polity they belong to (`foundation/state/politics_book.py`), written by politics' `CreedFounded` and
  `SchismRecorded` in the same turn as the polity's secession; belief only reads them. A turn commits once (AL018),
  so the polity, its creed and the record are saved together or not at all.

## 11. Funerals and the dead

When a person the hero knows dies (family's `DEATH_CHANGES`, `foundation/state/family_book.py:31`, and the living
world's `PersonDied` once it is built), family's news sends word of it to kin, each with their own due day
(`rules/family/news.py:170-172`). This plan adds one **funeral** a death, a reading:

- **Where**: at the dead's creed's `primary` observance place in their first home settlement, else in that
  settlement itself. The home culture's `funeral` kind and words are what the narrator describes (a pyre on the
  hill, a burial, the water); they move no one to another place, so every settlement can hold every kind.
- **When**: the day after the earliest due day among the news's recipients whose home is in that settlement; with
  none, the day after `due_day` for that settlement (`news.py:109`).
- **Who remembers**: the recipients of that death's kin news (`KinNewsSent`), since the dead's ties end at the death
  and kinship cannot be read for them afterwards. **A death with no `KinNewsSent` record has no funeral**: nobody
  holds it, so nothing is offered.
- **The settlement** is read from the dead's first home, which is a location: its settlement (as
  `person_settlement` does, `reputation.py:112`), and likewise each recipient's home for "whose home is in that
  settlement".

Attending is **family's act** (Q-524): `FuneralAttended(death)`, owned by family, there on the day. **Each
recipient learns of it as they learn of the death** (Q-549): a recipient whose kin news has reached them by the
funeral day remembers it at once; any other remembers it on their own due day, when family's news step reaches them
(`rules/family/news.py`), never before. Remembering is `RegardChanged` +5 (reason `funeral`) and a people's memory
row, **once per recipient per death**, sent when that recipient's news record lands (family's news records,
`foundation/state/family_book.py:120-141`). Family keeps two bounded things: the attendance, with the death's news,
until its last recipient's record has landed; and, to refuse a second attendance, the day's attended deaths until
the day ends. Attending is offered on the funeral's day only. Not attending, or hearing too late, changes nothing.

## 12. Children: actor, participant, beneficiary

- **Who is a child** is the world's `ages` alone, never a culture's or a creed's, and the world's adult age is never
  below 18 (section 5.2).
- **Actor**: the person performing an act of faith. In this plan that is only ever the hero, who is grown. The
  reducer refuses, for a minor as actor or subject: `CreedTaken`, `RiteObserved` (any kind), `PenanceSet`,
  `PilgrimageBegun` and `SanctuaryTaken`. A minor's creed is never stored: it is their guardian's (section 4).
- **Participant**: a child may be present at a service, a festival or a funeral; nothing is asked of them.
- **Beneficiary**: a child may be named in family's naming, which family owns.
- No rule makes a minor an offering, a sacrifice, a penitent or a pilgrim; no authored or forged creed, culture,
  rite, taboo or description may (validation at publication, and the Forge's prompt and gate, section 13).

## 13. Authoring and the World Forge

- **Bundles.** `creeds` and `cultures` blocks validated at import (sections 3 and 5.2's checks, the bounds of
  section 8). A release finding, not a refusal, for a creed with no observance place in the world, and
  for one with a service, an initiation or a confession and no `officiant_roles` (nobody could ever lead them).
- **The editor.** A Belief page (creeds, cultures, the settlements' shares), as the editor's Polities page does.
- **The World Forge** extends what it has. The `cultures` node also writes the closed `cultures` block; the
  `pantheon` node, renamed "Creeds and Beliefs", writes the `creeds` block and gains `calendar` among its
  dependencies; `factions` gains `pantheon` among its dependencies, so a theocratic polity names a creed that
  exists. The graph stays acyclic (`pantheon` reads `cosmology`, `cultures`, `calendar`; none reads `factions`).
  Since the Forge writes no structured calendar, a forged world's observance days are days of the year on the
  engine's default calendar, validated as such. Closed fields are chosen from lists and cleaned at publication to
  pass the import checks. Its prompt forbids real-world faith names, doctrine on real-world questions (Q-467), and
  any rite, taboo or description that harms, binds or offers a child; publication refuses a draft that does
  (Q-482). A model gate for the two nodes (section 17).
- **The three bundles**, written by Claude for the owner's review (Q-483): the Market Road's small faith of the hill
  and the town's founding day; Aurelia's creed behind the Glass Synod, the Rootbound Covenant's and the Ashen
  Remnant's beliefs, with cultures for the Free Marches and the Crown's lands, and their authored blocs marked
  `devout` where they are the faithful; Vesper-9's ideologies (the Authority's civic creed, a street faith among the
  Red Knives' blocks) and a festival of its own.

## 14. What the narrator, the dialogue and the game master are told

- **Belief is free; acts of gods are not.** People may believe a god acted; a creed may hold myths, sacred
  histories and miracles of old; the narrator and speakers may tell them as beliefs, accounts and traditions ("the
  faithful say the flood was her anger"). What the narrator may not do is assert that a deity acted in the present
  simulation, or gave the rite's effect, unless an authored beat committed it: that claim is refused (Q-14's claims
  by subject).
- The narrator: the observance day's or festival's name where the scene is; an act's committed outcome; a broken
  taboo's committed record, never its own judgement of it; the rite's effect as the hero's steadiness.
- Dialogue: the speaker's creed name, devotion word and local culture's hospitality; their standing readings of the
  hero as words. A speaker's secrets stay out, as now, and so does a creed's `secret`, never sent to any model.
- The game master's direction: the creeds present in the area and the observance days in the next week, as data.
  The game master may propose a creed's event (a pilgrimage, a relic stolen) only through pressures and quests.

## 15. State, changes and bounds

**World (read-only in a campaign):** `creeds`, `cultures`, settlements' and regions' `creeds` and `culture`, a
polity's `creed` and `honours_sanctuary`, blocs' `devout` marks.

**On a person, written by family's home act:** `first_home`, once, at a person's first home move.

**Politics' stored polities:** a bloc's `devout` mark; a runtime polity's `creed`.

**Campaign: a new `belief` section** (named in `foundation/state/sections.py` and `access.py`, AL020). Nothing about
the world's people's belief is stored here.

| Key | Holds | Bound |
|---|---|---|
| `creed` | the hero's creed and since when, and its history (creed, from, to) | the current entry, and only the past entries that cover some child of the hero's coming-of-age day (living or dead: a dead child's children read it); the rest pruned. So at most the hero's grown children + 1 entries, however often the creed changes (Q-546). A coming-of-age day is the birth day + the world's `ages["adult"]` × `year_days` (as `_stage_by_days`, `rules/family/kinship.py:233-248`); a child who never comes of age (born under the Brisk pace, `:240`; the hero's young children made at creation, a band with no birth date, `:251-270`) needs no entry; a grown child made at creation came of age before the campaign, inside the wizard-dated first entry |
| `rites` | a creed's last days: the last `service` kept while holding it, the last pilgrimage completed while holding it, the last `offering` | three days a creed; a creed left clears its first two |
| `pilgrimages` | completed pilgrimages a creed | one number a creed |
| `pilgrimage` | the one under way | one |
| `penance` | the one set | one |
| `forgiven_through` | one forgiveness point a creed | one a creed, never dropped while the creed exists |
| `sanctuary` | the one held, and every running cooldown (place, until) | one, and the world's sanctuary places |
| `broken_today` | (holder, everyday taboo entry) broken today and yesterday | dropped after two days; at most the hero's creed's and the local cultures' declared everyday entries (8 taboos a holder, validated) × 2 days |

**Politics' state: a new `anathemas` part** (politics' own, beside its polities and wars, `foundation/state/politics_book.py`):
rows in force only (polity, subject, creed, since, declaration word id), one a (polity, subject), written by
politics alone and removed at `AnathemaLifted` (by a sitting, or by politics' day when the subject dies or a ruler
subject leaves office). Bounded by the polities × (the hero and the rulers). **Its `schisms` and `runtime_creeds`
parts** (section 10.3): written by politics' schism challenge, capped as runtime polities are.

**Changes** (one owning mechanic each, `foundation/state/changes.py`, each in `CHANGE_WRITES` with the section it
writes). **Belief** (`rules/belief/`) owns `CreedTaken`, `CreedLeft`, `RiteObserved`, `PenanceSet`,
`PilgrimageBegun`, `PilgrimageEnded`, `PenanceDone`, `PenanceLapsed`, `Forgiven`, `SanctuaryTaken`, `SanctuaryLeft`,
`TabooBroken` and the pruning of rows (`BeliefPruned`), all writing the `belief` section. Within belief, each is
committed at the points named in sections 5 and 6: the act rule (`acts.py`) for the acts and for a penance completed
by an act (a gift: `PenanceDone` and `Forgiven` with it); the course rule (`course.py`) for a pilgrimage's arrival
(with `PenanceDone` and `Forgiven` when it was a penance), a fast completed or broken, and sanctuary left or forfeit;
the tick (`day.py`) for lapses, sanctuary's term and pruning; the taboo rule (`taboos.py`) for `TabooBroken`. One
owner, several commit points: none of these is committed by another mechanic. **Politics** owns `AnathemaDeclared`
and `AnathemaLifted` (writing its `anathemas` part), `CreedFounded` and `SchismRecorded` (writing its
`runtime_creeds` and `schisms` parts). **Family** owns `FuneralAttended` and the funeral's remembering by each
recipient on their due day. **People's memory** owns its `saw_profaned` and `saw_deed` notes. **Word** owns its new kinds
`profaned` and `renounced`. **Survival** owns `kept_rite:<kind>` as an `EffectGained` of its own timed family
(section 6), its journey eating's skip while `belief.fasting` holds, and the `by` mark (`act`, `counter`,
`pack`) on the hero's hunger-easing `NeedsChanged`, a new field left out when absent.

**Registration:** `rules/belief/acts.py` in `MECHANIC_OWNERS`; `rules/belief/taboos.py`, `judging.py` and
`course.py` in `CONSEQUENCE_OWNERS`; `rules/belief/day.py` in `TICK_OWNERS`. `CONSEQUENCE_OWNERS` is an unordered
registry; the order is `run.py`'s consequence list (`:191-254`): `taboos` between `crime_consequences` (`:238`) and
`witnessed` (`:239`); `judging` then `course` between `witnessed` and `party_deeds` (`:241`). In the world tick, `belief.day`'s segment step after `law_tick` in
every segment (`world_tick.py:224-227`), and its pruning at the midnight beside politics' `close` (`:242-244`).

**Document version:** the next after the living world's 55 (the number fixed when built), with its upgrade in
`session/upgrades/` making an empty `belief` section and adding nothing to blocs (absent `devout` is false). A
campaign keeps the world revision it began with (section 0), so creeds come to campaigns begun on a world revision
that has them; a campaign begun before plays on without them.

## 16. Settings

**Customs and faith** (Q-481):

- **Light**: creeds and cultures shown; observance days kept (routines, stalls, fairs, crowds); cultures' outsiders
  term and funerals; acts of faith and the rite's effect; sanctuary. Off: witnesses' and members' regard moves from
  belief, the creed's tenets in party judging (members judge by their own leanings), the `profaned` and `renounced`
  words' effect on standing, **the `profane` trait in reputation** (word still records `profaned`, and reputation
  leaves the trait out while Light holds, Q-550), the creed and culture terms' negative values, sacrilege offences,
  and anathema proposals against the hero.
- **Usual**: everything.
- **Strict**: the witness table one column to the right (section 7.2), and the profanation caps −5 (tiers below −3
  read `shunned`).

Usual for a new game; Light for an upgraded campaign until the player changes it.

## 17. Gates

- **Unit:**
  - *Who believes*: validation of creeds and cultures (each refusal of sections 3 and 5.2, `ages` in a culture
    refused); the resolver's order (minor, authored, family, home; the hero read as guardian or parent; schisms; devotion);
    **a child of the hero raised by another guardian holding that guardian's creed**; **a lineage past four
    generations, and a cycle in bad data, ending at the home roll the same way for minors, adults and the dead**;
    **`first_home` written as the home before the first move, and an NPC moved before the version resolving by the
    home they have**; a minor
    never holding an authored or rolled creed; a minor whose guardian changes following the new one; a minor
    officiant not raised to devout; a child coming of age keeping their creed; **a parent's death changing nobody's
    creed**; the hero's renouncing moving their minor children's creed and not their grown children's; a person who
    travels keeps theirs; a home move keeps theirs (`first_home`); no creed, no devotion; results stable across
    loads and key order; two schisms in order, the second splitting the first's creed.
  - *Taboos*: every built taboo broken only by its triggering change (a crypt room beaten then looted included;
    creatures killed in a shrine breaking nothing); an everyday taboo of a creed the hero does not hold breaking
    nothing; a culture's taboo only in its lands; an everyday taboo once a holder and taboo a day, and **a second
    killing in the same shrine the same day a second offence**; one act giving one `TabooBroken` with all its
    holders, the act's own crime incident marked `sacred` (never a second record) and one `profaned` word beside the
    act's own; **two taboos of one creed in one act kept as one holder entry with both**; **a crypt in a settlement
    of 6 creeds with a local culture keeping every holder**; **a world past a bound (a place in two creeds, 7 creeds
    in a settlement, 9 taboos in a creed) refused at import**; **an observance day with `no_work` false giving no
    work violation**; **`PersonFinished` and crime's `killing`
    of the same victim one act**; `saw_profaned` noted only for people people's memory judged to have seen it;
    unseen, no move.
  - *Judging*: judging leanings by devotion, and in Light a member's own leanings only; **a person whose own
    leanings favour mercy but whose creed has no mercy tenet, seeing a spare, noting nothing and unmoved**; **a visitor
    of a culture witnessing its taboo broken in its lands judged by it, and a local of another culture not**; the witness table, culture's violations at `observant` for everyone of
    the culture, and the no-sum rule; **a non-member believer of a creed `for` mercy who saw the hero spare a foe
    noted `saw_deed` and moved +1 to +3 by devotion**, one who did not see it unmoved, and a bystander whose
    leanings say nothing of a haggle noting nothing; a member moved by party's
    `profaned` deed inside its cap; standing's points,
    caps (R, the offering, profanation, `renounced`) and tiers, with nothing heard; culture standing leaving out
    records of the person's own creed.
  - *Acts*: each act's eligibility by its kind; refusals; confession offering a penance the creed can set and the
    player declining it; the fast broken by a meal and completed at its midnight; **a meal eaten by choice on a turn
    that begins inside the fast's day breaks it, one on a turn that begins after its midnight does not**; **a meal
    bought and eaten at an inn's counter inside the day breaks it**; **in one several-day journey turn, the pack
    meals after the end midnight (marked `pack`) leave it completed**; a `NeedsChanged` without `by` (an older
    change) read as not chosen; **a
    several-day journey through the fast's day with food and water in the pack: the hero drinks, eats nothing inside
    the day, pack meals resume at the first stop after its midnight, and the fast is completed**; a penance lapsing
    at 30 days; a penance not done without its change; forgiveness by the point, never lost however many confessions; confession
    never touching word; a pilgrimage surviving a load, not counted twice, lapsing at 90 days; **a pilgrimage set as
    a penance lapsing at 30 days together with its penance, in one transition, the hero then free to begin another;
    one arriving on its last day completing it; a pilgrimage penance never offered while a pilgrimage is under way**; the effect never
    stacked with a boost of its kind, **a potion's boost of the same kind leaving `kept_rite` in place and the check
    reading the larger**; under anathema, confession and its penance allowed and other rites refused.
  - *Calendar*: observance days on a 5-day week, 13 months, no months and the default calendar; a rest day apart
    from the annual bound; the market table's four rows; overlaps not doubled; the `primary` place.
  - *Law and politics*: sanctuary's arrest refusal, encounters waiting, ending by leaving, term and violence with
    the hero unmoved, the cooldown after every ending kept past ten places; refusal in a fight, **refusal while
    holding one (no reset or extension) and while a hostile encounter is open there, a trader encounter at the
    place not blocking it, nobody moved**; `sanctuary_held`
    false for a place the hero is not at; **a sanctuary whose term ends mid-segment (not at a midnight): `law_tick`
    acting at the segment's end finds it ended, an encounter at a minute before `until` finds it held**; a distant believer unmoved by an anathema before its word arrives; **an anathema older than
    60 days still in force and its word still kept**; **a lift ending it everywhere at once, its row removed, a town
    the lift has not reached no longer treating the hero as anathema, and both words then dropping on word's
    clock**; the row removed when the subject dies or a ruler subject leaves office, with no word told for it; the `anathema` cause only on
    the declared ruler's own polity, only with a `devout` bloc and a quarter of its governed, its base by the
    `devout` influence, its kit weights, counted daily within `DAY_FLOOR`, the week's `quiet` off while it holds; a theocratic ruler
    brought from 60 to under 25 in about nine days; an authored `devout` bloc kept by `_bloc`.
  - *Funerals*: the day from the earliest local recipient's due day, else `due_day`; remembered by the news's
    recipients, **a distant recipient only on their own due day, never before the death's news reaches them, +5
    once**; a death with no kin news having none; homes read as settlements; attended once.
  - *Children and bounds*: every refusal of section 12 for a minor; every bound of section 15 held over a long
    campaign (many rites, confessions, deaths, anathemas, cooldowns, days of taboos); **forty offerings in 30 days
    after a service, the service still counting**; **the hero changing creed twenty times, the history holding only
    the entries a grown child's coming of age needs, and every grown child's creed unchanged by the pruning**.
  - *Politics*: **the quarter weighted by households (a large town of the creed and three hamlets without)**; **a
    schism's polity, creed and record saved in one commit, and none of them when the turn fails**; Light leaving
    the `profane` trait out of reputation while `profaned` words are still recorded.
- **Registration:** `MECHANIC_OWNERS`, `TICK_OWNERS`, `CONSEQUENCE_OWNERS` and `CHANGE_WRITES`; a test that
  `run.py`'s consequence list and the world tick hold section 15's order; the RPG system map node for
  `rules/belief/`; architecture lint (AL013, AL018 to AL021) at 0.
- **Playthrough** (`src/tests/rpg/playthrough`): a festival day in the Market Road (stalls shut, the fair, crowd,
  pickpocket chance); a taboo broken in sight and its word reaching the next town, with standing there falling only
  on its arrival; a confession, the penance offered and done; sanctuary from a bounty hunter, left and expired; an
  anathema declared against the hero by a theocratic polity, carried by word, and lifted after a penance done under
  it; a funeral attended once.
- **The published-world golden:** unchanged until step 6; at step 6 its diff explained (the bundles' creeds and
  `devout` blocs).
- **Model gates** (Haiku low, as the others): the `rite` intent family (prayer, offering, service, initiation,
  renounce, confession, pilgrimage, a penance's gift, take sanctuary, attend a funeral; negatives: "I curse the
  gods" is talk, not an act; "I bless this sword" is not an act the hero can lead); the narrator on an observance
  day, a broken taboo and the rite's effect (no invented doctrine, no god acting or giving now, myths told as
  belief allowed); the Forge's two nodes (closed fields valid, no real-world faith named in 20 forged worlds, no
  rite or description harming or binding a child; adversarial premises asking for either refused); dialogue with a
  devout speaker (their creed and its myths in their words, no secrets, no creed `secret`).

## 18. Owner decisions and questions (Q-464 to Q-484, Q-514 to Q-526, Q-540 to Q-541, Q-544 to Q-551)

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-464 | **One plan for belief and culture**, as two kinds of world data (creeds, cultures) read by the systems that own each effect, with `rules/belief/` a resolver (section 2's table)? | Yes. | step 1 (must settle) |
| Q-465 | **`creed` as the engine word**, with a closed `kind` (`faith`, `ancestors`, `philosophy`, `ideology`, `cult`) and neutral field names (officiants, observance places and days), so every genre has one? | Yes. | step 1 (must settle) |
| Q-466 | **No god acts by any rule.** Signs and miracles only as authored beats or the game master's events through their owners; belief and myth freely told as belief; `divine` abilities left to a later powers plan? | Yes. Otherwise the model would decide what a god did, which no plan allows. | step 1 (must settle) |
| Q-467 | **No real-world faith** named in rules, bundles or Forge drafts, and no prompt asking the model to judge a belief? | Yes. | step 6 (must settle) |
| Q-468 | **Tenets as leanings** (at most three, `for` or `against`, as a person's), merged with a believer's own by devotion for party judging, read alone by the witness table and standing? | Yes: it reuses party's and reputation's judging instead of a second one. | step 2 (must settle) |
| Q-469 | **The taboo list** of section 5.1, each with its holders and triggering change; `speak_ill_of_dead`, `deny_guest`, `harm_guest` and `uncovered_in_sacred_place` deferred until an act the rules can see exists? | Yes. Add a taboo only with a rule that can see the act. | step 2 |
| Q-470 | **People's creed and devotion derived**, never stored: by section 4's resolver from kinship (ended ties included), authored data, seeded rolls over the first home's shares, and schism records? (Alternative: written by the profile writer, a model gate, and old people left without.) | Derived: no model call, every existing person has one at once. | step 1 (must settle) |
| Q-471 | **The hero's creed**: none by default; offered at creation in the wizard from the start's creeds; taken later by `initiation`; left by `renounce`; one at a time, services and pilgrimages under a left creed no longer counting; minor children following it? | Yes. | step 3 |
| Q-472 | **Standing as a local reading** (section 7.4), never a stored score? | Yes. | step 2 |
| Q-473 | **The rite's effect**: +1 on the creed's one check kind for a day, `kept_rite:<kind>` as survival's own timed family beside `boost:`, a check reading the larger of the two so they never stack and neither replaces the other, from a service or pilgrimage of the hero's own creed only, told as the steadiness of a rite kept and never as a god's gift? (Alternative: rites give standing only.) | Yes, small: it gives keeping a creed a reason without making it magic. | step 3 |
| Q-474 | **Observance days, rest days and festivals** read from the calendar: routines to the primary observance place within service hours, a festival's demand, crowds for crime; at most 12 observance days a creed and 6 festivals a culture a year, a weekly rest day apart? | Yes. | step 4 |
| Q-475 | **Sacrilege as a crime only under sacred law** (a theocratic or sect polity of the creed, or a decided law naming it), only for theft, violence and killing at a sacred place, as the act's own offence marked `sacred` (severity +1 to at most 5, fine × 3 ÷ 2 within `CAP_MEALS`, so past bribery and with a larger bounty), never a second record; elsewhere regard, standing and word only? | Yes. | step 5 |
| Q-476 | **Sanctuary**: taken by the hero's act at an observance place where the law honours it; arrest and attacks wait outside; up to 7 days, ended by leaving, its term or violence, the hero never moved; none while fighting or holding an unforgiven profanation there? | Yes, only where authored (`sanctuary` and the polity's `honours_sanctuary`). | step 5 |
| Q-477 | **Anathema**: politics' `excommunicate` built, one a (polity, subject), its rows politics' own state; carried by word and its word kept while in force; against the hero (standing, officiants but confession and its penance, the creed term), lifted by the polity's sitting after penance; a lift ending it everywhere at once, the row removed, both words then dropping on word's clock? | Yes. | step 5 |
| Q-478 | **Schism**: politics' `schism` challenge built last, the new creed built by code from its parent (one tenet flipped, or one added where it has none; its name proposed and checked), its people a record, not a map, its runtime polity storing its creed? (Alternative: leave it out.) | Build it last, its own branch and review. | step 7 |
| Q-479 | **The world's people converting over time, and the hero preaching**? | Out of scope: later, through the living world's season tick and word. | — |
| Q-480 | **Cultures** with hospitality (`guest_right` making `harm_host` a taboo), outsiders as a willingness term until a person has met the hero, taboos, funerals, naming, festivals, and family customs (without `ages`) resolved field by field (home culture, then the world)? Local culture for what happens in a place, home culture for a person's own. | Yes. A world with none keeps today's behaviour. | step 4 |
| Q-481 | **The setting** Customs and faith (section 16): Light, Usual, Strict; Usual for a new game, Light for an upgraded campaign? | Yes. | step 2 |
| Q-482 | **Children**: who is a child is the world's `ages` alone (adult never below 18), never a culture's; a child's creed is their guardian's, never stored; a minor is never actor or subject of any rite, penance, pilgrimage or sanctuary, refused by the reducer; no forged or authored rite, taboo or words harming or binding a child, refused at publication? | Yes. | step 1 (must settle) |
| Q-483 | **The three bundles' creeds and cultures** written by Claude for the owner's review, their faithful blocs marked `devout`? | Yes. | step 6 |
| Q-484 | **Funerals**: one a death, the day after the earliest due day of the kin news in the dead's first home (else that settlement's `due_day`), at the dead's creed's primary place there (else the settlement), the home culture's kind as words; attending family's act, remembered by the news's recipients (+5 once), each only once the death's news has reached them (Q-549)? | Yes. | step 4 |
| Q-514 | **World revisions under a campaign**: none can change its shares, since a campaign is bound to the revision it began with? (Third draft: keep the shares first seen; withdrawn, nothing to keep.) | Settled by the code: nothing to store. | — |
| Q-515 | **Confession and penance**: confession covers every unforgiven record against the creed; one penance by a seeded roll among those the creed can set, shown before the player accepts; fast a day (survival runs), a gift of 20 copper × level (doubled for a killing or theft in a sacred place), or a pilgrimage; lapsing after 30 days; forgiveness one point a creed, never erasing word? | Yes. | step 3 |
| Q-516 | **Creed relations**: only `heresy_of` (schism) now; `rival`, `kin` and `tolerated` left out until a rule reads them (fifth draft: `rival` dropped, nothing read it)? | Yes: no field without a reader. | step 1 |
| Q-517 | **Children and families**: a minor takes their current guardian's (else parent's) creed; an adult with a parent on record keeps the creed that parent holds or last held (ended ties read), so coming of age and a parent's death change nothing; the hero read as a guardian or parent (their creed now for a minor they raise, at the child's coming of age for a grown child), the guardian winning over a parent? | Families share a creed by derivation; nothing stored but the hero's creed history. | step 1 (must settle) |
| Q-518 | **Schism records as the resolver's own stage**, applied in order of day and id, a later schism able to split an earlier one's creed? | Yes. | step 7 |
| Q-519 | **One `TabooBroken` an act, listing every violation by holder** (creed and culture), the act's own crime incident aggravated (never a second record) and one `profaned` word beside the act's own, each person judged once for it? | Yes. | step 2 |
| Q-520 | **Standing with a culture**: a local reading of the culture's `profaned` records heard there (to −3), leaving out those that also offend the person's own creed, a willingness term for its people? (Alternative: culture taboos judged by witnesses only.) | Yes: word carries culture as it carries creed. | step 2 |
| Q-521 | **Three kinds of act** (creed rites, acts open to all, other owners' acts), each eligible by its owner; under anathema, confession and its penance's steps allowed? | Yes: otherwise anathema could not be lifted. | step 3 |
| Q-522 | **Standing's rite caps**: R = min(2, S + 2P) for the hero's own creed; an offering +1 a 30 days to the creed it was made to, whatever the hero holds; `renounced` heard −1 once? | Yes. | step 2 |
| Q-523 | **No person pins at all**: a home move keeps the person's `first_home` (written by family's home act) and the resolver reads it; nothing about the world's people's belief is in the `belief` section? | Yes. | step 1 |
| Q-524 | **No household customs in this plan** (home culture, then the world), and **funerals attended as family's act** (`FuneralAttended`), belief giving the place, day and words? | Yes. A household's own customs wait for family to keep them. | step 4 |
| Q-525 | **Sanctuary's cooldown**: 30 days a place after every ending, every running cooldown kept; at its term protection ends where the hero stands? | Yes. | step 5 |
| Q-526 | **Observance days with `no_work` of their own**, and the market's four-row reading (no-work shuts believers' stalls; a festival makes a fair at the market building, else the square; together, one result)? | Yes. | step 4 |
| Q-540 | **Anathema against a ruler as a legitimacy cause** on the declared ruler's own polity only, where it has blocs marked `devout` (a new authored bloc mark, set on the kits' faithful archetypes, in this plan's version bump) and a quarter of its governed hold the creed; `CAUSES["anathema"] = -2` (−1 where the `devout` influence is under 50), kit weights feudal 2, theocratic 2, civic 1, corporate 0, warlord 0, a daily cause, so a long anathema can bring a devout realm's ruler under 25 and into challenges? (Third draft: a bloc's weight turning in every polity's "legitimacy reading", which the code does not have.) | Yes. | step 5 |
| Q-541 | **Who a taboo binds**: a creed's sacred-place taboos bind everyone; its everyday taboos (rest day, food, drink) only the hero who holds it; a culture's taboos everyone, only in its lands; the everyday taboos at most once a holder and taboo a day, a sacred-place taboo every time? | Yes: otherwise any meal or trade anywhere would make a word that is never dropped. | step 2 |
| Q-544 | **Bounds of one act's violations and of lineage**: one `TabooBroken` entry a holder with every taboo it broke; an observance place in one creed, at most 6 creeds a settlement, 8 taboos a creed or culture, all validated at import so an act has at most 9 holders and nothing is ever dropped; lineage stopped at four generations or a cycle, falling back to the home roll? | Yes. | step 1 (must settle) |
| Q-545 | **Culture membership**: `culture_of(person)` is their first home's culture; a culture's taboo applies where the culture is local and offends its own people wherever they come from; culture standing is read for its own people? | Yes. | step 2 |
| Q-546 | **Bounded histories**: rites kept as three last days a creed (service, pilgrimage while holding it; offering), not rows; the hero's creed history pruned to the entries that cover a child's coming of age, so at most grown children + 1? (Alternative: a family-owned snapshot at a child's coming of age, which needs a coming-of-age change no rule makes.) | Prune the history: no new change, the same answers. | step 1 |
| Q-547 | **A pilgrimage set as a penance** lapses with the penance at 30 days, in one transition; an ordinary one at 90; a pilgrimage penance offered only when none is under way? | Yes. | step 3 |
| Q-548 | **Sanctuary refused** while the hero holds one already, or while a hostile encounter (bandits, bounty hunters, an enemy party) is open at the place, a trader or onlookers never blocking it; nobody moved? | Yes. | step 5 |
| Q-549 | **Funeral attendance** remembered by each recipient once the death's news has reached them (their due day), never before? | Yes. | step 4 |
| Q-550 | **Light and the `profane` trait**: Light leaves the trait out of reputation (word still records `profaned`), and party judging reads members' own leanings only? (Alternative: the trait stays, as public reputation.) | Leave it out: Light means belief costs nothing. | step 2 |
| Q-551 | **Schism's state**: the runtime creed and the schism record in politics' state, beside the runtime polity, written by politics in the same turn and saved in its one commit? | Yes. | step 7 |

## 19. Build order

1. **World data and who believes.** The ownership table above as the contract each later step keeps; creeds' and
   cultures' validation; the readers (`rules/belief/creeds.py`, `cultures.py`, local and home culture included);
   the resolver (minors, authored, family with ended ties, first home, the hero read as guardian or parent, the
   four-generation bound, devotion; `culture_of`; the schism
   stage reading no records yet); `first_home` in family's home act; the hero's creed history; the person's card and
   dialogue context; the `belief` section with its bounds; the version and its upgrade; the children's refusals in
   the reducer. No play changes for a world without creeds.
2. **Judging.** Tenets in party's judging; the built taboos, `taboos.py` in its consequence slot and `TabooBroken`
   with its violations and `broken_today`; survival's eating change naming the goods group; people's memory's
   `saw_profaned` and `saw_deed` (non-members); word's `profaned` and `renounced` kinds and the `profane` trait;
   `judging.py` and party's `profaned` deed; creed and culture standing and their terms; the setting.
3. **The hero's creed and acts.** The `rite` mechanic and intent family (`acts.py`); prayer, offering, service,
   initiation, renounce, confession, penance, pilgrimage; `course.py` and `day.py`; survival's journey eating
   skipping a fasting hero's hunger, at each stop's clock; survival's `by` mark on the hero's eating (`act`,
   `counter`, `pack`), passed by `use_item`, trade's counter and `provisions` (the goldens' diff where the hero eats explained in the commit); the anathema exception (dormant until step 5); the rite's effect (survival's
   `kept_rite:` family); the wizard's creed choice.
4. **The calendar and customs.** Observance days, rest days and festivals in routines, the market reading and
   crime; hospitality and `harm_host`, outsiders, family customs by field, naming; funerals and `FuneralAttended`,
   remembered by each recipient on their due day.
5. **The sacred and the law.** Sacred law, sacrilege offences, sanctuary (`sanctuary_held` by minute, belief's segment step after
   `law_tick`), crime's `sacred` mark on the act's own offence; sanctuary's refusals while held or with an attacker present;
   anathema in politics (its `anathemas` state, the households-weighted quarter, the sitting, removal at death or leaving office, the
   `devout` bloc mark, the `anathema` cause and its weights, word's keep for in-force rows).
6. **Authoring.** The editor's Belief page, the Forge's two nodes and their gate, the three bundles (with `devout`
   blocs); goldens with their diff explained.
7. **Schism**, its runtime creed and record in politics' state, committed with the polity.

Each step updates the RPG system map (`scripts/rpg_system_map_data.py`; `rules/belief/` needs a node),
`docs/rpg/current-state.md` and the roadmap's section 11 as it lands.

## 20. Out of scope

- Gods acting; miracles; divine magic and its costs (a powers plan).
- Languages, scripts and translation; literacy.
- Conversion over time, missionaries and the hero preaching (Q-479).
- Taboos with no act the rules can see (section 5.1's deferred four).
- A household's own customs (Q-524); homes moved by rules other than family's (the living world leaves them out,
  living-world.md; a later plan that moves homes writes `first_home`).
- Creed-specific dress and looks (looks' closed lists may take it later).
- Holy wars: no war is caused by a creed in this plan.
- Real-world faiths, in any form.

## 21. The test of success

A player can walk into a town on its feast day and find it changed: the believers' stalls shut, the fair in the
square, the pickpocket's chance and the guard at the gathering. They can learn that the farmer who wouldn't sell
them bread keeps the rest day, spare a beaten bandit and hear later that the priests of mercy speak well of them,
and break a taboo they didn't know about in front of a zealot and see it in the next town's welcome once the word
has got there. And in a theocracy, they can find themselves declared anathema, and earn their way back by a penance
the code set, with no word of it the game didn't commit.

## 22. Review record

**Forwarded review 1 (2026-12-17)**, taken in the second draft: one resolver order; a trigger contract for every
taboo, the unobservable deferred; `TabooBroken` read by crime, word and judging; a contract for every rite;
confession that forgives and never erases word; the rite's effect as no god's act; annual observances apart from a
weekly rest day and service hours; local and home culture; integer standing; anathema carried by word; voluntary,
bounded sanctuary; a bounded schism record; neutral field names; `tends_sick` moved to the provider; actor and
beneficiary for children; the ownership table. Checking the code changed three things: tenets are leanings held for
or against (the code judges by sign, `reputation.py:123`, `deeds.py:201`), not number weights; the World Forge's
existing `cultures` and `pantheon` nodes are extended, not a new stage added; the resolver reads a person's home,
since word's `person_settlement` prefers where they stand.

**Forwarded review 2 (2026-12-17)**, taken in the third draft: the child resolver first and never stored (coming of
age, unmarked by any change, kept by derivation); schism as the resolver's own stage; one `TabooBroken` listing every
violation; culture standing; `no_work` on annual days and the market table; three kinds of act and the anathema
exception; validated, shown penances; standing's caps; forgiveness as one point a creed (word about the hero is never
dropped); no person pins (`first_home`); household customs out; funerals family's; sanctuary cooldowns kept; the
`primary` place; outsiders until a relationship row; symmetric rivals; `renounced`; myths free as belief.

**Agent review 1 (2026-12-17)**: "NOT SATISFIED", six blocking findings and eleven minor, every one taken after
checking each in the code:

| Finding | Fourth draft |
|---|---|
| B1 Anathema word dropped after 60 days (`foundation/state/word_book.py:54-55`, `word/day.py:208`) | `_dropped` keeps words an `anathemas` row names; a lifted row stays until the lift is told everywhere (section 10.2) |
| B2 A parent's death changes creeds (`news.py:173-177`, `ties_of`) | Lineage reads ended ties, not `kin_of`; a guardian's change, and the hero as parent with a creed history (section 4, Q-517) |
| B3 Time- and movement-driven changes with no pipeline owner | `taboos.py`, `judging.py`, `course.py` as consequence rules in named slots, `day.py` as a tick rule; every change's owner named (section 15). Sanctuary's end moves nobody, so no other owner's change is needed |
| B4 Ruler anathema against politics as built (`legitimacy.py`, `polities.py:30-34`, `:61-66`) | An `anathema` cause in `causes_today` on the declared ruler's own polity; an authored `devout` bloc mark kept by `_bloc`, in the version bump; the bundles' blocs marked; the runtime polity's `creed` (Q-540) |
| B5 Culture `family_customs` could set `ages`; forged child harm | `ages` refused in a culture; minors the world's alone, adult never below 18; the Forge's prompt, gate and publication refuse child harm (Q-482) |
| B6 A second witness list; an unowned member move | People's memory notes `saw_profaned`; belief and party read it; party's `profaned` deed (section 7.2) |
| M1 `burial_disturbed` misses guarded rooms | Triggered by taking a crypt room's loot |
| M2 No `killed` word; `CompanionDied` is no killing | `PersonFinished` and crime's `killing`, people only |
| M3 "One word" per act; `profane` trait entries | One `profaned` word beside the act's own; `TRAIT_LIST` and `DEFAULT_SIGN` |
| M4 Taboos flooding word | Everyday creed taboos bind the hero's own creed only; cultures only locally; once a day (Q-541) |
| M5 Culture standing per act; Strict's tiers; lax versus non-believer | Records of the person's own creed left out; −3 or less `shunned`; culture violations read `observant` for all |
| M6 Funeral day, kin after death, bound | Earliest local due day, else `due_day`; the news's recipients; the day's attendances |
| M7 The rite's effect family | A `boost:`-family bonus, the largest of a kind counting |
| M8 "War signal" undefined | Removed |
| M9 Local culture built after its readers | In step 1 |
| M10 `anathemas` bound | One a (polity, subject); removal rules |
| M11 `first_home` writer; the revision step; `came_of_age`; forged calendar; renounce witnesses; creed secret; `CHANGE_WRITES` | Family's home act writes it; **the revision step removed**: a campaign is bound to its world revision (`rpg_world_library_repository.py:55-70`), so Q-514 is withdrawn; `came_of_age` noted as an heir's office; default calendar for forged worlds; renounce moves no regard; a `secret` field; every change's section named |

**Agent review 2 (2026-12-17)**: "NOT SATISFIED", three blocking findings and nine minor, every one taken after
checking each in the code:

| Finding | Fifth draft |
|---|---|
| F1 The fast: the tick runs before the consequences (`run.py:318-320`, `:326`), so a tick-completed fast never sees a meal before midnight; journey eating from the pack (`survival.py:798-801`) breaks a fast the player kept | `course.py` settles the fast both ways from the whole turn's changes, `DayBegan` among them; survival's journey eating skips a fasting hero, its own change (`belief.fasting`) (section 6) |
| F2 Non-member witnesses get no deed memories (`_members_saw`, `people_memory.py:322-342`), so the witness table's deed rows had nothing to read | People's memory adds `saw_deed` for present non-members, its own change; `judging.py` reads it; a gate for a spare seen by a merciful believer (section 7.2) |
| F3 A lifted row kept "until the lift is told everywhere": `complete_for` says nothing of that, and the row had no removal or owner | A lift ends the anathema everywhere at once; politics removes the row at `AnathemaLifted` (or at the subject's death or a ruler's leaving office) and alone writes its new `anathemas` state; `_dropped` keeps only words of in-force rows (section 10.2) |
| M1 Consequence slots named loosely; `CONSEQUENCE_OWNERS` unordered | Slots by `run.py`'s list: `taboos` between `crime_consequences` (`:238`) and `witnessed` (`:239`), `judging` and `course` between `witnessed` and `party_deeds` (`:241`); an order test (sections 5.1, 15, 17) |
| M2 `kept_rite:` in the `boost:` family is replaced by a potion (`EffectGained` replaces by kind) | Its own timed family; a check reads max(boost, kept_rite) |
| M3 `broken_today` would hide a second shrine killing; `PersonFinished` and `killing` double-counted | Only the three everyday taboo kinds are limited a day; an act is keyed by its victim, room or theft |
| M4 `sanctuary_held(place)` true away from the place; tick order against crime | True only while the hero is at the place; belief's tick before crime's |
| M5 `rival` still named after its removal | Gone from sections 10.2 and Q-516 |
| M6 Change ownership read as several owners | One owning mechanic, belief, with commit points named (section 15) |
| M7 The anathema cause not shaped as politics' causes are | `CAUSES["anathema"] = -2` (−1 under 50 `devout` influence), kit weights, a daily cause within `DAY_FLOOR`; a long anathema bringing legitimacy under 25 is intended (Q-540) |
| M8 A death with no kin news; a home is a location | No funeral without `KinNewsSent`; homes read as settlements (section 11) |
| M9 The hero's creed history before the campaign; "a death" wording | The history begins with the wizard's creed, dated before the campaign; "a parent's death" (section 4) |

**Agent review 3 (2026-12-17)**: "NOT SATISFIED", one blocking finding and four minor, every one taken after checking
each in the code:

| Finding | Sixth draft |
|---|---|
| F1' The fast on a journey: pack meals are fed at each stop's clock (`session/turn/travel.py:124`) but their changes carry no minute (`changes.py:166-172`) and all precede the tick's `DayBegan`, so `course.py` cannot place them; skipping the hero's pack meals also stopped drinking (`WITHOUT`, `survival.py:155`) | Survival reads `belief.fasting(simulation, now)` at each stop and skips only the hero's hunger, drink kept (unless a `drink:` taboo forbids it), so no pack meal falls inside the day; `course.py` breaks the fast only on the hero's own act of eating, whose minute is the turn's start, and completes it on the `DayBegan` that ends it (sections 2, 6, 6.2, 17) |
| m1 `saw_deed`'s sight test; bystanders' memories flooded | The `present_now` test `witnessed` uses for non-members, the party left out (`people_memory.py:275-278`); noted only where the witness's judging leanings give the deed a sign |
| m2 The week's draw toward rest does not work against a daily cause (`quiet` needs 7 days without a negative one, `legitimacy.py:131`, `:138`) | Corrected: `quiet` is off while it holds; about nine days from 60 to under 25 at −4 a day, intended |
| m3 "Before crime's tick" against `world_tick.py`'s segment loop; a term at any minute | `belief.day`'s segment step inside the loop, before `law_tick` (`:222`) every segment; pruning at the midnight beside `close` (`:242-244`) |
| m4 Removals at death or leaving office told as pardons | Only a sitting's lift is told; `death` and `office` removals make no word |

**Agent review 4 (2026-12-17)**: "NOT SATISFIED", one blocking finding and two minor, all taken after checking the
code:

| Finding | Seventh draft |
|---|---|
| F1'' `course.py` cannot tell a chosen meal from a pack meal (it gets only the changes, `run.py:134-136`; both are `NeedsChanged` from `survival.eaten`), and a meal bought at a counter (`trade.py:343-355`) is chosen without `use_item` | Survival marks the hero's eating with `by` (`act`, `counter`, `pack`) on its `NeedsChanged`; `course.py` counts `act` and `counter`, both at the turn's start minute; gates for an inn meal and for pack meals after the end midnight in one journey turn (sections 6, 6.2, 17, 19) |
| m1 A sanctuary ended before `law_tick` leaves the minutes before `until` unprotected (segments cut only at midnights) | `sanctuary_held(place, minute)`, crime and encounters passing the minute they act at; belief's segment step after `law_tick` removes the ended row |
| m2 `law_tick` folded at `world_tick.py:224-227` | Cited so |

**Agent review 5 (2026-12-17)**: "SATISFIED". Its three minor points taken: `by` left out when absent, so reported
changes (`run.py:90-93`) and the goldens move only where the hero eats (step 3's commit lists that diff); `counter`
from a `meal` offer only; `sanctuary_held`'s minute is when the law acts, not when an alert fell due (section 10.1).

**Forwarded review 3 (2026-12-17)**, on the seventh draft: "architecture approved, small specification corrections".
Taken in the eighth draft after checking each against the plan and the code:

| Point | Eighth draft |
|---|---|
| The resolver's hero step overlaps the guardian and family steps; the four-generation bound undefined; `first_home` for people already moved | Step 1.5 folded into 1.1 and 1.3 (the guardian wins over a parent, the hero included); a visited set and depth, falling back to the home roll; `first_home` is the home before the first move (section 4, Q-544) |
| `no_work` false read as a work taboo | The trigger reads `no_work` true only (section 5.1) |
| "At most four violations" not guaranteed; two taboos of one holder | Entries by holder, each with its taboos; validated bounds (one creed a place, 6 creeds a settlement, 8 taboos a holder), so at most 9 holders and nothing dropped (Q-544) |
| A second crime record for a sacred act | The act's own offence marked `sacred`, severity +1 at most crime's highest (`rules/crime/record.py:34`), never a second record (section 9, Q-475) |
| `saw_deed` by the witness's merged leanings, the move by the creed's tenets | Both by the creed's tenets alone (section 7.2) |
| Culture membership undefined | `culture_of(person)`, the first home's culture; local for where a taboo applies, own for who is offended (sections 5.2, 7.2, 7.5, Q-545) |
| The hero's creed history unbounded | Pruned to the entries covering some child's coming of age: at most grown children + 1. The review's preferred snapshot at a child's coming of age needs a change no rule makes (`acts.py:259` reads the stage from the day), so the history is pruned instead (Q-546) |
| 30 rite rows could drop a service still in its window | Three last days a creed, no rows (sections 7.4, 15, Q-546) |
| `broken_today`'s bound per goods group | By the declared entries, 8 taboos a holder, × 2 days |
| A pilgrimage penance under two deadlines | Its penance's 30 days, one transition ending both; arriving on the last day counts (section 6.1, Q-547) |
| Sanctuary taken twice, or with an attacker present | Both refused; nobody moved (section 10.1, Q-548) |
| Light and party judging; the `profane` trait | Light reads members' own leanings and leaves the trait out (section 16, Q-550) |
| Renouncing accumulating penalties | Already −1 once (section 7.4); stated beside the rites |
| Distant kin remembering a funeral before the death's news | On their own due day (section 11, Q-549) |
| Schism's writes across two owners | Creed and record in politics' state, one commit (section 10.3, Q-551) |
| The quarter of the governed by settlement count | Weighted by the economy's households (`rules/economy/markets.py:482`) (section 10.2) |

**Agent review 6 (2026-12-17)**, on the eighth draft: "SATISFIED". It confirmed the five points asked: the
coming-of-age day computable from birth and `ages` (`kinship.py:233-248`), funeral memory on family's news records
(`family_book.py:120-141`), hostile encounters readable, the aggravation against `record.py`, households per
settlement (`markets.py:481-482`). Its six minor points taken: `identify` and `fine_of` take the `sacred` mark
(severity +1 to 5, fine × 3 ÷ 2 within `CAP_MEALS`), with standing, bribery and bounty effects stated (section 9);
sanctuary refused for a hostile open encounter, not anyone `present_now` counts (section 10.1); the coming-of-age
formula and the children who never reach it (section 15); the hero first among a child's parents, `care` no
guardian tie (section 4); the funeral's +5 once per recipient per death and its two stores named (section 11);
`by` left out of the dump when none, drinks unmarked (section 6).

## 23. As built (2026-12-18, branch `rpg-belief`)

The owner asked for the plan to be built on 2026-12-17. It was built on the recommended answer to every open
question (Q-464 to Q-484, Q-514 to Q-526, Q-540 to Q-551), which stay the owner's to confirm; document version 56.

| Step | Commit |
|---|---|
| 1. World data and who believes | `6d34854303` |
| 2. Judging | `3268e84d32` |
| 3. The hero's creed and acts | `0aac1dc306` |
| 4. The calendar and customs | `727babdd16` |
| 5. The sacred and the law | `9845ddb467` |
| 6. Authoring | `3dfa14724c` |
| 7. Schism | `f21ea853fc` |

**Where the build differs from the text above:**

- **Judging (step 2):** the `profane` trait is left out of the heard points as well as Light's reputation.
- **Penance (step 3):** the roll that offers a penance is keyed by the newest unforgiven record.
- **Customs (step 4):** the watch is not drawn to a gathering. Kin words, `lineage_rule` and `young_words` stay the
  world's, not a culture's. Funeral attendance is listed with the rites and planned as the `kin` mechanic. The
  funeral's memory id carries the day.
- **Law (step 5):** devout blocs lean +1 on the `faith` issue. No signal brings an anathema against a ruler. A decided
  `sacred_law` policy is a hook nothing sets yet. Sanctuary keeps off only hostile wayside cards and challengers.
- **Authoring (step 6):**
  - `belief` is a play section, as `travel` and `word` are: kept by the editor's draft, written into the canon at
    publication, and checked at release against the world's topology's places as well as its lore's.
  - A creed with no observance place is a note on the editor's page (`belief_release_notes`), never a refusal.
  - The editor's Belief page edits the three parts as JSON, as the Polities page edits offices and blocs.
  - The Forge's blocks ride on the cultures' and faiths' own entities (`culture`, `creed`; a faith's `held_in`
    gives the places' shares, a culture's `regions` its places). Publication mends what code can mend and drops
    anything the import still refuses, then refuses words that harm a child (`ForgedBeliefRefused`).
  - Genre-profile worlds have no `pantheon` domain; their `creeds` topic writes the `creed` block (since 2026-12-24;
    before that they forged cultures only).
  - Until 2026-12-24 the running providers never sent either block's contract to the model. They are now declared
    fields of the topic that writes the entity ([world-forge.md](world-forge.md), "The systems built since").
- **Schism (step 7):**
  - The break-away is the backing bloc's member's own settlement, with a share of the bloc's influence × 10.
  - The new creed leaves its parent's observance places behind (a place is one creed's), so its believers keep
    their day until it has a place.
  - Its name is built by code from the parent's and the place's; no model proposal is wired.
  - The backing bloc's influence is halved in the old polity.
  - A runtime creed outlives its polity, since its believers resolve through the record. A campaign therefore founds
    at most 12 creeds (`RUNTIME_CREEDS_MOST`) as well as keeping 12 runtime polities.

**Agent review, round 1 (fixed):**

- A coming of age dated by the wizard was pruned at the first midnight.
- A pardon came only when every heard word had been forgiven. It now comes when none is left unforgiven, and an
  anathema's sitting re-checks the hero before declaring.
- Light now gates the sacred law and the anathema too, not only judging.
- A world with no belief holds no funerals.
- The wizard offered creeds the opening's start doesn't hold. Each choice now carries `held_at`, and the wizard
  filters by the start.
- A pilgrimage can no longer be set from its own destination, and a gift no longer from a creed with no place to
  give at.
- Renouncing a creed lapses its penance.
- Runtime creeds are capped (see Schism above).

**Agent review, round 2 (fixed):**

- A believer with no day of their own stayed at the shrine after a service. Where they were last put no longer
  counts as home when it was a service.
- The wizard's `held_at` read places ungrounded, so an inn in a town missed the town's list. It now grounds them as
  the launch does (`published_launch.ground_places`), so it offers exactly what the launch accepts.
- A culture sharing a creed's id was read as that creed in the anathema and in sanctuary. Both now match the
  violation's kind.
- The scene no longer offers a pilgrimage at its own destination.
- A second profanation of the same subject on the same day made no word. The word is now keyed by the minute.

**Agent review, round 3 (fixed; a closing check of these fixes found nothing left: SATISFIED, 2026-12-18):**

- The wizard still built its places without their people, and without the roads joined from the start. A place
  with no map level then grounded differently, for example the starter town's inn read as a site rather than a
  building on the square.
  - The wizard and the launch now share one reading, `published_launch.opening_creeds(revision, start, world)`:
    the opening's own world model (`session_world_model`), grounded.
  - The launch's check calls it, and `held_at` is now the starts of the revision's openings that hold the creed.
  - It runs before the opening's present people are placed, which the launch does later.
- A revision with an id-less road made the world's detail page fail once places were grounded. The reading now
  falls back to ungrounded places, as that revision's launch fails on its own anyway.

**Owed gates:** intent on prompt v31 (the rite family: rites, funerals, sanctuary); `rpg.lives_name` v2 (naming); the
Forge's two nodes on a real model (section 17); the full RPG suites and the playthroughs (the owner runs them). Two
PostgreSQL tests fail on `main` as well and are not this lane's: the play sections readiness test (`group_members`
read as authored) and the world mechanics tick count.

**Content:** the three bundles' creeds and cultures (section 13) are Claude's, for the owner's review (Q-483).

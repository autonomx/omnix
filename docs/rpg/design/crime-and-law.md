# Crime and law: wrongs the hero can do, people who see them, and a law that answers

Status: **seventh draft, frozen 2026-12-10; all five phases built 2026-12-10** (branch `rpg-crime`; see "As built" below). The owner asked for it on 2026-12-10, from a gap
in the plans: memory.md says "the engine has no theft", and party.md leaves theft out. Real people, their memory and
companions' judgement have no wrongs to react to. Companions judge the hero's deeds, but the hero can't do the most
common morally grey one. The owner questions are Q-248 to Q-266 (section 18), each with Claude's recommendation.
Every number is a first value for the playthrough and balance suites to tune, not an owner decision.

**As built.** The owner questions Q-248 to Q-266 were not answered one by one: the build takes Claude's
recommendation on each (section 18), and any of them can still be changed. Where the build had to choose what the
plan left open, it chose this:

- **Phase 1 (acts and witnesses), 2026-12-10.** Document version 46 (`session/upgrades/law.py`); 37 new changes.
  - **Where the code lives:** `rules/crime/` (`law` jurisdiction and status, `record` the three layers, `notice`
    who sees and decides, `steal`, `arrest`, `acts` for assault and killing, `hush`, `tick`, `consequences`) and
    `foundation/state/law_book.py` (the reducer's half). The economy's smuggling (`rules/economy/crime.py`) now goes
    through `identify`, and its `LAW` records move into `law` at the upgrade.
  - **A law's id** is `faction:` and the watch row's group id. The starter town's group ids already begin with
    `faction:`, so its laws read `faction:faction:market-road:...`, matching the economy's scopes.
  - **Jails** come from the watch rows, not a mark on places: a row's `jail_id` is valid when it is the row's own
    place or a place of the row's settlement. The starter town's places have no settlement, so it has one row a
    place: the square (cells) and the Rusty Flagon under the Town Council; the northern watchtower (cells) and
    Frost Haven under the Northern Watch.
  - **Bundles:** `watch` is a section of the world editor's draft (`PlaySectionsDraft`), so a bundle's
    `play-sections.json` carries it. The editor has no form for it yet; it keeps the rows when another section is
    saved. Aurelia: Captain Rhea Sunward at Starfall Village, under the Meridian Crown, cells in the village (the
    bundle re-authored, revisions 16 and 17). Vesper-9: Inspector Nadi Vale of the Civic Continuity Authority at the
    night market, cells at Black Rain Station. A running campaign of a bundle receives the rows whose places and
    people its world holds (Q-265); a world stored before it listed groups makes a law of the group's id alone.
  - **Steal** is a check kind on Dexterity. A tree's `sneak` skill covers it (`CHECK_COVERED_BY`), so no tree
    needed a new skill. A pocket holds 1 to 3 meals, rolled, at most the household's cash.
  - **Talking the watch down** remits half of what is outstanding (`FineRemitted`, `why="warning"`). The arrest
    stands at the halved toll, to be paid now or the cells, and the watch gives one warning an arrest (review
    round 2).
  - **The economy simulation** gained a crime run (`crime()`): pockets and paid arrests in the starter town, with
    coin conserved after every turn.
  - **Not yet:** the scripted scenarios of section 21 come with the phases that build them; the model gates
    (intent) run once phases 1 and 3 are both built.
- **Phase 2 (the law's reach), 2026-12-10.** No new document version: everything it stores fits the `law` section
  of version 46. `Jailed` gained `tried_day` (default -1).
  - **Where the code lives:** `rules/crime/reach.py` (who is on duty, alerts, arrivals, stops), `cells.py`
    (sentences, serving, escape), `bribe.py`, and `dealings.py`, the `law` mechanic's choices: pay and confess
    before a guard; go quietly and bribe in a fight with the watch; wait a day, serve the rest, pick the lock and
    slip out in the cells. The intent has a `law` family aimed at those choices (prompt version 21).
  - **Who comes:** the guards of the law's rows in the place's settlement, awake, free and alive, nearest first by
    route, up to the band's size. Guards already here arrest at once; otherwise an alert arrives after the slowest
    one's walk, at least ten minutes. An alert that arrives where the hero no longer is closes.
  - **A rest or wait that crosses an arrival** is not cut short. The guards are placed when it ends, and the arrest
    opens at the start of the next turn, before what the player asked for (`law_first`). A wanted hero is stopped
    the same way, once a day, on the first turn at a place where the law knows them, not on the arrival turn.
    After a killing the stop is a fight the watch starts.
  - **Cells:** an hour a meal of the fine due plus the escort, between 8 hours and 7 days; 14 days with a killing.
    What the hero carries is held; companions are told to stay. Needs don't run in the cells. Serving out
    settles the offences and returns the things. Beaten by the watch, the hero is jailed, never killed (Q-252).
  - **Escape:** `pick_lock` or `sneak` against 19, one try a day. A failed try adds a day. A success is its own act,
    reported at once, so the hero is wanted; the held things stay held. It is recorded as a release not served.
  - **Bribes:** d20 + 2 × (greed − candour), + 4 for a corrupt guard, against 11. Taken, the coin goes to the guard's
    household and the offence is dropped; refused, it is a bribery act, reported, and the guard's regard falls 10.
  - **The economy's collection** (`law_turn`) keeps loans only; a smuggling debt is paid like any fine, at the
    arrest's "pay" or before a guard.
  - **Threats (Q-137)** now go through the reach: a call brings the guards here at once, or an alert.
- **Phase 3 (places), 2026-12-10.** No document version 47: a place's `access`, `owner_id`, `hours` and `group_id`
  are derived when read (`rules/crime/places.py`), never stored, because a town peopled on first arrival or a person
  a beat moves changes who works and sleeps where. A world's own values for them win. `VisitChanged` gained `ended`.
  - **Where the code lives:** `rules/crime/places.py` (access, owners, hours, locks, keys, who is let in),
    `trespass.py`, `locks.py`, `strongbox.py`, `discover.py`; floors in `steal.py` and `rules/interactions/items.py`;
    the map's marks in `world/map_drawn.shut_markers`.
  - **Only a building is anyone's to shut** (`land.kind == "building"`). Towns, sites, open-air places, inns and eating
    houses are public. A building where a provider works is a shop (their waking hours there); one where someone
    sleeps is a home. `restricted` is never derived. Today's bundles: Aurelia's Wayfarer Guild is a shop (7 to 19);
    the starter town and Vesper-9 have no shut places.
  - **Let in:** one of the household (or the group, for a restricted place) travelling with the hero, `trusted`
    standing with a restricted place's group, or an active quest naming the place. An ask met and a rented room are
    not built: inn rooms aren't places, and holdings belong to a settlement, not a place.
  - **Going in:** the travel turn asks first on cards ("Go in anyway", "Sneak in"; `PlannedAction.entering`, not
    `confirmed`, which stays the road's supplies). A line that says to sneak in is a move with the check `sneak`. On
    the world map such a place is refused in words, since the map offers no cards. A locked door refuses the travel.
  - **Locks:** `pick_lock` aims at the door of a place a road away, or at a strongbox where the hero stands. It opens
    until the owner's day next turns.
  - **Staying:** the tick's arrivals notice and decide (`ActNoticed`). The one of the household who asks the hero to
    leave reports it if the hero is still there on a later turn; back the same day, the household calls the watch.
    A guard who comes in leaves a pending arrest for the next turn.
  - **Strongboxes** are filled when the hero first opens one in a week, topped up to the week's roll from the owner's
    account; with no economy account, they hold things only.
  - **Discoveries** keep the act's own incident id (`inc:<act_id>`), not a new one, so a later report or recognition
    identifies the same case. An unseen theft is found by the one robbed or the household, a forced lock by its
    household, a killing by anyone who comes; a theft the victim saw is theirs to act on and is never "found".
  - **The town map** marks a home, a shut shop or a restricted place with a padlock ("Private", "Shut, locked").
    The interior's drawn door does not change.
- **Phase 4 (bounties), 2026-12-10.** No new document version: the bounty records, `hunters_off`, `escort` and
  `delivered` were already parts of the `law` section (version 46). `PersonDelivered` gained `place_id` (the cells)
  and `alive`; `delivered` keeps `{law_id, place_id, alive}` per person.
  - **Where the code lives:** `rules/crime/bounties.py` (posting, raising, closing, the escape's renewal),
    `hunters.py` (the road meeting, its band, the bribe), `wanted.py` (the board, taking in, handing over, claiming);
    the hunters' opening in `rules/combat/opening.py`; the pardon in `rules/crime/consequences.py`.
  - **Posting runs in the law tick** on the state before the tick, so an offence identified by that tick's own
    reports posts on the next turn. Never while the hero is in the cells. A law with an open record and no open
    offence withdraws it (`cleared`) the same way, on the next tick after the warrant clears.
  - **Detention** closes the record inside `cells.jail`, so every way into the cells (going quietly, a lost fight,
    turning oneself in, surrendering to hunters) closes it once.
  - **Hunters** are met on arriving where no one lives in a region the law's watch keeps or the next along a road,
    before the road's own encounters; the chance is 5 in a hundred and one more per 5 meals of the bounty, at most
    30. Their band is a hostile encounter of kind `bounty_hunters`, drawn from no deck; the strangers' names are the
    code's ("The scarred hunter"), and each has a seeded greed kept on the encounter, not a profile. Their fight is
    an arrest fight (`combat.law`) marked `combat.hunters`, so going quietly, breaking away and fighting work as with
    the watch; talking them down remits nothing; paying is refused (no toll); bribing them needs greed 4.
  - **Pardons are authored only:** a world's quest with `pardon: <law id>` (checked at publication) settles every
    open offence `pardoned` when it completes. The game master's pardon quests, and the "neutral standing or better"
    gate on offering one, are not built.
  - **Wanted people are authored only:** a character's `wanted_by` (checked at publication) is carried to the
    campaign. The game master's proposals are not built. Hand-over and claims happen at a post: a jail of the law, or
    where its guard is on duty. A broke treasury asks the hero to come back. A quest asks for it with the condition
    `deliver_person` (`rules/quest/progress.py`); story packages and director quests don't offer it yet.
  - **Finishing someone wanted dead or alive** under the law at the place is no killing, and the watch is not called.
    Fighting anyone a law still wants is no assault.
- **Assault charged (2026-12-22).** Until then no attack was: the check for a road's encounter read the fight's
  `encounter_id`, which every fight has. `fight_offences` now goes by the person the hero opened the fight on
  (`attacked`), however they did it. Those who saw it are told of at once ("Captain Aldric saw the attack"), the watch
  steps in when the fight is over, and whoever it woke thinks less of the hero as anyone awake there does.
- **Phase 5 (stolen goods), 2026-12-10.** No new document version (`rules/crime/goods.py`).
  - **Known to a market** for a thing the hero stole (its `act_id`): the act fell under the law where the hero
    stands, the law knows the incident, and word has had time to come from the case's place. `crime.theft_known`
    reads this for such things; others keep the economy's rule.
  - **An honest seller** offered such a thing refuses it and reports it (the case identified `recognized`, if it
    wasn't). That works with or without the world's economy; a fence still buys it at 40%.
  - **The owner** offered their own thing knows it and won't buy it; it goes on the record the same way. An owner who
    is awake where the hero is, and sees the thing worn or wielded, knows it too (the law's tick). "At their place" is
    read as wherever they are with the hero.
  - **Restitution destinations** (stall, offer, floor, strongbox, pocket) were built with phases 1 and 3.

**Reviews so far:**

- **Forwarded review, round 1** (of the first draft): kept the architecture, but didn't approve it for building. Its
  condition: keep **what happened** apart from **what people and the law know**, everywhere. Taken in the second
  draft:
  - a failed theft is theft;
  - the victim of a pocket counts as present for the roll;
  - the three layers (act, incident, identified offence);
  - the watch comes on foot;
  - fines and bounties kept apart;
  - trespass noticed on entering and while staying;
  - bribes before and after a report;
  - one owner per consequence;
  - standing's recovery;
  - checked jails;
  - one try a day;
  - one charge per fight;
  - pre-act context;
  - twelve scenarios.
- **Forwarded review, round 2** (of the second draft): "nearly ready for implementation". Taken in the third draft:
  - paying never settles a killing;
  - the legal status as separate properties;
  - threats charged once, by the law;
  - identified at the call, arrested on arrival;
  - owners for every crime and law change;
  - detention always has a destination;
  - bounded history;
  - jail time from the fine;
  - pickpocketing's limits;
  - restitution of the real thing;
  - a reserved bounty record;
  - ten scenarios.
- **Agent review, round 1** (of the third draft, against the code on `main` after the party, enemies, gear and economy
  lanes merged): NOT SATISFIED, with 3 blockers, 16 should-fix findings and 7 nits. All are taken in this draft:
  - **blockers:**
    - an arrest opens only on the hero's own turn, in the resolution step, never from a tick (section 9);
    - stolen and owned things keep an identity that survives merging, and a sold thing is gone (section 6);
    - each witness's decision is stored with the act and carried out later by change, never decided again
      (section 7);
  - **should-fix:**
    - killing is finishing a yielded person only, since people always yield, so Q-263 is withdrawn;
    - the threat path in each phase;
    - a law needs a group;
    - standing's clamp;
    - no attacks on a hero who is clear;
    - the state that was used but not stored;
    - a closed "asleep" marker;
    - trespass written on entering, through `travel`;
    - gifts and finishing judged once;
    - companions witness as party.md decides;
    - the economy's changes and counterparties;
    - no group-to-group hostility;
    - the missing numbers;
    - the cells a day at a time;
    - a document version per phase;
    - id formats;
  - **nits:** the change types, the check's seed, intent and entity kinds, the consequence step's position, the
    sections each change writes, names, and the threat's fine.

  The biggest change came from the review's base, not its findings. **The economy lane has built a law record of its
  own** (`rules/economy/crime.py`, world-economy.md phase 8 "As built"). Section 0b says how this plan takes it over.
- **Agent review, round 2** (of the fourth draft): NOT SATISFIED. Every round-1 finding was confirmed resolved. The
  economy takeover brought one blocker, six should-fix findings and four nits, all taken in this fifth draft:
  - **blocker:** fines and bounties now go through the funded settlement treasuries by `bounty_payer`'s rule, and the
    bounty reserve is an account part in the conservation equation (section 0c);
  - **should-fix:**
    - the decision table's order, so that trust, fences and greed come before reporting (section 7);
    - where a smuggling offence lives when its faction has no watch: paid at its customs posts (section 0b);
    - one catch, one offence, with a paid part and an owed part (section 0b);
    - phase 1 keeps the economy's collection until phase 2 replaces it (sections 0b and 22);
    - paying where there is no market, and restitution before anything is sold (section 9);
    - the missing counterparties (section 0c);
  - **nits:** bounty ids, returning an offer's stock, a pending-arrest marker, and the threat fine listed among the
    asks of real-people.md.
- **Agent review, round 3** (of the fifth draft): NOT SATISFIED, with no blockers: two small contradictions and four
  nits, all taken in this sixth draft:
  - a second kind of law, customs-only, with no jail check (section 3, Q-250);
  - coin only at a customs post;
  - part keys `bounty_reserves` and `strongboxes`, and a strongbox's coin kept only in the book;
  - a bounty's `from` account;
  - `bounty_payer`'s variant for a place;
  - phase 1's `law_turn` collecting smuggling debts only, so arrests keep their choices;
  - one description of the migration.
- **Agent review, round 4** (of the sixth draft): **SATISFIED**, provided accounts are opened before coin moves into
  them. That is taken (section 0c), with its two nits: never overdrawing, and `law.strongbox_hauls` named apart from
  the book's `strongboxes` part. The reviewer asked for no further round.
- **Forwarded review, round 3** (of the sixth draft): architecture approved; "the remaining work is specification
  precision". Asked that the spec be frozen after these, with no further agent round. All taken in this seventh draft:
  - the action check kept apart from the notice rolls: a lock still has to give with nobody there, and a sneak's band
    is kept for whoever comes later (section 7);
  - bounty cycles: each case records the bounty that covered it, so the tick never posts twice for the same offences,
    and an escape starts a new cycle; the record closes at the first detention, paid only if hunters brought the hero
    in (section 11);
  - one restitution order, shared by paying, detention and the sentence: return, remit, then work out the fine and
    the time (section 4);
  - a victim's forgiveness never cancels another witness's report (sections 4 and 7);
  - memories of a failed try say "tried to" (section 7);
  - a row with no group answers a threat exactly as today (section 3);
  - an off-duty guard who sees it may arrest; only on-duty guards are sent (section 7);
  - a fine's `assessed`, `remitted` and `paid`, with the 200-meal cap on smuggling's combined fine (sections 0b, 5, 8);
  - pending arrests kept per place, coalesced (section 9);
  - the legal status's `standing` renamed `warrant`, apart from the numeric standing (section 8);
  - five scenarios (46 to 50).
- **Code reviews of the build, eight rounds (2026-12-10 and 11):** rounds 1 to 7 NOT SATISFIED, each fixed after it
  (8561185a1a, 70f654db0e, dda455b214, 09ff446c9b, c4317badce, ed0ae8635f, ab046ea8bc); round 8 SATISFIED, its
  points fixed too. Round 5 found one major
  (below) and two minors, all fixed. A verification of round 5's fixes alone (2026-12-11) found all three fixed and
  returned SATISFIED; its one nit (the arrest's opening line naming "pay" to a hero who can't) is fixed too. The
  owner then asked for a sixth round: one major (the evidence chest lost after an escape) and six minor or nit
  findings, all fixed. A seventh, also asked for, confirmed round 6's fixes and found two more majors (another
  law's release gave back the escaped-from law's chest; "Bribe a guard" offered to an empty purse) and one minor
  (a wanted person dying while escorted blocked every later take-in), all fixed. An eighth, also asked for, was
  SATISFIED; its two minor points and two nits were fixed: the chest comes back wherever the record is paid off
  (at an arrest, or by a bribe that drops the last charge), restitution does not reach into another law's chest,
  the hunters' opening line names a bribe only when one is on offer, and the generated API contract was
  regenerated. What they changed, beyond fixing what
  the plan already said:
  - **"The whole act back"** is all the act took, not all the hero still holds: each act counts what has come back
    (`returned`, by the reducer on `ItemsReturned`), and a thing sold, dropped or given away keeps it from being
    whole, so its value stays owed (`record.whole_back`).
  - **An arrest's cards** read the live record: the fine owed now, whether the hero can pay it, and whether the watch
    will still listen.
  - **Every return before the law knows is on the record:** it opens the case unidentified; with the whole act back
    (no coin kept) and nobody else to report it, the case closes `returned` at once, so it is neither found missing
    nor confessed later. The owner's own response is set aside only once all that was taken is back.
  - **Paying with goods** counts them at the market's bid, as the collection sells them; a payment that falls short
    leaves the arrest standing at what is still owed. An arrest offers, and names, a talk only when the watch will
    listen.
  - **The law's restitution** is the hero's: a thing the law takes back from an act it doesn't know of yet sets the
    owner's own report aside, and opens the case with its value part remitted when someone else will still report
    it (`record.restored`).
  - **No slipping past an arrest:** the watch's band refuses a sneak and doesn't offer it (bounty hunters can still
    be slipped past). The arrest's opening line names its choices: pay, go quietly, talk, break away, or fight.
  - **Restitution remits by worth:** each row of an act's `taken` keeps its worth (`value`); coin counts as its count
    and is never returned, so its share stays owed (`record.share_of`). Things returned to a strongbox keep their
    worth and stay in it past the week's roll.
  - **Paying and confessing** run restitution first and work out the fines on the state it leaves.
  - **An anonymous case** keeps nothing alive: when its act is dropped at the week's compaction it closes `cold`.
    A full give-back with no other report due closes it `returned`. An `ask_back` keeps its act for the week it was
    made; nothing asks again after.
  - **A household coming home together** warns once; only a warning from an earlier turn turns into a call.
  - **The door at arrival:** a journey into a shop that will be shut when it gets there is asked first (or refused
    for its lock), as a shut shop is.
  - **Map travel** goes through the law as typed travel does, and is refused in the cells.
  - **The evidence chest after an escape** stays the jailing law's: each stack in it is marked with the law that
    holds it (`held_by`), and a release gives back only that law's stacks; that law's restitution reaches only its
    own chest. Paying off that law's record, at a post or at an arrest, gives them back, and with nothing open against the hero a post of that law offers "Reclaim your things".
  - **An escape gets away:** the hero is out of the guard's sight at once (a stop made at the jail), so the watch on
    duty there does not stop them on the next turn.
  - **No choice offered and then refused:** no second escape try in a day; "Pay your fines" only when the hero can;
    a bribe to the watch or the hunters only when the purse holds its price.
  - **A hostile watch won't be talked down**, and every arrest's toll, halved or not, is the watch's fine.
  - **Beaten by the watch:** the sentence counts the charges from that same fight (resisting).
  - **A wanted person who dies while escorted** is no longer followed or handed over alive; where dead would do,
    their reward is claimed. The hero may take in another wanted person afterwards.
  - **Things put down in a building** stay the hero's even when nobody owns it yet. A failed escape is not a new
    "went quietly" deed, and giving back a theft is the party's deed only when members were with the hero at it.

## 0. Why: what the engine has today

- **The watch** (`rules/dialogue/threats.py`, real-people.md section 4, Q-137). A world may give a place or a
  settlement a `watch` row (`genesis/worlds/world_play_sections.Watch`: `location_id`, `npc_ids`, `group_id`).
  - `watch_row` finds the row for the hero's place, or for its settlement.
  - `watch_on_duty` lists the row's people whose routine has them at the hero's place or the row's own place now,
    leaving out companions and protected people.
  - A failed threat on a careful person calls them at once. The fight rule opens a band whose toll is a fine
    (`open_fight` with `Opening(band=..., toll=..., fine=True)`; the toll is `toll_for`, a fifth of the purse within 2 to 40 meals). The
    hero's standing with the row's group falls by 10 (`StandingChanged`, source `threat`; none when the row has no
    group).
- **No shipped world has a watch row.** The starter town has Captain Aldric and a northern watchtower, but neither
  `the-market-road/world.source.json` nor Aurelia's or Vesper-9's `play-sections.json` defines `watch`.
- **Checks** (`rules/checks.py`). `sneak` and `pick_lock` roll (seeded `check.{kind}.{target}.{turn}`) and say
  "You slip by unseen" or "The lock gives", but open and hide nothing. Failing either costs the people present
  regard (`sneak:noticed` −5, `pick_lock:noticed` −2).
- **Taking** (`rules/interactions/items.pick_up`) takes only what lies on the ground. Nothing on the ground has an
  owner.
- **Item identity** (gear-and-items.md section 3, built). Stacks merge by item id (`reducer._put`). Gear and things
  used up have ids with a fingerprint of their snapshot. Quest items, materials, trophies, curios and goods use the
  definition id alone, so two of them always merge. **Shops hold definitions, not instances**: buying makes an
  instance (`ItemAdded.made`), and a thing sold is gone.
- **People** carry no inventory. A person is paid through their household's account
  (`market_trade.household_of_person`).
- **Fights with people end in a yield** (combat.md, enemies.md Q-196). A beaten person yields alive. Finishing one is a
  separate act the player asks for (party.md Q-182, built).
- **Consequence steps** run in a fixed order (`session/turn/run.py`, the tuple after `settle_wayside` and `let_go`),
  on the state as the turn leaves it. Who was present before an act can't be read back after it.
- **Fights open only in resolution:** `resolution.met_on_the_road` (a journey's meeting) and the threat path. The
  world tick (`world_tick.py`) returns world changes only. It also runs when the player is away
  (`run_world_tick_turn`) and inside rests and waits. A rest or wait is cut short by `resolution._cut_short`.
- **Presence keeps people in the scene** until their day turns (`rules/routines.whereabouts`). Only companions follow
  the hero.
- **Routine steps' `activity`** is free text (`world_play_sections.RoutineStep`), so nothing marks a person asleep.
- **Standing** runs −100 to 100, clamped by the reducer, in bands: trusted, respected, neutral, wary, hostile.
- **Temperament** (`rules/dialogue/profiles.TRAITS`): warmth, caution, greed, candour and temper, 1 to 5.
- **Protected people** (`rules/direction.protected`): companions, quest givers, people an open quest's step needs.
- **Companions as witnesses:** party.md decides who witnesses, in one place (`rules/party/members.active_members`).
  Waiting members don't witness.

## 0b. What the economy has built, and how this plan takes it over

world-economy.md phase 8 is built (`rules/economy/crime.py`, `laws.py`):

- **A law record per faction** in the economy's book (`coin_book.LAW`, scope `faction:<id>`). `at_customs` records
  under **the customs row's own faction** (`laws.checked` requires one). `law_turn` collects by the faction of the
  watch row where the hero stands (`authorities.watch_group`). Each record counts `offences` and lists `bounties`
  (`{payee, amount, why, day}`), written whole by `LawRecorded`. Only smuggling writes to it.
- **Treasuries:** each settlement has a funded treasury (`treasury:<settlement>`, started with its watch's wages, and
  paying them). A faction has a treasury (`treasury:<faction>`) only when it has a customs law, and it starts at 0.
  `livelihood.bounty_payer` pays a reward from the giver's settlement treasury, else the richest neighbour that can,
  else the world's.
- **Customs and smuggling** (`at_customs`): caught, the goods are seized, a fine of half their worth is paid at once
  to the treasury, and the offence is counted. At the second offence a "bounty" of the goods' worth is posted.
- **That "bounty" is a debt.** The watch (`law_turn`, a consequence step) collects it where the hero stands: coin
  first, then trade goods carried, sold at the market's bid. `law_turn` also collects loans left unpaid to a lender
  of the settlement.
- **`stolen_from`** is read as **a place**: the settlement a thing was taken from (`theft_known`: known there and in
  its region). Nothing writes it yet ("there is no theft mechanic").
- **Fences** (people whose role trades outside the law) buy stolen goods and contraband at 40% of their worth.
- **Accounts:** every `PurseChanged` names a counterparty (`treasury:<faction>`, a holder, `households:<settlement>`,
  `mint:` or `sink:`). Market goods move by `MarketGoodsMoved`. Other offers keep `StockTaken`. Every campaign has an
  economy from its upgrade (`market_trade.active`); a bare test document doesn't.
- **The Law setting** (lax, normal, strict) is built, and sets customs posts' watch (10, 13, 16).

**This plan becomes the owner of the law record:**

- **One law id:** `faction:<group_id>`, the economy's scope, from the same watch rows. A row with no `group_id` makes
  no law (section 3).
- **One store:** this plan's `law` section. Its first document version moves the economy's `LAW` records into it
  (the upgrade's migration, below). `coin_book.LAW` and `LawRecorded` are then retired, and a smuggling catch writes
  through this plan's `identify` instead.
- **Smuggling's law** is the customs row's faction, `faction:<customs faction>`, whatever the place's own law. The
  post is that law's presence at the border. Where that faction keeps no watch row (so no arrests and no cells),
  its offences are still on its record, with standing charged: a **customs-only law** (section 3). They are **paid at
  its customs posts**: the next crossing of one of its posts takes the fine due before the declaration, **coin only**
  (a post has no market). What the purse can't cover stays owed. That law is never `hostile` and posts no bounty,
  because nobody could act on it.
- **One catch, one offence** (Q-266). A catch is an act (`ActCommitted` `smuggling`), identified at once (`caught`),
  and one offence. Its fine has two parts:
  - **paid at once:** the economy's half of the goods' worth, taken from the purse as today. What the purse can't
    cover stays owed on the same offence;
  - **owed:** on a second catch under the same law, the goods' worth again (the economy's built "bounty"), owed on
    the same offence and collected like any fine due.

  In the case's fine (section 8) the two parts are one `assessed` amount (half the worth, plus the worth again on a
  second catch) and one `paid` amount (what the purse covered at the catch). What is outstanding is worked out from
  them, never stored. The 200-meal cap applies to the combined `assessed`, as for every offence: a change from the
  built rule only for a second catch of goods worth more than about 133 meals, or a first of more than 400. The goods are seized either way. The offence is open
  while anything is outstanding, and standing is charged once (−10).
- **Q-232's bounty:** the second identified `smuggling` offence under a law that has a watch posts that law's bounty
  record (section 11, from phase 4). The record is a reward for hunters, beside the debt, not instead of it.
- **The upgrade's migration** (phase 1):
  - each `bounties` row becomes one open `smuggling` offence owing its amount, charging no standing: past acts aren't
    charged again (Q-260);
  - the `offences` count becomes the law's history count of `smuggling`, and it arms the second-offence rule;
  - no bounty record is posted by the upgrade. From phase 4, the tick posts one when its condition holds, which a
    migrated law with a count of 2 or more and an open debt meets.
- **`law_turn` is split, in two steps.**
  - **Phase 1:** `law_turn` keeps collecting what it collects today, **smuggling debts only**, where the hero stands,
    reading this plan's record: the open `smuggling` offences of the law of that place's watch row. Its order is
    unchanged (coin, then goods sold at the market's bid), and paying settles them. Every other offence is met only
    by an arrest, so its choices always come up.
  - **Phase 2:** stops and paying at a post (section 9) replace that half. `law_turn` keeps only loans.

  Nothing the hero owes goes uncollected between the two.
- **`stolen_from` keeps its built meaning** (the place taken from). This plan adds `stolen_owner` and `act_id`
  (section 6). `crime.theft_known` reads the law's knowledge for a thing with an `act_id` (section 14). A thing an
  author or a quest marked stolen, with no act, keeps the built rule.
- **Fences are built** and are the way to sell stolen goods. This plan only writes the goods they buy.
- **The Law setting** is the built row. This plan adds its notice and fine steps (section 15).

## 0c. Where the coin goes

Every coin this plan moves names both sides (world-economy.md section 4). "The settlement's treasury" below means
`livelihood.bounty_payer`'s rule applied to the place of the act or the arrest: its settlement's treasury, else the
richest neighbour that can pay, else the world's (minted). `bounty_payer` takes a giver's id today, so it gains a
variant that takes a place (`payer_for_place`), sharing the rule. With no economy (`market_trade.active` false), every payee
below is `sink:law`, and every payer is `mint:law`.

| Flow | From | To |
|------|------|----|
| a fine's base | the hero | the treasury of the settlement where it is paid |
| a fine's value part (compensation) | the hero | the victim's account (`household_of_person`, or the holder) |
| a smuggling fine | the hero | `treasury:<customs faction>`, as built |
| a bribe to a guard | the hero | the guard's account (`household_of_person`) |
| hush money | the hero | the witness's account (`household_of_person`) |
| a bribe to hunters | the hero | `sink:bribes` (hunters are strangers with no account) |
| stolen coin (a pocket, a strongbox) | the victim's account, or the strongbox's reserve | the hero |
| a strongbox's coin, when rolled | its owner's account | the strongbox's reserve (`strongbox:<place>`, an account part) |
| a bounty's reserve, when posted | the treasury of the settlement where the triggering offence was identified (or `mint:bounty` by the rule's last step) | `bounty:<id>` |
| a bounty paid (hunters brought the hero in) | `bounty:<id>` | `sink:bounty_hunters` (hunters are strangers) |
| a bounty withdrawn, or closed by a detention nobody is owed for | `bounty:<id>` | the record's `from` account; a minted reserve goes to `sink:bounty_withdrawn` |
| a wanted person's reward | the treasury, by `bounty_payer` | the hero |

- **New account parts:** two part keys join `coin_book.ACCOUNT_PARTS`, and so the conservation sums:
  `bounty_reserves` (holding `bounty:<id>` accounts) and `strongboxes` (holding `strongbox:<place>` accounts). A
  strongbox's coin lives only there; the law section's record of it is named `law.strongbox_hauls` (its `week` and
  `items`), so the two names never meet.
  - **Opened before coin moves in.** `coin_book.transfer` only credits an account that already sits in a part
    (anything else is counted as unaccounted, sunk coin). So `StrongboxRolled` and `BountyPosted` first open their
    account in its part with 0 cash, as `_holder_opened` does, and then move the coin. `BountyPaid` and
    `BountyWithdrawn` remove the emptied `bounty:<id>` account, so `bounty_reserves` holds only open bounties.
  - **Never overdrawn.** A transfer that would overdraw raises `BookRefused`, rejecting the whole change. A strongbox
    roll takes at most the owner's cash, and a reserve at most what `payer_for_place` says the treasury holds. `mint:law`, `mint:bounty`,
  `sink:law`, `sink:bribes`, `sink:bounty_hunters` and `sink:bounty_withdrawn` are named sources and sinks.
- **When the treasury can't hold a bounty** (`bounty_payer` gives a taxing council that is broke, with no neighbour
  able to pay):
  - the bounty posts at what that treasury can reserve, if that is at least 20 meals;
  - below that, it waits, and the tick tries again each day.

  A council that levies no tax is never broke: the world's mint pays. A waiting bounty changes nothing else: the
  watch's response and the record stand as they are. A broke town simply can't pay hunters.

## 1. What the player experiences

- **Things belong to people.** A stall's goods are the seller's. A house is its household's. The ring on the
  counter of a shut shop is the jeweller's. The hero can take any of it. Whether anyone sees decides the rest.
- **Stealing is a roll against who is watching.** Lifting a purse in a crowded square is hard, and in an empty lane
  at dusk easier. Before the roll, the card says who could see ("Tomas, Elara and one of the watch are here"). A clean
  lift goes unnoticed. A clumsy one is seen by some or all of them, and a failed one is a theft all the same.
- **Places have doors and hours.** The smith's is open from eight to six, then locked. A house is private. The
  barracks are for the watch. Going in where the hero shouldn't is trespass if someone sees them go in, or walks in
  on them. An empty house can be searched and left before its owner comes home.
- **People react as themselves.** A careful seller shouts for the watch. A hot-tempered one goes for the hero. A
  friend who sees it says nothing, but remembers. A greedy onlooker may want a share to stay quiet.
- **The watch comes on foot.** A guard who sees it acts at once. A shout brings one in the minutes it takes them to
  come. The hero who is gone by then is wanted, not caught.
- **The law knows only what it has been told.** A robbery found in the morning is talked about with no name. A
  witness, or the ring turning up in the hero's hands, puts a name to it. The watch on duty knows their face from
  then on, and the law's other towns a few days later.
- **The law answers in steps the hero understands:**
  - pay the fine (never enough for a killing);
  - go quietly to the cells and serve the time;
  - talk the watch down, for a small offence;
  - bribe a guard who'd take it;
  - run, or fight, which makes it worse.

  Losing a fight to the watch means waking in a cell, not in a grave.
- **A bad enough record carries a bounty.** The law offers a reward for bringing the hero in, and hunters come
  looking on the roads. Paying the fines, serving the time or earning a pardon ends it.
- **The hero can hunt bounties too.** A watch post has wanted people on its board.
- **Stolen things are known.** Offering a stolen ring to an honest seller in its own law's lands may get it
  recognized, and the hero named. A fence buys it at a fraction of its worth.
- **Companions judge it** by their leanings: Dace, who values the law, thinks less of the hero for every purse
  lifted, and Ines, who values gain, more.

## 2. Principles (from AGENTS.md and the roadmap's invariants)

- **One pipeline.** A crime is a turn's committed `StateChange`s: the reducer applies them and the turn's commit saves
  them. A fight opens only in the resolution step of the hero's own turn.
- **What happened, and what is known, are kept apart.** The campaign stores the act as it happened. People know what
  they noticed (their memories and stored decisions). The law knows what was reported or found. A warrant, a fine, a
  lost standing or a bounty comes only from what the law knows, with a name to it (section 4).
- **Decided once.** A witness's decision is made when the act resolves, from the state before it, and stored. Later
  steps carry it out; they never decide it again from a state the act has changed.
- **The model proposes, code decides.** The intent reading proposes the act. Code decides whether it is a crime, who
  could see, who noticed, who reports, what the law knows, and the fine, the time and the bounty. The narrator and
  the line writer only phrase it (Q-14, claims by subject).
- **Seeded rolls named by purpose:**
  - the act's check keeps the check's own seed (`check.{kind}.{target}.{turn}`);
  - notices: `crime:notice:<turn>:<act kind>:<npc>`;
  - strongbox hauls: `crime:haul:<place>:<week>`;
  - bribes: `law:bribe:<turn>:<npc>`.

  There is no wall clock and no `uuid4`. Ids are made from the turn's revision (section 16).
- **No world's content in the engine.** Offences, access kinds, sleep states and the legal status's values are closed
  lists. Who keeps the watch, where the cells are and who is wanted are the world's data.
- **One owner per mechanic and per consequence** (sections 7 and 16).
- **A document version for each phase that changes the stored shape** (section 16).
- **No death from the law** (Q-252).

## 3. Jurisdiction: where a law applies

- **Two kinds of law,** each `faction:<id>`, each with one record:
  - **a watch law:** a watch row's group. A place is under it when `watch_row` finds a row for the place (its own, or
    its settlement's) and that row names a group. Every row with the same group is one law. It has everything below:
    arrests, cells, `hostile`, bounties;
  - **a customs-only law:** a faction with a customs law and no watch row (section 0b). It has a record, standing
    and payment at its posts, coin only. It has no jail, no arrests, never `hostile` and no bounty. Its offences
    happen at its border posts, whatever law the place has. A faction with both is one watch law, whose record also
    takes its customs catches.
- **A row with no group makes no law.** It still answers a Q-137 call exactly as today: its band's toll is
  `toll_for`, paid and settled in the fight as a toll, as built. It keeps no record, takes no standing (none was taken
  before either, with no group) and posts no bounty. The fixed 10-meal threat fine (section 5) is the law's, so it
  applies only where there is a law. A crime other than a threat, under such a row, is a crime with no law (below):
  its guards decide as anyone else would, not `arrest`. A world that wants a law names the group. Bundles and World
  Forge always do.
- **Places without a law:** the wild, the road (except a customs post, for smuggling), a ruin, a lawless town, a row
  with no group. A crime there is still noticed, and still costs regard and memories. The victim still reacts. There
  is no record.
- **Two laws are two records.** Standing, offences and bounties under one never touch another.
- **The row grows** (optional, the world's data):
  - `jail_id`: this row's cells;
  - `strictness`: `lax`, `normal` or `strict` (default `normal`, section 15);
  - `corrupt`: the watch takes bribes as a rule (default `false`).
- **A jail is checked.** `jail_id` names a place of the row's settlement with `holds_prisoners: true`. World Forge
  proposes a cells room inside the watch's place (an interior part, maps.md), which code checks.
- **Detention always has somewhere to go.**
  - **The escort:** a row with no jail of its own escorts the hero to the nearest valid jail of the same law, by the
    route graph (ties broken by the lower place id). The journey's hours count toward the sentence. The escort is no
    road journey: no encounters, no needs beyond the cells' floor, and companions wait where the hero was taken.
  - **A watch law needs at least one valid jail:** the world's check refuses watch rows of a law that has none, and
    a running world whose watch law lacks one has no law there until it does. A customs-only law needs no jail.
- **Bundles get watch rows (with groups) and cells** in phase 1:
  - **the starter town:** Captain Aldric and the watchtower's guards, under the Town Council
    (main-story-sample-market-road.md);
  - **Aurelia and Vesper-9:** their guards and enforcers;
  - **running campaigns of the bundles** receive them at phase 1's upgrade, copied from the bundle (Q-265).

  World Forge proposes rows for a generated world from its people's callings (`_FIGHTER_WORDS`), checked like every
  mark.

## 4. The crime's life: an act, an incident, an identified offence

| Layer | What it is | Who knows it |
|-------|-----------|--------------|
| **Act** | what the hero did, as it happened: kind, place, victim, what was taken, the minute, who was there, who noticed and what each decided | the campaign; the hero; companions who witnessed it; each noticer, as a memory |
| **Incident** | the law's case: something it knows happened under it, with or without a name | the law, from a report or a discovery |
| **Identified offence** | an incident the law can put to the hero | the law, and every watch of it once word arrives |

**An act becomes an incident** by a report (a noticer's, so identified at once) or a discovery (anonymous): a short
count or an empty strongbox found at the owner's next routine step there, a forced lock found, a body found.

**An anonymous incident is identified** by a later report of a noticer who decided to report later, by the thing taken
being recognized (section 14), or by a confession (the hero turns themselves in at a post).

**Only an identified offence** carries a fine, costs standing, counts toward a bounty and makes the hero `wanted`. An
anonymous incident makes a rumour with no name, and waits.

**Restitution:**

- **Before identification:** giving the thing back to its owner (or meeting their `ask_back`) settles **the owner's
  own response**: their own stored decision to report is set aside, and they remember a `returned` act (−5 regard).
  It does not touch anyone else's stored decision. One person's forgiveness never rewrites what another person saw:
  - **no other report is still due** (every other noticer decided `quiet`, or their hush was paid): the act closes.
    A known anonymous incident closes as `returned`, and nothing reaches the record;
  - **another noticer will still report** (`report_later`, an unpaid `hush`): their report identifies the offence
    when it comes, with its value part already remitted. Only the base fine remains.
- **After identification** (a guard's `arrest`, a `call`, any report already made): giving the thing back remits its
  value part, leaving the base fine (section 5). The offence stays on the record. In scenario 47, Holt's arrest
  identifies the theft in the same resolution as Tomas's `ask_back`, so returning the ring to Tomas leaves 5 meals
  owed.
- **One restitution order,** a pure function (`rules/crime/restitution.settle_property`) used by everything that
  takes the hero in or settles a fine: paying at an arrest or a post, going quietly, being taken to the cells by the
  watch or hunters, and a confession. It runs before anything is worked out from the fine:
  1. find the stolen instances the hero can still hand over (pack, worn, evidence chest), by `act_id`;
  2. return them to their owners (`ItemsReturned`, destinations below);
  3. remit their value parts on their offences (`remitted` grows, section 8);
  4. work out `fine_due` again;
  5. then decide: whether "pay" can be offered and what it costs, or how long the cells are (section 10);
  6. move what is still owed through the economy (section 0c).

  A thing's value is never both returned and paid for.
- **Only the real thing goes back,** where the hero can still hand it over: from the pack, worn, or from the cells'
  evidence chest. A thing sold, given away, dropped or traded can't be returned that way. Its value stays in the
  fine as compensation, and that part is paid to the owner's account rather than the treasury. No settlement makes a
  copy.
- **Where returned things go** (`ItemsReturned`, each by the act's source):
  - a stall's market goods go back to the holder's count (`MarketGoodsMoved`);
  - another offer's stock goes back to that offer's count (`StockTaken` with `remaining` set one higher and
    `returned: true`; `remaining` is the count left, so the reducer sets it);
  - a floor's things go back to the place's floor, owned;
  - a strongbox's go back into the strongbox;
  - a pocket's coin goes back to the person's account (`household_of_person`).

**The lifecycle** (the forwarded review's diagram, with who-noticed and reactions decided before the commit):

```mermaid
flowchart TD
    A["Player proposes an act"] --> B["Code checks the target, its owner and the law here"]
    B --> C["Read, before the act: access, who is present and awake, temperaments, trust"]
    C --> D["Resolve the act, each notice roll, and each noticer's decision"]
    D --> E["Commit: ActCommitted with the decisions; a call, a fight or an arrest opened in resolution"]
    E --> F["Consequences: memories, regard (crime_consequences); bond (party_deeds)"]
    F --> G{"Reported or discovered?"}
    G -->|No| H["The act alone: the law knows nothing"]
    G -->|Yes| I["IncidentKnown: the law's case"]
    I --> J{"Hero identified?"}
    J -->|No| K["Anonymous incident: a rumour with no name"]
    K -->|"a later report, recognized goods, a confession"| L
    J -->|Yes| L["OffenceIdentified: on the record, standing charged once"]
    L --> M["legal_status: standing, watch, bounty, fine due"]
    M --> N["On the hero's next turn there: the watch, the arrest, the cells; hunters on the road"]
```

1. **The player proposes an act:** steal, pick a lock, go in, attack, finish.
2. **The act's resolver reads the state before the act:** the target's owner, the place's access and law, who is
   present and awake, the active companions there, each person's temperament and trust.
3. **It resolves the act,** each notice roll, and each noticer's decision (section 7), and returns them in one
   `ActCommitted`. A reaction that is a fight or an arrest is opened by the same resolver, there and then.
4. **The reducer applies, the turn commits.**
5. **Consequence steps read only committed changes.**
6. **Later reports, discoveries and identifications** come as changes from the law's tick step (`ReportMade`,
   `IncidentKnown`, `OffenceIdentified`), carrying out decisions already stored.
7. **The legal status** is worked out from identified offences only (section 8). The watch acts on it on the hero's
   own turn (section 9).

## 5. Offences: a closed list

| Offence | What it is | Severity | Fine, in meals (`staple_price("meal")`) |
|---------|-----------|----------|------------------------------------------|
| `trespass` | being somewhere the hero has no right to be, and being found there | 1 | 2 |
| `break_in` | trying to force a lock on a place or strongbox that isn't the hero's | 2 | 5 |
| `theft` | trying to take what is someone's without leave: from a stall, a strongbox, a private floor | 2 | 5, + twice the value taken |
| `pickpocket` | trying to take a person's coin | 2 | 5, + twice the value taken |
| `bribery` | a bribe offered to a guard who refused it | 2 | 10 |
| `threat` | a threat that made someone call the watch (Q-137's path) | 2 | 10 |
| `smuggling` | goods hidden at a customs post and found (section 0b) | 2 | the economy's: half the goods' worth, + their worth again on a second catch |
| `assault` | a fight with a person that the hero started, under a law | 3 | 20 |
| `resisting` | breaking away from an arrest, or fighting the watch or hunters | 3 | 10 |
| `escape` | leaving the cells before the time is served | 3 | 20 |
| `killing` | finishing a yielded person (Q-182) | 5 | none: the cells, and a bounty at once |

- **Attempts are crimes.** Theft, pickpocketing and a break-in are the try. A try that took nothing pays the base
  fine (Q-264).
- **The value** of a thing taken is its price at that market today (the economy's bid for market goods, the offer's
  price otherwise), or the coin itself.
- **An offence's fine** is assessed once, at most 200 meals (smuggling's combined parts included). The base fine is
  the fixed part of the column above; the value part is the rest. The fine due is the sum of what is outstanding on
  open identified offences (section 8), with no cap of its own. The Law setting and the row's strictness scale fines
  (section 15).
- **The threat's fine** is a fixed 10 meals, not `toll_for`. A fifth of a rich hero's purse would cross the bounty
  threshold by itself.
- **Severity** sets:
  - the standing an identified offence costs (−5 × severity);
  - whether the watch can be talked down, or a guard bribed for it (severity 2 or less);
  - whether it can be settled with coin (everything but a killing).

  Time in the cells comes from the fine alone (section 10).
- **One fight, one charge.** A fight the hero started is one `assault`. Finishing a yielded person is a `killing`,
  a new act even in a fight the other side started. People always yield; nobody dies of a blow (section 0), so there
  is no other killing.
- **Self-defence** (a fight the person started, a road fight, a toll band) is no offence.

## 6. Ownership, access, things and locks

### Owners

- **A seller's stock** is the seller's: a holder's market goods (the economy's counts) or an offer's stock.
- **A person's pocket** is their coin, from their account (`household_of_person`). People carry no inventory, so a
  pocket holds coin only. A quest's item that a person holds is taken by its quest step's own path (a step that names
  theft as a way), never by a pocket.
- **A place's floor:** a place with an owner owns what lies on its floor, except what the hero dropped there.
- **A strongbox** is one per private place or shop (phase 3). It holds coin from the owner's account (moved into the
  strongbox's record when rolled, so no coin is made) and 0 to 2 things of the owner's trade, rolled with
  `crime:haul:<place>:<week>`. It refills weekly and is locked.

### Things that are stolen or owned keep their identity

- **A stolen instance's id carries its act:** `<the id it would have>!<act_id>`. It never merges with the hero's
  own stack of the same thing, nor with another act's, and survives every drop and pick-up, because merging goes by
  id (`reducer._put`).
- **The row carries** `stolen_from` (the place taken from, as the economy reads it), `stolen_owner` and `act_id`.
- **Taking makes an instance:**
  - stealing from a stall makes one as buying does (`ItemAdded.made`), with the marks, and lowers the holder's count
    (`MarketGoodsMoved`, a move with no transfer) or the offer's (`StockTaken` with `stolen: true`);
  - from a floor or a strongbox, the thing is moved and re-marked. `ItemPickedUp` gains `new_item_id` and the marks.
- **The hero's things on an owned floor:** `ItemDropped` gains `owner: hero`. The floor row's merge key is its id and
  owner, so the hero's things never merge with the owner's. Taking back what is the hero's is never theft.
- **A stolen thing sold is gone,** as every sold thing is. It is recognized, if at all, at the sale (section 14).
- **Coin is coin.** Stolen coin joins the purse. The record keeps the amount (`value`) as compensation owed.

### What a pocket can give (Q-256)

- coin only (above);
- never what the person wears or wields, never knowledge (a secret, a fact, a topic);
- from a protected person as from anyone (Q-258), never from a companion or a hireling;
- **one try a day,** whatever the roll (`PocketTried {npc_id, day}`). A second try that day is refused ("Tomas has his
  hand on his purse now").
- **A sleeping victim** is present for the roll, at −4 difficulty, and notices only at the "anyone else" column.

### Sleep, a closed marker

- `RoutineStep` gains `state`: `awake` or `asleep`, default `awake`. The world's derivation reads an authored
  `activity` of sleep ("sleeps", "asleep", "in bed") as `asleep`, once, at launch and at the upgrade, checked like
  any mark. After that only the field is read.
- **A home** is a place where a person's routine has an `asleep` step. A made person with no home place
  (population.md) is never asleep anywhere the hero can be: they are awake where they stand.

### Access (a closed list per place)

| Access | Who may be there | Default for |
|--------|------------------|-------------|
| `public` | anyone, any hour | streets, squares, markets, roads, the wild, inns' common rooms, temples |
| `shop` | anyone during its hours; nobody else after them | a place where a provider's routine works: its hours are their working hours |
| `private` | its household, guests, a renter, companions of any of these | a home; an inn room the hero hasn't rented |
| `restricted` | members of a named group, and those they let in | barracks, a guild hall, a watch post's back rooms and cells, a lord's keep |

- **A place gains** `access`, `owner_id`, `hours` and `holds_prisoners`, derived from routines and providers unless
  authored.
- **"Let in"** is a fact: invited (an ask met, a quest step sending the hero there), a rented room (`ServiceReserved`),
  or standing `trusted` with a restricted place's group.

### Trespass: entering, staying, leaving

- **Going in is a `travel` turn** (the mechanic that moves the hero). Into a place the hero may not be, it asks first
  on a card ("This is Orik's home. Go in anyway?"; `PlannedAction.confirmed`). A typed clear intent ("sneak into
  Orik's house") goes ahead.
- **Sneaking in** is the same `travel` turn with a `sneak` slot: the travel resolver rolls the `sneak` check and moves
  the hero either way. On a failure, the visit is `open`.
- **A locked place** refuses the travel ("It's locked.") until it is opened. Picking the lock is its own `check`
  turn; going in is the next.
- **The act is written on entering:** `ActCommitted` `trespass`, with whoever noticed (perhaps nobody). An `open`
  entry is noticed by everyone already present and awake. A `hidden` one is noticed by them through the notice table
  at the sneak's band. Companions judge it whether or not anyone else saw. It becomes an offence only if reported.
- **The visit** (`law.visit {place_id, act_id, manner, band, warned}`) keeps the manner (`open`, or `hidden` with the
  sneak's band).
- **Staying:** the law's tick step finds who arrived since the clock last moved (`whereabouts(..., since=...)`, people
  present now and not before). Each arrival notices with the notice table, or always for an `open` visit, and
  decides (section 7). This is an `ActNoticed {act_id, npc_id, decision}`. A new `sneak` ("I hide behind the counter")
  sets a new band.
- **Leaving** before anyone noticed: no offence. The act stays for companions and for what was taken.
- **The owner or household, noticing first,** asks the hero to leave, once a visit (`warned`). Leaving ends it with a
  memory and −5 regard. Still there on the next turn, or back the same day, is reported. The day's warned places are
  kept in `law.warned {place_id: day}`.
- **The watch, noticing,** reports, and the arrest opens on the hero's turn (section 9).

### Locks

- A shop is locked outside its hours, a private place when its household is out or asleep, a restricted place
  always, a strongbox always.
- `pick_lock` on a place or strongbox is a `break_in` act whether it gives or not. On success it opens
  (`LockOpened {target_id, until}`) until the owner's next routine step there.
- A key is an item naming the lock: given, a quest's, or stolen.
- The town map marks shut and private places, and a drawn door shows locked while it is.

## 7. Noticing, deciding, reporting

### Who is present

- **For the roll:** everyone at the place who is awake, the victim included, awake or asleep. Sleepers other than the
  victim are left out, but wake and notice on a failure.
- **Witnesses:** the same people, without the victim, who has their own column.
- **Companions:** the active members at the act (`party.active_members`, there with the hero). They witness, never
  report, and judge it. `ActCommitted.companions` lists them. Waiting members don't witness.
- **The card and the dice offer** list the people present before the hero commits.

### The action check and the notice rolls are two things

- **The action check** decides whether the act works. It rolls whenever its mechanic needs one, with or without
  anyone there:
  - `pick_lock` always: an empty shop's lock still has to give;
  - `sneak` always: its band is kept on the visit (`law.visit.band`) for whoever comes in later;
  - `steal` whenever anyone is present for the roll, and always on a pocket (the victim is there). Taking an
    unattended thing from a floor or an opened strongbox, with nobody present, needs no check: it is taken.
- **The notice rolls** decide who saw it. One per person present for the roll, read at the action check's band
  (below). With nobody present, there are no notice rolls, and the act is unseen. The action check still stands.
- **Where there is no action check** (the unattended take), there is nobody to notice either.

### The roll and the notices

- **One action check:** `steal` (theft, pockets), `pick_lock` (a lock), `sneak` (going in), with the usual bands.
  - **`steal` is a new check kind** on dexterity, under the stealth skill (Q-257). It is added to `_RESTS_ON`,
    `CHECK_KINDS`, the dice labels and the game master's lists, with its own branch in `checks._consequence` that
    returns nothing: the crime rules own its outcome.
  - **Difficulty:** moderate (13); +1 for each witness beyond the first, at most +4; for a pocket, + the victim's
    caution − 3, or −4 asleep; −2 at night (outside 06:00 to 21:00); minus a helping tool's bonus.
- **Each person present** then rolls `crime:notice:<turn>:<act kind>:<npc>`:

  | Band | The victim | The watch | Anyone else |
  |------|-----------|-----------|-------------|
  | strong | 0% | 10% | 0% |
  | success | 10% | 30% | 10% |
  | cost | 50% | 75% | 40% |
  | failure | 100% | 100% | 100% |

  These are scaled by the Law setting and strictness (section 15), and halved at night except for the victim. The act
  succeeds on strong, success and cost, and fails on failure, which is still the act. `ActCommitted.outcome` says
  which (`done` or `failed`), so memories, the narrator and the line writer are told it outright, never left to infer
  it from the band.

### Each noticer's decision (code, from temperament and trust before the act, no roll)

The decision is made once, stored in `ActCommitted.decisions` as `{npc_id, decision, due}`, and carried out by change:

The rows apply in order, top to bottom; the first that fits decides. Who the person is to the hero (trust, a fence,
greed) comes before what their temperament would do with a stranger:

| # | Who | Decision |
|---|-----|----------|
| 1 | **a watch member of the law**, on duty or not | `arrest`: identified now; the arrest opens in this resolution (section 9) |
| 2 | **the victim, trusting** (trust ≥ 50) | `ask_back` when something was taken: a "give it back" ask, which, met, settles the victim's own response (section 4) and never anyone else's; `let_go` when nothing was: −10 regard, a memory, no report |
| 3 | **the victim, hot and reckless** (temper ≥ 4, caution ≤ 2; never a protected person) | `attack`: a fight they started, opened in this resolution |
| 4 | **the victim, careful** (temper ≥ 4 and caution ≥ 3, or caution ≥ 4) | `call`: identified now; an alert (section 9), or a report alone when no guard of the law is on duty in the settlement |
| 5 | **the victim, anyone else** | `report_later`, due at their next routine step |
| 6 | **anyone else noticing**, trusting the hero (≥ 50), or whose role trades outside the law (`crime.FENCES`, the economy's) | `quiet` |
| 7 | **anyone else noticing**, greed ≥ 4 | `hush`: a keep-quiet ask of a fifth of the fine; paid, `quiet`; unpaid by the end of the day, a report |
| 8 | **anyone else noticing**, candour ≥ 3 or caution ≥ 4 | `report_later` |
| 9 | **anyone else** | `quiet` |

Rules:

- **A report names the hero,** since noticing means seeing who did it. `report_later` is carried out by the law's
  tick step when `due` passes (`ReportMade {act_id, npc_id}`, then `IncidentKnown` and `OffenceIdentified`). It is
  not re-decided from the person's trust then.
- **Each decision is its own.** Several noticers of one act each keep their decision. A victim's `ask_back` or
  `let_go` settles only the victim's response; a guard's `arrest` and another witness's report stand (section 4).
- **A guard's authority:** a watch member of the law who personally sees an act may arrest, on duty or not, if awake
  and present. Only guards on duty are sent to a call, stop a wanted hero, or keep the cells (section 9). A guard of
  another law, or of a row with no group, decides as anyone else.
- **Threats keep Q-137 exactly:** a careful threatened person with no watch on duty only ends the conversation (no
  report). The new `call` without a guard applies to crimes, not to threats.
- **What someone only finds afterwards is a discovery,** anonymous (section 12).

### One owner for each consequence

| Consequence | Owner | Reads |
|-------------|-------|-------|
| the record, the fine, standing with the law's group | `rules/crime/record.identify`, called by any resolver or tick step that identifies an offence | the offence |
| people's memories and regard | `crime_consequences` (consequence step, placed just before `witnessed` in `run.py`'s tuple) | `ActCommitted`, `ActNoticed`, `ReportMade`, `OffenceIdentified`, `OffenceSettled`, `BribeTaken`, `HushSettled`, `HuntersBribed`, `Jailed`, `Released`, `ItemsReturned`, `PersonDelivered` |
| companions' bond | `party_deeds` (party.md's owner for every deed) | the same changes, by its table (section 13) |
| a reaction's fight or arrest | the act's resolver, from the state before the act | — |

The older paths stand down where an act is a crime:

- **`pick_lock` and `sneak`** on something owned, or into a place the hero may not be, write no `pick_lock:noticed`
  or `sneak:noticed` regard and no `forced_a_lock` memory. Those that aren't crimes keep today's.
- **A gift to a stolen thing's owner** (`ItemRemoved.to_npc` equal to its `stolen_owner`) is a return: no `GIFT`
  memory and no gift deed. The return's own memory and deed apply.
- **Attacks** keep the fight's `attacked` and `saw_an_attack` regard and memories. The crime rules add only the
  offence.
- **Finishing** keeps party.md's finishing deed. The crime rules add only the `killing` offence.
- **Threats** keep `ThreatAnswered`, `ConversationEnded`, the reckless attack and the watch's fight.
  `answer_threat` stops writing its own `StandingChanged` (`REPORTED`). The `threat` offence charges −10 through the
  law, once. The watch band's toll is that offence's fine, and paying it is the law's `OffenceSettled`.

The crime rules' own regard and memories:

- **Regard:** theft or pickpocketing −15 for the victim and −5 for others who noticed; trespass or a break-in −5; a
  refused bribe −10.
- **Memories** (memory.md witness events): `stole` (4 victim / 3 other), `tried_to_steal` (3 victim / 2 other),
  `trespassed` (2), `broke_in` (3), `tried_to_break_in` (2), `arrested` (3, the watch), `jailed` (2), `returned` (3,
  the owner), `bribed` (3, the one paid). The act's `outcome` picks between a deed and its try: "stole a ring from
  Elara", or "tried to steal a ring from Elara". The offence, the fine and the companions' deed are the same either
  way (section 5, Q-264).

## 8. What the law knows: the record and the legal status

- **The record** (`law.cases[law_id]`) holds the law's cases until the weekly compaction. Each case has:
  - `incident_id`, `kind`, `day`, `place_id`, `victim_id`, `value`;
  - `known_day` and how: `reported` or `discovered`;
  - `identified`: false, or `{day, how, act_id}`, with how one of `witness`, `recognized`, `confessed` or `caught`;
  - `fine`: `{assessed, remitted, paid}` in coins. `assessed` is set once at identification (and grows once, on a
    second smuggling catch). `remitted` is the value part taken off by restitution. `paid` is what has reached the
    treasury or the victim. **Outstanding** is `assessed − remitted − paid`, worked out, never stored. A killing's
    fine is `{0, 0, 0}`;
  - `bounty`: the id of the bounty record that covered this offence, or none (section 11);
  - `status`: `open`, `returned`, `paid`, `served`, `pardoned`, `dropped` or `cold`. An offence with a fine becomes
    `paid` when nothing is outstanding.

  Nothing is erased by a bribe: it sets `dropped`.
- **The acts** (`law.acts`) are what the hero did, with the stored decisions. They are read for later reports,
  identification, restitution and companions, never by the watch.
- **One legal status per law** (`legal_status`), from the open identified offences, the bounty record and standing.
  Four properties, each its own:

  | Property | Values | When |
  |----------|--------|------|
  | `warrant` | `clear`, `wanted` | `wanted` while any identified offence is open |
  | `watch` | `normal`, `hostile` | `hostile` only when `wanted`, and: an open killing, or two open escapes, or standing with the law's group in the `hostile` band |
  | `bounty` | `inactive`, `active` | `active` while the law's bounty record is open (section 11) |
  | `fine_due` | coins | the sum of what is outstanding on open identified offences (a killing adds none) |

  `warrant` is named apart from the numeric standing with the law's group, which stays the standing section's.
  A `clear` hero is never attacked on sight, whatever their standing. A hero who killed is `wanted`, `hostile` and
  `active` at once.
- **Word travels.** An identified offence, or an anonymous incident's rumour, is known at the law's other
  settlements after the days between them over open routes (at least 1; 3 where no open path joins them, the law's
  messengers). Amended by news-and-reputation.md (section 4, version 51): when a case first becomes known, its
  **notice** is stored on it, `{settlement or place of the law: days}`, relative to each reader's base day
  (`open_offences` from the identification, stolen goods from `known_day`), worked out once by
  `word.travel.arrival_days(..., messengers=True)`; a settlement the notice doesn't name reads 3. A road closed after
  the case is known no longer delays the law's word.
- **Settling settles everywhere,** at once.
- **Standing:**
  - **charged once:** `identify` writes −5 × severity as `StandingChanged` (source `crime:<kind>`). It records in
    `law.standing_lost[group]` the delta actually applied after the reducer's clamp at −100, never the nominal one;
  - **recovered:** +1 a week from `standing_lost` while the law has no open identified offence, until it is 0, never
    above 100. Paused while one is open; resumed after.
- **History never lapses** (Q-253), but its detail is bounded. The weekly tick compacts:
  - **an act** is kept while something can still come of it: a decision not yet carried out (`report_later`, `hush`,
    `ask_back`), a discovery still due, a stolen instance with its `act_id` in the hero's pack, worn, in the evidence
    chest or on a floor, or an open case. Otherwise it is dropped, and its anonymous case closes `cold`;
  - **settled or cold cases** become summaries in `law.history[law_id]`: `{kind, day, place_id, status, fine}`;
  - **summaries** are capped at 50 per law; beyond that, the oldest fold into `{kind: count}`;
  - **pruned too:** `pockets` and `warned` entries older than today, and `locks` past their `until`.

## 9. The watch answers: on foot, on the hero's turn

### Fights and arrests open only on the hero's own turn

Every arrest, every hostile watch's attack and every hunters' meeting opens in the resolution step of a turn the
player takes. It never opens in a tick. That is how `met_on_the_road` opens a meeting: with its card, its initiative
and its place on the map.

- **The tick only prepares.** The law's tick step moves alerts on (guards placed when they arrive), carries out
  stored decisions, posts bounties and compacts. It opens nothing.
- **Pending arrests** (`law.pending_arrests {place_id: {law_id, npc_ids, incident_ids, since}}`) are what the tick
  leaves for the next turn's resolution to open. One is set when an alert's guards arrive (`WatchArrived`) or when a
  guard notices on the tick (an `ActNoticed` with `arrest`, a trespasser found by an arriving guard).
  - **Kept per place, never overwritten.** A place is under one watch law (section 3; a customs-only law makes no
    arrests), so two arrivals at the same place on the same tick are the same law's: they **coalesce** into one
    entry, their guards and incidents joined and the earlier `since` kept. Arrivals at different places are separate
    entries, whatever their laws.
  - **Opened:** the resolution of the hero's next turn at that place opens one arrest for the entry, over every open
    offence of its law, and clears it (`ArrestOpened`).
  - **Closed:** an entry for a place the hero isn't at, or whose guards' day has turned, clears with no arrest
    (`AlertClosed`). The offences stay on the record.
- **A rest or wait** that crosses an alert's arrival, with the hero at the place, is cut short there
  (`resolution._cut_short`), and the arrest opens in that turn's resolution.
- **A world tick with the player away** (`run_world_tick_turn`) places guards who arrive, and they stay until their
  day turns. If the hero is still there on their next turn, the arrest opens then. If the guards have gone by then,
  the alert closes with no arrest.

### Seen, called, arriving

- **A guard who notices** an act decides `arrest`. The act's resolver opens the arrest in the same resolution.
- **A call** (a victim's `call`, or Q-137's threat path from phase 2) identifies the offence at the call and raises an
  alert (`WatchAlerted {alert_id, law_id, place_id, incident_id, npc_ids, arrives_at}`):
  - **who:** the law's watch members of that settlement who are on duty (awake, at their post or on their routine,
    not in a fight, not protected, not companions). The nearest by route minutes come, up to `band_size`. Ties go to
    the lower npc id;
  - **when:** now plus those minutes, at least one tick. A guard already there is "now";
  - **arriving:** when the clock reaches `arrives_at`, the tick places them (`PresenceChanged`) and, if the hero is
    there, sets the pending arrest (`WatchArrived`). The arrest opens on the hero's turn, as above. If the hero has
    gone, `AlertClosed`, with no arrest. The offence is already on the record.
- **In phase 1,** before alerts exist, a Q-137 call keeps today's instant watch from the row's place (`watch_on_duty`),
  now paid through the law.
- **A wanted hero met by the watch:** at a place where word has arrived and a guard of the law is on duty, at most
  once per place per day (`law.stops {place_id: day}`), opened in the resolution of the turn the hero arrives or the
  first turn there.

### The arrest's terms

**Restitution comes first, before the card is drawn.** When the arrest opens, `settle_property` (section 4) returns
the stolen things the hero holds and remits their value parts, and only then is `fine_due` worked out. Every figure
on the card (the toll, whether "pay" is offered, the cells' time) is from that reduced amount. A marked thing is
never sold to pay a fine.

The band fight with a fine (`Opening(band=..., toll=fine_due, fine=True)`). The card offers:

- **Pay the fines:** settles every open offence that has a fine (`paid`).
  - **Order of payment:** coin first, then the hero's own trade goods carried, sold at the market's bid, as
    `law_turn` collects today.
  - **Where there is no market here** (a watchtower, a village with none, the hunters' road): coin only. "Pay" is
    offered only when the purse covers the fines due. Otherwise the card offers the other ways.
  - **Where it goes:** section 0c (the base to the settlement's treasury, the value part to the victim).
  - **What it can't do:** pay for an open killing. That stays open, so the hero stays `wanted`, `hostile` and
    `active`. With a killing open, "pay" is offered alongside going quietly, and the cells come either way.
- **Go quietly:** the cells (section 10). Always offered. Where the offences always go before a court
  (`stealth-and-intrigue.md`, section 13), the choice says it is to a hearing.
- **Talk them down:** `persuade` or `deceive` against the band's first member. Offered when every open offence is of
  severity 2 or less. Success: a warning, and the fines halved, paid now or the cells. Failure: the fight rule's
  check, as today.
- **Bribe a guard:** offered when the row is `corrupt` or a guard on duty has greed ≥ 4.
  - **Which guard:** the one with the highest greed, ties to the lower id.
  - **The offence:** the most recently identified open one of severity 2 or less.
  - **The price:** half what is outstanding on it, paid to the guard's account (section 0c).
  - **The roll:** `law:bribe:<turn>:<npc>`, d20 + 2 × (greed − candour), +4 on a corrupt row, against 11.
  - **Taken:** `BribeTaken`, and that offence becomes `dropped`. Others keep the arrest going.
  - **Refused:** a `bribery` offence, identified at once, −10 regard, and the arrest goes on.
- **Break away:** the fight rule's break-away; on success, `resisting`.
- **Fight:** `resisting` (one charge for the fight).

**A `hostile` watch** opens a fight it started (`started_by_them`) on the hero's turn, with no terms. The hero can yield
(go quietly) at any point. **Losing to the watch** is never the usual defeat: the hero wakes in the cells, never dead,
in hardcore too (Q-252). **Protected people** stay out of the band, as today.

## 10. The cells

- **Where:** the arresting row's `jail_id`, or by escort (section 3). The hero is moved there (`LocationChanged`).
  Companions wait where they were.
- **How long:** 1 hour per meal of the fine due after restitution (`settle_property` runs first, section 4), plus an
  escort's hours, at least 8 hours and at most 7 days. An open killing makes it 14 days. One stay serves every open
  offence (Q-254). A ring worth 50 meals returned at the door turns a 105-meal fine into 5, and 105 hours into 8.
- **The hero's things:**
  - stolen things go back to their owners, by that same function;
  - everything else is kept in the evidence chest (`law.held`), returned on release;
  - quest items are kept too, and their quests run on.
- **Served a day at a time.** The cells card offers "wait out the day", "serve the rest" and "try to escape". Each
  waits as resting does (`rules/rest.py`, `waiting.py`): needs met at the floor with plain food and water (after
  a wait of 8 hours or more no need is above 40, `cells.KEPT_AT`), beats at
  most `DAYS_AT_ONCE` days of story, deadlines running. "Serve the rest" runs the whole remainder at once.
- **Release:** `Released {law_id, served: true}` settles every open offence (`served`), a killing included, and gives
  the things back.
- **Escape:** at most one try a day, `pick_lock` (very hard, 19) or `sneak` past the turnkey. Success is an `escape`
  offence, identified at once, and the things stay in the evidence chest. Failure adds a day. An escape writes no
  `Released`.

## 11. Bounties on the hero

- **A fine is the hero's debt to the law. A bounty is the law's reward to whoever brings the hero in.**
- **Posted** (`BountyPosted`) by the law's tick step, while the law has no open record, the first time any of these
  holds for its open identified offences **that no earlier bounty covered** (their case's `bounty` is none):
  - one is a killing;
  - what is outstanding on them reaches 40 meals;
  - a second one has been open 7 days since it was identified;
  - a second `smuggling` offence was identified (Q-232, as built: posted at once).
- **Bounty cycles.** Posting writes the new `bounty_id` on the case of every open identified offence of the law,
  covered or not (`BountyPosted.incident_ids`). An offence a closed bounty covered never triggers another:
  - **no duplicate reward:** after hunters are paid and the cells take the hero, the killing that triggered the
    bounty stays open until served, but it is covered, so the tick posts nothing for it;
  - **a new cycle:** a new identified offence is uncovered and counts toward the conditions afresh. **An escape**
    renews the pursuit outright: an `escape` identified while any covered offence is still open posts a new record at
    once, sized as if posting for all the open offences (100 meals with a killing open).
- **One open record per law** (`law.bounties[law_id] = {bounty_id, amount, from, posted_day, incident_ids, status}`,
  `from` being the account the reserve came from, or `mint:bounty`, and `status` one of `open`, `paid` or
  `withdrawn`). A closed record is replaced by the next one posted; the cases keep which bounty covered them:
  - **the amount is fixed when posted:** twice the fine due, at least 20 meals. For smuggling's, the goods' worth (as
    built). For a killing, 100 meals;
  - **raised at most once:** a killing identified later withdraws the smaller record and posts one of 100 meals;
  - **reserved:** posting moves the amount into the record's reserve (`bounty:<id>`). It comes from the treasury of
    the settlement where the triggering offence was identified, by `bounty_payer`'s rule (section 0c, with what a
    broke council does). With no economy, the record is the reservation, and the reward is minted when paid;
  - **closed at the first detention, paid at most once.** When the cells take the hero, the open record closes in
    that same turn:
    - **hunters brought them in** (a surrender to hunters, or a lost fight with them): paid, from the reserve to
      `sink:bounty_hunters` (`BountyPaid`);
    - **the watch took them, or they gave themselves up at a post:** nobody is owed. The reserve goes back to `from`
      (`BountyWithdrawn`, how `detained`).

    However many hunters' meetings or watch stops led there, one detention closes one record, once. No band is
    spawned against a closed record;
  - **only for a law with a watch:** a customs-only law (section 0b) posts none;
  - **withdrawn** when `warrant` returns to `clear` (`BountyWithdrawn`, how `cleared`). The reserve goes back to
    `from`.
- **Hunters** are a new encounter kind, `bounty_hunters` (encounters.md), met through `met_on_the_road` on the law's
  roads and the next regions, weighted by the amount. They are `band_size` strong at `band_rank`, one rank higher from
  60 meals. Their choices:
  - **surrender:** the nearest cells of the law, and the record pays them;
  - **talk them down:** for that meeting;
  - **bribe:** when one has greed ≥ 4. Half the amount, to `sink:bribes`; they drop the hunt for 14 days
    (`law.hunters_off`), and the record stands;
  - **break away** or **fight:** `resisting`.

  Losing to them is the cells.
- **It ends** when the law's `warrant` is `clear`: fines paid at any post (a `law` turn) with no killing open, the
  time served, or a **pardon**. A pardon is a quest the law's group offers at `neutral` standing or better, written by
  the game master from the record (director quests' path, checked by code) or authored. It settles every open offence
  (`pardoned`).

## 12. A theft nobody saw, and a killing nobody saw

- **Found:**
  - a short count, an empty strongbox or a missing floor thing at the owner's next routine step at the place;
  - a forced lock when its owner next comes;
  - a finished person when someone's routine next brings them there.

  Each is `IncidentKnown`, discovered and anonymous.
- **Talked about:** a rumour with no name, travelling as rumours do.
- **Named later, or never** (section 4). An unseen killing makes no warrant and no bounty until something names the
  hero. Companions who were there judge it.

## 13. Companions, real people and the story

- **Deeds.** `party_deeds` owns every one. Each is read from one change:

  | Deed | Read from | Favours | Opposes |
  |------|-----------|---------|---------|
  | theft or pickpocketing | `ActCommitted` `theft`, `pickpocket` | gain, daring | law, honesty |
  | theft from someone poor | the same, the victim's settlement class `poor` | | mercy |
  | trespass or a break-in | `ActCommitted` `trespass`, `break_in` | freedom, daring | law |
  | going quietly | `Jailed` with `went_quietly` | law | freedom |
  | serving the time | `Released` with `served` | law, caution | |
  | a bribe paid | `HushSettled`, `BribeTaken`, `HuntersBribed` | gain | law, honesty |
  | a bribe refused | `ActCommitted` `bribery` | | honesty |
  | giving a stolen thing back | `ItemsReturned` by the hero's own act | honesty, mercy | gain |
  | an escape | `ActCommitted` `escape` | freedom, daring | law, caution |
  | a wanted person taken in alive | `PersonDelivered` | law, mercy | |

  Finishing anyone, wanted or not, is party.md's finishing deed alone. Things returned by a settlement aren't the
  hero's own giving. Only the companions listed on the act judge it.
- **Real people:** victims reuse `reaction_of`'s temperament bands. The line writer is told each person's memories.
- **The game master** may propose a wanted person or a pardon quest. Code checks the person, the law and the reward
  bounds. It never decides a verdict, a fine, who saw what or what the law knows.

## 14. Bounties for the hero, and stolen goods

### Wanted people

- **Who:** a person with `wanted_by: {law_id, reward_meals, alive_only}`, authored or proposed by the game master.
  The board at the law's posts lists them.
- **The quest:** find them, beat them (they yield), then finish them (pays only when `alive_only` is false) or **take
  them in**.
- **Taking them in** is a new step kind, `deliver_person`: the yielded person follows the hero
  (`law.escort {npc_id, law_id}`, read by `routines.whereabouts` alongside companions) to a post of the law, where
  they go to its cells (`PersonDelivered`).
- **The reward** comes from the treasury of the post's settlement, by `livelihood.bounty_payer`'s rule (section 0c). With no
  economy, it is minted.
- **Finishing someone** where `alive_only` holds is a `killing`.

### Stolen goods

- **Marked** as section 6 says: `stolen_from` (place), `stolen_owner`, `act_id`, and an id of its own.
- **Recognized** (`OffenceIdentified`, `recognized`):
  - by the owner when offered it, or when they see it worn or held at their place;
  - by an honest seller in the law's lands when offered it, once the incident is known there and word has arrived
    (section 8). `crime.theft_known` reads this for things with an `act_id`; things without one keep the built rule.

  A seller who recognizes it reports it and refuses it.
- **Fences** buy it at 40% (built), anywhere, and report nothing. Sold, it is gone.
- **Giving it back:** section 4.

## 15. Settings

- **Law** (built: lax, normal, strict). This plan adds two scales. Notice chances are multiplied by 0.5, 1 or 1.5
  (capped at 100%). Fines are multiplied by 0.5, 1 or 1.5. The row's strictness scales by the same steps. Hardcore
  only makes things harder.
- **Bounty hunters:** a weight on the encounter kind's settings row.

## 16. What is stored, mechanics and changes

- **The `law` section** (names in `foundation/state/sections.py` and `access.py`, AL020):

  | Part | What it holds | Phase |
  |------|---------------|-------|
  | `acts` | what the hero did, with stored decisions | 1 |
  | `cases[law_id]` | the law's cases until compaction | 1 |
  | `history[law_id]` | summaries and counts | 1 |
  | `standing_lost[group]` | what the crimes took | 1 |
  | `pockets {npc_id: day}` | pockets tried | 1 |
  | `hushed` | keep-quiet asks | 1 |
  | `alerts` | open alerts | 2 |
  | `pending_arrests {place_id: ...}` | the arrests the next turn at each place opens, coalesced per place | 2 |
  | `stops {place_id: day}` | where a wanted hero was stopped | 2 |
  | `held` | the evidence chest | 2 |
  | `jail {law_id, row, until}` | the hero's stay | 2 |
  | `visit`, `warned {place_id: day}` | trespass | 3 |
  | `locks {target_id: until}` | opened locks | 3 |
  | `strongbox_hauls` | `{place_id: {week, items}}` (the coin is in the book's `strongboxes` part) | 3 |
  | `bounties[law_id]` | the bounty record | 4 |
  | `hunters_off {law_id: until}` | after a hunters' bribe | 4 |
  | `escort` | a wanted person being taken in | 4 |
- **Document versions: one per phase that changes the shape** (as world-economy.md does), each with its upgrade:
  - **phase 1:** adds `law`; moves the economy's `LAW` records in (section 0b); adds the bundles' watch rows, groups
    and cells to running campaigns of the bundles (Q-265); derives `RoutineStep.state`;
  - **phase 2:** adds its parts;
  - **phase 3:** adds its parts, and places' `access`, `owner_id`, `hours` and `holds_prisoners`, derived;
  - **phase 4:** adds its parts.

  Each upgrade is deterministic and idempotent, and adds no offence: past attacks aren't crimes (Q-260).
- **Ids** (from the turn's revision, AL013):
  - `act_id` is `act:<revision>:<n>`, with n the act's index in the turn;
  - `incident_id` is `inc:<act_id>` for a report, or `inc:<law>:<place>:<day>:<n>` for a discovery;
  - `bounty_id` is `bounty:<law>:<posted_day>:<n>`, with n counting the law's postings that day (a raise re-posts on
    the same day);
  - `alert_id` is `alert:<revision>:<n>`.
- **Change types** (`CHANGE_WRITES`, with the sections each writes):

  | Change | Writes |
  |--------|--------|
  | `ActCommitted {act_id, law_id, kind, place_id, victim_id, taken, value, present, companions, decisions, band, outcome, day, minute}` | law |
  | `ActNoticed {act_id, npc_id, decision}` | law |
  | `ReportMade {act_id, npc_id}` | law |
  | `IncidentKnown {incident_id, law_id, act_id, how, day}` | law |
  | `OffenceIdentified {law_id, incident_id, how, fine, day}` | law |
  | `OffenceSettled {law_id, incident_ids, how}` | law |
  | `FineRemitted {law_id, incident_id, coins, item_ids}` (restitution's value part) | law |
  | `BribeTaken {law_id, incident_id, npc_id, coins}` | law |
  | `CasesCompacted {law_id, act_ids, incident_ids, summaries}` | law |
  | `WatchAlerted`, `WatchArrived`, `ArrestOpened`, `AlertClosed` | law |
  | `VisitChanged` | law |
  | `Jailed {law_id, until, went_quietly, escorted_to}` | law, player (location) |
  | `Released {law_id, served}` | law |
  | `ItemsHeld` | law, inventory |
  | `ItemsReturned {owner_id, item_ids, to, by}` | inventory, world items, law, economy (by destination) |
  | `BountyPosted {law_id, bounty_id, amount, from, incident_ids}`, `BountyPaid`, `BountyWithdrawn {law_id, bounty_id, how}` (`cleared`, `detained` or `raised`) | law, economy (the reserve) |
  | `PersonDelivered {npc_id, law_id}` | law, npcs |
  | `LockOpened` | law |
  | `PocketTried` | law |
  | `HushAsked`, `HushSettled` | law |
  | `HuntersBribed` | law |
  | `StandingRecovered {group_id, delta}` | standing, law |

  Added by [stealth-and-intrigue.md](stealth-and-intrigue.md) (section 16): a case's `status` can be `acquitted`, and an offence's
  kind `impersonation`, `perjury` or `jailbreak`; a decision to report can be put off once (`DecisionDelayed`, `put_off`) or set
  aside (`DecisionSetAside`); a court can raise a fine (`FineRaised`); the visit has the manner `guised` and keeps the `claim`; a
  charge against somebody else (`law.others`) has its `hearing`, who `spoke`, what was `found` and whether the hero saw it.
  | `StrongboxRolled {place_id, week, items}` | law; its coin moves as a `MarketGoodsMoved` transfer row (the owner's account to `strongbox:<place>`) |

  The standing that `identify` charges is the existing `StandingChanged`. Coin moves are the existing `PurseChanged`
  or `MarketGoodsMoved` with the counterparties sections 9 and 11 name. Existing changes gain fields:
  - `ItemAdded`: `stolen_from`, `stolen_owner`, `act_id`;
  - `ItemPickedUp`: `new_item_id` and the marks;
  - `ItemDropped`: `owner`;
  - `StockTaken`: `stolen` and `returned`.

  `LawRecorded` is retired after phase 1.
- **Account parts:** `bounty_reserves` and `strongboxes` join `coin_book.ACCOUNT_PARTS` (section 0c).
- **Mechanics, by kind:**
  - `steal` (`PipelineMechanic`, intent family `steal`): a pocket, a stall, a strongbox, a floor thing;
  - `law` (`PipelineMechanic`, intent family `law`: "pay a fine, turn yourself in, ask the watch for work"): pay at a
    post, confess, the wanted board, and the cells card's choices;
  - the resolvers of `check`, `travel` and `fight` call the pure rules in `rules/crime/` for the acts they make;
  - `crime_consequences`: a consequence step, in `run.py`'s tuple just before `witnessed`, registered in
    `CONSEQUENCE_OWNERS`;
  - `law_tick`: a tick owner (`TICK_OWNERS`) for alerts, decisions due, discoveries, the visit's arrivals, bounties,
    strongboxes, recovery and the weekly compaction;
  - `law_turn` (economy) collects smuggling debts from the new record in phase 1, and keeps loans only from phase 2
    (section 0b).
- **Intent:**
  - a new entity kind, `strongbox`, in `SceneEntity` and the families' targets;
  - `steal` aims at a person, an offer, an item or a strongbox;
  - `take` on an owned thing becomes a `steal` after the card's question;
  - `travel` into a place the hero may not enter asks first, with a `sneak` slot;
  - `check` `pick_lock` aims at a place or a strongbox;
  - the intent gate's corpus gains lines for each.
- **The fight rule** gains actions and slots:
  - for a watch band: `go_quietly` and `bribe`;
  - for hunters: `surrender` and `bribe`;
  - the one-charge rule;
  - the watch's fine paid through the law, not as a toll.

  It doesn't change for any other band.

## 17. What the narrator and line writer are told

- **The narrator:**
  - the act, its band and its `outcome` (done or only tried);
  - who noticed, by name, and each one's decision;
  - guards on their way;
  - the fine, the arrest's choices, the time served.

  The ones who didn't notice are told only as "unseen". Claims that someone saw are checked against the act's
  noticers (Q-14).
- **The line writer, for a watch member:**
  - the legal status where word has reached them;
  - the identified offences there, in plain words;
  - the fine due;
  - whether they take bribes as a rule.

  It is never told acts, anonymous incidents beyond their rumour, or offences whose word hasn't arrived.
- **The line writer, for a victim or a witness:** their memory, the act's `outcome`, and their own decision. A
  failed try is spoken of as a try.

## 18. Owner questions (Q-248 to Q-266)

Earlier reviewers' views follow each recommendation.

| Q | Question | Claude's recommendation |
|---|----------|-------------------------|
| Q-248 | **Scope of v1.** | Theft (stall, floor, strongbox), pickpocketing (coin), trespass, break-ins, assault, killing (finishing, Q-182), threats (Q-137), bribery, resisting, escape; smuggling taken over from the economy. Not in v1: fraud, forgery, arson (since built: building-and-places.md, 4.2), crimes against the hero (Q-261). *Reviews: keep.* |
| Q-249 | **Who reports?** | By temperament and trust before the act, decided once and stored (section 7); discoveries anonymous. *Reviews: keep.* |
| Q-250 | **Jurisdiction.** | A watch law is a watch row's group (`faction:<group>`), one record for its towns, word travelling by route days; a row with no group makes no law. A faction with customs and no watch is a customs-only law: a record, standing and payment at its posts, nothing else. *Reviews: keep.* |
| Q-251 | **The arrest's choices.** | Pay (never a killing), go quietly, talk down (severity ≤ 2), bribe (one offence), break away, fight. *Reviews: keep.* |
| Q-252 | **Losing to the watch or hunters.** | Always the cells, never death, in hardcore too. *Reviews: approve.* |
| Q-253 | **Does a record lapse?** | History stays (as summaries); only open offences make a status; standing recovers what the crimes took. *Reviews: keep.* |
| Q-254 | **Time in the cells.** | 1 hour per meal of fine still due after stolen things are returned, 8 hours to 7 days, a killing 14 days, served a day at a time. *Reviews: keep as a starting value.* |
| Q-255 | **When a bounty is posted.** | An open killing; 40 meals due; a second offence open 7 days; a second smuggling offence (Q-232), each counting only offences no earlier bounty covered; an escape from covered offences starts a new one. Fixed, reserved, closed at the first detention, paid only to hunters who brought the hero in. *Reviews: keep; forwarded review 3 asked for the cycles.* |
| Q-256 | **Pickpocketing's haul.** | Coin only (people carry no inventory), one try a day, never worn things or knowledge. *Reviews: keep.* |
| Q-257 | **A `steal` check kind.** | Yes: dexterity, under the stealth skill. *Reviews: approve.* |
| Q-258 | **Stealing from protected people.** | Allowed with the usual consequences, but never from companions or hirelings. A quest's item only by its step's own path. *Reviews: approve.* |
| Q-259 | **The warning.** | Every card and dice offer says it is a crime and who could see. *Reviews: approve.* |
| Q-260 | **Running campaigns.** | A clean record; derived places; past attacks aren't crimes. *Reviews: approve.* |
| Q-261 | **Crimes against the hero.** | Later, with property. *Reviews: defer.* |
| Q-262 | **Bounties the hero takes.** | Wanted people, `deliver_person`, dead only when allowed, the treasury paying as far as its cash goes. *Reviews: approve.* |
| Q-263 | ~~A death in self-defence.~~ | **Withdrawn:** people always yield (combat.md, enemies.md Q-196), so nobody dies of a blow. Killing is finishing a yielded person only. *Agent review round 1.* |
| Q-264 | **The fine for an attempt that took nothing.** | The base fine only. *Reviews: agree.* |
| Q-265 | **Running campaigns of the bundles:** do they get the new watch rows and cells? | Yes, copied from the bundle at phase 1's upgrade. Without them, no bundled campaign has any law. *New: from agent review round 1.* |
| Q-266 | **The economy's built "bounty" for smuggling.** It is a debt the watch collects. Does it stay a debt? | Yes, as the owed part of the second catch's one `smuggling` offence, collected like any fine due (by `law_turn` in phase 1, the arrest's "pay" from phase 2, or a customs post where the faction keeps no watch). Standing is charged once. Where the faction keeps a watch, a real bounty record (a reward for hunters) is posted as well, as Q-232 says. This keeps what Q-232 decided and what the economy built, under one record. *New: from the economy built since the third draft; agent review round 2 made it one offence.* |

## 19. What this asks of other plans

- **world-economy.md:**
  - its `LAW` records move into this plan's `law` section, and `LawRecorded` is retired (section 0b);
  - `at_customs` writes through `identify`, as one offence with a paid and an owed part, and collects a customs-only
    law's fines due at its posts;
  - `law_turn` collects smuggling debts from the new record in phase 1, and keeps loans only from phase 2;
  - `theft_known` reads the law's knowledge for marked things;
  - the flows of section 0c, through settlement treasuries by `bounty_payer`'s rule;
  - `bounty_reserves` and `strongboxes` as part keys in `coin_book.ACCOUNT_PARTS`, and `bounty_payer`'s variant for a
    place.
- **real-people.md:**
  - `reaction_of`'s bands are reused;
  - `answer_threat` writes the act and offence, and no standing of its own;
  - the watch's fine for a threat becomes a fixed 10 meals instead of `toll_for` (section 5);
  - Q-137 calls become alerts from phase 2;
  - the `Watch` row gains `jail_id`, `strictness` and `corrupt`, and needs a group to make a law.
- **memory.md:** the events `stole`, `tried_to_steal`, `trespassed`, `broke_in`, `tried_to_break_in`, `arrested`,
  `jailed`, `returned` and `bribed`. The gift memory stands down for a return.
- **party.md:** the deeds rows, read from the changes named. Witnesses are `active_members` at the act. Waiting while
  in the cells. Finishing stays its deed.
- **gear-and-items.md:** stolen instances' ids and marks; `ItemPickedUp.new_item_id`; the floor's merge key with its
  owner.
- **encounters.md:** `bounty_hunters` through `met_on_the_road`.
- **combat.md:** the watch's and hunters' actions; one charge per fight.
- **checks.md, dice.md, ability-trees.md:** the `steal` kind.
- **population.md and routines:** `RoutineStep.state`; homes from `asleep` steps.
- **maps.md:** marks for shut and private places; cells as an interior part.
- **World Forge and bundles:** watch rows with groups and cells, places' access, wanted people.

## 20. Gates

- **Unit tests** for each pure rule:
  - **the law and what it knows:**
    - jurisdiction, a row with no group, two laws apart, word travel (with and without a route);
    - the three layers;
    - each decision row of section 7 in order, stored and carried out later without re-deciding; a trusting,
      candid friend keeps quiet; a greedy, candid onlooker asks for money; a careful, trusting victim asks for it
      back;
    - `legal_status`'s four properties, each and together, with a `clear` hero never attacked;
  - **coin:**
    - paying with a killing open;
    - a threat charged once (−10, 10 meals);
    - standing's clamp recorded and recovery bounded;
  - **arrests:**
    - arrests and attacks only in resolution, never from a tick;
    - a rest cut short by an arrival;
    - a world-tick turn placing guards, then the next turn's arrest or `AlertClosed`;
    - the bribe's guard, offence and roll;
    - a law with no jail refused;
    - an escort's hours;
    - the cells a day at a time;
  - **things:**
    - stolen ids never merging with the hero's own or another act's;
    - a floor's hero-owned row;
    - each restitution destination;
    - no copies;
  - **bounties:** exactly 40 meals and not 39; the 7th day and not the 6th; a second smuggling; fixed, reserved,
    paid once, raised once, withdrawn;
  - **compaction:** kept while a decision, discovery or marked instance remains; dropped after; 50 summaries then
    counts; pruning; bounded size over a simulated long campaign;
  - **the economy's records** moved at the upgrade, deterministically;
  - **seventh-draft rules:**
    - the action check rolls with nobody present (a lock, a sneak's band kept), and no notice rolls are made;
    - `settle_property`'s order: returned, remitted, `fine_due` worked out again, then pay or the cells; one
      function for paying, detention and the sentence; a value never both returned and paid;
    - a victim's `ask_back` met while a guard's arrest or another witness's report stands: the offence stays;
    - bounty cycles: no repost for covered offences; an escape posts a new record; one detention closes one record,
      paid only to hunters;
    - a fine's `assessed`, `remitted` and `paid`, and the cap on smuggling's combined `assessed`;
    - pending arrests coalescing per place, never overwritten;
    - an off-duty guard's arrest; a guard of a row with no group deciding as anyone else;
    - a row with no group answering a threat exactly as today.
- **Registries:** `MECHANIC_OWNERS`, `CONSEQUENCE_OWNERS`, `TICK_OWNERS` and `CHANGE_WRITES`; architecture lint and
  metrics at 0 (AL013, AL018 to AL021).
- **Upgrades:** each phase's upgrade is idempotent, adds no offence, and keeps JSONB key order.
- **The playthrough suite** (section 21) and the **published-world golden**, with each phase's diff explained:
  phase 1 adds watch rows and makes a town attack an `assault`.
- **The economy simulation** stays exactly conserved with fines, bribes, compensation, strongboxes and bounty reserves.
- **Model gates:** the intent gate gains `steal` and `law`, and the lines that must not read as theft. The narration
  claims gate gains "who saw" claims.

## 21. Scenarios (scripted model, RQ-0.3 suite)

1. **A clean lift.** Dusk, an empty lane, a strong `steal` on Tomas. Unnoticed. The coin is the hero's, the try is
   recorded for the day, and there is no incident.
2. **Seen at the stall.** Noon, with a guard there, a failed `steal` at Elara's stall: nothing taken, everyone notices,
   and the guard arrests in the same resolution. The base fine is paid: standing −10, and Elara remembers.
3. **The hot-tempered victim.** The seller goes for the hero, and defending is no offence.
4. **The friend who looks away; the greedy onlooker.** One keeps quiet. One asks for hush money: paid, quiet; unpaid,
   a report at the end of the day.
5. **The shut shop.** At night the hero picks the smith's lock, robs the strongbox and leaves. In the morning, an
   anonymous incident and a rumour with no name. Three days later an honest seller recognizes the hammer, and the
   theft is identified.
6. **Word travels.** Identified in town A on day 4; town B, two days away, stops the hero on day 6, not day 5.
7. **The cells.** A 30-meal fine served a day at a time. Needs at the floor, a deadline passes, gear returned, the
   ring back with its owner.
8. **Escape and hunters.** An escape, two open offences, a bounty on the 7th day, hunters met on the road, surrender.
9. **Hostile.** After an identified killing, the watch attacks on the hero's turn. They yield, and wake in the cells,
   in hardcore too.
10. **Trespass, staying.** A hidden visit to Orik's home. Orik arrives, notices at the band's chance, and asks the hero
    to leave. They stay a turn, and he reports it.
11. **Trespass, gone in time.** The hero leaves before Orik comes: no offence. Companions still judge the act.
12. **No law.** A theft at a wayside camp: reactions and memories, no record.
13. **A bounty taken.** A wanted bandit yields and is taken in (`deliver_person`). The treasury pays.
14. **A companion's view.** Dace and Ines at a pocket picked: bonds move by the table. A waiting member doesn't judge.
15. **Alone with the victim.** A pocket on Tomas alone still rolls.
16. **A failed theft, nobody else there.** Elara notices and calls the watch.
17. **A call with no guard near.** Identified at the call; the hero leaves before the guards arrive. `AlertClosed`, no
    arrest, `wanted`.
18. **A call answered.** The hero waits; the wait is cut short at the arrival; the arrest opens.
19. **An unseen killing.** A yielded person finished with only companions there. Found next morning: anonymous, no
    warrant.
20. **A bribe after a report.** Corrupt row, two open thefts: the newer one `dropped`, kept; the arrest goes on for the
    other.
21. **A refused bribe.** `bribery`, −10 regard.
22. **Two laws.** Records, statuses and bounties apart.
23. **Several offences.** Their fines summed; one stay settles all.
24. **Giving it back,** before and after identification; to the right destination.
25. **A second try** on the same pocket that day is refused.
26. **A town fight.** A hot-tempered person attacks and is beaten. They yield: no offence. The witnesses remember it.
27. **Coin doesn't clear a killing.** Fines paid, killing open, still `hostile` and `active`, until served.
28. **All three at once.** `wanted`, `hostile` and `active`. The watch in town, hunters on the road.
29. **A threat charged once.** −10 and 10 meals; paid in the fight through the law.
30. **Named at the call.** Identified at 12:00, guards at 12:20.
31. **A town with no cells.** Escorted 6 hours; the 6 hours count.
32. **A sleeping victim.** −4, and a deft hand doesn't wake them.
33. **A trusted friend, a failed try.** `let_go`: −10, a memory, no report.
34. **Sold before the arrest.** The ring is gone; its value is compensation in the fine; no copy.
35. **One reward.** Paid once; a second band isn't spawned against a closed record.
36. **A long campaign's record.** 200 days of petty theft: the law state stays bounded.
37. **Away from the keyboard.** A call made, then the player is away: a world tick places the guards, and opens no
    fight. On the player's next turn, the arrest opens if the guards are still there, else the alert closes.
38. **Stacks kept apart.** The hero owns three iron ingots and steals two. Five ingots in two stacks; dropping and
    picking up the stolen two keeps them apart.
39. **The economy's record moved.** A campaign with a smuggling bounty before phase 1: after the upgrade, an open
    `smuggling` offence of that amount, and the watch's "pay" collects it, coin then goods.
40. **A clear hero with hostile standing.** Nothing open, standing hostile: the watch doesn't attack.
41. **A bundle town's bounty.** In the starter town (no customs, so no faction treasury), an identified killing posts
    a bounty reserved from the town's settlement treasury, by `bounty_payer`'s rule. The economy stays conserved.
42. **A broke council.** A taxing town's treasury holds less than 20 meals and no neighbour can pay: the bounty waits,
    and posts on the first day the treasury can reserve it.
43. **Smuggling under a faction with no watch.** Caught twice at its posts: one offence each, standing charged once
    each, the second's owed part collected at the next crossing. No bounty, no arrest.
44. **Phase 1 still collects.** A migrated smuggling debt is collected by `law_turn` where that law's watch stands,
    and settles the offence.
45. **Paying at a watchtower.** No market: the purse covers the fines, so "pay" is offered, coin only. With too little
    coin, only the other ways are offered. Stolen goods carried are returned, never sold.
46. **An empty shop's lock.** Night, nobody inside: `pick_lock` still rolls. On a failure the lock holds and the
    try is a `break_in` act that nobody saw. A sneak in afterwards keeps its band, and the smith arriving at dawn
    notices at that band's chance.
47. **Forgiven by the victim, not by the watch.** Tomas (trusting) and Sergeant Holt both see the ring taken. Tomas
    asks for it back, Holt arrests. The ring goes back to Tomas: the theft stays on the record with its value
    remitted, and 5 meals are owed.
48. **Returned at the door.** Arrested holding a ring worth 50 meals (fine 105). `settle_property` returns it first:
    the card offers "pay" at 5 meals, and going quietly means 8 hours, not 105.
49. **Paid, then escaped.** Hunters bring in a hero with an open killing and are paid. In the cells the tick posts
    nothing for the covered killing. The hero escapes: a new record of 100 meals posts at once. Retaken by the watch,
    it closes with no payment, the reserve back to its treasury.
50. **A failed theft remembered.** Elara saw a failed try: she remembers "tried to steal a ring", her line says so,
    and the narrator's claim of a stolen ring is refused. The offence and Dace's judgement are the same as for a theft.

## 22. Build order

1. **Acts and witnesses.**
   - the `law` section and its version, with the economy's record moved in;
   - jurisdiction, the three layers, `legal_status`;
   - the offence list, one charge per fight, the owners;
   - `steal` on stalls and pockets, with the check kind, the marks and ids;
   - notices and stored decisions;
   - memories, regard and standing with recovery;
   - `assault`, `threat` and `smuggling` through `identify`; customs-only laws paid at their posts;
   - the coin flows of section 0c and the new account parts, in the economy simulation;
   - arrests where a guard is present (pay, talk, break away, fight);
   - `law_turn` collecting smuggling debts from the new record where the hero stands;
   - bundles' watch rows, groups and cells, and the running bundles' upgrade;
   - companions' deeds;
   - compaction.
2. **The law's reach.** Alerts, arrivals and the pending arrest, arrests on the hero's turn, word travelling, stops,
   going quietly, the cells and escorts, bribes, `hostile`, paying at a post; `law_turn` cut to loans.
3. **Places.** Sleep states, access, owners, hours, locks, keys, trespass visits through `travel`, break-ins,
   strongboxes, floors, discoveries, map marks.
4. **Bounties.** The record, the reserve, hunters, pardons, wanted people, `deliver_person`.
5. **Stolen goods.** Recognition by owners and sellers, `theft_known` reading the law, restitution destinations.

Each phase runs focused tests, ruff and lint as it goes, then the RPG suites, the playthrough suite, the economy
simulation and the golden at its end. The model gates run for phases 1 and 3, which change intent.

## 23. Out of scope

- Crimes by others against the hero; the world's own criminals acting (Q-261).
- Disguises, trials and courts: built since by [stealth-and-intrigue.md](stealth-and-intrigue.md).
- Evidence beyond witnesses, recognized goods and confession.
- Companions as accomplices.
- Visiting the cells and breaking others out: the same note, sections 14 and 15.
- Black-market holders that sell contraband, and crime rings with treasuries (the economy's open items).
- Rescue: the same note, section 15.

## 24. The test of success

The hero can lift a purse in a crowd and get away with it, or not, and the player understands why from who was
standing there. The seller remembers, the companion judges, and the watch knows their face in the next town two days
later. A robbery nobody saw is talked about without a name. The law answers in ways the player can choose between,
and never with a dead end.

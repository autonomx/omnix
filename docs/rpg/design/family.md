# Family: kin, marriage, a home, children and heirs

Status: **seventh draft, 2026-12-17; forwarded reviews 1 to 3 taken; agent review against the code SATISFIED in its
third round; brought up to date with `main` after the politics merge. Being built on branch `rpg-family`
(2026-12-17) on section 15's recommended answers, which the owner accepted the same day: see "Build status" below.**
**Changed on 2026-12-31, eighth draft, not built and not reviewed:** children born in play come of age. The owner
decided it against the recommendation (Q-1260 of [activities.md](activities.md): "lets have them grow up"). The rule is
in section 8, *Coming of age*; Q-1263 (section 15) is open.
The owner asked for it on 2026-12-11: "lets plan out family and marriage for rpg". It is the note the party plan
promised (Q-174: "a somewhat deep romance system, and later a family system"; Q-181: family "deferred to its own
design, built on committed relationships, not bundled into romance"), and it answers what the politics plan left
waiting on it: `kin` eligibility, `heir` succession and the `marriage` move (politics.md, sections 6 and 8, Q-360).

It covers:

- **the world's families:** who is whose kin, readable by rules, and how old people are;
- **what kin do:** word passing between relatives, news of what happened to their own, grief, feuds, people
  shielding their own, estates;
- **marriage:** the hero's partner and wedding, matches arranged by houses, and how a marriage ends;
- **a home:** where the hero's household lives, and what happens when it is lost;
- **children:** how a child comes into the hero's life, growing up, care, and time together;
- **heirs:** what politics and the economy read from a family.

**The heart of it is relatives, not children.** A player can have a family that matters without marrying (parents,
siblings, the kin of the people they meet), and a campaign that matters without children. The system supports each
as well as the other. What makes it worth building is that the world's people gain a social history through their
relatives, from one graph, without the model inventing any of it.

Every number is a first value for the playthrough suite to tune, not an owner decision.

**Review history:**

- **First draft (2026-12-11):** kin ties, age bands, kin learning, feuds, weddings, matches, a home, children,
  heirs; Q-377 to Q-397.
- **Forwarded review round 1 (2026-12-11): "strong foundation; proceed to a second draft rather than redesigning".**
  Its claims were checked against `main`, and all held:
  - nothing makes a family tie for a `committed` couple, and romance's `ask` (`romance.py:176-221`) checks no
    other partner, so the hero can take vows with two people today;
  - `customs` is already a word on main, as a law kind of the economy (`world_play_sections.py:99`);
  - population's `household` is a label for people who live together, lodgers included (`population_authoring.py:39`);
  - a person dies by two reducer branches today, `CompanionDied` and `PersonFinished` (`reducer.py:1245-1250,
    1317-1321`);
  - changes that act on a person (`CombatStarted`'s participants, `CombatantHpChanged`, `PersonFinished`,
    `PersonDelivered`, `ThreatAnswered`) are refused nowhere for a child (agent round 1 corrected the list: real fights are `CombatAdvanced`, section 0).

  The second draft took every finding: romance's stages mapped to ties (Q-398); one living partner as a graph
  invariant (Q-381); a partner's family apart from in-laws; news on a due day fixed at the event (Q-389); one care
  state machine (Q-388); development stages; shields resolved from kin; the hero's relatives as one family; estates
  to kin elsewhere before the treasury (Q-401); a term surviving relationship changes (Q-400); parentage by kind and
  lineage rules (Q-399); a regency for the campaign as a product decision (Q-402); `residents` and `family_customs`
  as their own names; `DEATH_CHANGES`; child safety refused by the reducer (Q-387); Family Off defined (Q-395); the
  questions ranked by the step they're needed before.
- **Forwarded review round 2 (2026-12-11): "substantial improvement; proceed with a targeted third draft, not a
  redesign; don't implement until the critical relationship, parentage, adoption-age and death-processing issues
  are resolved".** Its claims about the second draft hold, and two about the code were checked on `main`:
  - "regard" is the hero's relation row's `trust`, −100 to 100, moved only by `RegardChanged` (`reducer.py:854-866`);
    there is no second dimension to convert between;
  - a house four weeks unpaid is seized by a `HoldingChanged` to `seized`, and a lapsed rent ends (`property.py:31,
    331-348, 672, 696`); the second draft assumed the home was never lost.

  Every finding is taken in this third draft:

| Finding | Where it is answered |
|---|---|
| **Critical:** a marriage without a romance can't end | family owns ending a marriage: the hero's act, the spouse's request, a mutual end, separation where customs forbid an end, death; romance notifies family and never ends a marriage itself (section 6); Q-404 |
| **Critical:** a match requires romance `open` | marriage consent reads `marriage`, partners, values and the house; romance openness governs courtship only (section 6); Q-382 revised |
| **Critical:** what `separated` allows | a state table: current partner or not, a new couple by custom, no new marriage, ended only by death (section 3); Q-405 |
| **Critical:** adoption resets age | an adopted or fostered child keeps their age; their `born` day is set back to match it, so they grow on from where they were (section 4); Q-403 |
| **Critical:** fostering is both a parent and a guardian | fostering is `guardian` only; `parent.by` is `birth`, `adoption`, `step`, `raising` (section 3); Q-399 revised |
| **Critical:** death ends ties before news is drawn | news drawn from the graph as it stood before the death, in the same step, before any tie ends; the history keeps the ties of that moment (section 5) |
| **High:** partner uniqueness for every writer | one reducer check every partner-writing branch calls, a gate that tries a second partner through each (section 3) |
| **High:** legacy saves committed to two people | a grandfathered conflict: one tied, the other flagged on both cards until the player resolves it; no numbers moved (section 3); Q-407 |
| **High:** step-parents after a separation | the tie stays for history and naming; responsibility follows care, and a stepchild stays with their own parent unless that parent agrees (section 6); Q-406 |
| **High:** the home seized, several carers | a lost home moves its residents by rule and starts a grace only where no carer remains; care counts a set of carers (sections 7, 8); Q-397, Q-388 revised |
| **High:** estates reach in-laws through `kin_of` | an inheritance reading of its own over blood, adoption and the wed partner, never in-laws, customs naming the rest (section 5); Q-401 revised |
| **Normal:** stable relationship ids; historical kin | every tie has a stable id, campaign changes reference it; `kin_of` (living, current) apart from `kin_history_of` (section 3) |
| **Normal:** creation's family from free text | structured choices in the wizard, validated by code; the background is words only; a spouse chosen is a real `wed` tie (section 9); Q-393 revised |
| **Refinements:** news to someone who moved or died; word passing's arithmetic; a paid carer charged twice; failed scenes; closeness's start | sections 5, 7, 8 |

- **Forwarded review round 3 (2026-12-11): "architecture is stable; a targeted final design pass, then an agent
  review against the code before implementation".** It found every critical finding of round 2 resolved. Its claims
  about the third draft hold, and one about the politics plan was checked: politics keeps one value per relation,
  and "`ally` comes from a decision both polities pass, or a `marriage`" (politics.md, section 15) with no record of
  which. Its build step 7 has since been committed in the politics lane (`75ffd53e71`, branch `rpg-politics`):
  `rules/politics/relations.py` keeps one state per pair (`a|b`: `ally`, `rival`, `embargo`, `war`; `peace` keeps
  no row), with no causes. Taken in this fourth draft:

| Finding | Where it is answered |
|---|---|
| **Must fix:** `kin_history_of` "decides nothing", yet lineage reads it | three readers: `kin_of` (current), `kin_history_of` (words only), `lineage_of` (the one rule-bearing reading of descent, which politics consumes) (sections 3, 10) |
| **Must fix:** three obligations, one arrears counter | property upkeep (property's), household expenses and a carer's wage, each its own account and arrears; only a carer's own unpaid wage makes them quit (sections 7, 8); Q-388 revised |
| **Must fix before step 4:** an exact age can't survive a stage's midpoint | a known birth date wherever the world gives an age, kept through adoption, the age in years shown; an approximate age, never named in years or birthdays, only where none is known; anyone with a birth date ages on the world's calendar (section 4); Q-378, Q-403 revised |
| **Must fix before step 6:** ending a match can end an alliance it didn't make | politics' relations keep their causes; a match's end removes its cause and the relation is recomputed from the rest (section 6); a request to the politics plan and its built relations, Q-431 |
| **Refinement:** ids from positions; made ids that could collide | authored ties carry explicit ids; population's are made from the pair and kind; made ties from the turn's revision and the change's place in it (section 3) |
| **Refinement:** a scene inventing a first word | milestones committed by code from a closed list; a scene narrates only committed ones and is otherwise conversation (section 8) |
| **Refinement:** the hero as a carer; carers after a move; estates beyond parents; separation vs divorce shown | sections 5, 7, 8, 12; Q-401 revised |

- **Agent review round 1 against the code (2026-12-11): NOT SATISFIED, 25 findings.** A read-only agent checked the
  fourth draft against `main` and the politics lane (`75ffd53e71`, step 8 staged). The cited line ranges held. The
  findings were checked against the code. They held, and every one is taken in the fifth draft:

| Finding | Where it is answered |
|---|---|
| **Blocking:** real fights are `CombatAdvanced(combat_state)`; `CombatStarted` and `CombatantHpChanged` come only from narration's diff extractor (`extract.py:95-115`), and people are nested (`combat_state`, `WhereaboutsChanged.people`, politics' `WarMoved.captives`) | `HARMS` names `CombatAdvanced` and `WarMoved`; the classification test walks each `_examples` change whole for people's ids, never field names (section 4) |
| **Blocking:** the reducer can't import `rules` (AL017, `layers.toml:51`) | one foundation module, `foundation/state/kinship.py`, owns the tie graph, partner states, bands and shields; rules' readers build on it; the reducer calls only it (section 3) |
| made ids `kin:<revision>:<n>` collide across mechanic, tick and consequence, and the upgrade has no revision | ids from the cause (`kin:committed:<npc>:<day>`, `kin:born:<child>:<parent>`, …) (section 3) |
| a re-`committed` spouse or a match spouse reaching `committed` would fail the turn | `committed` with any partner tie to the same person makes no tie; romance's ask allows it; a row for a `separated` spouse's romance ending (section 3) |
| `plan_action` has no campaign | the refusal lives in resolution, which has the session (section 4) |
| `direction.protected()` exists and is read by crime, threats, the arc clock and the game master | the claim corrected; `protected()` gains minors, so every reader excludes them at once (sections 0, 4) |
| politics reads `people[…]["kin"]` as a flat list (`succession.py:70-72`) | the lane merging second rewrites that branch to read the family reader, with a test; one key, family's shape (section 3) |
| the politics bridge assumes what politics hasn't built | an explicit request list to the politics plan; family step 6 waits on politics step 8 (section 10); Q-402, Q-431 revised |
| `CHANGE_WRITES` maps types to sections, so it can't list partner writers | explicit `PARTNER_WRITES` and `DEATH_CHANGES`, each checked by reducing every `_examples` entry (sections 3, 5, 16) |
| a first meeting can't be seen (`_knowledge` runs after the consequences), and relation rows come from more than meetings | word passing triggered by presence or talk in the turn's changes, once per person, kept in `family.word_passed` (section 5) |
| feuds don't act "through rules that exist" | a private bounty is a change to crime's `BountyPosted`; an avenger met on the road is a new wayside card kind; both owners' changes, in step 2 (section 5) |
| `MemoryKind` has no `heard` | added in step 2 (section 5) |
| the calendar has no epoch; Brisk ages; exact and approximate `born` mixed | `born` is a signed campaign day with `exact`; ages at the opening or the fold; a Brisk child's age is never stated in years (sections 4, 8, 13) |
| population ties by list position break on the sort and the slices | resolved to ids at the check, before the sort; a household folded in one slice; missing ends ignored (section 3) |
| fold-ins can make a child a victim in text | every fold-in check and the narrator's claim check refuse harm to a minor (section 4) |
| weekly payments on the tick can overdraw the purse | family's day rule takes the pending tick changes and runs after the economy's day (section 13) |
| household arrears moved affection, romance's value | romance reads family's `ArrearsChanged` as an affection source (section 7) |
| the consequence step's place, rescue and heal with no source, stored values and vocabulary missing, estate order's holes, in-laws read bond, shields read in three places, unjoined places, seed names, the mechanic's name, existing campaigns' children | sections 3, 5, 7, 8, 9, 13 |

- **Agent review round 2 (2026-12-11): NOT SATISFIED, two important findings, the rest minor; "with 1 and 2 fixed,
  I would call it SATISFIED".** Every round-1 fix was confirmed against the code. Taken in this draft:

| Finding | Where it is answered |
|---|---|
| **Important:** a person the upgrade bands a minor may be a hireling, a companion, in a fight, in the cells, under escort or in a threat, and the reducer would then refuse every later change naming them | the upgrade takes them out of each, records them in `family.rebanded`, and sends one message (section 4) |
| **Important:** a new campaign folds a world's old packages, made without ages | the child-word reading runs at every fold of a package without ages, not only at the upgrade (section 4) |
| `PARTNER_WRITES` doesn't match its own gates | `KinUntied`, `PopulationFolded` and the creation write listed; the refusal gate only for types that make a partner; the fold drops a breaching tie (section 3) |
| `carrying.daily` also takes from the purse | family's day rule runs last among the day rules (section 13) |
| a child can't hold accounts, yet an estate is kept in their name | an account held in a minor's name, never acted on by them (section 4) |
| seed names, fold-ins checking text, a resolved conflict's id, `PocketTried`, where `minors` lives, a holder's feud before politics' requests | sections 3, 4, 5, 8 |

- **Agent review round 3 (2026-12-11): SATISFIED.** The round-2 fixes were confirmed, and nothing blocks build steps
  1 and 2. Its six minor findings are taken: the upgrade's removal from a fight (initiative, the current turn, a
  fight with no foe left ended), lent gear returned on leaving the party, open work aimed at a re-banded minor voided
  by its owner, a minor's `hire` offer dropped at the fold, the partner gate's wording aligned, and the wizard's
  family committed as a change, `HeroKinMade`, reduced at launch (sections 3, 4, 9, 13, 16).
- **Review against `main` (2026-12-17), for the owner.** Politics, travel and the Forge merged to `main`
  (`6982d52437`) after the agent's review, and the news and ambient talk plans moved on. Taken in this seventh draft:

| Finding | Where it is answered |
|---|---|
| section 9 said a spouse may never be a party member, while `committed` needs an active member and a spouse may travel in the party | the parenthetical corrected: in-laws read the spouse's trust, which every spouse has, member or not (section 9) |
| family's due day (`route_minutes`, every route, 30 days where none joins) disagreed with the news plan's Q-430 (`arrival_days(…, messengers=True)`, open routes, 3 days) | family uses the news plan's function once built, and until then `route_minutes` with `NO_ROUTE_DAYS` (3) (section 5) |
| Q-396 still asked for a heir order by kit | Q-396 rewritten to `lineage_of`'s order (section 15) |
| politics described as a lane, the "worktree" cited, "whichever lane merges second", step 6 waiting on politics' step 8 | politics as merged; family's step 1 rewrites politics' `kin` branch; step 6 waits on section 10's requests, the `marriage` move among them (sections 0, 3, 4, 10, 16, 17) |
| the child words that reband a person undefined, though they can take a companion out of the party | a narrow closed list named, and a companion or hireling rebanded only by a word that can name no adult (section 4) |
| a child heir's stall had no one to run it | the guardian runs it for the child, its takings held in the child's name (section 5); Q-401 |
| ambient talk (Q-434, decided 2026-12-17) waits on family's children | `minors()` named as what it reads (section 4) |
| the news plan expects weddings and births as word | family calls the word maker when news is built (section 13) |
| a wed hero courting no further than `interested` is a change to romance's rule | listed among romance's changes (section 13) |
| a "set-back `born` day" left in section 11; the launch citation stale | sections 9, 11 |

**Build status (2026-12-17, branch `rpg-family`).** The owner asked for the plan to be built. The build
took each **recommended** answer of section 15, as earlier RPG lanes did, and the owner accepted every one of them
on 2026-12-17. Built:

- **Steps 1 and 2** as planned: kinship, the section (document version 51) and its upgrade, ties and readers, ages
  and bands, the partner invariant, children's safety (`HARMS`, the classification gate, `protected()`, fold-ins,
  claims, resolution); word passing, news and grief, feuds, estates.
- **Steps 3 and 4, a first slice:** the `kin` mechanic (wed, end a marriage, set and keep a home, ask for a child,
  adopt, foster), a spouse's request from their ended romance granted the next day, a home lost when its holding
  ends, births on the due day, care's state machine (`cared`, `grace`, `taken_in`), milestones, household expenses,
  and the Family and Family pace settings.
- **Steps 5 to 7, a first slice:** the hero's own kin from the new game's `hero_family` choices (up to three,
  `rules/family/hero_kin.py`), checked and committed at launch as one `HeroKinMade`; a `kin` office's `heir` the
  first of the line in `lineage_of`'s order; the person card's kin the hero has met, how they and the hero are bound,
  and grief.
- **The deferred slices, built (2026-12-17):**
  - family scenes (`rules/family/scenes.py`): a full rest at home gives each child there closeness and, when
    something is new (a child, an untold milestone, a long absence), a `FamilyScene` the narrator writes from its
    brief (`lore_links.family_scene`: who may speak, the milestones to tell; an infant makes sounds; the hero is never
    quoted); a wedding's scene; a gift to a cared child;
  - the wedding feast's cost by the customs' size; paid carers (`CarerSet`, `CarerRemoved`, `CarerPaid`), their
    weekly wages from the purse and quitting at 14 days unpaid; the strain count (`StrainCounted`) and a spouse's
    request at 14 days; in-laws' regard and a breaking deed's request; absence over a season cooling children;
  - the naming act (`ChildNamed`), a born child's seeded temper and interests, a child's home with the partner
    (`ExpectingHomeChosen`), bringing a taken-in child home, apprenticeship (`Apprenticed`), a blood price, and
    talking a spouse round;
  - crime's private bounty: an avenger who can pay posts `private:<avenger>` from their own account; its hunters ride
    from the avenger's region, bring no cells and take no bribe; the feud's end withdraws it, the reserve returned;
  - the wizard's family step (`RpgHeroFamilyField`), sent as `hero_family` and `hero_band`;
  - politics' requests: kin eligibility reads the line of a holder who died in office; a minor `heir` holds a `kin`
    office under a regent (`OfficeFilled.regent`, `state.acting`), the regency ending when they come of age; matches
    through the `marriage` move (`MatchMade`, `MatchDeclined`, `rules/politics/matches.py`), declining costing
    standing by kit; relations keep their causes (`RelationCaused`, Q-431): a match's `ally`, a feud's `rival`, the
    state read from the strongest, politics' own standing kept apart, a match's end removing only its cause; a
    match's houses at war bring the spouse's request;
  - the editor's kin and age band on a person, carried to the world's people; the bundle's kin checks
    (`play_section_checks.kin_findings`); the Forge's optional `partner_id`, `parent_ids`, `sibling_ids` and
    `age_band` on its people, made ties by code with one partner each (`lore_sections.forge_kin`);
  - the family card (`rules/family/card.py`, the World panel's Family tab): the home, children and their care, a
    small tree of kin, a marriage's state, carers, requests and feuds, and the family acts, each a command;
  - the estate's stall run for a child heir (`StallKept`, `news.stall_runner`, `kinship.kept_stall`): a dead
    seller's stalls kept in the child's name, run by their guardian or the grown close kin at the child's home
    (never the hero), standing where they stood while the runner lives, their takings paid to the child's account
    (which the estate always opens for a child heir); with no such adult the stall closes; the heir runs it once
    grown;
  - the model's proposed family from the hero's background (`genesis/worlds/hero_family_proposal.py`, prompt
    `rpg.worlds_hero_family.system`, `POST /api/rpg/worlds/{world_id}/hero-family/proposal`): the wizard's
    "Suggest from my background" reads the background and backstory, and code keeps the proposal only when
    `hero_kin` and the reducer's partner check can make it whole; it fills the form, for the player to keep, edit
    or clear;
  - a regency over a living child left with no regent (`how` `heir_waits`) keeps the line's predecessor, so the
    child is the line's first heir again once someone may act for them.

**Deferred** (recorded, not dropped):

- in-laws' own asks;
- model gates owed: the Forge's people prompt now offers kin fields, the narrator's family-scene brief, and the
  hero's family proposal.

**Decided (2026-12-17):** Q-377 to Q-407 and Q-431, every recommendation in section 15 accepted (the owner: "i
accept the recommendations"), so what is built stands as decided. **Open:** none. Q-408 to Q-430 belong
to the news and reputation plan, drafted alongside; Q-432 to Q-443 to ambient talk; the living-world plan
(`living-world.md`) starts at Q-444.

## 0. Why: what the engine has today

- **Romance is built** (party.md, section 10; on main since the party merge, `rules/party/romance.py`). Affection
  (0 to 100) sits on the hero's relation row (`simulation_state.relationship_state[npc_id]`) beside `trust`, which
  the cards call regard (−100 to 100, moved only by `RegardChanged`, `reducer.py:854-866`). Stages `none`,
  `interested`, `courting`, `together`, `committed` are moved only by code (`RomanceStageChanged`). `committed` is a
  vow the hero asks for: affection 80, bond `devoted`, an active member, their own story ended. Its reply says "in
  the way of their people", but no world says what that way is. Either side can end a romance (`RomanceEnded`, 30
  days before it can start again). **The ask checks no other romance** (`romance.py:176-221`): the hero can be
  `committed` to two people at once.
- **A person's profile** has `romance` (`open`, `closed`, `taken`), `exclusive`, and `shields`: up to three ids of
  people, groups or places they would protect, "family, their own side" (`person_profile_authoring.py:44`), matched
  by id (Q-142). `taken` is set by the author or proposed by the profile writer when "the digest shows a partner or
  spouse". **No rule can read who the partner is:** the world's relationships are free text (`world_forge_dossiers`),
  and party.md says so.
- **Population** gives every made person a `household`: "a short label shared by the people who live together …
  families, couples, lodgers" (`population_authoring.py:39`), capped at 60 characters (`population.py:44`). Children
  and elders exist ("`home` for someone who works at home or not at all (a child, an elder)",
  `population_authoring.py:38`). **No rule reads `household`,** and no person has an age.
- **People die** by two reducer branches today: `PersonFinished` (the hero kills someone who yielded, Q-182) and
  `CompanionDied` (Q-183). Each sets `dead: true` on the world's person (`reducer.py:1245-1250, 1317-1321`), and the
  dead are nowhere (`routines.py:157`). Nothing else reacts: no relative learns of it, and the economy doesn't read
  a dead seller's accounts. Politics and war will add deaths (battles, coups).
- **Changes that act on a person:** a fight advances by `CombatAdvanced`, whose `combat_state` holds a participant
  row per foe, a person keyed by `npc_id` (`fight.py:316, 1534`; `local_map.py:359`; `tactical.py:97`).
  `CombatStarted` and `CombatantHpChanged` are made only by narration's diff extractor (`foundation/state/extract.py:95-115`)
  and are never reduced on the turn path. Then `PersonFinished`, `PersonDelivered` (taken to the cells, or a
  finishing claimed), `ThreatAnswered`, and war's `WarMoved` with its `captives`. **None is refused
  for a child.** There is a shared exclusion set, `direction.protected(simulation)` (`direction.py:137-153`):
  companions and the people open quests need, whom the game master, crime's reach, arrest and notice, threats and
  the arc clock leave alone (`crime/reach.py:49`, `crime/arrest.py:64`, `crime/notice.py:185`,
  `dialogue/threats.py:64`, `arc/clock.py:247`, `direction_call.py:131, 234`, `story_call.py:255`). It knows nothing of
  age.
- **People's memory** (memory.md, Q-68 to Q-75) keeps what each person witnessed of the hero, by `MemoryKind`
  (`confided`, `promised`, `lied`, `asked`, `did`, `saw`; `changes.py:1264`). The engine has no rule for healing
  another or for a rescue (`people_memory.py:22-23`). Romance's jealousy needs witnessing, and party.md left "being
  told" for later because "people don't talk to each other".
- **A person's state of mind** (`disposition.state_of_mind`) colours their next line. It is computed, one of
  `worried`, `busy` or `at ease` (`disposition.py:189-201`), and stores nothing.
- **The hero** has a name, pronouns and a background (`player_background`, `creator/defaults.py:521`), and no age.
  The hero can **rent or buy a house** (`property.py`): somewhere to sleep, keep things and cook, with weekly
  upkeep. Four weeks unpaid and the council takes it (`HoldingChanged` to `seized`); rent not paid again ends at its
  paid day. Hardcore defeat ends the campaign (stakes.md); standard defeat never kills.
- **The calendar** has years: 360 days by default, six seasons of 60, weeks of 7, a world's own figures if it gives
  them (`foundation/core/seasons.py`).
- **Rules never read anyone's sex.** Pronouns appear only in the words a line is written with
  (`dialogue/plan.py:79`; `looks/people.py:5` reads them only for whether a beard is possible).
- **`customs`** on main is a law kind of the economy (`world_play_sections.py:99`): a levy on goods entering a
  region. It has nothing to do with weddings.
- **Politics** is on `main` (merged `6982d52437`, its step 8 included). It needs `kin` ("the world's people with a
  family tie"), an `heir` succession, and `marriage` between houses (Q-360, deferred until romance was built; it now
  is). As built, its `kin` eligibility reads `people[last holder]["kin"]` as a flat list of ids
  (`succession.py:72-74`), `heir` takes the first eligible by id (`succession.py:15`), and a regency is a vacancy
  the seats govern (`succession.py:17, 156`). Only the feudal (`heir`, `kin`) and clan (`chosen`, `kin`) kits read
  kin at all (`kits.py`). A relation row keeps `{state, since, why}` (`relations.py`), written by `DiplomacyMoved`
  and by war's `WarMoved.relations`. `marriage` is still only a word in `MOVES`: no rule makes one.

What is missing is the trope: families that matter, a marriage that is more than a vow between two people, a home
to come back to, children, and the long line of who comes after.

## 1. What the player experiences

**A medieval world.** The hero and Ines, a party member, have made their vow. Ines asks for a wedding at her
mother's village, in the way of her people. Her mother, a miller the hero met once and haggled hard with, comes
round slowly: the hero's gift of the mill's new stone counts for more than the haggling did. After the wedding,
Ines's brother greets the hero as kin, and his friends at the inn are warmer than they were. The couple buy a house
in the market town. A season later Ines stays home, expecting, and the hero rides out alone for a while. When
they come back, there is a child to name.

**A cyberpunk city.** The hero has no partner and wants none. After the blackout in the Undertone, a boy whose
father died in it has nobody. The hero can take him in. He is eight, and stays eight until his birthday comes
round. A neighbour the hero pays looks in on him. When the hero comes home after a long job, he has drawn a picture
of their bike. He never comes on jobs, and nothing in the city ever comes for him.

**What a killing costs.** The hero finished a bandit who had already thrown down his knife. A week later, in a
village two days away, a woman stops the hero at the well: she has heard who did it. She was his sister. She won't
sell to the hero, and her husband, a hunter with a short temper, is watching the road.

**A family without a spouse.** The hero chose a mother and a younger brother at creation, in a river town, and a
stepfather who raised them both. The brother owes money to the wrong people. The mother asks the hero to come home
and settle it, and the moneylender's cousin, it turns out, is the watch captain the hero crossed last month.

**A lord's house.** A baron offers the hero his niece's hand: an alliance between the baron's house and the fief
the hero was granted. The niece has no wish for romance, with the hero or anyone, but she will marry for her house.
The marriage brings the baron's levy to the hero's side, and her kin into the hero's court. Two years on, the
alliance has soured, and either of them can end it, at a price to the alliance.

Across every world:

- **People have families,** and the rules know who they are.
- **Kin talk to kin.** What the hero does to one of a family, the others hear about.
- **A marriage joins two families,** not only two people, and it can end on its own terms.
- **A child is a person,** with a name, a temper, an age and a memory, who grows, and who is never put in danger.
- **Family wears the world's clothes:** a wedding at a shrine, a contract at a registry, a clan's feast, a crew's
  toast.
- **The model writes the words; code decides** who is kin, who says yes, when a child arrives and who inherits.

## 2. Principles

- **Relatives first.** Kin, their opinions, their memories, their asks and their protection of one another are the
  system's heart. Marriage and children are built on that, and neither is needed for it.
- **Someone else's heart, someone else's life.** As in romance, the model never decides that someone agrees to
  marry, wants a child, forgives or seeks revenge. Code decides from profiles and what happened; the model phrases
  it.
- **Kin are data.** A tie between two people is a record with a stable id that rules can read, never a sentence in
  a dossier. `kin_of`, `kin_history_of` and `lineage_of` are the readers that interpret it, each for one job
  (section 3).
- **Family owns its ties.** A partner tie comes from romance's `committed`, but once made it is family's: family
  weds it, separates it and ends it. Romance notifies family; it never ends a marriage. An arranged match is its own
  path, and it never sets affection (romance's own rule: no number stands in for a history).
- **Marriage and romance are separate wishes.** Someone can want romance and not marriage, accept marriage without
  romance, or want neither (section 6).
- **Children are never in danger.** No rule, roll, encounter, war, crime or game-master direction harms, threatens,
  captures or kills a child, or ends a pregnancy, and the reducer itself refuses any change that would (section 4).
  A family's stakes come through adults and through the hero's absence, never through a child's body (Q-387).
- **Sex-blind rules.** Rules decide that a couple is expecting, never whose body carries. The words follow what the
  player says and the people's pronouns (Q-384).
- **Fade to black** (Q-178) holds for everything here.
- **One owner per value.** Ties, ages, homes, care and heirs are family's. Affection and stages stay romance's.
  Trust stays the relation row's, moved by `RegardChanged` from whichever rule has the cause. Coin stays the
  economy's, offices politics', records the law's, memories people's memory's.
- **Chronological and seeded.** Every family event is keyed by its day, not by the turn (politics.md, section 10).
  A date or a list decided once is stored, never recomputed from a world that has since changed (section 5). Rolls
  are `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`, with family's purposes in section 13.
- **No world's content in the engine (AL021).** A world's wedding words, names and customs are the world's.
- **A new stored section is a new document version,** with its upgrade in `session/upgrades/`.

## 3. Kin: the world's families as data

**A tie** is a record between two people (a person's id, or `hero`):

| Kind | Meaning | Its reverse | Carries |
|---|---|---|---|
| `partner` | a couple, married or not | `partner` | `state`: `couple`, `wed` or `separated` |
| `parent` | `a` is a parent of `b` | `child` | `by`: `birth`, `adoption`, `step` or `raising` |
| `sibling` | `a` and `b` are siblings (half and step included) | `sibling` | `half` (true or false) |
| `guardian` | `a` cares for `b`, a child who isn't their child by any `parent` tie | `ward` | `as`: `foster`, `legal` or `charge` |

**Parentage and guardianship are kept apart** (Q-399). A `parent` tie is a parent, however they came to be one:
`raising` is someone who raised the child as theirs, whom the world names without saying more. Fostering is never
parentage: a foster carer, a legal guardian and a guardian named on a death are all `guardian` ties, and only
`named` lineage (section 10) can count them.

**Every tie has a stable id**, made once, never reused, and never taken from a position that content reordering
could move:

- **authored:** an explicit `id` on the tie in the bundle (`"id": "kin:valecourt-heir"`); the bundle checks refuse
  a tie without one, and two with the same;
- **population:** made from what the tie is, `kin:<unit>:<a>:<b>:<kind>`, with `a` and `b` the people's ids in
  sorted order; a unit's package can hold one tie of a kind between two people, so it can't collide;
- **made in play:** from the cause, which names the people and the day, never from a place in a list. A rule knows
  only its own output, and one turn can make ties in the mechanic, the world tick and the consequence step:

  | Cause | Id |
  |---|---|
  | romance's `committed` | `kin:committed:<person>:<day>` |
  | a birth | `kin:born:<child>:<parent>` (one per parent) |
  | an adoption, a fostering, a charge | `kin:adopted:<child>:<carer>:<day>`, `kin:foster:…`, `kin:charge:…` |
  | a stepchild at a wedding | `kin:step:<child>:<hero or spouse>` |
  | a match | `kin:match:<a>:<b>:<day>`, the pair sorted |
  | the hero's kin at creation | `kin:hero:<slot>:<kind>` |
  | the upgrade (section 3, legacy commitments) | `kin:upgrade:<person>` |

  Each cause makes at most one tie of its kind between the same people on a day. The reducer refuses an id that
  already exists (`ChangeRejected`), so a slip fails loudly instead of overwriting.

Each also carries `since` (a day, or `before` for a tie older than the campaign) and `source` (`authored`,
`population`, `made`). **The world holds the facts it authored; the campaign holds what changed in play.** A change
to a world's tie (a wedding, a separation, an end) is a campaign record keyed by the tie's id (`family.tie_changes`),
never an edit of the world's row, and never a second tie standing beside the first. A campaign's own ties live in
`family.ties`. A tie that ends gets `ended` (a day) and `why` (`death`, `parted`, `annulled`).

**Where the reading lives.** The reducer must hold the partner invariant and the child-safety refusal, and the
reducer is foundation, which can't import `rules` (AL017: `foundation < rules`, `layers.toml:51`). So one
foundation module, **`foundation/state/kinship.py`**, owns the low reading:

- the tie graph, merged from the world's people's `kin`, `family.ties` and `family.tie_changes`;
- a partner tie's state, and `partner_free(person, state)`;
- a person's age band and stage from their `born` record, today's day, the calendar's figures
  (`foundation/core/seasons.py`), `family_customs`' ages and the family pace (section 4): `band_of`, `stage_of`;
- a person's resolved shields (below): `shields_of`.

It reads only the campaign document and returns plain values. Rules' readers in `rules/family/` build on it, and
the reducer calls only it.

**Three readers in rules, each with one job:**

- **`kin_of(simulation, person, within=…)`**: current kin. Living relatives through ties that haven't ended, each
  with the path that makes them kin ("her brother", "his wife's mother"). Wider kin are **read, never stored**:
  grandparents and grandchildren through two `parent` ties, aunts, uncles, nieces and nephews through a `parent` and
  a `sibling`, cousins through three, a partner's kin through a `partner`. A reading goes at most three ties out.
  It answers for a dead person too (their living relatives), which news needs (section 5).
- **`kin_history_of(simulation, person)`**: every tie, ended or not, and the dead. Read only for words ("his late
  wife", "her former husband", "separated from her husband"). No rule decides anything from it.
- **`lineage_of(simulation, person, rule)`**: descent, for rules. The one reading of who descends from whom: it
  walks `parent` ties ended or not, and through the dead, and counts each by its `by` under a lineage rule
  (section 10). Politics' `kin` eligibility and `heir` succession read it and nothing else of family's; estates
  (section 5) read it for the line. It is the only reader that sees history and decides anything from it.

Their words come from a closed list of paths, named by the world's `family_customs` (section 14) where it has its
own. **Close kin** are a current partner (`couple` or `wed`), parents, children and siblings.

**A partner's family and in-laws are not the same** (Q-391). Through a `couple` tie, a partner's kin are family for
word passing and news (section 5): they care what happens to their own. Through a `wed` tie they are **in-laws**,
with the asks, regard and duties of section 9, and politics reads only `wed` ties for alliances. Neither ever
inherits through the partner (section 5).

**Romance and ties** (Q-398). Romance keeps affection and stages; family keeps the tie. Family's consequence step
reads romance's committed changes:

| Romance | Tie |
|---|---|
| `interested`, `courting`, `together` | none |
| `committed`, with no partner tie to that person | a `partner` tie, `couple` (`KinTied`) |
| `committed`, with a `couple`, `wed` or `separated` tie to that person already | none: the tie stands as it is. A spouse whose romance ended and was won back after romance's 30 days, or a match's spouse whose romance grew to `committed`, is already the hero's partner |
| `RomanceEnded` with a `couple` | the tie ended, `parted` (`KinUntied`) |
| `RomanceEnded` with a `wed` spouse | not a tie change by itself: family reads it as the ending party's request to end the marriage (section 6) |
| `RomanceEnded` with a `separated` spouse | none: the separation stands, and only a death ends it |

**Partner states** (Q-405):

| State | A current partner? (close kin, `taken`, the one-partner count) | May either form a new `couple`? | May either wed someone else? | How it ends |
|---|---|---|---|---|
| `couple` | yes | no | no | parted, or a death |
| `wed` | yes | no | no | an end of the marriage (section 6), or a death |
| `separated` | no | only where `family_customs.separated_may_partner` (default yes) | no, while it stands | a death only |
| ended | no | yes | yes | |

A `separated` tie is kept whole for lineage, words and estates' order (section 5), and nobody may wed while one of
theirs stands.

**One current partner** (Q-381). A person has at most one partner tie in the `couple` or `wed` state, and none in
`wed` while a `separated` tie of theirs stands. It is an invariant of the graph, held at every door:

- the bundle checks and the Forge refuse a breach;
- population's checks drop the later tie (never the person), and the reducer's `PopulationFolded` branch drops a
  breaching tie the same way rather than refusing the fold;
- romance's `ask` refuses a vow to someone while the hero has a current partner other than them, or while the
  person asked has one other than the hero (a change to romance's rule, which romance owns, reading
  `foundation/state/kinship.py`);
- **the reducer holds it for every writer.** One check, `partner_free(person, state)` in
  `foundation/state/kinship.py`, is called by every reducer branch that makes a partner tie or changes its state.
  `CHANGE_WRITES` can't name them, since it maps each change type to whole sections (`test_mechanic_owners.py:123-160`)
  and every family change maps to `family`. So an explicit list, **`PARTNER_WRITES`**, names them: `KinTied`,
  `KinUntied`, `Wed`, `MatchMade`, `MarriageEnded`, `PopulationFolded`, and `HeroKinMade` (the wizard's family,
  section 9).
  Two gates hold it: one reduces every `_examples` entry and requires each change that alters a partner tie's state
  to be on the list; the other, for the types that make a current partner (`KinTied`, `Wed`, `MatchMade`,
  `HeroKinMade`), tries a second partner through each and requires the refusal (for `PopulationFolded`, the
  breaching tie dropped). Types that only end or separate a tie can't make a second partner, so the second gate
  doesn't try them.

A person with a current partner is `taken` for romance, whatever their profile's word. When the tie ends or
separates, their profile's own value stands again.

**Saves already committed to two people** (Q-407). Romance allows it today, so the upgrade meets it. It moves no
number and ends no romance:

- the earlier vow (by the stage's day, ties by id) gets its `couple` tie;
- the later is recorded as a **grandfathered conflict** (`family.conflicts`, with `told: false`), shown on both
  people's cards. An upgrade can't send a message, so family's consequence step sends it at the first turn after the
  upgrade and marks it told: "You are bound to two people. One of these must end before either can go further";
- while it stands, neither romance can lead to a wedding or a child, and the later one has no tie;
- it is resolved when the player ends one romance (romance's `part`), or when either person ends theirs: if the
  untied one remains, it then gets its `couple` tie, id `kin:committed:<person>:<day>` of the day it is resolved.

**Where ties come from:**

- **Authored.** A world's person may have a `kin` block: `[{"id": "kin:bryn-wed", "tie": "partner", "with":
  "npc:bryn", "state": "wed"}, …]`. The bundle checks refuse a tie without an id or with a repeated one, a tie to a
  person who doesn't exist, a parent younger than their child, a cycle of parents, and a breach of the one-partner
  invariant. **One key, one shape.** Politics on `main` already reads `people[…]["kin"]` as a flat list of ids
  (`succession.py:72-74`), and Aurelia has an office with `eligibility: "kin"` (`lore-additions.json:426`), though
  no person of it authors a `kin` list. A tie record under that key would read as `str(dict)` there and find no one,
  silently. Politics merged first, so family's step 1 rewrites politics' `kin` branch to read family's reader
  (`lineage_of` under the office's rule, section 10) in the same commit, with a test that an authored tie makes its
  holder's kin eligible. The bundle checks refuse the flat form.
- **Population.** The population call already makes households. It gains a `tie` per person, from a closed list,
  aimed at another person of the same household by their place in the call's list (`{"tie": "child", "of": 3}`).
  **Code resolves each `of` to the person's id at the package check, before anything reorders it** (the checked
  package sorts traders first, `population.py:242`), and checks each tie (the same household, ages in order, one
  partner), dropping a wrong tie, never the person. Packages fold in slices across turns (`population.py:258-263`):
  a household's people are kept in one slice where it fits, and a tie whose other person isn't folded yet is kept
  in the package and read only once both are in the world (the readers ignore a tie with a missing end). Population's
  package is the world's (Q-25 to Q-29), so the ties are too.
- **Made in play.** Partners and marriages, children and guardianship (sections 6 to 8), the hero's own kin
  (section 9), and politics' marriages between houses.

**A household is not a family.** Population's `household` stays what it is: a label for people who live under one
roof, lodgers included. No rule reads it as kinship, and living together makes no one a relative. Population's
ties are the only kinship it gives. The hero's own home keeps its people under another name, `residents`
(section 7), so the two are never confused.

**Protection is read, never copied** (Q-142). A person's shields are resolved each time they are needed:

> the profile's authored `shields` + their current close kin (`kin_of`)

A threat to a sister is a threat to them, read by the disposition as today, and a death, a separation, an adoption
or a new guardian changes it at once, with nothing stale left in a profile. Close kin don't count against the
profile's three. The three places that read a profile's `shields` directly today (`disposition.py:248`,
`deeds.py:254`, `join.py:99`) read `shields_of` (`foundation/state/kinship.py`) instead, so there is one resolver.

## 4. Ages and children's safety

Each person has an **age band**: `child`, `youth`, `adult` or `elder`. Rules read the band, never years. Words
may give an age in years, but only where it is known.

**Age and stage are two things** (Q-378). A person's **age** is a birth date, or nothing. Their **band** and
**development stage** are read from it where there is one, and stored where there isn't:

| What the world knows | Stored | Age in words | Band and stage | Ages with time |
|---|---|---|---|---|
| **a birth date** (exact) | `born: {day, exact: true}` | yes: "eight", and a birthday | computed from `born` and today | yes, on the world's calendar |
| **a band only** (approximate) | the band and stage; `age_known: false` | never: no years, no birthday ("a boy of school age") | as stored | no |

**The calendar has no epoch before the campaign.** Its years count from 1 at the opening, and `day_of_year_for`
clamps a negative day to 0 (`seasons.py:45-51`). So a birth date is **a signed campaign day**: day 0 is the
opening, and a forty-year-old was born on a day near −40 years of the world's calendar. Age in whole years and the
birthday are read with that calendar's year length and floored modulo (Python's `%`, which keeps the day of the
year positive), never through `day_of_year_for`. Every stored `born` carries `exact`, so an exact date and the
clock start of an approximate child (below) are never confused, and the claim check allows years only where `exact`
is true.

- **Where a birth date comes from:**
  - an author's age at the opening (`age`, in the world's years, and a day of the year if they give one), turned
    into a signed day;
  - population's call, which gains an `age` in years for each person, meant as their age on the day their package
    folds in; code turns it into a signed day, the year from the age, the day of the year from a seeded roll
    (`rng_for(seed, fold day, "family:birthday", stable_sub_index(person))`), so "eight" stays eight until that day
    comes round;
  - a birth in play (section 8).
- **A band only** is for worlds and people that give no age: an older population package, an author who gave a
  band. The band the population call or profile writer proposes is checked against the closed list; a person with
  nothing is `adult`.
- **People given no age, in old saves and old packages.** Population packages are the world's, shared by its
  campaigns (`population.py:6-7`), so a new campaign in an existing world folds packages made before family, with
  no ages, as an old save does. Population's children exist (a `home` workplace, `population_authoring.py:38`), so
  reading everyone as `adult` would leave them unprotected. So **wherever a person with no age comes into play**,
  at the step-1 upgrade for people already folded and at every fold of a package without ages for the rest, code
  reads that person's own words (their role and occupation) against a **narrow closed list** of words that name
  only the young, in English and the world's `family_customs` words, and gives a match an approximate band and
  stage:
  - `child` and `young_child`: child, boy, girl, infant, baby, toddler, orphan, foundling, urchin, and a child of a
    named person ("the miller's son" only where the role says son or daughter and the person works at `home`);
  - `youth` and `adolescent`: youth, lad, lass, page, and words the world's customs add.

  Words an adult can bear are never on it: apprentice, servant, stable hand, squire, runner, novice. A person the
  list doesn't name stays `adult`. **A companion or a hireling is rebanded only by the `child` words,** never by the
  youth words, since a fighting member was made as an adult and the youth words are the likelier to be wrong; the
  playthrough gate checks that no starter-town companion or hireling is taken out by a youth word. It moves no
  other value. What it can't tell stays `adult`, and the
  playthrough gate checks the starter town's children are found. This is a limit of packages made without ages,
  detected where it can be, recorded, not a promise that every such child is found.
- **A person banded a minor by the upgrade may already be in play** as an adult: a hireling (`population.py:155-160`)
  or a companion, someone in a fight under way, held in the law's cells, under escort, or party to an open threat.
  Left there, the reducer would refuse every later change that names them, and the campaign would lock. So the
  upgrade takes each out of what they're in, moving nothing else:
  - out of the party, as a parting with no bond cost, the gear the hero lent them returned to the pack as
    `CompanionLeft` returns it;
  - out of any stored `combat_state`: out of its participants and `initiative_order`, the current turn moved on if
    it was theirs, and the fight ended (ended, not won) if no foe is left;
  - out of the cells and any escort (sent home), and any open threat aimed at them ended;
  - open work that needs an act against them, which resolution would now refuse forever (a quest step, a broker's
    hunt, the law's wanted record), voided or closed by its own owner's way of closing, with the reason.

  Each is recorded in `family.rebanded`, and family's consequence step sends one message at the first turn after the
  upgrade ("Some people you knew are children, and have gone home"). A fold brings only new people, who are in
  nothing yet; a person it bands a minor loses any `hire` offer the package gave them (`population.py:155-160`),
  dropped as a wrong hire is dropped today.
- **The world's calendar sets the bands by years:** `child` under 12, `youth` 12 to 17, `adult` 18 to 59, `elder`
  60 and over; a world's `family_customs` may name other ages. The stages: `infant` under 1, `young_child` 1 to 11,
  `adolescent` 12 to 17.
- **Everyone with a birth date ages,** the world's people too: a world's youth of seventeen may come of age during
  a long campaign. Everyone without one keeps their band (Q-378).
- **A band from a birth date is computed, never stored,** so no tick moves it.

**People taken in during play keep their age** (Q-403). Adoption, fostering, a charge or a stepchild changes who
their parents are, never how old they are:

- with a birth date, it is kept as it is: an eight-year-old stays eight until their birthday;
- with a band only, they stay approximate: their stored band and stage are kept, and the words never claim years
  or a birthday. From the day they are taken in, they grow by the stage spans from that day, starting at the middle
  of their stage: their `born` record is a clock start, `exact: false` (the narration still says no exact age).

**Children born in play** have a birth date (`exact: true`), and grow by the **family pace** (Q-386, section 8):
Lifelike is the world's calendar; Brisk is a quicker clock for them alone, so that a child of the hero's can grow
within a campaign. The pace never touches anyone else's age. **A Brisk child's age is never stated in years:** an
adolescent a year after their birth is not "one year old", so their words use their stage ("your daughter, nearly
grown"), and the claim check refuses years for them as for an approximate person. A birthday is still theirs to
mark. At Lifelike their age in years is stated like anyone's.

**The hero** has a band too, chosen at creation: `adult` (default) or `elder` (section 9 reads it), stored in
`family.hero` with a birth date only if the player gives an age.

**Development stages** sit inside the bands, for presentation only. Rules read the band; the line writer, scenes
and the narrator read the stage:

| Band | Stage | How they are shown |
|---|---|---|
| `child` | `infant` | sounds and simple scenes; no lines of their own; met only at home |
| `child` | `young_child` | short lines, play and small tasks |
| `youth` | `adolescent` | ordinary lines; an apprenticeship (section 8) |
| `adult`, `elder` | | as today |

A person with a birth date has the stage their age gives; one without has the stage the population call or author
gives (`young_child` by default for a child).

**What a band means:**

- a `child` is never a party member, a combatant, a target, a seller, a guard, a witness who reports, an
  officeholder, someone who acts on accounts (an estate may be held in a child's name, section 5, which they never
  act on), or someone who is asked or pays; they are met and talked with;
- a `youth` may work (an apprentice) and be met as anyone, but is never a party member, a combatant or a target;
- `adult` and `elder` are everyone today.

**Safety is enforced by the reducer, not only by the owners and resolution** (Q-387). Three layers:

1. **The reducer refuses.** Every change type that acts against a person says so on its own class (`harms`, and
   `harmed()` where the person is named elsewhere than in `npc_id`, nested values included; `change_base.py`; until
   2026-12-25 a list in the reducer, `HARMS`, which is what the rest of this note calls them):
   - `CombatAdvanced`: every participant row in `combat_state` that is a person (keyed by `npc_id`, `fight.py:316`);
   - `PersonFinished`, `PersonDelivered`, `ThreatAnswered`, and crime's thefts from a person (`PocketTried`);
   - politics' `WarMoved`: each of its `captives` and any person among its casualties (`changes.py:1360-1373`;
     there is no `CaptiveTaken`);
   - `CombatStarted` and `CombatantHpChanged` too, though only narration's extractor makes them and the turn never
     reduces them, so that nothing reaches a child that way either.

   The reducer asks `band_of` (`foundation/state/kinship.py`) for each person named and rejects (`ChangeRejected`)
   the change if any is a `child` or `youth`. A path that reaches it, however it got there, fails the turn loudly
   instead of harming anyone.
2. **Every change type is classified, by its values, not its field names.** People are nested in dicts
   (`CombatAdvanced.combat_state`, `WhereaboutsChanged.people`, `WarMoved.captives`), so a scan of field names would
   miss them. The test is built on the `_examples` harness in `test_mechanic_owners.py`: for each change type it
   reduces the example against a campaign with known people, walks the whole change value (dicts and lists, keys
   and values) for any of those people's ids, and requires every type that carries one to be in `HARMS` or in a
   `HARMLESS` list. A new change type that names a person fails the test until someone decides which it is.
3. **The owners filter first,** so the reducer's refusal is never met in ordinary play:
   - **`direction.protected()` gains every `child` and `youth`.** It is already the shared set of people the game
     master, crime's reach, arrest and notice, threats and the arc clock leave alone (section 0), so every one of
     those readers excludes minors at once. A sibling `minors(simulation)`, the foundation's
     (`foundation/state/kinship.py`) re-exported by `direction`, is the set itself, for readers that need it alone:
     among them ambient talk (ambient-talk.md, Q-434, decided 2026-12-17), which keeps a child to small talk and
     never makes one a topic, and waits on this reader. Any golden diff this step makes is a child left out of a pick, and the commit explains it.
   - combat never makes a child a participant (a fight's people are chosen where `combat_state` is first built);
     encounters, wayside bands and population's ambushes never pick one; war's casualties are bands, and its named
     people adults; the crime rules never pick a child as a mark or a witness who reports;
   - **every fold-in check refuses a proposal that makes a minor a victim**, by ids: its subject, its targets and
     the people it names (free text is the claim check's, below): each owner in `FOLD_IN_OWNERS` (`test_mechanic_owners.py:92-121`), among them
     `gm_quest_offer`, `gm_story`, `gm_chapter`, `director_quest`, `gm_arc_act`, `gm_complication`, `gm_fact`,
     `gm_rumour`;
   - **the narrator's claim check refuses claimed harm to a minor**, by subject (Q-14), whatever the turn
     committed;
   - **resolution refuses the hero's act.** The planner, `plan_action(reading, *, fighting=False)`
     (`planning.py:48`), sees only the reading and has no campaign, so it is unchanged. The refusal is in the
     action's resolution, which has the session: an attack, threat, theft from, arrest or recruitment aimed at a
     `child` or `youth` resolves to a refusal with the reason in words, before any rule makes a change.

## 5. What kin do

**Regard** here is always the hero's relation row's `trust` with a person (−100 to 100), which the cards call
regard. It is moved only by `RegardChanged`, with a reason. Family emits `RegardChanged` for the causes below, and
writes no other dimension.

**Word passes between kin** (Q-390). A relation row is no sign of a first meeting: rows are also made by crime's
witnesses' `RegardChanged` and by family's own `KinLearned`. And this turn's `EntryMet` comes from `_knowledge`,
which runs after the consequence steps (`run.py:306`, then about 326). So the trigger is the turn's own changes: the
first turn the hero is present with someone or talks with them (a `PresenceChanged` or `DialogueExchanged` naming
them) and they are not yet in family's stored **`word_passed`** set, family's consequence step looks at their close
kin who have a relation row with the hero. The one whose trust is furthest from 0 counts (ties: the positive one,
then by id). The person gets one `RegardChanged`, reason `kin_word`, of that trust ÷ 5 rounded toward zero, held to
−10..+10, on top of whatever trust they already have, and joins `word_passed`, whether or not any kin had a row. It
happens once per person and never again. Their card says why ("Her brother has spoken of you"). Affection never
passes: romance keeps its own rule.

**News reaches kin on a fixed day** (Q-389). This is the "told" path party.md left for later, limited to family.

- **What counts:** a death (any of `DEATH_CHANGES`, below), the hero attacking someone (read as people's memory's
  `witnessed` reads `CombatAdvanced`, so there is one reading of an attack), or a quest done for them. The engine
  has no rule for a heal (`people_memory.py:22-23`); news of one waits for the rule that makes it, and is out of scope
  here. A rescue has had one since stealth-and-intrigue.md (section 15): kin hear that somebody was freed, and by whom as the
  freed person saw it. News of a deed done in a guise names the guise, and turns to the hero once kin learn who it was; the good
  done in one never does (Q-912).
- **Who hears:** each close kin of the person, at most 12, the closest first.
- **Drawn before anything changes.** For a death, the list of who hears is read from the family as it stood before
  the death: family's consequence step reads `kin_of` on the dead person (who still has every tie, since ties end
  only by family's own changes), writes its `KinNews` records first, and only then emits the endings of the dead
  person's ties (`KinUntied`, `death`), in that order in the same step. A partner, a child or a sibling is never
  dropped from the news because their tie ended in the same turn. Each record keeps the tie that made them kin at
  that moment, so the history reads as it was.
- **When it is decided:** at the event, once. Each `KinNews` record holds the event and its day, the place it
  happened, the relative's home settlement that day, the tie of that moment, and their **due day**:
  - the day after, if they live in the same settlement;
  - else the event's day + the days the law's own word takes between the two that day, so news and the law measure
    roads alike: the news plan's `arrival_days(…, messengers=True)` once it is built (the quickest **open** path,
    in days rounded up, at least 1; news-and-reputation.md, section 4), and until then crime's `route_minutes`
    (`crime/law.py:160`) in days rounded up, at least 1;
  - where no path joins the two, the event's day + `NO_ROUTE_DAYS` (3, `crime/law.py:25`): a messenger finds a way.
    This is the news plan's Q-430, which settles it for the law and for kin alike.

  Nothing recomputes it. A road closed later, or a faster ride, doesn't move news already on its way.
- **Whom they blame:** the hero, only where the hero is known to have done it on the event's day: a case of the law
  that identified the hero, or a witness's memory that names them (`people_memory.witnessed`). It is stored on the
  record.
- **When it lands:** on the due day, family's day rule commits `KinLearned` for the record: the `RegardChanged`
  and the start of their grief. The memory itself (`MemoryNoted`, kind `heard`) is written by the consequence step
  the next time the hero is present with them, or when a rule asks, from the stored record. **`heard` is a new
  `MemoryKind`** (`changes.py:1264` has `confided`, `promised`, `lied`, `asked`, `did`, `saw`): a change to people's
  memory's vocabulary, its recall weighting and memory.md, made in step 2.
- **A recipient who moved** still hears on the due day, wherever they are: the date is fixed, and the news follows
  them.
- **A recipient who died first** never hears. On the due day the record is closed as `undelivered`, with no change
  to anyone.

| What they learn | Regard with the hero (when blamed) | State of mind |
|---|---|---|
| killed by the hero | −40 (parent, child, partner), −25 (sibling) | grieving, angry: 30 days |
| attacked by the hero | −10 | |
| a quest done for them | +5 | |
| died otherwise (a battle, a beast, a companion's death) | | grieving: 30 days |

**Every death is heard.** `DEATH_CHANGES` is the one list of change types by which a person dies: today
`CompanionDied` and `PersonFinished`, later politics' and war's. Family's step reads deaths only through it. A gate
test reduces every `_examples` entry and requires each change that flips a person's `dead` to be on the list, so a
new way to die can't skip the family.

**A feud** (Q-389). Someone who learns the hero killed their parent, child, partner or sibling may seek redress, by
temperament: one seeded roll per learner on the due day, `rng_for(seed, due day, "family:feud",
stable_sub_index(learner))`, 30% for a hot temper, 10% for an even one, 0 for a meek or forgiving one. A feud is held
by **one** avenger per death (the first to roll it, ties by id). It acts through other owners' rules, two of which
need a change of their own, made by those owners in step 2:

- a **private bounty**, if they can pay. Crime's `BountyPosted` today is the law's reward, tied to `incident_ids`
  (`changes.py:2054-2063`); crime gains a private bounty, posted by a person with no incident, which crime's rules
  still own (who hears it, who takes it, when it lapses);
- or the avenger met on the road, once, who fights, demands a price, or can be talked down. Wayside cards today make
  new people only, who leave the world when the encounter ends (`wayside.py:7-16`); an avenger is someone who stays,
  so wayside gains a card kind that brings an existing person, owned by wayside;
- or, for a polity's holder, a `rival` relation between their house and the hero's, through politics' own moves
  once politics builds section 10's requests; until then a holder's feud takes the bounty or the road like anyone's
  (section 10's requests).

A feud ends when the avenger dies, is paid a blood price they accept (an ask, real-people.md), or forgives (trust
above 40), or after a year of the world.

**Grief** is stored by family (`family.grief`: `{person: {since, until, angry}}`) and read by the disposition.
`state_of_mind` is computed today, one of `worried`, `busy` or `at ease` (`disposition.py:189-201`), and `busy`
already means something else, so the disposition gains `grieving` and `grieving, angry`, which come before the other
three while they last: a change to the disposition's rule, which owns it. A grieving person makes no asks, and no
flirting lands.

**Estates** (Q-401). When a person who holds accounts or property dies, family names the **heir to the estate**, and
the economy executes it (a `transfer` of coin, the property's owner changed). The heir is found by an inheritance
reading of its own, `estate_heirs_of`, never by `kin_of`'s closest relative. It reads descent through `lineage_of`
under the estate rule (`blood_and_adoption` unless the world's customs name another: `step` and `raising` only
where they say so; a `guardian` tie only for a ward the dead person named). It walks only:

- the dead person's **wed** partner (a `couple` partner only where `family_customs.couple_inherits`; never a
  `separated` one);
- their **line**: children, then grandchildren;
- their **siblings**, then their siblings' lines;
- their **parents**;
- their **grandparents**, then their grandparents' lines (aunts and uncles, then cousins), within three ties of the
  dead person, as `kin_of`'s reach.

It never reaches a partner's kin or an in-law, and never goes further than cousins. The heir is the first living
person in this order, each group taken in the same settlement before elsewhere (elsewhere nearest by path, then by
`lineage_of`'s order):

1. the wed partner;
2. the line, in `lineage_of`'s order (section 10);
3. the parents;
4. the siblings, then their lines;
5. the grandparents, then their lines;
6. with none, the settlement's treasury, as the economy already decides for property left unpaid.

**A child heir** is still the heir. The dead person's own young children come before any uncle, and the estate is
held for them: the economy keeps it in the child's name, their carer or guardian draws nothing from it, and the
child never acts on it (section 4) until they are `adult`. **What the estate runs** (a stall, a workshop) is run for
the child by their guardian, or by the adult close kin they live with, as its seller; its takings go to the child's
account, never the runner's. With no such adult, it closes, its goods kept in the child's name. A child born in
play gets it on the day they come of age (section 8).

A world's `family_customs` may name another order within these kin. Goods at a stall stay at the stall, now the
heir's. Politics' offices are politics' (section 10).

**Since the Vesper-9 playtest (2026-12-22):**

- A hero whose own parent is alive may call them by the tie in any line (dialogue.md, Rules). Going "home" goes to the
  hero's own room or home if there is one, else to their family's.
- Kin who won't lend say so, and say who here does. A parent offers a starving child neither food nor a bed yet: an
  open point of the playtest.

## 6. Marriage

**Whether someone will marry is its own wish.** A profile gains `marriage` (author first, then the profile writer
proposes one with its reason from the established personality, as `exclusive` is set): `wants`, `willing`,
`for_house` (only a match their house makes) or `never`; default `willing`. It is apart from `romance`, which says
only whether they can be courted. Someone `closed` to romance may still be `for_house`; someone `open` to romance
may be `never` for marriage.

**A wedding** is a public step for a couple (Q-379). A `couple` may stay as they are. Either may ask for a wedding
(the hero with a `kin` reading, `wed`, a reading whose action family is `kin`; the partner by an interjection, when their `marriage` is `wants`). Code
decides:

- **Consent.** The partner says yes when their `marriage` is `wants` or `willing`.
- **Where and how.** At a place of the world's `family_customs` (a shrine, a registry, a clan's hearth), or
  anywhere the world names none. The custom says who must be asked first:
  - `kin_blessing`: the partner's elder kin must regard the hero at 0 or more; below, the wedding waits on winning
    them round (a gift, a favour, a quest for them: real-people's asks);
  - `none`: no one.
- **The day.** A turn at the place: a **wedding scene**, one social-writing call, written like a romance scene from
  both profiles, the couple's shared memories, and the guests (the close kin of both who are in
  the town, whatever they think of the hero, and anyone there whose regard is 30 or more). The guests remember it
  (`MemoryNoted`), and the turn names them (up to five), so the scene is told with the hero's own family in it.
- **Its cost** (optional, the economy's): a feast the hero pays to the settlement's households, by the custom's
  size. A world may make it free.

`Wed` turns the `couple` tie to `wed`, and the partner's kin become the hero's in-laws (section 9). The partner's
own children become the hero's stepchildren: `parent` ties `by: step`.

**One spouse at a time** (Q-381). The one-partner invariant (section 3) covers marriage. A wed hero also can't court
past `interested` with anyone else. Romance's exclusivity still governs jealousy for a `couple`. A world whose
customs allow more than one spouse is out of scope for this version.

**A match** (Q-382). In a world with politics, a ruler or a house may offer the hero a match: a person of their
house, through politics' `marriage` move. It is never forced:

- the hero accepts or declines (declining a ruler costs standing with that polity, by kit);
- the person offered says yes only by code, **from their marriage wish, never their romance**: their `marriage` is
  `wants`, `willing` or `for_house`; neither they nor the hero has a current partner or a standing `separated` tie;
  and the match serves their values or their house's stance;
- `MatchMade` makes a `partner` tie `wed` at once (through the reducer's partner check), with no romance stage.
  Romance stays wherever it was (often `none`, and for someone `closed`, forever), and affection moves only by
  romance's own sources. A loveless marriage is a real outcome;
- the tie records the match's polities, so ending it is also politics' business (below).

**The world's people marry each other** only through politics' `marriage` move between houses, in this version
(Q-383). Courtships, weddings and births among the world's people, off-screen, are later work.

**Ending a marriage is family's** (Q-404). Family owns every end; romance notifies it and never ends a marriage
itself. Four ways:

| Way | How | Needs |
|---|---|---|
| **the hero ends it** | a `kin` reading, `end_marriage` (the world's word: a divorce, an annulment, a severing). Romance's `part` aimed at a spouse is read as this, ending the romance and the marriage together | nothing; it is the hero's choice |
| **the spouse asks to end it** | code, never the model: their romance with the hero ended by them (`RomanceEnded`, `by: them`); or their trust at −20 or below for 14 days running (counted by family's day rule in `family.strain`, `{spouse: days}`, reset when trust rises above −20); or a breaking deed against them (party.md's deed table, a `breaking` move); or, for a match, the match's polities at `war` | it is granted: the hero can try to talk them round first (an ask: their price, a check), but a request still standing on the next day ends it |
| **both agree** | the hero's `end_marriage` while the spouse's request stands, or the spouse's request while the hero has asked | nothing; no one pays the leaver's cost |
| **a death** | the tie ended, `death`, in the same step that draws the news (section 5) | |

What an end does:

- **Where the world's customs say marriages can't end,** the tie becomes `separated` (section 3) instead of ended;
  a death still ends it.
- **The leaver's cost:** if one side ended it alone, the other's trust −10 and their kin's −5 toward the leaver
  (for the hero leaving: the spouse's and in-laws' trust with the hero; for the spouse leaving: nothing is moved on
  the hero, whose feelings are the player's).
- **A match's end** is politics' too, and ends only what the match made (Q-431). As built, a relation row keeps one
  `{state, since, why}` (`relations.py:211-326`), written by `DiplomacyMoved` and, staged, by `WarMoved.relations`,
  and `embargo` is one of its exclusive states. Q-431 asks politics for a list of **causes** in place of the one
  `why`, each with its source: a marriage (the match's tie id), a treaty or an alliance decision (its decision id),
  a pact, a war's declaration. The state is read from the standing causes (`war` over `ally` over `rival` over
  `embargo` over `peace`, `embargo` staying exclusive as built), and both writers keep the causes. A match's end
  removes the marriage's cause and the state is read again from what is left: two houses with a treaty as well stay
  allies. The house that gave the spouse takes the leaver's standing cost by kit. This is one of section 10's
  requests to the politics plan, a new document version on politics' side.
- **The home** stays with whoever owns it; a rented one with whoever pays.
- **Children** stay with the parent who has a home and a carer for them (section 8); where both have, the hero
  chooses, and the other parent's trust −10 and their kin's −5.
- **The card says which it is.** An ended marriage reads as one ("divorced", in the world's word); a separated one
  reads "separated: still married by their custom; neither may marry again", so the player knows why a wedding is
  refused.
- **Stepchildren** (Q-406): the `step` tie stays, for history, words and naming; it is never ended by the marriage's
  end. Responsibility follows care, not the tie: a stepchild stays with their own parent, unless that parent agrees
  (an ask) to the hero keeping them, and the hero is their carer only while they live with the hero. Closeness
  stays as it was.
- **In-laws** keep their memories, and stay readable as former in-laws through `kin_history_of`.
- **Nothing is divided.** The hero's purse is the hero's, the spouse's theirs.

A couple's (unwed) ending is romance's `RomanceEnded`, and the tie is parted (section 3).

## 7. A home

The hero's **home** is one place (Q-397): a house the hero owns or rents (`property.py`), the spouse's own home, or,
for a hero who rules, the polity's seat. `HomeSet` names it, and moving home moves its residents.

**Moving home reassesses care** the same day. Residents move with it. A paid carer whose own home is in another
settlement than the new home leaves the carer set (their wage stops, with no arrears owed beyond the day); the hero
may hire another there. A child left with no able carer after the move enters `grace` that day (section 8).

**The residents** are who lives there with the hero: a spouse who keeps home, children, wards, and kin the hero
takes in. Their whereabouts are the home's routine (`routines.whereabouts`), as population's people have theirs.
(Population's `household` label is untouched; section 3.) **A paid carer is not a resident:** they live in their
own home, come by day, and are paid their wage alone (section 8).

- **A spouse at home.** A spouse may travel in the party or keep the home. Keeping home is like waiting
  (party.md, section 3), with two differences: their bond and affection don't drift while they keep it, and the
  romance goes on without the party (Q-380). Grown close kin may keep it too (since the Hollowmere playthrough); a
  stranger may not.
- **Three obligations, three accounts.** A home can owe three things. Each is paid, owed and cleared on its own;
  none shares a counter with another, and each has its own consequence:

| Obligation | Owner | Paid | When unpaid |
|---|---|---|---|
| **property upkeep** (a house owned) or **rent** | property (`property.py`), as today | weekly to the settlement's treasury; rent by its period | property's own rule: a warning from family after two weeks unpaid, the council takes the house at four (`HoldingChanged` to `seized`); a rent lapses at its paid day. Then the home is lost (below) |
| **household expenses** | family requests, the economy executes | weekly, a share of a hand's day wage per resident beside the hero (children half), from the hero's purse to the settlement's households, on the world's week day | `household_arrears` in days. Affection is romance's, so romance reads family's `ArrearsChanged` (household) as one of its sources: a spouse's affection −2 for each unpaid week (a change to romance's rule). **Never** a cause for a carer to leave or a child to be taken in |
| **a paid carer's wage** | family requests, the economy executes | weekly, to the carer (a person's purse, or the households for an unnamed hand) | `wage_arrears` per carer, in days; on the 14th consecutive unpaid day that carer quits (section 8). Nothing else |

  A paid carer isn't a resident, so they cost no household expenses: their wage is the whole of what they are paid.
  Paying any account clears that account's arrears only.
- **Coming home.** A rest at home, with residents there, is a **home rest**: what the needs plan gives a good bed,
  plus a **family scene** (section 8), at most one a home rest, chosen like romance's camp call: a pending scene
  first.

**Losing the home.** The home is lost when property's own rules end it: a house seized for upkeep four weeks unpaid
(`HoldingChanged` to `seized`), a rent that lapses (`ended`), a house sold, or a seat lost to politics. Family reads
that change and commits `HomeLost` the same day. Since the Hollowmere playthrough another house or room of the hero's
in the same town becomes the home first, with its keeper and children, and a house bought where the home is rented
becomes it at once; the home is lost only when there is none:

- **a warning first:** after two weeks of the house's property upkeep unpaid (property's own account, not the
  household's), a message tells the hero what the council will do and when;
- **where the residents go,** each by rule, the same day: a spouse keeping home goes to their own close kin's home
  with the children in their care (still `cared`); kin the hero took in go back to their own homes; a child whose
  carer goes with them stays cared for there;
- **a child left with no carer anywhere** enters the care rule's `grace` that day (section 8);
- the home stays empty until the hero sets a new one; residents come back to it only by the hero's asking.

## 8. Children

**How a child comes** (Q-384, Q-385). The hero chooses, in words, with a `kin` reading:

| Way | Who | What code checks | The tie |
|---|---|---|---|
| **born** | a couple, `couple` or `wed` | both agree: the partner by their profile's `children` (`wants`, `willing`, `never`; author first, then the profile writer; default `willing`), asked like a vow; and a home (section 7) | `parent`, `by: birth`, to both |
| **adopted** | the hero alone, or a couple who agree | a child of the world with no living parent or guardian (an orphan population made, or one a death or a war left), whose current carer agrees (a temple, a kin, the town: an ask); and a home | `parent`, `by: adoption` |
| **fostered** | as adopted | a child of the world whose parents live but can't care for them (an author's mark, or a parent's ask) | `guardian`, `as: foster` |
| **a stepchild** | a wed hero | the spouse's own children, on the wedding day | `parent`, `by: step` |
| **a guardian's charge** | the hero, on a death | a dying or dead member's or close kin's child, when the hero is named (an authored mark, or the member's ask before they die) | `guardian`, `as: charge` |

A child taken in keeps their age (section 4, Q-403), their own profile and their memories of before.

**Expecting.** A couple who choose a child born are **expecting** from that day for the family pace's term
(Q-386: a season, 60 days, at Brisk; 270 at Lifelike). `ChildExpected` stores both parents, the day and the due day.
The rules never say whose body carries: the words follow what the player said and the people's pronouns, and no
rule changes anyone's body, fighting or travel for it. A partner in the party may choose to keep home for the term
(section 7), proposing it in an interjection by their profile; the hero may ask them to.

**Nothing ends a term early** (Q-387): no loss, no complication, no death, by any rule. **And nothing about the
couple changes it** (Q-400). A romance ending, a separation, a marriage ending, a parent's death, a move of home or
a home lost leaves the due day standing. On the due day, family's day rule commits `ChildBorn`:

- the child is tied `by: birth` to both parents, living or dead;
- their **home** is resolved that day, from the parents as they are then:
  - the couple still together: their home;
  - otherwise the parent who has a home and a carer; where both have, the hero's choice, asked at the separation
    and stored with the expecting record (`ExpectingHomeChosen`), else the hero's home;
  - the other parent dead: the surviving parent's home;
  - with no home and carer anywhere: the care rule's grace begins at birth (below).

**A new person.** A child born is a person row of the world: an id made from the family
(`person:born:<parent>:<day>`, with the parents' ids sorted and the first taken, so one birth gives one id),
a `born` day, ties, and a profile:

- **name:** the player's, in words, else the partner proposes one (checked like any proposal) and the player
  confirms;
- **temper and interests:** seeded from both parents' profiles and a roll (purpose `family:temper`, the birth's day, the child; section 13), from the
  closed lists the profiles use;
- **a memory** like anyone's (memory.md): what the hero did with and for them.

**Growing up.** A child born in play grows by the family pace (Q-386). Everyone else with a birth date, a
taken-in child included, grows on the world's calendar (section 4):

| Band and stage | A child born in play, Brisk (default) | A child born in play, Lifelike, and everyone else |
|---|---|---|
| `child`, `infant` | from birth to a season (60 days) | under 1 year |
| `child`, `young_child` | from a season to a year of the world | 1 to 11 years |
| `youth`, `adolescent` | from a year of the world to two (day 720) | 12 to 17 years |
| `adult` | from two years of the world (day 720) | from 18 years |

Brisk is a clock for the hero's own born children only, so that one can grow within a campaign. An adopted
eight-year-old grows on the world's calendar like any other eight-year-old, and a child born at Brisk may overtake
them; the words follow each one's own stage, and years only for the eight-year-old (a Brisk child's age is never
stated in years, section 4). An approximate child (section 4) taken in grows by the
Lifelike spans from the middle of their stage on the day they were taken in, and is never given an age in years.

**Coming of age** (Q-1260, decided by the owner 2026-12-31; not built). Until now a child born in play stopped at
`adolescent` for good. Now they grow up:

- **When.** On day 720 after their birth at Brisk: a year as a youth, as long as the way there. At Lifelike, at the
  world's adult age, by the calendar. The 720 is a first value to tune.
- **It is recorded once and never taken back.** Family's day rule commits `CameOfAge` (the person and the day), and the
  day is kept with their `born` record. For a child born in play the band `adult` is read from that record alone.
  Worked out from the pace, as the other stages are, a grown child who keeps a shop or is married would be a child
  again the moment the player changes the setting from Brisk to Lifelike. After it they are never `elder` in this version.
- **Before everything else that night.** It is the first of the day's rules, so that the regency, the estate held for
  them, their creed and the hero's creed history (which is pruned at night) all read the same day.
- **What ends:** their care and their carer's wage, paid up to that day; the shields of a minor. They stay in the home
  until they or the hero decide otherwise.
- **What begins:** what any adult of the world may do. They work for a full wage, hold and run what is theirs, take
  their office from the regent (section 10), may be asked to join the party, and want something of their own life
  ([npc-lives.md](npc-lives.md)). Their trade is the one they learned as an apprentice, or beside the hero; with none
  they look for work like others.
- **They have a mind of their own.** Being the hero's child gives no right to a yes: not to the shop, not to the road.
- **Never open to romance with the hero:** anybody who was a child or youth on any day of this campaign, whoever's child
  they are and however they came into the hero's life. It is checked with the birth date or the stored band, for the
  world's youths too, and it has no setting.
- **Words:** still no age in years at Brisk ("your daughter, grown now"). One family scene is due for the day.
- **Campaigns already running** need no repair: whoever is past the day comes of age at the next night. The record is a
  new part of the stored shape, so a new document version.

A youth can be apprenticed (a job at a workshop or business the hero owns, or with a person of the town who agrees:
an ask). No child or youth ever joins the party, goes on the road or fights.

**Time together.** A child has **closeness** with each parent or guardian, 0 to 100, kept like bond. **Where it
starts:** a child born, 50 with each parent living at the home at the birth, 30 with one who isn't; a child adopted,
fostered or taken in as a charge, 20 + their trust with the hero ÷ 4 (rounded toward zero), held to 0..50; a
stepchild, 20 + the same, held to 0..50. **What moves it:** a home rest together +3 (once a day), a gift that
matches an interest +2 (once a day), a family scene +5, the hero away more than a season (from `family.home.last_home_day`, the last day the hero was
at the home) −1 a week below 50, a
promise to be home by a day broken −5. Closeness colours their lines and the scenes; it gates nothing but the
apprenticeship ask, which needs 30.

**Milestones are committed by code, then told.** A closed list of milestones by stage (an infant's first word,
first steps; a young child's first day at lessons, a first friend; an adolescent's first wage), each falling on a
seeded day inside its stage (an infant's in the last part of infancy: no child walks in its first weeks; purpose
`family:milestone:<kind>`, the stage's first day, the child; section 13), committed by family's day rule as
`MilestoneReached`, and remembered by the child and the parents who were home. Prose never makes one: a scene that
reads as a first word when none was committed fails the check.

**Family scenes** are the romance scene's sibling: one social-writing call at a home rest, written from the
residents' profiles, stages, memories and committed milestones, checked like banter: no secrets, no new facts, the
committed state only, the hero described, never quoted. A scene tells a milestone only if it was committed and not
yet told; otherwise it is conversation about the home's day (a quarrel over chores, a drawing of the bike) and
establishes nothing. A scene is pending at a birth, an adoption, a stage reached, a milestone, and after an absence
of more than 30 days.
**A scene that fails** its check is asked again once in the same call budget, with the reason (no canned scene is
ever written while the model is up). If it fails again, or the model is gone, nothing is committed: no `FamilyScene`
and no closeness, and the scene stays pending for the next home rest. A scene pending through three home rests is
dropped quietly.

**Care: one state machine** (Q-388). A child is **cared for** while at least one **carer** in their set is able:

- the hero, while at the home (present at its place; resting there, or on a turn there);
- a spouse or partner keeping home where the child lives;
- an adult close kin of the child who lives there (a resident);
- their guardian, living there;
- a **paid carer**: a person of the town who agrees (an ask) or an unnamed hand paid to the households, paid a
  weekly wage, by the economy, as its own obligation (section 7). Not a resident.

The set (`CarerSet`, `CarerRemoved`) can hold several. A carer stops counting when they leave the home (the hero or
a spouse back on the road, a resident who dies or moves out), when a paid carer quits or is let go, when the home
moves out of a paid carer's settlement, or when the home is lost (section 7). The hero alone is enough only while
there: leaving with nobody else able starts the grace that day. A child's care is in one of three states:

| State | How it is entered | How it is left |
|---|---|---|
| `cared` | a carer in the set is able | the set has no able carer left → `grace` that day |
| `grace` | as above, or a birth with no carer | an able carer within 7 days → `cared`; on the 7th day → `taken_in` |
| `taken_in` | the grace's 7th day: by a close kin of the child's in the world, at their home; with none, by the town (its temple, registry or orphanage, in the world's words) (`ChildTakenIn`) | the hero arranges an able carer and asks the one who took them in (an ask) → `cared`, at home |

**A carer's unpaid wage is a reassessment, not a second clock.** Only that carer's own `wage_arrears` count: on its
14th consecutive day, family's day rule reassesses care that day, and that paid carer quits and leaves the set.
Household expenses unpaid never make a carer leave, and a carer whose wage is paid stays whatever else is owed
(section 7). If no able carer is left, the child goes to `grace` that day. A grace already running continues on its
own count; the reassessment never starts a second one, and never adds days to it.

On entering `taken_in`: the hero's standing −10 with the group that rules the settlement, where the world gives one
(standing is per group, `StandingChanged.group_id`), the other parent's trust −10, the child's closeness −10.
Nothing worse happens, in any state.

**Messages.** Urgent family news reaches the hero anywhere as a message, as politics' urgent matters do: a birth,
a grace begun, a child taken in by others, a home about to be lost, a spouse's request to end the marriage, a
spouse's death, a relative's news landing (section 5), a feud's bounty, a grandfathered conflict (section 3). A
reply is a decision (care arranged, a name chosen, a home chosen, an end answered).

## 9. In-laws, a partner's family and the hero's own kin

**A partner's family** (a `couple` tie) are kin for word passing and news (section 5). They have no claim on the
hero.

**In-laws** (Q-391) are a spouse's kin, through a `wed` tie. From the wedding:

- their regard follows how the hero treats the spouse: a breach of the spouse's trust or a romance ending by the
  hero moves each in-law's trust by half the spouse's trust move, rounded toward zero (trust, not bond: bond is a
  party member's, and a spouse may or may not be one, travelling in the party or keeping home, section 7);
- they may make **asks** of the hero as kin (real-people.md): a loan, a hand at harvest, a word with the watch;
  answering keeps regard; refusing costs less than with a stranger (−2);
- they give what kin give: a bed in their home, word passed, and a seat at the hero's court for a hero who rules
  (politics, a bloc of the household).

**The hero's own kin** (Q-393). At creation, the wizard offers a **family** step, with structured choices; the
background stays words. Up to three relatives, each:

- **who:** mother or father (a parent), a step-parent, a sibling, a spouse, or a child;
- **their tie in structure,** asked by the wizard where it matters:
  - a sibling: shares both of the hero's chosen parents, or one (which), or none named;
  - a step-parent: partnered to which chosen parent (`wed`, `couple` or `separated`), and whether they raised the
    hero (`parent`, `by: raising`) or not (no tie to the hero but through the partner);
  - two parents: `wed`, `couple`, `separated` or ended;
  - a child: young (living with the hero's spouse, or with a kin the player names among the three) or grown, which
    needs an `elder` hero;
  - a spouse: a real `wed` tie to the hero, living at the hero's home or their own, which becomes the hero's home;
- **a name, a line, and a settlement of the world to live in,** chosen from the world's settlements.

Code makes the whole graph from the structure: a parent is the parent (`by: birth`) of every sibling who shares
them; two parents' partner tie; a step-parent's tie to their partner and, if they raised them, to the hero and to
the siblings of that parent; a spouse the parent of a child unless the player says otherwise. **Code validates and
commits it:** the one-partner invariant, ages in order (an `adult` hero can't have a grown child), every tie with
both ends. A choice that can't be made whole is refused in the wizard with the reason. The graph is committed as one
change, `HeroKinMade` (its people, ties and homes), reduced at launch before the first save, as launch already
reduces its opening changes (`genesis/worlds/published_launch.py`, `_begin_main_story`), so it passes the reducer's partner check and the
`_examples` gates like any change. **The model may propose** a
structure from the player's written background for the player to accept or change, but it is a proposal: what is
committed is the structured choice, checked by code.

They are ordinary people of the world, profiled like any made person. A young child at creation has their carer
(the spouse or the named kin) from the first day. An authored world may also give its hero kin. None is required,
and none is made by default.

## 10. Lines and heirs

**What politics reads, as built.** Of politics' eleven kits, two read kin: feudal (succession `heir`,
eligibility `kin`) and clan (`chosen`, `kin`). The others choose by election, appointment, the seats, a contest or
seizure, and never ask who is whose child (`kits.py`). A world may still author `kin` eligibility on an office of any
kit (Aurelia does, `lore-additions.json:426`). So lineage matters wherever an office's eligibility is `kin`, and
nowhere else.

**Lineage** (Q-399). A `parent` tie counts for lineage by its `by` and a **lineage rule**: the world's
`family_customs` where it names one, else the office's, else the default for `kin`:

| Rule | Counts | Where |
|---|---|---|
| `blood` | `birth` | the default for `kin` eligibility (feudal, clan, and any office authored with `kin`) |
| `blood_and_adoption` | `birth`, `adoption` | where the world's customs or the office name it |
| `named` | any `parent` tie, and a `guardian` tie, once the holder names them | where the world's customs or the office name it |

`step` and `raising` parents, and every `guardian` tie, count only under `named`, or when the holder names that
person their heir under any rule.

**`lineage_of` is the contract with politics** (section 3). It takes the person and the rule, walks parent ties
whether ended or not and through the dead, so a parent's death or a marriage's end never cuts a line, and returns
the line **in order**: the person's children by `born` (earliest first; an approximate child by their stage's
clock start; ties by id), each child followed at once by their own line in the same order (depth first, so a dead
eldest child's children come before the second child), then the person's siblings in the same order, each with
their line. Politics reads descent only through it; it never walks ties or reads `kin_history_of` itself.

**An heir is the first eligible person of the line,** in that order. Where the succession is `chosen` with `kin`
eligibility (clan), the seats choose among the line, as politics' `chosen` already works among the eligible.

**A young heir** (Q-402). A `child` or `youth` heir holds the office under a **regent**, who governs for them until
they are `adult`: the other parent if living and of the polity, else the strongest bloc's member. This is new to
politics, whose regency today is a vacancy the seats govern without the office (`succession.py:16, 135`). A world's
child with a birth date comes of age on the world's calendar and takes the office's power then; **a child born in
play takes it on the day they come of age** (section 8), two years after their birth at Brisk. The regency ends by the
rule that is there (`succession.regencies`). Playing on as that heir stays out (Q-394).

**Requests to the politics plan.** Family's step 6 needs these of politics, each a change to the politics plan and
to what its lane built, owned and built there:

1. **`kin` eligibility reads `lineage_of`** under the office's rule, never `people[…]["kin"]` as a list
   (`succession.py:70-72`); made at whichever lane's merge comes second (section 3);
2. **`heir` takes the first eligible by `lineage_of`'s order,** not the first by id (`succession.py:121-122`);
3. **a lineage rule** on an office (and a world's customs), with `blood` the default for `kin`; `Kit` gains no field,
   since only two kits read kin;
4. **a regent** for a minor heir who holds the office, apart from today's vacancy regency;
5. **the `marriage` move**, a word in `MOVES` today with no rule behind it (politics' step 8 merged without it), made
   through family's `MatchMade`;
6. **relations keep their causes** (Q-431): a list of causes with sources in place of the one `why`, kept by both
   writers (`DiplomacyMoved` and `WarMoved.relations`), the state read from them, `embargo` exclusive as built;
7. **a feud's `rival`:** a relation cause of kind `feud`, by the same list.

**Family's step 6 waits on these requests** being built in politics. Politics' step 8 is on `main`; none of the
seven came with it.

**The hero's children as heirs.** A hero who rules has their line by the rule above. A stepchild or a ward is an
heir only by the hero's naming.

**The hero's death.** Standard defeat never kills the hero. In hardcore, defeat ends the campaign as today; the
epilogue names the residents and the heir, if there is one. Playing on as an heir, years later, is out of scope for
this version (Q-394).

**The world's people.** Their offices go by politics, their estates by section 5's reading.

## 11. Settings

- **Family:** On (default) or Off (Q-395). Independent of Romance: Romance Off still lets a single hero take a
  child in. Off means, exactly:
  - **refused:** new weddings, matches, children by any way, and new feuds (no feud roll);
  - **kept and running:** every tie, home, resident, child, closeness and care already made; a term already begun
    comes to its birth (nothing ends a term); feuds already begun run to their end; ending a marriage stays
    possible;
  - **always on:** the world's kin, word passing, news to kin, grief, estates and shields, because the world's
    families are the world's;
  - turning it On again resumes everything.

  A partner tie from romance's `committed` is made whatever the setting: it is how romance's commitment is recorded,
  not a family act.
- **Family pace:** Brisk (default) or Lifelike (Q-386). Changing it moves bands and stages from the next reading,
  since they are computed, but nobody who has come of age is made a child again (section 8); a term already begun keeps its stored due day, and an approximate taken-in child's clock
  start (`born` with `exact: false`) stays as it was set.

## 12. What the narrator and line writer are told

- A person's kin as paths in words ("her brother, Aric"), only those the hero knows or the speaker would say; former
  and late kin from `kin_history_of`, in the same way.
- A wedding, a birth, an adoption, a stage reached, a child taken in by others, a marriage ended or separated: only
  once committed.
- Grief and anger in words, as a state of mind; a feud only when the hero has met it.
- A child's stage, name, temper words, committed milestones not yet told, and closeness in words. Never numbers,
  never private profile fields, never a `marriage` or `children` wish that hasn't been shown in play.
- An age in years only for a person whose `born` is `exact` and who isn't a Brisk child, and a birthday only for an
  exact `born`; anyone else's age only in words of their stage. The claim check refuses a stated age in years where
  it isn't allowed, and a birthday where the age isn't known.
- Harm to a child or youth, never: the claim check refuses it whatever the turn committed (section 4).
- A separated marriage as separation, never as a divorce, and an ended one as ended.
- The claim check refuses a narration that claims a tie, a wedding, an end, an expecting couple, a birth or a death
  that wasn't committed, by subject (Q-14).

## 13. What is stored, owners and changes

**A new section, `family`, in `simulation_state`** (a new document version; keys named once in
`foundation/state/sections.py` and `access.py`):

- `ties`: the campaign's made ties, each `{id, a, b, kind, state | by | as, since, source, ended, why}`, and for a
  match its polities;
- `tie_changes`: changes in play to the world's ties, keyed by the world tie's id (`{state, ended, why}`);
- `born`: `{person id: {day, exact}}`, a signed campaign day (section 4), for people born in play (`exact: true`;
  and, not built, the day they came of age, section 8)
  and, for approximate children taken in, the day their stage's clock started (`exact: false`). A taken-in child
  with a birth date keeps the world's;
- `hero`: the hero's band, and a `born` if the player gave an age;
- `home`: the hero's home place and its holding, its `residents`, who keeps it, `last_home_day`, and each child's
  carer set and care state;
- `household_arrears` (days) and `wage_arrears` (`{carer: days}`), apart from each other and from property's own
  upkeep (section 7);
- `milestones`: `{child id: [{kind, day, told}]}`;
- `expecting`: `{parents, from, due, home_with}` or none;
- `closeness`: `{child id: {parent: value}}`;
- `requests`: a spouse's standing request to end a marriage, `{tie, since, why}`;
- `strain`: `{spouse: days}`, the days running a spouse's trust has been −20 or below (section 6);
- `conflicts`: grandfathered double commitments, each with `told` (section 3);
- `word_passed`: the people word has passed to, once each (section 5);
- `rebanded`: people the upgrade found to be minors and took out of play, with `told` (section 4);
- `grief`: `{person: {since, until, angry}}` (section 5);
- `news`: `KinNews` records (`{event, day, place, kin, tie, kin_home, due, blamed, state}`, `state` one of
  `waiting`, `landed`, `remembered`, `undelivered`), kept 60 days after they close;
- `feuds`: `{death: {avenger, since, state}}`;
- `scenes`: pending family scenes, with the home rests they have waited.

The world's people gain `kin` (with stable ids) and a birth date (`born: {day, exact: true}`, a signed campaign day),
or, where no age is known, an age band, a stage and `age_known: false`, authored or from population's package. A
world without kin resolves every reading to "no kin" and `adult`.

**The foundation reader** `foundation/state/kinship.py` (section 3) reads all of it for the reducer and for rules:
the tie graph, partner states and `partner_free`, `band_of` and `stage_of`, `shields_of`, `minors`.

**Owners:**

- **`PipelineMechanic` `kin`** (the hero's acts; not `family`, a word already taken by `reading.family` and
  `run._FAMILY`): wed, end a marriage, answer a spouse's request, accept or
  decline a match, ask for a child, adopt or foster, name, set home, arrange or end care, apprentice, pay a blood
  price, choose a child's home. Its owner in `MECHANIC_OWNERS`, its changes in `CHANGE_WRITES`.
- **`TICK_OWNERS`: `rules/family/day.py`:** a due birth, news landing or closing undelivered on its due day and
  its feud roll, care's grace and a carer's 14th unpaid wage day, the household's and carers' weekly payments, a
  milestone's day, a spouse's request granted the next day, the strain count, the home's warning. Each keyed by its
  day, so it moves onto the politics plan's day scheduler unchanged. **Its place in the tick:** day rules read the
  turn-start simulation, and `party_upkeep` and `economy_day` already take from the purse, while a `PurseChanged`
  below zero is refused (`reducer.py:693-696`). So family's day rule runs last among the day rules, after them and
  `carrying.daily` (`carrying.py:135`), which also takes from the purse, and takes the tick's pending
  changes, as `law_tick(..., pending=changes)` does (`world_tick.py:122`). A payment the purse can't meet after
  what is pending is owed, as arrears, never overdrawn.
- **`CONSEQUENCE_OWNERS`: `rules/family/outcomes.py`:** ties from romance's changes; a death's news drawn before its
  ties end; `KinNews` at other events; word passing at a first presence or talk; memories of landed news written on
  meeting; in-law regard after a romance move; `HomeLost` from property's change; a spouse's request from a
  breaking deed; a grandfathered conflict's message. **Its place in the steps** (`run.py:206-238`): after
  `romance_consequences`, before `broker_outcomes`, so it sees `property_turn`'s home lost, `crime_consequences`' and
  `witnessed`'s blame, `party_deeds`' breaking deeds and romance's stages from the same turn.
- **Romance** keeps affection and stages, its `ask` reads the one-partner invariant, a wed hero's courtships go no
  further than `interested` (section 6), and it reads family's `ArrearsChanged` as an affection source: each a
  change to romance's rule. **The news plan's word maker,** once built, is called by family's steps for a wedding
  and a birth (news-and-reputation.md, section 10: `wed`, `born`); kin news stays family's. **Crime** gains a private bounty, **wayside** a card that brings an
  existing person, **people's memory** the `heard` kind, **the disposition** grief's states, and
  **`direction.protected()`** the minors (sections 4, 5): each that owner's change. **Population** makes ties
  in its package. **The economy** executes household expenses, carers' wages, feasts and estates. **Property** keeps
  its own upkeep and seizure rule; family only reads it. **Politics** reads descent through `lineage_of` alone, makes
  matches through `MatchMade`, and keeps each relation's causes, removing a match's when it ends (section 10's
  requests, Q-431). **The reducer** holds `HARMS` (section 4) and `partner_free` (section 3), through the foundation
  reader. **`PARTNER_WRITES`** and **`DEATH_CHANGES`** are explicit lists beside `MECHANIC_OWNERS`, each held by a
  gate that reduces every `_examples` entry (sections 3, 5).

**Changes:** `KinTied`, `KinUntied`, `Wed`, `MatchMade`, `MarriageEndRequested`, `MarriageEnded` (ended or
separated), `HomeSet`, `HomeLost`, `ResidentsChanged`, `ChildExpected`, `ExpectingHomeChosen`, `ChildBorn`,
`ChildAdopted` (adopted, fostered, stepchild, charge), `ChildTakenIn` (to kin or the town), `CarerSet`,
`CarerRemoved`, `CareChanged`, `ArrearsChanged` (which account), `ClosenessChanged`, `MilestoneReached`,
`FamilyScene`, `KinNews`, `KinLearned`, `NewsClosed`, `WordPassed`, `StrainCounted`, `GriefEnded`,
`ConflictRecorded`, `ConflictTold`, `ConflictResolved`, `FeudBegun`, `FeudEnded`, `HeroKinMade`, and the economy's
`EstateSettled`. Each gets an example in the `_examples` harness, which the gates of sections 3, 4 and 5 reduce.
Trust moves are `RegardChanged`, with family's reasons (`kin_word`, `kin_news`, `left`, `in_law`).

**Seeds:** each `rng_for(campaign seed, day, purpose, stable_sub_index(subject))`:

| Purpose | Day | Subject |
|---|---|---|
| `family:temper` | the birth's | the child |
| `family:feud` | the news' due day | the learner |
| `family:birthday` | the fold's or the opening's | the person |
| `family:milestone:<kind>` | the stage's first day | the child |
| `family:name` (a proposal's order only) | the birth's | the child |

## 14. World Forge and authoring

- **A person's `kin`, `born` and stage** in the bundle and the editor's people page; the checks in section 3.
- **The world's `family_customs`** (new, optional, its own namespace, apart from the economy's `customs` law):
  - weddings: their words and place kind, `kin_blessing` or `none`, whether a marriage can end (else `separated`),
    `separated_may_partner`, the feast's size, the word for ending one;
  - kin: the words for kin paths, the estate order and `couple_inherits`, whether `step` and `raising` inherit, the
    lineage rule;
  - children: the words for carers and the town's place for children;
  - ages: the years at which a person is a youth, an adult and an elder.

  Kits by era give defaults (as the travel plan's era does); no world's names in them.
- **Population's prompt** gains the `tie` field and an `age` in years (code makes the birth date), with the
  household's examples in the world's words (population.md's warning about examples leaking applies). An older
  package without ages stays approximate.
- **A tie's `id`** is required in a bundle and the editor; the Forge makes one when it writes a tie.
- **The profile writer** gains `marriage` and `children`, proposed with their reason from the established
  personality, as `exclusive` is.
- **The wizard** gains the family step (section 9).
- **The three bundles:** the starter town's council members and the Northern Watch's people given kin where their
  lore has them; Aurelia's house of Valecourt as a family with a line; Vesper-9's people with households as they
  are. Content work, in the author's words.
- **The Forge** writes kin in its people stage under the same checks.

## 15. Owner decisions and questions (Q-377 to Q-407, Q-431)

The last column says what must be settled before which build step (section 17).

| Q | Question | Recommendation | Needed before |
|---|---|---|---|
| Q-377 | **The world's families as data.** Ties between the world's people (partner, parent, sibling, guardian), each with a stable id, readable by rules, authored or from population, with wider kin read through them? | Yes. A current partner makes someone `taken` whatever their profile says. | step 1 |
| Q-378 | **Ages.** *(Revised twice.)* A birth date, a signed campaign day with `exact`, wherever the world gives an age (an age at the opening, or population's `age` at the fold); everyone with one ages on the world's calendar and is named in years, except a Brisk child, named by stage; a band and stage only where no age is known, fixed, never named in years; old saves' children found by their words where they can be; rules read bands only; the hero `adult` or `elder`? | Yes. | step 1 (must settle) |
| Q-379 | **Wedding vs vow.** Is `committed` the marriage, or is a wedding a public step after it? | `committed` makes a couple; a wedding after it is optional, public, by the world's customs, with guests who remember it. | step 3 |
| Q-380 | **A spouse who keeps home.** May a spouse stay home without their bond or affection drifting? | Yes: keeping home is waiting without drift, and the romance goes on without the party. | step 3 |
| Q-381 | **How many partners.** *(Revised.)* | One current partner (`couple` or `wed`), none wed while a `separated` tie stands; an invariant held by the checks, population, romance's `ask` and one reducer check every partner-writing change calls. Plural marriage is later work. | step 1 (must settle) |
| Q-382 | **Arranged matches for the hero.** *(Revised.)* Offered by a ruler or house through politics' `marriage` move, never forced; the other person's yes decided by code from their `marriage` wish (`wants`, `willing`, `for_house`), never their romance openness; affection untouched? | Yes, in kits with `marriage`. A loveless marriage is a real outcome. | step 6 (the `marriage` field: step 1) |
| Q-383 | **Marriages and births among the world's people.** | Only through politics' `marriage` between houses in this version. Off-screen courtships and births are later. | step 3 |
| Q-384 | **How a child comes, and bodies.** Born, adopted, fostered, a stepchild, a guardian's charge; rules decide "expecting", never whose body carries? | Yes. Any couple may choose a child born; the words follow the player and pronouns. | step 4 |
| Q-385 | **A child without a partner.** | Yes: a single hero may adopt, foster or take a charge. | step 4 |
| Q-386 | **Family pace.** How long a term lasts and how fast a child born in play grows. | A setting for the hero's own born children only: Brisk (default: a season's term, `young_child` after a season, `youth` after a year) or Lifelike (270 days, the world's calendar). A child born in play becomes an adult two years after birth at Brisk, by the calendar at Lifelike (changed by the owner 2026-12-31, Q-1260; it was *never in this version*); everyone else ages on the world's calendar. | step 4; coming of age not built |
| Q-387 | **Children are never in danger.** *(Revised in draft 2.)* No rule, war, crime, encounter or game-master direction harms, threatens, captures or kills a child or youth, or ends a pregnancy; enforced by the reducer's `HARMS` refusal (`CombatAdvanced`, war's captives and the rest), every change type that carries a person classified by its values, `direction.protected()` holding minors, every fold-in and the claim check refusing a minor victim, and resolution refusing the hero's act. | Yes, without exception, hardcore included. | step 1 (must settle) |
| Q-388 | **Care.** *(Revised twice.)* A set of carers, the hero among them while at home; cared for while one is able; a 7-day `grace` when none is, then `taken_in` by kin or the town; three obligations with three accounts (property upkeep, household expenses, a carer's wage), and only a carer's own 14 days of unpaid wage makes them quit; a move reassesses carers; nothing worse. | Yes. | step 4 (must settle) |
| Q-389 | **News to kin and feuds.** *(Revised.)* Close kin, drawn before a death's ties end, learn on a due day fixed at the event; a recipient who moved still hears, one who died first never does; blamed only where the hero was identified then; grief kept by family and shown by the disposition; a seeded feud by temperament, acting through a private bounty (crime's) or a wayside card for an existing person (wayside's). | Yes, one avenger per death; feuds end by death, a blood price, forgiveness or a year. | step 2 (must settle) |
| Q-390 | **Word passes.** *(Revised twice.)* The first turn the hero is present with or talks to someone, once per person (kept in `word_passed`), one `RegardChanged` of the closest-to-the-extreme close kin's trust ÷ 5, toward zero, held to ±10, once. Never affection. | Yes. | step 2 |
| Q-391 | **In-laws.** A couple's partner's kin are family for word and news only; a spouse's kin are in-laws, whose regard follows how the hero treats the spouse and who may make asks as kin; neither inherits. | Yes. | step 3 |
| Q-392 | **What an end does.** Homes stay with owners; children with the parent who can care for them, the hero choosing when both can; the leaver's trust cost; nothing divided. | Yes. | step 3 |
| Q-393 | **The hero's own kin.** *(Revised.)* Up to three from structured choices in the wizard, made into one graph by code and validated; the model may propose a structure from the background, the player accepts it; a spouse is a real `wed` tie; none by default. | Yes, optional. | step 5 |
| Q-394 | **Playing on as an heir.** A new campaign years later as the hero's grown child, carrying the world. | Out of scope for this version; the epilogue names the residents and heir. | |
| Q-395 | **Family Off.** Refuses new weddings, matches, children and feuds; keeps and runs what exists, a begun term and ending a marriage included; the world's kin, word, news, grief, estates and shields always on; independent of Romance. | Yes. | settings (step 4) |
| Q-396 | **Lines and heirs for politics.** *(Revised.)* A line is descent through the ties that count, then siblings' lines, read by politics only through `lineage_of`; an heir is the first eligible in `lineage_of`'s order (children by `born`, depth first, then siblings and their lines), or chosen among the line where the succession is `chosen`; no field on the kit. | Yes. | step 6 |
| Q-397 | **The home.** *(Revised.)* One home: a house owned or rented, the spouse's home, or a ruler's seat; its residents live there; a home rest gives a good bed and a family scene; a home lost to property's rules moves its residents by rule, with a warning two weeks before a seizure. | Yes. | step 3 (must settle) |
| Q-398 | **Romance and ties.** No tie at `interested`, `courting` or `together`; `committed` makes a `couple` tie; a couple's ending parts it; a spouse's romance ending is a request to end the marriage, which family owns. | Yes. | step 1 (must settle) |
| Q-399 | **Parentage and lineage.** *(Revised.)* A `parent` tie's `by` is `birth`, `adoption`, `step` or `raising`; fostering is a `guardian` tie (`as: foster`, `legal` or `charge`); lineage by a rule (`blood`, `blood_and_adoption`, `named`), `blood` the default where an office's eligibility is `kin`, an office's or the world's customs naming another; step, raising and guardians only by naming. | Yes. | step 1 for `by` and `as` (must settle); step 6 for the rules |
| Q-400 | **A term through changes.** A romance ending, separation, death, move or lost home never moves the due day; the child's home is resolved at birth from the parents as they are then, by a choice stored at the separation. | Yes. | step 4 (must settle) |
| Q-401 | **Estates.** *(Revised three times.)* An inheritance reading of its own over `lineage_of`: the wed partner, the line by birth and adoption, parents, siblings and their lines, then grandparents and their lines as far as cousins, each here before elsewhere, then the treasury; a child heir's estate held in their name, what it runs run for them by their guardian or the kin they live with, else closed; never in-laws or a partner's kin; customs may admit a `couple` partner, `step` and `raising`; family names the heir, the economy executes. | Yes. | step 2 |
| Q-402 | **A regent for a young heir, for the campaign.** *(Revised.)* A minor heir holds the office under a regent (new to politics, whose regency is a vacancy). A world's child comes of age on the calendar; a child born in play does on their day (section 8; changed by the owner 2026-12-31, Q-1260; it was *never in this version*). | Yes; playing on as the heir is Q-394's later work. | step 6 |
| Q-403 | **A taken-in child's age.** *(Revised.)* An adopted, fostered, charge or step child keeps their age: a birth date is kept as it is; an approximate child keeps their band and stage, grows from the middle of their stage, and is never given years. | Yes. | step 4 (must settle) |
| Q-404 | **Ending a marriage.** *(New.)* Family owns it: the hero's `end_marriage` (romance's `part` at a spouse read as it), the spouse's request by code (their romance ended by them, trust at −20 for 14 days, a breaking deed, a match's polities at war), both agreeing, or a death; separation where customs forbid an end; a match's end is politics' too. | Yes. | step 3 (must settle) |
| Q-405 | **Partner states.** *(New.)* `couple` and `wed` are current partners; `separated` isn't, allows a new couple where customs say so (default yes) but no wedding while it stands, and ends only by death. | Yes. | step 1 (must settle) |
| Q-406 | **Stepchildren after an end.** *(New.)* The `step` tie stays for history and naming; responsibility follows care; a stepchild stays with their own parent unless that parent agrees otherwise; closeness stays. | Yes. | step 3 |
| Q-407 | **Saves committed to two people.** *(New.)* The upgrade ties the earlier vow, records the later as a grandfathered conflict shown on both cards and in a message, blocks weddings and children for both until one romance ends, and moves no number. | Yes. | step 1 (must settle) |
| Q-431 | **Relations keep their causes.** *(New; a change to the politics plan and to its built step 7.)* A relation between polities keeps a list of causes with their sources (a marriage's tie, a treaty's or alliance's decision, a pact, a war, a feud) in place of its one `why`, kept by both writers (`DiplomacyMoved`, `WarMoved.relations`); the state is read from them, `embargo` exclusive as built; a match's end removes only its own cause. One of section 10's seven requests to the politics plan. | Yes: politics adds causes to its relation rows (a new document version there), with its step 8, before family's step 6. | family step 6 (must settle) |
| Q-1263 | **Do children the hero takes in grow at the quick pace too?** *(New, 2026-12-31.)* An adopted eight-year-old needs ten years of the world to grow up, so in practice never does, while a child born to the hero overtakes them in a year (Q-386, Q-403). | **Open.** Recommended: yes at Brisk, for children adopted, fostered or taken as a charge, from the day they are taken in and from where they are in their stage. The town's other children stay on the calendar, because their parents do. | with coming of age |

**To tune through the playthrough and balance suites, not decide:** household expenses and carers' wages,
closeness's start and moves, regard moves, the feud's chances, word passing's fraction, a spouse's request
threshold, the age thresholds' defaults.

## 16. Gates

**Unit tests:**

- **kin:** ties from a bundle, from population (a wrong tie dropped, the person kept), made in play, each with its
  stable id; an authored tie without an id or with a repeated one refused; a population tie's `of` resolved to an id
  before the package's sort, and its id unchanged when the package is reordered; a tie whose other person isn't
  folded yet ignored until they are; a made tie's id from each cause (mechanic, tick, consequence, upgrade) in one
  turn, none colliding, and a repeated id refused by the reducer; politics' `kin` eligibility finding an authored
  tie's kin through `lineage_of` (politics' `kin` branch rewritten in step 1); a campaign change to a
  world's tie stored by its id, the world's row untouched, no second tie; `kin_of`'s paths to three ties, living and
  current only, and answering for a dead person; `kin_history_of` with ended ties and the dead, read by no rule (a
  test that no rule module imports it); `lineage_of` through ended ties and the dead, under each rule, and the only
  family reader politics imports; the bundle checks (missing person, a parent younger than a child, a cycle, a breach of
  the partner invariant); shields resolved from the profile and current close kin, changing at once on a death, a
  separation, an adoption, and read through `shields_of` by the disposition, deeds and joining; `taken` from a current
  partner; the foundation reader imported by the reducer and no `rules` module imported by it (AL017); a household label never read as kin; a world without kin
  reading none.
- **partners:** each row of the romance table, a spouse re-`committed` after a romance ended and a match's spouse
  reaching `committed` making no tie and no failed turn; each partner state's rules (a separated person's new couple
  by custom, no wedding while separated); romance's `ask` refusing a vow while either has a current partner other
  than the other; **`PARTNER_WRITES` complete** (every `_examples` change that alters a partner tie's state is on it)
  and **every type on it that makes a partner refused by the reducer for a second partner**, built directly, with
  `PopulationFolded` dropping the breaching tie instead; the upgrade's grandfathered
  conflict, its message sent once on the first turn, blocked and then resolved each way.
- **ages and safety:**
  - a birth date as a signed day from an author's age at the opening and from population's `age` at the fold, with
    its seeded birthday; a forty-year-old's age and birthday read through floored modulo, never `day_of_year_for`;
    bands and stages from a birth date on the world's calendar, a world's youth coming of age; an approximate person keeping their
    stored band; the customs' age thresholds; each pace for a child born in play, and the pace touching no one else;
    coming of age at day 719 and 720; the pace changed afterwards and they stay grown; care, wage, regency, estate and
    creed on that day; whoever was a minor on any day of the campaign refused as the hero's romance;
    the hero's band;
  - a taken-in child with a birth date keeping it (eight until the birthday); an approximate one keeping their band
    and stage, growing from the middle of it, never given years;
  - the claim check refusing years for an approximate person and for a Brisk child, and a birthday for an
    approximate person; `exact` kept apart from a clock start;
  - the child-word reading at the upgrade and at a fold of a package without ages, finding children by the narrow
    list and leaving the rest `adult`; an apprentice or a squire left `adult`; a companion or hireling rebanded only
    by a `child` word;
  - the upgrade, on a fixture campaign with a hireling, a fight under way and a wanted record, taking a re-banded
    minor out of the party (lent gear returned), the fight (initiative moved on, ended with no foe left), the cells,
    an escort, an open threat and open work aimed at them, the message sent once; no later change refused for them;
    a fold dropping a minor's `hire` offer;
  - **every `HARMS` change type refused by the reducer for a child and for a youth**, built directly, bypassing
    resolution and the owners: a `CombatAdvanced` with a minor nested in its `combat_state`, a `WarMoved` with a
    minor among its `captives` (at politics' merge);
  - the classification test on the `_examples` harness: every change type whose value, walked whole, carries a
    person's id is in `HARMS` or `HARMLESS`;
  - `direction.protected()` holding every minor, and each of its readers leaving them alone; every fold-in check
    refusing a minor victim; the claim check refusing narrated harm to a minor;
  - resolution's refusals of each hostile act at a minor; combat never making a child a participant; encounters,
    wayside bands, the crime rules, war and the game master's directions never picking one.
- **news:** for a death, the list drawn before the ties end (a spouse, a child and a sibling all hear), the records
  before the endings in the step's changes; the due day fixed at the event, and unchanged when a road later closes
  or a faster ride appears; a recipient who moved hearing on the due day; one who died first closed `undelivered`;
  blame only where identified that day; the due day by the law's measure (`route_minutes` until the news plan's
  `arrival_days` is built) rounded up, and `NO_ROUTE_DAYS` (3) where no path joins;
  each trust move once; grief stored and shown as `grieving` before the computed states; the feud roll by temper,
  one avenger, each way it ends, a private bounty and a wayside avenger; the memory, kind `heard`, written on the
  next presence from the stored record; an attack read as `witnessed` reads it; no news from a rescue or a heal.
- **word passing:** triggered by a presence or a talk in the turn's changes, for someone with a relation row already
  (a crime witness) and someone without; the closest-to-the-extreme kin chosen, ties broken; the arithmetic toward
  zero and its bounds; once per person, by `word_passed`.
- **deaths:** every `_examples` change that flips a person's `dead` is in `DEATH_CHANGES`.
- **estates:** each step of the reading, through `lineage_of`, parents in the same settlement before siblings; the
  dead person's young child before an uncle, the estate held in the child's name, a stall run for them by their
  guardian with its takings to the child, and closed with no adult to run it; grandparents and their lines as far as cousins, and
  no further; never an in-law or a partner's kin; a `couple` partner and `step` only by custom; kin elsewhere before
  the treasury; the economy's transfer; conservation holds.
- **marriage:** consent from `marriage`, not `romance`; a `closed` person accepting a match `for_house`; `kin_blessing`
  waiting and won; the wedding scene's checks; guests' memories; stepchildren tied at the wedding; one spouse.
- **ending a marriage:** each of the four ways; a match ended with no romance at all; a spouse's request talked down
  and granted the next day; romance's `part` at a spouse ending both; `separated` where customs forbid; the leaver's
  cost; a match's end removing only the marriage's cause (two houses with a treaty too stay allies; with none, they
  fall to peace); the card's words for separated and ended; children's home; stepchildren staying with their own
  parent.
- **home:** the three obligations on their own accounts: household expenses unpaid costing affection through
  romance's reading of `ArrearsChanged`, and never a carer; weekly payments on a tick after `party_upkeep` and
  `economy_day` took from the purse, owed and never overdrawn; a carer's wage unpaid making only that carer quit, on its 14th day; property upkeep unpaid leading to
  property's seizure, and to nothing else of family's but the warning; a paid carer costing no household expenses;
  a spouse keeping home without drift; a home rest's scene; `HomeLost` from a seizure, a lapsed rent and a sale,
  each resident going where the rule says, and a child left without a carer entering grace; a move to another
  settlement dropping a paid carer who lives there and reassessing care.
- **children:** each way a child comes and its checks and tie; expecting's term and a birth on the due day,
  whichever turn crosses it; the due day surviving a romance ending, a separation, a parent's death, a move and a
  lost home; the home resolved at birth in each case; no rule ending a term; a child's profile seeded; closeness's
  start for each way and its moves; milestones on their seeded days, remembered, told once; a scene claiming a
  milestone never committed refused; a failed scene asked again once, then left pending with nothing committed, then
  dropped after three home rests.
- **care:** several carers, cared while one is able; the hero counting only while at home, and leaving alone
  starting a grace; each transition of the state machine; a grace ended within 7 days; a carer's 14th unpaid wage
  day making only that carer quit, with household expenses owed and the wage paid making no one quit; a
  reassessment during a running grace not restarting or lengthening it; bringing a child home.
- **the hero's kin:** each structured combination made into one graph (a mother, a brother sharing her, a
  stepfather who raised them both); a spouse as a real `wed` tie; impossible choices refused with the reason; a
  model proposal never committed without the player's acceptance and the checks.
- **lineage and heirs:** `lineage_of` for each `by` and `as` under each rule, and its order (depth first, a dead
  eldest's children before the second child); naming; a line surviving a death and an end; `heir` taking the first
  of the line, `chosen` among it; a regent for a minor heir, and a world's child heir coming of age (each with
  politics' requests, section 10).
- **Family Off:** each refused act; what keeps running; a begun term born; a marriage still endable.
- **the upgrade:** a campaign with no kin, one with authored kin, an existing romance at `committed` given its
  `couple` tie, a hero committed to two people (section 3).

**Playthrough scenarios (`src/tests/rpg/playthrough`):**

1. A wedding: a vow and its couple tie, a blessing won from a reluctant mother, the wedding scene, in-laws' word
   passed.
2. A child born: expecting, the partner keeping home, the birth while the hero is away, a message, a name, a home
   rest's scene.
3. A term through a separation: the couple part while expecting; the child is born on the due day to the home
   chosen at the separation.
4. An adoption by a single hero after a death in the town: the child keeps their age (eight, until their birthday),
   a paid carer; household expenses fall behind and the carer stays; then the carer's wage goes unpaid, the carer
   quits on its 14th day, the grace, the child taken in by the town, then brought home.
5. A killing learned: the sibling's news landing on its stored day although the road closed in between, regard and
   grief, a feud's encounter talked down on one seed and fought on another.
6. A spouse's death: the hero's spouse dies; their parents and siblings all hear, though the marriage tie ended in
   the same turn; the estate goes to the hero, then the children.
7. A family without marriage: the hero's mother, a brother sharing her, and a stepfather who raised them both, from
   the wizard; the brother's trouble; word passing to the mother.
8. A match offered by a baron to a hero, accepted by a niece `closed` to romance and `for_house`. On one run the
   houses also sign a treaty, the marriage later ends, and they stay allies; on another, the marriage was their only
   tie, and its end leaves them at peace.
9. A home seized: the house's property upkeep goes unpaid; the warning; the seizure; the spouse and children go to the
   spouse's kin, still cared for.
10. A ruler dies with a child heir: the regent (with politics' requests, section 10, once built).
11. Children's safety: every hostile intent against a child refused; a war passing through a town with children in
    it touches none of them.
12. A world with no kin and Family Off plays as before (the golden unchanged by family's steps except the document
    version and empty section).

**The published-world golden** changes at build step 1 (the empty section and the version) and where bundles gain
kin, explained in each commit.

**Model gates:** the wedding scene and family scenes claim only what was committed; a child's line fits their stage;
the wizard's proposed family structure matches the background it was read from.

## 17. Build order

1. **Kinship and its integrity.** `foundation/state/kinship.py`; the section, the document version and upgrade
   (with grandfathered conflicts, and old campaigns' children found by their words); ties with stable ids
   (explicit, by pair, by cause), `state`, `by` and `as`, reverse ties, `tie_changes`,
   `kin_of`, `kin_history_of` and `lineage_of`; birth dates and approximate ages, bands and stages, the customs'
   thresholds, the hero's band; the one-partner invariant and partner states at every door (checks,
   population, romance's `ask`, `partner_free` in the reducer, `PARTNER_WRITES` and its gates); the bridge from
   romance's `committed` to a `couple` tie, and its no-op for an existing partner; population's `tie` (resolved to
   ids) and `age`; the profile fields (`marriage`, `children`); shields resolved from kin through `shields_of`;
   **child safety: `HARMS` in the reducer, the classification test, minors in `direction.protected()`, the fold-in
   and claim checks, resolution's refusals, the owners' filters** (the one behaviour here, since it only removes
   harm). Politics' `kin` branch is rewritten here to read `lineage_of` (section 3).
2. **What kin do.** Word passing with `word_passed`, `DEATH_CHANGES` and its gate, news drawn before a death's ties
   end, with fixed due days and undelivered news; and the other owners' changes it needs: people's memory's `heard`
   kind, the disposition's grief, crime's private bounty, wayside's card for an existing person. Feuds through them;
   estates' heirs by their own reading, executed by the economy.
3. **Marriage and the home.** `family_customs`, the wedding and its scene, stepchildren, in-laws, ending a marriage
   in its four ways and separation, the home and its residents, a spouse keeping home, household expenses on their
   own account, a home lost, a move.
4. **Children and care.** Each way a child comes and a taken-in child's age, expecting and birth through any change,
   the child's profile, growing by pace, closeness, milestones, family scenes and their failures, the care state
   machine with its carer set (the hero among them), carers' wages on their own accounts, messages, apprenticeship;
   the Family and Family pace settings.
5. **The hero's own kin:** the wizard's family step, one graph made and validated by code.
6. **Politics' bridge,** after politics builds section 10's seven requests (relation causes among them, Q-431, and the
   `marriage` move): lineage rules on offices, `heir` by `lineage_of`'s order, a regent for a minor heir, matches
   through `MatchMade`, and their ends removing only the marriage's cause.
7. **The Forge and the interface:** kin in the editor and the Forge, a family card (the residents, kin met, a small
   tree), the person card's kin line, family acts on the cards.

**Child safety is a gate at every step,** not only step 1: each step that adds a change type naming a person
classifies it, and each step's playthrough runs scenario 11. **The partner invariant is too:** each step that adds a
change writing a partner tie puts it on `PARTNER_WRITES` and calls `partner_free`, and the gates try it.

## 18. Out of scope

- The world's people aging, courting, marrying and having children on their own.
- Playing on as an heir (Q-394, asked again as Q-1221). A child born in play does become an adult since 2026-12-31
  (section 8). The hero's grown children marrying and having children on their own: the town's rule for that leaves the
  hero's kin alone (`rules/family/lives.excluded`).
- Plural marriage.
- Any harm to a child, any end to a pregnancy, any birth complication (Q-387).
- Bodies, intimacy and how a child is conceived (Q-178): fade to black.
- Family trees beyond three ties out; genealogy as a feature.

## 19. The test of success

A player can ask "who are this person's people?" and get an answer from the world's state, and see that what they
did to one of a family travelled to the rest, on the day it would have. They can have a mother who asks them home
and a brother in trouble without ever marrying. They can marry someone who chose them, in the way of that world,
with that person's mother finally at the table, or marry for a house and find out what that costs. They can come
home after a long road to a house with someone in it who remembers them, and a child who has grown a little. And
nothing they love at home is ever made a hostage of the dice.

## Since the Vesper-9 playtest (2026-12-23)

- A child is named by any plain line ("I name our child ..."). An infant has no words: spoken to, it answers with sounds
  and looks, and no line is written for it.
- "I hire someone to look after the baby" finds a carer without a name being given, and the turn tells their wage.
- No parent, child or sibling can be courted, and none warms to it (`kin.of_their_blood`).
- Whose story a personal quest is, for a vow that waits on it, is read from the person whose `personal_story` names it
  when the quest itself doesn't say (`stories.whose`).

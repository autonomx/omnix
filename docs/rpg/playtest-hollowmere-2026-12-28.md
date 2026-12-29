# Playtest: The Tithe of Hollowmere (2026-12-28 and 29)

An engineering playtest of a world the World Forge wrote, asked for by the owner: the main quest, the smaller ones, and
every system of the game, with a marriage, a child and a political office among them. It was played the way
[Vesper-9](playtest-vesper-9-2026-12-22.md) was: lines typed as a player types them, sent the way the play screen sends
them (the streamed route), on a copy of the world in a scratch database, with every model call on Claude Haiku at low effort through
the Claude CLI. Whatever broke was fixed as it came up. The owner's own world and campaign were not touched. It does not
replace the owner's playtest (RQ-9.2), which judges whether the game is fun.

The rules that changed are listed by system in [improvements-after-hollowmere.md](improvements-after-hollowmere.md).

## What was played

Two campaigns, both opened in Lamplit Rest.

**Wren Ashlock**, about 2,300 lines over 88 days of the story, to level 19:

- **The main quest**, through the world's own story and the acts written on top of it, to its finale, "The Winter Vigil of
  Saint Lull", and on into the days after it.
- **Smaller quests** from people, boards, brokers, companions and the game master, several of them questions with layers.
- **Marriage and a child.** Wren courted Ysolde Marrowhand and married her. Their daughter Tamsin was born after the sixty
  days, was named, and was left with Wren's mother and a hired carer while the parents were away.
- **Office.** Wren petitioned, traded favours, took a seat on the Gate-Captains' Bench of the Heartbeat Wardens and voted in its
  sittings. The higher office, head of the Marrow Guild, was not reached: it asks for a better standing.
- **Living**: trade, work, crafts, eating, drinking, resting, illness and care, rooms, a bought house, a hired horse, long
  roads, storms, holy days, festivals, games and contests.
- **Fighting and powers**: a party of companions, fights on the map, abilities, powers, stealth and disguise.

**Joss Verrin**, about 100 lines from a fresh start, for the law and for being poor: a theft seen, an arrest, a bribe refused,
a try at the cell's lock, the time served, making amends to the one robbed, and earning the next meal.

**Not played:** a set hearing and bail (this world names no court), a bounty on the hero, the evidence chest, setting fire
to a building, fostering, parting with a companion for good, joining in what somebody else is up to, a life story followed to
its end, a vehicle's parking and fuel, and saves with a name. Some fixes were seen only in tests, not again in play.

## How it holds up

- **The whole of it can be played to its end**, and the systems meet: the spouse travels, the child stays home with a carer,
  the office sits in council on its days, and the finale comes in the middle of it all.
- **Typed lines were the weakest part at the start, and still are.** Most of what was fixed is a line the reader took for
  something else. By the end, a plain line did what it said nearly every time. Lines with two or three acts in them, and
  questions put in an unusual way, still go astray now and then.
- **People hold up well**: they remember, have reasons, and refuse. When they were wrong it was mostly because nobody had told the
  model what the game already knew.
- **The slow stretches are living at home and long roads**, where the player types many small lines for little.
- **A Forge world plays, but thinner than a written one**: rewards named in prose aren't paid as things, and some people's
  descriptions gave their secrets away.

## Found and fixed

About 320 faults, each with a test unless it was a prompt's wording. The ones below cost a player most.

### In every build since they were made, the live one included

- **A game, a contest or a check that a perk touched answered with an error page.** The turn was kept, but the play
  screen got a 500, because the die's `notes` and `contested` had no place in the outcome's type
  (`narration/presentation/turn_outcome.py`).
- **The game master's answer was lost whole whenever it moved a person**, since 2026-12-23
  (`narration/game_master/direction_call.py`). Nothing said so: fewer things simply happened.
- **Places the game master hid could be out of reach of any search.** No search is now asked for more than 20
  (`rules/unfound.py`), in campaigns already begun too.
- **The page of a generated world was 192 MB, sent every two seconds** while a run was going
  (`genesis/worlds/library_view.py`).
- **A campaign's page grew and slowed with play**: over 1 MB and two seconds of work by day 37, half of it journal notes
  that no screen reads (`foundation/state/witnesses.py`, `rules/routines.py`, `rules/secrets.py`).

### Quests and stories

- **A written main-story act closed the world's own finale**, one step before its end: each of the act's endings could shut
  a quest the hero had already taken up. It no longer can (`rules/consequences.py`), in campaigns already begun too, and
  the writer is told so. The live build has this fault.
- A quest written as sentences was finished by standing in its places, an escort in the town it set out from. A new
  campaign gives each sentence a step (`genesis/worlds/quest_objectives.py`).
- A story the checks refused was simply lost. Its writer is now told why and tries again, three drafts in all. Companions'
  own stories hardly ever came, because the day was already full; the day now keeps them a place.
- Stories asked for two acts in one way, which a turn can't do, or offered ways that an earlier choice had closed.
- A bounty was set on creatures with no ground anybody could reach.
- The finale paid a level 18 hero 200 experience, and its epilogue read out 97 changes one after the other.
- Handing over the thing a way is about didn't count as saying it.

### People

- A bribe, a courtship, a wedding and a game were told by a storyteller who had been asked for the person's answer alone.
- Whoever somebody was lent to a quest, or met over a drink, stayed away from their own day for good.
- Speakers didn't know what had just broken in on the scene, how a quest done for them had ended, or what they were
  handing over, and invented it.
- Somebody asked again for what the hero had just given them.
- A look at somebody could show what they hide: the world's writer had put "secretly takes bribes" in their description
  (`rules/secrets.py`).
- Coin given along with an apology was pocketed in the telling and never left the hero's purse
  (`session/turn/second_act.py`).
- A telling was thrown away and written again when a companion was quoted saying what the turn's outcome said they said.

### Household and living

- Renting a room by the week was cheaper than three of its own nights.
- A rent that lapsed lost the home, though the hero owned a house in the same town.
- Free water filled the skins or eased thirst, never both.

### Sharing a world

Met on 2026-12-29, when this world was made ready for the community catalogue. None of it shows with a world as small as
the ones shared before.

- **A bundle carried its world's whole past**: every revision, the maps of campaigns played in it, and the paths of picture
  files on the maker's computer. At 255 MB it was over what an import takes. A bundle is now the world as it stands
  (`genesis/worlds/world_bundle_export.py`).
- **A world whose openings start in two towns couldn't be adopted.** Adopting carried only the newest release, which held
  the maps of one of them. It carries every release an opening needs (`genesis/worlds/world_adoption.py`).
- **A place with no map plan, away from the start, kept an adopted world from being launched**, though the game draws such a
  place when the hero first goes there (`genesis/worlds/semantic_validation.py`).
- **A bundle could say it had been adopted already**, and be launched without anybody here accepting it
  (`genesis/worlds/world_bundle_transform.py`).
- **A campaign begun within seconds of another could fail.** After a launch the next places' maps are drawn behind it, each
  as a new revision of the whole world, and that held the world for 12 seconds; a launch waits 5. A launch no longer waits
  for it. A map asked for before a world was archived no longer publishes the world again
  (`foundation/persistence/rpg_world_scenario_repository.py`, `genesis/worlds/progressive_materialization.py`).

### Reading typed lines

- The largest group: second acts dropped, titles taken for names, questions taken for acts, and prices, children, rulers
  and petitions asked about in words nothing answered. Each has its example in `session/turn/corrections/`.

## Campaigns already begun

They have nearly all of this. What is worked out when a world is written or a campaign begins stays as it was: a quest's
steps, names in stored texts, markets without plain gear, no watch where the world named none, and townspeople's days.

## Noted, not changed

Planned since, not built: [design/after-hollowmere-plan.md](design/after-hollowmere-plan.md).

- **No way to let many days pass.** A child takes sixty days, and the longest single act is an eighteen-hour sleep, so
  the wait is about three lines a day. "I let a week pass at home" would be the kindest addition to family life.
- **A room at the inn costs as much a week as a house a month** (1 gold 8 silver at Lamplit Rest).
- **A hot meal eases about 13 hunger, a day in town costs 42.** Three meals a day, each a line of its own.
- **Long fights at high level.** Companions hit for 1 to 6 at levels 13 to 16.
- **Every place drawn later writes the whole world again**, about 50 MB for this one.
- **Lists of who is here** run to twenty or thirty names in a town.
- **A question the game asks back** ("which of them?") isn't remembered once another line is typed.
- **Two sentences that read oddly:** "The Marrow Guild has sat on day twenty-two of its treasury", and a wordless person
  who "says" their thanks.

## Still owed

Run after the last fixes, on Haiku low:

- **Typed lines:** 300 of the 1,200 test lines. The right kind of action 83%, the right person or thing 88%, and no line
  that should change nothing changed something. No worse than the last whole run
  (`docs/measurements/rpg-intent-quarter-haiku-low-2026-12-29.json`).
- **Narration:** 180 turns in three worlds. Nothing contradicted the game, the right person spoke every time, nothing repeated,
  and no turn failed (`docs/measurements/rpg-narration-haiku-low-2026-12-29.json`).

Not done:

- The whole set of 1,200 typed lines (about two hours).
- The latency gate.
- The playthrough suite whole in one run. It was run in two halves; what failed was fixed and its files rerun.
- The World Forge's changed prompts on a real model: no new world was forged with them.
- Some of the last fixes were checked by tests and not met again in play, such as a quest board with nothing left telling
  who wants hands.
- An independent review of the whole change.
- Your own reading and play.

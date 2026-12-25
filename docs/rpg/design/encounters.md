# RQ-5.6 Encounters (stretch): creatures act like themselves, and fighting is not the only answer

## What the player experiences

Wolves flee when badly hurt; bandits call for help; a guardian never leaves its post. Some encounters can be talked
down or slipped past.

## Rules

- Behaviour (authored, RQ-2.0 `bestiary[*].behaviour`; default `fights`):
  - `flees_when_hurt`: below 30% HP, the creature tries to flee (same flee rule as the hero);
  - `calls_allies`: once per fight below 50% HP, a seeded roll (50%) adds one creature of the same kind;
  - `guards`: never pursues beyond its location; leaves the fight if the hero leaves the location;
  - `ambushes`: acts first in the first round.
- Negotiation: an intelligent creature or NPC hostile can be persuaded or intimidated (RQ-5.2) at hard difficulty
  before blows are traded; success ends the encounter without loot or XP but with a relationship change.
- Stealth: a sneak check against the highest creature `defense` − 2 avoids the encounter.

## State it changes

`CombatantFled`, `CombatantJoined`, `CombatEnded`, plus check outcomes.

## Scenarios

A wolf flees at low HP; a bandit calls an ally; a guard does not pursue; a negotiation ends a fight; sneaking past.

## Out of scope

Morale for groups, terrain-based tactics beyond the grid.

## As built (RQ-5.6, part 1: behaviour)

`rules/combat/fight.py` `_behaves`, on a creature's turn instead of a blow: `flees_when_hurt` tries once, below 30%
of its health, on the hero's own rule to break away (a creature that gets away earns nothing; a fight whose foes are
all gone without one falling ends `enemy_fled`, "it yields you nothing"); `calls_allies` calls once below 50%, and
on a seeded even chance one more of its kind joins after it in the turn order (the ally calls no one); `guards`:
breaking away from guardians alone always succeeds, with no parting blows; `ambushes`: first in the first round.
The creature's behaviour reaches the fight from the catalog (`instantiate_campaign_creature`); a world that names
none has one derived from the creature's name and traits (`published_world_setup.derived_behaviour`: Aurelia's Echo
Wolf flees when hurt, its oath-bound Rootbound Knight guards, the face-stealing Glass Wight ambushes, the splitting
Hollow Archon calls allies). The narration states each act ("The Wolf breaks away and flees."). With behaviour the
balance simulation's win rates are inside their bands in Aurelia (0.71 after 100 turns, 0.87 after 500) and late in
the starter world (0.85). Found with it: a pressure's side quest hunted the strongest lever creature up to the
hero's level, which with allies called was more than a match (a level-2 hero fled Bandit Brutes eight times), and
when none fitted it hunted the weakest anyway (level-9 Icefang Wolves for a level-2 hero), and at level 9 the world's
boss (three Hollow Archons): a hunt now takes the strongest below the hero's level, else their equal, never a
boss, and no fitting creature means no offer yet.

## As built (RQ-5.6, part 2: the road, slipping past, talking down)

A dangerous road is dangerous (`rules/pressures.py` `road_encounter`): arriving where no one lives, in a region whose
pressure is above 40, a seeded chance of the severity above 40 (Aurelia's roads at 70: three journeys in ten) puts
one of the pressure's creatures in the hero's way, no stronger than a level above them and never the world's boss;
both the typed journey and the map's (`session/turn/resolution.py` `met_on_the_road`). The creature bars the way
(`fight(action="confront")`) and the hero chooses first, unless it ambushes. Before any blow is traded, the hero may
slip past (a sneak against the foes' best defence less 2, at least 5) or talk it down (persuade or intimidate, hard:
16), routed from the check grammar (`planning.py`); a person or a creature that speaks only (`speaks`, authored or
derived from its lore: bandits, knights, the oath-bound), the others "will not be talked to". Success ends the
encounter (`evaded`, `talked_down`: "You go on your way; no blow was struck."), with the check's own experience and,
for a person, its regard; failure spends the hero's turn. Once blows are traded it is a fight: no slipping away or
talking now. At a standoff the hero may also bluff (deceive) past, a threat said aloud is the intimidate try, and a
refusal says that no blow is struck yet and lists the ways. The grammar also reads "reason with", "talk it down", "parley", "negotiate with" as persuading. Found
with it: a check easier than the easiest difficulty had no experience to pay and raised an error.

## As built (RQ-7.7 part 2: where creatures are met)

A creature is met where it lives (`rules/combat/fight.py` `_met_here`): in the wild, where no one lives
(`routines.is_wild`, the road encounter's own test), or at the place a quest the hero has taken sends them to defeat
it (the Rusty Flagon's cellar rats). Anywhere else "I attack the Echo Wolf" is refused: "No Echo Wolf is here. The
world's creatures keep to the wild, where no one lives. It keeps to the ruins; you know of the Old Mill." (what it
keeps to, and up to two places the hero knows where it lives: `ecology.whereabouts`; a hunt for a named creature says
the same). Before, any creature of the bestiary could be fought
anywhere (a wolf in the guild hall). The playthroughs, the balance simulation, the latency harness and the Aurelia
golden now meet their creatures in the wild (Skybridge Pass, the Northern Road, Black Rain Station Interior); the
balance bands still hold.

## Sites and exploring (evolution roadmap EV-10)

What an area holds is filled in as the hero approaches it, by the game master, within the area's budget
(`rules/budgets.area_budget`). A hidden place is found by exploring (`explore`, a seeded d20 and the hero's best
searching skill against its difficulty, `rules/exploration.py`); found, it joins the roads (`SiteFound`). A site's
rooms lie one way after another, built by code: an encounter in each from the world's creatures sized to the hero's
level, met on arriving in it, the last its boss's, with the site's reward among the world's things on its floor. A
room whose encounter is beaten or put to flight, or whose loot is taken, is cleared (`RoomCleared`). Scenario:
`test_areas.py`.


## More kinds of encounter (Q-86 to Q-90, owner 2026-12-08; built 2026-12-08, uncommitted)

Besides a creature barring the way, the wild's roads hold people and trouble, each kind tuned in Settings.

### What the player experiences

Arriving where no one lives, the hero may come on a band that bars the way and names its price, a pedlar resting by
the road with a few wares, a caravan set upon by raiders, a flooded ford or a hurt traveller, or something stranger
the game master shaped from the region's lore. Cards offer what fits: **Pay the toll (N copper)**, talk it down, slip
past or fight; **Help the caravan**, **Help the raiders**, **Talk them down**, **Stand aside**; the situation's own try ("Wade across");
**Go on your way**. Its people can be talked to, traded with or fought like anyone present. A journey stops where one
waits, as it does for a creature.

### Kinds

| Kind | Settings row (key) | Plays as |
|------|--------------------|----------|
| Hostile band | Hostile encounters (`road_encounters`, with the creatures) | a fight barring the way, with a toll |
| Travellers | Travellers (`traveller_encounters`) | strangers present; a seller's stall and wares where they stand |
| Others' fight | Others' fights (`others_fights`) | two sides: join one (a fight beside it), talk them down, or stand aside |
| Situation | Situations (`situation_encounters`) | one try by a check; a hazard failed hurts |
| Game master special | Game master specials (`special_encounters`) | one of the four above (its `shape`), from the region's lore |

### Rules (as built: `rules/wayside.py`, the `wayside` mechanic)

- **Cast ahead (Q-87).** After a turn that arrives somewhere (or opens an encounter, or changes the settings), the
  regions next to the hero whose deck lacks a card of a kind the settings bring are stocked by the game master's
  wayside call (`narration/game_master/wayside_call.py`, prompt `rpg.game_master.wayside` v1; a job a region, keyed by
  what it has dealt and lacks and by the stretch of twenty turns, so a cast that stored nothing is tried again;
  one whose every card was refused fails and is retried). A card names new people only (a name, a calling, a line; a seller's wares by kind and
  value), a creature of the world's bestiary within the hero's danger budget (one to three of it; planned, enemies.md Q-204: or a type the game master designed for that region, off the turn path), and a faction or pressure the world has;
  no number (code sets tolls, prices, strength) and no secret, in any of its words. A stranger's name is one
  person's: none the world's people have, none on any region's cards. Code checks each card before it is stored and again
  when it is folded in (`gm_wayside` → `fold_card` → `WaysideCardAdded`). A region keeps one card of each kind ready,
  at most three. A card whose stranger a town has since given the same name is passed over, the deck stocked past
  it (`usable`), and it leaves the deck when the next card is added (`WaysideCardAdded.dropped`). With no model, no card is cast, and the roads hold only the world's creatures, as before.
- **Met on arrival.** Arriving where no one lives (not in a site's rooms), with no fight under way nor an encounter
  at that place, after
  the creature and room checks find nothing: one seeded roll (`wayside|<place>|<turn>`) against each kind's chance in
  order (hostile 6, travellers 8, others' fight 4, situation 6, special 4 per cent at Normal, scaled by its row; the
  hostile kinds count double where a pressure of the region is above the floor). The kind it lands on draws that
  kind's first card in the region's deck, or nothing (`due`). The card is taken from the deck (`EncounterOpened`), its
  strangers join the world's people where the hero stands (flagged `stranger`, so the place stays wild), present. An
  encounter walked away from is ended first, as the turn's consequences would end it (`passed`).
- **A hostile band and its toll (Q-90).** The band's first `band_size` members (one, and one more every three levels,
  four at most) come at the hero with numbers by level (`band_rank`: hardy, fighters from level 3), barring the way (a boss left in an earlier fight is still remembered):
  the hero chooses first. The toll is a fifth of the purse, at least two of the world's meals and at most forty
  (`toll_for`); paying (`fight(action="pay")`, before blows) ends the fight (`paid_toll`) and spends it. A purse that
  cannot pay is told so. Talking down, slipping past and fighting are the fight rule's, as for any foe that speaks.
- **Travellers.** A seller's wares are offers at the world's prices for their kind and value
  (`population.price_for`), never the model's; buying is the trade rule's.
- **Others' fight (Q-88).** Joining a side (`help`, aimed at one of it; or striking one of the other side, people or creature) opens a fight against the other side (its
  people with the band's numbers, or its creatures); the side helped fights beside the hero (side `ally`: struck by
  every other foe, never the party's health). Won, each of the side helped thinks better of the hero (+20) and, when
  the foes were people (who yield and pay nothing), the deed pays 20 experience. Standing aside, or leaving the place
  before joining, settles it there and then: a seeded roll weighed on the two sides' strength (health times blows);
  the side that lost thinks less of the hero (−10). It reaches only these people's regard, never a faction's.
  Words that reach those fighting (persuade, intimidate or deceive, whichever side they are said to) end it with no
  blow struck by the hero (outcome `talked_down`); beasts, which don't speak, can't be talked out of it.
- **Looking and asking.** A look round tells the encounter under way and what could be done about it. A question that
  names no one is put to one of its strangers.
  The reading is told what is under way here, so asking about it is a look and talking its people round is its try,
  whoever elsewhere shares a word of their description. Moving on from a situation says the way on is open: the hero
  hasn't moved yet.
- **Situations.** Trying (`try`) is one check of the card's kind at a moderate difficulty; done (a success, even at a
  cost), the person in it is helped (+20); failed, a hazard costs 2 to 4 health (never the last, counting what the failed check itself cost). Either way it ends.
- **The end, and who stays (Q-86).** An encounter ends when its fight is over (its own, or one the hero started with one of its strangers), when the hero leaves the place, or by
  the hero's choice (stand aside, try, go on); the turn's consequences settle it first, before anyone remembers
  anything (`settle`). Its strangers leave the world with what was kept of them (regard, memories, their place in the
  index and the sheet's relationships, a seller's stall), unless something notable passed between them and the hero:
  helped, traded with, spared (beaten, they yielded), or a quest given or offered. Those stay as people of the world
  who roam where they were met (`roams`): met again there, still selling, remembering. A world's author may write
  `roams: true` on a person of theirs who hides or camps in a wild place (the Market Road's Wenna): the place stays
  wild. Without it, one person written there makes it somewhere people live, and no beast or hunter is met in it.

### State it changes

Document version 26: `simulation_state.wayside` (`{"deck": {region: [card]}, "drawn": {region: count}, "encounter",
"met": [the last 20]}`). Changes: `WaysideCardAdded`, `EncounterOpened`, `EncounterAdvanced` (who was helped or traded
with, the fight joined), `EncounterEnded` (writes the world and the people's sections), and the owning rules' own:
`CombatAdvanced`, `PurseChanged` (a toll), `RegardChanged`, `PresenceChanged`, `HpChanged`, `CheckResolved`,
`ExperienceGained`. Intent: the `wayside` family and slot (`pay`, `help`, `stand_aside`, `try`, `go_on`), prompt v10.

### What the narrator is told

The card's words (what the hero comes upon), the toll asked, the fight's blows, the check, the result of a fight stood
aside from, and who goes on their way. A card's words name no number; the numbers are code's lines.

### Scenarios (`src/tests/unit/rpg/test_wayside_encounters.py`)

A card invents people only and names no number; a special plays as a shape; the settings stop a kind; met only in the
wild; a journey stops where one waits; a toll paid lets the hero pass, one unpaid is refused; a band beaten and spared
stays; a traveller sells at the world's prices and leaves unless traded with; one who offers a quest stays; a side
joined and won thanks the hero; a fight stood aside from is settled at once, by regard only; leaving it unjoined
settles it behind the hero; a situation tried, and a hazard failed hurts but never kills; a band keeps a boss left
  earlier; a name is one person's across the decks, and a card a town has since named is passed over; a count in
  words is refused; an encounter walked away from ends where the next is met; striking one side joins the other, and
  striking the wolves joins the caravan, but striking the caravan is a fight of the hero's own; a card that can no
  longer be met leaves the deck; a fight with a traveller is the encounter's.

### Open

- The model gates: the wayside call's cards (how many pass the checks, how lore-fitting) and the intent gate for the
  new family were not yet run against a real model.
- The chances per kind are a first guess; the balance simulation does not yet meet wayside encounters.
- A kept stranger has no day of their own: they stay where they were met.

**Since the Vesper-9 playtest (2026-12-22):**

- **A toll can be paid** by its card or in words ("I pay them"): coin handed to nobody named, while a band asks a
  toll, is the toll, unless it is for someone else. The ways out say so.
- A band that has already struck, or a machine that won't be talked to, offers only the ways that are open. An
  encounter's text is cut at a sentence.
- **How often, measured:** where every region's pressures were left above 40, about 14 of 26 legs were stopped; where
  the hero had eased them, 4 of 80. Both follow the rules: severity less 40 per cent for a pressure's creatures, and
  28 to 38% for the wayside. Whether half the legs is too many is the owner's to judge.

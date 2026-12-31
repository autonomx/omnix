# Writing worlds

Every campaign plays in a world. A world is its lore (places, people, groups, creatures, items, quests and history),
its maps and openings, and, optionally, how it plays: who sells what, where people are through the day, what they
know, the troubles its clock moves, and how its creatures fight. Omnix infers what a world does not say from its
lore. Writing it down makes the world play the way you mean it to.

Worlds live in the library: **RPG → Worlds & Campaigns**.

## Making a world

- **Generate one.** Create a world, describe it and approve its genre profile; **World Generation** writes its lore
  topic by topic with the configured model (World Forge). Review the candidates, accept them, and publish. A
  campaign started from the New Campaign wizard with World Forge on goes through these same steps itself.
- **Import one.** A world bundle (`.omnix-world.zip`) carries a whole world, its maps and openings. Import it from
  the library, or adopt one from the community catalog (`autonomx/omnix-worlds`). An imported world from someone
  else is adopted before it can be launched.
- **Write one by hand.** The bundled worlds are written as readable sources: The Market Road's is
  `resources/examples/rpg/world-bundles/the-market-road/world.source.json`, compiled into a bundle by its
  `materialize.py`. Copying it is the quickest way to start a world of your own in a file.

## The world editor

Open a world from the library. Its sections:

| Section | What it holds |
|---|---|
| Overview | The world's title, summary, genre and tone |
| World Generation | Each lore topic's generation, review and publication |
| Images | Portraits, place and item art |
| World / Lore topics | Regions, places, people, groups, creatures, items, history and the rest, entity by entity |
| Map | The world map and its places |
| Scenarios | Openings: where a campaign starts, who is there, what the hero carries |
| How It Plays | Economy, routines, knowledge, pressures and bestiary (below) |
| Map Blueprints | The grid maps of places, for fights and moving around |
| Validation, Releases, Revision History | What publication checked, each certified release, earlier revisions |

A person in the lore may list **aliases**: what else they are called ("the barkeep", "the bartender" for an
innkeeper). Players can name them by any of these, as by their name or their role ("the innkeeper"). A place's
aliases work the same way.

A campaign plays from a published, certified release of the world. Editing the world changes its draft, and
campaigns started later play the new release. Campaigns already under way keep the release they started with.

## How It Plays

Each section is optional. A section you leave empty is inferred from the lore when a campaign starts,
and the editor's tabs and the campaign setup say which sections the world wrote ("Written") and which come from its
lore ("From lore").

Start with **Draft empty sections from lore**: World Forge writes each empty section from what the lore says (sellers
by their roles, people at their places, what they say openly and what they keep, the world's pressures, creature
numbers by threat). Read it, correct it, then **Save draft**. The draft is kept with the world; **Publish** writes it
into a new revision and pins the world's openings to it.

People, places, items, creatures, regions and quests are chosen from the world's own. A draft that names something
the world does not have is saved, and listed in red ("Routines names a person the world does not have"), but it
cannot be published until that is fixed.

### Economy

Each **seller** is a person of the world, at a place (by default, where they are found). Each **offer** has a name,
a service (goods, lodging, a meal, a drink, repair or information), a price in gold, silver and copper (never free),
and optionally a stock and how many it restocks each day. Goods name the item sold. **Buys back** lists the item
types the seller buys (a seller always buys back what they sell; one that lists none buys anything) and the share of
the price paid (0.5 is half). A sale that names no buyer goes to the one seller there who deals in the thing; with
two who would buy it, the hero is asked which.

Gear a world sells or gives is gear the hero can wear and fight with when its item says how: an item's `equipment`
holds its `slot` (`main_hand`, `off_hand`, `body`, `head`, `cloak`, `ring`) and its `stats` (`damage_min`,
`damage_max`, `accuracy_bonus`, `armor`). Armour takes its value off each blow, so a little goes a long way. An item
without it is worn by what its name or type says (a "dagger", "armor"), at the engine's numbers for that kind.

### Routines

Each person's **day** is a list of hours: from which hour to which (0 to 24), where, and doing what. Between those
hours they are elsewhere. **Goals** are what they are after, each with a priority (5 leads), the topics that touch it
and, if it takes them somewhere, the place. A goal leads what they say and what they offer.

### Knowledge

What each person knows, as **facts**: the text, how they share it (freely, for a price, when trusted, or never), the
price or the trust it needs (0 to 100), and its topics. Asked about a topic, they tell what they would; a secret
("never") is not given away.

### Pressures

The troubles the world's clock moves: a name, a description, where it bears (a region or a place), what it wears
down (who governs, trade, resources, or the people), its severity (0 to 100) and trend, and the levels at which it
boils over or counts as resolved. **Levers** are what the hero can do about it: defeating a creature
(`defeat:<creature>`, for each one felled) or finishing a quest (`quest:<quest>`), each easing or worsening it by an
amount. A pressure that runs high makes travel in its region dangerous and raises side quests. The world answers its
own troubles: a rising pressure that boils over is held in check for a while, eases until it is ten below the level at
which it boiled over, and then stirs again, so a long campaign keeps turning; the hero's levers push it as before.

### Bestiary

For each creature: its **numbers** (level, health, defense, damage range, accuracy, experience), its **behaviour**
(fights, flees when hurt, calls allies, guards, ambushes; or as its lore tells), and its **drops** (an item, the
chance from 0 to 1, how many). A creature without numbers fights at the numbers its threat rating gives it, so a
world whose creatures stop at a low level leaves a grown hero nothing to fear: give the deeper places stronger ones.

A turn of a fight is paid for in **points**: 8 for most, and a creature may have 6 to 14. Give it **attacks** and it
uses them in the order you write them, as often as its points pay for; give it none and it strikes once a turn by its
numbers. What the attacks of one whole turn can do is checked against the creature's level as you publish. A creature
that carries a bow may name its **shots** (`arrow`), and leaves a few of them; one that spits names none.

A creature may live elsewhere for a season: its **grounds** name the seasons, and the regions, places or kinds of
country it goes to (`grounds`); a hunter may **follow** another creature instead (`follows`, one step only). Leave it
somewhere to live in every season, or publication refuses it.

A young or ordinary beast can be won with food over three days and then keeps the hero company. **Tame** says no for one
that never could be, or yes for one whose name doesn't tell that it is a beast; **diet** is meat, plants or both; a
**large** one eats twice as much and waits outside towns and roofs. Give it a **price in meals** and those who sell
animals have one; mark it **bred** if it is only ever bred and sold and never met in the wild. A food may say whose it
is (`food_of`: meat or plants).

### Floods and wildfires

Open country by water may flood after days of rain, and dry woods and grass may burn in summer. The game tells which
places those are from what your lore says of them. Where it is wrong, a place's or a road's `floods` (yes or no) has the
last word, for a quay in a town too, and a place's `downstream` names the place the water runs on to.

### Weapons, things used up, and ammunition

These are written on the item itself:

- **`points`**, 2 to 8: what a blow with it, or a use of it, costs. A blow does its price's share of the damage, so a
  cheap weapon strikes often and lightly, and a dear one seldom and hard, which is better against armour. 5, 6 and 7
  leave points over for something else. A new world has to name a price for each weapon and each thing to use.
- **`a_turn`**: at most so many uses a turn, for a potion or a bomb that would be too much. Most need none.
- **`kind`**: `bow`, `crossbow`, `pistol`, `rifle` and `thrown` reach from afar. All but `thrown` use up shots.
- **`ammunition`**: the type a weapon takes: `arrow`, `bolt`, `stone`, `light_round`, `heavy_round`, one of your
  own, or `none` for a weapon that needs nothing. Without it the weapon's name or kind says. Your own types are
  written with the world's gear words, and stalls sell whatever your weapons take.
- **`holds`** and **`reload`**: how many shots it is loaded with (0 to 40; 0 is never loaded) and what loading it again
  costs (2 to 8 points). Without them a pistol holds 6 and reloads for 3, and a rifle holds 4 and reloads for 4.

Somebody in the world should sell a weapon that shoots, if any ability needs one.

### Quests

What each quest takes, step by step (see Quests below): pick the quest, who gives it and an optional deadline, then
its steps. Each step has a summary (what the hero is told) and one or more ways to do it; more than one way is a
branch. A way is all of its conditions, each chosen by what it asks (a place to reach, a person to talk to, optionally
about some words, an item to hold, a creature to defeat and how many, a check to pass, a companion to have), and may
say what came of it ("The gate becomes a guarded bridge"), told when the hero takes that way. A quest left out is
given steps from the sentences of its objective when a campaign starts; one whose objective names nobody and nowhere is
done by reaching its places.

## Quests

A quest's **steps** are done in order. Each step is a set of conditions that must all hold, or `any_of` branches
where either way completes it. A condition is `reach` a place, `talk` to someone (optionally `about` topics),
`hold` an item, `defeat` a creature (with a `count`), pass a `check` (its kind: persuade, intimidate, deceive,
haggle, sneak, climb, pick_lock, recall_lore, search, notice), or have a `companion` (someone, or `anyone`). A way
written `{"all_of": [...], "told": "..."}` among the `any_of` says what came of it. A quest with `deadline_hours` fails
when that much time passes after it is taken up, and its giver trusts the hero less. A finale (`"tier": "finale"`) is
offered only when someone is asked about it by its name. For example, from The Market Road:

```json
{
  "id": "quest:market-road:tavern-rumor",
  "title": "Rumor at the Rusty Flagon",
  "giver_id": "npc:bran",
  "steps": [
    {"id": "ask", "summary": "Ask Bran or Mira which rumor is true",
     "any_of": [{"talk": "npc:bran", "about": ["rumor", "story"]},
                {"talk": "npc:mira", "about": ["rumor", "story"]}]}
  ]
}
```

A quest without steps advances as the hero reaches its places, and is done on reaching the last: write steps for
any quest whose objective asks more than travel (a fight, a choice, a word with someone).

### What a quest gives

The lore says a quest's rewards in words. **What each of its rewards is** says what the hero gets for each line, and the
game pays exactly that, once:

| Kind | What you give it |
|---|---|
| a thing | one of the world's items, or a new one with a name, a type and at most one use |
| coin | a sum, near what a quest of its level pays (a sum your line states itself is yours to set) |
| experience | how much |
| standing | one group or person, and how much their regard changes |
| a right | a fact this quest leaves, which a price, an offer or a closed door on Consequences reads. A way through is a thing with a `permit` |
| knowledge | a fact of the world, or somebody, somewhere or something the hero then knows of |
| a change in the world | a fact the quest leaves, which something in the world reads |
| a story | nothing: it is only said |

One line can be several rewards, and a reward can be for one way or one ending alone. **Draft what the rewards are** asks
the storyteller for the lines that have none, quest by quest, and shows its answer before you keep it; it reads your saved
draft. A world is published from this page only when every line has a kind and every quest gives something that isn't only
a story.

### A quest that is a question

A quest can have `layers` in place of steps. Each layer is a **question** with a true **answer**, and the hero works the
answer out from clues instead of being told where to go next. The answer may leave a **loose end**: something true that it
doesn't explain, which leads to the next layer. A quest has one to four layers, and the hero may settle it at any of them.
World Forge and the editor's forms don't write layers: they go in a world source file. *The Missing Guards* in
`the-market-road/world.source.json` is a whole one to copy from, with two layers.

A layer has:

- `question`, `about` (what the hero asks about, in plain words) and `answer`, which the player reads only once they
  have worked it out.
- `parts`: two to four things the answer is made of, `A` to `D`.
- `clues`: each has a `line` (what the hero sees or hears), a shorter `log` line if you want one, its `sources` (a person
  who says it, a spot that is searched, a place where it is noticed) and `shows`, the parts it proves and why. **Every
  part must still be provable with any one person or spot gone.**
- `endings`: what the hero can do with the answer. Each `needs` who or what must be there, says what is `told`, what it
  `sets` in the world and its `effects`, and `pays` `full`, `experience` or `none`. A quest pays once. An ending can hang
  on a `check`, tried once, with its own `failure`.
- `loose_end`, if there is more below, and `minds`, if somebody doesn't want the question asked.

A **spot** is something in a place that can be searched. It belongs to the place (`spots` on the location), not to the
quest, and may be there with nothing to find before the quest is known.

`"open": true` lets the game write another layer under your last one, in campaigns whose player has turned on *Deeper
questions written in play*. The writer isn't told your people's secrets. List in `may_use` the ids of those whose secrets
it may use. If your last loose end is about somebody with a secret, they must be in `may_use`, and publication says so.

## Things to read, old stories and places to find

These are for whoever looks around. Nothing tells a player that there is one to find, and nobody gives a quest for them.

**Texts** (`texts`) are the words themselves, by an id: a letter, a diary, a notice, a ledger, an inscription or a
recording, 600 characters at most. A thing names its words with `reads`; a place has `inscriptions`, each an `id`, a
`name` (what the player sees: "a small stone by the wall") and what it `reads`. Never write what a letter says into the
letter's own name or description: the player would know it without reading. Publication refuses that.

An **old story** (`old_stories`) is something that happened here long ago. It has:

- `truth`: what happened. Only you ever read it.
- `pieces`, two to five. Each has a `log` (what the journal keeps) and `sources`, any one of which gives it: a spot that
  is searched, a place where it is noticed, an inscription, a thing, or a person who lets the hero know a fact.
- `enough`: the sets of pieces from which a reader can work it out. No piece may be enough alone, and no single thing
  that is lost may take the whole story with it: give two sets that share as little as they can.
- `told`: what the player reads once they have enough. The pieces must bear it out.
- `comes_of_it`, three at most: somebody who would want to be told, something that becomes known, a thing seen for what
  it is, or a fact that something else in your world reads. A story may open one quest at most.

A place is **hidden** with `"hidden": true` and `roads` of its own (`to`, and a `travel_time`): the places from which it
is found. It is on no map and in no list until then. Publication refuses one that your lore, a quest or a person's public
words give away, one with no road, and one an opening starts in. `difficulty` says how hard the search is; an old story or
something a person tells may also make it known. `left_by` names whose room it was: what is in it is then a find and
not a theft, unless somebody still owns the place (`owner_id`).

*The Market Road* has three old stories to copy from. The editor has a page for **Old stories** and one for **Texts**,
and a place's and a thing's own page has the rest; a place's spots are written in its JSON. **Places to search**
(`place_finds`) adds spots, things in them and inscriptions to a place without touching its own page: a row per place.

**Draft an old story**, on the same page, has World Forge write one from your people and places: the story, its texts and
the places to search it is found in. It has been read once by a reader who wasn't told the truth and could work it out.
Nothing is kept until you save, so change what you like. A world made with World Forge starts with up to two. They are
yours from the first time you save the page: what you take out stays out.

Every place should be reachable by your roads, a hidden one aside; a place none reaches is joined to them at launch, from its region's
capital, by a road of three hours.

## In a world source file

A hand-written source carries the same sections in its canon: `economy.providers`, `routines`, `knowledge`,
`pressures`, and `bestiary` rows with `stats`, `behaviour` and `loot` beside their lore, using the same fields as the
editor's forms. Publication checks them; `the-market-road/world.source.json` uses every one of them. Aurelia's bundle
shows the same for a shared world: its people, items, gear and quest rewards are its own topics, as the editor edits
them (a publication carries the editor's changes into its canon), and `lore-additions.json` (the game master's
palette, and the maps of places that had none) and `play-sections.json` are written in by `author_play_sections.py`,
through the world library's own publication.

## Sharing

Export a world as a bundle from the library to give it to someone. A bundle carries the world as it
stands: the published revisions its openings use, their maps, the openings and the images, not its older revisions
nor any map drawn for a campaign; publish your How It Plays draft before exporting, so the sections travel in
the revision. The earlier drafts of its topics stay out too, unless you tick **Include the drafting history**: tick it when
you give the world to somebody who will go on writing it. A world shared to the community never carries them.

# Production and farming: ground you tend yourself, in any world, among people who remember it

Status: seventh draft, 2026-12-31. A proposal: nothing is built, and by the owner's wish of the same day **nothing is to be built before the
pixel view and [people's own time](peoples-own-time.md) are in** (section 14). It was reviewed against the code in four rounds by the agent alone, which was satisfied with the sixth draft; Codex had no usage left and didn't read it. This draft takes its four last, minor points:
[what each review found](production-and-farming-reviews.md). Its figures are worked out by hand from the code's, not simulated. The owner decided Q-1172 to Q-1202,
Q-1252 to Q-1254 and Q-1261 as recommended on 2026-12-31 (section 16).

It stands on the branch `after-hollowmere` (letting days pass, document version 87), which isn't on main yet, and for its
picture on [pixel-view.md](pixel-view.md), which is another session's plan. It is the first of the seventeen activities of [activities.md](activities.md).

The owner asked for farming, and its equal in every genre, as deep as Stardew Valley. Decided by them on 2026-12-31:

- **It starts with your own hands**, as Stardew does, and grows into hiring help. In the pixel view it looks and behaves
  the same way.
- **It may pay better than adventuring**, as long as the world's logic holds: a town has only so much money, so a big
  harvest has to be sold to other towns, through merchants.
- **What Omnix does better, its people, gets more room**, not less.
- **Every genre gets the same depth**: fantasy, cyberpunk, space, modern, post-apocalyptic, steampunk.

## The heart of it

**One set of rules, six kinds of world.** Whatever is grown needs water, light, warmth and feed. In a medieval field the
sky gives three of them for nothing and sometimes takes them away. In a cyberpunk grow-room all four arrive through a
meter. On a station the water you pour is water somebody else isn't drinking. The rule is the same; where the four
come from makes it a different game.

**In Stardew the farm is deep and the people are simple. Here both can be deep, and each can feed the other.** You learn
that frost settles in the low corner because old Marn told you, and Marn told you because you once mended their roof.
You tell your hired hand in your own words what to do while you're away; they do it their way, and tell you about it
afterwards, mostly truthfully. In a hungry winter you decide what to ask for your grain, and the town remembers.

**Two whole lives, and neither is the lesser one.** One is a strip of twenty beds, some hens and neighbours, for as long as you like. The
other goes from that strip to hired hands, to several holdings, to trade between towns, until lords and councils have to reckon with you.
Everything below has to serve both.

## 0. What there is today

| Subject | Today | Where |
|---|---|---|
| Farms | A number. Each settlement has a "maker" of food with a daily output. No field, no owner, no crop. Its `inputs` are always empty. What it makes goes to the shops at wholesale every night, by itself | `rules/economy/markets.py` |
| What one worker makes | A maker's output is counted for all its hands together, from the wage of the place and rounded, so that about 85% of what the work brings is paid in wages. A unit is a household's food for a day | `rules/economy/households.py` |
| What keeps | A market's food loses 0.2% a day, and what is over the town's room for it is lost. Nothing the hero carries spoils, and gear doesn't wear out; only rides break | `rules/economy_figures.py` |
| A town's money | Real: households, sellers and treasuries hold counted coin, and prices fall when a market is full (to 0.6 of the usual) | `rules/economy/` |
| **Selling to other towns** | **Exists.** Merchants send caravans of 300 loads from where a good is plentiful to where it is short. Besides, on the eve of a town's market day every village one day away sends what it has over. Roads, danger, guards, customs, embargoes and monopolies all count | `rules/economy/caravans.py` |
| Who is hungry | Villages make 130% of their own staples, towns 60%, cities 30%. So towns already depend on the country | `rules/economy_figures.py` |
| Carrying it yourself | Pack animal, cart, hauling contracts | `rules/economy/hauling.py` |
| Weather | Six seasons, a climate for each region, a forecast. The weather of any past hour can be read again | `rules/weather.py` |
| Bad years | Poor and good harvests, floods, wildfires, plague | `rules/economy/events.py` |
| Making things | Seven trades for the hero, recipes, workshops, shop orders. **Farming, fishing, breeding and hired hands were left out** | [professions.md](professions.md) |
| A place of your own | A house, stall or workshop on a plot in a settlement; rooms; damage and repair | [building-and-places.md](building-and-places.md) |
| Animals | One companion beast. No herd of your own | [living-nature.md](living-nature.md) |
| Hired hands | A bought stall pays the wage of one hand **who has no name** | `rules/economy/property.py` |
| People | Wishes, trades, teachers, ties, gossip, quarrels, families, crimes, stalls of their own | [npc-lives.md](npc-lives.md), [social-life.md](social-life.md), [undertakings.md](undertakings.md) |
| Time away | Up to 30 days in one turn, each day run in full | branch `after-hollowmere`, `rules/days/` |

**What is missing is the middle:** ground that is yours, things that grow on it, and named people who work it. Money,
weather, roads and people exist on either side of it.

## 1. Principles

1. **Your hands first.** Nothing can be handed to somebody else that the player couldn't do themselves.
2. **One rule for whoever does the work.** The hero, a hand and a machine do the same acts for the same needs. Skill changes time and
   quality by the same trade levels for the hero and for everyone else. Nobody gets a bonus for being hired, and no ground for being large.
3. **The world sets the ceiling, not a rule against wealth.** You earn what somebody within reach can pay.
4. **Trouble shows before it hurts.** A yellow leaf comes before a dead bed, a cough before a dead cow.
5. **People are never upgrades.** They have reasons to come, to stay and to go.
6. **Nobody reports what didn't happen.** Every account given to you is made from what was recorded.
7. **A genre is data.** No rule asks which genre it is in. A new world needs content, not code.
8. **Both views play the same.** Everything can be done in the pixel view, on the map view's page, and in words.

## 2. What the player does: one spring

**Day 1.** You rent a neglected strip behind the mill at Lamplit Rest from the widow who owns it. In the pixel view you
walk in through the gate. Weeds, stones, a leaning shed. You clear eight squares, dig them and sow beans. Nearly two hours have
passed.

**Day 2.** Watering: walk along the row, hold the button. A quarter of an hour. The widow is at the fence and says her
husband never got anything out of the corner by the wall. She doesn't know why. Marn would.

**Day 6.** You were in the mine for three days without rain. The three beds at the dry end have drooped; one has spots. You can
pull it up, treat it if you know how, or ask.

**Day 11.** Beans, and the first young greens. The inn takes a basket and pays well, because the cook likes you. The market takes the
rest and pays less with every basket. At the counter a carter mentions what beans fetch in Aldermoor.

**Summer.** Forty beds, and you want to go north for a week. Tam from the tannery is out of work. You show Tam the rows.
"Water the beans first. Leave the corner. If the spots come back, pull it, don't wait for me."

**A week later** Tam tells you what happened: the spots came back, the row is gone, and it was a hard thing to do alone.
The squash is fine. Tam doesn't mention the two evenings they left early. The dry end of the row does.

The same spring in Vesper-9 is section 7.

## 3. Ground

**A holding** is ground worked for something. The engine only knows "holding"; a world calls it a farm, a grow-room, a bay or a
garden.

- **Where.** At the edge of a settlement, as a place of its own with its own ground. Each settlement has a few, by its size and
  land: one or two in a hamlet, up to six at a town. Not alone in the wild, as with houses (Q-921). (Q-1174)
- **How you come by it.** Rent it from the person who owns it, buy it, inherit or marry into it, be given it for a deed, or take
  on one that stands empty, with whatever emptied it.
- **The rent of a strip** is a twentieth of what its squares bring at wholesale in an ordinary year, by one figure for the settlement. It isn't a house's rent, which would be about 5 copper a day, three times what forty beds make.
  Seed costs a twentieth of the harvest at most.
  There is hardly more to take: 85% of what ground brings is the work on it.
- **It was somebody's before.** Each has a short history and an owner who can be talked to. A landlord is a person: they can
  wait for the rent, want something else instead, or die and leave you with their son.

**Beds and fields** are two sizes of the same thing:

| | Bed | Field |
|---|---|---|
| What | One square, worked by hand | 200 squares with one crop, kept as one row of data. It can be sown in up to four parts, each with its own date |
| Work | Yours, square by square | The same minutes for each square, counted for the whole and done by the day |
| At most | 60 on a holding | By the settlement, for want of hands: one at a hamlet, two at a village, four at a town, a city or a district |
| When | From the first day | Once you hire (section 9) |

That is how hands-on play grows into running something: beds never stop being worth your care, and fields never have to be
clicked. **A field saves clicks, not work** (4.2).

**Soil** has two parts:

- **How rich it is** (0 to 100). A crop takes from it, some give back, manure and rest restore it. So changing crops pays, and
  nobody has to be told to rotate them.
- **What it is like.** One to three patches of a holding have a trait from a closed list: holds water, dries out, frost sits here, stony, once salted,
  something is buried here. A patch is a part of the ground with a name people use ("the corner by the wall"), and each bed lies in one or in none. Of a field, so many squares lie in a patch. Traits aren't shown. You find out by growing something there, or because somebody who has worked it tells
  you (section 8).

## 4. Growing

### 4.1 The four needs

| Need | What it means | How it is counted | How long it lasts |
|---|---|---|---|
| **Water** | Moisture at the roots | Full, damp or dry | The ground holds it: two days as a rule, one if it dries out or in great heat, three or four if it holds water |
| **Light** | Hours of light the crop can use | Hours a day | Not at all: each day counts for itself |
| **Warmth** | The air within what the crop can bear | Hours of the day outside that | Not at all. A frame, a glasshouse or a heater holds it |
| **Feed** | What the ground has to give: its richness (section 3) | Points taken over the crop's whole life | From harvest to harvest. You feed the *ground*, a few times a year, not the plant each morning |

A crop says how much of each it wants. A day with all four is a day grown.

| Growth | What you see |
|---|---|
| All met | It grows |
| Dry, dark, cold or on poor ground | It stands still, and droops from the second day |
| Several days of it | A poorer harvest, then a dead bed. Always at least two days after the first sign |
| Frost on a tender crop | Dead in a night. The forecast says so the evening before; covering it takes minutes |

**Where each comes from** is what a genre changes. Three examples:

| | Medieval field | Cyberpunk grow-room | Space bay |
|---|---|---|---|
| Water | Rain, stream, can | The mains, by the unit; a tank | The station's loop; what you take, the crew does without |
| Light | The sun, by season and weather | Lamps, by the hour of power | Lamps on the reactor, or a window that turns to the sun |
| Warmth | The season; straw, a frame | What lamps and neighbours give off; a heater | The habitat's own, until something fails |
| Feed | Dung, ash, a year of clover | Mix from a bottle | What the crew throws away, broken down |

**Hours that cost different amounts.** Growth is settled once a day, but light, warmth and power are used by the hour. So a device has hours it
runs (lamps from ten at night to two in the afternoon) and a price or a cut has hours it holds. The day's cost is each hour run times the
price of that hour, and the day's light is the hours it really ran. Nothing is averaged. That is worked out from the two lists of hours, so it costs the engine
nothing, and fitting them together well is a skill.

### 4.2 The work: the same minutes for everyone

Each act takes minutes for each square, whoever does it and however large the ground:

| Act | With hand tools, a square | When |
|---|---|---|
| Clear and dig new ground | 10 | Once |
| Turn it again | 4 | Each crop |
| Sow | 3 | Each crop |
| Water | 2 | When it is dry: about every second day without rain |
| Weed | 1 | About every third day |
| Feed the ground | 2 | About once a crop |
| Treat, cover, prune | 4, 1, 3 | Only the squares that need it |
| Harvest | 3 for an ordinary yield; more is longer | Each time it bears |

A crop of twelve days takes about 28 minutes a square when no rain falls, or a little over two a day. So **forty beds are an hour and a half** on an ordinary morning, out
of the ten working hours that a day has now, and **one hand can keep about 200 squares in their eight hours**: one field. Only two things make it less: skill (8.2) and tools (9.1). Where it often
rains it is nearer 22 minutes, and the check below counts with the usual rain of the place.

**The average hides the harvest.** To bring in, turn and sow one field again takes 2,000 minutes: four days of one hand, and ripe grain waits a week. So a harvest wants more people than the summer did
(Q-1253), and somebody clever sows a field in parts, a few days apart. Between sowing and harvest a field wants about five hours a day, not eight. The page shows the weeks ahead.

**What an hour brings is anchored to the world,** by one rule and only one: *eight hours of ordinary work with hand tools bring what the place's day wage is 85% of, at wholesale.* A unit of food is worth 2 copper and wholesale is three quarters, so
**units in eight hours = the day wage / (2 x 3/4 x 0.85)**. What a square gives is set from that for each settlement, never by a flat figure. (The makers' own output is near it but rounded for the whole village, so it isn't used here.) In the test world and in an ordinary place:

| | Wage a day | Units in eight hours | Minutes for a unit |
|---|---|---|---|
| The test world's hamlet | 6 copper | 4.7 | 102 |
| Its village, a day from a town | 7.8 | 6.1 | 79 |
| An ordinary place | 8 | 6.3 | 76 |
| Its town | 9.5 | 7.5 | 64 |

So ground near a rich town gives more. That is true of the world too: it is manured and worked harder, because hands there are dear. Below, "ordinary" is the row of that name, and **an ordinary hour** is an eighth of its units at wholesale: about 1.2 copper.

- **Forty beds of beans or grain bring a little over one unit a day.** They feed your own household, not a village.
- **A field of 200 squares brings about six,** for one hand's day.
- **The first draft was wrong here.** It had forty beds of beans bring 12 units a day for the same hour and a half: more than ten times what an hour's
  work is paid. With fields and hired hands that would have been money for nothing.

**How your own hour can still be worth more,** each for a reason the world can see:

| Reason | At most |
|---|---|
| You sell to those who eat it, not to the market at wholesale | a third more |
| It is good or fine | a quarter, or half, more |
| You are quick (your trade) | a third more in the hour |
| The place is short of it | up to three times the price, while that lasts, as the market does now |

The first three together make an hour of a skilled gardener worth up to about two and two thirds of an ordinary one. That is a decent living from a small place, and it doesn't come from many
squares: cooks and neighbours buy only so much, and there are 60 beds at most. Better tools finish the same beds sooner; they don't make them bring more. **Growing rich takes hands, tools, waiting goods and far markets.** (Q-1202)

**Small sums aren't lost.** One bed of beans gives about a third of a unit, and a morning's wage is 1.75 copper. So the holding's row carries thousandths of harvest, wages and offers over to the next day, as makers do with what they make, and it counts with the wage in thousandths, not with the day's wage cut to whole coins.

**These minutes are exact.** The campaign's time pace stretches or shortens other actions; an act of tending names its own time and is left alone by it, or a slow campaign would make every bed a loss.

**Each package is checked for this:** a script takes every crop, animal, recipe and machine, divides its worth by its minutes and its costs, and fails if an ordinary hour
is worth much more than an ordinary hour elsewhere in that world. An author can't make a money tree by mistake.

### 4.3 Crops, trouble and quality

**A crop**, as an author writes it: its name; its days, as a share of a season, since worlds have seasons of different
lengths; the seasons it bears; its four needs; tender or hardy; once or again and again; what it gives; what it
takes from the soil; how it keeps (5.3); and up to three words that people use of it. A world has 10 to 16 of them. Trees and vines take a year or more and then bear
for as long as they are looked after.

**Trouble** comes from the four needs, from the season, or from next door. Blight, pests, weeds and mould each have a cause, a
first sign, a way to spread and at least two answers. It spreads bed by bed, so where you plant matters, and so does your neighbour's
field. In a field it is counted, not placed: so many squares sick, so many lost, spreading by the same chance for each square.

**How good it is.** Three steps: plain, good and fine, from how well the needs were met, the soil, and your trade. The market counts
goods by the unit and has no idea of quality. So a good basket is **one unit like any other, for which the shop pays a quarter more coin**, and a fine one half more. The shop can: it pays three quarters of the
price and asks 15% over it, so even for a fine one something is left. But that something also pays the shop's own hands, and a dozen fine baskets a night would eat it: so a shop pays the better price for **four baskets a day at most** and the plain price for the rest. The inn, a cook and an order pay it for as many as they asked for. No food is made by being good. People do notice: orders, gifts, contests and cooks ask for good or fine.

**What a crop is to the market.** Your beans are beans in your store, your pack and your kitchen. To the market they are its food, one unit of the good that is there. Ten crops as ten new goods would split
what a town eats into ten small wants and change every price in the world. Fresh things are the exception that has to be watched: a market takes only as much fresh food in a day as a quarter of what the place
eats that day, since nobody can lay it by, and none of it goes into a caravan.

**Your trade.** Working the ground and keeping animals are one new trade beside the seven, with the same three levels, lessons and daily limits as in
professions.md. Its id is `husbandry`, which farmers and shepherds have already; the page calls it growing, or what the world says. It is practised by hours of work, not by pieces made, and has a table of its own for that; a masterpiece
is a fine harvest or a grown animal that is known for something. Better means fewer minutes, earlier signs and more of the fine. (Q-1180)

**Better tools** come one by one, from a bigger can to machines (9.1). Each is made or ordered by the rules for things and rooms that exist. The best ones
are found or earned out in the world.

## 5. The three depths

| | Basic: the first season | Advanced: the first year | Mastery: after that |
|---|---|---|---|
| **Growing** | Sow, water, harvest, sell | Soil, changing crops, trouble, quality, trees | Your own strain: seed from the best beds, up to two traits, **and you name it** |
| **Animals** | Hens or their like: feed, collect | Animals as individuals, with trust and moods; young ones | A line known for something, asked for by name |
| **Keeping** | A shed; eat it or sell it soon | Drying, salting, a cool cellar | Ice, or power, and a year's stock |
| **Making** | Cook or dry what you grew | Goods that need time: cheese, wine, cured leaves | A cellar, a recipe of your own, a name on the label |
| **People** | A neighbour, a buyer | A hired hand, a landlord, a rival | A foreman, apprentices, an heir, a hand who now farms next door |
| **Selling** | The inn, the market | Orders, your own cart, the merchant | Contracts by the season, buyers in far towns |
| **The place** | One strip | Fields, sheds, a yard | What the town lives on, and answers to |

Nothing is locked by a level. The deeper column is out of reach only until you know, own or befriend what it takes.

### 5.1 Animals, and breeding them

Each one is itself: a name, an age, trust, and one habit from a closed list (greedy, bold, shy, stubborn, a wanderer). Fed and handled well,
they give more and better. Neglected, they get ill, with signs, or walk off and are found in a neighbour's beans. They may be sold to a butcher;
the game says so plainly and shows nothing (Q-1181). Feeding and handling have their minutes too, and the check of 4.2 holds for them.

**Breeding** (Q-1191):

- **Kinds have varieties**, two to four in a package: a hen that lays much, one that stands the cold.
- **An animal has up to two points it can hand on**, from a closed list: gives more, gives finer, hardy, early, calm, a colour. A young one gets each of its parents' points
  or not, by a seeded roll, and now and then one that neither had. You are told who its parents were, not the odds.
- **Young ones take time.** They are carried, born, small, then grown, by days the package gives. A small one eats and gives nothing.
- **Choosing over generations** is the long game. After three or four you may have a line that is known for something, and you name it. People come to buy from
  it, or ask for a loan of the ram.
- **Too close is bad:** parents that share a parent have weaker young. So you need a neighbour's animals, or a journey to find new ones.
- **There is room for so many** and no more: the shed and the feed are the limit, and the herd is at most a few dozen.

Plants work alike: seed from your best beds, up to two points, a name. It is one rule for both. In space it is specimens, in Vesper-9 insects and cultures in a vat.

### 5.2 Making that waits

Today a recipe takes your hours. New is one that takes *its* hours: start it, go away, come back. It holds a cask, a rack or a
tank while it does. Today a made thing is worth at most a quarter more than what went in. Waiting may go above that, up to twice, since a cask
in use for a season is a real cost and few people buy fine things. The limit is the number of casks and buyers. (Q-1177)

### 5.3 Keeping what you brought in

Today a market's food loses two thousandths a day, and what the hero carries never spoils. On a holding, time matters (Q-1190, Q-1198).

**Three ways a thing keeps,** and the crop or recipe says which:

| | Examples | Keeps, in an ordinary shed |
|---|---|---|
| **Fresh** | Greens, berries, milk, fish | Days: full worth at first, then plain, then compost |
| **Stored** | Grain, roots, apples, wool | A season or more, if dry |
| **Preserved** | Dried, salted, smoked, jarred, cheese, frozen packs | A year or more |

**Where it lies** changes that: a shed; a cool cellar (fresh things keep about three times as long); dry storage for grain; cold storage, by ice, power or the outside of a hull
(about ten times). **Cold needs something every day.** When the ice or the power is gone, things go back to how they keep in a shed, from that hour. Rats, damp and thieves
are troubles of a store as blight is of a bed: a cause, a sign first, two answers.

**In a store** what came in on one day with one quality is one lot, and lots are used oldest first. The page says what will turn next and when. A few large lots
are joined, so a store stays small in the document.

**Three things follow:**

- **Fresh food can't travel far.** Greens reach the next village, not the city six days off. What goes to other towns is stored or preserved. So the salt, the drying rack
  and the cold wagon open the far markets, and a cart with ice or power costs what that costs.
- **Harvest is a race.** Forty squares of ripe berries want hands for preserving on the same two days. Neighbours come for that.
- **It is how a genre bites.** On a station a dead cooler is an emergency for everybody. After the end of the world, a cellar that keeps is worth more than a field.

**Only what you grow, keep or make on a holding spoils.** Bread and rations bought in a shop stay as they are, or every adventurer would have to look after their pack.
Something carried away from the holding goes on ageing: such an item in the pack has its day and its quality on it, and two lots only become one if both are the same.
One sold is the market's and ages by its rule. (Q-1201)

## 6. One set of rules, five kinds of work

Not only farms. The five kinds cover all the sites in the owner's list:

| Kind | How it works | Stands on |
|---|---|---|
| **Grow** | Needs met day by day, then a harvest | New (section 4) |
| **Keep** | Living things with trust, fed every day | New, beside the companion's rules |
| **Draw** | A stock in the ground or the water that runs down and may come back | The stands of professions.md, 8 |
| **Make** | Goods in, hours or waiting, other goods out | The recipes of professions.md, 5 |
| **Run** | Uses something every day to give something every day: power, clean water, air, computing | New, small |

Each site has the properties the owner listed (what goes in, what comes out, who works there, how much it can do, what it depends on,
whose it is, how it stands), whichever kind it is. "How it stands" is the condition that places have now: whole, damaged, shut, ruined.

**The activities across genres:**

| Activity | Kind | Fantasy | Cyberpunk | Space | Modern | Post-apocalyptic | Steampunk |
|---|---|---|---|---|---|---|---|
| Farming | grow | Fields, orchards | Grow-rooms, algae vats | Bio-domes, bays | Fields, greenhouses | Survivor gardens | Glasshouses on boiler heat |
| Animals | keep | Hens, sheep, bees | Fish tanks, insect racks | Fish, specimens | Dairy, poultry | Goats, rabbits | Horses, messenger birds |
| Mining | draw | Ore mine | Scrap, old data | Asteroids, ice, gas | Quarry, logging | Salvage yard | Coal |
| Fishing | draw | River, coast | Canal, farmed fish | Seas of another world | Boats, quotas | What the lake still gives | Steam trawler |
| Hunting | draw | Beast grounds | Bounties, stray machines | Alien wildlife | Licensed seasons | Hunting for the pot | Great beasts |
| Crafting | make | Smithy, brewery | Cyberware shop, synthetics | Fabrication lab | Workshop, small factory | Repair bench, still | Clockwork, mill |
| Research | make | Wizard's tower | Corporate or back-room lab | Science station | Laboratory | The last library | Inventor's workshop |
| Power and water | run | Watermill, well | Tapped grid, generator | Reactor, air loop | Solar roof, mains | Purifier, windmill | Boiler house |
| Trading | exists | Market, caravans | Street and black market | Trading station | Shops, contracts | Barter post | Exchange, railway |
| Transport | exists | Stables | Garage | Spaceport | Van, lorry | Handcart, convoy | Airship, rail |
| Housing | exists | Cottage | Flat | Habitat module | House | Shelter | Terrace |

"Exists" means the engine has rules for it today, which this plan uses and doesn't copy. **Farming is built first and to the bottom.** The others get the
same depth one at a time (section 14): six shallow activities would be worth less than one deep one.

## 7. What makes each genre its own game

If only the names changed, a grow-room would be a field with purple light. So each genre has **its own source for the four needs, and its own
pressure**, which changes what a good player does:

| Genre | Water, light, warmth, feed come from | What goes wrong | What you think about all day | People you deal with |
|---|---|---|---|---|
| **Fantasy** | Sky, river, dung | Frost, drought, blight, beasts driven out of the hills, a curse in the soil | The weather | The landlord, the miller, the priest, whoever knows the old ways |
| **Cyberpunk** | Meters: power and water by the unit, at prices that change by the hour | Brown-outs, price jumps, a raid, a hacked controller. **Seed is licensed: growing somebody's strain without paying is a crime** | The bill, and who knows | The super, the fixer, an inspector, the woman downstairs your pipe leaks on |
| **Space** | A closed loop: plants eat what people breathe out and wash off | A leak, a dead pump, a late supply ship, a blight in the only bay | Balance. **Your crops are the crew's air** | A crew who can't leave, and neither can you |
| **Modern** | Sky, mains, bags from a shop | Weather, debt, an inspection, a buyer who cancels | Contract and loan dates | The bank, the co-op, a chain's buyer, the family who sold up |
| **Post-apocalyptic** | Rain you don't trust, water you cleaned, soil you made | Poisoned ground, raiders, thirst. **Seed can't be bought; it is found, saved or begged** | What to eat and what to keep for sowing | Everybody who is hungry |
| **Steampunk** | Boiler heat, pumped water, lamps | Burst pipes, smoke that dirties the leaves, dear coal, a strike | Pressure: more heat, faster growth, sooner a burst | Engineers, a union, an investor |

**The same spring in Vesper-9.** You rent a room behind a noodle shop: twelve racks, a leaking tank, a power line that isn't quite yours. No weather
ever comes. Instead the price of power doubles from six to ten in the evening. The basil wants sixteen hours of light and doesn't care which, so the lamps rest from
two in the afternoon until ten, and you sleep badly in purple light. The strain that sells is
Helix's; a friend has a copy with the marker cut out. The neighbour below comes up about the damp, stays for tea, and turns out to have
grown food on a balcony before the towers. When the lights go out across the block you have a battery for the lamps or for her
oxygen, not both.

The same rules did all of that: four needs, their sources, hours with a price, a crime, a neighbour.

**What a genre's package holds,** all of it data: the words, the crops and animals with their varieties, where the needs come from and what they cost, the
troubles, the tools and machines, the ways to store and preserve, the recipes, the sites it may have, the traits of ground, and the look for the pixel view.

**Which package a world gets.** Its author says. Otherwise the world's era decides, by the table that exists (`rules/eras.py`). That table
puts cyberpunk and space in one era, `future`, so it isn't enough by itself: words like station, colony and ship choose the space package.
An author can replace any part, and World Forge fills one in for a new world.

**Only fantasy and cyberpunk have worlds that ship today.** The other four are written as packages and tested on small made-up worlds, until somebody makes a
real one. (Q-1185)

## 8. The people: what Omnix does better

A farming game's people usually stand where their timetable puts them, like two gifts a week, and say the same line in the same
rain. These have wishes, ties, jobs and memories already. So this part is where most of the depth should come from.

### 8.1 What people know, you learn by asking

There is no wiki, and the game says so. What isn't on the page is in somebody's head:

- the traits of a piece of ground, the cause of a trouble, a better way to do something, a strain, a recipe, who buys what in the next town;
- **who knows it follows from their life**: whoever worked that ground, holds that trade, came from that town, or was told by one who did;
- **whether they tell you** follows from what they think of you, as with lessons today. Some want something for it. A few are wrong, and believe
  it. If someone told you wrong, that shows in the beds, and you can go back and say so.
- What you have been told is written on the page, with who said it.

Everything can also be found out by trying. Asking is faster, and it is a reason to know people. (Q-1183)

### 8.2 Hired hands are somebody

- **Anyone of the town may be asked:** out of work, unhappy where they are, a neighbour's child, someone the watch would like to talk to. They answer as
  themselves. They may ask for more, or for something other than money, or say no and why.
- **They are really there.** Their day changes, they walk to your gate in the morning, and their old place is empty if they came for good or you took hours of their shift. You can work beside them, and talk.
- **They work by your rule.** The same acts, the same minutes for a square (4.2), the same trade with the same levels. Somebody who is only learning takes half as long again as
  the able; a master a quarter less, and sees trouble earlier. **Their wage goes by the same measure:** a learner gets two thirds of the able's, a master a third more, so none of them is a bargain and none a loss. **That holds for the hero in just the same way**: it is what skill is, not a bonus for having staff.
- **What sort of person they are shows in the work:** the careful one is slow and never misses a sign, the proud one doesn't ask, the lonely one talks and gets less done, and needs that.
  It moves time or attention a little, one way and the other, never only for the better.
- **They change.** They learn, and are taught by you. They fall in love with the carter. They get tired of being told. After a year Tam might want a share, a raise, or a
  stall of their own **selling what you taught them to grow**, and you'll have helped to make your rival.
- **They go for reasons you could have seen:** unpaid, worked too hard, insulted, needed at home. They say so first.
- **Everything of it is remembered**, by them and by those they tell. A name for paying late makes hiring harder.

**What the engine keeps of a hand,** and where it acts:

| Kept | What it does |
|---|---|
| Wage, and days paid and unpaid | An eighth of the place's day wage for each hour, by their skill. After a week unpaid they say so; after two they go |
| Hours a day | **As many as there is work for that day, from two to ten** (Q-1261). That is the usual agreement. **On a day with less than two hours of work they don't come:** the work waits for the next day, unless it can't (a dry bed, a hungry animal), and then the day costs two hours. More than ten is counted as too much. Somebody may want a steady place instead, eight hours whether there is work or not: it costs you more, and they stay longer |
| When | The hours you agreed. **Their free hours come first.** Somebody with other work gives you a morning or an evening and keeps that work; only somebody who comes for good gives it up. **Agreed hours are a plan like any other:** in them nobody stands in for a colleague, and they count toward the twelve hours in one go and the seven hours of sleep ([people's own time](peoples-own-time.md), section 4). Hours you take from their shift are an absence at their own counter |
| Tiredness, from the hours of the last week | Slower work and missed signs, and then illness by the rules that exist. A day of rest mends it. The hero's own tiredness works as it does now |
| Practice in the trade | Grows with work, faster beside somebody who teaches. Better skill asks for a better wage |
| What they think of you, and of each other | As everywhere: who stays late in a storm, who won't share a shed |

**There is no bar for contentment.** Whether someone is content is a list of reasons made from this record ("unpaid for nine days", "taught to graft", "Lisbet left"). Those reasons decide what
they do, they are what the person says when you ask, and the page shows them once you have been told.

### 8.3 You tell them in your own words

You say or type what you want done. The model reads it into **standing orders** from a closed list: which beds, in what order, what to do about
trouble, what to sell to whom, what never to touch. The page shows what was understood, so you can put it right. The rest of what you said they remember as something you said.

Where nothing was said, they do what someone like them would do, and that is recorded with its reason. An order against their nature is taken up,
refused or quietly not done, and there is always a sign of it.

### 8.4 They tell you what happened

When you come home there is a page of figures, and there is Tam. Tam's account is written from the record: what was done, what went wrong,
who came by. The model finds the words and can add nothing. Somebody afraid, or ashamed, or stealing leaves something out. **What they leave out
can always be found**: in the figures, in the beds, or from the neighbour. (Q-1184)

### 8.5 The neighbours

- **They have work and likes of their own.** One of them grows beans on her day off and is better at it than you. Who does what is [activities.md](activities.md), section 6.
- **Shared things.** The stream, the lane, the bull, the power line, the air. What you take, they miss.
- **Help is owed.** People come for the harvest because you came for theirs. That is a debt of days, kept like others.
- **Trouble crosses fences**, in both directions: blight, goats, smoke, fire.
- **Bad blood** can end in a cut fence or a word to the inspector, by the plans that people make today (`undertakings`). There are signs first.

### 8.6 Family

A spouse has an opinion about the orchard. Children do small jobs, learn the trade and, once grown, want it or don't. A holding can be
handed on to an heir, by family.md's rules, and the story of who kept it goes on. A child born during the campaign is grown two years after their birth at the Brisk pace, and can be that heir ([family.md](family.md), section 8; Q-1260).

### 8.7 What the town becomes

- **You feed it, or you don't.** In a bad year the grain in your barn is a decision: sell it at the high price, at the old one, on credit, or
  send it to a town that pays more. People know what it cost them, and the news travels.
- **You employ it.** If you fold, the people you paid are out of work, and that starts plans of their own.
- **You are noticed.** By whoever rules, for the tax; by a guild; by thieves.
- **It celebrates.** Fairs and their contests exist (leisure.md); what you grew becomes something to enter. The judge remembers last year's row.
- **It names things.** The road past your place, the inn's soup, a pear.

### 8.8 Gifts that mean something

Somebody who said once that their mother grew quinces is given a quince. No list of favourites: it counts because of what was said and by whom,
and the memory exists already.

### 8.9 Stories come out of it

Lives and quests may use what has happened here: the buried thing in the corner, the empty farm's last tenant, the strain somebody wants back.
They are offered by the parts that do this now (life stories, deep quests, delayed consequences). This plan gives them facts and writes no story of its own.

### 8.10 From your hand to their own farm

**This is something the plan aims for, not something that may happen by luck:** a person you hired can end as a farmer beside you. (Q-1193)

| Step | What has to be true | What you see |
|---|---|---|
| **Learns** | Weeks of work, somebody who teaches | Fewer mistakes; asks why, not only what |
| **Is worth more** | A better trade level | Asks for a raise, or gets an offer elsewhere and tells you |
| **Belongs** | Ties with the others there | A friend, a quarrel, someone they came to work for |
| **Saves** | A wage above their keep, for a season or more | Mends the old coat instead of buying one |
| **Wants something** | Someone who would want it. Others want a share, a family, the sea, or to stay | Walks past the empty holding on the way home |
| **Asks** | Trusts you enough | A loan, your word with the landlord, seed, or only your blessing |
| **Goes** | With you or without you | A gate of their own, with their name over it |

**What was between you decides what comes next.** Helped and well paid: a partner who lends you a hand at harvest, shares a cart, sends you customers. Held back or cheated: a rival who knows your
soil, your buyers and your recipe. Most are somewhere between, and it can change.

**What it needs from the engine:**

- **Savings, for the hands you hired and nobody else.** Part of each wage goes into an account of theirs in the coin book, `savings:<person>`, as a plan's pot has one now, and not into the town's households. Today nothing may say that a person has
  savings ([undertakings.md](undertakings.md)). This would be a small exception, for people the hero pays, not a purse for everybody. It stays theirs when they leave or are sent away; if they die, or a year goes by
  without wages from you and without a plan for it, it goes to the households of their town. (Q-1200)
- **A larger loan.** Today the hero can lend a person ten days' wages at most, for up to ninety days. A holding needs its own terms: more, over several seasons, with the holding as the pledge.
- **Their holding is real,** with ground, crop and output, worked out more simply than yours: by the field, not by the square. Two or three such people a settlement, so that days stay cheap.
- **Their hands and their troubles are their own.** They may do better than you.

The same steps make a technician with a rack room of their own, a station's second gardener who gets the new bay, an engineer who opens a boiler house.

## 9. When you hire, and when you leave

1. **Your own beds.** Until about forty, a morning's work.
2. **A hand for a morning.** Sixty beds are a little over two hours: some 2.3 copper of wages for about 1.8 units, worth 2.8 at the market. For a whole day the same person costs 8, and you would lose by it. So your first hand comes for a morning, for the days you are away, and has other work besides.
3. **Fields.** The work of 4.2, paid by the hour like the rest: about five hours a day while a field grows, and four hands' days when it is brought in and sown again. That comes to one hand for each field on average. **Paid for eight hours every day, that hand would cost a sixth more than a field sown in one go brings.** Sown in four parts, a field gives steady work of nearly eight hours a day, and a steady hand about pays for themselves.
   With a field and sixty beds one person has nearly a full day. Ripe grain waits for a week and then starts to spoil, so the harvest
   wants everybody: neighbours who owe you a day (8.5), and hands from the farms round about, paid by the hour and only for harvest (Q-1253). Those farms lend half of their hands at most on one day, or a hamlet with four of them would have no bread made. In a hamlet a field so takes two days or more, and the week allows it. Who has a counter to keep stays at it.
4. **A foreman.** Somebody you trust gets the orders and hires the others. You talk to one person.
5. **It runs, and it is still yours.** What comes to you are the things only you can settle: two hands who can't work together, a contract, an
   offer to buy you out, a fire.

6. **More than one.** A second holding in another town, with a foreman you trust there, and later a third (Q-1196). You hear from them by letter and by carter. You are
   where you are: what you can't see, you are told.

**You can stay at any of them.** Twenty beds and no employees is a whole game, not a failed one.

**What a hand is worth to you.** With hand tools, a hand on ordinary crops brings only a little more than their wage: about a seventh of what they make is left, as for every maker in the
world's economy now, and seed and rent take most of that. So ten hands with hoes don't make you rich. What does is what they work *with* (9.1), what they make of the harvest (5.2), and where it is sold (section 10).

**Adventurers can have a holding too.** Without a hand or a neighbour, beds that need water don't survive a long journey. The page says how many days yours can
be left. A bed that was lost costs seed and time, never the holding. **Nothing here requires you to come home on a given day.** (Q-1175)

**While days pass** (`after-hollowmere`, section 2) your own daily care goes on as part of the stay. Nothing there does that yet; it is a new part of a day that passes. Each morning you do the round: first what is dry, then what is sick, then what is ripe,
as far as the day's ten working hours go, and they are used up by it. It holds as long as you sleep at the holding or elsewhere in the same settlement, with the way there and back counted (Q-1254). You can sleep at the holding only if it has a house or a room to
sleep in. The stretch stops for a ripe harvest, for the first sign of trouble, and when somebody wants to leave.

### 9.1 Tools and machines, in five stages

A machine takes minutes away from an act. It adds nothing to the harvest and changes no price. (Q-1195)

**It costs half of what it saves.** What it eats in a day (feed, coal, power) and the mending together come to about half the wages of the hours it saves, and its price is what the other half brings in two years. Every package
sets its machines by that, and the check of 4.2 holds them to it. For one hand paid by the hour, with ordinary crops at wholesale, before seed, rent and tax (together about a tenth):

| Stage | Fantasy | Cyberpunk | Space | Steampunk | What it takes over |
|---|---|---|---|---|---|
| **Beginner** | Can, hoe, basket | Jug, clip-on lamp | Hand sprayer, trays | Can, hand pump | Nothing |
| **Developing** | Big can, cart, frames, shed | Timer for the lamps, tank, rack | Feed lines for each tray | Pressure hose, barrow on rails | A row at a time; carrying |
| **Established** | Channels, ox and plough, glasshouse | Controllers, pumps | A bay that waters itself | Steam pipes, heated glass | Watering; turning the ground |
| **Advanced** | Water mill, seed drill, press | Pickers, a processing line | Robots that tend and harvest | Harvester, boiler-driven press | Harvest and making |
| **Master** | A mill and carts of your own, several crews | A floor that runs by night | Several bays on one plan | A works with its own boiler house | Most of the work. Not the deciding |

| Tools | Minutes a square | Squares a hand keeps | Left of what is made |
|---|---|---|---|
| Hand tools | 28 | 200 | 15% |
| Watering done by channels or pumps | 16 | 360 | 33% |
| Watering and turning (*established*) | 12 | 480 | 39% |
| Harvest too (*advanced*) | 8 | 720 | 45% |

*That* is where a farm's profit comes from: with four fields it is one or two hands instead of four. The modern and post-apocalyptic packages have the same five stages: from hose to tractor to combine, and from bucket to wind pump to a
harvester somebody got running again.

**A machine never takes the people's place altogether:**

- **It does what it was told, and notices nothing.** It waters a bed that is drowning. Signs are seen by somebody who walks the rows.
- **It wants something every day** (feed for the ox, coal, power) and **looking after** (Q-1192). Machines wear by the hours they run. They tell you first: a noise, a drip, a slower morning.
  Looked after, they don't break down by surprise. Left alone, they stop, and the work comes back to your hands. Hand tools don't wear, as weapons and clothes don't.
- **Somebody has to know it:** a smith, a mechanic, an engineer, who lives in the town, has other customers and an opinion of you.
- **It costs people their work,** and they and the town notice. Some leave, some learn the machine, some meet you at the inn.
- **It breaks differently in each genre:** a miller's quarrel over the stream; a controller somebody got into; a robot waiting for a part on a late ship; a boiler with too much in it.

**Growing with what you build** (Q-1194): the holding itself grows by rooms, ground and machines, each paid for and built in its season, by building-and-places. A season is a good time for some of it, dry
weather for channels, winter for repairs. None of it is given for a date reached.

## 10. Selling: the town has only so much money

What all households of a place spend in a day at the usual prices, worked out from the figures in the code
(in copper; the class of a town and the state of its market move it):

| | Food | Drink | Cloth | Medicine |
|---|---|---|---|---|
| Village, 60 households | 120 | 60 | 60 | 15 |
| Town, 300 | 600 | 300 | 300 | 75 |
| City, 1,500 | 3,000 | 1,500 | 1,500 | 375 |

A day's wage is about 8 copper in an ordinary place. Three things follow, with no rule written for them:

- **Forty beds feed a household.** A little over one unit a day (4.2): your own table, or not quite two copper at the market for an hour and a half of work. The same beds with good greens sold to the inn
  bring two or three times that, for as many baskets as the inn wants.
- **Two fields are already much for a village.** They make about 12 units a day. The village eats 60 and grows 78 already. Selling by hand, you see the price sink with each unit, to 0.6 of the usual at worst, and the
  sellers' coin runs out. A town that eats 300 and grows too little of it hardly notices four.
- **Dear things have few buyers.** A village wants medicine for 15 copper a day. Herbs make you rich only if a city can be reached.

**So growing means reaching further,** and each step brings its own people and its own risk:

| Way | What you get | What it costs |
|---|---|---|
| To the inn, a cook, a neighbour | The most for each basket; a few baskets | Time, being liked |
| To the market | Wholesale, three quarters; less each time. Fresh things only as many as the place eats fresh (4.3) | Nothing |
| **To the merchant at your gate** | Wholesale. They take it where it is wanted, with the caravans that exist | The profit is theirs. They come for the town's market day, or when somewhere is short |
| Your own cart | The price over there | Days, the road, bandits, customs, and what won't keep that long (5.3) |
| A carrier | The price over there, less a tenth of its worth for each day of road | It may not arrive |
| **A contract for the season** | A fixed price for a fixed amount | For what you can't deliver you owe a tenth of its price, and it is remembered |
| Your own caravan | All of it | A crew, guards, a loss that is all yours |

**What is yours stays yours until it is sold.** The store lies in the holding's own row and nowhere else. It is not a maker's stock: that goes to the shops every night, any caravan may load it, and what is over the town's room for it is thrown away.
Grain that can be kept for the spring can't lie there. Goods come into the market only by a sale. Sold by hand, one change does all of it (an offer at night takes two, below): it takes the lot from the store, gives the shop the units and moves the coin out of the shop's account.

- **By hand,** yours or a hired one's at the counter: the price sinks with each unit, as for everything the hero sells now.
- **By offer,** when nobody stands there: "sell up to so much a day, for no less than so much". The economy's night, which gives makers' goods to the shops at wholesale, takes offers too, up to what the shops have room and coin for. What isn't
  taken stays in your store and ages there. The offers are handed to the economy's day as politics' demands are now, and its answer says what was bought and paid. Two changes in one step carry that out: the economy's own, with units and coin, and `StoreSold`, which takes the same lots from the store. A test holds that the units of the two agree.
- **Who gets the room.** Today the village's makers go to the shops one after the other, by their names, until the shelves are full. With you among them the room would go to whoever comes first in that list. Instead it is shared by **what each seller makes in a usual day** (Q-1252): a maker's
  output, and for you the average of what you brought in over the last year, or since your first harvest if that is shorter, but over thirty days at least. So a barn filled in autumn can still be sold in spring. An offer is only the most you would sell; writing "everything" gains nobody a bigger share. What one leaves of its share goes to the others.
  With 61 units lacking, a maker of 78 a day and you at 12, eight of yours are bought. So your fields do take something from the farm beside you, by degrees, and its people say so. In a village a day from a town they aren't ruined by it: what it can't sell at home the market day's wagon takes.
- **Merchants** load from offers as well, at wholesale: first what the shops have over, then makers' stock and offers, shared as above. What is offered counts when the economy asks how much a place has to spare. For a village one day from a town that is every market day, as it is for the other farms now. Elsewhere a caravan leaves only when home holds more than one and a half times what it
  needs *and* the other town less than half, which is too seldom to live on. There you need your own cart, or a contract.
- **A contract** is new. The buyer is a shop of the far town that deals in the thing, or a merchant of yours, with an account in the book. It says how much on which days, at which price.

  | | The rule |
  |---|---|
  | How big | The buyer sets the coin for the next delivery aside when you sign, and again after each delivery, into the contract's own account. They can't sign for more than they can set aside, so a small town makes small contracts |
  | Who buys | A shop of the far town, and you bring it or send it by a hired carrier, whom you pay; or a merchant of yours, who fetches it at your gate and sells it on at their own risk. A shop buying through a merchant is two bargains and isn't a contract |
  | They can't set it aside | They say so before you send anything, and the contract is over with no blame on you |
  | You bring too little | You are paid for what came, and owe a tenth of the price of what is missing. The missing goods themselves are written off: the next delivery is the next one's amount. It is remembered; two short deliveries running end the contract |
  | The road | Whoever carries it bears the loss: from your gate on the merchant, all the way if you or a carrier you hired bring it. A load robbed on its way is late, not short, for a week. Bring the same amount within it and nothing is owed; after that it is a short delivery like any other, and can be the second running. What still comes later is taken as part of the next delivery |
  | A late load and the next one | Never fall due together: as long as a load is late, its coin stays set aside, and all later deliveries move back by as many days, seven at most |
  | The end | What still lies set aside goes back to the buyer, when the contract runs out or is broken off, whoever's fault it was |

- **The till.** A holding has an account of its own in the coin book, `till:<holding>`. What is sold while you are away goes in, and what is due comes out, in this order: wages owed, today's wages, feed and power for what lives, rent, tax, mending. You put coin in and take it out when you are
  there. What it can't cover is owed and written down, and your purse pays it only if you are in the settlement and have said it may. A thief can take what is in it.
- **Prices move with time** (Q-1199), and most of that exists: food is dearer in winter and cheaper after the harvest, a bad year or a closed road can treble a price, a full market
  lowers it. New is only that you can wait, if what you have keeps. In an ordinary year the seasons move a price only a little, so waiting may bring no more than the storing cost; the barn is worth much in the bad ones, and people notice who has one. Vesper-9's prices by the hour are for power, not for food.
- **Nobody works twice.** The town's makers take their hands from its households, a pool that is a number. But that pool is never empty: posts are at most four fifths of the households. Taking a person out of it would change nothing.
  So a deduction **names the employer they left**: that maker or shop has one filled post fewer, in what it makes and in the wages it pays, and **only for those of their working hours that you take**. An hour that was free costs nobody anything, and somebody who was out of work is deducted nowhere: nobody lost them.
  The hands of a harvest day are taken the same way from the posts of the farms round about, for that day, output and wages both, half of the posts at most. **One function says whose account it is:** the shop at their place of work, else the maker in their settlement of what their trade makes, else nobody. The economy counts filled posts as whole numbers; the deduction is made after that, in thousandths, and making and paying both read the result, so that the households get together what they always get. One list holds all such deductions, for every activity (activities.md, section 5).
- **Coin is never made.** Each payment comes out of somebody's purse, as everywhere in the economy.
- **It costs to be big:** rent, wages, feed, seed, repairs, tax by the laws of the place. (Q-1176)
- **The world can answer.** A rival lowers their price. A lord wants a tithe. A town living off your grain has an opinion about its price. An embargo shuts
  the good road in the best year.
- **The one thing to prevent is money for nothing:** no way to buy and sell the same goods round in a circle for a gain without time, distance or risk. That
  is tested for.

How rich can one get? As rich as the towns within reach can make you. **What that is in coin has to be simulated before anything is sold to far towns** (section 13).

**The long road,** for whoever wants it: a strip, a respected farm, hands, a second place, carts that go regularly between four towns, a warehouse, a say in what the council does about the
bridge. Each step stands on something that exists or is planned here: holdings, foremen, contracts, caravans, politics. **Influence isn't a number you buy.** It is that people's bread, wages and debts run through
you, and that rulers, guilds and rivals act on it. It comes late (step 10), with a note of its own.

## 11. How it plays in each view

**The pixel view.** Your holding is one place on the same kind of grid as the town. You walk, face a square, press. The tool in your hand decides
the act; holding the button carries on along the row. Drooping, ripe, spotted and dry can be seen without opening anything. Animals
wander. The people who are there are really there.

**One holding, shown twice.** The pixel view and the map view are two pictures of the same rows in the campaign. Neither keeps crops, a store or a clock of its own. All the pixel view has is
the acts it hasn't sent yet, and if it is closed those are the only thing lost.

**The page shows and asks; the engine decides** (pixel-view.md). So it doesn't wait on each square:

- What an act does to a bed is known beforehand, so the picture changes at once.
- The acts are gathered and sent as **one turn** when you pause for a moment, when there are a dozen, or when you leave or speak. A turn without the
  model took 88 to 184 ms in the pixel plan's measurements.
- Anything with luck in it (a rare seed, a fine harvest) shows when the engine has answered.
- If the engine refuses something, the square goes back, and the page says why.
- **Walking costs time there** (pixel-view.md, 5.1: a minute for four squares), so the two views must not count the same step twice. An act's minutes (4.2) already hold the step from one square to the next. So for each gap between two acts of one round the first three squares are free,
  and whatever is walked beyond that costs what walking costs anywhere. Three squares saved at one gap don't count for the next. **One function works that out from the squares in their order,** for the hand's round and for "do the round", which goes along the rows and also pays for its gaps when the thirsty beds lie scattered.
  Fetching water is in the two minutes of watering, in both views: the way to the well with an empty can, and back with a full one, is free. The acts travel with the walk they were done on (pixel-view.md, section 11).
- **A turn of tending is a quiet one,** in both views: it writes no scene and isn't counted among the turns played, as with walking. The walk is sent every ten game minutes, which usually comes before a dozen acts, and takes the acts with it.
- No act of tending calls the model. Only talk does, and the telling of longer stretches.

**The map view.** A page for the holding: the beds as a grid, with select and act; "do the morning's round"; the store, the people, the orders, what you've
been told.

**In words.** "I water everything and pull up whatever has spots" is one turn, through the reading that exists.

**The two don't compete:** each round done by walking or by one click costs the same minutes and gives the same harvest. (Q-1179)

## 12. In the engine

**Names.** `holding` already means a house, a stall or a stake of the hero's in the code (`HoldingChanged`, the book's `holdings`), `stock` is something one does with a stall, and `grow` is the hero's own levelling. So the code
says **steading** for what this note calls a holding. A rented strip is a row here, not one among the hero's properties; its rent falls behind, is warned of and ends in being put out by the same days of grace as a rented house.

**State.** One new section, `steadings`, with a row for each: its place, terms, patches and ground; its beds and fields; what is kept; its
store by lots and what stands waiting; machines and their hours; hands, their record and orders; until which minute it has been worked; what the hero has been told of it. A bed is a small row (crop, patch, days grown, days without, moisture, richness, sign). A field is one row
with counts for each of its parts, four at most: squares dry, sick, lost, plain, good, fine, and how many of them lie in which patch. By a rough estimate 60 beds come to under 6 KB. Coin is only in the coin book: two new kinds of account, tills and savings. That needs a new document version and its upgrade;
campaigns without a holding get an empty section.

**Changes,** each written only by the reducer: `SteadingTaken`, `SteadingLeft`, `BedsTended`, `SteadingDay`, `KeptChanged`, `WaitingMade`, `HandHired`,
`HandLeft`, `HandsWorked`, `OrdersGiven`, `ToldOfGround`, `MachineChanged`, `StoreChanged`, `StoreSold`. A round is one `BedsTended`, not forty. What was brought in is kept for each good as twelve sums of thirty days, for the share in section 10. Coin moves by `PurseChanged` and the book's own transfers,
and practice by `TradeChanged`, whose closed list of seven trades gets an eighth.

**A hand by the hour keeps their job.** A row in the book of jobs holds one work, one place and one span of hours, and whoever has one is called by it. So `WorkChanged` is only for somebody who comes for good. For the others the hours they give you stand in the holding's row, and the function that says what a person's day is (own time's `day_of`) lays them over it, as it does with a stand-in's shift.
So a barmaid who comes on two mornings is still a barmaid, and is at the inn in the evening.

**Mechanics.** Three rows: `tend`, `steading` (take, leave, hire, orders, till) and `keep` (care for what is kept). Selling is trade's. Rules in a new package
`rules/steadings/`, pure, by subject: `needs`, `work`, `growing`, `keeping`, `kept`, `hands`, `machines`, `selling`.

**Work is one function.** `work` says how many minutes an act takes, from the act, the squares, the skill and the tool. The hero's turn, a hand's day, a field's day and a machine's day all ask it, and nothing else
in the package may name minutes. A test holds that a field of 200 and 200 beds take the same minutes for the same acts, and bring the same when nothing goes wrong. Trouble in a field is counted and in beds it has a place, so there the test compares the average over many seeds, within a tenth.

**When things happen.** Two clocks, so that somebody you stand beside really is working:

- **Hands and machines work up to the present minute.** A turn in the same settlement first lets them do what lies between the minute the row was last worked and now, in the order of their orders; minutes left over from half a square are kept. So at noon Tam has watered half the rows, you do the other half, and Tam goes on to
  the next thing. Working ten till noon and noon till two must give what ten till two gives: a test.
- **The rest is done at midnight,** for the day that ends: whatever hours nobody looked at; the weather or the meters say what was given, hour by hour; needs are counted; things grow; signs and trouble; animals; what waits; the store ages; wear; then the offers for the night.
- **The holding's midnight comes just before the economy's day,** so what is offered is sold at that day's price and the coin is in the till the same night. **What is due is paid after the economy's answer,** in the till's order (section 10), as shops pay their costs after the day's sales: so a day's sales can pay that day's wages.

Running n days gives the same as n single days, as the world's days are run one by one.

**Rolls** are seeded by the holding, the bed and the day, never by the turn, and named by purpose: `steading_trouble`, `harvest_quality`, `kept_mood`, `kept_young`, `hand_choice`, `machine_fault`.

**What an author writes:** the package's parts (section 7) and, for a settlement, its holdings with owner, land and history. A world that writes
nothing gets its genre's package and holdings from its settlements.

**The model** reads what the player says into acts and orders, words what people say and tell, and may propose the history of a holding or a crop's words, checked like all world text. It
never decides what grew, what was sold, or who did what.

**With other plans**

| Plan | What changes |
|---|---|
| professions | Its "out of scope: farming, fishing, breeding, hired hands" ends. Its success test, that no part pays better than adventuring, is replaced for holdings by section 10 |
| building-and-places | Sheds, cellar and glasshouse are rooms of a holding. The cellar was left out there because food doesn't spoil; now some does |
| world-economy | Its night takes offers beside makers' goods and shares the shops' room among them; caravans may load from offers; contracts with coin set aside; two new kinds of account |
| npc-lives, undertakings | `husbandry` is a trade that people have already, now with levels; the hero may be somebody's employer; a holding is something a person can want. Wages go to the households of the town, as with a stall, but for the part a hand saves (8.10) |
| living-nature | Beasts driven out come to a holding with animals or ripe crops. The companion stays apart from what is kept |
| crime and law | Unlicensed seed and forbidden crops are banned goods. Theft from a store is theft |
| pixel-view | A holding is a kind of place with a grid. The art is that session's; the package names what is needed |

**Settings.** `Holding troubles`: gentle, normal, harsh. (Q-1186)

## 13. How we will know it works

- **The economy is simulated before anything is sold in bulk.** A script runs a year, day by day, with the real rules, for a careful player with beds only, with two hands, with as many fields as the place allows and hand tools, and the same with
  each stage of machines; each in a hamlet, a village, a town and Vesper-9, with a good and a bad harvest. It prints what the player has, what an hour of theirs and of a hand's was worth, what each town's purses and
  stores look like afterwards, what prices did, and whether other makers lost their living. The rows for beds come with step 1, those for hands and machines with step 5, before either is played, and the owner sees the whole table before step 6 goes on to far markets.
- **Bands to begin with, to be corrected by the first run:** an hour in the beds with hand tools is worth one to two and two thirds of an ordinary hour (4.2), and 60 beds never bring more in a day because of a machine; the first season pays back its seed; a hand paid by the hour leaves what the table in 9.1 says, a seventh
  with hand tools and never more than half; a barn filled in autumn (1,500 units) finds buyers until the next harvest in a village a day from a town, every year; where no town is near, two thirds of it do, and the rest needs your counter, your cart or a contract; the wages paid by the village's other makers fall by a tenth at most in the first year; nobody's town is emptied of coin; no circle of buying and selling gains.
- **The loophole stays shut.** The test of section 12 (200 beds and a field alike) and the check of 4.2 (no hour worth many) run for every package.
- **The six packages** run through the same tests by the same code. A lint keeps genre words out of `rules/steadings/`, as AL021 does with worlds' names.
- **The day's cost.** The world's day with four holdings may take at most 5 ms longer.
- **Both views, one farm.** The same acts sent from either view leave the same ground, store, purse and clock. (Not the same document: one round is one turn on the page and several in the pixel view.)
- **Nothing twice, nothing lost.** Over a simulated year every unit that was harvested is in the store, eaten, sold, spoiled or stolen, once; and the coin book balances with its tills and savings.
- **Truth.** The narration gate gets cases for hands' accounts: nothing told that the record hasn't got, and what was left out can be found.
- **Is it fun?** Only the owner can say, so the first step is made for that.

## 14. Build order

**When it begins** (the owner, 2026-12-31): after the pixel view (its step 4 is enough, by its Q-1251), and after people's own time with [towns and homes](towns-and-homes.md). So the picture for step 2 is there already, the neighbours of step 3 have a day, an evening
and a house of their own, and the town has a plan with ground for holdings at its edge.

Each step works by itself. At a **stop** the owner plays it and says whether to go on.

| Step | What | Done when |
|---|---|---|
| **0. The bench** (outside the game) | On the pixel trial page: one strip, 20 beds, 4 crops, a can, weather, day and night, one neighbour. **It runs the real rule:** `needs`, `work` and `growing` are written as the game's own pure modules, with their tests, and a small local program lets the page ask them. No second copy in the page | **Stop: do you want to water it again tomorrow?** |
| **1. Beds** | Ground, soil, 10 crops for fantasy, the acts, a shed where fresh things age, the map view's page, selling to inn and market, the till, the trade; the first year of the simulation, for beds | A spring at The Market Road, from rent to first harvest, in both words and clicks |
| **2. In the pixel view** | The holding's grid and gathered turns, on the town the pixel view shows by then | The same campaign in both views, with the same harvest. **Stop** |
| **3. Neighbours and knowing** | 8.1, 8.5, 8.8; landlords as people | Somebody's word changes what the player plants. **Stop: do the people matter?** |
| **4. Vesper-9** | The cyberpunk package: meters and hours, licensed seed, racks, and the first machines (timer, pump) with wear | **Not one line of the rules changed for it.** If any was, the rule was wrong, and it is mended here, before there are six |
| **5. Hands** | 8.2 to 8.4, by the hour and for good; **the first field,** which one person can't keep beside their own beds; days away and the daily round, standing orders, offers, harvest hands; tools up to *established*, their rows of the simulation first | A hero goes north for a week, and the account they come home to is true. **Stop** |
| **6. Keeping, then far markets** | First cool and dry storage, drying and salting (5.3), and the full simulation. Then merchants, contracts, more fields, a foreman | **Stop after the simulation: are these the right sums?** Then: a holding feeds another town, and the coin adds up |
| **7. Animals** | Keep, varieties, young ones | A second generation, with its parents' points |
| **8. Things that wait** | Casks, racks, the cellar, cold storage; processing machines | A cheese started in spring is sold in autumn |
| **9. Mastery** | Strains and lines over generations, a name for something, fairs and contests, heirs (with them the coming of age of children born in play, if no other step has built it: [family.md](family.md), section 8); a hand's own holding (8.10) | Tam's gate, by a scripted two years. **Stop** |
| *Then the other sixteen activities* | *Fishing first, by [activities.md](activities.md), section 8* | *Each has its own note* |
| **10. The long road** | Holdings in several towns, a trade network, what power comes of it. Step K there | Its own note first |
| **11. Four more packages** | Space, post-apocalyptic, steampunk, modern, each with its own pressure. **Each comes with its whole genre,** steps L to O there, and not before | Each is played for one season by a script, and one is tried by the owner |

**Steps 5 to 9 are done only when both genres pass them,** fantasy and Vesper-9: a rack has hands, machines, waiting goods and heirs as a field has.

Vesper-9 comes fourth on purpose: a rule that was made for fields alone is cheapest to find then. People come before animals and casks for the same
reason: if they don't matter here, it's a copy of a game that is already good. Simple storage and drying come before far markets, not with the casks, because fresh food can't make the journey.

**What could go wrong**

| Risk | What is done about it |
|---|---|
| Watering becomes a chore | The bench first; bigger cans and channels early; "do the round" at the same price in time |
| The player stays home and the story stops | A holding gives reasons to go: seed, a cure, a buyer, somebody missing. Never a date to be home by |
| It makes the hero too rich | One table of minutes for everybody, the towns' coin as the limit, and a simulated year before exports are built |
| **It makes the hero too poor**, now that an hour is an hour | The bands of section 13 and Q-1202. If it isn't enough, yields go up a little for all, the world's makers too, never for fields alone |
| Spoiling and wear become nagging | Only for what a holding makes and for machines; a sign first; one line on the page with what turns next; the setting for troubles covers both |
| Hired hands feel like machines | Step 5 has a stop for just that. If so, they aren't added to; they are put right |
| Six genres, all thin | Two to the bottom first, four after |
| It collides with the pixel session | That session owns grid and art; this plan gives it a list and uses its door |
| It is very big, and the review made it bigger | Steps 0 to 3 are a whole thing by themselves. Breeding lines, machines and a hand's own farm are late steps, and nothing early waits for them |

## 15. Left out

- Chemistry of the soil in several parts, and genes: richness, traits, and two points that are handed on do the work.
- Holdings alone in the wild. Several holdings wait for step 10.
- A purse for each person. Only a hand's savings are counted (8.10); the rest goes to households, as now.
- A bar for how content a hand is, and tools, weapons or clothes that wear out.
- Shares, banks and companies as things of their own. Stakes and loans exist.
- Laying out sheds and fences square by square.
- Games of timing, for fishing too, until fishing has its note.
- Slaughter shown or told in detail.
- Real instructions for making drugs or weapons. A back-room lab makes invented things.
- Playing together with others.

## 16. Questions for the owner

All were decided as recommended by the owner on 2026-12-31: Q-1172 to Q-1202, and Q-1252 to Q-1254 and Q-1261 at the end.

| Q | Question | Recommendation |
|---|---|---|
| Q-1172 | One set of rules, with the genre as data? | Yes, and Vesper-9 in step 4 proves it |
| Q-1173 | Farming first and to the bottom, the other activities after it one at a time? | Yes |
| Q-1174 | Where can a holding be? | At the edge of a settlement; none alone in the wild, as with houses |
| Q-1175 | **Is it a home beside the adventures, or can it be the whole game?** | Either. Nothing forces you home, and nothing forces you out |
| Q-1176 | **How much may it earn?** | Whatever the towns within reach can pay, with no other limit. Professions keep theirs |
| Q-1177 | May things that wait be worth more than today's quarter above what went in? | Up to twice, by how long they waited |
| Q-1178 | Beds as single squares, at most 60, and fields as one piece? | Yes: 60 is about as much as one wants to do by hand |
| Q-1179 | Should walking and watering by hand give more than "do the round"? | No, the same. The hand's way must be better because it's nicer |
| Q-1180 | Is growing (`husbandry`) one of the hero's three trades at most? | Yes, else everybody has it. Anyone can grow without the trade, only plainer |
| Q-1181 | May animals be sold for meat? | Yes, to a butcher, told plainly, not shown. A setting can turn it off |
| Q-1182 | Can animals die? | Of old age and of long neglect, with signs over days. Never by surprise |
| Q-1183 | **Should soil traits and causes be hidden until somebody tells you or you find out?** | Yes. It is what makes people worth asking |
| Q-1184 | **May hired hands leave things out, idle or steal?** | Yes, seldom, by who they are and how they are treated, and it can always be found out |
| Q-1185 | Four genres with no world to play them in: write the packages now? | After step 9. Until then, only their tables here. **Later the same day** the owner fixed when (Q-1233): each with its whole genre, after all seventeen activities stand in fantasy and Vesper-9 |
| Q-1186 | A setting for how hard troubles are? | Yes, three steps |
| Q-1187 | Should people of the world have holdings that work by the same rules? | At first they stay figures of the market, but for the neighbours next to yours, whose ground is real |
| Q-1188 | What starts first, given `after-hollowmere` and the pixel view aren't finished? | The bench now, step 1 after `after-hollowmere` is merged, step 2 after the pixel view's town. **Changed by the owner on the same day:** the pixel view first, then people's own time, then all of this, the bench included |
| Q-1189 | Unlicensed seed and back-room labs in Vesper-9: in the game? | Yes, as banned goods with invented names, by the crime rules that exist |

Q-1190 to Q-1199 come from the outside review, which said yes to all of them; what is added here is how far. Q-1200 to Q-1202 come out of this revision.

| Q | Question | Recommendation |
|---|---|---|
| Q-1190 | Do harvests spoil, and can they be preserved? | Yes: fresh, stored and preserved (5.3) |
| Q-1191 | Choosing animals and plants over generations? | Yes, with two points at most that are handed on. Young ones in step 7, lines in step 9 |
| Q-1192 | Do things wear and break? | Machines only, by genre, always with a sign first. Hand tools and gear don't |
| Q-1193 | **Can a hired hand end up with a holding of their own?** | Yes, as an aim of the plan (8.10), two or three in a settlement |
| Q-1194 | Does the holding grow and improve over the seasons? | Yes, by what you build and pay for, not by a date |
| Q-1195 | Machines? | Yes, in five stages. They take minutes away and never the deciding |
| Q-1196 | Holdings in several settlements? | Later, step 10, with a foreman in each. The state allows for several from the start |
| Q-1197 | Festivals, contests, events? | Yes, through the fairs and contests that exist: what you grew can be entered |
| Q-1198 | Do crops and made goods keep differently? | Yes, each names one of the three ways; no figures of its own beyond that |
| Q-1199 | Do prices change with time and shortage? | Yes, by the market's own rules for seasons and stores. New is only the price of power by the hour |
| Q-1200 | **May a hand have savings of their own?** Today nobody has | Yes, only people the hero pays. Without it 8.10 has no middle |
| Q-1201 | Should bought food and rations spoil too? | No. Only what comes from a holding |
| Q-1202 | **Is this enough money?** An hour in your own beds would be worth one to two and two thirds of anybody's hour, and riches come only from hands with machines, waiting goods and far towns | Yes. It is what world logic gives, and the simulation will show if it feels too poor |

Q-1252 to Q-1254 and Q-1261 come from the review against the code. They were **decided as recommended** as well.

| Q | Question | Decided |
|---|---|---|
| Q-1252 | **When your harvest is more than the village's shops have room for, who gives way?** The village's other farms, or do you share? | Share the room by what each makes in a usual day, yours counted over the last year. You take a part of your neighbours' living, by degrees, and they tell you while there is time |
| Q-1253 | **May a harvest be brought in by people without names,** the hands from the farms round about that the economy counts already? There are only 5 to 10 named people in a hamlet or a village, and most have work | Yes, for harvest days only, paid by the hour, and half of a farm's hands at most. Whoever works for you longer has a name |
| Q-1261 | **Are hands paid by the hour, for as long as there is work?** Townspeople work by the day everywhere else | Yes, from two hours up, on beds and on fields. A whole day's wage every day is more than sixty beds bring and a sixth more than a field sown in one go does, so without it every hand with a hoe would be a loss. Who wants a steady place can have one, and costs you more |
| Q-1254 | Does your daily round go on while you sleep at the inn of the same settlement? | Yes, within the ten working hours and with the way counted. Not from the next village |

## The test of success

You come home after nine days on the road with a seed nobody here has seen. Somebody you hired tells you what went wrong and what they did about it, and you
believe most of it. The neighbour who warned you about the corner was right. The merchant from the next town is waiting at the gate, and what you say to him will
decide what bread costs here this winter. And the same rules, without a line changed, run twelve racks behind a noodle shop in Vesper-9.

# RQ-5.5 Economy (stretch): money matters, and prices answer the world

## What the player experiences

Coin comes in from quests, loot and selling; it goes out on lodging, food, repairs, potions and information. Prices
move: a shop sold out of potions restocks over days; when the roads are dangerous, goods from elsewhere cost more;
haggling (a persuade check) shaves a price.

## Rules

- Stock decreases on purchase and restocks by `restock_per_day` (authored, RQ-2.0) per in-game day.
- Price modifiers: scarcity (stock ≤ 20% of authored stock: +25%), a pressure on the region's `trade_access` below
  40 (+20%), relationship trusted (−10%), a successful haggle (−10%, once per offer per day). Where the shop's own region keeps
  no trade, the worst of the regions the roads out of its town lead into counts (`rules/economy/access.py`), as it does
  for a keeper the road leaves short of coin (life-stories.md, section 5). Until 2026-12-23 such a town's prices never
  moved, and the starter town is one.
- Selling: authored `buys.price_fraction` (default 0.5) of the shop's price for kinds it sells, a token for others;
  quest items are not for sale. A shop with `buys.item_types` buys only those types and its own goods. Unnamed, a
  sale goes to the one shop here that sells the thing, else to the one that would buy it; with two, the hero is asked.
  A refused sale names who here would buy it. Asked what a carried thing is worth, a buyer quotes the price the sale
  would pay and buys nothing (`DialoguePlan.would_pay`, 2026-12-22).
- What is on sale here, asked of no one, is told seller by seller. A seller asked for what only another here sells says
  who does; one away from their counter is said to be, with when they are back.
- Sinks are sized so the balance simulation's purse stays within its band (README).

## State it changes

`StockChanged`, `PriceModifierApplied`, `CoinChanged`.

## Scenarios

Buy out a shop's potions; they restock after a day; prices rise while the road pressure is high and fall when it is
resolved; haggling once.

## Out of scope

Player-run shops, inflation, multiple currencies' exchange.

## As built (restocking, with RQ-5.6 part 1)

A sale records what the offer has left and the campaign day (`StockTaken.day`); `rules/economy/trade.py`
`stock_left` grows it back by the offer's `restock_per_day` for each day since, up to its stock, so restocking needs
no tick of its own. An offer the world gives no rate (a derived inn's rooms, the day's meals) is stocked afresh each
day; an authored `restock_per_day` of 0 never restocks. Before this nothing restocked: an inn let six nights and was
sold out for the rest of the campaign (the balance simulation's player, hurt and with coin, asked for a room until
the end).

## As built (RQ-5.5)

`rules/economy/trade.py` `price_of`: an offer's price, then +25% when what is left is a fifth of its stock or less,
+20% when the trade access of the seller's region (the causal runtime's) is below 40, -10% from a seller who trusts
the hero (50 or more), and -10% for the rest of the day after a haggle won with them; the purchase line says why
("You pay 3 silver, 6 copper to Brindle Gearwing for Healing Potion (the roads choke trade, you haggled)"), and a
seller's listing shows the prices as they stand. A trader met away from their counter says where they trade, rather than that no one here buys the thing
(`trade._not_bought`, 2026-12-22). A haggle is a check of its own (`checks.py` kind `haggle`:
persuasion and charisma, the seller's difficulty, else moderate; "haggle", "bargain with", "a better price"; with no
one named, the one seller here); a failure costs a little of the seller's regard. A check now records the minute
of the campaign clock it was made at, so the haggle holds for its day. Selling pays the shop's authored
`buys.price_fraction` (0.5 by default) of its list price, as RQ-2.3 built it. The sources: the world's pressures now
raise a side quest from anywhere once the hero's region is safe, one at a time and at most one a day (quests.md),
and a felled creature pushes back only its own region's pressure (a wolf killed in one march no longer made every
region's roads safe at once, which left nothing to pay for the rest of the campaign). With these the balance
simulation's purse is inside its band in both worlds. Haggles are once a day per seller, not per offer.

## Information and upgrades (evolution roadmap EV-4, EV-5)

Paid information sells the word going about where the hero stands (`rules/rumours.py`): the seller tells what has
not been heard, and refuses the price when there is nothing new. An `upgrade` offer improves a carried piece of gear
by one tier (`rules/economy/trade.improve`, `ItemImproved`): its recipe names the slots it improves, the materials a
tier takes, what a tier adds and the last tier; the price is the offer's by the tier, and no tier goes past the
hero's level's budget for the slot (`rules/budgets.py`). Gear is improved as it fights: unnamed, the piece the hero
wears comes first, and a world's own weapon with no equipment of its own ("Iron Dagger") is improved as its kind, its
block then written on the carried row. Aurelia: Hollis improves a blade or armour with two Aether
Shards a tier, up to three; Brindle tunes a weapon with one, up to two. Scenario: `test_upgrades.py`.

## Planned: selling by value, upgrades by position (gear-and-items.md)

Not built. These are part of [gear-and-items.md](gear-and-items.md), sections 4 and 14 (owner decisions Q-210 to
Q-221; Q-222 open).

- **Selling by value.** With a same-label offer here, a sale pays `price_fraction` of the offer's price, as today.
  Otherwise it pays `price_fraction` of the item's value, in place of the 5-copper token (`UNTRADED_GOODS_COPPER`).
  - The value is the snapshot's for gear, tools and things used up, and the definition's for an item with no snapshot.
  - A bought item's value is the offer's own price, before any modifier.
  - A sale never pays more than `price_fraction` of the cheapest offer for that definition anywhere in the campaign's
    world model, so buying in one place and selling in another never makes money.
  - The balance simulation's purse band is this change's gate.
- **A bound on `price_fraction`.** World Forge refuses a shop's `buys.price_fraction` above 0.6, below the deepest
  buying discount (the Low prices setting with trust and a haggle won).
- **Upgrades by position.** An upgrade recipe's `per_tier` is no longer read for items made under gear-and-items.md:
  a tier moves the item's position in its level's band up by 1/8, and its numbers are computed again. Its materials,
  price, slots and last tier stay the recipe's. An item from before the change, with a one-row table, gains +1 at both
  ends of its damage a tier (armour +1 every second tier), within the band at the hero's level.
- **An upgraded piece is its own item.** Today `ItemImproved` improves the whole stack it names. An upgrade then takes
  one piece from the stack.

## Since the Vesper-9 playtest (2026-12-23)

**A haggle won** lowers what that person asks in coin for the rest of the day too, by the same tenth (`asks.coin_asked`), not only their wares.

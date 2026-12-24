"""The economic story (docs/rpg/design/world-economy.md, section 17). Pure.

- **The writers are told the economy as facts** (``facts``): the shortages, plenty, ruined sellers, closed routes,
  events under way and the word of prices in the hero's region. They may describe them and build on them; they never
  set a count, a price, a duration or an effect.
- **Shortage quests** (``shortage_offers``, a consequence step after the hauls): where the hero stands in a market
  short of a group for ``SHORT_QUEST_DAYS`` running, with a fitting giver present, someone asks for a few of it. At
  most one open a region and two in all, none for the same market and group within ``SHORT_QUEST_COOLDOWN_DAYS``.
  Brought (``supplied``: holding the goods, talking to the giver), the market's seller of the group takes them and
  pays its bid and ``SHORT_QUEST_PREMIUM_K`` over it, from what it holds. An offer no one takes lapses after a day.
- **Price news** travels with caravans (``caravans._send`` notes what was cheap or dear where it set out;
  ``caravans._arrive`` leaves the word at its destination): the market, the day it was seen, the price then and its
  teller. It is told as the past, with its age (``news_line``); on arrival the hero finds the market as it is.
- **The narrator's market claims** (``market_words``): what a market is short of and has plenty of, for the claim
  check (``narration/narrative_engine/validation.py``).
"""
from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import coin_book as _book
from app.apps.rpg.rules.economy import figures as F, market_trade, quotes

SOURCE = "shortage"
NEWS = "news"  # the counters' word of prices, by market and the market it came from
_OPEN = {"available", "active", "inactive"}
# Who asks for a group the market is short of: its traders, and those who use it.
_GIVERS = {
    "food": r"cook|baker|innkeep|tavern|miller|steward|quartermaster",
    "drink": r"innkeep|tavern|brewer|barkeep|bartend|steward",
    "fuel": r"smith|innkeep|baker|steward|forge",
    "cloth": r"tailor|weaver|seamstress|clothier",
    "metal": r"smith|armou?rer|forge|tinker",
    "timber": r"carpenter|wright|builder|mason",
    "stone": r"mason|builder",
    "tools": r"farmer|carpenter|builder|smith",
    "arms": r"guard|captain|sergeant|armou?rer|smith",
    "armour": r"guard|captain|sergeant|armou?rer|smith",
    "medicine": r"healer|physician|doctor|apothecar|herbal|priest|medic",
}
_TRADERS = r"merchant|trader|factor|clerk|shopkeep|chandler|broker|warehouse"


def _int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.foundation.state import access as _sections

    return _d(_sections.world_model_of(simulation))


def _group_name(group: str) -> str:
    from app.apps.rpg.rules.economy.markets import GOODS_NAMES

    return GOODS_NAMES.get(group, group).casefold()


def region_here(simulation: Mapping[str, Any]) -> str:
    """The hero's region: their place's, else the market's they stand in."""
    from app.apps.rpg.foundation.state import access as _sections

    world = _world(simulation)
    location = _s(_d(_sections.player_state_of(simulation)).get("location_id"))
    region = _s(_d(_d(world.get("locations")).get(location)).get("region_id"))
    market = market_trade.market_here(simulation)
    return region or _s(_d(_d(market_trade.model_of(simulation).get("settlements")).get(market)).get("region"))


def markets_of(simulation: Mapping[str, Any], region: str) -> list[str]:
    return sorted(sid for sid, row in _d(market_trade.model_of(simulation).get("settlements")).items()
                  if _s(_d(row).get("region")) == region)


def _shortages(book: Mapping[str, Any], market: str) -> dict[str, int]:
    return {group: _int(days) for group, days in _d(_d(_d(book.get(_book.COUNTERS)).get(market)).get("shortage")).items()
            if _int(days) > 0}


def _news(book: Mapping[str, Any], market: str, day: int) -> list[tuple[str, dict[str, Any]]]:
    """The word of prices at ``market`` not yet forgotten, the freshest first."""
    word = _d(_d(_d(book.get(_book.COUNTERS)).get(NEWS)).get(market))
    rows = [(origin, _d(row)) for origin, row in word.items()
            if day - _int(_d(row).get("day")) <= F.NEWS_KEPT_DAYS and _d(_d(row).get("prices"))]
    return sorted(rows, key=lambda item: (-_int(item[1].get("day")), item[0]))[:F.NEWS_TOLD]


def _ago(days: int) -> str:
    if days <= 1:
        return "a day ago" if days == 1 else "today"
    if days < F.WEEK:
        return f"{days} days ago"
    weeks = days // F.WEEK
    return "a week ago" if weeks == 1 else f"{weeks} weeks ago"


def told_news(simulation: Mapping[str, Any], market: str) -> list[dict[str, Any]]:
    """The word of prices at ``market``, as it may be told: where, how long ago, by whom, and each good seen cheap or
    dear there with its price then (copper)."""
    from app.apps.rpg.rules.economy.markets import good_name

    model, book, day = market_trade.model_of(simulation), market_trade.book_of(simulation), market_trade.today(simulation)
    world = _world(simulation)
    out = []
    for origin, row in _news(book, market, day):
        seen = []
        for definition, price in sorted(_d(row.get("prices")).items()):
            level = _int(_d(row.get("levels")).get(definition))
            seen.append({"good": good_name(world, model, definition), "price": _int(price),
                         "was": "cheap" if level <= F.NEWS_CHEAP_K else "dear"})
        out.append({"from": market_trade.market_name(simulation, origin), "ago": _ago(day - _int(row.get("day"))),
                    "teller": _s(row.get("teller")) or "a carter", "seen": seen})
    return out


def news_line(simulation: Mapping[str, Any], market: str) -> str:
    """The word of prices told in a market's listing: the past, with its age ("" when there is none)."""
    from app.apps.rpg.rules.economy.trade import coins

    if not market_trade.active(simulation):
        return ""
    parts = []
    for row in told_news(simulation, market):
        goods = "; ".join(f"the price of {_s(seen['good']).casefold()} was {seen['was']} there ({coins(seen['price'], simulation)})"
                          for seen in row["seen"])
        parts.append(f"Word from {row['from']}, brought by {row['teller']} {row['ago']}: {goods}.")
    return " ".join(parts)


_ASKS_TRADE = re.compile(r"\b(?:profits?|trade goods|resell|trade runs?|caravans?|"
                         r"(?:goods|sell|sells|selling)\b.{0,60}\b(?:another|other|next|different) "
                         r"(?:market|district|town|city|village|place|settlement)s?)\b", re.IGNORECASE | re.DOTALL)


def asked_of_trade(text: str) -> bool:
    """Whether a question is of trading between markets ("What could I sell for a profit in another district?")."""
    return bool(text.rstrip(" \"\u201d").endswith("?") and _ASKS_TRADE.search(text))


_ASKS_CARAVANS = re.compile(r"\bcaravans?\b.{0,40}\b(?:road|way|due|today|tomorrow|soon|coming|going|left|leaving|here|about)\b|"
                            r"\b(?:when|any|next|which)\b.{0,30}\bcaravans?\b", re.IGNORECASE)
_ASKS_PRICE = re.compile(r"\b(?:sells? for|costs?|fetch(?:es)?|price|going for|go(?:es)? for|worth|how much)\b", re.IGNORECASE)
_ASKS_GOODS = re.compile(r"\b(?:prices?|goods|sells?|buys?|cheap|dear|profit|worth)\b", re.IGNORECASE)


def caravans_told(simulation: Mapping[str, Any]) -> list[str]:
    """The caravans on the road to and from this market, as its gate knows them: one that left here, or is due here."""
    from app.apps.rpg.rules.economy.caravans import under_way
    from app.apps.rpg.rules.economy.markets import good_name

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return []
    model, book, world = market_trade.model_of(simulation), market_trade.book_of(simulation), _world(simulation)
    day, lines = market_trade.today(simulation), []
    for row in under_way(book).values():
        ends = [_s(row.get("origin")), _s(row.get("destination"))]
        if market in ends:
            there, days = market_trade.market_name(simulation, ends[ends[0] == market]), day - _int(row.get("departed"))
            left = "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"
            load = ", ".join(f"{count} {good_name(world, model, key).casefold()}" for key, count in sorted(_d(row.get("load")).items()))
            lines.append(f"A caravan left {'here for ' + there if ends[0] == market else there + ' for here'} {left}"
                         f"{f' with {load}' if load else ''}.")
    return lines


def asked_of_caravans(text: str) -> bool:
    """Whether a question of trade is of the caravans alone, and is answered with them alone."""
    return bool(asked_of_trade(text) and _ASKS_CARAVANS.search(text) and not _ASKS_GOODS.search(text))


def goods_priced(simulation: Mapping[str, Any], text: str) -> tuple[str, ...]:
    """The trade goods of this market whose price a question asks ("What does cloth sell for here?"), by key; ()
    otherwise."""
    from app.apps.rpg.rules.economy.markets import good_name

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market or not text.rstrip(" \"\u201d").endswith("?") or not _ASKS_PRICE.search(text):
        return ()
    model, world = market_trade.model_of(simulation), _world(simulation)
    return tuple(key for key in sorted(_d(_d(_d(model.get("settlements")).get(market)).get("targets")))
                 if re.search(rf"\b(?:do|does|is|are|of|for|sell|buy)\s+(?:the\s+|my\s+|a\s+|some\s+)?"
                              rf"{re.escape(good_name(world, model, key))}\b\s*(?:\?|sells?\b|costs?\b|go(?:es|ing)?\b|"
                              rf"fetch|worth\b|here\b|now\b|today\b|in\b)", text, re.IGNORECASE))


def trade_told(simulation: Mapping[str, Any], *, caravans: bool = False, only: Collection[str] = ()) -> list[str]:
    """What any trader here could say of the market's trade: its goods and today's prices, cheap or dear against what
    they usually go for; what is made here and what is brought in; what the markets a road away make and buy in; and
    the word of prices there, as the past with its age. Today's prices elsewhere are never told: no one has seen them.
    ``only``: the goods a question of prices names, told alone, and ``caravans``, the caravans alone."""
    from app.apps.rpg.rules.economy import routes
    from app.apps.rpg.rules.economy.markets import good_name
    from app.apps.rpg.rules.economy.trade import coins, offers_of, price_of, sellers_here, stock_left

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return ["There is no market here to trade in."]
    model, book, world = market_trade.model_of(simulation), market_trade.book_of(simulation), _world(simulation)
    places = _d(model.get("settlements"))

    def names(keys: Any) -> str:
        return ", ".join(good_name(world, model, key).casefold() for key in sorted(keys))

    def wares(sid: str) -> tuple[list[str], list[str]]:
        accept, received = _d(_d(places.get(sid)).get("accept")), set(_l(_d(places.get(sid)).get("received")))
        return ([key for group, keys in accept.items() if group not in received for key in _l(keys)],
                [key for group, keys in accept.items() if group in received for key in _l(keys)])

    asks: dict[str, int] = {}  # as the counters list them, taxes and all
    for seller in sellers_here(simulation):
        for offer in offers_of(simulation, seller):
            if (good := _s(offer.get("market_good"))) and stock_left(simulation, offer) != 0:
                price = price_of(simulation, seller, offer)[0]
                asks[good] = min(price, asks.get(good, price))
    news = news_line(simulation, market) or "No caravan has brought word of prices elsewhere lately."
    if caravans:
        return [*(caravans_told(simulation) or ["No caravan is on the road to or from here today."]), news]
    rows = []
    for definition in sorted(only or _d(_d(places.get(market)).get("targets"))):
        paid = quotes.best_bid(model, book, market, definition)  # one sold here: without it every trip looks a gain
        fetches = f"sells for {coins(paid, simulation)}" if paid else "nobody here is buying it"
        if definition not in asks:
            rows.append(f"{names([definition])} (none to be had now, {fetches})")
            continue
        level = quotes.factor(model, market, definition, quotes.held(model, book, market, definition))
        how = " and cheap now" if level <= F.NEWS_CHEAP_K else " and dear now" if level >= F.NEWS_DEAR_K else ""
        rows.append(f"{names([definition])} (costs {coins(asks[definition], simulation)}{how}, {fetches})")
    if only:
        return [f"In {market_trade.market_name(simulation, market)}: {', '.join(rows)}."]
    made, brought = wares(market)
    lines = [f"Trade goods in {market_trade.market_name(simulation, market)}: {', '.join(rows)}."
             + (f" Made here: {names(made)}." if made else "") + (f" Brought in: {names(brought)}." if brought else "")]
    ways = _d(model.get("routes"))
    for other in routes.neighbours(ways, market):
        makes, buys = wares(other)
        days = _int(_d(ways.get(routes.route_id(market, other))).get("days"))
        name = market_trade.market_name(simulation, other)
        lines.append(f"{name[:1].upper()}{name[1:]}, {days} day{'' if days == 1 else 's'} off by caravan, makes "
                     f"{names(makes) or 'nothing of its own'}" + (f" and buys in {names(buys)}." if buys else "."))
    return [*lines, *caravans_told(simulation), news]


def facts(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The economy in the hero's region, as the writers may hear it ({} when the campaign keeps none): its places,
    what each is short of and has plenty of, ruined sellers, closed routes, the events under way and the price news
    here. Facts to describe and build on, never to set."""
    from app.apps.rpg.rules.economy import events as _events, routes
    from app.apps.rpg.rules.economy.markets import HOLDER_PREFIX
    from app.apps.rpg.rules.nature.known import believed
    from app.apps.rpg.rules.nature.roads import KNOWN

    if not market_trade.active(simulation):
        return {}
    model, book, day = market_trade.model_of(simulation), market_trade.book_of(simulation), market_trade.today(simulation)
    region = region_here(simulation)
    here = markets_of(simulation, region)
    counters = _d(book.get(_book.COUNTERS))
    places = {sid: market_trade.market_name(simulation, sid) for sid in here}
    short = [{"good": _group_name(group), "where": places[sid], "days": days}
             for sid in here for group, days in sorted(_shortages(book, sid).items())]
    plenty = [{"good": _group_name(_s(group)), "where": places[sid]}
              for sid in here for group in _l(_d(counters.get(sid)).get("over"))]
    ruined = [{"sellers": _group_name(holder.rsplit(":", 1)[-1]), "where": places[sid]}
              for sid in here for holder, row in sorted(_d(book.get(_book.HOLDERS)).items())
              if holder.startswith(f"{HOLDER_PREFIX}{sid}:") and _int(_d(row).get(_book.CASH)) <= 0
              and not any(_int(count) > 0 for count in _d(_d(_d(row).get(_book.COUNTS)).get(sid)).values())]
    # a flood or a fire only as the hero knows it: what is told here may be said to them (living-nature.md, 7)
    known = {held.event_id for held in believed(simulation)}
    conditions = routes.conditions(simulation, _world(simulation), model, events=KNOWN)
    closed = [f"{market_trade.market_name(simulation, _s(_d(route).get('a')))} to {market_trade.market_name(simulation, _s(_d(route).get('b')))}"
              for route_id, route in sorted(_d(model.get("routes")).items())
              if _d(conditions.get(route_id)).get("open") is False
              and ({_s(_d(route).get("a")), _s(_d(route).get("b"))} & set(here))]
    events = _d(book.get(_book.EVENTS))
    under_way = [{"what": _events.NAMES.get(_s(row.get("kind")), _s(row.get("kind"))),
                  "where": _events.place_name(simulation, _s(row.get("scope")), _s(row.get("place")))}
                 for row in _events.running(events, day).values()
                 if (_s(row.get("scope")) == _events.WORLD or _s(row.get("place")) == region or _s(row.get("place")) in here)
                 and (row.get("source") != _events.DISASTER or _s(row.get("disaster")) in known)]
    market = market_trade.market_here(simulation)
    out: dict[str, Any] = {"region": _events.place_name(simulation, _events.REGION, region) if region else "",
                           "places": places, "short": short, "plenty": plenty, "ruined": ruined,
                           "closed_routes": closed, "events": under_way}
    if market:
        out["news"] = told_news(simulation, market)
    return out


def market_words(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """What the market the hero stands in is short of and has plenty of, as the words a narrator would use (each
    group's plain name and its goods' names), for the claim check; {} outside a market."""
    from app.apps.rpg.rules.economy.markets import good_name

    market = market_trade.market_here(simulation) if market_trade.active(simulation) else ""
    if not market:
        return {}
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    world = _world(simulation)
    accept = _d(_d(_d(model.get("settlements")).get(market)).get("accept"))

    def words(group: str) -> list[str]:
        return sorted({group, _group_name(group), *(good_name(world, model, _s(key)).casefold()
                                                    for key in _l(accept.get(group)))} - {""})

    short = set(_shortages(book, market))
    over = {_s(group) for group in _l(_d(_d(book.get(_book.COUNTERS)).get(market)).get("over"))} - short
    traded = set(accept)
    return {"short": sorted({word for group in short for word in words(group)}),
            "plenty": sorted({word for group in over for word in words(group)}),
            "steady": sorted({word for group in traded - short - over for word in words(group)})}


# Words that speak of a market wherever they stand, and words that do so only of the good they stand next to, in a
# sentence about the market (its stalls, prices, sellers): "you are running low on food" and "plenty to say about the
# bread" claim nothing of the market.
_SCARCE = re.compile(r"\b(scarce|shortage|hard to (?:find|come by)|sold out|none to be had|in short supply)\b", re.I)
_PLENTY = re.compile(r"\b(a glut|cheap)\b", re.I)
_CUES = (r"scarce|shortage|hard|sold|none|short|running|want|plenty|plentiful|abundan\w*|piled|overflowing|"
         r"cheap|glut")
# a few words between ("short of good dry timber", "of salt, cloth and wine"), never past another claim's word
_BEFORE = rf"(?:(?!(?:{_CUES})\b)[\w']+,?\s+){{0,4}}"
_SCARCE_THERE = (r"\b(?:short of|want of|running (?:low|out|short) (?:on|of))\s+" + _BEFORE + "{good}\\b",
                 r"\b{good}\s+(?:is|are|was|were)\s+running (?:low|out|short)\b")
_PLENTY_THERE = (r"\b(?:plenty of|abundance of|overflowing with|piled high with)\s+" + _BEFORE + "{good}\\b",
                 r"\b{good}\s+(?:is|are|was|were)\s+(?:plentiful|abundant|piled high|overflowing)\b")
_MARKET = re.compile(r"\b(markets?|stalls?|prices?|sellers?|merchants?|traders?|shops?|shopkeepers?|for sale|to buy|"
                     r"to be had)\b", re.I)
_OWNED = r"\b(?:your|my|his|her|their|our|its)\s+(?:[\w']+\s+)?"
_CLAUSE = re.compile(r";|,?\s+\b(?:but|while|whereas|though|although|yet)\b", re.I)  # where one claim gives way
# a claim denied or ended ("no longer scarce", "not short of cloth") is none; "the baker won't say why" denies nothing
_NEGATED = re.compile(rf"(?:\b(?:no longer|not|never|hardly|nor)\b|n't)\s+(?:[\w']+\s+){{0,3}}(?:{_CUES})\b", re.I)
_CLAIMS = re.compile(r"\b(?:is|are|was|were|seems?|looks?)\b", re.I)  # a piece that says something of its own


def _says(patterns: tuple[str, str], good: str, text: str) -> bool:
    return any(re.search(pattern.replace("{good}", re.escape(good)), text) for pattern in patterns)


def _says_something(piece: str) -> bool:
    return bool(_CLAIMS.search(piece) or re.search(rf"\b(?:{_CUES})\b", piece))


def _clauses(sentence: str, known: set[str]) -> list[str]:
    """``sentence``'s clauses: split where one claim gives way, and at a comma that a good not yet named follows when
    both sides say something of their own ("timber is cheap, cloth scarce"; not "short of salt, cloth and wine" or
    "bread, cloth and timber are scarce")."""
    out: list[str] = []
    for part in _CLAUSE.split(sentence):
        pieces = part.split(",")
        current = pieces[0]
        for piece in pieces[1:]:
            names = {word for word in known if word and re.search(rf"\b{re.escape(word)}\b", piece)}
            said = {word for word in known if word and re.search(rf"\b{re.escape(word)}\b", current)}
            if names - said and said and _says_something(current) and _says_something(piece):
                out.append(current)
                current = piece
            else:
                current += "," + piece
        out.append(current)
    return out


def wrong_claims(text: str, words: Mapping[str, Any]) -> list[str]:
    """The market claims in ``text`` the market does not bear out (Q-14, by subject): a good said to be scarce that is
    not short here, or plentiful that is short. Each clause is read for the goods it names and what it says of them."""
    short = {_s(word) for word in _l(words.get("short"))}
    known = short | {_s(word) for word in _l(words.get("plenty"))} | {_s(word) for word in _l(words.get("steady"))}
    wrong = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        market = bool(_MARKET.search(sentence.casefold()))  # the sentence sets the scene for each of its clauses
        for lowered in _clauses(sentence.casefold(), known):  # "timber is cheap, but cloth is scarce": two claims
            if _NEGATED.search(lowered):  # a claim denied or ended says nothing sure of the market
                continue
            scarce_any, plenty_any = bool(_SCARCE.search(lowered)), bool(_PLENTY.search(lowered))
            # a good named only as someone's own ("your food", "your pack's food") is not the market's
            for word in sorted(known):
                if not word:
                    continue
                rest = re.sub(rf"{_OWNED}{re.escape(word)}\b", "", lowered)
                if not re.search(rf"\b{re.escape(word)}\b", rest):
                    continue
                scarce = scarce_any or market and _says(_SCARCE_THERE, word, rest)
                plenty = plenty_any or market and _says(_PLENTY_THERE, word, rest)
                if scarce and word not in short:
                    wrong.append(f"{word} is not short here")
                elif plenty and not scarce and word in short:
                    wrong.append(f"{word} is short here")
    return sorted(set(wrong))


# -- shortage quests --------------------------------------------------------------------------------------------------
def _quests(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.foundation.state import access as _sections

    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]


def _recent(simulation: Mapping[str, Any]) -> dict[tuple[str, str], int]:
    """The day each market and group last asked, by quest row or a broker's opportunity (guilds-and-fixers.md, 7)."""
    from app.apps.rpg.rules.brokers import state as brokers_state

    recent = {(_s(_d(q.get(SOURCE)).get("market")), _s(_d(q.get(SOURCE)).get("group"))): _int(_d(q.get(SOURCE)).get("day"))
              for q in _quests(simulation) if _d(q.get(SOURCE))}
    for row in brokers_state.opportunities(simulation).values():
        facts = _d(row.get("facts"))
        if row.get("source") == SOURCE and row.get("state") in {"open", "claimed"}:
            key = (_s(facts.get("market")), _s(facts.get("group")))
            recent[key] = max(recent.get(key, 0), _int(facts.get("day")))
    return recent


def _asked(simulation: Mapping[str, Any], market: str, day: int | None = None) -> dict[str, Any]:
    """The shortage quest ``market`` would offer on ``day`` (today by default): its group, good, units and seller;
    {} when none."""
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    day = market_trade.today(simulation) if day is None else day
    recent = _recent(simulation)
    accept = _d(_d(_d(model.get("settlements")).get(market)).get("accept"))
    for group, days in sorted(_shortages(book, market).items(), key=lambda item: (-item[1], item[0])):
        if days < F.SHORT_QUEST_DAYS or group not in accept or (
                (market, group) in recent and day - recent[(market, group)] < F.SHORT_QUEST_COOLDOWN_DAYS):
            continue
        definitions = sorted(_s(key) for key in _l(accept.get(group)))
        sellers = [holder for definition in definitions for holder in quotes.retail_holders(model, market, definition)]
        if not definitions or not sellers:
            continue
        definition = min(definitions, key=lambda key: (quotes.base(model, key), key))
        units = max(1, min(F.SHORT_QUEST_MOST, quotes.target(model, market, definition)
                           - quotes.held(model, book, market, definition)))
        return {"group": group, "definition": definition, "units": units,
                "owner": max(sellers, key=lambda holder: (_book.cash_of(book, holder), holder))}
    return {}


def open_shortage(simulation: Mapping[str, Any], market: str, day: int) -> dict[str, Any]:
    """The shortage ``market`` asks help with on ``day``, without the hero there (guilds-and-fixers.md, 7): one a
    broker already listed, else a new one within the regional limits and cooldowns, counting quest rows and the
    registry once each; {} when none."""
    from app.apps.rpg.rules.brokers import opportunities, state as brokers_state

    if not market_trade.active(simulation):
        return {}
    for row in brokers_state.opportunities(simulation).values():  # already open: the same opportunity
        facts = _d(row.get("facts"))
        if row.get("source") == SOURCE and row.get("state") == "open" and _s(facts.get("market")) == market:
            return {**facts, "opportunity_id": _s(row.get("id"))}
    model = market_trade.model_of(simulation)
    region = _s(_d(_d(model.get("settlements")).get(market)).get("region"))
    open_ones = [_d(q.get(SOURCE)) for q in opportunities.open_rows_of(simulation, SOURCE)]
    open_ones += [_d(row.get("facts")) for row in opportunities.live_of(simulation, SOURCE)]
    if len(open_ones) >= F.SHORT_QUEST_ALL or sum(1 for row in open_ones if _s(row.get("region")) == region
                                                  ) >= F.SHORT_QUEST_REGION:
        return {}
    asked = _asked(simulation, market, day)
    if not asked:
        return {}
    book = market_trade.book_of(simulation)
    pay = F.share(quotes.hero_sells(model, book, market, asked["definition"], asked["units"]), F.SHORT_QUEST_PREMIUM_K)
    return {**asked, "market": market, "region": region, "day": day, "pay": pay,
            "opportunity_id": f"shortage:{market}:{asked['group']}:{day}"}


def shortage_quest(simulation: Mapping[str, Any], asked: Mapping[str, Any], giver: str, quest_id: str) -> dict[str, Any]:
    """A shortage's quest row, under ``quest_id`` (the trader's ``quest:shortage:…``, or a broker's own)."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.markets import good_name
    from app.apps.rpg.rules.economy.trade import coins

    world = _world(simulation)
    model = market_trade.model_of(simulation)
    people = _d(world.get("npcs"))
    definition, units, group, market = asked["definition"], asked["units"], asked["group"], asked["market"]
    name = good_name(world, model, definition)
    pay = int(asked.get("pay") or 0)
    where = market_trade.market_name(simulation, market)
    giver_name = _s(_d(people.get(giver)).get("name")) or giver
    summary = f"Bring {units} × {name} to {giver_name}"
    hook = (f"{where} is short of {_group_name(group)}. {giver_name} would take {units} × {name} off your hands, "
            f"for about {coins(pay, simulation)} as things stand.")
    return {"id": quest_id, "quest_id": quest_id, "title": f"{where} is short of {_group_name(group)}",
            "status": "available", "tier": "side", "objective": summary, "hook": hook, "rewards": [],
            "locations": [], "visited_locations": [], "giver_id": giver, "offered_at_minute": routines.clock(simulation),
            "source": SOURCE, "deadline_hours": F.SHORT_QUEST_HOURS,
            "steps": [{"id": "bring", "summary": summary, "all_of": [{"talk": giver}, {"hold": definition, "count": units}]}],
            SOURCE: {"market": market, "region": asked["region"], "group": group, "definition": definition,
                     "units": units, "owner": asked["owner"], "day": asked["day"]},
            **({"opportunity_id": asked["opportunity_id"]} if asked.get("opportunity_id") else {})}


def shortage_giver(simulation: Mapping[str, Any], group: str, present: list[str]) -> str:
    """The first of ``present`` whose work fits a shortage of ``group`` ("" for none)."""
    from app.apps.rpg.rules.occupation import role_of

    fitting = re.compile(rf"\b({_GIVERS.get(group, _TRADERS)}|{_TRADERS})", re.I)
    return next((npc for npc in present if fitting.search(role_of(simulation, npc))), "")  # their work now


def shortage_offers(simulation: Mapping[str, Any]) -> tuple[list[Any], list[str]]:
    """A shortage quest offered here, and a lapsed offer ended (the turn's consequences). The offer is an
    opportunity's trader door: registered, so a broker's board and the trader share one claim (Q-323)."""
    from app.apps.rpg.foundation.state.changes import OpportunityRegistered, QuestOffered, QuestStatusChanged
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.economy.trade import coins

    if not market_trade.active(simulation):
        return [], []
    quests = _quests(simulation)
    day = market_trade.today(simulation)
    lapsed = [QuestStatusChanged(quest_id=_s(quest.get("quest_id") or quest.get("id")), status="expired")
              for quest in quests if _s(quest.get("source")) == SOURCE and _s(quest.get("status")) == "available"
              and day - _int(_d(quest.get(SOURCE)).get("day")) >= 1]
    if lapsed:
        return lapsed, []
    market = market_trade.market_here(simulation)
    if not market:
        return [], []
    asked = open_shortage(simulation, market, day)
    if not asked:
        return [], []
    now = routines.clock(simulation)
    present = sorted(set(routines.present_at(simulation, routines.hero_location(simulation), now))
                     - set(routines.companions(simulation)))
    giver = shortage_giver(simulation, asked["group"], present)
    if not giver:
        return [], []
    quest_id = f"quest:shortage:{market}:{asked['group']}:{day}"
    if any(_s(quest.get("quest_id") or quest.get("id")) == quest_id for quest in quests):
        return [], []  # offered already today (and taken through a board, or lapsed)
    quest = shortage_quest(simulation, asked, giver, quest_id)
    registered = OpportunityRegistered(opportunity={
        "id": asked["opportunity_id"], "source": SOURCE, "subject": f"{SOURCE}:{market}:{asked['group']}",
        "number": day, "level": 1, "settlement": market, "region": asked["region"], "day": day, "lapses": day + 1,
        "facts": {key: value for key, value in asked.items() if key != "opportunity_id"},
        "offered_quest_id": quest_id})
    giver_name = _s(_d(_d(_world(simulation).get("npcs")).get(giver)).get("name")) or giver
    return [registered, QuestOffered(quest_id=quest_id, npc_id=giver, quest=quest)], [
        f'{giver_name} asks for help: "{quest["objective"]}", for about {coins(int(asked["pay"]), simulation)}.']


def supplied(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> tuple[list[Any], str]:
    """A shortage quest done: the goods to the market's seller of the group, which pays its bid and the premium over
    it, from what it holds."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.foundation.state.changes import ItemRemoved, MarketGoodsMoved, PurseChanged
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.interactions.gear_items import definition_id_of

    row = _d(quest.get(SOURCE))
    market, definition, units, owner = (_s(row.get("market")), _s(row.get("definition")), _int(row.get("units")),
                                        _s(row.get("owner")))
    if not market_trade.active(simulation) or units <= 0 or not owner:
        return [], ""
    model, book = market_trade.model_of(simulation), market_trade.book_of(simulation)
    changes: list[Any] = []
    left = units - _int(quest.get("handed"))  # what the hero already put in the giver's hands this turn
    for item in _l(_d(_sections.inventory_state_of(_d(_sections.player_state_of(simulation)))).get("items")):
        item = _d(item)
        if left <= 0:
            break
        if definition_id_of(item) == definition:
            taken = min(left, max(1, _int(item.get("qty") or item.get("quantity"))))
            changes.append(ItemRemoved(item_id=_s(item.get("item_id") or item.get("id")), quantity=taken,
                                       definition_id=definition))
            left -= taken
    agreed = F.share(quotes.hero_sells(model, book, market, definition, units), F.SHORT_QUEST_PREMIUM_K)
    pay = min(agreed, _book.cash_of(book, owner))
    changes.append(MarketGoodsMoved(moves=[{"holder": owner, "market": market, "definition": definition,
                                            "delta": units}]))
    if pay > 0:
        changes.append(PurseChanged(delta_copper=pay, reason="paid for goods a market was short of",
                                    counterparty=owner, quest_id=_s(quest.get("quest_id") or quest.get("id"))))
    short = agreed - pay
    return changes, (f"You hand over the goods and are paid {coins(pay, simulation)}"
                     + (f", {coins(short, simulation)} short of what was said: the seller has no more" if short else "")
                     + ".")


__all__ = ["NEWS", "SOURCE", "asked_of_trade", "facts", "markets_of", "market_words", "news_line", "open_shortage", "region_here",
           "shortage_giver", "shortage_offers", "shortage_quest", "supplied", "told_news", "trade_told",
           "wrong_claims"]

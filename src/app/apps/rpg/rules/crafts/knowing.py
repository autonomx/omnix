"""What of the world is to be had, as far as the hero knows of it (docs/rpg/design/professions.md, section 3.2). Pure.

``known`` gathers what the hero knows from what the campaign keeps already: where they were, whom they met, what they
carry, what a creature left before their eyes, what their quest log promises. At a release (``everything``) it looks at
the whole world instead. ``attainable`` asks it which definitions of a trade above common can be had by making them:
their goods and exact things to be got, and their pattern too.
"""
from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, crafts_book as C
from app.apps.rpg.rules.crafts import materials as M, parts, patterns as P, recipes as R, teachers, trades as T

_ORDER = ("common", "uncommon", "rare", "epic", "legendary")


@dataclass(frozen=True)
class Seen:
    """What the hero knows of, worked out once and asked many times in a turn."""

    simulation: Mapping[str, Any]
    everything: bool = False
    places: frozenset[str] = frozenset()
    people: frozenset[str] = frozenset()
    pack: Mapping[str, int] = field(default_factory=dict)
    elsewhere: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # definition: where else one is to be had
    refilled: frozenset[str] = frozenset()  # what an offer that fills up again sells
    groups: frozenset[str] = frozenset()  # goods that a market trades or a ground bears
    taught: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # pattern: who of the living teaches it
    written: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # pattern: the writings that hold it
    met: frozenset[str] = frozenset()  # the things the hero had in their hands once, known by name
    memo: dict[str, dict[str, Any]] = field(default_factory=dict, compare=False)

    def made_of(self, definition_id: str) -> dict[str, Any]:
        if definition_id not in self.memo:
            self.memo[definition_id] = R.ingredients(self.simulation, definition_id)
        return self.memo[definition_id]

    def there(self, definition_id: str) -> bool:
        """Whether one is to be had as it is (step 1)."""
        return self.pack.get(definition_id, 0) > 0 or bool(self.elsewhere.get(definition_id))

    def has_group(self, group: str, *, again: bool = False) -> bool:
        return group in self.groups or not again and group in self._carried_groups() or (
            group == parts.GROUP and self._parts(again))

    def _parts(self, again: bool) -> bool:
        """Whether a creature's part is to be had, or carried, that counts as goods (5.2)."""
        if parts.GROUP not in self.memo:
            self.memo[parts.GROUP] = {"left": any(parts.is_part(self.simulation, one) for one in self.elsewhere)}
        return bool(self.memo[parts.GROUP]["left"]) or not again and any(
            count > 0 and parts.is_part(self.simulation, one) for one, count in self.pack.items())

    def _carried_groups(self) -> frozenset[str]:
        return frozenset(filter(None, (M.group_of(self.simulation, one) for one, count in self.pack.items() if count)))

    def without(self, removed: Mapping[str, int]) -> Seen:
        """The same with some of what the hero carries gone."""
        return replace(self, pack={one: count - removed.get(one, 0) for one, count in self.pack.items()})

    def all_ids(self) -> set[str]:
        return {one for one, count in self.pack.items() if count > 0} | set(self.elsewhere)


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def hero_place(simulation: Mapping[str, Any]) -> str:
    from app.apps.rpg.rules.routines import hero_location

    return hero_location(simulation)


def _places(simulation: Mapping[str, Any], everything: bool) -> set[str]:
    from app.apps.rpg.rules.hero_knowledge import known_entries

    places = _d(_world(simulation).get("locations"))
    if everything:
        return set(places)
    return ({one for one, how in known_entries(simulation).items() if how == "visited" and one in places}
            | {hero_place(simulation)}) - {""}


def _people(simulation: Mapping[str, Any], everything: bool) -> set[str]:
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.hero_knowledge import known_entries

    people = _d(_world(simulation).get("npcs"))
    if everything:
        return set(people)
    known = {one for one, how in known_entries(simulation).items() if how == "met"} | set(routines.present_now(simulation)[1])
    return {one for one in known if one in people}


def _towns(simulation: Mapping[str, Any], places: Iterable[str]) -> set[str]:
    from app.apps.rpg.rules.crime.law import settlement_of

    world = _world(simulation)
    return {settlement_of(world, place) or place for place in places}


def _sources(simulation: Mapping[str, Any], places: set[str], everything: bool,
             met: Collection[str]) -> tuple[dict[str, list[str]], set[str]]:
    """({definition: where one is to be had}, the definitions that an offer sells again and again)."""
    found: dict[str, list[str]] = {}
    again: set[str] = set()

    def add(definition_id: str, where: str) -> None:
        if definition_id and where not in found.setdefault(definition_id, []):
            found[definition_id].append(where)

    _from_offers(simulation, places, everything, add, again)
    _from_the_ground(simulation, places, everything, add)
    _from_finds(simulation, places, everything, met, add)
    _from_creatures(simulation, everything, add)
    _from_quests(simulation, everything, add)
    return found, again


def _from_offers(simulation: Mapping[str, Any], places: set[str], everything: bool, add: Any, again: set[str]) -> None:
    from app.apps.rpg.rules.crime.law import settlement_of
    from app.apps.rpg.rules.economy import offers
    from app.apps.rpg.rules.places.condition import ruined_providers

    world, towns = _world(simulation), _towns(simulation, places)
    providers, reached, gone = _d(world.get("providers")), {}, ruined_providers(simulation)
    for who, offer, added in offers.offered(world):
        if who not in reached:
            place = _s(_d(providers.get(who)).get("location_id"))
            reached[who] = everything or place in places or bool(place) and (settlement_of(world, place) or place) in towns
        definition_id = _s(added.get("item_id") or added.get("definition_id"))
        if reached[who] and definition_id and who not in gone and not offers.lost(simulation, who, offer):
            add(definition_id, f"offer:{who}")
            if offers.refills(offer):
                again.add(definition_id)


def _from_the_ground(simulation: Mapping[str, Any], places: set[str], everything: bool, add: Any) -> None:
    from app.apps.rpg.rules.economy import property as own
    from app.apps.rpg.rules.exploration import cleared_room, site_room
    from app.apps.rpg.rules.quest import spots

    kept = {place for place, row in own.holdings(simulation).items() if _s(row.get("state")) == own.HELD}
    for place in sorted(places | kept):
        for row in (spots.ground(simulation, place) if everything or place in kept else spots.in_the_open(simulation, place)):
            add(M.definition_of(row), f"place:{place}")
        site_id, room = site_room(simulation, place)
        if room and not cleared_room(simulation, site_id, _s(room.get("id"))):
            for one in (_s(room.get("loot_item_id")), _s(_d(room.get("loot")).get("item_id"))):
                add(one, f"place:{place}")


def _from_finds(simulation: Mapping[str, Any], places: set[str], everything: bool, met: Collection[str], add: Any) -> None:
    """What the author lets a hero come upon while they gather (8.4), and has not been found for good: in play, what
    they have had in their hands before."""
    from app.apps.rpg.rules.crafts import stands

    for place in sorted(places):
        for one in stands.to_be_found(simulation, place):
            if everything or one in met:
                add(one, f"place:{place}")


def _leaves(simulation: Mapping[str, Any], kind: str, creature: Mapping[str, Any]) -> dict[str, str]:
    """What a kind of creature can leave: {definition: its name}."""
    from app.apps.rpg.rules.interactions.gear_items import definition
    from app.apps.rpg.rules.loot import drop_definitions

    out = {one: _s(row.get("name")) for one, row in drop_definitions(kind, creature).items()}
    named = [_s(_d(row).get("item_id")) for row in _l(creature.get("loot"))] + [_s(creature.get("signature"))]
    if shots := _s(creature.get("ammunition")):
        named.append(f"ammo:{shots}")
    for one in filter(None, named):
        out[one] = _s(definition(simulation, one).get("name")) or one
    return out


def _from_creatures(simulation: Mapping[str, Any], everything: bool, add: Any) -> None:
    from app.apps.rpg.rules import ecology

    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))
    notes = _d(_d(_sections.ecology_of(simulation)).get("bestiary"))
    for kind in sorted(creatures if everything else set(notes) & set(creatures)):
        if ecology.master_beaten(simulation, kind):
            continue
        left = {_s(one).casefold() for one in _l(_d(notes.get(kind)).get("drops"))}
        for one, called in _leaves(simulation, kind, _d(creatures[kind])).items():
            if everything or called.casefold() in left:
                add(one, f"creature:{kind}")


def _from_quests(simulation: Mapping[str, Any], everything: bool, add: Any) -> None:
    from app.apps.rpg.foundation.state.changes_play import QUEST_TAKEN
    from app.apps.rpg.rules.quest import layers
    from app.apps.rpg.rules.quest.arrival import reward_item_id

    for quest in layers.quests(simulation):
        status = _s(quest.get("status"))
        if quest.get("finished") is True or status not in {*QUEST_TAKEN, "available", "offered", *(("held",) if everything else ())}:
            continue
        for reward in _l(quest.get("rewards")):
            add(reward_item_id(simulation, _s(reward)), f"quest:{layers.quest_id_of(quest)}")


def _grounds(simulation: Mapping[str, Any], places: set[str], everything: bool, sold: Iterable[str]) -> set[str]:
    """The groups of goods that a market the hero has seen trades, or that a ground they have seen bears."""
    from app.apps.rpg.rules.crafts import stands
    from app.apps.rpg.rules.economy import market_trade
    from app.apps.rpg.rules.places.condition import ruined_providers

    found = {M.group_of(simulation, one) for one in sold}
    model, towns = market_trade.model_of(simulation), _towns(simulation, places)
    goods = _d(model.get("goods"))
    if everything:
        found |= {_s(_d(row).get("group")) for row in goods.values()}
    else:
        gone = ruined_providers(simulation)
        for holder_id, holder in ((key, _d(row)) for key, row in _d(model.get("holders")).items()):
            if holder_id not in gone and _s(holder.get("settlement")) in towns:
                found |= {_s(_d(goods.get(_s(key))).get("group")) for key in _l(holder.get("deals"))}
    for place in places:
        found |= stands.bears(simulation, place)
    return found - {""}


def _teachers(simulation: Mapping[str, Any], people: set[str]) -> dict[str, list[str]]:
    from app.apps.rpg.foundation.state import kinship

    taught: dict[str, list[str]] = {}
    sold = P.sold_by(simulation)
    npcs = _d(_world(simulation).get("npcs"))
    for npc_id in sorted(people):
        one = _d(npcs.get(npc_id))
        if one.get("dead") is True or kinship.is_minor(simulation, npc_id) or teachers.teaches_nobody(simulation, npc_id):
            continue
        for definition_id in P.taught_ids(simulation, npc_id, sold):
            taught.setdefault(definition_id, []).append(npc_id)
    return taught


def _writings(simulation: Mapping[str, Any], there: Iterable[str]) -> dict[str, list[str]]:
    from app.apps.rpg.rules.interactions.gear_items import definition

    held: dict[str, list[str]] = {}
    read = {M.definition_of(row): row for row in M.pack(simulation) if row.get("teaches_patterns") is not None}
    for one in sorted(there):
        row = read.get(one) or definition(simulation, one)
        for pattern in P.rows_of(row.get("teaches_patterns")):
            held.setdefault(_s(pattern["item_id"]), []).append(one)
    return held


def known(simulation: Mapping[str, Any], *, everything: bool = False) -> Seen:
    """What the hero knows of the world as the turn begins; ``everything`` there is, at a release."""
    from app.apps.rpg.rules.hero_knowledge import known_entries, world_entries

    places, people = _places(simulation, everything), _people(simulation, everything)
    pack: dict[str, int] = {}
    for row in M.pack(simulation):
        pack[M.definition_of(row)] = pack.get(M.definition_of(row), 0) + M.count_of(row)
    entries = world_entries(simulation)
    met = {one for one in known_entries(simulation) if _s(_d(entries.get(one)).get("family")) == "item"}
    elsewhere, again = _sources(simulation, places, everything, met)
    sold = [one for one, where in elsewhere.items() if any(row.startswith("offer:") for row in where)]
    return Seen(
        simulation, everything, frozenset(places), frozenset(people), pack,
        {one: tuple(where) for one, where in elsewhere.items()}, frozenset(again),
        frozenset(_grounds(simulation, places, everything, sold)),
        {one: tuple(who) for one, who in _teachers(simulation, people).items()},
        {one: tuple(where) for one, where in _writings(simulation, {*pack, *elsewhere}).items()},
        frozenset(met | set(pack)))


def with_pattern(seen: Seen, definition_id: str) -> Seen:
    """The same once the act at hand has taught a pattern for sure."""
    return replace(seen, taught={**seen.taught, definition_id: ("",)})


def pattern_to_be_had(seen: Seen, definition_id: str) -> bool:
    """Whether the pattern of a thing is known, or can be learnt from somebody, a writing or the thing itself."""
    made = seen.made_of(definition_id)
    return bool(made) and (not made["pattern"] or P.knows(seen.simulation, definition_id)
                           or bool(seen.taught.get(definition_id)) or seen.there(definition_id)
                           or any(seen.there(one) for one in seen.written.get(definition_id, ())))


def _inputs_there(seen: Seen, made: Mapping[str, Any], could: set[str], again: bool) -> bool:
    return (all(seen.has_group(group, again=again) for group in made["groups"])
            and all(one in could or (one in seen.refilled if again else seen.there(one)) for one in made["items"]))


def _asked_for(seen: Seen) -> set[str]:
    """The definitions that could be made at all: what the exact things of the world's recipes are, and what is known,
    taught, written or there to be taken apart."""
    simulation = seen.simulation
    named = _l(_d(_world(simulation).get("professions")).get("recipes"))
    makes = {_s(_d(_d(row).get("makes")).get("item_id")) for row in named}
    takes = {one for row in named for one in R.exact_items(_d(row))}
    return (makes | takes | set(T.patterns(simulation)) | set(seen.taught) | set(seen.written) | seen.all_ids()) - {""}


def _could_make(seen: Seen, candidates: Iterable[str], again: bool) -> set[str]:
    """What the hero could make now, to the end of it (step 2). At a release one who is able in every trade is asked."""
    simulation, could = seen.simulation, set()
    waiting = []
    for one in sorted(candidates):
        made = seen.made_of(one)
        if not made or not pattern_to_be_had(seen, one):
            continue
        reached = T.opens(C.ABLE, made["rarity"]) if seen.everything else P.reaches(simulation, made["trade"], made["level"])
        if reached:
            waiting.append((one, made))
    grew = True
    while grew:
        grew = False
        for one, made in waiting:
            if one not in could and _inputs_there(seen, made, could, again):
                could.add(one)
                grew = True
    return could


def could_be_made(seen: Seen, extra: Iterable[str] = (), *, again: bool = False) -> set[str]:
    """Every definition that could be made, of those that come into question and of ``extra``: common ones too."""
    return _could_make(seen, _asked_for(seen) | set(extra), again)


def attainable(simulation: Mapping[str, Any], trade: str, seen: Seen, *, again: bool = False) -> list[str]:
    """The definitions of a trade above common that can be had by making them (step 3), the lowest rarity first;
    ``again``: from what comes back again and again alone."""
    candidates = _asked_for(seen)
    could = _could_make(seen, candidates, again)
    found = []
    for one in sorted(candidates):
        made = seen.made_of(one)
        if (made and made["trade"] == trade and made["rarity"] in _ORDER[1:] and _inputs_there(seen, made, could, again)
                and pattern_to_be_had(seen, one)):
            found.append(one)
    return sorted(found, key=lambda one: (_ORDER.index(seen.made_of(one)["rarity"]), one))


def nothing_finer(simulation: Mapping[str, Any], trade: str, seen: Seen) -> bool:
    """Whether nothing uncommon or rare of a trade can be made again and again, so that common work still teaches."""
    return not any(seen.made_of(one)["rarity"] in ("uncommon", "rare")
                   for one in attainable(simulation, trade, seen, again=True))


def masterpiece_of(seen: Seen, found: Iterable[str]) -> str:
    """The rarity a masterpiece has to be: the highest there is up to rare, else the lowest above it; "" for none."""
    rarities = {seen.made_of(one)["rarity"] for one in found}
    return next((one for one in ("rare", "uncommon", "epic", "legendary") if one in rarities), "")


def masterpiece_rarity(simulation: Mapping[str, Any], trade: str, seen: Seen | None = None) -> str:
    seen = seen or known(simulation)
    return masterpiece_of(seen, attainable(simulation, trade, seen))


def last_of_its_kind(simulation: Mapping[str, Any], seen: Seen, removed: Mapping[str, int], trade: str) -> list[str]:
    """The definitions of ``removed`` that are the last the hero knows of, where without them a trade of theirs whose
    masterpiece isn't made would have nothing left to make one of (3.2). ``trade`` is the trade of the act itself."""
    gone = {one: count for one, count in removed.items()
            if seen.pack.get(one, 0) <= count and not seen.elsewhere.get(one)}
    if not gone:
        return []
    trades = {one for one, row in T.held(simulation).items() if not row.get("masterpiece")} | ({trade} - {""})
    trades = {one for one in trades if not _d(T.held(simulation).get(one)).get("masterpiece")}
    after = seen.without(gone)
    for one in sorted(trades):
        if attainable(simulation, one, seen) and not attainable(simulation, one, after):
            return sorted(gone)
    return []


def closed_line(simulation: Mapping[str, Any], trade: str, seen: Seen) -> str:
    """Why there is no way on to master for one who is able, as far as they know (3.2); "" when there is one."""
    from app.apps.rpg.rules.economy.markets import GOODS_NAMES

    if attainable(simulation, trade, seen):
        return ""
    for one in sorted(T.patterns(simulation)):
        made = seen.made_of(one)
        if not made or made["trade"] != trade or made["rarity"] == "common":
            continue
        lacks = [group for group in made["groups"] if not seen.has_group(group)]
        if lacks:
            goods = " or ".join(GOODS_NAMES.get(group, group) for group in lacks)
            return (f"You know how {made['name']} is made, but nobody you know of trades {goods}, "
                    "and no ground you have seen bears it.")
    return "You know of nothing finer to be made in this trade."


def names(simulation: Mapping[str, Any], seen: Seen) -> list[str]:
    """The things of the world the hero knows by name: what they had in their hands, what they know the making of,
    what is taught, sold, lies about or is promised where they have been."""
    return sorted(seen.met | set(T.patterns(simulation)) | set(seen.taught) | set(seen.written) | seen.all_ids())


__all__ = ["Seen", "attainable", "closed_line", "could_be_made", "known", "last_of_its_kind", "masterpiece_of", "masterpiece_rarity",
           "names", "nothing_finer", "pattern_to_be_had", "with_pattern"]

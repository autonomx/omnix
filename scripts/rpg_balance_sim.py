"""The balance simulation (RQ-5.3; docs/rpg/design/README.md, "Balance bands").

A deterministic "reasonable player" plays a campaign on the turn pipeline's own rules, in memory: each turn is read,
planned and resolved as the turn route does, its changes reduced, the world ticked and what it led to followed (quests,
pressures; no persistence, no narration, no model call). The policy rests when hurt, eats or buys food when hungry,
buys a better weapon or armour when it has coin to spare and wears it, keeps a bundle or two of what its weapon
shoots and takes up another when it has none (ammunition.md), has its gear improved where it carries the
materials (EV-5), takes every quest offered and does it (walks to its places, or its stage's first way: the creature,
the person, the place, the broker to report to), registers with a broker of paid work and takes a job from its board
when it holds none (guilds-and-fixers.md), fights what the world holds, breaks away when losing (from a finale, which has no breaking
away, it drinks a potion instead, if it has one), and otherwise wanders. ``simulate`` returns the
measures the bands are judged on after each checkpoint.
"""
from __future__ import annotations

from collections import deque
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
from rpg_balance_fights import Book, boss_report, boss_set, fights_report

# docs/rpg/design/README.md: (low, high) after 100 turns, and after 500. The late purse is what is left once the hero has
# bought what they can: Aurelia's middle campaign kept 210 of 1,010 earned before action points and 188 of 1,060 after
# (42 campaigns each), so a floor of 200 judged chance. Early on, the fights are judged on how many encounters came out
# well for the hero (Q-1078: a foe driven off counts), over all the campaigns: 0.75 to 0.90 in the three worlds.
BANDS = {
    100: {"level": (2, 4), "purse": (50, 2_000), "favourable_share": (0.65, 0.95), "defeats": (0, 3),
          "low_hp_share": (0.0, 0.15), "starving_share": (0.0, 0.05), "quests_completed": (1, 10_000)},
    500: {"level": (5, 9), "purse": (100, 10_000), "win_rate": (0.55, 0.90), "defeats": (0, 10),
          "low_hp_share": (0.0, 0.15), "starving_share": (0.0, 0.05), "quests_completed": (4, 10_000)},
}


@dataclass
class _Tally:
    fights_started: int = 0
    spent: int = 0  # copper paid out (EV-5: the purse rises and is spent)
    fights_won: int = 0
    defeats: int = 0
    low_hp_turns: int = 0
    starving_turns: int = 0
    unplanned: int = 0
    commands: dict[str, int] = field(default_factory=dict)
    fights: dict[str, dict[str, int]] = field(default_factory=dict)  # by foe: how each fight ended
    rounds: dict[str, list[int]] = field(default_factory=dict)  # EV-2: each won or lost fight's rounds, by kind
    boss_turns: int = 0
    boss_potions: int = 0
    # enemies.md section 17's measures: who is met, where, at what rank, in what numbers, and how it went.
    met: dict[str, int] = field(default_factory=dict)  # creatures met, by definition
    at_home: int = 0  # creatures met where they live
    creatures_met: int = 0
    ranks: dict[str, int] = field(default_factory=dict)
    group_sizes: dict[int, int] = field(default_factory=dict)
    by_rank: dict[str, list[int]] = field(default_factory=dict)  # [won, fought], by the first creature's rank
    by_region: dict[str, list[int]] = field(default_factory=dict)
    hp_lost: list[int] = field(default_factory=list)  # health lost in each creature encounter
    leaders: dict[str, int] = field(default_factory=dict)  # alphas, champions and masters met
    boss_hp_lost: list[int] = field(default_factory=list)
    boss_won: int = 0
    boss_fought: int = 0
    wild_turns: int = 0
    shots: int = 0  # ammunition used up in fights, what was paid for it, and the turns fought with none left
    shots_paid: int = 0
    dry_turns: int = 0
    quiet_turns: int = 0  # turns in a wild place where nothing lives


def _point_to_spend(session: Mapping[str, Any]) -> str:
    """The line that spends a waiting point on what can be bought now, or "" when nothing can."""
    from app.apps.rpg.rules.player import tree as growth_tree
    from app.apps.rpg.rules.player.progression import growth_choices

    if int(_player(session).get("unspent_points") or 0) <= 0:
        return ""
    offered = growth_choices(session)
    tree = _d(_d(session.get("state")).get("ability_tree"))
    for prefix, rows, words in (("skill:", growth_tree.skills(tree), "put a point in {}"),
                                ("attribute:", {}, "raise my {}"), ("ability:", growth_tree.abilities(tree), "learn {}")):
        for choice in offered:
            key = choice.removeprefix(prefix)
            if choice.startswith(prefix) and (prefix != "attribute:" or key in ("strength", "dexterity")):
                return words.format(_s(_d(rows.get(key)).get("name")) or key)
    return ""


def _player(session: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(session.get("simulation_state")).get("player_state"))


def _hp(session: Mapping[str, Any]) -> tuple[int, int]:
    pool = _d(_d(_player(session).get("resources")).get("hp"))
    return int(pool.get("current") or 0), max(1, int(pool.get("max") or 1))


def _purse(session: Mapping[str, Any]) -> int:
    currency = _d(_d(_player(session).get("inventory_state")).get("currency")) or _d(_player(session).get("currency"))
    return int(currency.get("gold") or 0) * 100 + int(currency.get("silver") or 0) * 10 + int(currency.get("copper") or 0)


def _world(session: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_d(session.get("simulation_state")).get("world_model"))


def _here(session: Mapping[str, Any]) -> str:
    return _s(_player(session).get("location_id"))


def _path_to(session: Mapping[str, Any], goals: set[str]) -> str:
    """The first place on the shortest road from here to any of ``goals`` ("" when none is reachable)."""
    here = _here(session)
    roads: dict[str, set[str]] = {}
    for route in _l(_world(session).get("routes")):
        a, b = _s(_d(route).get("from")), _s(_d(route).get("to"))
        roads.setdefault(a, set()).add(b)
        roads.setdefault(b, set()).add(a)
    seen, queue = {here}, deque([(here, "")])
    while queue:
        place, first = queue.popleft()
        if place in goals and place != here:
            return first
        for road in sorted(roads.get(place, ())):
            if road not in seen:
                seen.add(road)
                queue.append((road, first or road))
    return ""


def _wild(session: Mapping[str, Any], place_id: str) -> bool:
    from app.apps.rpg.rules.routines import is_wild

    return is_wild(_d(session.get("simulation_state")), place_id)


def _wild_places(session: Mapping[str, Any]) -> set[str]:
    """Where no one lives: where the world's creatures are met (encounters.md)."""
    return {_s(place) for place in _d(_world(session).get("locations")) if _wild(session, _s(place))}


def _name(session: Mapping[str, Any], place_id: str) -> str:
    return _s(_d(_d(_world(session).get("locations")).get(place_id)).get("name")) or place_id


def _food_offer(session: Mapping[str, Any], place_id: str) -> tuple[str, str]:
    """Food to buy at ``place_id`` and its seller: where the hero stands, the most calories for the coin among all
    who sell here (a provisions stall's rations among them, needs.md); elsewhere, a meal from someone there."""
    if place_id == _here(session):
        from app.apps.rpg.rules.economy.trade import offers_of, price_of, sellers_here

        simulation = _d(session.get("simulation_state"))
        best: tuple[float, str, str] | None = None
        for provider in sellers_here(simulation):
            for offer in offers_of(simulation, provider):
                kind = _s(offer.get("service_kind") or offer.get("kind"))
                added = [_d(row) for row in _l(_d(offer.get("effects")).get("items_added"))]
                food = kind in {"meal", "food", "drink_meal"} or (
                    kind == "staples" and bool(added) and bool(added[0].get("kcal")))  # a ration, a snack
                price = price_of(simulation, provider, offer)[0] if food else 0  # the market's price today
                if not food or price <= 0 or price > _purse(session):  # what the purse can't pay is not asked for
                    continue
                kcal = int(offer.get("kcal") or (added[0].get("kcal") if added else 0) or 800)
                if best is None or kcal / price > best[0]:
                    best = (kcal / price, _s(offer.get("label")), _s(provider.get("provider_name")))
        if best is not None:
            return best[1], best[2]
    world = _world(session)
    for provider_id, offers in sorted(_d(world.get("offers")).items()):
        person = _d(_d(world.get("npcs")).get(provider_id))
        if _s(person.get("location_id")) != place_id:
            continue
        for offer in _l(offers):
            if _s(_d(offer).get("service_kind") or _d(offer).get("kind")) in {"meal", "food", "drink_meal"}:
                return _s(_d(offer).get("label")), _s(person.get("name"))
    return "", ""


def _lodging(session: Mapping[str, Any], place_id: str) -> tuple[str, int]:
    """Someone here who lets rooms, and the cheapest room's price in copper (("", 0) when no one does)."""
    world = _world(session)
    for provider_id, offers in sorted(_d(world.get("offers")).items()):
        person = _d(_d(world.get("npcs")).get(provider_id))
        rooms = [_d(offer) for offer in _l(offers)
                 if _s(_d(offer).get("service_kind") or _d(offer).get("kind")) in {"lodging", "room"}]
        if _s(person.get("location_id")) == place_id and rooms:
            return _s(person.get("name")), min(_copper(_d(room.get("price"))) for room in rooms)
    return "", 0


def _spoils(session: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The spoils of fights the hero carries (not food)."""
    return [_d(item) for item in _l(_d(_player(session).get("inventory_state")).get("items"))
            if _s(_d(item).get("source")) == "loot" and _s(_d(item).get("category") or _d(item).get("type")) != "food"]


def _buyers(session: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """Who buys a carried spoil's kind: (where they are, the spoil's name, their name)."""
    found = []
    for provider_id, provider in sorted(_d(_world(session).get("providers")).items()):
        kinds = set(_l(_d(_d(provider).get("buys")).get("item_types")))
        for item in _spoils(session) if kinds else ():
            if _s(item.get("category") or item.get("type")) in kinds:
                found.append((_s(_d(provider).get("location_id")), _s(item.get("name")),
                              _s(_d(provider).get("provider_name"))))
    return found


SPOILS_TO_CARRY = 5  # a pack holding this many spoils is worth a walk to someone who buys them


def _spoils_to_sell(session: Mapping[str, Any]) -> tuple[str, str] | None:
    """A spoil of a fight the hero carries (not food), and someone here who buys its kind; else ``None``."""
    return next(((name, buyer) for place, name, buyer in _buyers(session) if place == _here(session)), None)


_GEAR_SLOTS = {"main_hand": "damage_max", "body": "armor", "off_hand": "armor", "head": "armor"}
CARE_COPPER = 60  # a purse with less than this is not worth a journey for a healer or a remedy
SPARE_COPPER = 300  # what the player keeps for food and rooms before spending on gear


def _gear(session: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the hero wears, by slot: the carried row and its numbers."""
    store = _d(_player(session).get("inventory_state"))
    worn = _d(store.get("equipment"))
    items = {_s(_d(item).get("item_id")): _d(item) for item in _l(store.get("items"))}
    return {slot: items[item_id] for slot, item_id in worn.items() if item_id in items}


def _equipment(row: Mapping[str, Any], simulation: Mapping[str, Any]) -> dict[str, Any]:
    """Where a piece is worn and what it fights with now: its snapshot, else as its definition is made at the hero's
    level (gear-and-items.md), its row for the hero's level."""
    from app.apps.rpg.rules.interactions import gear
    from app.apps.rpg.rules.interactions.equipment_runtime import gear_of
    from app.apps.rpg.rules.interactions.gear_items import hero_level

    made = gear_of(simulation, row) if row else {}
    if not _s(made.get("slot")):
        return {}
    return {"slot": _s(made.get("slot")), "stats": gear.row_for(made, hero_level(simulation))}


def _score(row: Mapping[str, Any], slot: str, simulation: Mapping[str, Any]) -> int:
    return int(_d(_equipment(row, simulation).get("stats")).get(_GEAR_SLOTS[slot]) or 0)


def gear_score(session: Mapping[str, Any]) -> int:
    """How well the hero is armed and armoured: the worn weapon's most damage and the worn armour's."""
    simulation = _d(session.get("simulation_state"))
    return sum(_score(row, slot, simulation) for slot, row in _gear(session).items() if slot in _GEAR_SLOTS)


SHOTS_TO_KEEP = 20  # fewer than this and the player buys a bundle where one is sold


def _bundle(session: Mapping[str, Any], type_id: str) -> tuple[str, str, int] | None:
    """A bundle of a type of shot sold here that the purse runs to: (its label, the seller's name, its price)."""
    from app.apps.rpg.rules.economy.trade import buy
    from app.apps.rpg.rules.interactions.ammunition import offered_type

    simulation, world, here = _d(session.get("simulation_state")), _world(session), _here(session)
    for provider_id, provider in sorted(_d(world.get("providers")).items()):
        if _s(_d(provider).get("location_id")) != here:
            continue
        for offer in map(_d, _l(_d(world.get("offers")).get(provider_id))):
            added = [_d(row) for row in _l(_d(offer.get("effects")).get("items_added"))]
            if len(added) != 1 or offered_type(simulation, added[0]) != type_id:
                continue
            outcome = buy(simulation, _s(offer.get("offer_id")), provider_id)
            paid = -sum(int(getattr(change, "delta_copper", 0) or 0) for change in (outcome.changes if outcome else ()))
            if outcome is not None and outcome.kind == "bought" and paid * 3 <= _purse(session):
                return _s(offer.get("label")), _s(_d(provider).get("provider_name")), paid
    return None


def _can_shoot(session: Mapping[str, Any], item: Mapping[str, Any]) -> bool:
    """Whether a weapon has what it shoots, carried or sold here; a sword has."""
    from app.apps.rpg.rules.interactions import ammunition

    simulation = _d(session.get("simulation_state"))
    takes = ammunition.taken_by(simulation, item) if item else None
    return takes is None or ammunition.count(simulation, takes.id) > 0 or _bundle(session, takes.id) is not None


def _another_weapon(session: Mapping[str, Any]) -> str:
    """The best carried weapon that has what it shoots, by name; "" when the one in hand is all there is."""
    simulation = _d(session.get("simulation_state"))
    held = _s(_gear(session).get("main_hand", {}).get("item_id"))
    ready = [item for item in map(_d, _l(_d(_player(session).get("inventory_state")).get("items")))
             if _s(item.get("item_id")) != held and _s(_equipment(item, simulation).get("slot")) == "main_hand"
             and _can_shoot(session, item)]
    return _s(max(ready, key=lambda item: _score(item, "main_hand", simulation), default={}).get("name"))


def _shots_step(session: Mapping[str, Any]) -> str:
    """More of what the weapon in hand shoots, bought while few are left; another weapon when none is."""
    from app.apps.rpg.rules.combat import shots

    held = shots.in_hand(_d(session.get("simulation_state")))
    if held.takes is None or held.carried >= SHOTS_TO_KEEP:
        return ""
    sold = _bundle(session, held.takes.id)
    if sold:
        return f"I buy {sold[0]} from {sold[1]}."
    other = _another_weapon(session) if held.empty else ""
    return f"I equip the {other}." if other else ""


def _gear_step(session: Mapping[str, Any]) -> str:
    """A better piece of gear carried and not worn, put on; one on sale here bought with coin to spare; else gear
    improved where an upgrade is sold. The trade rule is asked first, so a purchase it would refuse (an upgrade
    without its materials, or past the level's budget) is not tried."""
    from app.apps.rpg.rules.economy.trade import buy

    store = _d(_player(session).get("inventory_state"))
    worn = _gear(session)
    simulation = _d(session.get("simulation_state"))
    for item in map(_d, _l(store.get("items"))):
        slot = _s(_equipment(item, simulation).get("slot"))
        if slot in _GEAR_SLOTS and _can_shoot(session, item) and _s(item.get("item_id")) not in _d(store.get("equipment")).values() \
                and _score(item, slot, simulation) > _score(worn.get(slot, {}), slot, simulation):
            return f"I equip the {_s(item.get('name'))}."
    here = _here(session)
    world = _world(session)
    for provider_id, provider in sorted(_d(world.get("providers")).items()):
        if _s(_d(provider).get("location_id")) != here:
            continue
        for offer in map(_d, _l(_d(world.get("offers")).get(provider_id))):
            added = [_d(row) for row in _l(_d(offer.get("effects")).get("items_added"))]
            slot = _s(_equipment(added[0], simulation).get("slot")) if added else ""
            better = slot in _GEAR_SLOTS and _score(added[0], slot, simulation) > _score(worn.get(slot, {}), slot,
                                                                                         simulation)
            if not better and _s(offer.get("service_kind")) != "upgrade":
                continue
            outcome = buy(simulation, _s(offer.get("offer_id")), provider_id)
            paid = -sum(int(getattr(change, "delta_copper", 0) or 0) for change in (outcome.changes if outcome else ()))
            if outcome is not None and outcome.kind == "bought" and _purse(session) - paid >= SPARE_COPPER:
                return f"I buy {_s(offer.get('label'))} from {_s(_d(provider).get('provider_name'))}."
    return ""


def _potions(session: Mapping[str, Any]) -> int:
    """How many potions the hero carries."""
    return sum(int(_d(row).get("qty") or _d(row).get("quantity") or 1)
               for row in _l(_d(_player(session).get("inventory_state")).get("items"))
               if "potion" in _s(_d(row).get("name")).casefold())


def _copper(price: Mapping[str, Any]) -> int:
    return int(price.get("gold") or 0) * 100 + int(price.get("silver") or 0) * 10 + int(price.get("copper") or 0)


# The jobs the reasonable player takes from a board: those whose steps it knows how to do (a creature, a person, a
# place, the report); a haul, a shortage or a wanted person asks for more than it does.
_BROKER_SOURCES = frozenset({"pressure", "master", "person", "authored"})


def _broker_posts(simulation: Mapping[str, Any], broker_id: str = "") -> set[str]:
    from app.apps.rpg.rules.brokers import world as brokers_world

    return {_s(place) for row in brokers_world.brokers(simulation) if brokers_world.kept(row)
            and (not broker_id or row.get("id") == broker_id) for place in _l(row.get("location_ids"))}


def _broker_step(session: Mapping[str, Any], quests: list[dict[str, Any]]) -> tuple[str, set[str]]:
    """At a broker's post: a report owed, registering, or a job taken when none is held; else the posts with work.
    Each request is asked only when the broker's own rule would grant it (``deal``), so none is refused over and over."""
    from app.apps.rpg.rules.brokers import state as brokers_state
    from app.apps.rpg.rules.brokers.dealings import choices, deal, parsed

    simulation = _d(session.get("simulation_state"))
    granted = [(target, label) for target, label in choices(simulation) if not deal(session, target).refused]
    for target, label in granted:
        if parsed(target)[0] == "report":
            return f"I {label[0].lower()}{label[1:]}.", set()
    if any(parsed(target)[0] == "report" for target, _ in choices(simulation)):
        return "I wait for an hour.", set()  # the keeper is out: back within their hours
    if any(quest.get("status") == "active" and _d(quest.get("broker")) for quest in quests):
        return "", set()  # one job from a broker at a time, beside whatever else it is doing
    for target, label in granted:
        if parsed(target)[0] == "join":
            return f"I {label[0].lower()}{label[1:]}.", set()
    for target, label in granted:
        job_id = parsed(target)[1]
        broker_id = job_id.partition("|")[0]
        job = _d(brokers_state.listings(simulation, broker_id).get(job_id))
        if parsed(target)[0] == "take" and _s(job.get("source")) in _BROKER_SOURCES:
            return f"I {label[0].lower()}{label[1:]}.", set()
    from app.apps.rpg.rules.brokers import world as brokers_world

    posts = set()
    for row in brokers_world.brokers(simulation):
        if any(not job.get("taken") and _s(job.get("source")) in _BROKER_SOURCES
               for job in brokers_state.listings(simulation, _s(row.get("id"))).values()):
            posts |= _broker_posts(simulation, _s(row.get("id")))
    return "", posts - {_here(session)}


# A treatment as asked of a healer, and as the hero does it (the reader's words for the treat family).
_CARE = {"dress": ("dress my wound", "dress my wound"), "set": ("set my broken limb", "set my broken limb"),
         "nurse": ("nurse me", "nurse myself"), "dose": ("give me a remedy", "take my remedy"),
         "examine": ("look me over", "look myself over")}


def _medicine(session: Mapping[str, Any], wanted: list[str]) -> str:
    """The supply a treatment wants and the hero hasn't, by its offer's key: a known illness's own remedy, else a plain
    one; "" when nothing is lacking."""
    from app.apps.rpg.rules.health import course, supplies, treat

    simulation = _d(session.get("simulation_state"))
    for treatment in (treat.DRESS, treat.SET, treat.DOSE):
        if treatment in wanted and not treat.can(simulation, treatment):
            known = next((_s(row.get("illness")) for row in course.courses(_l(_player(session).get("conditions")))
                          if row.get("known") is True), "")
            return treat.SUPPLY.get(treatment) or supplies.remedy_key(known)
    return ""


def _care_step(session: Mapping[str, Any]) -> tuple[str, set[str]]:
    """Care for the hero's wounds and illness (disease-and-medicine.md, 12): asked of a healer who is here, else by
    the hero's own hands, else what it takes bought at a medicine stall; else the places to go to for it. The rules
    are asked first, so what they would refuse (too dear, too soon, a healer too busy) is not tried."""
    from app.apps.rpg.rules.economy.trade import buy
    from app.apps.rpg.rules.health import healers, supplies, treat

    simulation, world = _d(session.get("simulation_state")), _world(session)
    wanted = treat.wanted(simulation)
    if not wanted:
        return "", set()
    for healer in treat.here(simulation):
        if treat.may_ask(simulation, healer):
            continue
        for treatment in wanted:
            if not treat.treat(simulation, treatment, healer=healer).refused:
                return f"I ask {_s(_d(_d(world.get('npcs')).get(healer)).get('name'))} to {_CARE[treatment][0]}.", set()
    for treatment in wanted:
        if not treat.treat(simulation, treatment).refused:
            return f"I {_CARE[treatment][1]}.", set()
    lacking = _medicine(session, wanted)
    if not lacking:
        return "", set()
    stalls = set()
    for provider_id, provider in sorted(_d(world.get("providers")).items()):
        if not str(provider_id).endswith(supplies.STALL_SUFFIX):
            continue
        stalls.add(_s(_d(provider).get("location_id")))
        if _s(_d(provider).get("location_id")) != _here(session):
            continue
        for offer in map(_d, _l(_d(world.get("offers")).get(provider_id))):
            if _s(offer.get("offer_key")) == lacking:
                outcome = buy(simulation, _s(offer.get("offer_id")), provider_id)
                if outcome is not None and outcome.kind == "bought":
                    return f"I buy {_s(offer.get('label'))} from {_s(_d(provider).get('provider_name'))}.", set()
    if _purse(session) < CARE_COPPER:  # nor is a journey made for what the purse can't pay
        return "", set()
    return "", (stalls | set(healers.known_places(simulation).values())) - {_here(session)}


def _set_on(simulation: Mapping[str, Any], creature: Mapping[str, Any]) -> str:
    """The line that starts a fight with a kind of creature: hunting for another when the last one lies here and no
    quest wants more, since a blow at it is told that it is down already (rules/combat/aftermath.py)."""
    from app.apps.rpg.rules.combat.aftermath import beaten_here
    from app.apps.rpg.rules.combat.meetings import still_wanted

    name, kind = _s(creature.get("name")), _s(creature.get("definition_id"))
    hunts = beaten_here(simulation, kind) and not still_wanted(simulation, kind)
    return f"I hunt for another {name}." if hunts else f"I attack the {name}."


def _worth_asking(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether asking someone to join comes to anything: they come, or say what they want first. Someone who refuses, or
    whose terms the hero has heard, is not asked again every turn."""
    from app.apps.rpg.rules.party.join import join

    asked = join(simulation, npc_id)
    return bool(asked.changes) and not asked.refused




def _command(session: Mapping[str, Any], turn: int) -> str:
    """The reasonable player's next command."""
    simulation = _d(session.get("simulation_state"))
    hp, max_hp = _hp(session)
    combat = _d(simulation.get("combat_state"))
    if combat.get("active") is True:
        if hp >= max_hp * 0.25:
            from app.apps.rpg.rules.combat.fighters import blow_price

            record = _d(combat.get("hero_turn"))  # action-points.md: the turn's points go into blows, then it ends
            if record.get("acted") and int(record.get("points_left") or 0) < blow_price(simulation):
                return "I end my turn."
            from app.apps.rpg.rules.combat import points, shots

            held, left = shots.in_hand(simulation, combat), int(record.get("points_left") or 0)
            if held.unloaded and (not record.get("acted") or left >= shots.reload_price(simulation, held)):
                return f"I reload my {held.name}."
            other = _another_weapon(session) if held.empty and not held.unloaded else ""
            if other and (not record.get("acted") or left >= points.TAKE_IN_HAND):
                return f"I equip the {other}."
            foes = [_d(row) for row in _d(combat.get("participants")).values()
                    if _s(_d(row).get("side")) == "enemy" and int(_d(row).get("hp") or 0) > 0
                    and _s(_d(row).get("status") or "active") == "active"]
            beside = [row for row in foes if "player" in (row.get("engaged") or ())]
            if foes and not beside and held.empty:  # an empty weapon is bare hands: no charge, only closing in
                return f"I close in on the {_s(foes[0].get('name'))}."
            if foes and not beside and not held.shoots:
                name = _s(foes[0].get("name"))  # no foe beside the hero: a sword can't reach
                return f"I close in on the {name}." if record.get("acted") else f"I charge the {name}."
            return f"I keep striking the {_s((beside or foes)[0].get('name'))}." if foes else "I end my turn."
        finale = any(_d(row).get("no_escape") and _s(_d(row).get("side")) == "enemy" and int(_d(row).get("hp") or 0) > 0
                     for row in _d(combat.get("participants")).values())
        if not finale:  # a finale has no breaking away (EV-2): a potion if one is carried, else the fight goes on
            return "I break away and flee."
        potion = next((_s(_d(item).get("name")) for item in _l(_d(_player(session).get("inventory_state")).get("items"))
                       if "potion" in _s(_d(item).get("name")).casefold()), "")
        return f"I drink the {potion}." if potion else "I keep striking."
    thirst = int(_d(simulation.get("survival")).get("thirst") or 0)
    if thirst > 60 and int(_d(_d(simulation.get("survival")).get("waterskin")).get("draughts") or 0) > 0:
        return "I drink from my Waterskin."  # needs.md: the water carried first
    if thirst > 60:  # the skin is dry: filled where water is free (a town's well, a river), or off to such a place
        from app.apps.rpg.rules import survival

        if survival.waterskins(simulation):
            if survival.fills_freely(simulation, _here(session)):
                return "I fill my waterskin."
            step = _path_to(session, {place for place in _d(_world(session).get("locations"))
                                      if survival.fills_freely(simulation, place)})
            if step:
                return f"go to {_name(session, step)}"
    hunger = int(_d(simulation.get("survival")).get("hunger") or 0)
    if hunger > 60:
        from app.apps.rpg.rules.survival import nourishment

        food = next((_s(_d(item).get("name")) for item in _l(_d(_player(session).get("inventory_state")).get("items"))
                     if nourishment(simulation, _d(item)).get("need") == "hunger"  # food, never a potion (needs.md)
                     and _s(_d(item).get("name"))), "")
        if food:
            return f"I eat the {food}."
        label, seller = _food_offer(session, _here(session))
        if label:
            return f"I buy {label} from {seller}."
        places = {place for place in _d(_world(session).get("locations")) if _food_offer(session, place)[0]}
        step = _path_to(session, places)
        if step:
            return f"go to {_name(session, step)}"
    care, healing = _care_step(session)
    if care:
        return care
    if hp < max_hp * 0.40:  # a night's sleep heals (a short rest does not): a room where rooms are let, else a camp
        if any(_s(_d(row).get("service_kind")) == "lodging" and _s(_d(row).get("status")) == "active"
               for row in _l(simulation.get("active_services"))):
            return "I go to my room and sleep for the night."
        keeper, price = _lodging(session, _here(session))
        if keeper and _purse(session) >= price:
            return f"I rent a room for the night from {keeper}."
        if not keeper:
            return "I make camp and sleep for the night."
        # No coin for the room: out to where no one lets rooms, and camp there.
        step = _path_to(session, {place for place in _d(_world(session).get("locations")) if not _lodging(session, place)[0]})
        if step:
            return f"go to {_name(session, step)}"
    step = _path_to(session, healing) if healing else ""
    if step:
        return f"go to {_name(session, step)}"
    spoils = _spoils_to_sell(session)
    if spoils:  # what the fights left them, sold to someone here who buys its kind (food is kept)
        return f"I sell my {spoils[0]} to {spoils[1]}."
    carried = sum(int(item.get("qty") or item.get("quantity") or 1) for item in _spoils(session))
    if carried >= SPOILS_TO_CARRY:  # a full pack: off to someone who buys what it holds
        step = _path_to(session, {place for place, _, _ in _buyers(session) if place})
        if step:
            return f"go to {_name(session, step)}"
    gear = _shots_step(session) or _gear_step(session)
    if gear:  # better gear, put on or bought with coin to spare, or improved (EV-5)
        return gear
    spend = _point_to_spend(session)
    if spend:  # points waiting: a skill's next rank, then strength or dexterity, then an ability (ability-trees.md)
        return spend
    quests = [_d(quest) for quest in _l(_d(simulation.get("quest_state")).get("quests"))]
    offered = next((quest for quest in quests if quest.get("status") == "available"), None)
    if offered:
        return f"I accept the quest {_s(offered.get('title'))}."
    broker, posts = _broker_step(session, quests)
    if broker:
        return broker
    goals = posts | {_s(place) for quest in quests if quest.get("status") == "active" and not _l(quest.get("steps"))
             for place in _l(quest.get("locations")) if _s(place) not in _l(quest.get("visited_locations"))}
    for quest in quests:  # a quest of steps: its stage's first way (quests.md)
        steps, stage = _l(quest.get("steps")), int(_d(quest.get("progress")).get("stage") or 0)
        if quest.get("status") != "active" or stage >= len(steps):
            continue
        from app.apps.rpg.rules.quest.progress import step_ways

        condition = _d((step_ways(_d(steps[stage]))[0][0] or [{}])[0])
        if condition.get("defeat"):
            from app.apps.rpg.rules.combat.campaign_mechanics import campaign_creature_definition

            from app.apps.rpg.rules.ecology import lives_at

            creature = _d(campaign_creature_definition(simulation, _s(condition["defeat"])))
            places = {_s(place) for place in _l(quest.get("locations"))}
            homes = {place for place in _wild_places(session) if lives_at(simulation, creature, place)}
            if _s(creature.get("name")) and (_here(session) in places or _here(session) in homes):
                return _set_on(simulation, creature)
            goals.update(places or homes)  # hunted where the quest says, else where it lives (enemies.md, 2)
        elif condition.get("talk"):
            from app.apps.rpg.rules.routines import clock, whereabouts

            person = _d(_d(_world(session).get("npcs")).get(_s(condition["talk"])))
            about = [_s(word) for word in (_l(condition.get("about")) or [condition.get("about")]) if _s(word)]
            where = whereabouts(simulation, clock(simulation)).get(_s(condition["talk"]))  # where their day has them
            at = where.location_id if where else _s(person.get("location_id"))
            if at == _here(session):
                return f"I ask {_s(person.get('name'))} about the {about[0] if about else 'job'}."
            goals.add(at)
        elif condition.get("reach"):
            goals.add(_s(condition["reach"]))
        elif condition.get("report"):  # back to the broker to report (guilds-and-fixers.md, 8)
            goals.update(_broker_posts(simulation, _s(condition["report"])))
        elif condition.get("companion"):  # someone met along the way, asked to come
            from app.apps.rpg.rules.routines import clock, companions, present_at

            wanted = _s(condition["companion"])
            here = [npc for npc in present_at(simulation, _here(session), clock(simulation))
                    if npc not in companions(simulation) and wanted in {"anyone", npc} and _worth_asking(simulation, npc)]
            if here:
                name = _s(_d(_d(_world(session).get("npcs")).get(here[0])).get("name"))
                return f"I ask {name} to join my party."
    goals.discard("")
    if turn % 4 == 0 and not _wild(session, _here(session)):  # the world's creatures keep to the wild
        step = _path_to(session, _wild_places(session)) if turn % 8 == 0 else ""
        if step:
            return f"go to {_name(session, step)}"
    elif turn % 4 == 0:  # the world's creatures that live here, met now and then (enemies.md, 2)
        level = int(_player(session).get("level") or 1)
        creatures = sorted((row for row in _living_here(simulation, _here(session))
                            if _lowest(row) <= level + 2 and _s(row.get("name"))), key=lambda row: _s(row.get("name")))
        if creatures:
            return _set_on(simulation, creatures[turn // 4 % len(creatures)])
    step = _path_to(session, goals) if goals else ""
    if step:
        return f"go to {_name(session, step)}"
    neighbours = sorted({_s(_d(route).get("to")) if _s(_d(route).get("from")) == _here(session) else _s(_d(route).get("from"))
                         for route in _l(_world(session).get("routes"))
                         if _here(session) in {_s(_d(route).get("from")), _s(_d(route).get("to"))}})
    if neighbours and turn % 3 == 0:
        return f"go to {_name(session, neighbours[turn % len(neighbours)])}"
    return "look around"


def _answered(session: Mapping[str, Any], planned: Any, resolution: Any, text: str) -> tuple[Any, Any]:
    """A journey the game asked about first (needs.md): the reasonable player buys what the road needs when the
    purse runs to it, else goes on anyway, as the play screen's cards would have them."""
    from app.apps.rpg.session.turn.planning import PlannedAction
    from app.apps.rpg.session.turn.resolution import resolve_turn
    from app.apps.rpg.session.turn.travel import shortfall

    actions = [_d(getattr(choice, "action", None)) for choice in resolution.choices]
    if not any(action.get("confirm_supplies") is True for action in actions):
        return planned, resolution
    stock = next((_s(action.get("for_journey")) for action in actions if _s(action.get("for_journey"))), "")
    if stock and 0 < int(shortfall(session, stock).get("copper") or 0) <= _purse(session):
        answer = PlannedAction(mechanic="trade", for_journey=stock)
    else:
        answer = planned.model_copy(update={"confirmed": True})
    return answer, resolve_turn(answer, session, text)


def _said(session: Mapping[str, Any], planned: Any, resolution: Any, text: str) -> Any:
    """A conversation needs the model's line, which the simulation does not call: the person is taken to answer."""
    from app.apps.rpg.foundation.state.changes import DialogueExchanged
    from app.apps.rpg.rules.quest.progress import accepted_step

    if resolution.refused or any(isinstance(change, DialogueExchanged) for change in resolution.changes):
        return resolution
    step = accepted_step(_d(session.get("simulation_state")), planned.target_id, planned.slots.step)
    said = DialogueExchanged(npc_id=planned.target_id, player_line=text[:500], step=step)
    return replace(resolution, changes=[*resolution.changes, said])


def _turn(session: dict[str, Any], text: str) -> tuple[dict[str, Any], bool]:
    """One turn on the pipeline's rules, in memory; ``False`` when no rule of the pipeline plays it."""
    from app.apps.rpg.session.turn.intent import valid_readings
    from app.apps.rpg.session.turn.planning import plan_action
    from app.apps.rpg.session.turn.resolution import resolve_turn
    from app.apps.rpg.session.turn.run import turn_consequences
    from app.apps.rpg.session.turn.world_tick import world_tick
    from tests.support.rpg_line_reader.reader import read_line, scene_of

    simulation = _d(session.get("simulation_state"))
    # Every typed line is the model's to read (EV-9); the simulation reads it as the scripted model does.
    readings = valid_readings(list(read_line(session, text).get("readings") or ()), scene_of(session))
    planned = (plan_action(readings[0], fighting=_d(simulation.get("combat_state")).get("active") is True)
               if readings else None)
    resolution = resolve_turn(planned, session, text) if planned is not None else None
    if resolution is not None and resolution.refused and resolution.choices and planned is not None:
        planned, resolution = _answered(session, planned, resolution, text)  # a journey asked first (needs.md)
    if resolution is not None and planned is not None and planned.mechanic == "talk" and planned.target_id:
        resolution = _said(session, planned, resolution, text)
    if resolution is None:
        return session, False
    try:
        from app.apps.rpg.session.turn.body import lived_through
        from app.apps.rpg.session.turn.world_tick import clock_minute
        from app.apps.rpg.foundation.state.access import state_revision_of
        from app.apps.rpg.rules.later import FactPass

        facts = FactPass(_d(session.get("simulation_state")))
        document, _ = reduce(session, resolution.changes)
        key = f"sim:{_d(document.get('state')).get('turn_count')}"
        body = lived_through(document, minutes=resolution.minutes, stepped=resolution.stepped,
                             needs=resolution.needs, changes=resolution.changes, now=clock_minute(session),
                             turn_key=key)  # the body step (needs.md), as run_planned_turn takes it
        lived: list[Any] = list(body.changes)
        extra = body.minutes
        if lived:
            document, _ = reduce(document, lived)
        facts.note([*resolution.changes, *lived])
        if resolution.minutes + extra:
            ticked, _, _ = world_tick(document, minutes=resolution.minutes + extra, turn_key=key, facts=facts)
            document, _ = reduce(document, ticked)
        else:
            ticked = []
        # The turn's revision, one past the last, as a saved turn's is: conversations are keyed by it (ambient-talk.md,
        # 3), so a simulation that never saves would make the same one again and lose the turn to its rejection.
        runtime = _d(document.get("runtime_state"))
        document = {**document, "runtime_state": {**runtime, "state_revision": int(state_revision_of(runtime) or 0) + 1}}
        document, _, _ = turn_consequences(document, [*resolution.changes, *lived, *ticked],
                                           facts=facts)  # step 5: what it led to
    except ChangeRejected:
        return session, False
    return document, True


def _whole_turn(session: dict[str, Any], text: str, turn: int, book: Book | None = None) -> tuple[dict[str, Any], bool]:
    """A line of the player's, and in a fight what they do with the rest of the turn's points (action-points.md). The
    ``book`` looks at the fight after each."""
    document, played = _turn(session, text)
    if book:
        book.see(document, drank=_potions(document) < _potions(session))
    for _ in range(8):
        combat = _d(_d(document.get("simulation_state")).get("combat_state"))
        if not played or combat.get("active") is not True or not _d(combat.get("hero_turn")).get("acted"):
            break
        before = document
        after, went_on = _turn(document, _command(document, turn))
        document, _ = (after, True) if went_on else _turn(document, "I end my turn.")
        if book:
            book.see(document, drank=_potions(document) < _potions(before))
    return document, played


def _living_here(simulation: Mapping[str, Any], place: str) -> list[dict[str, Any]]:
    """The world's creatures that live at a place, none unique (enemies.md, 2)."""
    from app.apps.rpg.rules.ecology import definitions, is_unique, lives_at

    return [row for _, row in sorted(definitions(simulation).items())
            if not is_unique(row) and lives_at(simulation, row, place)]


def _lowest(row: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.creature_kinds import levels_of

    return levels_of(row)[0]


def _foes(combat: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A fight's creatures (not people), in the order they joined."""
    return [_d(row) for row in _d(combat.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy" and _d(row).get("kind") != "person"]


def _encounter_met(tally: _Tally, document: Mapping[str, Any], combat: Mapping[str, Any]) -> None:
    """A creature encounter's start, tallied (enemies.md, 17)."""
    from app.apps.rpg.rules.ecology import definitions, lives_at, master_region, region_of_place
    from app.apps.rpg.rules.ranks import rank_of

    simulation = _d(document.get("simulation_state"))
    foes, here, rows = _foes(combat), _here(document), definitions(simulation)
    if not foes:
        return
    tally.group_sizes[len(foes)] = tally.group_sizes.get(len(foes), 0) + 1
    for foe in foes:
        key, rank = _s(foe.get("definition_id")), rank_of(foe)
        tally.creatures_met += 1
        tally.met[key] = tally.met.get(key, 0) + 1
        tally.at_home += bool(key in rows and lives_at(simulation, rows[key], here))
        tally.ranks[rank] = tally.ranks.get(rank, 0) + 1
        for leader in (rank if rank in {"alpha", "champion"} else "", "master" if master_region(simulation, key) else ""):
            if leader:
                tally.leaders[leader] = tally.leaders.get(leader, 0) + 1
    tally.by_rank.setdefault(rank_of(foes[0]), [0, 0])[1] += 1
    tally.by_region.setdefault(region_of_place(simulation, here) or "?", [0, 0])[1] += 1


def _encounter_ended(tally: _Tally, combat: Mapping[str, Any], region: str, hp_lost: int, won: bool,
                     boss: bool) -> None:
    from app.apps.rpg.rules.ranks import rank_of

    foes = _foes(combat)
    if not foes:
        return
    tally.hp_lost.append(hp_lost)
    tally.by_rank.setdefault(rank_of(foes[0]), [0, 0])[0] += won
    tally.by_region.setdefault(region or "?", [0, 0])[0] += won
    if boss:
        tally.boss_fought += 1
        tally.boss_won += won
        tally.boss_hp_lost.append(hp_lost)


def _rates(rows: Mapping[str, list[int]]) -> dict[str, float]:
    return {key: round(won / fought, 3) for key, (won, fought) in sorted(rows.items()) if fought}


def _enemy_measures(tally: _Tally, turns: int) -> dict[str, Any]:
    """Section 17's measures of the enemies met (the whole encounter's, not each creature's)."""
    return {
        "creatures_per_100": round(len(tally.met) * 100 / turns, 2),
        "at_home_share": round(tally.at_home / tally.creatures_met, 3) if tally.creatures_met else None,
        "ranks_met": dict(sorted(tally.ranks.items())), "group_sizes": dict(sorted(tally.group_sizes.items())),
        "win_rate_by_rank": _rates(tally.by_rank), "win_rate_by_region": _rates(tally.by_region),
        "hp_lost_per_encounter": _median(tally.hp_lost), "leaders_met": dict(sorted(tally.leaders.items())),
        "quiet_share": round(tally.quiet_turns / tally.wild_turns, 3) if tally.wild_turns else None,
        "boss_win_rate": round(tally.boss_won / tally.boss_fought, 3) if tally.boss_fought else None,
        "boss_hp_lost": _median(tally.boss_hp_lost),
    }


def _measures(session: Mapping[str, Any], tally: _Tally, turns: int) -> dict[str, Any]:
    quests = [_d(quest) for quest in _l(_d(_d(session.get("simulation_state")).get("quest_state")).get("quests"))]
    return {
        "turns": turns, "level": int(_player(session).get("level") or 1), "purse": _purse(session),
        # EV-5's bands: how the hero is armed (the worn weapon's and armour's numbers) and the coin spent so far.
        "gear": gear_score(session), "spent": tally.spent,
        "win_rate": round(tally.fights_won / tally.fights_started, 3) if tally.fights_started else None,
        "fights_started": tally.fights_started, "defeats": tally.defeats,
        "low_hp_share": round(tally.low_hp_turns / turns, 3), "starving_share": round(tally.starving_turns / turns, 3),
        "quests_completed": sum(1 for quest in quests if quest.get("status") == "completed"),
        "unplanned": tally.unplanned,
        # ammunition.md's: shots used in a fight, what they cost, and how often the hero fought with none left.
        "shots_a_fight": round(tally.shots / tally.fights_started, 1) if tally.fights_started else None,
        "shots_paid": tally.shots_paid, "dry_turns": tally.dry_turns, "commands": dict(sorted(tally.commands.items(), key=lambda kv: -kv[1])[:8]),
        # One campaign's own median rounds and potion share: the targets are judged on all of them (rpg_balance_fights).
        "ordinary_fight_rounds": _median(tally.rounds.get("ordinary", [])),
        "boss_fight_rounds": _median(tally.rounds.get("boss", [])),
        "boss_potion_share": round(tally.boss_potions / tally.boss_turns, 3) if tally.boss_turns else None,
        "fights": deepcopy(tally.fights),  # as it stands now: the tally goes on after this checkpoint
        **_enemy_measures(tally, turns),
    }


def _shots_carried(session: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.interactions import ammunition

    simulation = _d(session.get("simulation_state"))
    return sum(ammunition.count(simulation, type_id) for type_id in ammunition.types_of(simulation))


def _dry(session: Mapping[str, Any]) -> bool:
    """A weapon in hand that shoots, and nothing carried to shoot with it."""
    from app.apps.rpg.rules.combat import shots

    held = shots.in_hand(_d(session.get("simulation_state")))
    return held.takes is not None and held.carried <= 0


def simulate(session: Mapping[str, Any], *, turns: int = 500, checkpoints: tuple[int, ...] = (100, 500),
             number: int = 0) -> dict[int, dict]:
    """Play ``turns`` turns; the measures at each checkpoint, with the campaign's list of encounters so far and one
    boss fight of the hero as they stand there (``rpg_balance_fights``; ``number`` names which boss)."""
    from app.apps.rpg.rules.player.player_progression_state import ensure_player_progression_state
    from app.apps.rpg.session.public_state_bridge import hydrate_simulation_player

    document = hydrate_simulation_player(deepcopy(dict(session)))
    document["simulation_state"]["player_state"] = ensure_player_progression_state(_player(document))
    tally, report, book = _Tally(), {}, Book(document)
    fight_start: tuple[int, str] = (_hp(document)[0], "")
    for turn in range(1, turns + 1):
        text = _command(document, turn)
        verb = text.split()[1] if text.startswith("I ") else text.split()[0]
        tally.commands[verb] = tally.commands.get(verb, 0) + 1
        fighting = _d(_d(document.get("simulation_state")).get("combat_state")).get("active") is True
        defeats = int(_player(document).get("defeats") or 0)
        purse, potions, carried = _purse(document), _potions(document), _shots_carried(document)
        tally.dry_turns += fighting and _dry(document)
        if _wild(document, _here(document)) and not fighting:  # how often a wild place holds nothing (section 17)
            tally.wild_turns += 1
            tally.quiet_turns += not _living_here(_d(document.get("simulation_state")), _here(document))
        document, played = _whole_turn(document, text, turn, book)
        if text.startswith("I buy"):  # coin paid for goods and services (a defeat's loss is no purchase)
            tally.spent += max(0, purse - _purse(document))
            tally.shots_paid += max(0, purse - _purse(document)) if _shots_carried(document) > carried else 0
        else:
            tally.shots += max(0, carried - _shots_carried(document))
        if not played:
            tally.unplanned += 1
            document, _ = _turn(document, "wait")
            book.see(document)
        combat = _d(_d(document.get("simulation_state")).get("combat_state"))
        if not fighting and combat.get("active") is True:
            tally.fights_started += 1
            _encounter_met(tally, document, combat)
            from app.apps.rpg.rules.ecology import region_of_place

            fight_start = (_hp(document)[0], region_of_place(_d(document.get("simulation_state")), _here(document)))
        if fighting and combat.get("active") is not True and combat.get("ended_reason") == "enemy_side_defeated":
            tally.fights_won += 1
        boss = any(_d(row).get("boss") for row in _d(combat.get("participants")).values()
                   if _s(_d(row).get("side")) == "enemy")
        if fighting and boss:  # a boss fight's turns, and those spent on a potion (EV-2's pacing)
            tally.boss_turns += 1
            tally.boss_potions += _potions(document) < potions  # one was drunk, not only asked for
        if fighting and combat.get("active") is not True and combat.get("ended_reason") in {
                "enemy_side_defeated", "party_side_defeated"}:
            tally.rounds.setdefault("boss" if boss else "ordinary", []).append(int(combat.get("round") or 1))
        if fighting and combat.get("active") is not True:
            start_hp, region = fight_start
            _encounter_ended(tally, combat, region, max(0, start_hp - _hp(document)[0]),
                             combat.get("ended_reason") == "enemy_side_defeated", boss)
        if fighting and combat.get("active") is not True:
            foe = next((_s(_d(row).get("name")) for row in _d(combat.get("participants")).values()
                        if _s(_d(row).get("side")) == "enemy"), "?")
            ended = tally.fights.setdefault(foe, {})
            ended[_s(combat.get("ended_reason")) or "?"] = ended.get(_s(combat.get("ended_reason")) or "?", 0) + 1
        tally.defeats += int(_player(document).get("defeats") or 0) > defeats
        hp, max_hp = _hp(document)
        tally.low_hp_turns += hp < max_hp * 0.25
        body = _d(_d(document.get("simulation_state")).get("survival"))  # hungry or thirsty past critical (needs.md)
        tally.starving_turns += max(int(body.get("hunger") or 0), int(body.get("thirst") or 0)) >= 85
        if turn in checkpoints:
            report[turn] = {**_measures(document, tally, turn), "encounters": book.rows(),
                            "boss_set": boss_set(document, number)}
    return report


def _one_of(asked: tuple[dict[str, Any], int, int]) -> dict[int, dict]:
    document, number, turns = asked
    # Another campaign of the same start: its turns are counted from elsewhere, and every die is named by its turn.
    state = _d(document.get("state"))
    return simulate({**document, "state": {**state, "turn_count": int(state.get("turn_count") or 0) + 1_000 * number}},
                    turns=turns, checkpoints=(100, turns), number=number)


def typical(session: Mapping[str, Any], *, campaigns: int = 28, turns: int = 500, jobs: int = 6) -> dict[int, dict]:
    """The median of each measure over several campaigns from the same start. One campaign says little: a hero who loses
    an early fight is poorer and weaker for hundreds of turns, so a change of one die moves every measure
    (action-points.md, 10: ten campaigns on the same rules won from 0.33 to 0.73 of their fights). With fourteen the
    median of the early win rate, over a dozen fights each, still moved by 0.07 from one start to another."""
    from concurrent.futures import ProcessPoolExecutor

    asked = [(dict(session), number, turns) for number in range(campaigns)]
    if jobs <= 1:
        reports = [_one_of(one) for one in asked]
    else:
        with ProcessPoolExecutor(min(jobs, campaigns)) as pool:
            reports = list(pool.map(_one_of, asked))
    out: dict[int, dict] = {}
    for turn in reports[0]:
        rows = [report[turn] for report in reports]
        out[turn] = {**rows[0], **{key: _median([row[key] for row in rows if row.get(key) is not None])
                                   for key, value in rows[0].items()
                                   if value is None or (isinstance(value, (int, float)) and not isinstance(value, bool))}}
        out[turn].pop("encounters", None)  # one campaign's list: the joined one is counted instead (Q-1078)
        out[turn]["counted"] = fights_report([one for row in rows for one in row["encounters"]])
        out[turn]["boss_set"] = boss_report([one for row in rows for one in row["boss_set"]])
    return out


def _median(values: list[Any]) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    return float(ordered[middle]) if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def outside(report: Mapping[int, Mapping[str, Any]]) -> list[str]:
    """The bands a report breaks."""
    broken = []
    for turns, measures in report.items():
        for key, (low, high) in BANDS.get(turns, {}).items():
            value = measures.get(key, _d(measures.get("counted")).get(key))
            if value is not None and not low <= value <= high:
                broken.append(f"after {turns} turns, {key} {value} is outside {low}-{high}")
    return broken


__all__ = ["BANDS", "outside", "simulate", "typical"]

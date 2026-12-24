"""Powers that have to be found (docs/rpg/design/powers.md, section 9): what a world's ``study`` powers ask besides
points, and where each can be found. Pure.

- **Which:** a power had by ``study``, from tier 2 up. Tier 1 and a path's free abilities need no finding. The launch keeps a
  row of each in the world model (``TO_FIND``), so an older campaign, which has none, asks for no finding.
- **Found** from a teacher who is here (coin and time: ``learn``) or by reading a writing of it, which is used up
  (``read``). One finding serves the whole party, and a respec doesn't take it back (``PowerFound``).
- **Always to be found.** What counts is a teacher somewhere and a writing somebody sells (``ways_to``); a writing in a
  chest or given for a quest comes on top. When a power has no such way left, and the party neither found it nor carries a
  writing of it, a plain writing is for sale at the stall nearest to where the last way was (``for_sale``): worked out as
  it is asked for, and kept nowhere.
- **Where it is** the hero always knows roughly (``hint``): the region, and whether it is a teacher or a writing; the name
  once they have met or heard of the person or thing. People asked answer from what they know (``told_by``).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, NamedTuple

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import EntryMet, PowerFound, PurseChanged, StateChange
from app.apps.rpg.rules import routines
from app.apps.rpg.rules.player import tree as growth_tree
from app.apps.rpg.rules.player.services import ServiceOutcome
from app.apps.rpg.rules.powers import contract
from app.apps.rpg.rules.powers.things import DAY

TO_FIND = "to_find"  # in the world model's ``powers``: a row for each power that has to be found
FIRST_TIER = 2  # tier 1 needs no finding
MEALS_A_TIER = 5
LESSON_K = 800  # of a lesson's price, where a school stands
MINUTES_A_TIER = 60
READ_MINUTES = 60
MEAL_K = 1000  # an author's price is in meals x1000, as a permit's
TEACHER, WRITING = "teacher", "writing"
PREFIX = "writing:"  # a plain writing's item id, before the power's
TOPIC = "power:"  # a power as something to ask people about, before its id
TOPICS_MOST = 6
ANY = TOPIC + "any"  # asked what they could teach, or who could teach the hero something, with no power named


class Way(NamedTuple):
    """One way to find a power: who teaches it, or who sells which writing of it."""

    kind: str
    who: str
    place: str
    item_id: str = ""


# -- which powers, and which are found -------------------------------------------------------------------------------------

def must_be_found(tree: Mapping[str, Any], ability: Mapping[str, Any]) -> bool:
    source = contract.sources(tree).get(_s(ability.get("power"))) or {}
    return (contract.number(ability.get("tier")) or 1) >= FIRST_TIER and contract.STUDY in contract.had_by(ability, source)


def rows_of(tree: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The powers of a tree that have to be found, as the world model keeps them."""
    return [{"ability_id": ability_id, "name": _s(row.get("name")) or ability_id, "tier": contract.number(row.get("tier")) or 1,
             "level": max(1, contract.number(row.get("level_required")) or 1), "path_id": _s(row.get("path_id"))}
            for ability_id, row in growth_tree.abilities(tree).items() if must_be_found(tree, row)]


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def to_find(world_model: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {_s(row.get("ability_id")): row for row in map(_d, _l(_d(world_model.get("powers")).get(TO_FIND)))}


def found(simulation: Mapping[str, Any], ability_id: str) -> bool:
    return ability_id in _d(_d(_sections.powers_of(simulation)).get("found"))


def needs(simulation: Mapping[str, Any], ability_id: str) -> str:
    """What the growth tree says of a power still to be found, and where; "" for one that is found or needs none."""
    if ability_id not in to_find(_world(simulation)) or found(simulation, ability_id):
        return ""
    where = hint(simulation, ability_id)
    return f"a source to learn it from ({where})" if where else "a source to learn it from"


# -- teachers and writings ---------------------------------------------------------------------------------------------------

def taught(row: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The powers a person teaches or a writing holds (``teaches_powers``), by id, with the author's own terms."""
    rows = [entry if isinstance(entry, Mapping) else {"power": entry} for entry in _l(row.get("teaches_powers"))]
    return {_s(entry.get("power")): _d(entry) for entry in rows if _s(entry.get("power"))}


def price(world_model: Mapping[str, Any], tier: int, terms: Mapping[str, Any] | None = None) -> int:
    """What a teacher asks, and what a plain writing costs, in copper: the author's price, else five meals a tier."""
    from app.apps.rpg.rules.economy.pricing import median_meal
    from app.apps.rpg.rules.rides import half_up

    meals = contract.number(_d(terms).get("price"))
    return max(1, half_up((meals if meals and meals > 0 else MEALS_A_TIER * MEAL_K * max(1, tier)) * max(1, median_meal(world_model)), MEAL_K))


def lesson_price(simulation: Mapping[str, Any], tier: int, terms: Mapping[str, Any] | None = None) -> int:
    """What a teacher asks the hero who is with them: ``price``, four fifths of it where a school stands
    (building-and-places.md, 10.1). A writing costs the same everywhere."""
    from app.apps.rpg.rules.places import standing

    asked = price(_world(simulation), tier, terms)
    schooled = standing.stands_at(simulation, routines.hero_location(simulation), standing.SCHOOL)
    return max(1, -(-asked * LESSON_K // 1000)) if schooled else asked


def minutes(tier: int, terms: Mapping[str, Any] | None = None) -> int:
    hours = contract.number(_d(terms).get("hours"))
    return hours * 60 if hours and hours > 0 else MINUTES_A_TIER * max(1, tier)


def _people(world_model: Mapping[str, Any]) -> dict[str, Any]:
    return _d(world_model.get("npcs"))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_people(_world(simulation)).get(npc_id)).get("name")) or npc_id


def teacher_here(simulation: Mapping[str, Any], ability_id: str) -> tuple[str, dict[str, Any]]:
    """Who here teaches a power, and their terms; ("", {}) for nobody. One who knows the hero before one who takes them
    for somebody else (stealth-and-intrigue.md, 7)."""
    from app.apps.rpg.rules.intrigue.gate import known_first

    people = _people(_world(simulation))
    for npc_id in known_first(simulation, sorted(routines.present_now(simulation)[1])):
        terms = taught(_d(people.get(npc_id))).get(ability_id)
        if terms is not None:
            return npc_id, terms
    return "", {}


def choices(simulation: Mapping[str, Any]) -> list[str]:
    """What somebody here would teach the hero now, as a reading names it."""
    return [f"learn:{ability_id}" for ability_id in to_find(_world(simulation))
            if not found(simulation, ability_id) and teacher_here(simulation, ability_id)[0]]


def lessons_here(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the tree view shows of the powers taught here: who teaches each, their price and their hours."""
    from app.apps.rpg.rules.economy.trade import coins

    world, out = _world(simulation), []
    for choice in choices(simulation):
        row = to_find(world)[choice.removeprefix("learn:")]
        who, terms = teacher_here(simulation, row["ability_id"])
        out.append({"ability_id": row["ability_id"], "name": row["name"], "teacher": _name(simulation, who), "choice": choice,
                    "price": coins(lesson_price(simulation, row["tier"], terms), simulation),
                    "hours": minutes(row["tier"], terms) // 60})
    return out


def _refused(line: str, **detail: Any) -> ServiceOutcome:
    return ServiceOutcome(lines=[line], refused=True, detail=detail)


def learn(document: Mapping[str, Any], choice: str) -> ServiceOutcome:
    """A power learned from a teacher who is here: their price, and their hours."""
    from app.apps.rpg.rules.economy.market_trade import payee
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.intrigue.gate import only_knows
    from app.apps.rpg.rules.player.services import purse_of

    simulation = _d(_sections.simulation_state_of(document))
    world, wanted = _world(simulation), _s(choice).removeprefix("learn:").strip()
    rows = to_find(world)
    ability_id = wanted if wanted in rows else next(
        (key for key, row in rows.items() if _s(row.get("name")).casefold() == wanted.casefold()), "")
    if not ability_id:
        return _refused("That is not something a teacher could show you.")
    row = rows[ability_id]
    if found(simulation, ability_id):
        return _refused(f"You have found {row['name']} already.", ability_id=ability_id)
    who, terms = teacher_here(simulation, ability_id)
    if not who:
        return _refused(f"Nobody here teaches {row['name']}.", ability_id=ability_id)
    if stranger := only_knows(simulation, who):
        return _refused(stranger, ability_id=ability_id)
    asked = lesson_price(simulation, row["tier"], terms)
    purse = purse_of(_d(_sections.player_state_of(simulation)))
    name = _name(simulation, who)
    if purse < asked:
        return _refused(f"{name} asks {coins(asked, simulation)} to teach you {row['name']}. You have {coins(purse, simulation)}.",
                        ability_id=ability_id, price=asked)
    return ServiceOutcome(
        [PurseChanged(delta_copper=-asked, reason=f"taught {row['name']}", counterparty=payee(simulation, who, "sink:service")),
         _found(simulation, ability_id)],
        [f"{name} teaches you {row['name']}, for {coins(asked, simulation)}. {_to_own(row)}"],
        minutes=minutes(row["tier"], terms), detail={"ability_id": ability_id, "teacher_id": who, "price": asked})


def _found(simulation: Mapping[str, Any], ability_id: str) -> PowerFound:
    return PowerFound(ability_id=ability_id, at=routines.clock(simulation))


def writing_of(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> list[str]:
    """The powers a carried thing holds in writing, of those its world has to find; [] for anything else."""
    from app.apps.rpg.rules.interactions import gear_items

    rows = to_find(_world(simulation))
    if not rows:
        return []
    held = taught(item) or taught(_d(gear_items.definition(simulation, gear_items.definition_id_of(item), fallback={})))
    return [ability_id for ability_id in held if ability_id in rows]


def written_of(simulation: Mapping[str, Any], held: Iterable[str]) -> str:
    """What a writing teaches, for one who looks at it or sells it ("how Ghost Door and Black Ice are done"); "" for
    powers its world has not to find (the playtest: the manual's own seller couldn't say what it teaches)."""
    rows = to_find(_world(simulation))
    names = [rows[ability_id]["name"] for ability_id in held if ability_id in rows]
    if not names:
        return ""
    return f"how {' and '.join(names)} {'is' if len(names) == 1 else 'are'} done"


def _to_own(row: Mapping[str, Any]) -> str:
    """What a power found still takes ("a point" was told of one that cost three)."""
    from app.apps.rpg.rules.player.tree import ability_cost

    points = ability_cost(row)
    return f"It takes {'a point' if points == 1 else f'{points} points'} to make it your own."


def offered_writing(simulation: Mapping[str, Any], offer: Mapping[str, Any]) -> str:
    """What the writing an offer sells teaches; "" for anything else."""
    held = [ability_id for added in map(_d, _l(_d(offer.get("effects")).get("items_added")))
            for ability_id in _written_in(_world(simulation), added)]
    return written_of(simulation, dict.fromkeys(held))


def read(simulation: Mapping[str, Any], item: Mapping[str, Any]) -> tuple[list[StateChange], list[str]]:
    """An hour's reading of a writing: what it finds, in changes and words; no change when the party knew it all."""
    rows = to_find(_world(simulation))
    held = writing_of(simulation, item)
    new = [ability_id for ability_id in held if not found(simulation, ability_id)]
    if not new:
        return [], [f"The {_s(item.get('name'))} has nothing in it you haven't found already; you keep it."]
    names = " and ".join(rows[ability_id]["name"] for ability_id in new)
    return ([_found(simulation, ability_id) for ability_id in new],
            [f"You read the {_s(item.get('name'))} for an hour and find how {names} is done. " + " ".join(dict.fromkeys(_to_own(rows[key]) for key in new))])


# -- where each can be found -------------------------------------------------------------------------------------------------

def _offered(world_model: Mapping[str, Any]) -> Iterable[tuple[str, dict[str, Any], dict[str, Any]]]:
    """(the seller, the offer, what it adds) for everything the world's sellers sell."""
    for provider, offers in sorted(_d(world_model.get("offers")).items()):
        for offer in map(_d, _l(offers)):
            for added in map(_d, _l(_d(offer.get("effects")).get("items_added"))):
                yield str(provider), offer, added


def sellers_of(world_model: Mapping[str, Any], item_id: str) -> list[str]:
    """Who sells a thing, in the world's order."""
    return list(dict.fromkeys(seller for seller, _offer, added in _offered(world_model) if _s(added.get("item_id")) == item_id))


def _written_in(world_model: Mapping[str, Any], added: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    item_id = _s(added.get("item_id"))
    own = next((row for row in map(_d, _l(world_model.get("items"))) if _s(row.get("id")) == item_id), {})
    return taught(added) or taught(own)


def placed(world_model: Mapping[str, Any]) -> dict[str, list[Way]]:
    """Every way its author gave each power to be found: who teaches it and where they live, who sells a writing of it."""
    ways: dict[str, list[Way]] = {ability_id: [] for ability_id in to_find(world_model)}
    if not ways:
        return ways
    days = routines.written_days(world_model)
    for npc_id, person in sorted(_people(world_model).items()):
        for ability_id in taught(_d(person)):
            if ability_id in ways:
                ways[ability_id].append(Way(TEACHER, str(npc_id), _s(_d(person).get("location_id")) or _mostly(days.get(str(npc_id)))))
    providers = _d(world_model.get("providers"))
    for provider, _, added in _offered(world_model):
        for ability_id in _written_in(world_model, added):
            if ability_id in ways:
                ways[ability_id].append(Way(WRITING, provider, _s(_d(providers.get(provider)).get("location_id")), _s(added.get("item_id"))))
    return ways


def _mostly(day: Any) -> str:
    """Where somebody without a home of their own spends most of their day; "" for no day."""
    hours: dict[str, int] = {}
    for hour in range(24):
        place = _s(routines.step_at(_l(day), hour * 60).get("location_id"))
        hours[place] = hours.get(place, 0) + (1 if place and place != routines.HOME else 0)
    most = max(sorted(hours), key=lambda place: hours[place])
    return most if hours[most] else ""


def _gone(simulation: Mapping[str, Any], way: Way) -> bool:
    """Whether a way is lost for good: its teacher or seller dead, or its writing sold out and never stocked again."""
    from app.apps.rpg.rules.economy.trade import stock_left

    world = _world(simulation)
    person = _d(_people(world).get(way.who))
    if person.get("dead") is True:
        from app.apps.rpg.foundation.state import kinship

        return way.kind == TEACHER or not _d(kinship.kept_stall(simulation, way.who)).get("runner")
    if way.kind == TEACHER:
        return not person
    offers = [offer for provider, offer, added in _offered(world) if provider == way.who and _s(added.get("item_id")) == way.item_id]
    return all(stock_left(simulation, offer) == 0 and offer.get("restock_per_day") == 0 for offer in offers)


def ways_to(simulation: Mapping[str, Any], ability_id: str) -> list[Way]:
    """The ways to find a power that are still open; a plain writing of it where all its own are lost."""
    ways = placed(_world(simulation)).get(ability_id) or []
    still = [_as_it_is(simulation, way) for way in ways if not _gone(simulation, way)]
    if still:
        return still
    stall = _stall_for(simulation, ways)
    return [Way(WRITING, stall, _s(_d(_d(_world(simulation).get("providers")).get(stall)).get("location_id")), PREFIX + ability_id)] if stall else []


def _as_it_is(simulation: Mapping[str, Any], way: Way) -> Way:
    """A teacher who moved is found where they live now."""
    from app.apps.rpg.rules.homes import moved_to

    moved = moved_to(simulation, way.who) if way.kind == TEACHER else ""
    return way._replace(place=moved) if moved else way


def _stall_for(simulation: Mapping[str, Any], ways: list[Way]) -> str:
    """The stall that sells a plain writing once a power's own ways are lost: the nearest to where the last of them was
    that the hero can reach by open roads; near the start for a power its world put nowhere."""
    from app.apps.rpg.rules import permits
    from app.apps.rpg.rules.economy.staples import STALL_PREFIX

    world = _world(simulation)
    starts = [ways[-1].place] if ways and ways[-1].place else [_s(world.get("start_location_id"))]
    stall = STALL_PREFIX + permits.nearest_settlement(world, starts, permits.open_from_start(world))
    return stall if stall in _d(world.get("providers")) else ""


def _lost_today(simulation: Mapping[str, Any], ways: list[Way]) -> bool:
    """Whether a power's last way went only today: its plain writing is for sale from the next dawn. A sale is dated by
    the seller's count, a death by the word of it; one nobody can date is taken as past."""
    from app.apps.rpg.rules.word import state as word_state

    today = routines.clock(simulation) // DAY
    stock, words = _d(_d(simulation.get("trade")).get("stock")), word_state.words(simulation)
    for way in ways:
        dated = [_d(words.get(f"{word}:{way.who}")).get("day") for word in ("death", "family:died")]
        dated += [_d(stock.get(_s(offer.get("offer_id")))).get("day") for provider, offer, added in _offered(_world(simulation))
                  if provider == way.who and _s(added.get("item_id")) == way.item_id] if way.kind == WRITING else []
        if today in dated:
            return True
    return False


def carried(simulation: Mapping[str, Any], ability_id: str) -> bool:
    """Whether the party carries a writing of a power."""
    from app.apps.rpg.rules.interactions.items import inventory_items
    from app.apps.rpg.rules.party.members import active_members

    theirs = (_d(row) for one in active_members(simulation) for row in _l(_d(_d(one).get("inventory")).get("items")))
    return any(ability_id in writing_of(simulation, row) for row in (*inventory_items(simulation), *theirs))


def for_sale(simulation: Mapping[str, Any], stall: str) -> list[dict[str, Any]]:
    """The plain writings a stall sells now: of each power whose own ways are all lost, and which the party neither
    found nor carries in writing."""
    from app.apps.rpg.foundation.state.sections import Purse
    from app.apps.rpg.rules.economy.staples import STAPLES_KIND

    world, out = _world(simulation), []
    for ability_id, ways in placed(world).items():
        if found(simulation, ability_id) or any(not _gone(simulation, way) for way in ways):
            continue
        if _stall_for(simulation, ways) != stall or _lost_today(simulation, ways) or carried(simulation, ability_id):
            continue
        row = to_find(world)[ability_id]
        label = f"Writing: {row['name']}"
        out.append({"offer_id": f"{stall}:{PREFIX}{ability_id}", "offer_key": PREFIX + ability_id, "provider_id": stall,
                    "label": label, "service_kind": STAPLES_KIND, "staple": True, "quality": "plain", "stock": None,
                    "price": Purse.of_copper(price(world, row["tier"])).model_dump(),
                    "effects": {"items_added": [{"item_id": PREFIX + ability_id, "name": label, "quantity": 1, "type": "book",
                                                 "description": f"How {row['name']} is done, for whoever has the skill to follow it.",
                                                 "teaches_powers": [ability_id]}]}})
    return out


# -- what the hero, and the people they ask, know of it ----------------------------------------------------------------------

def _region(simulation: Mapping[str, Any], place: str) -> str:
    """What the part of the world a place lies in is called: its region, else its settlement, else the place."""
    from app.apps.rpg.rules.crime import law

    world = _world(simulation)
    places = _d(world.get("locations"))
    row = _d(places.get(place))
    return _s(row.get("region_name")) or _s(_d(places.get(law.settlement_of(world, place))).get("name")) or _s(row.get("name"))


def _known(simulation: Mapping[str, Any], way: Way) -> bool:
    from app.apps.rpg.rules.economy.staples import is_stall
    from app.apps.rpg.rules.hero_knowledge import known_entries

    known = known_entries(simulation)
    return is_stall(way.who) or way.who in known or bool(way.item_id) and way.item_id in known


def _item_name(simulation: Mapping[str, Any], way: Way) -> str:
    return next((_s(row.get("name")) for row in map(_d, _l(_world(simulation).get("items"))) if _s(row.get("id")) == way.item_id), "a writing of it")


def _seller(simulation: Mapping[str, Any], way: Way) -> str:
    provider = _d(_d(_world(simulation).get("providers")).get(way.who))
    return _s(_d(_people(_world(simulation)).get(way.who)).get("name")) or _s(provider.get("provider_name")) or "somebody"


def _place_name(simulation: Mapping[str, Any], place: str) -> str:
    return _s(_d(_d(_world(simulation).get("locations")).get(place)).get("name")) or _region(simulation, place)


def _named(simulation: Mapping[str, Any], way: Way) -> str:
    where = _place_name(simulation, way.place)
    if way.kind == TEACHER:
        return f"{_name(simulation, way.who)} teaches it" + (f", {where}" if where else "")
    return f"{_seller(simulation, way)} sells {_item_name(simulation, way)}" + (f", {where}" if where else "")


def hint(simulation: Mapping[str, Any], ability_id: str) -> str:
    """One true thing about where a power can be found: the name of a way the hero knows of, else its region and kind."""
    ways = ways_to(simulation, ability_id)
    known = next((way for way in ways if _known(simulation, way)), None)
    if known is not None:
        return _named(simulation, known)
    if not ways:
        return ""
    region = _region(simulation, ways[0].place)
    where = f"somebody in {region}" if region else "somebody"
    return f"{where} teaches this" if ways[0].kind == TEACHER else f"{where} has a writing of this for sale"


def topics(simulation: Mapping[str, Any], speaker_id: str) -> list[tuple[str, str]]:
    """The powers a line may ask somebody about: what they teach, and those the hero has still to find, their own path's
    and the nearest in level first."""
    from app.apps.rpg.rules.player.progression import growth_of

    world = _world(simulation)
    path = _s(growth_of(_d(_sections.player_state_of(simulation))).get("path_id"))
    theirs = taught(_d(_people(world).get(speaker_id)))
    rows = [row for ability_id, row in to_find(world).items() if not found(simulation, ability_id)]
    rows.sort(key=lambda row: (row["ability_id"] not in theirs, row["path_id"] != path, row["level"], row["ability_id"]))
    if not rows:
        return []
    return [(ANY, "what they could teach the hero, or who could teach them anything, with no power named")] + [
        (TOPIC + row["ability_id"], f"learning {row['name']}: who teaches it, or where there is a writing of it")
        for row in rows[:TOPICS_MOST]]


def _any_of(simulation: Mapping[str, Any], speaker_id: str) -> list[str]:
    """The powers a general question is about: what the speaker teaches, else what is taught by somebody here."""
    unfound = [ability_id for ability_id in to_find(_world(simulation)) if not found(simulation, ability_id)]
    theirs = taught(_d(_people(_world(simulation)).get(speaker_id)))
    own = [ability_id for ability_id in unfound if ability_id in theirs]
    return (own or [ability_id for ability_id in unfound if teacher_here(simulation, ability_id)[0]])[:TOPICS_MOST]


def told_by(simulation: Mapping[str, Any], speaker_id: str, asked: Iterable[str]) -> tuple[list[dict[str, Any]], list[StateChange]]:
    """What somebody asked about a power knows of finding it, and who the hero has now heard of. Someone who knows the
    teacher or the seller names them; someone who lives in the same region has heard there is one; the rest don't know."""
    from app.apps.rpg.rules import acquaintance
    from app.apps.rpg.rules.economy.trade import coins
    from app.apps.rpg.rules.hero_knowledge import known_entries, world_entries

    world, known = _world(simulation), known_entries(simulation)
    said: list[dict[str, Any]] = []
    changes: list[StateChange] = []
    topics_asked = list(asked)
    general: list[str] = []
    if ANY in topics_asked:
        general = [TOPIC + ability_id for ability_id in _any_of(simulation, speaker_id)]
        topics_asked = list(dict.fromkeys([*(topic for topic in topics_asked if topic != ANY), *general]))
        if not topics_asked:
            return [{"you_know": "of nobody here who teaches anything: say so"}], []
    for topic in topics_asked:
        ability_id = topic.removeprefix(TOPIC)
        row = to_find(world).get(ability_id) if topic.startswith(TOPIC) else None
        if row is None:
            continue
        ways = ways_to(simulation, ability_id)
        own = taught(_d(_people(world).get(speaker_id))).get(ability_id)
        if own is not None:
            said.append({"power": row["name"], "you_teach_it_for": coins(lesson_price(simulation, row["tier"], own), simulation),
                         "hours": minutes(row["tier"], own) // 60})
            continue
        met = next((way for way in ways if way.who == speaker_id or way.who.startswith("stall:")
                    or acquaintance.knows(simulation, speaker_id, way.who) == acquaintance.NAME), None)
        if met is not None:
            said.append({"power": row["name"], "you_know": _named(simulation, met)})
            if met.who in world_entries(simulation) and met.who not in known and met.who != speaker_id:
                changes.append(EntryMet(entry_id=met.who, kind="heard_of", source=speaker_id))
            continue
        if topic in general and (here := teacher_here(simulation, ability_id)[0]):
            # Asked who could teach the hero anything, with the teacher in the room: the hero's mother "knew nothing of
            # who teaches that", three steps from the one who does.
            said.append({"power": row["name"], "you_know": f"{_name(simulation, here)}, who is here, teaches it: ask them"})
            continue
        home = _region(simulation, _s(_d(_people(world).get(speaker_id)).get("location_id")))
        near = next((way for way in ways if _region(simulation, way.place) == home), None)
        said.append({"power": row["name"], "you_have_only_heard": "that somebody teaches it, not who or where" if near.kind == TEACHER
                     else "that there is a writing of it for sale, not who has it or where"} if near is not None
                    else {"power": row["name"], "you_know": "nothing of who teaches it or where there is a writing: say so"})
    return said, changes


__all__ = ["ANY", "TOPIC", "TO_FIND", "Way", "carried", "choices", "for_sale", "found", "hint", "learn", "lessons_here", "minutes", "must_be_found", "needs",
           "offered_writing", "written_of",
           "placed", "price", "read", "rows_of", "sellers_of", "taught", "teacher_here", "to_find", "told_by", "topics", "ways_to", "writing_of"]

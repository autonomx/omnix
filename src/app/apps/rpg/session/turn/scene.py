"""The scene a typed line is read in (evolution roadmap EV-9): what the intent call is told is here.

The model reads every typed line against the scene: the people present and the people the world knows (by their other
names and callings too), the creatures of its bestiary, what the hero carries (and by its kind), the places (and
their aliases), the offers where the hero stands, their skills, quests and abilities. A person present also carries
what a line may ask them about (``rules/dialogue/plan.speaker_topics``) and the open quest steps a line to them may
answer (``rules/quest/progress.open_steps``, EV-3). What the scene knows of names is data for the model: no code here
reads the player's words.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules import spots, whose_place
from app.apps.rpg.rules.ability_use import by_itself, known
from app.apps.rpg.rules.belief.acts import choices as rite_choices
from app.apps.rpg.rules.brokers.dealings import choices as broker_choices
from app.apps.rpg.rules.combat.distance import in_the_fight
from app.apps.rpg.rules.crime import places as crime_places
from app.apps.rpg.rules.crime.dealings import readable as law_choices
from app.apps.rpg.rules.crime.hush import hush_id, hush_name, open_hushes
from app.apps.rpg.rules.dialogue.asks import ask_name, unresolved_asks_of
from app.apps.rpg.rules.family.funerals import choices as funeral_choices
from app.apps.rpg.rules.finds import inscriptions_here, quests_waiting
from app.apps.rpg.rules.intent.reading import NO_SLOTS, IntentCandidate, SceneEntity, SceneView
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.contracts import called as _called
from app.apps.rpg.rules.dialogue.plan import speaker_topics
from app.apps.rpg.rules.intrigue.moves import to_read as stealth_choices
from app.apps.rpg.rules.places.dealings import choices as building_choices
from app.apps.rpg.rules.places.orders import choices as order_choices
from app.apps.rpg.rules.politics.acts import choices as political_choices
from app.apps.rpg.rules.powers import wards
from app.apps.rpg.rules.powers.contract import working_of
from app.apps.rpg.rules.quest import matters
from app.apps.rpg.rules.quest.progress import asked_here, open_steps
from app.apps.rpg.rules.undertakings.moves import choices as undertaking_choices
from app.apps.rpg.rules.unfound import open_places
from app.apps.rpg.rules.word.tales import choices as word_choices, tale_choices
from app.apps.rpg.session.turn.animals import choices as animal_choices
from app.apps.rpg.session.turn.crafts import things
from app.apps.rpg.session.turn.plots import plots_here

def _dealt_with(runtime_state: Mapping[str, Any], entities: list[SceneEntity]) -> str:
    """The person here the hero's last line was said to, when what it did was no talk ("Nell, the job's done", told
    to a broker; "Oren, I'll take the frame", bought): the one it names, when it names one; of several, the one it opens
    with ("Brother Static, my friend Rhee is burning up")."""
    last = _d(_d(runtime_state).get("last_interaction"))
    said = _s(last.get("player_input")).casefold()
    if not said or _s(last.get("speaker_id")):
        return ""
    people = [entity for entity in entities if entity.kind == "person" and entity.here]

    def found(where: str) -> set[str]:
        return {entity.entity_id for entity in people
                if any(re.search(where.format(re.escape(name.casefold())), said) for name in entity.names if name)}

    named = found(r"(?<!\w){}(?!\w)")
    if len(named) > 1:
        named = found(r"^\W*{}\s*[,:;!?]")
    return next(iter(named)) if len(named) == 1 else ""


def _names(*values: Any) -> tuple[str, ...]:
    names: list[str] = []
    for value in values:
        text = _s(value).strip()
        if text and text.casefold() not in {name.casefold() for name in names}:
            names.append(text)
    return tuple(names)




# What a thing carried is also called by its kind (the intent gate: "examine my knife" named no Iron Dagger): the last
# word of its name, and that kind's other names. A word of a world's own (a "coilwire monoblade") keeps its own.
_KIND_NAMES = {
    "dagger": ("knife", "blade", "weapon"), "knife": ("dagger", "blade", "weapon"), "sword": ("blade", "weapon"),
    "monoblade": ("blade", "weapon"), "axe": ("weapon",), "bow": ("weapon",), "staff": ("weapon",),
    "pistol": ("gun", "weapon"), "rifle": ("gun", "weapon"), "cloak": ("coat",), "coat": ("cloak",),
    "jacket": ("coat",), "bread": ("food",), "rations": ("food",), "bars": ("food",),
}


def _kind_names(name: str) -> tuple[str, ...]:
    words = name.casefold().split()
    if len(words) < 2:
        return ()
    kind = words[-1]
    return (kind, *_KIND_NAMES.get(kind, ()))


# What an offer is also called by its service (the intent gate: "the price of supper", "buy a room" named no offer
# whose label is "A hot meal" or "A night's lodging").
_SERVICE_NAMES = {
    "lodging": ("a room", "a bed", "lodging", "a room for the night"),
    "meal": ("a meal", "supper", "dinner", "breakfast", "lunch"),
    "drink": ("a drink", "something to drink"),
    "paid_information": ("news", "a rumor", "a rumour", "rumors", "rumours", "information"),
    "repair": ("repairs", "repair work"),
}
# What a place is also called by its kind ("the club" for a nightclub: the intent gate).
_PLACE_KIND_NAMES = {
    "nightclub": ("club",), "club": ("nightclub",), "tavern": ("inn", "pub", "bar"), "inn": ("tavern",),
    "pub": ("tavern", "bar"), "port": ("docks", "harbor", "harbour"), "docks": ("port", "harbor", "harbour"),
    "harbor": ("port", "docks"), "clinic": ("hospital",), "hospital": ("clinic",), "chapel": ("church",),
    "temple": ("shrine",), "market": ("bazaar",), "interchange": ("station",), "station": ("interchange",),
}
# Words that name a kind of place, for a description that opens with "The ...".
_PLACE_NOUNS = frozenset(set(_PLACE_KIND_NAMES) | {
    "square", "hall", "gate", "bridge", "fort", "fortress", "keep", "camp", "village", "town", "city", "ruin",
    "ruins", "cave", "cavern", "mine", "quarry", "mill", "farm", "plaza", "shrine", "library", "archive", "guild",
    "forge", "foundry", "tower", "palace", "castle", "manor", "crossroads", "outpost", "garrison", "barracks",
    "warehouse", "workshop", "laboratory", "substation", "arena", "theatre", "theater", "cathedral", "monastery",
    "grove", "pass", "harbour", "dock", "wharf", "pier", "bazaar"})
_PLACE_KIND_ENDS = re.compile(r"\b(?:built|that|which|where|with|between|beneath|under|above|over|near|by|on|in|at|"
                              r"for|from|of|is|are|was|has|have)\b|[,;:.]")
# What stands somewhere is a thing in the place, not the place ("A long table sits in black water"), unless a place's
# noun does ("A fortified port lies at the river's mouth").
_STANDS = re.compile(r"\b(?:sits?|stands?|lies|lie|waits?|hangs?|leans?|rests?)\b")
# A role that leads (the intent gate: "the union leader" for the Red Knives' elected strike coordinator).
_LEADS = frozenset({"leader", "coordinator", "chief", "head", "boss", "director", "commander", "captain",
                    "president", "organizer", "organiser", "chair"})
_GROUP_NOUNS = frozenset({"union", "guild", "collective", "authority", "order", "company", "corporation",
                          "syndicate", "gang", "crew", "cult", "council", "league", "network"})


def _place_kind_names(description: str) -> tuple[str, ...]:
    """A place called by what its description says it is, when it opens by saying so: "A nightclub and neutral
    exchange built around ..." is the nightclub, the club and the exchange. "The mountain winds howl" or "Valecourt,
    in the Heartland" say no kind (the eleventh review: "the mountain" took a look at the mountains for the pass)."""
    opening = re.match(r"\s*(a|an|the)\s+(.*)", description.casefold(), flags=re.DOTALL)
    if opening is None:
        return ()
    definite = opening.group(1) == "the"
    head = _PLACE_KIND_ENDS.split(opening.group(2), maxsplit=1)[0].strip()
    stands = _STANDS.search(head)
    if stands is not None:
        head = head[:stands.start()].strip()
    words: list[str] = []
    for part in head.split(" and "):
        part_words = part.split()
        # A verb in -s after the noun ends it ("a fortified port moves cargo", "a helix tower combines homes").
        cut = next((index for index, word in enumerate(part_words) if 0 < index < len(part_words) - 1
                    and word.endswith("s") and not word.endswith("ss") and len(word) > 3), len(part_words))
        kept = part_words[:cut]
        # "The main interchange between ..." names its kind when it is a place's ("The mountain winds howl" does not:
        # the twelfth review).
        if kept and len(kept) <= 4 and (not (definite or stands) or kept[-1] in _PLACE_NOUNS):
            words.append(kept[-1])
    kinds = [kind for word in words for kind in (word, *_PLACE_KIND_NAMES.get(word, ())) if kind.isalpha()]
    return tuple(f"the {kind}" for kind in dict.fromkeys(kinds))


def _leader_names(role: str, groups: Mapping[str, Any]) -> tuple[str, ...]:
    """Someone whose role leads a group the world names, called its leader ("the union leader", "the Red Knives
    leader")."""
    lowered = role.casefold()
    if not set(re.findall(r"[a-z]+", lowered)) & _LEADS:
        return ()
    names: list[str] = []
    for group in groups.values():
        words = [word for word in _s(_d(group).get("name")).split() if word.casefold() != "the"]
        if not words:
            continue
        noun = words[-1].casefold() if words[-1].casefold() in _GROUP_NOUNS else ""
        proper = " ".join(words[:-1] if noun else words)
        # By the group's own name, whole words ("Red Knives" in "elected Red Knives strike coordinator", with its case);
        # a one-word name only with its noun, in any case ("dockworkers union organizer"; "the town watch" is not the
        # Town Council's); a group named only by its noun ("The Order") names no one's leadership (the eleventh review).
        whole = f"{proper} {words[-1]}".casefold() if noun and len(words) == 2 else ""
        if proper and re.search(rf"(?<!\w){re.escape(whole or proper)}(?!\w)", lowered if whole else role):
            names.append(f"the {proper} leader")
            if noun:
                names.append(f"the {noun} leader")
    return tuple(names)


# What a calling is also called (the intent gate: "ask the trader" named no merchant).
_CALLING_NAMES = {
    "merchant": ("trader", "vendor", "shopkeeper", "seller"), "trader": ("merchant", "vendor"),
    "vendor": ("merchant", "trader", "seller"), "shopkeeper": ("merchant", "shop keeper"),
    "innkeeper": ("barkeep", "bartender", "landlord"), "barkeep": ("bartender", "innkeeper"),
    "bartender": ("barkeep",), "doctor": ("medic", "healer"), "medic": ("doctor", "healer"),
    "healer": ("doctor",), "courier": ("runner", "messenger"), "guard": ("watchman", "guardsman"),
    "captain": ("commander",), "porter": ("carrier",), "smith": ("blacksmith",), "blacksmith": ("smith",),
}


_TITLE_CALLINGS = {"dr": "doctor", "doctor": "doctor", "inspector": "inspector", "captain": "captain",
                   "sergeant": "sergeant", "professor": "professor", "father": "priest", "brother": "brother",
                   "sister": "sister", "mother": "mother", "lord": "lord", "lady": "lady"}


def _title_names(name: str) -> tuple[str, ...]:
    """A title in someone's name names their calling ("Dr. Selene Kade" is the doctor; the intent gate)."""
    first = name.split()[0].casefold().rstrip(".") if name.split() else ""
    calling = _TITLE_CALLINGS.get(first)
    return (f"the {calling}",) if calling and len(name.split()) > 1 else ()


# Where somebody works is no name of theirs: an "ore-sorter at the refinery yard" was "the yard", and whoever looked
# for the cart in the yard was told that the sorter isn't here. Nor is a doing: "selling tallow candles".
_WHERE_THEY_WORK = re.compile(r"(?:^| )(?:of|who|for|at|in|on|from|to|with|by|near|under|behind|beside)(?: |$)")
_A_DOING = re.compile(r"^(?!(?:acting|sitting|travelling|traveling|wandering|working|visiting|ruling) \w"
                      r"|(?:king|sibling|hireling|foundling|underling)\b)\w+ing\b")


def _role_names(role: str) -> tuple[str, ...]:
    """What someone may be called by what they do: "village guard captain" gives the captain, my captain and the
    guard captain; "guide and first companion" the guide and the companion (the description after "is" aside)."""
    names: list[str] = []
    for part in re.split(r",| and ", role.split(" is ")[0]):
        words = _WHERE_THEY_WORK.split(part)[0].split()
        if not words or _A_DOING.match(" ".join(words)):
            continue
        names += [f"the {words[-1]}", f"my {words[-1]}"]
        names += [f"the {other}" for other in _CALLING_NAMES.get(words[-1], ())]  # "the trader" for a merchant
        if len(words) >= 2:
            names.append(f"the {' '.join(words[-2:])}")
    return tuple(names)


def _label(entity_id: str) -> str:
    return entity_id.rsplit(":", 1)[-1].replace("_", " ").replace("-", " ")


def _fought(state: Mapping[str, Any]) -> set[str] | None:
    """The kinds of creature still standing against the hero in an open fight; ``None`` with no fight on."""
    combat = _d(_sections.combat_state_of(state))
    if combat.get("active") is not True:
        return None
    return {_s(_d(row).get("definition_id")) for row in _d(combat.get("participants")).values()
            if _s(_d(row).get("side")) == "enemy" and int(_d(row).get("hp") or 0) > 0}


def fighters(state: Mapping[str, Any]) -> frozenset[str]:
    """Everyone still standing in an open fight, by the id they have in it; nobody with no fight on."""
    combat = _d(_sections.combat_state_of(state))
    return frozenset(_s(actor) for actor, row in _d(combat.get("participants")).items()
                     if combat.get("active") is True and in_the_fight(_d(row)))


def scene_view(simulation_state: Mapping[str, Any], runtime_state: Mapping[str, Any] | None = None,
               abilities: tuple[tuple[str, ...], ...] = (), lots: Sequence[tuple[int, str]] | None = None) -> SceneView:
    """The scene the player stands in, as the intent call is told it (with whom they are talking to, and the hero's
    abilities, as ``(ability_id, name)`` and, for a working, its kind: ``hero_abilities``; ``lots``: the town's free
    ones, ``plots_here``). A turn asks ``scene_of``."""
    state = _d(simulation_state)
    world = _d(_sections.world_model_of(state))
    location_id = _s(_d(_sections.player_state_of(state)).get("location_id") or state.get("location_id"))
    present = set(_l(_d(_sections.present_npc_state_of(state)).get("present_npc_ids")))
    entities: list[SceneEntity] = []
    seen: set[str] = set()

    def add(entity_id: str, kind: str, names: tuple[str, ...], here: bool, **more: Any) -> None:
        if entity_id and names and entity_id not in seen:
            seen.add(entity_id)
            entities.append(SceneEntity(entity_id, kind, names, here=here, **more))  # type: ignore[arg-type]

    people = {**{str(key): _d(value) for key, value in _d(_sections.npc_index_of(state)).items()},
              **{str(key): _d(value) for key, value in _d(world.get("npcs")).items()}}
    for npc_id, npc in people.items():
        name = _s(npc.get("name"))
        role = _s(npc.get("role"))
        add(npc_id, "person", _names(name, _called(name), *(_s(alias) for alias in _l(npc.get("aliases"))),
                                     *_title_names(name),
                                     *_leader_names(role, _d(world.get("groups"))),
                                     f"the {role}" if role and len(role.split()) <= 3 else "",
                                     *_role_names(role.casefold())), npc_id in present,
            **({"topics": tuple(speaker_topics(state, npc_id)), "steps": tuple(open_steps(state, npc_id))}
               if npc_id in present else {}))

    for npc_id in sorted(present):  # what people here ask of the hero, open or met (real-people.md, 2): to pay
        for row in unresolved_asks_of(state, npc_id):
            add(_s(row.get("ask_id")), "ask", ask_name(state, row), True)
        for row in open_hushes(state, npc_id):  # a witness's price for keeping quiet (crime-and-law.md, 7)
            add(hush_id(_s(row.get("act_id")), npc_id), "ask", hush_name(state, row), True)

    for law_id, name in law_choices(state):  # what the hero can do with the law now (crime-and-law.md, 9, 10)
        add(law_id, "law", (name,), True)

    for request_id, name in broker_choices(state):  # what the hero can ask of a broker (guilds-and-fixers.md, 8)
        add(request_id, "broker", (name,), True)

    for act_id, name in political_choices(state):  # the hero's work on a polity (politics.md, 18)
        add(act_id, "politics", (name,), True)

    for act_id, name in building_choices(state):  # the hero's hand in a building (building-and-places.md, 6.6)
        add(act_id, "build", (name,), True)

    for act_id, name in order_choices(state, lots):  # what can be built for them, and where (section 8)
        add(act_id, "build", (name,), True)

    for act_id, name in animal_choices(state):  # a beast to win, or the hero's own animal (living-nature.md, 5)
        add(act_id, "animal", (name,), True)

    for act_id, name in [*word_choices(state), *tale_choices(state)]:  # the hero's hand in word (news, 9)
        add(act_id, "word", (name,), True)

    for act_id, name in rite_choices(state):  # the hero's acts of faith (belief-and-culture.md, 6)
        add(act_id, "rite", (name,), True)

    for act_id, name in stealth_choices(state):  # a guise to put on or take off (stealth-and-intrigue.md, 4)
        add(act_id, "stealth", (name,), True)

    for move_id, name in undertaking_choices(state):  # a hand in what someone is up to (undertakings.md, 9)
        add(move_id, "undertaking", (name,), True)

    for funeral_id, name in funeral_choices(state):  # a death's funeral held here today (belief-and-culture.md, 11)
        add(funeral_id, "rite", (name, name.removeprefix("attend ")), True)

    if location_id and crime_places.has_strongbox(world, location_id):  # a private place's or shop's (section 6)
        owner = _s(_d(_d(world.get("npcs")).get(whose_place.owner_of(world, location_id))).get("name"))
        add(crime_places.strongbox_id(location_id), "strongbox",
            ("strongbox", *((f"{owner}'s strongbox",) if owner else ())), True)
    elif location_id and crime_places.has_strongbox_at(state, location_id):  # a market chest (undertakings.md, 6)
        add(crime_places.strongbox_id(location_id), "strongbox", ("market chest", "chest", "strongbox"), True)

    for ward in wards.in_reach(state):  # what a power may be worked against here (powers.md, 10)
        add(ward.ward_id, "ward", (ward.name, wards.called(state, ward)), True)
    fought = _fought(state)
    for creature_id, creature in _d(_d(state.get("campaign_mechanics")).get("creatures")).items():
        if fought is not None and str(creature_id) not in fought:
            continue  # in a fight "it" is what the hero fights, not any creature of the region
        # What it is weak to, as names a line may use (EV-2): the reading names the weakness; no words are matched.
        weak = tuple((_s(_d(row).get("trigger_tag")), ", ".join(_s(alias) for alias in _l(_d(row).get("aliases"))))
                     for row in _l(_d(creature).get("vulnerabilities")) if _s(_d(row).get("trigger_tag")))
        add(str(creature_id), "creature", _names(_d(creature).get("name"), _label(str(creature_id))), True,
            **({"weaknesses": weak} if weak else {}))
    inventory = _d(_sections.inventory_state_of(_d(_sections.player_state_of(state))))
    for item in _l(inventory.get("items")):
        item = _d(item)
        item_id = _s(item.get("item_id") or item.get("id"))
        # By its kind only as the hero's own ("my knife"): never another's ("drop your weapon!": the review).
        add(item_id, "item", _names(item.get("name"), _label(item_id),
                                    *(f"my {kind}" for kind in _kind_names(_s(item.get("name"))))), True)

    # The parts of the place a search is aimed at (deep-quests.md, 2), and what is written on it, to be read.
    for spot in (*spots.spots_here(state), *inscriptions_here(state)):
        add(_s(spot.get("id")), "spot", _names(spot.get("name")), True)
    for matter_id, name in matters.choices(state):  # what the hero can do about what they found out (section 4)
        add(matter_id, "matter", (name,), True)
    for _, item in spots.within_reach(state):  # lying where the hero stands, to pick up
        item_id = _s(item.get("item_id") or item.get("id"))
        add(item_id, "item", _names(item.get("name"), _label(item_id)), True)

    for definition_id, name in things(state):  # what the hero can make, or be taught here (professions.md, 10)
        add(definition_id, "item", _names(name, *_kind_names(name)), False, trade=True)
    for item in _l(world.get("items")):
        item = _d(item)
        add(_s(item.get("id")), "item", _names(item.get("name"), *_kind_names(_s(item.get("name")))), False)
    for group_id, group in _d(world.get("groups")).items():  # the world's factions, unions, networks
        name = _s(_d(group).get("name"))
        add(str(group_id), "group", _names(name, *_kind_names(name)), False)
    here_location = _d(_d(world.get("locations")).get(location_id))
    exits = set(_d(here_location.get("exits")).values())
    for place_id, place in open_places(world).items():
        add(place_id, "place", _names(place.get("name"), *_l(place.get("aliases")),
                                           *_place_kind_names(_s(place.get("description")))), place_id in exits,
            part=bool(_s(place.get("site_id"))) and _s(place.get("site_id")) != place_id)
    settlement = _s(_d(here_location.get("land")).get("settlement"))
    for provider_id, offers in _d(world.get("offers")).items():
        provider = _d(_d(world.get("providers")).get(provider_id))
        if provider.get("always_present") is True:  # a settlement's provisions stall: there anywhere in it, else not
            if not settlement or _s(provider.get("settlement")) != settlement:
                continue
            here = True
        else:
            here = _s(provider.get("location_id")) == location_id
        for offer in _l(offers):
            offer = _d(offer)
            # By its service only where it is sold ("any news of Malrec?" in the village is no question about the
            # news Elyra sells at the ruins: the eleventh review).
            service = _SERVICE_NAMES.get(_s(offer.get("service_kind")), ()) if here else ()
            add(_s(offer.get("offer_id")), "offer", _names(offer.get("label"), *service), here)
    for skill_id, skill in _d(_d(_sections.player_state_of(state)).get("skills")).items():
        add(f"skill:{skill_id}", "skill", _names(_d(skill).get("name"), str(skill_id).replace("_", " ")), True)
    asked_now = asked_here(state)
    for quest in _l(_d(_sections.quest_state_of(state)).get("quests")):
        quest = _d(quest)
        if quest.get("status") == "held":  # a story quest not yet offered: no one has named it to the hero
            continue
        # One offered also says what it asks: "I'll find out why the speakers sing" takes on "Choir in the Static".
        asked = quest.get("objective") or quest.get("summary") if quest.get("status") == "available" else ""
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        now, checks = asked_now.get(quest_id, ("", ()))
        add(quest_id, "quest", _names(quest.get("title"), asked), True, now=now, checks=checks)
    waiting = quests_waiting(state)  # an old story opens these: their names would tell it
    for quest_id, quest in _d(world.get("quests")).items():  # the world's, not offered yet: named, to be refused
        if quest_id not in waiting:
            add(_s(quest_id), "quest", _names(_d(quest).get("title")), False)
    focus = _dealt_with(_d(runtime_state), entities) or _s(_d(_d(runtime_state).get("dialogue_focus")).get("target_id"))
    for ability_id, name, *kind in abilities:
        add(ability_id, "ability", (name,), False, **({"working": kind[0]} if kind and kind[0] else {}))
    return SceneView(tuple(entities), focus_id=focus if focus in present else "", place_id=location_id)


def scene_of(session: Mapping[str, Any]) -> SceneView:
    """A turn's own scene, with the hero's abilities and the lots a building can be put on."""
    return scene_view(_d(_sections.simulation_state_of(session)), _d(_sections.runtime_state_of(session)),
                      hero_abilities(session), plots_here(session))


def hero_abilities(document: Mapping[str, Any]) -> tuple[tuple[str, ...], ...]:
    """The abilities the hero has to use, as ``scene_view`` takes them: id, name, and the kind of working each is, if
    one. One that works by itself is no act, and isn't listed (perks-and-styles.md, 8)."""
    return tuple((_s(row.get("ability_id")), _s(row.get("name")), working_of(row)[0]) for row in known(document)
                 if not by_itself(row))


def reading_record(reading: IntentCandidate) -> dict[str, Any]:
    """The reading as the turn records it (TurnOutcome.intent and diagnostics)."""
    return {
        "source": "turn_intent_v2",
        "family": reading.family,
        "target_id": reading.target_id,
        "target_kind": reading.target_kind,
        "second_target_id": reading.second_target_id,
        "confidence": reading.confidence,
        "reason": reading.reason,
        **({"slots": reading.slots.model_dump(mode="json", exclude_defaults=True)} if reading.slots != NO_SLOTS else {}),
        **({"asks": True} if reading.asks else {}),
        "clauses": list(reading.clauses),
    }


__all__ = ["fighters", "hero_abilities", "reading_record", "scene_of", "scene_view"]

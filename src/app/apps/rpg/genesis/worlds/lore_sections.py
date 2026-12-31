"""A world written as lore plays from its lore (RQ-2.0; roadmap §4.4).

A world compiled from lore topics (Vesper-9) keeps its people, places, regions and threats as the canon's entities,
not as the sections a launch reads (``characters``, ``regions``, ``bestiary``), and its topology lists its places by
id alone, with no roads between them. Launch reads the authored section where the world has one, and otherwise
these: each section taken from the entities of its kinds, each place from its entity, and, where the world names no
roads, roads derived from its regions (every place reaches the others of its region, and the regions are joined in
the order the world lists them, through their first places). A world whose roads leave a place unreached has that
place joined to them (``joined_routes``). Pure: it reads the canon and returns rows.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from app.apps.rpg.rules.contracts import without_secrets
from app.apps.rpg.rules.interactions.gear import KINDS as GEAR_KINDS
from app.apps.rpg.foundation.safe_values import clean_text
from .published_finds import without_hidden
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping

_KINDS = {
    "characters": frozenset({"npc", "actor", "person", "character"}),
    "regions": frozenset({"region"}),
    "bestiary": frozenset({"creature", "monster", "beast", "threat"}),
    "items": frozenset({"item", "equipment", "gear", "weapon", "armor", "armour", "consumable", "augmentation"}),
    "quests": frozenset({"quest"}),
    "groups": frozenset({"group", "faction", "network", "organization", "organisation", "guild", "order", "cult",
                         "union", "company", "corporation", "gang"}),
}
_PLACE_KINDS = frozenset({"location", "place", "settlement", "site"})
DERIVED_TRAVEL_TIME = "30 minutes"
ROOM_TRAVEL_TIME = "5 minutes"
DERIVED_JOURNEY_TIME = "3 hours"  # a road the launch adds between two regions


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    return [clean_text(item) for item in value or () if clean_text(item)]


def _hidden(entity: Mapping[str, Any]) -> list[str]:
    return _texts(entity.get("secrets") or entity.get("hidden_truth"))



def public_text(entity: Mapping[str, Any]) -> str:
    """What anyone may know of a lore entity: its description without the sentences that tell its hidden truth (the
    review: Vesper-9's lore keeps each one's truth inside the description, and a close look printed it), else its
    short summary."""
    return without_secrets(clean_text(entity.get("description")), _hidden(entity)) or clean_text(entity.get("short_summary"))


def lore_entities(canon: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The canon's lore entities, each with an id, in the canon's order."""
    entities = canon.get("entities")
    rows = entities.values() if isinstance(entities, Mapping) else entities or ()
    return [dict(row) for row in rows if isinstance(row, Mapping) and clean_text(row.get("id"))]


def _of_kind(kind: str, kinds: frozenset[str]) -> bool:
    kind = kind.casefold()
    return kind in kinds or any(kind.endswith(f"_{suffix}") for suffix in kinds)


_ROLE_ENDS = frozenset({"can", "is", "are", "was", "were", "will", "who", "that", "which", "has", "have", "keeps",
                        "must", "would", "could", "may", "might"})


def _role(entity: Mapping[str, Any]) -> str:
    """What someone does, in a few words: their role as written, else the start of their summary, up to where its
    verb begins ("A memory courier transports unnetworked copies" is a memory courier; the intent gate: a six-word cut
    called the fixer "fixer arranges documents", and so "the documents")."""
    written = clean_text(entity.get("role") or entity.get("occupation"))
    if written:
        return written
    summary = clean_text(entity.get("short_summary") or entity.get("description"))
    head = summary.split(".")[0].split(",")[0].split(";")[0]
    for article in ("A ", "An ", "The "):
        head = head.removeprefix(article)
    words = head.split()
    kept: list[str] = []
    for index, word in enumerate(words[:12]):
        bare = word.casefold().strip("'\"")
        # A verb: a word of the list, or a lowercase word in -s after a lowercase one ("courier transports").
        if index and (bare in _ROLE_ENDS or (word.islower() and len(word) > 3 and word.endswith("s")
                                             and not word.endswith("ss") and kept and kept[-1][:1].islower())):
            break
        kept.append(word)
    return " ".join(kept[:8])


def _group_of(entity: Mapping[str, Any]) -> str:
    """The group someone answers for: as the editor writes it, else the first of World Forge's ``group_ids``."""
    return clean_text(entity.get("group_id")) or next(iter(_texts(entity.get("group_ids"))), "")


def _character(entity: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": clean_text(entity.get("id")), "name": clean_text(entity.get("name")), "role": _role(entity),
        "biography": public_text(entity),
        "location_id": clean_text(entity.get("location_id")), "speech_style": clean_text(entity.get("speech_style")),
        "goals": _texts(entity.get("goals") or entity.get("goal")),
        "secrets": _hidden(entity),
        "personality": _texts(entity.get("personality")),
        # What else they are called and the group they answer for, as the editor writes them (EV-6).
        **({"aliases": _texts(entity.get("aliases"))} if _texts(entity.get("aliases")) else {}),
        **({"group_id": _group_of(entity)} if _group_of(entity) else {}),
        # Whether they may be asked to join, and their own story (party.md, 1 and 7), as the editor writes them.
        **({"recruitable": clean_text(entity.get("recruitable"))} if clean_text(entity.get("recruitable")) else {}),
        **({"personal_story": clean_text(entity.get("personal_story"))} if clean_text(entity.get("personal_story")) else {}),
        # Someone who keeps to a wild place and lives nowhere (encounters.md): nobody's settlement.
        **({"roams": entity["roams"]} if "roams" in entity else {}),
        # Who they are, as the author wrote it (real-people.md, 1): checked at publication, carried to the launch.
        **({"profile": dict(entity["profile"])} if isinstance(entity.get("profile"), Mapping) else {}),
        # The law that wants them (crime-and-law.md, 14), as the editor writes it: checked at publication.
        **({"wanted_by": dict(entity["wanted_by"])} if isinstance(entity.get("wanted_by"), Mapping) else {}),
        # Who holds them, where and for how much (stealth-and-intrigue.md, 15), as the editor writes it.
        **({"captive": dict(entity["captive"])} if isinstance(entity.get("captive"), Mapping) else {}),
        # Whether they heal (disease-and-medicine.md, 6): what isn't yes or no is refused at publication.
        **({"heals": entity["heals"]} if entity.get("heals") is not None else {}),
        # Their kin, birth and age (family.md, 14), as the editor writes them: checked at publication.
        **({"kin": [dict(row) for row in entity["kin"] if isinstance(row, Mapping)]}
           if isinstance(entity.get("kin"), list) else {}),
        **{key: entity[key] for key in ("age_band", "stage", "pronouns") if clean_text(entity.get(key))},
        # Whom they know and how they feel about them (social-life.md, 3), and what they can do (npc-lives.md, 5), as
        # the editor writes them: checked the same.
        # And the debts between them (life-stories.md, 5).
        **{key: [dict(row) for row in entity[key] if isinstance(row, Mapping)] for key in ("ties", "trades", "owes")
           if isinstance(entity.get(key), list)},
        # The creed they hold and how closely (belief-and-culture.md, 4).
        **{key: held for key in ("creed", "devotion") if (held := clean_text(entity.get(key)))},
        **({"born": dict(entity["born"])} if isinstance(entity.get("born"), Mapping) else {}),
        # The powers they have or teach, how they stand to harm (powers.md, 4, 7 and 9), as the editor writes them, and
        # how they like to stand in a fight (fight-tactics.md, 6).
        **{key: entity[key] for key in ("power_user", "harm", "teaches_powers", "teaches_patterns", "moves")
           if entity.get(key)},
    }


def _region(entity: Mapping[str, Any]) -> dict[str, Any]:
    low, high = entity.get("danger_low"), entity.get("danger_high")
    return {"id": clean_text(entity.get("id")), "name": clean_text(entity.get("name")),
            # Never its hidden truth: a lore world keeps it inside the description (public_text).
            "summary": clean_text(entity.get("short_summary")) or public_text(entity),
            # Its danger band, where World Forge wrote one (enemies.md, 7); region_play checks it.
            **({"danger": {"low": low, "high": high}} if isinstance(low, int) and isinstance(high, int) else {}),
            # The land round its places where no one lives (enemies.md, 1), for the outskirts an opening derives.
            **({"wilds_terrain": wilds} if (wilds := clean_text(entity.get("wilds_terrain"))) else {}),
            # The place it is ruled or traded from: the roads and the map set out from it.
            **({"capital": capital} if (capital := clean_text(entity.get("capital"))) else {})}


# What World Forge's threats choose from the game's closed lists (enemies.md, 14), as a creature row names them;
# ``published_bestiary.lore_choices`` checks each against its list. None has the name of a play field: publishing play
# takes those off every creature's lore, and the word would go with them (fight-tactics.md, 13).
_CREATURE_CHOICES = (("creature_kind", "creature_kind"), ("archetype", "creature_archetype"),
                     ("company", "creature_company"), ("fights_by", "creature_behaviour"),
                     ("fights_from", "fights_from"), ("build", "build"), ("pace_word", "pace_word"), ("terrain", "terrain"), ("site_kind", "site_kind"), ("how_common", "how_common"),
                     ("master_of", "master_of"), ("lair_place_id", "lair"), ("carries", "carries"),
                     ("away_season", "away_season"), ("away_terrain", "away_terrain"))


def _creature(entity: Mapping[str, Any]) -> dict[str, Any]:
    regions = [clean_text(region) for region in entity.get("region_ids") or () if clean_text(region)]
    return {"id": clean_text(entity.get("id")), "name": clean_text(entity.get("name")),
            "threat": clean_text(entity.get("threat_level") or entity.get("threat")) or "medium",
            "traits": _texts(entity.get("traits") or entity.get("capabilities")),
            "weakness": ", ".join(_texts(entity.get("weaknesses") or entity.get("weakness"))).replace("_", " "),
            # What anyone who meets it sees, for the narrator: its card's line, never its hidden truth.
            **({"summary": seen} if (seen := clean_text(entity.get("short_summary")))
               and clean_text(entity.get("visibility")) != "hidden_from_player" else {}),
            **({"region_ids": regions} if regions and isinstance(entity.get("region_ids"), list) else {}),
            **{key: clean_text(entity.get(field)) for field, key in _CREATURE_CHOICES if clean_text(entity.get(field))}}


def _points(entity: Mapping[str, Any]) -> int:
    written = entity.get("points")
    if isinstance(written, int) and not isinstance(written, bool):
        return written
    chosen = clean_text(entity.get("action_points"))
    return int(chosen) if chosen.isdigit() else 0


def _item(entity: Mapping[str, Any]) -> dict[str, Any]:
    return {"id": clean_text(entity.get("id")), "name": clean_text(entity.get("name")),
            "type": clean_text(entity.get("item_type") or entity.get("category") or entity.get("kind")),
            "rarity": clean_text(entity.get("rarity")),
            "effect": clean_text(entity.get("effect") or entity.get("short_summary") or entity.get("description")),
            # What it plays as, where World Forge chose one from the game's kinds (gear-and-items.md, section 2).
            **({"kind": clean_text(entity.get("item_kind"))} if clean_text(entity.get("item_kind")) in GEAR_KINDS else {}),
            # Its price in points (action-points.md, 3): the author's own, else the one World Forge chose for it.
            **({"points": points} if (points := _points(entity)) else {}),
            # What a weapon shoots, where it isn't what its kind shoots (ammunition.md, 2).
            **({"ammunition": shots} if (shots := clean_text(entity.get("ammunition"))) and shots != "usual" else {}),
            # How many it is loaded with, what reloading costs, and how often a turn holds it (ammunition.md, 3 and 8).
            # And the uses a device holds in a day (powers.md, 3).
            **{key: entity[key] for key in ("holds", "reload", "a_turn", "device_uses", "disguise_kit")
               if isinstance(entity.get(key), int) and not isinstance(entity.get(key), bool)},
            # What hides who somebody is (stealth-and-intrigue.md, 4): a hood, or the dress of a group or a trade.
            **({"covers": True} if entity.get("covers") is True else {}),
            **({"passes_for": passes} if (passes := clean_text(entity.get("passes_for"))) else {}),
            # What food is made of, for an animal (living-nature.md, 5.3).
            **({"food_of": food_of} if (food_of := clean_text(entity.get("food_of"))) else {}),
            # The powers a writing holds (powers.md, 9).
            **({"teaches_powers": entity["teaches_powers"]} if entity.get("teaches_powers") else {}),
            # The makings a writing holds (professions.md, 4.2).
            **({"teaches_patterns": entity["teaches_patterns"]} if entity.get("teaches_patterns") else {}),
            # Which text it has, and the key of a thing something is found in (finds-and-old-stories.md, 3.1).
            **{key: clean_text(entity.get(key)) for key in ("reads", "clue") if clean_text(entity.get(key))},
            # How it is worn and fights, where the lore says (EV-6): World Forge sells gear the world names.
            **({"equipment": _mapping(entity.get("equipment"))} if _mapping(entity.get("equipment")) else {})}


def _group(entity: Mapping[str, Any]) -> dict[str, Any]:
    # a group that is a polity keeps its block (politics.md, section 23)
    return {"id": clean_text(entity.get("id")), "name": clean_text(entity.get("name")),
            "summary": clean_text(entity.get("short_summary") or entity.get("description")),
            # who leads it: the ruler of a polity whose block names none (rules/politics/polities.py)
            **({"leader": leader} if (leader := clean_text(entity.get("leader"))) else {}),
            **({"polity": dict(entity["polity"])} if isinstance(entity.get("polity"), Mapping) else {})}


def listed_texts(value: Any) -> list[str]:
    """Texts written as a list, one text, or named texts ({"standing": "A seat at the table"}), in order; a list or a
    mapping inside one of them ({"branches": ["Strike", "Keep quiet"]}) gives its own texts in its place."""
    if isinstance(value, Mapping):
        value = list(value.values())
    if not isinstance(value, (list, tuple)):
        return _texts(value)
    return [text for item in value for text in (listed_texts(item) if isinstance(item, (Mapping, list, tuple))
                                                else _texts([item]))]


def _objective(entity: Mapping[str, Any]) -> str:
    """What a quest asks, in a sentence: its objective, else the first of its objectives (World Forge writes a
    primary and its secondaries)."""
    objectives = entity.get("objectives")
    if isinstance(objectives, Mapping) and clean_text(objectives.get("primary")):
        return clean_text(objectives.get("primary"))
    return clean_text(entity.get("objective")) or next(iter(listed_texts(objectives)), "")


def _quest(entity: Mapping[str, Any]) -> dict[str, Any]:
    places = entity.get("locations") or entity.get("location_ids") or ()
    giver = clean_text(entity.get("giver_id") or entity.get("quest_giver"))
    tier = clean_text(entity.get("tier"))
    objective, rewards = _objective(entity), listed_texts(entity.get("rewards"))
    return {"id": clean_text(entity.get("id")), "name": clean_text(entity.get("name") or entity.get("title")),
            "summary": clean_text(entity.get("short_summary") or entity.get("description")),
            # What it asks and what it gives, as the lore says (World Forge writes both).
            **({"objective": objective} if objective else {}), **({"rewards": rewards} if rewards else {}),
            # Where it goes and who gives it, where the lore says: World Forge drafts its steps from them (EV-6).
            **({"locations": [clean_text(place) for place in places if clean_text(place)]} if isinstance(places, list) else {}),
            **({"giver_id": giver} if giver else {}),
            # Its kind, as the lore names it: an intro quest at an opening's place leads that opening's log.
            **({"tier": tier} if tier else {}),
            # A question with layers under it, as its author wrote them (deep-quests.md): never read as public lore.
            **({"layers": entity["layers"], **({"open": True} if entity.get("open") is True else {}),
                **({"may_use": may_use} if (may_use := listed_texts(entity.get("may_use"))) else {})}
               if isinstance(entity.get("layers"), list) and entity["layers"] else {})}


_SHAPES = {"characters": _character, "regions": _region, "bestiary": _creature, "items": _item, "quests": _quest,
           "groups": _group}


def lore_rows(canon: Mapping[str, Any], section: str) -> list[dict[str, Any]]:
    """The world's ``section`` (``characters``, ``regions``, ``bestiary``, ``items`` or ``quests``): as authored,
    else from its lore."""
    authored = [dict(row) for row in canon.get(section) or () if isinstance(row, Mapping)]
    if authored:
        return authored
    entities = [entity for entity in lore_entities(canon) if _of_kind(clean_text(entity.get("kind")), _KINDS[section])]
    rows = [_SHAPES[section](entity) for entity in entities]
    return forge_kin(rows, entities) if section == "characters" else rows


def forge_kin(rows: list[dict[str, Any]], entities: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The Forge's people's kin (family.md, section 14): a person's ``partner_id``, ``parent_ids`` and
    ``sibling_ids`` made ties by code, each with an id, among the world's people only, the later of two partners for
    one person dropped (never the person), as population's checks drop it. A person whose ``kin`` the editor wrote
    keeps theirs."""
    people = {row["id"] for row in rows if row.get("id")}
    partnered: set[str] = set()
    made: dict[str, list[dict[str, Any]]] = {}
    seen: set[str] = set()

    def tie(person: str, view: str, other: str, **fields: Any) -> None:
        if other not in people or other == person:
            return
        first, second = sorted((person, other)) if view in ("partner", "sibling") else (other, person)
        tie_id = f"kin:forge:{view if view != 'child' else 'parent'}:{first}:{second}"
        if tie_id in seen:
            return
        seen.add(tie_id)
        made.setdefault(person, []).append({"id": tie_id, "tie": view, "with": other, **fields})

    by_id = {clean_text(entity.get("id")): entity for entity in entities}
    for person in sorted(people):
        entity = by_id.get(person) or {}
        if isinstance(entity.get("kin"), list):
            partnered |= {person} if any(isinstance(row, Mapping) and row.get("tie") == "partner"
                                         for row in entity["kin"]) else set()
            continue
        partner = clean_text(entity.get("partner_id"))
        if partner in people and partner != person and not ({person, partner} & partnered):
            partnered |= {person, partner}
            tie(person, "partner", partner, state="wed")
        for parent in _texts(entity.get("parent_ids"))[:2]:
            tie(person, "parent", parent)
        for sibling in _texts(entity.get("sibling_ids")):
            tie(person, "sibling", sibling)
    out = []
    for row in rows:
        entity = by_id.get(row.get("id", "")) or {}
        band = clean_text(entity.get("age_band"))
        out.append({**row, **({"kin": made[row["id"]]} if row.get("id") in made and "kin" not in row else {}),
                    **({"age_band": band} if band in ("child", "youth", "elder") and "age_band" not in row else {})})
    return out


# What a place entity's author may say of how it plays, carried to its row as written.
_PLACE_CHOICES = ("habitat_terrain", "site_kind", "aliases", "environment", "strongbox", "downstream", "owner_id", "access")


def lore_location_rows(canon: Mapping[str, Any], topology: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's places as rows: the topology's (a bare id filled in from its entity), else its place entities."""
    places = {clean_text(entity.get("id")): entity for entity in lore_entities(canon)
              if _of_kind(clean_text(entity.get("kind")), _PLACE_KINDS)}
    listed = list(_mapping(topology).get("locations") or ()) or list(places)
    finds = _place_finds(canon)
    rows: list[dict[str, Any]] = []
    for row in listed:
        row = dict(row) if isinstance(row, Mapping) else {"id": clean_text(row)}
        entity = places.get(clean_text(row.get("id")), {})
        filled: dict[str, Any] = {key: value for key, value in {
            "name": clean_text(entity.get("name")), "region_id": clean_text(entity.get("region_id")),
            "description": public_text(entity),
        }.items() if value and not clean_text(row.get(key))}
        if isinstance(entity.get("spots"), list) and not row.get("spots"):  # what can be searched there (deep-quests.md)
            filled["spots"] = entity["spots"]
        # What is written on it, and whose it was before the first day (finds-and-old-stories.md, 3.1 and 5).
        filled |= {key: entity[key] for key in ("inscriptions", "left_by") if entity.get(key) and not row.get(key)}
        # That it has to be found, how hard that is, and where its own roads come out (section 4.4).
        filled |= {key: entity[key] for key in ("hidden", "difficulty", "roads") if entity.get(key) and key not in row}
        if entity.get("wards") and "wards" not in row:  # its wards, written with its lore (powers.md, 10)
            filled["wards"] = entity["wards"]
        if _texts(entity.get("callers")) and "callers" not in row:  # the trades that come and go (stealth, 4)
            filled["callers"] = _texts(entity["callers"])
        # What the place's author chose for it (enemies.md, 1 and 4; undertakings.md, 6): the launch checks each.
        chosen = {key: entity[key] for key in _PLACE_CHOICES if entity.get(key) and not row.get(key)}
        if isinstance(entity.get("floods"), bool) and "floods" not in row:  # no is an answer too (living-nature.md, 4.1)
            chosen["floods"] = entity["floods"]
        if clean_text(row.get("id")):
            rows.append(_with_finds({**row, **filled, **chosen}, finds.get(clean_text(row["id"]), ())))
    return rows


def _place_finds(canon: Mapping[str, Any]) -> dict[str, list[Mapping[str, Any]]]:
    """The section ``place_finds`` by the place: what a story written after the lore put there (section 10)."""
    found: dict[str, list[Mapping[str, Any]]] = {}
    for row in canon.get("place_finds") or ():
        if isinstance(row, Mapping):
            found.setdefault(clean_text(row.get("id")), []).append(row)
    return found


def _with_finds(row: dict[str, Any], finds: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """A place with what else can be searched and read in it, after what its own entry says."""
    for more in finds:
        row |= {key: [*(row.get(key) or ()), *more[key]] for key in ("spots", "inscriptions") if more.get(key)}
    return row


def _parent_of_room(place: str, places: Iterable[str]) -> str:
    """The place whose inside this is (``{place}:interior``, an opening's own), or ``""``."""
    parent = place.removesuffix(":interior")
    return parent if parent != place and parent in places else ""


def lore_routes(locations: Iterable[Mapping[str, Any]], regions: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Roads for a world that names none: within a region every place reaches the others, and the regions are joined
    in the order the world lists them, each through its capital, else its first place that is no site: a road between
    regions runs from a street, never through a sealed floor or a ruin (the playtest: every way across Vesper-9 led
    through the Sealed Floors). A place's inside is left for ``joined_routes``: it has no region. No road is
    made to a hidden place: it has its own, which finding it joins (finds-and-old-stories.md, 4.4)."""
    rows = {clean_text(row.get("id")): row for row in without_hidden(locations)}
    rows = {place: row for place, row in rows.items() if not _parent_of_room(place, rows)}
    regions = list(regions)
    capitals = {clean_text(row.get("id")): clean_text(row.get("capital")) for row in regions}
    by_region: dict[str, list[str]] = {}
    for place, row in rows.items():
        by_region.setdefault(clean_text(row.get("region_id")), []).append(place)

    def hub(region: str) -> str:
        places = by_region[region]
        if capitals.get(region) in places:
            return capitals[region]
        return next((place for place in places if not clean_text(rows[place].get("site_kind"))), places[0])

    routes: list[dict[str, Any]] = []
    for region, places in by_region.items():
        for index, origin in enumerate(places):
            for target in places[index + 1:]:
                routes.append({"id": f"route:lore:{origin}:{target}", "from": origin, "to": target,
                               "travel_time": DERIVED_TRAVEL_TIME})
    order = [clean_text(row.get("id")) for row in regions if clean_text(row.get("id")) in by_region]
    order += [region for region in by_region if region not in order]
    hubs = [hub(region) for region in order]
    for origin, target in zip(hubs, hubs[1:]):
        routes.append({"id": f"route:lore:{origin}:{target}", "from": origin, "to": target,
                       "travel_time": DERIVED_TRAVEL_TIME})
    return routes


def joined_routes(routes: Iterable[Mapping[str, Any]], locations: Iterable[Mapping[str, Any]],
                  regions: Iterable[Mapping[str, Any]], *, start: str = "") -> list[dict[str, Any]]:
    """The world's roads, and one more to each place they leave unreached from ``start`` (by default its first place):
    from a reached place of its own region, else of the nearest region in the order the world lists them, that
    region's capital when reached (a road leaves a town, not the wilds by it), else its first reached place (the
    playtest: Aurelia's four roads never reached Valecourt or the Hollow Meridian, where two of its quests, the finale
    one, are done). A place's inside is a door from the place itself (the playtest: the Undertone's led only to the
    Dead Mile, across the city). A hidden place and its inside get none: finding it joins its own."""
    routes = [dict(route) for route in routes]
    rows = [row for row in without_hidden(locations) if clean_text(row.get("id"))]
    region_of = {clean_text(row.get("id")): clean_text(row.get("region_id")) for row in rows}
    regions = list(regions)
    capitals = {clean_text(row.get("id")): clean_text(row.get("capital")) for row in regions}
    order = [clean_text(row.get("id")) for row in regions]
    order += [region for region in dict.fromkeys(region_of.values()) if region not in order]
    neighbours: dict[str, set[str]] = {place: set() for place in region_of}
    for route in routes:
        origin, target = clean_text(route.get("from")), clean_text(route.get("to"))
        if origin in neighbours and target in neighbours:
            neighbours[origin].add(target)
            neighbours[target].add(origin)

    for room in region_of:
        parent = _parent_of_room(room, region_of)
        if parent and not neighbours[room]:
            routes.append({"id": f"route:joined:{parent}:{room}", "from": parent, "to": room,
                           "travel_time": ROOM_TRAVEL_TIME})
            neighbours[parent].add(room)
            neighbours[room].add(parent)

    def reach(first: str) -> list[str]:
        seen, queue = [first], [first]
        while queue:
            for place in sorted(neighbours[queue.pop(0)]):
                if place not in seen:
                    seen.append(place)
                    queue.append(place)
        return seen

    first = start if start in region_of else next(iter(region_of), "")
    reached = reach(first) if first else []
    for place in region_of:
        if place in reached:
            continue
        own = [known for known in reached if region_of[known] == region_of[place]]
        if own:
            region, time = region_of[place], DERIVED_TRAVEL_TIME
        else:
            index = order.index(region_of[place])
            region = region_of[min(reached, key=lambda known: (abs(order.index(region_of[known]) - index),
                                                                reached.index(known)))]
            time = DERIVED_JOURNEY_TIME
        candidates = [known for known in reached if region_of[known] == region]
        origin = capital if (capital := capitals.get(region)) in candidates and capital is not None else candidates[0]
        routes.append({"id": f"route:joined:{origin}:{place}", "from": origin, "to": place, "travel_time": time})
        neighbours[origin].add(place)
        neighbours[place].add(origin)
        reached += [found for found in reach(place) if found not in reached]
    return [dict(route) for route in routes]


def polity_rows(canon: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The world's groups that are polities (politics.md, section 23): its canon factions with a ``polity`` block, then
    its lore's groups with one, by id, a faction first."""
    rows = [dict(row) for row in canon.get("factions") or () if isinstance(row, Mapping)]
    held = {clean_text(row.get("id")) for row in rows}
    rows += [row for row in lore_rows(canon, "groups") if clean_text(row.get("id")) not in held]
    return [row for row in rows if isinstance(row.get("polity"), Mapping) and clean_text(row.get("id"))]


__all__ = ["DERIVED_JOURNEY_TIME", "DERIVED_TRAVEL_TIME", "joined_routes", "listed_texts", "lore_entities",
           "lore_location_rows", "lore_routes", "lore_rows", "polity_rows"]

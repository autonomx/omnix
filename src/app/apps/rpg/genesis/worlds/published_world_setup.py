"""What a published world gives the turn engine: its places, people, routes, starting kit and opening quests.

A campaign launched from a published world bootstraps its player sheet through the new-game builder, whose own
world is a small built-in starter town. These functions read the world's immutable revision and the chosen
opening instead, so the engine plays in the world that was published:

- ``creator_setup`` is the creator setup the turn engine reads every turn (its locations, factions, NPC seeds and
  starting place); without one, the engine fills in its built-in defaults.
- ``session_world_model`` is the per-session world the location registry and travel graph consult: each place's
  name, region, exits, the people found there and the services they offer.
- ``opening_kit``, ``opening_quests`` and ``location_label`` turn the opening's starting resources, story seeds and
  place into the player sheet's inventory, purse, quest log and display names.
"""
from __future__ import annotations

import copy
import re
from typing import Any, Iterable, Mapping

from .lore_readings import told_knowledge, told_routines
from .lore_sections import lore_rows
from .world_play_sections import authorship, parse_play_sections
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.foundation.state import kinship as K, pronouns
from app.apps.rpg.rules.combat.habits import HABITS
from app.apps.rpg.rules.crime.places import AUTHORED_ACCESS
from app.apps.rpg.rules.ecology import SITE_KINDS, TERRAINS
from app.apps.rpg.rules.powers.contract import SOURCES
from app.apps.rpg.rules.quest.promises import told
from app.apps.rpg.rules.unfound import UNFOUND
from .published_bestiary import (
    _THREAT_STATS as _THREAT_STATS, bestiary_mechanics, creature_habitats as creature_habitats,
    derived_behaviour as derived_behaviour, lore_choices, threat_stats as threat_stats,
)
from .published_finds import (
    cleaned, hidden_marks, inscriptions, readable, with_marks, world_finds, world_secrets,
)
from .published_items import published_items, published_words, taught, taught_patterns
from .published_places import (
    _authored_providers, _label_from_id, _locations, _mapping, _npc_homes, _regions, _road_weather as _road_weather,
    _role_services, _rows, _rows_or_texts, _service_offers, _stands_to_harm, location_label,
    published_locations, published_routes, RECRUITABLE, region_play, WORLD_MODEL_SCHEMA,
)
from .quest_objectives import quests_as_played


def session_world_model(revision: Any, scenario: Any, *, present_at_start: Iterable[str] = ()) -> dict[str, Any]:
    """The per-session world the location registry and travel graph read for a published campaign."""

    canon = _mapping(getattr(revision, "canon", None))
    locations = cleaned(_locations(revision), world_secrets(canon, getattr(revision, "topology", None)))
    start = clean_text(getattr(scenario, "starting_location_id", ""))
    characters = lore_rows(canon, "characters")
    start_region = next((clean_text(row.get("region_id")) for row in locations if clean_text(row.get("id")) == start), "")
    capital_id = clean_text(_regions(canon).get(start_region, {}).get("capital"))
    homes = _npc_homes(characters, locations, start_location_id=start, present_at_start=present_at_start,
                       capital_id=capital_id)
    by_id = {clean_text(row.get("id")): row for row in locations}
    npcs: dict[str, dict[str, Any]] = {}
    for character in characters:
        npc_id = clean_text(character.get("id"))
        if not npc_id:
            continue
        npcs[npc_id] = {
            "id": npc_id,
            "name": clean_text(character.get("name")) or _label_from_id(npc_id),
            "role": clean_text(character.get("role")),
            "description": clean_text(character.get("biography") or character.get("description")),
            "location_id": homes.get(npc_id, ""),
            # Who they are, as dialogue plays them (RQ-2.2): their voice and what they want, and what they keep to
            # themselves, which stays on the server (edge/api/payloads/player_view.py).
            **{key: value for key, value in {
                "species": clean_text(character.get("species")),
                "pronouns": pronouns.of(character),  # as the author states them; none, and none is guessed
                "personality": [clean_text(trait) for trait in _rows_or_texts(character.get("personality"))],
                "speech_style": clean_text(character.get("speech_style")),
                "goals": [clean_text(goal) for goal in _rows_or_texts(character.get("goals"))],
                "relationships": dict(_mapping(character.get("relationships"))),
                "secrets": [clean_text(secret) for secret in _rows_or_texts(character.get("secrets"))],
                # What else they are called ("the barkeep"), as the author wrote it: commands may name them so.
                "aliases": [clean_text(alias) for alias in _rows_or_texts(character.get("aliases")) if clean_text(alias)],
                "group_id": clean_text(character.get("group_id")),  # the group they answer for (EV-6)
                # never, or only through a story (party.md, 1); and the world's quest that is their own (party.md, 7)
                "recruitable": clean_text(character.get("recruitable")) if clean_text(character.get("recruitable"))
                in RECRUITABLE else "",
                "personal_story": clean_text(character.get("personal_story")),
                # keeps to a wild place and lives nowhere: the place stays wild (encounters.md; routines.is_wild)
                "roams": character.get("roams") is True,
                # the law that wants them, and its reward (crime-and-law.md, 14)
                "wanted_by": dict(_mapping(character.get("wanted_by"))),
                "captive": dict(_mapping(character.get("captive"))),  # who holds them (stealth-and-intrigue.md, 15)
                # the creed and devotion its author gave them (belief-and-culture.md, section 4, step 1.2): "none" is
                # a choice too; a minor's is never read (they follow their guardian's)
                "creed": clean_text(character.get("creed")),
                "devotion": clean_text(character.get("devotion")),
                # the source of the world's powers they have one of, and what powers do to them (powers.md, 4 and 7)
                "power_user": clean_text(character.get("power_user")) if clean_text(character.get("power_user"))
                in SOURCES else "",
                "harm": _stands_to_harm(character.get("harm")),
                # how they like to stand and move in a fight on the map (fight-tactics.md, 6)
                "moves": clean_text(character.get("moves")) if clean_text(character.get("moves")) in HABITS else "",
                **_kin_fields(character, {clean_text(row.get("id")) for row in characters}),
                # whom they know and their own warmth to them (social-life.md, 3), and the trades they came with
                # (npc-lives.md, 5), and whom they owe (life-stories.md, 5): publication refuses a breach
                **{key: [dict(row) for row in _rows_or_texts(character.get(key)) if isinstance(row, Mapping)]
                   for key in ("ties", "trades", "owes")},
                # the powers they teach, each with its author's own price and hours or none (powers.md, section 9)
                "teaches_powers": taught(character.get("teaches_powers"), "power"),
                # and the makings they teach (professions.md, section 4)
                "teaches_patterns": taught_patterns(character.get("teaches_patterns")),
            }.items() if value},
            # whether they heal, or don't, whatever their work is called (disease-and-medicine.md, 6)
            **({"heals": character["heals"]} if isinstance(character.get("heals"), bool) else {}),
        }
    # Who they are, as the author wrote it (real-people.md, 1), kept only as publication checks it: a profile that
    # cannot stand is left out, and the person is written one in play.
    from app.apps.rpg.rules.dialogue.profiles import checked_profile

    world_ids = {"npcs": npcs, "groups": {clean_text(_mapping(row).get("id")): {} for row in lore_rows(canon, "groups")},
                 "locations": by_id, "items": lore_rows(canon, "items")}
    kept_secrets = [secret for row in npcs.values() for secret in _mapping(row).get("secrets") or [] if secret]
    for character in characters:
        npc_id = clean_text(character.get("id"))
        if npc_id in npcs and isinstance(character.get("profile"), dict):
            profile, reason = checked_profile(character["profile"], world_ids, kept_secrets)
            if not reason:
                npcs[npc_id]["profile"] = profile
    routes = published_routes(revision, canon, locations, start=start)
    sections, _findings = parse_play_sections(canon)
    providers: dict[str, dict[str, Any]] = {}
    if sections.providers:
        # The world wrote its economy: play it as written, not as inferred from people's roles.
        providers, offers = _authored_providers(canon, sections.providers, npcs)
    else:
        for npc in npcs.values():
            kinds = _role_services(npc["role"])
            if kinds and npc["location_id"]:
                name = npc["name"]
                providers[npc["id"]] = {
                    "provider_id": npc["id"],
                    "provider_name": name,
                    "aliases": sorted({name.casefold(), name.split()[0].casefold(), npc["role"].casefold()}),
                    "location_id": npc["location_id"],
                    "service_kinds": kinds,
                }
        offers = {provider_id: _service_offers(canon, provider) for provider_id, provider in providers.items()}
    world_locations: dict[str, dict[str, Any]] = {}
    for location_id, row in by_id.items():
        name = clean_text(row.get("name"))
        present = [
            {"id": npc["id"], "name": npc["name"], "role": npc["role"]}
            for npc in npcs.values()
            if npc["location_id"] == location_id
        ]
        services: list[str] = []
        for provider in providers.values():
            if provider["location_id"] == location_id:
                services.extend(kind for kind in provider["service_kinds"] if kind not in services)
        exits: dict[str, str] = {}
        for route in routes:
            other = route["to"] if route["from"] == location_id else route["from"] if route["to"] == location_id else ""
            if other:
                other_name = clean_text(by_id[other].get("name")) or _label_from_id(other)
                exits[other_name.casefold()] = other
        world_locations[location_id] = {
            "location_id": location_id,
            "name": name,
            "short_name": name.casefold(),
            "aliases": sorted({name.casefold(), _label_from_id(location_id).casefold(),
                               *(clean_text(alias).casefold() for alias in row.get("aliases") or () if clean_text(alias))}),
            "description": row["description"],
            "region_id": row["region_id"],
            "region_name": row["region_name"],
            "map_id": clean_text(row.get("map_id")),
            "deferred": bool(row.get("deferred")),
            "present_npcs": present,
            "services": services,
            "exits": exits,
            # How the world says the place is met: its climate, its weather at an opening, indoors or out.
            **({"environment": dict(_mapping(row.get("environment")))} if _mapping(row.get("environment")) else {}),
            # The land and site its author says it is, where the atlas reads it wrong (enemies.md, 1 and 4).
            **{key: clean_text(row.get(key)) for key, allowed in (("habitat_terrain", TERRAINS), ("site_kind", SITE_KINDS))
               if clean_text(row.get(key)) in allowed},
            # Whether its water comes up over it, and where that water runs next (living-nature.md, 4.1 and 4.2).
            **({"floods": row["floods"]} if isinstance(row.get("floods"), bool) else {}),
            **({"downstream": next_down} if (next_down := clean_text(row.get("downstream"))) in by_id else {}),
            # Who looks after a market chest here, when the world names one of its people (undertakings.md, 6).
            **({"strongbox": {"keeper": keeper}} if (keeper := clean_text(_mapping(row.get("strongbox")).get("keeper")))
               in npcs else {}),
            # The parts of the place anybody there can see, which can be searched (deep-quests.md, 2).
            **({"spots": spots} if (spots := place_spots(row)) else {}),
            # That it has to be found, and by which roads (finds-and-old-stories.md, 4.4).
            **hidden_marks(row),
            # What is written on it, and who left it before the first day (finds-and-old-stories.md, 3.1 and 5).
            **({"inscriptions": written} if (written := inscriptions(row)) else {}),
            **({"left_by": left} if (left := clean_text(row.get("left_by"))) else {}),
            # Whose it is now, and whether anybody may walk in, where the world says so (finds-and-old-stories.md, 6):
            # else who sleeps or works there says it (rules/crime/places.py).
            **({"owner_id": owner} if (owner := clean_text(row.get("owner_id"))) in npcs else {}),
            **({"access": access} if (access := clean_text(row.get("access"))) in AUTHORED_ACCESS else {}),
            # The wards on it (powers.md, 10): what each bars, sees or holds stays on the server until it gives way.
            **({"wards": wards} if (wards := [dict(ward) for ward in _rows(row.get("wards"))]) else {}),
            # The trades that come and go here, whose dress opens its door (stealth-and-intrigue.md, 4).
            **({"callers": callers} if (callers := [clean_text(trade) for trade in row.get("callers") or ()
                                                    if clean_text(trade)]) else {}),
        }
    # What has to be found waits apart from the world's places until it is (rules/unfound.py).
    unfound = {place_id: world_locations.pop(place_id) for place_id, row in list(world_locations.items())
               if row.get("hidden") is True}
    return {
        "schema_version": WORLD_MODEL_SCHEMA,
        "source": "published_world",
        "providers": providers,
        "items": published_items(canon),
        **({"gear_words": published_words(canon)} if _mapping(canon.get("gear_words")) else {}),
        # The world's groups (its factions, unions, networks), by what the world says of them, for a question about
        # one ("what is the union?": the intent gate found none named in a world written as lore).
        # A group's leader (a person's id) is the story threads' to guard and to judge: naming them before the force
        # is revealed, and their fate at National stakes (main-story.md, 2 and 2b).
        "groups": {clean_text(row.get("id")): {"name": clean_text(row.get("name")),
                                          "summary": clean_text(row.get("summary") or row.get("agenda")
                                                           or row.get("description")),
                                          **({"leader": clean_text(row.get("leader"))}
                                             if clean_text(row.get("leader")) else {})}
                   for row in [*_rows(canon.get("factions")), *lore_rows(canon, "groups")]
                   if clean_text(row.get("id")) and clean_text(row.get("name"))},
        "offers": offers,
        "world_id": clean_text(getattr(revision, "world_id", "")),
        "world_revision": int(getattr(revision, "revision", 0) or 0),
        "start_location_id": start,
        "locations": world_locations,
        **({UNFOUND: unfound} if unfound else {}),
        "routes": routes,
        "npcs": npcs,
        # Which parts of how the world plays its author wrote, and which launch inferred (RQ-2.0).
        "authorship": authorship(sections),
        "routines": told_routines((routine.model_dump(mode="json") for routine in sections.routines),
                                  {npc_id: clean_text(npc.get("name")) for npc_id, npc in npcs.items()}, canon,
                                  _mapping(getattr(revision, "provenance", None))),
        "knowledge": told_knowledge((entry.model_dump(mode="json") for entry in sections.knowledge), canon,
                                    _mapping(getattr(revision, "provenance", None))),
        "pressures": [pressure.model_dump(mode="json") for pressure in sections.pressures],
        # What the world's facts change, and who answers for its groups (EV-1, rules/consequences.py).
        **({"fact_effects": [effect.model_dump(mode="json", exclude_none=True) for effect in sections.fact_effects]}
           if sections.fact_effects else {}),
        # What the hero's deeds outside a quest leave (delayed-consequences.md, 5; rules/deeds.py).
        **({"deed_facts": [row.model_dump(mode="json", exclude_none=True) for row in sections.deed_facts]}
           if sections.deed_facts else {}),
        **({"group_members": [row.model_dump(mode="json") for row in sections.group_members]}
           if sections.group_members else {}),
        # Its level budgets (EV-2, rules/budgets.py); a world that writes none plays from the derived table.
        **({"budgets": [row.model_dump(mode="json") for row in sections.budgets]} if sections.budgets else {}),
        # The world's own rides and lines (travel-modes.md, sections 3 and 4): resolved into the campaign at launch.
        **({"travel_authored": dict(sections.travel)} if sections.travel else {}),
        # Its words for word (news-and-reputation.md, 12): fame levels, traits, the crier, its means of word.
        **({"word_words": sections.word.model_dump(mode="json", exclude_none=True, exclude_defaults=True)}
           if sections.word and sections.word.written() else {}),
        # Its own scale for the hero's conduct (conduct-and-character.md, 5), shown to the player alone.
        **({"conduct_label": sections.conduct.model_dump(mode="json")} if sections.conduct else {}),
        # Who keeps the peace where (real-people.md, 4): whom a threatened person may call.
        **({"watch": [{key: value for key, value in row.model_dump(mode="json", exclude_none=True).items()
                       if value or key not in _SAID_ONLY} for row in sections.watch]} if sections.watch else {}),
        # Its brokers of paid work (guilds-and-fixers.md, 15); a world that writes none gets its genre's at launch.
        **({"brokers": [row.model_dump(mode="json") for row in sections.brokers]} if sections.brokers else {}),
        # The games its people play (leisure.md, 2.1); a world that lists none has dice.
        **({"games": [row.kept() for row in sections.games]} if sections.games else {}),
        # Its recipes, special materials, what its places give and its words for trades (professions.md, 11).
        **({"professions": sections.professions.kept()} if sections.professions.written() else {}),
        # Its written words and its old stories (finds-and-old-stories.md, 3 and 4), for rules/finds.py alone.
        **world_finds(sections, lore_rows(canon, "items"), by_id.values()),
        # What the world calls its money (world-economy.md, 3); a world that names none counts in gold, silver, copper.
        **({"currency": sections.currency.model_dump(mode="json")} if sections.currency else {}),
        # Its laws over trade (world-economy.md, 12); a world that writes none taxes its towns' markets.
        **({"economy_laws": [row.model_dump(mode="json", exclude_defaults=True) for row in sections.laws]}
           if sections.laws else {}),
        # Its seasonal goods and its fairs (world-economy.md, 11); a world that writes none takes the defaults.
        **({"economy_seasonal": list(sections.seasonal)} if sections.seasonal is not None else {}),
        **({"economy_fairs": [row.model_dump(mode="json") for row in sections.fairs]}
           if sections.fairs is not None else {}),
        # What each settlement is to its trade: its class and the wares it makes (world-economy.md, 6 and 25).
        **({"economy_settlements": [row.model_dump(mode="json", exclude_none=True) for row in sections.settlements]}
           if sections.settlements else {}),
        # The game master's palette (EV-0, EV-10): what its areas hold and favour, as its author wrote it.
        **({"gm_guide": dict(_mapping(canon.get("gm_guide")))} if _mapping(canon.get("gm_guide")) else {}),
        # How its regions play (enemies.md, 7 and 10): an author's danger band and master, by region.
        **({"region_play": region_play(canon)} if region_play(canon) else {}),
        # Every quest the world has, as the log would keep it: one not in the log yet can be offered in play.
        # A world written as lore (World Forge's) keeps its quests as entities: they are its quests all the same.
        "quests": {clean_text(quest.get("id")): world_quest_row(quest, start)
                   for quest in quests_as_played(canon, _mapping(getattr(revision, "topology", None)))
                   if clean_text(quest.get("id"))},
    }


# A watch's row keeps these only when the world says them.
_SAID_ONLY = frozenset({"forbids", "licence", "court_id", "judge_id", "judge_office", "court_name"})

# Who will travel with the player when asked, from the world's own words: a "guide and first companion" at
# once, a "reluctant protector" once trusted.
_COMPANION_WORDS = (("companion", 0), ("guide", 0), ("protector", 20), ("ally", 20), ("mercenary", 20))


def companion_candidates(world_model: Mapping[str, Any]) -> dict[str, int]:
    """Characters who can join the party, with the trust each needs first."""
    candidates: dict[str, int] = {}
    for npc_id, npc in _mapping(world_model.get("npcs")).items():
        role = f"{clean_text(_mapping(npc).get('role'))}".casefold()
        trust = min((needed for word, needed in _COMPANION_WORDS if word in role), default=None)
        if trust is not None:
            candidates[str(npc_id)] = trust
    return candidates


def creator_setup(revision: Any, scenario: Any, world_model: Mapping[str, Any], world: Mapping[str, Any]) -> dict[str, Any]:
    """The creator setup the turn engine reads each turn, so it never fills in its built-in starter town."""

    canon = _mapping(getattr(revision, "canon", None))
    locations = _mapping(world_model.get("locations"))
    npcs = _mapping(world_model.get("npcs"))
    start = clean_text(world_model.get("start_location_id"))
    return {
        "title": clean_text(getattr(revision, "title", "")) or clean_text(world.get("title")),
        "genre": clean_text(world.get("genre")) or "fantasy",
        "setting": clean_text(canon.get("summary")) or clean_text(world.get("description")),
        "premise": clean_text(_mapping(canon.get("isekai_premise")).get("summary")) or clean_text(world.get("description")),
        "themes": [clean_text(theme) for theme in canon.get("themes") or () if clean_text(theme)],
        "locations": [
            {
                "location_id": location_id,
                "name": location["name"],
                "description": location["description"],
                "tags": ["published_world"] + (["deferred"] if location.get("deferred") else []),
                "metadata": {"region_id": location["region_id"], "region_name": location["region_name"],
                             "connected_location_ids": sorted(set(location["exits"].values()))},
            }
            for location_id, location in locations.items()
        ],
        "factions": [
            {
                "faction_id": clean_text(row.get("id")),
                "name": clean_text(row.get("name")),
                "description": clean_text(row.get("agenda") or row.get("description")),
                "goals": [clean_text(row.get("agenda"))] if clean_text(row.get("agenda")) else [],
                "relationships": {},
                "metadata": {},
            }
            for row in _rows(canon.get("factions"))
            if clean_text(row.get("id"))
        ],
        "npc_seeds": [
            {
                "npc_id": npc["id"],
                "name": npc["name"],
                "role": npc["role"],
                "description": npc["description"],
                "goals": [],
                "faction_id": None,
                "location_id": npc["location_id"] or None,
                "must_survive": False,
                "metadata": {"source": "published_world"},
            }
            for npc in npcs.values()
        ],
        "starting_location_id": start,
        "starting_npc_ids": [
            clean_text(npc_id) for npc_id in getattr(scenario, "initial_npc_ids", ()) or ()
            if _mapping(npcs.get(clean_text(npc_id))).get("location_id") == start
        ],
    }


def _canon_item(canon: Mapping[str, Any], item_id: str) -> dict[str, Any]:
    return next((row for row in lore_rows(canon, "items") if clean_text(row.get("id")) == item_id), {})


def _pack_row(canon: Mapping[str, Any], item_id: str, quantity: int = 1, *, name: str = "") -> dict[str, Any]:
    """One of the world's items as the hero's pack holds it."""
    canon_item = _canon_item(canon, item_id)
    return {
        "id": item_id,
        "name": name or clean_text(canon_item.get("name")) or _label_from_id(item_id),
        "quantity": quantity,
        "type": clean_text(canon_item.get("type")) or "misc",
        "description": clean_text(canon_item.get("effect") or canon_item.get("description")),
        "rarity": clean_text(canon_item.get("rarity")),
        **readable(canon_item),
    }


# A new hero picks up to this many of the world's own things for their starting pack (Q-59), from a short list of its
# plain ones: common or uncommon (or of no rarity), never a quest's or one the player may not know of.
STARTING_ITEM_PICKS = 3
_STARTING_ITEM_CHOICES = 12
_STARTING_RARITIES = ("common", "", "uncommon")
_NOT_STARTING_TYPES = frozenset({"quest", "key", "artifact", "relic", "currency"})


def _hidden_item_ids(canon: Mapping[str, Any]) -> set[str]:
    entities = canon.get("entities")
    rows = entities.values() if isinstance(entities, Mapping) else entities or ()
    return {clean_text(_mapping(row).get("id")) for row in rows
            if clean_text(_mapping(row).get("visibility")) == "hidden_from_player"}


def starting_item_choices(canon: Mapping[str, Any]) -> list[dict[str, str]]:
    """The world's things a new hero may pick for their starting pack (Q-59): its plain items, at most twelve, the
    commonest first, then by name."""
    hidden = _hidden_item_ids(canon)
    rows: dict[str, tuple[int, dict[str, str]]] = {}
    for row in lore_rows(canon, "items"):
        item_id, name = clean_text(row.get("id")), clean_text(row.get("name"))
        rarity, kind = clean_text(row.get("rarity")).casefold(), clean_text(row.get("type")).casefold()
        if (not item_id or not name or item_id in hidden or item_id in rows or rarity not in _STARTING_RARITIES
                or kind in _NOT_STARTING_TYPES):
            continue
        rows[item_id] = (_STARTING_RARITIES.index(rarity), {
            "id": item_id, "name": name, "type": kind or "misc",
            "description": clean_text(row.get("effect") or row.get("description"))})
    ordered = sorted(rows.values(), key=lambda pair: (pair[0], pair[1]["name"].casefold(), pair[1]["id"]))
    return [row for _, row in ordered[:_STARTING_ITEM_CHOICES]]


def picked_starting_items(canon: Mapping[str, Any], picks: Any) -> list[dict[str, Any]]:
    """The items a new hero picked from ``starting_item_choices``, as pack rows: one of each, at most
    ``STARTING_ITEM_PICKS``. A pick the world does not offer is dropped: the player proposes, the world decides."""
    offered = {row["id"]: row for row in starting_item_choices(canon)}
    chosen: list[str] = []
    for pick in picks if isinstance(picks, (list, tuple)) else ():
        item_id = clean_text(pick)
        if item_id in offered and item_id not in chosen:
            chosen.append(item_id)
    return [_pack_row(canon, item_id, name=offered[item_id]["name"]) for item_id in chosen[:STARTING_ITEM_PICKS]]


def opening_kit(
    revision: Any,
    scenario: Any,
    *,
    equipment: Iterable[Mapping[str, Any]],
    inventory: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """The opening's starting items and purse, keeping the build's equipped gear so the hero can still fight; an
    opening that equips the hero itself (``equipment``: slot and item, and the ``level`` it was made at) carries that
    gear instead."""

    canon = _mapping(getattr(revision, "canon", None))
    resources = _mapping(getattr(scenario, "starting_resources", None))
    authored = [_mapping(row) for row in resources.get("equipment") or () if clean_text(_mapping(row).get("id"))]
    equipped = {clean_text(item.get("name")).casefold() for item in equipment}
    items: list[dict[str, Any]] = [] if authored else [
        dict(item) for item in inventory if clean_text(item.get("name")).casefold() in equipped]
    worn: list[dict[str, str]] = []
    for row in authored:
        item = _pack_row(canon, clean_text(row.get("id")))
        worn.append({"slot": clean_text(row.get("slot")) or "Gear", "name": item["name"]})
        items.append({**item, "level": int(row["level"])} if row.get("level") else item)
    for raw in resources.get("inventory") or ():
        item_id = clean_text(raw if isinstance(raw, str) else _mapping(raw).get("id"))
        if not item_id:
            continue
        quantity = int(_mapping(raw).get("quantity") or 1) if isinstance(raw, Mapping) else 1
        existing = next((row for row in items if row.get("id") == item_id), None)
        if existing is not None:
            existing["quantity"] = int(existing.get("quantity") or 1) + quantity
            continue
        items.append(_pack_row(canon, item_id, quantity))
    currency = {"gold": 0, "silver": 0, "copper": 0}
    for coin, amount in _mapping(resources.get("currency")).items():
        if coin in currency:
            currency[coin] = max(0, int(amount or 0))
    stats = _mapping(resources.get("stats"))
    return {
        "inventory": items,
        "currency": currency,
        "equipment": worn,
        "health": int(stats.get("health") or 0),
        "aether": int(stats.get("aether") or stats.get("mana") or 0),
        "knowledge": [clean_text(value) for value in resources.get("knowledge") or () if clean_text(value)],
    }


def opening_quests(revision: Any, scenario: Any, *, lead_seed_id: str = "", story_running: bool = False,
                   arc_opening: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """The quest log at the opening: the world's intro quests, then the quests the opening's story seeds lead to.

    ``lead_seed_id`` names the seed the player chose to start with (a classic new game's opening hook): its quest
    leads the log, and is the active one. While a main story runs (``story_running``; main-story.md, Q-118) only the
    intro quests, the arc's opening quests and the seed the player picked enter it: the other seeds stay world quests
    their givers may offer in play (``withheld_seeds``).
    """

    canon = _mapping(getattr(revision, "canon", None))
    quests = {clean_text(row.get("id")): row for row in quests_as_played(canon, _mapping(getattr(revision, "topology", None)))
              if clean_text(row.get("id"))}
    seeds = {clean_text(row.get("id")): row for row in getattr(revision, "adventure_seeds", ()) or () if isinstance(row, Mapping)}
    start = clean_text(getattr(scenario, "starting_location_id", ""))
    ordered: list[tuple[dict[str, Any], str]] = [
        (quest, "") for quest in quests.values()
        if clean_text(quest.get("tier")) == "intro" and start in (quest.get("locations") or ())
    ]
    seed_ids = [clean_text(seed_id) for seed_id in getattr(scenario, "opening_seed_ids", ()) or ()]
    if lead_seed_id in seeds:
        seed_ids = [lead_seed_id, *(seed_id for seed_id in seed_ids if seed_id != lead_seed_id)]
        lead = quests.get(clean_text(_mapping(seeds[lead_seed_id]).get("quest_id")))
        if lead is not None:
            ordered = [(quest, hook) for quest, hook in ordered if quest is not lead]
            ordered.insert(0, (lead, clean_text(_mapping(seeds[lead_seed_id]).get("hook"))))
    for seed_id in seed_ids:
        seed = _mapping(seeds.get(seed_id))
        quest = quests.get(clean_text(seed.get("quest_id")))
        if story_running and seed_id != lead_seed_id:  # the small start is not undone (Q-118)
            continue
        if quest and all(quest is not existing for existing, _ in ordered):
            ordered.append((quest, clean_text(seed.get("hook"))))
    for quest_id in arc_opening if story_running else ():  # the arc's prologue (main-story.md, 1)
        quest = quests.get(clean_text(quest_id))
        if quest and all(quest is not existing for existing, _ in ordered):
            ordered.append((quest, ""))
    return [{**world_quest_row(quest, start, hook=hook), "status": "active" if index == 0 else "available"}
            for index, (quest, hook) in enumerate(ordered)]


def withheld_seeds(revision: Any, scenario: Any, *, lead_seed_id: str = "",
                   arc_opening: tuple[str, ...] = ()) -> list[str]:
    """The opening's seed quests a running main story holds back that have no giver to offer them (Q-118): each comes
    later as an event, after the main story's act 1 (``rules/arc/setup.withheld_offers``). A finale's seed stays held
    back (Q-102)."""
    canon = _mapping(getattr(revision, "canon", None))
    quests = {clean_text(row.get("id")): row for row in lore_rows(canon, "quests") if clean_text(row.get("id"))}
    seeds = {clean_text(row.get("id")): row for row in getattr(revision, "adventure_seeds", ()) or () if isinstance(row, Mapping)}
    held = []
    for seed_id in (clean_text(seed) for seed in getattr(scenario, "opening_seed_ids", ()) or ()):
        quest_id = clean_text(_mapping(seeds.get(seed_id)).get("quest_id"))
        quest = _mapping(quests.get(quest_id))
        if seed_id == lead_seed_id or quest_id in arc_opening or not quest:
            continue
        if clean_text(quest.get("tier")) in {"finale", "intro"} or clean_text(quest.get("giver_id")):
            continue
        held.append(quest_id)
    return held


def world_quest_row(quest: Mapping[str, Any], start: str, *, hook: str = "") -> dict[str, Any]:
    """A world's quest as a campaign's log keeps it (without its status): the opening's log, and a quest offered in
    play that the log does not have yet."""
    quest_id = clean_text(quest.get("id"))
    places = [clean_text(place) for place in quest.get("locations") or () if clean_text(place)]
    rewards = [clean_text(reward) for reward in quest.get("rewards") or () if clean_text(reward)]
    # one its play adds for everybody is promised with the rest; one for a way or an ending is told when it is won
    said = {told(line) for line in rewards}
    rewards += [line for row in quest.get("promises") or () if told(line := clean_text(_mapping(row).get("line"))) not in said
                and not (_mapping(row).get("step") or _mapping(row).get("ending"))]
    return {
        "id": quest_id,
        "quest_id": quest_id,
        "title": _to_the_hero(clean_text(quest.get("title") or quest.get("name"))) or _label_from_id(quest_id),
        "objective": _to_the_hero(clean_text(quest.get("objective"))),
        "hook": _to_the_hero(hook),
        # What it is about, as the world tells it openly: with no hook of a seed's, its giver knows what they asked by it.
        **({"premise": _to_the_hero(about)} if not hook and (about := clean_text(quest.get("summary"))) else {}),
        "rewards": rewards,
        "locations": places,
        # The player starts at the opening's place, so a quest that names it has already been there.
        "visited_locations": [start] if start in places else [],
        # A quest of steps, its deadline and who gave it, and its kind (an intro, a finale), as the world wrote them.
        **{key: quest[key] for key in ("steps", "deadline_hours", "giver_id", "tier", "sets", "requires", "forbids",
                                       "promises", "pardon")  # a pardon quest's law (crime-and-law.md, 11)
           if quest.get(key)},
        **({"objective": _to_the_hero(clean_text(_mapping(quest["steps"][0]).get("summary")) or clean_text(quest.get("objective")))}
           if quest.get("steps") else {}),
        # A question with layers under it (deep-quests.md): what the log shows of it is the question it is on, and its
        # words are kept as its author wrote them. ``open``: a layer may be written under its last, and its writer may
        # use the secrets of whoever ``may_use`` names.
        **({"layers": copy.deepcopy(list(quest["layers"])), "objective": clean_text(_mapping(quest["layers"][0]).get("question")),
            **({"open": True} if quest.get("open") is True else {}),
            **({"may_use": list(quest["may_use"])} if quest.get("may_use") else {})} if quest.get("layers") else {}),
        "source": "published_world",
    }


def place_spots(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A place's spots as the campaign keeps them: what lies in them is on the place's ground (``spot_things``)."""
    return [{key: value for key, value in _mapping(spot).items() if key != "things"} for spot in _rows(row.get("spots"))]


def spot_things(revision: Any) -> dict[str, list[dict[str, Any]]]:
    """What lies in the world's spots on its first day, by the place whose ground holds it."""
    found: dict[str, list[dict[str, Any]]] = {}
    items = {clean_text(row.get("id")): row for row in lore_rows(_mapping(getattr(revision, "canon", None)), "items")}
    for row in _locations(revision):
        things = [{"qty": 1, **_mapping(thing), **readable(with_marks(items, _mapping(thing))), "item_id": clean_text(_mapping(thing).get("item_id") or _mapping(thing).get("id")),
                   "spot": clean_text(_mapping(spot).get("id"))}
                  for spot in _rows(row.get("spots")) for thing in _rows(_mapping(spot).get("things"))]
        if things:
            found[clean_text(row.get("id"))] = things
    return found


def _to_the_hero(text: str) -> str:
    """A quest's words as the hero reads them: an author's "the protagonist" is the hero ("Repair the protagonist's
    phone" is "Repair your phone"). Only where the words read as written (a possessive, an object); a sentence that
    opens with it keeps it, its verb being the author's."""
    text = re.sub(r"\b[Tt]he protagonist's\b", lambda match: "Your" if match.group(0)[0] == "T" else "your", text)
    return re.sub(r"(?<=[a-z,;] )the protagonist\b", "you", text)


def _kin_fields(character: Mapping[str, Any], people: set[str]) -> dict[str, Any]:
    """A person's kin, birth and age as the world keeps them (family.md, sections 3, 4 and 14): each tie whole and
    naming a person of the world (publication refuses a breach; this keeps only what can stand), a known age band
    and stage, and a birth day."""
    npc_id = clean_text(character.get("id"))
    kin = [dict(row) for row in _rows_or_texts(character.get("kin")) if isinstance(row, Mapping)
           and K.tie_from_view(npc_id, row, source="authored") is not None and clean_text(row.get("with")) in people]
    born = _mapping(character.get("born"))
    return {"kin": kin,
            "age_band": clean_text(character.get("age_band")) if character.get("age_band") in K.BANDS else "",
            "stage": clean_text(character.get("stage")) if character.get("stage") in K.STAGES else "",
            "born": {"day": born["day"], "exact": born.get("exact") is not False}
            if isinstance(born.get("day"), int) and not isinstance(born.get("day"), bool) else {}}

__all__ = [
    "STARTING_ITEM_PICKS",
    "WORLD_MODEL_SCHEMA",
    "bestiary_mechanics",
    "lore_choices",
    "companion_candidates",
    "creator_setup",
    "location_label",
    "opening_kit",
    "opening_quests",
    "withheld_seeds",
    "picked_starting_items",
    "published_locations",
    "session_world_model",
    "starting_item_choices",
    "world_quest_row",
]

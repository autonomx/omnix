"""The campaign document's sections, typed (RQ-1.1, roadmap §4.2).

A v6 campaign document keeps the v5 layout: the engine's 5,000 string-key readers move to typed state one
mechanic at a time (RQ-2), and a physical move before then would break each of them at once. What v6 adds is
the section map: every section names the document paths it owns (``SECTION_PATHS``), and its model reads
those paths. A key a section owns but does not type yet is kept in its ``extensions``, so a section is
complete even while it is partly typed, and the reducer (RQ-1.2) writes through these same paths.

``npcs`` holds runtime state only (where people are, who is present, how they regard the hero); the people
themselves, their routines, goals and knowledge are authored in the world revision.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.state.access import played_turns_of, turn_count_of

Path = tuple[str, ...]


def read_path(document: Mapping[str, Any], path: Path) -> Any:
    """The value at ``path`` in the document, or None."""
    value: Any = document
    for key in path:
        if not isinstance(value, Mapping):
            return None
        value = value.get(key)
    return value


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _split(mapping: Mapping[str, Any], typed: set[str]) -> dict[str, Any]:
    return {str(key): value for key, value in mapping.items() if key not in typed}


class Typed(BaseModel):
    """A typed record whose untyped keys are kept, not dropped."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    extensions: dict[str, Any] = Field(default_factory=dict)


# The internal encoding of every stored amount (world-economy.md, section 3): one integer, kept as gold, silver and
# copper at 100/10/1 whatever a world calls its money. Never shown; rules/economy/currency.py says it in the world's
# words. The one table of it: rules read it from here.
COIN_WORTH = {"gold": 100, "silver": 10, "copper": 1}


def copper_in(value: Any) -> int:
    """The total of a stored amount (a purse, a price, a reward's coins), in internal units; 0 for anything else."""
    if not isinstance(value, Mapping):
        return 0
    return sum(_int(value.get(coin)) * worth for coin, worth in COIN_WORTH.items())


class Purse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    gold: int = 0
    silver: int = 0
    copper: int = 0

    @property
    def total_copper(self) -> int:
        return self.gold * 100 + self.silver * 10 + self.copper

    @classmethod
    def of_copper(cls, total: int) -> Purse:
        """``total`` copper as coins, 10 copper a silver and 10 silver a gold: 150 is 1 gold, 5 silver."""
        total = max(0, int(total))
        return cls(gold=total // 100, silver=total // 10 % 10, copper=total % 10)

    @classmethod
    def read(cls, value: Any) -> Purse | None:
        if not isinstance(value, Mapping):
            return None
        return cls(gold=_int(value.get("gold")), silver=_int(value.get("silver")), copper=_int(value.get("copper")))


class InventoryStack(Typed):
    item_id: str = ""
    name: str = ""
    quantity: int = 1
    category: str = ""
    definition_id: str = ""  # what it was made from (gear-and-items.md section 3)
    gear: dict[str, Any] = Field(default_factory=dict)  # its snapshot: what play reads (section 10)

    @classmethod
    def read(cls, item: Mapping[str, Any]) -> InventoryStack:
        quantity = item.get("quantity", item.get("qty", 1))
        return cls(
            item_id=str(item.get("item_id") or item.get("id") or ""),
            name=str(item.get("name") or ""),
            quantity=_int(quantity, 1),
            category=str(item.get("category") or item.get("type") or ""),
            definition_id=str(item.get("definition_id") or ""),
            gear=dict(item["gear"]) if isinstance(item.get("gear"), Mapping) else {},
            extensions=_split(item, {"item_id", "id", "name", "quantity", "qty", "category", "type", "definition_id",
                                     "gear"}),
        )


class SkillProgress(Typed):
    level: int = 0
    xp: int = 0
    xp_to_next: int = 25


class Section(Typed):
    """A section of the campaign document: the paths it owns, and their typed reading."""

    PATHS: ClassVar[tuple[Path, ...]] = ()

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> Section:  # pragma: no cover - each section reads
        raise NotImplementedError


PLAYER_STATE: Path = ("simulation_state", "player_state")


class PlayerSection(Section):
    """The hero: who they are, their level and experience, health and abilities' scores, skills."""

    PATHS = (PLAYER_STATE, ("state", "ability_state"),  # the hero's abilities: unlocked, ranks, cooldowns
             ("simulation_state", "checks"))  # the hero's recent checks (checks.md)
    _TYPED: ClassVar[set[str]] = {"name", "level", "xp", "xp_to_next", "resources", "stats", "skills",
                                  # owned by other sections
                                  "inventory", "inventory_state", "currency", "party_state", "location_id",
                                  "current_location_id"}

    name: str = ""
    level: int = 1
    xp: int = 0
    xp_to_next: int = 100
    hp: int | None = None
    max_hp: int | None = None
    resources: dict[str, Any] = Field(default_factory=dict)
    stats: dict[str, Any] = Field(default_factory=dict)
    skills: dict[str, SkillProgress] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PlayerSection:
        player = _mapping(read_path(document, PLAYER_STATE))
        sheet = _mapping(read_path(document, ("state", "player")))
        resources = _mapping(player.get("resources") or sheet.get("resources"))
        hp = _mapping(resources.get("hp"))
        skills: dict[str, SkillProgress] = {}
        for skill_id, raw in _mapping(player.get("skills")).items():
            if isinstance(raw, Mapping):
                skills[str(skill_id)] = SkillProgress(
                    level=_int(raw.get("level")), xp=_int(raw.get("xp")), xp_to_next=_int(raw.get("xp_to_next"), 25),
                    extensions=_split(raw, {"level", "xp", "xp_to_next"}),
                )
        return cls(
            name=str(player.get("name") or sheet.get("name") or ""),
            level=_int(player.get("level") or sheet.get("level"), 1),
            xp=_int(player.get("xp")),
            xp_to_next=_int(player.get("xp_to_next"), 100),
            hp=_int(hp["current"]) if "current" in hp else None,
            max_hp=_int(hp["max"]) if "max" in hp else None,
            resources=resources,
            stats=_mapping(player.get("stats") or sheet.get("stats")),
            skills=skills,
            extensions=_split(player, cls._TYPED),
        )


class InventorySection(Section):
    """One store: the pack's stacks, the purse, what is equipped, and what lies on the ground where.

    The simulation's store (``player_state.inventory_state``) is the store; the sheet's list
    (``state.player.inventory``) is its projection for the play screen, made to agree on upgrade (v6).
    """

    PATHS = (PLAYER_STATE + ("inventory_state",), PLAYER_STATE + ("currency",), ("simulation_state", "world_items"))

    items: list[InventoryStack] = Field(default_factory=list)
    purse: Purse | None = None
    equipment: dict[str, Any] = Field(default_factory=dict)
    ground: dict[str, list[InventoryStack]] = Field(default_factory=dict)
    uniques_made: list[str] = Field(default_factory=list)  # the unique definitions this campaign has made

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> InventorySection:
        store = _mapping(read_path(document, PLAYER_STATE + ("inventory_state",)))
        sheet = _mapping(read_path(document, ("state", "player")))
        items = store.get("items") if isinstance(store.get("items"), list) else sheet.get("inventory")
        purse = (Purse.read(read_path(document, PLAYER_STATE + ("currency",)))
                 or Purse.read(store.get("currency")) or Purse.read(sheet.get("currency")))
        by_location = _mapping(_mapping(read_path(document, ("simulation_state", "world_items"))).get("by_location"))
        return cls(
            items=[InventoryStack.read(item) for item in items or () if isinstance(item, Mapping)],
            purse=purse,
            equipment=_mapping(store.get("equipment")),
            ground={str(place): [InventoryStack.read(item) for item in stacks if isinstance(item, Mapping)]
                    for place, stacks in by_location.items() if isinstance(stacks, list)},
            uniques_made=[str(value) for value in store.get("uniques_made") or () if value],
            extensions=_split(store, {"items", "currency", "equipment", "uniques_made"}),
        )


class LocationSection(Section):
    """Where the hero is, and the places they have been."""

    PATHS = (PLAYER_STATE + ("location_id",), PLAYER_STATE + ("current_location_id",), ("simulation_state", "travel_state"),
             ("simulation_state", "location_state"), ("runtime_state", "current_scene"),
             ("state", "current_map_instance_id"),  # the local map the hero stands on
             # the older readers' copies of where the hero is, kept in step by the reducer until they go (RQ-2.10)
             *(("simulation_state", key) for key in ("location_id", "location_name", "current_location",
                                                     "current_location_id", "current_location_name",
                                                     "previous_location", "visited_locations")))

    location_id: str = ""
    location_name: str = ""
    visited_location_ids: list[str] = Field(default_factory=list)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LocationSection:
        simulation = _mapping(document.get("simulation_state"))
        location_id = str(read_path(document, PLAYER_STATE + ("location_id",)) or simulation.get("location_id")
                          or read_path(document, ("state", "current_location_id")) or "")
        visited = simulation.get("visited_locations") or read_path(document, ("simulation_state", "travel_state",
                                                                               "visited_location_ids")) or ()
        return cls(
            location_id=location_id,
            location_name=str(read_path(document, ("state", "current_location_name")) or ""),
            visited_location_ids=[str(place) for place in visited if place],
            extensions={"travel_state": simulation.get("travel_state"), "location_state": simulation.get("location_state")},
        )


class TimeSection(Section):
    """The turn counter, the simulation tick, and the in-game calendar."""

    PATHS = (("simulation_state", "tick"), ("manifest", "turn_count"), ("manifest", "current_turn"),
             ("state", "played_turns"), ("runtime_state", "campaign_calendar"), ("runtime_state", "day_turned"))

    tick: int = 0
    turn_count: int = 0
    played_turns: int = 0
    calendar: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> TimeSection:
        calendar = _mapping(read_path(document, ("runtime_state", "campaign_calendar")))
        return cls(
            tick=_int(read_path(document, ("simulation_state", "tick"))),
            turn_count=turn_count_of(document),
            played_turns=played_turns_of(document),
            calendar=_mapping(calendar.get("current")),
            extensions=_split(calendar, {"current"}),
        )


class Companion(Typed):
    npc_id: str
    name: str = ""
    hp: int = 100
    max_hp: int = 100
    role: str = ""
    status: str = "active"


class PartySection(Section):
    PATHS = (PLAYER_STATE + ("party_state",),)

    companions: list[Companion] = Field(default_factory=list)  # the size limit is a setting (party.md, 3)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PartySection:
        party = _mapping(read_path(document, PLAYER_STATE + ("party_state",)))
        companions = [
            Companion(npc_id=str(raw.get("npc_id")), name=str(raw.get("name") or ""), hp=_int(raw.get("hp"), 100),
                      max_hp=_int(raw.get("max_hp"), 100), role=str(raw.get("role") or ""),
                      status=str(raw.get("status") or "active"),
                      extensions=_split(raw, {"npc_id", "name", "hp", "max_hp", "role", "status"}))
            for raw in party.get("companions") or () if isinstance(raw, Mapping) and raw.get("npc_id")
        ]
        return cls(companions=companions, extensions=_split(party, {"companions"}))


class Combatant(Typed):
    hp: int = 0
    max_hp: int = 0
    team: str = ""


class CombatSection(Section):
    PATHS = (("simulation_state", "combat_state"),)

    active: bool = False
    combat_id: str = ""
    round: int = 0
    current_actor_id: str = ""
    participants: dict[str, Combatant] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> CombatSection:
        combat = _mapping(read_path(document, ("simulation_state", "combat_state")))
        participants = {
            str(actor): Combatant(
                hp=_int(_mapping(raw.get("resources")).get("hp", raw.get("hp"))), max_hp=_int(raw.get("max_hp")),
                team=str(raw.get("combat_team") or raw.get("team") or raw.get("side") or ""),
                extensions=_split(raw, {"hp", "max_hp", "combat_team", "team", "side"}))
            for actor, raw in _mapping(combat.get("participants")).items() if isinstance(raw, Mapping)
        }
        return cls(active=bool(combat.get("active")), combat_id=str(combat.get("combat_id") or ""),
                   round=_int(combat.get("round")), current_actor_id=str(combat.get("current_actor_id") or ""),
                   participants=participants,
                   extensions=_split(combat, {"active", "combat_id", "round", "current_actor_id", "participants"}))


class Quest(Typed):
    quest_id: str
    title: str = ""
    status: str = ""
    visited_locations: list[str] = Field(default_factory=list)


class QuestsSection(Section):
    """Quest progress. The play screen's ``state.quests`` is its projection."""

    PATHS = (("simulation_state", "quest_state"),)

    quests: list[Quest] = Field(default_factory=list)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> QuestsSection:
        quest_state = _mapping(read_path(document, ("simulation_state", "quest_state")))
        rows = raw_quests if isinstance(raw_quests := quest_state.get("quests"), list) else (
            read_path(document, ("state", "quests")) or ())
        quests = [
            Quest(quest_id=str(raw.get("quest_id") or raw.get("id") or ""), title=str(raw.get("title") or ""),
                  status=str(raw.get("status") or ""),
                  visited_locations=[str(place) for place in raw.get("visited_locations") or ()],
                  extensions=_split(raw, {"quest_id", "id", "title", "status", "visited_locations"}))
            for raw in rows if isinstance(raw, Mapping)
        ]
        return cls(quests=quests, extensions=_split(quest_state, {"quests"}))


class SurvivalSection(Section):
    PATHS = (("simulation_state", "survival"),)

    enabled: bool = False
    hunger: int = 0
    thirst: int = 0
    fatigue: int = 0

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> SurvivalSection:
        survival = _mapping(read_path(document, ("simulation_state", "survival")))
        return cls(enabled=bool(survival.get("enabled")), hunger=_int(survival.get("hunger")),
                   thirst=_int(survival.get("thirst")), fatigue=_int(survival.get("fatigue")),
                   extensions=_split(survival, {"enabled", "hunger", "thirst", "fatigue"}))


class NpcRuntime(Typed):
    name: str = ""
    role: str = ""
    location_id: str = ""


_NPC_RUNTIME_KEYS = ("npc_reputation_state", "npc_knowledge_state", "npc_dialogue_recall_state",
                     "npc_emotion_state", "npc_schedule_state", "npc_goal_state", "npc_evolution_state",
                     "npc_minds", "npc_decisions", "npc_history_state", "relationship_state", "social_state",
                     "people_memory", "npc_profiles", "npc_asks", "npc_manner", "npc_threats")


class NpcsSection(Section):
    """Runtime state of the world's people: where each is, who is present, cursors and regard, and what each remembers
    of the hero (``people_memory``, memory.md)."""

    PATHS = (("simulation_state", "npc_index"), ("simulation_state", "present_npc_state"),
             ("runtime_state", "current_scene", "present_npc_ids"), ("simulation_state", "present_npcs"),
             ("simulation_state", "dialogue"), ("runtime_state", "dialogue_focus"),
             *(("simulation_state", key) for key in _NPC_RUNTIME_KEYS))

    index: dict[str, NpcRuntime] = Field(default_factory=dict)
    present_npc_ids: list[str] = Field(default_factory=list)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> NpcsSection:
        simulation = _mapping(document.get("simulation_state"))
        index = {
            str(npc_id): NpcRuntime(name=str(raw.get("name") or ""), role=str(raw.get("role") or ""),
                                    location_id=str(raw.get("location_id") or ""),
                                    extensions=_split(raw, {"name", "role", "location_id"}))
            for npc_id, raw in _mapping(simulation.get("npc_index")).items() if isinstance(raw, Mapping)
        }
        present = read_path(document, ("runtime_state", "current_scene", "present_npc_ids"))
        if not isinstance(present, list):
            present = _mapping(simulation.get("present_npc_state")).get("present_npc_ids") or []
        return cls(index=index, present_npc_ids=[str(npc) for npc in present if npc],
                   extensions={key: simulation[key] for key in ("present_npc_state", *_NPC_RUNTIME_KEYS)
                               if key in simulation})


_WORLD_KEYS = ("world_model", "causal_world_runtime", "causal_runtime_projection", "faction_pressure", "factions",
               "events", "world_events", "world_event_state", "active_rumors", "incidents", "consequences",
               "environment", "campaign_mechanics", "lore_layer", "area_detail", "exploration", "population",
               "wayside", "ecology")


class WorldSection(Section):
    """The world as the campaign runs it: its model (places, people, routes, offers), pressures, events."""

    PATHS = tuple(("simulation_state", key) for key in _WORLD_KEYS) + (("state", "world_binding"),)

    binding_kind: str = "starter"
    world_id: str = ""

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> WorldSection:
        simulation = _mapping(document.get("simulation_state"))
        binding = _mapping(read_path(document, ("state", "world_binding")))
        world_id = str(binding.get("world_id") or read_path(document, ("manifest", "world_id")) or "")
        kind = str(binding.get("kind") or ("published" if world_id else "starter"))
        return cls(binding_kind=kind, world_id=world_id,
                   extensions={key: simulation[key] for key in _WORLD_KEYS if key in simulation})


class EconomySection(Section):
    PATHS = (("simulation_state", "merchant_state"), ("simulation_state", "economy_state"),
             ("simulation_state", "trade"), ("simulation_state", "active_services"),
             ("simulation_state", "world_economy"))

    offers: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> EconomySection:
        simulation = _mapping(document.get("simulation_state"))
        return cls(offers=_mapping(_mapping(simulation.get("world_model")).get("offers")),
                   extensions={key: simulation[key] for key in ("merchant_state", "economy_state") if key in simulation})


class NarrativeSection(Section):
    """Journal pointers and recent beats. Narration text moves to the narration tables (RQ-1.4)."""

    PATHS = (("simulation_state", "journal_state"), ("runtime_state", "player_journal"),
             ("runtime_state", "narration_artifacts"), ("runtime_state", "recent_scene_beats"))

    journal_entries: int = 0

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> NarrativeSection:
        runtime = _mapping(document.get("runtime_state"))
        journal = runtime.get("player_journal")
        entries = journal.get("entries") if isinstance(journal, Mapping) else journal
        return cls(journal_entries=len(entries) if isinstance(entries, list) else 0,
                   extensions={key: runtime[key] for key in ("player_journal", "narration_artifacts",
                                                              "recent_scene_beats") if key in runtime})


class InteractionsSection(Section):
    """The campaign's bookkeeping of its turns: the interaction timeline, the sequence and state revision it has
    reached, the recent and last interactions, and each interaction's lifecycle (roadmap §4.1 step 9)."""

    PATHS = tuple(("runtime_state", key) for key in (
        "interaction_timeline", "interaction_seq", "state_revision", "recent_interactions", "last_interaction",
        "interaction_lifecycles", "interaction_id_by_turn", "turns_left_behind"))

    sequence: int = 0
    revision: int = 0

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> InteractionsSection:
        runtime = _mapping(document.get("runtime_state"))
        return cls(sequence=_int(runtime.get("interaction_seq")), revision=_int(runtime.get("state_revision")),
                   extensions={key: runtime[key] for _, key in cls.PATHS
                               if key in runtime and key not in {"interaction_seq", "state_revision"}})


class KnowledgeSection(Section):
    """What the hero knows of the world (evolution roadmap EV-1): each entry met, visited or heard of, and when."""

    PATHS = (("simulation_state", "hero_knowledge"),)

    entries: dict[str, str] = Field(default_factory=dict)  # entry id: how the hero knows it

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> KnowledgeSection:
        known = _mapping(read_path(document, ("simulation_state", "hero_knowledge")))
        entries = _mapping(known.get("entries"))
        return cls(entries={str(entry): str(_mapping(row).get("kind") or "") for entry, row in entries.items()},
                   extensions=_split(known, {"entries"}))


class FactsSection(Section):
    """What the world remembers (EV-1): world facts, each with its value, its source and whether the hero knows it,
    and each group's standing with the hero."""

    PATHS = (("simulation_state", "world_facts"), ("simulation_state", "group_standing"))

    facts: dict[str, Any] = Field(default_factory=dict)
    standing: dict[str, int] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> FactsSection:
        facts = _mapping(read_path(document, ("simulation_state", "world_facts")))
        standing = _mapping(read_path(document, ("simulation_state", "group_standing")))
        return cls(facts={str(fact): _mapping(row).get("value") for fact, row in facts.items()},
                   standing={str(group): _int(value) for group, value in standing.items()})


class LaterFactsSection(Section):
    """The facts that wait for their day (docs/rpg/design/delayed-consequences.md, section 7): the waiting rows by id,
    the ids made so far and the last order number given; written by its changes alone
    (``foundation/state/facts_book.py``)."""

    PATHS = (("simulation_state", "later_facts"),)

    later_facts: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LaterFactsSection:
        return cls(later_facts=_mapping(read_path(document, ("simulation_state", "later_facts"))))


class PlaceWorksSection(Section):
    """The world's buildings since the campaign began (docs/rpg/design/building-and-places.md, section 14); written by
    its changes alone (``foundation/state/places_book.py``)."""

    PATHS = (("simulation_state", "place_works"),)

    place_works: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PlaceWorksSection:
        return cls(place_works=_mapping(read_path(document, ("simulation_state", "place_works"))))


class DirectionSection(Section):
    """The game master's bookkeeping (EV-0): the last meaningful event's turn, its events by day, the scenes that had
    a complication, the player's wishes for the story, and the directions they gave it (game-master-directions.md:
    ``{id, text, given_turn, status, taken_turn, reason}``). Its pace (``rules/direction.py``): the turns in a row in
    which play stood still, and the turn and kind of the last peak (none: no turn)."""

    PATHS = (("simulation_state", "direction"),)

    last_event_turn: int = 0
    idle_run: int = 0
    last_peak_turn: int | None = None
    last_peak_kind: str = ""
    wishes: dict[str, str] = Field(default_factory=dict)
    directions: list[dict[str, Any]] = Field(default_factory=list)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> DirectionSection:
        held = _mapping(read_path(document, ("simulation_state", "direction")))
        return cls(last_event_turn=_int(held.get("last_event_turn")), idle_run=_int(held.get("idle_run")),
                   last_peak_turn=None if held.get("last_peak_turn") is None else _int(held.get("last_peak_turn")),
                   last_peak_kind=str(held.get("last_peak_kind") or ""),
                   wishes={str(_mapping(row).get("kind")): str(_mapping(row).get("value"))
                           for row in held.get("wishes") or () if isinstance(row, Mapping)},
                   directions=[dict(row) for row in held.get("directions") or () if isinstance(row, Mapping)],
                   extensions=_split(held, {"last_event_turn", "idle_run", "last_peak_turn", "last_peak_kind", "wishes",
                                            "directions"}))


class ArcSection(Section):
    """A campaign's story threads (docs/rpg/design/main-story.md): the main story and the threads beside it, each its
    throughline, record, scope, clock and current act; and the growths waiting for a slot (``candidates``)."""

    PATHS = (("simulation_state", "arc"),)

    threads: list[dict[str, Any]] = Field(default_factory=list)
    candidates: list[dict[str, Any]] = Field(default_factory=list)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> ArcSection:
        held = _mapping(read_path(document, ("simulation_state", "arc")))
        return cls(threads=[dict(row) for row in held.get("threads") or () if isinstance(row, Mapping)],
                   candidates=[dict(row) for row in held.get("candidates") or () if isinstance(row, Mapping)],
                   extensions=_split(held, {"threads", "candidates"}))


class LawSection(Section):
    """Crime and law (docs/rpg/design/crime-and-law.md, section 16): the hero's acts with each noticer's decision,
    each law's cases and history, and the watch's and the cells' bookkeeping."""

    PATHS = (("simulation_state", "law"),)

    acts: dict[str, Any] = Field(default_factory=dict)
    cases: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LawSection:
        held = _mapping(read_path(document, ("simulation_state", "law")))
        return cls(acts=_mapping(held.get("acts")), cases=_mapping(held.get("cases")),
                   extensions=_split(held, {"acts", "cases"}))


class PoliticsSection(Section):
    """Politics (docs/rpg/design/politics.md, section 22): polities, the authority overlay, policies, allegiance,
    treaties, wars and forces, obligations and decisions. A campaign whose world has no polities keeps none."""

    PATHS = (("simulation_state", "politics"),)

    polities: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PoliticsSection:
        held = _mapping(read_path(document, ("simulation_state", "politics")))
        return cls(polities=_mapping(held.get("polities")), extensions=_split(held, {"polities"}))


class PassageSection(Section):
    """Travel modes (docs/rpg/design/travel-modes.md, sections 9 and 10): the hero's open trip on a line (at most one)
    and the counter that numbers the rides the hero has (it only rises)."""

    PATHS = (("simulation_state", "passage"),)

    trip: dict[str, Any] = Field(default_factory=dict)
    next_ride_number: int = 1

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PassageSection:
        held = _mapping(read_path(document, ("simulation_state", "passage")))
        return cls(trip=_mapping(held.get("trip")), next_ride_number=max(1, _int(held.get("next_ride_number"), 1)),
                   extensions=_split(held, {"trip", "next_ride_number"}))


class PowersSection(Section):
    """What the campaign's powers left behind (docs/rpg/design/powers.md, section 12): the ones the party found, the
    trails its uses left with the owners of places, who knows of them, and the laws against a source the hero knows."""

    PATHS = (("simulation_state", "powers"),)

    found: dict[str, Any] = Field(default_factory=dict)
    trails: dict[str, Any] = Field(default_factory=dict)
    known: dict[str, Any] = Field(default_factory=dict)
    told: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PowersSection:
        held = _mapping(read_path(document, ("simulation_state", "powers")))
        named = {key: _mapping(held.get(key)) for key in ("found", "trails", "known", "told")}
        return cls(**named, extensions=_split(held, set(named)))


class BrokersSection(Section):
    """Brokers of paid work (docs/rpg/design/guilds-and-fixers.md, section 15): the opportunity registry, each
    broker's board, the hero's record at each, the jobs taken through them, and their workers."""

    PATHS = (("simulation_state", "brokers"),)

    opportunities: dict[str, Any] = Field(default_factory=dict)
    boards: dict[str, Any] = Field(default_factory=dict)
    record: dict[str, Any] = Field(default_factory=dict)
    taken: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> BrokersSection:
        held = _mapping(read_path(document, ("simulation_state", "brokers")))
        return cls(opportunities=_mapping(held.get("opportunities")), boards=_mapping(held.get("boards")),
                   record=_mapping(held.get("record")), taken=_mapping(held.get("taken")),
                   extensions=_split(held, {"opportunities", "boards", "record", "taken"}))


class FamilySection(Section):
    """Family (docs/rpg/design/family.md, section 13): the campaign's own ties and its changes to the world's, ages
    recorded in play, the hero's home, children's care, news to kin, grief and feuds."""

    PATHS = (("simulation_state", "family"),)

    ties: dict[str, Any] = Field(default_factory=dict)
    tie_changes: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> FamilySection:
        held = _mapping(read_path(document, ("simulation_state", "family")))
        return cls(ties=_mapping(held.get("ties")), tie_changes=_mapping(held.get("tie_changes")),
                   extensions=_split(held, {"ties", "tie_changes"}))


class AmbientTalkSection(Section):
    """Talk around the hero (docs/rpg/design/ambient-talk.md, section 8): the open conversations, the records of those
    heard (the last 300 that gave the hero something, the last 20 others), and the bookkeeping that paces them."""

    PATHS = (("simulation_state", "ambient_talk"),)

    open: dict[str, Any] = Field(default_factory=dict)
    heard: list[Any] = Field(default_factory=list)
    recent: list[Any] = Field(default_factory=list)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> AmbientTalkSection:
        held = _mapping(read_path(document, ("simulation_state", "ambient_talk")))
        return cls(open=_mapping(held.get("open")),
                   heard=[row for row in held.get("heard") or () if isinstance(row, dict)],
                   recent=[row for row in held.get("recent") or () if isinstance(row, dict)],
                   extensions=_split(held, {"open", "heard", "recent"}))


class WordSection(Section):
    """Word (docs/rpg/design/news-and-reputation.md, section 13): the words (events talked about, each with its
    transmissions), offences' words held on crime's answer, releases due later, what the hero has heard, boasts tried,
    lies exposed, and the record's completeness after an upgrade."""

    PATHS = (("simulation_state", "word"),)

    words: dict[str, Any] = Field(default_factory=dict)
    heard: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> WordSection:
        held = _mapping(read_path(document, ("simulation_state", "word")))
        return cls(words=_mapping(held.get("words")), heard=_mapping(held.get("heard")),
                   extensions=_split(held, {"words", "heard"}))


class BeliefSection(Section):
    """Belief and culture (docs/rpg/design/belief-and-culture.md, section 15): the hero's creed and its history, the
    rites' last days, pilgrimages, the penance, forgiveness, sanctuary and the day's taboos broken. Nothing about the
    world's people's belief is stored: it is derived."""

    PATHS = (("simulation_state", "belief"),)

    creed: dict[str, Any] = Field(default_factory=dict)
    rites: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> BeliefSection:
        held = _mapping(read_path(document, ("simulation_state", "belief")))
        return cls(creed=_mapping(held.get("creed")), rites=_mapping(held.get("rites")),
                   extensions=_split(held, {"creed", "rites"}))


class JobsSection(Section):
    """Work taken since the world was written (docs/rpg/design/undertakings.md, section 3): one row a person, written
    by ``WorkChanged`` alone (``foundation/state/jobs_book.py``) and read through ``rules/occupation.py``."""

    PATHS = (("simulation_state", "jobs"),)

    jobs: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> JobsSection:
        return cls(jobs=_mapping(read_path(document, ("simulation_state", "jobs"))))


class UndertakingsSection(Section):
    """What the world's people are up to (docs/rpg/design/undertakings.md, section 14): their troubles, the undertakings
    under way and the last ended, who rests, whose character is kept, and the active settlements; written by its
    changes alone (``foundation/state/undertakings_book.py``)."""

    PATHS = (("simulation_state", "undertakings"),)

    undertakings: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> UndertakingsSection:
        return cls(undertakings=_mapping(read_path(document, ("simulation_state", "undertakings"))))


class SocialSection(Section):
    """The world's people with each other (docs/rpg/design/social-life.md, section 11): ties that something moved, the
    day's meetings and the private things people have heard; written by its changes alone
    (``foundation/state/social_book.py``)."""

    PATHS = (("simulation_state", "social"),)

    social: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> SocialSection:
        return cls(social=_mapping(read_path(document, ("simulation_state", "social"))))


class AspirationsSection(Section):
    """What the world's people want from life (docs/rpg/design/npc-lives.md, section 10): aspirations acted on or told,
    trades learned, lessons, each settlement's last turn and what the hero knows; written by its changes alone
    (``foundation/state/aspirations_book.py``)."""

    PATHS = (("simulation_state", "aspirations"),)

    aspirations: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> AspirationsSection:
        return cls(aspirations=_mapping(read_path(document, ("simulation_state", "aspirations"))))


class LifeStoriesSection(Section):
    """The life story the player follows, those put aside and those over (docs/rpg/design/life-stories.md, section 4),
    with what the hero hasn't heard of in them; written by its changes alone (``foundation/state/life_stories_book.py``)."""

    PATHS = (("simulation_state", "life_stories"),)

    life_stories: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LifeStoriesSection:
        return cls(life_stories=_mapping(read_path(document, ("simulation_state", "life_stories"))))


class HealthSection(Section):
    """Outbreaks, the world's people's illnesses, and what healers gave today (docs/rpg/design/disease-and-medicine.md,
    section 10); written by its changes alone (``foundation/state/health_book.py``)."""

    PATHS = (("simulation_state", "health"),)

    health: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> HealthSection:
        return cls(health=_mapping(read_path(document, ("simulation_state", "health"))))


class NatureSection(Section):
    """What the land does: the signs of creatures on the move, floods and wildfires (docs/rpg/design/living-nature.md,
    section 6); written by its changes alone (``foundation/state/nature_book.py``). Never sent as it stands."""

    PATHS = (("simulation_state", "nature"),)

    nature: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> NatureSection:
        return cls(nature=_mapping(read_path(document, ("simulation_state", "nature"))))


class HomesSection(Section):
    """Where the world's people live now and the goods they hold (docs/rpg/design/lives-that-change.md, section 3;
    undertakings.md, Q-720); written by its changes alone (``foundation/state/homes_book.py``)."""

    PATHS = (("simulation_state", "homes"),)

    homes: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> HomesSection:
        return cls(homes=_mapping(read_path(document, ("simulation_state", "homes"))))


class CraftsSection(Section):
    """The hero's trades (docs/rpg/design/professions.md, section 10): levels, patterns, what was made, the grounds worked
    (``foundation/state/crafts_book.py``). Absent until first used."""

    PATHS = (("simulation_state", "crafts"),)

    crafts: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> "CraftsSection":
        return cls(crafts=_mapping(read_path(document, ("simulation_state", "crafts"))))


class FindsSection(Section):
    """What the hero read, and the old stories they came upon (docs/rpg/design/finds-and-old-stories.md, section 7;
    ``foundation/state/finds_book.py``). Absent until first used."""

    PATHS = (("simulation_state", "finds"),)

    finds: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> "FindsSection":
        return cls(finds=_mapping(read_path(document, ("simulation_state", "finds"))))


class LeisureSection(Section):
    """Games, wagers and contests (docs/rpg/design/leisure.md, section 3; ``foundation/state/leisure_book.py``)."""

    PATHS = (("simulation_state", "leisure"),)

    leisure: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LeisureSection:
        return cls(leisure=_mapping(read_path(document, ("simulation_state", "leisure"))))


class IntrigueSection(Section):
    """What the hero hides (docs/rpg/design/stealth-and-intrigue.md, section 16): the looks they wear, what each person
    made of them and whom each takes them for (``foundation/state/intrigue_book.py``). Absent until first used. Never
    sent as it stands: it says who was fooled."""

    PATHS = (("simulation_state", "intrigue"),)

    intrigue: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> "IntrigueSection":
        return cls(intrigue=_mapping(read_path(document, ("simulation_state", "intrigue"))))


class ConductSection(Section):
    """What the hero's own deeds say of them (docs/rpg/design/conduct-and-character.md, sections 3 and 8): written by
    ``ConductMoved`` alone (``foundation/state/conduct_book.py``). No model is ever told any of it."""

    PATHS = (("simulation_state", "conduct"),)

    conduct: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> ConductSection:
        return cls(conduct=_mapping(read_path(document, ("simulation_state", "conduct"))))


class CharactersSection(Section):
    """What events have made of people (docs/rpg/design/conduct-and-character.md, sections 6 to 8): written by
    ``CharacterChanged``, ``CharacterNoted`` and ``CompanionSaw`` alone (``foundation/state/character_book.py``)."""

    PATHS = (("simulation_state", "characters"),)

    characters: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> CharactersSection:
        return cls(characters=_mapping(read_path(document, ("simulation_state", "characters"))))


class MetaSection(Section):
    PATHS = (("manifest",), ("simulation_state", "rng_seed"), ("simulation_state", "campaign_end"),
             ("simulation_state", "campaign_rules"))

    campaign_id: str = ""
    document_version: int = 1
    seed: int | None = None

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> MetaSection:
        manifest = _mapping(document.get("manifest"))
        seed = read_path(document, ("simulation_state", "rng_seed"))
        return cls(campaign_id=str(manifest.get("session_id") or manifest.get("id") or ""),
                   document_version=_int(manifest.get("schema_version"), 1),
                   seed=seed if isinstance(seed, int) and not isinstance(seed, bool) else None,
                   extensions=_split(manifest, {"session_id", "id", "schema_version"}))


SECTIONS: dict[str, type[Section]] = {
    "player": PlayerSection,
    "inventory": InventorySection,
    "location": LocationSection,
    "time": TimeSection,
    "party": PartySection,
    "combat": CombatSection,
    "quests": QuestsSection,
    "survival": SurvivalSection,
    "npcs": NpcsSection,
    "world": WorldSection,
    "economy": EconomySection,
    "narrative": NarrativeSection,
    "interactions": InteractionsSection,
    "knowledge": KnowledgeSection,
    "facts": FactsSection,
    "direction": DirectionSection,
    "arc": ArcSection,
    "law": LawSection,
    "passage": PassageSection,
    "powers": PowersSection,
    "brokers": BrokersSection,
    "family": FamilySection,
    "politics": PoliticsSection,
    "ambient_talk": AmbientTalkSection,
    "word": WordSection,
    "belief": BeliefSection,
    "jobs": JobsSection,
    "undertakings": UndertakingsSection,
    "social": SocialSection,
    "aspirations": AspirationsSection,
    "life_stories": LifeStoriesSection,
    "health": HealthSection,
    "nature": NatureSection,
    "homes": HomesSection,
    "conduct": ConductSection,
    "intrigue": IntrigueSection,
    "crafts": CraftsSection,
    "finds": FindsSection,
    "leisure": LeisureSection,
    "characters": CharactersSection,
    "later_facts": LaterFactsSection,
    "place_works": PlaceWorksSection,
    "meta": MetaSection,
}
SECTION_PATHS: dict[str, tuple[Path, ...]] = {name: section.PATHS for name, section in SECTIONS.items()}

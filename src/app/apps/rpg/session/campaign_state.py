"""The saved RPG campaign document: its typed envelope and the upcasters from older versions (WP-5.6).

A campaign's state (``omnix_rpg_campaigns.state_jsonb``, or a legacy session
file) is one document whose version is ``manifest.schema_version``. Loading
an older document runs the upcasters in order, each raising the version to
its target, then validates the envelope, so every saved session loads in the
current shape. The engine's sections (``state``, ``simulation_state``,
``runtime_state``, ``setup_payload``) stay free-form mappings: the envelope
types what every reader relies on, not the whole engine.

To change the shape: raise ``CURRENT_SCHEMA_VERSION`` and append an upcaster
whose target is the new version; never edit an existing one.
"""
from __future__ import annotations

from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field

from app.apps.rpg.foundation.safe_values import safe_dict as _safe_dict
from app.errors import DependencyUnavailable
from app.apps.rpg.foundation.state import access as _sections

CURRENT_SCHEMA_VERSION = 73


class NewerCampaignDocumentError(DependencyUnavailable):
    """The campaign was saved by a newer Omnix; this one refuses to load it rather than misread it (RQ-1.7)."""

    code = "rpg_campaign_requires_newer_omnix"

    def __init__(self, version: int) -> None:
        super().__init__(
            f"This campaign was saved by a newer version of Omnix (campaign format {version}; "
            f"this version reads up to {CURRENT_SCHEMA_VERSION}).",
            hint="Update Omnix to open this campaign.",
        )
        self.version = version


class CampaignManifest(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1)
    session_id: str = ""
    schema_version: int = Field(ge=1)
    title: str = ""


class CampaignState(BaseModel):
    """The envelope every saved campaign has once upcast."""

    model_config = ConfigDict(extra="allow")

    manifest: CampaignManifest
    state: dict[str, Any] = Field(default_factory=dict)
    simulation_state: dict[str, Any]
    runtime_state: dict[str, Any]
    setup_payload: dict[str, Any] = Field(default_factory=dict)


def schema_version(document: Any) -> int:
    """The document's ``manifest.schema_version``; 1 when it has none."""
    value = _safe_dict(_safe_dict(document).get("manifest")).get("schema_version")
    if value is None or isinstance(value, bool):
        return 1
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 1


def _to_v4_ambient_runtime(document: dict[str, Any]) -> dict[str, Any]:
    """Versions 1-3 predate ambient narration: give the runtime its queue and counters."""
    runtime = _safe_dict(_sections.runtime_state_of(document))
    runtime.setdefault("ambient_queue", [])
    runtime.setdefault("ambient_seq", 0)
    runtime.setdefault("last_idle_tick_at", "")
    runtime.setdefault("last_player_turn_at", "")
    runtime.setdefault("idle_streak", 0)
    runtime.setdefault("ambient_cooldowns", {})
    runtime.setdefault("recent_ambient_ids", [])
    runtime.setdefault("pending_interrupt", None)
    runtime.setdefault("subscription_state", {"last_polled_seq": 0})
    runtime.setdefault("ambient_metrics", {"emitted": 0, "suppressed": 0, "coalesced": 0})
    document["runtime_state"] = runtime
    return document


# What a campaign's creation produced and no turn reads, by kind, at every place v5 kept a copy (RQ-1.1). A v6
# document keeps none of them: the upgrade stores each once, outside the document (omnix_rpg_campaign_artifacts).
CREATION_ARTIFACT_PATHS: dict[str, tuple[tuple[str, str], ...]] = {
    "compiled_genesis": (
        ("setup_payload", "compiled_genesis"),
        ("state", "compiled_genesis_snapshot"),
        ("runtime_state", "compiled_genesis_snapshot"),
    ),
    "bootstrap_snapshot": (
        ("setup_payload", "bootstrap_snapshot"),
        ("state", "bootstrap_snapshot"),
        ("runtime_state", "bootstrap_snapshot"),
    ),
}


def creation_artifacts(document: Any) -> dict[str, dict[str, Any]]:
    """The creation artifacts a document carries, one per kind (the first copy found)."""
    found: dict[str, dict[str, Any]] = {}
    for kind, paths in CREATION_ARTIFACT_PATHS.items():
        for section, key in paths:
            value = _safe_dict(_safe_dict(document).get(section)).get(key)
            if isinstance(value, dict) and value:
                found[kind] = value
                break
    return found


def split_creation_artifacts(document: dict[str, Any]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """The document without its creation artifacts, and the artifacts (stored once, outside it)."""
    artifacts = creation_artifacts(document)
    for paths in CREATION_ARTIFACT_PATHS.values():
        for section, key in paths:
            holder = document.get(section)
            if isinstance(holder, dict) and key in holder:
                document[section] = {name: value for name, value in holder.items() if name != key}
    return document, artifacts


def _copper(purse: Any) -> int | None:
    if not isinstance(purse, dict):
        return None
    try:
        return int(purse.get("gold") or 0) * 100 + int(purse.get("silver") or 0) * 10 + int(purse.get("copper") or 0)
    except (TypeError, ValueError):
        return None


def _quantity(item: dict[str, Any]) -> int:
    try:
        return int(item.get("quantity", item.get("qty", 1)) or 0)
    except (TypeError, ValueError):
        return 0


def merge_inventories(document: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Make the sheet's inventory and every purse agree with the simulation's store; the differences found.

    The simulation's store (``player_state.inventory_state``) wins (owner decision Q-2). The purse it keeps
    is the one the turns write and the play screen shows, ``player_state.currency``; the store's own copy
    and the sheet's follow it. Before the first turn there is no store yet and nothing is merged.
    """
    simulation = _safe_dict(_sections.simulation_state_of(document))
    player_state = _safe_dict(_sections.player_state_of(simulation))
    store = _safe_dict(_sections.inventory_state_of(player_state))
    if not isinstance(store.get("items"), list):
        return document, []
    state = _safe_dict(document.get("state"))
    sheet = _safe_dict(state.get("player"))
    diffs: list[dict[str, Any]] = []

    sheet_items = [item for item in sheet.get("inventory") or () if isinstance(item, dict)]
    by_id = {str(item.get("item_id") or item.get("id") or item.get("name") or ""): item for item in sheet_items}
    projected = []
    for item in store["items"]:
        if not isinstance(item, dict):
            continue
        key = str(item.get("item_id") or item.get("id") or item.get("name") or "")
        previous = by_id.pop(key, None)
        quantity = _quantity(item)
        if previous is None:
            diffs.append({"field": "inventory", "item": str(item.get("name") or key), "sheet": 0, "simulation": quantity})
        elif _quantity(previous) != quantity:
            diffs.append({"field": "inventory", "item": str(item.get("name") or key),
                          "sheet": _quantity(previous), "simulation": quantity})
        public = dict(previous or {})
        public.update({name: value for name, value in item.items() if name != "qty"})
        public.setdefault("id", key)
        public.setdefault("type", item.get("category"))
        public["quantity"] = quantity
        projected.append(public)
    for key, item in by_id.items():
        diffs.append({"field": "inventory", "item": str(item.get("name") or key), "sheet": _quantity(item), "simulation": 0})
    if sheet or projected:
        sheet["inventory"] = projected

    purse = player_state.get("currency") if isinstance(player_state.get("currency"), dict) else store.get("currency")
    if isinstance(purse, dict):
        for name, holder in (("simulation_store", store), ("sheet", sheet), ("simulation", player_state)):
            if _copper(holder.get("currency")) != _copper(purse):
                diffs.append({"field": "purse", "copy": name, "was": _copper(holder.get("currency")), "now": _copper(purse)})
            holder["currency"] = dict(purse)

    player_state["inventory_state"] = store
    simulation["player_state"] = player_state
    document["simulation_state"] = simulation
    if sheet:
        state["player"] = sheet
        document["state"] = state
    return document, diffs


def stored_setup_payload(setup: Any) -> dict[str, Any]:
    """The setup as a v6 document keeps it: without the copy of the simulation the world step is handed."""
    stored = dict(setup) if isinstance(setup, dict) else {}
    metadata = stored.get("metadata")
    if isinstance(metadata, dict) and "simulation_state" in metadata:
        stored["metadata"] = {key: value for key, value in metadata.items() if key != "simulation_state"}
    return stored


def _to_v6_sections(document: dict[str, Any]) -> dict[str, Any]:
    """Version 6 (RQ-1.1): one inventory, no copies of creation artifacts, every campaign bound to a world.

    - The sheet's inventory and every purse are made to agree with the simulation's store
      (``merge_inventories``).
    - The simulation's copy inside ``setup_payload.metadata`` (refreshed before each world step and saved with
      the session) is dropped: the step is handed the current simulation each time.
    - The compiled genesis and bootstrap snapshot leave the document where it is stored, not here: saving
      and the upgrade turn store each once outside it (``split_creation_artifacts``), so an upcast in memory
      loses nothing.
    - A campaign with no published world is bound to the starter town or the demo (``state.world_binding``);
      version 7 binds the starter town's to the starter world.
    """
    document, _ = merge_inventories(document)
    document["setup_payload"] = stored_setup_payload(document.get("setup_payload"))
    state = _safe_dict(document.get("state"))
    binding = _safe_dict(state.get("world_binding"))
    if not binding.get("world_id") and not binding.get("kind"):
        from app.apps.rpg.genesis.worlds.builtin_worlds import LEGACY_DEMO_PRESET_ID

        manifest = _safe_dict(document.get("manifest"))
        demo = LEGACY_DEMO_PRESET_ID in (manifest.get("created_from_preset"), manifest.get("source_template_id"))
        state["world_binding"] = {"kind": "demo" if demo else "starter"}
        document["state"] = state
    return document


def _to_v7_starter_world(document: dict[str, Any]) -> dict[str, Any]:
    """Version 7 (RQ-2.8): a campaign of the starter town plays from the starter world, The Market Road (its ids
    rewritten to the world's, its world model attached; ``genesis/worlds/builtin_worlds.py``)."""
    from app.apps.rpg.genesis.worlds.builtin_worlds import bind_to_starter_world

    return bind_to_starter_world(document)


def _to_v8_one_gear_record(document: dict[str, Any]) -> dict[str, Any]:
    """Version 8 (RQ-2.4): the hero's gear and pack in the one store (``foundation/state/gear.py``)."""
    from app.apps.rpg.foundation.state.gear import gather_gear

    return gather_gear(document)


def _to_v9_given_once(document: dict[str, Any]) -> dict[str, Any]:
    """Version 9 (RQ-1.5): what every load used to add when it was missing, added once: the environment's seed state
    (``upgrades/environment_seed.py``) and a published opening's quest and first actions
    (``upgrades/opening_progress.py``). A current document loads as stored."""
    from app.apps.rpg.session.upgrades.environment_seed import ensure_session_environment_seed_state
    from app.apps.rpg.session.upgrades.opening_progress import ensure_published_opening_progress

    return ensure_published_opening_progress(ensure_session_environment_seed_state(document))


def _to_v10_as_a_turn_reads_it(document: dict[str, Any]) -> dict[str, Any]:
    """Version 10 (RQ-1.5): what each turn's load used to do, done once: the hero's simulation record filled from the
    sheet (``upgrades/hero_record.py``), and narrations still pending from before WP-5.6 retired, which every load used
    to queue again (``upgrades/legacy_narration.py``)."""
    from app.apps.rpg.session.upgrades.hero_record import hydrate_hero
    from app.apps.rpg.session.upgrades.legacy_narration import retire_pending_narration

    return retire_pending_narration(hydrate_hero(document))


def _to_v11_secrets_kept(document: dict[str, Any]) -> dict[str, Any]:
    """Version 11 (the ninth review): the world model without a sentence of any secret its canon holds, which a world
    written as lore kept in its people's and places' descriptions (``upgrades/hidden_truths.py``)."""
    from app.apps.rpg.session.upgrades.hidden_truths import keep_secrets_to_themselves

    return keep_secrets_to_themselves(document)


def _to_v12_what_the_hero_knows(document: dict[str, Any]) -> dict[str, Any]:
    """Version 12 (evolution roadmap EV-1 and EV-2, phase 1's one version): the record of what the hero knows, seeded
    from what the campaign already kept (``rules/hero_knowledge.seeded_record``), and the world's facts and group
    standings, empty. EV-2's fields of a fight (a fighter's ``phase``, ``guards``, ``flanking``, ``no_escape``,
    ``resists`` and ``recovers``, and the bosses ``left``) are new in this version's combat state; a fight from before
    has none, and reads each as its default (no phase, no guard, an escape, a foe that regains all it lost)."""
    from app.apps.rpg.rules.hero_knowledge import seeded_record

    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        simulation.setdefault("hero_knowledge", seeded_record(simulation))
        simulation.setdefault("world_facts", {})
        simulation.setdefault("group_standing", {})
    return document


def _to_v13_directed(document: dict[str, Any]) -> dict[str, Any]:
    """Version 13 (evolution roadmap EV-0, part 1): the game master's bookkeeping, begun at the campaign's present
    turn (so a campaign upgraded is not taken for a stalled one), with no wishes noted yet."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        turns = int(_safe_dict(document.get("state")).get("turn_count") or 0)
        simulation.setdefault("direction", {"last_event_turn": turns, "events": {}, "complications": {}, "wishes": []})
    return document


def _to_v14_goals_and_word(document: dict[str, Any]) -> dict[str, Any]:
    """Version 14 (evolution roadmap EV-4): the beats each person has reached toward their goals, none yet; and the
    rumours going about in their new shape (``rules/rumours.py``: a place, its line, heard or not). Nothing on the
    pipeline read ``active_rumors`` before, so an entry of any older shape is not word the hero could hear: dropped."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        if not isinstance(simulation.get("npc_goal_state"), dict):
            simulation["npc_goal_state"] = {}
        simulation["active_rumors"] = [row for row in _sections.active_rumors_of(simulation) or ()
                                       if isinstance(row, dict) and row.get("rumour_id") and row.get("place_id")]
    return document


def _to_v15_lore_layer(document: dict[str, Any]) -> dict[str, Any]:
    """Version 15 (evolution roadmap EV-0, part 2): the campaign's lore layer, what the game master invents, empty."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get("lore_layer"), dict):
        simulation["lore_layer"] = {"entries": {}}
    return document


def _to_v16_areas(document: dict[str, Any]) -> dict[str, Any]:
    """Version 16 (evolution roadmap EV-10): what each larger area has had filled in, and what exploring has found
    and cleared, none of it yet."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        if not isinstance(simulation.get("area_detail"), dict):
            simulation["area_detail"] = {}
        if not isinstance(simulation.get("exploration"), dict):
            simulation["exploration"] = {"found": [], "cleared": {}}
    return document


def _to_v17_tiers(document: dict[str, Any]) -> dict[str, Any]:
    """Version 17 (evolution roadmap EV-5): each piece of gear the hero carries has its tier, none improved yet."""
    player = _sections.player_state_of(_sections.simulation_state_of(document))
    items = _sections.inventory_state_of(player)
    for row in (items.get("items") if isinstance(items, dict) else None) or ():
        if isinstance(row, dict) and isinstance(row.get("equipment"), dict):
            row.setdefault("tier", 0)
    return document


def _to_v18_story_quests(document: dict[str, Any]) -> dict[str, Any]:
    """Version 18 (docs/rpg/design/dynamic-quests.md): the game master's leads and the day's new stories, none yet;
    every quest in the log, both copies, not archived. A quest's new statuses, its story fields and a knowledge
    entry's ``hook`` are only ever written by new changes, so an older campaign holds none of them."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        direction = simulation.get("direction")
        if isinstance(direction, dict):
            direction.setdefault("leads", {})
            direction.setdefault("stories", {})
        quest_state = _sections.quest_state_of(simulation)
        for rows in ((quest_state.get("quests") if isinstance(quest_state, dict) else None),
                     _safe_dict(document.get("state")).get("quests")):
            for row in rows if isinstance(rows, list) else ():
                if isinstance(row, dict):
                    row.setdefault("archived", False)
    return document


def _to_v19_population(document: dict[str, Any]) -> dict[str, Any]:
    """Version 19 (docs/rpg/design/population.md): the towns whose made people the campaign folded in, none yet. A
    person's light mark and a unit's record are only ever written by new changes, so an older campaign holds none."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(simulation.get("population"), dict):
        simulation["population"] = {}
    return document


def _to_v20_growth_trees(document: dict[str, Any]) -> dict[str, Any]:
    """Version 20 (docs/rpg/design/ability-trees.md): the hero on a tree of paths and ranked skills, with points in
    place of the level's choice (``upgrades/growth_trees.py``)."""
    from app.apps.rpg.session.upgrades.growth_trees import upgrade_growth_trees

    return upgrade_growth_trees(document)


def _to_v21_settings(document: dict[str, Any]) -> dict[str, Any]:
    """Version 21 (docs/rpg/design/settings.md): the campaign's settings, from the New Game wizard's choices it kept
    (``state.mechanics.setup_effects``: difficulty, economy, combat lethality, world activity), which no rule read
    before; a campaign that kept none starts at the defaults, the game as it played."""
    from app.apps.rpg.rules.contracts import settings_preset as preset

    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    rules = simulation.get("campaign_rules")
    rules = rules if isinstance(rules, dict) else {}
    if isinstance(rules.get("settings"), dict):
        return document
    chosen = _safe_dict(_safe_dict(_safe_dict(document.get("state")).get("mechanics")).get("setup_effects"))
    rules["settings"] = preset(
        difficulty=str(_safe_dict(chosen.get("difficulty")).get("label") or "normal").lower(),
        economy=str(_safe_dict(chosen.get("economy")).get("pressure") or "normal"),
        lethality=str(_safe_dict(chosen.get("combat_lethality")).get("lethality") or "normal"),
        world_activity=str(_safe_dict(chosen.get("world_activity")).get("mode") or "standard"))
    simulation["campaign_rules"] = rules
    return document


def _to_v22_directions(document: dict[str, Any]) -> dict[str, Any]:
    """Version 22 (docs/rpg/design/game-master-directions.md): the directions the player gives the game master, kept in
    its bookkeeping; none yet."""
    simulation = _sections.simulation_state_of(document)
    direction = simulation.get("direction") if isinstance(simulation, dict) else None
    if isinstance(direction, dict):
        direction.setdefault("directions", [])
    return document


def _to_v23_backstory(document: dict[str, Any]) -> dict[str, Any]:
    """Version 23 (Q-61): the hero's sheet keeps the player's own words about them; a hero made before has none."""
    sheet = _safe_dict(document.get("state")).get("player")
    if isinstance(sheet, dict):
        sheet.setdefault("backstory", "")
    return document


def _to_v24_people_memory(document: dict[str, Any]) -> dict[str, Any]:
    """Version 24 (docs/rpg/design/memory.md): what each of the world's people remembers of the hero, nothing yet. A
    memory is only ever written by a turn's ``MemoryNoted``, so an older campaign holds none."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(_sections.people_memory_of(simulation), dict):
        simulation["people_memory"] = {}
    return document


def _to_v25_needs(document: dict[str, Any]) -> dict[str, Any]:
    """Version 25 (docs/rpg/design/needs.md): needs by the hour, going without, food and water
    (``upgrades/needs.py``)."""
    from app.apps.rpg.session.upgrades.needs import upgrade_needs

    return upgrade_needs(document)


def _to_v26_wayside(document: dict[str, Any]) -> dict[str, Any]:
    """Version 26 (docs/rpg/design/encounters.md, Q-86 to Q-90): wayside encounters, none dealt or met yet. A region's
    deck and an encounter are only ever written by new changes, so an older campaign holds none; its settings read the
    new kinds at their defaults."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(_sections.wayside_of(simulation), dict):
        simulation["wayside"] = {}
    return document


def _to_v27_arc(document: dict[str, Any]) -> dict[str, Any]:
    """Version 27 (docs/rpg/design/main-story.md, Q-91 to Q-122): story threads, none begun. A running campaign gets
    no main story (Q-101); its stories may still grow side threads (Q-112)."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict) and not isinstance(_sections.arc_of(simulation), dict):
        simulation["arc"] = {"threads": [], "candidates": []}
    return document


def _to_v28_hero_name(document: dict[str, Any]) -> dict[str, Any]:
    """Version 28 (Q-128): who has heard the hero's name. A person knows it once they hear it; in an older campaign,
    everyone the hero has already talked with, or who remembers them, keeps knowing it (owner 2026-12-08), so no one
    forgets the hero mid-campaign."""
    simulation = _sections.simulation_state_of(document)
    if not isinstance(simulation, dict):
        return document
    dialogue = _sections.dialogue_of(simulation)
    if not isinstance(dialogue, dict):
        dialogue = simulation["dialogue"] = {}
    if isinstance(dialogue.get("knows_hero_name"), list):
        return document
    talked = [str(npc_id) for npc_id, rows in _safe_dict(dialogue.get("exchanges")).items() if rows]
    remembering = [str(npc_id) for npc_id, rows in _safe_dict(_sections.people_memory_of(simulation)).items() if rows]
    dialogue["knows_hero_name"] = sorted(set(talked) | set(remembering))
    return document


def _to_v29_real_people(document: dict[str, Any]) -> dict[str, Any]:
    """Version 29 (docs/rpg/design/real-people.md, Q-131 to Q-143): people's profiles, what they ask of the hero, how
    the hero's manner landed and threats answered, all empty. Nothing else changes: no profile, no ask, no quest step
    completed or reopened; a running campaign's quests carry no marks, so its steps complete as before, and its
    people get profiles as they are next present."""
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        for key in ("npc_profiles", "npc_asks", "npc_manner", "npc_threats"):
            if not isinstance(simulation.get(key), dict):
                simulation[key] = {}
    return document


def _to_v30_scene_prose(document: dict[str, Any]) -> dict[str, Any]:
    """Version 30 (docs/rpg/design/scene-prose.md, Q-149): a turn may now hold a person's answer as one scene, its
    quotes' places (``visible_response.voices``), its words as a message shown inside it (``in_scene``) and its
    canonical block's ``scene``, ``quotes`` and ``words``. Nothing older changes: a turn told before keeps its
    narrator action and its spoken line apart, and every reader takes both."""
    return document


def _to_v31_party_joining(document: dict[str, Any]) -> dict[str, Any]:
    """Version 31 (docs/rpg/design/party.md, step 1): members have a kind (companion or hireling), a wage, the quest
    they joined for and when; every member a campaign has becomes a companion, and a member row's own trust moves to
    the relation row (``upgrades/party_joining.py``)."""
    from app.apps.rpg.session.upgrades.party_joining import upgrade_party_joining

    return upgrade_party_joining(document)


def _to_v32_party_bond(document: dict[str, Any]) -> dict[str, Any]:
    """Version 32 (docs/rpg/design/party.md, step 2): a member's bond flags (no warning, no offer) and each relation
    row's trust history, empty (``upgrades/party_bond.py``)."""
    from app.apps.rpg.session.upgrades.party_bond import upgrade_party_bond

    return upgrade_party_bond(document)


def _to_v36_party_voice(document: dict[str, Any]) -> dict[str, Any]:
    """Version 36 (docs/rpg/design/party.md, step 5): each pair of members has its regard, from their leanings
    (``upgrades/party_voice.py``)."""
    from app.apps.rpg.session.upgrades.party_voice import upgrade_party_voice

    return upgrade_party_voice(document)


def _to_v37_romance(document: dict[str, Any]) -> dict[str, Any]:
    """Version 37 (docs/rpg/design/party.md, step 8): every relation row has affection 0 and no romance
    (``upgrades/romance.py``)."""
    from app.apps.rpg.session.upgrades.romance import upgrade_romance

    return upgrade_romance(document)


def _to_v35_fight_distance(document: dict[str, Any]) -> dict[str, Any]:
    """Version 35 (docs/rpg/design/combat.md, part 3): an open fight's foes stand beside every party member standing
    (``upgrades/fight_distance.py``)."""
    from app.apps.rpg.session.upgrades.fight_distance import upgrade_fight_distance

    return upgrade_fight_distance(document)


def _to_v34_party_growth(document: dict[str, Any]) -> dict[str, Any]:
    """Version 34 (docs/rpg/design/party.md, step 4): each member has a level, the hero's less one
    (``upgrades/party_growth.py``)."""
    from app.apps.rpg.session.upgrades.party_growth import upgrade_party_growth

    return upgrade_party_growth(document)


def _to_v33_party_road(document: dict[str, Any]) -> dict[str, Any]:
    """Version 33 (docs/rpg/design/party.md, step 3): the party's size is a setting, ``party_size``; ``max_size``
    moves into the settings when it differs from 3, and is dropped (``upgrades/party_road.py``)."""
    from app.apps.rpg.session.upgrades.party_road import upgrade_party_road

    return upgrade_party_road(document)


def _to_v38_habitats(document: dict[str, Any]) -> dict[str, Any]:
    """Version 38 (docs/rpg/design/enemies.md, step 1): each creature definition's habitats, regions and unique mark,
    and the ground of the places the game master invented (``session/upgrades/habitats.py``)."""
    from app.apps.rpg.session.upgrades.habitats import upgrade_habitats

    return upgrade_habitats(document)


def _to_v39_site_ecology(document: dict[str, Any]) -> dict[str, Any]:
    """Version 39 (docs/rpg/design/enemies.md, step 2): each creature definition's encounter weight, company and
    companions; invented sites' kinds (``session/upgrades/site_ecology.py``). Built rooms keep their creature."""
    from app.apps.rpg.session.upgrades.site_ecology import upgrade_site_ecology

    return upgrade_site_ecology(document)


def _to_v40_levels(document: dict[str, Any]) -> dict[str, Any]:
    """Version 40 (docs/rpg/design/enemies.md, step 3): each creature definition's kind, archetype and levels, its
    kind's habitats where it named none, and each region's danger band (``session/upgrades/levels.py``)."""
    from app.apps.rpg.session.upgrades.levels import upgrade_levels

    return upgrade_levels(document)


def _to_v41_ranks(document: dict[str, Any]) -> dict[str, Any]:
    """Version 41 (docs/rpg/design/enemies.md, step 4): an open fight's creatures are normal, with no affixes; the
    record of the world's creatures starts empty (``session/upgrades/ranks.py``)."""
    from app.apps.rpg.session.upgrades.ranks import upgrade_ranks

    return upgrade_ranks(document)


def _to_v42_loot(document: dict[str, Any]) -> dict[str, Any]:
    """Version 42 (docs/rpg/design/enemies.md, step 5): each creature's drop definitions beside the world's items, an
    empty bestiary and no calm region (``session/upgrades/loot.py``)."""
    from app.apps.rpg.session.upgrades.loot import upgrade_loot

    return upgrade_loot(document)


def _to_v43_gear(document: dict[str, Any]) -> dict[str, Any]:
    """Version 43 (docs/rpg/design/gear-and-items.md, phase 1): every item a definition's instance, with its snapshot
    and id; the world model's definitions and items' kinds; ``uniques_made`` (``session/upgrades/gear.py``)."""
    from app.apps.rpg.session.upgrades.gear import upgrade_gear

    return upgrade_gear(document)


def _to_v44_effect_amounts(document: dict[str, Any]) -> dict[str, Any]:
    """Version 44 (docs/rpg/design/gear-and-items.md, phase 3): a stored timed effect may carry an ``amount`` (a
    boost's); every stored effect row is kept as ``kind``, ``expires_at`` and, when it has one, ``amount``."""
    from app.apps.rpg.session.upgrades.gear import upgrade_effect_amounts

    return upgrade_effect_amounts(document)


def _to_v45_world_economy(document: dict[str, Any]) -> dict[str, Any]:
    """Version 45 (docs/rpg/design/world-economy.md, phase 2): the world's economy, derived from its world model:
    ``world_model.economy``, the derived goods, carriers, market stalls and animal sellers, and
    ``simulation_state.world_economy`` (``session/upgrades/world_economy.py``)."""
    from app.apps.rpg.session.upgrades.world_economy import upgrade_world_economy

    return upgrade_world_economy(document)


def _to_v46_law(document: dict[str, Any]) -> dict[str, Any]:
    """Version 46 (docs/rpg/design/crime-and-law.md, phase 1): the law's own record, ``simulation_state.law``, with the
    economy's law records moved in; the bundles' watch rows for running campaigns of them; routine steps' ``state``
    (``session/upgrades/law.py``)."""
    from app.apps.rpg.session.upgrades.law import upgrade_law

    return upgrade_law(document)


def _to_v47_weather_skies(document: dict[str, Any]) -> dict[str, Any]:
    """Version 47 (docs/rpg/design/weather-and-seasons.md, 2.2): the environment's one weather front and memory
    become the regions' skies, each a continuous timeline anchored at the upgrade's minute
    (``session/upgrades/weather_skies.py``)."""
    from app.apps.rpg.session.upgrades.weather_skies import upgrade_weather_skies

    return upgrade_weather_skies(document)


def _to_v49_travel_modes(document: dict[str, Any]) -> dict[str, Any]:
    """Version 49 (docs/rpg/design/travel-modes.md, section 14): spots on a road named by their route, and the
    world's rides, eras and lines resolved into the campaign (``session/upgrades/travel_modes.py``). Version 48 is
    the brokers' (``_to_v48_brokers``)."""
    from app.apps.rpg.session.upgrades.travel_modes import upgrade_travel_modes

    return upgrade_travel_modes(document)


def _to_v48_brokers(document: dict[str, Any]) -> dict[str, Any]:
    """Version 48 (docs/rpg/design/guilds-and-fixers.md, section 15): the ``brokers`` section, and the world's brokers
    for running campaigns, its bundle's or its genre's default (``session/upgrades/brokers.py``)."""
    from app.apps.rpg.session.upgrades.brokers import upgrade_brokers

    return upgrade_brokers(document)


def _to_v50_day_scheduler(document: dict[str, Any]) -> dict[str, Any]:
    """Version 50 (docs/rpg/design/politics.md, section 10): the world's day scheduler's marks, ``day_turned`` and the
    causal runtime's hour (``session/upgrades/day_scheduler.py``)."""
    from app.apps.rpg.session.upgrades.day_scheduler import upgrade_day_scheduler

    return upgrade_day_scheduler(document)


def _to_v51_family(document: dict[str, Any]) -> dict[str, Any]:
    """Version 51 (docs/rpg/design/family.md, build step 1): the ``family`` section, saves already committed given
    their tie or a grandfathered conflict, and children found by their words taken out of harm
    (``session/upgrades/family.py``)."""
    from app.apps.rpg.session.upgrades.family import upgrade_family

    return upgrade_family(document)


def _to_v52_ambient_talk(document: dict[str, Any]) -> dict[str, Any]:
    """Version 52 (docs/rpg/design/ambient-talk.md, section 14): the ``ambient_talk`` section, empty; no setting is
    written (``session/upgrades/ambient_talk.py``)."""
    from app.apps.rpg.session.upgrades.ambient_talk import upgrade_ambient_talk

    return upgrade_ambient_talk(document)


def _to_v53_word(document: dict[str, Any]) -> dict[str, Any]:
    """Version 53 (docs/rpg/design/news-and-reputation.md, section 15): the ``word`` section, the rumours moved into
    it, and crime's notice for the open cases (``session/upgrades/word.py``)."""
    from app.apps.rpg.session.upgrades.word import upgrade_word

    return upgrade_word(document)


def _to_v54_talked_round(document: dict[str, Any]) -> dict[str, Any]:
    """Version 54 (docs/rpg/design/family.md, section 6): ``family.talked_round``, empty: a spouse talked round about
    their house's war isn't asked again while it lasts (``session/upgrades/talked_round.py``)."""
    from app.apps.rpg.session.upgrades.talked_round import upgrade_talked_round

    return upgrade_talked_round(document)


def _to_v55_world_lives(document: dict[str, Any]) -> dict[str, Any]:
    """Version 55 (docs/rpg/design/living-world.md, section 11): ``family.lives``, empty; World lives reads Off for
    an upgraded campaign (``session/upgrades/world_lives.py``)."""
    from app.apps.rpg.session.upgrades.world_lives import upgrade_world_lives

    return upgrade_world_lives(document)


def _to_v56_belief(document: dict[str, Any]) -> dict[str, Any]:
    """Version 56 (docs/rpg/design/belief-and-culture.md, section 15): the ``belief`` section, empty; Customs and
    faith reads Light for an upgraded campaign (``session/upgrades/belief.py``)."""
    from app.apps.rpg.session.upgrades.belief import upgrade_belief

    return upgrade_belief(document)


def _to_v57_pacing(document: dict[str, Any]) -> dict[str, Any]:
    """Version 57 (docs/rpg/design/takes-inspector-pacing-settings.md, part 3): the direction section's run of idle
    turns, starting at none; no peak is kept (``session/upgrades/pacing.py``)."""
    from app.apps.rpg.session.upgrades.pacing import upgrade_pacing

    return upgrade_pacing(document)


def _to_v58_played_turns(document: dict[str, Any]) -> dict[str, Any]:
    """Version 58 (docs/rpg/design/action-points.md, section 7): ``state.played_turns``, at the turns counted so far, so
    every cooldown and the story's pace stand (``session/upgrades/played_turns.py``)."""
    from app.apps.rpg.session.upgrades.played_turns import upgrade_played_turns

    return upgrade_played_turns(document)


def _to_v59_combat_turns(document: dict[str, Any]) -> dict[str, Any]:
    """Version 59 (docs/rpg/design/edge-reactions-and-sustain.md, 6; action-points.md, 7): what an open fight keeps of
    its turns (``session/upgrades/combat_turns.py``)."""
    from app.apps.rpg.session.upgrades.combat_turns import upgrade_combat_turns

    return upgrade_combat_turns(document)


def _to_v60_ammunition(document: dict[str, Any]) -> dict[str, Any]:
    """Version 60 (docs/rpg/design/ammunition.md, 9): shots in the pack and at the stalls
    (``session/upgrades/ammunition.py``)."""
    from app.apps.rpg.session.upgrades.ammunition import upgrade_ammunition

    return merge_inventories(upgrade_ammunition(document))[0]  # the sheet lists what the store now holds


def _to_v61_small_talk(document: dict[str, Any]) -> dict[str, Any]:
    """Version 61 (docs/rpg/design/npc-chatter.md, 6): an exchange, and its interaction, may be marked as small talk the
    hero joined. Nothing to give an older document, whose every exchange was ordinary talk: the version alone keeps an
    older Omnix from reading marked talk as established."""
    return document


def _to_v62_undertakings(document: dict[str, Any]) -> dict[str, Any]:
    """Version 62 (docs/rpg/design/undertakings.md, section 14): the record of work taken since, empty
    (``session/upgrades/undertakings.py``)."""
    from app.apps.rpg.session.upgrades.undertakings import upgrade_undertakings

    return upgrade_undertakings(document)


def _to_v63_others(document: dict[str, Any]) -> dict[str, Any]:
    """Version 63 (docs/rpg/design/undertakings.md, section 7): the law section's record of other people's acts,
    empty (``session/upgrades/undertakings.py``)."""
    from app.apps.rpg.session.upgrades.undertakings import upgrade_others

    return upgrade_others(document)


def _to_v64_known(document: dict[str, Any]) -> dict[str, Any]:
    """Version 64 (docs/rpg/design/undertakings.md, section 8): what the hero knows of the world's undertakings, empty
    (``session/upgrades/undertakings.py``)."""
    from app.apps.rpg.session.upgrades.undertakings import upgrade_known

    return upgrade_known(document)


def _to_v65_social(document: dict[str, Any]) -> dict[str, Any]:
    """Version 65 (docs/rpg/design/social-life.md, section 11): the world's people with each other, empty
    (``session/upgrades/social.py``)."""
    from app.apps.rpg.session.upgrades.social import upgrade_social

    return upgrade_social(document)


def _to_v66_aspirations(document: dict[str, Any]) -> dict[str, Any]:
    """Version 66 (docs/rpg/design/npc-lives.md, section 10): what the world's people want from life, empty
    (``session/upgrades/aspirations.py``)."""
    from app.apps.rpg.session.upgrades.aspirations import upgrade_aspirations

    return upgrade_aspirations(document)


def _to_v67_homes(document: dict[str, Any]) -> dict[str, Any]:
    """Version 67 (docs/rpg/design/lives-that-change.md, section 3): where people live now and the goods they hold,
    empty (``session/upgrades/homes.py``)."""
    from app.apps.rpg.session.upgrades.homes import upgrade_homes

    return upgrade_homes(document)


def _to_v68_conduct(document: dict[str, Any]) -> dict[str, Any]:
    """Version 68 (docs/rpg/design/conduct-and-character.md, section 8): the hero's conduct, in the middle and
    counting from today (``session/upgrades/conduct.py``)."""
    from app.apps.rpg.session.upgrades.conduct import upgrade_conduct

    return upgrade_conduct(document)


def _to_v69_later_facts(document: dict[str, Any]) -> dict[str, Any]:
    """Version 69 (docs/rpg/design/delayed-consequences.md, section 7): the facts that wait for their day, empty
    (``session/upgrades/later_facts.py``)."""
    from app.apps.rpg.session.upgrades.later_facts import upgrade_later_facts

    return upgrade_later_facts(document)


def _to_v70_health(document: dict[str, Any]) -> dict[str, Any]:
    """Version 70 (docs/rpg/design/disease-and-medicine.md, section 10): outbreaks and the world's people's illnesses,
    empty, and medicine to be bought at the settlements' stalls (``session/upgrades/health.py``)."""
    from app.apps.rpg.session.upgrades.health import upgrade_health

    return upgrade_health(document)


def _to_v71_deep_quests(document: dict[str, Any]) -> dict[str, Any]:
    """Version 71 (docs/rpg/design/deep-quests.md, section 8): a quest's row may carry layers, a place spots, and a thing
    the key of what is in it. A campaign keeps the quests it has (Q-829): the version alone keeps an older Omnix from
    playing a quest it would finish by a visit."""
    return document


def _to_v72_intrigue(document: dict[str, Any]) -> dict[str, Any]:
    """Version 72 (docs/rpg/design/stealth-and-intrigue.md, section 16): the plain hood on the stalls that may sell it
    (``session/upgrades/intrigue.py``)."""
    from app.apps.rpg.session.upgrades.intrigue import upgrade_intrigue

    return upgrade_intrigue(document)


def _to_v73_trades(document: dict[str, Any]) -> dict[str, Any]:
    """Version 73 (docs/rpg/design/professions.md, section 10.1): the hero's trades (``session/upgrades/trades.py``)."""
    from app.apps.rpg.session.upgrades.trades import upgrade_trades

    return upgrade_trades(document)


# (target version, upcaster), in order. Version 5 marks the interaction
# timeline, which the normalization below keeps for every version.
UPCASTERS: tuple[tuple[int, Callable[[dict[str, Any]], dict[str, Any]]], ...] = (
    (4, _to_v4_ambient_runtime),
    (6, _to_v6_sections),
    (7, _to_v7_starter_world),
    (8, _to_v8_one_gear_record),
    (9, _to_v9_given_once),
    (10, _to_v10_as_a_turn_reads_it),
    (11, _to_v11_secrets_kept),
    (12, _to_v12_what_the_hero_knows),
    (13, _to_v13_directed),
    (14, _to_v14_goals_and_word),
    (15, _to_v15_lore_layer),
    (16, _to_v16_areas),
    (17, _to_v17_tiers),
    (18, _to_v18_story_quests),
    (19, _to_v19_population),
    (20, _to_v20_growth_trees),
    (21, _to_v21_settings),
    (22, _to_v22_directions),
    (23, _to_v23_backstory),
    (24, _to_v24_people_memory),
    (25, _to_v25_needs),
    (26, _to_v26_wayside),
    (27, _to_v27_arc),
    (28, _to_v28_hero_name),
    (29, _to_v29_real_people),
    (30, _to_v30_scene_prose),
    (31, _to_v31_party_joining),
    (32, _to_v32_party_bond),
    (33, _to_v33_party_road),
    (34, _to_v34_party_growth),
    (35, _to_v35_fight_distance),
    (36, _to_v36_party_voice),
    (37, _to_v37_romance),
    (38, _to_v38_habitats),
    (39, _to_v39_site_ecology),
    (40, _to_v40_levels),
    (41, _to_v41_ranks),
    (42, _to_v42_loot),
    (43, _to_v43_gear),
    (44, _to_v44_effect_amounts),
    (45, _to_v45_world_economy),
    (46, _to_v46_law),
    (47, _to_v47_weather_skies),
    (48, _to_v48_brokers),
    (49, _to_v49_travel_modes),
    (50, _to_v50_day_scheduler),
    (51, _to_v51_family),
    (52, _to_v52_ambient_talk),
    (53, _to_v53_word),
    (54, _to_v54_talked_round),
    (55, _to_v55_world_lives),
    (56, _to_v56_belief),
    (57, _to_v57_pacing),
    (58, _to_v58_played_turns),
    (59, _to_v59_combat_turns),
    (60, _to_v60_ammunition),
    (61, _to_v61_small_talk),
    (62, _to_v62_undertakings),
    (63, _to_v63_others),
    (64, _to_v64_known),
    (65, _to_v65_social),
    (66, _to_v66_aspirations),
    (67, _to_v67_homes),
    (68, _to_v68_conduct),
    (69, _to_v69_later_facts),
    (70, _to_v70_health),
    (71, _to_v71_deep_quests),
    (72, _to_v72_intrigue),
    (73, _to_v73_trades),
)


def _normalize(document: dict[str, Any]) -> dict[str, Any]:
    """What every load guarantees whatever the version: ids, state sections, the interaction timeline."""
    from app.apps.rpg.session.upgrades.interaction_timeline import migrate_legacy_interactions

    manifest = _safe_dict(document.get("manifest"))
    if not manifest.get("id"):
        manifest["id"] = str(manifest.get("session_id") or "session:unknown")
    if not manifest.get("session_id") and manifest.get("id") != "session:unknown":
        manifest["session_id"] = manifest.get("id")
    document["manifest"] = manifest
    simulation = _safe_dict(_sections.simulation_state_of(document))
    simulation["presentation_state"] = _safe_dict(simulation.get("presentation_state"))
    simulation["memory_state"] = _safe_dict(simulation.get("memory_state"))
    document["simulation_state"] = simulation
    document["runtime_state"] = _safe_dict(_sections.runtime_state_of(document))
    return migrate_legacy_interactions(document)


def upcast_campaign_document(document: Any) -> dict[str, Any]:
    """``document`` in the current shape, envelope validated (``pydantic.ValidationError`` if it cannot be).

    A document newer than this code raises ``NewerCampaignDocumentError``.
    """
    upcast = _safe_dict(document)
    version = schema_version(upcast)
    if version > CURRENT_SCHEMA_VERSION:
        raise NewerCampaignDocumentError(version)
    for target, upcaster in UPCASTERS:
        if version < target:
            upcast = upcaster(upcast)
            version = target
    upcast = _normalize(upcast)
    manifest = _safe_dict(upcast.get("manifest"))
    manifest["schema_version"] = CURRENT_SCHEMA_VERSION
    upcast["manifest"] = manifest
    CampaignState.model_validate(upcast)
    return upcast


def load_campaign_save_package(package: Any) -> dict[str, Any] | None:
    """The campaign document a save package carries (format 8), in the current shape; None when it has none.

    A document newer than this Omnix is refused (``NewerCampaignDocumentError``, RQ-1.7).
    """
    from app.apps.rpg.foundation.persistence.package_loader import campaign_document_from_package

    document = campaign_document_from_package(_safe_dict(package))
    return upcast_campaign_document(document) if document is not None else None


def upcast_if_outdated(document: dict[str, Any]) -> dict[str, Any]:
    """A stored document upcast only when it predates the current version; current documents load as stored.

    A newer document is refused (``NewerCampaignDocumentError``), never read as stored.
    """
    version = schema_version(document)
    if version > CURRENT_SCHEMA_VERSION:
        raise NewerCampaignDocumentError(version)
    if version == CURRENT_SCHEMA_VERSION:
        return document
    return upcast_campaign_document(document)


__all__ = [
    "CREATION_ARTIFACT_PATHS", "CURRENT_SCHEMA_VERSION", "CampaignManifest", "CampaignState",
    "NewerCampaignDocumentError", "UPCASTERS", "creation_artifacts", "load_campaign_save_package", "merge_inventories",
    "schema_version", "split_creation_artifacts", "stored_setup_payload", "upcast_campaign_document",
    "upcast_if_outdated",
]

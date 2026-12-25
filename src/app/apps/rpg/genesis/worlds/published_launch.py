"""Fast deterministic campaign launch from certified world releases."""
from __future__ import annotations

import json
import logging
from copy import deepcopy
from typing import TYPE_CHECKING, Any, Callable, Mapping

from app.security.tenant_context import current_tenant
from app.apps.rpg.foundation.persistence.rpg_campaign_bible_repository import campaign_bible_hash
from app.persistence.unit_of_work import unit_of_work

from app.apps.rpg.rules.player.growth import generic_tree, has_path, seat_state, world_tree

from .author_stories import fold_author_stories
from .lifecycle_service import require_scenario_writable
from .postgres_service import load_published_resources, load_release_definitions
from .progressive_materialization_job_service import (
    schedule_campaign_predictive_materialization,
)
from .published_canon_projection import project_published_canon
from .published_world_setup import withheld_seeds
from .semantic_validation import (
    initialize_starting_map_snapshot,
    validate_scenario_against_release,
)
from .service import resolve_campaign_binding
from .published_opening_state import (
    _apply_published_opening_state, _politics as _politics, _record, opening_climate as opening_climate, opening_creeds,
)

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from app.apps.rpg.genesis.contracts import CampaignSessions
_BIBLE_PROJECTION_KEYS = (
    "documents",
    "entities",
    "facts",
    "retrieval_cards",
    "relationships",
    "knowledge_rules",
    "mechanics_catalog",
    "story_threads",
    "indexes",
    "discovery_state",
)


def _attach_published_canon(
    session: dict[str, Any],
    canon: Mapping[str, Any],
    *,
    campaign_id: str,
    topology: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Attach immutable world canon as the new campaign's initial Bible."""

    bible = project_published_canon(
        canon,
        campaign_id=campaign_id,
        canon_revision=int(canon.get("canon_revision") or 1),
        topology=topology,
    )
    revision = int(bible.get("canon_revision") or 1)
    digest = campaign_bible_hash(bible)
    projection = {
        key: deepcopy(
            bible.get(
                key,
                {}
                if key in {
                    "entities",
                    "indexes",
                    "discovery_state",
                    "mechanics_catalog",
                }
                else [],
            )
        )
        for key in _BIBLE_PROJECTION_KEYS
    }
    projection.update(
        {
            "schema_version": str(bible.get("schema_version") or "rpg_campaign_bible_v2"),
            "manifest": deepcopy(_record(bible.get("manifest"))),
            "content_hash": digest,
            "canon_revision": revision,
        }
    )
    session["campaign_bible_projection"] = projection

    state = _record(session.get("state"))
    state["campaign_bible"] = {
        "schema_version": projection["schema_version"],
        "canon_revision": revision,
        "content_hash": digest,
        "manifest": deepcopy(projection["manifest"]),
        "discovery_state": deepcopy(projection["discovery_state"]),
    }
    session["state"] = state
    runtime = _record(session.get("runtime_state"))
    runtime["campaign_bible_revision"] = revision
    runtime["campaign_bible_content_hash"] = digest
    session["runtime_state"] = runtime
    manifest = _record(session.get("manifest"))
    manifest["campaign_bible_revision"] = revision
    manifest["campaign_bible_content_hash"] = digest
    session["manifest"] = manifest
    return session, bible, digest


def _seed(new_game: Mapping[str, Any] | None, world: Mapping[str, Any]) -> int:
    """The new game's own seed when it names one (0 included), else the world's."""
    seed = dict(new_game or {}).get("seed")
    return int(seed) if seed is not None else int(world.get("seed") or 0)


def _with_completed_creation(session: dict[str, Any], session_id: str) -> dict[str, Any]:
    from app.apps.rpg.genesis.creation_progress import (
        attach_creation_metadata,
        build_creation_job,
        build_creation_progress_snapshot,
    )

    job = build_creation_job(session_id=session_id, status="completed")
    return attach_creation_metadata(session, job, build_creation_progress_snapshot(session_id=session_id,
                                                                                   status="completed"))


def _main_story(world: Mapping[str, Any], canon: Mapping[str, Any], new_game: Mapping[str, Any] | None,
                scenario_id: str = "", world_id: str = "", revision: Any = None) -> tuple[str, dict[str, Any] | None]:
    """The new campaign's main story (main-story.md, 1): the player's premise from the wizard (Q-96), and the
    world's own arc, checked against the canon it is launched from (one that no longer fits is left out), with the
    launched opening's own first quests where the story names them (Q-144). The world's id qualifies a lore
    opening's scenario on a second import, as ``launch_repair_service._opening_scenario_id`` does."""
    from app.apps.rpg.rules.arc.setup import MAIN_STORY_KEY, ArcRefused, checked_main_story, clean_premise, for_opening

    from .author_main_story import story_canon
    from .world_bundle import safe_bundle_segment

    premise = clean_premise(dict(new_game or {}).get("main_story_premise"))
    raw = _record(_record(world.get("metadata")).get(MAIN_STORY_KEY))
    if not raw:
        return premise, None
    try:
        segment = safe_bundle_segment(world_id) if world_id else ""
        return premise, for_opening(checked_main_story(raw, story_canon(canon, revision)), scenario_id, segment)
    except ArcRefused as exc:
        logger.info("rpg_main_story_left_out world=%s reason=%s", world.get("id"), exc)
        return premise, None


_HERO_KIN_KEYS = ("hero_family", "hero_band")


def _make_hero_kin(session: dict[str, Any], new_game: Mapping[str, Any] | None) -> dict[str, Any]:
    """The wizard's family step committed as one ``HeroKinMade`` (family.md, section 9, Q-393); a choice that can't be
    made whole refuses the launch with its reason."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce
    from app.apps.rpg.rules.family.hero_kin import KinRefused, hero_kin

    asked = dict(new_game or {})
    choices = asked.get("hero_family")
    choices = choices if isinstance(choices, list) else []
    if not choices and asked.get("hero_band") in (None, "", "adult"):
        return session
    simulation = _record(sections.simulation_state_of(session))
    home = str(_record(sections.player_state_of(simulation)).get("location_id") or "")
    try:
        made = hero_kin(simulation, [item for item in choices if isinstance(item, Mapping)],
                        band=str(asked.get("hero_band") or "adult"), home=home)
    except KinRefused as exc:
        raise ValueError(f"hero_family_refused:{exc}") from exc
    try:
        return reduce(session, [made])[0] if made else session
    except ChangeRejected as exc:  # a family the reducer can't make whole: refused with its reason, as the wizard's are
        raise ValueError(f"hero_family_refused:{exc}") from exc


def _take_hero_creed(session: dict[str, Any], new_game: Mapping[str, Any] | None, *, revision: Any,
                     world: Mapping[str, Any]) -> dict[str, Any]:
    """The wizard's creed for the hero (belief-and-culture.md, section 4, Q-471): one of the creeds held where the
    campaign opens (``opening_creeds``, the wizard's own reading), held from before the campaign, the first entry of
    the hero's creed history; none by default. A creed the start does not hold refuses the launch."""
    from app.apps.rpg.foundation.state import access as sections

    chosen = str(dict(new_game or {}).get("hero_creed") or "").strip()
    if not chosen:
        return session
    simulation = _record(sections.simulation_state_of(session))
    start = str(_record(sections.player_state_of(simulation)).get("location_id") or "")
    if chosen not in opening_creeds(revision, start, world):
        raise ValueError(f"hero_creed_refused:{chosen} is not held where the campaign opens")
    simulation["belief"] = {**_record(simulation.get("belief")),
                            "creed": {"held": chosen, "since": None, "past": []}}
    session["simulation_state"] = simulation
    return session


def _hero_path(new_game: Mapping[str, Any] | None, world: Mapping[str, Any], *, ready_made: bool = False) -> str:
    """The new game's path for the hero, or "" for the one their capability names: a path of the tree this campaign
    will play, the world's or the generic one (ability-trees.md). Any other refuses the launch, rather than seating
    the hero on a path the player did not choose. A ready-made hero's path is the opening's, which a tree adopted
    since may no longer have: their capability then names it, as their card says (``ready_heroes.py``)."""
    chosen = str(dict(new_game or {}).get("path") or "").strip()
    if chosen and not has_path(world_tree(world) or generic_tree(), chosen):
        if ready_made:
            return ""
        raise ValueError(f"hero_path_refused:{chosen} is not a path of this world")
    return chosen


def _begin_main_story(session: dict[str, Any], *, main_story: Mapping[str, Any] | None, premise: str,
                      withheld: list[str]) -> dict[str, Any]:
    """The main thread begun before the campaign's first save (Q-35's moment), or nothing to begin."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.arc.setup import begin_main_story

    revision = int(sections.state_revision_of(sections.runtime_state_of(session)) or 0)
    changes = begin_main_story(_record(sections.simulation_state_of(session)), main_story=main_story,
                               premise=premise, withheld=withheld, revision=revision)
    return reduce(session, changes)[0] if changes else session


def launch_published_scenario(
    *,
    sessions: CampaignSessions,
    world_id: str,
    world_revision: int,
    world_release: int,
    scenario_id: str,
    scenario_revision: int,
    player: Mapping[str, Any] | None = None,
    gameplay: Mapping[str, Any] | None = None,
    features: Mapping[str, Any] | None = None,
    new_game: Mapping[str, Any] | None = None,
    lead_seed_id: str = "",
    prepare: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    session_id: str = "",
    ready_made: bool = False,
    database: Any | None = None,
) -> dict[str, Any]:
    """Create a playable campaign without invoking World Forge or any model provider.

    ``new_game`` is the rest of a new game's request (the hero's class, stats and chosen gear), kept under what the
    world decides; ``lead_seed_id`` is the opening's story seed the player chose to start with; ``prepare`` adds
    the caller's own records to the campaign (the creation wizard's genesis) before its one save; ``session_id``
    is the campaign's id when the caller already gave the player one (the wizard's, while its world was made);
    ``ready_made`` says that the hero is one of the opening's own.
    An opening that starts a campaign already under way (the starter world's demo) begins no main story: like a
    campaign already running (Q-101), it is past the story's start.
    """

    revision, release, scenario = load_published_resources(
        world_id=world_id,
        world_revision=world_revision,
        world_release=world_release,
        scenario_id=scenario_id,
        scenario_revision=scenario_revision,
        database=database,
    )
    definitions = load_release_definitions(revision, release, database=database)
    starting_definition = validate_scenario_against_release(
        scenario,
        release,
        definitions,
        revision,
    )
    certification = _record(release.certification)
    if not bool(certification.get("launch_ready")):
        raise ValueError(
            "world_release_not_launch_ready:"
            + ",".join(
                str(item) for item in certification.get("missing_requirements") or ()
            )
        )

    context = current_tenant()
    with unit_of_work(database) as work:
        require_scenario_writable(work, context, scenario_id)
        world = work.world_scenarios.get_world(context, world_id)
        work.rollback()
    if world is None:
        raise KeyError(f"world_not_found:{world_id}")

    hero_path = _hero_path(new_game, world, ready_made=ready_made)
    canon = _record(revision.canon)
    under_way = bool(int(_record(scenario.starting_resources).get("turn") or 0))  # as _continue_in_progress reads it
    premise, main_story = ("", None) if under_way else _main_story(world, canon, new_game, str(scenario.scenario_id),
                                                                          str(world_id), revision)
    gameplay_payload = dict(gameplay or {})
    player_payload = dict(player or {})
    player_payload.setdefault("name", "Alyndra")
    player_payload.setdefault("pronouns", "they/them")
    player_payload.setdefault("background", "World Traveler")
    player_payload.setdefault("build", "balanced_adventurer")
    opening_level = int(_record(scenario.starting_resources).get("level") or 0)
    request = sessions.new_game_request(
        {
            **{key: value for key, value in dict(new_game or {}).items() if key not in _HERO_KIN_KEYS},
            **({"level": opening_level} if opening_level else {}),
            "campaign_template": str(
                canon.get("campaign_template") or "classic_fantasy"
            ),
            "genre": str(world.get("genre") or "classic_fantasy"),
            "tone": str(world.get("tone") or "heroic adventure"),
            "background": str(player_payload.get("background") or "World Traveler"),
            "starting_location": scenario.starting_location_id,
            "player": player_payload,
            "difficulty": str(gameplay_payload.get("difficulty") or "normal"),
            "world_activity": str(
                gameplay_payload.get("world_activity") or "standard"
            ),
            "economy_pressure": str(
                gameplay_payload.get("economy_pressure") or "normal"
            ),
            "combat_lethality": str(
                gameplay_payload.get("combat_lethality") or "normal"
            ),
            "companions_enabled": bool(
                gameplay_payload.get("companions_enabled", True)
            ),
            "permadeath": bool(gameplay_payload.get("permadeath", False)),
            "seed": _seed(new_game, world),
            "features": dict(features or {}),
        }
    )
    # Built, not saved: the campaign is saved once, opened in its world (and with the creation's progress).
    session = sessions.build_new_game(request)
    built_id = str(_record(session.get("manifest")).get("session_id") or "")
    if not built_id:
        raise RuntimeError("published_scenario_session_creation_failed")
    if session_id and session_id != built_id:
        # The new game was built under a fresh id; the campaign keeps the one the player was given.
        session = json.loads(json.dumps(session).replace(json.dumps(built_id)[1:-1], json.dumps(session_id)[1:-1]))
    session_id = session_id or built_id
    session = _with_completed_creation(session, session_id)
    # The world's own growth tree, copied in: the campaign keeps it whatever the world later adopts (ability-trees.md).
    tree = world_tree(world)
    if tree is not None:
        session["state"] = seat_state(_record(session.get("state")), tree,
                                      path=hero_path)

    binding = resolve_campaign_binding(
        campaign_id=session_id,
        world_revision=revision,
        world_release=release,
        scenario_revision=scenario,
    )
    map_instance_id = f"{session_id}:map:{starting_definition.map_id}:1"
    protagonist_actor_id = f"player:{session_id}"
    starting_snapshot = initialize_starting_map_snapshot(
        map_instance_id=map_instance_id,
        campaign_id=session_id,
        protagonist_actor_id=protagonist_actor_id,
        scenario=scenario,
        definition=starting_definition,
    )

    _apply_published_opening_state(
        session,
        revision=revision,
        scenario=scenario,
        world=world,
        lead_seed_id=lead_seed_id,
        starting_items=dict(new_game or {}).get("starting_items") or (),
        story_running=bool(main_story or premise),
        arc_opening=() if premise else tuple(str(quest) for quest in (main_story or {}).get("opening") or ()),
        present_at_start=tuple(
            actor.actor_id for actor in starting_snapshot.actors if actor.actor_id != protagonist_actor_id
        ),
    )

    state = _record(session.get("state"))
    manifest = _record(session.get("manifest"))
    runtime = _record(session.get("runtime_state"))
    setup = _record(session.get("setup_payload"))
    state["world_binding"] = binding.model_dump(mode="json")
    state["current_map_instance_id"] = map_instance_id
    state["published_world"] = {
        "world_id": revision.world_id,
        "world_revision": revision.revision,
        "world_release": release.release,
        "title": revision.title,
        "starting_location_id": scenario.starting_location_id,
        "starting_epoch": scenario.starting_epoch,
        "activated_conflict_ids": list(scenario.activated_conflict_ids),
        "initial_npc_ids": list(scenario.initial_npc_ids),
        "opening_seed_ids": list(scenario.opening_seed_ids),
        "starting_resources": dict(scenario.starting_resources),
        "starting_map_instance_id": map_instance_id,
    }
    manifest["world_id"] = revision.world_id
    manifest["world_revision"] = revision.revision
    manifest["world_release"] = release.release
    manifest["scenario_id"] = scenario.scenario_id
    manifest["scenario_revision"] = scenario.revision
    manifest["title"] = str(state.get("title") or revision.title)
    manifest["creation_status"] = "completed"
    manifest["created_from"] = "published_scenario"
    runtime["campaign_launch_gate"] = {
        "ready": True,
        "required_before_first_turn": True,
        "missing_requirements": [],
    }
    runtime["published_scenario_initialization"] = {
        "status": "applied",
        "map_instance_id": map_instance_id,
        "operation_ids": list(starting_snapshot.initialization_operation_ids),
    }
    runtime["starting_map_snapshot"] = starting_snapshot.model_dump(mode="json")
    setup["published_world_binding"] = binding.model_dump(mode="json")
    session["state"] = state
    session["manifest"] = manifest
    session["runtime_state"] = runtime
    session["setup_payload"] = setup
    session, campaign_bible, campaign_bible_digest = _attach_published_canon(
        session,
        canon,
        campaign_id=session_id,
        topology=revision.topology,
    )
    if prepare is not None:
        session = prepare(session)
    # The author's own stories, held until their givers meet the hero (director-quests.md, Q-35).
    session = fold_author_stories(session, world)
    # The main story (main-story.md, 1): the author's arc, or the player's premise in its place (Q-96).
    session = _begin_main_story(session, main_story=main_story, premise=premise,
                                withheld=withheld_seeds(revision, scenario, lead_seed_id=lead_seed_id,
                                                        arc_opening=() if premise else tuple(
                                                            str(quest) for quest in (main_story or {}).get("opening") or ()))
                                if main_story or premise else [])
    session = _make_hero_kin(session, new_game)  # the hero's own kin (family.md, 9), before the first save
    session = _take_hero_creed(session, new_game, revision=revision, world=world)  # the hero's creed, chosen in the wizard (belief-and-culture.md, 4)
    if _record(world.get("metadata")).get("story_quests") is False:
        # Its author switched the game master's stories off (Q-21): the campaign keeps the setting it was made with.
        simulation = _record(session.get("simulation_state"))
        simulation["campaign_rules"] = {**_record(simulation.get("campaign_rules")), "story_quests": False}
        session["simulation_state"] = simulation
    state = _record(session.get("state"))
    manifest = _record(session.get("manifest"))
    # A campaign that opens in a drawn room stands on the room's grid from the start, not on the place's own grid
    # (maps.md "One layout", Q-63): the opening's people are those the scenario placed, wherever the grid has them.
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import drawn_opening

    opening = drawn_opening(session_id, session, scenario.starting_location_id)
    opening_grid = None
    if opening is not None:
        opening_grid, starting_snapshot = opening
        map_instance_id = starting_snapshot.map_instance_id
        state["current_map_instance_id"] = map_instance_id
        state["published_world"] = {**_record(state.get("published_world")), "starting_map_instance_id": map_instance_id}
        runtime = _record(session.get("runtime_state"))
        runtime["published_scenario_initialization"] = {
            **_record(runtime.get("published_scenario_initialization")), "map_instance_id": map_instance_id}
        runtime["starting_map_snapshot"] = starting_snapshot.model_dump(mode="json")
        session["state"] = state
        session["runtime_state"] = runtime
    saved = sessions.save_created(session)["session"]

    try:
        with unit_of_work(database) as work:
            campaign = work.rpg.get_campaign(context, session_id, for_update=True)
            if campaign is None:
                work.rpg.create_campaign(
                    context,
                    campaign_id=session_id,
                    title=str(state.get("title") or revision.title),
                    state=state,
                    engine_version="published-world-launch-v1",
                    schema_version=str(
                        manifest.get("schema_version") or "rpg-session-v1"
                    ),
                    seed=str(world.get("seed") or 0),
                    metadata={
                        "launch_mode": "published_scenario",
                        "world_id": revision.world_id,
                        "world_revision": revision.revision,
                        "world_release": release.release,
                        "scenario_id": scenario.scenario_id,
                        "scenario_revision": scenario.revision,
                        "starting_map_instance_id": map_instance_id,
                        "campaign_bible_content_hash": campaign_bible_digest,
                    },
                )
            stored_bible = work.campaign_bibles.get(
                context,
                session_id,
                for_update=True,
            )
            if stored_bible is None:
                stored_bible = work.campaign_bibles.put(
                    context,
                    campaign_id=session_id,
                    document=campaign_bible,
                    expected_revision=0,
                    provenance={
                        "source": "published_world_release",
                        "world_id": revision.world_id,
                        "world_revision": revision.revision,
                        "world_release": release.release,
                    },
                    consistency_report=_record(certification.get("consistency_report")),
                    completeness=_record(certification.get("completeness")),
                )
            elif str(stored_bible.get("content_hash") or "") != campaign_bible_digest:
                raise RuntimeError(
                    f"published_campaign_bible_conflict:{session_id}"
                )
            stored_binding = work.world_scenarios.bind_campaign(
                context,
                campaign_id=session_id,
                world_id=binding.world_id,
                world_revision=binding.world_revision,
                world_release=binding.world_release,
                scenario_id=binding.scenario_id,
                scenario_revision=binding.scenario_revision,
                binding=binding.model_dump(mode="json"),
            )
            if opening_grid is not None:  # the drawn room's grid: the campaign's own, stored before its instance
                work.map_instances.put_definition(
                    context, map_id=opening_grid.map_id, definition_revision=opening_grid.definition_revision,
                    world_id=opening_grid.world_id, world_revision=opening_grid.world_revision,
                    document=opening_grid.model_dump(mode="json"), definition_hash=opening_grid.definition_hash,
                    semantic_interface_hash=opening_grid.semantic_interface_hash, campaign_id=session_id)
            stored_map_instance = work.map_instances.create_instance(
                context,
                map_instance_id=starting_snapshot.map_instance_id,
                campaign_id=starting_snapshot.campaign_id,
                location_id=starting_snapshot.location_id,
                map_id=starting_snapshot.map_id,
                definition_revision=starting_snapshot.definition_revision,
                definition_hash=starting_snapshot.definition_hash,
                snapshot=starting_snapshot.model_dump(mode="json"),
            )
            work.commit()
    except Exception:
        sessions.archive(session_id)
        raise

    try:
        materialization_schedule = schedule_campaign_predictive_materialization(
            session_id,
            current_location_id=scenario.starting_location_id,
            database=database,
            kick_worker=database is None,
            allow_missing_plan=True,
        )
    except Exception as exc:
        logger.warning("rpg_materialization_not_scheduled campaign=%s", session_id, exc_info=True)
        materialization_schedule = {
            "ok": False,
            "status": "deferred",
            "scheduled": [],
            "worker_started": False,
            "error": str(exc),
        }

    return {
        "ok": True,
        "status": "ready",
        "session_id": session_id,
        "session": saved,
        "game": saved.get("state", {}),
        "binding": stored_binding,
        "map_instance": stored_map_instance,
        "materialization_schedule": materialization_schedule,
        "launch_mode": "published_scenario",
        "world_forge_invoked": False,
    }

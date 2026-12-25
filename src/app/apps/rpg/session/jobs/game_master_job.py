"""The game master's direction, as a job after a turn commits (``rpg.game_master``; evolution roadmap EV-0).

Off the turn's path: it adds no latency and counts against no turn's model calls (F3). What it proposes is stored in
the proposal record (EV-11) for the next turn to fold in. One job a committed revision; a retry asks again.
"""
from __future__ import annotations

import logging
from typing import Any, Mapping

from pydantic import BaseModel, ConfigDict, Field

from app.jobs.handlers import JobResult, JobRun, RetryableJobError
from app.jobs.models import CreateJobRequest, ResourceClass

JOB_TYPE = "rpg.game_master"
MAX_ATTEMPTS = 2
logger = logging.getLogger(__name__)


class RpgGameMasterJobInput(BaseModel):
    model_config = ConfigDict(extra="allow")
    session_id: str = Field(min_length=1)
    revision: int = Field(ge=0)
    why: str = ""


# A job's place in the queue (the higher first): the player's narration 100, newcomers' dossiers 10; an area the hero
# may head to is filled before the one they stand in, and both before the game master's direction (EV-10's gate: a
# fill queued behind the direction jobs of a run of short moves was not done by the hero's arrival).
DIRECTION_PRIORITY, AREA_PRIORITY, AREA_HERE_PRIORITY = 5, 8, 7
STORY_PRIORITY = 6  # a story for a lead, or a chapter: before the direction, after the areas the hero heads to
AREA_START_PRIORITY = 9  # at launch, the area the hero starts in: the first turns' searches read it
PEOPLE_PRIORITY = 8  # a town's people, made or given on arrival: with the areas ahead (population.md, 2)
WAYSIDE_PRIORITY = 7  # the roads' encounters (encounters.md): with the area the hero stands in
WAYSIDE_RECAST_TURNS = 20  # a region still lacking cards is cast for again after this many turns


def enqueue_game_master(session_id: str, revision: int, why: str, *, job_store: Any = None,
                        key: str = "", priority: int = DIRECTION_PRIORITY) -> dict[str, Any]:
    """The game master's job for a committed revision (``why``: its direction's reason, or ``fill:<area>`` to fill
    in an area, EV-10, keyed once a campaign by ``key``)."""
    from app.jobs.store import default_job_store

    store = job_store if job_store is not None else default_job_store()
    payload = RpgGameMasterJobInput(session_id=session_id, revision=revision, why=why)
    job = store.create_job_once(
        CreateJobRequest(module="rpg", type=JOB_TYPE, resource_class=ResourceClass.GPU_LLM,
                         priority=priority,
                         input_ref={"session_id": session_id, "revision": revision},
                         input_payload=payload.model_dump(mode="json")),
        idempotency_key=key or f"{JOB_TYPE}:{session_id}:{revision}",
    )
    return {"job_id": job.id, "status": str(getattr(job.status, "value", job.status))}


def after_commit(session_id: str, result: Mapping[str, Any], document: Mapping[str, Any], revision: int) -> None:
    """Queue the game master's direction when the committed turn calls for it; never fails the turn."""
    try:
        from app.apps.rpg.foundation.state.access import turn_count_of
        from app.apps.rpg.narration.game_master.direction_call import trigger

        why = trigger(result, document)
        if why:
            enqueue_game_master(session_id, revision, why)
        rows = [row for row in (result.get("turn_pipeline") or {}).get("changes") or () if isinstance(row, Mapping)]
        changes = {str(row.get("type")) for row in rows}
        if "location_changed" in changes or turn_count_of(document) <= 1:
            fill_areas_ahead(session_id, document, revision)
        if changes & {"location_changed", "encounter_opened", "settings_changed"} or turn_count_of(document) <= 1:
            queue_wayside(session_id, document, revision)
        if changes & {"location_changed", "direction_given", "area_detailed", "invention_added"}:
            queue_top_ups(session_id, document, revision, wish=_wish(rows))
        # A town's people: on arriving, on the first turn, after a rewind (it may have undone their fold), and while
        # the town the hero stands in is only partly folded in (population.md, 2 and 4).
        if changes & {"location_changed", "revision_restored"} or turn_count_of(document) <= 1 or _partly_peopled(document):
            queue_people(session_id, document, revision)
        if changes & {"location_changed", "presence_changed", "companion_joined", "person_profiled"} \
                or turn_count_of(document) <= 1:
            queue_profiles(session_id, document, revision)
        queue_stories(session_id, rows, document, revision)
        queue_deepening(session_id, rows, document, revision)
        queue_arcs(session_id, document, revision)
        queue_tellings(session_id, document, revision)
        # The world's voices for the people met (designed-voices.md, Q-159), when its automatic setting is on: every
        # turn, so a campaign from before the setting existed gives its people theirs on its next turn.
        from app.apps.rpg.session.world_voices import queue_automatic

        queue_automatic(session_id, document)
        queue_layers(session_id, document, revision)
        queue_life_stories(session_id, document, revision)
        queue_brokers(session_id, document, revision)  # last: a failure here is logged below and skips nothing
    except Exception:
        logger.warning("rpg_game_master_enqueue_failed session=%s", session_id, exc_info=True)


def queue_stories(session_id: str, rows: list[Mapping[str, Any]], document: Mapping[str, Any], revision: int) -> None:
    """The story jobs a committed turn calls for (docs/rpg/design/dynamic-quests.md, 1 and 5): one for a lead it
    noted, keyed by the lead; one for the next chapter of a story it brought to a chapter's end, keyed by the
    chapter. Each is its own job, never one with a direction job or another lead's."""
    try:
        from app.apps.rpg.foundation.state import access as sections

        quests = {str(row.get("quest_id") or row.get("id")): row
                  for row in (sections.quest_state_of(sections.simulation_state_of(document) or {}) or {}).get("quests") or ()
                  if isinstance(row, Mapping)}
        for row in rows:
            if row.get("type") == "lead_noted" and row.get("lead_id"):
                lead = str(row["lead_id"])
                enqueue_game_master(session_id, revision, f"story:{lead}", key=f"{JOB_TYPE}:story:lead:{session_id}:{lead}",
                                    priority=STORY_PRIORITY)
            elif row.get("type") == "quest_status_changed" and row.get("status") == "awaiting_chapter":
                quest_id = str(row.get("quest_id") or "")
                chapter = int((quests.get(quest_id) or {}).get("chapter") or 1) + 1
                enqueue_game_master(session_id, revision, f"chapter:{quest_id}:{chapter}",
                                    # By the revision too: an undone chapter's end, played again, asks again.
                                    key=f"{JOB_TYPE}:story:chapter:{session_id}:{quest_id}:{chapter}:{revision}",
                                    priority=STORY_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_story_enqueue_failed session=%s", session_id, exc_info=True)


def queue_arcs(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """The story threads' jobs (main-story.md): one for each piece a thread waits for (an act, a move, a premise's
    start, a sequel, a growth), keyed by the thread, the piece and the revision it was asked at, so each is asked
    once, and asked again only when a later turn asks again (a stalled thread's daily retry, Retry, a rewind)."""
    try:
        from app.apps.rpg.narration.game_master.arc_call import jobs_wanted

        for thread_id, job, asked_at, key in jobs_wanted(document):
            enqueue_game_master(session_id, revision, f"arc:{thread_id}:{job}:{asked_at}",
                                key=f"{JOB_TYPE}:arc:{session_id}:{key}", priority=STORY_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_arc_enqueue_failed session=%s", session_id, exc_info=True)


def queue_layers(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """The next question of each deep quest that waits for one (deep-quests.md, 5), keyed by the quest, the question
    above it and the revision it was asked at, so each is written once, and again only when a later turn asks."""
    try:
        from app.apps.rpg.foundation.state.access import simulation_state_of
        from app.apps.rpg.rules.quest.writing import jobs_wanted

        for quest_id, under, asked_at in jobs_wanted(simulation_state_of(document) or {}):
            enqueue_game_master(session_id, revision, f"layer:{asked_at}:{quest_id}",
                                key=f"{JOB_TYPE}:layer:{session_id}:{quest_id}:{under}:{asked_at}",
                                priority=STORY_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_layer_enqueue_failed session=%s", session_id, exc_info=True)


def queue_life_stories(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """The text of each chapter of a life story that has none (life-stories.md, section 4, *Telling it*), keyed by the
    chapter and the revision it was asked at. A chapter asked for again before its answer came in is left by the job."""
    try:
        from app.apps.rpg.foundation.state.access import simulation_state_of
        from app.apps.rpg.rules.life_stories.telling import chapters_wanted

        for story_id, n in chapters_wanted(simulation_state_of(document) or {}):
            enqueue_game_master(session_id, revision, f"life:{n}:{story_id}",
                                key=f"{JOB_TYPE}:life:{session_id}:{story_id}:{n}:{revision}", priority=STORY_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_life_story_enqueue_failed session=%s", session_id, exc_info=True)


def queue_brokers(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """A broker's writing (guilds-and-fixers.md, 7): a story for each pending brief, keyed by the brief, and words for
    a broker's listings due, keyed by broker and attempt day, each run once. Rules queue nothing: this reads the
    committed campaign. Called last by ``after_commit``, whose guard logs a failure."""
    from app.apps.rpg.narration.game_master.broker_call import jobs_wanted

    for why, key in jobs_wanted(document):
        enqueue_game_master(session_id, revision, why, key=f"{JOB_TYPE}:broker:{session_id}:{key}",
                            priority=STORY_PRIORITY)


def queue_tellings(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """A telling of each political moment the hero would hear told (politics.md, section 24): one job a moment,
    keyed by it, so a moment is told once."""
    try:
        from app.apps.rpg.foundation.state.access import simulation_state_of
        from app.apps.rpg.rules.politics.tellings import moments

        for moment in moments(simulation_state_of(document) or {}):
            enqueue_game_master(session_id, revision, f"telling:{moment['id']}",
                                key=f"{JOB_TYPE}:telling:{session_id}:{moment['id']}")
    except Exception:
        logger.warning("rpg_game_master_telling_enqueue_failed session=%s", session_id, exc_info=True)


def queue_wayside(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """The jobs that stock the regions next to the hero with wayside encounters (encounters.md): one for each region
    whose deck lacks a kind the settings bring, keyed by what it has dealt and lacks, so a deck drawn from or a kind
    turned on is stocked again, and by the stretch of turns, so a cast that stored nothing (no model, every card
    refused) is tried again later rather than never."""
    try:
        from app.apps.rpg.foundation.state import access as sections
        from app.apps.rpg.narration.game_master.wayside_call import regions_wanting
        from app.apps.rpg.rules.wayside import drawn

        simulation = sections.simulation_state_of(document) or {}
        for region, lacks in regions_wanting(document).items():
            enqueue_game_master(session_id, revision, f"wayside:{region}",
                                key=f"{JOB_TYPE}:wayside:{session_id}:{region}:{drawn(simulation, region)}:"
                                    f"{','.join(sorted(lacks))}:{revision // WAYSIDE_RECAST_TURNS}",
                                priority=WAYSIDE_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_wayside_enqueue_failed session=%s", session_id, exc_info=True)


def _wish(rows: list[Mapping[str, Any]]) -> str:
    """The direction the turn gave, if any: a top-up taking it as its request is keyed by it, so it is asked at once."""
    return next((str(row.get("direction_id") or "") for row in rows if row.get("type") == "direction_given"), "")


def queue_top_ups(session_id: str, document: Mapping[str, Any], revision: int, *, wish: str = "") -> None:
    """The jobs that design new kinds for the regions next to the hero that want them (enemies.md, 13): one for each
    region, keyed by the region and the stretch of ``TOP_UP_TURNS`` turns, so at most one a region every stretch;
    a wish the player just gave is asked for at once, keyed by the wish."""
    try:
        from app.apps.rpg.foundation.state.access import played_turns_of
        from app.apps.rpg.narration.game_master.creature_call import TOP_UP_TURNS, regions_wanting

        stretch = played_turns_of(document) // TOP_UP_TURNS
        for region in regions_wanting(document):
            enqueue_game_master(session_id, revision, f"topup:{region}",
                                key=f"{JOB_TYPE}:topup:{session_id}:{region}:{f'wish:{wish}' if wish else stretch}",
                                priority=WAYSIDE_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_top_up_enqueue_failed session=%s", session_id, exc_info=True)


def queue_people(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """The job that gives the campaign the people of the town its hero arrived in (population.md, 2), unless it
    has them all already; which places make a town is the job's to read (world metadata a turn never reads)."""
    try:
        from app.apps.rpg.foundation.state import access as sections
        from app.apps.rpg.rules.population import complete, peopled
        from app.apps.rpg.rules.routines import hero_location

        simulation = sections.simulation_state_of(document) or {}
        unit = peopled(simulation, hero_location(simulation))
        if unit and complete(simulation, unit):
            return
        enqueue_game_master(session_id, revision, "people", key=f"{JOB_TYPE}:people:{session_id}:{revision}",
                            priority=PEOPLE_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_people_enqueue_failed session=%s", session_id, exc_info=True)


def queue_profiles(session_id: str, document: Mapping[str, Any], revision: int) -> None:
    """The job that gives the people present a profile when they have none in the campaign (real-people.md, 1),
    keyed by who wants one, so the same wait is not asked twice a revision."""
    try:
        from app.apps.rpg.foundation.state import access as sections
        from app.apps.rpg.genesis.worlds.person_profile_authoring import extension_wanting, wanting

        simulation = sections.simulation_state_of(document) or {}
        people = wanting(simulation) or extension_wanting(simulation)  # or a profile's leanings (party.md, State)
        if people:
            enqueue_game_master(session_id, revision, "profiles", key=f"{JOB_TYPE}:profiles:{session_id}:{revision}",
                                priority=PEOPLE_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_profiles_enqueue_failed session=%s", session_id, exc_info=True)


def _partly_peopled(document: Mapping[str, Any]) -> bool:
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.population import complete, peopled
    from app.apps.rpg.rules.routines import hero_location

    simulation = sections.simulation_state_of(document) or {}
    unit = peopled(simulation, hero_location(simulation))
    return bool(unit) and not complete(simulation, unit)


def queue_deepening(session_id: str, rows: list[Mapping[str, Any]], document: Mapping[str, Any], revision: int) -> None:
    """A job for each light person the turn involved the hero with (population.md, 6), once a campaign and person."""
    try:
        from app.apps.rpg.foundation.state import access as sections
        from app.apps.rpg.rules.population import deepen_triggers

        for npc_id in deepen_triggers(sections.simulation_state_of(document) or {}, rows):
            # By the revision too: a deepening undone by a rewind, or whose call failed, is asked again.
            enqueue_game_master(session_id, revision, f"deepen:{npc_id}",
                                key=f"{JOB_TYPE}:deepen:{session_id}:{npc_id}:{revision}", priority=STORY_PRIORITY)
    except Exception:
        logger.warning("rpg_game_master_deepen_enqueue_failed session=%s", session_id, exc_info=True)


def fill_areas_ahead(session_id: str, document: Mapping[str, Any], revision: int, *, at_launch: bool = False) -> None:
    """The larger areas next to the hero that are still open, each filled in by a job once a campaign (EV-10): on
    arriving somewhere (the areas ahead first), and at launch (the starting area first), so both are under way before
    the first turn."""
    from app.apps.rpg.narration.game_master.area_call import open_areas

    here = _here_area(document)
    for area in open_areas(document):
        enqueue_game_master(session_id, revision, f"fill:{area}", key=f"{JOB_TYPE}:area:{session_id}:{area}",
                            priority=AREA_PRIORITY if area != here else
                            AREA_START_PRIORITY if at_launch else AREA_HERE_PRIORITY)


def fill_areas_at_launch(session_id: str) -> None:
    """A campaign just launched: its starting area and the neighbours, filled in ahead; never fails the launch."""
    try:
        from app.apps.rpg.foundation.state import access as sections
        from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

        document = load_session_from_postgres(session_id) if session_id else None
        if document:
            revision = int(sections.state_revision_of(sections.runtime_state_of(document)) or 0)
            fill_areas_ahead(session_id, document, revision, at_launch=True)
            # The opening scene's people: the profiles the world has, given at once; the rest written by the job.
            from app.apps.rpg.genesis.worlds.person_profile_authoring import profiles_at_launch

            profiles_at_launch(session_id, document)
            queue_profiles(session_id, document, revision)
            queue_arcs(session_id, document, revision)  # a main story's first act, or a premise's first call
    except Exception:
        logger.warning("rpg_game_master_launch_fill_failed session=%s", session_id, exc_info=True)


def _here_area(document: Mapping[str, Any]) -> str:
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.routines import hero_location

    simulation = sections.simulation_state_of(document) or {}
    place = ((sections.world_model_of(simulation) or {}).get("locations") or {}).get(hero_location(simulation)) or {}
    return str(place.get("region_id") or "") if isinstance(place, Mapping) else ""


def run_game_master_job(run: JobRun[RpgGameMasterJobInput]) -> JobResult:
    from app.apps.rpg.narration.game_master.direction_call import direct
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

    request = run.input
    try:
        document = load_session_from_postgres(request.session_id) or {}
        if document and request.why.startswith("fill:"):
            from app.apps.rpg.genesis.worlds.population_authoring import town_places
            from app.apps.rpg.narration.game_master.area_call import fill_area

            report = fill_area(request.session_id, document, request.why.removeprefix("fill:"), revision=request.revision,
                               townsfolk_at=town_places(document))
            if report.get("reason") == "the model failed":  # an area is filled once a campaign: try again
                raise RuntimeError("the game master's area fill failed")
        elif document and request.why.startswith("wayside:"):
            from app.apps.rpg.narration.game_master.wayside_call import cast

            report = cast(request.session_id, document, request.why.removeprefix("wayside:"), revision=request.revision)
            if report.get("reason") == "the model failed" or (report.get("dropped") and not report.get("proposed")):
                raise RuntimeError("the game master's wayside casting failed")  # tried again, as an area fill is
        elif document and request.why.startswith("topup:"):
            from app.apps.rpg.narration.game_master.creature_call import top_up

            # One attempt: the next stretch of turns asks again (enemies.md, 13).
            report = top_up(request.session_id, document, request.why.removeprefix("topup:"), revision=request.revision)
        elif document and request.why == "people":
            from app.apps.rpg.genesis.worlds.population_authoring import people_for_arrival

            report = people_for_arrival(request.session_id, document, request.revision)
        elif document and request.why == "profiles":
            from app.apps.rpg.genesis.worlds.person_profile_authoring import extensions_for_present, profiles_for_present

            report = profiles_for_present(request.session_id, document, request.revision)
            report = {**report, "extensions": extensions_for_present(request.session_id, document, request.revision)}
        elif document and request.why.startswith("deepen:"):
            from app.apps.rpg.narration.game_master.deepen_call import deepen

            report = deepen(request.session_id, document, request.why.removeprefix("deepen:"), revision=request.revision)
            if report.get("reason") == "the model failed":  # tried again, as an area fill is
                raise RuntimeError("the game master's deepening failed")
        elif document and request.why.startswith("telling:"):
            from app.apps.rpg.narration.game_master.telling_call import tell

            # One attempt: a moment untold is only colour; the deterministic word of it was already given.
            report = tell(request.session_id, document, request.why.removeprefix("telling:"), revision=request.revision)
        elif document and request.why.startswith("arc:"):
            from app.apps.rpg.narration.game_master.arc_call import write

            # One attempt: a failed act or start is stored as failed, which stalls the thread; it is asked again a
            # day later (main-story.md, 3).
            thread_id, job, asked_at = request.why.removeprefix("arc:").rsplit(":", 2)
            report = write(request.session_id, document, thread_id, job, int(asked_at or 0))
        elif document and request.why.startswith("layer:"):
            from app.apps.rpg.narration.game_master.layer_call import write_layer

            # One attempt: a day's try that came to nothing is stored as failed, and asked again the next day.
            asked_at, _, quest_id = request.why.removeprefix("layer:").partition(":")
            report = write_layer(request.session_id, document, quest_id, int(asked_at or 0))
        elif document and request.why.startswith("life:"):
            from app.apps.rpg.narration.game_master.life_story_call import write_life_chapter

            # One attempt: a try that came to nothing is stored as failed, and a later turn asks again.
            n, _, story_id = request.why.removeprefix("life:").partition(":")
            report = write_life_chapter(request.session_id, document, story_id, int(n or 0), request.revision)
        elif document and request.why.startswith(("broker_story:", "job_words:")):
            from app.apps.rpg.narration.game_master.broker_call import write_story, write_words

            # One attempt each: a brief or words that come to nothing are tried again on a later day (section 7).
            if request.why.startswith("broker_story:"):
                report = write_story(request.session_id, document, request.why.removeprefix("broker_story:"))
            else:
                broker_id, _, day = request.why.removeprefix("job_words:").rpartition(":")
                report = write_words(request.session_id, document, broker_id, int(day or 0))
        elif document and request.why.startswith(("story:", "chapter:")):
            from app.apps.rpg.narration.game_master.story_call import write_chapter, write_story

            # One attempt each: a failed story is recorded as failed (its lead used up); a chapter that never comes
            # is judged by time alone (dynamic-quests.md, 1 and 5).
            if request.why.startswith("story:"):
                report = write_story(request.session_id, document, request.why.removeprefix("story:"))
            else:
                quest_id, _, chapter = request.why.removeprefix("chapter:").rpartition(":")
                report = write_chapter(request.session_id, document, quest_id, int(chapter or 0),
                                       revision=request.revision)
        else:
            report = direct(request.session_id, document, request.why, revision=request.revision) if document else {}
    except Exception as exc:
        raise RetryableJobError("rpg_game_master_failed", str(exc) or "the game master's direction failed",
                                details={"session_id": request.session_id, "attempt": run.attempt}) from exc
    return JobResult(output_refs=({
        "type": "rpg_game_master", "module": "rpg", "session_id": request.session_id,
        "proposed": int(report.get("proposed") or 0), "dropped": list(report.get("dropped") or ())},))


__all__ = ["JOB_TYPE", "RpgGameMasterJobInput", "after_commit", "enqueue_game_master", "queue_arcs", "queue_deepening", "queue_people",
           "queue_brokers", "queue_layers", "queue_life_stories", "queue_profiles", "queue_stories", "queue_tellings", "queue_wayside", "run_game_master_job",
           "fill_areas_ahead", "fill_areas_at_launch"]

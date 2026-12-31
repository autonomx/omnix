"""The world editor's page for how a world plays: its economy, routines, knowledge, pressures and bestiary (RQ-4.1).

The author's sections are a draft kept with the world (its metadata's ``play_sections``) until a publication writes
them into the new revision (``play_section_publication``). Before anything is saved the page shows what the latest
revision carries, so the draft starts from what plays today. Saving checks the draft's shape and refuses one
written over a newer save (``expected_content_hash``); references to people, places and items the world lacks are
shown as findings and stop the next publication, not the save. World Forge offers a first draft from the lore
(``play_section_generation``), which is not kept until the author saves it; a generated world nobody saved sections for
is published with what the draft gives it (``forged_play_sections``).

Readiness, for the editor and for launch: each section is ``authored`` (the world wrote it) or ``derived`` (launch
infers it from the lore), as published and as the draft would publish; and each game system's row as the world is
published (``world_readiness``).
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from app.persistence.unit_of_work import unit_of_work
from app.security.tenant_context import current_tenant

from app.apps.rpg.foundation.core.wayside_spots import route_id_of
from .contracts import ScenarioRevisionDocument, WorldRevisionDocument
from .fight_checks import fight_notes
from .find_choices import NONE as NOTHING_TO_FIND, find_choices
from .forged_notes import choice_notes, drafted_notes
from .generation_jobs import canonical_hash
from .hidden_checks import starts_hidden
from .intrigue_checks import intrigue_notes, trades, watch_notes
from app.apps.rpg.genesis.worlds.launch_repair_service import repair_world_for_launch, scenario_starting_kits
from .lifecycle_service import require_world_writable
from .lore_sections import lore_rows, polity_rows
from .play_section_checks import ammunition_notes, power_notes
from .play_section_later import later_notes
from .power_checks import tree_notes
from .profession_choices import NONE as NO_CHOICES, profession_choices
from .promise_checks import unkinded_findings
from .profession_notes import UNREAD, dropped_notes, professions_notes
from .play_section_generation import generate_play_sections
from .play_section_publication import PLAY_SECTIONS_KEY, PlaySectionsRefused
from .telling_notes import speech_notes
from .topic_entries import with_edited_rewards
from app.apps.rpg.genesis.worlds.published_opening_state import grounded_world
from .published_world_setup import published_locations
from .semantic_validation import belief_release_notes, find_release_notes, place_works_release_notes, play_section_release_findings
from .ward_checks import ward_notes
from .world_readiness import world_readiness
from .world_play_sections import (
    PlaySectionsDraft,
    authorship,
    draft_findings,
    parse_play_sections,
    play_sections_document,
    plays,
    unknown_creatures,
    with_play_sections,
)
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.rules.interactions import ammunition
from app.apps.rpg.rules.places import authored
from app.apps.rpg.rules.places.condition import buildings_of
from app.apps.rpg.rules.player.growth import TREE_KEY, generic_tree
from app.apps.rpg.rules.player.tree import abilities
from app.apps.rpg.rules.politics.polities import from_factions
from app.apps.rpg.rules.powers.contract import sources
from app.apps.rpg.rules.word.travel import places_of, settlements


class PlaySectionsInvalidError(ValueError):
    """A draft whose shape is wrong; its findings name each error."""

    def __init__(self, findings: tuple[str, ...]):
        super().__init__("world_play_sections_invalid")
        self.findings = findings


def _revision(row: Mapping[str, Any] | None) -> WorldRevisionDocument | None:
    return WorldRevisionDocument.model_validate(row["document"]) if row is not None else None


def _stored(world: Mapping[str, Any]) -> dict[str, Any] | None:
    stored = dict(world.get("metadata") or {}).get(PLAY_SECTIONS_KEY)
    return dict(stored["document"]) if isinstance(stored, Mapping) and isinstance(stored.get("document"), Mapping) else None



def _quest_plays(row: Any) -> bool:
    return isinstance(row, Mapping) and any(row.get(key) for key in ("steps", "giver_id", "deadline_hours", "promises"))


def _as_played(document: Mapping[str, Any]) -> str:
    """A draft's hash as it plays: a revision lists its creatures and quests in the lore's order, the draft in the
    author's, and a row that says nothing of how it fights (or how it is done) is no row at all."""
    bestiary = sorted((row for row in document.get("bestiary") or () if plays(row)),
                      key=lambda row: clean_text(dict(row).get("id")))
    quests = sorted((row for row in document.get("quests") or () if _quest_plays(row)),
                    key=lambda row: clean_text(dict(row).get("id")))
    return canonical_hash({**dict(document), "bestiary": bestiary, "quests": quests})


def _published(revision: WorldRevisionDocument | None) -> dict[str, Any]:
    return play_sections_document(revision.canon if revision is not None else {})


def _tree(world: Mapping[str, Any]) -> dict[str, Any]:
    """The world's own adopted tree, else the generic one."""
    return dict(dict(world.get("metadata") or {}).get(TREE_KEY) or generic_tree())


def _abilities(world: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the world's heroes can learn."""
    return list(abilities(_tree(world)).values())


def _shots(canon: Mapping[str, Any]) -> list[dict[str, str]]:
    """The types of shots a seller may sell, by the bundle (ammunition.md, 5)."""
    return [{"id": ammunition.definition_id(kind.id), "name": kind.bundle_words}
            for kind in ammunition.types_of({"gear_words": canon.get("gear_words") or {}}).values()]


def _references(revision: WorldRevisionDocument | None, world: Mapping[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """What a section may name, for the editor's choices: the world's people, places, items, creatures, regions and
    quests as launch reads them, its groups, its governments' offices, the trades there are, and its settlements with what may
    be built in each (building-and-places.md, 12), and what an old story can be found by."""
    if revision is None:
        return {**{key: [] for key in ("people", "places", "items", "creatures", "regions", "quests", "shots", "groups",
                                       "trades", "offices", "settlements")}, **NO_CHOICES, **NOTHING_TO_FIND}
    canon = dict(revision.canon)

    def named(rows: Any) -> list[dict[str, str]]:
        return sorted(
            ({"id": clean_text(row.get("id")), "name": clean_text(row.get("name")) or clean_text(row.get("id"))}
             for row in rows if clean_text(row.get("id"))),
            key=lambda row: (row["name"].casefold(), row["id"]),
        )

    return {
        "people": named(lore_rows(canon, "characters")),
        "places": named(_places(revision)),
        "items": named(lore_rows(canon, "items")),
        "creatures": named(lore_rows(canon, "bestiary")),
        "regions": named(lore_rows(canon, "regions")),
        "quests": named(lore_rows(canon, "quests")),
        "shots": named(_shots(canon)),
        "settlements": _settlements(revision, world),
        "groups": named({clean_text(row.get("id")): row for row in [
            *(row for row in canon.get("factions") or () if isinstance(row, Mapping)), *lore_rows(canon, "groups")]}.values()),
        "trades": named({"id": trade, "name": trade.replace("_", " ")} for trade in trades(canon)),
        "offices": named({"id": office, "name": clean_text(row.get("title"))}
                         for polity in from_factions(polity_rows(canon)).values()
                         for office, row in dict(polity.get("offices") or {}).items()),
        **profession_choices(canon),
        **find_choices(canon, _places(revision)),
    }


def _settlements(revision: WorldRevisionDocument, world: Mapping[str, Any]) -> list[dict[str, Any]]:
    model = grounded_world(revision, world)
    places = {place: clean_text(dict(row).get("name")) for place, row in dict(model.get("locations") or {}).items()}
    roads = {route_id_of(route): " to ".join(places.get(clean_text(route.get(end)), "") or clean_text(route.get(end))
                                                      for end in ("from", "to")) for route in model.get("routes") or ()}
    rows = []
    for settlement in settlements(model):
        size = authored.size_of(model, settlement)
        rows.append({"id": settlement, "name": places.get(settlement) or settlement, "size": size,
                     "plots": authored.PLOTS[size], "buildings": buildings_of({"world_model": model}, settlement),
                     "places": [place for place in places_of(model, settlement) if place != settlement],
                     "works": [kind for kind in authored.PUBLIC_WORKS if authored.big_enough(size, kind)],
                     "roads": [{"id": road, "name": roads.get(road) or road} for road in authored.roads_out(model, settlement)]})
    return sorted(rows, key=lambda row: (row["name"].casefold(), row["id"]))


def _places(revision: WorldRevisionDocument) -> list[dict[str, Any]]:
    return published_locations(dict(revision.canon), dict(revision.topology), dict(revision.entity_manifest).get("locations") or ())


def _openings(work: Any, context: Any, world_id: str) -> list[ScenarioRevisionDocument]:
    """The world's openings that can be started, each as it was last written."""
    rows = (work.world_library.list_scenario_revisions(context, str(scenario["id"]))
            for scenario in work.world_library.iter_scenarios(context, world_id=world_id)
            if scenario.get("status") != "archived")
    return [ScenarioRevisionDocument.model_validate(revisions[0]["document"]) for revisions in rows if revisions]


def _current(world: Mapping[str, Any], revision: WorldRevisionDocument | None) -> dict[str, Any]:
    """The document an author reads and saves over: their draft, or the published one while there is none. A section the
    draft doesn't have, saved before there was one or drafted from the lore without it, is the published one, so that
    it isn't lost."""
    stored, published = _stored(world), _published(revision)
    if stored is None:
        return published
    return {**stored, **{section: published[section] for section in ("quests", "professions", "games", "texts",
                                                                          "old_stories", "place_finds")
                         if section not in stored and published.get(section)}}


def _unsaid(work: Any, context: Any, world: Mapping[str, Any], revision: WorldRevisionDocument | None) -> list[str]:
    """The rewards nobody has said the kind of, as the lore's editor has them now: they keep the world's page from
    publishing, and nothing else (after-hollowmere-plan.md, 5)."""
    if revision is None:
        return []
    canon = with_edited_rewards(work, context, clean_text(world.get("id")), revision.canon)
    return unkinded_findings(with_play_sections(canon, PlaySectionsDraft.model_validate(_current(world, revision))))


def _view(world: Mapping[str, Any], revision: WorldRevisionDocument | None,
          openings: Sequence[ScenarioRevisionDocument] = (), unsaid: Sequence[str] = ()) -> dict[str, Any]:
    """``unsaid``: the rewards nobody has said the kind of (``_unsaid``)."""
    published = _published(revision)
    stored = _stored(world)
    document = _current(world, revision)
    draft = PlaySectionsDraft.model_validate(document)
    as_published = authorship(parse_play_sections(revision.canon)[0]) if revision is not None else None
    drafted_canon = with_play_sections(revision.canon if revision is not None else {}, draft)
    findings = (
        [*unknown_creatures(revision.canon, draft),
         *play_section_release_findings(revision.model_copy(update={"canon": drafted_canon}), world)]
        if revision is not None else []
    )
    if revision is not None:
        findings += [f"play_section_bad_hidden_place:locations:{opening.starting_location_id}: an opening starts there"
                     for opening in openings if starts_hidden(revision.topology, drafted_canon, opening.starting_location_id)]
    notes = (  # what a release reports without refusing
        [# a creed with no observance place (belief-and-culture.md, 13)
         *belief_release_notes(revision.model_copy(update={"canon": drafted_canon})),
         *place_works_release_notes(revision.model_copy(update={"canon": drafted_canon}), world),
         *find_release_notes(revision.model_copy(update={"canon": drafted_canon}), world),
         *ammunition_notes(drafted_canon, parse_play_sections(drafted_canon)[0], _abilities(world)),
         *power_notes(parse_play_sections(drafted_canon)[0], _tree(world)),
         *fight_notes(drafted_canon, parse_play_sections(drafted_canon)[0]),
         *tree_notes(drafted_canon, parse_play_sections(drafted_canon)[0], _tree(world)),
         *ward_notes(_places(revision), sources(_tree(world))),
         *later_notes(parse_play_sections(drafted_canon)[0]),
         *intrigue_notes(drafted_canon, parse_play_sections(drafted_canon)[0], _places(revision)),
         *watch_notes(world, revision, drafted_canon),
         *dropped_notes(revision, parse_play_sections(drafted_canon)[0]),
         *choice_notes(revision),
         *speech_notes(drafted_canon),
         *(drafted_notes(revision) if stored is None else ()),
         # a draft that can't be published can't be begun either
         *([UNREAD] if findings else professions_notes(revision.model_copy(update={"canon": drafted_canon}), world,
                                                       openings, _tree(world)))]
        if revision is not None else []
    )
    return {
        "ok": True,
        "world_id": clean_text(world.get("id")),
        "document": draft.model_dump(mode="json"),  # every field, as the published contract types it
        "content_hash": canonical_hash(document),
        "saved": stored is not None,
        # whether publishing it would change how the world plays: what the draft leaves unsaid (a creed, a line, a
        # broker's people) stays as the world has it; a creature or quest the world lacks is left out, and refused
        "unpublished": stored is not None and (
            revision is None or bool(unknown_creatures(revision.canon, draft))
            or _as_played(play_sections_document(drafted_canon)) != _as_played(published)),
        "published_revision": revision.revision if revision is not None else None,
        "readiness": {
            "published": as_published,
            "draft": authorship(parse_play_sections(drafted_canon)[0]),
            "systems": world_readiness(world, revision),  # what each game system has in the published world (4a)
        },
        "findings": [*findings, *unsaid],
        "notes": notes,
        "references": _references(revision, world),
    }


def read_play_sections(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        if world is None:
            work.rollback()
            raise KeyError(f"world_not_found:{world_id}")
        latest = work.world_scenarios.latest_world_revision(context, world_id)
        openings = _openings(work, context, world_id)
        unsaid = _unsaid(work, context, world, _revision(latest))
        work.rollback()
    return _view(world, _revision(latest), openings, unsaid)


def save_play_sections(
    world_id: str,
    *,
    expected_content_hash: str,
    document: Any,
    database: Any | None = None,
) -> dict[str, Any]:
    """Keep the author's draft with the world; refused when its shape is wrong or a newer save is there."""
    draft, findings = draft_findings(document)
    if draft is None:
        raise PlaySectionsInvalidError(findings)
    written = draft.model_dump(mode="json", exclude_none=True)
    # A creature row that says nothing of how it plays is the creature as its lore has it: not kept.
    written["bestiary"] = [row for row in written.get("bestiary") or () if plays(row)]
    context = current_tenant()
    with unit_of_work(database) as work:
        world = require_world_writable(work, context, world_id)
        latest = work.world_scenarios.latest_world_revision(context, world_id)
        current = _current(world, _revision(latest))
        if canonical_hash(current) != expected_content_hash:
            raise ValueError(f"world_play_sections_conflict:expected={expected_content_hash}:current={canonical_hash(current)}")
        metadata = {**dict(world.get("metadata") or {}), PLAY_SECTIONS_KEY: {"document": written}}
        work.world_scenarios.replace_world_metadata(context, world_id, metadata)
        world = work.world_scenarios.get_world(context, world_id)
        openings = _openings(work, context, world_id)
        unsaid = _unsaid(work, context, world, _revision(latest))
        work.commit()
    return _view(world, _revision(latest), openings, unsaid)


def draft_play_sections_from_lore(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """World Forge's first draft from the latest revision's lore; nothing is saved."""
    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        if world is None:
            work.rollback()
            raise KeyError(f"world_not_found:{world_id}")
        latest = work.world_scenarios.latest_world_revision(context, world_id)
        work.rollback()
    revision = _revision(latest)
    if revision is None:
        raise ValueError(f"world_play_sections_need_a_published_revision:{world_id}")
    start = clean_text(dict(world.get("metadata") or {}).get("starting_location"))
    drafted = PlaySectionsDraft.model_validate(generate_play_sections(
        revision, start_location_id=start, genre=clean_text(world.get("genre")), world=world))
    return {"ok": True, "world_id": world_id, "document": drafted.model_dump(mode="json")}


def publish_play_sections(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """Publish the world with the author's draft and pin each of its openings to it, so the next campaign plays it:
    each scenario is repaired at its starting place (``repair_world_for_launch``); a world whose openings are still
    only lore has them prepared (``prepare_opening_scenarios_for_launch``). A draft naming what the world lacks is
    refused there; a reward nobody has said the kind of, here."""
    from .launch_repair_service import prepare_opening_scenarios_for_launch

    context = current_tenant()
    with unit_of_work(database) as work:
        world = work.world_scenarios.get_world(context, world_id)
        if world is None:
            work.rollback()
            raise KeyError(f"world_not_found:{world_id}")
        unsaid = _unsaid(work, context, world, _revision(work.world_scenarios.latest_world_revision(context, world_id)))
        if unsaid:  # a world's page alone asks this (Q-1136): one published before still starts and is repaired
            work.rollback()
            raise PlaySectionsRefused(unsaid)
        pins = []
        for scenario in work.world_library.iter_scenarios(context, world_id=world_id):
            revisions = work.world_library.list_scenario_revisions(context, str(scenario["id"]))
            start = clean_text(dict(revisions[0]["document"]).get("starting_location_id")) if revisions else ""
            if start:
                pins.append((str(scenario["id"]), start))
        work.rollback()
    if pins:
        kits = scenario_starting_kits(world_id, database=database)
        for scenario_id, start in pins:
            repair_world_for_launch(world_id, scenario_id=scenario_id, starting_location_id=start, database=database,
                                    starting_kit=kits.get(scenario_id))
    else:
        prepare_opening_scenarios_for_launch(world_id, database=database)
    return read_play_sections(world_id, database=database)


__all__ = [
    "PlaySectionsInvalidError",
    "draft_play_sections_from_lore",
    "publish_play_sections",
    "read_play_sections",
    "save_play_sections",
]

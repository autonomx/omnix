"""A campaign carried to another Omnix (RQ-8.6): exported as a save package, imported from one.

The package is format 8 (``build_campaign_save_package``): the campaign document as it loads, with its turns'
narrations. Its ``transfer`` section carries what the campaign plays from beside the document:

- its creation artifacts and its bible (the campaign's own lore);
- its binding to a world (the world, revision, release and opening it was launched from);
- its local maps as they stand (a drawn room's grid with its definition: the campaign's own, made from a design kept
  outside the document), and its canonical narrative responses;
- each turn the player chose another take for, with that take (takes-inspector-pacing-settings.md, part 1), so the
  words read the same after a move; a turn showing its first telling needs nothing more than its response;
- the proposals still pending for its next turn to fold in (EV-11);
- the written lines of the overheard conversations its document lists (ambient-talk.md, 8), imported closed: an
  imported row has no claims and never reads pending.

Importing writes all of it in one transaction, under the campaign's own id. A campaign already in this library is
refused (``rpg_campaign_already_in_library``): its ids run through its document, and a copy under another id is
not offered. A campaign bound to a world needs that world's revision and release here (installed from its
bundle) and, a world made elsewhere, adopted here (``rpg_campaign_world_not_adopted``), else it is refused
(``rpg_campaign_world_not_installed``); a document newer than this Omnix is refused as
everywhere (``rpg_campaign_requires_newer_omnix``, 503). The history of turns before the export stays behind: the
imported campaign starts its history at the revision it arrives with, kept whole as its first snapshot.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.persistence.quick_start_rows import QUICK_START_PREFIX
from app.apps.rpg.world.map_grid_contracts import GridMapDefinition, with_grid_definition_hashes
from app.apps.rpg.world.map_interior_grid import DRAWN_PREFIX
from app.persistence.unit_of_work import unit_of_work

TRANSFER_VERSION = "rpg_campaign_transfer_v1"


class CampaignTransferRefused(ValueError):
    """An import this library cannot take; the message is its code and subject (``code:subject``)."""


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def export_campaign(session_id: str) -> dict[str, Any]:
    """The campaign as a save package with what it plays from; KeyError when it is not in this library."""
    from app.apps.rpg.foundation.persistence.package_builder import build_campaign_save_package
    from app.apps.rpg.session.persistence.session_records import _context, _database, load_session_from_postgres

    document = load_session_from_postgres(session_id)
    if document is None:
        raise KeyError(f"session_not_found:{session_id}")
    database = _database()
    context = _context(database)
    with unit_of_work(database) as work:
        artifacts = work.rpg.get_campaign_artifacts(context, session_id)
        bible = work.campaign_bibles.get(context, session_id)
        binding = work.world_scenarios.get_campaign_binding(context, session_id)
        maps = work.map_instances.list_instances(context, session_id)
        # A drawn room's grid is the campaign's own, made from a design outside the document: it travels with it.
        drawn = {(row["map_id"], row["definition_revision"]): work.map_instances.get_definition(
            context, row["map_id"], row["definition_revision"]) for row in maps
            if str(row["map_id"]).startswith(DRAWN_PREFIX)}
        responses = work.narrative_responses.list_campaign(context, session_id, limit=2_000)
        takes = work.rpg_narration_takes.exported(context, session_id)
        proposals = work.rpg_proposals.pending(context, session_id, through_revision=2**31 - 1)
        talk_lines = work.rpg_talk_lines.written(context, session_id, _talk_listed(document))
        # The chronicle's rows on the current line of descent only (living-world.md, section 5, Q-463).
        stored = work.rpg.get_campaign(context, session_id, read_only=True) or {}
        chronicle = work.rpg_chronicle.on_line(context, session_id, int(stored.get("revision") or 0))
        work.rollback()
    package = build_campaign_save_package(document)
    package["transfer"] = {
        "format_version": TRANSFER_VERSION,
        "campaign_id": session_id,
        "creation_artifacts": artifacts,
        "campaign_bible": (
            {key: bible[key] for key in ("document", "provenance", "consistency_report", "completeness")}
            if bible is not None else None
        ),
        "world_binding": binding,
        "map_instances": [
            {**{key: row[key] for key in ("map_instance_id", "location_id", "map_id", "definition_revision",
                                          "definition_hash", "snapshot")},
             **({"definition": dict(grid["document"])}
                if (grid := drawn.get((row["map_id"], row["definition_revision"]))) is not None else {})}
            for row in maps
        ],
        "narrative_responses": [response.as_dict() for response in responses],
        "narration_takes": takes,
        "proposals": [{key: row[key] for key in ("proposal_id", "kind", "source", "reason", "payload")}
                      for row in proposals],
        "talk_lines": [{key: row[key] for key in ("conversation_id", "revision", "minute", "lines")}
                       for row in talk_lines],
        "chronicle": [{key: value for key, value in row.items() if key not in ("revision", "ordinal")}
                      for row in reversed(chronicle)],  # oldest first
    }
    return package


def _talk_listed(document: Any) -> list[str]:
    """The conversations a campaign document lists (``open``, ``heard``, ``recent``): only their lines travel."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.ambient_talk import records

    simulation = sections.simulation_state_of(document) if isinstance(document, Mapping) else None
    return [str(row["id"]) for row in records(simulation or {}) if row.get("id")]


def _talk_rows(transfer: Mapping[str, Any], listed: list[str]) -> list[dict[str, Any]]:
    """The package's written lines, for the conversations its document lists, each line a speaker and a text."""
    found: list[dict[str, Any]] = []
    for row in transfer.get("talk_lines") or ():
        row = _mapping(row)
        lines = [{"speaker": str(line.get("speaker") or "")[:200], "text": str(line.get("text") or "")[:1000]}
                 for line in (row.get("lines") or ())[:6] if isinstance(line, Mapping)]
        if str(row.get("conversation_id") or "") in listed and lines:
            found.append({**row, "lines": lines})
    return found


def _chosen_takes(transfer: Mapping[str, Any], campaign_id: str, told: set[str]) -> list[tuple[dict[str, Any], str]]:
    """The package's chosen takes, each with its words' hash: those of a turn (``told``) whose first telling came too."""
    from app.apps.rpg.foundation.persistence.rpg_narration_take_repository import LAST_TAKE
    from app.apps.rpg.narration.narrative_engine.serialization import canonical_response_from_dict
    from app.apps.rpg.narration.narration_style import STYLES

    found: list[tuple[dict[str, Any], str]] = []
    for raw in transfer.get("narration_takes") or ():
        row = _mapping(raw)
        response = canonical_response_from_dict(_mapping(row.get("response")))
        take, revision = int(row.get("take") or 0), int(row.get("revision") or 0)
        if (response.campaign_id != campaign_id or response.turn_id != str(row.get("turn_id") or "")
                or response.turn_id not in told or not response.blocks or not 2 <= take <= LAST_TAKE or revision < 0):
            continue
        style = str(row.get("style") or "")
        found.append(({**row, "take": take, "revision": revision, "style": style if style in STYLES else "",
                       "response": response.as_dict()}, response.content_hash))
    return found


def import_campaign(package: Any) -> dict[str, Any]:
    """Write the package's campaign into this library under its own id; the session as it now loads."""
    from app.apps.rpg.narration.narrative_engine.serialization import canonical_response_from_dict
    from app.apps.rpg.session.campaign_state import load_campaign_save_package
    from app.apps.rpg.session.persistence.session_records import (
        _campaign_id,
        _context,
        _database,
        load_session_from_postgres,
        save_session_to_postgres,
    )

    document = load_campaign_save_package(package)
    if document is None:
        raise CampaignTransferRefused("rpg_campaign_package_without_campaign:")
    transfer = _mapping(_mapping(package).get("transfer"))
    campaign_id = _campaign_id(document)
    binding = _mapping(transfer.get("world_binding"))
    if not binding and campaign_id.startswith(QUICK_START_PREFIX):
        # Without a binding a quick start's campaign counts as never opened, and no list shows it.
        binding = _mapping(_mapping(document.get("state")).get("world_binding"))
        if not binding:
            raise CampaignTransferRefused("rpg_campaign_world_not_installed:")
    bible = _mapping(transfer.get("campaign_bible"))
    database = _database()
    context = _context(database)
    with unit_of_work(database) as work:
        if work.rpg.get_campaign(context, campaign_id) is not None:
            raise CampaignTransferRefused(f"rpg_campaign_already_in_library:{campaign_id}")
        if binding:
            world_id = str(binding.get("world_id") or "")
            revision = int(binding.get("world_revision") or 0)
            release = int(binding.get("world_release") or 0)
            if (work.world_scenarios.get_world_revision(context, world_id, revision) is None
                    or work.world_scenarios.get_world_release(context, world_id, revision, release) is None):
                raise CampaignTransferRefused(f"rpg_campaign_world_not_installed:{world_id}")
            from app.apps.rpg.genesis.worlds.world_adoption import shared_world_state

            world = work.world_scenarios.get_world(context, world_id) or {}
            state = shared_world_state(world)
            if state["shared"] and not state["adopted"]:  # a world made elsewhere is played once it is adopted here
                raise CampaignTransferRefused(f"rpg_campaign_world_not_adopted:{world_id}")
        from app.apps.rpg.session.upgrades.hero_record import hydrate_hero

        save_session_to_postgres(hydrate_hero(document), work=work)
        for kind, artifact in sorted(_mapping(transfer.get("creation_artifacts")).items()):
            work.rpg.put_campaign_artifact(context, campaign_id=campaign_id, kind=kind, document=_mapping(artifact))
        if bible:
            work.campaign_bibles.put(
                context,
                campaign_id=campaign_id,
                document=_mapping(bible.get("document")),
                expected_revision=0,
                provenance={**_mapping(bible.get("provenance")), "imported": True},
                consistency_report=_mapping(bible.get("consistency_report")),
                completeness=_mapping(bible.get("completeness")),
            )
        if binding:
            work.world_scenarios.bind_campaign(
                context,
                campaign_id=campaign_id,
                world_id=str(binding["world_id"]),
                world_revision=int(binding["world_revision"]),
                world_release=int(binding["world_release"]),
                scenario_id=str(binding.get("scenario_id") or ""),
                scenario_revision=int(binding.get("scenario_revision") or 0),
                binding=binding,
            )
        from app.apps.rpg.session.site_maps import store_all_site_maps

        # The grids of the campaign's own sites (EV-10), rebuilt from its document, before the instances on them.
        store_all_site_maps(work, context, campaign_id=campaign_id, document=document)
        for row in transfer.get("map_instances") or ():
            row = _mapping(row)
            grid = _mapping(row.get("definition"))
            if grid and str(row["map_id"]).startswith(f"{DRAWN_PREFIX}{campaign_id}:"):  # a drawn room's grid
                checked = GridMapDefinition.model_validate(dict(grid))
                if (with_grid_definition_hashes(checked).definition_hash != checked.definition_hash
                        or checked.map_id != str(row["map_id"])):
                    raise CampaignTransferRefused(f"rpg_campaign_map_definition_invalid:{row['map_id']}")
                work.map_instances.put_definition(
                    context, map_id=checked.map_id, definition_revision=checked.definition_revision,
                    world_id=checked.world_id, world_revision=checked.world_revision,
                    document=checked.model_dump(mode="json"), definition_hash=checked.definition_hash,
                    semantic_interface_hash=checked.semantic_interface_hash, campaign_id=campaign_id)
            work.map_instances.create_instance(
                context,
                map_instance_id=str(row["map_instance_id"]),
                campaign_id=campaign_id,
                location_id=str(row["location_id"]),
                map_id=str(row["map_id"]),
                definition_revision=int(row["definition_revision"]),
                definition_hash=str(row["definition_hash"]),
                snapshot=_mapping(row.get("snapshot")),
            )
        told: set[str] = set()
        for raw in transfer.get("narrative_responses") or ():
            told.add(work.narrative_responses.save(context, canonical_response_from_dict(_mapping(raw))).turn_id)
        for row, content_hash in _chosen_takes(transfer, campaign_id, told):
            work.rpg_narration_takes.put_imported(context, campaign_id, row, content_hash=content_hash)
        for row in transfer.get("proposals") or ():  # pending: the imported campaign's next turn folds them in
            row = _mapping(row)
            work.rpg_proposals.put(context, campaign_id=campaign_id, proposal_id=str(row["proposal_id"]),
                                   kind=str(row["kind"]), source=str(row["source"]), after_revision=0,
                                   payload=_mapping(row.get("payload")), reason=str(row.get("reason") or ""))
        work.rpg_talk_lines.put_imported(context, campaign_id, _talk_rows(transfer, _talk_listed(document)))
        # The chronicle's rows at the import's own revision, the new campaign's root; cleaned as a turn's are.
        imported = work.rpg.get_campaign(context, campaign_id) or {}
        work.rpg_chronicle.put_imported(context, campaign_id, int(imported.get("revision") or 0),
                                        [_mapping(row) for row in list(transfer.get("chronicle") or ())[-2000:]])
        work.commit()
    session = load_session_from_postgres(campaign_id)
    return {"ok": True, "session_id": campaign_id, "session": session}


__all__ = ["CampaignTransferRefused", "TRANSFER_VERSION", "export_campaign", "import_campaign"]

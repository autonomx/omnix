"""How a world World Forge wrote plays, drafted from its lore as part of its publication (docs/rpg/design/world-forge.md, 4c).

The editor's "Draft from the lore" (``play_section_generation``) writes out what launch would infer, and more: a
broker of paid work, who answers for which group, what two people both know, who keeps the peace, the trades' and the
news' own words. An author who never opened that page had none of it. So a generated world whose author has saved no
sections is published with that draft; once they save theirs, theirs is the whole of it.

Two sections are left as the lore has them. A creature's drafted row is the numbers launch reads from its threat, and a
quest's is a bare "Go to" and "Report back", which would stand in the log in place of the objective its writer gave it.

A draft never stops a publication: a section that would is left out and told (``DRAFTED_LEFT_OUT`` in the revision's
provenance, ``forged_notes``). Pure and deterministic: the same lore gives the same sections.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict, safe_list

from .contracts import WorldRevisionDocument
from .play_section_generation import generate_play_sections
from .semantic_validation import play_section_release_findings
from .world_play_sections import NAMES_PRICES, PlaySectionsDraft, play_sections_document, with_play_sections

DRAFTED = "drafted_play_sections"  # the sections a publication drafted, in the revision's provenance
DRAFTED_LEFT_OUT = "drafted_play_sections_left_out"
_SECTIONS = ("economy", "routines", "knowledge", "pressures", "brokers", "watch", "word", "professions")


def _providers(canon: Mapping[str, Any]) -> list[Any]:
    return safe_list(safe_dict(canon.get("economy")).get("providers"))


def _drafted(canon: Mapping[str, Any], draft: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """What the draft adds to the canon, by section: only where the world wrote none, and of the economy only its
    sellers (the world's money, laws and seasons stand). A broker comes with whoever keeps it for its group."""
    full = with_play_sections(canon, PlaySectionsDraft.model_validate(draft))
    found: dict[str, dict[str, Any]] = {}
    for section in _SECTIONS:
        if section == "economy":
            if _providers(full) and not _providers(canon):
                found[section] = {section: {**safe_dict(canon.get(section)), "providers": _providers(full)}}
        elif full.get(section) and not canon.get(section):
            found[section] = {section: full[section]}
    if "brokers" in found:
        written = play_sections_document(canon)["group_members"]
        found["brokers"]["group_members"] = [*safe_list(canon.get("group_members")),
                                             *(row for row in draft.get("group_members", ()) if row not in written)]
    return found


def forged_play_sections(revision: WorldRevisionDocument, world: Mapping[str, Any], *,
                         priced: bool = False) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """The revision's canon with the sections its lore gives and nobody wrote, and what its provenance says of them:
    those drafted, and those left out because the world could not be published with them. ``priced``: the world's
    things owe their prices in points (``names_prices``), as its publication will be checked."""
    canon = dict(revision.canon)

    def findings(tried: Mapping[str, Any]) -> set[str]:
        checked = {**tried, **({NAMES_PRICES: True} if priced else {})}
        return set(play_section_release_findings(revision.model_copy(update={"canon": checked}), world))

    start = clean_text(safe_dict(world.get("metadata")).get("starting_location"))
    added = _drafted(canon, generate_play_sections(revision, start_location_id=start,
                                                   genre=clean_text(world.get("genre")), world=world))
    if not added:
        return canon, {}
    already = findings(canon)  # what is wrong with the world itself isn't the draft's to answer for
    whole = {**canon, **{key: value for rows in added.values() for key, value in rows.items()}}
    left_out: list[str] = []
    if not findings(whole) <= already:
        whole = canon
        for section, rows in added.items():
            tried = {**whole, **rows}
            if findings(tried) <= already:
                whole = tried
            else:
                left_out.append(section)
    kept = [section for section in added if section not in left_out]
    return whole, {**({DRAFTED: kept} if kept else {}), **({DRAFTED_LEFT_OUT: left_out} if left_out else {})}


__all__ = ["DRAFTED", "DRAFTED_LEFT_OUT", "forged_play_sections"]

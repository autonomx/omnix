"""What the narrative writer is told of the scene so far and of the moment (docs/rpg/design/scene-prose.md, 1).

Presentation context only: the writer reads it to continue the scene (``scene_so_far``) and to keep its ambient
detail true to the hour and the place (``moment``). Neither is a claim, neither is stored, and ``scene_so_far`` is
kept out of the narrative request's identity (``narrative_engine/idempotent_service``): a turn narrated after its
commit may finish writing after the next turn began, so a re-narration may read it differently.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE, WITNESSED
from app.apps.rpg.rules.dialogue.scene import SMALL_TALK
from app.apps.rpg.rules.noticing import may_have

logger = logging.getLogger(__name__)

SO_FAR = 2  # the interactions before this one the writer is shown
SO_FAR_CHARS = 1_200  # each one's text, at most


def scene_so_far(session: Mapping[str, Any], interaction_id: str = "", people: Iterable[str] = (), *,
                 to_a_person: bool = False) -> list[str]:
    """What the last ``SO_FAR`` interactions before ``interaction_id`` showed, oldest first: each one's narration and
    what was said in it. A turn narrated after its commit keeps no narration in the document (roadmap §4.1), so its
    words are the telling it shows (``narration/chosen_response.py``), as on the play screen
    (``turn/narration_timing.with_narrations``); one that cannot be read is told by the game's own plain line. Each only if
    all of ``people`` were there for it and missed nothing in it (conduct-and-character.md, step 1b): whoever's line is
    written, or everyone in the scene the narrator tells. One left out is not made up for by an older one.
    ``to_a_person``: for the writer of a person's line, so without a turn that told the hero why something came about:
    the cause is the hero's alone, in the narrator's words as well (delayed-consequences.md, 8); and without one told of a
    hero whom somebody there took for another (stealth-and-intrigue.md, 18)."""
    told: list[str] = []
    people = [person for person in people if person]
    rows = [row for row in _before(session, interaction_id)
            if not (to_a_person and (row.get("told_cause") is True or row.get(TOLD_GUISE) is True))
            and may_have(row, people)]
    tellings = _tellings(session, rows)
    for row in rows:
        text = _shown(tellings.get(_s(row.get("interaction_id")), _d(row.get("visible_response"))))
        if text:  # small talk the hero joined stands under its own heading (npc-chatter.md, 6)
            told.append((f"[{SMALL_TALK}]\n" if row.get("small_talk") else "") + text[:SO_FAR_CHARS])
    return told


def told_why(session: Mapping[str, Any], interaction_id: str = "") -> bool:
    """Whether one of the interactions before this one told the hero why something came about."""
    return any(row.get("told_cause") is True for row in _before(session, interaction_id))


def _before(session: Mapping[str, Any], interaction_id: str) -> list[Mapping[str, Any]]:
    rows = [row for row in _l(_d(_sections.runtime_state_of(session)).get("recent_interactions"))
            if isinstance(row, Mapping)]
    ids = [_s(row.get("interaction_id")) for row in rows]
    if interaction_id and interaction_id in ids:
        rows = rows[: ids.index(interaction_id)]
    return rows[-SO_FAR:]


def witnesses_of(session: Mapping[str, Any], interaction_id: str) -> dict[str, Any]:
    """Who was there for the turn ``interaction_id`` names and who missed something in it, as its event keeps them."""
    return next((_d(row.get(WITNESSED)) for row in _l(_d(_sections.runtime_state_of(session)).get("recent_interactions"))
                 if isinstance(row, Mapping) and interaction_id and row.get("interaction_id") == interaction_id), {})


def _tellings(session: Mapping[str, Any], rows: list[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """What the player read of each of ``rows`` whose words were not committed with it, by interaction id: the telling
    the turn shows. Such a row itself holds at most the game's own plain line. All are read at once, on the turn's path."""
    campaign_id = _s(_d(session.get("manifest")).get("session_id"))
    wanted = [_s(row.get("interaction_id")) for row in rows
              if row.get("interaction_id") and not row.get("narrative_response_id")]
    if not campaign_id or not wanted:
        return {}
    try:
        from app.apps.rpg.narration.chosen_response import chosen_responses
        from app.apps.rpg.narration.narrative_engine.projections import canonical_consumer_bundle

        return {turn_id: _d(canonical_consumer_bundle(response).get("visible_response"))
                for turn_id, response in chosen_responses(campaign_id, wanted).items()}
    except Exception:  # presentation context only: a turn without it is still narrated
        logger.warning("rpg_scene_so_far_unreadable campaign=%s", campaign_id, exc_info=True)
        return {}


def _shown(visible: Mapping[str, Any]) -> str:
    """The narration, then each line said, as the player read them."""
    parts = [_s(visible.get("narration")).strip()]
    for message in _l(visible.get("messages")):
        text = _s(_d(message).get("text")).strip()
        if not text or _d(message).get("in_scene") is True:  # an answer told in the scene is not told again
            continue
        speaker = _label(_s(_d(message).get("speaker")).strip())
        parts.append(f"{speaker}: {text}" if speaker else text)
    return "\n".join(part for part in parts if part)


def _label(speaker: str) -> str:
    """A speaker as a reader names them: a row patched from the response table holds their id ("ent:actors:oren-pike"),
    told by its last part ("Oren pike")."""
    if ":" not in speaker or " " in speaker:
        return speaker
    words = speaker.rsplit(":", 1)[-1].replace("-", " ").replace("_", " ").strip()
    return words[:1].upper() + words[1:] if words else ""


def moment(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The part of the day and whether the hero is indoors, so ambient detail fits them (no sun at midnight, no wind
    in a cellar); a ruin has no indoors."""
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.dialogue.scene import part_of_day
    from app.apps.rpg.rules.places.condition import ruined
    from app.apps.rpg.rules.survival import BUILDINGS, land_of

    here = routines.hero_location(simulation)
    place = _d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(here))
    return {"part_of_day": part_of_day(routines.clock(simulation)),
            "indoors": _s(land_of(place).get("kind")) in BUILDINGS and not ruined(simulation, here)}


__all__ = ["SO_FAR", "moment", "scene_so_far", "told_why", "witnesses_of"]

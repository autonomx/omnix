"""What the game master reads of the chronicle (docs/rpg/design/living-world.md, sections 5 and 6; Q-461).

A bounded digest of the counting rows (the current line of descent): the 12 most notable of the last season, and
those naming the scene's people or its settlement, at most 20 in all, newest first, each its day and its text. It
goes into the direction, area, story and arc calls as ``CHRONICLE``, inside the fenced world data, so it is context
for proposing and never an instruction; every proposal is still folded by its owning rule. The narrator is never
given it. An offence of the hero's that no one has named them for has no doer here: a person the model writes must not
know who did it. A read that fails gives nothing: the calls go on without it.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections

logger = logging.getLogger(__name__)
NOTABLE_MOST, DIGEST_MOST = 12, 20
READ_MOST = 400  # the newest rows read to choose from
RULE = ("CHRONICLE, when given, is what has happened in the world lately, newest first: context for what you "
        "propose, to build on and never to contradict. ")


def chosen(simulation: Mapping[str, Any], rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The digest from the rows on the line, newest first: the last season's most notable, then the scene's."""
    from app.apps.rpg.rules.family.lives import season_at
    from app.apps.rpg.rules.routines import present_now
    from app.apps.rpg.rules.word.records import day_of
    from app.apps.rpg.rules.word.travel import unit

    today = day_of(simulation)
    season = season_at(simulation, today)
    since = today - season["length"]
    place, people = present_now(simulation)
    here = unit(_d(_sections.world_model_of(simulation)), place) if place else ""
    indexed = list(enumerate(rows))
    recent = [(index, row) for index, row in indexed if int(row.get("day") or 0) >= since]
    notable = sorted(recent, key=lambda item: (-int(item[1].get("weight") or 0), item[0]))[:NOTABLE_MOST]
    picked = {index for index, _ in notable}
    for index, row in indexed:
        if len(picked) >= DIGEST_MOST:
            break
        if set(map(_s, _l(row.get("subjects")))) & set(people) or (here and _s(row.get("settlement")) == here):
            picked.add(index)
    return [{"day": int(rows[index].get("day") or 0), "text": _s(rows[index].get("text"))}
            for index in sorted(picked)[:DIGEST_MOST] if _s(rows[index].get("text"))]


def digest(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The campaign's digest, read from its chronicle; [] when it has none or the read fails."""
    from app.apps.rpg.rules.contracts import secrets_held
    from app.apps.rpg.rules.secrets import for_the_model

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    return list(for_the_model(chosen(simulation, on_line(document)), list(secrets_held(world.get("npcs")))))


def on_line(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The rows of the campaign's chronicle, newest first, each as the world knows it; [] as ``digest``."""
    from app.apps.rpg.rules.chronicle import as_read, as_the_world_knows
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    manifest = _d(document.get("manifest"))
    session_id = _s(manifest.get("session_id") or manifest.get("id"))
    if not session_id:
        return []
    simulation = _d(_sections.simulation_state_of(document))
    try:
        with unit_of_work() as work:
            context = current_tenant()
            campaign = work.rpg.get_campaign(context, session_id, read_only=True) or {}
            rows = work.rpg_chronicle.on_line(context, session_id, int(campaign.get("revision") or 0),
                                              limit=READ_MOST)
    except Exception:
        logger.warning("rpg_chronicle_digest_failed session=%s", session_id, exc_info=True)
        return []
    return list(as_the_world_knows(simulation, as_read(simulation, rows)))


def with_chronicle(context: dict[str, Any], document: Mapping[str, Any]) -> dict[str, Any]:
    """``context`` with ``CHRONICLE`` added when the campaign has any."""
    rows = digest(document)
    return {**context, "CHRONICLE": rows} if rows else context


__all__ = ["DIGEST_MOST", "NOTABLE_MOST", "RULE", "chosen", "digest", "on_line", "with_chronicle"]

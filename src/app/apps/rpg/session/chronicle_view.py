"""The journal's *Chronicle* (docs/rpg/design/living-world.md, section 5; Q-460): the counting rows the hero knows,
grouped by the world's seasons, newest first. A row is known when the hero heard its word, it is ``witnessed``, or it
is their own quest or story; once the campaign has ended (a finale completed, a hardcore defeat) the whole chronicle
opens. Read only: the rows live outside the document (``omnix_rpg_chronicle``), on the current line of descent.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import calendar_figures, day_of_year_for
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, word_book as word_state
from app.apps.rpg.rules.chronicle import as_read, heros_deed, known
from app.apps.rpg.rules.conduct.telling import page
from app.apps.rpg.rules.family.lives import season_at

logger = logging.getLogger(__name__)
SHOWN_MOST = 400  # the rows the page shows, newest first


def ended(simulation: Mapping[str, Any]) -> bool:
    """Whether the campaign has ended: a finale completed, or the hero's hardcore defeat."""
    quests = _l(_d(_sections.quest_state_of(simulation)).get("quests"))
    if any(_s(_d(row).get("tier")) == "finale" and _s(_d(row).get("status")) == "completed" for row in quests):
        return True
    defeat = _d(_d(_sections.combat_state_of(simulation)).get("defeat"))
    return defeat.get("hardcore") is True and defeat.get("ended") is True


def _season(simulation: Mapping[str, Any], day: int) -> tuple[int, str]:
    from app.apps.rpg.foundation.core.seasons import season_on

    calendar = _d(_d(_sections.environment_of(simulation)).get("calendar"))
    figures = calendar_figures(calendar)
    year, _ = day_of_year_for(day, days_per_year=figures["days_per_year"], opening_day=figures["opening_day"])

    return season_at(simulation, day)["index"], f"{season_on(day, calendar).replace('_', ' ').title()}, year {year}"


def season_words(simulation: Mapping[str, Any], day: int) -> str:
    """A day's season and year, as the page heads them."""
    return _season(simulation, day)[1]


def deed_key(row: Mapping[str, Any]) -> str:
    """Names a row for good: its revision and its place among that turn's rows."""
    return f"{int(row.get('revision') or 0)}:{int(row.get('ordinal') or 0)}"


def grouped(simulation: Mapping[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows as the page shows them: seasons newest first, each with its rows newest first."""
    seasons: dict[int, dict[str, Any]] = {}
    for row in rows[:SHOWN_MOST]:
        index, label = _season(simulation, int(row.get("day") or 0))
        seasons.setdefault(index, {"label": label, "rows": []})["rows"].append(
            {"day": int(row.get("day") or 0), "kind": _s(row.get("kind")), "act": _s(row.get("act")),
             "text": _s(row.get("text")), "cause": _s(row.get("cause")), "deed": deed_key(row) if heros_deed(simulation, row) else ""})
    return [seasons[index] for index in sorted(seasons, reverse=True)]


def known_rows(session_id: str, document: Mapping[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    """Whether the campaign has ended, and the rows the hero knows, newest first."""
    from app.persistence.unit_of_work import unit_of_work
    from app.runtime.tenant_context import current_tenant

    simulation = _d(_sections.simulation_state_of(document))
    over = ended(simulation)
    try:
        with unit_of_work() as work:
            context = current_tenant()
            campaign = work.rpg.get_campaign(context, session_id, read_only=True) or {}
            rows = work.rpg_chronicle.on_line(context, session_id, int(campaign.get("revision") or 0))
    except Exception:
        logger.warning("rpg_chronicle_read_failed session=%s", session_id, exc_info=True)
        rows = []
    return over, known(as_read(simulation, rows), set(word_state.part(simulation, word_state.HEARD)), ended=over)


def chronicle(session_id: str, document: Mapping[str, Any]) -> dict[str, Any]:
    """The page: ``{"ended", "seasons": [{"label", "rows": [{"day", "kind", "act", "text", "cause", "deed"}]}],
    "your_character"}``. ``deed`` names a row a song can be made of, and is empty for others. The last is the campaign's
    last page, once it has ended: what the hero's deeds said of them, read from their conduct each time and never a row
    of the chronicle (conduct-and-character.md, section 4)."""
    simulation = _d(_sections.simulation_state_of(document))
    over, shown = known_rows(session_id, document)
    return {"ended": over, "seasons": grouped(simulation, shown), "your_character": page(simulation) if over else []}


__all__ = ["SHOWN_MOST", "chronicle", "deed_key", "ended", "grouped", "known_rows", "season_words"]

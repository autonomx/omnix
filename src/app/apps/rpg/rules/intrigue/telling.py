"""What the narrator is told of a hero who goes as somebody else (stealth-and-intrigue.md, section 18): both names, who
takes them for whom, and who looks uneasy. Who has seen through it and hasn't shown it is told of in the words it has for
the fooled, or its text would give them away. Pure."""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, intrigue_book as B
from app.apps.rpg.rules.intrigue import state as S
from app.apps.rpg.rules.intrigue.reading import whom_of
from app.apps.rpg.rules.intrigue.seen_as import disguised


def _as(look: str, name: str) -> str:
    return ", ".join(part for part in (name, look) if part) or "a stranger"


def goes_as(simulation: Mapping[str, Any]) -> str:
    """How the hero goes now: "Tam Reeve, a porter", "a hooded stranger", or "" as themself."""
    from app.apps.rpg.rules.intrigue.names import in_use

    look, name = S.words(simulation, S.worn(simulation)), in_use(simulation)
    return _as(look, name) if look or name else ""


def for_the_narrator(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """``goes_as``, ``taken_in`` (each awake person here and whom they take the hero for), ``uneasy`` (who sees that
    something is wrong and not who it is) and the ``hero`` 's own name; {} for a hero who goes as themself."""
    from app.apps.rpg.rules.crime.law import today
    from app.apps.rpg.rules.dialogue.asks import person_name
    from app.apps.rpg.rules.noticing import here_now

    if not disguised(simulation):
        return {}
    look, day = S.look_now(simulation), today(simulation)
    taken_in: list[dict[str, str]] = []
    uneasy: list[dict[str, str]] = []
    for npc_id in here_now(simulation)["awake"]:
        whom = whom_of(simulation, npc_id)
        if whom.openly:
            continue
        who = {"npc_id": npc_id, "name": person_name(simulation, npc_id)}
        taken_in.append({**who, "take_them_for": _as(S.words(simulation, whom.look), whom.name)})
        row = S.looked(simulation, npc_id, look)
        if row.get("seen") == B.WARY and int(row.get("day") or 0) == day:
            uneasy.append(who)
    hero = _s(_d(_sections.player_state_of(simulation)).get("name"))
    return {"goes_as": goes_as(simulation), "hero": hero, "taken_in": taken_in, "uneasy": uneasy}


def before_the_court(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The hero's hearing while it goes on: where, who judges, and the charges with what was read out for each."""
    from app.apps.rpg.rules.crime import court
    from app.apps.rpg.rules.crime.court_card import hearing_card

    row = court.hearing(simulation)
    if not court.is_open(row):
        return {}
    card = hearing_card(simulation)
    return {"place": card["place"], "judge": court.person(simulation, _s(row.get("judge_id"))),
            "charges": [{key: charge[key] for key in ("offence", "evidence")} for charge in card["charges"]]}


__all__ = ["before_the_court", "for_the_narrator", "goes_as"]

"""The play screen's broker cards (guilds-and-fixers.md, section 17): read from the campaign, never written.

One card per broker the hero knows: one they stand at, one they belong to, or one whose board they have seen. A
broker with no keeper yet stays hidden until its town is peopled (section 15). Renown is told in words, never the
numbers. Each request is a card the turn plays (``family`` "broker", the request's id as its target), as the scene
lists them (``dealings.choices``), so the screen offers only what a turn would accept.
"""
from __future__ import annotations

from typing import Any, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import broker_book as B
from app.apps.rpg.rules.brokers import board as Board
from app.apps.rpg.rules.brokers import dealings as D
from app.apps.rpg.rules.brokers import jobs as J
from app.apps.rpg.rules import broker_ladder as L
from app.apps.rpg.rules.brokers import members as M
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W


def _known(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    broker_id = _s(row.get("id"))
    return W.kept(row) and (W.at_post(simulation, row) or bool(S.record(simulation, broker_id))
                            or bool(S.board(simulation, broker_id)))


def _standing(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    broker_id = _s(row.get("id"))
    index = L.hero_index(simulation, row)
    if index < 0:
        return {"member": False, "grade": "", "standing": ""}
    offered = _d(S.record(simulation, broker_id).get(B.PROMOTION))
    promotion = ""
    if offered:
        grade = L.label(row, L.index_of(row, _s(offered.get("grade"))))
        promotion = (f"{grade}: yours to take" if offered.get("passed") is True
                     else f"{grade}: once the test is passed")
    return {"member": True, "grade": L.label(row, index),
            "standing": L.words(row, S.renown(simulation, broker_id), index), "promotion": promotion}


def told_standing(simulation: Mapping[str, Any]) -> list[str]:
    """Where the hero stands with each broker they know, for one who asks: their grade, or what joining still asks."""
    lines = []
    for row in W.brokers(simulation):
        if not _known(simulation, row):
            continue
        held, name = _standing(simulation, row), W.name(row)
        if held["member"]:
            lines.append(f"With {name}, your {W.word(row, 'grade')} is {held['grade']!r}: {held['standing']}.")
            continue
        asks = M.joining_asks(simulation, row)
        lines.append(f"You don't belong to {name}. To {W.word(row, 'join')} them you "
                     + (f"still need {' and '.join(asks)}." if asks else "need only ask."))
    return lines


def told_boards(simulation: Mapping[str, Any]) -> list[str]:
    """Where the brokers the hero knows do business, for one who asks for work where none of them is (section 8)."""
    world = _d(_sections.world_model_of(simulation))
    lines = []
    for row in W.brokers(simulation):
        if not _known(simulation, row):
            continue
        places = [_s(_d(_d(world.get("locations")).get(_s(place))).get("name")) for place in row.get("location_ids") or ()]
        keepers = [_s(_d(_d(world.get("npcs")).get(npc)).get("name")) for npc in W.keepers(row)]
        found = " and ".join(filter(None, places)) if W.channel(row) == "board" else ""
        if found:
            lines.append(f"The {W.word(row, 'board')} of {W.name(row)} hangs at {found}, not here.")
        elif any(keepers):
            lines.append(f"{W.opening_name(row)} deals through {' and '.join(filter(None, keepers))}, who isn't here.")
    return lines or ["No board of paid work hangs here, and you know of none elsewhere."]


def _held(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[dict[str, Any]]:
    broker_id = _s(row.get("id"))
    reportable, owed = set(J.reportable(simulation, broker_id)), set(J.owed(simulation, broker_id))
    out = []
    for job_id, job in S.running_jobs(simulation, broker_id):
        quest = S.quest_of(simulation, _s(job.get("quest_id")))
        out.append({"job_id": job_id, "quest_id": _s(job.get("quest_id")), "title": _s(quest.get("title")),
                    "reportable": job_id in reportable, "owed": job_id in owed})
    for job_id in sorted(owed - {job_id for job_id, _job in S.running_jobs(simulation, broker_id)}):
        quest = S.quest_of(simulation, _s(_d(S.taken(simulation).get(job_id)).get("quest_id")))
        out.append({"job_id": job_id, "quest_id": _s(quest.get("id")), "title": _s(quest.get("title")),
                    "reportable": False, "owed": True})
    return out


def _requests(choices: list[tuple[str, str]], broker_id: str) -> list[dict[str, Any]]:
    out = []
    for target_id, name in choices:
        request, subject = D.parsed(target_id)
        if subject.partition("|")[0] == broker_id:  # the broker's own id, or one of its jobs' (``<broker>|<job>``)
            out.append({"request": request, "label": name, "command": f"I {name[0].lower()}{name[1:]}.",
                        "card": {"family": "broker", "target_id": target_id}})
    return out


def brokers_view(simulation: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The brokers the hero knows, each with its standing, its board as last seen and what can be asked of it now."""
    choices = D.choices(simulation)
    cards = []
    for row in W.brokers(simulation):
        if not _known(simulation, row):
            continue
        broker_id = _s(row.get("id"))
        board = Board.board_view(simulation, row) if S.board(simulation, broker_id) else {"jobs": [], "previews": []}
        cards.append({
            "id": broker_id, "name": W.name(row), "channel": W.channel(row),
            "words": {key: W.word(row, key) for key in ("broker", "keeper", "job", "jobs", "board", "grade", "member", "report")},
            "here": W.at_post(simulation, row), "certified": W.certified(row),
            **_standing(simulation, row),
            "board": {"jobs": board["jobs"], "previews": board["previews"]},
            "held": _held(simulation, row),
            "requests": _requests(choices, broker_id),
        })
    return cards


__all__ = ["brokers_view"]

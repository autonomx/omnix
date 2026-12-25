"""The broker mechanic's resolver (guilds-and-fixers.md, sections 6, 8 and 15).

The hero's requests of a broker, each a deterministic choice the scene lists (``choices``) and the ``broker``
intent aims at: look at the board, join, leave, take a job, report on one, collect what a payer owed. Ids are
``broker:<request>:<subject>``, the subject a broker id or a job id as it stands.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.brokers import board as Board
from app.apps.rpg.rules.brokers import jobs as J
from app.apps.rpg.rules import broker_ladder as L
from app.apps.rpg.rules.brokers import members as M
from app.apps.rpg.foundation.state import broker_record as S
from app.apps.rpg.rules import broker_world as W

PREFIX = "broker:"
REQUESTS = ("board", "join", "leave", "take", "report", "collect")
MINUTES = {"board": 5, "join": 15, "leave": 10, "take": 10, "report": 10, "collect": 10}


def request_id(request: str, subject: str) -> str:
    return f"{PREFIX}{request}:{subject}"


def parsed(target_id: str) -> tuple[str, str]:
    """A request id's request and subject ("", "" when it is none)."""
    if not target_id.startswith(PREFIX):
        return "", ""
    request, _, subject = target_id.removeprefix(PREFIX).partition(":")
    return (request, subject) if request in REQUESTS and subject else ("", "")


def _broker_of_job(job_id: str) -> str:
    return job_id.partition("|")[0]


def choices(simulation: Mapping[str, Any]) -> list[tuple[str, str]]:
    """What the hero can ask of the brokers within reach now, as (request id, its name)."""
    out: list[tuple[str, str]] = []
    for row in W.brokers(simulation):
        if not W.kept(row) or not W.at_post(simulation, row):
            continue
        broker_id, title = _s(row.get("id")), W.name(row)
        out.append((request_id("board", broker_id), f"Look at the {W.word(row, 'board')} of {title}"))
        member = S.is_member(simulation, broker_id)
        if member:
            out.append((request_id("leave", broker_id), f"Leave {title}"))
        elif not S.record(simulation, broker_id).get("for_good"):
            out.append((request_id("join", broker_id), f"{W.word(row, 'join').capitalize()} {title}"))
        for job_id, job in sorted(S.listings(simulation, broker_id).items()):
            if job.get("taken"):
                continue
            out.append((request_id("take", job_id), f"Take the {W.word(row, 'job')}: {J.title_of(simulation, row, job)}"))
        for job_id in J.reportable(simulation, broker_id):
            quest = S.quest_of(simulation, _s(_d(S.taken(simulation).get(job_id)).get("quest_id")))
            out.append((request_id("report", job_id), f"{W.word(row, 'report').capitalize()} on {_s(quest.get('title'))}"))
        for job_id in J.owed(simulation, broker_id):
            quest = S.quest_of(simulation, _s(_d(S.taken(simulation).get(job_id)).get("quest_id")))
            out.append((request_id("collect", job_id), f"Collect what is owed for {_s(quest.get('title'))}"))
    return out


def _board_lines(simulation: Mapping[str, Any], row: Mapping[str, Any]) -> list[str]:
    view = Board.board_view(simulation, row)
    broker_id = _s(row.get("id"))
    lines = [f"The {W.word(row, 'board')} of {W.name(row)}:"]
    jobs = [job for job in view["jobs"] if not job["taken"]]
    lowest = L.grade_id(row, 0)
    for job in jobs:
        said = [job["notice"], f"Pays {job['pay']}." if job["pay"] else "", job["intel"],
                # The lowest rung asks nothing: "street cred asked: unknown" reads as if no one could say.
                f"{W.word(row, 'grade').capitalize()} asked: {job['label']}." if job["grade"] != lowest else "Open to anyone."]
        lines.append(f"- {job['title']}: " + " ".join(part for part in said if part))
    taken = [job for job in view["jobs"] if job["taken"] in {"others", "elsewhere"}]
    for job in taken:
        lines.append(f"- {job['title']}: taken")
    for preview in view["previews"]:
        lines.append(f"- {preview['title']} (beyond your {W.word(row, 'grade')})")
    if not jobs and not taken and not view["previews"]:
        lines.append("Nothing is posted just now.")
    if S.is_member(simulation, broker_id):
        index = L.hero_index(simulation, row)
        lines.append(f"Your {W.word(row, 'grade')}: {L.label(row, index)}, "
                     f"{L.words(row, S.renown(simulation, broker_id), index)}.")
    return lines


def board_told(simulation: Mapping[str, Any], speaker_id: str) -> tuple[str, ...]:
    """What a keeper asked for work can say is on their board now, as the board itself shows it; empty for anyone else."""
    return tuple(line.removeprefix("- ") for row in W.brokers(simulation)
                 if speaker_id in W.keepers(row) and W.at_post(simulation, row) for line in _board_lines(simulation, row))


def vouching_asked(simulation: Mapping[str, Any], speaker_id: str, topics: Iterable[str]) -> str:
    """Joining a broker brought up with someone who does not keep it: whether they can vouch for the hero there."""
    return M.vouching(simulation, speaker_id, [subject for request, subject in map(parsed, topics) if request == "join"])


def deal(document: Mapping[str, Any], target_id: str) -> M.Done:
    """The broker request ``target_id``, resolved whole: its changes and lines, or refused with the reason."""
    simulation = _d(_sections.simulation_state_of(document))
    request, subject = parsed(target_id)
    if not request:
        return M.refused("There is no such dealing.")
    broker_id = subject if request in {"board", "join", "leave"} else _broker_of_job(subject)
    row = W.broker(simulation, broker_id)
    if not row or not W.kept(row):
        return M.refused("There is no one to deal with here.")
    if request != "report" and not W.at_post(simulation, row):
        return M.refused(f"You are not at {W.name(row)}.")
    if request == "board":
        return M.Done([], _board_lines(simulation, row))
    if request == "join":
        return M.join(simulation, broker_id)
    if request == "leave":
        return M.leave(simulation, broker_id)
    if request == "take":
        return J.take(simulation, broker_id, subject, document)
    if request == "report":
        return J.report(simulation, broker_id, subject)
    return J.collect(simulation, broker_id, subject)


__all__ = ["MINUTES", "PREFIX", "REQUESTS", "board_told", "choices", "deal", "parsed", "request_id",
           "vouching_asked"]

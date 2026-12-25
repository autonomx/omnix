"""Director quests before they are played (docs/rpg/design/director-quests.md, The preview).

A player's draft is scoped to their campaign, an author's to their world; each is kept in ``omnix_rpg_director_drafts``
(migration 0218) and written by a job (``rpg.director``, ``session/jobs/director_job.py``). The director may accept,
regenerate it with a note (the draft before kept for one undo), or discard it; an author may also edit its text, which
is checked again whole. A player's accept is a ``director_quest`` proposal the next turn folds
(``rules/quest/director.fold_director``); where a draft stands is read from the campaign (waiting while that proposal
is pending, accepted once its quest is in the log, ready again when a fold refused it or a rewind undid it). An
author's accept saves the story into the world's metadata (``genesis/worlds/author_stories.py``), which a new
campaign folds at creation (Q-35) and the world's bundle carries (Q-36).

What a director sees of a draft: an open one whole (where each point landed); a sealed one its premise, size, giver,
reward, first stage and their own points, and a refusal only as a category (Q-31).
"""
from __future__ import annotations

import logging
import math
import secrets as _random
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.rules.quest import director as _director

logger = logging.getLogger(__name__)

SCOPES = ("campaign", "world")
IN_PROGRESS = ("writing", "ready", "failed")


class DraftError(ValueError):
    """A director's request that cannot be done now, with a reason the panel shows."""


def _work(database: Any | None = None):
    from app.persistence.unit_of_work import unit_of_work

    return unit_of_work(database)


def _tenant():
    from app.security.tenant_context import current_tenant

    return current_tenant()


def options_of(raw: Mapping[str, Any], scope: str) -> dict[str, Any]:
    """The director's choices as kept: a size (a preset's name or custom numbers), sealed (a player's only), a giver,
    the points they insist on though the model said a quest cannot do them, and an author's secret (Q-39)."""
    size = raw.get("size")
    if isinstance(size, Mapping):  # numbers kept as whole numbers in a sane range (``size_of`` holds them to Epic's)
        size = {"preset": "custom", **{key: int(max(-100, min(100, size[key])))
                                       for key in ("chapters", "stages", "ways", "endings", "people", "places",
                                                   "items", "creatures")
                                       if isinstance(size.get(key), (int, float)) and not isinstance(size[key], bool)
                                       and not (isinstance(size[key], float) and not math.isfinite(size[key]))}}
    elif _s(size) not in _director.SIZES:
        size = "standard"
    options: dict[str, Any] = {"size": size, "giver": _s(raw.get("giver"))[:200],
                               "insist": [int(point) for point in _l(raw.get("insist"))
                                          if type(point) is int and 0 < point <= _director.MAX_POINTS]}
    if scope == "campaign":
        options["sealed"] = raw.get("sealed") is True
    secret = _d(raw.get("secret"))
    if scope == "world" and _s(secret.get("npc_id")) and _s(secret.get("secret")):
        options["secret"] = {"npc_id": _s(secret.get("npc_id"))[:200], "secret": _s(secret.get("secret"))[:600]}
    return options


def _draft_for_check(row: Mapping[str, Any]) -> dict[str, Any]:
    options = _d(row.get("options"))
    return {"draft_id": _s(row.get("draft_id")), "director": "player" if row.get("scope") == "campaign" else "author",
            "brief": _s(row.get("brief")), "note": _s(row.get("note")), "options": options,
            "secret": _d(options.get("secret")), "package": _d(row.get("package")),
            "points": _l(_d(row.get("report")).get("points"))}


# -- a campaign's drafts ------------------------------------------------------------------------------------------

def _campaign_document(campaign_id: str) -> dict[str, Any]:
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

    document = load_session_from_postgres(campaign_id)
    if not document:
        raise DraftError("campaign_not_found")
    return document


def _quests(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    simulation = _d(_sections.simulation_state_of(document))
    return [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]


def _revision(document: Mapping[str, Any]) -> int:
    return int(_sections.state_revision_of(_sections.runtime_state_of(document)) or 0)


def _pending(campaign_id: str, document: Mapping[str, Any], database: Any | None = None) -> dict[str, dict[str, Any]]:
    """The ``director_quest`` proposals still pending, by draft."""
    with _work(database) as work:
        rows = work.rpg_proposals.pending(_tenant(), campaign_id, through_revision=_revision(document) + 1_000_000)
        work.rollback()
    return {_s(_d(row.get("payload")).get("draft_id")): row for row in rows if row.get("kind") == "director_quest"}


def _last_refusal(campaign_id: str, row: Mapping[str, Any], database: Any | None = None) -> str:
    """Why the last fold of this draft, as it is now, was refused (the dropped proposal's reason), "" if none was."""
    with _work(database) as work:
        reason = work.rpg_proposals.last_refusal(_tenant(), campaign_id, "director_quest", _s(row.get("draft_id")),
                                                 _d(row.get("package")))
        work.rollback()
    return reason


def start_campaign_draft(campaign_id: str, brief: str, raw_options: Mapping[str, Any], *,
                         database: Any | None = None, enqueue: bool = True) -> dict[str, Any]:
    """A player's new draft, written by a job; one draft in progress a campaign."""
    document = _campaign_document(campaign_id)
    text = _director.clean(brief, _director.MAX_BRIEF)
    if not _director.brief_points(text):
        raise DraftError("director_brief_empty")
    options = options_of(raw_options, "campaign")
    named = _director.secret_points(_d(_sections.simulation_state_of(document)), _director.brief_points(text))
    if named:
        raise DraftError(f"director_brief_names_a_secret:point {named[0] + 1}")
    accepted = {_s(row.get("draft_id")) for row in _quests(document) if row.get("director")}
    with _work(database) as work:
        store = work.rpg_director_drafts
        store.lock_owner(_tenant(), "campaign", campaign_id)  # two requests at once: one draft, not two
        busy = [row for row in store.for_owner(_tenant(), "campaign", campaign_id)
                if row["status"] in IN_PROGRESS and row["draft_id"] not in accepted]
        if busy:
            raise DraftError("director_draft_in_progress")
        draft_id = f"d{_random.token_hex(5)}"
        claim = store.create(_tenant(), draft_id=draft_id, scope="campaign", owner_id=campaign_id, brief=text,
                             options=options)
        work.commit()
    if enqueue:
        _enqueue(draft_id, claim, database)
    return {"draft_id": draft_id, "status": "writing"}


def accept_campaign_draft(campaign_id: str, draft_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """The player accepts a ready draft: a ``director_quest`` proposal, keyed by the campaign's revision, that the
    next turn folds (checked again whole then)."""
    from app.apps.rpg.rules.player.requests import MAX_ACTIVE_STORIES

    document = _campaign_document(campaign_id)
    row = _owned(draft_id, "campaign", campaign_id, database)
    if row["status"] != "ready":
        raise DraftError("director_draft_not_ready")
    if draft_id in _pending(campaign_id, document, database):
        raise DraftError("director_draft_waiting")
    quests = _quests(document)
    if any(_s(quest.get("draft_id")) == draft_id and quest.get("director") for quest in quests):
        raise DraftError("director_draft_accepted")
    if sum(_director.under_way(quest) for quest in quests) >= MAX_ACTIVE_STORIES:
        raise DraftError(f"director_stories_under_way:{MAX_ACTIVE_STORIES}")
    draft = _draft_for_check(row)
    try:
        _director.check_director(document, draft)
    except _director.Refused as exc:
        raise DraftError(f"director_draft_refused:{exc.category}") from exc
    revision = _revision(document)
    payload = {key: draft[key] for key in ("draft_id", "brief", "options", "package", "points")}
    # Under the owner's lock, with the draft read again: a regenerate, undo or discard at the same moment either
    # comes first (and this one is refused) or finds the proposal waiting.
    with _work(database) as work:
        work.rpg_director_drafts.lock_owner(_tenant(), "campaign", campaign_id)
        held = work.rpg_director_drafts.get(_tenant(), draft_id)
        if held is None or held["status"] != "ready" or held["package"] != row["package"] or _waiting(work, campaign_id, draft_id):
            work.rollback()
            raise DraftError("director_draft_busy")
        stored = work.rpg_proposals.put(
            _tenant(), campaign_id=campaign_id, proposal_id=f"director:{campaign_id}:{draft_id}:{revision}"[:300],
            kind="director_quest", source="panel", after_revision=revision, payload=payload,
            reason=f"the player's own quest {draft_id}")
        work.commit()
    return {"draft_id": draft_id, "status": "waiting", "stored": int(stored)}


def _waiting(work: Any, campaign_id: str, draft_id: str) -> bool:
    """Whether the player's acceptance of the draft waits for the next turn (read in the caller's transaction)."""
    return any(_s(_d(row.get("payload")).get("draft_id")) == draft_id
               for row in work.rpg_proposals.pending_of_kind(_tenant(), campaign_id, "director_quest"))


def _held(work: Any, scope: str, owner_id: str, draft_id: str) -> None:
    """The owner's lock for a change to a draft; a player's draft whose acceptance waits, or is in the log, is no
    longer theirs. Both are read again under the lock an acceptance takes, the log after the proposals: a turn that
    folded the acceptance in since ``_not_taken`` looked has its quest in the log by then."""
    work.rpg_director_drafts.lock_owner(_tenant(), scope, owner_id)
    if scope != "campaign":
        return
    if _waiting(work, owner_id, draft_id):
        work.rollback()
        raise DraftError("director_draft_waiting")
    if _in_log(_campaign_document(owner_id), draft_id):
        work.rollback()
        raise DraftError("director_draft_accepted")


def _in_log(document: Mapping[str, Any], draft_id: str) -> bool:
    return any(_s(quest.get("draft_id")) == draft_id and quest.get("director") == "player" for quest in _quests(document))


# -- either scope -------------------------------------------------------------------------------------------------

def _owned(draft_id: str, scope: str, owner_id: str, database: Any | None = None) -> dict[str, Any]:
    with _work(database) as work:
        row = work.rpg_director_drafts.get(_tenant(), draft_id)
        work.rollback()
    if row is None or row["scope"] != scope or row["owner_id"] != owner_id:
        raise DraftError("director_draft_not_found")
    return row


def _not_taken(campaign_id: str, draft_id: str, database: Any | None = None) -> None:
    """A player's draft accepted (waiting for the next turn, or in the log) is no longer theirs to change."""
    document = _campaign_document(campaign_id)
    if draft_id in _pending(campaign_id, document, database):
        raise DraftError("director_draft_waiting")
    if _in_log(document, draft_id):
        raise DraftError("director_draft_accepted")


def regenerate(scope: str, owner_id: str, draft_id: str, note: str = "", raw_options: Mapping[str, Any] | None = None,
               *, database: Any | None = None, enqueue: bool = True) -> dict[str, Any]:
    """Write the draft again, with the director's note; the draft before is kept for one undo."""
    if scope == "world":
        _require_writable(owner_id, database)
    row = _owned(draft_id, scope, owner_id, database)
    if row["status"] == "saved":
        raise DraftError("director_draft_saved")
    if scope == "campaign":
        _not_taken(owner_id, draft_id, database)
    options = options_of({**_d(row.get("options")), **dict(raw_options or {})}, scope) if raw_options else None
    with _work(database) as work:
        _held(work, scope, owner_id, draft_id)
        claim = work.rpg_director_drafts.rewrite(_tenant(), draft_id, note=_director.clean(note, _director.MAX_NOTE),
                                                 options=options)
        work.commit()
    if claim is None:
        raise DraftError("director_draft_busy")
    if enqueue:
        _enqueue(draft_id, claim, database)
    return {"draft_id": draft_id, "status": "writing"}


def undo(scope: str, owner_id: str, draft_id: str, *, database: Any | None = None) -> dict[str, Any]:
    if scope == "world":
        _require_writable(owner_id, database)
    _owned(draft_id, scope, owner_id, database)
    if scope == "campaign":
        _not_taken(owner_id, draft_id, database)
    with _work(database) as work:
        _held(work, scope, owner_id, draft_id)
        done = work.rpg_director_drafts.undo(_tenant(), draft_id)
        work.commit()
    if not done:
        raise DraftError("director_draft_nothing_to_undo")
    return {"draft_id": draft_id, "status": "undone"}


def discard(scope: str, owner_id: str, draft_id: str, *, database: Any | None = None) -> dict[str, Any]:
    if scope == "world":
        _require_writable(owner_id, database)
    _owned(draft_id, scope, owner_id, database)
    if scope == "campaign":
        _not_taken(owner_id, draft_id, database)
    with _work(database) as work:
        _held(work, scope, owner_id, draft_id)
        done = work.rpg_director_drafts.settle(_tenant(), draft_id, "discarded")
        work.commit()
    if not done:
        raise DraftError("director_draft_not_found")
    return {"draft_id": draft_id, "status": "discarded"}


# -- writing (the job's) ------------------------------------------------------------------------------------------

def _enqueue(draft_id: str, claim: str, database: Any | None = None) -> None:
    """The writer's job for this claim; when it cannot be queued the draft fails at once (it may be written again),
    rather than waiting as being written for a job that never runs."""
    from app.apps.rpg.session.jobs.director_job import enqueue_director

    try:
        enqueue_director(draft_id, claim)
    except Exception as exc:
        with _work(database) as work:
            work.rpg_director_drafts.finish(_tenant(), draft_id, claim=claim, ready=False, package={},
                                            report={"category": "story", "reason": "the writer could not be started"})
            work.commit()
        raise DraftError("director_writer_unavailable") from exc


def document_for(row: Mapping[str, Any], *, database: Any | None = None) -> dict[str, Any]:
    """What a draft is checked against: its campaign, or a new campaign of its world's latest revision."""
    if row.get("scope") == "campaign":
        return _campaign_document(_s(row.get("owner_id")))
    from app.apps.rpg.genesis.worlds.author_stories import trial_document

    return trial_document(_s(row.get("owner_id")), database=database)


def write(draft_id: str, claim: str, *, generate: Any = None, database: Any | None = None) -> dict[str, Any]:
    """The job's body: write and check the draft, then store it ready or failed, while the claim holds."""
    from app.apps.rpg.narration.game_master.director_call import write_draft

    with _work(database) as work:
        row = work.rpg_director_drafts.get(_tenant(), draft_id)
        work.rollback()
    if row is None or row["status"] != "writing" or row["claim"] != claim:
        return {"draft_id": draft_id, "reason": "not ours to write"}

    def progress(done: dict[str, Any]) -> None:
        with _work(database) as work:
            work.rpg_director_drafts.progress(_tenant(), draft_id, claim=claim, progress=done)
            work.commit()

    try:
        document = document_for(row, database=database)
        written = write_draft(document, _draft_for_check(row), generate=generate, progress=progress)
    except DraftError as exc:
        written = {"ready": False, "package": {}, "report": {"category": "story", "reason": str(exc)}}
    except Exception as exc:  # the job's failure is the draft's: it may be regenerated
        logger.exception("rpg_director_draft_failed draft=%s", draft_id)
        written = {"ready": False, "package": {}, "report": {"category": "story",
                                                             "reason": f"writing failed: {type(exc).__name__}"}}
    report = {**_d(written.get("report")), "points": _l(written.get("points"))}
    with _work(database) as work:
        finished = work.rpg_director_drafts.finish(_tenant(), draft_id, claim=claim, ready=bool(written.get("ready")),
                                                   package=_d(written.get("package")), report=report,
                                                   model=_s(written.get("model")))
        work.commit()
    return {"draft_id": draft_id, "ready": bool(written.get("ready")), "stored": finished}


# -- what a director sees -----------------------------------------------------------------------------------------

def _open_view(package: Mapping[str, Any], report: Mapping[str, Any],
               known: Mapping[str, str] | None = None) -> dict[str, Any]:
    """A draft whole; ``known`` names the world's people the story uses (an opposing one by name, not by id)."""
    names = {**dict(known or {}), **{_s(_d(row).get("key")): _s(_d(row).get("name"))
             for family in ("people", "places", "items", "creatures") for row in _l(package.get(family))}}
    return {"title": _s(package.get("title")), "premise": _s(package.get("premise")),
            "stakes": _s(package.get("stakes")), "truth": _s(package.get("truth")),
            "reveal_stage": package.get("reveal_stage"),
            "cast": [{"family": family, "name": _s(_d(row).get("name")), "description": _s(_d(row).get("description"))}
                     for family in ("people", "places", "items", "creatures") for row in _l(package.get(family))],
            "chapters": [[{"summary": _s(_d(stage).get("summary")),
                           "ways": [{"label": _s(_d(way).get("label")), "told": _s(_d(way).get("told"))}
                                    for way in _l(_d(stage).get("ways"))]} for stage in _l(_d(chapter).get("stages"))]
                         for chapter in _l(package.get("chapters"))],
            "opposition": [{"who": names.get(_s(_d(goal).get("npc")), _s(_d(goal).get("npc"))),
                            "summary": _s(_d(goal).get("summary"))} for goal in _l(package.get("opposition"))],
            "endings": [{"title": _s(_d(row).get("title")), "told": _s(_d(row).get("told"))}
                        for row in _l(package.get("endings"))],
            "placed": [{key: _d(row).get(key) for key in ("point", "where", "path")} for row in _l(report.get("placed"))]}


def _sealed_view(package: Mapping[str, Any], report: Mapping[str, Any]) -> dict[str, Any]:
    first = _d(next(iter(_l(_d(next(iter(_l(package.get("chapters"))), {})).get("stages"))), {}))
    return {"title": _s(package.get("title")), "premise": _s(package.get("premise")),
            "first_stage": {"summary": _s(first.get("summary")),
                            "ways": [_s(_d(way).get("label")) for way in _l(first.get("ways"))]},
            "points_placed": len(_l(report.get("placed")))}


def view(row: Mapping[str, Any], document: Mapping[str, Any] | None = None, *,
         state: str = "", refusal: str = "") -> dict[str, Any]:
    """A draft as its director sees it (Q-31): open whole; sealed its premise, first stage, giver, size, reward and
    their own points, and a refusal by its category only."""
    options, report, package = _d(row.get("options")), _d(row.get("report")), _d(row.get("package"))
    previous = _d(row.get("previous"))
    # Sealed by the options now or, while it is written again, by the draft before's: what was hidden stays hidden.
    sealed = row.get("scope") == "campaign" and (options.get("sealed") is True or (
        row.get("status") == "writing" and _d(previous.get("options")).get("sealed") is True))
    size = _director.size_of(options)
    points = [_s(point) for point in _l(report.get("points"))] or _director.brief_points(_s(row.get("brief")))
    shown: dict[str, Any] = {
        "draft_id": _s(row.get("draft_id")), "status": state or _s(row.get("status")), "busy": bool(row.get("busy")),
        "brief": _s(row.get("brief")), "note": _s(row.get("note")), "sealed": sealed, "size": _director.size_view(size),
        "options": {key: options[key] for key in ("size", "giver", "sealed", "insist") if key in options},
        "points": points, "progress": _d(row.get("progress")), "can_undo": bool(_d(row.get("previous")).get("status")),
        "updated_at": _s(row.get("updated_at"))}
    known: dict[str, str] = {}
    if document is not None:
        simulation = _d(_sections.simulation_state_of(document))
        people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
        # The world's people by name, but for the hidden and the secret, who are never named here (the giver too:
        # a giver chosen by id names no one hidden). The draft's prose names the rest already.
        known = {_s(npc_id): _s(_d(person).get("name")) for npc_id, person in people.items()
                 if _s(_d(person).get("name")) and _d(person).get("hidden") is not True and _d(person).get("secret") is not True}
        giver = _s(options.get("giver")) or _s(package.get("giver"))
        shown["giver"] = known.get(giver) or next(
            (_s(_d(person).get("name")) for person in _l(package.get("people")) if _s(_d(person).get("key")) == giver), "")
        shown["reward"] = _director.reward_for(simulation, size.pay * size.chapters)
    failure = _s(report.get("category")) if row.get("status") == "failed" else ""
    if failure:
        shown["refused"] = {"category": failure,
                            **({"point": report["point"]} if isinstance(report.get("point"), int) else {}),
                            **({} if sealed else {"reason": _s(report.get("reason"))})}
    if refusal:  # the last fold of an accepted draft was refused
        category = refusal.split(":", 1)[0] if refusal.split(":", 1)[0] in _director.CATEGORIES else "story"
        reason = refusal.split(":", 1)[1].strip() if category != "story" or refusal.startswith("story:") else refusal
        shown["fold_refused"] = {"category": category, **({} if sealed else {"reason": reason})}
    if row.get("status") == "writing" and previous.get("status") == "ready":  # the draft before, until the new one
        package, report = _d(previous.get("package")), _d(previous.get("report"))
        shown["rewriting"] = True
    if package and (row.get("status") == "ready" or shown.get("rewriting")):
        shown["story"] = _sealed_view(package, report) if sealed else _open_view(package, report, known)
    return shown


def campaign_drafts(campaign_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """A campaign's drafts, each with where it stands (waiting, accepted, or the draft's own status), and the open
    director quests' whole stories."""
    document = _campaign_document(campaign_id)
    with _work(database) as work:
        rows = work.rpg_director_drafts.for_owner(_tenant(), "campaign", campaign_id)
        work.rollback()
    pending = _pending(campaign_id, document, database)
    quests = {_s(quest.get("draft_id")): quest for quest in _quests(document) if quest.get("director") == "player"}
    drafts = []
    for row in rows:
        draft_id = row["draft_id"]
        state = "waiting" if draft_id in pending else "accepted" if draft_id in quests else ""
        refusal = _last_refusal(campaign_id, row, database) if row["status"] == "ready" and not state else ""
        drafts.append(view(row, document, state=state, refusal=refusal))
    stories = {quest_id: story for quest_id, story in
               ((_s(quest.get("quest_id")), _director.whole_story(quest)) for quest in quests.values()) if story}
    from app.apps.rpg.rules.player.requests import MAX_ACTIVE_STORIES

    return {"drafts": drafts, "stories": stories, "under_way": sum(_director.under_way(quest) for quest in _quests(document)),
            "limit": MAX_ACTIVE_STORIES,
            "sizes": {name: _director.size_view(size) for name, size in _director.SIZES.items()}}


# -- a world's drafts (an author's, in World Forge) ----------------------------------------------------------------

def _require_writable(world_id: str, database: Any | None = None) -> None:
    from app.apps.rpg.genesis.worlds.lifecycle_service import require_world_writable

    with _work(database) as work:
        try:
            require_world_writable(work, _tenant(), world_id)
        except KeyError as exc:
            raise DraftError("world_not_found") from exc
        except ValueError as exc:
            raise DraftError("world_archived") from exc
        finally:
            work.rollback()


def start_world_draft(world_id: str, brief: str, raw_options: Mapping[str, Any], *,
                      database: Any | None = None, enqueue: bool = True) -> dict[str, Any]:
    """An author's new draft, checked against a new campaign of the world's latest revision."""
    from app.apps.rpg.genesis.worlds.author_stories import WorldNotFound, trial_document

    _require_writable(world_id, database)
    text = _director.clean(brief, _director.MAX_BRIEF)
    if not _director.brief_points(text):
        raise DraftError("director_brief_empty")
    options = options_of(raw_options, "world")
    try:
        trial = trial_document(world_id, database=database)
    except WorldNotFound as exc:
        raise DraftError("world_not_published") from exc
    secret = _s(_d(options.get("secret")).get("secret"))
    named = _director.secret_points(_d(trial.get("simulation_state")), _director.brief_points(text),
                                    except_secret=secret)
    if named:
        raise DraftError(f"director_brief_names_a_secret:point {named[0] + 1}")
    with _work(database) as work:
        draft_id = f"s{_random.token_hex(5)}"
        claim = work.rpg_director_drafts.create(_tenant(), draft_id=draft_id, scope="world", owner_id=world_id,
                                                brief=text, options=options)
        work.commit()
    if enqueue:
        _enqueue(draft_id, claim, database)
    return {"draft_id": draft_id, "status": "writing"}


def edit_world_draft(world_id: str, draft_id: str, edits: list[Mapping[str, Any]], *,
                     database: Any | None = None) -> dict[str, Any]:
    """An author's text edits to a ready draft, kept only when the whole story still passes its checks (binding
    recomputed by code)."""
    from app.apps.rpg.genesis.worlds.author_stories import WorldNotFound, edited, trial_document

    _require_writable(world_id, database)
    row = _owned(draft_id, "world", world_id, database)
    if row["status"] != "ready":
        raise DraftError("director_draft_not_ready")
    try:
        package = edited(_d(row.get("package")), list(edits))
    except ValueError as exc:
        raise DraftError(str(exc)) from exc
    try:
        checked = _director.check_director(trial_document(world_id, database=database),
                                           {**_draft_for_check(row), "package": package})
    except _director.Refused as exc:
        raise DraftError(f"director_edit_refused:{exc.category}:{exc.reason}") from exc
    except WorldNotFound as exc:
        raise DraftError("world_not_published") from exc
    report = {**_d(row.get("report")), "placed": checked.placed}
    with _work(database) as work:
        done = work.rpg_director_drafts.edit(_tenant(), draft_id, package=package, report=report,
                                             edited_from=_d(row.get("package")))
        work.commit()
    if not done:  # written again, or settled, while the edit was checked
        raise DraftError("director_draft_busy")
    return {"draft_id": draft_id, "status": "ready"}


def save_world_draft(world_id: str, draft_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """An author accepts a ready draft: saved into the world (``genesis/worlds/author_stories.save_story``)."""
    from app.apps.rpg.genesis.worlds.author_stories import WorldNotFound, save_story

    _require_writable(world_id, database)
    row = _owned(draft_id, "world", world_id, database)
    if row["status"] != "ready":
        raise DraftError("director_draft_not_ready")
    try:
        saved = save_story(world_id, row, database=database)
    except _director.Refused as exc:
        raise DraftError(f"director_draft_refused:{exc.category}:{exc.reason}") from exc
    except WorldNotFound as exc:
        raise DraftError("world_not_found") from exc
    except ValueError as exc:
        raise DraftError(str(exc)) from exc
    with _work(database) as work:
        work.rpg_director_drafts.settle(_tenant(), draft_id, "saved")
        work.commit()
    return {"draft_id": draft_id, "status": "saved", "story": saved}


def remove_world_story(world_id: str, key: str, *, database: Any | None = None) -> bool:
    from app.apps.rpg.genesis.worlds.author_stories import WorldNotFound, remove_story

    _require_writable(world_id, database)
    try:
        return remove_story(world_id, key, database=database)
    except WorldNotFound as exc:
        raise DraftError("world_not_found") from exc


def world_page(world_id: str, *, database: Any | None = None) -> dict[str, Any]:
    """World Forge's Stories page: the saved stories (each with whether it still fits the latest revision), the
    drafts (always open), the world's secrets a story may be about (Q-39), its people (who may give one), and the
    sizes."""
    from app.apps.rpg.genesis.worlds.author_stories import (
        WorldNotFound,
        stories_of,
        story_fits,
        trial_document_of,
        world_and_revision,
    )

    try:
        world, revision = world_and_revision(world_id, database)
    except WorldNotFound as exc:
        raise DraftError("world_not_found") from exc
    with _work(database) as work:
        rows = work.rpg_director_drafts.for_owner(_tenant(), "world", world_id)
        work.rollback()
    trial = trial_document_of(revision) if revision else None
    simulation = _d(_d(trial).get("simulation_state"))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    return {"world_id": world_id, "published": bool(revision),
            "stories": [{"key": story["key"], "title": _s(story.get("title")), "brief": _s(story.get("brief")),
                         "size": _director.size_view(_director.size_of(_d(story.get("options")))),
                         "problem": story_fits(trial, story) if trial is not None else "the world is not published"}
                        for story in stories_of(world)],
            "drafts": [view(row, trial) for row in rows if row["status"] != "saved"],
            "secrets": _director.world_secrets(simulation),
            "people": [{"id": npc_id, "name": _s(_d(row).get("name"))} for npc_id, row in sorted(people.items())],
            "sizes": {name: _director.size_view(size) for name, size in _director.SIZES.items()}}


__all__ = ["DraftError", "accept_campaign_draft", "campaign_drafts", "discard", "edit_world_draft", "options_of",
           "regenerate", "remove_world_story", "save_world_draft", "start_campaign_draft", "start_world_draft", "undo",
           "view", "world_page", "write"]

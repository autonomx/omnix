"""Making one conversation of chatter, and what the play screen reads of it (docs/rpg/design/npc-chatter.md, 8 and 10).

``make_conversation`` reads the campaign, plans, claims, calls the model once, watches that nothing the player waits
for has begun, checks, stores and answers. It is asked for by the browser's clock and is no turn and no job: it writes
nothing of the campaign, and one nobody waits for any more is worth nothing. Whatever goes wrong is an answer with a
reason, never an error the player sees.
"""
from __future__ import annotations

import contextvars
import ipaddress
import logging
import re
import threading
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_str as _s
from app.apps.rpg.rules.chatter import ChatterPlan, after_talking, choose, pair_key
from app.apps.rpg.session.chatter_hold import writing
from app.config.env import env_int
from app.runtime.cancellation import CancellationToken

logger = logging.getLogger(__name__)

CEILING_ENV = "OMNIX_RPG_CHATTER_PER_HOUR"
DEFAULT_CEILING = 60  # a guest's conversations an hour (Q-676); never the owner's, and never counted as turns
WATCH_SECONDS = 0.25
SHOWN_HERE = 10
UNPLANNED_SECONDS = 600  # a plan that raised would raise again: the browser's clock rests as after many failures
UNREAD_SECONDS = 30  # the database was busy or away: it may be back soon
REASONS = ("held", "no_one", "resting", "busy", "too_soon", "stale", "stopped", "refused", "failed", "no_model",
           "cannot_stop", "ceiling")
_LIMIT = re.compile(r"limit|quota|credit|\b429\b|\b402\b", re.I)


class NoSuchCampaign(LookupError):
    """The campaign isn't the caller's, or is gone."""


class _Unplanned(RuntimeError):
    """The planner can't read this campaign."""


def _none(reason: str, **more: Any) -> dict[str, Any]:
    return {"conversation": None, "reason": reason, **more}


# -- the database ---------------------------------------------------------------------------------------------------


@contextmanager
def _work(*, keep: bool = False) -> Iterator[tuple[Any, Any]]:
    """A unit of work and its tenant; rolled back unless ``keep``."""
    from app.apps.rpg.session.persistence.session_records import _context, _database
    from app.persistence.unit_of_work import unit_of_work

    database = _database()
    context = _context(database)
    with unit_of_work(database) as work:
        yield work, context
        if keep:
            work.commit()
        else:
            work.rollback()


def _held(session_id: str) -> bool:
    """Whether a turn, its story, another take or a question to the Game Master is running. Let go at once."""
    from app.apps.rpg.session.persistence.turn_order import chatter_may_run

    with _work() as (work, context):
        return not chatter_may_run(work.connection, context.workspace_id, session_id)


def ceiling(context: Any) -> int | None:
    """The caller's conversations an hour, or None for no ceiling (the install's owner, or 0 in the environment)."""
    from app.apps.rpg.session.turn_budget import is_install_owner

    most = max(0, env_int(CEILING_ENV, DEFAULT_CEILING))
    return None if most <= 0 or is_install_owner(context) else most


# -- the model ------------------------------------------------------------------------------------------------------


def can_be_stopped(provider: Any) -> bool:
    """Whether stopping the call frees the machine: LM Studio closes its stream on a token, and a service elsewhere is
    nobody's graphics card. Any other model here or on the home network goes on writing while the turn waits."""
    from app.providers.catalog import CANCELLATION, LOCAL_DEVICE, provider_supports

    if provider_supports(provider, CANCELLATION):
        return True
    if provider_supports(provider, LOCAL_DEVICE):
        return False
    host = (urlsplit(_s(getattr(getattr(provider, "config", None), "base_url", ""))).hostname or "").casefold()
    if not host:
        return True
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return "." in host and not host.endswith((".local", ".lan", ".home", ".internal", ".localhost", ".home.arpa"))


def _local(provider: Any) -> bool:
    from app.providers.catalog import LOCAL_DEVICE, provider_supports

    return bool(provider_supports(provider, LOCAL_DEVICE))


@dataclass(frozen=True)
class _Began:
    claim: int
    revision: int
    plan: ChatterPlan
    run: dict[str, Any]
    resting: dict[str, int]
    world: Mapping[str, Any]


def make_conversation(session_id: str) -> dict[str, Any]:
    """One conversation, or why there is none (``REASONS``)."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.provider_access import CHATTER
    from app.persistence.runtime import uses_postgresql_runtime

    if not uses_postgresql_runtime():
        return _none("no_model")
    with writing(session_id) as cancel:  # from here on a turn in this process stops it
        if _held(session_id):
            return _none("held")
        gateway = build_app_llm_gateway(CHATTER)
        if gateway is None:
            return _none("no_model")
        if not can_be_stopped(gateway.provider):
            return _none("cannot_stop")
        try:
            began = _begin(session_id)
        except NoSuchCampaign:
            raise
        except Exception as error:  # silence, and not asked for again at once
            logger.warning("rpg_chatter_not_begun session=%s", session_id, exc_info=True)
            if isinstance(error, _Unplanned):
                return _none("failed", retry_after_seconds=UNPLANNED_SECONDS, why="unplanned")
            return _none("failed", retry_after_seconds=UNREAD_SECONDS, why="error")
        if not isinstance(began, _Began):
            return began
        return _made(session_id, began, gateway, cancel)


def _begin(session_id: str) -> _Began | dict[str, Any]:
    """Plan and claim in one transaction, with neither lock held: nobody waits while it plans."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.combat.stakes import campaign_ended

    with _work(keep=True) as (work, context):
        campaign = work.rpg.get_campaign(context, session_id, read_only=True)
        if campaign is None:
            raise NoSuchCampaign(session_id)
        state = work.rpg_chatter.state(context, session_id)
        if state["busy"] or state["too_soon"]:
            return _none("busy" if state["busy"] else "too_soon")
        if state["pause"]:
            return _none("failed", retry_after_seconds=state["pause"], why=state["failure"])
        most = ceiling(context)
        if most is not None and work.rpg_chatter.calls_by_user(context, lock=True) >= most:
            return _none("ceiling", limit=most)
        simulation = _d(sections.simulation_state_of(_d(campaign.get("state"))))
        if not simulation or campaign_ended(simulation):
            return _none("no_one")
        pairs = state["pairs"]
        recent = work.rpg_chatter.recent(context, session_id)
        try:
            chosen = choose(simulation, recent=recent, number=state["claim"] + 1, resting=_d(pairs.get("resting")))
        except Exception as error:
            raise _Unplanned(session_id) from error
        run = _d(pairs.get("run"))
        if chosen.plan is None:
            work.rpg_chatter.rest(context, session_id, {"run": run, "resting": chosen.resting})
            return _none(chosen.reason)
        plan = chosen.plan
        revision = int(campaign.get("revision") or 0)
        claim = work.rpg_chatter.claim(
            context, session_id, after=state["claim"], revision=revision, pairs={"run": run, "resting": chosen.resting},
            plan={"place_id": plan.place_id, "speakers": plan.speakers, "subject": plan.subject, "about": plan.about,
                  "thread": plan.thread})
        if claim is None:
            return _none("busy")
        return _Began(claim=claim, revision=revision, plan=plan, run=run, resting=chosen.resting,
                      world=_d(sections.world_model_of(simulation)))


def _made(session_id: str, began: _Began, gateway: Any, cancel: CancellationToken) -> dict[str, Any]:
    """Write, check and store what was claimed; the claim is let go of whatever happens."""
    from app.persistence.device_permits import DevicePermitUnavailable
    from app.providers.llm_admission import llm_admission

    ended = {"outcome": "failed", "detail": "", "called": False, "usage": {}, "failure": None}
    try:
        with _watched(session_id, began, cancel), llm_admission(gateway.provider, priority="batch", timeout_seconds=1.0):
            reply, lines, refused = _written(session_id, began, gateway, cancel)
        ended["called"], ended["usage"] = reply.called, _usage(reply, began.plan, local=_local(gateway.provider))
        if reply.ended == "stopped":
            ended["outcome"] = "stopped"
        elif reply.ended == "timeout":
            ended |= {"detail": "it took too long", "failure": "slow"}
        elif refused:
            ended |= {"outcome": "refused", "detail": refused, "failure": ""}
            logger.info("rpg_chatter_refused session=%s reason=%s", session_id, refused)
        else:
            ended["failure"] = ""
            stored = _store(session_id, began, lines, ended)
            if stored:
                return {"conversation": _told(began, lines), "reason": ""}
            ended["outcome"] = "stale"
    except DevicePermitUnavailable:  # a voice, a picture or other work has the card
        ended |= {"outcome": "busy", "failure": None}
    except Exception as exc:
        ended |= {"called": True, "detail": f"{type(exc).__name__}: {exc}"[:300],
                  "failure": "limit" if _LIMIT.search(str(exc)) else "unanswered"}
        logger.warning("rpg_chatter_failed session=%s", session_id, exc_info=True)
    try:
        with _work(keep=True) as (work, context):
            if ended["outcome"] == "stopped" and work.rpg_chatter.revision(context, session_id) != began.revision:
                ended["outcome"] = "stale"
            work.rpg_chatter.settle(context, session_id, began.claim, **ended)
    except Exception:  # the claim lapses by itself
        logger.warning("rpg_chatter_not_settled session=%s", session_id, exc_info=True)
    return _none(str(ended["outcome"]))


@model_call("chatter")
def _written(session_id: str, began: _Began, gateway: Any, cancel: CancellationToken) -> tuple[Any, list[Any], str]:
    """The reply, its lines, and why they may not be shown."""
    from app.apps.rpg.foundation.model_records import recording_scope
    from app.apps.rpg.narration import chatter_lines

    with recording_scope(campaign_id=session_id, turn=None, revision=began.revision):
        reply = gateway.overheard(
            chatter_lines.prompt(began.plan), system=chatter_lines.SYSTEM.text, owner=f"rpg-chatter:{session_id}:{began.claim}",
            cancel=cancel, timeout_s=chatter_lines.CALL_SECONDS,
            provider_options={"temperature": 0.9, "max_tokens": chatter_lines.MAX_TOKENS})
        if reply.ended != "done":
            return reply, [], ""
        lines = chatter_lines.read_reply(reply.text, began.plan)
        refused = chatter_lines.check(began.plan, lines, world=began.world, finish_reason=reply.finish_reason)
        attach_outcome("refused" if refused else "accepted", refused)
    return reply, lines, refused


def _store(session_id: str, began: _Began, lines: list[Any], ended: Mapping[str, Any]) -> bool:
    """Keep the conversation, in one short transaction that holds both locks until it commits: no turn starts between
    the look at the revision and the store. False when its moment has passed."""
    from app.apps.rpg.session.persistence.turn_order import chatter_may_run

    run, resting = after_talking(began.run, began.resting, pair_key(*began.plan.speakers))
    with _work(keep=True) as (work, context):
        if (not chatter_may_run(work.connection, context.workspace_id, session_id)
                or not work.rpg_chatter.stands(context, session_id, claim=began.claim, revision=began.revision, lock=True)):
            return False
        work.rpg_chatter.settle(context, session_id, began.claim, outcome="written", lines=lines, called=True,
                                usage=ended["usage"], pairs={"run": run, "resting": resting}, failure="")
    return True


@contextmanager
def _watched(session_id: str, began: _Began, cancel: CancellationToken) -> Iterator[None]:
    """Ask every quarter second whether the conversation may still be written, on a thread of its own: a model's first
    word may take seconds to come, and this process may not be the one running the turn."""
    done = threading.Event()

    def watch() -> None:
        while not done.wait(WATCH_SECONDS):
            try:
                if cancel.cancelled or _held(session_id) or not _stands(session_id, began):
                    cancel.cancel()
                    return
            except Exception:  # noqa: BLE001 - not knowing is no reason to stop; what it wrote is checked again
                logger.debug("rpg_chatter_watch_failed session=%s", session_id, exc_info=True)

    context = contextvars.copy_context()
    threading.Thread(target=context.run, args=(watch,), name=f"rpg-chatter-watch:{session_id}", daemon=True).start()
    try:
        yield
    finally:
        done.set()


def _stands(session_id: str, began: _Began) -> bool:
    with _work() as (work, context):
        return bool(work.rpg_chatter.stands(context, session_id, claim=began.claim, revision=began.revision))


def _usage(reply: Any, plan: ChatterPlan, *, local: bool) -> dict[str, Any]:
    """What the call used: the provider's own figures, or the length worked out. A service that was cut off may have
    gone on writing and charge for it, so without its figure the call counts in full."""
    from app.apps.rpg.narration import chatter_lines

    if not reply.called:
        return {}
    given = dict(reply.usage)
    if given.get("prompt_tokens") is not None and given.get("completion_tokens") is not None and reply.ended == "done":
        return {**given, "estimated": False}
    asked = (len(chatter_lines.SYSTEM.text) + len(chatter_lines.prompt(plan)) + 3) // 4
    full = reply.ended != "done" and not local
    wrote = chatter_lines.MAX_TOKENS if full else (len(reply.text) + 3) // 4
    return {"prompt_tokens": int(given.get("prompt_tokens") or asked),
            "completion_tokens": max(int(given.get("completion_tokens") or 0), wrote), "estimated": True}


# -- what the play screen reads ---------------------------------------------------------------------------------------


def _told(began: _Began, lines: list[Any]) -> dict[str, Any]:
    plan = began.plan
    return {**_view({"id": began.claim, "revision": began.revision, "place_id": plan.place_id,
                     "speakers": plan.speakers, "thread": plan.thread, "lines": lines}, plan.names),
            **({"cue": plan.cue} if plan.cue else {})}  # they lower their voices: the play screen offers Listen


def _view(row: Mapping[str, Any], names: Mapping[str, str]) -> dict[str, Any]:
    return {"id": int(row["id"]), "revision": int(row["revision"]), "place_id": _s(row["place_id"]),
            "thread": int(row["thread"]),
            "speakers": [{"npc_id": _s(npc), "name": names.get(_s(npc)) or "Someone"} for npc in row["speakers"]],
            "lines": [{"npc_id": _s(_d(line).get("speaker")), "name": names.get(_s(_d(line).get("speaker"))) or "Someone",
                       "text": _s(_d(line).get("text"))} for line in row["lines"]]}


def chatter_now(session_id: str) -> dict[str, Any]:
    """The small read before each line: whether something came first, and the revision the campaign stands at."""
    from app.apps.rpg.session.persistence.turn_order import chatter_may_run
    from app.persistence.runtime import uses_postgresql_runtime

    if not uses_postgresql_runtime():
        return {"held": False, "revision": 0}
    with _work() as (work, context):
        revision = work.rpg_chatter.revision(context, session_id)
        if revision is None:
            raise NoSuchCampaign(session_id)
        return {"held": not chatter_may_run(work.connection, context.workspace_id, session_id), "revision": revision}


def stop_conversation(session_id: str) -> dict[str, Any]:
    """Nobody waits for the conversation being written any more: the model stops and nothing of it is kept. One that
    another process writes ends by itself, within ``CALL_SECONDS``."""
    from app.apps.rpg.session.chatter_hold import stop_chatter
    from app.persistence.runtime import uses_postgresql_runtime

    if uses_postgresql_runtime():
        with _work() as (work, context):
            if work.rpg_chatter.revision(context, session_id) is None:  # nor anybody else's campaign
                raise NoSuchCampaign(session_id)
        stop_chatter(session_id)
    return {}


def kept_conversation(session_id: str, number: int) -> dict[str, Any]:
    """One kept conversation as the play screen was shown it, whole; {} when it isn't kept."""
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules.ambient_talk import names_of
    from app.persistence.runtime import uses_postgresql_runtime

    if not uses_postgresql_runtime():
        return {}
    with _work() as (work, context):
        row = next((row for row in work.rpg_chatter.recent(context, session_id) if row["id"] == number), None)
        campaign = work.rpg.get_campaign(context, session_id, read_only=True) if row else None
        return _view(row, names_of(_d(sections.simulation_state_of(_d(campaign.get("state")))))) if row and campaign else {}


def chatter_view(session_id: str) -> dict[str, Any]:
    """For the card and the settings: the last conversations here, what the last hour used, a guest's ceiling, a pause
    and why, and whether the model may be used."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.provider_access import CHATTER
    from app.apps.rpg.foundation.state import access as sections
    from app.apps.rpg.rules import routines
    from app.apps.rpg.rules.ambient_talk import names_of
    from app.persistence.runtime import uses_postgresql_runtime

    if not uses_postgresql_runtime():
        return {"recent": [], "hour": {"calls": 0, "tokens": 0, "estimated": False}, "ceiling": None, "pause": None,
                "model": {"ready": False, "local": False, "cannot_stop": False}}
    with _work() as (work, context):
        campaign = work.rpg.get_campaign(context, session_id, read_only=True)
        if campaign is None:
            raise NoSuchCampaign(session_id)
        simulation = _d(sections.simulation_state_of(_d(campaign.get("state"))))
        rows = work.rpg_chatter.recent(context, session_id, limit=SHOWN_HERE, place_id=routines.hero_location(simulation))
        state, hour = work.rpg_chatter.state(context, session_id), work.rpg_chatter.last_hour(context, session_id)
        most = ceiling(context)
        used = work.rpg_chatter.calls_by_user(context) if most is not None else 0
    names = names_of(simulation)
    gateway = build_app_llm_gateway(CHATTER)
    provider = gateway.provider if gateway is not None else None
    return {"recent": [_view(row, names) for row in rows], "hour": hour,
            "ceiling": {"limit": most, "used": used} if most is not None else None,
            "pause": {"seconds": state["pause"], "why": state["failure"]} if state["pause"] else None,
            "model": {"ready": provider is not None, "local": provider is not None and _local(provider),
                      "cannot_stop": provider is not None and not can_be_stopped(provider)}}


__all__ = ["NoSuchCampaign", "REASONS", "can_be_stopped", "ceiling", "chatter_now", "chatter_view",
           "kept_conversation", "make_conversation", "stop_conversation"]

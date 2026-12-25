"""Runtime byte-budget enforcement for foreground RPG turn responses."""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

_DEFAULT_MAX_BYTES = 50_000
# What a turn's reply carries that the play screen does not read: dropped first when the reply is over its budget (the
# playtest: a journey's reply, 52 KB, fell to the last-resort fallback and lost its outcome: no card, no suggestions).
_UNREAD_WHEN_LARGE = ("narrative_projections", "canonical_narrative_response", "narrative_production_certification",
                      "narrative_publisher_telemetry", "narrative_engine_shadow")
_SHORTENED_TEXT = (
    "The turn completed, but its presentation was shortened to keep the response safe."
)


def enforce_turn_response_budget(
    payload: dict[str, Any],
    *,
    max_bytes: int = _DEFAULT_MAX_BYTES,
) -> dict[str, Any]:
    """Return a contract-preserving payload whose encoded size is within the limit."""

    limit = max(1_024, int(max_bytes))
    original_bytes = encoded_size_bytes(payload)
    if original_bytes <= limit:
        return payload

    compacted = _compact_payload(payload, original_bytes=original_bytes, max_bytes=limit)
    if encoded_size_bytes(compacted) <= limit:
        return compacted

    fallback = _fallback_payload(
        compacted,
        original_bytes=original_bytes,
        max_bytes=limit,
    )
    if encoded_size_bytes(fallback) <= limit:
        return fallback

    absolute = _absolute_fallback(
        fallback,
        original_bytes=original_bytes,
        max_bytes=limit,
    )
    if encoded_size_bytes(absolute) > limit:
        raise ValueError("RPG turn response could not be reduced below its byte budget")
    return absolute


def encoded_size_bytes(payload: dict[str, Any]) -> int:
    return len(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str).encode(
            "utf-8"
        )
    )


def _compact_payload(
    payload: dict[str, Any],
    *,
    original_bytes: int,
    max_bytes: int,
) -> dict[str, Any]:
    compacted = deepcopy(payload)
    for key in _UNREAD_WHEN_LARGE:
        compacted.pop(key, None)
    if isinstance(compacted.get("outcome"), dict):
        compacted["outcome"] = _compact_outcome(compacted["outcome"])
    for key in (
        "session_id",
        "submission_id",
        "interaction_id",
        "turn_id",
        "job_id",
        "trace_id",
    ):
        if key in compacted:
            compacted[key] = _truncate_utf8(compacted.get(key), 512)
    if "command" in compacted:
        compacted["command"] = _truncate_utf8(compacted.get("command"), 2_000)

    visible = _compact_visible_response(compacted.get("visible_response"),
                                        account=compacted.get("response") or compacted.get("content"))
    compacted["visible_response"] = visible
    visible_text = _truncate_utf8(visible.get("plain_text"), 12_000)
    compacted["response"] = visible_text
    compacted["content"] = visible_text

    result = _dict(compacted.get("result"))
    result.pop("visible_response", None)
    result["timing"] = _numeric_dict(result.get("timing"), max_items=20)
    compacted["result"] = _drop_empty(result)
    compacted["timing"] = _numeric_dict(compacted.get("timing"), max_items=20)
    compacted["state"] = _compact_state(compacted.get("state"))
    compacted["session_summary"] = _bounded_dict(
        compacted.get("session_summary"),
        max_items=12,
        text_bytes=512,
    )
    compacted["creation_server_trace"] = _bounded_dict(
        compacted.get("creation_server_trace"),
        max_items=12,
        text_bytes=512,
    )
    compacted["response_budget"] = {
        "compacted": True,
        "fallback": False,
        "original_bytes": original_bytes,
        "maximum_bytes": max_bytes,
    }
    return _drop_empty(compacted)


def _fallback_payload(
    payload: dict[str, Any],
    *,
    original_bytes: int,
    max_bytes: int,
) -> dict[str, Any]:
    visible = _dict(payload.get("visible_response"))
    text = _truncate_utf8(visible.get("plain_text") or payload.get("response"), 8_000)
    if not text:
        text = _SHORTENED_TEXT
    fallback = {
        "ok": payload.get("ok") is not False,
        "contract_version": _truncate_utf8(payload.get("contract_version"), 128),
        "session_id": _truncate_utf8(payload.get("session_id"), 256),
        "submission_id": _truncate_utf8(payload.get("submission_id"), 256),
        "interaction_id": _truncate_utf8(payload.get("interaction_id"), 256),
        "turn_id": _truncate_utf8(payload.get("turn_id"), 256),
        "simulation_tick": _safe_scalar(payload.get("simulation_tick")),
        "job_id": _truncate_utf8(payload.get("job_id"), 256),
        "trace_id": _truncate_utf8(payload.get("trace_id"), 256),
        "visible_response": {
            "format_version": _truncate_utf8(
                visible.get("format_version") or "rpg_visible_response_v1",
                128,
            ),
            "narration": "",
            "messages": [],
            "plain_text": text,
        },
        "response": text,
        "content": text,
        "outcome": _compact_outcome(payload.get("outcome")),
        "state": _compact_state(payload.get("state")),
        "around_you": _around_you_without_lines(payload.get("around_you")),
        "timing": _numeric_dict(payload.get("timing"), max_items=12),
        "response_budget": {
            "compacted": True,
            "fallback": True,
            "original_bytes": original_bytes,
            "maximum_bytes": max_bytes,
        },
    }
    return _drop_empty(fallback)


def _absolute_fallback(
    payload: dict[str, Any],
    *,
    original_bytes: int,
    max_bytes: int,
) -> dict[str, Any]:
    text = _truncate_utf8(
        _dict(payload.get("visible_response")).get("plain_text") or _SHORTENED_TEXT,
        512,
    )
    return _drop_empty(
        {
            "ok": payload.get("ok") is not False,
            "contract_version": "rpg_turn_response_v2",
            "session_id": _truncate_utf8(payload.get("session_id"), 96),
            "submission_id": _truncate_utf8(payload.get("submission_id"), 96),
            "interaction_id": _truncate_utf8(payload.get("interaction_id"), 96),
            "turn_id": _truncate_utf8(payload.get("turn_id"), 96),
            "visible_response": {
                "format_version": "rpg_visible_response_v1",
                "narration": "",
                "messages": [],
                "plain_text": text,
            },
            "response": text,
            "content": text,
            # The strip's threads are never dropped silently (ambient-talk.md, 5): the rail re-reads the session.
            "around_you": {"dropped": True} if payload.get("around_you") else {},
            "response_budget": {
                "compacted": True,
                "fallback": True,
                "absolute": True,
                "original_bytes": original_bytes,
                "maximum_bytes": max_bytes,
            },
        }
    )


def _around_you_without_lines(value: Any) -> dict[str, Any]:
    """The "Around you" strip in a shortened reply: its threads kept, their lines left out and marked so, for the rail
    to read them by id (ambient-talk.md, 5); never dropped silently."""
    strip = _dict(value)
    if not strip:
        return {}
    threads = [{key: item for key, item in _dict(thread).items() if key != "lines"}
               for thread in (strip.get("threads") or ())[:6] if isinstance(thread, dict)]
    signs = [str(line)[:200] for line in (strip.get("signs") or ())[:3]]
    return {"shown": strip.get("shown") is True, "threads": threads, "lines_dropped": True,
            **({"signs": signs} if signs else {})}


def _compact_outcome(value: Any) -> dict[str, Any]:
    """A turn's outcome as the play screen reads it: its presentation (the card's facts, the changed sections, the
    suggestions, choices and dice) and model calls whole, without the changes it applied (a change's own state, a fight's
    or a map's, is the bulk of an outcome; the screen reads the presentation, and a change is whole or absent)."""
    outcome = _dict(value)
    if not outcome:
        return {}
    presentation = _dict(outcome.get("presentation"))
    return _drop_empty({
        **{key: outcome.get(key) for key in ("format_version", "kind", "turn_id", "submission_id", "revision",
                                              "document_version", "planned_action") if outcome.get(key) is not None},
        "intent": _bounded_dict(outcome.get("intent"), max_items=8, text_bytes=256),
        "presentation": {
            **_bounded_dict(presentation, max_items=12, text_bytes=512),
            **{key: presentation[key] for key in ("facts", "changed_sections", "suggestions", "choices", "rolls", "notices")
               if isinstance(presentation.get(key), list)},
        },
        "model_calls": _dict(outcome.get("model_calls")),
    })


def _compact_visible_response(value: Any, *, account: Any = "") -> dict[str, Any]:
    """``account``: the game's own words for the turn, which stand in while the storyteller still writes (a turn
    narrated after its commit has no visible words yet)."""
    visible = _dict(value)
    narration = _truncate_utf8(visible.get("narration"), 8_000)
    links = _dict(visible.get("links"))
    raw_message_links = links.get("messages") if isinstance(links.get("messages"), list) else []
    messages: list[dict[str, Any]] = []
    message_links: list[list[dict[str, Any]]] = []
    raw_messages = visible.get("messages")
    if isinstance(raw_messages, list):
        for index, raw in enumerate(raw_messages[:8]):
            message = _dict(raw)
            text = _truncate_utf8(message.get("text"), 4_000)
            bounded = _drop_empty(
                {
                    "kind": _truncate_utf8(message.get("kind"), 64),
                    "speaker_id": _truncate_utf8(message.get("speaker_id"), 256),
                    "speaker": _truncate_utf8(message.get("speaker"), 128),
                    "text": text,
                    # Words told inside the scene (scene-prose.md, 2): shown there, never as a second line.
                    "in_scene": True if message.get("in_scene") is True else None,
                }
            )
            if bounded:
                messages.append(bounded)
                row = raw_message_links[index] if index < len(raw_message_links) else None
                message_links.append(_spans_kept(row, message.get("text"), text, "entry_id"))
    plain_text = _truncate_utf8(visible.get("plain_text"), 12_000)
    if not plain_text:
        paragraphs = [narration] if narration else []
        for message in messages:
            text = _truncate_utf8(message.get("text"), 4_000)
            speaker = _truncate_utf8(message.get("speaker"), 128)
            if text:
                paragraphs.append(f'{speaker}: "{text}"' if speaker else text)
        plain_text = _truncate_utf8("\n\n".join(paragraphs), 12_000)
    if not plain_text:
        plain_text = _truncate_utf8(account, 12_000) or _SHORTENED_TEXT
    return _drop_empty(
        {
            "format_version": _truncate_utf8(
                visible.get("format_version") or "rpg_visible_response_v1",
                128,
            ),
            "narration": narration,
            "messages": messages,
            "plain_text": plain_text,
            # Where its quotes are and whose, and the names that open their lore (scene-prose.md, 3; EV-12, EV-13):
            # small, and the play screen reads them, so a shortened reply still shows the scene as told.
            "voices": _drop_empty({"narration": _spans_kept(
                _dict(visible.get("voices")).get("narration"), visible.get("narration"), narration, "speaker_id")}),
            "links": _drop_empty({
                "narration": _spans_kept(links.get("narration"), visible.get("narration"), narration, "entry_id"),
                "messages": message_links if any(message_links) else [],
            }),
        }
    )


_SPANS_KEPT = 64


def _spans_kept(raw: Any, original: Any, shown: str, owner: str) -> list[dict[str, Any]]:
    """The spans (``{owner, "start", "end"}``, code-point offsets into ``original``) still covering the same words in
    ``shown``, the text as the shortened reply carries it (stripped, maybe cut): a span past the cut is dropped."""
    text = str(original) if original is not None else ""
    lead = len(text) - len(text.lstrip())
    kept: list[dict[str, Any]] = []
    for span in raw if isinstance(raw, list) else []:
        if len(kept) >= _SPANS_KEPT or not isinstance(span, dict):
            continue
        start, end = span.get("start"), span.get("end")
        if not (isinstance(start, int) and isinstance(end, int)) or isinstance(start, bool) or isinstance(end, bool):
            continue
        start, end = start - lead, end - lead
        if 0 <= start < end <= len(shown) and shown[start:end] == text[start + lead:end + lead]:
            kept.append({owner: _truncate_utf8(span.get(owner), 256), "start": start, "end": end})
    return kept


def _compact_state(value: Any) -> dict[str, Any]:
    state = _dict(value)
    domains: list[str] = []
    raw_domains = state.get("changed_domains")
    if isinstance(raw_domains, list):
        domains = [
            text
            for item in raw_domains[:12]
            if (text := _truncate_utf8(item, 128))
        ]
    return _drop_empty(
        {
            "revision": _safe_scalar(state.get("revision")),
            "changed": bool(state.get("changed")),
            "changed_domains": domains,
        }
    )


def _bounded_dict(value: Any, *, max_items: int, text_bytes: int) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for key, item in list(_dict(value).items())[:max_items]:
        bounded_key = _truncate_utf8(key, 128)
        if not bounded_key:
            continue
        output[bounded_key] = (
            _safe_scalar(item)
            if isinstance(item, (bool, int, float)) or item is None
            else _truncate_utf8(item, text_bytes)
        )
    return _drop_empty(output)


def _numeric_dict(value: Any, *, max_items: int) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for key, item in list(_dict(value).items())[:max_items]:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            continue
        output[_truncate_utf8(key, 128)] = item
    return output


def _truncate_utf8(value: Any, maximum_bytes: int) -> str:
    text = str(value).strip() if value is not None else ""
    encoded = text.encode("utf-8")
    if len(encoded) <= maximum_bytes:
        return text
    suffix = "..."
    budget = max(0, maximum_bytes - len(suffix))
    shortened = encoded[:budget]
    while shortened:
        try:
            return shortened.decode("utf-8") + suffix
        except UnicodeDecodeError:
            shortened = shortened[:-1]
    return suffix[:maximum_bytes]


def _safe_scalar(value: Any) -> Any:
    return value if value is None or isinstance(value, (bool, int, float)) else None


def _drop_empty(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if item is not None and item != {} and item != [] and item != ""
    }


def _dict(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}

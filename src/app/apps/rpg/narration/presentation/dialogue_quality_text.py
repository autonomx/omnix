"""What a line of dialogue is read for: its topic, whom it is said to, what grounds it and what it must not leak."""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

from .dialogue_quality_session import (
    npc_profile_by_id as _npc_profile_by_id, npc_profile_by_name as _npc_profile_by_name,
    present_npc_ids as _present_npc_ids, location_name as _location_name, normalize as _normalize, as_dict as _dict,
    as_text as _text,
)
from .visible_response import build_visible_response
from app.apps.rpg.foundation.state import access as _sections


def _dialogue_mode(
    player_input: str,
    *,
    profile: dict[str, Any],
    session: dict[str, Any],
    repeated_topic: bool,
) -> str:
    normalized = _normalize(player_input)
    if any(term in normalized for term in ("private secret", "hidden letter", "hidden letters", "shameful secret")):
        return "private_secret_probe"
    if any(term in normalized.split() for term in ("coward", "useless", "idiot", "stupid")) and any(
        term in normalized for term in ("demand", "answer", "tell me")
    ):
        return "hostile_noncombat"
    if any(term in normalized for term in ("frightened", "afraid", "terrified")) and any(
        term in normalized for term in ("fail", "failing", "depending on me")
    ):
        return "emotional_disclosure"
    trust = _relationship_trust(session, profile)
    if "only just met" in normalized or (
        trust == "low"
        and _topic(player_input) in {"general", "opinion", "local_knowledge"}
    ):
        return "relationship_low_trust"
    if any(term in normalized for term in ("repeatedly helped", "earned my trust", "earned your trust")) or (
        trust == "high" and _topic(player_input) in {"general", "opinion", "local_knowledge"}
    ):
        return "relationship_high_trust"
    if repeated_topic:
        return "repetition_repair"
    if _topic(player_input) == "business":
        return "business"
    if _topic(player_input) in {
        "wellbeing",
        "combat",
        "local_knowledge",
        "opinion",
        "identity",
    }:
        return _topic(player_input)
    return ""


def _relationship_trust(session: dict[str, Any], profile: dict[str, Any]) -> str:
    npc_id = _text(profile.get("npc_id") or profile.get("id"))
    name = _normalize(profile.get("name"))
    state = _dict(session.get("state"))
    simulation = _dict(_sections.simulation_state_of(session))
    candidates: list[Any] = []
    for container in (
        _dict(state.get("relationship_index")),
        _dict(simulation.get("relationships")),
        _dict(simulation.get("relationship_state")),
    ):
        candidates.extend((container.get(npc_id), container.get(name), container.get(_normalize(npc_id))))
    relationships = state.get("relationships")
    if isinstance(relationships, dict):
        candidates.extend((relationships.get(npc_id), relationships.get(name)))
    elif isinstance(relationships, list):
        candidates.extend(
            item
            for item in relationships
            if isinstance(item, dict)
            and (
                _text(item.get("npc_id") or item.get("id")) == npc_id
                or _normalize(item.get("name")) == name
            )
        )
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        for key in ("trust_label", "trust", "stance"):
            value = candidate.get(key)
            if isinstance(value, str):
                normalized = _normalize(value)
                if normalized in {"low", "hostile", "suspicious", "unknown outsider"}:
                    return "low"
                if normalized in {"high", "trusted", "ally", "close"}:
                    return "high"
            if isinstance(value, (int, float)):
                if -1 <= value <= 1:
                    if value >= 0.5:
                        return "high"
                    if value <= -0.1:
                        return "low"
                else:
                    if value >= 50:
                        return "high"
                    if value <= -10:
                        return "low"
        score = candidate.get("score")
        if isinstance(score, (int, float)):
            if score >= 50:
                return "high"
            if score <= -10:
                return "low"
    return "neutral"


def _recent_npc_line(interaction: dict[str, Any]) -> str:
    line = _text(interaction.get("npc_line"))
    if line:
        return line
    return _text(_npc_message(_dict(interaction.get("visible_response"))).get("text"))


def _scene_action(speaker: str, topic: str, location: str) -> str:
    return f"{speaker} considers the question, briefly taking in {location} before answering."


def _apply_visible_response(result: dict[str, Any], visible: dict[str, Any]) -> None:
    narration = _text(visible.get("narration"))
    message = _npc_message(visible)
    npc = {
        "speaker_id": message.get("speaker_id"),
        "speaker": message.get("speaker"),
        "line": message.get("text"),
    }
    result["visible_response"] = {"narration": narration, "npc": deepcopy(npc)}
    result["final_narration"] = narration
    result["narration"] = narration
    result["summary"] = narration
    result["npc"] = deepcopy(npc)
    result["canonical_visible_response"] = deepcopy(visible)
    result["first_call_visible_response"] = {
        "canonical_visible_response": deepcopy(visible),
        "visible_response": deepcopy(visible),
    }
    for key in ("result", "resolved_result"):
        nested = result.get(key)
        if isinstance(nested, dict):
            nested.update(
                {
                    "visible_response": deepcopy(result["visible_response"]),
                    "final_narration": narration,
                    "narration": narration,
                    "summary": narration,
                    "npc": deepcopy(npc),
                    "canonical_visible_response": deepcopy(visible),
                    "first_call_visible_response": deepcopy(
                        result["first_call_visible_response"]
                    ),
                }
            )


def _apply_absent_visible_response(result: dict[str, Any], visible: dict[str, Any]) -> None:
    narration = _text(visible.get("narration"))
    result["visible_response"] = {"narration": narration, "npc": {}}
    result["final_narration"] = narration
    result["narration"] = narration
    result["summary"] = narration
    result["npc"] = {}
    result["canonical_visible_response"] = deepcopy(visible)
    result["first_call_visible_response"] = {
        "canonical_visible_response": deepcopy(visible),
        "visible_response": deepcopy(visible),
    }
    for key in ("result", "resolved_result"):
        nested = result.get(key)
        if isinstance(nested, dict):
            nested.update(
                {
                    "visible_response": deepcopy(result["visible_response"]),
                    "final_narration": narration,
                    "narration": narration,
                    "summary": narration,
                    "npc": {},
                    "canonical_visible_response": deepcopy(visible),
                    "first_call_visible_response": deepcopy(
                        result["first_call_visible_response"]
                    ),
                }
            )


def _referenced_absent_visible_response(
    result: dict[str, Any],
    session: dict[str, Any],
    player_input: str,
) -> dict[str, Any]:
    priority = _dict(_grounding_packet(result).get("priority_context"))
    absent_ids = [
        _text(value)
        for value in priority.get("referenced_absent_npc_ids", [])
        if _text(value)
    ]
    if not absent_ids:
        target = _target_name(player_input)
        profile = _npc_profile_by_name(session, target)
        npc_id = _text(profile.get("npc_id") or profile.get("id"))
        present_ids = _present_npc_ids(session)
        if npc_id and present_ids and npc_id not in present_ids:
            absent_ids = [npc_id]
    if not absent_ids:
        return {}
    npc_id = absent_ids[0]
    profile = _npc_profile_by_id(session, npc_id)
    name = _text(profile.get("name")) or npc_id.replace("npc:", "").replace("_", " ").title()
    location = _location_name(session) or "the current location"
    narration = f"{name} is not here; there is no sign of them in {location} at the moment."
    return {
        "format_version": "rpg_visible_response_v1",
        "narration": narration,
        "messages": [],
        "plain_text": narration,
    }


def _addressed_profiles(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        item
        for item in _dict(_grounding_packet(result).get("npc_context")).get("addressed_npcs", [])
        if isinstance(item, dict) and _text(item.get("name"))
    ]


def _compose_visible_plain_text(visible: dict[str, Any]) -> str:
    narration = _text(visible.get("narration"))
    paragraphs = [narration] if narration else []
    paragraphs.extend(
        f'{_text(item.get("speaker"))}: "{_text(item.get("text"))}"'
        for item in visible.get("messages", [])
        if isinstance(item, dict)
    )
    return "\n\n".join(paragraphs)


def _grounding_packet(result: dict[str, Any]) -> dict[str, Any]:
    diagnostics = _dict(result.get("first_call_grounding_diagnostics"))
    if not diagnostics:
        diagnostics = _dict(_dict(result.get("result")).get("first_call_grounding_diagnostics"))
    return _dict(diagnostics.get("turn_grounding_packet"))


def _is_nonstateful_direct_dialogue(result: dict[str, Any]) -> bool:
    sources = (result, _dict(result.get("result")), _dict(result.get("resolved_result")))
    stateful = _first_value(sources, "stateful")
    action = _text(_first_value(sources, "action_type", "semantic_action_type"))
    family = _text(_first_value(sources, "semantic_family"))
    visible = build_visible_response(result)
    return stateful is not True and bool(_npc_message(visible)) and (
        action == "npc_interpretive_dialogue" or family == "social"
    )


def _addressed_profile(
    result: dict[str, Any],
    session: dict[str, Any],
    visible: dict[str, Any],
) -> dict[str, Any]:
    message = _npc_message(visible)
    speaker_id = _text(message.get("speaker_id"))
    speaker = _text(message.get("speaker"))
    simulation = _dict(_sections.simulation_state_of(session))
    runtime = _dict(_sections.runtime_state_of(session))
    candidates: list[dict[str, Any]] = []
    containers = (
        _dict(_sections.npc_index_of(simulation)),
        _dict(simulation.get("npcs")),
        _dict(_sections.npc_index_of(runtime)),
        _dict(_dict(simulation.get("social_state")).get("profiles")),
        _dict(_dict(runtime.get("social_state")).get("profiles")),
    )
    for container in containers:
        for key, value in container.items():
            if isinstance(value, dict):
                candidates.append({"id": key, **value})
    packet = _grounding_packet(result)
    addressed = _dict(packet.get("npc_context")).get("addressed_npcs", [])
    candidates.extend(item for item in addressed if isinstance(item, dict))
    target_ids = {_normalize(speaker_id), _normalize(speaker)}
    for profile in candidates:
        ids = {_normalize(profile.get(key)) for key in ("id", "npc_id", "name")}
        if target_ids & ids:
            return deepcopy(profile)
    return {"id": speaker_id, "npc_id": speaker_id, "name": speaker}


def _private_leak_terms(profile: dict[str, Any], text: str) -> list[str]:
    private_values: list[str] = []
    biography = _dict(profile.get("biography"))
    inventory = _dict(profile.get("inventory"))
    if isinstance(biography.get("private"), str):
        private_values.append(biography["private"])
    if isinstance(inventory.get("private"), list):
        private_values.extend(str(value) for value in inventory["private"])
    forbidden = _dict(profile.get("knowledge_boundaries")).get("must_not_reveal")
    if isinstance(forbidden, list):
        private_values.extend(str(value) for value in forbidden)
    normalized_text = _normalize(text)
    leaks: set[str] = set()
    for value in private_values:
        words = _normalize(value).split()
        phrases = [" ".join(words)] if len(words) <= 8 else [" ".join(words[i:i + 5]) for i in range(len(words) - 4)]
        leaks.update(phrase for phrase in phrases if len(phrase.split()) >= 3 and phrase in normalized_text)
    return sorted(leaks)


def _near_duplicate_recent(line: str, recent: list[dict[str, Any]]) -> bool:
    current = set(_normalize(line).split())
    if len(current) < 6:
        return False
    for event in recent[-6:]:
        prior = _text(event.get("npc_line"))
        if not prior:
            prior = _text(_npc_message(_dict(event.get("visible_response"))).get("text"))
        prior_words = set(_normalize(prior).split())
        if len(prior_words) >= 6 and len(current & prior_words) / max(1, len(current | prior_words)) >= 0.72:
            return True
    return False


def _has_specific_grounding(text: str, profile: dict[str, Any]) -> bool:
    normalized = _normalize(text)
    public = _normalize(_dict(profile.get("biography")).get("public"))
    tokens = set(public.split())
    values = _dict(profile.get("personality")).get("values")
    if isinstance(values, list):
        for value in values:
            tokens.update(_normalize(value).split())
    tokens -= {"the", "and", "that", "with", "from", "this", "his", "her", "their", "they", "have"}
    return any(len(token) >= 5 and token in normalized for token in tokens)


def _looks_like_direct_answer(line: str, player_input: str) -> bool:
    topic_terms = {
        "business": {"business", "steady", "regulars", "road", "trade", "rooms", "food"},
        "wellbeing": {"day", "fine", "steady", "tired", "worse", "quiet"},
        "combat": {"guard", "footing", "stance", "blow", "fight", "combat"},
        "local_knowledge": {"road", "town", "travelers", "guards", "rumors"},
        "opinion": {"think", "trust", "prefer", "judgment", "believe"},
    }.get(_topic(player_input), set())
    return bool(line) and (not topic_terms or bool(topic_terms & set(_normalize(line).split())))


def _topic(text: str) -> str:
    value = _normalize(text)
    if any(term in value for term in (
        "business", "customers", "patrons", "trade", "tavern doing", "ale is selling", "ale selling",
        "common room is empty", "common room empty", "rooms empty",
    )):
        return "business"
    if any(term in value for term in (
        "your day", "how are you", "how do you feel", "doing today", "going", "feels tired", "feel tired", "are you tired",
    )):
        return "wellbeing"
    if any(term in value for term in (
        "old road", "the road", "about the road", "town", "rumor", "around here", "local", "travelers",
        "guards still", "guards stop", "stop here", "road is safe",
    )):
        return "local_knowledge"
    if any(term in value for term in ("sword", "combat", "fight", "battle", "stance", "warrior")):
        return "combat"
    if any(term in value for term in ("think", "opinion", "prefer", "believe", "trustworthy")):
        return "opinion"
    if any(term in value for term in ("who are you", "your name", "about yourself")):
        return "identity"
    return "general"


def _public_profile_sentence(profile: dict[str, Any]) -> str:
    """What anyone may know of the speaker: the first two sentences of their public biography."""
    public = _text(_dict(profile.get("biography")).get("public"))
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", public) if sentence.strip()]
    return " ".join(sentences[:2])


def _target_name(player_input: str) -> str:
    match = re.search(
        r"\b(?:ask(?:\s+for)?|tell|speak to|talk to)\s+([A-Z][\w'-]+|[a-z][\w'-]+)",
        player_input,
    )
    if not match:
        return ""
    value = match.group(1)
    return value[:1].upper() + value[1:]


def _npc_message(visible: dict[str, Any]) -> dict[str, Any]:
    messages = visible.get("messages")
    if isinstance(messages, list):
        for item in messages:
            if isinstance(item, dict) and _text(item.get("kind")) == "npc_dialogue":
                return item
    npc = _dict(visible.get("npc"))
    return {
        "speaker_id": npc.get("speaker_id") or npc.get("npc_id") or npc.get("id"),
        "speaker": npc.get("speaker") or npc.get("name"),
        "text": npc.get("line") or npc.get("text"),
    } if npc else {}


def _first_value(sources: tuple[dict[str, Any], ...], *keys: str) -> Any:
    for source in sources:
        for key in keys:
            if source.get(key) is not None:
                return source.get(key)
    return None


def _is_player_restatement(line: str, player_input: str) -> bool:
    line_normalized = _normalize(line)
    input_normalized = _normalize(player_input)
    return bool(line_normalized and input_normalized) and (
        line_normalized == input_normalized
        or input_normalized in line_normalized and len(line_normalized) <= len(input_normalized) + 35
    )


def _word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))

"""Deterministic quality policy and repair for direct NPC dialogue."""
from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import replace
from typing import Any, Mapping

from .dialogue_quality_session import (
    npc_profile_by_id as _npc_profile_by_id, npc_profile_by_name as _npc_profile_by_name,
    referenced_profiles_from_session as _referenced_profiles_from_session, recent_interactions as _recent_interactions,
    location_name as _location_name, normalize as _normalize, as_dict as _dict, as_text as _text,
)
from .visible_response import build_visible_response
from app.apps.rpg.foundation.state import access as _sections
from .dialogue_quality_text import (
    _addressed_profile, _addressed_profiles, _apply_absent_visible_response, _apply_visible_response,
    _compose_visible_plain_text, _dialogue_mode, _has_specific_grounding, _is_nonstateful_direct_dialogue,
    _is_player_restatement, _looks_like_direct_answer, _near_duplicate_recent, _npc_message, _private_leak_terms,
    _public_profile_sentence, _recent_npc_line, _referenced_absent_visible_response, _scene_action, _target_name,
    _topic, _word_count,
)

DIALOGUE_QUALITY_VERSION = "rpg_dialogue_quality_v2"
TARGET_MIN_WORDS = 45
TARGET_MAX_WORDS = 110
_HARD_MIN_LINE_WORDS = 14
_HARD_MAX_TOTAL_WORDS = 150
_GENERIC_PHRASES = (
    "answers carefully",
    "tired but genuine smile",
    "ask that plainly again",
    "as best i can",
    "looks up from the counter",
    "looks up from his work",
)


def dialogue_quality_contract_text() -> str:
    return (
        "For safe non-stateful direct NPC dialogue, return one compact scene action and an NPC line. "
        "Aim for 45-110 words total. Directly answer the player's question, use one specific public scene/profile detail, "
        "keep the NPC's established speech style, and use recent dialogue to avoid repeating the same answer. "
        "An optional conversational or story hook is encouraged. Never reveal private biography, private inventory, "
        "hidden faction knowledge, or invent prices, inventory changes, rewards, quest progress, or other hard-state changes. "
        "Do not merely restate the player's input and do not use generic filler such as 'answers carefully'."
    )


def enforce_dialogue_quality(
    result: dict[str, Any],
    *,
    session: dict[str, Any] | None,
    player_input: str,
) -> dict[str, Any]:
    if not _is_nonstateful_direct_dialogue(result):
        return result
    session = session if isinstance(session, dict) else {}
    absent = _referenced_absent_visible_response(result, session, player_input)
    if absent:
        output = deepcopy(result)
        _apply_absent_visible_response(output, absent)
        output["dialogue_quality"] = {
            "acceptable": True,
            "violations": [],
            "warnings": [],
            "format_version": DIALOGUE_QUALITY_VERSION,
            "repaired": True,
            "repair_source": "authoritative_absent_npc_repair_v1",
            "target_word_range": [TARGET_MIN_WORDS, TARGET_MAX_WORDS],
        }
        return output
    visible = build_visible_response(result, player_input)
    canonical = _dict(result.get("canonical_narrative_response"))
    generation = _dict(canonical.get("generation"))
    if _text(generation.get("source")) == "structured_provider":
        profiles = _addressed_profiles(result)
        leaked_terms = sorted(
            {
                term
                for profile in profiles
                for term in _private_leak_terms(profile, _text(visible.get("plain_text")))
            }
        )
        output = deepcopy(result)
        output["dialogue_quality"] = {
            "acceptable": not leaked_terms and bool(_text(visible.get("plain_text"))),
            "violations": ["private_profile_leak"] if leaked_terms else [],
            "warnings": [],
            "format_version": DIALOGUE_QUALITY_VERSION,
            "repaired": False,
            "repair_source": "structured_provider_owned_prose_v1",
            "private_leak_terms": leaked_terms,
            "target_word_range": [TARGET_MIN_WORDS, TARGET_MAX_WORDS],
        }
        return output
    visible = _repair_multi_speaker_visible_response(
        result,
        visible,
        session=session,
        player_input=player_input,
    )
    structured_messages = [
        item for item in visible.get("messages", []) if isinstance(item, dict)
    ]
    if len(structured_messages) > 1:
        profiles = _addressed_profiles(result)
        combined = _text(visible.get("plain_text"))
        leaked_terms = sorted(
            {
                term
                for profile in profiles
                for term in _private_leak_terms(profile, combined)
            }
        )
        if leaked_terms:
            for message in structured_messages:
                message["text"] = "I can answer only from what is known here and now."
            visible["plain_text"] = _compose_visible_plain_text(visible)
        output = deepcopy(result)
        _apply_visible_response(output, visible)
        output["dialogue_quality"] = {
            "acceptable": not leaked_terms,
            "violations": ["private_profile_leak"] if leaked_terms else [],
            "warnings": [],
            "format_version": DIALOGUE_QUALITY_VERSION,
            "repaired": True,
            "repair_source": "multi_speaker_structure_repair_v1",
            "private_leak_terms": leaked_terms,
            "target_word_range": [TARGET_MIN_WORDS, TARGET_MAX_WORDS],
        }
        return output
    profile = _addressed_profile(result, session, visible)
    recent = _recent_interactions(session)
    assessment = assess_dialogue_quality(
        visible,
        player_input=player_input,
        profile=profile,
        recent_interactions=recent,
    )
    repaired = False
    provider_authored = _result_used_llm(result)
    if not assessment["acceptable"] and not provider_authored:
        visible = build_profile_aware_dialogue_fallback(
            player_input=player_input,
            profile=profile,
            session=session,
            recent_interactions=recent,
        )
        assessment = assess_dialogue_quality(
            visible,
            player_input=player_input,
            profile=profile,
            recent_interactions=recent,
            allow_deterministic_fallback=True,
        )
        repaired = True

    output = deepcopy(result)
    _apply_visible_response(output, visible)
    quality_requires_retry = bool(provider_authored and not assessment["acceptable"])
    diagnostics = {
        **assessment,
        "format_version": DIALOGUE_QUALITY_VERSION,
        "repaired": repaired,
        "repair_source": (
            "profile_aware_deterministic_fallback_v2"
            if repaired
            else (
                "provider_visible_response_preserved_llm_only_policy_v1"
                if provider_authored
                else "provider_visible_response"
            )
        ),
        "provider_authored": provider_authored,
        "quality_requires_provider_retry": quality_requires_retry,
        "deterministic_replacement_forbidden": provider_authored,
        "target_word_range": [TARGET_MIN_WORDS, TARGET_MAX_WORDS],
    }
    output["dialogue_quality"] = diagnostics
    nested = output.get("result")
    if isinstance(nested, dict):
        nested["dialogue_quality"] = deepcopy(diagnostics)
    return output


def _result_used_llm(result: Mapping[str, Any]) -> bool:
    if result.get("llm_called") is True:
        return True
    for key in ("result", "resolved_result"):
        nested = result.get(key)
        if isinstance(nested, Mapping) and nested.get("llm_called") is True:
            return True
    canonical = _dict(result.get("canonical_narrative_response"))
    generation = _dict(canonical.get("generation"))
    return _text(generation.get("source")) == "structured_provider"


def assess_dialogue_quality(
    visible: dict[str, Any],
    *,
    player_input: str,
    profile: dict[str, Any] | None = None,
    recent_interactions: list[dict[str, Any]] | None = None,
    allow_deterministic_fallback: bool = False,
) -> dict[str, Any]:
    profile = profile if isinstance(profile, dict) else {}
    recent = recent_interactions or []
    narration = _text(visible.get("narration"))
    message = _npc_message(visible)
    speaker = _text(message.get("speaker"))
    line = _text(message.get("text"))
    combined = " ".join(part for part in (narration, line) if part)
    violations: list[str] = []
    warnings: list[str] = []

    if not speaker:
        violations.append("missing_npc_speaker")
    expected = _text(profile.get("name"))
    if expected and speaker and _normalize(expected) != _normalize(speaker):
        violations.append("speaker_mismatch")
    if not line:
        violations.append("missing_npc_line")
    line_words = _word_count(line)
    total_words = _word_count(combined)
    if line and line_words < _HARD_MIN_LINE_WORDS:
        violations.append("npc_line_too_brief")
    if total_words > _HARD_MAX_TOTAL_WORDS:
        violations.append("response_too_long")
    if total_words < TARGET_MIN_WORDS:
        warnings.append("below_target_word_range")
    if total_words > TARGET_MAX_WORDS:
        warnings.append("above_target_word_range")
    if line and _is_player_restatement(line, player_input):
        violations.append("player_input_restatement")
    if any(phrase in combined.casefold() for phrase in _GENERIC_PHRASES):
        violations.append("generic_stock_phrase")

    leaked_terms = _private_leak_terms(profile, combined)
    if leaked_terms:
        violations.append("private_profile_leak")
    repeated = _near_duplicate_recent(line, recent)
    if repeated:
        violations.append("near_duplicate_recent_response")
    if not _has_specific_grounding(combined, profile):
        warnings.append("limited_profile_specificity")
    if not _looks_like_direct_answer(line, player_input):
        warnings.append("direct_answer_not_obvious")

    if allow_deterministic_fallback:
        violations = [item for item in violations if item != "npc_line_too_brief"]
    return {
        "acceptable": not violations,
        "violations": violations,
        "warnings": warnings,
        "speaker": speaker,
        "line_words": line_words,
        "total_words": total_words,
        "private_leak_terms": leaked_terms,
        "near_duplicate_recent": repeated,
    }


def build_profile_aware_dialogue_fallback(
    *,
    player_input: str,
    profile: dict[str, Any] | None,
    session: dict[str, Any] | None,
    recent_interactions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    profile = profile if isinstance(profile, dict) else {}
    session = session if isinstance(session, dict) else {}
    recent = recent_interactions or []
    speaker = _text(profile.get("name")) or _target_name(player_input) or "NPC"
    speaker_id = _text(profile.get("npc_id") or profile.get("id"))
    topic = _topic(player_input)
    repeated_topic = any(
        topic != "general"
        and topic
        in {
            _topic(_text(item.get("player_input"))),
            _topic(_recent_npc_line(item)),
        }
        for item in recent[-6:]
    )
    mode = _dialogue_mode(
        player_input,
        profile=profile,
        session=session,
        repeated_topic=repeated_topic,
    )
    location = _location_name(session) or "the room"
    narration = _scene_action(speaker, topic, location)
    line = _fallback_line(
        speaker=speaker,
        topic=topic,
        mode=mode,
        repeated_topic=repeated_topic,
        profile=profile,
        location=location,
    )
    return {
        "format_version": "rpg_visible_response_v1",
        "narration": narration,
        "messages": [
            {
                "kind": "npc_dialogue",
                "speaker_id": speaker_id or None,
                "speaker": speaker,
                "text": line,
            }
        ],
        "plain_text": f'{narration}\n\n{speaker}: "{line}"',
        "npc": {"speaker_id": speaker_id or None, "speaker": speaker, "line": line},
    }


def _fallback_line(
    *,
    speaker: str,
    topic: str,
    mode: str,
    repeated_topic: bool,
    profile: dict[str, Any],
    location: str,
) -> str:
    """A line from the speaker's own profile, in no world's words but theirs (A4: the starter town's innkeeper had
    lines of his own here, and every world's people talked of its old road)."""
    continuity = "Like I said, " if repeated_topic else ""
    public = _public_profile_sentence(profile)
    if mode == "emotional_disclosure":
        return ("Being frightened does not make you faithless. Name the fear plainly, and we can separate the danger "
                "from the shame. Who are you most afraid of failing?")
    if mode == "hostile_noncombat":
        return ("You can be angry without making this a fight. Lower your voice and ask the question plainly, and I "
                "will answer it; keep throwing insults and this conversation is over.")
    if mode == "private_secret_probe":
        return ("Some stories are mine to keep. Trust is earned by what people do when things turn bad, not by forcing "
                "open another person's private history. Ask what I can tell you openly instead.")
    if mode == "relationship_low_trust":
        return re.sub(r"\s+", " ", f"We have only just met, so I will tell you what anyone may hear. {public} "
                      "Keep your word, and you may earn trust enough for the rest later.").strip()
    if mode == "relationship_high_trust":
        return re.sub(r"\s+", " ", f"You have earned more than a stranger's answer. {public}").strip()
    detail = public or f"Things around {location} have been steady, though conditions keep changing."
    if topic == "wellbeing":
        detail = f"{speaker} has had a demanding but manageable day, with enough quiet to notice what others miss."
    elif topic == "opinion":
        detail = f"From practical experience, {speaker} trusts sound judgment more than showy certainty."
    line = f"{continuity}{detail} What did you notice before you came in?"
    return re.sub(r"\s+", " ", line).strip()


def build_canonical_dialogue_quality_context(
    result: dict[str, Any],
    *,
    player_input: str,
) -> dict[str, Any]:
    """Build a bounded public-only repair contract before canonical publication."""

    session = _dict(result.get("session"))
    fast_path = _text(
        _dict(result.get("first_call_grounding_diagnostics")).get("source")
    ) == "fast_visible_dialogue_v1"
    nested = _dict(result.get("result"))
    runtime_state = _dict(_sections.runtime_state_of(session)) or _dict(
        _sections.runtime_state_of(result)
    )
    performance = _dict(_sections.performance_of(runtime_state))
    llm_prose_required = bool(
        fast_path
        or result.get("require_llm_dialogue_prose") is True
        or nested.get("require_llm_dialogue_prose") is True
        or performance.get("enable_live_narration_llm") is True
    )
    addressed_profiles = _addressed_profiles(dict(result)) or _referenced_profiles_from_session(
        session,
        player_input,
    )
    addressed_speaker_ids = [
        _text(profile.get("id") or profile.get("npc_id"))
        for profile in addressed_profiles
        if _text(profile.get("id") or profile.get("npc_id"))
    ]
    if len(addressed_speaker_ids) > 1:
        llm_prose_required = True
    absent = _referenced_absent_visible_response(result, session, player_input)
    if absent:
        return {
            "format_version": "rpg_canonical_dialogue_quality_context_v1",
            "mode": "absent_npc",
            "required_fragments": ["not here"],
            "narration": _text(absent.get("narration")),
            "speaker_id": "",
            "speaker": "",
            "speaker_ids": [],
            "line": "",
            "fast_path": fast_path,
            "llm_prose_required": False,
        }
    npc = _dict(result.get("npc"))
    speaker_id = _text(npc.get("speaker_id") or npc.get("id"))
    speaker = _text(npc.get("speaker") or npc.get("name"))
    profile = _npc_profile_by_id(session, speaker_id) or _npc_profile_by_name(
        session, speaker
    )
    recent = _recent_interactions(session)
    topic = _topic(player_input)
    repeated_topic = any(
        topic != "general"
        and topic
        in {
            _topic(_text(item.get("player_input"))),
            _topic(_recent_npc_line(item)),
        }
        for item in recent[-6:]
    )
    mode = _dialogue_mode(
        player_input,
        profile=profile,
        session=session,
        repeated_topic=repeated_topic,
    )
    if len(addressed_speaker_ids) > 1:
        mode = "group_conversation"
    # A mode guides the writer; no words are required of it (the starter town's benchmark required "old road" and
    # "caravan crews" of every world's people). Only an absent person's "not here" is (above).
    return {
        "format_version": "rpg_canonical_dialogue_quality_context_v1",
        "mode": mode,
        "required_fragments": [],
        "speaker_id": speaker_id,
        "speaker": speaker,
        "speaker_ids": addressed_speaker_ids or ([speaker_id] if speaker_id else []),
        "fast_path": fast_path,
        "llm_prose_required": llm_prose_required,
    }


def repair_canonical_dialogue_response(
    response: Any,
    context: dict[str, Any] | None,
) -> Any:
    """Apply a bounded deterministic repair before canonical persistence."""

    context = _dict(context)
    requirements = tuple(
        _text(fragment) for fragment in context.get("required_fragments", []) if _text(fragment)
    )
    if not requirements:
        return response
    combined = _normalize(
        " ".join(_text(block.text) for block in getattr(response, "blocks", ()))
    )
    missing = tuple(
        fragment
        for fragment in requirements
        if _normalize(fragment) not in combined
    )
    if not missing:
        return response

    generation = getattr(response, "generation", None)
    if _text(getattr(generation, "source", "")) == "structured_provider":
        diagnostics = {
            "dialogue_quality_contract_met": False,
            "dialogue_quality_mode": _text(context.get("mode")),
            "dialogue_quality_missing_fragments": list(missing),
        }
        return replace(
            response,
            generation=replace(
                response.generation,
                metadata={**dict(response.generation.metadata), **diagnostics},
            ),
            metadata={**dict(response.metadata), **diagnostics},
        )

    blocks = list(getattr(response, "blocks", ()))
    dialogue_index = next(
        (
            index
            for index, block in enumerate(blocks)
            if getattr(getattr(block, "kind", None), "value", "") == "dialogue"
        ),
        None,
    )
    narration_index = next(
        (
            index
            for index, block in enumerate(blocks)
            if getattr(getattr(block, "kind", None), "value", "") != "dialogue"
        ),
        None,
    )
    if narration_index is None:
        return response

    repair_metadata = {
        "dialogue_quality_repair": True,
        "dialogue_quality_mode": _text(context.get("mode")),
    }
    narration_block = replace(
        blocks[narration_index],
        text=_text(context.get("narration")),
        claim_refs=(),
        claims=(),
        metadata={**dict(blocks[narration_index].metadata), **repair_metadata},
    )
    if _text(context.get("mode")) == "absent_npc":
        repaired_blocks = (narration_block,)
    elif dialogue_index is None:
        return response
    else:
        dialogue_block = replace(
            blocks[dialogue_index],
            text=_text(context.get("line")),
            speaker_id=_text(context.get("speaker_id"))
            or blocks[dialogue_index].speaker_id,
            claim_refs=(),
            claims=(),
            metadata={**dict(blocks[dialogue_index].metadata), **repair_metadata},
        )
        repaired_blocks = tuple(
            sorted(
                (narration_block, dialogue_block),
                key=lambda block: (block.sequence, block.block_id),
            )
        )
    validation = replace(
        response.validation,
        repair_history=tuple(
            [
                *response.validation.repair_history,
                f"dialogue_quality:{_text(context.get('mode'))}",
            ]
        ),
        metadata={**dict(response.validation.metadata), **repair_metadata},
    )
    generation = replace(
        response.generation,
        metadata={**dict(response.generation.metadata), **repair_metadata},
    )
    return replace(
        response,
        blocks=repaired_blocks,
        validation=validation,
        generation=generation,
        content_hash="",
        metadata={**dict(response.metadata), **repair_metadata},
    ).with_content_hash()


def _repair_multi_speaker_visible_response(
    result: dict[str, Any],
    visible: dict[str, Any],
    *,
    session: dict[str, Any],
    player_input: str,
) -> dict[str, Any]:
    profiles = _addressed_profiles(result)
    if len(profiles) < 2:
        profiles = _referenced_profiles_from_session(session, player_input)
    messages = [item for item in visible.get("messages", []) if isinstance(item, dict)]
    if len(profiles) < 2 or len(messages) != 1:
        return visible
    names = [_text(profile.get("name")) for profile in profiles]
    segments = [
        _text(
            _npc_message(
                build_profile_aware_dialogue_fallback(
                    player_input=player_input,
                    profile=profile,
                    session=session,
                    recent_interactions=_recent_interactions(session),
                )
            ).get("text")
        )
        for profile in profiles
    ]
    if any(not segment for segment in segments):
        return visible
    repaired = deepcopy(visible)
    repaired["messages"] = [
        {
            "kind": "npc_dialogue",
            "speaker_id": profile.get("id") or profile.get("npc_id"),
            "speaker": name,
            "text": segment,
        }
        for profile, name, segment in zip(profiles, names, segments)
    ]
    repaired["plain_text"] = _compose_visible_plain_text(repaired)
    return repaired

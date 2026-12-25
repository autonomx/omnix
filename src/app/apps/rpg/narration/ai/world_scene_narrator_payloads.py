"""Split helpers for RPG world scene narration."""


from app.apps.rpg.narration.ai.memory_narration_grounding import sanitize_memory_narration_payload
from app.apps.rpg.narration.ai.world_scene_survival_grounding_bridge import (
    _merge_bs1_sanitized_payload,
)

from app.apps.rpg.narration.ai.world_scene_narrator_service_grounding import (
    json as json,
    re as re,
    traceback as traceback,
    dataclass as dataclass,
    field as field,
    Any as Any,
    Callable as Callable,
    Dict as Dict,
    List as List,
    Optional as Optional,
    normalize_grounding_settings as normalize_grounding_settings,
    select_grounded_narration_candidate as select_grounded_narration_candidate,
    build_runtime_npc_response_architecture as build_runtime_npc_response_architecture,
    build_runtime_current_turn_prompt_contract as build_runtime_current_turn_prompt_contract,
    build_runtime_presentation_guardrails_block as build_runtime_presentation_guardrails_block,
    sanitize_unsupported_combat_payload as sanitize_unsupported_combat_payload,
    parse_runtime_provider_payload as parse_runtime_provider_payload,
    build_encounter_view as build_encounter_view,
    logger as logger,
    NARRATION_JSON_FORMAT_VERSION as NARRATION_JSON_FORMAT_VERSION,
    _extract_llm_text as _extract_llm_text,
    _llm_text as _llm_text,
    _safe_str as _safe_str,
    _safe_dict as _safe_dict,
    _safe_list as _safe_list,
    _force_live_llm_required as _force_live_llm_required,
    _build_ambient_conversation_line as _build_ambient_conversation_line,
    _bound_text as _bound_text,
    _clean_npc_dialogue_line as _clean_npc_dialogue_line,
    _ground_accommodation_npc_line as _ground_accommodation_npc_line,
    _service_result_from_context as _service_result_from_context,
    _format_recalled_service_memories_for_prompt as _format_recalled_service_memories_for_prompt,
    _format_recalled_npc_memories_for_prompt as _format_recalled_npc_memories_for_prompt,
    _conversation_result_from_context as _conversation_result_from_context,
    _format_conversation_beat_for_prompt as _format_conversation_beat_for_prompt,
    _apply_grounded_conversation_beat as _apply_grounded_conversation_beat,
    _line_has_prior_memory_reference as _line_has_prior_memory_reference,
    _memory_reference_is_backed as _memory_reference_is_backed,
    _strip_unbacked_memory_reference_from_npc_line as _strip_unbacked_memory_reference_from_npc_line,
    _strip_service_meta_language as _strip_service_meta_language,
    _grounded_travel_narration as _grounded_travel_narration,
    _grounded_travel_action as _grounded_travel_action,
    _final_grounded_service_action_text as _final_grounded_service_action_text,
    _service_grounded_action_result as _service_grounded_action_result,
    _service_grounded_npc_line as _service_grounded_npc_line,
    _sanitize_repeated_player_input_narration as _sanitize_repeated_player_input_narration,
    _naturalize_service_debug_language as _naturalize_service_debug_language,
    _service_grounded_narration_text as _service_grounded_narration_text,
    _service_narration_needs_grounding as _service_narration_needs_grounding,
    _service_claim_needs_grounding as _service_claim_needs_grounding,
    _service_purchase_is_applied as _service_purchase_is_applied,
    _successful_service_purchase_text_needs_grounding as _successful_service_purchase_text_needs_grounding,
    _ground_action_result_text as _ground_action_result_text,
    _build_authoritative_action_line as _build_authoritative_action_line,
    _build_action_result_line as _build_action_result_line,
    _build_rewards_block as _build_rewards_block,
    _first_nonempty as _first_nonempty,
)
from .world_scene_narrator_text import (
    _allowed_npc_speakers, _authoritative_action_text, _authoritative_reward_text, _desystemify_text,
    _enforce_npc_behavior, _extract_continuity_price_facts, _extract_present_actor_names, _extract_price_tokens,
    _normalize_narration_json, _recent_authoritative_facts, _sanitize_narration_text, _sanitize_npc_block,
    _strip_basic_markdown, _strip_meta_narration,
)


def _build_safe_prompt_context(
    scene: Dict[str, Any], narration_context: Dict[str, Any]
) -> Dict[str, Any]:
    scene = _safe_dict(scene)
    narration_context = _safe_dict(narration_context)
    resolved = _safe_dict(narration_context.get("resolved_result"))
    xp_result = _safe_dict(narration_context.get("xp_result"))
    skill_xp_result = _safe_dict(narration_context.get("skill_xp_result"))

    return {
        "player_input": _bound_text(narration_context.get("player_input"), 120),
        "action_type": _safe_str(narration_context.get("action_type")).strip(),
        "action_result": _bound_text(
            _first_nonempty(
                resolved.get("message"),
                resolved.get("summary"),
                resolved.get("result_text"),
            ),
            140,
        ),
        "target_name": _first_nonempty(
            _safe_dict(resolved.get("combat_result")).get("target_name"),
            resolved.get("target_name"),
            resolved.get("npc_name"),
            resolved.get("target_id"),
        ),
        "damage": int(
            _safe_dict(resolved.get("combat_result")).get(
                "damage", resolved.get("damage", 0)
            )
            or 0
        ),
        "player_xp": int(xp_result.get("player_xp", 0) or 0),
        "skill_xp_awards": {
            k: int(v or 0)
            for k, v in sorted(_safe_dict(skill_xp_result.get("awards")).items())
            if int(v or 0) > 0
        },
        "level_up": bool(_safe_list(narration_context.get("level_up"))),
        "scene_title": _safe_str(scene.get("title")).strip(),
        "location_name": _first_nonempty(
            scene.get("location_name"), scene.get("location_id"), scene.get("scene_id")
        ),
    }


def _extract_json_object_from_text(text: str) -> Dict[str, Any]:
    text = _safe_str(text).strip()
    if not text:
        return {}

    candidates = [text]
    normalized_quotes = text.replace("\\'", "'")
    if normalized_quotes != text:
        candidates.append(normalized_quotes)

    # Fast path: raw JSON
    for candidate in candidates:
        try:
            value = json.loads(candidate)
            return value if isinstance(value, dict) else {}
        except Exception:
            logger.debug("suppressed error in %s", "_extract_json_object_from_text", exc_info=True)

    # Fenced code block path
    if "```" in text:
        blocks = text.split("```")
        for block in blocks:
            candidate = block.strip()
            if candidate.lower().startswith("json"):
                candidate = candidate[4:].strip()
            if not candidate:
                continue
            candidate_variants = [candidate]
            normalized_candidate = candidate.replace("\\'", "'")
            if normalized_candidate != candidate:
                candidate_variants.append(normalized_candidate)
            for candidate_variant in candidate_variants:
                try:
                    value = json.loads(candidate_variant)
                    return value if isinstance(value, dict) else {}
                except Exception:
                    logger.debug("suppressed error in %s", "_extract_json_object_from_text", exc_info=True)
                    continue

    # Loose substring path: first balanced {...}
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidate = text[start : end + 1]
        candidate_variants = [candidate]
        normalized_candidate = candidate.replace("\\'", "'")
        if normalized_candidate != candidate:
            candidate_variants.append(normalized_candidate)
        for candidate_variant in candidate_variants:
            try:
                value = json.loads(candidate_variant)
                return value if isinstance(value, dict) else {}
            except Exception:
                logger.debug("suppressed error in %s", "_extract_json_object_from_text", exc_info=True)

    return {}


def _parse_llm_narration_payload(raw: Any) -> Dict[str, Any]:
    provider_payload = parse_runtime_provider_payload(raw)
    if provider_payload.get("ok"):
        return _safe_dict(provider_payload.get("payload"))

    if isinstance(raw, dict):
        return raw

    text = _safe_str(raw).strip()
    if not text:
        return {}

    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"\s*```$", "", text).strip()

    parsed_json = _extract_json_object_from_text(text)
    if parsed_json:
        return parsed_json

    return _recover_narration_from_raw_text(text)


def _strict_narration_payload(value: Dict[str, Any]) -> Dict[str, Any]:
    value = _safe_dict(value)
    npc = _safe_dict(value.get("npc"))
    return {
        "format_version": "rpg_narration_v2",
        "narration": _safe_str(value.get("narration")).strip(),
        # IMPORTANT: never inject "You act." here.
        "action": _safe_str(value.get("action")).strip(),
        "npc": {
            "speaker": _safe_str(npc.get("speaker")).strip(),
            "line": _safe_str(npc.get("line")).strip(),
        },
        "reward": "",
        "followup_hooks": _safe_list(value.get("followup_hooks")),
    }


def _sanitize_narration_payload(
    payload: Dict[str, Any],
    scene: Dict[str, Any],
    narration_context: Dict[str, Any],
    authoritative_action: str | None = None,
) -> Dict[str, Any]:
    original_payload = _safe_dict(payload)
    payload = _normalize_narration_json(payload)

    if authoritative_action is None:
        authoritative_action = _authoritative_action_text(narration_context)
    authoritative_result_action = _authoritative_action_text(narration_context)
    authoritative_reward = _authoritative_reward_text(narration_context)
    sanitized_npc = _sanitize_npc_block(payload, scene, narration_context)

    if _safe_str(sanitized_npc.get("speaker")).lower() == "player":
        sanitized_npc["speaker"] = ""

    # Presentation-only narration text remains model-authored, but sanitized against hallucinations
    llm_narration = _safe_str(payload.get("narration")).strip()
    narration_text = _sanitize_narration_text(llm_narration, scene, narration_context)

    # Action and reward are authoritative-only.
    llm_action = _safe_str(payload.get("action")).strip()
    normalized = _normalize_narration_json(
        {
            "format_version": NARRATION_JSON_FORMAT_VERSION,
            "narration": narration_text,
            "action": llm_action,
            "npc": sanitized_npc,
            "reward": _safe_str(payload.get("reward")).strip(),
            "followup_hooks": [],
        }
    )

    reward_text = _desystemify_text(_safe_str(normalized.get("reward")))
    authoritative_reward = _authoritative_reward_text(narration_context)

    if reward_text and not authoritative_reward:
        reward_text = ""

    normalized["reward"] = reward_text

    normalized = _enforce_npc_behavior(normalized, narration_context)

    # Fallback: ensure physical reaction in narration if missing
    turn_contract = _safe_dict(narration_context.get("turn_contract"))
    interpreted = _safe_dict(turn_contract.get("interpreted_action"))
    npc_behavior = _safe_dict(
        narration_context.get("npc_behavior_context")
        or turn_contract.get("npc_behavior_context")
    )
    target_id = _safe_str(interpreted.get("target_id"))
    target_name = _safe_str(
        npc_behavior.get("target_name") or interpreted.get("target_name") or target_id
    )
    if target_id and target_name:
        narration = _safe_str(
            normalized.get("narrator") or normalized.get("narration")
        ).strip()
        if target_name.lower() not in narration.lower():
            intent = _safe_str(interpreted.get("intent") or "").lower()
            if "attack" in intent:
                prefix = f"{target_name} recoils from the blow, the room going tense. "
            elif "apologize" in intent or "apology" in intent:
                prefix = f"{target_name} pauses, considering your words. "
            elif "ask" in intent:
                prefix = f"{target_name} turns toward you, attentive. "
            else:
                tone = _safe_str(npc_behavior.get("reaction_tone") or "wary")
                if tone == "hostile":
                    prefix = f"{target_name} snaps upright, anger flashing across their face. "
                elif tone == "afraid":
                    prefix = f"{target_name} recoils, instinctively putting space between you. "
                elif tone == "friendly":
                    prefix = (
                        f"{target_name} shifts, reacting to you with a hint of warmth. "
                    )
                else:
                    prefix = f"{target_name} stiffens, clearly affected by what just happened. "
            normalized["narration"] = prefix + narration

    narration_clean = _desystemify_text(_safe_str(normalized.get("narration")))
    narration_clean = _strip_meta_narration(narration_clean)

    service_result = _service_result_from_context(narration_context)
    service_action_override = ""
    if service_result.get("matched") and not _service_purchase_is_applied(
        service_result, narration_context
    ):
        service_action_override = _service_grounded_action_result(narration_context)
    grounded_narration = _service_grounded_narration_text(narration_context)
    if (
        service_result.get("matched")
        and grounded_narration
        and (
            not _service_purchase_is_applied(service_result, narration_context)
            or _successful_service_purchase_text_needs_grounding(
                narration_clean, narration_context
            )
        )
    ):
        narration_clean = grounded_narration

    if service_result.get("matched") and _service_narration_needs_grounding(
        narration_clean
    ):
        if grounded_narration and (
            not _service_purchase_is_applied(service_result, narration_context)
            or _successful_service_purchase_text_needs_grounding(
                narration_clean, narration_context
            )
        ):
            narration_clean = grounded_narration

    if not narration_clean:
        # only fallback if LLM truly failed
        narration_clean = ""

    narration_clean = _strip_service_meta_language(narration_clean, narration_context)
    normalized["narration"] = narration_clean
    normalized["narration"] = _naturalize_service_debug_language(
        normalized["narration"]
    )
    _sanitize_repeated_player_input_narration(normalized, narration_context)
    action_raw = _safe_str(normalized.get("action"))

    # Only strip CLEAR meta/system instructions
    if (
        "Narrate" in action_raw
        or "Interpret" in action_raw
        or "according to the state delta" in action_raw
    ):
        normalized["action"] = ""
    else:
        normalized["action"] = _desystemify_text(action_raw.strip())
        normalized["action"] = _ground_action_result_text(
            normalized["action"],
            narration_context,
        )
        if service_action_override:
            normalized["action"] = service_action_override
        elif authoritative_result_action:
            normalized["action"] = authoritative_result_action
    normalized["action"] = _final_grounded_service_action_text(
        _safe_str(normalized.get("action")),
        narration_context,
    )
    normalized["narration"] = _naturalize_service_debug_language(
        _safe_str(normalized.get("narration"))
    )
    normalized["action"] = _naturalize_service_debug_language(
        _safe_str(normalized.get("action"))
    )
    npc = _safe_dict(normalized.get("npc"))
    if npc:
        npc["line"] = _naturalize_service_debug_language(_safe_str(npc.get("line")))
        normalized["npc"] = npc
    npc["speaker"] = _desystemify_text(_safe_str(npc.get("speaker")))
    npc["line"] = _clean_npc_dialogue_line(
        _desystemify_text(_safe_str(npc.get("line")))
    )

    service_result = _service_result_from_context(narration_context)
    service_purchase = _safe_dict(service_result.get("purchase"))
    service_application = _safe_dict(narration_context.get("service_application"))
    service_status = _safe_str(service_result.get("status"))
    blocked_reason = _safe_str(
        service_application.get("blocked_reason")
        or service_purchase.get("blocked_reason")
    )
    service_purchase_applied = _safe_str(
        service_result.get("kind")
    ) == "service_purchase" and (
        service_status == "purchased"
        or bool(service_purchase.get("applied"))
        or bool(service_application.get("applied"))
    )
    service_purchase_offer_not_found = _safe_str(
        service_result.get("kind")
    ) == "service_purchase" and (
        service_status == "purchase_offer_not_found"
        or blocked_reason == "offer_not_found"
    )

    if not service_result.get("matched"):
        continuity_price_facts = _extract_continuity_price_facts(narration_context)
        npc_lower = _safe_str(npc.get("line")).lower()
        if continuity_price_facts and (
            "gold" in npc_lower or "silver" in npc_lower or "copper" in npc_lower
        ):
            prior_price_tokens = set()
            for fact in continuity_price_facts:
                prior_price_tokens.update(_extract_price_tokens(fact))
            current_price_tokens = _extract_price_tokens(npc["line"])
            if current_price_tokens and not current_price_tokens.issubset(
                prior_price_tokens
            ):
                resolved_dialogue = _safe_str(
                    _safe_dict(narration_context.get("resolved_result")).get("dialogue")
                ).strip()
                npc["line"] = _clean_npc_dialogue_line(resolved_dialogue)

    preserve_backed_memory_reference = _line_has_prior_memory_reference(
        npc["line"]
    ) and _memory_reference_is_backed(npc["line"], narration_context)

    if (
        service_result.get("matched")
        and not preserve_backed_memory_reference
        and (
            service_status
            in {
                "offers_available",
                "no_registered_offers",
                "blocked",
                "purchase_ready",
                "purchase_offer_not_found",
            }
            or service_purchase_offer_not_found
            or (
                service_purchase_applied
                and _successful_service_purchase_text_needs_grounding(
                    npc["line"], narration_context
                )
            )
            or (
                not service_purchase_applied
                and _service_claim_needs_grounding(npc["line"])
            )
        )
    ):
        grounded_line = _service_grounded_npc_line(narration_context)
        if grounded_line:
            npc["line"] = grounded_line
    else:
        npc["line"] = _ground_accommodation_npc_line(npc["line"], narration_context)

    npc["line"] = _strip_unbacked_memory_reference_from_npc_line(
        npc["line"],
        narration_context,
    )

    normalized["npc"] = npc

    if not _safe_str(_safe_dict(normalized.get("npc")).get("line")):
        original_npc = _safe_dict(payload.get("npc"))
        if _safe_str(original_npc.get("line")):
            npc = _safe_dict(normalized.get("npc"))
            npc["speaker"] = _safe_str(
                npc.get("speaker") or original_npc.get("speaker")
            ).strip()
            restored_line = _clean_npc_dialogue_line(original_npc.get("line"))
            service_result = _service_result_from_context(narration_context)
            if service_result.get("matched") and _service_claim_needs_grounding(
                restored_line
            ):
                restored_line = _service_grounded_npc_line(narration_context)
            else:
                restored_line = _ground_accommodation_npc_line(
                    restored_line, narration_context
                )
            restored_line = _strip_unbacked_memory_reference_from_npc_line(
                restored_line,
                narration_context,
            )
            npc["line"] = restored_line
            normalized["npc"] = npc

    travel_narration = _grounded_travel_narration(narration_context)
    travel_action = _grounded_travel_action(narration_context)
    if travel_narration:
        normalized["narration"] = travel_narration
    if travel_action:
        normalized["action"] = travel_action

    normalized = sanitize_unsupported_combat_payload(normalized, narration_context)

    _apply_grounded_conversation_beat(normalized, narration_context)
    conversation = _conversation_result_from_context(narration_context)
    if conversation.get("triggered"):
        normalized["action"] = "Ambient conversation continues nearby."
        if (
            not _safe_str(normalized.get("narration"))
            or "success" in _safe_str(normalized.get("narration")).lower()
        ):
            normalized["narration"] = (
                "Nearby voices continue in the living world around you."
            )

    normalized = sanitize_memory_narration_payload(
        normalized,
        {
            **_safe_dict(narration_context),
            "scene": _safe_dict(scene),
        },
    )

    return _merge_bs1_sanitized_payload(
        original_payload=original_payload,
        legacy_payload=normalized,
        narration_context=_safe_dict(narration_context),
    )


def _recover_narration_from_raw_text(text: str) -> Dict[str, Any]:
    text = _safe_str(text).strip()
    if not text:
        return _normalize_narration_json({})

    if text.startswith("{") or '"format_version"' in text or '"narration"' in text:
        extracted = _extract_json_object_from_text(text)
        if extracted:
            return _normalize_narration_json(extracted)
        return _normalize_narration_json({})

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    narration_parts: List[str] = []
    action_parts: List[str] = []
    npc_speaker = ""
    npc_line = ""
    reward = ""

    for line in lines:
        lower = line.lower()
        if lower.startswith("narrator:"):
            narration_parts.append(line.split(":", 1)[1].strip())
        elif lower.startswith("action:"):
            action_parts.append(line.split(":", 1)[1].strip())
        elif lower.startswith("npc:"):
            rest = line.split(":", 1)[1].strip()
            if ":" in rest:
                maybe_speaker, maybe_line = rest.split(":", 1)
                npc_speaker = maybe_speaker.strip()
                npc_line = maybe_line.strip().strip('"')
            else:
                npc_line = rest.strip().strip('"')
        elif lower.startswith("reward:"):
            reward = line.split(":", 1)[1].strip()
        else:
            narration_parts.append(line)

    return _normalize_narration_json(
        {
            "format_version": NARRATION_JSON_FORMAT_VERSION,
            "narration": " ".join(narration_parts).strip(),
            "action": " ".join(action_parts).strip(),
            "npc": {
                "speaker": npc_speaker,
                "line": npc_line,
            },
            "reward": reward,
            "followup_hooks": [],
        }
    )


def _structured_fallback_response(
    narration_context: Dict[str, Any] | None = None,
) -> str:
    narration_context = _safe_dict(narration_context)
    resolved = _safe_dict(narration_context.get("resolved_result"))
    visible_response = _safe_dict(resolved.get("visible_response"))
    npc = _safe_dict(visible_response.get("npc") or resolved.get("npc"))

    npc_speaker = _safe_str(npc.get("speaker") or npc.get("name")).strip()
    npc_line = _safe_str(npc.get("line") or npc.get("text")).strip()
    narration = _safe_str(
        visible_response.get("narration")
        or resolved.get("final_narration")
        or resolved.get("narration")
        or resolved.get("message")
        or resolved.get("summary")
        or "The moment settles, and the scene waits for your next move."
    ).strip()
    action = _authoritative_action_text(narration_context) or "The action resolves."

    parts = [
        f"NARRATOR: {_bound_text(narration, 260)}",
        f"ACTION: {_bound_text(action, 180)}",
    ]
    if npc_line:
        if npc_speaker:
            parts.append(f'NPC: {npc_speaker}: "{_bound_text(npc_line, 180)}"')
        else:
            parts.append(f'NPC: "{_bound_text(npc_line, 180)}"')
    return "\n".join(parts)


__all__ = (
    "sanitize_memory_narration_payload",
    "_merge_bs1_sanitized_payload",
    "json",
    "re",
    "traceback",
    "dataclass",
    "field",
    "Any",
    "Callable",
    "Dict",
    "List",
    "Optional",
    "normalize_grounding_settings",
    "select_grounded_narration_candidate",
    "build_runtime_npc_response_architecture",
    "build_runtime_current_turn_prompt_contract",
    "build_runtime_presentation_guardrails_block",
    "sanitize_unsupported_combat_payload",
    "parse_runtime_provider_payload",
    "build_encounter_view",
    "logger",
    "NARRATION_JSON_FORMAT_VERSION",
    "_extract_llm_text",
    "_llm_text",
    "_safe_str",
    "_safe_dict",
    "_safe_list",
    "_force_live_llm_required",
    "_build_ambient_conversation_line",
    "_bound_text",
    "_clean_npc_dialogue_line",
    "_ground_accommodation_npc_line",
    "_service_result_from_context",
    "_format_recalled_service_memories_for_prompt",
    "_format_recalled_npc_memories_for_prompt",
    "_conversation_result_from_context",
    "_format_conversation_beat_for_prompt",
    "_apply_grounded_conversation_beat",
    "_line_has_prior_memory_reference",
    "_memory_reference_is_backed",
    "_strip_unbacked_memory_reference_from_npc_line",
    "_strip_service_meta_language",
    "_strip_basic_markdown",
    "_grounded_travel_narration",
    "_grounded_travel_action",
    "_final_grounded_service_action_text",
    "_service_grounded_action_result",
    "_service_grounded_npc_line",
    "_sanitize_repeated_player_input_narration",
    "_naturalize_service_debug_language",
    "_service_grounded_narration_text",
    "_service_narration_needs_grounding",
    "_service_claim_needs_grounding",
    "_service_purchase_is_applied",
    "_successful_service_purchase_text_needs_grounding",
    "_ground_action_result_text",
    "_build_authoritative_action_line",
    "_build_action_result_line",
    "_build_rewards_block",
    "_first_nonempty",
    "_build_safe_prompt_context",
    "_extract_json_object_from_text",
    "_normalize_narration_json",
    "_parse_llm_narration_payload",
    "_strict_narration_payload",
    "_recent_authoritative_facts",
    "_extract_continuity_price_facts",
    "_extract_present_actor_names",
    "_extract_price_tokens",
    "_sanitize_narration_text",
    "_authoritative_action_text",
    "_authoritative_reward_text",
    "_allowed_npc_speakers",
    "_sanitize_npc_block",
    "_desystemify_text",
    "_strip_meta_narration",
    "_enforce_npc_behavior",
    "_sanitize_narration_payload",
    "_recover_narration_from_raw_text",
    "_structured_fallback_response",
)

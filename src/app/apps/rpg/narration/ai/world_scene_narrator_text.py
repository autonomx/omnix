"""The narrator's text put in order: what may be said, by whom, and with which prices and names."""

from app.apps.rpg.narration.ai.world_scene_narrator_service_grounding import (
    re as re, Any as Any, Dict as Dict, List as List, NARRATION_JSON_FORMAT_VERSION as NARRATION_JSON_FORMAT_VERSION,
    _safe_str as _safe_str, _safe_dict as _safe_dict, _safe_list as _safe_list, _bound_text as _bound_text,
    _clean_npc_dialogue_line as _clean_npc_dialogue_line, _build_action_result_line as _build_action_result_line,
    _build_rewards_block as _build_rewards_block, _first_nonempty as _first_nonempty,
)


def _normalize_narration_json(payload: Dict[str, Any]) -> Dict[str, Any]:
    payload = _safe_dict(payload)
    npc = _safe_dict(payload.get("npc"))

    return {
        "format_version": _safe_str(payload.get("format_version")).strip()
        or NARRATION_JSON_FORMAT_VERSION,
        "narration": _safe_str(payload.get("narration")).strip(),
        "action": _safe_str(payload.get("action")).strip(),
        "npc": {
            "speaker": _safe_str(npc.get("speaker")).strip(),
            "line": _safe_str(npc.get("line")).strip(),
        },
        "reward": _safe_str(payload.get("reward")).strip(),
        "followup_hooks": _safe_list(payload.get("followup_hooks")),
    }


def _strip_basic_markdown(text: Any) -> str:
    text = _safe_str(text)
    if not text:
        return ""
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    return " ".join(text.split()).strip()


def _recent_authoritative_facts(narration_context: Dict[str, Any]) -> List[str]:
    narration_context = _safe_dict(narration_context)
    facts = []
    for row in _safe_list(narration_context.get("recent_authoritative_facts")):
        text = _safe_str(row).strip()
        if text:
            facts.append(text)
    return facts


def _extract_continuity_price_facts(narration_context: Dict[str, Any]) -> List[str]:
    facts = _recent_authoritative_facts(narration_context)
    hits: List[str] = []
    for fact in facts:
        lower = fact.lower()
        if "room" in lower and (
            "gold" in lower or "silver" in lower or "copper" in lower
        ):
            hits.append(fact)
    return hits


def _extract_present_actor_names(
    scene: Dict[str, Any], narration_context: Dict[str, Any]
) -> List[str]:
    names: List[str] = []
    seen = set()

    def _add(value: Any) -> None:
        name = _safe_str(value).strip()
        if not name:
            return
        key = name.lower()
        if key in seen:
            return
        seen.add(key)
        names.append(name)

    for actor in _safe_list(_safe_dict(scene).get("actors")):
        if isinstance(actor, dict):
            _add(actor.get("name") or actor.get("id"))
        else:
            _add(actor)

    for actor in _safe_list(
        _safe_dict(narration_context.get("grounded")).get("present_actor_names")
    ):
        _add(actor)

    resolved = _safe_dict(narration_context.get("resolved_result"))
    _add(resolved.get("target_name"))
    _add(resolved.get("npc_name"))
    _add(resolved.get("speaker_name"))
    _add(_safe_dict(resolved.get("npc")).get("name"))
    return names


def _extract_price_tokens(text: str) -> set:
    number_pattern = (
        r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    )
    return set(
        re.findall(rf"\b{number_pattern}\s*(gold|silver|copper)\b", text.lower())
    )


def _sanitize_narration_text(
    text: Any,
    scene: Dict[str, Any],
    narration_context: Dict[str, Any],
) -> str:
    text = _safe_str(text).strip()
    if not text:
        return ""

    allowed_names = {
        name.lower(): name
        for name in _extract_present_actor_names(scene, narration_context)
    }
    continuity_price_facts = _extract_continuity_price_facts(narration_context)

    banned_generic_terms = (
        "guard",
        "guards",
        "merchant guild",
        "guild",
        "town guard",
        "soldier",
        "soldiers",
    )

    IGNORE_NAMES = {
        "the tavern",
        "the room",
        "the inn",
        "the bar",
    }

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    kept: List[str] = []

    for sentence in sentences:
        lower = sentence.lower()

        # Reject raw JSON leakage or partial structured output.
        if (
            sentence.startswith("{")
            or '"format_version"' in sentence
            or '"narration"' in sentence
        ):
            continue

        # Reject invented off-scene enforcement / faction actors unless they are present.
        if any(term in lower for term in banned_generic_terms):
            # allow passive mentions, reject active invention
            if not re.search(
                r"\b(call|calls|called|signal|signals|signaled|summon|summons|summoned|order|orders|ordered|arrive|arrives|arrived|rush|rushes|rushed|draw|draws|drew|attack|attacks|attacked|spread|spreads|spreads)\b",
                lower,
            ):
                kept.append(sentence)
                continue
            else:
                continue

        # If a recent authoritative room price exists, reject contradictory new price narration.
        if (
            continuity_price_facts
            and "room" in lower
            and ("gold" in lower or "silver" in lower or "copper" in lower)
        ):
            prior_price_tokens = set()
            for fact in continuity_price_facts:
                prior_price_tokens.update(_extract_price_tokens(fact))
            current_price_tokens = _extract_price_tokens(sentence)
            if current_price_tokens and not current_price_tokens.issubset(
                prior_price_tokens
            ):
                continue

        # Reject named actor mentions that are not present/grounded.
        candidate_names = re.findall(
            r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}\b", sentence
        )
        unknown_name = False
        for raw_name in candidate_names:
            key = raw_name.strip().lower()
            if key in IGNORE_NAMES:
                continue
            if key not in allowed_names:
                unknown_name = True
                break
        if unknown_name:
            continue

        kept.append(sentence)

    if not kept:
        # fallback to authoritative action
        turn_contract = _safe_dict(narration_context.get("turn_contract"))
        narration_brief = _safe_dict(turn_contract.get("narration_brief"))
        resolved = _safe_dict(narration_context.get("resolved_result"))
        fallback = _safe_str(
            narration_brief.get("summary")
            or resolved.get("narrative_brief")
            or resolved.get("message")
            or resolved.get("summary")
            or _authoritative_action_text(narration_context)
        )
        if fallback.strip().lower() in {
            "action: you act.",
            "you act.",
            "action: you act",
        }:
            fallback = "The action changes the scene, and the people nearby react according to what just happened."
        return _bound_text(fallback, 220)

    return _bound_text(" ".join(kept), 1400)


def _authoritative_action_text(narration_context: Dict[str, Any]) -> str:
    text = _strip_basic_markdown(_build_action_result_line(narration_context)).strip()
    text = re.sub(r"^(?:\*\*)?action(?:\*\*)?\s*:\s*", "", text, flags=re.IGNORECASE)
    return text.strip()


def _authoritative_reward_text(narration_context: Dict[str, Any]) -> str:
    return _strip_basic_markdown(_build_rewards_block(narration_context))


def _allowed_npc_speakers(
    scene: Dict[str, Any], narration_context: Dict[str, Any]
) -> List[str]:
    return _extract_present_actor_names(scene, narration_context)


def _sanitize_npc_block(
    payload: Dict[str, Any],
    scene: Dict[str, Any],
    narration_context: Dict[str, Any],
) -> Dict[str, str]:
    payload = _normalize_narration_json(payload)
    npc = _safe_dict(payload.get("npc"))
    speaker = _safe_str(npc.get("speaker")).strip()
    line = _safe_str(npc.get("line")).strip()

    if not line:
        return {"speaker": "", "line": ""}

    allowed = _allowed_npc_speakers(scene, narration_context)
    allowed_lut = {name.lower(): name for name in allowed}
    resolved = _safe_dict(_safe_dict(narration_context).get("resolved_result"))

    # Prefer authoritative target speaker if present.
    preferred = _first_nonempty(
        resolved.get("target_name"),
        resolved.get("npc_name"),
        resolved.get("speaker_name"),
        _safe_dict(resolved.get("npc")).get("name"),
    )

    if speaker:
        canonical = allowed_lut.get(speaker.lower())
        if canonical:
            speaker = canonical
        elif preferred and preferred.lower() in allowed_lut:
            speaker = allowed_lut.get(preferred.lower(), preferred)
        else:
            # Fall back to preferred authoritative speaker instead of dropping entirely
            if preferred and preferred.lower() in allowed_lut:
                speaker = allowed_lut.get(preferred.lower(), preferred)
            else:
                return {"speaker": "", "line": ""}
    elif preferred and preferred.lower() in allowed_lut:
        speaker = allowed_lut.get(preferred.lower(), preferred)

    line = _clean_npc_dialogue_line(line)
    if not line:
        return {"speaker": "", "line": ""}

    return {
        "speaker": speaker,
        "line": line,
    }


def _desystemify_text(text: str) -> str:
    text = _safe_str(text).strip()
    if not text:
        return ""

    banned_prefixes = (
        "The player ",
        "The NPC ",
        "The target ",
    )

    for prefix in banned_prefixes:
        if text.startswith(prefix):
            text = text.replace("The player ", "You ", 1)
            text = text.replace("The NPC ", "", 1)
            text = text.replace("The target ", "", 1)

    # normalize various internal id patterns
    text = text.replace("np:", "")
    text = text.replace("npc_", "")

    # grammar cleanup
    text = text.replace("You takes", "You take")
    text = text.replace("You attempts", "You attempt")
    text = text.replace("You tries", "You try")
    text = text.replace("You goes", "You go")
    text = text.replace("You is ", "You are ")
    text = text.replace("You was ", "You were ")

    text = text.replace(" asks player", " asks")

    return text


def _strip_meta_narration(text: str) -> str:
    text = _safe_str(text)

    forbidden_phrases = (
        "The player ",
        "The NPC ",
        "The target ",
        "Narrate ",
        "Interpret the action",
        "should react",
        "according to the state delta",
    )

    for phrase in forbidden_phrases:
        if phrase in text:
            return ""

    return text


def _enforce_npc_behavior(
    payload: Dict[str, Any], narration_context: Dict[str, Any]
) -> Dict[str, Any]:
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

    if not (target_id and target_name):
        return payload

    npc = _safe_dict(payload.get("npc"))

    npc["speaker"] = target_name

    if not _safe_str(npc.get("line")):
        tone = _safe_str(npc_behavior.get("reaction_tone") or "wary")
        action_kind = (
            _safe_str(interpreted.get("intent") or interpreted.get("action_type"))
            .strip()
            .lower()
        )

        if tone == "hostile":
            npc["line"] = (
                "You have made your point. Now get out before this gets worse."
            )
        elif tone == "afraid":
            npc["line"] = "Stay back. I do not want any more trouble."
        elif tone == "friendly":
            npc["line"] = "All right, I am listening. What do you need?"
        elif action_kind in {
            "ask",
            "dialogue",
            "social",
            "social_activity",
            "conversation",
        }:
            npc["line"] = ""
        else:
            npc["line"] = "I hear you. Give me a moment to answer that plainly."

    # anti-repeat logic
    recent_lines = []
    for thread in _safe_list(narration_context.get("conversation_threads")):
        for recent in _safe_list(_safe_dict(thread).get("recent_lines")):
            recent_lines.append(
                _safe_str(_safe_dict(recent).get("text")).strip().lower()
            )

    if any(
        _safe_str(npc.get("line")).strip().lower()[:40] in line for line in recent_lines
    ):
        tone = _safe_str(npc_behavior.get("reaction_tone") or "wary")

        if tone == "hostile":
            npc["line"] = "I remember what you did. Choose your next words carefully."
        elif tone == "afraid":
            npc["line"] = "I am not forgetting that. Keep your distance."
        elif tone == "friendly":
            npc["line"] = "Go on, then. I am listening."
        else:
            npc["line"] = "Let us not pretend nothing happened."

    if npc.get("speaker") == "Player":
        npc["speaker"] = target_name

    payload["npc"] = npc
    return payload

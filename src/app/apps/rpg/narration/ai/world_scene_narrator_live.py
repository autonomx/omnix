"""A scene's narration asked of the live model, and the simulated one when there is none."""

from app.apps.rpg.narration.ai.world_scene_narrator_prompts import (
    traceback as traceback, Any as Any, Callable as Callable, Dict as Dict, Optional as Optional, logger as logger,
    _extract_llm_text as _extract_llm_text, _llm_text as _llm_text, _safe_str as _safe_str,
    _structured_fallback_response as _structured_fallback_response, build_scene_prompt as build_scene_prompt,
    parse_scene_response as parse_scene_response, _is_valid_scene_response as _is_valid_scene_response,
)


# ---------------------------------------------------------------------------
# Convenience functions (service layer)
# ---------------------------------------------------------------------------


def _generate_live_narrative(
    scene: Dict[str, Any],
    narration_context: Dict[str, Any],
    llm_gateway: Any,
    tone: str = "dramatic",
    retry_on_invalid: bool = True,
    debug_logging: bool = False,
    on_chunk: Optional[Callable[[str], None]] = None,
    require_live_llm: bool = False,
) -> str:
    """Generate narrative using LLM."""
    # Inject player_input from narration_context into scene
    scene = dict(scene or {})
    if "player_input" not in scene and narration_context:
        pi = narration_context.get("player_input", "")
        if pi:
            scene["player_input"] = str(pi)

    prompt = build_scene_prompt(scene, narration_context, tone=tone)
    if debug_logging:
        logger.warning("[RPG LLM PROMPT]\n%s", prompt)
    else:
        logger.debug("[RPG LLM PROMPT] prompt length: %d", len(prompt))
    max_attempts = 2 if retry_on_invalid else 1
    llm_narrative = ""

    logger.info(
        "[RPG NARRATOR] live_narrative_start prompt_len=%d retry_on_invalid=%s max_attempts=%d",
        len(prompt),
        retry_on_invalid,
        max_attempts,
    )

    import time

    for attempt in range(max_attempts):
        attempt_t0 = time.monotonic()
        logger.info(
            "[RPG NARRATOR] attempt_start attempt=%d/%d", attempt + 1, max_attempts
        )
        try:
            response = _llm_text(
                llm_gateway,
                prompt,
                context={},
                on_chunk=on_chunk if attempt == 0 else None,
            )
            logger.debug('[LLM RAW] %s', repr(response)[:500])
            llm_narrative = _extract_llm_text(response)
            logger.debug('[LLM TEXT] %s', repr(llm_narrative)[:500])
            logger.info(
                "[RPG NARRATOR] attempt_end attempt=%d/%d dt=%.3fs response_len=%d",
                attempt + 1,
                max_attempts,
                time.monotonic() - attempt_t0,
                len(str(llm_narrative or "")),
            )
            if debug_logging:
                logger.warning(
                    "[RPG LLM RAW OUTPUT attempt %d]\n%s", attempt + 1, llm_narrative
                )
            else:
                logger.debug(
                    "[RPG LLM RAW OUTPUT attempt %d] length: %d",
                    attempt + 1,
                    len(str(llm_narrative or "")),
                )

            # Check if response contains invalid content (like ambient updates)
            response_lower = _safe_str(llm_narrative).lower()
            if any(
                phrase in response_lower
                for phrase in [
                    "faction loyalty baseline",
                    "maintain awareness",
                    "playertick",
                    "📜 📜",
                ]
            ):
                logger.error(
                    "LLM response contains invalid ambient-like content, rejecting: %s",
                    llm_narrative[:200],
                )
                continue

            parsed = parse_scene_response(llm_narrative)
            if debug_logging:
                logger.warning("[RPG PARSED RESPONSE]\n%s", parsed)
            else:
                logger.debug(
                    "[RPG PARSED RESPONSE] keys: %s",
                    list(parsed.keys()) if isinstance(parsed, dict) else type(parsed),
                )

            if _is_valid_scene_response(parsed):
                logger.debug("LLM response validation successful")
                return llm_narrative
            else:
                logger.warning(
                    "[RPG NARRATOR] attempt_rejected attempt=%d/%d reason=invalid_scene_format",
                    attempt + 1,
                    max_attempts,
                )
                logger.error("LLM response failed validation, parsed: %s", parsed)
        except Exception as exc:
            logger.debug('[RPG][narrator] provider call failed %s', {
                    "error": repr(exc),
                    "traceback": traceback.format_exc()[-4000:],
                })
            if require_live_llm:
                raise
            logger.exception("Exception during LLM narration")

    # fallback if LLM fails format - return raw text for recovery
    logger.error(
        "Structured RPG narration LLM output failed validation after %d attempt(s), returning raw text",
        max_attempts,
    )
    if require_live_llm:
        raise RuntimeError(
            "live_llm_required_but_llm_failed: empty_response_from_provider"
        )
    return (
        llm_narrative
        if "llm_narrative" in locals() and llm_narrative
        else _structured_fallback_response(narration_context)
    )


def _simulate_narrative(
    scene: Dict[str, Any], narration_context: Dict[str, Any], tone: str = "dramatic"
) -> str:
    """Generate simulated narrative text without LLM.

    Incorporates player input and scene actors for varied responses.
    """
    title = scene.get("title", "The Scene")
    summary = scene.get("summary", "Events unfold around you.")
    stakes = scene.get("stakes", "much is at stake")
    player_input = narration_context.get("player_input", scene.get("player_input", ""))
    actors_data = scene.get("actors", [])

    # Extract NPC names from actor dicts
    npc_names = []
    if isinstance(actors_data, list):
        for a in actors_data[:5]:
            if isinstance(a, dict):
                name = a.get("name", a.get("id", ""))
                if name:
                    npc_names.append(str(name))
            else:
                npc_names.append(str(a))
    elif isinstance(actors_data, dict):
        npc_names = list(actors_data.keys())[:5]

    npc_text = (
        f"{', '.join(npc_names)} {'are' if len(npc_names) != 1 else 'is'} {'present' if npc_names else 'absent'}"
        if npc_names
        else "You are alone for now"
    )

    # Acknowledge player's action
    action_text = ""
    if player_input:
        action_lower = player_input.lower().strip()
        if any(
            w in action_lower for w in ("look", "observe", "see", "examine", "search")
        ):
            action_text = "You carefully observe your surroundings. "
        elif any(
            w in action_lower
            for w in ("talk", "speak", "ask", "question", "whisper", "say")
        ):
            npc = npc_names[0] if npc_names else "those nearby"
            action_text = f"You try to speak with {npc}. "
        elif any(
            w in action_lower for w in ("attack", "hit", "strike", "kill", "fight")
        ):
            npc = npc_names[0] if npc_names else "your target"
            action_text = f"You lash out toward {npc}. "
        elif any(
            w in action_lower for w in ("move", "go", "walk", "run", "leave", "head")
        ):
            loc = scene.get("location", "another area")
            action_text = f"You start to move toward {loc}. "
        elif any(w in action_lower for w in ("take", "grab", "pick up", "use")):
            action_text = "You reach for something. "
        else:
            action_text = f'Your words echo: "{player_input[:80]}". '
    else:
        action_text = "You hesitate, weighing your options. "

    title_scene = f"{title}\n\n" if title != "The Scene" else ""

    return (
        f"{title_scene}{action_text}"
        f"{summary}\n\n"
        f"{npc_text}, the weight of the moment pressing down. "
        f"The stakes are clear: {stakes}. "
        f"The air is thick with {tone} tension as the scene unfolds."
    )

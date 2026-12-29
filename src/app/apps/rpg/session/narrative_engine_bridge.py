"""One-way migration bridges from authoritative turns into the Narrative Engine."""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Mapping, Sequence

from app.apps.rpg.foundation.state.people import world_people
from app.apps.rpg.narration.lore_links import (
    family_scene, member_reaction, member_romances, quiet_members, quote_speakers,
)
from app.apps.rpg.narration.narration_style import styled_profile
from app.apps.rpg.narration.narrative_engine import (
    AuthorityClass,
    BeatKind,
    BeatPurpose,
    CanonicalNarrativeResponse,
    DeliveryMetadata,
    DeliveryMode,
    EvidenceBroker,
    EvidenceRecord,
    GenerationMetadata,
    InMemoryEvidenceSource,
    NarrativeBlock,
    NarrativeEngineService,
    NarrativeSignificance,
    PresentationProfile,
    SceneChange,
    TurnPresentationRequest,
    ValidationReport,
    legacy_response_projection,
)
from app.apps.rpg.narration.narrative_engine.projections import with_speaker_names
from app.apps.rpg.narration.narrative_engine.serialization import canonical_response_from_dict
from app.apps.rpg.narration.narrative_engine.shadow import outcome_to_tell
from app.apps.rpg.genesis.forge.turn_grounding import (
    TurnGroundingPacket,
    build_turn_grounding_packet,
    narrative_grounding_footer,
)
from app.apps.rpg.narration.presentation.dialogue_quality import build_canonical_dialogue_quality_context
from app.apps.rpg.rules.arc.view import narrator_lines
from app.apps.rpg.rules.dialogue.asks import person_name
from app.apps.rpg.rules.interactions.gear_cards import worn_facts
from app.apps.rpg.rules.intrigue.hiding import concealed
from app.apps.rpg.rules.intrigue.telling import before_the_court, for_the_narrator
from app.apps.rpg.rules.mechanics import MECHANICS
from app.apps.rpg.rules.noticing import here_now, in_the_dark
from app.apps.rpg.rules.quest.telling import for_narrator, read_before_shown
from app.apps.rpg.rules.word.reputation import heard_here
from app.apps.rpg.session.narration_facts import (
    _fact_claims, _games, _health, _life_facts, _market_words, _minor_names, _nature, _places, _purse_left, _world_money,
)
from app.apps.rpg.session.first_telling import FirstTelling, note_first_telling
from app.apps.rpg.session.scene_telling import (
    creatures_told, fighting_with, moment, names_of, people_fought, people_told, scene_so_far, told_why, witnesses_of,
)
from app.apps.rpg.session.service import SESSION_CAMPAIGN_SESSIONS
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.safe_values import clean_text
from app.apps.rpg.foundation.safe_values import mapping_copy as _mapping

_SCENE_MODES = {"observation", "investigation", "travel"}
_DIALOGUE_MODES = {"dialogue", "conversation", "social"}
_MODE_ALIASES = {
    "look": "observation",
    "inspect": "observation",
    "move": "travel",
    "service": "transaction",
    "shop": "transaction",
    "trade": "transaction",
    "commerce": "transaction",
    "buy": "transaction",
    "sell": "transaction",
    "fight": "combat",
    "attack": "combat",
    "attack_melee": "combat",
    "attack_ranged": "combat",
    "combat_action": "combat",
    "quest_complete": "major_beat",
    "quest_reward": "major_beat",
    "relationship_change": "action",
    "party": "action",
}
_TRIGGER_KIND = {
    "new_game": "new_game",
    "location_change": "location_changed",
    "location_changed": "location_changed",
    "region_change": "region_changed",
    "region_changed": "region_changed",
    "time_change": "time_changed",
    "time_changed": "time_changed",
    "weather_change": "weather_changed",
    "weather_changed": "weather_changed",
    "major_event": "major_event",
    "activity_change": "nearby_activity_changed",
    "perceptual_change": "perceptual_change",
    "changed_return_visit": "changed_return_visit",
}


_PLACEHOLDER_SPEAKER_ID = "npc:npc"


def _npc_identity(result: Mapping[str, Any]) -> tuple[str, str]:
    npc = _mapping(result.get("npc"))
    visible = _mapping(result.get("visible_response"))
    visible_npc = _mapping(visible.get("npc"))
    resolved = _mapping(result.get("resolved_result") or result.get("result"))
    # The turn's target speaks only when it is a person: a journey's place, an item or an offer is no speaker. A
    # world's own people are persons whatever their ids look like (Vesper-9's are "ent:actors:...").
    from app.apps.rpg.foundation.state.kinship import wordless

    simulation = _sections.simulation_state_of(_mapping(result.get("session")))
    people = world_people(simulation)
    target = clean_text(resolved.get("target_id"))
    target_kind = clean_text(resolved.get("target_kind")).casefold()
    typed_as = target.split(":", 1)[0].casefold() if ":" in target else ""
    if target not in people and ((typed_as and typed_as != "npc") or target_kind not in {"", "npc", "person"}):
        target = ""
    if target in people and wordless(_mapping(simulation), target):
        return "", ""  # a babe in arms has no line to say, its own naming included
    raw_id = clean_text(
        npc.get("speaker_id")
        or visible_npc.get("speaker_id")
        or target
    )
    name = clean_text(
        npc.get("speaker")
        or visible_npc.get("speaker")
        or (resolved.get("target_name") if target else "")
        or "NPC"
    )
    if raw_id and raw_id not in people and not raw_id.startswith("npc:"):
        raw_id = f"npc:{raw_id.casefold().replace(' ', '_')}"
    if not raw_id:
        raw_id = f"npc:{name.casefold().replace(' ', '_')}"
    if raw_id == _PLACEHOLDER_SPEAKER_ID:
        # A placeholder ("NPC") names no one: a turn without a real speaker is not a conversation.
        return "", ""
    return raw_id, name


def _response_mode(result: Mapping[str, Any]) -> str:
    resolved = _mapping(result.get("resolved_result") or result.get("result"))
    mode = clean_text(
        resolved.get("response_mode")
        or resolved.get("semantic_family")
        or resolved.get("action_type")
        or result.get("response_mode")
        or result.get("action_type")
        or "action"
    ).casefold()
    mode = _MODE_ALIASES.get(mode, mode)
    # A game, a proposal, a wedding: told as what happens, the person's words quoted in it (scene-prose.md, 2).
    return "action" if mode in _DIALOGUE_MODES and _social_act(result) else mode


def _social_act(result: Mapping[str, Any]) -> bool:
    """Whether the turn is an act with a person other than talk (``rules/mechanics.py``: ``game``, ``romance``, ``kin``,
    ``word``, ...): the rules settled it and nobody's answer is written, so the writer tells it. Told as an answer to a
    line, the person's whole telling, gestures and all, was read out as their words."""
    resolved = _mapping(result.get("resolved_result") or result.get("result"))
    if resolved.get("response_mode") or result.get("response_mode") or _compact_provider_visible_response(result):
        return False
    return clean_text(resolved.get("semantic_family")).casefold() == "social" and clean_text(
        resolved.get("action_type")).casefold() not in {"", MECHANICS["talk"].action, *_DIALOGUE_MODES}


def _profiles(
    result: Mapping[str, Any],
    default: PresentationProfile,
) -> tuple[PresentationProfile, PresentationProfile]:
    """The profile the turn is told in, and the one it has at no style of the player's (the mode's own default, or the
    campaign's named one), which another take of it is styled from."""
    session = _mapping(result.get("session"))
    runtime = _mapping(_sections.runtime_state_of(session) or _sections.runtime_state_of(result))
    settings = _mapping(runtime.get("runtime_settings") or runtime.get("settings"))
    value = clean_text(
        result.get("presentation_profile")
        or runtime.get("presentation_profile")
        or settings.get("presentation_profile")
    ).casefold()

    try:
        named = PresentationProfile(value) if value else None
    except ValueError:
        named = None
    # The player's Narration setting styles the mode's default; a campaign's named profile stands as it is.
    return (named, named) if named is not None else (styled_profile(default), default)


def _scene_changes(
    result: Mapping[str, Any],
    mode: str,
    evidence: Sequence[EvidenceRecord],
) -> tuple[SceneChange, ...]:
    report = _mapping(
        result.get("environmental_narration_report")
        or result.get("environmental_scene_intro")
        or result.get("scene_change_report")
    )
    raw_triggers = report.get("triggers") or report.get("changes") or ()
    if isinstance(raw_triggers, str):
        raw_triggers = [raw_triggers]
    changes: list[SceneChange] = []
    scene_ref = (
        "runtime:scene:current"
        if any(row.evidence_id == "runtime:scene:current" for row in evidence)
        else ""
    )
    if isinstance(raw_triggers, list | tuple):
        for row in raw_triggers:
            raw_kind = clean_text(
                row.get("kind") if isinstance(row, Mapping) else row
            ).casefold()
            kind = _TRIGGER_KIND.get(raw_kind)
            if kind:
                changes.append(
                    SceneChange(
                        kind=kind,
                        importance=(
                            "major"
                            if kind in {
                                "new_game",
                                "location_changed",
                                "region_changed",
                                "major_event",
                            }
                            else "notable"
                        ),
                        evidence_refs=(scene_ref,) if scene_ref else (),
                    )
                )
    if result.get("new_game") is True and not any(
        change.kind == "new_game" for change in changes
    ):
        changes.append(
            SceneChange(
                "new_game",
                "major",
                (scene_ref,) if scene_ref else (),
            )
        )
    location_changed = bool(
        result.get("location_changed")
        or _mapping(result.get("resolved_result")).get("location_changed")
    )
    if (mode == "travel" or location_changed) and not any(
        change.kind == "location_changed" for change in changes
    ):
        changes.append(
            SceneChange(
                "location_changed",
                "major",
                (scene_ref,) if scene_ref else (),
            )
        )
    unique: dict[str, SceneChange] = {}
    for change in changes:
        unique.setdefault(change.kind, change)
    return tuple(unique.values())


def _speakers_named(result: Mapping[str, Any], generated: Any) -> Any:
    """What was written, whoever speaks in it called by their name in this campaign."""
    if not any(block.speaker_id or ":" in block.text for block in generated.response.blocks):
        return generated
    people = world_people(_sections.simulation_state_of(_mapping(result.get("session"))))
    names = {npc_id: clean_text(person.get("name")) for npc_id, person in people.items()}
    return replace(generated, response=with_speaker_names(generated.response, names))


def _publish(
    result: dict[str, Any],
    generated: Any,
    source: str,
    grounding: TurnGroundingPacket,
) -> dict[str, Any]:
    generated = _speakers_named(result, generated)
    projection = legacy_response_projection(generated.response)
    provider_authored = generated.response.generation.source == "structured_provider"
    footer = narrative_grounding_footer(
        grounding.metadata,
        block_count=len(generated.response.blocks),
    )
    result.update(projection)
    result["canonical_visible_response"] = dict(projection["visible_response"])
    result["first_call_visible_response"] = {
        "canonical_visible_response": dict(projection["visible_response"]),
        "visible_response": dict(projection["visible_response"]),
    }
    result["canonical_narrative_response"] = generated.response.as_dict()
    result["canonical_narrative_source"] = "unified_narrative_engine_v1"
    result["source"] = source
    result["legacy_visible_prose_consumed"] = False
    if provider_authored:
        result["llm_called"] = True
        result["llm_purpose"] = "canonical_dialogue_generation"
    result["narrative_grounding"] = {
        **dict(grounding.metadata),
        "footer": footer,
        "research": (
            grounding.research.as_dict()
            if grounding.research is not None
            else None
        ),
    }
    result["narrative_grounding_footer"] = footer
    nested = _mapping(result.get("result"))
    if nested:
        nested.update(projection)
        nested["canonical_visible_response"] = dict(projection["visible_response"])
        nested["first_call_visible_response"] = {
            "canonical_visible_response": dict(projection["visible_response"]),
            "visible_response": dict(projection["visible_response"]),
        }
        nested["canonical_narrative_response"] = generated.response.as_dict()
        nested["canonical_narrative_source"] = "unified_narrative_engine_v1"
        nested["legacy_visible_prose_consumed"] = False
        if provider_authored:
            nested["llm_called"] = True
            nested["llm_purpose"] = "canonical_dialogue_generation"
        nested["narrative_grounding"] = result["narrative_grounding"]
        nested["narrative_grounding_footer"] = footer
        result["result"] = nested
    return result


def _dialogue_quality_context(
    result: Mapping[str, Any],
    *,
    player_input: str,
) -> dict[str, Any]:
    return build_canonical_dialogue_quality_context(
        dict(result),
        player_input=player_input,
    )


def _request(
    result: Mapping[str, Any],
    *,
    session_id: str,
    player_input: str,
    mode: str,
    evidence: Sequence[EvidenceRecord],
    grounding_metadata: Mapping[str, Any],
    changes: tuple[SceneChange, ...] = (),
    profile: PresentationProfile = PresentationProfile.IMMERSIVE,
    significance: NarrativeSignificance = NarrativeSignificance.ROUTINE,
    target_actor_id: str | None = None,
    dialogue_quality_context: Mapping[str, Any] | None = None,
) -> TurnPresentationRequest:
    speaker_id, _ = _npc_identity(result)
    has_speaker = bool(target_actor_id or speaker_id)
    interaction_token = clean_text(result.get("interaction_id"))
    turn_token = (
        interaction_token
        or result.get("turn_id")
        or result.get("interaction_seq")
        or result.get("sequence")
        or result.get("tick")
        or 0
    )
    quality_context = (
        dict(dialogue_quality_context)
        if dialogue_quality_context is not None
        else _dialogue_quality_context(result, player_input=player_input)
    )
    dialogue_speaker_ids = tuple(
        dict.fromkeys(
            clean_text(value)
            for value in quality_context.get("speaker_ids") or ()
            if clean_text(value)
        )
    )
    actor_ids = dialogue_speaker_ids or ((speaker_id,) if has_speaker else ())
    return TurnPresentationRequest(
        request_id=f"{mode}:{session_id}:{turn_token}",
        turn_id=(
            interaction_token
            or clean_text(result.get("turn_id"))
            or f"turn:{result.get('interaction_seq') or result.get('sequence') or result.get('tick') or 0}"
        ),
        campaign_id=session_id,
        player_input=player_input,
        authoritative_outcome=outcome_to_tell(result.get("resolved_result") or result.get("result") or {}),
        scene_snapshot=_mapping(result.get("scene")),
        actor_ids=actor_ids,
        target_actor_id=target_actor_id,
        scene_changes=changes,
        significance=significance,
        presentation_profile=profile,
        delivery_mode=DeliveryMode.BLOCKING,
        metadata={
            "response_mode": mode,
            "response_id": f"narrative:{session_id}:{turn_token}:1",
            "evidence_limit": max(12, min(len(evidence), 50)),
            "dialogue_quality_context": quality_context,
            "llm_prose_required": quality_context.get("llm_prose_required") is True,
            "dialogue_speaker_ids": list(dialogue_speaker_ids),
            # Who the player plays (their name, pronouns and own backstory, Q-61), for the writer's voice only.
            "hero": _sections.hero_of(_mapping(result.get("session"))),
            # A world with money of its own (world-economy.md, 3): the writer is told it, and the claim check reads it.
            **_world_money(_mapping(result.get("session"))),
            **_purse_left(result),
            # The market's shortages and plenty, for the claim check (world-economy.md, 17).
            **_market_words(_mapping(result.get("session"))),
            **_minor_names(_mapping(result.get("session"))),
            **_life_facts(_mapping(result.get("session"))),
            **_health(_mapping(result.get("session"))),
            **_nature(_mapping(result.get("session"))),
            **_fact_claims(_mapping(result.get("session"))),
            **_places(_mapping(result.get("session"))),
            **_games(_mapping(result.get("session"))),
            **_known_stories(result),
            **_looked_into(result), **_reads(result),
            **_reputation_here(result),
            **_gear_facts(result),
            **_scene_telling(result, interaction_token, (
                target_actor_id or "" if mode == "dialogue" else speaker_id if _social_act(result) else "")),
            **_creatures_here(result, mode, evidence),
            **_entity_names(result, evidence),
            **dict(grounding_metadata),
        },
    )


def _known_stories(result: Mapping[str, Any]) -> dict[str, Any]:
    """The story threads the hero knows of, for the writer (main-story.md, "What the narrator is told"): each one's
    revealed parts and the force's word once known, as the player's own card shows them; none, no key."""
    lines = narrator_lines(_mapping(_sections.simulation_state_of(_mapping(result.get("session")))))
    return {"known_stories": lines} if lines else {}


def _looked_into(result: Mapping[str, Any]) -> dict[str, Any]:
    """What is odd here as far as the hero can see it, and what is in plain sight (deep-quests.md, section 6), for
    the writer, and whether the scene is read once more before it is shown (Q-848); none, no key."""
    simulation = _mapping(_sections.simulation_state_of(_mapping(result.get("session"))))
    told = for_narrator(simulation)
    changed = [str(_mapping(row).get("type") or "") for row in _mapping(result.get("turn_pipeline")).get("changes") or ()]
    return {**({"looked_into": told} if told else {}),
            **({"read_for_odd": True} if read_before_shown(simulation, changed) else {})}


def _reads(result: Mapping[str, Any]) -> dict[str, Any]:
    """What the hero reads this turn, word for word (finds-and-old-stories.md, 8), for the writer: the screen shows it
    in its own frame beside the telling; none, no key."""
    done = _mapping(_mapping(result.get("turn_pipeline")).get("action_result"))
    text = str(done.get("text") or "") if done.get("kind") == "read" else ""
    return {"hero_reads": {key: str(done.get(key) or "") for key in ("name", "form", "text")}} if text else {}


def _reputation_here(result: Mapping[str, Any]) -> dict[str, Any]:
    """What the place the hero is in has heard of them, for the writer (news-and-reputation.md, section 7, Q-416):
    the fame level, what they are known for, and up to two words in the place's telling, hearsay; none, no key."""
    told = heard_here(_mapping(_sections.simulation_state_of(_mapping(result.get("session")))))
    return {"hero_reputation_here": told} if told else {}


def _gear_facts(result: Mapping[str, Any]) -> dict[str, Any]:
    """The facts of what the hero wears, for the check of the prose's claims about their gear (gear-and-items.md
    section 9, Q-14); the writer is not sent them. None, no key."""
    facts = worn_facts(_mapping(_sections.simulation_state_of(_mapping(result.get("session")))))
    return {"gear_facts": facts} if facts else {}


def _scene_telling(result: Mapping[str, Any], interaction_id: str, answering: str) -> dict[str, Any]:
    """The scene so far and the moment, for the writer's continuity and ambient detail (scene-prose.md, 1). A person's
    answer to talk is the dialogue call's and never comes here; one the writer gives (a proposal's, a wedding's) was told
    nothing, not even who they are to the hero. ``answering`` is who gives it: never one of the quiet."""
    from app.apps.rpg.rules.crime.notice import present
    from app.apps.rpg.session.scene_telling import told_before, worn_details

    session = _mapping(result.get("session"))
    simulation = _mapping(_sections.simulation_state_of(session))
    scene_now = here_now(simulation)
    dark = in_the_dark(simulation, witnesses_of(session, interaction_id))
    # The member whose reaction the turn committed speaks it; the others are described, never quoted (party.md, 8),
    # like whoever is asleep and whoever noticed nothing of what the hero did (conduct-and-character.md, step 1b).
    unseen = concealed(simulation) is not None  # nobody but the companions knows the hero is there: none has words
    around = present(simulation).awake if unseen else ()
    lines = _mapping(result.get("resolved_result")).get("outcome_lines") or ()
    quiet = sorted({*quiet_members(simulation, lines), *scene_now["asleep"], *dark["unaware"], *around} - {answering})
    told: dict[str, Any] = {"moment": moment(simulation, _mapping(session.get("setup_payload"))),
                            "quote_speakers": [who for who in quote_speakers(simulation, lines) if who not in quiet]}
    for key, who in (("unaware", dark["unaware"]), ("unaware_of_lie", dark["fooled"])):
        if who:
            told[key] = [{"npc_id": npc_id, "name": person_name(simulation, npc_id)} for npc_id in who]
    if quiet:
        told["quiet_members"] = quiet
    if unseen:
        told["hero_hidden"] = True  # stealth-and-intrigue.md, 18
    hearing = before_the_court(simulation)
    if hearing:
        told["hero_hearing"] = hearing  # stealth-and-intrigue.md, 18
    guise = for_the_narrator(simulation)
    if guise:
        told["hero_guise"] = guise  # stealth-and-intrigue.md, 18: both names, and who takes the hero for whom
    reaction = member_reaction(simulation)
    if reaction and reaction["speaker_id"] not in quiet:
        told["member_reaction"] = reaction
    scene = family_scene(simulation)  # family.md, 8: the home's evening or a wedding, committed state only
    if scene:  # who sleeps, or noticed nothing, is in it but has no words
        told["family_scene"] = {**scene, "speaker_ids": [who for who in scene["speaker_ids"] if who not in quiet]}
    romances = member_romances(simulation)  # party.md, 10: where each stands, never more
    if romances:
        told["member_romances"] = romances
    so_far = scene_so_far(session, interaction_id, scene_now["awake"])
    if so_far:
        told["scene_so_far"] = so_far
    if before := told_before(session, interaction_id, scene_now["awake"]):
        told["told_before"] = before
    if worn := worn_details(session, interaction_id, scene_now["awake"]):
        told["worn_out"] = worn
    if result.get("told_cause") is True or told_why(session, interaction_id):
        told["hero_knows_why"] = True  # delayed-consequences.md, 8: the cause is the hero's alone
    return told


def _entity_names(result: Mapping[str, Any], evidence: Sequence[EvidenceRecord]) -> dict[str, Any]:
    """The names of those the evidence is about whose ids carry none (``scene_telling.names_of``); none, no key."""
    simulation = _mapping(_sections.simulation_state_of(_mapping(result.get("session"))))
    names = names_of(simulation, dict.fromkeys(ref for row in evidence for ref in row.entity_refs))
    return {"entity_names": names} if names else {}


def _creatures_here(result: Mapping[str, Any], mode: str, evidence: Sequence[EvidenceRecord]) -> dict[str, Any]:
    """What the creatures the turn's outcome names are, for the writer (``scene_telling.creatures_told``), and what
    each person here is called; none, no key."""
    session = _mapping(result.get("session"))
    happened = " ".join(  # what happened, not the lore brought along with it
        row.content for row in evidence if row.authority is AuthorityClass.CONFIRMED_TURN)
    simulation = _mapping(_sections.simulation_state_of(session))
    now = here_now(simulation)
    found = {"creatures_here": creatures_told(simulation, happened), "people_fought": people_fought(simulation, happened),
             "people_here": people_told(simulation, happened, [*now["awake"], *now["asleep"]])}
    return {**{key: rows for key, rows in found.items() if rows}, **(fighting_with(session, happened) if mode == "combat" else {})}


def _generate(
    grounding: TurnGroundingPacket,
    request: TurnPresentationRequest,
    default_profile: PresentationProfile,
) -> Any:
    generated = NarrativeEngineService(
        evidence_broker=EvidenceBroker(
            [
                InMemoryEvidenceSource(
                    grounding.evidence,
                    source_id="turn_grounding",
                )
            ]
        ),
    ).generate(request)
    if not generated.response.metadata.get("idempotent_replay"):  # a replay was given no evidence
        note_first_telling(FirstTelling(request, default_profile, generated.grants.all_records()))
    return generated


def canonicalize_direct_dialogue_result(
    result: dict[str, Any],
    *,
    session_id: str,
    player_input: str,
) -> dict[str, Any]:
    """Generate all direct-dialogue prose through the canonical writer."""

    if not isinstance(result, dict) or result.get("ok") is not True:
        return result
    if isinstance(result.get("canonical_narrative_response"), dict):
        return result
    compact_provider = _compact_provider_visible_response(result)
    if compact_provider:
        return _adopt_compact_provider_dialogue(
            result,
            session_id=session_id,
            visible=compact_provider,
        )
    speaker_id, _ = _npc_identity(result)
    quality_context = _dialogue_quality_context(
        result,
        player_input=player_input,
    )
    quality_speaker_ids = tuple(
        clean_text(value)
        for value in quality_context.get("speaker_ids") or ()
        if clean_text(value)
    )
    if quality_speaker_ids:
        speaker_id = quality_speaker_ids[0]
    grounding_result = dict(result)
    grounding_result["dialogue_speaker_ids"] = list(quality_speaker_ids)
    grounding = build_turn_grounding_packet(
        grounding_result,
        campaign_id=session_id,
        player_input=player_input,
        speaker_id=speaker_id,
        actor_ids=(speaker_id,),
        runtime_only=quality_context.get("fast_path") is True,
        sessions=SESSION_CAMPAIGN_SESSIONS,
    )
    profile, default_profile = _profiles(result, PresentationProfile.FAST)
    request = _request(
        result,
        session_id=session_id,
        player_input=player_input,
        mode="dialogue",
        evidence=grounding.evidence,
        grounding_metadata=grounding.metadata,
        profile=profile,
        target_actor_id=speaker_id,
        dialogue_quality_context=quality_context,
    )
    generated = _generate(grounding, request, default_profile)
    return _publish(
        result,
        generated,
        "narrative_engine_direct_dialogue_v2",
        grounding,
    )


def _compact_provider_visible_response(
    result: Mapping[str, Any],
) -> dict[str, Any]:
    advisory = _mapping(result.get("first_call_semantic_advisory"))
    diagnostics = _mapping(advisory.get("first_call_grounding_diagnostics"))
    if (
        clean_text(advisory.get("source")) != "compact_grounded_dialogue_v1"
        or diagnostics.get("provider_called") is not True
    ):
        return {}
    visible = _mapping(advisory.get("visible_response"))
    npc = _mapping(visible.get("npc"))
    if not clean_text(npc.get("line")):
        return {}
    return visible


def _adopt_compact_provider_dialogue(
    result: dict[str, Any],
    *,
    session_id: str,
    visible: Mapping[str, Any],
) -> dict[str, Any]:
    """Publish the already-generated compact LLM line as canonical prose."""

    npc = _mapping(visible.get("npc"))
    speaker = clean_text(npc.get("speaker")) or "NPC"
    line = clean_text(npc.get("line"))
    diagnostics = _mapping(_mapping(result.get("first_call_semantic_advisory")).get("first_call_grounding_diagnostics"))
    by_rules = diagnostics.get("written_by_model") is False  # the plan's own line: no answer of the model's stood
    resolved = _mapping(result.get("resolved_result") or result.get("result"))
    speaker_id = clean_text(
        npc.get("speaker_id")
        or resolved.get("target_id")
        or f"npc:{speaker.casefold().replace(' ', '_')}"
    )
    # Keyed by the committed interaction when there is one, as presentation keys every canonical response.
    turn_id = clean_text(result.get("interaction_id")) or clean_text(result.get("turn_id")) or "turn:0"
    request_id = f"dialogue:{session_id}:{turn_id}"
    block_id = f"{request_id}:provider-line"
    # Their answer is one scene, every quote in it theirs (scene-prose.md, 2): one block of kind dialogue, its quotes
    # and words in its metadata. An answer written before scenes (an older result) is its words, quoted.
    from app.apps.rpg.narration.narrative_engine.projections import scene_metadata, scene_visible_response, with_also
    from app.apps.rpg.session.turn.dialogue import quoted_scene

    scene = str(visible.get("scene") or "").strip() or quoted_scene(line)
    # A conversation joined: the other speaker's one added line after the answer, in their own voice (ambient-talk.md, 6).
    scene, quotes = with_also(scene, {**dict(npc), "speaker_id": speaker_id})
    response = CanonicalNarrativeResponse(
        response_id=f"narrative:{session_id}:{turn_id}:1",
        request_id=request_id,
        turn_id=turn_id,
        campaign_id=session_id,
        revision=1,
        blocks=(
            NarrativeBlock(
                block_id=block_id,
                beat_id=f"{request_id}:direct-answer",
                sequence=0,
                kind=BeatKind.DIALOGUE,
                purpose=BeatPurpose.DIRECT_ANSWER,
                speaker_id=speaker_id,
                text=scene,
                metadata=scene_metadata(scene, speaker_id, line, quotes),
            ),
        ),
        evidence_used=(),
        validation=ValidationReport(
            passed=True,
            metadata={"provider_visible_response_adopted": True},
        ),
        generation=GenerationMetadata(
            source="compact_dialogue_provider",
            beat_count=1,
            metadata={
                "provider_visible_response_adopted": True,
                "deterministic_fallback_used": by_rules,
            },
        ),
        delivery=DeliveryMetadata(
            mode=DeliveryMode.BLOCKING,
            delivered_block_ids=(block_id,),
        ),
        metadata={"llm_prose_required": True},
    ).with_content_hash()
    projection = legacy_response_projection(response)
    projected_visible = _mapping(projection.get("visible_response"))
    # The scene is the response's narration, its words a message shown inside it; what the exchange led to, the
    # game's own words, is said after it by the narrator.
    aftermath = clean_text(visible.get("aftermath"))
    shown = scene_visible_response(clean_text(projected_visible.get("narration")),
                                   {"speaker": speaker, "speaker_id": speaker_id, "line": line}, aftermath)
    if isinstance(npc.get("also"), Mapping) and _mapping(npc["also"]).get("line"):  # its message, after the answer's
        also = _mapping(npc["also"])
        shown["messages"].insert(1, {"kind": "npc_dialogue", "speaker": clean_text(also.get("speaker")),
                                     "speaker_id": clean_text(also.get("speaker_id")),
                                     "text": clean_text(also.get("line")), "in_scene": True})
    messages = [{**message, "block_id": block_id if message["kind"] == "npc_dialogue" else f"{request_id}:aftermath",
                 "sequence": 0 if message["kind"] == "npc_dialogue" else 1} for message in shown["messages"]]
    projected_visible.update({"messages": messages, "plain_text": shown["plain_text"]})
    result.update(projection)
    result["visible_response"] = projected_visible
    result["npc"] = {
        "speaker": speaker,
        "speaker_id": speaker_id,
        "line": line,
    }
    result["summary"] = projected_visible["plain_text"]
    result["narration"] = clean_text(projected_visible.get("narration"))
    result["final_narration"] = clean_text(projected_visible.get("narration"))
    result["canonical_visible_response"] = dict(projected_visible)
    result["canonical_narrative_response"] = response.as_dict()
    result["canonical_narrative_source"] = "compact_grounded_dialogue_v1"
    result["source"] = "compact_dialogue_provider_canonical_v1"
    result["llm_called"] = True
    result["llm_purpose"] = "compact_dialogue_generation"
    result["legacy_visible_prose_consumed"] = False
    result["provider_visible_prose_adopted"] = True
    result["deterministic_fallback_used"] = by_rules
    for nested_key in ("result", "resolved_result"):
        nested = _mapping(result.get(nested_key))
        if not nested:
            continue
        nested.update(
            {
                "visible_response": dict(projected_visible),
                "npc": dict(result["npc"]),
                "summary": projected_visible["plain_text"],
                "narration": clean_text(projected_visible.get("narration")),
                "final_narration": clean_text(projected_visible.get("narration")),
                "canonical_visible_response": dict(projected_visible),
                "canonical_narrative_response": response.as_dict(),
                "canonical_narrative_source": "compact_grounded_dialogue_v1",
                "llm_called": True,
                "llm_purpose": "compact_dialogue_generation",
                "legacy_visible_prose_consumed": False,
                "provider_visible_prose_adopted": True,
                "deterministic_fallback_used": by_rules,
            }
        )
        result[nested_key] = nested
    return result


def canonicalize_scene_turn_result(
    result: dict[str, Any],
    *,
    session_id: str,
    player_input: str,
) -> dict[str, Any]:
    if not isinstance(result, dict) or result.get("ok") is not True:
        return result
    if isinstance(result.get("canonical_narrative_response"), dict):
        return result
    mode = _response_mode(result)
    speaker_id, _ = _npc_identity(result)
    grounding = build_turn_grounding_packet(
        result,
        campaign_id=session_id,
        player_input=player_input,
        speaker_id=speaker_id if speaker_id != "npc:npc" else None,
        sessions=SESSION_CAMPAIGN_SESSIONS,
    )
    changes = _scene_changes(result, mode, grounding.evidence)
    if mode not in _SCENE_MODES and not changes:
        return result
    profile, default_profile = _profiles(result, PresentationProfile.IMMERSIVE)
    request = _request(
        result,
        session_id=session_id,
        player_input=player_input,
        mode=mode,
        evidence=grounding.evidence,
        grounding_metadata=grounding.metadata,
        changes=changes,
        profile=profile,
        significance=(
            NarrativeSignificance.NOTABLE
            if changes
            else NarrativeSignificance.ROUTINE
        ),
    )
    generated = _generate(grounding, request, default_profile)
    return _publish(
        result,
        generated,
        "narrative_engine_scene_turn_v1",
        grounding,
    )


def _resolved_significance(
    result: Mapping[str, Any],
    mode: str,
) -> NarrativeSignificance:
    resolved = _mapping(result.get("resolved_result") or result.get("result"))
    if mode == "major_beat" or bool(
        resolved.get("quest_completed")
        or resolved.get("defeated")
        or resolved.get("death")
        or resolved.get("major_revelation")
    ):
        return NarrativeSignificance.MAJOR
    if mode in {"combat", "transaction", "failure", "recovery"}:
        return NarrativeSignificance.NOTABLE
    return NarrativeSignificance.ROUTINE


def publish_fixed_narration(
    result: dict[str, Any],
    *,
    session_id: str,
    text: str,
    kind: BeatKind,
    purpose: BeatPurpose,
    source: str,
) -> dict[str, Any]:
    """Publish a line the game wrote itself (a clarifying question) as the turn's canonical prose: no model call."""
    # Keyed by the committed interaction when there is one, as presentation keys every canonical response.
    turn_id = clean_text(result.get("interaction_id")) or clean_text(result.get("turn_id")) or "turn:0"
    request_id = f"{purpose.value}:{session_id}:{turn_id}"
    block_id = f"{request_id}:line"
    response = CanonicalNarrativeResponse(
        response_id=f"narrative:{session_id}:{turn_id}:1",
        request_id=request_id,
        turn_id=turn_id,
        campaign_id=session_id,
        revision=1,
        blocks=(NarrativeBlock(block_id=block_id, beat_id=f"{request_id}:{purpose.value}", sequence=0, kind=kind,
                               purpose=purpose, text=text, metadata={"source": source}),),
        evidence_used=(),
        validation=ValidationReport(passed=True, metadata={"fixed_line": True}),
        generation=GenerationMetadata(source=source, beat_count=1, metadata={"deterministic_fallback_used": False}),
        delivery=DeliveryMetadata(mode=DeliveryMode.BLOCKING, delivered_block_ids=(block_id,)),
        metadata={"llm_prose_required": False},
    ).with_content_hash()
    projection = legacy_response_projection(response)
    result.update(projection)
    result["canonical_visible_response"] = dict(projection["visible_response"])
    result["canonical_narrative_response"] = response.as_dict()
    result["canonical_narrative_source"] = source
    result["legacy_visible_prose_consumed"] = False
    for nested_key in ("result", "resolved_result"):
        nested = _mapping(result.get(nested_key))
        if nested:
            nested.update(projection)
            nested["canonical_narrative_response"] = response.as_dict()
            result[nested_key] = nested
    return result


def narration_needs_writer(result: Mapping[str, Any]) -> bool:
    """The turn has no words of its own yet: the narrative writer must write them (a person's line is adopted)."""
    if not isinstance(result, Mapping) or result.get("ok") is not True:
        return False
    if isinstance(result.get("canonical_narrative_response"), Mapping):
        return False
    return _response_mode(dict(result)) not in _DIALOGUE_MODES


def canonicalize_resolved_turn_result(
    result: dict[str, Any],
    *,
    session_id: str,
    player_input: str,
) -> dict[str, Any]:
    if not isinstance(result, dict) or result.get("ok") is not True:
        return result
    if isinstance(result.get("canonical_narrative_response"), dict):
        interaction_id = clean_text(result.get("interaction_id"))
        if not interaction_id:
            return result
        response = canonical_response_from_dict(
            result["canonical_narrative_response"]
        )
        if response.turn_id == interaction_id:
            return result
        request_kind = clean_text(response.request_id).split(":", 1)[0] or _response_mode(result)
        rebound = replace(
            response,
            response_id=(
                f"narrative:{session_id}:{interaction_id}:{response.revision}"
            ),
            request_id=f"{request_kind}:{session_id}:{interaction_id}",
            turn_id=interaction_id,
            content_hash="",
        ).with_content_hash()
        canonical = rebound.as_dict()
        result["canonical_narrative_response"] = canonical
        nested = result.get("result")
        if isinstance(nested, dict):
            nested["canonical_narrative_response"] = canonical
        return result
    mode = _response_mode(result)
    if mode in _SCENE_MODES:
        return canonicalize_scene_turn_result(
            result,
            session_id=session_id,
            player_input=player_input,
        )
    if mode in _DIALOGUE_MODES:
        return canonicalize_direct_dialogue_result(
            result,
            session_id=session_id,
            player_input=player_input,
        )
    speaker_id, _ = _npc_identity(result)
    grounding = build_turn_grounding_packet(
        result,
        campaign_id=session_id,
        player_input=player_input,
        speaker_id=speaker_id if speaker_id != "npc:npc" else None,
        sessions=SESSION_CAMPAIGN_SESSIONS,
    )
    profile, default_profile = _profiles(result, PresentationProfile.IMMERSIVE)
    request = _request(
        result,
        session_id=session_id,
        player_input=player_input,
        mode=mode,
        evidence=grounding.evidence,
        grounding_metadata=grounding.metadata,
        profile=profile,
        significance=_resolved_significance(result, mode),
        # A fight is the hero against the foe: someone standing by is not answering the player.
        target_actor_id=(
            speaker_id
            if clean_text(_mapping(result.get("npc")).get("speaker")) and mode != "combat"
            else None
        ),
    )
    generated = _generate(grounding, request, default_profile)
    return _publish(
        result,
        generated,
        "narrative_engine_resolved_turn_v1",
        grounding,
    )

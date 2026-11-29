from __future__ import annotations

from datetime import timedelta

import pytest

from app.apps.desktop_companion.attention import DesktopAttentionContext, decide_desktop_attention, is_camera_work
from app.apps.desktop_companion.models import (
    DesktopActivitySignal,
    DesktopBehaviorState,
    DesktopCompanionPolicy,
    DesktopObservation,
    DesktopObservedChange,
    DesktopObservedValue,
    utcnow,
)


def observation(
    *,
    activity: str = "localized_change",
    hypothesis: str = "likely_navigation",
    behavior_pattern: str = "mixed",
    rapid_browsing: bool = False,
    likely_typing: bool = False,
    change_kind: str = "scene_change",
    importance: float = 0.9,
    confidence: float = 0.9,
) -> DesktopObservation:
    now = utcnow()
    return DesktopObservation(
        observation_id="obs-attention",
        session_id="chat-1",
        capture_generation="capture-1",
        source_fingerprint="screen-1",
        client_sequence=1,
        captured_at=now,
        observed_at=now,
        expires_at=now + timedelta(seconds=12),
        activity=DesktopActivitySignal(
            activity=activity,
            hypothesis=hypothesis,
            confidence=confidence,
            changed_ratio=0.5,
            mean_difference=0.3,
        ),
        behavior=DesktopBehaviorState(
            current_pattern=behavior_pattern,
            rapid_browsing=rapid_browsing,
            likely_typing=likely_typing,
            sample_count=5,
        ),
        change_kind=change_kind,
        current_scene=DesktopObservedValue(value="A new game area", confidence=confidence),
        visible_changes=[
            DesktopObservedChange(
                event="The scene changed",
                confidence=confidence,
                fingerprint="change:scene",
            )
        ],
        importance=importance,
    )


def active_policy(**updates) -> DesktopCompanionPolicy:
    values = {"enabled": True, "shadow_mode": False, "speech_enabled": True}
    values.update(updates)
    return DesktopCompanionPolicy(**values)


def test_high_confidence_important_scene_change_receives_deep_attention():
    result = decide_desktop_attention(
        observation(),
        policy=active_policy(),
        context=DesktopAttentionContext(scene_age_seconds=2),
    )

    assert result.reaction == "deep"
    assert result.should_generate is True
    assert result.should_deliver is True
    assert result.target_sentences == 3
    assert "scene_change" in result.rationale
    assert "high_importance" in result.rationale


def test_repeated_typing_and_rapid_browsing_choose_restraint():
    typing = decide_desktop_attention(
        observation(
            activity="localized_change",
            hypothesis="likely_typing",
            behavior_pattern="typing",
            likely_typing=True,
            importance=0.4,
            confidence=0.65,
            change_kind="delta",
        ),
        policy=active_policy(),
    )
    browsing = decide_desktop_attention(
        observation(
            behavior_pattern="browsing",
            rapid_browsing=True,
            importance=0.4,
            confidence=0.65,
            change_kind="delta",
        ),
        policy=active_policy(),
    )

    assert typing.reaction in {"ignore", "observe_silently"}
    assert typing.should_generate is False
    assert browsing.reaction in {"ignore", "observe_silently"}
    assert browsing.should_generate is False


def test_cooldown_and_reaction_streak_increase_silence_pressure():
    result = decide_desktop_attention(
        observation(importance=0.55, confidence=0.7, change_kind="delta"),
        policy=active_policy(commentary_cooldown_ms=25_000),
        context=DesktopAttentionContext(
            seconds_since_comment=2,
            visual_reaction_streak=4,
        ),
    )

    assert result.reaction in {"ignore", "observe_silently"}
    assert "commentary_cooldown" in result.rationale
    assert "reaction_streak" in result.rationale


def test_busy_conversation_floor_blocks_generation_and_delivery():
    result = decide_desktop_attention(
        observation(),
        policy=active_policy(),
        context=DesktopAttentionContext(user_floor_active=True),
    )

    assert result.reaction == "observe_silently"
    assert result.should_generate is False
    assert result.should_deliver is False
    assert "conversation_floor_busy" in result.rationale


def test_shadow_mode_records_decision_without_generating_commentary():
    result = decide_desktop_attention(
        observation(),
        policy=DesktopCompanionPolicy(enabled=True, shadow_mode=True),
    )

    assert result.reaction == "deep"
    assert result.should_generate is False
    assert result.should_deliver is False
    assert "shadow_mode" in result.rationale


def test_organic_selection_is_replayable_for_same_observation_and_seed():
    policy = active_policy(attention_seed=42)
    context = DesktopAttentionContext(selection_mode="organic")
    first = decide_desktop_attention(observation(), policy=policy, context=context)
    second = decide_desktop_attention(observation(), policy=policy, context=context)

    assert first.reaction == second.reaction
    assert first.scores == second.scores


def test_game_profile_reads_head_motion_as_play_not_browsing():
    # VR head turns read as scrolling and app switches, so the behaviour tracker calls them rapid browsing.
    moving = observation(
        activity="translation_like",
        behavior_pattern="rapid_switching",
        rapid_browsing=True,
        importance=0.6,
        confidence=0.8,
        change_kind="delta",
    )

    desktop = decide_desktop_attention(moving, policy=active_policy())
    game = decide_desktop_attention(moving, policy=active_policy(activity_profile="game"))

    assert desktop.should_generate is False
    assert "rapid_browsing" in desktop.rationale
    assert game.reaction in {"glance", "deep"}
    assert game.should_generate is True
    assert "game_profile" in game.rationale
    assert "rapid_browsing" not in game.rationale


def test_game_profile_passes_any_fresh_reading_to_the_call_model_whatever_its_kind():
    # Owner (2026-11-28): in a game the call's model decides what is worth a remark (or answers SKIP); a driving game
    # never names a kill or a fight, so an importance gate kept it silent.
    policy = active_policy(activity_profile="game")
    hud = decide_desktop_attention(observation(activity="micro_change", importance=0.85, change_kind="delta"), policy=policy)
    driving = decide_desktop_attention(
        observation(activity="translation_like", importance=0.1, confidence=0.6, change_kind="none"), policy=policy
    )
    still = decide_desktop_attention(observation(activity="static", importance=0.9), policy=policy)
    unsure = decide_desktop_attention(observation(activity="translation_like", confidence=0.3), policy=policy)

    assert hud.should_generate is True and hud.reaction == "deep"
    assert driving.should_generate is True and driving.reaction == "glance"
    assert "call_model_decides" in driving.rationale and driving.target_sentences == 1
    assert still.should_generate is False and "low_value_activity" in still.rationale
    assert unsure.should_generate is False and "low_confidence" in unsure.rationale


def test_game_profile_holds_a_reading_that_only_describes_the_screen():
    # Game replay (2026-11-28): shown a reading with no change and no event, the call's model invented a remark.
    policy = active_policy(activity_profile="game")
    quiet = observation(activity="translation_like", change_kind="none").model_copy(update={"visible_changes": []})

    result = decide_desktop_attention(quiet, policy=policy)

    assert result.should_generate is False and result.reaction == "observe_silently"
    assert "nothing_happened" in result.rationale


def test_game_profile_holds_a_remark_while_either_side_has_the_floor():
    policy = active_policy(activity_profile="game")
    for context in (
        DesktopAttentionContext(user_floor_active=True),
        DesktopAttentionContext(assistant_busy=True),
        DesktopAttentionContext(request_in_flight=True),
    ):
        result = decide_desktop_attention(observation(importance=0.95, confidence=0.9), policy=policy, context=context)
        assert result.should_generate is False
        assert result.reaction == "observe_silently"
        assert "conversation_floor_busy" in result.rationale
    shadow = decide_desktop_attention(observation(), policy=active_policy(activity_profile="game", shadow_mode=True))
    assert shadow.should_generate is False and "shadow_mode" in shadow.rationale


def test_game_critical_event_skips_the_cooldown_but_an_ordinary_one_waits():
    policy = active_policy(activity_profile="game", commentary_cooldown_ms=8_000)
    context = DesktopAttentionContext(seconds_since_comment=4)

    too_soon = decide_desktop_attention(
        observation(importance=0.95, confidence=0.9, change_kind="delta"),
        policy=policy,
        context=DesktopAttentionContext(seconds_since_comment=2),
    )
    assert "critical_game_event" not in too_soon.rationale
    assert "commentary_cooldown" in too_soon.rationale

    death = decide_desktop_attention(
        observation(importance=0.95, confidence=0.9, change_kind="delta"), policy=policy, context=context
    )
    fight = decide_desktop_attention(
        observation(importance=0.5, confidence=0.7, change_kind="delta"), policy=policy, context=context
    )

    assert death.priority == "critical"
    assert death.should_generate is True
    assert "critical_game_event" in death.rationale
    assert "commentary_cooldown" not in death.rationale
    assert fight.should_generate is False
    assert "commentary_cooldown" in fight.rationale


def test_desktop_critical_event_still_respects_the_cooldown():
    result = decide_desktop_attention(
        observation(importance=0.95, confidence=0.9, change_kind="delta"),
        policy=active_policy(commentary_cooldown_ms=25_000),
        context=DesktopAttentionContext(seconds_since_comment=2),
    )

    assert "commentary_cooldown" in result.rationale
    assert "critical_game_event" not in result.rationale


def test_movie_profile_passes_a_new_scene_to_the_call_model_but_waits_while_the_film_talks():
    # Movie mode (2026-11-29): the call's model decides, as in a game, but not over the film's dialogue.
    policy = active_policy(activity_profile="movie", commentary_cooldown_ms=45_000)

    pause = decide_desktop_attention(observation(), policy=policy)
    talking = decide_desktop_attention(observation(), policy=policy, context=DesktopAttentionContext(dialogue_playing=True))

    assert pause.should_generate is True and pause.target_sentences == 1
    assert "movie_profile" in pause.rationale and "call_model_decides" in pause.rationale
    assert talking.should_generate is False
    assert "dialogue_playing" in talking.rationale


def test_movie_profile_has_no_critical_moment_to_cut_the_cooldown():
    policy = active_policy(activity_profile="movie", commentary_cooldown_ms=45_000)

    result = decide_desktop_attention(
        observation(importance=0.95, confidence=0.95, change_kind="delta"),
        policy=policy,
        context=DesktopAttentionContext(seconds_since_comment=30),
    )

    assert result.should_generate is False
    assert result.priority != "critical"
    assert "commentary_cooldown" in result.rationale


def test_movie_profile_holds_a_reading_whose_only_change_is_the_camera():
    # Short-film replay (2026-11-29): a cut drew "I can't hear what they're saying from this angle".
    policy = active_policy(activity_profile="movie", commentary_cooldown_ms=45_000)
    cut = observation()
    cut.visible_changes = [
        DesktopObservedChange(event="the camera cuts to a close-up of the man's face", confidence=0.9, fingerprint="c1"),
        DesktopObservedChange(event="The camera zooms in on the woman", confidence=0.9, fingerprint="c2"),
    ]
    story = observation()
    story.visible_changes = [
        *cut.visible_changes,
        DesktopObservedChange(event="the woman slaps the man", confidence=0.9, fingerprint="c3"),
    ]

    held = decide_desktop_attention(cut, policy=policy)
    passed = decide_desktop_attention(story, policy=policy)
    game = decide_desktop_attention(cut, policy=active_policy(activity_profile="game"))

    assert held.should_generate is False and "nothing_happened" in held.rationale
    assert passed.should_generate is True
    assert game.should_generate is True


@pytest.mark.parametrize(("event", "camera"), [
    ("the camera cuts to a close-up of the man's face", True),
    ("The shot changes to the street outside", True),
    ("Close-up of a ringing phone", True),
    # Review of b2b046dc82: story that merely opens with "shot" or "view".
    ("Shot fired at the man in the coat", False),
    ("The view of the burning city fills the window", False),
])
def test_camera_work_is_how_the_film_is_shot_not_what_happens(event, camera):
    assert is_camera_work(event) is camera

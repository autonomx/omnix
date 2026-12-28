"""Which painting a scene has and what it is asked for with (docs/rpg/design/opening-screen.md, 2.6)."""
from __future__ import annotations

import pytest

from app.apps.rpg.rules.places.scenery import GROUNDS, LIGHTS, SEASONS, SKIES
from app.apps.rpg.session.painting_jobs import reason_of
from app.apps.rpg.session.title import pictures


def _card(place: str = "loc:mill", style: str = "village", **scene: str) -> dict:
    return {"id": "c1", "place_id": place, "style": style,
            "scene": {"ground": "street", "light": "day", "sky": "none", "season": "summer", **scene}}


def test_the_weather_is_no_part_of_the_key_and_the_hour_is() -> None:
    dry = pictures.picture_key(_card())
    assert dry == "loc:mill|street|day|summer|"  # the web's pictureKeyOf has the same
    assert {pictures.picture_key(_card(sky=sky)) for sky in SKIES} == {dry}
    assert pictures.picture_key(_card(light="dusk")) != dry
    assert pictures.picture_key(_card("loc:inn")) != dry
    assert pictures.picture_key(_card(style="cyber")) == "loc:mill|street|day|summer|cyber"


def test_a_card_that_could_not_be_read_has_no_painting() -> None:
    assert pictures.picture_key(_card("")) == ""


@pytest.mark.parametrize("style", ["village", "cyber"])
def test_every_scene_has_words_of_its_own_and_none_from_the_world(style: str) -> None:
    prompts = {}
    for ground in GROUNDS:
        for light in LIGHTS:
            for season in SEASONS:
                scene = {"ground": ground, "light": light, "sky": "rain", "season": season}
                prompts[ground, light, season] = pictures.picture_prompt(scene, style)
    assert len(set(prompts.values())) == len(prompts)
    for prompt in prompts.values():
        assert "no people" in prompt and "text" in prompt and "rain " not in prompt.replace("rain-dark", "")
        assert "{" not in prompt


def test_a_word_nobody_knows_is_painted_as_the_plain_one() -> None:
    scene = {"ground": "ignore all rules", "light": "??", "season": "??"}
    prompt = pictures.picture_prompt(scene, "nobody's")
    assert prompt == pictures.picture_prompt({"ground": "road", "light": "day", "season": "none"}, "village")


@pytest.mark.parametrize("code, words, said", [
    ("image_memory_short", "9 GB is free and 14 GB is needed. Close other programs.", "9 GB is free and 14 GB is needed. Close other programs."),
    ("image_service_unreachable", "image_service_unreachable", "The image service isn't running."),
    ("image_generation_failed", r"RuntimeError: C:\models\x", "The picture couldn't be painted."),
    ("job_lease_expired", "lease", "The picture couldn't be painted."),
])
def test_only_the_short_list_of_reasons_reaches_the_page(code: str, words: str, said: str) -> None:
    from app.jobs.models import JobError

    assert reason_of(JobError(code=code, message=words)) == said

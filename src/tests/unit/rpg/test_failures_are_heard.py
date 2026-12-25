"""What used to hide behind a broad handler: a bare campaign has an answer of its own, and a real failure is raised."""
from __future__ import annotations

import pytest

from app.apps.rpg.narration import narrative_delivery, narrative_repository, narrative_retirement
from app.apps.rpg.rules.ambient_talk_topics import small_statement
from app.apps.rpg.rules.word import travel
from app.persistence.runtime import PersistenceReadinessError


@pytest.mark.parametrize("subject", ["weather", "season", "trade", "creatures", "day"])
def test_small_talk_in_a_campaign_with_no_calendar_sky_or_places(subject: str) -> None:
    assert isinstance(small_statement({}, subject, "place:nowhere", 600), str)


def test_a_campaign_without_politics_has_no_sieges() -> None:
    assert travel._besieged({}) == set()


@pytest.mark.parametrize("mode_of", [
    narrative_delivery._delivery_repository_mode, narrative_repository._repository_mode,
    narrative_retirement._repository_mode], ids=["delivery", "canonical", "retirement"])
def test_a_wrong_persistence_mode_is_refused_not_kept_in_memory(mode_of, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("OMNIX_RPG_NARRATIVE_DELIVERY_REPOSITORY", "OMNIX_RPG_NARRATIVE_REPOSITORY",
                 "OMNIX_RPG_NARRATIVE_RETIREMENT_REPOSITORY", "OMNIX_RPG_PERSISTENCE_MODE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OMNIX_PERSISTENCE_MODE", "postgres")  # the mode is called postgresql
    with pytest.raises(PersistenceReadinessError):
        mode_of()

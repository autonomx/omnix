"""What the kernel reads about the storyteller and podcast module without loading it (ADR-0016, PA-2.1)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.persistence.declarations import RetentionDeclaration, SettingsSection


class StorytellerSettingsProfile(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    provider_id: str = Field("", alias="providerId")
    model_id: str = Field("", alias="modelId")
    tone: str = "Cozy"
    writing_style: str = Field("Lyrical & Descriptive", alias="writingStyle")
    read_speed: float = Field(1.0, alias="readSpeed")
    pause_paragraph_ms: int = Field(500, alias="pauseParagraphMs")
    pause_chapter_ms: int = Field(1200, alias="pauseChapterMs")
    read_chapter_titles: bool = Field(True, alias="readChapterTitles")
    read_style_preset: str = Field("Dramatic audiobook", alias="readStylePreset")
    pronunciation: dict[str, str] = Field(default_factory=dict)


class PodcastSettingsProfile(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    provider_id: str = Field("", alias="providerId")
    model_id: str = Field("", alias="modelId")
    format: str = "interview"
    duration_minutes: int = Field(5, alias="durationMinutes")
    tone: str = "Professional"
    language: str = "English (US)"
    generation_style: str = Field("automatic", alias="generationStyle")
    autoplay: bool = False
    playback_rate: float = Field(1.0, alias="playbackRate")
    stability: float = 0.72
    similarity: float = 0.78
    effects: list[str] = Field(default_factory=list)


SETTINGS = (
    SettingsSection("storyteller", StorytellerSettingsProfile, order=20),
    SettingsSection("podcast", PodcastSettingsProfile, order=30),
)


def _delete_trashed_projects(connection: Any, retention_days: int, batch_size: int) -> int:
    """Projects in the trash longer than the retention period go, with every row of theirs (ST-1.5).

    The statement lives here, not in the repository: the cleanup runs in every build, also one without Story's code.
    """
    return int(connection.execute(
        """
        DELETE FROM omnix_story_projects
         WHERE id IN (
             SELECT id
               FROM omnix_story_projects
              WHERE deleted_at IS NOT NULL
                AND deleted_at < CURRENT_TIMESTAMP - (%s * INTERVAL '1 day')
              ORDER BY deleted_at, id
              LIMIT %s
         )
        """,
        (max(1, int(retention_days)), max(1, int(batch_size))),
    ).rowcount)


# ST-1.5: a story in the trash is purged, with everything of its own, after the policy's days (0203 seeds 30).
RETENTION = (RetentionDeclaration("story_trashed_projects", delete=_delete_trashed_projects),)

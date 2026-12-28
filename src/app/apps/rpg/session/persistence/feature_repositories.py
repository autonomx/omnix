"""Repository registrations owned by the RPG feature."""
from __future__ import annotations

from typing import Any

from app.persistence.repository_registry import RepositorySpec

from app.apps.rpg.foundation.persistence.rpg_campaign_bible_repository import PostgresRpgCampaignBibleRepository
from app.apps.rpg.foundation.persistence.rpg_campaign_genesis_repository import PostgresRpgCampaignGenesisRepository
from app.apps.rpg.foundation.persistence.rpg_hermes_research_repository import PostgresRpgHermesResearchRepository
from app.apps.rpg.foundation.persistence.rpg_map_instance_repository import PostgresRpgMapInstanceRepository
from app.apps.rpg.foundation.persistence.rpg_map_interior_design_repository import PostgresRpgMapInteriorDesignRepository
from app.apps.rpg.foundation.persistence.rpg_creature_portrait_repository import PostgresRpgCreaturePortraitRepository
from app.apps.rpg.foundation.persistence.rpg_item_description_repository import PostgresRpgItemDescriptionRepository
from app.apps.rpg.foundation.persistence.rpg_chronicle_repository import PostgresRpgChronicleRepository
from app.apps.rpg.foundation.persistence.rpg_model_call_repository import PostgresRpgModelCallRepository
from app.apps.rpg.foundation.persistence.rpg_narration_take_repository import PostgresRpgNarrationTakeRepository
from app.apps.rpg.foundation.persistence.rpg_lives_names_repository import PostgresRpgLivesNamesRepository
from app.apps.rpg.foundation.persistence.rpg_campaign_card_repository import PostgresRpgCampaignCardRepository
from app.apps.rpg.foundation.persistence.rpg_hero_picture_repository import PostgresRpgHeroPictureRepository
from app.apps.rpg.foundation.persistence.rpg_scene_picture_repository import PostgresRpgScenePictureRepository
from app.apps.rpg.foundation.persistence.rpg_campaign_song_repository import PostgresRpgCampaignSongRepository
from app.apps.rpg.foundation.persistence.rpg_world_music_repository import PostgresRpgWorldMusicRepository
from app.apps.rpg.foundation.persistence.rpg_world_scenery_repository import PostgresRpgWorldSceneryRepository
from app.apps.rpg.foundation.persistence.rpg_chatter_repository import PostgresRpgChatterRepository
from app.apps.rpg.foundation.persistence.rpg_talk_lines_repository import PostgresRpgTalkLinesRepository
from app.apps.rpg.foundation.persistence.rpg_person_profile_repository import (
    PostgresRpgPersonProfileExtensionRepository,
    PostgresRpgPersonProfileRepository,
)
from app.apps.rpg.foundation.persistence.rpg_world_population_repository import PostgresRpgWorldPopulationRepository
from app.apps.rpg.foundation.persistence.rpg_director_draft_repository import PostgresRpgDirectorDraftRepository
from app.apps.rpg.foundation.persistence.rpg_proposal_repository import PostgresRpgProposalRepository
from app.apps.rpg.foundation.persistence.rpg_game_master_panel_repository import PostgresRpgGameMasterPanelRepository
from app.apps.rpg.foundation.persistence.rpg_lore_review_repository import PostgresRpgLoreReviewRepository
from app.apps.rpg.foundation.persistence.rpg_voice_cast_repository import PostgresRpgVoiceCastRepository
from app.apps.rpg.foundation.persistence.rpg_world_voice_repository import PostgresRpgWorldVoiceRepository
from app.apps.rpg.foundation.persistence.rpg_speech_audio_repository import PostgresRpgSpeechAudioRepository
from app.apps.rpg.narration.persistence.rpg_narrative_delivery_repository import PostgresRpgNarrativeDeliveryRepository
from app.apps.rpg.narration.persistence.rpg_narrative_response_repository import PostgresRpgNarrativeResponseRepository
from app.apps.rpg.narration.persistence.rpg_narrative_retirement_repository import PostgresRpgNarrativeRetirementRepository
from app.apps.rpg.world.persistence.rpg_observer_repository import PostgresRpgObserverRepository
from app.apps.rpg.foundation.persistence.rpg_repository import PostgresRpgRepository
from app.apps.rpg.genesis.persistence.rpg_trusted_world_scenario_repository import PostgresTrustedRpgWorldScenarioRepository
from app.apps.rpg.foundation.persistence.rpg_world_generation_repository import PostgresRpgWorldGenerationRepository
from app.apps.rpg.foundation.persistence.rpg_world_library_repository import PostgresRpgWorldLibraryRepository


def _foreground_submissions(connection: Any) -> Any:
    # Imported on first use: only foreground turns need it, not gateway startup.
    from app.apps.rpg.foundation.persistence.foreground_submission_repository import PostgresForegroundSubmissionRepository

    return PostgresForegroundSubmissionRepository(connection)


RPG_REPOSITORY_SPECS = (
    RepositorySpec(PostgresRpgRepository, PostgresRpgRepository, "rpg"),
    RepositorySpec(PostgresRpgCampaignBibleRepository, PostgresRpgCampaignBibleRepository, "campaign_bibles"),
    RepositorySpec(PostgresRpgCampaignGenesisRepository, PostgresRpgCampaignGenesisRepository, "campaign_genesis"),
    RepositorySpec(PostgresTrustedRpgWorldScenarioRepository, PostgresTrustedRpgWorldScenarioRepository, "world_scenarios"),
    RepositorySpec(PostgresRpgWorldGenerationRepository, PostgresRpgWorldGenerationRepository, "world_generation"),
    RepositorySpec(PostgresRpgWorldLibraryRepository, PostgresRpgWorldLibraryRepository, "world_library"),
    RepositorySpec(PostgresRpgMapInstanceRepository, PostgresRpgMapInstanceRepository, "map_instances"),
    RepositorySpec(PostgresRpgProposalRepository, PostgresRpgProposalRepository, "rpg_proposals"),
    RepositorySpec(PostgresRpgGameMasterPanelRepository, PostgresRpgGameMasterPanelRepository, "rpg_game_master_panel"),
    RepositorySpec(PostgresRpgModelCallRepository, PostgresRpgModelCallRepository, "rpg_model_calls"),
    RepositorySpec(PostgresRpgNarrationTakeRepository, PostgresRpgNarrationTakeRepository, "rpg_narration_takes"),
    RepositorySpec(PostgresRpgLoreReviewRepository, PostgresRpgLoreReviewRepository, "rpg_lore_review"),
    RepositorySpec(PostgresRpgVoiceCastRepository, PostgresRpgVoiceCastRepository, "rpg_voice_cast"),
    RepositorySpec(PostgresRpgWorldVoiceRepository, PostgresRpgWorldVoiceRepository, "rpg_world_voices"),
    RepositorySpec(PostgresRpgMapInteriorDesignRepository, PostgresRpgMapInteriorDesignRepository, "rpg_map_interior_designs"),
    RepositorySpec(PostgresRpgCreaturePortraitRepository, PostgresRpgCreaturePortraitRepository, "rpg_creature_portraits"),
    RepositorySpec(PostgresRpgWorldPopulationRepository, PostgresRpgWorldPopulationRepository, "rpg_world_population"),
    RepositorySpec(PostgresRpgItemDescriptionRepository, PostgresRpgItemDescriptionRepository, "rpg_item_descriptions"),
    RepositorySpec(PostgresRpgCampaignCardRepository, PostgresRpgCampaignCardRepository, "rpg_campaign_cards"),
    RepositorySpec(PostgresRpgScenePictureRepository, PostgresRpgScenePictureRepository, "rpg_scene_pictures"),
    RepositorySpec(PostgresRpgHeroPictureRepository, PostgresRpgHeroPictureRepository, "rpg_hero_pictures"),
    RepositorySpec(PostgresRpgCampaignSongRepository, PostgresRpgCampaignSongRepository, "rpg_campaign_songs"),
    RepositorySpec(PostgresRpgWorldMusicRepository, PostgresRpgWorldMusicRepository, "rpg_world_music"),
    RepositorySpec(PostgresRpgWorldSceneryRepository, PostgresRpgWorldSceneryRepository, "rpg_world_scenery"),
    RepositorySpec(PostgresRpgChatterRepository, PostgresRpgChatterRepository, "rpg_chatter"),
    RepositorySpec(PostgresRpgTalkLinesRepository, PostgresRpgTalkLinesRepository, "rpg_talk_lines"),
    RepositorySpec(PostgresRpgLivesNamesRepository, PostgresRpgLivesNamesRepository, "rpg_lives_names"),
    RepositorySpec(PostgresRpgChronicleRepository, PostgresRpgChronicleRepository, "rpg_chronicle"),
    RepositorySpec(PostgresRpgPersonProfileRepository, PostgresRpgPersonProfileRepository, "rpg_person_profiles"),
    RepositorySpec(PostgresRpgPersonProfileExtensionRepository, PostgresRpgPersonProfileExtensionRepository,
                   "rpg_person_profile_extensions"),
    RepositorySpec(PostgresRpgDirectorDraftRepository, PostgresRpgDirectorDraftRepository, "rpg_director_drafts"),
    RepositorySpec(PostgresRpgSpeechAudioRepository, PostgresRpgSpeechAudioRepository, "rpg_speech_audio"),
    RepositorySpec(PostgresRpgObserverRepository, PostgresRpgObserverRepository, "observers"),
    RepositorySpec(PostgresRpgHermesResearchRepository, PostgresRpgHermesResearchRepository, "hermes_research"),
    RepositorySpec(PostgresRpgNarrativeResponseRepository, PostgresRpgNarrativeResponseRepository, "narrative_responses"),
    RepositorySpec(PostgresRpgNarrativeDeliveryRepository, PostgresRpgNarrativeDeliveryRepository, "narrative_deliveries"),
    RepositorySpec(PostgresRpgNarrativeRetirementRepository, PostgresRpgNarrativeRetirementRepository, "narrative_retirement"),
    RepositorySpec("rpg.foreground_submissions", _foreground_submissions, "foreground_submissions"),
)

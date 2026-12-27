"""Feature-owned RPG HTTP routes that retain the established gateway paths."""
from __future__ import annotations
from fastapi import APIRouter


from app.runtime.features import FeatureContext

from .rpg_debug_routes import (
    add_rpg_debug_middleware,
    register_rpg_debug_routes,
)
from .rpg_chatter_routes import register_rpg_chatter_routes
from .rpg_bestiary_routes import register_rpg_bestiary_routes
from .rpg_picture_routes import register_rpg_picture_routes
from .rpg_director_routes import register_rpg_director_routes
from .rpg_game_master_routes import register_rpg_game_master_routes
from .rpg_model_call_routes import register_rpg_model_call_routes
from .rpg_music_routes import register_rpg_music_routes
from .rpg_narration_take_routes import register_rpg_narration_take_routes
from .rpg_geometry_patch_routes import register_rpg_geometry_patch_routes
from .rpg_games_routes import register_rpg_games_routes
from .rpg_grid_performance_routes import register_rpg_grid_performance_routes
from .rpg_lore_link_routes import register_rpg_lore_link_routes
from .rpg_lore_review_routes import register_rpg_lore_review_routes
from .rpg_voice_routes import register_rpg_voice_routes
from .rpg_map_editor_routes import register_rpg_map_editor_routes
from .rpg_map_routes import register_rpg_map_routes
from .rpg_npc_spatial_routes import register_rpg_npc_spatial_routes
from .rpg_observer_routes import register_rpg_observer_routes
from .rpg_progression_tree_routes import register_rpg_progression_tree_routes
from .rpg_progressive_map_routes import register_rpg_progressive_map_routes
from .rpg_session_routes import register_rpg_session_routes
from .rpg_tactical_spatial_routes import register_rpg_tactical_spatial_routes
from .rpg_title_routes import register_rpg_title_routes
from .rpg_trades_routes import register_rpg_trades_routes
from .rpg_world_authoring_routes import register_rpg_world_authoring_routes
from .rpg_world_bundle_routes import register_rpg_world_bundle_routes
from .rpg_world_deletion_routes import register_rpg_world_deletion_routes
from .rpg_world_dossier_routes import register_rpg_world_dossier_routes
from .rpg_world_extras_routes import register_rpg_world_extras_routes
from .rpg_world_fix_routes import register_rpg_world_fix_routes
from .rpg_world_generation_review_routes import (
    register_rpg_world_generation_review_routes,
)
from .rpg_world_image_routes import register_rpg_world_image_routes
from .rpg_world_profile_routes import register_rpg_world_profile_routes
from .rpg_world_routes import register_rpg_world_routes
from .rpg_world_sharing_routes import register_rpg_world_sharing_routes


def create_rpg_routes_router(context: FeatureContext) -> APIRouter:
    router = APIRouter()
    state = context.runtime_state
    for register_routes in (
        register_rpg_debug_routes,
        register_rpg_title_routes,
        register_rpg_music_routes,
        register_rpg_game_master_routes,
        register_rpg_model_call_routes,
        register_rpg_narration_take_routes,
        register_rpg_chatter_routes,
        register_rpg_director_routes,
        register_rpg_lore_link_routes,
        register_rpg_lore_review_routes,
        register_rpg_voice_routes,
        register_rpg_geometry_patch_routes,
        register_rpg_grid_performance_routes,
        register_rpg_map_editor_routes,
        register_rpg_map_routes,
        register_rpg_progression_tree_routes,
        register_rpg_bestiary_routes,
        register_rpg_picture_routes,
        register_rpg_trades_routes,
        register_rpg_games_routes,
        register_rpg_world_bundle_routes,
        register_rpg_world_sharing_routes,
        register_rpg_world_routes,
        register_rpg_world_generation_review_routes,
        register_rpg_world_deletion_routes,
        register_rpg_world_authoring_routes,
        register_rpg_world_dossier_routes,
        register_rpg_world_extras_routes,
        register_rpg_world_fix_routes,
        register_rpg_world_image_routes,
        register_rpg_world_profile_routes,
        register_rpg_progressive_map_routes,
        register_rpg_npc_spatial_routes,
        register_rpg_observer_routes,
        register_rpg_tactical_spatial_routes,
        register_rpg_session_routes,
    ):
        register_routes(router, state)
    return router


__all__ = ["create_rpg_routes_router", "add_rpg_debug_middleware"]

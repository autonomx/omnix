"""What the rules context offers the contexts above it (A1): the names genesis and the session read of the rules,
beside the rules they run through the turn pipeline.

What may be said of a world (``rules/secrets.py``) is the rules' to filter, wherever it is shown. A world's play
sections are checked against the rules' own vocabulary (the check kinds, a quest condition's
"anyone"); the session reads a step's ways, a wait's length and a hero's genre kit from the rules that own them,
and the campaign's settings (``rules/settings.py``: a new campaign's, the panel's view, and what they scale) likewise; a change is the
settings mechanic's, which the pipeline runs through its owning rule. What the world's people remember of the hero
(``rules/people_memory.py``) is read for the play screen, and the line writer's proposals are the rules' to decide.
"""
from __future__ import annotations

from app.apps.rpg.rules.checks import CHECK_KINDS
from app.apps.rpg.rules.people_memory import memories_shown, read_memories, remembered
from app.apps.rpg.rules.direction import panel_view as game_master_view
from app.apps.rpg.rules.player.player_progression_state import gear_of_kind
from app.apps.rpg.rules.eras import genre_kind
from app.apps.rpg.rules.quest.progress import ANYONE, ends_an_act, hero_ways, only_the_try_is_left, step_address, step_is_a_choice
from app.apps.rpg.rules.secrets import for_the_model, outward, public_canon, sayable, secrets_held, without_secrets
from app.apps.rpg.rules.settings import catalog as settings_catalog, paced_minutes, preset as settings_preset
from app.apps.rpg.rules.settings import scaled as scaled_by_setting
from app.apps.rpg.rules.waiting import A_WHILE, said, wait_minutes

__all__ = ["A_WHILE", "ANYONE", "CHECK_KINDS", "ends_an_act", "for_the_model", "game_master_view", "gear_of_kind", "genre_kind", "hero_ways",
           "memories_shown", "only_the_try_is_left", "outward", "paced_minutes", "public_canon", "said", "sayable", "scaled_by_setting", "secrets_held", "settings_catalog",
           "read_memories", "remembered", "settings_preset", "step_address", "step_is_a_choice", "wait_minutes", "without_secrets"]

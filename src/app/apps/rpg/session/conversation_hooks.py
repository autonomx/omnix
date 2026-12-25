"""The world conversation tick's hooks as the session runs it (R-3).

The world simulation does not import narration; whoever steps it during a
session passes these, so NPC conversations get model-written lines when the
settings ask for them.
"""
from __future__ import annotations

from app.apps.rpg.narration.ai.conversation_gateway import write_conversation_line
from app.apps.rpg.world.contracts import ConversationHooks

SESSION_CONVERSATION_HOOKS = ConversationHooks(write_line=write_conversation_line)

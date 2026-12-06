"""The game master's story job (docs/rpg/design/dynamic-quests.md, 2): a lead becomes a story, off the turn's path.

After a turn notes a lead (``rules/quest/leads.py``), a job asks the app's default model, at its default effort
(Q-22), to write a story from it: a short story told as a quest, as a package of data. The prompt holds the public
canon only (``rules/secrets.for_the_model``: no secret field, no sentence telling one), the lead (whom it is about and
the goal or knowledge it names), the hero's level and budgets, and the facts that hold; the player's words are
untrusted data in it. What comes back is a proposal (``gm_story``) for the next turn to fold in through
``rules/quest/story.fold_story``, which checks all of it; a job that gets nothing usable records the lead's story as
failed, so the lead is used up. A story's next chapter is written the same way (``gm_chapter``), once per chapter.
Nothing here writes the campaign.
"""
from __future__ import annotations

import json
import logging
import math
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_data
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
STORY_TIMEOUT_SECONDS = 60.0  # the direction call's limit, tuned once measured
STORY_MAX_TOKENS = 6000  # a package is far larger than a direction's
_PACKAGE_SHAPE = (
    "{{\"title\", \"premise\", \"stakes\", \"truth\", \"keeper\", \"reveal_stage\", \"chapters\", "
    "\"people\": [{{\"key\", \"name\", \"description\", \"role\", \"location_id\", \"schedule\"}}], "
    "\"places\": [{{\"key\", \"name\", \"description\", \"roads\": [{{\"to\", \"travel_time\"}}]}}], "
    "\"items\": [{{\"key\", \"name\", \"description\", \"type\", \"location_id\"}}], "
    "\"creatures\": [{{\"key\", \"name\", \"description\", \"level\", \"hp\", \"damage_max\", \"defense\"}}], "
    "\"stages\": [{{\"summary\", \"deadline_hours\", \"ways\": [{{\"label\", \"told\", \"sets\": [{{\"fact\", \"value\", "
    "\"told\"}}], \"conditions\": [{{\"kind\", \"subject\", \"target\", \"about\", \"count\", \"value\", "
    "\"at_least\"}}]}}]}}], "
    "\"knowledge\": [{{\"npc\", \"text\", \"topics\", \"shares\", \"price_copper\", \"trust_needed\"}}], "
    "\"opposition\": [{{\"npc\", \"summary\", \"beats\": [{{\"when\", \"sets\", \"move\": {{\"location\", "
    "\"activity\"}}, \"rumour\", \"chance\"}}]}}], "
    "\"fail_when\", \"endings\": [{{\"title\", \"when\", \"told\", \"sets\", \"effects\": [{{\"whereabouts\": "
    "{{\"npc\", \"location\", \"activity\"}}}} or {{\"standing\": {{\"group\", \"delta\"}}}} or {{\"opens\"}}]}}], "
    "\"reward\": {{\"xp\", \"copper\"}}}}"
)
_PROMPT = prompt_template(
    "rpg.game_master.story", "1",
    "You are the game master of a role-playing campaign. The hero's conversation gave a LEAD: write the short story "
    "it becomes, told as a quest the hero can play. Make it a story, not an errand list: a cast who want different "
    "things, at least one person working against the hero, a hidden truth one cast person (the keeper) holds that "
    "comes out at one stage, several ways through each stage (talk, a check, a place, a thing given or held, a fight), "
    "and endings that change the world. The first chapter has 3 to 5 stages; a long story may plan up to 4 chapters. "
    "Use the world's own people, places and things by their ids in WORLD where they fit; add at most 3 people, 2 "
    "places, 2 items and 1 creature, each with a short key the rest of the package names it by. A condition's kind "
    "is one of reach, talk, hold, give, defeat, check, companion, fact or regard; its subject is an id or a key "
    "(a check names its kind: persuade, intimidate, deceive, haggle, sneak, climb, pick_lock, recall_lore, search, "
    "notice). Each way has a short public label (\"bribe the night clerk\") and a told line saying what came of it. "
    "The story's facts are short names (noticed, ledger_found): ways and beats set them, endings and the "
    "opposition's beats read them in when; fail_when names the facts that lose the story. Every ending but the last "
    "has a when; the last has none. The hidden truth appears only in truth and in the reveal stage's told lines. "
    "Knowledge shares is freely, for_price, when_trusted or never. Keep the reward within BUDGETS. Never write the "
    "hero's choices for them. Reply with JSON only: " + _PACKAGE_SHAPE + ". " + WORLD_DATA_RULE + "\nCONTEXT: ",
)
_CHAPTER = prompt_template(
    "rpg.game_master.chapter", "1",
    "You are the game master of a role-playing campaign. A story quest has reached the end of a chapter: write its "
    "next chapter from what the hero chose (STORY's stages done and the facts that hold). 3 to 5 stages, each with "
    "a summary and ways through, each way with a short public label, a told line, the facts it sets and its "
    "conditions (kind reach, talk, hold, give, defeat, check, companion, fact or regard; the subject an id in WORLD). "
    "The story's facts are short names. Never write the hero's choices for them. Reply with JSON only: "
    "{{\"stages\": [{{\"summary\", \"deadline_hours\", \"ways\": [{{\"label\", \"told\", \"sets\", \"conditions\"}}]}}]}}. "
    + WORLD_DATA_RULE + "\nCONTEXT: ",
)


def _finite(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("a number no story holds")
    return value


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is no number a story holds")


def _parse(raw: str) -> dict[str, Any]:
    """The model's JSON object; nothing when it is unreadable or holds a number that is not finite (the folds catch
    a huge integer)."""
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        return _d(json.loads(match.group(0), parse_float=_finite, parse_constant=_no_constant)) if match else {}
    except ValueError:  # JSONDecodeError is one
        return {}


def _secrets(simulation: Mapping[str, Any]) -> list[str]:
    from app.apps.rpg.rules.contracts import secrets_held

    return list(secrets_held(_d(_sections.world_model_of(simulation)).get("npcs")))


def _lead_view(simulation: Mapping[str, Any], lead: Mapping[str, Any]) -> dict[str, Any]:
    """What the lead is about, as a model may read it: whom, and the goal or the knowledge it names (never a
    secret, and never knowledge its keeper would never share)."""
    from app.apps.rpg.rules.secrets import for_the_model

    world = _d(_sections.world_model_of(simulation))
    npc_id, topic = _s(lead.get("npc_id")), _s(lead.get("topic"))
    person = _d(_d(world.get("npcs")).get(npc_id))
    about = ""
    for routine in map(_d, _l(world.get("routines"))):
        if _s(routine.get("npc_id")) == npc_id:
            about = next((_s(_d(goal).get("summary")) for goal in _l(routine.get("goals"))
                          if f"goal:{_s(_d(goal).get('goal_id'))}" == topic), about)
    for entry in map(_d, _l(world.get("knowledge"))):
        if _s(entry.get("npc_id")) == npc_id:
            about = next((_s(_d(fact).get("text")) for fact in _l(entry.get("facts"))
                          if _s(_d(fact).get("fact_id")) == topic and _s(_d(fact).get("shares")) != "never"), about)
    return _d(for_the_model({"npc_id": npc_id, "name": _s(person.get("name")), "role": _s(person.get("role")),
                             "kind": _s(lead.get("kind")), "about": about}, _secrets(simulation)))


def _context(document: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.narration.game_master.direction_call import _palette, _state
    from app.apps.rpg.rules.budgets import budget

    simulation = _d(_sections.simulation_state_of(document))
    level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)
    world = _d(_sections.world_model_of(simulation))
    return {"WORLD": {**_palette(simulation),
                      "groups": {group_id: _s(_d(row).get("name")) for group_id, row in _d(world.get("groups")).items()}},
            "STATE": _state(document), "BUDGETS": budget(simulation, level).model_dump(mode="json")}


def _record(session_id: str, document: Mapping[str, Any], proposal_id: str, kind: str,
            payload: dict[str, Any], reason: str) -> int:
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import record_proposals

    revision = int(_sections.state_revision_of(_sections.runtime_state_of(document)) or 0)
    return record_proposals(session_id, [Proposal(proposal_id=proposal_id, kind=kind, source="game_master",
                                                  after_revision=revision, reason=reason[:500], payload=payload)])


def write_story(session_id: str, document: Mapping[str, Any], lead_id: str) -> dict[str, Any]:
    """Ask for a lead's story and store it as a ``gm_story`` proposal; a failure is stored as one too, marked
    ``failed``, so the lead is used up (section 1). A lead no longer pending (an undone turn) asks nothing."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.rules.quest.story import leads

    simulation = _d(_sections.simulation_state_of(document))
    lead = leads(simulation).get(lead_id)
    if lead is None or lead.get("status") != "pending":
        return {"proposed": 0, "dropped": [], "reason": "no pending lead"}
    proposal_id = f"story:{session_id}:{lead_id}"
    gateway = build_app_llm_gateway()
    package: dict[str, Any] = {}
    if gateway is not None:
        prompt = _PROMPT.format() + world_data(
            {**_context(document), "LEAD": _lead_view(simulation, lead)})
        try:
            raw = gateway.generate(prompt, timeout_s=STORY_TIMEOUT_SECONDS,
                                   provider_options={"temperature": 0.8, "max_tokens": STORY_MAX_TOKENS})
            package = _parse(_s(raw))
        except Exception:
            logger.warning("rpg_game_master_story_failed session=%s lead=%s", session_id, lead_id, exc_info=True)
    if not package.get("title"):
        stored = _record(session_id, document, proposal_id, "gm_story", {"lead_id": lead_id, "failed": True},
                         "the story could not be written")
        return {"proposed": stored, "dropped": [], "reason": "the model failed"}
    stored = _record(session_id, document, proposal_id, "gm_story", {"lead_id": lead_id, "package": package},
                     f"a story from {lead_id}")
    return {"proposed": stored, "dropped": [], "reason": f"story:{lead_id}"}


def write_chapter(session_id: str, document: Mapping[str, Any], quest_id: str, chapter: int, *,
                  revision: int = 0) -> dict[str, Any]:
    """Ask for a story's next chapter and store it as a ``gm_chapter`` proposal; one attempt, and nothing stored
    when it fails (the story then ends by time alone, section 5)."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.rules.consequences import world_facts
    from app.apps.rpg.rules.quest.story import public_row, story_quests
    from app.apps.rpg.rules.secrets import for_the_model

    simulation = _d(_sections.simulation_state_of(document))
    quest = next((row for row in story_quests(simulation) if _s(row.get("quest_id")) == quest_id), None)
    if quest is None or quest.get("status") != "awaiting_chapter":
        return {"proposed": 0, "dropped": [], "reason": "no story waits"}
    gateway = build_app_llm_gateway()
    if gateway is None:
        return {"proposed": 0, "dropped": [], "reason": "no model"}
    shown = _d(public_row(quest))
    story = {"title": shown.get("title"), "premise": shown.get("premise"), "stakes": _s(quest.get("stakes")),
             "chapter": chapter, "of": quest.get("chapters"), "stages_done": shown.get("steps"),
             "endings": [_s(_d(row).get("title")) for row in _l(quest.get("endings"))],
             "facts": {fact: row.get("value") for fact, row in world_facts(simulation).items()
                       if fact.startswith(f"quest:{quest_id}:")}}
    prompt = _CHAPTER.format() + world_data(
        {**_context(document), "STORY": for_the_model(story, _secrets(simulation))})
    try:
        raw = gateway.generate(prompt, timeout_s=STORY_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.8, "max_tokens": STORY_MAX_TOKENS})
    except Exception:
        logger.warning("rpg_game_master_chapter_failed session=%s quest=%s", session_id, quest_id, exc_info=True)
        return {"proposed": 0, "dropped": [], "reason": "the model failed"}
    stages = _l(_parse(_s(raw)).get("stages"))
    if not stages:
        return {"proposed": 0, "dropped": [], "reason": "no chapter came back"}
    stored = _record(session_id, document, f"chapter:{session_id}:{quest_id}:{chapter}:{revision}", "gm_chapter",
                     {"quest_id": quest_id, "chapter": chapter, "stages": stages}, f"chapter {chapter} of {quest_id}")
    return {"proposed": stored, "dropped": [], "reason": f"chapter:{quest_id}:{chapter}"}


__all__ = ["write_chapter", "write_story"]

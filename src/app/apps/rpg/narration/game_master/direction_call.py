"""The game master's direction call (evolution roadmap EV-0, part 1): after a turn commits, off its path.

When the turn ends a scene (the hero arrived somewhere), comes back after time away, or play has stood still
(``rules/direction.idle_turns`` idle turns in a row), a job asks the reference model what should happen
next, and why. Its prompt holds the public canon only (``rules/secrets.for_the_model``: no secret field, no sentence
telling one), the campaign's state as it stands, the facts, the open threads, the player's wishes and the world's
palette (its creatures sized to the hero, its quests, its people and places). It answers with proposals from a closed
set. Code checks each mechanically before it is stored: its kind is one the record folds in, every id it names exists,
its text names no secret, a person it moves is not protected; then the proposals go to the proposal record (EV-11),
and the next turn folds them in through their owning rules, which check them again. Nothing here writes the campaign.
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.model_records import attach_kept, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections, facts_book
from app.apps.rpg.foundation.state.proposals import Proposal
from app.apps.rpg.narration.game_master.creature_call import POINTS_RULE
from app.apps.rpg.narration.game_master.chronicle_digest import RULE as CHRONICLE_RULE, with_chronicle
from app.apps.rpg.narration.world_data import ECONOMY_RULE, RULE as WORLD_DATA_RULE, world_prompt
from app.apps.rpg.rules import currency, later_game_master, routines, story_moves as moves
from app.apps.rpg.rules.aspirations.view import text_goals
from app.apps.rpg.rules.budgets import budget, encounter_fits
from app.apps.rpg.rules.consequences import names_a_secret_here, world_facts
from app.apps.rpg.rules.contracts import secrets_held, without_secrets
from app.apps.rpg.rules.direction import events_left, idle_turns, pacing, stall, standing, wishes
from app.apps.rpg.rules.economy import events, market_trade
from app.apps.rpg.rules.economy.story import facts, region_here
from app.apps.rpg.rules.finds import quests_waiting
from app.apps.rpg.rules.illness_kits import DAY
from app.apps.rpg.rules.later import today
from app.apps.rpg.rules.nature.proposed import regions_for
from app.apps.rpg.rules.places.telling import place_read
from app.apps.rpg.rules.routines import goals, hero_location, next_beat, present_now
from app.apps.rpg.rules.secrets import for_the_model, names_a_secret
from app.apps.rpg.rules.unfound import open_places
from app.prompts import prompt_template
from app.apps.rpg.foundation.state.party_book import personal_stories as reserved

logger = logging.getLogger(__name__)
DIRECTION_TIMEOUT_SECONDS = 60.0
MAX_PROPOSALS = 3
# Why the game master is asked (PACING's ``reason``); ``directed``: the player gave it a direction.
DIRECTED = "directed"
REASONS = ("stall", "scene_ended", "returned", DIRECTED)
KINDS = ("gm_fact", "gm_complication", "gm_quest_offer", "gm_move_person", "gm_encounter", "gm_beat", "gm_rumour",
         "gm_invent", "gm_economic_event")
_PROMPT = prompt_template(
    "rpg.game_master.direction", "16",
    "You are the game master of a role-playing campaign. Decide what should happen next in the world, and why: pace "
    "a stalled story with a complication or an opportunity, bring a past choice back, move a person toward their "
    "goals (bring the next beat of a goal forward), send word about, set an encounter, or offer a quest. Propose at "
    "most three things, each one of KINDS, naming only ids in WORLD. KINDS is what may happen where the hero stands: "
    "where people live it has no gm_encounter, and a chase or a threat there is a gm_complication. Never write the hero's actions or their outcome; never set a reward. Reply with JSON only: "
    "{{\"proposals\": [{{\"kind\": \"...\", \"payload\": {{}}, \"reason\": \"...\"}}]}}. Payloads: gm_fact "
    "{{\"fact\", \"value\", \"told\"}}, now, or on a later day, what comes of something that has happened: "
    "{{\"fact\", \"value\", \"told\", \"after_days\": 2 to 14, \"because_of\", \"told_at\"}}, where because_of is one id, "
    "of a fact in STATE.facts with hero_knows true and a line, or of a quest in STATE.quests that is completed or "
    "failed, told is what is said on that day, without saying why (code adds the cause's own line), and told_at is "
    "\"hero\" for what reaches the hero wherever they are, or a list of the one place id where people tell it; "
    "STATE.events_left is how many of your proposals can still happen today: propose no more than that, besides what "
    "answers a direction; STATE.waiting is what you left for a later day already: never propose one of those again, now or later; gm_complication {{\"told\"}}, which happens now, at the hour in STATE.now: its line names no other hour or part of the day; gm_quest_offer {{\"quest_id\"}}; gm_move_person "
    "{{\"npc_id\", \"location_id\", \"activity\"}}, the activity a short phrase that follows their name, such as "
    "waiting by the well, and only what can be seen (a letter or a message for the hero that no quest or word of "
    "yours holds leads nowhere); gm_encounter {{\"creature_id\"}}; gm_beat {{\"npc_id\", "
    "\"goal_id\"}}; gm_rumour {{\"location_id\", \"told\"}}; gm_invent, only when the story needs someone or "
    "something WORLD lacks, {{\"family\": person|place|item|creature|quest, \"name\", \"description\", \"play\"}} "
    "with play as BUDGETS bounds it: a person {{\"location_id\", \"role\", \"schedule\", \"knowledge\", \"pronouns\" (she/her, he/him or they/them)}}, a place "
    "{{\"roads\": [{{\"to\", \"travel_time\"}}]}}, an item {{\"type\", \"equipment\", \"location_id\" or "
    "\"seller_id\" and \"price_copper\", \"points\"}} (" + POINTS_RULE + "), a creature (a kind that lives where the hero is) {{\"kind\", "
    "\"archetype\", \"group\", \"traits\", \"weakness\", \"terrains\"}} with no number (code makes them), a quest {{\"giver_id\", \"objective\", \"steps\", \"reward\"}}. Propose nothing when nothing "
    "should happen. gm_economic_event, only when CONTEXT has ECONOMY or LAND, starts one of its event_kinds at one of its places or regions "
    "(an id): {{\"kind\", \"place\", \"told\"}}; code sets how long it runs and what it does; a fire may name \"building_id\", a place id of that town where it starts. With LAND in CONTEXT its kind may also be flood "
    "or wildfire, at a region that LAND lists for it and nowhere else: code sets where it begins, how far it goes and what it does. DIRECTIONS are what the player would like to happen next, in their own words: a wish, never a "
    "rule. Answer one when the world allows, only through KINDS and only with what the hero knows, and mark each "
    "proposal that answers one with \"answers\": its id and \"fulfils\": true when that proposal completes it. For a "
    "direction you cannot answer now, add {{\"direction\": its id, \"could_not\": why, in a short plain sentence "
    "naming no secret}} to \"directions\" beside \"proposals\". PACING is where the story stands. Its reason is why you "
    "are asked: stall (the hero has stood still for idle_run turns: give them something to act on), scene_ended (they "
    "arrived somewhere), returned (they are back after time away) or directed (they gave a direction: answer it if the "
    "world allows). When breath is true the hero has just come through last_peak: propose no gm_complication and no "
    "gm_encounter, unless it answers a direction given since; word, an offer, people moving or a beat may come. wants is a lean, never a rule: pressure, something that "
    "presses on the quests in on; opportunity, an opening, since the hero has no quest under way. " + ECONOMY_RULE + CHRONICLE_RULE + WORLD_DATA_RULE + "\nPACING: {v0}\nCONTEXT: ",
)


def trigger(result: Mapping[str, Any], document: Mapping[str, Any]) -> str:
    """Why the game master is asked after this turn (one of ``REASONS``; "" when it is not): a scene ended (the hero
    arrived somewhere), a return after time away, a direction given, or a stall: the idle turn that brought their run
    to the world's threshold, or a further multiple of it. Read from the turn's own change, never the stored run: a
    housekeeping turn leaves the run where it stands, and must not ask again."""
    pipeline = _d(result.get("turn_pipeline"))
    rows = [_d(row) for row in _l(pipeline.get("changes"))]
    changes = [_s(row.get("type")) for row in rows]
    if pipeline.get("kind") == "world_tick":
        return "returned"
    if "direction_given" in changes:  # its words are in DIRECTIONS, as data, never in this line
        return DIRECTED
    if "location_changed" in changes:
        return "scene_ended"
    idle = next((int(row.get("idle_run") or 0) for row in reversed(rows) if _s(row.get("type")) == "direction_tracked"
                 and row.get("idle_run") is not None), 0)
    return "stall" if idle and idle % idle_turns(_d(_sections.simulation_state_of(document))) == 0 else ""


def _palette(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The world as the game master may use it: public canon only, its creatures sized to the hero."""
    world = _d(_sections.world_model_of(simulation))
    secrets = list(secrets_held(world.get("npcs")))
    level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)
    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))

    # Someone's own story: theirs to ask, at friend (party.md, 7). And what an old story opens, until it does.
    own = reserved(simulation) | quests_waiting(simulation)
    view = {
        "people": {npc_id: {**{key: _d(row).get(key) for key in ("name", "role", "location_id", "pronouns") if key != "pronouns" or _d(row).get(key)},
                            "goals": text_goals(simulation, _s(npc_id), _d(row).get("goals"))
                            if _d(row).get("goals") is not None else None}
                   for npc_id, row in _d(world.get("npcs")).items()},
        "beats": [{"npc_id": npc_id, "goal_id": _s(goal.get("goal_id")), "goal": _s(goal.get("summary")),
                   "next": _s(next_beat(simulation, npc_id, goal).get("id"))}
                  for npc_id, goal in goals(simulation)
                  if goal.get("hidden") is not True and next_beat(simulation, npc_id, goal)],  # a story's opposition is its own
        "places": {place_id: place_read(simulation, place_id, row, ("name", "description", "region_name"))
                   for place_id, row in open_places(world).items()},
        "quests": {quest_id: {key: _d(row).get(key) for key in ("title", "objective", "giver_id")}
                   for quest_id, row in _d(world.get("quests")).items() if quest_id not in own},
        "creatures": {creature_id: {"name": _s(_d(row).get("name")), "level": _d(row).get("level")}
                      for creature_id, row in creatures.items()
                      if not _d(row).get("boss") and encounter_fits(simulation, [_d(row)], level)},
    }
    if currency.units(world) != currency.MEDIEVAL:  # its text says the world's money; its numbers stay in copper
        view["money"] = (f"{currency.told(world)}. Every price and sum in a field counts units worth 1, whatever the field is "
                         "called; no text names any other coin for money.")
    return for_the_model(view, secrets)


def _state(document: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.rules.direction import protected
    from app.apps.rpg.rules.dialogue.scene import part_of_day
    from app.apps.rpg.rules.routines import clock, companions

    simulation = _d(_sections.simulation_state_of(document))
    turns = _sections.played_turns_of(document)
    quests = [_d(row) for row in _l(_d(_sections.quest_state_of(simulation)).get("quests"))]
    minute = clock(simulation)
    return {
        "now": f"{minute % 1440 // 60:02d}:{minute % 60:02d}, {part_of_day(minute)}",
        # Who the hero is (their name, pronouns and the player's own backstory, Q-61), and where they stand now.
        "hero": {**_sections.hero_of(document), "level": _d(_sections.player_state_of(simulation)).get("level"),
                 "at": hero_location(simulation), "companions": companions(simulation)},
        "present": present_now(simulation)[1],
        # A story quest by its title and current stage only (dynamic-quests.md, 4).
        "quests": [{"id": _s(row.get("quest_id") or row.get("id")), "title": row.get("title"), "status": row.get("status"),
                    "objective": row.get("objective")} for row in quests
                   # set aside by the player, or not yet offered: not the game master's to steer (Q-19)
                   if _s(row.get("status")) not in {"inactive", "held"} and row.get("archived") is not True],
        # Which of them the hero knows, and the line of one a later fact may come of (delayed-consequences.md, 6).
        "facts": {fact: {"value": row.get("value"), "hero_knows": facts_book.known_as_it_is(row),
                         **({"line": line} if (line := later_game_master.cause(simulation, fact))
                            and not names_a_secret_here(simulation, line) else {})}
                  for fact, row in world_facts(simulation).items() if not fact.startswith("waived:")},
        # Its own only, never what the world's author left waiting.
        "waiting": [{**{key: row.get(key) for key in ("fact", "value", "told", "told_at")},
                     "in_days": max(0, int(row.get("due") or 0) - today(simulation))}
                    for _, row in later_game_master.waiting(simulation)],
        "turns_without_event": stall(simulation, turns),
        "events_left": events_left(simulation),
        "wishes": wishes(simulation),
        "protected": sorted(protected(simulation) | moves.kept(simulation, "game_master")),
    }


def _guide(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The author's notes for the game master, as a model may read them: an author's notes may hold secrets."""
    world = _d(_sections.world_model_of(simulation))
    return _d(for_the_model(_d(world.get("gm_guide")), list(secrets_held(world.get("npcs")))))


def _economy(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The economy in the hero's region, as facts (``economy.story.facts``); {} for a campaign that keeps none."""
    told = facts(simulation)
    if not told:
        return {}
    regions = sorted({_s(_d(row).get("region")) for row in _d(market_trade.model_of(simulation).get("settlements")).values()
                      if _s(_d(row).get("region"))})
    return {**told, "event_kinds": sorted(set(events.KINDS) - set(events.OF_NATURE)), "regions": regions, **_outbreaks(simulation)}


def _land(simulation: Mapping[str, Any]) -> dict[str, list[str]]:
    """The regions where a flood or a wildfire could begin tomorrow, by kind (living-nature.md, 4.5)."""
    return regions_for(simulation)


def _outbreaks(simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The outbreaks where the hero is and in the towns of that region, and how bad each is (1 to 5), as data
    (disease-and-medicine.md, section 9); no key for none."""
    from app.apps.rpg.rules.economy.market_trade import model_of
    from app.apps.rpg.rules.health.outbreaks import running
    from app.apps.rpg.rules.routines import clock

    region, towns = region_here(simulation), _d(model_of(simulation).get("settlements"))
    here = [{"place": _s(row.get("settlement")), "kind": _s(row.get("kind")), "severity": int(row.get("severity") or 0)}
            for row in running(simulation, clock(simulation) // DAY).values()
            if not region or _s(_d(towns.get(_s(row.get("settlement")))).get("region")) in {"", region}]
    return {"outbreaks": here} if here else {}


def _economic_event_wrong(simulation: Mapping[str, Any], payload: Mapping[str, Any]) -> str:
    """Why a proposed economic event names what the economy lacks ("" when it does not): its kind, its place."""
    places = _d(market_trade.model_of(simulation).get("settlements"))
    regions = {_s(_d(row).get("region")) for row in places.values()}
    if _s(payload.get("kind")) not in events.KINDS:
        return "no such economic event"
    if payload["kind"] in events.OF_NATURE:
        return "" if _s(payload.get("place")) in _land(simulation).get(payload["kind"], ()) else (
            f"no {payload['kind']} can begin there")
    if not market_trade.active(simulation):
        return "this campaign keeps no economy"
    if _s(payload.get("place")) not in {*places, *regions, events.WORLD}:
        return "no such place in the economy"
    return ""


def _reply(raw: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", _s(raw), flags=re.DOTALL)
    try:
        return _d(json.loads(match.group(0)) if match else {})
    except json.JSONDecodeError:
        return {}


def _parse(raw: str) -> list[dict[str, Any]]:
    return [_d(row) for row in _l(_reply(raw).get("proposals"))][:MAX_PROPOSALS]


def _could_not(raw: str) -> dict[str, str]:
    """The directions the game master said it cannot answer now, and why."""
    return {_s(_d(row).get("direction")): _s(_d(row).get("could_not"))[:300]
            for row in _l(_reply(raw).get("directions")) if _s(_d(row).get("direction"))}


def _answers(row: Mapping[str, Any]) -> tuple[str, bool]:
    """Which direction a proposal answers, and whether it fulfils it: ``answers`` as its id, or (as models also write
    it) as ``{"id", "fulfils"}``."""
    answers = row.get("answers")
    if isinstance(answers, Mapping):
        return _s(answers.get("id") or answers.get("direction")), row.get("fulfils") is True or answers.get("fulfils") is True
    return _s(answers), row.get("fulfils") is True


def _kinds(simulation: Mapping[str, Any]) -> list[str]:
    """The kinds the game master may propose here: no encounter where people live (``encounters.fold_encounter``),
    no economic event in a campaign that keeps no economy (``events.fold_event``), unless the land could bring one."""
    return [kind for kind in KINDS if (kind != "gm_encounter" or routines.is_wild(simulation))
            and (kind != "gm_economic_event" or market_trade.active(simulation) or bool(_land(simulation)))]


def checked(document: Mapping[str, Any], rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """The proposals that pass code's checks before they are stored, and why the others did not: a kind the record
    folds in, ids that exist, no secret named in any of its text, no protected person moved, and a fact for a later
    day as ``rules/later_game_master.py`` allows it."""
    from app.apps.rpg.rules.direction import protected

    simulation = _d(_sections.simulation_state_of(document))
    world = _d(_sections.world_model_of(simulation))
    secrets = list(secrets_held(world.get("npcs")))
    creatures = _d(_d(_sections.campaign_mechanics_of(simulation)).get("creatures"))
    ids = {"npc_id": set(_d(world.get("npcs"))), "location_id": set(_d(world.get("locations"))),
           "quest_id": set(_d(world.get("quests"))), "creature_id": set(creatures)}
    kinds = _kinds(simulation)
    kept, dropped = [], []
    for row in rows:
        kind, reason = _s(row.get("kind")), _s(row.get("reason"))[:500]
        # Which direction a proposal answers is the call's to say (``answers``), never the payload's (Q-49).
        payload = {key: value for key, value in _d(row.get("payload")).items() if key != "direction"}
        missing = [key for key, known in ids.items() if key in payload and _s(payload[key]) not in known]
        texts = [reason, *(str(value) for value in payload.values() if isinstance(value, str))]
        why = ("no kind the record folds in" if kind not in KINDS else
               "the world's creatures are met where no one lives" if kind not in kinds else
               f"no such {missing[0].removesuffix('_id')}" if missing else
               "it names a secret" if any(text and names_a_secret(text, secrets) for text in texts) else
               "a protected person moves only with the hero"
               if kind == "gm_move_person" and _s(payload.get("npc_id")) in protected(simulation) else
               stays if kind == "gm_move_person"
               and (stays := moves.refused(simulation, _s(payload.get("npc_id")), "game_master")) else
               _economic_event_wrong(simulation, payload) if kind == "gm_economic_event" else
               later_game_master.wrong(simulation, payload)
               if kind == "gm_fact" and later_game_master.is_later(payload) else "")
        if why:
            dropped.append(f"{kind}: {why}")
            continue
        answers, fulfils = _answers(row)
        kept.append({"kind": kind, "payload": payload, "reason": reason, "answers": answers, "fulfils": fulfils})
    return kept, dropped


def _answer_pending(outcomes: list[dict[str, Any]]) -> set[str]:
    """The directions a pending ``gm_direction`` names events for (its ``answered_by``)."""
    return {_s(_d(row.get("payload")).get("direction_id")) for row in outcomes
            if _d(row.get("payload")).get("answered_by")}


def _direction_outcomes(document: Mapping[str, Any], session_id: str, revision: int, directions: list[dict[str, Any]],
                        kept: list[dict[str, Any]], asked: list[dict[str, Any]], could_not: Mapping[str, str], *,
                        directed: bool) -> list[Proposal]:
    """For each standing direction the call answered or turned down, what came of it (``gm_direction``, folded after
    the proposals it names): the kept proposals answering it, whether one fulfils it, or why it could not be answered.
    A direction the call left alone gets nothing, unless the call was made for it (the player's newest)."""
    secrets = list(secrets_held(_d(_sections.world_model_of(_sections.simulation_state_of(document))).get("npcs")))
    newest = _s(directions[-1].get("id")) if directions and directed else ""
    outcomes: list[Proposal] = []
    for row in directions:
        direction_id = _s(row.get("id"))
        answering = [index for index, proposal in enumerate(kept) if proposal["answers"] == direction_id]
        payload: dict[str, Any] = {"direction_id": direction_id, "text": _s(row.get("text"))}
        if answering:
            payload["answered_by"] = [f"gm:{session_id}:{revision}:{index}" for index in answering]
            payload["fulfilled_by"] = [f"gm:{session_id}:{revision}:{index}" for index in answering
                                       if kept[index]["fulfils"]]
        elif any(_answers(proposal)[0] == direction_id for proposal in asked):
            payload["could_not"] = "what the game master planned for it could not happen"
        elif direction_id in could_not or (direction_id == newest and _s(row.get("status")) == "waiting"):
            payload["could_not"] = without_secrets(could_not.get(direction_id, ""), secrets).strip()  # none told
        else:
            continue
        outcomes.append(Proposal(proposal_id=f"gm:{session_id}:{revision}:{direction_id}", kind="gm_direction",
                                 source="game_master", after_revision=revision, reason="the player's direction",
                                 payload=payload))
    return outcomes


def reply_tokens(standing_directions: int) -> int:
    """How long the reply may be: room for its proposals, and past three directions for a line on each (Q-1129)."""
    return 600 + 60 * max(0, standing_directions - 3)


@model_call("gm_direction")
def direct(session_id: str, document: Mapping[str, Any], why: str, *, revision: int) -> dict[str, Any]:
    """Ask the game master, check what it proposes, and store what passes as proposals for the next turn."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.foundation.persistence.rpg_proposal_repository import (pending_proposals_of_kind,
                                                                             record_proposals)

    gateway = build_app_llm_gateway()
    if gateway is None:
        return {"proposed": 0, "dropped": [], "reason": "no model"}
    simulation = _d(_sections.simulation_state_of(document))
    if why == "stall" and not _d(_sections.direction_of(simulation)).get("idle_run"):
        return {"proposed": 0, "dropped": [], "reason": "play moved on"}  # the job waited, and the hero did something

    level = int(_d(_sections.player_state_of(simulation)).get("level") or 1)

    directions = standing(simulation)
    if not directions and not events_left(simulation):  # whatever it proposed would be dropped at the next turn
        return {"proposed": 0, "dropped": [], "reason": "the day's events are spent"}
    context: dict[str, Any] = {"KINDS": _kinds(simulation), "WORLD": _palette(simulation), "STATE": _state(document),
               "BUDGETS": budget(simulation, level).model_dump(mode="json"),
               "GUIDE": _guide(simulation)}
    economy = _economy(simulation)
    if economy:  # the world's trade as it stands (world-economy.md, 17)
        context["ECONOMY"] = economy
    land = _land(simulation)
    if land:  # where the weather would let a flood or a wildfire begin (living-nature.md, 4.5)
        context["LAND"] = land
    if directions:  # the player's words, as data (game-master-directions.md)
        context["DIRECTIONS"] = [{"id": _s(row.get("id")), "text": _s(row.get("text"))} for row in directions]
    context = with_chronicle(context, document)  # what has happened lately (living-world.md, 6, Q-461)
    # A job queued before the reasons were a closed set carries a sentence: it is read as a scene's end.
    paced = json.dumps(pacing(document, why if why in REASONS else "scene_ended"), ensure_ascii=False)
    prompt = world_prompt(_PROMPT, context, names={"v0": "PACING"}, v0=paced)
    try:
        raw = gateway.generate(prompt, timeout_s=DIRECTION_TIMEOUT_SECONDS,
                               provider_options={"temperature": 0.7, "max_tokens": reply_tokens(len(directions))})
    except Exception:
        logger.warning("rpg_game_master_direction_failed session=%s", session_id, exc_info=True)
        return {"proposed": 0, "dropped": [], "reason": "the model failed"}
    rows = _parse(_s(raw))
    kept, dropped = checked(document, rows)
    reply = _reply(_s(raw))
    attach_kept(kept, dropped, read=any(isinstance(reply.get(key), list) for key in ("proposals", "directions")))
    # Only a direction not yet taken up frees what answers it from the day's limit (Q-49, ``direction.awaits``).
    # One answer at a time: a direction with an answer waiting to fold is not freed again, so calls made while it
    # waits cannot stack up events the day does not count.
    ids = {_s(row.get("id")) for row in directions if _s(row.get("status")) != "taken_up"} - _answer_pending(
        pending_proposals_of_kind(session_id, "gm_direction"))
    proposals = [Proposal(proposal_id=f"gm:{session_id}:{revision}:{index}", kind=row["kind"], source="game_master",
                          after_revision=revision, reason=row["reason"],
                          # one answering a direction says so, for the day's limit (Q-49)
                          payload={**row["payload"], **({"direction": row["answers"]} if row["answers"] in ids else {})})
                 for index, row in enumerate(kept)]
    proposals += _direction_outcomes(document, session_id, revision, directions, kept, rows, _could_not(_s(raw)),
                                     directed=why == DIRECTED)
    stored = record_proposals(session_id, proposals) if proposals else 0
    if dropped:
        logger.info("rpg_game_master_dropped session=%s dropped=%s", session_id, dropped)
    return {"proposed": stored, "dropped": dropped, "reason": why}


__all__ = ["KINDS", "REASONS", "checked", "direct", "trigger"]

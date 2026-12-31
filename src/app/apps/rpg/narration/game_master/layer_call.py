"""The game master's writer of deeper questions (docs/rpg/design/deep-quests.md, 5): off the turn's path.

A job asks the app's default model (Q-835) for the layer under a quest's loose end (``write_layer``), or for a story
told as a first question with more under it (``write_first``, Q-819). The prompt holds the quest so far, a few people,
places and groups with everything on record about them, each fact by its own id, and never a secret but one the quest's
author let it use. What comes back is read by the rules (``rules/quest/written.py``), and then by a second, small call
that asks the two things no rule can: does a line about somebody contradict their record, and do the clues to each part
of the answer give a reason to believe it. Three tries, each told why the one before was refused. What passes is stored as a proposal, which
the next turn's fold reads again; what doesn't is a day's failed try. Nothing here writes the campaign.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.model_records import attach_outcome, model_call
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.quest_layers import MOST_LAYERS
from app.apps.rpg.narration.game_master.direction_call import _state
from app.apps.rpg.narration.game_master.story_call import (
    _HERO_RULE,
    STORY_MAX_TOKENS,
    STORY_TIMEOUT_SECONDS,
    _lead_view,
    _parse,
    _record,
    _weaving,
)
from app.apps.rpg.narration.world_data import RULE as WORLD_DATA_RULE, world_prompt
from app.apps.rpg.rules.arc.growth import woven_thread
from app.apps.rpg.rules.budgets import budget
from app.apps.rpg.rules.quest import layers as L, record as R, written as W
from app.apps.rpg.rules.quest.writing import blank_quest, jobs_wanted, read, read_first
from app.apps.rpg.rules.quest.written import allowed_secrets
from app.prompts import prompt_template

logger = logging.getLogger(__name__)
TRIES = 3  # each told why the one before was refused: most first drafts miss one of the rules
JUDGE_TIMEOUT_SECONDS = 60.0
JUDGE_MAX_TOKENS = 1200

_SHAPE = (
    "{{\"question\": \"Why does the miller lock an empty loft?\", \"about\": \"the locked loft, as somebody would name "
    "it asking\", \"answer\": \"the whole answer, in one to three sentences\", \"parts\": {{\"A\": \"one thing that is "
    "true\", \"B\": \"another\"}}, \"scope\": \"local\", \"keeper\": \"id or key of whoever holds the answer\", "
    "\"rests_on\": [\"fact id\", \"fact id\"], "
    "\"people\": [{{\"key\": \"weigher\", \"name\": \"...\", \"pronouns\": \"she/her\", \"description\": \"...\", \"role\": \"weigher\", "
    "\"location_id\": \"place id or key\", \"schedule\": [{{\"from_hour\": 6, \"to_hour\": 18, \"location_id\": \"place "
    "id or key\", \"activity\": \"...\"}}], \"profile\": {{\"bio\": \"two to four sentences\", \"temperament\": "
    "{{\"warmth\": 2, \"caution\": 4, \"greed\": 3, \"candour\": 2, \"temper\": 3}}, \"interests\": [\"...\"], "
    "\"values\": [\"...\"], \"manner\": \"how they talk\", \"wants\": \"one line\", \"shields\": []}}}}], "
    "\"places\": [{{\"key\": \"loft\", \"name\": \"...\", \"description\": \"...\", \"roads\": [{{\"to\": \"place id\", "
    "\"travel_time\": \"20 minutes\"}}]}}], "
    "\"spots\": [{{\"key\": \"flour-bin\", \"name\": \"a flour bin\", \"at\": \"place id or key\", \"owner\": \"person id "
    "or key\", \"difficulty\": 11}}], "
    "\"new_lines\": [{{\"about\": \"person id\", \"line\": \"She weighed the last load alone.\", \"kind\": \"did\", "
    "\"days_ago\": 9}}], "
    "\"clues\": [{{\"key\": \"tally\", \"line\": \"Chalk marks inside the lid: eleven sacks in, fourteen out.\", "
    "\"sources\": [{{\"spot\": \"flour-bin\"}}], \"thing\": {{\"name\": \"bin lid\", \"description\": \"...\"}}, "
    "\"proof\": true, \"shows\": {{\"A\": \"why this shows part A\"}}}}, "
    "{{\"key\": \"night-carts\", \"line\": \"Two carts, no lanterns. The dog knew them.\", \"topics\": [\"carts\", "
    "\"loft\"], \"sources\": [{{\"who\": \"person id or key\", \"shares\": \"when_trusted\", \"trust\": 20}}], "
    "\"shows\": {{\"B\": \"...\"}}}}, "
    "{{\"key\": \"tenth-sack\", \"line\": \"...\", \"topics\": [\"sacks\"], \"sources\": [{{\"who\": \"person id or key\", "
    "\"shares\": \"for_price\", \"price\": 3}}], \"shows\": {{\"A\": \"...\"}}}}, "
    "{{\"key\": \"what-she-said\", \"sources\": [{{\"known\": \"id from KNOWN\"}}], \"shows\": {{\"A\": \"...\"}}}}], "
    "\"endings\": [{{\"key\": \"tell\", \"label\": \"Tell the reeve about the loft\", \"told\": \"what the hero sees "
    "come of it\", \"changed\": \"what is different now, one line\", \"serves_giver\": true, \"pays\": \"full\", "
    "\"needs\": {{\"here\": [\"person id\"], \"show\": [\"tally\"]}}, \"effects\": [{{\"regard\": {{\"who\": \"weigher\", "
    "\"delta\": -15}}}}, {{\"learns\": {{\"who\": \"person id\", \"line\": \"what they know now\", \"topics\": "
    "[\"loft\"]}}}}]}}, {{\"key\": \"swear\", \"label\": \"Swear you saw nothing\", \"told\": \"...\", \"changed\": "
    "\"...\", \"serves_giver\": false, \"pays\": \"none\", \"needs\": {{\"here\": [\"weigher\"]}}, \"check\": "
    "{{\"kind\": \"deceive\", \"target\": \"person id or key\"}}, \"failure\": {{\"as\": \"shut\", \"told\": \"...\", "
    "\"effects\": []}}, \"effects\": [{{\"remembers\": {{\"who\": \"weigher\", \"line\": \"Kept quiet for me.\"}}}}]}}], "
    "\"let_lie\": {{\"line\": \"You leave the loft locked.\"}}, "
    "\"loose_end\": {{\"line\": \"Three sacks, and nobody has gone hungry.\", \"about\": [\"weigher\"], \"at\": [\"place "
    "id\"], \"because\": \"one private line: where the three sacks go\"}}, "
    "\"minds\": {{\"npc\": \"weigher\", \"aside\": \"what people notice of them when the hero asks\", \"moves\": "
    "[{{\"do\": \"offer\", \"line\": \"...\", \"price\": 4}}]}}}}"
)
_TRUTH = (
    "THE ANSWER. A question worth asking twice, whose answer changes what the hero made of what they already know: not "
    "a name they were missing, not a bigger villain behind the last one, and not only a motive for what they knew. The "
    "test: with this answer, would the hero look back at what they did about the last one and see it differently? If "
    "not, look further. Prefer a reason to a culprit: somebody "
    "had cause, and it cost them something. It is split into parts (A, B, and C or D only if it can't be told without), "
    "each ONE plain claim of at most a dozen words, with no 'because', 'so' or 'and' joining two: what a clue can't "
    "bear out by itself is two parts, or leaves the answer. The parts together are the answer, and nothing in it is left "
    "out of them. It rests on facts of the records "
    "that are there already: list the facts' own ids in rests_on, two or more (a person's or place's id is no fact), "
    "and let it explain them. "
)
_CLUES = (
    "CLUES: 3 to 5. A clue is what somebody saw, said, kept or left behind, never the conclusion: from it a careful "
    "reader works the part out, and its line doesn't say it: neither the part in other words, nor something that has no bearing "
    "on it. shows names each part it helps with, and why, in a line "
    "nobody will read out. Every part is shown by at least two clues, from two different people, spots or places, so "
    "that with any one person dead or any one spot gone the hero can still answer: write the parts first, then two "
    "clues for each, and count them before you reply. Two or three parts and four or five clues is usual. A clue comes from somebody (who, with shares: freely, "
    "when_trusted with trust 5 to 60, for_price with price, a number no higher than ROOM's, or never), from a spot "
    "searched (spot: the key of one you list in spots, or "
    "an unsearched one's id), from a place looked at (place), or from what the hero knows already (known: an id from "
    "KNOWN; no line, it is told word for word; at most two, and never enough alone). A line of somebody's is in their "
    "own voice, and is theirs to know. topics are the words the hero would ask with. A clue with proof is a thing, or "
    "somebody who will say it again. No one person brings word of everything, and no one paper explains it. "
)
_ENDINGS = (
    "ENDINGS: 2 to 4, what the hero may do with the answer. Two decent people would choose differently, and whichever "
    "they choose, somebody who didn't deserve it is worse off: told or changed says who, and an effect shows it. Not one "
    "dutiful ending with a cowardly one beside it, and not the round of report it, confront them and keep quiet: things "
    "only this answer makes possible. Each has a label (what the hero does), told (what they see come of it, one or two sentences, nothing "
    "explained), changed (what is different now), serves_giver, pays (full, experience or none), what it needs (people: "
    "alive; here: present; things: clue keys that give a thing; show: clue keys with proof), and 1 to 4 effects: regard "
    "(who, delta up to 20 either way), learns, remembers, forgets, standing (a group you were given, delta) or moves "
    "(who, to, activity). A told line, a changed line, the question, the premise and the stakes call the hero \"you\", never by name or "
    "as \"the hero\": the player reads them among lines that do. An ending that hangs on a check is tried once, and has a failure (as: shut or settled). "
)
_RULES = (
    "WHO THERE IS. RECORDS holds everybody and everywhere you may use, with all there is on record about them, each "
    "fact by its id. Anybody else of the world's doesn't exist for you: don't name them. Where a record says "
    "keeps_something, there is something about them you aren't told: leave them (LEAVE_OUT has their names) out of the answer, its parts "
    "and the loose end; they may still bring word, or mind. New "
    "people and places are yours to bring in, as many as ROOM says, each with a name and a key, and a new person's five traits are whole numbers from 1 to 5, and their pronouns (she/her, he/him or they/them) are those your own text calls them by; the simplest answer is "
    "often about those already there. Anything you say about somebody there already that isn't on their record (a tie, "
    "where they were, what they did) goes in new_lines, one row for each person and no more: kind is tie (with other and tie), "
    "was_at (with place and days_ago), did (with days_ago) or is. Nowhere else do you say more about them "
    "than their record and that line. A new line never disagrees with the record: read it first. No new family, "
    "marriages or deaths for people there already. "
    "minds is somebody who doesn't want it looked into: at most 2 moves, each with the line they say with it: warn "
    "(whom: a person a clue comes from), offer (price, what they put on the table) or threaten; {{}} when nobody would mind. "
    "loose_end is what still doesn't add up when this question is answered, one line that says what is odd and not "
    "why, with whom or where to look; because is your own note for whoever writes on. It is null when the quest is "
    "done, and must be when ROOM says it is the last. "
    "The question, about, the loose end, minds, and the names, descriptions and bios of whoever is new are read before "
    "the answer is known: they never give any part of it away. A bio says who they are, not what they did here. "
    "Say things once and plainly; short sentences, no lore, in the manner of RECORDS and of what was found. "
)
_AGAIN = "PREVIOUS, when given, is your last draft and why it was refused: mend that, and keep what was right. "
_LAYER = prompt_template(
    "rpg.game_master.layer", "7",
    "You are the game master of a role-playing campaign. The hero is getting to the bottom of QUEST's last question, "
    "and when it is answered something still won't add up: LOOSE_END. Write what lies under it: the next question of "
    "the same quest, with its answer, the clues to it and what can be done about it. It must hold with everything the "
    "hero found out and did (QUEST), and must not take back an answer they earned: it says more about it. " + _TRUTH
    + "SECRETS_YOU_MAY_USE, when given, are the world's own, and its author allows them here; the answer may be one of "
    "them. THREAD, when given, is a longer story this quest belongs to: never decide its outcome. "
    + _CLUES + _ENDINGS + _RULES + _AGAIN
    + "Reply with JSON only, shaped as this example, whose words are not to be used: " + _SHAPE + ". " + WORLD_DATA_RULE
    + "\nCONTEXT: ",
)
_FIRST = prompt_template(
    "rpg.game_master.first_layer", "7",
    "You are the game master of a role-playing campaign. The hero's conversation gave a LEAD: write the quest it "
    "becomes, told as a question worth asking, with something under it. Not an errand: nobody asks for a thing to be "
    "fetched or a message to be carried. The one the lead is about asks it, or is why it is asked. " + _HERO_RULE
    + _TRUTH + _CLUES + _ENDINGS + _RULES + _AGAIN
    + "Reply with JSON only: {{\"title\": \"a title the world doesn't use yet\", \"premise\": \"what the hero is drawn "
    "into, one or two sentences\", \"stakes\": \"what it is to somebody if nobody finds out\", \"reward\": {{\"xp\": 50, "
    "\"coin\": 100}}, \"layer\": LAYER}}. The reward's numbers are within ROOM's. LAYER is shaped as this example, "
    "whose words are not to be used: " + _SHAPE + ". " + WORLD_DATA_RULE + "\nCONTEXT: ",
)
_JUDGE = prompt_template(
    "rpg.game_master.layer_judge", "2",
    "You check a draft for a role-playing game against what is on record. Two things only. "
    "1. LINES: each says something new about somebody, beside their whole record. Is there a fact on the record that "
    "the line can't be true with? Something the record merely doesn't mention is fine. "
    "2. PARTS: each part of the answer to QUESTION, with the clues said to point to it, and who says each or where it "
    "lies. Would a careful reader who found those clues, and knows the question, have a fair reason to believe the part, "
    "even if not proof? They needn't settle it, and no clue need do it alone. A part none of whose clues gives such a "
    "reason fails. A clue fails when it has no bearing on its part at all, or points against it, or is the part itself "
    "said over again; one that only comes near it, or uses a word of it, doesn't. "
    "Reply with JSON only: {{\"problems\": [{{\"where\": \"the line's, part's or clue's key\", \"why\": \"one "
    "sentence, and what would mend it\"}}]}}, "
    "with an empty list when there are none. " + WORLD_DATA_RULE + "\nCONTEXT: ",
)


def _quest_so_far(quest: Mapping[str, Any]) -> dict[str, Any]:
    """The quest as the hero has played it: what was asked, what they found and from whom, and what they did."""
    asked = []
    for layer in L.layers_of(quest):
        answered = layer.get("answered_at") is not None
        ending = next((row for row in L.endings_of(layer) if _s(row.get("id")) == _s(layer.get("settled_by"))), {})
        clues = L.clues_of(layer)
        asked.append({
            "id": f"quest/{_s(layer.get('id'))}", "question": layer.get("question"), "scope": layer.get("scope"),
            "answer": layer.get("answer"), "the_hero_knows_it": answered,
            "found": [{"line": clue.get("line"), "from": _s(clue.get("said_by") or clue.get("from")),
                       **({"but_it_is_false": True} if clue.get("false") is True else {})}
                      for clue in clues if L.found(clue)],
            "not_found_yet": [clue.get("line") for clue in clues if not L.found(clue) and clue.get("false") is not True],
            **({"done_about_it": _d(ending.get("failure")).get("told") if layer.get("settled_failed") else
                ending.get("told")} if ending else {})})
    return {key: value for key, value in {
        "title": quest.get("title"), "premise": quest.get("premise") or quest.get("description"),
        "giver": L.giver_of(quest), "asked": asked}.items() if value}


def _room(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> dict[str, Any]:
    """What the draft may still bring in, how far it may reach, and what it may cost, as ``written.check`` holds it."""
    layers = L.layers_of(quest)
    level = max(1, int(_d(_sections.player_state_of(simulation)).get("level") or 1))
    reward = budget(simulation, level).quest_reward

    def left(family: str, once: int, most: int) -> int:
        return max(0, min(once, most - sum(len(_l(_d(row.get("brought")).get(family))) for row in layers)))

    return {"new_people_at_most": left("people", W.NEW_PEOPLE, W.QUEST_PEOPLE),
            "new_places_at_most": left("places", W.NEW_PLACES, W.QUEST_PLACES),
            "scope_one_of": list(W.SCOPES[:W.furthest(quest) + 1]),
            "a_price_at_most": max(1, reward.copper.high // 10),
            "last_question_of_the_quest": len(layers) + 1 >= MOST_LAYERS,
            **({} if layers else {"reward": {"xp": reward.xp.model_dump(mode="json"),
                                              "coin": reward.copper.model_dump(mode="json")}})}


def _given(document: Mapping[str, Any], quest: Mapping[str, Any], chronicle: Sequence[Mapping[str, Any]]
           ) -> tuple[dict[str, Any], dict[str, Any]]:
    """(what of the world the writer is given; the records in it, by id)."""
    simulation = _d(_sections.simulation_state_of(document))
    allowed = allowed_secrets(simulation, quest)
    records = R.offered(simulation, quest, chronicle, allowed=allowed)
    return {"RECORDS": [{"id": record.id, "is": record.family, "name": record.name,
                         **({"keeps_something": True} if record.keeps_something else {}), "facts": dict(record.rows)}
                        for record in records.values()],
            "KNOWN": {key: {"text": row["text"], "from": row["from"]}
                      for key, row in R.known_facts(simulation, quest).items()},
            **({"LEAVE_OUT": kept} if (kept := [record.name for record in records.values() if record.keeps_something]) else {}),
            **({"SECRETS_YOU_MAY_USE": allowed} if allowed else {}), "ROOM": _room(simulation, quest)}, records


def layer_context(document: Mapping[str, Any], quest: Mapping[str, Any], chronicle: Sequence[Mapping[str, Any]] = ()
                  ) -> tuple[dict[str, Any], dict[str, Any]]:
    """What the writer of the layer under this quest's deepest one reads, and the records it was given."""
    simulation = _d(_sections.simulation_state_of(document))
    given, records = _given(document, quest, chronicle)
    end = _d(L.layers_of(quest)[-1].get("loose_end"))
    thread = _d(woven_thread(simulation, L.quest_id_of(quest)))
    weave = _d(_weaving(simulation, _s(thread.get("id"))).get("WEAVE")) if thread else {}
    return {"QUEST": _quest_so_far(quest),
            "LOOSE_END": {key: end[key] for key in ("line", "about", "at", "because") if end.get(key)},
            **({"THREAD": weave["THREAD"]} if weave else {}), **given}, records


def _whence(clue: Mapping[str, Any], raw: Mapping[str, Any], draft: Mapping[str, Any], records: Mapping[str, Any]) -> list[str]:
    """Who says a clue, or where it lies, by name: the same words mean another thing from another mouth."""
    named = {_s(row.get("key")): _s(row.get("name")) for family in ("people", "places", "spots")
             for row in map(_d, _l(draft.get(family)))}
    out = []
    for source, told in zip(map(_d, _l(clue.get("sources"))), map(_d, _l(raw.get("sources")))):
        key = _s(told.get("who") or told.get("spot") or told.get("place"))
        held = records.get(_s(source.get("id")))
        out.append(f"{source.get('kind')}: {held.name if held else named.get(key) or key}" if key
                   else f"known already, from {_s(source.get('from')) or 'before'}")
    return out


def judged(gateway: Any, layer: Mapping[str, Any], records: Mapping[str, Any], draft: Mapping[str, Any]) -> str:
    """Why the small call refuses a layer; "" when it finds nothing. One that can't be read is a refusal too."""
    lines = [{"key": f"line-{number}", "about": records[row["about"]].name, "line": row["line"],
              "record": [text for _, text in records[row["about"]].rows]}
             for number, row in enumerate(map(_d, _l(layer.get("new_lines"))), start=1)]
    # The rules read its clues in the order it gave them, so each stands beside the row it was made from.
    clues = list(zip(L.clues_of(layer), map(_d, _l(draft.get("clues")))))
    parts = [{"key": part, "part": text, "clues": [
        {"key": clue["id"], "line": clue["line"], "from": _whence(clue, raw, draft, records),
         **({"thing": f"{_s(thing.get('name'))}: {_s(thing.get('description'))}"} if (thing := _d(clue.get("gives"))) else {}),
         "because": _d(clue["shows"])[part]} for clue, raw in clues if part in _d(clue.get("shows"))]}
             for part, text in _d(layer.get("parts")).items()]
    prompt = world_prompt(_JUDGE, {"QUESTION": layer.get("question"), "LINES": lines, "PARTS": parts})
    try:
        raw = _parse(_s(gateway.generate(prompt, timeout_s=JUDGE_TIMEOUT_SECONDS,
                                         provider_options={"temperature": 0.0, "max_tokens": JUDGE_MAX_TOKENS})))
    except Exception:
        logger.warning("rpg_game_master_layer_judge_failed", exc_info=True)
        return "it couldn't be checked"
    if not isinstance(raw.get("problems"), list):
        return "it couldn't be checked"
    return "; ".join(f"{_s(row.get('where'))}: {_s(row.get('why'))}" for row in map(_d, raw["problems"])
                     if _s(row.get("why")))[:900]


def written(gateway: Any, template: Any, context: Mapping[str, Any], records: Mapping[str, Any],
            read: Callable[[dict[str, Any]], tuple[dict[str, Any], str]]) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """(a draft both the rules and the judge took, or {}; the layer it makes; why each refused try was). ``read``
    answers (the layer, why not)."""
    previous: dict[str, Any] = {}
    refusals: list[str] = []
    for _ in range(TRIES):
        prompt = world_prompt(template, {**context, **({"PREVIOUS": previous} if previous else {})})
        try:
            draft = _parse(_s(gateway.generate(prompt, timeout_s=STORY_TIMEOUT_SECONDS,
                                               provider_options={"temperature": 0.8, "max_tokens": STORY_MAX_TOKENS})))
        except Exception:
            logger.warning("rpg_game_master_layer_failed", exc_info=True)
            return {}, {}, [*refusals, "the model failed"]
        layer, why = read(draft) if draft else ({}, "it was no JSON object")
        why = why or judged(gateway, layer, records, _d(draft.get("layer")) or draft)
        attach_outcome("malformed" if not draft else "refused" if why else "accepted")
        if not why:
            return draft, layer, refusals
        refusals.append(why)
        previous = {"draft": draft, "refused_because": why}
    return {}, {}, refusals


def _kept(draft: Mapping[str, Any], layer: Mapping[str, Any], records: Mapping[str, Any]) -> dict[str, Any]:
    """The draft as it is kept: with whom it was written from, and how what it rests on read. What the hero knows
    already is kept by its id alone, since a waiting draft's lines are told to nobody."""
    clues = [{key: value for key, value in clue.items() if key not in {"line", "log"}}
             if any(_d(source).get("known") for source in _l(clue.get("sources"))) else clue
             for clue in map(_d, _l(draft.get("clues")))]
    return {**draft, "clues": clues, "offered": list(records), "rests_on": list(_l(layer.get("rests_on")))}


@model_call("gm_layer")
def write_layer(session_id: str, document: Mapping[str, Any], quest_id: str, revision: int = 0) -> dict[str, Any]:
    """Ask for the layer a quest waits for and store it as a ``gm_layer`` proposal, or the day's try as failed."""
    from app.apps.rpg.foundation.llm_app_gateway import build_app_llm_gateway
    from app.apps.rpg.narration.game_master.chronicle_digest import on_line

    simulation = _d(_sections.simulation_state_of(document))
    wants = next((row for row in jobs_wanted(simulation) if row[0] == quest_id), None)
    if wants is None:
        return {"proposed": 0, "dropped": [], "reason": "no question waits"}
    under, quest = wants[1], L.quest_named(simulation, quest_id)
    gateway, refusals = build_app_llm_gateway(), ["no model"]
    draft: dict[str, Any] = {}
    if gateway is not None:
        chronicle = on_line(document)
        context, records = layer_context(document, quest, chronicle)

        def reading(raw: dict[str, Any]) -> tuple[dict[str, Any], str]:
            raw.pop("offered", None)  # ours to say
            _, layer, why = read(document, quest, raw, chronicle)
            return layer, why

        draft, layer, refusals = written(gateway, _LAYER, context, records, reading)
        draft = _kept(draft, layer, records) if draft else {}
    why = "" if draft else refusals[-1]
    payload = {"quest_id": quest_id, "under": under, **({"draft": draft} if draft else {"failed": True, "reason": why[:600]})}
    stored = _record(session_id, document, f"layer:{session_id}:{quest_id}:{under}:{revision}", "gm_layer", payload,
                     "a deeper question" if draft else f"no deeper question: {why}")
    return {"proposed": stored, "dropped": [] if draft else refusals, "reason": f"layer:{quest_id}:{under}" if draft else why}


def write_first(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any], gateway: Any, weave: str = "") -> dict[str, Any]:
    """A lead's story as a first question with more under it, or {}: ``story_call.write_story`` stores it."""
    from app.apps.rpg.narration.game_master.chronicle_digest import on_line

    simulation = _d(_sections.simulation_state_of(document))
    quest, chronicle = blank_quest(document, lead_id, lead), on_line(document)
    given, records = _given(document, quest, chronicle)
    context = {"LEAD": _lead_view(simulation, lead), "STATE": {"hero": _d(_state(document)).get("hero")},
               **_weaving(simulation, weave), **given}

    def reading(raw: dict[str, Any]) -> tuple[dict[str, Any], str]:
        draft = _d(raw.get("layer"))
        draft.pop("offered", None)
        _, layer, why = read(document, quest, draft, chronicle)
        return layer, why or read_first(document, lead_id, lead, {**raw, "layer": _kept(draft, layer, records)})[1]

    package, layer, _ = written(gateway, _FIRST, context, records, reading)
    return {**package, "layer": _kept(_d(package.get("layer")), layer, records)} if package else {}


__all__ = ["judged", "layer_context", "write_first", "write_layer", "written"]

"""When a quest's next layer is written, and when it joins the quest (docs/rpg/design/deep-quests.md, section 5). Pure.

A layer is written one ahead: ``asking`` asks for it once the hero has found the first clue of the deepest question,
so it is there when they follow the loose end. The job (``narration/game_master/layer_call.py``) writes a draft, which
waits on the quest's row, told to nobody (``fold_layer``); it enters the world whole on the turn its question opens,
after ``written.check`` has read it again (``opening``), or is dropped and asked for anew. ``first`` makes a story the
hero's talk gave rise to in the same way: one question, with more under it.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import LayerAdded, LayerWriting, LeadUsed, QuestAdded, StateChange
from app.apps.rpg.foundation.state.proposals import Folded
from app.apps.rpg.foundation.state.quest_layers import TAKEN, loose_state, writing_under
from app.apps.rpg.rules.consequences import names_a_secret_here
from app.apps.rpg.rules.direction import allows, counted
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest.deeper import kept_short, may_write, written_here
from app.apps.rpg.rules.quest.story_package import MINUTES_PER_DAY, _lead_quest_id, Refused, _reward, text_of
from app.apps.rpg.rules.quest.written import check
from app.apps.rpg.rules.secrets import names_a_secret

_UNREADABLE = (TypeError, ValueError, ArithmeticError, KeyError, AttributeError)  # a draft no rule can read


def _day(simulation: Mapping[str, Any]) -> int:
    from app.apps.rpg.rules.routines import clock

    return clock(simulation) // MINUTES_PER_DAY


def _deepest(quest: Mapping[str, Any]) -> dict[str, Any]:
    layers = L.layers_of(quest)
    return layers[-1] if layers else {}


def wanted(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> bool:
    """Whether the layer under this quest's deepest one should be written now."""
    layer = _deepest(quest)
    if kept_short(simulation):  # nobody is shown a loose end, so nothing is written under one
        return False
    if not layer or not may_write(simulation, quest, layer) or not _s(_d(layer.get("loose_end")).get("line")):
        return False
    kept, taken = writing_under(quest, _s(layer.get("id"))), loose_state(layer) == TAKEN
    if kept.get("draft") or _day(simulation) in _l(kept.get("days")):
        return False
    return (taken or _s(quest.get("status")) == "active") and any(L.found(clue) for clue in L.clues_of(layer))


def asking(simulation: Mapping[str, Any], revision: int) -> list[StateChange]:
    """The layers to write from here on, each asked for once: again only on a later day, for a job that never came
    back."""
    if not written_here(simulation):
        return []
    today = _day(simulation)
    made: list[StateChange] = []
    for quest in L.layered_quests(simulation):
        under = _s(_deepest(quest).get("id"))
        asked = _d(writing_under(quest, under).get("asked"))
        if wanted(simulation, quest) and not (asked and int(asked.get("day") or 0) >= today):
            made.append(LayerWriting(quest_id=L.quest_id_of(quest), under=under, state="asked", day=today, revision=revision))
    return made


def jobs_wanted(simulation: Mapping[str, Any]) -> list[tuple[str, str, int]]:
    """(quest, the layer above, the revision it was asked at) of each layer asked for and not come yet."""
    out = []
    for quest in L.layered_quests(simulation):
        under = _s(_deepest(quest).get("id"))
        asked = _d(writing_under(quest, under).get("asked"))
        if asked and wanted(simulation, quest):
            out.append((L.quest_id_of(quest), under, int(asked.get("revision") or 0)))
    return out


def read(document: Mapping[str, Any], quest: Mapping[str, Any], draft: Mapping[str, Any],
         chronicle: Sequence[Mapping[str, Any]] = ()) -> tuple[list[StateChange], dict[str, Any], str]:
    """(the draft's changes, the layer they add, "") or ([], {}, why it can't be played)."""
    try:
        return *check(document, quest, draft, chronicle), ""
    except Refused as exc:
        return [], {}, str(exc)[:600]
    except _UNREADABLE as exc:
        return [], {}, f"unreadable: {type(exc).__name__}"


def fold_layer(document: Mapping[str, Any], payload: Mapping[str, Any]):
    """A layer the job wrote (``gm_layer``), kept until its question opens; one it couldn't write, or that no longer
    fits, is a day's failed try."""
    from app.apps.rpg.foundation.state.proposals import refused

    simulation = _d(_sections.simulation_state_of(document))
    quest = L.quest_named(simulation, _s(payload.get("quest_id")))
    if not quest or _s(_deepest(quest).get("id")) != _s(payload.get("under")) or not wanted(simulation, quest):
        return refused("nobody waits for it")
    row: dict[str, Any] = {"quest_id": L.quest_id_of(quest), "under": _s(payload.get("under")), "day": _day(simulation)}
    draft, why = _d(payload.get("draft")), _s(payload.get("reason")) or "it couldn't be written"
    if draft and payload.get("failed") is not True:
        _, _, why = read(document, quest, draft)
        if not why:
            return Folded([LayerWriting(**row, state="drafted", draft=draft)])
    return Folded([LayerWriting(**row, state="failed", reason=why[:600])])


def opening(document: Mapping[str, Any]) -> list[StateChange]:
    """The layers whose question is about to open, brought into the world, whole or not at all."""
    simulation = _d(_sections.simulation_state_of(document))
    made: list[StateChange] = []
    for quest in L.layered_quests(simulation):
        layer = _deepest(quest)
        draft = _d(writing_under(quest, _s(layer.get("id"))).get("draft"))
        if not draft or loose_state(layer) != TAKEN or quest.get("bottom"):
            continue
        changes, _, why = read(document, quest, draft)
        if why:
            made.append(LayerWriting(quest_id=L.quest_id_of(quest), under=_s(layer.get("id")), state="dropped",
                                     day=_day(simulation), reason=why))
            continue
        made += changes
        break  # one a turn: the next one's texts are read against a world with this one in it
    return made


def blank_quest(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any]) -> dict[str, Any]:
    """The quest a lead is about to become, before its first layer: what its writer is given is found from it."""
    return {"quest_id": _lead_quest_id(document, lead_id), "giver_id": _s(lead.get("npc_id")), "story": True, "layers": []}


def layered_lead(simulation: Mapping[str, Any], lead: Mapping[str, Any]) -> bool:
    """Whether a lead's story is told as layers: with written layers on, and not for a companion's own story, whose
    steps are played with them (party.md, 7)."""
    return written_here(simulation) and _s(lead.get("kind")) != "personal"


def first(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any], raw: Mapping[str, Any]) -> list[StateChange]:
    """A story of one question so far, checked whole like any other (``_check_package``), or ``_Refused``."""
    from app.apps.rpg.rules.routines import clock

    simulation = _d(_sections.simulation_state_of(document))
    if not layered_lead(simulation, lead):
        raise Refused("deeper questions are not written in this campaign")
    title, blank = text_of(raw.get("title"), 120), blank_quest(document, lead_id, lead)
    quest_id = _s(blank["quest_id"])
    if not title:
        raise Refused("a story has a title")
    if L.quest_named(simulation, quest_id) or any(_s(row.get("quest_id") or row.get("id")) == quest_id
                                                  or _s(row.get("title")).casefold() == title.casefold()
                                                  for row in L.quests(simulation)):
        raise Refused(f"{title!r} is already in the log")
    reward = _reward(simulation, raw.get("reward"))
    changes, layer, why = read(document, {**blank, "reward": reward}, _d(raw.get("layer")))
    if why:
        raise Refused(why)
    now, giver = clock(simulation), _s(lead.get("npc_id"))
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    row = {"title": title, "objective": layer["question"], "description": text_of(raw.get("premise")),
           "premise": text_of(raw.get("premise")), "stakes": text_of(raw.get("stakes")), "giver_id": giver,
           "giver_name": _s(_d(people.get(giver)).get("name")), "tier": "side", "story": True, "lead_id": lead_id,
           "lead_topic": _s(lead.get("topic")), "added_at_minute": now, "reward": reward, "layers": [layer]}
    _told_early(simulation, [title, row["premise"], row["stakes"]], layer)
    limit = allows(simulation, "story")
    if limit:
        raise Refused(limit)
    return [*(change for change in changes if not isinstance(change, LayerAdded)),
            QuestAdded(quest_id=quest_id, quest=row),
            LeadUsed(lead_id=lead_id, outcome="story", quest_id=quest_id, day=now // MINUTES_PER_DAY),
            counted(simulation, "story")]


def read_first(document: Mapping[str, Any], lead_id: str, lead: Mapping[str, Any],
               raw: Mapping[str, Any]) -> tuple[list[StateChange], str]:
    """(what ``first`` makes, "") or ([], why not)."""
    try:
        return first(document, lead_id, lead, raw), ""
    except Refused as exc:
        return [], str(exc)[:600]
    except _UNREADABLE as exc:
        return [], f"unreadable: {type(exc).__name__}"


def _told_early(simulation: Mapping[str, Any], texts: list[str], layer: Mapping[str, Any]) -> None:
    if any(names_a_secret(text, [_s(layer.get("answer"))]) for text in texts if text):
        raise Refused("what it opens with tells its answer")
    if any(names_a_secret_here(simulation, text) for text in texts):
        raise Refused("it names a secret of the world's")


__all__ = ["asking", "blank_quest", "first", "fold_layer", "jobs_wanted", "layered_lead", "opening", "read", "read_first",
           "wanted"]

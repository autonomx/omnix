"""A deep quest as its player may see it: the log's lines, its buttons, and nothing else (docs/rpg/design/
deep-quests.md, sections 4 and 6). Pure.

**What is sent is a list of what may be seen; everything else stays on the server.** ``row`` builds a layered quest's
public row from ``_KEYS`` and from what the hero has found, so a field nobody thought of is left out rather than let
through. ``change`` does the same for the changes a turn reports. Nothing here says how deep a quest goes, that a clue
is waiting, who holds one, or that an ending can't be taken yet.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.changes import (
    ClueFound,
    EndingShut,
    LayerSettled,
    LooseEndTaken,
    MarkSeen,
    OfferMoved,
    QuestionAnswered,
    QuestionLetLie,
    QuestionLost,
    QuestionOpened,
    QuestPaid,
    SpotSearched,
    StateChange,
)
from app.apps.rpg.foundation.state.quest_layers import COLD, SHOWN, TAKEN
from app.apps.rpg.rules.quest import layers as L
from app.apps.rpg.rules.quest import matters
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.quest.deeper import kept_short
from app.apps.rpg.rules.quest.minding import minder, offer_label, offers
from app.apps.rpg.rules.undertakings.view import DEEPER

NOT_YET = "You know. There is nothing you can do with it yet."
NOBODY_HERE = "You know. Whoever you would settle it with isn't here."
MEANS_TO = "You mean to find out."
ONE_TRY = "You get one try at it."
HINT_AFTER = 20  # turns without a new clue before the log names somebody, and again for each one more

# A layered quest's own fields the player may have. A finished one's ``finished`` is what takes its *Give up* away.
_KEYS = ("quest_id", "id", "title", "status", "giver_id", "offered_by", "tier", "archived", "reward", "rewards",
         "accepted_at_minute", "offered_at_minute", "ended_at_minute", "giver_name", "finished", "story", "director",
         "personal_of", "description", "premise")

# Of the changes this plan adds, those a turn's report leaves out, from the changes and the changed sections: that a
# layer was written, that nothing more can come, that something nobody found is out of reach, that a loose end leads
# nowhere (its line says it), and what a close look or a lost memory left behind.
PRIVATE = DEEPER
# And what the others carry of it: these fields and no more.
SENT: dict[type, tuple[str, ...]] = {
    QuestionOpened: ("quest_id", "layer_id", "question"),
    ClueFound: ("quest_id", "layer_id", "clue_id", "line", "said_by", "gives", "at"),
    QuestionAnswered: ("quest_id", "layer_id", "question", "loose_end"),
    QuestionLost: ("quest_id", "layer_id", "question", "back"),
    QuestionLetLie: ("quest_id", "layer_id", "question", "line", "by_world"),
    LooseEndTaken: ("quest_id", "layer_id"),
    LayerSettled: ("quest_id", "layer_id", "ending_id", "label", "told", "band", "failed"),
    EndingShut: ("quest_id", "layer_id", "ending_id", "label", "told"),
    QuestPaid: ("quest_id", "profile"),
    MarkSeen: ("quest_id", "layer_id", "line"),
    OfferMoved: ("quest_id", "layer_id", "state"),
    SpotSearched: ("location_id", "spot_id", "name"),
}


def _names(simulation: Mapping[str, Any], source_id: str) -> str:
    """A person's, a place's or a spot's name, as the log says who or what a clue came from."""
    world = _d(_sections.world_model_of(simulation))
    for kind in ("npcs", "locations"):
        name = _s(_d(_d(world.get(kind)).get(source_id)).get("name"))
        if name:
            return name
    return _s(spots.spot_named(simulation, source_id)[1].get("name"))


def _clue_row(simulation: Mapping[str, Any], clue: Mapping[str, Any]) -> dict[str, Any]:
    who = _s(clue.get("said_by")) or _s(clue.get("from"))
    name = _names(simulation, who)
    return {"line": _s(clue.get("log")) or _s(clue.get("line")), **({"from": name} if name else {})}


def _found_in_order(layer: Mapping[str, Any]) -> list[dict[str, Any]]:
    return sorted((clue for clue in L.clues_of(layer) if L.found(clue)), key=lambda clue: int(clue.get("found") or 0))


def _button(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
            ending: Mapping[str, Any]) -> dict[str, Any]:
    says = [matters.warning(simulation, quest, layer, ending), *([ONE_TRY] if _d(ending.get("check")) else [])]
    return {"id": matters.matter_id("settle", L.quest_id_of(quest), _s(layer.get("id")), _s(ending.get("id"))),
            "label": _s(ending.get("label")), **({"warning": said} if (said := " ".join(filter(None, says))) else {})}


def _settling(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> dict[str, Any]:
    """The endings that can be taken now, by their words; or, when there is none yet, the one line that says so."""
    if not L.settleable(quest, layer):
        return {}
    missing = {_s(ending.get("id")): L.missing_for(simulation, quest, layer, ending) for ending in L.endings_of(layer)}
    now = [_button(simulation, quest, layer, ending) for ending in L.endings_of(layer) if not missing[_s(ending.get("id"))]]
    if now:
        return {"settle": now}
    if "away" in missing.values():
        return {"note": NOBODY_HERE}
    return {"note": NOT_YET} if set(missing.values()) - {"never"} else {}


def answers_told(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[str]:
    """Asked how the hero stands: each question they have the answer to and haven't settled, and what they can do."""
    lines = []
    for layer in L.layers_of(quest):
        now = _settling(simulation, quest, layer)
        ways = "; ".join(_s(button.get("label")) for button in _l(now.get("settle")))
        if now:
            lines.append(f"You have the answer to: {_s(layer.get('question'))} "
                         + (f"What you can do about it: {ways}." if ways else _s(now.get("note")).removeprefix("You know. ")))
    return lines


def _loose_row(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> dict[str, Any]:
    end, state = _d(layer.get("loose_end")), L.loose_state(layer)
    if kept_short(simulation) or state not in {SHOWN, TAKEN, COLD}:
        return {}
    follow = matters.matter_id("follow", L.quest_id_of(quest), _s(layer.get("id")))
    return {"loose_end": {"line": _s(end.get("line")), **({"id": follow} if state == SHOWN else {}),
                          **({"note": MEANS_TO} if state == TAKEN else {})}}


def _question(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
              buttons: bool) -> dict[str, Any]:
    state = _s(layer.get("state"))
    row: dict[str, Any] = {"question": _s(layer.get("question")), "state": state,
                           "clues": [_clue_row(simulation, clue) for clue in _found_in_order(layer)]}
    marks = [_s(_d(move).get("line")) for push in _l(layer.get("pushed")) if _d(push).get("seen") is not None
             for move in _l(minder(layer).get("moves")) if _s(_d(move).get("id")) == _s(_d(push).get("move"))]
    if marks:
        row["marks"] = marks
    if layer.get("answered_at") is not None:
        row["answer"] = _s(layer.get("answer"))
    if layer.get("settled_at") is not None:
        ending = next((end for end in L.endings_of(layer) if _s(end.get("id")) == _s(layer.get("settled_by"))), {})
        row["settled"] = _s(ending.get("label"))
    elif layer.get("let_lie_at") is not None and _s(_d(layer.get("let_lie")).get("line")):
        row["settled"] = _s(_d(layer.get("let_lie")).get("line"))
    if not buttons:
        return row
    row.update(_settling(simulation, quest, layer))
    if L.can_let_lie(simulation, quest, layer):
        row["let_lie"] = matters.matter_id("lie", L.quest_id_of(quest), _s(layer.get("id")))
    offered = next(iter(offers(simulation, quest, layer)), None)
    if offered:
        row["offer"] = {"id": matters.matter_id("take", L.quest_id_of(quest), _s(layer.get("id"))),
                        "label": offer_label(simulation, layer, offered)}
    row.update(_loose_row(simulation, quest, layer))
    return row


def current(quest: Mapping[str, Any]) -> dict[str, Any]:
    """The question the quest is on: the deepest one open, else the deepest still standing, else the last one asked;
    {} before any was."""
    asked = [layer for layer in L.layers_of(quest) if _s(layer.get("state"))]
    standing = [layer for layer in asked if _s(layer.get("state")) in L.STANDING]
    return next((layer for layer in reversed(standing) if _s(layer.get("state")) == L.OPEN), (standing or asked or [{}])[-1])


def objective(quest: Mapping[str, Any]) -> str:
    """The line the play screen shows for it: the open question, once the quest is taken."""
    layer = current(quest) if _s(quest.get("status")) in {*L.RUNNING, "completed"} else {}
    return _s(layer.get("question")) or _s(quest.get("objective"))


# -- who might know more ------------------------------------------------------------------------------------------------


def _clue_sources(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Where what the hero lacks could still be learned, (kind, id): the people, the spots and places, things last."""
    reach = L.Reach(simulation)
    out: list[tuple[str, str]] = []
    for layer in L.layers_of(quest):
        if _s(layer.get("state")) != L.OPEN:
            continue
        lacking = set(_d(layer.get("parts"))) - L.shown(quest, layer)
        for clue in L.clues_of(layer):
            if L.found(clue) or not lacking & set(_d(clue.get("shows"))) or not reach.clue(quest, layer, clue):
                continue
            out += [(_s(source.get("kind")), _s(source.get("id"))) for source in map(_d, _l(clue.get("sources")))
                    if reach.source(quest, layer, source)]
    order = {"person": 0, "spot": 1, "place": 1, "thing": 2}
    return sorted(dict.fromkeys(out), key=lambda row: order.get(row[0], 3))


def _known_name(simulation: Mapping[str, Any], kind: str, source_id: str, known: Mapping[str, str]) -> str:
    """What the log can call it, when the hero knows of it already; "" when they don't."""
    if kind == "person":
        return _names(simulation, source_id) if source_id in known else ""
    if kind == "place":
        return _names(simulation, source_id) if source_id in known else ""
    if kind == "spot":
        place, spot = spots.spot_named(simulation, source_id)
        keeper = _s(spot.get("with"))
        if keeper:
            return f"{_s(spot.get('name'))}, with {_names(simulation, keeper)}" if keeper in known else ""
        return f"{_s(spot.get('name'))}, {_names(simulation, place)}" if known.get(place) == "visited" else ""
    where, row = spots.thing(simulation, source_id)
    seen = where in {spots.CARRIED, spots.LENT} or (known.get(where) == "visited" and not spots.unsearched(simulation, row))
    return _s(row.get("name")) if row and seen else ""


def hints(simulation: Mapping[str, Any], quest: Mapping[str, Any], played: int) -> list[str]:
    """Who or what might know more: nobody until the hero has gone ``HINT_AFTER`` turns without a new clue, then one
    they know of, and one more for as long again."""
    from app.apps.rpg.rules.hero_knowledge import known_entries

    waited = played - int(quest.get("clue_turn") or 0)
    if _s(quest.get("status")) != "active" or waited < HINT_AFTER:
        return []
    known = known_entries(simulation)
    named = [_known_name(simulation, kind, source_id, known) for kind, source_id in _clue_sources(simulation, quest)]
    return list(dict.fromkeys(filter(None, named)))[:waited // HINT_AFTER]


# -- what leaves the server --------------------------------------------------------------------------------------------


def row(quest: Mapping[str, Any], simulation: Mapping[str, Any] | None = None, *, played: int = 0) -> dict[str, Any]:
    """A layered quest as its player may see it: its own card's fields, each question asked with what was found of it,
    and, with the campaign to work them out from, its buttons and who might know more."""
    at_hand = simulation if simulation is not None else {}
    shown: dict[str, Any] = {key: quest[key] for key in _KEYS if key in quest}
    shown["objective"] = objective(quest)
    buttons = simulation is not None and _s(quest.get("status")) in matters.IN_THE_LOG
    shown["questions"] = [_question(at_hand, quest, layer, buttons) for layer in L.layers_of(quest)
                          if _s(layer.get("state"))]
    named = hints(at_hand, quest, played) if simulation is not None else []
    return {**shown, **({"hints": named} if named else {})}


def change(applied: StateChange) -> StateChange:
    """A change of this plan's as a turn's report may carry it; any other as it is. ``PRIVATE`` ones are left out by
    whoever calls this."""
    keeps = SENT.get(type(applied))
    if keeps is None:
        return applied
    blank = {name: field.get_default(call_default_factory=True) for name, field in type(applied).model_fields.items()
             if name not in (*keeps, "type")}
    if isinstance(applied, ClueFound):
        blank["gives"] = spots.told(applied.gives)
    return applied.model_copy(update=blank)


def unmarked(applied: StateChange) -> StateChange:
    """Any change with the things it carries as the player may see them: nothing says that a clue is in one."""
    plain = {}
    for name in type(applied).model_fields:
        value = getattr(applied, name)
        if isinstance(value, (dict, list, tuple)) and value and (shown := spots.unmarked(value)) != (
                list(value) if isinstance(value, tuple) else value):
            plain[name] = tuple(shown) if isinstance(value, tuple) else shown
    return applied.model_copy(update=plain) if plain else applied


__all__ = ["HINT_AFTER", "MEANS_TO", "NOBODY_HERE", "NOT_YET", "ONE_TRY", "PRIVATE", "SENT", "answers_told",
           "change", "current", "hints", "objective", "row", "unmarked"]

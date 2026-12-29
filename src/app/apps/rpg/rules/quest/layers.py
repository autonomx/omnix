"""A deep quest's layers as the rules read them (docs/rpg/design/deep-quests.md, sections 2, 3 and 8).

What a question's clues show, whether its answer can still be found, what can be done about it, and whose act put
something out of reach. Everything here is worked out from the campaign's document: a person who can't be asked, a
thing that is nowhere, a spot taken down. The changes it leads to are ``layer_steps.py``'s and ``settling.py``'s. Pure.

A layer: ``id``, ``question``, ``about`` (what the reading is told it asks), ``answer``, ``parts`` (letter: text),
``scope``, ``clues``, ``endings``, ``let_lie`` (``line``, ``fact``), ``loose_end`` (``line``, ``about``, ``at``), ``minds``.
A clue: ``id``, ``line``, ``log``, ``said_by``, ``sources`` (``kind`` person, spot, thing or place; ``id``; ``way``;
and for a person how they share it), ``shows`` (part: the reason), ``also_shows`` (another layer's id: its parts),
``false``, ``contradicted_by``, ``proof`` (the thing or person that shows it to others), ``gives`` (the thing it is).
An ending: ``id``, ``label``, ``needs`` (``people``, ``here``, ``things``, ``show``, ``regard``), ``check``, ``pays``,
``served``, ``told``, ``sets``, ``effects``, ``gives_up``, ``irreversible``, ``closes_way``, ``rules_out``, ``failure``.
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
import re
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state.quest_layers import (
    ANSWERED,
    CLOSED,
    LOST,
    OPEN,
    SETTLED,
    STANDING,
    layered,
    layers_of,
    loose_state,
    standing,
)
from app.apps.rpg.rules import spots
from app.apps.rpg.rules.secrets import QuestLine, meaning_words
from app.apps.rpg.foundation.state.reads import quest_id_of
from app.apps.rpg.foundation.state.reads import quest_rows as quests
from app.apps.rpg.foundation.state.bond import own_trust as trust_of

RUNNING = frozenset({"active", "inactive"})  # set aside by the player, it still runs (Q-19)
AGAINST = -50  # regard as low as this is against the hero, as a hostile group is (section 8)
# What can't be taken back (section 8, "whose act"): a person killed, a thing gone from the hero's hands for good.
IRREVERSIBLE = frozenset({"killed", "sold", "gave", "used", "destroyed"})


def layered_quests(simulation: Mapping[str, Any]) -> Iterator[dict[str, Any]]:
    """The layered quests the hero ever had: one still on offer is nobody's yet."""
    return (row for row in quests(simulation)
            if layered(row) and (_s(row.get("status")) in RUNNING or row.get("finished") is True))


def quest_named(simulation: Mapping[str, Any], quest_id: str) -> dict[str, Any]:
    return next((row for row in quests(simulation) if quest_id and quest_id_of(row) == quest_id), {})


def layer_named(quest: Mapping[str, Any], layer_id: str) -> dict[str, Any]:
    return next((layer for layer in layers_of(quest) if layer_id and _s(layer.get("id")) == layer_id), {})


def clues_of(layer: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(clue) for clue in _l(layer.get("clues"))]


def endings_of(layer: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [_d(ending) for ending in _l(layer.get("endings"))]


def found(clue: Mapping[str, Any]) -> bool:
    return clue.get("found") is not None


def _sentences(value: Any) -> list[str]:
    """Every line in something written, its ids and single words left out."""
    if isinstance(value, Mapping):
        return [text for part in value.values() for text in _sentences(part)]
    if isinstance(value, (list, tuple)):
        return [text for part in value for text in _sentences(part)]
    return [value] if isinstance(value, str) and value.count(" ") > 1 else []


def _telling(texts: Iterable[Any], least: int) -> list[str]:
    """The sentences that say something: with fewer words of their own than ``least``, they turn up in any talk."""
    return [part for text in texts for part in re.split(r"(?<=[.!?])\s+", _s(text)) if len(meaning_words(part)) >= least]


def withheld_lines(simulation: Mapping[str, Any]) -> list[str]:
    """Every line of a layered quest that the hero hasn't come to: the clues not found, the answers not reached, the
    questions not asked, what came of endings not taken, what somebody who minds would say, the loose ends not in the
    log, and a next layer written and waiting. For whoever must not say them."""
    out: list[str] = []
    for quest in quests(simulation):
        draft = _d(_d(quest.get("writing")).get("draft"))
        out += _sentences({key: value for key, value in draft.items() if key != "rests_on"})  # those are known already
        for layer in layers_of(quest):
            for clue in clues_of(layer):
                if not found(clue):
                    out += [_s(clue.get("line")), _s(clue.get("log"))]
                    out += [_s(_d(source).get("line")) for source in _l(clue.get("sources"))]
            seen = {_s(_d(push).get("move")) for push in _l(layer.get("pushed")) if _d(push).get("seen") is not None}
            out += [_s(_d(move).get("line")) for minder in _l(layer.get("minds")) for move in _l(_d(minder).get("moves"))
                    if _s(_d(move).get("id")) not in seen]
            out += [_s(_d(minder).get("aside")) for minder in _l(layer.get("minds")) if not _l(layer.get("pushed"))]
            if not _s(layer.get("state")):
                out.append(_s(layer.get("question")))
            if _s(layer.get("state")) not in {SETTLED, CLOSED}:
                out += _telling((_s(row.get("told")) for ending in endings_of(layer)
                                 for row in (ending, _d(ending.get("failure")))), 4)
            if layer.get("answered_at") is None:
                out += _telling(_d(layer.get("parts")).values(), 2)
                out += _telling((ending.get("label") for ending in endings_of(layer)), 4)
                out += [_s(layer.get("answer")), *(_s(_d(line).get("line")) for line in _l(layer.get("new_lines")))]
            out.append(_s(_d(layer.get("loose_end")).get("because")))
            if not loose_state(layer):
                out.append(_s(_d(layer.get("loose_end")).get("line")))
    return [QuestLine(line) for line in dict.fromkeys(filter(None, out))]


def out_of_world(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """Whether a person is gone for good: dead, left the world, or kept nowhere by the world's facts. Somebody away and
    expected back, or held by the law, isn't."""
    from app.apps.rpg.rules.consequences import moved_people
    from app.apps.rpg.rules.routines import gone

    return gone(simulation, npc_id) or moved_people(simulation).get(npc_id, ("kept", ""))[0] == ""


class Reach:
    """What of a quest can still be reached: now, with some of the hero's acts undone (``undone``: the ids of the
    people and things those acts put away), or with a spot or a thing gone too (``lost``: its id)."""

    def __init__(self, simulation: Mapping[str, Any], undone: Iterable[str] = (), lost: str = ""):
        self.simulation = simulation
        self.undone = frozenset(undone)
        self.lost = lost

    def person(self, npc_id: str) -> bool:
        return bool(npc_id) and (npc_id in self.undone or not out_of_world(self.simulation, npc_id))

    def spot(self, spot_id: str) -> bool:
        """A spot still standing; one somebody carries about with them is gone when they are."""
        spot = spots.spot_named(self.simulation, spot_id)[1]
        return bool(spot) and spot_id != self.lost and (
            not _s(spot.get("with")) or self.person(_s(spot.get("with"))))

    def thing(self, quest: Mapping[str, Any], key: str) -> bool:
        """A thing that is somewhere, or is still inside what hides it. What the hero carries or has
        lent, and what the law keeps for them, is out of the spot it came from, whatever became of that since."""
        where, row = spots.thing(self.simulation, key)
        if key and key == self.lost:
            return False
        if key in self.undone or where in spots.KEPT or (row and (
                not _s(row.get("spot")) or self.spot(_s(row.get("spot"))))):
            return True
        return any(_s(_d(clue.get("gives")).get("clue")) == key and not found(clue) and key not in _d(layer.get("gone"))
                   and any(self.source(quest, layer, source) for source in _l(clue.get("sources")))
                   for layer in layers_of(quest) for clue in clues_of(layer))

    def source(self, quest: Mapping[str, Any], layer: Mapping[str, Any], source: Any) -> bool:
        """Whether a clue can still come from one of its sources."""
        source = _d(source)
        kind, source_id = _s(source.get("kind")), _s(source.get("id"))
        if source_id not in self.undone and _d(_d(layer.get("gone")).get(source_id)).get("act") == "forgot":
            return False
        if kind == "person":
            return self.person(source_id) and (_s(source.get("shares")) != "never" or bool(_d(source.get("opens"))))
        if kind == "spot":
            return self.spot(source_id)
        if kind == "thing":
            return self.thing(quest, source_id)
        if kind == "known":
            return True
        return source_id in _d(_d(_sections.world_model_of(self.simulation)).get("locations"))

    def clue(self, quest: Mapping[str, Any], layer: Mapping[str, Any], clue: Mapping[str, Any]) -> bool:
        """Whether a clue the hero hasn't found still can be: what it is wasn't put away before they saw it."""
        gives = _s(_d(clue.get("gives")).get("clue"))
        if (gives and gives not in self.undone and (gives in _d(layer.get("gone")) or gives == self.lost)
                and not self.thing(quest, gives)):
            return False
        return any(self.source(quest, layer, source) for source in _l(clue.get("sources")))


def _shown_by(clue: Mapping[str, Any], own: bool, layer_id: str) -> set[str]:
    if clue.get("false") is True:
        return set()
    return {_s(part) for part in (_d(clue.get("shows")) if own else _d(_d(clue.get("also_shows")).get(layer_id)))}


def shown(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> set[str]:
    """The parts of a layer's answer that what the hero found shows, a clue of another layer included."""
    layer_id = _s(layer.get("id"))
    return {part for other in layers_of(quest) for clue in clues_of(other) if found(clue)
            for part in _shown_by(clue, _s(other.get("id")) == layer_id, layer_id)}


def answered(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    return bool(_d(layer.get("parts"))) and set(_d(layer.get("parts"))) <= shown(quest, layer)


def put_away(layer: Mapping[str, Any], clue: Mapping[str, Any]) -> bool:
    """Whether the thing a clue not found yet would have been was taken away first: nobody comes on it now."""
    gives = _s(_d(clue.get("gives")).get("clue"))
    return bool(gives) and _d(_d(layer.get("gone")).get(gives)).get("act") == "destroyed" and not found(clue)


def answerable(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
               undone: Iterable[str] = (), lost: str = "") -> bool:
    """Whether every part the hero doesn't know can still be shown by somebody or something."""
    reach, layer_id = Reach(simulation, undone, lost), _s(layer.get("id"))
    missing = set(_d(layer.get("parts"))) - shown(quest, layer)
    for other in layers_of(quest):
        own = _s(other.get("id")) == layer_id
        if not missing or not (own or _s(other.get("state"))):  # what waits in a deeper question isn't within reach yet
            continue
        for clue in clues_of(other):
            parts = _shown_by(clue, own, layer_id) & missing
            if parts and not found(clue) and reach.clue(quest, other, clue):
                missing -= parts
    return not missing


# -- endings ---------------------------------------------------------------------------------------------------------


def _ruled_out(quest: Mapping[str, Any], ending: Mapping[str, Any]) -> bool:
    """Whether something settled before can't be true together with this ending (``rules_out``: [layer, ending])."""
    return any(_s(layer.get("settled_by")) and [_s(layer.get("id")), _s(layer.get("settled_by"))] == list(pair)
               for layer in layers_of(quest) for pair in map(_l, _l(ending.get("rules_out"))))


def _shows(simulation: Mapping[str, Any], quest: Mapping[str, Any], ending: Mapping[str, Any], reach: Reach,
           now: bool) -> bool:
    """Whether the hero has something to show, when the ending needs it: one of the clues it names, found, with its
    proof in their hands, still where it was, or a witness alive."""
    names = {_s(clue_id) for clue_id in _l(_d(ending.get("needs")).get("show"))}
    if not names:
        return True
    people = _d(_d(_sections.world_model_of(simulation)).get("npcs"))
    for layer in layers_of(quest):
        for clue in clues_of(layer):
            if _s(clue.get("id")) not in names or (now and not found(clue)):
                continue
            proof = _s(clue.get("proof"))
            if proof not in reach.undone and _d(_d(layer.get("gone")).get(proof)).get("act") == "forgot":
                continue
            if now and spots.thing(simulation, proof)[0] in {spots.HELD, spots.LENT}:  # shown again once it is given back
                continue
            if reach.person(proof) if proof in people else (
                    reach.thing(quest, proof) or reach.spot(proof)):
                return True
    return False


def possible(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
             ending: Mapping[str, Any], undone: Iterable[str] = (), lost: str = "") -> bool:
    """Whether an ending could ever be taken: nobody and nothing it needs is gone. More trust can still be won
    of anybody within reach, so wanting it doesn't count; of the dead and the departed only what they gave does."""
    if _s(ending.get("id")) in _l(layer.get("shut")) or _ruled_out(quest, ending):
        return False
    needs, reach = _d(ending.get("needs")), Reach(simulation, undone, lost)
    return (all(reach.person(_s(npc)) for npc in [*_l(needs.get("people")), *_l(needs.get("here"))])
            and all(reach.person(_s(npc)) or trust_of(simulation, _s(npc)) >= int(least)
                    for npc, least in _d(needs.get("regard")).items())
            and all(reach.thing(quest, _s(key)) for key in _l(needs.get("things")))
            and _shows(simulation, quest, ending, reach, False))


def settleable(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    """Whether the layer is one an ending can be taken at: answered, with nothing settled at its depth or deeper."""
    below = False
    for other in layers_of(quest):
        below = below or _s(other.get("id")) == _s(layer.get("id"))
        if below and _s(other.get("state")) == SETTLED:
            return False
    return _s(layer.get("state")) == ANSWERED


def missing_for(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any],
                ending: Mapping[str, Any]) -> str:
    """What stands between the hero and an ending now: "" (nothing), ``never``, ``show`` (nothing to put in front of
    anybody), ``things``, ``trust``, or ``away`` (whoever it is done with isn't here)."""
    from app.apps.rpg.rules import routines

    if not settleable(quest, layer) or not possible(simulation, quest, layer, ending):
        return "never"
    needs = _d(ending.get("needs"))
    if not _shows(simulation, quest, ending, Reach(simulation), True):
        return "show"
    if any(spots.thing(simulation, _s(key))[0] != spots.CARRIED for key in _l(needs.get("things"))):
        return "things"
    if any(trust_of(simulation, _s(npc)) < int(least) for npc, least in _d(needs.get("regard")).items()):
        return "trust"
    present = routines.present_now(simulation)[1]
    return "" if all(_s(npc) in present for npc in _l(needs.get("here"))) else "away"


def can_let_lie(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    """A lost question, or an answered one with nothing left of what any of its endings needs."""
    state = _s(layer.get("state"))
    if state == ANSWERED:
        return not settleable(quest, layer) or not any(possible(simulation, quest, layer, ending)
                                                       for ending in endings_of(layer))
    return state == LOST


def later_layer(quest: Mapping[str, Any], layer: Mapping[str, Any]) -> dict[str, Any]:
    """The layer under this one; {} when none is written."""
    layers = layers_of(quest)
    at = next((n for n, row in enumerate(layers) if _s(row.get("id")) == _s(layer.get("id"))), len(layers))
    return layers[at + 1] if at + 1 < len(layers) else {}


# -- whose act it was --------------------------------------------------------------------------------------------------


def blamed(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> list[tuple[dict[str, Any], str, dict[str, Any]]]:
    """The hero's acts that made the difference to a question let lie (section 8): (the layer, what was put away, the
    act's record). With what they did undone its question could be answered, or an ending taken; [] when it would have
    been lost anyway. The fewest acts that do it are named: one, when one is enough."""
    for layer in layers_of(quest):
        if layer.get("let_lie_at") is None:
            continue
        acts = {_s(key): _d(act) for key, act in _d(layer.get("gone")).items()
                if _d(act).get("by_hero") is True and _d(act).get("opened") is True
                and _s(_d(act).get("act")) in IRREVERSIBLE and not _back(simulation, _s(key))}
        for undone in [*([key] for key in acts), list(acts)] if acts else []:
            if _way(simulation, quest, layer, undone):
                return [(layer, key, acts[key]) for key in undone]
    return []


def _back(simulation: Mapping[str, Any], key: str) -> bool:
    return bool(spots.thing(simulation, key)[1])


def _way(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any], undone: list[str]) -> bool:
    if not answered(quest, layer) and answerable(simulation, quest, layer, undone):
        return True
    return answered(quest, layer) and any(possible(simulation, quest, layer, ending, undone)
                                          for ending in endings_of(layer))


# -- its giver ---------------------------------------------------------------------------------------------------------


def giver_of(quest: Mapping[str, Any]) -> str:
    return _s(quest.get("giver_id") or quest.get("offered_by"))


def giver_stands(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> bool:
    """Whether the quest's giver is there to pay and to thank: not gone, not fighting the hero, and not set against
    them. A quest nobody of the world gave has nobody to refuse."""
    giver = giver_of(quest)
    if giver not in _d(_d(_sections.world_model_of(simulation)).get("npcs")):
        return True
    if out_of_world(simulation, giver) or trust_of(simulation, giver) <= AGAINST:
        return False
    combat = _d(_sections.combat_state_of(simulation))
    return not (combat.get("active") is True and any(giver in {_s(_d(row).get("npc_id")), _s(_d(row).get("actor_id"))}
                                                     for row in _d(combat.get("participants")).values()
                                                     if _s(_d(row).get("side")) == "enemy"))


def _deals_with(way: Mapping[str, Any], person: str) -> bool:
    """Whether a way is taken with somebody: they are talked to, given something, or tried."""
    return any(person in {_s(row.get("talk")), _s(row.get("target"))} for row in map(_d, _l(way.get("all_of"))))


def kept_from_giver(quest: Mapping[str, Any]) -> bool:
    """Whether a story ended by a choice that left its giver out: another way of its last step was to deal with them,
    and the hero took one that wasn't (the Hollowmere playtest: "say nothing to Maren", and Maren thanked them)."""
    steps, giver = _l(quest.get("steps")), giver_of(quest)
    if quest.get("story") is not True or not steps or not giver:
        return False
    ways = [_d(row) for row in _l(_d(steps[-1]).get("any_of"))]
    taken = _taken_last(quest, steps)
    if taken is None or not 0 <= taken < len(ways) or _deals_with(ways[taken], giver):
        return False
    return any(_deals_with(way, giver) for way in ways)


def saw_its_end(quest: Mapping[str, Any], person: str) -> bool:
    """Whether somebody knows how a finished story ended: the hero took its last step with them, or could have (the
    Hollowmere playtest: the carter whose cart was called back "knew nothing of what became of it"). An ending kept
    from the giver is known only to whom it was taken with."""
    steps = _l(quest.get("steps"))
    if quest.get("story") is not True or not steps:
        return False
    ways = [_d(row) for row in _l(_d(steps[-1]).get("any_of"))] or [_d(steps[-1])]
    taken = _taken_last(quest, steps)
    if taken is not None and 0 <= taken < len(ways) and _deals_with(ways[taken], person):
        return True
    return not kept_from_giver(quest) and any(_deals_with(way, person) for way in ways)


def _taken_last(quest: Mapping[str, Any], steps: list[Any]) -> int | None:
    """Which way of its last step a quest ended by."""
    taken = next((row.get("branch") for row in map(_d, _l(_d(quest.get("progress")).get("branches")))
                  if row.get("stage") == len(steps) - 1), None)
    return taken if isinstance(taken, int) else None


def served(quest: Mapping[str, Any]) -> bool:
    """Whether a finished quest served whoever gave it: every one of today's but a story whose ending was kept from
    them (``kept_from_giver``), and a layered one by the ending taken."""
    return quest.get("served") is not False if layered(quest) else not kept_from_giver(quest)


def ever_finished(quest: Mapping[str, Any]) -> bool:
    return quest.get("finished") is True or _s(quest.get("status")) == "completed"


# -- what the log leaves to follow --------------------------------------------------------------------------------------


def loose_ends(quest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The layers whose loose end stands in the log, to be taken up."""
    return [layer for layer in layers_of(quest) if loose_state(layer) == "shown"]


def leads_down(simulation: Mapping[str, Any], quest: Mapping[str, Any], layer: Mapping[str, Any]) -> bool:
    """Whether a layer lies under this one's loose end, or one can still be written there."""
    from app.apps.rpg.rules.quest.deeper import may_write

    return bool(later_layer(quest, layer)) or may_write(simulation, quest, layer)


def left_to_follow(simulation: Mapping[str, Any], quest: Mapping[str, Any]) -> bool:
    """Whether a quest has something in it to go back to: a question standing, or a loose end that leads down."""
    return standing(quest) or any(leads_down(simulation, quest, layer) for layer in loose_ends(quest))


__all__ = ["AGAINST", "ANSWERED", "CLOSED", "IRREVERSIBLE", "LOST", "OPEN", "RUNNING", "Reach", "SETTLED", "STANDING",
           "answerable", "answered", "blamed", "can_let_lie", "clues_of", "endings_of", "ever_finished", "found",
           "giver_of", "giver_stands", "kept_from_giver", "later_layer", "layer_named", "leads_down", "layered", "layered_quests", "layers_of",
           "left_to_follow", "loose_ends", "loose_state", "missing_for", "out_of_world", "possible", "put_away", "quest_id_of",
           "quest_named", "quests", "served", "settleable", "shown", "standing", "withheld_lines"]

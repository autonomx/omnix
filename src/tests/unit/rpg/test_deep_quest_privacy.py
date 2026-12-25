"""A deep quest's secrets, each with a word of its own, looked for in everything its player is sent
(docs/rpg/design/deep-quests.md, sections 6 and 9)."""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.narration.presentation.turn_outcome import build_turn_outcome
from app.apps.rpg.rules.quest import layers as L, log
from app.apps.rpg.rules.quest.story import public_change
from app.apps.rpg.rules.undertakings.view import reported
from app.apps.rpg.session.turn.suggestions import suggestions

from .deep_quest_world import of
from .test_junos_quest import LOMAX, QUEST, Walk, junos_world

MARK = re.compile(r"zq\d+x[a-z0-9-]*")
# What each act may show once, on the turn it is done, and the log needn't keep: how an ending went.
TOLD = (c.LayerSettled, c.EndingShut)


def marked(layers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The layers with a word of its own in every text, and in every id that isn't on a button."""
    names: dict[str, str] = {}
    for at, layer in enumerate(layers):
        names[layer["id"]] = f"zq{at}xlayer"
        names |= {clue["id"]: f"zq{at}xclue-{n}" for n, clue in enumerate(layer["clues"])}
        names |= {ending["id"]: f"zq{at}xending-{n}" for n, ending in enumerate(layer["endings"])}

    def word(value: Any, path: str) -> Any:
        if isinstance(value, Mapping):
            return {names.get(key, key): word(inner, f"{path}-{key.lower()}") for key, inner in value.items()}
        if isinstance(value, list):
            return [word(inner, f"{path}-{n}") for n, inner in enumerate(value)]
        if not isinstance(value, str) or value in names:
            return names.get(value, value) if isinstance(value, str) else value
        return f"{value} {re.sub(r'[^a-z0-9-]', '', path)}" if " " in value else value

    return [word(layer, f"zq{at}xt") for at, layer in enumerate(layers)]


def marks(value: Any) -> set[str]:
    return set(MARK.findall(json.dumps(value, ensure_ascii=False, default=str)))


def earned(walk: Walk) -> set[str]:
    """The words section 6 lets out as the campaign stands."""
    out: set[str] = set()
    quest = walk.quest
    for layer in quest["layers"]:
        if not layer.get("state"):
            continue
        out |= marks([layer["id"], layer["question"]])
        for clue in layer["clues"]:
            if L.found(clue):
                out |= marks([clue["id"], clue.get("line"), clue.get("log"), clue.get("gives"), clue.get("first_sight"),
                              [source.get("line") for source in clue["sources"]]])
            else:  # its first sight is plain to see, and says nothing (section 2)
                out |= marks([clue.get("first_sight")])
        if layer.get("answered_at") is not None:
            out |= marks(layer["answer"])
        for did in layer.get("pushed") or []:  # what whoever minds did, once its mark was seen
            moves = [move for who in layer["minds"] for move in who["moves"] if move["id"] == did["move"]]
            out |= marks([move["line"] for move in moves]) if did.get("seen") is not None else set()
        if L.loose_state(layer):
            out |= marks([layer["loose_end"]["line"]])
        if layer.get("let_lie_at") is not None:
            out |= marks(layer["let_lie"])
        for ending in layer["endings"]:
            taken = layer.get("settled_by") == ending["id"]
            if taken or L.missing_for(walk.simulation, quest, layer, ending) == "":
                out |= marks([ending["id"], ending["label"]])
            if taken or ending["id"] in (layer.get("shut") or []):
                # as its check fell: what it said, and what those it was done to remember of it, on their cards
                failed = not taken or layer.get("settled_failed")
                came = (ending.get("failure") or {}) if failed else ending
                out |= marks([ending["id"], ending["label"], came.get("told"), came.get("effects"),
                              [row.get("told") for row in came.get("sets") or []]])
    return out


def sent(walk: Walk, before: Mapping[str, Any], changes: list[c.StateChange]) -> dict[str, Any]:
    """Everything that leaves the server after a turn."""
    result = {"turn_pipeline": {"changes": [change.model_dump(mode="json") for change in changes]}}
    return {"session": player_session_view(walk.document),
            "log": log.row(walk.quest, walk.simulation, played=99),
            "cards": [row.model_dump() for row in suggestions(walk.document)],
            "outcome": build_turn_outcome(result, before=before, after=walk.document).model_dump(mode="json"),
            "reported": [public_change(row).model_dump(mode="json")
                         for row in reported(changes, before=before, after=walk.document)],
            "lines": [str(line) for line in walk.lines]}


@pytest.mark.parametrize("seed", range(18))
def test_nothing_the_hero_has_not_earned_ever_leaves_the_server(seed: int) -> None:
    walk = Walk(seed, junos_world(marked))
    assert marks(walk.quest), "the marks are there to be found"
    for _ in range(30):
        before, played = walk.document, len(walk.said)
        may = earned(walk)
        walk.anything()
        out = sent(walk, before, walk.said[played:])
        for what, value in out.items():
            stray = marks(value) - may - earned(walk)
            assert not stray, f"{what}: {stray} after {' > '.join(walk.done)}"
            assert "thing:" not in json.dumps(value, default=str), what


def test_nobody_can_tell_how_many_questions_lie_below() -> None:
    """Two campaigns that differ only in how deep the quest goes are sent the same, the last loose end included."""
    deep, shallow = Walk(1), Walk(1, junos_world(lambda layers: layers[:1]))
    for act in (lambda walk: walk.search("spot:tidebreak:crane-four-cab", "failure"), lambda walk: walk.notice(),
                lambda walk: walk.told(LOMAX, 0, "his-account"), lambda walk: walk.search("spot:tidebreak:crane-four-cab"),
                lambda walk: walk.settle(0, "close")):
        out = []
        for walk in (deep, shallow):
            before, played = walk.document, len(walk.said)
            act(walk)
            out.append(json.dumps(sent(walk, before, walk.said[played:]), sort_keys=True, default=str))
        assert out[0] == out[1], deep.done
    assert L.loose_ends(deep.quest) and L.loose_ends(shallow.quest) and QUEST
    assert not of(deep.said, c.QuestBottomReached) and of(shallow.said, c.QuestBottomReached), "only the server knows"

"""What a person who takes the hero for somebody else does with them (stealth-and-intrigue.md, section 7): the table of
the turn's mechanics, the finders it goes by, and the refusals themselves."""
from __future__ import annotations

from importlib import import_module
from pathlib import Path
from typing import get_args

import pytest

from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.rules.economy import credit
from app.apps.rpg.rules.family import acts as family
from app.apps.rpg.rules.intrigue import gate as G
from app.apps.rpg.rules.party import join as party
from app.apps.rpg.rules.party import romance
from app.apps.rpg.rules.player import requests
from app.apps.rpg.session.turn.planning import PipelineMechanic

from .test_crime_reach import ALDRIC, SQUARE, TOMAS, _at, _sim
from .test_intrigue_law import LOOK, _hooded

RPG = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg"


def _masked(seen: str = B.FOOLED, who: tuple[str, ...] = (TOMAS,)) -> dict:
    return _sim(_hooded(_at(SQUARE, 10 * 60, (TOMAS, ALDRIC)), seen=seen, who=who))


def test_every_mechanic_has_a_row() -> None:
    assert set(G.GATE) == set(get_args(PipelineMechanic))
    assert set(G.GATE.values()) <= {G.YES, G.NO, G.PART, G.NOBODY}
    assert set(G.REFUSED) == {name for name, answer in G.GATE.items() if answer == G.PART}


def test_every_row_with_a_person_says_who_finds_them() -> None:
    assert set(G.FINDERS) == {name for name, answer in G.GATE.items() if answer != G.NOBODY}
    assert [name for name, found in G.FINDERS.items() if not found] == ["word"]  # the place is told, and no person
    for dotted in (path for found in G.FINDERS.values() for path in found):
        module, _, name = dotted.rpartition(".")
        assert callable(getattr(import_module(f"app.apps.rpg.{module}"), name)), dotted


def test_every_refusing_finder_s_module_asks_the_gate() -> None:
    """A mechanic that refuses asks right after its finder: in the finder's own module, or for a check in the turn's
    resolution, and for a broker's person in the module of the act."""
    beside = {"check": "session/turn/resolution.py", "broker": "rules/brokers/jobs.py"}
    for name, answer in G.GATE.items():
        if answer not in (G.NO, G.PART):
            continue
        files = {beside[name]} if name in beside else {
            path.rpartition(".")[0].replace(".", "/") + ".py" for path in G.FINDERS[name]}
        assert any("only_knows" in text or "stranger_to" in text for text in
                   ((RPG / file).read_text(encoding="utf-8") for file in files)), name


def test_what_they_say_names_whom_they_know() -> None:
    sim = _masked()
    assert f"They only know {G.called(sim, TOMAS)}." in G.only_knows(sim, TOMAS)
    assert G.only_knows(_masked(seen=B.KNOWS), TOMAS) == ""
    assert G.only_knows(sim, "treasury:millbrook") == ""  # a till takes nobody for anybody


def test_whoever_knows_the_hero_comes_first() -> None:
    sim = _masked()
    sim["intrigue"]["looks"].setdefault(LOOK, {})[ALDRIC] = {"day": 0, "seen": B.KNOWS}
    assert G.known_first(sim, [TOMAS, ALDRIC]) == [ALDRIC, TOMAS]
    assert G.known_first(_sim(_at(SQUARE, 10 * 60, (TOMAS, ALDRIC))), [TOMAS, ALDRIC]) == [TOMAS, ALDRIC]


@pytest.mark.parametrize("asked", [
    lambda sim: party.join(sim, TOMAS), lambda sim: family.act(sim, TOMAS, "keep_home"),
    lambda sim: credit._lend(sim, TOMAS, 5, None), lambda sim: romance.ask(sim, TOMAS)])
def test_nobody_ties_themself_to_somebody_who_isn_t_there(asked) -> None:
    said = asked(_masked())
    assert said.refused and "They only know" in said.lines[0]


def test_a_main_story_s_act_isn_t_taken_as_somebody_else_and_an_ordinary_quest_is(monkeypatch) -> None:
    sim = _masked()
    act = {"quest_id": "quest:a", "title": "The Vault", "status": "available", "giver_id": TOMAS, "arc": {"id": "x"}}
    plain = {"quest_id": "quest:b", "title": "Eggs", "status": "available", "giver_id": TOMAS}
    monkeypatch.setattr(requests, "_quests", lambda _sim: [act, plain])
    assert "They only know" in requests.accept_quest(sim, "quest:a").lines[0]
    assert not requests.accept_quest(sim, "quest:b").refused

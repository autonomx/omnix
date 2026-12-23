"""Listening from hiding (stealth-and-intrigue.md, section 12): what two people keep between them, and what they plan."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.genesis.worlds.play_section_generation import generate_play_sections
from app.apps.rpg.rules import ambient_talk, ambient_talk_topics, checks
from app.apps.rpg.rules.crime import law as L
from app.apps.rpg.rules.dialogue.plan import speaker_topics
from app.apps.rpg.rules.intrigue import hiding, overhearing
from app.apps.rpg.rules.undertakings import finding, view
from .test_crime_places import _of, _sim
from .test_intrigue_hiding import hidden, there

TEXT, KEPT = "The river gate was left open on purpose.", "river-gate"


def _pair(doc: dict[str, Any]) -> tuple[str, str]:
    here = ambient_talk.people_here(_sim(doc), _sim(doc)["location_id"], L.now(_sim(doc)), hearing="room", addressee="")
    one, other = sorted(here.locals)[:2]
    return one, other


def _keeping(shares: str = "never", text: str = TEXT, *, hid: bool = True, **fact: Any) -> tuple[dict, tuple[str, str]]:
    doc = there()
    pair = _pair(doc)
    row = {"fact_id": KEPT, "text": text, "shares": shares, **({"trust_needed": 30} if shares == "when_trusted" else {}),
           **fact}
    _sim(doc)["world_model"]["knowledge"] = [{"npc_id": npc, "facts": [dict(row)]} for npc in pair]
    return (hidden(doc) if hid else doc), pair


def _rolled(monkeypatch: pytest.MonkeyPatch, band: str) -> list[int]:
    asked: list[int] = []

    def check(*_: Any, difficulty: int = 0, **__: Any) -> checks.CheckOutcome:
        asked.append(difficulty)
        return checks.CheckOutcome([], ["You listen."], band=band)

    monkeypatch.setattr(checks, "check", check)
    return asked


def test_a_never_fact_is_heard_from_hiding_and_is_in_no_prompt_before(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario 7."""
    monkeypatch.setattr(ambient_talk, "_chance", lambda _: 100)
    doc, pair = _keeping()
    open_ground, _ = _keeping(hid=False)
    assert KEPT not in json.dumps([change.model_dump(mode="json") for change in
                                   ambient_talk.conversations(_sim(open_ground), [], revision=7)[0]])
    [before] = ambient_talk_topics._guarded(_sim(doc), ambient_talk.people_here(
        _sim(doc), _sim(doc)["location_id"], L.now(_sim(doc)), hearing="room", addressee=""))
    assert not before.must_say and not before.about  # nothing of it before the roll
    for band, won in (("failure", False), ("success", True)):
        asked = _rolled(monkeypatch, band)
        made, said = ambient_talk.conversations(_sim(doc), [], revision=7)
        [heard] = _of(made, c.ConversationHeard)
        assert asked[0] in (16, 18) and heard.plan["kind"] == "guarded" and set(heard.plan["speakers"]) == set(pair)
        assert (TEXT in json.dumps(heard.plan)) is won and said
        assert [change.npc_id for change in _of(made, c.KnowledgeShared) if change.overheard] == (list(pair) if won else [])
        [mark] = _of(made, c.Overheard)
        assert mark.won is won and view.reported([mark], before=doc, after=doc) == ([mark] if won else [])


def test_a_talk_that_was_lost_is_not_picked_again_that_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scenario 23."""
    doc, pair = _keeping("when_trusted")
    assert _rolled(monkeypatch, "failure") == [] and overhearing.between(_sim(doc), pair)
    lost = finding.listen(_sim(doc), speakers=pair)
    assert not lost.refused and "lower their voices" in lost.lines[-1] and not _of(lost.changes, c.KnowledgeShared)
    after = reduce(doc, lost.changes)[0]
    assert hiding.concealed(_sim(after))  # they were careful: nobody noticed the hero
    assert finding.listen(_sim(after), speakers=pair).refused
    left = hidden(reduce(after, [c.HeroFound(place_id=_sim(after)["location_id"], reason="left", day=0)])[0])
    assert overhearing.between(_sim(left), pair) is None  # leaving and coming back is the same day
    now = L.now(_sim(left)) + L.MINUTES_PER_DAY
    dropped = overhearing.day_over(_sim(left), minute=now)
    assert dropped and not overhearing.day_over(_sim(reduce(left, dropped)[0]), minute=now)
    assert overhearing.between(_sim(reduce(left, dropped)[0]), pair)


def test_what_was_overheard_can_be_put_to_them_who_never_told_anybody(monkeypatch: pytest.MonkeyPatch) -> None:
    doc, pair = _keeping()
    _rolled(monkeypatch, "success")
    after = reduce(doc, finding.listen(_sim(doc), speakers=pair).changes)[0]
    for npc in pair:
        assert overhearing.never_told(_sim(after), npc) == {KEPT}
        assert KEPT in json.dumps([str(topic) for topic in speaker_topics(_sim(after), npc)])
        assert KEPT not in json.dumps([str(topic) for topic in speaker_topics(_sim(doc), npc)])
    assert not overhearing.shared(_sim(after), pair)  # known now


def test_a_secret_of_somebody_else_is_never_what_they_speak_of() -> None:
    doc, pair = _keeping()
    people = _sim(doc)["world_model"]["npcs"]
    other = next(npc for npc in people if npc not in pair)
    people[pair[0]]["secrets"] = [TEXT]  # his own: the author let the other know it
    assert overhearing.shared(_sim(doc), pair)
    people[other]["secrets"] = [TEXT]
    assert not overhearing.shared(_sim(doc), pair)


def test_a_guarded_talk_cannot_be_joined(monkeypatch: pytest.MonkeyPatch) -> None:
    doc, pair = _keeping()
    _rolled(monkeypatch, "success")
    listened = finding.listen(_sim(doc), speakers=pair)
    [heard] = _of(listened.changes, c.ConversationHeard)
    after = reduce(doc, listened.changes)[0]
    assert ambient_talk.joinable(_sim(after), heard.conversation_id, pair[0])


def test_an_undertaking_is_easier_to_catch_from_hiding_and_to_fail_is_to_be_given_away(
        monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.unit.rpg.test_undertakings_finding import GUILD, MIRI, ORIK, U, _begun

    monkeypatch.setattr(finding, "_careless", lambda *_: False)
    open_ground = _begun()
    _sim(open_ground)["location_id"] = GUILD
    away = reduce(open_ground, [c.HeroHid(place_id=GUILD, band="success", minute=L.now(_sim(open_ground)))])[0]
    asked = _rolled(monkeypatch, "success")
    for doc in (open_ground, away):
        got = finding.listen(_sim(doc), speakers=[MIRI, ORIK])
        assert _of(got.changes, c.UndertakingLearned)
    assert asked[0] - asked[1] == finding.FROM_HIDING
    _rolled(monkeypatch, "failure")
    monkeypatch.setattr(hiding.N, "notices", lambda *_, **__: [])
    unseen = finding.listen(_sim(away), speakers=[MIRI, ORIK])
    assert [change.reason for change in _of(unseen.changes, c.HeroFound)] == ["heard"]
    assert unseen.lines[-1] == hiding.HEARD_SOMETHING and not _of(unseen.changes, c.DoubtRaised)
    monkeypatch.setattr(hiding.N, "notices", lambda *_, **__: [ORIK])
    seen = finding.listen(_sim(away), speakers=[MIRI, ORIK])
    [doubt] = _of(seen.changes, c.DoubtRaised)
    assert (doubt.npc_id, doubt.undertaking_id, doubt.what) == (ORIK, U, "listened")


# -- what a world has of it ----------------------------------------------------------------------------------------

def _drafted(*people: dict[str, Any], groups: list[dict[str, Any]] | None = None) -> dict[str, list[str]]:
    rows = {row["id"]: {"kind": "npc", "name": row["id"].split(":")[-1].title(), "location_id": "place:inn", **row}
            for row in people}
    entities = {**rows, "place:inn": {"id": "place:inn", "kind": "location", "name": "The Inn"},
                "place:mill": {"id": "place:mill", "kind": "location", "name": "The Mill"}}
    canon = {"entities": entities, **({"factions": groups} if groups else {})}
    draft = generate_play_sections(SimpleNamespace(canon=canon, topology={"locations": ["place:inn", "place:mill"]},
                                                   world_id="world:lore", revision=1, entity_manifest={}))
    held: dict[str, list[str]] = {}
    for row in draft["knowledge"]:
        for fact in row["facts"]:
            if fact["shares"] == "when_trusted":
                held.setdefault(fact["fact_id"], []).append(row["npc_id"])
    return held


def test_world_forge_lets_one_confidant_in_on_what_a_person_keeps() -> None:
    crew = [{"id": "faction:crew", "name": "The Crew", "kind": "faction", "members": ["npc:ana", "npc:bo", "npc:cy"]}]
    ana, bo = {"id": "npc:ana", "secrets": ["Ana sold the ledger."]}, {"id": "npc:bo"}
    assert _drafted(ana, bo, groups=crew) == {"ana-kept-1": ["npc:ana", "npc:bo"]}
    assert _drafted(ana, bo) == {"ana-kept-1": ["npc:ana"]}  # strangers to each other
    assert _drafted(ana, {**bo, "location_id": "place:mill"}, groups=crew) == {"ana-kept-1": ["npc:ana"]}
    many = [{"id": f"npc:p{n}", "secrets": [f"P{n} hid a letter."]} for n in range(7)]
    crew[0]["members"] = [row["id"] for row in many]
    assert sorted(len(who) for who in _drafted(*many, groups=crew).values()) == [1, 1, 1, 2, 2, 2, 2]


BUNDLES = Path(__file__).resolve().parents[4] / "resources/examples/rpg/world-bundles"


@pytest.mark.parametrize("source", ["the-market-road/world.source.json",
                                    "aurelia-echoes-beyond-the-gate/play-sections.json",
                                    "vesper-9-city-of-borrowed-minds/play-sections.json"])
def test_every_shipped_world_has_two_things_that_two_people_share(source: str) -> None:
    document = json.loads((BUNDLES / source).read_text(encoding="utf-8"))
    knowledge = document.get("knowledge") or document["revision"]["canon"]["knowledge"]
    holders: dict[str, set[str]] = {}
    for row in knowledge:
        for fact in row["facts"]:
            if fact.get("shares") in overhearing.DIFFICULTY:
                holders.setdefault(fact["fact_id"], set()).add(row["npc_id"])
    assert sum(len(who) > 1 for who in holders.values()) >= 2

"""Letting go someone who yielded, by choice (docs/rpg/design/conduct-and-character.md, section 3): the card, its turn,
and those a new fight finds still waiting."""
from __future__ import annotations

from app.apps.rpg.foundation.state.changes import CombatAdvanced, ConductMoved, YieldedSettled
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.combat.fight import fight
from app.apps.rpg.rules.combat.yielded import left_over, left_standing, let_go, spare, spared_in_words, yielded
from app.apps.rpg.session.turn import consequences, run
from app.apps.rpg.session.turn.suggestions import suggestions
from app.apps.rpg.session.upgrades.conduct import upgrade_conduct

DACE, MARA, KIN = "npc:dace", "npc:mara", "npc:kin"


def _simulation(*beaten: str, names: dict[str, str] | None = None) -> dict:
    """The turn after a fight the hero won, in which ``beaten`` yielded."""
    people = {npc_id: {"name": name, "role": "guard", "location_id": "loc:square"}
              for npc_id, name in ({DACE: "Dace", MARA: "Mara Venn", KIN: "Lio Venn"} | (names or {})).items()}
    return {
        "tick": 10, "environment": {"absolute_minutes": 3 * 1440 + 600},
        "player_state": {"location_id": "loc:square", "level": 1, "party_state": {"companions": [], "max_size": 3}},
        "present_npc_state": {"location_id": "loc:square", "present_npc_ids": list(people)},
        "world_model": {"npcs": people, "locations": {"loc:square": {"name": "Square"}}, "items": []},
        "quest_state": {"quests": []},
        "combat_state": {
            "active": False, "ended_reason": "enemy_side_defeated", "encounter_id": "c:1",
            "participants": {"player": {"actor_id": "player", "side": "player", "hp": 30, "max_hp": 30},
                             **{npc_id: {"actor_id": npc_id, "npc_id": npc_id, "kind": "person", "side": "enemy",
                                         "name": people[npc_id]["name"], "hp": 0, "max_hp": 12} for npc_id in beaten}}},
    }


def _document(simulation: dict) -> dict:
    return {"manifest": {"id": "session:t"}, "simulation_state": simulation,
            "runtime_state": {"state_revision": 7, "turn_count": 4}, "state": {"party": [], "relationships": []}}


def _spares(document: dict) -> list:
    return [row for row in suggestions(document) if row.action.get("family") == "spare"]


def test_each_who_yielded_here_has_a_card_and_only_the_one_let_go_is_settled() -> None:
    document = _document(_simulation(KIN, MARA))
    cards = _spares(document)
    assert [(row.label, row.action["target_id"]) for row in cards] == [("Let Lio Venn go", KIN), ("Let Mara Venn go", MARA)]
    assert suggestions(document)[:2] == cards  # before all else
    changes, lines, minutes = spare(document["simulation_state"], KIN)
    assert changes == [YieldedSettled(npc_id=KIN, chosen=True)] and lines == ["You let Lio Venn go."] and minutes == 1
    after, _ = reduce(document, changes)
    # The others wait: the step that lets everyone go stands aside for a turn that settled someone.
    assert let_go(after["simulation_state"], changes) == ([], [])
    assert yielded(after["simulation_state"]) == [MARA] and [row.action["target_id"] for row in _spares(after)] == [MARA]


def test_two_of_the_same_name_are_offered_one_at_a_time() -> None:
    document = _document(_simulation(KIN, MARA, names={KIN: "Guard", MARA: "Guard"}))
    assert [row.action["target_id"] for row in _spares(document)] == [KIN]
    after, _ = reduce(document, spare(document["simulation_state"], KIN)[0])
    assert [row.action["target_id"] for row in _spares(after)] == [MARA]


def test_one_who_has_not_yielded_or_is_not_here_is_not_let_go() -> None:
    simulation = _simulation(KIN)
    assert spare(simulation, MARA) is None
    simulation["present_npc_state"]["present_npc_ids"] = [DACE]
    assert spare(simulation, KIN) is None and _spares(_document(simulation)) == []


def test_the_card_is_a_turn_of_its_own_and_is_refused_once_it_cannot_be_done(monkeypatch) -> None:
    seen: dict = {}
    monkeypatch.setattr(run, "run_planned_turn", lambda session, **kw: seen.update(kw) or {"ok": True})
    document = _document(_simulation(KIN))
    ctx = type("Ctx", (), {"session_id": "s", "player_input": "I let Lio Venn go.", "trace_id": "t"})()
    card = {"card": {**_spares(document)[0].action, "turn": 4}, "type": "card"}
    assert run.structured_turn(ctx, document, card) == {"ok": True}
    assert seen["planned"].mechanic == "spare" and seen["planned"].target_id == KIN
    assert YieldedSettled(npc_id=KIN, chosen=True) in seen["resolution"].changes
    gone, _ = reduce(document, spare(document["simulation_state"], KIN)[0])
    assert run.structured_turn(ctx, gone, card)["error"] == "card_refused"


def test_the_cards_own_words_typed_let_them_go_too(monkeypatch) -> None:
    """The 2026-12-22 playthrough: "I let Marit Hollow go." was answered "Marit Hollow is not in your party."."""
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn import intent
    from app.apps.rpg.session.turn.resolution import resolve_turn

    document = _document(_simulation(KIN, MARA))
    for line, whom in (("I let Lio Venn go.", KIN), ("let Mara live", MARA), ("I spare Lio", KIN),
                       ("I let them both go", ""), ("I'll spare them.", ""), ("I let the matter go", None)):
        assert spared_in_words(document["simulation_state"], line) == whom, line
    planned, _ = run.plan_player_text(document, "I let Lio Venn go.")
    assert (planned.mechanic, planned.target_id) == ("spare", KIN)
    everyone, _ = run.plan_player_text(document, "I let them both go.")
    done = resolve_turn(everyone, document, "")
    assert {change.npc_id for change in done.changes if isinstance(change, YieldedSettled)} == {KIN, MARA}
    parting = IntentCandidate(family="party", confidence=0.6, target_id=KIN, target_kind="person", slots=ReadingSlots(parting=True))
    monkeypatch.setattr(intent, "read_with_model", lambda *_args, **_kw: intent.ModelReading(reading=parting))
    assert run.plan_player_text(document, "Get out of my sight, Lio.")[0].mechanic == "spare"
    assert spared_in_words(_simulation(), "I let them go") is None


def test_a_new_fight_lets_go_whoever_the_last_one_left_waiting_before_it_opens() -> None:
    simulation = _simulation(KIN, MARA)
    turn = fight(simulation, action="attack", target_ref="Dace", turn_key="9")
    settled = [change for change in turn.changes if isinstance(change, YieldedSettled)]
    assert settled == [YieldedSettled(npc_id=KIN), YieldedSettled(npc_id=MARA)]
    kinds = [type(change) for change in turn.changes]
    assert kinds.index(YieldedSettled) < kinds.index(CombatAdvanced)  # its record is written over by the new one
    assert any("You let Lio Venn and Mara Venn go." in line for line in turn.lines)
    assert left_over(simulation, but=[KIN, MARA]) == ([], [])


def test_whoever_was_left_standing_is_a_danger_and_the_beaten_are_not() -> None:
    simulation = _simulation(KIN, MARA)
    simulation["combat_state"]["ended_reason"] = "player_fled"
    simulation["combat_state"]["participants"][MARA]["hp"] = 5
    assert left_standing(simulation) == [MARA]


def test_a_turns_end_counts_the_mercy_and_who_the_hero_was_is_read_as_the_turn_began() -> None:
    before = _simulation(KIN)
    changes = spare(before, KIN)[0]
    document, _ = reduce(_document(before), changes)
    after, made, _ = consequences.turn_consequences(document, changes, before=before)
    (moved,) = [change for change in made if isinstance(change, ConductMoved)]
    assert [(deed.kind, deed.target) for deed in moved.deeds] == [("let_go", KIN)]
    assert after["simulation_state"]["conduct"]["scales"]["mercy"] > 0


def test_an_old_campaign_counts_from_the_day_it_was_upgraded() -> None:
    document = upgrade_conduct(_document(_simulation()))
    assert document["simulation_state"]["conduct"] == {"since": 3}
    assert upgrade_conduct(document)["simulation_state"]["conduct"] == {"since": 3}

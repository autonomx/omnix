"""What a world says of its illnesses, and whose bite gives one (disease-and-medicine.md, section 13)."""
from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace
from typing import Any

import pytest

from app.apps.rpg.foundation.state.changes import CompanionDied
from app.apps.rpg.genesis.worlds.published_world_setup import bestiary_mechanics, session_world_model
from app.apps.rpg.genesis.worlds.world_play_sections import (
    PlaySectionsDraft,
    draft_findings,
    play_section_findings,
    play_sections_document,
    with_play_sections,
)
from app.apps.rpg.rules.combat import aftermath
from app.apps.rpg.rules.combat.aftermath import sickened
from app.apps.rpg.rules.combat.campaign_mechanics import instantiate_campaign_creature
from app.apps.rpg.rules.health import course
from app.apps.rpg.rules import illness_kits as kits
from app.apps.rpg.rules.health.healers import is_healer
from tests.unit.rpg.health_worlds import DACE, DAY, MIRA, OSK, WEN, campaign, member
from tests.unit.rpg.test_fight import RAT, _document, _until_over
from tests.unit.rpg.test_play_sections_authoring import CANON, _places, _revision

NOW = 10 * DAY + 600
CARRIER = {**RAT, "definition_id": "creature:plague-rat", "name": "Plague Rat", "hp": 60, "defense": 0, "accuracy_bonus": 30,
           "carries": "bite"}


@pytest.mark.parametrize("kind,key,expected", [
    ("fever", "sick", (2, 12)), ("fever", "grave_chance", None), ("rot", "wait", (2, 9)), ("infection", "wait", (0, 1)),
    ("enteric", "wait", (1, 3)), ("enteric", "grave", (1, 3)), ("rot", "death", (13, 40)),
])
def test_a_figure_is_tuned_between_half_and_one_and_a_half_and_a_chance_up_to_double(
        kind: str, key: str, expected: tuple[int, int] | None) -> None:
    low, high = kits.bounds(kind, key)
    if expected is not None:
        assert (low, high) == expected
    if key in ("grave_chance", "death"):
        assert high <= kits.MOST_CHANCE
        assert not kits.tuning_problems(kind, {key: high}) and not kits.tuning_problems(kind, {key: low})
        assert kits.tuning_problems(kind, {key: high + 1}) and kits.tuning_problems(kind, {key: low - 1})
    else:
        assert not kits.tuning_problems(kind, {key: [low, high]})
        assert kits.tuning_problems(kind, {key: [low, high + 1]}) and kits.tuning_problems(kind, {key: [low - 1, high]})
        assert kits.tuning_problems(kind, {key: [high, low]})


def test_every_kit_stands_inside_its_own_bounds() -> None:
    for kind, base in kits.KITS.items():
        row = {key: list(getattr(base, key)) for key in ("wait", "sick", "grave")}
        assert kits.tuning_problems(kind, {**row, "grave_chance": base.grave_chance, "death": base.death}) == []


def test_a_block_keeps_what_fits_and_names_the_rest() -> None:
    kept, problems = kits.checked({
        "rot": {"name": "the pale rot", "death": 90}, "fever": {"description": "x" * 201, "symptoms": "flushed"},
        "plague": {"name": "the end"}, "cough": "nothing"})
    assert list(kept) == ["fever", "rot"] and kept == {"fever": {"symptoms": "flushed"}, "rot": {"name": "the pale rot"}}
    assert [problem.split(":")[0] for problem in problems] == ["rot.death", "fever.description", "plague", "cough"]
    assert kits.checked(None) == ({}, []) and kits.checked(["fever"])[1]


# --- a carrier's bite --------------------------------------------------------------------------------------------


def _bitten(*who: str, encounter: str = "encounter:1", **combat: Any) -> dict[str, Any]:
    actors = [{"actor_id": actor, "npc_id": "" if actor == "player" else actor, "side": "party", "bitten": "bite"} for actor in who]
    return {"encounter_id": encounter, "participants": {row["actor_id"]: row for row in actors}, **combat}


def _given(document: dict[str, Any], combat: dict[str, Any], after: Any = (), **held: Any) -> dict[str, list[dict[str, Any]]]:
    conditions: dict[str, list[dict[str, Any]]] = {key: list(rows) for key, rows in held.items()}
    sickened(document["simulation_state"], combat, conditions, after)
    return {actor: course.courses(rows) for actor, rows in conditions.items()}


def test_one_roll_a_fight_for_each_of_the_party_a_carrier_struck(monkeypatch: pytest.MonkeyPatch) -> None:
    document = campaign(members=(member(MIRA), member(DACE)))
    rolls: list[str] = []
    monkeypatch.setattr(aftermath, "deterministic_roll", lambda seed, low, high: rolls.append(seed) or 1)
    given = _given(document, _bitten("player", MIRA))
    assert rolls == ["bite|player|encounter:1", f"bite|{MIRA}|encounter:1"]
    assert [row["illness"] for rows in given.values() for row in rows] == ["bite", "bite"] and DACE not in given
    assert given["player"][0]["caught"] == NOW and "told" not in given["player"][0]


def test_a_quarter_of_the_bitten_fall_ill() -> None:
    document = campaign()
    ill = sum(bool(_given(document, _bitten("player", encounter=f"encounter:{index}"))["player"]) for index in range(400))
    assert 75 <= ill <= 125


def test_nobody_falls_ill_where_a_bite_cannot_take(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aftermath, "deterministic_roll", lambda seed, low, high: 1)
    party = (member(MIRA),)
    assert not any(_given(campaign(members=party, sickness="off"), _bitten("player", MIRA)).values())
    immune = {"kind": "immune", "illness": "bite", "until": NOW + DAY}
    assert not _given(campaign(immune), _bitten("player"), player=[immune])["player"]
    died = CompanionDied(npc_id=MIRA)
    assert not _given(campaign(members=party), _bitten(MIRA), (died,)).get(MIRA)
    assert not _given(campaign(), _bitten("player", defeat={"hardcore": True}))


def test_a_carriers_blows_sicken_the_hero_once_the_fight_ends_and_say_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(aftermath, "deterministic_roll", lambda seed, low, high: 1)

    def fought(creature: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
        document = _document(hp=50)
        document["simulation_state"]["campaign_mechanics"]["creatures"] = {creature["definition_id"]: creature}
        document["simulation_state"]["campaign_rules"]["settings"] = {"sickness": "normal"}
        document, turn = _until_over(document, creature["definition_id"].removeprefix("creature:"), limit=200)
        held = document["simulation_state"]["player_state"].get("conditions") or []
        return course.courses(held), " ".join(turn.lines).casefold()

    ill, lines = fought(CARRIER)
    assert [row["illness"] for row in ill] == ["bite"]
    assert "sick" not in lines and "ill" not in lines.split()
    assert fought({key: value for key, value in CARRIER.items() if key != "carries"})[0] == []


# --- what the author writes --------------------------------------------------------------------------------------


def _authored() -> dict[str, Any]:
    draft = {**play_sections_document(CANON), "illnesses": {"fever": {"name": "the sump fever"}},
             "bestiary": [{"id": "ent:threats:wasps", "carries": "bite"}]}
    parsed, findings = draft_findings(draft)
    assert parsed is not None and not findings, findings
    return with_play_sections(CANON, parsed)


def test_the_draft_carries_the_worlds_illnesses_and_its_carriers_through_the_canon() -> None:
    canon = _authored()
    assert canon["illnesses"] == {"fever": {"name": "the sump fever"}}
    again = play_sections_document(canon)
    assert again["illnesses"] == canon["illnesses"]
    assert [row["carries"] for row in again["bestiary"] if row.get("carries")] == ["bite"]
    # a draft that says nothing of them leaves the canon's; an empty block takes them out
    assert with_play_sections(canon, PlaySectionsDraft())["illnesses"] == canon["illnesses"]
    assert "illnesses" not in with_play_sections(canon, PlaySectionsDraft(illnesses={}))


def test_a_carrier_reaches_the_fight() -> None:
    creatures = bestiary_mechanics(_revision(_authored()))["creatures"]
    assert creatures["ent:threats:wasps"]["carries"] == "bite"
    made = instantiate_campaign_creature(
        {"campaign_mechanics": {"creatures": creatures}}, "ent:threats:wasps")
    assert made is not None and kits.carried({}, made) == "bite"


def test_what_does_not_fit_is_named_at_publication() -> None:
    canon = {**CANON, "illnesses": {"fever": {"death": 80}, "vapours": {"name": "the vapours"}}}
    findings = play_section_findings(canon, location_ids=_places(), region_ids={"ent:regions:sump"})
    named = [finding for finding in findings if finding.startswith("play_section_invalid:illnesses:")]
    assert len(named) == 2 and "fever.death" in named[0] and "vapours" in named[1]
    assert not [finding for finding in play_section_findings(CANON, location_ids=_places(), region_ids={"ent:regions:sump"}) if "illnesses" in finding]
    _, wrong = draft_findings({"bestiary": [{"id": "ent:threats:wasps", "carries": "fever"}]})
    assert wrong


def _with_mara(heals: Any) -> dict[str, Any]:
    canon = deepcopy(CANON)
    canon["entities"]["ent:actors:mara"]["heals"] = heals
    return canon


def test_who_heals_is_yes_or_no_and_goes_before_their_work() -> None:
    def found(heals: Any) -> list[str]:
        canon = _with_mara(heals)
        findings = play_section_findings(canon, location_ids=_places(), region_ids={"ent:regions:sump"})
        return [finding for finding in findings if "heals" in finding]

    assert found("yes") == ["play_section_bad_heals:characters:ent:actors:mara"] and not found(True) and not found(False)
    scenario = SimpleNamespace(starting_location_id="ent:places:station", initial_state={}, opening={}, player_role="")
    model = session_world_model(_revision(_with_mara(True)), scenario)
    assert model["npcs"]["ent:actors:mara"]["heals"] is True and is_healer({"world_model": model}, "ent:actors:mara")
    assert "heals" not in session_world_model(_revision(_with_mara("yes")), scenario)["npcs"]["ent:actors:mara"]
    document = campaign()
    people = document["simulation_state"]["world_model"]["npcs"]
    people[WEN]["heals"], people[OSK]["heals"] = False, True
    assert not is_healer(document["simulation_state"], WEN) and is_healer(document["simulation_state"], OSK)



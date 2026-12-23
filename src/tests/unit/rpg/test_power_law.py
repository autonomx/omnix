"""The trail a power leaves with whoever owns a place, and a law against a source (docs/rpg/design/powers.md, section 9)."""
from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c, reduce
from app.apps.rpg.foundation.state import law_book as LB
from app.apps.rpg.rules.crime import forbidden, law as L, record as R
from app.apps.rpg.rules.powers import card, contract, noticed, risk, trail
from app.apps.rpg.rules.powers.trail import Use
from tests.unit.rpg.test_crime_places import FLAGON, HILDE, HOME, ORIK, SMITHY, SQUARE, _at
from tests.unit.rpg.test_powers import _ability

ALDRIC = "npc:aldric"


def _power(shows: str = "open", at_risk: str = "none", source: str = "magic", name: str = "Quell") -> contract.Power:
    made = contract.power_of(_ability(name))
    assert made is not None
    return replace(made, source=source, shows=shows, risk=at_risk, harm="mind" if shows == "quiet" else made.harm)


def _town(place: str = SQUARE, *, present: tuple[str, ...] = (ALDRIC, ORIK), forbids: tuple[str, ...] = ("magic",),
          start: str = "", hour: float = 10) -> dict[str, Any]:
    document = _at(place, hour=hour, present=present)
    world = document["simulation_state"]["world_model"]
    world["powers"] = {"harm_kinds": [], "sources": [{"source": "magic", "name": "sorcery"}, {"source": "psionics", "name": "the Sight"}]}
    world["start_location_id"] = start
    for row in world["watch"]:
        row["jail_id"], row["forbids"] = SQUARE, list(forbids)
    return document


def _then(document: dict[str, Any], *uses: Use, minutes: int = 0, fighting: bool = False) -> tuple[dict[str, Any], Any]:
    document["simulation_state"]["environment"]["absolute_minutes"] += minutes
    after = noticed.after(document["simulation_state"], uses, fighting=fighting)
    return reduce(document, after.changes)[0], after


def _acts(document: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in L.state(document["simulation_state"]).get(LB.ACTS, {}).values() if row["kind"] == forbidden.KIND]


def _use(power: contract.Power | None = None, user: str = "player", place: str = SQUARE, on: bool = False, act: str = "") -> Use:
    return Use(user, power or _power(), place, on_owner=on, act_id=act)


# -- the law -------------------------------------------------------------------------------------------------------------
def test_a_stranger_is_warned_once_and_then_charged_in_the_same_hour() -> None:
    warned, after = _then(_town(), _use(), _use(_power(name="Fold")))
    assert after.lines == ["Captain Aldric warns you: Sorcery is forbidden here. Next time it's the law's business."] or \
        "warns you: Sorcery is forbidden here" in after.lines[0]
    assert not _acts(warned) and not after.arrest and forbidden.knows(warned["simulation_state"], SQUARE, "magic")
    charged, after = _then(warned, _use(), minutes=5)
    assert after.lines[0] == "Sorcery is forbidden here." and after.arrest == {"law_id": L.law_at(warned["simulation_state"]), "npc_ids": [ALDRIC]}
    act, = _acts(charged)
    assert (act["band"], act.get("doer", ""), ORIK in act["present"]) == ("failure", "", True)
    case = LB.case(L.state(charged["simulation_state"]), act["law_id"], R.incident_of(act["act_id"]))
    assert case["identified"] and case["severity"] == 2
    again, after = _then(charged, _use(), minutes=5)
    assert not after.changes and len(_acts(again)) == 1  # once an hour for a source and a place
    later, _ = _then(again, _use(), minutes=60)
    assert len(_acts(later)) == 2


def test_the_town_the_story_opens_in_has_no_strangers_among_heroes() -> None:
    document = _town(start=SQUARE)
    assert forbidden.knows(document["simulation_state"], SQUARE, "magic")
    assert not forbidden.knows(document["simulation_state"], SQUARE, "psionics")
    assert forbidden.known_law(document["simulation_state"], _power(), SQUARE) == "Sorcery is forbidden here."
    assert forbidden.known_law(_town()["simulation_state"], _power(), SQUARE) == ""  # what they don't know isn't shown
    charged, _ = _then(document, _use(user="npc:mira"))
    act, = _acts(charged)
    assert act["doer"] == "npc:mira"


def test_a_quiet_power_is_noticed_only_by_somebody_who_has_that_source() -> None:
    document = _town(start=SQUARE)
    quiet = _power(shows="quiet")
    assert not risk.seen_by_all(document["simulation_state"], quiet)
    unseen, after = _then(document, _use(quiet))
    assert not after.changes
    seen, _ = _then(unseen, _use(), minutes=5)  # in the same hour, in the open
    assert len(_acts(seen)) == 1
    document["simulation_state"]["world_model"]["npcs"][ORIK]["power_user"] = "magic"
    _, after = _then(document, _use(quiet))
    assert next(change for change in after.changes if isinstance(change, c.ActCommitted)).present == [ORIK]


def test_nobody_awake_no_watch_and_another_source_are_no_offence() -> None:
    assert not _then(_town(present=(), start=SQUARE), _use())[1].changes
    assert not _then(_town(start=SQUARE), _use(_power(source="psionics")))[1].changes
    document = _town(start=SQUARE)
    for row in document["simulation_state"]["world_model"]["watch"]:
        row["jail_id"] = ""
    assert not _then(document, _use())[1].changes and forbidden.forbidden_at(document["simulation_state"], SQUARE) == []


def test_two_forbidden_sources_are_two_offences_and_two_towns_two_lists() -> None:
    document = _town(start=SQUARE, forbids=("magic", "psionics"))
    after, _ = _then(document, _use(), _use(_power(source="psionics")))
    assert len(_acts(after)) == 2
    for row in document["simulation_state"]["world_model"]["watch"]:
        if row["location_id"] == SMITHY:  # the same watch keeps it, and forbids nothing there
            row["forbids"] = []
    assert forbidden.forbidden_at(document["simulation_state"], SQUARE) and not forbidden.forbidden_at(document["simulation_state"], SMITHY)


def test_a_licence_is_good_where_its_row_counts_for_the_whole_party() -> None:
    document = _town(start=SQUARE)
    bought = reduce(document, [c.ItemAdded(item_id="item:licence", name="Licence", category="credential",
                                           fields={"permit": forbidden.licence("magic", SQUARE)})])[0]
    assert not _then(bought, _use(), _use(user="npc:mira"))[1].changes
    elsewhere = reduce(document, [c.ItemAdded(item_id="item:licence", name="Licence", category="credential",
                                              fields={"permit": forbidden.licence("magic", SMITHY)})])[0]
    assert _then(elsewhere, _use())[1].changes


def test_politics_list_stands_for_the_rows_and_its_news_is_how_the_hero_knows() -> None:
    document = _town(forbids=())
    simulation = document["simulation_state"]
    simulation["politics"] = {"policies": {SQUARE: {"forbidden_power": {"sources": ["magic"], "words": {"magic": "politics:sitting:p:3"}}}}}
    assert forbidden.forbidden_at(simulation, SQUARE) == ["magic"] and not forbidden.knows(simulation, SQUARE, "magic")
    simulation["word"] = {"heard": {"politics:sitting:p:3": {"at": 5}}}
    assert forbidden.knows(simulation, SQUARE, "magic")
    simulation["politics"]["policies"][SQUARE]["forbidden_power"] = {"sources": []}
    simulation["world_model"]["watch"][0]["forbids"] = ["magic"]
    assert forbidden.forbidden_at(simulation, SQUARE) == []  # lifted, whatever the row says


def test_in_a_fight_it_is_written_down_and_nobody_is_arrested() -> None:
    after, law = _then(_town(start=SQUARE), _use(), fighting=True)
    assert not law.arrest and not law.attacker and len(_acts(after)) == 1
    assert "is forbidden here, and" in law.lines[0]


# -- the trail -----------------------------------------------------------------------------------------------------------
TRACED = _power(at_risk="trail")


def test_three_uses_over_an_owners_places_say_who_it_was() -> None:
    document = _town(forbids=())
    left, _ = _then(document, _use(TRACED, place=HOME, on=True))
    left, _ = _then(left, _use(TRACED, place=HOME, on=True), minutes=30)
    assert len(trail.entries(left["simulation_state"], "player", ORIK)) == 1  # at most one an hour
    left, _ = _then(left, _use(TRACED, place=HOME, on=True), _use(TRACED, place=SMITHY, on=True), minutes=30)
    simulation = left["simulation_state"]
    assert len(trail.entries(simulation, "player", ORIK)) == 2 and len(trail.entries(simulation, "player", HILDE)) == 1
    assert {row["owner"] for row in trail.shown(simulation)} == {"Orik", "Hilde"}
    learned, after = _then(left, _use(TRACED, place=HOME, on=True), minutes=60)
    simulation = learned["simulation_state"]
    assert "Orik can follow the trail back now" in after.lines[0]
    assert trail.entries(simulation, "player", ORIK) == [] and trail.knows(simulation, ORIK) is not None
    assert trail.knows(simulation, HILDE) is None and trail.knows(simulation, ORIK, "npc:mira") is None


def test_an_owner_who_followed_the_trail_can_speak_of_it_and_so_can_their_own_people() -> None:
    document = _town(forbids=())
    simulation = document["simulation_state"]
    assert trail.found_out(simulation, ORIK) == ""
    simulation["powers"] = {"known": {ORIK: {"player": 1}}}
    assert "their own places" in trail.found_out(simulation, ORIK) and trail.found_out(simulation, HILDE) == ""
    simulation["world_model"]["groups"] = {"group:guild": {"id": "group:guild", "name": "The Guild", "members": [HILDE]}}
    simulation["powers"] = {"known": {"group:guild": {"player": 1}}}
    assert "The Guild's places" in trail.found_out(simulation, HILDE) and trail.found_out(simulation, ORIK) == ""


def test_a_card_says_the_law_once_the_hero_knows_it() -> None:
    document = _town(present=(ALDRIC,))
    ability = _ability("quell", source="magic")
    assert "law" not in card.card(document, ability)
    document, _ = _then(document, _use())  # the watch's first word is a warning, and with it the hero knows
    assert "orbidden" in card.card(document, ability)["law"] and "orbidden" in card.words(document, ability)


def test_a_trail_goes_cold_after_a_week() -> None:
    left, _ = _then(_town(forbids=()), _use(TRACED, place=HOME, on=True))
    left, _ = _then(left, _use(TRACED, place=HOME, on=True), minutes=60)
    left, after = _then(left, _use(TRACED, place=HOME, on=True), minutes=trail.KEPT - 60)
    assert not after.lines and len(trail.entries(left["simulation_state"], "player", ORIK)) == 2


@pytest.mark.parametrize("use", [_use(TRACED, place=HOME), _use(TRACED, place=SQUARE, on=True), _use(place=HOME, on=True)],
                         ids=["did nothing there", "nobody's place", "leaves none"])
def test_what_leaves_no_trail(use: Use) -> None:
    assert not _then(_town(forbids=()), use)[1].changes


def test_a_world_whose_dangers_are_off_keeps_no_trail() -> None:
    document = _town(forbids=())
    document["simulation_state"]["campaign_rules"] = {"settings": {"power_dangers": "none"}}
    assert not _then(document, _use(TRACED, place=HOME, on=True))[1].changes


def test_the_third_use_names_the_doer_of_the_cases_the_trail_belongs_to() -> None:
    from app.apps.rpg.rules.crime import locks

    document = _town(HOME, present=(), forbids=())
    document = reduce(document, [c.LocationChanged(location_id=SQUARE, location_name="Square")])[0]
    picked = locks.pick(document["simulation_state"], HOME, turn_key="7", by_power="Knock")
    document = reduce(document, picked.changes)[0]
    act = next(change for change in picked.changes if isinstance(change, c.ActCommitted))
    document, _ = _then(document, _use(TRACED, place=HOME, on=True, act=act.act_id))
    incident = R.incident_of(act.act_id)
    document = reduce(document, [c.IncidentKnown(law_id=act.law_id, incident_id=incident, act_id=act.act_id, kind=act.kind)])[0]
    assert not LB.case(L.state(document["simulation_state"]), act.law_id, incident).get("identified")
    for _ in range(2):
        document, after = _then(document, _use(TRACED, place=HOME, on=True), minutes=60)
    assert after.lines and LB.case(L.state(document["simulation_state"]), act.law_id, incident)["identified"]


def test_an_owners_people_and_machines_are_theirs() -> None:
    simulation = _town()["simulation_state"]
    assert trail.theirs(simulation, HOME, ORIK) and not trail.theirs(simulation, HOME, HILDE)
    assert trail.theirs(simulation, HOME, "", "construct") and not trail.theirs(simulation, SQUARE, "", "construct")
    assert not trail.theirs(simulation, HOME, "", "beast") and FLAGON


@pytest.mark.parametrize(("kind", "theirs"), [("construct", True), ("beast", False)])
def test_a_power_aimed_at_an_owners_machine_in_a_fight_is_a_use_there(monkeypatch: pytest.MonkeyPatch, kind: str, theirs: bool) -> None:
    from app.apps.rpg.rules import ability_use
    from tests.unit.rpg.test_companion_powers import DART, _party
    from tests.unit.rpg.test_foe_powers import HAG, MIRA, ONE, STORM

    monkeypatch.setattr(trail, "owner_of", lambda world, place: ORIK)
    play = _party({**HAG, "powers": [STORM]}, DART)
    for _ in range(6):  # Mira's dart goes at a foe who is preparing something
        play.who()["creature_kind"] = kind
        before = play.document["simulation_state"]
        effect = ability_use.in_fight(_ability("Quell"))
        play.turn("ability", ONE, ability=effect, ability_name="Quell")
        uses = noticed.in_fight(before, play.combat, effect.power)
        assert uses[0].user_id == "player" and uses[0].on_owner is theirs
        if len(uses) > 1:
            assert uses[1].user_id == MIRA and uses[1].on_owner is theirs
            break
    else:
        raise AssertionError("Mira never used hers")

"""The party on the road, part five (docs/rpg/design/party.md, section 3; Q-184): a member scouting ahead spots what
waits on the road before it starts, and the hero goes on, goes around or waits; a camp in the wild may be come upon
in the night, and a member on watch decides whether the party is ready or caught asleep."""
from __future__ import annotations

from copy import deepcopy

from app.apps.rpg.foundation.state.changes import EncounterSpotted, SettingsChanged
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import settings, wayside
from app.apps.rpg.rules.party import scouting
from app.apps.rpg.rules import callings
from app.apps.rpg.rules.rest import rest
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.cut_short import camp_attacked
from app.apps.rpg.session.turn.acts.road import journey
from app.apps.rpg.session.turn.suggestions import suggestions
from app.apps.rpg.session.turn.travel import resolve_travel
from tests.unit.rpg.test_wayside_encounters import BAND, PEDLAR, _campaign, _dealt, _sim

ONLY = {"hostile": 0, "traveller": 0, "skirmish": 0, "situation": 0, "special": 0}


def _with(document: dict, *, role: str, stance: str) -> dict:
    """Dace in the party, with a calling and a standing order."""
    document = deepcopy(document)
    _sim(document)["world_model"]["npcs"]["npc:dace"] = {"name": "Dace", "role": role, "location_id": "loc:ash"}
    _sim(document)["player_state"]["party_state"] = {"companions": [
        {"npc_id": "npc:dace", "name": "Dace", "role": role, "hp": 22, "max_hp": 22, "status": "active",
         "kind": "companion", "stance": stance, "orders": stance}]}
    return document


def _spotted(monkeypatch) -> tuple[dict, object]:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {**ONLY, "traveller": 100})
    monkeypatch.setattr(callings, "SCOUT_AHEAD", {"scout": 100})
    document = _with(_dealt(_campaign(here="loc:ash"), PEDLAR), role="scout", stance="scout")
    went = journey(document, resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far"), document))
    return reduce(document, went.changes)[0], went


def test_a_scout_spots_what_waits_before_it_starts_and_the_hero_may_go_around_it(monkeypatch) -> None:
    document, went = _spotted(monkeypatch)
    assert _sim(document)["player_state"]["location_id"] == "loc:wood"  # the journey stops where it waits
    assert ("Dace, scouting ahead, spots A pedlar waiting on the road here before it sees you. You can go on and "
            "meet it, go around it by a longer way, or wait for it to move on.") in went.lines
    assert wayside.encounter_of(_sim(document)) == {}  # not started
    assert scouting.spotted(_sim(document))["card_id"] == "way:r1:0"
    assert scouting.spotted(_sim(document))["came_from"] == "loc:ash"  # going back there leaves it behind
    assert [row.label for row in suggestions(document)][:3] == ["Go on", "Go around", "Wait for it to move on"]
    around, lines, minutes = scouting.go_around(_sim(document))
    assert around == [EncounterSpotted()] and minutes == 15  # a quarter of the hour's road
    assert lines == ["You go around A pedlar by a longer way; it never sees you."]
    assert scouting.spotted(_sim(reduce(document, around)[0])) == {}


def test_going_on_meets_what_was_spotted_and_waiting_an_hour_lets_it_move_on(monkeypatch) -> None:
    document, _ = _spotted(monkeypatch)
    met, lines, _ = scouting.meet(_sim(document), turn_key="3")
    assert "A pedlar rests her mule by the road." in lines
    assert wayside.encounter_of(_sim(reduce(document, met)[0]))["place"] == "loc:wood"
    assert scouting.moved_on(_sim(document), []) == ([], [])  # not yet
    later = deepcopy(document)
    _sim(later)["environment"]["absolute_minutes"] += scouting.SPOTTED_LEAVES
    assert scouting.moved_on(_sim(later), []) == ([EncounterSpotted()], ["A pedlar moves on; the road here is clear."])
    assert scouting.moved_on(_sim(later), [EncounterSpotted(place="loc:wood")]) == ([], [])  # the turn it was seen


def test_with_no_scout_or_one_who_misses_it_it_starts_as_ever(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {**ONLY, "traveller": 100})
    monkeypatch.setattr(callings, "SCOUT_AHEAD", {})
    monkeypatch.setattr(callings, "SCOUT_ELSE", 0)
    document = _with(_dealt(_campaign(here="loc:ash"), PEDLAR), role="scout", stance="scout")
    went = journey(document, resolve_travel(PlannedAction(mechanic="travel", target_id="loc:far"), document))
    assert "A pedlar rests her mule by the road." in went.lines
    assert scouting.spotted(_sim(reduce(document, went.changes)[0])) == {}


def _camp(monkeypatch, *, noticed: bool) -> tuple[dict, object]:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {**ONLY, "hostile": 100})
    monkeypatch.setattr(wayside, "CAMP_SHARE", 1)
    monkeypatch.setattr(callings, "WATCH_NOTICE", {"guard": 100 if noticed else 0})
    document = _with(_dealt(_campaign(), BAND), role="guard", stance="watch")
    attacked = camp_attacked(document, rest(_sim(document), "camp"))
    assert attacked is not None
    return reduce(document, attacked.changes)[0], attacked


def test_a_camp_in_the_wild_is_come_upon_in_the_night_and_the_watch_has_the_party_ready(monkeypatch) -> None:
    document, attacked = _camp(monkeypatch, noticed=True)
    assert attacked.lines[:2] == ["In the night Dace sees them coming and wakes you: you are up and ready.",
                                  "Three riders bar the ford and name their price."]
    assert not any("copper to let you pass" in line for line in attacked.lines)  # a camp's band asks nothing
    combat = _sim(document)["combat_state"]
    assert combat["active"] is True and combat["current_actor_id"] == "player" and "toll" not in combat
    assert attacked.minutes >= 240  # half the night slept first


def test_caught_asleep_the_band_strikes_first(monkeypatch) -> None:
    document, attacked = _camp(monkeypatch, noticed=False)
    assert attacked.lines[0] == "In the night they fall on your camp while you sleep."
    log = _sim(document)["combat_state"]["combat_log"]
    assert log and str(log[0].get("actor_id")).startswith("way:")  # the foes' blows come before the hero's turn


def test_camp_encounters_come_only_in_the_wild_by_their_setting_and_never_off_in_hardcore(monkeypatch) -> None:
    monkeypatch.setattr(wayside, "BASE_CHANCE", {**ONLY, "hostile": 100})
    monkeypatch.setattr(wayside, "CAMP_SHARE", 1)
    document = _dealt(_campaign(), BAND)
    assert wayside.camp_due(_sim(document), turn_key="2") is not None
    town = deepcopy(document)
    _sim(town)["player_state"]["location_id"] = "loc:ash"  # Mara lives there
    assert wayside.camp_due(_sim(town), turn_key="2") is None
    off = reduce(document, [SettingsChanged(settings={"camp_encounters": "off"})])[0]
    assert wayside.camp_due(_sim(off), turn_key="2") is None
    hard = deepcopy(document)
    _sim(hard)["campaign_rules"]["hardcore"] = True
    assert settings.change(_sim(hard), {"camp_encounters": "off"}).refused


def test_the_watch_and_the_scout_roll_by_calling(monkeypatch) -> None:
    from app.apps.rpg.rules.fight_core import deterministic_roll

    document = _with(_campaign(), role="guard", stance="watch")
    noticed = deterministic_roll("watch_notice|npc:dace|7", 1, 100) <= callings.WATCH_NOTICE["guard"]
    assert callings.watch_notices(_sim(document), turn_key="7") == ("Dace", noticed)
    assert callings.watch_notices(_sim(_with(_campaign(), role="guard", stance="follow")), turn_key="7") == ("", False)
    scouting_baker = _with(_campaign(), role="baker", stance="scout")
    seen = deterministic_roll("scout_ahead|npc:dace|7", 1, 100) <= callings.SCOUT_ELSE
    assert callings.scout_spots(_sim(scouting_baker), turn_key="7") == ("Dace" if seen else "")

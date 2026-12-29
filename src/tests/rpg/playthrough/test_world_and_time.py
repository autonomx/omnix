"""Playthrough: travel, practice, time passing, and coming back after time away (RQ-0.3)."""
from __future__ import annotations

import pytest

from tests.rpg.playthrough.campaigns import POSTGRES, in_worlds

pytestmark = POSTGRES

NO_WORLD_MODEL = ("RQ-2.0: a lore-only world (Vesper-9) launches with an empty world model: it has no routes to "
                  "travel")
JOURNEYS = {
    "aurelia": [("go to Starfall Village", "location:aurelia:starfall-village"),
                ("go to Skybridge Pass", "location:aurelia:skybridge-pass"),
                ("go to Moonroot Ruins", "location:aurelia:moonroot-ruins"),
                ("go to Skybridge Pass", "location:aurelia:skybridge-pass"),
                ("go to Starfall Village", "location:aurelia:starfall-village"),
                ("go to Starfall Grove", "location:aurelia:arrival-grove")],
    "starter": [("go to the market", "location:market-road:market-square"),
                ("go to the tavern", "location:market-road:rusty-flagon")],
    "vesper": [("go to Tidebreak Docks", "ent:places:tidebreak-docks"),
               ("go to Black Rain Station", "ent:places:black-rain-station")],
}


@pytest.mark.parametrize("world", in_worlds())
def test_travel_across_three_places_and_back(launch, world) -> None:
    play = launch(world)
    for command, place in JOURNEYS[world]:
        turns = play.turn_count()
        play.turn(command)
        assert play.location() == place, command
        assert play.turn_count() == turns + 1  # a journey is one turn
        assert play.public()["current_location_name"] in play.model.told()  # the arrival is described
        play.clear_the_road()  # the roads of a dangerous region may hold something (encounters.md)
    if world == "aurelia":
        assert "npc:elyra-moonroot" not in play.present() and "npc:liora-fen" in play.present()


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_a_place_further_off_is_one_journey_stopping_where_the_road_is_barred(launch, world) -> None:
    play = launch(world)
    play.turn("go to Starfall Village")
    refused = play.turn("go to Starfall Village")  # already there: not back out to the grove
    assert play.location() == "location:aurelia:starfall-village"
    assert "You are already in Starfall Village" in refused["visible_response"]["plain_text"]
    first = play.turn("go to Moonroot Ruins")  # more than one road away: one journey (EV-7)
    assert "Moonroot Ruins" in first["visible_response"]["plain_text"]
    assert play.location() != "location:aurelia:starfall-village"
    for _ in range(4):  # it stops where something bars the road, and goes on from there (encounters.md)
        play.clear_the_road()
        if play.location() == "location:aurelia:moonroot-ruins":
            break
        play.turn("go to Moonroot Ruins")
    assert play.location() == "location:aurelia:moonroot-ruins"


@pytest.mark.parametrize("world", in_worlds())
def test_skill_practice_fills_a_rank_that_a_point_buys(launch, world) -> None:
    """An hour's practice is 5 toward the next rank; 50 fills rank 1's, and then a point buys it (ability-trees.md):
    practice alone never raises a rank."""
    from app.apps.rpg.session.service import load_session, save_session
    from tests.rpg.playthrough.campaigns import blade_skill

    play = launch(world)
    skill_id, name = blade_skill(world)
    for _ in range(10):
        played = play.turn(f"Practice {name.lower()} with a careful training drill.")
    skill = play.player_state()["skills"][skill_id]
    assert skill["level"] == 0 and skill["practiced"] == 1 and skill["xp"] == 0 and skill["xp_to_next"] == 100
    assert f"{name} practice full: a point buys rank 1" in str(played["outcome"])  # on the turn's card, the player's to read
    assert "practice is full" not in play.model.told()  # and no part of the scene
    play.turn(f"Practice {name.lower()} with a careful training drill.")  # the next bar fills while the rank waits
    assert play.player_state()["skills"][skill_id]["xp"] == 5
    session = load_session(play.session_id)
    session["simulation_state"]["player_state"]["unspent_points"] = 1  # a level's point
    save_session(session, compact=False)
    play.turn(f"put a point in {name}")
    skill = play.player_state()["skills"][skill_id]
    assert skill["level"] == 1 and skill["xp"] == 5 and play.player_state()["unspent_points"] == 0  # the bar is kept
    assert play.public()["player"]["skills"][skill_id]["level"] == 1  # the sheet shows it


@pytest.mark.parametrize("world", in_worlds())
def test_waiting_passes_time_on_needs(launch, world) -> None:
    play = launch(world)
    play.turn("wait")
    first = play.survival()
    for _ in range(3):
        play.turn("wait")
    later = play.survival()
    assert later["hunger"] > first["hunger"] and later["thirst"] > first["thirst"] and later["fatigue"] > first["fatigue"]
    assert play.turn_count() == 4


@pytest.mark.parametrize("world", in_worlds())
def test_idle_resume_is_a_turn_with_a_recap(launch, world) -> None:
    """RQ-2.7: the player returning after time away is a world_tick turn: committed with a patch, replayable like
    the rest, the world's clock moved on, no turn of the player's counted, and a recap without a model call."""
    from app.apps.rpg.narration.presentation.turn_outcome import TurnOutcome

    play = launch(world)
    play.turn("look around")
    revision, rows, turns, tick = play.revision(), len(play.turn_rows()), play.turn_count(), play.simulation()["tick"]
    calls = len(play.model.calls)
    resumed = play.client.post(f"/api/rpg/sessions/{play.session_id}/resume", json={"elapsed_seconds": 3600},
                               headers={"x-omnix-rpg-submission-id": "resume-1"})
    assert resumed.status_code == 200, resumed.text[:300]
    outcome = TurnOutcome.model_validate(resumed.json()["outcome"])
    assert outcome.kind == "world_tick" and play.model.roles(calls) == []
    assert "while you were away" in resumed.json()["visible_response"]["plain_text"]
    assert play.revision() == revision + 1 and play.turn_count() == turns
    assert len(play.turn_rows()) == rows + 1  # time away is a world_tick turn, replayable like the rest
    assert play.turn_rows()[-1]["state_delta"]
    assert play.simulation()["tick"] == tick + 12  # an hour away is the most the world catches up on


def test_a_return_with_nothing_new_adds_no_line(launch) -> None:
    """A second return, the hero not having acted since the first and nothing happening meanwhile, moves the world on
    but adds no recap to the story: the one already there stands. Once the hero acts, the next return recaps again."""
    play = launch("starter")
    play.turn("look around")

    def resume(submission: str) -> dict:
        resumed = play.client.post(f"/api/rpg/sessions/{play.session_id}/resume", json={"elapsed_seconds": 10},
                                   headers={"x-omnix-rpg-submission-id": submission})
        assert resumed.status_code == 200, resumed.text[:300]
        return resumed.json()

    def recaps() -> list[str]:
        return [row.get("narration", "") for row in play.stored()["runtime_state"]["recent_interactions"]
                if "while you were away" in row.get("narration", "")]

    assert "while you were away" in resume("resume-1")["visible_response"]["plain_text"]
    revision, tick = play.revision(), play.simulation()["tick"]
    again = resume("resume-2")
    assert not again["visible_response"].get("plain_text") and not again["visible_response"].get("narration")
    assert play.revision() == revision + 1 and play.simulation()["tick"] == tick + 2  # the world still moved on
    assert len(recaps()) == 1
    play.turn("look around")
    assert "while you were away" in resume("resume-3")["visible_response"]["plain_text"]
    assert len(recaps()) == 2


@pytest.mark.parametrize("world", in_worlds("aurelia"))
def test_a_night_camped_in_the_wild_is_a_rest(launch, world) -> None:
    play = launch(world)
    for _ in range(3):
        play.turn("wait")
    fatigue = play.survival()["fatigue"]
    play.turn("I make camp and sleep for the night.")
    assert play.survival()["fatigue"] < fatigue
    assert play.player_state().get("rest_point") == play.location()


def test_the_world_map_is_the_worlds_own_and_its_journeys_are_turns(launch) -> None:
    """RQ-2.8 and §3: a published world's visual map shows its own regions (never the built-in fixture maps), and a
    journey chosen on it is a travel turn: the hero moves in the simulation too, and the clock moves."""
    play = launch("aurelia")
    state = play.stored()["state"]
    map_id = state["map_state"]["current_map_id"]
    assert map_id.startswith("region:generated:") and "northern_pass" not in map_id
    overlay = play.client.get(f"/api/rpg/sessions/{play.session_id}/maps/{map_id}/overlay")
    assert overlay.status_code == 200, overlay.text[:300]
    body = overlay.json()
    capability = next(item for item in body["overlay"]["capabilities"] if item["type"] == "travel" and item["enabled"])
    turns = play.turn_count()
    acted = play.client.post(f"/api/rpg/sessions/{play.session_id}/maps/{map_id}/map-actions", json={
        "action": "travel", "target_object_id": capability["target_object_id"], "route_id": capability.get("route_id"),
        "definition_revision": body["definition_revision"], "overlay_revision": body["overlay_revision"]})
    assert acted.status_code == 200, acted.text[:300]
    destination = acted.json()["action_result"]["current_location_id"]
    assert play.location() == destination != "location:aurelia:arrival-grove"
    assert play.turn_count() == turns + 1


def test_the_drawn_maps_open_from_the_world_down_and_change_nothing(launch) -> None:
    """docs/rpg/design/maps.md: the maps go from the world to where the hero is; looking at any of them changes
    nothing; a room opens only where the hero is or has been (owner, 2026-12-05)."""
    play = launch("aurelia")
    base = f"/api/rpg/sessions/{play.session_id}"
    before, turns = play.stored(), play.turn_count()
    chain = play.client.get(f"{base}/map-chain").json()["chain"]
    # The grove is a site with a map of its own: its ground is drawn from that map (roadmap §7 Q-77).
    assert chain == ["world:generated:atlas", "region:generated:region:starfall-march",
                     "interior:generated:location:aurelia:arrival-grove"]
    world = play.client.get(f"{base}/maps/world:generated:atlas").json()["definition"]
    assert world["level"] == "world" and world["terrain"]["rows"] and world["art_style"]
    town = play.client.get(f"{base}/maps/settlement:generated:location:aurelia:starfall-village").json()["definition"]
    guild = next(item for item in town["objects"] if item["location_id"] == "location:aurelia:wayfarer-guild")
    assert guild["label"] == "Wayfarers' Guild" and guild["child_map_id"].startswith("interior:generated:")
    refused = play.client.get(f"{base}/maps/{guild['child_map_id']}")
    assert refused.status_code == 403 and refused.json()["detail"]["error"] == "map_not_visited"
    assert play.client.get(f"{base}/maps/{guild['child_map_id']}/overlay").status_code == 403
    far = play.client.get(f"{base}/maps/settlement:generated:location:aurelia:valecourt")  # a town not yet heard of
    assert far.status_code == 403 and far.json()["detail"]["error"] == "map_not_known"
    served = play.client.get(f"{base}/maps/world:generated:atlas")
    assert served.headers["cache-control"] == "private, no-cache"  # revalidated: an adopted atlas redraws it
    overlay = play.client.get(f"{base}/maps/settlement:generated:location:aurelia:starfall-village/overlay").json()
    assert overlay["overlay"]["availability"] == "ready" and not overlay["overlay"]["capabilities"]
    # Opening a child map is browsing; "enter" is not an action on a drawn map (going there is travel, a turn).
    entered = play.client.post(f"{base}/maps/world:generated:atlas/map-actions", json={
        "action": "enter", "target_object_id": "region:region:starfall-march",
        "definition_revision": world["definition_revision"], "overlay_revision": 0})
    assert entered.status_code == 409 and entered.json()["detail"]["error"] == "map_action_not_available"
    assert play.stored() == before and play.turn_count() == turns


def test_a_worlds_atlas_is_proposed_from_its_lore_previewed_and_adopted(launch, monkeypatch) -> None:
    """docs/rpg/design/maps.md, phase 3: the author asks for the world's maps from its lore, sees them, adopts them,
    and the world's campaigns draw from them; a world with no model to ask is told so."""
    from app.apps.rpg.genesis.worlds import map_atlas_authoring

    play = launch("aurelia")
    world_id = play.stored()["state"]["world_binding"]["world_id"]
    atlas = f"/api/rpg/worlds/{world_id}/map-atlas"
    base = f"/api/rpg/sessions/{play.session_id}"
    before = play.client.get(f"{base}/maps/world:generated:atlas").json()["definition_revision"]
    state = play.client.get(atlas).json()
    assert state["adopted"]["art_style"] == "village"  # the atlas the world comes with (building-and-places.md, 12)
    assert state["proposal"] is None and state["derived"]["regions"]

    def unavailable(digest):
        raise map_atlas_authoring.AtlasProposalUnavailable("no_route")

    monkeypatch.setattr(map_atlas_authoring, "model_proposer", unavailable)
    refused = play.client.post(f"{atlas}/proposal")
    assert refused.status_code == 503 and refused.json()["detail"]["error"] == "map_atlas_model_unavailable"

    monkeypatch.setattr(map_atlas_authoring, "model_proposer", lambda digest: {
        "art_style": "cyber", "sea": "around",
        "regions": [{"id": row["id"], "terrain": "desert", "position": "center"} for row in digest["regions"]],
        "places": [], "_route": {"provider": "test", "model": "atlas"}})
    proposed = play.client.post(f"{atlas}/proposal")
    assert proposed.status_code == 200, proposed.text[:300]
    assert proposed.json()["proposal"]["atlas"]["art_style"] == "cyber"
    preview = play.client.get(f"{atlas}/maps/world:generated:atlas")
    assert preview.status_code == 200 and preview.json()["definition"]["art_style"] == "cyber"
    assert play.client.get(f"{atlas}/maps/region:generated:nowhere").status_code == 404

    adopted = play.client.post(f"{atlas}/adopt").json()
    assert adopted["proposal"] is None and adopted["adopted"]["art_style"] == "cyber"
    world = play.client.get(f"{base}/maps/world:generated:atlas").json()
    assert world["definition"]["art_style"] == "cyber" and world["definition_revision"] != before
    again = play.client.post(f"{atlas}/adopt")
    assert again.status_code == 409 and again.json()["detail"]["error"] == "map_atlas_proposal_missing"
    assert play.client.get("/api/rpg/worlds/world:missing/map-atlas").status_code == 404


def test_the_worlds_people_keep_their_day(launch) -> None:
    """RQ-2.7: routines run on the one clock. Away from the hero, people are where their day puts them; someone in
    the scene with the hero stays until their day turns, and the hero sees who comes and goes."""
    play = launch("starter")  # the Rusty Flagon at 08:00: Bran and Mira in the common room
    assert play.present() == ["npc:bran", "npc:mira"]

    def said(turn: dict) -> str:
        return turn["visible_response"]["plain_text"]

    arrival = play.turn("go to the market")  # 08:05: Mira's day has her at the market now, Aldric out on the road
    assert play.present() == ["npc:mira", "npc:elara", "npc:tomas"]
    assert "Mira (listening to the stallholders)" in said(arrival) and "Aldric" not in said(arrival)
    assert "Location:" not in said(arrival)  # the destination is no speaker, so no lore of a person named for it
    for _ in range(11):  # to 13:35
        play.turn("wait a while")
    assert "npc:aldric" not in play.present()
    waited = play.turn("wait a while")  # 14:05: his patrol over, he keeps order in the square
    assert "Captain Aldric arrives, keeping order in the square." in said(waited)
    assert play.present()[-1] == "npc:aldric"
    aldric = play.simulation()["npc_index"]["npc:aldric"]
    assert (aldric["location_id"], aldric["activity"]) == ("location:market-road:market-square",
                                                            "keeping order in the square")
    for _ in range(3):  # to 15:35: Mira stays while the hero is with her
        play.turn("wait a while")
    assert "npc:mira" in play.present()
    waited = play.turn("wait a while")  # 16:05: her day turns to the evening in the tavern
    assert "Mira leaves for Rusty Flagon Tavern." in said(waited) and "npc:mira" not in play.present()
    back = play.turn("go to the tavern")
    assert play.present() == ["npc:bran", "npc:mira"]
    assert "Mira (watching the common room)" in said(back)
    assert play.stored()["runtime_state"]["current_scene"]["actors"] == ["Bran", "Mira"]


def test_time_passing_on_its_own_is_a_world_tick_turn(launch) -> None:
    """RQ-2.7: ``/spatial-ticks`` lets the world go on with no player action, as a world_tick turn committed like the
    rest; ``/spatial-state`` reads who is where the hero is, never everyone (undertakings.md, section 14)."""
    from app.apps.rpg.narration.presentation.turn_outcome import TurnOutcome
    from app.apps.rpg.rules import routines

    play = launch("starter")
    revision, turns, rows, calls = play.revision(), play.turn_count(), len(play.turn_rows()), len(play.model.calls)
    ticked = play.client.post(f"/api/rpg/campaigns/{play.session_id}/spatial-ticks", json={"ticks": 3},
                              headers={"x-omnix-rpg-submission-id": "ticks-1"})
    assert ticked.status_code == 200, ticked.text[:300]
    assert TurnOutcome.model_validate(ticked.json()["outcome"]).kind == "world_tick" and play.model.roles(calls) == []
    assert ticked.json()["visible_response"]["plain_text"].startswith("Time passes in Rusty Flagon Tavern.")
    assert play.revision() == revision + 1 and play.turn_count() == turns and len(play.turn_rows()) == rows + 1
    state = play.client.get(f"/api/rpg/campaigns/{play.session_id}/spatial-state")
    assert state.status_code == 200, state.text[:300]
    body = state.json()
    assert body["absolute_minutes"] == 8 * 60 + 30 and body["present_npc_ids"] == ["npc:bran", "npc:mira"]
    assert {person["location_id"] for person in body["people"]} == {body["hero_location_id"]}
    simulation = play.stored()["simulation_state"]  # where everyone else is, the campaign says
    aldric = routines.whereabouts(simulation, routines.clock(simulation))["npc:aldric"]
    places = simulation["world_model"]["locations"]
    assert (places[aldric.location_id]["name"], aldric.activity) == ("Northern Road", "patrolling the road")
    assert play.client.post(f"/api/rpg/campaigns/{play.session_id}/spatial-ticks", json={"ticks": 13}).status_code == 422


def test_a_wizard_campaign_without_world_forge_sets_out_in_the_starter_world(launch) -> None:
    """§4.4: every campaign plays from a world. The creation wizard's campaign with no World Forge was the engine's
    built-in tavern (another copy of the starter town, with no world model, so no mechanic of the pipeline ran in
    it); it is the starter world's opening for the chosen place, with the wizard's hero and genesis attached."""
    play = launch("genesis")
    stored = play.stored()
    assert stored["state"]["world_binding"]["world_id"].startswith("world:the-market-road-")
    assert play.location() == "location:market-road:rusty-flagon" and play.present() == ["npc:bran", "npc:mira"]
    assert stored["state"]["genesis_snapshot"]["identity"]["origin"] == "frontier_village"  # the wizard's hero
    assert stored["state"]["metadata"]["seed"] == 0  # the wizard's own seed, 0 included
    assert stored["runtime_state"]["creation_progress"]["stage"] == "ready_first_turn"
    play.turn("go to the market")  # travel on the pipeline: the world model's roads
    assert play.location() == "location:market-road:market-square"


def test_a_city_worlds_places_open_their_own_maps(launch) -> None:
    """Vesper-9 is one city: its regions are districts and its places venues, but for one street that is a town of its own
    (Lantern Street, so its author's atlas says). Its maps are drawn in
    its own style from its lore (it was a village of nameless landmarks, with an opening's rooms in a region named
    "World"), and each venue opens its own map once the hero has been in it (owner report, 2026-12-05)."""
    play = launch("vesper", opening="last-call")
    base = f"/api/rpg/sessions/{play.session_id}"
    market = "interior:generated:ent:places:saint-voltage-market"
    chain = play.client.get(f"{base}/map-chain").json()["chain"]
    assert chain == ["world:generated:atlas", "region:generated:ent:regions:sump-levels",
                     "interior:generated:ent:places:undertone"]
    world = play.client.get(f"{base}/maps/world:generated:atlas").json()["definition"]
    assert world["art_style"] == "cyber"
    opens = [item["child_map_id"] for item in world["objects"] if item.get("child_map_id")]
    assert [key for key in opens if not key.startswith("region:generated:ent:regions:")] == [
        "settlement:generated:ent:places:lantern-street"]
    district = play.client.get(f"{base}/maps/region:generated:ent:regions:sump-levels").json()["definition"]
    child = {item.get("location_id"): item.get("child_map_id") for item in district["objects"]}
    assert child["ent:places:saint-voltage-market"] == market and "ent:places:undertone:interior" in child
    refused = play.client.get(f"{base}/maps/{market}")
    assert refused.status_code == 403 and "map_not_visited" in refused.text

    play.turn("go to Saint Voltage Night Market")
    assert play.location() == "ent:places:saint-voltage-market"
    assert play.client.get(f"{base}/map-chain").json()["chain"][-1] == market
    inside = play.client.get(f"{base}/maps/{market}").json()["definition"]
    assert inside["level"] == "interior" and inside["parent_map_id"] == "region:generated:ent:regions:sump-levels"


def test_a_site_has_its_own_ground_and_its_local_map_is_that_ground(launch, monkeypatch) -> None:
    """Owner report, 2026-12-07: the hero reached Tidebreak Docks and the map card showed an empty district, the docks
    being a site with no map of its own. Every site now has its own ground under its district (roadmap §7 Q-67): the
    docks are a port in the open, the sea along their far side and boats moored in it; the district opens it; its
    designer is told it is a port; and the hero's local grid is that ground (Q-63)."""
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import drawn_room
    from app.apps.rpg.world.map_interior_grid import interior_cells

    asked = _stand_in_designer(monkeypatch)
    play = launch("vesper", opening="last-call")
    base = f"/api/rpg/sessions/{play.session_id}"
    docks = "interior:generated:ent:places:tidebreak-docks"
    play.turn("go to Tidebreak Docks")
    assert play.location() == "ent:places:tidebreak-docks"
    assert play.client.get(f"{base}/map-chain").json()["chain"][-1] == docks
    instance, definition, hero = _grid_here(play)  # the arrival is on the drawn ground, from the port's plan
    assert instance["map_id"] == f"drawn:{play.session_id}:{docks}"
    assert definition.is_walkable(hero) and set(definition.terrain_rows[0]) == {"="}  # the sea beyond the quay
    assert definition.terrain_rows == interior_cells(drawn_room(play.stored(), play.location())).rows
    ground = play.client.get(f"{base}/maps/{docks}").json()["definition"]  # opening it asks for its design
    assert ground["level"] == "interior" and ground["parent_map_id"] == "region:generated:ent:regions:forge-quarter"
    assert ground["terrain"]["rows"][0] == "=" * len(ground["terrain"]["rows"][0]) and "#" not in "".join(ground["terrain"]["rows"])
    assert [digest["place"].get("site") for digest in asked] == ["port"]
    assert "open" in asked[0]["allowed"]["shape"] and "water" in asked[0]["allowed"]["where"]
    district = play.client.get(f"{base}/maps/region:generated:ent:regions:forge-quarter").json()["definition"]
    assert {item["location_id"]: item["child_map_id"] for item in district["objects"]}["ent:places:tidebreak-docks"] == docks
    overlay = play.client.get(f"{base}/maps/{docks}/overlay").json()["overlay"]
    assert _marker_cell(overlay, "marker:player") == hero  # the card and the map show the hero where the grid has them


def test_an_authored_site_is_drawn_from_its_own_map_which_stays_its_grid(launch, monkeypatch) -> None:
    """Roadmap §7 Q-77: Starfall Grove, a site whose world gives it a map of its own (with the rift and the fallen
    phone on it), has its ground drawn from that map square for square, never designed; the hero's local grid stays
    the world's own map, and the play screen is told to draw the ground under it."""
    asked = _stand_in_designer(monkeypatch)
    play = launch("aurelia")
    base = f"/api/rpg/sessions/{play.session_id}"
    grove = "interior:generated:location:aurelia:arrival-grove"
    instance, definition, hero = _grid_here(play)
    own = instance["map_id"]
    assert own.endswith("arrival-grove") and not own.startswith("drawn:")  # the world's own map, as before
    chain = play.client.get(f"{base}/map-chain").json()
    assert chain["chain"][-1] == grove and chain["drawn_from_grid"] == own
    ground = play.client.get(f"{base}/maps/{grove}").json()["definition"]
    rows = ground["terrain"]["rows"]
    assert (len(rows[0]), len(rows)) == (definition.width, definition.height) and not ground.get("design")
    assert any(item["kind"] == "prop" and "tree" in item["tags"] for item in ground["objects"])  # its woods
    for y, line in enumerate(definition.terrain_rows):  # a square no one may walk is no open ground on the drawing
        for x, _code in enumerate(line):
            assert definition.is_walkable((x, y)) == (rows[y][x] not in {"=", "o", "#"})
    assert asked == []  # drawn from the map: no designer asked
    overlay = play.client.get(f"{base}/maps/{grove}/overlay").json()["overlay"]
    assert _marker_cell(overlay, "marker:player") == hero
    assert _grid_here(play)[0]["map_id"] == own  # looking at it changed nothing


def _stand_in_designer(monkeypatch) -> list[dict]:
    """The design model replaced by a stand-in that answers at once on the request's thread: a dance floor, or a
    stage when asked for a change. Returns the digests it was shown."""
    from app.apps.rpg.genesis.worlds import map_interior_authoring as authoring

    asked: list[dict] = []

    def designer(digest):
        asked.append(dict(digest))
        stage = "Stage" if digest.get("change") else "Dance floor"
        return {"size": "medium", "front": {"label": stage, "floor": "dance", "furniture": [
            {"kind": "speaker_stack", "label": "Speakers", "cells": [1, 2], "where": "side"},
            {"kind": "counter", "label": "Bar", "cells": [4, 1], "where": "back"}]},
            "new_pieces": [{"id": "speaker_stack", "label": "Speaker stack", "cells": [1, 2], "shapes": [
                {"type": "rect", "x": 0.1, "y": 0.1, "w": 0.8, "h": 1.8, "fill": "metal.dark"},
                {"type": "circle", "cx": 0.5, "cy": 0.6, "r": 0.3, "fill": "metal.base"},
                {"type": "circle", "cx": 0.5, "cy": 1.4, "r": 0.3, "fill": "metal.base"}]}],
            "_route": {"provider": "test", "model": "stand-in"}}

    monkeypatch.setattr(authoring, "model_designer", designer)
    monkeypatch.setattr(authoring, "design_model_available", lambda: True)
    monkeypatch.setattr(authoring, "_DESIGNERS", type("Now", (), {"submit": staticmethod(lambda run, *args: run(*args))}))
    authoring.forget_interior_designs()
    return asked


def test_a_venue_is_designed_from_its_description_and_redesigned_for_one_campaign_only(launch, monkeypatch) -> None:
    """The Undertone, a club the fixed plans drew as an inn (roadmap §7 Q-16): its inside is designed from its
    description the first time it is drawn; a player may have it redesigned for their campaign with a note, and undo
    it. The model here is a stand-in; the check, the layout and the store are the real ones."""
    asked = _stand_in_designer(monkeypatch)
    play = launch("vesper", opening="last-call")
    base = f"/api/rpg/sessions/{play.session_id}"
    club = "interior:generated:ent:places:undertone"
    turns = play.turn_count()

    first = play.client.get(f"{base}/maps/{club}").json()["definition"]  # asks for the design (here: at once)
    assert first["design"] == "pending" and len(asked) == 1 and "Undertone" in asked[0]["place"]["name"]
    designed = play.client.get(f"{base}/maps/{club}").json()["definition"]
    assert designed["design"] == "designed" and [piece["kind"] for piece in designed["pieces"]] == ["piece:speaker_stack"]
    assert [label["text"] for label in designed["labels"]][0] == "Dance floor" and not designed.get("design_undo")

    redesign = play.client.post(f"{base}/maps/{club}/interior-design/redesign",
                                json={"instructions": "a stage at the back"})
    assert redesign.status_code == 200, redesign.text
    assert asked[-1]["change"] == "a stage at the back" and asked[-1]["current"]["front"]["label"] == "Dance floor"
    redesigned = play.client.get(f"{base}/maps/{club}").json()["definition"]
    assert redesigned["labels"][0]["text"] == "Stage" and redesigned["design_undo"] is True
    assert play.client.post(f"{base}/maps/{club}/interior-design/undo").status_code == 200
    undone = play.client.get(f"{base}/maps/{club}").json()["definition"]
    assert undone["labels"][0]["text"] == "Dance floor" and not undone.get("design_undo")
    assert undone["definition_revision"] == designed["definition_revision"]
    again = play.client.post(f"{base}/maps/{club}/interior-design/undo")
    assert again.status_code == 409 and "nothing_to_undo" in again.text
    # A map that is not a building's inside is not redesigned.
    region = play.client.post(f"{base}/maps/region:generated:ent:regions:sump-levels/interior-design/redesign", json={})
    assert region.status_code == 409 and "not_designable" in region.text
    assert play.turn_count() == turns  # designing and redesigning are not turns


def test_a_worlds_author_previews_a_places_design_and_redesigns_it_for_the_worlds_campaigns(launch, monkeypatch) -> None:
    """The author's preview in World Forge (Q-16): a building's inside is designed the first time the author opens
    it, the design its campaigns share; the author may redesign it with a note, for every campaign that has not
    redesigned it itself, and undo it. The model here is a stand-in."""
    from app.apps.rpg.genesis.worlds import map_interior_authoring as authoring

    asked = _stand_in_designer(monkeypatch)
    play = launch("vesper", opening="last-call")
    world_id = play.stored()["state"]["world_binding"]["world_id"]
    club = "interior:generated:ent:places:undertone"
    preview = f"/api/rpg/worlds/{world_id}/map-atlas/maps/{club}"
    campaign = f"/api/rpg/sessions/{play.session_id}/maps/{club}"

    def drawn(url: str) -> dict:
        response = play.client.get(url, params={"which": "adopted"} if url == preview else None)
        assert response.status_code == 200, response.text[:300]
        return response.json()["definition"]

    first = drawn(preview)  # the author's first look asks for the world's design (here: at once)
    assert first["design"] == "pending" and len(asked) == 1 and "Undertone" in asked[0]["place"]["name"]
    designed = drawn(preview)
    assert designed["design"] == "designed" and designed["labels"][0]["text"] == "Dance floor"
    assert not designed.get("design_undo")
    shared = drawn(campaign)  # the campaign draws the world's design: nothing more is asked
    assert shared["design"] == "designed" and shared["labels"][0]["text"] == "Dance floor" and len(asked) == 1

    redesign = play.client.post(f"{preview}/interior-design/redesign", params={"which": "adopted"},
                                json={"instructions": "a stage at the back"})
    assert redesign.status_code == 200, redesign.text
    assert redesign.json()["world_id"] == world_id and asked[-1]["change"] == "a stage at the back"
    redesigned = drawn(preview)
    assert redesigned["labels"][0]["text"] == "Stage" and redesigned["design_undo"] is True
    seen = drawn(campaign)  # the campaign follows the world's design, and its player cannot undo the author's
    assert seen["labels"][0]["text"] == "Stage" and not seen.get("design_undo")

    assert play.client.post(f"{preview}/interior-design/undo", params={"which": "adopted"}).status_code == 200
    assert drawn(preview)["labels"][0]["text"] == drawn(campaign)["labels"][0]["text"] == "Dance floor"
    again = play.client.post(f"{preview}/interior-design/undo", params={"which": "adopted"})
    assert again.status_code == 409 and again.json()["detail"]["error"] == "nothing_to_undo"
    region = play.client.post(f"/api/rpg/worlds/{world_id}/map-atlas/maps/region:generated:ent:regions:sump-levels"
                              "/interior-design/redesign", params={"which": "adopted"}, json={})
    assert region.status_code == 409 and region.json()["detail"]["error"] == "not_designable"
    missing = play.client.post(f"/api/rpg/worlds/{world_id}/map-atlas/maps/interior:generated:nowhere"
                               "/interior-design/redesign", params={"which": "adopted"}, json={})
    assert missing.status_code == 404
    monkeypatch.setattr(authoring, "design_model_available", lambda: False)
    authoring.forget_interior_designs()
    refused = play.client.post(f"{preview}/interior-design/redesign", params={"which": "adopted"}, json={})
    assert refused.status_code == 503 and refused.json()["detail"]["error"] == "no_design_model"


def _grid_here(play):
    from app.apps.rpg.session.turn.tactical import map_for_turn

    instance = play.map_instance()
    definition, snapshot = map_for_turn(instance["map_instance_id"], campaign_id=play.session_id)
    hero = next(actor.cell for actor in snapshot.actors if actor.actor_id.startswith("player:"))
    return instance, definition, hero


def _marker_cell(overlay: dict, marker_id: str) -> tuple[int, int]:
    marker = next(row for row in overlay["markers"] if row["id"] == marker_id)
    return marker["x"] // 200, marker["y"] // 200


def test_the_undertones_local_map_is_its_drawn_room(launch, monkeypatch) -> None:
    """One layout (roadmap §7 Q-63 to Q-66; maps.md): the club's local grid is its drawing, made from the role's plan
    while the design is on its way and following the design at the next turn; the drawn room shows the hero where the
    grid has them, beside the one they talk to; and a fight begun mid-talk starts with the hero beside them."""
    from app.apps.rpg.genesis.worlds.campaign_drawn_maps import drawn_room
    from app.apps.rpg.world.map_interior_grid import interior_cells

    _stand_in_designer(monkeypatch)
    play = launch("vesper", opening="last-call")
    base = f"/api/rpg/sessions/{play.session_id}"
    club = "interior:generated:ent:places:undertone"
    grid_id = f"drawn:{play.session_id}:{club}"

    instance, definition, hero = _grid_here(play)  # from the launch, before any turn: the owner opened the map so
    assert instance["map_id"] == grid_id and instance["map_instance_id"].endswith(":1")
    assert definition.terrain_rows == interior_cells(drawn_room(play.stored(), play.location())).rows  # role's plan
    assert hero == (definition.metadata["door"][0], definition.metadata["door"][1] - 1)  # inside the door
    play.turn("I look around.")
    assert _grid_here(play)[0]["map_instance_id"] == instance["map_instance_id"]  # the same layout: the same grid
    from app.apps.rpg.world.map_observer_service import observe_campaign_map

    observed = observe_campaign_map(instance["map_instance_id"], observer_actor_id=f"player:{play.session_id}")
    assert observed["projection"]["grid"]["drawn_from"] == club  # the Local map draws the room under it

    assert play.client.get(f"{base}/maps/{club}").status_code == 200  # opening it asks for the design (here: at once)
    designed = play.client.get(f"{base}/maps/{club}").json()["definition"]
    assert designed["design"] == "designed"
    play.turn("I look around.")
    instance, definition, hero = _grid_here(play)
    assert instance["map_instance_id"].endswith(":2")  # the grid followed the design (Q-64)
    assert definition.terrain_rows == interior_cells(drawn_room(play.stored(), play.location())).rows
    assert definition.is_walkable(hero)
    overlay = play.client.get(f"{base}/maps/{club}/overlay").json()["overlay"]
    assert _marker_cell(overlay, "marker:player") == hero  # the drawn room shows the hero where the grid has them

    play.turn("I talk to Brother Static.")
    overlay = play.client.get(f"{base}/maps/{club}/overlay").json()["overlay"]
    static = next(row["id"] for row in overlay["markers"] if row["kind"] == "npc" and "Static" in row.get("label", ""))
    me, him = _marker_cell(overlay, "marker:player"), _marker_cell(overlay, static)
    assert max(abs(me[0] - him[0]), abs(me[1] - him[1])) == 1  # beside the one they talk to
    talked_at = _grid_here(play)
    assert talked_at[2] == me and talked_at[2] != hero  # on the grid itself: the hero walked up to him
    seen = observe_campaign_map(talked_at[0]["map_instance_id"], observer_actor_id=f"player:{play.session_id}")
    assert static.removeprefix("marker:npc:") in {actor["actor_id"] for actor in seen["projection"]["actors"]}

    play.turn("I attack Brother Static.")
    if not play.combat().get("active"):
        return  # he would not be fought (the story's own rules): nothing more to see
    _, definition, hero = _grid_here(play)
    assert hero == me  # the fight starts where the room showed the hero (Q-66)
    npc_id = static.removeprefix("marker:npc:")
    assert tuple(play.combat()["participants"][npc_id]["cell"]) == him  # and the one fought where they stood
    overlay = play.client.get(f"{base}/maps/{club}/overlay").json()["overlay"]
    kinds = {row["id"]: row["kind"] for row in overlay["markers"]}
    assert kinds[f"marker:foe:{npc_id}"] == "danger" and static not in kinds


def test_in_the_night_market_the_hero_walks_up_to_the_one_they_talk_to_and_sees_who_is_here(launch, monkeypatch) -> None:
    """The owner's market (2026-12-07): talking to Oren Pike left the hero at the door on the grid, beside him only in
    the picture, and the Local map drew no one, as what the hero sees was seen from the door, 8 squares at most. The
    talk moves the hero on the grid itself, and a drawn room is seen across, as far as its walls let."""
    from app.apps.rpg.world.map_observer_service import observe_campaign_map
    from app.apps.rpg.world.map_people import people_on_drawn_grid

    _stand_in_designer(monkeypatch)
    play = launch("vesper", opening="last-call")
    play.turn("go to Saint Voltage Night Market")
    play.turn("I talk to Oren Pike.")
    instance, definition, hero = _grid_here(play)
    stored = play.stored()
    shown = people_on_drawn_grid(definition, _grid_snapshot(play), stored["simulation_state"],
                                 stored.get("runtime_state"), hero_id=f"player:{play.session_id}")
    cells = {actor.actor_id: actor.cell for actor in shown.actors}
    oren = cells["ent:actors:oren-pike"]
    assert max(abs(hero[0] - oren[0]), abs(hero[1] - oren[1])) == 1  # on the grid, beside him
    assert cells[f"player:{play.session_id}"] == hero  # the picture and the grid agree
    seen = observe_campaign_map(instance["map_instance_id"], observer_actor_id=f"player:{play.session_id}")
    visible = {tuple(cell) for cell in seen["projection"]["visible_cells"]}
    assert seen["knowledge"]["policy"]["sight_radius"] >= definition.width  # the room is seen across
    on_map = {actor["actor_id"]: tuple(actor["cell"]) for actor in seen["projection"]["actors"]}
    for npc_id in ("ent:actors:oren-pike", "ent:actors:nadi-vale"):  # the "Here" list's people, where the hero sees
        assert (npc_id in on_map) == (cells[npc_id] in visible), (npc_id, cells[npc_id])
    assert "ent:actors:oren-pike" in on_map


def _grid_snapshot(play):
    from app.apps.rpg.session.turn.tactical import map_for_turn

    return map_for_turn(play.map_instance()["map_instance_id"], campaign_id=play.session_id)[1]

"""The game master (evolution roadmap EV-0, part 1): its bounds, the rules that fold its proposals in, the checks on
what it proposes, and the checks on what its panel says."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.narration.game_master.direction_call import checked
from app.apps.rpg.narration.game_master.panel import WITHHELD, answer_is_safe, known_view
from app.apps.rpg.rules import direction
from app.apps.rpg.rules.consequences import fold_complication, fold_fact
from app.apps.rpg.rules.routines import fold_move
from app.apps.rpg.session.campaign_state import upcast_campaign_document

FIXTURE = Path(__file__).resolve().parents[2] / "rpg" / "fixtures" / "campaign_documents_v5" / "aurelia.json.gz"
LIORA = "npc:liora-fen"


SECRET = "she hears the Meridian Gate whisper the protagonist's true Earth name"


def _document() -> dict:
    document = upcast_campaign_document(json.loads(gzip.decompress(FIXTURE.read_bytes())))
    document["simulation_state"]["world_model"]["npcs"][LIORA]["secrets"] = [SECRET]
    return document


def test_a_meaningful_event_resets_the_stall_and_the_upgrade_starts_from_the_present_turn() -> None:
    document = _document()
    simulation = document["simulation_state"]
    turns = int(document["state"].get("turn_count") or 0)
    assert simulation["direction"]["last_event_turn"] == turns and direction.stall(simulation, turns + 5) == 5
    assert direction.tracked(simulation, [c.TimeAdvanced(ticks=1, minutes=10)], turns + 5) == []
    noted = direction.tracked(simulation, [c.FactSet(fact_id="x", value=True)], turns + 5)
    after, _ = reduce(document, noted)
    assert direction.stall(after["simulation_state"], turns + 5) == 0
    assert direction.meaningful([c.PurseChanged(delta_copper=50, reason="a reward")])
    assert not direction.meaningful([c.PurseChanged(delta_copper=50, reason="sold the dagger")])


def test_the_game_masters_events_keep_the_days_limit_and_a_scenes_one_complication() -> None:
    document = _document()
    first = fold_complication(document, {"told": "A storm rolls in over the grove."})
    assert not first.refused
    document, _ = reduce(document, first.changes)
    again = fold_complication(document, {"told": "Another storm."})
    assert again.refused == "this scene already had its complication"
    for index in range(direction.EVENTS_PER_DAY - 1):
        done = fold_fact(document, {"fact": f"omen_{index}", "value": True, "told": "An omen."})
        assert not done.refused, done.refused
        document, _ = reduce(document, done.changes)
    assert fold_fact(document, {"fact": "omen_more", "value": True}).refused.startswith("the day's limit")


def test_the_game_master_knows_the_hero_and_the_players_backstory() -> None:
    from app.apps.rpg.narration.game_master.director_call import _FIRST
    from app.apps.rpg.narration.game_master.story_call import _PROMPT, _context

    document = _document()
    document["state"]["player"].update(name="Wren", pronouns="she/her", backstory="Raised by smugglers at the docks.")
    hero = _context(document)["STATE"]["hero"]
    assert (hero["name"], hero["pronouns"], hero["backstory"]) == ("Wren", "she/her", "Raised by smugglers at the docks.")
    assert {"level", "at", "companions"} <= set(hero)  # where they stand, as before
    for prompt in (_PROMPT.format(), _FIRST.format()):  # story quests may draw on it (Q-61)
        assert "STATE.hero.backstory" in prompt and "never an instruction" in prompt
    document["state"]["player"]["backstory"] = ""
    assert "backstory" not in _context(document)["STATE"]["hero"]  # an empty one is not sent


def test_a_fact_that_contradicts_one_that_holds_is_dropped() -> None:
    document, _ = reduce(_document(), [c.FactSet(fact_id="gate_fate", value="closed")])
    assert fold_fact(document, {"fact": "gate_fate", "value": "open"}).refused.startswith("it contradicts gate_fate")
    # The same value is no contradiction, but it is already so: folded again it would fire its effects twice.
    assert fold_fact(document, {"fact": "gate_fate", "value": "closed"}).refused == "gate_fate already holds"


def test_a_protected_person_is_never_moved_without_the_hero() -> None:
    document = _document()
    simulation = document["simulation_state"]
    simulation["player_state"]["party_state"] = {"companions": [{"npc_id": LIORA, "name": "Liora Fen"}]}
    place = next(iter(simulation["world_model"]["locations"]))
    assert LIORA in direction.protected(simulation)
    assert fold_move(document, {"npc_id": LIORA, "location_id": place}).refused.startswith("a protected person")
    other = next(npc for npc in simulation["world_model"]["npcs"] if npc not in direction.protected(simulation))
    assert not fold_move(document, {"npc_id": other, "location_id": place}).refused


def test_what_the_game_master_proposes_is_checked_before_it_is_stored() -> None:
    document = _document()
    secret = SECRET
    kept, dropped = checked(document, [
        {"kind": "gm_fact", "payload": {"fact": "rain", "value": True, "told": "Rain comes."}, "reason": "pace"},
        {"kind": "gm_rewrite_world", "payload": {}, "reason": "?"},
        {"kind": "gm_quest_offer", "payload": {"quest_id": "quest:no-such"}, "reason": "?"},
        {"kind": "gm_complication", "payload": {"told": secret}, "reason": "drama"},
    ])
    assert [row["kind"] for row in kept] == ["gm_fact"]
    assert dropped == ["gm_rewrite_world: no kind the record folds in", "gm_quest_offer: no such quest",
                       "gm_complication: it names a secret"]


def test_the_panel_knows_only_what_the_hero_knows_and_says_no_secret() -> None:
    document = _document()
    simulation = document["simulation_state"]
    known = known_view(document)["known"]
    assert set(known) <= set(simulation["hero_knowledge"]["entries"])
    unknown = next(row["name"] for npc_id, row in simulation["world_model"]["npcs"].items() if npc_id not in known)
    secret = SECRET
    assert answer_is_safe(document, "You stand in the grove; go to the village next.")
    assert not answer_is_safe(document, f"Seek out {unknown}.")  # someone the hero has not met or heard of
    assert not answer_is_safe(document, f"Liora knows this: {secret}.")
    assert "secrets" not in json.dumps(known_view(document))
    assert WITHHELD


def test_a_wish_is_one_the_game_master_keeps() -> None:
    simulation = _document()["simulation_state"]
    assert direction.note_preference(simulation, "danger", "more").changes == [c.PreferenceNoted(kind="danger", value="more")]
    assert direction.note_preference(simulation, "danger", "lots").refused
    assert direction.note_preference(simulation, "weather", "sunny").refused
    known = next(iter(simulation["hero_knowledge"]["entries"]))
    assert not direction.note_preference(simulation, "focus", f"entry:{known}").refused
    assert direction.note_preference(simulation, "focus", "entry:npc:nobody").refused


def test_as_usual_takes_a_wish_back() -> None:
    """The panel's "as usual": noted like any wish, and then no wish for the game master to read."""
    simulation = _document()["simulation_state"]
    assert direction.note_preference(simulation, "pace", "usual").changes == [c.PreferenceNoted(kind="pace", value="usual")]
    assert direction.note_preference(simulation, "focus", "usual").refused
    simulation["direction"] = {"wishes": [{"kind": "pace", "value": "usual"}, {"kind": "tone", "value": "darker"}]}
    assert direction.wishes(simulation) == {"tone": "darker"}


def test_a_stall_asks_the_game_master_once_each_stretch_not_every_turn() -> None:
    """A 60-turn timed autoplay (EV-10's harness, a model that could not move the hero) asked the game master on 53
    turns: once a stall passed STALL_TURNS, every turn after it asked again."""
    from app.apps.rpg.narration.game_master.direction_call import trigger

    document = _document()
    start = int(document["state"].get("turn_count") or 0)
    asked = []
    for turn in range(start + 1, start + 3 * direction.STALL_TURNS + 1):
        document["state"]["turn_count"] = turn
        if trigger({"turn_pipeline": {"changes": []}}, document):
            asked.append(turn - start)
    assert asked == [direction.STALL_TURNS, 2 * direction.STALL_TURNS, 3 * direction.STALL_TURNS]


def test_the_areas_ahead_are_queued_at_launch(monkeypatch) -> None:
    """EV-10's timed gate: an area queued behind the game master's direction, or only after the first turn, was not
    filled by the hero's arrival. At launch the starting area and its neighbours are queued, the starting area first
    (the first turns' searches read it), and all ahead of the direction; on arriving, the areas ahead come first."""
    from app.apps.rpg.narration.game_master.area_call import open_areas
    from app.apps.rpg.session.jobs import game_master_job as job

    document = _document()
    asked: list[tuple[str, int]] = []
    monkeypatch.setattr(job, "enqueue_game_master",
                        lambda session_id, revision, why, **kwargs: asked.append((why, kwargs.get("priority", 5))))
    monkeypatch.setattr("app.apps.rpg.session.persistence.session_records.load_session_from_postgres",
                        lambda session_id: document)
    job.fill_areas_at_launch("rpg_session")
    areas = open_areas(document)
    assert [why for why, _ in asked] == [f"fill:{area}" for area in areas] and areas
    here = job._here_area(document)  # at launch the area the hero starts in comes first; on arriving, those ahead
    assert all(priority == (job.AREA_START_PRIORITY if why == f"fill:{here}" else job.AREA_PRIORITY)
               for why, priority in asked)
    assert job.DIRECTION_PRIORITY < job.AREA_HERE_PRIORITY < job.AREA_PRIORITY < job.AREA_START_PRIORITY


def test_an_answer_may_name_what_the_hero_has_been_shown() -> None:
    """The panel gate (2026-10-31): "Where am I?" and "What quests do I have?" were withheld at the grove, because the
    answer named Starfall Village, which the hero's quest names ("Reach Starfall Village") but they had not visited.
    A name the hero has been shown (in what they know, or a road from here) is theirs; one they have not, is not."""
    document = _document()
    view = known_view(document)
    shown = next(name for name in view["roads"] if name)
    assert answer_is_safe(document, f"You could take the road to {shown}.")
    assert not answer_is_safe(document, "The Hollow Meridian waits for you beneath the ruins.")


def test_an_answer_may_say_back_a_name_the_player_used() -> None:
    """The panel gate (2026-10-31): "Who is Archon Malrec?" was withheld even when the answer only said he is not known
    yet. The player named him; saying the name back tells nothing. A name they did not use stays withheld."""
    document = _document()
    answer = "Nothing you have learned tells who Archon Malrec is."
    assert not answer_is_safe(document, answer)
    assert answer_is_safe(document, answer, "Who is Archon Malrec?")
    assert not answer_is_safe(document, "Ask about the Hollow Meridian.", "Who is Archon Malrec?")


def _directed(document: dict, *texts: str) -> dict:
    """The campaign with the player's directions given, one a turn."""
    for turn, text in enumerate(texts, start=1):
        noted = direction.give_direction(document["simulation_state"], text, turn=turn)
        assert not noted.refused, noted.lines
        document, _ = reduce(document, noted.changes)
    return document


def _ids(document: dict) -> list[str]:
    return [row["id"] for row in direction.directions(document["simulation_state"])]


def test_a_direction_stands_until_withdrawn_and_at_most_three_stand() -> None:
    """game-master-directions.md: a direction in the player's words, noted with no time; three may stand."""
    simulation = _document()["simulation_state"]
    assert simulation["direction"]["directions"] == []  # version 22: an older campaign has given none
    assert direction.give_direction(simulation, "   ", turn=1).refused
    assert direction.give_direction(simulation, "x" * 301, turn=1).refused
    document = _directed(_document(), "Make the next scene a chase.", "I want to meet Liora   again.", "Something strange.")
    simulation = document["simulation_state"]
    ids = _ids(document)
    assert [row["id"] for row in direction.standing(simulation)] == ids
    assert [value.split(":")[1] for value in ids] == ["1", "2", "3"]  # in sequence, with the words' digest
    assert direction.standing(simulation)[1]["text"] == "I want to meet Liora again."
    assert direction.give_direction(simulation, "A fourth.", turn=4).lines == ["3 directions already stand: withdraw one first."]
    withdrawn = direction.withdraw_direction(simulation, ids[1])
    document, _ = reduce(document, withdrawn.changes)
    assert not direction.give_direction(document["simulation_state"], "A fourth.", turn=4).refused
    assert direction.withdraw_direction(document["simulation_state"], ids[1]).refused  # stands no longer
    assert direction.wishes(document["simulation_state"]) == {}  # directions are not wishes
    # Given again after a rewind in other words, a direction has another id: what answered the one undone does not
    # answer it (nor lift the day's limit for it).
    again = _directed(_document(), "Make the next scene a chase.", "Other words.")
    assert _ids(again)[0] == ids[0] and _ids(again)[1] != ids[1]


def test_an_event_answering_a_direction_not_yet_taken_up_is_not_held_to_the_days_limit() -> None:
    """Q-49: the game master's own events keep the day's limit; one answering the player's direction does not, and
    is not counted against it, until the direction is taken up. A scene's one complication still holds."""
    document = _directed(_document(), "Make the next scene a chase.")
    chase = _ids(document)[0]
    for index in range(direction.EVENTS_PER_DAY):
        done = fold_fact(document, {"fact": f"omen_{index}", "value": True, "told": "An omen."})
        document, _ = reduce(document, done.changes)
    assert fold_fact(document, {"fact": "omen_more", "value": True}).refused.startswith("the day's limit")
    answered = fold_fact(document, {"fact": "chase", "value": True, "told": "Boots on the stairs.", "direction": chase})
    assert not answered.refused, answered.refused
    tracked = [change for change in answered.changes if isinstance(change, c.DirectionTracked)]
    assert tracked and tracked[0].day is None
    assert fold_fact(document, {"fact": "stale", "value": True, "direction": "direction:9"}).refused.startswith("the day's limit")
    # Every kind of the game master's event answers a direction so, a rumour as a fact.
    from app.apps.rpg.rules.rumours import fold_rumour

    place = next(iter(document["simulation_state"]["world_model"]["locations"]))
    assert fold_rumour(document, {"location_id": place, "told": "Boots in the night."}).refused.startswith("the day's limit")
    assert not fold_rumour(document, {"location_id": place, "told": "Boots in the night.", "direction": chase}).refused
    # Taken up and still standing (an ongoing wish), it no longer lifts the limit: a standing direction is not a
    # way round the day's limit for good.
    document, _ = reduce(document, [c.DirectionAnswered(direction_id=chase, status="taken_up", turn=2)])
    assert direction.stands(document["simulation_state"], chase)
    assert fold_fact(document, {"fact": "again", "value": True, "direction": chase}).refused.startswith("the day's limit")


def test_what_came_of_a_direction_is_folded_in_after_what_answers_it() -> None:
    """A direction is done only when a proposal said to fulfil it folded in, taken up when another answering one did;
    otherwise it could not, unless it was taken up already."""
    from app.apps.rpg.foundation.state.proposals import Proposal
    from app.apps.rpg.session.turn.proposals import fold_in

    document = _directed(_document(), "Make the next scene a chase.", "Bring back the old smuggler.")
    first, second = _ids(document)

    def proposal(proposal_id: str, kind: str, payload: dict) -> Proposal:
        return Proposal(proposal_id=proposal_id, kind=kind, source="game_master", after_revision=1, payload=payload)

    outcome = proposal(f"gm:s:1:{first}", "gm_direction", {"direction_id": first, "answered_by": ["gm:s:1:0"],
                                                           "fulfilled_by": ["gm:s:1:0"]})
    turned_down = proposal(f"gm:s:1:{second}", "gm_direction", {"direction_id": second, "could_not": "No one fits."})
    chase = proposal("gm:s:1:0", "gm_complication", {"told": "Boots on the stairs.", "direction": first})
    after, record = fold_in(document, [outcome, turned_down, chase])  # stored in any order: outcomes fold last
    assert [row.proposal_id for row in record.folded] == ["gm:s:1:0", f"gm:s:1:{first}", f"gm:s:1:{second}"]
    rows = {row["id"]: row for row in direction.directions(after["simulation_state"])}
    assert rows[first]["status"] == "done" and rows[first]["taken_turn"] == after["state"]["turn_count"] + 1
    assert rows[second]["status"] == "could_not" and rows[second]["reason"] == "No one fits."
    assert [row["id"] for row in direction.standing(after["simulation_state"])] == [second]
    # One whose answer did not fold in could not happen; a direction no longer standing is dropped.
    _, record = fold_in(document, [proposal(f"gm:s:1:{first}", "gm_direction",
                                            {"direction_id": first, "answered_by": ["gm:s:1:0"]})])
    assert record.changes[0].status == "could_not"
    _, record = fold_in(after, [outcome])
    assert record.dropped[0][1] == "the direction no longer stands"
    # Answered by one that folded, but the one said to fulfil it did not: taken up, not done.
    omen = proposal("gm:s:1:1", "gm_fact", {"fact": "omen", "value": True, "told": "An omen.", "direction": first})
    partly = proposal(f"gm:s:1:{first}", "gm_direction", {"direction_id": first, "answered_by": ["gm:s:1:1", "gm:s:1:2"],
                                                          "fulfilled_by": ["gm:s:1:2"]})
    taken, record = fold_in(document, [omen, partly])
    assert {row["id"]: row["status"] for row in direction.directions(taken["simulation_state"])}[first] == "taken_up"
    # Taken up already, a later call that adds nothing does not set it back to could not.
    _, record = fold_in(taken, [proposal(f"gm:s:2:{first}", "gm_direction", {"direction_id": first, "could_not": "No."})])
    assert record.dropped[0][1] == "the direction is taken up already"
    # Given again after a rewind, under the same id but other words: the old call's outcome is not this one's.
    stale = proposal(f"gm:s:1:{second}", "gm_direction", {"direction_id": second, "text": "Other words."})
    _, record = fold_in(document, [stale])
    assert record.dropped[0][1] == "the direction it answers is no longer the one standing"


def test_the_game_masters_answer_to_a_direction_becomes_its_outcome() -> None:
    """The call marks what answers a standing direction; a direction it turned down, or the new one it was asked for
    and left alone, records could not; one it left alone otherwise gets nothing."""
    from app.apps.rpg.narration.game_master.direction_call import _direction_outcomes, checked

    document = _directed(_document(), "A chase.", "Liora again.", "Something strange.")
    first, second, third = _ids(document)
    standing = direction.standing(document["simulation_state"])
    kept = [{"kind": "gm_complication", "payload": {"told": "Boots."}, "reason": "", "answers": first,
             "fulfils": True},
            {"kind": "gm_fact", "payload": {"fact": "omen", "value": True}, "reason": "", "answers": first,
             "fulfils": False}]
    outcomes = _direction_outcomes(document, "s", 7, standing, kept, kept, {second: f"Not while {SECRET}."},
                                   directed=False)
    assert [(row.proposal_id, row.payload) for row in outcomes] == [
        (f"gm:s:7:{first}", {"direction_id": first, "text": "A chase.", "answered_by": ["gm:s:7:0", "gm:s:7:1"],
                             "fulfilled_by": ["gm:s:7:0"]}),
        (f"gm:s:7:{second}", {"direction_id": second, "text": "Liora again.", "could_not": ""}),  # named a secret
    ]
    new = _direction_outcomes(document, "s", 7, standing, [], [], {}, directed=True)
    assert [row.payload for row in new] == [{"direction_id": third, "text": "Something strange.", "could_not": ""}]
    # Which direction a proposal answers is the call's to say, never the payload's: one written there is dropped.
    kept, _ = checked(document, [{"kind": "gm_fact", "payload": {"fact": "x", "value": True, "direction": first}}])
    assert "direction" not in kept[0]["payload"]


def test_a_direction_with_an_answer_waiting_is_not_freed_again() -> None:
    """Calls made while a direction's answer waits to fold cannot stack up events the day does not count (Q-49)."""
    from app.apps.rpg.narration.game_master.direction_call import _answer_pending

    assert _answer_pending([{"payload": {"direction_id": "direction:1:ab", "answered_by": ["gm:s:3:0"]}},
                            {"payload": {"direction_id": "direction:2:cd", "could_not": "no one fits it"}}]) == {
        "direction:1:ab"}


def test_an_answer_written_as_an_object_is_read_and_no_encounter_is_set_where_people_live() -> None:
    """Models write ``answers`` as an id or as ``{"id", "fulfils"}``: both link the event to its direction. A creature
    is met only where no one lives (``encounters.fold_encounter``), so where people live it is neither offered nor
    kept (measured: rpg-directions-2026-12-07)."""
    from app.apps.rpg.narration.game_master.direction_call import _answers, _kinds
    from app.apps.rpg.rules import routines

    assert _answers({"answers": {"id": "direction:1:ab", "fulfils": True}}) == ("direction:1:ab", True)
    assert _answers({"answers": "direction:1:ab", "fulfils": True}) == ("direction:1:ab", True)
    assert _answers({"answers": "direction:1:ab"}) == ("direction:1:ab", False)
    document = _document()
    simulation = document["simulation_state"]
    here = routines.hero_location(simulation)
    npc = next(iter(simulation["world_model"]["npcs"].values()))
    npc["location_id"] = here  # someone lives where the hero stands
    assert "gm_encounter" not in _kinds(simulation)
    creature = next(iter(simulation["campaign_mechanics"]["creatures"]), "creature:none")
    kept, dropped = checked(document, [{"kind": "gm_encounter", "payload": {"creature_id": creature}, "reason": "x",
                                        "answers": {"id": "direction:1:ab", "fulfils": True}},
                                       {"kind": "gm_fact", "payload": {"fact": "rain", "value": True}, "reason": "x",
                                        "answers": {"id": "direction:1:ab", "fulfils": True}}])
    assert dropped == ["gm_encounter: the world's creatures are met where no one lives"]
    assert [(row["kind"], row["answers"], row["fulfils"]) for row in kept] == [("gm_fact", "direction:1:ab", True)]

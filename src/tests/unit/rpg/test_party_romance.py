"""Affection and romance (docs/rpg/design/party.md, section 10, build step 8): who is open to it, what moves affection
and under which caps, the relation row that keeps it, and the upgrade that gives an older campaign its fields."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.affection import affection_held, gained_today, romance_held
from app.apps.rpg.rules.dialogue import disposition, profiles
from app.apps.rpg.rules.party import romance
from app.apps.rpg.rules.party.deeds import DEED, JOINED
from app.apps.rpg.rules.people_memory import today
from app.apps.rpg.session.upgrades.romance import upgrade_romance

from tests.unit.rpg.test_party_stories import _party, _personal_row
from tests.unit.rpg.test_story_quests import DAY, LIORA, ORIK, _apply, _clock, _document, _sim


def _profile(document: dict, **fields) -> dict:
    _sim(document)["world_model"]["npcs"][LIORA]["profile"].update(fields)
    return document


def _moved(document: dict, changes: list) -> list[tuple[str, int]]:
    made, lines = romance.romance_consequences(_sim(document), changes)
    assert lines == []
    return [(change.reason, change.delta) for change in made if isinstance(change, c.AffectionChanged)]


def _moved_only(document: dict, changes: list) -> list[tuple[str, int]]:
    """The affection moves alone, whatever else the turn tells."""
    made, _ = romance.romance_consequences(_sim(document), changes)
    return [(change.reason, change.delta) for change in made if isinstance(change, c.AffectionChanged)]


def _step(document: dict, changes: list) -> dict:
    made, _ = romance.romance_consequences(_sim(document), changes)
    return _apply(document, made)


def _day(document: dict) -> int:
    return today(_sim(document))


def _flirt(points: int, npc_id: str = LIORA, day: int = 1) -> c.MannerLanded:
    return c.MannerLanded(npc_id=npc_id, manner="flirting", points=points, day=day)


def _talk(npc_id: str = LIORA, manner: str = "") -> c.DialogueExchanged:
    return c.DialogueExchanged(npc_id=npc_id, name="Liora Fen", player_line="hi", npc_line="hello", manner=manner)


# -- who is open to it ---------------------------------------------------------------------------------------------

def test_flirting_with_someone_closed_or_taken_lands_as_a_sore_spot_whatever_their_spots() -> None:
    document = _profile(_party(_document()), soft_spots=["flirting"])
    simulation = _sim(document)
    assert disposition.manner_points(profiles.profile_of(simulation, LIORA), "flirting") == 1
    for closed in ("closed", "taken"):
        _profile(document, romance=closed)
        profile = profiles.profile_of(simulation, LIORA)
        assert not profiles.open_to_romance(profile)
        assert disposition.manner_points(profile, "flirting") == -1
        landed = disposition.manner_landed(simulation, LIORA, "flirting")
        assert landed is not None and landed.points == -1
        assert _moved(document, [landed, _talk(manner="flirting")]) == []  # no affection for one closed to it


def test_a_profile_keeps_only_the_three_romance_values_and_no_exclusive_value_means_exclusive() -> None:
    document = _party(_document())
    profile = profiles.profile_of(_sim(document), LIORA)
    assert profile.romance == "" and profiles.open_to_romance(profile) and profiles.is_exclusive(profile)
    assert profiles.missing_fields(profile) == ("romance", "exclusive")  # her leanings are written
    _profile(document, romance="Married", exclusive="no")
    profile = profiles.profile_of(_sim(document), LIORA)
    assert profile.romance == "" and profile.exclusive is None
    _profile(document, romance="taken", exclusive=False)
    profile = profiles.profile_of(_sim(document), LIORA)
    assert profile.romance == "taken" and not profiles.is_exclusive(profile)
    assert profiles.missing_fields(profile) == ()
    assert profiles.as_record(profile)["romance"] == "taken" and profiles.as_record(profile)["exclusive"] is False


def test_an_extension_gives_only_what_the_profile_lacks_and_the_authors_values_win() -> None:
    assert profiles.checked_extension({"leanings": {}}, ("romance", "exclusive")) == (
        {}, "romance is not open, closed or taken")
    assert profiles.checked_extension({"romance": "open", "exclusive": "yes"}, ("romance", "exclusive")) == (
        {"romance": "open"}, "")
    assert profiles.checked_extension({"leanings": {"mercy": "for"}, "romance": "closed", "exclusive": False}) == (
        {"leanings": {"mercy": "for"}, "romance": "closed", "exclusive": False}, "")
    document = _profile(_party(_document()), exclusive=False)  # the author set exclusive, not romance
    payload = {"npc_id": LIORA, "fields": {"leanings": {"gain": "for"}, "romance": "open", "exclusive": True}}
    folded = profiles.fold_profile_extension(document, payload)
    assert [change.fields for change in folded.changes] == [{"romance": "open"}]
    document = _apply(document, folded.changes)
    profile = profiles.profile_of(_sim(document), LIORA)
    assert profile.romance == "open" and profile.exclusive is False and dict(profile.leanings) == {"loyalty": "for"}
    assert profiles.fold_profile_extension(document, payload).refused


# -- what moves affection ------------------------------------------------------------------------------------------

def test_a_flirt_moves_affection_once_a_day_by_how_it_landed() -> None:
    document = _party(_document())
    assert _moved(document, [_flirt(1), _talk(manner="flirting")]) == [("flirt", 3), ("talk", 2)]  # not the +1
    assert _moved(document, [_flirt(-1)]) == [("flirt", -3)]
    assert _moved(document, [_talk(manner="flirting")]) == [("flirt", 1), ("talk", 2)]  # neither way: +1
    document = _step(document, [_flirt(1)])
    assert affection_held(_sim(document)["relationship_state"][LIORA]) == 3
    assert _moved(document, [_talk(manner="flirting")]) == [("talk", 2)]  # the flirt counted today
    document = _clock(document, _sim(document)["environment"]["absolute_minutes"] + DAY)
    assert _moved(document, [_flirt(1)]) == [("flirt", 3)]  # a new day


def test_a_talk_counts_only_with_a_member_at_friend() -> None:
    assert _moved(_party(_document(), trust=30), [_talk()]) == []  # at ease
    assert _moved(_party(_document()), [_talk()]) == [("talk", 2)]
    document = _party(_document())
    _sim(document)["player_state"]["party_state"]["companions"] = []
    assert _moved(document, [_talk()]) == []  # not of the party


def test_three_fights_won_in_a_day_add_one_and_a_day_of_everything_stops_at_eight() -> None:
    document = _party(_document())
    fought = c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=2, reason="fought_beside")
    for _ in range(3):
        document = _step(document, [fought])
    assert affection_held(_sim(document)["relationship_state"][LIORA]) == 1
    document = _party(_document())
    quest = _personal_row(document)
    gift = c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=2, reason="gift:item:charm")
    step = c.QuestStepCompleted(quest_id=quest["quest_id"], stage=1)
    day = [_flirt(1), _talk(), fought, gift, step]  # 3 + 2 + 1 + 2 + 3 = 11
    assert _moved(document, day) == [("flirt", 3), ("talk", 2), ("fight", 1), ("gift", 2)]  # 8: the step has no room
    document = _step(document, day)
    assert gained_today(_sim(document)["relationship_state"][LIORA], _day(document))[0] == 8
    loss = c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=-4, reason=DEED, deed="lie")
    assert _moved(document, [loss]) == [("deed", -2)]  # losses have no daily limit


def test_deeds_move_half_the_bond_toward_zero_within_the_turns_cap_and_joining_adds_nothing() -> None:
    document = _party(_document())

    def deed(delta: int, kind: str = "lie") -> c.RegardChanged:
        return c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=delta, reason=DEED, deed=kind)

    assert _moved(document, [deed(-4)]) == [("deed", -2)]
    assert _moved(document, [deed(3)]) == [("deed", 1)]
    assert _moved(document, [deed(3), deed(3), deed(3)]) == [("deed", 3)]
    assert _moved(document, [deed(-4), deed(-4), deed(-4)]) == [("deed", -5)]
    joined = c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=5, reason=JOINED)
    assert _moved(document, [joined, c.RegardChanged(npc_id=LIORA, delta=-2, reason="unpaid")]) == []


def test_their_story_moves_affection_at_its_steps_its_end_and_when_abandoned() -> None:
    document = _party(_document())
    quest_id = _personal_row(document)["quest_id"]
    assert _moved(document, [c.QuestStatusChanged(quest_id=quest_id, status="completed")]) == [("story_end", 8)]
    assert _moved(document, [c.QuestStatusChanged(quest_id=quest_id, status="abandoned")]) == [("story_abandoned", -10)]
    assert _moved(document, [c.QuestStatusChanged(quest_id=quest_id, status="failed")]) == []


def test_affection_is_the_persons_and_leaving_and_rejoining_keep_it() -> None:
    document = _step(_party(_document()), [_flirt(1)])
    document = _apply(document, [c.CompanionLeft(npc_id=LIORA, reason="dismissed")])
    assert affection_held(_sim(document)["relationship_state"][LIORA]) == 3
    assert _moved(document, [_flirt(1, day=_day(document))]) == []  # the day's flirt is counted, member or not
    assert _moved(_clock(document, _sim(document)["environment"]["absolute_minutes"] + DAY), [_flirt(1)]) == [
        ("flirt", 3)]  # anyone open can be courted through talk


def test_nothing_moves_while_the_romance_setting_is_off() -> None:
    document = _party(_document())
    _sim(document)["campaign_rules"] = {"settings": {"romance": "off"}}
    assert _moved(document, [_flirt(1), _talk()]) == []


# -- the relation row ----------------------------------------------------------------------------------------------

def test_the_row_keeps_affection_between_0_and_100_and_a_first_row_gets_the_defaults() -> None:
    document = _party(_document())
    _sim(document)["relationship_state"].pop(ORIK, None)
    document = _apply(document, [c.RegardChanged(npc_id=ORIK, name="Orik", delta=4)])
    row = _sim(document)["relationship_state"][ORIK]
    assert row["affection"] == 0 and row["romance"] == {"stage": "none", "since": 0, "until": 0, "history": []}
    document = _apply(document, [c.AffectionChanged(npc_id=ORIK, delta=-5, reason="flirt", day=2),
                                 c.AffectionChanged(npc_id=LIORA, delta=100, reason="deed", day=2),
                                 c.AffectionChanged(npc_id=LIORA, delta=7, reason="talk", day=2)])
    relations = _sim(document)["relationship_state"]
    assert affection_held(relations[ORIK]) == 0 and affection_held(relations[LIORA]) == 100
    assert gained_today(relations[LIORA], 2) == (107, frozenset({"deed", "talk"}))
    assert gained_today(relations[ORIK], 2) == (0, frozenset({"flirt"}))  # a loss counts its source
    assert gained_today(relations[LIORA], 3) == (0, frozenset())
    document = _apply(document, [c.RomanceStageChanged(npc_id=LIORA, stage="interested", day=3),
                                 c.RomanceEnded(npc_id=LIORA, by="them", reason="affection", day=4, until=34)])
    held = romance_held(_sim(document)["relationship_state"][LIORA])
    assert (held["stage"], held["since"], held["until"]) == ("none", 4, 34)
    assert [row.get("stage") or row.get("ended") or row.get("reason") for row in held["history"]] == [
        "deed", "talk", "interested", "them"]


def test_an_older_campaign_upgrades_every_relation_row_and_keeps_what_a_row_has() -> None:
    document = _party(_document())
    relations = _sim(document)["relationship_state"]
    relations[ORIK] = {"trust": -5, "history": [], "affection": 12,
                       "romance": {"stage": "interested", "since": 2, "until": 0, "history": []}}
    upgrade_romance(document)
    assert relations[LIORA]["affection"] == 0 and relations[LIORA]["romance"]["stage"] == "none"
    assert relations[LIORA]["trust"] == 45
    assert relations[ORIK]["affection"] == 12 and relations[ORIK]["romance"]["stage"] == "interested"


# -- stages, the ask and endings (part b) --------------------------------------------------------------------------

def _romance(document: dict, *, stage: str = "none", affection: int = 0, trust: int = 45, since: int = 0,
             until: int = 0) -> dict:
    _sim(document)["relationship_state"][LIORA] = {
        "trust": trust, "history": [], "affection": affection,
        "romance": {"stage": stage, "since": since, "until": until, "history": []}}
    return document


def _stage(document: dict) -> str:
    return romance.stage_of(_sim(document), LIORA)


def test_interest_comes_by_itself_at_twenty_goes_below_it_and_waits_out_an_ending() -> None:
    document = _romance(_party(_document()), affection=18)
    made, lines = romance.romance_consequences(_sim(document), [_flirt(1)])
    assert [change.type for change in made] == ["affection_changed", "romance_stage_changed"]
    assert made[1].stage == "interested" and lines == ["Liora Fen has grown fond of you."]
    document = _romance(_party(_document()), affection=18, until=_day(document) + 5)
    assert [change.type for change in romance.romance_consequences(_sim(document), [_flirt(1)])[0]] == [
        "affection_changed"]  # too soon after an ending
    document = _romance(_party(_document()), stage="interested", affection=21)
    made, _ = romance.romance_consequences(_sim(document), [_flirt(-1)])
    assert made[-1] == c.RomanceStageChanged(npc_id=LIORA, name="Liora Fen", stage="none", day=_day(document))


def test_asking_to_court_wants_friend_and_forty_and_is_decided_by_code() -> None:
    document = _romance(_party(_document()), stage="interested", affection=40)
    outcome = romance.ask(_sim(document), LIORA)
    assert [change.stage for change in outcome.changes] == ["courting"] and not outcome.refused
    assert romance.ask(_sim(_romance(_party(_document()), stage="interested", affection=40, trust=30)), LIORA).lines == [
        "Liora Fen is not ready for that: they don't know you well enough yet."]
    held = romance.ask(_sim(_romance(_party(_document()), stage="interested", affection=39)), LIORA)
    assert held.changes == [] and held.lines == [
        "Liora Fen is not ready for that: they are nearly sure; a day or two more like these, and ask again."]
    assert romance.ask(_sim(_romance(_party(_document()), affection=10)), LIORA).lines == [
        "Liora Fen is not ready for that: they don't feel that way about you."]
    closed = _profile(_romance(_party(_document()), stage="interested", affection=60), romance="taken")
    assert romance.ask(_sim(closed), LIORA).changes == []
    off = _romance(_party(_document()), stage="interested", affection=40)
    _sim(off)["campaign_rules"] = {"settings": {"romance": "off"}}
    assert romance.ask(_sim(off), LIORA).refused


def test_courting_goes_no_further_by_asking_and_a_partner_away_goes_no_further_at_all() -> None:
    document = _romance(_party(_document()), stage="courting", affection=90, trust=90)
    assert romance.ask(_sim(document), LIORA).lines == [
        "Liora Fen is not ready for that: it will grow in its own time, in quiet moments together."]
    away = _romance(_party(_document(), waiting_at="loc:somewhere"), stage="together", affection=90, trust=90)
    _sim(away)["present_npc_state"] = {"present_npc_ids": [LIORA]}
    assert romance.ask(_sim(away), LIORA).lines == [
        "Liora Fen is not ready for that: it can go no further while they are not travelling with you."]


def test_a_vow_wants_eighty_devoted_and_their_story_behind_them() -> None:
    def asked(document: dict) -> list[str]:
        return romance.ask(_sim(document), LIORA).lines

    together = {"stage": "together", "affection": 80, "trust": 75}
    assert asked(_romance(_party(_document()), **{**together, "affection": 79})) == [
        "Liora Fen is not ready for that: they are nearly sure; a day or two more like these, and ask again."]
    assert asked(_romance(_party(_document()), **{**together, "affection": 62})) == [  # how far off it is, and what helps
        "Liora Fen is not ready for that: they aren't that sure of their feelings yet; honest talk, quiet evenings, "
        "dangers shared and what you do for others will tell them."]
    assert asked(_romance(_party(_document()), **{**together, "trust": 60})) == [
        "Liora Fen is not ready for that: their trust in you is not that deep yet."]
    assert asked(_romance(_party(_document()), **together)) == [  # the game master's stories are on: one will come
        "Liora Fen is not ready for that: what they carry of their own is not behind them yet."]
    document = _romance(_party(_document()), **together)
    _personal_row(document, status="abandoned")
    assert asked(document) == ["Liora Fen is not ready for that: you abandoned what they asked of you."]
    for over in ("completed", "failed"):  # it ended, well or badly: it is behind them
        document = _romance(_party(_document()), **together)
        _personal_row(document, status=over)
        assert [change.stage for change in romance.ask(_sim(document), LIORA).changes] == ["committed"], over
    # No story can exist for her (none authored, the stories off): thirty days together stand in for it.
    document = _romance(_party(_document(story_quests=False)), **together)
    day = _day(document)
    _romance(document, **together, since=day - 29)
    assert asked(document) == ["Liora Fen is not ready for that: you have not been together long enough."]
    _romance(document, **together, since=day - 30)
    assert [change.stage for change in romance.ask(_sim(document), LIORA).changes] == ["committed"]


def test_parting_ends_it_for_thirty_days_and_a_member_below_friend_leaves_heartbroken() -> None:
    document = _romance(_party(_document()), stage="courting", affection=50)
    outcome = romance.part(_sim(document), LIORA)
    day = _day(document)
    assert outcome.changes == [c.RomanceEnded(npc_id=LIORA, name="Liora Fen", by="hero", reason="parted", day=day,
                                              until=day + 30)]
    assert outcome.lines[-1] == "Liora Fen stays with you, but it hurts, and they don't hide it."
    hurt = romance.part(_sim(_romance(_party(_document()), stage="together", affection=50, trust=30)), LIORA)
    assert [change.type for change in hurt.changes] == ["romance_ended", "companion_left"]
    assert hurt.changes[1].reason == "heartbreak"
    assert romance.part(_sim(_romance(_party(_document()))), LIORA).refused
    document = _apply(document, outcome.changes)
    assert _stage(document) == "none"
    assert romance.ask(_sim(document), LIORA).lines == ["Liora Fen is not ready for that: it is too soon after it ended."]


def test_they_end_it_when_affection_falls_below_twenty_or_after_a_breaking_deed() -> None:
    document = _romance(_party(_document()), stage="courting", affection=21)
    loss = c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=-4, reason=DEED, deed="lie")
    made, lines = romance.romance_consequences(_sim(document), [loss])
    assert [(change.type, getattr(change, "reason", "")) for change in made] == [
        ("affection_changed", "deed"), ("romance_ended", "affection")]
    assert lines[0] == "Liora Fen ends what was between you."
    document = _romance(_party(_document()), stage="together", affection=70)
    broken = [c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=-30, reason="breaking_deed", deed="attack"),
              c.CompanionLeft(npc_id=LIORA, reason="breaking_deed")]
    made, _ = romance.romance_consequences(_sim(document), broken)
    assert [(change.type, change.reason) for change in made] == [("romance_ended", "breaking_deed")]  # gone already


def test_a_party_reading_with_romance_plans_the_romance_mechanic() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn.planning import plan_action

    reading = IntentCandidate(family="party", target_id=LIORA, target_kind="person", confidence=0.9,
                              slots=ReadingSlots(romance="ask"))
    planned = plan_action(reading)
    assert (planned.mechanic, planned.target_id, planned.reason) == ("romance", LIORA, "romance_ask")


def test_asking_in_a_turn_commits_the_stage_and_tells_the_answer() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots
    from app.apps.rpg.session.turn import TurnRequest, plan_action, run_planned_turn
    from app.apps.rpg.session.turn.resolution import resolve_turn

    from tests.unit.rpg.test_turn_pipeline_steps import _campaign

    wren = "npc:wren"
    campaign = _campaign(relationship_state={wren: {"trust": 45, "history": [], "affection": 45, "romance": {
        "stage": "interested", "since": 1, "until": 0, "history": []}}})
    reading = IntentCandidate(family="party", target_id=wren, target_kind="person", confidence=0.9,
                              slots=ReadingSlots(romance="ask"))
    planned = plan_action(reading)
    text = "Wren, will you let me court you?"
    result = run_planned_turn(campaign, request=TurnRequest(kind="player_text", session_id="rpg_test", text=text),
                              planned=planned, reading=reading, resolution=resolve_turn(planned, campaign, text))
    assert "romance_stage_changed" in [change["type"] for change in result["turn_pipeline"]["changes"]]
    assert romance.stage_of(result["session"]["simulation_state"], wren) == "courting"


# -- scenes, jealousy and what is told (part c) --------------------------------------------------------------------

REST = c.RestTaken(location_id="loc:camp")


def _with_orik(document: dict, **romance_row) -> dict:
    simulation = _sim(document)
    simulation["player_state"]["party_state"]["companions"].append(
        {"npc_id": ORIK, "name": "Orik Stonewake", "role": "smith", "hp": 100, "max_hp": 100, "status": "active",
         "kind": "companion", "wage": 0, "joined_for": "", "joined_at": 1, "warned_at": 0, "offer_made": False})
    simulation["relationship_state"][ORIK] = {"trust": 45, "history": [], "affection": 0,
                                              "romance": {"stage": "none", "since": 0, "until": 0, "history": []},
                                              **romance_row}
    return document


def _types(made: list) -> list[str]:
    return [change.type for change in made]


def test_a_rest_holds_the_pending_scene_and_together_comes_only_with_it() -> None:
    document = _romance(_party(_document()), stage="courting", affection=60)
    assert _types(romance.romance_consequences(_sim(document), [])[0]) == []  # no occasion: no scene
    made, lines = romance.romance_consequences(_sim(document), [REST])
    assert _types(made) == ["romance_stage_changed", "romance_scene", "party_reacted", "affection_changed"]
    assert made[0].stage == "together" and made[2].scene == "together" and lines == [
        "You and Liora Fen have a quiet moment together."]
    document = _apply(document, made)
    assert _stage(document) == "together" and romance.scene_due(_sim(document), [REST]) is None
    reaction = _sim(document)["player_state"]["party_state"]["reaction"]
    assert reaction["scene"] == "together" and "quiet moment alone" in reaction["about"]
    from app.apps.rpg.narration.lore_links import member_reaction

    assert member_reaction(_sim(document))["scene"] == "together"
    # A stage reached by asking has its own scene at the next rest; a member who already spoke this turn holds it.
    document = _romance(_party(_document()), stage="courting", affection=45)
    assert romance.scene_due(_sim(document), [REST]) == (LIORA, "courting")
    spoke = c.PartyReacted(npc_id=LIORA, about="hungry")
    assert _types(romance.romance_consequences(_sim(document), [REST, spoke])[0]) == []


def test_a_quiet_hour_together_adds_three_once_a_day_to_a_romance_begun() -> None:
    def couple(stage: str = "together") -> dict:
        document = _romance(_party(_document()), stage=stage, affection=70)
        _sim(document)["relationship_state"][LIORA]["romance"]["scene"] = stage  # its scene is had
        return document

    def later(document: dict, minutes: int) -> dict:
        return _clock(document, _sim(document)["environment"]["absolute_minutes"] + minutes)

    document = couple()
    assert romance.romance_consequences(_sim(document), [REST]) == ([], [])  # not a word between them: no such hour
    document = later(_step(document, [_talk()]), DAY)  # they talked, and slept past midnight
    made, lines = romance.romance_consequences(_sim(document), [REST])
    assert [(change.reason, change.delta) for change in made] == [("quiet", 3)]
    assert lines == ["You and Liora Fen keep a quiet hour to yourselves."]
    document = _apply(document, made)
    assert romance.romance_consequences(_sim(document), [REST, _talk()])[1] == []  # once a day
    assert affection_held(_sim(document)["relationship_state"][LIORA]) == 75  # 70, the talk's 2 and this
    assert _moved_only(later(document, 2 * DAY), [REST]) == []  # the talk is long past
    assert _moved_only(couple("interested"), [REST, _talk()]) == [("talk", 2)]  # nothing begun yet
    waiting = couple()
    _sim(waiting)["player_state"]["party_state"]["companions"][0]["waiting_at"] = "loc:mill"
    assert _moved_only(waiting, [REST, _talk()]) == []


def test_a_camp_scene_is_the_days_quiet_hour_and_keeps_to_the_days_most() -> None:
    document = _romance(_party(_document()), stage="courting", affection=60)
    made, lines = romance.romance_consequences(_sim(document), [REST, _flirt(1), _talk()])
    felt = [(change.reason, change.delta) for change in made if isinstance(change, c.AffectionChanged)]
    assert felt == [("flirt", 3), ("talk", 2), ("quiet", 3)] and len(lines) == 1  # 8, the day's most
    gift = c.RegardChanged(npc_id=LIORA, name="Liora Fen", delta=2, reason="gift:item:charm")
    felt = _moved_only(document, [REST, _flirt(1), _talk(), gift])
    assert felt == [("flirt", 3), ("talk", 2), ("gift", 2), ("quiet", 1)]


def test_a_pending_scene_takes_the_rests_one_call_from_banter() -> None:
    from app.apps.rpg.rules.party.deeds import party_deeds

    def banter(document: dict, revision: int) -> bool:
        made, _ = party_deeds(_sim(document), [REST], revision=revision)
        return any(isinstance(change, c.PartyReacted) and change.with_id for change in made)

    def party(stage: str) -> dict:
        document = _with_orik(_romance(_party(_document()), stage=stage, affection=45))
        _sim(document)["campaign_rules"] = {"settings": {"banter": "more"}}
        return document

    revision = next(turn for turn in range(1, 40) if banter(party("none"), turn))  # a rest that brings talk
    document = party("courting")
    assert not banter(document, revision)
    made, _ = party_deeds(_sim(document), [REST], revision=revision)
    scened, _ = romance.romance_consequences(_sim(_apply(document, made)), [REST, *made])
    assert [change.scene for change in scened if isinstance(change, c.PartyReacted)] == ["courting"]


def test_a_partner_waiting_elsewhere_keeps_the_stage_and_has_no_scene_until_they_rejoin() -> None:
    document = _romance(_party(_document(), waiting_at="loc:mill"), stage="together", affection=70)
    _sim(document)["relationship_state"][LIORA]["romance"]["scene"] = "courting"
    assert _stage(document) == "together" and romance.scene_due(_sim(document), [REST]) is None
    _sim(document)["player_state"]["party_state"]["companions"][0].pop("waiting_at")
    assert romance.scene_due(_sim(document), [REST]) == (LIORA, "together")


def test_an_exclusive_partner_who_sees_a_flirt_pays_once_for_it() -> None:
    document = _with_orik(_romance(_party(_document()), stage="together", affection=70))
    flirt = _flirt(1, npc_id=ORIK, day=_day(document))
    made, lines = romance.romance_consequences(_sim(document), [flirt])
    hurt = [change for change in made if getattr(change, "npc_id", "") == LIORA or isinstance(change, c.PairRegardChanged)]
    assert _types(hurt) == ["memory_noted", "affection_changed", "regard_changed", "pair_regard_changed"]
    assert hurt[1].delta == -15 and (hurt[2].delta, hurt[2].deed, hurt[2].leaning) == (-4, "romance_seen", "loyalty")
    assert hurt[3].delta == -10 and lines[-1] == "Liora Fen saw that, and it hurts them."
    assert ("deed", -2) not in _moved(document, [hurt[2]])  # jealousy's bond move adds no affection of its own
    document = _apply(document, made)
    again = romance.romance_consequences(_sim(document), [_flirt(1, npc_id=ORIK, day=_day(document))])[0]
    assert not [change for change in again if getattr(change, "npc_id", "") == LIORA]  # seen already
    # Not exclusive, or not there: nothing learned.
    relaxed = _profile(_with_orik(_romance(_party(_document()), stage="together", affection=70)), exclusive=False)
    assert not [change for change in romance.romance_consequences(_sim(relaxed), [flirt])[0]
                if getattr(change, "npc_id", "") == LIORA]
    away = _with_orik(_romance(_party(_document(), waiting_at="loc:mill"), stage="together", affection=70))
    _sim(away)["present_npc_state"] = {"present_npc_ids": [ORIK]}
    assert not [change for change in romance.romance_consequences(_sim(away), [flirt])[0]
                if getattr(change, "npc_id", "") == LIORA]


def test_with_both_partners_exclusive_each_pays_for_what_they_see() -> None:
    document = _with_orik(_romance(_party(_document()), stage="together", affection=70),
                          affection=50, romance={"stage": "interested", "since": 1, "until": 0, "history": []})
    asked = romance.ask(_sim(document), ORIK)  # Orik is courted in front of Liora
    made, _ = romance.romance_consequences(_sim(_apply(document, asked.changes)), asked.changes)
    assert [change.npc_id for change in made if isinstance(change, c.MemoryNoted)] == [LIORA]
    document = _apply(_apply(document, asked.changes), made)
    _sim(document)["relationship_state"][LIORA]["romance"]["scene"] = "courting"  # Liora's together scene is owed
    made, _ = romance.romance_consequences(_sim(document), [REST])
    assert [change.npc_id for change in made if isinstance(change, c.MemoryNoted)] == [ORIK]


def test_a_members_card_says_where_a_romance_stands_and_whether_they_want_to_be_the_only_one() -> None:
    document = _party(_document())
    document = _apply(document, [c.RomanceStageChanged(npc_id=LIORA, name="Liora Fen", stage="interested", day=1)])
    assert document["state"]["party"][0]["romance"] == "Drawn to you. They'd want to be the only one."
    document = _apply(_profile(document, exclusive=False),
                      [c.RomanceStageChanged(npc_id=LIORA, name="Liora Fen", stage="courting", day=1)])
    assert document["state"]["party"][0]["romance"] == "Courting you. They don't ask to be the only one."


def test_the_writers_are_told_the_stage_in_words_never_a_number() -> None:
    from app.apps.rpg.rules.dialogue.plan import build_plan

    document = _romance(_party(_document()), stage="courting", affection=55, since=_day(_document()) - 3)
    document = _apply(document, [c.AffectionChanged(npc_id=LIORA, delta=2, reason="talk", day=_day(document))])
    words = romance.told(_sim(document), LIORA)
    assert words == ("courting the hero, for 3 days; last moved by time talking together; "
                     "they'd want to be the only one")
    assert not any(ch.isdigit() for ch in words.replace("3 days", ""))
    plan = build_plan(_sim(document), LIORA, "Hello again.")
    assert plan is not None and plan.context()["between_them_and_the_hero"] == words
    _sim(document)["campaign_rules"] = {"settings": {"romance": "off"}}
    assert romance.told(_sim(document), LIORA) == ""


# -- review fixes --------------------------------------------------------------------------------------------------

def _jealous(made: list, npc_id: str = LIORA) -> list:
    return [change for change in made if isinstance(change, (c.MemoryNoted, c.AffectionChanged))
            and change.npc_id == npc_id]


def test_a_stage_and_its_scene_in_one_turn_are_one_thing_seen_and_a_later_scene_is_not_another() -> None:
    document = _with_orik(_romance(_party(_document()), stage="together", affection=70),
                          affection=60, romance={"stage": "courting", "since": 1, "until": 0, "history": [],
                                                 "scene": "courting"})
    _sim(document)["relationship_state"][LIORA]["romance"]["scene"] = "together"  # Liora has had hers
    made, _ = romance.romance_consequences(_sim(document), [REST])
    assert _types([change for change in made if getattr(change, "npc_id", "") == ORIK])[:2] == [
        "romance_stage_changed", "romance_scene"]
    assert [change.type for change in _jealous(made)] == ["memory_noted", "affection_changed"]
    document = _apply(document, made)
    _sim(document)["relationship_state"][ORIK]["romance"]["scene"] = "courting"  # the together scene owed again
    again, _ = romance.romance_consequences(_sim(document), [REST])
    assert any(isinstance(change, c.RomanceScene) for change in again) and _jealous(again) == []


def test_a_romance_begun_again_after_an_ending_is_a_new_thing_to_see() -> None:
    document = _with_orik(_romance(_party(_document()), stage="together", affection=70),
                          affection=50, romance={"stage": "interested", "since": 1, "until": 0, "history": []})
    day = _day(document)
    first = [c.RomanceStageChanged(npc_id=ORIK, name="Orik Stonewake", stage="courting", day=day)]
    document = _apply(document, [*first, *romance.romance_consequences(_sim(document), first)[0]])
    again = [c.RomanceStageChanged(npc_id=ORIK, name="Orik Stonewake", stage="courting", day=day + 31)]
    assert [change.type for change in _jealous(romance.romance_consequences(_sim(document), again)[0])] == [
        "memory_noted", "affection_changed"]
    # And an ended romance's scene is owed again when it starts over.
    document = _apply(document, [c.RomanceEnded(npc_id=ORIK, name="Orik Stonewake", by="hero", reason="parted",
                                                day=day, until=day)])
    assert _sim(document)["relationship_state"][ORIK]["romance"]["scene"] == "none"


def test_two_things_seen_in_one_turn_lower_the_pairs_regard_twice() -> None:
    document = _with_orik(_romance(_party(_document()), stage="together", affection=70),
                          affection=50, romance={"stage": "interested", "since": 1, "until": 0, "history": []})
    day = _day(document)
    changes = [_flirt(1, npc_id=ORIK, day=day),
               c.RomanceStageChanged(npc_id=ORIK, name="Orik Stonewake", stage="courting", day=day)]
    made, _ = romance.romance_consequences(_sim(document), changes)
    pairs = [(change.regard, change.delta) for change in made if isinstance(change, c.PairRegardChanged)]
    assert pairs == [(-10, -10), (-20, -10)]


def test_a_romance_ended_by_jealousy_counts_the_bond_it_cost() -> None:
    document = _with_orik(_romance(_party(_document()), stage="together", affection=30, trust=42))
    made, lines = romance.romance_consequences(_sim(document), [_flirt(1, npc_id=ORIK, day=_day(document))])
    ended = [change for change in made if isinstance(change, (c.RomanceEnded, c.CompanionLeft))
             and change.npc_id == LIORA]
    assert [(change.type, change.reason) for change in ended] == [("romance_ended", "affection"),
                                                                    ("companion_left", "heartbreak")]
    assert "Liora Fen can't stay with you after this, and leaves your party." in lines


def test_parting_wants_a_romance_romance_on_and_the_person_there() -> None:
    interested = romance.part(_sim(_romance(_party(_document()), stage="interested", affection=30)), LIORA)
    assert interested.refused and interested.changes == [] and interested.lines == [
        "There is no romance between you and Liora Fen to end."]
    off = _romance(_party(_document()), stage="courting", affection=50)
    _sim(off)["campaign_rules"] = {"settings": {"romance": "off"}}
    assert romance.part(_sim(off), LIORA).refused
    away = _romance(_party(_document(), waiting_at="loc:mill"), stage="courting", affection=50)
    _sim(away)["present_npc_state"] = {"present_npc_ids": []}
    assert romance.part(_sim(away), LIORA).lines == ["Liora Fen is not here to tell."]


def test_the_card_says_nothing_of_romance_while_the_setting_is_off() -> None:
    document = _party(_document())
    _sim(document)["campaign_rules"] = {"settings": {"romance": "off"}}
    document = _apply(document, [c.RomanceStageChanged(npc_id=LIORA, name="Liora Fen", stage="courting", day=1)])
    assert not document["state"]["party"][0].get("romance")


def test_a_stage_held_by_someone_since_found_closed_goes_quietly() -> None:
    document = _profile(_romance(_party(_document()), stage="courting", affection=50), romance="taken")
    made, lines = romance.romance_consequences(_sim(document), [])
    assert made == [c.RomanceStageChanged(npc_id=LIORA, name="Liora Fen", stage="none", day=_day(document))]
    assert lines == []


def test_an_extension_fills_a_field_the_author_wrote_wrongly_and_is_not_asked_again() -> None:
    document = _profile(_party(_document()), romance="maybe", exclusive="yes")
    assert profiles.missing_fields(profiles.profile_of(_sim(document), LIORA)) == ("romance", "exclusive")
    _sim(document).setdefault("npc_profiles", {})[LIORA] = {"romance": "closed", "exclusive": False}
    profile = profiles.profile_of(_sim(document), LIORA)
    assert (profile.romance, profile.exclusive) == ("closed", False) and not profiles.missing_fields(profile)


def test_a_launched_relation_row_carries_affection_and_a_romance() -> None:
    from app.apps.rpg.foundation.state.affection import romance_default
    from app.apps.rpg.genesis.worlds import published_opening_state

    source = published_opening_state.__file__
    text = open(source, encoding="utf-8").read()
    assert '"affection": 0,' in text and "romance_default()" in text and romance_default()["stage"] == "none"


def test_no_romance_grows_with_the_heros_own_family() -> None:
    """The playtest: fights beside the hero's own mother raised her affection for them, toward a courtship."""
    document = _romance(_party(_document()), stage="interested", affection=45)
    simulation = _sim(document)
    simulation.setdefault("family", {})["ties"] = {
        "tie:1": {"id": "tie:1", "kind": "parent", "a": LIORA, "b": "hero"}}
    asked = romance.ask(simulation, LIORA)
    assert asked.refused and asked.changes == [] and "is your parent" in asked.lines[0]
    assert disposition.manner_landed(simulation, LIORA, "flirting").points == -1
    made, _ = romance.romance_consequences(simulation, [_talk()])
    assert [(change.type, change.stage) for change in made] == [("romance_stage_changed", "none")]


def test_their_authors_story_done_another_way_is_behind_them_all_the_same() -> None:
    """The playtest: the world's story of a companion, seen through before they were a friend, was not known as
    theirs, and their vow waited for ever."""
    from app.apps.rpg.rules.party import stories

    document = _romance(_party(_document()), stage="together", affection=80, trust=75)
    simulation = _sim(document)
    simulation["world_model"]["npcs"][LIORA]["personal_story"] = "quest:toll"
    simulation["quest_state"]["quests"].append(
        {"quest_id": "quest:toll", "title": "The Toll", "status": "completed", "giver_id": LIORA})
    assert stories.had_story(simulation, LIORA)
    assert [change.stage for change in romance.ask(simulation, LIORA).changes] == ["committed"]

"""The hero's creed and acts of faith (docs/rpg/design/belief-and-culture.md, sections 6, 6.1 and 6.2): the rite
mechanic's acts, what happens without an act (course.py), belief's tick (day.py) and the rite's effect."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules import survival
from app.apps.rpg.rules.belief import acts as A
from app.apps.rpg.rules.belief import course as Co
from app.apps.rpg.rules.belief import day as Dy
from app.apps.rpg.foundation.state import belief_record as S
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as WS

DAY = 1440
NOW = 10


def _block(**more) -> dict:
    hill = {"id": "hill", "name": "The Hill", "kind": "faith", "tenets": {"mercy": "for"},
            "taboos": ["kill_in_sacred_place"], "rites": ["offering", "service", "initiation", "confession",
                                                          "pilgrimage"],
            "penances": ["fast"], "officiant_roles": ["priest"], "rite_effect": "persuade",
            "observance_places": [{"location": "shrine", "primary": True}, {"location": "peak", "pilgrimage": True}],
            **more}
    return {"creeds": [hill], "places": {"town": {"creeds": {"hill": 1000}}}}


def _locations() -> dict:
    return {place: {"location_id": place, "name": place.title(), "region_id": "r", "land": {"settlement": "town"}}
            for place in ("town", "shrine", "peak")}


def _document(*, held: str = "hill", minute: int = NOW * DAY + 10 * 60, at: str = "shrine", **more) -> dict:
    belief, findings = W.checked(_block(**more), calendar={}, locations=_locations(), regions=["r"])
    assert findings == []
    return {"manifest": {"id": "c", "schema_version": 56}, "state": {"player": {"name": "Asha"}, "word_heard": []},
            "simulation_state": {
                "rng_seed": 7, "environment": {"absolute_minutes": minute},
                "world_model": {"locations": _locations(), "belief": belief,
                                "npcs": {"priest": {"id": "priest", "name": "Mother Ide", "role": "priest",
                                                    "location_id": "shrine", "creed": "hill"}}},
                "player_state": {"location_id": at, "level": 2, "inventory_state": {"currency": {"copper": 500}}},
                "present_npc_state": {"location_id": at, "present_npc_ids": ["priest"] if at == "shrine" else []},
                "word": WS.empty(),
                "belief": {"creed": {"held": held, "since": None, "past": []}} if held else {}}}


def _sim(document: dict) -> dict:
    return document["simulation_state"]


def _profane(document: dict, minute: int = NOW * DAY) -> dict:
    row = R.word_row(word_id=f"profaned:{minute}", act="profaned", day=minute // DAY, minute=minute, source="seen",
                     actor=WS.HERO, place="shrine", settlement="town")
    row["belief"] = {"violations": [{"kind": "creed", "id": "hill", "taboo": "kill_in_sacred_place"}], "sacred": True}
    return reduce(document, [R.made(row)])[0]


# --- the acts ---------------------------------------------------------------------------------------------------


def test_the_scene_lists_what_faith_can_do_here() -> None:
    sim = _sim(_profane(_document()))
    ids = [act_id for act_id, _name in A.choices(sim)]
    assert ids == ["rite:prayer", "rite:offering:hill", "rite:service:hill", "rite:renounce:hill",
                   "rite:confession:hill", "rite:penance:hill", "rite:pilgrimage:hill"]
    sim["world_model"].pop("belief")
    assert A.choices(sim) == []


def test_an_offering_moves_coin_to_the_places_holder_and_counts_for_its_creed() -> None:
    sim = _sim(_document(held=""))
    done = A.act(sim, "rite:offering:hill", money="12 copper")
    purse, rite = done.changes
    assert (purse.delta_copper, rite.rite, rite.held, done.minutes) == (-12, "offering", False, 10)
    assert A.act(sim, "rite:offering:hill").refused  # no sum named
    assert A.act(sim, "rite:offering:hill", money="9000 copper").refused  # more than the purse
    away = _sim(_document(at="town"))
    assert A.act(away, "rite:offering:hill", money="1 copper").refused  # not at its place


def test_the_faithful_can_tell_when_the_next_service_is_and_who_leads_it() -> None:
    from app.apps.rpg.rules.belief.telling import person_belief

    rest = {"rest_day": {"weekday": NOW % 7 + 1, "name": "Rest"}, "service_hours": {"from_hour": 9, "to_hour": 12}}
    said = person_belief(_sim(_document(**rest)), "priest")
    assert said["creed_service"] == "the next is today (Rest), from 9:00 to 12:00, at Shrine; Mother Ide leads it"
    assert said["creed_initiation"] == "whoever would take it up asks Mother Ide"
    late = person_belief(_sim(_document(minute=NOW * DAY + 13 * 60, **rest)), "priest")
    assert late["creed_service"].startswith("the next is in 7 days (Rest)")
    nobody = _document(**rest)
    _sim(nobody)["world_model"]["npcs"]["priest"]["role"] = "miller"
    assert not {"creed_service", "creed_initiation"} & set(person_belief(_sim(nobody), "priest"))


def test_a_service_is_offered_by_the_name_the_creed_gives_its_day() -> None:
    """"I attend the quiet night." was read as a night's sleep: the act had only the creed's name."""
    rest = {"rest_day": {"weekday": NOW % 7 + 1, "name": "The quiet night"}}
    assert dict(A.choices(_sim(_document(**rest))))["rite:service:hill"].startswith("attend the quiet night, a service of ")
    assert dict(A.choices(_sim(_document())))["rite:service:hill"].startswith("attend a service of ")


def test_a_service_needs_its_day_its_hours_and_an_officiant_and_gives_the_rites_effect() -> None:
    weekday = W.weekday(W.calendar_of(_sim(_document())), NOW)
    rest = {"rest_day": {"name": "Rest", "weekday": weekday, "no_work": True}}
    sim = _sim(_document(**rest))
    done = A.act(sim, "rite:service:hill")
    assert not done.refused
    assert [change.type for change in done.changes] == ["rite_observed", "effect_gained"]
    assert done.changes[1].kind == "kept_rite:persuade"
    assert A.act(_sim(_document()), "rite:service:hill").refused  # an ordinary day
    assert A.act(_sim(_document(minute=NOW * DAY + 14 * 60, **rest)), "rite:service:hill").refused  # after hours
    early = A.act(_sim(_document(minute=(NOW - 1) * DAY + 10 * 60, **rest)), "rite:service:hill")  # the day before
    assert early.refused and "The next is tomorrow" in " ".join(early.lines)
    other = _sim(_document(held="", **rest))
    assert A.act(other, "rite:service:hill").changes == []  # attended, but not the hero's creed


def test_initiation_and_renouncing() -> None:
    sim = _sim(_document(held=""))
    assert A.act(sim, "rite:initiation:hill").changes == [c.CreedTaken(creed="hill", day=NOW)]
    assert A.act(_sim(_document()), "rite:initiation:hill").refused  # holds one already
    document = reduce(_document(), [c.PilgrimageBegun(creed="hill", destination="peak", day=NOW, deadline=NOW + 90)])[0]
    done = A.act(_sim(document), "rite:renounce:hill")
    assert [change.type for change in done.changes] == ["pilgrimage_ended", "creed_left"]
    after = reduce(document, done.changes)[0]
    assert (S.hero_creed(_sim(after)), S.pilgrimage(_sim(after))) == ("", {})


def test_confession_asks_one_penance_and_its_acceptance_sets_that_penance() -> None:
    document = _profane(_document())
    sim = _sim(document)
    assert A.act(_sim(_document()), "rite:confession:hill").refused  # nothing to confess
    told = A.act(sim, "rite:confession:hill")
    assert told.changes == [] and told.cards[0][2] == "rite:penance:hill" and "fast" in told.lines[0]
    accepted = A.act(sim, "rite:penance:hill")
    penance = accepted.changes[0].penance
    assert (penance["kind"], penance["fast_day"], penance["deadline"], penance["through"]) == (
        "fast", NOW + 1, NOW + 30, sim["environment"]["absolute_minutes"])
    assert A.asked_penance(sim, "hill") == A.asked_penance(sim, "hill")  # asked again: the same


def test_a_pilgrimage_penance_begins_its_journey_with_the_penances_deadline() -> None:
    document = _profane(_document(penances=["pilgrimage"]))
    done = A.act(_sim(document), "rite:penance:hill")
    assert [change.type for change in done.changes] == ["penance_set", "pilgrimage_begun"]
    assert (done.changes[1].deadline, done.changes[1].penance) == (NOW + 30, True)


def test_under_anathema_only_confession_and_the_penances_steps_remain() -> None:
    document = _profane(_document())
    sim = _sim(document)
    row = R.word_row(word_id="anathema:w", act="told", day=NOW, minute=NOW * DAY, source="seen", actor="",
                     place="town", settlement="town")
    from app.apps.rpg.rules.word import travel as WT

    sim = _sim(reduce(document, [R.made(row, [WT.transmission(sim, kind="release", origin="town", day=NOW, weight=3,
                                                                  named=True, start_band="here")])])[0])
    sim["politics"] = {"anathemas": {"p|hero": {"polity": "p", "subject": "hero", "creed": "hill", "since": NOW,
                                                "word": "anathema:w"}}}
    assert A.act(sim, "rite:service:hill").refused
    assert A.act(sim, "rite:offering:hill", money="1 copper").refused
    assert not A.act(sim, "rite:confession:hill").refused


# --- course and the tick ----------------------------------------------------------------------------------------


def _fasting() -> dict:
    penance = {"creed": "hill", "kind": "fast", "set": NOW, "deadline": NOW + 30, "fast_day": NOW + 1, "through": 7}
    return reduce(_document(), [c.PenanceSet(penance=penance)])[0]


def test_a_fast_is_broken_by_chosen_eating_inside_its_day_and_kept_at_its_midnight() -> None:
    sim = _sim(_fasting())
    inside = (NOW + 1) * DAY + 600
    meal = c.NeedsChanged(hunger=-20, by="act", goods="bread")
    made, _ = Co.course(sim, [meal], start=inside)
    assert [change.type for change in made] == ["penance_lapsed"]
    assert Co.course(sim, [c.NeedsChanged(hunger=-20, by="pack")], start=inside) == ([], [])
    assert Co.course(sim, [meal], start=NOW * DAY + 600) == ([], [])  # before the fast's day
    made, _ = Co.course(sim, [c.DayBegan(day=NOW + 2)], start=inside)
    assert [change.type for change in made] == ["penance_done", "forgiven"]
    assert made[1].through == 7
    assert Co.fasting(sim, inside) and not Co.fasting(sim, (NOW + 2) * DAY)


def test_arriving_ends_a_pilgrimage_and_counts_it() -> None:
    begun = c.PilgrimageBegun(creed="hill", destination="peak", day=NOW, deadline=NOW + 90)
    document = reduce(_document(at="peak"), [begun])[0]
    made, lines = Co.course(_sim(document), [])
    assert [change.type for change in made] == ["rite_observed", "pilgrimage_ended", "effect_gained"]
    after = _sim(reduce(document, made)[0])
    assert (S.pilgrimages_done(after, "hill"), S.pilgrimage(after)) == (1, {})
    assert Co.course(_sim(reduce(_document(at="town"), [begun])[0]), []) == ([], [])


def test_the_tick_lapses_a_penance_and_its_pilgrimage_in_one_and_ends_sanctuary_at_its_term() -> None:
    document = reduce(_profane(_document(penances=["pilgrimage"])),
                      A.act(_sim(_profane(_document(penances=["pilgrimage"]))), "rite:penance:hill").changes)[0]
    sim = _sim(document)
    assert Dy.segment(sim, before=0, after=(NOW + 31) * DAY - 1) == ([], [])  # the last day still counts
    made, _ = Dy.segment(sim, before=0, after=(NOW + 31) * DAY)
    assert [change.type for change in made] == ["penance_lapsed", "pilgrimage_ended"]
    held = reduce(_document(), [c.SanctuaryTaken(place="shrine", minute=NOW * DAY, until=NOW * DAY + 7 * DAY)])[0]
    made, _ = Dy.segment(_sim(held), before=0, after=NOW * DAY + 7 * DAY)
    assert made == [c.SanctuaryLeft(place="shrine", why="expired", minute=NOW * DAY + 7 * DAY)]


def test_the_midnight_prunes_old_days_and_history_no_child_reads() -> None:
    document = _document()
    sim = _sim(document)
    sim["belief"]["creed"]["past"] = [{"creed": "sun", "from": None, "to": 3}]
    sim["belief"]["broken_today"] = {str(NOW - 2): ["creed:hill|eat:meat"], str(NOW - 1): ["x"], str(NOW): ["y"]}
    (pruned,) = Dy.prune(sim, day=NOW)
    assert (pruned.past_kept, pruned.days_dropped) == ([], [str(NOW - 2)])
    after = _sim(reduce(document, [pruned])[0])
    assert (S.history(after), set(after["belief"]["broken_today"])) == ([], {str(NOW - 1), str(NOW)})


def test_a_check_reads_the_larger_of_a_boost_and_a_rite_kept_never_both() -> None:
    document = reduce(_document(), [c.EffectGained(kind="kept_rite:persuade", expires_at=NOW * DAY + DAY, amount=1),
                                    c.EffectGained(kind="boost:persuade", expires_at=NOW * DAY + DAY, amount=2)])[0]
    sim = _sim(document)
    assert survival.check_help(sim, "persuade", NOW * DAY) == 2
    assert survival.kept_rite(sim, "persuade", NOW * DAY) == 1
    assert survival.kept_rite_gained(sim, "sneak", now=NOW * DAY) == []  # one at a time


def test_the_rite_is_planned_out_of_a_fight_only() -> None:
    from app.apps.rpg.rules.intent.reading import IntentCandidate
    from app.apps.rpg.session.turn.planning import plan_action

    reading = IntentCandidate(family="rite", target_id="rite:prayer", target_kind="rite", confidence=1.0)
    assert plan_action(reading).mechanic == "rite"
    assert plan_action(reading, fighting=True).mechanic == "fight"


# --- review round 1 ---------------------------------------------------------------------------------------------


def test_no_pilgrimage_from_its_own_destination_and_no_gift_without_a_place_to_give() -> None:
    there = _sim(_document(at="peak", penances=["fast", "pilgrimage"]))
    assert A._penances(there, "hill") == ["fast"]
    assert A.act(there, "rite:pilgrimage:hill").refused
    assert A._penances(_sim(_document(penances=["fast", "pilgrimage"])), "hill") == ["fast", "pilgrimage"]
    placeless = _sim(_document(penances=["fast", "gift"], observance_places=[]))
    assert A._penances(placeless, "hill") == ["fast"]


def test_renouncing_lapses_the_creeds_penance() -> None:
    penance = {"creed": "hill", "kind": "fast", "set": NOW, "deadline": NOW + 30, "fast_day": NOW + 1, "through": 7}
    document = reduce(_document(), [c.PenanceSet(penance=penance)])[0]
    done = A.act(_sim(document), "rite:renounce:hill")
    assert [change.type for change in done.changes] == ["penance_lapsed", "creed_left"]
    after = reduce(document, done.changes)[0]
    assert (S.hero_creed(_sim(after)), S.penance(_sim(after))) == ("", {})


def test_the_wizards_creeds_say_where_each_is_held() -> None:
    locations = {**_locations(), "far": {"location_id": "far", "name": "Far", "region_id": "q"}}
    block = {"creeds": [{"id": "hill", "name": "The Hill"}, {"id": "vale", "name": "The Vale"}],
             "places": {"town": {"creeds": {"hill": 1000}}, "q": {"creeds": {"vale": 1000}}}}
    choices = {row["id"]: row["held_at"] for row in W.creed_choices(block, locations)}
    assert choices == {"hill": ["peak", "shrine", "town"], "vale": ["far"]}


# --- review round 2 ---------------------------------------------------------------------------------------------


def test_the_scene_offers_no_pilgrimage_at_its_destination() -> None:
    there = _sim(_document(at="peak"))
    assert "rite:pilgrimage:hill" not in [act_id for act_id, _name in A.choices(there)]
    assert "rite:pilgrimage:hill" in [act_id for act_id, _name in A.choices(_sim(_document()))]


def test_a_cultures_taboo_is_not_the_creeds_that_shares_its_id() -> None:
    """A culture's violation of the same id neither keeps the creed's anathema nor refuses its sanctuary."""
    from app.apps.rpg.rules.belief import law as L
    from app.apps.rpg.rules.politics import anathema as An

    def profaned(kind: str) -> dict:
        row = R.word_row(word_id="profaned:x", act="profaned", day=NOW, minute=NOW * DAY, source="seen",
                         actor=WS.HERO, place="shrine", settlement="town")
        row["belief"] = {"violations": [{"kind": kind, "id": "hill", "taboo": "kill_in_sacred_place"}], "sacred": True}
        return _sim(reduce(_document(), [R.made(row)])[0])

    assert An._unforgiven_words(profaned("creed"), "hill") and L._profaned_here(profaned("creed"), "hill", "shrine")
    assert not An._unforgiven_words(profaned("culture"), "hill")
    assert not L._profaned_here(profaned("culture"), "hill", "shrine")

"""The world's people's own lives (docs/rpg/design/living-world.md, section 4; build step 2): a season's turn and its
baseline, pairing and its reservations, weddings, terms and the day's births, the exclusions, the setting, the
upgrade, a world newborn's name and its job."""
from __future__ import annotations

import contextlib
import copy
import sys
from typing import Any

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.family import acts, lives
from app.apps.rpg.session.jobs import lives_names_job

DAY = 200


def _person(npc_id: str, name: str, **extra: Any) -> dict:
    return {"id": npc_id, "name": name, "location_id": "loc:square", "age_band": "adult", **extra}


def _simulation(people: dict | None = None, *, family: dict | None = None, day: int = DAY, lives_on: bool = True,
                activity: str = "busy") -> dict:
    people = people if people is not None else {
        f"npc:{name.lower()}": _person(f"npc:{name.lower()}", name)
        for name in ("Ada", "Bram", "Cora", "Dov", "Edda", "Finn", "Gwen", "Hob", "Ivo", "Jun")}
    return {"world_model": {"npcs": people, "locations": {"loc:square": {"name": "the Square",
                                                                          "land": {"settlement": "loc:town"}},
                                                          "loc:town": {"name": "Ashford"}}},
            "environment": {"absolute_minutes": day * 1440}, "player_state": {"location_id": "loc:square"},
            "campaign_rules": {"settings": {"world_lives": "on" if lives_on else "off", "world_activity": activity}},
            "rng_seed": 7, "family": {"lives": {}, **(family or {})}}


def _after(simulation: dict, changes: list) -> dict:
    document, _ = reduce({"manifest": {}, "state": {}, "simulation_state": copy.deepcopy(simulation),
                          "runtime_state": {}}, list(changes))
    return document["simulation_state"]


def _always(monkeypatch) -> None:
    monkeypatch.setattr(lives, "_roll", lambda *_args: 0.0)


def _cursor_behind(simulation: dict, day: int = DAY) -> dict:
    index = lives.season_at(simulation, day)["index"]
    simulation["family"]["lives"]["season"] = {"loc:town": index - 1}
    return simulation


def test_a_settlement_with_no_cursor_gets_a_baseline_and_no_rolls(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _simulation()
    made = lives.lives_day(sim, DAY)
    assert made == [c.LivesSeason(settlements={"loc:town": lives.season_at(sim, DAY)["index"]})]
    assert lives.lives_day(_after(sim, made), DAY + 1) == []  # the same season: nothing


def test_a_season_turn_pairs_at_most_the_cap_and_never_one_person_twice(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _cursor_behind(_simulation())
    made = lives.season_turn(sim, DAY)
    pairs = [change.tie for change in made if isinstance(change, c.KinTied)]
    assert len(pairs) == lives.PAIRS["busy"]
    people = [person for tie in pairs for person in (tie["a"], tie["b"])]
    assert len(people) == len(set(people))  # a pair reserves both
    assert all(tie["source"] == "lives" and tie["settlement"] == "loc:town" for tie in pairs)
    after = _after(sim, made)  # the tick reduces whole
    assert after["family"]["lives"]["season"]["loc:town"] == lives.season_at(sim, DAY)["index"]
    assert lives.season_turn(after, DAY + 1) == []


def test_the_years_count_is_read_from_what_is_stored(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _cursor_behind(_simulation())
    after = _after(sim, lives.season_turn(sim, DAY))
    season = lives.season_at(after, DAY)
    later = season["first"] + season["length"]  # the next season, the same year
    if lives.season_at(after, later)["year_first"] != season["year_first"]:
        pytest.skip("the season was the year's last")
    assert not [change for change in lives.season_turn(after, later) if isinstance(change, c.KinTied)]


def test_world_lives_off_moves_the_cursors_and_rolls_nothing(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _cursor_behind(_simulation(lives_on=False))
    made = lives.season_turn(sim, DAY)
    assert made == [c.LivesSeason(settlements={"loc:town": lives.season_at(sim, DAY)["index"]})]


def test_quiet_makes_nothing(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _cursor_behind(_simulation(activity="quiet"))
    assert [type(change) for change in lives.season_turn(sim, DAY)] == [c.LivesSeason]


def test_minors_the_settled_and_the_heros_kin_are_never_paired(monkeypatch) -> None:
    _always(monkeypatch)
    people = {"npc:ada": _person("npc:ada", "Ada", settled=True), "npc:bram": _person("npc:bram", "Bram"),
              "npc:cora": _person("npc:cora", "Cora", age_band="youth"), "npc:dov": _person("npc:dov", "Dov"),
              "npc:edda": _person("npc:edda", "Edda")}
    hero_tie = {"id": "kin:hero:dov", "kind": "sibling", "a": "hero", "b": "npc:dov", "since": 1, "source": "made"}
    sim = _cursor_behind(_simulation(people, family={"ties": {hero_tie["id"]: hero_tie}}))
    out = lives.excluded(sim)
    assert {"npc:ada", "npc:cora", "npc:dov"} <= out and "npc:bram" not in out
    pairs = [change.tie for change in lives.season_turn(sim, DAY) if isinstance(change, c.KinTied)]
    assert [(tie["a"], tie["b"]) for tie in pairs] == [("npc:bram", "npc:edda")]


def _wed(sim: dict, one: str, other: str, *, since: int = 10) -> dict:
    tie = {"id": f"kin:lives:{one}:{other}:{since}", "kind": "partner", "state": "wed", "a": one, "b": other,
           "since": since, "wed": since, "source": "lives", "settlement": "loc:town"}
    sim["family"]["ties"] = {**sim["family"].get("ties", {}), tie["id"]: tie}
    return sim


def test_a_wed_couple_may_expect_and_the_child_is_born_on_the_due_day(monkeypatch) -> None:
    _always(monkeypatch)
    people = {"npc:ada": _person("npc:ada", "Ada"), "npc:bram": _person("npc:bram", "Bram")}
    sim = _wed(_cursor_behind(_simulation(people)), "npc:ada", "npc:bram")
    terms = [change.expecting for change in lives.season_turn(sim, DAY) if isinstance(change, c.LivesExpected)]
    assert len(terms) == 1 and terms[0]["due"] == DAY + lives.TERM_DAYS
    waiting = _after(sim, lives.season_turn(sim, DAY))
    due = terms[0]["due"]
    assert lives.births(waiting, due - 1) == []
    # Born whatever the setting, mid-season, before the season's turn.
    waiting["campaign_rules"]["settings"]["world_lives"] = "off"
    waiting["environment"]["absolute_minutes"] = due * 1440
    made = lives.lives_day(waiting, due)
    assert isinstance(made[0], c.PersonBorn) and isinstance(made[1], c.PersonProfiled)
    child = made[0].person["id"]
    assert child == f"person:lives:npc:ada:{due}"
    after = _after(waiting, made)
    assert K.close_kin(after, child) == {"npc:ada": "parent", "npc:bram": "parent"}
    assert after["family"]["lives"]["expecting"] == {}
    assert not K.born_in_play(after, child) and K.is_minor(after, child)
    assert lives.waiting(after) == [child]


def test_a_couple_with_three_children_and_a_full_settlement_expect_no_more(monkeypatch) -> None:
    _always(monkeypatch)
    people = {"npc:ada": _person("npc:ada", "Ada"), "npc:bram": _person("npc:bram", "Bram")}
    sim = _wed(_cursor_behind(_simulation(people)), "npc:ada", "npc:bram")
    for index in range(3):
        kid = f"npc:kid{index}"
        sim["world_model"]["npcs"][kid] = _person(kid, f"Kid{index}", age_band="child")
        for parent in ("npc:ada", "npc:bram"):
            tie = {"id": f"kin:{parent}:{kid}", "kind": "parent", "a": parent, "b": kid, "since": 1, "source": "made"}
            sim["family"]["ties"][tie["id"]] = tie
    assert not [change for change in lives.season_turn(sim, DAY) if isinstance(change, c.LivesExpected)]
    from app.apps.rpg.rules.population import MAX_COUNT

    full = _wed(_cursor_behind(_simulation(people)), "npc:ada", "npc:bram")
    for index in range(MAX_COUNT - 2):
        full["world_model"]["npcs"][f"npc:n{index}"] = _person(f"npc:n{index}", f"N{index}", settled=True)
    assert not [change for change in lives.season_turn(full, DAY) if isinstance(change, c.LivesExpected)]


def test_family_off_does_not_stop_the_worlds_lives(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _cursor_behind(_simulation())
    sim["campaign_rules"]["settings"]["family"] = "off"
    assert any(isinstance(change, c.KinTied) for change in lives.season_turn(sim, DAY))


def test_the_upgrade_adds_an_empty_book_and_world_lives_is_off_for_an_older_campaign() -> None:
    from app.apps.rpg.rules.settings import preset, settings
    from app.apps.rpg.session.upgrades.world_lives import upgrade_world_lives

    document = {"simulation_state": {"family": {"ties": {}}}}
    assert upgrade_world_lives(document)["simulation_state"]["family"] == {"ties": {}, "lives": {}}
    assert settings({})["world_lives"] == "off" and preset(new_game=True)["world_lives"] == "on"


def test_the_hero_names_only_their_own_children() -> None:
    sim = _simulation({"npc:ada": _person("npc:ada", "Ada"),
                       "person:lives:npc:ada:5": _person("person:lives:npc:ada:5", "a newborn", unnamed=True,
                                                         age_band="child")})
    outcome = acts.name_child(sim, "person:lives:npc:ada:5", "Wren")
    assert not outcome.changes and outcome.lines == ["You name only your own children."]


def _newborn() -> dict:
    people = {"npc:ada": _person("npc:ada", "Ada Mill"), "npc:bram": _person("npc:bram", "Bram"),
              "person:lives:npc:ada:5": _person("person:lives:npc:ada:5", "the newborn of Ada and Bram",
                                                unnamed=True, born={"day": 5, "exact": True})}
    sim = _simulation(people)
    for parent in ("npc:ada", "npc:bram"):
        tie = {"id": f"kin:lives:born:x:{parent}", "kind": "parent", "a": parent, "b": "person:lives:npc:ada:5",
               "by": "birth", "since": 5, "source": "made"}
        sim["family"].setdefault("ties", {})[tie["id"]] = tie
    return sim


@pytest.mark.parametrize(("kin", "home"), [
    ({}, "loc:square"),  # grown kin of the settlement take the child in
    ({"age_band": "child"}, "loc:town"), ({"dead": True}, "loc:town"),
    ({"location_id": "loc:elsewhere"}, "loc:town"),  # kin of another settlement: the town's care
])
def test_a_child_born_to_no_living_parent_lives_with_kin_of_the_settlement(kin: dict, home: str) -> None:
    sim = _simulation({"npc:ada": _person("npc:ada", "Ada", dead=True), "npc:bram": _person("npc:bram", "Bram", dead=True),
                       "npc:gran": _person("npc:gran", "Gran", **kin)},
                      family={"lives": {"expecting": {"t": {"id": "t", "parents": ["npc:ada", "npc:bram"], "since": 1,
                                                            "settlement": "loc:town", "due": DAY}}},
                              "ties": {"g": {"id": "g", "kind": "parent", "a": "npc:gran", "b": "npc:ada", "since": 1}}})
    born = [change for change in lives.births(sim, DAY) if isinstance(change, c.PersonBorn)]
    assert [change.person["location_id"] for change in born] == [home]


def test_a_newborns_name_is_checked_and_folded_once() -> None:
    sim = _newborn()
    child = "person:lives:npc:ada:5"
    assert lives.name_refused(sim, child, "Ada") == "someone of the settlement is already called so"
    assert lives.name_refused(sim, child, "Анна") == "a name is written in the world's own script"
    assert lives.name_refused(sim, child, "R2") == "a name has letters only"
    assert lives.name_refused(sim, child, "Wren") == ""
    document = {"simulation_state": sim}
    folded = lives.fold_name(document, {"child": child, "name": " Wren "})
    assert folded.changes == [c.LivesNamed(npc_id=child, name="Wren")]
    after = _after(sim, folded.changes)
    assert after["world_model"]["npcs"][child]["name"] == "Wren" and lives.waiting(after) == []
    assert lives.fold_name({"simulation_state": after}, {"child": child, "name": "Tam"}).refused
    digest = lives.naming_digest(sim, child)
    assert digest["parents"] == ["Ada Mill", "Bram"] and digest["settlement"] == "Ashford"
    assert "Ada" not in digest["examples"] and "ada" in digest["avoid"]


def test_the_naming_key_names_the_campaign_and_the_birth_revision() -> None:
    one = lives_names_job.job_key("camp-1", "person:lives:npc:ada:5", 9)
    assert one == "lives_name:camp-1:person:lives:npc:ada:5:9"
    assert one != lives_names_job.job_key("camp-2", "person:lives:npc:ada:5", 9)
    assert one != lives_names_job.job_key("camp-1", "person:lives:npc:ada:5", 12)  # a rewind's replayed birth


class _Names:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, int], dict[str, Any]] = {}

    def make(self, _context, _campaign, child, *, birth_revision):
        self.rows.setdefault((child, birth_revision), {"calls": 0, "state": "waiting"})

    def known(self, _context, _campaign, children, *, undone=False):
        return {child for (child, _), row in self.rows.items()
                if child in children and not (undone and row["state"] == "proposed")}

    def claim(self, _context, _campaign, child, *, birth_revision):
        row = self.rows.get((child, birth_revision))
        if row is None or row["state"] != "waiting" or row["calls"] >= 2:
            return None
        row["calls"] += 1
        return row["calls"]

    def finish(self, _context, _campaign, child, *, birth_revision, proposed):
        self.rows[(child, birth_revision)]["state"] = "proposed" if proposed else "spent"


@pytest.fixture
def naming(monkeypatch):
    store, given = _Names(), []
    sim = _newborn()

    class _Work:
        rpg_lives_names = store
        rpg = None

        def __init__(self) -> None:
            self.rpg = self

        def get_campaign(self, _context, _campaign, *, read_only=False):
            return {"revision": 11, "state": {"simulation_state": sim}}

        def commit(self) -> None:
            pass

    @contextlib.contextmanager
    def unit():
        yield _Work()

    monkeypatch.setattr(sys.modules["app.persistence.unit_of_work"], "unit_of_work", unit)
    monkeypatch.setattr(sys.modules["app.runtime.tenant_context"], "current_tenant", lambda: object())
    monkeypatch.setattr(lives_names_job, "give", lambda *args: given.append(args) or 1)
    store.make(None, "c", "person:lives:npc:ada:5", birth_revision=9)

    def run(replies: list[str]):
        prompts: list[str] = []

        def generate(text: str, **_kwargs: Any) -> str:
            prompts.append(text)
            return replies.pop(0)

        request = lives_names_job.RpgLivesNameJobInput(session_id="c", child_id="person:lives:npc:ada:5",
                                                       birth_revision=9)
        return lives_names_job.write_name(request, generate=generate), prompts

    run.store, run.given = store, given
    return run


def test_a_refused_name_is_asked_again_with_the_reason_then_given(naming) -> None:
    report, prompts = naming(["Ada", "Wren."])
    assert report == {"outcome": "proposed", "name": "Wren"}
    assert len(prompts) == 2 and "already called so" in prompts[1]
    assert naming.store.rows[("person:lives:npc:ada:5", 9)]["calls"] == 2
    assert naming.given == [("c", 11, "person:lives:npc:ada:5", 9, "Wren")]


def test_two_calls_at_most_then_the_newborn_stays_described(naming) -> None:
    report, prompts = naming(["Ada", "Bram"])
    assert report["outcome"] == "refused" and len(prompts) == 2 and naming.given == []
    again, more = naming(["Wren"])
    assert again == {"outcome": "no call left"} and more == []


def test_the_queue_makes_the_row_before_the_job_for_the_born_and_the_unqueued(monkeypatch) -> None:
    store, order = _Names(), []

    class _Work:
        rpg_lives_names = store

        def commit(self) -> None:
            pass

    @contextlib.contextmanager
    def unit():
        yield _Work()

    class _Jobs:
        def create_job_once(self, request, *, idempotency_key):
            order.append(idempotency_key)
            return type("Job", (), {"id": "job-1"})()

    monkeypatch.setattr(sys.modules["app.persistence.unit_of_work"], "unit_of_work", unit)
    monkeypatch.setattr(sys.modules["app.runtime.tenant_context"], "current_tenant", lambda: object())
    sim = _newborn()
    sim["world_model"]["npcs"]["person:lives:npc:bram:3"] = _person("person:lives:npc:bram:3", "a newborn",
                                                                    unnamed=True)
    store.make(None, "c", "person:lives:npc:bram:3", birth_revision=2)  # queued before: not again
    result = {"turn_pipeline": {"changes": [{"type": "person_born", "person": {"id": "person:lives:npc:ada:5"}}]}}
    queued = lives_names_job.queue_names("c", result, {"simulation_state": sim}, 12, job_store=_Jobs())
    assert queued == ["person:lives:npc:ada:5"]
    assert order == ["lives_name:c:person:lives:npc:ada:5:12"]
    assert ("person:lives:npc:ada:5", 12) in store.rows


# --- deaths of age (build step 3) -------------------------------------------------------------------------------------


def _elders(*, years: int = 80, exact: bool = True, **extra: Any) -> dict:
    from app.apps.rpg.foundation.core.seasons import calendar_figures

    per_year = calendar_figures({})["days_per_year"]
    born = {"day": DAY - years * per_year - 1, "exact": exact}
    people = {"npc:old": _person("npc:old", "Old Tam", born=born, location_id="loc:mill", **extra),
              "npc:wife": _person("npc:wife", "Mara"), "npc:son": _person("npc:son", "Pell")}
    sim = _cursor_behind(_simulation(people))
    sim["world_model"]["locations"]["loc:mill"] = {"name": "the Mill", "land": {"settlement": "loc:town"}}
    ties = {"kin:wed": {"id": "kin:wed", "kind": "partner", "state": "wed", "a": "npc:old", "b": "npc:wife",
                        "since": 1, "wed": 1, "source": "made"},
            "kin:son": {"id": "kin:son", "kind": "parent", "a": "npc:old", "b": "npc:son", "since": 1,
                        "source": "made"}}
    sim["family"]["ties"] = ties
    return sim


def test_the_chance_of_dying_of_age_doubles_every_eight_years_to_a_cap() -> None:
    assert lives.age_chance(59) == 0 and lives.age_chance(60) == pytest.approx(0.01)
    assert lives.age_chance(68) == pytest.approx(0.02) and lives.age_chance(92) == pytest.approx(0.16)
    assert lives.age_chance(120) == lives.AGE_MOST


def test_an_elder_dies_of_age_and_the_estate_news_and_ties_follow_in_order(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _elders()
    made = lives.lives_day(sim, DAY)
    died = [change for change in made if isinstance(change, c.PersonDied)]
    assert [(change.npc_id, change.cause, change.place, change.day) for change in died] == [
        ("npc:old", "age", "loc:mill", DAY)]
    after_death = made[made.index(died[0]) + 1:]
    sent = next(change for change in after_death if isinstance(change, c.KinNewsSent))
    assert {row["to"] for row in sent.records} == {"npc:wife", "npc:son"}
    assert all(row["place"] == "loc:mill" and row["day"] == DAY and not row["blamed"] for row in sent.records)
    untied = [change for change in after_death if isinstance(change, c.KinUntied)]
    assert after_death.index(sent) < after_death.index(untied[0])  # the news drawn before the ties end
    after = _after(sim, made)
    assert not K.alive(after, "npc:old") and not K.current_partner(after, "npc:wife")  # the widow free
    assert not any(isinstance(change, c.FeudSworn) for change in made)  # a death of age blames no one


def test_an_approximate_record_dies_like_any_and_no_record_never(monkeypatch) -> None:
    _always(monkeypatch)
    assert any(isinstance(change, c.PersonDied) for change in lives.season_turn(_elders(exact=False), DAY))
    sim = _elders()
    del sim["world_model"]["npcs"]["npc:old"]["born"]
    sim["world_model"]["npcs"]["npc:old"]["age_band"] = "elder"
    assert not any(isinstance(change, c.PersonDied) for change in lives.season_turn(sim, DAY))


def test_the_excluded_and_those_with_the_hero_never_die_of_age(monkeypatch) -> None:
    _always(monkeypatch)
    assert not any(isinstance(change, c.PersonDied) for change in lives.season_turn(_elders(settled=True), DAY))
    sim = _elders()
    sim["present_npc_state"] = {"location_id": "loc:mill", "present_npc_ids": ["npc:old"]}
    sim["player_state"]["location_id"] = "loc:mill"
    assert not any(isinstance(change, c.PersonDied) for change in lives.season_turn(sim, DAY))


def test_a_plague_doubles_the_chance(monkeypatch) -> None:
    sim = _elders(years=60)
    season = lives.season_at(sim, DAY)
    between = (lives.chance(0.01, season) + lives.chance(0.02, season)) / 2
    monkeypatch.setattr(lives, "_roll", lambda *_args: between)
    assert not any(isinstance(change, c.PersonDied) for change in lives.season_turn(sim, DAY))
    monkeypatch.setattr(lives, "_plague", lambda *_args: True)
    assert any(isinstance(change, c.PersonDied) for change in lives.season_turn(sim, DAY))


def test_family_off_and_world_lives_off(monkeypatch) -> None:
    _always(monkeypatch)
    sim = _elders()
    sim["campaign_rules"]["settings"]["family"] = "off"
    assert any(isinstance(change, c.PersonDied) for change in lives.season_turn(sim, DAY))
    sim["campaign_rules"]["settings"]["world_lives"] = "off"
    assert not any(isinstance(change, c.PersonDied) for change in lives.season_turn(sim, DAY))


def test_a_death_of_age_is_word_where_they_died_and_no_child_dies_of_it() -> None:
    from app.apps.rpg.foundation.state.reducer import ChangeRejected
    from app.apps.rpg.rules.word.world import family_word

    sim = _elders()
    word = family_word(sim, [c.PersonDied(npc_id="npc:old", place="loc:mill", day=DAY, name="Old Tam")])
    made = next(change for change in word if isinstance(change, c.WordMade))
    assert made.word["id"] == "family:died:npc:old" and made.word["act"] == "died"
    assert "Old Tam died of old age." in made.word["text"]
    sim["world_model"]["npcs"]["npc:kid"] = _person("npc:kid", "Kid", age_band="child")
    with pytest.raises(ChangeRejected):
        reduce({"simulation_state": sim}, [c.PersonDied(npc_id="npc:kid", day=DAY)])


# --- review round 1: exclusions, season lengths, ages, a rewind's names -----------------------------------------------


def test_the_protected_the_cast_keepers_officeholders_and_the_courted_are_never_paired(monkeypatch) -> None:
    from app.apps.rpg.rules import direction
    from app.apps.rpg.foundation.state import arc_book as threads
    from app.apps.rpg.rules import broker_world as brokers
    from app.apps.rpg.rules.party import romance
    from app.apps.rpg.foundation.state import politics_book as politics

    _always(monkeypatch)
    monkeypatch.setattr(direction, "protected", lambda _sim, **_kw: {"npc:ada"})
    monkeypatch.setattr(threads, "threads", lambda _sim: [{"id": "thread:1", "status": "running"}])
    monkeypatch.setattr(threads, "cast_of", lambda _row: {"npc:bram"})
    monkeypatch.setattr(brokers, "brokers", lambda _sim: [{"id": "broker:1"}])
    monkeypatch.setattr(brokers, "keepers", lambda _row: ["npc:cora"])
    monkeypatch.setattr(politics, "polities", lambda _sim: {"p:1": {"offices": {"o:1": {"holder": "npc:dov"}}}})
    monkeypatch.setattr(romance, "stage_of", lambda _sim, npc: "courting" if npc == "npc:edda" else "none")
    sim = _cursor_behind(_simulation())
    assert {"npc:ada", "npc:bram", "npc:cora", "npc:dov", "npc:edda"} <= lives.excluded(sim)
    paired = {person for change in lives.season_turn(sim, DAY) if isinstance(change, c.KinTied)
              for person in (change.tie["a"], change.tie["b"])}
    assert paired and not paired & {"npc:ada", "npc:bram", "npc:cora", "npc:dov", "npc:edda"}


def test_kin_within_three_ties_are_never_paired(monkeypatch) -> None:
    _always(monkeypatch)
    people = {"npc:ada": _person("npc:ada", "Ada"), "npc:bram": _person("npc:bram", "Bram"),
              **{link: _person(link, link[4:].upper(), settled=True) for link in ("npc:x", "npc:y", "npc:z")}}

    def chain(*links: str) -> dict:
        return {f"kin:{one}:{other}": {"id": f"kin:{one}:{other}", "kind": "sibling", "a": one, "b": other,
                                       "since": 1, "source": "made"} for one, other in zip(links, links[1:])}

    cousins = _cursor_behind(_simulation(people, family={"ties": chain("npc:ada", "npc:x", "npc:y", "npc:bram")}))
    assert not [change for change in lives.season_turn(cousins, DAY) if isinstance(change, c.KinTied)]
    far = _cursor_behind(_simulation(people, family={"ties": chain("npc:ada", "npc:x", "npc:y", "npc:z",
                                                                   "npc:bram")}))
    assert [change for change in lives.season_turn(far, DAY) if isinstance(change, c.KinTied)]


def test_six_seasons_or_four_uneven_come_to_the_same_year() -> None:
    for lengths in ([60] * 6, [100, 80, 120, 60]):
        stays = 1.0
        for length in lengths:
            stays *= 1 - lives.chance(0.3, {"length": length, "year_days": 360})
        assert abs((1 - stays) - 0.3) < 1e-9


def test_a_couple_with_no_ages_expects_no_child(monkeypatch) -> None:
    _always(monkeypatch)
    people = {npc: {"id": npc, "name": name, "location_id": "loc:square"}
              for npc, name in (("npc:ada", "Ada"), ("npc:bram", "Bram"))}
    sim = _wed(_cursor_behind(_simulation(people)), "npc:ada", "npc:bram")
    assert not [change for change in lives.season_turn(sim, DAY) if isinstance(change, c.LivesExpected)]


def test_after_a_rewind_a_newborn_whose_name_was_undone_is_queued_again_at_its_revision(monkeypatch) -> None:
    store, order, pending = _Names(), [], []

    class _Proposals:
        def pending_of_kind(self, _context, _campaign, kind):
            assert kind == "lives_name"
            return [{"payload": {"child": child}} for child in pending]

    class _Work:
        rpg_lives_names = store
        rpg_proposals = _Proposals()

        def commit(self) -> None:
            pass

    @contextlib.contextmanager
    def unit():
        yield _Work()

    class _Jobs:
        def create_job_once(self, request, *, idempotency_key):
            order.append(idempotency_key)
            return type("Job", (), {"id": "job-1"})()

    monkeypatch.setattr(sys.modules["app.persistence.unit_of_work"], "unit_of_work", unit)
    monkeypatch.setattr(sys.modules["app.runtime.tenant_context"], "current_tenant", lambda: object())
    sim = _newborn()
    child = lives.waiting(sim)[0]
    store.make(None, "c", child, birth_revision=10)
    store.finish(None, "c", child, birth_revision=10, proposed=True)  # its name was proposed
    rewind = {"turn_pipeline": {"changes": [{"type": "revision_restored", "source_revision": 11}]}}
    pending.append(child)  # a rewind that kept the proposal: it folds in yet, not asked again
    assert lives_names_job.queue_names("c", rewind, {"simulation_state": sim}, 12, job_store=_Jobs()) == []
    pending.clear()  # undone with its timeline: asked again at the rewind's revision
    assert lives_names_job.queue_names("c", rewind, {"simulation_state": sim}, 13, job_store=_Jobs()) == [child]
    assert order == [f"lives_name:c:{child}:13"]
    assert lives_names_job.queue_names("c", {}, {"simulation_state": sim}, 14, job_store=_Jobs()) == []
    assert lives_names_job.queue_names("c", rewind, {"simulation_state": sim}, 15, job_store=_Jobs()) == []  # at work
    store.rows[(child, 13)]["state"] = "spent"  # its budget spent: described for good, whatever is undone
    assert lives_names_job.queue_names("c", rewind, {"simulation_state": sim}, 16, job_store=_Jobs()) == []


def test_the_claim_check_refuses_a_wedding_birth_or_death_not_committed_by_subject() -> None:
    from app.apps.rpg.rules import life_claims as claims

    sim = _elders()
    sim["world_model"]["npcs"]["npc:old"]["dead"] = True
    known = claims.facts(sim)
    assert known["Old Tam"] == {"dead": True, "wed": True, "parent": True, "word": False}
    assert known["Pell"] == {"dead": False, "wed": False, "parent": False, "word": False}
    assert claims.claimed("Old Tam died in the night; the bells rang for him.", known) == []  # committed
    assert claims.claimed("Pell died at the mill.", known) == ["Pell died"]
    assert claims.claimed("They mourn Pell at the inn.", known) == ["Pell died"]
    assert claims.claimed("Pell and Bram were wed at dawn.", known) == ["Pell wed"]
    assert claims.claimed("A child was born to Pell.", known) == ["Pell had a child"]
    assert claims.claimed("Mara and Pell were married last spring.", known) == ["Pell wed"]  # Mara was wed
    # Named beside such a word, never its subject: nothing claimed of them.
    assert claims.claimed("Pell's father died years ago. Pell weeps at a wedding.", known) == []
    assert claims.claimed("Pell watched the dog that died.", known) == []


def test_the_claim_check_leaves_figures_of_speech_and_ordinary_words_alone() -> None:
    from app.apps.rpg.rules import life_claims as claims

    alive = {"dead": False, "wed": False, "parent": False}
    known = {name: dict(alive) for name in ("Hope", "Ash", "Grace", "Will", "Mara")}
    for sentence in ("All hope died with the last light.", "The ash was buried under fresh snow.",
                     "His grace had died away.", "You will die here. Will dies?", "Mara's grave expression says enough.",
                     "Mara is dead tired.", "Mara was dead set on it.", "Mara is dead serious.",
                     "Mara was buried in work all morning.", "If you go, Mara dies.", "The fire died down by Mara."):
        assert claims.claimed(sentence, known) == [], sentence
    assert claims.claimed("Mara died at dawn.", known) == ["Mara died"]
    assert claims.claimed("Mara is dead.", known) == ["Mara died"]


def test_a_longer_name_is_checked_by_its_words_too() -> None:
    from app.apps.rpg.rules import life_claims as claims

    sim = _simulation({"npc:t": _person("npc:t", "Captain Thorin Ironfist")})
    known = claims.facts(sim)
    assert set(known) == {"Captain Thorin Ironfist", "Thorin", "Ironfist"}  # a title is no key
    assert claims.claimed("On the wall, Thorin died.", known) == ["Thorin died"]
    # a single word opening the sentence may be an ordinary word, unless the whole name is in the text
    assert claims.claimed("Thorin died on the wall.", known) == []
    assert claims.claimed("Captain Thorin Ironfist held. Thorin died on the wall.", known) == ["Thorin died"]


CLAIMS_CAUGHT = ["Mara Ironfist died in the night.", "Mara died in the night.", "In the night, Ironfist died.",
                 "Tom is dead.", "Tom has died.", "Tom lies dead in the road.", "Tom dies at dawn.",
                 "Tom passed away last week.", "Tom died of a fever.", "Tom and Mara were married at midsummer.",
                 "Tom married Mara.", "Tom weds Mara at dawn.", "Mara gives birth to a son.",
                 "Mara had a daughter in spring.", "Tom was dead by morning.", "The late Tom left nothing.",
                 "Tom's funeral was small.", "Tom was married to Mara.", "A child born to Tom.", "Tom died."]
CLAIMS_LEFT = ["All hope died.", "Summer died into autumn.", "Harrowgate died with the mines.",
               "Wil's baby sister sleeps in the cradle.", "Tom had a child's fear of the dark.",
               "Mara had a baby on her hip, her sister's.", "Tom is wedded to the old ways.",
               "Tom was married to the sea.", "Tom lay dead to the world on the bench.",
               "Tom was dead weight on the rope.", "Tom died laughing at the joke.", "Tom died a little inside.",
               "Tom's death grip on the tankard eased.", "If you go, Tom dies.", "Tom nearly died.",
               "Tom would have died.", "Ada's brother died.", "Cooper died.", "Will Tom die?",
               "Tom says Mara died.", "Tom could have wed Mara.", '"Tom died?" you ask, and Mara shakes her head.',
               "You ask Mara whether Tom died at the ford.", "You ask the innkeeper about Tom's death.",
               "Tom's death would leave the mill without a master.", "The death of Tom would break Mara.",
               "Tom died at the ford, or so the story goes."]


def test_the_claim_check_is_precise_on_the_reviews_sentences() -> None:
    from app.apps.rpg.rules import life_claims as claims

    sim = _simulation({f"npc:{index}": _person(f"npc:{index}", name) for index, name in enumerate(
        ("Mara Ironfist", "Tom", "Hope", "Wil", "Summer Vale", "Ada of Harrowgate", "Hal the Cooper", "Mara"))})
    known = claims.facts(sim)
    assert "Harrowgate" not in known and "Cooper" not in known
    for sentence in CLAIMS_CAUGHT:
        assert claims.claimed(sentence, known), sentence
    for sentence in CLAIMS_LEFT:
        assert claims.claimed(sentence, known) == [], sentence

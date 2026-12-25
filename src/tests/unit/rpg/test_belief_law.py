"""The sacred and the law (docs/rpg/design/belief-and-culture.md, sections 9, 10.1 and 10.2): sacred law and crime's
sacred mark, sanctuary and who waits outside it, and politics' anathema."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.belief import acts as A
from app.apps.rpg.rules.belief import law as Lw
from app.apps.rpg.rules.belief import standing as St
from app.apps.rpg.rules.belief import world as W
from app.apps.rpg.rules.crime import record as Rc
from app.apps.rpg.rules.politics import anathema as An
from app.apps.rpg.rules.politics import issues as I
from app.apps.rpg.rules.politics import polities as P
from app.apps.rpg.rules.politics import sitting as V
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.foundation.state import word_book as WS

DAY = 1440
NOW = 10
MINUTE = NOW * DAY + 12 * 60


def _block() -> dict:
    hill = {"id": "hill", "name": "The Hill", "kind": "faith", "sanctuary": True,
            "taboos": ["kill_in_sacred_place", "theft_from_sacred_place"], "rites": ["confession"],
            "penances": ["fast"], "officiant_roles": ["priest"],
            "observance_places": [{"location": "shrine", "primary": True}]}
    return {"creeds": [hill], "places": {"town": {"creeds": {"hill": 1000}}}}


def _locations() -> dict:
    return {place: {"location_id": place, "name": place.title(), "region_id": "r", "land": {"settlement": "town"}}
            for place in ("town", "shrine", "market")}


def _temple(kit: str = "theocratic", **more) -> dict:
    block = {"kit": kit, "creed": "hill", "seat": "shrine", "ground": ["town"], **more}
    return P.authored({"id": "temple", "name": "The Temple", "leader": "priest", "polity": block})


def _document(*, kit: str = "theocratic", at: str = "shrine", politics: bool = True, customs: str = "usual",
              **more) -> dict:
    belief, findings = W.checked(_block(), calendar={}, locations=_locations(), regions=["r"])
    assert findings == []
    simulation = {
        "rng_seed": 7, "environment": {"absolute_minutes": MINUTE},
        "campaign_rules": {"settings": {"customs_faith": customs}},
        "world_model": {"locations": _locations(), "belief": belief,
                        "economy": {"settlements": {"town": {"anchor": "market", "households": 40}}},
                        "npcs": {"priest": {"id": "priest", "name": "Mother Ide", "role": "priest",
                                            "location_id": "shrine", "creed": "hill"}}},
        "player_state": {"location_id": at, "level": 2, "inventory_state": {"currency": {"copper": 500}}},
        "present_npc_state": {"location_id": at, "present_npc_ids": []},
        "word": WS.empty(), "belief": {"creed": {"held": "hill", "since": None, "past": []}}}
    if politics:
        simulation["politics"] = {"polities": {"temple": _temple(kit, **more)}, "authority": {"town": {"law": "temple"}}}
    return {"manifest": {"id": "c", "schema_version": 56}, "state": {"player": {"name": "Asha"}},
            "simulation_state": simulation}


def _sim(document: dict) -> dict:
    return document["simulation_state"]


# --- sacred law (section 9) ----------------------------------------------------------------------------------------


def test_sacred_law_holds_under_a_polity_of_the_creed_with_a_theocratic_or_sect_kit() -> None:
    assert Lw.sacred_law(_sim(_document()), "shrine")
    assert Lw.sacred_law(_sim(_document(kit="sect")), "shrine")
    assert not Lw.sacred_law(_sim(_document(kit="feudal")), "shrine")
    assert not Lw.sacred_law(_sim(_document()), "market")  # no observance place
    assert not Lw.sacred_law(_sim(_document(politics=False)), "shrine")


def test_a_sacred_theft_or_killing_is_its_own_offence_aggravated() -> None:
    sim = _sim(_document())
    assert Lw.sacred_act(sim, "theft", "shrine") and Lw.sacred_act(sim, "killing", "shrine")
    assert not Lw.sacred_act(sim, "assault", "shrine")  # its creed holds no violence taboo
    assert not Lw.sacred_act(sim, "theft", "market")
    plain, _ = Rc.fine_of(sim, "", "theft")
    marked, _ = Rc.fine_of(sim, "", "theft", sacred=True)
    assert marked == plain * 3 // 2
    assert Rc.fine_of(sim, "", "killing", sacred=True)[0] == 0  # a killing stays unfined
    offence = Rc.identify(sim, law_id="law:x", incident_id="inc:a", kind="theft", how="witness", sacred=True)[0]
    assert (offence.severity, offence.sacred) == (3, True)
    killing = Rc.identify(sim, law_id="law:x", incident_id="inc:b", kind="killing", how="witness", sacred=True)[0]
    assert killing.severity == 5
    # Light: no sacrilege offence, though sacred law still holds (its sanctuary stays)
    light = _sim(_document(customs="light"))
    assert Lw.sacred_law(light, "shrine") and not Lw.sacred_act(light, "theft", "shrine")


# --- sanctuary (section 10.1) --------------------------------------------------------------------------------------


def test_sanctuary_is_offered_where_the_law_honours_it_and_holds_seven_days() -> None:
    sim = _sim(_document())
    assert ("rite:sanctuary:hill", "take sanctuary with The Hill") in A.choices(sim)
    done = A.act(sim, "rite:sanctuary:hill")
    assert done.changes == [c.SanctuaryTaken(place="shrine", minute=MINUTE, until=MINUTE + 7 * DAY)]
    held = _sim(reduce(_document(), done.changes)[0])
    assert Lw.sanctuary_held(held, "shrine", MINUTE + 60)
    assert not Lw.sanctuary_held(held, "shrine", MINUTE + 7 * DAY)  # at its term
    assert not Lw.sanctuary_held(held, "market", MINUTE + 60)
    assert A.act(held, "rite:sanctuary:hill").refused  # never taken again while held
    feudal = _sim(_document(kit="feudal"))
    assert A.act(feudal, "rite:sanctuary:hill").refused
    honoured = _sim(_document(kit="feudal", honours_sanctuary=True))
    assert not A.act(honoured, "rite:sanctuary:hill").refused


def test_an_ended_sanctuary_starts_its_cooldown() -> None:
    document = reduce(_document(), [c.SanctuaryTaken(place="shrine", minute=MINUTE, until=MINUTE + 7 * DAY),
                                    c.SanctuaryLeft(place="shrine", why="left", minute=MINUTE + 60)])[0]
    assert "again so soon" in Lw.sanctuary_refused(_sim(document), "shrine", MINUTE + 120)
    assert Lw.sanctuary_refused(_sim(document), "shrine", MINUTE + 31 * DAY) == ""


def test_the_watch_waits_outside_sanctuary_unless_the_hero_gives_up() -> None:
    from app.apps.rpg.rules.crime import arrest

    document = reduce(_document(), [c.SanctuaryTaken(place="shrine", minute=MINUTE, until=MINUTE + 7 * DAY)])[0]
    assert arrest.open_arrest(_sim(document), "law:x", ["priest"], turn_key="t") is None


def test_a_profaned_place_gives_no_sanctuary_until_forgiven() -> None:
    document = _profane(_document())
    assert "not forgiven" in Lw.sanctuary_refused(_sim(document), "shrine", MINUTE)
    forgiven = reduce(document, [c.Forgiven(creed="hill", through=MINUTE)])[0]
    assert Lw.sanctuary_refused(_sim(forgiven), "shrine", MINUTE) == ""


# --- anathema (section 10.2) ---------------------------------------------------------------------------------------


def _profane(document: dict, minute: int = MINUTE - DAY) -> dict:
    row = R.word_row(word_id=f"profaned:{minute}", act="profaned", day=minute // DAY, minute=minute, source="seen",
                     actor=WS.HERO, place="shrine", settlement="town")
    row["belief"] = {"violations": [{"kind": "creed", "id": "hill", "taboo": "theft_from_sacred_place"}],
                     "sacred": True}
    sent, due = R.releases(_sim(document), row, ["shrine"], day=minute // DAY, weight=2, named=True, minute=minute)
    return reduce(document, [R.made(row, sent, due=due)])[0]


def test_the_archetype_clergy_are_devout_and_lean_toward_acting_on_the_faith() -> None:
    blocs = _temple()["blocs"]
    assert {row["name"]: row.get("devout", False) for row in blocs.values()} == {
        "the clergy": True, "the orders": False, "the faithful": True, "the heretics": False}
    assert V._lean(blocs["bloc:0"], "excommunicate", "faith") == An.DEVOUT_LEAN
    assert V._lean(blocs["bloc:1"], "excommunicate", "faith") == 0


def test_a_profaned_word_at_the_seat_brings_an_anathema_and_forgiveness_a_pardon() -> None:
    sim = _sim(_document())
    assert An.signal(sim, "temple", NOW) == (0, "", "")
    assert An.signal(_sim(_profane(_document(customs="light"))), "temple", NOW) == (0, "", "")  # Light: no proposal
    document = _profane(_document())
    sim = _sim(document)
    assert An.signal(sim, "temple", NOW) == (An.PRESSURE, An.DECLARE, An.HERO)
    matter = I.matter(sim, "temple", NOW)
    assert (matter["issue"], matter["proposal"], matter["target"]) == ("faith", "excommunicate", "hero")
    assert V.decide(sim, "temple", matter, NOW).passed == "excommunicate"
    declared = An.carried(sim, "temple", "excommunicate", "hero", NOW)
    assert declared == [c.AnathemaDeclared(polity_id="temple", subject="hero", creed="hill", day=NOW,
                                           word_id=f"anathema:temple:hero:{NOW}")]
    document = reduce(document, declared)[0]
    assert An.signal(_sim(document), "temple", NOW + 1) == (0, "", "")  # one at a time; nothing yet forgiven
    assert An.carried(_sim(document), "temple", "excommunicate", "hero", NOW + 1) == []
    forgiven = reduce(document, [c.Forgiven(creed="hill", through=(NOW + 1) * DAY)])[0]
    assert An.signal(_sim(forgiven), "temple", NOW + 2) == (An.PRESSURE, An.PARDON, An.HERO)
    lifted = An.carried(_sim(forgiven), "temple", "pardon", "hero", NOW + 2)
    assert lifted == [c.AnathemaLifted(polity_id="temple", subject="hero", why="sitting", day=NOW + 2)]
    assert An.rows(_sim(reduce(forgiven, lifted)[0])) == {}


def test_a_hero_forgiven_before_the_sitting_is_not_declared_and_a_declaration_never_shuts_the_way_back() -> None:
    document = _profane(_document())
    forgiven = reduce(document, [c.Forgiven(creed="hill", through=MINUTE - DAY + 30)])[0]
    # the sitting was called on the profanation; by its day the hero is forgiven: nothing is declared
    assert An.carried(_sim(forgiven), "temple", "excommunicate", "hero", NOW) == []
    # a declaration that passed anyway (forgiven earlier than its day) is lifted by the next pardon
    declared = reduce(forgiven, [c.AnathemaDeclared(polity_id="temple", subject="hero", creed="hill", day=NOW,
                                                    word_id=f"anathema:temple:hero:{NOW}")])[0]
    assert An.signal(_sim(declared), "temple", NOW + 1) == (An.PRESSURE, An.PARDON, An.HERO)


def test_an_anathemas_word_is_told_and_kept_while_in_force() -> None:
    from app.apps.rpg.rules.word.world import politics_word

    document = _profane(_document())
    declared = An.carried(_sim(document), "temple", "excommunicate", "hero", NOW)
    document = reduce(document, declared)[0]
    told = politics_word(_sim(document), _sim(document), declared, [], day=NOW)
    assert any(getattr(change, "type", "") == "word_made" for change in told)
    document = reduce(document, told)[0]
    assert An.in_force_words(_sim(document)) == {f"anathema:temple:hero:{NOW}"}
    assert St.standing(_sim(document), "hill", "town", NOW) == "anathema"


def test_an_anathema_on_a_dead_or_fallen_ruler_is_removed_with_no_word() -> None:
    document = _document()
    sim = _sim(document)
    sim["politics"]["polities"]["realm"] = P.authored({"id": "realm", "name": "The Realm", "leader": "lord",
                                                       "polity": {"kit": "feudal", "seat": "market"}})
    sim["world_model"]["npcs"]["lord"] = {"id": "lord", "name": "Lord Brann", "location_id": "market"}
    document = reduce(document, [c.AnathemaDeclared(polity_id="temple", subject="lord", creed="hill", day=NOW)])[0]
    assert An.removed(_sim(document), NOW) == []
    _sim(document)["world_model"]["npcs"]["lord"]["dead"] = True
    assert An.removed(_sim(document), NOW + 1) == [c.AnathemaLifted(polity_id="temple", subject="lord", why="death",
                                                                    day=NOW + 1)]


def test_an_anathema_on_a_ruler_costs_their_devout_realm_legitimacy_daily_once_heard() -> None:
    from app.apps.rpg.rules import political_kits as K
    from app.apps.rpg.rules.politics import legitimacy as G
    from app.apps.rpg.rules.word.world import politics_word

    document = _document()
    sim = _sim(document)
    sim["politics"]["polities"]["realm"] = P.authored({"id": "realm", "name": "The Realm", "leader": "lord",
                                                       "polity": {"kit": "feudal", "seat": "market",
                                                                  "ground": ["town"]}})
    sim["world_model"]["npcs"]["lord"] = {"id": "lord", "name": "Lord Brann", "location_id": "market"}
    assert An.cause(sim, "realm", NOW) == ([], None)
    declared = [c.AnathemaDeclared(polity_id="temple", subject="lord", creed="hill", day=NOW,
                                   word_id=f"anathema:temple:lord:{NOW}")]
    document = reduce(document, declared)[0]
    document = reduce(document, politics_word(_sim(document), _sim(document), declared, [], day=NOW))[0]
    subjects, base = An.cause(_sim(document), "realm", NOW)
    assert subjects == ["temple"] and base == -1  # the church alone is under 50 influence
    assert "anathema" in G.causes_today(_sim(document), "realm", NOW)
    assert G.effect(K.KITS["feudal"], "anathema", 1, base=base) == -2
    assert An.cause(_sim(document), "temple", NOW) == ([], None)  # no other polity's legitimacy is touched

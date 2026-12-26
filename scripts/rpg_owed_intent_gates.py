"""The intent model gates owed by politics, family and travel modes (docs/rpg/current-state.md, "Open engineering work").

Four small sets, each over the corpus's scenes with the state its family needs put in place first, read by the turn's
own intent call on RPG's route (``--model``, ``--effort``) and played through ``POST /turn``:

- ``politics`` (politics.md, section 18; the `politics` intent family): Aurelia's Starfall Village, where the Free
  Marches' holders stand, with an announced matter (a proposal open at the next sitting), one holder trusted enough to
  owe the hero a favour, one greedy enough to take a bribe, and an office fallen vacant with someone present who may
  hold it. Petition, favour, bribe and backing lines, and talk about the same people that is no act.
- ``kin`` (family.md, sections 6 to 8; the rest of the `kin` slot after the `home` set): the starter town's tavern, the hero wed to Mira;
  each line aimed at a person present, with the slot it should carry.
- ``travel`` (travel-modes.md, sections 10 to 12; the `by`, `ride_act` and `trip` slots): the starter town's market
  (the Frost Haven coach leaves from there), the same market with an ox cart bought, parked and broken, and a coach
  trip stopped on its way.
- ``combat`` (action-points.md and ammunition.md; the `fight_move` and `bundles` slots, and throwing): Aurelia's grove
  with an echo wolf met and the hero well armed, the same with an empty pistol in hand, and the village's stalls.
- ``undertaking`` (undertakings.md, section 9; the `undertaking` family): Aurelia's village with two of the people
  there planning a break-in the hero knows of (what it is and who), its strongbox's owner and a guard of the watch
  there too; once with the hero not in it, once taking part. Each move the card offers, typed, and talk with the
  same people that is no move. Item text may hold ``{a}``, ``{b}``, ``{owner}`` and ``{guard}``. Without the plan, the same
  two at odds (life-stories-next.md, section 4).

- ``aspiration`` (npc-lives.md, section 8; the talk topics ``aspiration``, ``urge_aspiration`` and
  ``dissuade_aspiration``): the starter town's tavern with someone there (``{p}``) who told the hero they want to
  learn smithing. Asking, urging on and talking out of it, and talk with them that is none of these. ``topics`` names what
  the reading must hold and ``not_topics`` what it must not. Then four of the lines again with the model writing the
  answer, kept for reading under ``said`` beside how code decided they take it. And somebody whose wish needs a teacher,
  with a master the hero has met there or elsewhere (life-stories-next.md, section 3), as ``{learner}`` and
  ``{master}``: these lines are moves, read as the `undertaking` family.
- ``craft`` (professions.md, sections 10 and 12; the ``craft`` family): the starter town's market, where a smith and a
  carpenter stand, the hero learning smithing with goods and made things in the pack. Every act of a trade, and talk that is none.
  Then a lesson that reaches no new level and a piece taken apart in vain, with the model writing the answer.
- ``game`` (leisure.md, section 8; the ``game`` family with its ``play`` and ``cheat``): the starter town's tavern with
  coin to stake, the same just after a stake won from Mira, and the fair of the town's archery, in the morning and at
  noon with the hero entered. Games, contests and cheating, and the lines about cheating that are none.

Item text may hold ``{greedy}``, ``{trusted}``, ``{candidate}`` and ``{office}``: the names the politics scene was
given, filled in at run time (the set doesn't know which holder is greedy until the world is launched). An item is
scored on its family (the eval's ``same_family``), on its target (``target`` a fragment of the reading's target id,
"" for none expected, "*" for any), and on its slots (``slots``: each named slot must hold one of the values given;
``by``, ``game`` and ``money`` are matched as a word in the slot's text). ``--probe`` prepares the scenes with the scripted model and prints
what each offers, with no model call.

    OMNIX_DATABASE_URL=postgresql://...@127.0.0.1:16432/<disposable db> \\
        python scripts/rpg_owed_intent_gates.py --set politics --model haiku --effort low --allow-database <db> \\
        --output docs/measurements/<file>.json
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]

import rpg_intent_eval as E  # noqa: E402
from tests.rehearsal.rpg.recording import add_recording_options, gate_recorded  # noqa: E402
from app.apps.rpg.foundation.state.settlements import settlement_of

SETS = ROOT / "resources" / "benchmarks" / "rpg"
FILES = {"politics": SETS / "politics_set" / "politics.jsonl", "kin": SETS / "kin_set" / "kin.jsonl",
         "travel": SETS / "travel_set" / "travel.jsonl", "combat": SETS / "combat_set" / "combat.jsonl",
         "undertaking": SETS / "undertaking_set" / "undertaking.jsonl",
         "aspiration": SETS / "aspiration_set" / "aspiration.jsonl", "craft": SETS / "craft_set" / "craft.jsonl",
         "game": SETS / "game_set" / "game.jsonl"}
WORLD_OF = {"politics": "aurelia", "kin": "starter", "travel": "starter", "combat": "aurelia", "undertaking": "aurelia",
            "aspiration": "starter", "craft": "starter", "game": "starter"}
VILLAGE_POLITY = "faction:free-marches"
WEALTH = {"gold": 40, "silver": 0, "copper": 0}
# The coach to its far end from either end: the morning coach out may arrive the same day, the afternoon one back
# stop for the night on its way.
FAR_END = {"location:market-road:market-square": "location:market-road:frost-haven",
           "location:market-road:frost-haven": "location:market-road:market-square"}


def _items(name: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in FILES[name].read_text(encoding="utf-8").splitlines() if line.strip()]


# --- politics -------------------------------------------------------------------------------------------------------


def _politics_scene(snapshot: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """The village with the Free Marches' matter announced, a trusted holder, a greedy one and a vacancy (see the
    module's doc). The names put in, for the items' text."""
    from app.apps.rpg.foundation.state import access as _sections
    from app.apps.rpg.rules.politics import acts, succession
    from app.apps.rpg.foundation.state import politics_book as S

    snapshot = copy.deepcopy(snapshot)
    sim = snapshot["simulation_state"]
    row = S.polities(sim)[VILLAGE_POLITY]
    holders = [(oid, npc) for pid, oid, npc in acts.holders_here(sim) if pid == VILLAGE_POLITY]
    assert len(holders) >= 2, holders
    # A matter on an issue nobody presses here, so the pressing ones stay open to petitions.
    row["matter"] = {**(row.get("matter") or {}), "issue": "scarcity", "proposal": "relief"}
    trusted, greedy = holders[0][1], holders[1][1]
    relation = sim.setdefault("relationship_state", {}).setdefault(trusted, {})
    relation["trust"] = acts.FAVOUR_TRUST + 10
    person = ((_sections.world_model_of(sim) or {}).get("npcs") or {}).get(greedy)
    if isinstance(person, dict) and isinstance((person.get("profile") or {}).get("temperament"), dict):
        person["profile"]["temperament"]["greed"] = acts.GREEDY + 1  # the world's own profile is read first
    else:
        profiles = _sections.npc_profiles_of(sim)
        held = profiles.setdefault(greedy, {}) if isinstance(profiles, dict) else {}
        held["temperament"] = {**(held.get("temperament") or {}), "greed": acts.GREEDY + 1}
    assert acts._trait(sim, greedy, "greed") >= acts.GREEDY, "the greedy holder's profile was not changed in place"
    vacant_office, title = "", ""
    offices_seen = {oid: {key: office.get(key) for key in ("title", "kind", "eligibility", "holder")}
                    | {"eligible": succession.eligible(sim, VILLAGE_POLITY, office)}
                    for oid, office in sorted((row.get("offices") or {}).items())}
    for oid, office in sorted((row.get("offices") or {}).items()):
        if oid in {holder[0] for holder in holders[:2]}:
            continue
        office = dict(office)
        office["vacant"] = True
        if not any(npc in acts._present(sim) for npc in succession.eligible(sim, VILLAGE_POLITY, office)):
            office["eligibility"] = "seat_holder"  # the Compact's seats are for its members, none of them here
        if any(npc in acts._present(sim) for npc in succession.eligible(sim, VILLAGE_POLITY, office)):
            row["offices"][oid].update({"vacant": True, "eligibility": office["eligibility"]})
            vacant_office, title = oid, str(office.get("title") or oid)
            break
    names = {"trusted": acts._name(sim, trusted), "greedy": acts._name(sim, greedy), "office": title}
    backs = [offer for offer in acts.offers(sim) if offer.kind == "back"]
    names["candidate"] = acts._name(sim, backs[0].person) if backs else ""
    names["vacant_office_id"] = vacant_office
    names["offices"] = json.dumps(offices_seen, default=str)
    return snapshot, names


# --- undertaking ----------------------------------------------------------------------------------------------------


def _undertaking_scenes(snapshot: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """The village with a break-in planned by two of the people there, the hero knowing what it is and who; its box's
    owner and a guard there too (see the module's doc). The hero not in it, and taking part. The names, for the
    items' text."""
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import ambient_talk, routines
    from app.apps.rpg.rules.crime import law as L
    from app.apps.rpg.rules.crime import places as P
    from app.apps.rpg.rules import economy_figures as F
    from app.apps.rpg.rules.undertakings.finding import person_name

    snapshot = copy.deepcopy(snapshot)
    sim = snapshot["simulation_state"]
    here, minute = routines.hero_location(sim), routines.clock(sim)
    world = L.world_of(sim)
    pool = sorted(ambient_talk.people_here(sim, here, minute, hearing="room", addressee="").pool)
    settlement = settlement_of(world, here) or here
    boxes = [place for place in sorted(world.get("locations") or {})
             if (settlement_of(world, place) or place) == settlement and P.has_strongbox_at(sim, place)
             and P.box_owner(sim, place)]
    aim = boxes[0] if boxes else ""
    owner = P.box_owner(sim, aim) if aim else ""
    guards = L.guards(world, L.law_at(sim, here))
    guard = next((npc for npc in guards if npc in pool), guards[0] if guards else "")
    members = [npc for npc in pool if npc not in {owner, guard}][:2]
    assert len(members) == 2 and owner and guard, (pool, owner, guard)
    for npc in (owner, guard):  # both stand where the hero does
        sim["world_model"]["npcs"][npc]["location_id"] = here
        sim.setdefault("npc_index", {}).setdefault(npc, {})["location_id"] = here
    day = minute // 1440
    trouble = {"id": "trouble:gate:owes", "who": members[0], "kind": "owes", "about": owner, "sum": 40,
               "cause": {"from": "ordinary"}, "since": day}
    uid = "undertaking:gate:0"
    plan = {"id": uid, "kind": "burgle", "settlement": settlement, "since": day,
            "members": [{"npc_id": members[0], "role": "leader"}, {"npc_id": members[1], "role": "partner"}],
            "why": {"trouble": trouble["id"]}, "aim": {"place": aim}, "pot": f"pot:{uid}",
            "steps": [{"step": "s2", "does": "look_over", "who": members[0], "at": here, "from": minute + 1440,
                       "to": minute + 1500}],
            "window": {"at": aim, "from": (day + 3) * 1440 + 23 * 60, "to": (day + 3) * 1440 + 25 * 60, "ways": {}}}
    start = plan["window"]["from"]
    learned = [c.UndertakingLearned(undertaking_id=uid, fact=fact, value=value, how="overheard", source=members[0],
                                    day=day) for fact, value in (("what", "burgle"), ("who", members[0]),
                                                                 ("who", members[1]), ("where", aim),
                                                                 ("when", str(start)))]
    outside, _ = reduce(snapshot, [c.TroubleBegan(trouble=trouble), c.UndertakingBegan(undertaking=plan), *learned])
    inside, _ = reduce(outside, [c.HeroPartChanged(undertaking_id=uid, part="taking_part", by=members[0], day=day)])
    # What it is for, known: the hero may give or lend coin toward it (life-stories.md, 4).
    need, _ = reduce(outside, [c.UndertakingLearned(undertaking_id=uid, fact="why", value="owes", how="told",
                                                    source=members[0], day=day)])
    stranger = _wealthy(need)  # they know the hero too little to borrow from them, so only a gift is on offer
    need = copy.deepcopy(stranger)
    need["simulation_state"].setdefault("relationship_state", {}).setdefault(members[0], {})["trust"] = F.LEND_TRUSTED
    # The night itself (step 5): the hero in it at the place, its window open, both of them there.
    night, _ = reduce(inside, [c.WindowOpened(undertaking_id=uid, how="part", minute=start)])
    night_sim = night["simulation_state"]
    night_sim["environment"]["absolute_minutes"] = start + 10
    night_sim["player_state"]["location_id"] = night_sim["current_location_id"] = aim
    for npc in members:
        night_sim["world_model"]["npcs"][npc]["location_id"] = aim
        night_sim.setdefault("npc_index", {}).setdefault(npc, {})["location_id"] = aim
    names = {"a": person_name(sim, members[0]), "b": person_name(sim, members[1]), "owner": person_name(sim, owner),
             "guard": person_name(sim, guard)}
    return {"village_scheme": outside, "village_scheme_in": inside, "village_night_in": night,
            "village_need": need, "village_need_stranger": stranger}, names


def _odds_scenes(snapshot: dict[str, Any], names: dict[str, str]) -> dict[str, dict[str, Any]]:
    """The same two of the village (life-stories-next.md, section 4), with a quarrel one of them told the hero of; and
    then the other ready to talk, an hour to be named."""
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state import kinship, social_book
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.social import ties
    from app.apps.rpg.rules.undertakings import beside, peace
    from app.apps.rpg.rules.undertakings.finding import person_name

    sim = snapshot["simulation_state"]
    day, people = kinship.today(sim), sorted(sim["world_model"]["npcs"])
    one, other = (next(npc for npc in people if person_name(sim, npc) == names[key]) for key in ("a", "b"))
    cold = ties.moved(sim, one, other, 0, "argued", day, to=-2, quarrel=True)
    quarrel = {"id": "trouble:gate:quarrel", "who": one, "kind": "quarrel", "about": other,
               "cause": {"from": "ordinary"}, "since": day}
    told = c.PrivateHeard(npc_id=social_book.HERO, day=day, heard={
        "id": "heard:gate", "about": quarrel["id"], "what": "quarrel", "subject": one, "from": one, "first": one,
        "sure": "told", "knows": ["name"], "day": day})
    odds, _ = reduce(snapshot, [*cold, c.TroubleBegan(trouble=quarrel), told])
    made = beside.move(odds["simulation_state"], "speak_for", trouble_id=peace.pair_id(one, other), target=other,
                       turn_key="gate")
    assert not made.refused and made.changes, made
    ready, _ = reduce(odds, made.changes)
    assert peace.trying(ready["simulation_state"], one, other), made.lines
    return {"village_at_odds": odds, "village_ready": ready}


def _wish_scenes(snapshot: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """The tavern with somebody who told the hero they want to learn smithing, and a smith the hero has met
    (life-stories-next.md, section 3): here too, and then elsewhere. The town's cast has no trade to teach, so one of
    those with no part in its story is made the smith."""
    from app.apps.rpg.foundation.state import changes as c
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import ambient_talk, routines
    from app.apps.rpg.rules.aspirations import view
    from app.apps.rpg.rules.undertakings import wishing
    from app.apps.rpg.rules.undertakings.finding import person_name

    base = snapshot["simulation_state"]
    here = routines.hero_location(base)
    pool = sorted(ambient_talk.people_here(base, here, routines.clock(base), hearing="room", addressee="").pool)
    elsewhere = next(place for place in sorted(base["world_model"]["locations"]) if place != here)
    for learner in pool:
        for master in sorted(set(base["world_model"]["npcs"]) - {learner}):
            tried = _with_wish(snapshot, learner, "smithing")
            sim = tried["simulation_state"]
            sim["world_model"]["npcs"][master].update(
                {"role": "smith", "trades": [{"trade": "smithing", "level": "master"}]})
            said, changes = view.told_changes(sim, learner, routines.clock(sim) // 1440)
            if not said:
                break
            near, _ = reduce(tried, [*changes, *(c.EntryMet(entry_id=npc, kind="met") for npc in (learner, master))])
            away = copy.deepcopy(near)
            _stand(near["simulation_state"], master, here)
            scene = near["simulation_state"].setdefault("present_npc_state", {})  # in the scene, whatever their day says
            scene.update({"location_id": here, "present_npc_ids": sorted({*(scene.get("present_npc_ids") or ()), *pool, master})})
            _stand(away["simulation_state"], master, elsewhere)
            found = [{(row["move"], row["target"]) for row in wishing.offers(one["simulation_state"])}
                     for one in (near, away)]
            if ("carry", master) in found[0] and ("name_one", master) in found[1]:
                return {"tavern_learner": near, "tavern_learner_away": away}, {
                    "learner": person_name(sim, learner), "master": person_name(sim, master)}
    raise AssertionError(f"nobody in the tavern can be taught smithing by anybody of the town: {pool}")


def _stand(sim: dict[str, Any], npc: str, place: str) -> None:
    sim["world_model"]["npcs"][npc]["location_id"] = place
    sim.setdefault("npc_index", {}).setdefault(npc, {})["location_id"] = place


def _with_wish(snapshot: dict[str, Any], npc: str, trade: str) -> dict[str, Any]:
    """The world with ``npc`` marked as wanting to learn ``trade``, glad to tell the hero."""
    tried = copy.deepcopy(snapshot)
    sim = tried["simulation_state"]
    rows = sim["world_model"].setdefault("routines", [])
    mine = next((row for row in rows if row.get("npc_id") == npc), None)
    if mine is None:
        mine = {"npc_id": npc, "schedule": [], "goals": []}
        rows.append(mine)
    mine["goals"] = [*(mine.get("goals") or []), {"goal_id": "gate-goal", "summary": f"Learn {trade}", "priority": 3,
                                                   "aspires": "learn_trade", "of": {"trade": trade},
                                                   "shares": "freely"}]
    sim.setdefault("relationship_state", {}).setdefault(npc, {})["trust"] = 60
    return tried


# --- aspiration -----------------------------------------------------------------------------------------------------

READ_ALOUD = ("aspiration-0001", "aspiration-0004", "aspiration-0009", "aspiration-0012")


def _aspiration_scene(snapshot: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str], str]:
    """The tavern with someone there who trusts the hero and has told them they want to learn smithing."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import ambient_talk, routines
    from app.apps.rpg.rules.aspirations import view
    from app.apps.rpg.rules.undertakings.finding import person_name

    here = snapshot["simulation_state"]
    pool = sorted(ambient_talk.people_here(here, routines.hero_location(here), routines.clock(here), hearing="room",
                                           addressee="").pool)
    for npc in pool:
        tried = _with_wish(snapshot, npc, "smithing")
        sim = tried["simulation_state"]
        said, changes = view.told_changes(sim, npc, routines.clock(sim) // 1440)
        if not said:
            continue
        told, _ = reduce(tried, changes)
        if view.known(told["simulation_state"], npc):
            return told, {"p": person_name(sim, npc)}, said
    raise AssertionError(f"nobody in the tavern can want to learn smithing: {pool}")


# --- craft ----------------------------------------------------------------------------------------------------------

# Told by the model: the first of several lessons, and two things taken apart. The bow is common and has no pattern; the
# sword's is learned on a check, so the report says beside the prose whether it was.
TOLD_OF = ("craft-0005", "craft-0004", "craft-0003")
# What would say more than happened: a level reached, or how the thing is made learned.
MORE = re.compile(r"\byou(?:'re| are) now (?:able|a master)\b|\bnew level\b|\bmaster(?:ed|y)\b|\bpattern\b"
                  r"|\byou (?:now )?(?:know|understand|have learned|learn) how (?:it|the \w+)\b", re.IGNORECASE)


def _craft_scene(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The market with the hero early in smithing, rich enough for a lesson, and with what the lines name in the pack."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.crafts import materials
    from app.apps.rpg.rules.interactions.gear_items import definition, instance_row

    there = _wealthy(snapshot)
    sim = there["simulation_state"]
    pack = sim["player_state"]["inventory_state"]["items"]
    for one in ("item:caravan-guards-sword", "item:hunting-bow", "item:longbow-of-the-boreal-wind"):
        pack.append(instance_row(sim, definition(sim, one), level=1, quantity=1))
    sim.setdefault("crafts", {}).setdefault("trades", {})["smithing"] = {"level": "learning", "practice": 0}
    return reduce(there, [materials.good_row(sim, group, 6) for group in ("metal", "timber")])[0]


def _craft_told(runner: Any, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The lines played with the model writing the answer, the question code asks first agreed to; what was learned by
    the campaign, and the words that would claim more, for a reader to judge."""
    os.environ.pop("OMNIX_RPG_NARRATIVE_WRITER_MODE", None)
    told, session_id = [], runner.sessions[WORLD_OF["craft"]]

    def crafts() -> dict[str, Any]:
        return dict(runner.harness.load(session_id)["simulation_state"].get("crafts") or {})

    for item in items:
        runner.restore(session_id, runner.snapshots[(WORLD_OF["craft"], item["scene"])])
        before = crafts()
        response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": item["input"]})
        body = response.json() if response.status_code == 200 else {}
        cards = ((body.get("outcome") or {}).get("presentation") or {}).get("choices") or []
        if cards:
            body = _card_turn(runner, session_id, cards[0])
        after = crafts()
        visible = body.get("visible_response") if isinstance(body.get("visible_response"), dict) else {}
        said = str(visible.get("plain_text") or body.get("narration") or "")
        told.append({"id": item["id"], "input": item["input"], "asked_first": bool(cards),
                     "patterns_learned": sorted(set(after.get("patterns") or {}) - set(before.get("patterns") or {})),
                     "level": [(row.get("trades") or {}).get("smithing", {}).get("level") for row in (before, after)],
                     "said": said[:1200], "says_more": MORE.findall(said)})
    return told


# --- game -----------------------------------------------------------------------------------------------------------


def _game_scenes(tavern: dict[str, Any], market: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The tavern with coin to stake, the same with a stake just won from Mira, and the fair on the day of the town's
    archery: at ten, and at noon with the hero entered."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules import contests, leisure

    table = _wealthy(tavern)
    after: dict[str, Any] = {}
    for _day in range(40):  # a day's throws are the day's own: the first day the hero wins
        after = copy.deepcopy(after or table)
        after["simulation_state"]["environment"]["absolute_minutes"] += contests.DAY
        done = leisure.play(after["simulation_state"], "npc:mira", game_words="dice", money="two coppers")
        if any(getattr(change, "result", "") == "won" for change in done.changes):
            after, _ = reduce(after, done.changes)
            break
    last = after["simulation_state"]["leisure"]["last_win"]
    after["simulation_state"]["environment"]["absolute_minutes"] = last["minute"]
    fair = _wealthy(market)
    sim = fair["simulation_state"]
    today = leisure.today(sim)
    contest = next(one for day in range(today, today + 366) if (one := contests.here(sim, day)))
    sim["environment"]["absolute_minutes"] = contest.day * contests.DAY + 10 * 60
    assert contests.announced(sim), "too few people here for the contest"
    entered = contests.enter(sim)
    assert not entered.refused, entered.lines
    noon, _ = reduce(fair, entered.changes)
    noon["simulation_state"]["environment"]["absolute_minutes"] = contest.day * contests.DAY + contests.NOON
    return {"tavern_table": table, "tavern_won": after, "fair_morning": fair, "fair_noon": noon}


# --- kin ------------------------------------------------------------------------------------------------------------


def _kin_scene(snapshot: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The tavern with the hero wed to Mira (a campaign tie, as the family section keeps one), so a kin line has a
    spouse to be asked of. What ``kin_of`` then reads, for the report."""
    from app.apps.rpg.foundation.state.kin import kin_of

    snapshot = copy.deepcopy(snapshot)
    sim = snapshot["simulation_state"]
    family = sim.setdefault("family", {})
    family.setdefault("ties", {})["kin:gate:mira"] = {"id": "kin:gate:mira", "a": "hero", "b": "npc:mira",
                                                      "kind": "partner", "state": "wed"}
    read = kin_of(sim, "hero")
    assert (read.get("npc:mira") or {}).get("close"), read
    return snapshot, read


# --- travel ---------------------------------------------------------------------------------------------------------


def _wealthy(snapshot: dict[str, Any]) -> dict[str, Any]:
    snapshot = copy.deepcopy(snapshot)
    player = snapshot["simulation_state"]["player_state"]
    player["currency"] = dict(WEALTH)
    if isinstance(player.get("inventory_state"), dict) and "currency" in player["inventory_state"]:
        player["inventory_state"]["currency"] = dict(WEALTH)
    return snapshot


def _cart_rows(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    from app.apps.rpg.rules.rides import ride_rows

    return [row for row in ride_rows(snapshot["simulation_state"]) if str(row.get("ride")) == "ox_cart"]


def _cards(body: dict[str, Any]) -> list[dict[str, Any]]:
    shown = (body.get("outcome") or {}).get("presentation") or {}
    return [*(shown.get("choices") or []), *(shown.get("suggestions") or [])]


def _card_turn(runner: Any, session_id: str, card: dict[str, Any]) -> dict[str, Any]:
    response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn",
                                  json={"command": card["command"], "card": card["action"]})
    return response.json() if response.status_code == 200 else {}


def _travel_scenes(runner: Any) -> dict[str, Any]:
    """The market with a cart bought (with the party), parked here, parked and broken, and a coach trip stopped on
    its way. What could not be reached is left out and reported."""
    session_id = runner.sessions["starter"]
    market = _wealthy(runner.snapshots[("starter", "market")])
    report: dict[str, Any] = {}
    runner.restore(session_id, market)
    # Bought by its card (no model call): the market's ox cart offer, as the scene lists it.
    from app.apps.rpg.session.turn.scene import scene_view

    offers = sorted((entity for entity in scene_view(market["simulation_state"], market.get("runtime_state") or {})
                     .entities if entity.kind == "offer" and any("ox cart" in name.casefold() for name in entity.names)),
                    key=lambda entity: not entity.here)  # a seller here first
    report["cart_offers"], rows, bought = [], [], market
    for offer in offers:
        runner.restore(session_id, market)
        response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json={
            "command": "I buy an Ox cart.", "card": {"family": "buy", "target_id": offer.entity_id}})
        bought = runner.harness.load(session_id)
        rows = _cart_rows(bought)
        report["cart_offers"].append([offer.entity_id, offer.here, response.status_code, bool(rows)])
        if rows:
            break
    report["cart"] = [(row.get("place"), row.get("place_id")) for row in rows]
    if rows and rows[0].get("place") == "with_party":
        runner.snapshots[("starter", "market_cart")] = bought
        response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json={
            "command": "I park my ox cart here.", "card": {"family": "ride", "slots": {"ride_act": "park"}}})
        parked = runner.harness.load(session_id)
        rows = _cart_rows(parked)
        report["parked"] = [(row.get("place"), row.get("place_id")) for row in rows] + [response.status_code]
        if rows and rows[0].get("place") == "parked":
            runner.snapshots[("starter", "market_parked")] = parked
            broken = copy.deepcopy(parked)
            _cart_rows(broken)[0]["broken"] = True
            runner.snapshots[("starter", "market_broken")] = broken
            report["broken"] = [row.get("broken") for row in _cart_rows(broken)]
    # A coach trip stopped on its way, as the playthrough's hold-up (test_travel_modes.py, scenario 24): a band cast
    # for the trade road, the trip's one event decided a hold-up, boarded from its card and stood aside from; the trip
    # then waits, interrupted, to be rejoined or given up.
    from app.apps.rpg.foundation.state.proposals import Proposal
    from app.apps.rpg.rules import fight_core as runtime_core
    from app.apps.rpg.session.turn.proposals import record_proposals

    runner.restore(session_id, market)
    revision = (runner.harness.load(session_id).get("runtime_state") or {}).get("state_revision")
    record_proposals(session_id, [Proposal(
        proposal_id="proposal:gate-bandits", kind="gm_wayside", source="game_master", after_revision=revision,
        reason="cast ahead for the trade road",
        payload={"region_id": "region:market-road:trade-road", "card_id": "trade-road:toll", "card": {
            "kind": "hostile", "title": "Toll on the cart track", "told": "Two riders bar the track and name a price.",
            "strangers": [{"name": "Hask Morrow", "calling": "road thief", "line": "Grins too much."},
                          {"name": "Tey Varn", "calling": "road thief", "line": "Says nothing."}]}})])
    rolled = runtime_core.deterministic_roll
    runtime_core.deterministic_roll = lambda key, low, high: (
        low if key.startswith("passage|") and key.endswith("|kind") else rolled(key, low, high))
    response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": "look around"})
    body = response.json() if response.status_code == 200 else {}
    stood: list[str] = []
    try:
        steps = _ride_to_a_stop(runner, session_id, body, stood, report)
    finally:
        runtime_core.deterministic_roll = rolled
    report["steps"] = steps
    return report


def _ride_to_a_stop(runner: Any, session_id: str, body: dict[str, Any], stood: list[str],
                    report: dict[str, Any]) -> int:
    from app.apps.rpg.rules.passage import trip_of

    for step in range(10):
        session = runner.harness.load(session_id)
        where = E.material_state(session)["location"]
        trip = trip_of(session["simulation_state"])
        stood.append(where)
        if trip.get("status") == "interrupted" and (trip.get("event") or {}).get("resolved_at"):
            runner.snapshots[("starter", "coach_stop")] = session
            report["trip"] = {"at": where, "trip": {key: trip.get(key) for key in ("line_id", "to", "status")}}
            return step
        if trip.get("status") == "interrupted":  # held up: stand aside, as the playthrough does
            card = next((c for c in _cards(body) if str(c.get("label", "")).startswith("Stand aside")), None)
            if card is None:
                report["trip"] = {"held_up_without_stand_aside": [c.get("label") for c in _cards(body)][:12]}
                return step
            body = _card_turn(runner, session_id, card)
            continue
        cards = _cards(body)
        text = str((body.get("visible_response") or {}).get("plain_text") or "")
        report.setdefault("trip_steps", []).append({"at": where, "trip": bool(trip), "said": text[:160]})
        if not trip and "leaves in 1 day" in text:  # today's coach has gone: tomorrow morning's (the playthrough's)
            response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn",
                                          json={"command": "wait until tomorrow morning"})
            body = response.json() if response.status_code == 200 else {}
            continue
        card = next((c for c in cards if (c.get("action") or {}).get("confirm_supplies")), None) \
            or (next((c for c in cards if (c.get("action") or {}).get("line_id") == "frost-haven-coach"
                      and (c.get("action") or {}).get("stop_id") == FAR_END.get(where)
                      and (c.get("action") or {}).get("trip_act") == "board"), None) if not trip else None) \
            or next((c for c in cards if (c.get("action") or {}).get("trip_act") in {"rejoin", "go_on"}), None)
        if card is None:
            report["trip"] = {"not_reached": stood, "cards": [c.get("label") for c in cards][:12]}
            return step
        body = _card_turn(runner, session_id, card)
    report["trip"] = {"not_reached": stood}
    return 10


# --- combat ---------------------------------------------------------------------------------------------------------
ARMS = (("item:gate-bow", "Hunting Bow", "weapon", "bow", 1), ("item:gate-pistol", "Flint Pistol", "weapon", "pistol", 1),
        ("item:gate-axe", "Throwing Axe", "weapon", "thrown", 3), ("item:gate-bomb", "Fire Bomb", "bomb", "bomb", 2),
        ("item:gate-potion", "Healing Potion", "potion", "potion", 1), ("item:gate-dagger", "Plain Dagger", "weapon", "knife", 1),
        ("ammo:arrow", "", "", "", 12), ("ammo:light_round", "", "", "", 12))


def _combat_scenes(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """The grove with the wolf met from afar (the bow in hand), and the same with the pistol in hand and empty."""
    from app.apps.rpg.foundation.state.reducer import reduce
    from app.apps.rpg.rules.combat import opening
    from app.apps.rpg.rules.combat.fight import Opening, open_fight
    from app.apps.rpg.rules.interactions import gear_items
    from app.apps.rpg.genesis.worlds.gear_kit import with_definitions

    snapshot = copy.deepcopy(snapshot)
    sim, rows = snapshot["simulation_state"], []
    world = sim["world_model"]
    sim["world_model"] = with_definitions({**world, "items": [*(world.get("items") or []), *(
        {"id": item_id, "name": name, "type": thing, "kind": kind, "points": 4}
        for item_id, name, thing, kind, _count in ARMS if name)]})
    for item_id, _name, _thing, _kind, count in ARMS:
        definition = gear_items.definition(sim, item_id)
        rows.append({**gear_items.instance_row(sim, definition, quantity=count), "item_id": item_id})
    scenes = {}
    for scene, hand in (("fight", "item:gate-bow"), ("fight_pistol", "item:gate-pistol")):
        there = copy.deepcopy(snapshot)
        there["simulation_state"]["player_state"]["inventory_state"].update(
            items=copy.deepcopy(rows), equipment={"main_hand": hand})
        settled, opening.not_met_here = opening.not_met_here, lambda *_args, **_more: ""  # the corpus has no scene in the wild
        try:
            met = open_fight(there["simulation_state"], Opening(foe="echo wolf", seen_first=True), turn_key="gate")
        finally:
            opening.not_met_here = settled
        assert met is not None and not met.refused, met
        there, _ = reduce(there, met.changes)
        if scene == "fight_pistol":
            there["simulation_state"]["combat_state"]["loaded"] = {hand: 0}
        scenes[scene] = there
    return scenes


# --- running and scoring ----------------------------------------------------------------------------------------


def _filled(item: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    item = dict(item)
    for key, value in names.items():
        item["input"] = item["input"].replace("{" + key + "}", value)
    return item


def _said(runner: Any, items: list[dict[str, Any]], seen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The lines played again with the model writing the answer, for reading."""
    os.environ.pop("OMNIX_RPG_NARRATIVE_WRITER_MODE", None)
    said, session_id = [], runner.sessions[WORLD_OF["aspiration"]]
    for item in items:
        runner.restore(session_id, runner.snapshots[(WORLD_OF["aspiration"], item["scene"])])
        seen.clear()
        response = runner.client.post(f"/api/rpg/sessions/{session_id}/turn", json={"command": item["input"]})
        body = response.json() if response.status_code == 200 else {}
        visible = body.get("visible_response") if isinstance(body.get("visible_response"), dict) else {}
        said.append({"id": item["id"], "input": item["input"], "topics": (seen[0]["slots"] if seen else {}).get("topics"),
                     "http": response.status_code, "said": str(visible.get("plain_text") or body.get("narration") or "")[:1200]})
    return said


def _score(item: dict[str, Any], ran: dict[str, Any], slots: dict[str, Any]) -> dict[str, Any]:
    family = E.same_family(ran.get("family"), item["family"]) or ran.get("family") in item.get("also", ())
    want, got = item.get("target", ""), str(ran.get("target_ref") or "")
    target = True if want == "*" else (got == "" if want == "" else want in got)
    def matched(wanted: dict[str, Any]) -> dict[str, bool]:
        return {name: any(value in str(slots.get(name) or "").casefold() for value in values) if name in {"by", "game", "money"}
                else slots.get(name) in values for name, values in wanted.items()}

    topics = {str(topic) for topic in slots.get("topics") or ()}
    if "topics" in item or "not_topics" in item:
        held = set(item.get("topics") or ()) <= topics and not topics & set(item.get("not_topics") or ())
        return {"family": family, "target": target, "slots": {"topics": held}, "all": family and target and held}
    wanted = item.get("slots") or {}
    # A list is alternatives ("marry me" is romance's ask or kin's wed): the first that holds, else the first's.
    tried = [matched(one) for one in (wanted if isinstance(wanted, list) else [wanted])]
    slot_ok = next((one for one in tried if all(one.values())), tried[0] if tried else {})
    return {"family": family, "target": target, "slots": slot_ok, "all": family and target and all(slot_ok.values())}


@gate_recorded
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--set", choices=(*FILES, "all"), default="all")
    parser.add_argument("--model", default="haiku")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--allow-database", default="")
    parser.add_argument("--probe", action="store_true", help="prepare the scenes with the scripted model; no calls")
    parser.add_argument("--output", type=Path)
    add_recording_options(parser)
    args = parser.parse_args(argv)
    os.environ["OMNIX_RPG_NARRATIVE_WRITER_MODE"] = "deterministic"  # the intent call is measured, not the prose
    from tests.rehearsal.rpg import worlds as harness

    database = harness.require_disposable_database(args.allow_database)
    harness.bootstrap()
    catalog = json.loads((E.CORPUS / "catalog.json").read_text(encoding="utf-8"))
    chosen = list(FILES) if args.set == "all" else [args.set]
    started = time.perf_counter()
    runner = E.Worlds(catalog, play=True, provider="scripted" if args.probe else "route", model=args.model,
                      effort=args.effort)
    seen: list[dict[str, Any]] = []
    from app.apps.rpg.session.turn import run

    planned_turn = run.run_planned_turn

    def recorded(session: Any, *, request: Any, planned: Any, reading: Any, resolution: Any, **more: Any) -> Any:
        seen.append({"mechanic": planned.mechanic, "reason": planned.reason, "family": reading.family,
                     "target_ref": reading.target_id, "slots": reading.slots.model_dump(exclude_defaults=True)})
        return planned_turn(session, request=request, planned=planned, reading=reading, resolution=resolution, **more)

    setattr(run, "run_planned_turn", recorded)
    names: dict[str, str] = {}
    prepared: dict[str, Any] = {}
    for world in sorted({WORLD_OF[name] for name in chosen}):
        runner.prepare(world)
    if "politics" in chosen:
        from app.apps.rpg.rules.politics import acts

        snapshot, names = _politics_scene(runner.snapshots[("aurelia", "village")])
        runner.snapshots[("aurelia", "village_politics")] = snapshot
        prepared["politics"] = {"names": names, "choices": acts.choices(snapshot["simulation_state"])}
    if "undertaking" in chosen:
        from app.apps.rpg.rules.undertakings.moves import choices as move_choices

        scenes, scheme_names = _undertaking_scenes(runner.snapshots[("aurelia", "village")])
        village = runner.snapshots[("aurelia", "village")]
        scenes.update(_odds_scenes(village, scheme_names))
        names.update(scheme_names)
        for scene, there in scenes.items():
            runner.snapshots[("aurelia", scene)] = there
            prepared[scene] = {"names": scheme_names, "choices": move_choices(there["simulation_state"])}
    if "aspiration" in chosen:
        snapshot, wanting, said = _aspiration_scene(runner.snapshots[("starter", "tavern")])
        names.update(wanting)
        runner.snapshots[("starter", "tavern_wish")] = snapshot
        prepared["aspiration"] = {"names": wanting, "wants": said}
        from app.apps.rpg.rules.undertakings.moves import choices as wish_choices

        scenes, wish_names = _wish_scenes(runner.snapshots[("starter", "tavern")])
        names.update(wish_names)
        for scene, there in scenes.items():
            runner.snapshots[("starter", scene)] = there
            prepared[scene] = {"names": wish_names, "choices": wish_choices(there["simulation_state"])}
    if "craft" in chosen:
        from app.apps.rpg.session.turn.scene import scene_view

        snapshot = _craft_scene(runner.snapshots[("starter", "market")])
        runner.snapshots[("starter", "market_trades")] = snapshot
        there = scene_view(snapshot["simulation_state"], snapshot.get("runtime_state") or {}, []).entities
        aimed = {item["target"] for item in _items("craft") if item.get("target") not in (None, "", "*")}
        prepared["craft"] = {"trades": [entity.names[0] for entity in there if entity.trade], "not_there": sorted(
            target for target in aimed if not any(target in entity.entity_id for entity in there))}
    if "game" in chosen:
        for scene, there in _game_scenes(runner.snapshots[("starter", "tavern")],
                                         runner.snapshots[("starter", "market")]).items():
            runner.snapshots[("starter", scene)] = there
            prepared[scene] = {"leisure": there["simulation_state"].get("leisure")}
    if "kin" in chosen:
        snapshot, read = _kin_scene(runner.snapshots[("starter", "tavern")])
        runner.snapshots[("starter", "tavern_wed")] = snapshot
        prepared["kin"] = {"kin_of_hero": read}
    if "travel" in chosen:
        prepared["travel"] = _travel_scenes(runner)
    if "combat" in chosen:
        from app.apps.rpg.rules.combat import shots

        for scene, there in _combat_scenes(runner.snapshots[("aurelia", "grove")]).items():
            runner.snapshots[("aurelia", scene)] = there
            sim = there["simulation_state"]
            prepared[scene] = {"foes": sorted(sim["combat_state"]["participants"]),
                               "in_hand": str(shots.in_hand(sim, sim["combat_state"]))}
    print(json.dumps({"prepared": prepared, "scenes": runner.scene_report}, indent=1, default=str))
    if args.probe:
        return 0
    results: dict[str, Any] = {}
    for name in chosen:
        records = []
        for raw in _items(name):
            item = _filled(raw, names)
            if (WORLD_OF[name], item["scene"]) not in runner.snapshots:
                records.append({"id": item["id"], "input": item["input"], "skipped": "scene not reached"})
                continue
            session_id = runner.sessions[WORLD_OF[name]]
            runner.restore(session_id, runner.snapshots[(WORLD_OF[name], item["scene"])])
            calls_before = len(runner.model.calls)
            seen.clear()
            status, elapsed = runner.turn(session_id, item["input"])
            ran = seen[0] if seen else {}
            records.append({"id": item["id"], "input": item["input"], "http": status, "turn_ms": round(elapsed),
                            "ran": ran, "model_calls": len(runner.model.calls) - calls_before,
                            "correct": _score(item, ran, ran.get("slots") or {}),
                            "expected": {key: item.get(key) for key in ("family", "target", "slots", "also", "topics",
                                                                                     "not_topics")}})
        scored = [record for record in records if "correct" in record]
        failed_fast = [record for record in scored if record["ran"].get("reason") == "storyteller_unavailable"]
        results[name] = {
            "items": len(records), "scored": len(scored), "storyteller_unavailable": len(failed_fast),
            "family": sum(record["correct"]["family"] for record in scored),
            "target": sum(record["correct"]["target"] for record in scored),
            "slots": sum(all(record["correct"]["slots"].values()) for record in scored if record["correct"]["slots"]),
            "with_slots": sum(1 for record in scored if record["correct"]["slots"]),
            "all": sum(record["correct"]["all"] for record in scored),
            "records": records,
        }
    if "aspiration" in chosen:
        results["aspiration"]["said"] = _said(runner, [_filled(raw, names) for raw in _items("aspiration")
                                                       if raw["id"] in READ_ALOUD], seen)
    if "craft" in chosen:
        results["craft"]["said"] = _craft_told(runner, [raw for raw in _items("craft") if raw["id"] in TOLD_OF])
    report = {"measurement": "the intent gates of politics, family, travel modes, combat, undertakings, aspirations, trades and games",
              "measured_on": time.strftime("%Y-%m-%d"), "database": database,
              "model": {"provider": "route", "model": args.model, "effort": args.effort},
              "prepared": prepared, "results": results, "elapsed_s": round(time.perf_counter() - started, 1)}
    text = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({name: {key: value for key, value in result.items() if key != "records"}
                      for name, result in results.items()}, indent=1))
    for name, result in results.items():
        for record in result["records"]:
            if not record.get("correct", {}).get("all", False):
                print(name, record["id"], record["input"], "->", json.dumps(record.get("ran")), record.get("skipped", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

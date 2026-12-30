"""An example of every change the reducer knows, built on one campaign, for the tests that go through them all
(test_mechanic_owners.py). A new change type gets its example here.
"""
from __future__ import annotations

import json

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce

from .craft_examples import craft_examples
from .find_examples import find_examples
from .leisure_examples import leisure_examples
from .intrigue_examples import intrigue_examples
from .nature_examples import nature_examples

A_POWER = {"ability_id": "a:sting", "name": "Sting", "power": "spark", "told": {"harm": "sparks"}}


def _peopled(here: str) -> c.PopulationFolded:
    """A town's made person, a trader at the hero's place, folded in (population.md)."""
    person = {"id": "pop:00000000:wren", "name": "Wren Tallow", "location_id": here, "light": True}
    return c.PopulationFolded(unit_id=here, anchor=here, places=[here], digest="d1", slice=0, slice_count=1,
                              people=[{"npc": person, "routine": {"npc_id": person["id"], "schedule": [], "goals": []},
                                       "provider": {"provider_id": person["id"], "provider_name": "Wren Tallow",
                                                    "location_id": here, "service_kinds": ["drink"]},
                                       "offers": [{"offer_id": "pop:00000000:wren:ale", "label": "Ale",
                                                   "service_kind": "drink", "price": {"copper": 3}}]}],
                              crowd={here: {"evening": 12}})


def _met(here: str) -> tuple[c.WaysideCardAdded, c.EncounterOpened]:
    """A region's wayside card, and its encounter met (encounters.md): a pedlar with a stall where the hero stands."""
    card = {"card_id": "way:r:0", "kind": "traveller", "title": "A pedlar", "told": "A pedlar rests by the road.",
            "strangers": [{"name": "Ilse Varrow", "calling": "pedlar", "line": "Tired."}]}
    person = {"id": "way:r:0:1", "name": "Ilse Varrow", "location_id": here, "stranger": "way:r:0@1"}
    opened = c.EncounterOpened(encounter={"encounter_id": "way:r:0@1", "card_id": "way:r:0", "region_id": "r",
                                          "place": here, "kind": "traveller", "shape": "traveller",
                                          "strangers": [person["id"]]},
                               people=[{"npc": person, "provider": {"provider_id": person["id"], "location_id": here,
                                                                    "service_kinds": ["shop_goods"]},
                                        "offers": [{"offer_id": "way:r:0:1:rope", "label": "Rope",
                                                    "service_kind": "shop_goods", "price": {"copper": 9}}]}])
    return c.WaysideCardAdded(region_id="r", card=card), opened


def _threaded(doc: dict, *more) -> dict:
    """A campaign with a running main story thread (main-story.md), and ``more`` changes after it."""
    started = c.ArcStarted(thread_id="main-1", source="author", thread={
        "main": True, "throughline": {"title": "The Meridian Tithe", "force": {"kind": "group", "id": "faction:x"}}})
    return reduce(doc, [started, *more])[0]


def _arc_examples(doc: dict) -> list:
    linked = c.ArcActLinked(thread_id="main-1", quest_id="gm:c:act-1", act=1, scope="personal", title="Twenty Silver")
    wanted = c.ArcJobWanted(thread_id="main-1", job="act", act=2, revision=3, minute=60)
    ended = c.ArcEnded(thread_id="main-1", outcome="resolved", ending="The gate held.")
    side = c.ArcStarted(thread_id="grown-x", source="grown", thread={"throughline": {"title": "Shards"}})
    return [
        (c.ArcStarted(thread_id="main-1", source="author", thread={"main": True}), doc),
        (c.ArcFormed(thread_id="main-1", throughline={"title": "T"}),
         reduce(doc, [c.ArcStarted(thread_id="main-1", source="premise", thread={"main": True, "status": "forming"})])[0]),
        (linked, _threaded(doc)),
        (c.ArcRevealed(thread_id="main-1", part="link", link="Someone takes the carts.", title="Twenty Silver"),
         _threaded(doc)),
        (c.ArcRetitled(thread_id="main-1", title="The Meridian Tithe"), _threaded(doc)),
        (c.ArcProgressed(thread_id="main-1", minute=90), _threaded(doc, linked)),
        (c.ArcGroundChanged(thread_id="main-1", delta=3, reason="clock", fired=[3], minute=90, clock=True), _threaded(doc)),
        (c.ArcRecorded(thread_id="main-1", entry={"kind": "act", "quest_id": "gm:c:act-1"}), _threaded(doc, linked)),
        (wanted, _threaded(doc)),
        (c.ArcJobWanted(thread_id="grown-y", job="grow", revision=3, minute=60, quest_id="gm:c:story"), _threaded(doc)),
        (c.ArcWoven(thread_id="main-1", quest_id="gm:c:story"), _threaded(doc)),
        (c.ArcCrossed(thread_ids=["main-1", "grown-x"], through="the ferryman", quest_id="gm:c:act-1",
                      changes=["arc:grown-x:ferry = sunk"]), _threaded(doc, side)),
        (c.ArcMerged(from_thread="grown-x", into="main-1", quest_id="gm:c:act-2"), _threaded(doc, side)),
        (c.ArcCandidateKept(candidate={"quest_id": "gm:c:story", "kept_at_minute": 60}), _threaded(doc)),
        (c.ArcCandidateDropped(quest_id="gm:c:story"),
         _threaded(doc, c.ArcCandidateKept(candidate={"quest_id": "gm:c:story", "kept_at_minute": 60}))),
        (c.ArcStalled(thread_id="main-1", failed_days=1, minute=60), _threaded(doc, wanted)),
        (c.ArcResumed(thread_id="main-1"), _threaded(doc, wanted, c.ArcStalled(thread_id="main-1", failed_days=1, minute=60))),
        (c.ArcDormant(thread_id="main-1", until={"reach": "location:x"}, minute=60), _threaded(doc)),
        (c.ArcWoke(thread_id="main-1"),
         _threaded(doc, c.ArcDormant(thread_id="main-1", until={"reach": "location:x"}, minute=60))),
        (c.ArcFaded(thread_id="main-1", reason="let_go"), _threaded(doc)),
        (ended, _threaded(doc)),
        (c.ArcSequelOffered(thread_id="main-1", offer="The carters still refuse.", sequel={"title": "After"}),
         _threaded(doc, ended)),
        (c.ArcSequelAnswered(thread_id="main-1", answer="decline"),
         _threaded(doc, ended, c.ArcSequelOffered(thread_id="main-1", offer="The carters still refuse.", sequel={}))),
    ]


def _word_examples(doc: dict, here: str) -> list:
    """Word's changes (news-and-reputation.md, section 13)."""
    sent = {"kind": "release", "origin": here, "day": 0, "weight": 1, "named": True, "start_band": "here",
            "teller": "world", "reach": {here: 0}, "days": {here: 0}}
    made = c.WordMade(word={"id": "w:1", "act": "told", "actor": "", "subjects": [], "day": 0, "text": "W."})
    with_word, _ = reduce(doc, [made])
    held, _ = reduce(doc, [c.WordMade(word={"id": "w:2", "act": "robbed", "actor": "hero"}, held={"act_id": "a"})])
    return [
        (made, doc),
        (c.WordTransmitted(word_id="w:1", transmission=sent), with_word),
        (c.WordHushed(word_id="w:2"), held),
        (c.WordHeard(word_id="w:1", band="here", line="W."), with_word),
        (c.LieExposed(lie_id="w:1", settlement=here, day=0), with_word),
        (c.BoastTried(word_id="w:1", settlement=here), with_word),
        (c.WordDropped(word_ids=["w:1"]), with_word),
        (c.ChallengerMet(day=3), doc),
        (c.WordCaravansRead(through=3, taken={"caravan:1": {"origin": here, "destination": here, "departed": 3,
                                                            "words": []}}), doc),
    ]


def _examples(doc: dict) -> list:
    sim = doc["simulation_state"]
    here = sim["player_state"]["location_id"]
    npc = "npc:elyra-moonroot"
    joined, _ = reduce(doc, [c.CompanionJoined(npc_id=npc, name="Elyra")])
    held = {row.get("definition_id"): row["item_id"] for row in sim["player_state"]["inventory_state"]["items"]}
    bread, compass = held["item:lantern-bread"], held["item:gateborn-compass"]  # instances' ids (gear-and-items.md)
    seasoned, _ = reduce(doc, [c.CompanionJoined(npc_id=npc, name="Elyra", level=3)])  # a path pick waits
    lent, _ = reduce(joined, [c.CompanionEquipped(npc_id=npc, item_id=compass, slot="trinket")])
    dropped, _ = reduce(doc, [c.ItemDropped(item_id=bread, location_id=here)])
    reserved, _ = reduce(doc, [c.ServiceReserved(offer_id="offer:room", service_kind="lodging", label="A room")])
    combat = {"active": True, "participants": {"player": {"actor_id": "player", "side": "party", "hp": 10, "max_hp": 10},
                                               "enemy:a": {"actor_id": "enemy:a", "side": "enemy", "hp": 5, "max_hp": 5}}}
    fighting, _ = reduce(doc, [c.CombatAdvanced(combat_state=combat)])
    economy = sim["world_economy"]  # the world's markets (world-economy.md): a stall of the hero's town, its grain
    first_day = economy["last_day"] + 1
    market = next(key for key in sorted(economy["holders"]) if key.startswith("holder:") and key.endswith(":food"))
    town, grain = market[len("holder:"):-len(":food")], "goods:food"
    on_the_road, _ = reduce(doc, [c.EconomyAdvanced(from_day=first_day, to_day=first_day, caravans={
        "caravan:x": {"cash": 0, "owner": market, "state": "travelling", "loss_day": first_day + 1}})])
    return [
        (c.PurseChanged(delta_copper=5), doc), (c.ItemAdded(item_id="item:x", name="X"), doc),
        (c.PurseChanged(delta_copper=-1, counterparty="stall:location:aurelia:starfall-village"), doc),
        (c.MarketGoodsMoved(moves=[{"holder": market, "market": town, "definition": grain, "delta": -1}],
                            transfers=[{"from": "mint:stall_guarantee", "to": market, "amount": 1}]), doc),
        (c.EconomyAdvanced(from_day=first_day, to_day=first_day), doc),
        (c.EconomyAdvanced(from_day=first_day, to_day=first_day, events={}), doc),
        (c.EconomicEventStarted(event_id="event:fire:x", event={"kind": "fire", "scope": "settlement",
                                                                "place": town, "start": first_day}), doc),
        (c.LoanChanged(loan_id="loan:x", record={"lender": market, "borrower": "hero", "owed": 5, "state": "open"}),
         doc),
        (c.HoldingChanged(holding_id="holding:room:x", record={"kind": "room", "state": "held"}), doc),
        (c.LawRecorded(scope="faction:x", record={"offences": 1}), doc),
        (c.HolderOpened(holder_id="pop:12345678:ana-abcdef", holder={"profile": {"kind": "seller"}}), doc),
        (c.TreasuryRequested(polity_id="faction:x", funded_by="mint:world_start", amount=5), doc),  # politics.md, 13
        (c.DuesOpened(settlement_id=town, payee=f"treasury:{town}"), doc),
        (c.DuesClosed(settlement_id=town, payee=f"treasury:{town}"),
         reduce(doc, [c.DuesOpened(settlement_id=town, payee=f"treasury:{town}")])[0]),
        (c.PolityFounded(polity_id="polity:founded:x:1", polity={"origin": {"kind": "runtime"}}), doc),
        (c.PolityDissolved(polity_id="polity:founded:x:1"),
         reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={"origin": {"kind": "runtime"}})])[0]),
        *((change, reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={"origin": {"kind": "runtime"}})])[0])
          for change in (
              c.LegitimacyMoved(polity_id="polity:founded:x:1", legitimacy=55, causes={"day": 3}),
              c.SittingAnnounced(polity_id="polity:founded:x:1", matter={"issue": "scarcity", "sitting": 6}),
              c.PolicyDecided(polity_id="polity:founded:x:1", day=6, decision={"outcome": "passed"},
                              policies={"settlement:x": {"tax": "light"}}, legitimacy=58, next_sitting=13),
              c.PolicyVetoed(polity_id="polity:founded:x:1", day=6, proposal="relief", next_sitting=13),
              c.PoliticalActDone(polity_id="polity:founded:x:1", act="back", subject="office:ruler", value="npc:x",
                                 day=6),
              c.OthersPetitioned(polity_id="polity:founded:x:1", issue="scarcity", who=["npc:a", "npc:b", "npc:c"],
                                 day=6),
              c.DiplomacyMoved(polity_id="polity:founded:x:1", day=6, relations={"a|b": {"state": "rival"}}),
              c.WarMoved(polity_id="polity:founded:x:1", day=6, forces={"force:x": {
                  "polity": "polity:founded:x:1", "strength": 2}}),
              c.HeroPoliticsMoved(hero={"holding": {"place": "settlement:x", "since": 6}}))),
        (c.RelationCaused(key="polity:founded:x:1|polity:founded:y:1", cause_id="kin:match:x", cause={
            "state": "ally", "kind": "marriage", "since": 6}),
         reduce(doc, [c.PolityFounded(polity_id=pid, polity={"origin": {"kind": "runtime"}})
                      for pid in ("polity:founded:x:1", "polity:founded:y:1")])[0]),  # family.md, 6 (Q-431)
        (c.BoardMoved(polity_id="polity:founded:x:1", shares={"hero": 60, "npc:x": 40}, controller="hero"),
         reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={
             "origin": {"kind": "runtime"}, "kit": "corporate", "shares": {"npc:y": 60, "npc:x": 40}})])[0]),
        *((change, reduce(doc, [c.PolityFounded(polity_id="polity:founded:x:1", polity={
            "origin": {"kind": "runtime"}, "offices": {"office:ruler": {"kind": "ruler", "holder": "npc:x"}}})])[0])
          for change in (
              c.OfficeFilled(polity_id="polity:founded:x:1", office_id="office:ruler", holder="", how="regency", day=6),
              c.ChallengeResolved(polity_id="polity:founded:x:1", challenge="coup", success=True, day=6,
                                  installed={"office:ruler": "npc:y"}, legitimacy=30))),
        (c.AllegianceMoved(settlement_id=town, value=45), doc),
        (c.AuthorityChanged(scope=town, authority={"sovereign": "polity:founded:x:1"}), doc),
        (c.CaravanSpared(caravan_id="caravan:x"), on_the_road),
        (c.CaravanRobbed(caravan_id="caravan:x", to=market, day=first_day), on_the_road),
        (c.LicenceBought(settlement_id=town), doc),
        (c.WorkDone(employer_id=market, hours=2, day=first_day), doc),
        (c.ContractTaken(contract_id="contract:x", record={"owner": market}), doc),
        (c.ContractSettled(contract_id="contract:x", outcome="delivered"),
         reduce(doc, [c.ContractTaken(contract_id="contract:x", record={"owner": market})])[0]),
        (c.ItemRemoved(item_id=bread), doc), (c.ItemDropped(item_id=bread, location_id=here), doc),
        (c.ItemPickedUp(item_id=bread, location_id=here), dropped),
        (c.ItemEquipped(slot="tool", item_id=compass), doc), (c.ItemUnequipped(slot="tool"),
         reduce(doc, [c.ItemEquipped(slot="tool", item_id=compass)])[0]),
        (c.HpChanged(delta=-1), doc), (c.ExperienceGained(amount=5), doc),
        (c.SkillProgressed(skill_id="swordsmanship", level=1, xp=5, xp_to_next=100), doc),
        (c.LocationChanged(location_id="location:aurelia:starfall-village", location_name="Starfall Village"), doc),
        (c.PresenceChanged(location_id=here, present_npc_ids=(npc,)), doc), (c.TimeAdvanced(ticks=1, minutes=10), doc),
        (c.TurnCounted(turn_count=9), doc), (c.TurnPlayed(played_turns=9), doc), (c.DayBegan(day=doc["runtime_state"]["day_turned"] + 1), doc), (c.NeedsChanged(hunger=1), doc),
        (c.NeedsSet(hunger_at_most=0), doc), (c.BodyClocked(awake_minutes=60), doc),
        (c.AttributesWorn(worn={"hunger": {"strength": 1}}), doc), (c.EffectGained(kind="well_fed", expires_at=9), doc),
        (c.EffectEnded(kind="well_fed"), reduce(doc, [c.EffectGained(kind="well_fed", expires_at=9)])[0]),
        (c.Foraged(location_id=here, day=1, kind="water"), doc), (c.WaterskinChanged(draughts=2), doc),
        (c.SuppliesNoted(need="thirst", level="low"), doc),
        (c.MealsEaten(day=1, copper=9, dishes=("Venison pie",)), doc),
        (c.MealsNoted(what="none"), doc),
        (c.MaximumsChanged(hp=95), doc),
        (c.QuestStatusChanged(quest_id="quest:voices-in-the-phone", status="active"), doc),
        (c.QuestPlaceReached(quest_id="quest:first-night-in-aurelia", location_id="location:aurelia:starfall-village"), doc),
        (c.CompanionJoined(npc_id=npc, name="Elyra"), doc), (c.CompanionLeft(npc_id=npc), joined),
        (c.CompanionDied(npc_id=npc, name="Elyra"), joined),
        (c.CompanionPaid(npc_id=npc, copper=6, day=2), joined), (c.CompanionWageMissed(npc_id=npc, day=2), joined),
        (c.CompanionFlagged(npc_id=npc, warned_at=3, offer_made=True), joined),
        (c.CompanionKindChanged(npc_id=npc), joined),
        (c.PartyReacted(npc_id=npc, deed="toll", approves=True), joined),
        (c.PairRegardChanged(first="npc:a", second=npc, regard=-12, delta=-2, deed="toll"), joined),
        (c.UltimatumOpened(npc_id=npc, rival_id="npc:a", deed="toll", opened_at=3), joined),
        (c.UltimatumAnswered(kept=npc, leaving="npc:a"),
         reduce(joined, [c.UltimatumOpened(npc_id=npc, rival_id="npc:a", deed="toll", opened_at=3)])[0]),
        (c.QuestionAsked(question="Which way?", line="go on", place_id=here, turn=4, reason="unclear:where", choices=[
            {"label": "Go to the mill", "action": {"family": "move", "target_id": "location:mill"}}]), doc),
        (c.DayPassed(day=4, whole=True), doc),
        (c.DaysStopped(stops=[{"kind": "rent", "id": "holding:1", "gravity": 1}]), doc),
        (c.QuestionClosed(why="answered"), reduce(doc, [c.QuestionAsked(question="Which way?", turn=4)])[0]),
        (c.ActsLeft(acts=[{"said": "wait an hour", "turn": 4, "action": {"family": "wait"}}], offered=4), doc),
        (c.ActsDropped(why="done"),
         reduce(doc, [c.ActsLeft(acts=[{"said": "wait an hour", "turn": 4}], offered=4)])[0]),
        (c.ConductMoved(day=3, deeds=[c.ConductDeed(kind="attacked", target=npc)], attacked=[npc]), doc),
        (c.CharacterChanged(npc_id=npc, trait="warmth", was=3, now=2, because={"event": "robbed"}, day=3,
                            settlement=here, year=1, quarter=0, swayed=True), doc),
        (c.CharacterNoted(day=3, noticed=[npc], events=[{"id": f"robbed:a:{npc}", "person": npc, "event": "robbed"}],
                          thefts=[c.CharacterTheft(npc_id=npc, act_id="a", day=3)]), doc),
        (c.CompanionSaw(tallies=[c.CompanionTally(npc_id=npc, scale="mercy", good=1)]), joined),
        (c.PersonFinished(npc_id=npc, name="Elyra"), doc), (c.YieldedSettled(npc_id=npc, finished=True), doc),
        (c.MemberNeedsChanged(npc_id=npc, hunger=5, fatigue=-3), joined),
        (c.EncounterSpotted(place="loc:road", foe="creature:wolf", what="Grey Wolf", minutes=60, at=600), doc),
        (c.CompanionLevelled(npc_id=npc, level=2, max_hp=24), joined),
        (c.CompanionPicked(npc_id=npc, level=3, pick="hit"), seasoned),
        (c.CompanionPicked(npc_id=npc, level=3, pick="power:a:sting", power=A_POWER), seasoned),
        (c.MemberPowerUsed(npc_id=npc, ability_id="a:sting", back_at=99_999),
         reduce(seasoned, [c.CompanionPicked(npc_id=npc, level=3, pick="power:a:sting", power=A_POWER)])[0]),
        (c.DeviceUsed(item_id="item:deck", name="Deck", gone=1, back_at=99_999),
         reduce(doc, [c.ItemAdded(item_id="item:deck", name="Deck", fields={"device_uses": 2})])[0]),
        (c.PowerFound(ability_id="quell", at=600), doc),
        (c.TrailChanged(user_id="player", owner_id="npc:Aldric", entries=[{"at": 600, "place": "loc_square", "power": "Quell"}]), doc),
        (c.PowerLawTold(place_id="loc_square", source="magic", at=600), doc),
        (c.WardOpened(ward_id="ward:gate", place_id="loc_square", until=1200), doc),
        (c.WorkingDone(ability_id="a:circle", working="ward", band="success", place_id="loc_square", at=600, camp_until=1700,
                       ward_told="ward:eye"), doc),
        (c.CompanionEquipped(npc_id=npc, item_id=compass, slot="trinket"), joined),
        (c.CompanionGearReturned(npc_id=npc, slot="trinket"), lent),
        (c.CompanionReturned(npc_id=npc, limit=3),
         reduce(joined, [c.CompanionOrdered(npc_id=npc, order="wait here", stance="stay", waiting_at=here)])[0]),
        (c.CombatStarted(combat_id="c:1", participants={"player": 10, "enemy:a": 5}), doc), (c.CombatantHpChanged(actor_id="enemy:a", delta=-1), fighting),
        (c.CombatEnded(), fighting), (c.WorldTicked(simulation={"environment": {"absolute_minutes": 600}}), doc),
        (c.JournalWritten(calendar={"day": 1}, journal={"entries": []}), doc), (c.ServiceReserved(offer_id="offer:room", service_kind="lodging"), doc),
        (c.StockTaken(offer_id="offer:bread", remaining=1), doc), (c.TradeRemembered(provider_id=npc, deal="bought"), doc),
        (c.MemoryNoted(npc_id=npc, memory_id="memory:1:x:said0", kind="confided", subject="hero",
                       text="The hero said their sister was taken."), doc),
        (c.ConditionsChanged(actor_id="player"), doc), (c.RestTaken(location_id=here), doc),
        (c.ServiceUsed(offer_id="offer:room"), reserved), (c.CompanionOrdered(npc_id=npc, order="keep watch"), joined),
        (c.DialogueExchanged(npc_id=npc), doc), (c.KnowledgeShared(npc_id=npc, fact_id="fact:x"), doc),
        (c.HeroNameHeard(npc_ids=(npc,)), doc),
        (c.QuestOffered(quest_id="quest:voices-in-the-phone", npc_id=npc), doc), (c.CombatAdvanced(combat_state=combat), doc),
        (c.CompanionHpChanged(npc_id=npc, hp=3), joined), (c.LevelReached(level=2, xp=0, xp_to_next=200), doc),
        (c.DefeatRecorded(defeats=1), doc), (c.CampaignEnded(reason="hardcore"), doc),
        (c.WhereaboutsChanged(people=(c.PersonWhereabouts(npc_id=npc, location_id=here),)), doc),
        (c.RegardChanged(npc_id=npc, delta=-5), doc), (c.ResourcesChanged(stamina=-1), doc),
        (c.AffectionChanged(npc_id=npc, delta=3, reason="flirt", day=1), doc),
        (c.RomanceStageChanged(npc_id=npc, stage="interested", day=1), doc),
        (c.RomanceEnded(npc_id=npc, by="them", reason="affection", day=1, until=31), doc),
        (c.RomanceScene(npc_id=npc, stage="courting", day=1), doc),
        (c.AbilityUsed(ability_id="a:x", ready_at_turn=3), doc),
        (c.AbilityHeld(ability_id="a:x", on="sneak", helps={"sneak": 3}, started_at=0, ends_at=60), doc),
        (c.AbilityEnded(ability_id="a:y", cause="ran_out"), {**doc, "simulation_state": {**doc["simulation_state"], "player_state": {
            **doc["simulation_state"]["player_state"], "held_abilities": {"sustained": {"ability_id": "a:y", "cooldown": 2}}}}}), (c.HotbarChanged(slot="2", ability_id="a:x"), doc),
        (c.InteractionRecorded(event={"interaction_id": "interaction:900", "sequence": 900, "state_revision": 900}), doc),
        (c.LifecycleRecorded(interaction_id="interaction:900", turn_id="turn:900", lifecycle={"status": "runtime_resolved"}),
         doc),
        (c.InteractionPresented(fields={"narration": "Rain."}), doc),
        (c.InteractionsReplayed(events=[{"interaction_id": "interaction:901", "sequence": 901}]), doc),
        (c.MapStateProjected(map_state={"schema_version": 1, "current_map_id": "map:x"}, location_id=here), doc),
        (c.CheckResolved(kind="persuade", target_id=npc, natural=12, band="success"), doc),
        (c.RevisionRestored(source_revision=0, document=json.loads(json.dumps(doc))), joined),
        (c.QuestStepCompleted(quest_id="quest:voices-in-the-phone", stage=1, next_objective="Go on"), doc),
        (c.QuestProgressed(quest_id="quest:voices-in-the-phone", counts={"creature:echo-wolf": 1}), doc),
        (c.QuestTimeHeld(quest_id="quest:voices-in-the-phone", minutes=90, chapter_minutes=60), doc),
        (c.QuestOffered(quest_id="quest:pressure:roads:1", npc_id=npc, quest={"title": "Roads", "status": "available"}),
         doc),
        (c.PressuresMoved(moves=[], runtime={"pressure_plan": {}}), doc),
        (c.LocalMapEntered(map_instance_id="campaign:map:starfall-village:1"), doc),
        (c.EntryMet(entry_id="npc:elyra-moonroot", kind="heard_of"), doc),
        (c.FactSet(fact_id="fact:engine_fate", value="council", source="quest"), doc),
        (c.FactLearned(fact_id="fact:engine_fate"), reduce(doc, [c.FactSet(fact_id="fact:engine_fate", value="council",
                                                                          known=False)])[0]),
        (c.FactClaimed(fact_id="fact:engine_fate", value="council", source="quest"),
         reduce(doc, [c.FactSet(fact_id="fact:engine_fate", value="council")])[0]),
        (later := c.LaterFactSet(row_id="quest:q#guild", source="quest:q", fact_id="fact:guild", value=True, due=5,
                                 told="The guild came.", told_at="hero"), doc),
        (c.LaterFactSettled(row_id="quest:q#guild", outcome="landed", day=5), reduce(doc, [later])[0]),
        (c.DeedCounted(source="deed:harn_let_go", deed="spared", npc_id="npc:harn"), doc),
        (c.StandingChanged(group_id="faction:glass-synod", delta=-10), doc),
        (c.PhaseEntered(actor_id="enemy:a", phase=1, told="It splits."), fighting),
        (c.DirectionTracked(last_event_turn=4, day=1, complication_scene="loc:x", scene_left=True, idle_run=2, last_peak_turn=4,
                            last_peak_kind="fight"), doc),
        (c.PreferenceNoted(kind="danger", value="more"), doc),
        (c.DirectionGiven(direction_id="direction:5", text="A chase.", turn=5), doc),
        (c.DirectionWithdrawn(direction_id="direction:5"),
         reduce(doc, [c.DirectionGiven(direction_id="direction:5", text="A chase.", turn=5)])[0]),
        (c.DirectionAnswered(direction_id="direction:5", status="done", turn=6),
         reduce(doc, [c.DirectionGiven(direction_id="direction:5", text="A chase.", turn=5)])[0]),
        (c.SettingsChanged(settings={"thirst": "slow", "time_pace": "fast"}), doc),
        (c.GuardSet(guard_id="player", guarded_id="enemy:a"), fighting),
        (c.BeatAdvanced(person_id=npc, goal_id="goal:x", beat="b1", location_id=here), doc),
        (c.RumourSpread(rumour_id="r:1@x", place_id=here, text="Word goes about."), doc),
        (c.RumourHeard(rumour_id="r:1@x"), reduce(doc, [c.RumourSpread(rumour_id="r:1@x", place_id=here, text="W.")])[0]),
        *_word_examples(doc, here),
        (c.InventionAdded(entry_id="gm:c:blade", family="item", name="Blade", row={"id": "gm:c:blade", "name": "Blade"},
                          play={"location_id": here}), doc),
        (c.PlaceRead(place_id=here, day=1, hidden=True), doc),
        (c.PersonRead(npc_id=npc, place_id=here, day=1), doc),
        (c.AreaDetailed(area_id="region:x", entry_id="lore:region:x:1", kind="lore", told="Old roads."), doc),
        (c.InventionAdded(entry_id="gm:c:hollow", family="place", name="Hollow", row={"name": "Hollow"},
                          play={"roads": [{"to": here}], "site": {"rooms": [{"id": "gm:c:hollow:room-1", "name": "Pit",
                                                                              "loot_item_id": "item:lantern-bread"}]}}),
         doc),
        (c.SiteFound(location_id="gm:c:cave"), reduce(doc, [c.InventionAdded(
            entry_id="gm:c:cave", family="place", name="Cave", row={"name": "Cave", "hidden": True},
            play={"roads": [{"to": here}]})])[0]),
        (c.RoomCleared(site_id="gm:c:cave", room_id="gm:c:cave:room-1"), doc),
        (c.ItemImproved(item_id="item:blade", tier=1, new_item_id="item:blade@1~b", gear={"kind": "blade", "tiers": 1,
                                                                                         "fingerprint": "b"}),
         reduce(doc, [c.ItemAdded(item_id="item:blade", name="Blade", gear={"kind": "blade", "fingerprint": "a"})])[0]),
        (c.QuestArchived(quest_id="quest:voices-in-the-phone"), doc),
        (c.LeadNoted(lead_id="lead:1:x", npc_id=npc, topic="goal:x", minute=600), doc),
        (c.LeadUsed(lead_id="lead:1:x", outcome="story", quest_id="gm:c:story", day=0),
         reduce(doc, [c.LeadNoted(lead_id="lead:1:x", npc_id=npc, topic="goal:x", minute=600)])[0]),
        (c.QuestAdded(quest_id="gm:c:story", quest={"title": "A Story", "story": True}), doc),
        (c.QuestChapterAdded(quest_id="gm:c:story", chapter=2, steps=[{"id": "c2s1", "summary": "Go on"}]),
         reduce(doc, [c.QuestAdded(quest_id="gm:c:story", quest={"title": "A Story", "story": True}),
                      c.QuestStatusChanged(quest_id="gm:c:story", status="awaiting_chapter")])[0]),
        (c.SecretAdded(npc_id=npc, secret="The ledger was forged.", quest_id="gm:c:story"), doc),
        (c.SecretRevealed(npc_id=npc, secret="The ledger was forged.", quest_id="gm:c:story", fact_id="story:x:truth"),
         reduce(doc, [c.SecretAdded(npc_id=npc, secret="The ledger was forged.")])[0]),
        (c.GoalAdded(npc_id=npc, goal={"goal_id": "story-x-1", "summary": "Hide it", "beats": [], "hidden": True}), doc),
        (c.KnowledgeAdded(npc_id=npc, facts=[{"fact_id": "story:x:1", "text": "A clerk saw it.", "shares": "freely"}]),
         doc),
        (c.FactEffectsAdded(quest_id="gm:c:story", effects=[{"when": {"quest:gm:c:story:ending": "e1"}}]), doc),
        (_peopled(here), doc),
        (c.PersonDeepened(npc_id="pop:00000000:wren"), reduce(doc, [_peopled(here)])[0]),
        (c.PerkUsed(day=3), doc),
        (c.PointsSpent(kind="attribute", points=1, attribute="strength", value=12),
         reduce(doc, [c.LevelReached(level=2, xp=0, xp_to_next=200, unspent_points=2, points_gained=2)])[0]),
        (c.PointsRefunded(points=1, attributes={"strength": 11}), doc),
        (c.AugmentInstalled(augment_id="smartlink"), doc), (c.AugmentRemoved(augment_id="smartlink"), doc),
        (_met(here)[0], doc),
        (_met(here)[1], reduce(doc, [_met(here)[0]])[0]),
        (c.EncounterAdvanced(encounter={"encounter_id": "way:r:0@1", "traded": ["way:r:0:1"]}),
         reduce(doc, list(_met(here)))[0]),
        (c.EncounterEnded(encounter_id="way:r:0@1", outcome="passed_on", gone=["way:r:0:1"]),
         reduce(doc, [*_met(here), c.RegardChanged(npc_id="way:r:0:1", name="Ilse Varrow", delta=5)])[0]),
        (c.EcologyAdvanced(last_champion={"definition_id": "creature:x", "name": "Greyfang", "encounter_id": "enc:x:1"},
                           definition_id="creature:x", name_used="Greyfang"), doc),  # enemies.md, 8
        *_arc_examples(doc),
        *_people_examples(doc, npc),
        *_law_examples(doc, npc, bread, market),
        *_travel_examples(doc),
        *_talk_examples(doc),
        *_health_examples(doc, npc),
        *_places_examples(doc, here),
        *_belief_examples(doc, npc),
        *_broker_examples(doc, npc),
        *_family_examples(doc, npc),
        # a change of someone's work (undertakings.md, section 3): their row of jobs, and its end
        (c.WorkChanged(npc_id=npc, row={"what": "stall", "where": here, "hours": [8, 18], "since": 3}), doc),
        (c.WorkChanged(npc_id=npc, row=None), reduce(doc, [c.WorkChanged(
            npc_id=npc, row={"what": "stall", "where": here, "hours": [8, 18], "since": 3})])[0]),
        *_undertakings_examples(doc, "npc:liora-fen"),  # one who sells nothing yet
        *craft_examples(doc, here, npc),
        *find_examples(doc, here, npc),
        *leisure_examples(doc, here, npc),
        *intrigue_examples(doc, npc),
        *nature_examples(doc),
        *_deep_quest_examples(),
    ]


def _deep_quest_examples() -> list:
    """A quest's questions (deep-quests.md, section 8): from its first one opened to its bottom."""
    from tests.unit.rpg import deep_quest_world as deep

    row = {"quest_id": deep.QUEST, "layer_id": "who"}
    untaken, _ = reduce(deep.world(taken=False), [c.QuestStatusChanged(quest_id=deep.QUEST, status="active")])
    opened = deep.world()
    note = next(clue["gives"] for clue in deep.layer(opened, "who")["clues"] if clue["id"] == "note")
    found, _ = reduce(opened, [c.ClueFound(**row, clue_id="note", gives=note, at=deep.HERE)])
    answered = deep.find(opened, "who", "seen", "note")
    lost, _ = reduce(opened, [c.QuestionLost(**row)])
    taken, _ = reduce(answered, [c.LooseEndTaken(**row)])
    last = deep.layered_quest()
    last["layers"] = last["layers"][:1]
    alone, _ = reduce(deep.find(deep.world(last), "who", "seen", "note"), [c.LooseEndTaken(**row)])
    picked, _ = reduce(found, [c.ItemPickedUp(item_id=note["item_id"], location_id=deep.HERE)])
    asked, _ = reduce(deep.world(deep.minded()), [c.QuestionHeard(**row, npc_ids=[deep.CULPRIT]),
                                                  c.ClueFound(**row, clue_id="note", gives=note, at=deep.HERE)])
    move = {**row, "npc_id": deep.CULPRIT, "move_id": "coin", "act": "offer"}
    offered, _ = reduce(asked, [c.PushedBack(**move)])
    return [
        (c.QuestionHeard(**row, npc_ids=[deep.CULPRIT]), opened), (c.PushedBack(**move), asked),
        (c.PushedBack(**{**move, "move_id": "clear", "act": "destroy", "takes": deep.SHED}), offered),
        (c.MarkSeen(**row, move_id="coin", line="She holds out a purse."), offered), (c.OfferMoved(**row, move_id="coin"), offered),
        (c.QuestionOpened(**row), untaken), (c.ClueFound(**row, clue_id="seen", said_by=deep.WITNESS), opened),
        (c.ClueFound(**row, clue_id="note", gives=note, at=deep.HERE), opened),
        (c.ClueFound(**row, clue_id="note", gives=note), opened),
        (c.ClueLost(**row, source_id=deep.WITNESS, act="killed", by_hero=True), opened),
        (c.QuestionAnswered(**row), opened), (c.QuestionLost(**row), opened), (c.QuestionLetLie(**row), lost),
        (c.LooseEndTaken(**row), answered), (c.LooseEndCold(**row), taken),
        (c.LayerAdded(quest_id=deep.QUEST, layer={"id": "next", "question": "And then?"}), alone),
        (c.LayerWriting(quest_id=deep.QUEST, under="who", state="drafted", draft={"question": "And then?"}), alone),
        (c.SpotAdded(location_id=deep.HERE, spot={"id": "spot:new:bin", "name": "the ash bin"}), opened),
        (c.LayerSettled(**row, ending_id="tell"), answered), (c.EndingShut(**row, ending_id="press"), answered),
        (c.QuestBottomReached(quest_id=deep.QUEST, reason="last"), answered),
        (c.QuestPaid(quest_id=deep.QUEST, profile="full"), answered),
        (c.SpotSearched(location_id=deep.HERE, spot_id=deep.SHED), opened),
        (c.SightSeen(item_id=note["item_id"]), found), (c.SightSeen(item_id=note["item_id"]), picked),
        (c.ItemRemoved(item_id=note["item_id"], act="destroyed"), picked),
        (c.KnowledgeForgotten(npc_id=deep.WITNESS, fact_ids=["x"]), reduce(opened, [c.KnowledgeAdded(
            npc_id=deep.WITNESS, facts=[{"fact_id": "x", "text": "The door was open."}])])[0]),
    ]


def _undertakings_examples(doc: dict, npc: str) -> list:
    """What the world's people are up to (undertakings.md, section 14): a trouble, a venture through its steps, its
    stall opened and closed, a settlement woken and a character kept."""
    from app.apps.rpg.foundation.state import coin_book as book

    market = next(iter(doc["simulation_state"]["world_economy"]["households"])).removeprefix(book.HOUSEHOLDS_PREFIX)
    trouble = {"id": "trouble:3:x:0", "who": npc, "kind": "short", "sum": 40, "cause": {"from": "ordinary"},
               "since": 3}
    troubled, _ = reduce(doc, [c.TroubleBegan(trouble=trouble)])
    roadless, _ = reduce(doc, [c.TroubleBegan(trouble={**trouble, "id": "trouble:3:x:road",
                                                       "cause": {"from": "road", "place": market}})])
    step = {"step": "s1", "does": "find_place", "who": npc, "at": market, "from": 5000, "to": 5060}
    raising = {"step": "s2", "does": "raise_sum", "who": npc, "from": 4320, "to": 30000, "state": "under_way"}
    undertaking = {"id": "undertaking:3:0", "kind": "venture", "settlement": market, "since": 3,
                   "members": [{"npc_id": npc, "role": "leader"}], "why": {"trouble": trouble["id"]},
                   "aim": {"trade": "food", "market": market, "sum": 40}, "steps": [step, raising],
                   "pot": "pot:undertaking:3:0"}
    begun, _ = reduce(troubled, [c.UndertakingBegan(undertaking=undertaking)])
    raised, _ = reduce(begun, [c.StepTaken(undertaking_id="undertaking:3:0", step_id="s2", state="under_way",
                                           minute=4320, coins=5, from_account=book.households_of(market))])
    settled, _ = reduce(begun, [c.UndertakingSettled(undertaking_id="undertaking:3:0", result="failed",
                                                     cause={"step": "s1"}, day=4)])
    profile = {"kind": "retail", "settlement": market, "owner": book.households_of(market), "deals": [],
               "share": {}, "margin_k": 140, "working": 5, "venture": "undertaking:3:0", "keeper": npc}
    provider = {"provider_id": npc, "provider_name": "Liora's stall", "location_id": market,
                "service_kinds": ["market_goods"]}
    opened, _ = reduce(raised, [c.VentureOpened(undertaking_id="undertaking:3:0", holder_id=npc, profile=profile,
                                                provider=provider, amount=5)])
    closing, _ = reduce(opened, [c.VentureClosed(holder_id=npc, profile={**profile, "closed": True})])
    return [
        (c.TroubleBegan(trouble=trouble), doc),
        (c.TroubleSettled(trouble_id=trouble["id"], how="lapsed", day=63), troubled),
        (c.TroubleEased(trouble_id=trouble["id"], coins=9, by="hero", cause={"kind": "gift", "id": "g"}, day=4), troubled),
        (c.RoadWatched(trouble_id="trouble:3:x:road", day=5), roadless),
        (c.UndertakingBegan(undertaking=undertaking), troubled),
        (c.StepPlanned(undertaking_id="undertaking:3:0", step={**step, "from": 6440, "to": 6500, "tries": 2}), begun),
        (c.StepTaken(undertaking_id="undertaking:3:0", step_id="s1", state="done", minute=5059,
                     gave={"finding": "pitch", "id": market}), begun),
        (c.StepTaken(undertaking_id="undertaking:3:0", step_id="s2", state="under_way", minute=4320,
                                coins=5, from_account=book.households_of(market)), begun),
        (c.UndertakingSettled(undertaking_id="undertaking:3:0", result="failed", cause={"step": "s1"}, day=4), begun),
        (c.UndertakingEnded(undertaking_id="undertaking:3:0", day=4), settled),
        (c.SettlementWoke(settlement=market, day=0), doc),
        (c.CharacterKept(npc_ids=(npc,)), doc),
        (c.VentureOpened(undertaking_id="undertaking:3:0", holder_id=npc, profile=profile, provider=provider,
                         amount=5), raised),
        (c.VentureClosed(holder_id=npc, profile={**profile, "closed": True}), opened),
        (c.VentureClosed(holder_id=npc, final=True), closing),
        *_burgle_examples(troubled, npc, market, trouble["id"]),
    ]


def _burgle_examples(troubled: dict, npc: str, market: str, trouble: str) -> list:
    """Other people's crimes (undertakings.md, sections 7 and 14): a burglary's plan and member, its act, its case and
    a doer of it."""
    window = {"at": market, "from": 6000, "to": 6120, "ways": {}}
    undertaking = {"id": "undertaking:3:1", "kind": "burgle", "settlement": market, "since": 3,
                   "members": [{"npc_id": npc, "role": "leader"}], "why": {"trouble": trouble},
                   "aim": {"place": market}, "steps": [], "window": window, "pot": "pot:undertaking:3:1"}
    begun, _ = reduce(troubled, [c.UndertakingBegan(undertaking=undertaking)])
    act = {"id": "act:undertaking:3:1", "kind": "theft", "law_id": "", "place_id": market, "coins": 0, "minute": 6000,
           "day": 4, "undertaking": "undertaking:3:1", "doers": [npc], "seen": [], "state": "unknown"}
    acted, _ = reduce(begun, [c.OtherActCommitted(act=act)])
    doubted, _ = reduce(begun, [c.DoubtRaised(undertaking_id="undertaking:3:1", npc_id=npc, what="listened",
                                              event="listen:turn:4", weight=1, day=4)])
    return [
        (c.PlanChanged(undertaking_id="undertaking:3:1", window={**window, "from": 8880, "to": 9000, "put_off": 1}),
         begun),
        (c.MemberChanged(undertaking_id="undertaking:3:1", npc_id="npc:orik-stonewake", day=4), begun),
        (c.OtherActCommitted(act=act), begun),
        (c.OtherActMoved(act_id=act["id"], state="reported", day=4), acted),
        (c.OtherDoerMoved(act_id=act["id"], npc_id=npc, state="held", place_id=market, until=11, day=4), acted),
        (c.UndertakingLearned(undertaking_id="undertaking:3:1", fact="when", value="6000", how="overheard", source=npc,
                              day=4), begun),
        (c.HeroPartChanged(undertaking_id="undertaking:3:1", part="taking_part", by=npc, did={"move": "ask_in"},
                           day=4), begun),
        (c.DoubtRaised(undertaking_id="undertaking:3:1", npc_id=npc, what="listened", event="listen:turn:4", weight=1,
                       day=4), begun),
        (c.DoubtAnswered(undertaking_id="undertaking:3:1", npc_id=npc, event="listen:turn:4", how="account", day=5),
         doubted),
        (c.DoubtActed(undertaking_id="undertaking:3:1", npc_id=npc, level=1, act="asked", day=5), doubted),
        (c.WindowOpened(undertaking_id="undertaking:3:1", how="part", minute=6000), begun),
        (c.TieMoved(npc_id=npc, other_id=next(other for other in begun["simulation_state"]["world_model"]["npcs"]
                                              if other != npc), warmth=2, why="got_on", day=4), begun),
        (c.PeaceMoved(npc_id=npc, other_id=next(other for other in begun["simulation_state"]["world_model"]["npcs"]
                                                if other != npc), turn="refused", row={"again": 34}, day=4), begun),
        (c.MeetingsPlanned(day=4, meetings=[{"id": "meet:4:x:0", "reason": "drink", "who": sorted(
            [npc, next(other for other in begun["simulation_state"]["world_model"]["npcs"] if other != npc)]),
            "at": market, "from": 4 * 1440 + 1140, "to": 4 * 1440 + 1230, "seen": "having a drink"}]), begun),
        (c.PrivateHeard(npc_id=npc, heard={"id": "heard:trouble:3:x:0:short", "about": "trouble:3:x:0",
                                           "what": "short", "sure": "told", "day": 4}, day=4), begun),
        *_aspiration_examples(begun, npc),
    ]


def _aspiration_examples(doc: dict, npc: str) -> list:
    """What people want from life (npc-lives.md, section 10): an aspiration, a trade's level, lessons agreed, counted
    and ended, what the hero learned, and a settlement left."""
    other = next(other for other in doc["simulation_state"]["world_model"]["npcs"] if other != npc)
    lesson = {"id": "lesson:4:0", "teacher": other, "pupil": npc, "trade": "masonry", "at": "x", "hour": 19,
              "weekdays": [0, 2, 4], "since": 4}
    taught, _ = reduce(doc, [c.LessonsAgreed(lesson=lesson)])
    storied, _ = reduce(doc, [c.LifeStoriesKept(day=4, open={
        "id": f"life:{npc}:4", "npc_id": npc, "since": 4, "events": [],
        "chapters": [{"n": 1, "day": 4, "kind": "first", "told": [], "open": [], "title": "", "text": ""}]})])
    return [
        (c.AspirationMoved(npc_id=npc, id=f"aspiration:{npc}:1", wants="learn_trade", of={"trade": "masonry"},
                           because={"nature": True}, day=4), doc),
        (c.TradeLevelMoved(npc_id=npc, trade="masonry", level="learning", day=4), doc),
        (c.LessonsAgreed(lesson=lesson), doc),
        (c.LessonsCounted(day=5, lessons=["lesson:4:0"]), taught),
        (c.LessonsEnded(lesson_id="lesson:4:0", why="learned", day=5), taught),
        (c.AspirationLearned(npc_id=npc, aspiration_id=f"aspiration:{npc}:1", day=4), doc),
        (c.SettlementLeft(settlement="location:x", day=4, minute=5760), doc),
        (c.ChangesSeen(settlement="location:x", seen=[{"npc_id": npc, "what": "own_place", "since": 3}], day=4), doc),
        (c.LifeStoriesKept(day=4, open={"id": f"life:{npc}:4", "npc_id": npc, "since": 4, "events": [], "chapters": []}),
         doc),
        (c.LifeStoryTold(story_id=f"life:{npc}:4", n=1, title="A Debt", text="They owe.", day=4), storied),
        (c.HomeMoved(npc_id=npc, settlement="location:y", from_settlement="location:x", day=4), doc),
        (c.GoodsHeld(npc_id=npc, group="cloth", delta=2, why="haul", day=4), doc),
    ]


def _family_examples(doc: dict, npc: str) -> list:
    """Family (family.md, section 13): a tie made and ended, and the upgrade's conflicts and children told."""
    tie = {"id": f"kin:committed:{npc}:3", "kind": "partner", "a": "hero", "b": npc, "state": "couple", "since": 3}
    tied, _ = reduce(doc, [c.KinTied(tie=tie)])
    sim = doc["simulation_state"]
    kept = {**doc, "simulation_state": {**sim, "family": {
        "conflicts": {npc: {"day": 2, "told": False}}, "rebanded": {npc: {"day": 2, "told": False}}}}}
    record = {"id": f"news:died:npc:x:{npc}:4", "about": "npc:x", "event": "died", "day": 4, "to": npc, "due": 5}
    news = c.KinNewsSent(records=[record])
    sent, _ = reduce(doc, [news])
    landed, _ = reduce(sent, [c.KinLearned(record_id=record["id"], day=5)])
    sworn, _ = reduce(doc, [c.FeudSworn(feud={"id": "feud:x", "avenger": npc, "victim": "npc:x", "since": 5,
                                               "until": 365})])
    return [
        (c.KinTied(tie=tie), doc), (c.KinUntied(tie_id=tie["id"], day=4, why="parted"), tied),
        (c.ConflictTold(npc_ids=(npc,)), kept), (c.ConflictResolved(npc_id=npc), kept),
        (c.RebandedTold(npc_ids=(npc,)), kept),
        (c.WordPassed(npc_ids=(npc,)), doc), (news, doc), (c.KinLearned(record_id=record["id"], day=5, grief={
            "since": 5, "until": 35, "angry": False}), sent), (c.NewsHeard(record_ids=(record["id"],)), landed),
        (c.FeudSworn(feud={"id": "feud:x", "avenger": npc, "victim": "npc:x", "since": 5, "until": 365}), doc),
        (c.FeudEnded(feud_id="feud:x", why="lapsed", day=400), sworn), (c.FeudMet(feud_id="feud:x", day=6), sworn),
        (c.EstateSettled(npc_id="npc:orik-stonewake", heir=npc, amount=16, day=5), doc),
        *_home_examples(doc, npc, tie, tied),
    ]


def _home_examples(doc: dict, npc: str, tie: dict, tied: dict) -> list:
    """Family's marriage, home and children (family.md, sections 6 to 8)."""
    wedded, _ = reduce(tied, [c.Wed(tie_id=tie["id"], day=5)])
    home = c.HomeSet(home={"place": "loc:home", "kind": "holding", "holding_id": "h:1", "settlement": "s", "since": 1})
    homed, _ = reduce(doc, [home])
    expecting = c.ChildExpected(expecting={"id": f"expecting:{npc}:3", "parents": ["hero", npc], "day": 3, "due": 63})
    expected, _ = reduce(doc, [expecting])
    child = "person:born:hero:63"
    born = c.ChildBorn(expecting_id=f"expecting:{npc}:3", person={"id": child, "name": "your child", "born": {
        "day": 63, "exact": True}}, ties=[{"id": f"kin:born:{child}:hero", "kind": "parent", "a": "hero", "b": child,
                                           "by": "birth", "since": 63}], care={"state": "cared", "since": 63})
    named = c.ChildBorn(expecting_id=f"expecting:{npc}:3", person={"id": child, "name": "your child", "unnamed": True,
                                                                     "born": {"day": 63, "exact": True}},
                        ties=born.ties, care={"state": "cared", "since": 63})
    newborn, _ = reduce(expected, [named])
    carer = {"name": "a hired hand", "settlement": "s", "since": 4, "wage": 6}
    hired, _ = reduce(doc, [c.CarerSet(carer_id="carer:hand:s", carer=carer)])
    expecting_home = c.ExpectingHomeChosen(expecting_id=f"expecting:{npc}:3", home_with="partner")
    return [
        (c.FamilyScene(scene={"kind": "home", "day": 4, "place": "loc:home", "children": [npc]}), doc),
        (c.ChildNamed(npc_id=child, name="Wren"), newborn),
        (c.HelpGiven(npc_id=npc, what="meal", day=5), doc),
        (c.CarerSet(carer_id="carer:hand:s", carer=carer), doc),
        (c.CarerRemoved(carer_id="carer:hand:s", why="let_go", day=5), hired),
        (c.CarerPaid(carer_id="carer:hand:s", day=7, amount=6, paid=True), hired),
        (c.Apprenticed(npc_id=npc, master="npc:orik-stonewake", day=5), doc),
        (expecting_home, expected), (c.StrainCounted(npc_id=npc, days=3), wedded),
        (c.MatchMade(tie={"id": f"kin:match:hero:{npc}:5", "kind": "partner", "a": "hero", "b": npc, "state": "wed",
                          "since": 5, "by": "match"}, polity_id="faction:x", day=5), doc),
        (c.MatchDeclined(polity_id="faction:x", day=5), doc),
        (c.StallKept(provider_id="npc:orik-stonewake", heir=npc, runner="npc:orik-stonewake", day=5), doc),
        (c.Wed(tie_id=tie["id"], day=5), tied), (c.MarriageEnded(tie_id=tie["id"], day=6, by="hero"), wedded),
        (c.MarriageAsked(npc_id=npc, day=6, why="ended"), wedded), (home, doc),
        (c.HomeLost(day=3, why="seized"), homed), (c.HouseholdOwed(day=7, amount=10, paid=False), homed),
        (expecting, doc), (born, expected), (c.CareChanged(npc_id=npc, care={"state": "grace", "since": 4}), doc),
        (c.ClosenessChanged(npc_id=npc, with_id="hero", delta=5, reason="rest", day=4), doc),
        (c.MilestoneReached(npc_id=npc, kind="first_word", day=4), doc),
        (c.HeroKinMade(people=[{"id": "person:hero_kin:1", "name": "Mara"}], ties=[
            {"id": "kin:hero:1:parent", "kind": "parent", "a": "person:hero_kin:1", "b": "hero", "by": "birth"}],
            hero={"band": "adult"}), doc),
        *_lives_examples(doc, npc),
    ]


def _lives_examples(doc: dict, npc: str) -> list:
    """The world's people's own lives (living-world.md, section 4): a season's cursor, a term, a birth, a name."""
    other = "npc:orik-stonewake"
    term = c.LivesExpected(expecting={"id": f"lives:kin:lives:{npc}:5", "parents": sorted([npc, other]), "since": 5,
                                      "due": 275, "settlement": "s"})
    expected, _ = reduce(doc, [term])
    child = f"person:lives:{sorted([npc, other])[0]}:275"
    born = c.PersonBorn(expecting_id=f"lives:kin:lives:{npc}:5", person={
        "id": child, "name": "a newborn", "unnamed": True, "location_id": "", "born": {"day": 275, "exact": True}},
        ties=[{"id": f"kin:lives:born:{child}:{parent}", "kind": "parent", "a": parent, "b": child, "by": "birth",
               "since": 275} for parent in sorted([npc, other])])
    newborn, _ = reduce(expected, [born])
    return [(c.LivesSeason(settlements={"s": 4}), doc), (term, doc), (born, expected),
            (c.LivesNamed(npc_id=child, name="Wren"), newborn),
            (c.PersonDied(npc_id=other, place="loc:x", day=300), doc)]


def _broker_examples(doc: dict, npc: str) -> list:
    """Brokers of paid work (guilds-and-fixers.md, 15): membership and the ladder, the registry and boards, taken
    jobs and their ends, stories and words, workers, a default broker's keeper."""
    broker, opportunity = "broker:test", "authored:broker:test:rats:1"
    job = f"{broker}|{opportunity}"
    row = {"id": opportunity, "source": "authored", "subject": "authored:broker:test:rats", "number": 1, "level": 1,
           "settlement": "", "day": 1, "lapses": 8, "facts": {"template": "rats", "grade": "F"}}
    joined, _ = reduce(doc, [c.BrokerMembershipChanged(broker_id=broker, member=True, why="joined", grade="F", day=1)])
    registered, _ = reduce(doc, [c.OpportunityRegistered(opportunity=row)])
    posted, _ = reduce(doc, [c.BoardPosted(broker_id=broker, day=1, previews=[], opportunities=[row], jobs=[
        {"job_id": job, "opportunity_id": opportunity, "grade": "F", "source": "authored", "posted": 1, "lapses": 8,
         "words_due": 1}])])
    claimed, _ = reduce(posted, [c.OpportunityClaimed(opportunity_id=opportunity, route="broker", broker_id=broker,
                                                      quest_id=f"broker:{opportunity}")])
    taken, _ = reduce(claimed, [c.JobTaken(broker_id=broker, job_id=job, opportunity_id=opportunity,
                                           quest_id=f"broker:{opportunity}", grade="F", source="authored", minute=60)])
    pressure = {**row, "id": "pressure:p:1", "source": "pressure", "subject": "pressure:p",
                "facts": {"pressure_id": "p", "ease": 4}}
    hunted, _ = reduce(doc, [c.BoardPosted(broker_id=broker, day=1, previews=[], opportunities=[pressure], jobs=[
        {"job_id": f"{broker}|pressure:p:1", "opportunity_id": "pressure:p:1", "grade": "F", "source": "pressure",
         "posted": 1, "lapses": 8}])])
    others = c.JobTakenByOthers(broker_id=broker, job_id=f"{broker}|pressure:p:1", opportunity_id="pressure:p:1",
                                pressure_id="p", push=2, day=2)
    pushed, _ = reduce(hunted, [others])
    pending = c.BriefPending(broker_id=broker, brief_id=f"brief:{broker}:2", subject="pressure:p", grade="C", day=2)
    briefed, _ = reduce(doc, [pending])
    world = doc["simulation_state"]["world_model"]
    kept = {**doc, "simulation_state": {**doc["simulation_state"], "world_model": {
        **world, "brokers": [{"id": broker, "name": "the guild", "group_id": "group:x", "keeper_ids": []}]}}}
    return [
        (c.BrokerMembershipChanged(broker_id=broker, member=True, why="joined", grade="F", day=1), doc),
        (c.RenownChanged(broker_id=broker, delta=3, source="completed", ceiling=140, day=1), joined),
        (c.PromotionOffered(broker_id=broker, grade="E", test=True), joined),
        (c.PromotionWithdrawn(broker_id=broker), joined),
        (c.GradeChanged(broker_id=broker, grade="E", why="promoted"), joined),
        (c.BrokerTestRecorded(broker_id=broker, grade="E", passed=True, day=1), joined),
        (c.BrokerFaded(broker_id=broker, renown=9, day=30), joined),
        (c.OpportunityRegistered(opportunity=row), doc),
        (c.OpportunityClaimed(opportunity_id=opportunity, route="trader", quest_id="quest:x"), registered),
        (c.OpportunitiesCompacted(ids=[opportunity], day=7), registered),
        (c.BoardPosted(broker_id=broker, day=1, jobs=[], previews=[opportunity], opportunities=[row]), doc),
        (c.BoardLapsed(broker_id=broker, job_ids=[job], day=8, gone=[opportunity]), posted),
        (c.JobTaken(broker_id=broker, job_id=job, opportunity_id=opportunity, quest_id=f"broker:{opportunity}",
                    grade="F", source="authored", minute=60), claimed),
        (others, hunted),
        (c.PushApplied(opportunity_id="pressure:p:1"), pushed),
        (c.BrokerReportRequested(broker_id=broker, job_id=job), taken),
        (c.JobEnded(broker_id=broker, job_id=job, outcome="completed", ended_at_minute=120), taken),
        (c.JobCompleted(broker_id=broker, job_id=job, paid=100, owed=20, cut=10), taken),
        (c.JobWithdrawn(broker_id=broker, job_id=job, why="fell"), taken),
        (c.JobLoud(broker_id=broker, job_id=job, incident_id="inc:1"), taken),
        (c.OwedCollected(broker_id=broker, job_id=job, amount=20), taken),
        (c.OpportunityEnded(opportunity_id=opportunity, state="done", minute=120), claimed),
        (c.JobWordsWritten(broker_id=broker, job_id=job, title="Rats in the cellar", notice="Clear them."), posted),
        (c.WordsRefused(broker_id=broker, job_id=job, reason="a name not in the job", day=2), posted),
        (c.WordsDue(broker_id=broker, job_ids=[job], day=3), posted),
        (c.StoryPrepared(opportunity_id=f"story:{broker}:1", broker_id=broker, brief_id=f"brief:{broker}:2",
                         grade="C", level=7, draft={"package": {}}, day=2), briefed),
        (pending, doc),
        (c.BriefLapsed(broker_id=broker, brief_id=f"brief:{broker}:2"), briefed),
        (c.BriefRefused(broker_id=broker, brief_id=f"brief:{broker}:2", reason="story: too thin"), briefed),
        (c.WorkersNamed(broker_id=broker, workers={npc: {"renown": 10, "floor_from": 18, "floor_until": 21}}), doc),
        (c.SubjectClosed(subject="goal:npc:x:g", day=3), doc),
        (c.GroupMemberAdded(group_id="group:x", npc_id=npc, group={"name": "The guild"}), doc),
        (c.BrokerKeeperSet(broker_id=broker, npc_id=npc, group_id="group:x"), kept),
    ]


def _law_examples(doc: dict, npc: str, bread: str, holder: str) -> list:
    """The law's changes (crime-and-law.md, 16): an act and its case's life, the law's reach, the cells, bounties."""
    law, act, incident = "faction:x", "act:1:0", "inc:act:1:0"
    committed = c.ActCommitted(act_id=act, law_id=law, kind="theft", victim_id=npc, value=10, decisions=[
        {"npc_id": npc, "decision": "report_later", "due": 0}, {"npc_id": "npc:b", "decision": "hush", "due": 0}])
    acted, _ = reduce(doc, [committed])
    known = c.IncidentKnown(incident_id=incident, law_id=law, act_id=act, kind="theft")
    cased, _ = reduce(acted, [known])
    found = c.OffenceIdentified(law_id=law, incident_id=incident, how="witness", assessed=100, base=50, severity=2)
    identified, _ = reduce(cased, [found])
    hushed, _ = reduce(acted, [c.HushAsked(act_id=act, npc_id="npc:b", coins=5)])
    jailed, _ = reduce(doc, [c.Jailed(law_id=law, place_id="p", until=600)])
    held, _ = reduce(doc, [c.ItemsHeld(item_ids=[bread])])
    stolen = f"{bread}!{act}"
    carrying, _ = reduce(acted, [c.ItemAdded(item_id=stolen, name="Bread", fields={"act_id": act})])
    posted = c.BountyPosted(law_id=law, bounty_id="bounty:x:1:0", amount=10, day=1)
    bountied, _ = reduce(doc, [posted])
    alerted = c.WatchAlerted(alert_id="alert:1:0", law_id=law, place_id="p", npc_ids=["npc:g"], arrives_at=10)
    rolled = c.StrongboxRolled(place_id="p", week=1, items=[{"item_id": "item:ring", "name": "Ring"}])
    boxed, _ = reduce(doc, [rolled])
    return [
        (committed, doc), (c.ActNoticed(act_id=act, npc_id="npc:c", decision="quiet"), acted),
        (c.ReportMade(act_id=act, npc_id=npc), acted), (c.DecisionSetAside(act_id=act, npc_id=npc, why="returned"), acted),
        (known, acted), (found, cased), (c.FinePaid(law_id=law, incident_id=incident, coins=10), identified),
        (c.FineRemitted(law_id=law, incident_id=incident, coins=10), identified),
        (c.FineRaised(law_id=law, incident_id=incident, coins=5), identified),
        (c.OffenceSettled(law_id=law, incident_ids=[incident], how="paid"), identified),
        (c.BribeTaken(law_id=law, incident_id=incident, npc_id="npc:g", coins=5), identified),
        (c.CasesCompacted(law_id=law, act_ids=[act], day=1), identified),
        (alerted, doc), (c.WatchArrived(law_id=law, place_id="p", npc_ids=["npc:g"]), doc),
        (c.ArrestOpened(place_id="p"), doc), (c.AlertClosed(alert_id="alert:1:0"), doc),
        (c.StopMade(place_id="p", day=1), doc), (c.VisitChanged(visit={"place_id": "p"}), doc),
        (c.WarnedOff(place_id="p", day=1), doc), (c.Jailed(law_id=law, place_id="p", until=600), doc),
        (c.Released(law_id=law), jailed), (c.ItemsHeld(item_ids=[bread]), doc), (c.HeldReturned(), held),
        (c.ItemsReturned(owner_id=holder, act_id=act, item_ids=[stolen], to="floor", place_id="p"), carrying),
        (posted, doc), (c.BountyPaid(law_id=law, bounty_id="bounty:x:1:0"), bountied),
        (c.BountyWithdrawn(law_id=law, bounty_id="bounty:x:1:0", how="cleared"), bountied),
        (c.PersonDelivered(npc_id="npc:w", law_id=law), doc), (c.EscortChanged(npc_id="npc:w", law_id=law), doc),
        (c.LockOpened(target_id="p", until=600), doc), (c.PocketTried(npc_id=npc, day=1), doc),
        (c.HushAsked(act_id=act, npc_id="npc:b", coins=5), acted),
        (c.HushSettled(act_id=act, npc_id="npc:b", paid=True), hushed),
        (c.HuntersBribed(law_id=law, until=600), doc), (c.StandingRecovered(group_id="g", delta=1), doc),
        (c.StandingLost(group_id="g", delta=5), doc), (rolled, doc),
        (c.StrongboxTaken(place_id="p", item_indexes=[0]), boxed),
    ]


def _travel_examples(doc: dict) -> list:
    """Travel modes (travel-modes.md, section 12): a ride's row and its marks, and a trip's life."""
    ride = "carry:riding_horse:1"
    added = c.RideAdded(item_id=ride, name="Riding horse", definition_id="carry:riding_horse", number=1)
    owned, _ = reduce(doc, [added])
    trip = c.TripOpened(trip={"trip_id": "t1", "line_id": "line:coach"})
    opened, _ = reduce(doc, [trip])
    return [
        (added, doc), (c.RideMoved(item_id=ride, place="parked", place_id="p"), owned),
        (c.RideFuelUsed(item_id=ride, fuel_units=1, fuel_minutes_used=5), owned),
        (c.RideFuelAdded(item_id=ride, units=2), owned),
        (c.RideNightsNoted(item_id=ride, nights={"3": "road"}), owned),
        (c.RideMarked(item_id=ride, marks={"unfed_days": 1}), owned),
        (c.RideHireExtended(item_id=ride, hired_until=4), owned),
        (trip, doc), (c.TripMoved(trip_id="t1", fields={"status": "held"}), opened),
        (c.TripEventResolved(trip_id="t1", resolved_at=600), opened),
        (c.TripClosed(trip_id="t1", reason="arrived"), opened),
    ]


def _belief_examples(doc: dict, npc: str) -> list:
    """Belief and culture (belief-and-culture.md, section 15): the hero's creed, rites, penance, pilgrimage, sanctuary,
    taboos and pruning; politics' anathemas and a schism's creed and record; family's funeral."""
    held, _ = reduce(doc, [c.CreedTaken(creed="creed:x", day=1)])
    penance = {"creed": "creed:x", "kind": "fast", "through": 3, "set": 1, "deadline": 31}
    doing, _ = reduce(held, [c.PenanceSet(penance=penance)])
    going, _ = reduce(held, [c.PilgrimageBegun(creed="creed:x", destination="p", day=1, deadline=91)])
    sheltered, _ = reduce(doc, [c.SanctuaryTaken(place="p", minute=600, until=600 + 7 * 1440)])
    polity = "polity:founded:x:1"
    founded, _ = reduce(doc, [c.PolityFounded(polity_id=polity, polity={"origin": {"kind": "runtime"}})])
    declared, _ = reduce(founded, [c.AnathemaDeclared(polity_id=polity, subject="hero", creed="creed:x", day=1)])
    attended, _ = reduce(doc, [c.FuneralAttended(death=npc, day=2, place="p", recipients=["kin:a"])])
    return [
        (c.CreedTaken(creed="creed:x", day=1), doc), (c.CreedLeft(creed="creed:x", day=4), held),
        (c.RiteObserved(creed="creed:x", rite="service", day=2, place="p", held=True), held),
        (c.RiteObserved(creed="creed:y", rite="offering", day=2, place="p"), doc),
        (c.PenanceSet(penance=penance), held), (c.PenanceDone(creed="creed:x", day=2), doing),
        (c.PenanceLapsed(creed="creed:x", why="expired", day=31), doing),
        (c.PilgrimageBegun(creed="creed:x", destination="p", day=1, deadline=91), held),
        (c.PilgrimageEnded(creed="creed:x", how="arrived", day=5), going),
        (c.Forgiven(creed="creed:x", through=3), held),
        (c.SanctuaryTaken(place="p", minute=600, until=600 + 7 * 1440), doc),
        (c.SanctuaryLeft(place="p", why="left", minute=900), sheltered),
        (c.TabooBroken(act="theft:1", place="p", day=1, holders=[{"kind": "creed", "id": "creed:x",
                                                                   "taboos": ["work_on_rest_day"]}],
                       everyday=["creed:creed:x|work_on_rest_day"]), doc),
        (c.BeliefPruned(past_kept=[], days_dropped=["0"]), held),
        (c.AnathemaDeclared(polity_id=polity, subject="hero", creed="creed:x", day=1), founded),
        (c.AnathemaLifted(polity_id=polity, subject="hero", why="sitting", day=3), declared),
        (c.CreedFounded(creed={"id": "creed:schism:1", "name": "The Reformed"}), doc),
        (c.SchismRecorded(record={"id": "schism:1", "parent_creed": "creed:x", "new_creed": "creed:schism:1",
                                  "seceding_settlements": ["p"], "share": 500, "seed": 1, "day": 3}), doc),
        (c.FuneralAttended(death=npc, day=2, place="p", recipients=["kin:a"]), doc),
        (c.FuneralRemembered(death=npc, npc_id="kin:a"), attended),
    ]


def _health_examples(doc: dict, npc: str) -> list:
    """The world's sick, their healers' day and the outbreaks (disease-and-medicine.md, sections 5 to 7)."""
    course = {"kind": "illness", "illness": "fever", "caught": 1440, "shows": 2880, "recovers": 7200, "ends": 10080}
    outbreak = {"id": "outbreak:x:fever:2", "kind": "fever", "settlement": "x", "severity": 2, "begins": 2, "peak": 7,
                "wanes": 12, "ends": 22, "basis": 40, "cases": 0, "ill": 0, "source": "season", "reached": [],
                "exposed": {}, "last_day": 1}
    sick, _ = reduce(doc, [c.PersonFellSick(npc_id=npc, course=course)])
    begun, _ = reduce(doc, [c.OutbreakBegan(outbreak=outbreak)])
    return [
        (c.PersonFellSick(npc_id=npc, course=course), doc),
        (c.PersonCourseChanged(npc_id=npc, row={**course, "known": True}), sick),
        (c.PersonRecovered(npc_id=npc, illness="fever", caught=1440, immune_until=90000), sick),
        (c.HealthNoted(healer_id=npc, day=2, times=1, supply="bandage"), doc),
        (c.TreatmentGiven(patient=npc, by="player", treatment="nurse", illness="fever", caught=1440, healed=True), sick),
        (c.OutbreakBegan(outbreak=outbreak), doc),
        (c.OutbreakSpread(outbreak_id=outbreak["id"], settlement="y"), begun),
        (c.OutbreakExposed(outbreak_id=outbreak["id"], actor_id=npc, day=3), begun),
        (c.OutbreakPeopled(outbreak_id=outbreak["id"], basis=60, cases=1), begun),
        (c.OutbreakEnded(outbreak_id=outbreak["id"], day=22), begun),
        (c.HealthDayKept(day=3, outbreaks={outbreak["id"]: {"cases": 1, "ill": 1, "last_day": 3}}, people={npc: []}), begun),
    ]


def _places_examples(doc: dict, here: str) -> list:
    """The condition of the world's buildings, and what the hero knows of it (building-and-places.md, section 3)."""
    burnt = c.PlaceConditionChanged(place_id=here, condition="damaged", cause="fire", day=3)
    row = {"kind": "repair", "place_id": here, "settlement": "t", "payer": "treasury:t", "for": "", "state": "open",
           "cost": 40, "needs": {"hands": 20, "goods": {}}, "done": 0, "brought": {}, "paid": 0, "given": {}, "crew": 4,
           "opened": 3, "bee": False, "adds": "", "outside": 0, "what": ""}
    opened = c.BuildingOpened(work_id="work:t:1", row=row)
    under_way = reduce(doc, [opened])[0]
    raised = c.PlaceRaised(place_id="built:t:1", beside=here, lot=4, work_id="work:t:1", row={
        "name": "The New House", "description": "", "land": {"kind": "building", "settlement": "t"},
        "access": "private", "owner_id": "player", "exits": {}, "built": {"day": 3, "work": "work:t:1", "lot": 4}})
    stands = reduce(doc, [raised])[0]
    holding = {"kind": "house", "tenure": "own", "settlement": "t", "place_id": "built:t:1", "price": 40}
    return [
        (raised, doc),
        (c.HoldingChanged(holding_id="holding:house:t:3", record={**holding, "state": "held"}), stands),
        (c.HoldingChanged(holding_id="holding:house:t:3", record={**holding, "state": "sold"}), stands),
        (c.PlaceCleared(place_id="built:t:1", day=9), stands),
        (opened, doc),
        (c.BuildingGiven(work_id="work:t:1", by="hero", hours=2, worth=5), under_way),
        (c.BuildingRevised(work_id="work:t:1", row={**row, "payer": "households:t"}), under_way),
        (c.BuildingClosed(work_id="work:t:1", row={**row, "state": "abandoned", "closed": 4}), under_way),
        (burnt, doc),
        (c.PlaceConditionChanged(place_id=here, condition="sound", cause="repair", day=9), reduce(doc, [burnt])[0]),
        (c.PlaceConditionKnown(places={here: {"condition": "damaged", "minute": 4400}}, left={"x": 4300}), doc),
    ]


def _talk_examples(doc: dict) -> list:
    """Talk around the hero (ambient-talk.md, section 8): a conversation heard, joined and closed."""
    heard = c.ConversationHeard(conversation_id="talk:1:p", place_id="p", minute=600, topic_key="small:day",
                                plan={"speakers": ["a", "b"], "kind": "small_talk", "gave": False})
    opened, _ = reduce(doc, [heard])
    return [(heard, doc), (c.ConversationJoined(conversation_id="talk:1:p", also_by="b"), opened),
            (c.ConversationClosed(conversation_id="talk:1:p", reason="left"), opened)]


def _people_examples(doc: dict, npc: str) -> list:
    """The real people's changes (real-people.md): a profile, an ask's life, the hero's manner and a threat."""
    made = c.AskMade(ask_id="ask:1:x", npc_id=npc, subject="fact:x", kind="fact", about="the road", ways={"coin": 5},
                     made_at=600, expires_at=1440)
    opened, _ = reduce(doc, [made])
    met, _ = reduce(opened, [c.AskMet(ask_id="ask:1:x", way="coin", met_at=610)])
    return [
        (c.PersonProfiled(npc_id=npc, profile={"bio": "A herbalist.", "temperament": {"warmth": 3}}), doc),
        (c.ProfileExtended(npc_id=npc, fields={"leanings": {"mercy": "for"}}), doc),
        (made, doc), (c.AskMet(ask_id="ask:1:x", way="coin", met_at=610), opened),
        (c.AskGranted(ask_id="ask:1:x"), met), (c.AskClosed(ask_id="ask:1:x", reason="moot"), opened),
        (c.MannerLanded(npc_id=npc, manner="polite", points=1, day=1), doc),
        (c.ThreatAnswered(npc_id=npc, reaction="ended", day=1), doc),
        (c.ConversationEnded(npc_id=npc, until=2880), doc),
    ]

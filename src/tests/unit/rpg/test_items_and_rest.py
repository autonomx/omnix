"""Items and rest (RQ-2.4; docs/rpg/design/items-and-rest.md)."""
from __future__ import annotations

import pytest

from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.changes import ItemRemoved, RegardChanged
from app.apps.rpg.rules.checks import check
from app.apps.rpg.rules.interactions.items import GIFT_REGARD, drop_item, give_item, pick_up, use_item
from app.apps.rpg.rules.intent.reading import ReadingSlots
from app.apps.rpg.rules.rest import bed_held_told, rest
from app.apps.rpg.session.turn.resting import rested


def _campaign(*, hp=40, items=(), conditions=(), services=(), providers=None, offers=None, ground=None):
    return {"manifest": {}, "state": {"player": {}}, "simulation_state": {
        "tick": 2,
        "world_model": {"providers": providers or {}, "offers": offers or {},
                        "items": [{"id": "item:bread", "name": "Lantern Bread", "type": "food"}]},
        "player_state": {"location_id": "loc:here", "resources": {"hp": {"current": hp, "max": 100}},
                         "conditions": [dict(c) for c in conditions],
                         "inventory_state": {"items": [dict(item) for item in items]}},
        "survival": {"hunger": 50, "thirst": 50, "fatigue": 70},
        "active_services": [dict(service) for service in services],
        "world_items": {"by_location": {"loc:here": [dict(item) for item in ground or ()]}},
    }}


def _after(campaign, outcome):
    document, _ = reduce(campaign, outcome.changes)
    return document["simulation_state"]


POTION = {"item_id": "healing_potion", "name": "Healing Potion", "qty": 2, "category": "potion"}
BREAD = {"item_id": "item:bread", "name": "Lantern Bread", "qty": 2}


def test_a_potion_heals_a_share_of_strength_and_closes_a_wound() -> None:
    wound = {"kind": "wounded", "attack_penalty": 1, "rests_left": 2}
    campaign = _campaign(items=[POTION], conditions=[wound])
    outcome = use_item(campaign["simulation_state"], "healing_potion")
    assert outcome.lines == ["You drink the Healing Potion. It restores 15 health.", "Your wound closes."]  # halved
    after = _after(campaign, outcome)
    assert after["player_state"]["resources"]["hp"]["current"] == 55 and after["player_state"]["conditions"] == []
    assert after["player_state"]["inventory_state"]["items"][0]["qty"] == 1


def test_what_heals_is_used_on_a_companion_and_not_on_a_stranger() -> None:
    patch = {**POTION, "item_id": "stim", "name": "Stim Patch"}
    campaign = _campaign(items=[patch, BREAD])
    campaign["simulation_state"]["player_state"]["party_state"] = {"companions": [
        {"npc_id": "npc:ines", "name": "Ines", "hp": 2, "max_hp": 24, "status": "active",
         "conditions": [{"kind": "wounded", "attack_penalty": 1, "rests_left": 2}]}]}
    used = use_item(campaign["simulation_state"], "stim", on="npc:ines")
    assert used.lines == ["You use the Stim Patch on Ines. It restores 5 health.", "The wound Ines carries closes."]
    after = _after(campaign, used)["player_state"]
    ines = after["party_state"]["companions"][0]
    assert ines["hp"] == 7 and ines["conditions"] == [] and after["resources"]["hp"]["current"] == 40
    assert after["inventory_state"]["items"][0]["qty"] == 1
    stranger = use_item(campaign["simulation_state"], "stim", on="npc:tam")
    assert stranger.refused and stranger.lines == ["You can use the Stim Patch on yourself or on those who travel with you."]
    assert use_item(campaign["simulation_state"], "stim").lines == ["You use the Stim Patch. It restores 30 health."]
    shared = use_item(campaign["simulation_state"], "item:bread", on="npc:ines")  # eaten with them: the hero's own
    assert shared.lines == ["You eat the Lantern Bread. It eases your hunger."]


def test_food_eases_hunger_and_other_things_cannot_be_used_like_that() -> None:
    campaign = _campaign(items=[BREAD, {"item_id": "rope", "name": "Rope", "qty": 1, "category": "tool"}])
    bread = use_item(campaign["simulation_state"], "item:bread")
    assert bread.lines == ["You eat the Lantern Bread. It eases your hunger."]
    assert _after(campaign, bread)["survival"]["hunger"] == 37  # unsized food is a meal: 800 kcal, 13 points
    rope = use_item(campaign["simulation_state"], "rope")
    assert rope.refused and rope.changes == [] and rope.lines == ["The Rope is not something you can use like that."]


def test_food_from_the_pack_is_shared_with_those_the_line_has_eat_too() -> None:
    # The Hollowmere playtest: "We eat coarse rations together, all three of us" fed the hero alone.
    campaign = _campaign(items=[{"item_id": "item:bread", "name": "Bread", "qty": 3, "category": "food"}])
    simulation = campaign["simulation_state"]
    simulation["player_state"]["party_state"] = {"companions": [
        {"npc_id": f"npc:{name.lower()}", "name": name, "status": "active",
         "needs": {"hunger": 60, "thirst": 0, "fatigue": 0}} for name in ("Ines", "Tam", "Bo")]}
    two = use_item(simulation, "item:bread", eaters=("npc:ines", "npc:tam", "npc:stranger"))
    assert two.lines[0].endswith("Ines and Tam eat one too."), two.lines
    after = _after(campaign, two)["player_state"]
    assert not after["inventory_state"]["items"]
    fed = {row["npc_id"]: row["needs"]["hunger"] < 60 for row in after["party_state"]["companions"]}
    assert fed == {"npc:ines": True, "npc:tam": True, "npc:bo": False}
    short = use_item(simulation, "item:bread", eaters=("npc:ines", "npc:tam", "npc:bo"))
    assert short.lines[0].endswith("Ines and Tam eat one too. There is none left for Bo."), short.lines


def test_things_are_put_down_where_the_hero_stands_and_picked_up_again() -> None:
    campaign = _campaign(items=[BREAD])
    dropped = drop_item(campaign["simulation_state"], "item:bread", quantity=2)
    assert dropped.lines == ["You put down 2 Lantern Bread; it lies here now."]
    after = _after(campaign, dropped)
    assert after["player_state"]["inventory_state"]["items"] == []
    assert after["world_items"]["by_location"]["loc:here"][0]["qty"] == 2
    picked = pick_up(after, "item:bread")
    assert picked.lines == ["You pick up the Lantern Bread and stow it in your pack."]
    assert pick_up(_campaign()["simulation_state"], "item:sword").lines == [
        "Nothing by that name lies here to pick up."]


@pytest.mark.parametrize("kind", ["search", "notice"])
def test_a_search_names_what_lies_where_the_hero_stands_and_nothing_from_elsewhere(kind) -> None:
    nothing = "Nothing stands out."
    campaign = _campaign(items=[BREAD])
    before = campaign["simulation_state"]
    before["world_items"]["by_location"]["loc:there"] = [dict(POTION)]
    bare = check(before, kind, turn_key="t", difficulty=1)  # so low that no roll fails it
    assert nothing in bare.lines and not any("Lying here" in line for line in bare.lines)
    after = _after(campaign, drop_item(before, "item:bread", quantity=2))  # put down as the game puts it down
    found = check(after, kind, turn_key="t", difficulty=1)
    assert "Lying here: Lantern Bread." in found.lines and nothing not in found.lines
    missed = check(after, kind, turn_key="t", difficulty=99)
    assert missed.band == "failure" and "Nothing stands out." in missed.lines
    assert not any("Lantern Bread" in line for line in missed.lines)


INN = {"npc:orik": {"provider_id": "npc:orik", "provider_name": "Orik", "location_id": "loc:here",
                    "service_kinds": ["lodging"]}}
ROOM_OFFER = {"npc:orik": [{"offer_id": "npc:orik:night", "service_kind": "lodging", "label": "A night's lodging"}]}


def test_a_night_in_a_room_paid_for_restores_uses_the_room_and_is_a_full_rest() -> None:
    room = {"offer_id": "npc:orik:night", "service_kind": "lodging", "provider_id": "npc:orik", "status": "active",
            "label": "A night's lodging"}
    campaign = _campaign(hp=40, services=[room], providers=INN, offers=ROOM_OFFER,
                         conditions=[{"kind": "battered"}, {"kind": "wounded", "rests_left": 2}])
    # The Vesper-9 playthrough: the keeper named the price again for a bunk the hero had already.
    assert bed_held_told(campaign["simulation_state"], "npc:orik").startswith("a night's lodging is the hero's already")
    assert not bed_held_told(campaign["simulation_state"], "npc:else")
    outcome = rest(campaign["simulation_state"], "sleep")
    assert outcome.kind == "room" and outcome.minutes == 480
    after = _after(campaign, outcome)
    assert after["survival"]["fatigue"] == 10 and after["player_state"]["resources"]["hp"]["current"] == 70
    assert not bed_held_told(after, "npc:orik")
    assert after["active_services"][0]["status"] == "consumed" and after["player_state"]["rest_point"] == "loc:here"
    assert after["player_state"]["conditions"] == [{"kind": "wounded", "rests_left": 1}]


def test_no_sleeping_in_the_street_where_rooms_are_rented_but_camping_in_the_wild() -> None:
    village = _campaign(providers=INN, offers=ROOM_OFFER)
    refused = rest(village["simulation_state"], "sleep")
    assert refused.refused and refused.lines == ["You have no room here to sleep in. Orik offers a night's lodging. You can also sleep rough."]
    priced = {"npc:orik": [{**ROOM_OFFER["npc:orik"][0], "price": {"silver": 5}}]}
    refused = rest(_campaign(providers=INN, offers=priced)["simulation_state"], "sleep")
    assert refused.lines == ["You have no room here to sleep in. Orik offers a night's lodging for 5 silver. You can also sleep rough."]
    owed = _campaign(providers=INN, offers=priced)["simulation_state"]
    owed["world_model"]["fact_effects"] = [{"waive": {"provider": "npc:orik", "offer": "night", "why": "a welcome"}}]
    assert rest(owed, "sleep").lines == [
        "You have no room here to sleep in. Orik offers a night's lodging for nothing: a welcome. You can also sleep rough."]
    owed["world_model"]["npcs"], owed["present_npc_state"] = {"npc:orik": {"name": "Orik"}}, {"present_npc_ids": []}
    assert rest(owed, "sleep").lines == [  # a hero past midnight was offered the rooms of eight people asleep
        "You have no room here to sleep in. No one who lets a bed here is about at this hour. You can also sleep rough."]
    assert rest(owed, "camp").kind == "camp"
    camp = rest(_campaign()["simulation_state"], "camp")
    assert camp.kind == "camp" and _after(_campaign(), camp)["player_state"]["rest_point"] == "loc:here"
    short = rest(_campaign()["simulation_state"], None)
    assert short.kind == "while" and short.minutes == 60 and not any(c.type == "rest_taken" for c in short.changes)


def test_with_no_room_the_bed_let_here_and_a_rough_sleep_are_presses() -> None:
    """The hero was told of a night's lodging, and had to ask for it in another line (the Hollowmere playtest)."""
    village = _campaign(providers=INN, offers=ROOM_OFFER)
    told = rested(village, ReadingSlots(rest="sleep", until_hour=6))
    assert told.refused and [one.label for one in told.choices] == ["Take a night's lodging", "Sleep rough now, until 06:00"]
    bed, rough = (one.action for one in told.choices)
    assert (bed["family"], bed["target_id"], bed["second_target_id"]) == ("buy", "npc:orik:night", "npc:orik")
    assert rough["slots"] == {"rest": "camp", "until_hour": 6}
    assert rest(village["simulation_state"], "camp", 6).kind == "camp"
    # No hour named: until morning, as a night's sleep is.
    assert rested(village, ReadingSlots(rest="sleep")).choices[-1].action["slots"] == {"rest": "camp"}


def test_a_gift_leaves_the_pack_for_someone_here_who_trusts_the_hero_more() -> None:
    dagger = {"item_id": "iron_dagger", "name": "Iron Dagger", "qty": 1, "category": "weapon"}
    campaign = _campaign(items=[dagger, BREAD])
    simulation = campaign["simulation_state"]
    simulation["world_model"]["npcs"] = {"npc:liora": {"name": "Liora Fen"}, "npc:orik": {"name": "Orik"}}
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:liora"]}
    given = give_item(simulation, "iron_dagger", "npc:liora")
    assert given.lines == ["You give the Iron Dagger to Liora Fen."] and not given.refused
    assert given.changes == [ItemRemoved(item_id="iron_dagger", quantity=1, to_npc="npc:liora", definition_id="iron_dagger"),
                             RegardChanged(npc_id="npc:liora", name="Liora Fen", delta=GIFT_REGARD, reason="gift:iron_dagger")]
    after = _after(campaign, given)
    assert [item["item_id"] for item in after["player_state"]["inventory_state"]["items"]] == ["item:bread"]
    assert give_item(simulation, "item:bread", "", quantity=2).lines == [
        "You give 2 Lantern Bread to Liora Fen."]  # unnamed: to the one person here
    away = give_item(simulation, "iron_dagger", "npc:orik")
    assert away.refused and away.lines == ["Orik is not here."] and away.changes == []
    assert give_item(simulation, "rope", "npc:liora").lines == ["You carry nothing like that."]
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:liora", "npc:orik"]}
    asked = give_item(simulation, "iron_dagger", "")
    assert asked.refused and asked.lines == ["To whom do you give the Iron Dagger?"]
    # Gifts alone win no one's trust (review 4: ten apples one at a time reached the friendly stance).
    simulation["relationship_state"] = {"npc:liora": {"trust": 23}}
    simulation["present_npc_state"] = {"present_npc_ids": ["npc:liora"]}
    nearly = give_item(simulation, "item:bread", "")
    assert [change.delta for change in nearly.changes if change.type == "regard_changed"] == [2]  # up to 25
    simulation["relationship_state"] = {"npc:liora": {"trust": 25}}
    assert [change.type for change in give_item(simulation, "item:bread", "").changes] == [
        "item_removed"]


def test_a_nights_sleep_lasts_until_morning_and_never_less_than_eight_hours() -> None:
    """The playtest: a room taken at 20:36 was slept in for eight hours, and the hero woke at 04:36 to a village
    asleep, the narration saying "by morning"."""
    def slept(at_minute: int) -> int:
        campaign = _campaign()
        campaign["simulation_state"]["environment"] = {"absolute_minutes": at_minute}
        return rest(campaign["simulation_state"], "camp").minutes

    assert slept(1440 + 20 * 60 + 36) == 11 * 60 + 24  # 20:36 to 08:00
    assert slept(1440 + 2 * 60) == 480  # 02:00: eight hours, to 10:00
    assert slept(1440 + 14 * 60) == 480  # an afternoon's: eight hours
    assert slept(1440 + 18 * 60 + 25) == 10 * 60 + 35  # early to bed: to first light, not to 02:25


def test_a_sleep_to_a_named_hour_lasts_until_it() -> None:
    """"I sleep till morning" at ten to six in the evening woke the hero at two in the night."""
    campaign = _campaign(hp=20)
    campaign["simulation_state"]["environment"] = {"absolute_minutes": 17 * 60 + 50}
    assert rest(campaign["simulation_state"], "camp", 7).minutes == 13 * 60 + 10


def _asked(at: int, how: str, hour: int):
    """A sleep or a rest begun at minute ``at`` of the second day, to ``hour``: refused with no change and no time."""
    campaign = _campaign(hp=20)
    campaign["simulation_state"]["environment"] = {"absolute_minutes": 1440 + at}
    outcome = rest(campaign["simulation_state"], how, hour)
    if outcome.refused:
        assert not outcome.changes and outcome.minutes == 0 and outcome.offers
        for offer in outcome.offers:  # what is offered is something the rule takes as offered, to the minute it says
            if offer.act != "wait":
                done = rest(campaign["simulation_state"], offer.act, offer.until_hour, offer.minutes)
                assert not done.refused and (1440 + at + done.minutes) % 1440 == offer.ends, offer
    return outcome


def test_a_sleep_to_an_hour_too_far_off_is_refused_with_what_can_be_done() -> None:
    """"I sleep until 8 tomorrow morning", said at eleven, slept the day away and woke them at seven that evening, and
    said so only then."""
    noon = _asked(12 * 60, "camp", 8)
    assert noon.lines == ["08:00 is 20 hours away, and you can sleep no longer than 18 hours at once: you have not "
                          "slept yet. You can sleep now and wake at 20:00, or wait until 21:00 and sleep until 08:00 "
                          "from then."]
    assert [(offer.act, offer.until_hour) for offer in noon.offers] == [("camp", None), ("wait", 21)]
    evening = _asked(17 * 60 + 50, "camp", 17)  # nearly a whole day: waiting until nine still leaves twenty hours
    assert [offer.act for offer in evening.offers] == ["camp"]
    night = _asked(22 * 60, "camp", 8)
    assert not night.refused and night.minutes == 600 and "through the night" in night.lines[0]


def test_a_sleep_to_an_hour_too_near_is_refused_with_when_they_would_wake() -> None:
    early = _asked(60, "sleep", 6)
    assert early.lines == ["06:00 is only 5 hours away, and a night's sleep takes 8 hours: you have not slept yet. You "
                           "can sleep and wake at 09:00, or only rest until 06:00."]
    assert [(offer.act, offer.minutes) for offer in early.offers] == [("camp", 480), ("while", 300)]
    # "Until 11:44", as the refusal itself offered, is read as eleven: the night takes its hours and ends within that one.
    late = _asked(3 * 60 + 54, "camp", 11)
    assert not late.refused and late.minutes == 480 and "(8 hours, until 11:54)" in late.lines[0]
    assert [offer.act for offer in _asked(23 * 60, "sleep", 6).offers] == ["camp"]  # seven hours: no rest is that long


def test_a_rest_of_a_named_length_lasts_that_long_wherever_it_is_taken() -> None:
    """"We go home and rest for two hours", at ten to eight in the morning, was eight hours "through the night"."""
    campaign = _campaign(hp=20)
    simulation = campaign["simulation_state"]
    simulation["environment"] = {"absolute_minutes": 1440 + 7 * 60 + 50}
    simulation["player_state"].setdefault("survival", {})["fatigue"] = 80
    for how in ("while", "sleep", "camp"):
        short = rest(simulation, how, None, 120)
        assert short.minutes == 120 and short.kind == "while" and "You rest a while (2 hours)." in short.lines[0]
    assert rest(simulation, "while", None, 20).lines[0].startswith("You rest a while (20 minutes).")
    night = rest(simulation, "camp", None, 10 * 60)
    assert night.minutes == 600 and "sleep the day away" in night.lines[0]
    assert "sleep the clock round" in rest(simulation, "camp", None, 18 * 60).lines[0]


def test_a_rest_to_a_named_hour_lasts_to_it_or_says_when_it_ends() -> None:
    """"We rest here until 8 in the morning", said at 04:22, was an hour, with no word of eight."""
    campaign = _campaign(hp=20)
    simulation = campaign["simulation_state"]
    simulation["environment"] = {"absolute_minutes": 1440 + 4 * 60 + 22}
    short = rest(simulation, "while", 8)
    assert short.minutes == 218 and short.kind == "while" and "You are up again" not in short.lines[0]
    long = _asked(4 * 60 + 22, "while", 14)
    assert long.refused and "You can rest until 10:22, or sleep rough until 14:00." in long.lines[0]
    assert [(offer.act, offer.until_hour) for offer in long.offers] == [("camp", 14), ("while", None)]
    assert [offer.act for offer in _asked(12 * 60, "while", 8).offers] == ["while"]  # twenty hours: no sleep keeps it


def test_a_short_rest_tells_a_badly_hurt_hero_that_it_mends_no_wounds() -> None:
    hurt = rest(_campaign(hp=15)["simulation_state"], "while")
    assert "mends no wounds" in hurt.lines[0] and not any(type(change).__name__ == "HpChanged" for change in hurt.changes)
    assert "wounds" not in rest(_campaign(hp=90)["simulation_state"], "while").lines[0]

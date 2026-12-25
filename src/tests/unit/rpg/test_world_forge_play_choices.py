"""What World Forge's entities say of how they play, made into what play reads (forge/world_forge_play_choices.py)."""
from __future__ import annotations

from typing import Any

from app.apps.rpg.genesis.forge.world_forge_play_choices import askable_choices, choice_fields, forged_choices

MARA, OREN, TESS = (f"ent:actors:{name}" for name in ("mara", "oren", "tess"))
WARD, SUMP = "ent:groups:ward", "ent:regions:sump"


def _canon(*rows: dict[str, Any], **canon: Any) -> dict[str, Any]:
    people = {who: {"id": who, "kind": "npc", "name": who[-4:].title()} for who in (MARA, OREN, TESS)}
    others = {WARD: {"id": WARD, "kind": "faction", "name": "The Ward"}, SUMP: {"id": SUMP, "kind": "region", "name": "The Sump"}}
    entities: dict[str, Any] = {**people, **others}
    for row in rows:
        entities[row["id"]] = {**entities.get(row["id"], {}), **row}
    return {"entities": entities, **canon}


def _made(*rows: dict[str, Any], **canon: Any) -> tuple[dict[str, Any], list[str]]:
    made, dropped = forged_choices(_canon(*rows, **canon))
    return made["entities"], dropped


def test_a_canon_with_no_choices_is_left_as_it_is() -> None:
    canon = _canon()
    assert forged_choices(canon) == (canon, [])


def test_a_person_s_flat_words_become_what_play_reads() -> None:
    made, dropped = _made({"id": MARA, "occupation": "innkeeper", "close_to_ids": [OREN], "works_with_ids": [OREN, TESS],
                           "at_odds_with_ids": [], "trade": "cooking", "trade_level": "none", "owes_id": OREN, "owes_meals": 4,
                           "joins_heroes": "story", "power_source": "none", "fights_like": "none", "heals": False})
    mara = made[MARA]
    assert dropped == [] and mara["occupation"] == "innkeeper" and mara["heals"] is False and mara["recruitable"] == "story"
    assert mara["ties"] == [{"with": OREN, "warmth": 2, "how": ["work"]}, {"with": TESS, "how": ["work"]}]
    assert mara["owes"] == [{"to": OREN, "meals": 4}]
    assert not {"close_to_ids", "owes_id", "power_source", "power_user", "moves", "fights_like"} & set(mara)


def test_what_a_world_cannot_hold_is_left_out_and_told_and_the_entity_stays() -> None:
    made, dropped = _made(
        {"id": MARA, "close_to_ids": [OREN, MARA], "at_odds_with_ids": [OREN], "creed_id": "ent:creeds:gone", "leads_group_id": WARD},
        {"id": OREN, "owes_id": OREN, "owes_meals": 2, "leads_group_id": WARD},
        {"id": TESS, "owes_id": MARA, "owes_meals": 0, "leads_group_id": SUMP},
        {"id": "ent:quests:one", "kind": "quest", "name": "One", "story_of_id": TESS, "place_in_story": "side"},
        {"id": "ent:quests:two", "kind": "quest", "name": "Two", "story_of_id": TESS, "place_in_story": "intro"},
        {"id": "ent:quests:lost", "kind": "quest", "name": "Lost", "story_of_id": WARD})
    assert set(dropped) == {
        f"{MARA}:close_and_at_odds", f"{MARA}:creed_unknown", f"{MARA}:tie_with_nobody", f"{OREN}:debt_to_nobody",
        f"{TESS}:debt_not_in_meals", f"{TESS}:leads_no_group", f"{WARD}:led_by_two", "ent:quests:lost:story_of_nobody",
        f"{TESS}:two_stories_of_their_own"}
    assert made[WARD]["leader"] == MARA and made[TESS]["personal_story"] == "ent:quests:one"
    assert made["ent:quests:two"]["tier"] == "intro" and "tier" not in made["ent:quests:one"]
    assert made[MARA]["ties"] == [{"with": OREN, "warmth": 2}] and "owes" not in made[OREN]


def test_a_region_has_one_capital_where_people_live() -> None:
    def place(name: str, **more: Any) -> dict[str, Any]:
        return {"id": f"ent:places:{name}", "kind": "location", "name": name.title(), "region_id": SUMP, "region_capital": True, **more}

    made, dropped = _made(place("alley"), place("market"), place("cave", site_of="cave"))
    assert made[SUMP]["capital"] == "ent:places:alley"
    assert dropped == ["ent:places:cave:capital_where_nobody_lives", f"{SUMP}:two_capitals"]
    assert made["ent:places:cave"]["site_kind"] == "cave" and "region_capital" not in made["ent:places:cave"]


def test_what_the_editor_wrote_stands() -> None:
    ties = [{"with": TESS, "warmth": -3}]
    made, _ = _made({"id": MARA, "close_to_ids": [OREN], "ties": ties, "leads_group_id": WARD}, {"id": WARD, "leader": TESS})
    assert made[MARA]["ties"] == ties and made[WARD]["leader"] == TESS


def test_a_list_of_entities_stays_a_list() -> None:
    canon = _canon({"id": MARA, "leads_group_id": WARD})
    made, _ = forged_choices({**canon, "entities": list(canon["entities"].values())})
    assert [row["id"] for row in made["entities"]] == list(canon["entities"])
    assert next(row for row in made["entities"] if row["id"] == WARD)["leader"] == MARA


def test_a_choice_is_asked_only_where_what_it_names_can_be_written_first() -> None:
    def asked(dependencies: dict[str, tuple[str, ...]], topic: str) -> set[str]:
        return {field.field_id for field in askable_choices(dependencies)[topic]}

    everyone = {field.field_id for field in choice_fields("actors")}
    assert asked({"actors": (), "groups": (), "creeds": ()}, "actors") == everyone
    # no creeds in this profile; and its groups are written after its people, through another topic
    assert asked({"actors": (), "groups": ()}, "actors") == everyone - {"creed_id"}
    assert asked({"actors": (), "groups": ("places",), "places": ("actors",), "creeds": ()}, "actors") == everyone - {"leads_group_id"}

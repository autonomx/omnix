"""How people, creatures and items look (docs/rpg/design/looks.md, Q-283 to Q-293)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.apps.rpg.edge.api.payloads.player_view import player_session_view
from app.apps.rpg.rules.interactions import gear
from app.apps.rpg.world.looks import (
    campaign_style,
    checked_creature_look,
    creature_look,
    item_look,
    hero_look,
    outfit_of,
    person_look,
)
from app.apps.rpg.world.looks import vocabulary as V

_CREATURES = [
    {"name": "Glass Heron", "description": "A heron of living glass that wades the marsh."},
    {"name": "Moss-backed Tortoise", "tags": ["shelled", "slow"]},
    {"name": "Cave Spider", "kind": "vermin"},
    {"name": "Skeleton Archer", "kind": "undead", "archetype": "ranged"},
    {"name": "Fire Elemental", "kind": "elemental"},
    {"name": "Grey Wolf", "kind": "beast"},
    {"name": "Bog Lurker", "kind": "aberration", "description": "Tentacles under the water."},
    {"name": "Thorn Beetle", "tags": ["horned", "banded"]},
    {"name": "Ash Hound"}, {"name": "Cinder Wasps", "archetype": "swarm"}, {"name": "Old Treant", "kind": "plant"},
    {"name": "Security Drone", "kind": "construct"}, {"name": "Stone Golem", "kind": "construct"},
    {"name": "Something", "kind": ""}, {"name": "", "description": ""},
]


def _within(look: dict, style: str) -> None:
    assert look["plan"] in V.PLANS and look["build"] in V.BUILDS[look["plan"]]
    assert look["size"] in V.SIZES and look["covering"] in V.COVERINGS[style]
    assert look["pattern"] in V.PATTERNS[style] and look["head"] in V.HEADS and look["legs"] in V.LEGS[style]
    assert look["tail"] in V.TAILS and look["wings"] in V.WINGS[style] and look["horns"] in V.HORNS
    assert set(look["extras"]) <= set(V.EXTRAS[style]) and len(look["extras"]) <= V.MAX_EXTRAS
    assert set(look["colours"].values()) <= set(V.COLOURS[style])


@pytest.mark.parametrize("style", V.STYLES)
def test_every_creature_look_is_from_its_styles_lists_and_the_same_on_every_read(style: str) -> None:
    for index, definition in enumerate(_CREATURES):
        look = creature_look(definition, key=f"creature:{index}", style=style)
        _within(look, style)
        assert look == creature_look(definition, key=f"creature:{index}", style=style)


def test_a_creatures_words_choose_its_body_covering_and_parts() -> None:
    heron = creature_look(_CREATURES[0], key="a", style="village")
    assert (heron["plan"], heron["build"], heron["covering"]) == ("bird", "wader", "glass")
    tortoise = creature_look(_CREATURES[1], key="b", style="village")
    assert (tortoise["plan"], tortoise["build"]) == ("quadruped", "squat")
    assert {"moss", "shell"} <= set(tortoise["extras"])
    assert creature_look(_CREATURES[2], key="c", style="village")["build"] == "spider"
    skeleton = creature_look(_CREATURES[3], key="d", style="village", kind="undead")
    assert (skeleton["plan"], skeleton["covering"], skeleton["head"]) == ("upright", "bone", "skull")
    assert "glow_eyes" in skeleton["extras"]
    fire = creature_look(_CREATURES[4], key="e", style="village", kind="elemental")
    assert (fire["plan"], fire["covering"], fire["glow"]) == ("blob", "flame", True)
    wolf = creature_look(_CREATURES[5], key="f", style="village")
    assert (wolf["plan"], wolf["build"], wolf["colours"]["base"]) == ("quadruped", "lean", "ash")  # "grey"
    lurker = creature_look(_CREATURES[6], key="g", style="village", kind="aberration")
    assert lurker["plan"] == "blob" and "tentacles" in lurker["extras"]
    assert creature_look(_CREATURES[9], key="h", style="village")["size"] == "small"  # a swarm
    rat = creature_look({"name": "Sewer Rat", "kind": "vermin"}, key="i", style="cyber")
    assert (rat["plan"], rat["build"], rat["size"], rat["tail"]) == ("quadruped", "lean", "small", "long")


def test_a_cyber_drone_hovers_on_rotors_and_a_village_golem_is_stone() -> None:
    drone = creature_look(_CREATURES[11], key="a", style="cyber", kind="construct")
    assert (drone["plan"], drone["build"], drone["wings"], drone["covering"]) == ("hover", "drone", "rotors", "metal")
    golem = creature_look(_CREATURES[12], key="b", style="village", kind="construct")
    assert (golem["plan"], golem["covering"]) == ("upright", "stone")


def test_a_proposed_look_keeps_only_choices_from_the_lists() -> None:
    fallback = creature_look({"name": "Grey Wolf"}, key="w", style="village")
    checked = checked_creature_look({"plan": "bird", "build": "hulking", "covering": "plasma", "colours":
                                     {"base": "#ff0000", "accent": "moss"}, "extras": ["mane", "lasers", "mane",
                                                                                     "fangs", "spines", "crest",
                                                                                     "frill"],
                                     "wings": "rotors", "glow": "yes"}, fallback=fallback, style="village")
    assert checked["plan"] == "bird" and checked["build"] == "wader"  # a build of another plan: the plan's first
    assert checked["covering"] == fallback["covering"] and checked["wings"] == fallback["wings"]  # rotors are cyber's
    assert checked["colours"]["base"] == fallback["colours"]["base"] and checked["colours"]["accent"] == "moss"
    assert checked["extras"] == ["mane", "fangs", "spines", "crest"] and checked["glow"] is fallback["glow"]
    _within(checked, "village")


def test_an_authors_look_wins_where_it_is_valid() -> None:
    look = creature_look({"name": "Grey Wolf", "look": {"covering": "glass", "pattern": "nonsense"}}, key="w",
                         style="village")
    assert look["covering"] == "glass" and look["source"] == "authored"
    assert look["pattern"] == creature_look({"name": "Grey Wolf"}, key="w", style="village")["pattern"]


def test_a_persons_role_chooses_their_outfit_in_each_style() -> None:
    assert outfit_of("Innkeeper", style="village") == "innkeeper"
    assert outfit_of("town guards", style="village") == "guard"
    assert outfit_of("netrunner", style="cyber") == "netrunner"
    assert outfit_of("weaver", style="village") == "commoner" and outfit_of("weaver", style="cyber") == "street"


def test_a_persons_look_reads_their_line_and_never_their_name() -> None:
    old = person_look({"name": "Bram", "role": "smith", "description": "An old, bald smith with an eyepatch."},
                      key="npc:1", style="village")
    assert (old["outfit"], old["age"], old["hair"], old["accessory"]) == ("smith", "old", "bald", "eyepatch")
    her = person_look({"name": "Bram", "role": "guard", "description": "She keeps the gate."}, key="npc:2",
                      style="village")
    assert her["beard"] == "none"
    same_name = [person_look({"name": "Ana", "role": "farmer"}, key=f"npc:{index}", style="village")
                 for index in range(12)]
    assert len({look["skin"] for look in same_name}) > 1  # the id seeds the look, not the name
    for look in same_name:
        assert look["skin"] in V.SKINS and look["headwear"] in V.HEADWEAR["village"]
        assert look == person_look({"name": "Ana", "role": "farmer"}, key=f"npc:{same_name.index(look)}",
                                   style="village")


def test_the_heros_look_is_read_from_their_sheet() -> None:
    def look(style: str = "village", **sheet: str) -> dict:
        found = hero_look({"name": "Mira", "pronouns": "she/her", **sheet}, style=style)
        kept = person_look({"look": found}, key="x", style=style)
        assert found == {**kept, "source": "derived"}  # each choice is from the lists
        return found

    # Dressed by their class; where its name says nothing of clothes, by what they are good at.
    assert look(**{"class": "Rogue", "role": "combat"})["outfit"] == "rogue"
    assert look(**{"class": "Wayfarer", "role": "combat"})["outfit"] == "soldier"
    assert look(style="cyber", **{"class": "Veil Diver", "role": "technical"})["outfit"] == "worker"
    # One face for the campaign: a level, a new class or a wound never changes it.
    face = ("skin", "hair", "hair_colour", "build", "age", "beard")
    young, later = look(**{"class": "Rogue"}), look(**{"class": "Mage", "level": "9"})
    assert [young[part] for part in face] == [later[part] for part in face]
    # Pronouns decide only whether a beard is possible, whoever else the backstory names.
    names = [f"Hero {index}" for index in range(40)]
    assert {look(name=name, backstory="He was her father, and his sword is hers.")["beard"] for name in names} == {"none"}
    assert len({look(name=name, pronouns="he/him")["beard"] for name in names}) > 1
    # The player's words on their looks are kept, and a place's or a thing's are not taken for them.
    told = look(backstory="A bald, wiry smuggler with a scar over one eye.")
    assert (told["hair"], told["build"], told["accessory"]) == ("bald", "slight", "scar")
    plain = look()
    assert look(backstory="From the old mill by a big grey city, young in the trade of boys.") == plain


def test_an_items_kind_material_and_glow() -> None:
    sword = item_look({"name": "Steel Sword", "type": "weapon"}, key="i1", style="village")
    assert (sword["kind"], sword["material"], sword["glow"]) == ("blade", "steel", "none")
    potion = item_look({"name": "Healing Draught", "type": "potion"}, key="i2", style="village")
    assert (potion["kind"], potion["material"]) == ("potion", "glass")
    relic = item_look({"name": "Crown", "gear": {"kind": "curio", "rarity": "legendary"}}, key="i3", style="village")
    assert relic["glow"] == "bright" and relic["material"] == "bronze"
    pistol = item_look({"name": "Pistol", "type": "weapon"}, key="i4", style="cyber")
    assert (pistol["kind"], pistol["material"]) == ("pistol", "polymer")
    assert item_look({"name": "Red Cloak", "type": "clothing"}, key="i5", style="village")["colour"] == "brick"


def test_a_line_that_says_mother_gives_no_beard() -> None:
    looks = [person_look({"description": "Your mother. Mends coats."}, key=f"kin:{index}", style="cyber")
             for index in range(60)]
    assert {look["beard"] for look in looks} == {"none"}


def test_a_campaigns_style_is_its_genres() -> None:
    # as a campaign keeps it: its setup, and the play state's copy. Read from a field no campaign has, every one of
    # them was drawn in the village style (the Vesper playthrough).
    assert campaign_style({"setup_payload": {"genre": "Neon cyberpunk megacity"}}) == "cyber"
    assert campaign_style({"state": {"metadata": {"genre": "cyberpunk"}}}) == "cyber"
    assert campaign_style({"setup_payload": {"genre": "High fantasy"}}) == "village"
    assert campaign_style({}) == "village"


def test_the_player_view_carries_each_things_look_and_no_secret() -> None:
    campaign = {
        "setup_payload": {"genre": "cyberpunk"},
        "state": {"player": {"inventory": [{"item_id": "item:1", "name": "Pistol", "type": "weapon"}]}},
        "runtime_state": {},
        "simulation_state": {
            "player_state": {"location_id": "p"},
            "present_npc_state": {"location_id": "p", "present_npc_ids": ["npc:k"]},
            "world_model": {"npcs": {"npc:k": {"name": "Kix", "role": "fixer", "secrets": ["sold the cargo"]}},
                            "locations": {"p": {"name": "Bar"}}},
            "ecology": {"bestiary": {"creature:drone": {"met": 1}}},
            "campaign_mechanics": {"creatures": {"creature:drone": {"name": "Security Drone", "kind": "construct"}}},
        },
    }
    view = player_session_view(campaign)
    assert view["here"]["talk_to"][0]["look"]["outfit"] == "fixer"
    assert view["bestiary"][0]["look"]["build"] == "drone"
    assert view["state"]["player"]["inventory"][0]["look"]["kind"] == "pistol"
    assert "sold the cargo" not in json.dumps(view)


def test_a_member_and_a_creature_look_the_same_on_their_card_here_and_in_the_fight() -> None:
    campaign = {
        "setup_payload": {"genre": "fantasy"},
        "state": {"player": {"name": "Ash", "class": "Ranger", "pronouns": "she/her"},
                  "party": [{"npc_id": "npc:k", "name": "Kara", "role": "guard"},
                            {"npc_id": "", "name": "Stray", "role": "hunter"}]},
        "runtime_state": {},
        "simulation_state": {
            "player_state": {"location_id": "p", "name": "Ash"},
            "present_npc_state": {"location_id": "p", "present_npc_ids": ["npc:k"]},
            "world_model": {"npcs": {"npc:k": {"name": "Kara", "role": "town guard"}}, "locations": {"p": {"name": "Gate"}}},
            "ecology": {"bestiary": {"creature:wolf": {"met": 1}}},
            "campaign_mechanics": {"creatures": {"creature:wolf": {"name": "Grey Wolf", "kind": "beast"}}},
            "combat_state": {"active": True, "participants": {
                "player": {"actor_id": "player", "side": "party", "name": "You"},
                "npc:k": {"actor_id": "npc:k", "side": "party", "name": "Kara"},
                "enemy:creature-wolf:1": {"actor_id": "enemy:creature-wolf:1", "side": "enemy",
                                          "definition_id": "creature:wolf", "name": "Elder Grey Wolf"}}},
        },
    }
    view = player_session_view(campaign)
    fighters = view["simulation_state"]["combat_state"]["participants"]
    card, stray = view["state"]["party"]
    assert card["look"] == view["here"]["talk_to"][0]["look"] == fighters["npc:k"]["look"]
    assert card["look"]["outfit"] == "guard" and stray["look"]["outfit"] == "hunter"
    assert fighters["enemy:creature-wolf:1"]["look"] == view["bestiary"][0]["look"]
    assert view["state"]["player"]["look"] == fighters["player"]["look"]  # the portrait on the card, and in the fight
    assert fighters["player"]["look"]["outfit"] == "hunter" and fighters["player"]["look"]["style"] == "village"
    assert "look" not in campaign["state"]["player"]
    assert "look" not in campaign["state"]["party"][0]  # the stored card is left as it is


def test_every_gear_kind_has_a_usual_material() -> None:
    from app.apps.rpg.world.looks import items

    assert set(items._KIND_MATERIAL) == set(gear.KINDS)


_FIGURES = Path(__file__).resolve().parents[4] / "web" / "src" / "features" / "rpg" / "figures"


def _cases(file_name: str) -> set[str]:
    return set(re.findall(r"case '([a-z_]+)'", (_FIGURES / file_name).read_text(encoding="utf-8")))


def test_the_web_kit_draws_every_word_the_engine_may_choose():
    # The look's lists are the engine's; the web draws them. A kind, outfit or hat the web does not know falls to a
    # plain default, so a word added on one side and not the other shows here.
    assert set(gear.KINDS) - {"curio"} <= _cases("ItemIcon.tsx")  # a curio is the default gem
    plain_outfits = {"commoner", "farmer", "street"}  # the plain tunic or jacket is the default part
    assert {outfit for style in V.OUTFITS.values() for outfit in style} - plain_outfits <= _cases("PersonFigure.tsx")
    assert {hat for style in V.HEADWEAR.values() for hat in style} - {"none"} <= _cases("PersonFigure.tsx")
    plans = (_FIGURES / "creaturePlans.ts").read_text(encoding="utf-8")
    assert re.search(r"export const PLANS: .*? = \{ ([a-z, ]+) \};", plans).group(1).split(", ") == list(V.PLANS)
    assert all(re.search(rf"\b{build}\b", plans) for build in V.BUILDS["quadruped"])


def test_another_drawing_of_the_hero_changes_the_face_and_not_the_clothes_of_their_class() -> None:
    from app.apps.rpg.world.looks import face_of, hero_look, with_face

    sheet = {"name": "Ada", "class": "Ranger", "backstory": "A scarred scout.", "look": {"skin": "fair"}}
    first, *others = (hero_look(sheet, style="village", drawing=drawing) for drawing in range(6))
    assert first == hero_look(sheet, style="village") and first["source"] == "authored"
    assert {look["outfit"] for look in others} == {first["outfit"]}
    assert {look["accessory"] for look in others} == {"scar"}  # what the player wrote of them stays
    assert len({tuple(face_of(look).values()) for look in (first, *others)}) == 6
    assert with_face(first, face_of(others[0])) == {**others[0], "source": "authored"}
    assert with_face(first, {}) == first

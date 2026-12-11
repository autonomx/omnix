"""A designed creature's look (docs/rpg/design/looks.md, Q-286; enemies.md 13, Q-201): the model's choices checked
against the art style's lists, what the model is told (words and lists only), and the bestiary's designs: claimed for
the designed creatures met, never for a world's own or one not met; a design stored as shapes reads as none."""
from __future__ import annotations

from app.apps.rpg.edge.api.feature_routes import rpg_bestiary_routes
from app.apps.rpg.genesis.worlds import creature_portrait_authoring as authoring

HOUND = {"name": "Ash Hound", "description": "A grey hound.", "kind": "beast", "archetype": "skirmisher",
         "tags": ["grey"], "hp": 14, "level": 3, "regions": ["region:vale"]}
ANSWER = {"plan": "quadruped", "build": "lean", "covering": "fur", "pattern": "plasma", "colours": {"base": "ash",
          "accent": "#ff0000", "eye": "ember"}, "extras": ["fangs", "laser"], "glow": True, "missing": ["smoke"]}


def test_the_models_choices_become_a_look_from_the_lists() -> None:
    design = authoring.checked_portrait(ANSWER, definition=HOUND, definition_id="gm:x", art_style="village")
    assert design is not None and design["version"] == authoring.DESIGN_VERSION
    look = design["look"]
    assert (look["plan"], look["build"], look["covering"], look["source"]) == ("quadruped", "lean", "fur", "designed")
    assert look["pattern"] != "plasma" and look["colours"]["accent"] != "#ff0000"  # not in the lists: the derived one
    assert look["extras"] == ["fangs"] and look["glow"] is True
    assert authoring.checked_portrait({"missing": ["all"]}, definition=HOUND, definition_id="gm:x",
                                      art_style="village") is None  # chose nothing
    assert authoring.stored_look(design and {"portrait": design}) == look
    assert authoring.stored_look({"portrait": {"cells": [4, 4], "shapes": []}}) is None  # shapes from before Q-286


def test_the_model_is_told_the_creatures_words_and_the_lists_never_its_numbers() -> None:
    digest = authoring.portrait_digest(definition=HOUND, art_style="cyber", genre="frontier")
    assert digest["creature"] == {"name": "Ash Hound", "description": "A grey hound.", "kind": "beast",
                                  "archetype": "skirmisher", "group": "", "traits": ["grey"]}
    assert "rotors" in digest["allowed"]["wings"] and "neon_cyan" in digest["allowed"]["colours"]
    assert digest["start"]["plan"] == "quadruped" and "14" not in str(digest) and "vale" not in str(digest)


def test_a_portraits_status_and_whether_it_may_be_claimed() -> None:
    assert authoring.portrait_status(None) == "" and authoring.wants_portrait(None)
    assert authoring.portrait_status({"status": "ready"}) == "ready"
    fresh = {"status": "pending", "waiting": True}
    assert authoring.portrait_status(fresh) == "pending" and not authoring.wants_portrait(fresh)
    assert authoring.wants_portrait({"status": "pending", "waiting": False})  # a stale claim is taken again
    spent = {"status": "failed", "attempts": 2, "waiting": False}
    assert authoring.portrait_status(spent) == "" and not authoring.wants_portrait(spent)


def _session() -> dict:
    return {"manifest": {"id": "rpg_one"}, "simulation_state": {
        "ecology": {"bestiary": {"gm:rpg_one:ash-hound": {"met": 1}, "creature:wolf": {"met": 2},
                                 "gm:rpg_one:unseen": {"met": 0}}},
        "campaign_mechanics": {"creatures": {
            "gm:rpg_one:ash-hound": {"name": "Ash Hound", "source": "game_master"},
            "gm:rpg_one:unseen": {"name": "Unseen", "source": "game_master"},
            "creature:wolf": {"name": "Wolf"}}}}}


def test_the_bestiary_claims_a_portrait_for_each_designed_creature_met(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import map_atlas_source

    asked: list[str] = []
    monkeypatch.setattr(authoring, "campaign_portraits", lambda campaign_id: {})
    monkeypatch.setattr(authoring, "request_portrait", lambda **kwargs: asked.append(kwargs["definition_id"]) or True)
    monkeypatch.setattr(map_atlas_source, "campaign_map_inputs", lambda session: ({"art_style": "cyber"}, None))
    found = rpg_bestiary_routes.bestiary_portraits(_session())
    assert asked == ["gm:rpg_one:ash-hound"]  # not the world's wolf, not one never met
    assert found == {"gm:rpg_one:ash-hound": {"status": "pending", "art_style": "cyber", "look": None}}


def test_a_ready_design_is_served_with_its_look_and_not_claimed_again(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import map_atlas_source

    design = authoring.checked_portrait(ANSWER, definition=HOUND, definition_id="gm:rpg_one:ash-hound",
                                        art_style="village")
    monkeypatch.setattr(authoring, "campaign_portraits",
                        lambda campaign_id: {"gm:rpg_one:ash-hound": {"status": "ready", "portrait": design},
                                             "gm:rpg_one:unseen": {"status": "ready", "portrait": {"shapes": []}}})
    monkeypatch.setattr(authoring, "request_portrait", lambda **kwargs: (_ for _ in ()).throw(AssertionError("claimed")))
    monkeypatch.setattr(map_atlas_source, "campaign_map_inputs", lambda session: (None, None))
    found = rpg_bestiary_routes.bestiary_portraits(_session())
    assert found == {"gm:rpg_one:ash-hound": {"status": "ready", "art_style": "village", "look": design["look"]}}


def test_a_design_stored_as_shapes_before_q270_reads_as_none(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import map_atlas_source

    monkeypatch.setattr(authoring, "campaign_portraits", lambda campaign_id: {
        "gm:rpg_one:ash-hound": {"status": "ready", "portrait": {"cells": [4, 4], "shapes": [{"type": "circle"}]}}})
    monkeypatch.setattr(authoring, "request_portrait", lambda **kwargs: (_ for _ in ()).throw(AssertionError("claimed")))
    monkeypatch.setattr(map_atlas_source, "campaign_map_inputs", lambda session: (None, None))
    assert rpg_bestiary_routes.bestiary_portraits(_session()) == {}  # the player view's derived look shows instead

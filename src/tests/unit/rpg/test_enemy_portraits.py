"""A designed creature's portrait (docs/rpg/design/enemies.md 13, Q-201): the model's shapes checked into a drawing four
cells square, what the model is told (words only), and the bestiary's portraits: claimed for the designed creatures
met, never for a world's own or one not met."""
from __future__ import annotations

from app.apps.rpg.edge.api.feature_routes import rpg_bestiary_routes
from app.apps.rpg.genesis.worlds import creature_portrait_authoring as authoring

SHAPES = [{"type": "ellipse", "cx": 2, "cy": 2.4, "rx": 1.4, "ry": 0.8, "fill": "wood.base", "stroke": "wood.line",
           "width": 0.05},
          {"type": "circle", "cx": 3.2, "cy": 1.6, "r": 0.5, "fill": "wood.light"},
          {"type": "circle", "cx": 3.4, "cy": 1.5, "r": 0.08, "fill": "glow"},
          {"type": "line", "x1": 1, "y1": 3, "x2": 1, "y2": 3.8, "stroke": "wood.dark", "width": 0.1},
          {"type": "rect", "x": 9, "y": 1, "w": 1, "h": 1, "fill": "wood.base"},  # outside the box: dropped
          {"type": "circle", "cx": 2, "cy": 2, "r": 1, "fill": "blood"}]  # no such paint: dropped


def test_the_models_shapes_become_a_drawing_four_cells_square() -> None:
    portrait, findings = authoring.checked_portrait({"shapes": SHAPES})
    assert portrait is not None and portrait["cells"] == [4, 4] and len(portrait["shapes"]) == 4
    assert findings == ["portrait.shape4", "portrait.shape5"]
    assert authoring.checked_portrait({"shapes": SHAPES[:2]})[0] is None  # too few shapes to be a portrait


def test_the_model_is_told_the_creatures_words_never_its_numbers() -> None:
    digest = authoring.portrait_digest(definition={"name": "Ash Hound", "description": "A grey hound.", "kind": "beast",
                                                   "archetype": "skirmisher", "tags": ["grey"], "hp": 14, "level": 3,
                                                   "regions": ["region:vale"]}, art_style="village", genre="frontier")
    assert digest["creature"] == {"name": "Ash Hound", "description": "A grey hound.", "kind": "beast",
                                  "archetype": "skirmisher", "group": "", "traits": ["grey"]}
    assert "wood.base" in digest["allowed"]["paints"]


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
    assert found == {"gm:rpg_one:ash-hound": {"status": "pending", "art_style": "cyber", "drawing": None}}


def test_a_ready_portrait_is_served_with_its_drawing_and_not_claimed_again(monkeypatch) -> None:
    from app.apps.rpg.genesis.worlds import map_atlas_source

    drawing = authoring.checked_portrait({"shapes": SHAPES})[0]
    monkeypatch.setattr(authoring, "campaign_portraits",
                        lambda campaign_id: {"gm:rpg_one:ash-hound": {"status": "ready", "portrait": drawing}})
    monkeypatch.setattr(authoring, "request_portrait", lambda **kwargs: (_ for _ in ()).throw(AssertionError("claimed")))
    monkeypatch.setattr(map_atlas_source, "campaign_map_inputs", lambda session: (None, None))
    found = rpg_bestiary_routes.bestiary_portraits(_session())
    assert found == {"gm:rpg_one:ash-hound": {"status": "ready", "art_style": "village", "drawing": drawing}}

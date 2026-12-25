"""What the play screen asks for by name: one act per type (session/turn/structured.py)."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

from app.apps.rpg.rules.outcome import RuleOutcome
from app.apps.rpg.session.turn import run
from app.apps.rpg.session.turn.asked import Act, Asked, noted, Refused
from app.apps.rpg.session.turn.planning import PlannedAction
from app.apps.rpg.session.turn.structured import ACTIONS, answered

ROUTES = Path(__file__).parents[3] / "app/apps/rpg/edge/api"
SETTINGS = PlannedAction(mechanic="settings", ticks=0, reason="settings")


def test_every_action_a_route_sends_has_its_act() -> None:
    sent = {kind for source in ROUTES.rglob("*.py")
            for call in re.findall(r'"turn_kind": "structured_action"[^}]*', source.read_text(encoding="utf-8"))
            for kind in re.findall(r'"type": "(\w+)"', call)}
    assert {"map_travel", "story_arc"} <= sent and sent <= set(ACTIONS), sent - set(ACTIONS)


def test_an_action_there_is_no_act_for_takes_no_turn() -> None:
    ctx = SimpleNamespace(session_id="s", player_input="", trace_id="t")
    refused = run.structured_turn(ctx, {}, {"type": "dance"})
    assert refused["error"] == "rpg_action_unknown" and refused["status_code"] == 400 and refused["ok"] is False
    assert isinstance(answered(Asked({}, {})), Refused)


def test_a_noted_act_takes_no_time_and_a_refused_one_says_why() -> None:
    act = noted("settings", RuleOutcome(changes=[], lines=["Done."]), SETTINGS, slot="1")
    assert isinstance(act, Act) and act.resolution.minutes == 0 and act.resolution.told is False
    assert act.resolution.action_result == {"kind": "settings", "slot": "1", "detail": "Done."}
    refused = noted("settings", RuleOutcome(changes=[], lines=["No", "such thing."], refused=True), SETTINGS)
    assert refused.answer() == {"ok": False, "error": "settings_refused", "status_code": 409, "detail": "No such thing."}

"""Two lists made from the code (docs/rpg/design/life-stories.md, step 1): every way into a plan, and every way to move a
person or hold them somewhere. Each place that writes one has a row that says where it asks who may be touched, or why
it needn't. A new place fails here until it has its row."""
from __future__ import annotations

import ast
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import pytest

RPG = Path(__file__).resolve().parents[3] / "app/apps/rpg"

INTO_A_PLAN = ("TroubleBegan", "UndertakingBegan", "MemberChanged", "StepPlanned", "StepTaken", "WindowOpened",
               "PlanChanged", "HeroPartChanged")
MOVES_OR_HOLDS = ("WhereaboutsChanged", "BeatAdvanced", "GoalAdded", "FactSet", "FactEffectsAdded", "LaterFactSet",
                  "HomeMoved", "WorkChanged", "PersonDelivered", "OtherDoerMoved", "Wed", "PersonFellSick",
                  "OutbreakBegan", "Apprenticed", "StallKept", "CarerSet", "HomeSet", "HomeLost", "CompanionJoined",
                  "CompanionLeft", "OfficeFilled", "MeetingsPlanned", "PersonDied")

# The place, what it writes, the name in its module that asks who may be touched ("" where it needn't), and the reason.
ANY = "a wrong, a quarrel or somebody missing may come to anyone, one with a settled life too"
UNDER_WAY = "a plan that is under way: who is in it was asked when they came in, and is again each day (begun_day)"
HERS = "the hero's own part, not the person's"

PLANS = {
    "rules/crime/others:_wronged": ("TroubleBegan", "", ANY),
    "rules/life_stories/road:_begins": ("TroubleBegan", "may", "day.troubles_day gives it whom an ordinary trouble may fall to"),
    "rules/social/together:_argued_side": ("TroubleBegan", "", ANY),
    "rules/undertakings/choose:choose": ("UndertakingBegan", "never_picked", "and may_live lets the settled have the six"),
    "rules/undertakings/doubts:acting": ("HeroPartChanged", "", HERS),
    "rules/undertakings/kinds/burgle:_with_hero": ("HeroPartChanged", "", HERS),
    "rules/undertakings/kinds/collect:settled": ("TroubleBegan", "", ANY),
    "rules/undertakings/kinds/courtship:_minding": ("TroubleBegan", "", ANY),
    "rules/undertakings/kinds/investigate:settled": ("TroubleBegan", "", ANY),
    "rules/undertakings/kinds/raise_coin:raised": ("StepTaken", "", UNDER_WAY),
    "rules/undertakings/kinds/revenge:at_window": ("PlanChanged", "", UNDER_WAY),
    "rules/undertakings/kinds/search:lost": ("TroubleBegan", "", ANY),
    "rules/undertakings/kinds/venture:raised": ("StepTaken", "", UNDER_WAY),
    "rules/undertakings/leaves:left_day": ("TroubleBegan", "may", "day.left_day gives it both groups"),
    "rules/undertakings/moves:advise": ("PlanChanged", "", UNDER_WAY),
    "rules/undertakings/moves:help_step": ("StepTaken", "", UNDER_WAY),
    "rules/undertakings/moves:hero": ("HeroPartChanged", "", HERS),
    "rules/undertakings/moves:spoil": ("StepTaken", "", UNDER_WAY),
    "rules/undertakings/moves:told": ("HeroPartChanged", "", HERS),
    "rules/undertakings/moves:turn": ("MemberChanged", "", "somebody leaves a plan; nobody comes in"),
    "rules/undertakings/moves:warn": ("PlanChanged", "", UNDER_WAY),
    "rules/undertakings/settled_life:_called_off": ("StepTaken", "", "this is what asks: a step that won't come about"),
    "rules/undertakings/settled_life:begun_day": ("MemberChanged", "settled_lives", "the day's own question"),
    "rules/undertakings/steps:take": ("MemberChanged StepPlanned StepTaken", "settled_lives",
                                      "somebody asked in at a meeting settled long ago is asked about again"),
    "rules/undertakings/troubles:grudge": ("TroubleBegan", "", ANY),
    "rules/undertakings/troubles:ordinary": ("TroubleBegan", "settled", "day.troubles_day gives it both groups"),
    "rules/undertakings/troubles:written": ("TroubleBegan", "", "what an author wrote of them, once, at the launch"),
    "rules/undertakings/window:_missed": ("PlanChanged", "", UNDER_WAY),
    "rules/undertakings/window:settle": ("PlanChanged WindowOpened", "", UNDER_WAY),
}

WORLD = "the world's own doing, or the hero's: not a story's move, and it holds whoever it comes to"
SEATED = "work and homes change only by a plan that isn't among the six, or by the hero"
PARTY = "whoever travels with the hero is under a hold of its own (direction.protected)"
FAMILY = "the hero's own household"

MOVES = {
    "foundation/state/extract:changes_between": ("CompanionJoined CompanionLeft", "", "reads a change off two documents"),
    "rules/arc/acts:check_act": ("FactEffectsAdded", "of_package", "an act"),
    "rules/arc/clock:fold_move": ("FactEffectsAdded", "refused", "a force"),
    "rules/crime/others:_doers_day": ("OtherDoerMoved", "", WORLD),
    "rules/crime/others:_held": ("OtherDoerMoved", "", WORLD),
    "rules/crime/others:_taken": ("OtherDoerMoved", "", WORLD),
    "rules/crime/others_court:findings": ("OtherDoerMoved", "", WORLD),
    "rules/crime/others_court:speak": ("OtherDoerMoved", "", WORLD),
    "rules/crime/wanted:claim": ("PersonDelivered", "", WORLD),
    "rules/crime/wanted:deliver": ("PersonDelivered", "", WORLD),
    "rules/economy/ventures:look": ("WorkChanged", "", SEATED),
    "rules/economy/ventures:opened": ("WorkChanged", "", SEATED),
    "rules/family/acts:apprentice": ("Apprenticed", "", FAMILY),
    "rules/family/acts:hire_carer": ("CarerSet", "", FAMILY),
    "rules/family/acts:keep_home": ("CompanionLeft HomeSet", "", FAMILY),
    "rules/family/acts:set_home": ("HomeSet", "", FAMILY),
    "rules/family/acts:wed": ("Wed", "", FAMILY),
    "rules/family/home:home_lost": ("HomeLost", "", FAMILY),
    "rules/family/home:moved_to": ("HomeSet", "", FAMILY),
    "rules/family/lives:_deaths": ("PersonDied", "excluded", "World lives leaves out who a story or a seat holds"),
    "rules/family/lives:_weddings": ("Wed", "excluded", "as above"),
    "rules/family/news:estates": ("StallKept", "", "an estate that comes to the hero or their kin"),
    "rules/family/scenes:home_rest": ("HomeSet", "", FAMILY),
    "rules/health/outbreaks:begin": ("OutbreakBegan", "", WORLD),
    "rules/health/outbreaks:case": ("PersonFellSick", "", WORLD),
    "rules/intrigue/captives_day:_away": ("CompanionLeft", "", PARTY),
    "rules/intrigue/captives_day:_last_day": ("PersonDied", "", "the day an author wrote for somebody held (Q-992)"),
    "rules/intrigue/free_ways:_fine_paid": ("OtherDoerMoved", "", WORLD),
    "rules/intrigue/freeing:broken_out": ("OtherDoerMoved", "", WORLD),
    "rules/later:_later": ("LaterFactSet", "", "a fact that waits: its effects were asked about when they were written"),
    "rules/later:write": ("FactSet", "", "a fact of the world that comes about moves whom it names (Q-992)"),
    "rules/later_game_master:left_for_its_day": ("LaterFactSet", "", "the game master's facts carry no move"),
    "rules/party/deeds:party_deeds": ("CompanionLeft", "", PARTY),
    "rules/party/join:join_consequences": ("CompanionLeft", "", PARTY),
    "rules/party/join:joined": ("CompanionJoined", "", PARTY),
    "rules/party/join:leave": ("CompanionLeft", "", PARTY),
    "rules/party/pairs:answer": ("CompanionLeft", "", PARTY),
    "rules/party/romance:_bond_tiers": ("CompanionLeft", "", PARTY),
    "rules/party/romance:_ending": ("CompanionLeft", "", PARTY),
    "rules/party/stories:_what_then": ("CompanionLeft", "", PARTY),
    "rules/party/upkeep:party_upkeep": ("CompanionLeft", "", PARTY),
    "rules/places/condition:turned_out": ("WhereaboutsChanged", "", "their own day turned at once, out of a fallen place"),
    "rules/politics/government:act": ("OfficeFilled", "", "a seat gives a settled life; it moves nobody"),
    "rules/politics/succession:fill": ("OfficeFilled", "", "as above"),
    "rules/politics/succession:regencies": ("OfficeFilled", "", "as above"),
    "rules/population:fold_deepen": ("GoalAdded", "", "a goal without steps moves nobody"),
    "rules/powers/wards:given_way": ("FactSet", "", "a ward's own fact, which has no effects"),
    "rules/powers/wards:read": ("FactSet", "", "a fact learned moves whom its author wrote (Q-992)"),
    "rules/powers/wards:told_by": ("FactSet", "", "as above"),
    "rules/quest/director:_checked": ("FactEffectsAdded", "of_package", "a story the game master wrote"),
    "rules/quest/story_package:_check_package": ("FactEffectsAdded", "of_package", "a side quest or a deeper layer"),
    "rules/quest/story_package:checked_opposition": ("GoalAdded", "of_package", "its whole package is asked about"),
    "rules/quest/written:check": ("FactEffectsAdded", "of_package", "a layer written during play"),
    "rules/routines:advance": ("BeatAdvanced", "", "an author's own step for them still moves them (Q-992)"),
    "rules/routines:fold_move": ("BeatAdvanced WhereaboutsChanged", "refused", "the game master"),
    "rules/social/meetings:plan": ("MeetingsPlanned", "", "an hour of their own day"),
    "rules/undertakings/kinds/employment:settled": ("WorkChanged", "", SEATED),
    "rules/undertakings/kinds/relocate:_counter": ("WorkChanged", "never", SEATED),
    "rules/undertakings/kinds/relocate:settled": ("HomeMoved", "", SEATED),
    "session/turn/world_tick:_people": ("WhereaboutsChanged", "", "writes down what routines.whereabouts found"),
    "session/upgrades/family:upgrade_family": ("CompanionLeft", "", "an old campaign's upgrade"),
}


@lru_cache(maxsize=1)
def _sites() -> dict[str, set[str]]:
    """Each place that writes one of these, as ``module:function``, with what it writes."""
    found: dict[str, set[str]] = defaultdict(set)
    asked = {*INTO_A_PLAN, *MOVES_OR_HOLDS}

    def visit(node: ast.AST, module: str, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            inside = function or (child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else "")
            if isinstance(child, ast.Call):
                name = getattr(child.func, "id", "") or getattr(child.func, "attr", "")
                if name in asked:
                    found[f"{module}:{function}"].add(name)
            visit(child, module, inside)

    for path in sorted(RPG.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if any(name in text for name in asked):
            visit(ast.parse(text), path.relative_to(RPG).with_suffix("").as_posix(), "")
    return found


@pytest.mark.parametrize("types, rows", [(INTO_A_PLAN, PLANS), (MOVES_OR_HOLDS, MOVES)], ids=["plans", "moves"])
def test_every_way_has_its_row(types, rows):
    found = {place: " ".join(sorted(written & set(types))) for place, written in _sites().items() if written & set(types)}
    assert found == {place: written for place, (written, _asks, _why) in rows.items()}, (
        "a place that begins a trouble or a plan, or moves or holds a person, is new or gone: say in this table where "
        "it asks who may be touched, or why it needn't (life-stories.md, section 4)")


@pytest.mark.parametrize("place, asks", [(place, asks) for rows in (PLANS, MOVES)
                                         for place, (_written, asks, _why) in rows.items() if asks])
def test_where_a_row_says_it_asks_it_does(place, asks):
    tree = ast.parse((RPG / f"{place.split(':')[0]}.py").read_text(encoding="utf-8"))
    names = {getattr(node, "id", "") or getattr(node, "attr", "") or getattr(node, "arg", "") for node in ast.walk(tree)}
    assert asks in names


def test_a_helper_is_asked_for_by_the_one_question():
    """Every kind that brings another person in picks them by ``people.unasked``."""
    kinds = RPG / "rules/undertakings/kinds"
    asking = {path.stem for path in kinds.glob("*.py") if "unasked(" in path.read_text(encoding="utf-8")}
    recruiting = {path.stem for path in kinds.glob("*.py") if '"recruit"' in path.read_text(encoding="utf-8")}
    assert asking == {"burgle", "fence", "organize", "relocate", "rob", "smuggle"}
    assert recruiting <= asking

"""What of every change of stealth-and-intrigue.md the browser is sent (its section 16, "What the browser is sent"), and
that nobody who sends something to the browser reads what a person knows and keeps back."""
from __future__ import annotations

import re
from pathlib import Path

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.undertakings.view import reported

from .intrigue_examples import intrigue_examples
from .test_crime_reach import SQUARE, TOMAS, _at

RPG = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg"
WHOLE, PART, NEVER = "whole", "part", "never"
SENT = {  # one row per type; two where the change's own content decides
    "guise_made": {WHOLE}, "guise_worn": {WHOLE}, "guise_dropped": {WHOLE}, "hero_hid": {WHOLE}, "hero_found": {WHOLE},
    "overheard": {WHOLE}, "captive_freed": {NEVER},  # of one the hero never heard was held (test_intrigue_held_company.py)
    "captive_led": {WHOLE}, "help_asked": {WHOLE},
    "help_brought": {WHOLE}, "help_spent": {WHOLE}, "hearing_set": {WHOLE}, "hearing_moved": {WHOLE},
    "hearing_closed": {WHOLE}, "lie_found": {WHOLE},
    "captive_told": {WHOLE}, "regard_changed": {PART},
    "captive_taken": {PART},  # without its place, and only of whom the hero saw taken (test_intrigue_unknown_places.py)
    "captors_gone": {NEVER}, "decision_delayed": {NEVER}, "guise_tied": {NEVER}, "guise_looked": {NEVER},
    "taken_for": {NEVER}, "memory_noted": {NEVER}, "kin_news_named": {NEVER},
}
# Who asks what a person remembers of the hero, or how they take them: rules and the line writer, never a view.
KEPT_BACK = {
    "rules/ambient_talk_topics.py", "rules/chatter.py", "rules/crafts/repute.py", "rules/dialogue/plan.py", "rules/intrigue/looks.py",
    "rules/party/deeds.py", "rules/party/join.py", "rules/party/romance.py", "rules/people_memory.py"}


def test_every_change_of_the_plan_is_sent_whole_in_part_or_not_at_all() -> None:
    found: dict[str, set[str]] = {}
    for change, before in intrigue_examples(_at(SQUARE, 10 * 60, (TOMAS,)), TOMAS):
        sent = reported([change], before=before, after=reduce(before, [change])[0])
        found.setdefault(change.type, set()).add(NEVER if not sent else WHOLE if sent == [change] else PART)
    assert found == SENT, "say what the browser is sent of it (section 16)"


def test_a_fight_is_sent_without_the_look_the_watch_wants() -> None:
    doc = _at(SQUARE, 10 * 60, (TOMAS,))
    fight = c.CombatAdvanced(combat_state={"round": 1, "guise": "look:1", "settled_look": {TOMAS: {}}})
    [sent] = reported([fight], before=doc, after=doc)
    assert sent.combat_state == {"round": 1}  # type: ignore[attr-defined]


def test_nothing_the_browser_shows_reads_what_somebody_keeps_back() -> None:
    reads = re.compile(r"\b(?:stance_toward_hero|memories_of|memories_met)\(")
    found = {path.relative_to(RPG).as_posix() for path in RPG.rglob("*.py") if reads.search(path.read_text("utf-8"))}
    assert found == KEPT_BACK, "a view asks esteem.shown_to_hero (section 7)"

"""The chronicle (docs/rpg/design/living-world.md, section 5; build step 4): the selector and its evidence for
``witnessed``, the rows the hero knows, a row cleaned as stored, and the gate that every revision move records its
parent (``record_revision``) and every campaign insert is a named root."""
from __future__ import annotations

import ast
import re
from pathlib import Path

from app.apps.rpg.foundation.persistence.rpg_chronicle_repository import clean_row, record_revision
from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.rules import chronicle

ROOT = Path(__file__).resolve().parents[4]
DAY = 40


def _simulation(**extra) -> dict:
    people = {"npc:ada": {"id": "npc:ada", "name": "Ada", "location_id": "loc:square"},
              "npc:bram": {"id": "npc:bram", "name": "Bram", "location_id": "loc:square"}}
    return {"world_model": {"npcs": people, "locations": {"loc:square": {"name": "the Square",
                                                                          "land": {"settlement": "loc:town"}},
                                                          "loc:town": {"name": "Ashford"}}},
            "environment": {"absolute_minutes": DAY * 1440 + 600}, "family": {}, **extra}


def _word(word_id: str, *, actor: str = "", subjects=(), weight: int = 1, source: str = "world") -> c.WordMade:
    return c.WordMade(word={"id": word_id, "act": "told", "actor": actor, "subjects": list(subjects), "day": DAY,
                            "place": "loc:square", "settlement": "loc:town", "source": source, "base_weight": 1,
                            "text": f"word {word_id}", "transmissions": [{"weight": weight}]})


def test_words_count_at_weight_two_or_when_about_the_hero() -> None:
    sim = _simulation()
    rows = chronicle.select(sim, sim, [_word("w:small"), _word("w:big", weight=2), _word("w:hero", actor="hero")],
                            seen_taken=True)
    assert [row["word_id"] for row in rows] == ["w:big", "w:hero"]
    assert all(row["kind"] == "word" and row["settlement"] == "loc:town" for row in rows)
    assert rows[1]["subjects"] == []  # the hero is never a subject by id


def test_witnessed_is_evidence_never_inference() -> None:
    sim = _simulation()
    deed = _word("deed:1", actor="hero", source="seen")
    heard = _word("w:there", weight=2)
    told = _word("w:far", weight=2)
    there = c.WordHeard(word_id="w:there", band="here", how="there")
    rows = {row["word_id"]: row for row in chronicle.select(sim, sim, [deed, heard, told, there], seen_taken=True)}
    assert rows["deed:1"]["witnessed"] and rows["w:there"]["witnessed"] and not rows["w:far"]["witnessed"]
    # a world tick's own turn took no presence: a "seen" word there is no sight of the hero's
    assert not chronicle.select(sim, sim, [deed], seen_taken=False)[0]["witnessed"]


def test_events_are_rows_with_their_word_id_and_their_own_place_and_day() -> None:
    sim = _simulation()
    died = c.PersonDied(npc_id="npc:ada", place="loc:square", day=DAY - 3, name="Ada")
    rows = chronicle.select(sim, sim, [died, _word("family:died:npc:ada", weight=2)], seen_taken=True)
    assert [(row["kind"], row["act"], row["word_id"], row["day"], row["witnessed"]) for row in rows] == [
        ("death", "died", "family:died:npc:ada", DAY - 3, False)]  # the event's own word is not a second row
    finished = chronicle.select(sim, sim, [c.PersonFinished(npc_id="npc:bram")], seen_taken=True)
    assert finished[0]["act"] == "killed" and finished[0]["witnessed"]  # the hero's own deed


def test_quests_and_stories_are_the_heros_own() -> None:
    sim = _simulation(quest_state={"quests": [{"quest_id": "q:1", "title": "The Lost Ferry"}]})
    rows = chronicle.select(sim, sim, [c.QuestStatusChanged(quest_id="q:1", status="completed"),
                                       c.QuestStatusChanged(quest_id="q:1", status="failed", by_log=True)],
                            seen_taken=True)
    assert [(row["kind"], row["text"], row["witnessed"]) for row in rows] == [
        ("quest", "The Lost Ferry: completed.", True)]


def test_the_hero_knows_what_they_heard_saw_or_did_and_all_once_it_ended() -> None:
    rows = [{"kind": "word", "word_id": "w:1", "witnessed": False}, {"kind": "word", "word_id": "w:2",
                                                                      "witnessed": True},
            {"kind": "quest", "word_id": "", "witnessed": False}, {"kind": "death", "word_id": "w:3",
                                                                   "witnessed": False}]
    assert [row.get("word_id") for row in chronicle.known(rows, {"w:1"}, ended=False)] == ["w:1", "w:2", ""]
    assert len(chronicle.known(rows, set(), ended=True)) == 4


def test_a_row_is_cleaned_as_stored_and_an_unknown_kind_refused() -> None:
    assert clean_row({"kind": "narration", "text": "x"}) is None
    row = clean_row({"kind": "word", "text": "a  b " * 300, "weight": 99, "witnessed": "yes", "day": -4,
                     "subjects": ["npc:b", "npc:a", "npc:a", 7]})
    assert len(row["text"]) == 400 and row["weight"] == 9 and row["witnessed"] is False and row["day"] == 0
    assert row["subjects"] == ["npc:a", "npc:b"]


def test_record_revision_records_only_a_lower_parent() -> None:
    calls = []

    class _Connection:
        def execute(self, sql, params):
            calls.append(params)

    record_revision(_Connection(), "ws", "c", 5, 4)
    record_revision(_Connection(), "ws", "c", 5, 5)
    record_revision(_Connection(), "ws", "c", 0, 0)
    assert calls == [("ws", "c", 5, 4)]


# --- the gate (section 5): a revision never moves without its parent, and every insert is a named root -------------

_UPDATE = re.compile(r"UPDATE\s+omnix_rpg_campaigns\s+SET\s+(.*?)(?:\bWHERE\b|\bRETURNING\b|$)", re.S | re.I)
_SETS_REVISION = re.compile(r"(?<![a-z_])revision\s*=", re.I)
_INSERT = re.compile(r"INSERT\s+INTO\s+omnix_rpg_campaigns\s*\(", re.I)
ROOTS = {  # the four roots: a campaign row inserted with a revision starts a line, with no parent
    ("src/app/apps/rpg/foundation/persistence/rpg_repository.py", "create_campaign"),
    ("src/app/apps/rpg/session/persistence/session_records.py", "_write_session"),
    ("src/app/apps/rpg/declarations.py", "_restore_campaign"),
    ("scripts/seed_benchmark_data.py", "seed"),
}


def _functions(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            text = " ".join(part.value for part in ast.walk(node)
                            if isinstance(part, ast.Constant) and isinstance(part.value, str))
            calls = {getattr(call.func, "id", "") or getattr(call.func, "attr", "")
                     for call in ast.walk(node) if isinstance(call, ast.Call)}
            yield node.name, text, calls


def _python_files():
    for folder in ("src/app", "scripts"):
        yield from (ROOT / folder).rglob("*.py")


def test_every_revision_move_records_its_parent_and_every_insert_is_a_root() -> None:
    moves, inserts = [], []
    for path in _python_files():
        if "omnix_rpg_campaigns" not in path.read_text(encoding="utf-8", errors="ignore"):
            continue
        relative = path.relative_to(ROOT).as_posix()
        for name, text, calls in _functions(path):
            if any(_SETS_REVISION.search(match.group(1)) for match in _UPDATE.finditer(text)):
                moves.append((relative, name, "record_revision" in calls))
            if _INSERT.search(text):
                inserts.append((relative, name))
    assert moves, "the gate found no revision move: its pattern is wrong"
    assert [move for move in moves if not move[2]] == [], "a revision move without record_revision"
    assert {(path, name) for path, name in inserts} <= ROOTS, sorted(set(inserts) - ROOTS)
    assert {("src/app/apps/rpg/foundation/persistence/rpg_repository.py", "commit_turn", True),
            ("src/app/apps/rpg/session/persistence/session_records.py", "_write_session", True),
            ("src/app/apps/rpg/session/persistence/session_records.py", "archive_session_in_postgres", True),
            } <= set(moves)


def test_no_migration_moves_a_revision() -> None:
    for path in (ROOT / "src").rglob("migrations/*.sql"):
        text = path.read_text(encoding="utf-8")
        assert not any(_SETS_REVISION.search(match.group(1)) for match in _UPDATE.finditer(text)), path.name


def test_the_game_masters_digest_is_the_seasons_most_notable_and_the_scenes_at_most_twenty() -> None:
    from app.apps.rpg.narration.game_master.chronicle_digest import DIGEST_MOST, chosen

    sim = _simulation(present_npc_state={"location_id": "loc:square", "present_npc_ids": ["npc:ada"]})
    recent = [{"day": DAY - 1, "weight": weight, "text": f"recent {index}", "subjects": [], "settlement": "loc:far"}
              for index, weight in enumerate([1, 3, 2] * 6)]
    scene = [{"day": 2, "weight": 1, "text": "old, about Ada", "subjects": ["npc:ada"], "settlement": "loc:far"},
             {"day": 1, "weight": 1, "text": "old, in town", "subjects": [], "settlement": "loc:town"},
             {"day": 1, "weight": 1, "text": "old, elsewhere", "subjects": [], "settlement": "loc:far"}]
    digest = chosen(sim, [*recent, *scene])
    texts = [row["text"] for row in digest]
    assert len(digest) <= DIGEST_MOST and "old, elsewhere" not in texts
    assert "old, about Ada" in texts and "old, in town" in texts
    assert sum(1 for text in texts if text.startswith("recent")) == 12  # the twelve most notable of the season
    assert all(set(row) == {"day", "text"} for row in digest)


def test_a_rewind_or_a_restore_makes_no_rows() -> None:
    at_war = _simulation(politics={"wars": {"war:1": {"id": "war:1", "sides": ["p:a", "p:b"]}}})
    restored = c.RevisionRestored(source_revision=9, document={})
    assert chronicle.select(at_war, _simulation(), [restored], seen_taken=True) == []
    assert chronicle.select(_simulation(), _simulation(), [restored, _word("w:big", weight=2)], seen_taken=True) == []


def test_an_offscreen_birth_wedding_or_death_is_not_witnessed_where_the_hero_ends_the_turn() -> None:
    from app.apps.rpg.rules.word.world import family_word

    sim = _simulation(player_state={"location_id": "loc:square"})
    tie = {"id": "kin:ab", "kind": "partner", "state": "wed", "a": "npc:ada", "b": "npc:bram", "since": 1, "wed": DAY}
    sim["family"] = {"ties": {"kin:ab": tie}}
    child = {"id": "person:lives:npc:ada:40", "name": "", "location_id": "loc:square", "born": {"day": DAY}}
    events = [c.PersonDied(npc_id="npc:ada", place="loc:square", day=DAY - 2, name="Ada"),
              c.Wed(tie_id="kin:ab", day=DAY - 3, place="loc:town"),
              c.PersonBorn(person=child, expecting_id="lives:kin:ab:1", ties=[{"id": "kin:p", "kind": "parent", "a": "npc:bram",
                                                "b": child["id"], "since": DAY, "source": "lives"}])]
    word = family_word(sim, events)
    assert not [change for change in word if isinstance(change, c.WordHeard)]
    rows = chronicle.select(sim, sim, [*events, *word], seen_taken=True)
    assert rows and not any(row["witnessed"] for row in rows)

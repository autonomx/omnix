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


def _deed(word_id: str, act: str, *, subjects=(), weight: int = 2, source: str = "seen", **row) -> c.WordMade:
    """A deed's word as its makers write it: no line of its own."""
    from app.apps.rpg.rules.word import records as R
    from app.apps.rpg.rules.word.deeds import DESCRIBED

    made = R.word_row(word_id=word_id, act=act, day=DAY, minute=DAY * 1440, source=source, subjects=subjects,
                      place="loc:square", settlement="loc:town",
                      **{"actor": "hero", "described": DESCRIBED if source != "crime" else "", **row})
    return c.WordMade(word={**made, "transmissions": [{"weight": weight}]})


def test_a_deeds_row_says_what_was_done_and_the_hero_is_the_hero() -> None:
    sim = _simulation(campaign_mechanics={"creatures": {"wolf": {"name": "the Grey Wolf"}}},
                      politics={"polities": {"p:a": {"name": "Ashmark"}}})
    deeds = [_deed("spared:1", "spared", subjects=["npc:ada"]), _deed("fight:2", "defeated", subjects=["wolf", "npc:ada"]),
             _deed("profaned:3", "profaned"), _deed("crime:4", "offence"),
             _deed("office:took_office:p:a:o:hero:40", "took_office", subjects=["p:a"]),
             _deed("office:took_office:p:a:o2:hero:40", "took_office", subjects=["p:a"], source="politics",
                   text="The stranger takes office in Ashmark."),
             _deed("fight:5", "robbed", subjects=["npc:ada"], actor="npc:bram", described="")]
    rows = chronicle.select(sim, sim, deeds, seen_taken=True)
    assert [row["text"] for row in rows] == [
        "The hero spared Ada.", "The hero beat Ada and the Grey Wolf.", "The hero broke what is held sacred.",
        "The hero broke the law.", "The hero took office in Ashmark.", "The hero took office in Ashmark.",
        "Bram robbed Ada."]


def test_a_crime_found_out_is_a_row_naming_no_one_known_once_heard() -> None:
    sim = _simulation()
    rows = chronicle.select(sim, sim, [_deed("crime:1", "robbed", subjects=["npc:ada"], source="crime")],
                            seen_taken=True)
    assert [(row["text"], row["witnessed"]) for row in rows] == [("Someone robbed Ada.", False)]
    assert not chronicle.known(rows, set(), ended=False) and chronicle.known(rows, {"crime:1"}, ended=False)


def test_a_lie_is_no_event_but_its_exposure_is() -> None:
    sim = _simulation()
    rows = chronicle.select(sim, sim, [_deed("tale:defeated:npc:ada", "defeated", subjects=["npc:ada"], true=False,
                                             source="hero"),
                                       _deed("lie:tale:defeated:npc:ada", "lied", subjects=["npc:ada"], source="hero")],
                            seen_taken=True)
    assert [row["text"] for row in rows] == ["The hero lied about Ada."]


def test_rows_stored_before_are_put_right_for_the_page_and_the_digest(monkeypatch) -> None:
    import importlib
    from contextlib import nullcontext
    from types import SimpleNamespace

    from app.apps.rpg.narration.game_master.chronicle_digest import digest
    from app.apps.rpg.session.chronicle_view import chronicle as page

    stored = [{"day": DAY, "weight": 3, "kind": "word", "act": act, "text": text, "subjects": subjects,
               "word_id": word_id, "witnessed": True, "settlement": "loc:town"}
              for word_id, act, text, subjects in (
                  ("spared:1", "spared", "a stranger", ["npc:ada"]),
                  ("tale:defeated:npc:ada", "defeated", "a stranger", ["npc:ada"]),
                  ("claim:death:npc:ada", "finished", "a stranger", ["npc:ada"]),
                  ("office:took_office:p:a:o:hero:40", "took_office", "The stranger takes office in Ashmark.", ["p:a"]),
                  ("w:1", "told", "The mill burned.", []))]
    work = SimpleNamespace(rpg=SimpleNamespace(get_campaign=lambda *_a, **_k: {"revision": 3}),
                           rpg_chronicle=SimpleNamespace(on_line=lambda *_a, **_k: stored))
    monkeypatch.setattr(importlib.import_module("app.persistence.unit_of_work"), "unit_of_work",
                        lambda: nullcontext(work))
    document = {"manifest": {"id": "c"},
                "simulation_state": _simulation(politics={"polities": {"p:a": {"name": "Ashmark"}}})}
    right = ["The hero spared Ada.", "The hero took office in Ashmark.", "The mill burned."]
    assert [row["text"] for season in page("c", document)["seasons"] for row in season["rows"]] == right
    assert [row["text"] for row in digest(document)] == right


def _politics() -> dict:
    return _simulation(politics={"polities": {
        "p:a": {"name": "Ashmark", "seat": "loc:square", "offices": {"o:r": {"kind": "ruler", "title": "reeve",
                                                                            "holder": "npc:ada"}}},
        "p:b": {"name": "Brede", "seat": "loc:square", "offices": {}}}})


def test_an_event_and_its_word_are_one_row_known_once_the_word_is_heard() -> None:
    from app.apps.rpg.rules.word.world import politics_word

    before = _politics()
    sim = _politics()
    war = {"a": "p:a", "b": "p:b", "since": DAY, "state": "on"}
    sim["politics"]["wars"] = {"w:1": war}
    events = [c.OfficeFilled(polity_id="p:a", office_id="o:r", holder="npc:ada", how="election", day=DAY),
              c.PolicyDecided(polity_id="p:a", day=DAY, legitimacy=50, next_sitting=DAY + 7,
                              decision={"issue": "crime", "proposal": "watch_up", "outcome": "passed"}),
              c.WarMoved(polity_id="p:a", day=DAY, wars={"w:1": war})]
    words = [change for change in politics_word(before, sim, events, [], day=DAY) if isinstance(change, c.WordMade)]
    rows = chronicle.select(before, sim, [*events, *words], seen_taken=True)
    assert [(row["act"], row["text"], row["weight"], row["word_id"]) for row in rows] == [
        ("office_filled", "Ada became reeve of Ashmark.", 4, f"office:took_office:p:a:o:r:npc:ada:{DAY}"),
        ("decision", "Ashmark decides on a larger watch.", 3, f"politics:sitting:p:a:{DAY}"),
        ("war", "Ashmark went to war with Brede.", 4, "war:declared:w:1")]
    assert not chronicle.known(rows, set(), ended=False)
    assert [row["act"] for row in chronicle.known(rows, {"war:declared:w:1"}, ended=False)] == ["war"]
    there = c.WordHeard(word_id="war:declared:w:1", band="here", how="there")
    assert [row["witnessed"] for row in chronicle.select(before, sim, [*events, *words, there], seen_taken=True)] == [
        False, False, True]
    # with no word made (a realm with no seat), the event is still a row, known only at the campaign's end
    assert [row["word_id"] for row in chronicle.select(before, sim, events, seen_taken=True)] == ["", "", ""]


def test_a_war_and_a_peace_have_their_own_day_not_the_turns_end() -> None:
    from app.apps.rpg.rules.word.world import politics_word

    before, sim, after = _politics(), _politics(), _politics()
    war = {"a": "p:a", "b": "p:b", "since": DAY - 3, "state": "on"}
    sim["politics"]["wars"] = {"w:1": war}
    after["politics"]["wars"] = {"w:1": {**war, "state": "ended", "ended": DAY - 1}}
    moved = c.WarMoved(polity_id="p:a", day=DAY - 3, wars={"w:1": war})
    words = [change for change in politics_word(before, sim, [moved], [], day=DAY - 3)
             if isinstance(change, c.WordMade)]
    assert words
    assert [(row["act"], row["day"]) for row in chronicle.select(before, sim, [moved, *words], seen_taken=True)] == [
        ("war", DAY - 3)]
    assert [(row["act"], row["day"]) for row in chronicle.select(sim, after, [], seen_taken=True)] == [("peace", DAY - 1)]


def test_an_old_win_told_again_is_no_event_of_the_day_it_is_told() -> None:
    sim = _simulation()
    again = _deed("own:defeated:npc:ada", "defeated", subjects=["npc:ada"], source="hero")
    assert chronicle.select(sim, sim, [again], seen_taken=True) == []
    assert chronicle.as_read(sim, [{"word_id": "own:defeated:npc:ada", "act": "defeated", "text": "a stranger",
                                    "subjects": ["npc:ada"]}]) == []


def test_a_stored_deed_to_a_stranger_since_gone_names_no_id() -> None:
    row = {"word_id": "gave:card:1:40", "act": "gave", "text": "a stranger", "subjects": ["card:1"]}
    assert chronicle.as_read(_simulation(), [row])[0]["text"] == "The hero gave a gift to someone."


def test_the_game_master_is_not_told_who_did_what_no_one_has_named_the_hero_for() -> None:
    def rows(named: bool | None) -> list[str]:
        sent = [] if named is None else [{"kind": "release", "named": named, "weight": 2}]
        ids = ("crime:1", "death:npc:bram", "fight:1")
        sim = _simulation(word={"words": {word_id: {"id": word_id, "actor": "hero", "transmissions": sent}
                                          for word_id in ids}})
        stored = [{"word_id": "crime:1", "act": "robbed", "text": "The hero robbed Ada.", "subjects": ["npc:ada"]},
                  {"word_id": "death:npc:bram", "act": "killed", "text": "Bram was killed by the hero.",
                   "subjects": ["npc:bram"]},
                  {"word_id": "fight:1", "act": "defeated", "text": "The hero beat Ada.", "subjects": ["npc:ada"]}]
        return [row["text"] for row in chronicle.as_the_world_knows(sim, stored)]

    unnamed = ["Someone robbed Ada.", "Bram was killed.", "The hero beat Ada."]
    assert rows(None) == rows(False) == unnamed
    assert rows(True) == ["The hero robbed Ada.", "Bram was killed by the hero.", "The hero beat Ada."]


def test_a_sitting_with_nothing_before_it_and_a_regency_make_no_rows() -> None:
    sim = _politics()
    quiet = [c.PolicyDecided(polity_id="p:a", day=DAY, legitimacy=50, next_sitting=DAY + 7,
                             decision={"issue": "", "outcome": "nothing pressed"}),
             c.OfficeFilled(polity_id="p:a", office_id="o:r", holder="npc:ada", how="regent", day=DAY, regent="npc:bram"),
             c.OfficeFilled(polity_id="p:a", office_id="o:r", holder="npc:ada", how="came_of_age", day=DAY)]
    assert chronicle.select(sim, sim, quiet, seen_taken=True) == []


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


_LINE = re.compile(r"INSERT\s+INTO\s+omnix_rpg_chronicle_lines\b")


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
                moves.append((relative, name, "record_revision" in calls or bool(_LINE.search(text))))
            if _INSERT.search(text):
                inserts.append((relative, name))
    assert moves, "the gate found no revision move: its pattern is wrong"
    assert [move for move in moves if not move[2]] == [], "a revision move without record_revision"
    assert {(path, name) for path, name in inserts} <= ROOTS, sorted(set(inserts) - ROOTS)
    assert {("src/app/apps/rpg/foundation/persistence/turn_commit_write.py", "turn_write", True),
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

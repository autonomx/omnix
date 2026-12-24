"""Version 78 of a saved game (docs/rpg/design/life-stories-next.md, section 7): the stories of an older one get the
thing they are about, and what their turning points mean for it."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import events
from app.apps.rpg.session.upgrades.life_stories import upgrade_life_stories
from tests.unit.rpg.test_life_stories_record import (  # noqa: F401 (the fixture is the module's own)
    ELARA, OWES, TOMAS, WISH, Lives, _everybody_reached, _following, _heard, _left, _said_over, _trouble, _wishing)
from tests.unit.rpg.test_undertakings_law import _apply

NEW = ("concern", "ids")
OF_AN_EVENT = ("means", "needs", "fact", "left", "clear")
LEFT = "trouble:4:after"


def _plainer(event: dict) -> dict:
    out = {key: value for key, value in event.items() if key not in OF_AN_EVENT}
    return {**out, "parts": [_plainer(one) for one in event["parts"]]} if "parts" in event else out


def _older(lives: Lives, *more: dict) -> dict:
    """The campaign as version 73 kept it: no concern, no meanings, and everything that had to do with the person."""
    book = copy.deepcopy(lives.book)
    for story in [book[B.OPEN], *book[B.ASIDE], *book[B.OVER]]:
        if not story:
            continue
        for key in NEW:
            story.pop(key, None)
        story["opened"].pop("now", None)
        story |= {"base": story["opened"]["id"], "people": [TOMAS, ELARA], "troubles": {OWES: True}}
        story["opened"]["around"] = [OWES]
        for row in [*story.get("chapters", []), *([story["last"]] if story.get("last") else [])]:
            row.pop("about", None)
            row.pop("now", None)
            row["told"] = [_plainer(one) for one in row["told"]]
            row |= {"title": f"Chapter {row['n']}", "text": "As it was written."}
        story["events"] = [*map(_plainer, story.get("events", [])), *more]
    document = copy.deepcopy(lives.document)
    document["simulation_state"]["life_stories"] = book
    return document


def _another(of: str = "trouble:9:other") -> dict:
    """News of theirs that has nothing to do with the story, which version 73 kept for its next chapter."""
    return {"id": f"trouble_new:{of}:short:4", "kind": events.NEW, "how": "short", "day": 4, "of": of, "who": [TOMAS],
            "ids": [of], "cause": {}, "hero": {}, "what": "short", "learned": {"day": 4, "how": "told"}}


def _open(document: dict) -> dict:
    return document["simulation_state"]["life_stories"][B.OPEN]


def test_a_story_gets_the_trouble_it_opened_on_and_loses_what_is_not_about_it() -> None:
    old = _older(_following(), _another())
    text = [(row["title"], row["text"]) for row in _open(old)["chapters"]]
    new = upgrade_life_stories(copy.deepcopy(old))
    story = _open(new)
    assert story["concern"]["id"] == OWES and story["ids"] == [OWES]
    assert not story["events"]
    assert [(row["title"], row["text"]) for row in story["chapters"]] == text
    assert story["chapters"][0]["about"]["id"] == OWES
    assert not {"base", "people", "troubles"} & set(story) and "around" not in story["opened"]
    assert upgrade_life_stories(copy.deepcopy(new)) == new


def test_one_whose_trouble_has_left_another_is_about_that_one_now_and_does_not_end() -> None:
    lives = _following()
    lives.turn(c.TroubleSettled(trouble_id=OWES, how="paid", day=4), _left(), _said_over(on=4), on=4)
    new = upgrade_life_stories(_older(lives))
    story = _open(new)
    assert story["concern"]["id"] == LEFT and story["ids"] == [OWES, LEFT]
    lives.document, lives.book = new, B.part_of(new["simulation_state"]["life_stories"])
    lives.turn(on=9)
    assert lives.open.get("id") == story["id"] and not lives.open.get("end")


def test_news_no_chapter_has_told_gets_what_it_means_and_ends_the_story_as_it_would_have() -> None:
    lives = _following()
    over = {"id": f"trouble_over:{OWES}:paid:4", "kind": events.OVER, "how": "paid", "day": 4, "of": OWES, "who": [TOMAS],
            "ids": [OWES], "cause": {}, "hero": {}, "what": "owes", "learned": {"day": 4, "how": "told"}}
    lives.document = _apply_quietly(lives, c.TroubleSettled(trouble_id=OWES, how="paid", day=4))
    new = upgrade_life_stories(_older(lives, over, _another()))
    kept = _open(new)["events"]
    assert [(one["id"], one["means"]) for one in kept] == [(over["id"], "ends")]


def test_a_story_about_a_wish_keeps_the_wish() -> None:
    new = upgrade_life_stories(_older(_wishing(), _another()))
    story = _open(new)
    assert story["concern"]["id"] == WISH and not story["events"]
    assert story["chapters"][0]["about"]["what"] == "wish"


def test_lessons_under_way_get_where_the_two_live(monkeypatch) -> None:
    from app.apps.rpg.rules.undertakings import bent
    from tests.unit.rpg.test_aspirations_further import GROVE, SQUARE, _travelled, _two_towns
    from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, ORIK, _character
    from tests.unit.rpg.test_undertakings_law import _sim

    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    document, lesson, _ = _travelled(_two_towns())
    _sim(document)["aspirations"]["lessons"][lesson["id"]].pop("homes")
    new = upgrade_life_stories(copy.deepcopy(document))
    assert _sim(new)["aspirations"]["lessons"][lesson["id"]]["homes"] == {ORIK: GROVE, BRINDLE: SQUARE}
    assert upgrade_life_stories(copy.deepcopy(new)) == new


def test_an_older_lesson_ends_when_its_teacher_had_already_moved(monkeypatch) -> None:
    from app.apps.rpg.foundation.state.changes import HomeMoved
    from app.apps.rpg.rules.aspirations.lessons import held_at
    from app.apps.rpg.rules.undertakings import bent
    from tests.unit.rpg.test_aspirations_further import GROVE, SQUARE, _travelled, _two_towns
    from tests.unit.rpg.test_aspirations_getting_there import BRINDLE, ORIK, _character
    from tests.unit.rpg.test_undertakings_law import _sim

    monkeypatch.setattr(bent, "character_of", _character(warmth=4))
    document, lesson, _ = _travelled(_two_towns())
    row = _sim(document)["aspirations"]["lessons"][lesson["id"]]
    for key in ("homes", "way", "to"):  # as an older game has it: in one town, the one it is held in
        row.pop(key, None)
    town, before = (GROVE, SQUARE) if row["teacher"] == ORIK else (SQUARE, GROVE)
    moved = _apply(document, [HomeMoved(npc_id=row["pupil"], settlement=town, from_settlement=before, day=1)])
    gone = _apply(moved, [HomeMoved(npc_id=row["teacher"], settlement=before, from_settlement=town, day=1)])
    homes = lambda new: _sim(new)["aspirations"]["lessons"][lesson["id"]]["homes"]  # noqa: E731
    assert homes(upgrade_life_stories(copy.deepcopy(moved))) == {ORIK: town, BRINDLE: town}
    new = upgrade_life_stories(copy.deepcopy(gone))
    assert homes(new) == {ORIK: town, BRINDLE: town}
    assert row["teacher"] not in held_at(_sim(new), 5 * 1440 + row["hour"] * 60 + 5)


def test_a_game_with_no_stories_is_left_as_it_is() -> None:
    document = Lives(_trouble(), _heard()).document
    assert upgrade_life_stories(copy.deepcopy(document)) == document


def _apply_quietly(lives: Lives, change) -> dict:
    lives.document["simulation_state"]["environment"]["absolute_minutes"] = 4 * 1440 + 600
    return _apply(lives.document, [change])


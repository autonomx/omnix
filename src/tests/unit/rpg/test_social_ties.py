"""Ties (docs/rpg/design/social-life.md, section 3, build step 1): how two people know each other and how warmly, the
row written only when something moved it, fading, caps, the manner talk is told, and nothing of it reported."""
from __future__ import annotations

import copy

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import social_book as B
from app.apps.rpg.rules import acquaintance
from app.apps.rpg.rules.social import day as social_day
from app.apps.rpg.rules.social import ties
from tests.unit.rpg.test_undertakings_law import ELARA, ORIK, TOMAS, _apply, _document, _sim

DAY = 1440


def _people(document: dict) -> list[str]:
    return sorted(document["simulation_state"]["world_model"]["npcs"])


def _write(document: dict, npc: str, **fields) -> dict:
    out = copy.deepcopy(document)
    out["simulation_state"]["world_model"]["npcs"][npc].update(fields)
    return out


def test_where_nothing_moved_it_warmth_starts_mild_by_seed_and_bent_and_the_same_every_time() -> None:
    document = _document()
    people = _people(document)
    starts = {(one, other): ties.start(_sim(document), one, other) for one in people for other in people if one != other}
    assert set(starts.values()) <= {-1, 0, 1} and len(set(starts.values())) > 1
    assert starts == {pair: ties.start(_sim(document), *pair) for pair in starts}
    assert ties.rows(_sim(document)) == {}  # nothing is stored for any of it


def test_an_author_writes_their_own_side_and_a_written_line_without_a_number_never_starts_cool() -> None:
    document = _write(_document(), ELARA, ties=[{"with": TOMAS, "how": ["work"], "warmth": 3},
                                                {"with": "npc:nobody", "warmth": -3}],
                      relationships={ORIK: "an old friend"})
    assert ties.warmth(_sim(document), ELARA, TOMAS) == 3
    assert ties.warmth(_sim(document), TOMAS, ELARA) >= 0  # the other side, written above 0
    assert ties.start(_sim(document), ELARA, ORIK) >= 0  # scenario 11
    assert "npc:nobody" not in ties.authored(_sim(document), ELARA)
    assert "work" in ties.how(_sim(document), ELARA, TOMAS)
    assert acquaintance.knows(_sim(document), TOMAS, ELARA) == acquaintance.NAME


def test_a_side_moves_once_a_week_by_itself_and_the_row_goes_when_both_are_back_where_they_started() -> None:
    document = _document()
    began = ties.start(_sim(document), ELARA, TOMAS)
    [up] = ties.moved(_sim(document), ELARA, TOMAS, 1, "got_on", 10)
    moved = _apply(document, [up])
    assert ties.warmth(_sim(moved), ELARA, TOMAS) == min(3, began + 1)
    assert ties.warmth(_sim(moved), TOMAS, ELARA) == ties.start(_sim(document), TOMAS, ELARA)  # the other side apart
    assert ties.moved(_sim(moved), ELARA, TOMAS, 1, "got_on", 13) == []  # once a week
    [back] = ties.moved(_sim(moved), ELARA, TOMAS, -1, "argued", 17)
    assert ties.rows(_sim(_apply(moved, [back]))) == {}  # back where it started, nothing kept: no row


def test_a_kept_word_stays_in_the_row_and_goes_after_a_year_with_nothing_between_them() -> None:
    document = _document()
    [word] = ties.kept_word(_sim(document), ELARA, ORIK, "business", 5)
    kept = _apply(document, [word])
    assert "business" in ties.how(_sim(kept), ELARA, ORIK)
    assert ties.kept_word(_sim(kept), ELARA, ORIK, "business", 6) == []
    gone = _apply(kept, ties.faded(_sim(kept), 5 + ties.KEPT_FADE_DAYS))
    assert ties.rows(_sim(gone)) == {}


def test_warmth_not_renewed_fades_a_step_back_toward_its_start_after_sixty_days() -> None:
    document = _document()
    began = ties.start(_sim(document), ELARA, TOMAS)
    warm = _apply(document, ties.moved(_sim(document), ELARA, TOMAS, 0, "helped", 3, to=3))
    assert ties.faded(_sim(warm), 3 + ties.FADE_DAYS - 1) == []
    [step] = ties.faded(_sim(warm), 3 + ties.FADE_DAYS)
    assert (step.warmth, step.why) == (2, "faded") and began < 2
    assert ties.faded(_sim(_apply(warm, [step])), 3 + ties.FADE_DAYS + 1) == []  # a step, then sixty days more


def test_with_no_room_a_mild_change_is_not_written_and_a_quarrel_takes_the_place_of_the_mildest_row() -> None:
    document = _document()
    people = [npc for npc in _people(document) if npc != ELARA][:B.PERSON_TIES_MOST + 1]
    for index, other in enumerate(people[:B.PERSON_TIES_MOST]):
        document = _apply(document, ties.moved(_sim(document), ELARA, other, 0, "helped", 1,
                                               to=3 if index else ties.start(_sim(document), ELARA, other) + 1))
    assert len(B.rows_of(ties.rows(_sim(document)), ELARA)) == B.PERSON_TIES_MOST
    ninth = people[B.PERSON_TIES_MOST]
    assert ties.moved(_sim(document), ELARA, ninth, 1, "got_on", 20) == []  # a mild change, no room: not written
    [quarrel] = ties.moved(_sim(document), ELARA, ninth, 0, "argued", 20, to=-2, quarrel=True)
    assert quarrel.replaces == B.key(ELARA, people[0])  # the mildest gives way (scenario 27)
    after = _apply(document, [quarrel])
    assert ties.warmth(_sim(after), ELARA, ninth) == -2


def test_talk_is_told_their_manner_as_anyone_could_see_it_never_why() -> None:
    from app.apps.rpg.rules.chatter import to_each_other

    document = _document()
    cold = _apply(document, [*ties.moved(_sim(document), ELARA, ORIK, 0, "argued", 2, to=-2, quarrel=True),
                             *ties.moved(_sim(document), ORIK, ELARA, 0, "argued", 2, to=-1)])
    assert ties.manner(_sim(cold), ELARA, ORIK) == "stiff with each other"
    said = to_each_other(_sim(cold), ELARA, ORIK, lambda text: text, minor=False)
    assert "stiff with each other" in said and "argued" not in said
    warm = _apply(document, [*ties.moved(_sim(document), ELARA, ORIK, 0, "got_on", 2, to=2),
                             *ties.moved(_sim(document), ORIK, ELARA, 0, "got_on", 2, to=1)])
    assert ties.manner(_sim(warm), ELARA, ORIK) == "easy with each other"


def test_a_moved_tie_is_never_reported_and_off_moves_nothing() -> None:
    from app.apps.rpg.rules.undertakings import view

    document = _document()
    moved = ties.moved(_sim(document), ELARA, TOMAS, 0, "helped", 3, to=3)
    assert view.reported(moved, before=document, after=_apply(document, moved)) == []
    warm = _apply(document, moved)
    off = copy.deepcopy(warm)
    off["simulation_state"].setdefault("campaign_rules", {}).setdefault("settings", {})["social"] = "off"
    assert social_day.ended(_sim(off), 3 + ties.FADE_DAYS) == []
    assert social_day.ended(_sim(warm), 3 + ties.FADE_DAYS) != []


def test_a_tie_is_refused_for_anyone_not_of_the_world() -> None:
    import pytest

    from app.apps.rpg.foundation.state.reducer import ChangeRejected, reduce

    with pytest.raises(ChangeRejected):
        reduce(_document(), [c.TieMoved(npc_id=ELARA, other_id="npc:nobody", warmth=1, day=1)])


def test_version_65_gives_an_old_campaign_an_empty_social_part() -> None:
    from app.apps.rpg.session.upgrades.empty_parts import EMPTY_PARTS

    document = _document()
    document["simulation_state"].pop("social", None)
    assert EMPTY_PARTS[65](document)["simulation_state"]["social"] == {}
    assert EMPTY_PARTS[65](document)["simulation_state"]["social"] == {}  # idempotent

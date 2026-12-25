"""Word of a guise (stealth-and-intrigue.md, section 9), on the small world of the word tests: what somebody else did
goes round as somebody else's, and becomes the hero's where the two are tied."""
from __future__ import annotations

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.rules.intrigue import fame as F, state as S
from app.apps.rpg.rules.undertakings.view import _of_words_known
from app.apps.rpg.rules.word import deeds as Deeds
from app.apps.rpg.rules.word import records as R
from app.apps.rpg.rules.word import reputation as Rep
from app.apps.rpg.foundation.state import word_book as W
from app.apps.rpg.rules.word import tales as Tales
from app.apps.rpg.rules.word import telling as Tl

from .test_word import NOW, _document, _made, _seen, _sim

HOOD = "look:covered:hood"
PORTER = "look:dressed:porter"
SMITH = "npc:smith"
REEVE = "npc:reeve"


def _wearing(document: dict, look: str = HOOD, *, name: str = "", words: str = "a stranger in a hood", **seen: str) -> dict:
    """The hero in ``look``, taken for somebody else (or known) by the two people of Millbrook."""
    kind = look.split(":")[1]
    who = {SMITH: seen.get("smith", B.FOOLED), REEVE: seen.get("reeve", B.FOOLED)}
    return reduce(document, [
        c.GuiseMade(look=look, kind=kind, words=words, passes_for=[], items=["hood"], hold="strong", day=NOW, minute=1),
        c.GuiseWorn(look=look, name="", hold="strong", minute=1),
        *(c.GuiseLooked(npc_id=npc, look=look, seen=how, day=NOW, name=name) for npc, how in who.items()),
        *(c.TakenFor(npc_id=npc, look=look, name=name, day=NOW, settlement="millbrook")
          for npc, how in who.items() if name and how == B.FOOLED)])[0]


def _fight(document: dict, *awake: str, key: int = 5) -> tuple[dict, dict]:
    """The Red Hand beaten in the square; the document with its word, and the word."""
    fight = c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated", "participants": {
        "npc:red": {"side": "enemy", "kind": "person", "npc_id": "npc:red", "hp": 0}}})
    changes, _ = Deeds.deeds(_sim(document), [fight], seen=_seen(*awake), revision=key)
    document = reduce(document, changes)[0]
    return document, W.word(_sim(document), f"fight:{key}")


def _fame(document: dict, whose: object = None) -> int:
    return Rep.reputation(_sim(document), "millbrook", NOW, whose)["fame"]


def test_what_a_masked_stranger_does_is_nobody_s_name_and_moves_nothing_of_the_hero_s() -> None:
    document, row = _fight(_wearing(_document()), SMITH, REEVE)
    assert row["guise"] == {"look": HOOD, "name": ""} and row["described"] == "a stranger in a hood"
    told = Tl.telling(row, "millbrook", NOW)
    assert told["named"] is False and _fame(document) == 0
    text = Tl.line(_sim(document), row, told, settlement="millbrook", day=NOW)
    assert text.lower().startswith("a stranger in a hood") and "Asha" not in text
    assert Rep.reputation(_sim(document), "millbrook", NOW)["traits"] == []


def test_a_guise_with_a_name_becomes_known_by_it_and_only_those_it_fools_go_by_that() -> None:
    document, row = _fight(_wearing(_document(), PORTER, name="Tam", words="a porter"), SMITH, REEVE)
    assert row["guise"]["name"] == "Tam" and Tl.telling(row, "millbrook", NOW)["named"] is True
    sim = _sim(document)
    assert "Tam" in Tl.line(sim, row, Tl.telling(row, "millbrook", NOW), settlement="millbrook", day=NOW)
    whose = F.met(sim, SMITH)
    assert whose is not None and _fame(document, whose) > 0 == _fame(document)
    known = _sim(_wearing(document, PORTER, name="Tam", words="a porter", smith=B.KNOWS))
    assert F.met(known, SMITH) is None and F.met(known, REEVE) is not None


def _rescued(document: dict) -> tuple[dict, dict]:
    free = c.CaptiveFreed(npc_id=SMITH, how="secret", place_id="", since=1)
    changes, _ = Deeds.deeds(_sim(document), [free], seen=_seen(SMITH))
    document = reduce(document, changes)[0]
    return document, W.word(_sim(document), f"rescued:{SMITH}:{NOW}")


def test_a_rescue_is_told_by_the_one_freed_and_never_moves_to_the_hero_later() -> None:
    document, row = _rescued(_document())
    assert row["act"] == "rescued" and "guise" not in row
    assert F.hers_since(_sim(document), row, "millbrook", NOW) == 0
    document, row = _rescued(_wearing(_document()))
    assert row["guise"]["look"] == HOOD and _fame(document) == 0
    tied = reduce(document, [c.GuiseTied(look=HOOD, to="millbrook", how="claim", day=NOW)])[0]
    assert F.hers_since(_sim(tied), row, "millbrook", NOW) is None  # good done as somebody else stays theirs (Q-912)
    document, row = _rescued(_wearing(_document(), smith=B.KNOWS))
    assert "guise" not in row  # they say whom they know
    text = Tl.line(_sim(tied), W.word(_sim(tied), f"rescued:{SMITH}:{NOW}"), Tl.telling(row, "millbrook", NOW),
                   settlement="millbrook", day=NOW)
    assert " freed " in text


def test_the_same_deed_with_a_bare_face_is_the_hero_s() -> None:
    document, row = _fight(_document(), SMITH, REEVE)
    assert "guise" not in row and Tl.telling(row, "millbrook", NOW)["band"] == "here"


def test_the_name_is_what_most_witnesses_knew_the_lower_on_a_tie() -> None:
    document = _wearing(_document(), PORTER, words="a porter")
    for npc, name in ((SMITH, "Wat"), (REEVE, "Tam")):
        document = reduce(document, [c.TakenFor(npc_id=npc, look=PORTER, name=name, day=NOW, settlement="millbrook"),
                                     c.GuiseLooked(npc_id=npc, look=PORTER, seen=B.FOOLED, name=name, day=NOW)])[0]
    assert F.as_seen_doing(_sim(document), [SMITH, REEVE, "npc:miller"]) == {"look": PORTER, "name": "Tam"}
    assert F.as_seen_doing(_sim(document), [SMITH]) == {"look": PORTER, "name": "Wat"}


def test_somebody_who_knows_and_says_so_puts_the_hero_s_name_to_it() -> None:
    document, _ = _fight(_wearing(_document(), smith=B.KNOWS), SMITH, REEVE)
    assert "millbrook" in S.guise(_sim(document), HOOD)["tied"]
    assert _fame(document) > 0


def test_that_was_me_ties_the_coat_and_a_claimed_deed_is_the_hero_s() -> None:
    document, row = _fight(_wearing(_document()), SMITH, REEVE)
    assert f"word:claim:{row['id']}" not in {act for act, _ in Tales.choices(_sim(document))}  # from the same mask
    document = reduce(document, [c.GuiseDropped(look=HOOD, reason="taken_off")])[0]
    told = Tales.act(_sim(document), f"word:claim:{row['id']}", turn_key="1", day=NOW)
    assert not told.refused and [change.look for change in told.changes if isinstance(change, c.GuiseTied)] == [HOOD]
    after = reduce(document, told.changes)[0]
    assert _fame(after) > 0
    assert Tl.telling(W.word(_sim(after), row["id"]), "millbrook", NOW)["named"]


def test_a_tale_told_in_a_mask_is_the_mask_s() -> None:
    document = _wearing(_document(), PORTER, name="Tam", words="a porter")
    row = Tales._as_told(_sim(document), R.word_row(word_id="tale:t", act="defeated", day=NOW, minute=0, source="hero",
                                                    actor=W.HERO, subjects=["wolf"], true=False), "millbrook")
    assert row["guise"] == {"look": PORTER, "name": "Tam"} and Tales._names(row)
    document = reduce(document, [R.made(row)])[0]
    lie = [change for change in R.expose(_sim(document), "tale:t", "millbrook", NOW) if isinstance(change, c.WordMade)]
    assert lie and lie[0].word["guise"]["name"] == "Tam"  # the liar found out is Tam


def test_the_browser_is_not_told_whom_the_witnesses_took_the_hero_for() -> None:
    document = _wearing(_document())
    fight = c.CombatAdvanced(combat_state={"active": False, "ended_reason": "enemy_side_defeated", "participants": {
        "npc:red": {"side": "enemy", "kind": "person", "npc_id": "npc:red", "hp": 0}}})
    changes, _ = Deeds.deeds(_sim(document), [fight], seen=_seen(SMITH), revision=5)
    made = next(iter(_made(changes).values()))
    assert "guise" in made.word
    kept = _of_words_known(made, set())
    assert kept is not None and "guise" not in kept.word

"""A fact whose author gave it no topics can still be asked for (``rules/dialogue/matters.py``)."""
from __future__ import annotations

from app.apps.rpg.rules.dialogue.matters import KEPT, about_of, kept_named
from app.apps.rpg.rules.dialogue.plan import speaker_topics
from app.apps.rpg.rules.intent.reading import IntentCandidate, ReadingSlots, SceneEntity
from app.apps.rpg.session.turn.intent_quests import with_matters

WARDEN = "npc:warden"
CART = {"fact_id": "seen", "shares": "freely", "text": "The reserve cart weighs less than its manifest claims."}
BRIBES = {"fact_id": "bribes", "shares": "when_trusted", "trust_needed": 50, "topics": [],
          "text": "He quietly takes bribes from pilgrims at the Lower Gate, and pays the wardens from them."}
TOLD = {"fact_id": "told", "shares": "when_trusted", "topics": ["the bell", "the drowned"], "text": "He rang the bell."}


def _simulation() -> dict:
    return {"world_model": {
        "npcs": {WARDEN: {"npc_id": WARDEN, "name": "Dall", "location_id": "loc:gate"}},
        "locations": {"loc:gate": {"name": "The Lower Gate"}},
        "knowledge": [{"npc_id": WARDEN, "facts": [CART, BRIBES, TOLD]}]}}


def test_a_fact_with_no_topics_is_offered_by_its_words_only_when_told_freely() -> None:
    offered = dict(speaker_topics(_simulation(), WARDEN))
    assert offered["seen"] == CART["text"] and offered["told"] == "the bell, the drowned"
    assert offered["bribes"] == KEPT and "bribes" not in str(sorted(offered.values()))
    assert about_of({**CART, "text": "word " * 100}).endswith("word...")


def test_a_kept_fact_is_found_by_its_own_words_in_the_line() -> None:
    simulation = _simulation()
    assert kept_named(simulation, WARDEN, "Do the pilgrims give you bribes, Dall?") == ("bribes",)
    # The place, or one word of it, is no matter named, and what has topics is asked for by them.
    assert not kept_named(simulation, WARDEN, "What do the wardens do at the lower gate?")
    assert not kept_named(simulation, WARDEN, "Who rang the bell?")


def test_the_reading_takes_a_kept_matter_only_where_it_named_none_of_theirs() -> None:
    warden = SceneEntity(WARDEN, "person", ("Dall",), here=True, topics=tuple(speaker_topics(_simulation(), WARDEN)))
    asked = IntentCandidate(family="talk", target_id=WARDEN, asks=True)
    assert with_matters(asked, warden, "Pilgrims and bribes?", kept=("bribes",)).slots.topics == ("bribes",)
    named = IntentCandidate(family="talk", target_id=WARDEN, slots=ReadingSlots(topics=("seen",)))
    assert with_matters(named, warden, "Pilgrims and bribes?", kept=("bribes",)) is named


def test_a_steps_line_that_the_answer_already_said_is_not_told_again() -> None:
    """The Hollowmere playthrough: Ysolde said how the gang's pay is counted, and the same sentence stood below."""
    from app.apps.rpg.session.turn.consequences import _not_said

    scene = ('Ysolde scrapes the chalk from her thumb. "The Pit pays its gang-bosses more when a gang makes its count, '
             'and that count lives in the pay-book, not on the rope."')
    told = ("Ysolde rubs the chalk from her thumb and says the Pit pays its shift-bosses more when a gang makes its "
            "count, and that the count lives in the pay-book, not on the rope.")
    news = "Marit Teague arrives and hands you the lantern your mother left behind at the ferry."
    assert _not_said([told, news, "Ysolde nods."], scene) == [news, "Ysolde nods."]


def test_a_step_that_gets_out_what_somebody_kept_gives_it_to_their_line() -> None:
    """The Hollowmere playthrough: "Read Hesk's testimony of the marrow that healed him" was done on the line in which
    he said that he would not write of it: the plan held nothing of it, being his secret."""
    from app.apps.rpg.rules.dialogue.plan import build_plan

    asks = "Win Dall's confession of the bribes he takes from pilgrims"
    step = {"id": "s1", "summary": asks, "all_of": [{"talk": WARDEN, "about": [asks]}]}
    simulation = _simulation() | {"quest_state": {"quests": [{"quest_id": "q", "status": "active", "title": "The Gate",
                                                              "steps": [step, {"id": "s2", "summary": "Leave", "all_of": [{"reach": "x"}]}]}]}}
    simulation["world_model"]["npcs"][WARDEN]["secrets"] = [BRIBES["text"]]

    def plan(doing: str):
        return build_plan(simulation, speaker_id=WARDEN, text="Speak the truth of it.", topics=(), step=doing)

    done = plan("q|s1|0")
    assert done.settled_now and done.reveals == (BRIBES["text"],) and done.revealed_ids == ("bribes",)
    assert BRIBES["text"] not in done.secrets
    kept = plan("")
    assert not kept.settled_now and not kept.reveals and BRIBES["text"] in kept.secrets
    # A step that asks nothing of the kind of them leaves what they keep where it is.
    step["summary"] = "Tell Dall what the pilgrims say of bribes"
    assert not plan("q|s1|0").reveals

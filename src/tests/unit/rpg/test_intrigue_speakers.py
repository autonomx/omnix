"""What a speaker's writer is told of a hero they take for somebody else, field by field (stealth-and-intrigue.md,
section 18), and that nothing written for the player reaches them."""
from __future__ import annotations

import ast
import re
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from app.apps.rpg.foundation.state import changes as c
from app.apps.rpg.foundation.state import intrigue_book as B
from app.apps.rpg.foundation.state.reducer import reduce
from app.apps.rpg.foundation.state.witnesses import TOLD_GUISE, WITNESSED, without
from app.apps.rpg.rules import ambient_talk
from app.apps.rpg.rules.dialogue import plan as plans
from app.apps.rpg.rules.dialogue.names import hero_as_known
from app.apps.rpg.rules.dialogue.scene import exchanges_shown, scene_context
from app.apps.rpg.rules.economy.dealings import dealings_with
from app.apps.rpg.rules.intrigue import rows
from app.apps.rpg.rules.intrigue.reading import read
from app.apps.rpg.rules.intrigue.telling import for_the_narrator
from app.apps.rpg.session.scene_telling import scene_so_far
from app.apps.rpg.session.turn import dialogue as turn_dialogue
from app.apps.rpg.session.turn.seen import before_the_fooled

from .test_crime_reach import ALDRIC, SQUARE, TOMAS, _at, _sim
from .test_intrigue_law import LOOK, OTHER, _hooded

RPG = Path(__file__).resolve().parents[4] / "src" / "app" / "apps" / "rpg"
HERO = {"name": "Lonewarrior", "background": "A soldier once"}
WORN = {"look": LOOK, "name": ""}

# Every field of a plan's context: whether it says anything of the hero that a look changes (section 18's table).
ABOUT_THE_HERO = {
    "hero", "stance", "not_settled", "remembers_of_hero", "memory_subjects", "right_now", "asked_what_they_want_from_life",
    "hero_speaks_of_what_they_never_told",
    "past_trades_with_hero", "heros_quests", "gives_for_what_was_met", "has_heard_of_the_hero",
    "between_them_and_the_hero", "knows_of_the_heros_powers", "expects_the_hero_sent_by",
    "how_they_take_your_word_on_what_they_want", "what_has_become_of_them", "news_to_tell", "common_knowledge",
    "joining_talk", "also_may_add",
    # nothing of the hero's bed, debts or standing to somebody fooled; a companion and one in a plan with them never are
    "bed_the_hero_has", "coin_lent", "asked_to_vouch", "travels_with_the_hero", "their_own_plan"}
NOT_BY_THE_LOOK = {
    "speaker", "who_they_are", "voice", "role", "brushes_the_hero_off", "how_the_hero_came_across", "wants_first",
    "will_not_tell", "gives_for_what_was_met", "personality", "goals", "background", "now", "powers_asked_about",
    "records_asked_about", "may_reveal", "weather_ahead", "keeps_back_until_trusted", "offers_quest",
    "what_these_words_do", "wares", "on_what_the_hero_asks", "asked_about_work_on_the_hero", "asked_what_they_would_pay",
    "buys_from_the_hero", "day_labour_here_today", "sold_here_by_others", "their_board"} - ABOUT_THE_HERO
SCENE = {"mood", "where_they_talk", "people_here", "this_scene", "earlier_with_them", "just_happened",
         "saw_here_today", "they_asked_and_got", "how_many_others_are_here"}


def _doc(seen: str = B.FOOLED, who: tuple[str, ...] = (TOMAS,)) -> dict:
    return _hooded(_at(SQUARE, 10 * 60, (TOMAS, ALDRIC)), seen=seen, who=who)


def _with(doc: dict, *changes: object) -> dict:
    return reduce(doc, list(changes))[0]


def _said(npc: str, words: str, look: dict | None = None) -> c.DialogueExchanged:
    return c.DialogueExchanged(npc_id=npc, player_line=words, npc_line="Aye.", present=(TOMAS, ALDRIC), look=look or {})


def _keys_of(function: str, module: Path) -> set[str]:
    tree = ast.parse(module.read_text(encoding="utf-8"))
    found = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == function)
    names = {key.value for node in ast.walk(found) if isinstance(node, ast.Dict) for key in node.keys
             if isinstance(key, ast.Constant) and isinstance(key.value, str)}
    return names


def test_every_field_a_writer_is_told_is_about_the_hero_or_not() -> None:
    assert _keys_of("context", RPG / "rules/dialogue/plan.py") == ABOUT_THE_HERO | NOT_BY_THE_LOOK
    inside = {"npc_id", "row", "recent", "hero", "they", "to", "hero_said", "answer"}
    assert _keys_of("scene_context", RPG / "rules/dialogue/scene.py") - inside == SCENE


def test_a_fooled_keeper_or_lender_is_told_nothing_of_the_hero_s_bed_or_debt() -> None:
    from app.apps.rpg.rules.economy import credit, market_trade
    from app.apps.rpg.rules.rest import bed_held_told

    bed = {"status": "active", "service_kind": "lodging", "provider_id": TOMAS, "label": "A straw bed"}
    for seen, held in ((B.KNOWS, True), (B.FOOLED, False)):
        sim = {**_sim(_doc(seen)), "active_services": [bed]}
        assert bool(bed_held_told(sim, TOMAS)) is held
    owed = {"l1": {"borrower": credit.HERO, "lender_id": TOMAS, "state": credit.OPEN, "principal": 40, "due": 9}}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market_trade, "active", lambda _sim: True)
        patch.setattr(credit, "loans", lambda _sim: owed)
        patch.setattr(credit, "owed_now", lambda *_: (40, 0))
        assert "the hero owes them" in credit.dealings_told(_sim(_doc(B.KNOWS)), TOMAS)
        assert "owe" not in credit.dealings_told(_sim(_doc()), TOMAS)


def test_who_reads_what_was_said_and_bought() -> None:
    """A new reader of the kept talk or of the trades picks by look, or is the hero's own or the machine's."""
    said = {"rules/chatter.py", "rules/character/now.py", "rules/here_order.py", "rules/dialogue/scene.py", "rules/dialogue/small_talk.py",
            "rules/intrigue/as_seen.py", "session/campaign_state.py", "session/voice_cast.py", "narration/lore_links.py"}
    read_in = {str(path.relative_to(RPG)).replace("\\", "/") for path in RPG.rglob("*.py")
               if re.search(r"dialogue_of\([^\n]*\)[^\n]*\"exchanges\"|dialogue\b[^\n]*\.get\(\"exchanges\"",
                            path.read_text(encoding="utf-8")) and "foundation" not in path.parts}
    assert read_in <= said, read_in - said
    traded = {str(path.relative_to(RPG)).replace("\\", "/") for path in RPG.rglob("*.py")
              if re.search(r"dealings_with\(", path.read_text(encoding="utf-8"))}
    assert traded == {"rules/economy/dealings.py", "rules/dialogue/plan.py", "narration/lore_links.py"}


def test_a_fooled_speaker_knows_only_the_talk_they_had_with_this_look() -> None:
    doc = _with(_doc(), _said(TOMAS, "It is me."), _said(TOMAS, "A stranger here.", WORN))
    sim = _sim(doc)
    assert [row["row"]["player"] for row in exchanges_shown(sim, TOMAS)[0]] == ["A stranger here."]
    # somebody who saw through it has both; so does whoever never met the look
    knowing = _with(_doc(B.KNOWS), _said(TOMAS, "It is me."), _said(TOMAS, "A stranger here.", WORN))
    assert len(exchanges_shown(_sim(knowing), TOMAS)[0]) == 2
    assert "just_happened" not in scene_context(sim, {}, TOMAS)


def test_the_bare_face_has_no_talk_of_a_look_nobody_saw_through() -> None:
    doc = _with(_doc(), _said(TOMAS, "A stranger here.", WORN), c.GuiseDropped(look=LOOK, reason="taken_off"),
                _said(TOMAS, "It is me."))
    assert [row["row"]["player"] for row in exchanges_shown(_sim(doc), TOMAS)[0]] == ["It is me."]


def test_trades_quests_and_asks_go_by_the_same_choice() -> None:
    sim = _sim(_with(_doc(), c.TradeRemembered(provider_id=TOMAS, deal="bought", what="a rope", copper=3),
                     c.TradeRemembered(provider_id=TOMAS, deal="bought", what="a lamp", copper=5, look=WORN)))
    assert [("rope" in line, "lamp" in line) for line in dealings_with(sim, TOMAS, met=True)] == [(False, True)]
    assert len(dealings_with(sim, TOMAS)) == 2
    assert not rows.same_one(sim, TOMAS, {}) and rows.same_one(sim, TOMAS, {"look": WORN})
    assert not rows.same_one(sim, TOMAS, {"look": {"look": B.FACE, "name": "Tam"}})
    assert rows.same_one(sim, ALDRIC, {}) is rows.same_one(sim, ALDRIC, {"look": {"look": B.HERO, "name": ""}})
    knows = _sim(_doc(B.KNOWS))
    assert rows.same_one(knows, TOMAS, {}) and rows.same_one(knows, TOMAS, {"look": WORN})
    assert not rows.same_one(knows, TOMAS, {"look": {"look": OTHER, "name": ""}})


def test_the_hero_is_a_third_person_to_somebody_taken_in() -> None:
    sim = _sim(_doc())
    assert rows.by_another(sim, TOMAS, "The hero beat the reeve; people fear the hero.") == \
        "Somebody beat the reeve; people fear somebody."
    assert rows.by_another(sim, TOMAS, {"said": ("the hero won",)}) == {"said": ("somebody won",)}
    sim["dialogue"] = {**sim.get("dialogue", {}), "knows_hero_name": [TOMAS]}
    name = sim["player_state"]["name"]
    assert rows.by_another(sim, TOMAS, "the hero won") == f"{name} won"
    assert rows.by_another(_sim(_doc(B.KNOWS)), TOMAS, "the hero won") == "the hero won"


def test_who_beat_them_is_whom_they_saw() -> None:
    from app.apps.rpg.rules.character.telling import _reason
    from app.apps.rpg.rules.character import table as T

    row = {"event": T.YIELDED, "look": LOOK, "name": ""}
    assert "hero" not in _reason(_sim(_doc()), TOMAS, row) and "beat them" in _reason(_sim(_doc()), TOMAS, row)
    assert _reason(_sim(_doc(B.KNOWS)), TOMAS, row).startswith("the hero beat them")
    assert _reason(_sim(_doc()), TOMAS, {"event": T.YIELDED}).startswith("the hero beat them")


def test_somebody_who_knows_and_keeps_quiet_is_told_how_to_speak() -> None:
    quiet, open_ = _doc(B.KNOWS), _doc(B.KNOWS)
    _sim(open_)["intrigue"]["looks"][LOOK][TOMAS]["told"] = True
    _sim(quiet)["intrigue"]["looks"][LOOK][TOMAS].pop("told", None)
    for doc, keeps in ((quiet, True), (open_, False)):
        _sim(doc)["dialogue"] = {**_sim(doc).get("dialogue", {}), "knows_hero_name": [TOMAS]}
        known = hero_as_known(_sim(doc), TOMAS, HERO)
        assert known["name"] == "Lonewarrior" and known["goes_as"]
        assert ("they_keep_quiet" in known) is keeps
    fooled = hero_as_known(_sim(_doc()), TOMAS, HERO)
    assert not {"name", "goes_as", "they_keep_quiet", "background"} & set(fooled) and fooled["looks_like"]
    assert "goes_as" not in hero_as_known(_sim(_at(SQUARE, 600, (TOMAS,))), TOMAS, HERO)


def test_who_says_the_name_they_keep_or_never_had() -> None:
    fooled, quiet = _sim(_doc()), _sim(_doc(B.KNOWS))
    quiet["intrigue"]["looks"][LOOK][TOMAS].pop("told", None)
    for sim in (fooled, quiet):
        assert plans._unsaid_name(sim, TOMAS, "Lonewarrior", "Hello.") == "Lonewarrior"
        assert plans._unsaid_name(sim, TOMAS, "Lonewarrior", "Do you know Lonewarrior?") == ""
    plan = plans.DialoguePlan(speaker_id=TOMAS, speaker_name="Tomas", role="", stance="neutral", unsaid_name="Lonewarrior")
    line = "They say Lonewarrior beat the reeve."
    assert turn_dialogue._fault(plan, line, line, None)[0] == "hero_name"
    told = replace(plan, news=("Lonewarrior beat the reeve",))
    assert turn_dialogue._fault(told, line, line, None)[0] == ""  # of somebody else, as far as they know


def test_one_call_writes_for_two_only_where_both_take_the_hero_for_the_same() -> None:
    one = _sim(_doc())
    assert not rows.alike(one, TOMAS, ALDRIC) or rows.seen_as(one, ALDRIC).fooled
    both = _sim(_doc(who=(TOMAS, ALDRIC)))
    assert rows.alike(both, TOMAS, ALDRIC)
    both["intrigue"]["looks"][LOOK][ALDRIC]["seen"] = B.KNOWS
    assert not rows.alike(both, TOMAS, ALDRIC)


def test_a_turn_told_of_a_guise_is_for_the_player() -> None:
    fooled, knows = _sim(_doc(who=(TOMAS, ALDRIC))), _sim(_doc(B.KNOWS, (TOMAS, ALDRIC)))
    for npc in (TOMAS, ALDRIC):
        knows["intrigue"]["looks"][LOOK][npc]["told"] = True
    assert before_the_fooled(fooled, read(fooled)) and not before_the_fooled(knows, read(knows))
    bare = _sim(_at(SQUARE, 600, (TOMAS,)))
    assert not before_the_fooled(bare, read(bare))

    row = {"interaction_id": "i1", "scene": "You pull the hood down.", "narration": "You pull the hood down.",
           TOLD_GUISE: True}
    assert TOLD_GUISE not in without(row)
    session = {"runtime_state": {"interactions": [row]}}
    assert scene_so_far(session, "", to_a_person=True) == []


def test_a_day_s_account_told_of_a_guise_reaches_no_speaker() -> None:
    doc = _doc()
    kept = {WITNESSED: {"there": [TOMAS], "missed": []}}
    runtime = {"player_journal": {"entries": [{"happened": [
        {"place": SQUARE, "text": "You sit down.", **kept}, {"place": SQUARE, "text": "Lonewarrior in a hood.", TOLD_GUISE: True, **kept}]}]}}
    assert scene_context(_sim(doc), runtime, TOMAS).get("just_happened") == ["You sit down."]


def test_the_tale_told_in_company_is_of_whoever_they_saw() -> None:
    masked = {"event": "won_a_fight", "text": "A stranger in a hood won a fight here", "guise": WORN, "importance": 9}
    assert ambient_talk.deed_words(masked) == "a stranger in a hood won a fight here"
    sim = deepcopy(_sim(_doc()))
    sim["people_memory"] = {TOMAS: [{**masked, "knew": True}]}
    assert ambient_talk.tellable_memories(sim, TOMAS) == []


def test_the_prompt_says_what_the_two_words_mean() -> None:
    assert "goes_as" in str(turn_dialogue._LINE_PROMPT) and "they_keep_quiet" in str(turn_dialogue._LINE_PROMPT)


def test_a_keeper_who_knows_and_keeps_quiet_gives_a_member_work_as_to_anybody() -> None:
    from app.apps.rpg.foundation.state.changes import JobTaken, QuestStatusChanged
    from app.apps.rpg.rules.brokers import jobs as J

    from .test_brokers import GUILD, MIRI, _authored_job, _joined

    doc = _joined()
    job = _authored_job(doc)
    masked = _with(doc, c.GuiseMade(look=LOOK, kind="covered", words="a stranger in a hood", passes_for=[], items=[],
                                    hold="strong", day=0, minute=1),
                   c.GuiseWorn(look=LOOK, name="", hold="strong", minute=1),
                   c.GuiseLooked(npc_id=MIRI, look=LOOK, seen=B.KNOWS, day=0))
    for campaign, as_anybody in ((doc, False), (masked, True)):
        done = J.take(_sim(campaign), GUILD, job, campaign)
        assert not done.refused, done.lines
        taken = next(change for change in done.changes if isinstance(change, JobTaken))
        assert taken.open is as_anybody and bool(taken.hero_grade) is not as_anybody
        looks = [change.look for change in done.changes if isinstance(change, QuestStatusChanged)]
        assert all(bool(look) is as_anybody for look in looks)


def test_the_narrator_is_told_whom_each_takes_the_hero_for_and_no_quiet_knower() -> None:
    told = for_the_narrator(_sim(_doc()))
    assert told["hero"] and told["goes_as"] and TOMAS in {row["npc_id"] for row in told["taken_in"]}
    assert for_the_narrator(_sim(_at(SQUARE, 10 * 60, (TOMAS, ALDRIC)))) == {}
    # who sees that something is wrong is told of as that; who knows and hasn't shown it, in the words for the fooled
    assert [row["npc_id"] for row in for_the_narrator(_sim(_doc(B.WARY)))["uneasy"]] == [TOMAS]
    quiet = _with(_doc(B.KNOWS), c.GuiseLooked(npc_id=TOMAS, look=LOOK, seen=B.KNOWS, name="", day=0, told=False))
    assert not for_the_narrator(_sim(quiet))["uneasy"]

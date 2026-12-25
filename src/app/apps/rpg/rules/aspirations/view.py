"""What the hero sees of what people want (docs/rpg/design/npc-lives.md, sections 7 and 8). Pure.

``known`` is the one reading of whether the hero knows someone's aspiration: told by them (``AspirationLearned``), and
it is still the one they pursue. ``tells`` is code's decision whether they say it: an author's ``shares`` first
(``freely``, ``when_trusted``, ``never``), else to a hero they trust (20 or more) or to anyone with a candour of 4 or
more. ``goals_told`` is every reader's goals: an author's marked goal is left out until the hero knows that aspiration,
and for good once it ended or changed. ``now_line`` is one line from code of what they do now, which holds where an
author's words differ.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import aspirations_book as B
from app.apps.rpg.rules.aspirations import nature as N

TRUSTED = 20
CANDID = 4
TRADE_WORDS = {"shopkeeping": "keeping a shop", "fine_work": "fine work"}


def _world(simulation: Mapping[str, Any]) -> dict[str, Any]:
    return _d(_sections.world_model_of(simulation))


def _name(simulation: Mapping[str, Any], npc_id: str) -> str:
    return _s(_d(_d(_world(simulation).get("npcs")).get(npc_id)).get("name")) or "someone"


def told_row(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    known = _d(_d(_sections.aspirations_of(simulation)).get(B.KNOWN))
    return dict(_d(_d(known.get("told")).get(npc_id)))


def known(simulation: Mapping[str, Any], npc_id: str) -> dict[str, Any]:
    """The aspiration the hero knows of, while it is still theirs; {} otherwise."""
    told = told_row(simulation, npc_id)
    if not told:
        return {}
    current = N.aspiration_of(simulation, npc_id)
    if _s(current.get("id")) != _s(told.get("aspiration")) or _s(current.get("state")) in B.ENDED:
        return {}
    return current


def tells(simulation: Mapping[str, Any], npc_id: str, aspiration: Mapping[str, Any]) -> bool:
    """Whether they tell the hero (section 8): code decides; the model only puts it into words."""
    from app.apps.rpg.rules.dialogue.disposition import trust_met
    from app.apps.rpg.rules.undertakings.bent import character_of

    shares = _s(aspiration.get("shares"))
    if shares == "never":
        return False
    trusted = trust_met(simulation, npc_id) >= TRUSTED
    if shares == "freely":
        return True
    if shares == "when_trusted":
        return trusted
    return trusted or character_of(simulation, npc_id).trait("candour") >= CANDID


def trade_words(trade: Any) -> str:
    return TRADE_WORDS.get(_s(trade), _s(trade).replace("_", " "))


def words(simulation: Mapping[str, Any], aspiration: Mapping[str, Any]) -> str:
    """What it is, in plain words from code: "to learn smithing"."""
    of = _d(aspiration.get("of"))
    trade = trade_words(of.get("trade"))
    wants = _s(aspiration.get("wants"))
    if wants == "learn_trade":
        return f"to learn {trade}"
    if wants == "mastery":
        return f"to master {trade}"
    if wants == "pass_it_on":
        return f"to pass on what they know of {trade}"
    if wants == "own_place":
        return f"a place of their own, selling {_s(of.get('goods'))}"
    if wants == "make_peace":
        return f"to make it up with {_name(simulation, _s(of.get('with')))}"
    if wants == "be_forgiven":
        return f"to be forgiven by {_name(simulation, _s(of.get('with')))}"
    if wants == "better_work":
        way = _s(of.get("way"))
        return {"evenings_free": "work that leaves their evenings free",
                "trade": f"work at {trade}",
                "away_from": f"work away from {_name(simulation, _s(of.get('from')))}"}.get(way, "better work")
    return ""


def _marked(goal: Mapping[str, Any]) -> bool:
    return _s(goal.get("aspires")) not in ("", "none")


def goals_of(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    return [_d(goal) for routine in _l(_world(simulation).get("routines")) if _s(_d(routine).get("npc_id")) == npc_id
            for goal in _l(_d(routine).get("goals"))]


def goals_told(simulation: Mapping[str, Any], npc_id: str) -> list[dict[str, Any]]:
    """Someone's goals as anything may tell them (section 8): not a story's hidden one, and a marked goal only while
    the hero knows of that aspiration and it is still the one they pursue."""
    out = []
    for goal in goals_of(simulation, npc_id):
        if goal.get("hidden") is True:
            continue
        if _marked(goal):
            mine = known(simulation, npc_id)
            if _s(_d(mine.get("because")).get("author")) != _s(goal.get("goal_id")):
                continue
        out.append(goal)
    return out


def hidden_texts(simulation: Mapping[str, Any], npc_id: str) -> set[str]:
    """The words of marked goals not told now: kept out of the launch's plain-text copy on the person too."""
    told = {_s(goal.get("goal_id")) for goal in goals_told(simulation, npc_id)}
    return {_s(goal.get("summary")) for goal in goals_of(simulation, npc_id)
            if _marked(goal) and _s(goal.get("goal_id")) not in told and _s(goal.get("summary"))}


def text_goals(simulation: Mapping[str, Any], npc_id: str, texts: Any) -> list[str]:
    """A person's goals as plain text (the launch's copy), less the marked ones not told."""
    hidden = hidden_texts(simulation, npc_id)
    return [_s(text) for text in _l(texts) if _s(text) and _s(text) not in hidden]


def wants_hidden(simulation: Mapping[str, Any], npc_id: str) -> bool:
    """While the hero doesn't know of a marked goal, the profile's ``wants`` goes to no prompt (section 8): it may
    already say what they want."""
    return any(_marked(goal) for goal in goals_of(simulation, npc_id)) and not known(simulation, npc_id)


def _while(days: int) -> str:
    return "these last few days" if days < 7 else "some weeks now" if days < 60 else "some months now"


def now_line(simulation: Mapping[str, Any], npc_id: str, today: int) -> str:
    """What they do now, from code (section 7), or '' when nothing changed: a job taken since, or a stall."""
    from app.apps.rpg.rules.occupation import jobs_of

    row = _d(jobs_of(simulation).get(npc_id))
    if not row:
        return ""
    name = _name(simulation, npc_id)
    days = max(0, today - int(row.get("since") or 0))
    place = _s(_d(_d(_world(simulation).get("locations")).get(_s(row.get("where")))).get("name"))
    what = _s(row.get("what"))
    if what == "stall":
        return f"For {_while(days)} {name} has kept a stall of their own{f' at {place}' if place else ''}."
    if what == "hand":
        keeper = _name(simulation, _s(row.get("for")))
        return f"For {_while(days)} {name} has worked{f' at {place}' if place else ''} for {keeper}."
    if what == "none":
        return f"For {_while(days)} {name} has had no work."
    return ""


def told_changes(simulation: Mapping[str, Any], npc_id: str, today: int) -> tuple[str, list[Any]]:
    """Asked what they want from life: (their aspiration in words, the changes telling it makes), or ('', []) when they
    have none to tell, nothing for it to be of yet, or don't tell."""
    from app.apps.rpg.foundation.state.changes import AspirationLearned, AspirationMoved

    aspiration = N.aspiration_of(simulation, npc_id)
    if not aspiration or _s(aspiration.get("state")) in B.ENDED or not tells(simulation, npc_id, aspiration):
        return "", []
    changes: list[Any] = []
    if not aspiration.get("kept"):  # the moment it matters: its row is written, and what it is of settled
        from app.apps.rpg.rules.aspirations.kinds import room

        of = N.of_for(simulation, npc_id, _s(aspiration.get("wants")), aspiration.get("of"), today)
        if not of or room(simulation, npc_id) is None:
            return "", []
        replaces = room(simulation, npc_id) or ""
        aspiration = {**aspiration, "of": of}
        changes.append(AspirationMoved(npc_id=npc_id, id=_s(aspiration.get("id")), wants=_s(aspiration.get("wants")),
                                       of=of, because=dict(_d(aspiration.get("because"))), turn="taken",
                                       cause={"told": "hero"}, replaces=replaces, day=today))
    if _s(told_row(simulation, npc_id).get("aspiration")) != _s(aspiration.get("id")):
        changes.append(AspirationLearned(npc_id=npc_id, aspiration_id=_s(aspiration.get("id")), how="told",
                                         day=today))
    return words(simulation, aspiration), changes


__all__ = ["CANDID", "TRUSTED", "goals_of", "goals_told", "hidden_texts", "text_goals", "known", "now_line", "tells", "told_changes", "told_row",
           "wants_hidden", "words"]

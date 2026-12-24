"""What a story is about now, and what a turning point means for it (docs/rpg/design/life-stories-next.md, section 2;
Q-1020). Pure.

A story keeps one ``concern``: a trouble, a wish or a debt between the person and the hero. ``means`` asks of an event
which of five answers it gives about that concern: it is ``nearer`` its end, set ``back``, ``held`` up, it ``changes``
into something else, or it ``ends``. An event that gives none is no part of the story, however near the person it
happened. That the person has gone or died, and that they are held or let out, always belongs.

When a trouble about coin ends and leaves another behind, the story's concern passes to that one (``left_by``): the
debt that was made to pay it, or what they are short of for having paid.

An event may turn on something the hero has to know first (``needs``, ``fact``): that a man left town holds up a debt
only for somebody who knows that he owes. Until then it waits, learned and not ``clear``.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state.aspirations_book import ENDED as WISH_OVER
from app.apps.rpg.foundation.state.changes import StateChange, TroubleBegan
from app.apps.rpg.rules.life_stories import events as E

NEARER, BACK, HELD, CHANGES, ENDS = "nearer", "back", "held", "changes", "ends"
GONE, OUT = "gone", "let_out"  # of the person: they are away, dead or in the cells, and out of them again
SO_FAR = "so_far"  # it is over, and nobody has told the hero what it left behind
TROUBLE, WISH, DEBT = "trouble", "wish", "debt"
COIN_TROUBLES = ("short", "owes")
WORKED = ("worked", "partly")
WISH_STEPS = {"found_nobody": HELD, "held_up": HELD, "refused": BACK, "broken_off": BACK, "set_aside": BACK}
IDS_MOST = 8  # the ids of what it has been about, the latest last
PASSES = 3  # how often a concern may pass on in one turn


def concern_of(kind: str, of: str, row: Mapping[str, Any]) -> dict[str, Any]:
    """What a story is about, in few words: ``{"kind", "id", "what", "about", "trouble"}``."""
    what = {TROUBLE: _s(row.get("kind")), WISH: _s(row.get("wants"))}.get(kind, DEBT)
    more = {"about": _s(row.get("about")) if kind == TROUBLE else "", "trouble": _s(row.get("trouble")) if kind == DEBT
            else ""}
    return {"kind": kind, "id": of, "what": what, **{key: value for key, value in more.items() if value}}


def about_coin(concern: Mapping[str, Any]) -> bool:
    return concern.get("kind") == DEBT or concern.get("kind") == TROUBLE and concern.get("what") in COIN_TROUBLES


def _pair(row: Mapping[str, Any]) -> set[str]:
    return {_s(row.get("who")), _s(row.get("about"))}


def open_ids(concern: Mapping[str, Any], npc_id: str, simulation: Mapping[str, Any]) -> set[str]:
    """What of it is open, by id. A quarrel is open while either of the two holds it."""
    from app.apps.rpg.rules.aspirations.nature import aspiration_of
    from app.apps.rpg.rules.economy.credit import loans
    from app.apps.rpg.rules.undertakings.troubles import open_of

    kind, of = concern.get("kind"), _s(concern.get("id"))
    if kind == WISH:
        row = aspiration_of(simulation, npc_id)
        return {of} if _s(row.get("id")) == of and _s(row.get("state")) not in WISH_OVER else set()
    if kind == DEBT:
        return {of} if _d(loans(simulation).get(of)).get("state") == "open" else set()
    if concern.get("what") == "quarrel" and concern.get("about"):
        both = {npc_id, _s(concern["about"])}
        return {row["id"] for row in open_of(simulation) if row.get("kind") == "quarrel" and _pair(row) == both}
    return {row["id"] for row in open_of(simulation) if row["id"] == of}


def came_of(trouble: Mapping[str, Any], simulation: Mapping[str, Any]) -> set[str]:
    """The troubles that left somebody this one: the one it names, and the one that the plan it names was for."""
    cause = _d(trouble.get("cause"))
    came = {_s(cause.get("trouble"))}
    if cause.get("undertaking"):
        came.add(E.why_ids(E.undertaking_of(simulation, _s(cause["undertaking"])))[0])
    return came - {""}


def left_by(concern: Mapping[str, Any], npc_id: str, simulation: Mapping[str, Any]) -> dict[str, Any]:
    """The concern a trouble about coin left when it ended, {} for none: a debt with the hero that was made for it,
    or what they owe somebody else or are short of because of it."""
    from app.apps.rpg.rules.life_stories.opening import debts
    from app.apps.rpg.rules.undertakings.troubles import open_of

    of = _s(concern.get("id"))
    if concern.get("kind") != TROUBLE or not about_coin(concern) or open_ids(concern, npc_id, simulation):
        return {}
    loan = next((row for row in debts(simulation, npc_id) if _s(row.get("trouble")) == of), None)
    if loan:
        return concern_of(DEBT, loan["id"], loan)
    for row in sorted(open_of(simulation, npc_id), key=lambda one: (-int(one.get("since") or 0), _s(one.get("id")))):
        if row["id"] != of and row.get("kind") in COIN_TROUBLES and of in came_of(row, simulation):
            return concern_of(TROUBLE, row["id"], row)
    return {}


class Scene:
    """The campaign before a turn and after it, as the turn's events are read against a story."""

    def __init__(self, before: Mapping[str, Any], after: Mapping[str, Any], changes: Sequence[StateChange] = ()) -> None:
        from app.apps.rpg.rules.undertakings.troubles import troubles

        self.before, self.after = before, after
        self._troubles = {**troubles(before), **{_s(change.trouble.get("id")): dict(change.trouble) for change in changes
                                                 if isinstance(change, TroubleBegan)}, **troubles(after)}

    def troubles(self) -> dict[str, dict[str, Any]]:
        return self._troubles

    def plan(self, undertaking_id: str) -> dict[str, Any]:
        return E.undertaking_of(self.before, undertaking_id) or E.undertaking_of(self.after, undertaking_id)

    def owed_by(self, npc_id: str, other: str) -> list[str]:
        """The debts ``other`` had to ``npc_id`` when the turn began."""
        from app.apps.rpg.rules.undertakings.troubles import open_of

        return [row["id"] for row in open_of(self.before, other) if row.get("kind") == "owes"
                and _s(row.get("about")) == npc_id]


def _own(concern: Mapping[str, Any], npc_id: str, scene: Scene) -> set[str]:
    if concern.get("what") == "quarrel" and concern.get("about"):
        both = {npc_id, _s(concern["about"])}
        return {_s(concern["id"]), *(key for key, row in scene.troubles().items() if row.get("kind") == "quarrel"
                                     and _pair(row) == both)}
    return {_s(concern.get("id"))}


def _robbed(npc_id: str, event: Mapping[str, Any], scene: Scene) -> bool:
    """Whether a plan that worked took coin from them."""
    from app.apps.rpg.rules.crime.places import box_owner

    if event.get("kind") != E.PLAN or event.get("how") not in WORKED:
        return False
    aim = _d(scene.plan(_s(event.get("of"))).get("aim"))
    if event.get("what") == "blackmail":
        return _s(aim.get("from")) == npc_id
    return event.get("what") == "burgle" and bool(aim.get("place")) and box_owner(scene.before, _s(aim["place"])) == npc_id


def _of_it(concern: Mapping[str, Any], npc_id: str, event: Mapping[str, Any], over: bool, left: str) -> str:
    """The answer of an event about the concern itself."""
    kind, how = event.get("kind"), _s(event.get("how"))
    if kind == E.COIN:
        return NEARER
    if kind == E.PEACE:
        return NEARER if how == "ready" else BACK
    if kind == E.HOURS:
        return BACK
    if concern.get("kind") == DEBT and kind == E.LOAN:
        return {"part": NEARER, "missed": BACK, "made": CHANGES if concern.get("trouble") else ""}.get(how, ENDS)
    if kind == E.NEW:
        return ""
    if kind == E.WISH and how not in E.WISH_ENDS:  # a step of it, whatever else came of it the same day
        return WISH_STEPS.get(how, NEARER)
    if over:
        return CHANGES if left else ENDS
    if kind == E.PLAN:
        if how in WORKED:
            return NEARER
        theirs = _s((_l(event.get("who")) or [""])[0]) == npc_id
        return BACK if theirs or event.get("what") != "collect" else ""  # that somebody else couldn't collect is no loss
    return NEARER if kind in (E.WISH, E.OVER, E.WORK, E.LOAN) else ""


def _another(npc_id: str, event: Mapping[str, Any], scene: Scene) -> bool:
    """Whether somebody else agreed after the first was lost: what the wish hangs on is another person now."""
    from app.apps.rpg.rules.aspirations.nature import row_of

    row = row_of(scene.after, npc_id)
    lost = [_d(one) for one in _l(row.get("steps")) if _s(_d(one).get("how")) == "broken_off"
            and _s(_d(one).get("need")) == _s(event.get("need"))] if _s(row.get("id")) == event.get("of") else []
    return bool(lost) and _s(lost[-1].get("with")) != _s(event.get("with"))


def means(concern: Mapping[str, Any], npc_id: str, event: Mapping[str, Any], scene: Scene, left: str = "",
          ended: bool | None = None) -> tuple[str, dict[str, Any]]:
    """What an event of this turn is to the story: one of the answers above or "", and what the hero has to know for it
    to say so (``needs``, the ids of troubles, and ``fact``, of a plan). ``left`` is the id of what the concern left
    behind this turn. ``ended`` is whether the event ended the concern, for one of an earlier day, of which the scene
    can't say it."""
    kind, how, of = event.get("kind"), _s(event.get("how")), _s(event.get("of"))
    if of == npc_id and kind in (E.HOME, E.CELL, E.DEATH):
        return (OUT if kind == E.CELL and how == "out" else GONE), {}
    if left and of == left and kind in (E.NEW, E.LOAN):
        return CHANGES, {}
    own = _own(concern, npc_id, scene)
    ids = {of, *_l(event.get("ids"))}
    if kind == E.WORK:
        ids |= {one for uid in _l(event.get("ids")) for one in E.why_ids(scene.plan(uid))}
    if ended is None:
        was, over = bool(open_ids(concern, npc_id, scene.before)), not open_ids(concern, npc_id, scene.after)
    else:
        was, over = True, ended
    if kind != E.CHARACTER and own & ids:
        answer = _of_it(concern, npc_id, event, over, left)
        if kind == E.WISH and how == "agreed" and _another(npc_id, event, scene):
            answer = CHANGES
        more = {"fact": "why"} if kind == E.PLAN else {"needs": [event["trouble"]]} if event.get("trouble") else {}
        return answer, more
    if concern.get("trouble") and kind == E.OVER and of == concern["trouble"]:
        return CHANGES, {}  # the loan covered it: what they owe the hero now is what is left of it
    if kind in (E.HOME, E.CELL, E.DEATH) and of and of == concern.get("about"):
        if was and over:
            return ENDS, {"needs": sorted(own & {_s(concern["id"])})}
        if concern.get("what") == "quarrel" and not over and (kind, how) in ((E.HOME, "moved"), (E.CELL, "in")):
            return HELD, {}
    if not about_coin(concern) or over:
        return "", {}
    if kind == E.OVER and event.get("what") == "owes" and _s(event.get("about")) == npc_id and how in ("paid", "answered"):
        return NEARER, {"needs": [of]}
    if kind == E.LOAN and _s(event.get("by")) == npc_id and how in ("part", "repaid"):
        return NEARER, {}
    if kind == E.PLAN and event.get("what") == "collect" and how not in WORKED and _s((_l(event.get("who")) or [""])[0]
                                                                                       ) == npc_id:
        return BACK, {"fact": "what", "needs": sorted(ids & {key for key, row in scene.troubles().items()
                                                             if row.get("kind") == "owes"})}
    if _robbed(npc_id, event, scene):
        return BACK, {"fact": "what"}
    if (kind, how) in ((E.HOME, "moved"), (E.CELL, "in")) and (owed := scene.owed_by(npc_id, of)):
        return HELD, {"needs": owed[:1]}
    return "", {}


def _passed(story: Mapping[str, Any], old: Mapping[str, Any], new: Mapping[str, Any]) -> dict[str, Any]:
    """The story once it is about ``new``: that the old one had ended, told by no chapter yet, is a change now."""
    kept = [{**event, "means": CHANGES, "left": new["id"]} if event.get("means") == ENDS and event.get("kind") != E.FOLD
            else {**event, "parts": [{**_d(one), "means": CHANGES, "left": new["id"]} if _d(one).get("means") == ENDS
                                     else one for one in _l(event.get("parts"))]} if event.get("kind") == E.FOLD
            else dict(event) for event in _l(story.get("events"))]
    return {**story, "concern": dict(new), "ids": _ids([*_l(story.get("ids")), _s(old.get("id")), new["id"]]),
            "events": kept}


def _ids(ids: Sequence[str]) -> list[str]:
    """Each once, at its latest place, the last few."""
    return list(reversed(dict.fromkeys(one for one in reversed(ids) if one)))[-IDS_MOST:]


def begun_with(concern: Mapping[str, Any]) -> list[str]:
    return _ids([_s(concern.get("trouble")), _s(concern.get("id"))])


def followed(story: Mapping[str, Any], events: Sequence[Mapping[str, Any]], scene: Scene
             ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The story with what it is about after the turn, and those of the turn's events that are its own, each with what
    it ``means``."""
    out, npc_id, found = dict(story), _s(story.get("npc_id")), {}
    for _ in range(PASSES):
        concern = _d(out.get("concern"))
        new = left_by(concern, npc_id, scene.after)
        left = _s(new.get("id"))
        for place, event in enumerate(events):  # coin put in twice in one turn has one id
            if place not in found and (told := means(concern, npc_id, event, scene, left))[0]:
                found[place] = {**event, "means": told[0], **told[1],
                                      **({"left": left} if told[0] == CHANGES and left else {})}
        if not new:
            break
        out = _passed(out, concern, new)
    own = _own(_d(out.get("concern")), npc_id, scene)
    out["ids"] = _ids([*_l(out.get("ids")), *sorted(own - set(_l(out.get("ids")))), _s(_d(out["concern"]).get("id"))])
    return out, [found[place] for place in sorted(found)]


def left_known(event: Mapping[str, Any], heard: Collection[str], simulation: Mapping[str, Any]) -> bool:
    """Whether the hero knows what the concern left behind: a trouble they have heard of, or a debt of their own."""
    from app.apps.rpg.rules.economy.credit import loans

    left = _s(event.get("left"))
    return not left or left in heard or left in loans(simulation)


def clear(event: Mapping[str, Any], heard: Collection[str]) -> bool:
    """Whether the hero knows enough for the event to say what it means for the concern."""
    if event.get("means") in (GONE, OUT):
        return True
    if any(one not in heard for one in _l(event.get("needs"))):
        return False
    if event.get("kind") == E.PLAN:
        return _s(event.get("fact")) in _l(event.get("knows"))
    return event.get("kind") not in (E.NEW, E.OVER, E.WISH, E.HOURS) or bool(event.get("named"))


def at_odds_with(concern: Mapping[str, Any], npc_id: str, simulation: Mapping[str, Any]) -> str:
    """With whom there is something to make up, when that is what it is about: a quarrel, or a wish for peace; ''."""
    from app.apps.rpg.rules.aspirations.nature import row_of
    from app.apps.rpg.rules.undertakings.peace import PEACE_WISHES

    if concern.get("kind") == TROUBLE:
        return _s(concern.get("about")) if concern.get("what") == "quarrel" else ""
    if concern.get("kind") != WISH or concern.get("what") not in PEACE_WISHES:
        return ""
    row = row_of(simulation, npc_id)
    return _s(_d(row.get("of")).get("with")) if _s(row.get("id")) == concern.get("id") else ""


def under_way(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> bool:
    """Whether somebody is doing something about it now: a plan for it, or the lessons a wish is made of, or an asking
    for them, or the hero making peace over it."""
    from app.apps.rpg.rules.aspirations.lessons import lessons
    from app.apps.rpg.rules.aspirations.nature import row_of
    from app.apps.rpg.rules.undertakings.peace import trying
    from app.apps.rpg.rules.undertakings.troubles import section

    concern, npc_id = _d(story.get("concern")), _s(story.get("npc_id"))
    about = open_ids(concern, npc_id, simulation)
    if any(about & set(E.why_ids(_d(row))) for row in _d(section(simulation).get("live")).values()):
        return True
    other = at_odds_with(concern, npc_id, simulation) if about else ""
    if other and trying(simulation, npc_id, other):
        return True
    if concern.get("kind") == WISH and about and row_of(simulation, npc_id).get("asking"):
        return True
    return concern.get("kind") == WISH and bool(about) and any(
        npc_id in (_s(row.get("teacher")), _s(row.get("pupil"))) for row in lessons(simulation).values())


def people(story: Mapping[str, Any], simulation: Mapping[str, Any]) -> set[str]:
    """Those whose cells and death may mean something for it: the person, whom it is with, and who owes them coin."""
    from app.apps.rpg.rules.undertakings.troubles import open_of

    concern, npc_id = _d(story.get("concern")), _s(story.get("npc_id"))
    owing = [_s(row.get("who")) for row in open_of(simulation) if row.get("kind") == "owes"
             and _s(row.get("about")) == npc_id] if about_coin(concern) else []
    return {one for one in (npc_id, _s(concern.get("about")), *owing) if one}


__all__ = ["BACK", "CHANGES", "DEBT", "ENDS", "GONE", "HELD", "NEARER", "OUT", "SO_FAR", "Scene", "TROUBLE", "WISH",
           "about_coin", "at_odds_with", "begun_with", "came_of", "clear", "concern_of", "followed", "left_by", "left_known",
           "means", "open_ids", "people", "under_way"]

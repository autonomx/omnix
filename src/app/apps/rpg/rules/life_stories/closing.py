"""The four questions a last chapter answers (docs/rpg/design/life-stories-next.md, section 5; Q-1021). Pure.

Where did they end up, what has changed, what is still open, and what the hero had to do with it. Code works out each
answer from the story's chapters and from the two pictures of how things stood with the person as far as the hero knew:
when the story opened and when it ended (``picture``). What isn't known has words of its own, so an answer is never
missing for want of knowledge. The chapter's writer is given these lines, and code's own last chapter is made of them.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import chapters as C
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import opening, part, picture, plain
from app.apps.rpg.foundation.state import causes_book as causes

WHERE, CHANGED, OPEN, PART = "where", "changed", "open", "part"
QUESTIONS = {WHERE: "where they ended up", CHANGED: "what has changed", OPEN: "what is still open",
             PART: "what the hero had to do with it"}
BESIDES_MOST = 2  # their other troubles, of what the hero knows
DEEDS_MOST = 5
WAS = {"short": "{name} was short of coin", "owes": "{name} owed {other} money",
       "wants_out": "{name} wanted out of their work", "wronged": "someone had done {name} wrong",
       "missing": "{name} didn't know where {other} was", "quarrel": "{name} and {other} had fallen out"}
STANDS = {picture.FRIENDLY: "{name} is friendly toward you", picture.WARY: "{name} is wary of you",
          picture.NEUTRAL: "{name} is neither warm nor wary toward you"}
STOOD = {picture.FRIENDLY: "was friendly toward you", picture.WARY: "was wary of you",
         picture.NEUTRAL: "was neither warm nor wary toward you"}
DID = {"gift": "You gave {name} {sum}.", "lend": "You lent {name} {sum}.",
       "encouraged": "You told {name} to go on with what they wanted.",
       "discouraged": "You told {name} to let go of what they wanted.",
       "name_one": "You told {name} of somebody who might help them to what they wanted.",
       "carry": "You asked somebody on {name}'s behalf, for what they wanted.",
       "speak_for": "You spoke to {other} for {name}.", "bring_together": "You brought {name} and {other} together to talk.",
       "pass_on": "You told {other} what {name} had said of them.",
       "passed_to": "You told {name} what {other} had said of them.",
       "take_side": "You took {name}'s side against {other}.", "took_against": "You took {other}'s side against {name}."}
# How far a wish had got, looking back: after "they wanted this, and".
GOT = {("found_nobody", "teacher"): "had found nobody to teach them", ("found_nobody", "pupil"): "had found nobody to teach",
       "found_nobody": "had found no way to it", "refused": "{other} had said no",
       ("agreed", "teacher"): "{other} had agreed to teach them", ("agreed", "pupil"): "{other} had agreed to learn from them",
       "agreed": "had the place for it", "halfway": "was halfway through the lessons with {other}",
       "broken_off": "the lessons with {other} had broken off", "held_up": "it had to wait for something else",
       "set_aside": "had put it aside", "resumed": "had gone back to it"}
SIDED = {part.FOR: "You helped {name} with something they had in hand.",
         part.AGAINST: "You stood against something {name} had in hand."}


def _was(simulation: Mapping[str, Any], one: Mapping[str, Any], npc_id: str) -> str:
    """What one thing was, looking back: no full stop, for the words around it."""
    name = plain.named(simulation, npc_id)
    if one.get("what") == M.WISH:
        words = plain.wish_words(simulation, one, npc_id)
        step = _d(one.get("step"))
        got = GOT.get((_s(step.get("how")), _s(step.get("need")))) or GOT.get(_s(step.get("how")), "")
        got = f", and {got.format(other=plain.named(simulation, step.get('with')))}" if got else ""
        return f"{name} wanted {words}{got}" if words else ""
    if one.get("what") == M.DEBT:
        return f"{name} owed you coin" if one.get("by") == E.HERO else f"you owed {name} coin"
    return WAS.get(_s(one.get("kind")), "something weighed on {name}").format(
        name=plain.named(simulation, one.get("who") or npc_id), other=plain.named(simulation, one.get("about")))


def _with_step(one: Mapping[str, Any], pictured: Mapping[str, Any]) -> dict[str, Any]:
    """What the story is about, with how far it had got where it is a wish and the picture has a step of it."""
    wish = _d(pictured.get("wish"))
    same = one.get("what") == M.WISH and one.get("id") == wish.get("id") and wish.get("step")
    return {**one, "step": wish["step"]} if same else dict(one)


def _held(rows: Sequence[Mapping[str, Any]], npc_id: str) -> int:
    """The day they were locked up, as the hero knows it, 0 for no such thing or once they are out."""
    cells = [event for row in rows for event in map(_d, _l(row.get("told"))) if event.get("kind") == E.CELL
             and event.get("of") == npc_id]
    last = max(cells, key=lambda event: int(event.get("day") or 0), default={})
    return int(last.get("day") or 0) if last.get("how") == "in" else 0


def _where(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any], was: Mapping[str, Any],
           now: Mapping[str, Any]) -> list[str]:
    npc_id, end = _s(story.get("npc_id")), _s(row.get("end"))
    name, about = plain.named(simulation, npc_id), _d(row.get("about"))
    began = _d(_d((_l(story.get("chapters")) or [{}])[0]).get("about"))
    then = _was(simulation, _with_step(began, was), npc_id) if began else ""
    lines = [f"When you first followed this, {then}."] if then else []
    if began.get("what") == M.WISH and _stood(began, was).get("how") == picture.FALLEN_OUT:
        lines.append(plain.said(WAS["quarrel"].format(name=name, other=plain.named(simulation, _odds(began, npc_id))) + "."))
    if end == C.DIED:
        return [*lines, plain.said(f"{name} is dead.")]
    if end == C.MOVED:
        left = plain.place(simulation, was.get("home"))
        return [*lines, plain.said(f"{name} doesn't live {f'in {left}' if left else 'here'} any more.")]
    if day := _held(_l(story.get("chapters")), npc_id):
        ago = int(row.get("day") or 0) - day
        lines.append(plain.said(f"{name} is locked up" + (f", and has been for {ago} days." if ago > 1 else ".")))
    work, home = _s(now.get("work")), plain.place(simulation, now.get("home"))
    if work and was.get("work") and work != was["work"]:
        lines.append(plain.said(f"{name}'s work was {was['work']} then, and is {work} now."))
    elif home:
        same = " still" if was and was.get("home") == now.get("home") else ""
        lines.append(plain.said(f"{name}{same} lives in {home}" + (f", and their work is {work}." if work else ".")))
    others = [one for one in map(_d, _l(now.get("troubles"))) if one.get("id") != about.get("id")]
    for one in others[:BESIDES_MOST]:
        line = plain.about_line(simulation, one, npc_id)
        # what it was all about is over, and something else weighs on them now: it isn't that again
        lines.append(line if one.get("id") == began.get("id") else line.removesuffix(".") + ", but that is another matter.")
    return lines or [plain.said(f"How it is with {name} now you don't know.")]


def _odds(about: Mapping[str, Any], npc_id: str = "") -> str:
    """With whom there is something to make up, when that is what it is about: a quarrel, or a wish for peace."""
    from app.apps.rpg.rules.undertakings.peace import PEACE_WISHES

    if about.get("kind") == "quarrel":
        return next((_s(one) for one in (about.get("who"), about.get("about")) if one != npc_id), "")
    return _s(_d(about.get("of")).get("with")) if about.get("wants") in PEACE_WISHES else ""


def _stood(about: Mapping[str, Any], pictured: Mapping[str, Any], npc_id: str = "") -> dict[str, Any]:
    """How the two stood by a picture; {} where it isn't about two people, or there was nothing to know."""
    other = _odds(about, npc_id)
    return next((one for one in map(_d, _l(pictured.get("between"))) if other and one.get("with") == other), {})


def _between(simulation: Mapping[str, Any], row: Mapping[str, Any], npc_id: str, now: Mapping[str, Any], over: str
             ) -> list[str]:
    """How the two of a quarrel, or of a wish for peace, stand with each other, where nothing else says it."""
    about = _d(row.get("about"))
    other, stands = _odds(about, npc_id), _stood(about, now, npc_id)
    if not other or over:
        return []  # its end is told already
    name, them = plain.named(simulation, npc_id), plain.named(simulation, other)
    if stands.get("how") == picture.READY:
        ready, whom = (name, them) if stands.get("to") == npc_id else (them, name)
        return [plain.said(f"{ready} is ready to talk with {whom}.")]
    if about.get("kind") == "quarrel" and (row.get("open") or not stands.get("how")):
        return []  # that it is open still, or that the hero doesn't know, is told too
    if stands.get("how") == picture.FALLEN_OUT:
        return [plain.said(plain.STILL["quarrel"].format(name=name, other=them))]
    return [f"How it stands now between {name} and {them} you don't know."]


def _toward(simulation: Mapping[str, Any], npc_id: str, was: Mapping[str, Any], now: Mapping[str, Any]) -> list[str]:
    name, then, today = plain.named(simulation, npc_id), _s(was.get("hero")), _s(now.get("hero"))
    if not today:
        return [plain.said(f"how {name} feels about you, you don't know.")]
    before = f", and {STOOD[then]} when this began" if then and then != today else ""
    return [plain.said(STANDS[today].format(name=name) + before + ".")]


def _changed(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any], was: Mapping[str, Any],
             now: Mapping[str, Any], over: str) -> list[str]:
    npc_id, known = _s(story.get("npc_id")), C.meant(_l(story.get("chapters")))
    turned = [one for one in known if one["means"] in (M.ENDS, M.CHANGES, M.SO_FAR, M.GONE)]
    lines = [line for one in turned for line in plain.told_lines(simulation, one, npc_id)]
    if not lines and known:
        lines = ["It has come to no end that you have heard of. The last you heard:",
                 *plain.told_lines(simulation, known[-1], npc_id)]
    lines = lines or ["Nothing you have heard of has changed it."]
    lines += _between(simulation, row, npc_id, now, over)
    return lines if row.get("end") == C.DIED else [*lines, *_toward(simulation, npc_id, was, now)]


def _still(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any], now: Mapping[str, Any],
           over: str) -> list[str]:
    npc_id, day, end = _s(story.get("npc_id")), int(row.get("day") or 0), _s(row.get("end"))
    rows = [one for one in map(_d, _l(row.get("open"))) if one.get("what") != E.CELL]
    if lines := [line for one in rows if (line := plain.open_line(simulation, one, npc_id, day, still=True))]:
        step = next((far for one in rows if (far := _with_step(one, now).get("step"))), None)
        return [*lines, *(plain.told_lines(simulation, step, npc_id) if step else [])]  # and how far it got
    if over == C.SETTLED:
        return ["Nothing of it is left open."]
    if over == C.UNSAID:
        return ["What you heard of is over. If more has come of it, nobody has told you."]
    was = _was(simulation, _with_step(_d(row.get("about")), now), npc_id) if row.get("about") else ""
    if end == C.DIED:
        return [f"It was never settled, as far as you know: {was}."] if was else ["What they leave open you don't know."]
    return [f"When you last heard, {was}." if was else "", "How it stands now you don't know."]


def _part(simulation: Mapping[str, Any], story: Mapping[str, Any], now: Mapping[str, Any]) -> list[str]:
    npc_id = _s(story.get("npc_id"))
    name = plain.named(simulation, npc_id)
    deeds = [*map(_d, _l(_d(story.get("opened")).get("deeds"))), *map(_d, _l(now.get("did")))]
    stood_by = part.sided(story)
    if not stood_by and not any(deed.get("move") in opening.SIDING for deed in deeds):
        by_road = any(_d(event.get("cause")).get("kind") == causes.ROAD for event in C.meant(_l(story.get("chapters")))
                      if event.get("kind") == E.OVER)
        # who opened the road again nothing keeps: it may have been the hero
        return ["You knew of it. It was the road that settled it." if by_road else "You knew of it, and let it be."]
    lines = [plain.look_back(story)] if stood_by else []
    for event in C.meant(_l(story.get("chapters")), all_of_them=True):
        if _l(_d(event.get("hero")).get("sides")) and len(lines) <= DEEDS_MOST:
            lines += plain.told_lines(simulation, event, npc_id)
    for deed in deeds:
        move = _s(deed.get("move"))
        text = DID.get(move, "") if deed.get("coins") or move not in ("gift", "lend") else ""
        lines.append((text or SIDED.get(_s(deed.get("side")), "")).format(
            name=name, sum=plain.coins_of(simulation, deed.get("coins")),
            other=plain.named(simulation, deed.get("with"))))
    return lines


def upto(story: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, Any]:
    """The story as it stood when chapter ``row`` was made: its chapters up to this one, this one with them, and what
    the hero did in it. A story that is over keeps those before its last as ``earlier``."""
    held = [_d(one) for one in _l(story.get("chapters")) or _l(story.get("earlier"))]
    return {**story, "chapters": [*(one for one in held if int(one.get("n") or 0) < int(row.get("n") or 0)), dict(row)],
            "sides": _l(story.get("sides")) if row.get("end") else [], "did": _l(_d(row.get("now")).get("did"))}


def answers(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, list[str]]:
    """What the hero knows by way of answer to each question, in plain lines, for the last chapter ``row`` of ``story``.
    One that began before pictures were taken is answered without a comparison."""
    story = upto(story, row)
    was, now = _d(_d(story.get("opened")).get("picture")), _d(row.get("now"))
    over = C.known_over(C.meant(_l(story.get("chapters"))))
    found = {WHERE: _where(simulation, story, row, was, now), CHANGED: _changed(simulation, story, row, was, now, over),
             OPEN: _still(simulation, story, row, now, over), PART: _part(simulation, story, now)}
    return {key: list(dict.fromkeys(line for line in lines if line)) for key, lines in found.items()}


__all__ = ["CHANGED", "OPEN", "PART", "QUESTIONS", "WHERE", "answers", "upto"]

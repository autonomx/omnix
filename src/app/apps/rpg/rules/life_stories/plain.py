"""A chapter in code's plain words (docs/rpg/design/life-stories.md, section 4, *Telling it*). Pure.

``told_lines`` says each thing that happened as the hero knows it, and ``open_line`` what is open now: both are what the
brief for the chapter's writer is made of. ``chapter_text`` puts them together as a chapter by itself, which is used
only when no model can be reached. Every line is read from the chapter's own row, which holds only what the hero knows
(``chapters.told_of``), so nothing here can say more.

The hero's part is said by ``part.says`` alone, in ``PART``: *because* only where the record names what they did.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.life_stories import causes, chapters as C, opening, part
from app.apps.rpg.rules.life_stories import events as E

SOMEONE = "someone"
PART = {"with_help": "With your help, ", "in_spite": "In spite of what you did, ",
        "not_enough": "You helped, and it wasn't enough.", "against": "You were against it.",
        "not_needed": "You helped, and in the end it wasn't needed."}
BECAUSE = {"turned": "Because you turned {whom} from it, it came to nothing.",
           "answered": "Because you saw to what it was for, there was no need of it.",
           "stopped": "Because you stopped them, it came to nothing.",
           "doubt": "They gave it up because they no longer trusted you with it.",
           "absent": "They waited for you, and gave it up.",
           "there": "With you there, one of them couldn't come, and it came to nothing.",
           "spoiled": "Because of what you did to it, it came to nothing.",
           "warned": "Because you warned the one it was aimed at, it was seen to before they came.",
           "watch": "Because you told the watch, the watch was waiting for them."}
CAME = {"worked": "it was done.", "partly": "some of it was done."}
SETTLED = {("owes", "forgiven"): "What {name} owed has been forgiven.", ("owes", "lapsed"): "Nobody asks {name} for the money now.",
           "owes": "What {name} owed is paid.", ("short", "lapsed"): "{name} no longer needs the coin.",
           "short": "{name} got the coin they needed.",
           ("wants_out", "lapsed"): "{name} has made peace with their work.",
           "wants_out": "{name} is out of the work they wanted to leave.",
           ("wronged", "lapsed"): "{name} has let go of the wrong done to them.",
           "wronged": "The wrong done to {name} has been answered.",
           ("missing", "lapsed"): "{name} looks for {other} no longer.", "missing": "{name} knows where {other} is.",
           ("quarrel", "lapsed"): "Nothing more is said of the quarrel between {name} and {other}.",
           "quarrel": "{name} and {other} have made it up."}
BEGAN = {"short": "{name} is short of coin.", "owes": "{name} owes {other} money.",
         "wants_out": "{name} wants out of their work.", "wronged": "Someone has done {name} wrong.",
         "missing": "{name} doesn't know where {other} is.", "quarrel": "{name} and {other} have fallen out."}
STILL = {"short": "{name} is still short of coin.", "owes": "{name} still owes {other} money.",
         "wants_out": "{name} still wants out of their work.", "wronged": "The wrong done to {name} is still unanswered.",
         "missing": "{name} still doesn't know where {other} is.",
         "quarrel": "{name} and {other} still haven't made it up."}
WISHES = {"reached": "{name} has what they wanted: {what}.", "changed": "What {name} wants now is {what}.",
          "set_aside": "{name} has set aside what they wanted: {what}.",
          "given_up": "{name} has given up what they wanted: {what}.",
          "unfulfilled": "{name} never had what they wanted: {what}."}
WORK = {"stall": "{name} keeps a stall of their own now.", "hand": "{name} works for {other} now.",
        "none": "{name} has left their work."}
LOANS = {("made", True): "You lent {name} {sum}.", ("made", False): "{name} lent you {sum}.",
         ("repaid", True): "{name} has paid you back.", ("repaid", False): "You have paid {name} back.",
         ("broken", True): "{name} has not paid you back.", ("broken", False): "You have not paid {name} back."}
DEEDS = {part.FOR: "You have helped with it.", part.AGAINST: "You have stood against it."}
ENDS = {C.MOVED: "That is as far as you can follow it.", C.DIED: "That is where their story ends.",
        C.HELD: "It may be long before they are out, and the rest can't be told until then.",
        C.SETTLED: "Nothing of it is left open.", C.FIFTH: "This is where it stands, and life goes on.",
        C.QUIET: "If more has come of it, nobody has told you.", C.ROOM: "What came after, you haven't followed."}
BACK = {(True, False): "Looking back, you helped.", (False, True): "Looking back, you stood against it.",
        (True, True): "Looking back, you helped, and you stood against it too.",
        (False, False): "Looking back, it went its way without you."}
ROADS = ", because the roads choke trade."  # in place of the full stop: two lines read as two things
CARES = "What matters to {name}: {goal}"
DOING = {"burgle": "breaking in somewhere", "venture": "opening a stall of their own",
         "revenge": "settling a grudge against you"}  # where the ledger's word for it is no doing
UNTOLD = "Nobody has told you what brought it about."


# -- names and sums ----------------------------------------------------------------------------------------------------

def named(simulation: Mapping[str, Any], npc_id: Any) -> str:
    """Their name, "you" for the hero and "someone" where nobody is known. The dead and the gone keep theirs."""
    if npc_id == E.HERO:
        return "you"
    return _s(_d(K.people(simulation).get(_s(npc_id))).get("name")) or SOMEONE


def _place(simulation: Mapping[str, Any], place_id: Any) -> str:
    return _s(_d(_d(_d(_sections.world_model_of(simulation)).get("locations")).get(_s(place_id))).get("name"))


def _sum(simulation: Mapping[str, Any], total: Any) -> str:
    from app.apps.rpg.rules.economy.trade import coins

    return coins(int(total or 0), simulation)


def _said(text: str) -> str:
    return text[:1].upper() + text[1:]


def _wish(simulation: Mapping[str, Any], wants: Any, of: Any) -> str:
    from app.apps.rpg.rules.aspirations.view import words

    return words(simulation, {"wants": wants, "of": _d(of)}) if wants else ""


# -- what happened -----------------------------------------------------------------------------------------------------

def _plan(simulation: Mapping[str, Any], event: Mapping[str, Any]) -> list[str]:
    from app.apps.rpg.rules.undertakings.card import ENDED, WHY_ENDED
    from app.apps.rpg.rules.undertakings.finding import WHAT

    who, how, end = _l(event.get("who")), _s(event.get("how")), _d(event.get("end"))
    name, what = named(simulation, who[0] if who else ""), {**WHAT, **DOING}.get(_s(event.get("what")), "")
    out = [_said(f"{name} had set about {what}." if what else
                 f"{name} had something in hand, and you don't know what it was.")]
    says = part.says(event)
    by = _s(_d(event.get("hero")).get("caused")) if "because" in says else ""
    out += [_part_line(word, how, by, "them" if len(who) == 1 else "one of them") for word in says]
    if by or "not_needed" in says:
        return out
    if not {"with_help", "in_spite"} & set(says):
        out.append(ENDED.get(how, "It is over."))
    out.append(next((WHY_ENDED[key] for key in WHY_ENDED if key in end), ""))
    return out


def _part_line(word: str, how: str, by: str, whom: str) -> str:
    if word == "because":
        return BECAUSE.get(by, "").format(whom=whom)
    return PART[word] + (CAME.get(how, "it was done.") if word in ("with_help", "in_spite") else "")


def _over(simulation: Mapping[str, Any], event: Mapping[str, Any], name: str) -> list[str]:
    kind, how, cause = _s(event.get("what")), _s(event.get("how")), _d(event.get("cause"))
    text = SETTLED.get((kind, how)) or SETTLED.get(kind) or "Something that weighed on {name} is over."
    if cause.get("kind") == causes.ROAD:
        text = "Trade is on the roads again, and {name} is no longer short of coin."
    hero = _d(event.get("hero"))
    lent = cause.get("kind") == causes.LOAN
    by = (f"You {'lent' if lent else 'gave'} the coin for it"
          + (f", {_sum(simulation, hero['coins'])}." if hero.get("coins") else ".")) if hero.get("caused") else ""
    return [by, _said(text.format(name=name, other=named(simulation, event.get("about"))))]


def _began(simulation: Mapping[str, Any], event: Mapping[str, Any], name: str) -> list[str]:
    text = BEGAN.get(_s(event.get("what")), "Something new weighs on {name}.")
    line = _said(text.format(name=name, other=named(simulation, event.get("about"))))
    return [_of_the_road(line) if _d(event.get("cause")).get("kind") == causes.ROAD else line]


def _of_the_road(line: str) -> str:
    return line.removesuffix(".") + ROADS


def _death(simulation: Mapping[str, Any], event: Mapping[str, Any], name: str, npc_id: str) -> list[str]:
    tie = _s(_d(event.get("kin")).get(npc_id))
    return [_said(f"{name} has died."), f"They were {named(simulation, npc_id)}'s {tie}." if tie else ""]


def _character(event: Mapping[str, Any], name: str) -> list[str]:
    from app.apps.rpg.rules.character.telling import step_words

    words = step_words(_s(event.get("how")), event.get("was"), event.get("now"))
    return [_said(f"{name} is {words} now.") if words else _said(f"{name} has changed.")]


def told_lines(simulation: Mapping[str, Any], event: Mapping[str, Any], npc_id: str) -> list[str]:
    """What one event of a chapter was, as the hero knows it, in the story of ``npc_id``."""
    kind, how, who = _s(event.get("kind")), _s(event.get("how")), _l(event.get("who"))
    if kind == E.FOLD:
        return [line for one in _l(event.get("parts")) for line in told_lines(simulation, _d(one), npc_id)]
    if kind == E.PLAN:
        return [line for line in _plan(simulation, event) if line]
    name = named(simulation, who[0] if who else event.get("of"))
    if kind == E.OVER:
        lines = _over(simulation, event, name)
    elif kind == E.NEW:
        lines = _began(simulation, event, name)
    elif kind == E.COIN:
        gift, total = _d(event.get("cause")).get("kind") == causes.GIFT, _sum(simulation, event.get("sum"))
        lines = [_said(f"You gave {name} {total} toward what they needed." if gift else
                       f"You put {total} toward what {name} had in hand.")]
    elif kind == E.LOAN:
        text = LOANS.get((how, event.get("by") == E.HERO), "")
        lines = [_said(text.format(name=name, sum=_sum(simulation, event.get("sum"))))]
    elif kind == E.HOME:
        left = _place(simulation, event.get("left"))
        lines = [_said(f"{name} doesn't live {f'in {left}' if left else 'here'} any more.")]
    elif kind == E.WORK:
        lines = [_said(WORK.get(how, WORK["none"]).format(name=name, other=named(simulation, event.get("to"))))]
    elif kind == E.CELL:
        lines = [_said(f"{name} has been locked up." if how == "in" else f"{name} is out of the cells.")]
    elif kind == E.WISH:
        what = _wish(simulation, event.get("what"), event.get("to"))
        lines = [_said(WISHES.get(how, "").format(name=name, what=what)) if what else
                 _said(f"Something {name} had long wanted has come out one way or the other.")]
    elif kind == E.DEATH:
        lines = _death(simulation, event, name, npc_id)
    else:
        lines = _character(event, name)
    return [line for line in [*lines, UNTOLD if event.get("untold") else ""] if line]


# -- what is open ------------------------------------------------------------------------------------------------------

def _due(days: int) -> str:
    if days < 0:
        return "and the day for it is past"
    return f"due in {days} days" if days > 1 else "due tomorrow" if days else "due today"


def open_line(simulation: Mapping[str, Any], one: Mapping[str, Any], npc_id: str, day: int, *, still: bool = False,
              said: bool = False) -> str:
    """One thing that is open now, with what is still needed for it: ``still`` where an earlier chapter had it, and
    only what is needed where this one has just ``said`` that it began."""
    from app.apps.rpg.rules.aspirations.nature import aspiration_of

    what, name = _s(one.get("what")), named(simulation, npc_id)
    if what == opening.TROUBLE:
        line = _said((STILL if still else BEGAN).get(_s(one.get("kind")), "Something weighs on {name}.").format(
            name=named(simulation, one.get("who")), other=named(simulation, one.get("about"))))
        line = _of_the_road(line) if one.get("road") and not still else line
        needs = f"It would take {_sum(simulation, one['sum'])}." if one.get("sum") else ""
        return " ".join(text for text in ("" if said else line, needs) if text)
    if what == opening.DEBT:
        owes, due = _sum(simulation, one.get("sum")), _due(int(one.get("due") or 0) - day)
        return _said(f"{name} owes you {owes}, {due}." if one.get("by") == E.HERO else f"You owe {name} {owes}, {due}.")
    if what == opening.WISH:
        words = _wish(simulation, one.get("wants"), aspiration_of(simulation, npc_id).get("of"))
        return _said(f"What {name} wants is {words}.") if words else ""
    return _said(f"{name} is locked up.")


TITLES = {"short": "Short of Coin", "owes": "What {name} Owes", "wants_out": "Wanting Out", "wronged": "A Wrong Done",
          "missing": "Someone Missing", "quarrel": "A Falling Out"}
OPEN_TITLES = {opening.WISH: "What {name} Wants", E.CELL: "Behind Bars"}
END_TITLES = {C.DIED: "The Death of {name}", C.MOVED: "{name} Is Gone", C.HELD: "Behind Bars", C.SETTLED: "How It Came Out",
              C.QUIET: "No More Was Heard", C.FIFTH: "Where It Stands", C.ROOM: "Where You Left It"}


def _title(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any]) -> str:
    lead = _d((_l(row.get("open")) or [{}])[0])
    text = END_TITLES.get(_s(row.get("end"))) or TITLES.get(_s(lead.get("kind"))) or OPEN_TITLES.get(_s(lead.get("what")))
    whose = lead.get("who") if lead.get("kind") in TITLES and not row.get("end") else story.get("npc_id")
    if not text and lead.get("what") == opening.DEBT:
        text = "What {name} Owes You" if lead.get("by") == E.HERO else "What You Owe {name}"
    return (text or "What Came of It").format(name=named(simulation, whose))


def look_back(story: Mapping[str, Any]) -> str:
    """What the hero did in it, for the last chapter."""
    sides = part.sided(story)
    return BACK[(part.FOR in sides, part.AGAINST in sides)]


def goal_of(simulation: Mapping[str, Any], story: Mapping[str, Any]) -> str:
    """What they care about in the world's own words: the goal chosen for the story, or the first they have that may
    be told."""
    from app.apps.rpg.rules.aspirations.view import goals_told

    told = {_s(row.get("goal_id")): _s(row.get("summary")) for row in sorted(
        goals_told(simulation, _s(story.get("npc_id"))),
        key=lambda row: (-int(row.get("priority") or 0), _s(row.get("goal_id"))))}
    return told.get(_s(story.get("goal"))) or next(iter(told.values()), "")


def _new(told: list[Any]) -> set[str]:
    """The troubles a chapter has just said began, and can name."""
    rows = [row for event in told for row in (_l(_d(event).get("parts")) or [event])]
    return {_s(_d(row).get("of")) for row in rows if _d(row).get("kind") == E.NEW and _d(row).get("what")}


def chapter_text(simulation: Mapping[str, Any], story: Mapping[str, Any], row: Mapping[str, Any]) -> dict[str, str]:
    """``{"title", "text"}`` of a chapter of ``story`` in code's words."""
    npc_id, day, new = _s(story.get("npc_id")), int(row.get("day") or 0), _new(_l(row.get("told")))
    lines = [line for event in _l(row.get("told")) for line in told_lines(simulation, _d(event), npc_id)]
    turns_on = [open_line(simulation, _d(one), npc_id, day, still=int(row.get("n") or 1) > 1, said=one.get("id") in new)
                for one in _l(row.get("open"))]
    if row.get("kind") == C.FIRST:
        if goal := goal_of(simulation, story):
            turns_on.append(CARES.format(name=named(simulation, npc_id), goal=goal[:1].lower() + goal[1:]))
        sides = {_s(_d(one).get("side")) for one in _l(_d(story.get("opened")).get("deeds"))}
        turns_on += [DEEDS[side] for side in (part.FOR, part.AGAINST) if side in sides and not lines]
    lines += [line for line in turns_on if line and line not in lines]
    if row.get("end"):
        lines += [ENDS[_s(row["end"])], look_back(story)]
    return {"title": _title(simulation, story, row), "text": " ".join(dict.fromkeys(line for line in lines if line))}


__all__ = ["chapter_text", "goal_of", "look_back", "named", "open_line", "told_lines"]

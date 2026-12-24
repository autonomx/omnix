"""How a change of character is told (docs/rpg/design/conduct-and-character.md, section 6: "How the hero finds out";
Q-800). Pure.

``line`` is for whoever writes the person's lines: in words, never by a leaning's name, and with the reason only where
nothing kept from the hero stands in it. Someone the hero hadn't spoken with by then has simply always been so.
``since`` is for their card, once the hero has noticed.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from app.apps.rpg.foundation.core.seasons import season_on
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import character_book as B
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.rules.character import now as N
from app.apps.rpg.rules.character import table as T
from app.apps.rpg.rules.dialogue import profiles as P

_TRAIT_WORDS: dict[str, tuple[str, str]] = {  # lower than they were; higher
    "warmth": ("slower to warm to anyone", "easier with people"),
    "caution": ("readier to take a chance", "more careful"),
    "greed": ("less taken up with money", "more taken up with money"),
    "candour": ("more guarded in what they say", "plainer in what they say"),
    "temper": ("slower to anger", "quicker to anger"),
}
_LEANING_WORDS: dict[str, dict[str, str]] = {  # what they are now, by the stance
    "mercy": {"for": "readier to let people off", "against": "hard on those who do wrong"},
    "honesty": {"for": "set on the truth being told", "against": "easy about a lie"},
    "law": {"for": "all for the law being kept", "against": "bitter about the law"},
    "freedom": {"for": "set against anyone being held or bound", "against": "all for people being kept in their place"},
    "gain": {"for": "out for what they can get", "against": "scornful of money-grubbing"},
    "loyalty": {"for": "set on standing by one's own", "against": "doubtful that anyone is owed loyalty"},
    "daring": {"for": "taken with boldness", "against": "out of patience with bravado"},
    "caution": {"for": "all for looking before one leaps", "against": "out of patience with faint hearts"},
}


def leaning_words(what: str, was: str, now: str) -> str:
    """What one step of a leaning made of them: "hard on those who do wrong", "no longer ..." for one they lost."""
    held = _LEANING_WORDS.get(what, {}).get(now or was, "")
    return held if now or not held else f"no longer {held}"


def _still_true(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Of the rows kept, the newest of each trait and leaning, unless what it did has been undone since."""
    steps = _d(row.get("temperament"))
    seen: set[str] = set()
    found: list[dict[str, Any]] = []
    rows = [_d(one) for one in _l(row.get("last"))]
    for one in rows:
        what = _s(one.get("what"))
        if not what or (what, isinstance(one.get("now"), int)) in seen:
            continue
        seen.add((what, isinstance(one.get("now"), int)))  # "caution" is a trait and a leaning both
        if isinstance(one.get("now"), int):
            if int(steps.get(what) or 0) * (int(one["now"]) - int(one.get("was") or 0)) <= 0:
                continue
        elif [old for old in rows if _s(old.get("what")) == what and not isinstance(old.get("now"), int)][-1].get(
                "was") == one.get("now"):
            continue  # taken up and lost again, or the other way about, both within what is kept: as they were
        found.append(one)
    return found


def step_words(what: str, was: Any, now: Any) -> str:
    """What one step made of them: "more careful" for a trait's number, a leaning's words for a stance."""
    if isinstance(now, int):
        lower, higher = _TRAIT_WORDS.get(what, ("", ""))
        return higher if now > int(was or 0) else lower
    return leaning_words(what, _s(was), _s(now))


def _words(one: Mapping[str, Any]) -> str:
    return step_words(_s(one.get("what")), one.get("was"), one.get("now"))


def _as_ever(simulation: Mapping[str, Any], npc_id: str, one: Mapping[str, Any]) -> str:
    """For someone the hero hadn't met by then: what they are, with no word of a change."""
    if isinstance(one.get("now"), int):
        what = _s(one.get("what"))
        return P.trait_word(what, N.person(simulation, npc_id).trait(what))
    words = _s(one.get("now")) and _words(one)
    return f"They are {words}." if words else ""


def _reason(simulation: Mapping[str, Any], npc_id: str, because: Mapping[str, Any]) -> str:
    """"their child Ada died", as follows "Since"; "" for what has none to tell."""
    event = _s(because.get("event"))
    if event in (T.KIN_KILLED, T.KIN_DIED):
        name = _s(_d(K.people(simulation).get(_s(because.get("of")))).get("name"))
        who = " ".join(part for part in ("their", _s(because.get("tie")) or "kin", name) if part)
        return f"the hero killed {who}" if event == T.KIN_KILLED else f"{who} died"
    if event in (T.GAVE_UP, T.REACHED):
        from app.apps.rpg.rules.aspirations.view import wants_hidden

        if wants_hidden(simulation, npc_id):
            return ""
        return "they gave up what they had long wanted" if event == T.GAVE_UP else "they got what they had long wanted"
    if event == T.YIELDED:
        from app.apps.rpg.rules.intrigue.rows import doer

        return f"{doer(simulation, npc_id, because)} beat them in a fight and let them go"
    return {T.CELLS: "they came out of the cells",
            T.ROBBED: "they were robbed", T.SPOILED: "their work was spoiled",
            T.QUARREL: "a quarrel of theirs was never mended",
            T.EXAMPLE: "they have travelled with the hero"}.get(event, "")


def _what_they_asked(simulation: Mapping[str, Any], npc_id: str) -> list[str]:
    """How what they asked of the hero came out: the facts the hero knows that their finished quests set, the latest
    three. Their description was written before it (the Vesper-9 playthrough: with her sister's account settled a week
    ago, Ines told the hero of the debt as if no one had touched it)."""
    asked = {_s(row.get("quest_id") or row.get("id")) for row in map(_d, _l(_d(_sections.quest_state_of(simulation)).get("quests")))
             if row.get("status") == "completed" and npc_id in (_s(row.get("giver_id")), _s(row.get("offered_by")))}
    came = [row for row in map(_d, _d(_sections.world_facts_of(simulation)).values()) if row.get("known") is True
            and _s(row.get("told")) and any(_s(row.get("source")).startswith(f"{quest}:") for quest in asked if quest)]
    return [_s(row["told"]) for row in sorted(came, key=lambda row: int(row.get("value_order") or 0))[-3:]]


def line(simulation: Mapping[str, Any], npc_id: str, secrets: Iterable[str]) -> str:
    """What has become of them, for whoever writes their lines; "" for someone who is as they were."""
    from app.apps.rpg.rules.secrets import names_a_secret

    kept = list(secrets)
    changed: list[str] = []
    ever: list[str] = []
    for one in _still_true(N.row_of(simulation, npc_id)):
        if one.get("spoken") is not True:
            ever.append(_as_ever(simulation, npc_id, one))
            continue
        words = _words(one)
        if not words:
            continue
        reason = _reason(simulation, npc_id, _d(one.get("because")))
        if reason and names_a_secret(reason, kept):
            reason = ""
        changed.append(f"Since {reason} they are {words}." if reason else f"Of late they are {words}.")
    changed += [told for told in _what_they_asked(simulation, npc_id) if not names_a_secret(told, kept)]
    if changed:
        changed.append("This came after the description of them and is truer than it.")
    return " ".join(part for part in (*ever, *changed) if part)


def since(simulation: Mapping[str, Any], npc_id: str) -> str:
    """"Changed since autumn", for their card, once the hero has spoken with them again; "" before that, and for
    someone they never knew otherwise."""
    from app.apps.rpg.rules.environment.calendar import season_label

    row = N.row_of(simulation, npc_id)
    noticed = _d(_d(N.part(simulation).get(B.NOTICED)).get(npc_id))
    if not row or not noticed:
        return ""
    last = [_d(one) for one in _l(row.get("last"))]
    back = int(row.get("times") or 0) - int(noticed.get("times") or 0)  # changed again since they noticed
    if not 0 <= back < len(last) or last[back].get("spoken") is not True:
        return ""
    calendar = _d(_d(_sections.environment_of(simulation)).get("calendar"))
    return f"Changed since {season_label(season_on(int(last[back].get('day') or 0), calendar), calendar).lower()}"


__all__ = ["leaning_words", "line", "since", "step_words"]

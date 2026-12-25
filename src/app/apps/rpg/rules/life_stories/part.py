"""The hero's part in what happened (docs/rpg/design/life-stories.md, section 4, *The hero's part*; Q-1004). Pure.

Two halves, both from the record: which side the hero was on, from what the plan keeps of what they did, and what came
of it. ``caused`` is the closed table of ends that are the hero's doing; every other end is not, however likely it
looks. ``says`` is what a chapter may say of the two together.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s

FOR, AGAINST = "for", "against"
SIDES = {"ask_in": FOR, "help": FOR, "answer_need": FOR, "gift": FOR, "lend_for": FOR, "act": FOR,
         "name_one": FOR, "carry": FOR, "speak_for": FOR, "bring_together": FOR,
         "pass_on": AGAINST, "passed_to": AGAINST,
         "turn": AGAINST, "spoil": AGAINST, "warn": AGAINST, "inform": AGAINST, "threaten": AGAINST, "stop": AGAINST,
         "take_bag": AGAINST}
HERO = "hero"
KEPT = ("move", "day", "coins", "refused", "believed")


def side_of(did: Mapping[str, Any]) -> str:
    """The side one thing the hero did in a plan puts them on; "" for neither."""
    side = SIDES.get(_s(did.get("move")), "")
    return "" if side == FOR and did.get("refused") else side  # asked, and turned away: no part in it


def acts(undertaking: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the hero did in it for it or against it, in order."""
    return [{**{key: one[key] for key in KEPT if one.get(key)}, "side": side_of(one)}
            for one in (_d(row) for row in _l(_d(undertaking.get("hero")).get("did"))) if side_of(one)]


def sides(done: Sequence[Mapping[str, Any]]) -> list[str]:
    """The sides they were on, in the order they took them."""
    return list(dict.fromkeys(_s(one.get("side")) for one in done if one.get("side")))


def sided(story: Mapping[str, Any]) -> list[str]:
    """The sides they were on, over the whole of a story, from what its chapters tell. One that is over keeps only its
    last chapter, and these."""
    events = [_d(event) for row in _l(story.get("chapters")) for event in _l(_d(row).get("told"))]
    events += [_d(one) for event in events for one in _l(event.get("parts"))]
    found = {_s(one) for one in _l(story.get("sides"))}
    found |= {_s(_d(deed).get("side")) for deed in [*_l(_d(story.get("opened")).get("deeds")),
                                                           *_l(story.get("did"))]}
    found |= {_s(side) for event in events for side in _l(_d(event.get("hero")).get("sides"))}
    return sorted(found - {""})


def caused(undertaking: Mapping[str, Any], cause: Mapping[str, Any], *, spoiled: Collection[str] = ()) -> str:
    """What the hero did that ended it, or "". ``spoiled`` are the steps marked as the hero's doing."""
    did = {_s(_d(one).get("move")): _d(one) for one in _l(_d(undertaking.get("hero")).get("did"))}
    if cause.get("turned"):
        return "turned"
    if cause.get("need_answered"):
        return "answered"
    if _s(cause.get("stopped")) == HERO:
        return "stopped"
    if cause.get("doubt"):
        return "doubt"
    if cause.get("hero_absent"):
        return "absent"
    if _s(cause.get("missed")) == HERO:
        return "there"
    if set(_l(cause.get("spoiled"))) & set(spoiled):
        return "spoiled"
    if cause.get("warned") and _d(did.get("warn")).get("believed"):
        return "warned"
    if cause.get("watch") and "inform" in did:
        return "watch"
    return ""


def says(event: Mapping[str, Any]) -> list[str]:
    """What a chapter may say of the hero's part in one event, in order: ``because`` (the hero's own act brought it),
    ``not_needed``, ``with_help``, ``not_enough``, ``in_spite``, ``against`` (that they were, and that it failed), or
    nothing."""
    hero = _d(event.get("hero"))
    sided = [_s(one) for one in _l(hero.get("sides"))]
    if hero.get("caused") == "doubt" and not hero.get("saw"):  # the hero never saw them ask: only that it was called off
        return []
    if hero.get("caused"):
        return [*([word for word in _plain(event, sided) if word not in ("against", "not_needed")] if len(sided) > 1
                  else []), "because"]
    return _plain(event, sided)


def _plain(event: Mapping[str, Any], sided: Sequence[str]) -> list[str]:
    if _s(event.get("kind")) not in ("plan", "wish") or event.get("kind") == "wish" and not _d(event.get("hero")).get("did"):
        return []
    if _d(event.get("end")).get("no_longer_needed"):
        return ["not_needed"] if FOR in sided else []
    worked = _s(event.get("how")) in ("worked", "partly", "agreed")
    words = {FOR: "with_help" if worked else "not_enough", AGAINST: "in_spite" if worked else "against"}
    return [words[side] for side in sided if side in words]


__all__ = ["AGAINST", "FOR", "SIDES", "acts", "caused", "says", "side_of", "sided", "sides"]

"""Version 78 (docs/rpg/design/life-stories-next.md, section 7): a life story is about one thing, its concern.

Each story gets the one it opened on, followed to what that has left behind since: else it would end on the first day
after the upgrade. Its turning points get what they mean for the concern. Those with no meaning leave the ones no
chapter has told; what a chapter has told stays, and so do its words. No picture is made up of a day gone by: such a
story's last chapter holds nothing against how things stood when it opened. What people want from life has steps from
now on (section 3), and their waits count from this day. Lessons under
way get where the two live.

Deterministic and idempotent.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access as _sections
from app.apps.rpg.foundation.state import kinship as K
from app.apps.rpg.foundation.state import life_stories_book as B
from app.apps.rpg.rules.life_stories import bearing as M
from app.apps.rpg.rules.life_stories import events as E
from app.apps.rpg.rules.life_stories import picture
from app.apps.rpg.foundation.state.settlements import settlement_of as town_of

_GONE = ("base", "people", "troubles")
_ENDS_BY = (E.OVER, E.HOME, E.CELL, E.DEATH)  # of a plan, coin or work it can't be told by now


class _Stories:
    def __init__(self, simulation: Mapping[str, Any]) -> None:
        from app.apps.rpg.rules.undertakings.need import known

        self.simulation, self.scene = simulation, M.Scene(simulation, simulation)
        self.heard: Collection[str] = frozenset(known(simulation))
        self.day = K.today(simulation)

    def concerns(self, story: Mapping[str, Any]) -> list[dict[str, Any]]:
        """What it opened on and what that has left behind, one after another."""
        opened = _d(story.get("opened"))
        out = [M.concern_of(_s(opened.get("kind")), _s(opened.get("id")), _d(opened.get("row")))]
        while len(out) <= M.PASSES and (left := M.left_by(out[-1], _s(story.get("npc_id")), self.simulation)):
            out.append(left)
        return out

    def with_meaning(self, event: Mapping[str, Any], concerns: Sequence[Mapping[str, Any]], npc_id: str
                     ) -> dict[str, Any]:
        """The event with what it means for the first of the concerns it means anything for."""
        for place, concern in enumerate(concerns):
            left = _s(concerns[place + 1]["id"]) if place + 1 < len(concerns) else ""
            ends = event.get("kind") in _ENDS_BY or event.get("kind") == E.WISH and event.get("how") in E.WISH_ENDS
            over = ends and not M.open_ids(concern, npc_id, self.simulation)
            answer, needs = M.means(concern, npc_id, event, self.scene, left, over)
            if answer:
                return {**event, "means": answer, **needs, **({"left": left} if answer == M.CHANGES and left else {})}
        return dict(event)

    def untold(self, events: Any, concerns: Sequence[Mapping[str, Any]], npc_id: str) -> list[dict[str, Any]]:
        """The events no text has told, those that mean something."""
        out = []
        for event in map(_d, _l(events)):
            if event.get("kind") != E.FOLD:
                out.append(self.with_meaning(event, concerns, npc_id))
                continue
            parts = [self.with_meaning(_d(one), concerns, npc_id) for one in _l(event.get("parts"))]
            parts = [{**one, "clear": True} if M.clear(one, self.heard) else one for one in parts if one.get("means")]
            if any(one.get("clear") for one in parts):
                out.append({**event, "parts": parts, "clear": True})
        return [event for event in out if event.get("means") or event.get("kind") == E.FOLD]

    def told(self, event: Mapping[str, Any], concerns: Sequence[Mapping[str, Any]], npc_id: str) -> dict[str, Any]:
        """What a chapter has told, with its meaning as far as the hero knew: nothing else of it changes."""
        if event.get("kind") == E.FOLD:
            return {**event, "parts": [self.told(_d(one), concerns, npc_id) for one in _l(event.get("parts"))]}
        found = self.with_meaning(event, concerns, npc_id)
        return {**event, "means": found["means"]} if found.get("means") and M.clear(
            {**found, "named": bool(event.get("what"))}, self.heard) else dict(event)

    def chapter(self, row: Mapping[str, Any], concerns: Sequence[Mapping[str, Any]], npc_id: str) -> dict[str, Any]:
        first = concerns[0]
        about = {"what": first["kind"], "id": first["id"]}
        if first["kind"] == M.TROUBLE:
            about |= {"kind": first["what"], "who": npc_id, "about": picture.whom(first["what"], first.get("about"))}
        elif first["kind"] == M.DEBT:
            about["by"] = E.HERO if any(one.get("id") == first["id"] and one.get("by") == E.HERO for one in map(
                _d, _l(row.get("open")))) else npc_id
        else:
            about["wants"] = first["what"]
        out = {**row, "about": about, "told": [self.told(_d(one), concerns, npc_id) for one in _l(row.get("told"))]}
        if row.get("events"):
            out["events"] = [self.with_meaning(_d(one), concerns, npc_id) for one in _l(row["events"])]
        return out

    def story(self, story: Mapping[str, Any]) -> dict[str, Any]:
        if story.get("concern") or not _s(_d(story.get("opened")).get("id")):
            return dict(story)
        npc_id, concerns = _s(story.get("npc_id")), self.concerns(story)
        out = {key: value for key, value in story.items() if key not in _GONE}
        out["opened"] = {key: value for key, value in _d(story["opened"]).items() if key != "around"}
        ids = [*M.begun_with(concerns[0]), *(one["id"] for one in concerns[1:])]
        out |= {"concern": concerns[-1], "ids": ids[-M.IDS_MOST:],
                "events": self.untold(story.get("events"), concerns, npc_id)}
        for key in ("chapters", "earlier"):
            if key in story:
                out[key] = [self.chapter(_d(row), concerns, npc_id) for row in _l(story[key])]
        if last := _d(story.get("last")):
            out["last"] = self.chapter(last, concerns, npc_id)
            if not _s(last.get("text")):
                out["last"]["now"] = picture.taken(self.simulation, npc_id, self.day)
        return out


def _wishes(simulation: Mapping[str, Any]) -> None:
    """A need that has had nobody begins to count on the day of the upgrade: else everyone in an older campaign would
    find nobody on one day."""
    from app.apps.rpg.foundation.state import aspirations_book as A

    part = _sections.aspirations_of(simulation)
    if isinstance(part, dict) and A.FROM not in part:
        kept = dict(part)
        part.clear()
        part.update({A.FROM: K.today(simulation), **kept})


def _lessons(simulation: Mapping[str, Any]) -> None:
    """Lessons break off when one of the two moves home, by where they lived when they began. An older lesson was always
    in the town both lived in: where it is held says which, also when one of them has moved since."""
    from app.apps.rpg.foundation.state import aspirations_book as A
    from app.apps.rpg.rules.aspirations.nature import settlement_of

    world = _d(_sections.world_model_of(simulation))
    for row in _d(_d(_sections.aspirations_of(simulation)).get(A.LESSONS)).values():
        if isinstance(row, dict) and "homes" not in row:
            town = "" if row.get("way") else town_of(world, _s(row.get("at")))
            row["homes"] = {npc: town or settlement_of(simulation, npc)
                            for npc in sorted((_s(row.get("teacher")), _s(row.get("pupil"))))}


def upgrade_life_stories(document: dict[str, Any]) -> dict[str, Any]:
    simulation = _sections.simulation_state_of(document)
    if isinstance(simulation, dict):
        _wishes(simulation)
        _lessons(simulation)
    kept = _sections.life_stories_of(simulation) if isinstance(simulation, dict) else None
    if not isinstance(kept, dict) or not kept:
        return document
    book, stories = B.part_of(kept), _Stories(simulation)
    kept.update({B.OPEN: stories.story(book[B.OPEN]) if book[B.OPEN] else {},
                 **{key: [stories.story(row) for row in book[key]] for key in (B.ASIDE, B.OVER)}})
    return document


__all__ = ["upgrade_life_stories"]

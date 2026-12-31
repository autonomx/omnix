"""What a quest's rewards are, said from what its world has already (docs/rpg/design/after-hollowmere-plan.md, 5): the
lines whose words leave no doubt by code (``reward_kinds``), the rest by a model.

The model says of each line what kind of thing it is, by the ids it is shown; this names what is new, works out every
sum of coin, writes the facts a right or a change needs and what answers to them, and holds the whole against the world
with the checks a release runs. What they refuse goes back, at most ``REPAIRS`` times; then what holds is proposed, and
of the rest it is said why not: those lines stay without a kind for the author to see to.

The model sees only what a player may read of the world. Pure but for the calls.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterator, Mapping
from typing import Any

from pydantic import BaseModel, ValidationError

from app.apps.rpg.foundation.safe_values import clean_text, safe_dict as _d, safe_list as _l
from app.apps.rpg.rules import currency
from app.apps.rpg.rules.interactions.gear import used_up
from app.apps.rpg.rules.quest.promises import NOTHING_REAL, told, unsaid
from app.apps.rpg.rules.secrets import without_secrets

from .contracts import WorldRevisionDocument
from .forge_call import Ask, Conversation, opening
from .forged_rewards import with_rewards
from .hidden_checks import KEPT_FROM_PLAYERS
from .lore_sections import lore_rows
from .old_story_drafting import story_digest, world_of
from .play_section_later import facts_read
from .play_sections_people import FactWrite
from .play_sections_quests import FactEffect
from .play_sections_rewards import QuestPromise
from .promise_checks import giving_nothing, lines_without_a_kind, permits_asked
from .published_finds import world_secrets
from .published_places import published_locations, published_routes
from .quest_objectives import STEP_COPPER, quests_as_played
from .reward_kinds import plain_promises
from .reward_prompts import CALL, THING_TYPES, ask_model
from .semantic_validation import play_section_release_findings
from .world_play_sections import QuestPlay, parse_play_sections

REPAIRS = 2
_SHOWN, _SAID = 80, 300
_MOST_STANDING, _MOST_PERCENT = 20, 50
_OFFERED = ("item", "coin", "standing", "right", "knowledge", "world", "story")


def quests_to_draft(canon: Mapping[str, Any]) -> list[str]:
    """The quests somebody still has to say something of: a line without a kind, or nothing real given."""
    return list(dict.fromkeys([*lines_without_a_kind(canon), *giving_nothing(canon)]))


class _Asked:
    """One quest as the model is asked of it: what it is shown, and what each id it may answer with stands for."""

    def __init__(self, revision: WorldRevisionDocument, world: Mapping[str, Any], quest_id: str, overview: str) -> None:
        canon = self.canon = revision.canon
        topology = dict(revision.topology or {})
        self.quest_id = quest_id
        self.lore = next((row for row in lore_rows(canon, "quests") if clean_text(row.get("id")) == quest_id), {})
        self.played = next((row for row in quests_as_played(canon, topology) if clean_text(row.get("id")) == quest_id), self.lore)
        sections = parse_play_sections(canon)[0]
        self.play = next((row for row in sections.quests if row.id == quest_id), None) or QuestPlay(id=quest_id)
        lines = unsaid({**self.lore, "promises": [{"line": row.line} for row in self.play.promises]})
        self.plain = plain_promises(canon, lines)
        self.lines = [" ".join(line.split())[:200] for line in
                      unsaid({"rewards": list(dict.fromkeys(filter(None, map(clean_text, lines)))), "promises": self.plain})]
        self.real = self.lore.get("pardon") or any(kind not in NOTHING_REAL for kind in (
            *(row.kind for row in self.play.promises), *(row["kind"] for row in self.plain)))
        if self.settled:
            return

        held = world_of(revision, world)
        kept = [*world_secrets(canon, topology), *(answer for rows in held.answers.values() for answer in rows)]

        def said(text: Any, most: int = _SAID) -> str:
            return " ".join(without_secrets(clean_text(text), kept).split())[:most]

        def named(rows: Iterator[Mapping[str, Any]], **more: str) -> list[dict[str, str]]:
            """``more``: what else is shown of each, as the row calls it."""
            return [{"id": clean_text(row.get("id")), "name": name, **{key: said(row.get(field), 80) for key, field in more.items()}}
                    for row in rows if clean_text(row.get("visibility")) not in KEPT_FROM_PLAYERS and clean_text(row.get("id"))
                    and (name := said(row.get("name") or row.get("title"), 120))][:_SHOWN]

        seen = story_digest(revision, world, held, overview)
        own = [*self.play.sets, *(row for step in self.play.steps if len(step.ways) == 1 for row in step.ways[0].sets)]
        read = facts_read(sections)
        self.choices = dict(self._choices())
        providers = [row for row in sections.providers if row.provider_id in held.people]
        self.offers = {f"{row.provider_id}|{offer.offer_key}": (row.provider_id, offer.offer_key)
                       for row in providers for offer in row.sells}
        locations = published_locations(dict(canon), topology, dict(revision.entity_manifest or {}).get("locations") or ())
        lists: dict[str, list[dict[str, Any]]] = {
            "people": [{key: row[key] for key in ("id", "name", "role")} for row in seen["people"] if not row.get("dead")],
            "groups": named(iter({clean_text(row.get("id")): row for row in (*map(_d, _l(canon.get("factions"))), *lore_rows(canon, "groups"))}.values())),
            "places": [{key: row[key] for key in ("id", "name")} for row in seen["places"]],
            "regions": named(iter(lore_rows(canon, "regions"))),
            "items": named(iter(lore_rows(canon, "items")), type="type"),
            "offers": [{"id": f"{row.provider_id}|{offer.offer_key}", "name": said(offer.name, 120),
                        "from": said(_d(held.people[row.provider_id]).get("name"), 120)}
                       for row in providers for offer in row.sells][:_SHOWN],
            "providers": [{"id": row.provider_id, "name": said(_d(held.people[row.provider_id]).get("name"), 120)}
                          for row in providers][:_SHOWN],
            "passes": [{"id": permit} for permit in sorted(permits_asked(published_routes(revision, canon, locations)))],
            "facts": [{"id": row.fact, "about": said(row.told), **({"changes_something": True} if row.fact in read else {})} for row in own],
        }
        self.ids = {name: {row["id"] for row in rows} for name, rows in lists.items()}
        self.kinds = {row["id"]: clean_text(row.get("type")) for row in lists["items"]}
        self.digest = {
            "world": {key: value for key, value in seen["world"].items() if key != "overview"} | {"overview": said(overview, 900)},
            "quest": {"name": said(self.lore.get("name") or self.lore.get("title")), "objective": said(self.lore.get("objective"), 600),
                      "summary": said(self.lore.get("summary"), 900),
                      "given_by": said(_d(held.people.get(clean_text(self.played.get("giver_id")))).get("name"), 120),
                      "steps": [said(_d(step).get("summary")) for step in _l(self.played.get("steps"))],
                      "questions": [said(_d(layer).get("question")) for layer in _l(self.lore.get("layers"))]},
            "lines": [{"line": number, "words": said(line)} for number, line in enumerate(self.lines, 1)],
            "given_already": [{"words": said(row["line"]), "kind": row["kind"]} for row in (
                *(row.model_dump() for row in self.play.promises), *self.plain)],
            "choices": [{"id": key, "is": said(what)} for key, (_, what) in self.choices.items()],
            **{name: rows for name, rows in lists.items() if rows},
        }

    @property
    def settled(self) -> bool:
        """Whether nobody has to be asked: every line has a kind, and something real is given."""
        return bool(not self.lines and self.real)

    def _choices(self) -> Iterator[tuple[str, tuple[dict[str, Any], str]]]:
        """The ways and endings a reward may be for. Steps made of a quest's own words have only tries, no choices."""
        for step in self.play.steps:
            if len(step.ways) > 1:
                for index, way in enumerate(step.ways):
                    does = way.told or ", ".join(f"{row.kind} {row.subject}" for row in way.conditions)
                    yield f"{step.id}/{index}", ({"step": step.id, "way": index}, f"{step.summary} ({does})")
        for layer in map(_d, _l(self.lore.get("layers"))):
            for ending in map(_d, _l(layer.get("endings"))):
                name = f"{clean_text(layer.get('id'))}/{clean_text(ending.get('id'))}"
                yield name, ({"ending": name}, clean_text(ending.get("label") or ending.get("told") or ending.get("id")))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")[:60].strip("-") or "quest"


def _whole(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return 0


class _Built:
    """A model's answer as the world holds it: the promises, the facts the quest leaves for them, and what reads those."""

    def __init__(self, asked: _Asked, answer: Mapping[str, Any]) -> None:
        self.asked, self.wrong = asked, []
        self.promises: list[dict[str, Any]] = []
        self.sets: list[dict[str, Any]] = []
        self.effects: list[dict[str, Any]] = []
        self.paid: set[str] = set()
        for number, row in enumerate(map(_d, _l(answer.get("rewards"))[:20]), 1):
            if problem := self._row(row):
                self.wrong.append(f"reward {number}: {problem}")
        self._tell_once()
        for number, line in enumerate(asked.lines, 1):
            if not self.wrong and not any(told(row["line"]) == told(line) for row in self.promises):
                self.wrong.append(f"line {number} has no reward")
        if not self.wrong and not asked.real and all(row["kind"] in NOTHING_REAL for row in self.promises):
            self.wrong.append("nothing the quest gives is real: say what one of its lines gives, or add one of its own as line 0")

    def _tell_once(self) -> None:
        """A line something comes of, or one already only said, needs no row that says it again."""
        real = {told(row["line"]) for row in self.promises if row["kind"] != "story"}
        kept: list[dict[str, Any]] = []
        for row in self.promises:
            if row not in kept and (row["kind"] != "story" or told(row["line"]) not in real):
                kept.append(row)
        self.promises = kept

    def without(self, problems: list[str]) -> _Built:
        """What is left when every line a problem names is taken out, with the facts and effects only those needed."""
        self.promises = [row for row in self.promises if not any(f"“{row['line']}”" in problem for problem in problems)]
        needed = {row.get("fact") for row in self.promises}
        self.sets = [row for row in self.sets if row["fact"] in needed]
        self.effects = [row for row in self.effects if set(row["when"]) <= needed]
        self.wrong = []
        return self

    def _fact(self, told_as: str) -> str:
        """A fact of this quest's own for one reward, in what the quest leaves."""
        taken = {row.fact for row in self.asked.play.sets} | {row["fact"] for row in self.sets}
        number = next(number for number in range(1, 100) if f"reward:{_slug(self.asked.quest_id)}:{number}" not in taken)
        fact = f"reward:{_slug(self.asked.quest_id)}:{number}"
        self.sets.append({"fact": fact, "value": True, "told": told_as})
        return fact

    def _row(self, row: Mapping[str, Any]) -> str:
        """One reward added; what is wrong with it, else ""."""
        number, kind = _whole(row.get("line")), clean_text(row.get("kind"))
        if number < 0 or number > len(self.asked.lines):
            return f"there is no line {number}"
        line = self.asked.lines[number - 1] if number else " ".join(clean_text(row.get("words")).split())[:200]
        if not line:
            return "line 0 is a reward of its own, and needs its words"
        if kind not in _OFFERED:
            return f"{kind or 'nothing'} is no kind of reward"
        only, chosen = clean_text(row.get("only_for")), {}
        if only:
            if only not in self.asked.choices:
                return f"only_for names no choice of the quest: {only}"
            chosen = self.asked.choices[only][0]
        what = getattr(self, f"_{kind}")(row, line, number)
        if isinstance(what, str):
            return what
        if chosen and what.get("fact", "").startswith("reward:"):
            return "a right, a change or something learned that is new can't be for one choice alone: give it for all, or as story"
        self.promises.append({"line": line, "kind": kind, **chosen, **what})
        return ""

    def _made(self, row: Mapping[str, Any], permit: str = "") -> dict[str, Any] | str:
        made = _d(row.get("thing"))
        name, kind = clean_text(made.get("name"))[:80], clean_text(made.get("type"))[:40]
        if not name or not kind:
            return "a new thing needs a name and a type"
        if not permit and kind.casefold() not in THING_TYPES:
            return f"{kind} is no type of thing: one of {', '.join(THING_TYPES)}, or the reward is no item"
        if kind.casefold() == "potion" and not clean_text(made.get("use")):
            return f"nothing comes of drinking {name}: say what its use is, or the reward is no item"
        base = f"item:{_slug(self.asked.quest_id)}-{_slug(name)}"
        taken = {clean_text(_d(promise.get("thing")).get("id")) for promise in self.promises} | {
            promise.thing.id for promise in self.asked.play.promises if promise.thing is not None}
        thing_id = next(name for name in (base, *(f"{base}-{more}" for more in range(2, 100))) if name not in taken)
        spent = ("use",) if used_up(kind.casefold()) else ()  # what using a coat or a lantern does is no rule's
        return {"id": thing_id, "name": name, "type": kind, **{key: text for key in ("effect", *spent)
                                                              if (text := clean_text(made.get(key))[:60 if key == "use" else 300])},
                **({"permit": permit} if permit else {})}

    def _item(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        item, quantity = clean_text(row.get("what")), min(20, max(1, _whole(row.get("quantity")) or 1))
        many = {"quantity": quantity} if quantity > 1 else {}
        if item:
            return {"item": item, **many} if item in self.asked.ids["items"] else f"{item} is none of items"
        thing = self._made(row)
        return thing if isinstance(thing, str) else {"thing": thing, **many}

    def _coin(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        runs = currency.runs_in(currency.units(self.asked.canon), line)
        if told(line) in self.paid:
            return "a line pays coin once"
        if runs and not number:
            return "say no sum of money: the game works it out"
        self.paid.add(told(line))
        return {"copper": sum(amount for _, _, amount in runs) or STEP_COPPER * max(1, len(_l(self.asked.played.get("steps"))))}

    def _standing(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        whose, by = clean_text(row.get("what")), max(-_MOST_STANDING, min(_MOST_STANDING, _whole(row.get("amount"))))
        if not by:
            return "standing needs an amount other than 0"
        for key, ids in (("person", "people"), ("group", "groups")):
            if whose in self.asked.ids[ids]:
                return {key: whose, "by": by}
        return f"{whose or 'nobody'} is none of people or groups"

    def _right(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        offer, opens = clean_text(row.get("what")), clean_text(row.get("opens"))
        if opens:
            if opens not in self.asked.ids["passes"]:
                return f"{opens} is none of passes"
            thing = self._made(row, opens)
            return thing if isinstance(thing, str) else {"thing": thing}
        if offer not in self.asked.ids["offers"]:
            return f"{offer or 'nothing'} is none of offers"
        provider, key = self.asked.offers[offer]
        days = max(0, min(90, _whole(row.get("days"))))
        fact = self._fact("")
        self.effects.append({"when": {fact: True}, "waive": {"provider": provider, "offer": key, "why": line[:120],
                                                             **({"days": days} if days else {})}})
        return {"fact": fact}

    def _knowledge(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        what, text = clean_text(row.get("what")), clean_text(row.get("text"))[:600]
        if what in self.asked.ids["facts"]:
            return {"fact": what}
        if what:
            known = any(what in self.asked.ids[ids] for ids in ("people", "places", "groups", "items"))
            return {"entry": what} if known else f"{what} is nothing you were shown"
        return {"fact": self._fact(text)} if text else "knowledge needs what is told of, or its text"

    def _world(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        what, text, percent = clean_text(row.get("what")), clean_text(row.get("text"))[:400], _whole(row.get("amount"))
        if what in self.asked.ids["facts"]:
            return {"fact": what}
        effect: dict[str, Any]
        if what in self.asked.ids["places"] and text:
            effect = {"place": {"location": what, "line": text}}
        elif (seller := what in self.asked.ids["providers"]) or what in self.asked.ids["regions"]:
            if not percent:
                return "a change of prices needs an amount other than 0"
            effect = {"price": {"provider" if seller else "region": what, "why": line[:120],
                                "percent": max(-_MOST_PERCENT, min(_MOST_PERCENT, percent))}}
        else:
            return f"{what or 'nothing'} is no place with a text, provider, region or fact of the quest"
        fact = self._fact("")
        self.effects.append({"when": {fact: True}, **effect})
        return {"fact": fact}

    def _story(self, row: Mapping[str, Any], line: str, number: int) -> dict[str, Any] | str:
        return {}


def _shaped(kind: type[BaseModel], rows: list[dict[str, Any]], wrong: list[str]) -> list[dict[str, Any]]:
    """The rows as the world's own, or what is too long, missing or of no such kind."""
    shaped = []
    for row in rows:
        try:
            shaped.append(kind.model_validate(row).model_dump(mode="json", exclude_none=True))
        except ValidationError as exc:
            wrong.extend(f"{' '.join(map(str, error['loc']))}: {error['msg']}" for error in exc.errors()[:5])
    return shaped


def _drafted(asked: _Asked, built: _Built | None) -> tuple[dict[str, Any], list[str]]:
    """What was said of the quest, in the world's own shapes, and what of it is in none."""
    wrong = list(built.wrong) if built else []
    promises = [*asked.plain, *(built.promises if built else [])]
    made = {"quest_id": asked.quest_id, "promises": _shaped(QuestPromise, promises, wrong)}
    if len(promises) + len(asked.play.promises) > 20:
        wrong.append("a quest has at most twenty rewards")
    if built and built.sets:
        made["sets"] = _shaped(FactWrite, built.sets, wrong)
        if len(built.sets) + len(asked.play.sets) > 8:
            wrong.append("too many rights, changes and things learned: at most a few of those are new")
    if built and built.effects:
        made["fact_effects"] = _shaped(FactEffect, built.effects, wrong)
    return made, wrong


def _in_words(problems: list[str]) -> str:
    return "; ".join(re.sub(r"^play_section_\w+:\w+:", "", row) for row in problems[:6]) + "."


def draft_rewards(revision: WorldRevisionDocument, world: Mapping[str, Any], quest_id: str, *, overview: str = "",
                  ask: Ask | None = None) -> dict[str, Any]:
    """``{"proposal": {"quest_id", "promises", "sets", "fact_effects"} or None, "refused": what of it holds not, "route"}``.
    ``RewardsUnavailable`` when a model is needed and none answers; ``KeyError`` for a quest the world lacks."""
    asked = _Asked(revision, world, quest_id, overview)
    if not asked.lore:
        raise KeyError(f"quest_not_found:{quest_id}")
    before = set(play_section_release_findings(revision, world))

    def refused(made: Mapping[str, Any]) -> list[str]:
        after = revision.model_copy(update={"canon": with_rewards(revision.canon, made)})
        return [row for row in dict.fromkeys(play_section_release_findings(after, world)) if row not in before]

    route: dict[str, Any] = {}
    if asked.settled:
        made, wrong = _drafted(asked, None)
        why = _in_words(problems) if (problems := wrong or refused(made)) else ""
        return {"proposal": made if made["promises"] and not why else None, "refused": why, "route": route}
    conversation: Conversation = opening(CALL, json.dumps(asked.digest, ensure_ascii=False, sort_keys=True))
    why = ""
    for _ in range(1 + REPAIRS):
        answer = dict((ask or ask_model)("rewards", conversation))
        route = _d(answer.pop("_route", None)) or route
        built = _Built(asked, answer)
        made, wrong = _drafted(asked, built)
        problems = wrong or refused(made)
        if not problems:
            return {"proposal": made, "refused": "", "route": route}
        why = _in_words(problems)
        conversation = [*conversation, {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)},
                        {"role": "user", "content": f"It does not hold yet: {why} Answer the whole corrected JSON object, "
                                                    "naming only ids you were shown. What a line can't be, it "
                                                    "isn't: give that part another kind, \"story\" when there is none."}]
    made, wrong = _drafted(asked, built.without(problems))
    return {"proposal": made if made["promises"] and not wrong and not refused(made) else None, "refused": why[:400], "route": route}


__all__ = ["REPAIRS", "draft_rewards", "quests_to_draft"]

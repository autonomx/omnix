"""What a campaign still keeps back of its written words, old stories and hidden places, looked for in everything that
is sent (docs/rpg/design/finds-and-old-stories.md, section 8).

``canaries`` marks secrets that are never shown. These are shown in time, so they aren't marked: their own words are
looked for, and each is allowed from the turn section 8's table says, by the campaign as it stands after that turn. A
whole answer or prompt is judged at once, whatever part of it holds the words. The rules under test are not asked
what they withhold: the table is written out here again.

A person who knows a piece says it by the rule of their own fact, so the words of the world's facts and of what the
hero was told are taken out before a hidden place's name is looked for.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from app.apps.rpg.foundation.model_records import ModelCallRecord
from app.apps.rpg.foundation.safe_values import safe_dict as _d, safe_list as _l, safe_str as _s
from app.apps.rpg.foundation.state import access
from app.apps.rpg.rules import unfound

MIN_WORDS = 3  # the shortest line looked for: "The Cobbler's Loft" is one, "a cold hearth" is anybody's
OPENING = 60  # a longer text is known by its beginning too, so that a shortened one is found


@dataclass(frozen=True)
class Kept:
    what: str  # what it is and whose, for the failure
    words: str
    names_a_place: bool = False


def _plain(text: str) -> str:
    """Words only, whatever was escaped: a prompt holds JSON in a string."""
    text = re.sub(r"\\+u([0-9a-fA-F]{4})", lambda found: chr(int(found.group(1), 16)), text)
    words = re.findall(r"[^\W_]+", re.sub(r"\\+[nrt]", " ", text).casefold())
    return f" {' '.join(words)} "


def kept_back(simulation: Mapping[str, Any]) -> Iterator[Kept]:
    """Each line the player hasn't come to, by the second column of section 8's table."""
    world = _d(access.world_model_of(simulation))
    finds = _d(access.finds_of(simulation))
    was_read, begun = _d(finds.get("read")), _d(finds.get("stories"))
    for text_id, text in _d(world.get("texts")).items():
        if text_id not in was_read:
            yield Kept(f"{text_id}, unread", _s(_d(text).get("text")))
    for story in map(_d, _l(world.get("old_stories"))):
        story_id = _s(story.get("id"))
        record = _d(begun.get(story_id))
        held, known = _d(record.get("pieces")), "known_at" in record
        if not held and not known:
            yield Kept(f"{story_id}'s name", _s(story.get("name")))
        for piece in map(_d, _l(story.get("pieces"))):
            if _s(piece.get("id")) not in held:
                lines = [piece.get("log"), piece.get("line"), *(_d(row).get("line") for row in _l(piece.get("sources")))]
                yield from (Kept(f"{story_id}'s {piece.get('id')}, unfound", _s(line)) for line in lines)
        yield Kept(f"{story_id}'s truth", _s(story.get("truth")))
        if not known:
            yield Kept(f"{story_id}'s end, unknown", _s(story.get("told")))
            for row in map(_d, _l(story.get("comes_of_it"))):
                yield from (Kept(f"what comes of {story_id}", _s(row.get(key))) for key in ("line", "memory", "description"))
    for quest in _unopened(simulation, world):
        quest_id = quest.get("quest_id") or quest.get("id")
        steps = [_d(row) for row in _l(quest.get("steps"))]
        for line in (quest.get("title"), quest.get("objective"), *(row.get(key) for row in steps for key in ("summary", "told"))):
            yield Kept(f"{quest_id}, which an old story opens", _s(line))
    for place_id, place in unfound.hidden_places(world).items():
        yield Kept(f"{place_id}'s name, unfound", _s(place.get("name")), names_a_place=True)
        yield Kept(f"{place_id}'s id, unfound", place_id)
        yield Kept(f"{place_id}'s description, unfound", _s(place.get("description")))
        for row in map(_d, [*_l(place.get("spots")), *_l(place.get("inscriptions")), *_l(place.get("things"))]):
            yield Kept(f"{row.get('id')} in {place_id}, unfound", _s(row.get("name")))


def _unopened(simulation: Mapping[str, Any], world: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    """The quests that wait for what an old story brings to light: what they ask for would tell it. Not one the hero
    has or was offered already."""
    offered = {_s(_d(row).get("quest_id") or _d(row).get("id")) for row in _l(_d(access.quest_state_of(simulation)).get("quests"))
               if _d(row).get("status") != "held"}
    rows = world.get("quests")
    facts = _d(access.world_facts_of(simulation))
    waiting = {_s(_d(row).get("fact")) for story in _l(world.get("old_stories")) for row in _l(_d(story).get("comes_of_it"))}
    waiting = {fact for fact in waiting if fact and _d(facts.get(fact)).get("value") is not True}
    opened = {_s(_d(_d(row).get("quest")).get("opens")) for row in _l(world.get("fact_effects"))
              if any(_d(_d(row).get("when")).get(fact) is True for fact in waiting)}
    for quest in map(_d, rows.values() if isinstance(rows, Mapping) else _l(rows)):
        quest_id = _s(quest.get("quest_id") or quest.get("id"))
        if quest_id not in offered and (quest_id in opened or any(
                _d(quest.get("requires")).get(fact) is True for fact in waiting)):
            yield quest


def _said(simulation: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """What may name a hidden place already: to the player, the texts they read and the facts they were told; to a
    model, every fact somebody knows, since it is sent with the person whose it is."""
    world = _d(access.world_model_of(simulation))
    told = _d(_d(access.dialogue_of(simulation)).get("known_facts"))
    heard, facts = [], []
    for entry in map(_d, _l(world.get("knowledge"))):
        for row in map(_d, _l(entry.get("facts"))):
            facts.append(_s(row.get("text")))
            if _s(row.get("fact_id")) in map(_s, _l(told.get(_s(entry.get("npc_id"))))):
                heard.append(facts[-1])
    was_read = _d(_d(access.finds_of(simulation)).get("read"))
    heard += [_s(_d(text).get("text")) for text_id, text in _d(world.get("texts")).items() if text_id in was_read]
    return heard, facts


def found_in(text: str, simulation: Mapping[str, Any], *, prompt: bool = False) -> list[str]:
    """What of the campaign's kept words ``text`` holds."""
    body = _plain(text)
    heard, facts = _said(simulation)
    told = " ".join(map(_plain, heard))
    without_facts = body
    for fact in facts if prompt else ():
        without_facts = without_facts.replace(_plain(fact).strip() or "\0", " ")
    found = []
    for kept in kept_back(simulation):
        words = _plain(kept.words)
        if len(words.split()) < MIN_WORDS:
            continue
        if kept.names_a_place and words in told:
            continue
        inside = without_facts if kept.names_a_place else body
        if words in inside or (len(words) > OPENING and words[:OPENING].rsplit(" ", 1)[0] + " " in inside):
            found.append(kept.what)
    return list(dict.fromkeys(found))


def strings(value: Any) -> Iterator[str]:
    """Every word of an answer, its keys among them: an id can be one."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            yield str(key)
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


@dataclass
class Watch:
    """One campaign's answers and prompts, each looked through as it comes."""

    simulation: Callable[[], Mapping[str, Any]]
    records: Callable[[], list[ModelCallRecord]]
    looked: int = 0
    leaks: list[str] = field(default_factory=list)
    lore: Callable[[], Mapping[str, Any]] = dict
    gone: Callable[[], bool] = bool  # whether the campaign was deleted meanwhile

    def answer(self, name: str, value: Any) -> None:
        """An answer to the player, with the prompts written since the last one."""
        simulation = self.simulation()
        self._note(name, found_in("\n".join(strings(value)), simulation))
        self.prompts(simulation)

    def prompts(self, simulation: Mapping[str, Any] | None = None) -> None:
        records = self.records()
        waiting, self.looked = records[self.looked:], len(records)
        if waiting:
            now = simulation if simulation is not None else self.simulation()
            for record in waiting:
                self._note(f"the prompt of {record.kind}", found_in(_request(record), now, prompt=True))

    def _note(self, name: str, found: Iterable[str]) -> None:
        self.leaks += [f"{name}: {what}" for what in found]


def _request(record: ModelCallRecord) -> str:
    return "\n".join(_s(_d(row).get("content")) for row in _l(record.request.get("messages")))


def watch(play: Any, recording: Any) -> Watch:
    """Everything the campaign's client receives from now on, looked through."""
    from app.apps.rpg.session.persistence.session_records import load_session_from_postgres

    held = Watch(play.simulation, lambda: list(recording.records))

    def received(response: Any) -> None:
        response.read()
        if held.gone():
            return
        if "json" in response.headers.get("content-type", ""):
            held.answer(f"{response.request.method} {response.request.url.path}", response.json())

    play.client.event_hooks["response"].append(received)
    held.lore = lambda: _lore(play.stored())
    held.gone = lambda: load_session_from_postgres(play.session_id) is None
    held.answer("the campaign's lore at the start", held.lore())
    return held


def ended(held: Watch) -> list[str]:
    """What was sent too early, the lore as it stands at the end looked through as well."""
    if held.gone():
        return held.leaks
    held.answer("the campaign's lore at the end", held.lore())
    return held.leaks


def _lore(session: Mapping[str, Any]) -> dict[str, Any]:
    from app.apps.rpg.genesis.forge.campaign_lore_api import campaign_lore_payload

    return campaign_lore_payload(session)


__all__ = ["Kept", "Watch", "ended", "found_in", "kept_back", "strings", "watch"]

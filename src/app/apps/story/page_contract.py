"""A story page as the model writes it, and the deterministic check of what it claims (ST-2.1, ST-2.2).

The model returns one page as tagged blocks. Its reply is a proposal: this module decides who speaks
each line. A speaker must be in the project's cast or among the characters this reply proposes;
any other is kept on its line as ``attribution: "unverified"``. Proposed characters are capped and
cleaned, and every text field stays data: nothing here is ever followed as an instruction.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.providers.structured import StructuredContract, StructuredRetryBudget, StructuredSemanticError

from .contracts import CHARACTERS_MAX
from .world_state import FACT_TEXT_MAX, FACT_TITLE_MAX, NOW_MAX, STORY_CHANGES_MAX

#: Characters one page may propose; more than this are dropped and their lines are unverified.
NEW_CHARACTERS_MAX = 4
SUGGESTED_MOVES_MAX = 3
PAGE_BLOCKS_MAX = 200
BLOCK_TEXT_MAX = 4_000
NAME_MAX = 80
DESCRIPTION_MAX = 400
MOVE_MAX = 200
TITLE_MAX = 200
#: The rolling summary of the story so far that an interactive page carries forward (ST-3.3).
SUMMARY_MAX = 1_500
ID_MAX = 40

UNVERIFIED = "unverified"


class PageBlockReply(BaseModel):
    model_config = ConfigDict(extra="ignore")

    kind: Literal["narration", "dialogue"] = "narration"
    speaker_id: str | None = None
    text: str = ""


class NewCharacterReply(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = ""
    name: str = ""
    description: str = ""


class StoryChangeReply(BaseModel):
    """What a page changed for a character (their id) or the world (a title), in one sentence (ST-8)."""

    model_config = ConfigDict(extra="ignore")

    kind: Literal["character", "world"] = "world"
    id: str = ""
    title: str = ""
    text: str = ""
    #: The name the story revealed for a character known so far by a description (owner, 2026-12-04).
    name: str = ""


class StoryPageReply(BaseModel):
    """One page: never a whole story, so a reply is not cut off by its token limit."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    #: The player's action told as the story (ST-7.3): asked for only when they act as a character they play. It
    #: comes before ``blocks`` in the schema, so the reply is written after it.
    retelling: list[PageBlockReply] = Field(default_factory=list)
    blocks: list[PageBlockReply] = Field(min_length=1)
    new_characters: list[NewCharacterReply] = Field(default_factory=list)
    suggested_moves: list[str] = Field(default_factory=list)
    summary: str | None = None
    changes: list[StoryChangeReply] = Field(default_factory=list)


def _has_text(reply: StoryPageReply) -> None:
    if not any(block.text.strip() for block in reply.blocks):
        raise StructuredSemanticError("story page has no text")


STORY_PAGE_CONTRACT: StructuredContract[StoryPageReply] = StructuredContract(
    contract_id="story.page",
    version=1,
    output_model=StoryPageReply,
    semantic_validator=_has_text,
    temperature=0.8,
    max_tokens=4_096,
    # Fiction gains nothing from a thinking pass, and it costs seconds on every page.
    thinking=False,
)

#: A cut-off or malformed reply is asked for again within this budget; it is never saved.
STORY_PAGE_BUDGET = StructuredRetryBudget(
    max_provider_calls=3,
    max_transport_retries=1,
    max_format_downgrades=1,
    max_validation_regenerations=1,
    deadline_seconds=180.0,
)


@dataclass(frozen=True, slots=True)
class CheckedPage:
    title: str | None
    blocks: list[dict[str, Any]]
    new_characters: list[dict[str, Any]] = field(default_factory=list)
    suggested_moves: list[str] = field(default_factory=list)
    summary: str = ""
    changes: list[dict[str, Any]] = field(default_factory=list)
    retelling: list[dict[str, Any]] = field(default_factory=list)

    @property
    def unverified(self) -> int:
        return sum(1 for block in self.blocks if block.get("attribution") == UNVERIFIED)


_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_SPACES = re.compile(r"\s+")
_ID_CHARS = re.compile(r"[^a-z0-9_-]+")


def _clean_text(value: object, limit: int) -> str:
    """Paragraph text: control characters removed (line breaks kept), trimmed and capped."""
    return _CONTROL.sub("", str(value or "")).strip()[:limit].strip()


def _clean_line(value: object, limit: int) -> str:
    return _SPACES.sub(" ", _CONTROL.sub("", str(value or ""))).strip()[:limit].strip()


#: One line of model text, cleaned: for the other contracts of the story job (the outline).
clean_line = _clean_line


def _slug(value: object) -> str:
    return _ID_CHARS.sub("-", str(value or "").strip().lower()).strip("-")[:ID_MAX].strip("-")


def _key(value: object) -> str:
    return _clean_line(value, NAME_MAX).casefold()


#: A name as the cast matches it, and an id as a page makes one: to remember a dismissed character (ST-8).
name_key = _key
character_slug = _slug


_QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”")
_WORD = re.compile(r"\w")
_WORDS = re.compile(r"\w+")
#: The most blocks an action is retold in: an action is a few sentences, never a scene.
RETELLING_BLOCKS_MAX = 12
#: How much of a retold line must be the player's own words for it to stay: a line in the player's words keeps
#: them; a line the model made up for their character does not.
OWN_WORDS_SHARE = 0.8
#: Words a retelling changes when it turns told speech into spoken ("she'll speak with her lawyer" to "I'll speak
#: with my lawyer", "asks why she came" to "Why did you come?"): persons, auxiliaries and articles, not counted.
_GRAMMAR_WORDS = frozenset((
    "i me my mine myself we us our ours you your yours he him his she her hers they them their theirs "
    "do does did am is are was were be been will would ll shall should can could have has had a an the").split())


#: A paragraph of the reply that tells the retold action over again: most of its telling words (four letters or more)
#: are the retelling's. Measured on real replies, a repeat shares about three quarters, a paragraph that goes on
#: from the action a fifth at most.
RETOLD_AGAIN_SHARE = 0.6
RETOLD_AGAIN_MIN_WORDS = 8


def _telling_words(text: str) -> list[str]:
    return [word for word in _WORDS.findall(text.casefold()) if len(word) >= 4]


def _retold_again(text: str, retold: set[str]) -> bool:
    """Whether a narration paragraph of the reply tells the retold action again (its words are the retelling's)."""
    words = _telling_words(text)
    return len(words) >= RETOLD_AGAIN_MIN_WORDS and sum(word in retold for word in words) >= RETOLD_AGAIN_SHARE * len(words)


def _own_words(text: str, move: str) -> bool:
    """Whether ``text`` is said in the words of the player's ``move``: nearly every word of it is one of theirs."""
    said = [word for word in _WORDS.findall(text.casefold()) if word not in _GRAMMAR_WORDS]
    theirs = set(_WORDS.findall(move.casefold()))
    return bool(said) and sum(word in theirs for word in said) >= OWN_WORDS_SHARE * len(said)


def _spoken_parts(text: str) -> list[tuple[str, str]]:
    """A spoken line split into its quoted words and the narration around them (the dialogue tag).

    Only a line whose quotes all pair up is split, and only when words stand outside them; anything
    else stays one spoken line, as written.
    """
    if text.count('"') % 2 or text.count("“") != text.count("”"):
        return [("dialogue", text)]
    parts: list[tuple[str, str]] = []
    position = 0
    for match in _QUOTED.finditer(text):
        parts.append(("narration", text[position:match.start()]))
        parts.append(("dialogue", match.group(0)))
        position = match.end()
    parts.append(("narration", text[position:]))
    spoken = [part for part in parts if part[0] == "dialogue"]
    told = [(kind, piece.strip()) for kind, piece in parts if kind == "narration" and _WORD.search(piece)]
    if not spoken or not told:
        return [("dialogue", text)]
    return [(kind, piece.strip()) for kind, piece in parts
            if (kind == "dialogue" and piece.strip()) or (kind == "narration" and _WORD.search(piece))]


def check_page(reply: StoryPageReply, cast: Sequence[Mapping[str, Any]], *,
               without: str | None = None, dismissed: Sequence[str] = (), own_words: str | None = None) -> CheckedPage:
    """The page the reply describes, with each line's speaker decided against ``cast``.

    ``without`` is the id of the character the player plays (ST-7.2): only the player speaks for them, so a line
    the model gave them is left out whole, its dialogue tag with it, however the model named the speaker.

    ``dismissed`` holds the ``id:`` and ``name:`` keys of characters the writer dismissed (ST-8): the page may not
    bring them back, so their lines stay unverified and nothing is recorded for them.

    ``own_words`` is the action the player's character takes, when the reply retells it (ST-7.3): the retelling is
    the one place that character speaks, and only in the player's words, so a line of theirs there stays when it is
    said in the words of the action and is left out otherwise, and a paragraph of the reply that tells the action
    over again is left out. Without it, a retelling is not kept.
    """
    refused = set(dismissed)
    cast_ids = {str(character["id"]): str(character["id"]) for character in cast}
    ids = dict(cast_ids)
    names: dict[str, str] = {}
    for character in cast:
        for name in (character.get("name"), *(character.get("aliases") or [])):
            if _key(name):
                names.setdefault(_key(name), str(character["id"]))

    proposed: dict[str, str] = {}
    new_characters: list[dict[str, Any]] = []
    room = max(0, min(NEW_CHARACTERS_MAX, CHARACTERS_MAX - len(cast)))
    for item in reply.new_characters:
        name = _clean_line(item.name, NAME_MAX)
        raw_id = item.id.strip()
        if not name:
            continue
        if f"name:{_key(name)}" in refused or f"id:{raw_id}" in refused or f"id:{_slug(raw_id or name)}" in refused:
            continue
        existing = cast_ids.get(raw_id) or names.get(_key(name))
        if existing:
            # The cast already has them: their lines are theirs.
            proposed[raw_id] = existing
            continue
        if len(new_characters) >= room:
            continue
        base = _slug(raw_id) or _slug(name) or f"character-{len(new_characters) + 1}"
        new_id, suffix = base, 2
        while new_id in ids:
            new_id, suffix = f"{base}-{suffix}", suffix + 1
        ids[new_id] = new_id
        names.setdefault(_key(name), new_id)
        if raw_id:
            proposed[raw_id] = new_id
        new_characters.append({"id": new_id, "name": name,
                               "description": _clean_line(item.description, DESCRIPTION_MAX)})

    def speaker(value: str | None) -> str | None:
        raw = (value or "").strip()
        if not raw:
            return None
        return proposed.get(raw) or ids.get(raw) or names.get(_key(raw))

    def checked_blocks(items: Sequence[PageBlockReply], own: str | None) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []
        for item in items:
            text = _clean_text(item.text, BLOCK_TEXT_MAX)
            if not text:
                continue
            if item.kind == "narration":
                blocks.append({"kind": "narration", "text": text})
                continue
            speaker_id = speaker(item.speaker_id)
            # Unknown speakers are kept as the model named them, for the writer to see, and flagged.
            named = _slug(item.speaker_id)
            parts = _spoken_parts(text)
            if without and (speaker_id or named) == without and not (
                    own is not None and all(_own_words(piece, own) for kind, piece in parts if kind == "dialogue")):
                continue
            line = ({"speaker_id": speaker_id} if speaker_id
                    else {**({"speaker_id": named} if named else {}), "attribution": UNVERIFIED})
            for kind, piece in parts:
                blocks.append({"kind": "dialogue", **line, "text": piece} if kind == "dialogue"
                              else {"kind": "narration", "text": piece})
        return blocks

    blocks = checked_blocks(reply.blocks[:PAGE_BLOCKS_MAX], None)
    retelling = (checked_blocks(reply.retelling, own_words)[:RETELLING_BLOCKS_MAX]
                 if own_words and without else [])
    if retelling:
        # The reply goes on from the action: a paragraph that tells it over again is left out.
        retold = {word for block in retelling for word in _telling_words(block["text"])}
        blocks = [block for block in blocks if block["kind"] != "narration" or not _retold_again(block["text"], retold)]

    moves: list[str] = []
    for move in reply.suggested_moves:
        text = _clean_line(move, MOVE_MAX)
        if text and text.casefold() not in {seen.casefold() for seen in moves}:
            moves.append(text)
    return CheckedPage(title=_clean_line(reply.title, TITLE_MAX) or None, blocks=blocks,
                       new_characters=new_characters, suggested_moves=moves[:SUGGESTED_MOVES_MAX],
                       summary=_clean_line(reply.summary, SUMMARY_MAX),
                       changes=_checked_changes(reply.changes, speaker), retelling=retelling)


def _checked_changes(changes: Sequence[StoryChangeReply], speaker: Any) -> list[dict[str, Any]]:
    """The changes a page proposed (ST-8), kept only when they name what they change: a character of the cast
    or of this page, or a world entry with a title. One entry per character or fact; the last one counts."""
    kept: dict[tuple[str, str], dict[str, Any]] = {}
    for change in changes:
        if change.kind == "character":
            character_id = speaker(change.id)
            text = _clean_line(change.text, NOW_MAX)
            name = _clean_line(change.name, NAME_MAX)
            if character_id and (text or name):
                kept[("character", character_id)] = {"kind": "character", "id": character_id, "text": text,
                                                     "by": "story", **({"name": name} if name else {})}
        else:
            title = _clean_line(change.title, FACT_TITLE_MAX)
            text = _clean_line(change.text, FACT_TEXT_MAX)
            # A title in another script has no slug: it gets an id from its letters instead.
            fact_id = _slug(title) or (f"fact-{hashlib.sha256(_key(title).encode()).hexdigest()[:12]}" if title else "")
            if fact_id and text:
                kept[("world", fact_id)] = {"kind": "world", "id": fact_id, "title": title, "text": text,
                                            "by": "story"}
    return list(kept.values())[-STORY_CHANGES_MAX:]


def spoken_line(text: str, speaker_id: str) -> list[dict[str, Any]]:
    """A line the player speaks as one of the story's characters, as the page's blocks (ST-7.2).

    The player's words are kept as typed (cleaned and capped): a line with quotes and words around them is
    split like the model's, and a line without quotes is put in quotation marks.
    """
    line = _clean_text(text, BLOCK_TEXT_MAX)
    if not line:
        return []
    if not any(mark in line for mark in ('"', "“", "”")):
        line = f"“{line}”"
    return [{"kind": "dialogue", "speaker_id": speaker_id, "text": piece} if kind == "dialogue"
            else {"kind": "narration", "text": piece} for kind, piece in _spoken_parts(line)]


#: A reply's token budget by its length (ST-7.4): a short reply is capped, so it comes back fast and a runaway
#: one is cut off and asked for again rather than read for a minute. JSON and the summary fit in each.
REPLY_MAX_TOKENS = {"line": 1_024, "few": 2_048}
#: The most blocks a short reply keeps: the prompt asks for no more, and a reply that runs on is cut at a paragraph,
#: so the length the player chose is the length they get.
REPLY_MAX_BLOCKS = {"line": 3, "few": 8}


def within_length(blocks: list[dict[str, Any]], reply_length: str | None) -> list[dict[str, Any]]:
    """A checked page's blocks within its reply length: the first ``REPLY_MAX_BLOCKS`` of them for a short reply."""
    limit = REPLY_MAX_BLOCKS.get(reply_length or "")
    return blocks[:limit] if limit else blocks


#: A short reply that also brings the summary and the story's changes up to date (ST-8) needs this much.
SUMMARY_REPLY_MIN_TOKENS = 2_048


def page_contract(reply_length: str | None = None, played: Mapping[str, Any] | None = None,
                  cast: Sequence[Mapping[str, Any]] = (), *,
                  ask_summary: bool = False) -> StructuredContract[StoryPageReply]:
    """The page contract for one reply: capped by its length, and, when the player plays a character,
    refusing a page with nothing left once that character's lines are taken out (it is asked for again).
    The lines are found as ``check_page`` finds them, against ``cast``."""
    if played is None and reply_length not in REPLY_MAX_TOKENS:
        return STORY_PAGE_CONTRACT
    played_id = str(played["id"]) if played is not None else ""

    def validate(reply: StoryPageReply) -> None:
        _has_text(reply)
        if played is not None and not check_page(reply, cast, without=played_id).blocks:
            raise StructuredSemanticError("story page speaks only for the player's character")

    max_tokens = REPLY_MAX_TOKENS.get(reply_length or "", STORY_PAGE_CONTRACT.max_tokens)
    if ask_summary and max_tokens is not None:
        max_tokens = max(max_tokens, SUMMARY_REPLY_MIN_TOKENS)
    return replace(STORY_PAGE_CONTRACT, semantic_validator=validate, max_tokens=max_tokens)


def tagged_text(blocks: Sequence[Mapping[str, Any]]) -> str:
    """A page as prompt material: a spoken line starts with its speaker's id in brackets."""
    lines = []
    for block in blocks:
        text = str(block.get("text") or "").strip()
        if not text:
            continue
        speaker_id = block.get("speaker_id")
        lines.append(f"[{speaker_id}] {text}" if block.get("kind") == "dialogue" and speaker_id else text)
    return "\n\n".join(lines)

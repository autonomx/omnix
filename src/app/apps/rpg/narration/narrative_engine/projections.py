"""Boundary projections derived from canonical narrative blocks."""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from app.apps.rpg.narration.lore_links import spoken_spans
from .authority import BeatKind, BeatPurpose
from .contracts import CanonicalNarrativeResponse, NarrativeBlock, ordered_blocks
from .renderer import CanonicalNarrativeRenderer, in_scene, render_block_text

_NARRATION_KINDS = {BeatKind.NARRATION, BeatKind.ACTION, BeatKind.RESULT, BeatKind.STATE_CHANGE}
SCENE_SOURCE = "compact_grounded_dialogue_v1"


def _blocks(response: CanonicalNarrativeResponse) -> tuple[NarrativeBlock, ...]:
    return ordered_blocks(response.blocks)


def with_speaker_names(response: CanonicalNarrativeResponse, names: Mapping[str, str]) -> CanonicalNarrativeResponse:
    """``response`` with each spoken block's speaker called by name: a block knows its speaker's id alone, and a world's
    ids are not names (the playtest: "ent:actors:ines-okoro" was shown as who spoke). So is anyone the prose calls by
    their id ("ent:actors:ines-okoro hangs back by the wall")."""
    blocks = tuple(
        replace(block, metadata={**block.metadata, "speaker_name": names[block.speaker_id]})
        if block.kind is BeatKind.DIALOGUE and block.speaker_id and names.get(block.speaker_id) else block
        for block in (_people_named(block, names) for block in response.blocks))
    return response if blocks == response.blocks else replace(response, blocks=blocks, content_hash="").with_content_hash()


def _people_named(block: NarrativeBlock, names: Mapping[str, str]) -> NarrativeBlock:
    """``block`` with each id in its text the name of whom it is, and its quotes' places moved to match."""
    called = sorted((npc_id for npc_id, name in names.items() if name and ":" in npc_id and npc_id in block.text),
                    key=len, reverse=True)
    if not called:
        return block
    found = list(re.finditer("|".join(rf"{re.escape(npc_id)}(?![\w:-])" for npc_id in called), block.text))

    def moved(at: int) -> int:
        return at + sum(len(names[match[0]]) - len(match[0]) for match in found if match.end() <= at)

    text = re.sub("|".join(rf"{re.escape(npc_id)}(?![\w:-])" for npc_id in called), lambda match: names[match[0]], block.text)
    quotes = block.metadata.get("quotes")
    if isinstance(quotes, (list, tuple)):
        quotes = [{**row, "start": moved(row["start"]), "end": moved(row["end"])} if isinstance(row, Mapping)
                  and isinstance(row.get("start"), int) and isinstance(row.get("end"), int) else row for row in quotes]
        return replace(block, text=text, metadata={**block.metadata, "quotes": quotes})
    return replace(block, text=text)


def block_quotes(block: NarrativeBlock) -> list[dict[str, Any]]:
    """The quotes inside a block's text and who speaks each (scene-prose.md, 2): ``{"speaker_id", "start", "end"}``,
    Python string indices into ``block.text``. A person's answer in one scene holds its own (all its speaker's); a
    narrator's block, the writer's marked quotes."""
    quotes = block.metadata.get("quotes")
    if not isinstance(quotes, (list, tuple)):
        return []
    found: list[dict[str, Any]] = []
    for quote in quotes:
        if not isinstance(quote, dict):
            continue
        speaker = str(quote.get("speaker_id") or (block.speaker_id if in_scene(block) else "") or "")
        start, end = quote.get("start"), quote.get("end")
        if speaker and isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(block.text):
            found.append({"speaker_id": speaker, "start": start, "end": end})
    return found


def with_also(scene: str, npc: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """A person's answer as one scene, and, in a conversation joined, the other speaker's one added line after it
    (ambient-talk.md, 6): the scene's text and its quotes, the answer's all its speaker's, the added line's its own
    speaker's (their tint and voice), never in the answer's spans."""
    speaker_id = str(npc.get("speaker_id") or "")
    quotes = spoken_spans(scene, speaker_id)
    also = npc.get("also") if isinstance(npc.get("also"), dict) else {}
    line, also_id = str(also.get("line") or "").strip(), str(also.get("speaker_id") or "")
    if not line or not also_id:
        return scene, quotes
    added = f'{str(also.get("speaker") or "").strip() or "Another"} adds, "{line}"'
    start = len(scene) + 2 if scene else 0
    joined = f"{scene}\n\n{added}" if scene else added
    quotes += [{**span, "start": span["start"] + start, "end": span["end"] + start}
               for span in spoken_spans(added, also_id)]
    return joined, quotes


def scene_metadata(scene: str, speaker_id: str, words: str,
                   quotes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """A person's answer as one scene, for its canonical block (scene-prose.md, 2): every quoted part theirs, unless
    ``quotes`` says otherwise (a conversation joined: ``with_also``)."""
    return {"source": SCENE_SOURCE, "scene": True,
            "quotes": quotes if quotes is not None else spoken_spans(scene, speaker_id), "words": words}


def _told(blocks: tuple[NarrativeBlock, ...]) -> tuple[str, list[dict[str, Any]]]:
    """The narration the blocks tell (the narrator's and each answer in one scene, in order), and where each quote
    in it is: each block's spans shifted by the text before it, the joins and the leading space taken out."""
    told = [block for block in blocks if block.kind in _NARRATION_KINDS or in_scene(block)]
    parts = [render_block_text(block) for block in told]
    joined = "\n\n".join(parts)
    lead = len(joined) - len(joined.lstrip())
    spans: list[dict[str, Any]] = []
    at = 0
    for block, part in zip(told, parts):
        trimmed = len(block.text) - len(block.text.lstrip())  # render_block_text strips the block's text
        for quote in block_quotes(block):
            start, end = quote["start"] - trimmed + at - lead, quote["end"] - trimmed + at - lead
            if 0 <= start < end and end - at + lead <= len(part):
                spans.append({**quote, "start": start, "end": end})
        at += len(part) + 2
    return joined.strip(), spans


def scene_visible_response(scene: str, npc: dict[str, Any], aftermath: str = "") -> dict[str, Any]:
    """What a person's answer in one scene shows (scene-prose.md, 2): the scene as the narration with its quotes
    marked to the speaker, their words as a message shown inside it, and what the exchange led to after it."""
    speaker_id = str(npc.get("speaker_id") or "")
    messages: list[dict[str, Any]] = [{"kind": "npc_dialogue", "speaker": str(npc.get("speaker") or "NPC"),
                                       "speaker_id": speaker_id, "text": str(npc.get("line") or ""),
                                       "in_scene": True}]
    also = npc.get("also") if isinstance(npc.get("also"), dict) else {}
    if also.get("line") and also.get("speaker_id"):  # a conversation joined: the other speaker's one line
        messages.append({"kind": "npc_dialogue", "speaker": str(also.get("speaker") or ""),
                         "speaker_id": str(also["speaker_id"]), "text": str(also["line"]), "in_scene": True})
    if aftermath:
        messages.append({"kind": "narration", "speaker": "Omnix (Narrator)", "text": aftermath})
    scene, spans = with_also(scene, npc) if also else (scene, spoken_spans(scene, speaker_id))
    return {"narration": scene, "messages": messages,
            "plain_text": "\n\n".join(part for part in (scene, aftermath) if part),
            **({"voices": {"narration": spans}} if spans else {}), "npc": dict(npc)}


def legacy_response_projection(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    """Project canonical blocks into temporary legacy API fields.

    The projection is calculated at the boundary and is never authoritative.
    """
    blocks = _blocks(response)
    dialogue_blocks = tuple(block for block in blocks if block.kind is BeatKind.DIALOGUE)
    narration, voices = _told(blocks)
    # An answer in one scene is told in the narration; its message carries the words alone, marked as shown there.
    dialogue_payload = [
        {
            "block_id": block.block_id,
            "speaker_id": block.speaker_id or "",
            **({"speaker": str(block.metadata["speaker_name"])} if block.metadata.get("speaker_name") else {}),
            "text": str(block.metadata.get("words") or "").strip() if in_scene(block) else block.text.strip(),
            "sequence": block.sequence,
            **({"in_scene": True} if in_scene(block) else {}),
        }
        for block in dialogue_blocks
    ]
    npc = {}
    if len(dialogue_payload) == 1:
        npc = {
            "speaker": dialogue_payload[0].get("speaker") or dialogue_payload[0]["speaker_id"],
            "line": dialogue_payload[0]["text"],
        }
    plain_text = CanonicalNarrativeRenderer().render(response).text
    frozen = response.with_content_hash()
    return {
        "narration": narration,
        "final_narration": narration,
        "summary": plain_text,
        "npc": npc,
        "dialogue_blocks": dialogue_payload,
        "visible_response": {
            "format_version": "rpg_visible_response_v2",
            "response_id": frozen.response_id,
            "content_hash": frozen.content_hash,
            "narration": narration,
            "messages": [
                {
                    "kind": "npc_dialogue" if item.get("in_scene") else "npc",
                    "speaker": item.get("speaker") or item["speaker_id"],
                    "speaker_id": item["speaker_id"],
                    "text": item["text"],
                    "block_id": item["block_id"],
                    "sequence": item["sequence"],
                    **({"in_scene": True} if item.get("in_scene") else {}),
                }
                for item in dialogue_payload
            ],
            "plain_text": plain_text,
            **({"voices": {"narration": voices}} if voices else {}),
        },
    }


def transcript_projection(response: CanonicalNarrativeResponse) -> list[dict[str, Any]]:
    frozen = response.with_content_hash()
    return [
        {
            "response_id": frozen.response_id,
            "content_hash": frozen.content_hash,
            "block_id": block.block_id,
            "sequence": block.sequence,
            "kind": block.kind.value,
            "purpose": block.purpose.value,
            "speaker_id": block.speaker_id,
            "text": block.text.strip(),
        }
        for block in _blocks(frozen)
    ]


def tts_projection(response: CanonicalNarrativeResponse) -> list[dict[str, str]]:
    """What is read aloud, in order: a block in its speaker's voice (the narrator's when none), and a block holding
    quotes split at them, each quote in its speaker's voice and the rest in the narrator's (scene-prose.md, 2)."""
    frozen = response.with_content_hash()
    rows: list[dict[str, str]] = []
    for block in _blocks(frozen):
        quotes = block_quotes(block)
        if not quotes:
            if block.text.strip():
                rows.append({"response_id": frozen.response_id, "block_id": block.block_id,
                             "speaker_id": block.speaker_id or "narrator", "text": block.text.strip()})
            continue
        at = 0
        for quote in sorted(quotes, key=lambda row: row["start"]):
            if quote["start"] < at:
                continue  # overlapping marks: the first one read stands
            for speaker, text in (("narrator", block.text[at:quote["start"]]),
                                  (quote["speaker_id"], block.text[quote["start"]:quote["end"]])):
                if text.strip():
                    rows.append({"response_id": frozen.response_id, "block_id": block.block_id,
                                 "speaker_id": speaker, "text": text.strip()})
            at = quote["end"]
        if block.text[at:].strip():
            rows.append({"response_id": frozen.response_id, "block_id": block.block_id,
                         "speaker_id": "narrator", "text": block.text[at:].strip()})
    return rows


def journal_projection(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    frozen = response.with_content_hash()
    rendered = CanonicalNarrativeRenderer().render(frozen)
    return {
        "response_id": frozen.response_id,
        "content_hash": frozen.content_hash,
        "turn_id": frozen.turn_id,
        "campaign_id": frozen.campaign_id,
        "text": rendered.text,
        "block_ids": list(rendered.block_ids),
        "evidence_used": list(frozen.evidence_used),
    }


def recap_projection(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    frozen = response.with_content_hash()
    blocks = _blocks(frozen)
    consequential = [
        block
        for block in blocks
        if block.purpose
        in {
            BeatPurpose.CONSEQUENCE,
            BeatPurpose.RESOLVED_ACTION,
            BeatPurpose.LORE_REVEAL,
            BeatPurpose.ENVIRONMENTAL_CHANGE,
        }
    ]
    selected = consequential or list(blocks)
    return {
        "response_id": frozen.response_id,
        "content_hash": frozen.content_hash,
        "turn_id": frozen.turn_id,
        "text": " ".join(block.text.strip() for block in selected if block.text.strip()),
        "block_ids": [block.block_id for block in selected],
    }


def report_projection(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    frozen = response.with_content_hash()
    return {
        "response_id": frozen.response_id,
        "request_id": frozen.request_id,
        "turn_id": frozen.turn_id,
        "campaign_id": frozen.campaign_id,
        "revision": frozen.revision,
        "content_hash": frozen.content_hash,
        "validation": frozen.validation.as_dict(),
        "generation": {
            "source": frozen.generation.source,
            "provider": frozen.generation.provider,
            "model": frozen.generation.model,
            "latency_ms": frozen.generation.latency_ms,
            "evidence_count": frozen.generation.evidence_count,
            "beat_count": frozen.generation.beat_count,
            "hermes_used": frozen.generation.hermes_used,
        },
        "blocks": [block.as_dict() for block in _blocks(frozen)],
    }


def replay_projection(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    frozen = response.with_content_hash()
    payload = frozen.as_dict()
    payload["projection_version"] = "rpg_narrative_replay_v1"
    payload["blocks"] = [block.as_dict() for block in _blocks(frozen)]
    return payload


def visible_projection(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    """What the player reads of a response: the bundle's ``visible_response``, without making the rest."""
    return dict(legacy_response_projection(response.with_content_hash())["visible_response"])


def canonical_consumer_bundle(response: CanonicalNarrativeResponse) -> dict[str, Any]:
    """One immutable source bundle for UI, speech, logs, journals, reports, and replay."""
    frozen = response.with_content_hash()
    legacy = legacy_response_projection(frozen)
    return {
        "schema_version": "rpg_narrative_consumer_bundle_v1",
        "response_id": frozen.response_id,
        "content_hash": frozen.content_hash,
        "visible_response": legacy["visible_response"],
        "transcript": transcript_projection(frozen),
        "tts": tts_projection(frozen),
        "journal": journal_projection(frozen),
        "recap": recap_projection(frozen),
        "report": report_projection(frozen),
        "replay": replay_projection(frozen),
    }



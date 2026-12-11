"""A generated topic's prose names what it references; ids stay in the structured fields.

A model told the ids of the world's entities writes them into prose ("operating from Ghost Echoes Server Farm
(ent:places:003)"). A reader sees the id, and the presentation audit reads it as a reference that contradicts
the entity's structured field. Rendering a known id as its entity's name is not new prose: the model made the
reference, and this spells it as the world does. An id the world does not know is left as written.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

_ENTITY_PROSE = ("short_summary",)
_DOSSIER_TEXT = ("subtitle",)
_ROW_PROSE = {
    "documents": ("title", "full_text", "summary_500", "summary_120"),
    "relationships": ("description",),
    "knowledge_rules": ("rule", "description"),
    "story_threads": ("title", "summary"),
}


def name_references(text: str, names: Mapping[str, str]) -> str:
    """``text`` with each known id spelled as its name: "Name (id)" keeps the name once, a bare id becomes it."""

    known = sorted((entity_id for entity_id in names if entity_id and entity_id in text), key=len, reverse=True)
    for entity_id in known:
        name = names[entity_id]
        if not name:
            continue
        quoted = re.escape(entity_id)
        text = re.sub(rf"({re.escape(name)})\s*\(\s*{quoted}\s*\)", r"\1", text, flags=re.IGNORECASE)
        text = re.sub(rf"\(\s*{quoted}\s*\)", f"({name})", text)
        text = re.sub(rf"(?<![\w:]){quoted}(?![\w:])", name, text)
    return text


def _named(value: Any, names: Mapping[str, str]) -> Any:
    return name_references(value, names) if isinstance(value, str) else value


def render_prose_references(authored: Mapping[str, Any], names: Mapping[str, str]) -> dict[str, Any]:
    """A copy of an authored draft whose prose names the entities it references by id."""

    rendered = dict(authored)
    entities = []
    for raw in authored.get("entities") or ():
        entity = dict(raw)
        for field in _ENTITY_PROSE:
            entity[field] = _named(entity.get(field), names)
        dossier = entity.get("dossier")
        if isinstance(dossier, Mapping):
            dossier = dict(dossier)
            for field in _DOSSIER_TEXT:
                dossier[field] = _named(dossier.get(field), names)
            if isinstance(dossier.get("quote"), Mapping):
                dossier["quote"] = {**dossier["quote"], "text": _named(dossier["quote"].get("text"), names)}
            dossier["quick_facts"] = [
                {**fact, "value": _named(fact.get("value"), names)} if isinstance(fact, Mapping) else fact
                for fact in dossier.get("quick_facts") or ()
            ]
            sections = dossier.get("sections")
            if isinstance(sections, Mapping):
                dossier["sections"] = {
                    section_id: (
                        {**section, "paragraphs": [_named(text, names) for text in section.get("paragraphs") or ()]}
                        if isinstance(section, Mapping) else section
                    )
                    for section_id, section in sections.items()
                }
            entity["dossier"] = dossier
        entities.append(entity)
    if "entities" in authored:
        rendered["entities"] = entities
    for collection, fields in _ROW_PROSE.items():
        if collection in authored:
            rendered[collection] = [
                {**row, **{field: _named(row.get(field), names) for field in fields if field in row}}
                if isinstance(row, Mapping) else row
                for row in authored.get(collection) or ()
            ]
    return rendered


__all__ = ["name_references", "render_prose_references"]

"""Every RPG prompt template the recorder splits into parts reads exactly as it did (takes-inspector-pacing-settings.md,
2.2): ``assemble`` is the template formatted, and its parts join to it."""
from __future__ import annotations

import importlib
import json
from pathlib import Path
import string
from types import SimpleNamespace

import app.apps.rpg
from app.apps.rpg.foundation import model_records as records
from app.apps.rpg.foundation.model_calls import ModelBoundary
from app.apps.rpg.narration.world_data import labelled_prompt, world_data, world_prompt
from app.prompts import PromptTemplate, prompt_template

_DATA = {"WORLD": {"places": ["the <quay>", "Föhr's \"Well\""]}, "wishes": [], "level": 3, "note": None}


def _templates() -> dict[str, PromptTemplate]:
    found: dict[str, PromptTemplate] = {}
    root = Path(app.apps.rpg.__file__).parent
    for path in sorted(root.rglob("*.py")):
        if "prompt_template(" not in path.read_text(encoding="utf-8"):
            continue
        name = ".".join(("app.apps.rpg", *path.relative_to(root).with_suffix("").parts)).removesuffix(".__init__")
        for value in vars(importlib.import_module(name)).values():
            rows = value.values() if isinstance(value, dict) else (value,)
            found.update({row.id: row for row in rows if isinstance(row, PromptTemplate)})
    return found


def _fields(template: PromptTemplate) -> set[str] | None:
    """The template's variables; None for one used as plain text, whose braces are no format string."""
    try:
        names = [name for _, name, _, _ in string.Formatter().parse(template.text) if name is not None]
    except ValueError:
        return None
    return set(names) if all(name.isidentifier() for name in names) else None


def test_every_template_assembles_to_its_formatted_text() -> None:
    templates = _templates()
    assert len(templates) > 40
    formatted = 0
    for template in templates.values():
        fields = _fields(template)
        if fields is None:
            continue
        values = {name: f"<{name}> {{not a field}}" for name in fields}
        built = records.assemble(template, values, then=[("WORLD", "{}")])
        assert built.text == template.format(**values) + "{}", template.id
        assert "".join(part.text for part in built.parts) == built.text, template.id
        assert [part.label for part in built.parts] != [records.WHOLE], template.id
        assert fields <= {part.label for part in built.parts}, template.id
        formatted += 1
    assert formatted > 30


def test_a_world_prompt_is_the_template_the_fenced_data_and_the_repair() -> None:
    template = prompt_template("rpg.test.world_prompt", "1", "Say {{\"a\": 1}} of {v0}.\nWORLD: ")
    with records.recording_required() as recording, records.model_call("test"):
        text = world_prompt(template, _DATA, then="\nREPAIR", names={"v0": "why"}, v0="a stall")
        ModelBoundary(_Provider()).chat_completion(messages=[{"role": "user", "content": text}])
    assert text == template.format(v0="a stall") + world_data(_DATA) + "\nREPAIR"
    [record] = recording.records
    assert "".join(part.text for part in record.parts) == text
    assert [part.label for part in record.parts if part.label in _DATA] == list(_DATA)
    assert record.request["parts_cover"] == "all messages"


def test_a_labelled_prompt_puts_the_refusal_before_the_data() -> None:
    template = prompt_template("rpg.test.labelled", "1", "Name one.\nNEWBORN: ")
    assert labelled_prompt(template, _DATA, mark="NEWBORN: ", retry="REFUSED: x\n") == (
        "Name one.\nREFUSED: x\nNEWBORN: " + world_data(_DATA))
    assert labelled_prompt(template, _DATA, mark="NEWBORN: ") == template.text + world_data(_DATA)


def test_json_parts_join_to_the_json() -> None:
    for payload in (_DATA, {}, {"b": 1, "a": [1, 2]}):
        for sort_keys in (True, False):
            parts = records.json_parts(payload, sort_keys=sort_keys)
            assert "".join(part.text for part in parts) == json.dumps(payload, ensure_ascii=False, sort_keys=sort_keys)


class _Provider:
    def chat_completion(self, messages, **kwargs):
        return SimpleNamespace(content="ok")

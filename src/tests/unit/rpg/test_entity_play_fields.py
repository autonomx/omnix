"""A play field of an entity set, cleared and saved (stealth-and-intrigue.md, section 17)."""
from __future__ import annotations

import re
from pathlib import Path

from app.apps.rpg.genesis.worlds.entity_play_fields import PLAY_FIELDS, replaced

WEB = Path(__file__).resolve().parents[4] / "web/src/features/rpg"
FORM = WEB / "RpgEntityPlayFields.tsx"
FINDS = WEB / "RpgFindFields.tsx"


def test_a_cleared_play_field_is_taken_out_and_any_other_null_is_kept() -> None:
    before = {"id": "npc:ann", "summary": "A clerk.", "captive": {"by": "", "at": "loc:cellar", "ransom": 50}, "points": 3}
    assert replaced(before, {"captive": None, "summary": None}) == {"id": "npc:ann", "summary": None, "points": 3}
    # an object is replaced whole: what the new one doesn't say is gone
    assert replaced(before, {"captive": {"by": "", "at": "loc:mill"}})["captive"] == {"by": "", "at": "loc:mill"}
    assert replaced(before, {})["points"] == 3


def test_every_field_the_form_writes_is_a_play_field_by_the_server_s_list() -> None:
    form = FORM.read_text(encoding="utf-8")
    [named] = re.findall(r"PLAY_FIELDS = \[(.*?)\];", form, re.S)
    assert tuple(re.findall(r"'(\w+)'", named)) == PLAY_FIELDS
    written = {*re.findall(r"\.\.\.entity, (\w+)[,:}]", form), *re.findall(r"(?:without|numbered)\(entity, '(\w+)'", form),
               *re.findall(r"delete (?:next|out|rest)\.(\w+)", form), *re.findall(r"(?:next|out)\.(\w+) =[^=]", form)}
    finds = FINDS.read_text(encoding="utf-8")
    written |= {*re.findall(r"put\(entity, '(\w+)'", finds), *re.findall(r"entity=\{entity\} field=\"(\w+)\"", finds),
                *re.findall(r"delete next\.(\w+)", finds)}
    # ``state`` is a tie's, ``then`` a captive's: each inside a field on the list
    assert written - {"state", "then", "until_day"} <= set(PLAY_FIELDS)
    assert {"covers", "passes_for", "disguise_kit", "callers", "captive", "kin", "equipment", "points", "reads", "clue", "inscriptions",
            "left_by", "hidden", "difficulty", "roads", "owner_id", "access"} <= written

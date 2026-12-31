"""One file reads and writes a world's published documents: a second one would find half a document (stored in parts)."""
from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[4]
OWNER = "src/app/apps/rpg/foundation/persistence/world_documents.py"
TABLE = re.compile(r"\bomnix_rpg_world_(revisions|releases)\b")
# The document's column, or every column at once.
WHOLE = re.compile(r"\bdocument_jsonb\b|(?:SELECT|RETURNING)\s+(?:\w+\.)?\*|\w+\.\*|to_jsonb|row_to_json", re.IGNORECASE)


def _texts(node: ast.AST) -> Iterator[str]:
    for part in ast.walk(node):
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            yield part.value


def readers_in(source: str) -> list[str]:
    """The functions (or the module itself) whose text names one of the two tables and the document in it."""
    tree = ast.parse(source)
    functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    inside = {id(part) for function in functions for part in ast.walk(function)}
    loose = " ".join(part.value for part in ast.walk(tree)
                     if isinstance(part, ast.Constant) and isinstance(part.value, str) and id(part) not in inside)
    found = [function.name for function in functions
             if TABLE.search(text := " ".join(_texts(function))) and WHOLE.search(text)]
    return found + (["<module>"] if TABLE.search(loose) and WHOLE.search(loose) else [])


def test_no_other_file_names_the_documents_of_revisions_and_releases() -> None:
    others: list[str] = []
    seen = 0
    for folder in ("src/app", "scripts"):
        for path in sorted((REPOSITORY / folder).rglob("*.py")):
            name = path.relative_to(REPOSITORY).as_posix()
            source = path.read_text(encoding="utf-8")
            if name == OWNER or not TABLE.search(source):
                continue
            seen += 1
            others += [f"{name}: {function}" for function in readers_in(source)]
    assert seen, "no file names these tables any more: the check looks at nothing"
    assert not others, "ask foundation/persistence/world_documents.py for these documents instead"


PARTS = re.compile(r"\bomnix_rpg_world_document_(parts|links)\b")
SWEEP = "src/app/apps/rpg/declarations.py"


def test_only_the_reader_and_the_sweep_name_the_tables_of_the_parts() -> None:
    named = {path.relative_to(REPOSITORY).as_posix() for folder in ("src/app", "scripts")
             for path in (REPOSITORY / folder).rglob("*.py") if PARTS.search(path.read_text(encoding="utf-8"))}
    assert named == {OWNER, SWEEP}


def test_the_sweep_and_the_writers_take_the_same_lock() -> None:
    from app.apps.rpg.foundation.persistence.world_documents import parts_lock_key

    assert f'f"{parts_lock_key("{workspace_id}")}"' in (REPOSITORY / SWEEP).read_text(encoding="utf-8")


def test_the_check_sees_a_reader_however_its_statement_is_written() -> None:
    joined = 'def read(c):\n    return c.execute("SELECT revision, document_jsonb " "FROM omnix_rpg_world_revisions")'
    added = 'SQL = "SELECT * FROM "\ndef read(c):\n    return c.execute("SELECT r.* FROM " + "omnix_rpg_world_releases AS r")'
    loose = 'SQL = "SELECT document_jsonb FROM omnix_rpg_world_releases"'
    counted = 'def count(c):\n    return c.execute("SELECT COUNT(*), MAX(revision) FROM omnix_rpg_world_revisions")'
    assert readers_in(joined) == ["read"] and readers_in(added) == ["read"] and readers_in(loose) == ["<module>"]
    assert readers_in(counted) == []

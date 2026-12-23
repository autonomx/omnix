"""Check that every RPG source, test and script file is under 1,000 lines.

Default target areas (``DEFAULT_PATHS``):
  - src/app/apps/rpg
  - src/tests/unit/rpg, src/tests/rpg and every other test file named for the RPG
  - web/src/features/rpg and its Playwright specs
  - scripts/rpg_*.py

Generated files and data fixtures are exempt (``EXEMPT_FILES``).

The script prints files whose line count is greater than the configured limit and
exits with status 1 when any oversized files are found. This makes it suitable
for local audits and CI gates.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence

# The most lines an RPG file may have: every one is under 1,000 (owner, 2026-12-22). The repository-wide
# architecture metrics still track files over 1,200 lines and functions over 150 lines.
DEFAULT_LIMIT = 999
DEFAULT_PATHS = (
    Path("src/app/apps/rpg"),
    Path("src/tests/unit/rpg"),
    Path("src/tests/rpg"),
    Path("src/tests/**/*rpg*.py"),
    Path("web/src/features/rpg"),
    Path("web/tests/e2e/rpg*.ts"),
    Path("scripts/rpg_*.py"),
)
# Not written by hand: the API's generated types, and a drawn settlement kept as a test's data.
EXEMPT_FILES = frozenset({
    "web/src/features/rpg/api/generated.ts",
    "web/src/features/rpg/mapArt/settlement.fixture.json",
})
DEFAULT_EXTENSIONS = (
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".json",
    ".html",
    ".css",
    ".md",
)
IGNORED_DIR_NAMES = {
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
}

# Files above the shared budget that may only shrink. Empty since WP-8.6: every
# RPG file is under 1,000 lines, and a new exception needs a DECISIONS entry.
LINE_DEBT_LIMITS: dict[str, int] = {}


@dataclass(frozen=True)
class FileLineResult:
    path: str
    lines: int
    limit: int
    over_by: int


@dataclass(frozen=True)
class FileLineDebt:
    path: str
    lines: int
    debt_limit: int
    over_by: int


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _relative_to_root(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _iter_files(paths: Sequence[Path], *, extensions: set[str], root: Path) -> Iterable[Path]:
    for path in paths:
        if "*" in str(path):
            yield from (child for child in sorted(root.glob(path.as_posix())) if child.suffix in extensions)
            continue
        resolved = path if path.is_absolute() else root / path
        if not resolved.exists():
            continue
        if resolved.is_file():
            if resolved.suffix in extensions:
                yield resolved
            continue
        for child in sorted(resolved.rglob("*")):
            if any(part in IGNORED_DIR_NAMES for part in child.parts):
                continue
            if child.is_file() and child.suffix in extensions:
                yield child


def _count_lines(path: Path) -> int:
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return sum(1 for _ in handle)


def find_oversized_files(
    paths: Sequence[Path],
    *,
    limit: int = DEFAULT_LIMIT,
    extensions: Sequence[str] = DEFAULT_EXTENSIONS,
    root: Path | None = None,
) -> list[FileLineResult]:
    root = root or _repo_root()
    normalized_extensions = {ext if ext.startswith(".") else f".{ext}" for ext in extensions}
    results = []
    seen: set[Path] = set()
    for path in _iter_files(paths, extensions=normalized_extensions, root=root):
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        relative_path = _relative_to_root(resolved, root)
        if relative_path in EXEMPT_FILES:
            continue
        line_count = _count_lines(resolved)
        debt_limit = LINE_DEBT_LIMITS.get(relative_path)
        allowed_limit = debt_limit or limit
        if line_count > allowed_limit:
            results.append(
                FileLineResult(
                    path=relative_path,
                    lines=line_count,
                    limit=allowed_limit,
                    over_by=line_count - allowed_limit,
                )
            )
        elif line_count > limit and debt_limit is None:
            results.append(
                FileLineResult(
                    path=relative_path,
                    lines=line_count,
                    limit=limit,
                    over_by=line_count - limit,
                )
            )
    return sorted(results, key=lambda item: (-item.lines, item.path))


def find_line_debt(
    paths: Sequence[Path],
    *,
    limit: int = DEFAULT_LIMIT,
    extensions: Sequence[str] = DEFAULT_EXTENSIONS,
    root: Path | None = None,
) -> list[FileLineDebt]:
    root = root or _repo_root()
    normalized_extensions = {ext if ext.startswith(".") else f".{ext}" for ext in extensions}
    debts = []
    seen: set[Path] = set()
    for path in _iter_files(paths, extensions=normalized_extensions, root=root):
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        relative_path = _relative_to_root(resolved, root)
        debt_limit = LINE_DEBT_LIMITS.get(relative_path)
        if debt_limit is None:
            continue
        line_count = _count_lines(resolved)
        if line_count > limit:
            debts.append(
                FileLineDebt(
                    path=relative_path,
                    lines=line_count,
                    debt_limit=debt_limit,
                    over_by=line_count - limit,
                )
            )
    return sorted(debts, key=lambda item: (-item.lines, item.path))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check that every RPG file is under 1,000 lines.")
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        default=list(DEFAULT_PATHS),
        help="Paths to scan (a path may be a glob). Defaults to the RPG's source, tests, web feature and scripts.",
    )
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Maximum allowed line count. Defaults to 999.")
    parser.add_argument(
        "--extension",
        action="append",
        default=[],
        help="File extension to include. Can be repeated. Defaults to common source/test extensions.",
    )
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    extensions = tuple(args.extension) if args.extension else DEFAULT_EXTENSIONS
    oversized = find_oversized_files(
        list(args.paths),
        limit=args.limit,
        extensions=extensions,
    )
    debt = find_line_debt(
        list(args.paths),
        limit=args.limit,
        extensions=extensions,
    )
    if args.json:
        print(json.dumps([asdict(item) for item in oversized], indent=2, sort_keys=True))
    elif oversized:
        print(f"RPG file line audit failed: {len(oversized)} file(s) exceed configured limits.")
        for item in oversized:
            print(f"{item.lines:5d} lines  +{item.over_by:4d}  {item.path}  limit={item.limit}")
    else:
        print("RPG file line audit passed: no files exceed configured limits.")
        if debt:
            print(f"Tracked RPG line debt remains: {len(debt)} file(s) above {args.limit} lines.")
            for item in debt:
                print(f"{item.lines:5d} lines  +{item.over_by:4d}  {item.path}  debt_limit={item.debt_limit}")
    return 1 if oversized else 0


if __name__ == "__main__":
    raise SystemExit(main())

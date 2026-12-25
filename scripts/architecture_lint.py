"""Check tracked architecture boundaries against a strictly shrinking baseline."""

from __future__ import annotations

import argparse
import ast
from collections import Counter
import gc
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

from architecture_analysis import (
    AnalysisError, SourceAnalysis, Violation, import_aliases, import_target, is_production, load_layers, module_name,
    qualified_name, top_package, tracked_sources,
)

ROOT = Path(__file__).resolve().parents[1]
RULES = tuple(f"AL{number:03}" for number in range(1, 27))
MIGRATIONS = "src/app/persistence/migrations/"
RETIRED_MIGRATIONS = "src/app/persistence/retired/"
REGISTRY = "resources/architecture/migration-checksums.json"
SCOPE = "tracked_nonvendor_production_python_and_migrations"


def checksum(source: str) -> str:
    return hashlib.sha256(source.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def is_schema_migration(path: str, files: set[str] | dict[str, str]) -> bool:
    """One of the three places schema migrations live (PA-2.3): the kernel folder,
    a migrations/ folder next to a feature.py, or a retired module's tombstone."""
    posix = PurePosixPath(path)
    if not path.endswith(".sql") or posix.parent.name != "migrations":
        return False
    if path.startswith(MIGRATIONS) and len(posix.parts) == 5:
        return True
    if path.startswith(RETIRED_MIGRATIONS) and len(posix.parts) == 7:
        return True
    return path.startswith("src/app/") and str(posix.parent.parent / "feature.py") in files


def migration_sources(sources: dict[str, str]) -> dict[str, str]:
    return {path: source for path, source in sources.items() if is_schema_migration(path, sources)}


def stray_migration_violations(sources: dict[str, str]) -> list[Violation]:
    """A .sql file in any other migrations/ folder would silently become schema."""
    return [Violation("AL014", path, "stray_schema_migration", 1)
            for path in sorted(sources)
            if path.startswith("src/") and path.endswith(".sql") and "migrations" in PurePosixPath(path).parts
            and not is_schema_migration(path, sources)]


def registry_checksums(registry: dict) -> dict[str, str]:
    if not isinstance(registry, dict) or registry.get("schema_version") != 1:
        raise AnalysisError("migration checksum registry schema is invalid")
    entries = registry.get("checksums")
    if not isinstance(entries, dict) or not entries:
        raise AnalysisError("migration checksum registry is empty or invalid")
    for path, digest in entries.items():
        if (not isinstance(path, str) or not path.startswith("src/app/")
                or PurePosixPath(path).parent.name != "migrations"
                or ".." in PurePosixPath(path).parts or not path.endswith(".sql")
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise AnalysisError("migration checksum registry entry is invalid")
    return entries


def reference_migrations(root: Path, reference: str) -> dict[str, str] | None:
    result = subprocess.run(["git", "rev-parse", "--verify", f"{reference}^{{commit}}"],
                            cwd=root, capture_output=True)
    if result.returncode:
        return None
    revision = result.stdout.decode("ascii").strip()
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", "-z", revision, "--", "src/app"],
                           cwd=root, capture_output=True, check=True)
    listed = set(names.stdout.decode("utf-8").split("\0"))
    entries = {}
    for path in sorted(listed):
        if is_schema_migration(path, listed):
            contents = subprocess.run(["git", "show", f"{revision}:{path}"], cwd=root,
                                      capture_output=True, check=True).stdout.decode("utf-8-sig")
            entries[path] = checksum(contents)
    return entries


def migration_violations(sources: dict[str, str], protected: dict[str, str]) -> list[Violation]:
    # A migration's identity is its version (file stem) and checksum, not its
    # path: moving it into its owner's migrations/ folder is not a change (PA-2.3).
    current = migration_sources(sources)
    by_stem = {PurePosixPath(path).stem: path for path in current}
    protected_stems = {PurePosixPath(path).stem: digest for path, digest in protected.items()}
    violations = stray_migration_violations(sources)
    for path, digest in sorted(protected.items()):
        stem = PurePosixPath(path).stem
        moved = by_stem.get(stem)
        if moved is None or checksum(current[moved]) != digest:
            violations.append(Violation("AL014", path, "existing_migration_changed_or_removed", 1))
    highest = max((PurePosixPath(path).name for path in protected), default="")
    prefixes: dict[int, set[str]] = {}
    for stem in set(by_stem) | set(protected_stems):
        prefix = re.match(r"(\d+)", stem)
        if prefix:
            prefixes.setdefault(int(prefix[1]), set()).add(stem)
    for path in sorted(path for stem, path in by_stem.items() if stem not in protected_stems):
        name = PurePosixPath(path).name
        prefix = re.match(r"(\d+)", name)
        if not prefix:
            violations.append(Violation("AL014", path, "missing_numeric_prefix", 1))
        elif len(prefixes[int(prefix[1])]) > 1:
            violations.append(Violation("AL014", path, "new_duplicate_numeric_prefix:" + str(int(prefix[1])), 1))
        if highest and name <= highest:
            violations.append(Violation("AL014", path, "new_migration_before_latest:" + highest, 1))
        violations.extend(migration_sql_violations(path, current[path]))
    return violations


# Tables whose indexes must be built concurrently (WP-5.11); keep in step
# with docs/architecture/MIGRATION_POLICY.md.
LARGE_TABLES = frozenset({
    "omnix_agent_run_events",
    "omnix_assets",
    "omnix_audit_events",
    "omnix_chat_messages",
    "omnix_job_events",
    "omnix_job_logs",
    "omnix_jobs",
    "omnix_memory_records",
    "omnix_module_records",
    "omnix_outbox_events",
    "omnix_trading_strategy_events",
})
_HEADER = re.compile(r"^--\s*omnix-migration:\s*phase=(expand|contract|data)\s+transactional=(true|false)\s*$")
_DESTRUCTIVE = re.compile(r"\bDROP\s+(COLUMN|TABLE)\b", re.I)
_CREATE_INDEX = re.compile(
    r"\bCREATE\s+(?:UNIQUE\s+)?INDEX\s+(CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?\w+\s+ON\s+(?:ONLY\s+)?(\w+)",
    re.I,
)


def migration_sql_violations(path: str, sql: str) -> list[Violation]:
    """Header, expand-safety and large-table index checks for one new migration."""
    lines = [line.strip() for line in sql.splitlines() if line.strip()]
    header = _HEADER.match(lines[0]) if lines else None
    if header is None:
        return [Violation("AL014", path, "missing_migration_header", 1)]
    phase, transactional = header[1], header[2] == "true"
    body = re.sub(r"--[^\n]*", "", sql)
    violations = []
    if phase == "expand" and _DESTRUCTIVE.search(body):
        violations.append(Violation("AL014", path, "destructive_change_in_expand_migration", 1))
    for match in _CREATE_INDEX.finditer(body):
        table = match[2].lower()
        if table in LARGE_TABLES and (match[1] is None or transactional):
            violations.append(Violation("AL014", path, "blocking_index_on_large_table:" + table, 1))
    return violations


def reciprocal_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL015 (ADR-0016): two packages or modules that import each other at any scope.

    AL002 sees only module-level imports; imports inside functions hide the same
    dependency cycles from it.
    """
    return [Violation("AL015", "src/" + first.replace(".", "/") + "/", f"{first}<->{second}", 1)
            for first, second in analysis.reciprocal_dependencies()]


RPG_PACKAGE = "app.apps.rpg"


def rpg_context_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL017 (Track R-2): RPG's bounded contexts import only the contexts below them.

    ``[rpg_contexts]`` in layers.toml lists the contexts lowest first and the
    top-level entries of app/apps/rpg that make up each one; an entry may name a
    subpackage (``session.genesis``), and the longest match wins. An import at any
    scope from one context into the same or a higher one is a violation, and so
    is an entry that belongs to no context. Imports within a context are free.
    """
    contexts = analysis.config.get("rpg_contexts", {})
    order = list(contexts.get("order", []))
    if not order:
        return []
    rank = {name: index for index, name in enumerate(order)}
    entry_context = {entry: name for name in order for entry in contexts.get(name, [])}
    prefix = RPG_PACKAGE.split(".")

    def entry_of(module: str) -> str | None:
        parts = module.split(".")
        if parts[: len(prefix)] != prefix or len(parts) <= len(prefix):
            return None
        relative = parts[len(prefix):]
        for size in range(len(relative), 1, -1):
            candidate = ".".join(relative[:size])
            if candidate in entry_context:
                return candidate
        return relative[0]

    violations: set[Violation] = set()
    for source, targets in analysis.import_edges(module_level=False).items():
        source_entry = entry_of(source)
        if source_entry is None or not is_production(analysis.modules[source], analysis.config):
            continue
        source_context = entry_context.get(source_entry)
        if source_context is None:
            violations.add(Violation("AL017", analysis.modules[source], "rpg_entry_without_context:" + source_entry, 1))
            continue
        # A package counted only because a submodule of it was imported is not
        # a target of its own here: the submodule decides the context.
        named = {target for target in targets if not any(other.startswith(target + ".") for other in targets)}
        for target in named:
            target_entry = entry_of(target)
            target_context = entry_context.get(target_entry or "")
            if target_context is None or target_context == source_context:
                continue
            if rank[target_context] >= rank[source_context]:
                violations.add(Violation("AL017", analysis.modules[source],
                                         f"{source_context}->{target_context}:{target_entry}", 1))
    return sorted(violations, key=lambda item: (item.path, item.fingerprint))


# RQ-1.5 (docs/RPG_PRODUCTION_ROADMAP_2026-10-23.md §4.1 "Invariants"): over the modules a turn executes.
_RPG_SAVE_CALLS = frozenset({"save_session", "save_session_to_postgres", "save_runtime_session"})
# Where a campaign may be saved: persistence, and the commit step.
_RPG_SAVE_OWNERS = ("app.apps.rpg.session.persistence", "app.apps.rpg.foundation.persistence",
                    "app.apps.rpg.world.persistence", "app.apps.rpg.session.interaction_stages",
                    "app.apps.rpg.session.service", "app.apps.rpg.session.durable_store",
                    "app.apps.rpg.session.session_runtime_store")
# The names a campaign's state goes by in turn code, and its sections read by string key.
_RPG_STATE_NAMES = frozenset({"session", "state", "simulation", "simulation_state", "runtime", "runtime_state",
                              "player_state", "inventory_state", "combat_state", "party_state", "quest_state"})
_RPG_SECTION_KEYS = frozenset({"simulation_state", "runtime_state", "player_state", "inventory_state",
                               "combat_state", "quest_state", "party_state", "survival", "world_model",
                               "npc_index", "present_npc_state", "travel_state", "economy_state",
                               "world_economy", "politics"})
# Where a campaign's state may be written: the reducer (``foundation.state``), and the document's upgrade, which
# reshapes an older version's document once, outside any turn, as a system turn with a pinned backup
# (``session.campaign_state``'s upcasters and what they run, ``session.upgrades``; operator-notes.md "Upgrades").
# And the save (AL018's owners), which keeps the stored record: the campaign's immutable seed, the revision an edit
# outside a turn takes, the manifest.
_RPG_STATE_OWNERS = ("app.apps.rpg.foundation.state", "app.apps.rpg.session.campaign_state",
                     "app.apps.rpg.session.upgrades", "app.apps.rpg.session.service",
                     "app.apps.rpg.session.persistence", "app.apps.rpg.session.durable_store")


def _root_name(node: ast.AST) -> str:
    while isinstance(node, (ast.Subscript, ast.Attribute)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else ""


def _reads_a_state_section(node: ast.AST) -> bool:
    """Any key read off a name that holds the simulation or runtime state (``simulation_state["rng_seed"]``,
    ``runtime_state.get("interaction_seq")``): their fields are named once too (``FIELD_ACCESSORS``)."""
    receiver = node.value if isinstance(node, ast.Subscript) else getattr(node.func, "value", None)
    return isinstance(receiver, ast.Name) and receiver.id in {"simulation_state", "runtime_state"}


def rpg_turn_path_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL018-AL020 (RQ-1.5) over ``[rpg_turn_path]``: a campaign is saved only by the commit step (AL018), its
    state is changed only by the reducer (AL019), and its sections are read through the typed view, not by string
    key (AL020). Each counts per module; the baseline holds today's counts and shrinks to 0 by the end of RQ-2.
    """
    turn_path = set(analysis.config.get("rpg_turn_path", {}).get("modules", ()))
    violations: list[Violation] = []
    for path, tree in analysis.trees.items():
        module = module_name(path)
        if module not in turn_path:
            continue
        saves_allowed = any(module == owner or module.startswith(owner + ".") for owner in _RPG_SAVE_OWNERS)
        owns_state = any(module == owner or module.startswith(owner + ".") for owner in _RPG_STATE_OWNERS)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and not saves_allowed:
                name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                if name in _RPG_SAVE_CALLS:
                    violations.append(Violation("AL018", path, name, getattr(node, "lineno", 1)))
            if owns_state:
                continue
            targets: list[ast.AST] = []
            if isinstance(node, ast.Assign):
                targets = list(node.targets)
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            elif isinstance(node, ast.Delete):
                targets = list(node.targets)
            for target in targets:
                if isinstance(target, ast.Subscript) and _root_name(target) in _RPG_STATE_NAMES:
                    violations.append(Violation("AL019", path, _root_name(target), getattr(node, "lineno", 1)))
            key = None
            if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
                key = node.slice.value if isinstance(node.slice, ast.Constant) else None
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
                  and node.args and isinstance(node.args[0], ast.Constant)):
                key = node.args[0].value
            if isinstance(key, str) and (key in _RPG_SECTION_KEYS or _reads_a_state_section(node)):
                violations.append(Violation("AL020", path, key, getattr(node, "lineno", 1)))
    return violations


def _docstrings(tree: ast.AST) -> set[int]:
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


def rpg_world_content_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL021 (RQ-2.8, A4): engine code holds no world content. A string in the ``[rpg_world_content]`` contexts that
    names a shipped world's people, places or the ids the engine's old copies used (the watchlist) counts, per module
    and name; docstrings do not. The worlds live in their bundles (``resources/examples/rpg/world-bundles/``)."""
    policy = analysis.config.get("rpg_world_content", {})
    names = [str(name) for name in policy.get("names", ()) if str(name)]
    contexts = tuple(f"app.apps.rpg.{context}" for context in policy.get("contexts", ()))
    if not names or not contexts:
        return []
    pattern = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
                         + r")(?![A-Za-z0-9])")
    violations: list[Violation] = []
    for path, tree in analysis.trees.items():
        module = module_name(path)
        if not any(module == context or module.startswith(context + ".") for context in contexts):
            continue
        docstrings = _docstrings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                violations.extend(Violation("AL021", path, name, getattr(node, "lineno", 1))
                                  for name in pattern.findall(node.value))
    return violations


def rpg_coin_word_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL022 (world-economy.md, section 3): a world names its own money, so engine code writes no coin words. A string
    in the ``[rpg_coin_words]`` contexts that says gold, silver or copper counts, per module and word; docstrings do
    not, nor a string that is only the word (a key of the internal encoding), nor the allowed modules (the reader,
    ``rules.economy.currency``). Amounts are said with ``currency.say`` in the world's words."""
    policy = analysis.config.get("rpg_coin_words", {})
    words = [str(word) for word in policy.get("words", ()) if str(word)]
    contexts = tuple(f"app.apps.rpg.{context}" for context in policy.get("contexts", ()))
    allowed = {f"app.apps.rpg.{module}" for module in policy.get("allow", ())}
    if not words or not contexts:
        return []
    pattern = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(word) for word in words) + r")(?![A-Za-z0-9_])",
                         re.IGNORECASE)
    violations: list[Violation] = []
    for path, tree in analysis.trees.items():
        module = module_name(path)
        if module in allowed or not any(module == context or module.startswith(context + ".") for context in contexts):
            continue
        docstrings = _docstrings(tree)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings
                    and node.value.casefold() not in words):
                violations.extend(Violation("AL022", path, word.casefold(), getattr(node, "lineno", 1))
                                  for word in pattern.findall(node.value))
    return violations


_PROVIDER_ACQUISITIONS = frozenset({
    "app.providers.service.get_provider", "app.providers.service.get_routed_provider",
    "app.providers.registry.get_provider", "app.providers.hermes_client.HermesSidecarClient",
})


def rpg_provider_acquisition_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL023 (takes-inspector-pacing-settings.md, part 2): RPG acquires a model provider only through
    ``foundation.provider_access``, whose ``provider_for`` wraps it so every call is recorded. Outside it, a call of
    the provider service's or registry's ``get_provider``, ``get_routed_provider``, a ``HermesSidecarClient`` or a
    ``provider_factory`` counts, and so does any name bound to one of them by import or assignment. It reads the
    syntax tree, so a string naming one does not count, and type and helper imports from ``app.providers`` stay
    allowed."""
    policy = analysis.config.get("rpg_provider_acquisition", {})
    owners = {f"app.apps.rpg.{module}" for module in policy.get("owners", ())}
    violations: list[Violation] = []
    for path, tree in analysis.trees.items():
        module = module_name(path)
        if not module.startswith("app.apps.rpg.") or module in owners:
            continue
        bound: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    bound[alias.asname or alias.name] = f"{node.module}.{alias.name}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    bound[alias.asname or alias.name.split(".")[0]] = alias.name if alias.asname else alias.name.split(".")[0]

        def resolved(expression: ast.AST) -> str:
            if isinstance(expression, ast.Name):
                return bound.get(expression.id, expression.id)
            if isinstance(expression, ast.Attribute):
                return resolved(expression.value) + "." + expression.attr
            return ""

        for node in ast.walk(tree):
            found = ""
            if isinstance(node, ast.ImportFrom) and node.module:
                found = next((f"{node.module}.{alias.name}" for alias in node.names
                              if f"{node.module}.{alias.name}" in _PROVIDER_ACQUISITIONS), "")
            elif isinstance(node, ast.Assign):
                found = resolved(node.value) if resolved(node.value) in _PROVIDER_ACQUISITIONS else ""
            elif isinstance(node, ast.Call):
                name = resolved(node.func)
                if name in _PROVIDER_ACQUISITIONS or name.split(".")[-1] == "provider_factory":
                    found = name
            if found:
                violations.append(Violation("AL023", path, found, getattr(node, "lineno", 1)))
    return violations


_RULES_PACKAGE = "app.apps.rpg.rules"


def _rule_unit(module: str) -> str:
    """The rule package, or the single rule module, a module of ``rules`` belongs to; "" for any other module."""
    if not module.startswith(_RULES_PACKAGE + "."):
        return ""
    return module.removeprefix(_RULES_PACKAGE + ".").split(".")[0]


def rpg_rule_package_violations(analysis: SourceAnalysis) -> list[Violation]:
    """Two rules on the packages under ``rules`` (docs/architecture/RPG_ARCHITECTURE_REVIEW_2026-12-25.md, pattern F).

    AL024: two rule packages that import each other, at any scope. A pair counts once; single modules at the top of
    ``rules`` are not packages and do not count.
    AL025: a private name (``_name``) of a rule package or module used outside it, per module and name. A package's
    own modules may share theirs. What others need gets a public name."""
    packages = {_rule_unit(module) for module in analysis.modules if module.count(".") > _RULES_PACKAGE.count(".") + 1}
    packages.discard("")
    edges: dict[str, set[str]] = {}
    for source, targets in analysis.import_edges().items():
        unit = _rule_unit(source)
        if unit in packages:
            edges.setdefault(unit, set()).update(
                {_rule_unit(target) for target in targets} & packages - {unit})
    violations = [Violation("AL024", f"src/{_RULES_PACKAGE.replace('.', '/')}/{first}/", f"{first}<->{second}", 1)
                  for first, seconds in sorted(edges.items()) for second in sorted(seconds)
                  if first < second and first in edges.get(second, set())]

    def private_owner(name: str) -> str:
        """The rule unit a dotted name is private to; "" when it is public or no rule's."""
        module, _, last = name.rpartition(".")
        if not last.startswith("_") or last.startswith("__") or module not in analysis.modules:
            return ""
        return _rule_unit(module)

    for path, tree in analysis.trees.items():
        if not module_name(path).startswith(RPG_PACKAGE + ".") or not is_production(path, analysis.config):
            continue
        own, aliases = _rule_unit(module_name(path)), import_aliases(tree, path)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                base = import_target(node, path)
                names = [f"{base}.{item.name}" for item in node.names]
            elif isinstance(node, ast.Attribute) and node.attr.startswith("_"):
                names = [qualified_name(node, aliases)]
            else:
                continue
            violations.extend(Violation("AL025", path, name.removeprefix(_RULES_PACKAGE + "."), node.lineno)
                              for name in names if private_owner(name) not in ("", own))
    return violations


def rpg_silent_handler_violations(analysis: SourceAnalysis) -> list[Violation]:
    """AL026: an RPG handler that catches everything and neither raises nor logs at warning or above, per function.
    What it caught is lost: the caller is told of an answer where there was a failure. Name the exceptions that are
    expected, or log the one that wasn't."""
    broad, told = {"Exception", "BaseException"}, {"warning", "error", "exception", "critical"}

    def silent(handler: ast.ExceptHandler) -> bool:
        caught = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
        if handler.type is not None and not any(isinstance(kind, ast.Name) and kind.id in broad for kind in caught):
            return False
        nodes = [node for statement in handler.body for node in ast.walk(statement)]
        return not any(isinstance(node, ast.Raise) or isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                       and node.func.attr in told and "log" in ast.unparse(node.func.value).lower() for node in nodes)

    violations = []

    def visit(node: ast.AST, path: str, function: str) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function = node.name
        if isinstance(node, ast.ExceptHandler) and silent(node):
            violations.append(Violation("AL026", path, function, node.lineno))
        for child in ast.iter_child_nodes(node):
            visit(child, path, function)

    for path, tree in analysis.trees.items():
        if module_name(path).startswith(RPG_PACKAGE + ".") and is_production(path, analysis.config):
            visit(tree, path, "<module>")
    return violations


def cycle_violations(analysis: SourceAnalysis) -> list[Violation]:
    # The metric counts reciprocal package pairs. Lint additionally rejects
    # longer module-level package cycles, whose edges may use different modules.
    graph: dict[str, set[str]] = {}
    for source, targets in analysis.import_edges(module_level=True).items():
        if not source.startswith("app.") or not is_production(analysis.modules[source], analysis.config):
            continue
        owner = top_package(source)
        graph.setdefault(owner, set())
        for target in targets:
            if (target.startswith("app.") and top_package(target) != owner
                    and is_production(analysis.modules[target], analysis.config)):
                graph[owner].add(top_package(target))
    index = 0
    indices: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    active: set[str] = set()
    components: list[set[str]] = []

    def visit(node: str) -> None:
        nonlocal index
        indices[node] = low[node] = index
        index += 1
        stack.append(node)
        active.add(node)
        for target in sorted(graph.get(node, set())):
            if target not in indices:
                visit(target)
                low[node] = min(low[node], low[target])
            elif target in active:
                low[node] = min(low[node], indices[target])
        if low[node] == indices[node]:
            component = set()
            while True:
                target = stack.pop()
                active.remove(target)
                component.add(target)
                if target == node:
                    break
            if len(component) > 1:
                components.append(component)

    for node in sorted(graph):
        if node not in indices:
            visit(node)
    # Keep each directed cycle edge independently fingerprinted. One new edge
    # cannot hide behind an existing strongly connected component.
    return sorted((Violation("AL002", "src/" + source.replace(".", "/") + "/", f"{source}->{target}", 1)
                   for component in components for source in component
                   for target in graph[source] if target in component),
                  key=lambda item: (item.path, item.fingerprint))


def _violations(analysis: SourceAnalysis, sources: dict[str, str], protected: dict[str, str]) -> list[Violation]:
    return (analysis.violations() + cycle_violations(analysis) + reciprocal_violations(analysis)
            + rpg_context_violations(analysis) + rpg_turn_path_violations(analysis)
            + rpg_world_content_violations(analysis) + rpg_coin_word_violations(analysis)
            + rpg_provider_acquisition_violations(analysis)
            + rpg_rule_package_violations(analysis)
            + rpg_silent_handler_violations(analysis)
            + analysis.table_ownership_violations()
            + migration_violations(sources, protected))


def measure(sources: dict[str, str], config: dict, protected: dict[str, str]) -> dict:
    # The syntax trees live until the end: millions of nodes the collector would otherwise walk again and again.
    collecting = gc.isenabled()
    gc.disable()
    try:
        analysis = SourceAnalysis(sources, config)
        violations = _violations(analysis, sources, protected)
    finally:
        if collecting:
            gc.enable()
    counts = Counter((item.rule, item.path, item.fingerprint) for item in violations)
    lines = {}
    for item in violations:
        lines.setdefault((item.rule, item.path, item.fingerprint), []).append(item.line)
    entries = [{"rule": rule, "path": path, "fingerprint": fingerprint, "count": count,
                "lines": sorted(lines[rule, path, fingerprint])}
               for (rule, path, fingerprint), count in sorted(counts.items())]
    return {"schema_version": 1, "scope": SCOPE, "rules": list(RULES),
            "policy_digest": checksum(json.dumps(config, sort_keys=True)),
            "violations": entries,
            "errors": ["Python source cannot compile: " + path for path in analysis.syntax_errors]}


def entry_counts(report: dict) -> dict[tuple[str, str, str], int]:
    entries = report.get("violations")
    if not isinstance(entries, list):
        raise AnalysisError("lint baseline violations must be a list")
    result = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise AnalysisError("lint baseline entry is invalid")
        key = (entry.get("rule"), entry.get("path"), entry.get("fingerprint"))
        count = entry.get("count")
        if (not all(isinstance(value, str) and value for value in key) or key[0] not in RULES
                or type(count) is not int or count < 1 or key in result):
            raise AnalysisError("lint baseline key or count is invalid")
        result[key] = count
    return result


def compare(current: dict, baseline: dict, *, shrinking: bool = False) -> list[str]:
    errors = list(current["errors"])
    for field in ("schema_version", "scope", "rules", "policy_digest"):
        if baseline.get(field) != current[field]:
            errors.append("lint baseline contract changed: " + field)
    before, now = entry_counts(baseline), entry_counts(current)
    for key in sorted(set(before) | set(now)):
        old, new = before.get(key, 0), now.get(key, 0)
        identity = ":".join(key)
        if new > old:
            errors.append(f"new violation: {identity} ({old} -> {new})")
        elif new < old and not shrinking:
            errors.append(f"stale baseline entry: {identity} ({old} -> {new}); shrink the baseline")
    return errors


def atomic_write(path: Path, contents: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--baseline", type=Path, default=Path("resources/architecture/lint-baseline.json"))
    parser.add_argument("--migration-base", default="origin/main")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--check", action="store_true")
    operation.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        baseline_path = (root / args.baseline).resolve()
        output_path = (root / args.output).resolve() if args.output else None
        if output_path == baseline_path:
            raise AnalysisError("--output must differ from --baseline; use --update-baseline")
        previous = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else None
        config = load_layers(root / "resources/architecture/layers.toml")
        sources = tracked_sources(root)
        registry = registry_checksums(json.loads((root / REGISTRY).read_text(encoding="utf-8")))
        reference = reference_migrations(root, args.migration_base)
        protected = dict(registry)
        for path, digest in (reference or {}).items():
            if path in protected and protected[path] != digest:
                raise AnalysisError("migration registry differs from the base branch: " + path)
            protected[path] = digest
        current = measure(sources, config, protected)
        failures = list(current["errors"])
        if any(entry["rule"] == "AL014" for entry in current["violations"]):
            failures.append("AL014: migration changes cannot be added to the lint baseline")
        if args.check or args.update_baseline:
            if previous is not None:
                failures.extend(compare(current, previous, shrinking=args.update_baseline))
            elif args.check:
                failures.append("lint baseline is missing")
        output = json.dumps(current, indent=2, sort_keys=True) + "\n"
        if output_path:
            atomic_write(output_path, output)
        else:
            sys.stdout.write(output)
        if not failures and args.update_baseline:
            atomic_write(baseline_path, output)
        for failure in failures:
            print("architecture lint: " + failure, file=sys.stderr)
        return int(bool(failures))
    except (AnalysisError, OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        print("architecture lint: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

"""Synthetic architecture lint and migration immutability regressions."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import architecture_lint as lint  # noqa: E402

CONFIG = lint.load_layers(SCRIPTS.parent / "resources/architecture/layers.toml")
APP = "src/app/"
OLD = lint.MIGRATIONS + "0001_platform.sql"
NEW = lint.MIGRATIONS + "0002_more.sql"


# ADR-0016: modules get their tier from feature.py. Synthetic sources under
# chat/ and rpg/ belong to these declared features unless a test supplies its own.
DECLARED_FEATURES = {
    APP + "platform/chat/feature.py": "FEATURE = FeatureModule(id='chat', title='Chat', tier='platform')\n",
    APP + "apps/rpg/feature.py": "FEATURE = FeatureModule(id='rpg', title='RPG', tier='app')\n",
}


def report(sources):
    return lint.measure({**DECLARED_FEATURES, **sources}, CONFIG, {})


CASES = [
    ("AL001", {APP + "jobs/a.py": "def work():\n    from app.platform.chat import service",
               APP + "platform/chat/feature.py": "FEATURE = FeatureModule(id='chat', tier='platform')"}),
    ("AL002", {APP + "platform/chat/a.py": "import app.jobs.a", APP + "jobs/a.py": "import app.platform.chat.a"}),
    ("AL003", {APP + "platform/chat/a.py": "import external as other\nother.method = replacement"}),
    ("AL003", {APP + "platform/chat/a.py": "from external import Foreign\nsetattr(Foreign, 'method', replacement)"}),
    ("AL003", {APP + "platform/chat/a.py": "from external import Foreign\ndel Foreign.method"}),
    ("AL003", {APP + "platform/chat/a.py": "import sys\nsys.modules['external'] = replacement"}),
    ("AL003", {APP + "platform/chat/a.py": "import sys\nsys.modules['external'].method = replacement"}),
    ("AL003", {APP + "platform/chat/a.py": "import sys\nsys.meta_path.append(finder)"}),
    ("AL003", {"src/sitecustomize.py": "import builtins\nbuiltins.open = replacement"}),
    ("AL004", {APP + "platform/chat/a.py": "import external\ndef _install_hook():\n    external.method = replacement"}),
    ("AL005", {APP + "platform/chat/a.py": "@router.post('/api/test')\nasync def handle():\n    return {}"}),
    ("AL006", {APP + "platform/chat/a.py": "sql = 'SELECT * FROM omnix_jobs'"}),
    ("AL007", {APP + "platform/chat/a.py": "from os import getenv as read\nread('SECRET')"}),
    ("AL008", {APP + "platform/chat/a.py": "print('debug')"}),
    ("AL009", {APP + "platform/chat/a.py": "try:\n    work()\nexcept Exception:\n    pass"}),
    ("AL010", {APP + "platform/chat/a.py": "from external import *"}),
    ("AL011", {APP + "platform/chat/a.py": "from app.persistence.blob_store import LocalBlobStore as Store\nStore()"}),
    ("AL012", {APP + "platform/chat/a.py": "local_tenant_context()"}),
    ("AL013", {APP + "apps/rpg/foundation/core/a.py": "from random import Random as RNG\nRNG()"}),
    ("AL014", {NEW: "SELECT 1", lint.MIGRATIONS + "0002_duplicate.sql": "SELECT 2"}),
    ("AL015", {APP + "platform/chat/a.py": "def work():\n    import app.apps.rpg.b", APP + "apps/rpg/b.py": "def work():\n    import app.platform.chat.a"}),
    ("AL017", {APP + "apps/rpg/foundation/core/a.py": "def work():\n    import app.apps.rpg.session.b", APP + "apps/rpg/session/b.py": ""}),
    ("AL018", {APP + "apps/rpg/edge/api/turn_pipeline.py": "def turn(session):\n    save_session(session)"}),
    ("AL019", {APP + "apps/rpg/edge/api/turn_pipeline.py": "def turn(simulation_state):\n    simulation_state['tick'] = 1"}),
    ("AL020", {APP + "apps/rpg/edge/api/turn_pipeline.py": "def turn(session):\n    return session.get('simulation_state')"}),
    ("AL020", {APP + "apps/rpg/edge/api/turn_pipeline.py": "def turn(runtime_state):\n    return runtime_state.get('interaction_seq')"}),
    ("AL021", {APP + "apps/rpg/rules/economy/a.py": "SELLER = 'Bran'"}),
    ("AL022", {APP + "apps/rpg/rules/quest/b.py": "PAID = 'ten gold for it'"}),
    ("AL023", {APP + "apps/rpg/genesis/worlds/a.py": "def work():\n    from app.providers.service import get_provider\n    return get_provider('x')"}),
    ("AL024", {APP + "apps/rpg/rules/crime/a.py": "from app.apps.rpg.rules.party import b",
               APP + "apps/rpg/rules/party/b.py": "def work():\n    from app.apps.rpg.rules.crime import a"}),
    ("AL025", {APP + "apps/rpg/session/turn/a.py": "from app.apps.rpg.rules.crime.b import _seen",
               APP + "apps/rpg/rules/crime/b.py": "def _seen(): ..."}),
    ("AL026", {APP + "apps/rpg/world/a.py": "def read():\n    try:\n        work()\n    except Exception:\n        return {}"}),
    ("AL016", {APP + "platform/chat/a.py": "SQL = 'SELECT id FROM omnix_rpg_turns'", lint.MIGRATIONS + "0001_platform.sql": "CREATE TABLE omnix_rpg_turns (id int);", "resources/architecture/historical-table-owners.json": '{"tables": {"omnix_rpg_turns": {"owner": "rpg", "created_by": "0001_platform"}}}'}),
]


@pytest.mark.parametrize("rule,sources", CASES, ids=[case[0] for case in CASES])
def test_each_rule_and_patch_form(rule, sources):
    current = report(sources)
    assert not current["errors"]
    assert rule in {entry["rule"] for entry in current["violations"]}


@pytest.mark.parametrize("path,source", [
    (APP + "platform/chat/cli.py", "print('result')"),
    (APP + "platform/chat/release_cli.py", "print('result')"),
    (APP + "platform/chat/__main__.py", "print('result')"),
    (APP + "platform/chat/tool.py", "def main():\n    print('result')\n\nif __name__ == '__main__':\n    main()"),
])
def test_command_line_programs_may_print_their_output(path, source):
    """AL008 is about logging; a CLI's stdout is its output (WP-10.1)."""
    assert "AL008" not in {entry["rule"] for entry in report({path: source})["violations"]}


def test_all_rules_are_exercised():
    assert {rule for rule, _ in CASES} == set(lint.RULES)


def feature(feature_id, tier, depends_on=()):
    return f"FEATURE = FeatureModule(id={feature_id!r}, title='T', tier={tier!r}, depends_on={tuple(depends_on)!r})\n"


def layer_violations(sources):
    return [entry for entry in report(sources)["violations"] if entry["rule"] == "AL001"]


def test_declared_feature_dependency_may_import_only_the_contract_module():
    sources = {
        APP + "platform/chat/feature.py": feature("chat", "platform"),
        APP + "platform/live_voice/feature.py": feature("live-voice", "platform", ("chat",)),
        APP + "platform/chat/contracts.py": "class ChatPort: ...\n",
        APP + "platform/live_voice/adapter.py": "from app.platform.chat.contracts import ChatPort\n",
    }
    assert not layer_violations(sources)

    sources[APP + "platform/live_voice/adapter.py"] = "from app.platform.chat.store import ChatSessionStore\n"
    assert layer_violations(sources)


def test_feature_contract_import_requires_a_declared_dependency():
    sources = {
        APP + "platform/chat/feature.py": feature("chat", "platform"),
        APP + "platform/live_voice/feature.py": feature("live-voice", "platform"),
        APP + "platform/chat/contracts.py": "class ChatPort: ...\n",
        APP + "platform/live_voice/adapter.py": "from app.platform.chat.contracts import ChatPort\n",
    }
    assert layer_violations(sources)


def test_contract_import_against_the_declared_direction_is_a_violation():
    """ADR-0016: if characters depends on chat, chat may not import characters' contract."""
    sources = {
        APP + "platform/chat/feature.py": feature("chat", "platform"),
        APP + "platform/characters/feature.py": feature("characters", "platform", ("chat",)),
        APP + "platform/characters/contracts.py": "class CharacterPort: ...\n",
        APP + "platform/chat/adapter.py": "from app.platform.characters.contracts import CharacterPort\n",
    }
    assert [entry["path"] for entry in layer_violations(sources)] == [APP + "platform/chat/adapter.py"]


def test_an_app_never_imports_another_app_even_through_its_contract():
    sources = {
        APP + "apps/trading/feature.py": feature("trading", "app"),
        APP + "apps/story/feature.py": feature("story", "app", ("trading",)),
        APP + "apps/trading/contracts.py": "class Quote: ...\n",
        APP + "apps/story/adapter.py": "from app.apps.trading.contracts import Quote\n",
    }
    assert [entry["path"] for entry in layer_violations(sources)] == [APP + "apps/story/adapter.py"]


def test_a_platform_capability_never_imports_an_app_contract():
    sources = {
        APP + "platform/chat/feature.py": feature("chat", "platform", ("rpg",)),
        APP + "apps/rpg/feature.py": feature("rpg", "app"),
        APP + "apps/rpg/contracts.py": "class Turn: ...\n",
        APP + "platform/chat/adapter.py": "from app.apps.rpg.contracts import Turn\n",
    }
    assert [entry["path"] for entry in layer_violations(sources)] == [APP + "platform/chat/adapter.py"]


def test_a_contracts_package_is_a_contract():
    sources = {
        APP + "platform/chat/feature.py": feature("chat", "platform"),
        APP + "apps/rpg/feature.py": feature("rpg", "app", ("chat",)),
        APP + "platform/chat/contracts/__init__.py": "",
        APP + "platform/chat/contracts/ports.py": "class Port: ...\n",
        APP + "apps/rpg/adapter.py": "from app.platform.chat.contracts.ports import Port\n",
    }
    assert not layer_violations(sources)


def test_a_new_feature_is_classified_by_its_declared_tier_without_editing_layers():
    sources = {
        APP + "jobs/a.py": "from app.brand_new_app import service\n",
        APP + "brand_new_app/feature.py": feature("brand-new-app", "app"),
        APP + "brand_new_app/service.py": "from app.jobs import a\n",
    }
    assert "app.brand_new_app" not in str(CONFIG)
    assert [entry["path"] for entry in layer_violations(sources)] == [APP + "jobs/a.py"]


def test_an_app_package_outside_every_layer_is_a_violation():
    sources = {APP + "unclassified_thing/helper.py": "VALUE = 1\n"}
    assert [entry["fingerprint"] for entry in layer_violations(sources)] == ["<module>:<uncovered>"]


def test_a_tier_folder_holds_only_feature_packages():
    # PA-5.3: app/platform/__init__.py with only its docstring is fine; code in it or a
    # loose module beside the feature packages belongs to no layer.
    assert layer_violations({APP + "platform/__init__.py": '"""Platform capabilities."""\n'}) == []
    sources = {APP + "platform/__init__.py": "VALUE = 1\n", APP + "apps/loose.py": "VALUE = 1\n"}
    assert sorted(entry["path"] for entry in layer_violations(sources)) == [APP + "apps/loose.py",
                                                                          APP + "platform/__init__.py"]


def test_a_feature_without_a_tier_and_a_nested_feature_with_another_tier_are_violations():
    untiered = {APP + "platform/chat/feature.py": "FEATURE = FeatureModule(id='chat', title='T')\n"}
    assert "<module>:<missing-tier>" in {entry["fingerprint"] for entry in layer_violations(untiered)}

    conflicting = {
        APP + "apps/rpg/feature.py": feature("rpg", "app"),
        APP + "apps/rpg/edge/hermes/feature.py": feature("hermes", "platform", ("rpg",)),
    }
    assert {entry["fingerprint"] for entry in layer_violations(conflicting)} == {
        "<module>:<tier-conflict>:app.apps.rpg.edge.hermes"
    }


def test_nested_features_and_transitional_owners_belong_to_their_unit():
    sources = {
        APP + "apps/rpg/feature.py": feature("rpg", "app"),
        APP + "apps/rpg/edge/hermes/feature.py": feature("hermes", "app", ("rpg",)),
        APP + "apps/rpg/edge/hermes/flow.py": "from app.apps.rpg import engine\n",
        APP + "apps/rpg/engine.py": "VALUE = 1\n",
        APP + "apps/rpg/edge/replay/adapter.py": "from app.apps.rpg import engine\n",
    }
    assert not layer_violations(sources)


PROVENANCE_CASES = [
    ("module_alias", "import external\nmodule_alias = external\nmodule_alias.method = replacement", 1),
    ("alias_chain", "import external\na = external\nb = a\nb.method = replacement", 1),
    ("importlib", "import importlib\nm = importlib.import_module('external')\nm.method = replacement", 1),
    ("importlib_alias", "from importlib import import_module as load\nm = load('external')\nm.method = replacement", 1),
    ("builtin_import", "m = __import__('external')\nm.method = replacement", 1),
    ("getattr_class", "import external\ntarget = getattr(external, 'Foreign')\ntarget.method = replacement", 1),
    ("foreign_class_type", "from external import Foreign\ndef patch(target: type[Foreign]):\n    target.method = replacement", 1),
    ("typing_type", "from typing import Type as Class\nfrom external import Foreign\ndef patch(target: Class[Foreign]):\n    target.method = replacement", 1),
    ("forward_type", "from external import Foreign\ndef patch(target: 'type[Foreign]'):\n    target.method = replacement", 1),
    ("annotated_type", "from typing import Annotated\nfrom external import Foreign\ndef patch(target: Annotated[type[Foreign], 'metadata']):\n    target.method = replacement", 1),
    ("union_type", "from external import Foreign\ndef patch(target: type[Foreign] | None):\n    target.method = replacement", 1),
    ("type_alias", "from external import Foreign\nClass = type[Foreign]\ndef patch(target: Class):\n    target.method = replacement", 1),
    ("module_parameter", "from types import ModuleType\ndef patch(target: ModuleType):\n    target.method = replacement", 1),
    ("class_annotation", "from external import Foreign\ntarget: type[Foreign]\ntarget.method = replacement", 1),
    ("foreign_default", "from external import Foreign\ndef patch(target=Foreign):\n    target.method = replacement", 1),
    ("local_class_alias", "class Local:\n    pass\ntarget_cls = Local\ntarget_cls.method = replacement", 0),
    ("local_class_type", "class Local:\n    pass\ndef patch(target: type[Local]):\n    target.method = replacement", 0),
    ("local_union", "class Local:\n    pass\ndef patch(cls: type[Local] | None):\n    cls.method = replacement", 0),
    ("dynamic_local_class", "target_cls = type('Local', (), {})\ntarget_cls.method = replacement", 0),
    ("parameter_shadow", "import external\ndef change(external):\n    external.method = replacement", 0),
    ("local_shadow", "import external\ndef change():\n    external.method = replacement\n    external = object()", 0),
    ("local_reassignment", "import external\nexternal = object()\nexternal.method = replacement", 0),
    ("known_foreign_instance", "from external import Foreign\ninstance = Foreign()\ninstance.method = replacement", 0),
    ("typed_foreign_instance", "from external import Foreign\ndef patch(instance: Foreign):\n    instance.method = replacement", 0),
    ("foreign_instance_class", "from external import Foreign\ninstance = Foreign()\ninstance.__class__.method = replacement", 1),
    ("own_classmethod", "class Local:\n    @classmethod\n    def change(cls):\n        cls.method = replacement", 0),
    ("own_instance_type", "class Local:\n    pass\ninstance = Local()\ntype(instance).method = replacement", 0),
    ("local_subclass", "from external import Foreign\nclass Local(Foreign):\n    pass\nLocal.method = replacement", 0),
    ("own_class_member_foreign", "from external import Foreign\nclass Local:\n    Member = Foreign\n    def patch(self):\n        self.Member.method = replacement", 1),
    ("nested_own_class", "class Local:\n    class Member:\n        pass\ntarget_cls = Local.Member\ntarget_cls.method = replacement", 0),
    ("closure", "import external\ndef outer():\n    target = external\n    def inner():\n        target.method = replacement", 1),
    ("global_not_closure", "import external\ndef outer():\n    external = object()\n    def inner():\n        global external\n        external.method = replacement", 1),
    ("nonlocal_alias", "import external\ndef outer():\n    target = external\n    def inner():\n        nonlocal target\n        target.method = replacement", 1),
    ("branch_alias", "import external\nif condition:\n    target = external\nelse:\n    target = object()\ntarget.method = replacement", 1),
    ("loop_alias", "import external\nfor target in [external]:\n    target.method = replacement", 1),
    ("loop_zero_iteration", "import external\nfor external in items:\n    pass\nexternal.method = replacement", 1),
    ("comprehension_shadow", "import external\nvalues = [setattr(external, 'method', replacement) for external in items]", 0),
    ("comprehension_alias", "import external\nvalues = [setattr(target, 'method', replacement) for target in [external]]", 1),
    ("registry_alias", "import sys\nmodules = sys.modules\nmodules['external'] = replacement", 1),
    ("registry_get", "import sys\nm = sys.modules.get('external')\nm.method = replacement", 1),
    ("registry_value_alias", "import sys\nm = sys.modules['external']\nm.method = replacement", 1),
    ("meta_path_alias", "import sys\nhooks = sys.meta_path\nhooks.append(finder)", 1),
    ("builtin_setter_alias", "assign = setattr\nimport external\nassign(external, 'method', replacement)", 1),
    ("shadowed_setter", "import external\ndef patch(setattr):\n    setattr(external, 'method', replacement)", 0),
    ("local_index_read", "import external\nlocal[external.index] = replacement", 0),
    ("implicit_loop_store", "import external\nfor external.method in items:\n    pass", 1),
    ("implicit_with_store", "import external\nwith manager as external.method:\n    pass", 1),
    ("class_factory_hint", "from external import load_class\ntarget_cls = load_class()\ntarget_cls.method = replacement", 1),
    ("function_class_name_collision", "from external import Foreign\nclass Factory:\n    pass\ndef Factory():\n    def nested(target: type[Foreign]):\n        target.method = replacement", 1),
    ("getattr_owned_member", "from external import Foreign\nclass Local:\n    Member = Foreign\ngetattr(Local, 'Member').method = replacement", 1),
    ("class_redefinition", "from external import Foreign\nclass Local:\n    Member = Foreign\nold = Local\nclass Local:\n    Member = object()\nold.Member.method = replacement", 1),
    ("own_metaclass", "class Meta(type):\n    pass\nclass Local(metaclass=Meta):\n    pass\ntype(Local).method = replacement", 0),
    ("match_shadow", "import external\nmatch incoming:\n    case external:\n        external.method = replacement", 0),
    ("match_foreign_alias", "import external\nmatch external:\n    case target:\n        target.method = replacement", 1),
    ("function_match_shadow", "import external\ndef change():\n    external.method = replacement\n    match incoming:\n        case external:\n            pass", 0),
    ("comprehension_walrus", "import external\nresult = [(alias := external) for item in [1]]\nalias.method = replacement", 1),
    ("overridable_default", "def patch(target_cls=None):\n    target_cls.method = replacement", 1),
    ("inherited_own_metaclass", "class Meta(type):\n    pass\nclass Base(metaclass=Meta):\n    pass\nclass Local(Base):\n    pass\ntype(Local).method = replacement", 0),
    ("typed_own_factory", "class Local:\n    pass\ndef factory() -> type[Local]:\n    return Local\ntarget_cls = factory()\ntarget_cls.method = replacement", 0),
    ("typed_foreign_factory", "from external import Foreign\ndef factory() -> type[Foreign]:\n    return Foreign\ntarget = factory()\ntarget.method = replacement", 1),
]


@pytest.mark.parametrize("name,source,count", PROVENANCE_CASES, ids=[case[0] for case in PROVENANCE_CASES])
def test_foreign_write_provenance(name, source, count):
    current = report({APP + "platform/chat/a.py": source})
    assert current["errors"] == [], name
    assert sum(entry["count"] for entry in current["violations"] if entry["rule"] == "AL003") == count


def test_alias_fingerprints_use_actual_qualified_target_with_scoped_imports():
    source = "import first as target\ntarget.method = replacement\ndef patch():\n    import second as target\n    target.method = replacement"
    current = report({APP + "platform/chat/a.py": source})
    assert {entry["fingerprint"] for entry in current["violations"] if entry["rule"] == "AL003"} == {
        "<module>:first.method", "patch:second.method",
    }


def test_install_hook_cannot_hide_its_patch_behind_a_module_alias():
    current = report({APP + "platform/chat/a.py": "import external\ndef install_hooks():\n    target = external\n    target.method = replacement"})
    assert {entry["rule"] for entry in current["violations"]} >= {"AL003", "AL004"}


def test_owned_class_metaclass_fingerprint_never_contains_definition_line():
    source = "class Local:\n    pass\ntype(Local).method = replacement"
    before = report({APP + "platform/chat/a.py": source})
    moved = report({APP + "platform/chat/a.py": "\n\n" + source})
    assert lint.compare(moved, before) == []
    assert {entry["fingerprint"] for entry in before["violations"]} == {"<module>:builtins.type.method"}


def test_compliant_owners_local_classes_and_tests_are_allowed():
    sources = {
        APP + "config/a.py": "import os\nos.getenv('X')",
        APP + "persistence/job_repository.py": "sql = 'SELECT * FROM omnix_jobs'",
        APP + "persistence/blob_store.py": "LocalBlobStore()",
        APP + "composition/production.py": "bootstrap_local_tenant()",
        APP + "platform/chat/a.py": "class Local:\n    pass\nLocal.method = replacement\n@router.post('/api/a')\nasync def route():\n    await work()",
        APP + "apps/rpg/foundation/core/a.py": "import random\nrandom.Random(42)",
        "src/tests/test_example.py": "import builtins\nbuiltins.open = fake\nprint('test')",
    }
    assert report(sources)["violations"] == []


def test_cycles_with_three_packages_and_different_modules_are_detected():
    sources = {APP + "platform/chat/a.py": "import app.jobs.b", APP + "jobs/a.py": "import app.providers.b",
               APP + "providers/a.py": "import app.platform.chat.b", APP + "platform/chat/b.py": "",
               APP + "jobs/b.py": "", APP + "providers/b.py": ""}
    cycles = [entry for entry in report(sources)["violations"] if entry["rule"] == "AL002"]
    assert len(cycles) == 3
    sources[APP + "providers/a.py"] = "def lazy():\n    import app.platform.chat.b"
    assert not [entry for entry in report(sources)["violations"] if entry["rule"] == "AL002"]


def test_production_cycle_graph_excludes_test_imports():
    sources = {APP + "jobs/a.py": "import app.platform.chat.a", APP + "platform/chat/a.py": "",
               APP + "platform/chat/test_old.py": "import app.jobs.a"}
    assert not [entry for entry in report(sources)["violations"] if entry["rule"] == "AL002"]


def test_new_cycle_edge_cannot_hide_in_an_existing_component():
    sources = {APP + "platform/chat/a.py": "import app.jobs.a", APP + "jobs/a.py": "import app.platform.chat.a\nimport app.providers.a",
               APP + "providers/a.py": "import app.platform.chat.a"}
    previous = report(sources)
    sources[APP + "platform/chat/a.py"] += "\nimport app.providers.a"
    assert any("AL002" in error for error in lint.compare(report(sources), previous))


def test_baseline_ignores_line_moves_but_detects_duplicate_violations():
    path = APP + "platform/chat/a.py"
    previous = report({path: "import external\nexternal.method = replacement"})
    moved = report({path: "\n\nimport external\nexternal.method = replacement"})
    assert lint.compare(moved, previous) == []
    duplicate = report({path: "import external\nexternal.method = replacement\nexternal.method = second"})
    assert any("AL003" in error for error in lint.compare(duplicate, previous))
    assert lint.compare(previous, duplicate)
    assert lint.compare(previous, duplicate, shrinking=True) == []


def test_fixes_require_shrinking_and_cannot_grow_on_update():
    previous = report({APP + "platform/chat/a.py": "print('old')"})
    fixed = report({APP + "platform/chat/a.py": ""})
    assert any("stale" in error for error in lint.compare(fixed, previous))
    assert lint.compare(fixed, previous, shrinking=True) == []
    assert lint.compare(previous, fixed, shrinking=True)


def test_policy_and_rule_changes_cannot_silently_weaken_the_baseline():
    current = report({})
    for field, value in (("policy_digest", "different"), ("rules", []), ("scope", "tests_only")):
        changed = deepcopy(current)
        changed[field] = value
        assert lint.compare(current, changed, shrinking=True)


@pytest.mark.parametrize("entry", [
    {"rule": "AL999", "path": "a", "fingerprint": "b", "count": 1},
    {"rule": "AL001", "path": "a", "fingerprint": "b", "count": True},
    {"rule": "AL001", "path": "a", "fingerprint": "b", "count": 0},
])
def test_invalid_baseline_entries_fail_closed(entry):
    with pytest.raises(lint.AnalysisError):
        lint.entry_counts({"violations": [entry]})


@pytest.mark.parametrize("registry", [
    {}, {"schema_version": 1, "checksums": {}},
    {"schema_version": 1, "checksums": {OLD: "not-a-checksum"}},
    {"schema_version": 1, "checksums": {lint.MIGRATIONS + "../escape.sql": "0" * 64}},
])
def test_invalid_checksum_registry_fails_closed(registry):
    with pytest.raises(lint.AnalysisError):
        lint.registry_checksums(registry)


HEADER = "-- omnix-migration: phase=expand transactional=true\n"


def test_new_migrations_need_a_header_and_expand_safety():
    assert [item.fingerprint for item in lint.migration_violations({NEW: "SELECT 1"}, {})] == ["missing_migration_header"]
    destructive = HEADER + "ALTER TABLE omnix_things DROP COLUMN legacy;"
    assert [item.fingerprint for item in lint.migration_violations({NEW: destructive}, {})] == [
        "destructive_change_in_expand_migration"
    ]
    contract = destructive.replace("phase=expand", "phase=contract")
    assert lint.migration_violations({NEW: contract}, {}) == []


def test_indexes_on_large_tables_must_be_built_concurrently():
    blocking = HEADER + "CREATE INDEX idx_jobs_kind ON omnix_jobs (kind);"
    assert [item.fingerprint for item in lint.migration_violations({NEW: blocking}, {})] == [
        "blocking_index_on_large_table:omnix_jobs"
    ]
    concurrent = (
        "-- omnix-migration: phase=expand transactional=false\n"
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_jobs_kind ON omnix_jobs (kind)"
    )
    assert lint.migration_violations({NEW: concurrent}, {}) == []
    small_table = HEADER + "CREATE INDEX idx_policy ON omnix_retention_policies (record_type);"
    assert lint.migration_violations({NEW: small_table}, {}) == []


def test_migrations_append_without_editing_or_renumbering_historical_duplicates():
    second_old = lint.MIGRATIONS + "0001_legacy.sql"
    protected = {OLD: lint.checksum("SELECT 1\n"), second_old: lint.checksum("SELECT 2\n")}
    current = {OLD: "SELECT 1\r\n", second_old: "SELECT 2\n", NEW: HEADER + "SELECT 3\n"}
    assert lint.migration_violations(current, protected) == []
    current[OLD] = "SELECT 4\n"
    assert lint.migration_violations(current, protected)[0].fingerprint == "existing_migration_changed_or_removed"
    del current[OLD]
    assert any(item.path == OLD for item in lint.migration_violations(current, protected))


def test_migrations_reject_duplicate_renamed_deleted_and_out_of_order_files():
    protected = {NEW: lint.checksum("SELECT 1")}
    sources = {NEW: "SELECT 1", OLD: "SELECT 2", lint.MIGRATIONS + "2_duplicate.sql": "SELECT 3"}
    violations = lint.migration_violations(sources, protected)
    assert any(item.fingerprint.startswith("new_duplicate") for item in violations)
    assert any(item.fingerprint.startswith("new_migration_before") for item in violations)


def make_repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    subprocess.run(["git", "init", "--quiet", str(root)], check=True, capture_output=True)
    config_path = root / "resources/architecture/layers.toml"
    config_path.parent.mkdir(parents=True)
    config_path.write_text((SCRIPTS.parent / "resources/architecture/layers.toml").read_text(encoding="utf-8"), encoding="utf-8")
    old = root / OLD
    old.parent.mkdir(parents=True)
    old.write_text("SELECT 1\n", encoding="utf-8")
    (root / lint.REGISTRY).write_text(json.dumps({"schema_version": 1, "checksums": {OLD: lint.checksum("SELECT 1\n")}}), encoding="utf-8")
    source = root / APP / "chat/a.py"
    source.parent.mkdir(parents=True)
    source.write_text("print('old')", encoding="utf-8")
    subprocess.run(["git", "add", "resources", "src"], cwd=root, check=True, capture_output=True)
    return root, source


def run_lint(root, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "architecture_lint.py"), "--root", str(root), *args],
                          capture_output=True, encoding="utf-8")


def test_cli_initializes_then_refuses_growth_and_requires_shrinking(tmp_path):
    root, source = make_repo(tmp_path)
    assert run_lint(root, "--update-baseline").returncode == 0
    assert run_lint(root, "--check").returncode == 0
    baseline = root / "resources/architecture/lint-baseline.json"
    saved = baseline.read_bytes()
    source.write_text("print('old')\nprint('new')", encoding="utf-8")
    assert run_lint(root, "--update-baseline").returncode == 1
    assert baseline.read_bytes() == saved
    source.write_text("", encoding="utf-8")
    assert run_lint(root, "--check").returncode == 1
    assert run_lint(root, "--update-baseline").returncode == 0
    assert run_lint(root, "--check").returncode == 0


def test_cli_registry_fallback_protects_migrations_even_on_initialization(tmp_path):
    root, _ = make_repo(tmp_path)
    (root / OLD).write_text("SELECT 2", encoding="utf-8")
    result = run_lint(root, "--update-baseline")
    assert result.returncode == 1
    assert "AL014" in result.stderr
    assert not (root / "resources/architecture/lint-baseline.json").exists()


def test_cli_cannot_overwrite_baseline_via_output_or_certify_invalid_python(tmp_path):
    root, source = make_repo(tmp_path)
    assert run_lint(root, "--update-baseline").returncode == 0
    baseline = root / "resources/architecture/lint-baseline.json"
    saved = baseline.read_bytes()
    assert run_lint(root, "--check", "--output", str(baseline)).returncode == 2
    assert baseline.read_bytes() == saved
    source.write_text("return 42", encoding="utf-8")
    assert run_lint(root, "--update-baseline").returncode == 1
    assert baseline.read_bytes() == saved


def test_reference_migrations_uses_immutable_resolved_commit(tmp_path):
    root, _ = make_repo(tmp_path)
    subprocess.run(["git", "-c", "user.name=Architecture Tests", "-c", "user.email=architecture@example.invalid",
                    "commit", "--quiet", "-m", "synthetic migration reference"], cwd=root, check=True, capture_output=True)
    assert lint.reference_migrations(root, "HEAD") == {OLD: lint.checksum("SELECT 1\n")}
    assert lint.reference_migrations(root, "origin/main") is None


def test_a_declared_use_allows_the_contract_import_in_one_direction():
    sources = {
        APP + "platform/image/feature.py": feature("image", "platform"),
        APP + "apps/rpg/feature.py": "FEATURE = FeatureModule(id='rpg', title='T', tier='app', uses=('image',))\n",
        APP + "platform/image/contracts.py": "class Provider: ...\n",
        APP + "apps/rpg/adapter.py": "from app.platform.image.contracts import Provider\n",
    }
    assert not layer_violations(sources)

    sources[APP + "apps/rpg/adapter.py"] = "from app.platform.image.providers import Provider\n"
    assert layer_violations(sources)


HISTORICAL = "resources/architecture/historical-table-owners.json"


def _owned_tables(**owners):
    import json as _json

    migration = "".join(f"CREATE TABLE {table} (id int);\n" for table in owners)
    tables = {table: {"owner": owner, "created_by": "0001_platform"} for table, owner in owners.items()}
    return {OLD: migration, HISTORICAL: _json.dumps({"schema_version": 1, "tables": tables})}


def _al016(sources):
    return {entry["fingerprint"] for entry in report(sources)["violations"] if entry["rule"] == "AL016"}


def test_al016_flags_sql_against_another_modules_table_in_a_table_position():
    sources = {**_owned_tables(omnix_rpg_turns="rpg", omnix_chat_sessions="chat"),
               APP + "platform/chat/a.py": "SQL = 'SELECT id FROM omnix_rpg_turns'\nOWN = 'UPDATE omnix_chat_sessions SET x = 1'\n"
                                  "NOTE = 'the omnix_rpg_turns table is RPG data'\n"}
    assert _al016(sources) == {"<module>:omnix_rpg_turns"}


def test_al016_flags_kernel_code_naming_a_module_table():
    sources = {**_owned_tables(omnix_rpg_turns="rpg"),
               APP + "persistence/retention.py": "SQL = 'DELETE FROM omnix_rpg_turns WHERE x'\n"}
    assert _al016(sources) == {"<module>:omnix_rpg_turns"}


def test_al016_checks_migrations_in_module_folders_and_allows_registration_rows():
    sources = {**_owned_tables(omnix_chat_sessions="chat", omnix_retention_policies="kernel"),
               APP + "apps/rpg/migrations/0200_rpg_extra.sql": (
                   "ALTER TABLE omnix_chat_sessions ADD COLUMN x int;\n"
                   "INSERT INTO omnix_retention_policies (record_type) VALUES ('rpg') ON CONFLICT DO NOTHING;\n")}
    assert _al016(sources) == {"<migration>:alter table:omnix_chat_sessions"}


def test_a_migration_moved_into_its_modules_folder_is_not_a_change():
    sql = "-- omnix-migration: phase=expand transactional=true\nSELECT 1;\n"
    protected = {OLD: lint.checksum(sql)}
    moved = {APP + "platform/chat/migrations/0001_platform.sql": sql}
    assert not [entry for entry in lint.measure({**DECLARED_FEATURES, **moved}, CONFIG, protected)["violations"]
                if entry["rule"] == "AL014"]


def test_a_sql_file_outside_the_three_migration_places_is_a_violation():
    sources = {APP + "apps/rpg/foundation/persistence/migrations/v8.sql": "SELECT 1;\n"}
    assert {(entry["path"], entry["fingerprint"]) for entry in report(sources)["violations"] if entry["rule"] == "AL014"} == {
        (APP + "apps/rpg/foundation/persistence/migrations/v8.sql", "stray_schema_migration"),
    }


def _al017(sources):
    return sorted(entry["fingerprint"] for entry in report(sources)["violations"] if entry["rule"] == "AL017")


def test_rpg_contexts_import_only_the_contexts_below_them():
    """Track R-2: foundation < rules < world < narration < genesis < session < edge."""
    # Upward, at any scope: a violation naming both contexts and the entry.
    assert _al017({APP + "apps/rpg/rules/combat/a.py": "def work():\n    from app.apps.rpg.narration import b",
                   APP + "apps/rpg/narration/b.py": ""}) == ["rules->narration:narration"]
    # Downward and within a context: free.
    assert _al017({APP + "apps/rpg/session/a.py": "import app.apps.rpg.foundation.core.b\nimport app.apps.rpg.session.c",
                   APP + "apps/rpg/foundation/core/b.py": "", APP + "apps/rpg/session/c.py": ""}) == []
    # A subpackage entry decides its own context, and importing it does not
    # count as importing its parent package: worlds -> session.genesis is genesis -> genesis.
    assert _al017({APP + "apps/rpg/genesis/worlds/a.py": "from app.apps.rpg.genesis.forge import forge",
                   APP + "apps/rpg/genesis/forge/forge.py": "", APP + "apps/rpg/session/__init__.py": ""}) == []
    # Every top-level entry belongs to a context.
    assert _al017({APP + "apps/rpg/brand_new/a.py": "x = 1"}) == ["rpg_entry_without_context:brand_new"]


def test_rpg_turn_path_rules_leave_the_reducer_persistence_and_modules_off_the_turn_path_alone():
    body = ("def turn(session, simulation_state):\n    save_session(session)\n    simulation_state['tick'] = 1\n"
            "    return session.get('simulation_state')\n")

    def rules(sources):
        return {entry["rule"] for entry in report(sources)["violations"]}

    assert {"AL018", "AL019", "AL020"} <= rules({APP + "apps/rpg/edge/api/turn_pipeline.py": body})
    assert not {"AL019", "AL020"} & rules({APP + "apps/rpg/foundation/state/reducer.py": body})
    assert "AL018" not in rules({APP + "apps/rpg/session/persistence/session_records.py": body})
    assert not {"AL018", "AL019", "AL020"} & rules({APP + "apps/rpg/session/not_on_the_turn_path.py": body})


def test_world_content_counts_strings_that_name_the_world_outside_docstrings_and_bundles():
    def names(sources):
        return [entry["fingerprint"] for entry in report(sources)["violations"] if entry["rule"] == "AL021"]

    code = '"""Bran keeps the tavern (a docstring may say so)."""\nPLACE = "loc_tavern"\nWHO = "Branwen"\n'
    assert names({APP + "apps/rpg/world/a.py": code}) == ["loc_tavern"]  # a whole name, not part of one
    assert names({APP + "apps/rpg/genesis/worlds/a.py": code}) == []  # worlds are made outside the engine contexts


def test_rule_packages_keep_their_private_names_and_their_direction():
    def found(sources):
        return sorted((entry["rule"], entry["fingerprint"]) for entry in report(sources)["violations"]
                      if entry["rule"] in {"AL024", "AL025"})

    rules_at = APP + "apps/rpg/rules/"
    held = {rules_at + "crime/a.py": "def _seen(): ...\ndef seen(): ...\n", rules_at + "dice.py": "def _die(): ...\n"}
    # A package's own modules share its private names; one direction between two packages is no cycle, and a single
    # module at the top of rules is no package.
    assert found({**held, rules_at + "crime/b.py": "from .a import _seen",
                  rules_at + "party/b.py": "from app.apps.rpg.rules.crime.a import seen"}) == []
    assert found({**held, rules_at + "crime/b.py": "from app.apps.rpg.rules import dice",
                  rules_at + "dice.py": "from app.apps.rpg.rules.crime import b"}) == []
    # From outside, by name or through the module, under any alias.
    assert found({**held, rules_at + "party/b.py": "from app.apps.rpg.rules.crime.a import _seen as seen"}) == [
        ("AL025", "crime.a._seen")]
    assert found({**held, APP + "apps/rpg/edge/c.py": "from app.apps.rpg.rules import dice as d\nd._die()"}) == [
        ("AL025", "dice._die")]


@pytest.mark.parametrize(("handler", "silent"), [
    ("except Exception:\n        return {}", True),
    ("except:\n        return {}", True),
    ("except (ValueError, Exception) as exc:\n        logger.debug('failed', exc_info=True)", True),
    ("except ValueError:\n        return {}", False),
    ("except Exception:\n        logger.warning('failed', exc_info=True)", False),
    ("except Exception as exc:\n        raise Refused from exc", False),
])
def test_al026_counts_broad_handlers_that_tell_nobody(handler, silent):
    body = f"def read():\n    try:\n        work()\n    {handler}\n"
    found = [(entry["path"], entry["fingerprint"]) for entry in report({
        APP + "apps/rpg/world/a.py": body, APP + "platform/chat/a.py": body})["violations"] if entry["rule"] == "AL026"]
    assert found == ([(APP + "apps/rpg/world/a.py", "read")] if silent else [])


def _acquisitions(sources):
    return sorted((entry["path"], entry["fingerprint"]) for entry in report(sources)["violations"]
                  if entry["rule"] == "AL023")


def test_al023_counts_acquisitions_and_aliases_not_type_imports_or_strings():
    owner = APP + "apps/rpg/foundation/provider_access.py"
    other = APP + "apps/rpg/narration/a.py"
    assert _acquisitions({owner: "from app.providers import service\nservice.get_provider()"}) == []
    assert _acquisitions({other: "from app.providers.base import ChatMessage, ProviderError\n"
                                 "from app.providers.structured import StructuredOutputGateway\n"
                                 "MESSAGE = 'get_provider() returned no provider'"}) == []
    assert _acquisitions({other: "from app.providers import registry\nfactory = registry.get_provider\n"}) == [
        (other, "app.providers.registry.get_provider")]
    assert _acquisitions({other: "def build(provider_factory):\n    return provider_factory('x', {})"}) == [
        (other, "provider_factory")]
    assert _acquisitions({other: "import app.providers.hermes_client as hermes\nhermes.HermesSidecarClient()"}) == [
        (other, "app.providers.hermes_client.HermesSidecarClient")]
    assert _acquisitions({other: "from app.apps.rpg.foundation.provider_access import provider_for\nprovider_for('x')"}) == []

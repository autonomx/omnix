from __future__ import annotations

from scripts.check_rpg_file_lines import DEFAULT_LIMIT, DEFAULT_PATHS, find_oversized_files


def test_every_rpg_file_is_under_1000_lines(tmp_path) -> None:
    assert DEFAULT_LIMIT == 999

    accepted = tmp_path / "src" / "app" / "apps" / "rpg" / "within_budget.py"
    accepted.parent.mkdir(parents=True)
    accepted.write_text("\n".join("pass" for _ in range(DEFAULT_LIMIT)), encoding="utf-8")

    rejected = tmp_path / "src" / "app" / "apps" / "rpg" / "over_budget.py"
    rejected.write_text("\n".join("pass" for _ in range(DEFAULT_LIMIT + 1)), encoding="utf-8")

    findings = find_oversized_files(
        [accepted.parent],
        root=tmp_path,
        extensions=(".py",),
    )

    assert [(finding.path, finding.lines, finding.limit) for finding in findings] == [
        ("src/app/apps/rpg/over_budget.py", DEFAULT_LIMIT + 1, DEFAULT_LIMIT)
    ]


def test_the_limit_covers_the_rpgs_tests_web_and_scripts_but_no_generated_file(tmp_path) -> None:
    long = "x\n" * (DEFAULT_LIMIT + 1)
    for path in ("src/tests/rpg/playthrough/test_a.py", "src/tests/unit/test_rpg_b.py", "scripts/rpg_c.py",
                 "scripts/other.py", "web/src/features/rpg/D.tsx", "web/src/features/rpg/api/generated.ts",
                 "web/tests/e2e/rpg-e.spec.ts", "web/src/features/trading/F.tsx"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(long, encoding="utf-8")

    assert [finding.path for finding in find_oversized_files(DEFAULT_PATHS, root=tmp_path)] == [
        "scripts/rpg_c.py", "src/tests/rpg/playthrough/test_a.py", "src/tests/unit/test_rpg_b.py",
        "web/src/features/rpg/D.tsx", "web/tests/e2e/rpg-e.spec.ts"]

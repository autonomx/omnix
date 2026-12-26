"""The play screen's look keeps its rules (docs/rpg/design/play-screen-look.md, section 8, scripts)."""
from __future__ import annotations

from pathlib import Path

from scripts import check_play_screen_look as look


def test_nothing_moves_outside_the_motion_gate() -> None:
    assert look.motion_gate_problems() == []


def test_literal_timings_stay_under_their_ceiling() -> None:
    assert look.literal_timings() <= look.LITERAL_TIMING_CEILING


def test_the_app_themes_leave_a_screen_with_its_own_theme_alone() -> None:
    assert look.global_rpg_selectors() == []
    assert look.unguarded_app_theme_selectors() == []


def test_the_gate_checker_finds_what_it_must(tmp_path: Path) -> None:
    sheet = tmp_path / "x.css"
    sheet.write_text(
        ".a { transition: width 1s, color 1s; }\n"
        ".b { transition: color 1s, background-color 1s; }\n"
        ".c { animation: spin 1s; }\n"
        "@media (prefers-reduced-motion: no-preference) {\n"
        "  :root:not(.omnix-reduce-motion) .d { animation: spin 1s; transition: all 1s; }\n"
        "  .e { animation: spin 1s; }\n"
        "}\n"
        "@keyframes spin { to { transform: rotate(1turn); } }\n",
        encoding="utf-8",
    )
    decls = look.declarations(sheet)
    outside = [d.prop + ("" if look.gated(d) else "!") for d in decls if d.prop in ("transition", "animation")]
    assert outside == ["transition!", "transition!", "animation!", "animation", "transition", "animation!"]
    assert look._transition_properties("width 1s, color 1s, transform 1s cubic-bezier(0, 0, 1, 1)") == [
        "width", "color", "transform"]


def test_a_list_is_split_at_its_own_commas_only() -> None:
    assert look._split_list(":is(a, b:not(.x, .y)) c, d") == [":is(a, b:not(.x, .y)) c", " d"]
    assert look._split_list("a, b") == ["a", " b"] and look._split_list("a") == ["a"]


def _catalog_lists(field: str) -> set[str]:
    """Every string in the table theme catalog's `aliases` or `artStyles` lists (web/src/features/rpg/rpgTableThemes.ts)."""
    import re

    text = (Path(__file__).resolve().parents[3] / "web/src/features/rpg/rpgTableThemes.ts").read_text(encoding="utf-8")
    found: set[str] = set()
    for body in re.findall(rf"\b{field}: \[([^\]]*)\]", text):
        found.update(re.findall(r"'([a-z0-9_]+)'", body))
    return found


def test_every_built_in_genre_and_art_style_has_a_table_theme() -> None:
    """A new art style or built-in genre arrives with its table theme in the same change (play-screen-look.md, 6.4)."""
    from app.apps.rpg.genesis.creator.defaults import _GENRE_ROLES
    from app.apps.rpg.world.map_atlas import ART_STYLES

    aliases = _catalog_lists("aliases")
    assert aliases, "the catalog's aliases were not found"
    assert sorted(set(_GENRE_ROLES) - aliases) == []
    assert sorted(set(ART_STYLES) - _catalog_lists("artStyles")) == []

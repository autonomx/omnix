"""Checks the play screen's look holds to its rules (docs/rpg/design/play-screen-look.md, section 8, scripts).

- The motion gate (2.6, Q-594): outside `@media (prefers-reduced-motion: no-preference)` with a selector under
  `:root:not(.omnix-reduce-motion)`, no stylesheet of the RPG or of the shared motion layer runs an animation, and a
  transition names only colour-type properties.
- Literal timings (rule 2): the count of transition and animation declarations with a literal time in the RPG's
  stylesheets, held under a ceiling that each step lowers.
- No global stylesheet restyles an `.rpg-` class (6.3, Q-600): the table themes own the play screen's look.
- A global stylesheet's app-theme rule for a plain element (`button`, `input`, `p`) leaves a screen with a theme of its
  own alone, by the `OWN_THEME` guard; otherwise the app's brightness would show through a genre theme.

    python scripts/check_play_screen_look.py
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "src"
RPG_CSS = WEB / "features" / "rpg"
MOTION_CSS = WEB / "design" / "motion.css"
GLOBAL_SHEETS = ("styles.css", "appearance-overrides.css", "theme-presets.css", "liquid-glass-theme.css")

GATE = "@media (prefers-reduced-motion: no-preference)"
GATE_SELECTOR = ":root:not(.omnix-reduce-motion)"
ALLOWED_TRANSITION = frozenset({
    "color", "background-color", "border-color", "outline-color", "text-decoration-color", "fill", "stroke",
})
LITERAL_TIME = re.compile(r"(?<![\w-])\d*\.?\d+m?s\b")


@dataclass(frozen=True)
class Declaration:
    path: Path
    line: int
    prop: str
    value: str
    preludes: tuple[str, ...]  # the at-rules and selectors that hold it, outermost first


def _strip_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", lambda match: re.sub(r"[^\n]", " ", match.group(0)), text, flags=re.S)


def declarations(path: Path) -> list[Declaration]:
    """Every declaration in a stylesheet with the blocks around it. A small brace walker: enough for our CSS."""
    text = _strip_comments(path.read_text(encoding="utf-8"))
    found: list[Declaration] = []
    stack: list[str] = []
    buffer = ""
    line = 1
    start_line = 1
    for char in text:
        if char == "\n":
            line += 1
        if char == "{":
            stack.append(" ".join(buffer.split()))
            buffer = ""
            start_line = line
        elif char == "}":
            _flush(found, path, buffer, stack, start_line)
            buffer = ""
            if stack:
                stack.pop()
        elif char == ";":
            _flush(found, path, buffer, stack, start_line)
            buffer = ""
            start_line = line
        else:
            if not buffer.strip():
                start_line = line
            buffer += char
    return found


def _flush(found: list[Declaration], path: Path, buffer: str, stack: list[str], line: int) -> None:
    text = " ".join(buffer.split())
    if ":" not in text or not stack or stack[-1].startswith("@"):
        return
    prop, value = text.split(":", 1)
    if not re.fullmatch(r"-{0,2}[a-z][a-z0-9-]*", prop.strip()):
        return
    found.append(Declaration(path, line, prop.strip().lower(), value.strip(), tuple(stack)))


def _split_list(value: str) -> list[str]:
    """A list at its own commas, not at those inside a function: ``:is(a, b) c, d`` is two selectors."""
    parts, depth = [""], 0
    for char in value:
        depth += (char == "(") - (char == ")")
        if char == "," and depth == 0:
            parts.append("")
        else:
            parts[-1] += char
    return parts


def gated(declaration: Declaration) -> bool:
    if GATE not in declaration.preludes:
        return False
    selector = declaration.preludes[-1]
    return all(part.strip().startswith(GATE_SELECTOR) for part in _split_list(selector))


def _transition_properties(value: str) -> list[str]:
    return [part.strip().split()[0] for part in _split_list(value) if part.strip()]


def stylesheets() -> list[Path]:
    return sorted(RPG_CSS.rglob("*.css")) + [MOTION_CSS]


def motion_gate_problems() -> list[str]:
    problems = []
    for path in stylesheets():
        for decl in declarations(path):
            if any(prelude.startswith("@keyframes") for prelude in decl.preludes) or gated(decl):
                continue
            where = f"{decl.path.relative_to(ROOT).as_posix()}:{decl.line}"
            if decl.prop in ("animation", "animation-name") and decl.value != "none":
                problems.append(f"{where}: {decl.prop} outside the motion gate")
            elif decl.prop in ("transition", "transition-property") and decl.value.split()[0] != "none":
                names = _transition_properties(decl.value) if decl.prop == "transition" else [
                    name.strip() for name in decl.value.split(",")]
                moving = [name for name in names if name not in ALLOWED_TRANSITION]
                if moving:
                    problems.append(f"{where}: transition of {', '.join(moving)} outside the motion gate")
    return problems


def literal_timings() -> int:
    """Transition and animation declarations in the RPG's stylesheets that name a literal time."""
    count = 0
    for path in sorted(RPG_CSS.rglob("*.css")):
        for decl in declarations(path):
            if decl.prop.startswith(("transition", "animation")) and LITERAL_TIME.search(decl.value):
                count += 1
    return count


# The count after step 3 moved the RPG's motion onto the tokens (play-screen-look.md, section 8): the ambient world
# loops, the dice and the speaking indicators keep their own tuned times. Each later step lowers it, none raises it.
LITERAL_TIMING_CEILING = 17


def global_rpg_selectors() -> list[str]:
    found = []
    for name in GLOBAL_SHEETS:
        path = WEB / name
        for number, line in enumerate(_strip_comments(path.read_text(encoding="utf-8")).splitlines(), start=1):
            if re.search(r"\.rpg-[a-z]", line) and "{" in line or re.search(r"\.rpg-[a-z][\w-]*\s*,\s*$", line):
                found.append(f"web/src/{name}:{number}")
    return found


OWN_THEME = ":where(:not([data-own-theme], [data-own-theme] *))"
_APP_THEME = re.compile(r'^:root(?:\[data-omnix-(?:theme|appearance)(?:=["\'][a-z-]+["\'])?\])+')
_PLAIN_ELEMENT = re.compile(r"^(?:(?:\.omnix-main|\.workspace-card)\s+)?(?:(?!body\b)[a-z][a-z0-9]*|\.workspace-card)(?![\w.-])[^\s]*$")


def unguarded_app_theme_selectors(names: tuple[str, ...] = GLOBAL_SHEETS) -> list[str]:
    found = []
    for name in names:
        path = WEB / name
        for selector in re.findall(r"[^{};]+(?=\{)", _strip_comments(path.read_text(encoding="utf-8"))):
            for part in _split_list(selector):
                text = " ".join(part.split())
                match = _APP_THEME.match(text)
                if match and _PLAIN_ELEMENT.match(text[match.end():].strip()) and OWN_THEME not in text:
                    found.append(f"web/src/{name}: {text}")
    return found


def main() -> int:
    problems = motion_gate_problems()
    timings = literal_timings()
    if timings > LITERAL_TIMING_CEILING:
        problems.append(f"{timings} literal timings in the RPG's stylesheets, over the ceiling of {LITERAL_TIMING_CEILING}")
    problems += [f"{where}: an .rpg- selector in a global stylesheet" for where in global_rpg_selectors()]
    problems += [f"{where}: an app theme's plain-element rule without the own-theme guard"
                 for where in unguarded_app_theme_selectors()]
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problems; {timings} literal timings (ceiling {LITERAL_TIMING_CEILING})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

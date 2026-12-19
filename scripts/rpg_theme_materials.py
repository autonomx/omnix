"""Paints the table themes' surfaces (docs/rpg/design/play-screen-look.md, 6.5): for each genre theme ``material.webp``,
the page its text is on, and ``frame-material.webp``, its header, rail and (where the theme says so) its side panel.

Each is drawn here from seeded noise, so it is Omnix's own and comes out the same again, and tiles without a seam, so
a small card and the tall story show the same grain. ``materials.json`` keeps what the contrast test reads: each
file's hash and its lightest and darkest pixel, measured from the file as written.

    python scripts/rpg_theme_materials.py
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASSETS = Path(__file__).resolve().parents[1] / "web/src/features/rpg/themes/assets"
SIZE = 768
Field = np.ndarray


def rgb(value: str) -> np.ndarray:
    return np.array([int(value[at:at + 2], 16) for at in (1, 3, 5)], dtype=np.float64)


class Brush:
    """Seeded drawing on a square that wraps round at every edge."""

    def __init__(self, seed: int) -> None:
        self.rng = np.random.default_rng(seed)

    def layer(self, across: int, down: int) -> Field:
        grid = np.pad(self.rng.random((down, across)), 2, mode="wrap")
        scale_x, scale_y = SIZE / across, SIZE / down
        size = (round(grid.shape[1] * scale_x), round(grid.shape[0] * scale_y))
        big = np.asarray(Image.fromarray(grid.astype("f4")).resize(size, Image.Resampling.BICUBIC))
        left, top = round(2 * scale_x), round(2 * scale_y)
        return big[top:top + SIZE, left:left + SIZE].astype(np.float64)

    def noise(self, across: int, octaves: int = 5, fall: float = 0.55, stretch: float = 1.0) -> Field:
        """Fractal noise from 0 to 1; ``stretch`` above 1 draws it out sideways, as a grain."""
        total = np.zeros((SIZE, SIZE))
        for octave in range(octaves):
            cells = across * 2**octave
            total += fall**octave * self.layer(max(1, min(SIZE, round(cells / stretch))), min(SIZE, cells))
        return (total - total.min()) / np.ptp(total)

    def lines(self, draw: Callable[[ImageDraw.ImageDraw, np.random.Generator], None], blur: float = 0) -> Field:
        """Strokes drawn on three by three copies, so one that leaves an edge comes in at the other."""
        state = self.rng.bit_generator.state
        image = Image.new("L", (SIZE, SIZE))
        total = np.zeros((SIZE, SIZE))
        for dx in (-SIZE, 0, SIZE):
            for dy in (-SIZE, 0, SIZE):
                self.rng.bit_generator.state = state
                tile = Image.new("L", (3 * SIZE, 3 * SIZE))
                draw(ImageDraw.Draw(tile), self.rng)
                total = np.maximum(total, np.asarray(tile.crop((SIZE + dx, SIZE + dy, 2 * SIZE + dx, 2 * SIZE + dy))))
        image = Image.fromarray(np.pad(total, 32, mode="wrap").astype("u1")).filter(ImageFilter.GaussianBlur(blur))
        return np.asarray(image)[32:-32, 32:-32] / 255.0


def blend(low: str, high: str, amount: Field) -> np.ndarray:
    part = np.clip(amount, 0, 1)[..., None]
    return rgb(low) * (1 - part) + rgb(high) * part


def lay(under: np.ndarray, colour: str, strength: Field) -> np.ndarray:
    part = np.clip(strength, 0, 1)[..., None]
    return under * (1 - part) + rgb(colour) * part


def ridge(field: Field, width: float) -> Field:
    """Thin lines where the field crosses its middle: cracks and veins."""
    return np.clip(1 - np.abs(field - 0.5) / width, 0, 1)


def parchment(brush: Brush, pale: str, worn: str, stain: str) -> np.ndarray:
    cloud, blotch, fibre = brush.noise(3), brush.noise(7, 5, 0.6), brush.noise(96, 3, 0.7)
    page = blend(worn, pale, 1.25 - 1.25 * cloud + 0.1)
    page = lay(page, stain, np.clip(blotch - 0.6, 0, 1) * 1.6)
    page = lay(page, stain, ridge(brush.noise(4, 5, 0.6), 0.012) * 0.22)
    return page + ((fibre - 0.5) * 11)[..., None]


def leather(brush: Brush, light: str, dark: str, warm: str) -> np.ndarray:
    hide = blend(dark, light, brush.noise(4) * 1.1 - 0.05)
    hide = lay(hide, warm, np.clip(brush.noise(3) - 0.55, 0, 1) * 0.8)
    return hide + ((brush.noise(64, 3, 0.75) - 0.5) * 20)[..., None] + ((brush.noise(24, 4, 0.6, stretch=12) - 0.5) * 9)[..., None]


def iron(brush: Brush, light: str, dark: str, rust: str) -> np.ndarray:
    plate = blend(dark, light, brush.noise(5, 5, 0.6))
    plate = lay(plate, rust, np.clip(brush.noise(6) - 0.58, 0, 1) * 1.2)

    def scratches(pen: ImageDraw.ImageDraw, rng: np.random.Generator) -> None:
        for _ in range(60):
            x, y = rng.integers(SIZE, 2 * SIZE, 2)
            pen.line((x, y, x + rng.integers(20, 160), y + rng.integers(-40, 40)), fill=int(rng.integers(30, 110)))

    return lay(plate, "#8d867a", brush.lines(scratches, 0.6) * 0.35) + ((brush.noise(110, 2) - 0.5) * 14)[..., None]


def circuit(brush: Brush, light: str, dark: str, trace: str, glow: str) -> np.ndarray:
    glass = blend(dark, light, brush.noise(3) * 1.15 - 0.1)

    def traces(pen: ImageDraw.ImageDraw, rng: np.random.Generator) -> None:
        for _ in range(26):
            x, y = (int(value) for value in rng.integers(SIZE, 2 * SIZE, 2) // 16 * 16)
            for _ in range(int(rng.integers(2, 6))):
                run = int(rng.integers(2, 9)) * 16
                dx, dy = ((run, 0), (0, run), (run // 2, run // 2), (-run // 2, run // 2))[int(rng.integers(0, 4))]
                pen.line((x, y, x + dx, y + dy), fill=int(rng.integers(90, 200)), width=2)
                x, y = x + dx, y + dy
            pen.ellipse((x - 3, y - 3, x + 3, y + 3), fill=230)

    state = brush.rng.bit_generator.state
    halo = brush.lines(traces, 7)
    brush.rng.bit_generator.state = state
    glass = lay(glass, glow, halo * 1.1)
    glass = lay(glass, trace, brush.lines(traces, 0.4) * 0.42)
    return glass + ((brush.noise(128, 2) - 0.5) * 5)[..., None]


def nebula(brush: Brush, deep: str, cloud: str, star: str) -> np.ndarray:
    sky = blend(deep, cloud, np.clip(brush.noise(3, 6, 0.55) * 1.7 - 0.6, 0, 1))

    def stars(pen: ImageDraw.ImageDraw, rng: np.random.Generator) -> None:
        for _ in range(230):
            x, y = rng.integers(SIZE, 2 * SIZE, 2)
            reach = 1 if rng.random() > 0.86 else 0
            pen.ellipse((x - reach, y - reach, x + reach, y + reach), fill=int(rng.integers(70, 255)))

    sky = lay(sky, star, brush.lines(stars, 0.5))
    return sky + ((brush.noise(120, 2) - 0.5) * 3)[..., None]


def steel(brush: Brush, light: str, dark: str) -> np.ndarray:
    sheet = blend(dark, light, brush.noise(2, 4, 0.5) * 1.1 - 0.05)
    return sheet + ((brush.noise(96, 3, 0.7, stretch=24) - 0.5) * 5)[..., None]


def plaster(brush: Brush, light: str, dark: str, blood: str) -> np.ndarray:
    wall = blend(dark, light, brush.noise(4, 6, 0.6) * 1.1 - 0.05)
    wall = lay(wall, blood, np.clip(brush.noise(3) - 0.52, 0, 1) * 1.5)
    wall = lay(wall, "#050303", ridge(brush.noise(4, 6, 0.62), 0.016) * 0.8)
    return wall + ((brush.noise(90, 3) - 0.5) * 9)[..., None]


def paintings() -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Each theme's page and frame, by theme id."""
    return {
        "fantasy": (parchment(Brush(11), "#f4e6c4", "#dfc592", "#cfae76"), leather(Brush(12), "#452b17", "#22140a", "#5a3418")),
        "medieval": (parchment(Brush(21), "#e5d8ba", "#cbb88f", "#b9a37a"), iron(Brush(22), "#383632", "#181715", "#43301f")),
        "cyberpunk": (circuit(Brush(31), "#1e1438", "#0b0716", "#4a3a94", "#33165a"), circuit(Brush(32), "#140d26", "#05030b", "#23508a", "#1d1048")),
        "space": (nebula(Brush(41), "#08101f", "#132a4c", "#22395a"), nebula(Brush(42), "#03060d", "#0c1d38", "#2a4468")),
        "modern": (steel(Brush(51), "#ffffff", "#e9f0f8"), steel(Brush(52), "#3c5f7e", "#2c4963")),
        "horror": (plaster(Brush(61), "#2b1f1d", "#120c0c", "#3d1412"), plaster(Brush(62), "#1c1312", "#080505", "#360d0b")),
    }


def luminance(pixels: np.ndarray) -> np.ndarray:
    part = pixels / 255
    linear = np.where(part <= 0.03928, part / 12.92, ((part + 0.055) / 1.055) ** 2.4)
    return linear @ np.array([0.2126, 0.7152, 0.0722])


def written(pixels: np.ndarray) -> tuple[bytes, dict[str, Any]]:
    """The file's bytes, and what the contrast test needs to know of them."""
    out = io.BytesIO()
    Image.fromarray(pixels.clip(0, 255).round().astype("u1")).save(out, "WEBP", quality=80, method=6)
    data = out.getvalue()
    seen = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).reshape(-1, 3).astype(np.float64)
    light = luminance(seen)
    colour = lambda at: "#" + "".join(f"{int(value):02x}" for value in seen[at])  # noqa: E731
    return data, {"sha256": hashlib.sha256(data).hexdigest(), "lightest": colour(light.argmax()), "darkest": colour(light.argmin())}


def main() -> int:
    facts: dict[str, dict[str, Any]] = {}
    for theme, (page, frame) in paintings().items():
        for name, pixels in (("material.webp", page), ("frame-material.webp", frame)):
            data, fact = written(pixels)
            (ASSETS / theme / name).write_bytes(data)
            facts[f"{theme}/{name}"] = fact
            print(f"{theme}/{name}: {len(data) / 1024:.1f} KB, {fact['darkest']} to {fact['lightest']}")
    (ASSETS / "materials.json").write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

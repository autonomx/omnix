"""A place's own inside, designed from its description (docs/rpg/design/maps.md, roadmap §7 Q-16).

The design model reads a place's description and answers with a plan (the building's size and shape, its rooms, their
floors and furniture) and the new pieces the place needs, each drawn from a few shapes in the piece's box and painted
by the art style's material names; a site's ground may be in the open, with water or rock as its edge (Q-67). That
answer is a proposal: ``checked_design`` keeps what is within the limits,
drops the rest with a finding, and returns the plan the interior assembler lays out and the drawings the web draws.
A stored design is read back through the same check. Pure: no I/O, no randomness.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.apps.rpg.world.map_contracts import (
    PIECE_PAINTS,
    PIECE_SHAPE_VALUES,
    MapContractError,
    MapPieceDrawing,
    MapPieceShape,
)
from app.apps.rpg.world.map_interior_assembler import EDGES, InteriorPlan, PlannedPiece, RoomPlan

DESIGN_VERSION = 1
SIZES = {"small": (14, 9), "medium": (16, 10), "large": (20, 12)}
SHAPES = ("square", "round", "open")  # "open": a site's ground in the open air (Q-67)
SITE_EDGES = tuple(sorted(edge for edge in EDGES if edge))  # an open ground's edge, or none
FLOORS = {"wood": ".", "tile": ",", "carpet": "k", "stone": "r", "yard": "y", "dance": "n", "grass": "g"}
PLACEMENTS = ("back", "side", "free", "center", "water")
# The pieces the web draws without a design (interiorPieces.tsx's and outdoorPieces.tsx's tables): a plan may ask
# for any of them. A design's own piece may not take an indoor one's name; the outdoor ones came later (Q-67), and a
# design stored before them that drew its own piece of the same name keeps it (its own drawing is used first).
_INDOOR_PIECES = ("altar", "anvil", "banner", "barrel", "bed", "bench", "bookcase", "cabinet", "candles", "chest",
                  "counter", "crate", "desk", "forge", "hay", "hearth", "long_table", "pew", "rack", "shelf", "stairs",
                  "stall", "stall_box", "stove", "table", "throne", "trough")
_OUTDOOR_PIECES = ("boat", "boulder", "campfire", "cart", "column", "crane", "rubble", "statue", "tent", "tree", "well")
READY_PIECES = tuple(sorted(_INDOOR_PIECES + _OUTDOOR_PIECES))
PIECE_PREFIX = "piece:"  # a designed piece's kind: ``piece:{id}``
MAX_BACK_ROOMS, MAX_ITEMS, MAX_PIECES, MAX_SHAPES, MIN_SHAPES = 3, 8, 6, 40, 3
_NAME = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class InteriorDesign:
    plan: InteriorPlan
    drawings: tuple[MapPieceDrawing, ...]  # the design's own pieces, by kind
    missing: tuple[str, ...] = ()  # what the place has that the design could not show (the next ready pieces)


def checked_design(answer: Mapping[str, Any], *, library: Mapping[str, MapPieceDrawing] | None = None,
                   ) -> tuple[InteriorDesign | None, tuple[str, ...]]:
    """A proposed (or stored) design kept within the limits: values outside the lists replaced, pieces and shapes
    that break them dropped. ``library`` holds the world's pieces from other designs, which a plan may reuse by kind.
    Returns ``None`` when no front room is left, and what was corrected."""
    findings: list[str] = []
    library = library or {}
    drawings: dict[str, MapPieceDrawing] = {}
    for row in _rows(answer.get("new_pieces"))[:MAX_PIECES]:
        drawing = _drawing(row, findings)
        if drawing is not None and drawing.kind not in drawings:
            drawings[drawing.kind] = drawing
    rows = [row for row in (answer.get("front"), *_rows(answer.get("back"))[:MAX_BACK_ROOMS]) if isinstance(row, Mapping)]
    if not isinstance(answer.get("front"), Mapping):
        return None, (*findings, "no_front_room")
    used: dict[str, MapPieceDrawing] = {}
    rooms = []
    for index, row in enumerate(rows):
        pieces = []
        for item in _rows(row.get("furniture"))[:MAX_ITEMS]:
            piece = _planned(item, drawings, library, used, findings)
            if piece is not None:
                pieces.append(piece)
        floor = _text(row.get("floor")).casefold()
        if floor not in FLOORS:
            findings.append(f"room{index}.floor")
            floor = "wood"
        rooms.append(RoomPlan(f"room{index}", _label(row.get("label"), "Room"), FLOORS[floor], tuple(pieces)))
    size = _size(answer.get("size"), findings)
    shape = _text(answer.get("shape")).casefold() or "square"
    if shape not in SHAPES:
        findings.append("shape")
        shape = "square"
    edge = _text(answer.get("edge")).casefold()
    if edge in ("", "none") or shape != "open":
        edge = ""
    elif edge not in SITE_EDGES:
        findings.append("edge")
        edge = ""
    missing = tuple(text for item in _sequence(answer.get("missing"))[:12] if (text := _label(item, "", 80)))
    plan = InteriorPlan(tuple(rooms), size, shape=shape, edge=edge)
    return InteriorDesign(plan, tuple(sorted(used.values(), key=lambda item: item.kind)), missing), tuple(findings)


def design_document(design: InteriorDesign) -> dict[str, Any]:
    """The design as it is stored: the shape of a model's answer, so it is read back through ``checked_design``."""
    floors = {code: name for name, code in FLOORS.items()}

    def room(plan: RoomPlan) -> dict[str, Any]:
        return {"label": plan.label, "floor": floors[plan.floor],
                "furniture": [{"kind": piece.kind, "label": piece.label, "cells": [piece.width, piece.height],
                               "where": piece.where} for piece in plan.pieces]}

    front, *backs = design.plan.rooms
    return {
        "version": DESIGN_VERSION, "size": list(design.plan.size), "shape": design.plan.shape,
        **({"edge": design.plan.edge} if design.plan.edge else {}),
        "front": room(front), "back": [room(item) for item in backs],
        "new_pieces": [_drawing_document(item) for item in design.drawings], "missing": list(design.missing),
    }


def stored_design(document: object, *, library: Mapping[str, MapPieceDrawing] | None = None) -> InteriorDesign | None:
    """A stored design read back through the check (``None`` when it no longer holds a front room)."""
    if not isinstance(document, Mapping):
        return None
    design, _ = checked_design(document, library=library)
    return design


def _planned(item: Mapping[str, Any], drawings: Mapping[str, MapPieceDrawing], library: Mapping[str, MapPieceDrawing],
             used: dict[str, MapPieceDrawing], findings: list[str]) -> PlannedPiece | None:
    kind = _text(item.get("kind")).casefold()
    own = kind.removeprefix(PIECE_PREFIX)
    where = _text(item.get("where")).casefold()
    if where not in PLACEMENTS:
        findings.append(f"{kind}.where")
        where = "free"
    label = _label(item.get("label"), kind.removeprefix(PIECE_PREFIX).replace("_", " ").capitalize() or "Piece")
    drawing = drawings.get(PIECE_PREFIX + own) or library.get(PIECE_PREFIX + own)
    if drawing is not None:
        used[drawing.kind] = drawing
        return PlannedPiece(drawing.kind, label, drawing.width, drawing.height, where)
    if kind not in READY_PIECES:
        findings.append(f"unknown_piece:{kind[:40]}")
        return None
    width, height = _cells(item.get("cells"), (1, 1))
    return PlannedPiece(kind, label, width, height, where)


def _drawing(row: Mapping[str, Any], findings: list[str]) -> MapPieceDrawing | None:
    name = _text(row.get("id")).casefold().removeprefix(PIECE_PREFIX)
    if not _NAME.match(name) or name in _INDOOR_PIECES:
        findings.append(f"piece_id:{name[:40]}")
        return None
    width, height = _cells(row.get("cells"), (0, 0))
    if not width:
        findings.append(f"{name}.cells")
        return None
    shapes = []
    for index, item in enumerate(_rows(row.get("shapes"))[:MAX_SHAPES]):
        try:
            shapes.append(_shape(item, width, height))
        except (ValueError, TypeError, MapContractError):
            findings.append(f"{name}.shape{index}")
    if len(shapes) < MIN_SHAPES:
        findings.append(f"{name}.too_few_shapes")
        return None
    light = row.get("light") if isinstance(row.get("light"), Mapping) else {}
    paint = _text(light.get("color") or light.get("paint"))
    try:
        reach = _number(light.get("reach", 2), 0.5, 4.0) if paint in PIECE_PAINTS else 0.0
    except ValueError:
        findings.append(f"{name}.light")
        reach = 0.0
    return MapPieceDrawing(PIECE_PREFIX + name, _label(row.get("label"), name.replace("_", " ").capitalize()), width,
                           height, tuple(shapes), light_reach=reach, light_paint=paint if reach else "")


_VALUE_KEYS = {"rect": ("x", "y", "w", "h", "r"), "circle": ("cx", "cy", "r"), "ellipse": ("cx", "cy", "rx", "ry", "rotate"),
               "line": ("x1", "y1", "x2", "y2"), "poly": ()}


def _shape(item: Mapping[str, Any], width: int, height: int) -> MapPieceShape:
    kind = _text(item.get("type")).casefold()
    if kind not in PIECE_SHAPE_VALUES:
        raise ValueError("shape_type")
    stored = item.get("values")
    if isinstance(stored, (list, tuple)):  # a stored shape: its values in order
        raw = dict(zip(_VALUE_KEYS[kind], stored))
    else:
        raw = item
    span = max(width, height) + 0.05
    values = []
    for key in _VALUE_KEYS[kind]:
        if key == "rotate":
            values.append(_number(raw.get(key, 0), -360.0, 360.0))
        elif key == "r" and kind == "rect":
            values.append(_number(raw.get(key, 0), 0.0, 3.0))
        elif key in ("x", "cx", "x1", "x2"):
            values.append(_number(raw.get(key), 0.0, width + 0.05))
        elif key in ("y", "cy", "y1", "y2"):
            values.append(_number(raw.get(key), 0.0, height + 0.05))
        else:
            values.append(_number(raw.get(key), 0.0, span))
    points: tuple[tuple[float, float], ...] = ()
    if kind == "poly":
        rows = item.get("points")
        if not isinstance(rows, (list, tuple)) or not 2 <= len(rows) <= 24:
            raise ValueError("poly_points")
        points = tuple((_number(point[0], 0.0, width + 0.05), _number(point[1], 0.0, height + 0.05))
                       for point in rows if isinstance(point, (list, tuple)) and len(point) == 2)
        if len(points) != len(rows):
            raise ValueError("poly_point")
    fill, stroke = _paint(item.get("fill")), _paint(item.get("stroke"))
    if kind == "line" and not stroke:
        raise ValueError("line_without_stroke")
    return MapPieceShape(kind, tuple(values), points, fill=fill, stroke=stroke,
                         width=_number(item.get("width", 0.03), 0.005, 0.25) if stroke else 0.0,
                         opacity=_number(item.get("opacity", 1), 0.0, 1.0), closed=item.get("closed") is not False)


def _drawing_document(drawing: MapPieceDrawing) -> dict[str, Any]:
    return {
        "id": drawing.kind.removeprefix(PIECE_PREFIX), "label": drawing.label, "cells": [drawing.width, drawing.height],
        "light": {"reach": drawing.light_reach, "color": drawing.light_paint} if drawing.light_paint else None,
        "shapes": [{key: value for key, value in (("type", shape.type), ("values", list(shape.values)),
                                                  ("points", [list(point) for point in shape.points]),
                                                  ("fill", shape.fill), ("stroke", shape.stroke),
                                                  ("width", shape.width), ("opacity", shape.opacity),
                                                  ("closed", shape.closed)) if value not in ("", [], None)}
                   for shape in drawing.shapes],
    }


def _paint(value: object) -> str:
    text = _text(value)
    if text in ("", "none"):
        return ""
    if text not in PIECE_PAINTS:
        raise ValueError("paint")
    return text


def _number(value: object, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("number")
    try:
        finite = math.isfinite(value)
    except OverflowError:  # an integer too big for a float
        finite = False
    if not finite:
        raise ValueError("number")
    if not low <= value <= high:
        raise ValueError("range")
    return round(float(value), 3)


def _cells(value: object, fallback: tuple[int, int]) -> tuple[int, int]:
    if isinstance(value, (list, tuple)) and len(value) == 2 and all(
            isinstance(item, int) and not isinstance(item, bool) and 1 <= item <= 6 for item in value):
        return int(value[0]), int(value[1])
    return fallback


def _size(value: object, findings: list[str]) -> tuple[int, int]:
    if isinstance(value, str) and value.casefold() in SIZES:
        return SIZES[value.casefold()]
    # A stored design keeps its size as numbers: only the sizes a design may ask for, which every plan fits.
    if isinstance(value, (list, tuple)) and len(value) == 2 and all(isinstance(item, int) for item in value):
        size = (int(value[0]), int(value[1]))
        if size in SIZES.values():
            return size
    findings.append("size")
    return SIZES["medium"]


def _label(value: object, fallback: str, limit: int = 40) -> str:
    text = " ".join(_CONTROL.sub(" ", _text(value)).split())[:limit].strip()
    return text or fallback


def _rows(value: object) -> list[Mapping[str, Any]]:
    return [item for item in value if isinstance(item, Mapping)] if isinstance(value, (list, tuple)) else []


def _sequence(value: object) -> Sequence[object]:
    return value if isinstance(value, (list, tuple)) else ()


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def checked_drawing(row: Mapping[str, Any]) -> tuple[MapPieceDrawing | None, list[str]]:
    """One drawing in a piece's shape format, checked as a design's new pieces are (a designed creature's portrait,
    enemies.md 13): the drawing, or ``None``, and what was dropped."""
    findings: list[str] = []
    return _drawing(row, findings), findings


def drawing_document(drawing: MapPieceDrawing) -> dict[str, Any]:
    """A checked drawing as it is stored, and read back by ``checked_drawing``."""
    return _drawing_document(drawing)


__all__ = ["DESIGN_VERSION", "FLOORS", "PIECE_PREFIX", "READY_PIECES", "SHAPES", "SITE_EDGES", "SIZES", "InteriorDesign",
           "checked_design", "checked_drawing", "design_document", "drawing_document", "stored_design"]

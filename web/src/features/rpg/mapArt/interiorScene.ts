/**
 * Lays out a drawn interior (docs/rpg/design/maps.md) from its definition: the engine's grid of outside, walls,
 * wooden floor and stone tile, its door and its furniture. Every piece is the engine's object, drawn in the cells
 * the engine gave it; nothing here is invented.
 */

import type { RpgMapBounds, RpgMapDefinition, RpgMapObjectDefinition, RpgMapPieceDrawing } from '../api/rpgMapClient';
import { gridOutlines, straightened } from './gridOutline';
import { linePath, type ArtPoint } from './mapArtGeometry';

export interface InteriorPiece {
  /** A designed piece's own drawing (maps.md, Q-16); else the piece is drawn by its kind. */
  drawing?: RpgMapPieceDrawing;
  height: number;
  id: string;
  kind: string;
  width: number;
  x: number;
  y: number;
}

export interface InteriorScene {
  bounds: RpgMapBounds;
  cell: number;
  door: { width: number; x: number; y: number } | null;
  /** The top-left corner of every floor cell: where the picture's wear (stains, puddles) may fall. */
  floorCells: ArtPoint[];
  /** The building's inside (every cell but outside). */
  footprint: string;
  floors: { code: string; d: string }[];
  outside: string;
  pieces: InteriorPiece[];
  seed: number;
  walls: string;
}

/** The floor codes, in the order they are painted: wood, tile, carpet, stone, yard, dance. */
export const INTERIOR_FLOORS = ['.', ',', 'k', 'r', 'y', 'n'] as const;
const FLOOR_CODES = new Set<string>(INTERIOR_FLOORS);

export function isInteriorArtLevel(definition: RpgMapDefinition): boolean {
  return definition.level === 'interior' && Boolean(definition.terrain?.rows.length);
}

/**
 * The part of a drawn interior worth looking at: the building (every cell but outside) and one cell around it for
 * its door and whoever stands in it, within the map's bounds. Null when the grid has no building.
 */
export function interiorViewBounds(definition: RpgMapDefinition): RpgMapBounds | null {
  if (!isInteriorArtLevel(definition)) return null;
  const { cell, rows } = definition.terrain!;
  let left = Infinity;
  let top = Infinity;
  let right = -Infinity;
  let bottom = -Infinity;
  rows.forEach((row, y) => [...row].forEach((code, x) => {
    if (code === 'x') return;
    left = Math.min(left, x);
    top = Math.min(top, y);
    right = Math.max(right, x + 1);
    bottom = Math.max(bottom, y + 1);
  }));
  if (!Number.isFinite(left) || cell <= 0) return null;
  const { bounds } = definition;
  const x0 = Math.max(bounds.x, (left - 1) * cell);
  const y0 = Math.max(bounds.y, (top - 1) * cell);
  const x1 = Math.min(bounds.x + bounds.width, (right + 1) * cell);
  const y1 = Math.min(bounds.y + bounds.height, (bottom + 1) * cell);
  return x1 > x0 && y1 > y0 ? { x: x0, y: y0, width: x1 - x0, height: y1 - y0 } : null;
}

export function buildInteriorScene(definition: RpgMapDefinition): InteriorScene {
  const { cell, rows } = definition.terrain!;
  const outline = (accept: (code: string) => boolean) => gridOutlines(rows, accept)
    .map((loop) => `${linePath(straightened(loop).map(([x, y]): ArtPoint => [x * cell, y * cell]))}Z`)
    .join('');
  const present = new Set(rows.join(''));
  const entrance = definition.objects.find((item) => item.kind === 'entrance');
  const drawings = new Map((definition.pieces ?? []).map((drawing) => [drawing.kind, drawing]));
  return {
    bounds: definition.bounds,
    cell,
    door: entrance ? { width: cell, x: entrance.x - cell / 2, y: Math.round((entrance.y + cell / 2) / cell) * cell - cell } : null,
    floorCells: rows.flatMap((row, y) => [...row].flatMap((code, x): ArtPoint[] => (FLOOR_CODES.has(code) ? [[x * cell, y * cell]] : []))),
    floors: INTERIOR_FLOORS.filter((code) => present.has(code)).map((code) => ({ code, d: outline((item) => item === code) })),
    footprint: outline((code) => code !== 'x'),
    outside: outline((code) => code === 'x'),
    pieces: definition.objects.map((item) => pieceOf(item, cell, drawings)).filter((piece): piece is InteriorPiece => piece !== null),
    seed: definition.seed,
    walls: outline((code) => code === '#'),
  };
}

function pieceOf(item: RpgMapObjectDefinition, cell: number, drawings: Map<string, RpgMapPieceDrawing>): InteriorPiece | null {
  if (item.kind !== 'prop' || !item.tags.includes('furniture')) return null;
  const size = item.tags.find((tag) => tag.startsWith('cells:'))?.slice(6).split('x').map(Number) ?? [];
  const [columns, rows] = size.length === 2 && size.every((value) => value > 0) ? size as [number, number] : [1, 1];
  const kind = item.tags.find((tag) => tag !== 'furniture' && !tag.startsWith('cells:')) ?? 'crate';
  const width = columns * cell;
  const height = rows * cell;
  return { drawing: drawings.get(kind), height, id: item.id, kind, width, x: item.x - width / 2, y: item.y - height };
}

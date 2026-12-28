/**
 * The way a figure is drawn walking from where it stood to where it stands now (docs/rpg/design/maps.md, "Walking").
 * The server says only where everyone stands after a turn; the way between is the picture's: round walls and furniture
 * where the ground has squares, along the known roads where it has roads, else straight. Nothing here is a rule.
 */
import type { RpgMapDefinition } from './api/rpgMapClient';
import { INTERIOR_FLOORS, interiorPieces, isInteriorArtLevel } from './mapArt/interiorScene';
import type { RpgGridCell } from './rpgTacticalGridModel';

export type WalkPoint = readonly [number, number];

export interface WalkGround {
  /** The map walked on: a figure whose map changed is on another map, and never walks there. */
  id: string;
  /** How long a step is, in the map's units; on a ground of squares, a square's side. */
  step: number;
  /** Whether a square may be walked on (false off the grid); none where the ground has no squares. */
  open?: (column: number, row: number) => boolean;
  /** The roads the hero knows, each from place to place. */
  roads?: readonly (readonly WalkPoint[])[];
}

/** A map with no squares is crossed in about this many steps. */
const STEPS_ACROSS = 24;
const STEP_MS = 170;
const SHORTEST_MS = 260;
const LONGEST_MS = 1600;

/** The ground of a drawn map: a room's open floor, or the known roads between places. */
export function mapWalkGround(definition: RpgMapDefinition, knownRouteIds: ReadonlySet<string>): WalkGround {
  const { bounds, map_id: id, terrain } = definition;
  if (terrain && terrain.cell > 0 && isInteriorArtLevel(definition)) {
    const { cell, rows } = terrain;
    const floors = new Set<string>(INTERIOR_FLOORS);
    const taken = new Set<string>();
    for (const piece of interiorPieces(definition)) {
      const left = Math.round(piece.x / cell);
      const top = Math.round(piece.y / cell);
      for (let column = left; column < left + Math.round(piece.width / cell); column += 1) {
        for (let row = top; row < top + Math.round(piece.height / cell); row += 1) taken.add(`${column},${row}`);
      }
    }
    return { id, step: cell, open: (column, row) => floors.has(rows[row]?.[column] ?? '') && !taken.has(`${column},${row}`) };
  }
  return {
    id,
    step: Math.max(bounds.width, bounds.height) / STEPS_ACROSS,
    roads: definition.route_geometry.filter((road) => knownRouteIds.has(road.route_id)).map((road) => road.points),
  };
}

/** The ground of a tactical grid, as far as the hero has seen it. */
export function gridWalkGround(id: string, cells: readonly (readonly RpgGridCell[])[], step: number): WalkGround {
  return { id, step, open: (column, row) => Boolean(cells[row]?.[column]?.terrain?.walkable) };
}

/** The points walked through, `from` first and `to` last. */
export function walkWay(from: WalkPoint, to: WalkPoint, ground: WalkGround): WalkPoint[] {
  const between = ground.open ? squaresBetween(from, to, ground.step, ground.open) : roadsBetween(from, to, ground.roads ?? []);
  return [from, ...between, to];
}

/** A way as an animation of `translate`, from where the figure stood back to where it is drawn now (the way's end). */
export function walkKeyframes(way: readonly WalkPoint[], step: number): { duration: number; frames: { offset: number; translate: string }[] } | null {
  const [endX, endY] = way[way.length - 1]!;
  const walked = [0];
  for (let index = 1; index < way.length; index += 1) walked.push(walked[index - 1]! + distance(way[index - 1]!, way[index]!));
  const length = walked[walked.length - 1]!;
  if (!(length > 0) || !(step > 0)) return null;
  return {
    duration: Math.min(LONGEST_MS, Math.max(SHORTEST_MS, (length / step) * STEP_MS)),
    frames: way.map(([x, y], index) => ({ offset: Math.min(1, walked[index]! / length), translate: `${x - endX}px ${y - endY}px` })),
  };
}

function distance(a: WalkPoint, b: WalkPoint): number {
  return Math.hypot(b[0] - a[0], b[1] - a[1]);
}

const STRAIGHT = 10;
const DIAGONAL = 14;
const MOVES = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]] as const;

/**
 * The corners of the shortest open way between two spots, square by square and never across a wall's corner, with the
 * needless ones taken out. None when nothing leads there (behind a counter): the figure then goes straight.
 */
function squaresBetween(from: WalkPoint, to: WalkPoint, step: number, open: (column: number, row: number) => boolean): WalkPoint[] {
  const squareOf = ([x, y]: WalkPoint): WalkPoint => [Math.floor(x / step), Math.floor(y / step)];
  const start = squareOf(from);
  const goal = squareOf(to);
  const key = (column: number, row: number) => `${column},${row}`;
  const goalKey = key(...goal);
  const startKey = key(...start);
  if (startKey === goalKey) return [];
  // Wherever somebody stands may be stood on, whatever the ground says of it.
  const passable = (column: number, row: number) => {
    const square = key(column, row);
    return square === goalKey || square === startKey || open(column, row);
  };
  const cameFrom = new Map<string, WalkPoint>();
  const best = new Map([[startKey, 0]]);
  const byCost: WalkPoint[][] = [[start]];
  for (let cost = 0; cost < byCost.length; cost += 1) {
    for (const [column, row] of byCost[cost] ?? []) {
      if (best.get(key(column, row)) !== cost) continue;
      if (key(column, row) === goalKey) {
        byCost.length = 0;
        break;
      }
      for (const [dx, dy] of MOVES) {
        const next: WalkPoint = [column + dx, row + dy];
        if (!passable(...next) || (dx && dy && !(passable(column + dx, row) && passable(column, row + dy)))) continue;
        const reached = cost + (dx && dy ? DIAGONAL : STRAIGHT);
        if (reached >= (best.get(key(...next)) ?? Infinity)) continue;
        best.set(key(...next), reached);
        cameFrom.set(key(...next), [column, row]);
        (byCost[reached] ??= []).push(next);
      }
    }
  }
  if (!cameFrom.has(goalKey)) return [];
  const squares: WalkPoint[] = [goal];
  while (key(...squares[0]!) !== startKey) squares.unshift(cameFrom.get(key(...squares[0]!))!);
  // A big one's middle is not a square's: the way keeps its lean all along.
  const leanX = to[0] / step - goal[0];
  const leanY = to[1] / step - goal[1];
  const corners: WalkPoint[] = [];
  let at = 0;
  while (at < squares.length - 1) {
    let next = squares.length - 1;
    while (next > at + 1 && !clearBetween(squares[at]!, squares[next]!, passable)) next -= 1;
    if (next < squares.length - 1) corners.push([(squares[next]![0] + leanX) * step, (squares[next]![1] + leanY) * step]);
    at = next;
  }
  return corners;
}

/** Whether a body walks straight from one square's middle to another's and touches only open squares. */
function clearBetween(a: WalkPoint, b: WalkPoint, passable: (column: number, row: number) => boolean): boolean {
  const samples = Math.ceil(distance(a, b) * 5);
  for (let index = 0; index <= samples; index += 1) {
    const x = a[0] + 0.5 + ((b[0] - a[0]) * index) / samples;
    const y = a[1] + 0.5 + ((b[1] - a[1]) * index) / samples;
    for (const dx of [-0.3, 0.3]) for (const dy of [-0.3, 0.3]) if (!passable(Math.floor(x + dx), Math.floor(y + dy))) return false;
  }
  return true;
}

/** The bends of the shortest way by road between two places; none when no known road joins them. */
function roadsBetween(from: WalkPoint, to: WalkPoint, roads: readonly (readonly WalkPoint[])[]): WalkPoint[] {
  const key = ([x, y]: WalkPoint) => `${x},${y}`;
  const legs = roads.filter((road) => road.length > 1).flatMap((road) => [road, [...road].reverse()]).map((points) => ({
    end: key(points[points.length - 1]!),
    length: points.reduce((sum, point, index) => (index ? sum + distance(points[index - 1]!, point) : 0), 0),
    points,
    start: key(points[0]!),
  }));
  const reached = new Map<string, { length: number; way: readonly WalkPoint[] }>([[key(from), { length: 0, way: [] }]]);
  const settled = new Set<string>();
  for (;;) {
    let here: string | null = null;
    for (const [place, { length }] of reached) {
      if (!settled.has(place) && (here === null || length < reached.get(here)!.length)) here = place;
    }
    if (here === null) return [];
    const { length, way } = reached.get(here)!;
    if (here === key(to)) return way.slice(1, -1);
    settled.add(here);
    for (const leg of legs) {
      if (leg.start !== here || length + leg.length >= (reached.get(leg.end)?.length ?? Infinity)) continue;
      reached.set(leg.end, { length: length + leg.length, way: [...way, ...leg.points] });
    }
  }
}

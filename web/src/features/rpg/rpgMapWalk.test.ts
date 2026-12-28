import { describe, expect, it } from 'vitest';
import type { RpgMapDefinition } from './api/rpgMapClient';
import drawnFixture from './mapArt/drawnMaps.fixture.json';
import { mapWalkGround, walkKeyframes, walkWay, type WalkGround, type WalkPoint } from './rpgMapWalk';

const drawn = drawnFixture as unknown as Record<'interior' | 'region' | 'world', RpgMapDefinition>;

/** A ground drawn in letters: `#` is a wall. Each square is 10 across. */
function squares(rows: string[]): WalkGround {
  return { id: 'map', step: 10, open: (column, row) => rows[row]?.[column] === '.' };
}
const middle = (column: number, row: number): WalkPoint => [column * 10 + 5, row * 10 + 5];

function squaresCrossed(way: readonly WalkPoint[], step: number): Set<string> {
  const crossed = new Set<string>();
  for (let index = 1; index < way.length; index += 1) {
    const [a, b] = [way[index - 1]!, way[index]!];
    for (let part = 0; part <= 200; part += 1) {
      crossed.add(`${Math.floor((a[0] + ((b[0] - a[0]) * part) / 200) / step)},${Math.floor((a[1] + ((b[1] - a[1]) * part) / 200) / step)}`);
    }
  }
  return crossed;
}

describe('the way a figure walks', () => {
  it('is straight over open floor', () => {
    expect(walkWay(middle(0, 0), middle(3, 1), squares(['....', '....']))).toEqual([middle(0, 0), middle(3, 1)]);
  });

  it('goes round a wall by its gap', () => {
    const rows = ['..#..', '..#..', '.....'];
    const way = walkWay(middle(0, 0), middle(4, 0), squares(rows));
    expect(way.length).toBeGreaterThan(2);
    for (const square of squaresCrossed(way, 10)) {
      const [column, row] = square.split(',').map(Number) as [number, number];
      expect(rows[row]![column]).toBe('.');
    }
  });

  it('is straight where nothing leads there', () => {
    expect(walkWay(middle(0, 0), middle(2, 0), squares(['.#.', '.#.']))).toEqual([middle(0, 0), middle(2, 0)]);
  });

  it('keeps out of the walls and the furniture of a drawn room, wherever it leads', () => {
    const room = drawn.interior;
    const ground = mapWalkGround(room, new Set());
    const { cell, rows } = room.terrain!;
    const spots = rows.flatMap((line, row) => [...line].map((_, column) => [column, row] as const)).filter(([column, row]) => ground.open!(column, row));
    expect(spots.length).toBeGreaterThan(20);
    const from = spots[0]!;
    let bent = 0;
    for (const to of spots) {
      const way = walkWay([(from[0] + 0.5) * cell, (from[1] + 0.5) * cell], [(to[0] + 0.5) * cell, (to[1] + 0.5) * cell], ground);
      const blocked = [...squaresCrossed(way, cell)].filter((square) => {
        const [column, row] = square.split(',').map(Number) as [number, number];
        return !ground.open!(column, row);
      });
      if (way.length > 2) {
        bent += 1;
        expect(blocked).toEqual([]);
      }
    }
    expect(bent).toBeGreaterThan(0);
  });

  it('follows the known roads from place to place, either way along them, and no unknown one', () => {
    const region = drawn.region;
    const road = region.route_geometry.find((route) => route.points.length > 2)!;
    const points = road.points as unknown as WalkPoint[];
    const [from, to] = [points[0]!, points[points.length - 1]!];
    const known = mapWalkGround(region, new Set([road.route_id]));
    expect(walkWay(from, to, known)).toEqual(points);
    expect(walkWay(to, from, known)).toEqual([...points].reverse());
    expect(walkWay(from, to, mapWalkGround(region, new Set()))).toEqual([from, to]);
  });

  it('joins roads through the places between', () => {
    const ground: WalkGround = { id: 'map', step: 1, roads: [[[0, 0], [5, 1], [10, 0]], [[20, 0], [15, 1], [10, 0]]] };
    expect(walkWay([0, 0], [20, 0], ground)).toEqual([[0, 0], [5, 1], [10, 0], [10, 0], [15, 1], [20, 0]]);
  });
});

describe('the animation of a way', () => {
  it('starts where the figure stood, ends where it is drawn, and is as far along as it has walked', () => {
    const walk = walkKeyframes([[0, 0], [30, 0], [30, 10]], 10)!;
    expect(walk.frames).toEqual([
      { offset: 0, translate: '-30px -10px' }, { offset: 0.75, translate: '0px -10px' }, { offset: 1, translate: '0px 0px' },
    ]);
  });

  it('takes longer the farther it goes, within bounds, and is none for no distance', () => {
    const lasts = (distance: number) => walkKeyframes([[0, 0], [distance, 0]], 10)!.duration;
    expect(lasts(50)).toBeGreaterThan(lasts(20));
    expect(lasts(100_000)).toBe(lasts(200_000));
    expect(lasts(0.1)).toBe(lasts(0.2));
    expect(walkKeyframes([[4, 4], [4, 4]], 10)).toBeNull();
  });
});

/**
 * A drawn interior: the building's floors, walls, door and furniture seen from above, in an art pack's materials.
 * Depth comes from light falling from the upper left: walls show a lit top and a shaded face, cast a soft shadow on
 * the floor, and every piece of furniture stands on its own shadow. Fires and lamps light the floor around them.
 * Shadows are soft by layering, never by a blur filter: a filter is run again on every frame of a pan or zoom.
 */

import { useId, type ReactNode } from 'react';
import type { ArtMaterial } from '../village/villagePalette';
import type { InteriorScene } from '../interiorScene';
import { INTERIOR_EXTRAS } from '../artPalette';
import { createMapArtRng } from '../mapArtRandom';
import { drawnLight } from './drawnPieces';
import { INTERIOR_LIGHTS, InteriorPieceArt, NEON_LIGHTS } from './interiorPieces';
import { ROUND_PIECES } from './outdoorPieces';
import { pieceCloth } from './pieceKit';

export interface InteriorLook {
  /** The second colour of a stall's striped awning (the first is its cloth). */
  awningAlt: string;
  /** Cloth: banners, blankets, awnings, book spines. */
  cloth: readonly string[];
  /** The materials crates are made of. */
  crates: readonly ArtMaterial[];
  drink: string;
  flame: string;
  /** Fills for the floor codes (`.` floor, `,` tile, `g` a site's grass), with their patterns' defs. */
  floors: Record<string, string>;
  /** Trees' leaves (a site's, Q-67). */
  foliage: ArtMaterial;
  /** Bottles and jars. */
  glass: readonly string[];
  /** Fire, lamps, screens. */
  glow: string;
  /** Fruit and wares on stalls and plates. */
  goods: readonly string[];
  id: 'cyber' | 'village';
  metal: ArtMaterial;
  /** Light strips glow (a neon city); otherwise only fire gives light. */
  neon: boolean;
  outside: string;
  patterns: ReactNode;
  prefix: string;
  shadow: string;
  stone: ArtMaterial;
  straw: ArtMaterial;
  wall: ArtMaterial;
  /** The wall tops' texture over their colour. */
  wallTexture: string;
  /** A thin strip along the walls' inner edge (a skirting board, a light strip), or null. */
  wallTrim: string | null;
  /** The floor's wear: stains in a house, puddles in the city. */
  wear: { color: string; sheen: string | null };
  water: string;
  wood: ArtMaterial;
}

export function InteriorArtLayer({ look, scene }: { look: InteriorLook; scene: InteriorScene }) {
  const { bounds, cell } = scene;
  const groundReach = 4 * Math.max(bounds.width, bounds.height);
  // Clip paths and lights follow this room's shape, so each drawing has its own (two can be on one page).
  const uid = `${look.prefix}-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
  return (
    <g aria-hidden="true" className={`rpg-interior-art rpg-interior-art-${look.id}`} data-map-art-pack={look.id} data-map-layer="map-art" pointerEvents="none">
      <defs>
        {look.patterns}
        <clipPath id={`${uid}-inside`}><path d={scene.footprint} /></clipPath>
        <clipPath id={`${uid}-walls`}><path d={scene.walls} /></clipPath>
        {lightColors(look, scene).map((color, index) => (
          <radialGradient id={`${uid}-light-${index}`} key={index}>
            <stop offset="0" stopColor={color} stopOpacity={look.neon ? 0.42 : 0.5} />
            <stop offset="0.45" stopColor={color} stopOpacity={look.neon ? 0.16 : 0.2} />
            <stop offset="1" stopColor={color} stopOpacity="0" />
          </radialGradient>
        ))}
      </defs>
      {/* The ground runs on past the map's edge, so a frame wider or taller than the map shows ground, not a gap. */}
      <rect fill={look.outside} height={bounds.height + 2 * groundReach} width={bounds.width + 2 * groundReach} x={bounds.x - groundReach} y={bounds.y - groundReach} />
      {SOFT.map(([spread, opacity]) => (
        <path d={scene.footprint} fill="none" key={spread} opacity={opacity} stroke={look.shadow} strokeLinejoin="round" strokeWidth={cell * spread} transform={`translate(${cell * 0.14} ${cell * 0.2})`} />
      ))}
      <path d={scene.footprint} fill={look.shadow} transform={`translate(${cell * 0.14} ${cell * 0.2})`} />
      {scene.floors.map((floor) => <path d={floor.d} data-interior-floor={floor.code} fill={look.floors[floor.code] ?? look.wood.base} key={floor.code} />)}
      {scene.water ? <Water look={look} scene={scene} uid={uid} /> : null}
      {scene.drop ? <Drop look={look} scene={scene} uid={uid} /> : null}
      {/* Rock before the pieces: its boulders spill over the ground's edge, never over a piece beside it. */}
      {scene.rock ? <Rock look={look} scene={scene} /> : null}
      <g clipPath={`url(#${uid}-inside)`}>
        <FloorWear look={look} scene={scene} />
        <Lights look={look} scene={scene} uid={uid} />
        {/* The walls' shaded faces below them, then their soft shadow over the floor. */}
        <path d={scene.walls} fill={look.wall.dark} transform={`translate(0 ${cell * 0.16})`} />
        {SOFT.map(([spread, opacity]) => (
          <path d={scene.walls} fill="none" key={spread} opacity={opacity} stroke={look.shadow} strokeLinejoin="round" strokeWidth={cell * (spread + 0.12)} transform={`translate(${cell * 0.04} ${cell * 0.2})`} />
        ))}
        {scene.pieces.map((piece) => (
          <g key={piece.id}>
            {SOFT.map(([spread, opacity]) => (
              <rect fill={look.shadow} height={piece.height * 0.86 + cell * spread * 0.4} key={spread} opacity={opacity * 1.4} rx={!piece.drawing && ROUND_PIECES.has(piece.kind) ? Math.min(piece.width, piece.height) * 0.45 : cell * 0.12} width={piece.width * 0.86 + cell * spread * 0.4} x={piece.x + piece.width * 0.07 + cell * (0.08 - spread * 0.2)} y={piece.y + piece.height * 0.07 + cell * (0.12 - spread * 0.2)} />
            ))}
          </g>
        ))}
      </g>
      {scene.pieces.map((piece) => <g data-interior-piece={piece.kind} key={piece.id}><InteriorPieceArt cell={cell} look={look} piece={piece} /></g>)}
      <path d={scene.walls} data-interior-walls="true" fill={look.wall.base} />
      <g clipPath={`url(#${uid}-walls)`}>
        <path d={scene.walls} fill={look.wallTexture} />
        <path d={scene.walls} fill="none" stroke={look.wall.light} strokeWidth={cell * 0.1} transform={`translate(${cell * 0.035} ${cell * 0.035})`} />
        <path d={scene.walls} fill="none" opacity={0.8} stroke={look.wall.dark} strokeWidth={cell * 0.1} transform={`translate(${-cell * 0.035} ${-cell * 0.035})`} />
      </g>
      <path d={scene.walls} fill="none" stroke={look.wall.line} strokeLinejoin="round" strokeWidth={cell * 0.04} />
      {look.wallTrim && look.neon ? <path d={scene.walls} fill="none" opacity={0.3} stroke={look.wallTrim} strokeLinejoin="round" strokeWidth={cell * 0.12} /> : null}
      {look.wallTrim ? <path d={scene.walls} fill="none" stroke={look.wallTrim} strokeLinejoin="round" strokeOpacity={0.85} strokeWidth={cell * 0.025} /> : null}
      {scene.door ? <Door door={scene.door} look={look} /> : null}
    </g>
  );
}

/** A site's water (Q-67), wherever it lies: deep away from its shore, lighter along it (the outline, clipped to the
 * water, is a band inside every edge), with a lit line at the shore and ripples on its own cells. */
function Water({ look, scene, uid }: { look: InteriorLook; scene: InteriorScene; uid: string }) {
  const { cell } = scene;
  const rng = createMapArtRng(scene.seed, 'interior-water');
  const ripples = scene.waterCells.flatMap(([cellX, cellY], index) => {
    if (rng.next() > 0.45) return [];
    const x = cellX + rng.between(0.1, 0.4) * cell;
    const y = cellY + rng.between(0.3, 0.8) * cell;
    return [<path d={`M${x} ${y}q${cell * 0.25} ${-cell * 0.1} ${cell * 0.5} 0`} fill="none" key={index} opacity={0.35} stroke={INTERIOR_EXTRAS.foam} strokeLinecap="round" strokeWidth={cell * 0.035} />];
  });
  return (
    <g data-interior-water="true">
      <clipPath id={`${uid}-water`}><path d={scene.water} /></clipPath>
      <path d={scene.water} fill={look.water} />
      <g clipPath={`url(#${uid}-water)`}>
        <path d={scene.water} fill={look.shadow} opacity={0.35} />
        <path d={scene.water} fill="none" opacity={0.75} stroke={look.water} strokeLinejoin="round" strokeWidth={cell * 1.6} />
        <path d={scene.water} fill="none" opacity={0.6} stroke={look.water} strokeLinejoin="round" strokeWidth={cell * 0.8} />
        {ripples}
        <path d={scene.water} fill="none" opacity={0.55} stroke={INTERIOR_EXTRAS.foam} strokeWidth={cell * 0.12} />
      </g>
    </g>
  );
}

/** A drop no one crosses (Q-77): dark, its far face showing below the near edge and the edge itself worn. */
function Drop({ look, scene, uid }: { look: InteriorLook; scene: InteriorScene; uid: string }) {
  const { cell } = scene;
  return (
    <g data-interior-drop="true">
      <clipPath id={`${uid}-drop`}><path d={scene.drop} /></clipPath>
      <path d={scene.drop} fill={INTERIOR_EXTRAS.drop} />
      <g clipPath={`url(#${uid}-drop)`}>
        <path d={scene.drop} fill="none" opacity={0.7} stroke={look.stone.dark} strokeWidth={cell * 0.7} transform={`translate(0 ${cell * 0.28})`} />
        <path d={scene.drop} fill="none" opacity={0.5} stroke={look.shadow} strokeWidth={cell * 0.18} />
      </g>
    </g>
  );
}

/** Rock closing a site's ground in (Q-67): a dark mass, and on each of its cells a few seeded boulders that spill a
 * little over the ground's edge, lit from the upper left. */
function Rock({ look, scene }: { look: InteriorLook; scene: InteriorScene }) {
  const { cell } = scene;
  const stone = look.stone;
  const rng = createMapArtRng(scene.seed, 'interior-rock');
  const boulders = scene.rockCells.flatMap(([x, y]) => Array.from({ length: 2 }, () => ({
    r: cell * rng.between(0.34, 0.5), x: x + cell * rng.between(0.25, 0.75), y: y + cell * rng.between(0.25, 0.75),
  })));
  return (
    <g data-interior-rock="true">
      {SOFT.map(([spread, opacity]) => (
        <path d={scene.rock} fill="none" key={spread} opacity={opacity} stroke={look.shadow} strokeLinejoin="round" strokeWidth={cell * (spread + 0.3)} transform={`translate(${cell * 0.06} ${cell * 0.22})`} />
      ))}
      <path d={scene.rock} fill={stone.dark} />
      {boulders.map((boulder, index) => <circle cx={boulder.x} cy={boulder.y} fill={stone.base} key={`b${index}`} r={boulder.r} stroke={stone.line} strokeWidth={cell * 0.03} />)}
      {boulders.map((boulder, index) => <circle cx={boulder.x - boulder.r * 0.25} cy={boulder.y - boulder.r * 0.25} fill={stone.light} key={`l${index}`} opacity={0.55} r={boulder.r * 0.5} />)}
    </g>
  );
}

/** A soft edge by layers: each (spread in cells, opacity) is wider and fainter than the last. */
const SOFT: readonly (readonly [number, number])[] = [[0.4, 0.18], [0.24, 0.22], [0.1, 0.26]];

/** The colours light pools are drawn in: firelight, the look's cloth (neon strips), then designed pieces' own. */
function lightColors(look: InteriorLook, scene: InteriorScene): string[] {
  const colors = [look.glow, ...look.cloth];
  for (const piece of scene.pieces) {
    const light = drawnLight(look, piece.drawing);
    if (light && !colors.includes(light.color)) colors.push(light.color);
  }
  return colors;
}

/** Pools of light on the floor: firelight everywhere, in a neon city the glow of its strips, and designed lights. */
function Lights({ look, scene, uid }: { look: InteriorLook; scene: InteriorScene; uid: string }) {
  const colors = lightColors(look, scene);
  return (
    <g data-interior-lights="true">
      {scene.pieces.map((piece) => {
        const designed = drawnLight(look, piece.drawing);
        if (designed) {
          const at = colors.indexOf(designed.color);
          return <circle cx={piece.x + piece.width / 2} cy={piece.y + piece.height / 2} fill={`url(#${uid}-light-${at})`} key={piece.id} r={scene.cell * designed.reach} />;
        }
        if (piece.drawing) return null;
        const fire = Object.hasOwn(INTERIOR_LIGHTS, piece.kind) ? INTERIOR_LIGHTS[piece.kind] : undefined;
        const strip = look.neon && Object.hasOwn(NEON_LIGHTS, piece.kind) ? NEON_LIGHTS[piece.kind] : undefined;
        const reach = fire ?? strip;
        if (!reach) return null;
        const index = fire ? 0 : 1 + look.cloth.indexOf(pieceCloth(look, piece));
        return <circle cx={piece.x + piece.width / 2} cy={piece.y + piece.height / 2} fill={`url(#${uid}-light-${index})`} key={piece.id} r={scene.cell * reach} />;
      })}
    </g>
  );
}

/** A few stains, scuffs or puddles on the floor, seeded by the map: the same room always wears the same way. */
function FloorWear({ look, scene }: { look: InteriorLook; scene: InteriorScene }) {
  const rng = createMapArtRng(scene.seed, 'interior-wear');
  const { cell } = scene;
  return (
    <g data-interior-wear="true">
      {scene.floorCells.filter(() => rng.chance(0.07)).map(([x, y], index) => {
        const cx = x + rng.between(0.2, 0.8) * cell;
        const cy = y + rng.between(0.2, 0.8) * cell;
        const rx = cell * rng.between(0.2, 0.45);
        const ry = rx * rng.between(0.45, 0.8);
        const turn = rng.between(-30, 30);
        return (
          <g key={index} transform={`rotate(${turn} ${cx} ${cy})`}>
            <ellipse cx={cx} cy={cy} fill={look.wear.color} opacity={look.wear.sheen ? 0.75 : 0.16} rx={rx} ry={ry} />
            {look.wear.sheen ? <ellipse cx={cx - rx * 0.25} cy={cy - ry * 0.3} fill={look.wear.sheen} opacity={0.35} rx={rx * 0.45} ry={ry * 0.18} /> : null}
          </g>
        );
      })}
    </g>
  );
}

function Door({ door, look }: { door: NonNullable<InteriorScene['door']>; look: InteriorLook }) {
  const { width: w, x, y } = door;
  return (
    <g data-interior-door="true">
      <rect fill={look.floors['.'] ?? look.wood.base} height={w} width={w} x={x} y={y} />
      <rect fill={look.shadow} height={w * 0.4} opacity={0.5} width={w} x={x} y={y} />
      <rect fill={look.stone.base} height={w * 0.34} rx={w * 0.04} stroke={look.stone.line} strokeWidth={w * 0.025} width={w * 1.3} x={x - w * 0.15} y={y + w * 0.92} />
      <rect fill={look.stone.light} height={w * 0.08} opacity={0.7} width={w * 1.22} x={x - w * 0.11} y={y + w * 0.95} />
      <path d={`M${x + w * 0.06} ${y + w * 0.84}a${w * 0.82} ${w * 0.82} 0 0 1 ${w * 0.82} ${-w * 0.82}`} fill="none" opacity={0.6} stroke={look.wood.line} strokeDasharray={`${w * 0.06} ${w * 0.05}`} strokeWidth={w * 0.025} />
      <rect fill={look.wood.base} height={w * 0.82} rx={w * 0.03} stroke={look.wood.line} strokeWidth={w * 0.03} width={w * 0.09} x={x + w * 0.04} y={y + w * 0.02} />
      <rect fill={look.wood.light} height={w * 0.82} opacity={0.6} width={w * 0.03} x={x + w * 0.05} y={y + w * 0.02} />
    </g>
  );
}

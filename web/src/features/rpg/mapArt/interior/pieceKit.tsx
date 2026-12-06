/**
 * The kit every drawn piece of furniture is made with: the piece's box in cells, its seeded detail, and the surfaces
 * and small things (a lit slab, boards, a neon strip, a cup, a plate) the pieces share. Light falls from the upper left.
 */

import type { ReactNode } from 'react';
import { INTERIOR_EXTRAS } from '../artPalette';
import { createMapArtRng, hashMapArtText, type MapArtRng } from '../mapArtRandom';
import type { InteriorPiece } from '../interiorScene';
import type { ArtMaterial } from '../village/villagePalette';
import type { InteriorLook } from './InteriorArtLayer';

export interface Box { h: number; w: number; x: number; y: number }

export interface PieceKit {
  across: boolean;
  /** One grid cell: the unit of every line and detail, so a big piece is not drawn coarser. */
  c: number;
  cloth: string;
  cx: number;
  cy: number;
  h: number;
  line: number;
  look: InteriorLook;
  pad: number;
  rng: MapArtRng;
  w: number;
  x: number;
  y: number;
}

/** The colour a piece's cloth (an awning, a blanket, a neon strip) is drawn in: the same every time. */
export function pieceCloth(look: InteriorLook, piece: InteriorPiece): string {
  return look.cloth[hashMapArtText(piece.id) % look.cloth.length]!;
}

export function pieceKit(look: InteriorLook, piece: InteriorPiece, cell: number): PieceKit {
  const { height: h, width: w, x, y } = piece;
  return {
    across: w >= h, c: cell, cloth: pieceCloth(look, piece), cx: x + w / 2, cy: y + h / 2, h, line: cell * 0.03, look,
    pad: cell * 0.08, rng: createMapArtRng(hashMapArtText(piece.id), 'interior-piece'), w, x, y,
  };
}

export const inner = (k: PieceKit, inset: number): Box => ({ h: k.h - inset * 2, w: k.w - inset * 2, x: k.x + inset, y: k.y + inset });

/** A lit, shaded and outlined surface: a table top, a counter, a chest lid. */
export function slab(k: PieceKit, material: ArtMaterial, box: Box = inner(k, k.pad), radius = k.c * 0.05): ReactNode {
  const { h, w, x, y } = box;
  const band = Math.min(h, w) * 0.14;
  return (
    <g>
      <rect fill={material.base} height={h} rx={radius} width={w} x={x} y={y} />
      <rect fill={material.light} height={band} opacity={0.6} rx={radius * 0.6} width={w - k.line * 2} x={x + k.line} y={y + k.line} />
      <rect fill={material.dark} height={band * 0.7} opacity={0.6} rx={radius * 0.6} width={w - k.line * 2} x={x + k.line} y={y + h - k.line - band * 0.7} />
      <rect fill="none" height={h} rx={radius} stroke={material.line} strokeWidth={k.line} width={w} x={x} y={y} />
    </g>
  );
}

/** The boards of a wooden surface, along its long side. */
export function boards(k: PieceKit, box: Box, material: ArtMaterial, width = k.c * 0.22): ReactNode {
  const across = box.w >= box.h;
  const count = Math.max(2, Math.round((across ? box.h : box.w) / width));
  return Array.from({ length: count - 1 }, (_, index) => {
    const t = (index + 1) / count;
    return across
      ? <path d={`M${box.x + k.line} ${box.y + box.h * t}H${box.x + box.w - k.line}`} key={index} opacity={0.55} stroke={material.dark} strokeWidth={k.line * 0.7} />
      : <path d={`M${box.x + box.w * t} ${box.y + k.line}V${box.y + box.h - k.line}`} key={index} opacity={0.55} stroke={material.dark} strokeWidth={k.line * 0.7} />;
  });
}

/** A glow under a narrow bright line, the city's neon (cyber pack only). */
export function neon(k: PieceKit, d: string, color = k.cloth): ReactNode {
  if (!k.look.neon) return null;
  return (
    <g>
      <path d={d} fill="none" opacity={0.35} stroke={color} strokeLinecap="round" strokeWidth={k.c * 0.12} />
      <path d={d} fill="none" stroke={color} strokeLinecap="round" strokeWidth={k.c * 0.03} />
    </g>
  );
}

export function cup(k: PieceKit, x: number, y: number, key: number): ReactNode {
  const r = k.c * 0.075;
  return (
    <g key={key}>
      <circle cx={x} cy={y} fill={k.look.metal.light} r={r} stroke={k.look.metal.line} strokeWidth={k.line * 0.6} />
      <circle cx={x} cy={y} fill={k.look.neon ? k.rng.pick(k.look.cloth) : k.look.drink} r={r * 0.62} />
    </g>
  );
}

export function plate(k: PieceKit, x: number, y: number, key: number): ReactNode {
  const r = k.c * 0.11;
  return (
    <g key={key}>
      <circle cx={x} cy={y} fill={INTERIOR_EXTRAS.cream} r={r} stroke={k.look.stone.line} strokeWidth={k.line * 0.5} />
      <circle cx={x + r * 0.15} cy={y - r * 0.1} fill={k.rng.pick(k.look.goods)} r={r * 0.42} />
    </g>
  );
}

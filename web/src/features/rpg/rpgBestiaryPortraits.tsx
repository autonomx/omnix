/**
 * A designed creature's portrait in the bestiary (docs/rpg/design/enemies.md 13, Q-201): drawn from the design
 * model's shapes, in a map piece's format four cells square, painted in the world's art style's materials as a
 * designed piece of furniture is (`drawnPieces`). The server claims one for each designed creature met that has none;
 * while one is drawn the page asks again now and then. A world's own creatures, and those with none, show no portrait.
 */

import { useQuery } from '@tanstack/react-query';
import { unwrap } from '../../api/http';
import { api } from './api/gateway';
import type { components } from './api/generated';
import type { RpgMapPieceDrawing } from './api/rpgMapClient';
import { DrawnPieceArt } from './mapArt/interior/drawnPieces';
import { CYBER_INTERIOR, VILLAGE_INTERIOR } from './mapArt/interior/interiorLooks';

export type RpgBestiaryPortrait = components['schemas']['RpgBestiaryPortrait'];
type RpgBestiaryPortraitsResponse = components['schemas']['RpgBestiaryPortraitsResponse'];

/** While a portrait is drawn, the page asks again this often. */
const PENDING_REFETCH_MS = 15_000;
const CELL = 24;

export async function getBestiaryPortraits(sessionId: string): Promise<Record<string, RpgBestiaryPortrait>> {
  const response: RpgBestiaryPortraitsResponse = await unwrap(api.GET('/api/rpg/sessions/{session_id}/bestiary/portraits', {
    params: { path: { session_id: sessionId } },
  }));
  return response.portraits ?? {};
}

/** The portraits of the creatures met, asked for again when the creatures met change, and while one is drawn. */
export function useBestiaryPortraits(sessionId: string | undefined, metKey: string) {
  return useQuery({
    queryKey: ['rpg-bestiary-portraits', sessionId, metKey],
    queryFn: () => getBestiaryPortraits(sessionId as string),
    enabled: Boolean(sessionId) && metKey.length > 0,
    refetchInterval: (query) => {
      const portraits = (query.state.data as Record<string, RpgBestiaryPortrait> | undefined) ?? {};
      return Object.values(portraits).some((row) => row.status === 'pending') ? PENDING_REFETCH_MS : false;
    },
  });
}

function drawingOf(portrait: RpgBestiaryPortrait | undefined): RpgMapPieceDrawing | null {
  const drawing = portrait?.status === 'ready' ? portrait.drawing : null;
  if (!drawing || typeof drawing !== 'object') return null;
  const row = drawing as Record<string, unknown>;
  const cells = Array.isArray(row.cells) ? row.cells : [];
  const [width, height] = cells.map((value) => (typeof value === 'number' && Number.isFinite(value) ? value : 0));
  if (!width || !height || !Array.isArray(row.shapes)) return null;
  return { height, kind: 'portrait', label: '', light_paint: '', light_reach: 0,
    shapes: row.shapes as RpgMapPieceDrawing['shapes'], width };
}

/** A creature's portrait, or a quiet mark while it is drawn; nothing when it has none. */
export function CreaturePortrait({ name, portrait }: { name: string; portrait: RpgBestiaryPortrait | undefined }) {
  if (portrait?.status === 'pending') {
    return <div aria-label={`A portrait of ${name} is being drawn`} className="rpg-bestiary-portrait rpg-bestiary-portrait-pending" role="img" />;
  }
  const drawing = drawingOf(portrait);
  if (!drawing) return null;
  const look = portrait?.art_style === 'cyber' ? CYBER_INTERIOR : VILLAGE_INTERIOR;
  const width = drawing.width * CELL;
  const height = drawing.height * CELL;
  return (
    <svg aria-label={`A portrait of ${name}`} className="rpg-bestiary-portrait" role="img" viewBox={`0 0 ${width} ${height}`}>
      <DrawnPieceArt look={look} piece={{ drawing, height, id: 'portrait', kind: 'portrait', width, x: 0, y: 0 }} />
    </svg>
  );
}

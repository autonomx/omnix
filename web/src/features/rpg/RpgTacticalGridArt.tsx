/**
 * A drawn room under its local grid (docs/rpg/design/maps.md, "One layout"): the grid of a place whose map is a
 * drawn interior is that drawing square for square, so the Local map shows the drawing with the grid laid over it.
 * A site's ground drawn from the world's own grid (Q-77) is that grid square for square too, and is drawn under it.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { getRpgMapChain, getRpgMapDefinition, type RpgMapDefinition } from './api/rpgMapClient';
import { MapArtLayer, mapArtPackOf } from './mapArt/MapArtLayer';
import { interiorViewBounds } from './mapArt/interiorScene';
import { rpgMapDefinitionQueryKey } from './RpgMapHierarchyNav';
import { RpgMapLabelLayer } from './RpgMapOverlayLayers';

/**
 * The drawing to show under a grid: the drawn room it was made from (``drawnFrom``), else the site's ground drawn
 * from it, when the map chain says the hero's place is one (``drawn_from_grid`` is this grid's map); else ''. The
 * chain is asked again at each turn (``revision``): a "no" (the hero elsewhere, a grid the server could not read)
 * never outlives the turn it was given for.
 */
export function useGridArtSource(sessionId: string, gridMapId: string, drawnFrom: string, revision: number): string {
  const query = useQuery({
    queryKey: ['feature', 'rpg', 'map-chain', sessionId, 'grid', gridMapId, revision],
    queryFn: () => getRpgMapChain(sessionId),
    enabled: Boolean(sessionId && gridMapId && !drawnFrom),
    placeholderData: keepPreviousData,
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  });
  if (drawnFrom) return drawnFrom;
  const chain = query.data;
  return chain && chain.drawn_from_grid && chain.drawn_from_grid === gridMapId ? chain.chain.at(-1) ?? '' : '';
}

/** The drawing a grid was made from, when the campaign's maps can draw it; null for any other grid. */
export function useDrawnRoom(sessionId: string, drawnFrom: string): RpgMapDefinition | null {
  const query = useQuery({
    queryKey: rpgMapDefinitionQueryKey(sessionId, drawnFrom),
    queryFn: () => getRpgMapDefinition(drawnFrom, undefined, sessionId),
    enabled: Boolean(sessionId && drawnFrom),
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  });
  const definition = query.data?.definition ?? null;
  return definition && definition.level === 'interior' && definition.terrain?.cell && mapArtPackOf(definition)
    ? definition : null;
}

/** The part of the grid worth showing, in the board's units (``cell`` a square): the building and the door. */
export function drawnViewBox(definition: RpgMapDefinition, cell: number, width: number, height: number): string {
  const scale = cell / definition.terrain!.cell;
  const bounds = interiorViewBounds(definition);
  if (!bounds) return `0 0 ${width * cell} ${height * cell}`;
  return `${bounds.x * scale} ${bounds.y * scale} ${bounds.width * scale} ${bounds.height * scale}`;
}

/** The drawing, scaled so one of its cells is one square of the board, with its names (rooms, a site's areas). */
export function DrawnRoomArt({ cell, definition }: { cell: number; definition: RpgMapDefinition }) {
  const pack = mapArtPackOf(definition);
  if (!pack) return null;
  return (
    <g className="rpg-grid-drawn-art" transform={`scale(${cell / definition.terrain!.cell})`}>
      <MapArtLayer definition={definition} pack={pack} />
      {definition.labels.length ? <RpgMapLabelLayer labels={definition.labels} /> : null}
    </g>
  );
}

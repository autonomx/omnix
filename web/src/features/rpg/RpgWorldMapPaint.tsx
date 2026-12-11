/**
 * The World Forge's painted maps (docs/rpg/design/maps.md, "Painted maps"; Q-300 to Q-303). The code draws every map;
 * in a painted world, two kinds of picture may go under the drawing, each painted only when the owner asks here:
 * a surface per kind of ground (sea, forest, a town's street, a room's planks), tiled into the drawn shapes; and a
 * backdrop per world and region map, painted from the drawn map itself (rendered here and sent as the painter's
 * guide), under the drawn roads, places and names. Until a picture is ready, and in a drawn world, maps are drawn.
 */

import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { unwrap } from '../../api/http';
import { uploadBinary } from '../../api/transport';
import { api } from './api/gateway';
import type { components } from './api/generated';
import { rpgWorldAtlasClient } from './api/rpgWorldAtlasClient';
import { pictureUrl } from './figures/pictures';
import { guideImage } from './mapArt/mapGuide';
import './RpgWorldMapPaint.css';

type MapPaint = components['schemas']['RpgMapPaintResponse'];
type MapPaintTarget = MapPaint['targets'][number];

const STATUS_WORDS: Record<string, string> = {
  missing: 'Not painted', stale: 'Out of date', failed: 'Failed', queued: 'Queued', generating: 'Painting', ready: 'Painted',
  rejected: 'Rejected',
};
const LEVEL_WORDS: Record<string, string> = { terrain: 'World and regions', settlement: 'Towns', interior: 'Rooms and sites' };
/** While a picture is painted, the section asks again this often. */
const PAINTING_REFETCH_MS = 10_000;

const nameOf = (row: MapPaintTarget) => (typeof row.metadata.entity_name === 'string' ? row.metadata.entity_name : row.entity_id);
const paintSize = (row: MapPaintTarget): [number, number] => {
  const size = row.metadata.paint_size;
  return Array.isArray(size) && size.length === 2 ? [Number(size[0]), Number(size[1])] : [1024, 768];
};

/** The drawn map uploaded as the painter's guide: its image reference's asset id. */
export async function uploadGuide(worldId: string, row: MapPaintTarget): Promise<string> {
  const preview = await rpgWorldAtlasClient.preview(worldId, row.entity_id, 'adopted');
  if (!preview.definition) throw new Error('This map could not be drawn.');
  const [width, height] = paintSize(row);
  const image = await guideImage(preview.definition, width, height);
  const uploaded = await uploadBinary<{ asset: { id: string } }>('/api/image-generation/references', image, {
    contentType: 'image/png', query: { filename: `map-guide-${row.entity_id.replace(/[^a-zA-Z0-9_-]/g, '-')}.png` },
  });
  return uploaded.asset.id;
}

export function RpgWorldMapPaint({ worldId }: { worldId: string }) {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState('');
  const key = ['feature', 'rpg', 'world-map-paint', worldId];
  const query = useQuery({
    queryKey: key,
    queryFn: async (): Promise<MapPaint> => unwrap(api.GET('/api/rpg/worlds/{world_id}/map-paint', {
      params: { path: { world_id: worldId } },
    })),
    refetchInterval: (state) => ((state.state.data as MapPaint | undefined)?.targets
      .some((row) => row.status === 'queued' || row.status === 'generating') ? PAINTING_REFETCH_MS : false),
  });
  const started = async (jobs: number) => {
    setFeedback(`Painting ${jobs} picture${jobs === 1 ? '' : 's'}.`);
    await queryClient.invalidateQueries({ queryKey: key });
  };
  const failed = (cause: unknown) => setFeedback(cause instanceof Error ? cause.message : 'Painting could not start.');
  const surfaces = useMutation({
    mutationFn: () => unwrap(api.POST('/api/rpg/worlds/{world_id}/map-paint/generate', {
      params: { path: { world_id: worldId } }, body: { target_ids: [] },
    })),
    onSuccess: (result) => started(result.jobs.length),
    onError: failed,
  });
  const backdrop = useMutation({
    mutationFn: async (row: MapPaintTarget) => {
      const guide = await uploadGuide(worldId, row);
      return unwrap(api.POST('/api/rpg/worlds/{world_id}/map-paint/generate', {
        params: { path: { world_id: worldId } }, body: { target_ids: [row.target_id], guides: { [row.target_id]: guide } },
      }));
    },
    onSuccess: (result) => started(result.jobs.length),
    onError: failed,
  });

  const data = query.data;
  const rows = data?.targets ?? [];
  const surfaceRows = rows.filter((row) => row.target_type === 'surface');
  const backdropRows = rows.filter((row) => row.target_type === 'backdrop');
  const waiting = surfaceRows.filter((row) => ['missing', 'stale', 'failed'].includes(row.status)).length;
  const busy = surfaces.isPending || backdrop.isPending;
  return (
    <section aria-label="Painted maps" className="rpg-world-map-paint">
      <div className="rpg-world-map-paint-heading">
        <h3>Painted maps</h3>
        <button disabled={!waiting || busy} onClick={() => surfaces.mutate()} type="button">
          {surfaces.isPending ? 'Starting…' : `Paint ${waiting} surface${waiting === 1 ? '' : 's'}`}
        </button>
      </div>
      <p>
        {data?.mode === 'painted'
          ? 'The code still draws every map: its roads, places, names and light. Painted surfaces fill its ground, and a world or region map may be painted whole from its drawing.'
          : 'Maps are drawn. Choose Painted above to lay painted surfaces and backdrops under the drawing in this world’s campaigns.'}
      </p>
      {query.isError ? <p className="rpg-world-catalog-error">Unable to read the world’s painted maps.</p> : null}
      {feedback ? <p aria-live="polite" className="rpg-authoring-feedback">{feedback}</p> : null}
      {backdropRows.length ? (
        <>
          <h4>Backdrops</h4>
          <ul aria-label="Backdrops" className="rpg-world-map-paint-list">
            {backdropRows.map((row) => (
              <li key={row.target_id}>
                {row.active_asset_id ? <img alt="" loading="lazy" src={pictureUrl(row.active_asset_id)} /> : <span aria-hidden="true" className="rpg-world-map-paint-blank" />}
                <div>
                  <strong>{nameOf(row)}</strong>
                  <small>{STATUS_WORDS[row.status] ?? row.status}</small>
                </div>
                <button aria-label={`Paint ${nameOf(row)}`} className="rpg-secondary-button" disabled={busy || row.status === 'queued' || row.status === 'generating'}
                  onClick={() => backdrop.mutate(row)} type="button">
                  {backdrop.isPending && backdrop.variables?.target_id === row.target_id ? 'Sending the map…' : row.active_asset_id ? 'Paint again' : 'Paint'}
                </button>
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {surfaceRows.length ? (
        Object.entries(LEVEL_WORDS).map(([level, words]) => {
          const shown = surfaceRows.filter((row) => row.metadata.level === level);
          return shown.length ? (
            <div key={level}>
              <h4>{words}</h4>
              <ul aria-label={`Surfaces: ${words}`} className="rpg-world-map-paint-list rpg-world-map-paint-surfaces">
                {shown.map((row) => (
                  <li key={row.target_id}>
                    {row.active_asset_id ? <img alt="" loading="lazy" src={pictureUrl(row.active_asset_id)} /> : <span aria-hidden="true" className="rpg-world-map-paint-blank" />}
                    <div>
                      <strong>{nameOf(row)}</strong>
                      <small>{STATUS_WORDS[row.status] ?? row.status}</small>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ) : null;
        })
      ) : null}
    </section>
  );
}

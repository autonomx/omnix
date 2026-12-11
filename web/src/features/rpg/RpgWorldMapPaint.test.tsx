import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import fixture from './mapArt/drawnMaps.fixture.json';
import { RpgWorldMapPaint } from './RpgWorldMapPaint';
import { renderWithProviders } from '../../test/renderWithProviders';

// A browser test has no canvas: the guide's picture is the drawing's only step it cannot take.
vi.mock('./mapArt/mapGuide', () => ({ guideImage: vi.fn(async () => new Blob(['png'], { type: 'image/png' })) }));

const WORLD_MAP = 'world:generated:atlas';
const target = (kind: 'backdrop' | 'surface', entity: string, name: string, status: string, level: string,
  asset: string | null = null) => ({
  target_id: `map:${kind === 'surface' ? entity : `backdrop:${entity}`}`, target_type: kind, entity_id: entity,
  role: kind === 'surface' ? 'texture' : 'map', status, review_state: asset ? 'approved' : 'pending',
  suggested_prompt: `Paint ${name}`, active_asset_id: asset, latest_job_id: null,
  metadata: { entity_name: name, level, key: entity, paint_size: kind === 'surface' ? [512, 512] : [1024, 512] },
});

function stub() {
  const sent: Array<{ method: string; url: string; body: unknown }> = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(new URL(String(input), 'http://localhost'), init);
    const path = decodeURIComponent(new URL(request.url).pathname);
    const json = (value: unknown) => new Response(JSON.stringify(value), { status: 200, headers: { 'content-type': 'application/json' } });
    if (path === '/api/image-generation/references') {
      sent.push({ method: request.method, url: path, body: request.headers.get('content-type') });
      return json({ ok: true, asset: { id: 'image:guide' } });
    }
    if (path.includes('/map-atlas/maps/')) {
      return json({ ok: true, map_id: WORLD_MAP, definition_revision: 'r', definition: (fixture as Record<string, unknown>).world });
    }
    if (request.method !== 'GET') {
      sent.push({ method: request.method, url: path, body: JSON.parse(await request.text()) });
      return json({ ok: true, world_id: 'world:w', jobs: [{ job_id: 'job:1', target_id: 't', status: 'queued' }] });
    }
    return json({ ok: true, world_id: 'world:w', mode: 'painted', art_style: 'village', waiting: 2, images: {},
      targets: [
        target('backdrop', WORLD_MAP, 'World', 'missing', 'world'),
        target('surface', 'surface:village:sea', 'sea', 'missing', 'terrain'),
        target('surface', 'surface:village:forest', 'forest', 'ready', 'terrain', 'asset:forest'),
        target('surface', 'surface:village:planks', 'planks', 'stale', 'interior', 'asset:old'),
      ] });
  }));
  return sent;
}

describe('RpgWorldMapPaint', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('lists the surfaces by where they are drawn and paints the waiting ones only when asked', async () => {
    const sent = stub();
    renderWithProviders(<RpgWorldMapPaint worldId="world:w" />);

    const land = await screen.findByRole('list', { name: 'Surfaces: World and regions' });
    expect(within(land).getAllByRole('listitem').map((row) => row.textContent)).toEqual(['seaNot painted', 'forestPainted']);
    expect(within(screen.getByRole('list', { name: 'Surfaces: Rooms and sites' })).getByText('Out of date')).toBeTruthy();
    expect(sent).toEqual([]);

    fireEvent.click(screen.getByRole('button', { name: 'Paint 2 surfaces' }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toEqual({ method: 'POST', url: '/api/rpg/worlds/world:w/map-paint/generate', body: { target_ids: [] } });
  });

  it('sends a backdrop with its drawn map as the painter’s guide', async () => {
    const sent = stub();
    renderWithProviders(<RpgWorldMapPaint worldId="world:w" />);

    fireEvent.click(await screen.findByRole('button', { name: 'Paint World' }));
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[0]).toEqual({ method: 'POST', url: '/api/image-generation/references', body: 'image/png' });
    expect(sent[1]).toEqual({ method: 'POST', url: '/api/rpg/worlds/world:w/map-paint/generate',
      body: { target_ids: [`map:backdrop:${WORLD_MAP}`], guides: { [`map:backdrop:${WORLD_MAP}`]: 'image:guide' } } });
    expect(await screen.findByText('Painting 1 picture.')).toBeTruthy();
  });
});

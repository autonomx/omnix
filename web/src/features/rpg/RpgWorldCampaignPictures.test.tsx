import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RpgWorldCampaignPictures } from './RpgWorldCampaignPictures';
import { renderWithProviders } from '../../test/renderWithProviders';

const target = (entity: string, type: string, name: string, status: string, asset: string | null = null) => ({
  target_id: `campaign:rpg_1:${entity}`, campaign_id: 'rpg_1', target_type: type, entity_id: entity,
  role: type === 'item' ? 'icon' : 'portrait', status, review_state: asset ? 'approved' : 'pending',
  suggested_prompt: `A picture of ${name}`, active_asset_id: asset, latest_job_id: null,
  metadata: { entity_name: name, campaign_title: "Ash's road" },
});

function stub(mode: 'drawn' | 'painted') {
  const sent: Array<{ method: string; url: string; body: unknown }> = [];
  let current = mode;
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(new URL(String(input), 'http://localhost'), init);
    const json = (value: unknown) => new Response(JSON.stringify(value), { status: 200, headers: { 'content-type': 'application/json' } });
    if (request.method !== 'GET') {
      const body = JSON.parse(await request.text());
      sent.push({ method: request.method, url: decodeURIComponent(new URL(request.url).pathname), body });
      if (request.method === 'PUT') {
        current = body.mode;
        return json({ ok: true, world_id: 'world:w', mode: current });
      }
      return json({ ok: true, world_id: 'world:w', jobs: [{ job_id: 'job:1', target_id: 't', status: 'queued' }] });
    }
    return json({ ok: true, world_id: 'world:w', mode: current, waiting: 2, campaigns: [{ id: 'rpg_1', title: "Ash's road" }],
      targets: [target('creature:creature:wolf', 'creature', 'Grey Wolf', 'missing'),
        target('person:npc:tam', 'person', 'Tamsin', 'ready', 'asset:tam'),
        target('item:blade:steel', 'item', 'steel blade', 'stale', 'asset:old')] });
  }));
  return sent;
}

describe('RpgWorldCampaignPictures', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('lists what the campaigns met, says how many wait, and paints them only when asked', async () => {
    const sent = stub('painted');
    renderWithProviders(<RpgWorldCampaignPictures worldId="world:w" />);

    const list = await screen.findByRole('list', { name: 'Met in your campaigns' });
    const rows = within(list).getAllByRole('listitem');
    expect(rows.map((row) => row.textContent)).toEqual([
      "Grey WolfCreature · Ash's roadNot painted", "TamsinPerson · Ash's roadPainted", "steel bladeItem · Ash's roadOut of date"]);
    expect(rows[1].querySelector('img')).toHaveAttribute('src', '/api/assets/asset%3Atam/file');
    expect(screen.getByText('3 met · 2 waiting to be painted')).toBeInTheDocument();
    expect(sent).toEqual([]); // nothing is painted on reading

    fireEvent.click(screen.getByRole('button', { name: 'Paint 2 waiting' }));
    await waitFor(() => expect(sent).toEqual([{ method: 'POST', url: '/api/rpg/worlds/world:w/campaign-images/generate',
      body: { target_ids: [] } }]));
    expect(await screen.findByText('Painting 1 picture.')).toBeInTheDocument();
  });

  it('keeps the world drawn by default and saves the choice of painted', async () => {
    const sent = stub('drawn');
    renderWithProviders(<RpgWorldCampaignPictures worldId="world:w" />);

    const drawn = await screen.findByRole('radio', { name: 'Drawn' });
    await waitFor(() => expect(drawn).toBeChecked());
    fireEvent.click(screen.getByRole('radio', { name: 'Painted' }));
    await waitFor(() => expect(sent).toEqual([{ method: 'PUT', url: '/api/rpg/worlds/world:w/pictures', body: { mode: 'painted' } }]));
    await waitFor(() => expect(screen.getByRole('radio', { name: 'Painted' })).toBeChecked());
  });
});

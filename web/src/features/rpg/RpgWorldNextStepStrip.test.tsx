import { QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { RpgWorldGenerationRun, RpgWorldSummary } from './api/rpgWorldLibraryClient';
import { RpgWorldNextStepStrip } from './RpgWorldNextStepStrip';
import { createTestQueryClient } from '../../test/renderWithProviders';

const world = {
  id: 'world:hollowmere', title: 'Hollowmere', status: 'draft', source_mode: 'generated', metadata: {},
} as unknown as RpgWorldSummary;
const run = {
  run_id: 'run:one', world_id: world.id, status: 'review', plan: {}, graph: {}, context: {}, settings: {}, error: {},
  progress: { target_topic_ids: ['regions'], total_topics: 1, completed_topics: 1, accepted_topics: 1 },
} as unknown as RpgWorldGenerationRun;
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const extras = (published: boolean, status = 'missing') => ({
  ok: true, world_id: world.id, published, running: status === 'making', items: [{ id: 'maps', label: 'Maps', status, reason: '' }],
});

function show(answer: (url: string, init?: RequestInit) => Response, props: Partial<Parameters<typeof RpgWorldNextStepStrip>[0]> = {}) {
  const requests: Array<{ url: string; method: string; body: string }> = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : undefined;
    const url = request?.url ?? String(input);
    const method = init?.method ?? request?.method ?? 'GET';
    requests.push({ url, method, body: init?.body ? String(init.body) : request ? await request.clone().text() : '' });
    return answer(url, { method });
  }));
  const handlers = { onOpen: vi.fn(), onPlay: vi.fn(), onReview: vi.fn() };
  render(
    <QueryClientProvider client={createTestQueryClient()}>
      <RpgWorldNextStepStrip
        loaded profileShown={false} profileUnsaved={false} run={run} sections={[]} world={world} {...handlers} {...props}
      />
    </QueryClientProvider>,
  );
  return { ...handlers, requests };
}

describe('RpgWorldNextStepStrip', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('publishes a finished world, and marks where it stands', async () => {
    const { requests } = show((url) => json(url.includes('/extras') ? extras(false) : { ok: true, review: { status: 'approved' } }));
    expect(screen.getByRole('listitem', { current: 'step' })).toHaveTextContent('Publish');
    fireEvent.click(await screen.findByRole('button', { name: 'Publish world' }));
    await waitFor(() => expect(requests.some((row) => row.method === 'POST' && row.url.includes('run%3Aone') && row.url.includes('publish'))).toBe(true));
  });

  it('keeps a refusal on the page and opens the entry it names', async () => {
    const { onOpen } = show((url, init) => {
      if (init?.method === 'POST') {
        return json({ detail: { ok: false, error: 'objective_named_claim_integrity_failed:unresolved_objective_named_claim:ent:networks:002:historical_context:Drowned Gallery' } }, 409);
      }
      return json(url.includes('/extras') ? extras(false) : { ok: true, review: { status: 'approved' } });
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Publish world' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Networks 002 mentions “Drowned Gallery”, but nothing');
    fireEvent.click(screen.getByRole('button', { name: 'Open it' }));
    expect(onOpen).toHaveBeenCalledWith('networks', 'ent:networks:002');
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('makes a published world’s extras in one press, or plays without them', async () => {
    const { onPlay, requests } = show(
      (url) => json(url.includes('/extras') ? extras(true) : { ok: true, review: { status: 'approved' } }),
      { run: { ...run, status: 'ready' } },
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Skip and play' }));
    expect(onPlay).toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Add extras' }));
    await waitFor(() => expect(requests.some((row) => row.method === 'POST' && row.url.includes('/extras'))).toBe(true));
  });

  it('starts a new run when the world was edited since the one that stopped', async () => {
    const { requests } = show((url, init) => {
      if (init?.method === 'POST' && url.includes('run%3Aone')) return json({ detail: 'world_generation_retry_revision_conflict:run=2:current=3' }, 409);
      if (init?.method === 'POST') return json({ ok: true, run: { ...run, run_id: 'run:two', status: 'running' } });
      return json(url.includes('/extras') ? extras(false) : { ok: true, review: { status: 'approved' } });
    }, { run: { ...run, status: 'failed' } });
    fireEvent.click(await screen.findByRole('button', { name: 'Continue writing' }));
    await waitFor(() => expect(requests.filter((row) => row.method === 'POST')).toHaveLength(2));
    const started = requests.filter((row) => row.method === 'POST')[1];
    expect(started.url).toContain('world%3Ahollowmere/generation');
    expect(JSON.parse(started.body)).toMatchObject({ scope: { mode: 'full' }, strategy: 'reuse_unchanged' });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('takes nobody anywhere while it is still loading', () => {
    show(() => json(extras(false)), { loaded: false, run: undefined });
    expect(screen.getByText('Loading…')).toBeInTheDocument();
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});

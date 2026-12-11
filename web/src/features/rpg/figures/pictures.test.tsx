import { render, screen, waitFor } from '@testing-library/react';
import { QueryClientProvider } from '@tanstack/react-query';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { createTestQueryClient } from '../../../test/renderWithProviders';
import { PersonBadge } from './PersonBadge';
import type { PersonLook } from './PersonFigure';
import { RpgPicturesProvider } from './pictures';

const look: PersonLook = { style: 'village', skin: 'tan', hair: 'short', hairColour: 'brown', beard: 'none', build: 'average',
  age: 'adult', outfit: 'smith', colour: 'brown', trim: 'gold', headwear: 'none', accessory: 'none' };

function renderBadges(answer: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    asked.push(new URL(input instanceof Request ? input.url : String(input), 'http://localhost').pathname);
    return new Response(JSON.stringify(answer), { status: 200, headers: { 'content-type': 'application/json' } });
  }));
  const { container } = render(
    <QueryClientProvider client={createTestQueryClient()}>
      <RpgPicturesProvider sessionId="rpg_1">
        <p>Tamsin<PersonBadge look={look} seed="npc:tam" /></p>
        <p>Bran<PersonBadge look={look} seed="npc:bran" /></p>
      </RpgPicturesProvider>
    </QueryClientProvider>,
  );
  return { asked, container };
}

describe('painted pictures in play (looks.md, "Painted mode")', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows a ready painted picture in a painted world and the drawing for the rest', async () => {
    const { asked } = renderBadges({ ok: true, mode: 'painted', images: { 'person:npc:tam': 'asset:tam' } });

    await waitFor(() => expect(screen.getByText('Tamsin').querySelector('img')).toHaveAttribute('src', '/api/assets/asset%3Atam/file'));
    expect(screen.getByText('Bran').querySelector('img')).toBeNull();
    expect(screen.getByText('Bran').querySelector('svg')).not.toBeNull();
    expect(asked).toEqual(['/api/rpg/sessions/rpg_1/images']);
  });

  it('draws everyone in a drawn world, whatever images it holds', async () => {
    const { asked } = renderBadges({ ok: true, mode: 'drawn', images: { 'person:npc:tam': 'asset:tam' } });

    await waitFor(() => expect(asked).toHaveLength(1));
    expect(screen.getByText('Tamsin').querySelector('img')).toBeNull();
    expect(screen.getByText('Tamsin').querySelector('svg')).not.toBeNull();
  });
});
